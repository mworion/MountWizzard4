# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
import threading
from copy import copy
from dataclasses import dataclass, field
from mw4.base.appProtocol import AppProtocol
from mw4.base.driverProtocol import FrameworkDriver
from mw4.base.tpool import Worker, startWorker
from mw4.mountcontrol.firmware import Firmware
from mw4.mountcontrol.geometry import Geometry, TransformResult
from mw4.mountcontrol.model import Model
from mw4.mountcontrol.mountData import MountData
from mw4.mountcontrol.mountLink import stopWorkers
from mw4.mountcontrol.mountSignals import MountSignals
from mw4.mountcontrol.mountStatus import MountStatus
from mw4.mountcontrol.mountTimeConn import MountTimeConn
from mw4.mountcontrol.obsSite import ObsSite
from mw4.mountcontrol.satellite import Satellite
from mw4.mountcontrol.setting import Setting
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Slot
from skyfield.api import Angle
from typing import Any, Final


@dataclass
class DeviceConfigMount:
    deviceName: str = field(default="10micron")
    hostAddress: str = field(default="127.0.0.1")
    port: int = field(default=3492)
    MAC: str = field(default="00:00:00:00:00:00")
    syncTimeNone: bool = field(default=True)
    syncTimeCont: bool = field(default=False)
    syncTimeNotTrack: bool = field(default=False)
    wolAutomatic: bool = field(default=False)
    wolBroadcast: str = field(default="255.255.255.255")
    wolPort: int = field(default=9)


class MountDevice(QObject):
    ALERT_STATUS_CODES: Final[frozenset[MountStatus]] = frozenset(
        {MountStatus.STOPPED, MountStatus.UNKNOWN, MountStatus.ERROR}
    )
    log = logging.getLogger("MW4")
    POINTING_FIELDS: Final[tuple[str, ...]] = (
        "_timeSidereal",
        "_ut1_utc",
        "_statusSat",
        "_raJNow",
        "_decJNow",
        "_pierside",
        "_Az",
        "AzDirection",
        "lastAz",
        "_Alt",
        "_timeJD",
        "_status",
        "_statusSlew",
        "_angularPosRA",
        "_angularPosDEC",
        "_errorAngularPosRA",
        "_errorAngularPosDEC",
    )
    STATIC_SETTING_FIELDS: Final[tuple[str, ...]] = (
        "staticRead",
        "_typeConnection",
        "_addressLanMAC",
        "_wakeOnLan",
    )
    SETTING_FIELDS: Final[tuple[str, ...]] = (
        *STATIC_SETTING_FIELDS,
        "changed",
        "slewRate",
        "slewRateMin",
        "slewRateMax",
        "timeToFlip",
        "meridianLimitTrack",
        "meridianLimitSlew",
        "refractionTemp",
        "refractionPress",
        "telescopeTempDEC",
        "statusRefraction",
        "statusUnattendedFlip",
        "statusDualAxisTracking",
        "horizonLimitHigh",
        "horizonLimitLow",
        "UTCValid",
        "UTCExpire",
        "gpsSynced",
        "_weatherStatus",
        "weatherPressure",
        "weatherTemperature",
        "weatherHumidity",
        "weatherDewPoint",
        "weatherAge",
        "trackingRate",
        "webInterfaceStat",
        "settleTime",
        "_autoPowerOn",
        "configEquatorial",
        "configGerman",
        "configHemisphere",
        "configHoming",
    )

    def __init__(
        self,
        app: AppProtocol,
        verbose: bool = False,
    ) -> None:
        super().__init__()
        self._waitTimeFlip = 0
        self.app = app
        self.config = DeviceConfigMount()
        self.run: dict[str, FrameworkDriver] = {"10micron": self}
        self.framework: str = "10micron"
        self.threadPool = app.threadPool
        self.updateDomeSettings = app.signals.model.updateDomeSettings
        self.domeConfig: dict[str, Any] = app.config.setdefault("SettingDome", {})
        self.pathToData: Path = app.mwGlob["dataDir"]
        self.verbose: bool = verbose
        self.loggingTrace: bool = False
        self.mountIsUp: bool = False
        # the mount has one target only: hold the lock from setting it until it is used
        self.targetLock = threading.RLock()
        self.signals = MountSignals()
        self.firmware = Firmware(self)
        self.setting = Setting(self)
        self.obsSite = ObsSite(self, verbose=self.verbose)
        self.satellite = Satellite(self)
        self.geometry = Geometry(self)
        self.model = Model(self)
        self.mountTimeConn = MountTimeConn(self)
        self.mountData = MountData(self.obsSite, self.mountTimeConn)
        self.staticSettingGeneration = -1

        self.workerCycleSetting: Worker | None = None
        self.workerCycleStaticSetting: Worker | None = None
        self.workerCyclePointing: Worker | None = None
        self.workerGetLocation: Worker | None = None
        self.workerGetFW: Worker | None = None
        self.workerGetTLE: Worker | None = None
        self.workerCalcTLE: Worker | None = None
        self.workerStatTLE: Worker | None = None
        self.workerGetModel: Worker | None = None
        self.workerGetNames: Worker | None = None
        self.workerTrajectory: Worker | None = None
        self.statusAlert, self.statusSlew = False, False

        self.settlingWait = QTimer(self, singleShot=True)
        self.settlingWait.timeout.connect(self.waitAfterSettlingAndEmit)
        self.signals.mountIsUp.connect(self.startupMountData)
        self.connectTimers()

    @property
    def data(self) -> dict[str, float]:
        return self.mountData.data

    def connectTimers(self) -> None:
        timeMgr = self.app.timeMgr
        self.signals.mountStatus.connect(self.processMountStatus)
        timeMgr.update1s.connect(self.mountTimeConn.checkMountUp)
        timeMgr.update30s.connect(self.mountTimeConn.syncClock)
        timeMgr.update0_5s.connect(self.cyclePointing)
        timeMgr.update3s.connect(self.cycleSetting)
        timeMgr.update30s.connect(self.cycleStaticSetting)
        timeMgr.update1s.connect(self.collectData)
        timeMgr.start3s.connect(self.resetAfterStart)

    @property
    def waitTimeFlip(self) -> float:
        return self._waitTimeFlip / 1000

    @waitTimeFlip.setter
    def waitTimeFlip(self, value: float) -> None:
        if value < 0:
            raise ValueError("waitTimeFlip must be non-negative")
        self._waitTimeFlip = int(value * 1000)

    @Slot()
    def resetAfterStart(self) -> None:
        self.mountData.reset()

    @Slot()
    def collectData(self) -> None:
        self.mountData.collect()

    @Slot()
    def waitAfterSettlingAndEmit(self) -> None:
        self.signals.slewed.emit()

    def stopAllMountTimers(self) -> None:
        self.settlingWait.stop()

    def stopCommunication(self) -> None:
        self.stopAllMountTimers()
        stopWorkers()
        self.startupMountData(False)
        self.mountTimeConn.reset()
        self.mountData.data.clear()
        self.statusAlert = False
        self.statusSlew = False
        self.obsSite.status = MountStatus.ERROR
        self.obsSite.statusSlew = False
        self.obsSite.statusSat = "E"

    @Slot(int, bool)
    def processMountStatus(self, generation: int, status: bool) -> None:
        if generation == self.mountTimeConn.connectionGeneration:
            self.signals.mountIsUp.emit(status)

    @Slot(bool)
    def startupMountData(self, status: bool) -> None:
        if status and not self.mountIsUp:
            self.mountIsUp = True
            self.obsSite.setHighPrecision()
            self.getFW()
            self.getLocation()
            self.app.signals.model.refreshModel.emit()
            self.app.signals.model.refreshName.emit()
            self.getTLE()
            self.signals.deviceConnected.emit("mount")
        elif not status and self.mountIsUp:
            self.mountTimeConn.connectionGeneration += 1
            self.signals.deviceDisconnected.emit("mount")
            self.mountIsUp = False

    def runnerCyclePointing(self, generation: int) -> tuple[int, bool, ObsSite]:
        obsSite = copy(self.obsSite)
        return generation, obsSite.pollPointing(), obsSite

    @Slot(object)
    def finishCyclePointing(self, result: tuple[int, bool, ObsSite]) -> None:
        generation, success, obsSite = result
        if self.mountIsUp and generation == self.mountTimeConn.connectionGeneration:
            if success:
                for name in self.POINTING_FIELDS:
                    setattr(self.obsSite, name, getattr(obsSite, name))
            self.resultCyclePointing(success)

    @Slot(bool)
    def resultCyclePointing(self, result: bool) -> None:
        if self.obsSite.status in self.ALERT_STATUS_CODES:
            if not self.statusAlert:
                self.signals.alert.emit()
            self.statusAlert = True
        else:
            self.statusAlert = False

        settleWait = self._waitTimeFlip if self.obsSite.flipped else 0
        if not self.obsSite.statusSlew and self.statusSlew:
            self.settlingWait.start(settleWait)
            # the flip applies to one slew only, do not carry it to the next
            self.obsSite.flipped = False
        self.statusSlew = self.obsSite.statusSlew

        self.mountTimeConn.registerPoll(result)
        if result:
            self.signals.pointDone.emit(self.obsSite)

    @Slot()
    def cyclePointing(self) -> None:
        self.workerCyclePointing = startWorker(
            self.workerCyclePointing,
            self.threadPool,
            self.runnerCyclePointing,
            self.mountTimeConn.connectionGeneration,
            resultMethod=self.finishCyclePointing,
            guard=lambda: self.mountIsUp,
        )

    def runnerCycleSetting(self, generation: int) -> tuple[int, bool, Setting, bool]:
        setting = copy(self.setting)
        if self.staticSettingGeneration != generation:
            setting.staticRead = False
        readStatic = not setting.staticRead
        return generation, setting.pollSetting(), setting, readStatic

    @Slot(object)
    def finishCycleSetting(self, result: tuple[int, bool, Setting, bool]) -> None:
        generation, success, setting, readStatic = result
        if self.mountIsUp and generation == self.mountTimeConn.connectionGeneration:
            if success:
                for name in self.SETTING_FIELDS:
                    if name in self.STATIC_SETTING_FIELDS and (
                        not readStatic
                        or (not setting.staticRead and self.staticSettingGeneration == generation)
                    ):
                        continue
                    setattr(self.setting, name, getattr(setting, name))
                if setting.staticRead:
                    self.staticSettingGeneration = generation
            self.resultCycleSetting(success)

    @Slot(bool)
    def resultCycleSetting(self, result: bool) -> None:
        if result:
            self.signals.settingDone.emit(self.setting)
            if self.setting.hasChanged():
                self.signals.settingChanged.emit(self.setting)

    @Slot()
    def cycleSetting(self) -> None:
        self.workerCycleSetting = startWorker(
            self.workerCycleSetting,
            self.threadPool,
            self.runnerCycleSetting,
            self.mountTimeConn.connectionGeneration,
            resultMethod=self.finishCycleSetting,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def cycleStaticSetting(self) -> None:
        self.workerCycleStaticSetting = startWorker(
            self.workerCycleStaticSetting,
            self.threadPool,
            self.runnerCycleStaticSetting,
            self.mountTimeConn.connectionGeneration,
            resultMethod=self.finishCycleStaticSetting,
            guard=lambda: self.mountIsUp,
        )

    def runnerCycleStaticSetting(self, generation: int) -> tuple[int, bool, Setting]:
        setting = copy(self.setting)
        return generation, setting.pollStaticSetting(), setting

    @Slot(object)
    def finishCycleStaticSetting(self, result: tuple[int, bool, Setting]) -> None:
        generation, success, setting = result
        if self.mountIsUp and generation == self.mountTimeConn.connectionGeneration and success:
            for name in self.STATIC_SETTING_FIELDS:
                setattr(self.setting, name, getattr(setting, name))
            self.staticSettingGeneration = generation

    @Slot()
    def resultGetModel(self) -> None:
        self.signals.getModelDone.emit(self.model)

    def getModel(self) -> None:
        self.workerGetModel = startWorker(
            self.workerGetModel,
            self.threadPool,
            self.model.pollStars,
            resultMethod=self.resultGetModel,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultGetNames(self) -> None:
        self.signals.namesDone.emit(self.model)

    def getNames(self) -> None:
        self.workerGetNames = startWorker(
            self.workerGetNames,
            self.threadPool,
            self.model.pollNames,
            resultMethod=self.resultGetNames,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultGetFW(self) -> None:
        self.log.info("Product : %s", self.firmware.product)
        self.log.info("Firmware: %s", self.firmware.vString)
        self.log.info("Hardware: %s", self.firmware.hardware)
        self.geometry.initializeGeometry(self.firmware.product)
        self.signals.firmwareDone.emit(self.firmware)

    def getFW(self) -> None:
        self.workerGetFW = startWorker(
            self.workerGetFW,
            self.threadPool,
            self.firmware.poll,
            resultMethod=self.resultGetFW,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultGetLocation(self) -> None:
        # the GEM offsets depend on the latitude, so recalculate them now
        self.geometry.loadParametersFromConfig()
        self.signals.locationDone.emit(self.obsSite)

    def getLocation(self) -> None:
        self.workerGetLocation = startWorker(
            self.workerGetLocation,
            self.threadPool,
            self.obsSite.getLocation,
            resultMethod=self.resultGetLocation,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultCalcTLE(self) -> None:
        self.signals.calcTLEdone.emit(self.satellite.tleParams)

    def calcTLE(self, start: float) -> None:
        self.workerCalcTLE = startWorker(
            self.workerCalcTLE,
            self.threadPool,
            self.satellite.calcTLE,
            start,
            resultMethod=self.resultCalcTLE,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultStatTLE(self) -> None:
        self.signals.statTLEdone.emit(self.satellite.tleParams)

    def statTLE(self) -> None:
        self.workerStatTLE = startWorker(
            self.workerStatTLE,
            self.threadPool,
            self.satellite.statTLE,
            resultMethod=self.resultStatTLE,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultGetTLE(self) -> None:
        self.signals.getTLEdone.emit(self.satellite.tleParams)

    def getTLE(self) -> None:
        self.workerGetTLE = startWorker(
            self.workerGetTLE,
            self.threadPool,
            self.satellite.getTLE,
            resultMethod=self.resultGetTLE,
            guard=lambda: self.mountIsUp,
        )

    @Slot()
    def resultProgTrajectory(self) -> None:
        self.signals.calcTrajectoryDone.emit(self.satellite.trajectoryParams)

    def runnerProgTrajectory(self, alt: Angle, az: Angle, replay: bool = False) -> None:
        self.satellite.addTrajectoryPoint(alt, az)
        self.satellite.preCalcTrajectory(replay=replay)

    def progTrajectory(self, start: float, alt: Angle, az: Angle, replay: bool = False) -> None:
        if not self.mountIsUp:
            return
        self.satellite.startProgTrajectory(julD=start)
        self.workerTrajectory = startWorker(
            self.workerTrajectory,
            self.threadPool,
            self.runnerProgTrajectory,
            alt,
            az,
            replay=replay,
            resultMethod=self.resultProgTrajectory,
            guard=lambda: self.mountIsUp,
        )

    def calcTransformationMatricesTarget(self) -> TransformResult:
        ha = self.obsSite.haJNowTarget
        dec = self.obsSite.decJNowTarget
        lat = self.obsSite.location.latitude
        pierside = self.obsSite.piersideTarget
        return self.geometry.calcTransformationMatrices(ha, dec, lat, pierside)

    def calcTransformationMatricesActual(self) -> TransformResult:
        ha = self.obsSite.haJNow
        dec = self.obsSite.decJNow
        lat = self.obsSite.location.latitude
        pierside = self.obsSite.pierside
        return self.geometry.calcTransformationMatrices(ha, dec, lat, pierside)

    def requestDomeAltAz(self, alt: float, az: float) -> tuple[Angle | None, Angle | None]:
        """
        Only the mount knows the pierside of a target. Therefore this call blocks
        and changes the target in the mount. Use it in workers only.
        """
        obsSite = copy(self.obsSite)
        with self.targetLock:
            suc = obsSite.setTargetAltAz(alt=Angle(degrees=alt), az=Angle(degrees=az))
        if not suc:
            return None, None
        domeAlt, domeAz, _, _, _ = self.geometry.calcTransformationMatrices(
            obsSite.haJNowTarget,
            obsSite.decJNowTarget,
            obsSite.location.latitude,
            obsSite.piersideTarget,
        )
        return domeAlt, domeAz
