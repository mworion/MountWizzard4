import numpy as np
import pyqtgraph as pg
import pytest
from collections.abc import Callable
from mw4.base.appProtocol import AppProtocol
from mw4.gui.extWindows.satelliteMapW import SatelliteMapWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication
from skyfield.api import EarthSatellite, wgs84
from unittest import mock

SATELLITE_TLE = (
    "CALSPHERE 1",
    "1 00900U 64063C   22026.93541167  .00000330  00000+0  34283-3 0  9994",
    "2 00900  90.1667  38.3458 0029262  87.9699 341.0031 13.73667773851231",
)


@pytest.fixture(scope="module")
def mapWindow(qapp: QApplication, makeApp: Callable[..., AppProtocol]) -> SatelliteMapWindow:
    window = SatelliteMapWindow(app=makeApp(), title="Satellite Map")
    yield window
    qapp.processEvents()


@pytest.fixture(scope="module")
def satellite() -> EarthSatellite:
    return EarthSatellite(*SATELLITE_TLE[1:], name=SATELLITE_TLE[0])


def test_initConfig_loadsMapAndStoredWindowPosition(
    mapWindow: SatelliteMapWindow,
) -> None:
    savedPosition = {"x": 12}
    mapWindow.app.config["WindowSatelliteMap"] = savedPosition
    with mock.patch.object(mapWindow, "setPositionWindow") as setPositionWindow:
        mapWindow.initConfig()

    assert mapWindow.world
    assert set(mapWindow.world) == set(range(len(mapWindow.world)))
    setPositionWindow.assert_called_once_with(savedPosition)


@pytest.mark.parametrize("hasStoredConfig", [False, True])
def test_storeConfig_createsWindowConfig(
    mapWindow: SatelliteMapWindow, hasStoredConfig: bool
) -> None:
    if hasStoredConfig:
        mapWindow.app.config["WindowSatelliteMap"] = {"old": True}
    else:
        mapWindow.app.config.pop("WindowSatelliteMap", None)

    with mock.patch.object(mapWindow, "getPositionWindow") as getPositionWindow:
        mapWindow.storeConfig()

    assert mapWindow.app.config["WindowSatelliteMap"] == {}
    getPositionWindow.assert_called_once_with(mapWindow.app.config["WindowSatelliteMap"])


def test_closeEvent_storesConfigAndCloses(
    mapWindow: SatelliteMapWindow,
) -> None:
    event = QCloseEvent()
    with mock.patch.object(MWidget, "closeEvent") as closeEvent:
        mapWindow.closeEvent(event)

    assert "WindowSatelliteMap" in mapWindow.app.config
    closeEvent.assert_called_once_with(event)


def test_showWindow_emitsSatelliteRequestAndShows(mapWindow: SatelliteMapWindow) -> None:
    satelliteRequest = QSignalSpy(mapWindow.app.signals.model.sendSatelliteData)

    with mock.patch.object(MWidget, "show") as show:
        mapWindow.showWindow()

    assert satelliteRequest.count() == 1
    assert satelliteRequest.at(0) == [[], []]
    show.assert_called_once_with()


def test_colorChange_restylesAndRequestsSatelliteData(
    mapWindow: SatelliteMapWindow,
) -> None:
    satelliteRequest = QSignalSpy(mapWindow.app.signals.model.sendSatelliteData)
    with (
        mock.patch.object(mapWindow, "setStyleSheet") as setStyleSheet,
        mock.patch.object(mapWindow.ui.satEarth, "colorChange") as colorChange,
    ):
        mapWindow.colorChange()

    setStyleSheet.assert_called_once_with(mapWindow.mw4Style)
    colorChange.assert_called_once_with()
    assert satelliteRequest.count() == 1
    assert satelliteRequest.at(0) == [[], []]


def test_loadMap_returnsMatchingCoordinateArrays() -> None:
    world = SatelliteMapWindow.loadMap()

    assert isinstance(world, dict)
    assert world
    assert list(world) == list(range(len(world)))
    for segment in world.values():
        assert isinstance(segment["xDeg"], np.ndarray)
        assert isinstance(segment["yDeg"], np.ndarray)
        assert segment["xDeg"].size > 0
        assert segment["xDeg"].shape == segment["yDeg"].shape


def test_updatePositions_withoutSatelliteLeavesPositionUnchanged(
    mapWindow: SatelliteMapWindow,
) -> None:
    mapWindow.satellite = None
    mapWindow.plotSatPosEarth = pg.PlotDataItem(x=[1], y=[2])
    mapWindow.ui.satLatitude.setText("unchanged")
    mapWindow.ui.satLongitude.setText("unchanged")

    mapWindow.updatePositions(None, None)

    assert mapWindow.ui.satLatitude.text() == "unchanged"
    assert mapWindow.ui.satLongitude.text() == "unchanged"
    x, y = mapWindow.plotSatPosEarth.getData()
    np.testing.assert_allclose(x, [1])
    np.testing.assert_allclose(y, [2])


def test_updatePositions_showsComputedSubpoint(
    mapWindow: SatelliteMapWindow, satellite: EarthSatellite
) -> None:
    mapWindow.satellite = satellite
    now = mapWindow.obsSite.ts.tt_jd(2459523.2430)
    expected = wgs84.subpoint_of(mapWindow.satellite.at(now))
    mapWindow.plotSatPosEarth = pg.PlotDataItem()

    mapWindow.updatePositions(now, mapWindow.obsSite.location)

    assert mapWindow.ui.satLatitude.text() == f"{expected.latitude.degrees:3.2f}"
    assert mapWindow.ui.satLongitude.text() == f"{expected.longitude.degrees:3.2f}"
    x, y = mapWindow.plotSatPosEarth.getData()
    np.testing.assert_allclose(x, [expected.longitude.degrees])
    np.testing.assert_allclose(y, [expected.latitude.degrees])
    assert mapWindow.plotSatPosEarth.isVisible()


@pytest.mark.parametrize(
    ("data", "expectedSlices"),
    [
        ([1, 2, 3], [slice(0, 3)]),
        ([1, 2, 170, -180, -100], [slice(0, 3), slice(3, 5)]),
    ],
)
def test_unlinkWrap_splitsOnlyAcrossLongitudeWraps(
    data: list[float], expectedSlices: list[slice]
) -> None:
    assert list(SatelliteMapWindow.unlinkWrap(data)) == expectedSlices


def test_prepareEarth_clearsPlotAndSetsAxes() -> None:
    plotItem = pg.PlotItem()
    plotItem.addItem(pg.PlotDataItem(x=[1], y=[2]))

    SatelliteMapWindow.prepareEarth(plotItem)

    assert plotItem.listDataItems() == []
    assert plotItem.getViewBox().state["mouseEnabled"] == [True, True]


def test_drawShoreLine_addsWorldMapSegments(mapWindow: SatelliteMapWindow) -> None:
    mapWindow.world = {
        0: {"xDeg": np.array([1.0, 2.0]), "yDeg": np.array([3.0, 4.0])},
        1: {"xDeg": np.array([-1.0, -2.0]), "yDeg": np.array([-3.0, -4.0])},
    }
    plotItem = pg.PlotItem()

    mapWindow.drawShoreLine(plotItem)

    assert len(plotItem.items) == 2
    assert all(item.zValue() == -10 for item in plotItem.items)


def test_drawPosition_addsObserverMarker(mapWindow: SatelliteMapWindow) -> None:
    plotItem = pg.PlotItem()
    expectedLon = mapWindow.obsSite.location.longitude.degrees
    expectedLat = mapWindow.obsSite.location.latitude.degrees

    mapWindow.drawPosition(plotItem)

    assert len(plotItem.listDataItems()) == 1
    x, y = plotItem.listDataItems()[0].getData()
    np.testing.assert_allclose(x, [expectedLon])
    np.testing.assert_allclose(y, [expectedLat])


def test_prepareSatellite_createsSatelliteSymbol(mapWindow: SatelliteMapWindow) -> None:
    marker = mapWindow.prepareSatellite([12.0], [34.0])

    x, y = marker.getData()
    np.testing.assert_allclose(x, [12.0])
    np.testing.assert_allclose(y, [34.0])
    assert marker.opts["symbolSize"] == 40


def test_prepareEarthSatellite_addsHiddenSubpointMarker(
    mapWindow: SatelliteMapWindow, satellite: EarthSatellite
) -> None:
    plotItem = pg.PlotItem()

    marker = mapWindow.prepareEarthSatellite(plotItem, satellite)

    assert marker in plotItem.items
    assert marker.isVisible() is False
    assert marker.zValue() == 10
    assert marker.getData()[0].size == 1


def test_drawEarthTrajectory_addsOrbitAndFullPassTracks(
    mapWindow: SatelliteMapWindow, satellite: EarthSatellite
) -> None:
    ts = mapWindow.obsSite.ts
    start = ts.tt_jd(2459610)
    middle = ts.tt_jd(2459610.1)
    end = ts.tt_jd(2459610.2)
    mapWindow.satOrbits = [
        {"rise": start, "flip": middle, "settle": end},
        {"rise": middle, "settle": end},
    ]
    plotItem = pg.PlotItem()

    mapWindow.drawEarthTrajectory(plotItem, satellite)

    tracks = plotItem.listDataItems()
    assert len(tracks) >= 5
    assert any(track.zValue() == -10 for track in tracks)
    assert "flip" in mapWindow.satOrbits[1]


def test_drawEarth_composesMapLayersAndStoresSatelliteMarker(
    mapWindow: SatelliteMapWindow, satellite: EarthSatellite
) -> None:
    mapWindow.world = {}
    with (
        mock.patch.object(mapWindow, "drawShoreLine") as drawShoreLine,
        mock.patch.object(mapWindow, "drawPosition") as drawPosition,
        mock.patch.object(mapWindow, "drawEarthTrajectory") as drawTrajectory,
    ):
        mapWindow.drawEarth(satellite)

    plotItem = mapWindow.ui.satEarth.p[0]
    assert mapWindow.plotSatPosEarth in plotItem.items
    assert mapWindow.plotSatPosEarth.isVisible() is False
    drawShoreLine.assert_called_once_with(plotItem)
    drawPosition.assert_called_once_with(plotItem)
    drawTrajectory.assert_called_once_with(plotItem, satellite)


@pytest.mark.parametrize(
    ("orbits", "missingSite"),
    [([], False), ([{}], True)],
)
def test_drawSatellite_skipsEarthWhenOrbitOrSiteIsUnavailable(
    mapWindow: SatelliteMapWindow,
    satellite: EarthSatellite,
    orbits: list[dict],
    missingSite: bool,
) -> None:
    originalObsSite = mapWindow.obsSite
    mapWindow.obsSite = None if missingSite else originalObsSite
    try:
        with (
            mock.patch.object(mapWindow, "drawEarth") as drawEarth,
            mock.patch.object(mapWindow, "setWindowTitle") as setWindowTitle,
        ):
            mapWindow.drawSatellite(satellite, orbits, [], [], "CALSPHERE")
        drawEarth.assert_not_called()
        setWindowTitle.assert_called_once_with("Satellite CALSPHERE")
        assert mapWindow.satellite is satellite
        assert mapWindow.satOrbits is orbits
    finally:
        mapWindow.obsSite = originalObsSite


def test_drawSatellite_drawsEarthForAvailableOrbitAndSite(
    mapWindow: SatelliteMapWindow, satellite: EarthSatellite
) -> None:
    orbits = [{"rise": 1, "settle": 2}]
    with (
        mock.patch.object(mapWindow, "drawEarth") as drawEarth,
        mock.patch.object(mapWindow, "setWindowTitle") as setWindowTitle,
    ):
        mapWindow.drawSatellite(satellite, orbits, [30.0], [10.0], "CALSPHERE")

    drawEarth.assert_called_once_with(satellite)
    setWindowTitle.assert_called_once_with("Satellite CALSPHERE")
    assert mapWindow.satellite is satellite
    assert mapWindow.satOrbits is orbits
