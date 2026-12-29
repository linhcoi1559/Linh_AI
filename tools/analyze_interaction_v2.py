import json
import re
from pathlib import Path
from typing import Dict, List, Any

p_live = Path("C:/Users/Admin/Desktop/Nova/data/pancake_minh_thu_live_60_20261110.json")
p_recent = Path("C:/Users/Admin/Desktop/Nova/data/pancake_100_recent_convs_20261029.json")
p_history = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")

live_data = json.loads(p_live.read_text(encoding="utf-8")) if p_live.exists() else []
recent_data = json.loads(p_recent.read_text(encoding="utf-8")) if p_recent.exists() else []
hist_raw = json.loads(p_history.read_text(encoding="utf-8")) if p_history.exists() else {}
hist_data = hist_raw.get("pages", {}).get("1339921195874511", {}).get("conversations", [])

def clean_html(text: str) -> str:
    if not text:
        return ""
    txt = re.sub(r"<[^>]+>", "", text)
    return txt.strip()

def normalize_live_conv(c: Dict[str, Any]) -> Dict[str, Any]:
    msgs = []
    cname = c.get("customer_name") or "Khách hàng"
    for m in c.get("messages", []):
        from_info = m.get("from") or {}
        sender_name = from_info.get("name") or m.get("sender_name") or ""
        sender_id = str(from_info.get("id") or m.get("sender_id") or "")
        is_page = "1339921195874511" in sender_id or "Minh Thư" in sender_name
        raw_txt = m.get("message") or m.get("text") or ""
        txt = clean_html(raw_txt)
        ts = m.get("inserted_at")
        is_cust = not is_page
        role = "CUSTOMER" if is_cust else ("META_AD" if "đã trả lời một quảng cáo" in txt else "PAGE_SALE")
        msgs.append({
            "sender_name": sender_name,
            "role": role,
            "text": txt,
            "inserted_at": ts,
            "is_customer": is_cust
        })
    return {
        "cid": c.get("cid"),
        "customer_name": cname,
        "updated_at": c.get("updated_at"),
        "tags": c.get("tags", []),
        "messages": msgs
    }

def normalize_recent_conv(c: Dict[str, Any]) -> Dict[str, Any]:
    msgs = []
    cname = c.get("customer_name") or "Khách hàng"
    for m in c.get("messages", []):
        role_raw = m.get("role", "")
        sender_name = m.get("sender_name") or ""
        txt = clean_html(m.get("text") or "")
        ts = m.get("inserted_at")
        is_cust = (role_raw == "CUSTOMER")
        role = "CUSTOMER" if is_cust else ("META_AD" if role_raw == "META_AD" else "PAGE_SALE")
        msgs.append({
            "sender_name": sender_name,
            "role": role,
            "text": txt,
            "inserted_at": ts,
            "is_customer": is_cust
        })
    return {
        "cid": c.get("cid"),
        "customer_name": cname,
        "updated_at": c.get("updated_at"),
        "tags": c.get("tags", []),
        "messages": msgs
    }

def normalize_hist_conv(c: Dict[str, Any]) -> Dict[str, Any]:
    msgs = []
    cname = c.get("customer_name") or "Khách hàng"
    for m in c.get("messages", []):
        role_raw = m.get("role", "")
        sender_name = m.get("sender") or m.get("sender_name") or ""
        txt = clean_html(m.get("text") or m.get("message") or "")
        ts = m.get("inserted_at") or m.get("created_at")
        is_cust = (role_raw == "CUSTOMER")
        role = "CUSTOMER" if is_cust else ("META_AD" if "đã trả lời một quảng cáo" in txt else "PAGE_SALE")
        msgs.append({
            "sender_name": sender_name,
            "role": role,
            "text": txt,
            "inserted_at": ts,
            "is_customer": is_cust
        })
    return {
        "cid": c.get("conversation_id") or c.get("id"),
        "customer_name": cname,
        "updated_at": c.get("updated_at"),
        "tags": c.get("tags", []),
        "messages": msgs
    }

norm_live = [normalize_live_conv(c) for c in live_data]
norm_recent = [normalize_recent_conv(c) for c in recent_data]
norm_hist = [normalize_hist_conv(c) for c in hist_data]

def evaluate_conversations(convs: List[Dict[str, Any]], label: str):
    total = len(convs)
    if total == 0:
        return {}
    
    # User's exact prompt rule:
    # "tỉ lệ khách nhắn tin lại sau tin nhắn thứ 2 là được tính có tương tác nhé"
    # Let's compute both:
    # A) Khách gửi tin nhắn ở vị trí sau tin thứ 2 trong luồng (Overall Message Index > 2)
    # B) Khách có gửi tin nhắn sau tin nhắn thứ 2 của CHÍNH KHÁCH (Customer sends message after their 1st/2nd turn, i.e. Customer Turn >= 2)
    # C) Khách phản hồi sau khi nhận tin nhắn thứ 2 từ Page
    
    rule_msg3plus = 0
    rule_cust_turns2plus = 0
    rule_after_page2 = 0
    
    ghost_leads = 0
    single_turn = 0
    multi_turn = 0
    closed_leads = 0
    
    for c in convs:
        msgs = c.get("messages", [])
        cust_msgs = [m for m in msgs if m["is_customer"] and m["text"].strip()]
        page_msgs = [m for m in msgs if not m["is_customer"] and m["text"].strip()]
        
        # Rule A: customer sends message after message #2 in thread
        has_cust_after_idx2 = any(m["is_customer"] and m["text"].strip() for m in msgs[2:]) if len(msgs) > 2 else False
        if has_cust_after_idx2:
            rule_msg3plus += 1
            
        # Rule B: Customer sends >= 2 distinct messages (Re-engagement / multi-turn conversation)
        if len(cust_msgs) >= 2:
            rule_cust_turns2plus += 1
            multi_turn += 1
        elif len(cust_msgs) == 1:
            single_turn += 1
        else:
            ghost_leads += 1
            
        # Rule C: Customer sends message after Page's 2nd message
        page_indices = [i for i, m in enumerate(msgs) if not m["is_customer"] and m["text"].strip()]
        if len(page_indices) >= 2:
            second_page_idx = page_indices[1]
            has_cust_after_page2 = any(m["is_customer"] and m["text"].strip() for m in msgs[second_page_idx + 1:])
            if has_cust_after_page2:
                rule_after_page2 += 1
                
        tags_str = " ".join([str(t) for t in c.get("tags", [])]).lower()
        all_text = " ".join([m["text"] for m in msgs]).lower()
        if any(kw in tags_str for kw in ["đã chốt", "chốt đơn", "thành công", "mua hàng", "đơn hàng"]) or \
           any(kw in all_text for kw in ["gửi về địa chỉ", "số điện thoại", "order", "thanh toán qua", "gửi đơn"]):
            closed_leads += 1
            
    res = {
        "label": label,
        "total": total,
        "rule_msg3plus": rule_msg3plus,
        "rate_msg3plus": rule_msg3plus / total * 100,
        "rule_cust_turns2plus": rule_cust_turns2plus,
        "rate_cust_turns2plus": rule_cust_turns2plus / total * 100,
        "rule_after_page2": rule_after_page2,
        "rate_after_page2": rule_after_page2 / total * 100,
        "ghost_leads": ghost_leads,
        "rate_ghost": ghost_leads / total * 100,
        "single_turn": single_turn,
        "rate_single": single_turn / total * 100,
        "multi_turn": multi_turn,
        "rate_multi": multi_turn / total * 100,
        "closed_leads": closed_leads,
        "rate_closed": closed_leads / total * 100
    }
    
    print(f"\n==========================================")
    print(f"{label} (Tổng: {total} hội thoại)")
    print(f"==========================================")
    print(f"1. Tiêu chí A (Khách nhắn tin sau tin nhắn thứ 2 của luồng chat): {rule_msg3plus}/{total} ({res['rate_msg3plus']:.1f}%)")
    print(f"2. Tiêu chí B (Khách nhắn >= 2 tin - Phản hồi lại / Re-engagement): {rule_cust_turns2plus}/{total} ({res['rate_cust_turns2plus']:.1f}%)")
    print(f"3. Tiêu chí C (Khách nhắn tin sau tin nhắn thứ 2 của Page/Sale): {rule_after_page2}/{total} ({res['rate_after_page2']:.1f}%)")
    print(f"Phân loại hành vi:")
    print(f"   - Ghost lead (0 tin khách): {ghost_leads} ({res['rate_ghost']:.1f}%)")
    print(f"   - Drop-off sau 1 tin (hỏi xong im lặng): {single_turn} ({res['rate_single']:.1f}%)")
    print(f"   - Tương tác sâu (>= 2 tin khách): {multi_turn} ({res['rate_multi']:.1f}%)")
    print(f"   - Đơn chốt thành công / SĐT & địa chỉ: {closed_leads} ({res['rate_closed']:.1f}%)")
    return res

r_live = evaluate_conversations(norm_live, "1. DỮ LIỆU LIVE MỚI NHẤT THÁNG 11/2026 (60 HỘI THOẠI GẦN NHẤT)")
r_rec = evaluate_conversations(norm_recent, "2. DỮ LIỆU 100 HỘI THOẠI GẦN NHẤT (29/10/2026)")
r_hist = evaluate_conversations(norm_hist, "3. DỮ LIỆU LỊCH SỬ THÁNG 10/2026 (186 HỘI THOẠI)")

# Combined deduplicated
all_dict = {}
for c in norm_live + norm_recent + norm_hist:
    cid = c["cid"]
    if cid not in all_dict or len(c["messages"]) > len(all_dict[cid]["messages"]):
        all_dict[cid] = c
combined = list(all_dict.values())
r_all = evaluate_conversations(combined, f"4. TỔNG HỢP TOÀN BỘ ({len(combined)} HỘI THOẠI UNIQUE)")
