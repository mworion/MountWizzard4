# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import builtins
import json
import mw4.logic.drivers.environment.seeingWeather as seeingWeatherModule
import pytest
from dataclasses import dataclass
from mw4.logic.drivers.environment.seeingWeather import SeeingWeather
from pathlib import Path
from PySide6.QtTest import QSignalSpy
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def seeingWeather(makeApp):
    yield SeeingWeather(app=makeApp())


@pytest.fixture(autouse=True)
def resetState(seeingWeather):
    seeingWeather.data = {}
    seeingWeather.running = False
    seeingWeather.config.apiKey = "free"
    seeingWeather.config.hostAddress = "my.meteoblue.com"
    seeingWeather.app.isOnline = True
    seeingWeather.app.mwGlob["dataDir"] = Path("tests/work/data")
    yield


def test_startCommunicationPollsAndSubscribesToTimer(seeingWeather):
    with mock.patch.object(seeingWeather, "pollSeeingData") as poll:
        seeingWeather.startCommunication()
        poll.assert_called_once_with()
        seeingWeather.app.timeMgr.update3s.emit()

    assert poll.call_count == 2


def test_stopCommunicationDisconnectsClearsAndEmits(seeingWeather):
    disconnected = QSignalSpy(seeingWeather.signals.deviceDisconnected)
    seeingWeather.running = True
    seeingWeather.data = {"forecast": [1, 2]}
    seeingWeather.app.timeMgr.update3s.connect(seeingWeather.pollSeeingData)

    seeingWeather.stopCommunication()
    seeingWeather.app.timeMgr.update3s.emit()

    assert not seeingWeather.running
    assert seeingWeather.data == {}
    assert disconnected.count() == 1
    assert disconnected.at(0) == [seeingWeather.config.deviceName]


@pytest.mark.parametrize(
    ("fileExists", "fileContents", "initialData", "expectedData", "expectedUpdates"),
    [
        (False, "", {"old": True}, {"old": True}, 0),
        (True, "{", {"old": True}, {"old": True}, 0),
        (True, '{"seeing": 4}', {}, {"seeing": 4}, 1),
    ],
)
def test_processSeeingDataLoadsValidJsonOnly(
    seeingWeather, fileExists, fileContents, initialData, expectedData, expectedUpdates
):
    seeingWeather.data = initialData.copy()
    updates = QSignalSpy(seeingWeather.signals.update)
    fileHandle = mock.mock_open(read_data=fileContents)

    with (
        mock.patch.object(Path, "is_file", return_value=fileExists),
        mock.patch.object(builtins, "open", fileHandle),
    ):
        seeingWeather.processSeeingData()

    assert seeingWeather.data == expectedData
    assert updates.count() == expectedUpdates
    if fileExists:
        fileHandle.assert_called_once_with(Path("tests/work/data") / "meteoblue.data")


@dataclass
class Response:
    status_code: int
    payload: object = None

    def json(self):
        return self.payload


@pytest.mark.parametrize(
    ("response", "expected"),
    [(None, False), (Response(503), False), (Response(200, {"seeing": 8}), True)],
)
def test_runnerGetSeeingDataReportsHttpOutcome(seeingWeather, response, expected):
    url = "http://localhost/data"
    fileHandle = mock.mock_open()

    with (
        mock.patch.object(seeingWeatherModule, "safeRequest", return_value=response) as request,
        mock.patch.object(builtins, "open", fileHandle),
        mock.patch.object(json, "dump") as dump,
    ):
        result = seeingWeather.runnerGetSeeingData(url)

    assert result is expected
    request.assert_called_once_with("get", url, timeout=30)
    if expected:
        fileHandle.assert_called_once_with(Path("tests/work/data") / "meteoblue.data", "w+")
        dump.assert_called_once_with({"seeing": 8}, fileHandle(), indent=4)
    else:
        fileHandle.assert_not_called()
        dump.assert_not_called()


@pytest.mark.parametrize(
    ("status", "wasRunning", "expectedRunning", "expectedConnected", "expectedDisconnected"),
    [
        (False, False, False, 0, 0),
        (False, True, False, 0, 1),
        (True, False, True, 1, 0),
        (True, True, True, 0, 0),
    ],
)
def test_sendStatusEmitsTransitionsAndProcessesOnlineData(
    seeingWeather, status, wasRunning, expectedRunning, expectedConnected, expectedDisconnected
):
    connected = QSignalSpy(seeingWeather.signals.deviceConnected)
    disconnected = QSignalSpy(seeingWeather.signals.deviceDisconnected)
    seeingWeather.running = wasRunning

    with mock.patch.object(seeingWeather, "processSeeingData") as process:
        seeingWeather.sendStatus(status)

    assert seeingWeather.running is expectedRunning
    assert connected.count() == expectedConnected
    assert disconnected.count() == expectedDisconnected
    assert process.call_count == int(status)
    if expectedConnected:
        assert connected.at(0) == [seeingWeather.config.deviceName]
    if expectedDisconnected:
        assert disconnected.at(0) == [seeingWeather.config.deviceName]


def test_getSeeingDataUsesFreshCacheWithoutStartingWorker(seeingWeather):
    with (
        mock.patch.object(seeingWeather, "loadingFileNeeded", return_value=False),
        mock.patch.object(seeingWeather, "sendStatus") as sendStatus,
        mock.patch.object(seeingWeatherModule, "startWorker") as startWorker,
    ):
        seeingWeather.getSeeingData("https://example.test")

    sendStatus.assert_called_once_with(True)
    startWorker.assert_not_called()


def test_getSeeingDataStartsWorkerWhenCacheNeedsRefresh(seeingWeather):
    worker = object()
    url = "https://example.test"
    with (
        mock.patch.object(seeingWeather, "loadingFileNeeded", return_value=True),
        mock.patch.object(seeingWeather, "runnerGetSeeingData") as runner,
        mock.patch.object(seeingWeatherModule, "startWorker", return_value=worker) as startWorker,
    ):
        seeingWeather.getSeeingData(url)

    assert seeingWeather.workerGetSeeingData is worker
    startWorker.assert_called_once_with(
        None,
        seeingWeather.threadPool,
        runner,
        url,
        resultMethod=seeingWeather.sendStatus,
    )


@pytest.mark.parametrize(
    ("fileExists", "ageDays", "expected"),
    [(False, None, True), (True, 0.01, False), (True, 0.5 / 24, True)],
)
def test_loadingFileNeededUsesHalfDayCacheThreshold(seeingWeather, fileExists, ageDays, expected):
    daysOld = mock.patch.object(
        seeingWeather.app.dReg.mount.instance.obsSite.loader, "days_old", return_value=ageDays
    )
    with (
        mock.patch.object(Path, "is_file", return_value=fileExists),
        daysOld as getAge,
    ):
        needed = seeingWeather.loadingFileNeeded("meteoblue.data", 0.5)

    assert needed is expected
    assert getAge.call_count == int(fileExists)


@pytest.mark.parametrize(
    ("apiKey", "icon", "isOnline"),
    [
        ("", "icon", True),
        ("free", "", True),
        ("free", "icon", False),
    ],
)
def test_pollSeeingDataReportsOfflineWhenPrerequisiteIsMissing(
    seeingWeather, apiKey, icon, isOnline
):
    seeingWeather.config.apiKey = apiKey
    seeingWeather.b = icon
    seeingWeather.app.isOnline = isOnline

    with (
        mock.patch.object(seeingWeather, "sendStatus") as sendStatus,
        mock.patch.object(seeingWeather, "getSeeingData") as getSeeingData,
    ):
        seeingWeather.pollSeeingData()

    sendStatus.assert_called_once_with(False)
    getSeeingData.assert_not_called()


def test_pollSeeingDataBuildsLocationAndApiUrl(seeingWeather):
    seeingWeather.config.apiKey = "my-api-key"
    seeingWeather.config.hostAddress = "weather.example"
    seeingWeather.b = "icon-data"
    expectedUrl = (
        "http://weather.example/feed/seeing_json?lat="
        f"{seeingWeather.location.latitude.degrees:1.2f}&"
        f"lon={seeingWeather.location.longitude.degrees:1.2f}&tz=utc&apikey=icon-data"
    )

    with mock.patch.object(seeingWeather, "getSeeingData") as getSeeingData:
        seeingWeather.pollSeeingData()

    getSeeingData.assert_called_once_with(url=expectedUrl)
