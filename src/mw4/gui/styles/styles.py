# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
import pyqtgraph as pg
from functools import cache
from importlib.resources import as_file, files
from mw4.base import platformInfo
from mw4.gui.styles.colors import colors
from mw4.gui.styles.images import images
from mw4.gui.styles.shapes import shapes
from PySide6.QtGui import QIcon
from typing import Any, ClassVar


@cache
def loadTemplate(name: str) -> str:
    return files("mw4").joinpath(f"assets/styles/{name}.qss").read_text(encoding="utf-8")


class Styles:
    COLOR_MAPS_STRINGS: ClassVar = ["CET-L2", "plasma", "cividis", "magma", "CET-D1A"]
    # follow the transparency setting
    BACKGROUND_KEYS: ClassVar = [
        "M_BACK",
        "M_BACK1",
        "M_CARD",
        "M_BUTTON",
        "M_BUTTON1",
        "M_FIELD",
        "M_FIELD1",
        "M_PLAIN",
    ]

    colorSet: int = 0
    cachedColorSet: int = 0
    transparency: float = 1.0
    cachedTransparency: float = 1
    cachedStyle: str = ""

    def __getattr__(self, name: str) -> list:
        if not name.startswith("M_"):
            raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
        if name.endswith("a"):
            val = colors[name[:-1]][self.colorSet].copy()
            val[3] = int(val[3] * self.transparency)
            return val
        else:
            val = colors[name][self.colorSet][0:3]
            return val

    @property
    def mw4Style(self) -> str:
        if (
            not self.cachedStyle
            or self.cachedColorSet != self.colorSet
            or self.cachedTransparency != self.transparency
        ):
            self.cachedStyle = self.renderStyle(self.styleTemplate())
            self.cachedColorSet = self.colorSet
            self.cachedTransparency = self.transparency
        return self.cachedStyle

    @staticmethod
    def styleTemplate() -> str:
        platformStyle = "mac" if platformInfo.IS_MAC else "nonMac"
        return loadTemplate(platformStyle) + loadTemplate("basic")

    @property
    def colorMapStyle(self) -> list[Any]:
        return self.generateCMaps()

    def __init__(self) -> None:
        with as_file(files("mw4").joinpath("assets/icon/mw4.ico")) as icon:
            self.mwIcon = QIcon(str(icon))

    @staticmethod
    def hex2rgb(val: str) -> list[int]:
        val = val.lstrip("#")
        r = int(val[0:2], 16)
        g = int(val[2:4], 16)
        b = int(val[4:6], 16)
        if len(val) > 6:
            return [r, g, b, int(val[6:8], 16)]
        else:
            return [r, g, b]

    @staticmethod
    def rgb2hex(val: list[int]) -> str:
        colHex = f"#{val[0]:02x}{val[1]:02x}{val[2]:02x}"
        if len(val) == 4:
            colHex = f"{colHex}{val[3]:02x}"
        return colHex

    @staticmethod
    def findKeysInLine(line: str, keyChar: str) -> list:
        keys = []
        start = 0
        end = 0
        while start < len(line):
            start = line.find(keyChar, end)
            if start == -1:
                break
            end = line.find(keyChar, start + 1)
            keys.append(line[start + 1 : end])
        return keys

    def replaceImage(self, line: str) -> str:
        for key in self.findKeysInLine(line, "$"):
            if key not in images:
                continue
            keyExt = images[key][self.colorSet]
            with as_file(files("mw4").joinpath(f"assets/icon/{keyExt}.svg")) as imageFile:
                temp = (
                    str(imageFile).replace("\\", "/") if platformInfo.IS_WINDOWS else str(imageFile)
                )
                line = line.replace(f"${key}$", temp)
        return line

    def replaceColor(self, line: str) -> str:
        for key in self.findKeysInLine(line, "$"):
            if key not in colors:
                continue
            rgba = colors[key][self.colorSet].copy()
            if key in self.BACKGROUND_KEYS:
                rgba[3] = int(self.transparency * rgba[3])
            color = f"rgba{tuple(rgba)}"
            line = line.replace(f"${key}$", color)
        return line

    def replaceShape(self, line: str) -> str:
        for key in self.findKeysInLine(line, "$"):
            if key in shapes:
                line = line.replace(f"${key}$", shapes[key][self.colorSet])
        return line

    def renderStyle(self, styleRaw: str) -> str:
        lines = []
        for lineItem in styleRaw.split("\n"):
            line = self.replaceImage(lineItem)
            line = self.replaceColor(line)
            line = self.replaceShape(line)
            lines.append(line)
        return "\n".join(lines) + "\n"

    def generateCmapGYR(self) -> pg.ColorMap:
        col = np.array(
            [self.M_GREENa, self.M_YELLOWa, self.M_REDa],
            dtype=np.uint8,
        )
        positions = [0, 0.6, 1.0]
        return pg.ColorMap(positions, col)

    def convertColorMap2Alpha(self, colorMap: str) -> pg.ColorMap:
        cmap = pg.colormap.get(colorMap)
        # pyrefly: ignore[missing-attribute]
        col = cmap.color
        # pyrefly: ignore[missing-attribute]
        pos = cmap.pos
        rgba_colors = col.copy()
        rgba_colors[:, 3] = self.transparency
        rgba_colors = rgba_colors * 255
        return pg.ColorMap(pos, rgba_colors.astype(np.uint8))

    def generateCMaps(self) -> list[pg.ColorMap]:
        colorMaps = [self.generateCmapGYR()]
        for cMapString in self.COLOR_MAPS_STRINGS:
            colorMaps.append(self.convertColorMap2Alpha(cMapString))
        return colorMaps
