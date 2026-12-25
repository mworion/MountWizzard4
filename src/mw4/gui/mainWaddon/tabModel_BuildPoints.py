# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from mw4.base.operationStatus import OperationStatus
from mw4.base.tpool import Worker, setupWorker, startWorker
from mw4.gui.mainWaddon.tabAddon import TabAddon
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.qtHelpers import changeStyleDynamic
from mw4.logic.controllers.model.buildpointsSupport import (
    MAX_ITERATIONS,
    generateUntilTarget,
    querySimbad,
)
from PySide6.QtCore import QSignalBlocker, Slot
from pyvo.dal.exceptions import DALServiceError
from skyfield.api import Angle
from skyfield.timelib import Time
from skyfield.toposlib import GeographicPosition
from threading import Event
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from mw4.gui.mainWindow.mainWindow import MainWindow


class BuildPoints(TabAddon):
    # widget names, used as config keys as well, with their default values
    CONFIG_NUMBERS: ClassVar[dict[str, int]] = {
        "numberGridPointsRow": 5,
        "numberGridPointsCol": 6,
        "altitudeMin": 30,
        "altitudeMax": 75,
        "numberDSOPoints": 15,
        "numberSpiral": 30,
        "numberCelestialStepHA": 15,
        "numberCelestialStepDEC": 15,
        "meridianDistanceFlip": 5,
        "safetyMarginValue": 0,
    }
    CONFIG_CHECKS: ClassVar[dict[str, bool]] = {
        "autoDeleteMeridian": False,
        "autoDeleteHorizon": True,
        "useSafetyMargin": False,
        "avoidFlip": False,
        "noSort": True,
        "sortAZ": False,
        "sortDomeAZ": False,
        "sortALT": False,
        "keepGeneratedPoints": False,
        "ditherBuildPoints": False,
    }

    def __init__(self, mainW: "MainWindow") -> None:  # noqa: PLR0915
        super().__init__(mainW)
        self.mainW = mainW
        self.app = mainW.app
        self.msg = mainW.app.signals.ui.msg
        self.ui = mainW.ui
        self.lastGenerator: str = "none"
        self.sortedGenerators: dict = {
            "grid": self.genBuildGrid,
            "align": self.genBuildAlign,
            "celestial": self.genBuildCelestial,
            "dso": self.genBuildDSO,
            "file": self.genBuildFile,
            "model": self.genModel,
        }
        self.simbadRa: Angle | None = None
        self.simbadDec: Angle | None = None
        self.workerGenerateDSO: Worker = setupWorker(self.runnerGenerateDSO)
        self.workerGenerateDSO.signals.error.connect(self.handleDSOGenerationError)
        self.workerSortDomeAz: Worker = setupWorker(self.runnerSortDomeAz)
        self.stopSortDomeAz = Event()
        self.sortDomeAzPending: bool = False
        self.dsoGenerationParams: tuple[Angle, Angle, Time, GeographicPosition] | None = None
        self.dsoGenerationTarget = 0
        self.dsoGenerationSamples = 0
        self.dsoGenerationPasses = 0
        self.dsoGenerationKeep = False
        self.dsoGenerationCandidates: list[list[float]] | None = None
        self.dsoGenerationError: str | None = None

        self.ui.genBuildGrid.clicked.connect(self.genBuildGrid)
        self.ui.genBuildAlign3.clicked.connect(self.genBuildAlign)
        self.ui.numberGridPointsCol.valueChanged.connect(self.genBuildGrid)
        self.ui.numberGridPointsRow.valueChanged.connect(self.genBuildGrid)
        self.ui.altitudeMin.valueChanged.connect(self.genBuildGrid)
        self.ui.altitudeMax.valueChanged.connect(self.genBuildGrid)
        self.ui.genBuildCelestial.clicked.connect(self.genBuildCelestial)
        self.ui.numberCelestialStepHA.valueChanged.connect(self.genBuildCelestial)
        self.ui.numberCelestialStepDEC.valueChanged.connect(self.genBuildCelestial)
        self.ui.meridianDistanceFlip.valueChanged.connect(self.genBuildCelestial)
        self.ui.genBuildFile.clicked.connect(self.genBuildFile)
        self.ui.genBuildDSO.clicked.connect(self.genBuildDSO)
        self.ui.genModel.clicked.connect(self.genModel)
        self.ui.numberDSOPoints.valueChanged.connect(self.genBuildDSO)
        self.ui.numberSpiral.valueChanged.connect(self.genBuildGoldenSpiral)
        self.ui.saveBuildPoints.clicked.connect(self.saveBuildFile)
        self.ui.saveBuildPointsAs.clicked.connect(self.saveBuildFileAs)
        self.ui.loadBuildPoints.clicked.connect(self.loadBuildFile)
        self.ui.genBuildSpiral.clicked.connect(self.genBuildGoldenSpiral)
        self.ui.clearBuildP.clicked.connect(self.clearBuildP)
        self.ui.noSort.clicked.connect(self.rebuildPoints)
        self.ui.sortAZ.clicked.connect(self.rebuildPoints)
        self.ui.sortDomeAZ.clicked.connect(self.rebuildPoints)
        self.ui.sortALT.clicked.connect(self.rebuildPoints)
        self.ui.ditherBuildPoints.clicked.connect(self.rebuildPoints)
        self.ui.avoidFlip.clicked.connect(self.rebuildPoints)
        self.ui.autoDeleteMeridian.clicked.connect(self.rebuildPoints)
        self.ui.autoDeleteHorizon.clicked.connect(self.rebuildPoints)
        self.ui.useSafetyMargin.clicked.connect(self.rebuildPoints)
        self.app.signals.hemisphere.buildPointsChanged.connect(self.buildPointsChanged)
        self.ui.generateQuery.editingFinished.connect(self.querySimbad)
        self.app.signals.system.onlineModeChanged.connect(self.setupDsoGui)

    def initConfig(self) -> None:
        config = self.app.config["WindowMain"]
        self.ui.buildPFileName.setText(config.get("buildPFileName", ""))
        for name, value in self.CONFIG_NUMBERS.items():
            widget = getattr(self.ui, name)
            # loading a value must not start the generation of build points
            with QSignalBlocker(widget):
                widget.setValue(config.get(name, value))
        for name, checked in self.CONFIG_CHECKS.items():
            getattr(self.ui, name).setChecked(config.get(name, checked))

    def storeConfig(self) -> None:
        config = self.app.config["WindowMain"]
        config["buildPFileName"] = self.ui.buildPFileName.text()
        for name in self.CONFIG_NUMBERS:
            config[name] = getattr(self.ui, name).value()
        for name in self.CONFIG_CHECKS:
            config[name] = getattr(self.ui, name).isChecked()

    def setupIcons(self) -> None:
        self.mainW.wIcon(self.ui.loadBuildPoints, "load")
        self.mainW.wIcon(self.ui.saveBuildPoints, "save")
        self.mainW.wIcon(self.ui.saveBuildPointsAs, "save")
        self.mainW.wIcon(self.ui.clearBuildP, "trash")

    def genBuildGrid(self) -> None:
        self.lastGenerator = "grid"
        numbRows = int(self.ui.numberGridPointsRow.value())
        numbCols = int(self.ui.numberGridPointsCol.value())
        # we only have equal cols
        col = 2 * int(numbCols / 2)
        self.ui.numberGridPointsCol.setValue(col)
        numbCols = col
        minAlt = int(self.ui.altitudeMin.value())
        maxAlt = int(self.ui.altitudeMax.value())

        if not self.app.buildPoint.genGrid(minAlt, maxAlt, numbRows, numbCols):
            self.msg.emit(2, "Model", "Buildpoints", "Could not generate grid")
            return
        self.processPoints()

    def genBuildAlign(self) -> None:
        self.lastGenerator = "align"
        suc = self.app.buildPoint.genAlign(altBase=55, azBase=10, numberBase=3)
        if not suc:
            self.msg.emit(2, "Model", "Buildpoints", "Could not generate 3 align stars")
            return
        self.processPoints()

    def genBuildCelestial(self) -> None:
        self.lastGenerator = "celestial"
        stepHA = int(self.ui.numberCelestialStepHA.value())
        stepDec = int(self.ui.numberCelestialStepDEC.value())
        distFlip = int(self.ui.meridianDistanceFlip.value())
        suc = self.app.buildPoint.genGreaterCircle(stepHA, stepDec, distFlip)
        if not suc:
            self.msg.emit(2, "Model", "Buildpoints", "Build points celestial cannot be generated")
            return

        if self.ui.ditherBuildPoints.isChecked():
            self.app.buildPoint.ditherPoints()
        self.processPoints()

    def genBuildDSO(self) -> None:
        self.lastGenerator = "dso"
        if self.workerGenerateDSO.locked:
            return

        ha = self.app.dReg.mount.instance.obsSite.raJNow
        dec = self.app.dReg.mount.instance.obsSite.decJNow
        lst = self.app.dReg.mount.instance.obsSite.timeSidereal
        timeJD = self.app.dReg.mount.instance.obsSite.timeJD
        location = self.app.dReg.mount.instance.obsSite.location

        if ha is None or dec is None or location is None or lst is None:
            self.msg.emit(2, "Model", "Buildpoints", "DSO Path cannot be generated - mount off")
            return

        if self.simbadRa is not None and self.simbadDec is not None:
            ha = self.simbadRa
            dec = self.simbadDec

        self.ui.numberDSOPoints.setEnabled(False)
        self.ui.genBuildDSO.setEnabled(False)
        changeStyleDynamic(self.ui.genBuildDSO, "run", "true")
        self.dsoGenerationParams = (ha, dec, timeJD, location)
        self.dsoGenerationTarget = int(self.ui.numberDSOPoints.value())
        self.dsoGenerationSamples = 0
        self.dsoGenerationPasses = 0
        self.dsoGenerationKeep = self.ui.keepGeneratedPoints.isChecked()
        self.dsoGenerationCandidates = None
        self.dsoGenerationError = None
        if self.dsoGenerationTarget <= 0:
            self.finishDSOGeneration(True)
            return
        self.startNextDSOGeneration()

    def runnerGenerateDSO(
        self,
        ha: Angle,
        dec: Angle,
        timeJD: Time,
        location: GeographicPosition,
        numberPoints: int,
    ) -> list[list[float]] | None:
        return self.app.buildPoint.generateDSOPath(ha, dec, timeJD, location, numberPoints)

    @Slot(object)
    def storeDSOGenerationCandidates(self, candidates: list[list[float]] | None) -> None:
        self.dsoGenerationCandidates = candidates

    @Slot(str)
    def handleDSOGenerationError(self, error: str) -> None:
        self.dsoGenerationError = error

    def startNextDSOGeneration(self) -> None:
        if self.dsoGenerationParams is None:
            self.finishDSOGeneration(
                False,
                "DSO path generation could not start because mount data is unavailable",
                process=False,
            )
            return
        if self.dsoGenerationPasses >= MAX_ITERATIONS - 1:
            self.finishDSOGeneration(False, "Could not generate the requested number of DSO points")
            return

        remaining = self.dsoGenerationTarget - len(self.app.buildPoint.buildP)
        self.dsoGenerationSamples += (
            self.dsoGenerationTarget if self.dsoGenerationPasses == 0 else max(remaining, 1)
        )
        self.dsoGenerationPasses += 1
        self.dsoGenerationCandidates = None
        startWorker(
            self.workerGenerateDSO,
            self.app.threadPool,
            self.runnerGenerateDSO,
            *self.dsoGenerationParams,
            self.dsoGenerationSamples,
            resultMethod=self.storeDSOGenerationCandidates,
            finishedMethod=self.finishDSOGenerationPass,
        )

    @Slot()
    def finishDSOGenerationPass(self) -> None:
        if self.dsoGenerationError is not None:
            self.finishDSOGeneration(False, "DSO path generation failed", process=False)
            return

        candidates = self.dsoGenerationCandidates
        if candidates is None:
            self.finishDSOGeneration(
                False, "Could not generate enough above-horizon points for the requested DSO path"
            )
            return

        if not self.dsoGenerationKeep:
            self.app.buildPoint.clearBuildP()
        for candidate in candidates:
            self.app.buildPoint.addBuildP(candidate)
        self.autoDeletePoints()
        if len(self.app.buildPoint.buildP) >= self.dsoGenerationTarget:
            self.finishDSOGeneration(True)
        elif self.dsoGenerationPasses < MAX_ITERATIONS - 1:
            self.startNextDSOGeneration()
        else:
            self.finishDSOGeneration(False, "Could not generate the requested number of DSO points")

    def finishDSOGeneration(
        self, success: bool, error: str | None = None, process: bool = True
    ) -> None:
        if error is not None:
            self.msg.emit(2, "Model", "Buildpoints", error)
        if process:
            if not success and error is None:
                self.msg.emit(
                    2,
                    "Model",
                    "Buildpoints",
                    f"Generated {len(self.app.buildPoint.buildP)} of "
                    f"{self.dsoGenerationTarget} requested DSO points",
                )
            if self.ui.ditherBuildPoints.isChecked():
                self.app.buildPoint.ditherPoints()
            self.processPoints()

        self.ui.genBuildDSO.setEnabled(True)
        self.ui.numberDSOPoints.setEnabled(True)
        changeStyleDynamic(self.ui.genBuildDSO, "run", "false")
        self.dsoGenerationParams = None
        self.dsoGenerationError = None

    def genBuildGoldenSpiral(self) -> None:
        self.lastGenerator = "spiral"
        numberTarget = int(self.ui.numberSpiral.value())
        changeStyleDynamic(self.ui.genBuildSpiral, "run", "true")
        generateUntilTarget(
            lambda numberPoints: self.app.buildPoint.generateGoldenSpiral(
                numberPoints=numberPoints
            ),
            self.autoDeletePoints,
            lambda: len(self.app.buildPoint.buildP),
            numberTarget,
        )
        self.processPoints()
        changeStyleDynamic(self.ui.genBuildSpiral, "run", "false")

    def genModel(self) -> None:
        self.lastGenerator = "model"
        self.app.buildPoint.clearBuildP()
        model = self.app.dReg.mount.instance.model
        for star in model.starList:
            self.app.buildPoint.addBuildP(
                # pyrefly: ignore[bad-argument-type]
                [int(star.alt.degrees), int(star.az.degrees), self.app.buildPoint.UNPROCESSED]
            )
        self.processPoints()

    def genBuildFile(self) -> None:
        self.lastGenerator = "file"
        fileName = self.ui.buildPFileName.text()
        if not fileName:
            self.msg.emit(2, "Model", "Buildpoints", "Build points file name not given")
            return

        fullFileName = self.app.mwGlob["configDir"] / (fileName + ".bpts")
        if not self.app.buildPoint.loadBuildP(fullFileName):
            text = f"Build points file [{fileName}] could not be loaded"
            self.msg.emit(2, "Model", "Buildpoints", text)
            return
        self.processPoints()

    def loadBuildFile(self) -> None:
        folder = self.app.mwGlob["configDir"]
        fileTypes = "Build Point Files (*.bpts)"
        fileTypes += ";; CSV Files (*.csv)"
        fileTypes += ";; Model Files (*.model)"
        fullFileName = MWFileDialog.getOpenFileName(
            self.mainW, "Open build point file", folder, fileTypes
        )
        if not fullFileName or not fullFileName.is_file():
            return
        suc = self.app.buildPoint.loadBuildP(fullFileName)
        if suc:
            self.ui.buildPFileName.setText(fullFileName.stem)
            self.msg.emit(0, "Model", "Buildpoints", f"Build file {fullFileName.name} loaded")
        else:
            self.msg.emit(
                2,
                "Model",
                "Buildpoints",
                f"Build file [{fullFileName.name}] cannot be loaded",
            )
        self.genBuildFile()

    def saveBuildFile(self) -> None:
        fileName = self.ui.buildPFileName.text()
        if not fileName:
            self.msg.emit(0, "Model", "Buildpoints", "Build points file name not given")
            return

        self.app.buildPoint.saveBuildP(fileName)
        self.msg.emit(0, "Model", "Buildpoints", f"Build file {fileName} saved")

    def saveBuildFileAs(self) -> None:
        folder = self.app.mwGlob["configDir"]
        saveFilePath = MWFileDialog.getSaveFileName(
            self.mainW, "Save build point file", folder, "Build point files (*.bpts)"
        )
        if saveFilePath.is_dir() or not saveFilePath.stem:
            return

        self.app.buildPoint.saveBuildP(saveFilePath.stem)
        self.ui.buildPFileName.setText(saveFilePath.stem)
        self.msg.emit(0, "Model", "Buildpoints", f"Build file {saveFilePath.stem} saved")

    def clearBuildP(self) -> None:
        self.app.buildPoint.clearBuildP()
        self.app.signals.hemisphere.drawBuildPoints.emit()
        self.app.signals.hemisphere.redrawHemisphere.emit()

    def autoDeletePoints(self) -> None:
        if self.ui.autoDeleteHorizon.isChecked():
            self.app.buildPoint.deleteBelowHorizon()
        if self.ui.autoDeleteMeridian.isChecked():
            self.app.buildPoint.deleteCloseMeridian()
        if self.ui.useSafetyMargin.isChecked():
            value = int(self.ui.safetyMarginValue.value())
            self.app.buildPoint.deleteCloseHorizonLine(value)

    def shutdown(self) -> None:
        self.stopSortDomeAz.set()

    def runnerSortDomeAz(
        self, points: list[list[float]]
    ) -> tuple[list[list[float]], list[list[float]] | None]:
        return points, self.app.buildPoint.getSortedByDomeAz(points, self.stopSortDomeAz)

    def startSortDomeAz(self) -> None:
        if self.workerSortDomeAz.locked:
            self.sortDomeAzPending = True
            return
        self.stopSortDomeAz.clear()
        # a model run must not start with points which are not sorted yet
        self.ui.runModel.setEnabled(False)
        startWorker(
            self.workerSortDomeAz,
            self.app.threadPool,
            self.runnerSortDomeAz,
            [list(point) for point in self.app.buildPoint.buildP],
            resultMethod=self.storeSortDomeAz,
            finishedMethod=self.finishSortDomeAz,
        )

    @Slot(object)
    def storeSortDomeAz(self, result: tuple[list[list[float]], list[list[float]] | None]) -> None:
        points, pointsSorted = result
        isModelRunning = self.app.statusOperationRunning == OperationStatus.MODEL_BATCH
        if pointsSorted is None or self.stopSortDomeAz.is_set() or isModelRunning:
            return
        if self.app.buildPoint.buildP != points:
            return
        self.app.buildPoint.buildP = pointsSorted
        if self.ui.avoidFlip.isChecked():
            self.app.buildPoint.sortActualPierside()
        self.app.signals.hemisphere.redrawHemisphere.emit()
        self.app.signals.hemisphere.drawBuildPoints.emit()

    @Slot()
    def finishSortDomeAz(self) -> None:
        if self.workerSortDomeAz.locked:
            return
        if self.sortDomeAzPending:
            self.sortDomeAzPending = False
            self.startSortDomeAz()
            return
        isModelRunning = self.app.statusOperationRunning == OperationStatus.MODEL_BATCH
        self.ui.runModel.setEnabled(not isModelRunning)

    def autoSortPoints(self) -> None:
        # a sorting which is still running belongs to outdated points or settings
        self.stopSortDomeAz.set()
        self.sortDomeAzPending = False
        if self.ui.sortALT.isChecked():
            self.app.buildPoint.sortAlt()
        if self.ui.sortAZ.isChecked():
            self.app.buildPoint.sortAz()
        if self.ui.avoidFlip.isChecked():
            self.app.buildPoint.sortActualPierside()
        if self.ui.sortDomeAZ.isChecked() and bool(self.app.dReg.dome.stat):
            self.startSortDomeAz()

    @Slot()
    def buildPointsChanged(self) -> None:
        self.lastGenerator = "none"

    def processPoints(self) -> None:
        self.autoDeletePoints()
        self.autoSortPoints()
        self.app.signals.hemisphere.redrawHemisphere.emit()
        self.app.signals.hemisphere.drawBuildPoints.emit()

    def rebuildPoints(self) -> None:
        if self.lastGenerator in self.sortedGenerators:
            self.sortedGenerators[self.lastGenerator]()
        self.processPoints()

    @Slot()
    def setupDsoGui(self) -> None:
        isOnline = self.app.isOnline
        self.ui.generateQuery.setEnabled(isOnline)
        self.ui.generateRa.setEnabled(isOnline)
        self.ui.generateDec.setEnabled(isOnline)
        self.ui.generateQueryText.setEnabled(isOnline)
        self.ui.generateRaText.setEnabled(isOnline)
        self.ui.generateDecText.setEnabled(isOnline)

    def querySimbad(self) -> None:
        if not self.app.isOnline:
            self.msg.emit(2, "Model", "Buildpoints", "MW4 is offline")
            return

        self.ui.generateRa.setText("")
        self.ui.generateDec.setText("")
        self.simbadRa = None
        self.simbadDec = None

        ident = self.ui.generateQuery.text().strip()
        if not ident:
            self.msg.emit(2, "Model", "Buildpoints", "No query data given")
            return

        try:
            result = querySimbad(ident)
        except DALServiceError as error:
            self.msg.emit(2, "Model", "Buildpoints", f"SIMBAD service unavailable: {error}")
            return
        if result is None:
            self.msg.emit(2, "Model", "Buildpoints", f"Nox response from SIMBAD for {ident}")
            return

        self.simbadRa, self.simbadDec = result
        self.ui.generateRa.setText(f"{self.simbadRa.degrees:.6f}")
        self.ui.generateDec.setText(f"{self.simbadDec.degrees:.6f}")
