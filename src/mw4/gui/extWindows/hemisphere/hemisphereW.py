# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import cv2
import numpy as np
import pyqtgraph as pg
from mw4.base.appProtocol import AppProtocol
from mw4.gui.extWindows.hemisphere.hemisphereDraw import HemisphereDraw
from mw4.gui.extWindows.hemisphere.horizonDraw import HorizonDraw
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets import hemisphere_ui
from PySide6.QtCore import QPointF, Qt, Slot
from PySide6.QtGui import QCloseEvent


class HemisphereWindow(MWidget):
    """
    The hemisphere window class handles all interaction with model points
    show / edit etc. the z orders are aligned as follows:

    on the static plane we have (and set to the z order)
        - terrain image -10
        - horizon 0
        - horizon limits 0
        - celestial path 0
        - meridian limit track 10
        - meridian limit slew 20
        - alignment stars 30
        - build points 40
        - checked build points 50
    """

    def __init__(self, app: AppProtocol, title: str) -> None:
        super().__init__()
        self.app = app
        self.msg = app.signals.ui.msg
        self.ui = hemisphere_ui.Ui_HemisphereDialog()
        self.ui.setupUi(self.ws)
        self.setNoFocus(self)
        self.setMinimumSize(self.FULL_WIDTH, self.FULL_HEIGHT)
        self.setWindowTitle("Hemisphere")
        self.horizonDraw = HorizonDraw(self)
        self.hemisphereDraw = HemisphereDraw(self)

    def initConfig(self) -> None:
        config = self.app.config.get("WindowHemisphere", {})
        self.setPositionWindow(config)
        self.ui.showSlewPath.setChecked(config.get("showSlewPath", False))
        self.ui.showMountLimits.setChecked(config.get("showMountLimits", False))
        self.ui.showCelestial.setChecked(config.get("showCelestial", False))
        self.ui.showAlignStar.setChecked(config.get("showAlignStar", False))
        self.ui.showHorizon.setChecked(config.get("showHorizon", True))
        self.ui.showPolar.setChecked(config.get("showPolar", False))
        self.ui.showTerrain.setChecked(config.get("showTerrain", False))
        self.ui.showIsoModel.setChecked(config.get("showIsoModel", False))
        self.ui.tabWidget.setCurrentIndex(config.get("tabWidget", 0))
        self.ui.terrainAlpha.setValue(config.get("terrainAlpha", 0.35))
        self.ui.azimuthShift.setValue(config.get("azimuthShift", 0))
        self.ui.altitudeShift.setValue(config.get("altitudeShift", 0))
        self.horizonDraw.initConfig()
        self.hemisphereDraw.initConfig()

    def storeConfig(self) -> None:
        configMain = self.app.config
        configMain["WindowHemisphere"] = {}
        config = configMain["WindowHemisphere"]

        self.getPositionWindow(config)
        config["showSlewPath"] = self.ui.showSlewPath.isChecked()
        config["showMountLimits"] = self.ui.showMountLimits.isChecked()
        config["showCelestial"] = self.ui.showCelestial.isChecked()
        config["showAlignStar"] = self.ui.showAlignStar.isChecked()
        config["showHorizon"] = self.ui.showHorizon.isChecked()
        config["showPolar"] = self.ui.showPolar.isChecked()
        config["showTerrain"] = self.ui.showTerrain.isChecked()
        config["showIsoModel"] = self.ui.showIsoModel.isChecked()
        config["tabWidget"] = self.ui.tabWidget.currentIndex()
        config["horizonMaskFileName"] = self.ui.horizonMaskFileName.text()
        config["terrainFileName"] = self.ui.terrainFileName.text()
        config["terrainAlpha"] = self.ui.terrainAlpha.value()
        config["azimuthShift"] = self.ui.azimuthShift.value()
        config["altitudeShift"] = self.ui.altitudeShift.value()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.ui.normalModeHem.setChecked(True)
        self.ui.normalModeHor.setChecked(True)
        self.app.dReg.mount.signals.settingChanged.disconnect(self.redrawAll)
        self.storeConfig()
        self.hemisphereDraw.closeTab()
        self.horizonDraw.closeTab()
        super().closeEvent(event)

    def showWindow(self) -> None:
        self.app.signals.ui.colorChange.connect(self.colorChange)
        self.app.dReg.mount.signals.settingChanged.connect(self.redrawAll)
        self.hemisphereDraw.drawTab()
        self.horizonDraw.drawTab()
        self.setIcons()
        self.show()

    def setIcons(self) -> None:
        self.wIcon(self.ui.loadTerrainFile, "load")
        self.wIcon(self.ui.clearTerrainFile, "trash")
        self.wIcon(self.ui.loadHorizonMask, "load")
        self.wIcon(self.ui.saveHorizonMask, "save")
        self.wIcon(self.ui.saveHorizonMaskAs, "save")
        self.wIcon(self.ui.clearHorizonMask, "trash")

    def mouseMoved(self, viewBox, pos: QPointF) -> None:
        mousePoint = viewBox.mapSceneToView(pos)
        if viewBox.posInViewRange(pos):
            self.ui.azimuth.setText(f"{mousePoint.x():3.1f}")
            self.ui.altitude.setText(f"{mousePoint.y():3.1f}")
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.ui.azimuth.setText("")
            self.ui.altitude.setText("")
            self.unsetCursor()

    @Slot()
    def colorChange(self) -> None:
        self.setStyleSheet(self.mw4Style)
        self.ui.hemisphere.colorChange()
        self.ui.horizon.colorChange()
        self.hemisphereDraw.drawTab()
        self.horizonDraw.drawTab()
        self.setIcons()

    @staticmethod
    def preparePlotItem(plotItem) -> None:
        plotItem.clear()
        plotItem.showAxes(True, showValues=True)
        plotItem.getViewBox().setMouseMode(pg.ViewBox.PanMode)
        xTicks = [(x, f"{float(x):0.0f}") for x in np.arange(30, 331, 30)]
        plotItem.getAxis("bottom").setTicks([xTicks])
        plotItem.getAxis("top").setTicks([xTicks])
        yTicks = [(x, f"{float(x):0.0f}") for x in np.arange(10, 90, 10)]
        plotItem.getAxis("left").setTicks([yTicks])
        plotItem.getAxis("right").setTicks([yTicks])
        plotItem.setLabel("bottom", "Azimuth [deg]")
        plotItem.setLabel("left", "Altitude [deg]")
        plotItem.setLimits(
            xMin=0,
            xMax=360,
            yMin=0,
            yMax=90,
            minXRange=120,
            maxXRange=360,
            minYRange=30,
            maxYRange=90,
        )
        plotItem.setXRange(0, 360)
        plotItem.setYRange(0, 90)
        plotItem.disableAutoRange()

    def preparePolarItem(self, plotItem) -> None:
        plotItem.clear()
        showPolar = self.ui.showPolar.isChecked()
        if not showPolar:
            # pyrefly: ignore[missing-attribute]
            self.ui.hemisphere.ci.layout.setColumnStretchFactor(0, 17)
            # pyrefly: ignore[missing-attribute]
            self.ui.hemisphere.ci.layout.setColumnStretchFactor(1, 0)
            plotItem.setVisible(False)
            return

        plotItem.setVisible(True)
        # pyrefly: ignore[missing-attribute]
        self.ui.hemisphere.ci.layout.setColumnStretchFactor(0, 17)
        # pyrefly: ignore[missing-attribute]
        self.ui.hemisphere.ci.layout.setColumnStretchFactor(1, 10)
        plotItem.showAxes(False, showValues=False)
        plotItem.setMouseEnabled(x=False, y=False)
        plotItem.getViewBox().setMouseMode(pg.ViewBox.PanMode)
        plotItem.setXRange(-90, 90)
        plotItem.setYRange(-90, 90)
        plotItem.disableAutoRange()
        self.ui.hemisphere.setGrid(plotItem=plotItem, reverse=True)
        lat = self.app.dReg.mount.instance.obsSite.location.latitude.degrees
        self.ui.hemisphere.plotLoc(lat, plotItem=plotItem)

    def drawTerrainImage(self, plotItem: pg.PlotItem) -> None:
        if self.horizonDraw.imageTerrain.shape[0] == 0:
            return

        shiftAz = int((self.ui.azimuthShift.value() + 360) % 360)
        shiftAlt = int(self.ui.altitudeShift.value())
        alpha = self.ui.terrainAlpha.value()
        y1 = shiftAz
        y2 = 360 + shiftAz
        x1 = 30 + shiftAlt
        x2 = 120 + shiftAlt
        img = self.horizonDraw.imageTerrain[x1:x2, y1:y2]
        img = cv2.resize(img, (360, 90))
        imgItem = pg.ImageItem(img)
        imgItem.setOpts(opacity=alpha)
        imgItem.setZValue(-10)
        plotItem.addItem(imgItem)

    def drawMeridianLimits(self, plotItem: pg.PlotItem) -> None:
        slew = self.app.dReg.mount.instance.setting.meridianLimitSlew
        track = self.app.dReg.mount.instance.setting.meridianLimitTrack
        mSlew = pg.QtWidgets.QGraphicsRectItem(180 - slew, 0, 2 * slew, 90)
        mSlew.setPen(pg.mkPen(color=self.rgb2hex(self.M_YELLOW1)))
        mSlew.setBrush(pg.mkBrush(color=self.rgb2hex(self.M_YELLOW) + "40"))
        mSlew.setZValue(10)
        plotItem.addItem(mSlew)
        mTrack = pg.QtWidgets.QGraphicsRectItem(180 - track, 0, 2 * track, 90)
        mTrack.setPen(pg.mkPen(color=self.rgb2hex(self.M_YELLOW1)))
        mTrack.setBrush(pg.mkBrush(color=self.rgb2hex(self.M_YELLOW) + "40"))
        mTrack.setZValue(20)
        plotItem.addItem(mTrack)

    def drawHorizonLimits(self, plotItem: pg.PlotItem) -> None:
        high = self.app.dReg.mount.instance.setting.horizonLimitHigh
        low = self.app.dReg.mount.instance.setting.horizonLimitLow
        hLow = pg.QtWidgets.QGraphicsRectItem(0, high, 360, 90 - high)
        hLow.setPen(pg.mkPen(color=self.rgb2hex(self.M_RED1)))
        hLow.setBrush(pg.mkBrush(color=self.rgb2hex(self.M_RED) + "40"))
        hLow.setZValue(0)
        plotItem.addItem(hLow)
        hHigh = pg.QtWidgets.QGraphicsRectItem(0, 0, 360, low)
        hHigh.setPen(pg.mkPen(color=self.rgb2hex(self.M_RED1)))
        hHigh.setBrush(pg.mkBrush(color=self.rgb2hex(self.M_RED) + "40"))
        hHigh.setZValue(0)
        plotItem.addItem(hHigh)

    @Slot()
    def redrawAll(self) -> None:
        self.hemisphereDraw.drawTab()
        self.horizonDraw.drawTab()
