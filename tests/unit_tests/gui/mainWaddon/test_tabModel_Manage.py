# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import glob
import mw4.gui.mainWaddon.tabModel_Manage
import os
import pyqtgraph as pg
import pytest
import shutil
import warnings
from contextlib import suppress
from mw4.gui.mainWaddon.tabModel_Manage import ModelManage
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.utilities.nativeQt.qtMessageDialog import MWMessageDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from mw4.mountcontrol.modelStar import ModelStar
from pathlib import Path
from PySide6.QtCore import QSignalBlocker, Qt
from skyfield.api import Angle
from unittest import mock

MODEL_FILE = Path("tests/work/model/test.model")
MODEL_FILE_OPT = Path("tests/work/model/test-opt.model")
LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    files = glob.glob("tests/work/model/*.model")
    for f in files:
        os.remove(f)
    shutil.copy("tests/testData/test.model", MODEL_FILE)
    shutil.copy("tests/testData/test-opt.model", MODEL_FILE_OPT)

    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = ModelManage(mainW)
    yield window
    mainW.app.threadPool.waitForDone(10000)


def disconnectSignal(signal):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with suppress(RuntimeError, TypeError):
            signal.disconnect()


@pytest.fixture(autouse=True)
def resetModelState(function):
    disconnectSignal(function.app.mount.signals.getModelDone)
    disconnectSignal(function.app.mount.signals.namesDone)
    function.app.mount.model.starList = []
    function.app.mount.model.nameList = []
    function.app.mount.model.numberStars = 0
    function.app.mount.model.errorRMS = 0
    function.runningOptimize = False
    function.fittedModelPath = Path()
    function.ui.nameList.clear()
    function.ui.originalModel.setText("")
    function.ui.targetRMS.setValue(10)


@pytest.fixture
def msg(function):
    with mock.patch.object(function, "msg") as msgMock:
        yield msgMock.emit


@pytest.fixture
def refreshName(function):
    with mock.patch.object(function, "refreshName") as refresh:
        yield refresh


@pytest.fixture
def refreshModel(function):
    with mock.patch.object(function, "refreshModel") as refresh:
        yield refresh


@pytest.fixture
def showPlots(function):
    names = ["showModelPosition", "showErrorAscending", "showErrorDistribution"]
    plots = {name: mock.MagicMock() for name in names}
    with mock.patch.multiple(function, **plots):
        yield list(plots.values())


def setStars(function, *errors):
    """Star n gets altitude 10 * n, azimuth 90 * n and error angle 90 * n."""
    model = function.app.mount.model
    model.starList = [
        ModelStar(
            errorRMS=error,
            errorAngle=Angle(degrees=90 * i),
            number=i,
            alt=Angle(degrees=10 * i),
            az=Angle(degrees=90 * i),
        )
        for i, error in enumerate(errors)
    ]
    model.numberStars = len(errors)


def setEnabled(widgets, isEnabled):
    for widget in widgets:
        widget.setEnabled(isEnabled)


def enabledStates(widgets):
    return [widget.isEnabled() for widget in widgets]


def setRun(widgets, value):
    for widget in widgets:
        widget.setProperty("run", value)


def runStates(widgets):
    return [widget.property("run") for widget in widgets]


def pointPositions(plot):
    points = plot.scatterItem.points()
    return [pytest.approx((point.pos().x(), point.pos().y()), abs=1e-6) for point in points]


def selectModelName(function, name):
    function.ui.nameList.addItem(name)
    function.ui.nameList.setCurrentRow(0)


@pytest.mark.parametrize(
    "config, start, expected",
    [
        # exclusive radio buttons: both default to True, the last one set wins
        ({}, (50, True, False), (10, False, True)),
        (
            {"targetRMS": 25, "optimizeOverall": False, "optimizeSingle": True},
            (50, True, False),
            (25, False, True),
        ),
        (
            {"targetRMS": 5, "optimizeOverall": True, "optimizeSingle": False},
            (50, False, True),
            (5, True, False),
        ),
    ],
)
def test_initConfig_setsWidgetsAndShowsPlots(function, showPlots, config, start, expected):
    ui = function.ui
    ui.targetRMS.setValue(start[0])
    ui.optimizeOverall.setChecked(start[1])
    ui.optimizeSingle.setChecked(start[2])
    # a changed targetRMS redraws the plots on its own
    with (
        mock.patch.dict(function.app.config, {"WindowMain": config}),
        QSignalBlocker(ui.targetRMS),
    ):
        for show in showPlots:
            show.reset_mock()
        function.initConfig()
    state = (
        ui.targetRMS.value(),
        ui.optimizeOverall.isChecked(),
        ui.optimizeSingle.isChecked(),
    )
    assert state == expected
    for show in showPlots:
        show.assert_called_once_with()


@pytest.mark.parametrize("overall", [True, False])
def test_storeConfig_writesWidgetsToConfig(function, overall):
    function.ui.targetRMS.setValue(25.5)
    function.ui.optimizeOverall.setChecked(overall)
    function.ui.optimizeSingle.setChecked(not overall)
    with mock.patch.dict(function.app.config, {"WindowMain": {}}):
        function.storeConfig()
        config = function.app.config["WindowMain"]
    assert config == {
        "targetRMS": 25.5,
        "optimizeOverall": overall,
        "optimizeSingle": not overall,
    }


def test_setupIcons_setsIconForEachButton(function):
    ui = function.ui
    with mock.patch.object(function.mainW, "wIcon") as wIcon:
        function.setupIcons()
    expected = [
        mock.call(ui.runOptimize, "start"),
        mock.call(ui.cancelOptimize, "cross-circle"),
        mock.call(ui.deleteWorstPoint, "circle-minus"),
        mock.call(ui.clearModel, "trash"),
        mock.call(ui.openAnalyseW, "bar-chart"),
        mock.call(ui.loadName, "load"),
        mock.call(ui.saveName, "save"),
        mock.call(ui.deleteName, "trash"),
        mock.call(ui.refreshName, "reload"),
        mock.call(ui.refreshModel, "reload"),
    ]
    wIcon.assert_has_calls(expected, any_order=True)
    assert wIcon.call_count == len(expected)


def test_updateColorSet_updatesColorsAndRedrawsPlots(function, showPlots):
    ui = function.ui
    with (
        mock.patch.object(ui.modelPositions, "colorChange") as positionsColor,
        mock.patch.object(ui.errorDistribution, "colorChange") as distributionColor,
        mock.patch.object(ui.errorAscending, "colorChange") as ascendingColor,
    ):
        function.updateColorSet()
    for called in [positionsColor, distributionColor, ascendingColor, *showPlots]:
        called.assert_called_once_with()


def test_setNameList_replacesEntriesSorted(function):
    function.ui.nameList.addItem("outdated")
    function.app.mount.model.nameList = ["test3", "test1", "test4", "test2"]
    function.setNameList(function.app.mount.model)
    names = [function.ui.nameList.item(i).text() for i in range(function.ui.nameList.count())]
    assert names == ["test1", "test2", "test3", "test4"]


@pytest.mark.parametrize("errors, numberStars", [((), 0), ((), 3), ((1, 2), 0)])
def test_showModelPosition_clearsPlotWithoutStars(function, errors, numberStars):
    setStars(function, *errors)
    function.app.mount.model.numberStars = numberStars
    plotItem = function.ui.modelPositions.p[0]
    plotItem.addItem(pg.ScatterPlotItem())
    function.showModelPosition()
    assert plotItem.items == []


def test_showModelPosition_plotsStarsAndLocation(function):
    setStars(function, 5, 3, 4)
    plot = function.ui.modelPositions
    with mock.patch.object(plot, "plotLoc") as plotLoc:
        function.showModelPosition()
    # polar plot with zenith in the center, north up and east right
    assert pointPositions(plot) == [(0, 90), (80, 0), (0, -70)]
    points = plot.scatterItem.points()
    assert [tuple(point.data()) for point in points] == [(0, 5), (1, 3), (2, 4)]
    assert plot.barItem.levels() == (3, 5)
    assert plot.barItem.getAxis("right").labelText == "Error [RMS]"
    plotLoc.assert_called_once_with(pytest.approx(20))


def test_showModelPosition_connectsPointClicked(function):
    setStars(function, 5, 3, 4)
    function.showModelPosition()
    event = mock.MagicMock()
    event.double.return_value = True
    scatterItem = function.ui.modelPositions.scatterItem
    scatterItem.sigClicked.emit(scatterItem, [], event)
    event.double.assert_called_once_with()


def test_showErrorAscending_plotsSortedErrors(function):
    setStars(function, 5, 3, 4)
    plot = function.ui.errorAscending
    function.showErrorAscending()
    assert pointPositions(plot) == [(0, 3), (1, 4), (2, 5)]
    assert plot.p[0].getAxis("bottom").labelText == "Starcount"
    assert plot.p[0].getAxis("left").labelText == "Error per Star [arcsec]"


def test_showErrorDistribution_plotsErrorOverAngle(function):
    setStars(function, 5, 3, 4)
    plot = function.ui.errorDistribution
    function.showErrorDistribution()
    assert pointPositions(plot) == [(0, 5), (3, 0), (0, -4)]


@pytest.mark.parametrize(
    "method, plotName",
    [
        ("showErrorAscending", "errorAscending"),
        ("showErrorDistribution", "errorDistribution"),
    ],
)
def test_showError_clearsPlotWithoutStars(function, method, plotName):
    plotItem = getattr(function.ui, plotName).p[0]
    plotItem.addItem(pg.ScatterPlotItem())
    # an empty model must not need a location
    with mock.patch.object(function.app.mount.obsSite, "location", None):
        getattr(function, method)()
    assert plotItem.items == []


def test_refreshName_locksGuiUntilNamesReceived(function, msg):
    ui = function.ui
    buttons = [ui.deleteName, ui.saveName, ui.loadName]
    groups = [ui.refreshName, ui.modelNameGroup]
    setEnabled(buttons, True)
    setRun(groups, "false")
    with mock.patch.object(function.app.mount, "getNames") as getNames:
        function.refreshName()
    getNames.assert_called_once_with()
    assert enabledStates(buttons) == [False] * 3
    assert runStates(groups) == ["true"] * 2
    msg.assert_not_called()

    function.app.mount.signals.namesDone.emit(function.app.mount.model)
    assert enabledStates(buttons) == [True] * 3
    msg.assert_called_once_with(0, "Model", "Manage", "Model names refreshed")


def test_clearRefreshName_unlocksGuiAndDisconnects(function, msg):
    ui = function.ui
    buttons = [ui.deleteName, ui.saveName, ui.loadName]
    groups = [ui.refreshName, ui.modelNameGroup]
    setEnabled(buttons, False)
    setRun(groups, "true")
    namesDone = function.app.mount.signals.namesDone
    namesDone.connect(function.clearRefreshName)
    function.clearRefreshName()
    namesDone.emit(function.app.mount.model)
    assert enabledStates(buttons) == [True] * 3
    assert runStates(groups) == ["false"] * 2
    msg.assert_called_once_with(0, "Model", "Manage", "Model names refreshed")


def test_loadName_reportsMissingSelection(function, msg, refreshModel):
    with mock.patch.object(function.app.mount.model, "loadName") as loadName:
        function.loadName()
    loadName.assert_not_called()
    refreshModel.assert_not_called()
    msg.assert_called_once_with(2, "Model", "Manage error", "No model name selected")


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Model loaded: test")),
        (False, (2, "Model", "Manage error", "Model load failed: test")),
    ],
)
def test_loadName_refreshesModelOnlyIfLoaded(function, msg, refreshModel, success, message):
    selectModelName(function, "test")
    with mock.patch.object(function.app.mount.model, "loadName", return_value=success) as loadName:
        function.loadName()
    loadName.assert_called_once_with("test")
    msg.assert_called_once_with(*message)
    assert refreshModel.call_count == int(success)


@pytest.mark.parametrize("answer", [("", True), (None, True), ("test", False)])
def test_saveName_reportsMissingName(function, msg, refreshName, answer):
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=answer),
        mock.patch.object(function.app.mount.model, "storeName") as storeName,
    ):
        function.saveName()
    storeName.assert_not_called()
    refreshName.assert_not_called()
    msg.assert_called_once_with(2, "Model", "Manage error", "No model name given")


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Model saved: test")),
        (False, (2, "Model", "Manage error", "Model cannot be saved test")),
    ],
)
def test_saveName_refreshesNamesOnlyIfStored(function, msg, refreshName, success, message):
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=("test", True)) as getText,
        mock.patch.object(function.app.mount.model, "storeName", return_value=success) as storeName,
    ):
        function.saveName()
    getText.assert_called_once_with(function.mainW, "Save model", "New model name", "")
    storeName.assert_called_once_with("test")
    msg.assert_called_once_with(*message)
    assert refreshName.call_count == int(success)


def test_deleteName_reportsMissingSelection(function, msg, refreshName):
    with (
        mock.patch.object(MWMessageDialog, "question") as question,
        mock.patch.object(function.app.mount.model, "deleteName") as deleteName,
    ):
        function.deleteName()
    question.assert_not_called()
    deleteName.assert_not_called()
    refreshName.assert_not_called()
    msg.assert_called_once_with(2, "Model", "Manage error", "No model name selected")


def test_deleteName_keepsModelIfNotConfirmed(function, msg, refreshName):
    selectModelName(function, "test")
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=False) as question,
        mock.patch.object(function.app.mount.model, "deleteName") as deleteName,
    ):
        function.deleteName()
    question.assert_called_once_with(
        function.mainW, "Delete model", "Delete model test from database?"
    )
    deleteName.assert_not_called()
    refreshName.assert_not_called()
    msg.assert_not_called()


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Model deleted: test")),
        (False, (2, "Model", "Manage error", "Model cannot be deleted test")),
    ],
)
def test_deleteName_refreshesNamesOnlyIfDeleted(function, msg, refreshName, success, message):
    selectModelName(function, "test")
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=True),
        mock.patch.object(
            function.app.mount.model, "deleteName", return_value=success
        ) as deleteName,
    ):
        function.deleteName()
    deleteName.assert_called_once_with("test")
    msg.assert_called_once_with(*message)
    assert refreshName.call_count == int(success)


def test_refreshModel_locksGuiUntilModelReceived(function):
    ui = function.ui
    buttons = [ui.deleteWorstPoint, ui.runOptimize, ui.clearModel]
    groups = [ui.refreshModel, ui.modelGroup]
    setEnabled(buttons, True)
    setRun(groups, "false")
    with mock.patch.object(function.app.mount, "getModel") as getModel:
        function.refreshModel()
    getModel.assert_called_once_with()
    assert enabledStates(buttons) == [False] * 3
    assert runStates(groups) == ["true"] * 2

    with mock.patch.object(
        mw4.gui.mainWaddon.tabModel_Manage, "findFittingModel", return_value=(Path(), [])
    ):
        function.app.mount.signals.getModelDone.emit(function.app.mount.model)
    assert enabledStates(buttons) == [True] * 3


def test_clearRefreshModel_unlocksGuiAndReportsNoFittingModel(function, msg):
    ui = function.ui
    buttons = [ui.deleteWorstPoint, ui.runOptimize, ui.clearModel]
    groups = [ui.refreshModel, ui.modelGroup]
    setEnabled(buttons, False)
    setRun(groups, "true")
    getModelDone = function.app.mount.signals.getModelDone
    getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage, "findFittingModel", return_value=(Path(), [1])
        ) as findFitting,
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage, "writeOptimizedModel"
        ) as writeOptimized,
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
        getModelDone.emit(function.app.mount.model)
    assert enabledStates(buttons) == [True] * 3
    assert runStates(groups) == ["false"] * 2
    findFitting.assert_called_once_with(function.app.mount.model, Path("tests/work/model"))
    msg.assert_called_once_with(0, "Model", "Manage", "Model data refreshed")
    assert ui.originalModel.text() == "No fitting model file found"
    writeOptimized.assert_not_called()
    sendAnalyse.assert_not_called()


@pytest.mark.parametrize(
    "pointsOut, expected",
    [([], MODEL_FILE), ([1, 2], MODEL_FILE_OPT)],
    ids=["allPoints", "removedPoints"],
)
def test_clearRefreshModel_showsFittingModel(function, msg, pointsOut, expected):
    function.app.mount.signals.getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "findFittingModel",
            return_value=(MODEL_FILE, pointsOut),
        ),
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage, "writeOptimizedModel", return_value=MODEL_FILE_OPT
        ) as writeOptimized,
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
    writeCall = mock.call(MODEL_FILE, Path("tests/work/model"), pointsOut, function.app.mount.model)
    assert writeOptimized.call_args_list == ([writeCall] if pointsOut else [])
    assert function.fittedModelPath == expected
    assert function.ui.originalModel.text() == expected.stem
    assert msg.call_args_list == [
        mock.call(0, "Model", "Manage", "Model data refreshed"),
        mock.call(0, "Model", "Manage", f"Found: {expected.stem}"),
    ]
    sendAnalyse.assert_called_once_with()


def test_clearRefreshModel_reportsMissingOptimizedFile(function, msg):
    function.app.mount.signals.getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage, "findFittingModel", return_value=(MODEL_FILE, [1])
        ),
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "writeOptimizedModel",
            return_value=Path("missing-opt.model"),
        ),
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
    assert function.ui.originalModel.text() == "No fitting model file found"
    msg.assert_called_once_with(0, "Model", "Manage", "Model data refreshed")
    sendAnalyse.assert_not_called()


def test_clearModel_keepsModelIfNotConfirmed(function, msg, refreshModel):
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=False) as question,
        mock.patch.object(function.app.mount.model, "clearModel") as clearModel,
    ):
        function.clearModel()
    question.assert_called_once_with(function.mainW, "Clear model", "Clear actual alignment model")
    clearModel.assert_not_called()
    refreshModel.assert_not_called()
    msg.assert_not_called()


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Actual model cleared")),
        (False, (2, "Model", "Manage error", "Actual model cannot be cleared")),
    ],
)
def test_clearModel_refreshesModelOnlyIfCleared(function, msg, refreshModel, success, message):
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=True),
        mock.patch.object(
            function.app.mount.model, "clearModel", return_value=success
        ) as clearModel,
    ):
        function.clearModel()
    clearModel.assert_called_once_with()
    msg.assert_called_once_with(*message)
    assert refreshModel.call_count == int(success)


def test_deleteWorstPoint_ignoresEmptyModel(function, msg, refreshModel):
    setStars(function, 3, 5, 4)
    function.app.mount.model.numberStars = 0
    with mock.patch.object(function.app.mount.model, "deletePoint") as deletePoint:
        function.deleteWorstPoint()
    deletePoint.assert_not_called()
    refreshModel.assert_not_called()
    msg.assert_not_called()


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Point:   2, RMS of   5.0 arcsec deleted.")),
        (False, (2, "Model", "Manage error", "Worst point cannot be deleted")),
    ],
)
def test_deleteWorstPoint_deletesStarWithHighestError(
    function, msg, refreshModel, success, message
):
    setStars(function, 3, 5, 4)
    with mock.patch.object(
        function.app.mount.model, "deletePoint", return_value=success
    ) as deletePoint:
        function.deleteWorstPoint()
    deletePoint.assert_called_once_with(1)
    msg.assert_called_once_with(*message)
    assert refreshModel.call_count == int(success)


@pytest.mark.parametrize("overall", [True, False])
def test_finishOptimize_unlocksGuiAndRefreshesModel(function, msg, refreshModel, overall):
    ui = function.ui
    ui.optimizeOverall.setChecked(overall)
    ui.optimizeSingle.setChecked(not overall)
    buttons = [ui.deleteWorstPoint, ui.clearModel, ui.refreshModel]
    setEnabled(buttons, False)
    ui.cancelOptimize.setEnabled(True)
    setRun([ui.runOptimize], "true")
    getModelDone = function.app.mount.signals.getModelDone
    getModelDone.connect(function.runTargetRMS if overall else function.runSingleRMS)
    with mock.patch.object(function, "runOptimizeStep") as runStep:
        function.finishOptimize()
        getModelDone.emit(function.app.mount.model)
    runStep.assert_not_called()
    assert enabledStates(buttons) == [True] * 3
    assert not ui.cancelOptimize.isEnabled()
    assert ui.runOptimize.property("run") == "false"
    msg.assert_called_once_with(0, "Model", "Manage", "Optimizing done")
    refreshModel.assert_called_once_with()


@pytest.mark.parametrize(
    "method, errorRMS, errors, isRunning",
    [
        ("runTargetRMS", 9, (11, 12), True),
        ("runSingleRMS", 100, (8, 9), True),
        ("runTargetRMS", 100, (11, 12), False),
        ("runSingleRMS", 100, (11, 12), False),
        ("runTargetRMS", 100, (11,), True),
        ("runSingleRMS", 100, (11,), True),
    ],
    ids=[
        "overallReached",
        "singleReached",
        "overallCancelled",
        "singleCancelled",
        "overallLastStar",
        "singleLastStar",
    ],
)
def test_runOptimizeStep_finishesWithoutDeleting(function, method, errorRMS, errors, isRunning):
    setStars(function, *errors)
    function.app.mount.model.errorRMS = errorRMS
    function.runningOptimize = isRunning
    with (
        mock.patch.object(function.app.mount.model, "deletePoint") as deletePoint,
        mock.patch.object(function.app.mount, "getModel") as getModel,
        mock.patch.object(function, "finishOptimize") as finishOptimize,
    ):
        getattr(function, method)()
    finishOptimize.assert_called_once_with()
    deletePoint.assert_not_called()
    getModel.assert_not_called()


@pytest.mark.parametrize("method", ["runTargetRMS", "runSingleRMS"])
def test_runOptimizeStep_finishesWithoutStarCount(function, method):
    setStars(function, 11, 12)
    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = None
    function.runningOptimize = True
    with (
        mock.patch.object(function.app.mount.model, "deletePoint") as deletePoint,
        mock.patch.object(function, "finishOptimize") as finishOptimize,
    ):
        getattr(function, method)()
    finishOptimize.assert_called_once_with()
    deletePoint.assert_not_called()


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Point:   2, RMS of  15.0 arcsec deleted.")),
        (False, (2, "Model", "Manage error", "Point [  2] cannot be deleted")),
    ],
)
@pytest.mark.parametrize(
    "method, errorRMS",
    [("runTargetRMS", 100), ("runSingleRMS", 5)],
)
def test_runOptimizeStep_deletesWorstStarAndReloadsModel(
    function, msg, method, errorRMS, success, message
):
    setStars(function, 3, 15, 4)
    function.app.mount.model.errorRMS = errorRMS
    function.runningOptimize = True
    with (
        mock.patch.object(
            function.app.mount.model, "deletePoint", return_value=success
        ) as deletePoint,
        mock.patch.object(function.app.mount, "getModel") as getModel,
        mock.patch.object(function, "finishOptimize") as finishOptimize,
    ):
        getattr(function, method)()
    deletePoint.assert_called_once_with(1)
    msg.assert_called_once_with(*message)
    getModel.assert_called_once_with()
    finishOptimize.assert_not_called()
    assert function.runningOptimize is success


@pytest.mark.parametrize("overall", [True, False])
def test_runOptimize_locksGuiAndStartsSelectedMethod(function, msg, overall):
    ui = function.ui
    ui.optimizeOverall.setChecked(overall)
    ui.optimizeSingle.setChecked(not overall)
    buttons = [ui.deleteWorstPoint, ui.clearModel, ui.refreshModel]
    setEnabled(buttons, True)
    ui.cancelOptimize.setEnabled(False)
    setRun([ui.runOptimize], "false")
    with mock.patch.object(function, "runOptimizeStep") as runStep:
        function.runOptimize()
        runStep.assert_called_once_with(overall)
        # every reloaded model triggers the next step
        function.app.mount.signals.getModelDone.emit(function.app.mount.model)
        assert runStep.call_args_list == [mock.call(overall)] * 2
    assert function.runningOptimize
    assert enabledStates(buttons) == [False] * 3
    assert ui.cancelOptimize.isEnabled()
    assert ui.runOptimize.property("run") == "true"
    msg.assert_called_once_with(1, "Model", "Manage", "Start optimizing model")


def test_cancelOptimize_stopsRunningOptimization(function):
    function.runningOptimize = True
    function.cancelOptimize()
    assert not function.runningOptimize


def test_sendAnalyseFileName_emitsFittedModelPath(function):
    received = []

    def record(path):
        received.append(path)

    function.fittedModelPath = MODEL_FILE
    showAnalyse = function.app.signals.ui.showAnalyse
    showAnalyse.connect(record)
    function.sendAnalyseFileName()
    showAnalyse.disconnect(record)
    assert received == [MODEL_FILE]


def clickPoint(function, button=LEFT, isDouble=False, data=(1, 3.5)):
    event = mock.MagicMock()
    event.button.return_value = button
    event.double.return_value = isDouble
    point = mock.MagicMock()
    point.data.return_value = data
    function.pointClicked(None, [point], event)


@pytest.mark.parametrize(
    "click",
    [{"isDouble": True}, {"button": RIGHT}, {"data": ()}],
    ids=["doubleClick", "rightButton", "noData"],
)
def test_pointClicked_ignoresOtherClicks(function, msg, refreshModel, click):
    setStars(function, 5, 3.5)
    with (
        mock.patch.object(MWMessageDialog, "question") as question,
        mock.patch.object(function.app.mount.model, "deletePoint") as deletePoint,
    ):
        clickPoint(function, **click)
    question.assert_not_called()
    deletePoint.assert_not_called()
    refreshModel.assert_not_called()
    msg.assert_not_called()


def test_pointClicked_keepsPointIfNotConfirmed(function, msg, refreshModel):
    setStars(function, 5, 3.5)
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=False) as question,
        mock.patch.object(function.app.mount.model, "deletePoint") as deletePoint,
    ):
        clickPoint(function)
    question.assert_called_once_with(function.mainW, "Deleting point", mock.ANY)
    assert "RMS of   3.5 arcsec" in question.call_args.args[2]
    deletePoint.assert_not_called()
    refreshModel.assert_not_called()
    msg.assert_not_called()


@pytest.mark.parametrize(
    "success, message",
    [
        (True, (0, "Model", "Manage", "Point:   1, RMS of   3.5 arcsec deleted.")),
        (False, (2, "Model", "Manage error", "Point   1 cannot be deleted")),
    ],
)
def test_pointClicked_deletesConfirmedPoint(function, msg, refreshModel, success, message):
    setStars(function, 5, 3.5)
    with (
        mock.patch.object(MWMessageDialog, "question", return_value=True),
        mock.patch.object(
            function.app.mount.model, "deletePoint", return_value=success
        ) as deletePoint,
    ):
        clickPoint(function)
    deletePoint.assert_called_once_with(1)
    msg.assert_called_once_with(*message)
    assert refreshModel.call_count == int(success)
