# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
import re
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


@pytest.mark.parametrize(
    ("method", "page", "text"),
    [
        ("openCommandProtocol", "manuals/command-protocol.pdf", "command protocol opened"),
        ("openUpdateTimeDelta", "updatetime.html", "update time delta opened"),
        ("openUpdateFirmware", "updatefirmware.html", "update firmware opened"),
        ("openMountDocumentation", "manuals/GM1000HPS-en.pdf", "mount manual opened"),
    ],
)
@pytest.mark.parametrize("success", [True, False])
def test_openPage_opensMountUrlAndReportsResult(function, method, page, text, success):
    mount = function.app.dReg.mount.instance
    with (
        mock.patch.object(mount.config, "hostAddress", "192.168.1.1"),
        mock.patch.object(mount.firmware, "product", "10micron GM1000HPS"),
        mock.patch.object(webbrowser, "open", return_value=success) as openBrowser,
        mock.patch.object(function, "msg") as msg,
    ):
        getattr(function, method)()
    openBrowser.assert_called_once_with(f"http://192.168.1.1/{page}", new=0)
    expected = (0, "System", "Mount", text) if success else (2, "System", "Mount", "Browser failed")
    msg.emit.assert_called_once_with(*expected)


def test_openMountDocumentation_reportsUnknownProductWithoutBrowser(function):
    with (
        mock.patch.object(function.app.dReg.mount.instance.firmware, "product", "tester"),
        mock.patch.object(webbrowser, "open") as openBrowser,
        mock.patch.object(function, "msg") as msg,
    ):
        function.openMountDocumentation()
    openBrowser.assert_not_called()
    msg.emit.assert_called_once_with(2, "System", "Mount", "Browser failed")


@pytest.mark.parametrize(
    ("result", "status"),
    [
        ((True, True, "2.20#"), r"Command OK\nReceive OK, took \d+\.\d{3}s"),
        ((True, False, "Timeout"), r"Command OK\nReceive Timeout, took \d+\.\d{3}s"),
        ((False, False, "Socket error"), r"Receive Socket error, took \d+\.\d{3}s"),
    ],
)
def test_commandRaw_showsStatusAndResponse(function, result, status):
    function.ui.commandInput.setText(":GVN#")
    function.ui.commandOutput.setPlainText("old output")
    with mock.patch("mw4.gui.mainWaddon.tabMount_Command.Connection") as connection:
        connection.return_value.communicateRaw.return_value = result
        function.commandRaw()
    connection.return_value.communicateRaw.assert_called_once_with(":GVN#")
    assert re.fullmatch(status, function.ui.commandStatus.toPlainText())
    assert function.ui.commandOutput.toPlainText() == f"{result[2]}\n"
