# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pyqtgraph as pg
from mw4.base.transform import diffModulusAbs
from mw4.gui.mainWaddon.slewInterface import SlewInterface
from mw4.gui.utilities.nativeQt.qtMessageDialog import MWMessageDialog
from mw4.gui.utilities.qtGenerateSprites import makePointer
from mw4.gui.utilities.qtMain import MWidget
from pyqtgraph.GraphicsScene.mouseEvents import MouseClickEvent
from PySide6.QtCore import QPointF, Qt, Slot
from PySide6.QtGui import QFont
from skyfield.api import Angle
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mw4.gui.extWindows.hemisphere.hemisphereW import HemisphereWindow


class HemisphereDraw(MWidget):
    def __init__(self, parentWindow: "HemisphereWindow") -> None:
        super().__init__()
        self.parentWindow = parentWindow
        self.ui = parentWindow.ui
        self.app = parentWindow.app
        self.msg = parentWindow.msg
        self.slewInterface = SlewInterface(self)
        self.pointerDome: pg.QtWidgets.QGraphicsRectItem = pg.QtWidgets.QGraphicsRectItem()
        self.modelPointsText: list = []
        self.alignmentStars: pg.ScatterPlotItem = pg.ScatterPlotItem()
        self.alignmentStarsText: list = []

    def initConfig(self) -> None:
        self.app.dReg.mount.signals.pointDone.connect(self.drawPointer)
        self.app.dReg.dome.signals.azimuth.connect(self.setDomeAzimuth)
        self.app.dReg.dome.signals.deviceDisconnected.connect(self.drawDome)
        self.app.dReg.mount.signals.getModelDone.connect(self.drawTab)
        self.app.signals.hemisphere.updatePointMarker.connect(self.setupModel)
        self.app.signals.hemisphere.redrawHemisphere.connect(self.drawTab)
        self.app.signals.hemisphere.redrawHorizon.connect(self.drawHorizon)
        self.app.signals.ui.operationRunning.connect(self.enableOperationModeChange)
        self.app.timeMgr.update3s.connect(self.drawAlignmentStars)
        self.ui.showSlewPath.clicked.connect(self.drawTab)
        self.ui.showHorizon.clicked.connect(self.drawTab)
        self.ui.showAlignStar.clicked.connect(self.drawTab)
        self.ui.showMountLimits.clicked.connect(self.drawTab)
        self.ui.showCelestial.clicked.connect(self.drawTab)
        self.ui.showPolar.clicked.connect(self.drawTab)
        self.ui.showTerrain.clicked.connect(self.drawTab)
        self.ui.showIsoModel.clicked.connect(self.drawTab)
        self.ui.showTerrain.clicked.connect(self.drawTab)
        self.ui.azimuthShift.valueChanged.connect(self.drawTab)
        self.ui.altitudeShift.valueChanged.connect(self.drawTab)
        self.ui.terrainAlpha.valueChanged.connect(self.drawTab)
        self.ui.normalModeHem.clicked.connect(self.setOperationMode)
        self.ui.editModeHem.clicked.connect(self.setOperationMode)
        self.ui.alignmentModeHem.clicked.connect(self.setOperationMode)
        self.ui.hemisphere.p[0].scene().sigMouseMoved.connect(self.mouseMovedHemisphere)

    def closeTab(self) -> None:
        self.app.dReg.mount.signals.pointDone.disconnect(self.drawPointer)
        self.app.dReg.mount.signals.getModelDone.disconnect(self.drawTab)
        self.app.dReg.dome.signals.azimuth.disconnect(self.setDomeAzimuth)
        self.app.dReg.dome.signals.deviceDisconnected.disconnect(self.drawDome)
        self.app.signals.hemisphere.updatePointMarker.disconnect(self.setupModel)
        self.app.signals.hemisphere.redrawHemisphere.disconnect(self.drawTab)
        self.app.signals.hemisphere.redrawHorizon.disconnect(self.drawHorizon)
        self.app.signals.ui.operationRunning.disconnect(self.enableOperationModeChange)
        self.app.timeMgr.update3s.disconnect(self.drawAlignmentStars)

    @Slot()
    def setPointerVisibility(self) -> None:
        visible = bool(self.app.dReg.mount.stat)
        for plotItem in self.ui.hemisphere.p:
            item = self.ui.hemisphere.findItemByName(plotItem, "pointer")
            if item:
                item.setVisible(visible)

    def mouseMovedHemisphere(self, pos: QPointF) -> None:
        viewBox = self.ui.hemisphere.p[0].getViewBox()
        self.parentWindow.mouseMoved(viewBox, pos)

    @Slot(int)
    def enableOperationModeChange(self, status: int) -> None:
        isRunning = status != 0
        if isRunning:
            self.ui.normalModeHem.setChecked(True)
            self.ui.editModeHem.setChecked(False)
            self.ui.alignmentModeHem.setChecked(False)
            self.setOperationMode()
        self.ui.operationModeGroup.setEnabled(not isRunning)

    def setOperationMode(self) -> None:
        if self.ui.editModeHem.isChecked():
            self.drawModelPoints()
        elif self.ui.alignmentModeHem.isChecked():
            self.ui.showAlignStar.setChecked(True)
            self.app.buildPoint.clearBuildP()
        else:
            self.setupModel()
        self.app.signals.hemisphere.redrawHemisphere.emit()

    def prepareView(self) -> None:
        plotItem = self.ui.hemisphere.p[0]
        self.parentWindow.preparePlotItem(plotItem)
        polarItem = self.ui.hemisphere.p[1]
        self.parentWindow.preparePolarItem(polarItem)
        self.modelPointsText = []
        self.alignmentStarsText = []
        plotItem.getViewBox().callbackMDC = self.mouseDoubleClick

    def drawCelestialEquator(self) -> None:
        celestial = self.app.buildPoint.generateCelestialEquator()
        if not celestial:
            return

        for i, plotItem in enumerate(self.ui.hemisphere.p):
            alt, az = zip(*celestial, strict=True)
            alt = np.array(alt)
            az = np.array(az)
            pd = pg.ScatterPlotItem()
            if i == 1:
                az, alt = self.ui.hemisphere.toPolar(az, alt)
            pd.setData(
                x=az,
                y=alt,
                symbol="o",
                pen=pg.mkPen(color=self.M_TER1, width=0.9),
                brush=pg.mkBrush(color=self.M_TER),
                size=0.9,
            )
            plotItem.addItem(pd)

    @Slot()
    def drawHorizon(self) -> None:
        p0 = self.ui.hemisphere.p[0]
        p1 = self.ui.hemisphere.p[1]
        self.ui.hemisphere.drawHorizon(self.app.buildPoint.horizonP, plotItem=p0)
        self.ui.hemisphere.drawHorizon(self.app.buildPoint.horizonP, plotItem=p1, polar=True)

    def setupAlignmentStars(self) -> None:
        plotItem = self.ui.hemisphere.p[0]
        hip = self.app.hipparcos
        self.alignmentStarsText = []
        pd = pg.ScatterPlotItem(symbol="star", size=6, pen=pg.mkPen(color=self.M_YELLOW1))
        pd.setZValue(30)
        self.alignmentStars = pd
        plotItem.addItem(pd)
        for _ in range(len(hip.name)):
            textItem = pg.TextItem(anchor=(0.5, 1.1))
            self.alignmentStarsText.append(textItem)
            plotItem.addItem(textItem)

    def calculateRelevance(self, alt: float, az: float) -> float:
        isNorth = self.app.dReg.mount.instance.obsSite.location.latitude.degrees > 0
        altFak = 1 - np.minimum(np.abs(alt - 30), 35) / 35
        if isNorth:
            azFak = 1 - np.minimum(diffModulusAbs(0, az - 180, 360), 75) / 75
        else:
            azFak = 1 - np.minimum(diffModulusAbs(0, az, 360), 75) / 75
        sumFak = np.sqrt(altFak * azFak)
        return sumFak

    def selectFontParam(self, relevance: float) -> tuple:
        cMap = pg.ColorMap([0, 0.6, 1.0], [self.M_RED, self.M_YELLOW, self.M_GREEN])
        color = cMap[float(relevance)]
        size = 8 + int(relevance * 5)
        return color, size

    @Slot()
    def drawAlignmentStars(self) -> None:
        if not self.ui.showAlignStar.isChecked():
            return

        hip = self.app.hipparcos
        hip.calculateAlignStarPositionsAltAz()
        isAlignMode = self.ui.alignmentModeHem.isChecked()
        self.alignmentStars.setData(x=hip.az, y=hip.alt)
        for i, val in enumerate(zip(hip.alt, hip.az, hip.name, strict=True)):
            alt, az, name = val
            color = self.M_YELLOW if isAlignMode else self.M_YELLOW1

            size = 10 if isAlignMode else 6
            if isAlignMode:
                rel = self.calculateRelevance(alt=alt, az=az)
                fontColor, fontSize = self.selectFontParam(rel)
            else:
                fontSize = 8
                fontColor = self.M_TER1

            item = self.alignmentStars.points()[i]
            item.setPen(pg.mkPen(color=color))
            item.setBrush(pg.mkBrush(color=color))
            item.setSize(size)
            font = QFont(
                self.window().font().family(),
                int(self.window().font().pointSize() * fontSize / 9),
            )
            self.alignmentStarsText[i].setText(name)
            self.alignmentStarsText[i].setFont(font)
            self.alignmentStarsText[i].setColor(fontColor)
            self.alignmentStarsText[i].setPos(az, alt)
            self.alignmentStarsText[i].setZValue(30)

    def setModelPointsAppearanceInPlot(self, item, statusList) -> None:
        isEdit = self.ui.editModeHem.isChecked()
        for i, status in enumerate(statusList):
            col = [self.M_TER, self.M_RED, self.M_GREEN]
            colActive = col[status]
            color = self.M_PINK if isEdit else colActive
            sym = ["o", "x", "d"]
            symbol = sym[status]

            spot = item.scatter.points()[i]
            spot.setPen(pg.mkPen(color=color, width=1.5))
            spot.setBrush(pg.mkBrush(color=color))
            spot.setSymbol(symbol)

    def drawModelPoints(self) -> None:
        if not self.app.buildPoint.buildP:
            for plotItem in self.ui.hemisphere.p:
                item = self.ui.hemisphere.findItemByName(plotItem, "model")
                if item:
                    item.setData(x=[], y=[])
            return

        y, x, statusList = zip(*self.app.buildPoint.buildP, strict=True)
        for index, plotItem in enumerate(self.ui.hemisphere.p):
            item = self.ui.hemisphere.findItemByName(plotItem, "model")
            if not item:
                continue
            if index == 1:
                x, y = self.ui.hemisphere.toPolar(x, y)
            item.setData(x=x, y=y)
            self.setModelPointsAppearanceInPlot(item, statusList)

    def drawModelText(self) -> None:
        if not self.app.buildPoint.buildP:
            for textItem in self.modelPointsText:
                self.ui.hemisphere.p[0].removeItem(textItem)
            self.modelPointsText = []
            return

        plotItem = self.ui.hemisphere.p[0]
        for textItem in self.modelPointsText:
            self.ui.hemisphere.p[0].removeItem(textItem)
        self.modelPointsText = []
        isEdit = self.ui.editModeHem.isChecked()
        facFont = 1 if isEdit else 0.85
        font = QFont(
            self.window().font().family(),
            int(self.window().font().pointSize() * facFont),
        )
        for i, (alt, az, act) in enumerate(self.app.buildPoint.buildP):
            col = [self.M_TER, self.M_RED, self.M_GREEN]
            colActive = col[int(act)]
            color = self.M_PINK if isEdit else colActive
            text = f"{i:02d}"
            textItem = pg.TextItem(anchor=(0.5, 1.1))
            textItem.setText(text)
            textItem.setFont(font)
            textItem.setColor(color)
            textItem.setPos(az, alt)
            textItem.setZValue(40)
            self.modelPointsText.append(textItem)
            plotItem.addItem(textItem)

    def updateDataBuildPoints(self, x: list[float], y: list[float]) -> None:
        bp = [[y, x, self.app.buildPoint.UNPROCESSED] for y, x in zip(y, x, strict=True)]
        self.app.buildPoint.buildP = bp
        self.drawModelPoints()
        self.drawModelText()
        self.app.signals.hemisphere.buildPointsChanged.emit()

    @Slot()
    def setupModel(self) -> None:
        for i, plotItem in enumerate(self.ui.hemisphere.p):
            if self.ui.showSlewPath.isChecked():
                pen = pg.mkPen(color=self.rgb2hex(self.M_TER), style=Qt.PenStyle.DashLine)
            else:
                pen = None

            if self.ui.editModeHem.isChecked():
                pd = pg.PlotDataItem(
                    symbolBrush=pg.mkBrush(color=self.M_PINK),
                    symbolPen=pg.mkPen(color=self.M_PINK1, width=2),
                    symbolSize=10,
                    symbol="o",
                    connect="all",
                    pen=pen,
                )
                # pyrefly: ignore[missing-attribute]
                pd.nameStr = "model"
                vb = plotItem.getViewBox()
                vb.setPlotDataItem(pd)
                if i == 0:
                    vb.updateData = self.updateDataBuildPoints
            else:
                pd = pg.PlotDataItem(
                    symbolBrush=pg.mkBrush(color=self.M_TER),
                    symbolPen=pg.mkPen(color=self.M_TER1, width=2),
                    symbolSize=8,
                    symbol="o",
                    connect="all",
                    pen=pen,
                )
                # pyrefly: ignore[missing-attribute]
                pd.nameStr = "model"
                vb = plotItem.getViewBox()
                if i == 0:
                    vb.setPlotDataItem(None)
                    vb.updateData = None
            pd.setZValue(40)
            plotItem.addItem(pd)

        self.drawModelPoints()
        self.drawModelText()

    def setupPointer(self) -> None:
        for plotItem in self.ui.hemisphere.p:
            symbol = makePointer()
            pd = pg.ScatterPlotItem(symbol=symbol, size=40)
            pd.setData(x=[0], y=[0])
            pd.setPen(pg.mkPen(color=self.M_PINK))
            pd.setZValue(60)
            # pyrefly: ignore[missing-attribute]
            pd.nameStr = "pointer"
            plotItem.addItem(pd)
            pd.setVisible(False)

    def drawPointer(self) -> None:
        items = []
        for plotItem in self.ui.hemisphere.p:
            item = self.ui.hemisphere.findItemByName(plotItem, "pointer")
            if item:
                items.append(item)
                item.setVisible(True)
        if not items:
            return
        obsSite = self.app.dReg.mount.instance.obsSite
        alt = obsSite.Alt.degrees
        az = obsSite.Az.degrees
        items[0].setData(x=[az], y=[alt])
        # pyrefly: ignore[bad-argument-type]
        x, y = self.ui.hemisphere.toPolar([az], [alt])
        items[1].setData(x=x, y=y)

    def setupDome(self) -> None:
        plotItem = self.ui.hemisphere.p[0]
        self.pointerDome = pg.QtWidgets.QGraphicsRectItem(165, 1, 30, 88)
        self.pointerDome.setPen(pg.mkPen(color=self.M_SEC))
        self.pointerDome.setBrush(pg.mkBrush(color=self.M_SEC))
        self.pointerDome.setVisible(False)
        plotItem.addItem(self.pointerDome)

    @Slot(object)
    def setDomeAzimuth(self, azimuth: float) -> None:
        self.pointerDome.setRect(azimuth - 15, 1, 30, 88)
        self.pointerDome.setVisible(True)

    @Slot()
    def drawDome(self) -> None:
        visible = bool(self.app.dReg.dome.stat)
        self.pointerDome.setVisible(visible)

    def drawModelIsoCurve(self) -> None:
        model = self.app.dReg.mount.instance.model
        if len(model.starList) == 0:
            return
        alt = np.array([x.alt.degrees for x in model.starList])
        az = np.array([x.az.degrees for x in model.starList])
        err = np.array([x.errorRMS for x in model.starList])

        self.ui.hemisphere.addIsoItemHorizon(az, alt, err)

    def slewDirect(self, posView: QPointF) -> None:
        azimuth = Angle(degrees=int(posView.x() + 0.5))
        altitude = Angle(degrees=int(posView.y() + 0.5))

        question = "<b>Manual slewing to coordinate</b>"
        question += "<br><br>Selected coordinates are:<br>"
        col = self.rgb2hex(self.M_PRIM)
        question += f"<font color={col}> Altitude: {altitude.degrees:3.1f}°"
        question += f"   Azimuth: {azimuth.degrees:3.1f}°</font>"
        question += "<br><br>Would you like to start slewing?<br>"

        if not MWMessageDialog.question(self.parentWindow, "Slewing mount", question):
            return
        self.slewInterface.slewTargetAltAz(altitude, azimuth)

    def slewStar(self, posView: QPointF) -> None:
        spot = self.alignmentStars.pointsAt(posView)
        if len(spot) == 0:
            return

        index = spot[0].index()
        hip = self.app.hipparcos
        name = hip.name[index]
        ra, dec = hip.getAlignStarRaDecFromName(hip.name[index])
        if ra is None or dec is None:
            return

        question = "<b>Polar / Ortho Alignment procedure</b>"
        question += "<br>Selected alignment star: "
        col = self.rgb2hex(self.M_PRIM)
        question += f"<font color={col}>{name}.</font>"
        question += "<br>Would you like to start alignment?<br>"
        isDAT = self.app.dReg.mount.instance.setting.statusDualAxisTracking
        col = self.rgb2hex(self.M_YELLOW)
        warning = f"<br><i><font color={col}>"
        warning += "Dual Axis Tracking is actually enabled!<br>"
        warning += "It should be off during alignment process.</font></i>"

        buttons = ["Cancel", "Ortho Align", "Polar Align"]
        question = question + warning if isDAT else question
        reply = MWMessageDialog.question(self.parentWindow, "Slewing mount", question, buttons)
        if reply not in (1, 2):
            return
        alignType = "ortho" if reply == 1 else "polar"

        t = f"Align [{alignType}] to [{name}]"
        self.msg.emit(1, "Hemisphere", "Align", t)
        self.slewInterface.slewTargetRaDec(
            Angle(hours=ra), Angle(degrees=dec), slewType=alignType, epoch="JNow"
        )

    def mouseDoubleClick(self, _: MouseClickEvent, posView: QPointF) -> None:
        if self.ui.alignmentModeHem.isChecked():
            self.slewStar(posView)
        elif self.ui.normalModeHem.isChecked():
            self.slewDirect(posView)

    @Slot()
    def drawTab(self) -> None:
        hasModel = bool(self.app.dReg.mount.instance.model.numberStars)
        self.ui.alignmentModeHem.setEnabled(hasModel)
        self.ui.showIsoModel.setEnabled(hasModel)
        isMount = bool(self.app.dReg.mount.stat)
        self.ui.showMountLimits.setEnabled(isMount)

        self.prepareView()
        if self.ui.showCelestial.isChecked():
            self.drawCelestialEquator()
        if self.ui.showTerrain.isChecked():
            self.parentWindow.drawTerrainImage(self.ui.hemisphere.p[0])
        if self.ui.showMountLimits.isChecked():
            self.parentWindow.drawMeridianLimits(self.ui.hemisphere.p[0])
            self.parentWindow.drawHorizonLimits(self.ui.hemisphere.p[0])
        if self.ui.showIsoModel.isChecked():
            self.drawModelIsoCurve()
        self.setupAlignmentStars()
        self.drawAlignmentStars()
        self.setupModel()
        self.setupPointer()
        self.setupDome()
        self.ui.hemisphere.p[1].getViewBox().rightMouseRange()
        if self.ui.showHorizon.isChecked():
            self.drawHorizon()
