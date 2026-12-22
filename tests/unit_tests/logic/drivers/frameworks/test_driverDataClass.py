# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from mw4.logic.drivers.frameworks.driverDataClass import DriverData

data = {}
app = DriverData(data)


def test_storeAscomProperty_variantA():
    app.data = {"YES": 0}

    app.storePropertyToData(None, "YES")
    assert "YES" not in app.data


def test_storeAscomProperty_variantB():
    app.data = {"NO": 0}

    app.storePropertyToData(None, "YES")
    assert "YES" in app.data


def test_storeAscomProperty_variantC():
    app.data = {"YES": 0, "NO": 0}

    app.storePropertyToData(10, "YES")
    assert "YES" in app.data
    assert "NO" in app.data


def test_storeAscomProperty_variantD():
    app.data = {}

    app.storePropertyToData(10, "YES")
    assert "YES" in app.data


def test_storeAscomProperty_variantE():
    app.data = {"NO": 0}

    app.storePropertyToData(None, "YES")
    assert "YES" in app.data
    assert "NO" in app.data
