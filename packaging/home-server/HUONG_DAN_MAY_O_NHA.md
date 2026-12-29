# Hướng dẫn chạy Nova Server trên máy ở nhà (1-Click)

## Yêu cầu trên máy ở nhà
- Windows 10/11
- Đã cài **Python 3.12+** (nhớ tích **Add Python to PATH**)

## Các bước cài đặt (chỉ làm 1 lần duy nhất)
1. Tải (hoặc `git clone`) thư mục `Nova` về máy ở nhà (ổ `D:\Nova` hay `E:\Nova` đều được).
2. Nếu muốn mang theo cấu hình, hội thoại và tài khoản đã thiết lập: chép riêng các tệp/thư mục cá nhân sau qua USB/ổ cứng (không đẩy lên Git):
   - `.env`
   - `server/settings.json`, `server/.secret_key`, `server/conversations.db`
   - `brains/`
3. Mở thư mục `packaging\home-server\` và **bấm đúp vào `Cai_Dat_May_O_Nha.bat`**.

## Script tự động làm gì?
- Tự tạo `.venv` và cài toàn bộ thư viện trong `requirements.txt` (nếu máy chưa có).
- Tự gán `NOVA_PRIMARY_HOST` trong `.env` theo đúng tên máy ở nhà để không bị chặn quyền chạy.
- Tự tạo phím khởi động cùng Windows (`Startup\NovaCloudServer.vbs`) và tác vụ giữ sống mỗi 1 phút (`NovaCloudWatchdog`).
- Tự bật server và kiểm tra `http://127.0.0.1:7788/health`.

## Sau khi cài xong
- **Cứ bật máy ở nhà là Nova Server tự chạy ngầm.**
- Truy cập nhanh trên máy: `http://127.0.0.1:7788`
- Bật/tắt thủ công khi cần: bấm đúp `Bat_Nova.bat` hoặc `Tat_Nova.bat`.
- Nếu muốn truy cập từ xa qua link Cloudflare (`kuro-velvet-9x.topcongcuai.net`), chỉ cần cài thêm `cloudflared` và chạy `cloudflared service install <TUNNEL_TOKEN>` trên máy ở nhà (và tắt `cloudflared` ở máy cũ để tránh chạy 2 máy cùng lúc).
