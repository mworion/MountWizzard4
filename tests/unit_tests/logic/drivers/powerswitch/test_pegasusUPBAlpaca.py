# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.base.signalsDevices import Signals
from mw4.logic.drivers.powerswitch.pegasusUPBAlpaca import PegasusUPBAlpaca
from typing import ClassVar
from unittest import mock


class Parent:
    def __init__(self, app):
        self.app = app

    data: ClassVar = {}
    DEVICE_TYPE = "switch"
    deviceType = "switch"
    signals = Signals()
    loadConfig = True


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    func = PegasusUPBAlpaca(parent=Parent(makeApp()))
    func.device = mock.MagicMock()
    yield func


def test_pollData_variantA(function):
    with (
        mock.patch.object(function, "getDeviceProp", return_value=15),
        mock.patch.object(function, "callDeviceMethod", return_value=True),
        mock.patch.object(function, "storePropertyToData"),
    ):
        function.pollData()


def test_pollData_variantB(function):
    with (
        mock.patch.object(function, "getDeviceProp", return_value=21),
        mock.patch.object(function, "callDeviceMethod", return_value=1.0),
        mock.patch.object(function, "storePropertyToData"),
    ):
        function.pollData()


def test_togglePowerPort_variantA(function):
    while not function.commandQueue.empty():
        function.commandQueue.get_nowait()
    function.togglePowerPort("1")
    assert not function.commandQueue.empty()


def test_toggleHubUSB_variantA(function):
    function.toggleHubUSB()


def test_togglePortUSB_variantA(function):
    with mock.patch.object(function, "getDeviceProp", return_value=15):
        while not function.commandQueue.empty():
            function.commandQueue.get_nowait()
        function.togglePortUSB("1")
        assert function.commandQueue.empty()


def test_togglePortUSB_variantB(function):
    with mock.patch.object(function, "getDeviceProp", return_value=21):
        while not function.commandQueue.empty():
            function.commandQueue.get_nowait()
        function.togglePortUSB("1")
        assert not function.commandQueue.empty()


def test_sendDew_variantA(function):
    with mock.patch.object(function, "getDeviceProp", return_value=15):
        while not function.commandQueue.empty():
            function.commandQueue.get_nowait()
        function.sendDew("A", 10)
        assert function.commandQueue.empty()


def test_sendDew_variantB(function):
    with mock.patch.object(function, "getDeviceProp", return_value=21):
        while not function.commandQueue.empty():
            function.commandQueue.get_nowait()
        function.sendDew("A", 10)
        assert not function.commandQueue.empty()


def test_sendAdjustableOutput_variantA(function):
    function.sendAdjustableOutput(1)


def test_reboot_variantA(function):
    function.reboot()


def test_startCommunication_variantA(function):
    """Test that startCommunication returns early when device creation fails."""
    with (
        mock.patch.object(function, "createAlpacaDevice", return_value=False),
        mock.patch.object(function.threadPool, "start") as m_start,
    ):
        function.startCommunication()
        m_start.assert_not_called()


def test_startCommunication_variantB(function):
    """Test that startCommunication starts the worker thread when device creation succeeds."""
    with (
        mock.patch.object(function, "createAlpacaDevice", return_value=True),
        mock.patch.object(function.threadPool, "start") as m_start,
    ):
        function.startCommunication()
        m_start.assert_called_once()
        function.workerCommunicationLoop.release()
