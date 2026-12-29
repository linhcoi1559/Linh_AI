# -*- coding: utf-8 -*-
"""
Đọc & Phân tích toàn bộ 100 hội thoại trên Fanpage:
Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing (ID: 110372860388496)
& Thiết lập Chiến dịch Follow-up cá nhân hóa tư vấn:
[Xây dựng Fanpage + Chạy Ads + Giải pháp Trợ lý AI Agent Tư vấn Khách hàng 24/7 mới ra mắt của Nova + Ưu đãi Khách hàng mới]
"""
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests
import xlsxwriter

ROOT_DIR = Path(__file__).resolve().parent.parent
CONVS_DUMP_FILE = ROOT_DIR / "data" / "clients" / "nguyenhainam_masterdigi" / "all_convs_dump.json"
OUT_JSON_FILE = ROOT_DIR / "data" / "clients" / "nguyenhainam_masterdigi" / "followup_100_customers.json"
OUT_XLSX_FILE = ROOT_DIR / "dashboard" / "NOVA_100_HoiThoai_FollowUp_NguyenHaiNam.xlsx"
PAGE_ID = "110372860388496"
PAGE_NAME = "Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing"
LIVE_GSHEET_WEBAPP = "https://script.google.com/macros/s/AKfycbzhAQyczYClva_YcGRQ6SfZjzI0PyY1BRBE7Ap5JMg8yu9pT6GvMqFZbGRgvWf9h3d_Ag/exec"

SHOP_PHONES = {"0929186866", "0986763534", "0868931691"}
PHONE_RE = re.compile(r"(?:\+84|0)[35789](?:[\s\.\-]?\d){8}\b")


def extract_customer_phone(cust_texts: List[str]) -> str:
    for t in cust_texts:
        for m in PHONE_RE.findall(t or ""):
            digits = re.sub(r"\D", "", m)
            if digits.startswith("84") and len(digits) == 11:
                digits = "0" + digits[2:]
            if digits not in SHOP_PHONES and len(digits) == 10:
                return digits
    return ""


def analyze_conversation(conv: Dict[str, Any], idx: int) -> Dict[str, Any]:
    conv_id = str(conv.get("id") or "")
    conv_num = conv_id.replace("t_", "")
    updated_iso = str(conv.get("updated_time") or "")
    try:
        dt = datetime.fromisoformat(updated_iso.replace("+0000", "+00:00"))
        updated_vn = dt.astimezone().strftime("%d/%m/%Y %H:%M")
        hours_ago = round((datetime.now(timezone.utc) - dt).total_seconds() / 3600, 1)
    except Exception:
        updated_vn = updated_iso
        hours_ago = 999.0

    participants = (conv.get("participants") or {}).get("data", [])
    cust_name = "Anh/Chị"
    cust_psid = ""
    for p in participants:
        if str(p.get("id")) != PAGE_ID:
            cust_name = str(p.get("name") or "Anh/Chị").strip()
            cust_psid = str(p.get("id") or "").strip()
            break

    messages = (conv.get("messages") or {}).get("data", [])
    cust_msgs: List[str] = []
    all_msgs_formatted: List[str] = []
    for m in reversed(messages):
        txt = str(m.get("message") or "").strip()
        if not txt:
            continue
        f_id = str((m.get("from") or {}).get("id") or "")
        role = "Page" if f_id == PAGE_ID else "Khách"
        all_msgs_formatted.append(f"[{role}] {txt}")
        if f_id != PAGE_ID:
            cust_msgs.append(txt)

    cust_joined = " | ".join(cust_msgs)
    full_joined = " \n ".join(all_msgs_formatted)
    low_cust = cust_joined.lower()
    low_full = full_joined.lower()

    phone = extract_customer_phone(cust_msgs)

    # Phân loại nhóm nhu cầu trước đây của khách
    if any(k in low_cust for k in ("thuê tk", "tkqc", "tài khoản", "agency", "xuất hoá đơn", "xuất hóa đơn", "ngân sách", "200tr", "300tr", "500tr", "100tr", "phí thuê")):
        prev_group = "1. Hỏi Thuê TKQC / Ngân sách lớn"
    elif any(k in low_cust for k in ("chạy qc", "quảng cáo", "ads", "triển khai trọn gói")):
        prev_group = "2. Hỏi Dịch vụ Chạy Quảng Cáo"
    elif any(k in low_cust for k in ("video", "vi deo", "clip", "youtube ai", "ugc", "phim ngắn")):
        prev_group = "3. Hỏi Làm Video AI / Xây Kênh"
    elif any(k in low_cust for k in ("khóa học", "khoá học", "workshop", "học online", "học cách làm")) or "workshop" in low_full:
        prev_group = "4. Quan tâm Khóa học / Workshop AI"
    else:
        prev_group = "5. Bấm Quảng cáo / Xin Tư vấn chung"

    # Nhận diện ngành hàng & ngân sách cụ thể khách đã chia sẻ
    detail_note = ""
    if "500tr" in low_cust or "1 tỉ" in low_cust:
        detail_note = "Phòng khám vật lý trị liệu (Ngân sách 500tr - 1 tỷ/tháng)"
    elif "300tr" in low_cust and "tài chính" in low_cust:
        detail_note = "Mảng Tài chính (Ngân sách ~300tr/tháng)"
    elif "200m" in low_cust and "giáo dục" in low_cust:
        detail_note = "Ngành Giáo dục (Ngân sách ~200tr/tháng)"
    elif "sim số đẹp" in low_cust or "200tr" in low_cust:
        detail_note = "Sim số đẹp (Ngân sách ~200tr/tháng)"
    elif "máy cạo râu" in low_cust or "100tr" in low_cust:
        detail_note = "SP Máy cạo râu (Ngân sách 60 - 100tr/tháng)"
    elif "thẩm mỹ" in low_cust or "phẫu" in low_cust:
        detail_note = "Bệnh viện Thẩm mỹ / Phẫu thuật"
    elif "vinfast" in low_cust or "ô tô" in low_cust:
        detail_note = "Kinh doanh Ô tô điện VinFast (Cần xuất HĐ doanh nghiệp)"
    elif "phòng khám" in low_cust:
        detail_note = "Dịch vụ Phòng khám"
    elif "salon tóc" in low_cust:
        detail_note = "Salon tóc nữ mới khai trương"
    elif "bds" in low_cust or "bất động sản" in low_cust:
        detail_note = "Ngành Bất động sản"
    elif "ngân hàng" in low_cust:
        detail_note = "Mảng Ngân hàng"
    elif "ngành điện" in low_cust:
        detail_note = "Ngành Điện (Truyền thông Video AI)"
    elif "vi deo thứ 2" in low_cust:
        detail_note = "Khách cũ đã làm Video 1, hỏi giá làm Video thứ 2"
    elif "tiktok" in low_cust:
        detail_note = "Cần thuê TK Agency TikTok"
    elif "google ads" in low_cust:
        detail_note = "Cần thuê TK Google Ads"
    elif "youtube ai" in low_cust:
        detail_note = "Xây kênh YouTube bằng AI"
    elif "phim ngắn" in low_cust:
        detail_note = "Sản xuất Video AI phim ngắn"
    elif "ugc" in low_cust:
        detail_note = "Làm Video UGC bằng AI"
    else:
        detail_note = "Kinh doanh Online / SME"

    # Tạo lời chào cá nhân hóa
    short_name = cust_name if cust_name and "Người dùng" not in cust_name else "anh/chị"

    # Soạn tin nhắn Follow-up cá nhân hóa kết hợp giới thiệu:
    # (1) Dịch vụ Xây Page + (2) Chạy Ads chuyển đổi + (3) Giải pháp Trợ lý AI Agent Tư vấn Khách hàng 24/7 mới ra mắt + Ưu đãi khách hàng mới
    if "vi deo thứ 2" in low_cust:
        followup_msg = (
            f"Dạ em chào chị {short_name} ạ, với khách hàng đã làm video đầu tiên bên em thì từ video thứ 2 được ưu đãi giảm ngay 30% chi phí sản xuất ạ. "
            f"Nhân tiện em chia sẻ thêm là hiện Nova mới ra mắt gói giải pháp Xây dựng Fanpage chuẩn thương hiệu kết hợp Chạy Ads và tích hợp Trợ lý AI Agent tự động tư vấn chăm sóc khách hàng 24/7 (đang có ưu đãi đặc biệt cho khách hàng trải nghiệm sớm). "
            f"Chị {short_name} xem đợt này mình muốn lên tiếp chủ đề video thứ 2 hay tham khảo trải nghiệm thử bộ AI Agent trực Page 24/7 để em hỗ trợ chị ngay nha ạ."
        )
    elif prev_group == "1. Hỏi Thuê TKQC / Ngân sách lớn":
        followup_msg = (
            f"Dạ em chào {short_name} ạ, đợt trước mình có trao đổi với Page Nguyễn Hải Nam về mảng tài khoản quảng cáo ({detail_note}). "
            f"Hiện bên cạnh dàn BM Agency Nolimit kháng khỏe, Nova vừa chính thức ra mắt giải pháp trọn gói: Xây dựng Fanpage chuẩn chuyển đổi kết hợp Chạy Ads và tích hợp Trợ lý AI Agent tự động tư vấn, phân loại & chốt SĐT khách hàng 24/7 giúp tăng gấp đôi hiệu quả ngân sách Ads. "
            f"Bên em đang có chính sách ưu đãi đặc biệt dành cho khách hàng mới đăng ký trải nghiệm trong tháng này, em gửi bản Demo thực tế qua Zalo để {short_name} tham khảo nhé ạ."
        )
    elif prev_group == "2. Hỏi Dịch vụ Chạy Quảng Cáo":
        followup_msg = (
            f"Dạ em chào {short_name} ạ, trước đây mình có nhắn Page Nguyễn Hải Nam tìm hiểu về triển khai quảng cáo ({detail_note}). "
            f"Hiện tại Nova mới ra mắt bộ giải pháp khép kín gồm: Xây dựng & chăm sóc Fanpage chuyên nghiệp, kết hợp Chạy Ads chuyển đổi và tích hợp Trợ lý AI Agent tư vấn khách hàng tự động 24/7 (trả lời khách trong 2 giây, không bỏ sót bất kỳ lead nào ban đêm). "
            f"Đợt này bên em đang có gói ưu đãi trải nghiệm rất tốt cho khách hàng mới, {short_name} cho em xin SĐT Zalo (hoặc check Zalo) để em gửi bản Demo trải nghiệm và báo giá ưu đãi cho mình tham khảo nha ạ."
        )
    elif prev_group == "3. Hỏi Làm Video AI / Xây Kênh":
        followup_msg = (
            f"Dạ em chào {short_name} ạ, đợt trước mình có quan tâm tới dịch vụ sản xuất Video AI xây kênh bên Page Nguyễn Hải Nam ({detail_note}). "
            f"Hiện ngoài gói làm Video AI và Quay dựng Video Ads, Nova vừa ra mắt giải pháp trọn gói: Xây dựng Fanpage bằng Video AI kết hợp Chạy Ads kéo khách và gắn Trợ lý AI Agent tự động tư vấn chốt SĐT khách hàng 24/7. "
            f"Bên em đang có ưu đãi lớn cho khách hàng mới trải nghiệm trọn bộ giải pháp này, {short_name} phản hồi lại tin nhắn hoặc nhắn em SĐT Zalo để em gửi mẫu Demo và bảng ưu đãi chi tiết cho mình xem thử nhé ạ."
        )
    elif prev_group == "4. Quan tâm Khóa học / Workshop AI":
        followup_msg = (
            f"Dạ em chào {short_name} ạ, cảm ơn mình đã quan tâm tới các buổi chia sẻ ứng dụng AI của anh Nguyễn Hải Nam. "
            f"Hiện tại Nova vừa ra mắt giải pháp thực chiến mới nhất giúp chủ shop và doanh nghiệp: Xây dựng Fanpage chuẩn chuyển đổi, kết hợp Chạy Ads và tích hợp sẵn Trợ lý AI Agent tự động tư vấn chăm sóc khách hàng 24/7 như người thật. "
            f"Bên em đang dành tặng suất trải nghiệm thực tế và ưu đãi đặc biệt cho khách hàng mới, {short_name} có muốn tham khảo áp dụng cho công việc kinh doanh của mình để em gửi thông tin chi tiết qua cho mình nha ạ."
        )
    else:
        followup_msg = (
            f"Dạ em chào {short_name} ạ, trước đây mình có nhắn tin kết nối trên Fanpage Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing. "
            f"Hiện Nova vừa ra mắt giải pháp tăng trưởng mới gồm: Dịch vụ Xây dựng Fanpage chuyên nghiệp, kết hợp Chạy Quảng cáo chuyển đổi và Giải pháp Trợ lý AI Agent tư vấn chăm sóc khách hàng tự động 24/7 (đang có chương trình ưu đãi đặc biệt cho khách hàng mới tham khảo và trải nghiệm). "
            f"Không biết hiện tại {short_name} đang kinh doanh mảng nào để em gửi bản Demo AI Agent và gói ưu đãi phù hợp nhất cho mình tham khảo nha ạ."
        )

    inbox_url = f"https://www.facebook.com/{PAGE_ID}/inbox/{conv_num}/?section=messages"

    return {
        "stt": idx,
        "conv_id": conv_id,
        "updated_vn": updated_vn,
        "hours_ago": hours_ago,
        "customer_name": cust_name,
        "psid": cust_psid,
        "phone": phone or "Chưa để lại SĐT",
        "has_phone": bool(phone),
        "prev_group": prev_group,
        "detail_note": detail_note,
        "msg_count": len(messages),
        "cust_msg_count": len(cust_msgs),
        "cust_history_summary": cust_joined[:350] if cust_joined else "[Khách bấm nút / gửi nhãn dán]",
        "followup_message": followup_msg,
        "inbox_url": inbox_url,
        "zalo_url": f"https://zalo.me/{phone}" if phone else "",
    }


def main() -> None:
    convs = json.loads(CONVS_DUMP_FILE.read_text(encoding="utf-8"))
    items: List[Dict[str, Any]] = []
    for idx, c in enumerate(convs, 1):
        items.append(analyze_conversation(c, idx))

    # Sắp xếp ưu tiên: Khách có SĐT & nhu cầu rõ lên đầu, sau đó theo thời gian gần nhất
    items_sorted = sorted(
        items,
        key=lambda x: (
            0 if x["has_phone"] else 1,
            0 if x["prev_group"].startswith(("1.", "2.", "3.")) else 1,
            x["hours_ago"],
        ),
    )
    for i, it in enumerate(items_sorted, 1):
        it["rank"] = i

    OUT_JSON_FILE.write_text(json.dumps(items_sorted, ensure_ascii=False, indent=2), encoding="utf-8")

    # Xuất file Excel chuyên nghiệp gửi Sếp Nam
    OUT_XLSX_FILE.parent.mkdir(parents=True, exist_ok=True)
    wb = xlsxwriter.Workbook(str(OUT_XLSX_FILE))
    ws = wb.add_worksheet("100_Khach_FollowUp_AI_Agent")

    fmt_title = wb.add_format({"bold": True, "font_size": 14, "font_color": "#FFFFFF", "bg_color": "#0F172A", "align": "left", "valign": "vcenter"})
    fmt_head = wb.add_format({"bold": True, "font_size": 10, "font_color": "#FFFFFF", "bg_color": "#1E3A8A", "border": 1, "align": "center", "valign": "vcenter", "text_wrap": True})
    fmt_cell = wb.add_format({"font_size": 10, "border": 1, "valign": "top", "text_wrap": True})
    fmt_phone = wb.add_format({"font_size": 10, "bold": True, "font_color": "#047857", "border": 1, "align": "center", "valign": "top"})
    fmt_script = wb.add_format({"font_size": 10, "bg_color": "#F0FDF4", "border": 1, "valign": "top", "text_wrap": True})
    fmt_link = wb.add_format({"font_size": 10, "font_color": "#2563EB", "underline": 1, "border": 1, "valign": "top"})

    ws.merge_range("A1:J1", "DANH SÁCH ĐỌC HIỂU 100 HỘI THOẠI & KỊCH BẢN FOLLOW-UP (XÂY PAGE + CHẠY ADS + AI AGENT 24/7) - PAGE NGUYỄN HẢI NAM", fmt_title)
    ws.set_row(0, 30)
    ws.set_row(1, 26)

    headers = [
        "Thứ tự Ưu tiên",
        "Tên Khách Hàng",
        "SĐT / Zalo",
        "Nhóm Nhu Cầu Trước Đây",
        "Ngành Hàng & Ngân Sách Chi Tiết",
        "Tương Tác Cuối",
        "Số Tin Nhắn",
        "Tóm Tắt Nội Dung Khách Đã Nhắn",
        "Kịch Bản Tin Nhắn Follow-up Cá Nhân Hóa (Xây Page + Chạy Ads + AI Agent 24/7 + Ưu Đãi Mới)",
        "Link Mở Hộp Thư Inbox Gửi Ngay",
    ]
    widths = [12, 22, 16, 26, 30, 16, 12, 42, 65, 34]
    for col, (h, w) in enumerate(zip(headers, widths)):
        ws.write(1, col, h, fmt_head)
        ws.set_column(col, col, w)

    for row_idx, it in enumerate(items_sorted, start=2):
        ws.set_row(row_idx, 68)
        ws.write(row_idx, 0, it["rank"], fmt_cell)
        ws.write(row_idx, 1, it["customer_name"], fmt_cell)
        ws.write(row_idx, 2, it["phone"], fmt_phone if it["has_phone"] else fmt_cell)
        ws.write(row_idx, 3, it["prev_group"], fmt_cell)
        ws.write(row_idx, 4, it["detail_note"], fmt_cell)
        ws.write(row_idx, 5, it["updated_vn"], fmt_cell)
        ws.write(row_idx, 6, f"{it['cust_msg_count']} tin khách / {it['msg_count']} tổng", fmt_cell)
        ws.write(row_idx, 7, it["cust_history_summary"], fmt_cell)
        ws.write(row_idx, 8, it["followup_message"], fmt_script)
        ws.write_url(row_idx, 9, it["inbox_url"], fmt_link, string="Mở Inbox Gửi Tin Follow-up")

    wb.close()

    # Thống kê tổng hợp
    by_group: Dict[str, int] = {}
    for it in items_sorted:
        g = it["prev_group"]
        by_group[g] = by_group.get(g, 0) + 1

    print("TOTAL_ANALYZED:", len(items_sorted))
    print("WITH_PHONE:", sum(1 for x in items_sorted if x["has_phone"]))
    print("BY_GROUP:", json.dumps(by_group, ensure_ascii=False))
    print("XLSX_SAVED:", OUT_XLSX_FILE)


if __name__ == "__main__":
    main()
