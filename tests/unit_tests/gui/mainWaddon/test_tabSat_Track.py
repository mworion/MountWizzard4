# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import mw4.gui.mainWaddon.tabSat_Track as satTrackModule
import numpy as np
import pytest
from contextlib import contextmanager
from mw4.base.tpool import Worker
from mw4.gui.mainWaddon.astroObjects import AstroObjects
from mw4.gui.mainWaddon.tabSat_Track import SatTrack
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from mw4.mountcontrol.tleParams import TLEParams
from PySide6.QtWidgets import QComboBox, QGroupBox, QTableWidget, QTableWidgetItem
from skyfield.api import Angle, EarthSatellite
from types import SimpleNamespace
from unittest import mock

TLE = [
    "NOAA 8",
    "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
    "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
]
CONFIG_KEYS = [
    "domeAutoFollowSat",
    "useInternalSatCalc",
    "satBeforeFlip",
    "satAfterFlip",
    "avoidHorizon",
    "trackingReplay",
]
CONFIG_DEFAULTS = [False, False, True, True, False, False]
PASS_KEYS = ["rise", "culminate", "settle", "flip", "date"]
SAT_LABELS = ["satelliteNumber", "satelliteDataAge", "satelliteEpoch", "satelliteName"]
UTC_TITLE = "(time is UTC)"
RISE = 2459215.5
FLIP = 2459215.6
SETTLE = 2459215.7


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = SatTrack(mainW)
    window.satellites = AstroObjects(
        mainW, "satellite", [""], QTableWidget(), QComboBox(), QGroupBox(), lambda: None
    )
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.fixture(autouse=True)
def resetState(function):
    function.satellite = None
    function.satOrbits = []
    function.workerPasses = None
    function.satellites.objects = {}
    function.app.timeMgr.unitTimeUTC = True
    function.app.dReg.mount.stat = False
    function.app.dReg.mount.instance.obsSite.status = 0
    function.app.dReg.dome.stat = False


@pytest.fixture(scope="module")
def satellite():
    return EarthSatellite(TLE[1], TLE[2], name=TLE[0])


@contextmanager
def recordSignal(signal):
    received = []

    def record(*args):
        received.append(args)

    signal.connect(record)
    try:
        yield received
    finally:
        signal.disconnect(record)


def fillSatTable(function, names):
    table = function.ui.listSats
    table.setSortingEnabled(False)
    table.clear()
    table.setColumnCount(2)
    table.setRowCount(len(names))
    for row, name in enumerate(names):
        table.setItem(row, 1, QTableWidgetItem(name))
    table.setCurrentCell(-1, -1)


def buildTleParams(function, flip):
    ts = function.app.dReg.mount.instance.obsSite.ts
    return SimpleNamespace(
        jdStart=ts.utc(2021, 1, 1, 10, 20, 30), jdEnd=ts.utc(2021, 1, 1, 10, 35, 40), flip=flip
    )


@pytest.mark.parametrize(
    "config, expected",
    [
        (
            {key: not value for key, value in zip(CONFIG_KEYS, CONFIG_DEFAULTS, strict=True)},
            [not value for value in CONFIG_DEFAULTS],
        ),
        ({}, CONFIG_DEFAULTS),
    ],
    ids=["stored", "defaults"],
)
def test_initConfig_setsWidgetsFromConfig(function, config, expected):
    for key, value in zip(CONFIG_KEYS, expected, strict=True):
        getattr(function.ui, key).setChecked(not value)

    with mock.patch.dict(function.app.config, {"WindowMain": config}):
        function.initConfig()

    assert [getattr(function.ui, key).isChecked() for key in CONFIG_KEYS] == expected


def test_initConfig_connectsTimebaseChangeOnlyOnce(function):
    function.timebaseConnected = False
    with mock.patch.dict(function.app.config, {"WindowMain": {}}):
        function.initConfig()
        function.initConfig()

    assert function.timebaseConnected is True


def test_initConfig_updatesGuiOnTimebaseChange(function):
    with mock.patch.dict(function.app.config, {"WindowMain": {}}):
        function.initConfig()

    with (
        mock.patch.object(function, "showSatPasses") as showPasses,
        mock.patch.object(function, "updateSatelliteTrackGui") as updateGui,
    ):
        function.app.signals.system.timebaseChanged.emit()

    showPasses.assert_called_with()
    updateGui.assert_called_with(function.app.dReg.mount.instance.satellite.tleParams)


@pytest.mark.parametrize("activeKey", CONFIG_KEYS)
def test_storeConfig_writesWidgetStates(function, activeKey):
    for key in CONFIG_KEYS:
        getattr(function.ui, key).setChecked(key == activeKey)
    config = {}

    with mock.patch.dict(function.app.config, {"WindowMain": config}):
        function.storeConfig()

    assert config == {key: key == activeKey for key in CONFIG_KEYS}


def test_setupIcons_assignsIconToEachButton(function):
    with mock.patch.object(function.mainW, "wIcon") as wIcon:
        function.setupIcons()

    assert wIcon.call_args_list == [
        mock.call(function.ui.stopSatelliteTracking, "cross-circle"),
        mock.call(function.ui.startSatelliteTracking, "start"),
        mock.call(function.ui.progSatFull, "run"),
        mock.call(function.ui.progSatFiltered, "run"),
        mock.call(function.ui.progSatSelected, "run"),
        mock.call(function.ui.progTrajectory, "run"),
    ]


@pytest.mark.parametrize(
    "isNewer, useInternal, expected",
    [(True, True, True), (True, False, False), (False, True, False), (False, False, False)],
)
def test_enableGuiFunctions_needsFirmwareAndInternalCalc(function, isNewer, useInternal, expected):
    function.ui.useInternalSatCalc.setChecked(useInternal)
    function.ui.trackingReplay.setEnabled(not expected)
    function.ui.progTrajectory.setEnabled(not expected)
    firmware = function.app.dReg.mount.instance.firmware
    with mock.patch.object(firmware, "checkNewer", return_value=isNewer) as checkNewer:
        function.enableGuiFunctions()

    checkNewer.assert_called_once_with("3")
    assert function.ui.trackingReplay.isEnabled() is expected
    assert function.ui.progTrajectory.isEnabled() is expected


@pytest.mark.parametrize("enabled", [True, False])
def test_enableGuiFunctions_keepsStateIfFirmwareUnknown(function, enabled):
    function.ui.useInternalSatCalc.setChecked(not enabled)
    function.ui.trackingReplay.setEnabled(enabled)
    function.ui.progTrajectory.setEnabled(enabled)
    firmware = function.app.dReg.mount.instance.firmware
    with mock.patch.object(firmware, "checkNewer", return_value=None):
        function.enableGuiFunctions()

    assert function.ui.trackingReplay.isEnabled() is enabled
    assert function.ui.progTrajectory.isEnabled() is enabled


def test_signalSatelliteData_emitsNothingWithoutSatellite(function):
    with recordSignal(function.app.signals.model.showSatellite) as received:
        function.signalSatelliteData(np.array([1]), np.array([2]))

    assert received == []


def test_signalSatelliteData_emitsSatelliteWithTrajectory(function, satellite):
    function.satellite = satellite
    function.satOrbits = [{"rise": 1}]
    with recordSignal(function.app.signals.model.showSatellite) as received:
        function.signalSatelliteData([10, 11], [20, 21])

    assert received == [(satellite, [{"rise": 1}], [10, 11], [20, 21], "NOAA 8")]


def test_clearTrackingParameters_resetsTrackingWidgets(function):
    labels = ["satTrajectoryStart", "satTrajectoryEnd", "satTrajectoryFlip"]
    for label in labels:
        getattr(function.ui, label).setText("old")
    function.ui.stopSatelliteTracking.setEnabled(True)
    function.ui.startSatelliteTracking.setEnabled(True)
    function.ui.startSatelliteTracking.setText("old")
    function.ui.startSatelliteTracking.setProperty("run", "true")

    function.clearTrackingParameters()

    assert [getattr(function.ui, label).text() for label in labels] == ["-", "-", "-"]
    assert not function.ui.stopSatelliteTracking.isEnabled()
    assert not function.ui.startSatelliteTracking.isEnabled()
    assert function.ui.startSatelliteTracking.text() == "Start satellite tracking"
    assert function.ui.startSatelliteTracking.property("run") == "false"


def test_calcTrajectoryData_returnsNoPointsWithoutDuration(function):
    alt, az = function.calcTrajectoryData(100, 100)

    assert len(alt) == 0
    assert len(az) == 0


def test_calcTrajectoryData_returnsSatellitePositions(function, satellite):
    obsSite = function.app.dReg.mount.instance.obsSite
    function.satellite = satellite
    start = 2459215.0

    alt, az = function.calcTrajectoryData(start, start + 10 / 86400)

    assert len(alt) in (10, 11)
    times = obsSite.ts.tt_jd(start + np.arange(len(alt)) / 86400)
    expectedAlt, expectedAz, _ = (satellite - obsSite.location).at(times).altaz()
    np.testing.assert_allclose(alt, expectedAlt.degrees, atol=0.05)
    np.testing.assert_allclose(az, expectedAz.degrees, atol=0.05)


def test_calcTrajectoryData_usesRefractionOfMount(function, satellite):
    mount = function.app.dReg.mount.instance
    function.satellite = satellite
    with (
        mock.patch.object(mount.setting, "refractionTemp", 15),
        mock.patch.object(mount.setting, "refractionPress", 950),
        mock.patch.object(satTrackModule, "calcTrajectoryData", return_value=([1], [2])) as calc,
    ):
        result = function.calcTrajectoryData(3, 4)

    assert result == ([1], [2])
    calc.assert_called_once()
    assert calc.call_args.args == (3, 4)
    assert calc.call_args.kwargs["satellite"] is satellite
    assert calc.call_args.kwargs["location"] is mount.obsSite.location
    assert calc.call_args.kwargs["temperature"] == 15
    assert calc.call_args.kwargs["pressure"] == 950


def test_calcTrajectoryAndShow_showsNoPointsWithoutPass(function):
    function.ui.useInternalSatCalc.setChecked(True)
    with mock.patch.object(function, "signalSatelliteData") as signalData:
        function.calcTrajectoryAndShow()

    signalData.assert_called_once()
    assert len(signalData.call_args.kwargs["alt"]) == 0
    assert len(signalData.call_args.kwargs["az"]) == 0


def test_calcTrajectoryAndShow_showsFilteredInternalTrajectory(function):
    function.ui.useInternalSatCalc.setChecked(True)
    with (
        mock.patch.object(function, "selectStartEnd", return_value=(1, 2)),
        mock.patch.object(function, "calcTrajectoryData", return_value=([5, 45], [10, 20])) as calc,
        mock.patch.object(function, "filterHorizon", return_value=(1, 2, [45], [20])) as horizon,
        mock.patch.object(function.app.dReg.mount.instance, "calcTLE") as calcTLE,
        mock.patch.object(function, "signalSatelliteData") as signalData,
    ):
        function.calcTrajectoryAndShow()

    calc.assert_called_once_with(1, 2)
    horizon.assert_called_once_with(1, 2, [5, 45], [10, 20])
    signalData.assert_called_once_with(alt=[45], az=[20])
    calcTLE.assert_not_called()


def test_calcTrajectoryAndShow_usesMountCalculation(function):
    function.ui.useInternalSatCalc.setChecked(False)
    with (
        mock.patch.object(function, "selectStartEnd", return_value=(1, 2)),
        mock.patch.object(function, "calcTrajectoryData") as calc,
        mock.patch.object(function.app.dReg.mount.instance, "calcTLE") as calcTLE,
        mock.patch.object(function, "signalSatelliteData") as signalData,
    ):
        function.calcTrajectoryAndShow()

    calcTLE.assert_called_once_with(1)
    calc.assert_not_called()
    signalData.assert_called_once()
    assert len(signalData.call_args.kwargs["alt"]) == 0
    assert len(signalData.call_args.kwargs["az"]) == 0


def test_runnerShowSatPasses_calculatesNothingWithoutSatellite(function):
    with mock.patch.object(satTrackModule, "calcSatPasses") as calcPasses:
        function.runnerShowSatPasses()

    calcPasses.assert_not_called()


def test_runnerShowSatPasses_storesCalculatedPasses(function, satellite):
    mount = function.app.dReg.mount.instance
    function.satellite = satellite
    orbits = [{"rise": 1}, {"rise": 2}]
    with (
        mock.patch.object(function, "clearTrackingParameters") as clearGui,
        mock.patch.object(satTrackModule, "calcSatPasses", return_value=orbits) as calcPasses,
    ):
        function.runnerShowSatPasses()

    calcPasses.assert_called_once_with(satellite, mount.obsSite, mount.setting)
    assert function.satOrbits == orbits
    clearGui.assert_not_called()


@pytest.mark.parametrize(
    "hours, expected",
    [
        (
            [{"rise": 10, "culminate": 11, "settle": 12, "flip": 13}],
            [["10:20:30", "11:20:30", "12:20:30", "13:20:30", "01 Jan"]],
        ),
        (
            [{"rise": 10, "culminate": 11, "settle": 12}, {"rise": 20, "settle": 22}],
            [
                ["10:20:30", "11:20:30", "12:20:30", "no flip", "01 Jan"],
                ["20:20:30", "unknown", "22:20:30", "no flip", "01 Jan"],
            ],
        ),
        (
            [{"culminate": 11, "flip": 13}],
            [["unknown", "11:20:30", "unknown", "13:20:30", "---"]],
        ),
        (
            [{"rise": None, "culminate": None, "settle": None, "flip": None}],
            [["unknown", "unknown", "unknown", "no flip", "---"]],
        ),
        ([], []),
    ],
    ids=["complete", "twoPasses", "noRiseAndSettle", "noneValues", "noPass"],
)
def test_updateSatPassesGui_showsPassesAndClearsOthers(function, hours, expected):
    ts = function.app.dReg.mount.instance.obsSite.ts
    function.satOrbits = [
        {
            key: None if hour is None else ts.utc(2021, 1, 1, hour, 20, 30)
            for key, hour in orbit.items()
        }
        for orbit in hours
    ]
    for row in function.passUI.values():
        for widget in row.values():
            widget.setText("old")

    function.updateSatPassesGui()

    texts = [[function.passUI[row][key].text() for key in PASS_KEYS] for row in range(3)]
    assert texts == expected + [["-"] * 5] * (3 - len(expected))


def test_showSatPasses_startsWorkerInThreadPool(function):
    with mock.patch.object(function.app.threadPool, "start") as start:
        function.showSatPasses()

    start.assert_called_once_with(function.workerPasses)
    assert function.workerPasses.fn == function.runnerShowSatPasses
    assert function.workerPasses.resultMethod == function.updateSatPassesGui
    assert function.workerPasses.finishedMethod == function.calcTrajectoryAndShow
    function.workerPasses.release()


@pytest.mark.parametrize(
    "unitTimeUTC, expected",
    [(True, "Satellite passes (time is UTC)"), (False, "Satellite passes (time is local)")],
)
def test_showSatPasses_showsTimebaseInTitle(function, unitTimeUTC, expected):
    function.app.timeMgr.unitTimeUTC = unitTimeUTC
    function.ui.satPassesGroup.setTitle("old")
    with mock.patch.object(satTrackModule, "startWorker", return_value=None):
        function.showSatPasses()

    assert function.ui.satPassesGroup.title() == expected


@pytest.mark.parametrize(
    "hasSatellite, workerState, clears",
    [
        (True, "none", True),
        (True, "idle", True),
        (True, "busy", False),
        (False, "none", False),
    ],
)
def test_showSatPasses_resetsGuiOnlyIfWorkerCanStart(
    function, satellite, hasSatellite, workerState, clears
):
    worker = None if workerState == "none" else Worker(lambda: None)
    if workerState == "busy":
        worker.tryAcquire()
    function.satellite = satellite if hasSatellite else None
    function.workerPasses = worker
    with (
        mock.patch.object(function, "clearTrackingParameters") as clearGui,
        mock.patch.object(satTrackModule, "startWorker", return_value=worker),
    ):
        function.showSatPasses()

    assert clearGui.call_args_list == ([mock.call()] if clears else [])
    if workerState == "busy":
        worker.release()


@pytest.mark.parametrize(
    "satName, nameText, message",
    [
        ("", "-----", (0, "Satellite", "Data", "No satellite loaded in mount")),
        (
            "Tjan",
            "Tjan...not found...",
            (2, "Satellite", "Data", "Tjan not found in database"),
        ),
    ],
    ids=["emptyName", "unknownName"],
)
def test_extractSatelliteData_clearsLabelsIfNotAvailable(function, satName, nameText, message):
    function.satellites.objects = {"NOAA 8": "sat", "Test1": "sat"}
    for label in SAT_LABELS:
        getattr(function.ui, label).setText("old")
    with recordSignal(function.msg) as received:
        function.extractSatelliteData(satName=satName)

    texts = [getattr(function.ui, label).text() for label in SAT_LABELS]
    assert texts == ["-----", "-----", "-----", nameText]
    assert function.satellite is None
    assert function.satOrbits == []
    assert received == [message]


@pytest.mark.parametrize(
    "days, ageText, color", [(1, "1.00", ""), (5, "5.00", "yellow"), (25, "25.00", "red")]
)
def test_extractSatelliteData_showsSatelliteWithAge(function, satellite, days, ageText, color):
    ts = function.app.dReg.mount.instance.obsSite.ts
    fillSatTable(function, ["Test1", "NOAA 8"])
    function.satellites.objects = {"Test1": "sat", "NOAA 8": satellite}
    function.ui.satelliteDataAge.setProperty("color", "old")
    now = ts.tt_jd(satellite.epoch.tt + days)
    with (
        mock.patch.object(ts, "now", return_value=now),
        recordSignal(function.msg) as received,
    ):
        function.extractSatelliteData(satName="NOAA 8")

    assert function.satellite is satellite
    texts = [getattr(function.ui, label).text() for label in SAT_LABELS]
    assert texts == ["13923", ageText, "2020-03-16, 21:42", "NOAA 8"]
    assert function.ui.satelliteDataAge.property("color") == color
    assert "NOAA 8" in [item.text() for item in function.ui.listSats.selectedItems()]
    assert received == [(0, "Satellite", "Data", "Actual Sat:  NOAA 8")]


@pytest.mark.parametrize("isAccepted", [True, False])
def test_programSatToMount_readsBackOnlyAfterUpload(function, satellite, isAccepted):
    mount = function.app.dReg.mount.instance
    function.satellites.objects = {"NOAA 8": satellite}
    with (
        mock.patch.object(mount.satellite, "setTLE", return_value=isAccepted) as setTLE,
        mock.patch.object(mount, "getTLE") as getTLE,
        recordSignal(function.msg) as received,
    ):
        function.programSatToMount(satName="NOAA 8")

    setTLE.assert_called_once_with(line0=TLE[0], line1=TLE[1], line2=TLE[2])
    messages = [(0, "TLE", "Program", "Upload satellite: NOAA 8")]
    if not isAccepted:
        messages.append((2, "TLE", "Program error", "Uploading error"))
    assert received == messages
    assert getTLE.call_args_list == ([mock.call()] if isAccepted else [])


@pytest.mark.parametrize(
    "row, online, programs, extracts",
    [
        (-1, True, [], []),
        (-1, False, [], []),
        (1, True, [mock.call("NOAA 8")], []),
        (1, False, [], [mock.call("NOAA 8")]),
    ],
)
def test_chooseSatellite_usesMountIfOnline(function, row, online, programs, extracts):
    fillSatTable(function, ["Test1", "NOAA 8"])
    function.ui.listSats.setCurrentCell(row, 1)
    function.app.dReg.mount.stat = online
    with (
        mock.patch.object(function, "programSatToMount") as program,
        mock.patch.object(function, "extractSatelliteData") as extract,
        mock.patch.object(function, "showSatPasses") as showPasses,
    ):
        function.chooseSatellite()

    assert program.call_args_list == programs
    assert extract.call_args_list == extracts
    assert showPasses.call_args_list == ([mock.call()] if extracts else [])


def test_getSatelliteDataFromDatabase_showsSatelliteOfMount(function):
    tleParams = TLEParams(SimpleNamespace(obsSite=None))
    tleParams.name = "NOAA 8"
    with (
        mock.patch.object(function, "extractSatelliteData") as extract,
        mock.patch.object(function, "showSatPasses") as showPasses,
    ):
        function.getSatelliteDataFromDatabase(tleParams=tleParams)

    extract.assert_called_once_with("NOAA 8")
    showPasses.assert_called_once_with()


def test_updateOrbit_disablesTrackingWithoutSatellite(function):
    function.ui.startSatelliteTracking.setEnabled(True)
    function.ui.stopSatelliteTracking.setEnabled(True)
    function.ui.startSatelliteTracking.setProperty("run", "true")
    with recordSignal(function.app.signals.model.updateSatellite) as received:
        function.updateOrbit()

    assert not function.ui.startSatelliteTracking.isEnabled()
    assert not function.ui.stopSatelliteTracking.isEnabled()
    assert function.ui.startSatelliteTracking.property("run") == "false"
    assert received == []


def test_updateOrbit_emitsTimeAndLocation(function, satellite):
    obsSite = function.app.dReg.mount.instance.obsSite
    function.satellite = satellite
    function.ui.startSatelliteTracking.setEnabled(True)
    now = obsSite.ts.tt_jd(RISE)
    with (
        mock.patch.object(obsSite.ts, "now", return_value=now),
        recordSignal(function.app.signals.model.updateSatellite) as received,
    ):
        function.updateOrbit()

    assert received == [(now, obsSite.location)]
    assert function.ui.startSatelliteTracking.isEnabled()


@pytest.mark.parametrize(
    "orbit, isBefore, isAfter, expected",
    [
        (None, True, True, (0, 0)),
        ({"culminate": FLIP}, True, True, (0, 0)),
        ({"rise": RISE, "culminate": FLIP}, True, True, (0, 0)),
        ({"rise": RISE, "flip": FLIP, "settle": SETTLE}, False, False, (0, 0)),
        ({"rise": RISE, "flip": FLIP, "settle": SETTLE}, True, True, (RISE, SETTLE)),
        ({"rise": RISE, "settle": SETTLE}, True, False, (RISE, SETTLE)),
        ({"rise": RISE, "settle": SETTLE}, False, True, (RISE, SETTLE)),
        ({"rise": RISE, "flipLate": FLIP, "settle": SETTLE}, True, False, (RISE, FLIP)),
        ({"rise": RISE, "flipEarly": FLIP, "settle": SETTLE}, False, True, (FLIP, SETTLE)),
    ],
)
def test_selectStartEnd_respectsFlipSelection(function, orbit, isBefore, isAfter, expected):
    ts = function.app.dReg.mount.instance.obsSite.ts
    if orbit is not None:
        function.satOrbits = [{key: ts.tt_jd(value) for key, value in orbit.items()}]
    function.ui.satBeforeFlip.setChecked(isBefore)
    function.ui.satAfterFlip.setChecked(isAfter)

    assert function.selectStartEnd() == expected


def test_filterHorizon_keepsTrajectoryIfNotSelected(function):
    function.ui.avoidHorizon.setChecked(False)
    alt = np.array([5, 45, 46, 5])
    az = np.array([10, 20, 30, 40])
    with mock.patch.object(function.app.buildPoint, "isAboveHorizon", return_value=False):
        result = function.filterHorizon(1, 2, alt, az)

    assert result == (1, 2, alt, az)


def test_filterHorizon_removesPointsBelowHorizon(function):
    function.ui.avoidHorizon.setChecked(True)
    alt = np.array([5, 45, 46, 5, 5])
    az = np.array([10, 20, 30, 40, 50])
    with mock.patch.object(
        function.app.buildPoint, "isAboveHorizon", side_effect=lambda p: p[0] > 40
    ):
        start, end, alt, az = function.filterHorizon(1, 2, alt, az)

    assert start == pytest.approx(1 + 1 / 86400, abs=1e-9)
    assert end == pytest.approx(2 - 2 / 86400, abs=1e-9)
    assert list(alt) == [45, 46]
    assert list(az) == [20, 30]


@pytest.mark.parametrize(
    "isReplay, text",
    [(True, "Satellite track data for simulation"), (False, "Satellite track data ")],
)
def test_startProg_programsFilteredTrajectory(function, isReplay, text):
    function.ui.trackingReplay.setChecked(isReplay)
    function.ui.progTrajectory.setEnabled(True)
    function.ui.progTrajectory.setProperty("run", "false")
    function.ui.satTrackGroup.setProperty("run", "false")
    calculated = (np.array([5, 45]), np.array([10, 20]))
    filtered = (3, 4, np.array([45]), np.array([20]))
    with (
        mock.patch.object(function, "clearTrackingParameters") as clearGui,
        mock.patch.object(function, "selectStartEnd", return_value=(1, 2)),
        mock.patch.object(function, "calcTrajectoryData", return_value=calculated) as calc,
        mock.patch.object(function, "filterHorizon", return_value=filtered) as horizon,
        mock.patch.object(function.app.dReg.mount.instance, "progTrajectory") as program,
        recordSignal(function.msg) as received,
    ):
        function.startProg()

    clearGui.assert_called_once_with()
    calc.assert_called_once_with(1, 2)
    horizon.assert_called_once_with(1, 2, *calculated)
    program.assert_called_once()
    start, alt, az = program.call_args.args
    assert (start, list(alt.degrees), list(az.degrees)) == (3, [45], [20])
    assert program.call_args.kwargs == {"replay": isReplay}
    assert function.ui.progTrajectory.property("run") == "true"
    assert function.ui.satTrackGroup.property("run") == "true"
    assert function.ui.satTrackGroup.title() == "Calculating"
    assert not function.ui.progTrajectory.isEnabled()
    assert received == [
        (1, "TLE", "Program", text),
        (1, "", "", "This takes some time, please wait..."),
    ]


@pytest.mark.parametrize(
    "startEnd, errors",
    [
        ((0, 0), []),
        (
            (1, 1),
            [(2, "TLE", "Program error", "No track data (white), please revise settings")],
        ),
    ],
    ids=["noPass", "noData"],
)
def test_startProg_programsNothingWithoutTrajectory(function, startEnd, errors):
    function.ui.progTrajectory.setEnabled(True)
    function.ui.satTrackGroup.setTitle("old")
    empty = np.array([])
    with (
        mock.patch.object(function, "clearTrackingParameters"),
        mock.patch.object(function, "selectStartEnd", return_value=startEnd),
        mock.patch.object(function, "calcTrajectoryData", return_value=(empty, empty)),
        mock.patch.object(function, "filterHorizon", return_value=(0, 0, empty, empty)),
        mock.patch.object(function.app.dReg.mount.instance, "progTrajectory") as program,
        recordSignal(function.msg) as received,
    ):
        function.startProg()

    program.assert_not_called()
    assert received[2:] == errors
    assert function.ui.progTrajectory.isEnabled()
    assert function.ui.satTrackGroup.title() == "old"


def test_changeUnitTimeUTC_updatesPassesAndTracking(function):
    with (
        mock.patch.object(function, "showSatPasses") as showPasses,
        mock.patch.object(function, "updateSatelliteTrackGui") as updateGui,
    ):
        function.changeUnitTimeUTC()

    showPasses.assert_called_once_with()
    updateGui.assert_called_once_with(function.app.dReg.mount.instance.satellite.tleParams)


@pytest.mark.parametrize(
    "hasOrbit, flip, expected",
    [
        (True, True, ["01 Jan  10:20:30", "01 Jan  10:35:40", "YES"]),
        (True, False, ["01 Jan  10:20:30", "01 Jan  10:35:40", "NO"]),
        (False, True, ["No transit", "No transit", "NO"]),
    ],
)
def test_updateSatelliteTrackGui_showsTransit(function, hasOrbit, flip, expected):
    labels = ["satTrajectoryStart", "satTrajectoryEnd", "satTrajectoryFlip"]
    for label in labels:
        getattr(function.ui, label).setText("old")
    function.satOrbits = [{"rise": 1}] if hasOrbit else []
    function.ui.satTrackGroup.setTitle("old")
    function.ui.stopSatelliteTracking.setEnabled(not hasOrbit)
    function.ui.startSatelliteTracking.setEnabled(not hasOrbit)

    function.updateSatelliteTrackGui(buildTleParams(function, flip))

    assert function.ui.satTrackGroup.title() == f"Satellite tracking {UTC_TITLE}"
    assert [getattr(function.ui, label).text() for label in labels] == expected
    assert function.ui.stopSatelliteTracking.isEnabled() is hasOrbit
    assert function.ui.startSatelliteTracking.isEnabled() is hasOrbit


def test_updateInternalTrackGui_reportsReadyTrajectory(function):
    function.ui.progTrajectory.setEnabled(False)
    function.ui.satTrackGroup.setTitle("old")
    function.ui.satTrackGroup.setProperty("run", "true")
    tleParams = buildTleParams(function, False)
    with (
        mock.patch.object(function, "updateSatelliteTrackGui") as updateGui,
        recordSignal(function.msg) as received,
    ):
        function.updateInternalTrackGui(tleParams)

    updateGui.assert_called_once_with(tleParams)
    assert function.ui.progTrajectory.isEnabled()
    assert function.ui.satTrackGroup.title() == f"Satellite tracking {UTC_TITLE}"
    assert function.ui.satTrackGroup.property("run") == "false"
    assert received == [(1, "TLE", "Program", "Satellite track data ready!")]


@pytest.mark.parametrize(
    "online, status, isSlewing, run, messages",
    [
        (False, 1, True, "false", [(2, "TLE", "Program", "Mount is not online")]),
        (True, 1, False, "false", [(2, "TLE", "Command error", "test")]),
        (True, 1, True, "true", [(0, "TLE", "Command ", "test")]),
        (
            True,
            5,
            False,
            "false",
            [(0, "TLE", "Command", "Mount unparked"), (2, "TLE", "Command error", "test")],
        ),
        (
            True,
            5,
            True,
            "true",
            [(0, "TLE", "Command", "Mount unparked"), (0, "TLE", "Command ", "test")],
        ),
    ],
    ids=["offline", "slewFails", "slews", "unparkedSlewFails", "unparkedSlews"],
)
def test_startTrack_marksRunningOnlyIfSlewing(function, online, status, isSlewing, run, messages):
    mount = function.app.dReg.mount.instance
    function.app.dReg.mount.stat = online
    mount.obsSite.status = status
    function.ui.startSatelliteTracking.setProperty("run", "false")
    with (
        mock.patch.object(mount.satellite, "slewTLE", return_value=(isSlewing, "test")),
        mock.patch.object(mount.obsSite, "unpark", return_value=True),
        recordSignal(function.msg) as received,
    ):
        function.startTrack()

    assert function.ui.startSatelliteTracking.property("run") == run
    assert received == messages


def test_startTrack_reportsFailedUnpark(function):
    mount = function.app.dReg.mount.instance
    function.app.dReg.mount.stat = True
    mount.obsSite.status = 5
    with (
        mock.patch.object(mount.satellite, "slewTLE", return_value=(True, "test")),
        mock.patch.object(mount.obsSite, "unpark", return_value=False),
        recordSignal(function.msg) as received,
    ):
        function.startTrack()

    assert (2, "TLE", "Command error", "Cannot unpark mount") in received


@pytest.mark.parametrize(
    "online, isStopped, run, text, message",
    [
        (False, True, "true", "old", (2, "TLE", "Command", "Mount is not online")),
        (True, False, "true", "old", (2, "TLE", "Command", "Cannot stop tracking")),
        (
            True,
            True,
            "false",
            "Start satellite tracking",
            (0, "TLE", "Command", "Stopped tracking"),
        ),
    ],
    ids=["offline", "stopFails", "stops"],
)
def test_stopTrack_resetsButtonOnlyIfStopped(function, online, isStopped, run, text, message):
    obsSite = function.app.dReg.mount.instance.obsSite
    function.app.dReg.mount.stat = online
    function.ui.startSatelliteTracking.setText("old")
    function.ui.startSatelliteTracking.setProperty("run", "true")
    with (
        mock.patch.object(obsSite, "startTracking", return_value=isStopped),
        recordSignal(function.msg) as received,
    ):
        function.stopTrack()

    assert function.ui.startSatelliteTracking.text() == text
    assert function.ui.startSatelliteTracking.property("run") == run
    assert received == [message]


@pytest.mark.parametrize(
    "isNewer, status, before, expected",
    [
        (True, 10, False, True),
        (True, 1, True, False),
        (False, 1, True, True),
        (False, 10, False, False),
    ],
)
def test_toggleTrackingOffset_followsStatusWithNewFirmware(
    function, isNewer, status, before, expected
):
    function.ui.satOffGroup.setEnabled(before)
    firmware = function.app.dReg.mount.instance.firmware
    with mock.patch.object(firmware, "checkNewer", return_value=isNewer) as checkNewer:
        function.toggleTrackingOffset(obs=SimpleNamespace(status=status))

    checkNewer.assert_called_once_with("3")
    assert function.ui.satOffGroup.isEnabled() is expected


@pytest.mark.parametrize(
    "status, followEnabled, domeOnline, follows",
    [
        (1, True, True, False),
        (10, False, True, False),
        (10, True, False, False),
        (10, True, True, True),
    ],
)
def test_followMount_slewsDomeOnlyWhileFollowing(
    function, status, followEnabled, domeOnline, follows
):
    function.ui.domeAutoFollowSat.setChecked(followEnabled)
    function.ui.startSatelliteTracking.setText("old")
    function.app.dReg.dome.stat = domeOnline
    obs = SimpleNamespace(
        status=status, statusSat="T", Az=Angle(degrees=120), Alt=Angle(degrees=45)
    )
    with mock.patch.object(function.app.dReg.dome.instance, "slewDome") as slewDome:
        function.followMount(obs)

    slews = [mock.call(altitude=45, azimuth=120, follow=True)] if follows else []
    assert slewDome.call_args_list == slews
    text = "is tracking satellite" if follows else "old"
    assert function.ui.startSatelliteTracking.text() == text


@pytest.mark.parametrize(
    "isAccepted, messages",
    [(True, []), (False, [(2, "TLE", "Command error", "Cannot change offset")])],
)
def test_setTrackingOffsets_sendsOffsetsAndReportsError(function, isAccepted, messages):
    function.ui.satOffTime.setValue(5)
    function.ui.satOffRa.setValue(-10)
    function.ui.satOffDec.setValue(20)
    satelliteDevice = function.app.dReg.mount.instance.satellite
    with (
        mock.patch.object(
            satelliteDevice, "setTrackingOffsets", return_value=isAccepted
        ) as setOffsets,
        recordSignal(function.msg) as received,
    ):
        function.setTrackingOffsets()

    setOffsets.assert_called_once_with(Time=5, RA=-10, DECcorr=20)
    assert received == messages
