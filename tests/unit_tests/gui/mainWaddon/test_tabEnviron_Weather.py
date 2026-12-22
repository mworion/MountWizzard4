# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import numpy as np
import pytest
from mw4.gui.mainWaddon.tabEnviron_Weather import EnvironWeather
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = EnvironWeather(mainW)
    yield window
    mainW.app.threadPool.waitForDone(1000)


@pytest.fixture(autouse=True)
def prepareFunctionState(function):
    function.refractionSource = ""
    function.filteredTemperature = np.full(60, -99)
    function.filteredPressure = np.full(60, 0)
    function.tempLast = 0
    function.pressLast = 0
    function.ui.refracManual.setChecked(True)
    function.ui.refracCont.setChecked(False)
    function.ui.refracNoTrack.setChecked(False)
    for source in function.refractionSources:
        function.refractionSources[source].data.clear()
        function.refractionSources[source].group.setChecked(False)
    function.app.dReg.d["mount"].stat = False


@pytest.mark.parametrize(
    "config, source, manual, cont, noTrack",
    [
        ({}, "", None, None, None),
        (
            {
                "refractionSource": "sensor1Weather",
                "refracManual": True,
                "refracCont": False,
                "refracNoTrack": False,
            },
            "sensor1Weather",
            True,
            False,
            False,
        ),
    ],
)
def test_initConfig_restoresWeatherControls(function, config, source, manual, cont, noTrack):
    function.app.config["WindowMain"] = config
    function.initConfig()
    assert function.refractionSource == source
    if manual is not None:
        assert function.ui.refracManual.isChecked() == manual
        assert function.ui.refracCont.isChecked() == cont
        assert function.ui.refracNoTrack.isChecked() == noTrack


def test_storeConfig_storesWeatherControls(function):
    function.refractionSource = "sensor2Weather"
    function.ui.refracManual.setChecked(True)
    function.ui.refracCont.setChecked(False)
    function.ui.refracNoTrack.setChecked(False)
    config = {}
    function.app.config["WindowMain"] = config
    function.storeConfig()
    assert config == {
        "refracManual": True,
        "refracCont": False,
        "refracNoTrack": False,
        "refractionSource": "sensor2Weather",
    }


@pytest.mark.parametrize(
    "status",
    [
        {
            "sensor1Weather": False,
            "sensor2Weather": False,
            "sensor3Weather": False,
            "sensor4Weather": False,
            "directWeather": False,
        },
        {
            "sensor1Weather": True,
            "sensor2Weather": True,
            "sensor3Weather": True,
            "sensor4Weather": True,
            "directWeather": True,
        },
        {
            "sensor1Weather": None,
            "sensor2Weather": None,
            "sensor3Weather": None,
            "sensor4Weather": None,
            "directWeather": False,
        },
    ],
)
def test_smartEnvironGui_setsGroupEnabledFromDeviceStatus(function, status):
    for source, deviceStatus in status.items():
        function.app.dReg.d[source].stat = deviceStatus
    function.smartEnvironGui()
    assert [
        function.refractionSources[source].group.isEnabled()
        for source in function.refractionSources
    ] == [bool(status[source]) for source in function.refractionSources]


@pytest.mark.parametrize(
    "source, weatherStatus, expected",
    [
        ("sensor4Weather", 3, "manual"),
        ("directWeather", 3, "manual"),
        ("directWeather", 0, "manual"),
        ("directWeather", 1, "noTrack"),
        ("directWeather", 2, "cont"),
    ],
)
def test_updateRefractionUpdateType_selectsMountStatus(function, source, weatherStatus, expected):
    function.refractionSource = source
    function.app.mount.setting.weatherStatus = weatherStatus
    function.updateRefractionUpdateType()
    assert function.ui.refracManual.isChecked() == (expected == "manual")
    assert function.ui.refracNoTrack.isChecked() == (expected == "noTrack")
    assert function.ui.refracCont.isChecked() == (expected == "cont")


@pytest.mark.parametrize(
    "source, weatherStatus, manual, noTrack, cont, setterValue",
    [
        ("onlineWeather", 3, False, False, False, 0),
        ("directWeather", 0, False, False, True, 2),
        ("directWeather", 1, False, True, False, 1),
        ("directWeather", 1, True, False, False, 0),
        ("directWeather", 2, False, False, True, 2),
    ],
)
def test_setRefractionUpdateType_callsMountWithSelectedMode(
    function, source, weatherStatus, manual, noTrack, cont, setterValue
):
    function.refractionSource = source
    setting = function.app.dReg.mount.instance.setting
    setting.weatherStatus = weatherStatus
    function.ui.refracManual.setChecked(manual)
    function.ui.refracNoTrack.setChecked(noTrack)
    function.ui.refracCont.setChecked(cont)
    with mock.patch.object(setting, "setDirectWeatherUpdateType") as setUpdateType:
        function.setRefractionUpdateType()
    setUpdateType.assert_called_once_with(setterValue)


@pytest.mark.parametrize(
    "source",
    ["", "sensor1Weather", "directWeather"],
)
def test_setRefractionSourceGui_checksOnlySelectedSource(function, source):
    function.refractionSource = source
    with mock.patch("mw4.gui.mainWaddon.tabEnviron_Weather.changeStyleDynamic") as changeStyle:
        function.setRefractionSourceGui()
    for refractionSource, entry in function.refractionSources.items():
        isSelected = refractionSource == source
        assert entry.group.isChecked() == isSelected
        changeStyle.assert_any_call(entry.group, "refraction", isSelected)
    assert changeStyle.call_count == len(function.refractionSources)


@pytest.mark.parametrize(
    "checked, source, expectedSource",
    [(False, "sensor1Weather", ""), (True, "sensor1Weather", "sensor1Weather")],
)
def test_selectRefractionSource_updatesSelectionAndFilterState(
    function, checked, source, expectedSource
):
    function.refractionSources[source].group.setChecked(checked)
    function.refractionSource = "directWeather"
    with (
        mock.patch.object(function, "setRefractionSourceGui") as setGui,
        mock.patch.object(function, "setRefractionUpdateType") as setType,
    ):
        function.selectRefractionSource(source)
    assert function.refractionSource == expectedSource
    assert np.array_equal(function.filteredTemperature, np.full(60, -99))
    assert np.array_equal(function.filteredPressure, np.full(60, 0))
    assert function.tempLast == -99
    assert function.pressLast == 0
    setGui.assert_called_once_with()
    setType.assert_called_once_with()


@pytest.mark.parametrize(
    "source, valid",
    [
        ("sensor1Weather", True),
        ("sensor2Weather", True),
        ("sensor3Weather", True),
        ("sensor4Weather", True),
        ("test", False),
        ("directWeather", False),
    ],
)
def test_isValidRefractionSource_acceptsSensorSources(function, source, valid):
    function.refractionSource = source
    assert function.isValidRefractionSource() == valid


@pytest.mark.parametrize(
    "source, data, initialTemperature, initialPressure",
    [
        ("weather", {}, None, None),
        ("sensor1Weather", {}, None, None),
        (
            "sensor1Weather",
            {
                "WEATHER_PARAMETERS.WEATHER_TEMPERATURE": 10,
                "WEATHER_PARAMETERS.WEATHER_PRESSURE": 1000,
            },
            None,
            None,
        ),
        (
            "sensor1Weather",
            {
                "WEATHER_PARAMETERS.WEATHER_TEMPERATURE": 10,
            },
            np.full(60, 10),
            np.full(60, 0),
        ),
        (
            "sensor1Weather",
            {
                "WEATHER_PARAMETERS.WEATHER_TEMPERATURE": 10,
                "WEATHER_PARAMETERS.WEATHER_PRESSURE": 1000,
            },
            np.full(60, 10),
            np.full(60, 1000),
        ),
    ],
)
def test_updateFilterRefractionParameters_filtersAvailableValues(
    function, source, data, initialTemperature, initialPressure
):
    function.refractionSource = source
    function.refractionSources[source].data.update(
        data
    ) if source in function.refractionSources else None
    if initialTemperature is not None:
        function.filteredTemperature = initialTemperature
    if initialPressure is not None:
        function.filteredPressure = initialPressure
    function.updateFilterRefractionParameters()
    if not function.isValidRefractionSource():
        assert np.array_equal(function.filteredTemperature, np.full(60, -99))
        assert np.array_equal(function.filteredPressure, np.full(60, 0))
    else:
        temp = data.get("WEATHER_PARAMETERS.WEATHER_TEMPERATURE", -99)
        press = data.get("WEATHER_PARAMETERS.WEATHER_PRESSURE", 0)
        assert function.filteredTemperature[0] == temp
        assert function.filteredPressure[0] == press
        assert function.filteredTemperature.shape == (60,)
        assert function.filteredPressure.shape == (60,)


@pytest.mark.parametrize(
    "temperature, pressure",
    [(np.full(60, -99), np.full(60, 0)), (np.full(60, 10), np.full(60, 1000))],
)
def test_movingAverageRefractionParameters_returnsMeans(function, temperature, pressure):
    function.filteredTemperature = temperature
    function.filteredPressure = pressure
    temp, press = function.movingAverageRefractionParameters()
    assert temp == pytest.approx(float(np.mean(temperature)))
    assert press == pytest.approx(float(np.mean(pressure)))


@pytest.mark.parametrize(
    "source, mountStat, valid, manual, noTrack, tracking, average, tempLast, pressLast, setParam",
    [
        ("sensor1Weather", False, False, False, False, False, (10, 1000), 0, 0, False),
        ("directWeather", True, False, False, False, False, (10, 1000), 0, 0, False),
        ("sensor1Weather", False, True, False, False, False, (10, 1000), 0, 0, False),
        ("sensor1Weather", True, True, True, False, False, (10, 1000), 0, 0, False),
        ("sensor1Weather", True, True, False, True, True, (10, 1000), 0, 0, False),
        ("sensor1Weather", True, True, False, True, False, (10, 985), 10, 995, True),
        ("sensor1Weather", True, True, False, False, False, (10, 985), 10, 995, True),
        ("sensor1Weather", True, True, False, False, False, (11, 995), 10, 995, True),
        ("sensor1Weather", True, True, False, False, False, (10, 995), 10, 995, False),
        ("directWeather", True, True, False, False, False, (10, 995), 10, 995, False),
    ],
)
def test_updateRefractionParameters_appliesFilteredValuesWhenNeeded(
    function,
    source,
    mountStat,
    valid,
    manual,
    noTrack,
    tracking,
    average,
    tempLast,
    pressLast,
    setParam,
):
    function.refractionSource = source
    function.app.dReg.mount.stat = mountStat
    function.ui.refracManual.setChecked(manual)
    function.ui.refracNoTrack.setChecked(noTrack)
    function.ui.refracCont.setChecked(not manual and not noTrack)
    function.tempLast = tempLast
    function.pressLast = pressLast
    obsSite = function.app.dReg.mount.instance.obsSite
    with (
        mock.patch.object(function, "isValidRefractionSource", return_value=valid) as isValid,
        mock.patch.object(
            function,
            "movingAverageRefractionParameters",
            return_value=average,
        ) as movingAverage,
        mock.patch.object(
            function.app.dReg.mount.instance.setting,
            "setRefractionParam",
        ) as setRefraction,
        mock.patch.object(
            type(obsSite),
            "isTracking",
            new_callable=mock.PropertyMock,
            return_value=tracking,
        ),
    ):
        function.updateRefractionParameters()
    if not valid or source == "directWeather" or not mountStat or manual or (noTrack and tracking):
        movingAverage.assert_not_called()
        setRefraction.assert_not_called()
    elif setParam:
        movingAverage.assert_called_once_with()
        setRefraction.assert_called_once_with(*average)
        assert function.tempLast == average[0]
        assert function.pressLast == average[1]
    else:
        movingAverage.assert_called_once_with()
        setRefraction.assert_not_called()
    isValid.assert_called_once_with()


@pytest.mark.parametrize(
    "source, temperature, pressure, dewPoint, humidity",
    [
        (
            "sensor1Weather",
            10.5,
            1000,
            10.5,
            10,
        ),
        ("sensor2Weather", -5.25, 995, -7.5, 80),
    ],
)
def test_updateSourceGui_formatsAllSensorFields(
    function, source, temperature, pressure, dewPoint, humidity
):
    data = function.refractionSources[source].data
    data.clear()
    data["WEATHER_PARAMETERS.WEATHER_TEMPERATURE"] = temperature
    data["WEATHER_PARAMETERS.WEATHER_PRESSURE"] = pressure
    data["WEATHER_PARAMETERS.WEATHER_DEWPOINT"] = dewPoint
    data["WEATHER_PARAMETERS.WEATHER_HUMIDITY"] = humidity
    function.updateSourceGui()
    suffix = function.refractionSources[source].uiPost
    assert getattr(function.ui, "temperature" + suffix).text() == f"{temperature:.1f}"
    assert getattr(function.ui, "pressure" + suffix).text() == f"{pressure:4.0f}"
    assert getattr(function.ui, "dewPoint" + suffix).text() == f"{dewPoint:.1f}"
    assert getattr(function.ui, "humidity" + suffix).text() == f"{humidity:3.0f}"


def test_clearSourceGui_clearsDataGuiAndSeeing(function):
    source = "sensor1Weather"
    function.refractionSources[source].data["test"] = 1
    function.ui.seeingIcon.setVisible(True)
    function.ui.seeing.setVisible(True)
    with mock.patch.object(function, "updateSourceGui") as updateSource:
        function.clearSourceGui(source, 1)
    assert function.refractionSources[source].data == {}
    assert not function.ui.seeingIcon.isVisible()
    assert not function.ui.seeing.isVisible()
    updateSource.assert_called_once_with()


def test_createRefractionSources_returnsConfiguredEntries(function):
    sources = function.createRefractionSources()
    assert set(sources) == {
        "sensor1Weather",
        "sensor2Weather",
        "sensor3Weather",
        "sensor4Weather",
        "directWeather",
    }
    for source, entry in sources.items():
        assert entry.group is function.refractionSources[source].group
        assert entry.uiPost == function.refractionSources[source].uiPost


def test_createEnvFields_containsWeatherKeys(function):
    fields = function.createEnvFields()
    assert set(fields) == {
        "temperature",
        "pressure",
        "humidity",
        "dewPoint",
        "cloudCover",
        "rainVol",
        "SQR",
    }
    assert fields["temperature"]["valueKey"].endswith("WEATHER_TEMPERATURE")
    assert fields["pressure"]["format"] == "4.0f"


@pytest.mark.parametrize("button", ["refracManual", "refracCont", "refracNoTrack"])
def test_setupSignals_connectsRefractionButtons(function, button):
    for name in ("refracManual", "refracCont", "refracNoTrack"):
        getattr(function.ui, name).clicked.disconnect()
    with mock.patch.object(function, "setRefractionUpdateType") as setUpdate:
        function.setupSignals()
        getattr(function.ui, button).click()
    setUpdate.assert_called_once_with()
