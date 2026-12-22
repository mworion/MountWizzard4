# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.logic.controllers.model.modelTypes import ModelPoint, PointStatus
from pathlib import Path
from skyfield.api import Angle

RESULT = {
    "success": True,
    "message": "Solved",
    "imagePath": Path("new.fits"),
    "raJ2000S": Angle(hours=1),
    "decJ2000S": Angle(degrees=2),
    "raJNowS": Angle(hours=3),
    "decJNowS": Angle(degrees=4),
    "errorRA_S": Angle(degrees=0),
    "errorDEC_S": Angle(degrees=0),
    "errorRMS_S": 1,
    "angleS": Angle(degrees=0),
    "scaleS": 1.5,
    "mirroredS": False,
}


def test_toDict_withoutUnknownValues():
    values = ModelPoint(imagePath=Path("a.fits"), fastReadout=False).toDict()
    assert values.keys() == {
        "imagePath",
        "altitude",
        "azimuth",
        "countSequence",
        "message",
        "fastReadout",
        "success",
        "processed",
    }
    assert not values["success"]
    assert not values["processed"]


def test_fromDict_solved():
    point = ModelPoint.fromDict(RESULT)
    assert point.status is PointStatus.SOLVED
    assert point.solution.scaleS == 1.5
    assert point.mount is None
    assert point.extra == {}


def test_fromDict_keepsUnknownAndIncompleteValues():
    values = {"success": False, "searchRadius": 10, "raJNowM": 1}
    point = ModelPoint.fromDict(values)
    assert point.status is PointStatus.FAILED
    assert point.mount is None
    assert point.extra == {"searchRadius": 10, "raJNowM": 1}
    assert values.items() <= point.toDict().items()


def test_applySolveResult_solved():
    point = ModelPoint(imagePath=Path("old.fits"))
    point.applySolveResult(RESULT)
    assert point.status is PointStatus.SOLVED
    assert point.imagePath == Path("new.fits")
    assert point.message == "Solved"
    assert point.solution.raJ2000S.hours == 1


@pytest.mark.parametrize(
    "before, after",
    [
        (PointStatus.OPEN, PointStatus.FAILED),
        (PointStatus.UNREACHABLE, PointStatus.UNREACHABLE),
    ],
)
def test_applySolveResult_failed(before, after):
    point = ModelPoint(status=before)
    point.applySolveResult({"success": False, "message": "no", "imagePath": Path("a.fits")})
    assert point.status is after
    assert point.solution is None
