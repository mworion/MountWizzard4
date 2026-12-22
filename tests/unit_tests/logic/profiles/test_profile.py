# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import glob
import json
import mw4.logic.profiles
import os
import pytest
import yaml
from mw4.logic.profiles.profile import (
    defaultConfig,
    loadConfig,
    loadLegacyConfig,
    loadProfileStart,
    loadYamlConfig,
    saveConfig,
)
from pathlib import Path
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def setup():
    cleanConfigFiles()


@pytest.fixture(autouse=True)
def resetConfigFiles():
    cleanConfigFiles()


def cleanConfigFiles():
    files = glob.glob("tests/work/config/*.yaml")
    for f in files:
        os.remove(f)
    f = "tests/work/config/profile"
    if os.path.isfile(f):
        os.remove(f)


def test_loadProfile_osError():
    val = loadConfig(Path("tests/work/config/nonexistent_file.yaml"), None)
    assert val == defaultConfig()


def test_loadProfile_yamlError():
    with (
        mock.patch("builtins.open", mock.mock_open(read_data="data")),
        mock.patch.object(yaml, "safe_load", side_effect=yaml.YAMLError),
    ):
        val = loadConfig(Path("tests/work/config/config.yaml"), None)
    assert val == defaultConfig()


def test_loadYamlConfig_osError():
    assert loadYamlConfig(Path("tests/work/config/nonexistent_file.yaml")) == ({}, [], [])


def test_loadLegacyConfig_osError():
    val = loadLegacyConfig(Path("tests/work/config/nonexistent_file.cfg"), None)
    assert val == ({}, [], [])


def test_loadLegacyConfig_jsonError():
    with open("tests/work/config/bad.cfg", "w") as outfile:
        outfile.write("no json")
    assert loadLegacyConfig(Path("tests/work/config/bad.cfg"), None) == ({}, [], [])
    os.remove("tests/work/config/bad.cfg")


def test_loadLegacyConfig_wrongVersion():
    with open("tests/work/config/old.cfg", "w") as outfile:
        json.dump({"version": "3.0"}, outfile)
    with mock.patch.object(mw4.logic.profiles.profile, "deviceSchemaFromRegistry", return_value={}):
        val = loadLegacyConfig(Path("tests/work/config/old.cfg"), None)
    os.remove("tests/work/config/old.cfg")
    assert val == ({}, [], [])


def test_loadLegacyConfig_valid():
    with open("tests/work/config/old.cfg", "w") as outfile:
        json.dump({"version": "4.1", "profileName": "x"}, outfile)
    with mock.patch.object(mw4.logic.profiles.profile, "deviceSchemaFromRegistry", return_value={}):
        val, warnings, notes = loadLegacyConfig(Path("tests/work/config/old.cfg"), None)
    os.remove("tests/work/config/old.cfg")
    assert isinstance(warnings, list)
    assert isinstance(notes, list)
    assert val["version"] == "5.0"
    assert val["profileName"] == "old"


def test_loadConfig_legacy():
    with mock.patch.object(
        mw4.logic.profiles.profile,
        "loadLegacyConfig",
        return_value=({"version": "5.0"}, ["w"], ["n"]),
    ):
        val = loadConfig(Path("tests/work/config/old.cfg"), None)
    assert val == ({"version": "5.0", "profileName": "old"}, ["w"], ["n"])


def test_defaultConfig():
    val, warnings, notes = defaultConfig()
    assert warnings == []
    assert notes == []
    assert val["profileName"] == "config"
    assert val["version"] == "5.0"


def test_loadProfile_variantA():
    config, _, _ = defaultConfig()
    config["WindowMain"] = {}
    config["WindowMain"]["resetTabOrder"] = True
    config["WindowMain"]["orderMain"] = {
        "00": "Environ",
        "index": 0,
    }
    with open("tests/work/config/config.yaml", "w") as outfile:
        yaml.dump(config, outfile)

    with mock.patch.object(yaml, "safe_load", return_value={}):
        val = loadConfig(Path("tests/work/config/config.yaml"), None)
        assert val == defaultConfig()


def test_loadProfile_variantB():
    config, _, _ = defaultConfig()
    config["WindowMain"] = {}
    config["WindowMain"]["resetTabOrder"] = True
    config["WindowMain"]["orderMain"] = {
        "00": "Environ",
        "index": 0,
    }
    with open("tests/work/config/config.yaml", "w") as outfile:
        yaml.dump(config, outfile)

    val, _, _ = loadConfig(Path("tests/work/config/config.yaml"), None)
    assert "orderMain" in val["WindowMain"]


def test_loadProfile_variantC():
    config, _, _ = defaultConfig()
    config["WindowMain"] = {}
    config["WindowMain"]["resetTabOrder"] = True
    config["WindowMain"]["orderMain"] = {
        "00": "Environ",
        "index": 0,
    }
    config["version"] = "0.0"
    with open("tests/work/config/config.yaml", "w") as outfile:
        yaml.dump(config, outfile)

    val, _, _ = loadConfig(Path("tests/work/config/config.yaml"), None)
    assert "WindowMain" not in val


def test_loadProfileStart_variantA():
    val = loadProfileStart(Path("tests/work/config"))
    assert val == defaultConfig()


def test_loadProfileStart_variantB():
    with open("tests/work/config/profile", "w") as outfile:
        outfile.write("test")

    config, _, _ = defaultConfig()
    config["WindowMain"] = {}
    with open("tests/work/config/config.yaml", "w") as outfile:
        yaml.dump(config, outfile)

    val = loadProfileStart(Path("tests/work/config"))
    assert val == ({"profileName": "config", "version": "5.0"}, [], [])


def test_loadProfileStart_variantC():
    with open("tests/work/config/profile", "w") as outfile:
        outfile.write("config")

    config, _, _ = defaultConfig()
    config["WindowMain"] = {}
    with open("tests/work/config/config.yaml", "w") as outfile:
        yaml.dump(config, outfile)

    with mock.patch.object(
        mw4.logic.profiles.profile,
        "loadYamlConfig",
        return_value=({"profileName": "config"}, [], []),
    ):
        val = loadProfileStart(Path("tests/work/config"))
    assert val == ({"profileName": "config"}, [], [])


def test_saveProfile_variantA():
    config = {"profileName": "config"}

    saveConfig(Path("tests/work/config/config.yaml"), config)
    assert os.path.isfile("tests/work/config/config.yaml")
    assert os.path.isfile("tests/work/config/profile")
    with open("tests/work/config/profile") as infile:
        name = infile.readline().strip()
    assert name == "config"


def test_saveProfile_variantB():
    config = {"profileName": "config"}

    saveConfig(Path("tests/work/config/config.yaml"), config)
    assert os.path.isfile("tests/work/config/config.yaml")
    assert os.path.isfile("tests/work/config/profile")
    with open("tests/work/config/profile") as infile:
        name = infile.readline().strip()
    assert name == "config"


def test_saveProfile_variantC():
    config = {"profileName": "new"}

    saveConfig(Path("tests/work/config/new.yaml"), config)
    assert os.path.isfile("tests/work/config/new.yaml")
    assert os.path.isfile("tests/work/config/profile")
    with open("tests/work/config/profile") as infile:
        name = infile.readline().strip()
    assert name == "new"


def test_saveProfile_variantD():
    saveConfig(Path("tests/work/config/config.yaml"), defaultConfig()[0])
    assert os.path.isfile("tests/work/config/config.yaml")
    assert os.path.isfile("tests/work/config/profile")
    with open("tests/work/config/profile") as infile:
        name = infile.readline().strip()
    assert name == "config"


def test_saveProfile_variantE():
    saveConfig(Path("tests/work/config/new.yaml"), defaultConfig()[0])
    assert os.path.isfile("tests/work/config/new.yaml")
    assert os.path.isfile("tests/work/config/profile")
    with open("tests/work/config/profile") as infile:
        name = infile.readline().strip()
    assert name == "new"
