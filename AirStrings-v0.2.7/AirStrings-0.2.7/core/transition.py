"""Distinguish playing gestures from successive drawing gestures."""

from dataclasses import dataclass


def curled_hand(points, was_closed=False):
    """Recognize a compact hand independent of wrist angle and image scale.

    The index and at least two other fingers have to fold toward the palm.
    A pointing index, a thumb/index pinch alone and a splayed palm stay playable.
    """
    palm = sum(points[j] for j in (0, 5, 9, 13, 17)) / 5
    scale = max(abs(points[0] - points[9]), abs(points[5] - points[17]))
    if scale < 8:
        return False
    slack = 0.10 if was_closed else 0.0

    def curled(j):
        base, mid, _, tip = points[j : j + 4]
        axis = mid - base
        if abs(axis) < scale * 0.055:
            return False
        reach = abs(tip - points[0]) / max(1, abs(mid - points[0]))
        extension = ((tip - mid) / axis).real
        return (
            abs(tip - palm) / scale < 0.74 + slack
            and reach < 0.98 + slack
            and extension < 0.14 + slack
        )

    if not curled(5) or sum(curled(j) for j in (9, 13, 17)) < 2:
        return False
    # A fully extended thumb and foreshortened palm can look like a fist
    # when the player is sweeping side-on.
    return abs(points[4] - palm) < scale * (0.95 + slack)


@dataclass
class Regrip:
    """A light release can place a note while both pinch flags are still true.

    Watch for a fresh squeeze of the finger that opened. Holding the release
    distance or moving both hands around should never duplicate a string.
    """

    baseline: dict
    peaks: dict

    def ready(self, hands):
        if any(not h.pinched for h in hands):
            return True
        for h in hands:
            if h.id not in self.baseline or h.raw_gap is None:
                continue
            peak = max(self.peaks.get(h.id, 0), h.raw_gap)
            self.peaks[h.id] = peak
            low = self.baseline[h.id]
            if (
                peak - low >= 0.085
                and (
                    h.raw_gap <= low + 0.055
                    or (h.raw_gap <= 0.30 and peak - h.raw_gap >= 0.12)
                )
                and peak - h.raw_gap >= 0.065
            ):
                return True
        return False
