# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import mw4.gui.mainWaddon
import mw4.gui.mainWaddon.tabModel
import os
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


def test_initConfig_1(function):
    function.app.config["WindowMain"] = {}
    function.initConfig()


def test_storeConfig_1(function):
    function.storeConfig()


def test_setupIcons_1(function):
    function.setupIcons()


def test_setWaitTimeFlip_1(function):
    function.setWaitTimeFlip()


def test_cancelBatch_2(function):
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


def test_pauseBatch_2(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.pauseBatch()
    assert function.modelData.pauseBatch


def test_endBatch_2(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.endBatch()
    assert function.modelData.endBatch


def test_setModelOperationMode_1(function):
    function.setModelOperationMode(1)


def test_setModelOperationMode_2(function):
    function.setModelOperationMode(2)


def test_setModelOperationMode_3(function):
    function.setModelOperationMode(3)


def test_setModelOperationMode_4(function):
    function.setModelOperationMode(0)


def test_setModelOperationMode_5(function):
    function.setModelOperationMode(4)


def test_getSaveMeta_1(function):
    meta = function.getSaveMeta()
    assert set(meta) == {"version", "profile", "firmware", "latitude"}


def test_setPointStatus_1(function):
    with mock.patch.object(function.app.buildPoint, "setStatusBuildP") as mockStatus:
        function.setPointStatus(2, 1)
    mockStatus.assert_called_once_with(2, 1)


def test_pointSignals_1(function):
    tab = Model(function.mainW)
    with mock.patch.object(tab.app.buildPoint, "setStatusBuildP") as mockStatus:
        tab.modelData.pointStatus.emit(1, 2)
    mockStatus.assert_called_once_with(1, 2)


def test_pointSignals_2(function, qtbot):
    tab = Model(function.mainW)
    with qtbot.waitSignal(tab.app.signals.hemisphere.updatePointMarker, timeout=1000):
        tab.modelData.pointMarkersChanged.emit()


def test_programModelToMountFinish_1(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.app.mount.signals.getModelDone.connect(function.programModelToMountFinish)
    with (
        mock.patch.object(mw4.gui.mainWaddon.tabModel, "buildSaveData", return_value=[{"a": 1}]),
        mock.patch.object(mw4.gui.mainWaddon.tabModel, "saveModelFile") as mockSave,
    ):
        function.programModelToMountFinish()
    mockSave.assert_called_once()
    assert not function.modelDoneConnected


def test_programModelToMountFinish_2(function, makeApp):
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
    assert mockMsg.emit.call_args_list[-1][0][0] == 2


def test_programModelToMount_1(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.modelData.modelProgData = []
    with mock.patch.object(
        function.app.mount.model, "programModelFromStarList", return_value=False
    ):
        function.programModelToMount()


def test_programModelToMount_2(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    function.modelData.modelProgData = [1, 2, 3]
    with mock.patch.object(
        function.app.mount.model, "programModelFromStarList", return_value=False
    ):
        function.programModelToMount()


def test_programModelToMount_3(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"

    function.modelData.modelProgData = [1, 2, 3]
    with (
        mock.patch.object(function.app.mount.model, "programModelFromStarList", return_value=True),
        mock.patch.object(function.app.mount.model, "storeName"),
    ):
        function.modelDoneConnected = False
        function.programModelToMount()
        assert function.modelDoneConnected
        function.programModelToMount()
        assert function.modelDoneConnected
    function.app.mount.signals.getModelDone.disconnect(function.programModelToMountFinish)
    function.modelDoneConnected = False


def test_checkMountTimeSync_1(function):
    function.app.dReg.mount.instance.config.syncTimeNone = True
    result = function.checkMountTimeSync()
    assert result


def test_checkMountTimeSync_2(function):
    function.app.dReg.mount.instance.config.syncTimeNone = False
    with mock.patch.object(MWMessageDialog, "question", return_value=1):
        result = function.checkMountTimeSync()
        assert result


def test_checkMountTimeSync_3(function):
    function.app.dReg.mount.instance.config.syncTimeNone = False
    with mock.patch.object(MWMessageDialog, "question", return_value=0):
        result = function.checkMountTimeSync()
        assert not result


def test_checkModelRunConditions_1(function):
    function.app.buildPoint.buildP = [(0, 0, 1)]
    suc = function.checkModelRunConditions()
    assert not suc


def test_checkModelRunConditions_2(function):
    function.app.buildPoint.buildP = [[0, 0, 1]] * 100
    suc = function.checkModelRunConditions()
    assert not suc


def test_checkModelRunConditions_4(function):
    function.app.buildPoint.buildP = [[0, 0, 1], [0, 0, 1], [0, 0, 1]]
    suc = function.checkModelRunConditions()
    assert suc


def test_clearAlignAndBackup_1(function):
    continuation = mock.MagicMock()
    with mock.patch.object(function.app.mount.model, "clearModel", return_value=False):
        suc = function.clearAlignAndBackup(continuation)
    assert not suc
    continuation.assert_not_called()


def test_clearAlignAndBackup_2(function, qtbot):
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


def test_backupAfterClear_1(function):
    continuation = mock.MagicMock()
    with (
        mock.patch.object(function.app.mount.model, "storeName", return_value=False),
        mock.patch.object(function, "msg") as mockMsg,
    ):
        function.backupAfterClear(continuation)
    continuation.assert_called_once()
    assert mockMsg.emit.call_args_list[-1][0][0] == 2


def test_backupAfterClear_2(function):
    continuation = mock.MagicMock()
    with (
        mock.patch.object(function.app.mount.model, "storeName", return_value=True),
        mock.patch.object(function, "msg") as mockMsg,
    ):
        function.backupAfterClear(continuation)
    continuation.assert_called_once()
    assert mockMsg.emit.call_count == 1


def test_setupFilenamesAndDirectories_1(function):
    with mock.patch.object(Path, "is_dir", return_value=False), mock.patch.object(os, "mkdir"):
        function.setupFilenamesAndDirectories()


def test_setupFilenamesAndDirectories_2(function):
    with mock.patch.object(Path, "is_dir", return_value=True):
        function.setupFilenamesAndDirectories()


def test_formatDuration_1(function):
    assert function.formatDuration(0) == "00:00:00"
    assert function.formatDuration(3661.7) == "01:01:01"
    assert function.formatDuration(90000) == "25:00:00"


def test_showProgress_1(function):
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
    function.showStatusExposure(status)


def test_showStatusSlew(function):
    status = ["test", 5, 1, ""]
    function.showStatusSlew(status)


def test_showStatusRetry(function):
    status = 3
    function.showStatusRetry(status)


def test_showStatusSolve_failed(function):
    with mock.patch.object(function, "msg") as mockMsg:
        function.showStatusSolve(ModelPoint(imagePath=Path("test.fits"), message="Error"))
    mockMsg.emit.assert_called_once_with(2, "Model", "Solve error", "test, Error")


def test_showStatusSolve_solved(function):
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


def test_setupModelInputData_1(function):
    function.modelData = ModelData(function.app)
    function.app.buildPoint.buildP = [[0, 0, 1], [0, 0, 1], [0, 0, 1]]
    function.setupModelInputData()


def test_setupBatchData_1(function, makeApp):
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


def test_getModelTiming_1(function):
    function.ui.progressiveTiming.setChecked(True)
    assert function.getModelTiming() == ModelTiming.PROGRESSIVE


def test_getModelTiming_2(function):
    function.ui.normalTiming.setChecked(True)
    assert function.getModelTiming() == ModelTiming.NORMAL


def test_getModelTiming_3(function):
    function.ui.conservativeTiming.setChecked(True)
    assert function.getModelTiming() == ModelTiming.CONSERVATIVE


def test_runBatch_1(function):
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=False),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runBatch()
    mockOp.emit.assert_not_called()


def test_runBatch_2(function):
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=True),
        mock.patch.object(function, "checkMountTimeSync", return_value=False),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runBatch()
    mockOp.emit.assert_not_called()


def test_runBatch_3(function):
    function.modelData = ModelData(function.app)
    with (
        mock.patch.object(function, "checkModelRunConditions", return_value=True),
        mock.patch.object(function, "checkMountTimeSync", return_value=True),
        mock.patch.object(function, "clearAlignAndBackup", return_value=False),
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.runBatch()
    assert mockOp.emit.call_args_list[-1][0][0] == OperationStatus.IDLE


def test_runBatch_4(function):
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


def test_startBatch_1(function):
    function.modelData = ModelData(function.app)
    config = ModelRunConfig()
    with (
        mock.patch.object(function, "setupBatchData", return_value=config),
        mock.patch.object(function, "setupModelInputData"),
        mock.patch.object(function.modelData, "runModel") as mockRun,
    ):
        function.startBatch()
    mockRun.assert_called_once_with(config)


def test_finishBatch_1(function):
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


def test_finishBatch_2(function):
    function.ui.parkMountAfterModel.setChecked(True)
    with (
        mock.patch.object(function, "programModelToMount") as mockProgram,
        mock.patch.object(function.app.dReg.mount.instance.obsSite, "park") as mockPark,
        mock.patch.object(function, "msg") as mockMsg,
        mock.patch.object(function.app.signals.ui, "playSound") as mockSound,
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.finishBatch(False)
    mockProgram.assert_called_once()
    mockPark.assert_called_once()
    assert "Park mount after model build" in mockMsg.emit.call_args_list[-1][0][3]
    mockSound.emit.assert_called_once_with("RunFinished")
    mockOp.emit.assert_called_once_with(OperationStatus.IDLE)
    function.ui.parkMountAfterModel.setChecked(False)


def test_finishBatch_3(function):
    function.ui.parkMountAfterModel.setChecked(False)
    with (
        mock.patch.object(function, "programModelToMount") as mockProgram,
        mock.patch.object(function.app.dReg.mount.instance.obsSite, "park") as mockPark,
        mock.patch.object(function.app.signals.ui, "playSound") as mockSound,
        mock.patch.object(function.app.signals.ui, "operationRunning") as mockOp,
    ):
        function.finishBatch(False)
    mockProgram.assert_called_once()
    mockPark.assert_not_called()
    mockSound.emit.assert_called_once_with("RunFinished")
    mockOp.emit.assert_called_once_with(OperationStatus.IDLE)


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


def test_runFileModel_1(function):
    with mock.patch.object(MWFileDialog, "getOpenFileNames", return_value=[]):
        function.runFileModel()


def test_runFileModel_2(function, makeApp):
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


def test_runFileModel_3(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelName = "Test"
    files = [Path("test1.model"), Path("test2.model")]
    with (
        mock.patch.object(function, "clearAlignAndBackup", return_value=True),
        mock.patch.object(MWFileDialog, "getOpenFileNames", return_value=files),
        mock.patch.object(
            function, "setupFilenamesAndDirectories", return_value=Path("m-test1-add")
        ),
    ):
        function.runFileModel()
    assert function.modelData.modelName == "m-test1-add"


def test_runFileModel_4(function, makeApp):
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


def test_programFileModel_1(function, makeApp):
    function.modelData = ModelData(makeApp())
    function.modelData.modelBuildData = {"point-000": ModelPoint()}
    with (
        mock.patch.object(function.modelData, "loadFromFiles", return_value="") as mockLoad,
        mock.patch.object(function, "programModelToMount") as mockProgram,
    ):
        function.programFileModel([Path("test.model")])
    mockLoad.assert_called_once_with([Path("test.model")])
    mockProgram.assert_called_once()


def test_programFileModel_2(function, makeApp):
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
