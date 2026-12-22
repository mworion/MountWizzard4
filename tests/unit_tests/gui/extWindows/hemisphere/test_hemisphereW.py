# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import numpy as np
import pyqtgraph as pg
import pytest
from mw4.gui.extWindows.hemisphere.hemisphereW import HemisphereWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = HemisphereWindow(app=makeApp(), title="Hemisphere")
    yield func
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


def test_initConfig_restoresViewOptionsAndDrawSettings(function):
    function.app.config["WindowHemisphere"] = {
        "showSlewPath": True,
        "showMountLimits": True,
        "showCelestial": True,
        "showAlignStar": True,
        "showHorizon": False,
        "showPolar": True,
        "showTerrain": True,
        "showIsoModel": True,
        "tabWidget": 1,
        "terrainAlpha": 0.6,
        "azimuthShift": 15,
        "altitudeShift": -4,
    }
    with (
        mock.patch.object(function.horizonDraw, "initConfig") as initHorizon,
        mock.patch.object(function.hemisphereDraw, "initConfig") as initHemisphere,
    ):
        function.initConfig()

    expected = {
        "showSlewPath": True,
        "showMountLimits": True,
        "showCelestial": True,
        "showAlignStar": True,
        "showHorizon": False,
        "showPolar": True,
        "showTerrain": True,
        "showIsoModel": True,
    }
    assert {name: getattr(function.ui, name).isChecked() for name in expected} == expected
    assert function.ui.tabWidget.currentIndex() == 1
    assert function.ui.terrainAlpha.value() == pytest.approx(0.6)
    assert function.ui.azimuthShift.value() == 15
    assert function.ui.altitudeShift.value() == -4
    initHorizon.assert_called_once_with()
    initHemisphere.assert_called_once_with()


def test_storeConfig_persistsWindowOptionsAndFiles(function):
    function.app.config = {}
    function.ui.showSlewPath.setChecked(True)
    function.ui.showMountLimits.setChecked(True)
    function.ui.showCelestial.setChecked(False)
    function.ui.showAlignStar.setChecked(True)
    function.ui.showHorizon.setChecked(False)
    function.ui.showPolar.setChecked(True)
    function.ui.showTerrain.setChecked(True)
    function.ui.showIsoModel.setChecked(False)
    function.ui.tabWidget.setCurrentIndex(1)
    function.ui.horizonMaskFileName.setText("horizon.txt")
    function.ui.terrainFileName.setText("terrain.jpg")
    function.ui.terrainAlpha.setValue(0.7)
    function.ui.azimuthShift.setValue(25)
    function.ui.altitudeShift.setValue(-3)

    function.storeConfig()

    config = function.app.config["WindowHemisphere"]
    assert {
        name: config[name]
        for name in (
            "showSlewPath",
            "showMountLimits",
            "showCelestial",
            "showAlignStar",
            "showHorizon",
            "showPolar",
            "showTerrain",
            "showIsoModel",
        )
    } == {
        "showSlewPath": True,
        "showMountLimits": True,
        "showCelestial": False,
        "showAlignStar": True,
        "showHorizon": False,
        "showPolar": True,
        "showTerrain": True,
        "showIsoModel": False,
    }
    assert config["tabWidget"] == 1
    assert config["horizonMaskFileName"] == "horizon.txt"
    assert config["terrainFileName"] == "terrain.jpg"
    assert config["terrainAlpha"] == pytest.approx(0.7)
    assert config["azimuthShift"] == 25
    assert config["altitudeShift"] == -3


def test_closeEvent_resetsModesDisconnectsAndClosesDrawTabs(function):
    settingChanged = function.app.dReg.mount.signals.settingChanged
    with (
        mock.patch.object(function, "redrawAll") as redraw,
        mock.patch.object(function, "storeConfig") as storeConfig,
        mock.patch.object(function.hemisphereDraw, "closeTab") as closeHemisphere,
        mock.patch.object(function.horizonDraw, "closeTab") as closeHorizon,
        mock.patch.object(MWidget, "closeEvent"),
    ):
        settingChanged.connect(function.redrawAll)
        function.closeEvent(QCloseEvent())
        settingChanged.emit(None)

    assert function.ui.normalModeHem.isChecked()
    assert function.ui.normalModeHor.isChecked()
    storeConfig.assert_called_once_with()
    closeHemisphere.assert_called_once_with()
    closeHorizon.assert_called_once_with()
    redraw.assert_not_called()


def test_showWindow_connectsThemeUpdatesAndDrawsTabs(function):
    with (
        mock.patch.object(function.hemisphereDraw, "drawTab") as drawHemisphere,
        mock.patch.object(function.horizonDraw, "drawTab") as drawHorizon,
        mock.patch.object(function, "setIcons") as setIcons,
        mock.patch.object(function, "show") as show,
    ):
        function.showWindow()
        assert drawHemisphere.call_count == 1
        assert drawHorizon.call_count == 1
        function.app.signals.ui.colorChange.emit()
        function.app.signals.ui.colorChange.disconnect(function.colorChange)

    assert drawHemisphere.call_count == 2
    assert drawHorizon.call_count == 2
    assert setIcons.call_count == 2
    show.assert_called_once_with()


def test_setIcons_assignsExpectedIcons(function):
    with mock.patch.object(function, "wIcon") as wIcon:
        function.setIcons()

    assert wIcon.call_args_list == [
        mock.call(function.ui.loadTerrainFile, "load"),
        mock.call(function.ui.clearTerrainFile, "trash"),
        mock.call(function.ui.loadHorizonMask, "load"),
        mock.call(function.ui.saveHorizonMask, "save"),
        mock.call(function.ui.saveHorizonMaskAs, "save"),
        mock.call(function.ui.clearHorizonMask, "trash"),
    ]


@pytest.mark.parametrize(
    ("inRange", "expectedAzimuth", "expectedAltitude", "expectedCursor"),
    [
        (True, "12.3", "67.9", Qt.CursorShape.CrossCursor),
        (False, "", "", Qt.CursorShape.ArrowCursor),
    ],
)
def test_mouseMoved_updatesCoordinatesAndCursor(
    function, inRange, expectedAzimuth, expectedAltitude, expectedCursor
):
    viewBox = mock.MagicMock()
    viewBox.mapSceneToView.return_value = QPointF(12.345, 67.89)
    viewBox.posInViewRange.return_value = inRange

    function.mouseMoved(viewBox, pos=QPointF(1, 1))

    assert function.ui.azimuth.text() == expectedAzimuth
    assert function.ui.altitude.text() == expectedAltitude
    assert function.cursor().shape() == expectedCursor
    viewBox.mapSceneToView.assert_called_once_with(QPointF(1, 1))
    viewBox.posInViewRange.assert_called_once_with(QPointF(1, 1))


def test_colorChange_refreshesPlotsAndIcons(function):
    with (
        mock.patch.object(function, "setStyleSheet") as setStyleSheet,
        mock.patch.object(function.ui.hemisphere, "colorChange") as colorHemisphere,
        mock.patch.object(function.ui.horizon, "colorChange") as colorHorizon,
        mock.patch.object(function.hemisphereDraw, "drawTab") as drawHemisphere,
        mock.patch.object(function.horizonDraw, "drawTab") as drawHorizon,
        mock.patch.object(function, "setIcons") as setIcons,
    ):
        function.colorChange()

    setStyleSheet.assert_called_once_with(function.mw4Style)
    colorHemisphere.assert_called_once_with()
    colorHorizon.assert_called_once_with()
    drawHemisphere.assert_called_once_with()
    drawHorizon.assert_called_once_with()
    setIcons.assert_called_once_with()


def test_preparePlotItem_configuresAxesRangesAndLabels(function):
    plotItem = pg.PlotItem()

    function.preparePlotItem(plotItem)

    assert plotItem.getViewBox().viewRange() == [[0.0, 360.0], [0.0, 90.0]]
    assert plotItem.getAxis("bottom").labelText == "Azimuth [deg]"
    assert plotItem.getAxis("left").labelText == "Altitude [deg]"
    assert plotItem.getAxis("bottom")._tickLevels == [
        [(tick, f"{tick:0.0f}") for tick in range(30, 331, 30)]
    ]
    assert plotItem.getAxis("left")._tickLevels == [
        [(tick, f"{tick:0.0f}") for tick in range(10, 90, 10)]
    ]


@pytest.mark.parametrize(("showPolar", "expectedVisible"), [(False, False), (True, True)])
def test_preparePolarItem_setsVisibilityAndLocation(function, showPolar, expectedVisible):
    plotItem = pg.PlotItem()
    function.ui.showPolar.setChecked(showPolar)

    with (
        mock.patch.object(function.ui.hemisphere, "setGrid") as setGrid,
        mock.patch.object(function.ui.hemisphere, "plotLoc") as plotLoc,
    ):
        function.preparePolarItem(plotItem)

    assert plotItem.isVisible() is expectedVisible
    if showPolar:
        xRange, yRange = plotItem.getViewBox().viewRange()
        assert xRange[0] <= -90 and xRange[1] >= 90
        assert yRange[0] <= -90 and yRange[1] >= 90
        setGrid.assert_called_once_with(plotItem=plotItem, reverse=True)
        plotLoc.assert_called_once_with(
            function.app.dReg.mount.instance.obsSite.location.latitude.degrees,
            plotItem=plotItem,
        )
    else:
        setGrid.assert_not_called()
        plotLoc.assert_not_called()


def test_drawMeridianLimits_addsConfiguredLimitRegions(function):
    function.app.dReg.mount.instance.setting.meridianLimitSlew = 20
    function.app.dReg.mount.instance.setting.meridianLimitTrack = 12
    plotItem = pg.PlotItem()

    function.drawMeridianLimits(plotItem)

    limitItems = [
        item for item in plotItem.items if isinstance(item, pg.QtWidgets.QGraphicsRectItem)
    ]
    assert len(limitItems) == 2
    assert limitItems[0].rect().getRect() == (160.0, 0.0, 40.0, 90.0)
    assert limitItems[0].zValue() == 10
    assert limitItems[1].rect().getRect() == (168.0, 0.0, 24.0, 90.0)
    assert limitItems[1].zValue() == 20


def test_drawHorizonLimits_addsConfiguredLimitRegions(function):
    function.app.dReg.mount.instance.setting.horizonLimitHigh = 75
    function.app.dReg.mount.instance.setting.horizonLimitLow = 15
    plotItem = pg.PlotItem()

    function.drawHorizonLimits(plotItem)

    limitItems = [
        item for item in plotItem.items if isinstance(item, pg.QtWidgets.QGraphicsRectItem)
    ]
    assert len(limitItems) == 2
    assert limitItems[0].rect().getRect() == (0.0, 75.0, 360.0, 15.0)
    assert limitItems[1].rect().getRect() == (0.0, 0.0, 360.0, 15.0)
    assert [item.zValue() for item in limitItems] == [0, 0]


def test_drawTerrainImage_skipsEmptyImage(function):
    function.horizonDraw.imageTerrain = np.ones((0, 0))
    plotItem = pg.PlotItem()

    function.drawTerrainImage(plotItem)

    assert not any(isinstance(item, pg.ImageItem) for item in plotItem.items)


def test_drawTerrainImage_addsShiftedImageWithOpacity(function):
    function.horizonDraw.imageTerrain = np.ones((1440, 360), dtype=np.uint8)
    function.ui.azimuthShift.setValue(0)
    function.ui.altitudeShift.setValue(0)
    function.ui.terrainAlpha.setValue(0.6)
    plotItem = pg.PlotItem()

    function.drawTerrainImage(plotItem)

    imageItems = [item for item in plotItem.items if isinstance(item, pg.ImageItem)]
    assert len(imageItems) == 1
    assert imageItems[0].image.shape == (90, 360)
    assert imageItems[0].opacity() == pytest.approx(0.6)
    assert imageItems[0].zValue() == -10


def test_redrawAll_redrawsBothPlots(function):
    with (
        mock.patch.object(function.hemisphereDraw, "drawTab") as drawHemisphere,
        mock.patch.object(function.horizonDraw, "drawTab") as drawHorizon,
    ):
        function.redrawAll()

    drawHemisphere.assert_called_once_with()
    drawHorizon.assert_called_once_with()
