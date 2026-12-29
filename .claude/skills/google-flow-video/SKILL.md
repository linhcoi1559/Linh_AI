---
name: Google Flow AI Video (FlowKit)
description: Sản xuất video AI tự động trên Google Flow (flow.google.com) qua FlowKit Bridge — tích hợp Master Prompt (Character Lock, Voice Lock, Speaker Lip-Sync Lock, 18-step Flow Prompt), hỗ trợ Gemini Omni 1.1 Flash & Veo 3.1.
---

# Google Flow AI Video Skill (FlowKit + Master Prompt System)

Skill này giúp Nova điều khiển trực tiếp **FlowKit Agent (`http://127.0.0.1:8100`)** kết nối với **Chrome Extension (`ws://127.0.0.1:9222`)** để sản xuất phim ngắn 3D dọc (9:16) trên **Google Flow (`https://flow.google.com`)** theo chuẩn **MASTER PROMPT — MẸ CHỒNG TÂM LÝ & NÀNG DÂU**.

## 1. Tài liệu & Vị trí cài đặt trên máy

- **Master Prompt Toàn Tập (BẮT BUỘC ĐỌC KHI VIẾT KỊCH BẢN & PROMPT)**: `D:\Javis trợ Lý\.agents\skills\google-flow-video\references\master-prompt.md`
- **Thư mục bộ máy FlowKit**: `D:\Javis trợ Lý\tools\flowkit`
- **Kho ảnh nhân vật gốc (IMMUTABLE VISUAL SOURCE OF TRUTH)**: `D:\Javis trợ Lý\tools\flowkit\output\_characters\`
  - Đã tách sẵn ảnh đơn chuẩn 9:16 (`nam_clean.png`, `ly_clean.png`, `tieu_tam_clean.png`, `be_nho_clean.png`, `bố chồng.png`, `mẹ chồng.png`).
  - **Quy tắc bất biến**: `REFERENCE IMAGE ALWAYS WINS` — nếu mô tả văn bản khác với ảnh tham chiếu thực tế, bắt buộc mô tả trang phục/ngoại hình theo đúng ảnh tham chiếu thực tế!
- **Các kịch bản API chuyên sâu (`fk-*`)**: `D:\Javis trợ Lý\tools\flowkit\skills\fk-*.md`

## 2. Kiểm tra trạng thái trước khi chạy (Pre-flight Check)

1. Kiểm tra server FlowKit (`http://127.0.0.1:8100/health`) và trạng thái Extension (`http://127.0.0.1:8100/api/flow/status`).
2. **BẮT BUỘC gửi JSON qua Python UTF-8**:
   - **CẤM** dùng chuỗi inline trong PowerShell (`Invoke-RestMethod -Body "..."`) khi gửi kịch bản/prompt tiếng Việt vì PowerShell Windows-1252 sẽ làm hỏng dấu tiếng Việt (`Mojibake` -> nhân vật đọc sai chữ).
   - Luôn dùng Python `urllib.request` với `json.dumps(payload, ensure_ascii=False).encode("utf-8")`.
3. **Model Video mặc định**:
   - Ưu tiên dùng **Gemini Omni 1.1 Flash** (`"video_model_family": "omni_flash"`, `"allow_voice": true`, hỗ trợ `duration` 8s hoặc 10s).
   - Đặt `voice_description = ""` trong bảng `characters` của DB khi đã dùng **18-step Master Prompt**, để tránh `_build_video_prompt` của FlowKit tự nối thêm tên biến DB (`Nam:`, `Ly:`) làm AI hiện chữ tên nhân vật lên góc màn hình hoặc nhầm người nói.

## 3. Cấu trúc Prompt Bắt Buộc theo Master Prompt (`references/master-prompt.md`)

### A. Quy tắc chia cảnh (`CLIP SPLITTING RULE` & `MOTION PHILOSOPHY: ACTING > ACTION`)
- Mỗi tập 5–9 clips, mỗi clip 8–10 giây (`duration: 8` hoặc `10`).
- **Mỗi clip chỉ giữ 1 trục camera liên tục (`SINGLE CONTINUOUS CAMERA AXIS`)**: CẤM viết `"Then cut to..."`, `"walks away out of frame"`, `"steps back out of window"` trong cùng 1 clip 8s (sẽ làm nhân vật biến mất hoặc dịch chuyển kỳ dị).
- **Ưu tiên `ACTING > ACTION`**: Chỉ dùng cử động tinh tế (`blink, breathing, subtle eye movement, eyebrow changes, tiny head turn, small hand gesture`).
- **Ưu tiên 1 speaker / clip** (hoặc tối đa 2 speakers có khóa turn-taking cực kỳ rõ ràng).

### B. Cấu trúc `image_prompt` (`SECTION XXV & XLIV — IMAGE PROMPT LOCK`)
Mỗi `image_prompt` (tiếng Anh hoàn chỉnh) bắt buộc bắt đầu bằng:
```text
Use the uploaded approved character reference images as the IMMUTABLE IDENTITY SOURCE OF TRUTH.
```
Sau đó mô tả chính xác:
1. Chỉ gọi đúng nhân vật xuất hiện trong cảnh + mô tả chuẩn xác trang phục, kiểu tóc, gương mặt theo đúng ảnh reference (`REFERENCE IMAGE ALWAYS WINS`).
2. Vị trí chính xác trong khung hình (`left / center / right`, `foreground / middle ground / background`, `eye direction`).
3. Bối cảnh (`Environment`), đạo cụ (`Props`), cảm xúc (`Emotional state`), góc máy (`Camera framing`), ánh sáng (`Warm cinematic lighting`), tỷ lệ `9:16 vertical portrait`.
4. Kết thúc bằng khóa âm bản: `No extra characters, no character redesign, no face swap, no wardrobe swap, no random text, no subtitles, no logos.`

### C. Cấu trúc 18 bước `video_prompt` (`SECTION XLV — FLOW PROMPT INTERNAL ORDER`)
Mỗi `video_prompt` phải là một prompt tiếng Anh **độc lập hoàn chỉnh (self-contained, cấm viết "same as previous")** đi theo đúng thứ tự:
1. **IMAGE-TO-VIDEO FIRST FRAME LOCK**:
   `Use the uploaded scene image as the EXACT FIRST FRAME and as the IMMUTABLE VISUAL REFERENCE for the entire video. THIS IS IMAGE-TO-VIDEO ANIMATION ONLY. Animate ONLY the exact established characters and visual elements already visible in this supplied first frame. DO NOT recreate, reinterpret, redesign, replace, regenerate, duplicate or recast any character.`
2. **PROJECT STYLE LOCK & STYLIZED HUMAN TYPE LOCK**:
   `CHARACTER TYPE LOCK: All visible characters are established premium stylized 3D human characters. Preserve the exact stylized 3D character design, facial proportions, eyes, nose, mouth, hairstyle, body proportions, clothing, accessories and material rendering visible in the first frame. Do not convert into realistic live-action, anime, or 2D cartoon.`
3. **CHARACTER IDENTITY, CLOTHING & POSITION LOCK**:
   Mô tả rõ từng nhân vật đang ở vị trí nào (`left / center / right`) và trang phục/kiểu tóc cố định của người đó để AI nhận diện bằng thị giác (không chỉ gọi tên riêng `Nam` hay `Ly`).
4. **ENVIRONMENT, CAMERA AXIS & PROP LOCK**:
   Khóa cố định bối cảnh, đạo cụ và giữ nguyên trục camera ổn định (`Camera stays steady on the established framing; no camera cut, no 180-degree flip, no orbit, no sudden zoom`).
5. **MOTION LOCK (ACTING > ACTION)**:
   Chỉ định cử động diễn xuất tinh tế, giữ nhân vật trong khung hình suốt 8 giây (`Characters remain anchored in their established positions throughout the entire clip; no walking out of frame, no vanishing, no teleporting`).
6. **STRICT SPEAKER LOCK & LIP-SYNC LOCK (`SECTION XXXI`)**:
   - Chỉ định người nói bằng **vị trí + trang phục + ngoại hình** (ví dụ: `the young husband in the blue polo shirt on the right`).
   - Bắt buộc có câu khóa:
     `Only the CURRENT NAMED SPEAKER may move their lips. Every other visible character keeps their mouth COMPLETELY CLOSED. Never transfer dialogue. Never transfer voice identity. Never allow two people to lip-sync the same line.`
   - Nếu có 2 người nói (`Speaker A -> Speaker B`):
     `Speaker A finishes the complete audio -> Speaker A's mouth closes completely -> tiny natural silent pause -> Only then may Speaker B begin speaking.`
7. **FULL VOICE LOCK (`SECTION XXXII`) & VOICE DRIFT PREVENTION (`SECTION XXXIII`)**:
   Chèn nguyên văn khối `VOICE IDENTITY LOCK` của đúng nhân vật nói (từ `references/master-prompt.md` Mục XXXII & XXXIII) + `DELIVERY FOR THIS SCENE`.
8. **SCENE ACTION, VIETNAMESE DIALOGUE & SILENT REACTION**:
   Mô tả diễn xuất, lời thoại tiếng Việt chuẩn UTF-8 (đặt trong ngoặc kép), phản ứng im lặng của người nghe và nhịp giữ cảm xúc cuối cảnh (`final emotional hold`).
9. **AUDIO & MASTER FLOW NEGATIVE CONSTRAINTS (`SECTION XLVI`)**:
   - `Audio: Clear natural Vietnamese dialogue only from the designated speaker and subtle natural room ambience. No background music, no off-screen narrator.`
   - `Negative: No character redesign, no face drift, no hairstyle drift, no wardrobe drift, no character disappearance, no character duplication, no position swapping, no camera cuts, no subtitles, no captions, no text on screen, no speaker name labels, no watermark, no logos, no silent character lip-sync, no voice transfer.`

## 4. Năm Bài Học Xương Máu & Quy Tắc Chống Lặp Lại Lỗi (Anti-Regression Rules)

### Lỗi 1: Nhầm thứ tự cảnh hoặc nhầm người mở lời so với kịch bản gốc
- **Nguyên nhân**: Viết hoặc sửa script dựa trên trí nhớ/tóm tắt ngữ cảnh mà không đọc lại trực tiếp bảng kịch bản gốc.
- **Quy tắc bắt buộc**: Trước mọi lần tạo mới hoặc chỉnh sửa cảnh, **BẮT BUỘC dùng `view_file` đọc lại trực tiếp ảnh chụp bảng Excel / văn bản kịch bản gốc của người dùng**, đối chiếu từng dòng (`HOOK`, `STT 1`, `STT 2`...) và kiểm tra chính xác **ai nói câu đầu tiên, ai nói câu thứ hai** trước khi gửi lệnh PATCH.

### Lỗi 2: Nhân vật nói sai lời thoại của nhau / 2 người cùng nhép môi / tráo giọng Nam – Nữ
- **Nguyên nhân**:
  1. Để `voice_description` trong bảng `characters` của DB khiến FlowKit tự nối `Character Voices — Nam: ... | Ly: ...` vào cuối prompt, làm AI không biết ai là `Nam`/`Ly` trên ảnh hoặc in chữ tên nhân vật lên màn hình.
  2. Không tách mốc thời gian từng người nói và không khóa miệng người nghe.
- **Quy tắc bắt buộc**:
  - Luôn xóa `voice_description = ""` của các nhân vật trong DB khi dùng Master Prompt 18 bước.
  - Chỉ định người nói bằng **Vị trí + Trang phục + Kiểu tóc** trên khung hình (`Speaker A is ONLY the young wife with the high bun and white collared blouse on the LEFT`).
  - Khi có 2 người đối thoại trong 1 clip 8s, bắt buộc chia rõ mốc giây và khóa miệng người còn lại:
    - `From 0.0s to 3.3s, Speaker A on the LEFT speaks... While Speaker A speaks, Speaker B on the RIGHT keeps their mouth COMPLETELY CLOSED.`
    - `At 3.3s, Speaker A finishes and closes their mouth completely (tiny silent pause 3.3s–3.6s).`
    - `From 3.6s to 7.8s, Speaker B on the RIGHT speaks... While Speaker B speaks, Speaker A on the LEFT keeps their mouth COMPLETELY CLOSED.`
  - Khi có **giọng nói qua điện thoại (`Off-screen phone voice`)**, bắt buộc ghi rõ nhân vật trên màn hình phải **ngậm chặt miệng lắng nghe (`presses lips tightly shut / keeps mouth completely closed while listening`)** trong suốt khoảng thời gian giọng điện thoại phát ra.

### Lỗi 3: Nhân vật tự nhiên biến mất, tự sinh đồ vật lạ trên tay, hoặc tráo tóc/trang phục giữa 2 nhân vật nữ
- **Nguyên nhân**:
  - Viết hành động di chuyển rời vị trí (`walks away`, `steps back from the window`, `cuts to...`) trong clip 8s khiến AI xóa nhân vật khỏi khung hình.
  - Cảnh có 2 phụ nữ (`Ly` và `TieuTam`) nhưng không khóa tách biệt kiểu tóc + trang phục theo vị trí.
- **Quy tắc bắt buộc**:
  - Tuân thủ tuyệt đối `ACTING > ACTION`: giữ cố định vị trí nhân vật (`anchored in their exact established positions throughout the entire 8-second clip; nobody walks out of frame or disappears`).
  - Khi có 2 nhân vật cùng giới tính trong 1 cảnh, bắt buộc có khối `STRICT CHARACTER SEPARATION & POSITION LOCK` mô tả đối lập rõ ràng: ví dụ `LEFT FOREGROUND: high bun + white collared blouse` vs `RIGHT BACKGROUND: long wavy hair + cream dress`.
  - Thêm khóa âm bản chống tự sinh đạo cụ thừa (`Do NOT conjure or spawn any extra shirt, hanger, or random object in hands`).

### Lỗi 4: Nhân vật bị kéo dài người / méo tỷ lệ dọc (`Vertical Stretch / Anamorphic Distortion`) trong khung 9:16
- **Nguyên nhân**: Khi tạo ảnh dọc `9:16` (`768x1376`) với bố cục `medium close-up two-shot` đặt **2 nhân vật đứng ngang hàng đối diện nhau trên cùng một mặt phẳng (`flat side-by-side profile: On the LEFT stands... On the RIGHT stands...`)**, model ảnh `GEM_PIX_2` cố nhét 2 thân người vào chiều ngang hẹp của khung `9:16` nên tự động **bóp ngang / kéo giãn trục dọc (`~1.3x`)** làm mặt, cổ, thân người và cả đèn âm trần tròn bị méo thành hình bầu dục dọc.
- **Quy tắc bắt buộc**:
  1. **CẤM dùng bố cục 2 nhân vật đứng ngang hàng phẳng (`flat side-by-side profile two-shot`) trong khung dọc `9:16`**.
  2. Khi có 2–3 nhân vật trong khung dọc `9:16`, **BẮT BUỘC dùng bố cục lệch chiều sâu (`Foreground vs Middle/Background` hoặc `3/4 Over-the-Shoulder angled depth shot`)** để mỗi nhân vật có đủ không gian chiều ngang tự nhiên.
  3. Luôn thêm cụm khóa tỷ lệ giải phẫu vào `image_prompt`:
     `Natural 1:1 pixel aspect ratio, authentic human head-to-body proportions, circular objects remain perfectly round, no vertical stretching, no horizontal squishing, no anamorphic distortion.`
  4. Ngay sau khi sinh ảnh (`GENERATE_IMAGE` / `REGENERATE_IMAGE`), phải dùng `view_file` kiểm tra tỷ lệ đầu/cổ/thân và các vật thể tròn trong ảnh trước khi render video. Nếu thấy bị kéo dài dọc thì phải đổi góc máy tạo lại ảnh ngay.

### Lỗi 5: Google Flow hậu kiểm xóa video (`as29s failed: [5]`) hoặc nghẽn hàng đợi
- **Nguyên nhân**:
  - Đưa nhân vật trẻ em (`BeNho`) vào cảnh có từ khóa nhạy cảm (`rượu / tipsy / drunk`, `laying a trap`) hoặc câu thoại có từ ngữ đe dọa trực diện (`trả thù thằng cha đó`) làm bộ lọc hậu kiểm của Google Flow xóa `media_id` ở giây thứ 20 (`as29s failed: [5]`).
  - Gửi nhiều lệnh tạo video song song cùng lúc gây lỗi `PUBLIC_ERROR_UNUSUAL_ACTIVITY`.
- **Quy tắc bắt buộc**:
  - Không đưa trẻ em vào các cảnh đối chất nhạy cảm nếu kịch bản gốc không yêu cầu bắt buộc.
  - Áp dụng `FLOW-SAFE FAMILY DRAMA RULE` (Mục XXXVI Master Prompt): giữ nguyên ý nghĩa kịch tính nhưng dùng từ ngữ an toàn với bộ lọc AI.
  - **Chạy tuần tự từng video một (`1 video request at a time`)**: đợi cảnh trước `COMPLETED` mới gửi cảnh tiếp theo.

## 5. Quy trình kiểm duyệt chất lượng bắt buộc trước khi bàn giao (QA Checklist)
Sau khi tạo xong ảnh và video:
1. Kiểm tra từng bức ảnh (`First Frame`) bằng `view_file`:
   - Đúng nhân vật, đúng trang phục/kiểu tóc theo ảnh reference chưa?
   - Tỷ lệ đầu – cổ – thân người có tự nhiên không (không bị kéo dài dọc `vertical stretch`)?
2. Gọi `POST /api/videos/{video_id}/review-sheets` để xuất bảng contact-sheet 36 khung hình/cảnh (`0.0s -> 8.0s`).
3. Dùng `view_file` soi từng contact-sheet:
   - Đúng người mở miệng nói theo từng mốc giây (`Speaker A` nói thì `Speaker B` ngậm miệng và ngược lại) chưa?
   - Có nhân vật nào bị biến mất giữa chừng hoặc hiện chữ phụ đề/tên nhân vật lạ lên màn hình không?
4. Chỉ khi đạt chuẩn 100% mới chạy `POST /api/videos/{video_id}/concat` và bàn giao cho người dùng.

## 6. Cơ Chế Tách Bạch Tiến Trình Chạy Ngầm (Detached Background Queue Worker — Giữ 100% Tự Do Sáng Tạo)

Do Google Flow mất 15–20 phút để tạo tuần tự 8–9 cảnh (`1 request at a time` + chờ cooldown), việc để luồng AI chính đứng đợi (`polling`) sẽ làm treo cuộc trò chuyện. Do đó, quy trình chuẩn được tách làm 2 tầng:

1. **Tầng 1 — Sáng tạo & Đạo diễn 100% tự do (Chạy trực tiếp bởi AI chính, mất ~10–15 giây):**
   - AI chính đọc kịch bản gốc, tự do thiết kế nhân vật, góc máy, cảm xúc và viết toàn bộ `image_prompt` + **Master Prompt 18 bước (`video_prompt`)** cho từng cảnh.
   - AI chính gửi lệnh `POST /api/projects`, `POST /api/scenes` hoặc `PATCH /api/scenes/{scene_id}` vào DB FlowKit (`http://127.0.0.1:8100`).
2. **Tầng 2 — Hàng đợi thực thi & Watchdog chạy ngầm (`flowkit_bg_worker.py --spawn`):**
   - Thay vì đứng chờ từng cảnh trong luồng chat, AI gọi lệnh `--spawn` để giao việc xếp hàng tuần tự cho tiến trình ngầm độc lập (`DETACHED_PROCESS | BELOW_NORMAL_PRIORITY_CLASS`):

```bash
# Chạy ngầm tạo toàn bộ ảnh First Frame (hoặc chỉ các cảnh chỉ định --scenes 1,2,3)
python -X utf8 ".agents/skills/google-flow-video/scripts/flowkit_bg_worker.py" --spawn --project-id "<project_id>" --video-id "<video_id>" --mode images

# Hoặc chạy ngầm render tuần tự toàn bộ Video + tự động Watchdog chống treo as29s + xuất Review Sheets + Concat MP4
python -X utf8 ".agents/skills/google-flow-video/scripts/flowkit_bg_worker.py" --spawn --project-id "<project_id>" --video-id "<video_id>" --mode videos --output-video "D:/Javis trợ Lý/tools/flowkit/output/tap_moi_final.mp4"

# Hoặc truyền file meta JSON / script tùy biến
python -X utf8 ".agents/skills/google-flow-video/scripts/flowkit_bg_worker.py" --spawn --meta-file "D:/Javis trợ Lý/tools/flowkit/ep2_meta.json" --mode full --output-video "D:/Javis trợ Lý/tools/flowkit/output/ep2_final.mp4"
```

- Lệnh `--spawn` trả về `PID` ngay lập tức (`< 0.5 giây`). Worker ngầm sẽ **giữ nguyên 100% nội dung prompt do AI đã viết trong DB**, tự động chờ cooldown, chạy từng cảnh một, tự khởi động lại FlowKit nếu gặp lỗi hậu kiểm `as29s` quá 104s, xuất bảng `review-sheets`, nối file `.mp4` và gửi thông báo về Telegram khi hoàn tất.
- Kiểm tra tiến độ bất kỳ lúc nào tại `D:\Javis trợ Lý\tools\flowkit\output\flowkit_bg_worker_status.json` hoặc `flowkit_bg_worker.log`.


