# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
from mw4.base.appProtocol import AppProtocol
from mw4.base.ethernet import sendWakeOnLan

log = logging.getLogger("MW4")


def bootMount(app: AppProtocol) -> None:
    msg = app.signals.ui.msg
    config = app.dReg.mount.instance.config
    log.debug("MAC: [%s], [%s]:[%s]", config.MAC, config.wolBroadcast, config.wolPort)
    try:
        sendWakeOnLan(config.MAC, config.wolBroadcast, config.wolPort, config.hostAddress)
    except (OSError, ValueError) as e:
        log.warning("Boot mount failed: %s", e)
        msg.emit(2, "Mount", "Command", "Mount cannot be booted")
        return
    msg.emit(0, "Mount", "Command", "Sent boot command to mount")


def shutdownMount(app: AppProtocol) -> None:
    msg = app.signals.ui.msg
    app.dReg.setStat("mount", False)
    if app.dReg.mount.instance.obsSite.shutdown():
        # the signal drives MountDevice.startupMountData, which resets
        # mountIsUp and emits deviceDisconnected
        app.dReg.mount.instance.signals.mountIsUp.emit(False)
        msg.emit(0, "Mount", "Command", "Shutting mount down")
    else:
        msg.emit(2, "Mount", "Command", "Mount cannot be shutdown")
