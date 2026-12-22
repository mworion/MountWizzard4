# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion

import glob
import mw4.gui
import mw4.gui.mainWaddon.tabModel_Manage
import os
import pytest
import shutil
import warnings
from contextlib import suppress
from mw4.gui.mainWaddon.tabModel_Manage import ModelManage
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets.main_ui import Ui_MainWindow
from mw4.mountcontrol.modelStar import ModelStar
from pathlib import Path
from PySide6.QtCore import Qt
from skyfield.api import Angle, Star
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    files = glob.glob("tests/work/model/*.model")
    for f in files:
        os.remove(f)
    shutil.copy("tests/testData/test.model", "tests/work/model/test.model")
    shutil.copy("tests/testData/test1.model", "tests/work/model/test1.model")
    shutil.copy("tests/testData/test-opt.model", "tests/work/model/test-opt.model")

    mainW = MWidget()
    mainW.app = makeApp()
    mainW.ui = Ui_MainWindow()
    mainW.ui.setupUi(mainW)
    window = ModelManage(mainW)
    yield window
    mainW.app.threadPool.waitForDone(10000)


def disconnectSignal(signal):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with suppress(RuntimeError, TypeError):
            signal.disconnect()


@pytest.fixture(autouse=True)
def resetModelState(function):
    disconnectSignal(function.app.mount.signals.getModelDone)
    disconnectSignal(function.app.mount.signals.namesDone)
    function.app.mount.model.starList = []
    function.app.mount.model.nameList = []
    function.app.mount.model.numberStars = 0
    function.app.mount.model.errorRMS = 0
    function.runningOptimize = False
    function.runningTargetRMS = False


def test_initConfig_1(function):
    function.app.config["WindowMain"] = {}
    with (
        mock.patch.object(function, "showModelPosition"),
        mock.patch.object(function, "showErrorAscending"),
        mock.patch.object(function, "showErrorDistribution"),
    ):
        function.initConfig()
        assert function.ui.targetRMS.value() == 10


def test_storeConfig_1(function):
    function.storeConfig()


def test_setupIcons_1(function):
    function.setupIcons()


def test_updateColorSet(function):
    with (
        mock.patch.object(function, "showModelPosition"),
        mock.patch.object(function, "showErrorAscending"),
        mock.patch.object(function, "showErrorDistribution"),
    ):
        function.updateColorSet()


def test_setNameList(function):
    value = ["Test1", "test2", "test3", "test4"]
    function.app.mount.model.nameList = value
    function.setNameList(function.app.mount.model)
    assert function.ui.nameList.count() == 4
    function.app.mount.model.nameList = []


def test_showModelPosition_1(function):
    function.app.mount.model.starList = []
    function.showModelPosition()


def test_showModelPosition_2(function):
    star = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0,
        errorAngle=Angle(degrees=0),
        number=1,
    )
    function.app.mount.model.starList = [star, star, star]
    function.app.mount.model.numberStars = 3
    function.showModelPosition()


def test_showErrorAscending_1(function):
    star = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0,
        errorAngle=Angle(degrees=0),
        number=1,
    )
    function.app.mount.model.starList = [star, star, star]
    function.showErrorAscending()


def test_showErrorAscending_2(function):
    function.app.mount.model.starList = []
    function.showErrorAscending()


def test_showErrorAscending_3(function):
    temp = function.app.mount.obsSite.location
    function.app.mount.obsSite.location = None
    function.app.mount.model.starList = []
    function.showErrorAscending()
    function.app.mount.obsSite.location = temp


def test_showErrorAscending_4(function):
    function.app.mount.model.starList = []
    function.showErrorAscending()


def test_showErrorDistribution_1(function):
    star = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0,
        errorAngle=Angle(degrees=0),
        number=1,
    )
    function.app.mount.model.starList = [star, star, star]
    function.showErrorDistribution()


def test_showErrorDistribution_2(function):
    function.app.mount.model.starList = []
    function.showErrorDistribution()


def test_showErrorDistribution_3(function):
    temp = function.app.mount.obsSite.location
    function.app.mount.obsSite.location = None
    function.app.mount.model.starList = []
    function.showErrorDistribution()
    function.app.mount.obsSite.location = temp


def test_showErrorDistribution_4(function):
    function.app.mount.model.starList = []
    function.showErrorDistribution()


def test_clearRefreshName(function):
    function.app.mount.signals.namesDone.connect(function.clearRefreshName)
    function.clearRefreshName()


def test_refreshName_1(function):
    with mock.patch.object(function.app.mount, "getNames", return_value=True):
        function.refreshName()
        function.clearRefreshName()


def test_refreshName_2(function):
    function.refreshName()


def test_loadName_1(function):
    with mock.patch.object(function.ui.nameList, "currentItem", return_value=None):
        function.loadName()


def test_loadName_2(function):
    class Test:
        @staticmethod
        def text():
            return "test"

    with (
        mock.patch.object(function.ui.nameList, "currentItem", return_value=Test),
        mock.patch.object(function.app.mount.model, "loadName", return_value=True),
    ):
        function.loadName()


def test_loadName_3(function):
    class Test:
        @staticmethod
        def text():
            return "test"

    with (
        mock.patch.object(function.ui.nameList, "currentItem", return_value=Test),
        mock.patch.object(function.app.mount.model, "loadName", return_value=False),
    ):
        function.loadName()


def test_saveName_1(function):
    with mock.patch.object(MWInputDialog, "getText", return_value=("", True)):
        function.saveName()


def test_saveName_2(function):
    with mock.patch.object(MWInputDialog, "getText", return_value=(None, True)):
        function.saveName()


def test_saveName_3(function):
    with mock.patch.object(MWInputDialog, "getText", return_value=("test", False)):
        function.saveName()


def test_saveName_4(function):
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=("test", True)),
        mock.patch.object(function.app.mount.model, "storeName", return_value=False),
    ):
        function.saveName()


def test_saveName_5(function):
    with (
        mock.patch.object(MWInputDialog, "getText", return_value=("test", True)),
        mock.patch.object(function.app.mount.model, "storeName", return_value=True),
    ):
        function.saveName()


def test_deleteName_1(function):
    with mock.patch.object(function.ui.nameList, "currentItem", return_value=None):
        function.deleteName()


def test_deleteName_2(function):
    class Test:
        @staticmethod
        def text():
            return "test"

    with (
        mock.patch.object(function.ui.nameList, "currentItem", return_value=Test),
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=False,
        ),
    ):
        function.deleteName()


def test_deleteName_3(function):
    class Test:
        @staticmethod
        def text():
            return "test"

    with (
        mock.patch.object(function.ui.nameList, "currentItem", return_value=Test),
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=True,
        ),
        mock.patch.object(function.app.mount.model, "deleteName", return_value=True),
        mock.patch.object(function, "refreshName", return_value=True),
    ):
        function.deleteName()


def test_deleteName_4(function):
    class Test:
        @staticmethod
        def text():
            return "test"

    with (
        mock.patch.object(function.ui.nameList, "currentItem", return_value=Test),
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=True,
        ),
        mock.patch.object(function.app.mount.model, "deleteName", return_value=False),
    ):
        function.deleteName()


def test_clearRefreshModel_noFittingModel(function):
    function.app.mount.signals.getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage, "findFittingModel", return_value=(Path(), [])
        ),
        mock.patch.object(Path, "is_file", return_value=False),
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
    sendAnalyse.assert_not_called()


def test_clearRefreshModel_withoutPointsToRemove(function):
    fittedModelPath = Path("tests/work/model/test.model")
    function.app.mount.signals.getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "findFittingModel",
            return_value=(fittedModelPath, []),
        ),
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage, "writeOptimizedModel"
        ) as writeOptimized,
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
    writeOptimized.assert_not_called()
    sendAnalyse.assert_called_once()


def test_clearRefreshModel_withPointsToRemove(function):
    fittedModelPath = Path("tests/work/model/test.model")
    optimizedModelPath = Path("tests/work/model/test-opt.model")
    pointsOut = [1, 2]
    function.app.mount.signals.getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "findFittingModel",
            return_value=(fittedModelPath, pointsOut),
        ),
        mock.patch.object(Path, "is_file", return_value=True),
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "writeOptimizedModel",
            return_value=optimizedModelPath,
        ) as writeOptimized,
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
    writeOptimized.assert_called_once_with(
        fittedModelPath,
        function.app.mwGlob["modelDir"],
        pointsOut,
        function.app.dReg.mount.instance.model,
    )
    assert function.fittedModelPath == optimizedModelPath
    sendAnalyse.assert_called_once()


def test_clearRefreshModel_missingOptimizedFile(function):
    fittedModelPath = Path("tests/work/model/test.model")
    pointsOut = [1]
    function.app.mount.signals.getModelDone.connect(function.clearRefreshModel)
    with (
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "findFittingModel",
            return_value=(fittedModelPath, pointsOut),
        ),
        mock.patch.object(Path, "is_file", side_effect=[True, False]),
        mock.patch.object(
            mw4.gui.mainWaddon.tabModel_Manage,
            "writeOptimizedModel",
            return_value=Path("missing-opt.model"),
        ),
        mock.patch.object(function, "sendAnalyseFileName") as sendAnalyse,
    ):
        function.clearRefreshModel()
    assert function.ui.originalModel.text() == "No fitting model file found"
    sendAnalyse.assert_not_called()


def test_clearModel_1(function):
    with mock.patch(
        "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
        return_value=False,
    ):
        function.clearModel()


def test_clearModel_2(function):
    with (
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=True,
        ),
        mock.patch.object(function.app.mount.model, "clearModel", return_value=False),
    ):
        function.clearModel()


def test_clearModel_3(function):
    with (
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=True,
        ),
        mock.patch.object(function.app.mount.model, "clearModel", return_value=True),
    ):
        function.clearModel()


def test_deleteWorstPoint_1(function):
    star = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0,
        errorAngle=0,
        number=1,
    )
    function.app.mount.model.starList = [star, star, star]
    function.app.mount.model.numberStars = 0
    function.deleteWorstPoint()


def test_deleteWorstPoint_2(function):
    star = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0,
        errorAngle=Angle(degrees=0),
        number=1,
    )
    function.app.mount.model.starList = [star, star, star]
    function.app.mount.model.numberStars = 3
    with (
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=True),
        mock.patch.object(function, "refreshModel"),
    ):
        function.deleteWorstPoint()


def test_deleteWorstPoint_3(function):
    star = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0,
        errorAngle=Angle(degrees=0),
        number=1,
    )
    function.app.mount.model.starList = [star, star, star]
    function.app.mount.model.numberStars = 3
    with (
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=False),
        mock.patch.object(function, "refreshModel"),
    ):
        function.deleteWorstPoint()


def test_runTargetRMS_1(function):
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(True)
    function.ui.optimizeSingle.setChecked(False)
    function.app.mount.signals.getModelDone.connect(function.runTargetRMS)
    function.app.mount.model.errorRMS = 0.1
    function.runTargetRMS()


def test_runTargetRMS_2(function):
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(True)
    function.ui.optimizeSingle.setChecked(False)
    star1 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=5,
        errorAngle=Angle(degrees=90),
        number=1,
    )
    star2 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=4,
        errorAngle=Angle(degrees=90),
        number=2,
    )
    star3 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=3,
        errorAngle=Angle(degrees=90),
        number=3,
    )
    function.app.mount.model.starList = [star1, star2, star3]

    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = 3
    function.runningTargetRMS = True
    function.app.mount.signals.getModelDone.connect(function.runTargetRMS)
    with (
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=False),
        mock.patch.object(function.app.mount, "getModel"),
    ):
        function.runTargetRMS()


def test_runTargetRMS_3(function):
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(True)
    function.ui.optimizeSingle.setChecked(False)
    star1 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=5,
        errorAngle=Angle(degrees=90),
        number=1,
    )
    star2 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=4,
        errorAngle=Angle(degrees=90),
        number=2,
    )
    star3 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=3,
        errorAngle=Angle(degrees=90),
        number=3,
    )
    function.app.mount.model.starList = [star1, star2, star3]

    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = 3
    function.runningTargetRMS = True
    function.app.mount.signals.getModelDone.connect(function.runTargetRMS)
    with (
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=True),
        mock.patch.object(function.app.mount, "getModel"),
    ):
        function.runTargetRMS()


def test_runTargetRMS_4(function):
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(True)
    function.ui.optimizeSingle.setChecked(False)
    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = None
    function.runningTargetRMS = False
    function.app.mount.signals.getModelDone.connect(function.runTargetRMS)
    function.runTargetRMS()


def test_runSingleRMS_1(function):
    function.ui.targetRMS.setValue(1)
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(False)
    function.ui.optimizeSingle.setChecked(True)
    star1 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=0.1,
        errorAngle=Angle(degrees=90),
        number=1,
    )
    function.app.mount.model.starList = [star1]
    function.app.mount.signals.getModelDone.connect(function.runSingleRMS)
    function.app.mount.model.errorRMS = 0.1
    with mock.patch.object(function.app.mount, "getModel"):
        function.runSingleRMS()


def test_runSingleRMS_2(function):
    function.ui.targetRMS.setValue(1)
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(False)
    function.ui.optimizeSingle.setChecked(True)
    star1 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=5,
        errorAngle=Angle(degrees=90),
        number=1,
    )
    star2 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=4,
        errorAngle=Angle(degrees=90),
        number=2,
    )
    star3 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=3,
        errorAngle=Angle(degrees=90),
        number=3,
    )
    function.app.mount.model.starList = [star1, star2, star3]
    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = 3
    function.runningTargetRMS = True
    function.app.mount.signals.getModelDone.connect(function.runSingleRMS)
    with (
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=False),
        mock.patch.object(function.app.mount, "getModel"),
    ):
        function.runSingleRMS()


def test_runSingleRMS_3(function):
    function.ui.targetRMS.setValue(1)
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(False)
    function.ui.optimizeSingle.setChecked(True)
    star1 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=5,
        errorAngle=Angle(degrees=90),
        number=1,
    )
    star2 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=4,
        errorAngle=Angle(degrees=90),
        number=2,
    )
    star3 = ModelStar(
        Star(ra_hours=0, dec_degrees=0),
        errorRMS=3,
        errorAngle=Angle(degrees=90),
        number=3,
    )
    function.app.mount.model.starList = [star1, star2, star3]
    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = 3
    function.runningTargetRMS = True
    function.app.mount.signals.getModelDone.connect(function.runSingleRMS)
    with (
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=True),
        mock.patch.object(function.app.mount, "getModel"),
    ):
        function.runSingleRMS()


def test_runSingleRMS_4(function):
    function.ui.targetRMS.setValue(1)
    function.runningOptimize = True
    function.ui.optimizeOverall.setChecked(False)
    function.ui.optimizeSingle.setChecked(True)
    function.app.mount.model.errorRMS = 100
    function.app.mount.model.numberStars = None
    function.runningTargetRMS = False
    function.app.mount.signals.getModelDone.connect(function.runSingleRMS)
    with mock.patch.object(function, "finishOptimize"):
        function.runSingleRMS()


def test_runOptimize_1(function):
    function.ui.optimizeOverall.setChecked(True)
    function.ui.optimizeSingle.setChecked(False)
    with mock.patch.object(function, "runTargetRMS"):
        function.runOptimize()


def test_runOptimize_2(function):
    function.ui.optimizeOverall.setChecked(False)
    function.ui.optimizeSingle.setChecked(True)
    with mock.patch.object(function, "runSingleRMS"):
        function.runOptimize()


def test_finishOptimize_1(function):
    function.ui.optimizeOverall.setChecked(False)
    function.ui.optimizeSingle.setChecked(True)
    function.app.mount.signals.getModelDone.connect(function.runSingleRMS)
    function.finishOptimize()


def test_finishOptimize_2(function):
    function.ui.optimizeOverall.setChecked(True)
    function.ui.optimizeSingle.setChecked(False)
    function.app.mount.signals.getModelDone.connect(function.runTargetRMS)
    function.finishOptimize()


def test_cancelOptimize_1(function):
    function.cancelOptimize()
    assert not function.runningOptimize


def test_sendAnalyseFile_1(function):
    function.fittedModelPath = Path("test")
    function.sendAnalyseFileName()


def test_sendAnalyseFile_2(function):
    function.fittedModelPath = Path("tests/testData/test.model")
    function.sendAnalyseFileName()


def test_pointClicked_1(function):
    class Event:
        @staticmethod
        def button():
            return Qt.MouseButton.LeftButton

        @staticmethod
        def double():
            return True

    function.pointClicked(None, None, Event())


def test_pointClicked_2(function):
    class Event:
        @staticmethod
        def button():
            return Qt.MouseButton.RightButton

        @staticmethod
        def double():
            return False

    function.pointClicked(None, None, Event())


def test_pointClicked_3(function):
    class Event:
        @staticmethod
        def button():
            return Qt.MouseButton.LeftButton

        @staticmethod
        def double():
            return False

    class Points:
        @staticmethod
        def data():
            return []

    points = [Points()]
    function.pointClicked(None, points, Event())


def test_pointClicked_4(function):
    class Event:
        @staticmethod
        def button():
            return Qt.MouseButton.LeftButton

        @staticmethod
        def double():
            return False

    class Points:
        @staticmethod
        def data():
            return [1, 1]

    points = [Points()]

    function.app.mount.model.starList = []
    a = ModelStar()
    a.alt = 0
    a.az = 0
    a.coord = Star(ra_hours=0, dec_degrees=0)
    a.errorAngle = Angle(degrees=0)
    a.errorRMS = 1
    function.app.mount.model.starList.append(a)
    function.app.mount.model.starList.append(a)

    with mock.patch(
        "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
        return_value=False,
    ):
        function.pointClicked(None, points, Event())


def test_pointClicked_5(function):
    class Event:
        @staticmethod
        def button():
            return Qt.MouseButton.LeftButton

        @staticmethod
        def double():
            return False

    class Points:
        @staticmethod
        def data():
            return [1, 1]

    points = [Points()]
    function.app.mount.model.starList = []
    a = ModelStar()
    a.alt = 0
    a.az = 0
    a.coord = Star(ra_hours=0, dec_degrees=0)
    a.errorAngle = Angle(degrees=0)
    a.errorRMS = 1
    function.app.mount.model.starList.append(a)
    function.app.mount.model.starList.append(a)

    with (
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=True,
        ),
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=False),
    ):
        function.pointClicked(None, points, Event())


def test_pointClicked_6(function):
    class Event:
        @staticmethod
        def button():
            return Qt.MouseButton.LeftButton

        @staticmethod
        def double():
            return False

    class Points:
        @staticmethod
        def data():
            return [1, 1]

    points = [Points()]
    function.app.mount.model.starList = []
    a = ModelStar()
    a.alt = 0
    a.az = 0
    a.coord = Star(ra_hours=0, dec_degrees=0)
    a.errorAngle = Angle(degrees=0)
    a.errorRMS = 1
    function.app.mount.model.starList.append(a)
    function.app.mount.model.starList.append(a)

    with (
        mock.patch(
            "mw4.gui.mainWaddon.tabModel_Manage.MWMessageDialog.question",
            return_value=True,
        ),
        mock.patch.object(function.app.mount.model, "deletePoint", return_value=True),
        mock.patch.object(function, "refreshModel"),
    ):
        function.pointClicked(None, points, Event())
