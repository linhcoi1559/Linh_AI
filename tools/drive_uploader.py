import os
import sys
import json
import httpx
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
if str(server_dir) not in sys.path:
    sys.path.insert(0, str(server_dir))

import google_sheets_manager as gsm

def upload_file_to_drive(file_path: str, folder_id: str = None, new_name: str = None):
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    file_name = new_name or p.name
    file_size = p.stat().st_size
    token = gsm.get_valid_access_token()
    
    metadata = {"name": file_name}
    if folder_id:
        metadata["parents"] = [folder_id]
        
    init_url = "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Type": "video/mp4",
        "X-Upload-Content-Length": str(file_size)
    }
    
    with httpx.Client(timeout=60.0) as client:
        res_init = client.post(init_url, headers=headers, json=metadata)
        if res_init.status_code not in (200, 201):
            raise RuntimeError(f"Drive init upload failed ({res_init.status_code}): {res_init.text}")
        
        upload_url = res_init.headers.get("Location")
        if not upload_url:
            raise RuntimeError(f"No Location header returned from Drive: {res_init.headers}")
            
        with open(p, "rb") as f:
            content = f.read()
            
        res_upload = client.put(
            upload_url,
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(file_size)
            },
            content=content,
            timeout=180.0
        )
        
        if res_upload.status_code not in (200, 201):
            raise RuntimeError(f"Drive chunk upload failed ({res_upload.status_code}): {res_upload.text}")
            
        data = res_upload.json()
        file_id = data.get("id")
        web_link = f"https://drive.google.com/file/d/{file_id}/view"
        print(f"Uploaded successfully! ID: {file_id}, Link: {web_link}")
        return {
            "id": file_id,
            "name": file_name,
            "webViewLink": web_link,
            "folder_id": folder_id
        }

if __name__ == "__main__":
    if len(sys.argv) > 1:
        fpath = sys.argv[1]
        fid = sys.argv[2] if len(sys.argv) > 2 else "1lUMB4RphZ2ruFb9U0mTLrXviPAJH4kcZ"
        res = upload_file_to_drive(fpath, fid)
        print(json.dumps(res, indent=2))
