import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/data/pancake_minh_thu_live_60_20261110.json")
data = json.loads(p.read_text(encoding="utf-8"))
print(f"Total live convs: {len(data)}")

for i in range(3):
    c = data[i]
    print(f"\n--- Conv {i+1}: {c.get('customer_name')} ({c.get('cid')}) - Msgs: {c.get('raw_messages_count')} ---")
    msgs = c.get("messages", [])
    for idx, m in enumerate(msgs[:6]):
        from_info = m.get("from") or {}
        sender_name = from_info.get("name") or m.get("sender_name")
        sender_id = from_info.get("id") or m.get("sender_id")
        text = (m.get("message") or m.get("text") or "").replace("\n", " ")[:60]
        ts = m.get("inserted_at")
        print(f"  [{idx+1}] sender={sender_name} (id={sender_id}) | ts={ts} | text={text}")
