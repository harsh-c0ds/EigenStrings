from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
)

from instrument.note_mapper import SCALES


def options(parent):
    d = QDialog(parent)
    d.setWindowTitle("EigenStrings  ·  Settings")
    d.setMinimumWidth(440)
    f = QFormLayout(d)
    f.setSpacing(7)
    f.setContentsMargins(20, 12, 20, 12)
    cfg = parent.cfg
    device = QComboBox()
    for i in range(max(6, parent.camera_index + 1)):
        device.addItem(f"Camera {i}", i)
    device.setCurrentIndex(parent.camera_index)
    f.addRow("Video input", device)
    backend = QComboBox()
    backend.addItems(["Auto", "DirectShow", "Media Foundation", "Default"])
    backend.setCurrentText(parent.backend)
    f.addRow("Camera driver", backend)
    tracking = QComboBox()
    tracking.addItems(["OpenCV", "MediaPipe"])
    tracking.setCurrentText(parent.tracking)
    f.addRow("Preferred tracker", tracking)
    status = QLabel(parent.camera_status)
    status.setWordWrap(True)
    status.setTextFormat(Qt.PlainText)
    status.setMaximumWidth(420)
    status.setObjectName("faint")
    if parent.camera_detail:
        status.setText(status.text() + "\n" + parent.camera_detail[:160])
    f.addRow(status)
    retry = QPushButton("Start / restart camera")

    def restart():
        d.done(2)

    retry.clicked.connect(restart)
    f.addRow(retry)
    scale = QComboBox()
    scale.addItems(list(SCALES))
    scale.setCurrentText(cfg.scale if parent.ins.create else parent.workspaces[True][0])
    f.addRow("New string scale", scale)
    sliders = {}
    for attr, title, top in [
        ("sensitivity", "Pluck sensitivity", 100),
        ("pinch_sensitivity", "Pinch sensitivity", 100),
        ("settle_ms", "Note hold (ms)", 1200),
        ("dim", "Camera dimming", 90),
    ]:
        row = QHBoxLayout()
        slider = QSlider(Qt.Horizontal)
        slider.setRange(250 if attr == "settle_ms" else 0, top)
        if attr == "settle_ms":
            slider.setSingleStep(50)
            slider.setPageStep(100)
        slider.setValue(getattr(cfg, attr))
        value = QLabel(str(slider.value()))
        value.setFixedWidth(42)
        slider.valueChanged.connect(lambda v, l=value: l.setText(str(v)))
        row.addWidget(slider)
        row.addWidget(value)
        sliders[attr] = slider
        f.addRow(title, row)
    checks = {}
    for attr, title in [
        ("multi", "Pluck with all four fingers on each hand"),
        ("skeleton", "Show hand skeleton"),
        ("trails", "Show fingertip trails"),
        ("audition", "Hear the pitch while stretching"),
    ]:
        box = QCheckBox(title)
        box.setChecked(getattr(cfg, attr))
        checks[attr] = box
        f.addRow(box)
    note = QLabel(
        "Raise pinch sensitivity for missed pinches. Lower it for false ones.\nNote hold sets the wait before a new string is ready to place."
    )
    note.setObjectName("faint")
    f.addRow(note)
    ok = QPushButton("Apply settings")
    ok.clicked.connect(d.accept)
    f.addRow(ok)
    result = d.exec()
    if result:
        target = (device.currentData(), backend.currentText(), tracking.currentText())
        if result == 2 or target != (
            parent.camera_index,
            parent.backend,
            parent.tracking,
        ):
            parent.restart_camera(*target)
        if parent.ins.create:
            cfg.scale = scale.currentText()
        else:
            _, strings, history = parent.workspaces[True]
            parent.workspaces[True] = (scale.currentText(), strings, history)
        for attr, s in sliders.items():
            setattr(cfg, attr, s.value())
        for attr, c in checks.items():
            setattr(cfg, attr, c.isChecked())
