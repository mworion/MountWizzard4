# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from mw4.gui.mainWaddon.tabMount import Mount
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    class TestAddOns:
        def __init__(self):
            self.addons = {"MountSett": mock.Mock()}

    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.mainWindowAddons = TestAddOns()
    window = Mount(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.mark.parametrize("config", [{}, {"coordsJ2000": True, "coordsJNow": True}])
def test_initConfig_setsCoordinateChoices(function, config):
    function.app.config["WindowMain"] = config
    with (
        mock.patch.object(function.ui.coordsJ2000, "setChecked") as mockJ2000,
        mock.patch.object(function.ui.coordsJNow, "setChecked") as mockJNow,
        mock.patch.object(function, "setHidIcons") as mockSetHidIcons,
    ):
        function.initConfig()
    mockJ2000.assert_called_once_with(config.get("coordsJ2000", False))
    mockJNow.assert_called_once_with(config.get("coordsJNow", False))
    mockSetHidIcons.assert_called_once_with()


def test_initConfig_usesMissingWindowConfig(function):
    del function.app.config["WindowMain"]
    with (
        mock.patch.object(function.ui.coordsJ2000, "setChecked") as mockJ2000,
        mock.patch.object(function.ui.coordsJNow, "setChecked") as mockJNow,
        mock.patch.object(function, "setHidIcons") as mockSetHidIcons,
    ):
        function.initConfig()
    mockJ2000.assert_called_once_with(False)
    mockJNow.assert_called_once_with(False)
    mockSetHidIcons.assert_called_once_with()


def test_storeConfig_savesCoordinateChoices(function):
    function.app.config["WindowMain"] = {}
    function.ui.coordsJ2000.setChecked(True)
    function.ui.coordsJNow.setChecked(False)
    function.storeConfig()
    assert function.app.config["WindowMain"] == {
        "coordsJ2000": True,
        "coordsJNow": False,
    }


@pytest.mark.parametrize(
    ("method", "value"),
    [
        ("changeTrackingHid", 0b00000100),
        ("changeParkHid", 0b00000001),
        ("flipMountHid", 0b00000010),
        ("stopHid", 0b00001000),
    ],
)
def test_hidCommands_dispatchMatchingButton(function, method, value):
    target = {
        "changeTrackingHid": "changeTracking",
        "changeParkHid": "changePark",
        "flipMountHid": "flipMount",
        "stopHid": "stop",
    }[method]
    with mock.patch.object(function, target) as mockCommand:
        getattr(function, method)(value)
    mockCommand.assert_called_once_with()


@pytest.mark.parametrize(
    ("method", "value"),
    [
        ("changeTrackingHid", 0),
        ("changeParkHid", 0),
        ("flipMountHid", 0),
        ("stopHid", 0),
    ],
)
def test_hidCommands_ignoreUnmatchedButton(function, method, value):
    target = {
        "changeTrackingHid": "changeTracking",
        "changeParkHid": "changePark",
        "flipMountHid": "flipMount",
        "stopHid": "stop",
    }[method]
    with mock.patch.object(function, target) as mockCommand:
        getattr(function, method)(value)
    mockCommand.assert_not_called()


@pytest.mark.parametrize(
    ("status", "method", "success", "message"),
    [
        (0, "stopTracking", True, (0, "Mount", "Command", "Stopped tracking")),
        (0, "stopTracking", False, (2, "Mount", "Command", "Cannot stop tracking")),
        (1, "startTracking", True, (0, "Mount", "Command", "Started tracking")),
        (1, "startTracking", False, (2, "Mount", "Command", "Cannot start tracking")),
    ],
)
def test_changeTracking_emitsCommandResult(function, status, method, success, message):
    function.app.mount.obsSite.status = status
    with (
        mock.patch.object(function.app.mount.obsSite, method, return_value=success) as mockMethod,
        mock.patch.object(function, "msg", mock.Mock()) as mockMsg,
    ):
        function.changeTracking()
    mockMethod.assert_called_once_with()
    mockMsg.emit.assert_called_once_with(*message)


@pytest.mark.parametrize(
    ("status", "method", "success", "message"),
    [
        (5, "unpark", True, (0, "Mount", "Command", "Mount unpark")),
        (5, "unpark", False, (2, "Mount", "Command", "Cannot unpark mount")),
        (1, "park", True, (0, "Mount", "Command", "Mount park")),
        (1, "park", False, (2, "Mount", "Command", "Cannot park mount")),
    ],
)
def test_changePark_emitsCommandResult(function, status, method, success, message):
    function.app.mount.obsSite.status = status
    with (
        mock.patch.object(function.app.mount.obsSite, method, return_value=success) as mockMethod,
        mock.patch.object(function, "msg", mock.Mock()) as mockMsg,
    ):
        function.changePark()
    mockMethod.assert_called_once_with()
    mockMsg.emit.assert_called_once_with(*message)


@pytest.mark.parametrize(
    ("method", "success", "successMessage", "failureMessage"),
    [
        ("setLunarTracking", True, "Tracking set to Lunar", "Cannot set tracking to Lunar"),
        ("setLunarTracking", False, "Tracking set to Lunar", "Cannot set tracking to Lunar"),
        (
            "setSiderealTracking",
            True,
            "Tracking set to Sidereal",
            "Cannot set tracking to Sidereal",
        ),
        (
            "setSiderealTracking",
            False,
            "Tracking set to Sidereal",
            "Cannot set tracking to Sidereal",
        ),
        ("setSolarTracking", True, "Tracking set to Solar", "Cannot set tracking to Solar"),
        ("setSolarTracking", False, "Tracking set to Solar", "Cannot set tracking to Solar"),
    ],
)
def test_setTrackingMode_emitsCommandResult(
    function,
    method,
    success,
    successMessage,
    failureMessage,
):
    guiMethod = {
        "setLunarTracking": "setLunarTracking",
        "setSiderealTracking": "setSiderealTracking",
        "setSolarTracking": "setSolarTracking",
    }[method]
    with (
        mock.patch.object(
            function.app.mount.setting,
            method,
            return_value=success,
        ) as mockMethod,
        mock.patch.object(function, "msg", mock.Mock()) as mockMsg,
    ):
        getattr(function, guiMethod)()
    mockMethod.assert_called_once_with()
    expected = (
        (0, "Mount", "Command", successMessage)
        if success
        else (2, "Mount", "Command", failureMessage)
    )
    mockMsg.emit.assert_called_once_with(*expected)


@pytest.mark.parametrize(
    ("success", "message"),
    [
        (True, (0, "Mount", "Command", "Mount flipped")),
        (False, (2, "Mount", "Command", "Cannot flip mount")),
    ],
)
def test_flipMount_emitsCommandResult(function, success, message):
    with (
        mock.patch.object(function.app.mount.obsSite, "flip", return_value=success) as mockFlip,
        mock.patch.object(function, "msg", mock.Mock()) as mockMsg,
    ):
        function.flipMount()
    mockFlip.assert_called_once_with()
    mockMsg.emit.assert_called_once_with(*message)


@pytest.mark.parametrize(
    ("success", "message"),
    [
        (True, (0, "Mount", "Command", "Mount stopped")),
        (False, (2, "Mount", "Command", "Cannot stop mount")),
    ],
)
def test_stop_emitsCommandResult(function, success, message):
    with (
        mock.patch.object(function.app.mount.obsSite, "stop", return_value=success) as mockStop,
        mock.patch.object(function, "msg", mock.Mock()) as mockMsg,
    ):
        function.stop()
    mockStop.assert_called_once_with()
    mockMsg.emit.assert_called_once_with(*message)


@pytest.mark.parametrize("status", [0, 1, 2])
def test_setHidIcon_usesStatusColor(function, status):
    ui = mock.Mock()
    pixmap = mock.Mock()
    scaledPixmap = mock.Mock()
    pixmap.scaled.return_value = scaledPixmap
    color = [function.mainW.M_PRIM2, function.mainW.M_TER, function.mainW.M_GREEN][status]
    with mock.patch(
        "mw4.gui.mainWaddon.tabMount.svg2pixmap",
        return_value=pixmap,
    ) as mockSvg:
        function.setHidIcon(ui, status=status)
    mockSvg.assert_called_once_with("assets/icon/controller.svg", color)
    pixmap.scaled.assert_called_once_with(16, 16)
    ui.setPixmap.assert_called_once_with(scaledPixmap)


@pytest.mark.parametrize(
    ("connected", "featureFlags", "expectedStatuses"),
    [
        (False, [True, True, True, True, True], [0, 0, 0, 0, 0]),
        (True, [False, True, False, True, False], [1, 2, 1, 2, 1]),
        (True, [True, True, True, True, True], [2, 2, 2, 2, 2]),
    ],
)
def test_setHidIcons_mapsConnectionAndFeatures(
    function,
    connected,
    featureFlags,
    expectedStatuses,
):
    config = function.app.dReg.hidController.instance.config
    names = ["moveAltAz", "moveRaDec", "tracking", "parkStop", "dome"]
    function.app.dReg.hidController.stat = connected
    for name, enabled in zip(names, featureFlags, strict=True):
        setattr(config, name, enabled)

    with mock.patch.object(function, "setHidIcon") as mockSetHidIcon:
        function.setHidIcons()

    widgets = [
        function.ui.controller1,
        function.ui.controller2,
        function.ui.controller3,
        function.ui.controller4,
        function.ui.controller5,
    ]
    assert mockSetHidIcon.call_args_list == [
        mock.call(widget, status) for widget, status in zip(widgets, expectedStatuses, strict=True)
    ]
