# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import gc
import numpy as np
import pyqtgraph as pg
import pytest
import shutil
from mw4.gui.extWindows.hemisphere.hemisphereDraw import HemisphereDraw
from mw4.gui.extWindows.hemisphere.hemisphereW import HemisphereWindow
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtWidgets import QApplication
from skyfield.api import Angle, wgs84
from types import SimpleNamespace
from unittest import mock

QUESTION = "mw4.gui.extWindows.hemisphere.hemisphereDraw.MWMessageDialog.question"
OVERLAYS = ["showCelestial", "showTerrain", "showMountLimits", "showIsoModel", "showHorizon"]
SLOTS = [
    "drawPointer",
    "setDomeAzimuth",
    "drawDome",
    "drawTab",
    "setupModel",
    "drawHorizon",
    "enableOperationModeChange",
    "drawAlignmentStars",
    "setOperationMode",
    "mouseMovedHemisphere",
]
APP_SIGNALS = [
    ("dReg.mount.signals.pointDone", (None,), "drawPointer"),
    ("dReg.mount.signals.getModelDone", (None,), "drawTab"),
    ("dReg.dome.signals.azimuth", (100,), "setDomeAzimuth"),
    ("dReg.dome.signals.deviceDisconnected", ("dome",), "drawDome"),
    ("signals.hemisphere.updatePointMarker", (), "setupModel"),
    ("signals.hemisphere.redrawHemisphere", (), "drawTab"),
    ("signals.hemisphere.redrawHorizon", (), "drawHorizon"),
    ("signals.ui.operationRunning", (1,), "enableOperationModeChange"),
    ("timeMgr.update3s", (), "drawAlignmentStars"),
]
UI_SIGNALS = [
    ("showSlewPath.clicked", (), "drawTab"),
    ("showHorizon.clicked", (), "drawTab"),
    ("showAlignStar.clicked", (), "drawTab"),
    ("showMountLimits.clicked", (), "drawTab"),
    ("showCelestial.clicked", (), "drawTab"),
    ("showPolar.clicked", (), "drawTab"),
    ("showTerrain.clicked", (), "drawTab"),
    ("showIsoModel.clicked", (), "drawTab"),
    ("azimuthShift.valueChanged", (1,), "drawTab"),
    ("altitudeShift.valueChanged", (1,), "drawTab"),
    ("terrainAlpha.valueChanged", (0.5,), "drawTab"),
    ("normalModeHem.clicked", (), "setOperationMode"),
    ("editModeHem.clicked", (), "setOperationMode"),
    ("alignmentModeHem.clicked", (), "setOperationMode"),
]


@pytest.fixture(autouse=True, scope="module")
def function(qapp, makeApp):
    shutil.copy("tests/testData/terrain.jpg", "tests/work/config/terrain.jpg")
    func = HemisphereDraw(parentWindow=HemisphereWindow(app=makeApp(), title="Hemisphere"))
    yield func
    QApplication.processEvents()
    gc.collect()
    QApplication.processEvents()


@pytest.fixture(autouse=True)
def prepareFunctionState(function):
    function.ui.normalModeHem.setChecked(True)
    function.ui.operationModeGroup.setEnabled(True)
    function.ui.showAlignStar.setChecked(False)
    function.ui.showSlewPath.setChecked(False)
    function.ui.showPolar.setChecked(False)
    for name in OVERLAYS:
        getattr(function.ui, name).setChecked(False)
    for plotItem in function.ui.hemisphere.p:
        plotItem.clear()
        plotItem.setVisible(True)
        plotItem.getViewBox().setPlotDataItem(None)
    function.modelPointsText = []
    function.alignmentStarsText = []
    function.alignmentStars = pg.ScatterPlotItem()
    function.pointerDome = pg.QtWidgets.QGraphicsRectItem(165, 1, 30, 88)
    function.app.dReg.d["mount"].stat = False
    function.app.dReg.d["dome"].stat = False
    function.app.mount.model.numberStars = 0
    function.app.mount.model.starList = []
    function.app.mount.setting.statusDualAxisTracking = False
    function.app.buildPoint.buildP = []
    function.app.buildPoint.horizonP = []


@pytest.fixture
def hipparcos(function, monkeypatch):
    hip = function.app.hipparcos
    monkeypatch.setattr(hip, "name", ["Alpha", "Beta"])
    monkeypatch.setattr(hip, "alt", [30, 40])
    monkeypatch.setattr(hip, "az", [180, 0])
    return hip


@pytest.fixture
def signals(function):
    with mock.patch.object(function.app.signals, "hemisphere") as hemisphere:
        yield hemisphere


@pytest.fixture
def slotCalls(function, monkeypatch):
    calls = []
    for name in SLOTS:
        monkeypatch.setattr(function, name, lambda *args, slot=name: calls.append((slot, args)))
    return calls


@pytest.fixture
def modelItems(function):
    items = []
    for plotItem in function.ui.hemisphere.p:
        item = pg.PlotDataItem(symbol="o")
        item.nameStr = "model"
        plotItem.addItem(item)
        items.append(item)
    return items


def rgb(color):
    return pg.mkColor(color).getRgb()[:3]


def resolve(root, path):
    for name in path.split("."):
        root = getattr(root, name)
    return root


def findItems(function, name):
    hemisphere = function.ui.hemisphere
    return [hemisphere.findItemByName(plotItem, name) for plotItem in hemisphere.p]


def test_initConfig_connectsSignalsToSlots(function, slotCalls):
    function.initConfig()
    try:
        for root, table in ((function.app, APP_SIGNALS), (function.ui, UI_SIGNALS)):
            for path, args, slot in table:
                slotCalls.clear()
                resolve(root, path).emit(*args)
                assert slot in [name for name, _ in slotCalls], path
        slotCalls.clear()
        pos = QPointF(1, 2)
        function.ui.hemisphere.p[0].scene().sigMouseMoved.emit(pos)
        assert slotCalls == [("mouseMovedHemisphere", (pos,))]
    finally:
        function.closeTab()


def test_closeTab_disconnectsAppSignals(function, slotCalls):
    function.initConfig()
    function.closeTab()
    for path, args, _ in APP_SIGNALS:
        resolve(function.app, path).emit(*args)
    assert slotCalls == []


@pytest.mark.parametrize("stat", [True, False])
def test_setPointerVisibility_followsMountStat(function, stat):
    function.setupPointer()
    pointers = findItems(function, "pointer")
    for pointer in pointers:
        pointer.setVisible(not stat)
    function.app.dReg.d["mount"].stat = stat
    function.setPointerVisibility()
    assert [pointer.isVisible() for pointer in pointers] == [stat, stat]


def test_setPointerVisibility_skipsPlotWithoutPointer(function):
    function.setupPointer()
    pointers = findItems(function, "pointer")
    function.ui.hemisphere.p[0].removeItem(pointers[0])
    function.app.dReg.d["mount"].stat = True
    function.setPointerVisibility()
    assert pointers[1].isVisible()
    assert not pointers[0].isVisible()


def test_mouseMovedHemisphere_forwardsPositionWithViewBox(function):
    pos = QPointF(1, 1)
    with mock.patch.object(function.parentWindow, "mouseMoved") as mouseMoved:
        function.mouseMovedHemisphere(pos)
    mouseMoved.assert_called_once_with(function.ui.hemisphere.p[0].getViewBox(), pos)


@pytest.mark.parametrize("status, isNormal, isEnabled", [(1, True, False), (0, False, True)])
def test_enableOperationModeChange_locksNormalModeWhileRunning(
    function, status, isNormal, isEnabled
):
    function.ui.editModeHem.setChecked(True)
    function.ui.operationModeGroup.setEnabled(not isEnabled)
    function.enableOperationModeChange(status)
    assert function.ui.normalModeHem.isChecked() == isNormal
    assert function.ui.editModeHem.isChecked() != isNormal
    assert function.ui.operationModeGroup.isEnabled() == isEnabled


@pytest.mark.parametrize(
    "mode, numberDraws, showStars, points",
    [
        ("normalModeHem", 0, False, [[10, 20, 0]]),
        ("editModeHem", 1, False, [[10, 20, 0]]),
        ("alignmentModeHem", 0, True, []),
    ],
)
def test_setOperationMode_preparesSelectedMode(
    function, signals, mode, numberDraws, showStars, points
):
    function.app.buildPoint.buildP = [[10, 20, 0]]
    getattr(function.ui, mode).setChecked(True)
    with (
        mock.patch.object(function, "drawModelPoints") as drawModelPoints,
        mock.patch.object(function, "setupModel") as setupModel,
    ):
        function.setOperationMode()
    assert drawModelPoints.call_count == numberDraws
    assert setupModel.call_count == (1 if mode == "normalModeHem" else 0)
    assert function.ui.showAlignStar.isChecked() == showStars
    assert function.app.buildPoint.buildP == points
    signals.redrawHemisphere.emit.assert_called_once_with()


def test_prepareView_clearsPlotsAndConnectsDoubleClick(function):
    oldItems = [pg.ScatterPlotItem(), pg.ScatterPlotItem()]
    for plotItem, item in zip(function.ui.hemisphere.p, oldItems, strict=True):
        plotItem.addItem(item)
    function.modelPointsText = [pg.TextItem()]
    function.alignmentStarsText = [pg.TextItem()]
    function.ui.hemisphere.p[0].getViewBox().callbackMDC = None
    function.prepareView()
    for plotItem, item in zip(function.ui.hemisphere.p, oldItems, strict=True):
        assert item not in plotItem.items
    assert function.modelPointsText == []
    assert function.alignmentStarsText == []
    assert function.ui.hemisphere.p[0].getViewBox().callbackMDC == function.mouseDoubleClick


def test_drawCelestialEquator_addsNothingWithoutData(function):
    with mock.patch.object(function.app.buildPoint, "generateCelestialEquator", return_value=[]):
        function.drawCelestialEquator()
    assert [plotItem.items for plotItem in function.ui.hemisphere.p] == [[], []]


def test_drawCelestialEquator_addsPointsInBothProjections(function):
    points = [(30, 90), (60, 180)]
    with mock.patch.object(
        function.app.buildPoint, "generateCelestialEquator", return_value=points
    ):
        function.drawCelestialEquator()
    (flat,), (polar,) = (plotItem.items for plotItem in function.ui.hemisphere.p)
    np.testing.assert_allclose(flat.getData(), [[90, 180], [30, 60]])
    np.testing.assert_allclose(polar.getData(), [[60, 0], [0, -30]], atol=1e-9)


def test_drawHorizon_drawsHorizonInBothProjections(function):
    function.app.buildPoint.horizonP = [[10, 0], [20, 360]]
    with mock.patch.object(function.ui.hemisphere, "drawHorizon") as drawHorizon:
        function.drawHorizon()
    p0, p1 = function.ui.hemisphere.p
    assert drawHorizon.call_args_list == [
        mock.call([[10, 0], [20, 360]], plotItem=p0),
        mock.call([[10, 0], [20, 360]], plotItem=p1, polar=True),
    ]


def test_setupAlignmentStars_addsMarkerAndTextPerStar(function, hipparcos):
    function.alignmentStarsText = [pg.TextItem()]
    function.setupAlignmentStars()
    items = function.ui.hemisphere.p[0].items
    assert len(function.alignmentStarsText) == 2
    assert items == [function.alignmentStars, *function.alignmentStarsText]
    assert function.alignmentStars.opts["symbol"] == "star"
    assert function.alignmentStars.zValue() == 30


@pytest.mark.parametrize(
    "latitude, alt, az, expected",
    [
        (45, 30, 180, 1),
        (45, 40, 180, 0.845),
        (45, 0, 0, 0),
        (45, 40, 10, 0),
        (45, 80, 180, 0),
        (-45, 30, 0, 1),
        (-45, 40, 10, 0.787),
        (-45, 40, 350, 0.787),
        (-45, 40, 180, 0),
    ],
)
def test_calculateRelevance_prefersMeridianOppositeToPole(
    function, monkeypatch, latitude, alt, az, expected
):
    location = wgs84.latlon(longitude_degrees=0, latitude_degrees=latitude)
    monkeypatch.setattr(function.app.mount.obsSite, "location", location)
    assert function.calculateRelevance(alt, az) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "relevance, color, size", [(0, "M_RED", 8), (0.6, "M_YELLOW", 11), (1, "M_GREEN", 13)]
)
def test_selectFontParam_scalesColorAndSize(function, relevance, color, size):
    fontColor, fontSize = function.selectFontParam(relevance)
    assert rgb(fontColor) == rgb(getattr(function, color))
    assert fontSize == size


def test_drawAlignmentStars_doesNothingWhenHidden(function, hipparcos):
    function.setupAlignmentStars()
    with mock.patch.object(hipparcos, "calculateAlignStarPositionsAltAz") as calculate:
        function.drawAlignmentStars()
    calculate.assert_not_called()
    assert len(function.alignmentStars.points()) == 0
    assert [text.toPlainText() for text in function.alignmentStarsText] == ["", ""]


@pytest.mark.parametrize(
    "mode, color, size, fontColors, fontSizes",
    [
        ("normalModeHem", "M_YELLOW1", 6, ["M_TER1", "M_TER1"], [8, 8]),
        ("alignmentModeHem", "M_YELLOW", 10, ["M_GREEN", "M_RED"], [13, 8]),
    ],
)
def test_drawAlignmentStars_stylesStarsByMode(
    function, hipparcos, mode, color, size, fontColors, fontSizes
):
    getattr(function.ui, mode).setChecked(True)
    function.ui.showAlignStar.setChecked(True)
    function.setupAlignmentStars()
    with mock.patch.object(hipparcos, "calculateAlignStarPositionsAltAz") as calculate:
        function.drawAlignmentStars()
    calculate.assert_called_once_with()
    np.testing.assert_allclose(function.alignmentStars.getData(), [[180, 0], [30, 40]])
    for spot in function.alignmentStars.points():
        assert rgb(spot.pen().color()) == rgb(getattr(function, color))
        assert rgb(spot.brush().color()) == rgb(getattr(function, color))
        assert spot.size() == size
    texts = function.alignmentStarsText
    basePointSize = function.window().font().pointSize()
    assert [text.toPlainText() for text in texts] == ["Alpha", "Beta"]
    assert [text.pos() for text in texts] == [QPointF(180, 30), QPointF(0, 40)]
    assert [text.zValue() for text in texts] == [30, 30]
    assert [rgb(text.color) for text in texts] == [rgb(getattr(function, c)) for c in fontColors]
    assert [text.textItem.font().pointSize() for text in texts] == [
        int(basePointSize * fontSize / 9) for fontSize in fontSizes
    ]


@pytest.mark.parametrize(
    "mode, colors",
    [
        ("normalModeHem", ["M_TER", "M_RED", "M_GREEN"]),
        ("editModeHem", ["M_PINK", "M_PINK", "M_PINK"]),
    ],
)
def test_setModelPointsAppearanceInPlot_stylesPointsByStatus(function, mode, colors):
    getattr(function.ui, mode).setChecked(True)
    item = pg.PlotDataItem(x=[1, 2, 3], y=[1, 2, 3], symbol="s")
    function.setModelPointsAppearanceInPlot(item, [0, 1, 2])
    spots = item.scatter.points()
    expected = [rgb(getattr(function, color)) for color in colors]
    assert [spot.symbol() for spot in spots] == ["o", "x", "d"]
    assert [rgb(spot.pen().color()) for spot in spots] == expected
    assert [rgb(spot.brush().color()) for spot in spots] == expected


def test_drawModelPoints_doesNothingWithoutPoints(function, modelItems):
    with mock.patch.object(function, "setModelPointsAppearanceInPlot") as setAppearance:
        function.drawModelPoints()
    setAppearance.assert_not_called()


def test_drawModelPoints_emptyPointsFindsNoModelItems(function):
    function.app.buildPoint.buildP = []
    with mock.patch.object(function.ui.hemisphere, "findItemByName", return_value=None):
        function.drawModelPoints()


def test_drawModelPoints_skipsPlotsWithoutModelItem(function):
    function.app.buildPoint.buildP = [[10, 20, 1], [30, 40, 2]]
    with mock.patch.object(function, "setModelPointsAppearanceInPlot") as setAppearance:
        function.drawModelPoints()
    setAppearance.assert_not_called()


def test_drawModelPoints_setsDataInBothProjections(function, modelItems):
    function.app.buildPoint.buildP = [[30, 90, 0], [60, 180, 1]]
    function.drawModelPoints()
    flat, polar = modelItems
    np.testing.assert_allclose(flat.getData(), [[90, 180], [30, 60]])
    np.testing.assert_allclose(polar.getData(), [[60, 0], [0, -30]], atol=1e-9)
    for item in modelItems:
        assert [spot.symbol() for spot in item.scatter.points()] == ["o", "x"]


def test_drawModelText_addsNothingWithoutPoints(function):
    function.drawModelText()
    assert function.modelPointsText == []
    assert function.ui.hemisphere.p[0].items == []


@pytest.mark.parametrize(
    "mode, colors, fontFactor",
    [
        ("normalModeHem", ["M_TER", "M_RED", "M_GREEN"], 0.85),
        ("editModeHem", ["M_PINK", "M_PINK", "M_PINK"], 1),
    ],
)
def test_drawModelText_replacesNumbersOfPoints(function, mode, colors, fontFactor):
    getattr(function.ui, mode).setChecked(True)
    plotItem = function.ui.hemisphere.p[0]
    oldText = pg.TextItem()
    plotItem.addItem(oldText)
    function.modelPointsText = [oldText]
    function.app.buildPoint.buildP = [[10, 20, 0], [30, 40, 1], [50, 60, 2]]
    function.drawModelText()
    texts = function.modelPointsText
    fontSize = int(function.window().font().pointSize() * fontFactor)
    assert plotItem.items == texts
    assert [text.toPlainText() for text in texts] == ["00", "01", "02"]
    assert [text.pos() for text in texts] == [QPointF(20, 10), QPointF(40, 30), QPointF(60, 50)]
    assert [rgb(text.color) for text in texts] == [rgb(getattr(function, c)) for c in colors]
    assert [text.textItem.font().pointSize() for text in texts] == [fontSize] * 3
    assert [text.zValue() for text in texts] == [40] * 3


def test_updateDataBuildPoints_storesPointsAndRedraws(function, signals):
    with (
        mock.patch.object(function, "drawModelPoints") as drawModelPoints,
        mock.patch.object(function, "drawModelText") as drawModelText,
    ):
        function.updateDataBuildPoints(x=[10, 20], y=[30, 40])
    assert function.app.buildPoint.buildP == [[30, 10, 0], [40, 20, 0]]
    drawModelPoints.assert_called_once_with()
    drawModelText.assert_called_once_with()
    signals.buildPointsChanged.emit.assert_called_once_with()


def test_drawModelText_clearsTextWhenBuildPointsAreEmpty(function):
    function.app.buildPoint.buildP = []
    function.modelPointsText = [pg.TextItem("old")]
    function.ui.hemisphere.p[0].addItem(function.modelPointsText[0])
    function.drawModelText()
    assert function.modelPointsText == []


@pytest.mark.parametrize("showSlewPath", [True, False])
@pytest.mark.parametrize(
    "mode, brush, pen, size",
    [("normalModeHem", "M_TER", "M_TER1", 8), ("editModeHem", "M_PINK", "M_PINK1", 10)],
)
def test_setupModel_addsStyledModelItems(function, showSlewPath, mode, brush, pen, size):
    getattr(function.ui, mode).setChecked(True)
    function.ui.showSlewPath.setChecked(showSlewPath)
    with (
        mock.patch.object(function, "drawModelPoints") as drawModelPoints,
        mock.patch.object(function, "drawModelText") as drawModelText,
    ):
        function.setupModel()
    for item in findItems(function, "model"):
        assert rgb(item.opts["symbolBrush"].color()) == rgb(getattr(function, brush))
        assert rgb(item.opts["symbolPen"].color()) == rgb(getattr(function, pen))
        assert item.opts["symbolSize"] == size
        assert item.zValue() == 40
        if showSlewPath:
            assert item.opts["pen"].style() == Qt.PenStyle.DashLine
            assert rgb(item.opts["pen"].color()) == rgb(function.M_TER)
        else:
            assert item.opts["pen"] is None
    drawModelPoints.assert_called_once_with()
    drawModelText.assert_called_once_with()


def test_setupModel_makesPointsEditableInEditMode(function):
    function.ui.editModeHem.setChecked(True)
    viewBox = function.ui.hemisphere.p[0].getViewBox()
    viewBox.updateData = None
    function.setupModel()
    assert viewBox.plotDataItem is findItems(function, "model")[0]
    assert viewBox.updateData == function.updateDataBuildPoints


def test_setupModel_stopsEditingInNormalMode(function):
    viewBox = function.ui.hemisphere.p[0].getViewBox()
    viewBox.setPlotDataItem(pg.PlotDataItem())
    function.setupModel()
    assert viewBox.plotDataItem is None


def test_setupPointer_addsHiddenPointerToBothPlots(function):
    function.setupPointer()
    for pointer in findItems(function, "pointer"):
        assert not pointer.isVisible()
        assert pointer.zValue() == 60
        assert pointer.opts["size"] == 40
        assert rgb(pointer.opts["pen"].color()) == rgb(function.M_PINK)
        np.testing.assert_allclose(pointer.getData(), [[0], [0]])


def test_drawPointer_movesAndShowsPointers(function, monkeypatch):
    monkeypatch.setattr(function.app.mount.obsSite, "Az", Angle(degrees=90))
    monkeypatch.setattr(function.app.mount.obsSite, "Alt", Angle(degrees=30))
    function.setupPointer()
    function.drawPointer()
    flat, polar = findItems(function, "pointer")
    assert flat.isVisible()
    assert polar.isVisible()
    np.testing.assert_allclose(flat.getData(), [[90], [30]])
    np.testing.assert_allclose(polar.getData(), [[60], [0]], atol=1e-9)


def test_drawPointer_doesNothingWithoutPointers(function):
    with mock.patch.object(function.ui.hemisphere, "toPolar") as toPolar:
        function.drawPointer()
    toPolar.assert_not_called()


def test_setupDome_addsHiddenDomeSlit(function):
    function.pointerDome = pg.QtWidgets.QGraphicsRectItem()
    function.setupDome()
    assert function.ui.hemisphere.p[0].items == [function.pointerDome]
    assert function.pointerDome.rect() == QRectF(165, 1, 30, 88)
    assert rgb(function.pointerDome.brush().color()) == rgb(function.M_SEC)
    assert rgb(function.pointerDome.pen().color()) == rgb(function.M_SEC)
    assert not function.pointerDome.isVisible()


def test_setDomeAzimuth_centersAndShowsDomeSlit(function):
    function.pointerDome.setVisible(False)
    function.setDomeAzimuth(100)
    assert function.pointerDome.rect() == QRectF(85, 1, 30, 88)
    assert function.pointerDome.isVisible()


@pytest.mark.parametrize("stat, visible", [(True, True), (False, False), (None, False)])
def test_drawDome_followsDomeStat(function, stat, visible):
    function.pointerDome.setVisible(not visible)
    function.app.dReg.d["dome"].stat = stat
    function.drawDome()
    assert function.pointerDome.isVisible() == visible


def test_drawModelIsoCurve_doesNothingWithoutStars(function):
    with mock.patch.object(function.ui.hemisphere, "addIsoItemHorizon") as addIsoItem:
        function.drawModelIsoCurve()
    addIsoItem.assert_not_called()


def test_drawModelIsoCurve_plotsErrorOverPosition(function):
    function.app.mount.model.starList = [
        SimpleNamespace(alt=Angle(degrees=10), az=Angle(degrees=20), errorRMS=5),
        SimpleNamespace(alt=Angle(degrees=30), az=Angle(degrees=40), errorRMS=6),
    ]
    with mock.patch.object(function.ui.hemisphere, "addIsoItemHorizon") as addIsoItem:
        function.drawModelIsoCurve()
    addIsoItem.assert_called_once()
    np.testing.assert_allclose(addIsoItem.call_args.args, [[20, 40], [10, 30], [5, 6]])


@pytest.mark.parametrize("isConfirmed", [True, False])
def test_slewDirect_slewsOnlyAfterConfirmation(function, isConfirmed):
    with (
        mock.patch(QUESTION, return_value=isConfirmed) as question,
        mock.patch.object(function.slewInterface, "slewTargetAltAz") as slew,
    ):
        function.slewDirect(QPointF(100.6, 45.2))
    question.assert_called_once_with(function.parentWindow, "Slewing mount", mock.ANY)
    assert "Altitude: 45.0°" in question.call_args.args[2]
    assert "Azimuth: 101.0°" in question.call_args.args[2]
    targets = [[angle.degrees for angle in call.args] for call in slew.call_args_list]
    assert targets == ([[45, 101]] if isConfirmed else [])


@pytest.fixture
def slewStarMocks(function, hipparcos):
    spot = SimpleNamespace(index=lambda: 1)
    with (
        mock.patch.object(function.alignmentStars, "pointsAt", return_value=[spot]) as pointsAt,
        mock.patch.object(hipparcos, "getAlignStarRaDecFromName", return_value=(5, 20)) as getRaDec,
        mock.patch(QUESTION, return_value=0) as question,
        mock.patch.object(function.slewInterface, "slewTargetRaDec") as slew,
        mock.patch.object(function, "msg") as msg,
    ):
        yield SimpleNamespace(
            pointsAt=pointsAt, getRaDec=getRaDec, question=question, slew=slew, msg=msg
        )


def test_slewStar_doesNothingWithoutStarAtPosition(function, slewStarMocks):
    slewStarMocks.pointsAt.return_value = []
    function.slewStar(QPointF(1, 2))
    slewStarMocks.pointsAt.assert_called_once_with(QPointF(1, 2))
    slewStarMocks.question.assert_not_called()
    slewStarMocks.slew.assert_not_called()


@pytest.mark.parametrize("coordinates", [(None, None), (None, 20), (5, None)])
def test_slewStar_doesNothingForUnknownStar(function, slewStarMocks, coordinates):
    slewStarMocks.getRaDec.return_value = coordinates
    function.slewStar(QPointF(1, 1))
    slewStarMocks.getRaDec.assert_called_once_with("Beta")
    slewStarMocks.question.assert_not_called()
    slewStarMocks.slew.assert_not_called()


@pytest.mark.parametrize("isDualAxisTracking", [True, False])
def test_slewStar_warnsOnlyIfDualAxisTrackingIsOn(function, slewStarMocks, isDualAxisTracking):
    function.app.mount.setting.statusDualAxisTracking = isDualAxisTracking
    function.slewStar(QPointF(1, 1))
    slewStarMocks.question.assert_called_once_with(
        function.parentWindow,
        "Slewing mount",
        mock.ANY,
        ["Cancel", "Ortho Align", "Polar Align"],
    )
    text = slewStarMocks.question.call_args.args[2]
    assert "Beta." in text
    assert ("Dual Axis Tracking is actually enabled!" in text) == isDualAxisTracking


@pytest.mark.parametrize("reply", [0, -1])
def test_slewStar_doesNotSlewIfCancelled(function, slewStarMocks, reply):
    slewStarMocks.question.return_value = reply
    function.slewStar(QPointF(1, 1))
    slewStarMocks.question.assert_called_once()
    slewStarMocks.msg.emit.assert_not_called()
    slewStarMocks.slew.assert_not_called()


@pytest.mark.parametrize("reply, alignType", [(1, "ortho"), (2, "polar")])
def test_slewStar_slewsWithSelectedAlignType(function, slewStarMocks, reply, alignType):
    slewStarMocks.question.return_value = reply
    function.slewStar(QPointF(1, 1))
    slewStarMocks.msg.emit.assert_called_once_with(
        1, "Hemisphere", "Align", f"Align [{alignType}] to [Beta]"
    )
    slewStarMocks.slew.assert_called_once_with(mock.ANY, mock.ANY, slewType=alignType, epoch="JNow")
    ra, dec = slewStarMocks.slew.call_args.args
    assert ra.hours == pytest.approx(5)
    assert dec.degrees == pytest.approx(20)


@pytest.mark.parametrize(
    "mode, expected",
    [("alignmentModeHem", "slewStar"), ("normalModeHem", "slewDirect"), ("editModeHem", None)],
)
def test_mouseDoubleClick_slewsDependingOnMode(function, mode, expected):
    getattr(function.ui, mode).setChecked(True)
    pos = QPointF(1, 1)
    with (
        mock.patch.object(function, "slewStar") as slewStar,
        mock.patch.object(function, "slewDirect") as slewDirect,
    ):
        function.mouseDoubleClick(None, pos)
    assert slewStar.call_args_list == ([mock.call(pos)] if expected == "slewStar" else [])
    assert slewDirect.call_args_list == ([mock.call(pos)] if expected == "slewDirect" else [])


@pytest.mark.parametrize("numberStars, hasModel", [(5, True), (0, False), (None, False)])
@pytest.mark.parametrize("stat", [True, False])
def test_drawTab_enablesControlsByMountState(function, numberStars, hasModel, stat):
    for widget in (function.ui.alignmentModeHem, function.ui.showIsoModel):
        widget.setEnabled(not hasModel)
    function.ui.showMountLimits.setEnabled(not stat)
    function.app.mount.model.numberStars = numberStars
    function.app.dReg.d["mount"].stat = stat
    function.drawTab()
    assert function.ui.alignmentModeHem.isEnabled() == hasModel
    assert function.ui.showIsoModel.isEnabled() == hasModel
    assert function.ui.showMountLimits.isEnabled() == stat


@pytest.mark.parametrize(
    "checked, expected",
    [
        (None, set()),
        ("showCelestial", {"drawCelestialEquator"}),
        ("showTerrain", {"drawTerrainImage"}),
        ("showMountLimits", {"drawMeridianLimits", "drawHorizonLimits"}),
        ("showIsoModel", {"drawModelIsoCurve"}),
        ("showHorizon", {"drawHorizon"}),
    ],
)
def test_drawTab_drawsOnlySelectedOverlay(function, checked, expected):
    if checked:
        getattr(function.ui, checked).setChecked(True)
    plotItem = function.ui.hemisphere.p[0]
    ownMethods = ("drawCelestialEquator", "drawModelIsoCurve", "drawHorizon")
    windowMethods = ("drawTerrainImage", "drawMeridianLimits", "drawHorizonLimits")
    with (
        mock.patch.multiple(function, **dict.fromkeys(ownMethods, mock.DEFAULT)) as own,
        mock.patch.multiple(
            function.parentWindow, **dict.fromkeys(windowMethods, mock.DEFAULT)
        ) as window,
    ):
        function.drawTab()
    for name, method in own.items():
        assert method.call_args_list == ([mock.call()] if name in expected else [])
    for name, method in window.items():
        assert method.call_args_list == ([mock.call(plotItem)] if name in expected else [])


def test_drawTab_rebuildsPlotItems(function, hipparcos):
    oldItem = pg.ScatterPlotItem()
    function.ui.hemisphere.p[0].addItem(oldItem)
    function.ui.showAlignStar.setChecked(True)
    function.app.buildPoint.buildP = [[30, 90, 0]]
    viewBox = function.ui.hemisphere.p[1].getViewBox()
    with mock.patch.object(viewBox, "rightMouseRange") as rightMouseRange:
        function.drawTab()
    items = function.ui.hemisphere.p[0].items
    assert oldItem not in items
    assert function.alignmentStars in items
    assert function.pointerDome in items
    assert None not in findItems(function, "pointer")
    assert [text.toPlainText() for text in function.alignmentStarsText] == ["Alpha", "Beta"]
    np.testing.assert_allclose(findItems(function, "model")[0].getData(), [[90], [30]])
    rightMouseRange.assert_called_once_with()
