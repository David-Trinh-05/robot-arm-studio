import unittest
from dataclasses import replace
from math import radians

from numpy.testing import assert_allclose

from robot_arm_studio.core import (
    COMPACT_ARM,
    LONG_REACH_ARM,
    InverseKinematicsError,
    forward_kinematics,
    inverse_kinematics,
)


class InverseKinematicsTests(unittest.TestCase):
    def test_both_presets_reach_target_from_home(self):
        for robot in (COMPACT_ARM, LONG_REACH_ARM):
            with self.subTest(robot=robot):
                goal = tuple(map(radians, (-155, 40, -60, 25)))
                target = forward_kinematics(robot, goal).tcp[:3, 3]
                angles = inverse_kinematics(robot, target, (0,) * 4)
                assert_allclose(
                    forward_kinematics(robot, angles).tcp[:3, 3], target, atol=0.00005
                )

    def test_custom_axis_direction_offset_and_fixed_joint(self):
        robot = replace(
            COMPACT_ARM,
            elbow=replace(COMPACT_ARM.elbow, axis=(1, -2, 0), direction=-1, zero_offset_rad=0.2),
            wrist=replace(COMPACT_ARM.wrist, min_rad=0.3, max_rad=0.3),
        )
        target = forward_kinematics(robot, (0.3, 0.5, -0.7, 0.3)).tcp[:3, 3]
        angles = inverse_kinematics(robot, target, (0, 0, 0, 0.3))
        self.assertEqual(angles[3], 0.3)
        assert_allclose(forward_kinematics(robot, angles).tcp[:3, 3], target, atol=0.00005)

    def test_all_fixed_joints_preserve_pose_or_report_no_solution(self):
        robot = replace(COMPACT_ARM, **{
            name: replace(getattr(COMPACT_ARM, name), min_rad=0, max_rad=0)
            for name in ("base_yaw", "shoulder", "elbow", "wrist")
        })
        home = (0,) * 4
        target = forward_kinematics(robot, home).tcp[:3, 3]
        self.assertEqual(inverse_kinematics(robot, target, home), home)
        with self.assertRaises(InverseKinematicsError):
            inverse_kinematics(robot, (1, 0, 0), home)
