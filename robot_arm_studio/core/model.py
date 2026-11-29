"""Configuration for a serial base, shoulder, elbow and wrist arm."""

from dataclasses import dataclass
from math import hypot, isfinite

Vector3 = tuple[float, float, float]


@dataclass(frozen=True)
class JointConfig:
    """A revolute joint, with limits expressed in commanded radians."""

    axis: Vector3
    min_rad: float
    max_rad: float
    direction: int = 1
    zero_offset_rad: float = 0.0

    def __post_init__(self) -> None:
        if len(self.axis) != 3 or not all(isfinite(value) for value in self.axis):
            raise ValueError("Joint axis must have three finite components")
        scale = max(abs(value) for value in self.axis)
        if scale == 0:
            raise ValueError("Joint axis must be nonzero")
        x, y, z = (value / scale for value in self.axis)
        length = hypot(x, y, z)
        object.__setattr__(self, "axis", (x / length, y / length, z / length))

        if self.direction not in (-1, 1):
            raise ValueError("Joint direction must be -1 or +1")
        if not all(isfinite(value) for value in (self.min_rad, self.max_rad)):
            raise ValueError("Joint limits must be finite")
        if self.min_rad > self.max_rad:
            raise ValueError("Joint minimum must not exceed its maximum")
        if not isfinite(self.zero_offset_rad):
            raise ValueError("Joint zero offset must be finite")


@dataclass(frozen=True)
class ToolConfig:
    """TCP origin and roll, pitch and yaw relative to the flange."""

    translation_m: Vector3 = (0.0, 0.0, 0.0)
    rpy_rad: Vector3 = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        for name in ("translation_m", "rpy_rad"):
            vector = tuple(getattr(self, name))
            if len(vector) != 3 or not all(isfinite(value) for value in vector):
                raise ValueError(f"Tool {name} must have three finite components")
            object.__setattr__(self, name, vector)


@dataclass(frozen=True)
class RobotConfig:
    """Dimensions and joint settings for a four-axis robot."""

    base_yaw: JointConfig
    shoulder: JointConfig
    elbow: JointConfig
    wrist: JointConfig
    base_height_m: float
    upper_arm_length_m: float
    forearm_length_m: float
    wrist_length_m: float = 0.0
    tool: ToolConfig = ToolConfig()

    def __post_init__(self) -> None:
        for name in (
            "base_height_m",
            "upper_arm_length_m",
            "forearm_length_m",
            "wrist_length_m",
        ):
            length = getattr(self, name)
            if not isfinite(length) or length < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
