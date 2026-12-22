# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.base import packageConfig
from mw4.gui.mainWindow.externalWindows import ExternalWindow, ExternalWindows
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import QPushButton, QWidget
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


def test_storeConfig_writes_extended_window_config(function):
    class Test:
        def storeConfig(self):
            return

    function.uiWindows["showMessageW"].instance = Test()
    function.storeConfigExtendedWindows()


def test_updateWindowsStats_with_no_instance(function):
    function.uiWindows["showMessageW"].instance = None
    function.updateWindowsStats()


def test_updateWindowsStats_with_instance(function):
    function.uiWindows["showMessageW"].instance = 1
    function.updateWindowsStats()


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


def test_buildWindow_creates_configured_window(function):
    class Destroyed:
        def connect(self, a):
            return

    class Test:
        def __init__(self, app, title):
            self.app = app
            self.title = title

        destroyed = Destroyed()

        @staticmethod
        def initConfig():
            return

        @staticmethod
        def showWindow():
            return

    function.uiWindows["showSatelliteMapW"].windowClass = Test
    function.buildWindow("showSatelliteMapW")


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


def test_toggleWindow_closes_existing_window(function):
    class Test(QObject):
        destroyed = Signal()

        @staticmethod
        def close():
            return

    function.uiWindows["showImageW"].instance = Test()
    with mock.patch.object(function, "buildWindow"):
        function.toggleWindow("showImageW")


def test_showExtendedWindows_builds_configured_window(function):
    function.app.config = {}
    test = function.uiWindows
    function.uiWindows = {"showSimulatorW": True}
    function.app.config["showMessageW"] = True
    with mock.patch.object(function, "buildWindow"):
        function.showExtendedWindows()
    function.uiWindows = test


def test_showExtendedWindows_skips_disabled_window(function):
    test = function.uiWindows
    function.uiWindows = {"showMessageW": True}
    function.app.config["showMessageW"] = False
    with mock.patch.object(function, "buildWindow"):
        function.showExtendedWindows()
    function.uiWindows = test


def test_showExtendedWindows_hides_disabled_window(function):
    test = function.uiWindows
    function.uiWindows = {"showMessageW": True}
    function.app.config["showMessageW"] = True
    with mock.patch.object(function, "buildWindow"):
        function.showExtendedWindows()
    function.app.config["showMessageW"] = False
    function.uiWindows = test


def test_closeExtendedWindows_closes_window_instance(function):
    class Test:
        @staticmethod
        def close():
            return

    test = function.uiWindows
    function.uiWindows = {"showMessageW": ExternalWindow(QPushButton(), "", Test, Test())}
    function.closeExtendedWindows()
    function.uiWindows = test


def test_closeExtendedWindows_keeps_class_without_instance(function):
    test = function.uiWindows
    function.uiWindows = {"showMessageW": ExternalWindow(QPushButton(), "", QWidget)}
    function.closeExtendedWindows()
    function.uiWindows = test


def test_createWindowTable(function):
    table = function.createWindowTable()
    assert table.keys() == function.uiWindows.keys()
    assert all(entry.instance is None for entry in table.values())
    assert table["showMessageW"].name == "Message"
