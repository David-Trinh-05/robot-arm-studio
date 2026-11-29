import os
import sys
import unittest
from importlib.util import find_spec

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
        cls.window.show()
        if not QTest.qWaitForWindowExposed(cls.window, 3000):
            raise RuntimeError("The simulator window did not open")

    def setUp(self):
        self.window.preset.setCurrentIndex(0)
        self.window.forearm_length.setValue(150.0)
        self.window.home_button.click()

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
                self.window.sliders[joint].setValue(90)
                self.assertEqual(self.window.joint_values[joint].text(), "90°")
                self.assert_tcp(expected)
                self.window.home_button.click()
                self.assert_tcp((450.0, 0.0, 100.0))

        wrist = self.window.sliders["wrist"]
        self.assertEqual((wrist.minimum(), wrist.maximum()), (-120, 120))
        wrist.setValue(120)
        self.assert_tcp((300.0, 0.0, 186.6))

    def test_editing_forearm_moves_its_endpoint_and_tcp(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        self.window.sliders["elbow"].setValue(90)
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
