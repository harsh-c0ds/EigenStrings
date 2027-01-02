"""EigenStrings desktop entry point."""

import argparse
import os
import sys
import traceback


def main():
    parser = argparse.ArgumentParser(description="EigenStrings 0.2.8")
    parser.add_argument("--no-camera", action="store_true")
    parser.add_argument("--camera", type=int, default=0, metavar="INDEX")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--software", action="store_true", help="Use CPU rendering")
    parser.add_argument("--gpu", action="store_true", help="Try OpenGL on Windows")
    parser.add_argument("--tracker", choices=("OpenCV", "MediaPipe"), default="OpenCV")
    parser.add_argument(
        "--backend",
        choices=("Auto", "DirectShow", "Media Foundation", "Default"),
        default="Auto",
    )
    opts = parser.parse_args()
    print("Loading the desktop interface...", flush=True)
    from PySide6.QtGui import QOpenGLContext
    from PySide6.QtWidgets import QApplication

    from config import ROOT
    from instrument.output import Output
    from ui.main_window import Window
    from ui.theme import STYLE

    app = QApplication(sys.argv[:1])
    app.setApplicationName("EigenStrings")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    audio = None
    if not opts.silent:
        try:
            audio = Output()
        except Exception:
            traceback.print_exc()
            print("No audio output. Try the default Windows playback device.")
    gl = False
    if opts.gpu and not opts.software and os.name == "nt":
        context = QOpenGLContext()
        gl = (
            context.create()
            and context.isValid()
            and context.format().version() >= (2, 0)
        )
    win = Window(
        audio,
        None if opts.no_camera else opts.camera,
        gl,
        opts.backend,
        opts.tracker,
        recovery_path=ROOT / "EigenStrings-recovery.json",
    )
    win.show()
    print("EigenStrings window opened.", flush=True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
