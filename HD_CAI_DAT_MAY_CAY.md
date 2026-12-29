# HƯỚNG DẪN CÀI ĐẶT MYBIS OS TỪ A-Z TRÊN MÁY TÍNH CÂY (WINDOWS SERVER)
> **DÀNH CHO AI AGENT / OPERATOR THỰC THI TRÊN MÁY TÍNH CÂY (DESKTOP PC)**  
> Nhánh mã nguồn chính thức: `mybis`  
> Repository: `https://github.com/nhnmybmedia2025-pixel/javis-os.git`

---

## 🎯 MỤC TIÊU CỦA AGENT
Cài đặt hoàn chỉnh hệ thống **Mybis (Javis OS)** trên máy tính cây Windows để đóng vai trò là **Production Server chạy 24/24**, phục vụ:
1. Bot Zalo thông minh kết nối liên tục 24/24.
2. Web Dashboard Mybis chạy ngầm tại cổng `7777`.
3. Tự động khởi động lại khi Windows reboot/mất điện.
4. Tích hợp sẵn cơ chế cập nhật 1-Click (`update-mybis.bat`) từ GitHub.

---

## 📋 CHECKLIST CÁC BƯỚC THỰC HIỆN

```mermaid
flowchart TD
    S1[Bước 1: Kiểm tra Python & Git] --> S2[Bước 2: Clone repository nhánh mybis]
    S2 --> S3[Bước 3: Tạo .venv & Cài requirements.txt]
    S3 --> S4[Bước 4: Nạp Cấu hình & Trí nhớ settings.json, .secret_key, brains/]
    S4 --> S5[Bước 5: Cài đặt Antigravity CLI agy & Đăng nhập]
    S5 --> S6[Bước 6: Kích hoạt Auto-startup 24/24 & Shortcut Desktop]
    S6 --> S7[Bước 7: Chạy kiểm tra nghiệm thu Acceptance Tests]
```

---

## BƯỚC 1: KIỂM TRA MÔI TRƯỜNG HỆ THỐNG
Agent chạy các lệnh PowerShell sau để kiểm tra:

```powershell
# 1. Kiểm tra Python (Bắt buộc >= 3.12)
python --version

# 2. Kiểm tra Git
git --version
```

- Nếu máy chưa có Python: Tải và cài đặt Python 3.12 từ `https://www.python.org/downloads/` (Bắt buộc tích chọn **"Add Python to PATH"**).
- Nếu máy chưa có Git: Tải và cài đặt Git từ `https://git-scm.com/`.

---

## BƯỚC 2: TẢI MÃ NGUỒN TỪ GITHUB
Chọn thư mục cài đặt mặc định: `D:\Javis trợ Lý` (hoặc `C:\Javis trợ Lý` nếu máy không có ổ D).

Agent chạy lệnh:
```powershell
# Chuyển vào ổ đĩa muốn cài đặt (ví dụ D:)
cd D:\

# Clone chính xác nhánh mybis
git clone -b mybis https://github.com/nhnmybmedia2025-pixel/javis-os.git "Javis trợ Lý"

# Đi vào thư mục vừa tải
cd "D:\Javis trợ Lý"
```

---

## BƯỚC 3: KHỞI TẠO VIRTUAL ENVIRONMENT & CÀI ĐẶT THƯ VIỆN
Tại thư mục gốc `D:\Javis trợ Lý`, Agent chạy:

```powershell
# 1. Tạo môi trường ảo .venv
python -m venv .venv

# 2. Nâng cấp pip và cài đặt toàn bộ thư viện phụ thuộc
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
```

---

## BƯỚC 4: NẠP DỮ LIỆU CẤU HÌNH & TRÍ NHỚ (QUAN TRỌNG ⚠️)
Vì lý do an toàn bảo mật, GitHub không lưu các file token Zalo và dữ liệu bộ nhớ (nằm trong `.gitignore`).

**QUY ĐỊNH PHÂN CHIA BOT:**
- **Máy cây (Production 24/24):** Vận hành chính thức bot **`Bot MybisSuporter`** (Username: `@bot.NevWRBeD`).
- **Laptop (Development):** Vận hành bot test riêng **`Bot Mybis01`** (Username: `@bot.TNsbfvOI`).

Gói cấu hình dành riêng cho máy cây đã được chuẩn bị sẵn thành file zip:
👉 **`cau_hinh_may_cay_MybisSuporter.zip`** *(được chép từ Desktop của máy laptop sang)*.

Gói này đã chứa sẵn:
1. `server\settings.json` *(Đã cấu hình sẵn Token của Bot MybisSuporter và whitelist chat_id của Phan Anh)*
2. `server\.secret_key` *(Chìa khóa giải mã bí mật)*
3. `server\mcp_servers.json` *(Cấu hình kết nối Meta Ads Graph API)*
4. `server\.oauth_mcp.json` *(Token OAuth Meta Ads đã xác thực sẵn 120 tài khoản quảng cáo)*
5. Thư mục `brains\` *(Toàn bộ trí nhớ, ghi chú của Mybis)*

**Lệnh kiểm tra của Agent:**
```powershell
$hasSettings = Test-Path "server\settings.json"
$hasSecretKey = Test-Path "server\.secret_key"
$hasMcp = Test-Path "server\mcp_servers.json"
$hasOAuth = Test-Path "server\.oauth_mcp.json"
$hasBrains = Test-Path "brains"

if (-not $hasSettings -or -not $hasSecretKey -or -not $hasBrains -or -not $hasMcp -or -not $hasOAuth) {
    Write-Warning "THIẾU DỮ LIỆU: Vui lòng giải nén file 'cau_hinh_may_cay_MybisSuporter.zip' và dán đè vào thư mục 'Javis trợ Lý' này!"
} else {
    Write-Host "Dữ liệu cấu hình, bộ nhớ và kết nối Meta Ads cho Bot MybisSuporter đã sẵn sàng!" -ForegroundColor Green
}
```

---

## BƯỚC 5: CÀI ĐẶT ANTIGRAVITY CLI (`agy`) ĐỂ CHẠY AI
Mybis sử dụng mô hình Google Gemini 3.8 thông qua Antigravity CLI chính chủ.

Agent chạy lệnh cài đặt:
```powershell
irm https://antigravity.google/cli/install.ps1 | iex
```

Sau khi cài đặt xong, yêu cầu người vận hành (hoặc agent mở terminal):
```powershell
agy
```
*Trình duyệt sẽ mở để người dùng đăng nhập tài khoản Google của họ một lần duy nhất.*

---

## BƯỚC 6: BẬT TỰ ĐỘNG CHẠY 24/24 & TẠO PHÍM TẮT DESKTOP
Agent kích hoạt cơ chế chạy ngầm khi Windows khởi động và tạo shortcut Desktop:

```powershell
cmd.exe /c javis-autostart.bat install
```

**Kết quả bước này tự động làm:**
1. Thêm tác vụ khởi động ngầm vào thư mục `Startup` của Windows.
2. Tạo 2 shortcut ngay trên Desktop máy cây:
   - 🔄 **`Cập nhật Mybis.lnk`**: Dùng để bấm đúp cập nhật code mới từ GitHub mỗi khi có phát hành mới.
   - 🌐 **`Mybis Dashboard.lnk`**: Mở giao diện web bảng điều khiển Mybis.

**Cấu hình chống Sleep Windows:**
Agent nhắc người vận hành:
- Vào Windows **Settings** $\rightarrow$ **System** $\rightarrow$ **Power & sleep** $\rightarrow$ đặt **Sleep: Never** (Không bao giờ tắt máy khi cắm điện).

---

## BƯỚC 7: KHỞI ĐỘNG VÀ KIỂM TRA NGHIỆM THU (ACCEPTANCE TESTS)

### 1. Khởi động server Mybis
```powershell
cmd.exe /c start-javis.bat
Start-Sleep -Seconds 4
```

### 2. Kiểm tra trạng thái sức khỏe Server (Health check)
```powershell
$health = Invoke-RestMethod -Uri "http://127.0.0.1:7777/health"
Write-Host "Server status: $($health.status)" -ForegroundColor Green
```
*Tiêu chí đạt: `status: ok`.*

### 3. Kiểm tra trạng thái Bot Zalo (Phải là Bot MybisSuporter)
```powershell
$zalo = Invoke-RestMethod -Uri "http://127.0.0.1:7777/zalo-bot/status"
Write-Host "Zalo Bot Status: $($zalo.status), Bot: $($zalo.bot_name)" -ForegroundColor Green
```
*Tiêu chí đạt: `running: true`, `status: polling`, `bot_name: bot.NevWRBeD` (`Bot MybisSuporter`).*

### 4. Gửi tin nhắn test ra Zalo của chủ nhân
```powershell
$test = Invoke-RestMethod -Uri "http://127.0.0.1:7777/zalo-bot/test" -Method Post
Write-Host "Kết quả gửi test Zalo: sent=$($test.sent), error=$($test.error)" -ForegroundColor Green
```
*Tiêu chí đạt: `sent: 1`, Zalo điện thoại của chủ nhân nhận được tin nhắn chào mừng từ **Bot MybisSuporter**.*

### 5. Kiểm tra kết nối Meta Ads (Facebook Ads Graph API)
```powershell
$conn = Invoke-RestMethod -Uri "http://127.0.0.1:7777/connect/health"
$metaOk = $conn.health.'98024e3271d4'.ok
Write-Host "Trạng thái Meta Ads: $(if ($metaOk) { 'ĐÃ SẴN SÀNG (120 tài khoản)' } else { 'CHƯA KẾT NỐI' })" -ForegroundColor Green
```
*Tiêu chí đạt: `metaOk: True`. Bot đã có sẵn quyền truy cập vào 120 tài khoản quảng cáo Facebook/Instagram mà không cần đăng nhập lại qua trình duyệt.*

---

## BƯỚC 8: HƯỚNG DẪN CẬP NHẬT TÍNH NĂNG MỚI VỀ SAU
Mỗi khi lập trình viên trên laptop code xong và đẩy lên GitHub:
- Trên máy cây, chỉ cần chạy file:
  👉 **`update-mybis.bat`** (hoặc bấm đúp vào shortcut **`Cập nhật Mybis`** ngoài Desktop).
- Script này tự động kéo code mới (`git pull`), cài thêm thư viện (nếu có), và restart server trong 3 giây mà **không làm mất bất kỳ dữ liệu cấu hình hay bộ nhớ nào**.

---
*Tài liệu được sinh tự động bởi Mybis Assistant. Hoàn tất toàn bộ các bước là hệ thống sẵn sàng hoạt động 24/24.*
