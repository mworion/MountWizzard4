# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import cv2
import numpy as np
import pyqtgraph as pg
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.qtGenerateSprites import makePointer
from mw4.gui.utilities.qtMain import MWidget
from pathlib import Path
from PySide6.QtCore import QPointF, Slot
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mw4.gui.extWindows.hemisphere.hemisphereW import HemisphereWindow


class HorizonDraw(MWidget):
    def __init__(self, parentWindow: "HemisphereWindow") -> None:
        super().__init__()
        self.parentWindow = parentWindow
        self.ui = parentWindow.ui
        self.app = parentWindow.app
        self.msg = parentWindow.msg
        self.horizonPlot: pg.PlotDataItem = pg.PlotDataItem()
        self.imageTerrain: np.ndarray = np.zeros((0, 0))
        self.pointerHor: pg.ScatterPlotItem = pg.ScatterPlotItem()

    def initConfig(self) -> None:
        config = self.app.config.get("WindowHemisphere", {})
        fileName = config.get("horizonMaskFileName", "")
        self.ui.horizonMaskFileName.setText(fileName)
        horizonFile = self.app.mwGlob["configDir"] / (self.ui.horizonMaskFileName.text() + ".hpts")
        self.app.buildPoint.loadHorizonP(horizonFile)
        fileName = config.get("terrainFileName", "")
        self.ui.terrainFileName.setText(fileName)
        terrainFile = self.app.mwGlob["configDir"] / self.ui.terrainFileName.text()
        self.loadTerrainImage(terrainFile)
        self.ui.saveHorizonMask.clicked.connect(self.saveHorizonMask)
        self.ui.saveHorizonMaskAs.clicked.connect(self.saveHorizonMaskAs)
        self.ui.loadHorizonMask.clicked.connect(self.loadHorizonMask)
        self.ui.loadTerrainFile.clicked.connect(self.selectTerrainFile)
        self.ui.clearTerrainFile.clicked.connect(self.clearTerrainFile)
        self.ui.clearHorizonMask.clicked.connect(self.clearHorizonMask)
        self.ui.addPositionToHorizon.clicked.connect(self.addActualPosition)
        self.ui.showTerrain.clicked.connect(self.drawTab)
        self.ui.azimuthShift.valueChanged.connect(self.drawTab)
        self.ui.altitudeShift.valueChanged.connect(self.drawTab)
        self.ui.terrainAlpha.valueChanged.connect(self.drawTab)
        self.ui.normalModeHor.clicked.connect(self.setOperationMode)
        self.ui.editModeHor.clicked.connect(self.setOperationMode)
        self.app.signals.hemisphere.redrawHorizon.connect(self.drawTab)
        self.app.dReg.mount.signals.pointDone.connect(self.drawPointer)
        self.app.dReg.mount.signals.settingDone.connect(self.drawTab)
        self.ui.showMountLimits.clicked.connect(self.drawTab)
        self.ui.horizon.p[0].scene().sigMouseMoved.connect(self.mouseMovedHorizon)
        self.app.dReg.mount.signals.mountIsUp.connect(self.setPointerVisibility)

    def closeTab(self) -> None:
        self.app.dReg.mount.signals.pointDone.disconnect(self.drawPointer)
        self.app.dReg.mount.signals.settingDone.disconnect(self.drawTab)
        self.app.dReg.mount.signals.mountIsUp.disconnect(self.setPointerVisibility)

    @Slot(bool)
    def setPointerVisibility(self, status: bool) -> None:
        self.pointerHor.setVisible(status)

    def mouseMovedHorizon(self, pos: QPointF) -> None:
        viewBox = self.ui.horizon.p[0].getViewBox()
        self.parentWindow.mouseMoved(viewBox, pos)

    def loadTerrainImage(self, terrainFile: Path) -> None:
        if not terrainFile.is_file():
            self.imageTerrain = np.ones((240, 720)) * 128
            return

        imgLoad = np.array(cv2.imread(terrainFile, cv2.IMREAD_GRAYSCALE))
        height, width = imgLoad.shape
        if 2 * height != width:
            self.msg.emit(0, "Hemisphere", "Terrain", "Wrong aspect ration of image, should be 2:1")
            return

        imgLoad = cv2.resize(imgLoad, (360, 180))
        imgLoad = imgLoad[0:90, 0:360]
        imgLoad = cv2.flip(imgLoad, 0)
        self.imageTerrain = np.ones((240, 720)) * 128
        self.imageTerrain[30:120, 0:360] = imgLoad
        self.imageTerrain[30:120, 360:720] = imgLoad

    def selectTerrainFile(self) -> None:
        folder = self.app.mwGlob["configDir"]
        fileTypes = "Terrain images (*.jpg)"
        loadFilePath = MWFileDialog.getOpenFileName(
            self.parentWindow, "Open terrain image", folder, fileTypes
        )
        if not loadFilePath.is_file():
            return

        self.ui.terrainFileName.setText(loadFilePath.name)
        self.ui.showTerrain.setChecked(True)
        self.loadTerrainImage(loadFilePath)
        self.msg.emit(0, "Hemisphere", "Terrain", f"Mask {loadFilePath.name} loaded")
        self.parentWindow.redrawAll()

    def clearTerrainFile(self) -> None:
        self.ui.terrainFileName.setText("")
        self.ui.showTerrain.setChecked(False)
        self.parentWindow.redrawAll()

    def loadHorizonMask(self) -> None:
        folder = self.app.mwGlob["configDir"]
        fileTypes = "Horizon mask files (*.hpts);; CSV Files (*.csv);; MW3 Files (*.txt)"
        loadFilePath = MWFileDialog.getOpenFileName(
            self.parentWindow, "Open horizon mask file", folder, fileTypes
        )
        if not loadFilePath.is_file():
            return

        self.app.buildPoint.loadHorizonP(loadFilePath)
        self.ui.horizonMaskFileName.setText(loadFilePath.stem)
        self.msg.emit(0, "Hemisphere", "Horizon", f"Mask {loadFilePath.stem} loaded")
        self.app.signals.hemisphere.redrawHorizon.emit()

    def saveHorizonMask(self) -> None:
        fileName = self.ui.horizonMaskFileName.text()
        if not fileName:
            self.msg.emit(2, "Hemisphere", "Horizon", "Mask file name not given")
            return

        suc = self.app.buildPoint.saveHorizonP(fileName)
        if suc:
            self.msg.emit(0, "Hemisphere", "Horizon", f"Mask {fileName} saved")
        else:
            self.msg.emit(2, "Hemisphere", "Horizon", f"Mask {fileName} cannot no be saved")
        self.app.signals.hemisphere.redrawHorizon.emit()

    def saveHorizonMaskAs(self) -> None:
        folder = self.app.mwGlob["configDir"]
        saveFilePath = MWFileDialog.getSaveFileName(
            self.parentWindow, "Save horizon mask file", folder, "Horizon mask files (*.hpts)"
        )
        if not saveFilePath.stem:
            return
        if self.app.buildPoint.saveHorizonP(saveFilePath.stem):
            self.ui.horizonMaskFileName.setText(saveFilePath.stem)
            self.msg.emit(0, "Hemisphere", "Horizon", f"Mask {saveFilePath.stem} saved")
        else:
            self.msg.emit(
                2, "Hemisphere", "Horizon", f"Mask [{saveFilePath.stem}] cannot no be saved"
            )
        self.app.signals.hemisphere.redrawHorizon.emit()

    def setOperationMode(self) -> None:
        self.ui.addPositionToHorizon.setEnabled(self.ui.editModeHor.isChecked())
        self.app.signals.hemisphere.redrawHorizon.emit()

    def updateDataHorizonPoints(self, x: list, y: list) -> None:
        hp = [[y, x] for y, x in zip(y, x, strict=True)]
        hp.sort(key=lambda s: s[1]) if len(hp) > 1 else hp
        ys, xs = zip(*hp, strict=True)
        self.horizonPlot.setData(x=xs, y=ys)
        self.app.buildPoint.horizonP = hp
        self.drawTab()

    def clearHorizonMask(self) -> None:
        self.app.buildPoint.horizonP = []
        self.ui.horizonMaskFileName.setText("")
        self.app.signals.hemisphere.redrawHorizon.emit()

    def addActualPosition(self) -> None:
        vb = self.ui.horizon.p[0].getViewBox()
        az = self.app.dReg.mount.instance.obsSite.Az
        alt = self.app.dReg.mount.instance.obsSite.Alt
        az = az.degrees
        alt = alt.degrees
        # pyrefly: ignore[bad-argument-type]
        point = QPointF(az, alt)
        index = vb.getNearestPointIndex(point)
        if index is not None:
            vb.addUpdate(index, point)

    def prepareView(self) -> None:
        plotItem = self.ui.horizon.p[0]
        self.parentWindow.preparePlotItem(plotItem)

    def drawView(self) -> None:
        hp = self.app.buildPoint.horizonP
        if len(hp) == 0:
            return
        alt, az = zip(*hp, strict=True)
        alt = np.array(alt)
        az = np.array(az)
        self.horizonPlot.setData(x=az, y=alt)

    def setupPointer(self) -> None:
        plotItem = self.ui.horizon.p[0]
        symbol = makePointer()
        self.pointerHor = pg.ScatterPlotItem(symbol=symbol, size=40)
        self.pointerHor.setData(x=[0], y=[45])
        self.pointerHor.setPen(pg.mkPen(color=self.rgb2hex(self.M_PINK)))
        self.pointerHor.setZValue(10)
        plotItem.addItem(self.pointerHor)

    @Slot()
    def drawPointer(self) -> None:
        obsSite = self.app.dReg.mount.instance.obsSite
        alt = obsSite.Alt.degrees
        az = obsSite.Az.degrees
        self.pointerHor.setData(x=[az], y=[alt])
        self.pointerHor.setVisible(True)

    def setupView(self) -> None:
        plotItem = self.ui.horizon.p[0]
        if self.ui.editModeHor.isChecked():
            self.horizonPlot = pg.PlotDataItem(
                symbolBrush=pg.mkBrush(color=self.rgb2hex(self.M_PINK)),
                symbolPen=pg.mkPen(color=self.rgb2hex(self.M_PINK1), width=2),
                brush=pg.mkBrush(color=self.rgb2hex(self.M_PINK)),
                pen=pg.mkPen(color=self.rgb2hex(self.M_PINK1), width=2),
                symbolSize=10,
                symbol="o",
                connect="all",
            )
            plotItem.addItem(self.horizonPlot)
            vb = plotItem.getViewBox()
            vb.setPlotDataItem(self.horizonPlot)
            vb.updateData = self.updateDataHorizonPoints
            vb.setOpts(enableLimitX=True)
        else:
            self.horizonPlot = pg.PlotDataItem(
                symbolBrush=pg.mkBrush(color=self.M_PRIM),
                symbolPen=pg.mkPen(color=self.M_PRIM1, width=2),
                brush=pg.mkBrush(color=self.M_PRIM),
                pen=pg.mkPen(color=self.M_PRIM1, width=2),
                symbolSize=5,
                symbol="o",
                connect="all",
            )
            plotItem.addItem(self.horizonPlot)

    @Slot()
    def drawTab(self) -> None:
        self.prepareView()
        if self.ui.showTerrain.isChecked():
            self.parentWindow.drawTerrainImage(self.ui.horizon.p[0])
        if self.ui.showMountLimits.isChecked():
            self.parentWindow.drawMeridianLimits(self.ui.horizon.p[0])
            self.parentWindow.drawHorizonLimits(self.ui.horizon.p[0])
        self.setupView()
        self.drawView()
        if self.ui.editModeHor.isChecked():
            self.setupPointer()
            self.drawPointer()
