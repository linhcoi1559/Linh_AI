import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

# Load data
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

# Detailed analysis of 60 live conversations
live_rows = []
for c in live_data:
    cid = c.get("cid")
    cname = c.get("customer_name") or "Khách hàng"
    msgs = c.get("messages", [])
    updated = c.get("updated_at", "")[:19].replace("T", " ")
    
    clean_msgs = []
    for m in msgs:
        from_info = m.get("from") or {}
        sender_name = from_info.get("name") or m.get("sender_name") or ""
        sender_id = str(from_info.get("id") or m.get("sender_id") or "")
        is_page = "1339921195874511" in sender_id or "Minh Thư" in sender_name
        raw_txt = m.get("message") or m.get("text") or ""
        txt = clean_html(raw_txt)
        ts = m.get("inserted_at")
        clean_msgs.append({
            "is_cust": not is_page,
            "text": txt,
            "ts": ts
        })
        
    cust_msgs = [m for m in clean_msgs if m["is_cust"] and m["text"]]
    page_msgs = [m for m in clean_msgs if not m["is_cust"] and m["text"]]
    
    # Interaction criteria
    # Rule 1: customer msg after overall message #2
    interacted_msg3plus = any(m["is_cust"] and m["text"] for m in clean_msgs[2:]) if len(clean_msgs) > 2 else False
    # Rule 2: customer sent >= 2 messages
    interacted_2plus_cust = (len(cust_msgs) >= 2)
    # Rule 3: customer replied after page's 2nd message
    page_indices = [i for i, m in enumerate(clean_msgs) if not m["is_cust"] and m["text"]]
    interacted_after_page2 = False
    if len(page_indices) >= 2:
        idx2 = page_indices[1]
        interacted_after_page2 = any(m["is_cust"] and m["text"] for m in clean_msgs[idx2+1:])
        
    # Status
    all_text = " ".join([m["text"] for m in clean_msgs]).lower()
    tags_str = " ".join([str(t) for t in c.get("tags", [])]).lower()
    is_closed = any(kw in tags_str for kw in ["đã chốt", "chốt đơn", "thành công", "mua hàng", "đơn hàng"]) or \
                any(kw in all_text for kw in ["gửi về địa chỉ", "số điện thoại", "order", "thanh toán qua", "gửi đơn", "lên đơn"])
                
    behavior = "Tương tác sâu (>=2 tin)" if interacted_2plus_cust else ("Rơi rụng sau 1 tin" if len(cust_msgs) == 1 else "Ghost Lead (0 tin)")
    
    first_cust_q = cust_msgs[0]["text"] if cust_msgs else "(Không nhắn tin)"
    first_cust_q_short = (first_cust_q[:50] + "...") if len(first_cust_q) > 50 else first_cust_q
    
    live_rows.append({
        "cid": cid,
        "name": cname,
        "updated": updated,
        "msg_count": len(msgs),
        "cust_msg_count": len(cust_msgs),
        "interacted_msg3plus": interacted_msg3plus,
        "interacted_2plus_cust": interacted_2plus_cust,
        "interacted_after_page2": interacted_after_page2,
        "behavior": behavior,
        "is_closed": is_closed,
        "first_q": first_cust_q_short
    })

print(f"Processed {len(live_rows)} live rows.")
out_file = Path("C:/Users/Admin/Desktop/Nova/data/live_minh_thu_analyzed.json")
out_file.write_text(json.dumps(live_rows, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Saved to {out_file}")
