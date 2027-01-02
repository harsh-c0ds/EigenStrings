"""Qt painter primitives shared by the software and OpenGL canvases."""

from math import hypot

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from config import ADD_CENTER, ADD_SIZE, MAX_STRINGS, PINCH_START, H, W
from core.live import EndTuner, ends
from instrument.note_mapper import name

FINGERS = ("#ffba76", "#ff7baf", "#bc9dff", "#69e9ff", "#a2ffde")
WHITE = "#f6fbff"
MINT = "#8df5dc"


BONES = (
    ((0, 1, 2, 3, 4), FINGERS[0]),
    ((0, 5, 6, 7, 8), FINGERS[1]),
    ((9, 10, 11, 12), FINGERS[2]),
    ((13, 14, 15, 16), FINGERS[3]),
    ((0, 17, 18, 19, 20), FINGERS[4]),
    ((5, 9, 13, 17), WHITE),
)


def xy(p):
    return QPointF(p.real, p.imag)


def tint(c, a=1):
    q = QColor(c)
    q.setAlphaF(max(0, min(1, a)))
    return q


def pen(c, w=1, a=1):
    return QPen(tint(c, a), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def face(size, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f


def label(q, x, y, text, c=WHITE, size=15, bold=False, align=Qt.AlignCenter):
    q.setFont(face(size, bold))
    q.setPen(QColor(c))
    q.drawText(
        QRectF(x - (480 if align == Qt.AlignCenter else 0), y - 20, 960, 40),
        align | Qt.AlignVCenter,
        text,
    )


def dot(q, p, r, c, alpha=1):
    q.setPen(Qt.NoPen)
    q.setBrush(tint(c, alpha))
    q.drawEllipse(xy(p), r, r)


def halo(q, p, r, c, alpha):
    g = QRadialGradient(xy(p), r)
    for f, a in ((0, 1), (0.29, 0.48), (0.68, 0.1), (1, 0)):
        g.setColorAt(f, tint(c, alpha * a))
    q.setBrush(QBrush(g))
    q.setPen(Qt.NoPen)
    q.drawEllipse(xy(p), r, r)


def color(s):
    if (s.a + s.b).real / 2 < W / 2:
        return "#5bdeff" if s.note % 2 == 0 else "#67f6db"
    return "#bd91ff" if s.note % 2 == 0 else "#a7a4ff"


def background():
    pix = QPixmap(W, H)
    pix.fill(QColor("#090f1d"))
    q = QPainter(pix)
    halo(q, 210 + 320j, 620, "#086d83", 0.40)
    halo(q, 1080 + 360j, 700, "#5939ab", 0.43)
    for x in range(16, W, 40):
        for y in range(16, H, 40):
            q.fillRect(x, y, 2, 2, tint("#a6bbe1", 0.11))
    q.end()
    return pix


def draw_string(q, s, t, preview=False, dense=False):
    c = MINT if preview else color(s)
    k = max(0, 1 - (t - s.hit) * 2.5)
    moving = bool(s.bend) or t - s.hit < 1.3
    path = QPainterPath(xy(s.a))
    if moving:
        for i in range(1, 49):
            u = i / 48
            path.lineTo(xy(s.point(u, s.displacement(u, t))))
    else:
        path.lineTo(xy(s.b))
    q.setBrush(Qt.NoBrush)
    for width, alpha in (
        (30, 0.034),
        (20, 0.058),
        (12, 0.11),
        (7, 0.28),
        (4, 0.78),
        (1.6, 1),
    ):
        q.setPen(pen(WHITE if width < 2 else c, width * (1 + 0.37 * k), alpha))
        if (width > 5 and not s.bend) or not moving:
            q.drawLine(xy(s.a), xy(s.b))
        else:
            q.drawPath(path)
    for pt in (s.a, s.b):
        halo(q, pt, 30 if preview else 24, c, 0.77)
        dot(q, pt, 6, c)
        dot(q, pt, 3.3, WHITE)
        if preview:
            q.setBrush(Qt.NoBrush)
            q.setPen(pen(c, 1.6))
            q.drawEllipse(xy(pt), 14, 14)
    center = (s.a + s.b) / 2
    x = min(W - 35, max(35, center.real))
    y = center.imag - 30
    if y < 24:
        y += 62
    if abs((s.a - s.b).real) < 55:
        x = x + 42 if x < W - 78 else x - 42
    if dense and abs(s.b.real - s.a.real) > 600:
        # Keep note tags off the next row of a long, staggered bank.
        a, b = ends(s)
        if a.real < 90:
            x, y = a.real - 42, a.imag
        elif b.real > W - 90:
            x, y = b.real + 42, b.imag
    w = 76 if preview else 56
    r = QRectF(x - w / 2, y - 15, w, 30)
    q.setBrush(tint("#090e1b", 0.86))
    q.setPen(pen(c, 1, 0.28 + 0.5 * k))
    q.drawRoundedRect(r, 10, 10)
    label(
        q, x, y, name(s.note), WHITE if k or preview else c, 19 if preview else 16, True
    )


def draw_hands(q, hands, fx, t, settings, muted):
    if settings.trails:
        for (_, i), trail in fx.trails.items():
            for (p, stamp), (b, _) in zip(trail, list(trail)[1:]):
                a = max(0, 1 - (t - stamp) / 0.255)
                q.setPen(pen(FINGERS[i], 1 + a * 3, a * 0.9))
                q.drawLine(xy(p), xy(b))
    for h in hands:
        pts = h.points
        if settings.skeleton:
            for chain, c in BONES:
                path = QPainterPath(xy(pts[chain[0]]))
                for joint in chain[1:]:
                    path.lineTo(xy(pts[joint]))
                q.setPen(pen(c, 1.7, 0.6))
                q.setBrush(Qt.NoBrush)
                q.drawPath(path)
        if h.id in muted:
            # Keep the location visible even in a closed fist or with skeletons off.
            amber = "#ffd291"
            center = sum(pts[k] for k in (0, 5, 9, 13, 17)) / 5
            halo(q, center, 40, amber, 0.44)
            q.setBrush(Qt.NoBrush)
            q.setPen(pen(amber, 2.4))
            q.drawEllipse(xy(center), 22, 22)
            x = min(W - 56, max(56, center.real))
            y = max(24, min(H - 24, center.imag - 49))
            q.setBrush(tint("#201b1a", 0.95))
            q.setPen(pen(amber, 1.3))
            q.drawRoundedRect(QRectF(x - 46, y - 15, 92, 30), 12, 12)
            label(q, x, y, "MUTED", amber, 15, True)
            continue
        for i, tip in enumerate((4, 8, 12, 16, 20)):
            p = pts[tip]
            halo(q, p, 19, FINGERS[i], 0.8)
            dot(q, p, 5 if i == 1 else 3.8, FINGERS[i])
            dot(q, p, 2.4, WHITE)
            if not h.pinched and (i == 1 or (i > 1 and settings.multi)):
                q.setBrush(Qt.NoBrush)
                q.setPen(pen(WHITE, 1.45, 0.88))
                q.drawEllipse(xy(p), 10, 10)
        if h.pinched:
            q.setBrush(Qt.NoBrush)
            q.setPen(pen(MINT, 2))
            q.drawEllipse(xy(h.grip), 17, 17)


def draw_bursts(q, fx, t):
    for p, start, c, v in fx.bursts:
        age = (t - start) / 0.48
        if 0 <= age < 1:
            r = 10 + (1 - (1 - age) ** 2) * (45 + v * 62)
            halo(q, p, 66, c, 0.66 * (1 - age))
            q.setBrush(Qt.NoBrush)
            q.setPen(pen(c, 1.8, (1 - age) ** 2))
            q.drawEllipse(xy(p), r, r)
    for p, start, c, velocity, life in fx.sparks:
        age = t - start
        if 0 <= age < life:
            pos = p + velocity * age + 210j * age**2
            q.setPen(pen(c, 2, 1 - age / life))
            q.drawLine(xy(pos), xy(pos - 0.018 * velocity))


def draw_tool(q, ins):
    x, y = ADD_CENTER.real, ADD_CENTER.imag
    w, h = ADD_SIZE
    editing = ins.building
    accent = MINT if editing else "#c9b8ff"
    dark = "#112f33" if editing else "#272142"
    # The progress ring surrounds the padlock so the fingertip can stay anywhere
    # inside the same generous target, without obscuring all its feedback.
    q.setBrush(tint(dark, 0.97))
    q.setPen(pen(accent, 1.6, 0.81))
    q.drawRoundedRect(QRectF(x - w / 2, y - h / 2, w, h), 19, 19)
    cx = x - w / 2 + 40
    cy = y
    q.setBrush(Qt.NoBrush)
    q.setPen(pen(accent, 3, 0.2))
    q.drawEllipse(QPointF(cx, cy), 24, 24)
    q.setPen(pen(accent, 3.8))
    q.drawArc(QRectF(cx - 24, cy - 24, 48, 48), 90 * 16, -int(360 * 16 * ins.progress))
    q.setPen(pen(accent, 2.4))
    q.drawArc(QRectF(cx - 6, cy - 12, 12, 16), 0, 180 * 16)
    q.drawLine(QPointF(cx - 6, cy - 4), QPointF(cx - 6, cy))
    q.drawLine(QPointF(cx + 6, cy - 4), QPointF(cx + 6, cy))
    q.setBrush(tint(accent))
    q.setPen(Qt.NoPen)
    q.drawRoundedRect(QRectF(cx - 10, cy - 3, 20, 14), 3, 3)
    dot(q, complex(cx, cy + 3), 2.3, dark)
    label(
        q,
        cx + 36,
        y - 11,
        "Lock & play" if editing else "Unlock to edit",
        accent,
        19,
        True,
        Qt.AlignLeft,
    )
    label(
        q,
        cx + 36,
        y + 13,
        "Point here  ·  0.55 s" if editing else "Solo pinch  ·  0.8 s",
        "#d2dced",
        14,
        False,
        Qt.AlignLeft,
    )
    count = len(ins.strings)
    q.setPen(pen(accent, 1.1, 0.4))
    q.setBrush(tint("#0b1220", 0.92))
    q.drawRoundedRect(QRectF(W / 2 - 116, 18, 232, 40), 20, 20)
    dot(q, complex(W / 2 - 93, 38), 4, accent)
    state = "EDITING" if editing else "LOCKED"
    label(
        q,
        W / 2 + 6,
        38,
        f"{state}    /    {count} string" + ("s" if count != 1 else ""),
        accent,
        15,
        True,
    )


def draw_tuner(q, tuner):
    p = tuner.pointer
    c = "#ffda91"
    q.setBrush(Qt.NoBrush)
    q.setPen(pen(c, 3, 0.25))
    q.drawEllipse(xy(p), 25, 25)
    q.setPen(pen(c, 3.5))
    q.drawArc(
        QRectF(p.real - 25, p.imag - 25, 50, 50),
        90 * 16,
        -int(360 * 16 * tuner.progress),
    )
    x = p.real + (123 if p.real < W - 215 else -123)
    y = min(H - 104, max(110, p.imag))
    q.setPen(pen(c, 1.4, 0.78))
    q.setBrush(tint("#1f1b1b", 0.97))
    q.drawRoundedRect(QRectF(x - 82, y - 38, 164, 76), 16, 16)
    if tuner.preview:
        d = tuner.preview.note - tuner.original.note
        label(q, x, y - 12, f"{name(tuner.preview.note)}   {d:+d}", c, 23, True)
        label(
            q,
            x,
            y + 14,
            "Higher  ←   →  Lower" if isinstance(tuner, EndTuner) else "Tune  ↑  ↓",
            WHITE,
            14,
            True,
        )
        if tuner.moving_tip is not None:
            move = tuner.moving_tip
            q.setPen(pen(MINT, 2.4))
            q.setBrush(Qt.NoBrush)
            q.drawEllipse(xy(move), 24, 24)
            tagx = min(W - 56, max(56, move.real))
            tagy = move.imag - 51 if move.imag > 90 else move.imag + 51
            q.setBrush(tint("#103536", 0.97))
            q.drawRoundedRect(QRectF(tagx - 44, tagy - 16, 88, 32), 14, 14)
            label(q, tagx, tagy, "Move", MINT, 15, True)
    else:
        label(q, x, y - 12, name(tuner.original.note), c, 22, True)
        label(q, x, y + 14, "Hold to tune", WHITE, 14)


def draw_readiness(q, draw):
    mid = (draw.preview.a + draw.preview.b) / 2
    x = min(W - 94, max(94, mid.real))
    y = mid.imag + 44 if mid.imag < H - 145 else mid.imag - 81
    text = "Ready" if draw.locked else "Hold steady"
    if draw.early is not None:
        text = "Pinch again"
    elif draw.lift.opening:
        text = "Releasing"
    c = MINT if draw.locked else "#ffda91"
    q.setPen(pen(c, 1.3, 0.8))
    q.setBrush(tint("#0b1220", 0.96))
    q.drawRoundedRect(QRectF(x - 81, y - 21, 162, 42), 16, 16)
    q.setBrush(Qt.NoBrush)
    q.setPen(pen(c, 3, 0.18))
    q.drawEllipse(QPointF(x - 57, y), 11, 11)
    q.setPen(pen(c, 3.2))
    q.drawArc(QRectF(x - 68, y - 11, 22, 22), 90 * 16, -int(360 * 16 * draw.progress))
    label(q, x + 11, y, text, c, 16, True)


def calibration_overlay(q, task, t):
    x = W / 2
    accent = MINT if task.count == 2 else "#ffcf8e"
    q.setBrush(tint("#091425", 0.97))
    q.setPen(pen(accent, 1.4, 0.85))
    q.drawRoundedRect(QRectF(x - 350, 30, 700, 140), 22, 22)
    label(q, x, 57, f"PINCH CALIBRATION    /    {task.step + 1} OF 2", accent, 14, True)
    label(
        q,
        x,
        90,
        "Open both hands and spread your fingers"
        if task.step
        else "Pinch thumb and index on both hands",
        WHITE,
        22,
        True,
    )
    label(
        q,
        x,
        120,
        "Hold steady    /    Esc to cancel"
        if task.count == 2
        else "Show both hands, wrists visible    /    Esc to cancel",
        accent,
        15,
    )
    q.setPen(pen(WHITE, 5, 0.16))
    q.drawLine(QPointF(x - 292, 148), QPointF(x + 292, 148))
    q.setPen(pen(accent, 5))
    q.drawLine(QPointF(x - 292, 148), QPointF(x - 292 + 584 * task.progress(t), 148))


class Renderer:
    def __init__(self):
        self.grid = background()
        self.vignette = QRadialGradient(W / 2, H / 2, hypot(W / 2, H / 2))
        self.vignette.setColorAt(0, tint("#020712", 0))
        self.vignette.setColorAt(1, tint("#020712", 0.54))
        self.shade = QLinearGradient(0, 0, 0, H)
        for f, a in ((0, 0.45), (0.16, 0), (0.80, 0), (1, 0.58)):
            self.shade.setColorAt(f, tint("#060914", a))

    def paint(self, q, app, t):
        q.setRenderHint(QPainter.Antialiasing)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        area = QRectF(0, 0, W, H)
        if app.frame is None:
            q.drawPixmap(0, 0, self.grid)
        else:
            q.drawImage(area, app.frame)
            q.fillRect(area, tint("#05081a", app.cfg.dim / 100))
            q.fillRect(area, self.vignette)
        q.fillRect(area, self.shade)
        ins = app.ins
        for s in ins.strings:
            if ins.drag_source is s:
                draw_string(q, ins.drag_preview, t, True)
            elif ins.tuner and ins.tuner.original is s:
                draw_string(
                    q, ins.tuner.preview or getattr(ins.tuner, "sounding", s), t, True
                )
            else:
                draw_string(q, s, t, dense=len(ins.strings) >= 10)
        if ins.draw.preview:
            draw_string(q, ins.draw.preview, t, True)
        draw_bursts(q, app.fx, t)
        draw_hands(q, app.hands, app.fx, t, app.cfg, ins.muted)
        if app.calibration:
            calibration_overlay(q, app.calibration, t)
            return
        if ins.tuner:
            draw_tuner(q, ins.tuner)
        if ins.settings.live and ins.draw.anchor is not None and not ins.draw.preview:
            dot(q, ins.draw.anchor, 6, MINT)
            dot(q, ins.draw.anchor, 3.3, WHITE)
        if ins.draw.preview and ins.mouse is None:
            draw_readiness(q, ins.draw)
        # A local cue at the hands stays visible even with the controls hidden.
        ready = (
            ins.building
            and len(app.hands) == 2
            and len(ins.strings) < MAX_STRINGS
            and not (
                ins.tuner
                or ins.draw.preview
                or (ins.settings.live and ins.draw.free)
                or ins.block_pair
                or ins.regrip
                or ins.travel_key
                or ins.wait_unlock
                or ins.progress
                or ins.mouse is not None
            )
            and (
                ins.draw.since is not None
                or abs(app.hands[0].grip - app.hands[1].grip) <= PINCH_START
            )
        )
        if ready:
            a, b = (h.grip for h in app.hands)
            center = (a + b) / 2
            q.setPen(pen(MINT, 2.4, 0.85))
            q.drawLine(xy(a), xy(b))
            for point in (a, b):
                dot(q, point, 5, MINT)
            x = max(80, min(W - 80, center.real))
            y = center.imag - 50 if center.imag > 95 else center.imag + 55
            q.setPen(pen(MINT, 1.3, 0.8))
            q.setBrush(tint("#103536", 0.96))
            q.drawRoundedRect(QRectF(x - 72, y - 17, 144, 34), 15, 15)
            label(
                q,
                x,
                y,
                "Stretch apart" if ins.draw.since is not None else "Pinch now",
                MINT,
                16,
                True,
            )
        if app.clean:
            return
        if ins.create:
            draw_tool(q, ins)
        status = app.camera_status
        dot(q, complex(35, 34), 4, MINT if app.frame is not None else "#a4afc8")
        label(q, 49, 34, status, "#e1e9fa", 15, True, Qt.AlignLeft)
        count = len(ins.strings)
        text = f"{count} string" + ("s" if count != 1 else "")
        q.setFont(face(15, True))
        q.setPen(QColor("#ccd5eb"))
        if not ins.create:
            q.drawText(
                QRectF(W - 255, 16, 224, 36), Qt.AlignRight | Qt.AlignVCenter, text
            )
        if not count and not ins.draw.preview and ins.armed and app.frame is None:
            label(q, W / 2, 320, "Draw your first string", WHITE, 29, True)
            label(
                q,
                W / 2,
                361,
                "Start with both pinches close together, or drag with the mouse.",
                "#c2d0e7",
                17,
            )
        if ins.travel_key:
            helptext = "Hands muted    /    Release Shift to resume"
        elif ins.progress:
            helptext = (
                "Keep pointing to lock the strings"
                if ins.building
                else "Hold your pinch to unlock editing"
            )
        elif ins.wait_unlock:
            helptext = "Open your fingers to resume editing"
        elif ins.drag_source:
            helptext = "Drag to move    /    Scroll to tune    /    Release to keep"
        elif ins.tuner:
            if ins.tuner.preview is None:
                helptext = "Keep pinching until the gold ring fills"
            elif isinstance(ins.tuner, EndTuner):
                helptext = "Right hand changes length    /    Pluck with your left    /    Release right to save"
            elif ins.tuner.moving_tip is None:
                helptext = "Move up or down to tune    /    Pinch with your other hand to move the string"
            else:
                helptext = "Gold hand tunes    /    Mint hand moves    /    Release the gold pinch to save both"
        elif ins.muted:
            helptext = (
                "Move freely    /    Open your hand beside the target, then pluck"
            )
        elif ins.draw.rejected:
            helptext = "Too far apart    /    Open both hands, bring them close and pinch again"
        elif ins.block_pair:
            helptext = (
                "Relax your hands    /    Point at Lock & play for two-handed playing"
            )
        elif ins.regrip:
            helptext = "String placed    /    Relax your hands and start close together"
        elif ins.building and ins.draw.preview:
            if ins.mouse is not None:
                helptext = "Release to place"
            else:
                n = name(ins.draw.preview.note)
                if ins.draw.early is not None:
                    helptext = "Close your fingers to continue    /    Keep them open to cancel"
                elif ins.settings.live:
                    if not ins.draw.free:
                        helptext = "Open your left pinch to anchor    /    Keep the right pinch closed"
                    elif ins.draw.locked:
                        helptext = "Pluck with your left    /    Tune with your right    /    Release right to place"
                    else:
                        helptext = "Keep your right pinch until Ready    /    Sweep with your left to pluck"
                elif ins.draw.locked:
                    helptext = f"{n} ready    /    Open either pinch to place, or keep adjusting"
                else:
                    helptext = (
                        f"Hold {n} steady until Ready appears    /    Esc to cancel"
                    )
        elif ins.building and ins.draw.since is not None:
            helptext = (
                "Open your left pinch and stretch right to the first note"
                if ins.settings.live
                else "Hold both pinches and stretch to the first note"
            )
        elif t < app.notice_until:
            helptext = app.notice
        elif ins.building:
            if ins.settings.live:
                helptext = (
                    "Start with two close pinches    /    Pinch the right end to tune    /    P to calibrate"
                    if count
                    else "Pinch both hands close together    /    Open the left and stretch right    /    P to calibrate"
                )
            elif not count:
                helptext = "Start close and stretch apart    /    Wait for Ready before releasing"
            else:
                helptext = (
                    "Start close to draw    /    Pinch a string to tune    /    Point at Lock & play"
                    if count < MAX_STRINGS
                    else "Layout full    /    Pinch one string to tune    /    Right-click to remove"
                )
        elif ins.create:
            helptext = (
                "Sweep or pull to play    /    Fist to skip strings    /    A to edit"
            )
        else:
            helptext = "Sweep to play    /    Fist to skip strings    /    P to calibrate pinches"
        q.setFont(face(15))
        w = q.fontMetrics().horizontalAdvance(helptext) + 40
        q.setBrush(tint("#0b1120", 0.87))
        q.setPen(pen("#acbfe2", 1, 0.21))
        r = QRectF((W - w) / 2, H - 65, w, 40)
        q.drawRoundedRect(r, 20, 20)
        q.setPen(QColor(MINT if t < app.notice_until else "#d3dcef"))
        q.drawText(r, Qt.AlignCenter, helptext)
