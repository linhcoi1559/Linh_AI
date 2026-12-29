import json
from pathlib import Path

p_history = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")
hist_raw = json.loads(p_history.read_text(encoding="utf-8"))
convs = hist_raw.get("pages", {}).get("1339921195874511", {}).get("conversations", [])

c0 = convs[0]
for idx, m in enumerate(c0.get("messages", [])[:6]):
    print(f"[{idx+1}] keys: {list(m.keys())}")
    print(f"     from: {m.get('from')} | role: {m.get('role')} | text: {repr(m.get('text', '')[:30])}")
