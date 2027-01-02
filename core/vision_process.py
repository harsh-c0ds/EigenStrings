"""One local detector per process. Only one RGB frame can be outstanding."""

import multiprocessing as mp
import traceback

SHAPE = (432, 768, 3)


def run_model(name, pipe, buffer):
    import faulthandler

    import cv2
    import numpy as np

    faulthandler.enable()
    cv2.setNumThreads(2)
    cv2.ocl.setUseOpenCL(False)
    model = None
    try:
        if name == "OpenCV":
            from core.opencv_hands import OpenCVHands

            model = OpenCVHands()
        else:
            from core.hand_tracker import Detector

            model = Detector()
        frame = np.frombuffer(buffer, np.uint8).reshape(SHAPE)
        while pipe.recv():
            # The parent waits for this response before writing the next frame.
            pipe.send(model(frame))
    except (EOFError, BrokenPipeError):
        pass
    except Exception as exc:
        traceback.print_exc()
        try:
            pipe.send(f"{type(exc).__name__}: {exc}")
        except (BrokenPipeError, OSError):
            pass
    finally:
        if model is not None:
            model.close()
        pipe.close()


class IsolatedDetector:
    def __init__(self, name):
        import numpy as np

        ctx = mp.get_context("spawn")
        self.conn, remote = ctx.Pipe()
        buffer = ctx.RawArray("B", 432 * 768 * 3)
        self.frame = np.frombuffer(buffer, np.uint8).reshape(SHAPE)
        self.process = ctx.Process(
            target=run_model,
            args=(name, remote, buffer),
            name="EigenStrings tracker",
            daemon=True,
        )
        self.process.start()
        remote.close()
        self.timeout = 22.0
        self.closed = False

    def __call__(self, rgb):
        self.frame[:] = rgb
        try:
            self.conn.send(True)
            if not self.conn.poll(self.timeout):
                raise TimeoutError("Hand tracking stalled")
            result = self.conn.recv()
        except (EOFError, OSError) as exc:
            self.process.join(0.1)
            raise RuntimeError(
                f"Tracker disconnected (exit {self.process.exitcode})"
            ) from exc
        if isinstance(result, str):
            raise RuntimeError(result)
        self.timeout = 3.0
        return result

    def interrupt(self):
        try:
            if not self.closed and self.process.is_alive():
                self.process.terminate()
        except (ValueError, OSError):
            pass

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.conn.close()
        self.process.join(0.25)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(0.4)
        if not self.process.is_alive():
            self.process.close()
