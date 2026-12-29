---
name: What If Animated Story Video (ConChaser 2.5D & Miko 3D)
description: "Sản xuất video hoạt hình kể chuyện What If 2.5D (ConChaser) và 3D Cel-Shaded (Miko) đa góc quay, video trơn kèm Vbee TTS, BGM và 40+ SFX."
group: Video Marketing
origin: javis-learned
updated: '2026-11-10'
learned_updated: '2026-11-10'
---

## Khi nào dùng

- Khi người dùng yêu cầu dựng video hoạt hình giải thích / kể chuyện giả định dạng **"What If..." ("Điều gì xảy ra nếu...")** theo phong cách của hai kênh YouTube nổi tiếng:
  1. **Phong cách ConChaser (`@ConChaser` - 2.5D Cardboard Cutout Stickman):** Nhân vật silhouette đen phẳng có viền khối dày 2.5D (`#d9b382` hoặc `#f8fafc` dịch `+6px..+10px`), hai dải viền đen điện ảnh trên/dưới (`44px`), tách 2 lớp Canvas (`#bgCanvas` xóa phông Bokeh + `#fgCanvas` nét căng), 10-12 góc máy đa dạng trong 30 giây, đạo cụ bối cảnh chi tiết và **video trơn 100%** (không gắn chữ tiêu đề góc hay hộp phụ đề đè lên dải đen).
  2. **Phong cách Miko (`@MikoIf` - 3D Cel-Shaded Stylized):** Không gian 3D `Three.js` đổ bóng `ToonMaterial` + viền đen `BackSide Outline`, hạt bụi lơ lửng, đồng hồ cơ khí và ánh sáng kịch tính.
- Khi người dùng gửi link video mẫu hoặc ảnh chụp màn hình từ kênh ConChaser / Miko và yêu cầu dựng video tương tự có hiệu ứng âm thanh (SFX), nhạc nền (BGM) và góc máy điện ảnh đa dạng.

## Chuẩn bị

- **Bộ script mẫu chuẩn đã kiểm chứng thực tế tại `scripts/`:**
  - `scripts/conchaser_audio_engine.py`: Tự động gọi Vbee TTS (`n_hanoi_male_nhabaohoangnam_news_vc`), trích xuất đường bao biên độ miệng (`lip_env` 30fps), tổng hợp nhạc nền **Sneaky Mystery Piano + Walking Pizzicato Upright Bass + Crisp Hip-Hop Beat** (có ngắt nhạc tạo khoảng lặng kịch tính), trộn lớp âm thanh môi trường stereo và đặt chính xác **40+ điểm nổ SFX** theo từng hành động.
  - `scripts/conchaser_scene_engine.py`: Bộ dựng 11 góc máy đa dạng (`Wide Establish`, `Medium Side-Profile Bokeh`, `1-Point Corridor Tracking Walk`, `Wide Lateral Lockers`, `Whip-Pan Close-Ups`, `Cafeteria Master Wide`, `Cafeteria Table Group Medium`, `Smooth Camera Pan Right`, `Shallow DoF Bokeh Reaction`, `Crimson Rim-Lit Climax`) với hàm tất định `window.renderAtTime(t)`.
  - `scripts/conchaser_renderer.py`: Trình chụp Preview kiểm tra lỗi (`0 JS errors`) và kết xuất `image2pipe` qua Playwright (`channel="chrome"`) + FFmpeg (`-loglevel error`, `stderr=subprocess.DEVNULL` chống treo buffer pipe trên Windows).
  - `scripts/miko_3d_scene_engine.py` & `scripts/miko_3d_renderer.py`: Bộ dựng cảnh 3D Cel-Shaded `Three.js` chuẩn kênh Miko.
- **Kho âm thanh SFX Studio:** `.agents/skills/form-video-tin-tuc-1/assets/audio/sfx/` (`pop.wav`, `notification.wav`, `whoosh_fast.wav`, `whoosh_deep.wav`, `card_slide.wav`, `impact.wav`, `bass_drop.wav`, `tick.wav`, `chime_grand.wav`, `sparkle.wav`, `confirm_1.wav`).

## Cách chạy

### 1. Tạo âm thanh Master (Vbee Voiceover + Mystery Piano/Bass BGM + 40 SFX + `timeline_v3.json`)
```powershell
python -X utf8 ".agents/skills/whatif-story-video/scripts/conchaser_audio_engine.py"
```

### 2. Sinh file cảnh HTML5 2-Canvas (`#bgCanvas` + `#fgCanvas`) từ Timeline
```powershell
python -X utf8 ".agents/skills/whatif-story-video/scripts/conchaser_scene_engine.py"
```

### 3. Chụp ảnh Preview từng Shot để QA thị giác và Render file `.mp4` hoàn chỉnh
```powershell
python -X utf8 ".agents/skills/whatif-story-video/scripts/conchaser_renderer.py"
```

## Quy trình

1. **Thiết kế Ngữ pháp Điện ảnh Đa Góc Quay (10-12 Shots cho mỗi 30 giây - Tuyệt đối không dùng 1 góc tĩnh):**
   - Để video 2.5D sống động như kênh ConChaser gốc, mỗi câu thoại `2.5s - 3.5s` bắt buộc phải đổi góc máy và tiêu cự:
     - **Shot 1 (Wide Establishing Shot):** Toàn cảnh phòng ngủ buổi sáng (cửa sổ 2 cánh có rèm nâu nhìn ra tòa nhà, đồng hồ treo tường, poster `LEVEL UP` / `HAWKS`, gương đứng có vệt phản chiếu, đèn cây, nhân vật nằm ngang trên giường đắp chăn xanh viền sò trắng, chớp mắt thức dậy).
     - **Shot 2 (Medium Side-Profile Bokeh Shot):** Cắt vào trung cảnh góc nghiêng nhân vật đứng dậy nhìn hai bàn tay 5 ngón xòe, hậu cảnh `#bgCanvas` làm mờ nhẹ (`blur(4.5px)`) lộ bàn máy tính PC Gaming có dải LED hồng và balo vàng dưới sàn.
     - **Shot 3 (1-Point Perspective Tracking Walk):** Góc máy từ sau lưng nhân vật bước đi (chân đen gập gối nhịp nhàng) dọc hành lang 1 điểm tụ tiến về phía đám đông học sinh.
     - **Shot 4 (Wide Lateral Hallway Shot):** Đại cảnh ngang hành lang trường học với 10 tủ đồ sắt xanh/đỏ xen kẽ (có khe thoáng gió và ổ khóa trắng), bảng tin `NEWS`, poster `GO HAWKS!`, tủ kính trưng bày cúp vàng và 9-10 học sinh lần lượt bật bong bóng đỏ trên đầu.
     - **Shot 5 & Shot 6 (Whip-Pan Close-Ups):** Lia máy nhanh (`whipOffset` kèm `blur(12px)` ở 0.15s đầu) cận cảnh vào từng nhân vật phụ (bạn thân tóc xoăn có họa tiết lọn tóc trắng vẫy bàn tay 5 ngón; bạn cùng lớp áo xanh rêu cầm bút chì vàng tẩy hồng) dưới bong bóng đỏ khổng lồ.
     - **Shot 7 (Cafeteria Master Wide Shot):** Đại cảnh toàn nhà ăn với biển `CAFETERIA` đỏ, cửa sổ quầy bếp có mành gỗ ngang, máy bán nước tự động, poster `PIZZA FRIDAY` & `SPIRIT WEEK`, bảng thực đơn `TODAY PIZZA $2.50 / SALAD $2.00`, quầy Salad Bar bên phải và nhân vật chính bước tới bàn.
     - **Shot 8 (Cafeteria Lunch Table Medium Group Shot):** Trung cảnh bàn ăn trắng dài ở tiền cảnh (5 người bạn ngồi ghế xanh với đĩa thức ăn, chai nước suối, lọ tương ớt đỏ, túi tote hồng đeo vai, balo đỏ dưới chân ghế, ghế trống màu vàng bên phải) + dãy bàn xám phía sau có 6 học sinh nheo mắt nhìn sang.
     - **Shot 9 (Smooth Camera Pan Right):** Lia máy mượt từ bàn ăn đông người sang phải (`panX`), dừng lại ở cô gái tóc nâu áo kem ngồi một mình bên bàn tròn nhỏ đọc sách xanh, xung quanh hoàn toàn không có biểu tượng đỏ, nhạc nền đột ngột ngắt lặng.
     - **Shot 10 (Shallow Depth-of-Field Reaction Close-Up):** Cận cảnh nhân vật chính với hậu cảnh tủ đồ xóa phông sâu (`blur(9px)`), mắt nheo nghi ngờ có quầng mắt xám.
     - **Shot 11 (Moody Rim-Lit Climax):** Cảnh cao trào ánh sáng tối tím than, nhân vật quay lưng trước dãy tủ đồ với ánh sáng viền đỏ rực (`#ef4444`) đổ lệch `+6px` bên phải.
2. **Tuân thủ Kỹ thuật Vẽ Nhân vật & Bối cảnh 2.5D Chuẩn ConChaser:**
   - **Độ dày khối 2.5D (Extrusion Rim):** Mọi đầu, thân áo và cánh tay ở cận cảnh đều phải vẽ một lớp hình học trùng khớp dịch sang phải/trên `+6px..+10px` bằng màu kem ấm (`#d9b382`, `#e2d9c5`) hoặc trắng (`#f8fafc`) trước khi vẽ lớp chính màu đen (`#0f0f12`) đè lên.
   - **Bàn tay 5 ngón & Đạo cụ chi tiết:** Ở các cảnh trung/cận, bàn tay nhân vật phải vẽ lòng bàn tay tròn kèm 5 ngón tay xòe (`lineCap = 'round'`), không vẽ tay que đơn giản. Bối cảnh phải có đầy đủ vật dụng nhỏ (đĩa mì/salad, chai nước, lọ tương ớt, túi xách, balo, ổ khóa tủ đồ, cúp vàng).
   - **Video Trơn 100% (`Clean Cinema Frame`):** Giữ hai thanh letterbox đen trên/dưới (`44px`) hoàn toàn sạch sẽ; tuyệt đối không gắn nhãn góc (`SCENE 01...`), không gắn hộp phụ đề và không gắn các thẻ chữ nổi (`MY PENCIL`, `NO SYMBOL`...) nếu người dùng yêu cầu video trơn. Chỉ giữ lại chữ tự nhiên nằm trên các tấm biển/poster dán tường (`CAFETERIA`, `PIZZA FRIDAY`, `SPIRIT WEEK`, `GO HAWKS!`).
3. **Thiết kế Âm thanh Đa Lớp (Voiceover + Mystery Groove BGM + 40+ SFX):**
   - **Nhạc nền (BGM):** Phối 3 nhạc cụ đặc trưng của dòng video What If kể chuyện: giai điệu Piano bí ẩn âm vực trung-cao + tiếng Bass Pizzicato đi bộ (`Walking Upright Bass`) + nhịp trống Kick/Rimshot Snare nhẹ, tự động ducking khi có giọng đọc và **tắt hẳn nhạc ở khoảnh khắc plot twist** (như Shot 9 khi lia máy sang cô gái ngồi một mình).
   - **Hiệu ứng âm thanh (SFX):** Gắn chính xác từng hành động trên màn hình với file SFX: tiếng chim hót buổi sáng (Shot 1), tiếng chớp mắt `glass_ping` (Shot 1), tiếng sột soạt áo `card_slide` (Shot 2), tiếng bước chân hành lang (Shot 3), chuỗi tiếng `pop` + `notification` lệch pha khi 10 bong bóng đỏ bật lên (Shot 4), tiếng `whoosh_fast` khi lia máy Whip-Pan (Shot 5 & 6), tiếng `impact` + rì rầm nhà ăn (Shot 7 & 8), tiếng `bass_drop` trầm + tiếng tích tắc đồng hồ `tick` khi nhạc ngắt (Shot 9), và tiếng chuông ngân `chime_grand` ở cảnh kết (Shot 11).

## Bẫy

- **Bẫy treo tiến trình (`Deadlock`) khi pipe ảnh từ Playwright sang FFmpeg trên Windows:** Tuyệt đối KHÔNG truyền `stderr=subprocess.PIPE` vào `subprocess.Popen(ffmpeg_cmd, ...)` mà không đọc luồng `stderr` trong lúc ghi hàng trăm frame vào `stdin`. Khi bộ đệm `stderr` (4KB) của Windows đầy, FFmpeg sẽ dừng chờ Python đọc `stderr`, còn Python dừng chờ ghi `stdin` gây treo vĩnh viễn ở Frame 1. Bắt buộc thêm cờ `"-loglevel", "error"` và đặt `stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL`.
- **Bẫy thiếu trình duyệt Chromium mặc định của Playwright:** Trên máy Windows này, luôn khởi tạo bằng `p.chromium.launch(channel="chrome", headless=True)` để dùng Google Chrome bản chính thức đã cài sẵn.
- **Bẫy lỗi `UnicodeEncodeError` (`cp1252`) trên console Windows:** Khi in log trong script Python hoặc gọi đường dẫn có tiếng Việt (`d:\Javis trợ Lý`), luôn chạy với cờ `python -X utf8 -u` và chỉ in thông báo ASCII kèm `flush=True`.
- **Bẫy lộ viền đen dọc khi Zoom/Pan camera ở các cảnh cận:** Khi dùng `ctx.translate(-panX, -panY)` hoặc `ctx.scale(z, z)` trên các cảnh hành lang/nhà ăn, nếu nền tường và sàn chỉ vẽ từ `x = 0` đến `x = 1280` thì khi dịch khung hình sẽ bị hở mảng đen ở mép trái/phải. Bắt buộc vẽ nền tường và sàn tràn rộng từ `x = -350` đến `x = 2100`.
- **Bẫy cánh tay vẫy bị khuất sau đầu nhân vật:** Ở các cảnh nhân vật giơ tay vẫy chào (như Shot 5), phải vẽ thân áo và đầu trước, sau đó mới vẽ cánh tay giơ lên ở tọa độ lệch sang bên cạnh đầu (`x = -92`) để bàn tay 5 ngón hiển thị rõ ràng.

## Kiểm chứng

- Trước khi chạy vòng lặp render 900+ frames, luôn chạy chế độ chụp nhanh 11 ảnh đại diện cho 11 Shots (`v3_s1_*.png` .. `v3_s11_*.png`) và bắt sự kiện `page.on("pageerror", ...)` để đảm bảo **0 lỗi JavaScript** và kiểm tra bằng mắt (`read_file`) bố cục từng cảnh.
- Kiểm tra file `.mp4` xuất ra có dung lượng hợp lý (`3.5 MB - 10 MB` cho 30-35 giây `1280x720` `30fps`, `CRF 17`), âm thanh khớp khẩu hình nhân vật và hai dải letterbox đen hoàn toàn sạch chữ.
