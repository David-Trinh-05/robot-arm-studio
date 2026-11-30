"""Record commanded poses and play their joint trajectory in the simulator."""

from math import degrees, radians

from PySide6.QtCore import QElapsedTimer, QSignalBlocker, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QInputDialog,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from ..core.trajectory import plan_joint_trajectory


from ..storage import Program, Waypoint
from ..core import forward_kinematics


class TrajectoryDialog(QDialog):
    angles_changed = Signal(tuple)
    program_changed = Signal()
    playing_changed = Signal(bool)

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Quỹ đạo khớp")
        self.resize(440, 350)
        self.waypoints = []
        self.trajectory = None
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self.finished.connect(self.stop)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Góc tại mỗi điểm (°) · Đế / Vai / Khuỷu / Cổ tay"))
        self.points = QListWidget()
        self.points.setAccessibleName("Các điểm quỹ đạo")
        self.points.currentRowChanged.connect(self._update_controls)
        layout.addWidget(self.points)

        actions = QHBoxLayout()
        self.capture_button = QPushButton("Ghi tư thế hiện tại")
        self.capture_button.clicked.connect(self._capture)
        actions.addWidget(self.capture_button)
        self.remove_button = QPushButton("Xóa điểm đã chọn")
        self.remove_button.clicked.connect(self._remove)
        actions.addWidget(self.remove_button)
        layout.addLayout(actions)

        edits = QHBoxLayout()
        self.edit_buttons = []
        for label, handler in (("Đổi tên", self._rename), ("Cập nhật tư thế", self._replace),
                               ("Lên", lambda: self._move(-1)), ("Xuống", lambda: self._move(1))):
            button = QPushButton(label)
            button.clicked.connect(handler)
            edits.addWidget(button)
            self.edit_buttons.append(button)
        layout.addLayout(edits)

        settings = QFormLayout()
        self.speed = QDoubleSpinBox()
        self.speed.setRange(0.1, 360.0)
        self.speed.setDecimals(1)
        self.speed.setValue(45.0)
        self.speed.valueChanged.connect(lambda _: self.program_changed.emit())
        self.speed.setSuffix(" °/s")
        self.speed.setAccessibleName("Tốc độ tối đa mỗi khớp")
        settings.addRow("Tốc độ tối đa mỗi khớp", self.speed)
        layout.addLayout(settings)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        playback = QHBoxLayout()
        self.play_button = QPushButton("Phát")
        self.play_button.clicked.connect(self._play)
        playback.addWidget(self.play_button)
        self.stop_button = QPushButton("Dừng")
        self.stop_button.clicked.connect(self.stop)
        playback.addWidget(self.stop_button)
        close_button = QPushButton("Đóng")
        close_button.clicked.connect(self.reject)
        playback.addWidget(close_button)
        layout.addLayout(playback)
        self._update_controls()

    def clear(self):
        self.load_program(Program())

    def program(self):
        return Program(tuple(self.waypoints), self.speed.value())

    def load_program(self, program):
        self.stop()
        self.waypoints = list(program.points)
        with QSignalBlocker(self.speed):
            self.speed.setValue(program.speed_deg_s)
        self._refresh(0)

    def _refresh(self, row):
        with QSignalBlocker(self.points):
            self.points.clear()
            for point in self.waypoints:
                angles = " / ".join(f"{degrees(a):.2f}" for a in point.angles_rad)
                try:
                    forward_kinematics(self.parentWidget().robot, point.angles_rad)
                    warning = ""
                except ValueError:
                    warning = " — kiểm tra giới hạn khớp"
                self.points.addItem(f"{point.name} · {angles}{warning}")
            self.points.setCurrentRow(min(row, len(self.waypoints) - 1))
        self.status.clear()
        self._update_controls()

    def _edited(self, row):
        self._refresh(row)
        self.program_changed.emit()

    def _capture(self):
        number = len(self.waypoints) + 1
        names = {point.name for point in self.waypoints}
        while f"Điểm {number}" in names:
            number += 1
        self.waypoints.append(Waypoint(f"Điểm {number}", self.parentWidget().angles_rad))
        self._edited(len(self.waypoints) - 1)

    def _rename(self):
        row = self.points.currentRow()
        point = self.waypoints[row]
        name, ok = QInputDialog.getText(self, "Đổi tên điểm", "Tên điểm", text=point.name)
        if ok and name.strip():
            self.waypoints[row] = Waypoint(name.strip(), point.angles_rad)
            self._edited(row)

    def _replace(self):
        row = self.points.currentRow()
        self.waypoints[row] = Waypoint(self.waypoints[row].name, self.parentWidget().angles_rad)
        self._edited(row)

    def _move(self, offset):
        row = self.points.currentRow()
        dest = row + offset
        self.waypoints.insert(dest, self.waypoints.pop(row))
        self._edited(dest)

    def _remove(self):
        row = self.points.currentRow()
        if row >= 0:
            del self.waypoints[row]
            self._edited(row)

    def _update_controls(self):
        playing = self.timer.isActive()
        row = self.points.currentRow()
        for button, enabled in zip(self.edit_buttons, (row >= 0, row >= 0, row > 0,
                                                        0 <= row < len(self.waypoints) - 1)):
            button.setEnabled(not playing and enabled)
        self.capture_button.setEnabled(not playing)
        self.remove_button.setEnabled(not playing and row >= 0)
        self.speed.setEnabled(not playing)
        self.play_button.setEnabled(not playing and bool(self.waypoints))
        self.stop_button.setEnabled(playing)

    def _play(self):
        window = self.parentWidget()
        try:
            self.trajectory = plan_joint_trajectory(
                window.robot, (window.angles_rad, *(point.angles_rad for point in self.waypoints)), radians(self.speed.value())
            )
        except ValueError:
            self.status.setText("Không lập được quỹ đạo với các góc và tốc độ đã chọn.")
            return

        self.clock.start()
        self.timer.start()
        self.playing_changed.emit(True)
        self._update_controls()
        self._tick()

    def _tick(self):
        duration = self.trajectory.duration_s
        elapsed = min(self.clock.elapsed() / 1000, duration)
        self.angles_changed.emit(self.trajectory.sample(elapsed))
        if elapsed >= duration:
            self.stop()
            self.status.setText("Đã phát xong quỹ đạo.")
        else:
            self.status.setText(f"Đang phát · {elapsed:.1f} / {duration:.1f} s")

    def stop(self):
        if self.timer.isActive():
            self.timer.stop()
            self.playing_changed.emit(False)
            self._update_controls()
            self.status.setText("Đã dừng tại tư thế hiện tại.")
