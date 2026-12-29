"""
Module: sheet_orders_manager.py
Quản lý và tự động cập nhật danh sách đơn hàng đã cọc chiến dịch 20/10 - Linh Florist:
1. Lưu trữ dữ liệu chuẩn: system/memory/confirmed_orders_20_10.json
2. Tự động xuất file Excel (.xlsx): dashboard/DS_DON_DA_COC_20_10_LINH_FLORIST.xlsx
3. Tự động xuất trang Web Sheet realtime: dashboard/don-coc-20-10.html (live tại http://127.0.0.1:7788)
4. Hook tự động quét và đồng bộ từ Fanpage Messenger khi có bill cọc mới hoặc khi khách bổ sung địa chỉ / SĐT / thiệp.
"""

import os
import json
import re
import time
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set
import xlsxwriter

ROOT_DIR = Path(__file__).resolve().parent.parent
MEMORY_DIR = ROOT_DIR / "system" / "memory"
DASHBOARD_DIR = ROOT_DIR / "dashboard"
CONFIRMED_ORDERS_FILE = MEMORY_DIR / "confirmed_orders_20_10.json"
XLSX_REPORT_FILE = DASHBOARD_DIR / "DS_DON_DA_COC_20_10_LINH_FLORIST.xlsx"
HTML_REPORT_FILE = DASHBOARD_DIR / "don-coc-20-10.html"
SEEDING_PAGES_FILE = ROOT_DIR / "server" / "fb_seeding_pages.json"

PAGE_ID = "947304588470503"
SHOP_PHONES: Set[str] = {"0917000836", "0929186866", "917000836", "0834682988", "84917000836", "84929186866"}

_last_daemon_sync_time: float = 0.0


def load_confirmed_orders() -> List[Dict[str, Any]]:
    """Tải danh sách đơn hàng đã cọc từ bộ nhớ."""
    if not CONFIRMED_ORDERS_FILE.is_file():
        return []
    try:
        return json.loads(CONFIRMED_ORDERS_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[sheet_orders] Lỗi đọc confirmed_orders_20_10.json: {e}")
        return []


def save_confirmed_orders(orders: List[Dict[str, Any]]) -> None:
    """Lưu danh sách đơn hàng đã cọc."""
    try:
        CONFIRMED_ORDERS_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONFIRMED_ORDERS_FILE.write_text(
            json.dumps(orders, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception as e:
        print(f"[sheet_orders] Lỗi lưu confirmed_orders_20_10.json: {e}")


def generate_excel_report(orders: List[Dict[str, Any]], output_path: Optional[Path] = None) -> Path:
    """Tạo file Excel tổng hợp các đơn đã cọc."""
    target_path = output_path or XLSX_REPORT_FILE
    target_path.parent.mkdir(parents=True, exist_ok=True)

    wb = xlsxwriter.Workbook(str(target_path))
    ws = wb.add_worksheet("Đơn Cọc 20-10")

    title_fmt = wb.add_format({
        'bold': True, 'font_size': 16, 'font_name': 'Segoe UI',
        'font_color': '#FFFFFF', 'bg_color': '#0B4626',
        'align': 'center', 'valign': 'vcenter'
    })
    header_fmt = wb.add_format({
        'bold': True, 'font_size': 11, 'font_name': 'Segoe UI',
        'font_color': '#FFFFFF', 'bg_color': '#1B5E20',
        'align': 'center', 'valign': 'vcenter', 'border': 1, 'text_wrap': True
    })
    cell_fmt = wb.add_format({
        'font_size': 10, 'font_name': 'Segoe UI',
        'valign': 'top', 'border': 1, 'text_wrap': True
    })
    center_fmt = wb.add_format({
        'font_size': 10, 'font_name': 'Segoe UI',
        'align': 'center', 'valign': 'top', 'border': 1
    })
    currency_fmt = wb.add_format({
        'font_size': 10, 'font_name': 'Segoe UI',
        'align': 'right', 'valign': 'top', 'border': 1,
        'num_format': '#,##0 "đ"'
    })
    thiep_fmt = wb.add_format({
        'font_size': 9, 'font_name': 'Segoe UI', 'italic': True,
        'font_color': '#9C27B0', 'valign': 'top', 'border': 1, 'text_wrap': True
    })
    warn_fmt = wb.add_format({
        'font_size': 10, 'font_name': 'Segoe UI', 'bold': True,
        'font_color': '#C62828', 'bg_color': '#FFEBEE',
        'valign': 'top', 'border': 1, 'text_wrap': True
    })
    shipping_fmt = wb.add_format({
        'font_size': 10, 'font_name': 'Segoe UI', 'bold': True,
        'font_color': '#92400E', 'bg_color': '#FEF3C7',
        'valign': 'top', 'border': 1, 'text_wrap': True
    })
    fb_link_fmt = wb.add_format({
        'font_size': 10, 'font_name': 'Segoe UI', 'bold': True,
        'font_color': '#1877F2', 'underline': True,
        'valign': 'top', 'border': 1, 'text_wrap': True
    })

    # Header title
    ws.merge_range('A1:L1', 'BÁO CÁO TỔNG HỢP ĐƠN HÀNG ĐÃ CỌC - FANPAGE LINH FLORIST (20/10/2026)', title_fmt)
    ws.set_row(0, 35)

    headers = [
        "STT", "Tên Facebook", "Người Nhận", "Số Điện Thoại",
        "Địa Chỉ Giao Hàng", "Khung Giờ Giao", "Mẫu Hoa Đặt",
        "Tổng Tiền", "Đã Cọc", "Còn Thu", "Lời Nhắn Viết Thiệp", "Ghi Chú Điều Phối"
    ]
    for col, h in enumerate(headers):
        ws.write(1, col, h, header_fmt)
    ws.set_row(1, 28)

    for idx, o in enumerate(orders, 1):
        row_idx = idx + 1
        ws.write(row_idx, 0, idx, center_fmt)
        cust_name = o.get("ten_fb", "")
        if cust_name:
            search_fb_url = f"https://www.facebook.com/search/people/?q={urllib.parse.quote(cust_name)}"
            ws.write_url(row_idx, 1, search_fb_url, fb_link_fmt, string=cust_name)
        else:
            ws.write(row_idx, 1, cust_name, cell_fmt)
        ws.write(row_idx, 2, o.get("nguoi_nhan", ""), cell_fmt)
        ws.write(row_idx, 3, o.get("sdt", ""), center_fmt)
        ws.write(row_idx, 4, o.get("dia_chi", ""), cell_fmt)
        ws.write(row_idx, 5, o.get("khung_gio", ""), center_fmt)
        ws.write(row_idx, 6, o.get("mau_hoa", ""), cell_fmt)
        ws.write(row_idx, 7, o.get("gia_tien", 0), currency_fmt)
        ws.write(row_idx, 8, o.get("da_coc", 0), currency_fmt)
        ws.write(row_idx, 9, o.get("con_lai", 0), currency_fmt)
        ws.write(row_idx, 10, o.get("thiep", ""), thiep_fmt)
        note = o.get("ghi_chu", "")
        if "hoàn" in note.lower() or "hoan" in note.lower():
            ws.write(row_idx, 11, note, warn_fmt)
        elif "đã ship" in note.lower() or "đang giao" in note.lower() or o.get("trang_thai") == "shipping":
            ws.write(row_idx, 11, note, shipping_fmt)
        else:
            ws.write(row_idx, 11, note, cell_fmt)
        ws.set_row(row_idx, 45)

    # Căn chỉnh độ rộng cột
    col_widths = [6, 18, 16, 15, 38, 22, 22, 13, 13, 13, 45, 32]
    for col, w in enumerate(col_widths):
        ws.set_column(col, col, w)

    wb.close()
    return target_path


def generate_html_report(orders: List[Dict[str, Any]], output_path: Optional[Path] = None) -> Path:
    """Tạo dashboard HTML tương tác responsive trực tiếp."""
    target_path = output_path or HTML_REPORT_FILE
    target_path.parent.mkdir(parents=True, exist_ok=True)

    # Thống kê nhanh
    total_orders = len(orders)
    morning_orders = [o for o in orders if o.get("ca_giao") == "morning"]
    afternoon_orders = [o for o in orders if o.get("ca_giao") in ("afternoon", "night")]
    special_orders = [o for o in orders if o.get("ca_giao") == "special"]

    total_deposit = sum(o.get("da_coc", 0) for o in orders if o.get("da_coc", 0) > 0 and o.get("ca_giao") != "special")
    total_remain = sum(o.get("con_lai", 0) for o in orders if o.get("con_lai", 0) > 0 and o.get("ca_giao") != "special")
    refund_count = len([o for o in orders if "hoàn" in o.get("ghi_chu", "").lower()])

    now_str = datetime.now().strftime("%H:%M ngày %d/%m/%Y")

    rows_html = []
    for idx, o in enumerate(orders, 1):
        ca = o.get("ca_giao", "morning")
        is_refund = "hoàn" in o.get("ghi_chu", "").lower() or o.get("con_lai", 0) < 0
        tr_class = ' class="refund-row"' if is_refund else ""

        # Badge ca
        if ca == "morning":
            badge_ca = f'<span class="badge badge-morning">⏰ {o.get("khung_gio", "")}</span>'
        elif ca == "afternoon":
            badge_ca = f'<span class="badge badge-afternoon">☀️ {o.get("khung_gio", "")}</span>'
        elif ca == "night":
            badge_ca = f'<span class="badge badge-night">🌙 {o.get("khung_gio", "")}</span>'
        else:
            badge_ca = f'<span class="badge badge-special">📌 {o.get("khung_gio", "")}</span>'

        # SĐT
        sdt = o.get("sdt", "")
        if sdt and re.search(r"\d{8,}", sdt):
            clean_sdt = re.sub(r"[^\d]", "", sdt)
            phone_td = f'<a href="tel:{clean_sdt}" class="phone-btn">📞 {sdt}</a>'
        else:
            phone_td = f'<span class="cust-sub">{sdt or "Chờ gửi SĐT"}</span>'

        # Địa chỉ
        addr = o.get("dia_chi", "")
        clean_addr = addr.replace("'", "\\'").replace('"', '&quot;')
        addr_td = f'''
          <div class="address-text">{addr}</div>
          <button class="copy-btn" onclick="copyText('{clean_addr}')">📋 Copy địa chỉ</button>
        '''

        # Tiền
        if is_refund:
            money_td = f'''
              <div style="font-weight: 700; color: #DC2626;">HOÀN {abs(o.get("con_lai", 100000)):,} đ</div>
              <div class="cust-sub">Cọc thừa chưa trừ</div>
            '''
        else:
            gia = o.get("gia_tien", 0)
            coc = o.get("da_coc", 0)
            con = o.get("con_lai", 0)
            money_td = f'''
              <div style="font-weight: 700; color: #0F5132;">{gia:,} đ</div>
              <span class="badge badge-deposit">Đã cọc {coc//1000}k</span>
              <div class="cust-sub">Còn: {con//1000}k + ship</div>
            '''

        # Thiệp
        thiep = o.get("thiep", "")
        if thiep and thiep.lower() not in ("không", "khong", "chưa có", "không yêu cầu"):
            clean_thiep = thiep.replace("'", "\\'").replace('"', '&quot;').replace("\n", " ")
            thiep_td = f'''
              <div class="card-quote">"{thiep}"</div>
              <button class="copy-btn" onclick="copyText('{clean_thiep}')">📋 Copy thiệp</button>
            '''
        else:
            thiep_td = f'<span class="cust-sub">{thiep or "Không"}</span>'

        # Ghi chú
        note = o.get("ghi_chu", "")
        if is_refund:
            note_td = f'''
              <div style="font-size: 12px; color: #991B1B; font-weight: 600;">
                {note}
              </div>
              <button class="copy-btn" onclick="copyText('0021000440481')">📋 Copy STK</button>
            '''
        else:
            note_td = f'<span class="note-text">{note}</span>'

        # Trạng thái giao
        status_tag = ""
        trang_thai = o.get("trang_thai", "")
        if trang_thai == "shipping" or "đã ship" in note.lower() or "đang giao" in note.lower():
            status_tag = '<div style="margin-top: 5px;"><span class="badge badge-shipping">🚚 ĐÃ SHIP - CHỜ THU TIỀN</span></div>'
        elif trang_thai == "delivered" or "đã giao" in note.lower():
            status_tag = '<div style="margin-top: 5px;"><span class="badge badge-delivered">✅ ĐÃ GIAO XONG</span></div>'

        # Tên FB, Link Profile & Link Hộp thoại
        cust_name = o.get("ten_fb", "")
        clean_name_esc = cust_name.replace("'", "\\'").replace('"', '&quot;')
        search_fb_url = f"https://www.facebook.com/search/people/?q={urllib.parse.quote(cust_name)}"
        
        raw_fb_link = o.get("fb_link") or ""
        thread_id = ""
        if "/inbox/" in raw_fb_link:
            try:
                thread_id = raw_fb_link.split("/inbox/")[1].split("/")[0]
            except Exception:
                pass
        
        mbs_url = f"https://business.facebook.com/latest/inbox/all?asset_id={PAGE_ID}&selected_item_id={thread_id}" if thread_id else raw_fb_link

        buttons_html = f'''
          <div class="cust-actions">
            <a href="{search_fb_url}" target="_blank" class="fb-link-btn" title="Mở trang cá nhân Facebook của khách trên App/Web">👤 Profile FB ↗</a>
            {f'<a href="{mbs_url}" target="_blank" class="fb-inbox-btn" title="Mở hộp thoại chat Meta Business Suite (Mở trên PC hoặc app Business Suite)">💬 Inbox Page ↗</a>' if mbs_url else ""}
            <button class="copy-btn-mini" onclick="copyText(\'{clean_name_esc}\')" title="Sao chép tên khách để tìm kiếm">📋</button>
          </div>
        '''

        cust_html = f'''
          <div><a href="{search_fb_url}" target="_blank" class="cust-name-link" title="Bấm để mở trang cá nhân Facebook">{cust_name} ↗</a></div>
          {buttons_html}
        '''

        row = f'''
            <tr data-type="{ca}"{tr_class}>
              <td><strong>#{idx}</strong></td>
              <td>
                {cust_html}
                <div class="cust-sub">Người nhận: {o.get("nguoi_nhan", o.get("ten_fb", ""))}</div>
                {status_tag}
              </td>
              <td>{phone_td}</td>
              <td>{addr_td}</td>
              <td>{badge_ca}</td>
              <td><strong>{o.get("mau_hoa", "")}</strong></td>
              <td>{money_td}</td>
              <td>{thiep_td}</td>
              <td>{note_td}</td>
            </tr>
        '''
        rows_html.append(row)

    table_rows_str = "\n".join(rows_html)

    html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Báo Cáo Tổng Hợp Đơn Đã Cọc 20/10 - Linh Florist</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>
    :root {{
      --primary: #0F5132;
      --primary-light: #E8F5E9;
      --primary-dark: #0A3622;
      --accent: #D81B60;
      --accent-light: #FCE4EC;
      --bg: #F8FAFC;
      --card-bg: #FFFFFF;
      --text: #0F172A;
      --text-muted: #64748B;
      --border: #E2E8F0;
      --warning: #F59E0B;
      --warning-light: #FEF3C7;
      --danger: #EF4444;
      --danger-light: #FEE2E2;
      --success: #10B981;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Plus Jakarta Sans', -apple-system, sans-serif; }}
    body {{ background-color: var(--bg); color: var(--text); padding: 16px; min-height: 100vh; }}
    .container {{ max-width: 1440px; margin: 0 auto; }}
    
    /* Header */
    .header {{ background: linear-gradient(135deg, var(--primary) 0%, #15803D 100%); color: white; padding: 24px 28px; border-radius: 16px; margin-bottom: 20px; box-shadow: 0 10px 25px -5px rgba(15, 81, 50, 0.2); display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 16px; }}
    .header h1 {{ font-size: 22px; font-weight: 800; letter-spacing: -0.5px; }}
    .header p {{ opacity: 0.9; font-size: 13px; margin-top: 4px; }}
    .header-actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .btn {{ display: inline-flex; align-items: center; gap: 6px; padding: 9px 16px; border-radius: 10px; font-size: 13px; font-weight: 600; text-decoration: none; cursor: pointer; transition: all 0.2s ease; border: none; }}
    .btn-white {{ background: white; color: var(--primary); }}
    .btn-white:hover {{ background: #F1F5F9; transform: translateY(-1px); }}
    .btn-outline {{ background: rgba(255,255,255,0.15); color: white; border: 1px solid rgba(255,255,255,0.3); }}
    .btn-outline:hover {{ background: rgba(255,255,255,0.25); }}
    
    /* KPI Cards */
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; margin-bottom: 20px; }}
    .kpi-card {{ background: var(--card-bg); padding: 16px 20px; border-radius: 14px; border: 1px solid var(--border); box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
    .kpi-label {{ font-size: 12px; font-weight: 600; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; }}
    .kpi-value {{ font-size: 24px; font-weight: 800; margin-top: 6px; color: var(--primary); }}
    .kpi-card.warn .kpi-value {{ color: var(--danger); }}
    .kpi-sub {{ font-size: 12px; color: var(--text-muted); margin-top: 4px; }}

    /* Controls */
    .controls-card {{ background: var(--card-bg); padding: 16px; border-radius: 14px; border: 1px solid var(--border); margin-bottom: 20px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px; }}
    .search-box {{ position: relative; flex: 1; min-width: 260px; }}
    .search-box input {{ width: 100%; padding: 10px 14px 10px 38px; border-radius: 10px; border: 1px solid var(--border); font-size: 13px; outline: none; transition: border-color 0.2s; }}
    .search-box input:focus {{ border-color: var(--primary); box-shadow: 0 0 0 3px rgba(15, 81, 50, 0.1); }}
    .search-icon {{ position: absolute; left: 12px; top: 50%; transform: translateY(-50%); font-size: 14px; color: var(--text-muted); }}
    .tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .tab {{ padding: 8px 14px; border-radius: 8px; font-size: 12px; font-weight: 600; background: #F1F5F9; color: var(--text-muted); cursor: pointer; border: 1px solid transparent; transition: all 0.15s; }}
    .tab.active {{ background: var(--primary); color: white; }}

    /* Table Container */
    .table-card {{ background: var(--card-bg); border-radius: 14px; border: 1px solid var(--border); box-shadow: 0 1px 3px rgba(0,0,0,0.05); overflow: hidden; }}
    .table-responsive {{ overflow-x: auto; width: 100%; }}
    table {{ width: 100%; border-collapse: collapse; text-align: left; font-size: 13px; }}
    thead th {{ background: #F8FAFC; color: #475569; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.5px; padding: 14px 16px; border-bottom: 2px solid var(--border); white-space: nowrap; }}
    tbody td {{ padding: 14px 16px; border-bottom: 1px solid var(--border); vertical-align: top; }}
    tbody tr:hover {{ background-color: #F8FAFC; }}
    tbody tr.refund-row {{ background-color: #FFF5F5; }}

    /* Badges & Tags */
    .badge {{ display: inline-flex; align-items: center; gap: 4px; padding: 4px 8px; border-radius: 6px; font-size: 11px; font-weight: 700; white-space: nowrap; }}
    .badge-morning {{ background: #E0F2FE; color: #0284C7; }}
    .badge-afternoon {{ background: #FEF3C7; color: #D97706; }}
    .badge-night {{ background: #F3E8FF; color: #7E22CE; }}
    .badge-special {{ background: #EDE9FE; color: #6D28D9; }}
    .badge-deposit {{ background: #DCFCE7; color: #15803D; }}
    .badge-refund {{ background: #FEE2E2; color: #DC2626; }}
    .badge-pending {{ background: #FEF3C7; color: #B45309; }}
    .badge-shipping {{ background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; font-weight: 800; }}
    .badge-delivered {{ background: #DCFCE7; color: #166534; font-weight: 800; }}

    /* Custom cells */
    .cust-name {{ font-weight: 700; color: #0F172A; font-size: 14px; }}
    .cust-name-link {{ font-weight: 700; color: #1877F2; text-decoration: none; font-size: 14px; display: inline-flex; align-items: center; gap: 4px; }}
    .cust-name-link:hover {{ text-decoration: underline; color: #0C5DC7; }}
    .cust-actions {{ display: flex; flex-wrap: wrap; gap: 4px; margin-top: 5px; align-items: center; }}
    .fb-link-btn {{ display: inline-flex; align-items: center; gap: 3px; background: #E7F3FF; color: #1877F2; border-radius: 6px; padding: 3px 7px; font-size: 11px; font-weight: 700; text-decoration: none; border: 1px solid #C7E0FA; transition: all 0.15s; }}
    .fb-link-btn:hover {{ background: #1877F2; color: #FFFFFF; border-color: #1877F2; }}
    .fb-inbox-btn {{ display: inline-flex; align-items: center; gap: 3px; background: #F3E8FF; color: #7E22CE; border-radius: 6px; padding: 3px 7px; font-size: 11px; font-weight: 700; text-decoration: none; border: 1px solid #E9D5FF; transition: all 0.15s; }}
    .fb-inbox-btn:hover {{ background: #7E22CE; color: #FFFFFF; border-color: #7E22CE; }}
    .copy-btn-mini {{ background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 5px; cursor: pointer; color: #475569; font-size: 11px; padding: 2px 6px; font-weight: 600; }}
    .copy-btn-mini:hover {{ background: #E2E8F0; color: #0F172A; }}
    .cust-sub {{ font-size: 12px; color: var(--text-muted); margin-top: 2px; }}
    .phone-btn {{ display: inline-flex; align-items: center; gap: 4px; color: var(--primary); text-decoration: none; font-weight: 700; background: var(--primary-light); padding: 4px 8px; border-radius: 6px; font-size: 12px; }}
    .phone-btn:hover {{ background: #D1E7DD; }}
    .address-text {{ font-size: 12px; line-height: 1.4; color: #334155; }}
    .copy-btn {{ background: none; border: none; cursor: pointer; color: var(--text-muted); font-size: 12px; padding: 2px 4px; }}
    .copy-btn:hover {{ color: var(--primary); }}
    .card-quote {{ background: #FAF5FF; border-left: 3px solid #A855F7; padding: 8px 12px; border-radius: 4px; font-size: 12px; color: #4A1D96; font-style: italic; line-height: 1.45; max-width: 320px; }}
    .note-text {{ font-size: 12px; color: #475569; }}

    /* Footer */
    .footer {{ text-align: center; font-size: 12px; color: var(--text-muted); margin-top: 24px; padding-bottom: 20px; }}
    
    @media (max-width: 768px) {{
      .header {{ padding: 18px; }}
      .header h1 {{ font-size: 18px; }}
      body {{ padding: 10px; }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <!-- Header -->
    <div class="header">
      <div>
        <h1>💐 LINH FLORIST - BẢNG ĐIỀU PHỐI ĐƠN HÀNG ĐÃ CỌC 20/10</h1>
        <p>Hệ thống tự động đồng bộ thời gian thực từ Fanpage Messenger • Cập nhật lúc {now_str}</p>
      </div>
      <div class="header-actions">
        <a href="/static/DS_DON_DA_COC_20_10_LINH_FLORIST.xlsx" class="btn btn-white" download>📥 Tải File Excel (.xlsx)</a>
        <a href="https://docs.google.com/spreadsheets/d/1h-uBBRwM_C-E1uuCaqAhYXNV2oz4nRJwV2kDUwyzJmE/edit" target="_blank" class="btn btn-outline">📊 Mở Google Sheet Tiệm</a>
      </div>
    </div>

    <!-- KPI Cards -->
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Tổng Đơn Đã Cọc</div>
        <div class="kpi-value">{total_orders}</div>
        <div class="kpi-sub">Bao gồm {total_orders - refund_count} đơn hoa + {refund_count} hoàn cọc</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Đơn Giao Sáng (08h - 11h)</div>
        <div class="kpi-value">{len(morning_orders)}</div>
        <div class="kpi-sub">Ưu tiên shipper ca 1</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Đơn Chiều & Tối (Sau 14h)</div>
        <div class="kpi-value">{len(afternoon_orders)}</div>
        <div class="kpi-sub">Giao trong ngày / tối</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Tiền Cọc Đã Thu</div>
        <div class="kpi-value">{total_deposit:,} đ</div>
        <div class="kpi-sub">Tài khoản VIB 917000836</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Tiền Còn Phải Thu</div>
        <div class="kpi-value">{total_remain:,} đ</div>
        <div class="kpi-sub">Shipper thu khi giao</div>
      </div>
    </div>

    <!-- Controls & Filters -->
    <div class="controls-card">
      <div class="search-box">
        <span class="search-icon">🔍</span>
        <input type="text" id="searchInput" placeholder="Tìm theo tên khách, SĐT, địa chỉ, lời thiệp..." onkeyup="filterTable()">
      </div>
      <div class="tabs">
        <button class="tab active" onclick="setTab('all', this)">Tất cả ({total_orders})</button>
        <button class="tab" onclick="setTab('morning', this)">Ca sáng ({len(morning_orders)})</button>
        <button class="tab" onclick="setTab('afternoon', this)">Chiều & Tối ({len(afternoon_orders)})</button>
        <button class="tab" onclick="setTab('special', this)">Đặc biệt / Hoàn cọc ({len(special_orders)})</button>
      </div>
    </div>

    <!-- Table -->
    <div class="table-card">
      <div class="table-responsive">
        <table id="ordersTable">
          <thead>
            <tr>
              <th style="width: 50px;">STT</th>
              <th style="width: 160px;">Khách Hàng</th>
              <th style="width: 140px;">Số Điện Thoại</th>
              <th style="width: 280px;">Địa Chỉ Giao Hàng</th>
              <th style="width: 150px;">Khung Giờ</th>
              <th style="width: 160px;">Mẫu Hoa Đặt</th>
              <th style="width: 130px;">Tiền & Cọc</th>
              <th style="width: 280px;">Lời Chúc Viết Thiệp</th>
              <th style="width: 200px;">Ghi Chú Điều Phối</th>
            </tr>
          </thead>
          <tbody>
{table_rows_str}
          </tbody>
        </table>
      </div>
    </div>

    <!-- Footer -->
    <div class="footer">
      Linh Florist © 2026 - Hệ thống AI Tự Vận Hành & Điều Phối Đơn Hàng 20/10 • Cập nhật lúc {now_str}
    </div>
  </div>

  <script>
    function filterTable() {{
      const input = document.getElementById("searchInput").value.toLowerCase();
      const rows = document.querySelectorAll("#ordersTable tbody tr");
      rows.forEach(row => {{
        const text = row.innerText.toLowerCase();
        row.style.display = text.includes(input) ? "" : "none";
      }});
    }}

    function setTab(type, btn) {{
      document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
      btn.classList.add("active");
      const rows = document.querySelectorAll("#ordersTable tbody tr");
      rows.forEach(row => {{
        if (type === "all") {{
          row.style.display = "";
        }} else if (type === "afternoon") {{
          row.style.display = (row.dataset.type === "afternoon" || row.dataset.type === "night") ? "" : "none";
        }} else {{
          row.style.display = row.dataset.type === type ? "" : "none";
        }}
      }});
    }}

    function copyText(text) {{
      navigator.clipboard.writeText(text).then(() => {{
        alert("Đã sao chép: " + text);
      }});
    }}
  </script>
</body>
</html>
"""

    target_path.write_text(html_content, encoding="utf-8")
    return target_path


def sync_all_sheet_reports() -> Dict[str, Any]:
    """Đồng bộ toàn bộ file Excel và Web Sheet từ file confirmed_orders_20_10.json."""
    orders = load_confirmed_orders()
    xlsx_path = generate_excel_report(orders)
    html_path = generate_html_report(orders)
    return {
        "ok": True,
        "count": len(orders),
        "xlsx_path": str(xlsx_path),
        "html_path": str(html_path),
        "synced_at": datetime.now().strftime("%H:%M:%S %d/%m/%Y"),
    }


def record_deposit_order_event(
    customer_name: str,
    phone: Optional[str] = None,
    address: Optional[str] = None,
    time_frame: Optional[str] = None,
    flower_model: Optional[str] = None,
    price: int = 429000,
    deposit: int = 100000,
    card_msg: Optional[str] = None,
    note: Optional[str] = None,
    recipient: Optional[str] = None,
    ca_giao: str = "morning",
) -> Dict[str, Any]:
    """Ghi nhận hoặc cập nhật một đơn cọc và tự động render lại toàn bộ sheet."""
    orders = load_confirmed_orders()
    clean_cust = customer_name.strip()

    # Tìm đơn trùng tên hoặc trùng sđt
    existing_idx = -1
    for idx, o in enumerate(orders):
        if o.get("ten_fb", "").strip().lower() == clean_cust.lower():
            existing_idx = idx
            break
        if phone and o.get("sdt") and phone.strip() == o.get("sdt", "").strip():
            existing_idx = idx
            break

    remain = price - deposit
    new_entry = {
        "id": f"ord_{int(time.time())}_{clean_cust[:10]}",
        "ten_fb": clean_cust,
        "nguoi_nhan": recipient or clean_cust,
        "sdt": phone or "",
        "dia_chi": address or "Chờ gửi địa chỉ",
        "khung_gio": time_frame or "Sáng 20/10",
        "ca_giao": ca_giao,
        "mau_hoa": flower_model or "Bó hoa thiết kế",
        "gia_tien": price,
        "da_coc": deposit,
        "con_lai": remain,
        "thiep": card_msg or "Không yêu cầu",
        "ghi_chu": note or "Đã cọc 100k, sẵn sàng điều phối",
        "updated_at": datetime.now().strftime("%H:%M %d/%m/%Y"),
    }

    if existing_idx >= 0:
        # Cập nhật thông tin bổ sung (không làm mất thông tin cũ nếu thông tin mới rỗng)
        cur = orders[existing_idx]
        for k, v in new_entry.items():
            if v and v not in ("Chờ gửi địa chỉ", "Chờ gửi SĐT", "Không yêu cầu"):
                cur[k] = v
            elif not cur.get(k):
                cur[k] = v
        orders[existing_idx] = cur
    else:
        orders.append(new_entry)

    save_confirmed_orders(orders)
    sync_res = sync_all_sheet_reports()
    return sync_res


def extract_order_from_chat(sender_name: str, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Trích xuất chi tiết đơn cọc từ lịch sử tin nhắn của một cuộc trò chuyện."""
    full_text = " ".join((m.get("message") or "") for m in messages)
    
    # 1. Phone extraction
    phones = re.findall(r'(?:(?:\+84|84|0)(?:[\s\.\-]?[0-9]){9}\b)', full_text)
    clean_phones = []
    for p in phones:
        c = re.sub(r"[^\d]", "", p)
        if c.startswith("84"):
            c = "0" + c[2:]
        if c not in SHOP_PHONES and c not in clean_phones:
            clean_phones.append(p.strip())
            
    # 2. Model extraction
    flower_model = "Bó hoa thiết kế"
    price = 429000
    has_ribbon = any(k in full_text.lower() for k in ["có nơ", "co no", "lấy nơ", "thêm nơ", "nơ trắng", "nơ hồng"])
    if "sophia" in full_text.lower():
        flower_model = "Đơn hoa tươi Sophia"
        price = 499000
    elif "trà đỏ" in full_text.lower() or "tra do" in full_text.lower():
        flower_model = "Bó Trà đỏ"
        price = 429000
    elif "trà hồng" in full_text.lower() or "tra hong" in full_text.lower():
        flower_model = "Bó Trà hồng có nơ" if has_ribbon else "Bó Trà hồng"
        price = 409000 if has_ribbon else 389000
    elif "trà mix" in full_text.lower() or "tra mix" in full_text.lower():
        flower_model = "Bó Trà mix"
        price = 429000
    elif "tỉ muội" in full_text.lower() or "ti muoi" in full_text.lower():
        flower_model = "Bó hoa Tỉ Muội"
        price = 429000
    elif "box" in full_text.lower() or "mica" in full_text.lower():
        flower_model = "Box hoa mica quai xách"
        price = 199000
        
    # 3. Time frame & Ca giao
    time_frame = "Sáng 20/10"
    ca_giao = "morning"
    ft_low = full_text.lower()
    if any(k in ft_low for k in ["20h", "20:00", "21h", "tối nay", "buổi tối"]):
        ca_giao = "night"
        time_frame = "20:00 tối 20/10" if "20h" in ft_low else "Tối 20/10"
    elif any(k in ft_low for k in ["18h", "18:00", "17h", "16h", "15h", "14h", "chiều nay"]):
        ca_giao = "afternoon"
        time_frame = "18:00 tối 20/10" if "18h" in ft_low else "Chiều 20/10"
    elif "8h30" in ft_low or "sớm nhất" in ft_low:
        ca_giao = "morning"
        time_frame = "08:30 sáng 20/10 (Sớm nhất)"
    elif "9h" in ft_low or "9:00" in ft_low:
        ca_giao = "morning"
        time_frame = "09:00 sáng 20/10"
    elif "10h30" in ft_low or "10:30" in ft_low:
        ca_giao = "morning"
        time_frame = "10:30 trưa 20/10"
        
    # 4. Card greeting
    card_msg = None
    for m in messages:
        txt = (m.get("message") or "").strip()
        sender = m.get("from", {}).get("name", "")
        if sender != "Linh Florist" and len(txt) > 20:
            if any(k in txt.lower() for k in ["chúc", "yêu", "hạnh phúc", "bình an", "20/10", "20-10", "vợ", "em bé", "mẹ"]):
                card_msg = txt
                break
                
    # 5. Address
    address = None
    for m in messages:
        txt = (m.get("message") or "").strip()
        sender = m.get("from", {}).get("name", "")
        if sender != "Linh Florist":
            txt_low = txt.lower()
            if any(k in txt_low for k in ["ngõ", "ngách", "phố", "đường", "tòa", "chung cư", "kđt", "viện", "geleximco", "vinhomes", "minh khai", "triều khúc", "nhà số", "c52"]):
                if not any(k in txt_low for k in ["chúc em", "chúc mừng", "yêu bé"]):
                    address = txt
                    break
                    
    return {
        "ten_fb": sender_name,
        "sdt": clean_phones[0] if clean_phones else "",
        "other_phones": clean_phones[1:],
        "mau_hoa": flower_model,
        "gia_tien": price,
        "da_coc": 100000,
        "con_lai": price - 100000,
        "khung_gio": time_frame,
        "ca_giao": ca_giao,
        "thiep": card_msg or "Không yêu cầu",
        "dia_chi": address or "Chờ gửi địa chỉ"
    }


def scan_and_sync_from_graph_api(token: Optional[str] = None, page_id: str = PAGE_ID) -> int:
    """Quét các hội thoại mới nhất trên Fanpage qua Graph API và tự động đồng bộ đơn cọc."""
    if not token:
        if SEEDING_PAGES_FILE.is_file():
            try:
                cfg = json.loads(SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
                for p in cfg.get("pages", []):
                    if str(p.get("id")) == str(page_id):
                        token = p.get("token")
                        break
            except Exception:
                pass
    if not token:
        return 0

    url = f"https://graph.facebook.com/v21.0/{page_id}/conversations?fields=id,updated_time,participants,messages.limit(20){{id,message,from,created_time,attachments}}&limit=25&access_token={token}"
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[sheet_orders] Lỗi gọi Graph API scan conversations: {e}")
        return 0

    new_updates_count = 0
    orders = load_confirmed_orders()
    order_map = {o.get("ten_fb", "").strip().lower(): idx for idx, o in enumerate(orders)}

    for c in data.get("data", []):
        parts = [p.get("name") for p in c.get("participants", {}).get("data", []) if p.get("name") != "Linh Florist"]
        cust_name = parts[0] if parts else ""
        if not cust_name:
            continue

        msgs = c.get("messages", {}).get("data", [])
        convo_text = " ".join((m.get("message") or "") for m in msgs).lower()

        # Dấu hiệu đã cọc thực sự (không tính trường hợp shop mới gửi STK mời cọc):
        # 1. Shop đã xác nhận bằng văn bản nhận được cọc / tiền
        shop_confirmed_deposit = any(
            m.get("from", {}).get("name") == "Linh Florist"
            and any(k in (m.get("message") or "").lower() for k in [
                "nhận được cọc", "nhan duoc coc", "đã nhận cọc", "nhận được 100k", "nhận được tiền", "tiệm nhận được cọc"
            ])
            for m in msgs
        )
        # 2. Hoặc khách gửi ảnh đính kèm (bill) kèm xác nhận chuyển tiền
        cust_sent_bill = any(
            m.get("from", {}).get("name") != "Linh Florist"
            and bool(m.get("attachments"))
            and any(k in convo_text for k in ["đã chuyển", "da chuyen", "đã ck", "gửi bill", "gui bill", "chuyển rồi", "chuyen roi", "bill cọc"])
            for m in msgs
        )

        has_deposit_sign = shop_confirmed_deposit or cust_sent_bill

        if has_deposit_sign:
            extracted = extract_order_from_chat(cust_name, msgs)
            clean_cust_low = cust_name.strip().lower()

            # Lấy link hội thoại FB Page Inbox & Chat PSID
            convo_id = c.get("id", "")
            thread_id = convo_id.replace("t_", "") if convo_id else ""
            fb_link = f"https://www.facebook.com/{page_id}/inbox/{thread_id}/?section=messages" if thread_id else None
            cust_parts = [p for p in c.get("participants", {}).get("data", []) if p.get("name") != "Linh Florist"]
            cust_pid = cust_parts[0].get("id") if cust_parts else None
            fb_chat = f"https://m.me/{cust_pid}" if cust_pid else None

            if clean_cust_low in order_map:
                # Đã có trong danh sách -> Cập nhật nếu có thêm SĐT, địa chỉ, thiệp, link FB
                idx = order_map[clean_cust_low]
                existing = orders[idx]
                updated = False
                if not existing.get("fb_link") and fb_link:
                    existing["fb_link"] = fb_link
                    existing["fb_pid"] = cust_pid
                    existing["fb_chat"] = fb_chat
                    updated = True
                if not existing.get("sdt") and extracted.get("sdt"):
                    existing["sdt"] = extracted["sdt"]
                    updated = True
                if (not existing.get("dia_chi") or "chờ" in existing.get("dia_chi", "").lower()) and extracted.get("dia_chi") and "chờ" not in extracted.get("dia_chi", "").lower():
                    existing["dia_chi"] = extracted["dia_chi"]
                    updated = True
                if (not existing.get("thiep") or existing.get("thiep") in ("Không yêu cầu", "Không", "chưa có")) and extracted.get("thiep") and extracted.get("thiep") not in ("Không yêu cầu", "Không"):
                    existing["thiep"] = extracted["thiep"]
                    updated = True
                if updated:
                    existing["updated_at"] = datetime.now().strftime("%H:%M %d/%m/%Y")
                    orders[idx] = existing
                    new_updates_count += 1
            else:
                # Đơn cọc mới toanh -> Thêm vào danh sách!
                entry = {
                    "id": f"ord_{int(time.time())}_{re.sub(r'[^a-zA-Z0-9]', '', cust_name)[:10]}",
                    "ten_fb": cust_name,
                    "nguoi_nhan": cust_name,
                    "sdt": extracted.get("sdt", ""),
                    "dia_chi": extracted.get("dia_chi", "Chờ gửi địa chỉ"),
                    "khung_gio": extracted.get("khung_gio", "Sáng 20/10"),
                    "ca_giao": extracted.get("ca_giao", "morning"),
                    "mau_hoa": extracted.get("mau_hoa", "Bó hoa thiết kế"),
                    "gia_tien": extracted.get("gia_tien", 429000),
                    "da_coc": 100000,
                    "con_lai": extracted.get("gia_tien", 429000) - 100000,
                    "thiep": extracted.get("thiep", "Không yêu cầu"),
                    "ghi_chu": "Đơn cọc mới tự động phát hiện từ Messenger",
                    "fb_link": fb_link,
                    "fb_pid": cust_pid,
                    "fb_chat": fb_chat,
                    "updated_at": datetime.now().strftime("%H:%M %d/%m/%Y"),
                }
                orders.append(entry)
                order_map[clean_cust_low] = len(orders) - 1
                new_updates_count += 1

    if new_updates_count > 0:
        save_confirmed_orders(orders)
        sync_all_sheet_reports()
        print(f"[sheet_orders] Đã tự động cập nhật {new_updates_count} đơn hàng trên Sheet!")

    return new_updates_count


def sync_deposit_sheet_from_daemon(pages: Optional[List[Dict[str, Any]]] = None) -> None:
    """Hàm wrapper cho daemon gọi định kỳ (tiết kiệm tài nguyên, giãn cách 60s)."""
    global _last_daemon_sync_time
    now = time.time()
    if now - _last_daemon_sync_time < 60:
        return
    _last_daemon_sync_time = now

    token = None
    if pages:
        for p in pages:
            if str(p.get("id")) == PAGE_ID:
                token = p.get("token")
                break
    scan_and_sync_from_graph_api(token=token, page_id=PAGE_ID)


if __name__ == "__main__":
    count = scan_and_sync_from_graph_api()
    print("Scanned and updated count:", count)
    sync_res = sync_all_sheet_reports()
    print("Sync status:", sync_res)
