# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import json
import pytest
import shutil
from mw4.base.signalsDevices import Signals
from mw4.logic.drivers.environment.sensorWeatherOnline import SensorWeatherOnline
from pathlib import Path
from PySide6.QtTest import QSignalSpy
from typing import ClassVar
from unittest import mock


class Parent:
    def __init__(self, app):
        self.app = app

    data: ClassVar = {}
    deviceType = ""
    signals = Signals()
    loadConfig = True


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    shutil.copy("tests/testData/openweathermap.data", "tests/work/data/openweathermap.data")
    yield SensorWeatherOnline(parent=Parent(makeApp()))


@pytest.fixture(autouse=True)
def resetWeatherState(function):
    worker = function.workerGetOpenWeatherMapData
    if callable(getattr(worker, "release", None)):
        worker.release()
    function.workerGetOpenWeatherMapData = None
    function.data.clear()
    function.config.apiKey = ""
    function.config.hostAddress = "localhost"
    function.app.isOnline = True
    function.location = weatherLocation()
    function.running = False
    yield
    worker = function.workerGetOpenWeatherMapData
    if callable(getattr(worker, "release", None)):
        worker.release()
    function.workerGetOpenWeatherMapData = None


def weatherLocation():
    location = mock.MagicMock()
    location.latitude.degrees = 45.5
    location.longitude.degrees = -122.5
    return location


def test_startCommunication_loadsMountLocationAndConnectsPoller(function):
    location = weatherLocation()
    function.app.dReg.mount.instance.obsSite.location = location
    with mock.patch.object(function, "pollOpenWeatherMapData") as poll:
        function.startCommunication()
        function.app.timeMgr.update3s.emit()
        function.stopCommunication()

    assert function.location is location
    assert poll.call_count == 2


def test_stopCommunication_disconnectsClearsAndEmitsDeviceDisconnected(function):
    function.data["temperature"] = 12
    function.running = True
    disconnected = QSignalSpy(function.signals.deviceDisconnected)
    with mock.patch.object(function, "pollOpenWeatherMapData") as poll:
        function.app.timeMgr.update3s.connect(poll)
        function.stopCommunication()
        function.app.timeMgr.update3s.emit()

    assert disconnected.count() == 1
    assert disconnected.at(0) == ["OnlineWeather"]
    assert poll.call_count == 0
    assert not function.running
    assert function.data == {}


@pytest.mark.parametrize(
    ("temperature", "humidity"),
    [(-41, 50), (81, 50), (20, -1), (20, 101)],
)
def test_getDewPoint_returnsZeroForOutOfRangeInputs(function, temperature, humidity):
    assert function.getDewPoint(temperature, humidity) == 0


def test_getDewPoint_calculatesValidDewPoint(function):
    assert function.getDewPoint(10, 10) == pytest.approx(-20.216642415771897)


def test_getDewPoint_zeroHumidity(function):
    assert function.getDewPoint(20, 0) == 0


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (
            {
                "main": {"temp": 290, "pressure": 1000, "humidity": 50},
                "clouds": {"all": 100},
                "wind": {"speed": 10, "deg": 260},
                "rain": {"3h": 10},
            },
            {
                "WEATHER_PARAMETERS.WEATHER_TEMPERATURE": pytest.approx(16.85),
                "WEATHER_PARAMETERS.WEATHER_PRESSURE": 1000,
                "WEATHER_PARAMETERS.WEATHER_HUMIDITY": 50,
                "WEATHER_PARAMETERS.WEATHER_DEWPOINT": pytest.approx(6.360042568787136),
                "WEATHER_PARAMETERS.CloudCover": 100,
                "WEATHER_PARAMETERS.WindSpeed": 10,
                "WEATHER_PARAMETERS.WindDir": 260,
                "WEATHER_PARAMETERS.RainVol": 10,
            },
        ),
        (
            {"main": {}},
            {
                "WEATHER_PARAMETERS.WEATHER_TEMPERATURE": 0,
                "WEATHER_PARAMETERS.WEATHER_PRESSURE": 0,
                "WEATHER_PARAMETERS.WEATHER_HUMIDITY": 0,
                "WEATHER_PARAMETERS.RainVol": 0,
            },
        ),
        (
            {},
            {"WEATHER_PARAMETERS.RainVol": 0},
        ),
    ],
)
def test_processOpenWeatherMapData_mapsAvailableFields(function, data, expected):
    weatherPath = function.app.mwGlob["dataDir"] / "openweathermap.data"
    weatherPath.parent.mkdir(parents=True, exist_ok=True)
    weatherPath.write_text(json.dumps(data))
    function.data.clear()

    if data == {"main": {}}:
        function.processOpenWeatherMapData()
    else:
        function.processOpenWeatherMapData()

    assert set(expected) <= function.data.keys()
    for key, value in expected.items():
        assert function.data[key] == value
    if data == {"main": {}}:
        assert function.data["WEATHER_PARAMETERS.WEATHER_DEWPOINT"] == 0


def test_processOpenWeatherMapData_leavesDataUntouchedWhenFileIsMissing(function):
    function.data["existing"] = 4
    with mock.patch.object(Path, "is_file", return_value=False):
        function.processOpenWeatherMapData()

    assert function.data == {"existing": 4}


def test_processOpenWeatherMapData_leavesDataUntouchedForInvalidJson(function):
    function.data["existing"] = 4
    with mock.patch.object(json, "load", side_effect=json.JSONDecodeError("invalid", "invalid", 0)):
        function.processOpenWeatherMapData()

    assert function.data == {"existing": 4}


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (None, False),
        (mock.Mock(status_code=503), False),
        (mock.Mock(status_code=200, json=mock.Mock(return_value={"main": {"temp": 290}})), True),
    ],
)
def test_runnerGetOpenWeatherMapData_returnsRequestStatusAndPersistsSuccess(
    function, response, expected
):
    with mock.patch(
        "mw4.logic.drivers.environment.sensorWeatherOnline.safeRequest", return_value=response
    ) as request:
        result = function.runnerGetOpenWeatherMapData("https://weather.test")

    request.assert_called_once_with("get", "https://weather.test", timeout=30)
    assert result is expected
    if expected:
        saved = json.loads((function.app.mwGlob["dataDir"] / "openweathermap.data").read_text())
        assert saved == {"main": {"temp": 290}}
    function.workerGetOpenWeatherMapData = None


@pytest.mark.parametrize(
    ("status", "wasRunning", "connected", "disconnected", "processes"),
    [
        (False, False, 0, 0, 0),
        (False, True, 0, 1, 0),
        (True, False, 1, 0, 1),
        (True, True, 0, 0, 1),
    ],
)
def test_sendStatus_updatesConnectionStateAndProcessesSuccess(
    function, status, wasRunning, connected, disconnected, processes
):
    function.running = wasRunning
    connect = QSignalSpy(function.signals.deviceConnected)
    disconnect = QSignalSpy(function.signals.deviceDisconnected)
    with mock.patch.object(function, "processOpenWeatherMapData") as process:
        function.sendStatus(status)

    assert function.running is status
    assert connect.count() == connected
    assert disconnect.count() == disconnected
    assert process.call_count == processes
    if connected:
        assert connect.at(0) == ["OnlineWeather"]
    if disconnected:
        assert disconnect.at(0) == ["OnlineWeather"]


def test_getOpenWeatherMapData_usesCachedDataWithoutStartingWorker(function):
    with (
        mock.patch.object(function, "loadingFileNeeded", return_value=False),
        mock.patch.object(function, "processOpenWeatherMapData") as process,
        mock.patch.object(function, "sendStatus") as status,
        mock.patch("mw4.logic.drivers.environment.sensorWeatherOnline.startWorker") as start,
    ):
        function.getOpenWeatherMapData("https://weather.test")

    process.assert_called_once_with()
    status.assert_called_once_with(True)
    start.assert_not_called()


def test_getOpenWeatherMapData_startsWorkerWhenCacheIsStale(function):
    worker = mock.sentinel.worker
    with (
        mock.patch.object(function, "loadingFileNeeded", return_value=True),
        mock.patch.object(function, "threadPool") as threadPool,
        mock.patch(
            "mw4.logic.drivers.environment.sensorWeatherOnline.startWorker",
            return_value=worker,
        ) as start,
    ):
        function.getOpenWeatherMapData("https://weather.test")

    start.assert_called_once_with(
        None,
        threadPool,
        function.runnerGetOpenWeatherMapData,
        "https://weather.test",
        resultMethod=function.sendStatus,
    )
    assert function.workerGetOpenWeatherMapData is worker


@pytest.mark.parametrize(
    ("exists", "age", "hours", "expected"),
    [(False, 0, 1, True), (True, 2, 1, True), (True, 1, 25, False)],
)
def test_loadingFileNeeded_checksCacheAge(function, exists, age, hours, expected):
    with (
        mock.patch.object(Path, "is_file", return_value=exists),
        mock.patch.object(
            function.app.dReg.mount.instance.obsSite.loader, "days_old", return_value=age
        ) as daysOld,
    ):
        result = function.loadingFileNeeded(Path("weather.data"), hours)

    assert result is expected
    if exists:
        daysOld.assert_called_once_with(Path("weather.data"))
    else:
        daysOld.assert_not_called()


@pytest.mark.parametrize(("apiKey", "online"), [("", True), ("key", False)])
def test_pollOpenWeatherMapData_reportsDisconnectedWithoutRequest(function, apiKey, online):
    function.config.apiKey = apiKey
    function.app.isOnline = online
    with (
        mock.patch.object(function, "sendStatus") as status,
        mock.patch.object(function, "getOpenWeatherMapData") as getData,
    ):
        function.pollOpenWeatherMapData()

    status.assert_called_once_with(False)
    getData.assert_not_called()


def test_pollOpenWeatherMapData_buildsUrlFromLocationAndApiKey(function):
    function.config.apiKey = "secret"
    function.config.hostAddress = "weather.example"
    with (
        mock.patch.object(function, "loadingFileNeeded", return_value=True),
        mock.patch.object(function, "getOpenWeatherMapData") as getData,
    ):
        function.pollOpenWeatherMapData()

    getData.assert_called_once_with(
        "http://weather.example/data/2.5/weather?lat=45.50&lon=-122.50&APPID=secret"
    )
