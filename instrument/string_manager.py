"""Coordinate the stage and emit (string, position, intensity) strike events."""

from config import MAX_STRINGS, PINCH_START, over_add
from core.gesture_detector import Crossings, Drawing
from core.live import EndTuner, LiveDrawing, endpoint_at
from core.transition import Regrip
from core.tuning import CATCH_SECONDS, Tuner, target_at


class Instrument:
    def __init__(self, settings, on_strike, on_tune=None):
        self.on_tune = on_tune
        self.settings = settings
        self.on_strike = on_strike
        self.strings = []
        # "create" selects the custom layout. Within it "building" enables
        # successive placements, and "armed" captures the current gesture.
        self.building = False
        self.create = False
        self.armed = False
        self.travel_key = False
        self.reset()

    def reset(self):
        for s in self.strings:
            s.bend = 0
        self.draw = (LiveDrawing if self.settings.live else Drawing)(
            self.settings.settle_ms, self.settings.bass
        )
        self.sweeps = Crossings()
        self.holds = {}
        self.closed = set()
        self.mouse = None
        self.drag_source = None
        self.drag_preview = None
        self.hover = None
        self.progress = 0.0
        self.ignore_until = -1.0
        self.muted = set()
        self.regrip = None
        self.armed = self.building and not self.strings
        self.hover_latched = False
        self.tuner = None
        self.released_ids = set()
        self.block_pair = False
        self.wait_unlock = False

    def arm(self, value=True):
        self.reset()
        self.building = self.create and value
        self.armed = self.building and len(self.strings) < MAX_STRINGS

    def placed(self):
        """End just this gesture. Only a full layout ends a drawing session."""
        self.reset()
        self.armed = False
        if len(self.strings) >= MAX_STRINGS:
            self.building = False

    def lock_control(self, hands, t):
        """Point to lock. Only an intentional solo pinch can start editing again."""
        candidates = [
            h
            for h in hands
            if not h.fist
            and (
                (self.building and not h.pinched and over_add(h.index))
                or (
                    not self.building
                    and len(hands) == 1
                    and h.pinched
                    and over_add(h.grip)
                )
            )
        ]
        if not candidates or self.hover_latched:
            self.hover = None
            self.progress = 0.0
            if hands and not any(over_add(h.grip) or over_add(h.index) for h in hands):
                self.hover_latched = False
            return False
        h = candidates[0]
        point = h.index if self.building else h.grip
        if (
            not self.hover
            or self.hover[0] != h.id
            or t - self.hover[2] > 0.21
            or abs(point - self.hover[3]) > (58 if self.building else 36)
        ):
            self.hover = (h.id, t, t, point)
        self.hover = (h.id, self.hover[1], t, self.hover[3])
        self.progress = min(
            1.0, (t - self.hover[1]) / (0.55 if self.building else 0.80)
        )
        self.silence(h.id)
        if self.progress >= 1.0:
            self.arm(not self.building)
            self.hover_latched = True
            self.wait_unlock = self.building
        return True

    def edit(self, hands, t):
        """Only editor gestures enter this method. Playback has no path to add or tune."""
        if self.wait_unlock:
            if any(h.pinched for h in hands):
                return
            self.wait_unlock = False
        closed = {h.id for h in hands if h.pinched}
        self.released_ids.intersection_update(closed)
        if self.regrip:
            lost = not any(h.id in self.regrip.baseline for h in hands)
            if self.regrip.ready(hands) or (lost and t > self.ignore_until + 0.20):
                self.regrip = None
            else:
                return
        pair = len(closed) == 2
        if not closed:
            self.block_pair = False
            if self.draw.rejected:
                self.draw.reset()
        if self.block_pair:
            return
        if (
            self.tuner
            and pair
            and self.tuner.preview is None
            and (
                not self.settings.live
                or abs(hands[0].grip - hands[1].grip) <= PINCH_START
            )
            and t - self.tuner.since < CATCH_SECONDS
        ):
            # The second hand joined before the catch was confirmed.
            self.tuner = None
        if self.tuner:
            tuner = self.tuner
            hand = next((h for h in hands if h.id == tuner.owner), None)
            other = next((h for h in hands if h.id != tuner.owner), None)
            state = tuner.update(hand, t, other)
            if isinstance(tuner, EndTuner):
                self.play_during_tune(tuner, other, t)
            if state in ("release", "cancel"):
                self.tuner = None
                self.block_pair = bool(closed) and state == "release"
                self.clear_performance()
                if tuner.preview:
                    tuner.preview.live_pitch = None
                self.ignore_until = t + 0.09
                if state == "release" and tuner.changed:
                    i = self.strings.index(tuner.original)
                    if self.on_tune:
                        self.on_tune(tuner.original, tuner.preview)
                    self.strings[i] = tuner.preview
            return
        if self.draw.since is not None:
            return self.build(hands, t)
        if pair:
            # Two fingertips on separate strings are never a new span.
            left, right = (target_at(self.strings, h.grip, 18) for h in hands)
            self.sweeps = Crossings()
            if left and right and left is not right:
                self.block_pair = True
                return
            if len(self.strings) < MAX_STRINGS:
                return self.build(hands, t)
            return
        if t < self.ignore_until:
            return
        for h in hands:
            # Recheck on approach, including a pinch begun just outside
            # the string or during the short post-edit cooldown.
            if h.pinched and h.id not in self.released_ids:
                if self.settings.live:
                    # In the mirrored view the rightmost hand owns the tuning peg.
                    if any(other.grip.real > h.grip.real for other in hands):
                        continue
                    s = endpoint_at(self.strings, h.grip)
                    tuner_type = EndTuner
                else:
                    s = target_at(self.strings, h.grip, 34) or target_at(
                        self.strings, h.index, 22
                    )
                    tuner_type = Tuner
                if s:
                    self.tuner = tuner_type.catch(s, h, t)
                    if self.settings.live:
                        self.silence(h.id)
                        # Preserve the left hand's incoming stroke through pickup.
                        for targets in self.sweeps.armed.values():
                            if s in targets:
                                targets[self.tuner.sounding] = targets.pop(s)
                        self.play_during_tune(
                            self.tuner,
                            next((o for o in hands if o.id != h.id), None),
                            t,
                        )
                    else:
                        self.sweeps = Crossings()
                    return
            if h.pinched or h.fist:
                self.silence(h.id)
        # Audition with open-finger sweeps. Pinches are reserved for editing.
        self.perform([h for h in hands if not h.pinched and not h.fist], t)

    def play_during_tune(self, tuner, other, t):
        playable = [tuner.sounding if s is tuner.original else s for s in self.strings]
        self.perform([other] if other else [], t, playable)

    def add(self, s):
        if s and len(self.strings) < MAX_STRINGS:
            self.strings.append(s)
            return True
        return False

    def strike(self, s, t, u=0.5, velocity=0.75, direction=1, released=0):
        if isinstance(self.tuner, EndTuner) and self.tuner.original is s:
            s = self.tuner.sounding
        if t - s.hit < 0.048 or s in self.holds.values():
            return
        s.hit = t
        s.released = released
        s.contact = max(0.08, min(0.92, u))
        s.strength = direction * (10 + velocity * 30)
        self.on_strike(s, u, velocity)

    def nearest(self, p, radius=24, strings=None):
        candidates = []
        for s in self.strings if strings is None else strings:
            u, d = s.local(p)
            if 0.055 < u < 0.945 and abs(d) < radius and s not in self.holds.values():
                candidates.append((abs(d), s))
        return min(candidates, key=lambda x: x[0])[1] if candidates else None

    def sweep(self, key, p, t, strings=None):
        self.sweeps.sample(
            key,
            p,
            t,
            self.strings if strings is None else strings,
            self.settings.speed,
            lambda s, u, v, d: self.strike(s, t, u, v, d),
            self.settings.contact_radius,
        )

    def travel(self, value):
        if self.travel_key != value:
            self.travel_key = value
            self.reset()

    def silence(self, k):
        """Discard the whole path and any pending pull, including multi-finger history."""
        if k in self.holds:
            self.holds.pop(k).bend = 0
        self.closed.discard(k)
        for tip in (8, 12, 16, 20):
            self.sweeps.clear((k, tip))

    def clear_performance(self):
        for s in self.holds.values():
            s.bend = 0
        self.holds.clear()
        self.muted.clear()
        self.closed.clear()
        self.sweeps = Crossings()

    def build(self, hands, t):
        self.armed = True
        if not self.settings.live or not self.draw.free:
            self.clear_performance()
        baseline = self.draw.baseline.copy()
        s = self.draw.update(hands, t, self.settings.scale)
        if s and self.add(s):
            s.live_pitch = None
            self.clear_performance()
            self.placed()
            self.released_ids = {h.id for h in hands if h.pinched}
            if self.building and all(h.pinched for h in hands):
                self.regrip = Regrip(
                    baseline, {h.id: h.raw_gap for h in hands if h.raw_gap is not None}
                )
            self.ignore_until = t + 0.095
            return s
        if self.settings.live:
            if self.draw.free and self.draw.preview:
                self.perform(
                    [h for h in hands if h.id != self.draw.owner],
                    t,
                    [*self.strings, self.draw.preview],
                )
            else:
                self.clear_performance()
        if self.draw.rejected:
            # Keep rejecting until the hands relax. A dropped or reordered
            # hand during a wide downward motion is not a new pinch.
            self.block_pair = True
            self.armed = False
        elif self.draw.since is None:
            self.armed = not self.strings

    def hands(self, hands, t, allow_hover=True):
        if self.mouse is not None:
            return
        if self.travel_key:
            self.muted = {h.id for h in hands}
            return
        if self.create:
            if self.lock_control(
                hands
                if allow_hover and self.draw.since is None and not self.tuner
                else [],
                t,
            ):
                return
            if self.building:
                return self.edit(hands, t)
        self.perform(hands, t)

    def perform(self, hands, t, strings=None):
        fists = {h.id for h in hands if h.fist}
        for k in self.muted | fists:
            self.silence(k)
        # Reopening starts a new path. Seed it at the current fingertip,
        # without treating an unfolding thumb as a new pinch or pull.
        for h in hands:
            if h.id in self.muted and h.id not in fists and h.pinched:
                self.closed.add(h.id)
        self.muted = fists
        hands = [h for h in hands if h.id not in fists]
        ids = {h.id for h in hands}
        self.closed.intersection_update(ids)
        for k in list(self.holds):
            if k not in ids:
                self.holds.pop(k).bend = 0
        for key in list(self.sweeps.previous):
            # Bridge a brief missed observation only when the same track returns.
            if t - self.sweeps.previous[key][1] > 0.145:
                self.sweeps.clear(key)
        for h in hands:
            k = h.id
            if h.pinched and k not in self.closed:
                # A moving finger can momentarily look closed during a sweep.
                # Reserve a pull only for a pinch that starts close to a string.
                old = self.sweeps.previous.get((k, 8))
                s = self.nearest(h.grip, 24, strings)
                moving = (
                    old is not None
                    and 0 < t - old[1] < 0.15
                    and abs(h.index - old[0]) > 9
                )
                if s and not moving and (old is None or abs(s.local(old[0])[1]) < 25):
                    self.holds[k] = s
                    s.contact = s.local(h.grip)[0]
                self.closed.add(k)
            if h.pinched and k in self.holds:
                s = self.holds[k]
                s.bend = max(-90, min(90, s.local(h.grip)[1]))
                for tip in (8, 12, 16, 20):
                    self.sweeps.clear((k, tip))
            elif not h.pinched and k in self.holds:
                self.closed.discard(k)
                s = self.holds.pop(k, None)
                if s:
                    d = s.bend
                    s.bend = 0
                    if abs(d) >= 7:
                        self.strike(
                            s,
                            t,
                            s.contact,
                            min(1.0, abs(d) / 72),
                            1 if d > 0 else -1,
                            released=d,
                        )
            else:
                if not h.pinched:
                    self.closed.discard(k)
                for tip in (8, 12, 16, 20) if self.settings.multi else (8,):
                    self.sweep((k, tip), h.points[tip], t, strings)
