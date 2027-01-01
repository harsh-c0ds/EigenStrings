"""Regression cases for drawing in place and playing with two hands."""

import unittest

from config import ADD_CENTER, Settings
from core.hand_tracker import Hand, Tracker
from instrument.note_mapper import pitch
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_instrument import fingers


class Performance(unittest.TestCase):
    def setUp(self):
        self.sounds = []
        self.ins = Instrument(Settings(), lambda s, u, v: self.sounds.append(s.note))
        self.ins.create = True
        self.left = String(100 + 320j, 420 + 320j, 64)
        self.right = String(800 + 320j, 1120 + 320j, 72)
        self.ins.strings = [self.left, self.right]

    def test_e4_release_with_drift(self):
        self.ins.strings = []
        self.ins.arm()
        tracker = Tracker()

        def step(t, length, gap):
            p = [fingers(260, 300, 10), fingers(260 + length, 300, gap)]
            return self.ins.hands(tracker.update(p, t, 0.38), t)

        for i in range(18):
            step(i * 0.05, [80, 230, 380, 530, 640][min(i, 4)], 10)
        self.assertEqual(self.ins.draw.preview.note, 64)
        self.assertTrue(self.ins.draw.locked)
        shown = self.ins.draw.preview
        self.assertAlmostEqual(abs(shown.a - shown.b), 640, delta=3)
        self.assertEqual(pitch(600, "C major"), 65)
        # Hand drifts toward F4 before the pinch opens. Even a gap of 27%
        # of palm size (below the original close threshold) should be enough.
        step(0.90, 600, 12)
        step(0.95, 590, 26)
        step(1.01, 576, 27)
        s = step(1.08, 576, 27)
        self.assertEqual(s.note, 64)
        self.assertEqual((s.a, s.b), (shown.a, shown.b))
        self.assertFalse(self.ins.armed)
        self.assertTrue(self.ins.create)
        self.assertIsNone(step(1.16, 520, 90))
        self.assertEqual(len(self.ins.strings), 1)

    def test_intentional_retuning_still_possible(self):
        self.ins.arm()
        for i, length in enumerate([80] + [640] * 7 + [600] * 5):
            self.ins.hands(
                [
                    Hand(0, fingers(260, 300, 10), True),
                    Hand(1, fingers(260 + length, 300, 10), True),
                ],
                0.05 * i,
            )
        self.assertEqual(self.ins.draw.preview.note, 65)

    def test_play_both_sides_without_new_string(self):
        for i, y in enumerate([286, 309, 322, 350]):
            hands = [Hand(k, fingers(x, y), False) for k, x in enumerate((220, 890))]
            self.ins.hands(hands, 1 + i * 0.041)
        self.assertEqual(self.sounds, [64, 72])
        for i in range(16):
            closed = i < 12
            hands = [
                Hand(k, fingers(x, 510, 10 if closed else 80), closed)
                for k, x in enumerate((215, 920))
            ]
            self.ins.hands(hands, 1.5 + i * 0.05)
        self.assertFalse(self.ins.armed)
        self.assertIsNone(self.ins.draw.preview)
        self.assertEqual(self.ins.strings, [self.left, self.right])

    def test_two_simultaneous_pulls(self):
        for i, (y, gap) in enumerate([(320, 10), (343, 10), (364, 10), (364, 90)]):
            self.ins.hands(
                [
                    Hand(k, fingers(x, y, gap), gap < 20)
                    for k, x in enumerate((230, 920))
                ],
                1 + i * 0.06,
            )
        self.assertEqual(self.sounds, [64, 72])
        self.assertEqual(len(self.ins.strings), 2)

    def test_unlock_only_accepts_one_deliberate_pinch(self):
        target = Hand(1, fingers(ADD_CENTER.real, ADD_CENTER.imag, 10), True)
        other = Hand(2, fingers(800, 200), False)
        for i in range(12):
            self.ins.hands([target, other], i * 0.07)
        self.assertFalse(self.ins.armed)
        for i in range(12):
            self.ins.hands([target], 1 + i * 0.07, allow_hover=False)
        self.assertFalse(self.ins.armed)
        for i in range(14):
            self.ins.hands([target], 2 + i * 0.07)
        self.assertTrue(self.ins.armed)

    def test_light_touch_and_jitter(self):
        for j, y in enumerate(
            [286, 304, 314, 317, 320, 322, 318, 321, 322, 321, 315, 317, 322]
        ):
            self.ins.sweep(1, 200 + y * 1j, 1 + j * 0.035)
        self.assertEqual(self.sounds, [64])
        self.ins.sweep(1, 200 + 343j, 1.52)
        self.ins.sweep(1, 200 + 317j, 1.60)
        self.assertEqual(self.sounds, [64, 64])

    def test_repeat_strokes_90ms_apart(self):
        for j, y in enumerate([285, 350, 285, 350, 285]):
            self.ins.sweep(1, 200 + y * 1j, 1 + j * 0.09)
        self.assertEqual(self.sounds, [64] * 4)

    def test_bridge_one_short_dropout(self):
        self.ins.hands([Hand(4, fingers(220, 288), False)], 1)
        self.ins.hands([], 1.04)
        self.ins.hands([Hand(4, fingers(220, 334), False)], 1.09)
        self.assertEqual(self.sounds, [64])

    def test_near_miss_outside_segment(self):
        for j, y in enumerate([290, 315, 330]):
            self.ins.sweep(1, 500 + y * 1j, 1 + j * 0.05)
        self.assertEqual(self.sounds, [])
