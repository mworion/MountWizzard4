# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pytest
from mw4.base.deviceEntry import DeviceEntry
from mw4.logic.drivers.measure.measure import MeasureData
from mw4.logic.drivers.measure.measureCSV import MeasureDataCSV
from mw4.logic.drivers.measure.measureRaw import MeasureDataRaw
from unittest import mock


class Data:
    def __init__(self, data):
        self.data = data


@pytest.fixture(autouse=True, scope="module")
def function(makeApp):
    func = MeasureData(app=makeApp())
    yield func


@pytest.fixture(autouse=True)
def resetMeasureState(function, measureDataCSV):
    function.shorteningStart = True
    function.data.clear()
    function.measuredDevices.clear()
    function.framework = "raw"
    function.MAXSIZE = 48 * 60 * 60

    csv, _app, parent, data = measureDataCSV
    data.clear()
    parent.data = data
    csv.data = data


def test_property(function):
    function.framework = "raw"
    function.deviceName = "test"
    assert function.deviceName == "test"


def test_collectDataDevices(function):
    # All devices listed in the measure mapping that have an instance are collected.
    function.collectDataDevices()
    assert "camera" in function.measuredDevices
    assert "focuser" in function.measuredDevices
    assert "directWeather" in function.measuredDevices


def test_collectDataDevices_unknownActiveDriver(function):
    # Devices not in the measure mapping are excluded.
    function.collectDataDevices()
    assert "sensor1Weather" in function.measuredDevices
    assert "unknownDevice" not in function.measuredDevices


def test_collectDataDevices_driverClassNone(function):
    # collectDataDevices uses dReg directly; devices with a real instance are included.
    function.collectDataDevices()
    assert "camera" in function.measuredDevices
    assert "focuser" in function.measuredDevices
    assert "directWeather" in function.measuredDevices


def test_clearData_variantA(function):
    function.measuredDevices = {"directWeather": object(), "test": object()}
    function.clearData()


def test_startCommunication_variantA(function):
    function.framework = "raw"
    function.run["raw"].deviceName = function.run["raw"].config.deviceName
    with (
        mock.patch.object(function.run[function.framework], "startCommunication"),
        mock.patch.object(function, "collectDataDevices"),
        mock.patch.object(function, "clearData"),
        mock.patch.object(function.signals, "deviceConnected"),
    ):
        function.startCommunication()


def test_stopCommunication_variantA(function):
    function.framework = "raw"
    function.run["raw"].deviceName = function.run["raw"].config.deviceName
    with (
        mock.patch.object(function.run[function.framework], "stopCommunication"),
        mock.patch.object(function.signals, "deviceDisconnected"),
    ):
        function.stopCommunication()


def test_checkStart_variantA(function):
    function.data = {"time": []}
    function.shorteningStart = False
    function.checkStart()


def test_checkStart_variantB(function):
    function.data = {"time": []}
    function.shorteningStart = True
    function.checkStart()


def test_checkStart_variantC(function):
    function.data = {"time": [2, 2, 2]}
    function.shorteningStart = True
    function.checkStart()


def test_checkSize_variantA(function):
    function.data.clear()
    function.data["time"] = np.array([0, 0, 0, 0, 0, 0, 0, 0])
    function.data["directWeather-WEATHER_PARAMETERS.WEATHER_TEMPERATURE"] = np.array(
        [0, 0, 0, 0, 0, 0, 0, 0]
    )
    function.MAXSIZE = 20
    function.checkSize()


def test_checkSize_variantB(function):
    function.data.clear()
    function.data["time"] = np.array([0, 0, 0, 0, 0, 0, 0, 0])
    function.data["directWeather-WEATHER_PARAMETERS.WEATHER_TEMPERATURE"] = np.array(
        [0, 0, 0, 0, 0, 0, 0, 0]
    )
    function.MAXSIZE = 5
    function.checkSize()


def test_measureTask_continuesAfterError(function):
    broken = mock.Mock()
    broken.data.get.side_effect = [RuntimeError("test")]
    function.measuredDevices = {"directWeather": broken}
    function.clearData()
    with pytest.raises(RuntimeError):
        function.measureTask()
    assert {len(series) for series in function.data.values()} == {0}

    broken.data.get.side_effect = None
    broken.data.get.return_value = 1
    function.measureTask()
    assert {len(series) for series in function.data.values()} == {1}


def test_measureTask_variantB(function):
    data = {
        "WEATHER_PARAMETERS.WEATHER_TEMPERATURE": 0,
        "WEATHER_PARAMETERS.WEATHER_PRESSURE": 0,
        "WEATHER_PARAMETERS.WEATHER_DEWPOINT": 0,
        "WEATHER_PARAMETERS.WEATHER_HUMIDITY": 0,
    }

    function.measuredDevices = {"directWeather": Data(data=data)}
    function.clearData()
    with (
        mock.patch.object(function, "checkStart"),
        mock.patch.object(function, "checkSize"),
    ):
        function.measureTask()


def test_collectDataDevices_noneClass(function):
    # Entries whose instance is None must not appear in devices.
    savedDrivers = dict(function.app.dReg.d)
    function.app.dReg.d["camera"] = DeviceEntry(
        name="camera", instance=object(), deviceType="camera", isConfigurable=True
    )
    function.app.dReg.d["focuser"] = DeviceEntry(
        name="focuser", instance=None, deviceType="focuser", isConfigurable=True
    )
    try:
        function.collectDataDevices()
        assert "camera" in function.measuredDevices
        assert "focuser" not in function.measuredDevices
    finally:
        function.app.dReg.d.update(savedDrivers)


@pytest.fixture(scope="module")
def measureDataRaw(makeApp):
    app = makeApp()
    parent = MeasureData(app=app)
    data = {}
    raw = MeasureDataRaw(app=app, parent=parent, data=data)
    yield raw, app, parent, data


def test_measureDataRawInit(measureDataRaw):
    raw, app, parent, data = measureDataRaw
    assert raw.app == app
    assert raw.parentDevice == parent
    assert raw.data == data
    assert raw.config.deviceName == "RAW display"
    assert hasattr(raw, "config")


def test_measureDataRawStartCommunication(measureDataRaw):
    raw, _app, parent, _data = measureDataRaw
    with mock.patch.object(raw.timerTask, "start") as mock_start:
        raw.startCommunication()
        mock_start.assert_called_once_with(parent.CYCLE_UPDATE_TASK)


def test_measureDataRawStopCommunication(measureDataRaw):
    raw, _app, _parent, _data = measureDataRaw
    with mock.patch.object(raw.timerTask, "stop") as mock_stop:
        raw.stopCommunication()
        mock_stop.assert_called_once()


def test_measureDataRawMeasureTask(measureDataRaw):
    raw, _app, parent, _data = measureDataRaw
    with mock.patch.object(parent, "measureTask") as mock_measure:
        raw.measureTask()
        mock_measure.assert_called_once()


@pytest.fixture(scope="module")
def measureDataCSV(makeApp):
    app = makeApp()
    parent = MeasureData(app=app)
    data = {}
    csv = MeasureDataCSV(app=app, parent=parent, data=data)
    yield csv, app, parent, data


def test_measureDataCSVInit(measureDataCSV):
    csv, app, parent, data = measureDataCSV
    assert csv.app == app
    assert csv.parentDevice == parent
    assert csv.data == data
    assert csv.config.deviceName == "CSV to file"
    assert hasattr(csv, "config")


def test_measureDataCSVWriteHeaderCSV(measureDataCSV, tmp_path):
    csv, _app, _parent, _data = measureDataCSV
    csv_file = tmp_path / "test_header.csv"
    csv.csvFilename = csv_file
    csv.writeHeaderCSV()
    assert csv_file.exists()
    content = csv_file.read_text()
    assert "time" in content
    assert "mount-timeDiff" in content


def test_measureDataCSVWriteCSV(measureDataCSV, tmp_path):
    csv, _app, _parent, _data = measureDataCSV
    csv_file = tmp_path / "test_write.csv"
    csv.csvFilename = csv_file
    csv.data = {
        "time": np.array([1]),
        "mount-timeDiff": np.array([10]),
        "filterNumber": np.array([0]),
    }
    csv.writeCSV()
    assert csv_file.exists()
    content = csv_file.read_text()
    assert "1" in content
    assert "10" in content


def test_measureDataCSVStartCommunication(measureDataCSV, tmp_path):
    csv, app, parent, _data = measureDataCSV
    with (
        mock.patch.object(csv.timerTask, "start") as mock_start,
        mock.patch.object(app.mount.obsSite.timeJD, "utc_strftime") as mock_time,
        mock.patch.object(app, "mwGlob", {"measureDir": tmp_path}),
    ):
        mock_time.return_value = "2024-01-01-12-00-00"
        csv.startCommunication()
        mock_start.assert_called_once_with(parent.CYCLE_UPDATE_TASK)
        assert "measure-2024-01-01-12-00-00.csv" in str(csv.csvFilename)


def test_measureDataCSVStopCommunication(measureDataCSV):
    csv, _app, _parent, _data = measureDataCSV
    with mock.patch.object(csv.timerTask, "stop") as mock_stop:
        csv.stopCommunication()
        mock_stop.assert_called_once()


def test_measureDataCSVMeasureTask(measureDataCSV):
    csv, _app, parent, _data = measureDataCSV
    with (
        mock.patch.object(parent, "measureTask"),
        mock.patch.object(csv, "writeCSV") as mock_write,
    ):
        csv.measureTask()
        mock_write.assert_called_once()
