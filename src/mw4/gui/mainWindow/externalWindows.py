# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from mw4.base.appProtocol import AppProtocol
from mw4.gui.extWindows.analyse.analyseW import AnalyseWindow
from mw4.gui.extWindows.hemisphere.hemisphereW import HemisphereWindow
from mw4.gui.extWindows.image.imageW import ImageWindow
from mw4.gui.extWindows.keypadW import KeypadWindow
from mw4.gui.extWindows.measure.measureW import MeasureWindow
from mw4.gui.extWindows.messageW import MessageWindow
from mw4.gui.extWindows.satelliteHorW import SatelliteHorizonWindow
from mw4.gui.extWindows.satelliteMapW import SatelliteMapWindow
from mw4.gui.extWindows.setting.settingW import SettingWindow
from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow
from mw4.gui.extWindows.video.videoW import VideoWindow
from mw4.gui.utilities.qtHelpers import changeStyleDynamic
from PySide6.QtCore import SignalInstance
from PySide6.QtWidgets import QPushButton
from typing import Protocol


class ExtendedWindow(Protocol):
    @property
    def destroyed(self) -> SignalInstance: ...

    def initConfig(self) -> None: ...

    def storeConfig(self) -> None: ...

    def showWindow(self) -> None: ...

    def close(self) -> bool: ...


@dataclass
class ExternalWindow:
    button: QPushButton
    name: str
    windowClass: Callable[[AppProtocol, str], ExtendedWindow]
    instance: ExtendedWindow | None = None
    token: object | None = None


class ExternalWindows:
    def __init__(self, mainW) -> None:
        self.log = logging.getLogger("MW4")
        self.mainW = mainW
        self.app = mainW.app

        self.uiWindows: dict[str, ExternalWindow] = self.createWindowTable()
        self.setupSignals()

    def createWindowTable(self) -> dict[str, ExternalWindow]:
        ui = self.mainW.ui
        return {
            "showMessageW": ExternalWindow(ui.openMessageW, "MessageDialog", MessageWindow),
            "showHemisphereW": ExternalWindow(
                ui.openHemisphereW, "HemisphereDialog", HemisphereWindow
            ),
            "showImageW": ExternalWindow(ui.openImageW, "ImageDialog", ImageWindow),
            "showMeasureW": ExternalWindow(ui.openMeasureW, "MeasureDialog", MeasureWindow),
            "showSatelliteMapW": ExternalWindow(
                ui.openSatelliteMapW, "SatelliteMapDialog", SatelliteMapWindow
            ),
            "showSatelliteHorizonW": ExternalWindow(
                ui.openSatelliteHorizonW, "SatelliteHorizonDialog", SatelliteHorizonWindow
            ),
            "showAnalyseW": ExternalWindow(ui.openAnalyseW, "AnalyseDialog", AnalyseWindow),
            "showVideoW1": ExternalWindow(ui.openV1, "Video1", VideoWindow),
            "showVideoW2": ExternalWindow(ui.openV2, "Video2", VideoWindow),
            "showVideoW3": ExternalWindow(ui.openV3, "Video3", VideoWindow),
            "showVideoW4": ExternalWindow(ui.openV4, "Video4", VideoWindow),
            "showKeypadW": ExternalWindow(ui.openKeypadW, "KeypadDialog", KeypadWindow),
            "showSimulatorW": ExternalWindow(ui.mountConnected, "SimulatorDialog", SimulatorWindow),
            "showSettingW": ExternalWindow(ui.setting, "SettingDialog", SettingWindow),
        }

    def setupSignals(self) -> None:
        for key, window in self.uiWindows.items():
            window.button.clicked.connect(partial(self.toggleWindow, key))
        self.app.timeMgr.update1s.connect(self.updateWindowsStats)

    def updateWindowsStats(self) -> None:
        for window in self.uiWindows.values():
            changeStyleDynamic(window.button, "run", "true" if window.instance else "false")

    def storeConfigExtendedWindows(self) -> None:
        for key, window in self.uiWindows.items():
            self.app.config[key] = window.instance is not None
            if window.instance:
                window.instance.storeConfig()

    def deleteWindowResource(self, key: str, token: object) -> None:
        window = self.uiWindows[key]
        if window.token is token:
            window.instance = None
            window.token = None

    def buildWindow(self, key: str) -> None:
        window = self.uiWindows[key]
        token = object()
        instance = window.windowClass(self.app, window.name)
        window.instance = instance
        window.token = token
        instance.destroyed.connect(partial(self.deleteWindowResource, key, token))
        instance.initConfig()
        instance.showWindow()

    def showExtendedWindows(self) -> None:
        for key in self.uiWindows:
            if not self.app.config.get(key, False):
                continue
            self.log.debug("Build window    : %s", key)
            self.buildWindow(key)

    def toggleWindow(self, key: str) -> None:
        window = self.uiWindows[key]
        if window.instance:
            window.instance.close()
        else:
            self.buildWindow(key)

    def closeExtendedWindows(self) -> None:
        for key, window in self.uiWindows.items():
            if not window.instance:
                continue
            self.log.debug("Close window    : %s", key)
            window.instance.close()
