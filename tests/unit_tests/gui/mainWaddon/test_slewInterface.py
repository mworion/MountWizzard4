# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from concurrent.futures import ThreadPoolExecutor
from mw4.gui.mainWaddon.slewInterface import SlewInterface
from skyfield.api import Angle
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    class Parent:
        app = makeApp()
        msg = app.signals.ui.msg

    func = SlewInterface(Parent())
    yield func


def test_slewSelectedTargetWithDome_variantB(function):
    function.app.mount.obsSite.AltTarget = Angle(degrees=10)
    function.app.mount.obsSite.AzTarget = Angle(degrees=10)
    function.app.dReg.d["dome"].stat = False
    with mock.patch.object(function.app.mount.obsSite, "startSlewing", return_value=True):
        suc = function.slewSelectedTargetWithDome()
        assert suc


def test_slewSelectedTargetWithDome_variantC(function):
    function.app.mount.obsSite.AltTarget = Angle(degrees=10)
    function.app.mount.obsSite.AzTarget = Angle(degrees=10)
    function.app.dReg.d["dome"].stat = False
    with mock.patch.object(function.app.mount.obsSite, "startSlewing", return_value=False):
        suc = function.slewSelectedTargetWithDome()
        assert not suc


def test_slewSelectedTargetWithDome_variantD(function):
    function.app.mount.obsSite.AltTarget = Angle(degrees=10)
    function.app.mount.obsSite.AzTarget = Angle(degrees=10)
    function.app.dReg.d["dome"].stat = True
    with (
        mock.patch.object(function.app.mount.obsSite, "startSlewing", return_value=False),
        mock.patch.object(function.app.dReg.d["dome"].instance, "slewDome", return_value=10),
    ):
        suc = function.slewSelectedTargetWithDome()
        assert not suc


def test_slewTargetAltAz_variantA(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetAltAz", return_value=False),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=False),
    ):
        suc = function.slewTargetAltAz(Angle(degrees=100), Angle(degrees=10))
        assert not suc


def test_slewTargetAltAz_variantB(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetAltAz", return_value=False),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=True),
    ):
        suc = function.slewTargetAltAz(Angle(degrees=-10), Angle(degrees=10))
        assert not suc


def test_slewTargetAltAz_variantC(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetAltAz", return_value=True),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=True),
    ):
        suc = function.slewTargetAltAz(Angle(degrees=100), Angle(degrees=10))
        assert suc


def test_slewTargetRaDec_variantA(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetRaDec", return_value=False),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=False),
    ):
        suc = function.slewTargetRaDec(Angle(hours=10), Angle(degrees=10))
        assert not suc


def test_slewTargetRaDec_variantB(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetRaDec", return_value=False),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=True),
    ):
        suc = function.slewTargetRaDec(Angle(hours=-10), Angle(degrees=10))
        assert not suc


def test_slewTargetRaDec_variantC(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetRaDec", return_value=True),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=True),
    ):
        suc = function.slewTargetRaDec(Angle(hours=10), Angle(degrees=10))
        assert suc


def test_slewTargetRaDec_variantD(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetRaDec", return_value=True),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=True),
    ):
        suc = function.slewTargetRaDec(Angle(hours=10), Angle(degrees=10), epoch="JNow")
        assert suc


def test_slewTargetRaDec_variantE(function):
    with (
        mock.patch.object(function.app.mount.obsSite, "setTargetRaDec", return_value=True),
        mock.patch.object(function, "slewSelectedTargetWithDome", return_value=True),
    ):
        suc = function.slewTargetRaDec(10, 10, epoch="JNow")
        assert suc


@pytest.mark.parametrize(
    "method, setTarget",
    [("slewTargetAltAz", "setTargetAltAz"), ("slewTargetRaDec", "setTargetRaDec")],
)
def test_slewTarget_holdsLockUntilSlewStarted(function, method, setTarget):
    def isLockFree() -> bool:
        with ThreadPoolExecutor(1) as executor:
            free = executor.submit(targetLock.acquire, blocking=False).result()
        return free

    targetLock = function.app.dReg.mount.instance.targetLock
    states = []
    with (
        mock.patch.object(function.app.mount.obsSite, setTarget, return_value=True),
        mock.patch.object(
            function,
            "slewSelectedTargetWithDome",
            side_effect=lambda slewType: states.append(isLockFree()),
        ),
    ):
        getattr(function, method)(Angle(degrees=10), Angle(degrees=10))
    assert states == [False]
