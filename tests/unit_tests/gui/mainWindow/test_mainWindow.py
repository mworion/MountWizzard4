# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
import shutil
from mw4.gui.mainWaddon.tabAlmanac import Almanac
from mw4.gui.mainWindow.mainWindow import MainWindow
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from pathlib import Path
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QWidget
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def mainWindow(qapp, makeApp):
    with mock.patch.object(Almanac, "showTwilightDataPlot"):
        window = MainWindow(app=makeApp())
    yield window
    window.app.timeMgr.stop()
    window.app.threadPool.waitForDone(10000)
    qapp.processEvents()


def test_initConfig_missingWindowMain_initializesDefaults(mainWindow):
    mainWindow.app.config.pop("WindowMain", None)
    with (
        mock.patch.object(mainWindow.mainWindowAddons, "initConfig") as initAddons,
        mock.patch.object(mainWindow, "smartTabGui") as smartTabs,
        mock.patch.object(mainWindow, "setupIcons") as setupIcons,
        mock.patch.object(mainWindow.externalWindows, "showExtendedWindows") as showWindows,
    ):
        mainWindow.initConfig()
    initAddons.assert_called_once_with()
    smartTabs.assert_called_once_with()
    setupIcons.assert_called_once_with()
    showWindows.assert_called_once_with()
    assert "WindowMain" in mainWindow.app.config


def test_storeConfig_existingWindowMain_preservesSharedKeys(mainWindow):
    section = {"tabKey": 5}
    mainWindow.app.config["WindowMain"] = section
    with (
        mock.patch.object(mainWindow.mainWindowAddons, "storeConfig") as storeAddons,
        mock.patch.object(mainWindow.externalWindows, "storeConfigExtendedWindows") as storeWindows,
        mock.patch.object(mainWindow.app, "storeConfig") as storeApp,
    ):
        mainWindow.storeConfig()
    assert mainWindow.app.config["WindowMain"] is section
    assert section["tabKey"] == 5
    assert "orderMain" in section
    storeAddons.assert_called_once_with()
    storeWindows.assert_called_once_with()
    storeApp.assert_called_once_with()


def test_storeConfig_mainWindowAddonFailure_preservesEarlierKeys(mainWindow):
    mainWindow.app.config["WindowMain"] = {"tabKey": 5}
    with (
        mock.patch.object(
            mainWindow.mainWindowAddons, "storeConfig", side_effect=RuntimeError("failure")
        ),
        pytest.raises(RuntimeError, match="failure"),
    ):
        mainWindow.storeConfig()
    assert mainWindow.app.config["WindowMain"]["tabKey"] == 5


def test_setupIcons_callsAllGuiHelpers(mainWindow):
    with mock.patch.object(mainWindow.mainWindowAddons, "setupIcons") as setupAddons:
        mainWindow.setupIcons()
    setupAddons.assert_called_once_with()
    assert mainWindow.ui.saveConfigAs.toolTip() != ""


def test_updateColorSet_refreshesStyleIconsAndAddons(mainWindow):
    with (
        mock.patch.object(mainWindow, "setStyleSheet") as setStyle,
        mock.patch.object(mainWindow, "setupIcons") as setupIcons,
        mock.patch.object(mainWindow.mainWindowAddons, "updateColorSet") as updateAddons,
    ):
        mainWindow.updateColorSet()
    setStyle.assert_called_once()
    setupIcons.assert_called_once_with()
    updateAddons.assert_called_once_with()


def test_showWindow_displaysWindow(mainWindow):
    with mock.patch.object(mainWindow, "show") as show:
        mainWindow.showWindow()
    show.assert_called_once_with()


def test_closeEvent_runsCleanupInOrder(mainWindow):
    order = mock.MagicMock()
    with (
        mock.patch.object(mainWindow.mainWindowAddons, "shutdown", order.shutdown),
        mock.patch.object(mainWindow.app.timeMgr, "stop", order.timeStop),
        mock.patch.object(mainWindow.app.dReg, "stopDevices", order.stopDevices),
        mock.patch.object(mainWindow.externalWindows, "closeExtendedWindows", order.closeWindows),
        mock.patch.object(mainWindow.threadPool, "waitForDone", return_value=True),
    ):
        mainWindow.closeEvent(QCloseEvent())
    assert [call[0] for call in order.mock_calls] == [
        "shutdown",
        "timeStop",
        "stopDevices",
        "closeWindows",
    ]


def test_closeEvent_threadTimeoutLogsWarning(mainWindow):
    with (
        mock.patch.object(mainWindow.app.timeMgr, "stop"),
        mock.patch.object(mainWindow.app.dReg, "stopDevices"),
        mock.patch.object(mainWindow.externalWindows, "closeExtendedWindows"),
        mock.patch.object(mainWindow.threadPool, "waitForDone", return_value=False),
        mock.patch.object(mainWindow.threadPool, "activeThreadCount", return_value=3),
        mock.patch.object(mainWindow.log, "warning") as warning,
    ):
        mainWindow.closeEvent(QCloseEvent())
    warning.assert_called_once_with(
        "Thread pool did not finish on close, active threads: [%s]",
        3,
    )


def test_quitSave_savesProfileAndCloses(mainWindow):
    with (
        mock.patch.object(mainWindow, "saveProfile") as saveProfile,
        mock.patch.object(mainWindow, "close") as close,
    ):
        mainWindow.quitSave()
    saveProfile.assert_called_once_with()
    close.assert_called_once_with()


@pytest.mark.parametrize(
    ("mountStat", "cameraStat", "plateSolveStat", "buildPoints", "modelEnabled"),
    [
        (True, True, True, [], False),
        (True, True, True, [(0, 0, 1)], True),
        (True, False, True, [(0, 0, 1)], False),
        (False, True, True, [(0, 0, 1)], False),
    ],
)
def test_smartFunctionGui_buildPointStates(
    mainWindow, mountStat, cameraStat, plateSolveStat, buildPoints, modelEnabled
):
    mainWindow.app.dReg.d["mount"].stat = mountStat
    mainWindow.app.dReg.d["camera"].stat = cameraStat
    mainWindow.app.dReg.d["plateSolve"].stat = plateSolveStat
    mainWindow.app.buildPoint.buildP = buildPoints
    mainWindow.smartFunctionGui()
    assert mainWindow.ui.runModelGroup.isEnabled() is modelEnabled
    assert mainWindow.ui.runFlexure.isEnabled() is (mountStat and cameraStat and plateSolveStat)
    assert mainWindow.ui.refractionGroup.isEnabled() is mountStat


@pytest.mark.parametrize(("stat", "visible"), [(True, True), (False, False), (None, False)])
def test_smartTabGui_powerVisibility(mainWindow, stat, visible):
    mainWindow.app.dReg.d["power"].stat = stat
    try:
        with mock.patch.object(mainWindow.ui.toolsTabWidget, "setTabVisible") as setVisible:
            mainWindow.smartTabGui()
        assert setVisible.call_args_list
        assert setVisible.call_args_list[0].args[1] is visible
    finally:
        mainWindow.app.dReg.d["power"].stat = None


def test_smartTabGui_changeRedrawsTabStyles(mainWindow):
    mainWindow.app.dReg.d["power"].stat = True
    with (
        mock.patch.object(mainWindow.ui.mainTabWidget, "setStyleSheet") as mainStyle,
        mock.patch.object(mainWindow.ui.toolsTabWidget, "setStyleSheet") as toolsStyle,
        mock.patch.object(mainWindow.ui.toolsTabWidget, "isTabVisible", return_value=False),
        mock.patch.object(mainWindow.ui.toolsTabWidget, "setTabVisible"),
    ):
        mainWindow.smartTabGui()
    mainStyle.assert_called_once()
    toolsStyle.assert_called_once()
    mainWindow.app.dReg.d["power"].stat = None


def test_smartTabGui_noChangeDoesNotRedrawStyles(mainWindow):
    mainWindow.app.dReg.d["power"].stat = True
    mainWindow.app.dReg.d["relay"].stat = True
    try:
        with (
            mock.patch.object(mainWindow.ui.toolsTabWidget, "isTabVisible", return_value=True),
            mock.patch.object(mainWindow.ui.toolsTabWidget, "setTabVisible"),
            mock.patch.object(mainWindow.ui.mainTabWidget, "setStyleSheet") as mainStyle,
            mock.patch.object(mainWindow.ui.toolsTabWidget, "setStyleSheet") as toolsStyle,
        ):
            mainWindow.smartTabGui()
    finally:
        mainWindow.app.dReg.d["power"].stat = None
        mainWindow.app.dReg.d["relay"].stat = None
    mainStyle.assert_not_called()
    toolsStyle.assert_not_called()


@pytest.mark.parametrize(
    ("statusRefraction", "manual", "source", "sourceStat", "expectedText", "expectedStat"),
    [
        (0, False, None, None, "Refraction", None),
        (1, True, None, None, "Refrac Manu", True),
        (1, False, None, None, "Refrac Auto", False),
        (1, False, "onlineWeather", True, "Refrac Auto", True),
        (1, False, "onlineWeather", False, "Refrac Auto", False),
    ],
)
def test_setEnvironDeviceStats_refractionModes(
    mainWindow,
    statusRefraction,
    manual,
    source,
    sourceStat,
    expectedText,
    expectedStat,
):
    mainWindow.app.mount.setting.statusRefraction = statusRefraction
    if source is not None:
        mainWindow.app.dReg.d[source].stat = sourceStat
    mainWindow.mainWindowAddons.environWeather.refractionSource = source
    with mock.patch.object(mainWindow.ui.refracManual, "isChecked", return_value=manual):
        mainWindow.setEnvironDeviceStats()
    assert mainWindow.ui.refractionConnected.text() == expectedText
    assert mainWindow.app.dReg.d["refraction"].stat is expectedStat


@pytest.mark.parametrize(
    ("stat", "color", "enabled"),
    [(None, "grey", False), (True, "green", True), (False, "red", True)],
)
def test_updateDeviceStats_deviceStates(mainWindow, stat, color, enabled):
    ui = QWidget()
    mainWindow.deviceStatGui = {"onlineWeather": ui}
    mainWindow.app.dReg.d["onlineWeather"].stat = stat
    mainWindow.updateDeviceStats()
    assert ui.property("color") == color
    assert ui.isEnabled() is enabled


def test_updateDeviceStats_missingEntry_disablesWidget(mainWindow):
    ui = mock.MagicMock()
    mainWindow.deviceStatGui = {"missing": ui}
    mainWindow.app.dReg.d["missing"] = None
    mainWindow.updateDeviceStats()
    ui.setEnabled.assert_called_once_with(False)
    mainWindow.app.dReg.d.pop("missing")


@pytest.mark.parametrize(
    ("method", "attribute"),
    [
        ("updatePlateSolveStatus", "plateSolveText"),
        ("updateDomeStatus", "domeText"),
        ("updateCameraStatus", "cameraText"),
    ],
)
def test_statusTextMethods_updateLabels(mainWindow, method, attribute):
    getattr(mainWindow, method)("test status")
    assert getattr(mainWindow.ui, attribute).text() == "test status"


def test_updateControllerStatus_enablesOrDisablesControllers(mainWindow):
    mainWindow.updateControllerStatus(True)
    controllers = [
        mainWindow.ui.controller1,
        mainWindow.ui.controller2,
        mainWindow.ui.controller3,
        mainWindow.ui.controller4,
        mainWindow.ui.controller5,
    ]
    assert all(controller.isEnabled() for controller in controllers)
    mainWindow.updateControllerStatus(False)
    assert not any(controller.isEnabled() for controller in controllers)


@pytest.mark.parametrize(("isOnline", "onlineText"), [(True, "Online"), (False, "Offline")])
def test_updateThreadAndOnlineStatus_statusText(mainWindow, isOnline, onlineText):
    mainWindow.app.isOnline = isOnline
    mainWindow.twilightText = "Night"
    mainWindow.diskFreePct = 42
    mainWindow.app.MAX_THREAD_COUNT = 8
    mainWindow.app.mwGlob["workDir"] = Path("tests/work")
    mainWindow.updateThreadAndOnlineStatus()
    title = mainWindow.ui.statusOnlineGroup.title()
    assert onlineText in title
    assert "Night" in title
    assert "42%" in title
    assert "Threads:" in title


def test_updateThreadAndOnlineStatus_emptyTwilightRefreshesCachedStatus(mainWindow):
    mainWindow.app.isOnline = True
    mainWindow.twilightText = ""
    mainWindow.diskFreePct = 42
    with mock.patch.object(mainWindow, "updateTwilightAndDisk") as updateTwilight:
        mainWindow.updateThreadAndOnlineStatus()
    updateTwilight.assert_called_once_with()


def test_updateTwilightAndDisk_calculatesDiskAndTwilight(mainWindow):
    twilight = mock.MagicMock(return_value=1)
    with (
        mock.patch("mw4.gui.mainWindow.mainWindow.dark_twilight_day", return_value=twilight),
        mock.patch.object(shutil, "disk_usage", return_value=(100, 100, 50)),
    ):
        mainWindow.updateTwilightAndDisk()
    assert mainWindow.diskFreePct == 50
    assert mainWindow.twilightText != ""


def test_updateTime_displaysFixedTimeAndTimezone(mainWindow):
    localNow = mock.MagicMock()
    localNow.strftime.return_value = "12:34:56"
    localNow.tzname.return_value = "CEST"
    fixedNow = mock.MagicMock()
    fixedNow.astimezone.return_value = localNow
    with mock.patch("mw4.gui.mainWindow.mainWindow.datetime") as datetime:
        datetime.now.return_value = fixedNow
        mainWindow.updateTime()
    assert mainWindow.ui.timeComputer.text() == "12:34:56"
    assert mainWindow.ui.statusTimeGroup.title() == "TZ: CEST"


@pytest.mark.parametrize(
    ("statusText", "satellite", "initialSatStatus", "shouldEmit", "expectedSatStatus"),
    [
        ("test", False, False, False, False),
        ("test", True, False, True, True),
        ("test", True, True, False, True),
        ("test", False, True, False, False),
    ],
)
def test_updateStatusGUI_satelliteStates(
    mainWindow, statusText, satellite, initialSatStatus, shouldEmit, expectedSatStatus
):
    obs = mock.MagicMock()
    obs.statusText.return_value = statusText
    obsSite = mainWindow.app.dReg.mount.instance.obsSite
    mainWindow.satStatus = initialSatStatus
    with (
        mock.patch.object(mainWindow.app.signals.ui, "playSound") as playSound,
        mock.patch("mw4.gui.mainWindow.mainWindow.changeStyleDynamic"),
        mock.patch.object(
            obsSite.__class__,
            "isFollowingSatellite",
            new_callable=mock.PropertyMock,
            return_value=satellite,
        ),
    ):
        mainWindow.updateStatusGUI(obs)
    assert mainWindow.ui.mountText.text() == statusText
    assert mainWindow.satStatus is expectedSatStatus
    if shouldEmit:
        playSound.emit.assert_called_once_with("SatStartTracking")
    else:
        playSound.emit.assert_not_called()


def test_switchProfile_restartsDevicesAndAppliesConfig(mainWindow):
    app = mainWindow.app
    dReg = app.dReg
    events = []
    newConfig = {"test": 1}
    with (
        mock.patch.object(
            mainWindow.app.timeMgr, "stop", side_effect=lambda: events.append("stopTimer")
        ),
        mock.patch.object(dReg, "stopDevices", side_effect=lambda: events.append("stopDevices")),
        mock.patch.object(
            mainWindow.externalWindows,
            "closeExtendedWindows",
            side_effect=lambda: events.append("closeWindows"),
        ),
        mock.patch.object(
            mainWindow.threadPool,
            "waitForDone",
            side_effect=lambda timeout: events.append("wait") or True,
        ),
        mock.patch.object(
            dReg, "stopMountCommunication", side_effect=lambda: events.append("stopMount")
        ),
        mock.patch.object(app, "initConfig", side_effect=lambda: events.append("initApp")),
        mock.patch.object(
            mainWindow, "initConfig", side_effect=lambda: events.append("initWindow")
        ),
        mock.patch.object(dReg, "startDevices", side_effect=lambda: events.append("startDevices")),
        mock.patch.object(
            mainWindow.app.timeMgr, "start", side_effect=lambda: events.append("startTimer")
        ),
    ):
        mainWindow.switchProfile(newConfig)
    assert app.config is newConfig
    assert events == [
        "stopTimer",
        "stopDevices",
        "closeWindows",
        "wait",
        "stopMount",
        "initApp",
        "initWindow",
        "startDevices",
        "startTimer",
    ]


def test_switchProfile_threadTimeoutLogsWarning(mainWindow):
    with (
        mock.patch.object(mainWindow.app.timeMgr, "stop"),
        mock.patch.object(mainWindow.app.dReg, "stopDevices"),
        mock.patch.object(mainWindow.externalWindows, "closeExtendedWindows"),
        mock.patch.object(mainWindow.threadPool, "waitForDone", return_value=False),
        mock.patch.object(mainWindow.threadPool, "activeThreadCount", return_value=2),
        mock.patch.object(mainWindow.app.dReg, "stopMountCommunication"),
        mock.patch.object(mainWindow.app, "initConfig"),
        mock.patch.object(mainWindow, "initConfig"),
        mock.patch.object(mainWindow.app.dReg, "startDevices"),
        mock.patch.object(mainWindow.app.timeMgr, "start"),
        mock.patch.object(mainWindow.log, "warning") as warning,
    ):
        mainWindow.switchProfile({"test": 1})
    warning.assert_called_once()


def test_loadProfileGUI_invalidFile_returnsWithoutLoading(mainWindow):
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=Path("missing.yaml")),
        mock.patch.object(Path, "is_file", return_value=False),
        mock.patch("mw4.gui.mainWindow.mainWindow.loadConfig") as loadConfig,
    ):
        mainWindow.loadProfileGUI()
    loadConfig.assert_not_called()


def test_loadProfileGUI_validFile_loadsSwitchesAndReports(mainWindow):
    received = []
    profile = Path("test.yaml")
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=profile),
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch(
            "mw4.gui.mainWindow.mainWindow.loadConfig",
            return_value=({"test": 1}, ["warn"], ["note"]),
        ),
        mock.patch.object(mainWindow, "switchProfile") as switchProfile,
        mock.patch.object(mainWindow, "saveProfile") as saveProfile,
    ):
        mainWindow.msg.connect(lambda *args: received.append(args))
        mainWindow.loadProfileGUI()
    switchProfile.assert_called_once_with({"test": 1})
    saveProfile.assert_called_once_with()
    assert [message[0] for message in received] == [1, 0, 2]


def test_saveProfileBase_emptyStem_returnsWithoutSave(mainWindow):
    with (
        mock.patch.object(mainWindow, "storeConfig") as storeConfig,
        mock.patch("mw4.gui.mainWindow.mainWindow.saveConfig") as saveConfig,
    ):
        mainWindow.saveProfileBase(Path(""))
    storeConfig.assert_not_called()
    saveConfig.assert_not_called()


def test_saveProfileBase_validPath_storesAndReports(mainWindow):
    path = Path("profile.yaml")
    received = []
    with (
        mock.patch.object(mainWindow, "storeConfig") as storeConfig,
        mock.patch("mw4.gui.mainWindow.mainWindow.saveConfig") as saveConfig,
    ):
        mainWindow.msg.connect(lambda *args: received.append(args))
        mainWindow.saveProfileBase(path)
    storeConfig.assert_called_once_with()
    saveConfig.assert_called_once_with(path, mainWindow.app.config)
    assert mainWindow.ui.profileName.text() == "profile"
    assert len(received) == 1


def test_saveProfileAs_validPath_savesSelectedFile(mainWindow):
    path = Path("test.yaml")
    with (
        mock.patch.object(MWFileDialog, "getSaveFileName", return_value=path),
        mock.patch.object(mainWindow, "saveProfileBase") as saveBase,
    ):
        mainWindow.saveProfileAs()
    saveBase.assert_called_once_with(path)


def test_saveProfile_usesCurrentProfileName(mainWindow):
    mainWindow.ui.profileName.setText("test")
    with mock.patch.object(mainWindow, "saveProfileBase") as saveBase:
        mainWindow.saveProfile()
    saveBase.assert_called_once_with(mainWindow.app.mwGlob["configDir"] / "test.yaml")


@pytest.mark.parametrize(
    ("command", "method"),
    [("shutdown", "quitSave"), ("shutdown mount", "shutdownMount"), ("boot mount", "bootMount")],
)
def test_remoteCommand_dispatchesSupportedCommands(mainWindow, command, method):
    if command == "shutdown":
        with mock.patch.object(mainWindow, "quitSave") as action:
            mainWindow.remoteCommand(command)
        action.assert_called_once_with()
    else:
        with mock.patch(f"mw4.gui.mainWindow.mainWindow.{method}") as action:
            mainWindow.remoteCommand(command)
        action.assert_called_once_with(mainWindow.app)


def test_remoteCommand_emptyCommandDoesNothing(mainWindow):
    with (
        mock.patch.object(mainWindow, "quitSave") as quitSave,
        mock.patch("mw4.gui.mainWindow.mainWindow.shutdownMount") as shutdownMount,
        mock.patch("mw4.gui.mainWindow.mainWindow.bootMount") as bootMount,
    ):
        mainWindow.remoteCommand("")
    quitSave.assert_not_called()
    shutdownMount.assert_not_called()
    bootMount.assert_not_called()
