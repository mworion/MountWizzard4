# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.utilities import mountPower
from unittest import mock


@pytest.fixture
def app(qapp, makeApp):
    app = makeApp()
    with mock.patch.object(app.signals.ui, "msg"):
        yield app


def test_bootMount_success(app):
    config = app.dReg.mount.instance.config
    config.MAC = "00:00:00:00:00:00"
    config.wolBroadcast = "255.255.255.255"
    config.wolPort = 9
    with mock.patch.object(mountPower, "sendWakeOnLan") as mockSend:
        mountPower.bootMount(app)
    mockSend.assert_called_once_with("00:00:00:00:00:00", "255.255.255.255", 9, config.hostAddress)
    app.signals.ui.msg.emit.assert_called_once_with(
        0, "Mount", "Command", "Sent boot command to mount"
    )


@pytest.mark.parametrize("error", [OSError("fail"), ValueError("bad mac")])
def test_bootMount_failure(app, error):
    with mock.patch.object(mountPower, "sendWakeOnLan", side_effect=error):
        mountPower.bootMount(app)
    app.signals.ui.msg.emit.assert_called_once_with(2, "Mount", "Command", "Mount cannot be booted")


@pytest.mark.parametrize(
    "success, signalCalls, message",
    [
        (True, [mock.call(False)], (0, "Mount", "Command", "Shutting mount down")),
        (False, [], (2, "Mount", "Command", "Mount cannot be shutdown")),
    ],
)
def test_shutdownMount(app, success, signalCalls, message):
    instance = app.dReg.mount.instance
    with (
        mock.patch.object(instance.obsSite, "shutdown", return_value=success, create=True),
        mock.patch.object(instance.signals, "mountIsUp") as mockSignal,
    ):
        mountPower.shutdownMount(app)
    assert mockSignal.emit.call_args_list == signalCalls
    app.signals.ui.msg.emit.assert_called_once_with(*message)
