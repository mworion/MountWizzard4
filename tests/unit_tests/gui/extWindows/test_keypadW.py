# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pytest
from mw4.gui.extWindows.keypadW import KeypadWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def keypad_window(qapp, makeApp):
    """Create a KeypadWindow instance for testing."""
    window = KeypadWindow(app=makeApp(), title="Keypad")
    with mock.patch.object(window, "show"):
        yield window
        QApplication.processEvents()


# Tests for __init__ method


def test_init_connects_mountConnected_to_startKeypad(keypad_window):
    """Test mountIsUp signal is connected to startKeypad in init."""
    keypad_window.keypad.ws = None
    with (
        mock.patch("mw4.gui.extWindows.keypadW.startWorker") as mock_start_worker,
        mock.patch.object(keypad_window, "clearDisplay"),
        mock.patch.object(keypad_window, "writeTextRow"),
    ):
        keypad_window.app.dReg.mount.signals.mountIsUp.emit(True)
        mock_start_worker.assert_called()
    mock_start_worker.assert_called()


# Tests for initConfig method


def test_initConfig_appliesStoredPosition(keypad_window):
    config = {"winPosX": 10, "winPosY": 20}
    with (
        mock.patch.dict(keypad_window.app.config, {"WindowKeypad": config}),
        mock.patch.object(keypad_window, "setPositionWindow") as setPosition,
    ):
        keypad_window.initConfig()
    setPosition.assert_called_once_with(config)
    # Should not raise any exceptions


# Tests for storeConfig method


def test_storeConfig_creates_config_entry(keypad_window):
    """Test storeConfig creates WindowKeypad entry."""
    if "WindowKeypad" in keypad_window.app.config:
        del keypad_window.app.config["WindowKeypad"]

    keypad_window.storeConfig()
    assert "WindowKeypad" in keypad_window.app.config


def test_storeConfig_preserves_existing_config(keypad_window):
    """Test storeConfig preserves existing configuration."""
    keypad_window.app.config["WindowKeypad"] = {}
    keypad_window.storeConfig()
    assert isinstance(keypad_window.app.config["WindowKeypad"], dict)


# Tests for closeEvent method


def test_closeEvent_calls_cleanup_on_close(keypad_window):
    """Test closeEvent calls storeConfig and closeWebsocket."""
    with (
        mock.patch.object(keypad_window, "storeConfig") as mock_store,
        mock.patch.object(keypad_window.keypad, "closeWebsocket") as mock_close,
        mock.patch.object(keypad_window, "setupButtons"),
        mock.patch.object(MWidget, "closeEvent"),
        mock.patch.object(keypad_window.threadPool, "waitForDone"),
    ):
        keypad_window.showWindow()
        keypad_window.closeEvent(QCloseEvent)
        mock_store.assert_called()
        mock_close.assert_called()


# Tests for keyPressEvent method


def test_keyPressEvent_sendsCharacterDuringInput(keypad_window):
    event = mock.Mock(**{"key.return_value": ord("a"), "type.return_value": 6})
    with (
        mock.patch.object(keypad_window, "inputActive", True),
        mock.patch.object(MWidget, "keyPressEvent") as parentEvent,
        mock.patch.object(keypad_window.keypad, "send") as send,
    ):
        keypad_window.keyPressEvent(event)
    assert [call.args[0][:3] for call in send.call_args_list] == [[2, 6, 13], [2, 5, 13]]
    parentEvent.assert_called_once_with(event)
    # Verify no exceptions raised


@pytest.mark.parametrize(
    ("key", "keyCode"),
    [(Qt.Key.Key_0, 82), (Qt.Key.Key_Escape, 84), (Qt.Key.Key_Return, 106)],
)
def test_keyPressEvent_sendsKeyDownAndUpWithoutInput(keypad_window, key, keyCode):
    event = mock.Mock(**{"key.return_value": key.value, "type.return_value": 6})
    with (
        mock.patch.object(keypad_window, "inputActive", False),
        mock.patch.object(MWidget, "keyPressEvent"),
        mock.patch.object(keypad_window.keypad, "send") as send,
    ):
        keypad_window.keyPressEvent(event)
    assert [call.args[0][:3] for call in send.call_args_list] == [[2, 6, keyCode], [2, 5, keyCode]]
    # Verify no exceptions raised

    # Verify no exceptions raised

    # Verify no exceptions raised


@pytest.mark.parametrize(
    ("key", "eventType"), [(Qt.Key.Key_Control, 6), (Qt.Key.Key_0, 7)], ids=["control", "release"]
)
def test_keyPressEvent_sendsNothingForOtherEvents(keypad_window, key, eventType):
    event = mock.Mock(**{"key.return_value": key.value, "type.return_value": eventType})
    with (
        mock.patch.object(keypad_window, "inputActive", False),
        mock.patch.object(MWidget, "keyPressEvent") as parentEvent,
        mock.patch.object(keypad_window.keypad, "send") as send,
    ):
        keypad_window.keyPressEvent(event)
    send.assert_not_called()
    parentEvent.assert_called_once_with(event)
    # Verify no exceptions raised


# Tests for showWindow method


def test_showWindow_initializes_ui_and_starts_keypad(keypad_window):
    """Test showWindow initializes UI and starts keypad."""
    keypad_window.app.mount.setting.webInterfaceStat = False
    with (
        mock.patch.object(keypad_window, "setupButtons") as mock_setup,
        mock.patch.object(keypad_window, "startKeypad") as mock_start,
        mock.patch.object(keypad_window.app.mount.setting, "setWebInterface", return_value=False),
    ):
        keypad_window.showWindow()
        mock_setup.assert_called()
        mock_start.assert_called()


# Tests for colorChange method


def test_colorChange_clears_graphics(keypad_window):
    """Test colorChange clears graphics when theme changes."""
    with mock.patch.object(keypad_window, "clearGraphics") as mock_clear:
        keypad_window.colorChange()
        mock_clear.assert_called_once()


# Tests for setupButtons method


def test_setupButtons_connectsEveryButtonWithItsName(keypad_window):
    with (
        mock.patch.object(keypad_window, "buttonPressed") as pressed,
        mock.patch.object(keypad_window, "buttonReleased") as released,
    ):
        keypad_window.setupButtons()
        for button in keypad_window.buttons.values():
            button.pressed.emit()
            button.released.emit()
    names = [mock.call(name) for name in keypad_window.buttons]
    assert pressed.call_args_list == names
    assert released.call_args_list == names
    # Verify buttons are properly connected (no exception means success)


# Tests for startKeypad method


def test_startKeypad_already_connected_skips(keypad_window):
    """Test startKeypad returns early if websocket already exists."""
    keypad_window.keypad.ws = mock.Mock()
    with (
        mock.patch("mw4.gui.extWindows.keypadW.startWorker") as mock_start_worker,
        mock.patch.object(keypad_window, "clearDisplay") as mock_clear,
    ):
        keypad_window.startKeypad()
        mock_clear.assert_not_called()
        mock_start_worker.assert_not_called()
    keypad_window.keypad.ws = None


def test_startKeypad_initializes_display(keypad_window):
    """Test startKeypad initializes display with connecting message."""
    keypad_window.keypad.ws = None
    with (
        mock.patch.object(keypad_window, "clearDisplay") as mock_clear,
        mock.patch.object(keypad_window, "writeTextRow") as mock_write,
    ):
        keypad_window.startKeypad()
        mock_clear.assert_called_once()
        mock_write.assert_called_once_with(2, "Connecting ...")


def test_startKeypad_creates_worker(keypad_window):
    """Test startKeypad creates and starts worker thread."""
    keypad_window.worker = None

    with (
        mock.patch("mw4.gui.extWindows.keypadW.startWorker") as mock_start_worker,
        mock.patch.object(keypad_window, "clearDisplay"),
        mock.patch.object(keypad_window, "writeTextRow"),
    ):
        keypad_window.startKeypad()
        mock_start_worker.assert_called_once()
        args = mock_start_worker.call_args[0]
        assert args[0] is None  # self.worker
        assert args[1] == keypad_window.threadPool
        assert args[2] == keypad_window.keypad.runnerWebsocket
        assert args[3] == (
            keypad_window.app.dReg.mount.instance.config.hostAddress,
            keypad_window.app.dReg.mount.instance.config.port,
        )


# Tests for buttonPressed method


@pytest.mark.parametrize(("method", "action"), [("buttonPressed", 6), ("buttonReleased", 5)])
def test_buttonEvents_sendKeyCode(keypad_window, method, action):
    with mock.patch.object(keypad_window.keypad, "send") as send:
        getattr(keypad_window, method)("key_0")
    send.assert_called_once()
    assert send.call_args.args[0][:3] == [2, action, 82]


# Tests for writeTextRow method


@pytest.mark.parametrize("row", [-1, 5])
def test_writeTextRow_ignoresInvalidRow(keypad_window, row):
    before = [label.text() for label in keypad_window.rows]
    keypad_window.writeTextRow(row, "invalid")
    assert [label.text() for label in keypad_window.rows] == before
    # Should return early without writing


def test_writeTextRow_valid_row(keypad_window):
    """Test writeTextRow writes text to valid row."""
    keypad_window.writeTextRow(1, ">")
    assert keypad_window.rows[1].text() == ">"


def test_writeTextRow_text_written(keypad_window):
    """Test writeTextRow sets text on row widget."""
    keypad_window.writeTextRow(1, "fsjgfdjhsfg")
    assert keypad_window.rows[1].text() == "fsjgfdjhsfg"


def test_writeTextRow_last_row_with_text_clears_graphics(keypad_window):
    """Test writeTextRow clears graphics when writing to row 4."""
    with mock.patch.object(keypad_window, "clearGraphics") as mock_clear:
        keypad_window.writeTextRow(4, "fsjgfdjhsfg")
        mock_clear.assert_called_once()


# Tests for clearGraphics method


def test_clearGraphics_resets_graphics_and_redraws(keypad_window):
    """Test clearGraphics resets graphics array and redraws display."""
    with mock.patch.object(keypad_window, "drawGraphics") as mock_draw:
        keypad_window.clearGraphics()
        mock_draw.assert_called_once()
        assert keypad_window.graphics.shape == (64, 128, 4)


# Tests for clearDisplay method


def test_clearDisplay_clears_all_rows_and_graphics(keypad_window):
    """Test clearDisplay clears all text rows and graphics."""
    with mock.patch.object(keypad_window, "clearGraphics"):
        keypad_window.clearDisplay()
        for row in keypad_window.rows:
            assert row.text() == ""
        assert keypad_window.inputActive is False


# Tests for clearCursor method


def test_clearCursor_hides_cursor_and_disables_input(keypad_window):
    """Test clearCursor hides cursor and sets inputActive to False."""
    keypad_window.inputActive = True
    keypad_window.clearCursor()
    assert keypad_window.inputActive is False
    assert not keypad_window.ui.cursor.isVisible()


# Tests for setCursorPos method


def test_setCursorPos_enables_input_and_positions_cursor(keypad_window):
    """Test setCursorPos positions cursor and enables input."""
    keypad_window.setCursorPos(1, 1)
    assert keypad_window.inputActive is True
    # Cursor position is set but visibility depends on widget state


# Tests for drawGraphics method


def test_drawGraphics_renders_graphics_to_pixmap(keypad_window):
    """Test drawGraphics renders graphics buffer to pixmap."""
    keypad_window.drawGraphics()
    # Verify pixmap is set (no exception means success)
    assert keypad_window.ui.graphics.pixmap() is not None


# Tests for buildGraphics method


def test_buildGraphics_writesChunkAtPosition(keypad_window):
    keypad_window.clearGraphics()
    expected = np.zeros([64, 128, 4], dtype=np.uint8)
    expected[8:16, 24:36] = 255
    keypad_window.buildGraphics(np.full([8, 12, 4], 255, dtype=np.uint8), 8, 24)
    np.testing.assert_array_equal(keypad_window.graphics, expected)
    # Verify graphics buffer is updated
