# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from astroquery.simbad import Simbad
from mw4.base.operationStatus import OperationStatus
from mw4.gui.mainWaddon.tabModel_BuildPoints import BuildPoints
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from mw4.logic.controllers.model.buildpointsSupport import MAX_ITERATIONS
from pathlib import Path
from PySide6.QtCore import QCoreApplication, QSignalBlocker
from pyvo.dal.exceptions import DALServiceError
from skyfield.api import Angle
from threading import Event, current_thread
from types import SimpleNamespace
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = BuildPoints(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.fixture(autouse=True)
def resetBuildPointState(function, qapp):
    waitForDSOWorker(function, qapp)
    function.app.buildPoint.buildP = []
    function.app.buildPoint.horizonP = []
    function.app.dReg.d["dome"].stat = False
    function.app.isOnline = False
    function.app.mount.model.starList = []
    function.app.mount.obsSite.raJNow = Angle(hours=1)
    function.app.mount.obsSite.decJNow = Angle(degrees=2)
    function.app.mount.obsSite.timeSidereal = Angle(hours=0)
    function.app.mount.obsSite.pierside = "E"
    function.lastGenerator = "none"
    function.simbadRa = None
    function.simbadDec = None
    function.ui.buildPFileName.setText("")
    # the sort buttons are exclusive, so they can only be reset by another one
    function.ui.noSort.setChecked(True)
    for checkbox in (
        function.ui.autoDeleteHorizon,
        function.ui.autoDeleteMeridian,
        function.ui.useSafetyMargin,
        function.ui.avoidFlip,
        function.ui.ditherBuildPoints,
        function.ui.keepGeneratedPoints,
    ):
        checkbox.setChecked(False)
    yield
    waitForDSOWorker(function, qapp)


@pytest.fixture
def message(function):
    with mock.patch.object(function, "msg") as msg:
        yield msg.emit


@pytest.fixture
def process(function):
    with mock.patch.object(function, "processPoints") as processPoints:
        yield processPoints


@pytest.fixture
def signals(function):
    with mock.patch.object(function.app.signals, "hemisphere") as hemisphere:
        yield hemisphere


def waitForDSOWorker(function, qapp):
    for _ in range(MAX_ITERATIONS + 5):
        qapp.processEvents()
        if function.dsoGenerationParams is None:
            return
        function.app.threadPool.waitForDone(1000)
    qapp.processEvents()
    assert function.dsoGenerationParams is None


def setSilent(widget, value):
    with QSignalBlocker(widget):
        widget.setValue(value)


def assertDSOControlsReleased(function):
    assert function.ui.genBuildDSO.isEnabled()
    assert function.ui.numberDSOPoints.isEnabled()
    assert function.ui.genBuildDSO.property("run") == "false"
    assert function.dsoGenerationParams is None


@pytest.mark.parametrize(
    "path, args, generator",
    [
        ("genBuildGrid.clicked", (), "grid"),
        ("numberGridPointsCol.valueChanged", (6,), "grid"),
        ("numberGridPointsRow.valueChanged", (6,), "grid"),
        ("altitudeMin.valueChanged", (30,), "grid"),
        ("altitudeMax.valueChanged", (60,), "grid"),
        ("genBuildAlign3.clicked", (), "align"),
        ("genBuildCelestial.clicked", (), "celestial"),
        ("numberCelestialStepHA.valueChanged", (10,), "celestial"),
        ("numberCelestialStepDEC.valueChanged", (10,), "celestial"),
        ("meridianDistanceFlip.valueChanged", (10,), "celestial"),
        ("genBuildFile.clicked", (), "file"),
        ("genBuildDSO.clicked", (), "dso"),
        ("numberDSOPoints.valueChanged", (10,), "dso"),
        ("genModel.clicked", (), "model"),
        ("genBuildSpiral.clicked", (), "spiral"),
        ("numberSpiral.valueChanged", (20,), "spiral"),
    ],
)
def test_init_connectsWidgetToGenerator(function, process, path, args, generator):
    widget, signal = path.split(".")
    with (
        mock.patch.object(function.app, "buildPoint"),
        mock.patch.object(function, "startNextDSOGeneration"),
    ):
        getattr(getattr(function.ui, widget), signal).emit(*args)
        lastGenerator = function.lastGenerator
        function.finishDSOGeneration(True)
    assert lastGenerator == generator


@pytest.mark.parametrize(
    "widget",
    [
        "noSort",
        "sortAZ",
        "sortDomeAZ",
        "sortALT",
        "ditherBuildPoints",
        "avoidFlip",
        "autoDeleteMeridian",
        "autoDeleteHorizon",
        "useSafetyMargin",
    ],
)
def test_init_connectsOptionToRebuild(function, process, widget):
    getattr(function.ui, widget).clicked.emit()
    process.assert_called_once_with()


def test_config_roundTrip(function):
    stored = {
        "buildPFileName": "test",
        "numberGridPointsRow": 8,
        "numberGridPointsCol": 8,
        "altitudeMin": 20,
        "altitudeMax": 80,
        "numberDSOPoints": 20,
        "numberSpiral": 40,
        "numberCelestialStepHA": 10,
        "numberCelestialStepDEC": 20,
        "meridianDistanceFlip": 7,
        "safetyMarginValue": 3,
        "autoDeleteMeridian": True,
        "autoDeleteHorizon": False,
        "useSafetyMargin": True,
        "avoidFlip": True,
        "noSort": False,
        "sortAZ": True,
        "sortDomeAZ": False,
        "sortALT": False,
        "keepGeneratedPoints": True,
        "ditherBuildPoints": True,
    }
    with mock.patch.dict(function.app.config, {"WindowMain": dict(stored)}):
        function.initConfig()
        function.app.config["WindowMain"] = {}
        function.storeConfig()
        assert function.app.config["WindowMain"] == stored


def test_initConfig_doesNotGenerateButStaysConnected(function):
    function.lastGenerator = "none"
    with mock.patch.dict(function.app.config, {"WindowMain": {"numberGridPointsRow": 9}}):
        function.initConfig()
    assert function.lastGenerator == "none"
    assert function.ui.numberGridPointsRow.value() == 9
    with mock.patch.object(function.app.buildPoint, "genGrid", return_value=False):
        function.ui.numberGridPointsRow.setValue(4)
    assert function.lastGenerator == "grid"


def test_setupIcons_setsIconPerButton(function):
    with mock.patch.object(function.mainW, "wIcon") as wIcon:
        function.setupIcons()
    assert wIcon.call_args_list == [
        mock.call(function.ui.loadBuildPoints, "load"),
        mock.call(function.ui.saveBuildPoints, "save"),
        mock.call(function.ui.saveBuildPointsAs, "save"),
        mock.call(function.ui.clearBuildP, "trash"),
    ]


@pytest.fixture
def gridValues(function):
    setSilent(function.ui.numberGridPointsRow, 5)
    setSilent(function.ui.numberGridPointsCol, 8)
    setSilent(function.ui.altitudeMin, 10)
    setSilent(function.ui.altitudeMax, 60)


def test_genBuildGrid_generatesGridFromGuiValues(function, gridValues, message, process):
    with mock.patch.object(function.app.buildPoint, "genGrid", return_value=True) as genGrid:
        function.genBuildGrid()
    genGrid.assert_called_once_with(10, 60, 5, 8)
    process.assert_called_once_with()
    message.assert_not_called()
    assert function.lastGenerator == "grid"


def test_genBuildGrid_roundsOddColumnsDown(function, gridValues, message, process):
    setSilent(function.ui.numberGridPointsCol, 9)
    with mock.patch.object(function.app.buildPoint, "genGrid", return_value=True) as genGrid:
        function.genBuildGrid()
    assert function.ui.numberGridPointsCol.value() == 8
    genGrid.assert_any_call(10, 60, 5, 8)


def test_genBuildGrid_showsErrorIfGridFails(function, gridValues, message, process):
    with mock.patch.object(function.app.buildPoint, "genGrid", return_value=False):
        function.genBuildGrid()
    message.assert_called_once_with(2, "Model", "Buildpoints", "Could not generate grid")
    process.assert_not_called()


def test_genBuildAlign_generatesThreePoints(function, message, process):
    function.genBuildAlign()
    assert function.app.buildPoint.buildP == [[55, 10, 0], [55, 130, 0], [55, 250, 0]]
    process.assert_called_once_with()
    message.assert_not_called()
    assert function.lastGenerator == "align"


def test_genBuildAlign_showsErrorIfAlignFails(function, message, process):
    with mock.patch.object(function.app.buildPoint, "genAlign", return_value=False):
        function.genBuildAlign()
    message.assert_called_once_with(2, "Model", "Buildpoints", "Could not generate 3 align stars")
    process.assert_not_called()


@pytest.mark.parametrize("isDither", [True, False])
def test_genBuildCelestial_generatesAndDithersIfSelected(function, message, process, isDither):
    setSilent(function.ui.numberCelestialStepHA, 10)
    setSilent(function.ui.numberCelestialStepDEC, 20)
    setSilent(function.ui.meridianDistanceFlip, 7)
    function.ui.ditherBuildPoints.setChecked(isDither)
    with (
        mock.patch.object(
            function.app.buildPoint, "genGreaterCircle", return_value=True
        ) as genGreaterCircle,
        mock.patch.object(function.app.buildPoint, "ditherPoints") as dither,
    ):
        function.genBuildCelestial()
    genGreaterCircle.assert_called_once_with(10, 20, 7)
    assert dither.call_count == int(isDither)
    process.assert_called_once_with()
    message.assert_not_called()
    assert function.lastGenerator == "celestial"


def test_genBuildCelestial_showsErrorIfGenerationFails(function, message, process):
    function.ui.ditherBuildPoints.setChecked(True)
    with (
        mock.patch.object(function.app.buildPoint, "genGreaterCircle", return_value=False),
        mock.patch.object(function.app.buildPoint, "ditherPoints") as dither,
    ):
        function.genBuildCelestial()
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "Build points celestial cannot be generated"
    )
    dither.assert_not_called()
    process.assert_not_called()


@pytest.mark.parametrize("missing", ["raJNow", "decJNow", "location", "timeSidereal"])
def test_genBuildDSO_showsErrorIfMountDataIsMissing(function, monkeypatch, message, missing):
    monkeypatch.setattr(function.app.mount.obsSite, missing, None)
    with mock.patch.object(function, "startNextDSOGeneration") as startNext:
        function.genBuildDSO()
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "DSO Path cannot be generated - mount off"
    )
    startNext.assert_not_called()
    assert function.dsoGenerationParams is None
    assert function.ui.genBuildDSO.isEnabled()


def test_genBuildDSO_locksControlsAndResetsState(function, process):
    setSilent(function.ui.numberDSOPoints, 12)
    function.ui.keepGeneratedPoints.setChecked(True)
    function.dsoGenerationSamples = 5
    function.dsoGenerationPasses = 5
    function.dsoGenerationCandidates = [[1, 2, 0]]
    function.dsoGenerationError = "error"
    with mock.patch.object(function, "startNextDSOGeneration") as startNext:
        function.genBuildDSO()
    startNext.assert_called_once_with()
    assert not function.ui.genBuildDSO.isEnabled()
    assert not function.ui.numberDSOPoints.isEnabled()
    assert function.ui.genBuildDSO.property("run") == "true"
    assert function.dsoGenerationTarget == 12
    assert function.dsoGenerationSamples == 0
    assert function.dsoGenerationPasses == 0
    assert function.dsoGenerationKeep
    assert function.dsoGenerationCandidates is None
    assert function.dsoGenerationError is None
    assert function.lastGenerator == "dso"
    function.finishDSOGeneration(True)


@pytest.mark.parametrize("useSimbad", [True, False])
@pytest.mark.parametrize("isDither", [True, False])
def test_genBuildDSO_generatesPathForTarget(function, qapp, message, process, useSimbad, isDither):
    obsSite = function.app.mount.obsSite
    ra, dec = obsSite.raJNow, obsSite.decJNow
    if useSimbad:
        ra, dec = Angle(hours=5), Angle(degrees=40)
        function.simbadRa, function.simbadDec = ra, dec
    setSilent(function.ui.numberDSOPoints, 3)
    function.ui.ditherBuildPoints.setChecked(isDither)
    function.app.buildPoint.buildP = [[80, 80, 0]]
    points = [[10, 20, 0], [30, 40, 0], [50, 60, 0]]
    with (
        mock.patch.object(
            function.app.buildPoint, "generateDSOPath", return_value=points
        ) as generate,
        mock.patch.object(function.app.buildPoint, "ditherPoints") as dither,
    ):
        function.genBuildDSO()
        waitForDSOWorker(function, qapp)
    generate.assert_called_once_with(ra, dec, obsSite.timeJD, obsSite.location, 3)
    assert function.app.buildPoint.buildP == points
    assert dither.call_count == int(isDither)
    process.assert_called_once_with()
    message.assert_not_called()
    assertDSOControlsReleased(function)


def test_genBuildDSO_incompleteGenerationRestoresControls(function, qapp, message, process):
    function.app.buildPoint.buildP = [[20, 30, 0]]
    function.ui.keepGeneratedPoints.setChecked(True)
    with mock.patch.object(function.app.buildPoint, "generateDSOPath", return_value=None):
        function.genBuildDSO()
        waitForDSOWorker(function, qapp)
    assert function.app.buildPoint.buildP == [[20, 30, 0]]
    message.assert_called_once_with(
        2,
        "Model",
        "Buildpoints",
        "Could not generate enough above-horizon points for the requested DSO path",
    )
    assertDSOControlsReleased(function)


def test_genBuildDSO_workerErrorRestoresControls(function, qapp, message, process):
    function.app.buildPoint.buildP = [[20, 30, 0]]
    with mock.patch.object(
        function.app.buildPoint,
        "generateDSOPath",
        side_effect=RuntimeError("test generation failure"),
    ):
        function.genBuildDSO()
        waitForDSOWorker(function, qapp)
    message.assert_called_once_with(2, "Model", "Buildpoints", "DSO path generation failed")
    process.assert_not_called()
    assert function.app.buildPoint.buildP == [[20, 30, 0]]
    assert function.dsoGenerationError is None
    assertDSOControlsReleased(function)


def test_genBuildDSO_retriesAfterFiltering(function, qapp, message, process):
    setSilent(function.ui.numberDSOPoints, 5)
    filteringCalls = 0

    def filterPoints():
        nonlocal filteringCalls
        filteringCalls += 1
        if filteringCalls == 1:
            function.app.buildPoint.buildP = [[10, 20, 0]]

    with (
        mock.patch.object(
            function.app.buildPoint, "generateDSOPath", return_value=[[10, 20, 0]] * 5
        ) as generate,
        mock.patch.object(function, "autoDeletePoints", side_effect=filterPoints),
    ):
        function.genBuildDSO()
        waitForDSOWorker(function, qapp)
    assert [call.args[4] for call in generate.call_args_list] == [5, 9]
    assert len(function.app.buildPoint.buildP) == 5
    process.assert_called_once_with()
    message.assert_not_called()
    assertDSOControlsReleased(function)


@pytest.mark.parametrize("remaining", [[], [[10, 20, 0]]])
@pytest.mark.parametrize("isDither", [True, False])
def test_genBuildDSO_stopsAfterMaximumPasses(function, qapp, message, process, remaining, isDither):
    setSilent(function.ui.numberDSOPoints, 3)
    function.ui.ditherBuildPoints.setChecked(isDither)

    def filterPoints():
        function.app.buildPoint.buildP = list(remaining)

    with (
        mock.patch.object(
            function.app.buildPoint, "generateDSOPath", return_value=[[10, 20, 0]] * 3
        ) as generate,
        mock.patch.object(function, "autoDeletePoints", side_effect=filterPoints),
        mock.patch.object(function.app.buildPoint, "ditherPoints") as dither,
    ):
        function.genBuildDSO()
        waitForDSOWorker(function, qapp)
    assert generate.call_count == MAX_ITERATIONS - 1
    assert function.app.buildPoint.buildP == remaining
    assert dither.call_count == int(isDither)
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "Could not generate the requested number of DSO points"
    )
    process.assert_called_once_with()
    assertDSOControlsReleased(function)


def test_genBuildDSO_ignoredWhileWorkerRuns(function):
    with (
        mock.patch.object(function.workerGenerateDSO, "locked", True),
        mock.patch.object(function, "startNextDSOGeneration") as startNext,
    ):
        function.genBuildDSO()
    startNext.assert_not_called()
    assert function.dsoGenerationParams is None
    assert function.ui.numberDSOPoints.isEnabled()


def test_genBuildDSO_finishesDirectlyForZeroTarget(function, message, process):
    setSilent(function.ui.numberDSOPoints, 0)
    with mock.patch.object(function, "startNextDSOGeneration") as startNext:
        function.genBuildDSO()
    startNext.assert_not_called()
    process.assert_called_once_with()
    message.assert_not_called()
    assertDSOControlsReleased(function)


def test_startNextDSOGeneration_showsErrorWithoutParams(function, message, process):
    function.dsoGenerationParams = None
    with mock.patch("mw4.gui.mainWaddon.tabModel_BuildPoints.startWorker") as worker:
        function.startNextDSOGeneration()
    worker.assert_not_called()
    process.assert_not_called()
    message.assert_called_once_with(
        2,
        "Model",
        "Buildpoints",
        "DSO path generation could not start because mount data is unavailable",
    )


def test_startNextDSOGeneration_stopsAtMaximumPasses(function, message, process):
    function.dsoGenerationParams = (0, 0, 0, 0)
    function.dsoGenerationPasses = MAX_ITERATIONS - 1
    with mock.patch("mw4.gui.mainWaddon.tabModel_BuildPoints.startWorker") as worker:
        function.startNextDSOGeneration()
    worker.assert_not_called()
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "Could not generate the requested number of DSO points"
    )
    process.assert_called_once_with()
    assert function.dsoGenerationParams is None


def test_startNextDSOGeneration_requestsMorePointsInNextPass(function):
    function.dsoGenerationParams = (1, 2, 3, 4)
    function.dsoGenerationTarget = 5
    function.dsoGenerationSamples = 5
    function.dsoGenerationPasses = 1
    function.dsoGenerationCandidates = [[1, 2, 0]]
    function.app.buildPoint.buildP = [[10, 20, 0]] * 2
    with mock.patch("mw4.gui.mainWaddon.tabModel_BuildPoints.startWorker") as worker:
        function.startNextDSOGeneration()
    function.dsoGenerationParams = None
    worker.assert_called_once_with(
        function.workerGenerateDSO,
        function.app.threadPool,
        function.runnerGenerateDSO,
        1,
        2,
        3,
        4,
        8,
        resultMethod=function.storeDSOGenerationCandidates,
        finishedMethod=function.finishDSOGenerationPass,
    )
    assert function.dsoGenerationPasses == 2
    assert function.dsoGenerationCandidates is None


def test_finishDSOGeneration_reportsMissingPoints(function, message, process):
    function.app.buildPoint.buildP = [[10, 20, 0]]
    function.dsoGenerationTarget = 3
    function.finishDSOGeneration(False)
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "Generated 1 of 3 requested DSO points"
    )
    process.assert_called_once_with()


def test_finishDSOGenerationPass_keepsPointsAndDithers(function, process):
    function.dsoGenerationParams = (0, 0, 0, 0)
    function.dsoGenerationError = None
    function.dsoGenerationCandidates = [[10, 20, 0]]
    function.dsoGenerationKeep = True
    function.dsoGenerationTarget = 2
    function.app.buildPoint.buildP = [[20, 30, 0]]
    function.ui.ditherBuildPoints.setChecked(True)
    with mock.patch.object(function.app.buildPoint, "ditherPoints") as dither:
        function.finishDSOGenerationPass()
    dither.assert_called_once_with()
    process.assert_called_once_with()
    assert function.app.buildPoint.buildP == [[20, 30, 0], [10, 20, 0]]


def test_genBuildGoldenSpiral_repeatsUntilTargetIsReached(function, process):
    setSilent(function.ui.numberSpiral, 15)
    runStates = []

    def generate(numberPoints):
        runStates.append(function.ui.genBuildSpiral.property("run"))
        function.app.buildPoint.buildP = [[10, 20, 0]] * (numberPoints - 5)

    with (
        mock.patch.object(
            function.app.buildPoint, "generateGoldenSpiral", side_effect=generate
        ) as generateSpiral,
        mock.patch.object(function, "autoDeletePoints") as autoDelete,
    ):
        function.genBuildGoldenSpiral()
    assert generateSpiral.call_args_list == [
        mock.call(numberPoints=15),
        mock.call(numberPoints=20),
    ]
    assert autoDelete.call_count == 2
    assert runStates == ["true", "true"]
    assert function.ui.genBuildSpiral.property("run") == "false"
    assert function.lastGenerator == "spiral"
    process.assert_called_once_with()


def test_genBuildGoldenSpiral_stopsAfterMaximumPasses(function, process):
    setSilent(function.ui.numberSpiral, 100)
    function.app.buildPoint.buildP = [[10, 20, 0]]
    with mock.patch.object(function.app.buildPoint, "generateGoldenSpiral") as generateSpiral:
        function.genBuildGoldenSpiral()
    assert generateSpiral.call_count == MAX_ITERATIONS - 1
    assert function.ui.genBuildSpiral.property("run") == "false"
    process.assert_called_once_with()


def test_genModel_replacesPointsWithModelStars(function, process):
    function.app.buildPoint.buildP = [[80, 80, 0]]
    function.app.mount.model.starList = [
        SimpleNamespace(alt=Angle(degrees=10.7), az=Angle(degrees=20.2)),
        SimpleNamespace(alt=Angle(degrees=30), az=Angle(degrees=40)),
    ]
    function.genModel()
    assert function.app.buildPoint.buildP == [[10, 20, 0], [30, 40, 0]]
    assert function.lastGenerator == "model"
    process.assert_called_once_with()


def test_loadBuildFile_loadsSelectedFile(function, message):
    with (
        mock.patch.object(
            MWFileDialog, "getOpenFileName", return_value=Path("test.csv")
        ) as getOpenFileName,
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(function.app.buildPoint, "loadBuildP", return_value=True) as load,
        mock.patch.object(function, "genBuildFile") as genBuildFile,
    ):
        function.ui.loadBuildPoints.clicked.emit()
    getOpenFileName.assert_called_once_with(
        function.mainW,
        "Open build point file",
        function.app.mwGlob["configDir"],
        "Build Point Files (*.bpts);; CSV Files (*.csv);; Model Files (*.model)",
    )
    load.assert_called_once_with(Path("test.csv"))
    assert function.ui.buildPFileName.text() == "test"
    message.assert_called_once_with(0, "Model", "Buildpoints", "Build file test.csv loaded")
    genBuildFile.assert_called_once_with()


def test_loadBuildFile_showsErrorIfLoadingFails(function, message):
    function.ui.buildPFileName.setText("old")
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=Path("test.bpts")),
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(function.app.buildPoint, "loadBuildP", return_value=False),
        mock.patch.object(function, "genBuildFile"),
    ):
        function.loadBuildFile()
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "Build file [test.bpts] cannot be loaded"
    )
    assert function.ui.buildPFileName.text() == "old"


def test_loadBuildFile_keepsPointsIfDialogIsCancelled(function, message):
    function.ui.buildPFileName.setText("old")
    function.app.buildPoint.buildP = [[10, 20, 0]]
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=Path("")),
        mock.patch.object(function, "genBuildFile"),
    ):
        function.loadBuildFile()
    assert function.ui.buildPFileName.text() == "old"
    assert function.app.buildPoint.buildP == [[10, 20, 0]]


def test_saveBuildFile_savesUnderGivenName(function, message):
    function.ui.buildPFileName.setText("test")
    with mock.patch.object(function.app.buildPoint, "saveBuildP") as save:
        function.ui.saveBuildPoints.clicked.emit()
    save.assert_called_once_with("test")
    message.assert_called_once_with(0, "Model", "Buildpoints", "Build file test saved")


def test_saveBuildFile_doesNotSaveWithoutName(function, message):
    with mock.patch.object(function.app.buildPoint, "saveBuildP") as save:
        function.saveBuildFile()
    save.assert_not_called()
    message.assert_called_once_with(
        mock.ANY, "Model", "Buildpoints", "Build points file name not given"
    )


def test_saveBuildFileAs_savesUnderSelectedName(function, message):
    with (
        mock.patch.object(
            MWFileDialog, "getSaveFileName", return_value=Path("test.bpts")
        ) as getSaveFileName,
        mock.patch.object(function.app.buildPoint, "saveBuildP") as save,
    ):
        function.ui.saveBuildPointsAs.clicked.emit()
    getSaveFileName.assert_called_once_with(
        function.mainW,
        "Save build point file",
        function.app.mwGlob["configDir"],
        "Build point files (*.bpts)",
    )
    save.assert_called_once_with("test")
    assert function.ui.buildPFileName.text() == "test"
    message.assert_called_once_with(0, "Model", "Buildpoints", "Build file test saved")


@pytest.mark.parametrize("selected", [Path(""), Path("tests")])
def test_saveBuildFileAs_doesNotSaveWithoutFile(function, message, selected):
    function.ui.buildPFileName.setText("old")
    with (
        mock.patch.object(MWFileDialog, "getSaveFileName", return_value=selected),
        mock.patch.object(function.app.buildPoint, "saveBuildP") as save,
    ):
        function.saveBuildFileAs()
    save.assert_not_called()
    message.assert_not_called()
    assert function.ui.buildPFileName.text() == "old"


def test_genBuildFile_showsErrorWithoutName(function, message, process):
    with mock.patch.object(function.app.buildPoint, "loadBuildP") as load:
        function.genBuildFile()
    load.assert_not_called()
    process.assert_not_called()
    message.assert_called_once_with(2, "Model", "Buildpoints", "Build points file name not given")


def test_genBuildFile_showsErrorIfLoadingFails(function, message, process):
    function.ui.buildPFileName.setText("test")
    with mock.patch.object(function.app.buildPoint, "loadBuildP", return_value=False):
        function.genBuildFile()
    process.assert_not_called()
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "Build points file [test] could not be loaded"
    )


def test_genBuildFile_loadsFileFromConfigDir(function, message, process):
    function.ui.buildPFileName.setText("test")
    with mock.patch.object(function.app.buildPoint, "loadBuildP", return_value=True) as load:
        function.genBuildFile()
    load.assert_called_once_with(function.app.mwGlob["configDir"] / "test.bpts")
    process.assert_called_once_with()
    message.assert_not_called()
    assert function.lastGenerator == "file"


def test_clearBuildP_removesPointsAndRedraws(function, signals):
    function.app.buildPoint.buildP = [[10, 20, 0]]
    function.ui.clearBuildP.clicked.emit()
    assert function.app.buildPoint.buildP == []
    signals.drawBuildPoints.emit.assert_called_once_with()
    signals.redrawHemisphere.emit.assert_called_once_with()


@pytest.mark.parametrize(
    "options, expected",
    [
        ([], [[10, 20, 0], [50, 180, 0], [22, 100, 0], [60, 90, 0]]),
        (["autoDeleteHorizon"], [[50, 180, 0], [22, 100, 0], [60, 90, 0]]),
        (["autoDeleteMeridian"], [[10, 20, 0], [22, 100, 0], [60, 90, 0]]),
        (["useSafetyMargin"], [[10, 20, 0], [50, 180, 0], [60, 90, 0]]),
        (["autoDeleteHorizon", "autoDeleteMeridian", "useSafetyMargin"], [[60, 90, 0]]),
    ],
)
def test_autoDeletePoints_removesPointsBySelectedOptions(function, options, expected):
    function.app.buildPoint.horizonP = [[20, 0], [20, 360]]
    function.app.buildPoint.buildP = [[10, 20, 0], [50, 180, 0], [22, 100, 0], [60, 90, 0]]
    setSilent(function.ui.safetyMarginValue, 5)
    for option in options:
        getattr(function.ui, option).setChecked(True)
    function.autoDeletePoints()
    assert function.app.buildPoint.buildP == expected


@pytest.mark.parametrize(
    "option, expected",
    [
        ("noSort", [[30, 100, 0], [60, 50, 0], [40, 250, 0]]),
        ("sortALT", [[60, 50, 0], [40, 250, 0], [30, 100, 0]]),
        ("sortAZ", [[40, 250, 0], [30, 100, 0], [60, 50, 0]]),
        ("avoidFlip", [[40, 250, 0], [30, 100, 0], [60, 50, 0]]),
    ],
)
def test_autoSortPoints_sortsBySelectedOption(function, option, expected):
    function.app.buildPoint.buildP = [[30, 100, 0], [60, 50, 0], [40, 250, 0]]
    getattr(function.ui, option).setChecked(True)
    function.autoSortPoints()
    assert function.app.buildPoint.buildP == expected


def test_autoSortPoints_stopsOutdatedDomeSort(function):
    function.stopSortDomeAz.clear()
    function.sortDomeAzPending = True
    function.autoSortPoints()
    assert function.stopSortDomeAz.is_set()
    assert not function.sortDomeAzPending


@pytest.mark.parametrize("isChecked, stat", [(True, False), (True, None), (False, True)])
def test_autoSortPoints_skipsDomeSortIfNotUsable(function, isChecked, stat):
    function.app.dReg.d["dome"].stat = stat
    if isChecked:
        function.ui.sortDomeAZ.setChecked(True)
    with mock.patch.object(function, "startSortDomeAz") as startSort:
        function.autoSortPoints()
    startSort.assert_not_called()


@pytest.fixture
def domeSort(function):
    function.ui.sortDomeAZ.setChecked(True)
    function.app.dReg.d["dome"].stat = True
    function.app.buildPoint.buildP = [[10, 20, 0], [30, 200, 0]]
    yield function
    function.shutdown()
    function.app.threadPool.waitForDone(5000)
    QCoreApplication.processEvents()
    function.app.dReg.d["dome"].stat = None
    function.app.statusOperationRunning = OperationStatus.IDLE
    function.ui.runModel.setEnabled(True)


def test_sortDomeAz_runsInWorker(domeSort, qtbot):
    release = Event()
    threads = []

    def getSorted(points, stopEvent):
        threads.append(current_thread())
        release.wait(5)
        return points[::-1]

    with mock.patch.object(domeSort.app.buildPoint, "getSortedByDomeAz", side_effect=getSorted):
        domeSort.autoSortPoints()
        assert not domeSort.ui.runModel.isEnabled()
        assert domeSort.app.buildPoint.buildP == [[10, 20, 0], [30, 200, 0]]
        release.set()
        qtbot.waitUntil(domeSort.ui.runModel.isEnabled, timeout=5000)
    assert domeSort.app.buildPoint.buildP == [[30, 200, 0], [10, 20, 0]]
    assert threads[0] is not current_thread()


def test_sortDomeAz_restartsWithNewPoints(domeSort, qtbot):
    release = Event()
    calls = []

    def getSorted(points, stopEvent):
        calls.append(points)
        release.wait(5)
        return points[::-1]

    with mock.patch.object(domeSort.app.buildPoint, "getSortedByDomeAz", side_effect=getSorted):
        domeSort.autoSortPoints()
        qtbot.waitUntil(lambda: len(calls) == 1, timeout=5000)
        domeSort.app.buildPoint.buildP = [[50, 60, 0], [70, 80, 0]]
        domeSort.autoSortPoints()
        release.set()
        qtbot.waitUntil(domeSort.ui.runModel.isEnabled, timeout=5000)
    assert len(calls) == 2
    assert domeSort.app.buildPoint.buildP == [[70, 80, 0], [50, 60, 0]]


def test_startSortDomeAz_onlyMarksPendingWhileWorkerRuns(domeSort):
    domeSort.stopSortDomeAz.set()
    with mock.patch.object(domeSort.workerSortDomeAz, "locked", True):
        domeSort.startSortDomeAz()
    assert domeSort.sortDomeAzPending
    assert domeSort.stopSortDomeAz.is_set()
    assert domeSort.ui.runModel.isEnabled()
    domeSort.sortDomeAzPending = False


def test_storeSortDomeAz_storesPointsAndRedraws(domeSort, signals):
    points = domeSort.app.buildPoint.buildP
    domeSort.stopSortDomeAz.clear()
    domeSort.storeSortDomeAz((points, points[::-1]))
    assert domeSort.app.buildPoint.buildP == [[30, 200, 0], [10, 20, 0]]
    signals.redrawHemisphere.emit.assert_called_once_with()
    signals.drawBuildPoints.emit.assert_called_once_with()


def test_storeSortDomeAz_groupsByPierside(domeSort):
    points = domeSort.app.buildPoint.buildP
    domeSort.stopSortDomeAz.clear()
    domeSort.ui.avoidFlip.setChecked(True)
    with mock.patch.object(domeSort.app.buildPoint, "sortActualPierside") as sortPierside:
        domeSort.storeSortDomeAz((points, points[::-1]))
    sortPierside.assert_called_once()


@pytest.mark.parametrize("reason", ["noResult", "stopped", "modelRuns", "pointsChanged"])
def test_storeSortDomeAz_ignoresOutdatedResult(domeSort, reason):
    points = [[10, 20, 0], [30, 200, 0]]
    result = None if reason == "noResult" else points[::-1]
    domeSort.stopSortDomeAz.clear()
    if reason == "stopped":
        domeSort.shutdown()
    elif reason == "modelRuns":
        domeSort.app.statusOperationRunning = OperationStatus.MODEL_BATCH
    elif reason == "pointsChanged":
        domeSort.app.buildPoint.buildP = [[1, 2, 0]]
    before = list(domeSort.app.buildPoint.buildP)
    domeSort.storeSortDomeAz((points, result))
    assert domeSort.app.buildPoint.buildP == before


def test_finishSortDomeAz_restartsPendingSortWithModelLocked(domeSort):
    domeSort.ui.runModel.setEnabled(False)
    domeSort.sortDomeAzPending = True
    with mock.patch.object(domeSort, "startSortDomeAz") as startSort:
        domeSort.finishSortDomeAz()
    startSort.assert_called_once_with()
    assert not domeSort.sortDomeAzPending
    assert not domeSort.ui.runModel.isEnabled()


def test_finishSortDomeAz_ignoredWhenAlreadyRestarted(domeSort):
    domeSort.ui.runModel.setEnabled(False)
    with mock.patch.object(domeSort.workerSortDomeAz, "locked", True):
        domeSort.finishSortDomeAz()
    assert not domeSort.ui.runModel.isEnabled()


def test_buildPointsChanged_resetsLastGenerator(function):
    function.lastGenerator = "grid"
    function.app.signals.hemisphere.buildPointsChanged.emit()
    assert function.lastGenerator == "none"


@pytest.mark.parametrize(
    "generator, method",
    [
        ("grid", "genGrid"),
        ("align", "genAlign"),
        ("celestial", "genGreaterCircle"),
        ("dso", "generateDSOPath"),
        ("file", "loadBuildP"),
        ("model", "clearBuildP"),
    ],
)
def test_rebuildPoints_repeatsLastGenerator(function, qapp, process, generator, method):
    function.lastGenerator = generator
    function.ui.buildPFileName.setText("test")
    setSilent(function.ui.numberGridPointsCol, 8)
    setSilent(function.ui.numberDSOPoints, 1)
    with mock.patch.object(function.app.buildPoint, method, return_value=[[10, 20, 0]]) as generate:
        function.rebuildPoints()
        waitForDSOWorker(function, qapp)
    assert generate.call_count >= 1
    process.assert_called_with()


def test_rebuildPoints_onlyProcessesWithoutGenerator(function, process):
    function.app.buildPoint.buildP = [[10, 20, 0]]
    function.rebuildPoints()
    process.assert_called_once_with()
    assert function.app.buildPoint.buildP == [[10, 20, 0]]
    assert function.lastGenerator == "none"


def test_processPoints_deletesThenSortsAndRedraws(function, signals):
    steps = []
    with (
        mock.patch.object(function, "autoDeletePoints", side_effect=lambda: steps.append("delete")),
        mock.patch.object(function, "autoSortPoints", side_effect=lambda: steps.append("sort")),
    ):
        function.processPoints()
    assert steps == ["delete", "sort"]
    signals.redrawHemisphere.emit.assert_called_once_with()
    signals.drawBuildPoints.emit.assert_called_once_with()


@pytest.mark.parametrize("isOnline", [True, False])
def test_setupDsoGui_followsOnlineMode(function, isOnline):
    widgets = [
        function.ui.generateQuery,
        function.ui.generateRa,
        function.ui.generateDec,
        function.ui.generateQueryText,
        function.ui.generateRaText,
        function.ui.generateDecText,
    ]
    for widget in widgets:
        widget.setEnabled(not isOnline)
    function.app.isOnline = isOnline
    function.app.signals.system.onlineModeChanged.emit()
    assert [widget.isEnabled() for widget in widgets] == [isOnline] * 6


@pytest.fixture
def queryObject(function):
    function.app.isOnline = True
    function.simbadRa = Angle(degrees=10)
    function.simbadDec = Angle(degrees=20)
    function.ui.generateRa.setText("10")
    function.ui.generateDec.setText("20")
    function.ui.generateQuery.setText(" m31 ")
    with mock.patch.object(Simbad, "query_object", return_value=None) as query:
        yield query


def test_querySimbad_keepsTargetIfOffline(function, message, queryObject):
    function.app.isOnline = False
    function.querySimbad()
    queryObject.assert_not_called()
    message.assert_called_once_with(2, "Model", "Buildpoints", "MW4 is offline")
    assert function.ui.generateRa.text() == "10"
    assert function.simbadRa.degrees == pytest.approx(10)


@pytest.mark.parametrize("query", ["", "  "])
def test_querySimbad_resetsTargetWithoutQuery(function, message, queryObject, query):
    oldRa, oldDec = function.simbadRa, function.simbadDec
    function.ui.generateQuery.setText(query)
    function.querySimbad()
    queryObject.assert_not_called()
    message.assert_called_once_with(2, "Model", "Buildpoints", "No query data given")
    assert function.ui.generateRa.text() == ""
    assert function.ui.generateDec.text() == ""
    assert function.simbadRa is not oldRa
    assert function.simbadDec is not oldDec


def test_querySimbad_showsErrorForUnknownObject(function, message, queryObject):
    function.querySimbad()
    queryObject.assert_called_once_with("m31")
    message.assert_called_once_with(2, "Model", "Buildpoints", mock.ANY)
    assert message.call_args.args[3].endswith("response from SIMBAD for m31")
    assert function.ui.generateRa.text() == ""
    assert function.ui.generateDec.text() == ""


def test_querySimbad_reportsServiceFailure(function, message, queryObject):
    queryObject.side_effect = DALServiceError("Connection failed")

    function.querySimbad()

    queryObject.assert_called_once_with("m31")
    message.assert_called_once_with(
        2, "Model", "Buildpoints", "SIMBAD service unavailable: Connection failed"
    )
    assert function.simbadRa is None
    assert function.simbadDec is None
    assert function.ui.generateRa.text() == ""
    assert function.ui.generateDec.text() == ""


def test_querySimbad_propagatesUnexpectedErrors(function, queryObject):
    queryObject.side_effect = ValueError("Invalid response")

    with pytest.raises(ValueError, match="Invalid response"):
        function.querySimbad()


def test_querySimbad_storesAndShowsCoordinates(function, message, queryObject):
    queryObject.return_value = {"ra": 1.0, "dec": 2.5}
    function.ui.generateQuery.editingFinished.emit()
    queryObject.assert_called_once_with("m31")
    message.assert_not_called()
    assert function.simbadRa.degrees == pytest.approx(1.0)
    assert function.simbadDec.degrees == pytest.approx(2.5)
    assert function.ui.generateRa.text() == "1.000000"
    assert function.ui.generateDec.text() == "2.500000"
