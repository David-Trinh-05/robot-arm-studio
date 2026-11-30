"""Versioned JSON for a robot configuration and its simulated state."""

import json
import os
from dataclasses import asdict, dataclass
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from .core import JointConfig, RobotConfig, ToolConfig, forward_kinematics

SCHEMA_VERSION = 2
STATE_SOURCE = "simulation"
_JOINT_NAMES = ("base_yaw", "shoulder", "elbow", "wrist")
_DIMENSIONS = ("base_height_m", "upper_arm_length_m", "forearm_length_m", "wrist_length_m")


@dataclass(frozen=True)
class Waypoint:
    name: str
    angles_rad: tuple[float, float, float, float]


@dataclass(frozen=True)
class Program:
    points: tuple[Waypoint, ...] = ()
    speed_deg_s: float = 45.0


@dataclass(frozen=True)
class Project:
    robot: RobotConfig
    joint_angles_rad: tuple[float, float, float, float]
    program: Program = Program()


class ProjectError(ValueError):
    """A project contains an unsupported format or invalid data."""


def _object(value, path):
    if not isinstance(value, dict):
        raise ProjectError(f"{path} cần là một đối tượng JSON.")
    return value


def _field(obj, key, path):
    if key not in obj:
        raise ProjectError(f"Thiếu trường {path}.{key}.")
    return obj[key]


def _number(value, path):
    if type(value) not in (int, float):
        raise ProjectError(f"{path} cần là một số hữu hạn.")
    try:
        number = float(value)
    except OverflowError:
        number = float("inf")
    if not isfinite(number):
        raise ProjectError(f"{path} cần là một số hữu hạn.")
    return number


def _array(value, count, path):
    if not isinstance(value, list) or len(value) != count:
        raise ProjectError(f"{path} cần có đúng {count} phần tử.")
    return value


def _vector(value, count, path):
    return tuple(_number(item, f"{path}[{i}]") for i, item in enumerate(_array(value, count, path)))


def _read_joint(value, path):
    data = _object(value, path)
    axis = _vector(_field(data, "axis", path), 3, f"{path}.axis")
    direction = _field(data, "direction", path)
    if type(direction) is not int or direction not in (-1, 1):
        raise ProjectError(f"{path}.direction cần là 1 hoặc -1.")
    numbers = {
        key: _number(_field(data, key, path), f"{path}.{key}")
        for key in ("min_rad", "max_rad", "zero_offset_rad")
    }
    try:
        return JointConfig(axis=axis, direction=direction, **numbers)
    except ValueError as error:
        raise ProjectError(f"{path}: {error}") from error


def _read_robot(value):
    data = _object(value, "robot")
    dimensions = {
        key: _number(_field(data, key, "robot"), f"robot.{key}") for key in _DIMENSIONS
    }
    joints = {
        key: _read_joint(_field(data, key, "robot"), f"robot.{key}") for key in _JOINT_NAMES
    }
    path = "robot.tool"
    tool = _object(_field(data, "tool", "robot"), path)
    tool_config = ToolConfig(
        **{
            key: _vector(_field(tool, key, path), 3, f"{path}.{key}")
            for key in ("translation_m", "rpy_rad")
        }
    )
    try:
        return RobotConfig(**joints, **dimensions, tool=tool_config)
    except ValueError as error:
        raise ProjectError(f"robot: {error}") from error


def _compute_tcp(project):
    try:
        tcp = forward_kinematics(project.robot, project.joint_angles_rad).tcp
    except ValueError as error:
        raise ProjectError(f"state.joint_angles_rad: {error}") from error
    if not np.isfinite(tcp).all():
        raise ProjectError("state.cartesian_pose vượt phạm vi tính toán.")
    return tcp


def _read_program(value):
    data = _object(value, "program")
    speed = _number(_field(data, "speed_deg_s", "program"), "program.speed_deg_s")
    if not 0.1 <= speed <= 360:
        raise ProjectError("program.speed_deg_s ngoài giới hạn 0,1–360.")
    rows = _field(data, "points", "program")
    if not isinstance(rows, list):
        raise ProjectError("program.points cần là danh sách.")
    points = []
    for i, row in enumerate(rows):
        path = f"program.points[{i}]"
        row = _object(row, path)
        name = _field(row, "name", path)
        if not isinstance(name, str) or not name.strip():
            raise ProjectError(f"{path}.name cần có tên điểm.")
        angles = _vector(_field(row, "angles_rad", path), 4, f"{path}.angles_rad")
        points.append(Waypoint(name, angles))
    return Program(tuple(points), speed)


def _read_project(document):
    root = _object(document, "Dự án")
    version = _field(root, "schema_version", "Dự án")
    if type(version) is not int or version not in (1, SCHEMA_VERSION):
        raise ProjectError(f"schema_version {version!r} chưa được hỗ trợ.")

    robot = _read_robot(_field(root, "robot", "Dự án"))
    state = _object(_field(root, "state", "Dự án"), "state")
    if _field(state, "source", "state") != STATE_SOURCE:
        raise ProjectError("state.source cần là simulation.")
    angles = _vector(_field(state, "joint_angles_rad", "state"), 4, "state.joint_angles_rad")
    program = Program() if version == 1 else _read_program(_field(root, "program", "Dự án"))
    project = Project(robot, angles, program)
    tcp = _compute_tcp(project)

    path = "state.cartesian_pose"
    cartesian = _object(_field(state, "cartesian_pose", "state"), path)
    translation = _vector(_field(cartesian, "translation_m", path), 3, f"{path}.translation_m")
    rotation_path = f"{path}.rotation_matrix"
    rotation = [
        _vector(row, 3, f"{rotation_path}[{i}]")
        for i, row in enumerate(_array(_field(cartesian, "rotation_matrix", path), 3, rotation_path))
    ]
    if not (
        np.allclose(tcp[:3, 3], translation, rtol=1e-10, atol=1e-12)
        and np.allclose(tcp[:3, :3], rotation, rtol=0, atol=1e-10)
    ):
        raise ProjectError(f"{path} không khớp với cấu hình robot và góc khớp.")
    return project


def load_project(path: Path) -> Project:
    """Read and validate a project before callers replace their current state."""
    try:
        with path.open(encoding="utf-8") as stream:
            document = json.load(stream)
    except json.JSONDecodeError as error:
        raise ProjectError(f"JSON lỗi ở dòng {error.lineno}, cột {error.colno}.") from error
    except UnicodeDecodeError as error:
        raise ProjectError("File dự án cần dùng mã hóa UTF-8.") from error
    except ValueError as error:
        raise ProjectError("JSON chứa giá trị số không đọc được.") from error
    except RecursionError as error:
        raise ProjectError("JSON có quá nhiều cấp lồng nhau.") from error
    return _read_project(document)


def save_project(path: Path, project: Project) -> None:
    """Write a complete project beside its destination, then replace atomically."""
    tcp = _compute_tcp(project)
    document = {
        "schema_version": SCHEMA_VERSION,
        "robot": asdict(project.robot),
        "program": asdict(project.program),
        "state": {
            "source": STATE_SOURCE,
            "joint_angles_rad": project.joint_angles_rad,
            "cartesian_pose": {
                "translation_m": tcp[:3, 3].tolist(),
                "rotation_matrix": tcp[:3, :3].tolist(),
            },
        },
    }
    payload = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".robot-project-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
