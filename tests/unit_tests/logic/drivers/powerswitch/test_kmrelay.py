# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import PySide6
import pytest
import requests
from mw4.base.tpool import Worker
from mw4.logic.drivers.powerswitch.kmRelay import KMRelay
from unittest import mock


@pytest.fixture()
def kmRelay() -> KMRelay:
    """Create a KMRelay instance with mocked app."""
    app = mock.MagicMock()
    with mock.patch.object(PySide6.QtCore.QTimer, "start"):
        relay = KMRelay(app)
    return relay


def test_getRelayWithDebugOutput(kmRelay: KMRelay) -> None:
    class MockResult:
        text = "test response"
        reason = "OK"
        status_code = 200
        elapsed = "0.1s"
        url = "http://localhost/status.xml"

    kmRelay.config.hostAddress = "localhost"
    kmRelay.config.user = "test"
    kmRelay.config.password = "test"
    with mock.patch.object(requests, "get", return_value=MockResult()):
        result = kmRelay.getRelay("/status.xml", debug=True)
        assert result is not None
        assert result.reason == "OK"


def test_startCommunicationWithoutHostAddress(kmRelay: KMRelay) -> None:
    kmRelay.config.hostAddress = ""
    kmRelay.startCommunication()
    assert kmRelay.deviceConnected is False


def test_startCommunicationWithHostAddress(kmRelay: KMRelay) -> None:
    kmRelay.config.hostAddress = "localhost"
    kmRelay.stopEvent.set()
    kmRelay.startCommunication()
    assert kmRelay.deviceConnected is False
    assert not kmRelay.stopEvent.is_set()
    kmRelay.timerTask.stop()


def test_stopCommunication(kmRelay: KMRelay) -> None:
    kmRelay.deviceConnected = True
    kmRelay.stopCommunication()
    assert kmRelay.deviceConnected is False
    assert kmRelay.stopEvent.is_set()
    kmRelay.stopEvent.clear()


def test_runnerPulse_offSentAfterStop(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "OK"

    kmRelay.stopEvent.set()
    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()) as getRelay:
        kmRelay.runnerPulse(3)
    kmRelay.stopEvent.clear()
    assert getRelay.call_count == 2


def test_debugOutput_logsResponseOnOneLine(kmRelay: KMRelay) -> None:
    result = mock.Mock(
        reason="OK", status_code=200, elapsed="0.1s", text="test\r\nresponse", url="http://host/x"
    )
    with mock.patch.object(kmRelay, "log") as log:
        kmRelay.debugOutput(result)
    assert log.debug.call_args.args[1:] == ("http://host/x", "OK", 200, "0.1s", "test, response")


def test_debugOutput_logsMissingResult(kmRelay: KMRelay) -> None:
    with mock.patch.object(kmRelay, "log") as log:
        kmRelay.debugOutput(None)
    log.info.assert_called_once_with("No valid result")
    log.debug.assert_not_called()


def test_getRelayWithEmptyHostAddress(kmRelay: KMRelay) -> None:
    kmRelay.config.hostAddress = ""
    result = kmRelay.getRelay("/status.xml", False)
    assert result is None


def test_getRelayWithValidResponse(kmRelay: KMRelay) -> None:
    class MockResult:
        text = "test response"
        reason = "OK"
        status_code = 200
        elapsed = "0.1s"
        url = "http://localhost/status.xml"

    kmRelay.config.hostAddress = "localhost"
    kmRelay.config.user = "test"
    kmRelay.config.password = "test"
    with mock.patch.object(requests, "get", return_value=MockResult()):
        result = kmRelay.getRelay("/status.xml", False)
        assert result is not None
        assert result.reason == "OK"


def test_getRelayWithTimeoutException(kmRelay: KMRelay) -> None:
    kmRelay.config.hostAddress = "localhost"
    with mock.patch.object(requests, "get", side_effect=requests.exceptions.Timeout):
        result = kmRelay.getRelay("/status.xml", False)
        assert result is None


def test_getRelayWithConnectionError(kmRelay: KMRelay) -> None:
    kmRelay.config.hostAddress = "localhost"
    with mock.patch.object(requests, "get", side_effect=requests.exceptions.ConnectionError):
        result = kmRelay.getRelay("/status.xml", False)
        assert result is None


def test_getRelayWithGenericException(kmRelay: KMRelay) -> None:
    kmRelay.config.hostAddress = "localhost"
    with mock.patch.object(requests, "get", side_effect=requests.RequestException("Test error")):
        result = kmRelay.getRelay("/status.xml", False)
        assert result is None


def test_checkConnectedNotConnectedWithNone(kmRelay: KMRelay) -> None:
    kmRelay.deviceConnected = False
    result = kmRelay.checkConnected(None)
    assert result is False
    assert kmRelay.deviceConnected is False


def test_checkConnectedNotConnectedWithOK(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "OK"

    kmRelay.deviceConnected = False
    result = kmRelay.checkConnected(MockResult())
    assert result is True
    assert kmRelay.deviceConnected is True


def test_checkConnectedConnectedWithOK(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "OK"

    kmRelay.deviceConnected = True
    result = kmRelay.checkConnected(MockResult())
    assert result is True
    assert kmRelay.deviceConnected is True


def test_checkConnectedConnectedWithoutOK(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "NotFound"

    kmRelay.deviceConnected = True
    result = kmRelay.checkConnected(MockResult())
    assert result is False
    assert kmRelay.deviceConnected is False


def test_cyclePolling_keepsStatusWithoutConnection(kmRelay: KMRelay) -> None:
    kmRelay.status = [1] * 8
    with (
        mock.patch.object(kmRelay, "getRelay", return_value=None) as getRelay,
        mock.patch.object(kmRelay, "signals") as signals,
    ):
        kmRelay.cyclePolling()
    getRelay.assert_called_once_with("/status.xml", debug=False)
    assert kmRelay.status == [1] * 8
    signals.statusReady.emit.assert_not_called()


def test_cyclePolling_storesRelayStatesAndSignals(kmRelay: KMRelay) -> None:
    text = "<response>\n<relay1>0</relay1>\n<relay2>1</relay2>\n<relay8>1</relay8>\n</response>"
    with (
        mock.patch.object(kmRelay, "getRelay", return_value=mock.Mock(reason="OK", text=text)),
        mock.patch.object(kmRelay, "signals") as signals,
    ):
        kmRelay.cyclePolling()
    assert kmRelay.status == [0, 1, 0, 0, 0, 0, 0, 1]
    signals.statusReady.emit.assert_called_once_with()


def test_statusAllZero(kmRelay: KMRelay) -> None:
    returnValue = """<response>
                     <relay1>0</relay1>
                     <relay2>0</relay2>
                     <relay3>0</relay3>
                     <relay4>0</relay4>
                     <relay5>0</relay5>
                     <relay6>0</relay6>
                     <relay7>0</relay7>
                     <relay8>0</relay8>
                     </response>"""

    class MockResult:
        text = returnValue
        reason = "OK"
        status_code = 200

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        for i in range(8):
            kmRelay.set(i, False)
        kmRelay.cyclePolling()
        assert kmRelay.status == [0, 0, 0, 0, 0, 0, 0, 0]


def test_statusAllOne(kmRelay: KMRelay) -> None:
    returnValue = """<response>
                     <relay1>1</relay1>
                     <relay2>1</relay2>
                     <relay3>1</relay3>
                     <relay4>1</relay4>
                     <relay5>1</relay5>
                     <relay6>1</relay6>
                     <relay7>1</relay7>
                     <relay8>1</relay8>
                     </response>"""

    class MockResult:
        text = returnValue
        reason = "OK"
        status_code = 200

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        for i in range(8):
            kmRelay.set(i, True)
        kmRelay.cyclePolling()
        assert kmRelay.status == [1, 1, 1, 1, 1, 1, 1, 1]


def test_statusAfterSwitch(kmRelay: KMRelay) -> None:
    returnValue = """<response>
                     <relay1>1</relay1>
                     <relay2>1</relay2>
                     <relay3>1</relay3>
                     <relay4>1</relay4>
                     <relay5>1</relay5>
                     <relay6>1</relay6>
                     <relay7>1</relay7>
                     <relay8>1</relay8>
                     </response>"""

    class MockResult:
        text = returnValue
        reason = "OK"
        status_code = 200

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        for i in range(8):
            kmRelay.switch(i)
        kmRelay.cyclePolling()
        assert kmRelay.status == [1, 1, 1, 1, 1, 1, 1, 1]


def test_statusAfterPulse(kmRelay: KMRelay) -> None:
    returnValue = """<response>
                     <relay1>0</relay1>
                     <relay2>0</relay2>
                     <relay3>0</relay3>
                     <relay4>0</relay4>
                     <relay5>0</relay5>
                     <relay6>0</relay6>
                     <relay7>0</relay7>
                     <relay8>0</relay8>
                     </response>"""

    class MockResult:
        text = returnValue
        reason = "OK"
        status_code = 200

    with (
        mock.patch.object(kmRelay, "getRelay", return_value=MockResult()),
        mock.patch("mw4.logic.drivers.powerswitch.kmRelay.startWorker"),
    ):
        for i in range(8):
            kmRelay.pulse(i)
        kmRelay.cyclePolling()
        assert kmRelay.status == [0, 0, 0, 0, 0, 0, 0, 0]


def test_getByteOn(kmRelay: KMRelay) -> None:
    kmRelay.status = [False] * 8
    value = kmRelay.getByte(relayNumber=7, state=True)
    assert value == 0x80


def test_getByteOff(kmRelay: KMRelay) -> None:
    kmRelay.status = [True] * 8
    value = kmRelay.getByte(relayNumber=7, state=False)
    assert value == 0x7F


def test_getByteMixed(kmRelay: KMRelay) -> None:
    kmRelay.status = [True, False, True, False, True, False, True, False]
    value = kmRelay.getByte(relayNumber=0, state=False)
    assert value == 0x54


def test_pulseWithNoneResponse(kmRelay: KMRelay) -> None:
    with mock.patch.object(kmRelay, "getRelay", return_value=None):
        assert kmRelay.pulse(7)
        assert kmRelay.workerPulse is not None
        assert isinstance(kmRelay.workerPulse, Worker)


def test_pulseWithBadResponse(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "Failed"
        status_code = 500

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        assert kmRelay.pulse(7)
        assert kmRelay.workerPulse is not None
        assert isinstance(kmRelay.workerPulse, Worker)


def test_pulseWithGoodResponse(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "OK"
        status_code = 200

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        assert kmRelay.pulse(7)
        assert kmRelay.workerPulse is not None
        assert isinstance(kmRelay.workerPulse, Worker)


def test_runnerPulse_switchesOnlyOwnRelayOnAndOff(kmRelay: KMRelay) -> None:
    kmRelay.status = [1, 0, 0, 0, 0, 0, 0, 0]
    with (
        mock.patch.object(kmRelay, "getRelay", return_value=mock.Mock(reason="OK")) as getRelay,
        mock.patch.object(kmRelay.stopEvent, "wait") as wait,
        mock.patch.object(kmRelay, "log") as log,
    ):
        kmRelay.runnerPulse(3)
    assert getRelay.call_args_list == [mock.call("/FFE009"), mock.call("/FFE001")]
    wait.assert_called_once_with(kmRelay.PULSEWIDTH)
    log.warning.assert_not_called()


@pytest.mark.parametrize("failedCall", [0, 1])
@pytest.mark.parametrize("failure", [None, mock.Mock(reason="Failed")])
def test_runnerPulse_warnsAndStillSwitchesOff(
    kmRelay: KMRelay, failedCall: int, failure: mock.Mock | None
) -> None:
    responses = [mock.Mock(reason="OK"), mock.Mock(reason="OK")]
    responses[failedCall] = failure
    with (
        mock.patch.object(kmRelay, "getRelay", side_effect=responses) as getRelay,
        mock.patch.object(kmRelay.stopEvent, "wait"),
        mock.patch.object(kmRelay, "log") as log,
    ):
        kmRelay.runnerPulse(3)
    assert getRelay.call_args_list == [mock.call("/FFE008"), mock.call("/FFE000")]
    log.warning.assert_called_once_with("Relay:%s", 3)


def test_switchWithNoneResponse(kmRelay: KMRelay) -> None:
    with mock.patch.object(kmRelay, "getRelay", return_value=None):
        assert not kmRelay.switch(7)


def test_switchWithBadResponse(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "Failed"
        status_code = 500

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        assert not kmRelay.switch(7)


def test_switchWithGoodResponse(kmRelay: KMRelay) -> None:
    class MockResult:
        reason = "OK"
        status_code = 200

    with mock.patch.object(kmRelay, "getRelay", return_value=MockResult()):
        assert kmRelay.switch(7)


@pytest.mark.parametrize("response", [None, mock.Mock(reason="Failed")])
def test_set_warnsOnFailedResponse(kmRelay: KMRelay, response: mock.Mock | None) -> None:
    with (
        mock.patch.object(kmRelay, "getRelay", return_value=response),
        mock.patch.object(kmRelay, "log") as log,
    ):
        kmRelay.set(7, True)
    log.warning.assert_called_once_with("Relay:%s", 7)


@pytest.mark.parametrize(("value", "url"), [(True, "/FFE081"), (False, "/FFE001")])
def test_set_sendsNewStateAndKeepsOtherRelays(kmRelay: KMRelay, value: bool, url: str) -> None:
    kmRelay.status = [1, 0, 0, 0, 0, 0, 0, 0]
    with (
        mock.patch.object(kmRelay, "getRelay", return_value=mock.Mock(reason="OK")) as getRelay,
        mock.patch.object(kmRelay, "log") as log,
    ):
        kmRelay.set(7, value)
    getRelay.assert_called_once_with(url)
    log.warning.assert_not_called()


def test_initialization(kmRelay: KMRelay) -> None:
    assert kmRelay.framework == ""
    assert kmRelay.data == {}
    assert kmRelay.status == [0] * 8
    assert kmRelay.deviceConnected is False


def test_signals(kmRelay: KMRelay) -> None:
    assert hasattr(kmRelay.signals, "statusReady")
    assert hasattr(kmRelay.signals, "deviceConnected")
    assert hasattr(kmRelay.signals, "deviceDisconnected")
