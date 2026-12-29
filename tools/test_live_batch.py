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

# Fetch latest inbox conversations
url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
resp = httpx.get(url, params={"type": "INBOX", "order_by": "updated_at", "page_access_token": tok}, timeout=25.0)
live_convs = resp.json().get("conversations", [])
print(f"Live API returned {len(live_convs)} conversations.")
if live_convs:
    print(f"Latest: {live_convs[0].get('id')} - updated: {live_convs[0].get('updated_at')}")
    print(f"Oldest in batch: {live_convs[-1].get('id')} - updated: {live_convs[-1].get('updated_at')}")
