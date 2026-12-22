# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
import threading
from dataclasses import replace
from mw4.mountcontrol.mount import MountDevice
from mw4.mountcontrol.mountStatus import MountStatus
from mw4.mountcontrol.obsSite import ObsSite
from mw4.mountcontrol.settingState import SettingState, StaticSettingState
from skyfield.api import Angle, wgs84
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    mount = MountDevice(app=makeApp(), verbose=False)
    mount.config.MAC = "00:00:00:00:00:00"
    yield mount


@pytest.fixture
def pollState(function):
    generation = function.mountTimeConn.connectionGeneration
    function.mountIsUp = True
    function.obsSite.pointing = replace(function.obsSite.pointing, status=MountStatus.PARKED)
    function.setting.state = SettingState()
    function.setting.static = StaticSettingState()
    function.staticSettingGeneration = -1
    yield function
    function.setting.static = StaticSettingState()
    function.setting.state = SettingState()
    function.staticSettingGeneration = -1
    function.mountTimeConn.connectionGeneration = generation
    function.mountIsUp = True


STATIC = StaticSettingState(staticRead=True, typeConnection=2)
POLLS = [
    ("runnerCyclePointing", "finishCyclePointing", "obsSite", "pointing"),
    ("runnerCycleSetting", "finishCycleSetting", "setting", "state"),
    ("runnerCycleStaticSetting", "finishCycleStaticSetting", "setting", "static"),
]


def pollResult(function, runner):
    pointing = replace(function.obsSite.pointing, status=MountStatus.PARKED)
    state = SettingState(slewRate=7)
    with (
        mock.patch.object(function.obsSite, "pollPointing", return_value=pointing),
        mock.patch.object(function.setting, "pollSetting", return_value=state),
        mock.patch.object(function.setting, "pollStaticSetting", return_value=STATIC),
    ):
        return getattr(function, runner)(function.mountTimeConn.connectionGeneration)


def test_properties_waitTimeFlip_rejectsNegative(function):
    with pytest.raises(ValueError, match="waitTimeFlip must be non-negative"):
        function.waitTimeFlip = -0.001


@pytest.mark.parametrize(("seconds", "milliseconds"), [(0, 0), (1.25, 1250), (2, 2000)])
def test_properties_waitTimeFlip_roundTripsMilliseconds(function, seconds, milliseconds):
    function.waitTimeFlip = seconds
    assert function._waitTimeFlip == milliseconds
    assert function.waitTimeFlip == seconds


def test_properties_dataReturnsMountData(function):
    assert function.data is function.mountData.data
    assert function.config.MAC == "00:00:00:00:00:00"


def test_resetAfterStart_callsMountDataReset(function):
    with mock.patch.object(function.mountData, "reset") as mockReset:
        function.resetAfterStart()
    mockReset.assert_called_once_with()


def test_collectData_callsMountDataCollect(function):
    with mock.patch.object(function.mountData, "collect") as mockCollect:
        function.collectData()
    mockCollect.assert_called_once_with()


def test_waitAfterSettlingAndEmit_emitsSlewed(function):
    with mock.patch.object(function.signals, "slewed") as mockSlewed:
        function.waitAfterSettlingAndEmit()
    mockSlewed.emit.assert_called_once_with()


def test_connectTimers_connectsMountTimers(function):
    timeMgr = mock.MagicMock()
    function.app.timeMgr = timeMgr
    function.connectTimers()
    conn = function.mountTimeConn
    assert timeMgr.update1s.connect.call_args_list == [
        mock.call(conn.checkMountUp),
        mock.call(function.collectData),
    ]
    timeMgr.update30s.connect.assert_any_call(conn.syncClock)
    timeMgr.update30s.connect.assert_any_call(function.cycleStaticSetting)
    timeMgr.update0_5s.connect.assert_called_once_with(function.cyclePointing)
    timeMgr.update3s.connect.assert_called_once_with(function.cycleSetting)
    timeMgr.start3s.connect.assert_called_once_with(function.resetAfterStart)


def test_stopAllMountTimers_stopsSettlingTimer(function):
    with mock.patch.object(function.settlingWait, "stop") as mockStop:
        function.stopAllMountTimers()
    mockStop.assert_called_once_with()


def test_stopCommunication_resetsCompleteMountState(function):
    function.mountIsUp = True
    function.mountData.data["oldMount"] = 1.0
    function.statusAlert = True
    function.statusSlew = True
    function.obsSite.statusSlew = True
    function.obsSite.statusSat = "T"
    with (
        mock.patch.object(function, "stopAllMountTimers") as mockStopTimers,
        mock.patch("mw4.mountcontrol.mount.stopWorkers") as mockStopWorkers,
        mock.patch.object(function.mountTimeConn, "reset") as mockReset,
        mock.patch.object(function.signals, "deviceDisconnected") as mockDisconnected,
    ):
        function.stopCommunication()
    mockStopTimers.assert_called_once_with()
    mockStopWorkers.assert_called_once_with()
    mockReset.assert_called_once_with()
    mockDisconnected.emit.assert_called_once_with("mount")
    assert not function.mountIsUp
    assert function.mountData.data == {}
    assert function.statusAlert is False
    assert function.statusSlew is False
    assert function.obsSite.status == MountStatus.ERROR
    assert function.obsSite.statusSlew is False
    assert function.obsSite.statusSat == "E"


def test_processMountStatus_acceptsOnlyCurrentGeneration(function):
    generation = function.mountTimeConn.connectionGeneration
    with mock.patch.object(function.signals, "mountIsUp") as mockSignal:
        function.processMountStatus(generation - 1, True)
        mockSignal.emit.assert_not_called()
        function.processMountStatus(generation, True)
    mockSignal.emit.assert_called_once_with(True)


@pytest.mark.parametrize(("status", "oldStatus"), [(True, False), (False, True)])
def test_startupMountData_handlesConnectionTransitions(function, status, oldStatus):
    function.mountIsUp = oldStatus
    with (
        mock.patch.object(function.obsSite, "setHighPrecision") as mockPrecision,
        mock.patch.object(function, "getFW") as mockGetFW,
        mock.patch.object(function, "getLocation") as mockGetLocation,
        mock.patch.object(function, "getTLE") as mockGetTLE,
        mock.patch.object(function.signals, "deviceConnected") as mockConnected,
        mock.patch.object(function.signals, "deviceDisconnected") as mockDisconnected,
        mock.patch.object(function.app.signals.model, "refreshModel") as mockRefreshModel,
        mock.patch.object(function.app.signals.model, "refreshName") as mockRefreshName,
    ):
        function.startupMountData(status)
    if status and not oldStatus:
        assert function.mountIsUp is True
        mockPrecision.assert_called_once_with()
        mockGetFW.assert_called_once_with()
        mockGetLocation.assert_called_once_with()
        mockGetTLE.assert_called_once_with()
        mockRefreshModel.emit.assert_called_once_with()
        mockRefreshName.emit.assert_called_once_with()
        mockConnected.emit.assert_called_once_with("mount")
        mockDisconnected.emit.assert_not_called()
    elif not status and oldStatus:
        assert function.mountIsUp is False
        mockDisconnected.emit.assert_called_once_with("mount")
        assert function.mountTimeConn.connectionGeneration != 0


def test_startupMountData_ignoresRepeatedConnectionState(function):
    function.mountIsUp = True
    with mock.patch.object(function.signals, "deviceConnected") as mockConnected:
        function.startupMountData(True)
    mockConnected.emit.assert_not_called()

    function.mountIsUp = False
    with mock.patch.object(function.signals, "deviceDisconnected") as mockDisconnected:
        function.startupMountData(False)
    mockDisconnected.emit.assert_not_called()


@pytest.mark.parametrize(("runner", "finish", "owner", "attribute"), POLLS)
def test_poll_newStateIsAssigned(pollState, runner, finish, owner, attribute):
    target = getattr(pollState, owner)
    before = getattr(target, attribute)
    response = pollResult(pollState, runner)
    assert getattr(target, attribute) is before
    getattr(pollState, finish)(response)
    assert getattr(target, attribute) is response[1]


@pytest.mark.parametrize("reason", ["mountDown", "oldConnection", "pollFailed"])
@pytest.mark.parametrize(("runner", "finish", "owner", "attribute"), POLLS)
def test_poll_staleStateIsIgnored(pollState, runner, finish, owner, attribute, reason):
    target = getattr(pollState, owner)
    before = getattr(target, attribute)
    generation, state, *rest = pollResult(pollState, runner)
    if reason == "mountDown":
        pollState.mountIsUp = False
    elif reason == "oldConnection":
        generation -= 1
    else:
        state = None
    getattr(pollState, finish)((generation, state, *rest))
    assert getattr(target, attribute) is before


def test_settingPoll_readsStaticValuesOncePerConnection(pollState):
    generation = pollState.mountTimeConn.connectionGeneration
    response = pollResult(pollState, "runnerCycleSetting")
    pollState.finishCycleSetting(response)
    assert pollState.setting.typeConnection == 2
    assert pollState.staticSettingGeneration == generation
    _, _, readStatic, static = pollResult(pollState, "runnerCycleSetting")
    assert readStatic is False
    assert static is None
    pollState.staticSettingGeneration = generation - 1
    assert pollResult(pollState, "runnerCycleSetting")[2] is True


@pytest.mark.parametrize(
    ("newGeneration", "staticGeneration", "readStatic", "expectedStaticRead"),
    [
        (10, 9, True, False),
        (10, 10, True, True),
    ],
)
def test_settingPoll_failedStaticReadUpdatesOnlyOlderValues(
    pollState,
    newGeneration,
    staticGeneration,
    readStatic,
    expectedStaticRead,
):
    pollState.setting.static = STATIC
    pollState.setting.staticRead = True
    pollState.staticSettingGeneration = staticGeneration
    pollState.mountTimeConn.connectionGeneration = newGeneration
    pollState.finishCycleSetting((newGeneration, SettingState(), readStatic, None))
    assert pollState.setting.staticRead is expectedStaticRead
    assert pollState.setting.static.typeConnection == STATIC.typeConnection


@pytest.mark.parametrize(
    ("status", "alert", "pointingResult", "slewStatus", "previousSlew"),
    [
        (MountStatus.STOPPED, False, True, False, False),
        (MountStatus.PARKED, False, True, True, False),
        (MountStatus.ERROR, True, False, False, True),
    ],
)
def test_resultCyclePointing_updatesAlertAndSlewState(
    function,
    status,
    alert,
    pointingResult,
    slewStatus,
    previousSlew,
):
    function.obsSite.status = status
    function.statusAlert = alert
    function.obsSite.statusSlew = slewStatus
    function.statusSlew = previousSlew
    with (
        mock.patch.object(function.signals, "alert") as mockAlert,
        mock.patch.object(function.signals, "pointDone") as mockPoint,
        mock.patch.object(function.settlingWait, "start") as mockStart,
    ):
        function.resultCyclePointing(pointingResult)
    assert function.statusSlew is slewStatus
    if status in function.ALERT_STATUS_CODES:
        assert function.statusAlert is True
        if not alert:
            mockAlert.emit.assert_called_once_with()
    else:
        assert function.statusAlert is False
        mockAlert.emit.assert_not_called()
    if pointingResult:
        mockPoint.emit.assert_called_once_with(function.obsSite)
    else:
        mockPoint.emit.assert_not_called()
    if not slewStatus and previousSlew:
        mockStart.assert_called_once_with(0)
    else:
        mockStart.assert_not_called()


def test_resultCyclePointing_flipConsumesSettlementWait(function):
    function.obsSite.status = MountStatus.PARKED
    function.obsSite.flipped = True
    function._waitTimeFlip = 5000
    function.obsSite.statusSlew = False
    function.statusSlew = True
    with mock.patch.object(function.settlingWait, "start") as mockStart:
        function.resultCyclePointing(True)
    mockStart.assert_called_once_with(5000)
    assert function.obsSite.flipped is False
    function.statusSlew = True
    with mock.patch.object(function.settlingWait, "start") as mockStart:
        function.resultCyclePointing(True)
    mockStart.assert_called_once_with(0)


def test_finishCyclePointing_ignoresStaleGenerationOrDisconnectedMount(pollState):
    response = pollResult(pollState, "runnerCyclePointing")
    generation, pointing = response
    with mock.patch.object(pollState.signals, "pointDone") as mockPoint:
        pollState.finishCyclePointing((generation - 1, pointing))
        pollState.mountIsUp = False
        pollState.finishCyclePointing((generation, pointing))
    mockPoint.emit.assert_not_called()


@pytest.mark.parametrize(
    ("method", "mountUp", "workerAttribute", "workerResult"),
    [
        ("cyclePointing", False, "workerCyclePointing", None),
        ("cyclePointing", True, "workerCyclePointing", "worker"),
        ("cycleSetting", False, "workerCycleSetting", None),
        ("cycleSetting", True, "workerCycleSetting", "worker"),
        ("cycleStaticSetting", False, "workerCycleStaticSetting", None),
        ("cycleStaticSetting", True, "workerCycleStaticSetting", "worker"),
    ],
)
def test_cycleMethods_startWorkerOnlyWhenMountIsUp(
    function,
    method,
    mountUp,
    workerAttribute,
    workerResult,
):
    function.mountIsUp = mountUp
    with mock.patch(
        "mw4.mountcontrol.mount.startWorker", return_value=workerResult if mountUp else None
    ) as mockStart:
        getattr(function, method)()
    if mountUp:
        mockStart.assert_called_once()
    else:
        mockStart.assert_called_once()
    assert getattr(function, workerAttribute) == (workerResult if mountUp else None)


@pytest.mark.parametrize(
    ("methodName", "workerAttribute", "runnerName", "resultMethod"),
    [
        ("getModel", "workerGetModel", "pollStars", "resultGetModel"),
        ("getNames", "workerGetNames", "pollNames", "resultGetNames"),
        ("getFW", "workerGetFW", "poll", "resultGetFW"),
        ("getLocation", "workerGetLocation", "getLocation", "resultGetLocation"),
        ("statTLE", "workerStatTLE", "statTLE", "resultStatTLE"),
        ("getTLE", "workerGetTLE", "getTLE", "resultGetTLE"),
    ],
)
def test_dataWorkers_startOnlyWhenMountIsUp(
    function,
    methodName,
    workerAttribute,
    runnerName,
    resultMethod,
):
    function.mountIsUp = False
    with mock.patch("mw4.mountcontrol.mount.startWorker") as mockStart:
        getattr(function, methodName)()
    mockStart.assert_called_once()
    assert getattr(function, workerAttribute) is mockStart.return_value


@pytest.mark.parametrize(
    ("methodName", "workerAttribute", "resultSignal"),
    [
        ("getModel", "workerGetModel", "getModelDone"),
        ("getNames", "workerGetNames", "namesDone"),
        ("getFW", "workerGetFW", "firmwareDone"),
        ("getLocation", "workerGetLocation", "locationDone"),
        ("statTLE", "workerStatTLE", "statTLEdone"),
        ("getTLE", "workerGetTLE", "getTLEdone"),
        ("calcTLE", "workerCalcTLE", "calcTLEdone"),
        ("progTrajectory", "workerTrajectory", "calcTrajectoryDone"),
    ],
)
def test_resultMethods_emitMatchingSignal(function, methodName, workerAttribute, resultSignal):
    resultMethod = {
        "getModel": "resultGetModel",
        "getNames": "resultGetNames",
        "getFW": "resultGetFW",
        "getLocation": "resultGetLocation",
        "statTLE": "resultStatTLE",
        "getTLE": "resultGetTLE",
        "calcTLE": "resultCalcTLE",
        "progTrajectory": "resultProgTrajectory",
    }[methodName]
    payload = {
        "getModel": function.model,
        "getNames": function.model,
        "getFW": function.firmware,
        "getLocation": function.obsSite,
        "statTLE": function.satellite.tleParams,
        "getTLE": function.satellite.tleParams,
        "calcTLE": function.satellite.tleParams,
        "progTrajectory": function.satellite.trajectoryParams,
    }[methodName]
    with (
        mock.patch.object(function.signals, resultSignal) as mockSignal,
        mock.patch.object(function.geometry, "loadParametersFromConfig") as mockLoad,
        mock.patch.object(function.geometry, "initializeGeometry") as mockInitialize,
    ):
        getattr(function, resultMethod)()
    mockSignal.emit.assert_called_once_with(payload)
    if methodName == "getLocation":
        mockLoad.assert_called_once_with()
    if methodName == "getFW":
        mockInitialize.assert_called_once_with(function.firmware.product)


def test_calcTLE_startsWorkerWithJulianDate(function):
    function.mountIsUp = True
    with mock.patch("mw4.mountcontrol.mount.startWorker", return_value="worker") as mockStart:
        function.calcTLE(1234567)
    assert function.workerCalcTLE == "worker"
    assert mockStart.call_args.args[2].__name__ == "calcTLE"
    assert mockStart.call_args.args[2].__self__ is function.satellite
    assert mockStart.call_args.args[3] == 1234567
    assert mockStart.call_args.kwargs["resultMethod"].__name__ == "resultCalcTLE"
    assert mockStart.call_args.kwargs["resultMethod"].__self__ is function


def test_calcTLE_skipsWorkerWhenMountIsDown(function):
    function.mountIsUp = False
    with mock.patch("mw4.mountcontrol.mount.startWorker", return_value=None) as mockStart:
        function.calcTLE(1234567)
    mockStart.assert_called_once()
    assert mockStart.call_args.kwargs["guard"]() is False
    assert function.workerCalcTLE is None


@pytest.mark.parametrize("replay", [False, True])
def test_runnerProgTrajectory_replaysRequestedCalculation(function, replay):
    alt = Angle(degrees=10)
    az = Angle(degrees=20)
    with (
        mock.patch.object(function.satellite, "addTrajectoryPoint") as mockAdd,
        mock.patch.object(function.satellite, "preCalcTrajectory") as mockPre,
    ):
        function.runnerProgTrajectory(alt, az, replay)
    mockAdd.assert_called_once_with(alt, az)
    mockPre.assert_called_once_with(replay=replay)


@pytest.mark.parametrize("mountUp", [False, True])
def test_progTrajectory_startsOrSkipsWorker(function, mountUp):
    function.mountIsUp = mountUp
    alt = Angle(degrees=10)
    az = Angle(degrees=20)
    with (
        mock.patch.object(function.satellite, "startProgTrajectory") as mockStartTrajectory,
        mock.patch("mw4.mountcontrol.mount.startWorker", return_value="worker") as mockStart,
    ):
        function.progTrajectory(1, alt, az, replay=True)
    if mountUp:
        mockStartTrajectory.assert_called_once_with(julD=1)
        mockStart.assert_called_once()
        assert function.workerTrajectory == "worker"
    else:
        mockStartTrajectory.assert_not_called()
        mockStart.assert_not_called()
        assert function.workerTrajectory is None


@pytest.mark.parametrize(
    ("methodName", "haAttribute", "decAttribute", "pierAttribute"),
    [
        ("calcTransformationMatricesTarget", "haJNowTarget", "decJNowTarget", "piersideTarget"),
        ("calcTransformationMatricesActual", "haJNow", "decJNow", "pierside"),
    ],
)
def test_calcTransformationMatrices_passesMountCoordinates(
    function,
    methodName,
    haAttribute,
    decAttribute,
    pierAttribute,
):
    function.obsSite.location = wgs84.latlon(49, 11, elevation_m=500)
    setattr(function.obsSite, pierAttribute, "E")
    expected = ("alt", "az", "ha", "dec", "side")
    with (
        mock.patch.object(
            function.geometry,
            "calcTransformationMatrices",
            return_value=expected,
        ) as mockCalc,
        mock.patch.object(
            type(function.obsSite),
            haAttribute,
            new_callable=mock.PropertyMock,
            return_value=Angle(hours=12),
        ),
        mock.patch.object(
            type(function.obsSite),
            decAttribute,
            new_callable=mock.PropertyMock,
            return_value=Angle(degrees=10),
        ),
    ):
        result = getattr(function, methodName)()
    assert result == expected
    assert mockCalc.call_count == 1
    assert mockCalc.call_args.args[0].hours == pytest.approx(12)
    assert mockCalc.call_args.args[1].degrees == pytest.approx(10)
    assert mockCalc.call_args.args[2].degrees == pytest.approx(49)
    assert mockCalc.call_args.args[3] == "E"


def test_requestDomeAltAz_keepsOwnTarget(function):
    def setTarget(obsSite, alt, az):
        obsSite.AltTarget = alt
        obsSite.raJNowTarget = Angle(hours=3)
        obsSite.decJNowTarget = Angle(degrees=20)
        obsSite.piersideTarget = "W"
        return True

    function.obsSite.AltTarget = Angle(degrees=77)
    function.obsSite.piersideTarget = "E"
    with (
        mock.patch.object(ObsSite, "setTargetAltAz", autospec=True, side_effect=setTarget),
        mock.patch.object(
            function.geometry,
            "calcTransformationMatrices",
            return_value=(10, 5, 0, 0, 0),
        ) as mockCalc,
    ):
        assert function.requestDomeAltAz(10, 5) == (10, 5)
    assert mockCalc.call_args.args[1].degrees == pytest.approx(20)
    assert mockCalc.call_args.args[3] == "W"
    assert function.obsSite.AltTarget.degrees == 77
    assert function.obsSite.piersideTarget == "E"


def test_requestDomeAltAz_rejectedTargetReturnsNone(function):
    with mock.patch.object(ObsSite, "setTargetAltAz", return_value=False):
        assert function.requestDomeAltAz(10, 5) == (None, None)


def test_requestDomeAltAz_waitsForTargetLock(function):
    called = threading.Event()

    def setTarget(obsSite, alt, az):
        called.set()
        return False

    with mock.patch.object(ObsSite, "setTargetAltAz", autospec=True, side_effect=setTarget):
        thread = threading.Thread(target=function.requestDomeAltAz, args=(10, 5))
        with function.targetLock:
            thread.start()
            assert not called.wait(0.1)
        assert called.wait(2)
        thread.join(2)
    assert not thread.is_alive()


@pytest.mark.parametrize(
    ("result", "hasChanged", "settingDone", "settingChanged"),
    [
        (False, False, 0, 0),
        (True, False, 1, 0),
        (True, True, 1, 1),
    ],
)
def test_resultCycleSetting_emitsResultAndChanges(
    function,
    result,
    hasChanged,
    settingDone,
    settingChanged,
):
    with (
        mock.patch.object(function.setting, "hasChanged", return_value=hasChanged),
        mock.patch.object(function.signals, "settingDone") as mockDone,
        mock.patch.object(function.signals, "settingChanged") as mockChanged,
    ):
        function.resultCycleSetting(result)
    assert mockDone.emit.call_count == settingDone
    assert mockChanged.emit.call_count == settingChanged
    if settingDone:
        mockDone.emit.assert_called_once_with(function.setting)
    if settingChanged:
        mockChanged.emit.assert_called_once_with(function.setting)


def test_finishCycleSetting_keepsStaticValuesForNewerGeneration(pollState):
    generation = pollState.mountTimeConn.connectionGeneration
    pollState.setting.static = STATIC
    pollState.staticSettingGeneration = generation
    pollState.finishCycleSetting((generation, SettingState(), True, None))
    assert pollState.setting.static is STATIC
