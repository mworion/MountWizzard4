# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import logging
import shutil
from mw4.base.appProtocol import AppProtocol
from pathlib import Path
from sgp4.exporter import export_tle
from typing import Any


class DataWriter:
    log = logging.getLogger("MW4")

    def __init__(self, app: AppProtocol) -> None:
        super().__init__()
        self.app = app

    def writeEarthRotationData(self, dataFilePath: Path) -> bool:
        sourceDir = self.app.mwGlob["dataDir"]
        destDir = dataFilePath
        if destDir == sourceDir:
            return False

        for file in ["CDFLeapSeconds.txt", "finals.data"]:
            if not (sourceDir / file).is_file():
                return False
            shutil.copy(sourceDir / file, destDir / file)
        return True

    @staticmethod
    def writeCometMPC(datas: list[dict[str, Any]], dataFilePath: Path) -> None:
        """
        Data format of json and file description in
        https://minorplanetcenter.net/Extended_Files/Extended_MPCORB_Data_Format_Manual.pdf
        """
        dest = dataFilePath / "comets.mpc"
        with open(dest, "w") as f:
            for data in datas:
                line = ""
                line += f"{'':4s}"
                line += f"{data.get('Orbit_type', ''):1s}"
                line += f"{data.get('Provisional_packed_desig', ''):7s}"
                line += f"{'':2s}"
                line += f"{data.get('Year_of_perihelion', 0):04d}"
                line += f"{'':1s}"
                line += f"{data.get('Month_of_perihelion', 0):02d}"
                line += f"{'':1s}"
                line += f"{data.get('Day_of_perihelion', 0):7.4f}"
                line += f"{'':1s}"
                line += f"{data.get('Perihelion_dist', 0):9.6f}"
                line += f"{'':2s}"
                line += f"{data.get('e', 0):8.6f}"
                line += f"{'':2s}"
                line += f"{data.get('Peri', 0):8.4f}"
                line += f"{'':2s}"
                line += f"{data.get('Node', 0):8.4f}"
                line += f"{'':2s}"
                line += f"{data.get('i', 0):8.4f}"
                line += f"{'':2s}"

                if "Epoch_year" in data:
                    line += f"{data.get('Epoch_year', 0):04d}"
                    line += f"{data.get('Epoch_month', 0):02d}"
                    line += f"{data.get('Epoch_day', 0):02d}"
                else:
                    line += f"{'':8s}"

                line += f"{'':2s}"
                line += f"{data.get('H', 0):4.1f}"
                line += f"{'':1s}"
                line += f"{data.get('G', 0):4.1f}"
                line += f"{'':2s}"
                line += f"{data.get('Designation_and_name', ''):56s}"
                line += f"{'':1s}"
                line += f"{data.get('Ref', ' '):>9s}"
                line += "\n"
                f.write(line)

    @staticmethod
    def convertDatePacked(value: float) -> str:
        """
        Conversion is described on
        https://www.minorplanetcenter.net/iau/info/PackedDates.html
        """
        value = int(value)

        if 0 <= value < 10:
            resultChar = f"{value:1d}"
        elif 10 <= value < 36:
            resultChar = chr(ord("A") + value - 10)
        elif 36 <= value < 62:
            resultChar = chr(ord("a") + value - 36)
        else:
            resultChar = " "

        return resultChar

    def generateCycleCountTextPacked(self, cycle: int) -> str:
        digit1Value = cycle % 10
        digit2Value = int(cycle / 10)
        cycleChar1 = f"{digit1Value:1d}"
        cycleChar2 = self.convertDatePacked(digit2Value)
        cycleText = cycleChar2 + cycleChar1

        return cycleText

    @staticmethod
    def generateCenturyPacked(century: str) -> str:
        centConvert = {"18": "I", "19": "J", "20": "K", "21": "L"}
        return centConvert.get(century, " ")

    def generateDesignationPacked(self, designation: str) -> str:
        """
        Description of conversion in
        https://minorplanetcenter.net//iau/info/PackedDes.html
        """
        if not designation:
            return "xxxxxxx"

        designation = designation.strip()
        century = designation[0:2]
        centuryPacked = self.generateCenturyPacked(century)

        year = designation[2:4]
        halfMonth = designation[5]
        halfMonthOrder = designation[6]
        cycleText = designation[7:11]

        cycle = int(cycleText) if cycleText and cycleText.isdigit() else 0

        cycleText = self.generateCycleCountTextPacked(cycle)

        designationPacked = f"{centuryPacked}{year}{halfMonth}{cycleText}{halfMonthOrder}"
        return designationPacked

    def generateDatePacked(self, month: str, day: str) -> str:
        """
        Conversion is described on
        https://www.minorplanetcenter.net/iau/info/PackedDates.html
        """
        dateChar1 = self.convertDatePacked(month)
        dateChar2 = self.convertDatePacked(day)
        dayPacked = dateChar1 + dateChar2
        return dayPacked

    def generateEpochPacked(self, epoch: float) -> str:
        """
        Conversion is described on
        https://www.minorplanetcenter.net/iau/info/PackedDates.html
        """
        if not epoch:
            return "xxxxx"

        date = self.app.dReg.mount.instance.obsSite.ts.tt_jd(int(epoch + 0.5))
        year, month, day = date.tt_strftime("%Y-%m-%d").split("-")
        century = year[0:2]
        centuryPacked = self.generateCenturyPacked(century)
        year = year[2:4]
        dayPacked = self.generateDatePacked(month, day)

        epochPackedText = f"{centuryPacked:1s}{year:2s}{dayPacked}"
        return epochPackedText

    def generateOldDesignationPacked(self, numberText: str) -> str:
        if not numberText:
            return "xxxxxxx"

        number = int(numberText.rstrip(")").lstrip("("))
        numberChar = self.convertDatePacked(number / 10000)
        designationPacked = f"{numberChar}{number % 10000:04d}  "

        return designationPacked

    def formatDesignation(self, data: dict[str, Any]) -> str:
        if "Number" in data:
            return self.generateOldDesignationPacked(data.get("Number", ""))
        return self.generateDesignationPacked(data.get("Principal_desig", ""))

    @staticmethod
    def formatArc(data: dict[str, Any]) -> str:
        if "Arc_years" in data:
            return f"{data.get('Arc_years', ''):9s}"
        if "Arc_length" in data:
            return f"{data.get('Arc_length', 0):4.0f} days"
        return f"{'':9s}"

    @staticmethod
    def formatNameField(data: dict[str, Any]) -> str:
        if "Number" in data:
            return f"{data.get('Number', ''):>8s} {data.get('Name', ''):18s}"
        return f"{'':9s}{data.get('Principal_desig', ''):18s}"

    def formatAsteroidRecord(self, data: dict[str, Any]) -> str:
        """
        Data format of json and file description in
        https://minorplanetcenter.net/Extended_Files/Extended_MPCORB_Data_Format_Manual.pdf
        we have a mix of new and old style designation to manage. the old style seem to
        have the key 'Number' in json, new style not.
        """
        epochPacked = self.generateEpochPacked(data.get("Epoch", 0))
        fields = [
            f"{self.formatDesignation(data):7s}",
            f"{data.get('H', 0):<5g}",
            f"{data.get('G', 0):5g}",
            f"{epochPacked:5s}",
            f"{data.get('M', 0):9.5f}",
            f" {data.get('Peri', 0):9.5f}",
            f" {data.get('Node', 0):9.5f}",
            f" {data.get('i', 0):9.5f}",
            f" {data.get('e', 0):9.7f}",
            f"{data.get('n', 0):11.8f}",
            f"{data.get('a', 0):11.7f}",
            f" {data.get('U', ''):1s}",
            f"{data.get('Ref', ''):9s}",
            f"{data.get('Num_obs', 0):5.0f}",
            f"{data.get('Num_opps', 0):3.0f}",
            self.formatArc(data),
            f"{data.get('rms', 0):4.2f}",
            f"{data.get('Perturbers', ''):3s}",
            f"{data.get('Perturbers_2', ''):3s}",
            f"{data.get('Computer', ''):10s}",
            f"{data.get('Hex_flags', ''):4s}",
            self.formatNameField(data),
            f"{data.get('Last_obs', '').replace('-', ''):8s}",
            f"{data.get('Tp', 0):13.5f}",
        ]
        return " ".join(fields)

    def writeAsteroidMPC(self, datas: list[dict[str, Any]], dataFilePath: Path) -> None:
        dest = dataFilePath / "asteroids.mpc"
        with open(dest, "w") as f:
            f.writelines(self.formatAsteroidRecord(data) + "\n" for data in datas)

    @staticmethod
    def writeSatelliteTLE(datas: list[Any], dataFilePath: Path) -> None:
        """
        Data format of TLE and file description in
        """
        dest = dataFilePath / "satellites.tle"
        with open(dest, "w") as f:
            for data in datas:
                line1, line2 = export_tle(data.model)
                f.write(data.name + "\n")
                f.write(line1 + "\n")
                f.write(line2 + "\n")
