"""Keep the SDL mixer and its native callbacks outside the camera and GUI process."""

import multiprocessing as mp
import time
import traceback
from queue import Empty, Full

from instrument.audio_engine import Audio


def mix(commands, ready, finished, heartbeat):
    import faulthandler

    from PySide6.QtCore import QCoreApplication

    faulthandler.enable()
    app = QCoreApplication([])
    audio = None
    try:
        audio = Audio()
        token = 0
        ready.send(True)
        ready.close()
        while mp.parent_process().is_alive():
            heartbeat.value = time.monotonic()
            try:
                op, args = commands.get(timeout=0.003 if audio.glide.voice else 0.10)
                if op == "close":
                    break
                if op == "note":
                    audio.play(*args)
                elif op == "strike":
                    token, *args = args
                    audio.glide.play(*args)
                elif op == "bend":
                    audio.glide.change(*args)
                elif op == "stop":
                    audio.glide.stop()
            except Empty:
                pass
            audio.glide.pump()
            if token and audio.glide.ended:
                finished.value = token
                token = 0
    except Exception:
        traceback.print_exc()
    finally:
        if audio:
            audio.close()
        app.quit()


class RemoteGlide:
    def __init__(self, parent):
        self.parent = parent
        self.token = 0
        self.target = None

    @property
    def ended(self):
        if self.parent.local:
            return self.parent.local.glide.ended
        return self.parent.finished.value == self.token

    def play(self, pitch, velocity, volume):
        self.token += 1
        self.target = (pitch, volume)
        self.parent.send("strike", self.token, pitch, velocity, volume)

    def change(self, pitch, volume):
        if self.target != (pitch, volume):
            self.target = (pitch, volume)
            self.parent.send("bend", pitch, volume)

    def stop(self):
        self.parent.send("stop")
        self.target = None


class Output:
    def __init__(self):
        ctx = mp.get_context("spawn")
        self.local = None
        self.closed = False
        self.commands = ctx.Queue(128)
        self.commands.cancel_join_thread()
        read, write = ctx.Pipe(duplex=False)
        self.finished = ctx.RawValue("I", 0)
        self.heartbeat = ctx.RawValue("d", time.monotonic())
        self.proc = ctx.Process(
            target=mix,
            args=(self.commands, write, self.finished, self.heartbeat),
            name="EigenStrings piano",
            daemon=True,
        )
        self.glide = RemoteGlide(self)
        try:
            self.proc.start()
            write.close()
            if not read.poll(10) or not read.recv():
                raise RuntimeError("Audio initialization timed out")
            self.heartbeat.value = time.monotonic()
            print("[audio] Independent piano ready", flush=True)
        except Exception:
            self.fallback()
        finally:
            read.close()
            write.close()

    def release(self):
        if self.proc.pid is not None:
            if self.proc.is_alive():
                self.proc.kill()
            self.proc.join(0.5)
        self.commands.close()

    def fallback(self):
        print("[audio] Piano process unavailable. Starting local mixer.", flush=True)
        self.release()
        self.local = Audio()

    def send(self, op, *args):
        if self.closed:
            return
        if not self.local:
            if self.proc.is_alive() and time.monotonic() - self.heartbeat.value < 2:
                try:
                    self.commands.put_nowait((op, args))
                    return
                except Full:
                    if op == "bend":
                        return
            try:
                self.fallback()
            except Exception:
                self.closed = True
                traceback.print_exc()
                return
        if op == "note":
            self.local.play(*args)
        elif op == "strike":
            self.local.glide.play(*args[1:])
        elif op == "bend":
            self.local.glide.change(*args)
        else:
            self.local.glide.stop()

    def play(self, *args):
        self.send("note", *args)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.local:
            self.local.close()
        else:
            try:
                self.commands.put_nowait(("close", ()))
                self.proc.join(0.8)
            except Full:
                pass
            self.release()
