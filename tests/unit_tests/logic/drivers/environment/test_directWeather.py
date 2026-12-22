# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.logic.drivers.environment.directWeather import DirectWeather


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    func = DirectWeather(app=makeApp())
    yield func


def test_startCommunication_variantA(function):
    function.startCommunication()


def test_stopCommunication_variantA(function):
    function.stopCommunication()


def test_updateData_variantA(function):
    function.enabled = False
    function.running = False
    function.updateData(1)


def test_updateData_variantB(function):
    class Sett:
        weatherTemperature = None
        weatherPressure = 900
        weatherHumidity = 50
        weatherDewPoint = 10
        weatherAge = 10

    function.enabled = True
    function.running = True
    function.updateData(Sett())
    assert not function.running


def test_updateData_variantC(function):
    class Sett:
        weatherTemperature = 10
        weatherPressure = 900
        weatherHumidity = 50
        weatherDewPoint = 10
        weatherAge = 10

    function.enabled = True
    function.running = False
    function.updateData(Sett())
    assert function.running


def test_updateData_variantD(function):
    class Sett:
        weatherTemperature = 10
        weatherPressure = 900
        weatherHumidity = 50
        weatherDewPoint = 10
        weatherAge = 10

    function.enabled = True
    function.running = True
    function.updateData(Sett())
    assert function.running
