# Rejoin Remote (MVP)

Hệ thống quản lý tối đa 100 cloud Android devices:
- FastAPI backend + PostgreSQL trên Render.
- Agent Python chạy trong Termux.
- Dashboard web để xem thiết bị và gửi lệnh mở Roblox bằng Android intent.
- Mỗi thiết bị có token riêng; admin token chỉ dùng ở dashboard.

## Deploy Render
1. Tạo GitHub repository, upload toàn bộ thư mục này.
2. Trên Render chọn **New > Blueprint**, kết nối repository và deploy `render.yaml`.
3. Mở Web Service > Environment, lấy `ADMIN_TOKEN`. Giữ bí mật.
4. Mở URL service để vào dashboard.

## Enroll từng thiết bị
Dùng admin token để gọi endpoint:
```bash
curl -X POST "$BACKEND/api/devices/enroll" \
 -H "X-Admin-Token: $ADMIN_TOKEN" -H "Content-Type: application/json" \
 -d '{"device_id":"cloud-001","name":"Cloud 001","enroll_token":"unused"}'
```
Phản hồi có `device_token`. Lưu token đó cho đúng thiết bị. Lặp lại với cloud-002 ... cloud-100.
> MVP hiện tại dùng admin token để enroll; trường `enroll_token` là placeholder và sẽ được thay bằng cơ chế enrollment riêng ở bản tiếp theo.

## Cài Agent trên cloud phone
Đưa `agent/agent.py` lên thiết bị, cài Termux Python, rồi:
```bash
python agent.py setup
python agent.py
```
Nhập backend URL, device ID và device token.

## Lệnh chạy
Dashboard > nhập `ADMIN_TOKEN` > Load devices > chọn thiết bị > nhập URL Roblox game/private server > Send.

## Giới hạn MVP
- Agent chỉ gửi Android VIEW intent để mở URL Roblox chính thức; nó không đọc cookie, mật khẩu, hoặc điều khiển tài khoản.
- Auto-rejoin khi phát hiện game crash/disconnect, server hopping, remote shell, file manager, và autoexec chưa được bật trong MVP. Cần bổ sung cơ chế trạng thái ứng dụng và whitelist lệnh trước khi triển khai.
- Render PostgreSQL được dùng vì filesystem của web service không đảm bảo lưu dữ liệu lâu dài.
- Dùng HTTPS, giữ token bí mật, và giới hạn quyền truy cập dashboard.
