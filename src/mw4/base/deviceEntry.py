# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DeviceEntry[T]:
    name: str
    instance: T
    deviceType: str | None
    isConfigurable: bool
    stat: bool | None = field(default=None)

    def requireInstance(self) -> Any:
        if self.instance is None:
            raise AttributeError(f"Device '{self.name}' instance is None")
        return self.instance

    @property
    def signals(self) -> Any:
        return self.requireInstance().signals

    @property
    def data(self) -> dict[str, Any]:
        return self.requireInstance().data

    @property
    def run(self) -> dict[str, Any]:
        return self.requireInstance().run

    @property
    def framework(self) -> str:
        return self.requireInstance().framework
