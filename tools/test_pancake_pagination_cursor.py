import sys
import httpx
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import load_us_pages_credentials

pages = load_us_pages_credentials()
minh_thu = next((p for p in pages if "1339921195874511" in p["page_id"]), None)
pid = minh_thu["page_id"]
tok = minh_thu["token"]

# Let's see what happens if we pass 'until' with the updated_at timestamp of the 60th conversation
url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
resp = httpx.get(url, params={"type": "INBOX", "order_by": "updated_at", "page_access_token": tok}, timeout=15.0)
convs = resp.json().get("conversations", [])
print(f"Batch 1: {len(convs)} convs")
if convs:
    last_conv = convs[-1]
    last_updated = last_conv.get("updated_at")
    print(f"Last updated: {last_updated}")
    
    for p_key in ["until", "before", "updated_before", "inserted_before", "last_updated_at", "cursor"]:
        resp2 = httpx.get(url, params={"type": "INBOX", "order_by": "updated_at", "page_access_token": tok, p_key: last_updated}, timeout=10.0)
        c2 = resp2.json().get("conversations", [])
        print(f"Testing {p_key}={last_updated} -> count={len(c2)}, first={c2[0].get('id') if c2 else None}")
