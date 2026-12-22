# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow
from PySide6.Qt3DCore import Qt3DCore
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = SimulatorWindow(app=makeApp(), title="Simulator")
    with mock.patch.object(func, "show"):
        yield func.horizon
        QApplication.processEvents()


@pytest.fixture(autouse=True)
def prepareFunctionState(function):
    function.parentWindow.entityModel = {}
    function.app.buildPoint.horizonP = None
    function.app.data.horizonP = None


def test_showEnable_variantA(function):
    function.parentWindow.entityModel["horizonRoot"] = {"entity": Qt3DCore.QEntity()}
    function.showEnable()


def test_clear_variantA(function):
    function.parentWindow.entityModel = {}
    function.clear()


def test_clear_variantB(function):
    function.parentWindow.entityModel["horizonRoot"] = {"entity": Qt3DCore.QEntity()}
    function.clear()


def test_createWall_variantA(function):
    val = function.createWall(Qt3DCore.QEntity(), 0, 0)
    assert isinstance(val, Qt3DCore.QEntity)


def test_create_variantA(function):
    function.parentWindow.entityModel["ref_fusion"] = {"entity": Qt3DCore.QEntity()}
    function.app.data.horizonP = None
    function.create()


def test_create_variantB(function):
    function.parentWindow.entityModel["ref_fusion"] = {"entity": Qt3DCore.QEntity()}
    function.app.data.horizonP = [(0, 0), (10, 10)]
    with (
        mock.patch.object(function, "clear"),
        mock.patch.object(function, "createWall"),
        mock.patch.object(function, "showEnable"),
    ):
        function.create()


def test_create_variantC(function):
    function.parentWindow.entityModel["ref_fusion"] = {"entity": Qt3DCore.QEntity()}
    function.parentWindow.entityModel["horizonRoot"] = {"entity": Qt3DCore.QEntity()}
    horizonPoints = [
        (30, 0),
        (30, 45),
        (30, 90),
        (30, 135),
        (30, 180),
        (30, 225),
        (30, 270),
        (30, 315),
    ]
    function.app.buildPoint.horizonP = horizonPoints
    with mock.patch.object(function, "showEnable"):
        function.create()
    assert "horizonRoot" in function.parentWindow.entityModel


def test_showEnable_variantB(function):
    function.parentWindow.entityModel = {}
    function.showEnable()
