"""Frame-independent release confirmation shared by drawing and editing."""

from core.hand_tracker import pinch_ratio


def gap(h):
    return h.raw_gap if h.raw_gap is not None else pinch_ratio(h.points)


class Release:
    def __init__(self):
        self.baseline = {}
        self.opening = {}
        self.last = None

    def read(self, hands, t, enabled=True):
        """Freeze changes immediately, but save only after a sustained lift
        from the same fingertip. A closed hand has its own moving reference.
        """
        dt = 0 if self.last is None else min(0.10, max(0, t - self.last))
        self.last = t
        waiting = False
        for h in hands:
            k = h.id
            r = gap(h)
            low = self.baseline.setdefault(k, r)
            lifted = not h.pinched or (r >= 0.245 and r - low >= 0.145)
            if enabled and lifted:
                start, frames = self.opening.get(k, (t, 0))
                self.opening[k] = (start, frames + 1)
                waiting = True
                if frames >= 1 and t - start >= (0.075 if not h.pinched else 0.115):
                    return "release"
            else:
                self.opening.pop(k, None)
                if h.pinched:
                    # Follow gradual shifts in grip without learning a release.
                    weight = min(1.0, dt / (0.09 if r < low else 0.32))
                    self.baseline[k] = low + weight * (r - low)
        return "freeze" if waiting else "hold"
