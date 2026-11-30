import os
import sys
import unittest
from importlib.util import find_spec
from math import radians
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from numpy.testing import assert_allclose

_HAS_DESKTOP = all(find_spec(name) for name in ("PySide6", "pyvista", "pyvistaqt"))
_HAS_DISPLAY = sys.platform != "linux" or bool(
    os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
)


@unittest.skipUnless(_HAS_DESKTOP and _HAS_DISPLAY, "requires desktop dependencies and a display")
class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from robot_arm_studio.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.window = MainWindow()
        cls.addClassCleanup(cls.window.close)
        cls.addClassCleanup(cls.window._set_dirty, False)
        cls.window.show()
        if not QTest.qWaitForWindowExposed(cls.window, 3000):
            raise RuntimeError("The simulator window did not open")

    def setUp(self):
        self.window.preset.setCurrentIndex(0)
        self.window.forearm_length.setValue(150.0)
        self.window.home_button.click()

    def set_joint(self, name, degrees):
        slider = self.window.sliders[name]
        joint = getattr(self.window.robot, name)
        fraction = (radians(degrees) - joint.min_rad) / (joint.max_rad - joint.min_rad)
        slider.setValue(round(fraction * slider.maximum()))

    def assert_tcp(self, expected_mm):
        coords = [float(label.text()) for label in self.window.tcp_values]
        assert_allclose(coords, expected_mm, atol=0.05)
        scene = self.window.scene
        assert_allclose(scene.tcp_marker.user_matrix[:3, 3] * 1000, expected_mm, atol=0.05)
        for actor in scene.tcp_axes:
            assert_allclose(actor.user_matrix, scene.tcp_marker.user_matrix)

    def test_each_slider_moves_the_model_and_readout(self):
        for joint, expected in (
            ("base_yaw", (0.0, 450.0, 100.0)),
            ("shoulder", (0.0, 0.0, 550.0)),
            ("elbow", (200.0, 0.0, 350.0)),
            ("wrist", (350.0, 0.0, 200.0)),
        ):
            with self.subTest(joint=joint):
                self.set_joint(joint, 90)
                self.assertEqual(self.window.joint_values[joint].text(), "90°")
                self.assert_tcp(expected)
                self.window.home_button.click()
                self.assert_tcp((450.0, 0.0, 100.0))

        wrist = self.window.sliders["wrist"]
        self.assertEqual(self.window.joint_limits["wrist"].text(), "-120° – 120°")
        wrist.setValue(wrist.maximum())
        self.assert_tcp((300.0, 0.0, 186.6))

    def test_tcp_target_applies_solution_and_syncs_controls(self):
        from robot_arm_studio.ui.tcp_target import TcpTargetDialog

        def solve(dialog):
            dialog.coordinates[0].setText("200")
            dialog.coordinates[2].setText("350")
            dialog._solve()
            return dialog.result()

        self.window._set_dirty(False)
        with patch.object(TcpTargetDialog, "exec", solve):
            self.window.tcp_target_button.click()

        self.assert_tcp((200, 0, 350))
        self.assertGreater(self.window.sliders["elbow"].value(), 1800)
        self.assertTrue(self.window.project_name.text().endswith("*"))

    def test_tcp_target_reports_failure_without_applying_angles(self):
        from robot_arm_studio.core import InverseKinematicsError
        from robot_arm_studio.ui.tcp_target import TcpTargetDialog

        with patch(
            "robot_arm_studio.ui.tcp_target.inverse_kinematics",
            side_effect=InverseKinematicsError,
        ):
            dialog = TcpTargetDialog(self.window, self.window.robot, self.window.angles_rad)
            dialog._solve()

        self.assertFalse(dialog.error.isHidden())
        self.assertEqual(dialog.result(), 0)
        self.assertEqual(dialog.angles_rad, self.window.angles_rad)

    def test_trajectory_playback_updates_pose_and_restores_controls(self):
        dialog = self.window.trajectory_dialog
        dialog.clear()
        self.addCleanup(dialog.clear)
        self.set_joint("base_yaw", 90)
        dialog.capture_button.click()
        self.set_joint("base_yaw", 45)
        dialog.capture_button.click()
        self.window.home_button.click()

        with patch.object(dialog, "clock") as clock:
            clock.elapsed.return_value = 0
            dialog.play_button.click()
            self.assertFalse(self.window.home_button.isEnabled())
            clock.elapsed.return_value = 1000
            dialog._tick()
            self.assertAlmostEqual(self.window.angles_rad[0], radians(45))
            clock.elapsed.return_value = 3500
            dialog._tick()

        self.assertAlmostEqual(self.window.angles_rad[0], radians(45))
        self.assertFalse(dialog.timer.isActive())
        self.assertTrue(self.window.home_button.isEnabled())

    def test_six_point_program_survives_edits_save_and_reopen(self):
        from robot_arm_studio.storage import load_project

        window = self.window
        dialog = window.trajectory_dialog
        dialog.clear()
        for angle in (0, 15, 30, 45, 60, 90):
            self.set_joint("base_yaw", angle)
            dialog.capture_button.click()
        with patch("robot_arm_studio.ui.trajectory.QInputDialog.getText",
                   return_value=("Tiếp cận", True)):
            dialog.edit_buttons[0].click()
        dialog.edit_buttons[2].click()
        self.set_joint("base_yaw", 75)
        dialog.edit_buttons[1].click()
        dialog.speed.setValue(32.5)
        expected = dialog.program()
        self.assertEqual(expected.points[4].name, "Tiếp cận")
        self.assertEqual(expected.points[4].angles_rad, window.angles_rad)
        self.assertIn("program-path", window.scene.actors)
        self.assertIn("program-selection", window.scene.actors)
        window.forearm_length.setValue(160)
        self.assertEqual(dialog.program(), expected)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "program.json"
            self.assertTrue(window._write_project(path))
            dialog.remove_button.click()
            self.assertTrue(window.dirty)
            window._show_project(load_project(path), path, False)
            self.assertEqual(dialog.program(), expected)
            self.assertFalse(window.dirty)
        dialog.clear()

    def test_editing_forearm_moves_its_endpoint_and_tcp(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        self.set_joint("elbow", 90)
        spin = self.window.forearm_length
        editor = spin.lineEdit()
        editor.setFocus()
        spin.selectAll()
        QTest.keyClicks(editor, "250")
        QTest.keyClick(editor, Qt.Key.Key_Return)
        self.assertEqual(spin.value(), 250.0)

        forearm = self.window.scene.links["elbow"].user_matrix
        endpoint_m = (forearm @ np.array((1, 0, 0, 1)))[:3]
        assert_allclose(endpoint_m, (0.20, 0.0, 0.35), atol=1e-12)
        self.assert_tcp((200.0, 0.0, 450.0))

    def test_preset_and_camera_reset(self):
        self.window.preset.setCurrentIndex(1)
        self.assertEqual(self.window.forearm_length.value(), 250.0)
        self.assert_tcp((710.0, 0.0, 160.0))

        scene = self.window.scene
        default_camera = scene.camera_position.to_list()
        scene.camera_position = [(0.9, 1.0, 0.6), (0.3, 0, 0.2), (0, 0, 1)]
        self.window.reset_view_button.click()
        assert_allclose(scene.camera_position.to_list(), default_camera, atol=1e-12)

    def test_creates_and_reopens_two_projects_using_configuration_form(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        from robot_arm_studio.storage import Project
        from robot_arm_studio.ui.configuration import RobotConfigDialog

        folder = Path(self.enterContext(TemporaryDirectory()))
        snapshots = {}

        def configure(dialog):
            dialog.preset.setCurrentIndex(preset)
            dialog.dimensions["forearm_length_m"].setText(length)
            dialog.positions[2].setText("15")
            editors, direction = dialog.joint_inputs["elbow"]
            editors[3].setText("10.25")
            editors[4].setText("90.75")
            direction.setCurrentIndex(1)
            dialog.accept()
            self.assertIsNotNone(dialog.robot, dialog.error_label.text())
            return dialog.result()

        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Discard):
            for preset, length in ((0, "225.3"), (1, "310.8")):
                with patch.object(RobotConfigDialog, "exec", configure):
                    self.window._new_project()
                self.assertEqual(self.window.robot.elbow.direction, -1)
                self.assertEqual(self.window.angles_rad[2], radians(10.25))
                slider = self.window.sliders["elbow"]
                slider.setValue(slider.maximum())
                self.assertEqual(self.window.angles_rad[2], radians(90.75))
                path = folder / f"robot-{preset}.json"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                    self.assertTrue(self.window._save_project())
                snapshots[path] = (
                    Project(self.window.robot, self.window.angles_rad),
                    [label.text() for label in self.window.tcp_values],
                )

            for path, (project, tcp) in snapshots.items():
                with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
                    self.window._open_project()
                self.assertEqual(Project(self.window.robot, self.window.angles_rad), project)
                self.assertEqual([label.text() for label in self.window.tcp_values], tcp)
                self.assertFalse(self.window.dirty)

    def test_bad_file_leaves_the_unsaved_project_usable(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        path = Path(self.enterContext(TemporaryDirectory())) / "broken.json"
        path.write_text("{")
        self.window.forearm_length.setValue(275.0)
        original_path = self.window.project_path
        with (
            patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")),
            patch.object(QMessageBox, "critical") as report,
            patch.object(QMessageBox, "exec") as confirmation,
        ):
            self.window._open_project()
        self.assertIn("dòng 1", report.call_args.args[2])
        confirmation.assert_not_called()
        self.assertIs(self.window.project_path, original_path)
        self.assertTrue(self.window.dirty)
        self.assert_tcp((575.0, 0.0, 100.0))
        self.set_joint("elbow", 90)
        self.assert_tcp((200.0, 0.0, 475.0))

    def test_reopening_same_file_after_saving_keeps_just_saved_state(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        path = Path(self.enterContext(TemporaryDirectory())) / "same.json"
        self.assertTrue(self.window._write_project(path))
        self.window.forearm_length.setValue(230.0)
        with (
            patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")),
            patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Save),
        ):
            self.window._open_project()
        self.assertFalse(self.window.dirty)
        self.assert_tcp((530.0, 0.0, 100.0))
