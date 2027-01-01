"""One streaming piano voice. Rate ramps carry sample phase across camera frames."""

import traceback

import numpy as np
from PySide6.QtCore import QCoreApplication, Qt, QTimer


class Voice:
    def __init__(self, bank, pitch, gain):
        self.base = round(pitch)
        self.samples = bank[self.base]
        self.rate = 2 ** ((pitch - self.base) / 12)
        self.position = 0.0
        self.gain = gain
        self.done = False

    def render(self, pitch, gain, frames=768):
        target = 2 ** ((pitch - self.base) / 12)
        speeds = np.linspace(self.rate, target, frames, endpoint=False)
        # Integrate playback rate, including the fractional position at the seam.
        offsets = speeds.cumsum()
        positions = self.position + offsets - speeds
        self.position += offsets[-1]
        self.rate = target
        idx = positions.astype(np.intp)
        frac = (positions - idx)[:, None]
        valid = idx < len(self.samples) - 1
        self.done = not valid[-1]
        idx[~valid] = 0
        data = self.samples[idx] * (1 - frac) + self.samples[idx + 1] * frac
        data[~valid] = 0
        data *= np.linspace(self.gain, gain, frames)[:, None]
        self.gain = gain
        return data.astype(np.int16).tobytes()


class Glide:
    """All mixer calls run on the GUI thread. Start each attack immediately.

    Alternate two lanes so a new pluck never waits for the old queue or
    stops a channel while its last block is still playing.
    """

    def __init__(self, mixer, bank, fallback):
        self.mixer = mixer
        self.channels = (mixer.Channel(0), mixer.Channel(1))
        self.channel = self.channels[0]
        self.bank = {
            n: np.frombuffer(pcm, np.int16).reshape((-1, 2)) for n, pcm in bank.items()
        }
        self.fallback = fallback
        self.request = None
        self.voice = None
        self.timer = QTimer()
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(5)
        self.timer.timeout.connect(self.pump)
        self.failed = False
        self.underruns = 0
        self.closed = False

    @property
    def ended(self):
        return self.voice is None and (self.closed or not self.channel.get_busy())

    def play(self, pitch, velocity, volume):
        if self.closed:
            return
        self.velocity = velocity
        self.volume = volume
        self.amplitude = 0.25 + 0.75 * velocity
        self.request = (object(), pitch, self.amplitude * volume / 100)
        if self.failed or QCoreApplication.instance() is None:
            self.fallback(round(pitch), velocity, volume)
            return
        try:
            self.voice = Voice(self.bank, pitch, self.request[2])
            self.channel = self.channels[int(self.channel is self.channels[0])]
            # play starts an attack on this call. Only sustain blocks are queued.
            self.channel.play(self.block())
            self.pump()
            if self.voice is not None:
                self.timer.start()
        except Exception:
            self.recover()

    def block(self):
        _, pitch, gain = self.request
        return self.mixer.Sound(buffer=self.voice.render(pitch, gain, 1024))

    def change(self, pitch, volume):
        if self.request:
            self.volume = volume
            self.request = (self.request[0], pitch, self.amplitude * volume / 100)

    def pump(self):
        if self.voice is None:
            return
        try:
            if self.channel.get_queue() is not None:
                return
            sound = self.block()
            if self.channel.get_busy():
                self.channel.queue(sound)
            else:
                self.underruns += 1
                self.channel.play(sound)
            if self.voice.done:
                self.timer.stop()
                self.voice = None
        except Exception:
            self.recover()

    def recover(self):
        print("[audio] Live voice failed. Using direct piano playback.", flush=True)
        traceback.print_exc()
        self.timer.stop()
        self.voice = None
        self.failed = True
        self.fallback(round(self.request[1]), self.velocity, self.volume)

    def stop(self):
        # Let any audio already sent to SDL finish naturally.
        self.timer.stop()
        self.voice = None
        self.request = None

    def close(self):
        if not self.closed:
            self.closed = True
            self.stop()
            if self.underruns:
                print(f"[audio] Refilled {self.underruns} late blocks", flush=True)
