# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import queue
import threading
from dataclasses import dataclass, field
from mw4.base.appProtocol import AppProtocol
from mw4.base.httpClient import safeRequest
from mw4.base.tpool import Worker, startWorker
from mw4.logic.drivers.frameworks.driverDataClass import DriverData
from PySide6.QtCore import QThreadPool
from typing import Any, ClassVar


@dataclass
class CommandItem:
    cmdType: str
    valueProp: str
    kwargs: dict = field(default_factory=dict)
    value: Any = None


@dataclass
class DeviceConfigSGPro:
    deviceName: str = ""
    hostAddress: str = "127.0.0.1"
    port: int = 59590


class SGProClass(DriverData):
    PROTOCOL_NAME: str = "SGPro"
    SGPRO_TIMEOUT: int = 3
    # listing or connecting cameras in N.I.N.A. takes seconds
    SLOW_TIMEOUT: int = 20
    NINA_CONTROLLED: str = "N.I.N.A. controlled"
    # N.I.N.A. sends numeric states and no message texts
    NINA_STATES: ClassVar[dict[int, tuple[str, str]]] = {
        0: ("IDLE", "idle, image is ready"),
        1: ("CAPTURING", "integrating"),
        3: ("BUSY", "integrating"),
        5: ("DISCONNECTED", "disconnected"),
    }
    UPDATE_RATE: float = 0.25

    def __init__(self, parent: Any) -> None:
        super().__init__(parent.data)
        self.parent = parent
        self.app: AppProtocol = parent.app
        self.data: dict = parent.data
        self.msg: Any = parent.app.signals.ui.msg
        self.signals: Any = parent.signals
        self.threadPool: QThreadPool = parent.app.threadPool
        self.deviceConnected: bool = False
        self.commandQueue: queue.Queue = queue.Queue()
        self.stopEvent: threading.Event = threading.Event()
        self.loggingTrace: bool = False
        self.config = DeviceConfigSGPro()
        self.workerCommunicationLoop: Worker | None = None

    @staticmethod
    def apiType(deviceType: str) -> str:
        # the API device types are case sensitive ("Camera")
        return deviceType[:1].upper() + deviceType[1:]

    def requestProperty(self, valueProp: str, params: dict | None = None) -> dict:
        url = f"http://{self.config.hostAddress}:{self.config.port}"
        isSlow = valueProp.startswith(("enumdevices", "connectdevice"))
        timeout = self.SLOW_TIMEOUT if isSlow else self.SGPRO_TIMEOUT
        if params:
            response = safeRequest(
                "post",
                f"{url}/{valueProp}?format=json",
                json=params,
                timeout=timeout,
            )
        else:
            response = safeRequest("get", f"{url}/{valueProp}?format=json", timeout=timeout)
        if response is None:
            return {}

        if response.status_code != 200:
            t = f"Response invalid: [{response.status_code}]"
            self.log.warning(t)
            return {}
        if self.loggingTrace:
            self.log.debug("[Trace] Response: [%s]", response.json())
        return response.json()

    def getDeviceStatus(self) -> tuple[str, str | None, bool]:
        # translate N.I.N.A. numbers to SGPro state and message
        prop = f"devicestatus/{self.apiType(self.parent.DEVICE_TYPE)}"
        response = self.requestProperty(prop) or {}
        state = response.get("State", "")
        if isinstance(state, int):
            name, message = self.NINA_STATES.get(state, (f"STATE{state}", "busy"))
            return name, message, True
        return state, response.get("Message"), False

    def createDevice(self) -> bool:
        if self.config.deviceName == self.NINA_CONTROLLED:
            # use the camera N.I.N.A. has connected, never connect one itself
            return self.getDeviceStatus()[0] not in ("", "DISCONNECTED")
        devName = self.config.deviceName.replace(" ", "%20")
        prop = f"connectdevice/{self.apiType(self.parent.DEVICE_TYPE)}/{devName}"
        response = self.requestProperty(prop)
        return response.get("Success", False)

    def enumerateDevices(self, deviceType: str) -> list:
        prop = f"enumdevices/{self.apiType(deviceType)}"
        response = self.requestProperty(prop)
        devices = response.get("Devices") or []
        if devices and self.getDeviceStatus()[2]:
            devices = [self.NINA_CONTROLLED, *devices]
        return devices

    def discoverDevices(self, deviceType: str) -> list:
        discoverList = self.enumerateDevices(deviceType)
        self.log.debug("[Type: %s: %s]", deviceType, discoverList)
        return discoverList

    def pollDeviceStatus(self) -> None:
        state, message, _ = self.getDeviceStatus()
        if not state:
            return

        self.storePropertyToData(state, "Device.Status")
        self.storePropertyToData(message or "", "Device.Message")

        if state == "DISCONNECTED" and self.deviceConnected:
            self.deviceConnected = False
            self.signals.deviceDisconnected.emit(f"{self.config.deviceName}")
            t = "Device remove"
            self.msg.emit(0, self.PROTOCOL_NAME, t, f"{self.config.deviceName}")

        elif state and not self.deviceConnected:
            self.deviceConnected = True
            self.getInitialConfig()
            self.signals.deviceConnected.emit(f"{self.config.deviceName}")
            t = "Device found"
            self.msg.emit(0, self.PROTOCOL_NAME, t, f"{self.config.deviceName}")

    def callDeviceMethod(self, valueProp: str, **kwargs: Any) -> dict:
        return self.requestProperty(valueProp, params=kwargs)

    def callDeviceMethodQueued(self, valueProp: str, **kwargs: Any) -> None:
        self.commandQueue.put(CommandItem(cmdType="call", valueProp=valueProp, kwargs=kwargs))

    def connectDevice(self) -> bool:
        if self.config.deviceName == self.NINA_CONTROLLED:
            # wait quietly until N.I.N.A. has its camera connected
            return self.createDevice()
        for retry in range(5):
            suc = self.createDevice()
            if suc:
                self.log.debug("[%s] connected, [%s] retries", self.config.deviceName, retry)
                break
            if self.stopEvent.wait(0.2):
                break
        else:
            self.log.debug("[%s] not connected, [%s] retries", self.config.deviceName, retry)
            suc = False
        if not suc:
            self.msg.emit(2, self.PROTOCOL_NAME, "Connect error", self.config.deviceName)
        return suc

    def getInitialConfig(self) -> None:
        pass

    def pollData(self) -> None:
        pass

    def processCommandQueue(self) -> None:
        while not self.commandQueue.empty():
            try:
                cmd = self.commandQueue.get_nowait()
            except queue.Empty:
                break
            if cmd.cmdType == "call":
                self.callDeviceMethod(cmd.valueProp, **cmd.kwargs)
            else:
                self.log.warning("[%s] unknown cmdType: [%s]", self.config.deviceName, cmd.cmdType)

    def handleDeviceConnect(self) -> None:
        if not self.connectDevice():
            return
        self.deviceConnected = True
        self.signals.deviceConnected.emit(self.config.deviceName)
        self.msg.emit(0, self.PROTOCOL_NAME, "Device found", self.config.deviceName)
        self.getInitialConfig()

    def handleDeviceDisconnect(self) -> None:
        self.deviceConnected = False
        self.signals.deviceDisconnected.emit(self.config.deviceName)
        self.msg.emit(0, self.PROTOCOL_NAME, "Device remove", self.config.deviceName)

    def runnerCommunicationLoop(self) -> None:
        while not self.stopEvent.is_set():
            if not self.deviceConnected:
                self.handleDeviceConnect()
            else:
                self.pollDeviceStatus()
                if self.deviceConnected:
                    self.pollData()
                    self.processCommandQueue()
            self.stopEvent.wait(timeout=self.UPDATE_RATE)

    def startCommunication(self) -> None:
        self.data.clear()
        self.deviceConnected = False
        self.stopEvent.clear()
        self.workerCommunicationLoop = startWorker(
            self.workerCommunicationLoop, self.threadPool, self.runnerCommunicationLoop
        )

    def stopCommunication(self) -> None:
        self.stopEvent.set()
        self.deviceConnected = False
        self.msg.emit(0, self.PROTOCOL_NAME, "Device remove", f"{self.config.deviceName}")
