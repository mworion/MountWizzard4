# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import json
import logging
from dataclasses import dataclass, field
from importlib.resources import as_file, files
from mw4.base.appProtocol import AppProtocol
from mw4.base.driverProtocol import FrameworkDriver
from mw4.base.httpClient import safeRequest
from mw4.base.signalsDevices import Signals
from mw4.base.tpool import Worker, startWorker
from pathlib import Path
from PySide6.QtCore import QObject, Signal, Slot
from typing import Any


@dataclass
class DeviceConfigSeeingWeather:
    deviceName: str = field(default="Meteoblue")
    apiKey: str = field(default="free")
    hostAddress: str = field(default="my.meteoblue.com")


class SeeingWeatherSignals(Signals):
    update = Signal()


class SeeingWeather(QObject):
    DEVICE_TYPE = "observingconditions"
    log = logging.getLogger("MW4")

    def __init__(self, app: AppProtocol) -> None:
        super().__init__()
        self.app = app
        self.threadPool = app.threadPool
        self.signals = SeeingWeatherSignals()
        self.location = self.app.dReg.mount.instance.obsSite.location
        self.b: str = ""
        self.framework: str = ""
        self.run: dict[str, FrameworkDriver] = {"seeing": self}
        self.data: dict[str, Any] = {}
        self.config = DeviceConfigSeeingWeather()
        self.workerGetSeeingData: Worker | None = None
        self.running: bool = False
        with as_file(files("mw4").joinpath("assets/icon/s.svg")) as iconFile:
            self.b = iconFile.read_text(encoding="utf-8")

    def startCommunication(self) -> None:
        self.pollSeeingData()
        self.app.timeMgr.update3s.connect(self.pollSeeingData)

    def stopCommunication(self) -> None:
        self.app.timeMgr.update3s.disconnect(self.pollSeeingData)
        self.running = False
        self.data.clear()
        self.signals.deviceDisconnected.emit(self.config.deviceName)

    def processSeeingData(self) -> None:
        dataFile = self.app.mwGlob["dataDir"] / "meteoblue.data"
        if not dataFile.is_file():
            self.log.info("%s not available", dataFile)
            return
        with open(dataFile) as f:
            try:
                self.data = json.load(f)
            except json.JSONDecodeError as e:
                self.log.warning("Cannot load data file, error: %s", e)
                return
        self.signals.update.emit()

    def runnerGetSeeingData(self, url: Path) -> bool:
        data = safeRequest("get", str(url), timeout=30)
        if data is None:
            return False
        self.log.debug("Seeing url: [%s] response code: [%s]", url, data.status_code)
        if data.status_code != 200:
            self.log.warning("[%s] status is not 200", url)
            return False
        self.log.debug("Data: [%s]", data)
        with open(self.app.mwGlob["dataDir"] / "meteoblue.data", "w+") as f:
            json.dump(data.json(), f, indent=4)
        return True

    @Slot(bool)
    def sendStatus(self, status: bool) -> None:
        if not status and self.running:
            self.signals.deviceDisconnected.emit(self.config.deviceName)
            self.running = False
        elif status and not self.running:
            self.signals.deviceConnected.emit(self.config.deviceName)
            self.running = True
        if status:
            self.processSeeingData()

    def loadingFileNeeded(self, fileName: Path, hours: float) -> bool:
        filePath = self.app.mwGlob["dataDir"] / fileName
        if not filePath.is_file():
            return True
        ageData = self.app.dReg.mount.instance.obsSite.loader.days_old(fileName)
        return not ageData < hours / 24

    def getSeeingData(self, url: Path) -> None:
        if not self.loadingFileNeeded("meteoblue.data", 0.5):
            self.sendStatus(True)
            return
        self.workerGetSeeingData = startWorker(
            self.workerGetSeeingData,
            self.threadPool,
            self.runnerGetSeeingData,
            url,
            resultMethod=self.sendStatus,
        )

    @Slot()
    def pollSeeingData(self) -> None:
        if not self.config.apiKey or not self.b or not self.app.isOnline:
            self.sendStatus(False)
            return

        lat = self.location.latitude.degrees
        lon = self.location.longitude.degrees

        webSite = f"http://{self.config.hostAddress}/feed/seeing_json"
        url = f"{webSite}?lat={lat:1.2f}&lon={lon:1.2f}&tz=utc"
        self.getSeeingData(url=url + f"&apikey={self.b}")
