# Quy chuẩn dựng video Nova — 12/12/2026

Yêu cầu của anh Linh: không dùng ảnh, lặp clip hay lặp lời chỉ để đủ phút. Giờ và tài khoản đăng của sáu kênh giữ nguyên.

1. Viết một câu hỏi cụ thể, lời giải thích/ví dụ mới và nguồn kiểm chứng. Phải đạt khoảng thời lượng trong plan bằng kịch bản đủ nội dung và các cảnh mới có ý nghĩa. Camera: 15–20 phút; Giải Mã: 10–15 phút; Nhịp Công Nghệ: 8–12 phút. Không tự rút video dài xuống 2–3 phút. Thiếu nội dung thì nghiên cứu/bổ sung ví dụ và cảnh; không lặp clip, giữ hình hay đọc chậm để lấp phút.
2. Mỗi cảnh có `shots` là các khoảng nguồn riêng: `file`, `start`, `duration`, `visual_purpose`. Tổng cảnh phải phủ lời đọc; thiếu thì bổ sung tư liệu đúng chủ đề/có quyền dùng hoặc mô hình giải thích có nội dung mới. Video dài phải đạt khoảng thời lượng đã chốt; không tự rút dưới mức plan. Không stream-loop, giữ hình cuối để lấp chỗ, đổi crop rồi coi là cảnh mới.
3. Chỉ dùng ảnh khi phân tích một chi tiết sản phẩm/tài liệu: `image_role=product_detail|archival_evidence|diagram_detail`, `visual_purpose` cụ thể hiển thị trên cảnh, tối đa 6 giây/ảnh và tối đa 25% video. Không album ảnh pan/zoom, kể cả MP4 60fps.
4. L&A: ưu tiên clip áo thật, chất vải, thử size, in tên số hoặc thao tác đặt áo thực. Bộ dựng bán hàng nhận `scenes[].video` và `source_start`; ảnh chi tiết chỉ bổ trợ. Khi không có clip thật, được dùng mô hình hoạt họa nguyên bản để giải thích cách đo size, kiểm danh sách hoặc duyệt tên/số: `demo_type=size_check|order_flow|print_proof`, ba `demo_steps` cụ thể. Ghi rõ minh họa, không mô phỏng thành cảnh quay áo thật.
5. Lò Content: dùng ghi màn hình quy trình thực hoặc hoạt họa giải thích có trạng thái nội dung thay đổi. Không con trỏ chạy trên một tấm bảng giữ tĩnh. Dùng `tools/lo_content_video_builder.py` và kế hoạch cảnh có mục đích.
6. Camera: xác minh nguồn, thời gian/bối cảnh sự kiện. Không lấy clip thời tiết bất kỳ rồi kể là một camera ghi đúng sự kiện. Thiếu chứng cứ thì đổi lời thành minh họa và nói rõ, hoặc đổi chủ đề.
7. Frost: cảnh quay liên quan từng ý, các khoảng độc lập, lời kể nguyên bản. Không tuần hoàn vài clip tuyết/sông để kéo dài. Dùng `tools/english_story_builder.py` với shot plan thực.
8. Giải Mã: nguồn bảo tàng/cơ quan khoa học/nghiên cứu phù hợp; xếp hạng phải có tiêu chí và bằng chứng. Dùng bản đồ/sơ đồ đúng ý khi footage không giải thích được. Không gọi “top lớn nhất” nếu chỉ chọn vài ví dụ.
9. Dùng các bộ dựng chuẩn. Nếu tự viết renderer khác, phải gọi `plan_shots`, `reserve_shots`, `validate_visual_mix` trong `tools/nova_media_quality.py`, xuất `.visual-plan.json`, chạy giải mã toàn file và xem từng cảnh. Kiểm tra âm thanh, phụ đề, hình-thật khớp lời đọc, nguồn/giấy phép và trùng với bài đã đăng.
10. Kết quả kỹ thuật đạt không đồng nghĩa nội dung đã được kiểm chứng. `.motion.json` tách `technical_verified` khỏi `editorial_verified`. Chỉ nói đã đăng khi có URL/biên nhận đúng tài khoản. Không tự đăng thêm, đổi lịch hoặc thay file đang được uploader dùng.

Nguồn không đủ: báo rõ kênh, khung và tư liệu còn thiếu; tiếp tục kênh khác. Không báo “đủ plan” bằng một file filler. Video đã dựng trước bản sửa cần được rà lại riêng; sửa mã không tự sửa MP4 cũ.

## Duyệt bản mới trước khi hàng đợi nhận
Builder ghi `.motion.json` với `quality_policy=review_required_v1`; thiếu review thì publisher chặn. Sau khi xem các cảnh, đối chiếu lời đọc/nguồn và giải mã toàn file, lưu `.quality-review.json` cạnh MP4 với `status=approved`, `sha256` của đúng MP4, phạm vi kiểm tra và bằng chứng. Chưa đạt dùng `needs_correction` và nêu lý do. Không tự ghi approved chỉ vì FFmpeg chạy thành công. Khi MP4 thay đổi, SHA không còn khớp và phải duyệt lại. Giữ biên nhận đã đăng; không thay file đang được uploader sử dụng.


## Quy trình nội dung mới, ưu tiên từ 15/12/2026
Quyết định mới của chủ thay thế các chỉ dẫn cũ cho phép tự dựng sơ đồ/hoạt họa làm nội dung chính ở Camera Sự Thật 24h, Frost Chronicles, Giải Mã & Xếp Hạng 60s và Lò Content AI.
Bốn kênh này phải tìm video/content viral từ Trung Quốc hoặc nước ngoài phù hợp chủ đề kênh, giữ thông tin nguồn, bằng chứng mức quan tâm và quyền sử dụng; dịch chính xác theo ngôn ngữ mục tiêu của kênh, dựng từ footage nguồn, làm phụ đề đồng bộ và thumbnail riêng rồi kiểm duyệt trước khi đăng. Không lấy video bất kỳ rồi tự gọi viral; không chỉ dịch tiêu đề. Không giả sự kiện, không lặp cảnh để đủ phút, không thay footage bằng sơ đồ tự vẽ. Tư liệu chưa có quyền dùng hoặc bản dịch chưa kiểm được thì chưa sẵn sàng. Không hứa tránh bản quyền chỉ bằng dịch/đổi sub/thumbnail. Nhịp Công Nghệ và L&A Sport không áp quy trình bắt buộc này. Giữ nguyên giờ/tài khoản và thời lượng plan 6 kênh. Kiểm URL/biên nhận trước khi đăng bù; processing phải xác minh, không upload lại ngay. Video nguồn gốc và bản dựng lưu trên E. Không tự xóa/ẩn bài đã đăng khi chưa có chỉ định.


## Quyết định ngày 16/12/2026 — Lò Content chỉ đăng Shorts
Theo yêu cầu mới nhất của chủ, Lò Content AI chỉ dựng và đăng 3 Shorts/ngày ở các khung hiện có 11:15, 16:15, 20:15. Dừng video dài và loại Lò khỏi lượt video dài 19:55; không chuyển khung này thành Shorts thứ tư. Quyết định này thay yêu cầu cũ 3 Shorts + 1 dài riêng cho Lò. Giữ giờ và định dạng của 5 kênh còn lại. Giữ bản dài đã dựng và mọi biên nhận, không xóa/đăng lại. Quy trình nguồn nước ngoài, bản dịch, phụ đề, thumbnail và duyệt nội dung vẫn áp dụng cho Shorts.


## L&A Sport từ 16/12/2026
Chỉ đăng highlight bóng đá từ footage đã kiểm tra quyền dùng. Ghi rõ trận, ngày, tác giả và giấy phép. Dùng ảnh bìa của đúng pha bóng, ghi SHA256 ảnh cạnh SHA256 MP4. Dừng quảng cáo áo, gói hướng dẫn đặt áo và poster bán hàng. Giờ và tài khoản giữ nguyên. Chờ xác nhận ảnh bìa trên nền tảng trước khi xuất bản.

Giữ mẫu ảnh bìa L&A do chủ kênh chọn. Phần trên là ảnh của đúng pha bóng, giữa là dải trắng ghi L&A SPORT, phần dưới là các mảng chéo cam, đỏ và hồng đậm với tiêu đề chữ trắng. Giữ khoảng an toàn cho tiêu đề khi nền tảng cắt ảnh xem trước. Dùng cùng bố cục cho ảnh dọc và ảnh ngang. Với nền tảng chọn ảnh bìa từ video, kiểm tra bản xem trước đúng khung trước khi lưu.

## Đối soát đủ bài theo lịch — yêu cầu ngày 16/12/2026

Đối soát từng kênh cá nhân, từng nền tảng Facebook, TikTok, YouTube và từng khung đang bật trong lịch Nova. Một nền tảng chỉ có nghĩa vụ đăng ở khung đã cấu hình cho đúng tài khoản hoặc Trang. Theo dõi riêng bài đã công khai, đã hẹn giờ, đang xử lý, bản nháp và khung thiếu; đối chiếu bài thật, biên nhận và khóa chống trùng. Một tệp đã duyệt hoặc một lần upload thành công chưa xác nhận bài đã công khai.

Khi thiếu bài, tìm hoặc dựng nội dung đạt chuẩn vào hàng đợi trước khung còn hiệu lực. Báo khung đã lỡ để chủ chốt giờ đăng bù. Giữ đúng ID khi nền tảng đang xử lý hoặc đã tạo bản nháp; đối chiếu ảnh bìa thực tế và gửi link sau khi xác nhận công khai đúng tài khoản. Giữ chính sách Lò chỉ đăng Shorts và L&A chỉ đăng highlight bóng đá.
