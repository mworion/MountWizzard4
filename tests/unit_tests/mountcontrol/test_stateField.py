# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from dataclasses import dataclass
from mw4.mountcontrol.stateField import StateField


@dataclass(frozen=True)
class State:
    first: int = 1
    second: int = 2


class Owner:
    first = StateField[int]("state")

    def __init__(self) -> None:
        self.state = State()


def test_stateField_readsState():
    owner = Owner()
    owner.state = State(first=5)
    assert owner.first == 5


def test_stateField_writeReplacesState():
    owner = Owner()
    before = owner.state
    owner.first = 7
    assert owner.state == State(first=7, second=2)
    assert before == State()


def test_stateField_classAccess():
    assert isinstance(Owner.first, StateField)
