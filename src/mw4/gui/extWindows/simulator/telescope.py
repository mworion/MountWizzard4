# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
from mw4.base.appProtocol import AppProtocol
from mw4.gui.extWindows.simulator.materials import Materials
from mw4.gui.extWindows.simulator.tools import linkModel
from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QVector3D
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow


class SimulatorTelescope(QObject):
    def __init__(self, parent: "SimulatorWindow", app: AppProtocol) -> None:
        super().__init__(parent)
        self.parentWindow = parent
        self.app = app
        self.app.signals.model.updateDomeSettings.connect(self.updatePositions)

    @Slot()
    def updatePositions(self) -> None:
        """
        updateSettings resize parts depending on the setting made in the dome
        tab. likewise some transformations have to be reverted as they are
        propagated through entity linking.

        :return:
        """
        if not self.app.dReg.mount.stat:
            return

        north = self.app.dReg.mount.instance.geometry.offNorth * 1000
        east = self.app.dReg.mount.instance.geometry.offEast * 1000
        vertical = self.app.dReg.mount.instance.geometry.offVert * 1000

        node = self.parentWindow.entityModel.get("mountBase")
        if node:
            node["trans"].setTranslation(QVector3D(north, -east, 1000 + vertical))

        latitude = self.app.dReg.mount.instance.obsSite.location.latitude.degrees
        node = self.parentWindow.entityModel.get("lat")
        if node:
            node["trans"].setRotationY(-abs(latitude))
        self.updateOtaPositions()

    def updateOtaPositions(self) -> None:
        offPlateOTA = self.app.dReg.mount.instance.geometry.offPlateOTA * 1000
        cfg = self.app.config["SettingDome"]
        lat = -cfg.get("offLAT", 0) * 1000

        node = self.parentWindow.entityModel.get("gem")
        if node:
            node["mesh"].setYExtent(abs(lat) + 80)
            node["trans"].setTranslation(QVector3D(159.0, lat / 2, 338.5))

        node = self.parentWindow.entityModel.get("gemCorr")
        if node:
            node["trans"].setTranslation(QVector3D(0.0, lat / 2, 0.0))

        scaleRad = (offPlateOTA - 25) / 55
        scaleRad = max(scaleRad, 1)

        node = self.parentWindow.entityModel.get("otaRing")
        if node:
            node["trans"].setScale3D(QVector3D(1.0, scaleRad, scaleRad))
            node["trans"].setTranslation(QVector3D(0.0, 0.0, -10 * scaleRad + 10))

        node = self.parentWindow.entityModel.get("otaTube")
        if node:
            node["trans"].setScale3D(QVector3D(1.0, scaleRad, scaleRad))
            node["trans"].setTranslation(QVector3D(0.0, 0.0, -10 * scaleRad + 10))

        node = self.parentWindow.entityModel.get("otaImagetrain")
        if node:
            node["trans"].setTranslation(QVector3D(0, 0, 65 * (scaleRad - 1)))

    @Slot()
    def updateRotation(self) -> None:
        """
        updateMount moves ra and dec axis according to the values in the mount.

        :return:
        """
        angRA = self.app.dReg.mount.instance.obsSite.angularPosRA
        angDEC = self.app.dReg.mount.instance.obsSite.angularPosDEC
        if not (angRA and angDEC):
            return

        node = self.parentWindow.entityModel.get("ra")
        if node:
            node["trans"].setRotationX(-angRA.degrees + 90)

        node = self.parentWindow.entityModel.get("dec")
        if node:
            node["trans"].setRotationZ(-angDEC.degrees)

    def createMountBase(self) -> dict[str, dict[str, Any]]:
        return {
            "mountRoot": {
                "parent": "ref_fusion_m",
            },
            "mountBase": {
                "parent": "mountRoot",
                "source": "mount-base.stl",
                "trans": [0, 0, 1000],
                "mat": Materials().mountBlack,
            },
            "mountKnobs": {
                "parent": "mountBase",
                "source": "mount-base-knobs.stl",
                "mat": Materials().aluKnobs,
            },
            "lat": {
                "parent": "mountBase",
                "trans": [0, 0, 70],
                "rot": [0, -90 + 48, 0],
            },
            "mountRa": {
                "parent": "lat",
                "source": "mount-ra.stl",
                "trans": [0, 0, -70],
                "mat": Materials().mountBlack,
            },
            "ra": {
                "parent": "mountRa",
                "trans": [0, 0, 190],
            },
        }

    def createDeclinationAxis(self) -> dict[str, dict[str, Any]]:
        return {
            "mountDec": {
                "parent": "ra",
                "source": "mount-dec.stl",
                "trans": [0, 0, -190],
                "mat": Materials().mountBlack,
            },
            "mountDecKnobs": {
                "parent": "ra",
                "source": "mount-dec-knobs.stl",
                "trans": [0, 0, -190],
                "mat": Materials().aluKnobs,
            },
            "mountDecWeights": {
                "parent": "ra",
                "source": "mount-dec-weights.stl",
                "trans": [0, 0, -190],
                "mat": Materials().stainless,
            },
            "dec": {
                "parent": "mountDec",
                "trans": [159, 0, 190],
            },
            "mountHead": {
                "parent": "dec",
                "source": "mount-head.stl",
                "trans": [-159, 0, -190],
                "mat": Materials().mountBlack,
            },
            "mountHeadKnobs": {
                "parent": "dec",
                "source": "mount-head-knobs.stl",
                "trans": [-159, 0, -190],
                "mat": Materials().aluKnobs,
            },
        }

    def createOta(self) -> dict[str, dict[str, Any]]:
        return {
            "gem": {
                "parent": "mountHead",
                "source": ["cuboid", 100, 60, 10],
                "trans": [159, 0, 338.5],
                "mat": Materials().aluCCD,
            },
            "gemCorr": {
                "parent": "gem",
                "scale": [1, 1, 1],
            },
            "otaPlate": {
                "parent": "gemCorr",
                "source": "ota-plate.stl",
                "mat": Materials().mountBlack,
            },
            "otaRing": {
                "parent": "otaPlate",
                "source": "ota-ring-s.stl",
                "scale": [1, 1, 1],
                "mat": Materials().mountBlack,
            },
            "otaTube": {
                "parent": "otaPlate",
                "source": "ota-tube-s.stl",
                "scale": [1, 1, 1],
                "mat": Materials().white,
            },
            "otaImagetrain": {
                "parent": "gemCorr",
                "source": "ota-imagetrain.stl",
                "scale": [1, 1, 1],
                "mat": Materials().mountBlack,
            },
            "otaCCD": {
                "parent": "otaImagetrain",
                "source": "ota-ccd.stl",
                "mat": Materials().aluCCD,
            },
            "otaFocus": {
                "parent": "otaImagetrain",
                "source": "ota-focus.stl",
                "mat": Materials().aluRed,
            },
            "otaFocusTop": {
                "parent": "otaImagetrain",
                "source": "ota-focus-top.stl",
                "mat": Materials().white,
            },
        }

    def create(self) -> bool:
        lat = self.app.dReg.mount.instance.obsSite.location.latitude.degrees
        model = {
            **self.createMountBase(),
            **self.createDeclinationAxis(),
            **self.createOta(),
        }
        if lat < 0:
            model["mountBase"]["rot"] = [0, 0, 180]

        linkModel(model, self.parentWindow.entityModel)
        self.updateRotation()
        self.updatePositions()
        return True
