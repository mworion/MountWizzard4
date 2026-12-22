# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from __future__ import annotations

from dataclasses import replace
from typing import overload


class StateField[T]:
    """Data descriptor which forwards an attribute to a frozen state object.

    ``status = StateField[int]("pointing")`` reads ``self.pointing.status``. Writing
    replaces ``self.pointing`` by a copy with the new value.
    """

    def __init__(self, state: str) -> None:
        self.state = state
        self.name = ""

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    @overload
    def __get__(self, obj: None, owner: type) -> StateField[T]: ...

    @overload
    def __get__(self, obj: object, owner: type) -> T: ...

    def __get__(self, obj: object | None, owner: type) -> StateField[T] | T:
        if obj is None:
            return self
        return getattr(getattr(obj, self.state), self.name)

    def __set__(self, obj: object, value: T) -> None:
        setattr(obj, self.state, replace(getattr(obj, self.state), **{self.name: value}))
