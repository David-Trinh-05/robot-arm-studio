"""Record commanded poses and play their joint trajectory in the simulator."""

from math import degrees, radians

from PySide6.QtCore import QElapsedTimer, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from ..core.trajectory import plan_joint_trajectory


class TrajectoryDialog(QDialog):
    angles_changed = Signal(tuple)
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

        settings = QFormLayout()
        self.speed = QDoubleSpinBox()
        self.speed.setRange(0.1, 360.0)
        self.speed.setDecimals(1)
        self.speed.setValue(45.0)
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
        self.stop()
        self.waypoints.clear()
        self.points.clear()
        self.status.clear()
        self._update_controls()

    def _capture(self):
        angles = self.parentWidget().angles_rad
        self.waypoints.append(angles)
        self.points.addItem(" / ".join(f"{degrees(angle):.2f}" for angle in angles))
        self.points.setCurrentRow(len(self.waypoints) - 1)
        self.status.clear()

    def _remove(self):
        row = self.points.currentRow()
        if row >= 0:
            del self.waypoints[row]
            self.points.takeItem(row)
            self.status.clear()
            self._update_controls()

    def _update_controls(self):
        playing = self.timer.isActive()
        self.capture_button.setEnabled(not playing)
        self.remove_button.setEnabled(not playing and self.points.currentRow() >= 0)
        self.speed.setEnabled(not playing)
        self.play_button.setEnabled(not playing and bool(self.waypoints))
        self.stop_button.setEnabled(playing)

    def _play(self):
        window = self.parentWidget()
        try:
            self.trajectory = plan_joint_trajectory(
                window.robot, (window.angles_rad, *self.waypoints), radians(self.speed.value())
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
