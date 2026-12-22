# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
import pytest
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtCore import QCoreApplication, Qt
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


def test_saveWindowAsPNG_captures_widget(function, makeApp):
    class Save:
        @staticmethod
        def save(a):
            return

    window = QWidget()
    window.app = makeApp()
    window.log = logging.getLogger("MW4")
    with mock.patch.object(QWidget, "grab", return_value=Save()):
        function.saveWindowAsPNG(window)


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


def test_keyPressEvent_f10_saves_window(function):
    class Key:
        @staticmethod
        def key():
            return 16777268

    with mock.patch.object(function, "saveWindowAsPNG"):
        function.keyPressEvent(Key())


def test_keyPressEvent_f11_saves_all_windows(function):
    class Key:
        @staticmethod
        def key():
            return 16777269

    with mock.patch.object(function, "saveAllWindowsAsPNG"):
        function.keyPressEvent(Key())


def test_keyPressEvent_other_key_passes_to_qt(function):
    class Key:
        @staticmethod
        def key():
            return 1

    with mock.patch.object(QWidget, "keyPressEvent"):
        function.keyPressEvent(Key())


def test_changeEvent_window_state_change_updates_title(function):
    from PySide6.QtCore import QEvent

    class MockEvent:
        @staticmethod
        def type():
            return QEvent.Type.WindowStateChange

        @staticmethod
        def accept():
            pass

    with (
        mock.patch.object(function, "windowState", return_value=0),
        mock.patch.object(function.titleBar, "windowStateChanged"),
        mock.patch.object(QMainWindow, "changeEvent"),
    ):
        function.changeEvent(MockEvent())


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


def test_wIcon_loads_named_icon(function):
    ui = QPushButton()
    function.wIcon(ui, "load")


def test_setPositionWindow_applies_saved_geometry(function):
    config = {"winPosX": 100, "winPosY": 100, "height": 400, "width": 600}
    function.setPositionWindow(config)


def test_setPositionWindow_applies_default_size(function):
    config = {"height": 300, "width": 500}
    function.setPositionWindow(config)


def test_positionWindow_linux_maximized(function):
    """Test setPositionWindow on Linux with maximized window dimensions."""
    max_height = function.maximumHeight()
    max_width = function.maximumWidth()
    config = {"height": max_height, "width": max_width}
    with patchPlatform("Linux"):
        function.setPositionWindow(config)


def test_positionWindow_macos_maximized(function):
    """Test setPositionWindow on macOS with maximized window dimensions."""
    max_height = function.maximumHeight()
    max_width = function.maximumWidth()
    config = {"height": max_height, "width": max_width}
    with patchPlatform("Darwin"):
        function.setPositionWindow(config)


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


def test_setWindowTitle_updates_title_bar(function):
    function.setWindowTitle("Test Window")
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
