# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import mw4.logic
import numpy as np
import pytest
from mw4.logic.controllers.satellites.satellite_calculations import (
    addMeridianTransit,
    calcAppMag,
    calcPassEvents,
    calcSatelliteMeridianTransit,
    calcSatPasses,
    calcSatSunPhase,
    checkTwilight,
    collectAllOrbits,
    extractCorrectOrbits,
    findRangeRate,
    findSatUp,
    findSunlit,
    sortFlipEvents,
)
from skyfield.api import Angle, EarthSatellite, wgs84
from skyfield.timelib import Time
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    yield makeApp()


def test_findSunlit(function):
    class SAT:
        class FRAME:
            def __init__(self, x):
                pass

            @staticmethod
            def is_sunlit(x):
                return True

        at = FRAME

    sat = SAT()
    eph = None
    tEv = None
    val = findSunlit(sat, eph, tEv)
    assert val


def test_findSatUp_variantA(function):
    class SAT:
        @staticmethod
        def find_events(x, y, z, altitude_degrees):
            return np.array([]), np.array([])

    sat = SAT()
    val = findSatUp(sat, 0, 0, 0, alt=0)
    assert len(val) == 0


def test_findSatUp_variantB(function):
    class SAT:
        @staticmethod
        def find_events(x, y, z, altitude_degrees):
            return np.array([5, 7, 7]), np.array([1, 0, 0])

    sat = SAT()
    val = findSatUp(sat, 0, 0, 0, alt=0)
    assert len(val) == 1
    assert val[0] == 7


def test_checkTwilight_variantA(function):
    ephemeris = function.ephemeris
    loc = wgs84.latlon(latitude_degrees=49, longitude_degrees=-11)
    function.mount.obsSite.ts.tt_jd(2459215.5)
    val = checkTwilight(ephemeris, loc, [])
    assert val == 4


def test_checkTwilight_variantB(function):
    ephemeris = function.ephemeris
    loc = wgs84.latlon(latitude_degrees=49, longitude_degrees=-11)
    tEv = function.mount.obsSite.ts.tt_jd(2459215.5)
    val = checkTwilight(ephemeris, loc, [tEv])
    assert val == 0


def test_findRangeRate(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]
    sat = EarthSatellite(tle[1], tle[2], name=tle[0])
    loc = wgs84.latlon(latitude_degrees=49, longitude_degrees=-11)
    tEv = function.mount.obsSite.ts.tt_jd(2459215.5)
    val = findRangeRate(sat, loc, tEv)
    assert round(val[0], 3) == 5694.271
    assert round(val[1], 3) == -0.678
    assert round(val[2], 3) == 0.004
    assert round(val[3], 3) == 0.079


def test_calcSatSunPhase_variantA(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]
    sat = EarthSatellite(tle[1], tle[2], name=tle[0])
    loc = wgs84.latlon(latitude_degrees=49, longitude_degrees=-11)
    ephemeris = function.ephemeris
    tEv = function.mount.obsSite.ts.tt_jd(2459215.5)
    val = calcSatSunPhase(sat, loc, ephemeris, tEv)
    assert round(val.degrees, 3) == 129.843


def test_calcAppMag_variantA(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]
    sat = EarthSatellite(tle[1], tle[2], name=tle[0])
    loc = wgs84.latlon(latitude_degrees=49, longitude_degrees=-11)
    ephemeris = function.ephemeris
    satRange = 483
    phase = Angle(degrees=113)
    tEv = function.mount.obsSite.ts.now()
    with mock.patch.object(
        mw4.logic.controllers.satellites.satellite_calculations,
        "calcSatSunPhase",
        return_value=phase,
    ):
        val = calcAppMag(sat, loc, ephemeris, satRange, tEv)
        assert round(val, 4) == -2.0456


def test_calcSatelliteMeridianTransit(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]

    satellite = EarthSatellite(tle[1], tle[2], name=tle[0])
    loc = wgs84.latlon(latitude_degrees=48, longitude_degrees=11, elevation_m=500)
    calcSatelliteMeridianTransit(satellite, loc, 0)


def test_calcPassEvents_variantA(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]

    satellite = EarthSatellite(tle[1], tle[2], name=tle[0])
    obsSite = function.mount.obsSite
    t, e = calcPassEvents(satellite, obsSite, None)
    assert isinstance(t, Time)
    assert isinstance(e, np.ndarray)


def test_calcPassEvents_variantB(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]

    satellite = EarthSatellite(tle[1], tle[2], name=tle[0])
    obsSite = function.mount.obsSite
    t, e = calcPassEvents(satellite, obsSite, 1)
    assert isinstance(t, Time)
    assert isinstance(e, np.ndarray)


def test_collectAllOrbits_variantA(function):
    ts = function.mount.obsSite.ts

    now = ts.tt_jd(2459215.4)
    t0 = ts.tt_jd(2459215.5)
    t1 = ts.tt_jd(2459215.6)
    t2 = ts.tt_jd(2459215.7)
    t3 = ts.tt_jd(2459215.8)
    t4 = ts.tt_jd(2459215.9)
    t5 = ts.tt_jd(2459216.0)
    t6 = ts.tt_jd(2459216.1)
    t7 = ts.tt_jd(2459216.2)
    t8 = ts.tt_jd(2459216.3)

    times = [t0, t1, t2, t3, t4, t5, t6, t7, t8]
    events = [0, 1, 2, 0, 1, 2, 0, 1, 2]
    with mock.patch.object(function.mount.obsSite.ts, "now", return_value=now):
        satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
        assert len(satOrbits) == 3


def test_collectAllOrbits_variantB(function):
    ts = function.mount.obsSite.ts

    now = ts.tt_jd(2459215.4)
    t0 = ts.tt_jd(2459215.5)
    t1 = ts.tt_jd(2459215.6)
    t2 = ts.tt_jd(2459215.7)
    t3 = ts.tt_jd(2459215.8)
    t4 = ts.tt_jd(2459215.9)
    t5 = ts.tt_jd(2459216.0)
    t6 = ts.tt_jd(2459216.1)
    t7 = ts.tt_jd(2459216.2)
    t8 = ts.tt_jd(2459216.3)

    times = [t0, t1, t2, t3, t4, t5, t6, t7, t8]
    events = [0, 1, 2, 2, 1, 1, 0, 1, 1]
    with mock.patch.object(function.mount.obsSite.ts, "now", return_value=now):
        satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
        assert len(satOrbits) == 2


def test_collectAllOrbits_variantC(function):
    ts = function.mount.obsSite.ts

    now = ts.tt_jd(2459216.1)
    t0 = ts.tt_jd(2459215.5)
    t1 = ts.tt_jd(2459215.6)
    t2 = ts.tt_jd(2459215.7)
    t3 = ts.tt_jd(2459215.8)
    t4 = ts.tt_jd(2459215.9)
    t5 = ts.tt_jd(2459216.0)
    t6 = ts.tt_jd(2459216.1)
    t7 = ts.tt_jd(2459216.2)
    t8 = ts.tt_jd(2459216.3)

    times = [t0, t1, t2, t3, t4, t5, t6, t7, t8]
    events = [0, 1, 2, 0, 1, 2, 0, 1, 2]

    with mock.patch.object(function.mount.obsSite.ts, "now", return_value=now):
        satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
        assert len(satOrbits) == 1


def test_collectAllOrbits_variantD(function):
    ts = function.mount.obsSite.ts

    now = ts.tt_jd(2459217.1)
    t0 = ts.tt_jd(2459215.5)
    t1 = ts.tt_jd(2459215.6)
    t2 = ts.tt_jd(2459215.7)
    t3 = ts.tt_jd(2459215.8)
    t4 = ts.tt_jd(2459215.9)
    t5 = ts.tt_jd(2459216.0)
    t6 = ts.tt_jd(2459216.1)
    t7 = ts.tt_jd(2459216.2)
    t8 = ts.tt_jd(2459216.3)

    times = [t0, t1, t2, t3, t4, t5, t6, t7, t8]
    events = [0, 1, 2, 0, 1, 2, 0, 1, 2]

    satOrbits = collectAllOrbits(times, events, now)
    assert len(satOrbits) == 0


def test_extractCorrectOrbits_variantA(function):
    ts = function.mount.obsSite.ts
    t0 = ts.tt_jd(2459215.5)

    times = np.array([t0])
    events = np.array([1])

    satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
    satOrbits = extractCorrectOrbits(times, events, satOrbits)
    assert len(satOrbits) == 1


def test_extractCorrectOrbits_variantB(function):
    ts = function.mount.obsSite.ts

    t0 = ts.tt_jd(2459215.5)
    t1 = ts.tt_jd(2459215.6)

    times = [t0, t1]
    events = [0, 1]
    satOrbits = collectAllOrbits(times, events, function.mount.obsSite)

    satOrbits = extractCorrectOrbits(times, events, satOrbits)
    assert len(satOrbits) == 0


def test_extractCorrectOrbits_variantC(function):
    """Test synthetic orbit creation with correct keys and values."""
    ts = function.mount.obsSite.ts
    t0 = ts.tt_jd(2459215.5)

    times = np.array([t0])
    events = np.array([1])

    satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
    satOrbits = extractCorrectOrbits(times, events, satOrbits)
    assert len(satOrbits) == 1
    assert "rise" in satOrbits[0]
    assert "culminate" in satOrbits[0]
    assert "settle" in satOrbits[0]
    assert satOrbits[0]["rise"] == t0
    assert satOrbits[0]["culminate"] == t0 + 0.5
    assert satOrbits[0]["settle"] == t0 + 1.0


def test_extractCorrectOrbits_variantD(function):
    """Test removal of incomplete orbit at end of list."""
    ts = function.mount.obsSite.ts

    now = ts.tt_jd(2459215.4)
    t0 = ts.tt_jd(2459215.5)
    t1 = ts.tt_jd(2459215.6)
    t2 = ts.tt_jd(2459215.7)
    t3 = ts.tt_jd(2459215.8)
    t4 = ts.tt_jd(2459215.9)

    times = [t0, t1, t2, t3, t4]
    events = [0, 1, 2, 0, 1]

    with mock.patch.object(function.mount.obsSite.ts, "now", return_value=now):
        satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
        satOrbits = extractCorrectOrbits(times, events, satOrbits)
        assert len(satOrbits) == 1
        assert "settle" in satOrbits[0]


def test_sortFlipEvents_variantZ(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = []
    t1 = [ts.tt_jd(2459215.5)]
    t2 = [ts.tt_jd(2459215.6)]
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)
    assert "flip" not in satOrbit


def test_sortFlipEvents_variantA(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = [ts.tt_jd(2459215.5)]
    t1 = [ts.tt_jd(2459215.5)]
    t2 = [ts.tt_jd(2459215.6)]
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)
    assert "flip" in satOrbit


def test_sortFlipEvents_variantB(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = [ts.tt_jd(2459215.5)]
    t1 = [ts.tt_jd(2459215.6)]
    t2 = [ts.tt_jd(2459215.5)]
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)


def test_sortFlipEvents_variantC(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = [ts.tt_jd(2459215.5)]
    t1 = [ts.tt_jd(2459215.65)]
    t2 = []
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)
    assert "flipLate" in satOrbit


def test_sortFlipEvents_variantD(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = [ts.tt_jd(2459215.5)]
    t1 = [ts.tt_jd(2459215.55)]
    t2 = []
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)
    assert "flipEarly" in satOrbit


def test_sortFlipEvents_variantE(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = [ts.tt_jd(2459215.5)]
    t1 = []
    t2 = [ts.tt_jd(2459215.55)]
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)
    assert "flipEarly" in satOrbit


def test_sortFlipEvents_variantF(function):
    ts = function.mount.obsSite.ts
    satOrbit = {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)}
    t0 = [ts.tt_jd(2459215.5)]
    t1 = []
    t2 = [ts.tt_jd(2459215.65)]
    satOrbit = sortFlipEvents(satOrbit, t0, t1, t2)
    assert "flipLate" in satOrbit


def test_addMeridianTransit_variantA(function):
    location = wgs84.latlon(latitude_degrees=48, longitude_degrees=11, elevation_m=500)
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]
    ts = function.mount.obsSite.ts
    setting = function.mount.setting
    satellite = EarthSatellite(tle[1], tle[2], name=tle[0])

    satOrbits = [
        {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)},
        {"rise": ts.tt_jd(2459216.5), "settle": ts.tt_jd(2459216.7)},
    ]
    addMeridianTransit(satellite, satOrbits, location, setting)


def test_addMeridianTransit_variantB(function):
    location = wgs84.latlon(latitude_degrees=48, longitude_degrees=11, elevation_m=500)
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]
    ts = function.mount.obsSite.ts
    setting = function.mount.setting
    function.mount.setting.meridianLimitTrack = None
    satellite = EarthSatellite(tle[1], tle[2], name=tle[0])

    satOrbits = [
        {"rise": ts.tt_jd(2459215.5), "settle": ts.tt_jd(2459215.7)},
        {"rise": ts.tt_jd(2459216.5), "settle": ts.tt_jd(2459216.7)},
    ]
    addMeridianTransit(satellite, satOrbits, location, setting)


def test_calcSatPasses_variantA(function):
    tle = [
        "NOAA 8",
        "1 13923U 83022A   20076.90417581  .00000005  00000-0  19448-4 0  9998",
        "2 13923  98.6122  63.2579 0016304  96.9736 263.3301 14.28696485924954",
    ]

    satellite = EarthSatellite(tle[1], tle[2], name=tle[0])
    obsSite = function.mount.obsSite
    setting = function.mount.setting
    with (
        mock.patch.object(
            mw4.logic.controllers.satellites.satellite_calculations,
            "calcPassEvents",
            return_value=(1, 1),
        ),
        mock.patch.object(
            mw4.logic.controllers.satellites.satellite_calculations,
            "collectAllOrbits",
            return_value=[],
        ),
        mock.patch.object(
            mw4.logic.controllers.satellites.satellite_calculations,
            "extractCorrectOrbits",
            return_value=[],
        ),
        mock.patch.object(
            mw4.logic.controllers.satellites.satellite_calculations,
            "addMeridianTransit",
            return_value=[],
        ),
    ):
        calcSatPasses(satellite, obsSite, setting)


def test_collectAllOrbits_variantE(function):
    ts = function.mount.obsSite.ts
    now = ts.tt_jd(2459215.4)
    times = [ts.tt_jd(2459215.5), ts.tt_jd(2459215.6)]
    events = [0, 3]
    with mock.patch.object(function.mount.obsSite.ts, "now", return_value=now):
        satOrbits = collectAllOrbits(times, events, function.mount.obsSite)
        assert satOrbits == [{"rise": times[0]}]
