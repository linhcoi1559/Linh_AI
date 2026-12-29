---
name: Replicate Talking-Head & Doctor Video (Detached Worker)
description: Sản xuất video Bác sĩ tư vấn / Người thật nói chuyện (Talking-Head) chuẩn lip-sync tiếng Việt qua Replicate GPU (Seedance-1-Lite + LatentSync + LivePortrait + Video-ReTalking + Vbee AIVoice) chạy ngầm 100% không nghẽn khung chat.
---

# Replicate Talking-Head & Doctor Video Skill (`tools/replicate_doctor_video.py`)

Skill này điều khiển bộ máy [`tools/replicate_doctor_video.py`](file:///d:/Javis%20tr%E1%BB%A3%20L%C3%BD/tools/replicate_doctor_video.py) kết hợp **Vbee Studio AIVoice** + **Replicate GPU (`seedance-1-lite`, `latentsync`, `live-portrait`, `video-retalking`, `sadtalker`)** + **FFmpeg Ping-Pong Loop** để tạo video Bác sĩ / Chuyên gia nói chuyện tự nhiên, khớp khẩu hình tiếng Việt 100%.

---

## 1. Quy Tắc Sống Còn: Giải Phóng Khung Chat Tức Thì (`--spawn` 0.1 giây)

1. **BẮT BUỘC dùng cờ `--spawn` trực tiếp từ `tools/replicate_doctor_video.py`:**
   - Hàm `spawn_detached_worker` đã được cấu hình `stdin/stdout/stderr=DEVNULL` và `close_fds=True`, giúp công cụ `Chạy lệnh` nhận `EOF` và kết thúc chỉ sau **0.11 giây**.
   - **TUYỆT ĐỐI CẤM** dùng WMI (`wmic`, `Invoke-WmiMethod Win32_Process`), `Start-Process -Wait`, hay viết vòng lặp `while / sleep / Start-Sleep` đứng đợi tiến trình ngầm trong công cụ `Chạy lệnh`.
2. **Trả lời người dùng ngay lập tức sau khi `--spawn`:**
   - Ngay khi lệnh `--spawn` trả về JSON (`{"ok": true, "spawned": true, "job_id": "...", "pid": ...}`), AI **PHẢI kết thúc lượt gọi công cụ và nhắn trả lời người dùng ngay lập tức** để khung chat luôn rảnh tay 100%.
   - Tiến trình ngầm sẽ tự động tải kết quả từ Replicate, ghép video và **tự động bắn thẳng file `.mp4` về Telegram (`/telegram/send-file`)** ngay khi hoàn tất.
3. **Khi người dùng nhắn tin hoặc hỏi tiến độ (`"kiểm tra tiến độ"`, `"xong chưa em"`, `"alo"`):**
   - Chỉ gọi **ĐÚNG 1 LỆNH DUY NHẤT** (mất `< 1 giây`):
     ```bash
     python -X utf8 tools/replicate_doctor_video.py --status
     ```
   - Đọc kết quả JSON trả về (`step`, `replicate_live_status`, `elapsed_sec`, `worker_log_tail`) và **báo cáo ngay lập tức cho người dùng**.
   - **CẤM** thấy `status: processing` rồi tự ý chạy thêm lệnh `sleep` đứng đợi trong `Chạy lệnh`.

---

## 2. Các Chế Độ Tạo Video (`--mode`)

### Chế độ 1 (Khuyên dùng từ 1 ảnh tĩnh): `seedance-latentsync`
Từ **1 bức ảnh tĩnh của Bác sĩ** (`--image`) + **kịch bản tiếng Việt** (`--text`) hoặc file thu âm (`--audio`):
1. Tự động tổng hợp giọng đọc Vbee (`hn_male_manhdung_news_48k-fhg` hoặc `n_hanoi_male_nhabaohoangnam_news_vc`).
2. Gọi `bytedance/seedance-1-lite` tạo video chuyển động cơ thể, gật đầu, cử chỉ tay tự nhiên 10 giây (720p).
3. Tự động nối đảo chiều mượt (`Ping-Pong Loop`) khớp đúng độ dài file giọng đọc.
4. Đẩy sang `bytedance/latentsync` để nhép môi chuẩn từng âm tiết tiếng Việt và gửi `.mp4` về Telegram.

```bash
python -X utf8 tools/replicate_doctor_video.py --spawn \
  --job-id "demo_bacsi_01" \
  --mode seedance-latentsync \
  --image "output/doctor_source.jpg" \
  --voice "hn_male_manhdung_news_48k-fhg" \
  --text "Xin chào cô chú và anh chị, hôm nay bác sĩ sẽ chia sẻ dấu hiệu cảnh báo sớm của chứng tê bì tay chân và đau mỏi cổ vai gáy..." \
  --out "output/demo_bacsi_01.mp4" \
  --chat-id "1864243614"
```

### Chế độ 2 (Khi đã có sẵn video gốc của Bác sĩ): `latentsync` hoặc `video-retalking`
Khi đã có sẵn file video chuyển động nền (`--video`), chỉ cần nhép môi theo kịch bản mới (`--text` hoặc `--audio`), tốc độ xử lý nhanh gấp đôi (chỉ ~45–90 giây trên Replicate):

```bash
python -X utf8 tools/replicate_doctor_video.py --spawn \
  --job-id "demo_bacsi_lipsync" \
  --mode latentsync \
  --video "output/base_doctor_motion.mp4" \
  --voice "hn_male_manhdung_news_48k-fhg" \
  --text "Nội dung tư vấn y khoa mới..." \
  --out "output/doctor_lipsync_out.mp4" \
  --chat-id "1864243614"
```

---

## 3. Kiểm Tra Trạng Thái Thời Gian Thực (`--status`)

```bash
# Kiểm tra job mới nhất
python -X utf8 tools/replicate_doctor_video.py --status

# Hoặc kiểm tra theo mã job cụ thể
python -X utf8 tools/replicate_doctor_video.py --status --job-id "demo_bacsi_01"
```
Lệnh `--status` sẽ đọc trực tiếp `data/doctor_video_jobs/<job_id>/status.json` đồng thời truy vấn trực tiếp API `https://api.replicate.com/v1/predictions/<prediction_id>` để lấy `replicate_live_status` và 5 dòng log GPU mới nhất trong **< 1 giây**.
