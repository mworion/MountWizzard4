# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
import webbrowser
from mw4.gui.mainWaddon.tabImage_Stats import ImageStats
from mw4.gui.widgets.main_ui import Ui_MainWindow
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QWidget
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = QWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = ImageStats(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


def test_initConfig_restoresAutomaticTelescopeSetting(function):
    with mock.patch.dict(function.app.config, {"WindowMain": {"automaticTelescope": True}}):
        function.ui.automaticTelescope.setChecked(False)

        function.initConfig()

        assert function.ui.automaticTelescope.isChecked() is True


@pytest.mark.parametrize("enabled", [True, False])
def test_storeConfig_persistsAutomaticTelescopeSetting(function, enabled):
    with mock.patch.dict(function.app.config, {"WindowMain": {}}):
        function.ui.automaticTelescope.setChecked(enabled)

        function.storeConfig()

        assert function.app.config["WindowMain"]["automaticTelescope"] is enabled


def test_updateImageStats_updatesMeasurementsAndCatalogRecommendations(function):
    data = function.app.dReg.camera.instance.data
    data.update(
        {
            "CCD_INFO.CCD_PIXEL_SIZE_X": 1,
            "CCD_INFO.CCD_PIXEL_SIZE_Y": 1,
            "CCD_INFO.CCD_MAX_X": 100,
            "CCD_INFO.CCD_MAX_Y": 100,
            "CCD_ROTATION.CCD_ROTATION_VALUE": 12.3,
        }
    )
    function.ui.focalLength.setValue(100)
    function.ui.aperture.setValue(50)

    function.updateImageStats()

    assert function.ui.speed.text() == "2.0"
    assert function.ui.pixelSizeX.text() == "1.00"
    assert function.ui.pixelSizeY.text() == "1.00"
    assert function.ui.pixelX.text() == "  100"
    assert function.ui.pixelY.text() == "  100"
    assert function.ui.rotation.text() == "12.3"
    assert function.ui.resolutionX.text() == "2.06"
    assert function.ui.FOVX.text() == "0.06"
    assert function.ui.focalLengthStats.text() == "100"
    assert function.ui.apertureStats.text() == " 50"
    assert function.ui.astrometryIndex.text() == "index-4202-*.fits"
    assert function.ui.openWatneyCatalog.isEnabled()
    assert function.ui.openASTAPCatalog.isEnabled()
    assert function.ui.openAstrometryCatalog.isEnabled()
    assert function.fovHint == pytest.approx(0.0810285, abs=1e-7)


def test_updateImageStats_clearsUnavailableMeasurementsAndDisablesCatalogs(function):
    function.app.dReg.camera.instance.data.update(
        {
            "CCD_INFO.CCD_PIXEL_SIZE_X": 0,
            "CCD_INFO.CCD_PIXEL_SIZE_Y": 0,
            "CCD_INFO.CCD_MAX_X": 0,
            "CCD_INFO.CCD_MAX_Y": 0,
            "CCD_ROTATION.CCD_ROTATION_VALUE": 0,
        }
    )
    function.ui.focalLength.setValue(0)
    function.ui.aperture.setValue(0)

    function.updateImageStats()

    assert function.ui.speed.text() == ""
    assert function.ui.resolutionX.text() == ""
    assert function.ui.FOVX.text() == ""
    assert function.ui.dawes.text() == ""
    assert function.ui.focusCCD.text() == ""
    assert function.ui.watneyIndex.text() == "Out of Range"
    assert function.ui.astapIndex.text() == "Out of Range"
    assert function.ui.astrometryIndex.text() == "Out of Range"
    assert not function.ui.openWatneyCatalog.isEnabled()
    assert not function.ui.openASTAPCatalog.isEnabled()
    assert not function.ui.openAstrometryCatalog.isEnabled()
    assert function.fovHint == 0


@pytest.mark.parametrize(
    ("methodName", "url"),
    [
        (
            "openWatneyCatalog",
            "https://github.com/Jusas/WatneyAstrometry/releases/tag/watneyqdb3",
        ),
        ("openASTAPCatalog", "https://www.hnsky.org/astap.htm"),
        ("openAstrometryCatalog", "https://data.astrometry.net/4200/"),
    ],
)
@pytest.mark.parametrize(("browserResult", "errorExpected"), [(True, False), (False, True)])
def test_openCatalog_opensExpectedUrlAndReportsBrowserFailure(
    function, methodName, url, browserResult, errorExpected
):
    messages = QSignalSpy(function.msg)
    with mock.patch.object(webbrowser, "open", return_value=browserResult) as openBrowser:
        getattr(function, methodName)()

    openBrowser.assert_called_once_with(url, new=0)
    if errorExpected:
        assert messages.count() == 1
        assert messages.at(0) == [2, "System", "ImageStats", "Browser failed"]
    else:
        assert messages.count() == 0


@pytest.mark.parametrize(
    ("data", "startingValues", "expectedValues"),
    [
        (
            {
                "TELESCOPE_INFO.TELESCOPE_FOCAL_LENGTH": "1250",
                "TELESCOPE_INFO.TELESCOPE_APERTURE": "250",
            },
            (0, 0),
            (1250, 250),
        ),
        (
            {
                "TELESCOPE_INFO.TELESCOPE_FOCAL_LENGTH": None,
                "TELESCOPE_INFO.TELESCOPE_APERTURE": None,
            },
            (700, 140),
            (700, 140),
        ),
        ({}, (700, 140), (0, 0)),
    ],
)
def test_updateTelescopeParametersToGui_appliesPresentNonNullValues(
    function, data, startingValues, expectedValues
):
    function.ui.focalLength.setValue(startingValues[0])
    function.ui.aperture.setValue(startingValues[1])
    with mock.patch.object(function.app.dReg.telescope.instance, "data", data):
        function.updateTelescopeParametersToGui()

    assert function.ui.focalLength.value() == expectedValues[0]
    assert function.ui.aperture.value() == expectedValues[1]


@pytest.mark.parametrize("automatic", [False, True])
def test_updateTelescopeParametersToGuiCyclic_updatesOnlyWhenAutomatic(function, automatic):
    function.ui.automaticTelescope.setChecked(automatic)
    with mock.patch.object(function, "updateTelescopeParametersToGui") as updateParameters:
        function.updateTelescopeParametersToGuiCyclic()

    if automatic:
        updateParameters.assert_called_once_with()
    else:
        updateParameters.assert_not_called()
