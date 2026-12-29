import sys
import json
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import evnhanoi_news_radar as enr

print("Scanning live posts from https://www.facebook.com/Ngoinhaevnhanoi ...")
try:
    posts = enr.scan_ngoinha_evnhanoi_fb_page(max_posts=6)
    print(f"Successfully scraped {len(posts)} posts from Page Mau EVNHANOI:")
    for idx, p in enumerate(posts):
        print(f"\n================ POST {idx+1} ================")
        print(f"URL: {p.get('url')}")
        print(f"FBIDs: {p.get('fbids')}")
        print(f"Videos: {p.get('video_urls')}")
        print(f"Text:\n{p.get('text', '')[:400]}...")
except Exception as e:
    print("Error scanning:", e)
