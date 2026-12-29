import re

with open("gdrive_page.html", "r", encoding="utf-8") as f:
    html = f.read()

# Check title
title = re.findall(r'<title>(.*?)</title>', html)
print("Page title:", title)

# Look for all occurrences of 10f2ro22vEYQhMDfIu0OuXu6FgrezfjRY
print("Folder ID count in html:", html.count("10f2ro22vEYQhMDfIu0OuXu6FgrezfjRY"))

# Look for any JSON-like structures with file names
# Google Drive embed data often in _WIZ_global_data or AF_initDataCallback
scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
print(f"Total script tags: {len(scripts)}")
for i, s in enumerate(scripts):
    if "10f2ro22vEYQhMDfIu0OuXu6FgrezfjRY" in s or "initDataCallback" in s:
        print(f"Script {i} contains keywords, len={len(s)}")
        # Look for drive items inside
        items = re.findall(r'\["([a-zA-Z0-9_-]{28,35})",\["([^"]+)"', s)
        if items:
            print(f"  Found items: {items[:10]}")
