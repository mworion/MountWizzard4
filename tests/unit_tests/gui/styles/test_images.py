# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from importlib.resources import files
from mw4.gui.styles.images import images


@pytest.fixture(autouse=True, scope="module")
def module(qapp):
    yield


def test_forms_variantA():
    assert len(images) == 4


@pytest.mark.parametrize("name", images)
def test_images_existForAllColorSets(name):
    assert len(images[name]) == 5
    for image in images[name]:
        assert files("mw4").joinpath(f"assets/icon/{image}.svg").is_file()
