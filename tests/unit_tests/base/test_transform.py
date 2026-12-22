# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

from mw4.base import transform
from skyfield.api import Angle, wgs84


def test_JNowToJ2000_variantC():
    class Test:
        tt = 2458687
        ut1 = 1

    ra, dec = transform.JNowToJ2000(Angle(hours=12), Angle(degrees=180), Test())
    assert ra.hours != 0
    assert dec.degrees != 0


def test_J2000T0JNow_variantC():
    class Test:
        tt = 2458687
        ut1 = 1

    ra, dec = transform.J2000ToJNow(Angle(hours=12), Angle(degrees=180), Test())
    assert ra.hours != 0
    assert dec.degrees != 0


def test_J2000T0AltAz_variantC():
    class Test:
        tt = 2458849.50000
        ut1 = 2458849.50000

    loc = wgs84.latlon(latitude_degrees=42.3583, longitude_degrees=-71.0636)
    alt, az = transform.J2000ToAltAz(Angle(hours=12), Angle(degrees=45), Test(), loc)
    assert alt.degrees != 0
    assert az.degrees != 0


def test_diffModulusAbs_variantA():
    val = transform.diffModulusAbs(1, 20, 360)
    assert val == 19


def test_diffModulusAbs_variantB():
    val = transform.diffModulusAbs(350, 10, 360)
    assert val == 20


def test_diffModulusAbs_variantC():
    val = transform.diffModulusAbs(-10, 340, 360)
    assert val == 10


def test_diffModulusSign_variantA():
    val = transform.diffModulusSign(1, 20, 360)
    assert val == 19


def test_diffModulusSign_variantB():
    val = transform.diffModulusSign(350, 10, 360)
    assert val == 20


def test_diffModulusSign_variantC():
    val = transform.diffModulusSign(-10, 340, 360)
    assert val == -10


def test_diffModulusSign_variantD():
    val = transform.diffModulusSign(330, 320, 360)
    assert val == -10


def test_diffModulusSign_variantE():
    val = transform.diffModulusSign(-10, -20, 360)
    assert val == -10
