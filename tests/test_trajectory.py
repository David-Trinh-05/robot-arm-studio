import unittest
from math import radians

from numpy.testing import assert_allclose

from robot_arm_studio.core import COMPACT_ARM
from robot_arm_studio.core.trajectory import plan_joint_trajectory


class TrajectoryTests(unittest.TestCase):
    def test_segments_share_speed_limit_and_visit_every_point(self):
        home = (0.0,) * 4
        first = (radians(90), radians(45), 0.0, 0.0)
        second = (radians(90), radians(15), 0.0, 0.0)
        path = plan_joint_trajectory(COMPACT_ARM, (home, first, first, second), radians(30))

        assert_allclose(path.times_s, (0, 3, 3, 4))
        self.assertEqual(path.sample(0), home)
        assert_allclose(path.sample(1.5), (radians(45), radians(22.5), 0, 0))
        self.assertEqual(path.sample(path.times_s[1]), first)
        assert_allclose(path.sample(3.5), (radians(90), radians(30), 0, 0))
        self.assertEqual(path.sample(10), second)

    def test_rejects_invalid_speed_and_out_of_range_waypoint(self):
        with self.assertRaisesRegex(ValueError, "speed"):
            plan_joint_trajectory(COMPACT_ARM, [(0, 0, 0, 0)], 0)
        with self.assertRaisesRegex(ValueError, "elbow"):
            plan_joint_trajectory(COMPACT_ARM, [(0, 0, radians(160), 0)], 1)
