import time
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from config import DEFAULT, MAX_STRINGS, Settings, over_add
from core.calibration import Calibration
from core.camera import Camera
from core.hand_tracker import Tracker
from core.live import double_span
from core.tuning import target_at, translate
from graphics.effects import Effects
from graphics.renderer import color
from instrument import presets
from instrument.note_mapper import KEYS, name
from instrument.string_manager import Instrument
from instrument.virtual_string import String
from ui.settings import options
from ui.widgets import GLStage, Keyboard, Logo, SoftwareStage


def button(text, action=None, style="", tip=""):
    b = QPushButton(text)
    b.setFocusPolicy(Qt.NoFocus)
    if action:
        b.clicked.connect(action)
    b.setObjectName(style)
    b.setToolTip(tip)
    return b


def caption(text, style="faint"):
    w = QLabel(text)
    w.setObjectName(style)
    return w


class Window(QWidget):
    def __init__(
        self,
        audio,
        camera_index=0,
        gl=False,
        backend="Auto",
        tracking="OpenCV",
        recovery_path=None,
    ):
        super().__init__()
        self.setWindowTitle("EigenStrings   ·   Studio 0.2.8")
        self.setMinimumSize(900, 600)
        screen = self.screen().availableGeometry()
        width = min(1280, screen.width() - 60, int((screen.height() - 202) * 16 / 9))
        self.resize(
            max(900, width),
            min(screen.height() - 60, max(600, int(width * 9 / 16) + 151)),
        )
        self.audio = audio
        self.cfg = Settings()
        self.fx = Effects()
        self.ins = Instrument(self.cfg, self.on_strike, self.on_tune)
        self.cfg.scale, self.ins.strings = presets.load(DEFAULT)
        self.notice = ""
        self.notice_until = 0
        self.clean = False
        self.paused = False
        self.camera = None
        self.calibration = None
        self.camera_index = camera_index if camera_index is not None else 0
        self.backend = backend
        self.tracking = tracking
        self.last_observation = -1.0
        self.camera_detail = ""
        self.camera_status = "Camera off"
        self.last_frame = -1.0
        self.frame = None
        self.hands = []
        self.tracker = Tracker()
        self.auditioned = None
        self.sounding = None
        self.last_preview = -1.0
        self.last_key = -1.0
        self.history = []
        # Each tab owns its layout, musical scale and undo stack.
        self.workspaces = {True: ("Chromatic", [], [])}
        self.resume_drawing = True
        self.recovery_path = recovery_path
        self.recovery_key = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.bar = self.header()
        layout.addWidget(self.bar)
        self.stage = (GLStage if gl else SoftwareStage)()
        self.stage.setup(self)
        layout.addWidget(self.stage, 1)
        self.dock = self.footer()
        layout.addWidget(self.dock)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.safe_tick)
        self.timer.start(16)
        if camera_index is not None:
            self.toggle_camera()
        if not audio:
            self.toast("Audio unavailable   /   Visual mode", 5)

    def header(self):
        bar = QWidget()
        bar.setObjectName("bar")
        bar.setFixedHeight(65)
        row = QHBoxLayout(bar)
        row.setContentsMargins(19, 0, 19, 0)
        row.setSpacing(8)
        logo = Logo()
        self.setWindowIcon(logo.icon)
        row.addWidget(logo)
        row.addWidget(
            caption('Eigen<span style="color:#8ce8ef">Strings</span>', "brand")
        )
        row.addStretch()
        self.play_btn = button(
            "  Play  ",
            lambda: self.mode(False),
            tip="Sweep or pull to pluck  ·  Space",
        )
        self.draw_btn = button(
            "  Draw  ",
            lambda: self.mode(True),
            tip="Draw and lock your own layout  ·  Space",
        )
        for b in (self.play_btn, self.draw_btn):
            b.setCheckable(True)
            row.addWidget(b)
        self.play_btn.setChecked(True)
        row.addStretch()
        self.cam_btn = button(
            "Start camera", self.toggle_camera, "plain", "Turn webcam on or off"
        )
        row.addWidget(self.cam_btn)
        menu_button = button("Layout  ▾", tip="Presets and editing")
        m = QMenu(menu_button)
        for text, action in [
            ("Calibrate pinch    P", self.calibrate),
            ("Switch bass range    B", self.switch_range),
            ("Live / classic gestures    L", self.toggle_live),
            ("Undo    Ctrl+Z", self.undo),
            ("New blank layout    N", self.new),
            ("Lock or edit custom strings    A", self.add_tool),
            ("Chromatic octave    K", self.chromatic),
            ("Copy preset into Draw", self.copy_preset),
            ("Double string lengths", self.expand),
            ("Chromatic drawing    C", self.chromatic_drawing),
            ("Starter layout    R", self.starter),
            ("Twin banks    T", self.twin_banks),
            ("Save as…    Ctrl+S", self.save),
            ("Open…    Ctrl+O", self.load),
            ("Recover last layout", self.recover),
        ]:
            m.addAction(text, action)
        m.aboutToShow.connect(lambda: self.pause(True))
        m.aboutToHide.connect(lambda: self.pause(False))
        menu_button.setMenu(m)
        row.addWidget(menu_button)
        row.addWidget(button("Settings", self.settings))
        row.addWidget(
            button("Full screen", self.full, "plain", "F11   ·   H hides controls")
        )
        self.full_btn = row.itemAt(row.count() - 1).widget()
        return bar

    def footer(self):
        dock = QWidget()
        dock.setObjectName("dock")
        dock.setFixedHeight(86)
        row = QHBoxLayout(dock)
        row.setContentsMargins(24, 12, 24, 12)
        row.setSpacing(14)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.instrument_title = caption(
            "Grand piano" if self.audio else "Audio off", ""
        )
        info.addWidget(self.instrument_title)
        self.scale_info = caption(self.cfg.scale)
        info.addWidget(self.scale_info)
        self.range_btn = button(
            "2×  Standard",
            self.switch_range,
            tip="Draw in standard or bass range  ·  B",
        )
        self.range_btn.setFixedSize(135, 32)
        self.range_btn.setStyleSheet("padding: 4px 8px;")
        self.range_btn.hide()
        info.addWidget(self.range_btn)
        row.addLayout(info)
        row.addStretch(1)
        self.note = caption("—", "note")
        self.note.setMinimumWidth(66)
        row.addWidget(self.note)
        self.keyboard = Keyboard(self)
        row.addWidget(self.keyboard, 8)
        row.addStretch(1)
        self.volume_label = caption("Volume  70%")
        self.volume_label.setFixedWidth(96)
        controls = QVBoxLayout()
        controls.setSpacing(3)
        volume_row = QHBoxLayout()
        volume_row.addWidget(self.volume_label)
        slider = QSlider(Qt.Horizontal)
        slider.setFocusPolicy(Qt.NoFocus)
        slider.setRange(0, 100)
        slider.setValue(self.cfg.volume)
        slider.setFixedWidth(105)
        slider.valueChanged.connect(self.volume)
        volume_row.addWidget(slider)
        controls.addLayout(volume_row)
        self.profile = caption(
            '<a style="color:#a7e8f4;text-decoration:none" href="https://github.com/harsh-c0ds">GitHub &nbsp;·&nbsp; harsh-c0ds ↗</a>',
            "profile",
        )
        self.profile.setOpenExternalLinks(True)
        self.profile.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.profile.setToolTip("Open github.com/harsh-c0ds")
        controls.addWidget(self.profile)
        row.addLayout(controls)
        return dock

    def volume(self, v):
        self.cfg.volume = v
        self.volume_label.setText(f"Volume  {v}%")

    def toggle_live(self):
        if (
            self.ins.tuner
            or self.ins.mouse is not None
            or self.ins.draw.since is not None
        ):
            self.toast("Finish your current edit first")
            return
        self.cfg.live = not self.cfg.live
        self.ins.reset()
        self.toast(
            "Live    /    Pinch the right end to tune"
            if self.cfg.live
            else "Classic    /    Tune vertically and move with your other hand"
        )

    def switch_range(self):
        if not self.ins.create:
            self.mode(True)
        if (
            self.ins.tuner
            or self.ins.mouse is not None
            or self.ins.draw.since is not None
        ):
            self.toast("Finish your current edit first")
            return
        self.cfg.bass = not self.cfg.bass
        self.ins.reset()
        self.range_btn.setText("2×  Bass" if self.cfg.bass else "2×  Standard")
        self.toast(
            "Bass    /    C3 to C4    /    B for standard"
            if self.cfg.bass
            else "Standard    /    B for lower notes"
        )

    def calibrate(self):
        if not self.camera or self.frame is None:
            self.toast("Start the camera and press P to calibrate", 3)
            return
        self.ins.reset()
        self.calibration = Calibration(time.monotonic())

    def finish_calibration(self):
        task = self.calibration
        self.calibration = None
        self.ins.reset()
        self.tracker = Tracker()
        if task.result is not None:
            self.cfg.pinch_sensitivity = task.result
            self.toast(f"Pinch calibrated    /    Sensitivity {task.result}", 3)
        else:
            self.toast(task.error or "Calibration cancelled", 3)

    def toggle_camera(self):
        self.calibration = None
        if self.camera:
            self.camera.stop()
            self.camera = None
            self.cam_btn.setText("Start camera")
            self.camera_status = "Camera off"
        else:
            self.camera_detail = ""
            self.camera_status = "Opening camera"
            self.camera = Camera(self.camera_index, self.backend, self.tracking)
            self.camera.start()
            self.cam_btn.setText("Stop camera")
        self.ins.reset()
        self.last_frame = -1
        self.last_observation = -1.0
        self.frame = None
        self.hands = []
        self.tracker = Tracker()
        self.fx = Effects()

    def toast(self, text, seconds=2):
        self.notice = text
        self.notice_until = time.monotonic() + seconds

    def mode(self, create):
        self.calibration = None
        self.range_btn.setVisible(create)
        self.instrument_title.setVisible(not create)
        self.ins.reset()
        if self.ins.create:
            self.resume_drawing = self.ins.building
        if self.ins.create != create:
            self.workspaces[self.ins.create] = (
                self.cfg.scale,
                self.ins.strings,
                self.history,
            )
            self.cfg.scale, self.ins.strings, self.history = self.workspaces.pop(create)
            self.ins.create = create
            self.fx = Effects()
            self.note.setText("—")
            self.keyboard.last.clear()
            self.keyboard.update()
        self.ins.arm(create and self.resume_drawing)
        self.draw_btn.setChecked(create)
        self.play_btn.setChecked(not create)
        self.notice_until = 0
        self.auditioned = None

    def add_tool(self):
        if not self.ins.create:
            self.mode(True)
            self.ins.arm()
        else:
            self.ins.arm(not self.ins.building)
        self.lock_notice()

    def lock_notice(self):
        self.toast(
            (
                "Editing    /    Start close to draw or pinch the right end to tune"
                if self.cfg.live
                else "Editing    /    Pinch one string to tune or start both pinches close together"
            )
            if self.ins.building
            else "Strings locked    /    Both hands are free to play",
            1.3,
        )

    def copy_preset(self):
        if not self.ins.create:
            self.mode(True)
        _, strings, _ = self.workspaces[False]
        self.remember()
        self.ins.arm()
        self.cfg.scale = "Chromatic"
        self.ins.strings = [String(s.a, s.b, s.note) for s in strings]
        self.ins.reset()
        self.toast("Preset copied    /    Ctrl+Z to undo")

    def expand(self):
        if not self.ins.create or not self.ins.strings:
            self.toast("Open a saved layout in Draw first")
            return
        self.ins.reset()
        self.remember()
        old = self.ins.strings
        self.ins.strings = [double_span(s) for s in old]
        limited = sum(
            abs(s.b - s.a) + 0.01 < 2 * abs(o.b - o.a)
            for o, s in zip(old, self.ins.strings)
        )
        msg = f"{limited} limited by screen size" if limited else "Lengths doubled"
        self.toast(f"{msg}    /    Notes preserved    /    Ctrl+Z to undo", 3)

    def checkpoint(self):
        if not self.recovery_path:
            return
        if self.ins.create:
            scale, strings = self.cfg.scale, self.ins.strings
        else:
            scale, strings, _ = self.workspaces[True]
        if not strings:
            return
        key = (scale, tuple((s.a, s.b, s.note) for s in strings))
        if key == self.recovery_key:
            return
        self.recovery_key = key
        try:
            presets.save(self.recovery_path, scale, strings)
        except OSError as exc:
            print(f"[layout] Could not update recovery copy: {exc}", flush=True)

    def recover(self):
        if not self.recovery_path or not self.recovery_path.exists():
            self.toast("No recovery copy yet")
            return
        try:
            scale, strings = presets.load(self.recovery_path)
        except (OSError, ValueError, TypeError, OverflowError, RecursionError):
            self.toast("Recovery copy unavailable")
            return
        self.mode(True)
        self.remember()
        self.cfg.scale, self.ins.strings = scale, strings
        self.ins.arm(False)
        self.toast("Layout recovered    /    A to edit")

    def remember(self, strings=None):
        self.history.append(
            (self.cfg.scale, list(self.ins.strings if strings is None else strings))
        )
        self.history = self.history[-48:]

    def undo(self):
        self.ins.reset()
        if self.history:
            self.cfg.scale, self.ins.strings = self.history.pop()
            self.mode(self.ins.create)
            self.toast("Layout restored")
        else:
            self.toast("Nothing to undo")

    def new(self):
        self.mode(True)
        if self.ins.strings:
            self.remember()
        self.ins.strings = []
        self.cfg.scale = "Chromatic"
        self.ins.arm()
        self.fx = Effects()
        self.toast("Blank layout    /    Start with both pinches close together", 1)

    def starter(self):
        self.mode(False)
        self.remember()
        self.cfg.scale, self.ins.strings = presets.load(DEFAULT)

    def twin_banks(self):
        self.mode(False)
        self.remember()
        self.cfg.scale, self.ins.strings = presets.load(
            DEFAULT.with_name("twin_banks.json")
        )
        self.toast("Twin banks    /    Chromatic")

    def chromatic(self):
        self.mode(False)
        self.remember()
        self.cfg.scale, self.ins.strings = presets.load(
            DEFAULT.with_name("chromatic.json")
        )
        self.toast("Chromatic octave    /    C4 to B4")

    def chromatic_drawing(self):
        if not self.ins.create:
            self.mode(True)
        self.cfg.scale = "Chromatic"
        self.ins.arm()
        self.toast(
            "Chromatic    /    All 12 notes available"
            if self.ins.building
            else "Layout full    /    Remove a string to add another"
        )

    def tune(self, p, step):
        if not self.ins.building or self.ins.tuner or self.calibration:
            return
        if self.ins.drag_preview:
            n = self.ins.drag_preview.note + step
            if n in KEYS:
                self.ins.drag_preview.note = n
                self.sound(n, 0.55)
            return
        if self.ins.mouse is not None:
            return
        s = (
            self.ins.nearest(p, 32)
            if p is not None
            else (self.ins.strings[-1] if self.ins.strings else None)
        )
        if s and s.note + step in KEYS and not self.ins.draw.preview:
            self.ins.reset()
            self.remember()
            new = String(s.a, s.b, s.note + step)
            self.ins.strings[self.ins.strings.index(s)] = new
            self.sound(new.note, 0.65)
            self.toast(f"Tuned to {name(new.note)}    /    Ctrl+Z to undo", 1.3)

    def pause(self, value):
        self.calibration = None
        self.paused = value
        self.ins.reset()
        self.hands = []

    def settings(self):
        self.pause(True)
        options(self)
        self.pause(False)

    def save(self):
        self.file_dialog(True)

    def load(self):
        self.file_dialog(False)

    def file_dialog(self, writing):
        self.pause(True)
        try:
            path = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
            pick = (
                QFileDialog.getSaveFileName if writing else QFileDialog.getOpenFileName
            )
            target, _ = pick(
                self,
                "Save layout" if writing else "Open layout",
                path,
                "EigenStrings layout (*.json)",
            )
            if not target:
                return
            if writing:
                if not target.lower().endswith(".json"):
                    target += ".json"
                    if (
                        Path(target).exists()
                        and QMessageBox.question(self, "Replace layout?", target)
                        != QMessageBox.Yes
                    ):
                        return
                presets.save(target, self.cfg.scale, self.ins.strings)
                self.toast("Layout saved")
            else:
                scale, strings = presets.load(target)
                self.mode(True)
                self.remember()
                self.cfg.scale, self.ins.strings = scale, strings
                self.ins.arm(not strings)
                self.toast("Layout loaded")
        except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
            QMessageBox.warning(self, "Layout error", str(exc))
        finally:
            self.pause(False)

    def sound(self, note, intensity):
        if self.audio:
            self.audio.play(note, intensity, self.cfg.volume)
        self.indicate(note)

    def indicate(self, note):
        self.note.setText(name(note))
        self.keyboard.play(note)
        self.last_key = time.monotonic()

    def on_strike(self, s, u, v):
        if s.live_pitch is not None:
            self.start_glide(s, max(0.62, v))
        else:
            self.sound(s.note, v)
        self.fx.pluck(s.point(u), time.monotonic(), color(s), v)

    def start_glide(self, s, velocity):
        self.sounding = s
        self.auditioned = s.note
        self.indicate(s.note)
        if self.audio:
            self.audio.glide.play(s.live_pitch, velocity, self.cfg.volume)

    def settle(self, s, velocity):
        # Let a ringing pluck land on the chosen key without a second attack.
        if self.sounding is s and self.audio and not self.audio.glide.ended:
            self.audio.glide.change(s.note, self.cfg.volume)
            self.sounding = None
            self.indicate(s.note)
        else:
            self.sound(s.note, velocity)

    def on_tune(self, old, new):
        self.remember()
        self.settle(new, 0.62)
        msg = (
            f"{name(old.note)}  →  {name(new.note)}"
            if new.note != old.note
            else name(new.note)
        )
        if abs(new.a - old.a) > 1 and abs(abs(new.b - new.a) - abs(old.b - old.a)) < 1:
            msg = "Moved    /    " + msg
        self.toast(f"{msg}    /    Ctrl+Z to undo", 1.4)

    def placed(self, s):
        self.remember(self.ins.strings[:-1])
        self.settle(s, 0.65)
        hint = (
            "Start close to add another    /    Point at Lock & play when ready"
            if self.ins.building
            else "Layout full    /    Locked for playing"
        )
        self.toast(f"{name(s.note)} placed    /    {hint}", 1.25)

    def press(self, p, btn):
        if self.calibration:
            return
        if btn == Qt.LeftButton and self.ins.create and not self.clean and over_add(p):
            self.add_tool()
            return
        if btn == Qt.RightButton:
            s = self.ins.nearest(p)
            if s and self.ins.building:
                self.remember()
                self.ins.reset()
                self.ins.strings.remove(s)
                self.ins.arm(self.ins.building or not self.ins.strings)
                self.toast(
                    "Removed " + name(s.note) + "    /    Ctrl+Z to restore", 1.3
                )
            return
        if btn != Qt.LeftButton:
            return
        self.ins.reset()
        if self.ins.building:
            s = target_at(self.ins.strings, p, 12)
            if s:
                self.ins.drag_source = s
                self.ins.drag_preview = String(s.a, s.b, s.note)
                self.ins.mouse = p
                self.ins.strike(s, time.monotonic(), s.local(p)[0])
                return
        if (
            self.ins.create
            and self.ins.building
            and self.ins.nearest(p, 12) is None
            and len(self.ins.strings) < MAX_STRINGS
        ):
            self.ins.arm()
        self.ins.mouse = p
        if not self.ins.armed:
            s = self.ins.nearest(p)
            now = time.monotonic()
            if s:
                self.ins.strike(s, now, s.local(p)[0])
            self.ins.sweep(("mouse", 8), p, now)

    def move_pointer(self, p):
        if self.ins.mouse is not None:
            if self.ins.drag_source:
                delta = p - self.ins.mouse
                self.ins.drag_preview = translate(
                    self.ins.drag_source,
                    delta if abs(delta) > 4 else 0j,
                    self.ins.drag_preview.note,
                )
            elif self.ins.armed:
                self.ins.draw.stretch(self.ins.mouse, p, self.cfg.scale)
            else:
                self.ins.sweep(("mouse", 8), p, time.monotonic())

    def release(self, p):
        if self.ins.mouse is None:
            return
        self.move_pointer(p)
        if self.ins.drag_source:
            old, new = self.ins.drag_source, self.ins.drag_preview
            if old.a != new.a or old.note != new.note:
                self.on_tune(old, new)
                self.ins.strings[self.ins.strings.index(old)] = new
        elif self.ins.armed:
            s = self.ins.draw.finish()
            if self.ins.add(s):
                self.ins.placed()
                self.placed(s)
            else:
                self.ins.placed()
                self.toast(
                    "Stretch farther"
                    if not s
                    else "Layout full    /    Locked for playing"
                )
        self.ins.reset()

    def restart_camera(self, index, backend, tracking):
        if self.camera:
            self.toggle_camera()
        self.camera_index = index
        self.backend = backend
        self.tracking = tracking
        self.toggle_camera()

    def read_camera(self, t):
        cam = self.camera
        data = cam.latest
        infer = cam.inference
        self.camera_status = cam.status
        self.camera_detail = cam.error or infer.error
        if data and data[0] > self.last_frame and t - data[0] < 0.6:
            stamp, rgb = data
            self.last_frame = stamp
            self.frame = QImage(
                rgb.data,
                rgb.shape[1],
                rgb.shape[0],
                rgb.strides[0],
                QImage.Format_RGB888,
            ).copy()
        if not cam.is_alive():
            self.cam_btn.setText("Retry camera")
            self.frame = None
            self.hands = []
            self.camera = None
            if self.ins.mouse is None:
                self.ins.reset()
            return
        if self.frame is None or t - self.last_frame > 0.65:
            if self.frame is not None:
                self.frame = None
                self.hands = []
                if self.ins.mouse is None:
                    self.ins.reset()
            if t - cam.started > 5:
                self.camera_status = "No video yet · try another input in Settings"
            return
        observed = infer.result
        if observed and observed[0] > self.last_observation and t - observed[0] < 0.45:
            stamp, landmarks = observed
            self.last_observation = stamp
            if not self.paused:
                self.hands = self.tracker.update(landmarks, stamp, self.cfg.pinch)
                self.fx.follow(self.hands, t)
                if self.calibration:
                    self.calibration.observe(self.hands, t)
                    return
                editing = self.ins.building
                s = self.ins.hands(self.hands, stamp, allow_hover=not self.clean)
                if s:
                    self.placed(s)
                elif editing != self.ins.building:
                    self.lock_notice()
        if self.last_observation > 0 and t - self.last_observation > 0.45:
            self.hands = []
            if self.ins.mouse is None:
                self.ins.reset()
            self.last_observation = -1
            self.tracker = Tracker()
        detail = infer.status
        if self.last_observation > 0 and infer.engine:
            n = len(self.hands)
            detail = f"{infer.engine}   /   {n} hand" + ("s" if n != 1 else "")
            if self.ins.muted:
                detail += f"   /   {len(self.ins.muted)} muted"
            elif self.ins.building:
                detail += f"   /   {sum(h.pinched for h in self.hands)} of 2 pinched"
        elif infer.engine:
            detail = "Tracking delayed · see Settings"
        self.camera_status = f"Live   /   {detail}"

    def safe_tick(self):
        try:
            self.tick()
        except Exception:
            import traceback

            print("[studio] Frame error. Resetting gesture state.", flush=True)
            traceback.print_exc()
            self.hands = []
            self.ins.reset()
            self.tracker = Tracker()
            self.fx = Effects()
            self.toast("Tracking reset    /    Layout kept", 2)

    def tick(self):
        t = time.monotonic()
        if self.camera:
            self.read_camera(t)
        if self.calibration and self.calibration.advance(t):
            self.finish_calibration()
        preview = self.ins.tuner.preview if self.ins.tuner else self.ins.draw.preview
        if (
            self.ins.tuner
            and getattr(self.ins.tuner, "sounding", None) is self.sounding
            and self.sounding is not None
        ):
            preview = self.sounding
        if self.sounding is not None and preview is not self.sounding:
            if self.audio:
                if self.sounding.live_pitch is None and self.sounding.hit > 0:
                    self.audio.glide.change(self.sounding.note, self.cfg.volume)
                else:
                    self.audio.glide.stop()
            self.sounding = None
        if not preview:
            self.auditioned = None
        elif preview.live_pitch is not None:
            if self.cfg.audition and (
                self.sounding is None
                or (
                    self.audio
                    and self.audio.glide.ended
                    and preview.note != self.auditioned
                )
            ):
                self.start_glide(preview, 0.26)
            if self.audio and self.sounding is preview:
                self.audio.glide.change(preview.live_pitch, self.cfg.volume)
            if self.auditioned != preview.note:
                self.indicate(preview.note)
                self.auditioned = preview.note
        elif (
            self.cfg.audition
            and preview.note != self.auditioned
            and t - self.last_preview > 0.095
        ):
            self.sound(preview.note, 0.28)
            self.auditioned = preview.note
            self.last_preview = t
        self.checkpoint()
        self.fx.expire(t)
        if t - self.last_key < 0.56:
            self.keyboard.update()
        self.scale_info.setText(
            (
                ("Live  ·  " if self.cfg.live else "Classic  ·  ")
                if self.ins.create
                else ""
            )
            + self.cfg.scale
        )
        self.stage.update()

    def full(self):
        if self.isFullScreen():
            self.showNormal()
            self.full_btn.setText("Full screen")
        else:
            self.showFullScreen()
            self.full_btn.setText("Windowed")
            self.toast("H hides controls    /    Esc exits full screen")

    def hide_controls(self):
        self.clean = not self.clean
        self.bar.setVisible(not self.clean)
        self.dock.setVisible(not self.clean)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Shift and not e.isAutoRepeat():
            self.ins.travel(False)
        else:
            super().keyReleaseEvent(e)

    def focusOutEvent(self, event):
        self.ins.travel(False)
        super().focusOutEvent(event)

    def keyPressEvent(self, e):
        if e.isAutoRepeat():
            return
        k = e.key()
        if self.calibration:
            if k == Qt.Key_Escape:
                self.finish_calibration()
            return
        if k == Qt.Key_Shift:
            self.ins.travel(True)
        elif e.modifiers() & Qt.ControlModifier:
            action = {
                Qt.Key_S: self.save,
                Qt.Key_O: self.load,
                Qt.Key_Z: self.undo,
            }.get(k)
            if action:
                action()
        elif k == Qt.Key_L:
            self.toggle_live()
        elif k == Qt.Key_P:
            self.calibrate()
        elif k == Qt.Key_B:
            self.switch_range()
        elif k == Qt.Key_Space:
            self.mode(not self.ins.create)
        elif k == Qt.Key_A:
            self.add_tool()
        elif k == Qt.Key_N:
            self.new()
        elif k == Qt.Key_R:
            self.starter()
        elif k == Qt.Key_T:
            self.twin_banks()
        elif k == Qt.Key_C:
            self.chromatic_drawing()
        elif k == Qt.Key_K:
            self.chromatic()
        elif k in (Qt.Key_Up, Qt.Key_Down):
            self.tune(None, 1 if k == Qt.Key_Up else -1)
        elif k == Qt.Key_F11:
            self.full()
        elif k == Qt.Key_H:
            self.hide_controls()
        elif k == Qt.Key_Escape:
            pending = (
                self.ins.tuner is not None
                or self.ins.draw.preview is not None
                or self.ins.draw.since is not None
                or self.ins.drag_source is not None
            )
            self.ins.reset()
            if pending:
                self.toast("Edit cancelled", 1)
            elif self.ins.building:
                self.ins.arm(False)
                self.lock_notice()
            elif self.clean:
                self.hide_controls()
            elif self.isFullScreen():
                self.full()
            else:
                self.mode(False)
        elif Qt.Key_0 <= k <= Qt.Key_9:
            i = (int(k) - int(Qt.Key_1)) % 10
            if i < len(self.ins.strings):
                self.ins.strike(self.ins.strings[i], time.monotonic())

    def closeEvent(self, e):
        self.timer.stop()
        self.checkpoint()
        if self.camera:
            self.camera.stop()
        if self.audio:
            self.audio.close()
        e.accept()
