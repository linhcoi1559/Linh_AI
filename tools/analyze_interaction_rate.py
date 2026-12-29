import json
import re
from pathlib import Path
from typing import Dict, List, Any

# Load all 3 files
p_live = Path("C:/Users/Admin/Desktop/Nova/data/pancake_minh_thu_live_60_20261110.json")
p_recent = Path("C:/Users/Admin/Desktop/Nova/data/pancake_100_recent_convs_20261029.json")
p_history = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")

live_data = json.loads(p_live.read_text(encoding="utf-8")) if p_live.exists() else []
recent_data = json.loads(p_recent.read_text(encoding="utf-8")) if p_recent.exists() else []
hist_raw = json.loads(p_history.read_text(encoding="utf-8")) if p_history.exists() else {}
hist_data = hist_raw.get("pages", {}).get("1339921195874511", {}).get("conversations", [])

print(f"Loaded: Live={len(live_data)}, Recent 100={len(recent_data)}, History 186={len(hist_data)}")

def clean_html(text: str) -> str:
    if not text:
        return ""
    txt = re.sub(r"<[^>]+>", "", text)
    return txt.strip()

def is_meta_ad_system_msg(text: str) -> bool:
    clean = clean_html(text)
    if not clean:
        return True
    if "đã trả lời một quảng cáo" in clean:
        return True
    return False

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
        
        # Role determination
        if is_page:
            if is_meta_ad_system_msg(raw_txt):
                role = "META_AD"
            elif "🙏 Nam Mô A Di Đà Phật!" in txt and ("Chào" in txt or "quan tâm đến" in txt):
                role = "BOT_GREETING"
            else:
                role = "PAGE_SALE"
        else:
            role = "CUSTOMER"
            
        msgs.append({
            "sender_name": sender_name,
            "role": role,
            "text": txt,
            "inserted_at": ts,
            "is_customer": (role == "CUSTOMER")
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
        sender_type = m.get("sender_type") or m.get("from_type") or ""
        sender_name = m.get("sender_name") or m.get("from_name") or ""
        txt = clean_html(m.get("message") or m.get("text") or "")
        ts = m.get("inserted_at") or m.get("created_at")
        is_cust = (sender_type == "customer") or (cname in sender_name) or ("Minh Thư" not in sender_name and sender_type != "page")
        msgs.append({
            "sender_name": sender_name,
            "role": "CUSTOMER" if is_cust else "PAGE_SALE",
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

# Process each dataset
norm_live = [normalize_live_conv(c) for c in live_data]
norm_recent = [normalize_recent_conv(c) for c in recent_data]
norm_hist = [normalize_hist_conv(c) for c in hist_data]

print(f"Normalized counts: live={len(norm_live)}, recent={len(norm_recent)}, hist={len(norm_hist)}")

# Analyze interaction for a list of convs
def evaluate_conversations(convs: List[Dict[str, Any]], label: str):
    total = len(convs)
    if total == 0:
        return
    
    # Interpretation 1: Any CUSTOMER message after message #2 in overall thread (idx >= 2 in 0-indexed, meaning msg 3+)
    interacted_turn3plus = []
    # Interpretation 2: Customer sent >= 2 messages in the thread (customer 2nd turn retention)
    interacted_cust_msgs_2plus = []
    # Interpretation 3: Customer replied after Page sent at least 1 response to customer
    interacted_after_page_reply = []
    
    # Drop-off analysis:
    # 0 customer msg (pure ad click ghost lead)
    ghost_leads = []
    # 1 customer msg only, then drop
    single_turn_drop = []
    # >= 2 customer msgs (engaged)
    multi_turn_engaged = []
    
    # Orders / Leads closed
    closed_orders = []
    
    for c in convs:
        msgs = c.get("messages", [])
        cust_msgs = [m for m in msgs if m["is_customer"] and m["text"].strip()]
        page_msgs = [m for m in msgs if not m["is_customer"] and m["text"].strip()]
        
        # Check rule 1: customer message after overall message #2 (index 2, 3, 4...)
        # Note: in thread sequence, if len(msgs) >= 3, is any message at index >= 2 from customer?
        has_cust_after_msg2 = any(m["is_customer"] for m in msgs[2:]) if len(msgs) > 2 else False
        if has_cust_after_msg2:
            interacted_turn3plus.append(c)
            
        # Check rule 2: customer sent >= 2 messages
        if len(cust_msgs) >= 2:
            interacted_cust_msgs_2plus.append(c)
            multi_turn_engaged.append(c)
        elif len(cust_msgs) == 1:
            single_turn_drop.append(c)
        else:
            ghost_leads.append(c)
            
        # Check rule 3: Customer replied after Page responded to customer's first message
        # Find index of first customer msg, then first page reply after it, then check if another customer msg follows
        first_cust_idx = next((i for i, m in enumerate(msgs) if m["is_customer"]), None)
        if first_cust_idx is not None:
            first_page_after = next((i for i in range(first_cust_idx + 1, len(msgs)) if not msgs[i]["is_customer"]), None)
            if first_page_after is not None:
                has_subsequent_cust = any(msgs[i]["is_customer"] for i in range(first_page_after + 1, len(msgs)))
                if has_subsequent_cust:
                    interacted_after_page_reply.append(c)
                    
        # Check tags or order signals
        tags_str = " ".join([str(t) for t in c.get("tags", [])]).lower()
        all_text = " ".join([m["text"] for m in msgs]).lower()
        if any(kw in tags_str for kw in ["đã chốt", "chốt đơn", "thành công", "mua hàng", "đơn hàng"]) or \
           any(kw in all_text for kw in ["gửi về địa chỉ", "số điện thoại", "order", "thanh toán qua", "gửi đơn"]):
            closed_orders.append(c)
            
    print(f"\n==========================================")
    print(f"DATASET: {label} (Total: {total} conversations)")
    print(f"==========================================")
    print(f"1. Tiêu chí 1 (Khách nhắn tin từ vị trí > 2 trong luồng chat):")
    print(f"   - Có tương tác: {len(interacted_turn3plus)} / {total} ({len(interacted_turn3plus)/total*100:.1f}%)")
    print(f"2. Tiêu chí 2 (Khách nhắn >= 2 tin nhắn - Re-engagement / Phản hồi lại):")
    print(f"   - Có tương tác: {len(interacted_cust_msgs_2plus)} / {total} ({len(interacted_cust_msgs_2plus)/total*100:.1f}%)")
    print(f"3. Tiêu chí 3 (Khách phản hồi sau khi Page/Sale tư vấn câu đầu tiên):")
    print(f"   - Có tương tác: {len(interacted_after_page_reply)} / {total} ({len(interacted_after_page_reply)/total*100:.1f}%)")
    print(f"Phân bổ hành vi:")
    print(f"   - Ghost lead (bấm ad không nhắn chữ nào): {len(ghost_leads)} ({len(ghost_leads)/total*100:.1f}%)")
    print(f"   - Rơi rụng sau 1 tin (hỏi giá xong im lặng): {len(single_turn_drop)} ({len(single_turn_drop)/total*100:.1f}%)")
    print(f"   - Tương tác sâu (trò chuyện đa lượt >= 2 tin): {len(multi_turn_engaged)} ({len(multi_turn_engaged)/total*100:.1f}%)")
    print(f"   - Đơn chốt / để lại SĐT & địa chỉ: {len(closed_orders)} ({len(closed_orders)/total*100:.1f}%)")

evaluate_conversations(norm_live, "1. DỮ LIỆU LIVE MỚI NHẤT THÁNG 11/2026 (60 HỘI THOẠI GẦN NHẤT)")
evaluate_conversations(norm_recent, "2. DỮ LIỆU 100 HỘI THOẠI GẦN NHẤT (29/10/2026)")
evaluate_conversations(norm_hist, "3. DỮ LIỆU LỊCH SỬ THÁNG 10/2026 (186 HỘI THOẠI)")

# Combined unique conversations
all_dict = {}
for c in norm_live + norm_recent + norm_hist:
    cid = c["cid"]
    if cid not in all_dict or len(c["messages"]) > len(all_dict[cid]["messages"]):
        all_dict[cid] = c
combined = list(all_dict.values())
evaluate_conversations(combined, f"4. TỔNG HỢP TOÀN BỘ ({len(combined)} HỘI THOẠI UNIQUE)")
