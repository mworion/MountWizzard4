# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from mw4.base.operationStatus import OperationStatus


def test_operationStatus_variantA():
    assert OperationStatus.IDLE == 0
    assert OperationStatus.MODEL_BATCH == 1
    assert OperationStatus.SOLVE == 7
    assert [int(s) for s in OperationStatus] == list(range(8))
