# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import pytest
import re
from mw4.gui.extWindows.messageW import MessageWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = MessageWindow(app=makeApp(), title="Message")
    yield func
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


def test_init_usesSuppliedWindowTitle(makeApp, qtbot):
    window = MessageWindow(app=makeApp(), title="Custom messages")
    qtbot.addWidget(window)
    assert window.titleBar.title.text() == "Custom messages"


@pytest.mark.parametrize(
    ("config", "expected"),
    [({}, {}), ({"WindowMessage": {"x": 12}}, {"x": 12})],
)
def test_initConfig_loadsWindowConfiguration(function, config, expected):
    function.app.config.clear()
    function.app.config.update(config)
    with mock.patch.object(function, "setPositionWindow") as setPositionWindow:
        function.initConfig()
    setPositionWindow.assert_called_once_with(expected)


@pytest.mark.parametrize("existingConfig", [False, True])
def test_storeConfig_replacesWindowConfiguration(function, existingConfig):
    function.app.config.pop("WindowMessage", None)
    if existingConfig:
        function.app.config["WindowMessage"] = {"stale": True}

    def savePosition(config):
        config.update({"x": 12, "y": 34})

    with mock.patch.object(function, "getPositionWindow", side_effect=savePosition) as getPosition:
        function.storeConfig()

    getPosition.assert_called_once()
    assert function.app.config["WindowMessage"] == {"x": 12, "y": 34}


def test_closeEvent_storesConfigurationAndClosesBase(function):
    event = QCloseEvent()
    with (
        mock.patch.object(function, "getPositionWindow") as getPosition,
        mock.patch.object(MWidget, "closeEvent") as closeEvent,
    ):
        function.closeEvent(event)

    getPosition.assert_called_once()
    closeEvent.assert_called_once_with(event)
    assert "WindowMessage" in function.app.config


def test_showWindow_clearsTableAndConnectsMessageSignals(function):
    function.ui.messageTable.setRowCount(1)
    with mock.patch.object(function, "show") as show:
        function.showWindow()

    show.assert_called_once()
    assert function.ui.messageTable.rowCount() == 0
    assert [
        function.ui.messageTable.horizontalHeaderItem(column).text()
        for column in range(function.ui.messageTable.columnCount())
    ] == [" Time", " Source", " Type", "Message / Value"]

    function.app.messageQueue.put((1, "camera", "status", "ready"))
    function.app.timeMgr.update1s.emit()
    assert function.ui.messageTable.rowCount() == 1
    assert function.ui.messageTable.item(0, 3).text() == "ready"

    function.ui.messageTable.setRowCount(2)
    function.ui.clear.click()
    assert function.ui.messageTable.rowCount() == 0

    with mock.patch.object(function, "colorChange") as colorChange:
        function.app.signals.ui.colorChange.emit()
    colorChange.assert_called_once()


def test_updateListColors_colorsOnlyPopulatedCells(function):
    function.clearMessageTable()
    function.ui.messageTable.setRowCount(1)
    function.setMessageTableItem(0, 1, "camera", 2)
    function.setMessageTableItem(0, 3, "ready", 3)
    function.ui.messageTable.setItem(0, 2, None)

    function.updateListColors()

    assert function.ui.messageTable.item(0, 1).foreground() == function.messColor[0]
    assert function.ui.messageTable.item(0, 3).foreground() == function.messColor[0]
    assert function.ui.messageTable.item(0, 2) is None


def test_colorChange_appliesStyleAndRefreshesMessageColors(function):
    function.clearMessageTable()
    function.ui.messageTable.setRowCount(1)
    function.setMessageTableItem(0, 0, "12:00:00", 3)
    with mock.patch.object(function, "setStyleSheet") as setStyle:
        function.colorChange()

    setStyle.assert_called_once_with(function.mw4Style)
    assert len(function.messColor) == 4
    assert function.ui.messageTable.item(0, 0).foreground() == function.messColor[0]


def test_clearMessageTable_resetsRowsAndTablePresentation(function):
    function.ui.messageTable.setRowCount(2)

    function.clearMessageTable()

    table = function.ui.messageTable
    assert table.rowCount() == 0
    assert table.columnCount() == 4
    assert [table.horizontalHeaderItem(column).text() for column in range(table.columnCount())] == [
        " Time",
        " Source",
        " Type",
        "Message / Value",
    ]
    assert [table.columnWidth(column) for column in range(3)] == [75, 85, 150]
    assert table.horizontalHeader().defaultAlignment() == Qt.AlignmentFlag.AlignLeft
    assert table.verticalHeader().defaultSectionSize() == 16
    assert table.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff


@pytest.mark.parametrize(
    ("priority", "source"),
    [(0, "camera"), (1, "mount"), (2, ""), (3, "camera")],
)
def test_writeMessage_rendersQueuedMessageAndConsumesIt(function, priority, source):
    function.clearMessageTable()
    while not function.app.messageQueue.empty():
        function.app.messageQueue.get()
    function.app.messageQueue.put((priority, source, "status", "ready"))

    function.writeMessage()

    table = function.ui.messageTable
    assert table.rowCount() == 1
    if source:
        assert table.item(0, 0) is not None
        assert re.fullmatch(r"\d{2}:\d{2}:\d{2}", table.item(0, 0).text())
    else:
        assert table.item(0, 0) is None
    assert table.item(0, 1).text() == source
    assert table.item(0, 2).text() == "status"
    assert table.item(0, 3).text() == "ready"
    for column in range(1, 4):
        assert table.item(0, column).foreground() == function.messColor[priority]
    assert table.item(0, 1).textAlignment() == (
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    assert function.app.messageQueue.empty()
