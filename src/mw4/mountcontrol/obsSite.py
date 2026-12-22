# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
from mw4.mountcontrol.angleProperty import AngleProperty
from mw4.mountcontrol.convert import (
    stringToDegree,
    validatePierside,
    valueToFloat,
)
from mw4.mountcontrol.mountContext import MountContext
from mw4.mountcontrol.mountStatus import STATUS_LABELS, MountStatus
from mw4.mountcontrol.obsSiteCommands import ObsSiteCommands
from mw4.mountcontrol.pointingState import PointingState
from mw4.mountcontrol.stateField import StateField
from skyfield.api import Angle, Loader, load, wgs84
from skyfield.timelib import Time, Timescale
from skyfield.toposlib import GeographicPosition
from typing import ClassVar


class ObsSite(ObsSiteCommands):
    """
    The class Site inherits all information and handling site data
    attributes of the connected mount and provides the abstracted interface
    to a 10-micron mount. As the mount's time base is julian date, we use this
    value as time base as well. For that reason we should remind how the mount
    calculates the julian date. It is derived from utc. To basically on the
    timeJD for skyfield we calculate julian date from ut1 based on julian date
    from mount based on utc and the value delta utc, ut1 also given from the
    mount.

    The Site class needs as a parameter a ts object from skyfield.api to
    be able to make all the necessary calculations about time from and to mount
    """

    log = logging.getLogger("MW4")

    # Derived from STATUS_LABELS - do not duplicate.
    STAT: ClassVar[dict[str, str]] = {str(int(s)): label for s, label in STATUS_LABELS.items()}

    STAT_SAT: ClassVar = {
        "V": "slewing to transit",
        "P": "stopped, waiting sat",
        "S": "slewing to catch sat",
        "T": "tracking the sat",
        "Q": "transit ended",
        "E": "no slew requested",
    }

    # values of the last pointing poll
    timeSidereal = StateField[Angle]("pointing")
    ut1_utc = StateField[float]("pointing")
    statusSat = StateField[str]("pointing")
    raJNow = StateField[Angle]("pointing")
    decJNow = StateField[Angle]("pointing")
    pierside = StateField[str]("pointing")
    Az = StateField[Angle]("pointing")
    AzDirection = StateField[int]("pointing")
    Alt = StateField[Angle]("pointing")
    status = StateField[int]("pointing")
    statusSlew = StateField[bool]("pointing")
    angularPosRA = StateField[Angle]("pointing")
    angularPosDEC = StateField[Angle]("pointing")
    errorAngularPosRA = StateField[Angle]("pointing")
    errorAngularPosDEC = StateField[Angle]("pointing")

    # values of the target
    raJNowTarget = AngleProperty("hours", parser="string")
    decJNowTarget = AngleProperty("degrees", parser="string")
    angularPosRATarget = AngleProperty("degrees")
    angularPosDECTarget = AngleProperty("degrees")
    AltTarget = AngleProperty("degrees", parser="string")
    AzTarget = AngleProperty("degrees", parser="string")

    def __init__(self, parent: MountContext, verbose: bool = False) -> None:
        self.parent = parent
        self.pathToData = parent.pathToData
        self.verbose = verbose
        self.loader: Loader | None = None
        self.flipped: bool = False
        self._location: GeographicPosition = wgs84.latlon(
            latitude_degrees=0, longitude_degrees=0, elevation_m=0
        )
        self.ts: Timescale = load.timescale(builtin=True)
        self.pointing = PointingState(timeJD=self.ts.now())
        self.timeDelta: float = 0
        self._raJNowTarget: Angle = Angle(hours=0)
        self._decJNowTarget: Angle = Angle(degrees=0)
        self._angularPosRATarget: Angle = Angle(degrees=0)
        self._angularPosDECTarget: Angle = Angle(degrees=0)
        self._piersideTarget: str = "E"
        self._AltTarget: Angle = Angle(degrees=0)
        self._AzTarget: Angle = Angle(degrees=0)
        self.UTC2TT: float = 0
        self.setLoaderAndTimescale()

    def setLoaderAndTimescale(self) -> None:
        timescaleFile = self.pathToData / "finals2000A.all"
        if timescaleFile.is_file():
            self.loader = Loader(self.pathToData, verbose=self.verbose)
            self.ts = self.loader.timescale(builtin=False)
            self.log.info("Using downloaded timescale version")
        else:
            self.loader = load
            self.ts = self.loader.timescale(builtin=True)
            self.log.info("Using built-in timescale version")

        t = self.ts.now()
        self.UTC2TT = (t.delta_t + t.dut1) / 86400

    @property
    def location(self) -> GeographicPosition:
        return self._location

    @location.setter
    def location(self, value: GeographicPosition | list | tuple) -> None:
        if isinstance(value, GeographicPosition):
            self._location = value
            return

        if not isinstance(value, list | tuple):
            self.log.info("Malformed value: %s", value)
            return

        if len(value) != 3:
            self.log.info("Malformed value: %s", value)
            return

        lat, lon, elev = value
        lat = stringToDegree(lat)
        lon = stringToDegree(lon)
        elev = valueToFloat(elev)
        self._location = wgs84.latlon(latitude_degrees=lat, longitude_degrees=lon, elevation_m=elev)

    def jdToTime(self, value: str | float | None) -> Time:
        return self.ts.tt_jd(valueToFloat(value) + self.UTC2TT)

    @property
    def timeJD(self) -> Time:
        if self.parent.mountIsUp:
            return self.pointing.timeJD
        return self.ts.now()

    @property
    def haJNow(self) -> Angle:
        # ha, is always positive between 0 and 24 hours
        ha = (self.timeSidereal.hours - self.raJNow.hours + 24) % 24
        return Angle(hours=ha)

    @property
    def haJNowTarget(self) -> Angle:
        # ha, is always positive between 0 and 24 hours
        ha = (self.timeSidereal.hours - self.raJNowTarget.hours + 24) % 24
        return Angle(hours=ha)

    @property
    def piersideTarget(self) -> str:
        return self._piersideTarget

    @piersideTarget.setter
    def piersideTarget(self, value: str) -> None:
        pierside = validatePierside(value)
        if pierside is None:
            self.log.info("Malformed value: %s", value)
        else:
            self._piersideTarget = pierside

    @property
    def isTracking(self) -> bool:
        return self.status == MountStatus.TRACKING

    @property
    def isStopped(self) -> bool:
        return self.status == MountStatus.STOPPED

    @property
    def isParked(self) -> bool:
        return self.status == MountStatus.PARKED

    @property
    def isFollowingSatellite(self) -> bool:
        return self.status == MountStatus.FOLLOWING_SATELLITE

    def statusText(self) -> str:
        reference = f"{self.status:d}"
        text = self.STAT.get(reference, "unknown Status")
        # Slewing states already convey motion; the "settle" suffix only
        # applies to other states while the mount is settling.
        if self.status in (MountStatus.SLEWING_TO_PARK, MountStatus.SLEWING):
            return text
        return text + " - settle" if self.statusSlew else text

    def statusSatText(self) -> str:
        return self.STAT_SAT.get(self.statusSat, "error")
