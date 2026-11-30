import json
import unittest
from dataclasses import replace
from math import radians
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from numpy.testing import assert_allclose

from robot_arm_studio.core import COMPACT_ARM, ToolConfig, forward_kinematics
from robot_arm_studio.storage import Project, ProjectError, load_project, save_project


class ProjectStorageTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "cánh tay.json"
        joint = replace(COMPACT_ARM.shoulder, axis=(1.0, -2.0, 3.0), direction=-1)
        robot = replace(
            COMPACT_ARM,
            shoulder=joint,
            forearm_length_m=0.24756,
            tool=ToolConfig((0.045, 0.012, -0.01), (0.25, 0.0, 0.05)),
        )
        self.project = Project(robot, tuple(map(radians, (10.5, 12.25, -20.75, 8.0))))
        save_project(self.path, self.project)

    def read_document(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_round_trip_preserves_config_and_angles_and_stores_cartesian_snapshot(self):
        self.assertEqual(load_project(self.path), self.project)
        document = self.read_document()
        self.assertEqual(document["schema_version"], 2)
        state = document["state"]
        self.assertEqual(state["source"], "simulation")
        tcp = forward_kinematics(self.project.robot, self.project.joint_angles_rad).tcp
        assert_allclose(state["cartesian_pose"]["translation_m"], tcp[:3, 3])
        assert_allclose(state["cartesian_pose"]["rotation_matrix"], tcp[:3, :3])

    def test_old_file_loads_with_empty_program(self):
        document = self.read_document()
        document["schema_version"] = 1
        del document["program"]
        self.path.write_text(json.dumps(document), encoding="utf-8")
        self.assertEqual(load_project(self.path), self.project)

    def test_rejects_invalid_data_with_field_name(self):
        edits = (
            (("schema_version",), 3, "schema_version"),
            (("state", "source"), "hardware", "state.source"),
            (("state", "joint_angles_rad"), [0, 1, 2], "state.joint_angles_rad"),
            (("state", "joint_angles_rad"), [99, 0, 0, 0], "base_yaw"),
            (("state", "cartesian_pose", "translation_m"), [0, 0, 0], "state.cartesian_pose"),
            (("robot", "forearm_length_m"), -0.25, "robot.*forearm_length_m"),
            (("robot", "base_yaw", "direction"), True, "robot.base_yaw.direction"),
            (("robot", "elbow", "axis"), [0, 0, 0], "robot.elbow"),
            (("robot", "tool", "rpy_rad"), [0, float("nan"), 0], r"robot.tool.rpy_rad\[1\]"),
        )
        original = self.path.read_text(encoding="utf-8")
        for parts, value, error in edits:
            with self.subTest(field=parts):
                document = json.loads(original)
                parent = document
                for name in parts[:-1]:
                    parent = parent[name]
                parent[parts[-1]] = value
                self.path.write_text(json.dumps(document), encoding="utf-8")
                with self.assertRaisesRegex(ProjectError, error):
                    load_project(self.path)

    def test_reports_missing_fields_and_json_position(self):
        document = self.read_document()
        del document["robot"]["wrist"]
        self.path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaisesRegex(ProjectError, "robot.wrist"):
            load_project(self.path)
        self.path.write_text('{\n  "robot":\n}', encoding="utf-8")
        with self.assertRaisesRegex(ProjectError, "dòng 3, cột 1"):
            load_project(self.path)

    def test_failed_replace_keeps_original_and_cleans_up(self):
        original = self.path.read_bytes()
        other = Project(COMPACT_ARM, (0.0, 0.0, 0.0, 0.0))
        with patch("robot_arm_studio.storage.os.replace", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                save_project(self.path, other)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

        save_project(self.path, other)
        self.assertEqual(load_project(self.path), other)
