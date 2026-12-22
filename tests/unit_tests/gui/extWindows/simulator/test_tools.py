# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from mw4.gui.extWindows.simulator.materials import Materials
from mw4.gui.extWindows.simulator.tools import (
    getLight,
    getMaterial,
    linkLight,
    linkMaterial,
    linkModel,
    linkSource,
    linkTransform,
)
from PySide6.Qt3DCore import Qt3DCore
from PySide6.Qt3DExtras import Qt3DExtras
from PySide6.Qt3DRender import Qt3DRender
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def module_setup_teardown():
    yield


def test_linkLight_variantA(qtbot):
    model = {
        "parent": None,
        "light": ["point", 1.0, [255, 255, 255]],
    }
    light = linkLight(model)
    assert isinstance(light, Qt3DRender.QPointLight)


def test_linkLight_variantB(qtbot):
    model = {
        "parent": None,
        "light": ["spot", 0.1, [255, 255, 255], 15, [1, 0, -1]],
    }
    light = linkLight(model)
    assert isinstance(light, Qt3DRender.QSpotLight)


def test_linkLight_variantC(qtbot):
    model = {
        "parent": None,
        "light": ["direction", 0.1, [255, 255, 255], [1, 0, 1]],
    }
    light = linkLight(model)
    assert isinstance(light, Qt3DRender.QDirectionalLight)


def test_linkLight_variantD(qtbot):
    model = {
        "parent": None,
        "light": ["test", 0.1, [255, 255, 255], [1, 0, 1]],
    }
    light = linkLight(model)
    assert light is None


def test_linkSource_variantA(qtbot):
    model = {
        "parent": None,
        "source": "mount-ra.stl",
    }
    mesh = linkSource(model)
    assert isinstance(mesh, Qt3DRender.QMesh)


def test_linkSource_variantB(qtbot):
    model = {
        "parent": None,
        "source": ["sphere", 50, 30, 30],
    }
    mesh = linkSource(model)
    assert isinstance(mesh, Qt3DExtras.QSphereMesh)


def test_linkSource_variantC(qtbot):
    model = {
        "parent": None,
        "source": ["cuboid", 50, 30, 30],
    }
    mesh = linkSource(model)
    assert isinstance(mesh, Qt3DExtras.QCuboidMesh)


def test_linkSource_variantD(qtbot):
    model = {
        "parent": None,
        "source": ["cylinder", 50, 30, 30, 1],
    }
    mesh = linkSource(model)
    assert isinstance(mesh, Qt3DExtras.QCylinderMesh)


def test_linkSource_variantE(qtbot):
    model = {
        "parent": None,
        "source": ["text", 30, "Arial", "test"],
    }
    mesh = linkSource(model)
    assert isinstance(mesh, Qt3DExtras.QExtrudedTextMesh)


def test_linkSource_variantF(qtbot):
    model = {
        "parent": None,
        "source": [None, 30, "Arial", "test"],
    }
    mesh = linkSource(model)
    assert mesh is None


def test_linkSource_variantG(qtbot):
    model = {
        "parent": None,
    }
    mesh = linkSource(model)
    assert mesh is None


def test_linkTransform_variantA(qtbot):
    model = {
        "parent": None,
        "scale": [1, 1, 1],
    }
    trans = linkTransform(model)
    assert isinstance(trans, Qt3DCore.QTransform)


def test_linkTransform_variantB(qtbot):
    model = {
        "parent": None,
        "trans": [1, 1, 1],
    }
    trans = linkTransform(model)
    assert isinstance(trans, Qt3DCore.QTransform)


def test_linkTransform_variantC(qtbot):
    model = {
        "parent": None,
        "rot": [1, 1, 1],
    }
    trans = linkTransform(model)
    assert isinstance(trans, Qt3DCore.QTransform)


def test_linkTransform_variantD(qtbot):
    model = {
        "parent": None,
    }
    trans = linkTransform(model)
    assert trans is None


def test_linkMaterial_variantA(qtbot):
    with mock.patch.object(Materials, "__init__", return_value=None):
        mat_obj = Materials()
        mat_obj.domeSphere = Qt3DExtras.QPhongAlphaMaterial()
        model = {
            "parent": None,
            "mat": mat_obj.domeSphere,
        }

        mat = linkMaterial(model)
        assert isinstance(mat, Qt3DExtras.QPhongAlphaMaterial)


def test_linkModel_variantA(qtbot):
    entityModel = {"root_qt3d": {"entity": Qt3DCore.QEntity()}}

    with mock.patch.object(Materials, "__init__", return_value=None):
        mat_obj = Materials()
        mat_obj.pointer = Qt3DExtras.QPhongAlphaMaterial()
        model = {
            "pointer": {
                "parent": None,
                "source": ["sphere", 50, 30, 30],
                "scale": [1, 1, 1],
                "mat": mat_obj.pointer,
            }
        }
        linkModel(model, entityModel)


def test_linkModel_variantB(qtbot):
    entityModel = {"root_qt3d": {"entity": Qt3DCore.QEntity()}}
    with mock.patch.object(Materials, "__init__", return_value=None):
        mat_obj = Materials()
        mat_obj.pointer = Qt3DExtras.QPhongAlphaMaterial()
        model = {
            "pointer": {
                "parent": "root_qt3d",
                "source": ["sphere", 50, 30, 30],
                "scale": [1, 1, 1],
                "mat": mat_obj.pointer,
            }
        }
        linkModel(model, entityModel)


def test_linkModel_variantC(qtbot):
    entityModel = {"root_qt3d": {"entity": Qt3DCore.QEntity()}}
    model = {
        "pointer": {
            "parent": "root_qt3d",
            "light": ["point", 1.0, [255, 255, 255]],
            "scale": [1, 1, 1],
        }
    }
    linkModel(model, entityModel)


def test_getMaterial_variantA(qtbot):
    entity = None
    val = getMaterial(entity)
    assert val is None


def test_getMaterial_variantB(qtbot):
    entity = Qt3DCore.QEntity()
    mat = Qt3DExtras.QPhongAlphaMaterial()
    entity.addComponent(mat)
    val = getMaterial(entity)
    assert isinstance(val, Qt3DExtras.QPhongAlphaMaterial)


def test_getLight_variantA(qtbot):
    entity = None
    val = getLight(entity)
    assert val is None


def test_ggetLight_variantB(qtbot):
    entity = Qt3DCore.QEntity()
    mat = Qt3DRender.QSpotLight()
    entity.addComponent(mat)
    val = getLight(entity)
    assert isinstance(val, Qt3DRender.QSpotLight)


def test_getMaterial_variantC(qtbot):
    entity = Qt3DCore.QEntity()
    entity.addComponent(Qt3DCore.QTransform())
    assert getMaterial(entity) is None


def test_getMaterial_variantD(qtbot):
    assert getMaterial(Qt3DCore.QEntity()) is None


def test_getLight_variantC(qtbot):
    entity = Qt3DCore.QEntity()
    entity.addComponent(Qt3DCore.QTransform())
    assert getLight(entity) is None


def test_getLight_variantD(qtbot):
    assert getLight(Qt3DCore.QEntity()) is None


def test_getMaterial_variantE(qtbot):
    entity = mock.MagicMock()
    entity.components.return_value = [Qt3DCore.QTransform()]
    assert getMaterial(entity) is None


def test_getLight_variantE(qtbot):
    entity = mock.MagicMock()
    entity.components.return_value = [Qt3DCore.QTransform()]
    assert getLight(entity) is None
