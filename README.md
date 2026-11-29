# Robot Arm Studio

Giai đoạn 1 cung cấp mô hình cấu hình và động học thuận cho cánh tay bốn trục gồm đế xoay, vai, khuỷu và cổ tay gập. Hai mẫu tích hợp dùng chung một hàm tính tư thế. Kết quả có đủ các hệ trục để khung nhìn 3D ở giai đoạn sau đặt từng khâu và đầu công tác.

## Cài đặt và kiểm tra

Cần Python 3.11 trở lên. Chạy từ thư mục dự án.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

Trên Windows PowerShell, dùng `.\.venv\Scripts\Activate.ps1` để kích hoạt môi trường.

## Tính tư thế

```python
from math import radians

from robot_arm_studio.core import COMPACT_ARM, LONG_REACH_ARM, forward_kinematics

angles_rad = (0.0, 0.0, radians(90), 0.0)
for robot in (COMPACT_ARM, LONG_REACH_ARM):
    pose = forward_kinematics(robot, angles_rad)
    print((pose.tcp[:3, 3] * 1000).round(3))  # mm để hiển thị
```

Với khuỷu gập +90°, đầu công tác của mẫu nhỏ ở **(200, 0, 350) mm** và của mẫu tầm với dài ở **(320, 0, 550) mm**. Ở tư thế 0°, hai điểm lần lượt là **(450, 0, 100) mm** và **(710, 0, 160) mm**.

### Quy ước

- Đầu vào dùng mét và radian. Góc theo thứ tự đế, vai, khuỷu, cổ tay.
- Hệ tọa độ tay phải có gốc tại tâm đế, +Z đi lên và +X hướng từ vai ra trước khi các góc hình học bằng 0. Hai mẫu quay đế quanh +Z và gập ba khớp còn lại quanh −Y. Trục của mỗi khớp được khai báo trong hệ cục bộ ở tư thế góc hình học 0.
- `JointConfig` khai báo trục quay, giới hạn góc lệnh, chiều lệnh **+1** hoặc **−1** và độ lệch gốc. Góc hình học bằng `zero_offset_rad + direction * commanded_rad`. Giới hạn áp dụng cho góc lệnh, gồm cả hai đầu mút. Hàm trả lỗi kèm tên khớp khi một góc vượt giới hạn.
- `RobotConfig` lưu chiều cao đế và chiều dài các khâu. Khớp vai nằm theo +Z của đế. Khuỷu, cổ tay và mặt bích lần lượt nằm theo +X của hệ trục liền trước. `ToolConfig` lưu vị trí và roll/pitch/yaw của TCP trong hệ mặt bích, với ma trận quay `Rz(yaw) @ Ry(pitch) @ Rx(roll)`.
- `RobotPose` trả ma trận đồng nhất 4×4 cho đế, vai, khuỷu, cổ tay, mặt bích và TCP. Mỗi ma trận đổi điểm từ hệ trục cục bộ sang hệ gốc đế bằng `T @ [x, y, z, 1]`. Vị trí nằm ở `T[:3, 3]` và hướng ở `T[:3, :3]`.

Có thể tùy biến mẫu bằng `dataclasses.replace`. Ví dụ sau đảo chiều lệnh của khuỷu và giữ nguyên hình học.

```python
from dataclasses import replace

from robot_arm_studio.core import COMPACT_ARM

robot = replace(COMPACT_ARM, elbow=replace(COMPACT_ARM.elbow, direction=-1))
```
