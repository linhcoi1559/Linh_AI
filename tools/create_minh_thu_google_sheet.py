# -*- coding: utf-8 -*-
"""
Script: create_minh_thu_google_sheet.py
Khởi tạo Google Sheet online chính thức trên Google Drive cho danh sách 8 khách hàng
Page Minh Thư đã gửi SĐT/Địa chỉ nhưng chưa gắn tag [Mua hàng].
"""

import sys
import json
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

DATA_FILE = Path("C:/Users/Admin/Desktop/Nova/data/minh_thu_untagged_leads_full.json")

def main():
    if not DATA_FILE.exists():
        print(f"Error: {DATA_FILE} not found")
        sys.exit(1)

    leads = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    print(f"Loaded {len(leads)} leads")

    # Tab 1: Tất cả khách hàng
    headers_tab1 = [
        "STT", "Họ Tên Khách Hàng", "Số Điện Thoại", "Địa Chỉ Giao Hàng", 
        "Sản Phẩm Quan Tâm", "Thẻ Hiện Tại Trên Pancake", "Tình Trạng Thông Tin", 
        "Tin Nhắn Gần Nhất", "Cập Nhật Lúc", "Link Hội Thoại Pancake"
    ]
    rows_tab1 = [headers_tab1]
    for idx, l in enumerate(leads, 1):
        status_info = "Đủ SĐT & Địa chỉ" if (l["has_phone"] and l["has_address"]) else ("Đã có SĐT" if l["has_phone"] else "Đã có Địa chỉ")
        rows_tab1.append([
            idx,
            l["customer_name"],
            l["phone"],
            l["address"],
            l["product"],
            ", ".join(l["current_tags"]),
            status_info,
            l["last_message"],
            (l.get("updated_at") or "")[:19].replace("T", " "),
            l["pancake_url"]
        ])

    # Tab 2: Đủ SĐT & Địa chỉ (Ưu tiên chốt đơn & đóng hàng)
    full_leads = [l for l in leads if l["has_phone"] and l["has_address"]]
    headers_tab2 = [
        "STT", "Họ Tên Khách Hàng", "Số Điện Thoại", "Địa Chỉ Giao Hàng", 
        "Sản Phẩm Quan Tâm", "Thẻ Hiện Tại", "Hành Động Khuyến Nghị", 
        "Tin Nhắn Gần Nhất", "Link Hội Thoại Pancake"
    ]
    rows_tab2 = [headers_tab2]
    for idx, l in enumerate(full_leads, 1):
        action = "Gắn tag [Mua hàng] & Lên đơn đóng hàng ngay"
        if "Không QT" in l["current_tags"]:
            action = "Sửa thẻ Không QT thành [Mua hàng] & kiểm tra lại nhu cầu hủy sách"
        rows_tab2.append([
            idx,
            l["customer_name"],
            l["phone"],
            l["address"],
            l["product"],
            ", ".join(l["current_tags"]),
            action,
            l["last_message"],
            l["pancake_url"]
        ])

    # Tab 3: Có SĐT (Cần xin nốt địa chỉ)
    phone_leads = [l for l in leads if l["has_phone"] and not l["has_address"]]
    headers_tab3 = [
        "STT", "Họ Tên Khách Hàng", "Số Điện Thoại", "Sản Phẩm Quan Tâm", 
        "Thẻ Hiện Tại", "Hành Động Khuyến Nghị", "Tin Nhắn Gần Nhất", "Link Hội Thoại Pancake"
    ]
    rows_tab3 = [headers_tab3]
    for idx, l in enumerate(phone_leads, 1):
        rows_tab3.append([
            idx,
            l["customer_name"],
            l["phone"],
            l["product"],
            ", ".join(l["current_tags"]),
            "Nhắn tin xin địa chỉ cụ thể để giao hàng",
            l["last_message"],
            l["pancake_url"]
        ])

    # Tab 4: Có Địa chỉ (Cần xin nốt SĐT)
    addr_leads = [l for l in leads if not l["has_phone"] and l["has_address"]]
    headers_tab4 = [
        "STT", "Họ Tên Khách Hàng", "Địa Chỉ Giao Hàng", "Sản Phẩm Quan Tâm", 
        "Thẻ Hiện Tại", "Hành Động Khuyến Nghị", "Tin Nhắn Gần Nhất", "Link Hội Thoại Pancake"
    ]
    rows_tab4 = [headers_tab4]
    for idx, l in enumerate(addr_leads, 1):
        rows_tab4.append([
            idx,
            l["customer_name"],
            l["address"],
            l["product"],
            ", ".join(l["current_tags"]),
            "Nhắn tin xin số điện thoại người nhận để bưu điện liên hệ",
            l["last_message"],
            l["pancake_url"]
        ])

    tabs = [
        {"name": "📋 Tất Cả Khách (8)", "rows": rows_tab1},
        {"name": "⭐ Đủ SĐT & Đ/C (3)", "rows": rows_tab2},
        {"name": "📞 Đã Có SĐT (3)", "rows": rows_tab3},
        {"name": "🏠 Đã Có Địa Chỉ (2)", "rows": rows_tab4},
    ]

    title = "DS_KHACH_MINH_THU_DA_GUI_THONG_TIN_CHUA_GAN_TAG_MUA_HANG"
    print(f"Creating Google Spreadsheet: {title}...")
    result = gsm.create_spreadsheet(
        title=title,
        tabs=tabs,
        share_anyone=True,
        share_role="writer"
    )

    print("Result:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    
    # Lưu state vào file để tra cứu
    state_file = Path("C:/Users/Admin/Desktop/Nova/data/minh_thu_google_sheet_created.json")
    state_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved state to {state_file}")

if __name__ == "__main__":
    main()
