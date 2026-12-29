---
type: wiki
status: active
tags: [wiki]
origin: javis-learned
created: 2026-09-29
updated: 2026-09-29
source: [[conversations/2026-09-29]]
---
Data Cache là cơ chế lưu snapshot số liệu kinh doanh trong brain/05 - Data Cache để tránh gọi lại MCP cho các kỳ đã đóng [[conversations/2026-09-29]].

Khi người dùng hỏi về kỳ đã đóng, Javis kiểm tra cache trước; nếu có cache thì đọc trực tiếp và ghi chú là từ cache [[conversations/2026-09-29]].

Khi người dùng hỏi về kỳ hiện tại như hôm nay hoặc tuần này, Javis luôn gọi MCP để lấy số liệu mới nhất [[conversations/2026-09-29]].

Tên file cache dùng mẫu {source}_{YYYY-MM}_{kind}.md, ví dụ pos_2026-06_doanh-thu.md [[conversations/2026-09-29]].
