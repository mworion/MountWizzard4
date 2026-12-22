# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import numpy as np
import pyqtgraph as pg
import pytest
from mw4.gui.utilities.pyqtgraph.gCustomViewBox import CustomViewBox
from PySide6.QtCore import QPointF, Qt
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def module(qapp):
    yield


def test_init_customViewBox_configuresDefaults():
    viewBox = CustomViewBox()
    assert viewBox.enableLimitX is False
    assert viewBox.plotDataItem is None
    assert viewBox.dragOffset is None
    assert viewBox.dragPoint is None


def test_init_customViewBox_acceptsEnableLimitX():
    viewBox = CustomViewBox(enableLimitX=True)
    assert viewBox.enableLimitX is True


def test_setPlotDataItem_storesDataItem():
    viewBox = CustomViewBox()
    plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1])
    viewBox.setPlotDataItem(plotDataItem)
    assert viewBox.plotDataItem is plotDataItem


@pytest.mark.parametrize("enableLimitX", [True, False])
def test_setOpts_updatesLimitMode(enableLimitX):
    viewBox = CustomViewBox()
    viewBox.setOpts(enableLimitX=enableLimitX)
    assert viewBox.enableLimitX is enableLimitX


def test_updateData_replacesPlotData():
    viewBox = CustomViewBox()
    plotDataItem = pg.PlotDataItem()
    viewBox.plotDataItem = plotDataItem
    viewBox.updateData(np.array([0, 1, 2]), np.array([3, 4, 5]))
    np.testing.assert_array_equal(plotDataItem.xData, [0, 1, 2])
    np.testing.assert_array_equal(plotDataItem.yData, [3, 4, 5])


def test_callbackMDC_isNoOp():
    event = mock.MagicMock()
    point = pg.Point(1, 1)
    assert CustomViewBox.callbackMDC(event, point) is None


@pytest.mark.parametrize(
    ("pointA", "pointB", "expected"),
    [((1, 1), (2, 1), 1.0), ((0, 0), (3, 4), 5.0)],
)
def test_distance_calculatesEuclideanDistance(pointA, pointB, expected):
    assert CustomViewBox.distance(pointA, pointB) == expected


@pytest.mark.parametrize(
    ("pointA", "pointB", "pointC", "expected"),
    [((1, 1), (3, 1), (2, 1), 0.0), ((1, 1), (3, 1), (2, 3), pytest.approx(2.4721359549995796))],
)
def test_isBetween_calculatesLineDistance(pointA, pointB, pointC, expected):
    viewBox = CustomViewBox()
    assert viewBox.isBetween(pointA, pointB, pointC) == expected


@pytest.mark.parametrize(
    ("position", "expected"),
    [(pg.Point(1, 1), 1), (pg.Point(5, 5), None)],
)
def test_getCurveIndex_findsNearestSegment(position, expected):
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1, 2], y=[0, 1, 2])
    assert viewBox.getCurveIndex(position) == expected


@pytest.mark.parametrize(
    ("position", "x", "y", "expected"),
    [
        (pg.Point(2, 2), [], [], 0),
        (pg.Point(1000, 1000), [0, 1, 2], [0, 1, 2], None),
        (pg.Point(3, 3), [0, 1, 2], [0, 1, 2], 3),
    ],
)
def test_getNearestPointIndex_returnsWeightedNearestPoint(position, x, y, expected):
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=x, y=y)
    assert viewBox.getNearestPointIndex(position) == expected


def test_addUpdate_existingDataInsertsPosition():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 2], y=[0, 2])
    viewBox.addUpdate(1, pg.Point(1, 1))
    np.testing.assert_array_equal(viewBox.plotDataItem.xData, [0, 1, 2])
    np.testing.assert_array_equal(viewBox.plotDataItem.yData, [0, 1, 2])


def test_addUpdate_emptyDataAddsPosition():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    viewBox.addUpdate(0, pg.Point(1, 1))
    np.testing.assert_array_equal(viewBox.plotDataItem.xData, [1])
    np.testing.assert_array_equal(viewBox.plotDataItem.yData, [1])


def test_delUpdate_emptyDataReturnsFalse():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    assert viewBox.delUpdate(0) is False


def test_delUpdate_existingDataRemovesPoint():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1, 2], y=[0, 1, 2])
    assert viewBox.delUpdate(1) is True
    np.testing.assert_array_equal(viewBox.plotDataItem.xData, [0, 2])
    np.testing.assert_array_equal(viewBox.plotDataItem.yData, [0, 2])


@pytest.mark.parametrize(
    ("value", "limits", "expected"),
    [
        (5.0, [None, None], 5.0),
        (5.0, [0.0, 3.0], 3.0),
        (-5.0, [0.0, 3.0], 0.0),
        (2.0, [0.0, 3.0], 2.0),
    ],
)
def test_clampToRange_limitsValue(value, limits, expected):
    assert CustomViewBox.clampToRange(value, limits) == expected


@pytest.mark.parametrize(
    ("index", "position", "expected"),
    [
        (0, -1.0, -1.0),
        (0, 3.0, 1.0),
        (2, 3.0, 3.0),
        (2, 0.5, 1.0),
        (1, -1.0, 0.0),
        (1, 3.0, 2.0),
        (1, 0.5, 0.5),
    ],
)
def test_clampXToNeighbors_appliesEndpointOrMiddleRules(index, position, expected):
    x = np.array([0.0, 1.0, 2.0])
    assert CustomViewBox.clampXToNeighbors(x, index, position) == expected


@pytest.mark.parametrize(
    ("enableLimitX", "index", "position", "xRange", "yRange", "expectedX", "expectedY"),
    [
        (False, 1, pg.Point(-2, -2), [-1, 1], [-1, 1], -1, -1),
        (False, 1, pg.Point(2, 2), [-1, 1], [-1, 1], 1, 1),
        (True, 1, pg.Point(-2, -2), [-10, 10], [-10, 10], 0, -2),
        (True, 1, pg.Point(3, 3), [-10, 10], [-10, 10], 2, 3),
        (True, 0, pg.Point(-2, -2), [-10, 10], [-10, 10], -2, -2),
        (True, 2, pg.Point(3, 3), [-10, 10], [-10, 10], 3, 3),
    ],
)
def test_checkLimits_clampsRangesAndNeighbors(
    enableLimitX, index, position, xRange, yRange, expectedX, expectedY
):
    viewBox = CustomViewBox()
    viewBox.enableLimitX = enableLimitX
    viewBox.state["limits"]["xLimits"] = xRange
    viewBox.state["limits"]["yLimits"] = yRange
    data = (np.array([0.0, 1.0, 2.0]), np.array([0.0, 1.0, 2.0]))
    x, y = viewBox.checkLimits(data, index, position)
    assert x[index] == expectedX
    assert y[index] == expectedY


@pytest.mark.parametrize(
    ("mapped", "expected"),
    [(QPointF(0.5, 0.5), True), (QPointF(5, 5), False)],
)
def test_posInViewRange_checksMappedPoint(mapped, expected):
    viewBox = CustomViewBox()
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=mapped),
        mock.patch.object(viewBox, "viewRange", return_value=((-1, 1), (-1, 1))),
    ):
        assert viewBox.posInViewRange(pg.Point(1, 1)) is expected


@pytest.mark.parametrize(
    ("xLimits", "yLimits", "autoX", "autoY"),
    [([-10, 10], [-10, 10], False, False), ([-10, 10], [None, None], False, True)],
)
def test_rightMouseRange_setsRangesOrAutoRange(xLimits, yLimits, autoX, autoY):
    viewBox = CustomViewBox()
    viewBox.state["limits"]["xLimits"] = xLimits
    viewBox.state["limits"]["yLimits"] = yLimits
    with (
        mock.patch.object(viewBox, "enableAutoRange") as enableAutoRange,
        mock.patch.object(viewBox, "setXRange") as setXRange,
        mock.patch.object(viewBox, "setYRange") as setYRange,
    ):
        viewBox.rightMouseRange()
    assert enableAutoRange.called is (autoX or autoY)
    assert setXRange.called is not autoX
    assert setYRange.called is not autoY


def test_rightMouseRange_xUnboundedRaisesDueToSourceBug():
    viewBox = CustomViewBox()
    viewBox.state["limits"]["xLimits"] = [None, None]
    viewBox.state["limits"]["yLimits"] = [-10, 10]
    with pytest.raises(TypeError):
        viewBox.rightMouseRange()


def test_mouseDragEvent_withoutPlotDataDelegatesToParent():
    viewBox = CustomViewBox()
    event = mock.MagicMock()
    with mock.patch("pyqtgraph.ViewBox.mouseDragEvent") as parentDrag:
        viewBox.mouseDragEvent(event)
    parentDrag.assert_called_once_with(event)


def test_mouseDragEvent_rightButtonIgnoresEvent():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.RightButton
    viewBox.mouseDragEvent(event)
    event.ignore.assert_called_once_with()
    event.accept.assert_not_called()


def test_mouseDragEvent_startWithNoScatterIgnoresEvent():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1], symbol="o")
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.isStart.return_value = True
    event.buttonDownScenePos.return_value = QPointF(0, 0)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(0, 0)),
        mock.patch.object(viewBox.plotDataItem.scatter, "pointsAt", return_value=[]),
    ):
        viewBox.mouseDragEvent(event)
    event.ignore.assert_called_once_with()
    assert viewBox.dragPoint is None


def test_mouseDragEvent_startWithScatterStoresDragState():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1], symbol="o")
    spot = mock.MagicMock()
    spot.pos.return_value = QPointF(2, 3)
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.isStart.return_value = True
    event.buttonDownScenePos.return_value = QPointF(1, 1)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(1, 1)),
        mock.patch.object(viewBox.plotDataItem.scatter, "pointsAt", return_value=[spot]),
    ):
        viewBox.mouseDragEvent(event)
    assert viewBox.dragPoint is spot
    assert viewBox.dragOffset == QPointF(1, 2)


def test_mouseDragEvent_finishClearsDragPoint():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    viewBox.dragPoint = mock.MagicMock()
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.isStart.return_value = False
    event.isFinish.return_value = True
    viewBox.mouseDragEvent(event)
    assert viewBox.dragPoint is None
    event.accept.assert_called_once_with()


def test_mouseDragEvent_withoutActivePointIgnoresEvent():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    viewBox.dragPoint = None
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.isStart.return_value = False
    event.isFinish.return_value = False
    viewBox.mouseDragEvent(event)
    event.ignore.assert_called_once_with()


def test_mouseDragEvent_draggingUpdatesClampedData():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1, 2], y=[0, 1, 2], symbol="o")
    viewBox.dragOffset = QPointF(0.5, -0.5)
    spot = mock.MagicMock()
    spot.index.return_value = 1
    spot.pos.return_value = QPointF(1, 1)
    viewBox.dragPoint = spot
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.isStart.return_value = False
    event.isFinish.return_value = False
    event.scenePos.return_value = QPointF(2, 2)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(1.5, 2)),
        mock.patch.object(
            viewBox, "checkLimits", return_value=(np.array([0, 1, 2]), np.array([0, 1, 2]))
        ) as checkLimits,
        mock.patch.object(viewBox, "updateData") as updateData,
    ):
        viewBox.mouseDragEvent(event)
    checkLimits.assert_called_once()
    updateData.assert_called_once()
    event.accept.assert_called_once_with()


def test_mouseClickEvent_rightButtonWithoutDataResetsRange():
    viewBox = CustomViewBox()
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.RightButton
    with mock.patch.object(viewBox, "rightMouseRange") as rightRange:
        viewBox.mouseClickEvent(event)
    rightRange.assert_called_once_with()
    event.accept.assert_called_once_with()


def test_mouseClickEvent_leftButtonWithoutDataDelegatesToParent():
    viewBox = CustomViewBox()
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    with mock.patch("pyqtgraph.ViewBox.mouseClickEvent") as parentClick:
        viewBox.mouseClickEvent(event)
    parentClick.assert_called_once_with(event)


def test_mouseClickEvent_rightButtonDeletesPoint():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1], symbol="o")
    spot = mock.MagicMock()
    spot.index.return_value = 1
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.RightButton
    event.scenePos.return_value = QPointF(1, 1)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(1, 1)),
        mock.patch.object(viewBox.plotDataItem.scatter, "pointsAt", return_value=[spot]),
        mock.patch.object(viewBox, "delUpdate") as delUpdate,
    ):
        viewBox.mouseClickEvent(event)
    delUpdate.assert_called_once_with(1)
    event.accept.assert_called_once_with()


def test_mouseClickEvent_rightButtonWithoutSpotResetRange():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1], symbol="o")
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.RightButton
    event.scenePos.return_value = QPointF(1, 1)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(1, 1)),
        mock.patch.object(viewBox.plotDataItem.scatter, "pointsAt", return_value=[]),
        mock.patch.object(viewBox, "rightMouseRange") as rightRange,
    ):
        viewBox.mouseClickEvent(event)
    rightRange.assert_called_once_with()


def test_mouseClickEvent_leftButtonAddsToCurve():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1], symbol="o")
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.scenePos.return_value = QPointF(1, 1)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(1, 1)),
        mock.patch.object(viewBox, "getCurveIndex", return_value=1),
        mock.patch.object(viewBox, "addUpdate") as addUpdate,
    ):
        viewBox.mouseClickEvent(event)
    addUpdate.assert_called_once()
    event.accept.assert_called_once_with()


@pytest.mark.parametrize(
    ("nearest", "shouldAdd"),
    [(None, False), (0, True)],
)
def test_mouseClickEvent_leftButtonNearestPointBehavior(nearest, shouldAdd):
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem(x=[0, 1], y=[0, 1], symbol="o")
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.LeftButton
    event.scenePos.return_value = QPointF(1, 1)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(1, 1)),
        mock.patch.object(viewBox, "getCurveIndex", return_value=None),
        mock.patch.object(viewBox, "getNearestPointIndex", return_value=nearest),
        mock.patch.object(viewBox, "addUpdate") as addUpdate,
    ):
        viewBox.mouseClickEvent(event)
    assert addUpdate.called is shouldAdd
    event.accept.assert_called_once_with()


def test_mouseClickEvent_unknownButtonIgnoresEvent():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    event = mock.MagicMock()
    event.button.return_value = Qt.MouseButton.MiddleButton
    event.scenePos.return_value = QPointF(0, 0)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(0, 0)),
        mock.patch.object(viewBox.plotDataItem.scatter, "pointsAt", return_value=[]),
    ):
        viewBox.mouseClickEvent(event)
    event.ignore.assert_called_once_with()


def test_mouseDoubleClickEvent_withPlotDataReturns():
    viewBox = CustomViewBox()
    viewBox.plotDataItem = pg.PlotDataItem()
    event = mock.MagicMock()
    with mock.patch.object(viewBox, "callbackMDC") as callback:
        viewBox.mouseDoubleClickEvent(event)
    callback.assert_not_called()


def test_mouseDoubleClickEvent_withoutPlotDataCallsCallback():
    viewBox = CustomViewBox()
    event = mock.MagicMock()
    event.scenePos.return_value = QPointF(1, 2)
    with (
        mock.patch.object(viewBox, "mapSceneToView", return_value=QPointF(3, 4)),
        mock.patch.object(viewBox, "callbackMDC") as callback,
    ):
        viewBox.mouseDoubleClickEvent(event)
    callback.assert_called_once_with(event, QPointF(3, 4))
