"""Integration checks with Qt offscreen and SDL's dummy audio driver."""

import os

os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from config import ADD_CENTER
from core.camera import crop
from core.hand_tracker import Detector
from instrument.audio_engine import RATE, Audio, render_bank
from instrument.note_mapper import KEYS
from tests.test_instrument import fingers
from ui.main_window import Window
from ui.theme import STYLE


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def test_soundfont_samples(self):
        bank = render_bank()
        self.assertEqual(set(bank), set(KEYS))
        for note, buf in bank.items():
            pcm = np.frombuffer(buf, np.int16)[::2]
            self.assertGreater(max(abs(pcm[:5000])), 1000)
            self.assertEqual(pcm[-1], 0)
            if note == 69:
                fft = abs(np.fft.rfft(pcm[:RATE]))
                self.assertLess(abs(fft[410:470].argmax() + 410 - 440), 6)

    def test_mixer_polyphony(self):
        a = Audio()
        try:
            for n in (48, 61, 88):
                a.play(n, 0.8, 70)
            self.assertTrue(all(a.bank[n].get_num_channels() > 0 for n in (48, 61, 88)))
        finally:
            a.close()

    def test_mediapipe(self):
        m = Detector()
        try:
            frame = crop(np.zeros((480, 640, 3), np.uint8))
            self.assertEqual(frame.shape, (360, 640, 3))
            self.assertEqual(m(frame.copy()), [])
        finally:
            m.close()

    def window(self):
        w = Window(None, None)
        self.addCleanup(w.close)
        w.resize(1024, 727)
        w.show()
        QTest.qWait(20)
        return w

    def test_controls(self):
        w = self.window()
        QTest.keyClick(w, Qt.Key_N)
        self.assertTrue(w.ins.create)
        QTest.mousePress(w.stage, Qt.LeftButton, pos=QPoint(200, 140))
        QTest.mouseMove(w.stage, QPoint(450, 140))
        QTest.mouseRelease(w.stage, Qt.LeftButton, pos=QPoint(450, 140))
        self.assertEqual(len(w.ins.strings), 1)
        self.assertFalse(w.ins.armed)
        self.assertTrue(w.ins.create)
        QTest.mouseClick(w.stage, Qt.LeftButton, pos=QPoint(320, 140))
        self.assertTrue(w.fx.bursts)
        QTest.keyClick(w, Qt.Key_Z, Qt.ControlModifier)
        self.assertEqual(len(w.ins.strings), 0)
        QTest.keyClick(w, Qt.Key_R)
        QTest.keyClick(w, Qt.Key_1)
        self.assertEqual(w.note.text(), "C4")
        self.assertFalse(w.grab().isNull())
        QTest.keyClick(w, Qt.Key_H)
        self.assertTrue(w.bar.isHidden())
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertFalse(w.bar.isHidden())

    def test_reference_layout_and_retune(self):
        w = self.window()
        QTest.keyClick(w, Qt.Key_T)
        self.assertEqual(
            [s.note for s in w.ins.strings], [81, 85, 87, 88, 80, 73, 75, 76]
        )
        w.mode(True)
        self.assertEqual(w.ins.strings, [])
        w.copy_preset()
        s = w.ins.strings[3]
        w.tune(s.point(0.5), -1)
        self.assertEqual(w.ins.strings[3].note, 87)
        w.undo()
        self.assertEqual(w.ins.strings[3].note, 88)

    def test_separate_layouts_and_add_tool(self):
        w = self.window()
        starter = list(w.ins.strings)
        QTest.mouseClick(w.draw_btn, Qt.LeftButton)
        self.assertTrue(w.ins.armed)
        self.assertFalse(w.ins.strings)
        for i in range(2):
            w.press(complex(300, 200 + i * 140), Qt.LeftButton)
            w.release(complex(620, 200 + i * 140))
            self.assertTrue(w.ins.create)
            self.assertFalse(w.ins.armed)
            self.assertTrue(w.ins.building)
        QTest.keyClick(w, Qt.Key_A)
        self.assertFalse(w.ins.building)
        custom = list(w.ins.strings)
        self.assertEqual(len(custom), 2)
        QTest.keyClick(w, Qt.Key_Space)
        self.assertEqual(w.ins.strings, starter)
        w.undo()
        self.assertEqual(w.ins.strings, starter)
        w.mode(True)
        self.assertEqual(w.ins.strings, custom)
        w.undo()
        self.assertEqual(w.ins.strings, custom[:1])
        w.press(ADD_CENTER, Qt.LeftButton)
        self.assertTrue(w.ins.armed)
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertTrue(w.ins.create)
        self.assertFalse(w.ins.armed)
        w.new()
        self.assertTrue(w.ins.armed)
        self.assertFalse(w.ins.strings)
        w.undo()
        self.assertEqual(w.ins.strings, custom[:1])

    def test_repeated_drags_and_travel_key(self):
        w = self.window()
        w.mode(True)
        for y in (150, 310, 470):
            w.press(complex(300, y), Qt.LeftButton)
            w.release(complex(620, y))
        w.press(400 + 250j, Qt.LeftButton)
        w.release(405 + 250j)
        self.assertEqual(len(w.ins.strings), 3)
        self.assertFalse(w.ins.armed)
        QTest.keyPress(w, Qt.Key_Shift)
        self.assertTrue(w.ins.travel_key)
        QTest.keyRelease(w, Qt.Key_Shift)
        self.assertFalse(w.ins.travel_key)

    def test_chromatic_controls_and_undo(self):
        w = self.window()
        QTest.keyClick(w, Qt.Key_K)
        self.assertEqual([s.note for s in w.ins.strings], list(range(60, 72)))
        QTest.keyClick(w, Qt.Key_R)
        w.mode(True)
        self.assertEqual(w.cfg.scale, "Chromatic")
        w.press(300 + 310j, Qt.LeftButton)
        w.release(300 + 480 * 2 ** (3 / 12) + 310j)
        self.assertEqual(w.ins.strings[-1].note, 66)
        self.assertEqual(w.note.text(), "F♯4")
        QTest.keyClick(w, Qt.Key_Up)
        self.assertEqual(w.note.text(), "G4")
        QTest.keyClick(w, Qt.Key_Down)
        self.assertEqual(w.note.text(), "F♯4")
        w.undo()
        self.assertEqual(w.ins.strings[-1].note, 67)
        w.cfg.scale = "C major"
        w.ins.arm(False)
        QTest.keyClick(w, Qt.Key_C)
        self.assertTrue(w.ins.building)
        self.assertEqual(w.cfg.scale, "Chromatic")
        self.assertEqual(w.ins.strings[-1].note, 67)

    def test_tune_undo_and_lock_input(self):
        from core.hand_tracker import Hand

        w = self.window()
        QTest.keyClick(w, Qt.Key_L)  # classic vertical tuning
        w.mode(True)
        w.press(300 + 310j, Qt.LeftButton)
        w.release(940 + 310j)
        first = w.ins.strings[0]
        self.assertEqual(first.note, 64)
        for t, y, dist in [
            (1, 310, 10),
            (1.1, 310, 10),
            (1.2, 310, 10),
            (1.28, 282, 10),
            (1.35, 250, 10),
        ]:
            w.ins.hands([Hand(2, fingers(402, y, dist), True)], t)
        self.assertEqual(w.ins.tuner.preview.note, 66)
        w.tick()
        self.assertEqual(w.note.text(), "F♯4")
        self.assertEqual(w.ins.strings[0].note, 64)
        w.ins.hands([Hand(2, fingers(402, 230, 90), False)], 1.4)
        self.assertEqual(w.ins.strings[0].note, 64)
        w.ins.hands([Hand(2, fingers(402, 230, 90), False)], 1.5)
        self.assertEqual(w.ins.strings[0].note, 66)
        self.assertEqual(len(w.history), 2)
        w.undo()
        self.assertIs(w.ins.strings[0], first)
        w.press(ADD_CENTER, Qt.LeftButton)
        self.assertFalse(w.ins.building)
        w.press(430 + 310j, Qt.RightButton)
        w.tune(430 + 310j, 1)
        QTest.keyClick(w, Qt.Key_Up)
        w.press(270 + 431j, Qt.LeftButton)
        w.release(580 + 431j)
        self.assertEqual(w.ins.strings, [first])
        w.mode(False)
        w.mode(True)
        self.assertFalse(w.ins.building)

    def test_two_hands_through_tracker_and_undo(self):
        w = self.window()
        QTest.keyClick(w, Qt.Key_L)  # classic vertical tuning
        w.new()
        w.press(300 + 310j, Qt.LeftButton)
        w.release(940 + 310j)
        first = w.ins.strings[0]
        for j in range(22):
            y = 310 if j < 9 else 254
            gap = 90 if j >= 18 else 10
            raw = [fingers(450, y, gap)]
            if j >= 6:
                delta = min(90, (j - 6) * 10)
                raw.append(fingers(840 + delta, 330 + delta, 10))
            if j % 2:
                raw.reverse()
            t = 1 + j * 0.05
            w.hands = w.tracker.update(raw, t, w.cfg.pinch)
            w.ins.hands(w.hands, t)
            with patch("ui.main_window.time.monotonic", return_value=t):
                w.tick()
            if j == 15:
                self.assertIsNotNone(w.ins.tuner.preview)
                self.assertIsNotNone(w.ins.tuner.moving_tip)
                self.assertEqual(w.note.text(), "F♯4")
                self.assertIs(w.ins.strings[0], first)
                w.stage.repaint()
        self.assertEqual(len(w.ins.strings), 1)
        self.assertEqual(len(w.history), 2)
        moved = w.ins.strings[0]
        self.assertEqual(moved.note, 66)
        self.assertLess(abs(moved.a - (390 + 400j)), 5)
        self.assertAlmostEqual(abs(moved.a - moved.b), 640)
        w.undo()
        self.assertIs(w.ins.strings[0], first)

    def test_move_and_tune_one_undo(self):
        w = self.window()
        w.new()
        w.press(300 + 310j, Qt.LeftButton)
        w.release(940 + 310j)
        first = w.ins.strings[0]
        w.press(420 + 310j, Qt.LeftButton)
        w.move_pointer(530 + 470j)
        w.tune(530 + 470j, 1)
        w.tune(530 + 470j, 1)
        w.release(530 + 470j)
        moved = w.ins.strings[0]
        self.assertEqual((moved.a, moved.b, moved.note), (410 + 470j, 1050 + 470j, 66))
        self.assertEqual(len(w.history), 2)
        w.undo()
        self.assertIs(w.ins.strings[0], first)
        w.press(420 + 310j, Qt.LeftButton)
        w.move_pointer(440 + 470j)
        QTest.keyClick(w, Qt.Key_Escape)
        w.release(440 + 470j)
        self.assertIs(w.ins.strings[0], first)

    def test_keyboard_range(self):
        w = self.window()
        for n in (88, 48, 69, 87):
            w.sound(n, 0.7)
            w.keyboard.repaint()
            self.assertTrue(all(key in KEYS for _, key, _ in w.keyboard.keys))
            self.assertTrue(any(key == n for _, key, _ in w.keyboard.keys))

    def test_simulated_camera_draw(self):
        w = self.window()
        w.new()
        cam = SimpleNamespace(
            status="Live",
            stop=lambda: None,
            is_alive=lambda: True,
            error="",
            started=time.monotonic(),
            inference=SimpleNamespace(
                error="", engine="OpenCV", status="OpenCV", result=None
            ),
        )
        w.camera = cam
        frame = np.zeros((432, 768, 3), np.uint8)
        now = time.monotonic()

        for i, gap in enumerate([12] * 13 + [94] * 3):
            cam.latest = (now + 0.06 * i, frame)
            cam.inference.result = (
                cam.latest[0],
                [fingers(x, 240, gap) for x in ((430, 510) if not i else (230, 710))],
            )
            with patch("ui.main_window.time.monotonic", return_value=cam.latest[0]):
                w.tick()
                w.stage.repaint()
        self.assertEqual(len(w.ins.strings), 1)
        self.assertEqual(w.ins.strings[0].note, 69)
        self.assertIsNotNone(w.frame)

    def test_bass_calibration_and_undo(self):
        w = self.window()
        QTest.keyClick(w, Qt.Key_B)
        self.assertTrue(w.cfg.bass)
        w.press(100 + 240j, Qt.LeftButton)
        w.release(1155 + 240j)
        self.assertEqual(w.ins.strings[0].note, 48)
        QTest.keyClick(w, Qt.Key_B)
        self.assertFalse(w.cfg.bass)
        self.assertEqual(w.ins.strings[0].note, 48)
        w.camera = SimpleNamespace(stop=lambda: None)
        w.frame = object()
        QTest.keyClick(w, Qt.Key_P)
        w.camera = w.frame = None
        self.assertIsNotNone(w.calibration)
        w.stage.repaint()
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertIsNone(w.calibration)
        self.assertTrue(w.ins.building)

    def test_live_audio_endpoint_save_and_undo(self):
        from tests.test_live import hand

        w = self.window()
        w.audio = Audio()
        w.new()
        self.assertTrue(w.cfg.live)
        w.press(120 + 320j, Qt.LeftButton)
        w.release(760 + 320j)
        s = w.ins.strings[0]
        for t, x, y in [
            (0, 760, 260),
            (0.1, 760, 260),
            (0.2, 760, 260),
            (0.28, 751, 350),
            (0.33, 720, 380),
            (0.42, 690, 410),
            (0.49, 690, 410),
        ]:
            w.ins.hands([hand(1, 370, y, False), hand(2, x)], t)
            w.tick()
            QTest.qWait(14)
            if t == 0.28:
                token = w.audio.glide.request[0]
        self.assertIs(w.audio.glide.request[0], token)
        self.assertIs(w.sounding, w.ins.tuner.preview)
        self.assertTrue(w.audio.glide.channel.get_busy())
        self.assertEqual(w.note.text(), "F♯4")
        for t in (0.53, 0.64):
            w.ins.hands([hand(2, 705, 320, False)], t)
            w.tick()
        self.assertIs(w.audio.glide.request[0], token)
        self.assertEqual(w.audio.glide.request[1], 66)
        self.assertIsNone(w.sounding)
        self.assertEqual(w.ins.strings[0].note, 66)
        w.undo()
        self.assertIs(w.ins.strings[0], s)

    def test_expand_legacy_layout_one_undo(self):
        from instrument.virtual_string import String

        w = self.window()
        w.new()
        original = [
            String(1120 + 120j, 1246 + 120j, 88),
            String(100 + 470j, 1200 + 470j, 48),
        ]
        w.ins.strings = original
        w.ins.arm(False)
        w.expand()
        a, b = w.ins.strings
        self.assertEqual((a.note, b.note), (88, 48))
        self.assertAlmostEqual(abs(a.b - a.a), 252)
        self.assertEqual(b.b - b.a, 1280)
        self.assertLessEqual(a.b.real, 1280)
        self.assertFalse(w.ins.building)
        w.undo()
        self.assertEqual(w.ins.strings, original)

    def test_brand_and_profile(self):
        w = self.window()
        self.assertIn("EigenStrings", w.windowTitle())
        self.assertFalse(w.windowIcon().isNull())
        self.assertTrue(w.profile.openExternalLinks())
        self.assertIn('href="https://github.com/harsh-c0ds"', w.profile.text())
        w.mode(True)
        self.assertTrue(w.profile.isVisible())
