# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import mw4.gui.utilities.qtMain
import pytest
from mw4.gui.mainWaddon.tabModel_Status import ModelStatus
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtGui import QPixmap
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = ModelStatus(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


def test_setupIcons(function):
    pm = QPixmap()
    with mock.patch.object(mw4.gui.utilities.qtHelpers, "img2pixmap", return_value=pm):
        function.setupIcons()


def test_updateAlignGui_numberStars(function):
    function.app.mount.model.starList = []
    function.app.mount.model.numberStars = 1
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.numberStars.text() == " 1"
    assert function.ui.numberStars1.text() == " 1"


def test_updateAlignGui_altitudeError_variantA(function):
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.altitudeError.text() == "  0.0"


def test_updateAlignGui_errorRMS_variantA(function):
    function.app.mount.model.errorRMS = 1
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.errorRMS.text() == "  1.0"
    assert function.ui.errorRMS1.text() == "  1.0"


def test_updateAlignGui_azimuthError_variantA(function):
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.azimuthError.text() == "  0.0"


def test_updateAlignGui_terms_variantA(function):
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.terms.text() == " 1"


def test_updateAlignGui_orthoError_variantA(function):
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.orthoError.text() == "    0"


def test_updateAlignGui_positionAngle_variantA(function):
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.positionAngle.text() == "  0.0"


def test_updateAlignGui_polarError_variantA(function):
    function.updateAlignGUI(function.app.mount.model)
    assert function.ui.polarError.text() == "    0"


def test_updateTurnKnobsGUI_variantA(function):
    class Test:
        azimuthTurns = None
        altitudeTurns = None

    function.updateTurnKnobsGUI(Test())
    assert function.ui.altitudeTurns.text() == "-"
    assert function.ui.azimuthTurns.text() == "-"


def test_updateTurnKnobsGUI_variantB(function):
    class Test:
        azimuthTurns = -1
        altitudeTurns = -1

    function.updateTurnKnobsGUI(Test())
    assert function.ui.altitudeTurns.text() == "1.0 revs up"
    assert function.ui.azimuthTurns.text() == "1.0 revs right"


def test_updateTurnKnobsGUI_variantC(function):
    class Test:
        azimuthTurns = 1
        altitudeTurns = 1

    function.updateTurnKnobsGUI(Test())
    assert function.ui.altitudeTurns.text() == "1.0 revs down"
    assert function.ui.azimuthTurns.text() == "1.0 revs left"
