import json
from pathlib import Path

p_history = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/sources/pancake-tam-linh-us-conversations-2026-10-22.json")
hist_raw = json.loads(p_history.read_text(encoding="utf-8"))
convs = hist_raw.get("pages", {}).get("1339921195874511", {}).get("conversations", [])

c0 = convs[0]
print(f"Customer: {c0.get('customer_name')}")
for m in c0.get("messages", [])[:5]:
    print(m.get("sender_type"), m.get("inserted_at"), m.get("text", "")[:40])
