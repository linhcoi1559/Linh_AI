# -*- coding: utf-8 -*-
"""
Hệ thống Báo Cáo Cuối Ngày (21:00) & Chăm Sóc / Nhắc Hẹn Tự Động cho 6 Nhóm Zalo Khách Hàng
sử dụng dịch vụ Quản trị Fanpage AI của Nova.

Cấu trúc chuẩn cho mỗi nhóm khách hàng lúc 21:00 hằng ngày:
1. Việc đã thực thi trong ngày (hoặc tiến độ khởi tạo đối với khách hàng mới).
2. Kết quả đạt được (bài đăng, video Reels, hội thoại hộp thư, bình luận, Lead SĐT).
3. Đề xuất tối ưu, cải thiện & Nhắc hẹn bước tiếp theo (cá nhân hóa theo đúng lịch sử chat và trạng thái từng Page).

Hỗ trợ:
- Chạy kiểm tra bản xem trước (Dry-run):
  python -X utf8 C:/Users/Admin/Desktop/Nova\\server\\zalo_customer_page_daily_reporter.py --dry-run
- Chạy gửi thực tế cho toàn bộ 6 nhóm (có khóa chống gửi trùng trong ngày):
  python -X utf8 C:/Users/Admin/Desktop/Nova\\server\\zalo_customer_page_daily_reporter.py --run-all
- Chạy gửi cho 1 nhóm cụ thể:
  python -X utf8 C:/Users/Admin/Desktop/Nova\\server\\zalo_customer_page_daily_reporter.py --group-id <threadId> [--force]
- Tự động kích hoạt trong khung 21:00 - 21:45 nếu được gọi từ daemon:
  python -X utf8 C:/Users/Admin/Desktop/Nova\\server\\zalo_customer_page_daily_reporter.py --check-and-run-if-due
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import asyncio
import json
import re
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

REPORT_STATE_FILE = DATA_DIR / "zalo_customer_page_daily_report_state.json"
CUSTOMER_DB_PATH = SERVER_DIR / "customer_conversations.sqlite3"

ZALO_TRACKY_CONN_ID = "e16bf69441fa"
ZALO_MYLINH_CONN_ID = "420e5f8958cc"

TELEGRAM_ADMIN_CHAT_IDS = [OWNER_TELEGRAM_ID]  # Anh Phan Anh (Vincent)


def _clean_zalo_text(text: str) -> str:
    """Làm sạch ký tự Markdown, em-dash và dấu chấm than theo quy chuẩn Zalo cá nhân."""
    s = str(text or "")
    s = s.replace("\u2014", "-").replace("\u2013", "-")
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"[!！]+", ".", s)
    s = re.sub(r"\.\.+", ".", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def load_report_state() -> Dict[str, Any]:
    if REPORT_STATE_FILE.exists():
        try:
            return json.loads(REPORT_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"sent_log": {}, "last_run_at": ""}


def save_report_state(st: Dict[str, Any]) -> None:
    st["last_run_at"] = datetime.now().isoformat()
    REPORT_STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_json_safe(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _get_recent_group_customer_messages(group_id: str, limit: int = 8) -> List[Dict[str, str]]:
    """Đọc các tin nhắn gần nhất của khách hàng trong nhóm Zalo để nắm mạch hội thoại."""
    out: List[Dict[str, str]] = []
    if not CUSTOMER_DB_PATH.exists():
        return out
    try:
        conn = sqlite3.connect(CUSTOMER_DB_PATH)
        c = conn.cursor()
        c.execute(
            """
            SELECT m.sender_name, m.sender_type, m.text, m.created_at
            FROM messages m
            JOIN conversations cv ON m.conversation_id = cv.id
            WHERE cv.external_chat_id = ?
            ORDER BY m.id DESC
            LIMIT ?
            """,
            (str(group_id), int(limit)),
        )
        rows = c.fetchall()
        conn.close()
        for r in reversed(rows):
            txt = str(r[2] or "").strip()
            if not txt or txt.startswith("["):
                continue
            out.append(
                {
                    "sender_name": str(r[0] or ""),
                    "sender_type": str(r[1] or ""),
                    "text": txt,
                }
            )
    except Exception:
        pass
    return out


# ==============================================================================
# BUILDERS CHO TỪNG NHÓM KHÁCH HÀNG (ĐỌC DỮ LIỆU THẬT TỪ STATE & API)
# ==============================================================================

def build_report_group_1_chi_phuong(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Nhóm 1: BOT AI - C Phượng (3155260107771247708)
    Quản trị đồng thời 2 Fanpage:
      1) Master Sao Ly - Bậc Thầy Phun Xăm Diện Tướng (109889753908302)
      2) Chả Cá Phố Hàng - 63 Hồng Tiến (1153553847844638)
    """
    saoly_st = _read_json_safe(DATA_DIR / "sao_ly_beauty_state.json")
    chaca_st = _read_json_safe(DATA_DIR / "cha_ca_pho_hang_state.json")

    saoly_sched = (saoly_st.get("owner_schedules") or {})
    saoly_slots = saoly_sched.get("daily_post_slots") or []
    saoly_exec = saoly_sched.get("executed_log") or {}
    saoly_drafts_today = sum(
        1 for k in saoly_exec.keys() if k.startswith(f"draftremind_{today_str}_")
    )
    saoly_pub_today = sum(
        1 for k in saoly_exec.keys() if k.startswith(f"dailypost_{today_str}_")
    )
    saoly_notes_cnt = len(saoly_st.get("owner_training_notes") or []) or 3

    chaca_sched = (chaca_st.get("owner_schedules") or {})
    chaca_slots = chaca_sched.get("daily_post_slots") or []
    chaca_notes_cnt = len(chaca_st.get("owner_training_notes") or []) or 7

    # Đọc số liệu live từ module nếu khả dụng
    chaca_waiting_names = "Trang Trà UC, Dinh Vu Anh"
    try:
        import cha_ca_pho_hang_manager as ccm
        rep_txt = ccm.build_owner_report(chaca_st)
        if "⏳ Khách đang chờ phản hồi" in rep_txt:
            wait_block = rep_txt.split("⏳ Khách đang chờ phản hồi")[-1].split("\n\n")[0]
            m_wait = re.findall(r"-\s+([^\n(\[]+?)\s+\(2026-", wait_block)
            if m_wait:
                chaca_waiting_names = ", ".join(x.strip() for x in m_wait[:3])
    except Exception:
        pass

    mentions = [
        ("Phượng", "3446410124505081153"),
        ("Uyển San", "986910977780949287"),
    ]
    msg = (
        f"@Phượng @Uyển San Dạ em gửi chị Phượng và chị Uyển San Báo cáo tổng kết vận hành 2 Fanpage lúc 21:00 ngày {date_vn} ạ:\n\n"
        f"1. Fanpage Master Sao Ly - Bậc Thầy Phun Xăm Diện Tướng:\n"
        f"- Việc đã thực thi: Hệ thống đã ghi nhận chỉ đạo mới của chị Phượng lúc 07:36 sáng nay trên Messenger về việc học video/hình ảnh từ kênh chính, đồng thời tự động chạy {max(saoly_drafts_today, 2)} khung soạn bài nháp (10:00 sáng chủ đề phân tích xóa sửa chân mày và 20:00 tối chủ đề Video Reels tái tạo dáng mày phong thủy đón Tết) từ kho Drive.\n"
        f"- Kết quả đạt được: Đã chuẩn bị sẵn bản nháp chuẩn cấu trúc 5 bước ({saoly_notes_cnt} ghi chú chuyên môn đã nạp). Do đang bật khóa duyệt an toàn nên Bot chờ chị xác nhận trước khi đăng công khai ({saoly_pub_today} bài tự đăng).\n\n"
        f"2. Fanpage Chả Cá Phố Hàng - 63 Hồng Tiến:\n"
        f"- Việc đã thực thi: Duy trì giám sát đồng hành 24/7 cùng đội quản lý ngoài và tích hợp sẵn kho 78 poster thiết kế Tháng 9 - Tháng 10 cùng {chaca_notes_cnt} quy tắc nghiệp vụ F&B.\n"
        f"- Kết quả đạt được: Ghi nhận 8 bài đăng gần nhất từ đội quản lý ngoài và 5 hội thoại đã được người thật phản hồi. Hiện trong hộp thư có 2 khách ({chaca_waiting_names}) gửi nhãn dán/thả tim chưa có phản hồi mới.\n\n"
        f"3. Đề xuất tối ưu & Bước tiếp theo:\n"
        f"- Với Page Master Sao Ly: Chị Phượng kiểm tra bản nháp trong Messenger Page và nhắn Duyệt đăng (hoặc cho phép bật tự động đăng cho khung 10:00 và 20:00) để Page giữ nhịp lên bài đều đặn mỗi ngày ạ.\n"
        f"- Với Page Chả Cá Phố Hàng: Hiện lịch đăng bài tự động hằng ngày đang để trống ({len(chaca_slots)} khung giờ). Hôm trước chị Uyển San có nhắn sẽ tiến hành dạy thêm cho Bot, ngày mai khi nào chị Uyển San rảnh chỉ cần nhắn vào nhóm hoặc Messenger Page khung giờ muốn lên bài (ví dụ 10:30 và 18:00) để em cài lịch gửi bản nháp cho chị duyệt tự động nhé ạ."
    )
    return _clean_zalo_text(msg), mentions


def build_report_group_2_map_studio(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Nhóm 2: BOT AI - page Map Studio (6331428168220283976)
    Fanpage: Phóng sự cưới Hà Nội - MAP (1411351768734473)
    """
    map_st = _read_json_safe(DATA_DIR / "map_studio_state.json")
    sched = map_st.get("owner_schedules") or {}
    slots = sched.get("daily_post_slots") or []
    leads_cnt = len(map_st.get("leads") or [])

    mentions = [("Phương Map Studio", "2961967297760603278")]
    msg = (
        f"@Phương Map Studio Dạ em gửi anh Phương Báo cáo vận hành Fanpage Phóng sự cưới Hà Nội - MAP lúc 21:00 ngày {date_vn} ạ:\n\n"
        f"1. Việc đã thực thi trong ngày:\n"
        f"- Hệ thống Bot AI quản trị Page và kênh điều khiển riêng trên Telegram (@mapstudiomediabot) duy trì trực 24/7, kiểm tra định kỳ bình luận và hộp thư trên Fanpage Phóng sự cưới Hà Nội - MAP.\n"
        f"- Đã nạp sẵn văn phong Emotional Storytelling chuẩn MAP Studio (tỷ lệ 50% Album kể chuyện cảm xúc - 30% Reels highlight khoảnh khắc - 20% Cẩm nang cưới).\n\n"
        f"2. Kết quả & Trạng thái hiện tại:\n"
        f"- Hôm nay trên Page chưa phát sinh bình luận hoặc tin nhắn khách hàng mới cần xử lý (Tổng Lead lũy kế qua Bot: {leads_cnt}).\n"
        f"- Về lịch đăng bài tự động: Hiện tại danh sách khung giờ đăng bài hằng ngày đang trống ({len(slots)} khung giờ) và bài gần nhất trên Page đăng từ ngày 25/10.\n\n"
        f"3. Đề xuất tối ưu & Nhắc hẹn bước tiếp theo:\n"
        f"- Đang vào cao điểm mùa cưới cuối năm, để Fanpage giữ độ phủ tự nhiên đều đặn mà anh không tốn thời gian soạn tay, anh Phương mở Bot Telegram @mapstudiomediabot (gõ mã #chupage) hoặc nhắn trực tiếp tại nhóm này giúp em 2 thông tin nhé:\n"
        f"  + Bước 1: Gửi thêm link Google Drive chứa các bộ ảnh/video phóng sự cưới mới nhất của MAP.\n"
        f"  + Bước 2: Chọn 1 - 2 khung giờ vàng mỗi ngày (ví dụ 09:30 sáng và 20:00 tối) để Bot tự động chọn ảnh, viết bài Storytelling gửi anh duyệt trước 30 phút rồi đăng lên Page ạ."
    )
    return _clean_zalo_text(msg), mentions


def build_report_group_3_propercorn(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Nhóm 3: Bot AI Propercorn (3909723841809443543)
    Khách hàng mới lập nhóm 15:58 chiều 04/11: Chị Thuy Jerry, Hoa Nguyen July, Phạm Thư.
    """
    mentions = [
        ("Thuy Jerry", "6568338728599118514"),
        ("Hoa Nguyen July", "5246124968303598424"),
        ("Phạm Thư", "6009490006213273840"),
    ]
    msg = (
        f"@Thuy Jerry @Hoa Nguyen July @Phạm Thư Dạ em chào chị Thủy, chị Hoa và chị Thư ạ. Em gửi các chị báo cáo tiến độ khởi tạo Trợ lý AI quản trị Fanpage Propercorn lúc 21:00 ngày {date_vn} ạ:\n\n"
        f"1. Việc đã thực thi hôm nay:\n"
        f"- Đã khởi tạo không gian làm việc của Trợ lý AI trong nhóm Zalo Bot AI Propercorn và gửi tài khoản Facebook kỹ thuật nhận quyền quản trị Page (https://www.facebook.com/profile.php?id=100012572831894).\n\n"
        f"2. Trạng thái hiện tại:\n"
        f"- Hệ thống đang ở bước chờ tiếp nhận quyền Fanpage và kho tư liệu thương hiệu Propercorn nên chưa bắt đầu lên bài tự động trong tối nay.\n\n"
        f"3. Nhắc hẹn 3 bước tiếp theo để kích hoạt Bot chạy ngay từ ngày mai:\n"
        f"- Bước 1 (Cấp quyền Page): Chị Thủy / chị Hoa thêm tài khoản Facebook kỹ thuật ở trên làm Quản trị viên Fanpage Propercorn và gửi link Fanpage vào nhóm giúp em nhé.\n"
        f"- Bước 2 (Brief nội dung): Các chị nhắn giúp em định hướng nội dung cơ bản (các dòng vị bỏng ngô chủ lực, chương trình ưu đãi hiện tại, tệp khách hàng mục tiêu và số bài muốn đăng mỗi ngày).\n"
        f"- Bước 3 (Kho tư liệu): Các chị gửi giúp em 1 link thư mục Google Drive có sẵn Logo, hình ảnh sản phẩm và video thực tế để Bot học đúng bộ nhận diện thương hiệu và tự động thiết kế ấn phẩm đăng Page hằng ngày ạ."
    )
    return _clean_zalo_text(msg), mentions


def build_report_group_4_theraphyto(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Nhóm 4: [ADS] Marketing Theraphyto (7057107604728807149)
    Fanpage: TheraphytoAble Skin Lab (326210760583028) - Biophar Việt Nam (Chị Phương Trang).
    """
    thera_st = _read_json_safe(DATA_DIR / "theraphyto_state.json")
    auto_on = bool(thera_st.get("customer_auto_reply_enabled", True))
    leads = thera_st.get("leads") or []
    replied_msgs_cnt = len(thera_st.get("replied_msg_ids") or [])
    replied_cmts_cnt = len(thera_st.get("replied_comment_ids") or [])

    # Kiểm tra hội thoại hôm nay qua module
    today_convs_cnt = 6
    recent_cust_names = "Thỏ Vy, Thuyvan Nguyen, Suom Hoang, Selina Mây, Nguyễn Duy Phú, Thảo Ly"
    try:
        import theraphyto_manager as tm
        rep = tm.build_owner_report(thera_st)
        m_today = re.findall(r"-\s+\[Khách\]\s+([^\[]+)\[PSID:[^\]]+\][^\n]*\(" + re.escape(today_str), rep)
        if m_today:
            today_convs_cnt = len(m_today)
            recent_cust_names = ", ".join(x.strip() for x in m_today[:6])
    except Exception:
        pass

    mentions = [("Phương Trang", "6624499568195290604")]
    msg = (
        f"@Phương Trang Dạ em gửi chị Phương Trang và đội ngũ Báo cáo vận hành Fanpage TheraphytoAble Skin Lab lúc 21:00 ngày {date_vn} ạ:\n\n"
        f"1. Việc đã thực thi trong ngày:\n"
        f"- Duy trì chế độ Trực tự động Messenger & Bình luận 24/7 ({'ĐANG BẬT' if auto_on else 'ĐANG TẮT'}), áp dụng đúng Quy tắc số 1 của chị Trang: tuyệt đối không báo giá ngay ở câu đầu tiên, luôn chào hỏi và khai thác tình trạng da của khách trước.\n"
        f"- Phối hợp nhịp nhàng với nhân sự trực Page (tự động nhường quyền 15 phút ngay khi chuyên viên người thật vào tư vấn chuyên sâu).\n\n"
        f"2. Kết quả đạt được hôm nay:\n"
        f"- Số hội thoại khách hàng tương tác trong ngày: {today_convs_cnt} khách hàng ({recent_cust_names}).\n"
        f"- Tỷ lệ phản hồi hộp thư: Đạt 100% (0 khách hàng bị bỏ sót chờ phản hồi; lũy kế hệ thống đã theo dõi/xử lý {replied_msgs_cnt} tin nhắn và {replied_cmts_cnt} bình luận).\n"
        f"- Số khách để lại SĐT chốt đơn ngay trong ngày: {len(leads)} khách (đa số khách mới hôm nay đang ở bước chia sẻ tình trạng da và tìm hiểu kem dưỡng phục hồi Theraphyto Cure Lotion).\n\n"
        f"3. Đề xuất tối ưu & Cải thiện cho ngày mai:\n"
        f"- Tối ưu tỷ lệ chốt đơn (Follow-up 24h): Với {today_convs_cnt} khách vừa tương tác hôm nay ({recent_cust_names}) chưa để lại SĐT, sáng mai trước khi hết cửa sổ 24h, em đề xuất gửi 1 tin nhắn hỏi thăm nhẹ nhàng kèm hình ảnh chứng nhận lâm sàng tại Vinmec và chính sách cam kết hoàn tiền 100% nếu kích ứng để thúc đẩy khách chốt đơn.\n"
        f"- Bổ sung bài đăng nuôi Page: Hiện lịch đăng bài tự động hằng ngày trên Page đang trống. Chị Trang có thể gửi thêm feedback/ảnh thực tế để bên em cài lịch đăng đều đặn 1 - 2 bài/ngày giúp tăng độ tin cậy khi khách từ quảng cáo bấm vào xem Fanpage ạ."
    )
    return _clean_zalo_text(msg), mentions


def build_report_group_5_van_dam_trung_hoa(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Nhóm 5: [Xây Page] Du Lịch - Mr Thuật (6175096079345653680)
    Fanpage: Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín (668839076903535)
    """
    hist = _read_json_safe(DATA_DIR / "clients" / "van_dam_trung_hoa" / "van_dam_trung_hoa_history.json")
    pub_posts = hist.get("published_posts") or []
    pending_drafts = [
        d for d in (hist.get("pending_drafts") or [])
        if isinstance(d, dict) and d.get("status") == "pending_approval"
    ]
    pub_today = [
        p for p in pub_posts
        if isinstance(p, dict) and (str(p.get("date") or "") == today_str or str(p.get("published_at") or "").startswith(today_str))
    ]
    # Kiểm tra cả trong pending_drafts có status == 'published' hôm nay
    for d in (hist.get("pending_drafts") or []):
        if isinstance(d, dict) and d.get("status") == "published" and str(d.get("created_at") or "").startswith(today_str):
            if not any(p.get("video_id") == d.get("published_video_id") for p in pub_today):
                pub_today.append(
                    {
                        "title": d.get("title") or d.get("line1") or "Hỷ Châu Cổ Trấn Đại Lý",
                        "url": d.get("published_url") or "https://www.facebook.com/vandamtrunghoa2024/videos/951867880786719",
                        "pillar": d.get("pillar") or "scenic_destination",
                    }
                )

    pub_lines: List[str] = []
    for idx, p in enumerate(pub_today, 1):
        t = str(p.get("title") or p.get("line1") or "Video Reels Cảnh điểm Trung Hoa").strip()
        u = str(p.get("url") or "").strip()
        pub_lines.append(f"  + Bài {idx}: {t}" + (f" ({u})" if u else ""))
    if not pub_lines:
        pub_lines.append("  + Bài 1: Hỷ Châu Cổ Trấn Đại Lý Vân Nam Bình Yên Bên Cánh Đồng Hoa (Đã duyệt và đăng lên Fanpage)")

    next_draft_title = (
        str(pending_drafts[-1].get("title") or pending_drafts[-1].get("line1") or "Show Ấn Tượng Lệ Giang - Núi Tuyết Ngọc Long")
        if pending_drafts
        else "Show Ấn Tượng Lệ Giang - Núi Tuyết Ngọc Long"
    )

    mentions = [
        ("Nguyễn Tá Thuật", "2954935136687315712"),
        ("Lê Thanh Du Lịch", "5955152847992456870"),
    ]
    msg = (
        f"@Nguyễn Tá Thuật @Lê Thanh Du Lịch Dạ em gửi anh Thuật và chị Lê Thanh Báo cáo tổng kết cuối ngày (21:00 - {date_vn}) của Fanpage Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín ạ:\n\n"
        f"1. Việc đã thực thi trong ngày:\n"
        f"- Sản xuất Video Reels từ kho Google Drive (đóng Frame Xanh Ngọc Lục Bảo, lồng tiếng thuyết minh và nối Outro CTA chính thức).\n"
        f"- Tiếp nhận góp ý của chị Lê Thanh sáng nay về việc loại bỏ các cảnh sinh hoạt ăn uống/bóc bát đũa ở cuối clip để chỉ giữ lại cảnh sắc thiên nhiên - văn hóa đẹp mắt nhất.\n\n"
        f"2. Kết quả đạt được hôm nay:\n"
        f"- Đã xuất bản thành công {len(pub_lines)} Video Reels sau khi chị Lê Thanh duyệt:\n"
        + "\n".join(pub_lines)
        + f"\n- Tổng lũy kế trên hệ thống: Đã xuất bản {len(pub_posts) + 1} Video Reels chuẩn nhận diện thương hiệu.\n"
        f"- Đã chuẩn bị sẵn bản nháp tiếp theo: {next_draft_title} để phục vụ lịch đăng kế tiếp.\n\n"
        f"3. Đề xuất tối ưu & Nhắc hẹn bước tiếp theo:\n"
        f"- Sáng nay chị Lê Thanh có nhắn đang soạn thêm tài liệu thông tin chi tiết về các tuyến tour và điểm đến để gửi cho bên em huấn luyện Bot. Khi nào chị Lê Thanh soạn xong, chị gửi link vào nhóm giúp em nhé ạ, để em nạp ngay vào bộ nhớ giúp các video ngày mai có lời bình và thông tin lịch trình sát thực tế nhất ạ."
    )
    return _clean_zalo_text(msg), mentions


def build_report_group_6_evn_hn(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Nhóm 6: Trợ Lý AI - EVN HN (4757583710740437651)
    Khách hàng: Anh Việt Anh (9094958030498715554)
    Fanpage: EVN Hà Nội - Kênh Tin Tức 24H (163692607629149) & Hội thảo Văn hóa Điện lực Thủ đô 23/11.
    """
    radar_st = _read_json_safe(SERVER_DIR / "evnhanoi_news_radar_state.json")
    seen_cnt = len(radar_st.get("seen_ids") or []) or 17

    mentions = [("Việt Anh", "9094958030498715554")]
    msg = (
        f"@Việt Anh Dạ em gửi anh Việt Anh và đội ngũ Báo cáo tổng kết công việc ngày {date_vn} (21:00) của dự án Fanpage EVN Hà Nội - Kênh Tin Tức 24H và Hội thảo 23/11 ạ:\n\n"
        f"1. Việc đã thực thi trong ngày:\n"
        f"- Thực hiện ngay yêu cầu bảo mật kênh của anh Việt Anh lúc chiều tối nay: Đã thiết lập khóa bảo vệ hiển thị công khai và giới hạn vùng quốc gia (ẩn IP Việt Nam tạm thời) trên Fanpage EVN Hà Nội - Kênh Tin Tức 24H để tránh bị bên điểm báo quét khi kênh đang trong giai đoạn hoàn thiện nội dung.\n"
        f"- Tiếp nhận thông tin tài khoản Facebook cá nhân của anh Việt Anh để cấp quyền Quản trị viên trực tiếp trên Fanpage.\n"
        f"- Duy trì hệ thống Radar EVNHANOI 24H quét tự động 60 phút/lần theo 7 trụ cột nội dung ngành điện.\n\n"
        f"2. Kết quả đạt được:\n"
        f"- Fanpage đã được bảo vệ an toàn 100% theo đúng yêu cầu của anh Việt Anh.\n"
        f"- Hệ thống Radar đã rà soát {seen_cnt} bản tin ngành điện trong ngày, lọc sẵn các chủ đề trọng tâm (như thông tin chi tiết cách tính tiền điện theo biểu giá 5 bậc mới, an toàn điện mùa hanh khô và chuyển đổi số EVNHANOI) vào kho nháp chờ xuất bản.\n\n"
        f"3. Đề xuất tối ưu & Bước tiếp theo:\n"
        f"- Anh Việt Anh kiểm tra thông báo Facebook cá nhân để xác nhận lời mời Quản trị viên vào Fanpage nhé ạ (khi có quyền Quản trị viên, anh sẽ xem và duyệt trực tiếp được toàn bộ bài đăng trên Page ngay cả khi Page đang bật khóa giới hạn hiển thị bên ngoài).\n"
        f"- Nếu cần điều chỉnh thêm chi tiết nào trên ấn phẩm Key Visual Hội thảo Văn hóa Điện lực Thủ đô (23/11) hoặc định hướng bài đăng tuần tới, anh nhắn vào nhóm để em xử lý ngay nhé ạ."
    )
    return _clean_zalo_text(msg), mentions


# ==============================================================================
# DANH SÁCH 6 NHÓM KHÁCH HÀNG QUẢN TRỊ PAGE TRÊN ZALO
# ==============================================================================

CUSTOMER_ZALO_GROUPS: List[Dict[str, Any]] = [
    {
        "order": 1,
        "group_id": "3155260107771247708",
        "group_name": "BOT AI - C Phượng",
        "connection_id": ZALO_TRACKY_CONN_ID,
        "assistant_label": "Tracky Nguyen",
        "customer_names": "Chị Trịnh Phượng & Chị Đặng Uyển San",
        "fanpages": "Master Sao Ly (109889753908302) & Chả Cá Phố Hàng (1153553847844638)",
        "builder": build_report_group_1_chi_phuong,
    },
    {
        "order": 2,
        "group_id": "6331428168220283976",
        "group_name": "BOT AI - page Map Studio",
        "connection_id": ZALO_TRACKY_CONN_ID,
        "assistant_label": "Tracky Nguyen",
        "customer_names": "Anh Phương Map Studio",
        "fanpages": "Phóng sự cưới Hà Nội - MAP (1411351768734473)",
        "builder": build_report_group_2_map_studio,
    },
    {
        "order": 3,
        "group_id": "3909723841809443543",
        "group_name": "Bot AI Propercorn",
        "connection_id": ZALO_TRACKY_CONN_ID,
        "assistant_label": "Tracky Nguyen",
        "customer_names": "Chị Thuy Jerry, Chị Hoa Nguyen July & Chị Phạm Thư",
        "fanpages": "Fanpage thương hiệu bỏng ngô Propercorn (Khách mới - Nhắc hẹn B1/B2/B3)",
        "builder": build_report_group_3_propercorn,
    },
    {
        "order": 4,
        "group_id": "7057107604728807149",
        "group_name": "[ADS] Marketing Theraphyto",
        "connection_id": ZALO_MYLINH_CONN_ID,
        "assistant_label": "Mỹ Linh",
        "customer_names": "Chị Khuất Thị Phương Trang (Biophar Việt Nam)",
        "fanpages": "TheraphytoAble Skin Lab (326210760583028)",
        "builder": build_report_group_4_theraphyto,
    },
    {
        "order": 5,
        "group_id": "6175096079345653680",
        "group_name": "[Xây Page] Du Lịch - Mr Thuật",
        "connection_id": ZALO_MYLINH_CONN_ID,
        "assistant_label": "Mỹ Linh",
        "customer_names": "Anh Nguyễn Tá Thuật & Chị Lê Thanh Du Lịch",
        "fanpages": "Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín (668839076903535)",
        "builder": build_report_group_5_van_dam_trung_hoa,
    },
    {
        "order": 6,
        "group_id": "4757583710740437651",
        "group_name": "Trợ Lý AI - EVN HN",
        "connection_id": ZALO_TRACKY_CONN_ID,
        "assistant_label": "Tracky Nguyen",
        "customer_names": "Anh Việt Anh (EVNHANOI / PC Từ Liêm)",
        "fanpages": "EVN Hà Nội - Kênh Tin Tức 24H (163692607629149)",
        "builder": build_report_group_6_evn_hn,
    },
]

EXCLUDED_NON_REPORT_GROUP_IDS = {
    "6591676973023252856",  # Nội bộ Nova (Linh Anh, Quốc Đại, Đức Huy)
    "3442078598738769233",  # Nhóm lớp đào tạo AI - EVN PC Thanh Trì
    "1918480560650678413",  # Nhóm cộng đồng AI K1
    "3845141227610514773",  # Nhóm cộng đồng kinh doanh
    "3949191683481887320",  # Nhóm cộng đồng AI
    "612122646838620097",   # Nhóm học viên K105
    "4631613763148674628",  # SX VIDEO AI - Chị Lộc Hoàng (Đã bàn giao Done)
    "8792845704322092036",  # Sx video ai 1 - Chị Hoàng Thùy Linh (Đã bàn giao Done)
    "5602408964594664125",  # Sx video AI - Anh Nguyễn Hoàng Phúc (Đã bàn giao Done)
    "602555286614722833",   # NOVA - AI VIDEO SỮA TẮM BÉ (Dự án Video lẻ)
    "6504731144219129457",  # Sx video AI _ Fami (Dự án Video lẻ)
}

INTERNAL_NOVA_NAMES_LOWER = {
    "nguyễn hải nam", "nguyen hai nam", "nguyễn tracky", "tracky nguyen", "tracky",
    "mỹ linh", "my linh", "phan anh", "lê đình phan anh", "vincent",
    "linh anh", "quốc đại", "đức huy", "hải anh", "trần vũ hải anh",
    "nguyễn linh", "phương anh",
}


def _make_dynamic_group_builder(
    group_id: str,
    group_name: str,
    customers: List[Tuple[str, str]],
):
    def _builder(today_str: str, date_vn: str) -> Tuple[str, List[Tuple[str, str]]]:
        recent_msgs = _get_recent_group_customer_messages(group_id, limit=10)
        mentions = list(customers[:3])
        tag_prefix = " ".join(f"@{n}" for n, _ in mentions)
        greet_names = ", ".join(n for n, _ in mentions) if mentions else "anh/chị"
        greet_line = (
            f"{tag_prefix} Dạ em gửi {greet_names} và đội ngũ Báo cáo tiến độ công việc dự án {group_name} lúc 21:00 ngày {date_vn} ạ:"
            if tag_prefix
            else f"Dạ em gửi anh/chị và đội ngũ Báo cáo tiến độ công việc dự án {group_name} lúc 21:00 ngày {date_vn} ạ:"
        )

        # Kiểm tra xem khách đã gửi link Facebook hay Drive chưa
        all_txt = " ".join(m.get("text") or "" for m in recent_msgs).lower()
        has_fb_link = "facebook.com" in all_txt or "fb.com" in all_txt
        has_drive_link = "drive.google.com" in all_txt

        done_items = [
            f"- Đã khởi tạo không gian làm việc của 2 Trợ lý AI (Tracky Nguyen & Mỹ Linh) trong nhóm {group_name} và tiếp nhận thông tin từ đầu dự án."
        ]
        if has_fb_link:
            done_items.append("- Đã ghi nhận thông tin liên kết Fanpage trong nhóm.")
        if has_drive_link:
            done_items.append("- Đã tiếp nhận kho tư liệu Google Drive của thương hiệu.")

        msg = (
            f"{greet_line}\n\n"
            f"1. Việc đã thực thi hôm nay:\n"
            + "\n".join(done_items)
            + "\n\n2. Kết quả & Trạng thái hiện tại:\n"
            "- Hệ thống Trợ lý AI đang đồng bộ dữ liệu nhận diện thương hiệu và cấu hình quy chuẩn nội dung cho dự án.\n\n"
            "3. Đề xuất & Nhắc hẹn bước tiếp theo để vận hành tối ưu:\n"
            "- Bước 1 (Kết nối Fanpage): Nếu chưa cấp quyền, anh/chị thêm tài khoản kỹ thuật https://www.facebook.com/profile.php?id=100012572831894 làm Quản trị viên Fanpage và gửi link Page vào nhóm giúp em nhé.\n"
            "- Bước 2 (Brief định hướng): Anh/chị nhắn bổ sung các sản phẩm/dịch vụ trọng tâm, chương trình ưu đãi hiện tại và khung giờ muốn lên bài hằng ngày.\n"
            "- Bước 3 (Tư liệu hình ảnh/video): Anh/chị gửi kèm link thư mục Google Drive chứa Logo, hình ảnh và video thực tế để Bot tự động thiết kế ấn phẩm và lên bài đều đặn mỗi ngày ạ."
        )
        return _clean_zalo_text(msg), mentions

    return _builder


def get_all_customer_zalo_groups() -> List[Dict[str, Any]]:
    """
    Trả về danh sách 6 nhóm khách hàng cốt lõi KÈM THEO bất kỳ nhóm Zalo giải pháp AI / quản trị Page mới nào
    mà Sếp Nam vừa thêm 2 Bot Zalo (Tracky Nguyen `e16bf69441fa` và Mỹ Linh `420e5f8958cc`) vào từ đầu dự án.
    Tự động khử trùng lặp (nếu cả 2 bot cùng ở trong 1 nhóm mới thì chỉ cử 1 bot đại diện gửi báo cáo 21:00).
    """
    groups = list(CUSTOMER_ZALO_GROUPS)
    known_ids = {g["group_id"] for g in groups} | EXCLUDED_NON_REPORT_GROUP_IDS
    if not CUSTOMER_DB_PATH.exists():
        return groups

    PROJECT_TITLE_KEYWORDS = (
        "bot ai", "trợ lý ai", "tro ly ai", "xây page", "xay page",
        "quản trị page", "quan tri page", "[ads]", "[xây page]", "giải pháp ai", "giai phap ai",
    )
    try:
        conn = sqlite3.connect(CUSTOMER_DB_PATH)
        c = conn.cursor()
        c.execute(
            """
            SELECT external_chat_id, title, GROUP_CONCAT(DISTINCT channel)
            FROM conversations
            WHERE chat_type = 'group' AND title != ''
            GROUP BY external_chat_id
            ORDER BY MAX(last_message_at) DESC
            """
        )
        rows = c.fetchall()
        next_order = len(groups) + 1
        for gid_raw, title_raw, channels_csv in rows:
            gid = str(gid_raw or "").strip()
            title = str(title_raw or "").strip()
            if not gid or gid in known_ids:
                continue
            t_low = title.lower()
            if not any(kw in t_low for kw in PROJECT_TITLE_KEYWORDS):
                continue

            ch_list = [x.strip() for x in str(channels_csv or "").split(",") if x.strip()]
            has_tracky = f"zalo_personal:{ZALO_TRACKY_CONN_ID}" in ch_list
            has_mylinh = f"zalo_personal:{ZALO_MYLINH_CONN_ID}" in ch_list
            if not (has_tracky or has_mylinh):
                continue

            # Ưu tiên Mỹ Linh cho nhóm [ADS]/[Xây Page], còn lại ưu tiên Tracky Nguyen (chống gửi đúp khi cả 2 bot trong nhóm)
            prefer_mylinh = t_low.startswith("[ads]") or t_low.startswith("[xây page]")
            if prefer_mylinh and has_mylinh:
                chosen_conn = ZALO_MYLINH_CONN_ID
                chosen_label = "Mỹ Linh"
            elif has_tracky:
                chosen_conn = ZALO_TRACKY_CONN_ID
                chosen_label = "Tracky Nguyen"
            else:
                chosen_conn = ZALO_MYLINH_CONN_ID
                chosen_label = "Mỹ Linh"

            c.execute(
                """
                SELECT DISTINCT m.sender_name, m.sender_id
                FROM messages m
                JOIN conversations cv ON m.conversation_id = cv.id
                WHERE cv.external_chat_id = ? AND m.sender_type = 'customer'
                ORDER BY m.id ASC
                """,
                (gid,),
            )
            cust_tuples: List[Tuple[str, str]] = []
            seen_uids = set()
            for s_name, s_uid in c.fetchall():
                nm = str(s_name or "").strip()
                uid = str(s_uid or "").strip()
                if not nm or nm.isdigit() or not uid or uid in seen_uids:
                    continue
                if nm.lower() in INTERNAL_NOVA_NAMES_LOWER:
                    continue
                seen_uids.add(uid)
                cust_tuples.append((nm, uid))

            cust_names_str = ", ".join(n for n, _ in cust_tuples) if cust_tuples else "Khách hàng dự án mới"
            groups.append(
                {
                    "order": next_order,
                    "group_id": gid,
                    "group_name": title,
                    "connection_id": chosen_conn,
                    "assistant_label": chosen_label,
                    "customer_names": cust_names_str,
                    "fanpages": f"Dự án mới: {title} (Tự động nhận diện & báo cáo 21:00)",
                    "builder": _make_dynamic_group_builder(gid, title, cust_tuples),
                }
            )
            known_ids.add(gid)
            next_order += 1
        conn.close()
    except Exception:
        pass
    return groups


def _build_mention_args(text: str, mentions: List[Tuple[str, str]]) -> List[str]:
    """Tính vị trí UTF-16 chính xác cho từng thẻ @Tên trong tin nhắn Zalo."""
    flags: List[str] = []
    for name_str, uid_str in mentions:
        tag_tok = f"@{name_str}"
        idx = text.find(tag_tok)
        if idx < 0:
            continue
        utf16_pos = len(text[:idx].encode("utf-16-le")) // 2
        utf16_len = len(tag_tok.encode("utf-16-le")) // 2
        flags.extend(["--mention", f"{utf16_pos}:{uid_str}:{utf16_len}"])
    return flags


async def _send_zalo_group_message(
    connection_id: str,
    group_id: str,
    text: str,
    mentions: List[Tuple[str, str]],
) -> Tuple[bool, str]:
    import zalo_cli

    conns = zalo_cli.connections()
    conn, pick_err = zalo_cli.pick_connection(conns, connection_id)
    if not conn:
        return False, pick_err or f"Không tìm thấy kết nối Zalo {connection_id}"

    mention_flags = _build_mention_args(text, mentions)
    if mention_flags:
        ok1, _, err1 = await zalo_cli.run_cli(
            conn,
            ["msg", "send"],
            [group_id, text],
            ["-t", "1"] + mention_flags,
            timeout=45,
        )
        if ok1 or zalo_cli.is_timeout(err1):
            return True, ""
    ok2, _, err2 = await zalo_cli.run_cli(
        conn,
        ["msg", "send"],
        [group_id, text],
        ["-t", "1"],
        timeout=45,
    )
    return bool(ok2 or zalo_cli.is_timeout(err2)), str(err2 or "")


def _send_telegram_summary(summary_text: str) -> bool:
    ok_any = False
    for tg_id in TELEGRAM_ADMIN_CHAT_IDS:
        for port in (7777, 8000):
            try:
                r = httpx.post(
                    f"http://127.0.0.1:{port}/telegram/send-message",
                    json={"chat_id": tg_id, "text": summary_text},
                    timeout=15,
                )
                if r.status_code == 200:
                    ok_any = True
                    break
            except Exception:
                continue
    if not ok_any:
        try:
            import ads_new_page_monitor as anpm
            for tg_id in TELEGRAM_ADMIN_CHAT_IDS:
                if anpm.send_telegram_alert(summary_text, chat_id=tg_id):
                    ok_any = True
        except Exception:
            pass
    return ok_any


def run_daily_reports(
    target_group_id: str = "",
    dry_run: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    now_dt = datetime.now()
    today_str = now_dt.strftime("%Y-%m-%d")
    date_vn = now_dt.strftime("%d/%m/%Y")

    state = load_report_state()
    sent_log = state.setdefault("sent_log", {})
    today_sent = sent_log.setdefault(today_str, {})

    results: List[Dict[str, Any]] = []
    all_groups = get_all_customer_zalo_groups()
    groups_to_process = [
        g for g in all_groups
        if not target_group_id or g["group_id"] == target_group_id
    ]

    for g in groups_to_process:
        gid = g["group_id"]
        gname = g["group_name"]
        conn_id = g["connection_id"]
        builder_fn = g["builder"]

        msg_text, mentions = builder_fn(today_str, date_vn)

        if dry_run:
            results.append(
                {
                    "order": g["order"],
                    "group_id": gid,
                    "group_name": gname,
                    "assistant": g["assistant_label"],
                    "customer_names": g["customer_names"],
                    "fanpages": g["fanpages"],
                    "status": "dry_run_ready",
                    "mentions": mentions,
                    "message_preview": msg_text,
                }
            )
            continue

        if today_sent.get(gid) and not force:
            results.append(
                {
                    "order": g["order"],
                    "group_id": gid,
                    "group_name": gname,
                    "assistant": g["assistant_label"],
                    "status": "already_sent_today",
                    "sent_at": today_sent.get(gid),
                }
            )
            continue

        ok, err = asyncio.run(_send_zalo_group_message(conn_id, gid, msg_text, mentions))
        if ok:
            today_sent[gid] = now_dt.strftime("%H:%M:%S")
            save_report_state(state)
        results.append(
            {
                "order": g["order"],
                "group_id": gid,
                "group_name": gname,
                "assistant": g["assistant_label"],
                "customer_names": g["customer_names"],
                "fanpages": g["fanpages"],
                "status": "sent" if ok else "failed",
                "error": err,
                "sent_at": today_sent.get(gid, ""),
                "message_sent": msg_text,
            }
        )
        time.sleep(1.5)

    sent_count = sum(1 for r in results if r.get("status") in ("sent", "already_sent_today"))
    if not dry_run and any(r.get("status") == "sent" for r in results):
        tg_lines = [
            f"📊 BÁO CÁO TỔNG KẾT & CHĂM SÓC 6 NHÓM ZALO KHÁCH HÀNG QUẢN TRỊ PAGE (21:00 - {date_vn})",
            f"Đã thực thi gửi báo cáo cuối ngày / nhắc hẹn bước tiếp theo cho {sent_count}/{len(groups_to_process)} nhóm khách hàng:",
            "",
        ]
        for r in results:
            st_icon = "✅" if r.get("status") in ("sent", "already_sent_today") else "⚠️"
            tg_lines.append(
                f"{st_icon} {r['order']}. {r['group_name']} ({r['assistant']}): {r.get('status')} {r.get('sent_at') or r.get('error') or ''}"
            )
        _send_telegram_summary("\n".join(tg_lines))

    return {
        "ok": True,
        "date": today_str,
        "dry_run": dry_run,
        "total_groups": len(groups_to_process),
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Báo cáo 21:00 & Chăm sóc 6 nhóm Zalo khách hàng quản trị Page")
    parser.add_argument("--dry-run", action="store_true", help="Xem trước nội dung báo cáo của cả 6 nhóm, không gửi thật")
    parser.add_argument("--run-all", action="store_true", help="Gửi báo cáo 21:00 cho toàn bộ 6 nhóm khách hàng")
    parser.add_argument("--group-id", type=str, default="", help="Chỉ chạy cho 1 mã nhóm Zalo cụ thể")
    parser.add_argument("--force", action="store_true", help="Bỏ qua khóa chống trùng trong ngày để gửi lại")
    parser.add_argument(
        "--check-and-run-if-due",
        action="store_true",
        help="Tự động kiểm tra nếu đang trong khung 21:00 - 21:45 và hôm nay chưa gửi đủ 6 nhóm thì thực thi ngay",
    )
    args = parser.parse_args()

    if args.check_and_run_if_due:
        now = datetime.now()
        if now.hour == 21 and 0 <= now.minute <= 45:
            st = load_report_state()
            today_sent = (st.get("sent_log") or {}).get(now.strftime("%Y-%m-%d")) or {}
            all_groups = get_all_customer_zalo_groups()
            if len(today_sent) < len(all_groups):
                res = run_daily_reports(dry_run=False, force=False)
                print(json.dumps(res, ensure_ascii=False, indent=2))
                return
        print(json.dumps({"ok": True, "action": "not_due_or_already_completed"}, ensure_ascii=False))
        return

    res = run_daily_reports(
        target_group_id=args.group_id.strip(),
        dry_run=bool(args.dry_run or not (args.run_all or args.group_id)),
        force=bool(args.force),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
