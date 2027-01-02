STYLE = """
QWidget { background: #0b1120; color: #e9f1ff; font-family: "Segoe UI", "DejaVu Sans"; font-size: 13px; }
QToolTip {color: #eef4ff; background: #20293b; border: 1px solid #536078;}
QWidget#bar { background: #10192c; border-bottom: 1px solid #263044; }
QWidget#dock { border-top: 1px solid #263044; }
QLabel#profile {font-size:12px; font-weight:600;}
QLabel#brand { font-size: 20px; font-weight: 700; }
QLabel#faint { color: #9daac3; font-size:12px; }
QLabel#note { font-size: 25px; color: #91f3df; font-weight:600; }
QPushButton, QComboBox { border: 1px solid #303a50; background: #141d2e; border-radius: 8px; padding: 8px 11px; font-weight: 600; }
QPushButton:hover, QComboBox:hover {background:#253149; border-color:#465572;}
QPushButton:pressed {background:#303c55;}
QPushButton:checked {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #96f6da,stop:1 #7cd7fb); color:#0a252b; border-color:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #96f6da,stop:1 #7cd7fb);}
QPushButton#plain {background:transparent; color:#becbe2; border-color: transparent;}
QPushButton#plain:hover {background:#23314c; color:white;}
QPushButton::menu-indicator {image:none;}
QMenu {background:#141c2c; padding:6px; border:1px solid #354057;}
QMenu::item {padding:8px 28px 8px 12px;}
QMenu::item:selected {background:#28414d;}
QMenu::separator {height:1px; margin:4px 8px; background:#344059;}
QSlider::groove:horizontal {height:4px; background:#353f57; border-radius:2px;}
QSlider::sub-page:horizontal {background:#8ff0dc; border-radius:2px;}
QSlider::handle:horizontal {width:13px; margin:-5px 0; border-radius:6px; background:#dbfff7;}
QCheckBox {spacing:10px; padding:4px;}
QComboBox QAbstractItemView {background:#172237; selection-background-color:#355169;}
"""
