---
name: nova-video-builders
description: Dựng và kiểm tra video bằng 5 builder của Nova; tích hợp cảnh chuyển động Stageshow vào video có lời đọc, giữ thời lượng và lịch đã duyệt. Dùng khi làm video L&A Sport, Giải Mã, Sinh Tồn, truyện tiếng Anh hoặc cần cầu nối Stageshow với pipeline hiện có.
---

# Nova video builders

Root: `C:/Users/Admin/Desktop/Nova`. Python: `.venv/Scripts/python.exe`.

## Chọn đúng đường dựng

| Nội dung | Module / hàm |
|---|---|
| Tin thể thao dọc | `tools/la_sport_split_news_builder.py`: `build_video` |
| Bán hàng, lookbook | `tools/la_sport_sales_video_builder.py`: `build_sales_video` |
| Giải thích, tư liệu ngắn/dài | `tools/giaima_doc_short_builder.py`: `build_doc_short`, `build_doc_long` |
| Sinh tồn, camera | `tools/sinhton_24h_long_builder.py`: `build_sinhton_long`, `build_sinhton_short` |
| Truyện tiếng Anh | `tools/english_story_builder.py`: `build_english_story` |

Đọc chữ ký hàm hoặc `--help` của builder đã chọn trước khi gọi; không đoán tham số.

Các hàm đã tích hợp `nova_video_motion.motion_builder`: kiểm tra video/âm thanh và ghi `<video>.motion.json`. Bộ tiếng Anh dùng provider riêng theo ngữ cảnh; không ghi đè hàm TTS tiếng Việt toàn cục.

## Cảnh Stageshow trong một video đã có lời đọc

Thêm vào JSON spec của builder, giữ các trường hiện có:

```json
{"motion":{"stageshow":{"title":"Từ ý tưởng đến hành động","steps":["Làm rõ yêu cầu","Dựng cảnh","Duyệt bản xuất"],"start":4,"duration":4}}}
```

Có thể dùng `"start":"midpoint"` để đặt cảnh tại 45% thời lượng thực. `start + duration` phải nằm trong video gốc. Cảnh này thay phần hình ở khoảng đã chọn, không thêm thời gian hoặc cắt lời đọc; âm thanh gốc được giữ. Chọn vị trí khi cảnh giải thích phù hợp với lời đọc. Tư liệu thực tế giữ footage/ảnh phù hợp; không biến toàn bộ phim tư liệu thành UI giả.

## Tạo riêng một cảnh chuyển động

Lưu JSON gồm `title`, `body` tùy chọn, tối đa 4 `steps`, `duration` (giây, 0.5–60):

```powershell
& .venv/Scripts/python.exe tools/nova_video_motion.py scene --spec scene.json --out scene.mp4 --width 1080 --height 1920 --fps 30
```

Đây là **cảnh hình chưa có tiếng**, không phải bản video thuyết minh hoàn chỉnh. Renderer dùng kit Stageshow đã cài, virtual clock, Chrome headless và FFmpeg; không cần sửa server hoặc tài khoản.

Nếu dựng mới có voice-over: đo thời lượng tệp lời đọc trước, đặt cảnh hình dài bằng lời đọc cộng khoảng đệm kết; ghép lời đọc/nhạc và kiểm tra lại. Không dùng `-shortest` để che một bản hình thiếu thời lượng lời đọc.

## Kiểm tra và báo kết quả

```powershell
& .venv/Scripts/python.exe tools/nova_video_motion.py verify --video final.mp4
```

Lệnh trên từ chối video không có audio. Chỉ thêm `--allow-silent` khi đang kiểm tra một cảnh hình cố ý không có tiếng. Xem thêm ffprobe, khung đầu/giữa/cuối; đối chiếu thời lượng lời đọc và kết quả thực tế. Không suy ra “đã render xong” từ tên tệp, hoặc “đã đăng” từ kết quả render.

Phụ đề tiếng Việt/Anh được chia cụm ngắn; karaoke dùng timestamp từ TTS khi có (hiện hỗ trợ luồng tin thể thao). Không có word boundaries thì chỉ gọi là thời gian cụm ước lượng. Nhịp cắt của tin thể thao mặc định 3.5s, cấu hình bằng `motion.shot_interval`; không áp cùng nhịp cho mọi video dài.

Giữ nguyên kế hoạch, lịch và đầu ra đã duyệt trừ khi chủ sở hữu yêu cầu đổi. Kanban `unauthorized` là việc tạo task chưa thành công, không phải đã có job nền; có thể dựng trực tiếp trong lượt hiện tại mà không tắt xác thực. Thử kỹ thuật vào thư mục riêng; không tự đăng, gửi Telegram hoặc thay lịch từ một yêu cầu dựng video.
