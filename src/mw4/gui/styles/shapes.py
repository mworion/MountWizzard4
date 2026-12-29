# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
shapes: dict[str, list[str]] = {
    # outset lightens the top and left edge, bright colors turn white
    "border": ["outset", "outset", "outset", "solid", "solid"],
}
