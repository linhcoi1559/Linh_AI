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

# Test different pagination params
for param_name in ["page_number", "page", "current_page", "offset"]:
    url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
    params = {"type": "INBOX", "order_by": "updated_at", "page_access_token": tok, param_name: 2}
    resp = httpx.get(url, params=params, timeout=15.0)
    data = resp.json()
    convs = data.get("conversations", [])
    first_id = convs[0].get("id") if convs else None
    print(f"Param {param_name}=2: count={len(convs)}, first_id={first_id}")
