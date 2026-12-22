# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
from mw4.base.appProtocol import AppProtocol
from mw4.base.operationStatus import OperationStatus
from mw4.base.transform import J2000ToJNow
from mw4.gui.extWindows.image.imageSignals import ImageWindowSignals
from mw4.gui.extWindows.image.imageTabs import ImageTabs
from mw4.gui.mainWaddon.slewInterface import SlewInterface
from mw4.gui.utilities.nativeQt.qtFileDialog import MWFileDialog
from mw4.gui.utilities.nativeQt.qtMessageDialog import MWMessageDialog
from mw4.gui.utilities.qtHelpers import changeStyleDynamic, getTabIndex
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets import image_ui
from mw4.logic.controllers.imageWindow.photometry import Photometry
from mw4.logic.file.fileHandler import FileHandler
from mw4.logic.fits.fitsFunction import getCoordinatesFromHeader, getImageHeader
from mw4.mountcontrol.convertGui import convertToDMS, convertToHMS
from pathlib import Path
from PySide6.QtCore import Slot
from PySide6.QtGui import QCloseEvent
from skyfield.api import Angle
from typing import ClassVar


class ImageWindow(MWidget):
    TAB_ASPECT: ClassVar = [
        "image",
        "imageSource",
        "tiltSquare",
        "tiltTriangle",
        "background",
        "backgroundRMS",
        "hfr",
        "roundness",
    ]

    TAB_LEVEL: ClassVar = [
        "imageSource",
        "tiltSquare",
        "tiltTriangle",
        "aberration",
    ]

    def __init__(self, app: AppProtocol, title: str) -> None:
        super().__init__()
        self.app = app
        self.msg = app.signals.ui.msg
        self.threadPool = app.threadPool
        self.ui = image_ui.Ui_ImageDialog()
        self.ui.setupUi(self.ws)
        self.setNoFocus(self)
        self.setMinimumSize(self.FULL_WIDTH, self.FULL_HEIGHT)
        self.setWindowTitle("Image")
        self.signals = ImageWindowSignals()
        self.photometry = Photometry(self, np.zeros((1, 1)))
        self.fileHandler = FileHandler(self)
        self.slewInterface = SlewInterface(self)
        self.imageFileName: Path = Path()
        self.imageFileNameOld: Path = Path()
        self.cyclicExposure: bool = False
        self.exposureTime: float = 1
        self.binning: int = 1
        self.folder: Path = Path()
        self.result: dict = {}
        self.isExposing: bool = False
        self.isSolving: bool = False
        self.tabs = ImageTabs(self)

    def initConfig(self) -> None:
        config = self.app.config.get("WindowImage", {})
        self.setPositionWindow(config)
        self.ui.color.setCurrentIndex(config.get("color", 0))
        self.ui.snTarget.setCurrentIndex(config.get("snTarget", 0))
        self.ui.tabImage.setCurrentIndex(config.get("tabImage", 0))
        self.imageFileName = Path(config.get("imageFileName", ""))
        self.folder = Path(self.app.mwGlob.get("imageDir", ""))
        self.ui.showCrosshair.setChecked(config.get("showCrosshair", False))
        self.ui.aspectLocked.setChecked(config.get("aspectLocked", False))
        self.ui.continous.setChecked(config.get("continous", False))
        self.ui.autoSolve.setChecked(config.get("autoSolve", False))
        self.ui.embedData.setChecked(config.get("embedData", False))
        self.ui.photometryGroup.setChecked(config.get("photometryGroup", False))
        self.ui.isoLayer.setChecked(config.get("isoLayer", False))
        self.ui.flipH.setChecked(config.get("flipH", False))
        self.ui.flipV.setChecked(config.get("flipV", False))
        self.ui.showValues.setChecked(config.get("showValues", False))
        self.ui.offsetTiltAngle.setValue(config.get("offsetTiltAngle", 0))
        self.ui.timeTagImage.setChecked(config.get("timeTagImage", True))
        self.tabs.setCrosshair()

    def storeConfig(self) -> None:
        configMain = self.app.config
        configMain["WindowImage"] = {}
        config = configMain["WindowImage"]
        self.getPositionWindow(config)
        config["color"] = self.ui.color.currentIndex()
        config["snTarget"] = self.ui.snTarget.currentIndex()
        config["tabImage"] = self.ui.tabImage.currentIndex()
        config["imageFileName"] = str(self.imageFileName)
        config["showCrosshair"] = self.ui.showCrosshair.isChecked()
        config["aspectLocked"] = self.ui.aspectLocked.isChecked()
        config["continous"] = self.ui.continous.isChecked()
        config["autoSolve"] = self.ui.autoSolve.isChecked()
        config["embedData"] = self.ui.embedData.isChecked()
        config["photometryGroup"] = self.ui.photometryGroup.isChecked()
        config["isoLayer"] = self.ui.isoLayer.isChecked()
        config["flipH"] = self.ui.flipH.isChecked()
        config["flipV"] = self.ui.flipV.isChecked()
        config["showValues"] = self.ui.showValues.isChecked()
        config["offsetTiltAngle"] = self.ui.offsetTiltAngle.value()
        config["timeTagImage"] = self.ui.timeTagImage.isChecked()

    def showWindow(self) -> None:
        self.ui.load.clicked.connect(self.selectImage)
        self.ui.flipH.clicked.connect(self.showCurrent)
        self.ui.flipV.clicked.connect(self.showCurrent)
        self.ui.aspectLocked.clicked.connect(self.setAspectLocked)
        self.ui.photometryGroup.clicked.connect(self.processPhotometry)
        self.ui.snTarget.currentIndexChanged.connect(self.processPhotometry)
        self.ui.solve.clicked.connect(self.solveCurrent)
        self.ui.expose.clicked.connect(self.exposeImage)
        self.ui.abortExpose.clicked.connect(self.abortExpose)
        self.ui.abortSolve.clicked.connect(self.abortSolve)
        self.ui.slewCenter.clicked.connect(self.slewCenter)
        self.ui.syncModelToImage.clicked.connect(self.syncModelToImage)
        self.ui.image.barItem.sigLevelsChangeFinished.connect(self.copyLevels)
        self.app.timeMgr.update1s.connect(self.updateWindowsStats)
        self.app.signals.ui.colorChange.connect(self.colorChange)
        self.app.signals.ui.showImage.connect(self.showImage)
        self.app.signals.ui.operationRunning.connect(self.operationMode)
        self.fileHandler.signals.imageLoaded.connect(self.processPhotometry)
        self.photometry.signals.photometryFinished.connect(self.resultPhotometry)
        self.signals.solveImage.connect(self.solveImage)
        self.operationMode(self.app.statusOperationRunning)
        self.setAspectLocked()
        self.clearGui()
        self.setupIcons()
        self.colorChange()
        self.show()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.storeConfig()
        super().closeEvent(event)

    def setupIcons(self) -> None:
        self.wIcon(self.ui.load, "load")

    @Slot()
    def colorChange(self) -> None:
        self.setStyleSheet(self.mw4Style)
        self.tabs.colorChange()
        self.setupIcons()
        self.showCurrent()

    def clearGui(self) -> None:
        self.ui.medianHFR.setText("")
        self.ui.hfrPercentile.setText("")
        self.ui.numberStars.setText("")
        self.ui.aspectRatioPercentile.setText("")
        tab = self.ui.tabImage
        tabIndex = getTabIndex(tab, "Image")
        for i in range(self.ui.tabImage.count()):
            if i == tabIndex:
                continue
            self.ui.tabImage.setTabEnabled(i, False)

    @Slot(int)
    def operationMode(self, status: int) -> None:
        if status == OperationStatus.MODEL_BATCH:
            self.ui.groupImageActions.setEnabled(False)
        elif status == OperationStatus.IDLE:
            self.ui.groupImageActions.setEnabled(True)

    def setButtonExposingStatusEnabled(self) -> None:
        if not self.app.dReg.camera.stat:
            self.ui.expose.setEnabled(False)
            self.ui.abortExpose.setEnabled(False)
        elif self.isExposing:
            self.ui.load.setEnabled(False)
            self.ui.abortExpose.setEnabled(True)
        else:
            self.ui.expose.setEnabled(True)
            self.ui.load.setEnabled(True)
            self.ui.abortExpose.setEnabled(False)

    def setButtonSolvingStatusEnabled(self) -> None:
        isPlateSolve = bool(self.app.dReg.plateSolve.stat)
        isImage = self.imageFileName.is_file()
        self.ui.solve.setEnabled(isPlateSolve and isImage)
        self.ui.abortSolve.setEnabled(isPlateSolve and isImage and self.isSolving)

    @Slot()
    def updateWindowsStats(self) -> None:
        changeStyleDynamic(self.ui.expose, "run", "true" if self.isExposing else "false")
        changeStyleDynamic(self.ui.solve, "run", "true" if self.isSolving else "false")
        self.setButtonExposingStatusEnabled()
        self.setButtonSolvingStatusEnabled()

    @Slot()
    def selectImage(self) -> None:
        selected = MWFileDialog.getOpenFileName(
            self,
            "Select image file",
            self.folder,
            "All (*.fit* *.xisf);; FITS files (*.fit*);;XISF files (*.xisf)",
        )
        if not selected or not selected.is_file():
            self.msg.emit(0, "Image", "Loading", "No image selected")
            return
        self.imageFileName = selected

        self.msg.emit(0, "Image", "Image selected", self.imageFileName.stem)
        self.folder = self.imageFileName.parents[0]
        if self.ui.autoSolve.isChecked():
            self.signals.solveImage.emit(self.imageFileName)
        self.app.signals.ui.showImage.emit(self.imageFileName)

    @Slot()
    def copyLevels(self) -> None:
        level = self.ui.image.barItem.levels()
        for tab in self.TAB_LEVEL:
            getattr(self.ui, f"{tab}").barItem.setLevels(level)

    @Slot()
    def setAspectLocked(self) -> None:
        isLocked = self.ui.aspectLocked.isChecked()
        for tab in self.TAB_ASPECT:
            getattr(self.ui, f"{tab}").p[0].setAspectLocked(isLocked)

    @Slot()
    def resultPhotometry(self) -> None:
        changeStyleDynamic(self.ui.photometryGroup, "run", "false")
        if len(self.photometry.hfr) == 0:
            self.msg.emit(2, "Image", "Photometry error", "Too low pixel stack")
        else:
            self.msg.emit(0, "Image", "Photometry", "Calculation done")

    @Slot()
    def processPhotometry(self) -> None:
        isPhotometry = self.ui.photometryGroup.isChecked()
        self.clearGui()
        image = self.fileHandler.image
        if image is None or getattr(image, "size", 0) == 0 or not isPhotometry:
            self.ui.showValues.setEnabled(False)
            self.ui.isoLayer.setEnabled(False)
            return

        changeStyleDynamic(self.ui.photometryGroup, "run", "true")
        self.ui.showValues.setEnabled(isPhotometry)
        self.ui.isoLayer.setEnabled(isPhotometry)
        snTarget = self.ui.snTarget.currentIndex()
        self.photometry.processPhotometry(self.fileHandler.image, snTarget)

    @Slot(Path)
    def showImage(self, imagePath: Path) -> None:
        if not imagePath.is_file():
            return
        changeStyleDynamic(self.ui.headerGroup, "run", "true")
        self.setWindowTitle(f"Imaging:   {imagePath.name}")
        flipH = self.ui.flipH.isChecked()
        flipV = self.ui.flipV.isChecked()
        self.fileHandler.loadImage(imagePath, flipH, flipV)
        image = self.fileHandler.image
        if image is None or getattr(image, "size", 0) == 0:
            self.clearGui()
            self.ui.showValues.setEnabled(False)
            self.ui.isoLayer.setEnabled(False)
            self.msg.emit(2, "Image", "Loading", "Image contains no usable pixels")

    @Slot()
    def showCurrent(self) -> None:
        self.showImage(self.imageFileName)

    def exposeRaw(self, exposureTime: float, binning: int) -> bool:
        if not self.app.dReg.camera.stat:
            self.msg.emit(2, "Image", "Error", "No camera connected")
            return False
        self.imageFileNameOld = self.imageFileName
        timeString = self.app.dReg.mount.instance.obsSite.timeJD.utc_strftime("%Y-%m-%d-%H-%M-%S")
        if self.ui.timeTagImage.isChecked():
            self.imageFileName = self.app.mwGlob["imageDir"] / (timeString + "-exposure.fits")
        else:
            self.imageFileName = self.app.mwGlob["imageDir"] / "exposure.fits"
        if not self.app.dReg.camera.instance.expose(self.imageFileName, exposureTime, binning):
            return False
        self.msg.emit(0, "Image", "Exposing", self.imageFileName.stem)
        return True

    def resetImage(self) -> None:
        self.app.dReg.camera.signals.saved.disconnect(self.exposeImageDone)
        self.isExposing = False
        self.app.signals.ui.operationRunning.emit(OperationStatus.IDLE)

    @Slot(Path)
    def exposeImageDone(self, imagePath: Path) -> None:
        self.msg.emit(0, "Image", "Downloaded", imagePath.stem)
        self.imageFileName = imagePath
        if self.ui.autoSolve.isChecked():
            self.signals.solveImage.emit(imagePath)
            self.app.dReg.camera.signals.saved.disconnect(self.exposeImageDone)
            self.isExposing = False
            self.app.signals.ui.operationRunning.emit(OperationStatus.SOLVE)
        else:
            self.resetImage()
        if self.ui.continous.isChecked():
            self.ui.expose.clicked.emit()
            return

    @Slot()
    def exposeImage(self) -> None:
        if not self.exposeRaw(
            self.app.dReg.camera.instance.exposureTime1,
            self.app.dReg.camera.instance.binning1,
        ):
            return
        self.app.signals.ui.operationRunning.emit(OperationStatus.EXPOSE_1)
        self.isExposing = True
        self.app.dReg.camera.signals.saved.connect(self.exposeImageDone)

    @Slot()
    def abortExpose(self) -> None:
        self.app.dReg.camera.instance.abort()
        self.imageFileName = self.imageFileNameOld
        self.ui.continous.setChecked(False)
        self.resetImage()
        self.msg.emit(2, "Image", "Expose", "Exposing aborted")

    @Slot(object)
    def solveDone(self, result: dict) -> None:
        self.isSolving = False
        self.app.dReg.plateSolve.signals.result.disconnect(self.solveDone)

        if not result["success"]:
            self.msg.emit(2, "Image", "Solving error", result.get("message"))
            self.app.signals.ui.operationRunning.emit(OperationStatus.IDLE)
            return

        text = f"RA: {convertToHMS(result['raJ2000S'])} "
        text += f"({result['raJ2000S'].hours:4.3f}), "
        self.msg.emit(0, "Image", "Solved", text)
        text = f"DEC: {convertToDMS(result['decJ2000S'])} "
        text += f"({result['decJ2000S'].degrees:4.3f}), "
        self.msg.emit(0, "", "", text)
        text = f"Angle: {result['angleS'].degrees:3.0f}, "
        self.msg.emit(0, "", "", text)
        text = f"Scale: {result['scaleS']:4.3f}, "
        self.msg.emit(0, "", "", text)
        text = f"Error: {result['errorRMS_S']:4.1f}"
        self.msg.emit(0, "", "", text)

        if self.ui.embedData.isChecked():
            self.showCurrent()
        self.app.signals.ui.operationRunning.emit(OperationStatus.IDLE)

    def solveImage(self, imagePath: Path) -> None:
        if not imagePath.is_file():
            return

        self.app.signals.ui.operationRunning.emit(OperationStatus.SOLVE)
        self.app.dReg.plateSolve.signals.result.connect(self.solveDone)
        self.app.dReg.plateSolve.instance.solve(imagePath, self.ui.embedData.isChecked())
        self.isSolving = True
        self.msg.emit(0, "Image", "Solving", imagePath.stem)

    @Slot()
    def solveCurrent(self) -> None:
        self.signals.solveImage.emit(self.imageFileName)

    @Slot()
    def abortSolve(self) -> None:
        self.app.dReg.plateSolve.instance.abort()
        self.app.signals.ui.operationRunning.emit(OperationStatus.IDLE)

    def slewDirect(self, ra: Angle, dec: Angle) -> None:
        if not self.app.dReg.mount.stat:
            self.msg.emit(2, "Image", "Mount", "Mount is not connected")
            return
        question = "<b>Slewing to target</b>"
        question += "<br><br>Selected coordinates are:<br>"
        question += f"<font color={self.M_PRIMa}> RA: {ra.hours:3.2f}h"
        question += f"   DEC: {dec.degrees:3.2f}°</font>"
        question += "<br><br>Would you like to start slewing?<br>"

        if not MWMessageDialog.question(self, "Slewing mount", question):
            return
        self.slewInterface.slewTargetRaDec(ra, dec)

    @Slot()
    def slewCenter(self) -> None:
        ra, dec = getCoordinatesFromHeader(self.fileHandler.header)
        self.slewDirect(ra, dec)

    @Slot()
    def syncModelToImage(self) -> None:
        if not self.app.dReg.mount.stat:
            self.msg.emit(2, "Image", "Mount", "Mount is not connected")
            return
        if not self.imageFileName.is_file():
            self.msg.emit(2, "Image", "Mount", "No image loaded")
            return

        ra, dec = getCoordinatesFromHeader(getImageHeader(self.imageFileName))
        self.app.signals.ui.operationRunning.emit(OperationStatus.MODEL_SYNC)
        obs = self.app.dReg.mount.instance.obsSite
        raJNow, decJNow = J2000ToJNow(ra, dec, obs.timeJD)
        with self.app.dReg.mount.instance.targetLock:
            obs.setTargetRaDec(raJNow, decJNow)
            suc = obs.syncPositionToTarget()

        if suc:
            t = "Successfully synced model in mount to coordinates"
            self.msg.emit(1, "Model", "Run", t)
        else:
            t = "No sync, match failed because coordinates to far off for model"
            self.msg.emit(2, "Model", "Run error", t)
        self.app.signals.ui.operationRunning.emit(OperationStatus.IDLE)
