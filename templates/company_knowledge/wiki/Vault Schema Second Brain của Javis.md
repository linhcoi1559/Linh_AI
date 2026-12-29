---
type: wiki
status: active
tags: [wiki]
origin: javis-learned
created: 2026-09-29
updated: 2026-09-29
source: [[conversations/2026-09-29]]
---
Vault Schema của Javis chia tri thức thành các lớp: sources là nguồn thô bất biến với AI, wiki là lớp AI tạo và duy trì, schema là quy ước, memory là ký ức dài hạn, còn agents, workflows và skills là lớp vận hành [[conversations/2026-09-29]].

Nguyên lý của vault là Sources đi qua INGEST để thành Wiki, từ đó tri thức tích luỹ dần và không phải tái phát hiện ở mỗi câu hỏi [[conversations/2026-09-29]].

Wiki bắt buộc có citation trong thân bài, phân biệt mục tiêu với thực tế, và giữ rõ mâu thuẫn thay vì ghi đè [[conversations/2026-09-29]].

Ba phép toán chính của vault là INGEST để tiêu hoá source, QUERY để trả lời câu hỏi từ wiki và source, và LINT để kiểm tra sức khoẻ wiki mà không tự sửa hàng loạt [[conversations/2026-09-29]].
