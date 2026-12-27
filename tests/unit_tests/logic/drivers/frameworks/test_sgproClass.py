# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import contextlib
import pytest
import queue
import requests
import threading
from mw4.base.signalsDevices import Signals
from mw4.logic.drivers.frameworks.sgproClass import CommandItem, DeviceConfigSGPro, SGProClass
from pathlib import Path
from PySide6.QtCore import QThreadPool
from unittest import mock


class Parent:
    """Minimal parent class for SGProClass testing."""

    DEVICE_TYPE: str = "Camera"

    def __init__(self) -> None:
        self.data: dict = {}
        self.signals = Signals()
        self.app = mock.MagicMock()
        self.app.signals.ui.msg = mock.MagicMock()
        self.app.threadPool = QThreadPool()
        self.app.mwGlob = {"logDir": Path("/tmp")}


@pytest.fixture(autouse=True, scope="module")
def function():
    func = SGProClass(parent=Parent())
    func.parent = Parent()
    func.UPDATE_RATE = 0.25
    yield func


# ─── Initialization and Configuration ───────────────────────────────────────


def test_init_default_values():
    """Test that SGProClass initializes with correct default values."""
    parent = Parent()
    function = SGProClass(parent=parent)
    function.parent = parent
    assert function.deviceConnected is False
    assert isinstance(function.commandQueue, queue.Queue)
    assert isinstance(function.stopEvent, threading.Event)
    assert function.loggingTrace is False
    assert function.workerCommunicationLoop is None
    assert function.SGPRO_TIMEOUT == 3
    assert function.parent.DEVICE_TYPE == "Camera"


def test_init_config():
    """Test that config is properly initialized."""
    function = SGProClass(parent=Parent())
    assert function.config.deviceName == ""
    assert function.config.hostAddress == "127.0.0.1"
    assert function.config.port == 59590
    assert function.UPDATE_RATE == 0.25
    assert function.PROTOCOL_NAME == "SGPro"


def test_config_deviceConfigSGPro():
    """Test DeviceConfigSGPro dataclass."""
    config = DeviceConfigSGPro()
    assert config.deviceName == ""
    assert config.hostAddress == "127.0.0.1"
    assert config.port == 59590


def test_config_deviceConfigSGPro_custom():
    """Test DeviceConfigSGPro with custom values."""
    config = DeviceConfigSGPro(deviceName="MyCamera", hostAddress="192.168.1.100", port=8080)
    assert config.deviceName == "MyCamera"
    assert config.hostAddress == "192.168.1.100"
    assert config.port == 8080


def test_command_item_creation():
    """Test CommandItem dataclass creation."""
    item = CommandItem(cmdType="call", valueProp="testProp")
    assert item.cmdType == "call"
    assert item.valueProp == "testProp"
    assert item.kwargs == {}
    assert item.value is None


def test_command_item_with_kwargs():
    """Test CommandItem with kwargs."""
    kwargs = {"key": "value"}
    item = CommandItem(cmdType="call", valueProp="testProp", kwargs=kwargs)
    assert item.kwargs == kwargs


# ─── Request Property ────────────────────────────────────────────────────────


def test_requestProperty_get_success(function):
    """Test successful GET request."""
    function.config.hostAddress = "localhost"
    function.config.port = 59590
    response_data = {"Success": True, "Data": "test"}
    with mock.patch("requests.get") as mock_get:
        mock_response = mock.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = response_data
        mock_get.return_value = mock_response
        result = function.requestProperty("testProp")
        assert result == response_data
        mock_get.assert_called_once_with("http://localhost:59590/testProp?format=json", timeout=3)


def test_requestProperty_post_with_params(function):
    """Test successful POST request with params."""
    function.config.hostAddress = "localhost"
    function.config.port = 59590
    response_data = {"Success": True}
    params = {"param1": "value1"}
    with mock.patch("requests.post") as mock_post:
        mock_response = mock.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = response_data
        mock_post.return_value = mock_response
        result = function.requestProperty("testProp", params)
        assert result == response_data
        mock_post.assert_called_once_with(
            "http://localhost:59590/testProp?format=json", json=params, timeout=3
        )


def test_requestProperty_timeout_exception(function):
    """Test timeout exception handling."""
    function.config.hostAddress = "localhost"
    function.config.port = 59590
    with mock.patch("requests.get") as mock_get:
        mock_get.side_effect = requests.exceptions.Timeout("Timeout")
        result = function.requestProperty("testProp")
        assert result == {}


def test_requestProperty_connection_error(function):
    """Test connection error handling."""
    function.config.hostAddress = "localhost"
    function.config.port = 59590
    with mock.patch("requests.get") as mock_get:
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection refused")
        result = function.requestProperty("testProp")
        assert result == {}


def test_requestProperty_osError(function):
    """A plain socket error is handled like a request error."""
    with mock.patch("requests.post") as mock_post:
        mock_post.side_effect = OSError("socket")
        result = function.requestProperty("testProp", params={"a": 1})
        assert result == {}


def test_requestProperty_unexpectedPropagates(function):
    """An unexpected exception type is no longer swallowed."""
    with (
        mock.patch("requests.get", side_effect=ZeroDivisionError),
        pytest.raises(ZeroDivisionError),
    ):
        function.requestProperty("testProp")


def test_requestProperty_invalid_status_code(function):
    """Test handling of invalid HTTP status code."""
    function.config.hostAddress = "localhost"
    function.config.port = 59590
    with mock.patch("requests.get") as mock_get:
        mock_response = mock.MagicMock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response
        result = function.requestProperty("testProp")
        assert result == {}


def test_requestProperty_logging_trace(function):
    """Test trace logging branch on successful response."""
    function.config.hostAddress = "localhost"
    function.config.port = 59590
    function.loggingTrace = True
    response_data = {"Success": True}
    with mock.patch("requests.get") as mock_get:
        mock_response = mock.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = response_data
        mock_get.return_value = mock_response
        result = function.requestProperty("testProp")
        assert result == response_data


# ─── Device Connection ──────────────────────────────────────────────────────


def test_createDevice_success(function):
    """Test successful device connection."""
    function.config.deviceName = "TestCamera"
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True}
        result = function.createDevice()
        assert result is True
        mock_request.assert_called_once_with("connectdevice/Camera/TestCamera")


def test_createDevice_failure(function):
    """Test failed device connection."""
    function.config.deviceName = "TestCamera"
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": False}
        result = function.createDevice()
        assert result is False


def test_createDevice_empty_response(function):
    """Test device connection with empty response."""
    function.config.deviceName = "TestCamera"
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {}
        result = function.createDevice()
        assert result is False


def test_createDevice_with_spaces(function):
    """Test device connection with device name containing spaces."""
    function.config.deviceName = "Test Camera"
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True}
        result = function.createDevice()
        assert result is True
        mock_request.assert_called_once_with("connectdevice/Camera/Test%20Camera")


# ─── Device Enumeration ─────────────────────────────────────────────────────


def test_enumerateDevices_success(function):
    """Test successful device enumeration."""
    devices = ["Camera1", "Camera2"]
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Devices": devices}
        result = function.enumerateDevices("Camera")
        assert result == devices
        mock_request.assert_any_call("enumdevices/Camera")


def test_enumerateDevices_no_devices(function):
    """Test enumeration with no devices."""
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Devices": []}
        result = function.enumerateDevices("Camera")
        assert result == []


def test_enumerateDevices_empty_response(function):
    """Test enumeration with empty response."""
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {}
        result = function.enumerateDevices("Camera")
        assert result == []


# ─── Poll Status ────────────────────────────────────────────────────────────


def test_pollDeviceStatus_connected_to_disconnected(function):
    """Test transitioning from connected to disconnected state."""
    function.config.deviceName = "TestCamera"
    function.deviceConnected = True
    response = {"State": "DISCONNECTED", "Message": "Device disconnected"}
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = response
        function.pollDeviceStatus()
        assert function.deviceConnected is False


def test_pollDeviceStatus_disconnected_to_connected(function):
    """Test transitioning from disconnected to connected state."""
    function.config.deviceName = "TestCamera"
    function.deviceConnected = False
    response = {"State": "CONNECTED", "Message": "Device ready"}
    with (
        mock.patch.object(function, "getInitialConfig"),
        mock.patch.object(function, "requestProperty") as mock_request,
    ):
        mock_request.return_value = response
        function.pollDeviceStatus()
        assert function.deviceConnected is True


def test_pollDeviceStatus_already_connected(function):
    """Test poll status when already connected."""
    function.config.deviceName = "TestCamera"
    function.deviceConnected = True
    response = {"State": "CONNECTED", "Message": "Device ready"}
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = response
        function.pollDeviceStatus()
        assert function.deviceConnected is True


def test_pollDeviceStatus_none_response(function):
    """Test poll status with None response."""
    function.config.deviceName = "TestCamera"
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = None
        function.pollDeviceStatus()


# ─── Command Queuing ────────────────────────────────────────────────────────


def test_callDeviceMethod(function):
    """Test direct endpoint call via callDeviceMethod."""
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True}
        result = function.callDeviceMethod("image", BinningMode=1)
        assert result == {"Success": True}
        mock_request.assert_called_once_with("image", params={"BinningMode": 1})


def test_callDeviceMethodQueued_single_call(function):
    """Test queuing a single device method call."""
    function.commandQueue = queue.Queue()
    function.callDeviceMethodQueued("focus", value=100)
    assert not function.commandQueue.empty()
    item = function.commandQueue.get_nowait()
    assert item.cmdType == "call"
    assert item.valueProp == "focus"
    assert item.kwargs == {"value": 100}


def test_callDeviceMethodQueued_multiple_calls(function):
    """Test queuing multiple device method calls."""
    function.commandQueue = queue.Queue()
    function.callDeviceMethodQueued("focus", value=100)
    function.callDeviceMethodQueued("expose", duration=10)
    assert function.commandQueue.qsize() == 2


# ─── Connect Device with Retries ────────────────────────────────────────────


def test_connectDevice_success_first_try(function):
    """Test immediate connection success."""
    function.config.deviceName = "TestCamera"
    with mock.patch.object(function, "createDevice") as mock_connect:
        mock_connect.return_value = True
        result = function.connectDevice()
        assert result is True
        mock_connect.assert_called_once()


def test_connectDevice_success_after_retries(function):
    """Test connection success after multiple retries."""
    function.config.deviceName = "TestCamera"
    with mock.patch.object(function, "createDevice") as mock_connect:
        mock_connect.side_effect = [False, False, True]
        with mock.patch.object(function.stopEvent, "wait", return_value=False):
            result = function.connectDevice()
            assert result is True
            assert mock_connect.call_count == 3


def test_connectDevice_failure_all_retries(function):
    """Test connection failure after all retries exhausted."""
    function.config.deviceName = "TestCamera"
    with (
        mock.patch.object(function, "createDevice") as mock_connect,
        mock.patch.object(function.stopEvent, "wait", return_value=False),
    ):
        mock_connect.return_value = False
        result = function.connectDevice()
        assert result is False
        assert mock_connect.call_count == 5


def test_connectDevice_stoppedDuringRetry(function):
    function.config.deviceName = "TestCamera"
    with (
        mock.patch.object(function, "createDevice", return_value=False) as mock_connect,
        mock.patch.object(function.stopEvent, "wait", return_value=True),
    ):
        result = function.connectDevice()
    assert result is False
    assert mock_connect.call_count == 1


def test_connectDevice_emits_error_on_failure(function):
    """Test that error message is emitted on connection failure."""
    function.config.deviceName = "TestCamera"
    function.config.PROTOCOL_NAME = "SGPro"
    with (
        mock.patch.object(function, "createDevice") as mock_connect,
        mock.patch.object(function.stopEvent, "wait", return_value=False),
    ):
        mock_connect.return_value = False
        function.connectDevice()
        function.msg.emit.assert_called_with(2, "SGPro", "Connect error", "TestCamera")


# ─── Process Command Queue ──────────────────────────────────────────────────


def test_processCommandQueue_empty(function):
    """Test processing empty command queue."""
    function.commandQueue = queue.Queue()
    function.processCommandQueue()


def test_processCommandQueue_single_command(function):
    """Test processing single command from queue."""
    function.commandQueue = queue.Queue()
    with mock.patch.object(type(function), "callDeviceMethod", create=True) as mock_call:
        function.commandQueue.put(
            CommandItem(cmdType="call", valueProp="focus", kwargs={"value": 100})
        )
        function.processCommandQueue()
        mock_call.assert_called_once_with("focus", value=100)


def test_processCommandQueue_multiple_commands(function):
    """Test processing multiple commands from queue."""
    function.commandQueue = queue.Queue()
    with mock.patch.object(type(function), "callDeviceMethod", create=True) as mock_call:
        function.commandQueue.put(
            CommandItem(cmdType="call", valueProp="focus", kwargs={"value": 100})
        )
        function.commandQueue.put(
            CommandItem(cmdType="call", valueProp="expose", kwargs={"duration": 10})
        )
        function.processCommandQueue()
        assert mock_call.call_count == 2


def test_processCommandQueue_unknown_cmdtype(function):
    """Test processing unknown command type."""
    function.config.deviceName = "TestCamera"
    function.commandQueue = queue.Queue()
    function.commandQueue.put(CommandItem(cmdType="unknown", valueProp="test"))
    function.processCommandQueue()


# ─── Handle Device Connect/Disconnect ────────────────────────────────────────


def test_handleDeviceConnect_success(function):
    """Test successful device connection handling."""
    function.config.deviceName = "TestCamera"
    function.config.PROTOCOL_NAME = "SGPro"
    function.PROTOCOL_NAME = "SGPro"
    function.deviceConnected = False
    with (
        mock.patch.object(function, "connectDevice") as mock_connect,
        mock.patch.object(function, "getInitialConfig"),
        mock.patch.object(function.msg, "emit"),
    ):
        mock_connect.return_value = True
        function.handleDeviceConnect()
        assert function.deviceConnected is True


def test_handleDeviceConnect_failure(function):
    """Test failed device connection handling."""
    function.config.deviceName = "TestCamera"
    function.deviceConnected = False
    with mock.patch.object(function, "connectDevice") as mock_connect:
        mock_connect.return_value = False
        function.handleDeviceConnect()
        assert function.deviceConnected is False


def test_handleDeviceDisconnect(function):
    """Test device disconnection handling."""
    function.config.deviceName = "TestCamera"
    function.config.PROTOCOL_NAME = "SGPro"
    function.PROTOCOL_NAME = "SGPro"
    function.deviceConnected = True
    with mock.patch.object(function.msg, "emit"):
        function.handleDeviceDisconnect()
    assert function.deviceConnected is False


# ─── Communication Loop ──────────────────────────────────────────────────────


def test_runnerCommunicationLoop_disconnected_state(function):
    """Test communication loop when device is disconnected."""
    function.stopEvent.clear()
    function.deviceConnected = False
    function.UPDATE_RATE = 0.25
    with (
        mock.patch.object(function, "handleDeviceConnect"),
        mock.patch.object(function.stopEvent, "wait") as mock_wait,
    ):
        mock_wait.side_effect = [None, KeyboardInterrupt()]
        with contextlib.suppress(KeyboardInterrupt):
            function.runnerCommunicationLoop()


def test_runnerCommunicationLoop_connected_state(function):
    """Test communication loop when device is connected."""
    function.stopEvent.clear()
    function.deviceConnected = True
    function.UPDATE_RATE = 0.25
    with (
        mock.patch.object(function, "pollDeviceStatus") as mock_poll_status,
        mock.patch.object(function, "pollData") as mock_poll_data,
        mock.patch.object(function, "processCommandQueue") as mock_process,
        mock.patch.object(function.stopEvent, "wait") as mock_wait,
    ):
        mock_wait.side_effect = [None, KeyboardInterrupt()]
        with contextlib.suppress(KeyboardInterrupt):
            function.runnerCommunicationLoop()
        mock_poll_status.assert_called()
        mock_poll_data.assert_called()
        mock_process.assert_called()


def test_runnerCommunicationLoop_stop_event_set(function):
    """Test communication loop stops when stopEvent is set."""
    function.stopEvent.set()
    function.deviceConnected = False
    function.runnerCommunicationLoop()


# ─── Start and Stop Communication ───────────────────────────────────────────


def test_startCommunication_clears_data(function):
    """Test that startCommunication clears data."""
    function.data = {"key": "value"}
    function.stopEvent.set()
    with mock.patch(
        "mw4.logic.drivers.frameworks.sgproClass.startWorker", return_value=mock.Mock()
    ):
        function.startCommunication()
        assert function.data == {}


def test_startCommunication_initializes_state(function):
    """Test that startCommunication initializes state correctly."""
    function.stopEvent.set()
    function.deviceConnected = True
    with mock.patch(
        "mw4.logic.drivers.frameworks.sgproClass.startWorker", return_value=mock.Mock()
    ):
        function.startCommunication()
        assert function.deviceConnected is False
        assert not function.stopEvent.is_set()


def test_startCommunication_creates_worker(function):
    """Test that startCommunication creates a worker."""
    function.stopEvent.set()
    with mock.patch("mw4.logic.drivers.frameworks.sgproClass.startWorker") as mock_start:
        mock_worker = mock.Mock()
        mock_start.return_value = mock_worker
        function.startCommunication()
        assert function.workerCommunicationLoop is not None
        assert function.workerCommunicationLoop == mock_worker


def test_startCommunication_calls_startWorker_correctly(function):
    """Test that startCommunication calls startWorker with correct arguments."""
    function.stopEvent.set()
    function.workerCommunicationLoop = None
    with mock.patch("mw4.logic.drivers.frameworks.sgproClass.startWorker") as mock_start:
        mock_worker = mock.Mock()
        mock_start.return_value = mock_worker
        function.startCommunication()
        mock_start.assert_called_once_with(
            None, function.threadPool, function.runnerCommunicationLoop
        )


def test_startCommunication_reuses_worker(function):
    """Test that startCommunication reuses worker and calls startWorker."""
    function.stopEvent.set()
    existing_worker = mock.Mock()
    function.workerCommunicationLoop = existing_worker

    with mock.patch("mw4.logic.drivers.frameworks.sgproClass.startWorker") as mock_start:
        mock_start.return_value = existing_worker
        function.startCommunication()
        mock_start.assert_called_once_with(
            existing_worker, function.threadPool, function.runnerCommunicationLoop
        )


def test_stopCommunication_sets_stop_event(function):
    """Test that stopCommunication sets the stop event."""
    function.stopEvent.clear()
    function.deviceConnected = True
    function.config.deviceName = "TestCamera"
    function.config.PROTOCOL_NAME = "SGPro"
    function.PROTOCOL_NAME = "SGPro"
    with mock.patch.object(function.msg, "emit"):
        function.stopCommunication()
    assert function.stopEvent.is_set()
    assert function.deviceConnected is False


def test_stopCommunication_emits_message(function):
    """Test that stopCommunication emits removal message."""
    function.stopEvent.clear()
    function.deviceConnected = True
    function.config.deviceName = "TestCamera"
    function.config.PROTOCOL_NAME = "SGPro"
    function.PROTOCOL_NAME = "SGPro"
    with mock.patch.object(function.msg, "emit") as mock_emit:
        function.stopCommunication()
    mock_emit.assert_called()


# ─── Discover Devices ────────────────────────────────────────────────────────


def test_discoverDevices_camera(function):
    """Test device discovery for camera type."""
    devices = ["Camera1", "Camera2"]
    with mock.patch.object(function, "enumerateDevices") as mock_enum:
        mock_enum.return_value = devices
        result = function.discoverDevices("Camera")
        assert result == devices


def test_discoverDevices_empty_result(function):
    """Test device discovery with no devices found."""
    with mock.patch.object(function, "enumerateDevices") as mock_enum:
        mock_enum.return_value = []
        result = function.discoverDevices("Camera")
        assert result == []


# ─── Base Methods (inherited from DriverData) ───────────────────────────────


def test_getInitialConfig_override(function):
    """Test that getInitialConfig is overridable."""
    function.getInitialConfig()


def test_pollData_override(function):
    """Test that pollData is overridable."""
    function.pollData()


# ─── Edge Cases and Integration ──────────────────────────────────────────────


def test_multiple_queue_operations(function):
    """Test multiple queue operations in sequence."""
    function.commandQueue = queue.Queue()
    function.callDeviceMethodQueued("focus", value=50)
    function.callDeviceMethodQueued("expose", duration=5)
    function.callDeviceMethodQueued("save", path="/tmp")
    assert function.commandQueue.qsize() == 3


def test_requestProperty_url_construction(function):
    """Test correct URL construction for requestProperty."""
    function.config.hostAddress = "192.168.1.1"
    function.config.port = 8080
    with mock.patch("requests.get") as mock_get:
        mock_response = mock.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}
        mock_get.return_value = mock_response
        function.requestProperty("testProp")
        called_url = mock_get.call_args[0][0]
        assert called_url == "http://192.168.1.1:8080/testProp?format=json"


def test_createDevice_url_encoding(function):
    """Test proper URL encoding of device names with spaces."""
    function.config.deviceName = "My Test Camera Device"
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True}
        function.createDevice()
        called_prop = mock_request.call_args[0][0]
        assert "My%20Test%20Camera%20Device" in called_prop


def test_connect_retry_timing(function):
    """Test that retry uses correct timing."""
    function.config.deviceName = "TestCamera"
    with (
        mock.patch.object(function, "createDevice") as mock_connect,
        mock.patch.object(function.stopEvent, "wait", return_value=False) as mock_sleep,
    ):
        mock_connect.return_value = False
        function.connectDevice()
        assert mock_sleep.call_count == 5


def test_device_state_persistence(function):
    """Test that device state persists correctly."""
    function.config.deviceName = "TestCamera"
    function.deviceConnected = False
    response = {"State": "CONNECTED", "Message": "Ready"}
    with (
        mock.patch.object(function, "getInitialConfig"),
        mock.patch.object(function, "requestProperty") as mock_request,
    ):
        mock_request.return_value = response
        function.pollDeviceStatus()
        assert function.deviceConnected is True
        function.pollDeviceStatus()
        assert function.deviceConnected is True


def test_processCommandQueue_queue_empty_during_iteration(function):
    """Test processing command queue race condition when it becomes empty."""
    function.commandQueue = queue.Queue()
    function.commandQueue.put(CommandItem(cmdType="call", valueProp="focus", kwargs={}))
    call_count = 0

    def mock_empty():
        nonlocal call_count
        call_count += 1
        return call_count != 1

    with (
        mock.patch.object(function.commandQueue, "empty", side_effect=mock_empty),
        mock.patch.object(function.commandQueue, "get_nowait") as mock_get,
    ):
        mock_get.side_effect = queue.Empty()
        function.processCommandQueue()


def test_runnerCommunicationLoop_connected_state_lost_on_poll(function):
    function.stopEvent.clear()
    function.deviceConnected = True
    function.UPDATE_RATE = 0.25

    def lostConnection() -> None:
        function.deviceConnected = False

    with (
        mock.patch.object(function, "pollDeviceStatus", side_effect=lostConnection),
        mock.patch.object(function, "pollData") as mock_poll_data,
        mock.patch.object(function, "processCommandQueue") as mock_process,
        mock.patch.object(function.stopEvent, "wait", side_effect=KeyboardInterrupt()),
    ):
        with contextlib.suppress(KeyboardInterrupt):
            function.runnerCommunicationLoop()
        mock_poll_data.assert_not_called()
        mock_process.assert_not_called()


# ─── N.I.N.A. ───────────────────────────────────────────────────────────────


@pytest.fixture
def nina():
    func = SGProClass(parent=Parent())
    func.config.deviceName = SGProClass.NINA_CONTROLLED
    return func


@pytest.mark.parametrize("deviceType", ["camera", "Camera"])
def test_apiType_isCapitalized(deviceType):
    assert SGProClass.apiType(deviceType) == "Camera"


@pytest.mark.parametrize(
    "valueProp, timeout",
    [
        ("enumdevices/Camera", SGProClass.SLOW_TIMEOUT),
        ("connectdevice/Camera/test", SGProClass.SLOW_TIMEOUT),
        ("devicestatus/Camera", SGProClass.SGPRO_TIMEOUT),
    ],
)
@pytest.mark.parametrize("params", [None, {"key": 1}])
def test_requestProperty_waitsLongerForSlowCalls(nina, valueProp, timeout, params):
    with mock.patch(
        "mw4.logic.drivers.frameworks.sgproClass.safeRequest", return_value=None
    ) as mock_request:
        assert nina.requestProperty(valueProp, params) == {}
    assert mock_request.call_args.kwargs["timeout"] == timeout


@pytest.mark.parametrize(
    "response, expected",
    [
        ({"State": 0}, ("IDLE", "idle, image is ready", True)),
        ({"State": 1}, ("CAPTURING", "integrating", True)),
        ({"State": 5}, ("DISCONNECTED", "disconnected", True)),
        ({"State": 9}, ("STATE9", "busy", True)),
        ({"State": "IDLE", "Message": "ready"}, ("IDLE", "ready", False)),
        ({}, ("", None, False)),
    ],
)
def test_getDeviceStatus_translatesNumericStates(nina, response, expected):
    with mock.patch.object(nina, "requestProperty", return_value=response):
        assert nina.getDeviceStatus() == expected


@pytest.mark.parametrize("state, connected", [(0, True), (5, False)])
def test_connectDevice_usesCameraConnectedInNina(nina, state, connected):
    with mock.patch.object(nina, "requestProperty", return_value={"State": state}) as mock_request:
        assert nina.connectDevice() is connected
    mock_request.assert_called_once_with("devicestatus/Camera")
    nina.msg.emit.assert_not_called()


@pytest.mark.parametrize(
    "state, devices, expected",
    [
        (5, ["ASI"], [SGProClass.NINA_CONTROLLED, "ASI"]),
        ("IDLE", ["ASI"], ["ASI"]),
        (5, None, []),
    ],
    ids=["nina", "sgpro", "noDevices"],
)
def test_enumerateDevices_offersNinaCamera(nina, state, devices, expected):
    def answer(prop):
        return {"State": state} if prop.startswith("devicestatus") else {"Devices": devices}

    with mock.patch.object(nina, "requestProperty", side_effect=answer):
        assert nina.enumerateDevices("camera") == expected


def test_pollDeviceStatus_storesNinaState(nina):
    nina.deviceConnected = True
    with mock.patch.object(nina, "requestProperty", return_value={"State": 1}):
        nina.pollDeviceStatus()
    assert nina.data["Device.Status"] == "CAPTURING"
    assert nina.data["Device.Message"] == "integrating"
