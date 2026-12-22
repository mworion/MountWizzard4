# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from dataclasses import MISSING, dataclass, field, fields
from enum import Enum, IntEnum, auto
from pathlib import Path
from skyfield.api import Angle
from skyfield.timelib import Time
from typing import Any, ClassVar


class ModelTiming(IntEnum):
    CONSERVATIVE = 0
    NORMAL = 1
    PROGRESSIVE = 2


@dataclass(frozen=True)
class ModelRunConfig:
    imageDir: Path = field(default_factory=Path)
    numberRetries: int = 0
    retriesReverse: bool = False
    waitTimeExposure: float = 0
    modelTiming: ModelTiming = ModelTiming.CONSERVATIVE
    plateSolveApp: str = ""


@dataclass(frozen=True)
class MountValues:
    """Values of the mount at the time of the exposure."""

    raJNowM: Angle
    decJNowM: Angle
    angularPosRA: Angle
    angularPosDEC: Angle
    siderealTime: Angle
    julianDate: Time
    pierside: str
    # not part of older model files
    raJ2000M: Angle | None = None
    decJ2000M: Angle | None = None


@dataclass(frozen=True)
class SolveValues:
    """Values of a successful plate solve."""

    raJ2000S: Angle
    decJ2000S: Angle
    raJNowS: Angle
    decJNowS: Angle
    errorRA_S: Angle
    errorDEC_S: Angle
    errorRMS_S: float
    angleS: Angle
    scaleS: float
    mirroredS: bool


def createFrom[T](valueType: type[T], values: dict[str, Any]) -> T | None:
    """Return None, if a mandatory value is missing."""
    known = fields(valueType)
    if any(f.default is MISSING and f.name not in values for f in known):
        return None
    return valueType(**{f.name: values[f.name] for f in known if f.name in values})


class PointStatus(Enum):
    OPEN = auto()  # not processed in the actual pass
    SOLVED = auto()
    FAILED = auto()  # can be retried
    UNREACHABLE = auto()  # the mount rejected the target, a retry is useless


@dataclass
class ModelPoint:
    imagePath: Path = field(default_factory=Path)
    altitude: Angle = field(default_factory=lambda: Angle(degrees=0))
    azimuth: Angle = field(default_factory=lambda: Angle(degrees=0))
    countSequence: int = 0
    message: str = ""
    name: str | None = None
    plateSolveApp: str | None = None
    exposureTime: float | None = None
    binning: float | None = None
    subFrame: float | None = None
    fastReadout: bool | None = None
    focalLength: float | None = None
    status: PointStatus = PointStatus.OPEN
    mount: MountValues | None = None
    solution: SolveValues | None = None
    # unknown keys of a loaded model file, they are saved again
    extra: dict[str, Any] = field(default_factory=dict)

    NOT_IN_FILE: ClassVar[frozenset[str]] = frozenset({"status", "mount", "solution", "extra"})

    @classmethod
    def fromDict(cls, values: dict[str, Any]) -> "ModelPoint":
        names = {f.name for f in fields(cls)} - cls.NOT_IN_FILE
        point = cls(**{name: values[name] for name in names if name in values})
        point.status = PointStatus.SOLVED if values.get("success") else PointStatus.FAILED
        point.mount = createFrom(MountValues, values)
        point.solution = createFrom(SolveValues, values)
        known = point.toDict().keys()
        point.extra = {name: value for name, value in values.items() if name not in known}
        return point

    def toDict(self) -> dict[str, Any]:
        values = dict(self.extra)
        for part in (self, self.mount, self.solution):
            if part is None:
                continue
            for f in fields(part):
                value = getattr(part, f.name)
                if f.name not in self.NOT_IN_FILE and value is not None:
                    values[f.name] = value
        values["success"] = self.status is PointStatus.SOLVED
        values["processed"] = self.status is not PointStatus.OPEN
        return values

    def applySolveResult(self, result: dict[str, Any]) -> None:
        self.imagePath = result["imagePath"]
        self.message = result["message"]
        if result["success"]:
            self.status = PointStatus.SOLVED
            self.solution = createFrom(SolveValues, result)
        elif self.status is not PointStatus.UNREACHABLE:
            self.status = PointStatus.FAILED
