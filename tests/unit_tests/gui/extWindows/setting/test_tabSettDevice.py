# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.extWindows.setting.tabSettDevice import SettDevice
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtWidgets import QApplication, QComboBox, QPushButton
from types import SimpleNamespace
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)

    devices = [
        "camera",
        "cover",
        "directWeather",
        "dome",
        "filter",
        "focuser",
        "hidController",
        "lightPanel",
        "measure",
        "plateSolve",
        "power",
        "relay",
        "remote",
        "seeingWeather",
        "sensor1Weather",
        "sensor2Weather",
        "sensor3Weather",
        "sensor4Weather",
        "telescope",
    ]

    for device in devices:
        setattr(mainW.ui, f"{device}Device", QComboBox())
        getattr(mainW.ui, f"{device}Device").addItem("No device")
        if device not in ["directWeather", "measure", "remote"]:
            setattr(mainW.ui, f"{device}Setup", QPushButton())

    mainW.ui.hidDevice = QComboBox()
    mainW.ui.hidDevice.addItem("No device")
    mainW.ui.hidSetup = QPushButton()

    validDevices = [
        "camera",
        "cover",
        "directWeather",
        "dome",
        "filter",
        "focuser",
        "hidController",
        "lightPanel",
        "power",
        "sensor1Weather",
        "sensor2Weather",
        "sensor3Weather",
        "sensor4Weather",
        "telescope",
    ]

    def mockConfigurable():
        for entry in mainW.app.dReg.d.values():
            isValid = entry.name in validDevices
            isValid = isValid and entry.isConfigurable
            isValid = isValid and entry.instance is not None
            if isValid:
                yield entry

    with mock.patch.object(mainW.app.dReg, "configurable", mockConfigurable):
        window = SettDevice(mainW)
    yield window
    mainW.app.threadPool.waitForDone(10000)
    QApplication.processEvents()


def test_createDeviceTable_matchesConfiguredWidgets(function):
    table = function.createDeviceTable()

    assert set(table) == set(function.deviceUi)
    assert table["hidController"]["uiDropDown"] is function.ui.hidDevice
    assert table["hidController"]["uiSetup"] is function.ui.hidSetup
    assert table["directWeather"]["uiSetup"] is None
    assert table["measure"]["uiSetup"] is None
    assert table["remote"]["uiSetup"] is None
    assert table["camera"]["uiDropDown"] is function.ui.cameraDevice


def test_setupIcons_appliesIconToEverySetupButton(function):
    with mock.patch.object(function.parentW, "wIcon") as wIcon:
        function.setupIcons()

    setupButtons = [entry["uiSetup"] for entry in function.deviceUi.values() if entry["uiSetup"]]
    assert wIcon.call_count == len(setupButtons)
    assert all(call.args[1] == "cogs" for call in wIcon.call_args_list)
    assert {call.args[0] for call in wIcon.call_args_list} == set(setupButtons)


def test_setupSignals_connectsControlsAndDeviceSignals(function):
    deviceSignals = SimpleNamespace(deviceConnected=mock.Mock(), deviceDisconnected=mock.Mock())
    instanceWithSignals = SimpleNamespace(signals=deviceSignals)
    entries = [
        SimpleNamespace(name="camera"),
        SimpleNamespace(name="directWeather"),
    ]
    registryEntries = {
        "camera": SimpleNamespace(instance=instanceWithSignals, signals=deviceSignals),
        "directWeather": SimpleNamespace(instance=object()),
    }

    with (
        mock.patch.object(function.app.dReg, "configurable", return_value=entries),
        mock.patch.object(function.app.dReg, "d", registryEntries),
    ):
        function.setupSignals()

    deviceSignals.deviceConnected.connect.assert_called_once_with(function.deviceConnected)
    deviceSignals.deviceDisconnected.connect.assert_called_once_with(function.deviceDisconnected)
    assert id(deviceSignals) in function.signalsToName
    assert function.signalsToName[id(deviceSignals)] == "camera"
    assert function.deviceUi["directWeather"]["uiSetup"] is None


def test_closeEvent_disconnectsMappedDeviceSignals(function):
    deviceSignals = SimpleNamespace(deviceConnected=mock.Mock(), deviceDisconnected=mock.Mock())
    entry = SimpleNamespace(name="camera")
    registryEntry = SimpleNamespace(
        instance=SimpleNamespace(signals=deviceSignals), signals=deviceSignals
    )
    function.signalsToName[id(deviceSignals)] = "camera"

    with (
        mock.patch.object(function.app.dReg, "configurable", return_value=[entry]),
        mock.patch.object(function.app.dReg, "d", {"camera": registryEntry}),
    ):
        function.closeEvent()

    deviceSignals.deviceConnected.disconnect.assert_called_once_with(function.deviceConnected)
    deviceSignals.deviceDisconnected.disconnect.assert_called_once_with(function.deviceDisconnected)


def test_closeEvent_skipsUnmappedSignalsAndInstancesWithoutSignals(function):
    function.signalsToName.clear()
    deviceSignals = SimpleNamespace(deviceConnected=mock.Mock(), deviceDisconnected=mock.Mock())
    entries = [SimpleNamespace(name="camera"), SimpleNamespace(name="dome")]
    registryEntries = {
        "camera": SimpleNamespace(
            instance=SimpleNamespace(signals=deviceSignals), signals=deviceSignals
        ),
        "dome": SimpleNamespace(instance=object()),
    }

    with (
        mock.patch.object(function.app.dReg, "configurable", return_value=entries),
        mock.patch.object(function.app.dReg, "d", registryEntries),
    ):
        function.closeEvent()

    deviceSignals.deviceConnected.disconnect.assert_not_called()
    deviceSignals.deviceDisconnected.disconnect.assert_not_called()


@pytest.mark.parametrize(
    ("framework", "connected", "expectedIndex"),
    [("indi", True, 1), ("alpaca", False, 2)],
)
def test_setupDeviceGui_populatesDriversAndReflectsStatus(
    function, framework, connected, expectedIndex
):
    run = {
        "indi": SimpleNamespace(config=SimpleNamespace(deviceName="mount")),
        "alpaca": SimpleNamespace(config=SimpleNamespace(deviceName="remote mount")),
    }
    entry = SimpleNamespace(
        name="telescope",
        run=run,
        framework=framework,
        stat=connected,
    )
    dropdown = function.deviceUi["telescope"]["uiDropDown"]

    with (
        mock.patch.object(function.app.dReg, "configurable", return_value=[entry]),
        mock.patch.object(function, "applyConnected") as applyConnected,
        mock.patch.object(function, "applyDisconnected") as applyDisconnected,
    ):
        function.setupDeviceGui()

    assert [dropdown.itemText(i) for i in range(dropdown.count())] == [
        "device disabled",
        "indi - mount",
        "alpaca - remote mount",
    ]
    assert dropdown.currentIndex() == expectedIndex
    if connected:
        applyConnected.assert_called_once_with("telescope")
        applyDisconnected.assert_not_called()
    else:
        applyDisconnected.assert_called_once_with("telescope")
        applyConnected.assert_not_called()
    for device, widgets in function.deviceUi.items():
        if device != "telescope":
            assert widgets["uiDropDown"].itemText(0) == "device disabled"


def test_setupDeviceGui_withNoConfigurableEntriesDisablesAllDevices(function):
    with mock.patch.object(function.app.dReg, "configurable", return_value=[]):
        function.setupDeviceGui()

    for widgets in function.deviceUi.values():
        assert widgets["uiDropDown"].count() == 1
        assert widgets["uiDropDown"].itemText(0) == "device disabled"
        assert widgets["uiDropDown"].currentIndex() == 0


def test_updateDeviceGui_updatesDriverSelectionAndDisplayText(function):
    dropdown = function.deviceUi["telescope"]["uiDropDown"]
    dropdown.clear()
    dropdown.addItems(["device disabled", "indi - old name"])
    registryEntry = SimpleNamespace(
        framework="indi",
        run={"indi": SimpleNamespace(config=SimpleNamespace(deviceName="new name"))},
    )
    with mock.patch.object(function.app.dReg, "d", {"telescope": registryEntry}):
        function.updateDeviceGui("telescope")
    assert dropdown.currentIndex() == 1
    assert dropdown.currentText() == "indi - new name"


@pytest.mark.parametrize(
    ("closeResult", "updateExpected"),
    [("ok", True), ("cancel", False)],
)
def test_callPopup_restartsDeviceAndUpdatesOnlyAfterConfirmation(
    function, closeResult, updateExpected
):
    with (
        mock.patch.object(function.app.dReg, "stopDevice") as stopDevice,
        mock.patch.object(function.app.dReg, "startDevice") as startDevice,
        mock.patch(
            "mw4.gui.extWindows.setting.tabSettDevice.DevicePopup.configure",
            return_value={"close": closeResult},
        ) as configure,
        mock.patch.object(function, "updateDeviceGui") as updateDeviceGui,
    ):
        function.callPopup("cover")

    stopDevice.assert_called_once_with("cover")
    configure.assert_called_once_with(function.parentW, "cover")
    startDevice.assert_called_once_with("cover")
    if updateExpected:
        updateDeviceGui.assert_called_once_with("cover")
    else:
        updateDeviceGui.assert_not_called()


@pytest.mark.parametrize(
    ("position", "selection", "deviceName", "expectedFramework", "expectedStart"),
    [
        (0, "device disabled", "unused", "", False),
        (1, "indi - mount", "", "indi", False),
        (1, "alpaca - remote mount", "remote mount", "alpaca", True),
    ],
)
def test_dispatchDriverDropdown_updatesDeviceState(
    function, position, selection, deviceName, expectedFramework, expectedStart
):
    dropdown = function.deviceUi["telescope"]["uiDropDown"]
    dropdown.clear()
    dropdown.addItems(["device disabled", "indi - mount", "alpaca - remote mount"])
    dropdown.setCurrentText(selection)
    instance = SimpleNamespace(framework="previous")
    registryEntry = SimpleNamespace(
        instance=instance,
        run={
            "indi": SimpleNamespace(config=SimpleNamespace(deviceName=deviceName)),
            "alpaca": SimpleNamespace(config=SimpleNamespace(deviceName=deviceName)),
        },
    )
    registry = {"telescope": registryEntry}

    with (
        mock.patch.object(function.app.dReg, "d", registry),
        mock.patch.object(function.app.dReg, "stopDevice") as stopDevice,
        mock.patch.object(function.app.dReg, "startDevice") as startDevice,
        mock.patch.object(function.app.dReg, "setStat") as setStat,
    ):
        function.dispatchDriverDropdown("telescope", position)

    stopDevice.assert_called_once_with("telescope")
    assert instance.framework == expectedFramework
    assert dropdown.property("active") is False
    if position == 0:
        setStat.assert_called_once_with("telescope", None)
    else:
        setStat.assert_not_called()
    if expectedStart:
        startDevice.assert_called_once_with("telescope")
    else:
        startDevice.assert_not_called()


@pytest.mark.parametrize(
    ("methodName", "active"),
    [("applyConnected", True), ("applyDisconnected", False)],
)
def test_connectionStateMethodsSetDropdownProperty(function, methodName, active):
    dropdown = function.deviceUi["dome"]["uiDropDown"]

    getattr(function, methodName)("dome")

    assert dropdown.property("active") is active


@pytest.mark.parametrize(
    ("methodName", "active"),
    [("deviceConnected", True), ("deviceDisconnected", False)],
)
def test_connectionSignalsApplyStateForKnownSender(function, methodName, active):
    signals = function.app.dReg.dome.signals
    function.signalsToName[id(signals)] = "dome"

    with mock.patch.object(function, "sender", return_value=signals):
        getattr(function, methodName)("ignored")

    assert function.deviceUi["dome"]["uiDropDown"].property("active") is active


@pytest.mark.parametrize("methodName", ["deviceConnected", "deviceDisconnected"])
def test_connectionSignalsIgnoreUnknownSender(function, methodName):
    dropdown = function.deviceUi["dome"]["uiDropDown"]
    dropdown.setProperty("active", "unchanged")

    with mock.patch.object(function, "sender", return_value=object()):
        getattr(function, methodName)()

    assert dropdown.property("active") == "unchanged"
