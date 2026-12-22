# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import numpy as np
from mw4.base.appProtocol import AppProtocol
from mw4.gui.extWindows.simulator.materials import Materials
from PySide6.Qt3DCore import Qt3DCore
from PySide6.Qt3DExtras import Qt3DExtras
from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QFont, QVector3D
from skyfield import functions
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mw4.gui.extWindows.simulator.simulatorW import SimulatorWindow


class SimulatorBuildPoints(QObject):
    LINE_RADIUS = 0.02
    POINT_SPHERE_RADIUS = 4
    POINT_RADIUS = 0.07
    FONT_SIZE = 50

    def __init__(self, parent: "SimulatorWindow", app: AppProtocol) -> None:
        super().__init__(parent)
        self.parentWindow = parent
        self.app = app
        self.points = []
        self.parentWindow.ui.showBuildPoints.checkStateChanged.connect(self.showEnable)
        self.parentWindow.ui.showNumbers.checkStateChanged.connect(self.create)
        self.parentWindow.ui.showSlewPath.checkStateChanged.connect(self.create)
        self.app.signals.hemisphere.updatePointMarker.connect(self.create)
        self.app.signals.hemisphere.drawBuildPoints.connect(self.create)

    @Slot()
    def showEnable(self) -> None:
        isVisible = self.parentWindow.ui.showBuildPoints.isChecked()
        node = self.parentWindow.entityModel.get("buildPoints")
        if node:
            node["entity"].setEnabled(isVisible)

    def clear(self) -> None:
        node = self.parentWindow.entityModel.get("buildPoints")
        if not node:
            return

        node["entity"].setParent(None)
        del self.parentWindow.entityModel["buildPoints"]["entity"]
        del self.parentWindow.entityModel["buildPoints"]
        self.points = []

    def updatePositions(self) -> None:
        if not self.app.dReg.mount.instance.obsSite.haJNow:
            return

        _, _, _, PB, PD = self.app.dReg.mount.instance.calcTransformationMatricesActual()
        if PB is None or PD is None:
            return
        PB[2] += 1
        node = self.parentWindow.entityModel.get("buildPoints")
        if node:
            node["trans"].setTranslation(QVector3D(PB[0], PB[1], PB[2]))

    def createLine(
        self,
        parentEntity: Qt3DCore.QEntity,
        dx: float,
        dy: float,
        dz: float,
    ) -> tuple:
        """
        Create a line draw a line between two point or better along dx, dy, dz.
        Therefore, three transformations are made and the resulting vector has
        to be translated half the length, because is will be drawn symmetrically
        to the starting point.
        """
        radius, alt, az = functions.to_spherical(np.array((dx, dy, dz)))
        az = np.degrees(az)
        alt = np.degrees(alt)

        e1 = Qt3DCore.QEntity(parentEntity)
        trans1 = Qt3DCore.QTransform()
        trans1.setRotationZ(az + 90)
        e1.addComponent(trans1)

        e2 = Qt3DCore.QEntity(e1)
        trans2 = Qt3DCore.QTransform()
        trans2.setRotationX(-alt)
        e2.addComponent(trans2)

        e3 = Qt3DCore.QEntity(e2)
        mesh3 = Qt3DExtras.QCylinderMesh()
        mesh3.setRadius(self.LINE_RADIUS)
        mesh3.setLength(radius)
        trans3 = Qt3DCore.QTransform()
        trans3.setTranslation(QVector3D(0, radius / 2, 0))
        e3.addComponent(mesh3)
        e3.addComponent(trans3)
        mat3 = Materials().lines
        e3.addComponent(mat3)

        return (e1, trans1, e2, trans2, e3, trans3, mesh3, mat3)

    def createPoint(
        self,
        parentEntity: Qt3DCore.QEntity,
        alt: float,
        az: float,
        status: int,
    ) -> tuple:
        """
        The point is located in a distance of radius meters from the ota axis
        and positioned in azimuth and altitude correctly. its representation
        is a small ball mesh.
        """
        entity = Qt3DCore.QEntity(parentEntity)
        mesh = Qt3DExtras.QSphereMesh()
        mesh.setRadius(self.POINT_RADIUS)
        mesh.setRings(30)
        mesh.setSlices(30)
        trans = Qt3DCore.QTransform()
        x, y, z = functions.from_spherical(self.POINT_SPHERE_RADIUS, alt, az)
        trans.setTranslation(QVector3D(x, y, z))
        entity.addComponent(mesh)
        entity.addComponent(trans)

        material = [Materials().points, Materials().pointsRed, Materials().pointsGreen]
        mat = material[status]
        entity.addComponent(mat)
        return (entity, mesh, trans, mat), x, y, z

    def createAnnotation(
        self,
        parentEntity: Qt3DCore.QEntity,
        alt: float,
        az: float,
        text: str,
        status: int,
        faceIn: bool = False,
    ) -> tuple:
        """
        The annotation - basically the number of the point - is positioned
        relative to the build point in its local coordinate system. to face the
        text to the viewer (azimuth), the text is first rotated to be upright
        and secondly to turn is fac according to the altitude of the viewer.
        it is done in two entities to simplify the rotations as they are in
        this case relative to each other.
        faceIn changes the behaviour to have the text readable from inside or
        outside.
        """
        e1 = Qt3DCore.QEntity(parentEntity)
        trans1 = Qt3DCore.QTransform()
        if faceIn:
            trans1.setRotationZ(az - 90)
        else:
            trans1.setRotationZ(az + 90)
        e1.addComponent(trans1)

        e3 = Qt3DCore.QEntity(e1)
        trans3 = Qt3DCore.QTransform()
        trans3.setTranslation(QVector3D(0.08, 0.0, 0.08))
        e3.addComponent(trans3)

        e2 = Qt3DCore.QEntity(e3)
        mesh2 = Qt3DExtras.QExtrudedTextMesh()
        mesh2.setText(text)
        mesh2.setDepth(0.05)
        mesh2.setFont(QFont("Arial", self.FONT_SIZE))
        trans2 = Qt3DCore.QTransform()
        if faceIn:
            trans2.setRotationX(90 + alt)
        else:
            trans2.setRotationX(90 - alt)
        trans2.setScale(0.15)
        e2.addComponent(mesh2)
        e2.addComponent(trans2)
        material = [Materials().points, Materials().pointsRed, Materials().pointsGreen]
        mat2 = material[status]
        e2.addComponent(mat2)
        return (e1, trans1, e2, trans2, mesh2, mat2, e3, trans3)

    def loopCreate(self, buildPointEntity: Qt3DCore.QEntity) -> None:
        isNumber = self.parentWindow.ui.showNumbers.isChecked()
        isSlewPath = self.parentWindow.ui.showSlewPath.isChecked()

        for index, point in enumerate(self.app.buildPoint.buildP):
            status = int(point[2])
            e, x, y, z = self.createPoint(
                buildPointEntity, np.radians(point[0]), np.radians(-point[1]), status
            )
            if isNumber:
                a = self.createAnnotation(e[0], point[0], -point[1], f"{index:02d}", status)
            else:
                a = None
            if index and isSlewPath:
                x0 = self.points[-1]["x"]
                y0 = self.points[-1]["y"]
                z0 = self.points[-1]["z"]
                dx = x - x0
                dy = y - y0
                dz = z - z0
                line = self.createLine(e[0], dx, dy, dz)
            else:
                line = None

            element = {"x": x, "y": y, "z": z, "a": a, "e": e, "l": line}
            self.points.append(element)

    @Slot()
    def create(self) -> bool:
        """
        Create show the point in the sky if checked, in addition if
        selected the slew path between the points, and in addition if checked
        the point numbers as the azimuth (second element in tuple) is turning
        clockwise, it's opposite to the right turning coordinate system (z is
        upwards), which means an angle around z (which is azimuth) turns
        counterclockwise. So we have to set - azimuth for coordinate calculation
        """
        if len(self.app.buildPoint.buildP) == 0:
            return False
        ref_fusion = self.parentWindow.entityModel.get("ref_fusion")
        if not ref_fusion:
            return False

        self.clear()
        buildPointEntity = Qt3DCore.QEntity()
        buildPointEntity.setParent(ref_fusion["entity"])

        buildPointTransform = Qt3DCore.QTransform()
        buildPointEntity.addComponent(buildPointTransform)
        self.parentWindow.entityModel["buildPoints"] = {
            "entity": buildPointEntity,
            "trans": buildPointTransform,
        }
        self.loopCreate(buildPointEntity)
        self.updatePositions()
        self.showEnable()
        return True
