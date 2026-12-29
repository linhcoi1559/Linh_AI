import sys
import httpx
import time
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()
dest_dir = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/viet_anh_gdrive_59")
dest_dir.mkdir(parents=True, exist_ok=True)

# Test downloading the first file: Copy of 632A3861.jpg (ID: 1Paveg5-MClEkOv2tIdOUHPvgEH2c8SlK)
file_id = "1Paveg5-MClEkOv2tIdOUHPvgEH2c8SlK"
file_name = "632A3861.jpg"
out_path = dest_dir / file_name

print(f"Testing download of {file_name}...")
t0 = time.time()
dl_url = f"https://www.googleapis.com/drive/v3/files/{file_id}?alt=media"

with httpx.Client(timeout=60.0) as client:
    resp = client.get(dl_url, headers={"Authorization": f"Bearer {token}"})
    if resp.status_code == 200:
        out_path.write_bytes(resp.content)
        dur = time.time() - t0
        mb = len(resp.content) / (1024 * 1024)
        print(f"Downloaded {mb:.2f} MB in {dur:.2f}s ({mb/dur:.2f} MB/s) to {out_path}")
    else:
        print("Download error:", resp.status_code, resp.text[:200])
