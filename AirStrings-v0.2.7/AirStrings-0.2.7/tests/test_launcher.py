import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import launch


class Startup(unittest.TestCase):
    def test_child_error_retained(self):
        log = io.StringIO()
        with (
            redirect_stdout(io.StringIO()),
            self.assertRaisesRegex(RuntimeError, "0x00000007"),
        ):
            launch.execute(
                [sys.executable, "-c", 'print("failed module"); raise SystemExit(7)'],
                log,
            )
        self.assertIn("failed module", log.getvalue())

    def test_fast_exit(self):
        with (
            patch.object(launch, "PY", Path(sys.executable)),
            patch.object(launch, "MARK", launch.REQUIREMENTS),
            patch.object(launch, "execute") as run,
            redirect_stdout(io.StringIO()),
        ):
            log = io.StringIO()
            status = launch.launch(log, ["--no-camera", "--silent", "--software"])
            self.assertEqual(status, 1)
            self.assertIn("Safe_Mode", log.getvalue())
            self.assertEqual(
                run.call_args.args[0][-3:], ["--no-camera", "--silent", "--software"]
            )

    def test_safe_window(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication

        import main
        from ui.main_window import Window

        app = QApplication.instance() or QApplication([])
        argv = ["main.py", "--silent", "--no-camera", "--software"]
        opened = []

        def check():
            for w in app.topLevelWidgets():
                if isinstance(w, Window) and w.isVisible():
                    opened.append((w.audio, w.camera))
                    w.close()
            app.quit()

        with (
            patch.object(sys, "argv", argv),
            patch.object(main, "__name__", "main"),
            patch("PySide6.QtWidgets.QApplication", return_value=app),
        ):
            QTimer.singleShot(100, check)
            self.assertEqual(main.main(), 0)
        self.assertEqual(opened, [(None, None)])
