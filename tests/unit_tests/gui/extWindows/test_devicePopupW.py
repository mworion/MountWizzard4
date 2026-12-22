# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import logging
import pytest
from mw4.base.signalsDevices import Signals
from mw4.gui.extWindows.devicePopupW import DevicePopup
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.logic.drivers.frameworks.ascomClass import AscomClass
from pathlib import Path
from PySide6.QtCore import QEventLoop
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QWidget
from unittest import mock


class Parent:
    def __init__(self, makeApp):
        self.app = makeApp()
        self.data = {}
        self.signals = Signals()
        self.deviceType = "telescope"
        self.loadConfig = True


@pytest.fixture(autouse=False, scope="module")
def function(qapp, makeApp):
    widget = MWidget()
    widget.app = makeApp()
    window = DevicePopup(widget, device="telescope")
    window.log = logging.getLogger()
    yield window
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


@pytest.fixture(autouse=True)
def prepareFunctionState(function, makeApp):
    function.app = makeApp()
    function.device = "telescope"
    function.framework = "indi"
    function.returnValues = {"close": "cancel"}
    function.loop = None


@pytest.mark.parametrize(
    ("device", "framework", "plateSolver"),
    [("telescope", "indi", False), ("plateSolve", "astap", True)],
)
def test_initConfig_initializesTabsAndSolvers(function, device, framework, plateSolver):
    function.device = device
    function.framework = framework
    with (
        mock.patch.object(function, "populateTabs") as populate,
        mock.patch.object(function, "selectTabs") as select,
        mock.patch.object(function, "checkApp") as checkApp,
        mock.patch.object(function, "checkIndex") as checkIndex,
        mock.patch.object(function, "show") as show,
    ):
        function.initConfig()
    populate.assert_called_once_with()
    select.assert_called_once_with()
    show.assert_called_once_with()
    assert function.titleBar.windowFixed is True
    if plateSolver:
        checkApp.assert_called_once()
        checkIndex.assert_called_once()
    else:
        checkApp.assert_not_called()
        checkIndex.assert_not_called()


def test_storeConfig_savesSelectedFramework(function):
    function.framework = "indi"

    def readFramework() -> None:
        function.framework = "indi"

    with (
        mock.patch.object(function, "readFramework", side_effect=readFramework),
        mock.patch.object(function, "readTabs") as readTabs,
        mock.patch.object(function, "close") as close,
    ):
        function.storeConfig()
    readTabs.assert_called_once_with()
    close.assert_called_once_with()
    assert function.returnValues["close"] == "ok"
    assert function.app.dReg.telescope.instance.framework == "indi"


@pytest.mark.parametrize(
    ("device", "framework"),
    [("telescope", ""), ("telescope", "indi"), ("plateSolve", "astap")],
)
def test_selectTabs_selectsFrameworkTab(function, device, framework):
    function.device = device
    function.framework = framework
    function.selectTabs()
    assert function.ui.tab.currentIndex() >= 0
    frameworks = function.frameworksWithConfig()
    for index in range(function.ui.tab.count()):
        tab = function.ui.tab.widget(index)
        assert function.ui.tab.isTabVisible(index) is (tab.objectName() in frameworks)


@pytest.mark.parametrize(
    ("device", "framework", "field", "value"),
    [
        ("telescope", "indi", "hostAddress", "localhost"),
        ("plateSolve", "astap", "searchRadius", 30.0),
    ],
)
def test_populateTabs_appliesConfigToWidgets(function, device, framework, field, value):
    function.device = device
    function.framework = framework
    config = function.app.dReg[device].run[framework].config
    setattr(config, field, value)
    if device == "telescope":
        config.showMessage = True
    function.populateTabs()
    if device == "telescope":
        assert function.ui.indiHostAddress.text() == "localhost"
        assert function.ui.indiMessages.isChecked()
    else:
        assert function.ui.astapSearchRadius.value() == 30.0


@pytest.mark.parametrize("framework", ["indi", "astap"])
def test_readTabs_updatesConfigFromWidgets(function, framework):
    function.framework = framework
    if framework == "indi":
        function.device = "telescope"
        function.ui.indiHostAddress.setText("host")
        function.ui.indiPort.setText("10")
        function.ui.indiMessages.setChecked(True)
        function.readTabs()
        config = function.app.dReg.telescope.run["indi"].config
        assert (config.hostAddress, config.port, config.showMessage) == ("host", 10, True)
    else:
        function.device = "plateSolve"
        function.ui.astapSearchRadius.setValue(30.0)
        function.ui.astapTimeout.setValue(60.0)
        function.ui.astapAppPath.setText("/app")
        function.readTabs()
        config = function.app.dReg.plateSolve.run["astap"].config
        assert (config.searchRadius, config.timeout, config.appPath) == (30.0, 60.0, "/app")


def test_readFramework_readsVisibleTabObjectName(function):
    function.ui.tab.setCurrentIndex(
        next(
            index
            for index in range(function.ui.tab.count())
            if function.ui.tab.widget(index).objectName() == "indi"
        )
    )
    function.readFramework()
    assert function.framework == "indi"


def test_updateDeviceNameList_replacesComboItems(function):
    function.updateDeviceNameList("indi", ["test1", "test2"])
    combo = function.discovers["indi"]["deviceList"]
    assert [combo.itemText(index) for index in range(combo.count())] == ["test1", "test2"]


@pytest.mark.parametrize(
    ("framework", "deviceNames", "hostArgs"),
    [
        ("indi", (), True),
        ("indi", ("Test1", "Test2"), True),
        ("sgpro", (), False),
        ("sgpro", ("Test1", "Test2"), False),
        ("hid", (), False),
        ("hid", ("Pro Controller", "Game Pad"), False),
    ],
)
def test_discoverDevices_updatesNameListAndMessages(function, framework, deviceNames, hostArgs):
    if framework == "hid":
        function.device = "hidController"
    elif framework == "indi":
        pass
    else:
        if "sgpro" not in function.app.dReg.telescope.run:
            function.app.dReg.telescope.run["sgpro"] = mock.MagicMock()
    message = mock.MagicMock()
    if framework == "sgpro":
        function.app.dReg.telescope.run["sgpro"].discoverDevices = mock.MagicMock(
            return_value=deviceNames
        )
    elif framework == "hid":
        function.app.dReg.hidController.run["hid"].discoverDevices = mock.MagicMock(
            return_value=deviceNames
        )
    else:
        function.app.dReg.telescope.run["indi"].discoverDevices = mock.MagicMock(
            return_value=deviceNames
        )
    targetInstance = function.app.dReg[function.device].run[framework]
    with (
        mock.patch.object(targetInstance, "discoverDevices", return_value=deviceNames) as discover,
        mock.patch.object(function, "msg", message),
        mock.patch("mw4.gui.extWindows.devicePopupW.changeStyleDynamic") as changeStyle,
    ):
        function.discoverDevices(framework, QWidget())
    if hostArgs:
        discover.assert_called_once()
    else:
        discover.assert_called_once()
    if deviceNames:
        combo = function.discovers[framework]["deviceList"]
        assert combo.count() == len(deviceNames)
        assert function.framework == framework
        assert message.emit.call_count == len(deviceNames)
    else:
        assert message.emit.called
        assert message.emit.call_args.args[0] == 2
    assert changeStyle.call_count == 2


@pytest.mark.parametrize(
    ("framework", "methodName"),
    [
        ("astap", "checkAvailabilityProgram"),
        ("watney", "checkAvailabilityProgram"),
        ("astrometry", "checkAvailabilityProgram"),
    ],
)
def test_checkApp_setsAvailabilityColor(function, framework, methodName):
    availability = mock.MagicMock()
    getattr(availability, methodName).return_value = True
    function.app.dReg.plateSolve.run[framework] = availability
    with (
        mock.patch("mw4.gui.extWindows.devicePopupW.changeStyleDynamic") as changeStyle,
    ):
        function.checkApp(framework, "test")
    getattr(availability, methodName).assert_called_once_with("test")
    changeStyle.assert_called_once()
    assert changeStyle.call_args.args[-1] == "green"


@pytest.mark.parametrize("framework", ["astap", "watney", "astrometry"])
def test_checkIndex_setsAvailabilityColor(function, framework):
    availability = mock.MagicMock()
    availability.checkAvailabilityIndex.return_value = False
    function.app.dReg.plateSolve.run[framework] = availability
    with mock.patch("mw4.gui.extWindows.devicePopupW.changeStyleDynamic") as changeStyle:
        function.checkIndex(framework, "test")
    availability.checkAvailabilityIndex.assert_called_once_with("test")
    changeStyle.assert_called_once()
    assert changeStyle.call_args.args[-1] == "red"


@pytest.mark.parametrize("isDirectory", [False, True])
def test_selectAppPath_updatesOnlyForDirectory(function, isDirectory):
    selected = Path("/test.app")
    function.platesolvers["astap"]["appPath"].setText("/old")
    with (
        mock.patch.object(MWFileDialog, "getExistingDirectory", return_value=selected) as dialog,
        mock.patch.object(Path, "is_dir", return_value=isDirectory),
    ):
        function.selectAppPath("astap")
    dialog.assert_called_once()
    assert function.platesolvers["astap"]["appPath"].text() == (
        str(selected) if isDirectory else "/old"
    )


@pytest.mark.parametrize("isDirectory", [False, True])
def test_selectIndexPath_updatesOnlyForDirectory(function, isDirectory):
    selected = Path("/test.index")
    function.platesolvers["astap"]["indexPath"].setText("/old")
    with (
        mock.patch.object(MWFileDialog, "getExistingDirectory", return_value=selected) as dialog,
        mock.patch.object(Path, "is_dir", return_value=isDirectory),
    ):
        function.selectIndexPath("astap")
    dialog.assert_called_once()
    assert function.platesolvers["astap"]["indexPath"].text() == (
        str(selected) if isDirectory else "/old"
    )


@pytest.mark.parametrize(
    ("device", "initial", "selected"),
    [
        ("telescope", "initial", "selectedDriver"),
        ("camera", "cameraInitial", "cameraDriver"),
    ],
)
def test_selectAscomDriver_selectsDeviceTypeDriver(function, device, initial, selected):
    function.device = device
    function.ui.ascomDevice.setText(initial)
    with mock.patch.object(AscomClass, "selectAscomDriver", return_value=selected) as selectDriver:
        function.selectAscomDriver()
    selectDriver.assert_called_once_with(initial, function.app.dReg[device].instance.DEVICE_TYPE)
    assert function.ui.ascomDevice.text() == selected


@pytest.mark.parametrize("isFile", [False, True])
def test_selectBoltwoodPath_updatesOnlyForFile(function, isFile):
    selected = Path("/test/file.txt")
    function.ui.boltwoodPath.setText("/old/file.txt")
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=selected) as dialog,
        mock.patch.object(Path, "is_file", return_value=isFile),
    ):
        function.selectBoltwoodPath()
    dialog.assert_called_once()
    assert function.ui.boltwoodPath.text() == (str(selected) if isFile else "/old/file.txt")


@pytest.mark.parametrize("loopPresent", [False, True])
def test_closeEvent_quitsLoopWhenPresent(function, loopPresent):
    function.loop = mock.MagicMock(spec=QEventLoop) if loopPresent else None
    with mock.patch.object(MWidget, "closeEvent") as closeEvent:
        function.closeEvent(QCloseEvent())
    closeEvent.assert_called_once()
    if loopPresent:
        function.loop.quit.assert_called_once_with()


@pytest.mark.parametrize("closeValue", ["ok", "cancel"])
def test_exec_runsLoopAndReturnsCloseStatus(function, closeValue):
    function.returnValues["close"] = closeValue
    with (
        mock.patch.object(function, "initConfig") as initConfig,
        mock.patch("mw4.gui.extWindows.devicePopupW.QEventLoop") as eventLoop,
    ):
        loop = mock.MagicMock(spec=QEventLoop)
        eventLoop.return_value = loop
        result = function.exec()
    initConfig.assert_called_once_with()
    loop.exec.assert_called_once_with()
    assert result is (closeValue == "ok")


@pytest.mark.parametrize("closeValue", ["ok", "cancel"])
def test_configure_returnsDialogResult(function, makeApp, closeValue):
    parent = MWidget()
    parent.app = makeApp()

    def execDialog(dialog):
        dialog.returnValues["close"] = closeValue
        return closeValue == "ok"

    with mock.patch.object(DevicePopup, "exec", execDialog):
        result = DevicePopup.configure(parent, "telescope")
    assert result["close"] == closeValue


@pytest.mark.parametrize(
    ("methodName", "dictName"),
    [
        ("createFramework2gui", "framework2gui"),
        ("createPlatesolvers", "platesolvers"),
        ("createDiscovers", "discovers"),
    ],
)
def test_createMappings_matchCurrentGui(function, methodName, dictName):
    created = getattr(function, methodName)()
    current = getattr(function, dictName)
    assert created.keys() == current.keys()


def test_setupSignals_connectsCancelAndOk(function):
    with (
        mock.patch.object(function, "close") as close,
        mock.patch.object(function, "storeConfig") as storeConfig,
    ):
        function.ui.cancel.clicked.disconnect()
        function.ui.ok.clicked.disconnect()
        function.setupSignals()
        function.ui.cancel.click()
        function.ui.ok.click()
    close.assert_called_once_with()
    storeConfig.assert_called_once_with()
