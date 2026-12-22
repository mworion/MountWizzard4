# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pytest
from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow
from PySide6.Qt3DCore import Qt3DCore
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = SimulatorWindow(app=makeApp(), title="Simulator")
    with mock.patch.object(func, "show"):
        yield func.laser
        QApplication.processEvents()


def test_showEnable_variantA(function):
    function.parentWindow.entityModel["laser"] = {"entity": Qt3DCore.QEntity()}
    function.showEnable()


def test_updatePositions_variantA(function):
    function.app.dReg.d["mount"].stat = False
    function.updatePositions()


def test_updatePositions_variantB(function):
    function.app.dReg.d["mount"].stat = True
    with mock.patch.object(
        function.app.mount,
        "calcTransformationMatricesActual",
        return_value=(0, 0, None, None, None),
    ):
        function.updatePositions()


def test_updatePositions_variantC(function):
    function.app.dReg.d["mount"].stat = True
    function.parentWindow.entityModel["displacement"] = {"entity": Qt3DCore.QEntity()}
    t = Qt3DCore.QTransform()
    function.parentWindow.entityModel["displacement"]["entity"].addComponent(t)
    function.parentWindow.entityModel["displacement"]["trans"] = t

    function.parentWindow.entityModel["az"] = {"entity": Qt3DCore.QEntity()}
    t = Qt3DCore.QTransform()
    function.parentWindow.entityModel["az"]["trans"] = t
    function.parentWindow.entityModel["az"]["entity"].addComponent(t)

    function.parentWindow.entityModel["alt"] = {"entity": Qt3DCore.QEntity()}
    t = Qt3DCore.QTransform()
    function.parentWindow.entityModel["alt"]["trans"] = t
    function.parentWindow.entityModel["alt"]["entity"].addComponent(t)
    with mock.patch.object(
        function.app.mount,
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


def test_create_variantA(function):
    with (
        mock.patch.object(function, "updatePositions"),
        mock.patch.object(function, "showEnable"),
    ):
        function.create()


def test_showEnable_variantB(function):
    with mock.patch.object(function.parentWindow, "entityModel", {}):
        function.showEnable()


def test_updatePositions_variantD(function):
    function.app.dReg.d["mount"].stat = True
    with (
        mock.patch.object(function.parentWindow, "entityModel", {}),
        mock.patch.object(
            function.app.mount,
            "calcTransformationMatricesActual",
            return_value=(
                0,
                0,
                np.array([1, 1, 1]),
                np.array([1.0, 1.0, 1.0]),
                np.array([1.0, 1.0, 1.0]),
            ),
        ),
    ):
        function.updatePositions()
