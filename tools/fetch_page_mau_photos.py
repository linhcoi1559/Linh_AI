import sys
import httpx
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import evnhanoi_news_radar as enr

out_dir = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/outputs/evn_key_visual/page_mau_refs")
out_dir.mkdir(parents=True, exist_ok=True)

fbids = ['1616759080491351', '1613251284175464', '1612279480939311', '1611997250967534']
for fbid in fbids:
    p = enr.download_fb_lookaside_photo(fbid, fbid)
    if p and p.exists():
        from PIL import Image
        with Image.open(p) as im:
            print(f"Downloaded FBID {fbid}: size={im.size}, aspect_ratio={im.size[0]/im.size[1]:.2f}, file={p.name}")
