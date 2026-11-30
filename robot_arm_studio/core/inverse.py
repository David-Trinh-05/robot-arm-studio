"""Bounded numerical inverse kinematics for TCP position."""

from collections.abc import Iterable
from itertools import product
from math import pi

import numpy as np

from .kinematics import forward_kinematics
from .model import RobotConfig


class InverseKinematicsError(ValueError):
    """The solver could not reach the requested TCP position."""


def inverse_kinematics(
    config: RobotConfig,
    target_m: Iterable[float],
    initial_angles_rad: Iterable[float],
    *,
    tolerance_m: float = 0.00005,
) -> tuple[float, float, float, float]:
    """Find bounded command angles for a TCP position, starting at the given pose.

    Position is in metres and orientation is free. Raises InverseKinematicsError
    if the numerical search cannot meet the requested position tolerance.
    """
    target = np.asarray(tuple(target_m), dtype=float)
    if target.shape != (3,) or not np.all(np.isfinite(target)):
        raise ValueError("Expected three finite TCP coordinates in metres")
    if not np.isfinite(tolerance_m) or tolerance_m <= 0:
        raise ValueError("Position tolerance must be finite and positive")

    initial = np.asarray(tuple(initial_angles_rad), dtype=float)
    forward_kinematics(config, initial)
    joints = (config.base_yaw, config.shoulder, config.elbow, config.wrist)
    lower = np.array([joint.min_rad for joint in joints])
    upper = np.array([joint.max_rad for joint in joints])
    axes = np.array([np.asarray(joint.axis) * joint.direction for joint in joints])

    # Scale the residual and Jacobian together to keep damping independent of robot size.
    scale = max(
        config.base_height_m,
        config.upper_arm_length_m,
        config.forearm_length_m,
        config.wrist_length_m,
        *map(abs, config.tool.translation_m),
        *abs(target),
        tolerance_m,
    )
    target = target / scale
    tolerance = tolerance_m / scale
    damping = 1e-6 * np.eye(3)
    # Each revolute joint repeats every turn, including on custom robots.
    search_lower = np.maximum(lower, initial - 2 * pi)
    search_upper = np.minimum(upper, search_lower + 2 * pi)
    fractions = [
        (0.2, 0.5, 0.8) if low < high else (0.5,)
        for low, high in zip(search_lower, search_upper)
    ]
    span = search_upper - search_lower
    alternatives = (search_lower + span * fraction for fraction in product(*fractions))
    seeds = [initial, *sorted(alternatives, key=lambda seed: np.linalg.norm(seed - initial))]
    for seed in seeds:
        angles = seed
        pose = forward_kinematics(config, angles)
        for _ in range(80):
            tcp = pose.tcp[:3, 3] / scale
            residual = target - tcp
            error = np.linalg.norm(residual)
            if error <= tolerance:
                return tuple(map(float, angles))

            frames = (pose.base_yaw, pose.shoulder, pose.elbow, pose.wrist)
            jacobian = np.column_stack([
                np.cross(frame[:3, :3] @ axis, tcp - frame[:3, 3] / scale)
                for frame, axis in zip(frames, axes)
            ])
            gradient = jacobian.T @ residual
            blocked = ((angles <= lower) & (gradient <= 0)) | (
                (angles >= upper) & (gradient >= 0)
            ) | (lower == upper)
            jacobian[:, blocked] = 0.0
            step = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + damping, residual)
            step /= max(1.0, 2 * np.max(np.abs(step)))
            for fraction in (1.0, 0.5, 0.25, 0.125, 0.0625):
                candidate = np.clip(angles + fraction * step, lower, upper)
                candidate_pose = forward_kinematics(config, candidate)
                candidate_error = np.linalg.norm(target - candidate_pose.tcp[:3, 3] / scale)
                if candidate_error <= tolerance:
                    return tuple(map(float, candidate))
                if candidate_error < error - 1e-12:
                    angles, pose = candidate, candidate_pose
                    break
            else:
                break
    raise InverseKinematicsError("Could not reach TCP position within joint limits")
