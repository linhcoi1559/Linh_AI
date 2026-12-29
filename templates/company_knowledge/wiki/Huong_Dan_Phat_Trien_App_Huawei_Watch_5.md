# HƯỚNG DẪN KỸ THUẬT & KIẾN TRÚC PHÁT TRIỂN APP NOVA TRÊN HUAWEI WATCH 5 (HARMONYOS)
Dành cho Coding AI Agent (Codex / Antigravity / Claude Code)

---

## 1. TỔNG QUAN HỆ THỐNG & MỤC TIÊU
- Thiết bị mục tiêu: Huawei Watch 5 (chạy HarmonyOS 4.x / 5.x).
- Vai trò ứng dụng: Trợ lý cá nhân thu nhỏ đeo tay cho anh Lê Đình Phan Anh, kết nối hai chiều với server Nova (Javis OS).
- Tính năng cốt lõi:
  + Giao tiếp giọng nói hai chiều (Voice to Text & Text to Speech).
  + Thu thập dữ liệu cảm biến sức khỏe thời gian thực (TruSleep, Heart Rate, SpO2, Stress).
  + Cơ chế hoạt động Offline-First: giao tiếp BLE P2P với điện thoại và lưu đệm cục bộ (Store and Forward).
  + Nhắc lịch, đồng bộ Kanban, và gửi cảnh báo khẩn cấp.

---

## 2. KIẾN TRÚC HỆ THỐNG TỔNG THỂ

Luồng dữ liệu 3 tầng:

1. Tầng 1: Huawei Watch 5 (Wear Engine App - HarmonyOS / ArkTS)
   - Thu âm microphone, phát loa ngoài/tai nghe.
   - Đọc cảm biến qua Sensor API & Health Service Kit.
   - Lưu trữ hàng đợi offline qua Preferences / Relational Database (Rdb).
   - Truyền nhận gói tin P2P qua Huawei Wear Engine SDK.

2. Tầng 2: Ứng dụng đồng hành trên điện thoại (Mobile Companion App)
   - Nhận gói tin từ Watch qua Wear Engine Bluetooth Bridge.
   - Nếu mất mạng: Chuyển dữ liệu qua Local SQLite Buffer; có thể dùng Local On-Device LLM nếu cần xử lý nhanh.
   - Nếu có mạng: Gửi HTTP/WebSocket request về Server Nova.

3. Tầng 3: Server Nova (Javis OS Backend)
   - Nhận request từ điện thoại qua Endpoint REST hoặc WebSocket.
   - Điều phối tác vụ qua Tool Gateway / Second Brain (Wiki, Memory Facts).
   - Trả lời về điện thoại để đẩy ngược lại mặt đồng hồ.

---

## 3. CÔNG NGHỆ & MÔI TRƯỜNG PHÁT TRIỂN (TOOLCHAIN)
- IDE: DevEco Studio (bản mới nhất hỗ trợ HarmonyOS NEXT hoặc 4.x).
- Ngôn ngữ: ArkTS (TypeScript nâng cao cho HarmonyOS) + Declarative UI Paradigm (ArkUI).
- SDK: HarmonyOS SDK, Huawei Wear Engine SDK (Phone & Watch).
- Thiết bị chạy thử: Huawei Watch 5 Emulator hoặc nạp qua cáp/WiFi debug.

---

## 4. CHI TIẾT CÁC MODULE KỸ THUẬT

### 4.1. Module Giao diện đồng hồ (Watch UI - ArkUI)
Màn hình tròn AMOLED 466x466:
- Main Page: 
  + Thẻ trạng thái kết nối (Online / Offline Bluetooth / Đang đồng bộ).
  + Nút micro tròn lớn ở giữa để bấm giữ nói chuyện.
  + Thẻ KPI ngắn (Chi tiêu Ads, Tin nhắn mới, Nhịp tim hiện tại).
- Voice Interaction Page:
  + Hiển thị text nhận diện giọng nói khi đang nói.
  + Hiển thị kết quả trả lời dạng 1-2 dòng chữ to, tương phản cao.
- Task List Page: Danh sách 3 đầu việc quan trọng từ Kanban, có checkbox chạm để hoàn thành.

### 4.2. Module Thu âm & Phát âm thanh (Audio Manager)
- Sử dụng `@ohos.multimedia.audio` và `@ohos.multimedia.media`:
  + Ghi âm: Định dạng AAC / PCM 16kHz Mono (tối ưu dung lượng để truyền Bluetooth nhanh).
  + Phát âm: Nhận file audio TTS từ server qua điện thoại hoặc chuông báo native.

### 4.3. Module Cảm biến sức khỏe (Health Sensors)
- Tích hợp `@ohos.sensor` và Huawei Health Kit:
  + Nhịp tim (Heart Rate): Lắng nghe sự kiện cảm biến định kỳ mỗi 5 phút hoặc khi kích hoạt đo.
  + Dữ liệu giấc ngủ & Stress: Đọc chỉ số tổng hợp khi người dùng thức dậy hoặc theo giờ chẵn.

### 4.4. Module Giao tiếp Offline & Bộ đệm (Wear Engine P2P & Local Storage)
- Giao tiếp qua Wear Engine:
  + Khởi tạo P2P Client kết nối giữa Watch và App điện thoại.
  + Gửi Message / File nhị phân (gói tin JSON + file âm thanh).
- Cơ chế Store and Forward khi Offline:
  + Khởi tạo cơ sở dữ liệu nhẹ `@ohos.data.relationalStore`.
  + Bảng `pending_events`: `{ id, event_type, payload_json, timestamp, status }`.
  + Khi Watch mất kết nối Bluetooth với điện thoại: Ghi toàn bộ dữ liệu đo và lệnh vào bảng này.
  + Khi sự kiện `onDeviceConnected` kích hoạt: Đọc bảng `pending_events`, gửi tuần tự sang điện thoại và xóa sau khi nhận ACK.

---

## 5. ĐẶC TẢ API & CẤU TRÚC DỮ LIỆU ĐỒNG BỘ

### 5.1. Gói tin gửi từ Đồng hồ lên Điện thoại / Server (Voice Command)
```json
{
  "device_id": "huawei_watch_5_vincent",
  "timestamp": 1791612450,
  "action": "voice_query",
  "audio_format": "aac",
  "audio_base64": "...",
  "offline_buffered": false,
  "sensor_context": {
    "heart_rate": 78,
    "stress_level": 32
  }
}
```

### 5.2. Gói tin dữ liệu sức khỏe định kỳ (Health Sync)
```json
{
  "device_id": "huawei_watch_5_vincent",
  "timestamp": 1791612450,
  "action": "health_telemetry",
  "metrics": {
    "steps": 4520,
    "current_heart_rate": 75,
    "sleep_score": 85,
    "stress_index": 28
  }
}
```

### 5.3. Gói tin Server phản hồi về Đồng hồ
```json
{
  "status": "success",
  "reply_text": "Hôm nay 5 tài khoản ads tiêu 3.5M, mang về 32 tin nhắn anh nhé.",
  "tts_audio_url": "http://127.0.0.1:7788",
  "vibrate_pattern": "short_pulse",
  "display_duration_seconds": 6
}
```

---

## 6. LỘ TRÌNH 4 BƯỚC ĐỂ AI TRIỂN KHAI CODE

- Bước 1 (Setup Project): Khởi tạo dự án HarmonyOS trên DevEco Studio với template Wearable (ArkTS). Cấu hình quyền `ohos.permission.MICROPHONE` và quyền đọc cảm biến trong file `module.json5`.
- Bước 2 (Xây dựng UI & Audio): Dựng giao diện tròn bo góc chuẩn Huawei Design. Viết class `AudioRecorderService` để thu âm khi bấm giữ và `AudioPlayerService` để phát âm thanh.
- Bước 3 (Giao tiếp Wear Engine & Offline Cache): Tích hợp Wear Engine SDK để gửi message qua điện thoại. Thiết lập cơ sở dữ liệu Relational Store để lưu tạm khi ngắt kết nối.
- Bước 4 (Đấu nối Server Nova): Viết webhook API trên Server Nova để đón gói tin từ app đồng hành điện thoại, kết nối dữ liệu vào Second Brain và trả phản hồi.
