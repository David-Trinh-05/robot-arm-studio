"""Shared styling for the simulator window."""

STYLESHEET = """
QWidget#workspace {
    background: #101720;
    color: #DFE8EF;
    font-size: 13px;
}
QDialog#configDialog, QMessageBox {
    background: #19232F;
    color: #DFE8EF;
}
QDialog#configDialog QTabWidget::pane {
    border: 1px solid #394B5D;
    background: #19232F;
}
QDialog#configDialog QTabBar::tab {
    color: #A7B8C8;
    background: #151E28;
    border: 1px solid #394B5D;
    padding: 7px 12px;
}
QDialog#configDialog QTabBar::tab:selected {
    color: #EDF4F8;
    background: #263747;
}
QFrame#panel {
    background: #19232F;
    border: 1px solid #2C3948;
    border-radius: 9px;
}
QLabel { color: #DFE8EF; }
QLabel[role="title"] { color: #F4F7FA; font-size: 23px; font-weight: 700; }
QLabel[role="heading"] { color: #EDF4F8; font-size: 14px; font-weight: 700; }
QLabel[role="joint"] { color: #D4E0EA; font-weight: 600; }
QLabel[role="muted"] { color: #A7B8C8; font-size: 12px; }
QLabel[role="value"] { color: #85E1CC; font-size: 15px; font-weight: 700; }
QLabel[role="X"] { color: #FF8390; font-weight: 700; }
QLabel[role="Y"] { color: #7BE0A3; font-weight: 700; }
QLabel[role="Z"] { color: #8AC0FF; font-weight: 700; }
QLabel[role="error"] { color: #FFABB3; }
QTreeWidget, QComboBox, QDoubleSpinBox, QPushButton {
    color: #E2EAF1;
    background: #212E3B;
    border: 1px solid #394B5D;
    border-radius: 5px;
}
QComboBox, QDoubleSpinBox, QPushButton { min-height: 25px; padding: 4px 7px; }
QDialog#configDialog QLineEdit {
    color: #E2EAF1;
    background: #212E3B;
    border: 1px solid #394B5D;
    border-radius: 5px;
    padding: 6px 8px;
}
QDialog#configDialog QLineEdit:focus { border-color: #83D5C5; }
QComboBox QAbstractItemView {
    background: #212E3B;
    color: #E2EAF1;
    selection-background-color: #345569;
}
QTreeWidget { background: #151E28; padding: 6px; }
QTreeWidget::item { height: 26px; }
QPushButton:hover { background: #2B3C4C; }
QPushButton#home {
    background: #66CFB8;
    border-color: #66CFB8;
    color: #142922;
    font-weight: 700;
}
QPushButton#home:hover { background: #88E5CF; }
QPushButton:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #83D5C5; }
QSlider::groove:horizontal { background: #364858; border-radius: 3px; height: 5px; }
QSlider::sub-page:horizontal { background: #56BFA8; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #8CE3CF;
    border: 1px solid #6DD0B9;
    border-radius: 7px;
    width: 13px;
    margin: -5px 0;
}
QSlider::handle:horizontal:focus, QSlider::handle:horizontal:hover {
    background: #C3F7EB;
}
"""
