# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from mw4.base.signalsDevices import Signals
from mw4.logic.drivers.filter.filterAlpaca import FilterAlpaca
from typing import ClassVar
from unittest import mock


class Parent:
    def __init__(self, app):
        self.app = app

    data: ClassVar = {}
    DEVICE_TYPE = "filterwheel"
    signals = Signals()
    loadConfig = True


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    func = FilterAlpaca(parent=Parent(makeApp()))
    func.device = mock.MagicMock()
    yield func


def test_getInitialConfig_variantA(function):
    with mock.patch.object(function, "getDeviceProp", return_value=None):
        function.getInitialConfig()


def test_getInitialConfig_variantB(function):
    with mock.patch.object(function, "getDeviceProp", return_value=["test", "test1"]):
        function.getInitialConfig()
        assert function.data["FILTER_NAME.FILTER_SLOT_NAME_0"] == "test"
        assert function.data["FILTER_NAME.FILTER_SLOT_NAME_1"] == "test1"


def test_getInitialConfig_variantC(function):
    with mock.patch.object(function, "getDeviceProp", return_value=["test", None]):
        function.getInitialConfig()
        assert function.data["FILTER_NAME.FILTER_SLOT_NAME_0"] == "test"


def test_pollData_variantA(function):
    with mock.patch.object(function, "getDeviceProp", return_value=-1):
        function.pollData()


def test_pollData_variantB(function):
    with mock.patch.object(function, "getDeviceProp", return_value=None):
        function.pollData()


def test_pollData_variantC(function):
    with mock.patch.object(function, "getDeviceProp", return_value=1):
        function.pollData()
        assert function.data["FILTER_SLOT.FILTER_SLOT_VALUE"] == 1


def test_sendFilterNumber_variantA(function):
    while not function.commandQueue.empty():
        function.commandQueue.get_nowait()
    function.sendFilterNumber(filterNumber=2)
    item = function.commandQueue.get_nowait()
    assert item.cmdType == "set"
    assert item.valueProp == "Position"
    assert item.value == 2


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
