import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")
if p.exists():
    d = json.loads(p.read_text(encoding="utf-8"))
    print("Keys in p2:", d.keys())
    if "conversations" in d:
        print("conversations len:", len(d["conversations"]))
    for k in d.keys():
        v = d[k]
        if isinstance(v, list):
            print(f"Key {k} is list of len {len(v)}")
        elif isinstance(v, dict):
            print(f"Key {k} is dict of keys {list(v.keys())[:5]}")
