"""Time-parameterized linear interpolation in commanded joint space."""

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite

from .kinematics import forward_kinematics
from .model import RobotConfig

JointAngles = tuple[float, float, float, float]


@dataclass(frozen=True)
class JointTrajectory:
    points: tuple[JointAngles, ...]
    times_s: tuple[float, ...]

    @property
    def duration_s(self) -> float:
        return self.times_s[-1]

    def sample(self, elapsed_s: float) -> JointAngles:
        if not isfinite(elapsed_s):
            raise ValueError("Elapsed time must be finite")
        if elapsed_s <= 0:
            return self.points[0]
        if elapsed_s >= self.duration_s:
            return self.points[-1]

        end = bisect_right(self.times_s, elapsed_s)
        start_time, end_time = self.times_s[end - 1 : end + 1]
        weight = (elapsed_s - start_time) / (end_time - start_time)
        return tuple(
            min(max(start + weight * (finish - start), min(start, finish)), max(start, finish))
            for start, finish in zip(self.points[end - 1], self.points[end])
        )


def plan_joint_trajectory(
    robot: RobotConfig, points: Iterable[Iterable[float]], speed_rad_s: float
) -> JointTrajectory:
    """Plan a path with a shared angular speed limit for the four joints."""
    if not isfinite(speed_rad_s) or speed_rad_s <= 0:
        raise ValueError("Joint speed must be finite and positive")
    waypoints = tuple(tuple(map(float, point)) for point in points)
    if not waypoints:
        raise ValueError("At least one waypoint is required")
    for point in waypoints:
        forward_kinematics(robot, point)

    times = [0.0]
    for start, finish in zip(waypoints, waypoints[1:]):
        distance = max(abs(end - begin) for begin, end in zip(start, finish))
        elapsed = times[-1] + distance / speed_rad_s
        if not isfinite(elapsed) or (distance > 0 and elapsed <= times[-1]):
            raise ValueError("Trajectory duration exceeds numeric precision")
        times.append(elapsed)
    return JointTrajectory(waypoints, tuple(times))
