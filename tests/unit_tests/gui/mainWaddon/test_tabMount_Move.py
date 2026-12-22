# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.mainWaddon.tabMount_Move import MountMove
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QWidget
from skyfield.api import Angle
from unittest import mock

# direction, suffix of the button names, commands for the declination and the RA axis
MOVES = [
    ("N", "North", ["moveNorth", "stopMoveEast", "stopMoveWest"]),
    ("NE", "NorthEast", ["moveNorth", "moveEast"]),
    ("E", "East", ["stopMoveNorth", "stopMoveSouth", "moveEast"]),
    ("SE", "SouthEast", ["moveSouth", "moveEast"]),
    ("S", "South", ["moveSouth", "stopMoveEast", "stopMoveWest"]),
    ("SW", "SouthWest", ["moveSouth", "moveWest"]),
    ("W", "West", ["stopMoveNorth", "stopMoveSouth", "moveWest"]),
    ("NW", "NorthWest", ["moveNorth", "moveWest"]),
]
VECTORS = [
    ("N", 1, 0),
    ("NE", 1, 1),
    ("E", 0, 1),
    ("SE", -1, 1),
    ("S", -1, 0),
    ("SW", -1, -1),
    ("W", 0, -1),
    ("NW", 1, -1),
]
SPEEDS = ["Max", "High", "Med", "Low"]


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = MountMove(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.fixture(autouse=True)
def resetMountMove(function):
    function.app.config["WindowMain"] = {}
    function.oldDirection = "STOP"
    function.countdownRemaining = 0
    function.durationTimer = None
    function.targetAlt = Angle(degrees=0)
    function.targetAz = Angle(degrees=0)
    function.targetRa = Angle(hours=0)
    function.targetDec = Angle(degrees=0)
    function.ui.stopMoveAll.setText("STOP")
    function.ui.moveDuration.setCurrentIndex(0)
    function.ui.moveStepSizeAltAz.setCurrentIndex(0)
    function.ui.moveAltAzAbsolute.setEnabled(False)
    function.ui.moveRaDecAbsolute.setEnabled(False)
    setRunState(function, "false")
    yield
    if function.durationTimer is not None:
        function.durationTimer.stop()


@pytest.fixture
def commands(function):
    """Records all move commands sent to the mount in their order."""
    names = ["stopMoveAll"]
    for direction in ("North", "East", "South", "West"):
        names += [f"move{direction}", f"stopMove{direction}"]
    recorder = mock.Mock()
    obsSite = function.app.dReg.mount.instance.obsSite
    with mock.patch.multiple(obsSite, **{name: getattr(recorder, name) for name in names}):
        yield recorder


@pytest.fixture
def slewAltAz(function):
    with mock.patch.object(function.slewInterface, "slewTargetAltAz") as slew:
        yield slew


@pytest.fixture
def setTargetRaDec(function):
    obsSite = function.app.dReg.mount.instance.obsSite
    with mock.patch.object(obsSite, "setTargetRaDec", return_value=True) as setter:
        yield setter


@pytest.fixture
def setTargetAltAz(function):
    obsSite = function.app.dReg.mount.instance.obsSite
    with mock.patch.object(obsSite, "setTargetAltAz", return_value=True) as setter:
        yield setter


def setRunState(function, state):
    for buttons in function.setButtons.values():
        buttons["buttonRaDec"].setProperty("run", state)
        buttons["buttonAltAz"].setProperty("run", state)


def runningButtons(function, kind):
    return [k for k, v in function.setButtons.items() if v[kind].property("run") == "true"]


def sentCommands(recorder):
    return [call[0] for call in recorder.mock_calls]


def setPointing(function, alt, az):
    obsSite = function.app.dReg.mount.instance.obsSite
    return mock.patch.multiple(obsSite, Alt=Angle(degrees=alt), Az=Angle(degrees=az))


@pytest.mark.parametrize("speed", SPEEDS)
def test_initConfig_restoresStoredValues(function, speed):
    function.app.config["WindowMain"] = {
        **{f"slewSpeed{name}": name == speed for name in SPEEDS},
        "moveDuration": 3,
        "moveStepSizeAltAz": 5,
    }
    function.initConfig()
    checked = [name for name in SPEEDS if getattr(function.ui, f"slewSpeed{name}").isChecked()]
    assert checked == [speed]
    assert function.ui.moveDuration.currentIndex() == 3
    assert function.ui.moveStepSizeAltAz.currentIndex() == 5


@pytest.mark.parametrize("config", [{}, {"WindowMain": {}}])
def test_initConfig_usesLowSpeedAndFirstEntriesAsDefault(function, config):
    function.ui.slewSpeedMax.setChecked(True)
    function.ui.moveDuration.setCurrentIndex(2)
    function.ui.moveStepSizeAltAz.setCurrentIndex(2)
    with mock.patch.dict(function.app.config, config, clear=True):
        function.initConfig()
    checked = [name for name in SPEEDS if getattr(function.ui, f"slewSpeed{name}").isChecked()]
    assert checked == ["Low"]
    assert function.ui.moveDuration.currentIndex() == 0
    assert function.ui.moveStepSizeAltAz.currentIndex() == 0


@pytest.mark.parametrize("speed", SPEEDS)
def test_storeConfig_savesWidgetState(function, speed):
    getattr(function.ui, f"slewSpeed{speed}").setChecked(True)
    function.ui.moveDuration.setCurrentIndex(4)
    function.ui.moveStepSizeAltAz.setCurrentIndex(6)
    function.storeConfig()
    assert function.app.config["WindowMain"] == {
        **{f"slewSpeed{name}": name == speed for name in SPEEDS},
        "moveDuration": 4,
        "moveStepSizeAltAz": 6,
    }


def test_setupGuiMount_offersAllStepSizes(function):
    combo = function.ui.moveStepSizeAltAz
    assert [combo.itemText(i) for i in range(combo.count())] == [
        "Stepsize 0.25°",
        "Stepsize 0.5°",
        "Stepsize 1.0°",
        "Stepsize 2.0°",
        "Stepsize 5.0°",
        "Stepsize 10°",
        "Stepsize 20°",
    ]


@pytest.mark.parametrize("direction, suffix, expected", MOVES)
def test_setupGuiMount_raDecButtonMovesInItsDirection(
    function, commands, direction, suffix, expected
):
    getattr(function.ui, f"move{suffix}").click()
    assert sentCommands(commands) == expected
    assert runningButtons(function, "buttonRaDec") == [direction]


@pytest.mark.parametrize("direction, suffix", [move[:2] for move in MOVES])
def test_setupGuiMount_altAzButtonSlewsInItsDirection(function, slewAltAz, direction, suffix):
    vectors = {name: (alt, az) for name, alt, az in VECTORS}
    function.ui.moveStepSizeAltAz.setCurrentIndex(2)
    with setPointing(function, 45, 100):
        getattr(function.ui, f"move{suffix}AltAz").click()
    slewAltAz.assert_called_once()
    alt, az = slewAltAz.call_args.args
    assert (alt.degrees - 45, az.degrees - 100) == pytest.approx(vectors[direction])


@pytest.mark.parametrize("speed", SPEEDS)
def test_setupGuiMount_speedButtonSetsOnlyItsSpeed(function, speed):
    recorder = mock.Mock()
    speeds = {name.lower(): {"func": getattr(recorder, f"setSlewSpeed{name}")} for name in SPEEDS}
    with mock.patch.dict(function.slewSpeeds, speeds):
        getattr(function.ui, f"slewSpeed{speed}").click()
    assert recorder.mock_calls == [getattr(mock.call, f"setSlewSpeed{speed}")()]


@pytest.mark.parametrize("speed", SPEEDS)
def test_createSlewSpeeds_mapsButtonAndMountCommand(function, speed):
    setting = function.app.dReg.mount.instance.setting
    with mock.patch.object(setting, f"setSlewSpeed{speed}") as setter:
        speeds = function.createSlewSpeeds()
    assert set(speeds) == {"max", "high", "med", "low"}
    assert speeds[speed.lower()]["button"] is getattr(function.ui, f"slewSpeed{speed}")
    assert speeds[speed.lower()]["func"] is setter


def test_createSetButtons_mapsButtonsAndVectors(function):
    vectors = {name: [north, east] for name, north, east in VECTORS}
    assert function.createSetButtons() == {
        direction: {
            "buttonRaDec": getattr(function.ui, f"move{suffix}"),
            "buttonAltAz": getattr(function.ui, f"move{suffix}AltAz"),
            "coord": vectors[direction],
        }
        for direction, suffix, _ in MOVES
    }


def test_setSlewSpeed_callsOnlySelectedSpeed(function):
    recorder = mock.Mock()
    speeds = {name: {"func": getattr(recorder, name)} for name in ("max", "high", "med", "low")}
    with mock.patch.dict(function.slewSpeeds, speeds):
        function.setSlewSpeed("med")
    assert recorder.mock_calls == [mock.call.med()]


def test_stopMoveAll_stopsMountAndResetsButtons(function, commands):
    setRunState(function, "true")
    function.stopMoveAll()
    assert sentCommands(commands) == ["stopMoveAll"]
    for buttons in function.setButtons.values():
        assert buttons["buttonRaDec"].property("run") == "false"
        assert buttons["buttonAltAz"].property("run") == "false"


def test_onDurationTick_countsDownWithoutStopping(function, commands):
    function.countdownRemaining = 5
    function.durationTimer = mock.Mock()
    function.onDurationTick()
    assert function.countdownRemaining == 4
    assert function.ui.stopMoveAll.text() == "0.5s"
    function.durationTimer.stop.assert_not_called()
    assert sentCommands(commands) == []


@pytest.mark.parametrize("hasTimer", [True, False])
def test_onDurationTick_stopsMountIfCountdownIsOver(function, commands, hasTimer):
    timer = mock.Mock()
    function.durationTimer = timer if hasTimer else None
    function.ui.stopMoveAll.setText("0.1s")
    function.onDurationTick()
    assert timer.stop.call_count == int(hasTimer)
    assert function.ui.stopMoveAll.text() == "STOP"
    assert sentCommands(commands) == ["stopMoveAll"]


def test_stopPressed_stopsMountDuringCountdown(function, commands):
    function.countdownRemaining = 10
    function.durationTimer = mock.Mock()
    function.ui.stopMoveAll.setText("1.0s")
    function.stopPressed()
    assert function.countdownRemaining == 0
    function.durationTimer.stop.assert_called_once_with()
    assert function.ui.stopMoveAll.text() == "STOP"
    assert sentCommands(commands) == ["stopMoveAll"]


def test_setupSignals_stopButtonStopsMountDuringCountdown(function, commands):
    function.countdownRemaining = 10
    function.ui.stopMoveAll.click()
    assert function.countdownRemaining == 0
    assert sentCommands(commands) == ["stopMoveAll"]


@pytest.mark.parametrize("index, tenths", [(1, 100), (2, 50), (3, 20), (4, 10)])
def test_startDurationTimer_startsCountdownWithSelectedSeconds(function, index, tenths):
    function.ui.moveDuration.setCurrentIndex(index)
    function.startDurationTimer()
    assert function.countdownRemaining == tenths
    assert function.durationTimer.interval() == 100
    assert function.durationTimer.isActive()


def test_startDurationTimer_timeoutTriggersTick(function, commands):
    function.ui.moveDuration.setCurrentIndex(4)
    function.startDurationTimer()
    function.durationTimer.timeout.emit()
    assert function.countdownRemaining == 9
    assert function.ui.stopMoveAll.text() == "1.0s"


def test_startDurationTimer_replacesRunningTimer(function):
    function.ui.moveDuration.setCurrentIndex(1)
    function.startDurationTimer()
    oldTimer = function.durationTimer
    function.startDurationTimer()
    assert not oldTimer.isActive()
    assert function.durationTimer is not oldTimer
    assert function.durationTimer.isActive()


@pytest.mark.parametrize("index", [1, 2, 3, 4])
def test_moveDuration_startsTimerForLimitedDuration(function, index):
    function.ui.moveDuration.setCurrentIndex(index)
    with mock.patch.object(function, "startDurationTimer") as start:
        function.moveDuration()
    start.assert_called_once_with()


def test_moveDuration_startsNoTimerForContinuousMove(function):
    with mock.patch.object(function, "startDurationTimer") as start:
        function.moveDuration()
    start.assert_not_called()


@pytest.mark.parametrize("direction, north, east", VECTORS)
def test_convertDirection_returnsDirectionOfVector(function, direction, north, east):
    assert function.convertDirection([north, east]) == direction


@pytest.mark.parametrize("vector", [[0, 0], [2, 2], [99, 99]])
def test_convertDirection_returnsStopForUnknownVector(function, vector):
    assert function.convertDirection(vector) == "STOP"


@pytest.mark.parametrize("direction, suffix, expected", MOVES)
def test_moveRaDec_sendsCommandsAndMarksButton(function, commands, direction, suffix, expected):
    setRunState(function, "true")
    with mock.patch.object(function, "moveDuration") as duration:
        function.moveRaDec(direction)
    assert sentCommands(commands) == expected
    assert runningButtons(function, "buttonRaDec") == [direction]
    duration.assert_called_once_with()


@pytest.mark.parametrize(
    "coord, expected",
    [
        (
            [0, 0],
            ["stopMoveAll", "stopMoveNorth", "stopMoveSouth", "stopMoveEast", "stopMoveWest"],
        ),
        ([2, 2], []),
    ],
)
def test_moveRaDec_neverMovesWithoutValidDirection(function, commands, coord, expected):
    entry = {"buttonRaDec": QPushButton(), "buttonAltAz": QPushButton(), "coord": coord}
    with (
        mock.patch.dict(function.setButtons, {"X": entry}),
        mock.patch.object(function, "moveDuration") as duration,
    ):
        function.moveRaDec("X")
    assert sentCommands(commands) == expected
    duration.assert_called_once_with()


# the first value is the horizontal stick axis, the second the vertical one, 0 is left / up
@pytest.mark.parametrize(
    "horizontal, vertical, direction",
    [
        (128, 107, "N"),
        (153, 107, "NE"),
        (153, 128, "E"),
        (255, 255, "SE"),
        (128, 153, "S"),
        (107, 153, "SW"),
        (107, 128, "W"),
        (0, 0, "NW"),
    ],
)
def test_moveRaDecHid_movesInStickDirection(function, horizontal, vertical, direction):
    with mock.patch.object(function, "moveRaDec") as move:
        function.moveRaDecHid(horizontal, vertical)
    move.assert_called_once_with(direction)
    assert function.oldDirection == direction


@pytest.mark.parametrize("horizontal, vertical", [(128, 128), (108, 108), (152, 152)])
def test_moveRaDecHid_stopsMountInDeadZone(function, commands, horizontal, vertical):
    function.oldDirection = "N"
    function.moveRaDecHid(horizontal, vertical)
    assert sentCommands(commands) == ["stopMoveAll"]
    assert function.oldDirection == "STOP"


@pytest.mark.parametrize("position, direction", [((128, 128), "STOP"), ((128, 0), "N")])
def test_moveRaDecHid_sendsNothingIfDirectionIsUnchanged(function, commands, position, direction):
    function.oldDirection = direction
    function.moveRaDecHid(*position)
    assert sentCommands(commands) == []
    assert function.oldDirection == direction


def test_setupSignals_hidStickMovesRaDec(function, commands):
    function.app.dReg.hidController.signals.hidSR.emit(255, 128)
    assert sentCommands(commands) == ["stopMoveNorth", "stopMoveSouth", "moveEast"]


def test_setupSignals_slewedResetsOnlyAltAzButtons(function):
    setRunState(function, "true")
    function.app.dReg.mount.signals.slewed.emit()
    assert runningButtons(function, "buttonAltAz") == []
    assert len(runningButtons(function, "buttonRaDec")) == 8


def test_moveAltAzDefault_resetsAltAzButtons(function):
    setRunState(function, "true")
    function.moveAltAzDefault()
    for buttons in function.setButtons.values():
        assert buttons["buttonAltAz"].property("run") == "false"


@pytest.mark.parametrize("direction, north, east", VECTORS)
def test_moveAltAz_slewsRelativeToPointing(function, slewAltAz, direction, north, east):
    function.ui.moveStepSizeAltAz.setCurrentIndex(4)
    with setPointing(function, 40, 100):
        function.moveAltAz(direction)
    slewAltAz.assert_called_once()
    alt, az = slewAltAz.call_args.args
    assert alt.degrees == pytest.approx(40 + 5 * north)
    assert az.degrees == pytest.approx(100 + 5 * east)
    assert runningButtons(function, "buttonAltAz") == [direction]


@pytest.mark.parametrize(
    "index, step", [(0, 0.25), (1, 0.5), (2, 1.0), (3, 2.0), (4, 5.0), (5, 10.0), (6, 20.0)]
)
def test_moveAltAz_usesSelectedStepSize(function, slewAltAz, index, step):
    function.ui.moveStepSizeAltAz.setCurrentIndex(index)
    with setPointing(function, 40, 100):
        function.moveAltAz("SE")
    slewAltAz.assert_called_once()
    alt, az = slewAltAz.call_args.args
    assert alt.degrees == pytest.approx(40 - step)
    assert az.degrees == pytest.approx(100 + step)


@pytest.mark.parametrize("direction, az, expected", [("W", 1, 359), ("E", 359, 1)])
def test_moveAltAz_wrapsAzimuthAtNorth(function, slewAltAz, direction, az, expected):
    function.ui.moveStepSizeAltAz.setCurrentIndex(3)
    with setPointing(function, 40, az):
        function.moveAltAz(direction)
    slewAltAz.assert_called_once()
    alt, targetAz = slewAltAz.call_args.args
    assert alt.degrees == pytest.approx(40)
    assert targetAz.degrees == pytest.approx(expected)


@pytest.mark.parametrize("value, direction", [(0, "N"), (2, "E"), (4, "S"), (6, "W")])
def test_moveAltAzHid_movesInPadDirection(function, value, direction):
    with mock.patch.object(function, "moveAltAz") as move:
        function.moveAltAzHid(value)
    move.assert_called_once_with(direction)


@pytest.mark.parametrize("value", [1, 15, 99])
def test_moveAltAzHid_ignoresOtherValues(function, value):
    with mock.patch.object(function, "moveAltAz") as move:
        function.moveAltAzHid(value)
    move.assert_not_called()


def test_setupSignals_hidPadSlewsAltAz(function, slewAltAz):
    with setPointing(function, 40, 100):
        function.app.dReg.hidController.signals.hidDirection.emit(4)
    slewAltAz.assert_called_once()
    alt, az = slewAltAz.call_args.args
    assert (alt.degrees, az.degrees) == pytest.approx((39.75, 100))


@pytest.mark.parametrize("canSlew", [True, False])
def test_checkRaDecInputs_enablesSlewOnlyForValidTarget(function, setTargetRaDec, canSlew):
    function.targetRa = Angle(hours=5)
    function.targetDec = Angle(degrees=-20)
    function.ui.moveRaDecAbsolute.setEnabled(not canSlew)
    setTargetRaDec.return_value = canSlew
    function.checkRaDecInputs()
    setTargetRaDec.assert_called_once_with(function.targetRa, function.targetDec)
    assert function.ui.moveRaDecAbsolute.isEnabled() is canSlew


@pytest.mark.parametrize(
    "value, text, floatText, targetHours",
    [
        ("", "00:00:00", "0.0000", 0),
        ("12H", "12:00:00", "12.0000", 12),
        ("05H 30 00", "05:30:00", "5.5000", 5.5),
        ("90", "06:00:00", "6.0000", 6),
    ],
)
def test_setRA_showsValueAndChecksTarget(
    function, setTargetRaDec, value, text, floatText, targetHours
):
    function.ui.moveCoordinateRa.setText("01:00:00")
    function.targetRa = Angle(hours=1)
    with mock.patch.object(MWInputDialog, "getText", return_value=(value, True)) as dialog:
        function.setRA()
    dialog.assert_called_once_with(
        function.mainW,
        "Set telescope RA",
        "Format: <dd[H] mm ss.s> in hours or <[+]d.d> in degrees",
        "01:00:00",
    )
    assert function.ui.moveCoordinateRa.text() == text
    assert function.ui.moveCoordinateRaFloat.text() == floatText
    assert function.targetRa.hours == pytest.approx(targetHours)
    assert function.ui.moveRaDecAbsolute.isEnabled()
    setTargetRaDec.assert_called_once_with(function.targetRa, function.targetDec)


@pytest.mark.parametrize(
    "value, text, floatText, targetDegrees",
    [
        ("", "+00:00:00", "0.0000", 0),
        ("12", "+12:00:00", "12.0000", 12),
        ("-12.5", "-12:30:00", "-12.5000", -12.5),
        ("-00Deg 30 00", "-00:30:00", "-0.5000", -0.5),
        ("95", "+00:00:00", "0.0000", 0),
    ],
)
def test_setDEC_showsValueAndChecksTarget(
    function, setTargetRaDec, value, text, floatText, targetDegrees
):
    function.ui.moveCoordinateDec.setText("+01:00:00")
    with mock.patch.object(MWInputDialog, "getText", return_value=(value, True)) as dialog:
        function.setDEC()
    dialog.assert_called_once_with(
        function.mainW,
        "Set telescope DEC",
        "Format: <dd[Deg] mm ss.s> or <[+]d.d> in degrees",
        "+01:00:00",
    )
    assert function.ui.moveCoordinateDec.text() == text
    assert function.ui.moveCoordinateDecFloat.text() == floatText
    assert function.targetDec.degrees == pytest.approx(targetDegrees)
    assert function.ui.moveRaDecAbsolute.isEnabled()
    setTargetRaDec.assert_called_once_with(function.targetRa, function.targetDec)


@pytest.mark.parametrize("method, axis", [("setRA", "Ra"), ("setDEC", "Dec")])
def test_setRaDec_keepsValuesIfDialogIsCancelled(function, setTargetRaDec, method, axis):
    textField = getattr(function.ui, f"moveCoordinate{axis}")
    floatField = getattr(function.ui, f"moveCoordinate{axis}Float")
    targetField = "targetRa" if axis == "Ra" else "targetDec"
    oldTarget = getattr(function, targetField)
    textField.setText("old")
    floatField.setText("oldFloat")
    with mock.patch.object(MWInputDialog, "getText", return_value=("12", False)):
        getattr(function, method)()
    assert textField.text() == "old"
    assert floatField.text() == "oldFloat"
    assert getattr(function, targetField) is oldTarget
    setTargetRaDec.assert_not_called()
    assert not function.ui.moveRaDecAbsolute.isEnabled()


@pytest.mark.parametrize("axis, title", [("Ra", "RA"), ("Dec", "DEC")])
def test_setupSignals_clickOnRaDecFieldOpensItsDialog(function, axis, title):
    field = getattr(function.ui, f"moveCoordinate{axis}")
    with mock.patch.object(MWInputDialog, "getText", return_value=("", False)) as dialog:
        QTest.mouseClick(field, Qt.MouseButton.LeftButton)
    dialog.assert_called_once()
    assert dialog.call_args.args[1] == f"Set telescope {title}"


@pytest.mark.parametrize("canSlew", [True, False])
def test_checkAltAzInputs_enablesSlewOnlyForValidTarget(function, setTargetAltAz, canSlew):
    function.targetAlt = Angle(degrees=50)
    function.targetAz = Angle(degrees=200)
    function.ui.moveAltAzAbsolute.setEnabled(not canSlew)
    setTargetAltAz.return_value = canSlew
    function.checkAltAzInputs()
    setTargetAltAz.assert_called_once_with(function.targetAlt, function.targetAz)
    assert function.ui.moveAltAzAbsolute.isEnabled() is canSlew


@pytest.mark.parametrize("text, expected", [("50.5", 50.5), ("-3", -3), ("50h", 0), ("", 0)])
def test_setAlt_checksNewAltitudeWithActualAzimuth(function, setTargetAltAz, text, expected):
    function.targetAlt = Angle(degrees=10)
    function.targetAz = Angle(degrees=200)
    function.ui.moveCoordinateAlt.setText(text)
    function.setAlt()
    assert function.targetAlt.degrees == pytest.approx(expected)
    setTargetAltAz.assert_called_once_with(function.targetAlt, function.targetAz)
    assert function.targetAz.degrees == pytest.approx(200)


@pytest.mark.parametrize("text, expected", [("250.5", 250.5), ("50h", 0), ("", 0)])
def test_setAz_checksNewAzimuthWithActualAltitude(function, setTargetAltAz, text, expected):
    function.targetAlt = Angle(degrees=10)
    function.targetAz = Angle(degrees=200)
    function.ui.moveCoordinateAz.setText(text)
    function.setAz()
    assert function.targetAz.degrees == pytest.approx(expected)
    setTargetAltAz.assert_called_once_with(function.targetAlt, function.targetAz)
    assert function.targetAlt.degrees == pytest.approx(10)


def test_setupSignals_typedAltAzIsSlewedByButton(function, setTargetAltAz, slewAltAz):
    function.ui.moveCoordinateAlt.clear()
    function.ui.moveCoordinateAz.clear()
    QTest.keyClicks(function.ui.moveCoordinateAlt, "45")
    QTest.keyClicks(function.ui.moveCoordinateAz, "120")
    function.ui.moveAltAzAbsolute.click()
    slewAltAz.assert_called_once()
    alt, az = slewAltAz.call_args.args
    assert (alt.degrees, az.degrees) == pytest.approx((45, 120))


def test_setAlt_rejectedTargetCannotBeSlewed(function, setTargetAltAz, slewAltAz):
    setTargetAltAz.return_value = False
    function.ui.moveAltAzAbsolute.setEnabled(True)
    function.ui.moveCoordinateAlt.setText("-30")
    function.setAlt()
    function.ui.moveAltAzAbsolute.click()
    slewAltAz.assert_not_called()


def test_moveAltAzAbsolute_slewsToStoredTarget(function, slewAltAz):
    function.targetAlt = Angle(degrees=50)
    function.targetAz = Angle(degrees=200)
    function.moveAltAzAbsolute()
    slewAltAz.assert_called_once_with(function.targetAlt, function.targetAz)


@pytest.mark.parametrize("useButton", [True, False])
def test_moveRaDecAbsolute_slewsToStoredTarget(function, useButton):
    function.targetRa = Angle(hours=5)
    function.targetDec = Angle(degrees=-20)
    function.ui.moveRaDecAbsolute.setEnabled(True)
    with mock.patch.object(function.slewInterface, "slewTargetRaDec") as slew:
        if useButton:
            function.ui.moveRaDecAbsolute.click()
        else:
            function.moveRaDecAbsolute()
    slew.assert_called_once_with(function.targetRa, function.targetDec)
