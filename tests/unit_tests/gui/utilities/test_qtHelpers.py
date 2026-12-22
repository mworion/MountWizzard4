# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import os
import pytest
from mw4.gui.utilities.qtHelpers import (
    changeStyleDynamic,
    clickable,
    findIndexValue,
    getTabAndIndex,
    getTabIndex,
    guiSetText,
    img2pixmap,
    positionCursorInTable,
    setPixmapAlpha,
    setTabAndIndex,
    svg2icon,
    svg2pixmap,
)
from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QComboBox,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QWidget,
)
from skyfield.api import Angle


@pytest.fixture(autouse=True, scope="module")
def function(qapp):
    yield


def test_changeStyleDynamic_adds_property_style():
    changeStyleDynamic(QLineEdit(), "color", "red")


def test_changeStyleDynamic_updates_existing_property_style():
    butt = QLineEdit()
    changeStyleDynamic(butt, "color", "red")
    changeStyleDynamic(butt, "color", "red")


def test_findIndexValue_empty_combobox():
    ui = QComboBox()
    ui.addItem("")
    val = findIndexValue(ui=ui, searchString="dome")
    assert val == 0


def test_findIndexValue_exact_match():
    ui = QComboBox()
    ui.addItem("dome")
    ui.addItem("test")
    val = findIndexValue(ui=ui, searchString="dome")
    assert val == 0


def test_findIndexValue_relative_match():
    ui = QComboBox()
    ui.addItem("dome")
    ui.addItem("indi")
    val = findIndexValue(ui=ui, searchString="indi")
    assert val == 1


def test_findIndexValue_indi_match():
    ui = QComboBox()
    ui.addItem("dome")
    ui.addItem("test")
    ui.addItem("indi - test")
    val = findIndexValue(ui=ui, searchString="indi")
    assert val == 2


def test_findIndexValue_relaxed_match():
    ui = QComboBox()
    ui.addItem("dome")
    ui.addItem("test")
    ui.addItem("indi - test")
    val = findIndexValue(ui=ui, searchString="indi", relaxed=True)
    assert val == 2


def test_findIndexValue_unknown_match():
    ui = QComboBox()
    val = findIndexValue(ui=ui, searchString="indi")
    assert val == 0


def test_guiSetText_none_clears_text():
    pb = QLineEdit()
    guiSetText(pb, "3.0f", None)
    assert pb.text() == ""


def test_guiSetText_integer_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "3.0f", 100)
    assert pb.text() == "100"


def test_guiSetText_hour_angle_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "HSTR", Angle(hours=10))
    assert pb.text() == "10:00:00"


def test_guiSetText_declination_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "DSTR", Angle(degrees=90))
    assert pb.text() == "+90:00:00"


def test_guiSetText_hour_angle_decimal_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "H2.2f", Angle(hours=12))
    assert pb.text() == "12.00"


def test_guiSetText_declination_decimal_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "D+2.2f", Angle(degrees=90))
    assert pb.text() == "+90.00"


def test_guiSetText_east_direction_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "s", "E")
    assert pb.text() == "EAST"


def test_guiSetText_west_direction_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "s", "W")
    assert pb.text() == "WEST"


def test_guiSetText_true_switch_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "s", True)
    assert pb.text() == "ON"


def test_guiSetText_false_switch_formats_text():
    pb = QLineEdit()
    guiSetText(pb, "s", False)
    assert pb.text() == "OFF"


def test_clickable_installs_mouse_filter():
    widget = QLineEdit()
    clickable(widget=widget)


def test_clickable_registers_mouse_release():
    widget = QLineEdit()
    clickable(widget=widget)
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton)


def test_clickable_handles_mouse_release_at_origin():
    widget = QLineEdit()
    clickable(widget=widget)
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, pos=QPoint(0, 0))


def test_clickable_handles_mouse_move():
    widget = QLineEdit()
    clickable(widget=widget)
    QTest.mouseMove(widget, pos=QPoint(0, 0))


def test_clickable_allows_multiple_filters():
    widget = QLineEdit()
    clickable(widget=widget)
    clickable(widget=widget)
    filters = [
        c for c in widget.findChildren(QObject) if type(c).__name__ == "MouseClickEventFilter"
    ]
    assert len(filters) == 2


def test_clickable_ignores_release_outside_widget():
    widget = QLineEdit()
    clickable(widget=widget)
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, pos=QPoint(-50, -50))


def test_img2pixmap_png_returns_pixmap(function):
    img = img2pixmap(os.getcwd() + "/tests/testData/altitude.png")
    assert isinstance(img, QPixmap)


def test_img2pixmap_duplicate_png_returns_pixmap(function):
    img = img2pixmap(os.getcwd() + "/tests/testData/altitude.png")
    assert isinstance(img, QPixmap)


def test_svg2pixmap(function):
    img = svg2pixmap(os.getcwd() + "/tests/testData/choose.svg", [255, 255, 255])
    assert isinstance(img, QPixmap)


def test_svg2icon_returns_icon(function):
    val = svg2icon(os.getcwd() + "/tests/testData/choose.svg", [255, 255, 255])
    assert isinstance(val, QIcon)


def test_getTabAndIndex(function):
    widget = QTabWidget()
    w = QWidget()
    w.setObjectName("test")
    widget.addTab(w, "test")
    w = QWidget()
    w.setObjectName("test1")
    widget.addTab(w, "test1")

    config = {"test": 1}
    getTabAndIndex(widget, config, "test1")


def test_getTabIndex(function):
    widget = QTabWidget()
    w = QWidget()
    w.setObjectName("test")
    widget.addTab(w, "test")
    w = QWidget()
    w.setObjectName("test1")
    widget.addTab(w, "test1")
    index = getTabIndex(widget, "test1")
    assert index == 1


def test_getTabIndex_unknownName(function):
    widget = QTabWidget()
    assert getTabIndex(widget, "unknown") == -1


def test_setTabAndIndex_integer_config_selects_tab(function):
    widget = QTabWidget()
    config = {"test": 0}
    setTabAndIndex(widget, config, "test")


def test_setTabAndIndex_dictionary_config_selects_tab(function):
    widget = QTabWidget()
    widget.addTab(QWidget(), "test")
    widget.addTab(QWidget(), "tes1")
    config = {"test": {"00": "test", "01": None}}
    setTabAndIndex(widget, config, "test")


def test_positionCursorInTable_matches_table_text(function):
    widget = QTableWidget()
    widget.setColumnCount(2)
    widget.setRowCount(2)
    widget.setItem(0, 0, QTableWidgetItem("test"))
    widget.setItem(1, 0, QTableWidgetItem("test1"))
    widget.setItem(0, 1, QTableWidgetItem("test2"))
    widget.setItem(1, 1, QTableWidgetItem("test3"))
    positionCursorInTable(widget, "test")
    assert widget.currentRow() == 0
    assert widget.currentColumn() == 0


def test_positionCursorInTable_unknown_text_clears_cursor(function):
    widget = QTableWidget()
    widget.setColumnCount(2)
    widget.setRowCount(2)
    widget.setItem(0, 0, QTableWidgetItem("test"))
    widget.setItem(1, 0, QTableWidgetItem("test1"))
    widget.setItem(0, 1, QTableWidgetItem("test2"))
    widget.setItem(1, 1, QTableWidgetItem("test3"))
    positionCursorInTable(widget, "asdf")
    assert widget.currentRow() == -1
    assert widget.currentColumn() == -1


def test_setPixmapAlpha_red_pixmap_preserves_size():
    pixmap = QPixmap(100, 100)
    pixmap.fill(QColor("red"))
    result = setPixmapAlpha(pixmap, 0.5)
    assert isinstance(result, QPixmap)
    assert result.width() == 100
    assert result.height() == 100


def test_setPixmapAlpha_blue_pixmap_preserves_size():
    pixmap = QPixmap(50, 75)
    pixmap.fill(QColor("blue"))
    result = setPixmapAlpha(pixmap, 0.75)
    assert isinstance(result, QPixmap)
    assert result.width() == 50
    assert result.height() == 75


def test_setPixmapAlpha_zero_alpha_preserves_size():
    pixmap = QPixmap(100, 100)
    pixmap.fill(QColor("green"))
    result = setPixmapAlpha(pixmap, 0.0)
    assert isinstance(result, QPixmap)
    assert result.width() == 100
    assert result.height() == 100


def test_setPixmapAlpha_full_alpha_preserves_size():
    pixmap = QPixmap(100, 100)
    pixmap.fill(QColor("yellow"))
    result = setPixmapAlpha(pixmap, 1.0)
    assert isinstance(result, QPixmap)
    assert result.width() == 100
    assert result.height() == 100


def test_setPixmapAlpha_black_pixmap_preserves_size():
    pixmap = QPixmap(200, 150)
    pixmap.fill(QColor("black"))
    result = setPixmapAlpha(pixmap, 0.5)
    assert isinstance(result, QPixmap)
    assert result.size() == pixmap.size()
