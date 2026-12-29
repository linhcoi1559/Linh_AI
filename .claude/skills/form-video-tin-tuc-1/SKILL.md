---
name: form-video-tin-tuc-1
description: "Chuẩn Form Video Tin Tức 1 (9:16 dọc, 1080x1920, 30fps) từ link hoặc nội dung bài báo: Giọng Vbee Nhà báo Hoàng Nam (n_hanoi_male_nhabaohoangnam_news_vc), nhạc nền giao hưởng tin tức chuẩn, 35-40 lớp SFX êm tai (0.30-0.45), vào thẳng câu Hook (không đọc 'Tin nóng...', không gắn logo báo), toàn bộ visual căn giữa vùng an toàn dọc, chuyển động liên tục (ambient + Ken Burns motion) và Sub Karaoke chạy từng chữ bên dưới."
---

# Form Video Tin Tức 1 (Locked Template)

Khi người dùng yêu cầu làm video tin tức từ link bài báo hoặc nội dung văn bản theo **"Form Video Tin Tức 1"** (hoặc mặc định khi làm video tin tức dọc), **BẮT BUỘC** tuân thủ chính xác 100% các thông số chuẩn đã chốt dưới đây:

## 1. Bố cục & Vùng An Toàn (Vertical Safe Zone 1080x1920)
- **Độ phân giải**: `1080x1920` (`9:16`), `30fps`, xuất bằng `npx --yes hyperframes@0.8.30 render --fps 30 --quality high --strict`.
- **Không có nhãn "Tin nóng..." & Không có Logo trang báo**:
  - Tuyệt đối **KHÔNG** để thanh `.top-bar` (`TIN NÓNG...`) và **KHÔNG** chèn logo trang báo.
  - Giọng đọc vào thẳng câu **Hook** mở đầu nội dung ngay tại `0.35s`.
- **Khối Visual chính (`.scene`)**:
  - Luôn căn giữa hoàn toàn theo cả chiều dọc và chiều ngang trong vùng an toàn: `top: 150px; bottom: 450px; left: 72px; right: 72px; display: flex; flex-direction: column; justify-content: center; align-items: center;`.
  - Sử dụng ảnh thật tải trực tiếp từ bài báo gốc (`01..04.jpg`) kèm `manifest.md`.
- **Sub Karaoke chạy từng chữ (`.karaoke-stage`)**:
  - Đặt tại vùng an toàn phía dưới: `bottom: 290px; left: 64px; right: 64px; height: 145px;` (cao hơn hoàn toàn thanh điều khiển video và giao diện TikTok/Reels).
  - Chia cụm từ theo đúng ngữ pháp tiếng Việt tự nhiên (không tách rời tên riêng như `Trần Thị Cẩm Tú`, `CLB TP.HCM I`), đồng bộ theo đúng các khoảng ngắt hơi thực tế đo bằng `ffmpeg -af silencedetect=noise=-28dB:d=0.08`.
  - Từ đang đọc nảy sáng nền vàng `#FBBF24`, chữ `#060D1A`, `scale: 1.14, y: -4`.

## 2. Giọng Đọc, Nhạc Nền & Hiệu Ứng Âm Thanh (Audio Mix Chuẩn & Dynamic BGM/SFX)
- **Giọng đọc (Vbee TTS)**:
  - Mã giọng cố định: **`n_hanoi_male_nhabaohoangnam_news_vc`** (Nhà báo Hoàng Nam).
  - Tốc độ: `speed_rate=1.08`, `auto_fit=False`, âm lượng trong bản mix: `volume=1.15`.
  - Độ dài kịch bản chuẩn: **30-45 giây** (95-135 từ tiếng Việt), chia làm 3 nhịp báo chí hoàn chỉnh:
    * Nhịp 1 (25-35 từ): Hook & Tiêu điểm sự việc.
    * Nhịp 2 (45-65 từ): Diễn biến chi tiết, dữ kiện, số liệu, tên nhân vật, hành vi.
    * Nhịp 3 (25-35 từ): Quyết định xử lý, lịch xét xử/khắc phục & cảnh báo cộng đồng đanh thép.
- **Nhạc nền (BGM điều phối động theo 6 sắc thái nội dung)**:
  - Thư mục chuẩn: `assets/audio/bgm/`.
  - Hệ thống tự động phân loại nội dung tin bài để chọn BGM tương thích:
    * `crime_legal` (Pháp đình, án mạng, hình sự, bắt giữ, hoãn phiên tòa...): `crime_hitman.mp3` (`volume=0.22`, hồi hộp kịch tính).
    * `emergency_breaking` (Hỏa hoạn, cháy nổ, cứu hộ, tai nạn liên hoàn, bão lũ...): `breaking_volatile.mp3` (`volume=0.20`, dồn dập khẩn cấp).
    * `tech_business` (Công nghệ, AI, kinh tế, doanh nghiệp, chứng khoán...): `tech_live.mp3` (`volume=0.20`, hiện đại số hóa).
    * `social_heartfelt` (Đời sống tình cảm, việc tử tế, người tốt, gia đình...): `social_heartfelt.mp3` (`volume=0.18`, ấm áp nhân ái).
    * `investigative_mystery` (Điều tra, cảnh giác, bẫy lừa, kiểm tra đột xuất...): `investigative_mystery.mp3` (`volume=0.22`, bí ẩn làm rõ).
    * `general_broadcast` (Thời sự tổng hợp, giao thông thường nhật, đời sống...): `general_broadcast.mp3` (`volume=0.23`, giao hưởng tin tức chuẩn).
- **Hiệu ứng âm thanh (Studio SFX Preset tương ứng)**:
  - Bộ 27 file SFX chuẩn có sẵn tại `assets/audio/sfx/`.
  - Tự động kích hoạt preset âm thanh đồng điệu:
    * `crime_investigative`: Điểm nổ bass sâu (`impact`, `impact-bass-1`), tension riser (`rise.wav`) và kết bài bằng chuông gong trầm uy lực (`bong.wav`).
    * `urgent_crisis`: Điểm nổ mạnh, tiếng còi báo động (`notif_3`) và tiếng bass dồn dập.
    * `tech_digital`: Điểm chạm công nghệ (`glass_ping`, `click`, `notif_2`) và kết bài chuông bạc nhẹ (`chime_silver`).
    * `heartfelt_gentle`: Hiệu ứng êm ái nhẹ nhàng (`whoosh.wav`, `card_slide`, `chime_silver`).
    * `broadcast_standard`: Dàn SFX truyền hình chuẩn (`impact`, `whoosh_deep`, `confirm_1`, `chime_grand`).

## 3. Chuyển Động Liên Tục (Full Continuous Motion)
- Mọi thành phần trong video đều phải chuyển động liên tục trên timeline GSAP `tl` (không dùng CSS animation rời rạc để đảm bảo HyperFrames chụp từng frame mượt tuyệt đối):
  - **Background**: Lưới tọa độ `#bg-grid` trôi chéo + xoay nhẹ; 3 quầng sáng `#orb-1..3` lượn sóng ngược pha; 8 hạt ánh sáng `#sp-1..8` bay lơ lửng từ dưới lên.
  - **Visuals trong cả 4 Cảnh**: Ảnh báo chí có hiệu ứng **Ken Burns** (`scale: 1.0 -> 1.14` + pan nhẹ); các thẻ thông tin, tiêu đề, huy hiệu, hàng tỷ số bồng bềnh nhẹ nhàng lệch pha nhau suốt thời lượng cảnh.

## 4. Tài nguyên mẫu có sẵn trong Skill này
- `assets/fonts/`: Trọn bộ font `Be Vietnam Pro` (`400..900` TTF).
- `assets/gsap.min.js`: Thư viện GSAP chuẩn cho HyperFrames.
- `assets/audio/bgm.mp3` & `assets/audio/sfx/*.wav`: Nhạc nền & bộ SFX đã chuẩn hóa.
- `examples/build_project_template.py` & `examples/template_index.html`: Code mẫu chuẩn của **Form Video Tin Tức 1**.
