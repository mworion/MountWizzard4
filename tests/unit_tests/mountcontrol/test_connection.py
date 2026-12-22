# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import pytest
from mw4.mountcontrol.connection import Connection
from mw4.mountcontrol.mountLink import workers
from tests.unit_tests.mountcontrol.test_mountLink import FakeMount


def makeParent(host=None, loggingTrace: bool = False) -> object:
    class Config:
        pass

    class Parent:
        pass

    p = Parent()
    p.loggingTrace = loggingTrace
    p.mountIsUp = True

    config = Config()
    if isinstance(host, tuple) and len(host) == 2:
        config.hostAddress = host[0]
        config.port = host[1]
    elif host is not None and not isinstance(host, tuple):
        config.hostAddress = host
        config.port = None
    else:
        config.hostAddress = None
        config.port = None

    p.config = config
    return p


class TestAnalyseCommand:
    """Tests for the trace output of analyseCommand."""

    def test_analyseCommand_loggingTrace(self):
        conn = Connection(makeParent(host=("localhost", 3492), loggingTrace=True))
        chunksToReceive, getData, minBytes = conn.analyseCommand(":AP#")
        assert not getData
        assert minBytes == 0
        assert chunksToReceive == 0


class TestCommandValidation:
    """Tests for rejecting unknown commands."""

    def test_communicate_unknown_command_rejected(self):
        conn = Connection(makeParent())
        suc, _msg, _num = conn.communicate(":test#")
        assert not suc

    def test_communicate_mixed_unknown_command_rejected(self):
        conn = Connection(makeParent())
        suc, _msg, _num = conn.communicate(":AP#:test#")
        assert not suc


@pytest.fixture
def mount():
    m = FakeMount(
        {
            b":GVN#": b"2.20#",
            b":GVN#:GVN#": b"2.20#2.20#",
            b":Q#": b"",
            b":GVD#": b"Mar 1 2020#",
            b":AP#": b"",
        }
    )
    yield m
    for w in list(workers.values()):
        w.stop()
    workers.clear()
    m.stop()


class TestFacade:
    def test_communicate_ok(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        suc, response, chunks = conn.communicate(":GVN#")
        assert suc
        assert response == ["2.20"]
        assert chunks == 1

    def test_communicate_responseCheck(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        assert conn.communicate(":GVN#", "2.20")[0]
        assert not conn.communicate(":GVN#", "x")[0]

    def test_communicate_noReply(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        assert conn.communicate(":Q#") == (True, [], 0)

    def test_communicate_reloadDeltaT(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        assert conn.communicate("#:reloadti#") == (True, [], 0)
        assert conn.communicate(":GVN#") == (True, ["2.20"], 1)
        assert b"#:reloadti#" in mount.received

    def test_communicateBulk_reloadDeltaT(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        assert conn.communicateBulk("#:reloadti#") == (True, [], 0)
        assert conn.communicate(":GVN#") == (True, ["2.20"], 1)
        assert b"#:reloadti#" in mount.received

    def test_communicate_invalid(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        assert conn.communicate(":XXX#") == (False, [], 0)
        assert conn.communicateBulk(":XXX#") == (False, [], 0)

    def test_communicate_mountDown(self, mount):
        parent = makeParent(("127.0.0.1", mount.port))
        parent.mountIsUp = False
        conn = Connection(parent)
        assert not conn.communicate(":GVN#")[0]
        assert conn.communicateRaw(":GVN#") == (False, False, "Socket error")
        assert not conn.communicateBulk(":GVN#")[0]

    @pytest.mark.parametrize("host", [None, "abc", ("a",), (None, 1), ("a", None)])
    def test_communicate_badHost(self, host):
        conn = Connection(makeParent(host))
        assert not conn.communicate(":GVN#")[0]

    @pytest.mark.parametrize("host", [None, "abc", ("a",), (None, 1), ("a", None)])
    def test_linkReady_malformedHost(self, host):
        conn = Connection(makeParent(("127.0.0.1", 1)))
        conn.host = host
        assert not conn.linkReady()

    def test_communicate_failure(self):
        conn = Connection(makeParent(("127.0.0.1", 1)))
        assert not conn.communicate(":GVN#", deadline=0.2)[0]

    def test_communicateRaw(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        assert conn.communicateRaw(":GVN#") == (True, True, "2.20#")

    def test_communicateBulk(self, mount):
        conn = Connection(makeParent(("127.0.0.1", mount.port)))
        suc, response, _ = conn.communicateBulk(":GVN#:GVN#")
        assert suc
        assert response == ["2.20", "2.20"]

    def test_communicate_trace(self, mount, caplog):
        conn = Connection(makeParent(("127.0.0.1", mount.port), loggingTrace=True))
        with caplog.at_level("DEBUG", logger="MW4"):
            conn.communicate(":GVN#")
            conn.communicateBulk(":GVN#:GVN#")
        assert "[Trace] Sending" in caplog.text
        assert "[Trace] Response" in caplog.text
        assert "2 bulk commands" in caplog.text

    def test_communicateBulk_fail(self):
        conn = Connection(makeParent(("127.0.0.1", 1)))
        assert not conn.communicateBulk(":GVN#")[0]
