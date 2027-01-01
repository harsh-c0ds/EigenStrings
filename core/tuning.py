"""Pitch and translation share one non-destructive edit."""

from dataclasses import dataclass, field

from config import H, W
from core.release import Release
from instrument.note_mapper import KEYS
from instrument.virtual_string import String

CATCH_SECONDS = 0.16


def target_at(strings, p, radius=24):
    """Include the endpoints and handle rotated and closely spaced strings."""
    best = None
    for s in strings:
        u, _ = s.local(p)
        distance = abs(p - s.point(max(0, min(1, u))))
        if distance < radius:
            best, radius = s, distance
    return best


def translate(s, delta, note):
    """Keep both ends inside the stage while preserving angle and span."""
    x = max(-min(s.a.real, s.b.real), min(W - max(s.a.real, s.b.real), delta.real))
    y = max(-min(s.a.imag, s.b.imag), min(H - max(s.a.imag, s.b.imag), delta.imag))
    d = complex(x, y)
    return String(s.a + d, s.b + d, note)


@dataclass
class Tuner:
    original: String
    owner: int
    origin: complex
    since: float
    last: float
    pointer: complex
    progress: float = 0.0
    preview: String | None = None
    lift: Release = field(default_factory=Release)
    mover: int | None = None
    anchor: complex = 0j
    offset: complex = 0j
    moving_tip: complex | None = None

    @classmethod
    def catch(cls, s, h, t):
        result = cls(s, h.id, h.grip, t, t, h.grip)
        result.lift.read([h], t, False)
        return result

    @property
    def changed(self):
        return self.preview is not None and (
            self.preview.note != self.original.note
            or abs(self.preview.a - self.original.a) > 1
        )

    def move(self, other):
        if other is None or not other.pinched:
            self.mover = None
            self.moving_tip = None
            return
        if self.mover != other.id:
            self.mover = other.id
            self.anchor = other.grip
            self.offset = self.preview.a - self.original.a
        self.moving_tip = other.grip
        delta = other.grip - self.anchor
        if abs(delta) < 9:
            delta = 0j
        translated = translate(self.original, self.offset + delta, self.preview.note)
        if abs(translated.a - self.preview.a) > 3:
            self.preview = translated

    def update(self, hand, t, other=None):
        if t - self.last > 0.235:
            return "cancel"
        if hand is None:
            self.lift.opening.clear()
            return "waiting"
        self.last = t
        if self.preview is None:
            if not hand.pinched or abs(hand.grip - self.origin) > 52:
                return "cancel"
            self.pointer = hand.grip
            self.progress = min(1.0, (t - self.since) / CATCH_SECONDS)
            self.lift.read([hand], t, False)
            if self.progress < 1:
                return "waiting"
            self.origin = hand.grip
            self.preview = String(self.original.a, self.original.b, self.original.note)
        state = self.lift.read([hand], t)
        if state == "release":
            return "release"
        if state == "freeze":
            return "waiting"
        self.pointer = hand.grip
        raw = self.original.note + (self.origin.imag - self.pointer.imag) / 28
        if abs(raw - self.preview.note) > 0.66:
            self.preview.note = max(KEYS.start, min(KEYS.stop - 1, round(raw)))
        self.move(other)
        return "active"
