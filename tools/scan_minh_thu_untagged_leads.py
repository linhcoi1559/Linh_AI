import sys
import httpx
import re
import asyncio
import json
from pathlib import Path
from datetime import datetime

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import (
    load_us_pages_credentials,
    US_PHONE_REGEX,
    _evaluate_order_completion_status,
    clean_html
)

async def main():
    pages = load_us_pages_credentials()
    mt = next(p for p in pages if "1339921195874511" in p["page_id"])
    pid = mt["page_id"]
    tok = mt["token"]

    limits = httpx.Limits(max_keepalive_connections=20, max_connections=20)
    async with httpx.AsyncClient(limits=limits, timeout=25.0) as client:
        # 1. Fetch all conversations with seen_ids
        seen_ids = set()
        all_convs = []
        last_id = None
        batch = 0
        while True:
            batch += 1
            params = {"page_access_token": tok, "type": "INBOX"}
            if last_id:
                params["last_conversation_id"] = last_id
            r = await client.get(f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations", params=params)
            if r.status_code != 200:
                print(f"Batch {batch} status {r.status_code}: {r.text[:100]}")
                break
            convs = r.json().get("conversations", [])
            if not convs:
                print(f"Batch {batch} got empty convs! Response: {r.text[:200]}")
                break
            new_convs = [c for c in convs if c["id"] not in seen_ids]
            for c in new_convs:
                seen_ids.add(c["id"])
            all_convs.extend(new_convs)
            print(f"Batch {batch}: got {len(convs)}, new={len(new_convs)}, total={len(all_convs)}")
            if len(convs) < 60:
                break
            last_id = convs[-1]["id"]

        print(f"\nTotal unique inbox convs: {len(all_convs)}")

        # 2. Filter untagged conversations
        untagged = []
        tagged_8 = []
        for c in all_convs:
            tags = c.get("tags") or []
            has_tag_8 = any((t.get("id") == 8 if isinstance(t, dict) else t == 8) for t in tags)
            if has_tag_8:
                tagged_8.append(c)
            else:
                untagged.append(c)

        print(f"Already tagged [Mua hàng] (ID 8): {len(tagged_8)}")
        print(f"Untagged convs to scan: {len(untagged)}")

        # 3. Concurrently fetch messages for untagged convs (batching 10 at a time)
        sem = asyncio.Semaphore(8)
        results = []

        async def inspect_conv(c):
            cid = c["id"]
            cname = (c.get("from") or {}).get("name") or "Khách hàng"
            updated_at = c.get("updated_at")
            async with sem:
                m_url = f"https://pages.fm/api/public_api/v1/pages/{pid}/conversations/{cid}/messages"
                try:
                    mr = await client.get(m_url, params={"page_access_token": tok})
                    raw_msgs = mr.json().get("messages", [])
                except Exception as e:
                    return None

            if not raw_msgs:
                return None

            clean_msgs = []
            for m in raw_msgs:
                sender_id = str((m.get("from") or {}).get("id") or "")
                is_page = (sender_id == str(pid))
                txt = clean_html(m.get("original_message") or m.get("message") or "")
                clean_msgs.append({
                    "role": "PAGE_SALE" if is_page else "CUSTOMER",
                    "text": txt,
                    "attachments": m.get("attachments") or []
                })

            status = _evaluate_order_completion_status(clean_msgs)
            phone = status.get("phone_value") or ""
            has_full_addr = bool(status.get("has_full_address"))
            has_partial_addr = bool(status.get("has_partial_address_only"))
            pay_method = status.get("payment_method_value") or ""

            # Check if customer sent phone via regex
            if not phone:
                for m in clean_msgs:
                    if m["role"] == "CUSTOMER":
                        pm = US_PHONE_REGEX.search(m["text"])
                        if pm:
                            phone = pm.group(0).strip()
                            break

            # Address regex detection
            addr_text = ""
            for m in clean_msgs:
                if m["role"] == "CUSTOMER":
                    t = m["text"]
                    low_t = t.lower()
                    # Check keywords
                    has_kw = any(kw in low_t for kw in [
                        "địa chỉ", "dia chi", "đc:", "dc:", "gửi về", "gui ve", "ship về", "ship ve", 
                        "nhận hàng", "giao về", "giao tai", "giao tại"
                    ])
                    # US/Canada/VN address pattern
                    has_us_street = bool(re.search(r"\b\d{1,6}\s+[A-Za-z0-9\s\.\,\-]{2,55}\b(?:st|street|ave|avenue|rd|road|dr|drive|blvd|ln|lane|way|ct|court|pl|place|cir|circle|pkwy|hwy|apt|unit|ste|suite)\b", t, re.I))
                    has_can_zip = bool(re.search(r"\b[A-Za-z]\d[A-Za-z][ -]?\d[A-Za-z]\d\b", t))
                    has_us_zip = bool(re.search(r"\b(?:ca|ny|tx|ga|fl|wa|il|pa|oh|nc|va|mi|nj|az|tn|in|mo|md|wi|co|mn|sc|al|la|ky|or|ok|ct|ut|ia|nv|ar|ms|ks|nm|ne|id|wv|hi|nh|me|ri|mt|de|sd|nd|ak|vt|wy)\s+\d{5}\b", t, re.I))
                    has_vn_addr = bool(re.search(r"\b(?:phường|xã|quận|huyện|tỉnh|thành phố|tp\.?\s*hcm|hà nội|đà nẵng|q\.\d+|p\.\d+)\b", t, re.I))

                    if has_kw or has_us_street or has_can_zip or has_us_zip or has_vn_addr:
                        addr_text = t.strip()
                        break

            # Criteria: Customer sent Phone OR Address
            if phone or has_full_addr or addr_text:
                # Get customer messages summary
                cust_texts = [m["text"] for m in clean_msgs if m["role"] == "CUSTOMER" and m["text"]]
                last_msg = cust_texts[-1] if cust_texts else ""
                
                # Check tags currently on this conversation
                current_tags = [
                    (t.get("text") if isinstance(t, dict) else str(t))
                    for t in (c.get("tags") or [])
                ]

                return {
                    "cid": cid,
                    "pancake_url": f"https://pages.fm/1339921195874511?conversation_id={cid}",
                    "name": cname,
                    "phone": phone,
                    "has_full_address": has_full_addr,
                    "has_partial_address": has_partial_addr,
                    "address_snippet": addr_text or ("Có địa chỉ trong tin nhắn" if has_full_addr else ""),
                    "payment_method": pay_method,
                    "current_tags": current_tags,
                    "last_customer_message": last_msg[:120],
                    "updated_at": updated_at
                }
            return None

        print("Scanning untagged conversations...")
        tasks = [inspect_conv(c) for c in untagged]
        raw_results = await asyncio.gather(*tasks)
        results = [r for r in raw_results if r]

        print(f"\n==========================================")
        print(f"FOUND {len(results)} UNTAGGED LEADS WITH PHONE/ADDRESS!")
        print(f"==========================================")
        for idx, r in enumerate(results, 1):
            print(f"{idx}. {r['name']} | Phone: {r['phone'] or 'Chưa rõ'} | Addr: {r['address_snippet'][:50]} | Tags: {r['current_tags']}")

        # Save to json file
        out_file = Path("C:/Users/Admin/Desktop/Nova/data/minh_thu_untagged_leads.json")
        out_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved to {out_file}")

if __name__ == "__main__":
    asyncio.run(main())
