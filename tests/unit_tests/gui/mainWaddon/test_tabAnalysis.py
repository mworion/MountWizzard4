# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.base.operationStatus import OperationStatus
from mw4.gui.mainWaddon.tabAnalysis import Analysis
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.ui.plateSolveDevice = mock.MagicMock()
    mainW.ui.plateSolveDevice.currentText.return_value = "Astrometry.net"
    window = Analysis(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


CONFIG = {
    "flexureAlt": 50,
    "flexureAz": 120,
    "flexureDuration": 90,
    "flexureTime": 20,
    "hysteresisMinAlt": 40,
    "hysteresisRuns": 3,
}


def test_initConfig_usesDefaultsForMissingValues(function, monkeypatch):
    monkeypatch.setitem(function.app.config, "WindowMain", {})
    function.initConfig()
    assert function.ui.flexureAlt.value() == 45
    assert function.ui.flexureAz.value() == 45
    assert function.ui.flexureDuration.value() == 60
    assert function.ui.flexureTime.value() == 30
    assert function.ui.hysteresisMinAlt.value() == 45
    assert function.ui.hysteresisRuns.value() == 1


def test_storeConfig_returnsValuesLoadedByInitConfig(function, monkeypatch):
    monkeypatch.setitem(function.app.config, "WindowMain", dict(CONFIG))
    function.initConfig()
    monkeypatch.setitem(function.app.config, "WindowMain", {})
    function.storeConfig()
    assert function.app.config["WindowMain"] == CONFIG


def test_setupIcons_setsIconOnEveryButton(function):
    with mock.patch.object(function.mainW, "wIcon") as wIcon:
        function.setupIcons()
    assert wIcon.call_args_list == [
        mock.call(function.ui.runFlexure, "start"),
        mock.call(function.ui.runHysteresis, "start"),
        mock.call(function.ui.cancelAnalysis, "cross-circle"),
    ]


@pytest.mark.parametrize(
    ("status", "group", "flexure", "hysteresis", "cancel"),
    [
        (OperationStatus.IDLE, True, True, True, False),
        (4, True, True, False, True),
        (5, True, False, True, True),
        (6, False, True, True, False),
    ],
    ids=["idle", "flexureRunning", "hysteresisRunning", "otherOperation"],
)
def test_setAnalysisOperationMode_enablesMatchingControls(
    function, status, group, flexure, hysteresis, cancel
):
    function.setAnalysisOperationMode(OperationStatus.IDLE)
    function.setAnalysisOperationMode(status)
    ui = function.ui
    assert ui.analysisGroup.isEnabledTo(ui.analysisGroup.parentWidget()) is group
    assert ui.runFlexure.isEnabledTo(ui.analysisGroup) is flexure
    assert ui.runHysteresis.isEnabledTo(ui.analysisGroup) is hysteresis
    assert ui.cancelAnalysis.isEnabledTo(ui.cancelAnalysis.parentWidget()) is cancel


def test_setupFlexurePoints_repeatsPositionForDuration(function, monkeypatch):
    monkeypatch.setitem(function.app.config, "WindowMain", dict(CONFIG))
    function.initConfig()
    assert function.setupFlexurePoints() == ([(50, 120)] * 270, 20)


def test_restoreAnalysisDefaultContextAndGuiStatus_resetsGuiAndSignalsIdle(function):
    function.ui.runFlexure.setProperty("run", "true")
    function.ui.runHysteresis.setProperty("run", "true")
    function.ui.cancelAnalysis.setEnabled(True)
    function.ui.analysisPoints.setText("2 / 3")
    function.ui.analysisProgress.setValue(66)
    with mock.patch.object(function.app.signals, "ui") as signals:
        function.restoreAnalysisDefaultContextAndGuiStatus()
    assert function.ui.runFlexure.property("run") == "false"
    assert function.ui.runHysteresis.property("run") == "false"
    assert not function.ui.cancelAnalysis.isEnabled()
    assert function.ui.analysisPoints.text() == "-"
    assert function.ui.analysisProgress.value() == 0
    signals.playSound.emit.assert_called_once_with("RunFinished")
    signals.operationRunning.emit.assert_called_once_with(OperationStatus.IDLE)


@pytest.mark.parametrize("method", ["cancelAnalysis", "processAnalysisData"])
def test_endOfAnalysis_restoresDefaults(function, method):
    with mock.patch.object(function, "restoreAnalysisDefaultContextAndGuiStatus") as restore:
        getattr(function, method)()
    restore.assert_called_once_with()


@pytest.mark.parametrize(
    "mPoint",
    [{}, {"lenSequence": 2, "countSequence": 3}, {"lenSequence": 0, "countSequence": -1}],
    ids=["empty", "countAboveLength", "negativeCount"],
)
def test_updateAnalysisProgress_rejectsInvalidCount(function, mPoint):
    function.ui.analysisPoints.setText("-")
    assert not function.updateAnalysisProgress(mPoint)
    assert function.ui.analysisPoints.text() == "-"


def test_updateAnalysisProgress_showsCountAndPercent(function):
    assert function.updateAnalysisProgress({"lenSequence": 3, "countSequence": 2})
    assert function.ui.analysisPoints.text() == "2 / 3"
    assert function.ui.analysisProgress.value() == 66


def test_runFlexure_isNotImplementedAndStartsNothing(function):
    with mock.patch.object(function.app.signals, "ui") as signals:
        function.runFlexure()
    assert signals.mock_calls == []
    assert not function.analysisRunning
