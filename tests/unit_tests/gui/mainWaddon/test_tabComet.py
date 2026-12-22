# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import json
import os
import pytest
from mw4.gui.mainWaddon.tabComet import Comet
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtWidgets import QTableWidgetItem
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = Comet(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


def test_initConfig_variantA(function):
    function.initConfig()


def test_storeConfig_variantA(function):
    function.storeConfig()


def test_setupIcons_variantA(function):
    function.setupIcons()


def test_prepareCometTable_variantA(function):
    function.prepareCometTable()


def test_generateName_variantA(function):
    val = function.generateName({})
    assert val == ""


def test_generateName_variantB(function):
    mp = {"Designation_and_name": "test"}
    val = function.generateName(mp)
    assert val == "test"


def test_generateName_variantC(function):
    mp = {"Name": "test", "Number": "123", "Principal_desig": "base"}
    val = function.generateName(mp)
    assert val == "base - test 123"


def test_generateName_variantD(function):
    mp = {"Principal_desig": "base"}
    val = function.generateName(mp)
    assert val == "base"


def test_generateName_variantE(function):
    mp = {"Name": "test", "Number": "123"}
    val = function.generateName(mp)
    assert val == "test 123"


def test_processCometSource_variantA(function):
    function.comets.dest = "tests/testData/mpc_comet_test.json"
    with (
        mock.patch.object(
            json, "load", return_value="", side_effect=json.JSONDecodeError("test", "test", 0)
        ),
        mock.patch.object(os, "remove"),
    ):
        function.processCometSource()
        assert function.comets.objects == {}


def test_processCometSource_variantB(function):
    function.comets.dest = "tests/testData/mpc_comet_test.json"
    with (
        mock.patch.object(json, "load", return_value={"test": "test"}),
        mock.patch.object(function, "generateName", return_value=""),
    ):
        function.processCometSource()
        assert function.comets.objects == {}


def test_processCometSource_variantC(function):
    function.comets.dest = "tests/testData/mpc_comet_test.json"
    with (
        mock.patch.object(json, "load", return_value={"test": "test"}),
        mock.patch.object(function, "generateName", return_value="albert"),
    ):
        function.processCometSource()
        assert function.comets.objects == {"albert": "test"}


def test_filterListComets_variantA(function):
    function.ui.listComets.clear()
    function.ui.listComets.setRowCount(0)
    function.ui.listComets.setColumnCount(9)
    function.ui.listComets.insertRow(0)
    entry = QTableWidgetItem("1234")
    function.ui.listComets.setItem(0, 0, entry)
    entry = QTableWidgetItem("NOAA 8")
    function.ui.listComets.setItem(0, 1, entry)
    function.ui.cometFilterText.setText("xyz")
    function.filterListComets()
    assert function.ui.listComets.isRowHidden(0)
    assert function.ui.listComets.updatesEnabled()
    function.ui.cometFilterText.setText("noaa")
    function.filterListComets()
    assert not function.ui.listComets.isRowHidden(0)


def test_fillCometListNames_variantA(function):
    function.ui.listComets.clear()
    function.comets.objects = {
        "test": {
            "Orbit_type": "C",
            "Provisional_packed_desig": "J71E010",
            "Year_of_perihelion": 1971,
            "Month_of_perihelion": 4,
            "Day_of_perihelion": 8.4027,
            "Perihelion_dist": 1.261019,
            "e": 1.000557,
            "Peri": 152.2158,
            "Node": 103.2844,
            "i": 110.5572,
            "Epoch_year": 2020,
            "Epoch_month": 10,
            "Epoch_day": 10,
            "H": 9.0,
            "G": 4.0,
            "Designation_and_name": "C/1971 E1 (Toba)",
            "Ref": "83,   64",
        }
    }
    function.fillCometListName()
    table = function.ui.listComets
    assert table.rowCount() == 1
    assert table.item(0, 0).text() == "    0"
    assert table.item(0, 1).text() == "test"
    assert table.item(0, 3).text() == "1971-04-08"
    assert table.updatesEnabled()


def test_fillCometListNames_variantB(function):
    function.comets.objects = {"a": {}, "b": {}}
    function.fillCometListName()
    table = function.ui.listComets
    assert table.rowCount() == 2
    assert table.item(1, 1).text() == "b"
    assert table.item(1, 2) is None


def test_fillCometListNames_exception(function):
    function.comets.objects = {"a": {"e": "no number"}}
    with pytest.raises(ValueError):
        function.fillCometListName()
    assert function.ui.listComets.updatesEnabled()
