# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.mainWaddon.tabImage_Manage import ImageManage
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from unittest import mock

CONFIG_KEYS = [
    "exposureTime1",
    "binning1",
    "exposureTimeN",
    "binningN",
    "subFrame",
    "focalLength",
    "aperture",
    "focuserStepsize",
    "focuserSteps",
]
CONFIG_VALUES = [2.5, 2, 7.5, 3, 50, 800, 120, 4.25, 30]
CONFIG_DEFAULTS = [1, 1, 1, 1, 100, 100, 100, 100, 100]
DOME_ACTIONS = [
    "domeSlewCW",
    "domeSlewCCW",
    "domeAbortSlew",
    "domeOpenShutter",
    "domeCloseShutter",
]
FOCUS_POSITION = "ABS_FOCUS_POSITION.FOCUS_ABSOLUTE_POSITION"
FILTER_SLOT = "FILTER_SLOT.FILTER_SLOT_VALUE"
INTENSITY = "FLAT_LIGHT_INTENSITY.FLAT_LIGHT_INTENSITY_VALUE"
INTENSITY_MAX = "FLAT_LIGHT_INTENSITY.FLAT_LIGHT_INTENSITY_MAX"
CAN_SET_TEMPERATURE = "CAN_SET_CCD_TEMPERATURE"
TEMPERATURE = "CCD_TEMPERATURE.CCD_TEMPERATURE_VALUE"

displayParams = pytest.mark.parametrize(
    "method, prefix, widgetName",
    [
        ("updateOffset", "CCD_OFFSET.OFFSET", "offsetCam"),
        ("updateGain", "CCD_GAIN.GAIN", "gainCam"),
    ],
)
rangeParams = pytest.mark.parametrize(
    "method, prefix, sender, argument, title, entryText",
    [
        ("setOffset", "CCD_OFFSET.OFFSET", "sendOffset", "offset", "Set offset", "Offset entry: "),
        ("setGain", "CCD_GAIN.GAIN", "sendGain", "gain", "Set gain", "Gain entry: "),
    ],
)


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = ImageManage(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.fixture(autouse=True)
def resetDeviceData(function):
    for deviceName in ("camera", "filter", "cover", "lightPanel", "dome", "focuser"):
        function.app.dReg.d[deviceName].instance.data = {}
    function.app.dReg.d["dome"].stat = False
    function.ui.binning1.setMaximum(9)
    function.ui.binningN.setMaximum(9)


def invertRunPair(buttons, state):
    for button, running in zip(buttons, state, strict=True):
        button.setProperty("run", "false" if running else "true")


def readRunPair(buttons):
    return tuple(button.property("run") == "true" for button in buttons)


@pytest.mark.parametrize(
    "config, expected",
    [(dict(zip(CONFIG_KEYS, CONFIG_VALUES, strict=True)), CONFIG_VALUES), ({}, CONFIG_DEFAULTS)],
    ids=["stored", "defaults"],
)
def test_initConfig_setsWidgetsFromConfig(function, config, expected):
    for key in CONFIG_KEYS:
        getattr(function.ui, key).setValue(9)

    with mock.patch.dict(function.app.config, {"WindowMain": config}):
        function.initConfig()

    assert [getattr(function.ui, key).value() for key in CONFIG_KEYS] == expected


def test_storeConfig_writesWidgetValues(function):
    for key, value in zip(CONFIG_KEYS, CONFIG_VALUES, strict=True):
        getattr(function.ui, key).setValue(value)
    config = {}

    with mock.patch.dict(function.app.config, {"WindowMain": config}):
        function.storeConfig()

    assert config == dict(zip(CONFIG_KEYS, CONFIG_VALUES, strict=True))


def test_setupIcons_assignsIconToEachButton(function):
    with mock.patch.object(function.mainW, "wIcon") as wIcon:
        function.setupIcons()

    assert wIcon.call_args_list == [
        mock.call(function.ui.copyFromTelescopeDriver, "copy"),
        mock.call(function.ui.haltFocuser, "bolt-alt"),
        mock.call(function.ui.moveFocuserIn, "exit-down"),
        mock.call(function.ui.moveFocuserOut, "exit-up"),
        mock.call(function.ui.coverPark, "exit-down"),
        mock.call(function.ui.coverUnpark, "exit-up"),
    ]


@pytest.mark.parametrize(
    "key, enabledGroup",
    [
        (None, None),
        (TEMPERATURE, "GroupCooler"),
        ("CCD_GAIN.GAIN", "GroupGain"),
        ("CCD_OFFSET.OFFSET", "GroupOffset"),
        ("CCD_INFO.CCD_MAX_X", "GroupControlledCamera"),
    ],
)
def test_checkEnableCameraUI_enablesOnlyAvailableGroups(function, key, enabledGroup):
    groups = ["GroupCooler", "GroupGain", "GroupOffset", "GroupControlledCamera"]
    for group in groups:
        getattr(function.ui, group).setEnabled(group != enabledGroup)
    if key is not None:
        function.app.dReg.camera.data[key] = 1

    function.checkEnableCameraUI()

    for group in groups:
        assert getattr(function.ui, group).isEnabled() == (group == enabledGroup)


@displayParams
@pytest.mark.parametrize(
    "value, entries, expected",
    [
        (None, None, ""),
        (0, ["10"], "10"),
        (1, [], "  1"),
        (1, ["10", "20"], "20"),
        (2, ["10", "20"], "20"),
        (5, ["10", "20"], "20"),
        (-1, ["10"], "10"),
    ],
)
def test_updateOffsetAndGain_showsValueOrListEntry(
    function, method, prefix, widgetName, value, entries, expected
):
    widget = getattr(function.ui, widgetName)
    widget.setText("old")
    function.app.dReg.camera.data.update({prefix: value, f"{prefix}_LIST": entries})

    getattr(function, method)()

    assert widget.text() == ("OFF" if method == "updateGain" and value is None else expected)


@pytest.mark.parametrize("coolerOn", [True, False])
def test_updateCooler_showsValuesAndSwitchState(function, coolerOn):
    buttons = (function.ui.coolerOn, function.ui.coolerOff)
    invertRunPair(buttons, (coolerOn, not coolerOn))
    function.app.dReg.camera.data.update(
        {
            TEMPERATURE: -10.5,
            "CCD_COOLER_POWER.CCD_COOLER_VALUE": 45,
            "CCD_COOLER.COOLER_ON": coolerOn,
        }
    )

    function.updateCooler()

    assert function.ui.coolerTemp.text() == "-10.5"
    assert function.ui.coolerPower.text() == "45.0"
    assert readRunPair(buttons) == (coolerOn, not coolerOn)


@pytest.mark.parametrize(
    "data, number, name",
    [
        ({FILTER_SLOT: 2, "FILTER_NAME.FILTER_SLOT_NAME_2": "Green"}, "2", "Green"),
        ({}, "1", "not found"),
    ],
)
def test_updateFilter_showsNumberAndName(function, data, number, name):
    function.ui.filterNumber.setText("old")
    function.ui.filterName.setText("old")
    function.app.dReg.filter.data.update(data)

    function.updateFilter()

    assert function.ui.filterNumber.text() == number
    assert function.ui.filterName.text() == name


@pytest.mark.parametrize("data, expected", [({FOCUS_POSITION: 1234}, "  1234"), ({}, "     0")])
def test_updateFocuser_showsPosition(function, data, expected):
    function.ui.focuserPosition.setText("old")
    function.app.dReg.focuser.data.update(data)

    function.updateFocuser()

    assert function.ui.focuserPosition.text() == expected


def test_updateImagingParam_callsAllUpdateMethods(function):
    names = [
        "checkEnableCameraUI",
        "updateOffset",
        "updateGain",
        "updateCooler",
        "updateFilter",
        "updateFocuser",
    ]
    with mock.patch.multiple(function, **dict.fromkeys(names, mock.DEFAULT)) as updates:
        function.updateImagingParam()

    for name in names:
        updates[name].assert_called_once_with()


def test_updateImagingParam_transfersSettingsToCamera(function):
    expected = {
        "exposureTime1": 2.5,
        "exposureTimeN": 7.5,
        "binning1": 2,
        "binningN": 3,
        "subFrame": 50,
        "focalLength": 800,
    }
    camera = function.app.dReg.camera.instance
    for name, value in expected.items():
        getattr(function.ui, name).setValue(value)
    # the widget signals already updated the camera, so clear it before the call
    for name in expected:
        setattr(camera, name, 0)
    camera.fastDownload = False

    function.updateImagingParam()

    assert {name: getattr(camera, name) for name in expected} == expected
    assert camera.fastDownload is True


@pytest.mark.parametrize("maxBin, expected", [(4, 4), (None, 9), (0, 6)])
def test_updateImagingParam_limitsBinningToCameraMaximum(function, maxBin, expected):
    if maxBin is not None:
        function.app.dReg.camera.data["CCD_BINNING.HOR_BIN_MAX"] = maxBin
        function.app.dReg.camera.data["CCD_BINNING.VERT_BIN_MAX"] = maxBin
    function.ui.binning1.setMaximum(6)
    function.ui.binningN.setMaximum(6)

    function.updateImagingParam()

    assert function.ui.binning1.maximum() == expected
    assert function.ui.binningN.maximum() == expected


@pytest.mark.parametrize("optics", [0, 500])
@pytest.mark.parametrize(
    "pixelX, pixelY, expected",
    [(1, 1, "1"), (4000, 4000, "2"), (1000, 4000, "1"), (8000, 6000, "3")],
)
def test_updateImagingParam_showsOptimalBinning(function, optics, pixelX, pixelY, expected):
    function.ui.aperture.setValue(optics)
    function.ui.focalLength.setValue(optics)
    function.ui.optimalBinning.setText("old")
    function.app.dReg.camera.data.update(
        {"CCD_INFO.CCD_MAX_X": pixelX, "CCD_INFO.CCD_MAX_Y": pixelY}
    )

    function.updateImagingParam()

    assert function.ui.optimalBinning.text() == expected


@pytest.mark.parametrize(
    "data",
    [{}, {CAN_SET_TEMPERATURE: False, TEMPERATURE: 10}, {CAN_SET_TEMPERATURE: True}],
    ids=["noData", "notSupported", "noTemperature"],
)
def test_setCoolerTemp_opensNoDialogIfUnavailable(function, data):
    camera = function.app.dReg.camera.instance
    camera.data.update(data)
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)) as getInt,
        mock.patch.object(camera, "sendCoolerTemp") as send,
    ):
        function.setCoolerTemp()

    getInt.assert_not_called()
    send.assert_not_called()


def test_setCoolerTemp_sendsAcceptedValue(function):
    camera = function.app.dReg.camera.instance
    camera.data.update({CAN_SET_TEMPERATURE: True, TEMPERATURE: 10.6})
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(-15, True)) as getInt,
        mock.patch.object(camera, "sendCoolerTemp") as send,
    ):
        function.setCoolerTemp()

    getInt.assert_called_once_with(
        function.mainW, "Set cooler temperature", "Value (-30..+20):", 10, -30, 20, 1
    )
    send.assert_called_once_with(temperature=-15)


def test_setCoolerTemp_sendsNothingIfCancelled(function):
    camera = function.app.dReg.camera.instance
    camera.data.update({CAN_SET_TEMPERATURE: True, TEMPERATURE: 10})
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(-15, False)),
        mock.patch.object(camera, "sendCoolerTemp") as send,
    ):
        function.setCoolerTemp()

    send.assert_not_called()


@rangeParams
def test_setOffsetAndGain_opensNoDialogWithoutValue(
    function, method, prefix, sender, argument, title, entryText
):
    camera = function.app.dReg.camera.instance
    camera.data[prefix] = None
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(1, True)) as getInt,
        mock.patch.object(MWInputDialog, "getItem", return_value=("1", True)) as getItem,
        mock.patch.object(camera, sender) as send,
    ):
        getattr(function, method)()

    getInt.assert_not_called()
    getItem.assert_not_called()
    send.assert_not_called()


@rangeParams
def test_setOffsetAndGain_sendsIndexOfChosenListEntry(
    function, method, prefix, sender, argument, title, entryText
):
    camera = function.app.dReg.camera.instance
    entries = ["10", "20", "30"]
    camera.data.update(
        {prefix: 1.7, f"{prefix}_LIST": entries, f"{prefix}_MIN": 1, f"{prefix}_MAX": 1}
    )
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("30", True)) as getItem,
        mock.patch.object(MWInputDialog, "getInt", return_value=(1, True)) as getInt,
        mock.patch.object(camera, sender) as send,
    ):
        getattr(function, method)()

    getItem.assert_called_once_with(function.mainW, title, entryText, entries, 1)
    getInt.assert_not_called()
    send.assert_called_once_with(**{argument: 2})


@rangeParams
@pytest.mark.parametrize(
    "limits, dialogArgs",
    [
        ((0, 100), ("Values (   0.. 100):", 1, 0, 100, 5)),
        ((None, None), ("Values:", 1)),
    ],
    ids=["range", "free"],
)
def test_setOffsetAndGain_sendsEnteredNumber(
    function, method, prefix, sender, argument, title, entryText, limits, dialogArgs
):
    camera = function.app.dReg.camera.instance
    camera.data.update(
        {
            prefix: 1.7,
            f"{prefix}_LIST": None,
            f"{prefix}_MIN": limits[0],
            f"{prefix}_MAX": limits[1],
        }
    )
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(42, True)) as getInt,
        mock.patch.object(MWInputDialog, "getItem", return_value=("1", True)) as getItem,
        mock.patch.object(camera, sender) as send,
    ):
        getattr(function, method)()

    getInt.assert_called_once_with(function.mainW, title, *dialogArgs)
    getItem.assert_not_called()
    send.assert_called_once_with(**{argument: 42})


@rangeParams
@pytest.mark.parametrize("entries", [["1"], None], ids=["list", "free"])
def test_setOffsetAndGain_sendsNothingIfCancelled(
    function, method, prefix, sender, argument, title, entryText, entries
):
    camera = function.app.dReg.camera.instance
    camera.data.update({prefix: 1, f"{prefix}_LIST": entries})
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("1", False)),
        mock.patch.object(MWInputDialog, "getInt", return_value=(1, False)),
        mock.patch.object(camera, sender) as send,
    ):
        getattr(function, method)()

    send.assert_not_called()


@pytest.mark.parametrize(
    "method, dialog", [("setFilterNumber", "getInt"), ("setFilterName", "getItem")]
)
def test_setFilter_opensNoDialogWithoutSlot(function, method, dialog):
    filterWheel = function.app.dReg.filter.instance
    filterWheel.data[FILTER_SLOT] = None
    with (
        mock.patch.object(MWInputDialog, dialog, return_value=(1, True)) as openDialog,
        mock.patch.object(filterWheel, "sendFilterNumber") as send,
    ):
        getattr(function, method)()

    openDialog.assert_not_called()
    send.assert_not_called()


@pytest.mark.parametrize(
    "method, dialog, value",
    [("setFilterNumber", "getInt", 2), ("setFilterName", "getItem", "Red")],
)
def test_setFilter_sendsNothingIfCancelled(function, method, dialog, value):
    filterWheel = function.app.dReg.filter.instance
    filterWheel.data.update({FILTER_SLOT: 1, "FILTER_NAME.FILTER_SLOT_NAME_1": "Red"})
    with (
        mock.patch.object(MWInputDialog, dialog, return_value=(value, False)),
        mock.patch.object(filterWheel, "sendFilterNumber") as send,
    ):
        getattr(function, method)()

    send.assert_not_called()


@pytest.mark.parametrize("start, end", [(0, 1), (1, 2)], ids=["alpaca", "indi"])
def test_setFilterNumber_sendsNumberFromSlotRange(function, start, end):
    filterWheel = function.app.dReg.filter.instance
    filterWheel.data[FILTER_SLOT] = 1.7
    for slot in (start, end):
        filterWheel.data[f"FILTER_NAME.FILTER_SLOT_NAME_{slot}"] = f"filter{slot}"
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(end, True)) as getInt,
        mock.patch.object(filterWheel, "sendFilterNumber") as send,
    ):
        function.setFilterNumber()

    getInt.assert_called_once_with(
        function.mainW, "Set filter number", f"Value ({start}..{end}):", 1, start, end, 1
    )
    send.assert_called_once_with(filterNumber=end)


def test_setFilterNumber_sendsNumberWithoutFilterNames(function):
    filterWheel = function.app.dReg.filter.instance
    filterWheel.data[FILTER_SLOT] = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(filterWheel, "sendFilterNumber") as send,
    ):
        function.setFilterNumber()

    send.assert_called_once_with(filterNumber=10)


def test_setFilterName_offersNamesWithActualFilterSelected(function):
    filterWheel = function.app.dReg.filter.instance
    filterWheel.data.update(
        {
            FILTER_SLOT: 2.7,
            "FILTER_NAME.FILTER_SLOT_NAME_1": "Red",
            "FILTER_NAME.FILTER_SLOT_NAME_2": "Green",
        }
    )
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("Red", True)) as getItem,
        mock.patch.object(filterWheel, "sendFilterNumber"),
    ):
        function.setFilterName()

    getItem.assert_called_once_with(
        function.mainW, "Set filter", "Filter Name: ", ["Red", "Green"], 1
    )


@pytest.mark.parametrize("firstSlot", [0, 1], ids=["alpaca", "indi"])
@pytest.mark.parametrize("name, position", [("Red", 0), ("Green", 1)])
def test_setFilterName_sendsSlotOfChosenName(function, firstSlot, name, position):
    filterWheel = function.app.dReg.filter.instance
    filterWheel.data.update(
        {
            FILTER_SLOT: 1,
            f"FILTER_NAME.FILTER_SLOT_NAME_{firstSlot}": "Red",
            f"FILTER_NAME.FILTER_SLOT_NAME_{firstSlot + 1}": "Green",
        }
    )
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=(name, True)),
        mock.patch.object(filterWheel, "sendFilterNumber") as send,
    ):
        function.setFilterName()

    send.assert_called_once_with(filterNumber=firstSlot + position)


@pytest.mark.parametrize(
    "method, deviceName, command, arguments",
    [
        ("setCoolerOn", "camera", "sendCoolerSwitch", {"coolerOn": True}),
        ("setCoolerOff", "camera", "sendCoolerSwitch", {"coolerOn": False}),
        ("setCoverPark", "cover", "closeCover", {}),
        ("setCoverUnpark", "cover", "openCover", {}),
        ("setCoverHalt", "cover", "haltCover", {}),
        ("haltFocuser", "focuser", "halt", {}),
        ("switchLightPanelOn", "lightPanel", "lightOn", {}),
        ("switchLightPanelOff", "lightPanel", "lightOff", {}),
    ],
)
def test_deviceButtons_sendCommandToDevice(function, method, deviceName, command, arguments):
    device = function.app.dReg.d[deviceName].instance
    with mock.patch.object(device, command) as send:
        getattr(function, method)()

    send.assert_called_once_with(**arguments)


@pytest.mark.parametrize(
    "value, state", [(True, (True, False)), (False, (False, True)), (None, (False, False))]
)
def test_updateCoverStatGui_showsParkState(function, value, state):
    buttons = (function.ui.coverPark, function.ui.coverUnpark)
    invertRunPair(buttons, state)
    function.app.dReg.cover.data["CAP_PARK.PARK"] = value

    function.updateCoverStatGui()

    assert readRunPair(buttons) == state


@pytest.mark.parametrize("data, expected", [({"Status.Cover": "Open"}, "Open"), ({}, "-")])
def test_updateCoverStatGui_showsStatusText(function, data, expected):
    function.ui.coverStatusText.setText("old")
    function.app.dReg.cover.data.update(data)

    function.updateCoverStatGui()

    assert function.ui.coverStatusText.text() == expected


@pytest.mark.parametrize(
    "value, state", [(True, (True, False)), (False, (False, True)), (None, (False, False))]
)
def test_updateLightPanelGui_showsSwitchState(function, value, state):
    buttons = (function.ui.lightPanelOn, function.ui.lightPanelOff)
    invertRunPair(buttons, state)
    function.app.dReg.lightPanel.data["FLAT_LIGHT_CONTROL.FLAT_LIGHT_ON"] = value

    function.updateLightPanelGui()

    assert readRunPair(buttons) == state


@pytest.mark.parametrize("data, expected", [({INTENSITY: 128}, "128"), ({}, "")])
def test_updateLightPanelGui_showsIntensity(function, data, expected):
    function.ui.lightPanelIntensity.setText("old")
    function.app.dReg.lightPanel.data.update(data)

    function.updateLightPanelGui()

    assert function.ui.lightPanelIntensity.text() == expected


@pytest.mark.parametrize(
    "method, data, expected",
    [
        ("moveFocuserIn", {FOCUS_POSITION: 1000}, 950),
        ("moveFocuserOut", {FOCUS_POSITION: 1000}, 1050),
        ("moveFocuserOut", {}, 50),
    ],
)
def test_moveFocuser_movesByConfiguredSteps(function, method, data, expected):
    focuser = function.app.dReg.focuser.instance
    focuser.data.update(data)
    function.ui.focuserSteps.setValue(50)
    with mock.patch.object(focuser, "move") as move:
        getattr(function, method)()

    move.assert_called_once_with(position=expected)


@pytest.mark.parametrize(
    "data, dialogArgs",
    [
        ({INTENSITY: 10, INTENSITY_MAX: 100}, ("Value (0..100):", 10, 0, 100, 1)),
        ({}, ("Value (0..255):", 0, 0, 255, 1)),
    ],
    ids=["deviceLimits", "defaults"],
)
def test_setLightPanelIntensity_sendsAndShowsAcceptedValue(function, data, dialogArgs):
    lightPanel = function.app.dReg.lightPanel.instance
    lightPanel.data.update(data)
    function.ui.lightPanelIntensity.setText("old")
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(42, True)) as getInt,
        mock.patch.object(lightPanel, "lightIntensity") as send,
    ):
        function.setLightPanelIntensity()

    getInt.assert_called_once_with(function.mainW, "Set intensity", *dialogArgs)
    send.assert_called_once_with(42)
    assert function.ui.lightPanelIntensity.text() == "42"


def test_setLightPanelIntensity_changesNothingIfCancelled(function):
    lightPanel = function.app.dReg.lightPanel.instance
    lightPanel.data[INTENSITY] = 10
    function.ui.lightPanelIntensity.setText("old")
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(42, False)),
        mock.patch.object(lightPanel, "lightIntensity") as send,
    ):
        function.setLightPanelIntensity()

    send.assert_not_called()
    assert function.ui.lightPanelIntensity.text() == "old"


@pytest.mark.parametrize(
    "motion, state",
    [
        ((True, True), (True, True)),
        ((True, False), (True, False)),
        ((False, True), (False, True)),
        ((False, False), (False, False)),
        ((None, None), (False, False)),
    ],
)
def test_updateDomeGui_showsSlewDirection(function, motion, state):
    buttons = (function.ui.domeSlewCW, function.ui.domeSlewCCW)
    invertRunPair(buttons, state)
    function.app.dReg.dome.data.update(
        {"DOME_MOTION.DOME_CW": motion[0], "DOME_MOTION.DOME_CCW": motion[1]}
    )

    function.updateDomeGui()

    assert readRunPair(buttons) == state


@pytest.mark.parametrize(
    "data, expected", [({"ABS_DOME_POSITION.DOME_ABSOLUTE_POSITION": 123.4}, "123"), ({}, "")]
)
def test_updateDomeGui_showsAzimuth(function, data, expected):
    function.ui.domeAzimuth.setText("old")
    function.app.dReg.dome.data.update(data)

    function.updateDomeGui()

    assert function.ui.domeAzimuth.text() == expected


@pytest.mark.parametrize(
    "value, state", [(True, (True, False)), (False, (False, True)), (None, (False, False))]
)
def test_updateShutterStatGui_showsShutterState(function, value, state):
    buttons = (function.ui.domeOpenShutter, function.ui.domeCloseShutter)
    invertRunPair(buttons, state)
    function.app.dReg.dome.data["DOME_SHUTTER.SHUTTER_OPEN"] = value

    function.updateShutterStatGui()

    assert readRunPair(buttons) == state


@pytest.mark.parametrize("status, expected", [("Opening", "Opening"), ("", "old"), (None, "old")])
def test_updateShutterStatGui_showsOnlyAvailableStatus(function, status, expected):
    function.ui.domeShutterStatusText.setText("old")
    function.app.dReg.dome.data["Status.Shutter"] = status

    function.updateShutterStatGui()

    assert function.ui.domeShutterStatusText.text() == expected


@pytest.mark.parametrize("online", [True, False])
@pytest.mark.parametrize(
    "method, command",
    [
        ("domeSlewCW", "slewCW"),
        ("domeSlewCCW", "slewCCW"),
        ("domeAbortSlew", "abortSlew"),
        ("domeOpenShutter", "openShutter"),
        ("domeCloseShutter", "closeShutter"),
    ],
)
def test_domeButtons_sendCommandOnlyIfOnline(function, method, command, online):
    function.app.dReg.dome.stat = online
    with mock.patch.object(function.app.dReg.dome.instance, command) as send:
        getattr(function, method)()

    assert send.call_args_list == ([mock.call()] if online else [])


@pytest.mark.parametrize(
    "online, turnVal, openVal, expected",
    [
        (False, 0, 0, []),
        (False, 128, 128, []),
        (True, 128, 128, ["domeAbortSlew"]),
        (True, 0, 0, ["domeSlewCCW", "domeOpenShutter"]),
        (True, 255, 255, ["domeSlewCW", "domeCloseShutter"]),
    ],
)
def test_domeMoveHid_triggersOnlyMatchingActions(function, online, turnVal, openVal, expected):
    function.app.dReg.dome.stat = online
    with mock.patch.multiple(function, **dict.fromkeys(DOME_ACTIONS, mock.DEFAULT)) as actions:
        function.domeMoveHid(turnVal, openVal)

    for name in DOME_ACTIONS:
        assert actions[name].call_args_list == ([mock.call()] if name in expected else [])
