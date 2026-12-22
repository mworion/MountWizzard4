# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pyqtgraph as pg
from mw4.gui.styles.styles import Styles
from mw4.gui.utilities.pyqtgraph.gCustomViewBox import CustomViewBox
from numpy.typing import ArrayLike
from PySide6.QtGui import QBrush, QFont, QPainterPath, QPen
from PySide6.QtWidgets import QApplication
from scipy.interpolate import griddata
from scipy.ndimage import uniform_filter
from typing import Any

# LabelItem.sizeHint can run during GraphicsWidget.__init__ before this exists.
setattr(pg.LabelItem, "_sizeHint", {})  # noqa: B010


class PlotBase(pg.GraphicsLayoutWidget, Styles):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs, show=False)
        pg.setConfigOptions(antialias=True, imageAxisOrder="row-major")
        self.pen: QPen = pg.mkPen(color=self.M_PRIM, width=1)
        self.penPink: QPen = pg.mkPen(color=self.M_PINK, width=1)
        self.brush: QBrush = pg.mkBrush(color=self.M_SEC)
        self.penGrid: QPen = pg.mkPen(color=self.M_SEC)
        self.brushGrid: QBrush = pg.mkBrush(color=self.rgb2hex(self.M_PRIM))
        self.penHorizon: QPen = pg.mkPen(color=self.rgb2hex(self.M_PRIM), width=1)
        self.brushHorizon: QBrush = pg.mkBrush(color=self.rgb2hex(self.M_PRIM2) + "80")
        self.defRange: dict = {}
        self.scatterItem: Any = None
        self.imageItem: Any = None
        self.barItem: Any = None
        self.horizon: Any = None
        self.p: list = []
        self.p.append(self.addPlot(viewBox=CustomViewBox()))
        self.setupItems()
        self.colorChange()

    def colorChange(self) -> None:
        self.pen = pg.mkPen(color=self.M_PRIM, width=1)
        self.penPink = pg.mkPen(color=self.M_PINK, width=1)
        self.penGrid = pg.mkPen(color=self.M_SEC)
        self.brush = pg.mkBrush(color=self.rgb2hex(self.M_PRIM))
        self.brushGrid = pg.mkBrush(color=self.rgb2hex(self.M_SEC))
        self.penHorizon = pg.mkPen(color=self.rgb2hex(self.M_PRIM), width=1)
        self.brushHorizon = pg.mkBrush(color=self.rgb2hex(self.M_PRIM2) + "80")
        self.setBackground("#00000000")
        for side in ("left", "top", "right", "bottom"):
            for plotItem in self.p:
                plotItem.getAxis(side).setPen(self.pen)
                plotItem.getAxis(side).setTextPen(self.pen)
            if self.barItem:
                self.barItem.getAxis(side).setPen(self.pen)
                self.barItem.getAxis(side).setTextPen(self.pen)

    def setupItems(self) -> None:
        for plotItem in self.p:
            plotItem.getViewBox().setMouseMode(pg.ViewBox.RectMode)
            plotItem.getViewBox().rbScaleBox.setPen(self.pen)
            plotItem.getViewBox().rbScaleBox.setBrush(self.brushGrid)
            plotItem.getViewBox().setMenuEnabled(False)
            plotItem.hideButtons()
            plotItem.disableAutoRange()
            plotItem.setOwnedByLayout(True)
            plotItem.showAxes(False, showValues=False)
            for side in ("left", "top", "right", "bottom"):
                plotItem.getAxis(side).setPen(self.pen)
                plotItem.getAxis(side).setTextPen(self.pen)
                plotItem.getAxis(side).setGrid(32)

    def addBarItem(self, interactive: bool = False, plotItem: pg.PlotItem | None = None) -> None:
        if plotItem is None:
            plotItem = self.p[0]
        self.barItem = pg.ColorBarItem(width=15, interactive=interactive, rounding=0.025)
        self.barItem.setVisible(False)
        for side in ("left", "top", "right", "bottom"):
            self.barItem.getAxis(side).setPen(self.pen)
            self.barItem.getAxis(side).setTextPen(self.pen)
        plotItem.layout.addItem(self.barItem, 2, 5)  # pyrefly: ignore[missing-attribute]
        plotItem.layout.setColumnFixedWidth(4, 5)  # pyrefly: ignore[missing-attribute]

    @staticmethod
    def toPolar(az: ArrayLike, alt: ArrayLike) -> tuple:
        az = np.array(az)
        alt = np.array(alt)
        theta = np.radians(90 - az)
        x = (90 - alt) * np.cos(theta)
        y = (90 - alt) * np.sin(theta)
        return x, y

    @staticmethod
    def findItemByName(plotItem: pg.PlotItem, name: str) -> Any:
        for item in plotItem.items:
            if getattr(item, "nameStr", None) == name:
                return item
        return None

    def drawHorizon(
        self, horizonP: list, plotItem: pg.PlotItem | None = None, polar: bool = False
    ) -> None:
        if plotItem is None:
            plotItem = self.p[0]

        plotItem.removeItem(self.findItemByName(plotItem, "horizon"))
        if len(horizonP) == 0:
            return
        if not plotItem.items:
            return

        alt, az = zip(*horizonP, strict=True)
        path = QPainterPath()
        if not polar:
            altF = np.concatenate([[0], [alt[0]], alt, [alt[-1]], [0]])
            azF = np.concatenate([[0], [0], az, [360], [360]])
        else:
            azF, altF = self.toPolar(az, alt)
            path.addEllipse(-90, -90, 180, 180)

        horPath = pg.arrayToQPath(azF, altF)
        path.addPath(horPath)
        horItem = pg.QtWidgets.QGraphicsPathItem(path)
        horItem.setPen(self.penHorizon)
        horItem.setBrush(self.brushHorizon)
        horItem.setZValue(-5)
        # pyrefly: ignore[missing-attribute]
        horItem.nameStr = "horizon"
        plotItem.addItem(horItem)

    def addIsoBasic(self, plotItem: pg.PlotItem, zm: np.ndarray, levels: int = 10) -> None:
        minE = np.min(zm)
        maxE = np.max(zm)

        for level in np.linspace(minE, maxE, levels):
            colorInx = (level - minE) / (maxE - minE) if maxE != minE else 0.0
            colorVal = self.colorMapStyle[0].mapToQColor(colorInx)
            colorVal.setAlpha(128)

            pd = pg.IsocurveItem()
            pd.setData(zm, level)
            pd.setZValue(10)
            # pyrefly: ignore[missing-attribute]
            pd.nameStr = "iso"
            pd.setPen(pg.mkPen(color=colorVal))
            plotItem.addItem(pd)
            QApplication.processEvents()

    def addIsoItem(
        self,
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        plotItem: pg.PlotItem | None = None,
        rangeX: np.ndarray | None = None,
        rangeY: np.ndarray | None = None,
        levels: int = 20,
    ) -> None:
        if plotItem is None:
            plotItem = self.p[0]
        if rangeX is None:
            rangeX = np.linspace(0, 360, 360)
        if rangeY is None:
            rangeY = np.linspace(0, 90, 90)

        xm, ym = np.meshgrid(rangeX, rangeY)
        zm = griddata((x, y), z, (xm, ym), method="linear", fill_value=np.min(z))
        zm = uniform_filter(zm, size=10)
        self.addIsoBasic(plotItem, zm, levels)

    def addIsoItemHorizon(
        self,
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        plotItem: pg.PlotItem | None = None,
        levels: int = 20,
    ) -> None:
        z = np.abs(z)
        az = np.concatenate([x - 360, x, x + 360])
        alt = np.concatenate([y, y, y])
        err = np.concatenate([z, z, z])
        self.addIsoItem(az, alt, err, plotItem=plotItem, levels=levels)

    def setGrid(self, y: ArrayLike = 0, plotItem: pg.PlotItem | None = None, **kwargs: Any) -> None:
        if plotItem is None:
            plotItem = self.p[0]
        textAngle = np.radians(150)
        if kwargs.get("reverse", False):
            maxR = 90
            stepLines = 10
            gridLines = range(10, maxR, stepLines)
            circle = pg.QtWidgets.QGraphicsEllipseItem(-maxR, -maxR, maxR * 2, maxR * 2)
            circle.setPen(self.pen)
            plotItem.addItem(circle)
        else:
            maxR = int(np.max(y))
            steps = 7
            gridLines = np.round(np.linspace(0, maxR, steps), 2)

        plotItem.addLine(x=0, pen=self.penGrid)
        plotItem.addLine(y=0, pen=self.penGrid)

        font = QFont(self.window().font().family(), int(self.window().font().pointSize() * 1.1))
        for r in gridLines:
            circle = pg.QtWidgets.QGraphicsEllipseItem(-r, -r, int(r * 2), int(r * 2))
            circle.setPen(self.penGrid)
            plotItem.addItem(circle)
            text = f"{int(90 - r)}" if kwargs.get("reverse", False) else f"{int(r)}"
            textItem = pg.TextItem(text=text, color=self.M_PRIM, anchor=(0.5, 0.5))
            textItem.setFont(font)
            textItem.setPos(float(r * np.cos(textAngle)), float(r * np.sin(textAngle)))
            plotItem.addItem(textItem)

        maxL = maxR * 1.1
        for text, x, yval in zip(
            ["N", "E", "S", "W", "NE", "SE", "SW", "NW"],
            [0, maxL, 0, -maxL, maxL * 0.75, maxL * 0.75, -maxL * 0.75, -maxL * 0.75],
            [maxL, 0, -maxL, 0, maxL * 0.75, -maxL * 0.75, -maxL * 0.75, maxL * 0.75],
            strict=True,
        ):
            textItem = pg.TextItem(color=self.M_PRIM, anchor=(0.5, 0.5))
            textItem.setHtml(f"<b>{text}</b>")
            textItem.setFont(font)
            textItem.setPos(x, yval)
            plotItem.addItem(textItem)

    def plotLoc(self, lat: float, plotItem: pg.PlotItem | None = None) -> None:
        if plotItem is None:
            plotItem = self.p[0]
        circle = pg.QtWidgets.QGraphicsEllipseItem(-2, -2, 4, 4)
        circle.setPen(self.pen)
        circle.setBrush(self.brush)
        circle.setPos(0, 90 - lat)
        plotItem.addItem(circle)
        circle = pg.QtWidgets.QGraphicsEllipseItem(-4, -4, 8, 8)
        circle.setPen(self.pen)
        circle.setPos(0, 90 - lat)
        plotItem.addItem(circle)
        circle = pg.QtWidgets.QGraphicsEllipseItem(-6, -6, 12, 12)
        circle.setPen(self.pen)
        circle.setPos(0, 90 - lat)
        plotItem.addItem(circle)
