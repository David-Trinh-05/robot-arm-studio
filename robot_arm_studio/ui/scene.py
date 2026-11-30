"""Render the transforms returned by the robot core."""

import os

import numpy as np
import pyvista as pv

from ..core import RobotConfig, RobotPose, forward_kinematics

os.environ["QT_API"] = "pyside6"
from pyvistaqt import QtInteractor


class RobotScene(QtInteractor):
    """Persistent meshes for the links, joints and coordinate frames."""

    def __init__(self, parent=None):
        super().__init__(parent, auto_update=False, multi_samples=4)
        self.set_background("#101923", top="#243347")

        grid = pv.Plane(
            center=(0.0, 0.0, -0.021), i_size=1.8, j_size=1.8,
            i_resolution=18, j_resolution=18,
        )
        self._add(grid, "#344454", style="wireframe", lighting=False)
        plate = pv.Cylinder(
            center=(0.0, 0.0, -0.010), direction=(0, 0, 1), radius=0.077, height=0.020,
        )
        self._add(plate, "#8295A6")
        self._column = self._add(
            pv.Cylinder(center=(0, 0, 0.5), direction=(0, 0, 1), radius=0.037, height=1),
            "#9EAFBC",
        )
        self.links = {
            "shoulder": self._add(pv.Cube(center=(0.5, 0, 0)), "#48C7AE"),
            "elbow": self._add(pv.Cube(center=(0.5, 0, 0)), "#65D6BF"),
            "wrist": self._add(pv.Cube(center=(0.5, 0, 0)), "#9AAEC3"),
        }
        self._joints = {
            name: self._add(
                pv.Cylinder(direction=(0, 1, 0), radius=radius, height=radius * 1.5),
                "#B9C8D1",
            )
            for name, radius in (
                ("shoulder", 0.045), ("elbow", 0.035), ("wrist", 0.026), ("flange", 0.018)
            )
        }
        self._tool_mesh = pv.Line((0.0, 0.0, 0.0), (0.01, 0.0, 0.0))
        self._add(self._tool_mesh, "#FFD18A", line_width=6, render_lines_as_tubes=True)
        self.tcp_marker = self._add(pv.Sphere(radius=0.009), "#FFD18A")
        self._add_axes(0.23)
        self.tcp_axes = self._add_axes(0.07)

    def preview_program(self, robot, start, waypoints, selected):
        self.remove_actor("program-path", render=False)
        self.remove_actor("program-selection", render=False)
        positions = []
        marker = None
        previous = start
        for index, point in enumerate(waypoints):
            try:
                endpoint = forward_kinematics(robot, point.angles_rad).tcp[:3, 3]
            except ValueError:
                # Playback rejects the whole program if any stored command is invalid.
                positions.clear()
                break
            if index == selected:
                marker = endpoint
            for angles in np.linspace(previous, point.angles_rad, 33):
                positions.append(forward_kinematics(robot, angles).tcp[:3, 3])
            previous = point.angles_rad
        if positions:
            self.add_mesh(pv.lines_from_points(np.asarray(positions)), name="program-path",
                          color="#F5CF70", line_width=3, lighting=False,
                          pickable=False, reset_camera=False, render=False)
        if marker is not None:
            self.add_mesh(pv.Sphere(radius=0.012, center=marker), name="program-selection",
                          color="#EE73CC", pickable=False, reset_camera=False, render=False)
        self.render()

    def _add(self, mesh, color, **options):
        return self.add_mesh(
            mesh, color=color, pickable=False, reset_camera=False, render=False, **options
        )

    def _add_axes(self, length):
        return tuple(
            self._add(pv.Arrow(direction=axis, scale=length), color, lighting=False)
            for axis, color in (
                ((1, 0, 0), "#FF697A"), ((0, 1, 0), "#61D694"), ((0, 0, 1), "#6AAEFF")
            )
        )

    def update_pose(self, robot: RobotConfig, pose: RobotPose) -> None:
        self._column.user_matrix = pose.base_yaw @ np.diag((1, 1, robot.base_height_m, 1))
        self._column.visibility = robot.base_height_m > 0
        for name, length, thickness in (
            ("shoulder", robot.upper_arm_length_m, 0.056),
            ("elbow", robot.forearm_length_m, 0.042),
            ("wrist", robot.wrist_length_m, 0.033),
        ):
            self.links[name].user_matrix = getattr(pose, name) @ np.diag(
                (length, thickness, thickness, 1)
            )
            self.links[name].visibility = length > 0

        for name, actor in self._joints.items():
            actor.user_matrix = getattr(pose, name)

        self._tool_mesh.points = np.stack((pose.flange[:3, 3], pose.tcp[:3, 3]))
        self.tcp_marker.user_matrix = pose.tcp
        for actor in self.tcp_axes:
            actor.user_matrix = pose.tcp

        points = np.stack(
            [getattr(pose, frame)[:3, 3] for frame in (
                "base_yaw", "shoulder", "elbow", "wrist", "flange", "tcp"
            )]
        )
        self._focus_bounds = tuple(
            bound
            for low, high in zip(points.min(axis=0), points.max(axis=0))
            for bound in (low - 0.12, high + 0.12)
        )
        self.reset_camera_clipping_range()
        self.render()

    def reset_view(self) -> None:
        self.camera_position = [(1.0, -1.5, 1.0), (0, 0, 0), (0, 0, 1)]
        self.reset_camera(bounds=self._focus_bounds)
