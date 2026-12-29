import sys
import httpx
import json
import time
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import load_us_pages_credentials

pages = load_us_pages_credentials()
minh_thu = next((p for p in pages if "1339921195874511" in p["page_id"]), None)
pid = minh_thu["page_id"]
tok = minh_thu["token"]

print(f"Fetching 60 live conversations for Minh Thu ({pid})...")
url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
resp = httpx.get(url, params={"type": "INBOX", "order_by": "updated_at", "page_access_token": tok}, timeout=25.0)
live_convs = resp.json().get("conversations", [])

detailed_live = []
t0 = time.time()
with httpx.Client(timeout=15.0) as client:
    for idx, c in enumerate(live_convs):
        cid = c.get("id")
        cname = (c.get("from") or {}).get("name") or ((c.get("customers") or [{}])[0].get("name")) or "Khách hàng"
        m_url = f"https://pages.fm/api/public_api/v1/pages/{pid}/conversations/{cid}/messages"
        try:
            m_resp = client.get(m_url, params={"page_access_token": tok})
            msgs = m_resp.json().get("messages", [])
        except Exception as e:
            print(f"Error fetching msgs for {cid}: {e}")
            msgs = []
        
        detailed_live.append({
            "cid": cid,
            "page": "Minh Thư - Ấn Phẩm Tu Tập Phật Giáo tại Mỹ và Canada",
            "page_id": pid,
            "customer_name": cname,
            "updated_at": c.get("updated_at"),
            "tags": [t.get("text") for t in c.get("tags", []) if isinstance(t, dict)],
            "raw_messages_count": len(msgs),
            "messages": msgs
        })
        if (idx + 1) % 15 == 0:
            print(f"  Fetched {idx + 1}/{len(live_convs)} convs...")

out_path = Path("C:/Users/Admin/Desktop/Nova/data/pancake_minh_thu_live_60_20261110.json")
out_path.write_text(json.dumps(detailed_live, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Saved {len(detailed_live)} live convs to {out_path} in {time.time() - t0:.2f}s")
