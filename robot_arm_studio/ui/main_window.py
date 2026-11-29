"""The robot tree, joint controls and 3D view."""

import sys
from dataclasses import replace
from math import degrees, radians

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import COMPACT_ARM, LONG_REACH_ARM, forward_kinematics
from .scene import RobotScene
from .style import STYLESHEET

_JOINTS = (
    ("base_yaw", "Đế xoay"),
    ("shoulder", "Vai"),
    ("elbow", "Khuỷu"),
    ("wrist", "Cổ tay"),
)
_PRESETS = (COMPACT_ARM, LONG_REACH_ARM)


def _label(text, role):
    label = QLabel(text)
    label.setProperty("role", role)
    return label


def _panel():
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(12)
    return frame, layout


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Robot Arm Studio")
        self.setMinimumSize(1010, 650)
        self.resize(1240, 760)
        self.setStyleSheet(STYLESHEET)

        workspace = QWidget()
        workspace.setObjectName("workspace")
        self.setCentralWidget(workspace)
        root = QVBoxLayout(workspace)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(_label("Robot Arm Studio", "title"))
        header.addStretch()
        header.addWidget(_label("Mô phỏng · 4 trục", "muted"))
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)
        body.addWidget(self._build_robot_panel())
        body.addWidget(self._build_view(), 1)
        body.addWidget(self._build_controls())

        self.preset.currentIndexChanged.connect(self._load_preset)
        self.forearm_length.valueChanged.connect(self._resize_forearm)
        self._load_preset(0)

    def _build_robot_panel(self):
        panel, layout = _panel()
        panel.setFixedWidth(225)

        layout.addWidget(_label("Cấu hình robot", "heading"))
        self.preset = QComboBox()
        self.preset.setAccessibleName("Mẫu robot")
        self.preset.addItems(("Cánh tay nhỏ", "Tầm với dài"))
        layout.addWidget(self.preset)

        tree = QTreeWidget()
        tree.setAccessibleName("Cây liên kết robot")
        tree.setHeaderHidden(True)
        tree.setIndentation(15)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        node = tree.invisibleRootItem()
        for text in ("Đế xoay", "Vai", "Khuỷu", "Cổ tay", "Mặt bích", "TCP"):
            node = QTreeWidgetItem(node, [text])
        tree.expandAll()
        layout.addWidget(tree, 1)

        layout.addWidget(_label("Chiều dài cẳng tay", "heading"))
        self.forearm_length = QDoubleSpinBox()
        self.forearm_length.setAccessibleName("Chiều dài cẳng tay")
        self.forearm_length.setRange(0.0, 99_999.9)
        self.forearm_length.setDecimals(1)
        self.forearm_length.setSingleStep(5.0)
        self.forearm_length.setSuffix(" mm")
        self.forearm_length.setKeyboardTracking(False)
        layout.addWidget(self.forearm_length)
        return panel

    def _build_view(self):
        panel, layout = _panel()
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(14, 8, 10, 8)
        toolbar.addWidget(_label("Khung nhìn 3D", "heading"))
        toolbar.addStretch()
        reset = QPushButton("Đặt lại góc nhìn")
        toolbar.addWidget(reset)
        layout.addLayout(toolbar)

        self.scene = RobotScene(panel)
        self.scene.setAccessibleName("Mô hình cánh tay 3D")
        layout.addWidget(self.scene, 1)
        reset.clicked.connect(self.scene.reset_view)
        self.reset_view_button = reset

        legend = QHBoxLayout()
        legend.setContentsMargins(14, 8, 14, 8)
        legend.setSpacing(10)
        legend.addWidget(_label("Kéo để xoay · Cuộn để thu phóng", "muted"))
        legend.addStretch()
        for axis in ("X", "Y", "Z"):
            legend.addWidget(_label(axis, axis))
        layout.addLayout(legend)
        return panel

    def _build_controls(self):
        panel, layout = _panel()
        panel.setFixedWidth(268)
        layout.addWidget(_label("Điều khiển khớp", "heading"))
        self.sliders = {}
        self.joint_values = {}
        self.joint_limits = {}

        for name, caption in _JOINTS:
            row = QHBoxLayout()
            row.addWidget(_label(caption, "joint"))
            row.addStretch()
            self.joint_values[name] = _label("", "value")
            row.addWidget(self.joint_values[name])
            layout.addLayout(row)

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setAccessibleName(caption)
            slider.setPageStep(15)
            slider.valueChanged.connect(self._update_pose)
            self.sliders[name] = slider
            layout.addWidget(slider)

            self.joint_limits[name] = _label("", "muted")
            layout.addWidget(self.joint_limits[name])

        self.home_button = QPushButton("Về tư thế gốc")
        self.home_button.setObjectName("home")
        self.home_button.clicked.connect(self._go_home)
        layout.addWidget(self.home_button)
        layout.addStretch()

        layout.addWidget(_label("Tọa độ TCP (mm)", "heading"))
        coordinates = QGridLayout()
        coordinates.setHorizontalSpacing(10)
        coordinates.setVerticalSpacing(7)
        self.tcp_values = []
        for row, axis in enumerate(("X", "Y", "Z")):
            coordinates.addWidget(_label(axis, axis), row, 0)
            value = _label("", "value")
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tcp_values.append(value)
            coordinates.addWidget(value, row, 1)
        layout.addLayout(coordinates)
        return panel

    def _load_preset(self, index):
        self.robot = _PRESETS[index]
        with QSignalBlocker(self.forearm_length):
            self.forearm_length.setValue(self.robot.forearm_length_m * 1000)
        for name, _ in _JOINTS:
            joint = getattr(self.robot, name)
            # The built-in presets define their limits in whole degrees.
            lower, upper = round(degrees(joint.min_rad)), round(degrees(joint.max_rad))
            with QSignalBlocker(self.sliders[name]):
                self.sliders[name].setRange(lower, upper)
            self.joint_limits[name].setText(f"{lower}° – {upper}°")
        self._go_home()
        self.scene.reset_view()

    def _go_home(self):
        for slider in self.sliders.values():
            with QSignalBlocker(slider):
                slider.setValue(0)
        self._update_pose()

    def _resize_forearm(self, length_mm):
        self.robot = replace(self.robot, forearm_length_m=length_mm / 1000)
        self._update_pose()

    def _update_pose(self):
        angles_deg = tuple(slider.value() for slider in self.sliders.values())
        pose = forward_kinematics(self.robot, map(radians, angles_deg))
        self.scene.update_pose(self.robot, pose)
        for value, angle in zip(self.joint_values.values(), angles_deg):
            value.setText(f"{angle}°")
        for value, coordinate in zip(self.tcp_values, pose.tcp[:3, 3]):
            formatted = f"{coordinate * 1000:.1f}"
            value.setText("0.0" if formatted == "-0.0" else formatted)

    def closeEvent(self, event):
        self.scene.close()
        super().closeEvent(event)


def run():
    app = QApplication(sys.argv)
    app.setApplicationName("Robot Arm Studio")
    window = MainWindow()
    window.show()
    return app.exec()
