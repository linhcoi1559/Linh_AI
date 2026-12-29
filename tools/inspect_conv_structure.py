import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/data/pancake_100_recent_convs_20261029.json")
convs = json.loads(p.read_text(encoding="utf-8"))
print(f"Total convs in file: {len(convs)}")

for i in range(5):
    c = convs[i]
    print(f"\n--- Conv {i+1}: {c.get('customer_name')} (ID: {c.get('cid')}) ---")
    msgs = c.get("messages", [])
    print(f"Message count: {len(msgs)}")
    for idx, m in enumerate(msgs[:6]):
        role = m.get("role")
        sender = m.get("sender_name")
        text = (m.get("text") or "").replace("\n", " ")[:60]
        ts = m.get("inserted_at")
        print(f"  [{idx+1}] role={role} | sender={sender} | text={text}")
