"""Drawing multiple strings and jumping between them without a glissando."""

import unittest

from config import MAX_STRINGS, Settings
from core.hand_tracker import Hand, Tracker, pinch_ratio
from core.transition import curled_hand
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from tests.test_instrument import fingers


def pose(x, y, fist=False, point=False):
    """Approximate palm facing the camera, with index pointing up when open."""
    p = [0j] * 21
    p[0] = 100j
    p[1:5] = (
        [-30 + 80j, -48 + 63j, -41 + 44j, -12 + 30j]
        if fist
        else [-33 + 68j, -63 + 37j, -81 + 22j, -95 + 4j]
    )
    for i, dx in enumerate([-42, -12, 16, 42]):
        base = 5 + i * 4
        bent = fist and not (i == 0 and point)
        p[base : base + 4] = [
            complex(dx, 6),
            complex(dx, -28),
            complex(dx + 2, -1 if bent else -48),
            complex(dx + 3, 29 if bent else -70),
        ]
    return tuple(pt + x + 1j * y for pt in p)


def grips(y, width, opened=False):
    return [
        Hand(i, fingers(x, y, 95 if opened else 10), not opened)
        for i, x in enumerate((460 - width / 2, 460 + width / 2))
    ]


class Transition(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.ins = Instrument(Settings(), lambda s, *_: self.events.append(s.note))
        self.ins.create = True

    def rows(self):
        self.ins.strings = [
            String(120 + y * 1j, 700 + y * 1j, n)
            for n, y in ((72, 150), (67, 310), (60, 470))
        ]

    def test_draw_three_without_rearming(self):
        self.ins.arm()
        for i, y in enumerate((150, 310, 470)):
            t = i * 0.95
            self.ins.hands(grips(y, 80), t)
            self.ins.hands(grips(y, 216), t + 0.05)
            self.ins.hands(grips(y, 640), t + 0.1)
            self.assertTrue(self.ins.armed)
            self.assertEqual(self.ins.draw.preview.note, 64)
            self.ins.hands(grips(y, 640), t + 0.31)
            for dt in (0.44, 0.53, 0.66, 0.72, 0.82):
                placed = self.ins.hands(
                    grips(y, 600 if dt >= 0.72 else 640, dt >= 0.72), t + dt
                )
            self.assertEqual(placed.note, 64)
            self.assertEqual(placed.a.imag, y)
            self.assertFalse(self.ins.armed)
            self.assertEqual(len(self.ins.strings), i + 1)
        self.assertEqual(self.events, [])

    def test_hold_does_not_duplicate_on_small_release(self):
        self.ins.arm()
        self.ins.hands(grips(130, 80), 1)
        self.ins.hands(grips(130, 300), 1.1)
        hands = grips(130, 300)
        hands[1].raw_gap = 0.35
        for t in (1.25, 1.4, 1.56, 1.67):
            self.ins.hands(grips(130, 300), t)
        for t in (1.70, 1.77, 1.84):
            self.ins.hands(hands, t)
        for i in range(10):
            self.ins.hands(grips(350, 150 + i * 24), 1.95 + 0.04 * i)
        self.assertFalse(self.ins.armed)
        self.assertEqual(len(self.ins.strings), 1)

    def test_simultaneous_pulls_stay_pulls_even_when_spreading(self):
        self.rows()
        for t, width in ((0, 200), (0.05, 240), (0.12, 300)):
            self.ins.hands(grips(310 + t * 250, width), t)
        self.ins.hands(grips(360, 300, True), 0.2)
        self.assertFalse(self.ins.armed)
        self.assertEqual(len(self.ins.strings), 3)
        self.assertEqual(self.events, [67])

    def test_no_draw_in_play_or_at_limit(self):
        for custom, n in [(False, 3), (True, MAX_STRINGS)]:
            self.ins.create = custom
            self.ins.strings = [String(0j, 100 + 0j, 60) for _ in range(n)]
            for j in range(5):
                self.ins.hands(grips(350, 160 + 40 * j), 1 + j * 0.05)
            self.assertFalse(self.ins.armed)
            self.assertEqual(len(self.ins.strings), n)

    def test_fist_classifier(self):
        for rotation in (1, 1j, -0.4 + 0.3j, 2.1 - 0.1j):
            for closed, point, expected in [
                (False, False, False),
                (True, True, False),
                (True, False, True),
            ]:
                p = tuple(pt * rotation + 100j for pt in pose(245, 320, closed, point))
                self.assertEqual(curled_hand(p), expected)
        p = list(pose(245, 320))
        p[4] = p[8]
        self.assertFalse(curled_hand(p))
        self.assertLess(pinch_ratio(p), 0.38)

    def test_bottom_to_top_via_fist_with_real_tracker(self):
        self.rows()
        tr = Tracker()
        # Sweep through 3. Fold and pass through 2. Open above 1 and strike it.
        motion = [
            (595, False),
            (512, False),
            (477, True),
            (357, True),
            (245, True),
            (173, True),
            (180, False),
            (255, False),
        ]
        for j, (y, bent) in enumerate(motion):
            t = 1 + j * 0.05
            hands = tr.update([pose(400, y, bent)], t, 0.38)
            self.ins.hands(hands, t)
            self.assertEqual(bool(self.ins.muted), bent)
        self.assertEqual(self.events, [60, 72])

    def test_other_hand_remains_live(self):
        self.rows()
        tr = Tracker()
        for i, (left_y, right_y) in enumerate(((450, 345), (330, 417), (225, 430))):
            hands = tr.update(
                [pose(260, left_y, True), pose(620, right_y)], 0.05 * i, 0.38
            )
            self.ins.hands(hands, 0.05 * i)
            self.assertEqual(len(self.ins.muted), 1)
        self.assertEqual(self.events, [67])

    def test_mute_cancels_pending_pull_and_resets_all_fingers(self):
        self.rows()
        self.ins.settings.multi = True
        for i, y in enumerate((310, 350)):
            self.ins.hands([Hand(2, fingers(350, y, 10), True)], 1 + i * 0.04)
        self.assertTrue(self.ins.holds)
        self.ins.hands([Hand(2, pose(350, 270, True), True, fist=True)], 1.08)
        self.assertFalse(self.ins.holds)
        self.assertEqual(self.ins.strings[1].bend, 0)
        self.ins.hands([Hand(2, pose(350, 120), False)], 1.12)
        self.assertEqual(self.events, [])

    def test_shift_travel_clears_previous_positions(self):
        self.rows()
        self.ins.hands(grips(360, 200, True), 1)
        self.ins.travel(True)
        self.ins.hands(grips(280, 200, True), 1.05)
        self.ins.travel(False)
        self.ins.hands(grips(220, 200, True), 1.1)
        self.assertFalse(self.events)
        self.ins.hands(grips(100, 200, True), 1.15)
        self.assertEqual(self.events, [72])
