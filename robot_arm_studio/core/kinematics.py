"""Rigid transforms for the four-axis robot."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import cos, isfinite, sin

import numpy as np
from numpy.typing import NDArray

from .model import JointConfig, RobotConfig, Vector3

Transform = NDArray[np.float64]


@dataclass(frozen=True, eq=False)
class RobotPose:
    """World-from-frame homogeneous transforms at the joints, flange and TCP."""

    base_yaw: Transform
    shoulder: Transform
    elbow: Transform
    wrist: Transform
    flange: Transform
    tcp: Transform


def _rotation(axis: Vector3, angle: float) -> NDArray[np.float64]:
    x, y, z = axis
    c = cos(angle)
    s = sin(angle)
    t = 1.0 - c
    return np.array(
        [
            [c + x * x * t, x * y * t - z * s, x * z * t + y * s],
            [y * x * t + z * s, c + y * y * t, y * z * t - x * s],
            [z * x * t - y * s, z * y * t + x * s, c + z * z * t],
        ]
    )


def _joint_transform(
    joint: JointConfig, angle_rad: float, origin_m: Vector3, name: str
) -> Transform:
    if not isfinite(angle_rad) or not joint.min_rad <= angle_rad <= joint.max_rad:
        raise ValueError(
            f"{name} angle {angle_rad} rad outside [{joint.min_rad}, {joint.max_rad}] rad"
        )
    model_angle = joint.zero_offset_rad + joint.direction * angle_rad
    if not isfinite(model_angle):
        raise ValueError(f"{name} model angle must be finite")
    transform = np.eye(4)
    transform[:3, :3] = _rotation(joint.axis, model_angle)
    transform[:3, 3] = origin_m
    return transform


def forward_kinematics(config: RobotConfig, angles_rad: Iterable[float]) -> RobotPose:
    """Compute poses from commanded (base, shoulder, elbow, wrist) angles."""
    angles = tuple(angles_rad)
    if len(angles) != 4:
        raise ValueError("Expected four joint angles in radians")
    base_angle, shoulder_angle, elbow_angle, wrist_angle = angles

    base = _joint_transform(config.base_yaw, base_angle, (0.0, 0.0, 0.0), "base_yaw")
    shoulder = base @ _joint_transform(
        config.shoulder, shoulder_angle, (0.0, 0.0, config.base_height_m), "shoulder"
    )
    elbow = shoulder @ _joint_transform(
        config.elbow, elbow_angle, (config.upper_arm_length_m, 0.0, 0.0), "elbow"
    )
    wrist = elbow @ _joint_transform(
        config.wrist, wrist_angle, (config.forearm_length_m, 0.0, 0.0), "wrist"
    )

    wrist_to_flange = np.eye(4)
    wrist_to_flange[0, 3] = config.wrist_length_m
    flange = wrist @ wrist_to_flange

    roll, pitch, yaw = config.tool.rpy_rad
    flange_to_tcp = np.eye(4)
    flange_to_tcp[:3, :3] = (
        _rotation((0.0, 0.0, 1.0), yaw)
        @ _rotation((0.0, 1.0, 0.0), pitch)
        @ _rotation((1.0, 0.0, 0.0), roll)
    )
    flange_to_tcp[:3, 3] = config.tool.translation_m

    return RobotPose(base, shoulder, elbow, wrist, flange, flange @ flange_to_tcp)
