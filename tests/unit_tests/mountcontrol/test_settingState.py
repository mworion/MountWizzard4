# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.mountcontrol.settingState import SettingState, StaticSettingState

RESPONSE = [
    "15", "1", "20", "0426", "05", "+010.0", "0950.0", "60.2", "+033.0",
    "101+85*", "-03*", "V,2018-08-11", "0",
    "2", "987.0,0100", "+20,5", "90.4", "-13,5", "60.2", "1", "00005.000",
    "1", "A,G,N,H", "1",
]  # fmt: skip


def parse(previous: SettingState | None = None, newer: bool = True, **changes: str) -> SettingState:
    response = list(RESPONSE)
    for index, value in changes.items():
        response[int(index.removeprefix("r"))] = value
    return SettingState.fromResponse(response, previous or SettingState(), newer)


def test_fromResponse_allValues():
    assert parse() == SettingState(
        changed=frozenset(SettingState.WATCHED_FIELDS),
        slewRate=15,
        slewRateMin=1,
        slewRateMax=20,
        timeToFlip=426,
        meridianLimitTrack=5,
        meridianLimitSlew=10,
        refractionTemp=950,
        refractionPress=60.2,
        telescopeTempDEC=33,
        statusRefraction=True,
        statusUnattendedFlip=False,
        statusDualAxisTracking=True,
        horizonLimitHigh=85,
        horizonLimitLow=-3,
        UTCValid=True,
        UTCExpire="2018-08-11",
        gpsSynced=1,
        weatherStatus=2,
        weatherPressure=987,
        weatherTemperature=20,
        weatherHumidity=90.4,
        weatherDewPoint=-13,
        weatherAge=100,
        trackingRate=60.2,
        webInterfaceStat=True,
        settleTime=5,
        autoPowerOn="ON",
        configEquatorial="altazimuth mount",
        configGerman="german mount",
        configHemisphere="northern hemisphere",
        configHoming="homing present",
    )


def test_fromResponse_oldFirmwareKeepsUnknownValues():
    previous = SettingState(autoPowerOn="OFF", configGerman="german mount")
    state = parse(previous, newer=False, r12="2")
    assert state.gpsSynced == 2
    assert state.autoPowerOn == "OFF"
    assert state.configGerman == "german mount"


@pytest.mark.parametrize("value, expected", [("0", "OFF"), ("1", "ON"), ("E", "None")])
def test_fromResponse_autoPowerOn(value, expected):
    assert parse(r21=value).autoPowerOn == expected


@pytest.mark.parametrize("value, expected", [("E", 0), ("1", 1), ("5", 0)])
def test_fromResponse_weatherStatus(value, expected):
    assert parse(r13=value).weatherStatus == expected


def test_fromResponse_missingWeatherAgeAndUnknownConfig():
    state = parse(r14="E", r22="x,G,N,H")
    assert state.weatherAge == 0
    assert state.weatherPressure == 0
    assert state.configEquatorial == "Unknown"


@pytest.mark.parametrize("value, expected", [("3", 3), ("5", 0), ("-6", 0), ("E", 0)])
def test_static_typeConnection(value, expected):
    assert StaticSettingState.fromResponse([value, "", "0"]).typeConnection == expected


@pytest.mark.parametrize("value, expected", [("0", "OFF"), ("1", "ON"), ("N", "None")])
def test_static_wakeOnLan(value, expected):
    state = StaticSettingState.fromResponse(["0", "aa.bb", value])
    assert state.wakeOnLan == expected
    assert state.addressLanMAC == "AA:BB"
    assert state.staticRead
