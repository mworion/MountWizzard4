# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import pytest
from collections.abc import Iterator


@pytest.fixture(autouse=True, scope="module")
def collectGarbageBetweenModules() -> Iterator[None]:
    """Run the garbage collector only when no test is active.

    Tests leave many unreferenced pyqtgraph items. If the automatic collection destroys
    them while Qt is just constructing another item, PySide6 crashes with a segmentation
    fault (seen on Python 3.12). This fixture is set up first and torn down last, so the
    windows of the module are already released when the collection runs.
    """
    gc.disable()
    yield
    gc.collect()
    gc.enable()
