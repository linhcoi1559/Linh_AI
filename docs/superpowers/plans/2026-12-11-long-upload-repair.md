# Kế hoạch sửa đăng video dài 11/12/2026

Goal: hoàn tất đúng sáu video dài đã duyệt, không tạo bản trùng.
Architecture: sửa uploader Playwright dùng chung; nhận diện truyền tệp/xử lý; tiếp tục draft/interrupted theo đúng tiêu đề thay vì tạo mới. Giữ lịch/tài khoản/nội dung.
Tech stack: Python, Playwright, YouTube Studio hiện có.

- [x] Đọc log và screenshot xác nhận Camera ngắt ở32%, Giải Mã lỗi click mô tả.
- [x] Kiểm thử trạng thái tải và force-fill: quan sát RED rồi GREEN; hiện7tests đạt.
- [x] Sửa uploader; tăng timeout long của3runner lên2700, giữ Shorts420. Lock upload3600.
- [x] Kiểm tra Studio: Tech đã Public khZRdytyGj0, không tải lại; Camera/Giải/Frost có bản lỗi.
- [ ] Tiếp tục các bản có sẵn, xác minh URL công khai và lưu receipt.
- [x] Kiểm tra đủ18Shorts, FB L&A dài20:38; gửi5link +blocker vàoTelegram (message2008).
- [x] Review độc lập một lần:2Important về phân trang và tên file trước khi điền tiêu đề đã sửa và4test RED→GREEN.

Ruling: sửa trực tiếp có backup vì Nova độc lập, khônggit; khôngcommit/push/restartserver.
Ruling: không xóa bản cũ; chỉ dùng Resume upload/Edit draft trong đúngrow. Nếu Public/không xác định/chồngtiêuđề thì dừng, tránh tạo bản khác.
Ruling: nhãnAI Facebook dài không bật được19:57; không bỏ cờAI để lách lỗi. Poster20:00 bị launcher PUBLISH_STATIC_MEDIA=False chủ động bỏ qua; chưa đổi chính sách này.
Tiến độ live và bằng chứng: E:/Nova/data/long-repair-20261211.

## Kết quả còn chặn lúc 2026-12-11T22:37:00.623305
- 5/6video dài công khai, phát được. Nhịp đãPublic19:05 nên không tải lại. Giải Mã khôi phục IDcK-m6wwPncs, Frost Wc7PNZ1kEQ8.
- Camera16:43 bị provider từ chối Video is too long. Feature eligibility đúngkênh: Intermediate Eligible, chưaEnabled. Đã hỏi chủ xác minh điện thoại hoặc phê duyệt bản<15phút; chưa có câu trả lời. Không tự đổi bản đãchốt và không tải lại khi chưa đủđiều kiện.
- File gốc/metadata/thumb giữ nguyên tạiE. Chỉ hủy phiên tải dở không phát đượczosghhlqm4Q; thay thếu3omnDzpVek bịchặnđộdài, không tínhlàposted.
- Shared uploader chờ truyền file hoàn tất, xửlýResume/editor/wizard, trạngtháipendingrõràng; longconfirm600s,3parenttimeout2700s, kiểmtraquyền>15phúttrướcupload.40tests vàlivehelper đạt. Không restartserver/thayđổi lịch.
