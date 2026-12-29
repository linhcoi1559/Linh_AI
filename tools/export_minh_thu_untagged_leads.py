import sys
import httpx
import re
import asyncio
import json
import time
from pathlib import Path
from datetime import datetime

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
from pancake_us_chatbot import (
    load_us_pages_credentials,
    US_PHONE_REGEX,
    clean_html
)

PAGE_ID = "1339921195874511"
PAGE_NAME = "Minh Thư Mỹ & Canada - Ấn Phẩm Phật Giáo"
TAG_MUA_HANG_ID = 8

async def fetch_with_retry(client, url, params, max_retries=5, delay=1.5):
    for attempt in range(max_retries):
        try:
            r = await client.get(url, params=params)
            if r.status_code == 200:
                return r.json()
            elif r.status_code == 429:
                wait_time = delay * (attempt + 1) * 1.5
                print(f"[RateLimit 429] Waiting {wait_time:.1f}s before retry...")
                await asyncio.sleep(wait_time)
            else:
                print(f"[HTTP {r.status_code}] {url} -> {r.text[:100]}")
                await asyncio.sleep(delay)
        except Exception as e:
            print(f"[Fetch Exception] {e}")
            await asyncio.sleep(delay)
    return None

def extract_valid_phone(text: str) -> str:
    if not text:
        return ""
    m = US_PHONE_REGEX.search(text)
    if m:
        val = m.group(0).strip()
        # Clean phone
        digits = re.sub(r"\D", "", val)
        if len(digits) >= 9:
            return val
    return ""

def extract_real_address(messages) -> str:
    """Kiểm tra xem khách hàng có thực sự gửi địa chỉ nhà/giao hàng hay không."""
    us_street_pattern = re.compile(
        r"\b\d{1,6}\s+[A-Za-z0-9\s\.\,\-]{2,45}\b(?:st|street|ave|avenue|rd|road|dr|drive|blvd|boulevard|ln|lane|way|ct|court|pl|place|cir|circle|pkwy|parkway|hwy|highway|apt|unit|ste|suite)\b",
        re.I
    )
    can_zip_pattern = re.compile(r"\b[A-Za-z]\d[A-Za-z][ -]?\d[A-Za-z]\d\b")
    us_zip_pattern = re.compile(r"\b(?:ca|ny|tx|ga|fl|wa|il|pa|oh|nc|va|mi|nj|az|tn|in|mo|md|wi|co|mn|sc|al|la|ky|or|ok|ct|ut|ia|nv|ar|ms|ks|nm|ne|id|wv|hi|nh|me|ri|mt|de|sd|nd|ak|vt|wy)\s+\d{5}\b", re.I)
    vn_addr_pattern = re.compile(r"\b\d{1,5}(?:\/\d+)?[A-Za-z]?\s+[\w\s]{2,30}\b(?:phường|xã|quận|huyện|thị xã|tỉnh|thành phố|tp\.?\s*hcm|hà nội|đà nẵng|hải phòng|cần thơ)\b", re.I)
    vn_short_addr = re.compile(r"\b(?:thôn|xã|ấp|phường|quận|huyện)\s+[\w\s]{2,25}\b", re.I)

    for m in messages:
        if m.get("role") != "CUSTOMER":
            continue
        t = (m.get("text") or "").strip()
        if not t:
            continue
        low = t.lower()

        # Bỏ qua các câu không phải địa chỉ
        if any(skip in low for skip in [
            "nhận hàng rồi thanh toán hay", "thanh toán trước mới nhận hàng", 
            "khi nào nhận được", "bao lâu nhận được", "cho tôi hỏi địa chỉ", 
            "shop ở đâu", "cửa hàng ở đâu", "xin giá", "bao nhiêu tiền",
            "chờ thứ bảy", "gặp con chị", "bản thân", "cầu bình an cho gia đình",
            "hồi hướng cho", "tâm an", "chúng sanh"
        ]) and not us_street_pattern.search(t):
            continue

        # Kiểm tra địa chỉ Mỹ / Canada / VN
        if us_street_pattern.search(t):
            return t
        if can_zip_pattern.search(t) and len(t.split()) >= 3:
            return t
        if us_zip_pattern.search(t) and len(t.split()) >= 3:
            return t
        if vn_addr_pattern.search(t):
            return t
        if vn_short_addr.search(t) and len(t.split()) >= 4:
            return t
        if any(kw in low for kw in ["địa chỉ:", "đc:", "dc:", "gửi về:", "gửi đến:"]) and len(t.split()) >= 4:
            return t

    return ""

async def run_scan():
    pages = load_us_pages_credentials()
    mt = next(p for p in pages if PAGE_ID in p["page_id"])
    pid = mt["page_id"]
    tok = mt["token"]

    print(f"Bắt đầu quét toàn bộ hội thoại Page Minh Thư ({pid})...")

    limits = httpx.Limits(max_keepalive_connections=10, max_connections=10)
    async with httpx.AsyncClient(limits=limits, timeout=25.0) as client:
        # 1. Lấy toàn bộ danh sách hội thoại
        all_convs = []
        seen_ids = set()
        last_id = None
        batch = 0

        while True:
            batch += 1
            params = {"page_access_token": tok, "type": "INBOX"}
            if last_id:
                params["last_conversation_id"] = last_id
            
            data = await fetch_with_retry(
                client, 
                f"https://pages.fm/api/public_api/v2/pages/{pid}/conversations", 
                params, 
                delay=1.5
            )
            if not data:
                break
            convs = data.get("conversations", [])
            if not convs:
                break

            new_convs = [c for c in convs if c["id"] not in seen_ids]
            for c in new_convs:
                seen_ids.add(c["id"])
            all_convs.extend(new_convs)
            print(f"Batch {batch}: nhận {len(convs)} convs (mới: {len(new_convs)}, tổng: {len(all_convs)})")

            if len(convs) < 60:
                break
            last_id = convs[-1]["id"]
            await asyncio.sleep(1.0)  # Thư giãn tránh 429

        print(f"\nTổng số hội thoại INBOX thu thập được: {len(all_convs)}")

        # 2. Phân loại theo thẻ Mua hàng (ID 8)
        tagged_mua_hang = []
        untagged_convs = []

        for c in all_convs:
            tags = c.get("tags") or []
            is_mua_hang = any(
                (t.get("id") == TAG_MUA_HANG_ID if isinstance(t, dict) else t == TAG_MUA_HANG_ID)
                for t in tags
            )
            if is_mua_hang:
                tagged_mua_hang.append(c)
            else:
                untagged_convs.append(c)

        print(f"Số hội thoại ĐÃ GẮN thẻ 'Mua hàng' (ID 8): {len(tagged_mua_hang)}")
        print(f"Số hội thoại CHƯA GẮN thẻ 'Mua hàng': {len(untagged_convs)}")

        # 3. Quét tin nhắn chi tiết của các hội thoại CHƯA gắn thẻ
        print("\nBắt đầu quét sâu nội dung tin nhắn để lọc SĐT và Địa chỉ...")
        sem = asyncio.Semaphore(4)
        qualified_leads = []

        async def inspect(c, idx):
            cid = c["id"]
            cname = (c.get("from") or {}).get("name") or "Quý Phật tử"
            updated_at = c.get("updated_at")

            # Check Pancake pre-extracted phones
            recent_phones = c.get("recent_phone_numbers") or []
            pancake_phone = recent_phones[0].get("phone_number") if recent_phones else ""

            async with sem:
                m_url = f"https://pages.fm/api/public_api/v1/pages/{pid}/conversations/{cid}/messages"
                data = await fetch_with_retry(client, m_url, {"page_access_token": tok}, delay=0.8)
                await asyncio.sleep(0.2)

            if not data:
                return None
            raw_msgs = data.get("messages") or []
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

            # 1. Tìm SĐT
            phone = pancake_phone
            if not phone:
                for m in clean_msgs:
                    if m["role"] == "CUSTOMER":
                        p = extract_valid_phone(m["text"])
                        if p:
                            phone = p
                            break

            # 2. Tìm Địa chỉ
            address = extract_real_address(clean_msgs)

            # 3. Thẻ hiện tại
            current_tags = []
            for t in (c.get("tags") or []):
                if isinstance(t, dict):
                    current_tags.append(t.get("text") or str(t.get("id")))
                else:
                    current_tags.append(str(t))

            # Điều kiện lọc: Đã gửi SĐT hoặc Địa chỉ (hoặc cả 2)
            if phone or address:
                # Tóm tắt tin nhắn đặt hàng / nhu cầu
                customer_msgs = [m["text"] for m in clean_msgs if m["role"] == "CUSTOMER" and m["text"]]
                last_msg = customer_msgs[-1] if customer_msgs else ""
                
                # Phân loại sản phẩm quan tâm
                all_text = " ".join(customer_msgs).lower()
                product_type = "Sổ Chép Kinh"
                if any(w in all_text for w in ["trầm", "nụ", "lư xông", "xông"]):
                    product_type = "Trầm Hương / Nụ Xông"
                elif "5 cuốn" in all_text or "combo" in all_text or "5 vo" in all_text or "5 quyen" in all_text:
                    product_type = "Combo 5 Sổ Chép Kinh"

                lead_info = {
                    "cid": cid,
                    "customer_name": cname,
                    "phone": phone or "Chưa có SĐT (Đã có địa chỉ)",
                    "has_phone": bool(phone),
                    "address": address or "Chưa có địa chỉ (Đã có SĐT)",
                    "has_address": bool(address),
                    "product": product_type,
                    "current_tags": current_tags or ["Chưa gắn thẻ"],
                    "pancake_url": f"https://pages.fm/{pid}?conversation_id={cid}",
                    "last_message": last_msg[:120],
                    "updated_at": updated_at
                }
                return lead_info
            return None

        tasks = [inspect(c, i) for i, c in enumerate(untagged_convs)]
        results = await asyncio.gather(*tasks)
        qualified_leads = [r for r in results if r]

        # Sắp xếp theo khách có cả SĐT + Địa chỉ lên đầu, sau đó theo thời gian cập nhật mới nhất
        qualified_leads.sort(
            key=lambda x: (x["has_phone"] and x["has_address"], x["has_phone"], x["updated_at"] or ""),
            reverse=True
        )

        print(f"\n=======================================================")
        print(f"KẾT QUẢ: TÌM THẤY {len(qualified_leads)} KHÁCH HÀNG ĐÃ GỬI SĐT/ĐỊA CHỈ NHƯNG CHƯA GẮN TAG [MUA HÀNG]")
        print(f"=======================================================")
        for idx, l in enumerate(qualified_leads, 1):
            print(f"{idx}. {l['customer_name']} | SĐT: {l['phone']} | Thẻ hiện tại: {l['current_tags']}")
            print(f"   Địa chỉ: {l['address'][:60]}")
            print(f"   Link: {l['pancake_url']}\n")

        # Lưu file JSON
        json_path = Path("C:/Users/Admin/Desktop/Nova/data/minh_thu_untagged_leads_full.json")
        json_path.write_text(json.dumps(qualified_leads, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Đã lưu danh sách vào {json_path}")

        # 4. Xuất file Excel (.xlsx)
        export_excel(qualified_leads)

        # 5. Xuất Web Sheet Online realtime HTML
        export_html_sheet(qualified_leads)

def export_excel(leads):
    import xlsxwriter
    excel_path = Path("C:/Users/Admin/Desktop/Nova/dashboard/DS_KHACH_MINH_THU_CHUA_GAN_TAG.xlsx")
    excel_path.parent.mkdir(parents=True, exist_ok=True)
    
    workbook = xlsxwriter.Workbook(str(excel_path))
    worksheet = workbook.add_worksheet("Khách Chưa Gắn Thẻ")

    # Formats
    header_fmt = workbook.add_format({
        "bold": True,
        "font_name": "Arial",
        "font_size": 11,
        "bg_color": "#1E3A8A",
        "font_color": "#FFFFFF",
        "align": "center",
        "valign": "vcenter",
        "border": 1,
        "text_wrap": True
    })
    cell_center = workbook.add_format({
        "font_name": "Arial",
        "font_size": 10,
        "align": "center",
        "valign": "vcenter",
        "border": 1
    })
    cell_left = workbook.add_format({
        "font_name": "Arial",
        "font_size": 10,
        "align": "left",
        "valign": "vcenter",
        "border": 1,
        "text_wrap": True
    })
    cell_link = workbook.add_format({
        "font_name": "Arial",
        "font_size": 10,
        "font_color": "#0D6EFD",
        "underline": True,
        "align": "center",
        "valign": "vcenter",
        "border": 1
    })
    highlight_fmt = workbook.add_format({
        "font_name": "Arial",
        "font_size": 10,
        "bg_color": "#FEF3C7",
        "align": "left",
        "valign": "vcenter",
        "border": 1,
        "text_wrap": True
    })

    headers = [
        "STT", "Họ Tên Khách Hàng", "Số Điện Thoại", "Địa Chỉ Giao Hàng", 
        "Sản Phẩm Quan Tâm", "Thẻ Hiện Tại Trên Pancake", "Tin Nhắn Gần Nhất", 
        "Cập Nhật Lúc", "Link Hội Thoại Pancake"
    ]
    worksheet.set_row(0, 32)
    for col_idx, h in enumerate(headers):
        worksheet.write(0, col_idx, h, header_fmt)

    worksheet.set_column(0, 0, 6)    # STT
    worksheet.set_column(1, 1, 24)   # Tên
    worksheet.set_column(2, 2, 18)   # SĐT
    worksheet.set_column(3, 3, 42)   # Địa chỉ
    worksheet.set_column(4, 4, 22)   # Sản phẩm
    worksheet.set_column(5, 5, 20)   # Thẻ hiện tại
    worksheet.set_column(6, 6, 35)   # Tin nhắn gần nhất
    worksheet.set_column(7, 7, 18)   # Thời gian
    worksheet.set_column(8, 8, 25)   # Link

    for row_idx, item in enumerate(leads, start=1):
        worksheet.set_row(row_idx, 28)
        is_full = item["has_phone"] and item["has_address"]
        cur_fmt = highlight_fmt if is_full else cell_left

        worksheet.write(row_idx, 0, row_idx, cell_center)
        worksheet.write(row_idx, 1, item["customer_name"], cur_fmt)
        worksheet.write(row_idx, 2, item["phone"], cell_center)
        worksheet.write(row_idx, 3, item["address"], cur_fmt)
        worksheet.write(row_idx, 4, item["product"], cell_center)
        worksheet.write(row_idx, 5, ", ".join(item["current_tags"]), cell_center)
        worksheet.write(row_idx, 6, item["last_message"], cell_left)
        worksheet.write(row_idx, 7, (item["updated_at"] or "")[:19].replace("T", " "), cell_center)
        worksheet.write_url(row_idx, 8, item["pancake_url"], cell_link, string="Mở Chat Pancake")

    workbook.close()
    print(f"Đã xuất file Excel: {excel_path}")

def export_html_sheet(leads):
    html_path = Path("C:/Users/Admin/Desktop/Nova/dashboard/minh-thu-chua-gan-tag.html")
    html_path.parent.mkdir(parents=True, exist_ok=True)

    rows_html = ""
    for idx, l in enumerate(leads, 1):
        is_full = l["has_phone"] and l["has_address"]
        badge_status = '<span class="badge bg-success">Đủ SĐT & Địa chỉ</span>' if is_full else ('<span class="badge bg-primary">Có SĐT</span>' if l["has_phone"] else '<span class="badge bg-warning text-dark">Có Địa chỉ</span>')
        
        tags_badge = " ".join([f'<span class="badge bg-secondary">{t}</span>' for t in l["current_tags"]])
        time_clean = (l["updated_at"] or "")[:19].replace("T", " ")

        rows_html += f"""
        <tr class="{'table-warning-subtle' if is_full else ''}">
            <td class="text-center fw-bold">{idx}</td>
            <td class="fw-bold text-navy">{l['customer_name']}<br>{badge_status}</td>
            <td class="text-center font-monospace fw-bold text-danger">{l['phone']}</td>
            <td>{l['address']}</td>
            <td class="text-center"><span class="badge bg-info text-dark">{l['product']}</span></td>
            <td class="text-center">{tags_badge}</td>
            <td class="small text-muted">{l['last_message']}</td>
            <td class="text-center small">{time_clean}</td>
            <td class="text-center">
                <a href="{l['pancake_url']}" target="_blank" class="btn btn-sm btn-outline-primary">
                    <i class="bi bi-box-arrow-up-right"></i> Mở Pancake
                </a>
            </td>
        </tr>
        """

    total_leads = len(leads)
    full_info_count = sum(1 for l in leads if l["has_phone"] and l["has_address"])
    phone_only_count = sum(1 for l in leads if l["has_phone"] and not l["has_address"])
    addr_only_count = sum(1 for l in leads if not l["has_phone"] and l["has_address"])
    now_str = datetime.now().strftime("%H:%M ngày %d/%m/%Y")

    html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Danh Sách Khách Đã Gửi Thông Tin Chưa Gắn Tag - Page Minh Thư</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/bootstrap-icons.css">
    <style>
        body {{ background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
        .text-navy {{ color: #1e3a8a; }}
        .header-box {{ background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%); color: white; padding: 24px; border-radius: 12px; margin-bottom: 24px; }}
        .kpi-card {{ background: white; border-radius: 10px; padding: 18px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); }}
        .table-responsive {{ background: white; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); padding: 16px; }}
        table th {{ background-color: #1e3a8a !important; color: white !important; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px; }}
        .table-warning-subtle {{ background-color: #fefce8 !important; }}
    </style>
</head>
<body class="p-3 p-md-4">
    <div class="container-fluid">
        <div class="header-box shadow-sm">
            <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center">
                <div>
                    <h3 class="fw-bold mb-1"><i class="bi bi-person-check-fill me-2"></i>DANH SÁCH KHÁCH ĐÃ GỬI THÔNG TIN CHƯA GẮN TAG [MUA HÀNG]</h3>
                    <p class="mb-0 opacity-75">Fanpage: <strong>Minh Thư Mỹ & Canada - Ấn Phẩm Phật Giáo</strong> (ID: 1339921195874511) | Cập nhật lúc {now_str}</p>
                </div>
                <div class="mt-3 mt-md-0">
                    <a href="/static/DS_KHACH_MINH_THU_CHUA_GAN_TAG.xlsx" class="btn btn-light fw-bold text-navy shadow-sm">
                        <i class="bi bi-file-earmark-excel-fill text-success me-1"></i> Tải File Excel (.xlsx)
                    </a>
                </div>
            </div>
        </div>

        <div class="row g-3 mb-4">
            <div class="col-6 col-md-3">
                <div class="kpi-card border-start border-4 border-danger">
                    <div class="text-muted small">TỔNG KHÁCH CHƯA GẮN TAG</div>
                    <div class="fs-2 fw-bold text-danger">{total_leads}</div>
                    <div class="small text-muted">Có thông tin SĐT hoặc Địa chỉ</div>
                </div>
            </div>
            <div class="col-6 col-md-3">
                <div class="kpi-card border-start border-4 border-success">
                    <div class="text-muted small">ĐỦ CẢ SĐT & ĐỊA CHỈ</div>
                    <div class="fs-2 fw-bold text-success">{full_info_count}</div>
                    <div class="small text-muted">Ưu tiên lên đơn & đóng hàng</div>
                </div>
            </div>
            <div class="col-6 col-md-3">
                <div class="kpi-card border-start border-4 border-primary">
                    <div class="text-muted small">ĐÃ CÓ SĐT (THIẾU ĐỊA CHỈ)</div>
                    <div class="fs-2 fw-bold text-primary">{phone_only_count}</div>
                    <div class="small text-muted">Cần xin nốt địa chỉ giao</div>
                </div>
            </div>
            <div class="col-6 col-md-3">
                <div class="kpi-card border-start border-4 border-warning">
                    <div class="text-muted small">ĐÃ CÓ ĐỊA CHỈ (THIẾU SĐT)</div>
                    <div class="fs-2 fw-bold text-warning">{addr_only_count}</div>
                    <div class="small text-muted">Cần xin nốt số điện thoại</div>
                </div>
            </div>
        </div>

        <div class="table-responsive">
            <div class="d-flex justify-content-between align-items-center mb-3">
                <h5 class="fw-bold text-navy mb-0">Bảng Chi Tiết Khách Hàng (Tự động lọc từ Pancake)</h5>
                <input type="text" id="searchInput" class="form-control form-control-sm w-auto" placeholder="Tìm tên, SĐT, địa chỉ..." onkeyup="filterTable()">
            </div>
            <table class="table table-hover align-middle" id="leadsTable">
                <thead>
                    <tr>
                        <th class="text-center" style="width: 50px;">STT</th>
                        <th>Họ Tên Khách</th>
                        <th class="text-center">Số Điện Thoại</th>
                        <th>Địa Chỉ Giao Hàng</th>
                        <th class="text-center">Sản Phẩm</th>
                        <th class="text-center">Thẻ Pancake Hiện Tại</th>
                        <th>Tin Nhắn Gần Nhất</th>
                        <th class="text-center">Cập Nhật</th>
                        <th class="text-center" style="width: 140px;">Thao Tác</th>
                    </tr>
                </thead>
                <tbody>
                    {rows_html}
                </tbody>
            </table>
        </div>
    </div>

    <script>
        function filterTable() {{
            let input = document.getElementById("searchInput");
            let filter = input.value.toLowerCase();
            let table = document.getElementById("leadsTable");
            let tr = table.getElementsByTagName("tr");

            for (let i = 1; i < tr.length; i++) {{
                let text = tr[i].textContent || tr[i].innerText;
                if (text.toLowerCase().indexOf(filter) > -1) {{
                    tr[i].style.display = "";
                }} else {{
                    tr[i].style.display = "none";
                }}
            }}
        }}
    </script>
</body>
</html>
"""
    html_path.write_text(html_content, encoding="utf-8")
    print(f"Đã xuất Web Sheet Online: {html_path}")
    print(f"Link xem trực tiếp online: http://127.0.0.1:7788")

if __name__ == "__main__":
    asyncio.run(run_scan())
