# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import shutil
from datetime import datetime
from mw4.base import packageConfig
from mw4.base.appProtocol import AppProtocol
from mw4.gui.mainWindow.externalWindows import ExternalWindows
from mw4.gui.mainWindow.mainWindowAddons import MainWindowAddons
from mw4.gui.styles.styles import Styles
from mw4.gui.utilities.mountPower import bootMount, shutdownMount
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.qtHelpers import (
    changeStyleDynamic,
    getTabAndIndex,
    getTabIndex,
    setTabAndIndex,
)
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from mw4.logic.profiles.profile import loadConfig, saveConfig
from mw4.mountcontrol.obsSite import ObsSite
from pathlib import Path
from PySide6.QtCore import Slot
from PySide6.QtGui import QCloseEvent
from skyfield.almanac import TWILIGHTS, dark_twilight_day


class MainWindow(MWidget):
    def __init__(self, app: AppProtocol) -> None:
        super().__init__()
        self.app = app
        self.msg = app.signals.ui.msg
        self.threadPool = app.threadPool
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self.ws)
        self.setNoFocus(self)
        self.setWindowTitle(f"MountWizzard4 - v{self.app.__version__}")
        self.setFixedSize(self.FULL_WIDTH, self.FULL_HEIGHT)
        self.titleBar.normButton.setVisible(False)
        self.titleBar.maxButton.setVisible(False)
        self.titleBar.windowFixed = True
        self.externalWindows = ExternalWindows(self)
        self.mainWindowAddons = MainWindowAddons(self)
        self.satStatus: bool = False
        self.deviceStatGui: dict = {
            "dome": self.ui.domeConnected,
            "camera": self.ui.cameraConnected,
            "refraction": self.ui.refractionConnected,
            "plateSolve": self.ui.plateSolveConnected,
            "mount": self.ui.mountConnected,
        }
        self.smartTabs: dict = {
            "Power": {
                "statID": "power",
                "tab": self.ui.toolsTabWidget,
            },
            "Relay": {
                "statID": "relay",
                "tab": self.ui.toolsTabWidget,
            },
        }
        self.app.dReg.mount.signals.pointDone.connect(self.updateStatusGUI)
        self.app.signals.ui.remoteCommand.connect(self.remoteCommand)
        self.app.dReg.plateSolve.signals.message.connect(self.updatePlateSolveStatus)
        self.app.dReg.dome.signals.message.connect(self.updateDomeStatus)
        self.app.dReg.camera.signals.message.connect(self.updateCameraStatus)
        self.ui.saveConfigQuit.clicked.connect(self.quitSave)
        self.ui.loadFrom.clicked.connect(self.loadProfileGUI)
        self.ui.saveConfigAs.clicked.connect(self.saveProfileAs)
        self.ui.saveConfig.clicked.connect(self.saveProfile)
        self.app.timeMgr.update1s.connect(self.updateThreadAndOnlineStatus)
        self.app.timeMgr.update1s.connect(self.smartFunctionGui)
        self.app.timeMgr.update1s.connect(self.smartTabGui)
        self.app.timeMgr.update1s.connect(self.setEnvironDeviceStats)
        self.app.timeMgr.update1s.connect(self.updateDeviceStats)
        self.app.timeMgr.update1s.connect(self.updateTime)
        self.app.timeMgr.update30s.connect(self.updateTwilightAndDisk)
        self.app.signals.ui.colorChange.connect(self.updateColorSet)
        self.twilightText: str = ""
        self.diskFreePct: int = 0
        self.tabs = [
            self.ui.mainTabWidget,
            self.ui.mountTabWidget,
            self.ui.modelingTabWidget,
            self.ui.imagingTabWidget,
            self.ui.manageTabWidget,
            self.ui.toolsTabWidget,
            self.ui.satTabWidget,
        ]

    def initConfig(self) -> None:
        config = self.app.config.get("SettingGui", {})
        colSet = config.get("colorSet", 0)
        Styles.colorSet = colSet
        transparency = config.get("transparency", 1)
        Styles.transparency = transparency
        self.setStyleSheet(self.mw4Style)
        config = self.app.config
        self.ui.profileName.setText(config.get("profileName"))
        config = config.setdefault("WindowMain", {})
        self.setPositionWindow(config)
        setTabAndIndex(self.ui.mainTabWidget, config, "orderMain")
        setTabAndIndex(self.ui.mountTabWidget, config, "orderMount")
        setTabAndIndex(self.ui.imagingTabWidget, config, "orderImaging")
        setTabAndIndex(self.ui.modelingTabWidget, config, "orderModeling")
        setTabAndIndex(self.ui.manageTabWidget, config, "orderManage")
        setTabAndIndex(self.ui.toolsTabWidget, config, "orderTools")
        setTabAndIndex(self.ui.satTabWidget, config, "orderSatellite")
        self.mainWindowAddons.initConfig()
        self.externalWindows.showExtendedWindows()
        self.smartTabGui()
        self.setupIcons()

    def storeConfig(self) -> None:
        config = self.app.config
        config["profileName"] = self.ui.profileName.text()
        # shared section: the main tabs add their keys later, so update in place
        config = config.setdefault("WindowMain", {})
        self.getPositionWindow(config)
        getTabAndIndex(self.ui.mainTabWidget, config, "orderMain")
        getTabAndIndex(self.ui.mountTabWidget, config, "orderMount")
        getTabAndIndex(self.ui.imagingTabWidget, config, "orderImaging")
        getTabAndIndex(self.ui.modelingTabWidget, config, "orderModeling")
        getTabAndIndex(self.ui.manageTabWidget, config, "orderManage")
        getTabAndIndex(self.ui.toolsTabWidget, config, "orderTools")
        self.externalWindows.storeConfigExtendedWindows()
        self.mainWindowAddons.storeConfig()
        self.app.storeConfig()

    def setupIcons(self) -> None:
        self.wIcon(self.ui.saveConfigAs, "save")
        self.wIcon(self.ui.loadFrom, "load")
        self.wIcon(self.ui.saveConfig, "save")
        self.wIcon(self.ui.saveConfigQuit, "save")
        self.wIcon(self.ui.stop, "hand")
        self.wIcon(self.ui.tracking, "target")
        self.wIcon(self.ui.followSat, "satellite")
        self.wIcon(self.ui.flipMount, "flip")
        self.wIcon(self.ui.setSiderealTracking, "sidereal")
        self.wIcon(self.ui.setLunarTracking, "lunar")
        self.wIcon(self.ui.setSolarTracking, "solar")
        self.wIcon(self.ui.park, "park")
        self.wIcon(self.ui.setting, "cogs")
        self.mainWindowAddons.setupIcons()

    @Slot()
    def updateColorSet(self) -> None:
        self.setStyleSheet(self.mw4Style)
        self.setupIcons()
        self.mainWindowAddons.updateColorSet()

    def closeEvent(self, event: QCloseEvent) -> None:
        # stop running operations (e.g. a model build) before devices go down
        self.mainWindowAddons.shutdown()
        changeStyleDynamic(self.ui.pauseModel, "pause", False)
        self.app.timeMgr.stop()
        self.app.dReg.stopDevices()
        self.externalWindows.closeExtendedWindows()
        if not self.threadPool.waitForDone(10000):
            self.log.warning(
                "Thread pool did not finish on close, active threads: [%s]",
                self.threadPool.activeThreadCount(),
            )
        super().closeEvent(event)

    @Slot()
    def quitSave(self) -> None:
        self.saveProfile()
        self.close()

    def showWindow(self) -> None:
        self.show()

    @Slot()
    def smartFunctionGui(self) -> None:
        isMountReady = bool(self.app.dReg.mount.stat)
        isModelingReady = all(
            bool(self.app.dReg[x].stat) for x in ["mount", "camera", "plateSolve"]
        )
        isModelRun = bool(isModelingReady and self.app.buildPoint.buildP)
        self.ui.runModelGroup.setEnabled(isModelRun)
        self.ui.runFlexure.setEnabled(isModelingReady)
        self.ui.runHysteresis.setEnabled(isModelingReady)
        self.ui.refractionGroup.setEnabled(isMountReady)
        self.ui.dsoGroup.setEnabled(isMountReady)
        self.ui.mountCommandTable.setEnabled(isMountReady)
        self.ui.mountUpdateTimeDelta.setEnabled(isMountReady)
        self.ui.mountUpdateFirmware.setEnabled(isMountReady)
        self.ui.mountDocumentation.setEnabled(isMountReady)
        self.ui.satProgDatabaseGroup.setEnabled(isMountReady)
        self.ui.cometProgDatabaseGroup.setEnabled(isMountReady)
        self.ui.asteroidProgDatabaseGroup.setEnabled(isMountReady)
        self.ui.progEarthRotationData.setEnabled(isMountReady)

    @Slot()
    def smartTabGui(self) -> None:
        tabChanged = False
        for key in self.smartTabs:
            tabIndex = getTabIndex(self.smartTabs[key]["tab"], key)
            tabStatus = self.smartTabs[key]["tab"].isTabVisible(tabIndex)

            stat = bool(self.app.dReg[self.smartTabs[key]["statID"]].stat)
            self.smartTabs[key]["tab"].setTabVisible(tabIndex, stat)
            actChanged = tabStatus != stat
            tabChanged = tabChanged or actChanged

        tabIndex = getTabIndex(self.ui.imagingTabWidget, "reference")
        self.ui.imagingTabWidget.setTabVisible(tabIndex, packageConfig.isReference)
        tabIndex = getTabIndex(self.ui.toolsTabWidget, "AnalyseFlexure")
        self.ui.toolsTabWidget.setTabVisible(tabIndex, packageConfig.isAnalyse)

        # redraw tabs only when a change occurred. this is necessary because
        # enable and disable do not remove tabs
        if tabChanged:
            ui = self.ui.mainTabWidget
            ui.setStyleSheet(ui.styleSheet())
            ui = self.ui.toolsTabWidget
            ui.setStyleSheet(ui.styleSheet())

    @Slot()
    def setEnvironDeviceStats(self) -> None:
        isManual = self.ui.refracManual.isChecked()
        if self.app.dReg.mount.instance.setting.statusRefraction != 1:
            self.app.dReg.setStat("refraction", None)
            self.ui.refractionConnected.setText("Refraction")
        elif isManual:
            self.ui.refractionConnected.setText("Refrac Manu")
            self.app.dReg.setStat("refraction", True)
        else:
            self.ui.refractionConnected.setText("Refrac Auto")
            source = self.mainWindowAddons.environWeather.refractionSource
            if source:
                isSource = self.app.dReg[source].stat
                self.app.dReg.setStat("refraction", isSource)
            else:
                self.app.dReg.setStat("refraction", False)

    @Slot()
    def updateDeviceStats(self) -> None:
        for device, ui in self.deviceStatGui.items():
            entry = self.app.dReg[device]
            if entry is None or entry.stat is None:
                changeStyleDynamic(ui, "color", "grey")
                ui.setEnabled(False)
            elif entry.stat:
                changeStyleDynamic(ui, "color", "green")
                ui.setEnabled(True)
            else:
                changeStyleDynamic(ui, "color", "red")
                ui.setEnabled(True)

    @Slot(str)
    def updatePlateSolveStatus(self, text: str) -> None:
        self.ui.plateSolveText.setText(text)

    @Slot(str)
    def updateDomeStatus(self, text: str) -> None:
        self.ui.domeText.setText(text)

    @Slot(str)
    def updateCameraStatus(self, text: str) -> None:
        self.ui.cameraText.setText(text)

    def updateControllerStatus(self, gcStatus: bool) -> None:
        self.ui.controller1.setEnabled(gcStatus)
        self.ui.controller2.setEnabled(gcStatus)
        self.ui.controller3.setEnabled(gcStatus)
        self.ui.controller4.setEnabled(gcStatus)
        self.ui.controller5.setEnabled(gcStatus)

    @Slot()
    def updateThreadAndOnlineStatus(self) -> None:
        mode = "Online" if self.app.isOnline else "Offline"
        moon = self.ui.moonPhaseIllumination.text()
        if not self.twilightText:
            self.updateTwilightAndDisk()
        activeCount = self.threadPool.activeThreadCount()
        maxCount = self.app.MAX_THREAD_COUNT
        t = f"{mode} - {self.twilightText} - Moon: {moon}%"
        t += f" - Threads:{activeCount:2d} / {maxCount} - Disk free: {self.diskFreePct}%"
        self.ui.statusOnlineGroup.setTitle(t)

    @Slot()
    def updateTwilightAndDisk(self) -> None:
        f = dark_twilight_day(self.app.ephemeris, self.app.dReg.mount.instance.obsSite.location)
        self.twilightText = TWILIGHTS[int(f(self.app.dReg.mount.instance.obsSite.ts.now()))]
        diskUsage = shutil.disk_usage(self.app.mwGlob["workDir"])
        self.diskFreePct = int(diskUsage[2] / diskUsage[0] * 100)

    @Slot()
    def updateTime(self) -> None:
        now = datetime.now().astimezone()
        self.ui.timeComputer.setText(now.strftime("%H:%M:%S"))
        tzT = now.tzname()
        t = f"TZ: {tzT}"
        self.ui.statusTimeGroup.setTitle(t)

    @Slot(ObsSite)
    def updateStatusGUI(self, obs: ObsSite) -> None:
        self.ui.mountText.setText(obs.statusText())
        obsSite = self.app.dReg.mount.instance.obsSite
        statusFlags = (
            (self.ui.tracking, obsSite.isTracking),
            (self.ui.park, obsSite.isParked),
            (self.ui.stop, obsSite.isStopped),
        )
        for widget, isActive in statusFlags:
            changeStyleDynamic(widget, "run", isActive)

        if obsSite.isFollowingSatellite and not self.satStatus:
            self.app.signals.ui.playSound.emit("SatStartTracking")
            self.satStatus = True
        elif not obsSite.isFollowingSatellite:
            self.satStatus = False

    def switchProfile(self, config: dict) -> None:
        self.app.timeMgr.stop()
        self.app.dReg.stopDevices()
        self.externalWindows.closeExtendedWindows()
        if not self.threadPool.waitForDone(10000):
            self.log.warning(
                "Thread pool did not finish on profile switch, active threads: [%s]",
                self.threadPool.activeThreadCount(),
            )
        self.app.dReg.stopMountCommunication()
        self.app.config = config
        self.app.initConfig()
        self.initConfig()
        self.app.dReg.startDevices()
        self.app.timeMgr.start()

    @Slot()
    def loadProfileGUI(self) -> None:
        folder = self.app.mwGlob["configDir"]
        loadProfilePath = MWFileDialog.getOpenFileName(
            self, "Open config file", folder, "Config files (*.yaml);; Legacy files (*.cfg)"
        )
        if not loadProfilePath.is_file():
            return
        config, warning, notes = loadConfig(loadProfilePath, self.app.dReg)
        self.switchProfile(config)
        self.ui.profileName.setText(loadProfilePath.stem)
        self.saveProfile()
        self.msg.emit(1, "System", "Profile", f"{loadProfilePath.stem} loaded")
        for note in notes:
            self.msg.emit(0, "System", "Profile", f"{note}")
        for warn in warning:
            self.msg.emit(2, "System", "Profile", f"{warn}")

    def saveProfileBase(self, saveProfilePath: Path) -> None:
        if not saveProfilePath.stem:
            return
        self.storeConfig()
        saveConfig(saveProfilePath, self.app.config)
        self.ui.profileName.setText(saveProfilePath.stem)
        self.msg.emit(1, "System", "Profile", f"Saved to {saveProfilePath.stem}")

    @Slot()
    def saveProfileAs(self) -> None:
        folder = self.app.mwGlob["configDir"]
        saveProfilePath = MWFileDialog.getSaveFileName(
            self, "Save config file", folder, "Config files (*.yaml)"
        )
        self.saveProfileBase(saveProfilePath)

    @Slot()
    def saveProfile(self) -> None:
        saveProfilePath = self.app.mwGlob["configDir"] / (self.ui.profileName.text() + ".yaml")
        self.saveProfileBase(saveProfilePath)

    @Slot(str)
    def remoteCommand(self, command: str) -> None:
        if command == "shutdown":
            self.quitSave()
            self.msg.emit(2, "System", "Remote", "Shutdown MW4 remotely")
        elif command == "shutdown mount":
            shutdownMount(self.app)
            self.msg.emit(2, "System", "Remote", "Shutdown MW4 remotely")
        elif command == "boot mount":
            bootMount(self.app)
            self.msg.emit(2, "System", "Remote", "Boot Mount remotely")
