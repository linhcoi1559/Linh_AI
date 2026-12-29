# Nova — personal independent application

Workspace: E:/Nova. Owner: anh Nguyễn Văn Linh.
Use Vietnamese. Verify changes before reporting success. Protect credentials and personal data.
Never connect, synchronize, deploy or publish to any previous company's servers, repos or accounts.
Do not automatically commit/push or enable listeners. Preserve personal conversations, files and logins.
Publishing requires an explicit personal account/page; no inherited target fallback.
Keep SQLite backups and verify health before any runtime cutover.

## Kiểm tra kết nối và báo cáo (quyết định 15/12/2026)
- Trước khi trả lời về kết nối, bài thiếu hoặc báo cáo: đọc dữ liệu hiện tại, không suy từ trí nhớ. Chạy lệnh chỉ đọc `E:/Nova/.venv/Scripts/python.exe -X utf8 E:/Nova/tools/publishing_connection_audit.py`; nếu không có tool chạy lệnh, đọc JSON tài khoản, log runner và reminders tại đường dẫn mà công cụ cung cấp. Không có quyền đọc thì nói chưa xác minh, không nói chưa kết nối.
- Phân biệt MCP/Graph API/Meta Ads với phiên Chrome đăng bài Facebook/YouTube/TikTok. Danh sách javis_connections không bao phủ tài khoản đăng bài trình duyệt. Có cấu hình chưa chứng minh còn đăng nhập; thiếu API chưa chứng minh phiên trình duyệt mất kết nối. Không yêu cầu đăng nhập lại khi chưa có lỗi phiên đúng tài khoản.
- Báo cáo Ads đã được chủ yêu cầu bỏ, không gọi meta_ads_insights, không yêu cầu kết nối lại Ads, không dùng Ads để giải thích thiếu báo cáo bài đăng.
- Báo cáo bài đăng: kiểm tra lịch daily_publish_summary_22h.py, fired_at/error và dữ liệu posted/dedup. Chỉ kết luận đã đăng khi có bằng chứng tương ứng; pending/processing phải tách khỏi công khai đã xác minh. Không gửi lại hay đăng lại để thử.
- Bộ mã và dữ liệu đăng bài chuẩn ở E:/Nova. BRAINS_DIR=E:/Nova/brains; Desktop/Nova là junction tới E:/Nova, cùng một bộ file. Lịch quá hạn đã chuyển sang lần chạy kế tiếp, giữ nguyên cron 6 kênh. Đọc dữ liệu mới trước khi kết luận.


## Quy trình nội dung mới, ưu tiên từ 15/12/2026
Quyết định mới của chủ thay thế các chỉ dẫn cũ cho phép tự dựng sơ đồ/hoạt họa làm nội dung chính ở Camera Sự Thật 24h, Frost Chronicles, Giải Mã & Xếp Hạng 60s và Lò Content AI.
Bốn kênh này phải tìm video/content viral từ Trung Quốc hoặc nước ngoài phù hợp chủ đề kênh, giữ thông tin nguồn, bằng chứng mức quan tâm và quyền sử dụng; dịch chính xác theo ngôn ngữ mục tiêu của kênh, dựng từ footage nguồn, làm phụ đề đồng bộ và thumbnail riêng rồi kiểm duyệt trước khi đăng. Không lấy video bất kỳ rồi tự gọi viral; không chỉ dịch tiêu đề. Không giả sự kiện, không lặp cảnh để đủ phút, không thay footage bằng sơ đồ tự vẽ. Tư liệu chưa có quyền dùng hoặc bản dịch chưa kiểm được thì chưa sẵn sàng. Không hứa tránh bản quyền chỉ bằng dịch/đổi sub/thumbnail. Nhịp Công Nghệ và L&A Sport không áp quy trình bắt buộc này. Giữ nguyên giờ/tài khoản và thời lượng plan 6 kênh. Kiểm URL/biên nhận trước khi đăng bù; processing phải xác minh, không upload lại ngay. Video nguồn gốc và bản dựng lưu trên E. Không tự xóa/ẩn bài đã đăng khi chưa có chỉ định.
