import sys
import httpx
import json
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()
folder_id = "1kyXOtbv67Aty8X4F1iulc5pF9g1wdf8l"

print(f"Checking Google Drive folder: {folder_id}...")

# Query files inside this folder
query = f"'{folder_id}' in parents and trashed = false"
url = "https://www.googleapis.com/drive/v3/files"
params = {
    "q": query,
    "fields": "files(id, name, mimeType, size, createdTime, modifiedTime, thumbnailLink, webViewLink)",
    "pageSize": 100
}

resp = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, params=params, timeout=20.0)
print("Drive status:", resp.status_code)
if resp.status_code == 200:
    data = resp.json()
    files = data.get("files", [])
    print(f"Found {len(files)} files/folders inside {folder_id}:")
    for f in files:
        size_kb = int(f.get("size", 0)) / 1024 if f.get("size") else 0
        print(f"- {f.get('name')} | mime: {f.get('mimeType')} | size: {size_kb:.1f} KB | ID: {f.get('id')}")
else:
    print("Error:", resp.text)
    
    # Try public check if permission needed or if it's open to anyone with the link
    # We can also check folder metadata
    f_url = f"https://www.googleapis.com/drive/v3/files/{folder_id}?fields=id,name,mimeType"
    f_resp = httpx.get(f_url, headers={"Authorization": f"Bearer {token}"}, timeout=15.0)
    print("Folder metadata check:", f_resp.status_code, f_resp.text)
