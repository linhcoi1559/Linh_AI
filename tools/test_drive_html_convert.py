import sys
import json
import httpx
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()

html_content = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>BÁO CÁO TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ</title>
<style>
body { font-family: Arial, sans-serif; line-height: 1.6; }
h1 { color: #1E3A8A; }
p { font-size: 14px; }
table { border-collapse: collapse; width: 100%; margin-top: 15px; }
th, td { border: 1px solid #cbd5e1; padding: 8px 12px; text-align: left; }
th { background-color: #1E3A8A; color: white; }
</style>
</head>
<body>
<h1>BÁO CÁO TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ - TÂM LINH SHIP MỸ</h1>
<p><strong>Ngày lập báo cáo:</strong> 10/11/2026</p>
<p><strong>Đơn vị vận hành:</strong> Nova AI Operations</p>
<table>
<tr><th>Chỉ số</th><th>Số lượng</th><th>Tỷ lệ</th></tr>
<tr><td>Tổng hội thoại</td><td>327</td><td>100%</td></tr>
<tr><td>Có tương tác sau tin 2</td><td>188</td><td>57.5%</td></tr>
</table>
</body>
</html>"""

# Multipart upload to Drive v3 with conversion to Google Doc
boundary = "===BOUNDARY_12345==="
metadata = {
    "name": "BÁO CÁO TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ - TÂM LINH SHIP MỸ (TEST CONVERT)",
    "mimeType": "application/vnd.google-apps.document"
}

body = (
    f"--{boundary}\r\n"
    f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
    f"{json.dumps(metadata)}\r\n"
    f"--{boundary}\r\n"
    f"Content-Type: text/html; charset=UTF-8\r\n\r\n"
    f"{html_content}\r\n"
    f"--{boundary}--\r\n"
).encode("utf-8")

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": f"multipart/related; boundary={boundary}"
}

upload_url = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart"
resp = httpx.post(upload_url, headers=headers, content=body, timeout=30.0)
print("Upload status:", resp.status_code)
if resp.status_code in (200, 201):
    file_info = resp.json()
    new_doc_id = file_info.get("id")
    print("New Google Doc ID:", new_doc_id)
    
    # Make public
    perm_resp = httpx.post(
        f"https://www.googleapis.com/drive/v3/files/{new_doc_id}/permissions",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"role": "reader", "type": "anyone"},
        timeout=15.0
    )
    print("Permission status:", perm_resp.status_code)
    print("Google Doc Link:", f"https://docs.google.com/document/d/{new_doc_id}/edit?usp=sharing")
else:
    print("Error:", resp.text)
