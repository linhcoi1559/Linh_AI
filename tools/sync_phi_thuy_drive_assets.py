import sys
import os
import json
import time
from pathlib import Path
import httpx

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()
folder_id = "1nT6hvJp7N1JYGv72eIYd4t2p5hZmlVSX"

out_dir = Path("C:/Users/Admin/Desktop/Nova/system/memory/phi_thuy_photos")
out_dir.mkdir(parents=True, exist_ok=True)

query = f"'{folder_id}' in parents and trashed = false"
url = "https://www.googleapis.com/drive/v3/files"
params = {
    "q": query,
    "fields": "files(id, name, mimeType, size, createdTime, modifiedTime)",
    "pageSize": 100
}

resp = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, params=params, timeout=20.0)
files = resp.json().get("files", [])
print(f"Total files in folder: {len(files)}")

catalog = []
downloaded_count = 0
skipped_count = 0

with httpx.Client(timeout=60.0) as client:
    for idx, f in enumerate(files):
        fid = f["id"]
        fname = f["name"].strip()
        fsize = int(f.get("size", 0))
        target_path = out_dir / fname
        
        # Download if not exists or size mismatch
        if not target_path.exists() or target_path.stat().st_size != fsize:
            dl_url = f"https://www.googleapis.com/drive/v3/files/{fid}?alt=media"
            try:
                dl_resp = client.get(dl_url, headers={"Authorization": f"Bearer {token}"})
                if dl_resp.status_code == 200:
                    target_path.write_bytes(dl_resp.content)
                    downloaded_count += 1
                    print(f"[{idx+1}/{len(files)}] Downloaded: {fname} ({fsize/1024:.1f} KB)")
                else:
                    print(f"[{idx+1}/{len(files)}] Failed to download {fname}: status {dl_resp.status_code}")
            except Exception as e:
                print(f"[{idx+1}/{len(files)}] Error downloading {fname}: {e}")
        else:
            skipped_count += 1
            print(f"[{idx+1}/{len(files)}] Exists: {fname}")
            
        catalog.append({
            "id": fid,
            "name": fname,
            "size": fsize,
            "local_path": str(target_path.resolve()),
            "drive_link": f"https://drive.google.com/file/d/{fid}/view"
        })

# Save catalog JSON
catalog_json = out_dir / "catalog.json"
catalog_json.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Done! Downloaded: {downloaded_count}, Skipped (already existed): {skipped_count}, Total cataloged: {len(catalog)}")
