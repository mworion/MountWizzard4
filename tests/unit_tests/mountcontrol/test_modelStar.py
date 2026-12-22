# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from mw4.mountcontrol.model import ModelStar
from skyfield.api import Angle, Star


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    makeApp()
    modelStar = ModelStar()
    yield modelStar


def test_properties_variantD(function):
    function.coord = Star(ra_hours=12.5, dec_degrees=30.5)
    assert function.coord.dec.degrees == 30.5
    assert function.coord.ra.hours == 12.5


def test_properties_variantE(function):
    function.number = 12.0
    assert function.number == 12
    function.errorRMS = 12.0
    assert function.errorRMS == 12


def test_properties_variantF(function):
    function.alt = Angle(degrees=12.0)
    assert function.alt.degrees == 12
    function.az = Angle(degrees=12.0)
    assert function.az.degrees == 12


def test_properties_variantG(function):
    function.errorAngle = Angle(degrees=12.0)
    assert function.errorAngle.degrees == 12
    function.errorAngle = Angle(degrees=12)
    assert function.errorAngle.degrees == 12


def test_properties_variantH(function):
    function.errorAngle = Angle(degrees=90)
    function.errorRMS = 1
    assert round(function.errorRA().degrees, 2) == 1
    assert round(function.errorDEC().degrees, 2) == 0
    function.errorAngle = Angle(degrees=180)
    function.errorRMS = 1
    assert round(function.errorRA().degrees, 2) == 0
    assert round(function.errorDEC().degrees, 2) == -1
