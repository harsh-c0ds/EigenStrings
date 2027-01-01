"""Instrument coordinates are independent of camera and window resolution."""

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W, H = 1280, 720
# Retain the old layout limit for importing earlier JSON files.
MIN_LENGTH = 72
# All distances are stage units. Starting and playing ranges never overlap.
PINCH_START = 96
MIN_DRAW_LENGTH = 240
MAX_STRINGS = 24
FONT_FILE = ROOT / "assets" / "TimGM6mb.sf2"
DEFAULT = ROOT / "presets" / "default.json"


@dataclass
class Settings:
    scale: str = "Chromatic"
    bass: bool = False
    live: bool = True
    sensitivity: int = 50
    pinch_sensitivity: int = 50
    settle_ms: int = 500
    volume: int = 70
    dim: int = 25
    trails: bool = True
    skeleton: bool = True
    multi: bool = False
    audition: bool = True

    @property
    def pinch(self):
        return 0.22 + 0.0028 * self.pinch_sensitivity

    @property
    def speed(self):
        return 80 - 0.68 * self.sensitivity

    @property
    def contact_radius(self):
        return 5 + 0.08 * self.sensitivity


# Stage-space hit target shared by the renderer and the gesture controller.
ADD_CENTER = complex(W - 147, 63)
ADD_SIZE = (238, 78)


def over_add(p):
    offset = p - ADD_CENTER
    return abs(offset.real) <= ADD_SIZE[0] / 2 and abs(offset.imag) <= ADD_SIZE[1] / 2
