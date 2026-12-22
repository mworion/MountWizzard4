# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.base.deviceEntry import DeviceEntry
from mw4.deviceRegistry import DeviceRegistry
from pathlib import Path
from PySide6.QtCore import QThreadPool
from unittest import mock


@pytest.fixture()
def registry() -> DeviceRegistry:
    """Minimal registry for testing without full App initialization."""
    app = mock.MagicMock()
    app.mwGlob = {"tempDir": Path("/tmp")}
    app.signals.ui.msg = mock.MagicMock()
    app.threadPool = QThreadPool()
    app.threadPool.activeThreadCount = mock.MagicMock(return_value=0)
    dReg = DeviceRegistry(app, mount=mock.MagicMock())
    # Skip addDevices to avoid cascading initialization errors
    return dReg


# DeviceEntry — attribute access
def test_deviceEntryAttributes() -> None:
    entry = DeviceEntry(name="test", instance=object(), deviceType="camera", isConfigurable=True)
    assert entry.name == "test"
    assert entry.deviceType == "camera"
    assert entry.isConfigurable is True
    assert entry.stat is None


# DeviceEntry — convenience properties for instance attributes
def test_deviceEntrySignalsProperty() -> None:
    class MockInstance:
        def __init__(self):
            self.signals = "test_signals"

    entry = DeviceEntry(
        name="camera", instance=MockInstance(), deviceType="camera", isConfigurable=True
    )
    assert entry.signals == "test_signals"


def test_deviceEntryDataProperty() -> None:
    class MockInstance:
        def __init__(self):
            self.data = {"test_key": "test_value"}

    entry = DeviceEntry(
        name="camera", instance=MockInstance(), deviceType="camera", isConfigurable=True
    )
    assert entry.data == {"test_key": "test_value"}


def test_deviceEntryRunProperty() -> None:
    class MockInstance:
        def __init__(self):
            self.run = {"indi": "device_driver"}

    entry = DeviceEntry(
        name="camera", instance=MockInstance(), deviceType="camera", isConfigurable=True
    )
    assert entry.run == {"indi": "device_driver"}


def test_deviceEntryFrameworkProperty() -> None:
    class MockFramework:
        pass

    class MockInstance:
        def __init__(self):
            self.framework = "indi"

    entry = DeviceEntry(
        name="camera", instance=MockInstance(), deviceType="camera", isConfigurable=True
    )
    assert entry.framework == "indi"


def test_deviceEntryNoneInstanceRunProperty() -> None:
    entry = DeviceEntry(name="test", instance=None, deviceType="camera", isConfigurable=True)
    with pytest.raises(AttributeError, match="Device 'test' instance is None"):
        _ = entry.run


def test_deviceEntryNoneInstanceFrameworkProperty() -> None:
    entry = DeviceEntry(name="test", instance=None, deviceType="camera", isConfigurable=True)
    with pytest.raises(AttributeError, match="Device 'test' instance is None"):
        _ = entry.framework


# DeviceEntry — error handling for None instance
def test_deviceEntryNoneInstanceSignalsProperty() -> None:
    entry = DeviceEntry(name="test", instance=None, deviceType="camera", isConfigurable=True)
    with pytest.raises(AttributeError, match="Device 'test' instance is None"):
        _ = entry.signals


def test_deviceEntryNoneInstanceDataProperty() -> None:
    entry = DeviceEntry(name="test", instance=None, deviceType="camera", isConfigurable=True)
    with pytest.raises(AttributeError, match="Device 'test' instance is None"):
        _ = entry.data


# DeviceEntry — multiple properties on same entry
def test_deviceEntryMultipleProperties() -> None:
    """Test accessing multiple properties on the same entry."""

    class MockConfig:
        hostAddress = "192.168.1.1"

    class MockFramework:
        def __init__(self):
            self.config = MockConfig()

    class MockInstance:
        def __init__(self):
            self.signals = "camera_signals"
            self.data = {"exposure": 1.0}
            self.run = {"indi": MockFramework()}
            self.framework = "indi"

    entry = DeviceEntry(
        name="camera", instance=MockInstance(), deviceType="camera", isConfigurable=True
    )

    assert entry.signals == "camera_signals"
    assert entry.data == {"exposure": 1.0}
    assert "indi" in entry.run
    assert entry.run["indi"].config.hostAddress == "192.168.1.1"
    assert entry.framework == "indi"


# DeviceEntry — stat field variations
def test_deviceEntryStatFieldNone() -> None:
    entry = DeviceEntry(
        name="test", instance=object(), deviceType="camera", isConfigurable=True, stat=None
    )
    assert entry.stat is None


def test_deviceEntryStatFieldTrue() -> None:
    entry = DeviceEntry(
        name="test", instance=object(), deviceType="camera", isConfigurable=True, stat=True
    )
    assert entry.stat is True


def test_deviceEntryStatFieldFalse() -> None:
    entry = DeviceEntry(
        name="test", instance=object(), deviceType="camera", isConfigurable=True, stat=False
    )
    assert entry.stat is False
