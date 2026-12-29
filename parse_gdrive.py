import re
import json

with open("gdrive_page.html", "r", encoding="utf-8") as f:
    html = f.read()

# Look for patterns of files
# Look for zip, rar, 7z, or folder title
print("Searching for file extensions...")
for ext in ["zip", "rar", "7z", "tar", "gz", "txt", "json"]:
    found = re.findall(rf'[\w\s\-\._()]+\.{ext}', html, re.I)
    if found:
        print(f"Found {ext}: {set(found)}")

# Look for folder title or items in JS data
# Often in window['_DRIVE_ivd'] or similar WIZ data
matches = re.findall(r'\["([a-zA-Z0-9_-]{20,})","([^"]+)",(?:null|true|false|\d+)', html)
print(f"Found {len(matches)} generic id-name pairs")
valid_files = []
for fid, fname in matches:
    if any(ext in fname.lower() for ext in ['.zip', '.rar', '.7z', 'skill', '51', 'video']):
        valid_files.append((fid, fname))
print("Matched files/folders:", valid_files[:20])

# Look for specific string "51" or "SKILL"
print("Occurrences of '51':")
for m in re.finditer(r'.{0,50}51.{0,50}', html):
    s = m.group(0).strip()
    if "skill" in s.lower() or "zip" in s.lower() or "rar" in s.lower() or "edit" in s.lower():
        print("  ->", s)
