"""Stroke recognition, process failover and emergency layout recovery."""

import os

os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from PySide6.QtWidgets import QApplication

from config import Settings
from core.hand_tracker import Tracker
from instrument.output import Output
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_live import hand
from ui.main_window import Window


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.events = []
        self.ins = Instrument(Settings(), lambda s, *_: self.events.append(s))
        self.s = String(120 + 320j, 760 + 320j, 64)
        self.ins.strings = [self.s]
        self.ins.create = True
        self.ins.arm()

    def test_sweep_at_pickup(self):
        self.ins.hands([hand(1, 320, 300, False)], 1)
        self.ins.hands([hand(1, 320, 341, False), hand(2, 760)], 1.05)
        for t, y in ((1.115, 300), (1.18, 345), (1.245, 300)):
            self.ins.hands([hand(1, 320, y, False), hand(2, 760)], t)
        self.assertEqual(self.events, [self.ins.tuner.preview] * 4)

    def test_short_wrist_strokes_60ms(self):
        for i in range(10):
            self.ins.sweep(1, 310 + 1j * (320 + (-1) ** i * 8), 1 + 0.06 * i)
        self.assertEqual(len(self.events), 9)

    def test_one_attack_per_pass(self):
        for i, y in enumerate((290, 311, 314, 317, 319, 324, 326)):
            self.ins.sweep(1, 310 + 1j * y, 1 + 0.065 * i)
        self.assertEqual(len(self.events), 1)

    def test_unstable_points_dropped(self):
        p = list(hand(2, 760).points)
        for x in (complex(float("nan"), 0), 1e20j):
            p[6] = x
            self.assertFalse(Tracker().update([p], 0, 0.36))

    def test_layout_recovery(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "recovery.json"
            w = Window(None, None, recovery_path=path)
            w.new()
            w.ins.strings = [self.s]
            w.tick()
            self.assertTrue(path.exists())
            w.close()
            v = Window(None, None, recovery_path=path)
            v.tick()
            v.recover()
            self.assertEqual(v.ins.strings[0].note, 64)
            self.assertEqual(v.ins.strings[0].b, self.s.b)
            self.assertFalse(v.ins.building)
            v.close()

    def test_audio_process_and_local_failover(self):
        out = Output()
        self.addCleanup(out.close)
        self.assertIsNone(out.local)
        out.glide.play(65, 0.78, 60)
        out.glide.change(65.5, 60)
        out.play(71, 0.75, 60)
        time.sleep(0.10)
        self.assertTrue(out.proc.is_alive())
        self.assertFalse(out.glide.ended)
        out.proc.kill()
        out.proc.join(2)
        self.assertFalse(out.proc.is_alive())
        out.play(69, 0.8, 70)
        self.assertIsNotNone(out.local)
        self.assertGreater(out.local.bank[69].get_num_channels(), 0)

    def test_tracking_process_failure(self):
        from core.vision_process import IsolatedDetector

        tracker = IsolatedDetector("OpenCV")
        self.addCleanup(tracker.close)
        frame = np.zeros((432, 768, 3), np.uint8)
        tracker(frame)
        tracker.interrupt()
        tracker.process.join(1)
        with self.assertRaises(RuntimeError):
            tracker(frame)

    def test_direct_voice_fallback(self):
        from instrument.audio_engine import Audio

        a = Audio()
        self.addCleanup(a.close)
        with (
            patch.object(
                a.glide, "block", side_effect=RuntimeError("test interruption")
            ),
            patch("traceback.print_exc"),
        ):
            a.glide.play(64.3, 0.7, 70)
        self.assertGreater(a.bank[64].get_num_channels(), 0)
        a.glide.play(72, 0.75, 70)
        self.assertGreater(a.bank[72].get_num_channels(), 0)
