# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
import re
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMainWindow,
    QPushButton,
    QWidget,
)
from tests.unit_tests.unitTestAddOns.platformStub import patchPlatform
from types import SimpleNamespace
from typing import ClassVar
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    window = MWidget()
    window.app = makeApp()
    window.ui = Ui_MainWindow()
    window.ui.setupUi(window)
    yield window
    QCoreApplication.processEvents()


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Satellite Map", "Satellite_Map"),
        ("Imaging:   m31.fits", "Imaging_m31.fits"),
        ("Satellite SL-16 R/B", "Satellite_SL-16_R_B"),
    ],
)
def test_saveWindowAsPNG_usesTitleAsValidFileName(function, tmp_path, title, name):
    function.setWindowTitle(title)
    with mock.patch.dict(function.app.mwGlob, {"logDir": tmp_path}):
        function.saveWindowAsPNG(function)
    (file,) = tmp_path.iterdir()
    assert re.fullmatch(r"\d{4}(-\d{2}){5}-\d{6}-" + re.escape(name) + r"\.png", file.name)


def test_saveAllWindowsAsPNG_keepsWindowsWithSameTitle(function, tmp_path):
    function.setWindowTitle("Satellite ISS")
    windows = {"map": SimpleNamespace(instance=function)}
    function.app.mainW.externalWindows = SimpleNamespace(uiWindows=windows)
    with mock.patch.dict(function.app.mwGlob, {"logDir": tmp_path}):
        function.saveAllWindowsAsPNG(function)
    assert len(list(tmp_path.iterdir())) == 2


def test_saveAllWindowsAsPNG_captures_visible_windows(function, makeApp):
    class ExternalWindows:
        uiWindows: ClassVar = {
            "test1": SimpleNamespace(instance=None),
            "test2": SimpleNamespace(instance=function),
        }

    window = QWidget()
    window.app = makeApp()
    window.app.mainW.externalWindows = ExternalWindows()

    with mock.patch.object(function, "saveWindowAsPNG") as save:
        function.saveAllWindowsAsPNG(window)
    assert save.call_args_list == [mock.call(window), mock.call(function)]


@pytest.mark.parametrize(
    ("key", "target"),
    [
        (Qt.Key.Key_F5, "saveWindowAsPNG"),
        (Qt.Key.Key_F6, "saveAllWindowsAsPNG"),
        (Qt.Key.Key_A, "keyPressEvent"),
    ],
)
def test_keyPressEvent_callsOnlyMatchingHandler(function, key, target):
    event = mock.Mock(**{"key.return_value": key})
    with (
        mock.patch.object(function, "saveWindowAsPNG") as saveWindow,
        mock.patch.object(function, "saveAllWindowsAsPNG") as saveAll,
        mock.patch.object(QMainWindow, "keyPressEvent") as parentEvent,
    ):
        function.keyPressEvent(event)
    calls = {
        "saveWindowAsPNG": saveWindow.call_args_list,
        "saveAllWindowsAsPNG": saveAll.call_args_list,
        "keyPressEvent": parentEvent.call_args_list,
    }
    assert calls.pop(target) == [mock.call(event if target == "keyPressEvent" else function)]
    assert not any(calls.values())


@pytest.mark.parametrize(
    ("eventType", "updates"),
    [(QEvent.Type.WindowStateChange, 1), (QEvent.Type.FontChange, 0)],
)
def test_changeEvent_updatesTitleBarOnlyForWindowState(function, eventType, updates):
    event = mock.Mock(**{"type.return_value": eventType})
    state = Qt.WindowState.WindowMaximized
    with (
        mock.patch.object(function, "windowState", return_value=state),
        mock.patch.object(function.titleBar, "windowStateChanged") as stateChanged,
        mock.patch.object(QMainWindow, "changeEvent") as parentEvent,
    ):
        function.changeEvent(event)
    assert stateChanged.call_args_list == [mock.call(state)] * updates
    parentEvent.assert_called_once_with(event)
    event.accept.assert_called_once_with()


def test_getEdges_right_edge(function):
    """Test getEdges for right edge only."""
    from PySide6.QtCore import QPoint

    pos = QPoint(function.width() - 5, 100)
    edges = function.getEdges(pos)
    assert edges & Qt.Edge.RightEdge


def test_getEdges_bottom_edge(function):
    """Test getEdges for bottom edge only."""
    from PySide6.QtCore import QPoint

    pos = QPoint(100, function.height() - 5)
    edges = function.getEdges(pos)
    assert edges & Qt.Edge.BottomEdge


def test_getEdges_bottom_right_corner(function):
    """Test getEdges for bottom-right corner."""
    from PySide6.QtCore import QPoint

    pos = QPoint(function.width() - 5, function.height() - 5)
    edges = function.getEdges(pos)
    assert edges == (Qt.Edge.BottomEdge | Qt.Edge.RightEdge)


def test_getEdges_center(function):
    """Test getEdges for center (no edges)."""
    from PySide6.QtCore import QPoint

    pos = QPoint(100, 100)
    edges = function.getEdges(pos)
    assert edges == Qt.Edge(0)


def test_setResizeCursorShape_without_edges_clears_shape(function):
    """Test setResizeCursorShape with no edges when no resize shape set."""
    function.cursorHasResizeShape = False
    function.setResizeCursorShape(Qt.Edge(0))
    assert function.cursorHasResizeShape is False


def test_setResizeCursorShape_zero_edges_clears_existing_shape(function):
    """Test setResizeCursorShape with no edges resets existing resize shape."""
    function.cursorHasResizeShape = True
    function.setResizeCursorShape(Qt.Edge(0))
    assert function.cursorHasResizeShape is False


def test_setResizeCursorShape_bottom_right_sets_diagonal_shape(function):
    """Test setResizeCursorShape with right and bottom edge."""
    function.setResizeCursorShape(Qt.Edge.BottomEdge | Qt.Edge.RightEdge)
    assert function.cursorHasResizeShape is True
    assert function.cursor().shape() == Qt.CursorShape.SizeFDiagCursor


def test_setResizeCursorShape_right_edge_sets_horizontal_shape(function):
    """Test setResizeCursorShape with right edge only."""
    function.setResizeCursorShape(Qt.Edge.RightEdge)
    assert function.cursorHasResizeShape is True
    assert function.cursor().shape() == Qt.CursorShape.SizeHorCursor


def test_setResizeCursorShape_bottom_edge_sets_vertical_shape(function):
    """Test setResizeCursorShape with bottom edge only."""
    function.setResizeCursorShape(Qt.Edge.BottomEdge)
    assert function.cursorHasResizeShape is True
    assert function.cursor().shape() == Qt.CursorShape.SizeVerCursor


def test_eventFilter_leave_event(function):
    """Test eventFilter for leave event."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    event = QMouseEvent(
        QMouseEvent.Type.Leave,
        QPointF(0, 0),
        QPointF(0, 0),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    result = function.eventFilter(function, event)
    assert result is False


def test_eventFilter_hover_leave_event(function):
    """Test eventFilter for hover leave event."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    event = QMouseEvent(
        QMouseEvent.Type.HoverLeave,
        QPointF(0, 0),
        QPointF(0, 0),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    result = function.eventFilter(function, event)
    assert result is False


def test_eventFilter_mouse_move_inside_rect(function):
    """Test eventFilter for mouse move inside window."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    # Use coordinates in the middle of the window
    event = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(50, 50),
        function.mapToGlobal(QPointF(50, 50).toPoint()),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    result = function.eventFilter(function, event)
    assert result is False


def test_eventFilter_mouse_move_outside_rect(function):
    """Test eventFilter for mouse move outside window."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    # Simulate a position that would be outside the window bounds
    event = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(-100, -100),
        QPointF(-100, -100),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    result = function.eventFilter(function, event)
    assert result is False


def test_eventFilter_mouse_button_press_without_edges(function):
    """Test eventFilter for mouse button press away from resize area."""
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtCore import Qt as QtCore
    from PySide6.QtGui import QMouseEvent

    event = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(100, 100),
        function.mapToGlobal(QPoint(100, 100)),
        QtCore.MouseButton.LeftButton,
        QtCore.MouseButton.LeftButton,
        QtCore.KeyboardModifier.NoModifier,
    )
    result = function.eventFilter(function, event)
    assert result is False


def test_eventFilter_mouse_button_press_with_edges(function):
    """Test eventFilter for mouse button press at resize area."""
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtCore import Qt as QtCore
    from PySide6.QtGui import QMouseEvent

    # Create event at bottom-right corner
    corner_x = function.width() - 5
    corner_y = function.height() - 5

    event = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(corner_x, corner_y),
        function.mapToGlobal(QPoint(corner_x, corner_y)),
        QtCore.MouseButton.LeftButton,
        QtCore.MouseButton.LeftButton,
        QtCore.KeyboardModifier.NoModifier,
    )

    # Mock windowHandle to avoid None issue in tests
    with mock.patch.object(function, "windowHandle") as mock_window:
        mock_window.return_value = mock.MagicMock()
        result = function.eventFilter(function, event)
        assert result is True


def test_wIcon_setsIconSizeAndAlignment(function):
    ui = QPushButton()
    function.wIcon(ui, "load")
    assert not ui.icon().isNull()
    assert ui.iconSize() == QSize(16, 16)
    assert ui.property("alignLeft") is True


def test_setPositionWindow_appliesStoredGeometry(function):
    with (
        mock.patch.object(function, "resize") as resize,
        mock.patch.object(function, "move") as move,
    ):
        function.setPositionWindow({"winPosX": 100, "winPosY": 120, "height": 400, "width": 600})
    resize.assert_called_once_with(600, 400)
    move.assert_called_once_with(100, 120)


def test_setPositionWindow_centersWithoutStoredPosition(function):
    geometry = QGuiApplication.primaryScreen().availableGeometry()
    with (
        mock.patch.object(function, "resize") as resize,
        mock.patch.object(function, "move") as move,
    ):
        function.setPositionWindow({"height": 300, "width": 500})
    resize.assert_called_once_with(500, 300)
    move.assert_called_once_with(geometry.width() // 2 - 250, geometry.height() // 2 - 150)


@pytest.mark.parametrize(
    ("platform", "state"),
    [
        ("Linux", Qt.WindowState.WindowNoState),
        ("Windows", Qt.WindowState.WindowNoState),
        ("Darwin", Qt.WindowState.WindowMaximized),
    ],
)
def test_setPositionWindow_maximizesOnlyOnMac(function, platform, state):
    config = {"height": function.maximumHeight(), "width": function.maximumWidth()}
    with (
        patchPlatform(platform),
        mock.patch.object(function, "setWindowState") as setWindowState,
        mock.patch.object(function, "resize"),
        mock.patch.object(function, "move"),
    ):
        function.setPositionWindow(config)
    setWindowState.assert_called_once_with(state)


def test_getPositionWindow_returns_visible_geometry(function):
    config = {}
    result = function.getPositionWindow(config)
    assert "winPosX" in result
    assert "winPosY" in result
    assert "height" in result
    assert "width" in result
    assert result["winPosX"] >= 0
    assert result["winPosY"] >= 0
    assert result["height"] > 0
    assert result["width"] > 0


def test_setWindowTitle_updatesTitleBarAndNativeTitle(function):
    function.setWindowTitle("Test Window")
    assert function.windowTitle() == "Test Window"
    assert function.titleBar.title.text() == "Test Window"


def test_setNoFocus_disables_direct_children(function):
    """Test setNoFocus sets NoFocus policy on all children."""
    parent_widget = QWidget()
    child1 = QPushButton(parent_widget)
    child2 = QPushButton(parent_widget)
    child1.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    child2.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    MWidget.setNoFocus(parent_widget)

    assert child1.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert child2.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_setNoFocus_disables_nested_children(function):
    """Test setNoFocus with nested children."""
    parent_widget = QWidget()
    child1 = QWidget(parent_widget)
    grandchild = QPushButton(child1)
    grandchild.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    MWidget.setNoFocus(parent_widget)

    assert grandchild.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert child1.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_closeEvent_deletes_widget_and_accepts(function):
    """Test closeEvent calls deleteLater and accepts event."""
    from PySide6.QtGui import QCloseEvent

    mock_event = mock.MagicMock(spec=QCloseEvent)
    with mock.patch.object(function, "deleteLater") as mock_delete:
        function.closeEvent(mock_event)
        mock_delete.assert_called_once()
        mock_event.accept.assert_called_once()
