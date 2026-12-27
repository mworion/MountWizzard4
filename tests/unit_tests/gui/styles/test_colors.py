# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import pytest
from mw4.gui.styles.colors import colors


@pytest.fixture(autouse=True, scope="module")
def module(qapp):
    yield


NUMBER_COLOR_SETS = 5


def test_colors_variantA():
    assert len(colors) == 33


@pytest.mark.parametrize("name", colors)
def test_colors_definedForAllColorSets(name):
    assert len(colors[name]) == NUMBER_COLOR_SETS
    for color in colors[name]:
        assert len(color) == 4
        assert all(0 <= value <= 255 for value in color)


def luminance(color):
    values = [v / 255 for v in color[:3]]
    values = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
    return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]


@pytest.mark.parametrize("colorSet", [3, 4])
@pytest.mark.parametrize(
    "text, back",
    [
        ("M_HEAD", "M_CARD"),
        ("M_VALUE", "M_CARD"),
        ("M_OFF", "M_CARD"),
        ("M_TER", "M_PRIM2"),
        ("M_TER", "M_GREEN2"),
        ("M_TER", "M_YELLOW2"),
        ("M_TER", "M_RED2"),
        ("M_RED", "M_BACK"),
        ("M_YELLOW1", "M_BACK"),
    ],
)
def test_colors_panelThemesAreReadable(colorSet, text, back):
    light = luminance(colors[text][colorSet])
    dark = luminance(colors[back][colorSet])
    assert (light + 0.05) / (dark + 0.05) >= 4.5
