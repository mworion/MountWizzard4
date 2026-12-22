# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from functools import partial
from mw4.gui.mainWaddon.tabAddon import TabAddon
from PySide6.QtCore import Slot
from skyfield.api import Angle
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mw4.gui.mainWindow.mainWindow import MainWindow


class Park(TabAddon):
    def __init__(self, mainW: "MainWindow") -> None:
        super().__init__(mainW)
        self.mainW = mainW
        self.app = mainW.app
        self.msg = mainW.app.signals.ui.msg
        self.ui = mainW.ui
        self.parkButtons: list = []
        for i in range(10):
            self.parkButtons.append(getattr(self.ui, f"parkButton{i:1d}"))
            self.parkButtons[i].setEnabled(False)
            self.parkButtons[i].clicked.connect(partial(self.slewToPark, i))
        self.app.signals.system.parkChanged.connect(self.updateParkButtonText)

    def initConfig(self) -> None:
        config = self.app.config.get("MountPark", {})
        self.mainW.ui.parkMountAfterSlew.setChecked(config.get("ParkMountAfterSlew", False))
        self.updateParkButtonText()

    def storeConfig(self) -> None:
        config = {"ParkMountAfterSlew": self.mainW.ui.parkMountAfterSlew.isChecked()}
        self.app.config["MountPark"] = config

    @Slot()
    def updateParkButtonText(self) -> None:
        config = self.app.config.get("SettingPark", {})
        for i in range(10):
            text = config.get(f"ParkText{i:1d}")
            self.parkButtons[i].setText(text)
            self.parkButtons[i].setEnabled(bool(text))
            icon = "park" if bool(text) else "question"
            self.mainW.wIcon(self.parkButtons[i], icon)

    @Slot()
    def parkAtPos(self) -> None:
        self.app.dReg.mount.signals.slewed.disconnect(self.parkAtPos)
        if not self.app.dReg.mount.instance.obsSite.parkOnActualPosition():
            self.msg.emit(2, "Mount", "Command", "Cannot park at current position")

    def slewToPark(self, index: int) -> None:
        config = self.app.config.get("SettingPark", {})
        altValue = Angle(degrees=config.get(f"ParkAlt{index:1d}"))
        azValue = Angle(degrees=config.get(f"ParkAz{index:1d}"))
        parkTextValue = config.get(f"ParkText{index:1d}")
        obsSite = self.app.dReg.mount.instance.obsSite
        with self.app.dReg.mount.instance.targetLock:
            suc = obsSite.setTargetAltAz(altValue, azValue) and obsSite.startSlewing(
                slewType="notrack"
            )
        if not suc:
            self.msg.emit(2, "Mount", "Command error", f"Cannot slew to {parkTextValue}")
            return
        self.msg.emit(0, "Mount", "Command", f"Slew to {parkTextValue}")
        if not self.ui.parkMountAfterSlew.isChecked():
            return
        self.app.dReg.mount.signals.slewed.connect(self.parkAtPos)
