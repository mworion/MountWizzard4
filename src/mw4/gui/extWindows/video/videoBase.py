# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import cv2
import qimage2ndarray
from mw4.base.appProtocol import AppProtocol
from mw4.base.tpool import Worker, startWorker
from mw4.gui.utilities.nativeQt.qtInputDialog import MWInputDialog
from mw4.gui.utilities.qtHelpers import changeStyleDynamic
from mw4.gui.utilities.qtMain import MWidget
from mw4.gui.widgets import video_ui
from PySide6.QtCore import QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent, QImage, QPixmap
from PySide6.QtWidgets import QSizePolicy
from typing import Any


class VideoWindowBase(MWidget):
    pixmapReady = Signal(object)
    videoStopped = Signal()

    def __init__(self, app: AppProtocol) -> None:
        super().__init__()
        self.app = app
        self.msg = app.signals.ui.msg
        self.threadPool = app.threadPool
        self.ui = video_ui.Ui_VideoDialog()
        self.ui.setupUi(self.ws)
        self.setNoFocus(self)
        self.setMinimumSize(self.HALF_WIDTH, self.HALF_HEIGHT)
        self.setMaximumSize(self.FULL_WIDTH, self.FULL_HEIGHT)
        self.running: bool = False
        self.capture: Any = None
        self.user: str = ""
        self.password: str = ""  # nosec B105 — empty-string default, not a hardcoded credential
        self.runningCounter: int = 0
        self.workerVideo: Worker | None = None
        self.videoStopped.connect(self.handleVideoStopped)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.stopVideo()
        super().closeEvent(event)

    @Slot()
    def colorChange(self) -> None:
        self.setStyleSheet(self.mw4Style)

    def showWindow(self) -> None:
        self.pixmapReady.connect(self.receivedImage)
        self.ui.videoStart.clicked.connect(self.startVideo)
        self.ui.videoStop.clicked.connect(self.stopVideo)
        self.ui.videoSource.currentIndexChanged.connect(self.stopVideo)
        self.ui.frameRate.currentIndexChanged.connect(self.restartVideo)
        self.ui.authPopup.clicked.connect(self.authPopup)
        self.app.signals.ui.colorChange.connect(self.colorChange)
        self.app.timeMgr.update0_1s.connect(self.count)
        changeStyleDynamic(self.ui.videoStop, "run", "true")
        self.checkAuth()
        self.show()

    def sendImage(self) -> None:
        try:
            _, frame = self.capture.retrieve()
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        except cv2.error as e:
            self.msg.emit(2, "Video", "Compatibility", f"{e}")
            return

        image = qimage2ndarray.array2qimage(frame)
        if not self.running:
            return
        self.pixmapReady.emit(image.copy())

    @Slot()
    def count(self) -> None:
        self.runningCounter += 1

    def runnerVideo(self, source: str, frameRate: int) -> None:
        try:
            self.capture.open(source)
            if not self.capture.isOpened():
                self.msg.emit(2, "Video", "Camera", f"{source} not available")
                self.running = False
                return
        except cv2.error as e:
            self.msg.emit(2, "Video", "Camera error", f"MSG: {e.err}")
            self.running = False
            return
        except (OSError, AttributeError, RuntimeError) as e:
            self.msg.emit(2, "Video", "Camera error", f"MSG: {e}")
            self.running = False
            return

        self.runningCounter = 0
        failed = False
        try:
            while self.running:
                if not self.capture.grab():
                    failed = True
                    break
                if self.runningCounter % frameRate == 0:
                    self.sendImage()
        except (cv2.error, OSError, RuntimeError) as e:
            self.log.warning("Video frame grab failed: %s", e)
            failed = True
        finally:
            self.capture.release()
        if failed and self.running:
            self.running = False
            self.msg.emit(2, "Video", "Camera error", "Video frame grab failed")
            self.videoStopped.emit()

    @Slot()
    def handleVideoStopped(self) -> None:
        if not self.running:
            self.stopVideo()

    @Slot()
    def startVideo(self) -> None:
        auth = f"{self.user}:{self.password}@" if self.user and self.password else ""
        url = f"{auth}{self.ui.videoURL.text()}"
        sources = ["rtsp://" + url, "http://" + url, "https://" + url, url, 0, 1, 2, 3]
        frameCounter = [2, 5, 10, 20, 50]

        sourceIndex = self.ui.videoSource.currentIndex()
        frameRateIndex = self.ui.frameRate.currentIndex()
        frameRate = frameCounter[frameRateIndex]
        if not self.ui.videoURL.text() and sourceIndex == 0:
            return

        source = sources[sourceIndex]
        self.log.info("Video started: source [%s]", source)
        changeStyleDynamic(self.ui.videoStart, "run", "true")
        changeStyleDynamic(self.ui.videoStop, "run", "false")
        self.running = True
        self.capture = cv2.VideoCapture()
        self.capture.setExceptionMode(True)
        self.workerVideo = startWorker(
            self.workerVideo, self.threadPool, self.runnerVideo, source, frameRate
        )

    @Slot()
    def stopVideo(self) -> None:
        changeStyleDynamic(self.ui.videoStart, "run", "false")
        changeStyleDynamic(self.ui.videoStop, "run", "true")
        self.pixmapReady.emit(None)
        self.running = False

    @Slot()
    def restartVideo(self) -> None:
        self.stopVideo()
        QTimer.singleShot(1000, self.startVideo)

    @Slot(object)
    def receivedImage(self, image: QImage | None) -> None:
        if image is None:
            self.ui.video.clear()
            return

        if not self.running:
            self.ui.video.clear()
            return

        pixmap = QPixmap.fromImage(image).scaled(self.ui.video.width(), self.ui.video.height())
        self.ui.video.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.ui.video.setPixmap(pixmap)

    def checkAuth(self) -> None:
        hasAuth = self.user != "" and self.password != ""  # nosec B105
        changeStyleDynamic(self.ui.authPopup, "run", hasAuth)

    @Slot()
    def authPopup(self) -> None:
        value1, ok1 = MWInputDialog.getText(
            self,
            "Get authentication",
            "Username: ",
            self.user,
        )
        value2, ok2 = MWInputDialog.getText(
            self,
            "Get authentication",
            "Password: ",
            self.password,
        )
        if not ok1 or not ok2:
            return
        self.user = value1
        self.password = value2
        self.checkAuth()
        self.restartVideo()
