import json
from pathlib import Path

from config import MAX_STRINGS, MIN_LENGTH, H, W

from .note_mapper import KEYS, SCALES
from .virtual_string import String


def load(path):
    path = Path(path)
    if path.stat().st_size > 100_000:
        raise ValueError("Preset too large")
    doc = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(doc, dict)
        or doc.get("version") != 1
        or doc.get("scale") not in SCALES
    ):
        raise ValueError("Unknown format or scale")
    rows = doc.get("strings")
    if not isinstance(rows, list) or len(rows) > MAX_STRINGS:
        raise ValueError("Invalid string count")
    result = []
    for row in rows:
        if (
            not isinstance(row, list)
            or len(row) != 5
            or any(type(v) not in (int, float) for v in row)
        ):
            raise ValueError("Expected x1, y1, x2, y2 and MIDI note")
        x, y, u, v, n = row
        if not (
            0 <= x <= W
            and 0 <= u <= W
            and 0 <= y <= H
            and 0 <= v <= H
            and type(n) is int
            and n in KEYS
        ):
            raise ValueError("Invalid position or note")
        if abs(complex(x - u, y - v)) < MIN_LENGTH:
            raise ValueError("String too short")
        result.append(String(complex(x, y), complex(u, v), n))
    return doc["scale"], result


def save(path, scale, strings):
    path = Path(path)
    doc = {
        "version": 1,
        "scale": scale,
        "strings": [[s.a.real, s.a.imag, s.b.real, s.b.imag, s.note] for s in strings],
    }
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        json.dump(doc, f, indent=2, allow_nan=False)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
