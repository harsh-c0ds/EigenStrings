"""Successive real tracker samples including ambiguous closed-hand poses."""

import unittest

from config import ADD_CENTER, MAX_STRINGS, Settings
from core.hand_tracker import Hand, Tracker
from instrument.string_manager import Instrument
from tests.test_instrument import fingers
from tests.test_transition import grips, pose


class Continuous(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.ins = Instrument(Settings(), lambda s, *_: self.events.append(s.note))
        self.ins.create = True
        self.ins.arm()

    def test_all_twelve_notes_including_sharps_with_close_start(self):
        for i in range(12):
            width = 480 * 2 ** ((9 - i) / 12) if i <= 9 else 480 - 12 * (i - 9)
            y = 140 + i * 38
            for dt in (0, 0.05, 0.11, 0.22, 0.35, 0.45, 0.55, 0.66):
                pair = grips(y, width if dt else 80)
                pair[0].fist = True
                pair[1].fist = dt != 0.05
                self.ins.hands(pair, i * 0.92 + dt)
                self.assertFalse(self.ins.muted)
            self.ins.hands(grips(y, width, True), i * 0.92 + 0.70)
            s = self.ins.hands(grips(y, width, True), i * 0.92 + 0.81)
            self.assertEqual(s.note, 60 + i)
        self.assertTrue(self.ins.building)
        self.assertEqual(len(self.ins.strings), 12)
        self.assertEqual(self.events, [])

    def test_real_tracker_ambiguous_pinches_and_small_releases(self):
        tr = Tracker()
        # The curved hand template triggers both fist and pinch classification.
        # Move only the thumb to release. Never pass the full-open threshold.
        for i in range(5):
            for dt, gap in [
                (0, 10),
                (0.045, 10),
                (0.095, 10),
                (0.14, 10),
                (0.23, 10),
                (0.32, 10),
                (0.45, 10),
                (0.54, 10),
                (0.65, 10),
                (0.70, 27),
                (0.77, 27),
                (0.84, 27),
            ]:
                raw = []
                coords = (
                    (200, 770) if dt >= 0.095 else ((320, 650) if dt else (445, 525))
                )
                for x in coords:
                    pts = list(pose(x, 135 + 80 * i, True))
                    pts[4] = pts[8] + (gap if x == 770 else 10)
                    raw.append(pts)
                t = i * 0.94 + dt
                hands = tr.update(raw, t, 0.38)
                self.assertTrue(all(h.pinched and h.fist for h in hands))
                self.ins.hands(hands, t)
                self.assertFalse(self.ins.muted)
            self.assertEqual(len(self.ins.strings), i + 1)
            self.assertEqual(self.ins.strings[-1].note, 66)
        self.assertEqual(self.events, [])

    def test_no_wait_on_starting_close_to_last_string(self):
        for i, y in enumerate((250, 267, 282)):
            self.ins.hands(grips(y, 80), 0.94 * i)
            self.ins.hands(grips(y, 660 - 120 * i), 0.94 * i + 0.105)
            for dt in (0.22, 0.36, 0.48, 0.62, 0.7, 0.8):
                self.ins.hands(grips(y, 660 - 120 * i, dt >= 0.7), 0.94 * i + dt)
        self.assertEqual(len(self.ins.strings), 3)
        self.assertEqual(self.events, [])

    def test_play_between_placements_then_lock(self):
        self.ins.hands(grips(250, 80), 0)
        self.ins.hands(grips(250, 600), 0.1)
        for t in (0.25, 0.4, 0.55, 0.64, 0.7, 0.8):
            self.ins.hands(grips(250, 600, t >= 0.7), t)
        for t, y in ((0.95, 205), (1.0, 282)):
            self.ins.hands([Hand(1, fingers(420, y), False)], t)
        self.assertEqual(self.events, [65])
        self.ins.arm(False)
        for i in range(6):
            self.ins.hands(grips(350, 120 + i * 40), 0.5 + 0.05 * i)
        self.ins.hands(grips(350, 320, True), 1.48)
        self.assertEqual(len(self.ins.strings), 1)
        self.ins.hands([Hand(1, pose(400, 270, True), True, fist=True)], 1.63)
        self.assertEqual(self.ins.muted, {1})

    def test_hover_toggle_once_per_visit(self):
        h = Hand(1, fingers(ADD_CENTER.real - 47.5, ADD_CENTER.imag), False)
        for i in range(30):
            self.ins.hands([h], 0.07 * i)
        self.assertFalse(self.ins.building)
        self.ins.hands([Hand(1, fingers(300, 230), False)], 2.2)
        for i in range(11):
            self.ins.hands([h], 2.35 + 0.07 * i)
        # A second open-hand hover never unlocks the layout.
        self.assertFalse(self.ins.building)
        pinch = Hand(1, fingers(ADD_CENTER.real, ADD_CENTER.imag, 10), True)
        for i in range(16):
            self.ins.hands([pinch], 3.2 + i * 0.07)
        self.assertTrue(self.ins.building)
        self.assertIsNone(self.ins.draw.preview)

    def test_full_layout(self):
        for i in range(MAX_STRINGS + 1):
            t = i * 0.94
            self.ins.hands(grips(100 + 20 * i, 80), t)
            self.ins.hands(grips(100 + 20 * i, 300), t + 0.1)
            for dt in (0.25, 0.4, 0.55, 0.65, 0.7, 0.8):
                self.ins.hands(grips(100 + 20 * i, 300, dt >= 0.7), t + dt)
        self.assertEqual(len(self.ins.strings), MAX_STRINGS)
        self.assertFalse(self.ins.building)
