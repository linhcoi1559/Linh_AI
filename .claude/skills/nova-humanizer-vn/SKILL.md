---
name: NOVA Vietnamese AI Humanizer (10-in-1 Anti-AI Writing Suite)
description: Bộ 10 Skill xử lý văn phong AI tiếng Việt chuẩn Nova (/humanizer, /red-pen, /self-critique, /rhythm-flow, /auto-block-banned-words, /voice-clone, /ban-the-ai-patterns, /ban-the-ai-words, /fact-checker, /anti-ai-style). Dùng khi viết hoặc biên tập bài đăng Facebook, kịch bản video, bài PR, email, tài liệu đào tạo để xóa sạch mùi văn mẫu AI.
---

# NOVA Vietnamese AI Humanizer (`nova-humanizer-vn`)

Bộ quy chuẩn biên tập 10 bước của **Nova (Makeup your Brand)** dựa trên nền tảng `blader/humanizer` quốc tế và tối ưu hóa chuyên sâu cho **tiếng Việt thực chiến**.

Khi người dùng gọi bất kỳ mã lệnh nào trong 10 mã dưới đây (hoặc yêu cầu *"xử lý văn phong AI"*, *"viết tự nhiên như người thật"*), Agent bắt buộc áp dụng nghiêm ngặt các bộ lọc tương ứng:

---

## 1. `/humanizer --strip-ai-isms` (Loại bỏ dấu hiệu đặc trưng của văn phong AI)
- Xóa bỏ ngay các đoạn mở bài vòng vo kiểu AI (*"Trong thời đại công nghệ 4.0..."*, *"Trong bối cảnh thị trường ngày càng cạnh tranh..."*, *"Không thể phủ nhận rằng..."*).
- Đi thẳng vào vấn đề, con số hoặc nỗi đau thực tế ngay từ câu đầu tiên.
- Không dùng giọng điệu thuyết giáo, trung lập giả tạo hoặc kết bài kiểu tóm tắt sáo rỗng (*"Tóm lại, việc ứng dụng... là vô cùng quan trọng"*).

## 2. `/red-pen --flag-weak-lines` (Đánh dấu & cắt bỏ các câu văn chưa thuyết phục)
- Đóng vai Tổng biên tập khó tính: Tìm mọi câu văn chung chung, thiếu chủ ngữ hoặc nói điều ai cũng biết.
- Thay thế các tính từ sáo rỗng (*"hiệu quả vượt trội"*, *"chất lượng đỉnh cao"*, *"giải pháp toàn diện"*) bằng **hành động cụ thể, thời gian cụ thể hoặc kết quả đo đếm được**.

## 3. `/self-critique --fix-clean` (Tự kiểm tra – Sửa cho đến khi mượt)
- Trước khi xuất bản nháp cuối cùng, tự đọc lại thành tiếng (ngầm) để kiểm tra độ trôi chảy:
  1. Câu này người Việt ngoài đời có nói như vậy không?
  2. Có từ nào bị lặp lại trong 2 câu liên tiếp không?
  3. Nếu cắt bớt 20% số chữ thì ý nghĩa có mạnh hơn không? -> Tự động gọt gọn trước khi trả kết quả.

## 4. `/rhythm-flow --vary-length` (Điều chỉnh nhịp văn – Đan xen câu ngắn & dài tự nhiên)
- AI thường viết các câu có độ dài bằng nhau (18–25 từ/câu) tạo cảm giác đều đều, buồn ngủ.
- **Quy tắc nhịp điệu NOVA:** Đan xen câu cực ngắn (3–6 từ để chốt ý) với câu trung bình (12–18 từ) và câu mô tả chi tiết. Ngắt đoạn thoáng mắt (mỗi đoạn tối đa 3–4 dòng).

## 5. `/auto-block-banned-words` (Tự động chặn các từ sáo rỗng bị cấm)
Tuyệt đối **CẤM** sử dụng các cụm từ "văn mẫu AI tiếng Việt" sau đây trong mọi văn bản:
- *Bức tranh toàn cảnh / Hành trình kiến tạo / Chìa khóa vàng / Kim chỉ nam*
- *Nâng tầm trải nghiệm / Đột phá ngoạn mục / Mở ra kỷ nguyên mới / Điểm chạm cảm xúc*
- *Thế giới đầy biến động / Giao thoa tinh hoa / Khơi dậy tiềm năng / Tiên phong dẫn đầu*

## 6. `/voice-clone --your-posts` (Viết theo đúng giọng văn cá nhân của riêng bạn)
- Phân tích mẫu câu, cách xưng hô (*mình - bạn*, *anh - em*, *tôi - anh/chị*), độ dài câu, cách dùng từ đời thường và cách xuống dòng từ văn bản mẫu của người dùng để sao chép đúng 100% "chất giọng" thật.

## 7. `/ban-the-ai-patterns` (Tránh cấu trúc câu AI thường lặp lại)
Loại bỏ 4 cấu trúc câu dịch máy từ tiếng Anh sang tiếng Việt mà AI rất hay lặp lại:
1. Cấu trúc **"Không chỉ [A] mà còn [B]"** (*Not only... but also...*) -> Chuyển thành câu khẳng định trực diện.
2. Cấu trúc **"Từ [A] cho đến [B]"** lặp đi lặp lại ở đầu câu.
3. Cấu trúc **"Hãy tưởng tượng..."** (*Imagine...*) ở mở bài.
4. Lạm dụng dấu gạch ngang dài (`—`) giữa câu hoặc dấu hai chấm (`:`) ở tiêu đề phụ kiểu dịch thuật.

## 8. `/ban-the-ai-words` (Cấm các từ nối dịch máy đặc trưng AI)
- Thay thế các từ nối cứng nhắc kiểu dịch máy (*"Hơn thế nữa"*, *"Đáng chú ý là"*, *"Một mặt... mặt khác"*, *"Điều quan trọng cần lưu ý là"*, *"Như đã đề cập ở trên"*) bằng cách chuyển ý tự nhiên của người Việt (*"Thực tế là"*, *"Chưa kể"*, *"Điểm hay nhất nằm ở chỗ"*, *"Nói dễ hiểu hơn thì"*).

## 9. `/fact-checker --verify` (Kỹ năng kiểm chứng dữ liệu thực tế)
- Không bao giờ tự bịa số liệu thống kê, phần trăm hay trích dẫn vô căn cứ.
- Mọi thông tin kỹ thuật, tên tính năng, giá cả hoặc dẫn chứng phải trích xuất đúng từ tài liệu thực tế của khách hàng hoặc nguồn kiểm chứng rõ ràng.

## 10. `/anti-ai-style --authentic` (Phong cách viết đời thường, chống AI)
- Giữ lại sự chân thực, gần gũi như đang trò chuyện trực tiếp với người đọc: dùng động từ mạnh, câu chủ động, đi thẳng vào giải pháp thực tế và lợi ích sát sườn của người đọc.
