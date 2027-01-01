"""Drawing and sweep gestures, in stage coordinates with monotonic timestamps."""

from dataclasses import dataclass

from config import MIN_DRAW_LENGTH, PINCH_START, H, W
from core.release import Release
from instrument.note_mapper import pitch
from instrument.virtual_string import String


def bound(p):
    return complex(max(0, min(W, p.real)), max(0, min(H, p.imag)))


class Drawing:
    """Preview while stretching. Opening either pinch commits the last shown pitch."""

    def __init__(self, settle_ms=500, bass=False):
        self.bass = bass
        self.settle = settle_ms / 1000
        self.reset()

    def reset(self):
        self.since = None
        self.rejected = False
        self.last = None
        self.preview = None
        self.pair = None
        self.lift = Release()
        self.baseline = self.lift.baseline
        self.early = None
        self.missing = False
        self.progress = 0.0
        self.stable_since = None
        self.locked = False
        self.change_since = None

    def stretch(self, a, b, scale):
        """Mouse drag needs no palm filtering."""
        a, b = bound(a), bound(b)
        prev = self.preview.note if self.preview else None
        self.preview = (
            String(a, b, pitch(abs(a - b), scale, prev, self.bass))
            if abs(a - b) >= MIN_DRAW_LENGTH
            else None
        )

    def finish(self):
        placed = self.preview
        self.reset()
        return placed

    def move(self, a, b, t, scale):
        length = abs(a - b)
        if length < MIN_DRAW_LENGTH:
            self.preview = None
            self.progress = 0.0
            self.locked = False
            self.change_since = None
            return
        prev = self.preview
        target = pitch(length, scale, prev.note if prev else None, self.bass)
        if prev is None:
            self.preview = String(a, b, target)
            self.stable_since = t
            return
        # A brief change of length near the edge of a note should not retune it.
        if target != prev.note:
            if self.change_since is None:
                self.change_since = t
            if t - self.change_since >= (0.125 if self.locked else 0.065):
                self.preview = String(a, b, target)
                self.stable_since = t
                self.progress = 0.0
                self.change_since = None
                self.locked = False
            return
        self.change_since = None
        # A stable note is enough, even if the endpoints drift a little.
        # Holding indefinitely never commits. Only a later release can.
        self.progress = min(1.0, (t - self.stable_since) / self.settle)
        self.locked = self.progress >= 1.0
        # Reject fine endpoint tremor while allowing translation and rotation.
        if max(abs(a - prev.a), abs(b - prev.b)) > 3:
            self.preview = String(a, b, target)

    def update(self, hands, t, scale):
        if self.rejected:
            if len(hands) == 2 and all(h.pinched for h in hands):
                return
            self.reset()
        if len(hands) != 2:
            self.lift.opening.clear()
            self.missing = True
            if self.last is not None and t - self.last > 0.22:
                self.reset()
            return
        ids = tuple(sorted(h.id for h in hands))
        if self.pair != ids or (self.last is not None and t - self.last > 0.28):
            self.reset()
        if self.missing and self.last is not None:
            if t - self.last > 0.22:
                self.reset()
            elif self.stable_since is not None:
                self.stable_since += t - self.last
        self.missing = False
        self.pair = ids
        self.last = t
        both = all(h.pinched for h in hands)
        if self.since is None:
            if not both:
                return
            # Test only the first frame of the pair. Sliding a wide pinch
            # inward must never arm it, even if it later spreads again.
            if abs(hands[0].grip - hands[1].grip) > PINCH_START:
                self.rejected = True
                return
            self.since = t
            self.lift.read(hands, t, False)
            return
        if not both and not self.locked:
            # Let the player recover a momentary detection error. An early
            # sustained release cancels rather than placing an unwanted note.
            if self.early is None:
                self.early = t
            if t - self.early >= 0.26:
                self.reset()
            return
        if self.early is not None:
            self.early = None
            self.stable_since = t
            self.progress = 0.0
        state = self.lift.read(hands, t, self.locked)
        if state == "release":
            return self.finish()
        if state == "freeze":
            return
        if both and t - self.since >= 0.08:
            a, b = sorted((bound(h.grip) for h in hands), key=lambda p: p.real)
            self.move(a, b, t, scale)


@dataclass
class Approach:
    side: int
    distance: float
    stamp: float


class Crossings:
    """One attack per pass. Track approach distance across several frames."""

    def __init__(self):
        self.previous = {}
        self.armed = {}

    def clear(self, key):
        self.previous.pop(key, None)
        self.armed.pop(key, None)

    def sample(self, key, p, t, strings, min_speed, hit, radius=7):
        old = self.previous.get(key)
        if old is None or not 0 < t - old[1] <= 0.21 or abs(p - old[0]) > 330:
            self.clear(key)
            old = None
        states = self.armed.setdefault(key, {})
        for s in strings:
            fired_from = None
            u, d = s.local(p)
            side = 1 if d > 0 else -1
            dist = abs(d)
            state = states.get(s)
            if old and state is not None:
                u0, d0 = s.local(old[0])
                # Interpolate for a fast sweep, or catch a near-touch that
                # reverses within the contact zone without crossing the axis.
                signed = state.side * d
                travel = state.distance - signed
                if (
                    signed <= radius
                    and travel >= 5
                    and state.side * (d0 - d) > 0
                    and (state.distance >= radius + 2 or signed <= 2.5)
                ):
                    speed = max(
                        travel / max(0.001, t - state.stamp), abs(d - d0) / (t - old[1])
                    )
                    where = (
                        u0 + (u - u0) * d0 / (d0 - d) if d0 * d <= 0 and d0 != d else u
                    )
                    if 0 <= where <= 1 and speed >= min_speed:
                        fired_from = state.side
                        hit(s, where, min(1, 0.24 + speed / 980), state.side)
                        states.pop(s, None)
                        state = None
                    elif signed <= 0:
                        states.pop(s, None)
                        state = None
            # Rearm once the fingertip is clearly off the string. Allow an
            # initial approach that starts just outside the contact zone.
            # A precise short return stroke may start inside the contact halo.
            # Require enough travel to reject a hovering fingertip.
            if dist >= min(8, radius + 1) and side != fired_from:
                if (
                    state is None
                    or state.side != side
                    or dist >= state.distance
                    or t - state.stamp > 0.18
                ):
                    states[s] = Approach(side, dist, t)
        self.previous[key] = (p, t)
