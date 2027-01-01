"""Measure the user's pinch and open-hand distances using the active tracker."""

from statistics import median

from core.hand_tracker import pinch_ratio


class Calibration:
    duration = 2.6

    def __init__(self, start):
        self.start = start
        self.step = 0
        self.samples = [[], []]
        self.error = ""
        self.result = None
        self.count = 0

    def progress(self, now):
        return min(1.0, max(0.0, (now - self.start) / self.duration))

    def observe(self, hands, now):
        self.count = len(hands)
        if len(hands) == 2 and 0.38 <= self.progress(now) < 1:
            self.samples[self.step].append(
                sorted(
                    h.raw_gap if h.raw_gap is not None else pinch_ratio(h.points)
                    for h in hands
                )
            )

    def advance(self, now):
        if self.progress(now) < 1:
            return False
        if len(self.samples[self.step]) < 6:
            self.error = "Keep both hands in view and press P to retry"
            return True
        if self.step == 0:
            self.start = now
            self.step = 1
            return False
        # The looser of two pinches and the narrower open pose must be distinct.
        closed = [b for a, b in self.samples[0]]
        opened = [a for a, b in self.samples[1]]
        hi, lo = median(closed), median(opened)
        spread = median(abs(x - hi) for x in closed)
        if hi > 0.43 or lo - hi < 0.23 or spread > 0.075:
            self.error = "Poses unclear. Press P and hold each pose steady"
        else:
            threshold = min(
                0.50,
                max(0.24, hi + 0.115 + min(0.055, spread * 1.6), min(0.34, hi + 0.2)),
                lo - 0.105,
            )
            self.result = max(0, min(100, round((threshold - 0.22) / 0.0028)))
        return True
