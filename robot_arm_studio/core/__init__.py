"""Robot configuration and kinematics."""

from .inverse import InverseKinematicsError, inverse_kinematics
from .kinematics import RobotPose, forward_kinematics
from .model import JointConfig, RobotConfig, ToolConfig
from .presets import COMPACT_ARM, LONG_REACH_ARM

__all__ = [
    "COMPACT_ARM",
    "LONG_REACH_ARM",
    "InverseKinematicsError",
    "JointConfig",
    "RobotConfig",
    "RobotPose",
    "ToolConfig",
    "forward_kinematics",
    "inverse_kinematics",
]
