# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from dataclasses import replace
from mw4.mountcontrol.mountStatus import MountStatus
from mw4.mountcontrol.pointingState import PointingState
from skyfield.api import Angle, load

TS = load.timescale(builtin=True)
PREVIOUS = PointingState(timeJD=TS.tt_jd(2458352))
INFO = ["19.5", "+88.0", "W", "010.0", "+47.5", "2458352.25", "5", "0"]


def parse(
    timeSidereal: str = "12:30:00.00",
    ut1: str = "0.12L",
    statusSat: str = "V",
    angular: str = "2458352.1,10,11,20,21",
    previous: PointingState = PREVIOUS,
    **changes: str,
) -> PointingState | None:
    info = list(INFO)
    for index, value in changes.items():
        info[int(index.removeprefix("info"))] = value
    response = [timeSidereal, ut1, statusSat, ",".join(info), angular]
    return PointingState.fromResponse(response, previous, lambda value: TS.tt_jd(float(value)))


def test_fromResponse_allValues():
    state = parse()
    assert state.timeSidereal.hours == 12.5
    assert state.ut1_utc == pytest.approx(0.12 / 86400)
    assert state.statusSat == "V"
    assert state.raJNow.hours == 19.5
    assert state.decJNow.degrees == 88
    assert state.pierside == "W"
    assert state.Az.degrees == 10
    assert state.Alt.degrees == 47.5
    assert state.timeJD.tt == 2458352.25
    assert state.status == MountStatus.PARKED
    assert not state.statusSlew
    assert state.angularPosRA.degrees == 10
    assert state.errorAngularPosRA.degrees == 11
    assert state.angularPosDEC.degrees == 20
    assert state.errorAngularPosDEC.degrees == 21


def test_fromResponse_malformedNumbersBecomeZero():
    state = parse(timeSidereal="12:aa:30.01", info0="34f", info1="E", info3="", info4="x")
    assert state.timeSidereal.hours == 0
    assert state.raJNow.hours == 0
    assert state.decJNow.degrees == 0
    assert state.Az.degrees == 0
    assert state.Alt.degrees == 0


@pytest.mark.parametrize("value, expected", [("w", "W"), ("e", "E"), ("WW", "E"), ("12", "E")])
def test_fromResponse_pierside(value, expected):
    assert parse(info2=value).pierside == expected


@pytest.mark.parametrize("value, expected", [("1", 1), ("1d", 0), ("0", 0), ("100", 99)])
def test_fromResponse_status(value, expected):
    assert parse(info6=value).status == expected


def test_fromResponse_statusSatUnknown():
    assert parse(statusSat="x").statusSat == "E"


def test_fromResponse_statusSlew():
    assert parse(info7="1").statusSlew


@pytest.mark.parametrize("azBefore, direction", [(5, 1), (15, -1), (10, 0), (355, 1)])
def test_fromResponse_azDirection(azBefore, direction):
    previous = replace(PREVIOUS, Az=Angle(degrees=azBefore))
    assert parse(previous=previous).AzDirection == direction


def test_fromResponse_shortInfo():
    response = ["12:30:00.00", "0.12L", "V", "19.5,+88.0,W", "1,2,3,4,5"]
    assert PointingState.fromResponse(response, PREVIOUS, TS.tt_jd) is None


def test_fromResponse_shortAngular():
    assert parse(angular="2458352.1,10") is None
