"""Standard-library installer and startup monitor for the Windows launcher."""

import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
MARK = ENV / "eigenstrings-installed.txt"


def execute(command, log):
    # Keep the parent process alive even when a native DLL terminates the child.
    with subprocess.Popen(
        command,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    ) as child:
        for line in child.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        child.stdout.close()
        code = child.wait()
    if code:
        raise RuntimeError(
            f"{Path(command[0]).name} exited with {code} (0x{code & 0xFFFFFFFF:08X})"
        )


def launch(log, args):
    def say(msg):
        print(msg, flush=True)
        print(msg, file=log, flush=True)

    say(f"EigenStrings 0.2.8 | {sys.platform} | Python {sys.version.split()[0]}")
    if not PY.is_file():
        say("Creating a private environment...")
        execute([sys.executable, "-m", "venv", str(ENV)], log)
    required = REQUIREMENTS.read_bytes()
    if not MARK.is_file() or MARK.read_bytes() != required:
        say("Installing packages. Please stay online during the first launch.")
        execute(
            [
                PY,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "--disable-pip-version-check",
                "-r",
                REQUIREMENTS,
            ],
            log,
        )
        execute([PY, "-m", "pip", "check"], log)
        MARK.write_bytes(required)
    say("Opening the app...")
    start = time.monotonic()
    execute([PY, "-u", "-X", "faulthandler", "main.py", *args], log)
    if time.monotonic() - start < 1.6 and "--help" not in args:
        say(
            "The app exited almost immediately. If this was unexpected, try Safe_Mode.bat."
        )
        return 1
    return 0


def main():
    os.environ["PYTHONIOENCODING"] = "utf-8"
    path = ROOT / "EigenStrings-startup.log"
    if path.exists():
        try:
            path.replace(ROOT / "EigenStrings-previous.log")
        except OSError:
            pass
    with path.open("w", encoding="utf-8") as log:
        try:
            return launch(log, sys.argv[1:])
        except Exception as error:
            traceback.print_exc(file=log)
            print("EigenStrings could not start.", error)
            print(
                "If installation succeeded, try Safe_Mode.bat to isolate the camera and audio."
            )
            return 1


if __name__ == "__main__":
    sys.exit(main())
