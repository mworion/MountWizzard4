import pytest
import shutil
from mw4.gui.mainWaddon.astroObjects import AstroObjects
from pathlib import Path
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
)
from unittest import mock


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    class TestUI:
        isOnline = QCheckBox()
        ageDatabases = QSpinBox()

    class Test:
        app = makeApp()
        ui = TestUI()

        @staticmethod
        def x():
            return 0

        @staticmethod
        def y():
            return 0

        @staticmethod
        def height():
            return 0

        @staticmethod
        def width():
            return 0

    def processSource():
        pass

    satSourceURLs = {
        "100 brightest": {
            "url": "http://www.celestrak.org/NORAD/elements/gp.php?GROUP=visual&FORMAT=tle",
            "file": "visual.txt",
            "unzip": False,
        },
        "": {
            "url": "",
            "file": "",
            "unzip": True,
        },
    }

    parent = Test()
    shutil.copyfile("tests/testData/visual.txt", "tests/work/data/visual.txt")

    with (
        mock.patch("mw4.gui.mainWaddon.astroObjects.DownloadPopup"),
        mock.patch("mw4.gui.mainWaddon.astroObjects.UploadPopup"),
    ):
        function = AstroObjects(
            window=parent,
            objectText="test",
            sourceUrls=satSourceURLs,
            uiObjectList=QTableWidget(),
            uiSourceList=QComboBox(),
            uiSourceGroup=QGroupBox(),
            processSource=processSource,
        )
        function.window.app = makeApp()
        function.window.threadPool = QThreadPool()
        yield function


@pytest.fixture(autouse=True)
def resetAstroObjects(function):
    function.objectText = "test"
    function.objects = {}
    function.app.isOnline = False
    function.window.ui.isOnline.setChecked(False)
    function.uiObjectList = QTableWidget()
    function.buildSourceListDropdown()


def test_initConnectsSourceUpdateToTimer(qapp, makeApp):
    class TestUI:
        isOnline = QCheckBox()
        ageDatabases = QSpinBox()

    class Test:
        app = makeApp()
        ui = TestUI()

    def processSource():
        pass

    sourceUrls = {
        "100 brightest": {
            "url": "http://www.celestrak.org/NORAD/elements/gp.php?GROUP=visual&FORMAT=tle",
            "file": "visual.txt",
            "unzip": False,
        },
    }

    parent = Test()
    with (
        mock.patch("mw4.gui.mainWaddon.astroObjects.DownloadPopup"),
        mock.patch("mw4.gui.mainWaddon.astroObjects.UploadPopup"),
        mock.patch.object(AstroObjects, "setupSourceUpdate") as mockSetup,
    ):
        AstroObjects(
            window=parent,
            objectText="test",
            sourceUrls=sourceUrls,
            uiObjectList=QTableWidget(),
            uiSourceList=QComboBox(),
            uiSourceGroup=QGroupBox(),
            processSource=processSource,
        )
        parent.app.timeMgr.start1s.emit()
        mockSetup.assert_called_once()


def test_buildSourceListDropdownPopulatesChoices(function):
    with mock.patch.object(function, "loadSourceUrl"):
        function.buildSourceListDropdown()
        assert function.uiSourceList.count() == 3
        assert [function.uiSourceList.itemText(i) for i in range(3)] == [
            "Please select",
            "100 brightest",
            "",
        ]


def test_setupSourceUpdateLoadsAndConnectsDropdown(function):
    mockList = mock.MagicMock()
    originalList = function.uiSourceList
    function.uiSourceList = mockList
    try:
        with mock.patch.object(function, "loadSourceUrl") as mockLoad:
            function.app.signals.system.databaseAgeChanged.emit()
            mockLoad.assert_not_called()
            function.setupSourceUpdate()
            mockLoad.assert_called_once()
            mockList.activated.connect.assert_called_once_with(mockLoad)
            try:
                function.app.signals.system.databaseAgeChanged.emit()
                assert mockLoad.call_count == 2
            finally:
                function.app.signals.system.databaseAgeChanged.disconnect(mockLoad)
    finally:
        function.uiSourceList = originalList


@pytest.mark.parametrize(
    ("age", "expectedTitle"),
    [(0, "test data - age: 0.0d"), (3.25, "test data - age: 3.2d")],
)
def test_setAgeUpdatesSourceGroup(function, age, expectedTitle):
    function.setAge(age)
    assert function.uiSourceGroup.title() == expectedTitle


def test_runnerProcessSourceProcessesAndEmitsLoaded(function):
    with mock.patch.object(function, "processSource") as mockProcess:
        dataLoaded = mock.MagicMock()
        function.signals.dataLoaded.connect(dataLoaded)
        function.runnerProcessSource()
        mockProcess.assert_called_once()
        dataLoaded.assert_called_once()


def test_procSourceDataStartsWorkerAndMarksInvalid(function):
    function.dataValid = True
    with mock.patch.object(function.threadPool, "start"):
        function.procSourceData()
        assert function.dataValid is False
        assert function.workerSource is not None
        function.workerSource.release()


@pytest.mark.parametrize(("downloaded", "expectedCalls"), [(True, 1), (False, 0)])
def test_runDownloadPopupProcessesOnlySuccessfulDownloads(function, downloaded, expectedCalls):
    with (
        mock.patch(
            "mw4.gui.mainWaddon.astroObjects.DownloadPopup.download",
            return_value=downloaded,
        ),
        mock.patch.object(function, "procSourceData") as mockProc,
    ):
        function.runDownloadPopup("http://test.url", False, "test", "test.txt")
        assert mockProc.call_count == expectedCalls


@pytest.mark.parametrize(
    ("exists", "daysOld", "expected"),
    [(False, None, False), (True, 1, True), (True, 5, False)],
)
def test_checkFileAgeOKUsesFileAndConfiguredAge(function, exists, daysOld, expected):
    function.app.config["SettingUpdate"] = {"ageDatabases": 3}
    with (
        mock.patch.object(Path, "is_file", return_value=exists),
        mock.patch.object(function.loader, "days_old", return_value=daysOld),
    ):
        assert function.checkFileAgeOK(Path()) is expected


@pytest.mark.parametrize(
    ("entry", "ageOK", "online", "downloadCalls", "processCalls"),
    [
        ("Please select", False, False, 0, 0),
        ("100 brightest", True, False, 0, 1),
        ("100 brightest", False, False, 0, 0),
        ("100 brightest", False, True, 1, 0),
    ],
)
def test_loadSourceUrlHonorsSelectionAgeAndOnlineState(
    function,
    entry,
    ageOK,
    online,
    downloadCalls,
    processCalls,
):
    function.uiSourceList.clear()
    function.uiSourceList.addItem(entry)
    function.app.isOnline = online
    function.window.ui.isOnline.setChecked(online)

    with (
        mock.patch.object(function, "checkFileAgeOK", return_value=ageOK),
        mock.patch.object(function, "procSourceData") as mockProc,
        mock.patch.object(function, "runDownloadPopup") as mockDownload,
    ):
        function.loadSourceUrl()
        assert mockProc.call_count == processCalls
        assert mockDownload.call_count == downloadCalls


@pytest.mark.parametrize(("uploaded", "expectedMessage"), [(True, "Successful"), (False, "Failed")])
def test_runUploadPopupReportsUploadResult(function, uploaded, expectedMessage):
    emitted = mock.MagicMock()
    function.msg.connect(emitted)
    with (
        mock.patch(
            "mw4.gui.mainWaddon.astroObjects.UploadPopup.upload",
            return_value=uploaded,
        ),
    ):
        function.runUploadPopup("http://localhost:3492")
        emitted.assert_called_once()
        assert emitted.call_args.args == (
            1 if uploaded else 2,
            "Test",
            "Mount upload",
            expectedMessage,
        )


def test_progObjectsStopsWhenExportListIsEmpty(function):
    emitted = mock.MagicMock()
    function.msg.connect(emitted)
    function.progObjects([])
    emitted.assert_called_once()
    assert emitted.call_args.args == (
        2,
        "Test",
        "Data export",
        "No data to export - stopping",
    )


def test_progObjectsWritesSelectedObjectsAndUploads(function):
    function.app.mount.host = ("localhost", 3492)
    function.objectText = "comet"

    def writeComet(objects, dataFilePath=""):
        return True

    function.dbProcFuncs["comet"] = writeComet
    with mock.patch.object(function, "runUploadPopup") as mockUpload:
        function.progObjects(["test"])
        mockUpload.assert_called_once_with(function.app.dReg.mount.instance.config.hostAddress)


def test_progGUIUsesSourceAndActionText(function):
    function.uiSourceList.clear()
    function.uiSourceList.addItem("100 brightest")
    emitted = mock.MagicMock()
    function.msg.connect(emitted)
    function.progGUI("Selected")
    emitted.assert_called_once()
    assert emitted.call_args.args == (
        1,
        "Test",
        "Mount upload",
        "[Selected] from [100 brightest]",
    )


@pytest.mark.parametrize(
    ("column", "expectedObjects"),
    [(0, []), (1, ["test data"])],
)
def test_progSelectedExportsOnlyNameColumn(function, column, expectedObjects):
    function.objects = {"test": "test data"}

    class TestItem:
        def column(self):
            return column

        def text(self):
            return "test"

    with (
        mock.patch.object(function, "progGUI"),
        mock.patch.object(function, "progObjects") as mockProg,
        mock.patch.object(function.uiObjectList, "selectedItems", return_value=[TestItem()]),
    ):
        function.progSelected()
        mockProg.assert_called_once_with(expectedObjects)


@pytest.mark.parametrize(("hidden", "expectedObjects"), [(True, []), (False, ["test data"])])
def test_progFilteredExportsOnlyVisibleRows(function, hidden, expectedObjects):
    function.objects = {"test": "test data"}
    function.uiObjectList = QTableWidget()
    function.uiObjectList.setColumnCount(2)
    function.uiObjectList.insertRow(0)
    function.uiObjectList.setItem(0, 1, QTableWidgetItem("test"))
    function.uiObjectList.setRowHidden(0, hidden)

    with (
        mock.patch.object(function, "progGUI") as mockGUI,
        mock.patch.object(function, "progObjects") as mockProg,
    ):
        function.progFiltered()
        mockGUI.assert_called_once_with("Filtered")
        mockProg.assert_called_once_with(expectedObjects)


def test_progFullExportsAllObjects(function):
    function.objects = {"test": "test data", "other": "other data"}
    with (
        mock.patch.object(function, "progGUI") as mockGUI,
        mock.patch.object(function, "progObjects") as mockProg,
    ):
        function.progFull()
        mockGUI.assert_called_once_with("All")
        mockProg.assert_called_once_with(["test data", "other data"])
