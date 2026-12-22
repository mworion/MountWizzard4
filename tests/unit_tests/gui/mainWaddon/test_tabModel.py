# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import mw4.gui.mainWaddon
import mw4.gui.mainWaddon.tabModel
import pytest
from mw4.base.operationStatus import OperationStatus
from mw4.gui.mainWaddon.tabModel import Model
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.nativeQt.qtMessageDialog import MWMessageDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from mw4.logic.controllers.model.modelRun import ModelData
from mw4.logic.controllers.model.modelTypes import (
    ModelPoint,
    ModelRunConfig,
    ModelTiming,
    SolveValues,
)
from pathlib import Path
from skyfield.api import Angle
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.ui.plateSolveDevice = mock.MagicMock()
    mainW.ui.plateSolveDevice.currentText.return_value = "Astrometry.net"
    window = Model(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


def test_initConfig_restoresConfiguredValues(function):
    function.app.config["WindowMain"] = {
        "retriesReverse": True,
        "parkMountAfterModel": True,
        "numberBuildRetries": 3,
        "progressiveTiming": True,
        "normalTiming": False,
        "conservativeTiming": False,
        "waitTimeFlip": 12,
        "waitTimeExposure": 8,
    }
    function.initConfig()
    assert function.ui.retriesReverse.isChecked()
    assert function.ui.parkMountAfterModel.isChecked()
    assert function.ui.numberBuildRetries.value() == 3
    assert function.ui.progressiveTiming.isChecked()
    assert not function.ui.normalTiming.isChecked()
    assert not function.ui.conservativeTiming.isChecked()
    assert function.ui.waitTimeMountFlip.value() == 12
    assert function.ui.waitTimeExposure.value() == 8


def test_storeConfig_persistsWidgetValues(function):
    function.app.config["WindowMain"] = {}
    function.ui.retriesReverse.setChecked(True)
    function.ui.parkMountAfterModel.setChecked(True)
    function.ui.numberBuildRetries.setValue(3)
    function.ui.progressiveTiming.setChecked(True)
    function.ui.normalTiming.setChecked(False)
    function.ui.conservativeTiming.setChecked(False)
    function.ui.waitTimeMountFlip.setValue(12)
    function.ui.waitTimeExposure.setValue(8)
    function.storeConfig()
    assert function.app.config["WindowMain"] == {
        "retriesReverse": True,
        "parkMountAfterModel": True,
        "numberBuildRetries": 3,
        "progressiveTiming": True,
        "normalTiming": False,
        "conservativeTiming": False,
        "waitTimeFlip": 12,
        "waitTimeExposure": 8,
    }


def test_setupIcons_assignsExpectedActions(function):
    with mock.patch.object(function.mainW, "wIcon") as wIcon:
        function.setupIcons()
    assert wIcon.call_args_list == [
        mock.call(function.ui.cancelModel, "cross-circle"),
        mock.call(function.ui.runModel, "start"),
        mock.call(function.ui.pauseModel, "pause"),
        mock.call(function.ui.endModel, "stop_m"),
        mock.call(function.ui.dataModel, "choose"),
    ]


def test_setWaitTimeFlip_updatesMountSetting(function):
    function.ui.waitTimeMountFlip.setValue(14)
    function.setWaitTimeFlip()
    assert function.app.dReg.mount.instance.waitTimeFlip == 14


def test_cancelBatch_setsCancellationFlag(function):
    function.modelData = ModelData(function.app)
    function.cancelBatch()
    assert function.modelData.cancelBatch


def test_shutdown_idle(function):
    function.app.statusOperationRunning = OperationStatus.IDLE
    with mock.patch.object(function, "cancelBatch") as cancel:
        function.shutdown()
    cancel.assert_not_called()


def test_shutdown_modelRunning(function):
    function.app.statusOperationRunning = OperationStatus.MODEL_BATCH
    with mock.patch.object(function, "cancelBatch") as cancel:
        function.shutdown()
    cancel.assert_called_once_with()
    function.app.statusOperationRunning = OperationStatus.IDLE


def test_pauseBatch_togglesPauseFlagAndStyle(function, makeApp):
    function.modelData = ModelData(makeApp())
    with mock.patch.object(mw4.gui.mainWaddon.tabModel, "changeStyleDynamic") as changeStyle:
        function.pauseBatch()
    assert function.modelData.pauseBatch
    changeStyle.assert_called_once_with(function.ui.pauseModel, "pause", True)
    function.pauseBatch()
    assert not function.modelData.pauseBatch


def test_endBatch_setsEndFlag(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.endBatch()
    assert function.modelData.endBatch


@pytest.mark.parametrize(
    ("status", "expectedEnabled"),
    [
        (OperationStatus.MODEL_BATCH, (True, False, True, True, True, False)),
        (OperationStatus.MODEL_FILE, (False, True, False, False, False, False)),
        (OperationStatus.MODEL_SYNC, (False, False, False, False, False, False)),
        (OperationStatus.IDLE, (True, True, True, True, True, True)),
        (4, (True, True, True, True, True, True)),
    ],
)
def test_setModelOperationMode_updatesControlsForStatus(function, status, expectedEnabled):
    controls = (
        function.ui.runModelGroup,
        function.ui.dataModel,
        function.ui.cancelModel,
        function.ui.endModel,
        function.ui.pauseModel,
        function.ui.runModel,
    )
    for control in controls:
        control.setEnabled(True)
    function.setModelOperationMode(status)
    assert tuple(control.isEnabled() for control in controls) == expectedEnabled


def test_getSaveMeta_returnsMountAndProfileMetadata(function):
    meta = function.getSaveMeta()
    assert meta == {
        "version": str(function.app.__version__),
        "profile": function.ui.profileName.text(),
        "firmware": function.app.dReg.mount.instance.firmware.vString,
        "latitude": function.app.dReg.mount.instance.obsSite.location.latitude.degrees,
    }


def test_setPointStatus_forwardsStatusToBuildPoints(function):
    with mock.patch.object(function.app.buildPoint, "setStatusBuildP") as mockStatus:
        function.setPointStatus(2, 1)
    mockStatus.assert_called_once_with(2, 1)


def test_pointStatusSignal_updatesBuildPointStatus(function):
    tab = Model(function.mainW)
    with mock.patch.object(tab.app.buildPoint, "setStatusBuildP") as mockStatus:
        tab.modelData.pointStatus.emit(1, 2)
    mockStatus.assert_called_once_with(1, 2)


def test_pointMarkersSignal_updatesHemisphereMarkers(function, qtbot):
    tab = Model(function.mainW)
    with qtbot.waitSignal(tab.app.signals.hemisphere.updatePointMarker, timeout=1000):
        tab.modelData.pointMarkersChanged.emit()


def test_programModelToMountFinish_savesConsistentModel(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.app.mount.signals.getModelDone.connect(function.programModelToMountFinish)
    with (
        mock.patch.object(mw4.gui.mainWaddon.tabModel, "buildSaveData", return_value=[{"a": 1}]),
        mock.patch.object(mw4.gui.mainWaddon.tabModel, "saveModelFile") as mockSave,
        mock.patch.object(function.app.mount.model, "storeName") as storeName,
    ):
        function.programModelToMountFinish()
    mockSave.assert_called_once_with(function.app.mwGlob["modelDir"] / "Test.model", [{"a": 1}])
    assert not function.modelDoneConnected
    storeName.assert_called_once_with("actual")


def test_programModelToMountFinish_reportsInconsistentModel(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.app.mount.signals.getModelDone.connect(function.programModelToMountFinish)
    with (
        mock.patch.object(mw4.gui.mainWaddon.tabModel, "buildSaveData", return_value=None),
        mock.patch.object(mw4.gui.mainWaddon.tabModel, "saveModelFile") as mockSave,
        mock.patch.object(function, "msg") as mockMsg,
    ):
        function.programModelToMountFinish()
    mockSave.assert_not_called()
    mockMsg.emit.assert_any_call(
        2,
        "Model",
        "Run error",
        "Model data inconsistent with mount model, model file not saved",
    )


def test_programModelToMount_rejectsMissingProgramData(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.modelData.modelProgData = []
    with (
        mock.patch.object(
            function.app.mount.model, "programModelFromStarList", return_value=False
        ) as program,
        mock.patch.object(function, "msg") as message,
    ):
        function.programModelToMount()
    program.assert_not_called()
    message.emit.assert_called_once_with(
        3, "Model", "Run error", "No sufficient model data available"
    )


def test_programModelToMount_reportsMountFailure(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.modelData.modelProgData = [1, 2, 3]
    with (
        mock.patch.object(
            function.app.mount.model, "programModelFromStarList", return_value=False
        ) as program,
        mock.patch.object(function, "msg") as message,
    ):
        function.programModelToMount()
    program.assert_called_once_with([1, 2, 3])
    message.emit.assert_called_once_with(3, "Model", "Run error", "Program      Failed - error")


def test_programModelToMount_connectsCompletionOnlyOnce(function, makeApp, qtbot):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"

    function.modelData.modelProgData = [1, 2, 3]
    with (
        mock.patch.object(function.app.mount.model, "programModelFromStarList", return_value=True),
        mock.patch.object(function.app.mount.model, "storeName"),
    ):
        function.modelDoneConnected = False
        with qtbot.waitSignal(function.app.signals.model.refreshModel, timeout=1000):
            function.programModelToMount()
        with qtbot.waitSignal(function.app.signals.model.refreshModel, timeout=1000):
            function.programModelToMount()
        assert function.modelDoneConnected
    function.app.mount.signals.getModelDone.disconnect(function.programModelToMountFinish)
    function.modelDoneConnected = False


def test_checkMountTimeSync_skipsPromptWhenSyncDisabled(function):
    function.app.dReg.mount.instance.config.syncTimeNone = True
    result = function.checkMountTimeSync()
    assert result


def test_checkMountTimeSync_acceptsConfirmation(function):
    function.app.dReg.mount.instance.config.syncTimeNone = False
    with mock.patch.object(MWMessageDialog, "question", return_value=1) as question:
        result = function.checkMountTimeSync()
    assert result
    question.assert_called_once()
    assert question.call_args.args[3] == ["Cancel", "Proceed"]


def test_checkMountTimeSync_rejectsConfirmation(function):
    function.app.dReg.mount.instance.config.syncTimeNone = False
    with mock.patch.object(MWMessageDialog, "question", return_value=0) as question:
        result = function.checkMountTimeSync()
    assert not result
    question.assert_called_once()


@pytest.mark.parametrize(
    ("numberPoints", "expected"),
    [(1, False), (2, False), (3, True), (99, True), (100, False)],
)
def test_checkModelRunConditions_enforcesPointCount(numberPoints, expected, function):
    function.app.buildPoint.buildP = [[0, 0, 1]] * numberPoints
    with mock.patch.object(function, "msg") as message:
        result = function.checkModelRunConditions()
    assert result is expected
    assert message.emit.called is not expected


def test_clearAlignAndBackup_stopsWhenMountCannotClear(function):
    continuation = mock.MagicMock()
    with mock.patch.object(function.app.mount.model, "clearModel", return_value=False):
        suc = function.clearAlignAndBackup(continuation)
    assert not suc
    continuation.assert_not_called()


def test_clearAlignAndBackup_schedulesContinuationAfterClear(function, qtbot):
    continuation = mock.MagicMock()
    with (
        mock.patch.object(function.app.mount.model, "clearModel", return_value=True),
        mock.patch.object(function, "CLEAR_WAIT_MS", 0),
        mock.patch.object(function, "backupAfterClear") as mockBackup,
    ):
        suc = function.clearAlignAndBackup(continuation)
        assert suc
        mockBackup.assert_not_called()
        qtbot.waitUntil(lambda: mockBackup.called, timeout=1000)
    mockBackup.assert_called_once_with(continuation)


def test_backupAfterClear_continuesAfterBackupFailure(function):
    continuation = mock.MagicMock()
    with (
        mock.patch.object(function.app.mount.model, "storeName", return_value=False),
        mock.patch.object(function, "msg") as mockMsg,
    ):
        function.backupAfterClear(continuation)
    continuation.assert_called_once()
    assert mockMsg.emit.call_args_list[-1][0][0] == 2


def test_backupAfterClear_continuesAfterSuccessfulBackup(function):
    continuation = mock.MagicMock()
    with (
        mock.patch.object(function.app.mount.model, "storeName", return_value=True),
        mock.patch.object(function, "msg") as mockMsg,
    ):
        function.backupAfterClear(continuation)
    continuation.assert_called_once()
    assert mockMsg.emit.call_count == 1


def test_setupFilenamesAndDirectories_createsTimestampedFolder(function, tmp_path, monkeypatch):
    monkeypatch.setitem(function.app.mwGlob, "imageDir", tmp_path)
    with mock.patch.object(
        function.app.dReg.mount.instance.obsSite.timeJD,
        "utc_strftime",
        return_value="2026-12-22-15-00-00",
    ):
        imageDir = function.setupFilenamesAndDirectories(prefix="m", postfix="build")
    assert imageDir == tmp_path / "m-2026-12-22-15-00-00-build"
    assert imageDir.is_dir()


def test_formatDuration_formatsHoursMinutesAndSeconds(function):
    assert function.formatDuration(0) == "00:00:00"
    assert function.formatDuration(3661.7) == "01:01:01"
    assert function.formatDuration(90000) == "25:00:00"


def test_showProgress_updatesTimeAndPointDisplays(function):
    function.showProgress(
        {
            "count": 10,
            "number": 20,
            "modelPercent": 50,
            "secondsElapsed": 65,
            "secondsEstimated": 3600,
        }
    )
    assert function.ui.timeElapsed.text() == "00:01:05"
    assert function.ui.timeEstimated.text() == "01:00:00"
    assert function.ui.modelProgress.value() == 50
    assert function.ui.numberPoints.text() == "10 / 20"


def test_showStatusExposure(function):
    status = ["test", 5, 1]
    with mock.patch.object(function, "msg") as message:
        function.showStatusExposure(status)
    message.emit.assert_called_once_with(0, "Model", "Expose", "test, ExpTime: 5s, Binning: 1 ")


def test_showStatusSlew(function):
    status = ["test", 5, 1]
    with mock.patch.object(function, "msg") as message:
        function.showStatusSlew(status)
    message.emit.assert_called_once_with(0, "Model", "Slew", "test, ALT: 5.00, AZ: 1.00")


def test_showStatusRetry(function):
    status = 3
    with mock.patch.object(function, "msg") as message:
        function.showStatusRetry(status)
    message.emit.assert_called_once_with(1, "Model", "Retry start", "Retry run # 03 for model run")


def test_showStatusSolve_reportsSolveFailure(function):
    with mock.patch.object(function, "msg") as mockMsg:
        function.showStatusSolve(ModelPoint(imagePath=Path("test.fits"), message="Error"))
    mockMsg.emit.assert_called_once_with(2, "Model", "Solve error", "test, Error")


def test_showStatusSolve_reportsSolvedCoordinates(function):
    solution = SolveValues(
        raJ2000S=Angle(hours=2.5),
        decJ2000S=Angle(degrees=1.5),
        raJNowS=Angle(hours=0),
        decJNowS=Angle(degrees=0),
        errorRA_S=Angle(degrees=0),
        errorDEC_S=Angle(degrees=0),
        errorRMS_S=1,
        angleS=Angle(degrees=2.5),
        scaleS=1.25,
        mirroredS=False,
    )
    with mock.patch.object(function, "msg") as mockMsg:
        function.showStatusSolve(ModelPoint(imagePath=Path("test.fits"), solution=solution))
    text = "test, RA: 2.500, DEC: 1.500, Error: 1.0, Scale: 1.25"
    mockMsg.emit.assert_called_once_with(0, "Model", "Solve result", text)


def test_setupModelInputData_copiesBuildPointsInOrder(function):
    function.modelData = ModelData(function.app)
    function.app.buildPoint.buildP = [[0, 0, 1], [0, 0, 1], [0, 0, 1]]
    function.setupModelInputData()
    assert function.modelData.modelInputData == function.app.buildPoint.buildP


def test_setupBatchData_buildsSelectedRunConfiguration(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.ui.numberBuildRetries.setValue(2)
    function.ui.retriesReverse.setChecked(True)
    function.ui.waitTimeExposure.setValue(3)
    function.ui.normalTiming.setChecked(True)
    with mock.patch.object(function, "setupFilenamesAndDirectories", return_value=Path("m-x")):
        config = function.setupBatchData()
    assert config.imageDir == Path("m-x")
    assert config.numberRetries == 2
    assert config.retriesReverse
    assert config.waitTimeExposure == 3
    assert config.modelTiming == ModelTiming.NORMAL
    assert function.modelData.modelName == "m-x"


@pytest.mark.parametrize(
    ("selected", "expected"),
    [
        ("progressiveTiming", ModelTiming.PROGRESSIVE),
        ("normalTiming", ModelTiming.NORMAL),
        ("conservativeTiming", ModelTiming.CONSERVATIVE),
    ],
)
def test_getModelTiming_returnsSelectedTiming(function, selected, expected):
    for name in ("progressiveTiming", "normalTiming", "conservativeTiming"):
        getattr(function.ui, name).setChecked(name == selected)
    assert function.getModelTiming() == expected


def test_runBatch_stopsWhenPointConditionsFail(function):
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=False),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runBatch()
    mockOp.emit.assert_not_called()


def test_runBatch_stopsWhenTimeSyncIsRejected(function):
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=True),
        mock.patch.object(function, "checkMountTimeSync", return_value=False),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runBatch()
    mockOp.emit.assert_not_called()


def test_runBatch_returnsToIdleWhenClearFails(function):
    function.modelData = ModelData(function.app)
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=True),
        mock.patch.object(function, "checkMountTimeSync", return_value=True),
        mock.patch.object(function, "clearAlignAndBackup", return_value=False),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runBatch()
    assert mockOp.emit.call_args_list[-1][0][0] == OperationStatus.IDLE


def test_runBatch_resetsFlagsAndSchedulesBatchStart(function):
    function.modelData = ModelData(function.app)
    function.modelData.cancelBatch = True
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=True),
        mock.patch.object(function, "checkMountTimeSync", return_value=True),
        mock.patch.object(function, "clearAlignAndBackup", return_value=True) as mockClear,
        mock.patch.object(function.modelData, "runModel") as mockRun,
    ):
        function.runBatch()
    assert not function.modelData.cancelBatch
    mockClear.assert_called_once_with(function.startBatch)
    mockRun.assert_not_called()


def test_runBatch_cancelDuringClearWait(function, qtbot):
    function.modelData = ModelData(function.app)
    function.app.buildPoint.buildP = [[10, 0, 1], [20, 90, 1], [30, 180, 1]]
    with (
        mock.patch.object(function, "checkMountTimeSync", return_value=True),
        mock.patch.object(function.app.mount.model, "clearModel", return_value=True),
        mock.patch.object(function.app.mount.model, "storeName", return_value=True),
        mock.patch.object(function, "CLEAR_WAIT_MS", 50),
        mock.patch.object(function, "setupBatchData"),
        mock.patch.object(function.app.buildPoint, "setStatusBuildPUnprocessed"),
        mock.patch.object(function.modelData, "startSlew") as mockSlew,
        mock.patch.object(function, "finishBatch") as mockFinish,
    ):
        function.modelData.finished.connect(function.finishBatch)
        function.runBatch()
        function.cancelBatch()
        qtbot.waitUntil(lambda: mockFinish.called, timeout=2000)
        function.modelData.finished.disconnect(function.finishBatch)
    mockSlew.emit.assert_not_called()
    mockFinish.assert_called_once_with(True)


def test_startBatch_preparesAndStartsModelRun(function):
    function.modelData = ModelData(function.app)
    config = ModelRunConfig()
    with (
        mock.patch.object(function, "setupBatchData", return_value=config) as setup,
        mock.patch.object(function, "setupModelInputData") as setupInput,
        mock.patch.object(function.modelData, "runModel") as mockRun,
        mock.patch.object(function, "msg") as message,
    ):
        function.startBatch()
    mockRun.assert_called_once_with(config)
    setup.assert_called_once_with()
    setupInput.assert_called_once_with()
    message.emit.assert_called_once_with(1, "Model", "Run", function.modelData.modelName)


def test_finishBatch_cancelledRunSkipsProgrammingAndParking(function):
    function.ui.parkMountAfterModel.setChecked(False)
    with (
        mock.patch.object(function, "programModelToMount") as mockProgram,
        mock.patch.object(function.app.dReg.mount.instance.obsSite, "park") as mockPark,
        mock.patch.object(function, "msg") as mockMsg,
        mock.patch.object(function.app.signals.ui, "playSound") as mockSound,
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.finishBatch(True)
    mockProgram.assert_not_called()
    mockPark.assert_not_called()
    assert "cancelled" in mockMsg.emit.call_args_list[0][0][3]
    mockSound.emit.assert_called_once_with("RunFinished")
    mockOp.emit.assert_called_once_with(OperationStatus.IDLE)


@pytest.mark.parametrize("parkAfterModel", [True, False])
def test_finishBatch_programsModelAndOptionallyParksMount(function, parkAfterModel):
    function.ui.parkMountAfterModel.setChecked(parkAfterModel)
    with (
        mock.patch.object(function, "programModelToMount") as mockProgram,
        mock.patch.object(function.app.dReg.mount.instance.obsSite, "park") as mockPark,
        mock.patch.object(function, "msg") as mockMsg,
        mock.patch.object(function.app.signals.ui, "playSound") as mockSound,
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.finishBatch(False)
    mockProgram.assert_called_once_with()
    assert mockPark.called is parkAfterModel
    assert (
        any("Park mount after model build" in call.args[3] for call in mockMsg.emit.call_args_list)
        is parkAfterModel
    )
    mockSound.emit.assert_called_once_with("RunFinished")
    mockOp.emit.assert_called_once_with(OperationStatus.IDLE)
    function.ui.parkMountAfterModel.setChecked(False)


def test_finishBatch_connectedToModelData(function):
    function.modelData = ModelData(function.app)
    function.modelData.finished.connect(function.finishBatch)
    with (
        mock.patch.object(function, "programModelToMount") as mockProgram,
        mock.patch.object(function.app.signals.ui, "playSound") as mockSound,
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.modelData.finished.emit(False)
    mockProgram.assert_called_once()
    mockSound.emit.assert_called_once_with("RunFinished")
    mockOp.emit.assert_called_once_with(OperationStatus.IDLE)


def test_runFileModel_reportsCancellationWithoutStarting(function):
    with (
        mock.patch.object(MWFileDialog, "getOpenFileNames", return_value=[]),
        mock.patch.object(function, "msg") as message,
        mock.patch.object(function.app.signals.ui, "operationRunning") as operation,
    ):
        function.runFileModel()
    message.emit.assert_any_call(1, "Model", "Run", "Model from file cancelled - no files selected")
    operation.emit.assert_not_called()


def test_runFileModel_programsOneSelectedFileAfterClear(function, makeApp):
    function.modelData = ModelData(makeApp())
    with (
        mock.patch.object(MWFileDialog, "getOpenFileNames", return_value=[Path("test.model")]),
        mock.patch.object(function, "clearAlignAndBackup", return_value=True) as mockClear,
        mock.patch.object(function, "programFileModel") as mockProgram,
    ):
        function.runFileModel()
    assert function.modelData.modelName == "test"
    mockClear.assert_called_once()
    mockProgram.assert_not_called()
    continuation = mockClear.call_args[0][0]
    continuation()
    mockProgram.assert_called_once_with([Path("test.model")])


def test_runFileModel_generatesNameForMultipleFiles(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    files = [Path("test1.model"), Path("test2.model")]
    with (
        mock.patch.object(function, "clearAlignAndBackup", return_value=True) as clear,
        mock.patch.object(MWFileDialog, "getOpenFileNames", return_value=files),
        mock.patch.object(
            function, "setupFilenamesAndDirectories", return_value=Path("m-test1-add")
        ),
        mock.patch.object(function.app.signals.ui, "operationRunning") as operation,
    ):
        function.runFileModel()
    assert function.modelData.modelName == "m-test1-add"
    operation.emit.assert_called_once_with(OperationStatus.MODEL_FILE)
    clear.assert_called_once()


def test_runFileModel_returnsToIdleWhenClearFails(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    files = [Path("test1.model"), Path("test2.model")]
    with (
        mock.patch.object(function, "clearAlignAndBackup", return_value=False),
        mock.patch.object(MWFileDialog, "getOpenFileNames", return_value=files),
        mock.patch.object(
            function, "setupFilenamesAndDirectories", return_value=Path("m-test1-add")
        ),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runFileModel()
    assert mockOp.emit.call_args_list[-1][0][0] == OperationStatus.IDLE


def test_programFileModel_programsLoadedBuildData(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelBuildData = {"point-000": ModelPoint()}
    with (
        mock.patch.object(function.modelData, "loadFromFiles", return_value="") as mockLoad,
        mock.patch.object(function, "programModelToMount") as mockProgram,
    ):
        function.programFileModel([Path("test.model")])
    mockLoad.assert_called_once_with([Path("test.model")])
    mockProgram.assert_called_once()


def test_programFileModel_reportsLoadErrors(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelBuildData = {}
    with (
        mock.patch.object(function.modelData, "loadFromFiles", return_value="Error"),
        mock.patch.object(function, "programModelToMount") as mockProgram,
        mock.patch.object(function, "msg") as mockMsg,
    ):
        function.programFileModel([Path("test.model")])
    mockProgram.assert_not_called()
    mockMsg.emit.assert_called_once_with(3, "Model", "Run error", "Error")
