"""The robot tree, joint controls and 3D view."""

import sys
from dataclasses import replace
from math import degrees, isfinite
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import COMPACT_ARM, forward_kinematics
from ..storage import Project, ProjectError, load_project, save_project
from .configuration import JOINTS, PRESETS, RobotConfigDialog
from .scene import RobotScene
from .style import STYLESHEET
from .tcp_target import TcpTargetDialog
from .trajectory import TrajectoryDialog

_SLIDER_STEPS = 3600
_PROJECT_FILTER = "Dự án Robot Arm Studio (*.json);;Tất cả các file (*)"


def _home_angles(robot):
    return tuple(
        min(max(0.0, joint.min_rad), joint.max_rad)
        for joint in (getattr(robot, key) for key, _ in JOINTS)
    )


def _degrees_text(angle_rad):
    text = f"{degrees(angle_rad):.3f}".rstrip("0").rstrip(".")
    return f"{'0' if text == '-0' else text}°"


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
        self.project_name = _label("", "muted")
        self.project_name.setMaximumWidth(240)
        header.addWidget(self.project_name)
        header.addStretch()
        self.project_shortcuts = []
        for caption, shortcut, handler in (
            ("Mới…", QKeySequence.StandardKey.New, self._new_project),
            ("Mở…", QKeySequence.StandardKey.Open, self._open_project),
            ("Lưu", QKeySequence.StandardKey.Save, self._save_project),
            ("Lưu thành…", QKeySequence.StandardKey.SaveAs, self._save_project_as),
        ):
            button = QPushButton(caption)
            button.clicked.connect(handler)
            header.addWidget(button)
            self.project_shortcuts.append(
                QShortcut(QKeySequence(shortcut), self, activated=handler)
            )
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)
        body.addWidget(self._build_robot_panel())
        body.addWidget(self._build_view(), 1)
        body.addWidget(self._build_controls())

        self.trajectory_dialog = TrajectoryDialog(self)
        self.trajectory_dialog.program_changed.connect(self._program_changed)
        self.trajectory_dialog.points.currentRowChanged.connect(self._preview_program)
        self.trajectory_dialog.angles_changed.connect(self._apply_joint_pose)
        self.trajectory_dialog.playing_changed.connect(self._set_playing)

        self.preset.currentIndexChanged.connect(self._load_preset)
        self.forearm_length.valueChanged.connect(self._resize_forearm)
        self._show_project(Project(COMPACT_ARM, _home_angles(COMPACT_ARM)), None, False)

    def _build_robot_panel(self):
        panel, layout = _panel()
        panel.setFixedWidth(225)

        layout.addWidget(_label("Cấu hình robot", "heading"))
        self.preset = QComboBox()
        self.preset.setAccessibleName("Mẫu robot")
        self.preset.addItems([name for name, _ in PRESETS] + ["Tùy chỉnh"])
        self.preset.model().item(len(PRESETS)).setEnabled(False)
        layout.addWidget(self.preset)
        edit = QPushButton("Chỉnh cấu hình…")
        edit.clicked.connect(self._edit_robot)
        layout.addWidget(edit)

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

        for index, (name, caption) in enumerate(JOINTS):
            row = QHBoxLayout()
            row.addWidget(_label(caption, "joint"))
            row.addStretch()
            self.joint_values[name] = _label("", "value")
            row.addWidget(self.joint_values[name])
            layout.addLayout(row)

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setAccessibleName(caption)
            slider.setPageStep(_SLIDER_STEPS // 20)
            slider.valueChanged.connect(lambda tick, i=index: self._move_joint(i, tick))
            self.sliders[name] = slider
            layout.addWidget(slider)

            self.joint_limits[name] = _label("", "muted")
            layout.addWidget(self.joint_limits[name])

        self.home_button = QPushButton("Về tư thế gốc")
        self.home_button.setObjectName("home")
        self.home_button.setToolTip("Về 0° hoặc giới hạn gần 0° nhất của từng khớp.")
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
        self.tcp_target_button = QPushButton("Đi tới tọa độ TCP…")
        self.tcp_target_button.clicked.connect(self._move_tcp)
        layout.addWidget(self.tcp_target_button)
        self.trajectory_button = QPushButton("Quỹ đạo…")
        self.trajectory_button.clicked.connect(self._show_trajectory)
        layout.addWidget(self.trajectory_button)
        return panel

    def _load_preset(self, index):
        _, robot = PRESETS[index]
        self._show_project(Project(robot, _home_angles(robot), self.trajectory_dialog.program()), self.project_path, True)

    def _show_project(self, project, path, dirty, *, reset_view=True):
        self.robot = project.robot
        self.angles_rad = project.joint_angles_rad
        self.project_path = path
        self.trajectory_dialog.load_program(project.program)
        self._preview_program()
        preset_index = next(
            (index for index, (_, robot) in enumerate(PRESETS) if robot == self.robot),
            len(PRESETS),
        )
        with QSignalBlocker(self.preset):
            self.preset.setCurrentIndex(preset_index)
        with QSignalBlocker(self.forearm_length):
            length_mm = self.robot.forearm_length_m * 1000
            self.forearm_length.setMaximum(max(99_999.9, length_mm))
            self.forearm_length.setValue(length_mm)
        for name, _ in JOINTS:
            joint = getattr(self.robot, name)
            self.joint_limits[name].setText(
                f"{_degrees_text(joint.min_rad)} – {_degrees_text(joint.max_rad)}"
            )
        self._sync_sliders()
        self._update_pose()
        self._set_dirty(dirty)
        if reset_view:
            self.scene.reset_view()

    def _sync_sliders(self):
        for (name, _), angle in zip(JOINTS, self.angles_rad):
            joint = getattr(self.robot, name)
            lower, upper = joint.min_rad, joint.max_rad
            with QSignalBlocker(self.sliders[name]):
                slider = self.sliders[name]
                slider.setEnabled(lower != upper)
                if lower == upper:
                    slider.setRange(0, 0)
                else:
                    slider.setRange(0, _SLIDER_STEPS)
                    if not isfinite(upper - lower):
                        angle, lower, upper = angle / 2, lower / 2, upper / 2
                    fraction = (angle - lower) / (upper - lower)
                    slider.setValue(round(fraction * _SLIDER_STEPS))

    def _move_joint(self, index, tick):
        joint = getattr(self.robot, JOINTS[index][0])
        fraction = tick / _SLIDER_STEPS
        angle = joint.min_rad * (1 - fraction) + joint.max_rad * fraction
        angles = list(self.angles_rad)
        angles[index] = min(max(angle, joint.min_rad), joint.max_rad)
        self._set_angles(tuple(angles))

    def _go_home(self):
        self._set_angles(_home_angles(self.robot))
        self._sync_sliders()

    def _move_tcp(self):
        dialog = TcpTargetDialog(self, self.robot, self.angles_rad)
        if dialog.exec():
            self._apply_joint_pose(dialog.angles_rad)

    def _show_trajectory(self):
        self.trajectory_dialog.show()
        self.trajectory_dialog.raise_()
        self.trajectory_dialog.activateWindow()

    def _set_playing(self, playing):
        self.centralWidget().setEnabled(not playing)
        for shortcut in self.project_shortcuts:
            shortcut.setEnabled(not playing)

        if not playing:
            self._preview_program()

    def _program_changed(self):
        self._set_dirty(True)
        self._preview_program()

    def _preview_program(self):
        dialog = self.trajectory_dialog
        if not dialog.timer.isActive():
            self.scene.preview_program(self.robot, self.angles_rad, dialog.waypoints,
                                       dialog.points.currentRow())

    def _apply_joint_pose(self, angles):
        self._set_angles(angles)
        self._sync_sliders()

    def _set_angles(self, angles):
        if angles != self.angles_rad:
            self.angles_rad = angles
            self._update_pose()
            self._preview_program()
            self._set_dirty(True)

    def _resize_forearm(self, length_mm):
        robot = replace(self.robot, forearm_length_m=length_mm / 1000)
        self._show_project(
            Project(robot, self.angles_rad, self.trajectory_dialog.program()), self.project_path, True, reset_view=False
        )

    def _update_pose(self):
        pose = forward_kinematics(self.robot, self.angles_rad)
        self.scene.update_pose(self.robot, pose)
        for value, angle in zip(self.joint_values.values(), self.angles_rad):
            value.setText(_degrees_text(angle))
        for value, coordinate in zip(self.tcp_values, pose.tcp[:3, 3]):
            formatted = f"{coordinate * 1000:.1f}"
            value.setText("0.0" if formatted == "-0.0" else formatted)

    def _set_dirty(self, dirty):
        self.dirty = dirty
        name = self.project_path.name if self.project_path else "Dự án chưa đặt tên"
        caption = f"{name}{' *' if dirty else ''}"
        self.project_name.setText(
            self.project_name.fontMetrics().elidedText(
                caption, Qt.TextElideMode.ElideMiddle, self.project_name.maximumWidth()
            )
        )
        self.project_name.setToolTip(caption)
        self.setWindowTitle(f"Robot Arm Studio — {name}[*]")
        self.setWindowModified(dirty)

    def _confirm_replace(self):
        if not self.dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Thay đổi chưa lưu")
        box.setText("Bạn có muốn lưu thay đổi của dự án đang mở?")
        buttons = QMessageBox.StandardButton
        box.setStandardButtons(buttons.Save | buttons.Discard | buttons.Cancel)
        for button, text in (
            (buttons.Save, "Lưu"), (buttons.Discard, "Bỏ thay đổi"), (buttons.Cancel, "Hủy")
        ):
            box.button(button).setText(text)
        box.setDefaultButton(buttons.Cancel)
        choice = box.exec()
        return choice == buttons.Discard or (choice == buttons.Save and self._save_project())

    def _new_project(self):
        dialog = RobotConfigDialog(self)
        if dialog.exec() and self._confirm_replace():
            robot = dialog.robot
            self._show_project(Project(robot, _home_angles(robot)), None, True)

    def _edit_robot(self):
        dialog = RobotConfigDialog(self, self.robot)
        if dialog.exec() and dialog.robot != self.robot:
            robot = dialog.robot
            joints = (getattr(robot, name) for name, _ in JOINTS)
            angles = tuple(
                min(max(angle, joint.min_rad), joint.max_rad)
                for joint, angle in zip(joints, self.angles_rad)
            )
            self._show_project(Project(robot, angles, self.trajectory_dialog.program()), self.project_path, True)

    def _open_project(self):
        name, _ = QFileDialog.getOpenFileName(self, "Mở dự án", "", _PROJECT_FILTER)
        if not name:
            return
        path = Path(name)
        project = self._read_project(path)
        was_dirty = self.dirty
        if project is not None and self._confirm_replace():
            if (
                was_dirty and not self.dirty
                and path.resolve() == self.project_path.resolve()
            ):
                # The confirmation just saved to the path being opened.
                project = self._read_project(path)
            if project is None:
                return
            self._show_project(project, path, False)

    def _read_project(self, path):
        try:
            return load_project(path)
        except (OSError, ProjectError) as error:
            QMessageBox.critical(self, "Không mở được dự án", str(error))
            return None

    def _save_project(self):
        if self.project_path is None:
            return self._save_project_as()
        return self._write_project(self.project_path)

    def _save_project_as(self):
        suggested = str(self.project_path or "robot.json")
        name, _ = QFileDialog.getSaveFileName(self, "Lưu dự án", suggested, _PROJECT_FILTER)
        if not name:
            return False
        path = Path(name)
        if not path.suffix:
            path = path.with_suffix(".json")
            if path.exists():
                buttons = QMessageBox.StandardButton
                choice = QMessageBox.question(
                    self, "Thay thế file", f"Thay thế {path.name}?", buttons.Yes | buttons.No, buttons.No
                )
                if choice != buttons.Yes:
                    return False
        return self._write_project(path)

    def _write_project(self, path):
        try:
            save_project(path, Project(self.robot, self.angles_rad, self.trajectory_dialog.program()))
        except (OSError, ProjectError) as error:
            QMessageBox.critical(self, "Không lưu được dự án", str(error))
            return False
        self.project_path = path
        self._set_dirty(False)
        return True

    def closeEvent(self, event):
        self.trajectory_dialog.stop()
        if not self._confirm_replace():
            event.ignore()
            return
        self.scene.close()
        super().closeEvent(event)


def run():
    app = QApplication(sys.argv)
    app.setApplicationName("Robot Arm Studio")
    window = MainWindow()
    window.show()
    return app.exec()
