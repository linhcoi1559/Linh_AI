import sys
import json
import httpx
from pathlib import Path
server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()
print("Token:", token[:20], "...")

# Create Google Doc via Drive API v3
resp = httpx.post(
    "https://www.googleapis.com/drive/v3/files",
    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    json={
        "name": "BÁO CÁO TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ - TÂM LINH SHIP MỸ",
        "mimeType": "application/vnd.google-apps.document"
    },
    timeout=15.0
)
print("Drive create status:", resp.status_code)
if resp.status_code in (200, 201):
    file_data = resp.json()
    doc_id = file_data.get("id")
    print("Created Doc ID:", doc_id)
    # Make public read-only (or editor)
    perm_resp = httpx.post(
        f"https://www.googleapis.com/drive/v3/files/{doc_id}/permissions",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"role": "reader", "type": "anyone"},
        timeout=15.0
    )
    print("Permission status:", perm_resp.status_code)
    doc_url = f"https://docs.google.com/document/d/{doc_id}/edit?usp=sharing"
    print("Public Doc URL:", doc_url)
