# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import datetime
import pytest
from mw4.gui.mainWaddon.tabMount_Sett import MountSett
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget
from skyfield.api import Angle, wgs84
from unittest import mock

LOCATION_FIELDS = ("siteLatitude", "siteLongitude", "siteElevation")
MOUNT_FIELDS = (
    *MountSett.POINT_TEXT_FIELDS,
    *(name for name, _, _ in MountSett.SETTING_TEXT_FIELDS),
    *MountSett.OTHER_TEXT_FIELDS,
)

# method, clickable widget, setter of the mount, dialog title, label, label in error message
SWITCH_CASES = [
    (
        "setUnattendedFlip",
        "statusUnattendedFlip",
        "setUnattendedFlip",
        "Set Unattended Flip",
        "Unattended flip",
        "Unattended flip",
    ),
    (
        "setWebinterface",
        "statusWebInterface",
        "setWebInterface",
        "Set Web Interface",
        "Web Interface",
        "Web Interface",
    ),
    (
        "setDualAxisTracking",
        "statusDualAxisTracking",
        "setDualAxisTracking",
        "Set Dual Axis Tracking",
        "DualAxis tracking",
        "DualAxis tracking",
    ),
    ("setWOL", "statusWOL", "setWOL", "Set Wake On Lan", "Wake On Lan", "Wake On Lan"),
    ("setAPO", "statusAPO", "setAutoPower", "Set Auto Power On", "AutoPowerOn", "AutoPowerOn"),
    (
        "setRefraction",
        "statusRefraction",
        "setRefraction",
        "Set Refraction Correction",
        "Refraction corr",
        "Refraction correction",
    ),
]

# method, clickable widget, setter of the mount, attribute, dialog, dialog title, prompt, limits,
# label, label in error message
VALUE_CASES = [
    (
        "setMeridianLimitTrack",
        "meridianLimitTrack",
        "setMeridianLimitTrack",
        "meridianLimitTrack",
        "getInt",
        "Set Meridian Limit Track",
        "Value (1-30):",
        (1, 30),
        "Meridian Lim Track",
        "Meridian Limit Track",
    ),
    (
        "setMeridianLimitSlew",
        "meridianLimitSlew",
        "setMeridianLimitSlew",
        "meridianLimitSlew",
        "getInt",
        "Set Meridian Limit Slew",
        "Value (0-30):",
        (0, 30),
        "Meridian Lim Slew",
        "Meridian Limit Slew",
    ),
    (
        "setHorizonLimitHigh",
        "horizonLimitHigh",
        "setHorizonLimitHigh",
        "horizonLimitHigh",
        "getInt",
        "Set Horizon Limit High",
        "Value (0-90):",
        (0, 90),
        "Horizon Limit High",
        "Horizon Limit High",
    ),
    (
        "setHorizonLimitLow",
        "horizonLimitLow",
        "setHorizonLimitLow",
        "horizonLimitLow",
        "getInt",
        "Set Horizon Limit Low",
        "Value (-5 - 45):",
        (-5, 45),
        "Horizon Limit Low",
        "Horizon Limit Low",
    ),
    (
        "setSlewRate",
        "slewRate",
        "setSlewRate",
        "slewRate",
        "getInt",
        "Set Slew Rate",
        "Value (2...15):",
        (2, 15),
        "Slew Rate",
        "Slew Rate",
    ),
    (
        "setRefractionTemp",
        "refractionTemp",
        "setRefractionTemp",
        "refractionTemp",
        "getDouble",
        "Set Refraction Temperature",
        "Value (-40...75):",
        (-40, 75),
        "Refraction Temp",
        "Refraction Temp",
    ),
    (
        "setRefractionPress",
        "refractionPress",
        "setRefractionPress",
        "refractionPress",
        "getDouble",
        "Set Refraction Pressure",
        "Value (500...1300):",
        (500, 1300),
        "Refraction Press",
        "Refraction Press",
    ),
    (
        "setSettleTimeMount",
        "settleTimeMount",
        "setSettleTime",
        "settleTime",
        "getInt",
        "Set Settle Time",
        "Value (0-999):",
        (0, 999),
        "Settle Time",
        "Settle Time",
    ),
]


def makeMainW(makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    return mainW


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    window = MountSett(makeMainW(makeApp))
    yield window
    window.app.threadPool.waitForDone(10000)


@pytest.fixture(scope="module")
def initialState(function):
    mount = function.app.dReg.mount.instance
    mount.setting.staticRead = True
    mount.setting.slewRateMin = 2
    mount.setting.slewRateMax = 15
    conn = mount.mountTimeConn
    conn.connectionGeneration = conn.timeGeneration = conn.rttGeneration = 0
    return [(obj, dict(vars(obj))) for obj in (mount.setting, mount.obsSite, conn)]


@pytest.fixture(autouse=True)
def resetMountSett(function, initialState):
    for obj, state in initialState:
        vars(obj).clear()
        vars(obj).update(state)
    function.app.dReg.d["mount"].stat = False
    function.mountConnected = True
    function.pointReceived = True
    function.ui.coordsJ2000.setChecked(True)
    for name in (*MOUNT_FIELDS, *LOCATION_FIELDS):
        getattr(function.ui, name).setText("old")


@pytest.fixture
def obsSite(function):
    return function.app.dReg.mount.instance.obsSite


@pytest.fixture
def setting(function):
    return function.app.dReg.mount.instance.setting


@pytest.fixture
def messages(function):
    received = []

    def receive(prio, source, kind, text):
        received.append((prio, source, kind, text))

    function.msg.connect(receive)
    yield received
    function.msg.disconnect(receive)


def fieldTexts(function, names):
    return {name: getattr(function.ui, name).text() for name in names}


def activeTrackingButtons(function):
    names = function.TRACKING_BUTTONS
    return [name for name in names if getattr(function.ui, name).property("run") == "true"]


@pytest.mark.parametrize("mountIsUp, expected", [(True, "old"), (False, "")])
def test_init_clearsMountFieldsOnlyIfMountIsDown(function, makeApp, mountIsUp, expected):
    mainW = makeMainW(makeApp)
    mainW.app.dReg.mount.instance.mountIsUp = mountIsUp
    mainW.ui.RA.setText("old")
    window = MountSett(mainW)
    assert window.mountConnected is mountIsUp
    assert not window.pointReceived
    assert mainW.ui.RA.text() == expected
    assert mainW.ui.siteLatitude.text() == "20N 00 00"
    assert mainW.ui.siteLongitude.text() == "010E 00 00"
    assert mainW.ui.siteElevation.text() == "500.0"


@pytest.mark.parametrize(
    "signalName, value, connected",
    [
        ("mountIsUp", True, True),
        ("mountIsUp", False, False),
        ("deviceConnected", "mount", True),
        ("deviceDisconnected", "mount", False),
    ],
)
def test_init_mountSignalsSwitchConnectionState(function, signalName, value, connected):
    function.mountConnected = not connected
    getattr(function.app.dReg.mount.signals, signalName).emit(value)
    assert function.mountConnected is connected
    assert function.ui.RA.text() == ("old" if connected else "")


def test_init_mountDataSignalsUpdateGui(function, obsSite, setting):
    obsSite.pierside = "W"
    setting.slewRate = 12
    signals = function.app.dReg.mount.signals
    signals.pointDone.emit(obsSite)
    signals.settingDone.emit(setting)
    signals.locationDone.emit(obsSite)
    assert function.ui.pierside.text() == "WEST"
    assert function.ui.slewRate.text() == "12"
    assert function.ui.siteLatitude.text() == "20N 00 00"


def test_init_secondTickUpdatesTimeDiff(function):
    function.app.dReg.mount.instance.mountTimeConn.timeDiff = 0.003
    function.app.timeMgr.update1s.emit()
    assert function.ui.timeDeltaPC2Mount.text() == "   3"


def test_onMountDisconnected_clearsDisplaysAndPreservesLocation(function):
    function.ui.UTCExpire.setProperty("color", "red")
    function.ui.timeDeltaPC2Mount.setProperty("color", "red")
    for name in function.TRACKING_BUTTONS:
        getattr(function.ui, name).setProperty("run", "true")
    for name in ("tracking", "park", "stop"):
        getattr(function.ui, name).setProperty("run", True)

    function.onMountDisconnected("mount")

    assert not function.mountConnected
    assert not function.pointReceived
    assert fieldTexts(function, MOUNT_FIELDS) == dict.fromkeys(MOUNT_FIELDS, "")
    assert fieldTexts(function, LOCATION_FIELDS) == dict.fromkeys(LOCATION_FIELDS, "old")
    assert function.ui.UTCExpire.property("color") == ""
    assert function.ui.timeDeltaPC2Mount.property("color") == ""
    for name in function.TRACKING_BUTTONS:
        assert getattr(function.ui, name).property("run") == "false"
    for name in ("tracking", "park", "stop"):
        assert getattr(function.ui, name).property("run") is False


def test_updateMethods_changeNothingIfMountIsNotConnected(function, obsSite, setting):
    function.mountConnected = False
    function.pointReceived = False
    function.updatePointGUI(obsSite)
    function.updateSettingGUI(setting)
    assert not function.pointReceived
    function.pointReceived = True
    function.showTimeDiff()
    assert fieldTexts(function, MOUNT_FIELDS) == dict.fromkeys(MOUNT_FIELDS, "old")


def test_onMountStatus_reconnectWaitsForFreshTimeAndPointing(function, obsSite):
    conn = function.app.dReg.mount.instance.mountTimeConn
    conn.timeDiff = 0.02
    conn.rtt = 0.01
    obsSite.timeJD = obsSite.ts.utc(2022, 1, 1, 12, 34, 56)
    fields = ("timeUTC", "timeDeltaPC2Mount", "rtt")
    function.onMountStatus(False)
    conn.connectionGeneration = 1
    function.onMountStatus(True)
    function.showTimeDiff()
    assert fieldTexts(function, fields) == dict.fromkeys(fields, "")

    conn.timeGeneration = 1
    conn.rttGeneration = 1
    function.updatePointGUI(obsSite)
    function.showTimeDiff()
    assert fieldTexts(function, fields) == {
        "timeUTC": "12:34:56",
        "timeDeltaPC2Mount": "  20",
        "rtt": "10.0",
    }


@pytest.mark.parametrize("useSignal", [True, False])
@pytest.mark.parametrize(
    "isHW2012, isHW2024", [(True, False), (False, True), (True, True), (False, False)]
)
def test_setWOLorAPO_offersOnlySupportedFunctions(function, useSignal, isHW2012, isHW2024):
    firmware = mock.Mock()
    firmware.isHW2012.return_value = isHW2012
    firmware.isHW2024.return_value = isHW2024
    if useSignal:
        function.app.dReg.mount.signals.firmwareDone.emit(firmware)
    else:
        function.setWOLorAPO(firmware)
    for name, supported in (("statusWOL", isHW2012), ("statusAPO", isHW2024)):
        for widget in (getattr(function.ui, name), getattr(function.ui, f"label_{name}")):
            assert widget.isEnabledTo(function.mainW) is supported
            assert widget.isHidden() is not supported


def test_updatePointGUI_showsJNowValues(function, obsSite):
    function.ui.coordsJNow.setChecked(True)
    function.pointReceived = False
    obsSite.raJNow = Angle(hours=3.5)
    obsSite.decJNow = Angle(degrees=-12.5)
    obsSite.haJNow = Angle(hours=1.25)
    obsSite.Alt = Angle(degrees=45)
    obsSite.Az = Angle(degrees=120)
    obsSite.timeSidereal = Angle(hours=12)
    obsSite.pierside = "E"
    function.updatePointGUI(obsSite)
    assert function.pointReceived
    assert fieldTexts(function, function.POINT_TEXT_FIELDS) == {
        "RA": "03:30:00",
        "RAfloat": "3.50000",
        "DEC": "-12:30:00",
        "DECfloat": "-12.50000",
        "HA": "01:15:00",
        "HAfloat": "1.25000",
        "ALT": "45.00",
        "AZ": "120.00",
        "pierside": "EAST",
        "timeSidereal": "12:00:00",
    }


# precession over 22 years from 2000 to 2022, 45 h is the same direction as 21 h
@pytest.mark.parametrize(
    "ra, dec, raText, decText", [(0, 0, "23:58", "-00:07"), (45, 45, "20:59", "+44:54")]
)
def test_updatePointGUI_convertsToJ2000(function, obsSite, ra, dec, raText, decText):
    obsSite.raJNow = Angle(hours=ra)
    obsSite.decJNow = Angle(degrees=dec)
    function.updatePointGUI(obsSite)
    assert function.ui.RA.text()[:-3] == raText
    assert function.ui.DEC.text()[:-3] == decText


@pytest.mark.parametrize(
    "missing, raText, decText",
    [
        ("raJNow", "", "+45:00:00"),
        ("decJNow", "03:00:00", ""),
        ("timeJD", "03:00:00", "+45:00:00"),
    ],
)
def test_updatePointGUI_skipsJ2000IfDataIsMissing(function, obsSite, missing, raText, decText):
    obsSite.raJNow = Angle(hours=3)
    obsSite.decJNow = Angle(degrees=45)
    setattr(obsSite, missing, None)
    function.updatePointGUI(obsSite)
    assert function.ui.RA.text() == raText
    assert function.ui.DEC.text() == decText


@pytest.mark.parametrize(
    "attribute, value, uiName, text",
    [
        ("pierside", "W", "pierside", "WEST"),
        ("pierside", None, "pierside", ""),
        ("timeSidereal", None, "timeSidereal", ""),
    ],
)
def test_updatePointGUI_showsPiersideAndMissingValues(
    function, obsSite, attribute, value, uiName, text
):
    setattr(obsSite, attribute, value)
    function.updatePointGUI(obsSite)
    assert getattr(function.ui, uiName).text() == text


@pytest.mark.parametrize("days, color", [(-1000, "red"), (-1, "red"), (15, "yellow"), (40, "")])
def test_updateSettingGUI_marksUTCExpireByRemainingTime(function, setting, days, color):
    day = datetime.datetime.now(datetime.UTC).date() + datetime.timedelta(days=days)
    setting.UTCExpire = day.strftime("%Y-%m-%d")
    function.ui.UTCExpire.setProperty("color", "other")
    function.updateSettingGUI(setting)
    assert function.ui.UTCExpire.text() == day.strftime("%Y-%m-%d")
    assert function.ui.UTCExpire.property("color") == color


def test_updateExpireGui_clearsTextWithoutDate(function):
    function.updateExpireGui(None)
    assert function.ui.UTCExpire.text() == ""


@pytest.mark.parametrize(
    "attribute, value, uiName, text",
    [
        ("statusUnattendedFlip", True, "statusUnattendedFlip", "ON"),
        ("statusUnattendedFlip", False, "statusUnattendedFlip", "OFF"),
        ("statusDualAxisTracking", True, "statusDualAxisTracking", "ON"),
        ("statusDualAxisTracking", False, "statusDualAxisTracking", "OFF"),
        ("statusRefraction", True, "statusRefraction", "ON"),
        ("statusRefraction", False, "statusRefraction", "OFF"),
        ("wakeOnLan", "ON", "statusWOL", "ON"),
        ("wakeOnLan", "OFF", "statusWOL", "OFF"),
        ("wakeOnLan", None, "statusWOL", ""),
        ("autoPowerOn", "ON", "statusAPO", "ON"),
        ("slewRate", 15, "slewRate", "15"),
        ("slewRate", 5, "slewRate", " 5"),
        ("slewRate", None, "slewRate", ""),
        ("timeToFlip", 15, "timeToFlip", " 15"),
        ("timeToFlip", None, "timeToFlip", ""),
        ("refractionTemp", 15, "refractionTemp", "+15.0"),
        ("refractionTemp", -5.5, "refractionTemp1", "-5.5"),
        ("refractionPress", 1050.0, "refractionPress", "1050.0"),
        ("refractionPress", 950.5, "refractionPress1", " 950.5"),
        ("meridianLimitTrack", 15, "meridianLimitTrack", " 15"),
        ("meridianLimitTrack", None, "meridianLimitTrack", ""),
        ("meridianLimitSlew", 15, "meridianLimitSlew", " 15"),
        ("horizonLimitLow", 0, "horizonLimitLow", "  0"),
        ("horizonLimitLow", -5, "horizonLimitLow", " -5"),
        ("horizonLimitHigh", 50, "horizonLimitHigh", " 50"),
        ("settleTime", 7, "settleTimeMount", "  7"),
        ("gpsSynced", 0, "statusGPSSynced", "OFF"),
        ("gpsSynced", 1, "statusGPSSynced", "ON"),
        ("gpsSynced", 2, "statusGPSSynced", "PPS"),
        ("webInterfaceStat", True, "statusWebInterface", "ON"),
        ("webInterfaceStat", False, "statusWebInterface", "OFF"),
        ("webInterfaceStat", None, "statusWebInterface", "OFF"),
        ("typeConnection", 0, "mountTypeConnection", "RS-232"),
        ("typeConnection", 1, "mountTypeConnection", "GPS/RS-232"),
        ("typeConnection", 2, "mountTypeConnection", "LAN"),
        ("typeConnection", 3, "mountTypeConnection", "WiFi"),
        ("typeConnection", None, "mountTypeConnection", ""),
    ],
)
def test_updateSettingGUI_showsMountSetting(function, setting, attribute, value, uiName, text):
    setattr(setting, attribute, value)
    function.updateSettingGUI(setting)
    assert getattr(function.ui, uiName).text() == text


@pytest.mark.parametrize("value, text", [(40, " 40"), (-12, "-12")])
def test_updateSettingGUI_showsTimeToMeridian(function, setting, value, text):
    with mock.patch.object(setting, "timeToMeridian", return_value=value):
        function.updateSettingGUI(setting)
    assert function.ui.timeToMeridian.text() == text


def test_updateSettingGUI_hidesStaticValuesUntilRead(function, setting):
    setting.wakeOnLan = "ON"
    setting.typeConnection = 2
    setting.staticRead = False
    function.updateSettingGUI(setting)
    assert function.ui.statusWOL.text() == ""
    assert function.ui.mountTypeConnection.text() == ""


@pytest.mark.parametrize(
    "status, activeRate, expected",
    [
        (1, "checkRateLunar", ["setLunarTracking"]),
        (1, "checkRateSidereal", ["setSiderealTracking"]),
        (1, "checkRateSolar", ["setSolarTracking"]),
        (10, "checkRateSolar", ["followSat"]),
        (None, "checkRateSolar", []),
    ],
)
def test_updateSettingGUI_marksActiveTrackingMode(
    function, obsSite, setting, status, activeRate, expected
):
    obsSite.status = status
    for name in function.TRACKING_BUTTONS:
        getattr(function.ui, name).setProperty("run", "true")
    with mock.patch.object(setting, activeRate, return_value=True):
        function.updateSettingGUI(setting)
    assert activeTrackingButtons(function) == expected


def test_updateTrackingGui_keepsButtonsForUnknownRate(function, obsSite, setting):
    obsSite.status = 0
    for name in function.TRACKING_BUTTONS:
        state = "true" if name == "setLunarTracking" else "false"
        getattr(function.ui, name).setProperty("run", state)
    function.updateTrackingGui(setting)
    assert activeTrackingButtons(function) == ["setLunarTracking"]


@pytest.mark.parametrize(
    "lat, lon, latText, lonText",
    [(49, 11, "49N 00 00", "011E 00 00"), (-33.5, -70.25, "33S 30 00", "070W 15 00")],
)
def test_updateLocGUI_showsLocation(function, obsSite, lat, lon, latText, lonText):
    obsSite.location = wgs84.latlon(latitude_degrees=lat, longitude_degrees=lon, elevation_m=500)
    function.updateLocGUI(obsSite)
    assert function.ui.siteLatitude.text() == latText
    assert function.ui.siteLongitude.text() == lonText
    assert function.ui.siteElevation.text() == "500.0"


@pytest.mark.parametrize("obs", [None, mock.Mock(location=None)])
def test_updateLocGUI_keepsFieldsWithoutLocation(function, obs):
    function.updateLocGUI(obs)
    assert fieldTexts(function, LOCATION_FIELDS) == dict.fromkeys(LOCATION_FIELDS, "old")


@pytest.mark.parametrize(
    "values, expected, text",
    [
        ({}, (2, 1, 3), "[2.00 deg, 1.00 deg,  3.0 m]"),
        ({"lat": Angle(degrees=-10)}, (-10, 1, 3), "[-10.00 deg, 1.00 deg,  3.0 m]"),
        (
            {"lat": Angle(degrees=10), "lon": Angle(degrees=-20), "elev": 500},
            (10, -20, 500),
            "[10.00 deg, -20.00 deg, 500.0 m]",
        ),
    ],
)
def test_setLocationValues_sendsLocationToConnectedMount(
    function, obsSite, messages, values, expected, text
):
    location = wgs84.latlon(latitude_degrees=2, longitude_degrees=1, elevation_m=3)
    obsSite.location = location
    function.app.dReg.d["mount"].stat = True
    with (
        mock.patch.object(obsSite, "setLocation") as setLocation,
        mock.patch.object(function.app.dReg.mount.instance, "getLocation") as getLocation,
    ):
        function.setLocationValues(**values)
    setLocation.assert_called_once()
    topo = setLocation.call_args.args[0]
    sent = (topo.latitude.degrees, topo.longitude.degrees, topo.elevation.m)
    assert sent == pytest.approx(expected)
    getLocation.assert_called_once_with()
    assert obsSite.location is location
    assert messages == [(0, "Mount", "Setting", f"Location set to:     {text}")]


def test_setLocationValues_reportsRejectedLocation(function, obsSite, messages):
    function.app.dReg.d["mount"].stat = True
    with mock.patch.object(obsSite, "setLocation", return_value=False) as setLocation:
        function.setLocationValues(lat=Angle(degrees=10), lon=Angle(degrees=-20), elev=500)
    setLocation.assert_called_once()
    assert messages == [(2, "Mount", "Setting", "Location could not be set")]


def test_setLocationValues_storesLocationLocallyIfMountIsNotConnected(function, obsSite, messages):
    obsSite.location = wgs84.latlon(latitude_degrees=2, longitude_degrees=1, elevation_m=3)
    received = []

    def receive(obs):
        received.append(obs)

    locationDone = function.app.dReg.mount.signals.locationDone
    locationDone.connect(receive)
    try:
        with (
            mock.patch.object(obsSite, "setLocation") as setLocation,
            mock.patch.object(function.app.dReg.mount.instance, "getLocation") as getLocation,
        ):
            function.setLocationValues(lat=Angle(degrees=10), lon=Angle(degrees=-20), elev=500)
    finally:
        locationDone.disconnect(receive)
    setLocation.assert_not_called()
    getLocation.assert_not_called()
    assert obsSite.location.latitude.degrees == pytest.approx(10)
    assert obsSite.location.longitude.degrees == pytest.approx(-20)
    assert obsSite.location.elevation.m == pytest.approx(500)
    assert received == [obsSite]
    assert fieldTexts(function, LOCATION_FIELDS) == {
        "siteLatitude": "10N 00 00",
        "siteLongitude": "020W 00 00",
        "siteElevation": "500.0",
    }
    text = "Location set to:     [10.00 deg, -20.00 deg, 500.0 m]"
    assert messages == [(0, "Mount", "Setting", text)]


@pytest.mark.parametrize(
    "method, uiName, title, prompt, argument, value, expected",
    [
        (
            "setLongitude",
            "siteLongitude",
            "Set Site Longitude",
            "Format: <dd[EW] mm ss.s> or <[+-]d.d>, East is positive",
            "lon",
            value,
            expected,
        )
        for value, expected in [
            ("011E 40 40", 11 + 40 / 60 + 40 / 3600),
            ("011W 30 00", -11.5),
            ("-11.5", -11.5),
        ]
    ]
    + [
        (
            "setLatitude",
            "siteLatitude",
            "Set Site Latitude",
            "Format: <dd[SN] mm ss.s> or <[+-]d.d>",
            "lat",
            value,
            expected,
        )
        for value, expected in [("48N 30 00", 48.5), ("48S 30 00", -48.5), ("-48.5", -48.5)]
    ],
)
def test_setLatitudeLongitude_appliesDialogValue(
    function, method, uiName, title, prompt, argument, value, expected
):
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=(value, True)) as dialog,
        mock.patch.object(function, "setLocationValues") as setValues,
    ):
        QTest.mouseClick(getattr(function.ui, uiName), Qt.MouseButton.LeftButton)
        getattr(function, method)()
    assert dialog.mock_calls == [mock.call(function.mainW, title, prompt, "old")] * 2
    assert setValues.call_count == 2
    for call in setValues.call_args_list:
        assert call.args == ()
        assert list(call.kwargs) == [argument]
        assert call.kwargs[argument].degrees == pytest.approx(expected)


@pytest.mark.parametrize("method", ["setLongitude", "setLatitude"])
def test_setLatitudeLongitude_changesNothingIfDialogIsCancelled(function, method):
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=("11.5", False)),
        mock.patch.object(function, "setLocationValues") as setValues,
    ):
        getattr(function, method)()
    setValues.assert_not_called()


def test_setElevation_appliesDialogValue(function, obsSite):
    obsSite.location = wgs84.latlon(latitude_degrees=2, longitude_degrees=1, elevation_m=3)
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10.0, True)) as dialog,
        mock.patch.object(function, "setLocationValues") as setValues,
    ):
        assert function.setElevation() is True
    dialog.assert_called_once_with(
        function.mainW, "Set Site Elevation", "Format: d.d", pytest.approx(3), 0, 8000, 1
    )
    setValues.assert_called_once_with(elev=10.0)


def test_setElevation_changesNothingIfDialogIsCancelled(function):
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10.0, False)),
        mock.patch.object(function, "setLocationValues") as setValues,
    ):
        assert function.setElevation() is False
    setValues.assert_not_called()


def test_init_clickOnElevationSetsElevation(function):
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10.0, True)),
        mock.patch.object(function, "setLocationValues") as setValues,
    ):
        QTest.mouseClick(function.ui.siteElevation, Qt.MouseButton.LeftButton)
    setValues.assert_called_once_with(elev=10.0)


@pytest.mark.parametrize("success", [True, False])
@pytest.mark.parametrize("value, state", [("ON", True), ("OFF", False)])
@pytest.mark.parametrize("method, uiName, setter, title, label, errorLabel", SWITCH_CASES)
def test_setSwitch_sendsStateAndReportsResult(
    function,
    setting,
    messages,
    method,
    uiName,
    setter,
    title,
    label,
    errorLabel,
    value,
    state,
    success,
):
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=(value, True)) as dialog,
        mock.patch.object(setting, setter, return_value=success) as setState,
    ):
        assert getattr(function, method)() is success
    dialog.assert_called_once()
    assert dialog.call_args.args[:4] == (
        function.mainW,
        title,
        "Value: On / Off",
        ["ON", "OFF"],
    )
    setState.assert_called_once_with(state)
    if success:
        assert messages == [(0, "Mount", "Setting", f"{label}: [{value}]")]
    else:
        assert messages == [(2, "Mount", "Setting", f"{errorLabel} cannot be set")]


@pytest.mark.parametrize("method, uiName, setter, title, label, errorLabel", SWITCH_CASES)
def test_setSwitch_changesNothingIfDialogIsCancelled(
    function, setting, messages, method, uiName, setter, title, label, errorLabel
):
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)),
        mock.patch.object(setting, setter) as setState,
    ):
        assert getattr(function, method)() is False
    setState.assert_not_called()
    assert messages == []


@pytest.mark.parametrize("method, attribute", [("setWOL", "wakeOnLan"), ("setAPO", "autoPowerOn")])
@pytest.mark.parametrize("state, index", [("ON", 0), ("OFF", 1), ("0", 1)])
def test_setSwitch_preselectsActualState(function, setting, method, attribute, state, index):
    setattr(setting, attribute, state)
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)) as dialog:
        getattr(function, method)()
    assert dialog.call_args.args[4] == index


@pytest.mark.parametrize("success", [True, False])
@pytest.mark.parametrize(
    "method, uiName, setter, attribute, dialogName, title, prompt, limits, label, errorLabel",
    VALUE_CASES,
)
def test_setValue_sendsValueAndReportsResult(
    function,
    setting,
    messages,
    method,
    uiName,
    setter,
    attribute,
    dialogName,
    title,
    prompt,
    limits,
    label,
    errorLabel,
    success,
):
    setattr(setting, attribute, 11)
    with (
        mock.patch.object(MWInputDialog, dialogName, return_value=(12, True)) as dialog,
        mock.patch.object(setting, setter, return_value=success) as setValue,
    ):
        assert getattr(function, method)() is success
    dialog.assert_called_once_with(function.mainW, title, prompt, 11, *limits, 1)
    setValue.assert_called_once_with(12)
    if success:
        assert messages == [(0, "Mount", "Setting", f"{label}: [12]")]
    else:
        assert messages == [(2, "Mount", "Setting", f"{errorLabel} cannot be set")]


@pytest.mark.parametrize(
    "method, setter, dialogName", [(case[0], case[2], case[4]) for case in VALUE_CASES]
)
def test_setValue_changesNothingIfDialogIsCancelled(
    function, setting, messages, method, setter, dialogName
):
    with (
        mock.patch.object(MWInputDialog, dialogName, return_value=(12, False)),
        mock.patch.object(setting, setter) as setValue,
    ):
        assert getattr(function, method)() is False
    setValue.assert_not_called()
    assert messages == []


@pytest.mark.parametrize(
    "uiName, setter, dialogName, value, expected",
    [(case[1], case[2], "getItem", "ON", True) for case in SWITCH_CASES]
    + [(case[1], case[2], case[4], 12, 12) for case in VALUE_CASES],
)
def test_init_clickOnFieldChangesItsSetting(
    function, setting, uiName, setter, dialogName, value, expected
):
    widget = getattr(function.ui, uiName)
    widget.setEnabled(True)
    with (
        mock.patch.object(MWInputDialog, dialogName, return_value=(value, True)),
        mock.patch.object(setting, setter, return_value=True) as setValue,
    ):
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    setValue.assert_called_once_with(expected)


@pytest.mark.parametrize(
    "timeDiff, text, color",
    [
        (0, "   0", ""),
        (0.003, "   3", ""),
        (-0.003, "  -3", ""),
        (0.1, " 100", "yellow"),
        (0.3, " 300", "yellow"),
        (-0.3, "-300", "yellow"),
        (0.5, " 500", "red"),
        (0.6, " 600", "red"),
        (-0.6, "-600", "red"),
    ],
)
def test_showTimeDiff_showsAndMarksDeviation(function, timeDiff, text, color):
    conn = function.app.dReg.mount.instance.mountTimeConn
    conn.timeDiff = timeDiff
    conn.rtt = 0.01
    function.ui.timeDeltaPC2Mount.setProperty("color", "other")
    function.showTimeDiff()
    assert function.ui.timeDeltaPC2Mount.text() == text
    assert function.ui.timeDeltaPC2Mount.property("color") == color
    assert function.ui.rtt.text() == "10.0"


@pytest.mark.parametrize(
    "outdated, uiName", [("timeGeneration", "timeDeltaPC2Mount"), ("rttGeneration", "rtt")]
)
def test_showTimeDiff_ignoresValuesOfOldConnection(function, outdated, uiName):
    fields = ("timeDeltaPC2Mount", "rtt")
    setattr(function.app.dReg.mount.instance.mountTimeConn, outdated, -1)
    function.showTimeDiff()
    unchanged = [name for name in fields if getattr(function.ui, name).text() == "old"]
    assert unchanged == [uiName]


def test_showTimeDiff_showsNoMountTimeBeforeFirstPointing(function):
    function.pointReceived = False
    function.showTimeDiff()
    assert function.ui.timeUTC.text() == "old"
