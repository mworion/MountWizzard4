# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from __future__ import annotations

import logging
import numpy as np
from collections.abc import Callable
from dataclasses import dataclass, field
from mw4.base.transform import diffModulusSign
from mw4.mountcontrol.convert import (
    stringToAngle,
    validatePierside,
    valueToAngle,
    valueToFloat,
    valueToInt,
)
from mw4.mountcontrol.mountStatus import MountStatus
from skyfield.api import Angle
from skyfield.timelib import Time

log = logging.getLogger("MW4")

STATUS_VALID: frozenset[int] = frozenset(int(s) for s in MountStatus)
STATUS_SAT_VALID: frozenset[str] = frozenset({"V", "P", "S", "T", "Q", "E"})


def zeroHours() -> Angle:
    return Angle(hours=0)


def zeroDegrees() -> Angle:
    return Angle(degrees=0)


@dataclass(frozen=True, slots=True)
class PointingState:
    """All values of ObsSite which are read with each pointing poll."""

    timeJD: Time
    timeSidereal: Angle = field(default_factory=zeroHours)
    ut1_utc: float = 0
    statusSat: str = "E"
    raJNow: Angle = field(default_factory=zeroHours)
    decJNow: Angle = field(default_factory=zeroDegrees)
    pierside: str = "E"
    Az: Angle = field(default_factory=zeroDegrees)
    AzDirection: int = 1
    Alt: Angle = field(default_factory=zeroDegrees)
    status: int = MountStatus.ERROR
    statusSlew: bool = False
    angularPosRA: Angle = field(default_factory=zeroDegrees)
    angularPosDEC: Angle = field(default_factory=zeroDegrees)
    errorAngularPosRA: Angle = field(default_factory=zeroDegrees)
    errorAngularPosDEC: Angle = field(default_factory=zeroDegrees)

    @classmethod
    def fromResponse(
        cls, response: list[str], previous: PointingState, jdToTime: Callable[[str], Time]
    ) -> PointingState | None:
        info = response[3].split(",")
        angular = response[4].split(",")
        if len(info) < 8 or len(angular) < 5:
            log.warning("Wrong number of fields: [%s]", response)
            return None

        pierside = validatePierside(info[2])
        if pierside is None:
            log.info("Malformed value: %s", info[2])
            pierside = previous.pierside
        az = valueToAngle(info[3], preference="degrees")
        status = valueToInt(info[6])
        return cls(
            timeJD=jdToTime(info[5]),
            timeSidereal=stringToAngle(response[0], preference="hours"),
            ut1_utc=valueToFloat(response[1].replace("L", "")) / 86400,
            statusSat=response[2] if response[2] in STATUS_SAT_VALID else "E",
            raJNow=valueToAngle(info[0], preference="hours"),
            decJNow=valueToAngle(info[1], preference="degrees"),
            pierside=pierside,
            Az=az,
            AzDirection=int(np.sign(diffModulusSign(previous.Az.degrees, az.degrees, 360))),
            Alt=valueToAngle(info[4], preference="degrees"),
            status=status if status in STATUS_VALID else MountStatus.ERROR,
            statusSlew=info[7] == "1",
            angularPosRA=valueToAngle(angular[1], preference="degrees"),
            angularPosDEC=valueToAngle(angular[3], preference="degrees"),
            errorAngularPosRA=valueToAngle(angular[2], preference="degrees"),
            errorAngularPosDEC=valueToAngle(angular[4], preference="degrees"),
        )
