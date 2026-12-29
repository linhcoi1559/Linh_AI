import json
from pathlib import Path

p = Path("C:/Users/Admin/Desktop/Nova/server/evnhanoi_news_radar_queue.json")
if p.exists():
    items = json.loads(p.read_text(encoding="utf-8"))
    print(f"Queue count: {len(items)}")
    for i, it in enumerate(items[-3:]):
        print(f"\n--- Item {i+1} ---")
        print(f"Title: {it.get('title')}")
        print(f"Pillar: {it.get('pillar_key')}")
        print(f"Card Path: {it.get('card_path')}")
        print(f"Caption:\n{it.get('draft_caption')}\n")
