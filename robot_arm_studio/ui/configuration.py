"""Edit the geometry, tool and joints of a four-axis robot."""

from math import degrees, isfinite, radians

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core import COMPACT_ARM, LONG_REACH_ARM, JointConfig, RobotConfig, ToolConfig

JOINTS = (("base_yaw", "Đế xoay"), ("shoulder", "Vai"), ("elbow", "Khuỷu"), ("wrist", "Cổ tay"))
PRESETS = (("Cánh tay nhỏ", COMPACT_ARM), ("Tầm với dài", LONG_REACH_ARM))
_DIMENSIONS = (
    ("base_height_m", "Chiều cao đế (mm)"),
    ("upper_arm_length_m", "Chiều dài cánh tay trên (mm)"),
    ("forearm_length_m", "Chiều dài cẳng tay (mm)"),
    ("wrist_length_m", "Chiều dài cổ tay (mm)"),
)
_JOINT_FIELDS = (
    ("min_rad", "Góc nhỏ nhất (°)"),
    ("max_rad", "Góc lớn nhất (°)"),
    ("zero_offset_rad", "Độ lệch gốc (°)"),
)


class _NumberEdit(QLineEdit):
    def __init__(self, label):
        super().__init__()
        self.setAccessibleName(label)
        self.setAlignment(Qt.AlignmentFlag.AlignRight)

    def populate(self, value, display=None):
        self._original = value
        self._original_text = format(value if display is None else display, ".15g")
        self.setText(self._original_text)

    def number(self, convert=float):
        text = self.text().strip()
        if text == self._original_text:
            return self._original
        try:
            value = convert(float(text.replace(",", ".")))
        except ValueError:
            value = float("nan")
        if not isfinite(value):
            raise ValueError(f"{self.accessibleName()} cần là một số hữu hạn.")
        return value


def _metres(mm):
    return mm / 1000


class RobotConfigDialog(QDialog):
    def __init__(self, parent, robot=None):
        super().__init__(parent)
        self.setObjectName("configDialog")
        self.setWindowTitle("Tạo dự án" if robot is None else "Chỉnh cấu hình robot")
        self.setMinimumWidth(700)
        self.robot = None
        self.dimensions = {}
        self.positions = []
        self.orientations = []
        self.joint_inputs = {}

        layout = QVBoxLayout(self)
        if robot is None:
            self.preset = QComboBox()
            self.preset.addItems(name for name, _ in PRESETS)
            self.preset.currentIndexChanged.connect(lambda index: self._populate(PRESETS[index][1]))
            select = QFormLayout()
            select.addRow("Mẫu robot", self.preset)
            layout.addLayout(select)

        tabs = QTabWidget()
        tabs.addTab(self._geometry_tab(), "Kích thước và TCP")
        tabs.addTab(self._joints_tab(), "Các khớp")
        layout.addWidget(tabs)

        self.error_label = QLabel()
        self.error_label.setProperty("role", "error")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(
            "Tạo dự án" if robot is None else "Áp dụng"
        )
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._populate(robot or COMPACT_ARM)

    def _geometry_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)
        for key, label in _DIMENSIONS:
            self.dimensions[key] = _NumberEdit(label)
            layout.addRow(label, self.dimensions[key])

        for label, names, fields in (
            ("Vị trí TCP (mm)", ("X", "Y", "Z"), self.positions),
            ("Hướng TCP (°)", ("Roll", "Pitch", "Yaw"), self.orientations),
        ):
            row = QHBoxLayout()
            for name in names:
                editor = _NumberEdit(f"{label} · {name}")
                row.addWidget(QLabel(name))
                row.addWidget(editor)
                fields.append(editor)
            layout.addRow(label, row)
        return tab

    def _joints_tab(self):
        tab = QWidget()
        grid = QGridLayout(tab)
        labels = ("Trục X", "Trục Y", "Trục Z", "Chiều lệnh", *(name for _, name in _JOINT_FIELDS))
        for row, label in enumerate(labels, start=1):
            grid.addWidget(QLabel(label), row, 0)
        for col, (key, caption) in enumerate(JOINTS, start=1):
            grid.addWidget(QLabel(caption), 0, col)
            editors = [
                _NumberEdit(f"{caption} · {label}") for label in labels if label != "Chiều lệnh"
            ]
            direction = QComboBox()
            direction.setAccessibleName(f"{caption} · Chiều lệnh")
            direction.addItem("+1", 1)
            direction.addItem("−1", -1)
            for row, widget in enumerate([*editors[:3], direction, *editors[3:]], start=1):
                grid.addWidget(widget, row, col)
            self.joint_inputs[key] = (editors, direction)
        return tab

    def _populate(self, robot):
        for key, editor in self.dimensions.items():
            value = getattr(robot, key)
            editor.populate(value, value * 1000)
        for editor, value in zip(self.positions, robot.tool.translation_m):
            editor.populate(value, value * 1000)
        for editor, value in zip(self.orientations, robot.tool.rpy_rad):
            editor.populate(value, degrees(value))
        for key, (editors, direction) in self.joint_inputs.items():
            joint = getattr(robot, key)
            for editor, value in zip(editors[:3], joint.axis):
                editor.populate(value)
            for editor, (field, _) in zip(editors[3:], _JOINT_FIELDS):
                value = getattr(joint, field)
                editor.populate(value, degrees(value))
            direction.setCurrentIndex(direction.findData(joint.direction))
        self.error_label.hide()

    def accept(self):
        try:
            dimensions = {key: editor.number(_metres) for key, editor in self.dimensions.items()}
            tool = ToolConfig(
                translation_m=tuple(editor.number(_metres) for editor in self.positions),
                rpy_rad=tuple(editor.number(radians) for editor in self.orientations),
            )
            joints = {}
            for key, caption in JOINTS:
                editors, direction = self.joint_inputs[key]
                try:
                    axis = tuple(editor.number() for editor in editors[:3])
                    lower, upper, offset = (editor.number(radians) for editor in editors[3:])
                    joints[key] = JointConfig(
                        axis=axis, min_rad=lower, max_rad=upper,
                        direction=direction.currentData(), zero_offset_rad=offset,
                    )
                except ValueError as error:
                    raise ValueError(f"{caption} · {error}") from error
            self.robot = RobotConfig(**dimensions, **joints, tool=tool)
        except ValueError as error:
            self.error_label.setText(str(error))
            self.error_label.show()
        else:
            super().accept()
