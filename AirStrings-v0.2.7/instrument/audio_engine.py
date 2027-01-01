"""Load pre-rendered stereo piano strikes. No synthesizer DLL is needed at runtime."""

import os
import zipfile

from config import FONT_FILE

from .glide import Glide
from .note_mapper import KEYS

RATE = 44100


def render_bank():
    with zipfile.ZipFile(FONT_FILE.with_name("piano.bank")) as bank:
        return {key: bank.read(str(key)) for key in KEYS}


class Audio:
    def __init__(self):
        os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
        import pygame.mixer as mixer

        self.mixer = mixer
        mixer.init(frequency=RATE, size=-16, channels=2, buffer=256, allowedchanges=0)
        mixer.set_num_channels(34)
        mixer.set_reserved(2)
        bank = render_bank()
        self.bank = {n: mixer.Sound(buffer=pcm) for n, pcm in bank.items()}
        self.channels = [mixer.Channel(n) for n in range(2, 34)]
        self.next = 0
        self.closed = False
        self.glide = Glide(mixer, bank, self.play)

    def play(self, note, intensity, volume):
        if volume and not self.closed:
            # Heavy chords must never evict a live voice.
            channel = self.channels[self.next]
            self.next = (self.next + 1) % len(self.channels)
            channel.play(self.bank[note])
            channel.set_volume(min(1.0, volume / 100 * (0.25 + 0.75 * intensity)))

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.glide.close()
        self.mixer.quit()
