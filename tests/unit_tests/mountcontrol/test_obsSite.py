# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import math
import os
import pytest
from dataclasses import fields, replace
from mw4.mountcontrol.obsSite import ObsSite
from mw4.mountcontrol.pointingState import PointingState
from pathlib import Path
from skyfield.api import Angle, Loader, Timescale, wgs84
from unittest import mock


class Parent:
    loggingTrace = False
    pathToData = Path(os.getcwd() + "/data")

    class Config:
        hostAddress = None
        port = None

    config = Config()


#
#
# testing the timescale reference
#
#


def test_setLoaderAndTimescale_variantA():
    obsSite = ObsSite(parent=Parent())
    obsSite.setLoaderAndTimescale()


def test_setLoaderAndTimescale_variantB():
    obsSite = ObsSite(parent=Parent())
    obsSite.setLoaderAndTimescale()


def test_setLoaderAndTimescale_variantC():
    obsSite = ObsSite(parent=Parent())
    with (
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(Loader, "timescale"),
        mock.patch.object(Loader.timescale, "now"),
    ):
        obsSite.setLoaderAndTimescale()


def test_Data_without_ts():
    obsSite = ObsSite(parent=Parent())
    assert isinstance(obsSite.ts, Timescale)


def test_Data_with_ts():
    obsSite = ObsSite(parent=Parent())
    assert isinstance(obsSite.ts, Timescale)


def test_Site_location_variantA():
    obsSite = ObsSite(parent=Parent())

    elev = "999.9"
    lon = "+160*30:45.5"
    lat = "+45*30:45.5"
    obsSite.location = lat, lon, elev
    assert math.isclose(obsSite.location.longitude.dms()[0], 160, abs_tol=1e-6)
    assert math.isclose(obsSite.location.longitude.dms()[1], 30, abs_tol=1e-6)
    assert math.isclose(obsSite.location.longitude.dms()[2], 45.5, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[0], 45, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[1], 30, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[2], 45.5, abs_tol=1e-6)
    assert math.isclose(obsSite.location.elevation.m, 999.9, abs_tol=1e-6)


def test_Site_location_variantB():
    obsSite = ObsSite(parent=Parent())

    elev = "999.9"
    lon = "+160*30:45.5"
    lat = "+45*30:45.5"
    obsSite.location = (lat, lon, elev)
    assert math.isclose(obsSite.location.longitude.dms()[0], 160, abs_tol=1e-6)
    assert math.isclose(obsSite.location.longitude.dms()[1], 30, abs_tol=1e-6)
    assert math.isclose(obsSite.location.longitude.dms()[2], 45.5, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[0], 45, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[1], 30, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[2], 45.5, abs_tol=1e-6)
    assert math.isclose(obsSite.location.elevation.m, 999.9, abs_tol=1e-6)


def test_Site_location_variantC():
    obsSite = ObsSite(parent=Parent())

    elev = 100
    lon = 100
    lat = 45
    obsSite.location = wgs84.latlon(longitude_degrees=lon, latitude_degrees=lat, elevation_m=elev)
    assert math.isclose(obsSite.location.longitude.dms()[0], 100, abs_tol=1e-6)
    assert math.isclose(obsSite.location.longitude.dms()[1], 0, abs_tol=1e-6)
    assert math.isclose(obsSite.location.longitude.dms()[2], 0, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[0], 45, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[1], 0, abs_tol=1e-6)
    assert math.isclose(obsSite.location.latitude.dms()[2], 0, abs_tol=1e-6)
    assert math.isclose(obsSite.location.elevation.m, 100, abs_tol=1e-6)


def test_Site_location_variantD():
    obsSite = ObsSite(parent=Parent())

    lon = "+160*30:45.5"
    lat = "+45*30:45.5"
    obsSite.location = (lat, lon)
    assert obsSite.location.latitude.degrees == 0
    assert obsSite._location.longitude.degrees == 0


def test_Site_location_variantE():
    obsSite = ObsSite(parent=Parent())

    lat = "+45*30:45.5"
    obsSite.location = lat
    assert obsSite.location.latitude.degrees == 0


def test_Site_raTarget():
    obsSite = ObsSite(parent=Parent())

    obsSite.raJNowTarget = "*34:00:00.00"
    assert obsSite.raJNowTarget.hours == 34
    obsSite.raJNowTarget = 34
    assert obsSite.raJNowTarget.hours == 0
    assert obsSite._raJNowTarget.hours == 0
    obsSite.raJNowTarget = "34"
    assert obsSite.raJNowTarget.hours == 0
    obsSite.raJNowTarget = "34f"
    assert obsSite.raJNowTarget.hours == 0
    obsSite.raJNowTarget = Angle(hours=12)
    assert obsSite.raJNowTarget.hours == 12


def test_Site_haJNow_variantB():
    obsSite = ObsSite(parent=Parent())

    obsSite.timeSidereal = Angle(hours=12)
    obsSite.raJNow = Angle(hours=12)
    assert obsSite.haJNow.hours == 0


def test_Site_haJNowTarget_variantB():
    obsSite = ObsSite(parent=Parent())

    obsSite.timeSidereal = Angle(hours=12)
    obsSite.raJNowTarget = Angle(hours=12)
    assert obsSite.haJNowTarget.hours == 0


def test_Site_decTarget():
    obsSite = ObsSite(parent=Parent())

    obsSite.decJNowTarget = "*34:00:00.00"
    assert obsSite.decJNowTarget.degrees == 34
    obsSite.decJNowTarget = 34
    assert obsSite.decJNowTarget.degrees == 0
    assert obsSite._decJNowTarget.degrees == 0
    obsSite.decJNowTarget = "34"
    assert obsSite.decJNowTarget.degrees == 0
    obsSite.decJNowTarget = "34f"
    assert obsSite.decJNowTarget.degrees == 0
    obsSite.decJNowTarget = Angle(degrees=34)
    assert obsSite.decJNowTarget.degrees == 34


def test_Site_altTarget():
    obsSite = ObsSite(parent=Parent())

    obsSite.AltTarget = "*34:00:00.00"
    assert obsSite.AltTarget.degrees == 34
    obsSite.AltTarget = 34
    assert obsSite.AltTarget.degrees == 0
    obsSite.AltTarget = Angle(degrees=34)
    assert obsSite.AltTarget.degrees == 34
    assert obsSite._AltTarget.degrees == 34
    obsSite.AltTarget = "34"
    assert obsSite.AltTarget.degrees == 0
    obsSite.AltTarget = "34f"
    assert obsSite.AltTarget.degrees == 0


def test_Site_azTarget():
    obsSite = ObsSite(parent=Parent())

    obsSite.AzTarget = "*34:00:00.00"
    assert obsSite.AzTarget.degrees == 34
    obsSite.AzTarget = 34
    assert obsSite.AzTarget.degrees == 0
    obsSite.AzTarget = Angle(degrees=34)
    assert obsSite.AzTarget.degrees == 34
    assert obsSite._AzTarget.degrees == 34
    obsSite.AzTarget = "34"
    assert obsSite.AzTarget.degrees == 0
    obsSite.AzTarget = "34f"
    assert obsSite.AzTarget.degrees == 0


def test_angularPosRATarget_variantA():
    obsSite = ObsSite(parent=Parent())
    obsSite.angularPosRATarget = 12
    assert obsSite.angularPosRATarget.degrees == 12


def test_angularPosRATarget_variantB():
    obsSite = ObsSite(parent=Parent())
    obsSite.angularPosRATarget = Angle(degrees=12)
    assert obsSite.angularPosRATarget.degrees == 12


def test_angularPosDECTarget_variantA():
    obsSite = ObsSite(parent=Parent())
    obsSite.angularPosDECTarget = 12
    assert obsSite.angularPosDECTarget.degrees == 12


def test_angularPosDECTarget_variantB():
    obsSite = ObsSite(parent=Parent())
    obsSite.angularPosDECTarget = Angle(degrees=12)
    assert obsSite.angularPosDECTarget.degrees == 12


def test_Site_piersideTarget():
    obsSite = ObsSite(parent=Parent())

    obsSite.piersideTarget = "W"
    assert obsSite.piersideTarget == "W"
    obsSite.piersideTarget = "E"
    assert obsSite.piersideTarget == "E"
    obsSite.piersideTarget = "W"
    obsSite.piersideTarget = "x"
    assert obsSite.piersideTarget == "W"
    obsSite.piersideTarget = "E"
    assert obsSite.piersideTarget == "E"


def test_Site_parseSetTargetResponse_pierside():
    obsSite = ObsSite(parent=Parent())
    response = ["122+45*00:00.0", "180*00:00.0", "12:00:00.00", "+45*00:00.0"]
    assert obsSite.parseSetTargetResponse(response)
    assert obsSite.piersideTarget == "W"
    response[0] = "123+45*00:00.0"
    assert obsSite.parseSetTargetResponse(response)
    assert obsSite.piersideTarget == "E"
    obsSite.piersideTarget = "W"
    response[0] = "121+45*00:00.0"
    assert obsSite.parseSetTargetResponse(response)
    assert obsSite.piersideTarget == "W"


def test_status_isTracking():
    obsSite = ObsSite(parent=Parent())
    obsSite.status = 0
    assert obsSite.isTracking is True
    obsSite.status = 5
    assert obsSite.isTracking is False


def test_status_isStopped():
    obsSite = ObsSite(parent=Parent())
    obsSite.status = 1
    assert obsSite.isStopped is True
    obsSite.status = 0
    assert obsSite.isStopped is False


def test_status_isParked():
    obsSite = ObsSite(parent=Parent())
    obsSite.status = 5
    assert obsSite.isParked is True
    obsSite.status = 0
    assert obsSite.isParked is False


def test_status_isFollowingSatellite():
    obsSite = ObsSite(parent=Parent())
    obsSite.status = 10
    assert obsSite.isFollowingSatellite is True
    obsSite.status = 0
    assert obsSite.isFollowingSatellite is False


def test_Site_statusText_variantB():
    obsSite = ObsSite(parent=Parent())

    obsSite.status = 1
    assert obsSite.statusText() == "stopped after STOP"


def test_Site_statusText_variantC():
    obsSite = ObsSite(parent=Parent())

    obsSite.status = 2
    assert obsSite.statusText() == "slewing park position"


def test_statusSatText_variantA():
    obsSite = ObsSite(parent=Parent())
    obsSite.statusSat = "V"
    assert obsSite.statusSatText() == "slewing to transit"


def test_pointingFields_areForwarded():
    names = {field.name for field in fields(PointingState)}
    assert all(hasattr(ObsSite, name) for name in names)


def test_timeJD_mountUp():
    parent = Parent()
    parent.mountIsUp = True
    obsSite = ObsSite(parent)
    obsSite.pointing = replace(obsSite.pointing, timeJD=obsSite.jdToTime("2458240.12345678"))
    assert obsSite.timeJD.tt == pytest.approx(2458240.12345678 + obsSite.UTC2TT, abs=1e-9)


def test_timeJD_mountDown():
    parent = Parent()
    parent.mountIsUp = False
    obsSite = ObsSite(parent)
    obsSite.pointing = replace(obsSite.pointing, timeJD=obsSite.jdToTime(2458240))
    assert math.isclose(obsSite.ts.now().tt, obsSite.timeJD.tt, abs_tol=1e-4)
