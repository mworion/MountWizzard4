# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pytest
import shutil
from astropy.io import fits
from mw4.logic.file.fileHandler import FileHandler, FileHandlerSignals
from pathlib import Path
from unittest import mock
from xisf import XISF


class Parent:
    def __init__(self, app):
        self.app = app


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    func = FileHandler(Parent(makeApp()), Path())
    yield func


def test_signals(function):
    FileHandlerSignals()


def test_debayerImage_variantA(function):
    function.w = 100
    function.h = 100
    function.image = np.random.rand(100, 100)
    suc = function.debayerImage("GBRG")
    assert suc
    assert function.image.shape == (100, 100)


def test_debayerImage_variantB(function):
    function.w = 100
    function.h = 100
    function.image = np.random.rand(100, 100)
    suc = function.debayerImage("RGGB")
    assert suc
    assert function.image.shape == (100, 100)


def test_debayerImage_variantC(function):
    function.w = 100
    function.h = 100
    function.image = np.random.rand(100, 100)
    suc = function.debayerImage("GRBG")
    assert suc
    assert function.image.shape == (100, 100)


def test_debayerImage_variantD(function):
    function.w = 100
    function.h = 100
    function.image = np.random.rand(100, 100)
    suc = function.debayerImage("BGGR")
    assert suc
    assert function.image.shape == (100, 100)


def test_debayerImage_variantE(function):
    function.w = 100
    function.h = 100
    function.image = np.random.rand(100, 100)
    suc = function.debayerImage("test")
    assert not suc
    assert function.image.shape == (100, 100)


def test_cleanImageFormat_variantA(function):
    function.image = np.random.rand(100, 100) + 1
    function.flipV = False
    function.flipH = True
    function.cleanImageFormat()
    assert function.image.dtype == np.dtype("uint8")


def test_checkValidImageFormat_variantA(function):
    function.image = None
    suc = function.checkValidImageFormat()
    assert not suc


def test_checkValidImageFormat_variantB(function):
    function.image = np.random.rand(100, 100)
    function.header = None
    suc = function.checkValidImageFormat()
    assert not suc


def test_checkValidImageFormat_variantC(function):
    function.image = np.random.rand(100, 100)
    function.header = {}
    suc = function.checkValidImageFormat()
    assert not suc


def test_checkValidImageFormat_variantD(function):
    function.image = np.random.rand(100, 100)
    function.header = {"NAXIS": 2}
    suc = function.checkValidImageFormat()
    assert suc


def test_loadFITS_variantA(function):
    class Data:
        data = np.random.rand(100, 100)
        header = None

    class HDUList:
        def __enter__(self):
            return [Data(), Data()]

        def __exit__(self, exc_type, exc_val, exc_tb):
            return

    with mock.patch.object(fits, "open", return_value=HDUList()):
        function.loadFITS()


def test_loadFITS_variantB(function):
    class Data:
        data = None
        header = None

    class HDUList:
        def __enter__(self):
            return [Data(), Data()]

        def __exit__(self, exc_type, exc_val, exc_tb):
            return

    with mock.patch.object(fits, "open", return_value=HDUList()):
        function.loadFITS()


def test_convHeaderXISF2FITS(function):
    header = {
        "FITSKeywords": {
            "COMMENT": [{"value": "test", "comment": "test"}],
            "SIMPLE": [{"value": "T", "comment": "test"}],
        },
        "geometry": (1000, 2000, 3),
    }
    h = function.convHeaderXISF2FITS(header)
    assert h["NAXIS"] == 2
    assert h["NAXIS1"] == 1000
    assert h["NAXIS2"] == 2000
    assert "SIMPLE" in h
    assert "EXTEND" in h


def test_loadXSIF(function):
    img = np.ones((100, 100, 1))
    with (
        mock.patch.object(XISF, "read", return_value=img),
        mock.patch.object(function, "convHeaderXISF2FITS"),
    ):
        function.loadXISF()


def test_workerLoadImage_variantA(function):
    imageFileName = Path("tests/work/image/m51.fit")
    with (
        mock.patch.object(function, "loadFITS"),
        mock.patch.object(function, "checkValidImageFormat", return_value=False),
    ):
        function.runnerLoadImage(imageFileName)


def test_workerLoadImage_variantB(function):
    imageFileName = Path("tests/work/image/m51.xisf")
    with (
        mock.patch.object(function, "loadXISF"),
        mock.patch.object(function, "checkValidImageFormat", return_value=False),
    ):
        function.runnerLoadImage(imageFileName)


def test_workerLoadImage_variantC(function):
    function.header = {
        "BAYERPAT": "RGGB  ",
        "CTYPE1": "DEF",
        "CTYPE2": "DEF",
        "NAXIS": 2,
        "NAXIS1": 100,
        "NAXIS2": 200,
    }

    imageFileName = Path("tests/work/image/m51.fit")
    with (
        mock.patch.object(function, "loadFITS"),
        mock.patch.object(function, "checkValidImageFormat", return_value=True),
        mock.patch.object(function, "cleanImageFormat"),
        mock.patch.object(function, "debayerImage"),
    ):
        function.runnerLoadImage(imageFileName)


def test_loadImage_variantA(function):
    with mock.patch.object(function.threadPool, "start"):
        function.loadImage()


def test_loadImage_variantB(function):
    imageFileName = Path("tests/work/image/m51.fit")
    shutil.copy("tests/testData/m51.fit", "tests/work/image/m51.fit")
    with mock.patch.object(function.threadPool, "start"):
        function.loadImage(imageFileName)
        function.workerLoadImage.release()


def test_cleanImageFormat_variantB(function):
    function.image = np.random.rand(100, 100) + 1
    function.flipV = True
    function.flipH = False
    function.cleanImageFormat()
    assert function.image.dtype == np.dtype("uint8")


def test_workerLoadImage_variantD(function):
    function.header = {
        "CTYPE1": "DEF",
        "CTYPE2": "DEF",
        "NAXIS": 2,
        "NAXIS1": 100,
        "NAXIS2": 200,
    }
    imageFileName = Path("tests/work/image/m51.png")
    with (
        mock.patch.object(function, "checkValidImageFormat", return_value=True),
        mock.patch.object(function, "cleanImageFormat"),
        mock.patch.object(function, "debayerImage") as debayer,
    ):
        function.runnerLoadImage(imageFileName)
        debayer.assert_not_called()
