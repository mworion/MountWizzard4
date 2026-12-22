# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pyqtgraph as pg
from collections.abc import Iterator
from importlib.resources import as_file, files
from io import BytesIO
from mw4.base.appProtocol import AppProtocol
from mw4.gui.utilities.qtGenerateSprites import makeSat
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets import satelliteMap_ui
from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QCloseEvent
from skyfield.api import EarthSatellite, Timescale, wgs84
from skyfield.toposlib import GeographicPosition


class SatelliteMapWindow(MWidget):
    def __init__(self, app: AppProtocol, title: str) -> None:
        super().__init__()
        self.app = app
        self.obsSite = app.dReg.mount.instance.obsSite
        self.threadPool = app.threadPool
        self.ui = satelliteMap_ui.Ui_SatelliteMapDialog()
        self.ui.setupUi(self.ws)
        self.setNoFocus(self)
        self.setMinimumSize(self.HALF_WIDTH, self.HALF_HEIGHT)
        self.setWindowTitle("Satellite Map")
        self.satellite: EarthSatellite | None = None
        self.satOrbits: dict = {}
        self.plotSatPosEarth: pg.PlotDataItem = pg.PlotDataItem()
        self.colors = [self.M_RED, self.M_YELLOW, self.M_GREEN]
        self.pens = []
        self.world: dict = {}
        for color in self.colors:
            self.pens.append(pg.mkPen(color=color, width=2))
            self.pens.append(pg.mkPen(color=color, width=2, style=Qt.PenStyle.DotLine))
        self.penLocation = pg.mkPen(color=self.M_RED)
        self.brushLocation = pg.mkBrush(color=self.M_YELLOW)
        self.app.signals.model.showSatellite.connect(self.drawSatellite)
        self.app.signals.model.updateSatellite.connect(self.updatePositions)

    def initConfig(self) -> None:
        self.world: dict = self.loadMap()
        self.setPositionWindow(self.app.config.get("WindowSatelliteMap", {}))

    def storeConfig(self) -> None:
        configMain = self.app.config
        configMain["WindowSatelliteMap"] = {}
        config = configMain["WindowSatelliteMap"]
        self.getPositionWindow(config)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.storeConfig()
        self.app.signals.model.showSatellite.disconnect(self.drawSatellite)
        self.app.signals.model.updateSatellite.disconnect(self.updatePositions)
        super().closeEvent(event)

    def showWindow(self) -> None:
        self.app.signals.ui.colorChange.connect(self.colorChange)
        self.app.signals.model.sendSatelliteData.emit([], [])
        self.show()

    @Slot()
    def colorChange(self) -> None:
        self.setStyleSheet(self.mw4Style)
        self.ui.satEarth.colorChange()
        self.app.signals.model.sendSatelliteData.emit([], [])

    @staticmethod
    def loadMap() -> dict:
        with as_file(files("mw4").joinpath("assets/data/worldmap.npz")) as mapFile:
            raw = mapFile.read_bytes()
        data = np.load(BytesIO(raw))
        x_all: np.ndarray = data["x"]
        y_all: np.ndarray = data["y"]
        lengths: np.ndarray = data["lengths"]
        world: dict = {}
        offset: int = 0
        for i, length in enumerate(lengths):
            n = int(length)
            world[i] = {
                "xDeg": x_all[offset : offset + n],
                "yDeg": y_all[offset : offset + n],
            }
            offset += n
        return world

    @Slot(object, object)
    def updatePositions(self, now: Timescale, location: GeographicPosition) -> None:
        if self.satellite is None:
            return

        observe = self.satellite.at(now)
        subPoint = wgs84.subpoint_of(observe)
        self.ui.satLatitude.setText(f"{subPoint.latitude.degrees:3.2f}")
        self.ui.satLongitude.setText(f"{subPoint.longitude.degrees:3.2f}")
        lat = subPoint.latitude.degrees
        lon = subPoint.longitude.degrees
        self.plotSatPosEarth.setData(x=[lon], y=[lat])
        self.plotSatPosEarth.setVisible(True)

    @staticmethod
    def unlinkWrap(dat) -> Iterator[slice]:
        limits = (-180, 180)
        thresh = 0.97
        jump = np.nonzero(np.abs(np.diff(dat)) > ((limits[1] - limits[0]) * thresh))[0]
        lastIndex = 0
        for ind in jump:
            yield slice(lastIndex, ind + 1)
            lastIndex = ind + 1
        yield slice(lastIndex, len(dat))

    @staticmethod
    def prepareEarth(plotItem: pg.PlotItem) -> None:
        plotItem.showAxes(True, showValues=True)
        plotItem.getViewBox().setMouseMode(pg.ViewBox.PanMode)
        xTicks = [(x, f"{float(x):0.0f}") for x in np.arange(-135, 136, 45)]
        plotItem.getAxis("bottom").setTicks([xTicks])
        plotItem.getAxis("top").setTicks([xTicks])
        plotItem.setLabel("bottom", "Longitude [deg]")
        plotItem.setLabel("left", "Latitude [deg]")
        # pyrefly: ignore[missing-attribute]
        plotItem.setLimits(
            xMin=-180, xMax=180, yMin=-90, yMax=90, minXRange=360 / 4, minYRange=180 / 4
        )
        # pyrefly: ignore[missing-attribute]
        plotItem.setXRange(-180, 180)
        # pyrefly: ignore[missing-attribute]
        plotItem.setYRange(-90, 90)
        # pyrefly: ignore[missing-attribute]
        plotItem.disableAutoRange()
        # pyrefly: ignore[missing-attribute]
        plotItem.setMouseEnabled(x=True, y=True)
        plotItem.clear()

    def drawShoreLine(self, plotItem: pg.PlotItem) -> None:
        for key in self.world:
            shape = self.world[key]
            x = np.array(shape["xDeg"])
            y = np.array(shape["yDeg"])
            path = pg.arrayToQPath(x, y)
            poly = pg.QtWidgets.QGraphicsPathItem(path)
            poly.setPen(self.ui.satEarth.penHorizon)
            poly.setBrush(self.ui.satEarth.brushHorizon)
            poly.setZValue(-10)
            plotItem.addItem(poly)

    def drawPosition(self, plotItem: pg.PlotItem) -> None:
        lat = self.obsSite.location.latitude.degrees
        lon = self.obsSite.location.longitude.degrees
        pd = pg.PlotDataItem(
            x=[lon],
            y=[lat],
            symbol="o",
            symbolSize=9,
            symbolPen=self.penLocation,
            symbolBrush=self.brushLocation,
        )
        plotItem.addItem(pd)

    def prepareSatellite(self, x, y) -> pg.PlotDataItem:
        pd = pg.PlotDataItem(
            x=x,
            y=y,
            symbol=makeSat(),
            symbolSize=40,
            symbolPen=pg.mkPen(color=self.M_TER, width=1),
            symbolBrush=pg.mkBrush(color=self.M_TER2),
        )
        return pd

    def prepareEarthSatellite(
        self, plotItem: pg.PlotItem, satellite: EarthSatellite
    ) -> pg.PlotDataItem:
        subPoint = wgs84.subpoint_of(satellite.at(self.obsSite.ts.now()))
        lat = subPoint.latitude.degrees
        lon = subPoint.longitude.degrees
        pd = self.prepareSatellite([lon], [lat])
        pd.setVisible(False)
        pd.setZValue(10)
        plotItem.addItem(pd)
        return pd

    def drawEarthTrajectory(self, plotItem: pg.PlotItem, satellite: EarthSatellite) -> None:
        for i, satOrbit in enumerate(self.satOrbits):
            rise = satOrbit["rise"].tt
            settle = satOrbit["settle"].tt
            step = 0.005 * (settle - rise)
            if "flip" not in satOrbit:
                satOrbit["flip"] = satOrbit["settle"]

            flip = satOrbit["flip"].tt
            vector = np.arange(rise, flip, step)
            vecT = self.obsSite.ts.tt_jd(vector)
            subPoints = wgs84.subpoint_of(satellite.at(vecT))
            lat = subPoints.latitude.degrees
            lon = subPoints.longitude.degrees
            for slc in self.unlinkWrap(lon):
                pd = pg.PlotDataItem(x=lon[slc], y=lat[slc], pen=self.pens[2 * i])
                plotItem.addItem(pd)

            vector = np.arange(flip, settle, step)
            vecT = self.obsSite.ts.tt_jd(vector)
            subPoints = wgs84.subpoint_of(satellite.at(vecT))
            lat = subPoints.latitude.degrees
            lon = subPoints.longitude.degrees
            for slc in self.unlinkWrap(lon):
                pd = pg.PlotDataItem(x=lon[slc], y=lat[slc], pen=self.pens[2 * i + 1])
                plotItem.addItem(pd)

        rise = self.satOrbits[0]["rise"].tt
        settle = self.satOrbits[-1]["settle"].tt
        step = 0.001 * (settle - rise)
        vector = np.arange(rise - 0.15, settle, step)
        vecT = self.obsSite.ts.tt_jd(vector)
        subPoints = wgs84.subpoint_of(satellite.at(vecT))
        lat = subPoints.latitude.degrees
        lon = subPoints.longitude.degrees
        for slc in self.unlinkWrap(lon):
            pd = pg.PlotDataItem(x=lon[slc], y=lat[slc], pen=pg.mkPen(width=1, color=self.M_TER1))
            pd.setZValue(-10)
            plotItem.addItem(pd)

    def drawEarth(self, satellite: EarthSatellite) -> None:
        plotItem = self.ui.satEarth.p[0]
        self.prepareEarth(plotItem)
        self.drawShoreLine(plotItem)
        self.drawPosition(plotItem)
        self.plotSatPosEarth = self.prepareEarthSatellite(plotItem, satellite)
        self.drawEarthTrajectory(plotItem, satellite)

    @Slot(object, object, object, object, str)
    def drawSatellite(
        self,
        satellite: EarthSatellite,
        satOrbits: dict,
        altitude: list[float],
        azimuth: list[float],
        name: str,
    ) -> None:
        self.setWindowTitle(f"Satellite {name}")
        self.satellite = satellite
        self.satOrbits = satOrbits
        if not satOrbits or self.obsSite is None:
            return
        self.drawEarth(satellite)
