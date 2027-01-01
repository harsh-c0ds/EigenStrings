"""Instrument, pitch, calibration and audio regressions for live right-hand edits."""

import unittest

import numpy as np

from config import Settings
from core.calibration import Calibration
from core.hand_tracker import Hand, Tracker
from instrument.glide import Voice
from instrument.note_mapper import KEYS, continuous, length_for, pitch
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_instrument import fingers


def hand(k, x, y=320, closed=True):
    return Hand(k, fingers(x, y, 10 if closed else 94), closed)


class Live(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.edits = []
        self.i = Instrument(
            Settings(),
            lambda s, *_: self.events.append((s, s.live_pitch)),
            lambda a, b: self.edits.append((a, b)),
        )
        self.i.create = True
        self.i.arm()

    def frame(self, t, x=760, left=None, closed=True):
        right = hand(2, x, closed=closed)
        frame = [right, left] if left else [right]
        return self.i.hands(frame, t)

    def start(self):
        self.frame(0, 200, hand(1, 120))
        self.frame(0.09, 460, hand(1, 226, 250, False))
        self.frame(0.18, 760)
        self.assertTrue(self.i.draw.free)
        self.assertEqual(self.i.draw.anchor, 120 + 320j)
        for t in (0.26, 0.37, 0.45, 0.54, 0.65):
            self.frame(t)
        self.assertTrue(self.i.draw.locked)

    def test_pluck_during_drawing_and_tune(self):
        self.start()
        p = self.i.draw.preview
        self.assertEqual(p.note, 64)
        self.frame(0.7, 750, hand(1, 400, 268, False))
        self.frame(0.76, 739, hand(1, 400, 355, False))
        self.assertEqual(len(self.events), 1)
        self.assertIs(self.events[0][0], p)
        self.assertTrue(64 < self.events[0][1] < 65)
        self.frame(0.82, 690)
        self.frame(0.88, 690)
        self.frame(0.93, 715, closed=False)
        s = self.frame(1.03, 715, closed=False)
        self.assertEqual(self.i.strings, [s])
        self.assertEqual((s.a, s.b, s.note), (120 + 320j, 690 + 320j, 66))
        self.assertIsNone(s.live_pitch)

    def catch(self):
        original = String(120 + 320j, 760 + 320j, 64)
        self.i.strings = [original]
        for t in (0, 0.06, 0.12, 0.19):
            self.frame(t)
        self.assertEqual(self.i.tuner.preview.note, 64)
        return original

    def test_endpoint_and_other_strings_play_together(self):
        original = self.catch()
        other = String(100 + 445j, 870 + 445j, 72)
        self.i.strings.append(other)
        for t, x, y in (
            (0.23, 754, 265),
            (0.28, 744, 353),
            (0.34, 712, 408),
            (0.39, 696, 485),
        ):
            self.frame(t, x, hand(1, 303, y, False))
        p = self.i.tuner.preview
        self.assertEqual([s for s, _ in self.events], [p, other])
        self.assertEqual(self.i.strings, [original, other])
        self.assertIsNone(self.i.draw.preview)
        self.assertEqual(p.a, original.a)
        self.frame(0.47, 690)
        self.frame(0.55, 690, closed=False)
        self.frame(0.65, 690, closed=False)
        self.assertEqual(self.edits, [(original, p)])
        self.assertEqual((p.note, p.b), (66, 690 + 320j))
        self.assertIsNone(p.live_pitch)

    def test_pluck_with_left_pinch_pull(self):
        self.catch()
        self.frame(0.26, 750, hand(1, 450))
        self.frame(0.32, 740, hand(1, 450, 359))
        self.frame(0.38, 732, hand(1, 450, 365, False))
        self.assertEqual(len(self.events), 1)
        self.assertIs(self.events[0][0], self.i.tuner.preview)
        self.assertFalse(self.i.draw.preview)

    def test_anchor_and_release_with_left_missing(self):
        self.start()
        for t in (0.7, 0.78, 0.85):
            self.frame(t, 760, hand(1, 402, 165, False))
        self.assertFalse(self.i.strings)
        self.frame(0.94, 760, closed=False)
        self.frame(1.05, 760, closed=False)
        self.assertEqual(len(self.i.strings), 1)
        self.assertEqual(self.i.strings[0].a, 120 + 320j)

    def test_lost_right_is_never_release(self):
        s = self.catch()
        self.frame(0.26, 690)
        self.i.hands([hand(1, 419, 390, False)], 0.35)
        self.frame(0.42, 676)
        self.assertIsNotNone(self.i.tuner)
        self.i.hands([], 0.73)
        self.assertIsNone(self.i.tuner)
        self.assertFalse(self.edits)
        self.assertEqual(self.i.strings, [s])

    def test_no_catch_in_middle_or_left(self):
        self.i.strings = [String(120 + 320j, 760 + 320j, 64)]
        for x in (120, 440, 700):
            self.frame(0.1, x)
            self.frame(0.32, x)
            self.assertIsNone(self.i.tuner)
        self.frame(0.35, 760, hand(1, 940, 290, False))
        self.assertIsNone(self.i.tuner)

    def test_reversed_layout_no_jump_on_grab(self):
        self.i.strings = [String(760 + 320j, 120 + 320j, 79)]
        for t in (0, 0.09, 0.18):
            self.frame(t)
        self.assertEqual(self.i.tuner.preview.note, 79)
        for t in (0.24, 0.3, 0.36):
            self.frame(t, 784)
        self.assertEqual(self.i.tuner.preview.note, 77)
        self.assertEqual(self.i.tuner.preview.a, 120 + 320j)

    def test_double_spacing(self):
        for note in KEYS:
            old = 240 * 2 ** ((69 - note) / 12) if note <= 69 else 240 - (note - 69) * 6
            self.assertAlmostEqual(length_for(note), 2 * old)
            self.assertEqual(pitch(2 * old, "Chromatic"), note)
            if note <= 60:
                self.assertEqual(pitch(2 * old - 560, "Chromatic", bass=True), note)
        self.assertAlmostEqual(continuous(258), 87.5)

    def test_calibration(self):
        for opened, ok in ((0.9, True), (0.18, False)):
            c = Calibration(0)
            for i, g in enumerate((0.1, opened)):
                for j in range(13):
                    hands = [
                        Hand(k, fingers(300 * k, 220), False, g + 0.04 * k)
                        for k in (1, 2)
                    ]
                    c.observe(hands, c.start + 1.1 + 0.1 * j)
                self.assertEqual(c.advance(c.start + 2.61), bool(i))
            self.assertEqual(c.result is not None, ok)
            self.assertEqual(bool(c.error), not ok)
        c = Calibration(0)
        self.assertTrue(c.advance(2.7))
        self.assertTrue(c.error)

    def test_jitter_and_dropout(self):
        tr = Tracker()
        raw = []
        grip = []
        for i, g in enumerate((10, 12, 10, 52, 10, 10, 10, 10, 14, 10, 52, 54)):
            x = 420 + (4 if i % 2 else -4)
            h = tr.update([fingers(x, 280, g)], 0.04 * i, 0.36)[0]
            self.assertEqual(h.pinched, i < 11)
            raw.append(x)
            grip.append(h.grip.real)
        self.assertLess(np.std(grip[1:-1]), 0.6 * np.std(raw[1:-1]))

    def test_stream_pitch_and_seams(self):
        t = np.arange(44100 * 4) / 44100
        pcm = (20000 * np.sin(440 * 2 * np.pi * t)).astype(np.int16)
        voice = Voice({69: np.column_stack((pcm, pcm))}, 69, 1.0)
        data = [
            voice.render(target, 1, 441)
            for target in [69] * 10 + [69.5] * 101 + [81] * 101
        ]
        signal = np.frombuffer(b"".join(data), np.int16)[::2].astype(float)
        self.assertLess(np.abs(np.diff(signal)).max(), 2600)
        for block, freq in ((11, 453), (112, 880)):
            clip = signal[block * 441 : block * 441 + 44100]
            self.assertAlmostEqual(np.abs(np.fft.rfft(clip)).argmax(), freq, delta=1)
