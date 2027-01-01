"""Reproduce the unintended second string and verify the high register."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from config import DEFAULT, MIN_DRAW_LENGTH, PINCH_START, Settings
from core.gesture_detector import Drawing
from core.hand_tracker import Hand, Tracker
from instrument import presets
from instrument.note_mapper import KEYS, pitch
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_instrument import fingers
from tests.test_transition import grips


class CloseStart(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.ins = Instrument(Settings(), lambda s, *_: self.events.append(s.note))
        self.ins.create = True
        self.ins.arm()

    def test_downward_motion_after_placing_fsharp(self):
        # A close start, an F#3 stretch, release, then a wide downward motion.
        tr = Tracker()

        def step(i, w, y, gap=10):
            t = i / 30
            raw = [fingers(630 - w / 2, y + 12, gap), fingers(630 + w / 2, y - 12, gap)]
            if i % 2:
                raw.reverse()
            return self.ins.hands(tr.update(raw, t, 0.38), t)

        for i in range(26):
            step(i, min(80 + i * 180, 1142), 180)
        for i in range(26, 30):
            s = step(i, 1142, 180, 90)
        self.assertEqual(s.note, 54)
        for i in range(30, 48):
            step(i, 1142 + (i - 30) * 4, 180 + (i - 30) * 10)
            self.assertIsNone(self.ins.draw.preview)
        step(48, 1210, 358, 90)
        self.assertEqual(self.ins.strings, [s])
        self.assertFalse(self.events)

    def test_wide_then_close_without_opening_cannot_arm(self):
        for i, w in enumerate((390, 240, 90, 54, 76, 150, 230, 340)):
            self.ins.hands(grips(270, w), 0.05 * i)
            self.assertIsNone(self.ins.draw.preview)
        self.ins.hands(grips(270, 340, True), 0.44)
        self.assertFalse(self.ins.strings)
        self.ins.hands(grips(270, 80), 0.48)
        self.ins.hands(grips(270, 640), 0.58)
        for t in (0.72, 0.86, 1.0, 1.12):
            self.ins.hands(grips(270, 640), t)
        self.ins.hands(grips(270, 640, True), 1.16)
        self.assertEqual(self.ins.hands(grips(270, 640, True), 1.26).note, 64)

    def test_start_cutoff_and_minimum_extension(self):
        for width, allowed in ((PINCH_START, True), (PINCH_START + 1, False)):
            d = Drawing()
            d.update(grips(260, width), 0, "Chromatic")
            d.update(grips(300, MIN_DRAW_LENGTH - 1), 0.1, "Chromatic")
            self.assertIsNone(d.preview)
            d.update(grips(320, MIN_DRAW_LENGTH), 0.2, "Chromatic")
            self.assertEqual(d.preview is not None, allowed)
        for i in range(8):
            self.ins.hands(grips(100 + i * 30, 70), i * 0.05)
        self.ins.hands(grips(350, 70, True), 0.5)
        self.assertFalse(self.ins.strings)

    def test_vertical_distance_counts(self):
        for i in range(5):
            self.ins.hands(
                [Hand(k, fingers(413, 220 + k * 240, 10), True) for k in range(2)],
                0.06 * i,
            )
        self.assertIsNone(self.ins.draw.preview)
        self.assertTrue(self.ins.draw.rejected)

    def test_short_high_string_sounds_at_outer_edge(self):
        self.ins.hands(grips(280, 85), 0)
        self.ins.hands(grips(280, 252), 0.1)
        for t in (0.25, 0.4, 0.55, 0.65):
            self.ins.hands(grips(280, 252), t)
        self.ins.hands(grips(280, 252, True), 0.70)
        s = self.ins.hands(grips(280, 252, True), 0.80)
        self.assertEqual(s.note, 88)
        self.assertGreaterEqual(abs(s.a - s.b), 240)
        self.ins.arm(False)
        for i, y in enumerate((240, 320)):
            self.ins.sweep((1, 8), 570 + y * 1j, 1.0 + i * 0.06)
        self.assertEqual(self.events, [88])
        preset = presets.load(DEFAULT.with_name("twin_banks.json"))[1]
        e6 = next(s for s in preset if s.note == 88)
        self.assertGreater(abs(e6.a - e6.b), 170)

    def test_entire_chromatic_range_and_legacy_load(self):
        self.assertEqual(
            {
                pitch(i, "Chromatic", bass=low)
                for low in (True, False)
                for i in range(MIN_DRAW_LENGTH, 1281)
            },
            set(KEYS),
        )
        with TemporaryDirectory() as d:
            path = Path(d) / "before.json"
            presets.save(path, "Chromatic", [String(300 + 250j, 380 + 250j, 88)])
            s = presets.load(path)[1][0]
            self.assertEqual((s.a, s.b, s.note), (300 + 250j, 380 + 250j, 88))

    def test_cancel_on_dropout_then_wide_restart(self):
        self.ins.hands(grips(280, 80), 0)
        self.ins.hands(grips(280, 330), 0.1)
        self.assertIsNotNone(self.ins.draw.preview)
        self.ins.hands([], 0.33)
        self.ins.hands(grips(400, 330), 0.34)
        self.ins.hands(grips(420, 330), 0.45)
        self.ins.hands(grips(430, 330, True), 0.5)
        self.assertFalse(self.ins.strings)
