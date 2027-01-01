"""Integration with a simulated webcam. Never open a physical device in CI."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import contextlib
import io
import threading
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QPushButton

from core.camera import Camera, backends
from core.opencv_hands import OpenCVHands
from ui.main_window import Window
from ui.theme import STYLE


class Feed:
    def __init__(self, ready=True):
        self.open = ready
        self.frame = np.zeros((480, 640, 3), np.uint8)
        self.frame[:, :220, 2] = 255

    def read(self):
        time.sleep(0.015)
        return True, self.frame

    def release(self):
        self.open = False

    def isOpened(self):
        return self.open


def until(check):
    end = time.monotonic() + 3
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.008)
    raise AssertionError("Camera worker timed out")


class CameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def test_driver_order(self):
        self.assertEqual(backends("Auto", True), ("DirectShow", "Media Foundation"))
        self.assertEqual(backends("Media Foundation", True), ("Media Foundation",))
        self.assertEqual(backends("Auto", False), ("Default",))

    def test_blank_scene(self):
        m = OpenCVHands()
        self.assertFalse(m(np.zeros((432, 768, 3), np.uint8)))

    def test_fallback_driver_and_real_model(self):
        feed = Feed()
        with (
            patch("core.camera.backends", return_value=backends("Auto", True)),
            patch("cv2.VideoCapture", side_effect=[Feed(False), feed]),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            c = Camera(0)
            c.start()
            try:
                until(lambda: c.inference.result is not None)
                self.assertEqual(c.active, "Media Foundation")
                self.assertEqual(c.inference.engine, "OpenCV")
                self.assertEqual(c.latest[1].shape, (360, 640, 3))
                self.assertEqual(tuple(c.latest[1][10, -1]), (255, 0, 0))
            finally:
                c.stop()
            self.assertFalse(c.is_alive())
            self.assertFalse(feed.open)

    def test_tracker_failure_keeps_preview(self):
        with (
            patch("cv2.VideoCapture", return_value=Feed()),
            patch("core.camera.detector", side_effect=ImportError("missing runtime")),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            w = Window(None, None)
            try:
                w.toggle_camera()
                until(lambda: w.camera.inference.status.startswith("Tracker failed"))
                w.tick()
                self.assertIn("Tracker failed", w.camera_status)
                self.assertIsNotNone(w.frame)
                self.assertIn("missing runtime", w.camera_detail)
                stamp = w.last_frame
                until(lambda: w.camera.latest[0] > stamp)
                w.tick()
                self.assertGreater(w.last_frame, stamp)
            finally:
                w.close()

    def test_slow_initialization_and_engine_fallback(self):
        event = threading.Event()

        def load(name):
            if name == "MediaPipe":
                event.wait(timeout=2)
                raise OSError("DLL unavailable")
            return Mock(return_value=[])

        with (
            patch("cv2.VideoCapture", return_value=Feed()),
            patch("core.camera.detector", side_effect=load),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            c = Camera(0, tracking="MediaPipe")
            c.start()
            try:
                until(lambda: c.latest is not None)
                stamp = c.latest[0]
                until(lambda: c.latest[0] > stamp)
                self.assertIsNone(c.inference.result)
                event.set()
                until(lambda: c.inference.result is not None)
                self.assertEqual(c.inference.engine, "OpenCV")
            finally:
                event.set()
                c.stop()

    def test_restart_camera_controls(self):
        w = Window(None, None)

        def click():
            dialog = self.app.activeModalWidget()
            fields = dialog.findChildren(QComboBox)
            fields[0].setCurrentIndex(1)
            fields[1].setCurrentText("DirectShow")
            for button in dialog.findChildren(QPushButton):
                if "restart camera" in button.text():
                    button.click()
                    return
            dialog.reject()

        with patch.object(w, "restart_camera") as restart:
            QTimer.singleShot(30, click)
            w.settings()
            restart.assert_called_once_with(1, "DirectShow", "OpenCV")
        w.close()
