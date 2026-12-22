# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from mw4.gui.mainWaddon.tabPower import Power
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtWidgets import QWidget
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = Power(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


def test_setGuiVersion_variantA(function):
    function.setGuiVersion()
    assert function.version == 1


def test_setGuiVersion_variantB(function):
    function.setGuiVersion(version=2)
    assert function.version == 2


def test_setGuiVersion_variantC(function):
    function.setGuiVersion(version=3)
    assert function.version == 3


def test_updatePowerGui_variantA(function):
    function.setGuiVersion(version=1)
    function.updatePowerGui()


def test_updatePowerGui_variantB(function):
    function.setGuiVersion(version=2)
    function.app.dReg.d["power"].instance.data = {"DEW_LABELS.DEW_CHANNEL_1": 5}
    function.updatePowerGui()
    function.setGuiVersion(version=1)


def test_setDewCycle_variantA(function):
    with mock.patch.object(MWInputDialog, "getInt", return_value=(0, False)):
        assert not function.setDewCycle("1", None)


def test_setDewCycle_variantB(function):
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(0, True)),
        mock.patch.object(function.app.dReg.d["power"].instance, "sendDew", return_value=True),
    ):
        function.ui.dewCycle1.setText("10")
        assert function.setDewCycle("1", None)


def test_togglePowerPort_variantA(function):
    with mock.patch.object(
        function.app.dReg.d["power"].instance, "togglePowerPort", return_value=True
    ):
        function.togglePowerPort("1")


def test_toggleHubUSB_variantA(function):
    with mock.patch.object(
        function.app.dReg.d["power"].instance, "toggleHubUSB", return_value=True
    ):
        function.toggleHubUSB()


def test_togglePortUSB_variantA(function):
    with mock.patch.object(
        function.app.dReg.d["power"].instance, "togglePortUSB", return_value=True
    ):
        function.togglePortUSB("1")


def test_setAdjustableOutput_variantA(function):
    function.ui.adjustableOutput.setText("-")
    with mock.patch.object(MWInputDialog, "getDouble", return_value=(0, False)):
        assert not function.setAdjustableOutput()


def test_setAdjustableOutput_variantB(function):
    function.ui.adjustableOutput.setText("10")
    with mock.patch.object(MWInputDialog, "getDouble", return_value=(0, False)):
        assert not function.setAdjustableOutput()


def test_setAdjustableOutput_variantC(function):
    function.ui.adjustableOutput.setText("10")
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(0, True)),
        mock.patch.object(function.app.dReg.d["power"].instance, "sendAdjustableOutput"),
    ):
        assert function.setAdjustableOutput()


def test_rebootUPB_variantA(function):
    with mock.patch.object(function.app.dReg.d["power"].instance, "reboot") as reboot:
        function.rebootUPB()
        reboot.assert_called_once()
