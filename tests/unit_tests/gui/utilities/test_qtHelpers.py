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
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp):
    yield


def test_changeStyleDynamic_setsPropertyAndRepolishes():
    widget = mock.Mock(**{"property.return_value": "blue"})
    changeStyleDynamic(widget, "color", "red")
    widget.setProperty.assert_called_once_with("color", "red")
    widget.style.return_value.unpolish.assert_called_once_with(widget)
    widget.style.return_value.polish.assert_called_once_with(widget)


def test_changeStyleDynamic_skipsUnchangedValue():
    widget = mock.Mock(**{"property.return_value": "red"})
    changeStyleDynamic(widget, "color", "red")
    widget.setProperty.assert_not_called()
    widget.style.assert_not_called()


@pytest.mark.parametrize(
    ("items", "relaxed", "index"),
    [
        ([], False, 0),
        (["", "dome"], False, 0),
        (["dome", "indi"], False, 1),
        (["dome", "test", "indi - test"], False, 2),
        (["dome", "my indi"], False, 0),
        (["dome", "my indi"], True, 1),
    ],
    ids=["noItems", "notFound", "exact", "prefix", "innerTextStrict", "innerTextRelaxed"],
)
def test_findIndexValue_returnsMatchOrZero(items, relaxed, index):
    ui = QComboBox()
    ui.addItems(items)
    assert findIndexValue(ui=ui, searchString="indi", relaxed=relaxed) == index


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


@pytest.mark.parametrize(
    ("pos", "clicks"),
    [(QPoint(5, 5), 1), (QPoint(0, 0), 1), (QPoint(-50, -50), 0)],
    ids=["inside", "corner", "outside"],
)
def test_clickable_emitsWidgetForReleaseInside(pos, clicks):
    widget = QLineEdit()
    received = []
    clickable(widget=widget).connect(received.append)
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, pos=pos)
    assert received == [widget] * clicks


def test_clickable_ignoresOtherMouseEvents():
    widget = QLineEdit()
    received = []
    clickable(widget=widget).connect(received.append)
    QTest.mousePress(widget, Qt.MouseButton.LeftButton)
    QTest.mouseMove(widget, pos=QPoint(1, 1))
    assert received == []


def test_clickable_allows_multiple_filters():
    widget = QLineEdit()
    clickable(widget=widget)
    clickable(widget=widget)
    filters = [
        c for c in widget.findChildren(QObject) if type(c).__name__ == "MouseClickEventFilter"
    ]
    assert len(filters) == 2


def test_img2pixmap_keepsImageSize(function):
    path = os.getcwd() + "/tests/testData/altitude.png"
    pixmap = img2pixmap(path)
    assert not pixmap.isNull()
    assert pixmap.size() == QPixmap(path).size()


def test_svg2pixmap(function):
    img = svg2pixmap(os.getcwd() + "/tests/testData/choose.svg", [255, 255, 255])
    assert isinstance(img, QPixmap)


def test_svg2icon_returns_icon(function):
    val = svg2icon(os.getcwd() + "/tests/testData/choose.svg", [255, 255, 255])
    assert isinstance(val, QIcon)


def createTabs(*names: str) -> QTabWidget:
    tab = QTabWidget()
    for name in names:
        page = QWidget()
        page.setObjectName(name)
        tab.addTab(page, name)
    return tab


def tabOrder(tab: QTabWidget) -> list[str]:
    return [tab.widget(index).objectName() for index in range(tab.count())]


def test_getTabAndIndex_storesOrderAndCurrentTab(function):
    tab = createTabs("first", "second")
    tab.setCurrentIndex(1)
    config = {"tabs": 1}
    getTabAndIndex(tab, config, "tabs")
    assert config == {"tabs": {"index": 1, "00": "first", "01": "second"}}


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


def test_setTabAndIndex_ignoresInvalidConfig(function):
    tab = createTabs("first", "second")
    tab.setCurrentIndex(1)
    setTabAndIndex(tab, {"tabs": 1}, "tabs")
    assert tabOrder(tab) == ["first", "second"]
    assert tab.currentIndex() == 0


@pytest.mark.parametrize("last", ["first", None])
def test_setTabAndIndex_restoresOrderAndCurrentTab(function, last):
    tab = createTabs("first", "second")
    setTabAndIndex(tab, {"tabs": {"00": "second", "01": last, "index": 1}}, "tabs")
    assert tabOrder(tab) == ["second", "first"]
    assert tab.currentIndex() == 1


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


@pytest.mark.parametrize(("opacity", "alpha"), [(0.0, 0), (0.5, 128), (1.0, 255)])
def test_setPixmapAlpha_appliesOpacityAndKeepsSize(opacity, alpha):
    pixmap = QPixmap(50, 75)
    pixmap.fill(QColor("blue"))
    result = setPixmapAlpha(pixmap, opacity)
    assert result.size() == pixmap.size()
    assert result.toImage().pixelColor(10, 10).alpha() == pytest.approx(alpha, abs=1)
