import json
import re
from pathlib import Path
from collections import Counter

p_live = Path("C:/Users/Admin/Desktop/Nova/data/pancake_minh_thu_live_60_20261110.json")
p_recent = Path("C:/Users/Admin/Desktop/Nova/data/pancake_100_recent_convs_20261029.json")

live_data = json.loads(p_live.read_text(encoding="utf-8"))
recent_data = json.loads(p_recent.read_text(encoding="utf-8"))

all_convs = live_data + recent_data
print(f"Total convs for deep qualitative text analysis: {len(all_convs)}")

def clean_html(text: str) -> str:
    if not text:
        return ""
    txt = re.sub(r"<[^>]+>", "", text)
    return txt.strip()

topics = {
    "Hỏi giá / Combo 75$": 0,
    "Hỏi ship Mỹ / Phí ship / Thời gian giao": 0,
    "Hỏi cách thức thanh toán (Zelle / Tiền mặt / PayPal)": 0,
    "Hỏi mua lẻ 1 cuốn / bộ khác": 0,
    "Hỏi nội dung kinh / cách chép (chữ mờ, bút)": 0,
    "Hỏi nụ xông trầm / vòng tay": 0,
    "Đồng ý chốt đơn / gửi địa chỉ & SĐT": 0,
}

drop_after_msg2_reasons = {
    "Chê giá cao / chỉ muốn mua 1 cuốn rẻ": 0,
    "Im lặng ngay sau khi thấy giá $75": 0,
    "Lo ngại phương thức thanh toán / không có Zelle": 0,
    "Hỏi xong không phản hồi lại lời chào/câu hỏi của Page": 0,
    "Bấm nhầm ad không có nhu cầu thực tế": 0
}

success_drivers = {
    "Page gửi ảnh thật + video mở sách": 0,
    "Page cam kết nhận sách mới thanh toán": 0,
    "Page tư vấn tận tình câu hỏi về các bài kinh": 0,
    "Ưu đãi tặng kèm bút + ngòi + lá bồ đề": 0
}

for c in all_convs:
    msgs = c.get("messages", [])
    text_blob = ""
    cust_texts = []
    for m in msgs:
        txt = clean_html(m.get("message") or m.get("text") or "")
        from_name = (m.get("from") or {}).get("name") or m.get("sender_name") or ""
        role = m.get("role") or ""
        is_cust = "Minh Thư" not in from_name and role != "META_AD" and role != "HUMAN_SALE" and role != "PAGE_SALE"
        if is_cust and txt:
            cust_texts.append(txt)
        text_blob += " " + txt.lower()

    # Topic counts
    if any(k in text_blob for k in ["bao nhiêu", "giá", "thỉnh bao", "combo", "75"]):
        topics["Hỏi giá / Combo 75$"] += 1
    if any(k in text_blob for k in ["ship", "vận chuyển", "giao", "mỹ", "bang", "california", "texas"]):
        topics["Hỏi ship Mỹ / Phí ship / Thời gian giao"] += 1
    if any(k in text_blob for k in ["thanh toán", "zelle", "paypal", "trả tiền", "nhận hàng mới"]):
        topics["Hỏi cách thức thanh toán (Zelle / Tiền mặt / PayPal)"] += 1
    if any(k in text_blob for k in ["lẻ", "1 cuốn", "1 quyển", "mua 1", "chú lăng nghiêm", "địa tạng"]):
        topics["Hỏi mua lẻ 1 cuốn / bộ khác"] += 1
    if any(k in text_blob for k in ["bút", "ngòi", "chữ mờ", "chép", "tập chép", "lá bồ đề"]):
        topics["Hỏi nội dung kinh / cách chép (chữ mờ, bút)"] += 1
    if any(k in text_blob for k in ["trầm", "lư", "hương", "vòng", "nụ"]):
        topics["Hỏi nụ xông trầm / vòng tay"] += 1
    if any(k in text_blob for k in ["gửi về", "địa chỉ", "số điện thoại", "order", "lên đơn"]):
        topics["Đồng ý chốt đơn / gửi địa chỉ & SĐT"] += 1

print("\n--- TOP CHỦ ĐỀ KHÁCH HÀNG HỎI ---")
for k, v in sorted(topics.items(), key=lambda x: x[1], reverse=True):
    print(f"- {k}: {v} lượt ({v/len(all_convs)*100:.1f}%)")
