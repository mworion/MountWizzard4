# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
from mw4.mountcontrol.connection import Connection
from mw4.mountcontrol.mountContext import MountContext
from mw4.mountcontrol.mountLink import CYCLIC
from mw4.mountcontrol.settingState import SettingState, StaticSettingState
from mw4.mountcontrol.stateField import StateField


class Setting:
    log = logging.getLogger("MW4")

    # values of the last static setting poll
    staticRead = StateField[bool]("static")
    typeConnection = StateField[int]("static")
    addressLanMAC = StateField[str]("static")
    wakeOnLan = StateField[str]("static")

    # values of the last setting poll
    changed = StateField[frozenset[str]]("state")
    slewRate = StateField[float]("state")
    slewRateMin = StateField[float]("state")
    slewRateMax = StateField[float]("state")
    timeToFlip = StateField[float]("state")
    meridianLimitTrack = StateField[float]("state")
    meridianLimitSlew = StateField[float]("state")
    refractionTemp = StateField[float]("state")
    refractionPress = StateField[float]("state")
    telescopeTempDEC = StateField[float]("state")
    statusRefraction = StateField[bool]("state")
    statusUnattendedFlip = StateField[bool]("state")
    statusDualAxisTracking = StateField[bool]("state")
    horizonLimitHigh = StateField[float]("state")
    horizonLimitLow = StateField[float]("state")
    UTCValid = StateField[bool]("state")
    UTCExpire = StateField[str]("state")
    gpsSynced = StateField[int]("state")
    weatherStatus = StateField[int]("state")
    weatherPressure = StateField[float]("state")
    weatherTemperature = StateField[float]("state")
    weatherHumidity = StateField[float]("state")
    weatherDewPoint = StateField[float]("state")
    weatherAge = StateField[int]("state")
    trackingRate = StateField[float]("state")
    webInterfaceStat = StateField[bool]("state")
    settleTime = StateField[float]("state")
    autoPowerOn = StateField[str]("state")
    configEquatorial = StateField[str]("state")
    configGerman = StateField[str]("state")
    configHemisphere = StateField[str]("state")
    configHoming = StateField[str]("state")

    def __init__(self, parent: MountContext) -> None:
        self.parent = parent
        self.state = SettingState()
        self.static = StaticSettingState()
        self._addressWirelessMAC: str = ""

    @property
    def addressWirelessMAC(self) -> str:
        return self._addressWirelessMAC

    @addressWirelessMAC.setter
    def addressWirelessMAC(self, value: str) -> None:
        self._addressWirelessMAC = value.upper().replace(".", ":")

    def timeToMeridian(self) -> int:
        return int(self.timeToFlip - self.meridianLimitTrack * 4)

    def validateSetting(self, response: list[str]) -> bool:
        """
        The response consists of 21 chunks, with firmware 3.2.5 and newer of 24.
        Commands without a '#' terminator are merged into the next chunk, so
        some chunks carry more than one value.
        """
        newer = self.parent.firmware.checkNewer("3.2.5")
        if len(response) < (24 if newer else 21):
            return False
        if len(response[9]) < 6 or len(response[10]) < 3:
            return False
        if response[11].count(",") != 1:
            return False
        return not (newer and len(response[22].split(",")) < 4)

    def parseSetting(self, response: list, numberOfChunks: int) -> SettingState | None:
        if len(response) != numberOfChunks:
            self.log.warning("wrong number of chunks")
            return None
        if not self.validateSetting(response):
            self.log.warning("malformed setting response: [%s]", response)
            return None
        newer = self.parent.firmware.checkNewer("3.2.5")
        return SettingState.fromResponse(response, self.state, newer)

    def hasChanged(self) -> bool:
        return bool(self.changed)

    def pollSetting(self) -> SettingState | None:
        """Return the new state, which has to be assigned in the GUI thread."""
        conn = Connection(self.parent)
        cs1 = ":GMs#:GMsa#:GMsb#:Gmte#:Glmt#:Glms#:GRTMP#:GRPRS#:GTMP1#"
        cs2 = ":GREF#:Guaf#:Gdat#:Gh#:Go#:GDUTV#:gtg#"
        cs3 = ":WSG#:WSP#:WST#:WSH#:WSD#:GT#:NTGweb#:Gstm#"
        if self.parent.firmware.checkNewer("3.2.5"):
            cs3 += ":GAPO#:GCFG#:gtgpps#"
        response: list[str] = []
        for commandString in (cs1, cs2, cs3):
            suc, part, _ = conn.communicate(commandString, priority=CYCLIC)
            if not suc:
                return None
            response.extend(part)
        return self.parseSetting(response, len(response))

    def pollStaticSetting(self) -> StaticSettingState | None:
        """Return the new state, which has to be assigned in the GUI thread."""
        conn = Connection(self.parent)
        suc, response, numberOfChunks = conn.communicate(":GINQ#:GMAC#:GWOL#", priority=CYCLIC)
        if not suc:
            return None
        if len(response) != numberOfChunks or len(response) < 3:
            self.log.warning("malformed static setting response: [%s]", response)
            return None
        return StaticSettingState.fromResponse(response)

    def sendCommand(self, commandString: str, responseCheck: str = "") -> bool:
        """Send a command to the mount and return only the success flag."""
        conn = Connection(self.parent)
        suc, _, _ = conn.communicate(commandString, responseCheck=responseCheck)
        return suc

    def setSlewRate(self, value: float) -> bool:
        if value < 2 or value > 15:
            return False
        return self.sendCommand(f":Sw{value:02.0f}#:RMs{value:02.0f}#", responseCheck="10")

    def setSlewSpeedMax(self) -> bool:
        return self.sendCommand(":RC3#")

    def setSlewSpeedHigh(self) -> bool:
        return self.sendCommand(":RC2#")

    def setSlewSpeedMed(self) -> bool:
        return self.sendCommand(":Rc255#")

    def setSlewSpeedLow(self) -> bool:
        return self.sendCommand(":Rc128#")

    def setRefractionParam(self, temperature: float, pressure: float) -> bool:
        if temperature < -40 or temperature > 75:
            return False
        if pressure < 500 or pressure > 1300:
            return False
        return self.sendCommand(
            f":SRPRS{pressure:06.1f}#:SRTMP{temperature:+06.1f}#", responseCheck="11"
        )

    def setRefractionTemp(self, value: float) -> bool:
        if value < -40 or value > 75:
            return False
        return self.sendCommand(f":SRTMP{value:+06.1f}#", responseCheck="1")

    def setRefractionPress(self, value: float) -> bool:
        if value < 500 or value > 1300:
            return False
        return self.sendCommand(f":SRPRS{value:06.1f}#", responseCheck="1")

    def setRefraction(self, status: bool) -> bool:
        return self.sendCommand(f":SREF{1 if status else 0:1d}#", responseCheck="1")

    def setUnattendedFlip(self, status: bool) -> bool:
        return self.sendCommand(f":Suaf{1 if status else 0:1d}#")

    def setDualAxisTracking(self, status: bool) -> bool:
        return self.sendCommand(f":Sdat{1 if status else 0:1d}#", responseCheck="1")

    def setWOL(self, status: bool) -> bool:
        return self.sendCommand(f":SWOL{1 if status else 0:1d}#", responseCheck="1")

    def setMeridianLimitTrack(self, value: int) -> bool:
        if value < 1 or value > 30:
            return False
        return self.sendCommand(f":Slmt{value:02d}#", responseCheck="1")

    def setMeridianLimitSlew(self, value: int) -> bool:
        if value < 0 or value > 30:
            return False
        return self.sendCommand(f":Slms{value:02d}#", responseCheck="1")

    def setHorizonLimitHigh(self, value: int) -> bool:
        if value < 0 or value > 90:
            return False
        return self.sendCommand(f":Sh+{value:02d}#", responseCheck="1")

    def setHorizonLimitLow(self, value: int) -> bool:
        if value < -5 or value > 45:
            return False
        return self.sendCommand(f":So{value:+02d}#", responseCheck="1")

    def setDirectWeatherUpdateType(self, value: int) -> bool:
        if value < 0 or value > 2:
            return False

        return self.sendCommand(f":WSS{value:1d}#", responseCheck="1")

    def checkRateLunar(self) -> bool:
        return abs(self.trackingRate - 62.4) < 0.05

    def checkRateSidereal(self) -> bool:
        return abs(self.trackingRate - 60.2) < 0.05

    def checkRateSolar(self) -> bool:
        return abs(self.trackingRate - 60.3) < 0.05

    def setLunarTracking(self) -> bool:
        return self.sendCommand(":RT0#")

    def setSiderealTracking(self) -> bool:
        return self.sendCommand(":RT2#")

    def setSolarTracking(self) -> bool:
        return self.sendCommand(":RT1#")

    def setWebInterface(self, status: bool) -> bool:
        return self.sendCommand(f":NTSweb{1 if status else 0:1d}#", responseCheck="1")

    def setSettleTime(self, time: float) -> bool:
        return self.sendCommand(f":Sstm{time:08.3f}#", responseCheck="1")

    def setAutoPower(self, setOn: bool) -> bool:
        value = 1 if setOn else 0
        return self.sendCommand(f":SAPO{value:1d}#", responseCheck="1")
