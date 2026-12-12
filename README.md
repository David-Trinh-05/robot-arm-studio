# Robot Arm Studio

Robot Arm Studio simulates a four-axis robot arm made of a rotating base, shoulder, elbow and wrist flexion. Two built-in models share one forward-kinematics core that places each link in a 3D view and shows the tool centre point (TCP) coordinates.

The interface of the Python desktop app is in Vietnamese. Button names below are given in English, with the on-screen Vietnamese label in parentheses the first time it appears.

## Standalone build for Ubuntu and Windows

Extract the whole package and keep the `_internal` folder next to the executable. On Ubuntu 24.04 x64, run `./RobotArmStudio/RobotArmStudio`. On Windows x64, open `RobotArmStudio.exe` in the `RobotArmStudio` folder. The package bundles Python and the app's libraries. The machine still needs a graphical environment and an OpenGL-capable driver.

To build it yourself, run the following in a separate Python 3.12 environment on the target operating system. PyInstaller builds an executable for the operating system it runs on.

```sh
python -m pip install ".[desktop,bundle]"
python -m PyInstaller --noconfirm --clean --onedir --windowed --name RobotArmStudio --paths . packaging/launcher.py
```

The `dist/RobotArmStudio` folder holds the standalone build. The **Build desktop apps** GitHub Actions workflow packages the app for both Ubuntu and Windows and provides the archives under **Artifacts** of the run.

## Install release 0.3.0

Install from the wheel file with Python 3.11 or newer. The machine needs a graphical environment with OpenGL support and a connection so pip can download the dependencies.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install "./dist/robot_arm_studio-0.3.0-py3-none-any.whl[desktop]"
robot-arm-studio
```

If you downloaded the wheel separately, replace the path in the install command with the path to the file. On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`. You can also run the app with `python -m robot_arm_studio`.

From the source folder, rebuild the wheel and the source package with `python -m pip install build` and then `python -m build`. The output goes to `dist/`.

## Run from source

Requires Python 3.11 or newer and a graphical environment with OpenGL. Run from the project folder.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[desktop]'
python -m robot_arm_studio
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`.

Choose **Compact arm** (*Cánh tay nhỏ*) or **Long reach** (*Tầm với dài*), then drive the joints with the four sliders. Type the forearm length in mm and press Enter to update the 3D view and the TCP coordinates. Drag the mouse in the view to rotate and scroll to zoom. **Home pose** (*Về tư thế gốc*) sets the four commanded angles back to 0° and **Reset view** (*Đặt lại góc nhìn*) returns the camera to its default angle. The base frame uses long arrows and the TCP frame uses short arrows at the tool tip. X is red, Y is green and Z is blue.

### Go to a TCP position

Click **Go to TCP…** (*Đi tới tọa độ TCP…*), enter X, Y, Z in mm in the base frame, and click **Apply** (*Áp dụng*). The app searches for commanded angles within each joint's limits and tries the current pose first. When it finds a solution, the 3D model, the sliders and the TCP coordinates update together. The TCP orientation depends on the solution found.

The numerical solver targets a position error of at most 0.05 mm. If no solution exists within the joint limits, the dialog keeps the coordinates you entered so you can correct them, and the simulated pose is left unchanged.

### Build and play a trajectory

1. Open **Trajectory…** (*Quỹ đạo…*). Keep this window open and use the sliders or **Go to TCP…** to put the robot in the pose you want.
2. Click **Record current pose** (*Ghi tư thế hiện tại*) for each waypoint, in the order you want them executed. You can select a waypoint in the list to delete it.
3. Choose the maximum speed of each joint in °/s and click **Play** (*Phát*). The robot moves from its current pose through the recorded waypoints in order. Click **Stop** (*Dừng*) to hold the simulated pose.

Each segment is interpolated linearly in joint angles, so the TCP path in space can be curved. The yellow line previews the TCP path from the current pose through the waypoints. The selected waypoint is pink. Use **Rename** (*Đổi tên*), **Update pose** (*Cập nhật tư thế*), **Up** (*Lên*) and **Down** (*Xuống*) to edit the program. Save the project to keep names, order, joint angles and playback speed. When you change the configuration, waypoints keep their taught angles; the list flags waypoints that exceed the limits so you can fix them before playing.

### Create and save a project

1. Click **New…** (*Mới…*), choose a template, and enter the dimensions, position and orientation of the TCP. The **Joints** tab (*Các khớp*) lets you edit each joint's rotation axis, command direction, zero offset and angle limits. Use **Edit configuration…** (*Chỉnh cấu hình…*) to change the robot of the open project.
2. Use the four sliders to check the configuration. For a joint whose allowed range excludes 0°, **Home pose** uses the limit closest to 0°. A joint whose two limits are equal stays fixed at that angle.
3. Click **Save** (*Lưu*) or **Save as…** (*Lưu thành…*) and choose a `.json` file. **Open…** (*Mở…*) restores the saved configuration and angles and rebuilds the robot and its TCP. An `*` next to the project name means there are unsaved changes.

The app reads version 1 projects with an empty program. New JSON files use `schema_version: 2` and store metres and radians. `robot` holds the configuration. Inside `state`, `joint_angles_rad` stores the commanded angles in the order base, shoulder, elbow, wrist. `cartesian_pose` stores the TCP position and rotation matrix, and `source` is `simulation`. When it opens a file, the app checks the saved pose against the forward-kinematics result before it replaces the open project. When it overwrites a file, the app writes a temporary file in the same folder first and then replaces the target.

### Tests

```sh
python -m unittest discover -s tests -v
```

The interface tests need the `desktop` dependencies and a session with a display. On Linux you can use X11 or Wayland. To use only the kinematics core, install it with `python -m pip install -e .`.

## Compute a pose from Python

```python
from math import radians

from robot_arm_studio.core import COMPACT_ARM, LONG_REACH_ARM, forward_kinematics

angles_rad = (0.0, 0.0, radians(90), 0.0)
for robot in (COMPACT_ARM, LONG_REACH_ARM):
    pose = forward_kinematics(robot, angles_rad)
    print((pose.tcp[:3, 3] * 1000).round(3))  # mm for display
```

With the elbow bent by +90°, the tool tip of the compact model is at **(200, 0, 350) mm** and that of the long-reach model is at **(320, 0, 550) mm**. At the 0° pose, the two points are **(450, 0, 100) mm** and **(710, 0, 160) mm** respectively.

### Conventions

- Inputs are in metres and radians. Angles are ordered base, shoulder, elbow, wrist.
- The frame is right-handed with its origin at the base centre, +Z pointing up, and +X pointing forward from the shoulder when the geometric angles are zero. Both models rotate the base about +Z and bend the other three joints about −Y. Each joint's axis is declared in the local frame at geometric angle 0.
- `JointConfig` declares the rotation axis, the commanded-angle limits, the command direction (**+1** or **−1**) and the zero offset. The geometric angle equals `zero_offset_rad + direction * commanded_rad`. Limits apply to the commanded angle, including both end points. The function returns an error naming the joint when an angle is outside its limits.
- `RobotConfig` stores the base height and the link lengths. The shoulder joint lies along the base's +Z. The elbow, wrist and flange lie along +X of the preceding frame. `ToolConfig` stores the TCP position and roll/pitch/yaw in the flange frame, with the rotation matrix `Rz(yaw) @ Ry(pitch) @ Rx(roll)`.
- `RobotPose` returns a 4×4 homogeneous matrix for the base, shoulder, elbow, wrist, flange and TCP. Each matrix maps a point from the local frame to the base frame with `T @ [x, y, z, 1]`. The position is in `T[:3, 3]` and the orientation in `T[:3, :3]`.

You can customise a model with `dataclasses.replace`. The example below reverses the elbow's command direction and keeps the geometry unchanged.

```python
from dataclasses import replace

from robot_arm_studio.core import COMPACT_ARM

robot = replace(COMPACT_ARM, elbow=replace(COMPACT_ARM.elbow, direction=-1))
```

## Studio interface with React and Tauri

In the `desktop` folder, run `npm ci` and then `npm run tauri dev` to open the simulation bench. The interface uses TypeScript, React, Vite, Tailwind CSS and Three.js. Rust handles the desktop file-save commands. You need Node.js 22.12+ or 20.19+, Rust, and the Tauri development tools for your operating system.

On Ubuntu, use `npm run tauri build -- --bundles deb`. On Windows, use `npm run tauri build -- --bundles nsis`. The installers are in `src-tauri/target/release/bundle/` on the build machine.

The new workspace has two robot models, joint control, TCP coordinates, waypoint recording and editing, path preview, program playback, and saving and opening `.studio.json` sessions. The Python app currently supports the JSON projects of the Python interface, custom joint configurations and inverse kinematics.
