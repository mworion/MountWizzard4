# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
"""
Command table of the 10micron mount and the analysis of command strings.

The mount computer doesn't support transactions, so the number of bytes or chunks
to be expected for a reply has to be derived from the commands itself.
"""

import logging
from enum import Enum, auto

log = logging.getLogger("MW4")


class Reply(Enum):
    NONE = auto()  # no reply, if the command is sent without a parameter
    NONE_WITH_PARAM = auto()  # no reply, with or without a parameter
    FIXED = auto()  # one byte without end mark, mostly '0' or '1'
    TERMINATED = auto()  # reply ends with '#'


COMMANDS: dict[str, Reply] = {
    ":AP": Reply.NONE,
    ":CM": Reply.FIXED,
    ":CMCFG": Reply.FIXED,
    ":FLIP": Reply.FIXED,
    ":GAPO": Reply.TERMINATED,
    ":GCFG": Reply.TERMINATED,
    ":GDW": Reply.TERMINATED,
    ":GDA": Reply.TERMINATED,
    ":GDF": Reply.TERMINATED,
    ":GDS": Reply.TERMINATED,
    ":GDGPS": Reply.TERMINATED,
    ":GDUT": Reply.TERMINATED,
    ":GDUTV": Reply.TERMINATED,
    ":GJD1": Reply.TERMINATED,
    ":GLDT": Reply.TERMINATED,
    ":GMs": Reply.TERMINATED,
    ":GMsa": Reply.TERMINATED,
    ":GMsb": Reply.TERMINATED,
    ":GMACW": Reply.TERMINATED,
    ":GMAC": Reply.TERMINATED,
    ":GREF": Reply.FIXED,
    ":GRPRS": Reply.TERMINATED,
    ":GRTMP": Reply.TERMINATED,
    ":GS": Reply.TERMINATED,
    ":GT": Reply.TERMINATED,
    ":GTMP1": Reply.TERMINATED,
    ":GUDT": Reply.TERMINATED,
    ":GVD": Reply.TERMINATED,
    ":GVN": Reply.TERMINATED,
    ":GVP": Reply.TERMINATED,
    ":GVT": Reply.TERMINATED,
    ":GVZ": Reply.TERMINATED,
    ":GWOL": Reply.TERMINATED,
    ":Ga": Reply.TERMINATED,
    ":GaE": Reply.TERMINATED,
    ":GaXa": Reply.TERMINATED,
    ":GaXb": Reply.TERMINATED,
    ":Gd": Reply.TERMINATED,
    ":Gdat": Reply.FIXED,
    ":Gev": Reply.TERMINATED,
    ":Gg": Reply.TERMINATED,
    ":Gh": Reply.TERMINATED,
    ":GINQ": Reply.TERMINATED,
    ":Ginfo": Reply.TERMINATED,
    ":Glms": Reply.TERMINATED,
    ":Glmt": Reply.TERMINATED,
    ":Gmte": Reply.TERMINATED,
    ":Go": Reply.TERMINATED,
    ":Gr": Reply.TERMINATED,
    ":Gt": Reply.TERMINATED,
    ":gtg": Reply.TERMINATED,
    ":gtgpps": Reply.TERMINATED,
    ":GTsid": Reply.FIXED,
    ":Gstm": Reply.TERMINATED,
    ":Guaf": Reply.FIXED,
    ":Gz": Reply.TERMINATED,
    ":MA": Reply.FIXED,
    ":MS": Reply.FIXED,
    ":MSao": Reply.FIXED,
    ":MSap": Reply.FIXED,
    ":MaX": Reply.TERMINATED,
    ":Me": Reply.NONE,
    ":Mn": Reply.NONE,
    ":Ms": Reply.NONE,
    ":Mw": Reply.NONE,
    ":NTGdisc": Reply.TERMINATED,
    ":NTGweb": Reply.TERMINATED,
    ":NTSdisc": Reply.TERMINATED,
    ":NTSweb": Reply.TERMINATED,
    ":NUtim": Reply.TERMINATED,
    ":PO": Reply.NONE,
    ":PaX": Reply.TERMINATED,
    ":PiP": Reply.TERMINATED,
    ":Q": Reply.NONE,
    ":QaXa": Reply.TERMINATED,
    ":QaXb": Reply.TERMINATED,
    ":Qe": Reply.NONE,
    ":Qn": Reply.NONE,
    ":Qs": Reply.NONE,
    ":Qw": Reply.NONE,
    ":RC": Reply.NONE_WITH_PARAM,
    ":Rc": Reply.NONE_WITH_PARAM,
    ":RG": Reply.NONE_WITH_PARAM,
    ":RM": Reply.NONE,
    ":RMs": Reply.FIXED,
    ":RS": Reply.NONE,
    ":RT0": Reply.NONE,
    ":RT1": Reply.NONE,
    ":RT2": Reply.NONE,
    ":RT9": Reply.NONE,
    ":SAPO": Reply.TERMINATED,
    ":SDAr": Reply.NONE,
    ":SUDT": Reply.FIXED,
    ":SREF": Reply.FIXED,
    ":SRPRS": Reply.FIXED,
    ":SRTMP": Reply.FIXED,
    ":STOP": Reply.NONE,
    ":SWOL": Reply.FIXED,
    ":Sa": Reply.FIXED,
    ":SaXa": Reply.FIXED,
    ":SaXb": Reply.FIXED,
    ":Sd": Reply.FIXED,
    ":Sdat": Reply.FIXED,
    ":Sev": Reply.FIXED,
    ":Sg": Reply.FIXED,
    ":Sh": Reply.FIXED,
    ":Slms": Reply.FIXED,
    ":Slmt": Reply.FIXED,
    ":Sstm": Reply.FIXED,
    ":So": Reply.FIXED,
    ":Sr": Reply.FIXED,
    ":St": Reply.FIXED,
    ":Suaf": Reply.NONE_WITH_PARAM,
    ":Sw": Reply.FIXED,
    ":Sz": Reply.FIXED,
    ":TLEG": Reply.TERMINATED,
    ":TLEL0": Reply.TERMINATED,
    ":TLEGAZ": Reply.TERMINATED,
    ":TLEGEQ": Reply.TERMINATED,
    ":TLEP": Reply.TERMINATED,
    ":TLES": Reply.TERMINATED,
    ":TLESCK": Reply.TERMINATED,
    ":TROFFADD": Reply.TERMINATED,
    ":TROFFCLR": Reply.TERMINATED,
    ":TROFFGET": Reply.TERMINATED,
    ":TROFFSET": Reply.TERMINATED,
    ":TRNEW": Reply.TERMINATED,
    ":TRADD": Reply.TERMINATED,
    ":TRP": Reply.TERMINATED,
    ":TRREPLAY": Reply.TERMINATED,
    ":U2": Reply.NONE,
    ":WSG": Reply.TERMINATED,
    ":WSP": Reply.TERMINATED,
    ":WST": Reply.TERMINATED,
    ":WSH": Reply.TERMINATED,
    ":WSD": Reply.TERMINATED,
    ":WSS": Reply.FIXED,
    ":delalig": Reply.TERMINATED,
    ":delalst": Reply.TERMINATED,
    ":endalig": Reply.TERMINATED,
    ":getain": Reply.TERMINATED,
    ":getalp": Reply.TERMINATED,
    ":getalst": Reply.TERMINATED,
    ":hP": Reply.NONE,
    ":modelcnt": Reply.TERMINATED,
    ":modeldel0": Reply.TERMINATED,
    ":modelld0": Reply.TERMINATED,
    ":modelnam": Reply.TERMINATED,
    ":modelsv0": Reply.TERMINATED,
    ":newalig": Reply.TERMINATED,
    ":newalpt": Reply.TERMINATED,
    ":reloadti": Reply.NONE,
    ":shutdown": Reply.FIXED,
}

# a command may be the prefix of another one, therefore the longest match counts
LONGEST_FIRST: tuple[str, ...] = tuple(sorted(COMMANDS, key=len, reverse=True))


def splitCommands(commandString: str) -> list[str]:
    return commandString.removeprefix("#").split("#")[:-1]


def findCommand(command: str) -> str | None:
    return next((key for key in LONGEST_FIRST if command.startswith(key)), None)


def validCommandSet(commandString: str, ident: str) -> bool:
    if all(findCommand(command) for command in splitCommands(commandString)):
        return True
    log.warning("[%s] unknown commands: %s", ident, commandString)
    return False


def replyType(command: str) -> Reply:
    key = findCommand(command)
    if key is None:
        return Reply.TERMINATED
    reply = COMMANDS[key]
    if reply is Reply.NONE and command != key:
        return Reply.TERMINATED
    return reply


def analyseCommand(commandString: str) -> tuple[int, bool, int]:
    replies = [replyType(command) for command in splitCommands(commandString)]
    minBytes = replies.count(Reply.FIXED)
    chunksToReceive = replies.count(Reply.TERMINATED)
    return chunksToReceive, minBytes + chunksToReceive > 0, minBytes
