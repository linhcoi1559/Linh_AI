import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")
d = json.loads(p.read_text(encoding="utf-8"))
mt = d["pages"]["1339921195874511"]
print("Type of mt:", type(mt))
if isinstance(mt, dict):
    print("Keys of mt:", mt.keys())
    for k in mt:
        if isinstance(mt[k], list):
            print(f"Key {k}: list of {len(mt[k])}")
elif isinstance(mt, list):
    print("Length of mt list:", len(mt))
    if len(mt) > 0:
        print("Sample item keys:", mt[0].keys())
