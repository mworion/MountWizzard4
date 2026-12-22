# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
from mw4.gui.mainWaddon.tabAddon import TabAddon
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.utilities.nativeQt.qtMessageDialog import MWMessageDialog
from mw4.gui.utilities.qtHelpers import changeStyleDynamic
from mw4.logic.controllers.model.modelManage import (
    deleteWorstStar,
    isTargetReached,
    starCount,
    writeOptimizedModel,
)
from mw4.logic.controllers.model.modelRunSupport import findFittingModel
from mw4.mountcontrol.model import Model
from pathlib import Path
from PySide6.QtCore import Qt, Slot
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mw4.gui.mainWindow.mainWindow import MainWindow


class ModelManage(TabAddon):
    def __init__(self, mainW: "MainWindow") -> None:
        super().__init__(mainW)
        self.mainW = mainW
        self.app = mainW.app
        self.msg = mainW.app.signals.ui.msg
        self.ui = mainW.ui
        self.runningOptimize = False
        self.fittedModelPath = Path()
        self.plane = None

        modelShowSlots = [
            self.showModelPosition,
            self.showErrorAscending,
            self.showErrorDistribution,
        ]
        ms = self.app.dReg.mount.instance.signals
        for slot in modelShowSlots:
            ms.getModelDone.connect(slot)
        ms.namesDone.connect(self.setNameList)

        self.ui.refreshName.clicked.connect(self.refreshName)
        self.ui.refreshModel.clicked.connect(self.refreshModel)
        self.ui.clearModel.clicked.connect(self.clearModel)
        self.ui.loadName.clicked.connect(self.loadName)
        self.ui.saveName.clicked.connect(self.saveName)
        self.ui.deleteName.clicked.connect(self.deleteName)
        self.ui.runOptimize.clicked.connect(self.runOptimize)
        self.ui.cancelOptimize.clicked.connect(self.cancelOptimize)
        self.ui.deleteWorstPoint.clicked.connect(self.deleteWorstPoint)
        self.ui.openAnalyseW.clicked.connect(self.sendAnalyseFileName)

        for slot in modelShowSlots:
            self.ui.targetRMS.valueChanged.connect(slot)
        self.app.signals.ui.colorChange.connect(self.updateColorSet)
        self.app.signals.model.refreshModel.connect(self.refreshModel)
        self.app.signals.model.refreshName.connect(self.refreshName)

    def initConfig(self) -> None:
        config = self.app.config["WindowMain"]
        self.ui.targetRMS.setValue(config.get("targetRMS", 10))
        self.ui.optimizeOverall.setChecked(config.get("optimizeOverall", True))
        self.ui.optimizeSingle.setChecked(config.get("optimizeSingle", True))
        self.showModelPosition()
        self.showErrorAscending()
        self.showErrorDistribution()

    def storeConfig(self) -> None:
        config = self.app.config["WindowMain"]
        config["targetRMS"] = self.ui.targetRMS.value()
        config["optimizeOverall"] = self.ui.optimizeOverall.isChecked()
        config["optimizeSingle"] = self.ui.optimizeSingle.isChecked()

    def setupIcons(self) -> None:
        self.mainW.wIcon(self.ui.runOptimize, "start")
        self.mainW.wIcon(self.ui.cancelOptimize, "cross-circle")
        self.mainW.wIcon(self.ui.deleteWorstPoint, "circle-minus")
        self.mainW.wIcon(self.ui.clearModel, "trash")
        self.mainW.wIcon(self.ui.openAnalyseW, "bar-chart")
        self.mainW.wIcon(self.ui.loadName, "load")
        self.mainW.wIcon(self.ui.saveName, "save")
        self.mainW.wIcon(self.ui.deleteName, "trash")
        self.mainW.wIcon(self.ui.refreshName, "reload")
        self.mainW.wIcon(self.ui.refreshModel, "reload")

    def updateColorSet(self) -> None:
        for plot in [
            self.ui.modelPositions,
            self.ui.errorDistribution,
            self.ui.errorAscending,
        ]:
            plot.colorChange()
        self.showModelPosition()
        self.showErrorAscending()
        self.showErrorDistribution()

    @Slot(object)
    def setNameList(self, model: Model) -> None:
        self.ui.nameList.clear()
        for name in model.nameList:
            self.ui.nameList.addItem(name)
        self.ui.nameList.sortItems()

    @Slot()
    def showModelPosition(self) -> None:
        model = self.app.dReg.mount.instance.model
        if not model.numberStars or not model.starList:
            self.ui.modelPositions.p[0].clear()
            return
        altitude = np.array([x.alt.degrees for x in model.starList])
        azimuth = np.array([x.az.degrees for x in model.starList])
        error = np.array([x.errorRMS for x in model.starList])
        errorAngle = np.array([np.radians(x.errorAngle.degrees) for x in model.starList])
        index = np.array([star.number for star in model.starList])
        self.ui.modelPositions.barItem.setLabel("right", "Error [RMS]")
        self.ui.modelPositions.plot(
            azimuth,
            altitude,
            z=error,
            ang=errorAngle,
            range={"xMin": -91, "yMin": -91, "xMax": 91, "yMax": 91},
            bar=True,
            data=list(zip(index, error, strict=True)),
            reverse=True,
            tip="PointNo: {data[0]}\nErrorRMS: {data[1]:0.1f}".format,
        )
        self.ui.modelPositions.plotLoc(
            self.app.dReg.mount.instance.obsSite.location.latitude.degrees
        )
        self.ui.modelPositions.scatterItem.sigClicked.connect(self.pointClicked)

    @Slot()
    def showErrorAscending(self) -> None:
        model = self.app.dReg.mount.instance.model
        error = np.array([star.errorRMS for star in model.starList])
        if len(error) == 0:
            self.ui.errorAscending.p[0].clear()
            return
        index = np.array([star.number for star in model.starList])
        self.ui.errorAscending.p[0].setLabel("bottom", "Starcount")
        self.ui.errorAscending.p[0].setLabel("left", "Error per Star [arcsec]")
        temp = sorted(zip(error))
        y = [x[0] for x in temp]
        self.ui.errorAscending.plot(
            index, y, color=self.mainW.M_GREEN, tip="ErrorRMS: {y:0.1f}".format
        )

    @Slot()
    def showErrorDistribution(self) -> None:
        model = self.app.dReg.mount.instance.model
        error = np.array([x.errorRMS for x in model.starList])
        if len(error) == 0:
            self.ui.errorDistribution.p[0].clear()
            return
        errorAngle = np.array([x.errorAngle.degrees for x in model.starList])
        self.ui.errorDistribution.plot(
            errorAngle, error, color=self.mainW.M_GREEN, tip="ErrorRMS: {y:0.1f}".format
        )

    @Slot()
    def clearRefreshName(self) -> None:
        changeStyleDynamic(self.ui.refreshName, "run", "false")
        changeStyleDynamic(self.ui.modelNameGroup, "run", "false")
        self.ui.deleteName.setEnabled(True)
        self.ui.saveName.setEnabled(True)
        self.ui.loadName.setEnabled(True)
        self.app.dReg.mount.instance.signals.namesDone.disconnect(self.clearRefreshName)
        self.msg.emit(0, "Model", "Manage", "Model names refreshed")

    @Slot()
    def refreshName(self) -> None:
        self.app.dReg.mount.instance.signals.namesDone.connect(self.clearRefreshName)
        self.ui.deleteName.setEnabled(False)
        self.ui.saveName.setEnabled(False)
        self.ui.loadName.setEnabled(False)
        changeStyleDynamic(self.ui.refreshName, "run", "true")
        changeStyleDynamic(self.ui.modelNameGroup, "run", "true")
        self.app.dReg.mount.instance.getNames()

    def loadName(self) -> None:
        if self.ui.nameList.currentItem() is None:
            self.msg.emit(2, "Model", "Manage error", "No model name selected")
            return
        modelName = self.ui.nameList.currentItem().text()
        if not self.app.dReg.mount.instance.model.loadName(modelName):
            self.msg.emit(2, "Model", "Manage error", f"Model load failed: {modelName}")
            return
        self.msg.emit(0, "Model", "Manage", f"Model loaded: {modelName}")
        self.refreshModel()

    def saveName(self) -> None:
        modelName, ok = MWInputDialog.getText(self.mainW, "Save model", "New model name", "")
        if modelName is None or not modelName or not ok:
            self.msg.emit(2, "Model", "Manage error", "No model name given")
            return

        if not self.app.dReg.mount.instance.model.storeName(modelName):
            self.msg.emit(2, "Model", "Manage error", f"Model cannot be saved {modelName}")
            return
        self.msg.emit(0, "Model", "Manage", f"Model saved: {modelName}")
        self.refreshName()

    def deleteName(self) -> None:
        if self.ui.nameList.currentItem() is None:
            self.msg.emit(2, "Model", "Manage error", "No model name selected")
            return

        modelName = self.ui.nameList.currentItem().text()
        if not MWMessageDialog.question(
            self.mainW, "Delete model", f"Delete model {modelName} from database?"
        ):
            return

        if not self.app.dReg.mount.instance.model.deleteName(modelName):
            self.msg.emit(2, "Model", "Manage error", f"Model cannot be deleted {modelName}")
            return
        self.msg.emit(0, "Model", "Manage", f"Model deleted: {modelName}")
        self.refreshName()

    @Slot()
    def clearRefreshModel(self) -> None:
        changeStyleDynamic(self.ui.refreshModel, "run", "false")
        changeStyleDynamic(self.ui.modelGroup, "run", "false")
        self.ui.deleteWorstPoint.setEnabled(True)
        self.ui.runOptimize.setEnabled(True)
        self.ui.clearModel.setEnabled(True)
        self.app.dReg.mount.instance.signals.getModelDone.disconnect(self.clearRefreshModel)
        self.msg.emit(0, "Model", "Manage", "Model data refreshed")
        self.fittedModelPath, pointsOut = findFittingModel(
            self.app.dReg.mount.instance.model, self.app.mwGlob["modelDir"]
        )
        if not self.fittedModelPath.is_file():
            self.ui.originalModel.setText("No fitting model file found")
            return
        if pointsOut:
            self.fittedModelPath = writeOptimizedModel(
                self.fittedModelPath,
                self.app.mwGlob["modelDir"],
                pointsOut,
                self.app.dReg.mount.instance.model,
            )
        if self.fittedModelPath.is_file():
            self.msg.emit(0, "Model", "Manage", f"Found: {self.fittedModelPath.stem}")
            self.ui.originalModel.setText(self.fittedModelPath.stem)
            self.sendAnalyseFileName()
        else:
            self.ui.originalModel.setText("No fitting model file found")

    @Slot()
    def refreshModel(self) -> None:
        changeStyleDynamic(self.ui.refreshModel, "run", "true")
        changeStyleDynamic(self.ui.modelGroup, "run", "true")
        self.app.dReg.mount.instance.signals.getModelDone.connect(self.clearRefreshModel)
        self.ui.deleteWorstPoint.setEnabled(False)
        self.ui.runOptimize.setEnabled(False)
        self.ui.clearModel.setEnabled(False)
        self.app.dReg.mount.instance.getModel()

    def clearModel(self) -> None:
        if not MWMessageDialog.question(self.mainW, "Clear model", "Clear actual alignment model"):
            return
        if not self.app.dReg.mount.instance.model.clearModel():
            self.msg.emit(2, "Model", "Manage error", "Actual model cannot be cleared")
            return
        self.msg.emit(0, "Model", "Manage", "Actual model cleared")
        self.refreshModel()

    def deleteWorstPoint(self) -> None:
        model = self.app.dReg.mount.instance.model
        if not model.numberStars:
            return
        result = deleteWorstStar(model)
        if not result.success:
            self.msg.emit(2, "Model", "Manage error", "Worst point cannot be deleted")
            return
        self.msg.emit(0, "Model", "Manage", result.text())
        self.refreshModel()

    def finishOptimize(self) -> None:
        """ " """
        if self.ui.optimizeOverall.isChecked():
            self.app.dReg.mount.instance.signals.getModelDone.disconnect(self.runTargetRMS)
        else:
            self.app.dReg.mount.instance.signals.getModelDone.disconnect(self.runSingleRMS)

        changeStyleDynamic(self.ui.runOptimize, "run", "false")
        self.ui.deleteWorstPoint.setEnabled(True)
        self.ui.clearModel.setEnabled(True)
        self.ui.refreshModel.setEnabled(True)
        self.ui.cancelOptimize.setEnabled(False)
        self.msg.emit(0, "Model", "Manage", "Optimizing done")
        self.refreshModel()

    def runOptimizeStep(self, overall: bool) -> None:
        mount = self.app.dReg.mount.instance
        if isTargetReached(mount.model, self.ui.targetRMS.value(), overall):
            self.runningOptimize = False

        if self.runningOptimize and starCount(mount.model) > 1:
            result = deleteWorstStar(mount.model)
            if not result.success:
                self.runningOptimize = False
                self.msg.emit(
                    2,
                    "Model",
                    "Manage error",
                    f"Point [{result.number + 1:3.0f}] cannot be deleted",
                )
            else:
                self.msg.emit(0, "Model", "Manage", result.text())
            mount.getModel()
        else:
            self.finishOptimize()

    @Slot()
    def runTargetRMS(self) -> None:
        self.runOptimizeStep(True)

    @Slot()
    def runSingleRMS(self) -> None:
        self.runOptimizeStep(False)

    def runOptimize(self) -> None:
        self.msg.emit(1, "Model", "Manage", "Start optimizing model")
        self.runningOptimize = True
        self.ui.deleteWorstPoint.setEnabled(False)
        self.ui.clearModel.setEnabled(False)
        self.ui.refreshModel.setEnabled(False)
        self.ui.cancelOptimize.setEnabled(True)
        changeStyleDynamic(self.ui.runOptimize, "run", "true")

        if self.ui.optimizeOverall.isChecked():
            self.app.dReg.mount.instance.signals.getModelDone.connect(self.runTargetRMS)
            self.runTargetRMS()
        else:
            self.app.dReg.mount.instance.signals.getModelDone.connect(self.runSingleRMS)
            self.runSingleRMS()

    def cancelOptimize(self) -> None:
        self.runningOptimize = False

    def sendAnalyseFileName(self) -> None:
        self.app.signals.ui.showAnalyse.emit(self.fittedModelPath)

    def pointClicked(self, scatterPlotItem, points, event) -> None:
        if event.double() or event.button() != Qt.MouseButton.LeftButton:
            return
        if len(points[0].data()) == 0:
            return

        index = points[0].data()[0]
        error = self.app.dReg.mount.instance.model.starList[index].errorRMS
        text = f"Do you want to delete \npoint {index:3.0f}"
        text += f"\nRMS of {error:5.1f} arcsec"

        if not MWMessageDialog.question(self.mainW, "Deleting point", text):
            return
        if not self.app.dReg.mount.instance.model.deletePoint(index):
            self.msg.emit(2, "Model", "Manage error", f"Point {index:3.0f} cannot be deleted")
            return

        text = f"Point: {index:3.0f}, RMS of {error:5.1f}"
        text += " arcsec deleted."
        self.msg.emit(0, "Model", "Manage", text)
        self.refreshModel()
