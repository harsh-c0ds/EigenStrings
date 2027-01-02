import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QWidget

from config import H, W
from graphics.renderer import MINT, Renderer, face, pen
from instrument.note_mapper import KEYS, name


def brand_icon():
    pix = QPixmap(256, 256)
    pix.fill(Qt.transparent)
    q = QPainter(pix)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(4, 4)
    gradient = QLinearGradient(0, 0, 60, 64)
    gradient.setColorAt(0, QColor("#9cffe0"))
    gradient.setColorAt(0.55, QColor("#66e0f9"))
    gradient.setColorAt(1, QColor("#b195ff"))
    q.setPen(Qt.NoPen)
    q.setBrush(gradient)
    q.drawRoundedRect(QRectF(1, 1, 62, 62), 16, 16)
    ink = "#091622"
    q.setPen(pen(ink, 4.6))
    q.drawLine(16, 16, 16, 48)
    for y, end in [(16, 48), (32, 42), (48, 48)]:
        path = QPainterPath()
        path.moveTo(16, y)
        path.cubicTo(27, y - 11, end - 12, y + 11, end, y)
        q.drawPath(path)
        q.setBrush(QColor(ink))
        q.drawEllipse(QRectF(end - 1.6, y - 1.6, 3.2, 3.2))
    q.end()
    return QIcon(pix)


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(38, 38)
        self.icon = brand_icon()

    def paintEvent(self, e):
        q = QPainter(self)
        self.icon.paint(q, self.rect())
        q.end()


class Keyboard(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setMinimumSize(300, 54)
        self.setMaximumWidth(590)
        self.setCursor(Qt.PointingHandCursor)
        self.last = {}
        self.keys = []
        self.base = 60

    def play(self, n):
        if not self.base <= n <= self.base + 24:
            self.base = 48 if n < 60 else 64
        self.last[n] = time.monotonic()
        self.update()

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        self.keys = []
        now = time.monotonic()
        w = self.width() / 15
        h = self.height()
        i = 0
        for n in range(self.base, min(KEYS.stop, self.base + 25)):
            black = n % 12 in (1, 3, 6, 8, 10)
            r = (
                QRectF(i * w - 0.32 * w, 0, w * 0.64, h * 0.59)
                if black
                else QRectF(i * w + 1, 0, w - 2, h)
            )
            self.keys.append((black, n, r))
            if not black:
                i += 1
        self.keys.sort()
        for black, n, r in self.keys:
            active = now - self.last.get(n, -100) < 0.44
            q.setBrush(QColor(MINT if active else ("#101628" if black else "#c6d1e5")))
            q.setPen(Qt.NoPen)
            q.drawRoundedRect(r, 3, 3)
            if not black and n % 12 == 0:
                q.setFont(face(10, True))
                q.setPen(QColor("#344362"))
                q.drawText(
                    r.adjusted(0, 0, 0, -4), Qt.AlignBottom | Qt.AlignHCenter, name(n)
                )
        q.end()

    def mousePressEvent(self, event):
        for _, n, r in reversed(self.keys):
            if n in KEYS and r.contains(event.position()):
                self.owner.sound(n, 0.78)
                return


class Stage:
    def setup(self, owner):
        self.owner = owner
        self.graphics = Renderer()
        self.setMouseTracking(True)
        self.setMinimumSize(320, 180)
        self.setCursor(Qt.CrossCursor)

    def transform(self):
        scale = min(self.width() / W, self.height() / H)
        return scale, (self.width() - W * scale) / 2, (self.height() - H * scale) / 2

    def render_stage(self):
        q = QPainter(self)
        q.fillRect(self.rect(), QColor("#080e1a"))
        scale, x, y = self.transform()
        q.translate(x, y)
        q.scale(scale, scale)
        q.setClipRect(0, 0, W, H)
        try:
            self.graphics.paint(q, self.owner, time.monotonic())
        finally:
            # A failed frame must never leave a painter on the Qt backing store.
            q.end()

    def pos_at(self, event):
        scale, x, y = self.transform()
        p = event.position()
        return complex((p.x() - x) / scale, (p.y() - y) / scale)

    def wheelEvent(self, e):
        delta = e.angleDelta().y()
        if delta:
            self.owner.tune(self.pos_at(e), 1 if delta > 0 else -1)

    def mousePressEvent(self, e):
        p = self.pos_at(e)
        if 0 <= p.real <= W and 0 <= p.imag <= H:
            self.owner.press(p, e.button())

    def mouseMoveEvent(self, e):
        self.owner.move_pointer(self.pos_at(e))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.owner.release(self.pos_at(e))


class SoftwareStage(Stage, QWidget):
    def paintEvent(self, e):
        self.render_stage()


class GLStage(Stage, QOpenGLWidget):
    def paintGL(self):
        self.render_stage()
