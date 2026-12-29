---
type: wiki
status: active
tags: [wiki]
origin: javis-learned
created: 2026-10-12
updated: 2026-10-12
source: [[conversations/2026-10-12]]
---
**Cơ chế hạn mức Basic API của Lark Open Platform** quy định cách tính và khóa hạn mức gọi API hàng tháng đối với các ứng dụng nội bộ (Custom Apps) của doanh nghiệp [[conversations/2026-10-12]].

### 1. Phạm vi tính hạn mức theo Tenant
- Hạn mức Basic API tính gộp chung cho toàn bộ tổ chức (Tenant), áp dụng cho tổng số lượt gọi của tất cả Custom App thuộc tổ chức đó (thực tế tính đến 12/10/2026) [[conversations/2026-10-12]].
- Việc tạo thêm App ID mới trong cùng một Tenant không làm mới hạn mức mà vẫn chịu chung trạng thái hết hạn mức (thực tế tính đến 12/10/2026) [[conversations/2026-10-12]].
- Hạn mức được hệ thống Lark tự động làm mới về 0 vào ngày 01 đầu tháng tiếp theo [[conversations/2026-10-12]].

### 2. Hành vi khi vượt hạn mức (Mã lỗi 99991403)
- Khi tổ chức vượt hạn mức, Lark trả về mã lỗi `99991403` (*This month's API call quota has been exceeded*) [[conversations/2026-10-12]].
- Toàn bộ các dịch vụ thuộc nhóm Basic API bị khóa đồng thời, bao gồm: Sheets API (đọc/ghi bảng tính), IM Message API (`im.v1.message` - gửi tin nhắn bot) và IM Files API (`im.v1.files` - tải tệp tin lên chat) (thực tế tính đến 12/10/2026) [[conversations/2026-10-12]].

### 3. Phương án xử lý khi chạm trần hạn mức
- Đọc dữ liệu bảng tính ngoại tuyến bằng cách tải tệp `.xlsx` hoặc `.csv` về máy thay vì gọi Sheets API [[conversations/2026-10-12]].
- Gửi tài liệu và báo cáo qua kênh thay thế (như Telegram) để người dùng chuyển tiếp trực tiếp vào nhóm Lark bằng tài khoản cá nhân thay vì thông qua bot API [[conversations/2026-10-12]].
- Đăng ký nâng hạn mức API cho tổ chức trên Lark Developer Console [[conversations/2026-10-12]].
