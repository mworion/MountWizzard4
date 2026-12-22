# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
import webbrowser
from mw4.gui.mainWaddon.tabMount_Command import MountCommand
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtWidgets import QWidget
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.ui.mountHost = mock.MagicMock()
    mainW.ui.mountHost.text.return_value = "192.168.1.1"
    mainW.app.dReg.mount.instance.host = "192.168.1.1"
    window = MountCommand(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


def test_openCommandProtocol_opens_when_supported(function):
    with mock.patch.object(webbrowser, "open", return_value=True) as openBrowser:
        function.openCommandProtocol()
    openBrowser.assert_called_once()


def test_openCommandProtocol_handles_open_failure(function):
    with mock.patch.object(webbrowser, "open", return_value=False) as openBrowser:
        function.openCommandProtocol()
    openBrowser.assert_called_once()


def test_openUpdateTimeDelta_opens_when_supported(function):
    with mock.patch.object(webbrowser, "open", return_value=True) as openBrowser:
        function.openUpdateTimeDelta()
    openBrowser.assert_called_once()


def test_openUpdateTimeDelta_handles_open_failure(function):
    with mock.patch.object(webbrowser, "open", return_value=False) as openBrowser:
        function.openUpdateTimeDelta()
    openBrowser.assert_called_once()


def test_openUpdateFirmware_opens_when_supported(function):
    with mock.patch.object(webbrowser, "open", return_value=True) as openBrowser:
        function.openUpdateFirmware()
    openBrowser.assert_called_once()


def test_openUpdateFirmware_handles_open_failure(function):
    with mock.patch.object(webbrowser, "open", return_value=False) as openBrowser:
        function.openUpdateFirmware()
    openBrowser.assert_called_once()


def test_openMountDocumentation_opens_product_page_for_unknown_product(function):
    function.app.mount.firmware.product = "tester"
    with mock.patch.object(webbrowser, "open", return_value=True):
        function.openMountDocumentation()


def test_openMountDocumentation_opens_manual_for_10micron_product(function):
    function.app.mount.firmware.product = "10micron GM1000HPS"
    with mock.patch.object(webbrowser, "open", return_value=False):
        function.openMountDocumentation()


def test_openMountDocumentation_handles_success_for_10micron_product(function):
    function.app.mount.firmware.product = "10micron GM1000HPS"
    with mock.patch.object(webbrowser, "open", return_value=True):
        function.openMountDocumentation()


def test_commandRaw_handles_failed_status(function):
    with (
        mock.patch("mw4.gui.mainWaddon.tabMount_Command.Connection") as mock_connection,
    ):
        mock_instance = mock.MagicMock()
        mock_instance.communicateRaw.return_value = (True, False, "")
        mock_connection.return_value = mock_instance
        function.commandRaw()


def test_commandRaw_handles_successful_status(function):
    with (
        mock.patch("mw4.gui.mainWaddon.tabMount_Command.Connection") as mock_connection,
    ):
        mock_instance = mock.MagicMock()
        mock_instance.communicateRaw.return_value = (False, True, "")
        mock_connection.return_value = mock_instance
        function.commandRaw()

        assert "Command OK" not in function.ui.commandStatus.toPlainText()


def test_commandRaw_handles_successful_connection(function):
    with (
        mock.patch("mw4.gui.mainWaddon.tabMount_Command.Connection") as mock_connection,
    ):
        mock_instance = mock.MagicMock()
        mock_instance.communicateRaw.return_value = (True, True, "")
        mock_connection.return_value = mock_instance
        function.commandRaw()
