"""Associate hands geometrically so an ordering change cannot sweep the stage."""

from dataclasses import dataclass
from itertools import permutations
from math import exp

from config import H, W
from core.transition import curled_hand


@dataclass
class Hand:
    id: int
    points: tuple[complex, ...]
    pinched: bool
    raw_gap: float | None = None
    fist: bool = False
    smooth_grip: complex | None = None

    @property
    def grip(self):
        return (
            self.smooth_grip
            if self.smooth_grip is not None
            else (self.points[4] + self.points[8]) / 2
        )

    @property
    def index(self):
        return self.points[8]


def pinch_ratio(p):
    return abs(p[4] - p[8]) / max(1, abs(p[0] - p[9]), abs(p[5] - p[17]))


class Tracker:
    def __init__(self):
        self.last = {}
        self.serial = 0
        self.sizes = {}
        self.candidates = {}
        self.velocity = {}
        self.opening = {}

    def associate(self, detections, t):
        """Match both palms together. Avoid assigning the same hand twice
        or trading identities as two close pinch points spread apart."""
        ids = [k for k, (_, stamp) in self.last.items() if 0 < t - stamp < 0.28]
        if not detections or not ids:
            return {}

        def distance(p, k):
            old, stamp = self.last[k]
            # Use several palm joints, not the often occluded fingertips.
            shift = self.velocity.get(k, 0j) * min(t - stamp, 0.075)
            d = sum(abs(p[i] - old.points[i] - shift) for i in (0, 5, 9, 13, 17)) / 5
            observed = sum(abs(p[i] - old.points[i]) for i in (0, 5, 9, 13, 17)) / 5
            # Rapid reversals after a long stretch can defeat prediction.
            return min(d, observed + 0.3 * abs(shift)) + 90 * max(0, t - stamp - 0.06)

        def reach(k):
            # Allow for hands travelling back to center between camera frames.
            return min(330, max(235, 140 + 1500 * (t - self.last[k][1])))

        costs = [{k: distance(p, k) for k in ids} for p in detections]
        if len(detections) == 2 and len(ids) > 1:
            choices = [
                (costs[0][i] + costs[1][j], i, j)
                for i, j in permutations(ids, 2)
                if costs[0][i] < reach(i) and costs[1][j] < reach(j)
            ]
            if choices:
                _, i, j = min(choices)
                return {0: i, 1: j}
        d, j, k = min(
            (cost, j, k) for j, row in enumerate(costs) for k, cost in row.items()
        )
        return {j: k} if d < reach(k) else {}

    def update(self, detections, t, threshold):
        # Reject malformed and non-finite frames before geometry or Qt sees them.
        detections = [
            tuple(p)
            for p in detections
            if len(p) == 21
            and all(-W < z.real < 2 * W and -H < z.imag < 2 * H for z in p)
        ][:2]
        matches = self.associate(detections, t)
        result = []
        for j, p in enumerate(detections):
            # Smooth palm size independently so one foreshortened landmark
            # cannot make the same thumb gap look like a sudden release.
            size = max(1, abs(p[0] - p[9]), abs(p[5] - p[17]))
            separation = abs(p[4] - p[8])
            was = False
            previous_fist = j in matches and self.last[matches[j]][0].fist
            fist = curled_hand(p, previous_fist)
            if j in matches:
                k = matches[j]
                old, stamp = self.last[k]
                was = old.pinched
                dt = t - stamp
                vel = (p[9] - old.points[9]) / max(dt, 0.01)
                self.velocity[k] = 0.45 * self.velocity.get(k, 0j) + 0.55 * vel * min(
                    1, 1800 / max(1, abs(vel))
                )
                if t - stamp < 0.15:
                    prior = self.sizes[k]
                    if 0.55 * prior < size < 1.6 * prior:
                        size = prior + (size - prior) * (1 - exp(-(t - stamp) / 0.09))
                tau = 0.009 if abs(p[8] - old.index) > 8 else 0.021
                a = 1 - exp(-(t - stamp) / tau)
                # Do not drag a curled fingertip into the first open frame.
                if fist == previous_fist:
                    p = tuple(q + a * (r - q) for q, r in zip(old.points, p))
            else:
                self.serial += 1
                k = self.serial
            self.sizes[k] = size
            gap = separation / size
            # Confident pinches respond immediately. Require a second
            # observation near the boundary and use a wider exit threshold.
            if was:
                # A borderline open observation must repeat. A clear release
                # is immediate here, with sustained-lift checks in the editor.
                borderline = threshold + 0.13 <= gap < threshold + 0.31
                closed = gap < threshold + 0.13 or (
                    borderline and t - self.opening.get(k, -1) > 0.14
                )
                if borderline:
                    self.opening[k] = t
                else:
                    self.opening.pop(k, None)
            elif gap <= threshold * 0.74:
                closed = True
            else:
                closed = gap < threshold and t - self.candidates.get(k, -1) < 0.145
            if gap < threshold and not closed:
                self.candidates[k] = t
            else:
                self.candidates.pop(k, None)
            # Extra smoothing belongs to the pinch center alone. Plucking
            # continues to use the fast, independent fingertip coordinates.
            grip = (p[4] + p[8]) / 2
            if was and closed and dt < 0.14:
                travel = abs(grip - old.grip)
                tau = 0.052 if travel < 10 else (0.024 if travel < 28 else 0.008)
                grip = old.grip + (1 - exp(-dt / tau)) * (grip - old.grip)
            h = Hand(k, p, closed, gap, fist, grip)
            result.append(h)
            self.last[k] = (h, t)
        self.last = {k: v for k, v in self.last.items() if t - v[1] < 0.28}
        self.sizes = {k: v for k, v in self.sizes.items() if k in self.last}
        self.candidates = {k: v for k, v in self.candidates.items() if k in self.last}
        self.velocity = {k: v for k, v in self.velocity.items() if k in self.last}
        self.opening = {
            k: v
            for k, v in self.opening.items()
            if k in self.last and self.last[k][0].pinched
        }
        return result


class Detector:
    def __init__(self):
        import time

        import mediapipe as mp

        from config import ROOT

        self.mp = mp
        self.clock = time.monotonic
        self.last_ms = -1
        vision = mp.tasks.vision
        bundle = (ROOT / "assets" / "hands.task").read_bytes()
        self.model = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_buffer=bundle),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=0.4,
                min_hand_presence_confidence=0.4,
                min_tracking_confidence=0.5,
            )
        )

    def __call__(self, rgb):
        self.last_ms = max(self.last_ms + 1, int(self.clock() * 1000))
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        result = self.model.detect_for_video(image, self.last_ms)
        return [
            tuple(complex(p.x * W, p.y * H) for p in hand)
            for hand in result.hand_landmarks
        ]

    def close(self):
        self.model.close()
