# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from __future__ import annotations

from dataclasses import dataclass, replace
from mw4.mountcontrol.convert import valueToFloat, valueToInt
from typing import ClassVar

ON_OFF: dict[str, str] = {"0": "OFF", "1": "ON"}


@dataclass(frozen=True, slots=True)
class StaticSettingState:
    """All values of Setting which do not change while the mount is running."""

    staticRead: bool = False
    typeConnection: int = 0
    addressLanMAC: str = ""
    wakeOnLan: str = "None"

    @classmethod
    def fromResponse(cls, response: list[str]) -> StaticSettingState:
        typeConnection = valueToInt(response[0])
        return cls(
            staticRead=True,
            typeConnection=typeConnection if typeConnection in range(4) else 0,
            addressLanMAC=response[1].upper().replace(".", ":"),
            wakeOnLan=ON_OFF.get(response[2], "None"),
        )


@dataclass(frozen=True, slots=True)
class SettingState:
    """All values of Setting which are read with each setting poll."""

    CONFIG: ClassVar[dict[str, str]] = {
        "A": "altazimuth mount",
        "E": "equatorial mount",
        "G": "german mount",
        "F": "fork mount",
        "N": "northern hemisphere",
        "S": "southern hemisphere",
        "H": "homing present",
        "h": "no homing",
    }
    WATCHED_FIELDS: ClassVar[tuple[str, ...]] = (
        "meridianLimitTrack",
        "meridianLimitSlew",
        "horizonLimitHigh",
        "horizonLimitLow",
    )

    changed: frozenset[str] = frozenset()
    slewRate: float = 0
    slewRateMin: float = 0
    slewRateMax: float = 99
    timeToFlip: float = 0
    meridianLimitTrack: float = 0
    meridianLimitSlew: float = 0
    refractionTemp: float = 0
    refractionPress: float = 0
    telescopeTempDEC: float = 0
    statusRefraction: bool = False
    statusUnattendedFlip: bool = False
    statusDualAxisTracking: bool = False
    horizonLimitHigh: float = 90
    horizonLimitLow: float = 0
    UTCValid: bool = False
    UTCExpire: str = "2000-01-01"
    gpsSynced: int = 0
    weatherStatus: int = 0
    weatherPressure: float = 950
    weatherTemperature: float = 0
    weatherHumidity: float = 0
    weatherDewPoint: float = 0
    weatherAge: int = 0
    trackingRate: float = 0
    webInterfaceStat: bool = False
    settleTime: float = 0
    autoPowerOn: str = "None"
    configEquatorial: str = ""
    configGerman: str = ""
    configHemisphere: str = ""
    configHoming: str = ""

    @classmethod
    def fromResponse(cls, response: list[str], previous: SettingState, newer: bool) -> SettingState:
        """newer selects the response format of firmware 3.2.5 and later. Values which
        are not part of the response are taken from the previous state.
        """
        valid, expirationDate = response[11].split(",")
        weatherStatus = valueToInt(response[13])
        pressure = response[14].split(",")
        state = replace(
            previous,
            slewRate=valueToFloat(response[0]),
            slewRateMin=valueToFloat(response[1]),
            slewRateMax=valueToFloat(response[2]),
            timeToFlip=valueToFloat(response[3]),
            meridianLimitTrack=valueToFloat(response[4]),
            meridianLimitSlew=valueToFloat(response[5]),
            refractionTemp=valueToFloat(response[6]),
            refractionPress=valueToFloat(response[7]),
            telescopeTempDEC=valueToFloat(response[8]),
            statusRefraction=response[9][0] == "1",
            statusUnattendedFlip=response[9][1] == "1",
            statusDualAxisTracking=response[9][2] == "1",
            horizonLimitHigh=valueToFloat(response[9][3:6]),
            horizonLimitLow=valueToFloat(response[10][0:3]),
            UTCValid=valid == "V",
            UTCExpire=expirationDate,
            gpsSynced=valueToInt(response[23 if newer else 12]),
            weatherStatus=weatherStatus if weatherStatus in range(3) else 0,
            weatherPressure=valueToFloat(pressure[0]),
            weatherTemperature=valueToFloat(response[15].split(",")[0]),
            weatherHumidity=valueToFloat(response[16].split(",")[0]),
            weatherDewPoint=valueToFloat(response[17].split(",")[0]),
            weatherAge=valueToInt(pressure[1]) if len(pressure) > 1 else 0,
            trackingRate=valueToFloat(response[18]),
            webInterfaceStat=bool(valueToInt(response[19])),
            settleTime=valueToFloat(response[20]),
        )
        if newer:
            equatorial, german, hemisphere, homing, *_ = response[22].split(",")
            state = replace(
                state,
                autoPowerOn=ON_OFF.get(response[21], "None"),
                configEquatorial=cls.CONFIG.get(equatorial, "Unknown"),
                configGerman=cls.CONFIG.get(german, "Unknown"),
                configHemisphere=cls.CONFIG.get(hemisphere, "Unknown"),
                configHoming=cls.CONFIG.get(homing, "Unknown"),
            )
        return replace(state, changed=state.differencesTo(previous))

    def differencesTo(self, previous: SettingState) -> frozenset[str]:
        return frozenset(
            name for name in self.WATCHED_FIELDS if getattr(self, name) != getattr(previous, name)
        )
