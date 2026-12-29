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

# Check how many conversations we can fetch with pagination
url = f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations"
params = {"page_access_token": tok, "page_size": 50}
resp = httpx.get(url, params=params, timeout=15.0)
data = resp.json()
print("Keys in response:", data.keys())
convs = data.get("conversations", [])
print(f"Fetched {len(convs)} convs on page 1")
print("Has more / next page info:", {k: v for k, v in data.items() if k != "conversations"})
