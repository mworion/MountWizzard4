# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pytest
from astropy.io import fits
from mw4.base.cameraKeys import CCD_INFO_CCD_PIXEL_SIZE_X, CCD_INFO_CCD_PIXEL_SIZE_Y
from mw4.logic.drivers.camera.camera import Camera
from mw4.logic.drivers.camera.cameraSGPro import CameraSGPro
from mw4.logic.drivers.frameworks.sgproClass import SGProClass
from pathlib import Path
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(makeApp) -> None:
    app = makeApp()
    camera = Camera(app)
    camera.exposureTime = 1
    camera.binning = 1
    camera.focalLength = 1
    camera.posXASCOM = 0
    camera.posYASCOM = 0
    camera.widthASCOM = 100
    camera.heightASCOM = 100
    camera.fastReadout = False
    camera.imagePath = Path("/tmp/test.fits")
    func = CameraSGPro(camera)
    func.parent = camera
    yield func


def test_cameraSGPro_inheritsFromSGProClass(function) -> None:
    assert isinstance(function, SGProClass)


def test_cameraSGPro_instantiation(function) -> None:
    assert function is not None


def test_getInitialConfig(function) -> None:
    function.data.clear()
    function.getInitialConfig()
    assert function.data.get("CCD_BINNING.HOR_BIN") == 1


def test_sendDownloadMode(function) -> None:
    function.sendDownloadMode()


def test_sendCoolerSwitch(function) -> None:
    function.sendCoolerSwitch(coolerOn=True)


def test_sendCoolerTemp(function) -> None:
    function.sendCoolerTemp(temperature=-10)


def test_sendOffset(function) -> None:
    function.sendOffset(offset=10)


def test_sendGain(function) -> None:
    function.sendGain(gain=100)


def test_captureImage(function) -> None:
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True, "Receipt": "1234"}
        suc, response = function.captureImage(params={})
        assert suc is True
        assert response["Receipt"] == "1234"
        mock_request.assert_called_once_with("image", params={})


def test_abortImage(function) -> None:
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True}
        result = function.abortImage()
        assert result is True
        mock_request.assert_called_once_with("abortimage")


def test_getImagePath(function) -> None:
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True, "Message": "/tmp/image.fits"}
        suc, imagePath = function.getImagePath(receipt="1234")
        assert suc is True
        assert imagePath == "/tmp/image.fits"
        mock_request.assert_called_once_with("imagepath/1234")


def test_getCameraProps(function) -> None:
    with mock.patch.object(function, "requestProperty") as mock_request:
        mock_request.return_value = {"Success": True, "Props": {}}
        suc, _response = function.getCameraProps()
        assert suc is True
        mock_request.assert_called_once_with("cameraprops")


def test_abort(function) -> None:
    with mock.patch.object(function, "abortImage", return_value=True) as mock_abort:
        result = function.abort()
        assert result is True
        mock_abort.assert_called_once()


def test_expose(function) -> None:
    with mock.patch.object(function.threadPool, "start") as mock_start:
        function.expose()
        mock_start.assert_called_once()
        assert function.workerExpose is not None


def test_startExpose_captureImage_fails(function) -> None:
    function.parent.exposing = True
    with mock.patch.object(function, "captureImage", return_value=(False, {})):
        receipt = function.startExpose()
    assert receipt == ""


def test_startExpose_no_receipt(function) -> None:
    function.parent.exposing = True
    with mock.patch.object(function, "captureImage", return_value=(True, {})):
        receipt = function.startExpose()
    assert receipt == ""


def test_startExpose_success(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "integrating"
    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1234"})),
        mock.patch.object(function.stopEvent, "wait", return_value=False),
    ):
        receipt = function.startExpose()
    assert receipt == "1234"


def test_startExpose_waits_for_integrating(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "waiting"
    callCount = 0

    def sleepSideEffect(*args, **kwargs):
        nonlocal callCount
        callCount += 1
        if callCount == 1:
            function.data["Device.Message"] = "integrating"

    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1234"})),
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        receipt = function.startExpose()
    assert receipt == "1234"


def test_runExpose(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "integrating"
    callCount = 0

    def sleepSideEffect(*args, **kwargs):
        nonlocal callCount
        callCount += 1
        if callCount == 1:
            function.data["Device.Message"] = "idle"

    with (
        mock.patch.object(function.signals, "message") as mock_message,
        mock.patch.object(function.signals, "exposed") as mock_exposed,
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        function.runExpose()
    mock_exposed.emit.assert_called_once_with(function.parent.imagePath)
    assert mock_message.emit.call_count == 1


def test_runDownload(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "downloading"
    callCount = 0

    def sleepSideEffect(*args, **kwargs):
        nonlocal callCount
        callCount += 1
        if callCount == 1:
            function.data["Device.Message"] = "ready"

    with (
        mock.patch.object(function.signals, "message") as mock_message,
        mock.patch.object(function.signals, "downloaded") as mock_downloaded,
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        function.runDownload()
    mock_downloaded.emit.assert_called_once_with(function.parent.imagePath)
    assert mock_message.emit.call_count == 1


def test_runSave_success(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "saving"
    callCount = 0

    def sleepSideEffect(*args, **kwargs):
        nonlocal callCount
        callCount += 1
        if callCount == 1:
            function.data["Device.Message"] = "idle"

    with (
        mock.patch.object(function, "getImagePath", return_value=(True, "/tmp/new.fits")),
        mock.patch.object(function.signals, "message") as mock_message,
        mock.patch("pathlib.Path.replace") as mock_replace,
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        suc = function.runSave(receipt="1234")
    assert suc is True
    mock_message.emit.assert_called_once_with("save")
    mock_replace.assert_called_once()


def test_runSave_fails(function) -> None:
    function.parent.imagePath = Path("/tmp/test.fits")
    function.parent.exposing = True
    function.data["Device.Message"] = "saving"
    callCount = 0

    def sleepSideEffect(*args, **kwargs):
        nonlocal callCount
        callCount += 1
        if callCount == 1:
            function.data["Device.Message"] = "idle"

    with (
        mock.patch.object(function, "waitForImagePath", return_value=(False, "")),
        mock.patch.object(function.signals, "message") as mock_message,
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        suc = function.runSave(receipt="1234")
    assert suc is False
    mock_message.emit.assert_called_once_with("save")


def test_runnerExpose_captureImage_fails(function) -> None:
    function.parent.exposing = True
    with mock.patch.object(function, "captureImage", return_value=(False, {})):
        function.runnerExpose()
    assert function.parent.exposing is False


def test_runnerExpose_no_receipt(function) -> None:
    function.parent.exposing = True
    with mock.patch.object(function, "captureImage", return_value=(True, {})):
        function.runnerExpose()
    assert function.parent.exposing is False


def test_runnerExpose_aborted_before_integrating(function) -> None:
    function.parent.exposing = False
    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1234"})),
        mock.patch.object(function, "getImagePath", return_value=(True, "/tmp/new.fits")),
        mock.patch.object(function.parent, "writeImageFitsHeader") as mock_write,
        mock.patch("pathlib.Path.replace") as mock_replace,
        mock.patch.object(function.stopEvent, "wait", return_value=False),
    ):
        function.runnerExpose()
    mock_write.assert_called_once()
    mock_replace.assert_called_once()


def _cycleMessage(function) -> None:
    """Helper to advance Device.Message through the SGPro exposure states."""
    callCount = 0

    def sleepSideEffect(*args, **kwargs):
        nonlocal callCount
        callCount += 1
        if callCount == 1:
            function.data["Device.Message"] = "integrating"
        elif callCount == 2:
            function.data["Device.Message"] = "downloading"
        elif callCount == 3:
            function.data["Device.Message"] = "ready"
        elif callCount == 4:
            function.data["Device.Message"] = "saving"
        elif callCount == 5:
            function.data["Device.Message"] = "idle"

    return sleepSideEffect


def test_runnerExpose_success(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "waiting"
    sleepSideEffect = _cycleMessage(function)
    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1234"})),
        mock.patch.object(function, "getImagePath", return_value=(True, "/tmp/new.fits")),
        mock.patch.object(function.signals, "exposed") as mock_exposed,
        mock.patch.object(function.signals, "downloaded") as mock_downloaded,
        mock.patch.object(function.parent, "writeImageFitsHeader") as mock_write,
        mock.patch("pathlib.Path.replace") as mock_replace,
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        function.runnerExpose()
    mock_exposed.emit.assert_called_once_with(function.parent.imagePath)
    mock_downloaded.emit.assert_called_once_with(function.parent.imagePath)
    mock_write.assert_called_once()
    mock_replace.assert_called_once()


def test_runnerExpose_runSave_fails(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "waiting"
    sleepSideEffect = _cycleMessage(function)
    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1234"})),
        mock.patch.object(function, "waitForImagePath", return_value=(False, "")),
        mock.patch.object(function.parent, "writeImageFitsHeader") as mock_write,
        mock.patch("pathlib.Path.replace") as mock_replace,
        mock.patch.object(function.stopEvent, "wait", side_effect=sleepSideEffect),
    ):
        function.runnerExpose()
    mock_write.assert_not_called()
    mock_replace.assert_not_called()


def test_runnerExpose_aborted_during_integration(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "integrating"

    def abortOnFirstSleep(*args, **kwargs):
        function.parent.exposing = False

    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1234"})),
        mock.patch.object(function, "getImagePath", return_value=(True, "/tmp/new.fits")),
        mock.patch.object(function.parent, "writeImageFitsHeader") as mock_write,
        mock.patch("pathlib.Path.replace"),
        mock.patch.object(function.stopEvent, "wait", side_effect=abortOnFirstSleep),
    ):
        function.runnerExpose()
    mock_write.assert_called_once()


def test_waitForMessage_found(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "integrating"
    assert function.waitForMessage("integrating", True, 10)


def test_waitForMessage_aborted(function) -> None:
    function.parent.exposing = False
    function.data["Device.Message"] = "waiting"
    assert function.waitForMessage("integrating", True, 10)


def test_waitForMessage_timeout(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "waiting"
    function.msg = mock.MagicMock()
    with mock.patch(
        "mw4.logic.drivers.camera.cameraSGPro.time.monotonic", side_effect=[0.0, 0.0, 11.0]
    ):
        suc = function.waitForMessage("integrating", True, 10)
    assert not suc
    function.msg.emit.assert_called_once_with(2, "SGPro", "Timeout", "Waiting for integrating")


def test_waitForMessage_stopped(function) -> None:
    function.parent.exposing = True
    function.data["Device.Message"] = "waiting"
    tick = mock.MagicMock()
    with mock.patch.object(function.stopEvent, "wait", return_value=True):
        suc = function.waitForMessage("integrating", True, 10, tick)
    assert not suc
    tick.assert_called_once_with()


def test_startExpose_timeout(function) -> None:
    function.parent.exposing = True
    with (
        mock.patch.object(function, "captureImage", return_value=(True, {"Receipt": "1"})),
        mock.patch.object(function, "waitForMessage", return_value=False),
    ):
        assert function.startExpose() == ""


def test_runExpose_timeout(function) -> None:
    with (
        mock.patch.object(function, "waitForMessage", return_value=False),
        mock.patch.object(function.signals, "exposed") as mock_exposed,
    ):
        assert not function.runExpose()
    mock_exposed.emit.assert_not_called()


def test_runDownload_timeout(function) -> None:
    with (
        mock.patch.object(function, "waitForMessage", return_value=False),
        mock.patch.object(function.signals, "downloaded") as mock_downloaded,
    ):
        assert not function.runDownload()
    mock_downloaded.emit.assert_not_called()


def test_runSave_timeout(function) -> None:
    with (
        mock.patch.object(function, "waitForMessage", return_value=False),
        mock.patch.object(function, "getImagePath") as mock_path,
    ):
        assert not function.runSave("1234")
    mock_path.assert_not_called()


def test_runnerExpose_timeoutStopsChain(function) -> None:
    function.parent.exposing = True
    with (
        mock.patch.object(function, "startExpose", return_value="1234"),
        mock.patch.object(function, "runExpose", return_value=False),
        mock.patch.object(function, "runDownload") as mock_download,
        mock.patch.object(function.parent, "exposeFinished") as mock_finished,
    ):
        function.runnerExpose()
    mock_download.assert_not_called()
    mock_finished.assert_called_once_with()


def test_waitForImagePath_retriesUntilImageIsSaved(function) -> None:
    function.parent.exposing = True
    answers = [(False, "not saved"), (True, "/tmp/new.fits")]
    with (
        mock.patch.object(function, "getImagePath", side_effect=answers) as mock_path,
        mock.patch.object(function.stopEvent, "wait", return_value=False),
    ):
        assert function.waitForImagePath("1234") == (True, "/tmp/new.fits")
    assert mock_path.call_count == 2


@pytest.mark.parametrize(
    "exposing, timeout, stopped",
    [(False, 60, False), (True, -1, False), (True, 60, True)],
    ids=["aborted", "timeout", "communicationStopped"],
)
def test_waitForImagePath_givesUp(function, exposing, timeout, stopped) -> None:
    function.parent.exposing = exposing
    with (
        mock.patch.object(function, "SAVE_TIMEOUT", timeout),
        mock.patch.object(function, "getImagePath", return_value=(False, "no")) as mock_path,
        mock.patch.object(function.stopEvent, "wait", return_value=stopped),
    ):
        assert function.waitForImagePath("1234") == (False, "no")
    mock_path.assert_called_once_with("1234")


def test_waitForImagePath_rejectsEmptyPath(function) -> None:
    with mock.patch.object(function, "getImagePath", return_value=(True, "")):
        assert function.waitForImagePath("1234") == (False, "")


@pytest.mark.parametrize("binning, expected", [(2, 3.76), (None, 7.52)])
def test_readPixelSize_storesUnbinnedSize(function, tmp_path, binning, expected) -> None:
    hdu = fits.PrimaryHDU(np.zeros((4, 4), dtype=np.uint16))
    hdu.header["XPIXSZ"] = 7.52
    hdu.header["YPIXSZ"] = 7.52
    if binning:
        hdu.header["XBINNING"] = binning
        hdu.header["YBINNING"] = binning
    function.parent.imagePath = tmp_path / "test.fits"
    hdu.writeto(function.parent.imagePath)
    function.readPixelSize()
    assert function.data[CCD_INFO_CCD_PIXEL_SIZE_X] == pytest.approx(expected)
    assert function.data[CCD_INFO_CCD_PIXEL_SIZE_Y] == pytest.approx(expected)


def test_readPixelSize_withoutKeywordsStoresNothing(function, tmp_path) -> None:
    function.data.clear()
    function.parent.imagePath = tmp_path / "test.fits"
    fits.PrimaryHDU(np.zeros((4, 4), dtype=np.uint16)).writeto(function.parent.imagePath)
    function.readPixelSize()
    assert CCD_INFO_CCD_PIXEL_SIZE_X not in function.data


def test_readPixelSize_withUnreadableFileStoresNothing(function, tmp_path) -> None:
    function.data.clear()
    function.parent.imagePath = tmp_path / "test.fits"
    function.parent.imagePath.write_bytes(b"no fits file")
    function.readPixelSize()
    assert CCD_INFO_CCD_PIXEL_SIZE_X not in function.data


@pytest.mark.parametrize("sameFile", [True, False])
def test_runSave_movesImageOnlyIfNeeded(function, tmp_path, sameFile) -> None:
    function.parent.imagePath = tmp_path / "target.fits"
    saved = function.parent.imagePath if sameFile else tmp_path / "saved.fits"
    saved.write_bytes(b"image")
    with (
        mock.patch.object(function, "waitForMessage", return_value=True),
        mock.patch.object(function, "getImagePath", return_value=(True, str(saved))),
        mock.patch.object(function, "readPixelSize") as mock_size,
    ):
        assert function.runSave("1234")
    assert function.parent.imagePath.read_bytes() == b"image"
    assert saved.exists() is sameFile
    mock_size.assert_called_once_with()
