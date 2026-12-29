import sys
import httpx
from datetime import datetime
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import load_us_pages_credentials

pages = load_us_pages_credentials()
minh_thu = next((p for p in pages if "1339921195874511" in p["page_id"]), None)
pid = minh_thu["page_id"]
tok = minh_thu["token"]

url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
# Test unix timestamp for 2026-11-07
ts_str = "2026-11-07T12:23:04.427000"
dt = datetime.fromisoformat(ts_str)
unix_ts = int(dt.timestamp())

for p_key in ["until", "since", "inserted_after", "inserted_before"]:
    resp = httpx.get(url, params={"type": "INBOX", "order_by": "updated_at", "page_access_token": tok, p_key: unix_ts}, timeout=10.0)
    c = resp.json().get("conversations", [])
    print(f"{p_key}={unix_ts} -> count={len(c)}, first={c[0].get('id') if c else None}, last_time={c[-1].get('updated_at') if c else None}")
