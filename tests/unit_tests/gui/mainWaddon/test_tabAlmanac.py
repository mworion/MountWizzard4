import numpy as np
import pytest
from datetime import datetime
from dateutil.tz import tzlocal
from mw4.gui.mainWaddon.tabAlmanac import Almanac, MoonPhaseData
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtGui import QPixmap
from skyfield.api import wgs84
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def almanac(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.app.timeMgr.convertTime = mock.MagicMock(return_value="12:00:00")
    mainW.app.timeMgr.timeZoneString = mock.MagicMock(return_value="(UTC)")
    with mock.patch.object(Almanac, "showTwilightDataPlot"):
        window = Almanac(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.fixture(autouse=True)
def resetAlmanac(almanac):
    almanac.app.mount.obsSite.location = wgs84.latlon(
        latitude_degrees=20,
        longitude_degrees=10,
        elevation_m=500,
    )
    almanac.closing = False
    almanac.setColors()


def test_initConfigUpdatesColorSet(almanac):
    with mock.patch.object(almanac, "updateColorSet") as mockUpdate:
        almanac.initConfig()
        mockUpdate.assert_called_once()


def test_setColorsAppliesAllThemeColors(almanac):
    almanac.setColors()
    for widget in (
        almanac.ui.almanacDark,
        almanac.ui.almanacAstronomical,
        almanac.ui.almanacNautical,
        almanac.ui.almanacCivil,
    ):
        assert "rgba(" in widget.styleSheet()
        assert "border-color:" in widget.styleSheet()


def test_updateColorSetRefreshesAllDisplays(almanac):
    with (
        mock.patch.object(almanac, "setColors") as mockColors,
        mock.patch.object(almanac.ui.twilight, "colorChange") as mockPlotColors,
        mock.patch.object(almanac, "showTwilightDataList") as mockList,
        mock.patch.object(almanac, "showTwilightDataPlot") as mockPlot,
        mock.patch.object(almanac, "showMoonPhase") as mockMoon,
    ):
        almanac.updateColorSet()
        mockColors.assert_called_once()
        mockPlotColors.assert_called_once()
        mockList.assert_called_once()
        mockPlot.assert_called_once()
        mockMoon.assert_called_once()


@pytest.mark.parametrize(
    "hourValues",
    [[3, 15], [12, 12]],
)
def test_plotTwilightDataCreatesPlotAndNowLine(almanac, hourValues):
    ts = almanac.app.mount.obsSite.ts
    times = [
        ts.from_datetime(
            datetime.now(tz=tzlocal()).replace(
                hour=hour,
                minute=0,
                second=0,
                microsecond=0,
            )
        )
        for hour in hourValues
    ]
    result = (ts, ts.tt_jd([times[0].tt, times[1].tt]), np.array([1, 1]))

    almanac.plotTwilightData(result)

    plot = almanac.ui.twilight.p[0]
    assert plot.scene() is not None
    assert len(plot.scene().items()) >= 1


def test_listTwilightDataRendersEventsAndTitle(almanac):
    tsNow = almanac.app.mount.obsSite.ts.now()
    times = [tsNow, tsNow]
    almanac.listTwilightData(times, [1, 0])
    assert "12:00:00" in almanac.ui.twilightEvents.toPlainText()
    assert "Sun " in almanac.ui.sunAlmanacGroup.title()


def test_renderEventListRendersEventsInOrder(almanac):
    tsNow = almanac.app.mount.obsSite.ts.now()
    times = [tsNow, tsNow]
    almanac.renderEventList(
        almanac.ui.riseSetEventsMoon,
        times,
        [0, 1],
        ["rise", "set"],
        "%H:%M:%S",
    )
    assert almanac.ui.riseSetEventsMoon.toPlainText() == "12:00:00 rise\n12:00:00 set"


def test_calcTwilightDataReturnsTimesAndEvents(almanac):
    ts = almanac.app.mount.obsSite.ts
    location = wgs84.latlon(latitude_degrees=0, longitude_degrees=0, elevation_m=0)
    times, events = almanac.calcTwilightData(ts, location, 0, 0)
    assert len(times) >= 0
    assert len(events) == len(times)


def test_runnerCalcTwilightDataPlotReturnsSourceTimescaleData(almanac):
    location = wgs84.latlon(latitude_degrees=0, longitude_degrees=0, elevation_m=0)
    ts = almanac.app.mount.obsSite.ts
    now = ts.now()
    times = ts.tt_jd([now.tt, now.tt])
    events = np.array([1, 1])
    with mock.patch.object(almanac, "calcTwilightData", return_value=(times, events)):
        resultScale, resultTimes, resultEvents = almanac.runnerCalcTwilightDataPlot(
            ts,
            location,
            91,
        )
        assert resultScale is ts
        assert resultTimes is times
        assert resultEvents is events


def test_showTwilightDataPlotWithoutLocationDoesNotStartWorker(almanac):
    almanac.app.mount.obsSite.location = None
    almanac.workerCalcTwilightDataPlot = None
    almanac.showTwilightDataPlot()
    assert almanac.workerCalcTwilightDataPlot is None


def test_showTwilightDataPlotWithLocationStartsWorker(almanac):
    almanac.app.mount.obsSite.location = wgs84.latlon(
        latitude_degrees=0,
        longitude_degrees=0,
        elevation_m=0,
    )
    almanac.showTwilightDataPlot()
    assert almanac.workerCalcTwilightDataPlot is not None
    almanac.workerCalcTwilightDataPlot.release()


def test_showTwilightDataListWithoutLocationLeavesListEmpty(almanac):
    almanac.app.mount.obsSite.location = None
    almanac.ui.twilightEvents.clear()
    almanac.showTwilightDataList()
    assert almanac.ui.twilightEvents.toPlainText() == ""


def test_showTwilightDataListWithLocationPopulatesEvents(almanac):
    with mock.patch.object(almanac, "listTwilightData") as mockList:
        almanac.showTwilightDataList()
        mockList.assert_called_once()
        assert almanac.twilightTime is not None
        assert almanac.twilightEvents is not None


def test_calcMoonPhaseReturnsCompleteData(almanac):
    data = almanac.calcMoonPhase()
    assert isinstance(data, MoonPhaseData)
    assert 0 <= data.illumination <= 1
    assert 0 <= data.degree < 360
    assert 0 <= data.percent <= 100
    assert len(data.moonTimes) >= 0
    assert len(data.moonEvents) == len(data.moonTimes)
    assert len(data.nodeTimes) >= 0
    assert len(data.nodeEvents) == len(data.nodeTimes)


@pytest.mark.parametrize("degree", [45, 90, 135, 180, 225, 270, 315])
def test_generateMoonMaskForPhaseDegrees(almanac, degree):
    source = QPixmap(64, 64)
    source.fill()
    result = almanac.generateMoonMask(source, degree)
    assert not result.isNull()
    assert result.width() == source.width()
    assert result.height() == source.height()


def test_showMoonNumbersUpdatesAllLabels(almanac):
    ts = almanac.app.mount.obsSite.ts
    data = MoonPhaseData(0.75, 135, 37.5, 0, ts.now(), [0], ts.now(), [0])
    almanac.showMoonNumbers(data)
    assert almanac.ui.moonPhaseIllumination.text() == "75.0"
    assert almanac.ui.moonPhasePercent.text() == " 38"
    assert almanac.ui.moonPhaseDegree.text() == "135"
    assert almanac.ui.moonPhaseText.text()


def test_showMoonRiseSetRendersEventsAndTitle(almanac):
    ts = almanac.app.mount.obsSite.ts
    now = ts.now()
    times = ts.tt_jd([now.tt, now.tt])
    data = MoonPhaseData(0.5, 90, 25, 0, times, [0, 1], times, [0, 1])
    almanac.showMoonRiseSet(data)
    assert "12:00:00" in almanac.ui.riseSetEventsMoon.toPlainText()
    assert "Moon " in almanac.ui.moonAlmanacGroup.title()


def test_showMoonNodesRendersNodeEvents(almanac):
    ts = almanac.app.mount.obsSite.ts
    now = ts.now()
    times = ts.tt_jd([now.tt, now.tt])
    data = MoonPhaseData(0.25, 45, 12.5, 0, times, [0], times, [0, 1])
    almanac.showMoonNodes(data)
    assert "12:00:00" in almanac.ui.nodeEvents.toPlainText()


def test_renderMoonImageCreatesAndSetsPixmap(almanac):
    almanac.renderMoonImage(45)
    assert not almanac.ui.moonPic.pixmap().isNull()


def test_showMoonPhaseUsesCalculatedDataForAllSections(almanac):
    ts = almanac.app.mount.obsSite.ts
    now = ts.now()
    data = MoonPhaseData(0.20, 45, 20, 0, now, [0, 1], now, [0, 1])
    with (
        mock.patch.object(almanac, "calcMoonPhase", return_value=data),
        mock.patch.object(almanac, "showMoonNumbers") as mockNumbers,
        mock.patch.object(almanac, "showMoonRiseSet") as mockRiseSet,
        mock.patch.object(almanac, "showMoonNodes") as mockNodes,
        mock.patch.object(almanac, "renderMoonImage") as mockImage,
    ):
        almanac.showMoonPhase()
        mockNumbers.assert_called_once_with(data)
        mockRiseSet.assert_called_once_with(data)
        mockNodes.assert_called_once_with(data)
        mockImage.assert_called_once_with(45)
