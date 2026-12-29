import re
import time
import requests
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT_DIR = Path(r"C:\Users\Admin\Desktop\\Nova\tools\video-studio\public\di_vat_cua_me")
OUT_DIR.mkdir(parents=True, exist_ok=True)

ids = [
    "1i1Pywca436HNn_bGrWaxMrUxVnwNi0HG",
    "1iUIYpT7B78MS1Sb3KYmvuyf0falqJLF0",
    "1j_gQdYYkykWPKK0RlsfbicaPfGkyTE7h",
    "13LUeGL89ORiBGUgnhcpL7GmuJ1a4-_6N",
    "1aj_frq15YDKjhEOJ5LUApeFJS3WC9rF0",
    "1XwGb_CPmQ7MFHvU9w7EX1HdGtc9z5N3q",
]

for i, fid in enumerate(ids, 1):
    r = requests.get(f"https://drive.google.com/uc?export=download&id={fid}", timeout=30, allow_redirects=True)
    ct = r.headers.get("Content-Type", "")
    cd = r.headers.get("Content-Disposition", "")
    ext = ".png" if "png" in ct else (".jpg" if ("jpeg" in ct or "jpg" in ct) else (".webp" if "webp" in ct else ".bin"))
    fn = f"drive_{i:02d}_{fid[:8]}{ext}"
    if "filename=" in cd:
        m = re.search(r'filename="?([^";]+)', cd)
        if m:
            fn = m.group(1).strip()
    p = OUT_DIR / fn
    p.write_bytes(r.content)
    print(f"{i}. {fn} | {ct} | {len(r.content)} bytes")

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pages = [x for x in b.contexts[0].pages if "flow.google.com" in x.url]
    if pages:
        pg = pages[0]
        btn = pg.locator('button:has-text("Create with Google Flow"), a:has-text("Create with Google Flow")').first
        if btn.count() > 0:
            btn.click()
            time.sleep(4)
        print("Flow tab URL now:", pg.url)
    else:
        print("No flow tab found. Pages:", [x.url for x in b.contexts[0].pages])
