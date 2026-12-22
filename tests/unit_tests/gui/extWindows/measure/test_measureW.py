# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import contextlib
import gc
import numpy as np
import pyqtgraph as pg
import pytest
import warnings
from mw4.gui.extWindows.measure.measureW import MeasureWindow
from mw4.gui.utilities.qtMain import MWidget
from pathlib import Path
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    window = MeasureWindow(app=makeApp(), title="Measure")
    yield window
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


@pytest.fixture(autouse=True)
def prepareFunctionState(function):
    value = np.datetime64("2014-12-12 20:20:20")
    measure = function.app.dReg.measure.instance
    measure.framework = ""
    measure.data.clear()
    measure.data.update(
        {
            "time": np.array([value] * 5, dtype="datetime64[s]"),
            "directWeather-WEATHER_PARAMETERS.WEATHER_TEMPERATURE": np.array([1] * 5),
            "directWeather-WEATHER_PARAMETERS.WEATHER_PRESSURE": np.array([1] * 5),
            "directWeather-WEATHER_PARAMETERS.WEATHER_DEWPOINT": np.array([1] * 5),
            "directWeather-WEATHER_PARAMETERS.WEATHER_HUMIDITY": np.array([1] * 5),
        }
    )

    warningFilters = warnings.filters[:]
    warnings.simplefilter("ignore", RuntimeWarning)
    try:
        for setName in function.mSetUI:
            with contextlib.suppress(TypeError, RuntimeError):
                function.mSetUI[setName].currentIndexChanged.disconnect()
        for signal, slot in (
            (function.app.signals.ui.colorChange, function.colorChange),
            (function.app.timeMgr.update1s, function.drawMeasure),
            (function.app.timeMgr.update1s, function.setTitle),
        ):
            with contextlib.suppress(TypeError, RuntimeError):
                signal.disconnect(slot)
    finally:
        warnings.filters = warningFilters

    function.setupButtons()
    for setName in function.mSetUI:
        function.mSetUI[setName].setCurrentIndex(0)
    function.oldTitle = ["No chart"] * len(function.mSetUI)
    for chart in function.dataPlots.values():
        if chart:
            chart["template"]["legendRef"] = None
            for line in chart["lineItems"].values():
                line["plotItemRef"] = None
    if function.drawLock.tryLock():
        function.drawLock.unlock()
    yield
    if function.drawLock.tryLock():
        function.drawLock.unlock()


def test_initConfig_loadsConfigAndDraws(function):
    function.app.config["WindowMeasure"] = {"set0": 2, "set1": 1}
    with (
        mock.patch.object(function, "setPositionWindow") as setPosition,
        mock.patch.object(function, "setupButtons") as setupButtons,
        mock.patch.object(function, "drawMeasure") as drawMeasure,
    ):
        function.initConfig()
    setPosition.assert_called_once_with(function.app.config["WindowMeasure"])
    setupButtons.assert_called_once_with()
    drawMeasure.assert_called_once_with()
    assert function.mSetUI["set0"].currentIndex() == 2
    assert function.mSetUI["set1"].currentIndex() == 1


def test_storeConfig_savesWindowAndSelections(function):
    function.app.config.pop("WindowMeasure", None)
    function.mSetUI["set0"].setCurrentIndex(2)
    with mock.patch.object(function, "getPositionWindow") as getPosition:
        function.storeConfig()
    getPosition.assert_called_once_with(function.app.config["WindowMeasure"])
    assert function.app.config["WindowMeasure"]["set0"] == 2
    assert set(function.app.config["WindowMeasure"]) >= {
        "set0",
        "set1",
        "set2",
        "set3",
        "set4",
    }


def test_showWindow_connectsSignalsAndShows(function):
    with mock.patch.object(function, "show") as show:
        function.showWindow()
    show.assert_called_once_with()


def test_closeEvent_disconnectsStoresAndCloses(function):
    function.app.timeMgr.update1s.connect(function.drawMeasure)
    function.app.timeMgr.update1s.connect(function.setTitle)
    with (
        mock.patch.object(function, "storeConfig") as storeConfig,
        mock.patch.object(MWidget, "closeEvent") as closeEvent,
    ):
        function.closeEvent(QCloseEvent())
    storeConfig.assert_called_once_with()
    closeEvent.assert_called_once()


def test_colorChange_appliesStyleAndRedraws(function):
    with (
        mock.patch.object(function, "drawMeasure") as drawMeasure,
        mock.patch.object(function.ui.measure, "colorChange") as colorChange,
        mock.patch.object(function, "resetPlotItem") as resetPlotItem,
    ):
        function.colorChange()
    colorChange.assert_called_once_with()
    assert resetPlotItem.call_count == len(function.mSetUI)
    drawMeasure.assert_called_once_with()


@pytest.mark.parametrize(
    ("framework", "csvName", "expected"),
    [
        ("", None, "Measuring"),
        ("csv", "test_data.csv", "Measuring:   test_data"),
        ("fits", None, "Measuring"),
    ],
)
def test_setTitle_setsExpectedFrameworkTitle(function, framework, csvName, expected):
    measure = function.app.dReg.measure.instance
    measure.framework = framework
    if csvName is not None:
        function.app.dReg.measure.run["csv"].csvFilename = Path(csvName)
    with mock.patch.object(function, "setWindowTitle") as setWindowTitle:
        function.setTitle()
    setWindowTitle.assert_called_once_with(expected)


def test_setupButtons_populatesAllChartSelectors(function):
    original = function.mSetUI
    function.mSetUI = {"set0": function.ui.set0}
    with (
        mock.patch.object(function.ui.set0, "clear") as clear,
        mock.patch.object(function.ui.set0, "setView") as setView,
        mock.patch.object(function.ui.set0, "addItem") as addItem,
    ):
        function.setupButtons()
    clear.assert_called_once_with()
    setView.assert_called_once()
    assert addItem.call_count == len(function.dataPlots)
    function.mSetUI = original


@pytest.mark.parametrize("fixed", [False, True])
def test_constructPlotItem_configuresRangeAndLegend(function, fixed):
    plotItem = pg.PlotItem()
    chart = {
        "template": {"range": (10.0, 20.0, fixed), "label": "Temperature", "legendRef": None},
        "lineItems": {},
    }
    function.constructPlotItem(plotItem, chart, np.array([1, 2, 3]))
    assert plotItem.getAxis("left").labelText == "Temperature"
    assert plotItem.getAxis("bottom").range is not None
    assert chart["template"]["legendRef"] is not None


def test_constructPlotItem_withoutRangeUsesLabel(function):
    plotItem = pg.PlotItem()
    chart = {"template": {"label": "Test label", "legendRef": None}, "lineItems": {}}
    function.constructPlotItem(plotItem, chart, [1.0, 2.0])
    assert plotItem.getAxis("left").labelText == "Test label"
    assert chart["template"]["legendRef"] is not None


def test_plotting_createsAndUpdatesPlotSeries(function):
    plotItem = pg.PlotItem()
    chart = function.dataPlots["Pressure"]
    x = function.app.dReg.measure.data["time"].astype("datetime64[s]").astype("int")
    function.plotting(plotItem, chart, x)
    assert chart["template"]["legendRef"] is not None
    assert all(
        line["plotItemRef"] is not None
        for line in chart["lineItems"].values()
        if line["name"] in {"Pressure", "Temperature", "Dew Point", "Humidity"}
    )
    function.plotting(plotItem, chart, x)


def test_plotting_skipsMissingDataSeries(function):
    plotItem = pg.PlotItem()
    chart = {
        "template": {"label": "Test", "range": (None, None, False), "legendRef": None},
        "lineItems": {"missing": {"plotItemRef": None, "pen": "r", "name": "Missing"}},
    }
    with mock.patch.dict(function.app.dReg.measure.data, {"time": np.arange(5)}, clear=True):
        function.plotting(plotItem, chart, np.arange(5))
    assert chart["lineItems"]["missing"]["plotItemRef"] is None
    assert chart["template"]["legendRef"] is not None


def test_plotting_newSeriesWithoutLegendSkipsLegendAdd(function):
    plotItem = pg.PlotItem()
    plotItem.getAxis("left").setLabel("Test")
    chart = {
        "template": {"label": "Test", "legendRef": None},
        "lineItems": {"a": {"plotItemRef": None, "pen": "r", "name": "A"}},
    }
    with (
        mock.patch.object(function, "constructPlotItem"),
        mock.patch.dict(function.app.dReg.measure.data, {"a": np.arange(10)}, clear=True),
    ):
        function.plotting(plotItem, chart, np.arange(10))
    assert chart["lineItems"]["a"]["plotItemRef"] is not None


@pytest.mark.parametrize("chart", [{}, None])
def test_resetPlotItem_emptyChartIsNoOp(function, chart):
    plotItem = pg.PlotItem()
    before = list(plotItem.items)
    function.resetPlotItem(plotItem, chart or {})
    assert list(plotItem.items) == before


def test_resetPlotItem_clearsLegendAndLineReferences(function):
    plotItem = pg.PlotItem()
    chart = function.dataPlots["Axis Stability"]
    legend = pg.LegendItem()
    chart["template"]["legendRef"] = legend
    for line in chart["lineItems"].values():
        line["plotItemRef"] = plotItem.plot()
    scene = mock.MagicMock()
    with mock.patch.object(plotItem, "scene", return_value=scene):
        function.resetPlotItem(plotItem, chart)
    scene.removeItem.assert_called_once_with(legend)
    assert chart["template"]["legendRef"] is None
    assert all(line["plotItemRef"] is None for line in chart["lineItems"].values())
    assert len(plotItem.listDataItems()) == 0


def test_triggerUpdate_resizesTwice(function):
    with (
        mock.patch.object(function, "resize") as resize,
        mock.patch.object(function, "width", return_value=500),
        mock.patch.object(function, "height", return_value=400),
    ):
        function.triggerUpdate()
    assert resize.call_count == 2


def test_inUseMessage_displaysWarning(function):
    with mock.patch("mw4.gui.extWindows.measure.measureW.MWMessageDialog.question") as question:
        function.inUseMessage()
    question.assert_called_once_with(
        function,
        "Chart selection",
        "Chart already in use\n\n     Cannot be selected!",
        ["Ok"],
        iconType=1,
    )


@pytest.mark.parametrize(
    ("setIndex", "selectedIndex", "expected"),
    [(0, 1, False), (1, 1, True)],
)
def test_checkInUse_reportsDuplicateSelection(function, setIndex, selectedIndex, expected):
    for setName in ("set0", "set1"):
        combo = function.mSetUI[setName]
        combo.clear()
        combo.addItems(["No chart", "test1", "test2"])
        combo.setCurrentIndex(0)
    function.mSetUI["set0"].setCurrentIndex(setIndex)
    assert function.checkInUse("set1", selectedIndex) is expected


@pytest.mark.parametrize("inUse", [False, True])
def test_changeChart_replacesDuplicateAndRedraws(function, inUse):
    function.ui.set0.clear()
    function.ui.set0.addItems(["No chart", "Voltage"])
    function.ui.set0.setCurrentIndex(1)
    with (
        mock.patch.object(function, "checkInUse", return_value=inUse),
        mock.patch.object(function, "inUseMessage") as inUseMessage,
        mock.patch.object(function, "drawMeasure") as drawMeasure,
    ):
        function.changeChart("set0", 1)
    drawMeasure.assert_called_once_with()
    if inUse:
        assert function.ui.set0.currentIndex() == 0
        inUseMessage.assert_called_once_with()
    else:
        inUseMessage.assert_not_called()


@pytest.mark.parametrize("noChart", [False, True])
def test_processDrawMeasure_handlesVisibleAndHiddenCharts(function, noChart):
    for setName in function.mSetUI:
        function.mSetUI[setName].clear()
        function.mSetUI[setName].addItem("No chart")
    function.mSetUI["set1"].clear()
    function.mSetUI["set1"].addItem("Voltage")
    function.mSetUI["set1"].setCurrentIndex(0)
    function.oldTitle = ["No chart", "Pressure", "No chart", "No chart", "No chart"]
    x = function.app.dReg.measure.data["time"].astype("datetime64[s]").astype("int")
    with (
        mock.patch.object(function, "plotting") as plotting,
        mock.patch.object(function, "resetPlotItem") as resetPlotItem,
        mock.patch.object(function, "triggerUpdate") as triggerUpdate,
    ):
        function.processDrawMeasure(x, noChart)
    assert resetPlotItem.call_count == 1
    assert plotting.call_count == 1
    assert triggerUpdate.call_count == (1 if noChart else 0)


@pytest.mark.parametrize(
    ("insufficientData", "lockHeld"),
    [(True, False), (False, True), (False, False)],
)
def test_drawMeasure_respectsDataAndLock(function, insufficientData, lockHeld):
    if insufficientData:
        function.app.dReg.measure.data["time"] = np.empty(0, dtype="datetime64[s]")
    elif not lockHeld:
        function.drawLock.unlock()
    if lockHeld:
        function.drawLock.tryLock()
    with mock.patch.object(function, "processDrawMeasure") as processDrawMeasure:
        function.drawMeasure()
    if insufficientData or lockHeld:
        processDrawMeasure.assert_not_called()
    else:
        processDrawMeasure.assert_called_once()
