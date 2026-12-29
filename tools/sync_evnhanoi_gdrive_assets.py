import sys
import os
import json
import time
from pathlib import Path
import httpx
from PIL import Image

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()
folder_id = "1kyXOtbv67Aty8X4F1iulc5pF9g1wdf8l"

raw_dir = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/viet_anh_gdrive_59/raw")
opt_dir = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/viet_anh_gdrive_59/optimized")
thumb_dir = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/viet_anh_gdrive_59/thumbs")

raw_dir.mkdir(parents=True, exist_ok=True)
opt_dir.mkdir(parents=True, exist_ok=True)
thumb_dir.mkdir(parents=True, exist_ok=True)

# Query file list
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
        fname = f["name"].replace("Copy of ", "").strip()
        fsize = int(f.get("size", 0))
        raw_path = raw_dir / fname
        opt_path = opt_dir / fname
        thumb_path = thumb_dir / fname
        
        # Download if not exists or size mismatch
        if not raw_path.exists() or raw_path.stat().st_size != fsize:
            dl_url = f"https://www.googleapis.com/drive/v3/files/{fid}?alt=media"
            try:
                dl_resp = client.get(dl_url, headers={"Authorization": f"Bearer {token}"})
                if dl_resp.status_code == 200:
                    raw_path.write_bytes(dl_resp.content)
                    downloaded_count += 1
                    print(f"[{idx+1}/{len(files)}] Downloaded {fname} ({fsize/1024/1024:.1f} MB)")
                else:
                    print(f"[{idx+1}/{len(files)}] Error downloading {fname}: {dl_resp.status_code}")
                    continue
            except Exception as e:
                print(f"[{idx+1}/{len(files)}] Exception downloading {fname}: {e}")
                continue
        else:
            skipped_count += 1
            
        # Optimize image for video/web if needed
        try:
            if not opt_path.exists():
                with Image.open(raw_path) as im:
                    # Save web-optimized Full HD max (1920 max dim)
                    im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
                    im.convert("RGB").save(opt_path, "JPEG", quality=88, optimize=True)
            if not thumb_path.exists():
                with Image.open(raw_path) as im:
                    im.thumbnail((480, 480), Image.Resampling.LANCZOS)
                    im.convert("RGB").save(thumb_path, "JPEG", quality=80)
        except Exception as e:
            print(f"Optimization error for {fname}: {e}")

        catalog.append({
            "id": fid,
            "filename": fname,
            "size_bytes": fsize,
            "size_mb": round(fsize / (1024 * 1024), 2),
            "raw_path": str(raw_path),
            "optimized_path": str(opt_path),
            "thumb_path": str(thumb_path)
        })

# Save catalog JSON
catalog_file = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/viet_anh_gdrive_59/catalog.json")
catalog_file.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

# Save Catalog Markdown
md_content = f"""# Kho Tư Liệu Ảnh Gốc EVNHANOI (59 Tệp Gốc Máy Ảnh)

- **Nguồn:** Thư mục Google Drive do anh Việt Anh (EVNHANOI) cung cấp (`{folder_id}`)
- **Ngày đồng bộ:** {time.strftime('%Y-%m-%d %H:%M:%S')}
- **Tổng số tệp:** {len(catalog)} ảnh chất lượng cao (Canon DSLR RAW/High-Res)
- **Tổng dung lượng:** {sum(c['size_mb'] for c in catalog):.1f} MB (~{sum(c['size_mb'] for c in catalog)/1024:.2f} GB)
- **Thư mục lưu trữ:**
  * Ảnh gốc RAW: `outputs/evn_key_visual/viet_anh_gdrive_59/raw/`
  * Ảnh tối ưu Full HD (1920px dựng video/web): `outputs/evn_key_visual/viet_anh_gdrive_59/optimized/`
  * Ảnh Thumbnail tra cứu: `outputs/evn_key_visual/viet_anh_gdrive_59/thumbs/`

## Danh mục chi tiết

| STT | Tên tệp | Dung lượng | Đường dẫn tối ưu |
| :---: | :--- | :---: | :--- |
"""

for i, c in enumerate(catalog):
    md_content += f"| {i+1} | `{c['filename']}` | {c['size_mb']} MB | `outputs/evn_key_visual/viet_anh_gdrive_59/optimized/{c['filename']}` |\n"

md_file = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/viet_anh_gdrive_59/CATALOG.md")
md_file.write_text(md_content, encoding="utf-8")

print(f"\nCOMPLETED SYNC: Downloaded {downloaded_count}, Skipped {skipped_count}, Total {len(catalog)} files.")
