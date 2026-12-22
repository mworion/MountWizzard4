# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from mw4.mountcontrol.connection import Connection
from mw4.mountcontrol.satellite import Satellite
from skyfield.api import Angle, load
from unittest import mock


def test_parseGetTLE_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"
    cont = "$0A"
    response = [t0 + cont + t1 + cont + t2 + cont]

    suc = sat.parseGetTLE(response, 1)

    assert suc
    assert sat.tleParams.name == "NOAA 8 [-]"
    assert sat.tleParams.l0 == t0
    assert sat.tleParams.l1 == t1
    assert sat.tleParams.l2 == t2


def test_parseGetTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    response = ["76129888407$0A"]

    suc = sat.parseGetTLE(response, 1)

    assert not suc
    assert sat.tleParams.name == ""
    assert sat.tleParams.l0 == ""
    assert sat.tleParams.l1 == ""
    assert sat.tleParams.l2 == ""


def test_parseGetTLE_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    response = ["76129888407$0A", ["hj"]]

    suc = sat.parseGetTLE(response, 2)

    assert not suc
    assert sat.tleParams.name == ""
    assert sat.tleParams.l0 == ""
    assert sat.tleParams.l1 == ""
    assert sat.tleParams.l2 == ""


def test_getTLE_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"
    cont = "$0A"
    response = [t0 + cont + t1 + cont + t2 + cont]

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, response, 1

        suc = sat.getTLE()
        assert not suc


def test_getTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"
    cont = "$0A"
    response = [t0 + cont + t1 + cont + t2 + cont]

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, response, 1

        suc = sat.getTLE()
        assert suc


def test_getTLE_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"
    cont = "$0A"
    response = [t0 + cont + t1 + cont + t2 + cont]

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, response, 2

        suc = sat.getTLE()
        assert not suc


def test_getTLE_variantD(makeApp):
    sat = Satellite(makeApp().mount)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "E", 1

        suc = sat.getTLE()
        assert not suc


def test_getTLE_variantE(makeApp):
    sat = Satellite(makeApp().mount)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, ["V", "V"], 2

        suc = sat.getTLE()
        assert not suc


def test_setTLE_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "V", 1

        suc = sat.setTLE(line0=t0, line1=t1, line2=t2)
        assert suc


def test_setTLE_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407x"

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "V", 1

        suc = sat.setTLE(line0=t0, line1=t1, line2=t2)
        assert not suc


def test_setTLE_variantF(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996x"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "V", 1

        suc = sat.setTLE(line0=t0, line1=t1, line2=t2)
        assert not suc


def test_setTLE_variantG(makeApp):
    sat = Satellite(makeApp().mount)
    t0 = "NOAA 8 [-]              "
    t1 = "1 13923U 83022A   19185.92877216 -.00000021  00000-0  89876-5 0  9996"
    t2 = "2 13923  98.5823 170.9975 0016143 125.4216 234.8476 14.28676129888407"

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, "V", 1

        suc = sat.setTLE(line0=t0, line1=t1, line2=t2)
        assert not suc


def test_parseCalcTLE_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    response = ""

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    response = ""

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    response = []

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    response = ["E", "E", "E"]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = ""
    s1 = ""
    s2 = ""
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantF(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345,+12.1234"
    s2 = "F"
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert suc


def test_parseCalcTLE_variantG(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345,+12.1234"
    s2 = "12345678.1, 12345678.2, F"
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert suc


def test_parseCalcTLE_variantH(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "E"
    s1 = ""
    s2 = ""
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantI(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = ""
    s1 = "E"
    s2 = ""
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantJ(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = ""
    s1 = ""
    s2 = "E"
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantK(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = ""
    s1 = ""
    s2 = ""
    response = [s0, s1, s2, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantL(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345"
    s2 = "N"
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_parseCalcTLE_variantM(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345,+12.1234"
    s2 = "F,s"
    response = [s0, s1, s2]

    suc = sat.parseCalcTLE(response)
    assert not suc


def test_calcTLE_variantZ(makeApp):
    sat = Satellite(makeApp().mount)
    ts = load.timescale()
    ts.tt_jd(1234567.8)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, "E", 1

        suc = sat.calcTLE(julD=1234567.8)
        assert not suc


def test_calcTLE_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    ts = load.timescale()
    julD = ts.tt_jd(1234567.8)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, "E", 1

        suc = sat.calcTLE(julD=julD)
        assert not suc


def test_calcTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, "V", 1

        suc = sat.calcTLE(julD=1234567.8)
        assert not suc


def test_calcTLE_variantC(makeApp):
    sat = Satellite(makeApp().mount)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "V", 1

        suc = sat.calcTLE(julD=1234567.8)
        assert not suc


def test_calcTLE_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345,+12.1234"
    response = [s0, s1]

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, response, 2

        suc = sat.calcTLE(julD=1234567.8)
        assert not suc


def test_calcTLE_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345,+12.1234"
    s2 = "12345678.1, 12345678.2, F"
    response = [s0, s1, s2]

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, response, 3

        suc = sat.calcTLE(julD=1234567.8)
        assert suc


def test_calcTLE_variantG(makeApp):
    sat = Satellite(makeApp().mount)
    s0 = "+23.12334,123.1234"
    s1 = "12.12345,+12.1234"
    s2 = "12345678.1, 12345678.2, F"
    response = [s0, s1, s2]

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, response, 3

        suc = sat.calcTLE(julD=1234567.8, duration=0)
        assert not suc


def test_slewTLE_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, "E", 1

        suc, _mes = sat.slewTLE()
        assert not suc


def test_slewTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "X", 1

        suc, mes = sat.slewTLE()
        assert suc
        assert mes == "Error"


def test_slewTLE_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "V", 1

        suc, mes = sat.slewTLE()
        assert suc
        assert mes == "Slewing to start and track"


def test_slewTLE_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "V", 2

        suc, _mes = sat.slewTLE()
        assert not suc


def test_parseStatTLE_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    response = ""

    suc = sat.parseStatTLE(response)
    assert not suc


def test_parseStatTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    response = ""

    suc = sat.parseStatTLE(response)
    assert not suc


def test_parseStatTLE_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    response = [""]

    suc = sat.parseStatTLE(response)
    assert not suc
    assert sat.tleParams.message == ""


def test_parseStatTLE_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    response = ["X"]

    suc = sat.parseStatTLE(response)
    assert suc
    assert sat.tleParams.message == "Error"


def test_parseStatTLE_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    response = ["V"]

    suc = sat.parseStatTLE(response)
    assert suc
    assert sat.tleParams.message == "Slewing to the start of the transit"


def test_parseStatTLE_variantF(makeApp):
    sat = Satellite(makeApp().mount)
    response = ["V", "E"]

    suc = sat.parseStatTLE(response)
    assert not suc


def test_statTLE_variantA(makeApp):
    class Parent:
        obsSite = None
        host = None

    sat = Satellite(makeApp().mount)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = False, "E", 1

        suc = sat.statTLE()
        assert not suc


def test_statTLE_variantB(makeApp):
    sat = Satellite(makeApp().mount)

    with mock.patch("mw4.mountcontrol.satellite.Connection") as mConn:
        mConn.return_value.communicate.return_value = True, "E", 1

        suc = sat.statTLE()
        assert suc


def test_startProgTrajectory_variantF(makeApp):
    ts = load.timescale()
    julD = ts.tt_jd(12345678)

    sat = Satellite(makeApp().mount)
    val = (True, ["V"], 1)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.startProgTrajectory(julD=julD)
        assert suc


def test_progTrajectoryData_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    val = (False, ["1", "2"], 1)
    alt = Angle(degrees=[10, 20, 30])
    az = Angle(degrees=[40, 50, 60])
    with mock.patch.object(Connection, "communicateBulk", return_value=val):
        suc = sat.addTrajectoryPoint(alt=alt, az=az)
        assert not suc


def test_progTrajectoryData_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["1", "2"], 1)
    alt = Angle(degrees=[10, 20, 30])
    az = Angle(degrees=[40, 50, 60])
    with mock.patch.object(Connection, "communicateBulk", return_value=val):
        suc = sat.addTrajectoryPoint(alt=alt, az=az)
        assert not suc


def test_progTrajectoryData_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["1", "2"], 2)
    alt = Angle(degrees=[10, 20, 30])
    az = Angle(degrees=[40, 50, 60])
    with mock.patch.object(Connection, "communicateBulk", return_value=val):
        suc = sat.addTrajectoryPoint(alt=alt, az=az)
        assert not suc


def test_progTrajectoryData_variantF(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["1", "2", "E"], 3)
    alt = Angle(degrees=[10, 20, 30])
    az = Angle(degrees=[40, 50, 60])
    with mock.patch.object(Connection, "communicateBulk", return_value=val):
        suc = sat.addTrajectoryPoint(alt=alt, az=az)
        assert not suc


def test_progTrajectoryData_variantG(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["1", "2", "3"], 3)
    alt = Angle(degrees=[10, 20, 30])
    az = Angle(degrees=[40, 50, 60])
    with mock.patch.object(Connection, "communicateBulk", return_value=val):
        suc = sat.addTrajectoryPoint(alt=alt, az=az)
        assert suc


def test_preCalcTrajectory_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    val = (False, ["V"], 1)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory()
        assert not suc


def test_preCalcTrajectory_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    val = (False, ["V"], 1)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory(replay=True)
        assert not suc


def test_preCalcTrajectory_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["V"], 2)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory()
        assert not suc


def test_preCalcTrajectory_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["V", "V"], 2)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory()
        assert not suc


def test_preCalcTrajectory_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["E"], 1)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory()
        assert not suc


def test_preCalcTrajectory_variantF(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["10, 10, F, F"], 1)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory()
        assert not suc


def test_preCalcTrajectory_variantG(makeApp):
    sat = Satellite(makeApp().mount)
    val = (True, ["10, 10, F"], 1)
    with mock.patch.object(Connection, "communicate", return_value=val):
        suc = sat.preCalcTrajectory()
        assert suc


def test_getTrackingOffsets_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    suc = sat.getTrackingOffsets()
    assert not suc


def test_getTrackingOffsets_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, [1, 2, 3], 1)):
        suc = sat.getTrackingOffsets()
        assert not suc


def test_getTrackingOffsets_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, [1, 2, 3], 3)):
        suc = sat.getTrackingOffsets()
        assert not suc


def test_getTrackingOffsets_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, [1, 2, 3, 4], 4)):
        suc = sat.getTrackingOffsets()
        assert suc


def test_setTrackingOffsets_variantA(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(False, [1, 2, 3, 4], 4)):
        suc = sat.setTrackingOffsets(RA=1, DEC=1, DECcorr=1, Time=1)
        assert not suc


def test_setTrackingOffsets_variantB(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, [1, 2, 3, 4], 1)):
        suc = sat.setTrackingOffsets(RA=1, DEC=1, DECcorr=1, Time=1)
        assert not suc


def test_setTrackingOffsets_variantC(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E", 2, 3], 3)):
        suc = sat.setTrackingOffsets(RA=1, DEC=1, DECcorr=1, Time=1)
        assert not suc


def test_setTrackingOffsets_variantD(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E", 2, 3, 4], 4)):
        suc = sat.setTrackingOffsets(RA=1, DEC=1, DECcorr=1, Time=1)
        assert not suc


def test_setTrackingOffsets_variantE(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, [1, 2, 3, 4], 4)):
        suc = sat.setTrackingOffsets(RA=1, DEC=1, DECcorr=1, Time=1)
        assert suc


def test_setTrackingFirst(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.setTrackingFirst(first=Angle(degrees=1))
        assert suc


def test_setTrackingSecond(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.setTrackingSecond(second=Angle(degrees=1))
        assert suc


def test_setTrackingFirstCorr(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.setTrackingFirstCorr(firstCorr=Angle(degrees=1))
        assert suc


def test_setTrackingTime(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.setTrackingTime(time=1)
        assert suc


def test_addTrackingFirst(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.addTrackingFirst(first=Angle(degrees=1))
        assert suc


def test_addTrackingSecond(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.addTrackingSecond(second=Angle(degrees=1))
        assert suc


def test_addTrackingFirstCorr(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.addTrackingFirstCorr(firstCorr=Angle(degrees=1))
        assert suc


def test_addTrackingTime(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["E"], 1)):
        suc = sat.addTrackingTime(time=1)
        assert suc


def test_clearTrackingOffsets(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate", return_value=(True, ["V"], 1)):
        suc = sat.clearTrackingOffsets()
        assert suc


def test_addTrajectoryPoint_length_mismatch(makeApp):
    sat = Satellite(makeApp().mount)
    az = Angle(degrees=[1, 2, 3])
    alt = Angle(degrees=[1, 2])
    with mock.patch.object(Connection, "communicate") as mComm:
        suc = sat.addTrajectoryPoint(alt=alt, az=az)
        assert not suc
        mComm.assert_not_called()


def test_setTrackingOffsets_no_values(makeApp):
    sat = Satellite(makeApp().mount)
    with mock.patch.object(Connection, "communicate") as mComm:
        suc = sat.setTrackingOffsets()
        assert not suc
        mComm.assert_not_called()
