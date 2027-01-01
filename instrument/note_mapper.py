"""Equal temperament. A string of 480 virtual pixels corresponds to A4."""

import math

SCALES = {
    "Chromatic": tuple(range(12)),
    "C major": (0, 2, 4, 5, 7, 9, 11),
    "A minor pentatonic": (0, 2, 4, 7, 9),
    "C minor": (0, 2, 3, 5, 7, 8, 10),
}
KEYS = range(48, 89)
NAMES = "C C♯ D D♯ E F F♯ G G♯ A A♯ B".split()


def name(note):
    return NAMES[note % 12] + str(note // 12 - 1)


# Offset, rather than compress, the lowest octave so adjacent notes keep
# the doubled spacing even when their full spans would exceed the stage.
BASS_OFFSET = 560


def length_for(note):
    return 480 - (note - 69) * 12 if note > 69 else 480 * 2 ** ((69 - note) / 12)


def continuous(span):
    raw = 69 + ((480 - span) / 12 if span < 480 else 12 * math.log2(480 / span))
    return max(KEYS.start, min(KEYS.stop - 1, raw))


def pitch(length, scale, previous=None, bass=False):
    return snap(continuous(length + (BASS_OFFSET if bass else 0)), scale, previous)


def snap(raw, scale, previous=None):
    target = min(
        (n for n in KEYS if n % 12 in SCALES[scale]), key=lambda n: abs(n - raw)
    )
    # Keep a 0.18 semitone margin either side of the midpoint.
    if (
        previous in KEYS
        and previous % 12 in SCALES[scale]
        and abs(raw - previous) <= abs(raw - target) + 0.36
    ):
        return previous
    return target
