# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import pytest
import requests
from mw4.gui.extWindows.uploadPopupW import UploadPopup
from mw4.gui.utilities.qtMain import MWidget
from pathlib import Path
from PySide6.QtCore import QEventLoop
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    widget = MWidget()
    widget.app = makeApp()
    window = UploadPopup(widget, "http://localhost", [], Path())
    window.parentW = widget
    yield window
    window.pollStatusRunState = False
    if window.loop is not None and window.loop.isRunning():
        window.loop.quit()
    window.workerUploadFile = None
    window.workerPollStatus = None
    window.close()
    window.deleteLater()
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


@pytest.fixture
def mocked_timer(monkeypatch):
    def immediate(ms, callback):
        callback()

    monkeypatch.setattr(
        "mw4.gui.extWindows.uploadPopupW.QTimer.singleShot", staticmethod(immediate)
    )


def test_setIcon(function):
    function.setIcon()


def test_showWindow(function):
    with mock.patch.object(function, "show"):
        function.showWindow()
        function.show.assert_called_once()
        assert function.titleBar.windowFixed
        assert function.minimumHeight() <= 150
        assert function.minimumWidth() <= 400


def test_setProgressBarColor(function):
    function.setProgressBarColor("red")
    assert "red" in function.ui.progressBar.styleSheet()


def test_setProgressBarToValue(function):
    function.setProgressBarToValue(0)
    assert function.ui.progressBar.value() == 0


def test_setStatusTextToValue(function):
    function.setStatusTextToValue("test")
    assert function.ui.statusText.text() == "test"


def test_sendProgressValue(function):
    function.sendProgressValue("12")


def test_sendProgressValue_noDigits(function):
    function.signalProgress = mock.Mock()
    function.sendProgressValue("no digits")
    function.signalProgress.emit.assert_not_called()


def test_pollDispatcherHelper(function):
    text = "Processing"
    function.pollDispatcherHelper(text)
    assert not function.pollStatusRunState


def test_sendProgressStatus_variantZ(function):
    text = [""]
    function.sendProgressStatus(text)


def test_sendProgressStatus_variantA(function):
    text = ["Uploading"]
    function.sendProgressStatus(text)


def test_sendProgressStatus_variantB(function):
    text = ["Processing"]
    function.sendProgressStatus(text)


def test_sendProgressStatus_variantC(function):
    text = ["Processing", "elements file."]
    with mock.patch.object(function, "sendProgressValue"):
        function.sendProgressStatus(text)
        assert not function.returnValues["successMount"]


def test_sendProgressStatus_variantD(function):
    text = ["Processing", "file failed"]
    with mock.patch.object(function, "sendProgressValue"):
        function.sendProgressStatus(text)
        assert not function.returnValues["successMount"]


def test_sendProgressStatus_variantE(function):
    text = ["Processing", "elements saved."]
    with mock.patch.object(function, "sendProgressValue"):
        function.sendProgressStatus(text)
        assert function.returnValues["successMount"]
        assert not function.pollStatusRunState


def test_sendProgressStatus_variantF(function):
    text = ["Processing", "data updated."]
    with mock.patch.object(function, "sendProgressValue"):
        function.sendProgressStatus(text)
        assert function.returnValues["successMount"]
        assert not function.pollStatusRunState


def test_sendProgressStatus_variantG(function):
    text = ["Processing", "90"]
    with mock.patch.object(function, "sendProgressValue"):
        function.sendProgressStatus(text)


def test_sendProgressStatus_variantH(function):
    text = ["test"]
    function.sendProgressStatus(text)


def test_generateURLStatus_variantA(function):
    val = function.generateURLStatus()
    assert "http://" in val
    assert "/bin/uploadst" in val


def test_getStatus_variantA(function):
    class Test:
        status_code = 202
        text = "test"

    function.pollStatusRunState = True
    with mock.patch.object(requests, "get", return_value=Test()):
        function.getStatus()
        assert not function.pollStatusRunState
        assert not function.returnValues["successMount"]


def test_getStatus_variantB(function):
    class Test:
        status_code = 200
        text = "test"

    function.pollStatusRunState = True
    with mock.patch.object(requests, "get", return_value=Test()):
        function.returnValues["successMount"] = False
        function.getStatus()
        assert function.pollStatusRunState
        assert not function.returnValues["successMount"]


def test_pollStatus_variantA(function):
    def getStatus():
        function.pollStatusRunState = False

    function.pollStatusRunState = True
    temp = function.getStatus
    function.getStatus = getStatus

    with mock.patch.object(function, "sendProgressStatus"):
        function.runnerPollStatus()

    function.getStatus = temp


def test_prepareFiles_variantA(function):
    function.dataTypes = ["comet"]
    with mock.patch("builtins.open", mock.mock_open(read_data=b"")):
        val = function.prepareFiles()
        assert val


def test_prepareFiles_variantB(function):
    function.dataTypes = ["test"]
    with mock.patch("builtins.open", mock.mock_open(read_data=b"")):
        val = function.prepareFiles()
        assert not val


def test_generateURL(function):
    val = function.generateURL()
    assert "http://" in val
    assert "/bin/upload" in val


def test_deleteHostData_variantA(function):
    class Test:
        status_code = 200

    with mock.patch.object(requests, "delete", return_value=Test()) as m:
        val = function.deleteHostData()
        assert val
        _, kwargs = m.call_args
        assert kwargs.get("timeout") == 10  # SEC-4


def test_deleteHostData_variantB(function):
    class Test:
        status_code = 204

    with mock.patch.object(requests, "delete", return_value=Test()) as m:
        val = function.deleteHostData()
        assert val
        _, kwargs = m.call_args
        assert kwargs.get("timeout") == 10  # SEC-4


def test_deleteHostData_variantC(function):
    class Test:
        status_code = 400

    with mock.patch.object(requests, "delete", return_value=Test()) as m:
        val = function.deleteHostData()
        assert not val
        _, kwargs = m.call_args
        assert kwargs.get("timeout") == 10  # SEC-4


def test_deleteHostData_variantD(function):
    with (
        mock.patch.object(requests, "delete", side_effect=requests.RequestException("Error")),
        pytest.raises(requests.RequestException),
    ):
        function.deleteHostData()


def test_postHostData_variantA(function):
    class Test:
        status_code = 202

    with mock.patch.object(requests, "post", return_value=Test()) as m:
        val = function.postHostData({})
        assert val
        _, kwargs = m.call_args
        assert kwargs.get("timeout") == 10  # SEC-4


def test_postHostData_variantB(function):
    class Test:
        status_code = 400

    with mock.patch.object(requests, "post", return_value=Test()) as m:
        val = function.postHostData({})
        assert not val
        _, kwargs = m.call_args
        assert kwargs.get("timeout") == 10  # SEC-4


def test_uploadFileWorker_variantA(function):
    with (
        mock.patch.object(function, "deleteHostData", return_value=False),
        mock.patch.object(function, "prepareFiles"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch.object(function, "postHostData"),
    ):
        assert not function.runnerUploadFile()


def test_uploadFileWorker_variantB(function):
    with (
        mock.patch.object(function, "deleteHostData", return_value=True),
        mock.patch.object(function, "prepareFiles"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch.object(function, "postHostData", return_value=False),
    ):
        assert not function.runnerUploadFile()


def test_uploadFileWorker_variantC(function):
    with (
        mock.patch.object(function, "deleteHostData", return_value=True),
        mock.patch.object(function, "prepareFiles"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch.object(function, "postHostData", return_value=True),
    ):
        assert function.runnerUploadFile()


def test_finalizeUpload_variantA(function):
    function.closing = True
    with mock.patch.object(function, "close") as mockClose:
        function.finalizeUpload()
    mockClose.assert_not_called()


def test_finalizeUpload_variantB(function):
    function.closing = False
    function.uploadFinished = True
    function.pollFinished = False
    with mock.patch.object(function, "close") as mockClose:
        function.finalizeUpload()
    mockClose.assert_not_called()


def test_finishPollStatus_variantA(function, mocked_timer):
    function.closing = False
    function.uploadFinished = True
    function.pollFinished = False
    function.returnValues["success"] = True
    function.returnValues["successMount"] = False
    with mock.patch.object(function, "close") as mockClose:
        function.finishPollStatus()
    assert function.pollFinished
    mockClose.assert_called_once()


def test_closePopup_variantA(function, mocked_timer):
    function.closing = False
    function.uploadFinished = False
    function.pollFinished = True
    with mock.patch.object(function, "close") as mockClose:
        function.closePopup(False)
    assert function.returnValues["success"] is False
    assert function.pollStatusRunState is False
    mockClose.assert_called_once()


def test_closePopup_variantB(function, mocked_timer):
    function.closing = False
    function.uploadFinished = False
    function.pollFinished = False
    function.returnValues["successMount"] = True
    with (
        mock.patch.object(function, "close") as mockClose,
        mock.patch("mw4.gui.extWindows.uploadPopupW.startWorker") as worker,
    ):
        function.closePopup(True)
    mockClose.assert_not_called()
    assert worker.call_args.args[2] == function.runnerPollStatus


def test_closePopup_variantC(function, mocked_timer):
    function.closing = False
    function.uploadFinished = False
    function.pollFinished = True
    function.returnValues["successMount"] = True
    with (
        mock.patch.object(function, "close") as mockClose,
        mock.patch("mw4.gui.extWindows.uploadPopupW.startWorker"),
    ):
        function.closePopup(True)
    mockClose.assert_called_once()


def test_exec_variantA(function):
    with (
        mock.patch.object(function, "showWindow"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch("mw4.gui.extWindows.uploadPopupW.QEventLoop") as mock_loop_cls,
    ):
        mock_loop = mock.MagicMock(spec=QEventLoop)
        mock_loop_cls.return_value = mock_loop
        function.returnValues["success"] = True
        function.returnValues["successMount"] = True
        result = function.exec()
        assert result
        mock_loop.exec.assert_called_once()


def test_exec_variantB(function):
    with (
        mock.patch.object(function, "showWindow"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch("mw4.gui.extWindows.uploadPopupW.QEventLoop") as mock_loop_cls,
    ):
        mock_loop = mock.MagicMock(spec=QEventLoop)
        mock_loop_cls.return_value = mock_loop
        function.returnValues["success"] = False
        result = function.exec()
        assert not result
        mock_loop.exec.assert_called_once()


def test_exec_mountFailure(function):
    with (
        mock.patch.object(function, "showWindow"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch("mw4.gui.extWindows.uploadPopupW.QEventLoop"),
    ):
        function.returnValues["success"] = True
        function.returnValues["successMount"] = False
        assert not function.exec()


def test_finishUploadFile_error(function):
    function.uploadFinished = False
    with mock.patch.object(function, "closePopup") as close:
        function.finishUploadFile()
        close.assert_called_once_with(False)
    function.uploadFinished = True
    with mock.patch.object(function, "closePopup") as close:
        function.finishUploadFile()
        close.assert_not_called()


def test_runnerPollStatus_timeout(function):
    function.returnValues["successMount"] = False
    with (
        mock.patch("mw4.gui.extWindows.uploadPopupW.time.monotonic", side_effect=[0, 60]),
        mock.patch.object(function, "msg") as msg,
    ):
        function.runnerPollStatus()
    assert not function.pollStatusRunState
    assert not function.returnValues["successMount"]
    msg.emit.assert_called_once_with(2, "Upload", "Error", "Mount processing timed out")


@pytest.mark.parametrize("mountSuccess", [True, False])
def test_upload_waitsForMountProcessing(function, qtbot, mountSuccess):
    popup = UploadPopup(function.parentW, "localhost", [], Path())
    events = []

    def upload():
        events.append("upload")
        return True

    def status():
        events.append("status")
        return ["Processing", "data updated." if mountSuccess else "file failed"]

    with (
        mock.patch.object(popup, "runnerUploadFile", side_effect=upload),
        mock.patch.object(popup, "getStatus", side_effect=status),
    ):
        assert popup.exec() is mountSuccess
        assert events == ["upload", "status"]
        qtbot.wait(600)


def test_upload_variantA(function):
    with mock.patch.object(UploadPopup, "exec", return_value=True):
        result = UploadPopup.upload(function.parentW, "http://localhost", [], Path())
        assert result


def test_upload_variantB(function):
    with mock.patch.object(UploadPopup, "exec", return_value=False):
        result = UploadPopup.upload(function.parentW, "http://localhost", [], Path())
        assert not result
