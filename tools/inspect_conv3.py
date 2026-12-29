import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/data/pancake_minh_thu_live_60_20261110.json")
data = json.loads(p.read_text(encoding="utf-8"))

c3 = data[2] # Ha Tran
print(f"Customer: {c3['customer_name']}")
for idx, m in enumerate(c3["messages"]):
    sender = (m.get("from") or {}).get("name")
    is_cust = "Minh Thư" not in str(sender)
    role_str = "CUSTOMER" if is_cust else "PAGE"
    txt = (m.get("message") or "").replace("\n", " ")[:60]
    print(f"[{idx+1}] {role_str} ({sender}): {txt}")
