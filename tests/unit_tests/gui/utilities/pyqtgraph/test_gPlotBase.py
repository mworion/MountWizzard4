# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import numpy as np
import pyqtgraph as pg
import pytest
from mw4.gui.utilities.pyqtgraph.gPlotBase import PlotBase
from PySide6.QtGui import QColor
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def module(qapp):
    yield


def test_plotBaseInitializesConfiguredPlot():
    plot = PlotBase()

    assert len(plot.p) == 1
    assert plot.p[0].getViewBox().state["mouseMode"] == pg.ViewBox.RectMode
    assert not plot.p[0].getViewBox().menuEnabled()
    assert plot.pen is not None
    assert plot.brush is not None


def test_labelItemInitializesSizeHint():
    labelItem = pg.LabelItem()

    assert pg.QtCore.Qt.SizeHint.PreferredSize in labelItem._sizeHint


def test_colorChangeUpdatesPlotAndColorBarAxes():
    plot = PlotBase()
    plot.addBarItem()

    plot.colorChange()

    for plotItem in [plot.p[0], plot.barItem]:
        for side in ("left", "top", "right", "bottom"):
            axis = plotItem.getAxis(side)
            assert axis.pen() == plot.pen
            assert axis.textPen() == plot.pen
    assert plot.backgroundBrush().color().alpha() == 0


@pytest.mark.parametrize("useExplicitPlot", [False, True])
def test_addBarItemAddsHiddenColorBarToRequestedLayout(useExplicitPlot):
    plot = PlotBase()
    plotItem = plot.p[0] if useExplicitPlot else None

    plot.addBarItem(interactive=True, plotItem=plotItem)

    assert plot.barItem is not None
    assert not plot.barItem.isVisible()
    assert plot.barItem.interactive
    assert plot.p[0].layout.itemAt(2, 5) is plot.barItem


def test_toPolarConvertsCardinalAzimuths():
    x, y = PlotBase.toPolar([0, 90, 180, 270], [0, 0, 0, 0])

    np.testing.assert_allclose(x, [0, 90, 0, -90], atol=1e-12)
    np.testing.assert_allclose(y, [90, 0, -90, 0], atol=1e-12)


def test_findItemByNameReturnsMatchingItemOrNone():
    plot = PlotBase()
    item = pg.TextItem()
    item.nameStr = "target"
    plot.p[0].addItem(item)

    assert plot.findItemByName(plot.p[0], "target") is item
    assert plot.findItemByName(plot.p[0], "missing") is None


@pytest.mark.parametrize("polar", [False, True])
def test_drawHorizonReplacesExistingOverlay(polar):
    plot = PlotBase()
    plotItem = plot.p[0]
    plotItem.addItem(pg.PlotDataItem())

    plot.drawHorizon([(10, 0), (20, 90), (30, 180)], polar=polar)
    firstOverlay = plot.findItemByName(plotItem, "horizon")

    plot.drawHorizon([(15, 0), (25, 90)], polar=polar)
    overlays = [item for item in plotItem.items if getattr(item, "nameStr", None) == "horizon"]

    assert firstOverlay is not None
    assert firstOverlay not in plotItem.items
    assert len(overlays) == 1
    assert overlays[0].zValue() == -5


@pytest.mark.parametrize(
    ("horizonPoints", "hasItems"),
    [([], True), ([(10, 0), (20, 90)], False)],
)
def test_drawHorizonSkipsEmptyOrUninitializedPlot(horizonPoints, hasItems):
    plot = PlotBase()
    if hasItems:
        plot.p[0].addItem(pg.PlotDataItem())

    plot.drawHorizon(horizonPoints)

    assert plot.findItemByName(plot.p[0], "horizon") is None


def test_drawHorizonUsesTheProvidedPlotItem():
    plot = PlotBase()
    otherWidget = PlotBase()
    otherPlot = otherWidget.p[0]
    otherPlot.addItem(pg.PlotDataItem())

    plot.drawHorizon([(10, 0), (20, 90)], plotItem=otherPlot)

    assert plot.findItemByName(plot.p[0], "horizon") is None
    assert plot.findItemByName(otherPlot, "horizon") is not None


def test_addIsoBasicAddsNamedIsocurvesAndProcessesEvents():
    plot = PlotBase()
    values = np.arange(100, dtype=float).reshape(10, 10)

    with mock.patch("mw4.gui.utilities.pyqtgraph.gPlotBase.QApplication.processEvents") as events:
        plot.addIsoBasic(plot.p[0], values, levels=3)

    items = [item for item in plot.p[0].items if isinstance(item, pg.IsocurveItem)]
    assert len(items) == 3
    assert all(item.nameStr == "iso" for item in items)
    assert all(item.zValue() == 10 for item in items)
    assert events.call_count == 3


@pytest.mark.parametrize("value", [-5.0, 0.0, 5.0])
def test_addIsoBasic_constantDataUsesFiniteColor(value):
    plot = PlotBase()
    colorMap = mock.Mock()
    colorMap.mapToQColor.side_effect = lambda _: QColor("red")
    values = np.full((3, 3), value)
    with (
        mock.patch.object(
            PlotBase, "colorMapStyle", new_callable=mock.PropertyMock, return_value=[colorMap]
        ),
        np.errstate(divide="raise", invalid="raise"),
    ):
        plot.addIsoBasic(plot.p[0], values, levels=3)
    assert colorMap.mapToQColor.call_args_list == [mock.call(0.0)] * 3
    items = [item for item in plot.p[0].items if isinstance(item, pg.IsocurveItem)]
    assert len(items) == 3


@pytest.mark.parametrize(
    ("rangeX", "rangeY", "expectedShape"),
    [
        (None, None, (90, 360)),
        (np.array([0, 180, 360]), np.array([0, 45, 90]), (3, 3)),
        (np.array([0, 1, 2]), np.array([0, 1]), (2, 3)),
    ],
)
def test_addIsoItemInterpolatesAndForwardsGrid(rangeX, rangeY, expectedShape):
    plot = PlotBase()
    x = np.array([0, 2, 0, 2])
    y = np.array([0, 0, 1, 1])
    z = np.array([0, 2, 1, 3])

    with mock.patch.object(plot, "addIsoBasic") as addIsoBasic:
        plot.addIsoItem(x, y, z, rangeX=rangeX, rangeY=rangeY, levels=4)

    addIsoBasic.assert_called_once()
    args, kwargs = addIsoBasic.call_args
    assert args[0] is plot.p[0]
    assert args[1].shape == expectedShape
    assert np.isfinite(args[1]).all()
    assert args[2] == 4
    assert kwargs == {}


def test_addIsoItemHorizonMirrorsPointsAndUsesAbsoluteErrors():
    plot = PlotBase()
    azimuth = np.array([10, 20])
    altitude = np.array([30, 40])
    errors = np.array([-2, 3])
    target = pg.PlotItem()

    with mock.patch.object(plot, "addIsoItem") as addIsoItem:
        plot.addIsoItemHorizon(azimuth, altitude, errors, plotItem=target, levels=5)

    args, kwargs = addIsoItem.call_args
    np.testing.assert_array_equal(args[0], [-350, -340, 10, 20, 370, 380])
    np.testing.assert_array_equal(args[1], [30, 40, 30, 40, 30, 40])
    np.testing.assert_array_equal(args[2], [2, 3, 2, 3, 2, 3])
    assert kwargs == {"plotItem": target, "levels": 5}


def test_addIsoItemUsesProvidedPlotItem():
    plot = PlotBase()
    target = pg.PlotItem()

    with mock.patch.object(plot, "addIsoBasic") as addIsoBasic:
        plot.addIsoItem(
            np.array([0, 2, 0, 2]),
            np.array([0, 0, 1, 1]),
            np.array([0, 2, 1, 3]),
            plotItem=target,
            rangeX=np.array([0, 1, 2]),
            rangeY=np.array([0, 1]),
        )

    assert addIsoBasic.call_args.args[0] is target


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("useExplicitPlot", [False, True])
def test_setGridAddsRingsLabelsAndCardinalDirections(reverse, useExplicitPlot):
    plot = PlotBase()
    plotItem = plot.p[0] if not useExplicitPlot else pg.PlotItem()

    plot.setGrid(np.array([0, 30]), plotItem=plotItem if useExplicitPlot else None, reverse=reverse)

    ellipses = [
        item for item in plotItem.items if isinstance(item, pg.QtWidgets.QGraphicsEllipseItem)
    ]
    labels = [item for item in plotItem.items if isinstance(item, pg.TextItem)]
    expectedEllipseCount = 9 if reverse else 7
    assert len(ellipses) == expectedEllipseCount
    assert len(labels) == (7 if not reverse else 8) + 8
    assert sum(item.toPlainText() in {"N", "E", "S", "W"} for item in labels) == 4


@pytest.mark.parametrize("useExplicitPlot", [False, True])
def test_plotLocAddsThreeMarkersAtLatitude(useExplicitPlot):
    plot = PlotBase()
    plotItem = plot.p[0] if not useExplicitPlot else pg.PlotItem()

    plot.plotLoc(47, plotItem=plotItem if useExplicitPlot else None)

    markers = [
        item for item in plotItem.items if isinstance(item, pg.QtWidgets.QGraphicsEllipseItem)
    ]
    assert len(markers) == 3
    assert all(item.pos().x() == 0 and item.pos().y() == 43 for item in markers)
    if useExplicitPlot:
        assert not any(
            isinstance(item, pg.QtWidgets.QGraphicsEllipseItem) for item in plot.p[0].items
        )
