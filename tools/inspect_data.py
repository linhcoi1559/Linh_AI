import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/data/pancake_100_recent_convs_20261029.json")
if p.exists():
    d = json.loads(p.read_text(encoding="utf-8"))
    print(f"File exists, type={type(d)}, len={len(d) if isinstance(d, (list, dict)) else 'N/A'}")
    if isinstance(d, list) and len(d) > 0:
        print("Sample conv keys:", d[0].keys())
        print("First conv messages count:", len(d[0].get("messages", [])))
        print("First conv customer:", d[0].get("customer", {}).get("name") or d[0].get("from", {}).get("name"))
        if "messages" in d[0] and len(d[0]["messages"]) > 0:
            print("Message keys:", d[0]["messages"][0].keys())
            print("First 3 messages:", [(m.get("from", {}).get("name") or m.get("role") or m.get("sender"), m.get("message") or m.get("text", "")[:40]) for m in d[0]["messages"][:3]])

p2 = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")
if p2.exists():
    d2 = json.loads(p2.read_text(encoding="utf-8"))
    print(f"p2 exists, type={type(d2)}, len={len(d2) if isinstance(d2, (list, dict)) else 'N/A'}")
