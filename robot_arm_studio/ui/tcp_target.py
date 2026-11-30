"""Enter and solve for a TCP position in the base frame."""

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel

from ..core import InverseKinematicsError, forward_kinematics, inverse_kinematics
from .configuration import _NumberEdit, _metres


class TcpTargetDialog(QDialog):
    def __init__(self, parent, robot, angles_rad):
        super().__init__(parent)
        self.setWindowTitle("Đi tới tọa độ TCP")
        self.setMinimumWidth(380)
        self.robot = robot
        self.angles_rad = angles_rad

        layout = QFormLayout(self)
        layout.addRow(QLabel("Tọa độ theo hệ trục gốc đế (mm)."))
        tcp = forward_kinematics(robot, angles_rad).tcp
        self.coordinates = []
        for axis, value in zip("XYZ", tcp[:3, 3]):
            field = _NumberEdit(axis)
            field.populate(value, value * 1000)
            self.coordinates.append(field)
            layout.addRow(f"{axis} (mm)", field)
        self.coordinates[0].selectAll()

        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addRow(self.error)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Áp dụng")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy")
        buttons.accepted.connect(self._solve)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _solve(self):
        try:
            target = tuple(field.number(_metres) for field in self.coordinates)
            self.angles_rad = inverse_kinematics(self.robot, target, self.angles_rad)
        except InverseKinematicsError:
            self.error.setText("Không tìm được tư thế đạt tọa độ đích trong giới hạn khớp.")
        except ValueError as exc:
            self.error.setText(str(exc))
        else:
            self.accept()
            return
        self.error.show()
