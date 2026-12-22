# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import mw4.logic.controllers.model.modelRun
import pytest
from dataclasses import replace
from mw4.logic.controllers.model.buildpoints import BuildPoint
from mw4.logic.controllers.model.modelRun import ModelData
from mw4.logic.controllers.model.modelTypes import (
    ModelPoint,
    ModelRunConfig,
    ModelTiming,
    MountValues,
    PointStatus,
    SolveValues,
)
from pathlib import Path
from skyfield.api import Angle, load
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    function = ModelData(makeApp())
    yield function


@pytest.fixture(autouse=True)
def resetState(function):
    function.cancelBatch = False
    function.pauseBatch = False
    function.endBatch = False
    function.passActive = False
    function.modelBuildData = {}
    function.modelRunList = []
    function.modelRunKey = ""
    function.retries = 0
    function.config = replace(function.config, numberRetries=0)
    function.config = replace(function.config, waitTimeExposure=0)
    yield
    function.timerExposure.stop()
    function.passActive = False


def buildRunData(keys: list[str], *status: PointStatus) -> dict[str, ModelPoint]:
    states = status or [PointStatus.OPEN] * len(keys)
    return {
        key: ModelPoint(imagePath=Path(f"{key}.fits"), countSequence=i, status=state)
        for i, (key, state) in enumerate(zip(keys, states, strict=True))
    }


def solveResult(key: str, success: bool = True, message: str = "Ok") -> dict:
    result = {"success": success, "imagePath": Path(f"{key}.fits"), "message": message}
    return result | vars(SOLUTION) if success else result


SOLUTION = SolveValues(
    raJ2000S=Angle(hours=1),
    decJ2000S=Angle(degrees=2),
    raJNowS=Angle(hours=8.42882),
    decJNowS=Angle(degrees=64.3246),
    errorRA_S=Angle(degrees=0),
    errorDEC_S=Angle(degrees=0),
    errorRMS_S=1,
    angleS=Angle(degrees=0),
    scaleS=1,
    mirroredS=False,
)
MOUNT = MountValues(
    raJNowM=Angle(hours=8.427692953132278),
    decJNowM=Angle(degrees=64.32841185357267),
    angularPosRA=Angle(degrees=0),
    angularPosDEC=Angle(degrees=0),
    siderealTime=Angle(hours=12.5),
    julianDate=load.timescale(builtin=True).tt_jd(2460000),
    pierside="W",
)


def test_setupAndResetSignals(function):
    function.config = replace(function.config, modelTiming=ModelTiming.PROGRESSIVE)
    exposed = function.app.dReg.camera.signals.exposed
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setupSignals()
        try:
            exposed.emit(Path("test.fits"))
            assert mockSlew.emit.call_count == 1
        finally:
            function.resetSignals()
        exposed.emit(Path("test.fits"))
        assert mockSlew.emit.call_count == 1
    function.config = replace(function.config, modelTiming=ModelTiming.CONSERVATIVE)


def test_startSlew_isQueued(function, qtbot):
    function.cancelBatch = True
    function.modelRunIterator = iter(["im-00"])
    function.startSlew.emit()
    assert function.modelRunKey == ""
    qtbot.waitUntil(lambda: function.modelRunKey == "im-00", timeout=1000)
    function.cancelBatch = False


def test_setImageExposed(function):
    function.config = replace(function.config, modelTiming=ModelTiming.PROGRESSIVE)
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setImageExposed(Path("image.xisf"))
        mockSlew.emit.assert_called_once()


def test_setImageDownloaded(function):
    function.config = replace(function.config, modelTiming=ModelTiming.NORMAL)
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setImageDownloaded(Path("image.xisf"))
        mockSlew.emit.assert_called_once()


def test_setImageSaved(function):
    function.config = replace(function.config, modelTiming=ModelTiming.CONSERVATIVE)
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setImageSaved(Path("image.xisf"))
        mockSlew.emit.assert_called_once()


def test_startExposureAfterSlew_variantA(function):
    function.mountSlewed = True
    function.domeSlewed = True
    function.slewPending = True
    with mock.patch.object(function, "startNewImageExposure") as mockExpose:
        function.startExposureAfterSlew()
        mockExpose.assert_called_once_with()
        assert not function.slewPending
        function.startExposureAfterSlew()
        mockExpose.assert_called_once_with()


def test_setMountSlewed_variantA(function):
    function.mountSlewed = False
    function.domeSlewed = False
    function.app.dReg.d["dome"].stat = True
    with mock.patch.object(function, "startExposureAfterSlew"):
        function.setMountSlewed()
        assert function.mountSlewed
        assert not function.domeSlewed


def test_setMountSlewed_variantB(function):
    function.domeSlewed = False
    function.mountSlewed = False
    function.app.dReg.d["dome"].stat = False
    with mock.patch.object(function, "startExposureAfterSlew"):
        function.setMountSlewed()
        assert function.mountSlewed
        assert function.domeSlewed


def test_setDomeSlewed_variantA(function):
    function.domeSlewed = False
    with mock.patch.object(function, "startExposureAfterSlew"):
        function.setDomeSlewed()
        assert function.domeSlewed


def test_startNewSlew_variantA(function):
    function.domeSlewed = True
    function.mountSlewed = True
    function.cancelBatch = False
    function.endBatch = False
    function.modelRunKey = "im-02"
    function.modelRunIterator = iter([])
    function.modelBuildData = buildRunData(["im-00", "im-01", "im-02"])
    function.startNewSlew()
    assert function.mountSlewed
    assert function.domeSlewed
    assert function.modelRunKey == ""


def test_startNewSlew_variantC(function):
    function.domeSlewed = True
    function.mountSlewed = True
    function.cancelBatch = False
    function.endBatch = False
    function.modelRunIterator = iter(["im-00", "im-01", "im-02"])
    function.modelBuildData = buildRunData(["im-00", "im-01", "im-02"])

    with (
        mock.patch.object(
            function.app.dReg.d["mount"].instance.obsSite,
            "setTargetAltAz",
            return_value=False,
        ),
        mock.patch.object(function, "startSlew") as mockSlew,
    ):
        function.startNewSlew()
        assert not function.mountSlewed
        assert not function.domeSlewed
        mockSlew.emit.assert_called_once_with()
    assert function.modelBuildData["im-00"].status is PointStatus.UNREACHABLE


def test_startNewSlew_variantD(function):
    function.domeSlewed = True
    function.mountSlewed = True
    function.cancelBatch = False
    function.endBatch = False
    function.app.dReg.d["dome"].stat = True
    function.modelRunIterator = iter(["im-00", "im-01", "im-02"])
    function.modelBuildData = buildRunData(["im-00", "im-01", "im-02"])

    with (
        mock.patch.object(
            function.app.dReg.d["mount"].instance.obsSite,
            "setTargetAltAz",
            return_value=True,
        ),
        mock.patch.object(function.app.dReg.d["dome"].instance, "slewDome"),
        mock.patch.object(function.app.dReg.d["mount"].instance.obsSite, "startSlewing"),
    ):
        function.startNewSlew()
        assert not function.mountSlewed
        assert not function.domeSlewed
        assert function.slewPending


def test_loadFromFiles_variantA(function):
    with (
        mock.patch.object(
            mw4.logic.controllers.model.modelRun,
            "loadModelsFromFile",
            return_value=(buildRunData(["point-000"]), "Loaded"),
        ),
        mock.patch.object(function, "buildProgModel") as mockBuild,
    ):
        message = function.loadFromFiles([Path("test.model")])
    assert message == "Loaded"
    assert list(function.modelBuildData) == ["point-000"]
    mockBuild.assert_called_once()


def test_buildProgModel_solvedPoint(function):
    function.modelBuildData = buildRunData(["im-00", "im-01"], *[PointStatus.SOLVED] * 2)
    for point in function.modelBuildData.values():
        point.mount = MOUNT
        point.solution = SOLUTION
    function.buildProgModel()
    assert len(function.modelProgData) == 2
    star = function.modelProgData[0]
    assert star.sCoord.dec.degrees == 64.3246
    assert star.mCoord.ra.hours == 8.427692953132278
    assert star.pierside == "W"


@pytest.mark.parametrize(
    "status, solution", [(PointStatus.FAILED, SOLUTION), (PointStatus.SOLVED, None)]
)
def test_buildProgModel_skipsUnusablePoint(function, status, solution):
    function.modelBuildData = buildRunData(["im-00"], status)
    function.modelBuildData["im-00"].mount = MOUNT
    function.modelBuildData["im-00"].solution = solution
    function.buildProgModel()
    assert function.modelProgData == []


def test_addMountDataToModelBuildData(function):
    function.modelRunKey = "im-00"
    function.modelBuildData = buildRunData(["im-00"])
    function.addMountDataToModelBuildData()
    mount = function.modelBuildData["im-00"].mount
    assert mount.raJNowM is function.app.dReg.mount.instance.obsSite.raJNow
    assert mount.raJ2000M is not None


def test_startNewImageExposure_variantA(function):
    function.cancelBatch = True
    function.startNewImageExposure()
    assert not function.timerExposure.isActive()


def test_startNewImageExposure_variantB(function):
    function.config = replace(function.config, waitTimeExposure=2)
    function.startNewImageExposure()
    assert function.timerExposure.isActive()
    assert function.timerExposure.interval() == 2000


def test_checkPauseAndExpose_variantA(function):
    function.endBatch = True
    with mock.patch.object(function, "exposeImage") as mockExpose:
        function.checkPauseAndExpose()
    mockExpose.assert_not_called()
    assert not function.timerExposure.isActive()


def test_checkPauseAndExpose_variantB(function):
    function.pauseBatch = True
    with mock.patch.object(function, "exposeImage") as mockExpose:
        function.checkPauseAndExpose()
    mockExpose.assert_not_called()
    assert function.timerExposure.isActive()
    assert function.timerExposure.interval() == function.PAUSE_POLL_MS


def test_checkPauseAndExpose_variantC(function):
    with mock.patch.object(function, "exposeImage") as mockExpose:
        function.checkPauseAndExpose()
    mockExpose.assert_called_once()


def test_startNewImageExposure_timerExposes(function, qtbot):
    with mock.patch.object(function, "exposeImage") as mockExpose:
        function.startNewImageExposure()
        qtbot.waitUntil(lambda: mockExpose.called, timeout=1000)


def test_exposeImage_variantA(function):
    function.modelBuildData = buildRunData(["im-00"])
    function.modelRunKey = "im-00"
    with (
        mock.patch.object(function, "addMountDataToModelBuildData"),
        mock.patch.object(function.app.dReg.d["camera"].instance, "expose") as mockExpose,
    ):
        function.exposeImage()
    mockExpose.assert_called_once()


def test_startNewPlateSolve_variantA(function):
    with mock.patch.object(function.app.dReg.plateSolve.instance, "solve"):
        function.startNewPlateSolve(Path("image-000.fits"))


def test_sendModelProgress(function):
    function.modelBuildData = buildRunData(
        ["im-00", "im-01", "im-02", "im-03"],
        PointStatus.SOLVED,
        PointStatus.FAILED,
        PointStatus.UNREACHABLE,
        PointStatus.OPEN,
    )
    with mock.patch.object(function, "progress") as mockProgress:
        function.sendModelProgress()
    data = mockProgress.emit.call_args.args[0]
    assert (data["count"], data["number"], data["modelPercent"]) == (3, 4, 75)


@pytest.mark.parametrize(
    "success, status, marker",
    [
        (True, PointStatus.SOLVED, BuildPoint.SOLVED),
        (False, PointStatus.FAILED, BuildPoint.FAILED),
    ],
)
def test_collectPlateSolveResult(function, success, status, marker):
    function.modelBuildData = buildRunData(["im-00"])
    with (
        mock.patch.object(function, "sendModelProgress"),
        mock.patch.object(function, "pointStatus") as mockStatus,
        mock.patch.object(function, "pointMarkersChanged") as mockMarkers,
        mock.patch.object(function, "statusSolve") as mockSolve,
    ):
        function.collectPlateSolveResult(solveResult("im-00", success=success))
    point = function.modelBuildData["im-00"]
    assert point.status is status
    mockStatus.emit.assert_called_once_with(0, marker)
    mockMarkers.emit.assert_called_once_with()
    mockSolve.emit.assert_called_once_with(point)


def test_prepareModelBuildData_variantA(function):
    function.modelInputData = [(5, 0, True), (20, 1, True)]
    function.app.dReg.d["mount"].instance.setting.horizonLimitLow = 10
    function.app.dReg.d["mount"].instance.setting.horizonLimitHigh = 90

    with (
        mock.patch.object(function, "sendModelProgress"),
        mock.patch.object(function, "pointStatus") as mockStatus,
    ):
        function.prepareModelBuildData()
        assert mockStatus.emit.call_args_list == [
            mock.call(0, BuildPoint.UNPROCESSED),
            mock.call(1, BuildPoint.UNPROCESSED),
        ]
        assert len(function.modelBuildData) == 2
        assert function.modelBuildData["image-000"].altitude.degrees == 5
        assert function.modelBuildData["image-000"].azimuth.degrees == 0


@pytest.mark.parametrize(
    "status, needed",
    [
        (PointStatus.SOLVED, False),
        (PointStatus.UNREACHABLE, False),
        (PointStatus.FAILED, True),
    ],
)
def test_checkRetryNeeded(function, status, needed):
    function.modelBuildData = buildRunData(["im-00", "im-01"], PointStatus.SOLVED, status)
    function.modelRunList = list(function.modelBuildData)
    assert function.checkRetryNeeded() is needed


@pytest.mark.parametrize(
    "status, finished", [(PointStatus.FAILED, True), (PointStatus.OPEN, False)]
)
def test_checkModelFinished(function, status, finished):
    function.modelBuildData = buildRunData(["im-00", "im-01"], PointStatus.SOLVED, status)
    function.modelRunList = list(function.modelBuildData)
    assert function.checkModelFinished() is finished


@pytest.mark.parametrize("reverse, expected", [(False, ["a", "b"]), (True, ["b", "a"])])
def test_generateRunIterator(function, reverse, expected):
    function.config = replace(function.config, retriesReverse=reverse)
    function.retries = 1
    function.modelBuildData = buildRunData(
        ["a", "b", "c", "d"],
        PointStatus.OPEN,
        PointStatus.FAILED,
        PointStatus.SOLVED,
        PointStatus.UNREACHABLE,
    )
    function.modelRunList = list(function.modelBuildData)
    function.generateRunIterator()
    assert list(function.modelRunIterator) == expected


def test_collectPlateSolveResult_finishesPass(function, qtbot):
    function.modelBuildData = buildRunData(["im-00"])
    function.modelRunList = ["im-00"]
    function.passActive = True
    with (
        mock.patch.object(function, "sendModelProgress"),
        mock.patch.object(function, "finishModel") as mockFinish,
    ):
        function.collectPlateSolveResult(solveResult("im-00"))
        mockFinish.assert_not_called()
        qtbot.waitUntil(lambda: mockFinish.called, timeout=1000)
    assert not function.passActive


def test_startPass_variantA(function):
    function.retries = 1
    function.cancelBatch = True
    retrySlot = mock.MagicMock()
    function.statusRetry.connect(retrySlot)
    try:
        with (
            mock.patch.object(function, "finishModel") as mockFinish,
            mock.patch.object(function, "generateRunIterator") as mockGen,
        ):
            function.startPass()
    finally:
        function.statusRetry.disconnect(retrySlot)
    retrySlot.assert_not_called()
    mockFinish.assert_called_once()
    mockGen.assert_not_called()


def test_startPass_retrySignal(function):
    function.retries = 1
    function.modelBuildData = buildRunData(["im-00"])
    function.modelRunList = ["im-00"]
    retrySlot = mock.MagicMock()
    function.statusRetry.connect(retrySlot)
    try:
        with mock.patch.object(function, "startSlew"):
            function.startPass()
    finally:
        function.statusRetry.disconnect(retrySlot)
    retrySlot.assert_called_once_with(1)


def test_startPass_variantB(function, qtbot):
    function.modelBuildData = buildRunData(["im-00"])
    function.modelRunList = []
    with (
        mock.patch.object(function, "startSlew") as mockSlew,
        mock.patch.object(function, "finishModel") as mockFinish,
    ):
        function.startPass()
        assert function.passActive
        qtbot.waitUntil(lambda: mockFinish.called, timeout=1000)
    mockSlew.emit.assert_not_called()


def test_startPass_variantC(function):
    function.modelBuildData = buildRunData(["im-00", "im-01"])
    function.modelBuildData["im-00"].status = PointStatus.FAILED
    function.modelRunList = ["im-00", "im-01"]
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.startPass()
    mockSlew.emit.assert_called_once()
    assert function.passActive
    assert function.modelBuildData["im-00"].status is PointStatus.OPEN


def test_finishPass_variantA(function):
    function.passActive = False
    with mock.patch.object(function, "finishModel") as mockFinish:
        function.finishPass()
    mockFinish.assert_not_called()


def test_finishPass_variantB(function):
    function.passActive = True
    function.config = replace(function.config, numberRetries=2)
    with (
        mock.patch.object(function, "checkRetryNeeded", return_value=True),
        mock.patch.object(function, "startPass") as mockStart,
        mock.patch.object(function, "finishModel") as mockFinish,
    ):
        function.finishPass()
    assert function.retries == 1
    mockStart.assert_called_once()
    mockFinish.assert_not_called()


def test_finishPass_variantC(function):
    function.passActive = True
    function.config = replace(function.config, numberRetries=2)
    function.retries = 2
    with (
        mock.patch.object(function, "checkRetryNeeded", return_value=True),
        mock.patch.object(function, "startPass") as mockStart,
        mock.patch.object(function, "finishModel") as mockFinish,
    ):
        function.finishPass()
    mockStart.assert_not_called()
    mockFinish.assert_called_once()


def test_finishPass_variantD(function):
    function.passActive = True
    function.config = replace(function.config, numberRetries=2)
    function.endBatch = True
    with (
        mock.patch.object(function, "checkRetryNeeded", return_value=True),
        mock.patch.object(function, "startPass") as mockStart,
        mock.patch.object(function, "finishModel") as mockFinish,
    ):
        function.finishPass()
    mockStart.assert_not_called()
    mockFinish.assert_called_once()


def test_finishPass_variantE(function):
    function.passActive = True
    function.config = replace(function.config, numberRetries=2)
    with (
        mock.patch.object(function, "checkRetryNeeded", return_value=False),
        mock.patch.object(function, "startPass") as mockStart,
        mock.patch.object(function, "finishModel") as mockFinish,
    ):
        function.finishPass()
    mockStart.assert_not_called()
    mockFinish.assert_called_once()


def test_finishModel_variantA(function, qtbot):
    function.cancelBatch = True
    function.timerExposure.start(10000)
    with (
        mock.patch.object(function, "resetSignals") as mockReset,
        mock.patch.object(function, "buildProgModel") as mockBuild,
        qtbot.waitSignal(function.finished) as blocker,
    ):
        function.finishModel()
    assert blocker.args == [True]
    assert not function.timerExposure.isActive()
    mockReset.assert_called_once()
    mockBuild.assert_not_called()


def test_finishModel_variantB(function, qtbot):
    def build():
        function.modelProgData = [1, 2]

    with (
        mock.patch.object(function, "resetSignals"),
        mock.patch.object(function, "buildProgModel", side_effect=build),
        qtbot.waitSignal(function.finished) as blocker,
    ):
        function.finishModel()
    assert blocker.args == [False]
    assert function.modelProgData == []


def test_finishModel_variantC(function, qtbot):
    def build():
        function.modelProgData = [1, 2, 3]

    with (
        mock.patch.object(function, "resetSignals"),
        mock.patch.object(function, "buildProgModel", side_effect=build),
        qtbot.waitSignal(function.finished) as blocker,
    ):
        function.finishModel()
    assert blocker.args == [False]
    assert function.modelProgData == [1, 2, 3]


def test_stopRun_variantA(function):
    function.timerExposure.start(10000)
    with mock.patch.object(function, "finishPass") as mockFinish:
        function.stopRun()
    assert not function.timerExposure.isActive()
    mockFinish.assert_not_called()


def test_stopRun_variantB(function, qtbot):
    function.passActive = True
    with mock.patch.object(function, "finishModel") as mockFinish:
        function.stopRun()
        mockFinish.assert_not_called()
        qtbot.waitUntil(lambda: mockFinish.called, timeout=1000)


def test_cancelRun(function):
    with mock.patch.object(function, "stopRun") as mockStop:
        function.cancelRun()
    assert function.cancelBatch
    mockStop.assert_called_once()


def test_endRun(function):
    with mock.patch.object(function, "stopRun") as mockStop:
        function.endRun()
    assert function.endBatch
    mockStop.assert_called_once()


def test_runModel_cancelBeforeStart(function, qtbot):
    function.modelInputData = [(10, 0), (20, 90), (30, 180)]
    function.cancelBatch = True
    with (
        mock.patch.object(function, "startSlew") as mockSlew,
        qtbot.waitSignal(function.finished, timeout=1000) as blocker,
    ):
        function.runModel(ModelRunConfig(numberRetries=function.config.numberRetries))
    assert blocker.args == [True]
    mockSlew.emit.assert_not_called()


def test_resetBatchFlags(function):
    function.cancelBatch = function.endBatch = function.pauseBatch = True
    function.passActive = True
    function.resetBatchFlags()
    assert not any(
        [function.cancelBatch, function.endBatch, function.pauseBatch, function.passActive]
    )


def test_runModel_variantA(function, qtbot):
    function.modelInputData = []
    with (
        mock.patch.object(function, "startPass") as mockStart,
        qtbot.waitSignal(function.finished) as blocker,
    ):
        function.runModel(ModelRunConfig(numberRetries=function.config.numberRetries))
    assert blocker.args == [False]
    mockStart.assert_not_called()


def test_runModel_variantB(function):
    function.modelInputData = [(0, 0, True)]
    with (
        mock.patch.object(function, "setupSignals") as mockSetup,
        mock.patch.object(function, "prepareModelBuildData"),
        mock.patch.object(function, "startPass") as mockStart,
    ):
        function.runModel(ModelRunConfig(numberRetries=function.config.numberRetries))
    mockSetup.assert_called_once()
    mockStart.assert_called_once()


def test_runModel_flowWithRetry(function, qtbot):
    keys = ["image-000", "image-001", "image-002"]
    function.config = replace(function.config, numberRetries=1)
    passes = []

    def prepare():
        function.modelBuildData = buildRunData(keys)
        function.modelRunList = list(keys)

    def slew():
        passes.append(list(function.modelRunList))
        for key in function.modelRunList:
            success = len(passes) > 1 or key != "image-001"
            function.collectPlateSolveResult(solveResult(key, success=success))

    function.modelInputData = [(10, 0), (20, 90), (30, 180)]
    with (
        mock.patch.object(function, "setupSignals"),
        mock.patch.object(function, "resetSignals"),
        mock.patch.object(function, "prepareModelBuildData", side_effect=prepare),
        mock.patch.object(function, "startSlew") as mockSlew,
        mock.patch.object(function, "sendModelProgress"),
        mock.patch.object(function, "buildProgModel"),
        qtbot.waitSignal(function.finished, timeout=2000) as blocker,
    ):
        mockSlew.emit.side_effect = slew
        function.runModel(ModelRunConfig(numberRetries=function.config.numberRetries))
    assert blocker.args == [False]
    assert passes == [keys, ["image-001"]]
    assert all(function.modelBuildData[key].status is PointStatus.SOLVED for key in keys)
    assert function.retries == 1


def test_setImageExposed_otherTiming(function):
    function.config = replace(function.config, modelTiming=ModelTiming.NORMAL)
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setImageExposed(Path("image.xisf"))
        mockSlew.emit.assert_not_called()


def test_setImageDownloaded_otherTiming(function):
    function.config = replace(function.config, modelTiming=ModelTiming.PROGRESSIVE)
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setImageDownloaded(Path("image.xisf"))
        mockSlew.emit.assert_not_called()


def test_setImageSaved_otherTiming(function):
    function.config = replace(function.config, modelTiming=ModelTiming.PROGRESSIVE)
    with mock.patch.object(function, "startSlew") as mockSlew:
        function.setImageSaved(Path("image.xisf"))
        mockSlew.emit.assert_not_called()


def test_startNewSlew_noDome(function):
    function.cancelBatch = False
    function.endBatch = False
    function.app.dReg.d["dome"].stat = False
    function.modelRunIterator = iter(["im-00"])
    function.modelBuildData = buildRunData(["im-00"])
    with (
        mock.patch.object(
            function.app.dReg.d["mount"].instance.obsSite,
            "setTargetAltAz",
            return_value=True,
        ),
        mock.patch.object(function.app.dReg.d["dome"].instance, "slewDome") as mockDome,
        mock.patch.object(function.app.dReg.d["mount"].instance.obsSite, "startSlewing"),
    ):
        function.startNewSlew()
        mockDome.assert_not_called()
        assert function.slewPending
