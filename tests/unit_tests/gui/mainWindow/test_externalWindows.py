# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.base import packageConfig
from mw4.gui.mainWindow.externalWindows import ExternalWindows
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtWidgets import QWidget
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    packageConfig.isAvailable = True
    window = QWidget()
    window.app = makeApp()
    window.ui = Ui_MainWindow()
    window.ui.setupUi(window)

    func = ExternalWindows(window)
    yield func
    window.app.threadPool.waitForDone(10000)
    qapp.processEvents()


@pytest.fixture(autouse=True)
def resetState(function):
    # Clear every window's instance so tests don't inherit a leftover object.
    for window in function.uiWindows:
        function.uiWindows[window].instance = None
        function.uiWindows[window].token = None
    yield


def test_storeConfigExtendedWindows_storesOnlyOpenWindows(function):
    window = mock.Mock()
    function.uiWindows["showMessageW"].instance = window
    with mock.patch.dict(function.app.config):
        function.storeConfigExtendedWindows()
        stored = {key: function.app.config[key] for key in function.uiWindows}
    window.storeConfig.assert_called_once_with()
    assert stored.pop("showMessageW") is True
    assert not any(stored.values())


@pytest.mark.parametrize(("instance", "run"), [(None, "false"), (mock.Mock(), "true")])
def test_updateWindowsStats_marksButtonOfOpenWindow(function, instance, run):
    function.uiWindows["showMessageW"].instance = instance
    function.updateWindowsStats()
    assert function.uiWindows["showMessageW"].button.property("run") == run
    assert function.uiWindows["showImageW"].button.property("run") == "false"


def test_deleteWindowResource_clears_matching_resource(function):
    token = object()
    function.uiWindows["showImageW"].instance = object()
    function.uiWindows["showImageW"].token = token
    function.deleteWindowResource("showImageW", token)
    assert function.uiWindows["showImageW"].instance is None
    assert function.uiWindows["showImageW"].token is None


def test_deleteWindowResource_stale(function):
    token = object()
    window = object()
    function.uiWindows["showImageW"].instance = window
    function.uiWindows["showImageW"].token = token
    function.deleteWindowResource("showImageW", object())
    assert function.uiWindows["showImageW"].instance is window
    assert function.uiWindows["showImageW"].token is token


def test_buildWindow_createsAndShowsWindow(function, monkeypatch):
    entry = function.uiWindows["showSatelliteMapW"]
    windowClass = mock.Mock()
    monkeypatch.setattr(entry, "windowClass", windowClass)
    function.buildWindow("showSatelliteMapW")
    windowClass.assert_called_once_with(function.app, "SatelliteMapDialog")
    window = windowClass.return_value
    assert entry.instance is window
    assert entry.token is not None
    assert window.method_calls[-2:] == [mock.call.initConfig(), mock.call.showWindow()]
    # the connected slot must release the window
    window.destroyed.connect.call_args.args[0]()
    assert entry.instance is None


def test_replacementSurvivesDeferredDestruction(function, qapp, monkeypatch):
    class TestWindow(QWidget):
        def __init__(self, app, title: str) -> None:
            super().__init__()
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def initConfig(self) -> None:
            pass

        def showWindow(self) -> None:
            self.show()

    entry = function.uiWindows["showImageW"]
    monkeypatch.setattr(entry, "windowClass", TestWindow)
    function.buildWindow("showImageW")
    oldWindow = entry.instance
    function.closeExtendedWindows()
    function.buildWindow("showImageW")
    newWindow = entry.instance
    assert newWindow is not oldWindow

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert entry.instance is newWindow
    assert newWindow.isVisible()

    function.closeExtendedWindows()
    assert not newWindow.isVisible()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert entry.instance is None
    assert entry.token is None


def test_toggleWindow_builds_missing_window(function):
    function.uiWindows["showImageW"].instance = None

    with mock.patch.object(function, "buildWindow") as buildWindow:
        function.toggleWindow("showImageW")
    buildWindow.assert_called_once_with("showImageW")


def test_toggleWindow_closesOpenWindow(function):
    window = mock.Mock()
    function.uiWindows["showImageW"].instance = window
    with mock.patch.object(function, "buildWindow") as buildWindow:
        function.toggleWindow("showImageW")
    window.close.assert_called_once_with()
    buildWindow.assert_not_called()


def test_showExtendedWindows_buildsOnlyEnabledWindows(function, monkeypatch):
    # showSimulatorW is missing in the configuration on purpose
    monkeypatch.setattr(function.app, "config", {"showMessageW": True, "showImageW": False})
    with mock.patch.object(function, "buildWindow") as buildWindow:
        function.showExtendedWindows()
    buildWindow.assert_called_once_with("showMessageW")


def test_closeExtendedWindows_closesEveryOpenWindow(function):
    windows = [mock.Mock(), mock.Mock()]
    function.uiWindows["showMessageW"].instance = windows[0]
    function.uiWindows["showSettingW"].instance = windows[1]
    function.closeExtendedWindows()
    for window in windows:
        window.close.assert_called_once_with()


def test_createWindowTable(function):
    table = function.createWindowTable()
    assert table.keys() == function.uiWindows.keys()
    assert all(entry.instance is None for entry in table.values())
    assert table["showMessageW"].name == "Message"
