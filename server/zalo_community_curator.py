"""
Module Tự Động Quản Trị & Phát Bản Tin Trao Giá Trị (Value Drop) Tới 5 Nhóm Zalo Cộng Đồng Học Viên DM101
- Tài khoản phát: Tracky Nguyen (Trợ lý Sếp Nam - Connection ID: e16bf69441fa)
- Quy mô cộng đồng: 5 nhóm lớp Digital Marketing 101 với 480 học viên chủ doanh nghiệp & marketer:
  1. DM05: ID 3416833475976452862 (151 học viên)
  2. DM03: ID 2764522143364572616 (144 học viên)
  3. DM04: ID 356819262292584806 (111 học viên)
  4. DM06: ID 6307934728956494623 (49 học viên)
  5. DM07: ID 8144712470470551698 (25 học viên)
- Mục tiêu kép:
  1. Trao giá trị kỹ thuật thực chiến mỗi ngày theo ma trận tuần (Thứ 2 đến Chủ Nhật) giúp học viên giải quyết vấn đề.
  2. Điều hướng Social Referral Traffic chất lượng cao về hệ thống Thất Trụ 7 Website (thuvienads, thuvienprompt, topcongcuai, nguyenhainam, daotaodigitalmarketing101).
- Nguyên tắc an toàn:
  - Khóa chống lặp: Mỗi nhóm tối đa 1 bản tin Value Drop mỗi ngày.
  - Giãn cách 10-15s giữa các nhóm khi phát để chống rate-limit.
  - Khóa Markdown 100%: Xóa sạch mọi ký tự *, **, ` để giao diện Zalo hiển thị sạch sẽ, sang trọng.
  - Tự động báo cáo Telegram về Sếp Nam (chat_id: 446161379).
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import asyncio
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_FILE = DATA_DIR / "zalo_community_config.json"
HISTORY_FILE = DATA_DIR / "zalo_community_history.json"

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

ZALO_TRACKY_CONN_ID = "e16bf69441fa"
DEFAULT_TELEGRAM_CHAT_ID = OWNER_TELEGRAM_ID  # Sếp Nam

DM101_GROUPS: List[Dict[str, Any]] = [
    {
        "id": "3416833475976452862",
        "name": "Digital Marketing 101 - DM05",
        "members": 151,
        "invite_link": "https://zalo.me/g/rbrcyp644",
    },
    {
        "id": "2764522143364572616",
        "name": "Digital Marketing 101 - DM03",
        "members": 144,
        "invite_link": "https://zalo.me/g/zatcuy817",
    },
    {
        "id": "356819262292584806",
        "name": "Digital Marketing 101 - DM04",
        "members": 111,
        "invite_link": "https://zalo.me/g/qhcbms125",
    },
    {
        "id": "6307934728956494623",
        "name": "Digital Marketing 101 - DM 06",
        "members": 49,
        "invite_link": "https://zalo.me/g/iugulx866",
    },
    {
        "id": "8144712470470551698",
        "name": "Digital Marketing 101 - DM 07",
        "members": 25,
        "type": "dm101",
        "invite_link": "https://zalo.me/g/cfkoyv350",
    },
]

WORKSHOP_TIKTOK_GROUPS: List[Dict[str, Any]] = [
    {
        "id": "5129551316402468538",
        "name": "WORKSHOP: ỨNG DỤNG AI TỐI ƯU TIKTOK ADS| 15/10 (Nhóm 1)",
        "members": 81,
        "type": "workshop_tiktok",
        "role": "admin",
        "lock_send_msg": True,
        "can_send": True,
    },
    {
        "id": "148784234583624837",
        "name": "WORKSHOP: ỨNG DỤNG AI TỐI ƯU TIKTOK ADS | 15/10 (Nhóm 2)",
        "members": 92,
        "type": "workshop_tiktok",
        "role": "member",
        "lock_send_msg": True,
        "can_send": False,  # Chờ Sếp Nam duyệt bổ nhiệm phó nhóm để mở khóa gửi tin
    },
]

WEEKLY_SCHEDULE: Dict[int, Dict[str, Any]] = {
    0: {  # Thứ 2
        "day_name": "Thứ Hai",
        "theme": "Cảnh Báo Thuật Toán & Bảng Benchmark Chi Phí Facebook Ads Mới Nhất",
        "target_site": "thuvienads.com",
        "target_url": "https://thuvienads.com/kien-thuc/bang-chi-so-chuan-facebook-ads-tiktok-ads-cpm-ctr-cpr-roas-theo-nganh?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=monday_ads_benchmark",
        "topic_focus": (
            "Biến động giá thầu CPM và phân phối Meta Ads tháng 11/2026. "
            "Chia sẻ tư duy kiểm soát ngân sách, khắc phục bão ngưỡng/checkpoint và "
            "giới thiệu Bảng đối chuẩn Benchmark chi phí 24 ngành hàng tại Thư Viện Ads."
        ),
    },
    1: {  # Thứ 3
        "day_name": "Thứ Ba",
        "theme": "Công Thức Tính Điểm Hòa Vốn ROAS & Setup Bộ Máy Marketing - Sale AI",
        "target_site": "nguyenhainam.net",
        "target_url": "https://nguyenhainam.net/tu-van-doanh-nghiep-setup-phong-sale-marketing-ai?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=tuesday_roas_calc",
        "topic_focus": (
            "Bài toán tài chính cốt lõi trong kinh doanh: Làm sao phân biệt lãi thật và lỗ ngầm bằng công thức tính "
            "Break-even ROAS chuẩn xác. Tư vấn tối ưu chi phí và setup phòng Marketing AI cho CEO."
        ),
    },
    2: {  # Thứ 4
        "day_name": "Thứ Tư",
        "theme": "Khảo Sát Điểm Nghẽn & Khóa Học Thực Chiến Digital Marketing 101",
        "target_site": "daotaodigitalmarketing101.com",
        "target_url": "https://daotaodigitalmarketing101.com/?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=wednesday_poll",
        "topic_focus": (
            "Khảo sát điểm nghẽn lớn nhất của học viên trong tuần (chọn sản phẩm, tối ưu chi phí Ads, hay kịch bản video chuyển đổi). "
            "Gợi mở giải pháp và giới thiệu lộ trình nâng cấp kỹ năng toàn diện tại daotaodigitalmarketing101.com."
        ),
    },
    3: {  # Thứ 5
        "day_name": "Thứ Năm",
        "theme": "Tặng Bộ Master Prompt AI Marketing & Content Anti-AI Xóa Sạch Mùi Văn Mẫu",
        "target_site": "thuvienprompt.net",
        "target_url": "https://thuvienprompt.net/prompt-fanpage/bo-prompt-viet-bai-fanpage-anti-ai-xoa-mui-van-mau?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=thursday_ai_prompts",
        "topic_focus": (
            "Tặng 3 cấu trúc Master Prompt viết bài Fanpage và kịch bản video ngắn xóa sạch 100% mùi văn mẫu AI. "
            "Hướng dẫn áp dụng framework 6 tầng và chia sẻ kho tài nguyên 500+ prompt tiếng Việt tại thuvienprompt.net."
        ),
    },
    4: {  # Thứ 6
        "day_name": "Thứ Sáu",
        "theme": "Giờ Vàng Khám Chiến Dịch & Coaching Thực Chiến Cuối Tuần",
        "target_site": "daotaodigitalmarketing101.com",
        "target_url": "https://daotaodigitalmarketing101.com/?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=friday_live_coaching",
        "topic_focus": (
            "Hỗ trợ soi campaign, rà soát pixel, kiểm tra phễu chuyển đổi cho anh em trước đợt cao điểm bán hàng cuối tuần. "
            "Chia sẻ kinh nghiệm thực chiến từ đội ngũ Agency Nova."
        ),
    },
    5: {  # Thứ 7
        "day_name": "Thứ Bảy",
        "theme": "Thử Thách Mời Đồng Đội Nhận Siêu Tài Nguyên Marketing & AI",
        "target_site": "daotaodigitalmarketing101.com",
        "target_url": "https://daotaodigitalmarketing101.com/?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=saturday_community_referral",
        "topic_focus": (
            "Khích lệ học viên mời bạn bè, đối tác vào cộng đồng để cùng giao lưu và nhận trọn bộ cẩm nang quy trình Marketing AI. "
            "Mở rộng mạng lưới học viên tinh hoa tại daotaodigitalmarketing101.com."
        ),
    },
    6: {  # Chủ Nhật
        "day_name": "Chủ Nhật",
        "theme": "Bản Tin E-Digest Cuối Tuần & Top 5 Công Cụ AI Đột Phá Cho Doanh Nghiệp",
        "target_site": "topcongcuai.net",
        "target_url": "https://topcongcuai.net/?utm_source=zalo_community&utm_medium=dm101_group&utm_campaign=sunday_ai_digest",
        "topic_focus": (
            "Tổng kết những xu hướng công nghệ nổi bật trong tuần và đánh giá thực tế top 5 công cụ AI mới giúp tự động hóa "
            "sản xuất media, hình ảnh và trợ lý số. Khám phá kho tài nguyên miễn phí tại topcongcuai.net."
        ),
    },
}

WORKSHOP_SCHEDULE: Dict[int, Dict[str, Any]] = {
    0: {  # Thứ 2
        "day_name": "Thứ Hai",
        "theme": "Thuật Toán Phân Phối TikTok Ads & Bảng Benchmark Chi Phí Ads Mới Nhất",
        "target_site": "thuvienads.com",
        "target_url": "https://thuvienads.com/kien-thuc/bang-chi-so-chuan-facebook-ads-tiktok-ads-cpm-ctr-cpr-roas-theo-nganh?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=monday_tiktok_ads_benchmark",
        "topic_focus": (
            "Cập nhật thuật toán đề xuất video TikTok Ads tháng 11/2026, cách scale ngân sách GMV Max không bị tụt phân phối "
            "và Bảng đối chuẩn Benchmark chi phí ngành hàng tại thuvienads.com."
        ),
    },
    1: {  # Thứ 3
        "day_name": "Thứ Ba",
        "theme": "Công Thức Tính Điểm Hòa Vốn ROAS TikTok Shop & Quản Trị Dòng Tiền CEO",
        "target_site": "nguyenhainam.net",
        "target_url": "https://nguyenhainam.net/tu-van-doanh-nghiep-setup-phong-sale-marketing-ai?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=tuesday_roas_calc",
        "topic_focus": (
            "Bài toán kiểm soát dòng tiền TikTok Shop: Tính đúng Break-even ROAS tránh bẫy nghìn đơn nhưng lỗ tiền chạy ads. "
            "Tư vấn setup bộ máy Marketing - Sale AI cho chủ doanh nghiệp tại nguyenhainam.net."
        ),
    },
    2: {  # Thứ 4
        "day_name": "Thứ Tư",
        "theme": "Khảo Sát Điểm Nghẽn Chiến Dịch TikTok Ads & Khóa Học Thực Chiến 101",
        "target_site": "daotaodigitalmarketing101.com",
        "target_url": "https://daotaodigitalmarketing101.com/?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=wednesday_poll",
        "topic_focus": (
            "Khảo sát điểm nghẽn của học viên workshop khi chạy thực tế (tài khoản checkpoint, video giữ chân kém, hay thiếu công cụ AI). "
            "Giải pháp thực chiến tại daotaodigitalmarketing101.com."
        ),
    },
    3: {  # Thứ 5
        "day_name": "Thứ Năm",
        "theme": "Tặng Bộ Master Prompt Viết Kịch Bản Video TikTok Triệu View Bằng AI",
        "target_site": "thuvienprompt.net",
        "target_url": "https://thuvienprompt.net/prompt-fanpage/bo-prompt-viet-bai-fanpage-anti-ai-xoa-mui-van-mau?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=thursday_tiktok_prompts",
        "topic_focus": (
            "Tặng cấu trúc 6 bước viết kịch bản Video TikTok ngắn có Hook 3 giây giật mình, giữ chân người xem cực đỉnh. "
            "Chia sẻ kho 500+ master prompt tại thuvienprompt.net."
        ),
    },
    4: {  # Thứ 6
        "day_name": "Thứ Sáu",
        "theme": "Giờ Vàng Khám Chiến Dịch TikTok Ads & Soi Kênh Bán Hàng Cuối Tuần",
        "target_site": "daotaodigitalmarketing101.com",
        "target_url": "https://daotaodigitalmarketing101.com/?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=friday_live_coaching",
        "topic_focus": (
            "Mở cổng hỗ trợ soi chiến dịch, tối ưu CTR và pixel TikTok cho anh em học viên trước bão sale cuối tuần."
        ),
    },
    5: {  # Thứ 7
        "day_name": "Thứ Bảy",
        "theme": "Thử Thách Mời Đồng Đội Nhận Trọn Bộ Tài Liệu & Slide Workshop TikTok Ads",
        "target_site": "daotaodigitalmarketing101.com",
        "target_url": "https://daotaodigitalmarketing101.com/?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=saturday_community_referral",
        "topic_focus": (
            "Khích lệ mời thêm cộng sự vào nhóm để giao lưu kỹ thuật và nhận trọn bộ slide, prompt và tài nguyên số của workshop."
        ),
    },
    6: {  # Chủ Nhật
        "day_name": "Chủ Nhật",
        "theme": "Bản Tin E-Digest & Top 5 Công Cụ AI Sản Xuất Video TikTok Không Lộ Mặt",
        "target_site": "topcongcuai.net",
        "target_url": "https://topcongcuai.net/?utm_source=zalo_community&utm_medium=workshop_tiktok&utm_campaign=sunday_ai_video_tools",
        "topic_focus": (
            "Đánh giá các công cụ AI sản xuất video triệu view không lộ mặt (Replicate Talking-Head, Grok Imagine, Vbee Voiceover) "
            "và kho công cụ tại topcongcuai.net."
        ),
    },
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "connection_id": ZALO_TRACKY_CONN_ID,
    "telegram_chat_id": DEFAULT_TELEGRAM_CHAT_ID,
    "send_hour_start": 9,
    "send_hour_end": 21,
    "min_delay_between_groups_seconds": 12,
    "auto_dispatch": True,
    "golden_slots": [
        {"slot": "noon", "hour": 12, "label": "Giờ vàng trưa"},
        {"slot": "evening", "hour": 19, "label": "Giờ vàng tối"},
    ],
}


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        cfg = DEFAULT_CONFIG.copy()
        cfg.update(data)
        return cfg
    except Exception as e:
        print(f"[zalo_community] Lỗi đọc config: {e}", file=sys.stderr)
        return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict[str, Any]) -> bool:
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[zalo_community] Lỗi ghi config: {e}", file=sys.stderr)
        return False


def load_history() -> Dict[str, Any]:
    if not HISTORY_FILE.exists():
        initial = {"dispatches": {}, "last_dispatched_at": None}
        save_history(initial)
        return initial
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[zalo_community] Lỗi đọc history: {e}", file=sys.stderr)
        return {"dispatches": {}, "last_dispatched_at": None}


def save_history(hist: Dict[str, Any]) -> bool:
    try:
        HISTORY_FILE.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[zalo_community] Lỗi ghi history: {e}", file=sys.stderr)
        return False


def clean_zalo_message(text: str) -> str:
    """Xóa bỏ 100% dấu markdown (*, **, `) và chuẩn hóa ngắt đoạn cho Zalo."""
    if not text:
        return ""
    s = re.sub(r"\*{1,3}", "", text)
    s = re.sub(r"`{1,3}", "", s)
    s = s.replace("—", "-").replace("–", "-")
    lines = [ln.strip() for ln in s.splitlines()]
    clean_lines = [ln for ln in lines if ln]
    return "\n\n".join(clean_lines).strip()


def generate_community_value_drop(day_idx: Optional[int] = None, audience_type: str = "dm101", slot: str = "noon") -> Dict[str, Any]:
    """Sinh nội dung Bản Tin Trao Giá Trị (Value Drop) theo lịch ngày trong tuần bằng Grok AI.
    audience_type: 'dm101' hoặc 'workshop_tiktok'
    """
    import grok_engine

    if day_idx is None:
        day_idx = datetime.now().weekday()

    if audience_type == "workshop_tiktok":
        sched = WORKSHOP_SCHEDULE.get(day_idx, WORKSHOP_SCHEDULE[0])
        group_label = "học viên Workshop Ứng dụng AI Tối ưu TikTok Ads"
        greeting = "Chào anh em học viên Workshop Ứng dụng AI Tối ưu TikTok Ads thân mến!"
    else:
        sched = WEEKLY_SCHEDULE.get(day_idx, WEEKLY_SCHEDULE[0])
        group_label = "học viên Digital Marketing 101"
        greeting = "Chào anh em học viên Digital Marketing 101 thân mến!"

    day_name = sched["day_name"]
    theme = sched["theme"]
    target_url = sched["target_url"]
    topic_focus = sched["topic_focus"]

    if slot == "evening":
        message_text = build_evening_engagement(greeting, day_name, theme, target_url)
        return {
            "day_idx": day_idx,
            "day_name": day_name,
            "theme": theme,
            "target_url": target_url,
            "message_text": message_text,
            "audience_type": audience_type,
            "slot": slot,
        }

    system_prompt = (
        f"Bạn là Trợ lý Tracky Nguyen đại diện cho CEO Nguyễn Hải Nam và Agency Nova, "
        f"viết bản tin chia sẻ giá trị thực chiến (Value Drop) gửi vào các nhóm Zalo {group_label}.\n"
        f"Đối tượng đọc: các chủ doanh nghiệp, nhà bán hàng, chuyên viên Marketing và học viên của Sếp Nam.\n"
        "Tone giọng: Thân tình, gần gũi, nhiều năng lượng tích cực, chia sẻ thẳng vào chuyên môn sâu, không lý thuyết suông.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. TUYỆT ĐỐI KHÔNG dùng dấu sao (*) hoặc (**) để in đậm. TUYỆT ĐỐI KHÔNG dùng dấu backtick (`).\n"
        "2. TUYỆT ĐỐI KHÔNG dùng gạch ngang dài em dash (—). Dùng gạch ngang thường (-).\n"
        "3. Sử dụng các icon đầu dòng rõ nét: 🔥, 📌, 💡, ⚡, 👉, 💬.\n"
        "4. CẤU TRÚC BẢN TIN:\n"
        "   - Tiêu đề mở đầu bằng icon: [BẢN TIN THỰC CHIẾN - " + day_name.upper() + "] + Tên chuyên đề chữ hoa.\n"
        f"   - {greeting}\n"
        "   - 2-3 điểm phân tích cốt lõi hoặc bài học xương máu (ngắn gọn, súc tích, thực tế).\n"
        "   - LỜI MỜI BẤM (lý do bấm): Viết 1 câu nêu RÕ món quà/giá trị cụ thể anh em nhận được khi bấm link, kèm động từ hành động mạnh (Tải ngay / Xem ngay / Nhận miễn phí / Tra cứu ngay), rồi dán link ở dòng riêng ngay dưới câu đó: " + target_url + "\n"
        "   - Lời kêu gọi anh em thảo luận: Nếu đang gặp khó khăn ở khâu nào cứ nhắn ngay trong nhóm để Sếp Nam và đội ngũ hỗ trợ trực tiếp.\n"
        "   - Ký tên: Thân mến từ Sếp Nam & Trợ lý Tracky Nguyen (Nova).\n"
        "5. Độ dài vừa vặn khoảng 180 - 250 từ để hiển thị đẹp mắt trên màn hình điện thoại Zalo."
    )

    user_prompt = (
        f"Hãy viết bản tin cho ngày {day_name}.\n"
        f"Chủ đề trọng tâm: {theme}\n"
        f"Nội dung cần truyền tải: {topic_focus}\n"
        f"Đầu ra yêu cầu: Chỉ trả về nội dung hoàn chỉnh của tin nhắn Zalo, không kèm lời giải thích rườm rà."
    )

    full_output = grok_engine.call_grok_chat(f"{system_prompt}\n\n{user_prompt}", max_tokens=700, timeout=35)
    clean_text = clean_zalo_message(full_output)

    return {
        "day_idx": day_idx,
        "day_name": day_name,
        "theme": theme,
        "target_url": target_url,
        "message_text": clean_text,
        "audience_type": audience_type,
    }


def build_evening_engagement(greeting: str, day_name: str, theme: str, target_url: str) -> str:
    """Sinh nội dung Giờ Vàng Giải Đáp buổi tối (template, không cần gọi AI)."""
    return (
        f"GIỜ VÀNG GIẢI ĐÁP - {day_name.upper()}\n\n"
        f"{greeting}\n\n"
        f"Tối nay mình mở giờ vàng giải đáp 20h-21h30. Chủ đề hôm nay: {theme}.\n\n"
        f"Anh em đang vướng ở khâu nào (chọn sản phẩm, tối ưu chi phí Ads, hay kịch bản video chuyển đổi) thì nhắn ngay vào nhóm, Sếp Nam và đội ngũ sẽ hỗ trợ trực tiếp.\n\n"
        f"Anh em nào muốn nhận ngay tài nguyên thực chiến của chủ đề hôm nay thì bấm link dưới đây, vào là xem và tải được liền (miễn phí):\n{target_url}\n\n"
        f"Thân mến từ Sếp Nam & Trợ lý Tracky Nguyen (Nova)."
    )


async def send_zalo_group_message(connection_id: str, group_id: str, text: str) -> Tuple[bool, str]:
    """Gửi tin nhắn văn bản vào nhóm Zalo qua zalo_cli, kiểm tra chặt chẽ msgId hợp lệ."""
    import zalo_cli

    conns = zalo_cli.connections()
    conn, pick_err = zalo_cli.pick_connection(conns, connection_id)
    if not conn:
        return False, pick_err or f"Không tìm thấy kết nối Zalo {connection_id}"

    ok, stdout, err = await zalo_cli.run_cli(
        conn,
        ["msg", "send"],
        [group_id, text],
        ["-t", "1"],
        timeout=45,
    )
    if not ok:
        return False, str(err or "Lỗi gửi tin qua Zalo CLI")

    # Kiểm tra msgId trong phản hồi của Zalo: msgId='0' là Zalo server chặn phát do thiếu quyền phó nhóm
    if isinstance(stdout, dict):
        msg_obj = stdout.get("message", {})
        msg_id = str(msg_obj.get("msgId", ""))
        if msg_id == "0":
            return False, "Zalo từ chối phát tin (msgId=0). Nhóm đang bật 'lockSendMsg: 1' (chỉ trưởng/phó nhóm gửi tin) và tài khoản chưa được cấp quyền phó nhóm."

    return True, ""


def notify_telegram_community(
    report_data: Dict[str, Any],
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> bool:
    """Gửi báo cáo phát bản tin Zalo thành công về Telegram của Sếp Nam."""
    try:
        import secrets_store
        bot_tok = None
        cfg_path = SERVER_DIR / "settings.json"
        if cfg_path.exists():
            try:
                d = json.loads(cfg_path.read_text(encoding="utf-8"))
                enc_tok = d.get("telegram", {}).get("token")
                if enc_tok:
                    bot_tok = secrets_store.decrypt(enc_tok)
            except Exception:
                pass

        if not bot_tok:
            import fb_group_curator
            cfg = fb_group_curator.load_config()
            bot_tok = cfg.get("telegram_bot_token")

        if not bot_tok:
            return False

        theme = report_data.get("theme", "")
        day_name = report_data.get("day_name", "")
        sent_groups = report_data.get("sent_groups", [])
        total_members = report_data.get("total_members", 0)
        target_url = report_data.get("target_url", "")
        comm_title = report_data.get("community_type", "CỘNG ĐỒNG HỌC VIÊN")
        now_str = datetime.now().strftime("%H:%M - %d/%m/%Y")

        group_lines = "\n".join([f"  ✅ {g['name']} ({g['members']} học viên)" for g in sent_groups])

        msg = (
            f"📢 [PHÁT BẢN TIN ZALO {comm_title.upper()} THÀNH CÔNG]\n\n"
            f"⏰ Thời gian: {now_str}\n"
            f"📅 Lịch trình: {day_name} - {theme}\n"
            f"👥 Tiếp cận: {len(sent_groups)} nhóm ({total_members} học viên)\n"
            f"🌐 Link điều hướng: {target_url}\n\n"
            f"Danh sách nhóm đã nhận bản tin:\n{group_lines}\n\n"
            f"💬 Trợ lý Tracky Nguyen đã kích hoạt trao giá trị và mở cổng thảo luận hỗ trợ học viên."
        )

        url = f"https://api.telegram.org/bot{bot_tok}/sendMessage"
        payload = json.dumps({"chat_id": str(chat_id), "text": msg}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("ok"))
    except Exception as e:
        print(f"[zalo_community notify_telegram] {e}", file=sys.stderr)
        return False


async def dispatch_value_drop_to_dm101(
    day_idx: Optional[int] = None,
    force: bool = False,
    preview_only: bool = False,
    slot: str = "noon",
) -> Dict[str, Any]:
    """Phát bản tin Value Drop tới 5 nhóm Zalo DM101 (480 học viên)."""
    cfg = load_config()
    history = load_history()
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    disp_key = f"{today_str}_{slot}_dm101"

    if day_idx is None:
        day_idx = now.weekday()

    today_dispatches = history.get("dispatches", {}).get(disp_key) or history.get("dispatches", {}).get(today_str)
    already_sent_ids = set(today_dispatches.get("sent_group_ids", [])) if today_dispatches else set()
    pending_groups = [g for g in DM101_GROUPS if force or (g["id"] not in already_sent_ids)]

    if not pending_groups and not force and not preview_only:
        return {
            "ok": False,
            "skipped": True,
            "reason": f"Hôm nay ({today_str}) toàn bộ 5 nhóm DM101 đã được phát bản tin rồi.",
        }

    print(f"[zalo_community] Đang sinh nội dung Value Drop DM101 cho ngày thứ {day_idx}...", flush=True)
    drop_data = generate_community_value_drop(day_idx=day_idx, audience_type="dm101", slot=slot)
    message_text = drop_data["message_text"]

    if preview_only:
        return {
            "ok": True,
            "preview_only": True,
            "community_type": "Digital Marketing 101",
            "day_name": drop_data["day_name"],
            "theme": drop_data["theme"],
            "target_url": drop_data["target_url"],
            "message_text": message_text,
            "target_groups": [g["name"] for g in DM101_GROUPS],
        }

    conn_id = cfg.get("connection_id", ZALO_TRACKY_CONN_ID)
    min_delay = int(cfg.get("min_delay_between_groups_seconds", 12))

    sent_groups = []
    failed_groups = []
    total_members = 0

    print(f"[zalo_community] Bắt đầu phát bản tin tới {len(pending_groups)} nhóm DM101 qua kết nối {conn_id}...", flush=True)
    for g in pending_groups:
        gid = g["id"]
        gname = g["name"]
        members = g.get("members", 0)

        try:
            print(f"[zalo_community] Gửi tin tới nhóm: {gname} (ID: {gid})...", flush=True)
            ok, err_msg = await send_zalo_group_message(conn_id, gid, message_text)
            if ok:
                sent_groups.append(g)
                total_members += members
                print(f"[zalo_community] ✅ Gửi thành công tới {gname}", flush=True)
            else:
                failed_groups.append({"group": g, "error": err_msg})
                print(f"[zalo_community] ⚠️ Thất bại tại {gname}: {err_msg}", file=sys.stderr, flush=True)
        except Exception as e:
            failed_groups.append({"group": g, "error": str(e)})
            print(f"[zalo_community] ⚠️ Lỗi gửi {gname}: {e}", file=sys.stderr, flush=True)

        await asyncio.sleep(min_delay)

    if sent_groups:
        dispatches = history.get("dispatches", {})
        existing = dispatches.get(disp_key, {})
        new_sent_groups = list(set(existing.get("sent_groups", []) + [g["name"] for g in sent_groups]))
        new_sent_ids = list(set(existing.get("sent_group_ids", []) + [g["id"] for g in sent_groups]))

        dispatches[disp_key] = {
            "sent_at": now.isoformat(),
            "community_type": "Digital Marketing 101",
            "day_name": drop_data["day_name"],
            "theme": drop_data["theme"],
            "target_url": drop_data["target_url"],
            "sent_groups": new_sent_groups,
            "sent_group_ids": new_sent_ids,
            "total_members": sum(g.get("members", 0) for g in DM101_GROUPS if g["id"] in new_sent_ids),
        }
        history["dispatches"] = dispatches
        history["last_dispatched_at"] = now.isoformat()
        save_history(history)

        report_data = {
            "community_type": "HỌC VIÊN DIGITAL MARKETING 101",
            "theme": drop_data["theme"],
            "day_name": drop_data["day_name"],
            "sent_groups": sent_groups,
            "total_members": total_members,
            "target_url": drop_data["target_url"],
        }
        notify_telegram_community(report_data, chat_id=cfg.get("telegram_chat_id", DEFAULT_TELEGRAM_CHAT_ID))

    return {
        "ok": bool(sent_groups),
        "sent_count": len(sent_groups),
        "failed_count": len(failed_groups),
        "sent_groups": sent_groups,
        "failed_groups": failed_groups,
        "theme": drop_data["theme"],
        "target_url": drop_data["target_url"],
    }


async def dispatch_value_drop_to_workshop(
    day_idx: Optional[int] = None,
    force: bool = False,
    preview_only: bool = False,
    slot: str = "noon",
) -> Dict[str, Any]:
    """Phát bản tin Value Drop tới 2 nhóm Zalo Workshop Ứng dụng AI Tối ưu TikTok Ads (173 học viên)."""
    cfg = load_config()
    history = load_history()
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    disp_key = f"{today_str}_{slot}_workshop"

    if day_idx is None:
        day_idx = now.weekday()

    today_dispatches = history.get("dispatches", {}).get(disp_key)
    already_sent_ids = set(today_dispatches.get("sent_group_ids", [])) if today_dispatches else set()
    pending_groups = [g for g in WORKSHOP_TIKTOK_GROUPS if force or (g["id"] not in already_sent_ids)]

    if not pending_groups and not force and not preview_only:
        return {
            "ok": False,
            "skipped": True,
            "reason": f"Hôm nay ({today_str}) toàn bộ nhóm Workshop TikTok đã được phát bản tin rồi.",
        }

    print(f"[zalo_community] Đang sinh nội dung Value Drop Workshop TikTok Ads cho ngày thứ {day_idx}...", flush=True)
    drop_data = generate_community_value_drop(day_idx=day_idx, audience_type="workshop_tiktok", slot=slot)
    message_text = drop_data["message_text"]

    if preview_only:
        return {
            "ok": True,
            "preview_only": True,
            "community_type": "Workshop AI TikTok Ads",
            "day_name": drop_data["day_name"],
            "theme": drop_data["theme"],
            "target_url": drop_data["target_url"],
            "message_text": message_text,
            "target_groups": [g["name"] for g in WORKSHOP_TIKTOK_GROUPS],
        }

    conn_id = cfg.get("connection_id", ZALO_TRACKY_CONN_ID)
    min_delay = int(cfg.get("min_delay_between_groups_seconds", 12))

    sent_groups = []
    failed_groups = []
    total_members = 0

    print(f"[zalo_community] Bắt đầu phát bản tin tới {len(pending_groups)} nhóm Workshop TikTok qua kết nối {conn_id}...", flush=True)
    for g in pending_groups:
        gid = g["id"]
        gname = g["name"]
        members = g.get("members", 0)

        try:
            print(f"[zalo_community] Gửi tin tới nhóm: {gname} (ID: {gid})...", flush=True)
            ok, err_msg = await send_zalo_group_message(conn_id, gid, message_text)
            if ok:
                sent_groups.append(g)
                total_members += members
                print(f"[zalo_community] ✅ Gửi thành công tới {gname}", flush=True)
            else:
                failed_groups.append({"group": g, "error": err_msg})
                print(f"[zalo_community] ⚠️ Thất bại tại {gname}: {err_msg}", file=sys.stderr, flush=True)
        except Exception as e:
            failed_groups.append({"group": g, "error": str(e)})
            print(f"[zalo_community] ⚠️ Lỗi gửi {gname}: {e}", file=sys.stderr, flush=True)

        await asyncio.sleep(min_delay)

    if sent_groups:
        dispatches = history.get("dispatches", {})
        existing = dispatches.get(disp_key, {})
        new_sent_groups = list(set(existing.get("sent_groups", []) + [g["name"] for g in sent_groups]))
        new_sent_ids = list(set(existing.get("sent_group_ids", []) + [g["id"] for g in sent_groups]))

        dispatches[disp_key] = {
            "sent_at": now.isoformat(),
            "community_type": "Workshop AI TikTok Ads",
            "day_name": drop_data["day_name"],
            "theme": drop_data["theme"],
            "target_url": drop_data["target_url"],
            "sent_groups": new_sent_groups,
            "sent_group_ids": new_sent_ids,
            "total_members": sum(g.get("members", 0) for g in WORKSHOP_TIKTOK_GROUPS if g["id"] in new_sent_ids),
        }
        history["dispatches"] = dispatches
        history["last_dispatched_at"] = now.isoformat()
        save_history(history)

        report_data = {
            "community_type": "WORKSHOP AI TỐI ƯU TIKTOK ADS",
            "theme": drop_data["theme"],
            "day_name": drop_data["day_name"],
            "sent_groups": sent_groups,
            "total_members": total_members,
            "target_url": drop_data["target_url"],
        }
        notify_telegram_community(report_data, chat_id=cfg.get("telegram_chat_id", DEFAULT_TELEGRAM_CHAT_ID))

    return {
        "ok": bool(sent_groups),
        "sent_count": len(sent_groups),
        "failed_count": len(failed_groups),
        "sent_groups": sent_groups,
        "failed_groups": failed_groups,
        "theme": drop_data["theme"],
        "target_url": drop_data["target_url"],
    }


async def dispatch_all_community(
    day_idx: Optional[int] = None,
    force: bool = False,
    preview_only: bool = False,
    slot: str = "noon",
) -> Dict[str, Any]:
    """Phát đồng loạt tới cả 2 cộng đồng: 5 nhóm DM101 và 2 nhóm Workshop TikTok Ads."""
    res_dm = await dispatch_value_drop_to_dm101(day_idx=day_idx, force=force, preview_only=preview_only, slot=slot)
    res_ws = await dispatch_value_drop_to_workshop(day_idx=day_idx, force=force, preview_only=preview_only, slot=slot)
    return {
        "ok": bool(res_dm.get("ok") or res_ws.get("ok")),
        "dm101": res_dm,
        "workshop": res_ws,
    }


async def run_community_daemon_cycle() -> Dict[str, Any]:
    """Kiểm tra và phát bản tin Value Drop tự động nếu rơi vào khung giờ vàng và chưa gửi hôm nay."""
    cfg = load_config()
    if not cfg.get("enabled", True) or not cfg.get("auto_dispatch", True):
        return {"ok": False, "skipped": True, "reason": "Tính năng phát tự động đang tắt"}

    now = datetime.now()
    slots = cfg.get("golden_slots") or [
        {"slot": "noon", "hour": 12},
        {"slot": "evening", "hour": 19},
    ]

    active_slot = None
    for s in slots:
        if now.hour == int(s.get("hour", 12)):
            active_slot = s.get("slot", "noon")
            break

    if not active_slot:
        hours = ", ".join(str(s.get("hour")) + "h" for s in slots)
        return {"ok": False, "skipped": True, "reason": f"Ngoài khung giờ vàng (các mốc: {hours})"}

    return await dispatch_all_community(slot=active_slot, force=False, preview_only=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Zalo Community Multi-Group Value Drop Curator")
    parser.add_argument("--day", type=int, choices=range(0, 7), help="Chỉ định thứ trong tuần (0=Thứ 2, 6=Chủ Nhật)")
    parser.add_argument("--target", type=str, choices=["dm101", "workshop", "all"], default="all", help="Đối tượng phát tin")
    parser.add_argument("--preview-only", action="store_true", help="Chỉ xem nội dung mẫu, không gửi")
    parser.add_argument("--publish-now", action="store_true", help="Gửi ngay bản tin tới nhóm")
    parser.add_argument("--force", action="store_true", help="Bỏ qua kiểm tra đã gửi hôm nay")
    parser.add_argument("--slot", type=str, choices=["noon", "evening"], default="noon", help="Khung giờ vàng (noon=trưa 12h, evening=tối 19h)")
    args = parser.parse_args()

    if args.target == "dm101":
        func = dispatch_value_drop_to_dm101
    elif args.target == "workshop":
        func = dispatch_value_drop_to_workshop
    else:
        func = dispatch_all_community

    if args.preview_only:
        res = asyncio.run(func(day_idx=args.day, force=True, preview_only=True, slot=args.slot))
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.publish_now:
        res = asyncio.run(func(day_idx=args.day, force=args.force, preview_only=False, slot=args.slot))
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
