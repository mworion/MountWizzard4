# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
import uuid
from mw4.mountcontrol import mountCommands, timing
from mw4.mountcontrol.mountContext import MountContext
from mw4.mountcontrol.mountLink import BULK, INTERACTIVE, getWorker
from PySide6.QtCore import SignalInstance


class Connection:
    """
    The class Connection provides the command and reply interface to a 10 micron
    mount. There should be all commands and their return values be sent to the
    mount via IP and the responses.

    The class itself needs parameters for the host and port to be able to interact
    with the mount.
    """

    log = logging.getLogger("MW4")
    SOCKET_TIMEOUT = 10

    def __init__(self, parent: MountContext) -> None:
        self.parent = parent
        self.host = (parent.config.hostAddress, parent.config.port)
        self.loggingTrace = parent.loggingTrace
        self.id = str(uuid.uuid4())[:8]

    def analyseCommand(self, commandString: str) -> tuple[int, bool, int]:
        chunksToReceive, getData, minBytes = mountCommands.analyseCommand(commandString)
        if self.loggingTrace:
            t = f"[Trace] Analyse  [{self.id}]: minBytes: [{minBytes}],"
            t += f" numOfChunks: [{chunksToReceive}], host: [{self.host}]"
            self.log.debug(t)
        return chunksToReceive, getData, minBytes

    def linkReady(self) -> bool:
        if not self.host:
            self.log.info("No host  [%s]", self.id)
            return False
        if not isinstance(self.host, tuple) or len(self.host) != 2:
            self.log.info("Host     [%s]: host entry malformed [%s]", self.id, self.host)
            return False
        if self.host[0] is None or self.host[1] is None:
            self.log.info("Host     [%s]: host entry malformed [%s]", self.id, self.host)
            return False
        return self.parent.mountIsUp

    def communicate(
        self,
        commandString: str,
        responseCheck: str = "",
        priority: int = INTERACTIVE,
        deadline: float = timing.COMMAND_DEADLINE_S,
    ) -> tuple[bool, list[str], int]:
        if not mountCommands.validCommandSet(commandString, self.id):
            return False, [], 0
        numberOfChunks, getData, _ = self.analyseCommand(commandString)
        if not self.linkReady():
            return False, [], numberOfChunks

        worker = getWorker(*self.host)
        if self.loggingTrace:
            self.log.debug("[Trace] Sending  [%s]: [%s]", self.id, commandString)
        suc, response, _ = worker.submit("std", commandString, deadline, priority)
        if self.loggingTrace:
            self.log.debug("[Trace] Response [%s]: [%s]", self.id, response)
        if not suc:
            return False, [], numberOfChunks
        if not getData:
            return True, [], numberOfChunks
        if responseCheck:
            suc = suc and bool(response) and response[0] == responseCheck
        return suc, response, numberOfChunks

    def communicateBulk(
        self, commandString: str, progress: SignalInstance | None = None
    ) -> tuple[bool, list[str], int]:
        if not mountCommands.validCommandSet(commandString, self.id):
            return False, [], 0
        numberOfChunks = self.analyseCommand(commandString)[0]
        if not self.linkReady():
            return False, [], numberOfChunks
        count = commandString.removeprefix("#").count("#")
        deadline = max(timing.BATCH_DEADLINE_S, count * timing.BULK_DEADLINE_PER_COMMAND_S)
        worker = getWorker(*self.host)
        if self.loggingTrace:
            self.log.debug("[Trace] Sending  [%s]: [%d bulk commands]", self.id, count)
        suc, response, _ = worker.submit("bulk", commandString, deadline, BULK, progress)
        if self.loggingTrace:
            self.log.debug("[Trace] Response [%s]: [%d replies]", self.id, len(response))
        return suc, response, numberOfChunks

    def communicateRaw(self, commandString: str) -> tuple[bool, bool, str]:
        if not self.linkReady():
            return False, False, "Socket error"
        worker = getWorker(*self.host)
        return worker.submit("raw", commandString, timing.COMMAND_DEADLINE_S, INTERACTIVE)
