# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import datetime
import pytest
from mw4.gui.mainWaddon.tabMount_Sett import MountSett
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtWidgets import QWidget
from skyfield.api import Angle, wgs84
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.app.dReg.mount.instance.workerCycleClock = None

    mount_time_mock = mock.MagicMock()

    def get_timeDiff():
        return mainW.app.dReg.mount.instance.obsSite.timeDiff

    def get_rtt():
        return 0.01

    type(mount_time_mock).timeDiff = mock.PropertyMock(side_effect=get_timeDiff)
    type(mount_time_mock).rtt = mock.PropertyMock(side_effect=get_rtt)
    mount_time_mock.connectionGeneration = 0
    mount_time_mock.timeGeneration = 0
    mount_time_mock.rttGeneration = 0
    mainW.app.dReg.mount.instance.mountTimeConn = mount_time_mock
    mainW.app.dReg.mount.instance.setting.staticRead = True

    window = MountSett(mainW)
    window.mountConnected = True
    window.pointReceived = True
    yield window
    mainW.app.threadPool.waitForDone(10000)


def test_setWOLorAPO_1(function):
    function.setWOLorAPO(function.app.mount.firmware)


def test_updatePointGui_alt(function):
    obs = function.mainW.app.mount.obsSite
    obs.raJNow = Angle(hours=0)
    obs.decJNow = Angle(degrees=0)
    obs.Alt = Angle(degrees=45)
    obs.Az = Angle(degrees=45)
    function.updatePointGUI(obs)
    assert function.ui.ALT.text() == "45.00"


def test_updatePointGui_az(function):
    obs = function.mainW.app.mount.obsSite
    obs.raJNow = Angle(hours=0)
    obs.decJNow = Angle(degrees=0)
    obs.Alt = Angle(degrees=45)
    obs.Az = Angle(degrees=45)
    function.updatePointGUI(obs)
    assert function.ui.AZ.text() == "45.00"


def test_updatePointGui_ra(function):
    function.ui.coordsJ2000.setChecked(True)
    obs = function.mainW.app.mount.obsSite
    obs.raJNow = Angle(hours=0)
    obs.decJNow = Angle(degrees=0)
    function.updatePointGUI(obs)
    assert function.ui.RA.text()[:5] == "23:58"


def test_updatePointGui_dec_1(function):
    function.ui.coordsJ2000.setChecked(True)
    obs = function.mainW.app.mount.obsSite
    obs.raJNow = Angle(hours=0)
    obs.decJNow = Angle(degrees=0)
    function.updatePointGUI(obs)
    assert function.ui.DEC.text()[:-3] == "-00:07"


def test_updatePointGui_dec_2(function):
    function.app.mount.obsSite.decJNow = None
    obs = function.mainW.app.mount.obsSite
    obs.raJNow = Angle(hours=0)
    obs.decJNow = None
    function.updatePointGUI(obs)
    assert function.ui.DEC.text() == ""


def test_updatePointGui_pierside(function):
    obs = function.mainW.app.mount.obsSite
    obs.pierside = "W"
    function.updatePointGUI(obs)
    assert function.ui.pierside.text() == "WEST"


def test_updatePointGui_ha_2(function):
    obs = function.mainW.app.mount.obsSite
    obs.timeSidereal = Angle(hours=12)
    obs.raJNow = Angle(hours=0)
    function.updatePointGUI(obs)


def test_updatePointGUI_sidereal_1(function):
    obs = function.mainW.app.mount.obsSite
    obs.timeSidereal = Angle(hours=12)
    obs.raJNow = Angle(hours=0)
    function.updatePointGUI(obs)
    assert function.ui.timeSidereal.text() == "12:00:00"


def test_updatePointGUI_sidereal_2(function):
    obs = function.mainW.app.mount.obsSite
    obs.timeSidereal = None
    function.updatePointGUI(obs)
    assert function.ui.timeSidereal.text() == ""


def test_updateSetting_slewRate(function):
    sett = function.app.mount.setting
    sett.slewRate = 15
    function.updateSettingGUI(sett)
    assert function.ui.slewRate.text() == "15"


def test_updateSetting_timeToFlip(function):
    sett = function.app.mount.setting
    sett.timeToFlip = 15
    function.updateSettingGUI(sett)
    assert function.ui.timeToFlip.text() == " 15"


def test_updateSettingGUI_UTCExpire(function):
    sett = function.app.mount.setting
    sett.UTCExpire = "2020-10-05"
    function.updateSettingGUI(sett)
    assert function.ui.UTCExpire.text() == "2020-10-05"


def test_updateSettingGUI_UTCExpire_1(function):
    sett = function.app.mount.setting
    sett.UTCExpire = "2016-10-05"
    function.updateSettingGUI(sett)
    assert function.ui.UTCExpire.text() == "2016-10-05"


def test_updateSettingGUI_UTCExpire_2(function):
    tomorrow = datetime.datetime.now(datetime.UTC).date() + datetime.timedelta(days=15)
    value = tomorrow.strftime("%Y-%m-%d")
    sett = function.app.mount.setting
    sett.UTCExpire = value
    function.updateSettingGUI(sett)
    assert value == function.ui.UTCExpire.text()


def test_updateSettingGUI_UTCExpire_3(function):
    tomorrow = datetime.datetime.now(datetime.UTC).date() + datetime.timedelta(days=40)
    value = tomorrow.strftime("%Y-%m-%d")
    sett = function.app.mount.setting
    sett.UTCExpire = value
    function.updateSettingGUI(sett)
    assert value == function.ui.UTCExpire.text()


def test_updateSettingGUI_statusUnattendedFlip(function):
    value = True
    sett = function.app.mount.setting
    sett.statusUnattendedFlip = value
    function.updateSettingGUI(sett)
    assert function.ui.statusUnattendedFlip.text() == "ON"


def test_updateSettingGUI_statusDualAxisTracking(function):
    value = True
    sett = function.app.mount.setting
    sett.statusDualAxisTracking = value
    function.updateSettingGUI(sett)
    assert function.ui.statusDualAxisTracking.text() == "ON"


def test_updateSettingGUI_statusRefraction(function):
    value = True
    sett = function.app.mount.setting
    sett.statusRefraction = value
    function.updateSettingGUI(sett)
    assert function.ui.statusRefraction.text() == "ON"


def test_updateSettingGUI_1(function):
    sett = function.app.mount.setting
    sett.gpsSynced = 1
    function.updateSettingGUI(sett)
    assert function.ui.statusGPSSynced.text() == "ON"


def test_updateSettingGUI_2(function):
    sett = function.app.mount.setting
    sett.gpsSynced = 0
    function.updateSettingGUI(sett)
    assert function.ui.statusGPSSynced.text() == "OFF"


def test_updateSettingGUI_3(function):
    sett = function.app.mount.setting
    sett.gpsSynced = 2
    function.updateSettingGUI(sett)
    assert function.ui.statusGPSSynced.text() == "PPS"


def test_updateSettingGUI_4(function):
    sett = function.app.mount.setting
    sett.typeConnection = None
    sett.wakeOnLan = "On"
    function.updateSettingGUI(sett)


def test_updateSettingGUI_5(function):
    sett = function.app.mount.setting
    sett.typeConnection = 1
    sett.wakeOnLan = None
    function.updateSettingGUI(sett)


def test_updateSettingGUI_6(function):
    sett = function.app.mount.setting
    sett.typeConnection = 1
    sett.wakeOnLan = "OFF"
    function.updateSettingGUI(sett)


def test_updateSettingGUI_7(function):
    sett = function.app.mount.setting
    sett.webInterfaceStat = False
    function.updateSettingGUI(sett)


def test_updateSettingGUI_8(function):
    sett = function.app.mount.setting
    sett.webInterfaceStat = True
    function.updateSettingGUI(sett)


def test_updateSettingGUI_9(function):
    sett = function.app.mount.setting
    sett.webInterfaceStat = None
    function.updateSettingGUI(sett)


def test_updateSettingGUI_10(function):
    sett = function.app.mount.setting
    function.app.mount.obsSite.status = 1
    with mock.patch.object(sett, "checkRateLunar", return_value=True):
        function.updateSettingGUI(sett)


def test_updateSettingGUI_11(function):
    sett = function.app.mount.setting
    function.app.mount.obsSite.status = 1
    with mock.patch.object(sett, "checkRateSidereal", return_value=True):
        function.updateSettingGUI(sett)


def test_updateSettingGUI_12(function):
    sett = function.app.mount.setting
    function.app.mount.obsSite.status = 1
    with mock.patch.object(sett, "checkRateSolar", return_value=True):
        function.updateSettingGUI(sett)


def test_updateSettingGUI_13(function):
    sett = function.app.mount.setting
    function.app.mount.obsSite.status = 10
    with mock.patch.object(sett, "checkRateSolar", return_value=True):
        function.updateSettingGUI(sett)


def test_updateSettingGUI_14(function):
    sett = function.app.mount.setting
    function.app.mount.obsSite.status = None
    with mock.patch.object(sett, "checkRateSolar", return_value=True):
        function.updateSettingGUI(sett)


def test_updateSetting_slewRate_1(function):
    sett = function.app.mount.setting
    value = 5
    sett.slewRate = value
    function.updateSettingGUI(sett)
    assert function.ui.slewRate.text() == " 5"
    value = None
    sett.slewRate = value
    function.updateSettingGUI(sett)
    assert function.ui.slewRate.text() == ""


def test_updateSetting_timeToFlip_1(function):
    sett = function.app.mount.setting
    value = 5
    sett.timeToFlip = value
    function.updateSettingGUI(sett)
    assert function.ui.timeToFlip.text() == "  5"
    value = None
    sett.timeToFlip = value
    function.updateSettingGUI(sett)
    assert function.ui.timeToFlip.text() == ""


def test_updateSetting_timeToMeridian_1(function):
    sett = function.app.mount.setting
    sett.timeToFlip = 5
    sett.meridianLimitTrack = 0
    function.updateSettingGUI(sett)


def test_updateSetting_timeToMeridian_2(function):
    sett = function.app.mount.setting
    sett.timeToFlip = None
    sett.meridianLimitTrack = None
    function.updateSettingGUI(sett)


def test_updateSetting_refractionTemp(function):
    sett = function.app.mount.setting
    sett.refractionTemp = 15
    function.updateSettingGUI(sett)
    assert function.ui.refractionTemp.text() == "+15.0"
    assert function.ui.refractionTemp1.text() == "+15.0"


def test_updateSetting_refractionPress(function):
    sett = function.app.mount.setting
    sett.refractionPress = 1050.0
    function.updateSettingGUI(sett)
    assert str(1050.0) == function.ui.refractionPress.text()
    assert str(1050.0) == function.ui.refractionPress1.text()


def test_updateSetting_meridianLimitTrack_1(function):
    sett = function.app.mount.setting
    sett.meridianLimitTrack = 15
    function.updateSettingGUI(sett)
    assert function.ui.meridianLimitTrack.text() == " 15"


def test_updateSetting_meridianLimitSlew(function):
    sett = function.app.mount.setting
    sett.meridianLimitSlew = 15
    function.updateSettingGUI(sett)
    assert function.ui.meridianLimitSlew.text() == " 15"


def test_updateSetting_horizonLimitLow(function):
    sett = function.app.mount.setting
    sett.horizonLimitLow = 0
    function.updateSettingGUI(sett)
    assert function.ui.horizonLimitLow.text() == "  0"


def test_updateSetting_horizonLimitHigh(function):
    sett = function.app.mount.setting
    sett.horizonLimitHigh = 50
    function.updateSettingGUI(sett)
    assert function.ui.horizonLimitHigh.text() == " 50"


def test_updateSetting_timeToMeridian(function):
    sett = function.app.mount.setting
    sett.timeToFlip = 100
    sett.meridianLimitTrack = 15
    function.updateSettingGUI(sett)


def test_updateLocGUI_1(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=11, latitude_degrees=49, elevation_m=500
    )
    function.updateLocGUI(function.app.mount.obsSite)
    assert function.ui.siteLongitude.text() == "011E 00 00"
    assert function.ui.siteLatitude.text() == "49N 00 00"
    assert function.ui.siteElevation.text() == "500.0"


def test_updateLocGUI_2(function):
    function.app.mount.obsSite.location = None
    function.updateLocGUI(function.app.mount.obsSite)


def test_updateLocGUI_3(function):
    function.app.mount.obsSite.location = ["49:00:00", "11:00:00", "500"]
    function.updateLocGUI(None)


def test_setMeridianLimitTrack_2(function):
    function.app.mount.setting.meridianLimitTrack = 10
    with mock.patch.object(MWInputDialog, "getInt", return_value=(10, False)):
        suc = function.setMeridianLimitTrack()
        assert not suc


def test_setMeridianLimitTrack_3(function):
    function.app.mount.setting.meridianLimitTrack = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setMeridianLimitTrack", return_value=False),
    ):
        suc = function.setMeridianLimitTrack()
        assert not suc


def test_setMeridianLimitTrack_4(function):
    function.app.mount.setting.meridianLimitTrack = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setMeridianLimitTrack", return_value=True),
    ):
        suc = function.setMeridianLimitTrack()
        assert suc


def test_setMeridianLimitSlew_2(function):
    function.app.mount.setting.meridianLimitSlew = 10
    with mock.patch.object(MWInputDialog, "getInt", return_value=(10, False)):
        suc = function.setMeridianLimitSlew()
        assert not suc


def test_setMeridianLimitSlew_3(function):
    function.app.mount.setting.meridianLimitSlew = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setMeridianLimitSlew", return_value=False),
    ):
        suc = function.setMeridianLimitSlew()
        assert not suc


def test_setMeridianLimitSlew_4(function):
    function.app.mount.setting.meridianLimitSlew = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setMeridianLimitSlew", return_value=True),
    ):
        suc = function.setMeridianLimitSlew()
        assert suc


def test_setHorizonLimitHigh_2(function):
    function.app.mount.setting.horizonLimitHigh = 10
    with mock.patch.object(MWInputDialog, "getInt", return_value=(10, False)):
        suc = function.setHorizonLimitHigh()
        assert not suc


def test_setHorizonLimitHigh_3(function):
    function.app.mount.setting.horizonLimitHigh = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setHorizonLimitHigh", return_value=False),
    ):
        suc = function.setHorizonLimitHigh()
        assert not suc


def test_setHorizonLimitHigh_4(function):
    function.app.mount.setting.horizonLimitHigh = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setHorizonLimitHigh", return_value=True),
    ):
        suc = function.setHorizonLimitHigh()
        assert suc


def test_setHorizonLimitLow_2(function):
    function.app.mount.setting.horizonLimitLow = 10
    with mock.patch.object(MWInputDialog, "getInt", return_value=(10, False)):
        suc = function.setHorizonLimitLow()
        assert not suc


def test_setHorizonLimitLow_3(function):
    function.app.mount.setting.horizonLimitLow = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setHorizonLimitLow", return_value=False),
    ):
        suc = function.setHorizonLimitLow()
        assert not suc


def test_setHorizonLimitLow_4(function):
    function.app.mount.setting.horizonLimitLow = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setHorizonLimitLow", return_value=True),
    ):
        suc = function.setHorizonLimitLow()
        assert suc


def test_setSlewRate_2(function):
    function.app.mount.setting.slewRate = 10
    with mock.patch.object(MWInputDialog, "getInt", return_value=(10, False)):
        suc = function.setSlewRate()
        assert not suc


def test_setSlewRate_3(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setSlewRate", return_value=False),
    ):
        suc = function.setSlewRate()
        assert not suc


def test_setSlewRate_4(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setSlewRate", return_value=True),
    ):
        suc = function.setSlewRate()
        assert suc


def test_setLocationValues_1(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    function.app.dReg.d["mount"].stat = True
    with (
        mock.patch.object(function.app.mount, "getLocation"),
        mock.patch.object(function.app.mount.obsSite, "setLocation"),
    ):
        function.setLocationValues()


def test_setLocationValues_2(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    function.app.dReg.d["mount"].stat = False
    with mock.patch.object(function, "updateLocGUI"):
        function.setLocationValues()


def test_setLocationValues_3(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    function.app.dReg.d["mount"].stat = True
    lat = Angle(degrees=10)
    lon = Angle(degrees=20)
    elev = 500
    with mock.patch.object(function.app.mount, "getLocation"):
        function.setLocationValues(lat=lat, lon=lon, elev=elev)


def test_setLongitude_2(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with mock.patch.object(MWInputDialog, "getText", return_value=("011E 40 40", False)):
        function.setLongitude()


def test_setLongitude_3(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=("011E 40 40", True)),
        mock.patch.object(function, "setLocationValues"),
    ):
        function.setLongitude()


def test_setLatitude_1(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with mock.patch.object(MWInputDialog, "getText", return_value=("48N 00 00", False)):
        function.setLatitude()


def test_setLatitude_2(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=("48N 00 00", True)),
        mock.patch.object(function, "setLocationValues"),
    ):
        function.setLatitude()


def test_setElevation_2(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with mock.patch.object(MWInputDialog, "getDouble", return_value=(10.0, False)):
        suc = function.setElevation()
        assert not suc


def test_setElevation_3(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10.0, True)),
        mock.patch.object(function, "setLocationValues"),
    ):
        suc = function.setElevation()
        assert suc


def test_setUnattendedFlip_2(function):
    function.app.mount.setting.statusUnattendedFlip = True
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)):
        suc = function.setUnattendedFlip()
        assert not suc


def test_setUnattendedFlip_3(function):
    function.app.mount.setting.statusUnattendedFlip = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setUnattendedFlip", return_value=False),
    ):
        suc = function.setUnattendedFlip()
        assert not suc


def test_setUnattendedFlip_4(function):
    function.app.mount.setting.statusUnattendedFlip = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setUnattendedFlip", return_value=True),
    ):
        suc = function.setUnattendedFlip()
        assert suc


def test_setDualAxisTracking_2(function):
    function.app.mount.setting.statusDualAxisTracking = True
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)):
        suc = function.setDualAxisTracking()
        assert not suc


def test_setDualAxisTracking_3(function):
    function.app.mount.setting.statusDualAxisTracking = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setDualAxisTracking", return_value=False),
    ):
        suc = function.setDualAxisTracking()
        assert not suc


def test_setDualAxisTracking_4(function):
    function.app.mount.setting.statusDualAxisTracking = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setDualAxisTracking", return_value=True),
    ):
        suc = function.setDualAxisTracking()
        assert suc


def test_setWOL_2(function):
    function.app.mount.setting.wakeOnLan = "0"
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)):
        suc = function.setWOL()
        assert not suc


def test_setWOL_3(function):
    function.app.mount.setting.wakeOnLan = "0"
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setWOL", return_value=False),
    ):
        suc = function.setWOL()
        assert not suc


def test_setWOL_4(function):
    function.app.mount.setting.wakeOnLan = "0"
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setWOL", return_value=True),
    ):
        suc = function.setWOL()
        assert suc


def test_setAPO_2(function):
    function.app.mount.setting.autoPowerOn = "0"
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)):
        suc = function.setAPO()
        assert not suc


def test_setAPO_3(function):
    function.app.mount.setting.autoPowerOn = "0"
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setAutoPower", return_value=False),
    ):
        suc = function.setAPO()
        assert not suc


def test_setAPO_4(function):
    function.app.mount.setting.autoPowerOn = "0"
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setAutoPower", return_value=True),
    ):
        suc = function.setAPO()
        assert suc


def test_setRefractionTemp_2(function):
    function.app.mount.setting.slewRate = 10
    with mock.patch.object(MWInputDialog, "getDouble", return_value=(10, False)):
        suc = function.setRefractionTemp()
        assert not suc


def test_setRefractionTemp_3(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setRefractionTemp", return_value=False),
    ):
        suc = function.setRefractionTemp()
        assert not suc


def test_setRefractionTemp_4(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setRefractionTemp", return_value=True),
    ):
        suc = function.setRefractionTemp()
        assert suc


def test_setRefractionPress_2(function):
    function.app.mount.setting.slewRate = 10
    with mock.patch.object(MWInputDialog, "getDouble", return_value=(10, False)):
        suc = function.setRefractionPress()
        assert not suc


def test_setRefractionPress_3(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setRefractionPress", return_value=False),
    ):
        suc = function.setRefractionPress()
        assert not suc


def test_setRefractionPress_4(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setRefractionPress", return_value=True),
    ):
        suc = function.setRefractionPress()
        assert suc


def test_setRefraction_2(function):
    function.app.mount.setting.statusRefraction = True
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)):
        suc = function.setRefraction()
        assert not suc


def test_setRefraction_3(function):
    function.app.mount.setting.statusRefraction = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setRefraction", return_value=False),
    ):
        suc = function.setRefraction()
        assert not suc


def test_setRefraction_4(function):
    function.app.mount.setting.statusRefraction = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setRefraction", return_value=True),
    ):
        suc = function.setRefraction()
        assert suc


def test_updatePointGui_ra_j2000(function):
    function.ui.coordsJ2000.setChecked(True)
    obs = function.mainW.app.mount.obsSite
    obs.raJNow = Angle(hours=45)
    obs.decJNow = Angle(degrees=45)
    function.updatePointGUI(obs)


def test_setSettleTimeMount_2(function):
    function.app.mount.setting.slewRate = 10
    with mock.patch.object(MWInputDialog, "getInt", return_value=(10, False)):
        suc = function.setSettleTimeMount()
        assert not suc


def test_setSettleTimeMount_3(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setSettleTime", return_value=False),
    ):
        suc = function.setSettleTimeMount()
        assert not suc


def test_setSettleTimeMount_4(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setSettleTime", return_value=True),
    ):
        suc = function.setSettleTimeMount()
        assert suc


def test_showOffset_1(function):
    function.showTimeDiff()


def test_showOffset_2(function):
    function.app.mount.obsSite.timeDiff = 0.003
    function.showTimeDiff()


def test_showOffset_3(function):
    function.app.mount.obsSite.timeDiff = 0.3
    function.showTimeDiff()


def test_showOffset_4(function):
    function.app.mount.obsSite.timeDiff = 0.6
    function.showTimeDiff()


def test_init(function, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    mainW.app.dReg.mount.instance.workerCycleClock = None
    window = MountSett(mainW)
    assert window.mainW is mainW
    assert window.app is mainW.app
    assert window.msg is mainW.app.signals.ui.msg
    assert window.ui is mainW.ui


def test_initConnected(function, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.app.dReg.mount.instance.mountIsUp = True
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = MountSett(mainW)
    assert window.mountConnected


def test_disconnectClearsDisplaysAndPreservesLocation(function):
    obs = function.app.mount.obsSite
    sett = function.app.mount.setting
    obs.location = wgs84.latlon(latitude_degrees=49, longitude_degrees=11, elevation_m=500)
    function.updateLocGUI(obs)
    locationFields = ("siteLatitude", "siteLongitude", "siteElevation")
    location = tuple(getattr(function.ui, name).text() for name in locationFields)
    fields = (
        *function.POINT_TEXT_FIELDS,
        *(name for name, _, _ in function.SETTING_TEXT_FIELDS),
        *function.OTHER_TEXT_FIELDS,
    )
    for name in fields:
        getattr(function.ui, name).setText("old")
    function.ui.UTCExpire.setProperty("color", "red")
    function.ui.timeDeltaPC2Mount.setProperty("color", "red")
    for name in function.TRACKING_BUTTONS:
        getattr(function.ui, name).setProperty("run", "true")
    for name in ("tracking", "park", "stop"):
        getattr(function.ui, name).setProperty("run", True)

    function.onMountDisconnected("mount")

    assert all(not getattr(function.ui, name).text() for name in fields)
    assert tuple(getattr(function.ui, name).text() for name in locationFields) == location
    assert function.app.mount.obsSite is obs
    assert function.app.mount.setting is sett
    assert function.ui.UTCExpire.property("color") == ""
    assert function.ui.timeDeltaPC2Mount.property("color") == ""
    assert all(
        getattr(function.ui, name).property("run") == "false" for name in function.TRACKING_BUTTONS
    )
    assert all(
        getattr(function.ui, name).property("run") is False for name in ("tracking", "park", "stop")
    )

    function.updatePointGUI(obs)
    function.updateSettingGUI(sett)
    function.showTimeDiff()
    assert all(not getattr(function.ui, name).text() for name in fields)
    function.onMountConnected("mount")


def test_reconnectWaitsForFreshTimeAndPointing(function):
    conn = function.app.mount.mountTimeConn
    function.onMountStatus(False)
    conn.connectionGeneration = 1
    function.onMountStatus(True)
    function.showTimeDiff()
    assert not function.ui.timeUTC.text()
    assert not function.ui.timeDeltaPC2Mount.text()
    assert not function.ui.rtt.text()

    conn.timeGeneration = 1
    conn.rttGeneration = 1
    function.updatePointGUI(function.app.mount.obsSite)
    function.showTimeDiff()
    assert function.ui.timeUTC.text()
    assert function.ui.timeDeltaPC2Mount.text()
    assert function.ui.rtt.text()
    conn.connectionGeneration = 0
    conn.timeGeneration = 0
    conn.rttGeneration = 0


def test_settingsHideStaticValuesUntilRead(function):
    sett = function.app.mount.setting
    sett.staticRead = False
    function.ui.statusWOL.setText("old")
    function.ui.mountTypeConnection.setText("old")
    function.updateSettingGUI(sett)
    assert not function.ui.statusWOL.text()
    assert not function.ui.mountTypeConnection.text()
    sett.staticRead = True
    sett.typeConnection = 2
    function.updateSettingGUI(sett)
    assert function.ui.mountTypeConnection.text() == "LAN"
    assert function.ui.statusWOL.text()


def test_showOffset_5(function):
    function.app.mount.obsSite.timeDiff = 0.2
    function.app.dReg.mount.instance.workerCycleClock = True
    function.showTimeDiff()


def test_showOffset_6(function):
    function.app.mount.obsSite.timeDiff = 0.3
    function.app.dReg.mount.instance.workerCycleClock = True
    function.showTimeDiff()


def test_showOffset_7(function):
    function.app.mount.obsSite.timeDiff = 0.6
    function.app.dReg.mount.instance.workerCycleClock = True
    function.showTimeDiff()


def test_setMeridianLimitTrack_1(function):
    function.app.mount.setting.meridianLimitTrack = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setMeridianLimitTrack", return_value=True),
    ):
        suc = function.setMeridianLimitTrack()
        assert suc


def test_setMeridianLimitSlew_1(function):
    function.app.mount.setting.meridianLimitSlew = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setMeridianLimitSlew", return_value=True),
    ):
        suc = function.setMeridianLimitSlew()
        assert suc


def test_setHorizonLimitHigh_1(function):
    function.app.mount.setting.horizonLimitHigh = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setHorizonLimitHigh", return_value=True),
    ):
        suc = function.setHorizonLimitHigh()
        assert suc


def test_setHorizonLimitLow_1(function):
    function.app.mount.setting.horizonLimitLow = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setHorizonLimitLow", return_value=True),
    ):
        suc = function.setHorizonLimitLow()
        assert suc


def test_setSlewRate_1(function):
    function.app.mount.setting.slewRate = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setSlewRate", return_value=True),
    ):
        suc = function.setSlewRate()
        assert suc


def test_setElevation_1(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10.0, True)),
        mock.patch.object(function, "setLocationValues"),
    ):
        suc = function.setElevation()
        assert suc


def test_setLongitude_1(function):
    function.app.mount.obsSite.location = wgs84.latlon(
        longitude_degrees=1, latitude_degrees=2, elevation_m=3
    )
    with mock.patch.object(MWInputDialog, "getText", return_value=("011E 40 40", False)):
        function.setLongitude()


def test_setUnattendedFlip_1(function):
    function.app.mount.setting.statusUnattendedFlip = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setUnattendedFlip", return_value=True),
    ):
        suc = function.setUnattendedFlip()
        assert suc


def test_setDualAxisTracking_1(function):
    function.app.mount.setting.statusDualAxisTracking = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setDualAxisTracking", return_value=True),
    ):
        suc = function.setDualAxisTracking()
        assert suc


def test_setWOL_1(function):
    function.app.mount.setting.wakeOnLan = "ON"
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setWOL", return_value=True),
    ):
        suc = function.setWOL()
        assert suc


def test_setAPO_1(function):
    function.app.mount.setting.autoPowerOn = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setAutoPower", return_value=True),
    ):
        suc = function.setAPO()
        assert suc


def test_setRefractionTemp_1(function):
    function.app.mount.setting.refractionTemp = 10
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setRefractionTemp", return_value=True),
    ):
        suc = function.setRefractionTemp()
        assert suc


def test_setRefractionPress_1(function):
    function.app.mount.setting.refractionPress = 1000
    with (
        mock.patch.object(MWInputDialog, "getDouble", return_value=(1000, True)),
        mock.patch.object(function.app.mount.setting, "setRefractionPress", return_value=True),
    ):
        suc = function.setRefractionPress()
        assert suc


def test_setRefraction_1(function):
    function.app.mount.setting.statusRefraction = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setRefraction", return_value=True),
    ):
        suc = function.setRefraction()
        assert suc


def test_setSettleTimeMount_1(function):
    function.app.mount.setting.settleTime = 10
    with (
        mock.patch.object(MWInputDialog, "getInt", return_value=(10, True)),
        mock.patch.object(function.app.mount.setting, "setSettleTime", return_value=True),
    ):
        suc = function.setSettleTimeMount()
        assert suc


def test_showOffset_8(function):
    function.app.mount.obsSite.timeDiff = 0.003
    timeJD = mock.MagicMock()
    timeJD.utc_strftime.return_value = "12:34:56"
    with mock.patch.object(function.app.mount.obsSite, "timeJD", timeJD):
        function.showTimeDiff()
    assert function.ui.timeUTC.text() == "12:34:56"


def test_showOffset_colorGreen(function):
    """Test showOffset with delta < 100ms when clockSync is enabled."""
    function.app.mount.obsSite.timeDiff = 0.05
    function.showTimeDiff()
    # Color should be cleared for green (< 100ms)


def test_showOffset_colorYellow(function):
    """Test showOffset with 100ms <= delta < 500ms when clockSync is enabled."""
    function.app.mount.obsSite.timeDiff = 0.2
    function.showTimeDiff()
    # Color should be yellow (100-500ms)


def test_showOffset_colorRed(function):
    """Test showOffset with delta >= 500ms when clockSync is enabled."""
    function.app.mount.obsSite.timeDiff = 0.6
    function.showTimeDiff()
    # Color should be red (>= 500ms)


def test_setWebinterface_1(function):
    function.app.mount.setting.webInterfaceStat = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setWebInterface", return_value=True),
    ):
        suc = function.setWebinterface()
        assert suc


def test_setWebinterface_2(function):
    function.app.mount.setting.webInterfaceStat = True
    with mock.patch.object(MWInputDialog, "getItem", return_value=("ON", False)):
        suc = function.setWebinterface()
        assert not suc


def test_setWebinterface_3(function):
    function.app.mount.setting.webInterfaceStat = True
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("ON", True)),
        mock.patch.object(function.app.mount.setting, "setWebInterface", return_value=False),
    ):
        suc = function.setWebinterface()
        assert not suc


def test_setWebinterface_4(function):
    function.app.mount.setting.webInterfaceStat = False
    with (
        mock.patch.object(MWInputDialog, "getItem", return_value=("OFF", True)),
        mock.patch.object(function.app.mount.setting, "setWebInterface", return_value=True),
    ):
        suc = function.setWebinterface()
        assert suc
