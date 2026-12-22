# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pytest
from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow
from PySide6.Qt3DCore import Qt3DCore
from PySide6.Qt3DExtras import Qt3DExtras
from PySide6.QtWidgets import QApplication
from skyfield.api import Angle
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = SimulatorWindow(app=makeApp(), title="Simulator")
    func.app.buildPoint.buildP = []
    with mock.patch.object(func, "show"):
        yield func.buildPoints
        QApplication.processEvents()


def test_showEnable_variantA(function):
    function.parentWindow.entityModel["buildPoints"] = {"entity": Qt3DCore.QEntity()}
    function.showEnable()


def test_clear_variantA(function):
    function.parentWindow.entityModel = {}
    function.clear()


def test_clear_variantB(function):
    function.parentWindow.entityModel["buildPoints"] = {"entity": Qt3DCore.QEntity()}
    function.clear()


def test_updatePositions_variantA(function):
    function.app.dReg.d["mount"].instance.obsSite.haJNow = None
    function.updatePositions()


def test_updatePositions_variantB(function):
    function.app.dReg.d["mount"].instance.obsSite.haJNow = Angle(hours=10)
    function.app.dReg.d["mount"].instance.obsSite.timeSidereal = "10:10:10"

    with mock.patch.object(
        function.app.dReg.d["mount"].instance,
        "calcTransformationMatricesActual",
        return_value=(0, 0, None, None, None),
    ):
        function.updatePositions()


def test_updatePositions_variantC(function):
    function.app.dReg.d["mount"].instance.obsSite.haJNow = Angle(hours=10)
    function.app.dReg.d["mount"].instance.obsSite.timeSidereal = "10:10:10"
    function.parentWindow.entityModel["buildPoints"] = {"entity": Qt3DCore.QEntity()}
    function.parentWindow.entityModel["buildPoints"] = {"trans": Qt3DCore.QTransform()}
    with mock.patch.object(
        function.app.dReg.d["mount"].instance,
        "calcTransformationMatricesActual",
        return_value=(
            0,
            0,
            np.array([1, 1, 1]),
            np.array([1, 1, 1]),
            np.array([1, 1, 1]),
        ),
    ):
        function.updatePositions()


def test_createLine_variantA(function):
    val = function.createLine(Qt3DCore.QEntity(), 1, 1, 1)
    assert isinstance(val[0], Qt3DCore.QEntity)
    assert isinstance(val[2], Qt3DCore.QEntity)
    assert isinstance(val[4], Qt3DCore.QEntity)
    assert isinstance(val[1], Qt3DCore.QTransform)
    assert isinstance(val[3], Qt3DCore.QTransform)
    assert isinstance(val[5], Qt3DCore.QTransform)


def test_createPoint_variantA(function):
    val = function.createPoint(Qt3DCore.QEntity(), 1, 1, False)
    assert isinstance(val[0][0], Qt3DCore.QEntity)
    assert isinstance(val[0][2], Qt3DCore.QTransform)


def test_createPoint_variantB(function):
    val = function.createPoint(Qt3DCore.QEntity(), 1, 1, False)
    assert isinstance(val[0][0], Qt3DCore.QEntity)
    assert isinstance(val[0][2], Qt3DCore.QTransform)


def test_createAnnotation_variantA(function):
    e = Qt3DCore.QEntity()
    with mock.patch.object(Qt3DExtras.QExtrudedTextMesh, "setText"):
        val = function.createAnnotation(e, 45, 45, "test", True)
        assert isinstance(val[0], Qt3DCore.QEntity)
        assert isinstance(val[1], Qt3DCore.QTransform)
        assert isinstance(val[2], Qt3DCore.QEntity)
        assert isinstance(val[3], Qt3DCore.QTransform)
        assert isinstance(val[6], Qt3DCore.QEntity)
        assert isinstance(val[7], Qt3DCore.QTransform)


def test_createAnnotation_variantB(function):
    e = Qt3DCore.QEntity()
    with mock.patch.object(Qt3DExtras.QExtrudedTextMesh, "setText"):
        val = function.createAnnotation(e, 45, 45, "test", False)
        assert isinstance(val[0], Qt3DCore.QEntity)
        assert isinstance(val[1], Qt3DCore.QTransform)
        assert isinstance(val[2], Qt3DCore.QEntity)
        assert isinstance(val[3], Qt3DCore.QTransform)
        assert isinstance(val[6], Qt3DCore.QEntity)
        assert isinstance(val[7], Qt3DCore.QTransform)


def test_createAnnotation_variantC(function):
    e = Qt3DCore.QEntity()
    with mock.patch.object(Qt3DExtras.QExtrudedTextMesh, "setText"):
        val = function.createAnnotation(e, 45, 45, "test", True, faceIn=True)
        assert isinstance(val[0], Qt3DCore.QEntity)
        assert isinstance(val[1], Qt3DCore.QTransform)
        assert isinstance(val[2], Qt3DCore.QEntity)
        assert isinstance(val[3], Qt3DCore.QTransform)
        assert isinstance(val[6], Qt3DCore.QEntity)
        assert isinstance(val[7], Qt3DCore.QTransform)


def test_loopCreate_variantA(function):
    function.app.buildPoint.buildP = [(0, 0, 1), (10, 10, 1)]
    function.parentWindow.entityModel["ref_fusion"] = {"entity": Qt3DCore.QEntity()}
    function.parentWindow.entityModel["buildPoints"] = {"entity": Qt3DCore.QEntity()}
    function.parentWindow.ui.showNumbers.setChecked(True)
    function.parentWindow.ui.showSlewPath.setChecked(True)
    function.points = []
    # Ensure loopCreate is called and doesn't crash
    entity_tuple = (Qt3DCore.QEntity(), None, None, None)
    with (
        mock.patch.object(function, "createPoint", return_value=(entity_tuple, 0, 0, 0)),
        mock.patch.object(function, "createAnnotation", return_value=()),
        mock.patch.object(function, "createLine", return_value=None),
    ):
        function.loopCreate(Qt3DCore.QEntity())
    # After loopCreate, buildP should still have 2 items
    assert len(function.app.buildPoint.buildP) == 2


def test_loopCreate_variantB(function):
    function.app.buildPoint.buildP = [(0, 0, 1), (10, 10, 1)]
    function.parentWindow.entityModel["ref_fusion"] = {"entity": Qt3DCore.QEntity()}
    function.parentWindow.entityModel["buildPoints"] = {"entity": Qt3DCore.QEntity()}
    function.parentWindow.ui.showNumbers.setChecked(False)
    function.parentWindow.ui.showSlewPath.setChecked(True)
    function.points = []
    # Ensure loopCreate is called and doesn't crash
    entity_tuple = (Qt3DCore.QEntity(), None, None, None)
    with (
        mock.patch.object(function, "createPoint", return_value=(entity_tuple, 0, 0, 0)),
        mock.patch.object(function, "createLine", return_value=None),
    ):
        function.loopCreate(Qt3DCore.QEntity())
    # After loopCreate, buildP should still have 2 items
    assert len(function.app.buildPoint.buildP) == 2


def test_create_variantA(function):
    function.app.buildPoint.buildP = []
    suc = function.create()
    assert not suc


def test_create_variantB(function):
    function.app.buildPoint.buildP = [(0, 0, 1), (10, 10, 1)]
    function.parentWindow.entityModel.clear()
    suc = function.create()
    assert not suc


def test_create_variantC(function):
    function.parentWindow.entityModel["ref_fusion"] = {"entity": Qt3DCore.QEntity()}
    function.app.buildPoint.buildP = [(0, 0, 1), (10, 10, 1)]
    with (
        mock.patch.object(function, "clear"),
        mock.patch.object(function, "loopCreate"),
        mock.patch.object(function, "updatePositions"),
        mock.patch.object(function, "showEnable"),
    ):
        suc = function.create()
        assert suc


def test_showEnable_variantB(function):
    function.parentWindow.entityModel = {}
    function.showEnable()


def test_updatePositions_variantD(function):
    function.app.dReg.d["mount"].instance.obsSite.haJNow = Angle(hours=10)
    function.parentWindow.entityModel = {}
    with mock.patch.object(
        function.app.dReg.d["mount"].instance,
        "calcTransformationMatricesActual",
        return_value=(0, 0, None, np.array([1.0, 1.0, 1.0]), np.array([1.0, 1.0, 1.0])),
    ):
        function.updatePositions()
