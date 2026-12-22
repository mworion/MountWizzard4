# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import cv2
import gc
import numpy as np
import pyqtgraph as pg
import pytest
import shutil
from mw4.gui.extWindows.hemisphere.hemisphereW import HemisphereWindow
from mw4.gui.extWindows.hemisphere.horizonDraw import HorizonDraw
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.pyqtgraph.gCustomViewBox import CustomViewBox
from pathlib import Path
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
from skyfield.api import Angle
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    shutil.copy("tests/testData/terrain.jpg", "tests/work/config/terrain.jpg")
    func = HorizonDraw(parentWindow=HemisphereWindow(app=makeApp(), title="Hemisphere"))
    yield func
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


@pytest.fixture(autouse=True)
def prepareFunctionState(function):
    function.ui.horizonMaskFileName.setText("")
    function.ui.terrainFileName.setText("")
    function.ui.showTerrain.setChecked(False)
    function.ui.showMountLimits.setChecked(False)
    function.ui.editModeHor.setChecked(False)
    function.ui.normalModeHor.setChecked(True)
    function.ui.addPositionToHorizon.setEnabled(False)
    function.app.buildPoint.horizonP = []
    function.imageTerrain = np.zeros((0, 0))


@pytest.mark.parametrize(
    "config, horizonName, terrainName",
    [
        ({}, "", ""),
        (
            {"horizonMaskFileName": "mask", "terrainFileName": "terrain.jpg"},
            "mask",
            "terrain.jpg",
        ),
    ],
)
def test_initConfig_setsStoredFilesAndConnectsSlots(function, config, horizonName, terrainName):
    function.app.config["WindowHemisphere"] = config
    configDir = function.app.mwGlob["configDir"]
    with (
        mock.patch.object(function.app.buildPoint, "loadHorizonP") as loadHorizon,
        mock.patch.object(function, "loadTerrainImage") as loadTerrain,
    ):
        function.initConfig()
    assert function.ui.horizonMaskFileName.text() == horizonName
    assert function.ui.terrainFileName.text() == terrainName
    loadHorizon.assert_called_once_with(configDir / (horizonName + ".hpts"))
    loadTerrain.assert_called_once_with(configDir / terrainName)
    function.closeTab()


def test_closeTab_disconnectsMountSignals(function):
    with (
        mock.patch.object(function, "drawPointer") as drawPointer,
        mock.patch.object(function, "drawTab") as drawTab,
        mock.patch.object(function, "setPointerVisibility") as setPointer,
    ):
        function.initConfig()
        function.closeTab()
        function.app.dReg.mount.signals.pointDone.emit(None)
        function.app.dReg.mount.signals.settingDone.emit(None)
        function.app.dReg.mount.signals.mountIsUp.emit(True)
    drawPointer.assert_not_called()
    drawTab.assert_not_called()
    setPointer.assert_not_called()


@pytest.mark.parametrize("visible", [True, False])
def test_setPointerVisibility_setsScatterVisibility(function, visible):
    function.pointerHor = pg.ScatterPlotItem()
    function.setPointerVisibility(visible)
    assert function.pointerHor.isVisible() == visible


def test_mouseMovedHorizon_forwardsViewBoxAndPosition(function):
    pos = QPointF(1, 1)
    with mock.patch.object(function.parentWindow, "mouseMoved") as mouseMoved:
        function.mouseMovedHorizon(pos)
    mouseMoved.assert_called_once_with(function.ui.horizon.p[0].getViewBox(), pos)


@pytest.mark.parametrize("case", ["missing", "wrongAspect"])
def test_loadTerrainImage_setsGrayFallbackForMissingOrWrongAspect(function, case):
    terrainFile = Path("terrain.jpg")
    exists = case != "missing"
    image = np.zeros((2, 5)) if case == "wrongAspect" else np.zeros((0, 0))
    with (
        mock.patch.object(Path, "is_file", return_value=exists),
        mock.patch.object(
            cv2,
            "imread",
            return_value=image,
        ) as imread,
        mock.patch.object(cv2, "resize") as resize,
        mock.patch.object(cv2, "flip") as flip,
    ):
        function.loadTerrainImage(terrainFile)
    if case == "missing":
        assert function.imageTerrain.shape == (240, 720)
        imread.assert_not_called()
        assert np.array_equal(function.imageTerrain, np.ones((240, 720)) * 128)
    else:
        assert function.imageTerrain.shape == (0, 0)
        imread.assert_called_once_with(terrainFile, cv2.IMREAD_GRAYSCALE)
        resize.assert_not_called()
        flip.assert_not_called()


def test_loadTerrainImage_insertsResizedImageAtBothSides(function):
    terrainFile = Path("terrain.jpg")
    resized = np.ones((360, 180))
    flipped = np.ones((90, 360))
    with (
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(cv2, "imread", return_value=np.ones((180, 360))) as imread,
        mock.patch.object(cv2, "resize", return_value=resized) as resize,
        mock.patch.object(cv2, "flip", return_value=flipped) as flip,
    ):
        function.loadTerrainImage(terrainFile)
    imread.assert_called_once_with(terrainFile, cv2.IMREAD_GRAYSCALE)
    resize.assert_called_once()
    flip.assert_called_once()
    flipArgs, flipKwargs = flip.call_args
    assert flipKwargs == {}
    assert np.array_equal(flipArgs[0], resized[0:90, 0:360])
    assert flipArgs[1] == 0
    assert np.array_equal(function.imageTerrain[30:120, 0:360], flipped)
    assert np.array_equal(function.imageTerrain[30:120, 360:720], flipped)


@pytest.mark.parametrize("exists", [True, False])
def test_selectTerrainFile_followsDialogSelection(function, exists):
    selected = Path("terrain.jpg") if exists else Path("")
    msg = mock.Mock()
    function.msg.connect(msg)
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=selected) as dialog,
        mock.patch.object(Path, "is_file", return_value=exists),
        mock.patch.object(function, "loadTerrainImage") as loadTerrain,
        mock.patch.object(function.parentWindow, "redrawAll") as redrawAll,
    ):
        function.selectTerrainFile()
    function.msg.disconnect(msg)
    dialog.assert_called_once_with(
        function.parentWindow,
        "Open terrain image",
        function.app.mwGlob["configDir"],
        "Terrain images (*.jpg)",
    )
    if exists:
        assert function.ui.terrainFileName.text() == "terrain.jpg"
        assert function.ui.showTerrain.isChecked()
        loadTerrain.assert_called_once_with(selected)
        msg.assert_called_once_with(0, "Hemisphere", "Terrain", "Mask terrain.jpg loaded")
        redrawAll.assert_called_once_with()
    else:
        assert function.ui.terrainFileName.text() == ""
        loadTerrain.assert_not_called()
        msg.assert_not_called()
        redrawAll.assert_not_called()


def test_clearTerrainFile_clearsGuiAndRedraws(function):
    function.ui.terrainFileName.setText("terrain.jpg")
    function.ui.showTerrain.setChecked(True)
    with mock.patch.object(function.parentWindow, "redrawAll") as redrawAll:
        function.clearTerrainFile()
    assert function.ui.terrainFileName.text() == ""
    assert not function.ui.showTerrain.isChecked()
    redrawAll.assert_called_once_with()


@pytest.mark.parametrize("exists", [True, False])
def test_loadHorizonMask_followsFileSelection(function, exists):
    selected = Path("test.bpts") if exists else Path("")
    msg = mock.Mock()
    redraw = mock.Mock()
    function.msg.connect(msg)
    function.app.signals.hemisphere.redrawHorizon.connect(redraw)
    with (
        mock.patch.object(MWFileDialog, "getOpenFileName", return_value=selected) as dialog,
        mock.patch.object(Path, "is_file", return_value=exists),
        mock.patch.object(function.app.buildPoint, "loadHorizonP") as loadHorizon,
    ):
        function.loadHorizonMask()
    function.msg.disconnect(msg)
    function.app.signals.hemisphere.redrawHorizon.disconnect(redraw)
    dialog.assert_called_once_with(
        function.parentWindow,
        "Open horizon mask file",
        function.app.mwGlob["configDir"],
        "Horizon mask files (*.hpts);; CSV Files (*.csv);; MW3 Files (*.txt)",
    )
    if exists:
        loadHorizon.assert_called_once_with(selected)
        assert function.ui.horizonMaskFileName.text() == "test"
        msg.assert_called_once_with(0, "Hemisphere", "Horizon", "Mask test loaded")
        redraw.assert_called_once_with()
    else:
        loadHorizon.assert_not_called()
        msg.assert_not_called()
        redraw.assert_not_called()


@pytest.mark.parametrize(
    "fileName, success, message",
    [
        ("", None, (2, "Hemisphere", "Horizon", "Mask file name not given")),
        ("test", True, (0, "Hemisphere", "Horizon", "Mask test saved")),
        ("test", False, (2, "Hemisphere", "Horizon", "Mask test cannot no be saved")),
    ],
)
def test_saveHorizonMask_handlesNameAndSaveResult(function, fileName, success, message):
    function.ui.horizonMaskFileName.setText(fileName)
    msg = mock.Mock()
    redraw = mock.Mock()
    function.msg.connect(msg)
    function.app.signals.hemisphere.redrawHorizon.connect(redraw)
    with (
        mock.patch.object(
            function.app.buildPoint, "saveHorizonP", return_value=success
        ) as saveHorizon,
    ):
        function.saveHorizonMask()
    function.msg.disconnect(msg)
    function.app.signals.hemisphere.redrawHorizon.disconnect(redraw)
    if fileName:
        saveHorizon.assert_called_once_with(fileName)
        redraw.assert_called_once_with()
    else:
        saveHorizon.assert_not_called()
        redraw.assert_not_called()
    msg.assert_called_once_with(*message)


@pytest.mark.parametrize(
    "stem, success, message",
    [
        ("", None, None),
        ("build", True, (0, "Hemisphere", "Horizon", "Mask build saved")),
        ("build", False, (2, "Hemisphere", "Horizon", "Mask [build] cannot no be saved")),
    ],
)
def test_saveHorizonMaskAs_handlesCancelAndSaveResult(function, stem, success, message):
    selected = Path(stem + ".bpts") if stem else Path("")
    msg = mock.Mock()
    redraw = mock.Mock()
    function.msg.connect(msg)
    function.app.signals.hemisphere.redrawHorizon.connect(redraw)
    with (
        mock.patch.object(MWFileDialog, "getSaveFileName", return_value=selected) as dialog,
        mock.patch.object(
            function.app.buildPoint, "saveHorizonP", return_value=success
        ) as saveHorizon,
    ):
        function.saveHorizonMaskAs()
    function.msg.disconnect(msg)
    function.app.signals.hemisphere.redrawHorizon.disconnect(redraw)
    dialog.assert_called_once_with(
        function.parentWindow,
        "Save horizon mask file",
        function.app.mwGlob["configDir"],
        "Horizon mask files (*.hpts)",
    )
    if stem:
        saveHorizon.assert_called_once_with(stem)
        assert function.ui.horizonMaskFileName.text() == ("build" if success else "")
        msg.assert_called_once_with(*message)
        redraw.assert_called_once_with()
    else:
        saveHorizon.assert_not_called()
        msg.assert_not_called()
        redraw.assert_not_called()


@pytest.mark.parametrize("editMode", [True, False])
def test_setOperationMode_enablesPositionAndRedraws(function, editMode):
    function.ui.editModeHor.setChecked(editMode)
    redraw = mock.Mock()
    function.app.signals.hemisphere.redrawHorizon.connect(redraw)
    function.setOperationMode()
    function.app.signals.hemisphere.redrawHorizon.disconnect(redraw)
    assert function.ui.addPositionToHorizon.isEnabled() == editMode
    redraw.assert_called_once_with()


def test_updateDataHorizonPointsStoresPlotAndRedraws(function):
    function.horizonPlot = pg.PlotDataItem()
    with mock.patch.object(function, "drawTab") as drawTab:
        function.updateDataHorizonPoints([20, 10], [30, 40])
    assert function.app.buildPoint.horizonP == [[40, 10], [30, 20]]
    drawTab.assert_called_once_with()


def test_clearHorizonMask_clearsStateAndRedraws(function):
    function.app.buildPoint.horizonP = [[30, 20]]
    function.ui.horizonMaskFileName.setText("test")
    redraw = mock.Mock()
    function.app.signals.hemisphere.redrawHorizon.connect(redraw)
    function.clearHorizonMask()
    function.app.signals.hemisphere.redrawHorizon.disconnect(redraw)
    assert function.app.buildPoint.horizonP == []
    assert function.ui.horizonMaskFileName.text() == ""
    redraw.assert_called_once_with()


@pytest.mark.parametrize("nearestIndex", [1, None])
def test_addActualPosition_updatesNearestPointOnlyWhenFound(function, nearestIndex):
    function.app.dReg.mount.instance.obsSite.Alt = Angle(degrees=10)
    function.app.dReg.mount.instance.obsSite.Az = Angle(degrees=20)
    point = QPointF(20, 10)
    with (
        mock.patch.object(
            CustomViewBox, "getNearestPointIndex", return_value=nearestIndex
        ) as getNearest,
        mock.patch.object(CustomViewBox, "addUpdate") as addUpdate,
    ):
        function.addActualPosition()
    getNearest.assert_called_once_with(point)
    if nearestIndex is None:
        addUpdate.assert_not_called()
    else:
        addUpdate.assert_called_once_with(nearestIndex, point)


def test_prepareView_forwardsPlotItem(function):
    plotItem = function.ui.horizon.p[0]
    with mock.patch.object(function.parentWindow, "preparePlotItem") as prepare:
        function.prepareView()
    prepare.assert_called_once_with(plotItem)


@pytest.mark.parametrize(
    "horizonPoints",
    [[], [(1, 1), (2, 2)]],
)
def test_drawView_updatesPlotOnlyForPoints(function, horizonPoints):
    function.app.buildPoint.horizonP = horizonPoints
    function.horizonPlot = pg.PlotDataItem()
    with mock.patch.object(function.horizonPlot, "setData") as setData:
        function.drawView()
    if horizonPoints:
        setData.assert_called_once()
        args, kwargs = setData.call_args
        assert args == ()
        assert np.array_equal(kwargs["x"], np.array([1, 2]))
        assert np.array_equal(kwargs["y"], np.array([1, 2]))
    else:
        setData.assert_not_called()


def test_setupPointer_createsVisibleConfiguredScatter(function):
    function.setupPointer()
    assert function.pointerHor.opts["symbol"] is not None
    assert function.pointerHor.opts["size"] == 40
    assert function.pointerHor.getData()[0] == [0]
    assert function.pointerHor.getData()[1] == [45]


def test_drawPointer_updatesToMountCoordinates(function):
    function.pointerHor = pg.ScatterPlotItem()
    function.app.dReg.mount.instance.obsSite.Alt = Angle(degrees=10)
    function.app.dReg.mount.instance.obsSite.Az = Angle(degrees=20)
    function.drawPointer()
    assert function.pointerHor.getData()[0] == [20]
    assert function.pointerHor.getData()[1] == [10]
    assert function.pointerHor.isVisible()


@pytest.mark.parametrize("editMode", [True, False])
def test_setupView_configuresEditOrNormalPlot(function, editMode):
    function.ui.editModeHor.setChecked(editMode)
    function.ui.normalModeHor.setChecked(not editMode)
    function.setupView()
    plotItem = function.ui.horizon.p[0]
    assert function.horizonPlot in plotItem.items
    if editMode:
        viewBox = plotItem.getViewBox()
        assert viewBox.plotDataItem is function.horizonPlot
        assert viewBox.updateData == function.updateDataHorizonPoints


@pytest.mark.parametrize(
    "showTerrain, showLimits, editMode",
    [(False, False, False), (True, False, True), (False, True, True)],
)
def test_drawTab_callsEnabledPlotSections(function, showTerrain, showLimits, editMode):
    function.ui.showTerrain.setChecked(showTerrain)
    function.ui.showMountLimits.setChecked(showLimits)
    function.ui.editModeHor.setChecked(editMode)
    with (
        mock.patch.object(function, "prepareView") as prepare,
        mock.patch.object(function.parentWindow, "drawTerrainImage") as terrain,
        mock.patch.object(function.parentWindow, "drawMeridianLimits") as meridian,
        mock.patch.object(function.parentWindow, "drawHorizonLimits") as horizon,
        mock.patch.object(function, "setupView") as setup,
        mock.patch.object(function, "drawView") as drawView,
        mock.patch.object(function, "setupPointer") as setupPointer,
        mock.patch.object(function, "drawPointer") as drawPointer,
    ):
        function.drawTab()
    prepare.assert_called_once_with()
    setup.assert_called_once_with()
    drawView.assert_called_once_with()
    if showTerrain:
        terrain.assert_called_once_with(function.ui.horizon.p[0])
    else:
        terrain.assert_not_called()
    if showLimits:
        meridian.assert_called_once_with(function.ui.horizon.p[0])
        horizon.assert_called_once_with(function.ui.horizon.p[0])
    else:
        meridian.assert_not_called()
        horizon.assert_not_called()
    if editMode:
        setupPointer.assert_called_once_with()
        drawPointer.assert_called_once_with()
    else:
        setupPointer.assert_not_called()
        drawPointer.assert_not_called()
