import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from config import DEFAULT, MAX_STRINGS, Settings
from core.gesture_detector import Drawing
from core.hand_tracker import Hand, Tracker
from instrument import presets
from instrument.note_mapper import KEYS, SCALES, name, pitch
from instrument.string_manager import Instrument
from instrument.virtual_string import String


def fingers(x, y, gap=95):
    v = complex(x, y)
    p = [v + 100j] * 21
    p[9] = v
    p[4], p[8] = v - gap / 2, v + gap / 2
    return tuple(p)


def pair(closed=True):
    return [
        Hand(i, fingers(x, 300, 10 if closed else 90), closed)
        for i, x in enumerate((220, 700))
    ]


class MusicalTests(unittest.TestCase):
    def test_pitch(self):
        for length, note in ((252, 88), (336, 81), (480, 69), (960, 57)):
            self.assertEqual(pitch(length, "Chromatic"), note)
        self.assertEqual(name(60), "C4")
        self.assertEqual(name(73), "C♯5")

    def test_scales_and_limits(self):
        for scale, pcs in SCALES.items():
            notes = [pitch(i, scale) for i in range(72, 1500, 5)]
            self.assertTrue(all(n in KEYS and n % 12 in pcs for n in notes))
            self.assertEqual(notes, sorted(notes, reverse=True))

    def test_hysteresis(self):
        self.assertEqual(pitch(473, "Chromatic"), 70)
        self.assertEqual(pitch(473, "Chromatic", 69), 69)

    def test_geometry_and_vibration(self):
        s = String(20 + 30j, 50 + 450j, 70, hit=0, strength=36)
        u, d = s.local(s.point(0.21, 51))
        self.assertAlmostEqual(u, 0.21)
        self.assertAlmostEqual(d, 51)
        self.assertAlmostEqual(s.displacement(0, 0.1), 0)
        self.assertAlmostEqual(s.displacement(1, 0.1), 0)
        self.assertGreater(abs(s.displacement(0.5, 0.03)), 5)
        self.assertAlmostEqual(s.displacement(0.5, 2), 0)

    def test_preset_round_trip(self):
        scale, strings = presets.load(DEFAULT)
        with TemporaryDirectory() as d:
            path = Path(d) / "preset.json"
            presets.save(path, scale, strings)
            new, other = presets.load(path)
            self.assertEqual(scale, new)
            self.assertEqual([vars(s) for s in other], [vars(s) for s in strings])
            for bad in [
                "[0,0,0,0,64]",
                "[0,0,200,30,128]",
                "[NaN,0,200,100,64]",
                "[0,0,100,300,true]",
            ]:
                path.write_text(
                    '{"scale":"C major","version":1,"strings":[' + bad + "]}"
                )
                with self.assertRaises(ValueError):
                    presets.load(path)


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.ins = Instrument(Settings(), lambda *args: self.events.append(args))
        self.s = String(0 + 200j, 500 + 200j, 60)
        self.ins.add(self.s)

    def test_track_identity_and_pinch(self):
        tr = Tracker()
        a, b = fingers(100, 300, 12), fingers(430, 300)
        first = tr.update([a, b], 0, 0.38)
        second = tr.update([b, fingers(100, 300, 48)], 0.07, 0.38)
        self.assertEqual(first[0].id, second[1].id)
        self.assertTrue(second[1].pinched)
        self.assertFalse(tr.update([fingers(100, 300, 80)], 0.14, 0.38)[0].pinched)

    def test_double_pinch(self):
        d = Drawing()
        d.update(
            [Hand(i, fingers(x, 300, 10), True) for i, x in enumerate((300, 380))],
            0,
            "C major",
        )
        self.assertIsNone(d.preview)
        d.update(pair(), 0.1, "C major")
        self.assertEqual(d.preview.note, 69)
        for t in (0.25, 0.4, 0.55, 0.66):
            d.update(pair(), t, "C major")
        # A sustained release places exactly one note.
        self.assertIsNone(d.update([pair()[0], pair(False)[1]], 0.7, "C major"))
        s = d.update([pair()[0], pair(False)[1]], 0.8, "C major")
        self.assertIsNone(d.update(pair(False), 0.86, "C major"))
        self.assertEqual(s.a, 220 + 300j)
        self.assertEqual(s.b, 700 + 300j)
        self.assertIsNone(d.update(pair(False), 0.91, "C major"))

    def test_tracking_loss_cancels(self):
        d = Drawing()
        d.update(
            [Hand(i, fingers(x, 300, 10), True) for i, x in enumerate((300, 380))],
            0,
            "C major",
        )
        d.update(pair(), 0.1, "C major")
        d.update([], 0.33, "C major")
        self.assertIsNone(d.update(pair(False), 0.39, "C major"))
        self.assertIsNone(d.preview)

    def test_sweep_across_multiple(self):
        self.ins.add(String(0 + 280j, 500 + 280j, 71))
        self.ins.sweep(1, 270 + 130j, 1)
        self.ins.sweep(1, 270 + 301j, 1.055)
        self.assertEqual([s.note for s, _, _ in self.events], [60, 71])
        self.ins.sweep(1, 270 + 160j, 1.09)
        self.assertEqual(len(self.events), 2)

    def test_no_phantom_plucks(self):
        for i, (x, y0, y1, dt) in enumerate(
            [
                (600, 120, 240, 0.04),
                (100, 199, 201, 0.01),
                (100, 110, 220, 0.25),
                (250, 80, 440, 0.04),
                (100, 194, 198, 0.14),
            ]
        ):
            self.ins.sweep(i, complex(x, y0), 1)
            self.ins.sweep(i, complex(x, y1), 1 + dt)
        self.assertEqual(self.events, [])

    def test_gentle_stroke_previously_rejected(self):
        self.ins.sweep(1, 100 + 185j, 1)
        self.ins.sweep(1, 100 + 201j, 1.14)
        self.assertEqual(len(self.events), 1)

    def test_pull_and_release(self):
        for j, (y, closed) in enumerate(((201, True), (270, True), (272, False))):
            h = Hand(1, fingers(220, y, 10 if closed else 90), closed)
            self.ins.hands([h], 1 + j * 0.05)
            if j == 1:
                self.assertEqual(self.s.bend, 70)
        self.assertEqual(len(self.events), 1)
        self.assertEqual(self.s.bend, 0)

    def test_released_string_starts_at_pull(self):
        self.ins.strike(self.s, 1, 0.32, released=-46)
        self.assertAlmostEqual(self.s.displacement(0.32, 1), -46)
        for t in (1, 1.02, 1.4):
            self.assertAlmostEqual(self.s.displacement(0, t), 0)
            self.assertAlmostEqual(self.s.displacement(1, t), 0)

    def test_lost_pull_does_not_play(self):
        self.ins.hands([Hand(1, fingers(200, 201), True)], 1)
        self.ins.hands([Hand(1, fingers(200, 251), True)], 1.05)
        self.ins.hands([], 1.1)
        self.assertFalse(self.events)
        self.assertEqual(self.s.bend, 0)

    def test_layout_limit(self):
        for i in range(2 * MAX_STRINGS):
            self.ins.add(String(50j, 200 + 50j, 69))
        self.assertEqual(len(self.ins.strings), MAX_STRINGS)
