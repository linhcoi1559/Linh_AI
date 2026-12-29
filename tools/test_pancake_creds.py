import sys
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))

from pancake_us_chatbot import load_us_pages_credentials

pages = load_us_pages_credentials()
print(f"Found {len(pages)} pages:")
for p in pages:
    print(f"- {p['name']} | ID: {p['page_id']} | Token length: {len(p['token'])}")
