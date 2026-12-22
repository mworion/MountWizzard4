# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import json
import logging
import numpy as np
from dataclasses import dataclass
from mw4.base.httpClient import safeRequest
from mw4.base.tpool import Worker, startWorker
from pathlib import Path
from PySide6.QtCore import QObject, Slot
from typing import Any


@dataclass
class DeviceConfigOnlineWeather:
    deviceName: str = "OnlineWeather"
    hostAddress: str = ""
    apiKey: str = ""


class SensorWeatherOnline(QObject):
    DEVICE_TYPE = "observingconditions"
    log = logging.getLogger("MW4")

    def __init__(self, parent: Any) -> None:
        super().__init__()
        self.parent = parent
        self.app = parent.app
        self.data: dict[str, Any] = parent.data
        self.config = DeviceConfigOnlineWeather()
        self.signals = parent.signals
        self.location: Any = None
        self.threadPool = parent.app.threadPool
        self.workerGetOpenWeatherMapData: Worker | None = None
        self.running: bool = False

    def startCommunication(self) -> None:
        self.location = self.app.dReg.mount.instance.obsSite.location
        self.pollOpenWeatherMapData()
        self.app.timeMgr.update3s.connect(self.pollOpenWeatherMapData)

    def stopCommunication(self) -> None:
        self.app.timeMgr.update3s.disconnect(self.pollOpenWeatherMapData)
        self.running = False
        self.data.clear()
        self.signals.deviceDisconnected.emit(self.config.deviceName)

    @staticmethod
    def getDewPoint(tempAir: float, relativeHumidity: float) -> float:
        if tempAir < -40 or tempAir > 80:
            return 0
        if relativeHumidity < 0 or relativeHumidity > 100:
            return 0
        if relativeHumidity == 0:
            return 0

        A = 17.27
        B = 237.7
        alpha = ((A * tempAir) / (B + tempAir)) + np.log(relativeHumidity / 100.0)
        dewPoint = (B * alpha) / (A - alpha)
        return dewPoint

    def processOpenWeatherMapData(self) -> None:
        dataFile = self.app.mwGlob["dataDir"] / "openweathermap.data"
        if not dataFile.is_file():
            self.log.info("%s not available", dataFile)
            return

        with open(dataFile) as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                self.log.warning("Cannot load data file, error: %s", e)
                return

        if "main" in data:
            val = data["main"].get("temp", 273.15) - 273.15
            self.data["WEATHER_PARAMETERS.WEATHER_TEMPERATURE"] = val
            val = data["main"].get("pressure", 0)
            self.data["WEATHER_PARAMETERS.WEATHER_PRESSURE"] = val
            val = data["main"].get("humidity", 0)
            self.data["WEATHER_PARAMETERS.WEATHER_HUMIDITY"] = val
            val = self.getDewPoint(
                self.data["WEATHER_PARAMETERS.WEATHER_TEMPERATURE"],
                self.data["WEATHER_PARAMETERS.WEATHER_HUMIDITY"],
            )
            self.data["WEATHER_PARAMETERS.WEATHER_DEWPOINT"] = val

        if "clouds" in data:
            self.data["WEATHER_PARAMETERS.CloudCover"] = data["clouds"].get("all", 0)

        if "wind" in data:
            self.data["WEATHER_PARAMETERS.WindSpeed"] = data["wind"].get("speed", 0)
            self.data["WEATHER_PARAMETERS.WindDir"] = data["wind"].get("deg", 0)

        if "rain" in data:
            self.data["WEATHER_PARAMETERS.RainVol"] = data["rain"].get("3h", 0)
        else:
            self.data["WEATHER_PARAMETERS.RainVol"] = 0

    def runnerGetOpenWeatherMapData(self, url: str) -> bool:
        data = safeRequest("get", url, timeout=30)
        if data is None:
            return False
        self.log.debug("Weather url: [%s] response code: [%s]", url, data.status_code)
        if data.status_code != 200:
            self.log.warning("[%s] status is not 200", url)
            return False
        self.log.debug("Data: [%s]", data)
        with open(self.app.mwGlob["dataDir"] / "openweathermap.data", "w+") as f:
            json.dump(data.json(), f, indent=4)
        return True

    @Slot(bool)
    def sendStatus(self, status: bool) -> None:
        if not status and self.running:
            self.signals.deviceDisconnected.emit(self.config.deviceName)
            self.running = False
        elif status and not self.running:
            self.signals.deviceConnected.emit(self.config.deviceName)
            self.running = True
        if status:
            self.processOpenWeatherMapData()

    def loadingFileNeeded(self, fileName: Path, hours: float) -> bool:
        filePath = self.app.mwGlob["dataDir"] / fileName
        if not filePath.is_file():
            return True
        ageData = self.app.dReg.mount.instance.obsSite.loader.days_old(fileName)
        return ageData > hours / 24

    def getOpenWeatherMapData(self, url: str) -> None:
        if not self.loadingFileNeeded("openweathermap.data", 1):
            self.processOpenWeatherMapData()
            self.sendStatus(True)
            return
        self.workerGetOpenWeatherMapData = startWorker(
            self.workerGetOpenWeatherMapData,
            self.threadPool,
            self.runnerGetOpenWeatherMapData,
            url,
            resultMethod=self.sendStatus,
        )

    @Slot()
    def pollOpenWeatherMapData(self) -> None:
        if not self.config.apiKey or not self.app.isOnline:
            self.sendStatus(False)
            return

        lat = self.location.latitude.degrees
        lon = self.location.longitude.degrees

        webSite = f"http://{self.config.hostAddress}/data/2.5/weather"
        url = f"{webSite}?lat={lat:1.2f}&lon={lon:1.2f}"
        self.getOpenWeatherMapData(url + f"&APPID={self.config.apiKey}")
