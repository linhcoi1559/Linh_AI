import json
from pathlib import Path

p1 = Path("C:/Users/Admin/Desktop/Nova/data/pancake_100_recent_convs_20261029.json")
p2 = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")

d1 = json.loads(p1.read_text(encoding="utf-8")) if p1.exists() else []
d2 = json.loads(p2.read_text(encoding="utf-8")) if p2.exists() else {}

print(f"d1 count: {len(d1)}")
cids_d1 = {c.get("cid") for c in d1 if c.get("cid")}
print(f"d1 unique cids: {len(cids_d1)}")
pages_d1 = {c.get("page") for c in d1}
print(f"d1 pages: {pages_d1}")

mt_d2 = d2.get("pages", {}).get("1339921195874511", {})
convs_d2 = mt_d2.get("conversations", [])
print(f"d2 mt count: {len(convs_d2)}")
if convs_d2:
    print("d2 conv sample keys:", convs_d2[0].keys())
    cids_d2 = {c.get("id") or c.get("cid") for c in convs_d2}
    print(f"d2 unique cids: {len(cids_d2)}")
    overlap = cids_d1.intersection(cids_d2)
    print(f"Overlap between d1 and d2: {len(overlap)}")
