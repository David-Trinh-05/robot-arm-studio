"""Example configurations for the same four-axis topology."""

from dataclasses import replace
from math import radians

from .model import JointConfig, RobotConfig, ToolConfig

_PITCH_AXIS = (0.0, -1.0, 0.0)

COMPACT_ARM = RobotConfig(
    base_yaw=JointConfig((0.0, 0.0, 1.0), -radians(180), radians(180)),
    shoulder=JointConfig(_PITCH_AXIS, -radians(90), radians(135)),
    elbow=JointConfig(_PITCH_AXIS, -radians(150), radians(150)),
    wrist=JointConfig(_PITCH_AXIS, -radians(120), radians(120)),
    base_height_m=0.10,
    upper_arm_length_m=0.20,
    forearm_length_m=0.15,
    wrist_length_m=0.04,
    tool=ToolConfig(translation_m=(0.06, 0.0, 0.0)),
)

LONG_REACH_ARM = replace(
    COMPACT_ARM,
    base_height_m=0.16,
    upper_arm_length_m=0.32,
    forearm_length_m=0.25,
    wrist_length_m=0.06,
    tool=ToolConfig(translation_m=(0.08, 0.0, 0.0)),
)
