# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import cv2
import numpy as np
import pytest
from mw4.gui.extWindows.video import videoBase
from mw4.gui.extWindows.video.videoBase import VideoWindowBase
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtCore import QThread
from PySide6.QtGui import QCloseEvent, QImage
from PySide6.QtWidgets import QApplication, QSizePolicy
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = VideoWindowBase(app=makeApp())
    yield func
    QApplication.processEvents()


def test_closeEvent_stopsVideoAndClosesBase(function):
    event = QCloseEvent()
    with (
        mock.patch.object(function, "stopVideo") as stopVideo,
        mock.patch.object(MWidget, "closeEvent") as closeEvent,
    ):
        function.closeEvent(event)

    stopVideo.assert_called_once()
    closeEvent.assert_called_once_with(event)


def test_colorChange_appliesCurrentStyle(function):
    with mock.patch.object(function, "setStyleSheet") as setStyle:
        function.colorChange()
    setStyle.assert_called_once_with(function.mw4Style)


def test_showWindow_connectsControlsAndApplicationSignals(function):
    with (
        mock.patch.object(function, "show") as show,
        mock.patch.object(function, "checkAuth") as checkAuth,
    ):
        function.showWindow()

    show.assert_called_once()
    checkAuth.assert_called_once()
    assert function.ui.videoStop.property("run") == "true"
    with mock.patch.object(function, "startVideo") as startVideo:
        function.ui.videoStart.click()
    startVideo.assert_called_once()

    with mock.patch.object(function, "stopVideo") as stopVideo:
        function.ui.videoStop.click()
        function.ui.videoSource.setCurrentIndex(1)
    assert stopVideo.call_count == 2

    with mock.patch.object(function, "restartVideo") as restartVideo:
        function.ui.frameRate.setCurrentIndex(1)
    restartVideo.assert_called_once()

    with mock.patch.object(function, "authPopup") as authPopup:
        function.ui.authPopup.click()
    authPopup.assert_called_once()

    with mock.patch.object(function, "colorChange") as colorChange:
        function.app.signals.ui.colorChange.emit()
    colorChange.assert_called_once()

    with mock.patch.object(function, "count") as count:
        function.app.timeMgr.update0_1s.emit()
    count.assert_called_once()


@pytest.mark.parametrize("running", [False, True])
def test_sendImage_convertsFrameAndEmitsOnlyWhileRunning(function, running):
    frame = np.arange(12, dtype=np.uint8).reshape((2, 2, 3))
    image = QImage(2, 2, QImage.Format.Format_RGB32)
    function.capture = mock.Mock()
    function.capture.retrieve.return_value = (True, frame)
    function.running = running
    received = []

    def recordImage(receivedImage):
        received.append(receivedImage)

    function.pixmapReady.connect(recordImage)
    try:
        with (
            mock.patch.object(videoBase.cv2, "cvtColor", return_value=frame) as convert,
            mock.patch.object(
                videoBase.qimage2ndarray, "array2qimage", return_value=image
            ) as arrayToImage,
        ):
            function.sendImage()
    finally:
        function.pixmapReady.disconnect(recordImage)

    function.capture.retrieve.assert_called_once()
    convert.assert_called_once_with(frame, cv2.COLOR_BGR2RGB)
    arrayToImage.assert_called_once()
    if running:
        assert len(received) == 1
        assert received[0] == image
    else:
        assert received == []


def test_sendImage_emitsCompatibilityMessageWhenConversionFails(function):
    function.capture = mock.Mock()
    function.capture.retrieve.return_value = (True, np.zeros((1, 1, 3), dtype=np.uint8))
    messages = []

    def callback(*args):
        messages.append(args)

    function.msg.connect(callback)
    try:
        with mock.patch.object(videoBase.cv2, "cvtColor", side_effect=cv2.error("unsupported")):
            function.sendImage()
    finally:
        function.msg.disconnect(callback)

    assert len(messages) == 1
    assert messages[0][:3] == (2, "Video", "Compatibility")
    assert "unsupported" in messages[0][3]


def test_count_incrementsRunningCounter(function):
    function.runningCounter = 0
    function.count()
    assert function.runningCounter == 1


@pytest.mark.parametrize(
    ("error", "messageType"),
    [
        (cv2.error("camera failure"), "Camera error"),
        (OSError("camera failure"), "Camera error"),
        (AttributeError("camera failure"), "Camera error"),
        (RuntimeError("camera failure"), "Camera error"),
    ],
)
def test_runnerVideo_reportsOpenFailuresAndStops(function, error, messageType):
    capture = mock.Mock()
    capture.open.side_effect = error
    function.capture = capture
    function.running = True
    messages = []

    def callback(*args):
        messages.append(args)

    function.msg.connect(callback)
    try:
        function.runnerVideo("camera", 2)
    finally:
        function.msg.disconnect(callback)

    assert function.running is False
    capture.open.assert_called_once_with("camera")
    capture.release.assert_not_called()
    assert messages[0][:3] == (2, "Video", messageType)


def test_runnerVideo_reportsUnavailableSourceAndStops(function):
    capture = mock.Mock()
    capture.isOpened.return_value = False
    function.capture = capture
    function.running = True
    messages = []

    def callback(*args):
        messages.append(args)

    function.msg.connect(callback)
    try:
        function.runnerVideo("camera", 2)
    finally:
        function.msg.disconnect(callback)

    assert function.running is False
    capture.open.assert_called_once_with("camera")
    capture.release.assert_not_called()
    assert messages == [(2, "Video", "Camera", "camera not available")]


def test_runnerVideo_grabsFramesAtConfiguredRateAndReleasesCapture(function):
    capture = mock.Mock()
    capture.isOpened.return_value = True
    grabCount = 0

    def grabFrame():
        nonlocal grabCount
        grabCount += 1
        function.count()
        if grabCount == 3:
            function.running = False
        return True

    capture.grab.side_effect = grabFrame
    function.capture = capture
    function.running = True
    function.runningCounter = 15
    with mock.patch.object(function, "sendImage") as sendImage:
        function.runnerVideo("camera", 2)

    capture.open.assert_called_once_with("camera")
    assert function.runningCounter == 3
    assert grabCount == 3
    sendImage.assert_called_once()
    capture.release.assert_called_once()


@pytest.mark.parametrize("error", [None, cv2.error("capture failed"), OSError("capture failed")])
def test_runnerVideo_stopsWhenFrameGrabFails(function, error, qtbot):
    capture = mock.Mock()
    capture.isOpened.return_value = True
    capture.grab.return_value = False
    capture.grab.side_effect = error
    function.capture = capture
    function.running = True
    function.ui.videoStart.setProperty("run", "true")
    function.ui.videoStop.setProperty("run", "false")
    messages = mock.Mock()
    function.msg.connect(messages)

    try:
        with (
            mock.patch.object(function, "sendImage") as sendImage,
            qtbot.waitSignal(function.videoStopped, timeout=1000),
        ):
            function.runnerVideo("camera", 2)
    finally:
        function.msg.disconnect(messages)

    sendImage.assert_not_called()
    capture.release.assert_called_once()
    assert function.running is False
    assert function.ui.videoStart.property("run") == "false"
    assert function.ui.videoStop.property("run") == "true"
    messages.assert_called_once_with(2, "Video", "Camera error", "Video frame grab failed")


def test_runnerVideo_doesNotReportFailureAfterUserStops(function):
    capture = mock.Mock()
    capture.isOpened.return_value = True
    function.capture = capture
    function.running = True

    def stopWhileGrabbing():
        function.running = False
        return False

    capture.grab.side_effect = stopWhileGrabbing
    with mock.patch.object(function, "videoStopped") as videoStopped:
        function.runnerVideo("camera", 2)
    capture.release.assert_called_once()
    videoStopped.emit.assert_not_called()


def test_handleVideoStopped_doesNotStopRestartedStream(function):
    function.running = True
    with mock.patch.object(function, "stopVideo") as stopVideo:
        function.handleVideoStopped()
    stopVideo.assert_not_called()


def test_runnerVideo_workerFailureStopsVideoOnGuiThread(function, qtbot):
    capture = mock.Mock()
    capture.isOpened.return_value = True
    capture.grab.return_value = False
    function.capture = capture
    function.running = True
    function.ui.videoStop.setProperty("run", "false")
    stopThreads = []
    stopVideo = function.stopVideo

    def recordStop():
        stopThreads.append(QThread.currentThread())
        stopVideo()

    with mock.patch.object(function, "stopVideo", side_effect=recordStop):
        with qtbot.waitSignal(function.videoStopped, timeout=5000):
            worker = videoBase.startWorker(
                None, function.threadPool, function.runnerVideo, "camera", 2
            )
        qtbot.waitUntil(lambda: bool(stopThreads), timeout=5000)
        assert function.threadPool.waitForDone(5000)
    assert worker is not None
    assert stopThreads == [QApplication.instance().thread()]
    assert function.ui.videoStop.property("run") == "true"
    assert not function.running
    capture.release.assert_called_once_with()


@pytest.mark.parametrize(
    ("url", "user", "password", "sourceIndex", "frameRateIndex", "expectedSource", "rate"),
    [
        ("camera", "user", "pass", 0, 1, "rtsp://user:pass@camera", 5),
        ("http://camera", "", "", 3, 4, "http://camera", 50),
        ("", "", "", 1, 0, "http://", 2),
    ],
)
def test_startVideo_startsSelectedSource(
    function, url, user, password, sourceIndex, frameRateIndex, expectedSource, rate
):
    function.ui.videoURL.setText(url)
    function.ui.videoSource.setCurrentIndex(sourceIndex)
    function.ui.frameRate.setCurrentIndex(frameRateIndex)
    function.user = user
    function.password = password
    function.workerVideo = None
    capture = mock.Mock()
    worker = object()
    with (
        mock.patch.object(videoBase.cv2, "VideoCapture", return_value=capture) as videoCapture,
        mock.patch.object(videoBase, "startWorker", return_value=worker) as startWorker,
    ):
        function.startVideo()

    videoCapture.assert_called_once_with()
    capture.setExceptionMode.assert_called_once_with(True)
    startWorker.assert_called_once_with(
        None, function.threadPool, function.runnerVideo, expectedSource, rate
    )
    assert function.capture is capture
    assert function.workerVideo is worker
    assert function.running is True
    assert function.ui.videoStart.property("run") == "true"
    assert function.ui.videoStop.property("run") == "false"


def test_startVideo_withoutUrlAndDefaultSourceDoesNothing(function):
    function.ui.videoURL.setText("")
    function.ui.videoSource.setCurrentIndex(0)
    with (
        mock.patch.object(videoBase.cv2, "VideoCapture") as videoCapture,
        mock.patch.object(videoBase, "startWorker") as startWorker,
    ):
        function.startVideo()

    videoCapture.assert_not_called()
    startWorker.assert_not_called()


def test_stopVideo_stopsAndEmitsClearSignal(function):
    function.running = True
    received = []

    def callback(image):
        received.append(image)

    function.pixmapReady.connect(callback)
    with mock.patch.object(videoBase, "changeStyleDynamic") as changeStyle:
        function.stopVideo()
    function.pixmapReady.disconnect(callback)

    assert function.running is False
    assert received == [None]
    assert changeStyle.call_args_list == [
        mock.call(function.ui.videoStart, "run", "false"),
        mock.call(function.ui.videoStop, "run", "true"),
    ]


def test_restartVideo_stopsBeforeSchedulingRestart(function):
    calls = []
    with (
        mock.patch.object(function, "stopVideo") as stopVideo,
        mock.patch.object(function, "startVideo") as startVideo,
        mock.patch.object(
            videoBase.QTimer,
            "singleShot",
            side_effect=lambda delay, callback: calls.append((delay, callback)),
        ) as singleShot,
    ):
        function.restartVideo()

    stopVideo.assert_called_once()
    singleShot.assert_called_once()
    assert calls[0][0] == 1000
    calls[0][1]()
    startVideo.assert_called_once()


@pytest.mark.parametrize(("imageIsNone", "running"), [(True, True), (False, False)])
def test_receivedImage_clearsViewWhenNoDisplayableImage(function, imageIsNone, running):
    image = None if imageIsNone else QImage(10, 10, QImage.Format.Format_RGB32)
    function.running = running
    with mock.patch.object(function.ui.video, "clear") as clear:
        function.receivedImage(image)
    clear.assert_called_once()


def test_receivedImage_displaysImageWhileRunning(function):
    image = QImage(10, 10, QImage.Format.Format_RGB32)
    function.running = True
    with (
        mock.patch.object(function.ui.video, "width", return_value=100),
        mock.patch.object(function.ui.video, "height", return_value=80),
        mock.patch.object(function.ui.video, "setSizePolicy") as setSizePolicy,
        mock.patch.object(function.ui.video, "setPixmap") as setPixmap,
    ):
        function.receivedImage(image)

    setSizePolicy.assert_called_once_with(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
    pixmap = setPixmap.call_args.args[0]
    assert not pixmap.isNull()
    assert pixmap.width() == 100
    assert pixmap.height() == 80


def test_receivedImage_isRegisteredQtSlot(function):
    signatures = [
        bytes(function.metaObject().method(index).methodSignature())
        for index in range(function.metaObject().methodCount())
    ]
    assert any(signature.startswith(b"receivedImage(") for signature in signatures)


@pytest.mark.parametrize(
    ("user", "password", "expected"), [("", "", False), ("user", "pass", True)]
)
def test_checkAuth_setsAuthenticationStyle(function, user, password, expected):
    function.user = user
    function.password = password
    with mock.patch.object(videoBase, "changeStyleDynamic") as changeStyle:
        function.checkAuth()
    changeStyle.assert_called_once_with(function.ui.authPopup, "run", expected)


@pytest.mark.parametrize(
    ("responses", "expectedUser", "expectedPassword", "restart"),
    [
        ([("newUser", False), ("newPass", True)], "oldUser", "oldPass", False),
        ([("newUser", True), ("newPass", False)], "oldUser", "oldPass", False),
        ([("newUser", True), ("newPass", True)], "newUser", "newPass", True),
    ],
)
def test_authPopup_updatesCredentialsOnlyWhenBothDialogsAccepted(
    function, responses, expectedUser, expectedPassword, restart
):
    function.user = "oldUser"
    function.password = "oldPass"
    with (
        mock.patch.object(MWInputDialog, "getText", side_effect=responses) as getText,
        mock.patch.object(function, "checkAuth") as checkAuth,
        mock.patch.object(function, "restartVideo") as restartVideo,
    ):
        function.authPopup()

    assert getText.call_count == 2
    assert function.user == expectedUser
    assert function.password == expectedPassword
    if restart:
        checkAuth.assert_called_once()
        restartVideo.assert_called_once()
    else:
        checkAuth.assert_not_called()
        restartVideo.assert_not_called()
