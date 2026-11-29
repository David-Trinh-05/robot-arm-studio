from dataclasses import replace
from math import pi
import unittest

import numpy as np
from numpy.testing import assert_allclose

from robot_arm_studio.core import (
    COMPACT_ARM,
    LONG_REACH_ARM,
    JointConfig,
    ToolConfig,
    forward_kinematics,
)

ZERO = (0.0, 0.0, 0.0, 0.0)
QUARTER_TURN = pi / 2


class ForwardKinematicsTests(unittest.TestCase):
    def test_both_sizes_match_hand_calculated_tcp_positions(self):
        poses = (
            (ZERO, (0.45, 0.0, 0.10), (0.71, 0.0, 0.16)),
            ((QUARTER_TURN, 0, 0, 0), (0.0, 0.45, 0.10), (0.0, 0.71, 0.16)),
            ((0, QUARTER_TURN, 0, 0), (0.0, 0.0, 0.55), (0.0, 0.0, 0.87)),
            ((0, 0, QUARTER_TURN, 0), (0.20, 0.0, 0.35), (0.32, 0.0, 0.55)),
            ((0, 0, 0, QUARTER_TURN), (0.35, 0.0, 0.20), (0.57, 0.0, 0.30)),
        )
        for angles, compact_tcp, long_tcp in poses:
            for robot, expected in ((COMPACT_ARM, compact_tcp), (LONG_REACH_ARM, long_tcp)):
                with self.subTest(angles=angles, height=robot.base_height_m):
                    position = forward_kinematics(robot, angles).tcp[:3, 3]
                    assert_allclose(position, expected, atol=1e-12)

    def test_combined_pose_returns_each_frame_in_world_coordinates(self):
        pose = forward_kinematics(
            COMPACT_ARM, (QUARTER_TURN, QUARTER_TURN, -QUARTER_TURN, -QUARTER_TURN)
        )
        frames = (
            (pose.base_yaw, (0.0, 0.0, 0.0)),
            (pose.shoulder, (0.0, 0.0, 0.10)),
            (pose.elbow, (0.0, 0.0, 0.30)),
            (pose.wrist, (0.0, 0.15, 0.30)),
            (pose.flange, (0.0, 0.15, 0.26)),
            (pose.tcp, (0.0, 0.15, 0.20)),
        )
        for transform, origin in frames:
            assert_allclose(transform[:3, 3], origin, atol=1e-12)
            assert_allclose(transform[3], (0, 0, 0, 1))
            rotation = transform[:3, :3]
            assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-12)
        expected_rotation = ((0, -1, 0), (0, 0, 1), (-1, 0, 0))
        assert_allclose(pose.tcp[:3, :3], expected_rotation, atol=1e-12)

    def test_reversing_elbow_command_preserves_pivot(self):
        reversed_elbow = replace(COMPACT_ARM.elbow, direction=-1)
        robot = replace(COMPACT_ARM, elbow=reversed_elbow)
        pose = forward_kinematics(robot, (0, 0, QUARTER_TURN, 0))
        assert_allclose(pose.elbow[:3, 3], (0.20, 0.0, 0.10), atol=1e-12)
        assert_allclose(pose.tcp[:3, 3], (0.20, 0.0, -0.15), atol=1e-12)

    def test_zero_offset_and_direction_use_command_space_limits(self):
        calibrated_elbow = replace(
            COMPACT_ARM.elbow,
            zero_offset_rad=QUARTER_TURN,
            direction=-1,
            min_rad=0,
            max_rad=QUARTER_TURN,
        )
        robot = replace(COMPACT_ARM, elbow=calibrated_elbow)
        assert_allclose(forward_kinematics(robot, ZERO).tcp[:3, 3], (0.20, 0.0, 0.35))
        home = forward_kinematics(robot, (0, 0, QUARTER_TURN, 0))
        assert_allclose(home.tcp[:3, 3], (0.45, 0.0, 0.10))
        with self.assertRaisesRegex(ValueError, "elbow angle"):
            forward_kinematics(robot, (0, 0, -0.01, 0))

    def test_configurable_axis_normalizes_diagonal_vector(self):
        tilted_yaw = replace(COMPACT_ARM.base_yaw, axis=(3.0, 0.0, 3.0))
        robot = replace(COMPACT_ARM, base_yaw=tilted_yaw)
        pose = forward_kinematics(robot, (pi, 0, 0, 0))
        assert_allclose(pose.tcp[:3, 3], (0.10, 0.0, 0.45), atol=1e-12)

    def test_tool_translation_follows_flange_rotation(self):
        tool = ToolConfig(translation_m=(0.01, 0.02, 0.03))
        robot = replace(COMPACT_ARM, tool=tool)
        pose = forward_kinematics(robot, (0, 0, 0, QUARTER_TURN))
        assert_allclose(pose.tcp[:3, 3], (0.32, 0.02, 0.15), atol=1e-12)

    def test_tcp_rpy_rotation_order(self):
        tool = ToolConfig(rpy_rad=(QUARTER_TURN, QUARTER_TURN, QUARTER_TURN))
        robot = replace(COMPACT_ARM, tool=tool)
        pose = forward_kinematics(robot, ZERO)
        expected_rotation = ((0, 0, 1), (0, 1, 0), (-1, 0, 0))
        assert_allclose(pose.tcp[:3, :3], expected_rotation, atol=1e-12)

    def test_invalid_commands_report_the_problem(self):
        for angles, message in (
            ((0, 0, 0), "four joint angles"),
            ((0, 0, 0, 0, 0), "four joint angles"),
            ((0, 0, 0, pi), "wrist angle"),
            ((0, float("nan"), 0, 0), "shoulder angle"),
            ((float("inf"), 0, 0, 0), "base_yaw angle"),
        ):
            with self.subTest(angles=angles), self.assertRaisesRegex(ValueError, message):
                forward_kinematics(COMPACT_ARM, angles)

    def test_invalid_configuration_reports_the_field(self):
        with self.assertRaisesRegex(ValueError, "axis"):
            JointConfig((0, 0, 0), -1, 1)
        with self.assertRaisesRegex(ValueError, "limits"):
            JointConfig((0, 0, 1), -1, float("inf"))
        with self.assertRaisesRegex(ValueError, "minimum"):
            JointConfig((0, 0, 1), 1, -1)
        with self.assertRaisesRegex(ValueError, "direction"):
            replace(COMPACT_ARM.elbow, direction=0)
        with self.assertRaisesRegex(ValueError, "zero offset"):
            replace(COMPACT_ARM.elbow, zero_offset_rad=float("nan"))
        with self.assertRaisesRegex(ValueError, "forearm_length_m"):
            replace(COMPACT_ARM, forearm_length_m=-0.01)
        with self.assertRaisesRegex(ValueError, "rpy_rad"):
            ToolConfig(rpy_rad=(0, 0, float("nan")))
