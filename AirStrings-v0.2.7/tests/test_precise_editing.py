"""Replays of opening, grip jitter, edit capture and combined pitch/position gestures."""

import unittest

from config import H, Settings, W
from core.gesture_detector import Drawing
from core.hand_tracker import Tracker
from core.tuning import translate
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_instrument import fingers
from tests.test_lock_tuning import grip
from tests.test_transition import grips


class PreciseEditing(unittest.TestCase):
    def setUp(self):
        self.edits = []
        self.ins = Instrument(
            Settings(live=False),
            lambda *_: None,
            lambda a, b: self.edits.append((a, b)),
        )
        self.ins.create = True
        self.ins.arm()

    def frame(self, t, width=640, opened=False):
        return self.ins.hands(grips(270, width, opened), t)

    def ready(self):
        self.frame(0, 75)
        for i in range(1, 10):
            self.assertIsNone(self.frame(0.1 * i))
        self.assertTrue(self.ins.draw.locked)

    def test_premature_release_does_not_create(self):
        self.frame(0, 75)
        self.frame(0.1)
        for i in range(2, 7):
            self.frame(i * 0.1, 245, True)
        self.assertFalse(self.ins.strings)
        self.assertIsNone(self.ins.draw.preview)

    def test_changing_pitch_restarts_wait(self):
        self.ready()
        self.frame(1, 480)
        self.frame(1.16, 480)
        self.assertEqual(self.ins.draw.preview.note, 69)
        self.assertFalse(self.ins.draw.locked)
        for i in range(13, 17):
            self.frame(i * 0.1, 480, True)
        self.assertFalse(self.ins.strings)

    def test_hold_time_and_no_auto_commit(self):
        for ms in (250, 500, 1200):
            d = Drawing(ms)
            d.update(grips(270, 70), 0, "Chromatic")
            for i in range(1, 36):
                t = i * 0.1
                self.assertIsNone(d.update(grips(270, 640), t, "Chromatic"))
                if t < 0.1 + ms / 1000 - 0.001:
                    self.assertFalse(d.locked)
                elif t > 0.1 + ms / 1000 + 0.001:
                    self.assertTrue(d.locked)
            d.update(grips(270, 576, True), 3.6, "Chromatic")
            placed = d.update(grips(270, 576, True), 3.7, "Chromatic")
            self.assertEqual(placed.note, 64)

    def test_glitch_or_alternating_fingers_dont_commit(self):
        self.ready()
        self.frame(1, 570, True)
        self.frame(1.04)
        for j in range(10):
            hands = grips(270, 640)
            hands[j % 2] = grips(270, 640, True)[j % 2]
            self.ins.hands(hands, 1.08 + 0.05 * j)
        self.frame(1.6)
        self.assertFalse(self.ins.strings)
        self.assertTrue(self.ins.draw.locked)
        self.frame(1.7, 600, True)
        self.assertEqual(self.frame(1.8, 560, True).note, 64)

    def test_borderline_pinch_noise(self):
        tr = Tracker()
        flags = []
        for i, g in enumerate((90, 34, 90, 34, 34, 41, 46, 74)):
            flags.append(tr.update([fingers(240, 320, g)], i * 0.04, 0.36)[0].pinched)
        self.assertEqual(flags, [False, False, False, False, True, True, True, False])
        self.assertGreater(Settings(pinch_sensitivity=80).pinch, Settings().pinch)
        self.assertEqual(Settings(sensitivity=80).pinch, Settings().pinch)

    def test_approach_already_pinched_move_and_tune(self):
        s = String(120 + 315j, 440 + 315j, 64)
        self.ins.strings = [s]
        for i, y in enumerate((200, 241, 287, 300, 313, 315, 315)):
            self.ins.hands([grip(260, y)], 0.05 * i)
        self.assertIsNotNone(self.ins.tuner.preview)
        self.ins.hands([grip(260, 315), grip(800, 200, 2)], 0.35)
        self.ins.hands([grip(852, 280, 2), grip(260, 259)], 0.41)
        preview = self.ins.tuner.preview
        self.assertEqual(
            (preview.a, preview.b, preview.note), (172 + 395j, 492 + 395j, 66)
        )
        self.assertIs(self.ins.strings[0], s)
        self.ins.hands([grip(260, 220, 1, 86)], 0.49)
        self.ins.hands([grip(260, 216, 1, 86)], 0.60)
        self.assertEqual(self.edits, [(s, preview)])
        self.assertEqual(self.ins.strings, [preview])

    def test_move_only_preserves_pitch_and_span(self):
        s = String(200 + 300j, 600 + 340j, 64)
        self.ins.strings = [s]
        for i in range(5):
            self.ins.hands([grip(400, 320)], 0.05 * i)
        self.ins.hands([grip(400, 320), grip(700, 300, 2)], 0.25)
        self.ins.hands([grip(400, 320), grip(790, 225, 2)], 0.30)
        for t in (0.36, 0.46):
            self.ins.hands([grip(400, 320, 1, 90)], t)
        self.assertEqual(len(self.edits), 1)
        new = self.ins.strings[0]
        self.assertEqual((new.a, new.b, new.note), (290 + 225j, 690 + 265j, 64))
        for delta in (900 + 1050j, -1100 - 900j):
            n = translate(new, delta, new.note)
            self.assertEqual(n.b - n.a, s.b - s.a)
            for p in (n.a, n.b):
                self.assertTrue(0 <= p.real <= W and 0 <= p.imag <= H)

    def test_tuner_recovers_one_bad_frame_and_cancels_loss(self):
        self.ins.strings = [String(120 + 315j, 440 + 315j, 64)]
        for i in range(5):
            self.ins.hands([grip(250, 315)], 0.05 * i)
        self.ins.hands([grip(250, 314, 1, 92)], 0.25)
        self.ins.hands([grip(250, 258)], 0.30)
        self.assertEqual(self.ins.tuner.preview.note, 66)
        self.ins.hands([], 0.41)
        self.ins.hands([], 0.60)
        self.assertIsNone(self.ins.tuner)
        self.assertFalse(self.edits)
        self.assertEqual(self.ins.strings[0].note, 64)
