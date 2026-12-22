# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.extWindows.simulator import simulatorW
from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.Qt3DExtras import Qt3DExtras
from PySide6.Qt3DRender import Qt3DRender
from PySide6.QtGui import QCloseEvent, QVector3D
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = SimulatorWindow(app=makeApp(), title="Simulator")
    with mock.patch.object(func, "show"):
        yield func
        QApplication.processEvents()


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ({}, (False, False, False, False, False, False, False)),
        (
            {
                "domeTransparent": True,
                "showPointer": True,
                "showLaser": True,
                "showBuildPoints": True,
                "showNumbers": True,
                "showSlewPath": True,
                "showHorizon": True,
            },
            (True, True, True, True, True, True, True),
        ),
    ],
)
def test_initConfig_restoresVisibilityOptions(function, config, expected):
    function.app.config["WindowSimulator"] = config

    function.initConfig()

    options = (
        function.ui.domeTransparent,
        function.ui.showPointer,
        function.ui.showLaser,
        function.ui.showBuildPoints,
        function.ui.showNumbers,
        function.ui.showSlewPath,
        function.ui.showHorizon,
    )
    assert tuple(option.isChecked() for option in options) == expected


def test_storeConfig_persistsCameraAndVisibilityOptions(function):
    function.app.config.pop("WindowSimulator", None)
    function.camera.setPosition(QVector3D(2.5, 4.0, -3.5))
    options = (
        (function.ui.domeTransparent, True),
        (function.ui.showPointer, True),
        (function.ui.showLaser, False),
        (function.ui.showBuildPoints, True),
        (function.ui.showNumbers, False),
        (function.ui.showSlewPath, True),
        (function.ui.showHorizon, False),
    )
    for option, checked in options:
        option.setChecked(checked)

    function.storeConfig()

    config = function.app.config["WindowSimulator"]
    assert (config["cameraPositionX"], config["cameraPositionY"], config["cameraPositionZ"]) == (
        2.5,
        4.0,
        -3.5,
    )
    assert tuple(
        config[key]
        for key in (
            "domeTransparent",
            "showPointer",
            "showLaser",
            "showBuildPoints",
            "showNumbers",
            "showSlewPath",
            "showHorizon",
        )
    ) == tuple(checked for _, checked in options)


def test_closeDisconnectsSceneUpdates(qapp, makeApp) -> None:
    app = makeApp()
    window = SimulatorWindow(app=app, title="Simulator")
    with mock.patch.object(window, "show"):
        window.showWindow()
    connections = [
        (app.signals.model.updateDomeSettings, window.world.updatePositions),
        (app.signals.model.updateDomeSettings, window.telescope.updatePositions),
        (app.signals.model.updateDomeSettings, window.dome.updateSize),
        (app.timeMgr.update1s, window.dome.updateShutter),
        (app.dReg.dome.signals.deviceConnected, window.dome.domeConnected),
        (app.dReg.dome.signals.deviceDisconnected, window.dome.domeDisconnected),
        (app.dReg.dome.signals.azimuth, window.dome.updateAzimuth),
        (app.signals.hemisphere.updatePointMarker, window.buildPoints.create),
        (app.signals.hemisphere.drawBuildPoints, window.buildPoints.create),
        (app.signals.ui.colorChange, window.colorChange),
        (app.dReg.mount.signals.pointDone, window.buildPoints.updatePositions),
        (app.dReg.mount.signals.pointDone, window.laser.updatePositions),
        (app.dReg.mount.signals.pointDone, window.pointer.updatePositions),
        (app.dReg.mount.signals.pointDone, window.telescope.updateRotation),
    ]
    with mock.patch.object(MWidget, "closeEvent"):
        window.closeEvent(QCloseEvent())
        assert window.entityModel == {}
        app.signals.model.updateDomeSettings.emit()
        app.signals.hemisphere.updatePointMarker.emit()
        app.signals.hemisphere.drawBuildPoints.emit()
        app.signals.ui.colorChange.emit()
        app.dReg.dome.signals.deviceConnected.emit("Dome")
        app.dReg.dome.signals.deviceDisconnected.emit("Dome")
        app.dReg.dome.signals.azimuth.emit(90.0)
        app.timeMgr.update1s.emit()
        app.dReg.mount.signals.pointDone.emit(None)
        for signal, slot in connections:
            with pytest.warns(RuntimeWarning, match="Failed to disconnect"):
                assert not signal.disconnect(slot)

    reopened = SimulatorWindow(app=app, title="Simulator")
    with mock.patch.object(reopened, "show"):
        reopened.showWindow()
    floorTransform = reopened.entityModel["domeFloor"]["trans"]
    with mock.patch.object(floorTransform, "setScale3D") as setScale:
        app.signals.model.updateDomeSettings.emit()
    setScale.assert_called_once()
    reopened.close()
    window.deleteLater()
    QApplication.processEvents()


@pytest.mark.parametrize(
    ("methodName", "center", "position"),
    [
        ("topView", (0.0, 1.5, 0.0), (0.001, 5.0, 0.001)),
        ("topEastView", (0.1, 1.5, 0.1), (5.0, 5.0, 0.0)),
        ("topWestView", (0.0, 1.5, 0.0), (-5.0, 5.0, 0.0)),
        ("eastView", (0.0, 1.5, 0.0), (5.0, 1.5, 0.0)),
        ("westView", (0.0, 1.5, 0.0), (-5.0, 1.5, 0.0)),
    ],
)
def test_cameraPreset_setsExpectedView(function, methodName, center, position):
    getattr(function, methodName)()

    assert tuple(function.camera.viewCenter().toTuple()) == pytest.approx(center)
    assert tuple(function.camera.position().toTuple()) == pytest.approx(position)
    assert tuple(function.camera.upVector().toTuple()) == (0.0, 1.0, 0.0)
    assert function.ui.telescopeView.property("run") == "false"


@pytest.mark.parametrize(("initialY", "expectedY"), [(1, 1), (-10, 0)])
def test_limitPositionZ_clampsCameraAboveHorizon(function, initialY, expectedY):
    function.camera.setPosition(QVector3D(1, initialY, 1))

    function.limitPositionZ()

    assert function.camera.position().y() == expectedY
    assert function.camera.position().x() == 1
    assert function.camera.position().z() == 1


@pytest.mark.parametrize(
    ("nodeType", "expectedType"),
    [
        (Qt3DExtras.QForwardRenderer, Qt3DExtras.QForwardRenderer),
        (Qt3DRender.QRenderSurfaceSelector, Qt3DRender.QRenderSurfaceSelector),
        (Qt3DRender.QDebugOverlay, Qt3DRender.QDebugOverlay),
    ],
)
def test_findFrameGraphNode_findsNestedNode(function, nodeType, expectedType):
    result = function.findFrameGraphNode(function.window3D.activeFrameGraph(), nodeType)

    assert isinstance(result, expectedType)


def test_findFrameGraphNode_returnsNoneWhenNoMatch(function):
    node = mock.MagicMock()
    node.childNodes.return_value = []

    assert function.findFrameGraphNode(node, int) is None


def test_findFrameGraphNode_findsMatchingDescendant(function):
    firstChild = mock.MagicMock()
    firstChild.childNodes.return_value = []
    matchingChild = 5
    node = mock.MagicMock()
    node.childNodes.return_value = [firstChild, matchingChild]

    assert function.findFrameGraphNode(node, int) == matchingChild


def test_setupRenderSortPolicy_addsBackToFrontPolicy(function):
    function.setupRenderSortPolicy()
    frameGraph = function.window3D.activeFrameGraph()
    sortPolicy = function.findFrameGraphNode(frameGraph, Qt3DRender.QSortPolicy)

    assert sortPolicy is not None
    assert sortPolicy.sortTypes() == [Qt3DRender.QSortPolicy.SortType.BackToFront]


def test_setupRenderSortPolicy_skipsMissingFrustumCulling(function):
    with (
        mock.patch.object(function, "findFrameGraphNode", return_value=None),
        mock.patch("mw4.gui.extWindows.simulator.simulatorW.Qt3DRender.QSortPolicy") as sortPolicy,
    ):
        function.setupRenderSortPolicy()
    sortPolicy.assert_not_called()


def test_setupRenderSortPolicy_handlesMissingDebugOverlay(function):
    frustum = Qt3DRender.QFrustumCulling()
    with mock.patch.object(function, "findFrameGraphNode", side_effect=[frustum, None]):
        function.setupRenderSortPolicy()

    sortPolicy = function.findFrameGraphNode(frustum, Qt3DRender.QSortPolicy)
    assert sortPolicy is not None
    assert sortPolicy.sortTypes() == [Qt3DRender.QSortPolicy.SortType.BackToFront]


def test_colorChange_appliesStyleAndTransparentClearColor(function):
    with mock.patch.object(function, "setStyleSheet") as setStyleSheet:
        function.colorChange()

    setStyleSheet.assert_called_once_with(function.mw4Style)
    assert function.window3D.defaultFrameGraph().clearColor().alpha() == 0


def test_createReference_linksCoordinateTransforms(function):
    with mock.patch.object(simulatorW, "linkModel") as linkModel:
        function.createReference()

    model, entities = linkModel.call_args.args
    assert model == {
        "ref_fusion": {"parent": "root", "rot": [-90, 90, 0]},
        "ref_fusion_m": {"parent": "ref_fusion", "scale": [0.001, 0.001, 0.001]},
    }
    assert entities is function.entityModel


def test_createScene_createsEverySceneComponent(function):
    with (
        mock.patch.object(function, "createReference") as createReference,
        mock.patch.object(function.world, "create") as createWorld,
        mock.patch.object(function.horizon, "create") as createHorizon,
        mock.patch.object(function.telescope, "create") as createTelescope,
        mock.patch.object(function.dome, "create") as createDome,
        mock.patch.object(function.laser, "create") as createLaser,
        mock.patch.object(function.pointer, "create") as createPointer,
        mock.patch.object(function.buildPoints, "create") as createBuildPoints,
        mock.patch.object(function.light, "create") as createLight,
    ):
        function.createScene()
        createReference.assert_called_once_with()
        createWorld.assert_called_once_with()
        createHorizon.assert_called_once_with()
        createTelescope.assert_called_once_with()
        createDome.assert_called_once_with()
        createLaser.assert_called_once_with()
        createPointer.assert_called_once_with()
        createBuildPoints.assert_called_once_with()
        createLight.assert_called_once_with()
