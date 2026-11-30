# Robot Arm Studio

Robot Arm Studio mô phỏng cánh tay bốn trục gồm đế xoay, vai, khuỷu và cổ tay gập. Hai mẫu tích hợp dùng chung lõi động học thuận để đặt từng khâu trong khung nhìn 3D và hiển thị tọa độ đầu công tác (TCP).

## Cài bản phát hành 0.2.0

Cài từ file wheel bằng Python 3.11 trở lên. Máy cần môi trường đồ họa hỗ trợ OpenGL và kết nối để pip tải các phụ thuộc.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install "./dist/robot_arm_studio-0.2.0-py3-none-any.whl[desktop]"
robot-arm-studio
```

Nếu đã tải wheel riêng, thay đường dẫn trong lệnh cài bằng đường dẫn tới file. Trên Windows PowerShell, dùng `.\.venv\Scripts\Activate.ps1` để kích hoạt môi trường. Cũng có thể chạy bằng `python -m robot_arm_studio`.

Từ thư mục mã nguồn, tạo lại wheel và gói mã nguồn bằng `python -m pip install build` rồi `python -m build`. Kết quả nằm trong `dist/`.

## Chạy từ mã nguồn

Cần Python 3.11 trở lên và môi trường đồ họa có OpenGL. Chạy từ thư mục dự án.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[desktop]'
python -m robot_arm_studio
```

Trên Windows PowerShell, dùng `.\.venv\Scripts\Activate.ps1` để kích hoạt môi trường.

Chọn **Cánh tay nhỏ** hoặc **Tầm với dài**, sau đó dùng bốn thanh trượt để điều khiển các khớp. Nhập chiều dài cẳng tay theo mm và nhấn Enter để cập nhật hình 3D và tọa độ TCP. Kéo chuột trong khung nhìn để xoay và cuộn để thu phóng. **Về tư thế gốc** đưa bốn góc lệnh về 0° và **Đặt lại góc nhìn** đưa camera về góc mặc định. Hệ trục gốc đế dùng mũi tên dài, hệ trục TCP dùng mũi tên ngắn tại đầu công tác. X có màu đỏ, Y màu lục và Z màu lam.

### Đi tới tọa độ TCP

Bấm **Đi tới tọa độ TCP…**, nhập X, Y, Z theo mm trong hệ trục gốc đế rồi bấm **Áp dụng**. Ứng dụng tìm góc lệnh trong giới hạn của từng khớp, ưu tiên thử từ tư thế hiện tại. Khi tìm được nghiệm, mô hình 3D, các thanh trượt và tọa độ TCP cập nhật cùng nhau. Hướng TCP phụ thuộc vào nghiệm tìm được.

Bộ giải số nhắm đến sai số vị trí tối đa 0,05 mm. Nếu không tìm được nghiệm trong giới hạn khớp, hộp thoại giữ tọa độ đã nhập để bạn sửa và giữ nguyên tư thế đang mô phỏng.

### Lập và phát quỹ đạo

1. Mở **Quỹ đạo…**. Giữ cửa sổ này mở và dùng thanh trượt hoặc **Đi tới tọa độ TCP…** để đặt robot vào tư thế mong muốn.
2. Bấm **Ghi tư thế hiện tại** cho từng điểm theo thứ tự muốn chạy. Có thể chọn một điểm trong danh sách để xóa.
3. Chọn tốc độ tối đa của mỗi khớp theo °/s và bấm **Phát**. Robot đi từ tư thế hiện tại qua các điểm theo thứ tự đã ghi. Bấm **Dừng** để giữ tư thế đang mô phỏng.

Mỗi đoạn nội suy tuyến tính theo góc khớp, vì vậy đường đi của TCP trong không gian có thể cong. Danh sách điểm chỉ tồn tại trong phiên hiện tại và được xóa khi thay dự án hoặc cấu hình robot. File dự án vẫn lưu tư thế hiện tại.

### Tạo và lưu dự án

1. Bấm **Mới…**, chọn một mẫu rồi nhập kích thước, vị trí và hướng TCP. Thẻ **Các khớp** cho chỉnh trục quay, chiều lệnh, độ lệch gốc và giới hạn góc của từng khớp. Dùng **Chỉnh cấu hình…** để sửa robot của dự án đang mở.
2. Dùng bốn thanh trượt để kiểm tra cấu hình. Với khớp có khoảng góc loại trừ 0°, **Về tư thế gốc** dùng giới hạn gần 0° nhất. Khớp có hai giới hạn bằng nhau giữ cố định tại góc đó.
3. Bấm **Lưu** hoặc **Lưu thành…**, chọn file `.json`. **Mở…** khôi phục cấu hình và góc đã lưu để dựng lại robot và TCP. Dấu `*` cạnh tên dự án báo có thay đổi chưa lưu.

JSON có `schema_version: 1` và lưu theo mét, radian. `robot` chứa cấu hình. Trong `state`, `joint_angles_rad` lưu góc lệnh theo thứ tự đế, vai, khuỷu, cổ tay. `cartesian_pose` lưu vị trí và ma trận quay TCP, còn `source` ghi `simulation`. Khi mở file, app đối chiếu tư thế đã lưu với kết quả động học thuận trước khi thay dự án đang mở. Khi lưu đè, app ghi xong file tạm trong cùng thư mục rồi thay file đích.

### Kiểm tra

```sh
python -m unittest discover -s tests -v
```

Các ca kiểm thử giao diện cần cài phần phụ thuộc `desktop` và chạy trong phiên có màn hình. Trên Linux, có thể dùng X11 hoặc Wayland. Để chỉ dùng lõi động học, cài bằng `python -m pip install -e .`.

## Tính tư thế từ Python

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
