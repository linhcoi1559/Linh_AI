import sys
from pathlib import Path
import httpx

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import load_us_pages_credentials

pages = load_us_pages_credentials()
minh_thu = next((p for p in pages if "1339921195874511" in p["page_id"]), None)
if not minh_thu:
    print("Minh Thu credentials not found!")
    sys.exit(1)

pid = minh_thu["page_id"]
tok = minh_thu["token"]
print(f"Testing Pancake API for Minh Thu ({pid})...")

url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations?page_size=10"
resp = httpx.get(url, params={"page_access_token": tok}, timeout=15.0)
print(f"Status: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    convs = data.get("conversations", [])
    print(f"Fetched {len(convs)} conversations from live Pancake API!")
    if convs:
        c0 = convs[0]
        print(f"Sample live conv id: {c0.get('id')}, customer: {c0.get('from', {}).get('name')}, updated_at: {c0.get('updated_at')}")
else:
    print("Response text:", resp.text[:200])
