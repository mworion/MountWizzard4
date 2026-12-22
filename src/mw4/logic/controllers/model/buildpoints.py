# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import csv
import json
import logging
import numpy as np
import random
from mw4.base import transform
from mw4.base.appProtocol import AppProtocol
from pathlib import Path
from scipy.spatial import distance
from skyfield import almanac
from skyfield.api import Angle, Star, Timescale
from skyfield.timelib import Time
from skyfield.toposlib import GeographicPosition
from threading import Event


def HaDecToAltAz(ha: float, dec: float, lat: float) -> tuple[float, float]:
    """
    HaDecToAltAz is derived from http://www.stargazing.net/kepler/altaz.html
    """
    ha = (ha * 360 / 24 + 360.0) % 360.0
    dec = np.radians(dec)
    ha = np.radians(ha)
    lat = np.radians(lat)
    alt = np.arcsin(np.sin(dec) * np.sin(lat) + np.cos(dec) * np.cos(lat) * np.cos(ha))
    value = (np.sin(dec) - np.sin(alt) * np.sin(lat)) / (np.cos(alt) * np.cos(lat))
    value = np.clip(value, -1.0, 1.0)
    A = np.arccos(value)
    az = 2 * np.pi - A if np.sin(ha) >= 0.0 else A
    az = float(np.degrees(az))
    alt = float(np.degrees(alt))
    return alt, az


class BuildPoint:
    UNPROCESSED = 0
    FAILED = 1
    SOLVED = 2
    MAX_DSO_SAMPLES = 100_000
    MAX_DSO_SAMPLES_PER_POINT = 100

    log = logging.getLogger("MW4")

    def __init__(self, app: AppProtocol) -> None:
        self.app = app
        self.configDir: Path = app.mwGlob["configDir"]
        self._horizonP: list[list[float]] = []
        self._buildP: list[list[float]] = []

    @property
    def horizonP(self) -> list[list[float]]:
        return self._horizonP

    @horizonP.setter
    def horizonP(self, value: list[list[float]]) -> None:
        self._horizonP = value

    @property
    def buildP(self) -> list[list[float]]:
        return self._buildP

    @buildP.setter
    def buildP(self, value: list[list[float]]) -> None:
        self._buildP = value

    def addBuildP(self, value: list[float], position: int = 999) -> None:
        high = self.app.dReg.mount.instance.setting.horizonLimitHigh or 90
        low = self.app.dReg.mount.instance.setting.horizonLimitLow or 0

        if not low <= value[0] <= high:
            return

        position = min(len(self._buildP), position)
        position = max(0, position)
        self._buildP.insert(position, value)

    def delBuildP(self, position: int) -> None:
        if 0 <= position <= len(self._buildP) - 1:
            self._buildP.pop(position)

    def clearBuildP(self) -> None:
        self._buildP.clear()

    def setStatusBuildP(self, number: int, status: int) -> None:
        if 0 <= number < len(self._buildP):
            self._buildP[number][2] = status

    def setStatusBuildPUnprocessed(self, number: int) -> None:
        self.setStatusBuildP(number, self.UNPROCESSED)

    def setStatusBuildPSolved(self, number: int) -> None:
        self.setStatusBuildP(number, self.SOLVED)

    def setStatusBuildPFailed(self, number: int) -> None:
        self.setStatusBuildP(number, self.FAILED)

    def addHorizonP(self, value: tuple[int, int], position: int = 0) -> None:
        position = max(0, min(len(self._horizonP), position))
        self._horizonP.insert(position, value)

    def delHorizonP(self, position: int) -> None:
        if 0 <= position < len(self._horizonP):
            self._horizonP.pop(position)

    def clearHorizonP(self) -> None:
        self._horizonP.clear()

    @staticmethod
    def isCloseHorizonLine(
        point: list[float], margin: int, horizonI: list[tuple[int, int]]
    ) -> bool:
        """
        https://codereview.stackexchange.com/questions
        /28207/finding-the-closest-point-to-a-list-of-points
        """
        pointRef = np.asarray([point[1], point[0]])
        closest_index = distance.cdist([pointRef], horizonI).argmin()
        pointClose = horizonI[closest_index]
        val = np.sqrt(np.sum((pointRef - pointClose) ** 2))

        return val < margin

    def isAboveHorizon(self, point: list[float]) -> bool:
        point[1] = min(max(point[1], 0), 360)
        x = range(361)
        if self.horizonP:
            xRef = [i[1] for i in self.horizonP]
            yRef = [i[0] for i in self.horizonP]
        else:
            xRef = [0]
            yRef = [0]

        y = np.interp(x, xRef, yRef)
        return point[0] > y[int(point[1])]

    def isCloseMeridian(self, point: list[float]) -> bool:
        slew = self.app.dReg.mount.instance.setting.meridianLimitSlew
        track = self.app.dReg.mount.instance.setting.meridianLimitTrack
        value = max(slew, track)
        lower = 180 - value
        upper = 180 + value
        return lower < point[1] < upper

    def deleteBelowHorizon(self) -> None:
        self._buildP = [x for x in self._buildP if self.isAboveHorizon(x)]

    def deleteCloseMeridian(self) -> None:
        self._buildP = [x for x in self._buildP if not self.isCloseMeridian(x)]

    def deleteCloseHorizonLine(self, margin: int) -> None:
        if not self.horizonP:
            return

        altH, azH = zip(*self.horizonP, strict=True)
        azI = range(0, 361, 1)
        altI = np.interp(azI, azH, altH)
        horizonInterpol = np.asarray([[x, y] for x, y in zip(azI, altI, strict=True)])
        self._buildP = [
            x for x in self._buildP if not self.isCloseHorizonLine(x, margin, horizonInterpol)
        ]

    def sortAz(self) -> None:
        self._buildP = sorted(self._buildP, key=lambda x: -x[1])

    def getSortedByDomeAz(
        self, points: list[list[float]], stopEvent: Event
    ) -> list[list[float]] | None:
        mount = self.app.dReg.mount.instance
        pointsNew: list[list[float]] = []
        for alt, az, *_ in points:
            if stopEvent.is_set():
                return None
            _, domeAz = mount.requestDomeAltAz(alt, az)
            if not mount.mountIsUp:
                return None
            if domeAz is not None:
                pointsNew.append([alt, az, self.UNPROCESSED, domeAz.degrees])
        return [p[0:3] for p in sorted(pointsNew, key=lambda x: -x[3])]

    def sortAlt(self) -> None:
        self._buildP = sorted(self._buildP, key=lambda x: -x[0])

    def sortActualPierside(self) -> None:
        east = [x for x in self._buildP if x[1] <= 180]
        west = [x for x in self._buildP if x[1] > 180]
        if self.app.dReg.mount.instance.obsSite.pierside != "E":
            self._buildP = [p[0:3] for p in east + west]
        else:
            self._buildP = [p[0:3] for p in west + east]

    def loadModel(self, fullFileName: Path) -> list[tuple[int, int]]:
        with open(fullFileName) as handle:
            try:
                value = [[p["altitude"], p["azimuth"]] for p in json.load(handle)]
            except json.JSONDecodeError as e:
                self.log.info("Cannot Model load: %s, error: %s", fullFileName, e)
                value = []
        return value

    def loadBPTS(self, fullFileName: Path) -> list[tuple[int, int]]:
        with open(fullFileName) as f:
            try:
                value = json.load(f)
            except json.JSONDecodeError as e:
                self.log.info("Cannot BPTS load: %s, error: %s", fullFileName, e)
                value = []
        return value

    def loadCSV(self, fullFileName: Path) -> list[tuple[int, int]]:
        with open(fullFileName, encoding="utf-8-sig") as csvFile:
            try:
                dialect = csv.Sniffer().sniff(csvFile.read(1024), delimiters=[",", ";"])
                csvFile.seek(0)
                reader = csv.reader(csvFile, delimiter=dialect.delimiter)
                value = [[int(row[0]), int(row[1])] for row in reader]
            except (csv.Error, ValueError) as e:
                self.log.info("Cannot CSV load: %s, error: %s", fullFileName, e)
                value = []
        return value

    @staticmethod
    def checkFormat(value: tuple[float, float]) -> bool:
        if not all(isinstance(x, list) for x in value):
            return False

        return all(len(x) == 2 for x in value)

    def loadBuildP(self, fullFileName: Path) -> bool:
        if not fullFileName.is_file():
            return False

        value = []
        if fullFileName.suffix == ".csv":
            value = self.loadCSV(fullFileName)
        elif fullFileName.suffix == ".bpts":
            value = self.loadBPTS(fullFileName)
        elif fullFileName.suffix == ".model":
            value = self.loadModel(fullFileName)

        points = [[x[0], x[1], self.UNPROCESSED] for x in value]
        self._buildP = points
        self.saveBuildP(fullFileName.stem)
        return True

    def saveBuildP(self, fileName: str) -> None:
        filePath = self.configDir / (fileName + ".bpts")
        points = [(x[0], x[1]) for x in self.buildP]
        with open(filePath, "w") as handle:
            json.dump(points, handle, indent=4)

    def loadHorizonP(self, fullFileName: Path) -> bool:
        if not fullFileName.is_file():
            return False

        if fullFileName.suffix == ".csv":
            value = self.loadCSV(fullFileName)
        else:
            value = self.loadBPTS(fullFileName)

        self.horizonP = value
        self.horizonP.sort(key=lambda x: x[1])
        self.saveHorizonP(fullFileName.stem)
        return True

    def saveHorizonP(self, fileName: str) -> None:
        fullFileName = self.configDir / (fileName + ".hpts")
        with open(fullFileName, "w") as handle:
            json.dump(self.horizonP, handle, indent=4)

    def genGreaterCircle(self, stepHA: int, stepDec: int, distFlip: int) -> bool:
        self.clearBuildP()
        lat = self.app.dReg.mount.instance.obsSite.location.latitude.degrees
        decList = list(range(-15, -15 + int(100 / stepDec) * stepDec, stepDec))
        if lat < 0:
            decList = [-x for x in decList]
        haList = list(reversed(range(-distFlip, -distFlip - int(125 / stepHA) * stepHA, -stepHA)))
        for i, dec in enumerate(decList):
            haFinal = haList if i % 2 else reversed(haList)
            for ha in haFinal:
                alt, az = HaDecToAltAz(ha / 10, dec, lat)
                if 5 <= alt <= 85 and 2 < az < 358:
                    self.addBuildP([alt, az, self.UNPROCESSED])

        decList = reversed(decList)
        haList = list(reversed(range(distFlip, distFlip + int(125 / stepHA) * stepHA, +stepHA)))
        for i, dec in enumerate(decList):
            haFinal = haList if i % 2 else reversed(haList)
            for ha in haFinal:
                alt, az = HaDecToAltAz(ha / 10, dec, lat)
                if 5 <= alt <= 85 and 2 < az < 358:
                    self.addBuildP([alt, az, self.UNPROCESSED])
        return True

    def genGridGenerator(
        self, eastAlt: int, westAlt: int, minAz: int, stepAz: int, maxAz: int
    ) -> tuple[int, int, int]:
        for i, alt in enumerate(eastAlt):
            if i % 2:
                for az in range(minAz, 180, stepAz):
                    yield [alt, az, self.UNPROCESSED]
            else:
                for az in range(180 - minAz, 0, -stepAz):
                    yield [alt, az, self.UNPROCESSED]

        for i, alt in enumerate(westAlt):
            if i % 2:
                for az in range(180 + minAz, 360, stepAz):
                    yield [alt, az, self.UNPROCESSED]
            else:
                for az in range(maxAz, 180, -stepAz):
                    yield [alt, az, self.UNPROCESSED]

    def genGrid(
        self,
        minAlt: int = 5,
        maxAlt: int = 85,
        numbRows: int = 5,
        numbCols: int = 6,
    ) -> bool:
        """
        genGrid generates a grid of points and transforms ha, dec to alt az.
        with given limits in alt, the min and max will be used as a hard
        condition. on az there is no given limit; therefore, a split over the
        whole space (omitting the meridian) is done. the simplest way to avoid
        hitting the meridian is to enforce the number of cols to be a factor of
        2. reasonable values for the grid are 5 to 85 degrees. defined is only
        the east side of data, the west side will be mirrored to the east one.
            the number of rows is 2 < x < 8
            the number of columns is 2 < x < 15
        """
        if not 5 <= minAlt <= 85:
            return False
        if not 5 <= maxAlt <= 85:
            return False
        if not maxAlt > minAlt:
            return False
        if not 1 < numbRows < 9:
            return False
        if not 1 < numbCols < 16:
            return False
        if numbCols % 2:
            return False

        stepAlt = int((maxAlt - minAlt) / (numbRows - 1))
        eastAlt = list(range(minAlt, maxAlt + 1, stepAlt))
        westAlt = list(reversed(eastAlt))

        stepAz = int(360 / numbCols)
        minAz = int(180 / numbCols)
        maxAz = 360 - minAz

        self.clearBuildP()
        for point in self.genGridGenerator(eastAlt, westAlt, minAz, stepAz, maxAz):
            self.addBuildP(point)

        return True

    def genAlign(self, altBase: int = 30, azBase: int = 10, numberBase: int = 3) -> bool:
        if not 5 <= altBase <= 85:
            return False
        if not 2 < numberBase < 13:
            return False
        if not 0 <= azBase < 360:
            return False

        stepAz = int(360 / numberBase)
        azBase = azBase % stepAz

        self.clearBuildP()
        for i in range(numberBase):
            az = azBase + i * stepAz
            self.addBuildP([altBase, az % 360, self.UNPROCESSED])

        return True

    def generateCelestialEquator(self) -> list[tuple[int, int]]:
        celestialEquator = []
        if not self.app.dReg.mount.instance.obsSite.location:
            return celestialEquator

        lat = self.app.dReg.mount.instance.obsSite.location.latitude.degrees

        for dec in range(-75, 90, 15):
            for ha in range(-119, 120, 2):
                alt, az = HaDecToAltAz(ha / 10, dec, lat)
                if alt > 0:
                    celestialEquator.append((alt, az))

        for ha in range(-115, 120, 10):
            for dec in range(-90, 90, 2):
                alt, az = HaDecToAltAz(ha / 10, dec, lat)
                if alt > 0:
                    celestialEquator.append((alt, az))

        return celestialEquator

    def calcPath(
        self,
        ts: Timescale,
        numberPoints: int,
        edgeDSO: float,
        ha: Angle,
        dec: Angle,
        location: GeographicPosition,
    ) -> list[list[float]]:
        buildP = []
        for i in range(numberPoints):
            starTime = ts.tt_jd(edgeDSO + i / numberPoints)
            az, alt = transform.J2000ToAltAz(ha, dec, starTime, location)
            if alt.degrees > 0:
                buildP.append([alt.degrees, az.degrees % 360, self.UNPROCESSED])
        return buildP

    def generateDSOPath(
        self,
        ha: Angle,
        dec: Angle,
        timeJD: Time,
        location: GeographicPosition,
        numberPoints: int,
    ) -> list[list[float]] | None:
        """Calculate a bounded, evenly sampled DSO path."""
        if numberPoints <= 0:
            return []
        if numberPoints > self.MAX_DSO_SAMPLES:
            return None

        star = Star(ra=ha, dec=dec)
        startTime = timeJD
        ts = self.app.dReg.mount.instance.obsSite.ts
        endTime = ts.tt_jd(timeJD.tt + 1.1)
        eph = self.app.ephemeris
        f = almanac.risings_and_settings(eph, star, location)
        # pyrefly: ignore[missing-attribute]
        f.step_days = 0.08
        t, y = almanac.find_discrete(startTime, endTime, f)

        riseIndex = next((i for i, state in enumerate(y) if state == 1), None)
        edgeDSO = int(ts.now().tt) - 0.5 if riseIndex is None else t[riseIndex].tt
        sampleLimit = min(
            self.MAX_DSO_SAMPLES,
            numberPoints * self.MAX_DSO_SAMPLES_PER_POINT,
        )
        sampleCount = numberPoints
        while True:
            buildPs = self.calcPath(ts, sampleCount, edgeDSO, ha, dec, location)
            if len(buildPs) >= numberPoints:
                if numberPoints == 1:
                    return [buildPs[0]]
                lastIndex = len(buildPs) - 1
                return [
                    buildPs[index * lastIndex // (numberPoints - 1)]
                    for index in range(numberPoints)
                ]
            if sampleCount >= sampleLimit:
                return None
            sampleCount = min(sampleCount * 2, sampleLimit)

    def generateGoldenSpiral(self, numberPoints: int) -> None:
        """
        https://stackoverflow.com/questions/9600801/evenly-distributing-n-points-on-a-sphere
        """
        indices = np.arange(0, numberPoints, dtype=float) + 0.5
        phi = np.arccos(1 - 2 * indices / numberPoints)
        theta = np.pi * (1 + 5**0.5) * indices

        altitude = 90 - np.degrees(phi)
        azimuth = np.degrees(theta) % 360

        self.clearBuildP()
        for alt, az in zip(altitude, azimuth, strict=True):
            if alt > 0:
                self.addBuildP([int(alt), int(az), self.UNPROCESSED])

    def ditherPoints(self) -> None:
        for i, point in enumerate(self.buildP):
            alt = point[0]
            az = point[1]
            alt += random.uniform(-1, 1)  # nosec B311 — non-cryptographic use (pointing dither)
            az += random.uniform(-1, 1)  # nosec B311 — non-cryptographic use (pointing dither)
            self.buildP[i] = [alt, az, self.UNPROCESSED]
