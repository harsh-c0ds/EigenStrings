"""Publish the preview independently of hand detection. Never queue stale frames."""

import os
import threading
import time
import traceback


def crop(frame):
    h, w = frame.shape[:2]
    width, height = min(w, h * 16 // 9), min(h, w * 9 // 16)
    x, y = (w - width) // 2, (h - height) // 2
    return frame[y : y + height, x : x + width]


def backends(preference, windows):
    if preference != "Auto":
        return (preference,)
    return ("DirectShow", "Media Foundation") if windows else ("Default",)


def detector(name):
    from core.vision_process import IsolatedDetector

    return IsolatedDetector(name)


class Inference(threading.Thread):
    def __init__(self, preference):
        super().__init__(daemon=True, name="EigenStrings hands")
        self.ready = threading.Event()
        self.stopping = threading.Event()
        self.pending = None
        self.result = None
        self.status = "Starting tracking"
        self.active_model = None
        self.preference = preference
        self.engine = None
        self.error = ""

    def submit(self, frame):
        self.pending = frame
        self.ready.set()

    def run(self):
        import cv2

        order = (
            ("OpenCV", "MediaPipe")
            if self.preference == "OpenCV"
            else ("MediaPipe", "OpenCV")
        )
        for choice in order:
            if self.stopping.is_set():
                return
            model = None
            try:
                self.status = f"Loading {choice}"
                print(f"[hands] {self.status}", flush=True)
                model = detector(choice)
                self.active_model = model
                last = -1
                while not self.stopping.is_set():
                    self.ready.wait()
                    self.ready.clear()
                    if self.stopping.is_set():
                        return
                    stamp, rgb = self.pending
                    if stamp <= last:
                        continue
                    last = stamp
                    small = cv2.resize(rgb, (768, 432), interpolation=cv2.INTER_LINEAR)
                    landmarks = model(small)
                    if self.engine != choice:
                        print(f"[hands] {choice} ready", flush=True)
                    self.engine = choice
                    self.status = choice
                    self.result = (stamp, landmarks)
            except Exception as exc:
                if self.stopping.is_set():
                    return
                self.result = None
                self.engine = None
                self.error = f"{choice}: {type(exc).__name__}: {exc}"
                print(f"[hands] {self.error}", flush=True)
                traceback.print_exc()
            finally:
                self.active_model = None
                if model is not None:
                    try:
                        model.close()
                    except Exception:
                        traceback.print_exc()
        self.status = "Tracker failed · see Settings"

    def stop(self):
        self.stopping.set()
        self.ready.set()
        if self.ident is not None:
            self.join(timeout=0.55)
            model = self.active_model
            if self.is_alive() and model is not None:
                model.interrupt()
                self.join(timeout=0.35)


class Camera(threading.Thread):
    def __init__(self, index, backend="Auto", tracking="OpenCV"):
        super().__init__(daemon=True, name="EigenStrings video")
        self.index = index
        self.backend = backend
        self.stop_event = threading.Event()
        self.latest = None
        self.inference = Inference(tracking)
        self.status = "Opening camera"
        self.error = ""
        self.active = ""
        self.started = time.monotonic()

    def read_stream(self, cv2, name):
        api = {
            "Default": cv2.CAP_ANY,
            "DirectShow": cv2.CAP_DSHOW,
            "Media Foundation": cv2.CAP_MSMF,
        }[name]
        self.status = f"Opening camera {self.index} · {name}"
        print("[video]", self.status, flush=True)
        cam = cv2.VideoCapture(self.index, api)
        try:
            if not cam.isOpened():
                raise OSError("Could not open this device")
            # Keep the camera's native supported format. Convert only on our side.
            misses = 0
            active = False
            while not self.stop_event.is_set():
                ok, frame = cam.read()
                if not ok or frame is None or not frame.size:
                    misses += 1
                    if misses >= 18:
                        raise OSError("Camera opened but returned no frames")
                    self.stop_event.wait(0.055)
                    continue
                stamp = time.monotonic()
                misses = 0
                frame = crop(frame)
                if frame.shape[1] > 1280:
                    frame = cv2.resize(frame, (1280, 720))
                rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                self.latest = (stamp, rgb)
                if not active:
                    self.active = name
                    self.error = ""
                    self.status = "Live"
                    print(
                        f"[video] Camera {self.index} {name} live at {rgb.shape[1]}x{rgb.shape[0]}",
                        flush=True,
                    )
                    if self.inference.ident is None:
                        self.inference.start()
                    active = True
                self.inference.submit(self.latest)
        finally:
            cam.release()

    def run(self):
        try:
            import cv2

            cv2.setNumThreads(min(4, os.cpu_count() or 2))
            failures = []
            for name in backends(self.backend, os.name == "nt"):
                if self.stop_event.is_set():
                    return
                try:
                    self.read_stream(cv2, name)
                    return
                except Exception as exc:
                    failures.append(f"{name}: {exc}")
                    self.error = " | ".join(failures)
                    print("[video]", self.error, flush=True)
                    traceback.print_exc()
            self.status = "Camera unavailable · see Settings"
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = "Video error · see Settings"
            traceback.print_exc()
        finally:
            self.inference.stop()

    def stop(self):
        self.stop_event.set()
        self.join(timeout=1.2)
