# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import numpy as np
import pyqtgraph as pg
import pytest
from astropy import wcs
from astropy.io import fits
from contextlib import ExitStack
from mw4.gui.extWindows.image.imageTabs import ImageTabs
from mw4.gui.extWindows.image.imageW import ImageWindow
from mw4.gui.utilities.pyqtgraph.gCustomViewBox import CustomViewBox
from mw4.logic.controllers.imageWindow.photometry import Photometry
from mw4.logic.file.fileHandler import FileHandler
from PySide6.QtCore import QObject, QRectF
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    CustomViewBox._previousGeometry = None
    parent = ImageWindow(app=makeApp(), title="Image")
    func = ImageTabs(parent)
    yield func
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


def test_colorChange_refreshesAllPlotsAndPrimaryPen(function):
    widgets = (
        function.ui.image,
        function.ui.imageSource,
        function.ui.background,
        function.ui.backgroundRMS,
        function.ui.hfr,
        function.ui.tiltSquare,
        function.ui.tiltTriangle,
        function.ui.roundness,
        function.ui.aberration,
    )
    with ExitStack() as stack:
        colorChanges = [
            stack.enter_context(mock.patch.object(widget, "colorChange")) for widget in widgets
        ]
        function.colorChange()
    for colorChange in colorChanges:
        colorChange.assert_called_once_with()
    assert function.pen.color().getRgb()[:3] == tuple(function.imageWindow.M_PRIM)


def test_imageTabs_has_image_window_as_qobject_parent(function):
    assert QObject.parent(function) is function.imageWindow


def test_getImageSourceRange_tracksCurrentView(function):
    viewBox = function.ui.imageSource.p[0].getViewBox()
    viewBox.setRange(rect=QRectF(10, 20, 30, 40), padding=0)
    function.getImageSourceRange()
    assert function.imageSourceRange == viewBox.viewRect()


def test_setBarColor_updatesEveryImagePlot(function):
    function.ui.color.setCurrentIndex(2)
    widgets = (
        function.ui.image,
        function.ui.imageSource,
        function.ui.background,
        function.ui.backgroundRMS,
        function.ui.hfr,
        function.ui.tiltSquare,
        function.ui.tiltTriangle,
        function.ui.roundness,
        function.ui.aberration,
    )
    with ExitStack() as stack:
        setColorMaps = [
            stack.enter_context(mock.patch.object(widget, "setImageColorMap")) for widget in widgets
        ]
        function.setBarColor()
    for setColorMap in setColorMaps:
        setColorMap.assert_called_once_with(3)


def test_setCrosshair_reflectsCheckbox(function):
    function.ui.showCrosshair.setChecked(True)
    with mock.patch.object(function.ui.image, "showCrosshair") as showCrosshair:
        function.setCrosshair()
    showCrosshair.assert_called_once_with(True)
    function.ui.showCrosshair.setChecked(False)
    with mock.patch.object(function.ui.image, "showCrosshair") as showCrosshair:
        function.setCrosshair()
    showCrosshair.assert_called_once_with(False)


@pytest.mark.parametrize(
    ("raKey", "decKey", "raValue", "decValue", "expectedRa", "expectedDec"),
    [
        ("OBJCTRA", "OBJCTDEC", "+08 00 00", "90 00 00", "8.00000", "90.00000"),
        ("RA", "DEC", 12.0, 80.0, "0.80000", "80.00000"),
    ],
)
def test_writeHeaderDataToGUI_readsSupportedCoordinateHeaders(
    function, raKey, decKey, raValue, decValue, expectedRa, expectedDec
):
    function.header = fits.PrimaryHDU().header
    function.header["naxis"] = 2
    function.header[raKey] = raValue
    function.header[decKey] = decValue
    function.writeHeaderDataToGUI(function.header)
    assert function.ui.raFloat.text() == expectedRa
    assert function.ui.decFloat.text() == expectedDec


def test_clearImageTab_resetsPlotInteractionAndColorBar(function):
    imageWidget = function.ui.image
    imageWidget.barItem.setVisible(True)
    function.clearImageTab(imageWidget)
    plot = imageWidget.p[0]
    assert not imageWidget.barItem.isVisible()
    assert not plot.getAxis("left").isVisible()
    assert not plot.getAxis("bottom").isVisible()
    assert not plot.vb.state["mouseEnabled"][0]
    assert not plot.vb.state["mouseEnabled"][1]


def test_showImage_rendersLoadedImageAndEnablesImageTab(function):
    function.fileHandler = FileHandler(function.imageWindow)
    image = np.ones((100, 100))
    function.fileHandler.image = image
    function.fileHandler.wcs = wcs.WCS()
    with (
        mock.patch.object(function, "setBarColor"),
        mock.patch.object(function, "setCrosshair"),
        mock.patch.object(function, "writeHeaderDataToGUI"),
        mock.patch.object(function.ui.image, "setImage") as setImage,
    ):
        function.showImage()
    setImage.assert_called_once_with(imageDisp=image, updateGeometry=True)
    assert function.ui.tabImage.isTabEnabled(0)


def test_showImage_reportsIncompatibleImageAndStopsRendering(function):
    function.fileHandler = FileHandler(function.imageWindow)
    function.fileHandler.image = None
    with (
        mock.patch.object(function, "msg") as message,
        mock.patch.object(function.ui.image, "setImage") as setImage,
    ):
        function.showImage()
    message.emit.assert_called_once_with(0, "Image", "Rendering error", "Incompatible image format")
    setImage.assert_not_called()


@pytest.mark.parametrize("isoLayer", [True, False])
def test_showHFR_displaysMetricsAndOptionalContours(function, isoLayer):
    function.ui.isoLayer.setChecked(isoLayer)
    function.photometry = Photometry(function.imageWindow, np.zeros((1, 1)))
    function.photometry.hfr = np.array(np.random.rand(100, 100) + 1)
    function.photometry.hfrGrid = np.ones((100, 100))
    function.photometry.hfrMin = 1
    function.photometry.hfrMax = 2
    function.photometry.hfrPercentile = 0
    function.photometry.hfrMedian = 1.25
    with mock.patch.object(function.ui.hfr, "addIsoBasic") as addIsoBasic:
        function.showHFR()
    assert function.ui.hfrPercentile.text() == "0.0"
    assert function.ui.medianHFR.text() == "1.25"
    assert function.ui.numberStars.text() == "100"
    assert function.ui.hfr.barItem.levels() == (1, 2)
    assert addIsoBasic.called is isoLayer


def test_showTiltSquare_drawsDataAndEnablesTab(function):
    function.photometry = FileHandler(function.imageWindow)
    function.photometry.hfr = np.linspace(20, 30, 20)
    function.photometry.hfrMedian = 1
    function.photometry.hfrInner = 1
    function.photometry.hfrOuter = 1
    function.photometry.w = 100
    function.photometry.h = 100
    function.photometry.hfrSegSquare = np.ones((3, 3))
    function.photometry.image = np.array(np.random.rand(100, 100) + 1)
    assert function.showTiltSquare()
    assert function.ui.textSquareTiltHFR.text()
    assert function.ui.textSquareTiltOffAxis.text()
    assert function.ui.tiltSquare.p[0].items


def test_showTiltTriangle_drawsDataAndEnablesTab(function):
    function.photometry = FileHandler(function.imageWindow)
    function.photometry.hfr = np.linspace(20, 30, 20)
    function.photometry.hfrMedian = 1
    function.photometry.hfrInner = 1
    function.photometry.hfrOuter = 1
    function.photometry.w = 100
    function.photometry.h = 100
    function.photometry.hfrSegTriangle = np.ones(72)
    function.photometry.image = np.array(np.random.rand(100, 100) + 1)
    function.showTiltTriangle()
    assert function.ui.textTriangleTiltHFR.text()
    assert function.ui.textTriangleTiltOffAxis.text()
    assert function.ui.tiltTriangle.p[0].items


@pytest.mark.parametrize("isoLayer", [True, False])
def test_showRoundness_displaysMetricsAndOptionalContours(function, isoLayer):
    function.ui.isoLayer.setChecked(isoLayer)
    function.photometry = FileHandler(function.imageWindow)
    function.photometry.roundnessMin = 1
    function.photometry.roundnessMax = 10
    function.photometry.roundnessPercentile = 10
    function.photometry.roundnessGrid = np.random.rand(100, 100) + 1
    with mock.patch.object(function.ui.roundness, "addIsoBasic") as addIsoBasic:
        function.showRoundness()
    assert function.ui.aspectRatioPercentile.text() == "10.0"
    assert function.ui.roundness.barItem.levels() == (1, 10)
    assert addIsoBasic.called is isoLayer


def test_showAberrationInspect_rendersImageAndGrid(function):
    function.photometry = FileHandler(function.imageWindow)
    function.photometry.image = np.array(np.random.rand(100, 100) + 1)
    function.photometry.aberrationImage = np.array(np.random.rand(100, 100) + 1)
    function.photometry.ABERRATION_SIZE = 1
    function.photometry.roundnessPercentile = 1
    function.showAberrationInspect()
    assert function.ui.aberration.barItem.isVisible() is False
    assert len(function.ui.aberration.p[0].items) >= 4


@pytest.mark.parametrize(
    ("showValues", "storedRange"),
    [
        (True, QRectF(1, 2, 3, 4)),
        (True, None),
        (False, QRectF(1, 2, 3, 4)),
        (False, None),
    ],
)
def test_showImageSources_drawsSourcesAndPreservesView(function, showValues, storedRange):
    function.photometry = FileHandler(function.imageWindow)
    function.imageSourceRange = storedRange
    function.photometry.xCoord = np.linspace(0, 50, 20)
    function.photometry.yCoord = np.linspace(50, 100, 20)
    function.photometry.theta = np.random.rand(20) + 10
    function.photometry.aAxis = np.random.rand(20) + 10
    function.photometry.bAxis = np.random.rand(20) + 10
    function.photometry.image = np.array(np.random.rand(100, 100) + 1)
    function.photometry.hfr = (
        np.random.rand(
            20,
        )
        + 10.0
    )

    function.ui.showValues.setChecked(showValues)
    viewBox = function.ui.imageSource.p[0].getViewBox()
    with (
        mock.patch.object(
            function.ui.imageSource,
            "addEllipse",
            return_value=pg.QtWidgets.QGraphicsEllipseItem(),
        ) as addEllipse,
        mock.patch.object(function.ui.tabImage, "setTabEnabled") as setTabEnabled,
        mock.patch.object(viewBox, "setRange", wraps=viewBox.setRange) as setRange,
        mock.patch.object(pg, "TextItem") as textItem,
    ):
        function.showImageSources()
    assert addEllipse.call_count == len(function.photometry.hfr)
    addEllipse.assert_any_call(
        function.photometry.xCoord[0],
        function.photometry.yCoord[0],
        function.photometry.aAxis[0] * 4,
        function.photometry.bAxis[0] * 4,
        function.photometry.theta[0],
    )
    assert textItem.call_count == (len(function.photometry.hfr) if showValues else 0)
    setTabEnabled.assert_called_once()
    if storedRange is not None:
        assert setRange.call_args_list[-1] == mock.call(rect=storedRange)
    else:
        assert all("rect" not in call.kwargs for call in setRange.call_args_list)


def test_showBackground_displaysImageAndLevels(function):
    function.photometry = FileHandler(function.imageWindow)
    function.photometry.backgroundMin = 0
    function.photometry.backgroundMax = 1
    function.photometry.background = np.random.rand(100, 100) + 1
    function.showBackground()
    assert function.ui.background.barItem.levels() == (0, 1)


def test_showBackgroundRMS_displaysImage(function):
    function.photometry = FileHandler(function.imageWindow)
    function.photometry.backgroundRMS = np.random.rand(100, 100) + 1
    function.showBackgroundRMS()
    assert function.ui.backgroundRMS.imageItem.image is not None
