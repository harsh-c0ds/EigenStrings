"""Simulate the complete cycle of one-handed editing and two-handed performance."""

import unittest

from config import ADD_CENTER, Settings
from core.hand_tracker import Hand
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_instrument import fingers


def grip(x, y, k=1, gap=10):
    return Hand(k, fingers(x, y, gap), gap < 49, gap / 100)


class LockTuning(unittest.TestCase):
    def setUp(self):
        self.plucks = []
        self.changes = []
        self.ins = Instrument(
            Settings(live=False),
            lambda s, *_: self.plucks.append(s.note),
            lambda old, new: self.changes.append((old.note, new.note)),
        )
        self.ins.create = True
        self.ins.strings = [
            String(120 + 315j, 440 + 315j, 64),
            String(760 + 315j, 1130 + 315j, 70),
        ]
        self.ins.arm()

    def lock(self):
        pointer = grip(ADD_CENTER.real - 45, ADD_CENTER.imag, 1, 90)
        for i in range(11):
            self.ins.hands([pointer, grip(770, 430, 2, 90)], i * 0.06)
        self.assertFalse(self.ins.building)

    def test_lock_then_play_sides(self):
        self.lock()
        for i, y in enumerate([269, 301, 325, 355]):
            self.ins.hands([grip(200, y, 1, 90), grip(850, y, 2, 90)], 1 + 0.05 * i)
        self.assertEqual(self.plucks, [64, 70])
        for i, (y, g) in enumerate([(315, 10), (340, 10), (366, 10), (370, 90)]):
            self.ins.hands([grip(200, y, 1, g), grip(850, y, 2, g)], 1.5 + 0.05 * i)
        self.assertEqual(self.plucks, [64, 70, 64, 70])
        # Include two pinches inside the unlock control and one moving hand.
        for i in range(70):
            self.ins.hands([grip(180 + i * 5, 220), grip(1115, 64, 2)], 2 + 0.05 * i)
        self.ins.hands([grip(200, 340, 1, 90), grip(990, 350, 2, 90)], 5.55)
        self.assertFalse(self.ins.building)
        self.assertIsNone(self.ins.draw.preview)
        self.assertEqual([s.note for s in self.ins.strings], [64, 70])
        self.assertEqual(self.changes, [])

    def test_near_both_strings_guard_even_before_lock(self):
        for i in range(6):
            self.ins.hands(
                [grip(250, 315 + i * 10), grip(910, 315 - i * 10, 2)], 1 + i * 0.06
            )
        self.ins.hands([grip(210, 330, 1, 90), grip(930, 300, 2, 90)], 1.4)
        self.assertEqual(len(self.ins.strings), 2)
        self.assertIsNone(self.ins.tuner)
        self.assertIsNone(self.ins.draw.preview)

    def catch(self):
        for i in range(6):
            self.ins.hands([grip(290, 315)], i * 0.045)
        self.assertEqual(self.ins.tuner.preview.note, 64)

    def test_light_release_keeps_geometry(self):
        self.catch()
        self.ins.hands([grip(294, 260)], 0.27)
        self.ins.hands([grip(299, 234, gap=26)], 0.32)
        self.ins.hands([grip(299, 211, gap=27)], 0.37)
        self.ins.hands([grip(299, 211, gap=27)], 0.45)
        self.assertEqual(self.changes, [(64, 66)])
        s = self.ins.strings[0]
        self.assertEqual((s.a, s.b, s.note), (120 + 315j, 440 + 315j, 66))
        self.assertEqual(self.plucks, [])
        self.assertEqual(len(self.ins.strings), 2)

    def test_tracking_loss_cancels(self):
        self.catch()
        self.ins.hands([grip(293, 401)], 0.3)
        self.assertEqual(self.ins.tuner.preview.note, 61)
        self.ins.hands([], 0.37)
        self.ins.hands([], 0.55)
        self.assertIsNone(self.ins.tuner)
        self.assertEqual(self.ins.strings[0].note, 64)
        self.assertEqual(self.changes, [])

    def test_short_pinch_and_locked_pinch_cannot_tune(self):
        self.ins.hands([grip(224, 315)], 0.1)
        self.ins.hands([grip(224, 315, gap=90)], 0.15)
        self.assertIsNone(self.ins.tuner)
        self.ins.arm(False)
        for i in range(12):
            self.ins.hands([grip(224, 315 + i * 4)], 1 + i * 0.05)
        self.ins.hands([grip(224, 370, gap=90)], 1.64)
        self.assertEqual(self.changes, [])
        self.assertEqual(self.plucks, [64])

    def test_owner_only_and_boundary(self):
        self.catch()
        self.ins.hands([grip(320, 40, 2), grip(293, 405)], 0.3)
        self.assertEqual(self.ins.tuner.preview.note, 61)
        self.ins.hands([grip(320, 48, 2), grip(293, 409, 1, 90)], 0.36)
        self.ins.hands([grip(320, 48, 2), grip(293, 409, 1, 90)], 0.46)
        self.assertEqual(self.changes, [(64, 61)])
        self.assertEqual(len(self.ins.strings), 2)
