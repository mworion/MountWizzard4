import numpy as np
import pyqtgraph as pg
import pytest
from collections.abc import Callable
from mw4.base.appProtocol import AppProtocol
from mw4.gui.extWindows.satelliteHorW import SatelliteHorizonWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication
from skyfield.api import Angle, EarthSatellite
from unittest import mock

SATELLITE_TLE = (
    "CALSPHERE 1",
    "1 00900U 64063C   22026.93541167  .00000330  00000+0  34283-3 0  9994",
    "2 00900  90.1667  38.3458 0029262  87.9699 341.0031 13.73667773851231",
)


@pytest.fixture(scope="module")
def horizonWindow(
    qapp: QApplication, makeApp: Callable[..., AppProtocol]
) -> SatelliteHorizonWindow:
    window = SatelliteHorizonWindow(app=makeApp(), title="Satellite Horizon")
    yield window
    qapp.processEvents()


@pytest.fixture(scope="module")
def satellite() -> EarthSatellite:
    return EarthSatellite(*SATELLITE_TLE[1:], name=SATELLITE_TLE[0])


def test_initConfig_passesStoredWindowPosition(horizonWindow: SatelliteHorizonWindow) -> None:
    savedPosition = {"x": 12}
    horizonWindow.app.config["WindowSatelliteHor"] = savedPosition
    with mock.patch.object(horizonWindow, "setPositionWindow") as setPositionWindow:
        horizonWindow.initConfig()
    setPositionWindow.assert_called_once_with(savedPosition)


@pytest.mark.parametrize("hasStoredConfig", [False, True])
def test_storeConfig_createsWindowConfig(
    horizonWindow: SatelliteHorizonWindow, hasStoredConfig: bool
) -> None:
    if hasStoredConfig:
        horizonWindow.app.config["WindowSatelliteHor"] = {"old": True}
    else:
        horizonWindow.app.config.pop("WindowSatelliteHor", None)

    with mock.patch.object(horizonWindow, "getPositionWindow") as getPositionWindow:
        horizonWindow.storeConfig()

    assert horizonWindow.app.config["WindowSatelliteHor"] == {}
    getPositionWindow.assert_called_once_with(horizonWindow.app.config["WindowSatelliteHor"])


def test_closeEvent_storesConfigAndCloses(
    horizonWindow: SatelliteHorizonWindow,
) -> None:
    horizonWindow.app.dReg.mount.signals.pointDone.connect(horizonWindow.updatePointerAltAz)
    horizonWindow.app.signals.ui.colorChange.connect(horizonWindow.colorChange)
    event = QCloseEvent()

    with mock.patch.object(MWidget, "closeEvent") as closeEvent:
        horizonWindow.closeEvent(event)

    assert "WindowSatelliteHor" in horizonWindow.app.config
    closeEvent.assert_called_once_with(event)


def test_showWindow_emitsSatelliteRequestAndShows(horizonWindow: SatelliteHorizonWindow) -> None:
    satelliteRequest = QSignalSpy(horizonWindow.app.signals.model.sendSatelliteData)

    with mock.patch.object(MWidget, "show") as show:
        horizonWindow.showWindow()

    assert satelliteRequest.count() == 1
    assert satelliteRequest.at(0) == [[], []]
    show.assert_called_once_with()


def test_colorChange_restylesAndRequestsSatelliteData(
    horizonWindow: SatelliteHorizonWindow,
) -> None:
    satelliteRequest = QSignalSpy(horizonWindow.app.signals.model.sendSatelliteData)
    with (
        mock.patch.object(horizonWindow, "setStyleSheet") as setStyleSheet,
        mock.patch.object(horizonWindow.ui.satHorizon, "colorChange") as colorChange,
    ):
        horizonWindow.colorChange()

    setStyleSheet.assert_called_once_with(horizonWindow.mw4Style)
    colorChange.assert_called_once_with()
    assert satelliteRequest.count() == 1
    assert satelliteRequest.at(0) == [[], []]


@pytest.mark.parametrize(
    ("initialVisibility", "status", "expectedVisibility"),
    [(True, False, False), (False, False, False), (True, True, True), (False, True, False)],
)
def test_setPointerVisibility_hidesWhenMountGoesDown(
    horizonWindow: SatelliteHorizonWindow,
    initialVisibility: bool,
    status: bool,
    expectedVisibility: bool,
) -> None:
    horizonWindow.pointerAltAz = pg.PlotDataItem()
    horizonWindow.pointerAltAz.setVisible(initialVisibility)

    horizonWindow.setPointerVisibility(status)

    assert horizonWindow.pointerAltAz.isVisible() is expectedVisibility


def test_updatePointerAltAz_updatesMarkerFromObservedCoordinates(
    horizonWindow: SatelliteHorizonWindow,
) -> None:
    horizonWindow.pointerAltAz = pg.PlotDataItem()
    horizonWindow.app.dReg.mount.instance.obsSite.Alt = Angle(degrees=80)
    horizonWindow.app.dReg.mount.instance.obsSite.Az = Angle(degrees=125)

    horizonWindow.updatePointerAltAz()

    x, y = horizonWindow.pointerAltAz.getData()
    np.testing.assert_allclose(x, [125])
    np.testing.assert_allclose(y, [80])
    assert horizonWindow.pointerAltAz.isVisible()


def test_updatePositions_withoutSatelliteLeavesPositionUnchanged(
    horizonWindow: SatelliteHorizonWindow,
) -> None:
    horizonWindow.satellite = None
    horizonWindow.plotSatPosHorizon = pg.PlotDataItem(x=[1], y=[2])
    horizonWindow.ui.satAltitude.setText("unchanged")
    horizonWindow.ui.satAzimuth.setText("unchanged")

    horizonWindow.updatePositions(None, None)

    assert horizonWindow.ui.satAltitude.text() == "unchanged"
    assert horizonWindow.ui.satAzimuth.text() == "unchanged"
    x, y = horizonWindow.plotSatPosHorizon.getData()
    np.testing.assert_allclose(x, [1])
    np.testing.assert_allclose(y, [2])


def test_updatePositions_showsComputedAltitudeAndAzimuth(
    horizonWindow: SatelliteHorizonWindow, satellite: EarthSatellite
) -> None:
    horizonWindow.satellite = satellite
    now = horizonWindow.obsSite.ts.tt_jd(2459523.2430)
    location = horizonWindow.obsSite.location
    difference = satellite - location
    altitude, azimuth, _ = difference.at(now).altaz()
    horizonWindow.plotSatPosHorizon = pg.PlotDataItem()

    horizonWindow.updatePositions(now, location)

    assert horizonWindow.ui.satAltitude.text() == f"{altitude.degrees:3.2f}"
    assert horizonWindow.ui.satAzimuth.text() == f"{azimuth.degrees:3.2f}"
    x, y = horizonWindow.plotSatPosHorizon.getData()
    np.testing.assert_allclose(x, [azimuth.degrees])
    np.testing.assert_allclose(y, [altitude.degrees])
    assert horizonWindow.plotSatPosHorizon.isVisible()


@pytest.mark.parametrize(
    ("data", "expectedSlices"),
    [
        ([1, 2, 3], [slice(0, 3)]),
        ([1, 2, 170, -180, -100], [slice(0, 3), slice(3, 5)]),
    ],
)
def test_unlinkWrap_splitsOnlyAcrossAzimuthWraps(
    data: list[float], expectedSlices: list[slice]
) -> None:
    assert list(SatelliteHorizonWindow.unlinkWrap(data)) == expectedSlices


def test_prepareHorizon_clearsPlotAndSetsAxes() -> None:
    plotItem = pg.PlotItem()
    plotItem.addItem(pg.PlotDataItem(x=[1], y=[2]))

    SatelliteHorizonWindow.prepareHorizon(plotItem)

    assert plotItem.listDataItems() == []
    assert plotItem.getViewBox().state["mouseEnabled"] == [True, True]


def test_prepareHorizonSatellite_addsHiddenSatelliteMarker(
    horizonWindow: SatelliteHorizonWindow, satellite: EarthSatellite
) -> None:
    horizonWindow.satellite = satellite
    plotItem = pg.PlotItem()

    marker = horizonWindow.prepareHorizonSatellite(plotItem)

    assert marker in plotItem.items
    assert marker.isVisible() is False
    assert marker.zValue() == 10
    assert marker.getData()[0].size == 1


def test_preparePointer_addsHiddenPointerMarker(horizonWindow: SatelliteHorizonWindow) -> None:
    plotItem = pg.PlotItem()

    marker = horizonWindow.preparePointer(plotItem)

    assert marker in plotItem.items
    assert marker.isVisible() is False
    assert marker.zValue() == 10
    np.testing.assert_allclose(marker.getData()[0], [180])
    np.testing.assert_allclose(marker.getData()[1], [45])


def test_drawHorizonTrajectory_addsOrbitAndCurrentTrajectory(
    horizonWindow: SatelliteHorizonWindow, satellite: EarthSatellite
) -> None:
    horizonWindow.satellite = satellite
    ts = horizonWindow.obsSite.ts
    start = ts.tt_jd(2459610)
    middle = ts.tt_jd(2459610.1)
    end = ts.tt_jd(2459610.2)
    horizonWindow.satOrbits = [
        {"rise": start, "flip": middle, "settle": end},
        {"rise": middle, "settle": end},
    ]
    plotItem = pg.PlotItem()
    altitude = np.array([30.0, 35.0])
    azimuth = np.array([10.0, 20.0])

    horizonWindow.drawHorizonTrajectory(plotItem, altitude, azimuth)

    currentTrajectory = [item for item in plotItem.listDataItems() if item.zValue() == -5]
    assert len(currentTrajectory) == 1
    x, y = currentTrajectory[0].getData()
    np.testing.assert_allclose(x, azimuth)
    np.testing.assert_allclose(y, altitude)
    assert len(plotItem.listDataItems()) >= 5
    assert "flip" in horizonWindow.satOrbits[1]


def test_drawHorizon_passesCurrentHorizonToWidget(
    horizonWindow: SatelliteHorizonWindow,
) -> None:
    horizon = horizonWindow.app.buildPoint.horizonP
    with mock.patch.object(horizonWindow.ui.satHorizon, "drawHorizon") as drawHorizon:
        horizonWindow.drawHorizon()
    drawHorizon.assert_called_once_with(horizon)


def test_drawHorizonView_composesPlotAndStoresMarkers(
    horizonWindow: SatelliteHorizonWindow,
) -> None:
    satelliteMarker = pg.PlotDataItem()
    pointerMarker = pg.PlotDataItem()
    with (
        mock.patch.object(horizonWindow, "prepareHorizon") as prepareHorizon,
        mock.patch.object(horizonWindow, "drawHorizonTrajectory") as drawTrajectory,
        mock.patch.object(
            horizonWindow, "prepareHorizonSatellite", return_value=satelliteMarker
        ) as prepareSatellite,
        mock.patch.object(
            horizonWindow, "preparePointer", return_value=pointerMarker
        ) as preparePointer,
        mock.patch.object(horizonWindow, "drawHorizon") as drawHorizon,
    ):
        horizonWindow.drawHorizonView([30.0], [10.0])

    plotItem = horizonWindow.ui.satHorizon.p[0]
    prepareHorizon.assert_called_once_with(plotItem)
    drawTrajectory.assert_called_once_with(plotItem, [30.0], [10.0])
    prepareSatellite.assert_called_once_with(plotItem)
    preparePointer.assert_called_once_with(plotItem)
    drawHorizon.assert_called_once_with()
    assert horizonWindow.plotSatPosHorizon is satelliteMarker
    assert horizonWindow.pointerAltAz is pointerMarker


def test_drawSatellite_storesSatelliteAndDrawsNamedHorizon(
    horizonWindow: SatelliteHorizonWindow, satellite: EarthSatellite
) -> None:
    orbits = [{"rise": 1}]
    with (
        mock.patch.object(horizonWindow, "drawHorizonView") as drawHorizonView,
        mock.patch.object(horizonWindow, "setWindowTitle") as setWindowTitle,
    ):
        horizonWindow.drawSatellite(satellite, orbits, [30.0], [10.0], "CALSPHERE")

    assert horizonWindow.satellite is satellite
    assert horizonWindow.satOrbits is orbits
    setWindowTitle.assert_called_once_with("Satellite CALSPHERE")
    drawHorizonView.assert_called_once_with([30.0], [10.0])
