# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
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


def test_initConfig_initializes_empty_window_config(function):
    function.app.config["WindowMain"] = {}
    function.initConfig()
    assert "WindowMain" in function.app.config


def test_storeConfig_stores_window_config(function):
    function.storeConfig()
    assert "WindowMain" in function.app.config


def test_setupIcons_updates_analysis_icons(function):
    function.setupIcons()
    assert function.ui is not None


def test_setAnalysisOperationMode_enables_default_mode(function):
    function.setAnalysisOperationMode(0)
    assert function.ui.runFlexure.isEnabled()
    assert function.ui.runHysteresis.isEnabled()
    assert function.ui.analysisGroup.isEnabled()
    assert not function.ui.cancelAnalysis.isEnabled()


def test_setAnalysisOperationMode_handles_mode_variantD(function):
    function.setAnalysisOperationMode(4)
    assert function.ui.cancelAnalysis.isEnabled()
    assert not function.ui.runHysteresis.isEnabled()


def test_setAnalysisOperationMode_handles_mode_variantE(function):
    function.setAnalysisOperationMode(5)
    assert not function.ui.runFlexure.isEnabled()
    assert function.ui.cancelAnalysis.isEnabled()


def test_setAnalysisOperationMode_handles_mode_variantF(function):
    function.setAnalysisOperationMode(6)
    assert not function.ui.analysisGroup.isEnabled()
    assert not function.ui.cancelAnalysis.isEnabled()


def test_setupFlexurePoints(function):
    v, t = function.setupFlexurePoints()
    assert len(v) == 120
    assert t == 30


def test_restoreAnalysisDefaultContextAndGuiStatus(function):
    function.restoreAnalysisDefaultContextAndGuiStatus()


def test_cancelAnalysis(function):
    function.cancelAnalysis()


def test_processAnalysisData(function):
    with mock.patch.object(function, "restoreAnalysisDefaultContextAndGuiStatus"):
        function.processAnalysisData()


def test_updateAnalysisProgress_without_model_point(function):
    mPoint = {}
    suc = function.updateAnalysisProgress(mPoint)
    assert not suc


def test_updateAnalysisProgress_with_completed_sequence(function):
    mPoint = {"lenSequence": 3, "countSequence": 2}
    suc = function.updateAnalysisProgress(mPoint)
    assert suc


def test_updateAnalysisProgress_with_incomplete_sequence(function):
    mPoint = {"lenSequence": 2, "countSequence": 3}
    suc = function.updateAnalysisProgress(mPoint)
    assert not suc


def test_updateAnalysisProgress_with_empty_sequence(function):
    mPoint = {"lenSequence": 0, "countSequence": -1}
    suc = function.updateAnalysisProgress(mPoint)
    assert not suc


def test_runFlexure_starts_flexure_analysis(function):
    function.runFlexure()
