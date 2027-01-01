"""One right-hand grip controls a vibrating, playable string until release."""

from math import exp

from config import MIN_DRAW_LENGTH, MIN_LENGTH, PINCH_START, H, W
from core.gesture_detector import Drawing, bound
from core.release import Release
from core.tuning import CATCH_SECONDS, Tuner
from instrument.note_mapper import BASS_OFFSET, SCALES, continuous, length_for, snap
from instrument.virtual_string import String


def ends(s):
    return sorted((s.a, s.b), key=lambda p: (p.real, p.imag))


def endpoint_at(strings, p):
    return min(
        (s for s in strings if abs(ends(s)[1] - p) <= 42),
        key=lambda s: abs(ends(s)[1] - p),
        default=None,
    )


def follow(s, span, dt, scale):
    # Filter fine tremor more strongly than a quick, deliberate bend.
    raw = continuous(span)
    if s.live_pitch is not None:
        delta = abs(raw - s.live_pitch)
        tau = 0.065 if delta < 0.32 else (0.032 if delta < 1 else 0.014)
        raw = s.live_pitch + (raw - s.live_pitch) * (1 - exp(-dt / tau))
    s.live_pitch = raw
    # Small hysteresis on the label only. The sound is continuous.
    nearest = snap(raw, scale)
    if (
        s.note % 12 not in SCALES[scale]
        or abs(s.note - raw) > abs(nearest - raw) + 0.12
    ):
        s.note = nearest


class LiftGuard:
    """Ignore a single hand-opening displacement at the end of a stable hold."""

    def remember(self, s, t):
        self.before = (s.a, s.b, s.note, s.live_pitch, t)

    def restore(self, s, t):
        if s and hasattr(self, "before"):
            a, b, n, raw, stamp = self.before
            if t - stamp <= 0.075 and abs(n - s.note) == 1:
                s.a, s.b, s.note, s.live_pitch = a, b, n, raw
            del self.before


class LiveDrawing(LiftGuard, Drawing):
    """The left hand may let go immediately after a close start."""

    def reset(self):
        super().reset()
        if hasattr(self, "before"):
            del self.before
        self.owner = None
        self.anchor = None
        self.free = False
        self.left_since = None
        self.left_lift = Release()
        self.owner_seen = None

    def update(self, hands, t, scale):
        if self.since is None:
            if len(hands) != 2 or not all(h.pinched for h in hands):
                return
            a, b = sorted(hands, key=lambda h: h.grip.real)
            if abs(a.grip - b.grip) > PINCH_START:
                self.rejected = True
                return
            self.owner = b.id
            self.pair = (a.id, b.id)
            self.anchor = bound(a.grip)
            self.since = self.last = self.owner_seen = t
            self.lift.read([b], t, False)
            self.left_lift.read([a], t, False)
            return
        right = next((h for h in hands if h.id == self.owner), None)
        left = next((h for h in hands if h.id != self.owner), None)
        if t - self.owner_seen > 0.27:
            self.reset()
            return
        if right is None:
            self.lift.opening.clear()
            self.missing = True
            return
        dt = t - self.owner_seen
        self.owner_seen = t
        if self.missing and self.stable_since is not None:
            self.stable_since += dt
        self.missing = False
        # Resolve nearly coincident starts once palms have separated.
        if (
            not self.free
            and self.preview is None
            and left
            and left.pinched
            and right.pinched
            and left.grip.real > right.grip.real + 40
        ):
            right, left = left, right
            self.owner = right.id
            self.pair = (left.id, right.id)
            self.lift.baseline.clear()
        if not self.free:
            if left and left.id == self.pair[0]:
                self.left_since = None
                left_state = self.left_lift.read([left], t)
                if left_state == "hold":
                    self.anchor = bound(left.grip)
                elif not left.pinched or left_state == "release":
                    self.free = True
            else:
                if self.left_since is None:
                    self.left_since = t
                if t - self.left_since > 0.11:
                    self.free = True
        state = self.lift.read([right], t, True)
        if state == "release":
            if self.locked:
                return self.finish()
            if self.early is None:
                self.early = t
            elif t - self.early > 0.18:
                self.reset()
            return
        if state == "freeze":
            self.restore(self.preview, t)
            return
        self.early = None
        a, b = self.anchor, bound(right.grip)
        length = abs(b - a)
        if t - self.since < 0.065 or b.real < a.real or length < MIN_DRAW_LENGTH:
            if self.preview and length >= MIN_DRAW_LENGTH - 14 and b.real >= a.real:
                return
            self.preview = None
            self.stable_since = None
            self.locked = False
            self.progress = 0
            return
        span = length + (BASS_OFFSET if self.bass else 0)
        if self.preview is None:
            self.preview = String(a, b, snap(continuous(span), scale))
            self.stable_since = t
        self.remember(self.preview, t)
        self.preview.a, self.preview.b = a, b
        follow(self.preview, span, dt, scale)
        self.progress = min(1.0, (t - self.stable_since) / self.settle)
        self.locked = self.progress >= 1
        self.last = t


class EndTuner(LiftGuard, Tuner):
    """Keep the original pitch at pickup, even for custom or reversed layouts."""

    @classmethod
    def catch(cls, s, h, t):
        edit = super().catch(s, h, t)
        a, b = ends(s)
        edit.sounding = String(a, b, s.note, hit=s.hit, live_pitch=float(s.note))
        return edit

    @property
    def changed(self):
        if self.preview is None:
            return False
        return (
            self.preview.note != self.original.note
            or abs(self.preview.b - ends(self.original)[1]) > 1
        )

    def update(self, hand, t, other=None):
        if t - self.last > 0.27:
            return "cancel"
        if hand is None:
            self.lift.opening.clear()
            return "waiting"
        dt = t - self.last
        self.last = t
        a, b = ends(self.original)
        if self.preview is None:
            if not hand.pinched or abs(hand.grip - b) > 58:
                return "cancel"
            self.pointer = hand.grip
            self.progress = min(1.0, (t - self.since) / CATCH_SECONDS)
            self.lift.read([hand], t, False)
            if self.progress < 1:
                return "waiting"
            self.origin = hand.grip
            self.preview = self.sounding
        state = self.lift.read([hand], t)
        if state == "release":
            return "release"
        if state == "freeze":
            self.restore(self.preview, t)
            return "waiting"
        self.pointer = hand.grip
        initial = abs(b - a)
        axis = (b - a) / initial
        # Project onto the string so wrist drift perpendicular to it is harmless.
        shift = ((hand.grip - self.origin) / axis).real
        if abs(shift) < 2:
            shift = 0
        minimum = MIN_LENGTH if initial < MIN_DRAW_LENGTH else MIN_DRAW_LENGTH
        length = max(minimum, initial + shift)
        for start, d, limit in ((a.real, axis.real, W), (a.imag, axis.imag, H)):
            if abs(d) > 1e-8:
                length = min(length, ((limit if d > 0 else 0) - start) / d)
        self.remember(self.preview, t)
        self.preview.b = bound(a + axis * length)
        follow(
            self.preview,
            length_for(self.original.note) + length - initial,
            dt,
            "Chromatic",
        )
        return "active"


def double_span(s):
    """Expand around the center, shifting only enough to stay on screen."""
    axis = s.b - s.a
    factor = min(2.0, W / max(1.0, abs(axis.real)), H / max(1.0, abs(axis.imag)))
    half = axis * factor / 2
    mid = (s.a + s.b) / 2

    def fit(x, r, edge):
        return min(edge - abs(r), max(abs(r), x))

    center = complex(fit(mid.real, half.real, W), fit(mid.imag, half.imag, H))
    return String(bound(center - half), bound(center + half), s.note)
