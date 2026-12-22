# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import mw4.gui.extWindows.image.imageW
import numpy as np
import pytest
import warnings
from contextlib import suppress
from mw4.base.operationStatus import OperationStatus
from mw4.base.transform import J2000ToJNow
from mw4.gui.extWindows.image.imageTabs import ImageTabs
from mw4.gui.extWindows.image.imageW import ImageWindow
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.nativeQt.qtMessageDialog import MWMessageDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.logic.fits.fitsFunction import getImageHeader
from pathlib import Path
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from skyfield.api import Angle
from unittest import mock

IMAGE_FILE = Path("tests/testData/m51.fit")
INDEX_KEYS = ["color", "snTarget", "tabImage"]
CHECK_KEYS = [
    "showCrosshair",
    "aspectLocked",
    "continous",
    "autoSolve",
    "embedData",
    "photometryGroup",
    "isoLayer",
    "flipH",
    "flipV",
    "showValues",
    "timeTagImage",
]
DEFAULT_CONFIG = {
    **dict.fromkeys(INDEX_KEYS, 0),
    **dict.fromkeys(CHECK_KEYS, False),
    "timeTagImage": True,
    "offsetTiltAngle": 0,
    "imageFileName": str(Path("")),
}
CHANGED_CONFIG = {
    "color": 1,
    "snTarget": 2,
    "tabImage": 3,
    **dict.fromkeys(CHECK_KEYS, True),
    "timeTagImage": False,
    "offsetTiltAngle": 40,
    "imageFileName": str(IMAGE_FILE),
}
SLOTS = [
    "selectImage",
    "showCurrent",
    "setAspectLocked",
    "processPhotometry",
    "solveCurrent",
    "exposeImage",
    "abortExpose",
    "abortSolve",
    "slewCenter",
    "syncModelToImage",
    "copyLevels",
    "updateWindowsStats",
    "colorChange",
    "showImage",
    "operationMode",
    "resultPhotometry",
    "solveImage",
    "clearGui",
    "setupIcons",
    "show",
]


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    with (
        mock.patch.object(ImageTabs, "setCrosshair"),
        mock.patch.object(ImageTabs, "colorChange"),
        mock.patch.object(ImageTabs, "showTiltTriangle"),
    ):
        func = ImageWindow(makeApp(), title="Image")
        yield func
        QApplication.processEvents()


@pytest.fixture(scope="module")
def wiredWindow(qapp, makeApp):
    """Separate window, whose slots are mocks when showWindow connects them."""
    window = ImageWindow(makeApp(), title="Image")
    window.fileHandler.image = None
    slots = {name: mock.MagicMock() for name in SLOTS}
    with mock.patch.multiple(window, **slots):
        window.app.statusOperationRunning = OperationStatus.MODEL_BATCH
        window.showWindow()
        startCalls = {name: list(slot.call_args_list) for name, slot in slots.items()}
        yield window, slots, startCalls
        QApplication.processEvents()


def disconnectSignal(signal):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with suppress(RuntimeError, TypeError):
            signal.disconnect()


@pytest.fixture(autouse=True)
def prepareFunctionState(function):
    QApplication.processEvents()
    disconnectSignal(function.app.dReg.camera.signals.saved)
    disconnectSignal(function.app.dReg.plateSolve.signals.result)
    function.app.dReg.camera.stat = True
    function.app.dReg.mount.stat = True
    function.app.dReg.plateSolve.stat = True
    function.isExposing = False
    function.isSolving = False
    function.fileHandler.image = None
    function.fileHandler.header = {}
    function.imageFileName = Path("")
    function.imageFileNameOld = Path("")
    function.folder = Path("")
    function.ui.groupImageActions.setEnabled(True)
    writeWidgets(function, DEFAULT_CONFIG)


@pytest.fixture
def msg(function):
    with mock.patch.object(function, "msg") as msgMock:
        yield msgMock.emit


@pytest.fixture
def operations(function):
    yield from recordSignal(function.app.signals.ui.operationRunning)


@pytest.fixture
def shownImages(function):
    yield from recordSignal(function.app.signals.ui.showImage)


@pytest.fixture
def solveRequests(function):
    yield from recordSignal(function.signals.solveImage)


def recordSignal(signal):
    received = []

    def record(value):
        received.append(value)

    signal.connect(record)
    yield received
    signal.disconnect(record)


def writeWidgets(function, config):
    for index in range(function.ui.tabImage.count()):
        function.ui.tabImage.setTabEnabled(index, True)
    for key in INDEX_KEYS:
        getattr(function.ui, key).setCurrentIndex(config[key])
    for key in CHECK_KEYS:
        getattr(function.ui, key).setChecked(config[key])
    function.ui.offsetTiltAngle.setValue(config["offsetTiltAngle"])


def readWidgets(function):
    config = {key: getattr(function.ui, key).currentIndex() for key in INDEX_KEYS}
    config |= {key: getattr(function.ui, key).isChecked() for key in CHECK_KEYS}
    config["offsetTiltAngle"] = function.ui.offsetTiltAngle.value()
    return config


def solveResult(**overrides):
    result = {
        "success": True,
        "raJ2000S": Angle(hours=10.5),
        "decJ2000S": Angle(degrees=-20.25),
        "angleS": Angle(degrees=30),
        "scaleS": 1.5,
        "errorRMS_S": 3,
        "flippedS": False,
        "imagePath": "test",
        "message": "test",
    }
    return result | overrides


@pytest.mark.parametrize(
    "stored, start, expected",
    [
        ({}, CHANGED_CONFIG, DEFAULT_CONFIG),
        ({"WindowImage": CHANGED_CONFIG}, DEFAULT_CONFIG, CHANGED_CONFIG),
    ],
    ids=["defaults", "stored"],
)
def test_initConfig_setsWidgetsFromConfig(function, stored, start, expected):
    writeWidgets(function, start)
    function.imageFileName = Path("other.fits")
    with (
        mock.patch.dict(function.app.config, stored, clear=True),
        mock.patch.object(function, "setPositionWindow") as setPosition,
        mock.patch.object(function.tabs, "setCrosshair") as setCrosshair,
    ):
        function.initConfig()
    assert readWidgets(function) | {"imageFileName": str(function.imageFileName)} == expected
    assert function.folder == Path("tests/work/image")
    setPosition.assert_called_once_with(stored.get("WindowImage", {}))
    setCrosshair.assert_called_once_with()


@pytest.mark.parametrize("stored", [{}, {"WindowImage": {"outdated": 1}}], ids=["new", "replace"])
def test_storeConfig_writesWidgetsToConfig(function, stored):
    writeWidgets(function, CHANGED_CONFIG)
    function.imageFileName = IMAGE_FILE
    with (
        mock.patch.dict(function.app.config, stored, clear=True),
        mock.patch.object(function, "getPositionWindow") as getPosition,
    ):
        function.storeConfig()
        config = function.app.config["WindowImage"]
    assert config == CHANGED_CONFIG
    getPosition.assert_called_once_with(config)


def test_showWindow_preparesAndShowsWindow(wiredWindow):
    _, _, startCalls = wiredWindow
    assert startCalls["operationMode"] == [mock.call(OperationStatus.MODEL_BATCH)]
    for name in ["setAspectLocked", "clearGui", "setupIcons", "colorChange", "show"]:
        assert startCalls[name] == [mock.call()], name


@pytest.mark.parametrize(
    "signalPath, args, slotName",
    [
        ("ui.load.clicked", (), "selectImage"),
        ("ui.flipH.clicked", (), "showCurrent"),
        ("ui.flipV.clicked", (), "showCurrent"),
        ("ui.aspectLocked.clicked", (), "setAspectLocked"),
        ("ui.photometryGroup.clicked", (), "processPhotometry"),
        ("ui.snTarget.currentIndexChanged", (1,), "processPhotometry"),
        ("ui.solve.clicked", (), "solveCurrent"),
        ("ui.expose.clicked", (), "exposeImage"),
        ("ui.abortExpose.clicked", (), "abortExpose"),
        ("ui.abortSolve.clicked", (), "abortSolve"),
        ("ui.slewCenter.clicked", (), "slewCenter"),
        ("ui.syncModelToImage.clicked", (), "syncModelToImage"),
        ("ui.image.barItem.sigLevelsChangeFinished", (None,), "copyLevels"),
        ("app.timeMgr.update1s", (), "updateWindowsStats"),
        ("app.signals.ui.colorChange", (), "colorChange"),
        ("app.signals.ui.showImage", (IMAGE_FILE,), "showImage"),
        ("app.signals.ui.operationRunning", (0,), "operationMode"),
        ("fileHandler.signals.imageLoaded", (), "processPhotometry"),
        ("photometry.signals.photometryFinished", (None,), "resultPhotometry"),
        ("signals.solveImage", (IMAGE_FILE,), "solveImage"),
    ],
)
def test_showWindow_connectsSignalToSlot(wiredWindow, signalPath, args, slotName):
    window, slots, _ = wiredWindow
    signal = window
    for name in signalPath.split("."):
        signal = getattr(signal, name)
    for slot in slots.values():
        slot.reset_mock()
    signal.emit(*args)
    called = {name: slot.call_count for name, slot in slots.items() if slot.called}
    assert called == {slotName: 1}


def test_closeEvent_storesConfigAndClosesWindow(function):
    event = QCloseEvent()
    with (
        mock.patch.object(MWidget, "closeEvent") as closeEvent,
        mock.patch.object(function, "storeConfig") as storeConfig,
    ):
        function.closeEvent(event)
    storeConfig.assert_called_once_with()
    closeEvent.assert_called_once_with(event)


def test_setupIcons_setsLoadIcon(function):
    with mock.patch.object(function, "wIcon") as wIcon:
        function.setupIcons()
    wIcon.assert_called_once_with(function.ui.load, "load")


def test_colorChange_updatesStyleAndRedraws(function):
    function.setStyleSheet("")
    with (
        mock.patch.object(function, "showCurrent") as showCurrent,
        mock.patch.object(function.tabs, "colorChange") as tabsColorChange,
        mock.patch.object(function, "setupIcons") as setupIcons,
    ):
        function.colorChange()
    assert function.styleSheet() == function.mw4Style
    showCurrent.assert_called_once_with()
    tabsColorChange.assert_called_once_with()
    setupIcons.assert_called_once_with()


def test_clearGui_clearsResultsAndDisablesAnalysisTabs(function):
    ui = function.ui
    labels = [ui.medianHFR, ui.hfrPercentile, ui.numberStars, ui.aspectRatioPercentile]
    for label in labels:
        label.setText("12")
    function.clearGui()
    assert [label.text() for label in labels] == [""] * 4
    tab = ui.tabImage
    enabled = [tab.widget(i).objectName() for i in range(tab.count()) if tab.isTabEnabled(i)]
    assert enabled == ["Image"]


@pytest.mark.parametrize(
    "status, start, expected",
    [
        (OperationStatus.MODEL_BATCH, True, False),
        (OperationStatus.IDLE, False, True),
        (OperationStatus.EXPOSE_1, True, True),
        (OperationStatus.EXPOSE_1, False, False),
    ],
)
def test_operationMode_setsImageActionsEnabled(function, status, start, expected):
    function.ui.groupImageActions.setEnabled(start)
    function.operationMode(status)
    assert function.ui.groupImageActions.isEnabled() is expected


def test_setButtonExposingStatusEnabled_disablesExposeWithoutCamera(function):
    function.ui.expose.setEnabled(True)
    function.ui.abortExpose.setEnabled(True)
    function.app.dReg.camera.stat = False
    function.setButtonExposingStatusEnabled()
    assert not function.ui.expose.isEnabled()
    assert not function.ui.abortExpose.isEnabled()


def test_setButtonExposingStatusEnabled_allowsOnlyAbortWhileExposing(function):
    function.ui.load.setEnabled(True)
    function.ui.abortExpose.setEnabled(False)
    function.isExposing = True
    function.setButtonExposingStatusEnabled()
    assert not function.ui.load.isEnabled()
    assert function.ui.abortExpose.isEnabled()


def test_setButtonExposingStatusEnabled_allowsExposeAndLoadWhenIdle(function):
    function.ui.expose.setEnabled(False)
    function.ui.load.setEnabled(False)
    function.ui.abortExpose.setEnabled(True)
    function.setButtonExposingStatusEnabled()
    assert function.ui.expose.isEnabled()
    assert function.ui.load.isEnabled()
    assert not function.ui.abortExpose.isEnabled()


@pytest.mark.parametrize(
    "stat, imageFile, isSolving, solve, abort",
    [
        (True, IMAGE_FILE, True, True, True),
        (True, IMAGE_FILE, False, True, False),
        (False, IMAGE_FILE, True, False, False),
        (None, IMAGE_FILE, True, False, False),
        (True, Path("missing.fits"), True, False, False),
    ],
)
def test_setButtonSolvingStatusEnabled_needsSolverAndImage(
    function, stat, imageFile, isSolving, solve, abort
):
    function.ui.solve.setEnabled(not solve)
    function.ui.abortSolve.setEnabled(not abort)
    function.app.dReg.plateSolve.stat = stat
    function.imageFileName = imageFile
    function.isSolving = isSolving
    function.setButtonSolvingStatusEnabled()
    assert function.ui.solve.isEnabled() is solve
    assert function.ui.abortSolve.isEnabled() is abort


@pytest.mark.parametrize(
    "isExposing, isSolving, cameraStat, expose, solve",
    [
        (True, False, True, "true", "false"),
        (False, True, True, "false", "true"),
        (False, False, True, "false", "false"),
        (False, False, False, "false", "false"),
    ],
)
def test_updateWindowsStats_marksRunningActions(
    function, isExposing, isSolving, cameraStat, expose, solve
):
    function.ui.expose.setProperty("run", None)
    function.ui.solve.setProperty("run", None)
    function.isExposing = isExposing
    function.isSolving = isSolving
    function.app.dReg.camera.stat = cameraStat
    with (
        mock.patch.object(function, "setButtonExposingStatusEnabled") as setExposing,
        mock.patch.object(function, "setButtonSolvingStatusEnabled") as setSolving,
    ):
        function.updateWindowsStats()
    assert function.ui.expose.property("run") == expose
    assert function.ui.solve.property("run") == solve
    setExposing.assert_called_once_with()
    setSolving.assert_called_once_with()


def test_selectImage_reportsMissingSelection(function, msg, shownImages, solveRequests):
    function.ui.autoSolve.setChecked(True)
    function.folder = Path("tests/work")
    with mock.patch.object(MWFileDialog, "getOpenFileName", return_value=Path("xyz.fits")):
        function.selectImage()
    msg.assert_called_once_with(0, "Image", "Loading", "No image selected")
    assert function.folder == Path("tests/work")
    assert shownImages == []
    assert solveRequests == []


@pytest.mark.parametrize("autoSolve, solved", [(False, []), (True, [IMAGE_FILE])])
def test_selectImage_showsImageAndSolvesOnDemand(
    function, msg, shownImages, solveRequests, autoSolve, solved
):
    function.ui.autoSolve.setChecked(autoSolve)
    function.folder = Path("tests/work")
    with mock.patch.object(MWFileDialog, "getOpenFileName", return_value=IMAGE_FILE) as dialog:
        function.selectImage()
    dialog.assert_called_once_with(
        function,
        "Select image file",
        Path("tests/work"),
        "All (*.fit* *.xisf);; FITS files (*.fit*);;XISF files (*.xisf)",
    )
    msg.assert_called_once_with(0, "Image", "Image selected", "m51")
    assert function.imageFileName == IMAGE_FILE
    assert function.folder == Path("tests/testData")
    assert shownImages == [IMAGE_FILE]
    assert solveRequests == solved


def test_copyLevels_transfersLevelsToRelatedTabs(function):
    ui = function.ui
    targets = [ui.imageSource, ui.tiltSquare, ui.tiltTriangle, ui.aberration]
    for target in targets:
        target.barItem.setLevels((0, 1))
    ui.image.barItem.setLevels((3, 7))
    function.copyLevels()
    assert [target.barItem.levels() for target in targets] == [(3, 7)] * 4


@pytest.mark.parametrize("isLocked", [True, False])
def test_setAspectLocked_followsCheckbox(function, isLocked):
    ui = function.ui
    plots = [
        ui.image,
        ui.imageSource,
        ui.tiltSquare,
        ui.tiltTriangle,
        ui.background,
        ui.backgroundRMS,
        ui.hfr,
        ui.roundness,
    ]
    for plot in plots:
        plot.p[0].setAspectLocked(not isLocked)
    ui.aspectLocked.setChecked(isLocked)
    function.setAspectLocked()
    locked = [bool(plot.p[0].getViewBox().state["aspectLocked"]) for plot in plots]
    assert locked == [isLocked] * 8


@pytest.mark.parametrize(
    "hfr, message",
    [
        (np.zeros(0), (2, "Image", "Photometry error", "Too low pixel stack")),
        (np.ones(20), (0, "Image", "Photometry", "Calculation done")),
    ],
    ids=["noStars", "stars"],
)
def test_resultPhotometry_reportsResult(function, msg, hfr, message):
    function.ui.photometryGroup.setProperty("run", "true")
    with mock.patch.object(function.photometry, "hfr", hfr):
        function.resultPhotometry()
    assert function.ui.photometryGroup.property("run") == "false"
    msg.assert_called_once_with(*message)


def test_processPhotometry_startsCalculation(function):
    ui = function.ui
    image = np.ones((2, 2))
    function.fileHandler.image = image
    ui.photometryGroup.setChecked(True)
    ui.photometryGroup.setProperty("run", "false")
    ui.snTarget.setCurrentIndex(2)
    ui.showValues.setEnabled(False)
    ui.isoLayer.setEnabled(False)
    with (
        mock.patch.object(function.photometry, "processPhotometry") as process,
        mock.patch.object(function, "clearGui") as clearGui,
    ):
        function.processPhotometry()
    clearGui.assert_called_once_with()
    process.assert_called_once_with(image, 2)
    assert ui.photometryGroup.property("run") == "true"
    assert ui.showValues.isEnabled()
    assert ui.isoLayer.isEnabled()


@pytest.mark.parametrize(
    "image, isPhotometry",
    [(None, True), (None, False), (np.ones((2, 2)), False)],
    ids=["noImage", "noImageNotSelected", "notSelected"],
)
def test_processPhotometry_onlyClearsGuiIfNotPossible(function, image, isPhotometry):
    function.fileHandler.image = image
    function.ui.photometryGroup.setChecked(isPhotometry)
    function.ui.photometryGroup.setProperty("run", "false")
    with (
        mock.patch.object(function.photometry, "processPhotometry") as process,
        mock.patch.object(function, "clearGui") as clearGui,
    ):
        function.processPhotometry()
    clearGui.assert_called_once_with()
    process.assert_not_called()
    assert function.ui.photometryGroup.property("run") == "false"


@pytest.mark.parametrize("imagePath", [Path(""), Path("c:/test/test.fits")])
def test_showImage_ignoresMissingFile(function, imagePath):
    function.setWindowTitle("Image")
    function.ui.headerGroup.setProperty("run", "false")
    with mock.patch.object(function.fileHandler, "loadImage") as loadImage:
        function.showImage(imagePath)
    loadImage.assert_not_called()
    assert function.titleBar.title.text() == "Image"
    assert function.ui.headerGroup.property("run") == "false"


@pytest.mark.parametrize("image", [None, np.zeros((0, 0))])
def test_showImage_rejectsEmptyPixelData(function, msg, image):
    function.fileHandler.image = image
    with (
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(function.fileHandler, "loadImage"),
    ):
        function.showImage(IMAGE_FILE)
    assert not function.ui.showValues.isEnabled()
    assert not function.ui.isoLayer.isEnabled()
    msg.assert_called_once_with(2, "Image", "Loading", "Image contains no usable pixels")


def test_showImage_acceptsUsablePixelData(function):
    function.fileHandler.image = np.ones((2, 2))
    with (
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(function.fileHandler, "loadImage"),
    ):
        function.showImage(IMAGE_FILE)
    assert function.titleBar.title.text() == "Imaging:   m51.fit"


@pytest.mark.parametrize("flipH, flipV", [(True, False), (False, True)])
def test_showImage_loadsImageWithFlips(function, flipH, flipV):
    function.setWindowTitle("Image")
    function.ui.headerGroup.setProperty("run", "false")
    function.ui.flipH.setChecked(flipH)
    function.ui.flipV.setChecked(flipV)
    with mock.patch.object(function.fileHandler, "loadImage") as loadImage:
        function.showImage(IMAGE_FILE)
    loadImage.assert_called_once_with(IMAGE_FILE, flipH, flipV)
    assert function.titleBar.title.text() == "Imaging:   m51.fit"
    assert function.ui.headerGroup.property("run") == "true"


def test_showCurrent_showsActualImageFile(function):
    function.imageFileName = Path("actual.fits")
    with mock.patch.object(function, "showImage") as showImage:
        function.showCurrent()
    showImage.assert_called_once_with(Path("actual.fits"))


def test_exposeRaw_reportsMissingCamera(function, msg):
    function.app.dReg.camera.stat = False
    with mock.patch.object(function.app.dReg.camera.instance, "expose") as expose:
        assert function.exposeRaw(exposureTime=1, binning=1) is False
    expose.assert_not_called()
    msg.assert_called_once_with(2, "Image", "Error", "No camera connected")


@pytest.mark.parametrize(
    "timeTag, stem",
    [(True, "2021-12-31-23-58-51-exposure"), (False, "exposure")],
    ids=["timeTag", "noTimeTag"],
)
def test_exposeRaw_exposesToImageFile(function, msg, timeTag, stem):
    function.ui.timeTagImage.setChecked(timeTag)
    with mock.patch.object(
        function.app.dReg.camera.instance, "expose", return_value=True
    ) as expose:
        assert function.exposeRaw(exposureTime=3, binning=2) is True
    imageFile = Path(f"tests/work/image/{stem}.fits")
    expose.assert_called_once_with(imageFile, 3, 2)
    assert function.imageFileName == imageFile
    msg.assert_called_once_with(0, "Image", "Exposing", stem)


def test_exposeRaw_returnsFalseIfExposeFails(function, msg):
    with mock.patch.object(function.app.dReg.camera.instance, "expose", return_value=False):
        assert function.exposeRaw(exposureTime=1, binning=1) is False
    msg.assert_not_called()


def test_exposeRaw_remembersOldImageFile(function):
    function.imageFileName = Path("old.fits")
    with mock.patch.object(function.app.dReg.camera.instance, "expose", return_value=True):
        assert function.exposeRaw(exposureTime=1, binning=1)
    assert function.imageFileNameOld == Path("old.fits")


@pytest.mark.parametrize("continuous", [False, True])
@pytest.mark.parametrize("autoSolve", [False, True])
def test_exposeImageDone_finishesExposure(
    function, msg, operations, solveRequests, autoSolve, continuous
):
    function.ui.autoSolve.setChecked(autoSolve)
    function.ui.continous.setChecked(continuous)
    function.isExposing = True
    saved = function.app.dReg.camera.signals.saved
    saved.connect(function.exposeImageDone)
    recorder = recordSignal(function.ui.expose.clicked)
    clicks = next(recorder)

    saved.emit(Path("test.fits"))
    # the slot has to be disconnected, so a second image is not handled
    saved.emit(Path("other.fits"))
    next(recorder, None)

    msg.assert_called_once_with(0, "Image", "Downloaded", "test")
    assert function.imageFileName == Path("test.fits")
    assert not function.isExposing
    assert operations == ([OperationStatus.SOLVE] if autoSolve else [OperationStatus.IDLE])
    assert solveRequests == ([Path("test.fits")] if autoSolve else [])
    assert len(clicks) == int(continuous)


def test_exposeImage_startsExposure(function, operations):
    camera = function.app.dReg.camera.instance
    with (
        mock.patch.object(camera, "exposureTime1", 5),
        mock.patch.object(camera, "binning1", 3),
        mock.patch.object(function, "exposeRaw", return_value=True) as exposeRaw,
    ):
        function.exposeImage()
    exposeRaw.assert_called_once_with(5, 3)
    assert operations == [OperationStatus.EXPOSE_1]
    assert function.isExposing
    camera.signals.saved.emit(Path("test.fits"))
    assert function.imageFileName == Path("test.fits")


def test_exposeImage_staysIdleIfExposeFails(function, operations):
    with mock.patch.object(function, "exposeRaw", return_value=False):
        function.exposeImage()
    assert operations == []
    assert not function.isExposing
    function.app.dReg.camera.signals.saved.emit(Path("test.fits"))
    assert function.imageFileName == Path("")


@pytest.mark.parametrize(
    "isExposing, continuous, aborted",
    [(True, False, True), (False, False, True), (True, True, True), (True, False, False)],
)
def test_abortExpose_resetsExposure(function, msg, operations, isExposing, continuous, aborted):
    function.isExposing = isExposing
    function.ui.continous.setChecked(continuous)
    function.imageFileNameOld = Path("old.fits")
    function.imageFileName = Path("new.fits")
    camera = function.app.dReg.camera
    camera.signals.saved.connect(function.exposeImageDone)
    with mock.patch.object(camera.instance, "abort", return_value=aborted) as abort:
        function.abortExpose()
    camera.signals.saved.emit(Path("late.fits"))
    abort.assert_called_once_with()
    assert function.imageFileName == Path("old.fits")
    assert not function.isExposing
    assert not function.ui.continous.isChecked()
    assert operations == [OperationStatus.IDLE]
    msg.assert_called_once_with(2, "Image", "Expose", "Exposing aborted")


@pytest.mark.parametrize(
    "result, message",
    [({"success": False}, None), (solveResult(success=False), "test")],
    ids=["noMessage", "message"],
)
def test_solveDone_reportsError(function, msg, operations, result, message):
    function.isSolving = True
    function.ui.embedData.setChecked(True)
    signal = function.app.dReg.plateSolve.signals.result
    signal.connect(function.solveDone)
    with mock.patch.object(function, "showCurrent") as showCurrent:
        signal.emit(result)
        signal.emit(result)
    msg.assert_called_once_with(2, "Image", "Solving error", message)
    assert not function.isSolving
    assert operations == [OperationStatus.IDLE]
    showCurrent.assert_not_called()


@pytest.mark.parametrize("embedData", [True, False])
def test_solveDone_reportsSolution(function, msg, operations, embedData):
    function.isSolving = True
    function.ui.embedData.setChecked(embedData)
    signal = function.app.dReg.plateSolve.signals.result
    signal.connect(function.solveDone)
    with mock.patch.object(function, "showCurrent") as showCurrent:
        signal.emit(solveResult())
        signal.emit(solveResult())
    assert msg.call_args_list == [
        mock.call(0, "Image", "Solved", "RA: 10:30:00 (10.500), "),
        mock.call(0, "", "", "DEC: -20:15:00 (-20.250), "),
        mock.call(0, "", "", "Angle:  30, "),
        mock.call(0, "", "", "Scale: 1.500, "),
        mock.call(0, "", "", "Error:  3.0"),
    ]
    assert not function.isSolving
    assert operations == [OperationStatus.IDLE]
    assert showCurrent.call_count == int(embedData)


@pytest.mark.parametrize("imagePath", [Path(""), Path("testFile")])
def test_solveImage_ignoresMissingFile(function, msg, operations, imagePath):
    with mock.patch.object(function.app.dReg.plateSolve.instance, "solve") as solve:
        function.solveImage(imagePath)
    solve.assert_not_called()
    msg.assert_not_called()
    assert operations == []
    assert not function.isSolving


@pytest.mark.parametrize("embedData", [True, False])
def test_solveImage_startsSolving(function, msg, operations, embedData):
    function.ui.embedData.setChecked(embedData)
    plateSolve = function.app.dReg.plateSolve
    with mock.patch.object(plateSolve.instance, "solve") as solve:
        function.solveImage(IMAGE_FILE)
    solve.assert_called_once_with(IMAGE_FILE, embedData)
    msg.assert_called_once_with(0, "Image", "Solving", "m51")
    assert operations == [OperationStatus.SOLVE]
    assert function.isSolving
    plateSolve.signals.result.emit({"success": False})
    assert not function.isSolving


def test_solveCurrent_requestsSolvingOfActualImage(function, solveRequests):
    function.imageFileName = Path("actual.fits")
    function.solveCurrent()
    assert solveRequests == [Path("actual.fits")]


def test_abortSolve_abortsSolverAndSetsIdle(function, operations):
    with mock.patch.object(function.app.dReg.plateSolve.instance, "abort") as abort:
        function.abortSolve()
    abort.assert_called_once_with()
    assert operations == [OperationStatus.IDLE]


def test_slewDirect_reportsMissingMount(function, msg):
    function.app.dReg.mount.stat = False
    with (
        mock.patch.object(MWMessageDialog, "question") as question,
        mock.patch.object(function.slewInterface, "slewTargetRaDec") as slew,
    ):
        function.slewDirect(Angle(hours=0), Angle(degrees=0))
    msg.assert_called_once_with(2, "Image", "Mount", "Mount is not connected")
    question.assert_not_called()
    slew.assert_not_called()


@pytest.mark.parametrize("confirmed", [True, False])
def test_slewDirect_slewsOnlyIfConfirmed(function, confirmed):
    ra = Angle(hours=5.5)
    dec = Angle(degrees=20.25)
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=confirmed) as question,
        mock.patch.object(function.slewInterface, "slewTargetRaDec") as slew,
    ):
        function.slewDirect(ra, dec)
    question.assert_called_once_with(function, "Slewing mount", mock.ANY)
    text = question.call_args.args[2]
    assert "Selected coordinates are:" in text
    assert "Would you like to start slewing?" in text
    assert "RA: 5.50h" in text
    assert "DEC: 20.25°" in text
    assert slew.call_args_list == ([mock.call(ra, dec)] if confirmed else [])


def test_slewCenter_slewsToHeaderCoordinates(function):
    function.fileHandler.header = {"RA": 15, "DEC": 10}
    with mock.patch.object(function, "slewDirect") as slewDirect:
        function.slewCenter()
    slewDirect.assert_called_once()
    ra, dec = slewDirect.call_args.args
    assert ra.hours == pytest.approx(1)
    assert dec.degrees == pytest.approx(10)


@pytest.mark.parametrize(
    "stat, imageFile, text",
    [
        (False, IMAGE_FILE, "Mount is not connected"),
        (True, Path("tests"), "No image loaded"),
    ],
)
def test_syncModelToImage_reportsMissingMountOrImage(
    function, msg, operations, stat, imageFile, text
):
    function.app.dReg.mount.stat = stat
    function.imageFileName = imageFile
    with mock.patch.object(function.app.mount.obsSite, "syncPositionToTarget") as sync:
        function.syncModelToImage()
    msg.assert_called_once_with(2, "Image", "Mount", text)
    sync.assert_not_called()
    assert operations == []


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (1, "Model", "Run", "Successfully synced model in mount to coordinates")),
        (
            False,
            (
                2,
                "Model",
                "Run error",
                "No sync, match failed because coordinates to far off for model",
            ),
        ),
    ],
)
def test_syncModelToImage_syncsMountToImageCoordinates(function, msg, operations, success, message):
    mount = function.app.mount
    function.imageFileName = IMAGE_FILE
    ra, dec = Angle(hours=10), Angle(degrees=10)
    raJNow, decJNow = J2000ToJNow(ra, dec, mount.obsSite.timeJD)
    with (
        mock.patch.object(
            mw4.gui.extWindows.image.imageW, "getCoordinatesFromHeader", return_value=(ra, dec)
        ) as getCoordinates,
        mock.patch.object(mount, "targetLock", mock.MagicMock()) as targetLock,
        mock.patch.object(mount.obsSite, "setTargetRaDec") as setTarget,
        mock.patch.object(mount.obsSite, "syncPositionToTarget", return_value=success) as sync,
    ):
        function.syncModelToImage()
    getCoordinates.assert_called_once_with(getImageHeader(IMAGE_FILE))
    targetLock.__enter__.assert_called_once_with()
    setTarget.assert_called_once()
    raTarget, decTarget = setTarget.call_args.args
    assert raTarget.hours == pytest.approx(raJNow.hours)
    assert decTarget.degrees == pytest.approx(decJNow.degrees)
    sync.assert_called_once_with()
    msg.assert_called_once_with(*message)
    assert operations == [OperationStatus.MODEL_SYNC, OperationStatus.IDLE]
