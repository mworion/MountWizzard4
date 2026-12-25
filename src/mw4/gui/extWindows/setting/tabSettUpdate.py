# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
from astropy.utils import data, iers
from mw4.base.loggerMW import setCustomLoggingLevel
from PySide6.QtCore import QObject, Slot, QSignalBlocker
from typing import Any


class SettUpdate(QObject):
    log = logging.getLogger("MW4")

    def __init__(self, parentW: Any) -> None:
        super().__init__(parentW)
        self.parentW = parentW
        self.app = parentW.app
        self.msg = parentW.app.signals.ui.msg
        self.ui = parentW.ui
        self.ui.loglevelInfo.clicked.connect(self.setLoggingLevel)
        self.ui.loglevelDebug.clicked.connect(self.setLoggingLevel)
        self.ui.loglevelTrace.clicked.connect(self.setLoggingLevel)
        self.ui.isOnline.clicked.connect(self.setOnlineMode)
        self.ui.isOnline.clicked.connect(self.storeConfig)
        self.ui.ageDatabases.valueChanged.connect(self.storeConfig)
        self.ui.ageDatabases.valueChanged.connect(self.sendSignalDatabaseAgeChanged)
        self.app.signals.system.onlineModeChanged.connect(self.setupIERS)
        self.ui.unitTimeUTC.clicked.connect(self.setTimeBaseUTC)
        self.ui.unitTimeLocal.clicked.connect(self.setTimeBaseLocal)

    def initConfig(self) -> None:
        config = self.app.config.get("SettingUpdate", {})
        self.ui.loglevelInfo.setChecked(config.get("loglevelInfo", False))
        self.ui.loglevelDebug.setChecked(config.get("loglevelDebug", True))
        self.ui.loglevelTrace.setChecked(config.get("loglevelTrace", False))
        self.ui.isOnline.setChecked(config.get("isOnline", False))
        with QSignalBlocker(self.ui.ageDatabases):
            self.ui.ageDatabases.setValue(config.get("ageDatabases", 1))
        self.ui.unitTimeUTC.setChecked(self.app.timeMgr.unitTimeUTC)
        self.ui.unitTimeLocal.setChecked(not self.app.timeMgr.unitTimeUTC)
        self.setLoggingLevel()
        self.setOnlineMode()
        self.setupIERS()

    def storeConfig(self) -> None:
        config = self.app.config.setdefault("SettingUpdate", {})
        config["isOnline"] = self.ui.isOnline.isChecked()
        config["loglevelInfo"] = self.ui.loglevelInfo.isChecked()
        config["loglevelDebug"] = self.ui.loglevelDebug.isChecked()
        config["loglevelTrace"] = self.ui.loglevelTrace.isChecked()
        config["ageDatabases"] = self.ui.ageDatabases.value()

    @Slot()
    def sendSignalDatabaseAgeChanged(self) -> None:
        self.app.signals.system.databaseAgeChanged.emit()

    @Slot()
    def setupIERS(self) -> None:
        if self.app.isOnline:
            iers.conf.auto_download = True
            iers.conf.auto_max_age = 30
            data.conf.allow_internet = True
        else:
            iers.conf.auto_download = False
            iers.conf.auto_max_age = 99999
            data.conf.allow_internet = False

    def setOnlineMode(self) -> None:
        isOnline = self.ui.isOnline.isChecked()
        if not self.app.isOnline and isOnline:
            self.msg.emit(0, "System", "Online", "Online mode activated")
        elif self.app.isOnline and not isOnline:
            self.msg.emit(0, "System", "Online", "Online mode deactivated")
        self.app.isOnline = isOnline
        self.app.signals.system.onlineModeChanged.emit()

    def setLoggingLevel(self) -> None:
        if self.ui.loglevelInfo.isChecked():
            setCustomLoggingLevel(self.app, "INFO")
        elif self.ui.loglevelTrace.isChecked():
            setCustomLoggingLevel(self.app, "TRACE")
        else:
            setCustomLoggingLevel(self.app, "DEBUG")

    def setTimeBaseUTC(self) -> None:
        self.app.timeMgr.unitTimeUTC = True
        self.app.signals.system.timebaseChanged.emit()

    def setTimeBaseLocal(self) -> None:
        self.app.timeMgr.unitTimeUTC = False
        self.app.signals.system.timebaseChanged.emit()
