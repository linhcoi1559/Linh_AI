import sys
import httpx
import time
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import load_us_pages_credentials

pages = load_us_pages_credentials()
minh_thu = next((p for p in pages if "1339921195874511" in p["page_id"]), None)
pid = minh_thu["page_id"]
tok = minh_thu["token"]

# Fetch conversations
url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
resp = httpx.get(url, params={"type": "INBOX", "order_by": "updated_at", "page_access_token": tok}, timeout=25.0)
live_convs = resp.json().get("conversations", [])[:5]

t0 = time.time()
with httpx.Client(timeout=15.0) as client:
    for c in live_convs:
        cid = c.get("id")
        m_url = f"https://pages.fm/api/public_api/v1/pages/{pid}/conversations/{cid}/messages"
        m_resp = client.get(m_url, params={"page_access_token": tok})
        msgs = m_resp.json().get("messages", [])
        print(f"Conv {cid} ({c.get('from', {}).get('name')}): {len(msgs)} messages")
print(f"Fetched 5 convs in {time.time() - t0:.2f}s")
