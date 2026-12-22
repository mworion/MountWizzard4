# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import builtins
import gc
import os
import pytest
import requests
import shutil
from mw4.gui.extWindows.downloadPopupW import DownloadPopup
from mw4.gui.utilities.qtMain import MWidget
from pathlib import Path
from PySide6.QtCore import QEventLoop
from PySide6.QtWidgets import QApplication
from typing import ClassVar
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    widget = MWidget()
    widget.app = makeApp()
    window = DownloadPopup(parentWidget=widget, url="http://localhost", dest=Path())
    window.parentW = widget
    yield window
    if window.loop is not None and window.loop.isRunning():
        window.loop.quit()
    window.workerDownloadFile = None
    window.close()
    window.deleteLater()
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


@pytest.fixture
def mockedTimer(monkeypatch):
    def immediate(ms, callback):
        callback()

    monkeypatch.setattr(
        "mw4.gui.extWindows.downloadPopupW.QTimer.singleShot", staticmethod(immediate)
    )


def test_setIcon(function):
    function.setIcon()


def test_showWindow(function):
    with mock.patch.object(function, "show"):
        function.showWindow()
        function.show.assert_called_once()
        assert function.titleBar.windowFixed
        assert function.minimumHeight() <= 150
        assert function.minimumWidth() <= 400


def test_setProgressBarColor(function):
    function.setProgressBarColor("red")
    assert "red" in function.ui.progressBar.styleSheet()


def test_setProgressBarToValue(function):
    function.setProgressBarToValue(0)
    assert function.ui.progressBar.value() == 0


def test_setStatusTextToValue(function):
    function.setStatusTextToValue("test")
    assert function.ui.statusText.text() == "test"


def test_getFileFromUrl_variantA(function):
    class Response:
        headers: ClassVar = {}
        text = "test"
        status_code = 200

        @staticmethod
        def iter_content(_):
            return [b"s" * 512]

    function.cancel = False
    with (
        mock.patch.object(requests, "get", return_value=Response()),
        mock.patch.object(builtins, "open"),
    ):
        suc = function.getFileFromUrl("http://localhost", Path("tests/work/temp/test.txt"))
        assert suc


def test_getFileFromUrl_variantB(function):
    class Response:
        headers: ClassVar = {}
        text = "test"
        status_code = 200

        @staticmethod
        def iter_content(_):
            return [b"s" * 512]

    with (
        mock.patch.object(requests, "get", return_value=Response()),
        mock.patch.object(builtins, "open"),
    ):
        suc = function.getFileFromUrl("http://localhost", Path("tests/work/temp/test.txt"))
        assert suc


def test_getFileFromUrl_variantC(function):
    class Response:
        headers: ClassVar = {}
        text = "test"
        status_code = 500

        @staticmethod
        def iter_content(_):
            return [b"s" * 512]

    with (
        mock.patch.object(requests, "get", return_value=Response()),
        mock.patch.object(builtins, "open"),
    ):
        suc = function.getFileFromUrl("http://localhost", Path("tests/work/temp/test.txt"))
        assert not suc


def test_unzipFile(function):
    shutil.copy("tests/testData/test.json.gz", "tests/work/temp/test.json.gz")
    function.unzipFile(Path("tests/work/temp/test.json.gz"), Path("tests/work/temp/test.json"))
    assert os.path.isfile("tests/work/temp/test.json")


def test_downloadFileWorker_variantB(function):
    shutil.copy("tests/testData/visual.txt", "tests/work/temp/test.txt")
    with mock.patch.object(function, "getFileFromUrl", return_value=False):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt")
        )
        assert not suc


def test_downloadFileWorker_variantC(function):
    with mock.patch.object(function, "getFileFromUrl", return_value=True, side_effect=TimeoutError):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt")
        )
        assert not suc


def test_downloadFileWorker_variantD(function):
    with mock.patch.object(function, "getFileFromUrl", return_value=True, side_effect=OSError):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt")
        )
        assert not suc


def test_downloadFileWorker_variantE(function):
    with mock.patch.object(function, "getFileFromUrl", return_value=True):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt"), unzip=True
        )
        assert not suc


def test_downloadFileWorker_variantF(function):
    with mock.patch.object(
        function,
        "getFileFromUrl",
        return_value=True,
    ):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt"), unzip=False
        )
        assert suc


def test_downloadFileWorker_variantG(function):
    with (
        mock.patch.object(function, "getFileFromUrl", return_value=True),
        mock.patch.object(function, "unzipFile", side_effect=OSError),
    ):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt"), unzip=True
        )
        assert not suc


def test_downloadFileWorker_variantH(function):
    with (
        mock.patch.object(function, "getFileFromUrl", return_value=True),
        mock.patch.object(function, "unzipFile"),
    ):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt"), unzip=True
        )
        assert suc


def test_downloadFileWorker_variantI(function):
    with (
        mock.patch.object(function, "getFileFromUrl", return_value=False),
        mock.patch.object(function, "unzipFile"),
    ):
        suc = function.runnerDownloadFile(
            url="http://localhost", dest=Path("tests/work/temp/test.txt")
        )
        assert not suc


def test_closePopup_variantA(function, mockedTimer):
    with mock.patch.object(function, "close") as mockClose:
        function.closePopup(True)
    assert function.returnValues["success"] is True
    mockClose.assert_called_once()


def test_closePopup_variantB(function, mockedTimer):
    with mock.patch.object(function, "close") as mockClose:
        function.closePopup(False)
    assert function.returnValues["success"] is False
    mockClose.assert_called_once()


def test_exec_variantA(function):
    with (
        mock.patch.object(function, "showWindow"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch("mw4.gui.extWindows.downloadPopupW.QEventLoop") as mock_loop_cls,
    ):
        mock_loop = mock.MagicMock(spec=QEventLoop)
        mock_loop_cls.return_value = mock_loop
        function.returnValues["success"] = True
        result = function.exec()
        assert result
        mock_loop.exec.assert_called_once()


def test_exec_variantB(function):
    with (
        mock.patch.object(function, "showWindow"),
        mock.patch.object(function.threadPool, "start"),
        mock.patch("mw4.gui.extWindows.downloadPopupW.QEventLoop") as mock_loop_cls,
    ):
        mock_loop = mock.MagicMock(spec=QEventLoop)
        mock_loop_cls.return_value = mock_loop
        function.returnValues["success"] = False
        result = function.exec()
        assert not result
        mock_loop.exec.assert_called_once()


def test_download_variantA(function):
    with mock.patch.object(DownloadPopup, "exec", return_value=True):
        result = DownloadPopup.download(function.parentW, "http://localhost", Path())
        assert result


def test_download_variantB(function):
    with mock.patch.object(DownloadPopup, "exec", return_value=False):
        result = DownloadPopup.download(function.parentW, "http://localhost", Path())
        assert not result


def test_getFileFromUrl_variantD(function):
    class Response:
        headers: ClassVar = {}
        text = "test"
        status_code = 200

        @staticmethod
        def iter_content(_):
            return [b""]

    with (
        mock.patch.object(requests, "get", return_value=Response()),
        mock.patch.object(builtins, "open"),
    ):
        suc = function.getFileFromUrl("http://localhost", Path("tests/work/temp/test.txt"))
        assert suc
