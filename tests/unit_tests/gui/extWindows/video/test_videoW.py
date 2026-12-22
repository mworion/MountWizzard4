# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.gui.extWindows.video.videoW import VideoWindow
from mw4.gui.utilities.qtMain import MWidget
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = VideoWindow(app=makeApp(), title="Video")
    with mock.patch.object(func, "show"):
        yield func
        QApplication.processEvents()


def test_initConfig_variantA(function):
    function.initConfig()


def test_storeConfig_variantA(function):
    if "WindowVideo" in function.app.config:
        del function.app.config["WindowVideo"]

    function.storeConfig()


def test_storeConfig_variantB(function):
    function.app.config["WindowVideo"] = {}

    function.storeConfig()


def test_closeEvent_variantA(function):
    with mock.patch.object(function, "stopVideo"), mock.patch.object(MWidget, "closeEvent"):
        function.showWindow()
        function.closeEvent(QCloseEvent)


def test_showWindow(function):
    with mock.patch.object(function, "show"):
        function.showWindow()
