"""Optional asset rebuild using tinysoundfont 0.3.7 on 64-bit Python 3.12."""

import zipfile

import numpy as np

from config import FONT_FILE
from instrument.note_mapper import KEYS

RATE = 44100


def render_bank():
    from tinysoundfont import Synth

    synth = Synth(samplerate=RATE)
    patch = synth.sfload(FONT_FILE.read_bytes())
    synth.program_select(0, patch, 0, 0)
    bank = {}
    for n in KEYS:
        synth.noteon(0, n, 110)
        attack = synth.generate_simple(int(RATE * 2.35))
        synth.noteoff(0, n)
        tail = synth.generate_simple(RATE)
        pcm = (
            np.frombuffer(bytes(attack) + bytes(tail), dtype=np.float32)
            .reshape(-1, 2)
            .copy()
        )
        pcm[-RATE:] *= np.linspace(1.0, 0.0, RATE)[:, None]
        # Leave headroom for chords and soften large inter-key level differences.
        pcm *= 0.30 / max(0.08, abs(pcm).max())
        bank[n] = (pcm * 32767).astype("<i2").tobytes()
    return bank


if __name__ == "__main__":
    with zipfile.ZipFile(
        FONT_FILE.with_name("piano.bank"), "w", zipfile.ZIP_DEFLATED
    ) as z:
        for key, data in render_bank().items():
            z.writestr(str(key), data)
