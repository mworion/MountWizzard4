# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.mountcontrol import mountCommands
from mw4.mountcontrol.mountCommands import Reply


@pytest.mark.parametrize(
    "commandString, expected",
    [
        ("", (0, False, 0)),
        (":Q#", (0, False, 0)),
        (":QaXa#", (1, True, 0)),
        (":Q#:QaXa#", (1, True, 0)),
        (":AP#", (0, False, 0)),
        (":reloadti#", (0, False, 0)),
        ("#:reloadti#", (0, False, 0)),
        ("#:reloadti#:GVN#", (1, True, 0)),
        (":FLIP#", (0, True, 1)),
        (":GTMP1#", (1, True, 0)),
        (":AP#:FLIP#", (0, True, 1)),
        (":AP#:GTMP1#", (1, True, 0)),
        (":FLIP#:GTMP1#", (1, True, 1)),
        (":AP#:FLIP#:GTMP1#", (1, True, 1)),
        (":AP#:FLIP#:GTMP1#:AP#:FLIP#:GTMP1#", (2, True, 2)),
        (":AP#:FLIP#:FLIP#:GTMP1#:GTMP1#:AP#:FLIP#:GTMP1#", (3, True, 3)),
        (":GTsid#:Ga#:Gz#:Gr#:Gd#:QaXa#:QaXb#", (6, True, 1)),
        (":Suaf1#", (0, False, 0)),
        (":RC3#", (0, False, 0)),
        (":RG2#", (0, False, 0)),
        (":RG#", (0, False, 0)),
        (":RC#", (0, False, 0)),
    ],
)
def test_analyseCommand(commandString, expected):
    assert mountCommands.analyseCommand(commandString) == expected


@pytest.mark.parametrize(
    "commandString", [":AP#", ":AP#:AP#:AP#", ":reloadti#", "#:reloadti#:GVN#"]
)
def test_validCommandSet_known(commandString):
    assert mountCommands.validCommandSet(commandString, "test")


@pytest.mark.parametrize("commandString", [":test#", ":AP#:test#", "##:reloadti#"])
def test_validCommandSet_unknown(commandString, caplog):
    assert not mountCommands.validCommandSet(commandString, "test")
    assert f"[test] unknown commands: {commandString}" in caplog.text


@pytest.mark.parametrize(
    "command, expected",
    [
        (":Sa+10", Reply.FIXED),
        (":SaXa10", Reply.FIXED),
        (":Q", Reply.NONE),
        (":Qe", Reply.NONE),
        (":RM", Reply.NONE),
        (":RMs", Reply.FIXED),
        (":RM1", Reply.TERMINATED),
        (":RC3", Reply.NONE_WITH_PARAM),
        (":test", Reply.TERMINATED),
    ],
)
def test_replyType_longestMatchCounts(command, expected):
    assert mountCommands.replyType(command) is expected
