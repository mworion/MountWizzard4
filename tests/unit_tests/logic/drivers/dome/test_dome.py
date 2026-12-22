# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import importlib.util
import numpy as np
import pytest
from mw4.base import platformInfo
from mw4.logic.drivers.dome.dome import Dome
from PySide6.QtTest import QSignalSpy
from skyfield.api import Angle
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    yield Dome(app=makeApp())


@pytest.fixture(autouse=True)
def resetDome(function):
    function.data = {"Slewing": False}
    function.framework = "indi"
    function.isSlewing = False
    function.domeStarted = False
    function.lastFinalAz = None
    function.avoidFirstSlewOvershoot = True
    function.counterStartSlewing = -1
    function.overshoot = None
    function.openingHysteresis = None
    function.clearanceZenith = None
    function.radius = None
    function.clearOpening = None
    function.useGeometry = False
    function.useDynamicFollowing = False
    function.settlingWait.stop()
    yield
    function.settlingWait.stop()


def setValidTargetConditions(function):
    function.openingHysteresis = 0.1
    function.clearanceZenith = 0.2
    function.overshoot = False
    function.radius = 10
    function.clearOpening = 1.2


@pytest.mark.parametrize("framework", ["indi", "alpaca"])
def test_framework_storesSelection(function, framework):
    function.framework = framework

    assert function.framework == framework


def test_startCommunication_startsBackendAndConnectsTimer(function):
    function.data["Slewing"] = True
    with mock.patch.object(function.run["indi"], "startCommunication") as start:
        function.startCommunication()
        function.app.timeMgr.update1s.emit()

    start.assert_called_once_with()
    assert function.domeStarted
    assert function.isSlewing
    function.stopCommunication()


def test_stopCommunication_stopsBackendDisconnectsTimerAndEmitsMessage(function):
    with mock.patch.object(function.run["indi"], "startCommunication"):
        function.startCommunication()
    message = QSignalSpy(function.signals.message)
    with mock.patch.object(function.run["indi"], "stopCommunication") as stop:
        function.stopCommunication()

    stop.assert_called_once_with()
    assert message.count() == 1
    assert message.at(0) == [""]
    assert not function.domeStarted
    function.isSlewing = False
    function.data["Slewing"] = False
    function.app.timeMgr.update1s.emit()
    assert not function.isSlewing


def test_stopCommunication_doesNotDisconnectWhenNotStarted(function):
    with mock.patch.object(function.run["indi"], "stopCommunication") as stop:
        function.stopCommunication()

    stop.assert_called_once_with()
    assert not function.domeStarted


def test_waitSettlingAndEmit_notifiesSlewAndMessageListeners(function):
    slewed = QSignalSpy(function.signals.slewed)
    message = QSignalSpy(function.signals.message)

    function.waitSettlingAndEmit()

    assert slewed.count() == 1
    assert slewed.at(0) == [""]
    assert message.count() == 1
    assert message.at(0) == [""]


@pytest.mark.parametrize(
    ("isSlewing", "slewingData", "counter", "expectedSlewing", "expectedCounter", "settle"),
    [
        (True, False, 2, False, -1, True),
        (True, True, 2, True, -1, False),
        (False, True, -1, True, -1, False),
        (False, False, 1, False, 0, False),
        (False, False, 0, True, -1, False),
    ],
)
def test_checkSlewingDome_tracksTransitionAndSettling(
    function, isSlewing, slewingData, counter, expectedSlewing, expectedCounter, settle
):
    function.isSlewing = isSlewing
    function.data["Slewing"] = slewingData
    function.counterStartSlewing = counter
    function.cfg["settleTime"] = 1.5

    with (
        mock.patch.object(function.settlingWait, "start") as start,
    ):
        message = QSignalSpy(function.signals.message)
        function.checkSlewingDome()

    assert function.isSlewing is expectedSlewing
    assert function.counterStartSlewing == expectedCounter
    if settle:
        start.assert_called_once_with(1500)
        assert [message.at(i) for i in range(message.count())] == [
            ["slew"],
            ["wait settle"],
        ]
    else:
        start.assert_not_called()
        if isSlewing:
            assert message.count() == 1
            assert message.at(0) == ["slew"]


@pytest.mark.parametrize(
    ("missing", "expected"),
    [
        ("openingHysteresis", False),
        ("clearanceZenith", False),
        ("overshoot", False),
        ("radius", False),
        ("clearOpening", False),
        (None, True),
    ],
)
def test_checkTargetConditions_requiresAllGeometryValues(function, missing, expected):
    setValidTargetConditions(function)
    if missing is not None:
        setattr(function, missing, None)

    assert function.checkTargetConditions() is expected


def test_checkTargetConditions_rejectsOpeningSmallerThanHysteresis(function):
    setValidTargetConditions(function)
    function.openingHysteresis = 0.7

    assert not function.checkTargetConditions()


@pytest.mark.parametrize(
    ("azimuth", "expected"),
    [
        (0, ([-0.1, 0.5], [10, 0.5], [10, -0.5])),
        (90, ([0.5, 0.1], [0.5, -10], [-0.5, -10])),
    ],
)
def test_calcTargetRectanglePoints_rotatesConfiguredOpening(function, azimuth, expected):
    setValidTargetConditions(function)

    points = function.calcTargetRectanglePoints(azimuth)

    np.testing.assert_allclose(points, expected, atol=1e-10)


@pytest.mark.parametrize(
    ("point", "expected"),
    [
        ([2, 1], True),
        ([2, 3], True),
        ([5, 4], False),
        ([0, 0], True),
    ],
)
def test_targetInDomeShutter_checksPointInsideRectangle(function, point, expected):
    result = function.targetInDomeShutter(
        np.array([0, 0]), np.array([0, 3]), np.array([4, 3]), np.array(point)
    )

    assert bool(result) is expected


def test_checkSlewNeeded_slewsWhenGeometryConfigurationIsMissing(function):
    assert function.checkSlewNeeded(0, 0)


@pytest.mark.parametrize(
    ("point", "expected"),
    [((2, 0), False), ((2, 1), True)],
)
def test_checkSlewNeeded_usesCurrentDomePosition(function, point, expected):
    setValidTargetConditions(function)
    function.data["ABS_DOME_POSITION.DOME_ABSOLUTE_POSITION"] = 0

    result = function.checkSlewNeeded(*point)

    assert bool(result) is expected


@pytest.mark.parametrize("useGeometry", [False, True])
def test_calcSlewTarget_returnsRequestedCoordinatesWithoutGeometry(function, useGeometry):
    function.useGeometry = useGeometry
    transform = mock.Mock(return_value=(None, None, None, None, None))

    result = function.calcSlewTarget(20, 30, transform)

    assert result == (20, 30, None, None)
    if useGeometry:
        transform.assert_called_once_with()
    else:
        transform.assert_not_called()


def test_calcSlewTarget_usesMountIntersectionWhenGeometryIsAvailable(function):
    function.useGeometry = True
    transform = mock.Mock(
        return_value=(Angle(degrees=10), Angle(degrees=15), [5, 10, 0], None, None)
    )

    assert function.calcSlewTarget(20, 30, transform) == (10, 15, 5, 10)
    transform.assert_called_once_with()


@pytest.mark.parametrize(
    ("azimuth", "direction", "expected"),
    [(100, 1, 107.595), (30, 1, 37.595), (30, -1, 22.405), (15, -1, 7.405)],
)
def test_calcOvershoot_appliesDirectionAndLimitsAzimuth(function, azimuth, direction, expected):
    function.openingHysteresis = 0.2
    function.clearanceZenith = 0.3
    function.radius = 1.5
    function.clearOpening = 0.8
    function.overshoot = True
    function.avoidFirstSlewOvershoot = False
    function.app.dReg.mount.instance.obsSite.AzDirection = direction

    result = function.calcOvershoot(azimuth)

    assert result == pytest.approx(expected, abs=0.001)
    assert function.lastFinalAz == pytest.approx(expected, abs=0.001)


def test_calcOvershoot_skipsFirstOvershootAndResetsFinalAzimuth(function):
    function.overshoot = True
    function.lastFinalAz = 50

    assert function.calcOvershoot(100) == 100
    assert not function.avoidFirstSlewOvershoot
    assert function.lastFinalAz is None


def test_calcOvershoot_returnsOriginalAzimuthWhenDisabled(function):
    function.overshoot = False
    function.lastFinalAz = 50

    assert function.calcOvershoot(100) == 100
    assert function.lastFinalAz is None


def test_calcOvershoot_doesNotOffsetWithoutMountDirection(function):
    setValidTargetConditions(function)
    function.overshoot = True
    function.avoidFirstSlewOvershoot = False
    function.app.dReg.mount.instance.obsSite.AzDirection = None

    assert function.calcOvershoot(100) == 100


def test_calcOvershoot_keepsPreviousValueForSmallChange(function):
    function.openingHysteresis = 0.2
    function.clearanceZenith = 0.3
    function.radius = 1.5
    function.clearOpening = 0.8
    function.overshoot = True
    function.avoidFirstSlewOvershoot = False
    function.lastFinalAz = 107.595
    function.app.dReg.mount.instance.obsSite.AzDirection = 1

    assert function.calcOvershoot(100.1) == 107.595


def test_calcOvershoot_replacesPreviousValueAfterLargeChange(function):
    function.openingHysteresis = 0.2
    function.clearanceZenith = 0.3
    function.radius = 1.5
    function.clearOpening = 0.8
    function.overshoot = True
    function.avoidFirstSlewOvershoot = False
    function.lastFinalAz = 90
    function.app.dReg.mount.instance.obsSite.AzDirection = 1

    assert function.calcOvershoot(100) == pytest.approx(107.595, abs=0.001)
    assert function.lastFinalAz == pytest.approx(107.595, abs=0.001)


def test_slewDome_followsActualMountAndCommandsSlew(function):
    function.useDynamicFollowing = True
    mount = function.app.dReg.mount.instance
    target = (10, 20, None, None)

    with (
        mock.patch.object(mount, "calcTransformationMatricesActual") as actual,
        mock.patch.object(function, "calcSlewTarget", return_value=target) as calc,
        mock.patch.object(function, "calcOvershoot", return_value=20) as overshoot,
        mock.patch.object(function.run["indi"], "slewToAltAz") as slew,
    ):
        message = QSignalSpy(function.signals.message)
        delta = function.slewDome(altitude=10, azimuth=30, follow=True)

    calc.assert_called_once_with(10, 30, actual)
    overshoot.assert_called_once_with(20)
    slew.assert_called_once_with(azimuth=20, altitude=10)
    assert message.count() == 1
    assert message.at(0) == ["slew"]
    assert function.counterStartSlewing == 3
    assert delta == 10


def test_slewDome_skipsSlewWhenTargetRemainsInShutter(function):
    function.useDynamicFollowing = True

    with (
        mock.patch.object(function, "calcSlewTarget", return_value=(10, 20, 1, 2)),
        mock.patch.object(function, "checkSlewNeeded", return_value=False) as check,
        mock.patch.object(function.run["indi"], "slewToAltAz") as slew,
    ):
        slewed = QSignalSpy(function.signals.slewed)
        delta = function.slewDome(10, 20)

    check.assert_called_once_with(1, 2)
    slew.assert_not_called()
    assert slewed.count() == 1
    assert slewed.at(0) == [""]
    assert delta == 0


def test_slewDome_geometryFailureSlewsWithoutDynamicCheck(function):
    function.useGeometry = True
    function.useDynamicFollowing = True
    mount = function.app.dReg.mount.instance

    with (
        mock.patch.object(
            mount, "calcTransformationMatricesTarget", return_value=(None, None, None, None, None)
        ),
        mock.patch.object(function, "checkSlewNeeded") as check,
        mock.patch.object(function.run["indi"], "slewToAltAz") as slew,
    ):
        function.slewDome(altitude=20, azimuth=30)

    check.assert_not_called()
    slew.assert_called_once_with(azimuth=30, altitude=20)


def test_avoidFirstOvershoot_enablesNextSlewOvershoot(function):
    function.avoidFirstSlewOvershoot = False

    function.avoidFirstOvershoot()

    assert function.avoidFirstSlewOvershoot


@pytest.mark.parametrize(
    ("method", "backendMethod"),
    [
        ("openShutter", "openShutter"),
        ("closeShutter", "closeShutter"),
        ("slewCW", "slewCW"),
        ("slewCCW", "slewCCW"),
        ("abortSlew", "abortSlew"),
    ],
)
def test_domeCommands_delegateOnlyWhenDeviceDataIsAvailable(function, method, backendMethod):
    backend = function.run["indi"]
    function.data = {}
    with mock.patch.object(backend, backendMethod) as command:
        getattr(function, method)()
    command.assert_not_called()

    function.data = {"AZ": 1}
    with mock.patch.object(backend, backendMethod) as command:
        getattr(function, method)()
    command.assert_called_once_with()


@pytest.mark.skipif(not platformInfo.IS_WINDOWS, reason="Windows needed")
def test_domeAscomModule_isImportable():
    assert importlib.util.find_spec("mw4.logic.drivers.dome.domeAscom") is not None


@pytest.mark.skipif(not platformInfo.IS_WINDOWS, reason="Windows needed")
def test_domeAscomBackend_isRegistered(makeApp):
    dome = Dome(app=makeApp())

    assert dome.run["ascom"] is not None
