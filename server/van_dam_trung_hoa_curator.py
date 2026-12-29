"""
Module Tự Động Hóa Reup Video Du Lịch Trung Quốc, Khử Bản Quyền, Gắn Frame Nhận Diện Thương Hiệu
(Smooth Emerald Green Gradient #1B7F3D -> #082C14 + Hộp Nhãn Trắng Căn Trái + 2 Dòng Chữ Condensed Bold)
và Xuất Bản Lên Hệ Sinh Thái Fanpage Du Lịch Trung Quốc (Mặc định: VẠN DẶM TRUNG HOA - ID: 668839076903535).

Cấu hình vận hành chuẩn theo yêu cầu khách hàng (Mr. Nguyễn Tá Thuật):
- Định mức: 3 bài / ngày / Page (daily_kpi = 3).
- Tỷ lệ nội dung (2 : 1):
  + 2 bài Cảnh điểm & Kỳ quan Trung Hoa (scenic_destination - 67%): Khung 09:00 Sáng & 20:00 Tối.
  + 1 bài Tour tuyến & Lịch trình Khám phá (tour_itinerary - 33%): Khung 14:30 Chiều.
- Hỗ trợ mở rộng Hệ sinh thái nhiều Fanpage Du lịch (pages_ecosystem) kèm chống trùng lặp video toàn hệ thống.
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict

import httpx
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "vandam_media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

LOGO_SOURCE_PATH = ROOT_DIR / "brains" / "Brain Default" / "inbox" / "telegram" / "photo_5522.jpg"
CACHED_LOGO_PIN = DATA_DIR / "vandam_logo_pin.png"
CACHED_LOGO_TEXT = DATA_DIR / "vandam_logo_text.png"
OFFICIAL_OUTRO_MP4 = MEDIA_DIR / "vandam_outro_cta_official.mp4"
OFFICIAL_HOOK_WHOOSH_MP3 = MEDIA_DIR / "vandam_hook_whoosh.mp3"
CLIENT_DATA_DIR = DATA_DIR / "clients" / "van_dam_trung_hoa"
CLIENT_DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = CLIENT_DATA_DIR / "van_dam_trung_hoa_config.json"
HISTORY_FILE = CLIENT_DATA_DIR / "van_dam_trung_hoa_history.json"
DRIVE_CATALOG_FILE = CLIENT_DATA_DIR / "drive_video_catalog.json"
DRIVE_CACHE_DIR = MEDIA_DIR / "drive_cache"
DRIVE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

GOOGLE_DRIVE_ROOT_FOLDERS: List[str] = [
    "19bvSGfl6PJUT3HgIcpQKn_diK-VoKVlu",
    "1flI0uZ4NkSxytO0c_kIB1X7m5DvxcB4r",
    "1afBvDAxR9Ya4SdFk-BWuXCLfwHTetI5b",
    "18V7lIzdO6OwrNgBm105BfIsAM_Y98Xpl",
    "10CpUt_vijA-hrg9q4Q8n9HMAYD7HmVzI",
]

FONT_DIR = ROOT_DIR / "brains" / "Brain Default" / "skills" / "form-video-tin-tuc-1" / "assets" / "fonts"

PAGE_ID = "668839076903535"
PAGE_NAME = "Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín"
PAGE_SLUG = "vandamtrunghoa2024"

ZALO_REPORT_GROUP_ID = "6175096079345653680"
ZALO_REPORT_GROUP_NAME = "[Xây Page] Du Lịch - Mr Thuật"
ZALO_CLIENT_UID = "2954935136687315712"
ZALO_CLIENT_NAME = "Nguyễn Tá Thuật"
ZALO_LE_THANH_UID = "5955152847992456870"
ZALO_LE_THANH_NAME = "Lê Thanh Du Lịch"
ZALO_VINCENT_UID = "366383712856596503"
ZALO_VINCENT_NAME = "Phan Anh"
ZALO_CONNECTION_ID = "420e5f8958cc"
TELEGRAM_REPORT_CHAT_ID = OWNER_TELEGRAM_ID

ZALO_APPROVERS: List[Dict[str, str]] = [
    {"uid": ZALO_CLIENT_UID, "name": ZALO_CLIENT_NAME, "role": "client_owner"},
    {"uid": ZALO_LE_THANH_UID, "name": ZALO_LE_THANH_NAME, "role": "content_reviewer"},
    {"uid": ZALO_VINCENT_UID, "name": ZALO_VINCENT_NAME, "role": "project_director"},
]

BRAIN_ATTACHMENTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "attachments"
BRAIN_ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)
CUSTOMER_DB_PATH = SERVER_DIR / "customer_conversations.sqlite3"
ZALO_MYLINH_HISTORY_JSONL = SERVER_DIR / "connector-home" / "zalo-my-linh-a50935" / ".zalo-agent-cli" / "history.jsonl"

DEFAULT_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "auto_publish": True,
    "require_zalo_approval": False,
    "approval_lead_time_minutes": 60,
    "zalo_approvers": ZALO_APPROVERS,
    "video_source_mode": "google_drive_only",
    "google_drive_folders": GOOGLE_DRIVE_ROOT_FOLDERS,
    "brand_intro_seconds": 5.0,
    "clean_video_after_intro": True,
    "outro_enabled": True,
    "outro_video_path": str(OFFICIAL_OUTRO_MP4),
    "zalo_report_enabled": True,
    "zalo_report_group_id": ZALO_REPORT_GROUP_ID,
    "zalo_report_group_name": ZALO_REPORT_GROUP_NAME,
    "zalo_client_uid": ZALO_CLIENT_UID,
    "zalo_client_name": ZALO_CLIENT_NAME,
    "zalo_le_thanh_uid": ZALO_LE_THANH_UID,
    "zalo_le_thanh_name": ZALO_LE_THANH_NAME,
    "zalo_connection_id": ZALO_CONNECTION_ID,
    "telegram_report_chat_id": TELEGRAM_REPORT_CHAT_ID,
    "pause_reason": "",
    "daily_kpi": 3,
    "daily_quota_by_pillar": {
        "scenic_destination": 2,
        "tour_itinerary": 1,
    },
    "schedule_slots": [
        {
            "slot": 1,
            "pre_produce_hour": 8,
            "pre_produce_minute": 0,
            "pre_produce_time_str": "08:00",
            "hour": 9,
            "minute": 0,
            "time_str": "09:00",
            "pillar": "scenic_destination",
            "label": "Bài Cảnh điểm 1 (Gửi Zalo duyệt 08:00 - Đăng 09:00 Sáng)",
        },
        {
            "slot": 2,
            "pre_produce_hour": 13,
            "pre_produce_minute": 30,
            "pre_produce_time_str": "13:30",
            "hour": 14,
            "minute": 30,
            "time_str": "14:30",
            "pillar": "tour_itinerary",
            "label": "Bài Tour tuyến (Gửi Zalo duyệt 13:30 - Đăng 14:30 Chiều)",
        },
        {
            "slot": 3,
            "pre_produce_hour": 19,
            "pre_produce_minute": 0,
            "pre_produce_time_str": "19:00",
            "hour": 20,
            "minute": 0,
            "time_str": "20:00",
            "pillar": "scenic_destination",
            "label": "Bài Cảnh điểm 2 (Gửi Zalo duyệt 19:00 - Đăng 20:00 Tối)",
        },
    ],
    "content_pillars": {
        "scenic_destination": {
            "name": "Cảnh điểm & Kỳ quan Trung Hoa",
            "daily_quota": 2,
            "ratio_percent": 67,
            "highlight_tags": [
                "KỲ QUAN ĐÊM TRUNG HOA :",
                "KỲ QUAN TRUNG HOA :",
                "VĂN HÓA & CẢNH ĐIỂM :",
                "TUYỆT TÁC THIÊN NHIÊN :",
            ],
            "description": "Video Reels cảnh đêm rực rỡ, kỳ quan thiên nhiên, cổ trấn và điểm check-in triệu view tại Trung Quốc",
        },
        "tour_itinerary": {
            "name": "Tour tuyến & Lịch trình Khám phá",
            "daily_quota": 1,
            "ratio_percent": 33,
            "highlight_tags": [
                "LỊCH TRÌNH TOUR TUYẾN :",
                "CẨM NANG TOUR TRUNG HOA :",
                "HÀNH TRÌNH ĐẶC SẮC :",
                "KINH NGHIỆM ĐI TOUR :",
            ],
            "description": "Video giới thiệu tuyến điểm kết hợp (Bắc Kinh - Thượng Hải, Trùng Khánh - Cửu Trại Câu, Lệ Giang - Shangrila...), lịch trình tour trọn gói và kinh nghiệm di chuyển",
        },
    },
    "deduplicate_across_ecosystem": True,
    "pages_ecosystem": [
        {
            "page_id": PAGE_ID,
            "page_name": PAGE_NAME,
            "page_slug": PAGE_SLUG,
            "role": "primary_flagship",
            "active": True,
            "daily_kpi": 3,
            "daily_quota_by_pillar": {
                "scenic_destination": 2,
                "tour_itinerary": 1,
            },
            "brand_theme": {
                "name": "Smooth Emerald Green Gradient",
                "grad_top_rgb": [27, 127, 61],
                "grad_mid_rgb": [17, 90, 42],
                "grad_bot_rgb": [8, 44, 20],
                "tag_bg_rgba": [255, 255, 255, 255],
                "tag_text_rgba": [15, 92, 42, 255],
                "hook_condense_ratio": 0.74,
            },
        }
    ],
}


def load_config() -> Dict[str, Any]:
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_CONFIG)
            merged.update(data)
            return merged
        except Exception as e:
            print(f"[van_dam_trung_hoa_curator] Error loading config: {e}", file=sys.stderr)
    return dict(DEFAULT_CONFIG)


def save_config(cfg: Dict[str, Any]) -> None:
    cfg["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        (SERVER_DIR / "van_dam_trung_hoa_config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_history() -> Dict[str, Any]:
    if HISTORY_FILE.exists():
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "published_posts" in data:
                return data
        except Exception:
            pass
    return {"published_posts": []}


def save_history(hist: Dict[str, Any]) -> None:
    HISTORY_FILE.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")


def get_today_page_stats(page_id: str = PAGE_ID, date_str: Optional[str] = None) -> Dict[str, Any]:
    """
    Thống kê số bài đã đăng trong ngày theo từng trụ cột nội dung (scenic_destination vs tour_itinerary)
    và kiểm tra hạn mức 3 bài/ngày (2 Cảnh điểm + 1 Tour tuyến) cho từng Page trong hệ sinh thái.
    """
    cfg = load_config()
    hist = load_history()
    today = date_str or datetime.now().strftime("%Y-%m-%d")

    page_cfg = next(
        (p for p in cfg.get("pages_ecosystem", []) if str(p.get("page_id")) == str(page_id)),
        {
            "page_id": page_id,
            "page_name": PAGE_NAME,
            "daily_kpi": cfg.get("daily_kpi", 3),
            "daily_quota_by_pillar": cfg.get("daily_quota_by_pillar", {"scenic_destination": 2, "tour_itinerary": 1}),
        },
    )
    daily_kpi = int(page_cfg.get("daily_kpi", cfg.get("daily_kpi", 3)))
    quotas = page_cfg.get("daily_quota_by_pillar") or cfg.get(
        "daily_quota_by_pillar", {"scenic_destination": 2, "tour_itinerary": 1}
    )

    posts_today = [
        p
        for p in hist.get("published_posts", [])
        if str(p.get("page_id", PAGE_ID)) == str(page_id) and str(p.get("date", "")) == today
    ]
    counts_by_pillar: Dict[str, int] = {
        "scenic_destination": 0,
        "tour_itinerary": 0,
    }
    for p in posts_today:
        pil = str(p.get("pillar") or "scenic_destination")
        counts_by_pillar[pil] = counts_by_pillar.get(pil, 0) + 1

    remaining_by_pillar: Dict[str, int] = {}
    for pil, q in quotas.items():
        remaining_by_pillar[pil] = max(0, int(q) - counts_by_pillar.get(pil, 0))

    total_today = len(posts_today)
    remaining_total = max(0, daily_kpi - total_today)

    return {
        "date": today,
        "page_id": page_id,
        "page_name": page_cfg.get("page_name", PAGE_NAME),
        "daily_kpi": daily_kpi,
        "total_published_today": total_today,
        "remaining_total_today": remaining_total,
        "quotas_by_pillar": quotas,
        "published_by_pillar": counts_by_pillar,
        "remaining_by_pillar": remaining_by_pillar,
        "next_recommended_pillar": select_next_pillar_From_counts(counts_by_pillar, quotas),
        "posts_today": posts_today,
    }


def select_next_pillar_From_counts(counts: Dict[str, int], quotas: Dict[str, int]) -> Optional[str]:
    """
    Chọn trụ cột nội dung tiếp theo theo đúng thứ tự ưu tiên 3 khung giờ vàng:
    Slot 1 (09:00): scenic_destination (bài 1)
    Slot 2 (14:30): tour_itinerary (bài 2 - 1 bài duy nhất/ngày)
    Slot 3 (20:00): scenic_destination (bài 3)
    """
    scenic_done = counts.get("scenic_destination", 0)
    tour_done = counts.get("tour_itinerary", 0)
    scenic_max = int(quotas.get("scenic_destination", 2))
    tour_max = int(quotas.get("tour_itinerary", 1))

    if scenic_done == 0 and scenic_max > 0:
        return "scenic_destination"
    if tour_done < tour_max:
        return "tour_itinerary"
    if scenic_done < scenic_max:
        return "scenic_destination"
    return None


def get_font(weight: int = 800, size: int = 36) -> ImageFont.FreeTypeFont:
    fmap = {
        400: "be-vietnam-pro-400.ttf",
        600: "be-vietnam-pro-600.ttf",
        700: "be-vietnam-pro-700.ttf",
        800: "be-vietnam-pro-800.ttf",
        900: "be-vietnam-pro-900.ttf",
    }
    fpath = FONT_DIR / fmap.get(weight, "be-vietnam-pro-800.ttf")
    if fpath.exists():
        return ImageFont.truetype(str(fpath), size)
    return ImageFont.load_default()


def ensure_clean_logo_parts() -> Tuple[Image.Image, Image.Image]:
    if CACHED_LOGO_PIN.exists() and CACHED_LOGO_TEXT.exists():
        return (
            Image.open(CACHED_LOGO_PIN).convert("RGBA"),
            Image.open(CACHED_LOGO_TEXT).convert("RGBA"),
        )
    im = Image.open(LOGO_SOURCE_PATH).convert("RGBA")
    w, h = im.size
    px = im.load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()

    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            white_dist = max(255 - r, 255 - g, 255 - b)
            if white_dist < 10:
                opx[x, y] = (r, g, b, 0)
            elif white_dist < 45:
                alpha = int((white_dist - 10) / 35.0 * 255)
                factor = max(0.15, white_dist / 255.0)
                nr = int(max(0, min(255, 255 - (255 - r) / factor)))
                ng = int(max(0, min(255, 255 - (255 - g) / factor)))
                nb = int(max(0, min(255, 255 - (255 - b) / factor)))
                opx[x, y] = (nr, ng, nb, alpha)
            else:
                opx[x, y] = (r, g, b, 255)

    pin_only = out.crop((270, 180, 495, 462))
    text_only = out.crop((98, 465, 688, 632))
    pin_only.save(str(CACHED_LOGO_PIN), "PNG")
    text_only.save(str(CACHED_LOGO_TEXT), "PNG")
    return pin_only, text_only


def create_condensed_text_img(
    text: str,
    font_weight: int,
    font_size: int,
    condense_ratio: float,
    fill: Tuple[int, int, int, int],
    shadow: bool = False,
    max_width: Optional[int] = None,
) -> Image.Image:
    font = get_font(font_weight, font_size)
    bbox = font.getbbox(text)
    tw = max(1, bbox[2] - bbox[0] + 24)
    th = max(1, bbox[3] - bbox[1] + 24)

    txt_img = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(txt_img)
    ox = -bbox[0] + 6
    oy = -bbox[1] + 6

    if shadow:
        tdraw.text((ox + 2, oy + 3), text, font=font, fill=(0, 0, 0, 135))
    tdraw.text((ox, oy), text, font=font, fill=fill)

    alpha_box = txt_img.getbbox()
    if alpha_box:
        txt_img = txt_img.crop(alpha_box)

    new_w = max(1, int(txt_img.width * condense_ratio))
    new_h = txt_img.height

    if max_width and new_w > max_width:
        scale_down = max_width / new_w
        new_w = max_width
        new_h = max(1, int(new_h * scale_down))

    return txt_img.resize((new_w, new_h), Image.Resampling.LANCZOS)


def build_transparent_brand_frame_overlay(
    highlight_tag: str,
    line1: str,
    line2: str,
    out_png_path: Path,
    w: int = 1080,
    h: int = 1920,
    grad_top_rgb: Tuple[int, int, int] = (27, 127, 61),
    grad_mid_rgb: Tuple[int, int, int] = (17, 90, 42),
    grad_bot_rgb: Tuple[int, int, int] = (8, 44, 20),
) -> Path:
    """
    Tạo lớp Frame PNG trong suốt (1080x1920) chuẩn nhận diện Vạn Dặm Trung Hoa đã chốt với anh Vincent & anh Thuật:
    - Lớp phủ màu Xanh Lá Thương Hiệu (#1B7F3D -> #082C14) chuyển sắc mượt (Smooth S-Curve Gradient Fade) từ 50% chiều cao xuống đáy 100%.
    - Hộp nhãn chữ nhật nền Trắng bo nhẹ góc 4px căn lề trái, chữ Xanh Lá đậm có dấu ':' ở cuối.
    - 2 dòng tiêu đề Hook chữ in hoa Condensed Bold màu Trắng sắc nét căn thẳng lề trái.
    - Huy hiệu Logo Pill Vạn Dặm Trung Hoa ở góc trên bên trái.
    """
    scale = w / 1080.0
    pin_only, text_only = ensure_clean_logo_parts()
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    tag_bg = (255, 255, 255, 255)
    tag_text_color = (15, 92, 42, 255)
    line1_color = (255, 255, 255, 255)
    line2_color = (255, 255, 255, 255)
    accent_dot = (249, 178, 24, 255)

    y_start = int(h * 0.64)
    grad_h = h - y_start
    strip = Image.new("RGBA", (1, grad_h))
    spx = strip.load()

    for i in range(grad_h):
        t = i / max(1, grad_h - 1)
        if t < 0.38:
            nt = t / 0.38
            s_val = nt * nt * (3.0 - 2.0 * nt)
            alpha = int(s_val * 255)
        else:
            alpha = 255
        alpha = max(0, min(255, alpha))

        if t < 0.42:
            mt = t / 0.42
            r = int(grad_top_rgb[0] + (grad_mid_rgb[0] - grad_top_rgb[0]) * mt)
            g = int(grad_top_rgb[1] + (grad_mid_rgb[1] - grad_top_rgb[1]) * mt)
            b = int(grad_top_rgb[2] + (grad_mid_rgb[2] - grad_top_rgb[2]) * mt)
        else:
            mt = (t - 0.42) / 0.58
            r = int(grad_mid_rgb[0] + (grad_bot_rgb[0] - grad_mid_rgb[0]) * mt)
            g = int(grad_mid_rgb[1] + (grad_bot_rgb[1] - grad_mid_rgb[1]) * mt)
            b = int(grad_mid_rgb[2] + (grad_bot_rgb[2] - grad_mid_rgb[2]) * mt)
        spx[0, i] = (r, g, b, alpha)

    grad_layer = strip.resize((w, grad_h), Image.Resampling.BILINEAR)
    overlay.alpha_composite(grad_layer, (0, y_start))

    draw = ImageDraw.Draw(overlay)
    left_x = int(58 * scale)
    max_content_w = w - left_x * 2

    tag_clean = highlight_tag.strip().upper()
    if not tag_clean.endswith(":"):
        tag_clean = f"{tag_clean} :"

    tag_font_size = max(14, int(39 * scale))
    tag_txt_im = create_condensed_text_img(
        text=tag_clean,
        font_weight=800,
        font_size=tag_font_size,
        condense_ratio=0.78,
        fill=tag_text_color,
        shadow=False,
    )
    pad_tx = max(6, int(16 * scale))
    pad_ty = max(4, int(10 * scale))
    box_w = tag_txt_im.width + pad_tx * 2
    box_h = tag_txt_im.height + pad_ty * 2
    tag_y = int(h * 0.768)

    draw.rounded_rectangle(
        (left_x, tag_y, left_x + box_w, tag_y + box_h),
        radius=max(2, int(4 * scale)),
        fill=tag_bg,
    )
    overlay.alpha_composite(tag_txt_im, (left_x + pad_tx, tag_y + pad_ty))

    hl_font_size = max(18, int(58 * scale))
    condense_hl = 0.74

    l1_im = create_condensed_text_img(
        text=line1.strip().upper(),
        font_weight=800,
        font_size=hl_font_size,
        condense_ratio=condense_hl,
        fill=line1_color,
        shadow=True,
        max_width=max_content_w,
    )
    line1_y = tag_y + box_h + int(22 * scale)
    overlay.alpha_composite(l1_im, (left_x, line1_y))

    l2_im = create_condensed_text_img(
        text=line2.strip().upper(),
        font_weight=800,
        font_size=hl_font_size,
        condense_ratio=condense_hl,
        fill=line2_color,
        shadow=True,
        max_width=max_content_w,
    )
    line2_y = line1_y + l1_im.height + int(14 * scale)
    overlay.alpha_composite(l2_im, (left_x, line2_y))

    top_pill_w = int(275 * scale)
    top_pill_h = int(72 * scale)
    top_x = left_x
    top_y = int(52 * scale)
    draw.rounded_rectangle(
        (top_x, top_y, top_x + top_pill_w, top_y + top_pill_h),
        radius=top_pill_h // 2,
        fill=(255, 253, 247, 242),
        outline=accent_dot,
        width=max(1, int(2.5 * scale)),
    )
    tp_h = int(top_pill_h * 0.76)
    tp_w = int(tp_h * (pin_only.width / pin_only.height))
    tp_pin = pin_only.resize((tp_w, tp_h), Image.Resampling.LANCZOS)
    overlay.alpha_composite(tp_pin, (top_x + int(16 * scale), top_y + (top_pill_h - tp_h) // 2))

    tt_w = int(top_pill_w * 0.68)
    tt_h = int(tt_w * (text_only.height / text_only.width))
    if tt_h > int(top_pill_h * 0.80):
        tt_h = int(top_pill_h * 0.80)
        tt_w = int(tt_h * (text_only.width / text_only.height))
    tt_txt = text_only.resize((tt_w, tt_h), Image.Resampling.LANCZOS)
    overlay.alpha_composite(tt_txt, (top_x + int(62 * scale), top_y + (top_pill_h - tt_h) // 2))

    overlay.save(str(out_png_path), "PNG")
    return out_png_path


def score_video_hook_visual(video_path: Path) -> float:
    """
    Chấm điểm độ hấp dẫn thị giác của 2-3 giây đầu video (Best-Shot Hook Scorer theo chỉ đạo anh Thuật):
    - Đánh giá độ bão hòa màu sắc (Saturation) của cảnh (cảnh đêm đèn lồng, kỳ quan rực rỡ, kiến trúc cổ phong).
    - Đánh giá độ tương phản và dải sáng động (Brightness Standard Deviation).
    - Phạt cảnh bị cháy sáng hoàn toàn hoặc quá tối/mờ xỉn.
    """
    try:
        from PIL import Image, ImageStat
        sample_jpg = MEDIA_DIR / f"_hook_probe_{video_path.stem}.jpg"
        cmd = [
            "ffmpeg", "-y", "-ss", "00:00:01.80", "-i", str(video_path),
            "-frames:v", "1", "-q:v", "3", str(sample_jpg),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        if r.returncode != 0 or not sample_jpg.exists():
            cmd[3] = "00:00:00.80"
            subprocess.run(cmd, capture_output=True, text=True, timeout=10)

        if not sample_jpg.exists() or sample_jpg.stat().st_size < 1000:
            return 50.0

        im = Image.open(sample_jpg)
        h, s, v = im.convert("HSV").split()
        s_mean = ImageStat.Stat(s).mean[0]
        v_std = ImageStat.Stat(v).stddev[0]
        v_mean = ImageStat.Stat(v).mean[0]
        sample_jpg.unlink(missing_ok=True)

        penalty = 0.0
        if v_mean < 30:
            penalty += (30 - v_mean) * 2.0
        elif v_mean > 235:
            penalty += (v_mean - 235) * 2.0

        score = (s_mean * 1.5) + (v_std * 1.3) - penalty
        return max(10.0, float(score))
    except Exception:
        return 60.0


def render_branded_video_and_thumbnail(
    raw_video_path: Path,
    out_video_path: Path,
    out_thumb_path: Path,
    highlight_tag: str,
    line1: str,
    line2: str,
    thumb_ss: str = "00:00:02.50",
    append_outro: bool = True,
    brand_intro_seconds: float = 5.0,
) -> bool:
    """
    Khử bản quyền video gốc (cắt bỏ rìa 6% chứa watermark/logo kênh nguồn, chỉnh tương phản/màu nhẹ,
    đổi nhịp âm thanh atempo=1.02, xóa sạch metadata gốc), đóng Frame Nhận Diện Thương Hiệu + Text Hook
    Vạn Dặm Trung Hoa CHỈ TRONG 5 GIÂY ĐẦU (mờ dần mượt ở 4.65s -> 5.0s rồi biến mất để phần còn lại là video trơn),
    trích xuất Thumbnail trong 5s đầu, sau đó tự động nối đoạn Outro CTA chính thức (5.2s) ở cuối video.
    """
    overlay_png = MEDIA_DIR / f"overlay_{out_video_path.stem}.png"
    build_transparent_brand_frame_overlay(
        highlight_tag=highlight_tag,
        line1=line1,
        line2=line2,
        out_png_path=overlay_png,
    )

    vw, vh = 1080, 1920
    try:
        pr = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(raw_video_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if pr.returncode == 0 and "x" in pr.stdout:
            vw, vh = [int(x) for x in pr.stdout.strip().split("x")[:2]]
    except Exception:
        pass

    intro_dur = max(1.0, float(brand_intro_seconds))
    fade_start = max(0.5, intro_dur - 0.35)

    if vh >= vw * 1.15:
        vf_complex = (
            "[0:v]crop=iw*0.90:ih*0.86:iw*0.05:ih*0.10,"
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,"
            "eq=contrast='if(between(t,0,2.5),1.12,1.05)':saturation='if(between(t,0,2.5),1.22,1.10)'[v_base];"
            f"[1:v]format=rgba,fade=t=out:st={fade_start:.2f}:d=0.35:alpha=1[brand_faded];"
            f"[v_base][brand_faded]overlay=0:0:eof_action=pass:enable='between(t,0,{intro_dur:.2f})'[outv]"
        )
    else:
        vf_complex = (
            "[0:v]crop=iw*0.92:ih*0.88:iw*0.04:ih*0.06[v_clean];"
            "[v_clean]split=2[v_bg][v_fg];"
            "[v_bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=22:2,eq=brightness=-0.05:saturation=0.95[bg];"
            "[v_fg]scale=1080:1350:force_original_aspect_ratio=decrease,eq=contrast='if(between(t,0,2.5),1.12,1.05)':saturation='if(between(t,0,2.5),1.22,1.10)'[fg];"
            "[bg][fg]overlay=(W-w)/2:140[v_base];"
            f"[1:v]format=rgba,fade=t=out:st={fade_start:.2f}:d=0.35:alpha=1[brand_faded];"
            f"[v_base][brand_faded]overlay=0:0:eof_action=pass:enable='between(t,0,{intro_dur:.2f})'[outv]"
        )

    body_vid_path = MEDIA_DIR / f"_body_{out_video_path.name}" if (append_outro and OFFICIAL_OUTRO_MP4.exists()) else out_video_path

    has_audio = False
    try:
        pa = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(raw_video_path)],
            capture_output=True, text=True, timeout=8
        )
        if pa.returncode == 0 and "audio" in pa.stdout.lower():
            has_audio = True
    except Exception:
        pass

    use_whoosh = OFFICIAL_HOOK_WHOOSH_MP3.exists()
    input_args = [
        "ffmpeg", "-y",
        "-i", str(raw_video_path),
        "-loop", "1", "-t", f"{intro_dur + 0.1:.2f}", "-i", str(overlay_png),
    ]
    if use_whoosh:
        input_args.extend(["-i", str(OFFICIAL_HOOK_WHOOSH_MP3)])

    if has_audio and use_whoosh:
        full_filter = vf_complex + ";[0:a]atempo=1.02,volume=1.02[a_raw];[2:a]volume=0.40[a_sfx];[a_raw][a_sfx]amix=inputs=2:duration=first:weights=1 0.7[outa]"
        audio_maps = ["-map", "[outa]"]
    elif not has_audio and use_whoosh:
        full_filter = vf_complex + ";[2:a]volume=0.50,apad=whole_dur=15[outa]"
        audio_maps = ["-map", "[outa]"]
    else:
        full_filter = vf_complex
        audio_maps = ["-map", "0:a?", "-af", "atempo=1.02,volume=1.05"]

    cmd = [
        *input_args,
        "-filter_complex", full_filter,
        "-map", "[outv]",
        *audio_maps,
        "-map_metadata", "-1",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(body_vid_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if res.returncode != 0 or not body_vid_path.exists() or body_vid_path.stat().st_size < 20000:
        print(f"[render_branded_video_and_thumbnail] FFmpeg error: {res.stderr[-500:]}", file=sys.stderr)
        return False

    thumb_cmd = [
        "ffmpeg", "-y",
        "-ss", thumb_ss,
        "-i", str(body_vid_path),
        "-frames:v", "1",
        "-q:v", "2",
        str(out_thumb_path),
    ]
    subprocess.run(thumb_cmd, capture_output=True, text=True, timeout=30)
    if not out_thumb_path.exists() or out_thumb_path.stat().st_size < 5000:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "00:00:00.20", "-i", str(body_vid_path), "-frames:v", "1", "-q:v", "2", str(out_thumb_path)],
            capture_output=True,
            text=True,
            timeout=30,
        )

    # Tự động nối đoạn Outro CTA chính thức (5.2s - Mouse Click Follow + Bell Ding Nhắn tin) vào cuối video
    if append_outro and OFFICIAL_OUTRO_MP4.exists() and body_vid_path != out_video_path:
        concat_cmd = [
            "ffmpeg", "-y",
            "-i", str(body_vid_path),
            "-i", str(OFFICIAL_OUTRO_MP4),
            "-filter_complex",
            "[0:v]fps=30,scale=1080:1920,setsar=1[v0];"
            "[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a0];"
            "[1:v]fps=30,scale=1080:1920,setsar=1[v1];"
            "[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(out_video_path),
        ]
        rc_concat = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=180)
        if rc_concat.returncode != 0 or not out_video_path.exists() or out_video_path.stat().st_size < 20000:
            shutil.copy2(body_vid_path, out_video_path)
        try:
            body_vid_path.unlink(missing_ok=True)
        except Exception:
            pass

    try:
        overlay_png.unlink(missing_ok=True)
    except Exception:
        pass
    return out_video_path.exists()


def get_vandam_page_token(target_page_id: str = PAGE_ID) -> str:
    for sp_path in (DATA_DIR / "clients" / "client_pages_tokens.json", SERVER_DIR / "fb_seeding_pages.json"):
        if sp_path.exists():
            data = json.loads(sp_path.read_text(encoding="utf-8"))
            pages = data if isinstance(data, list) else data.get("pages", [])
            for p in pages:
                if str(p.get("id") or p.get("page_id")) == str(target_page_id):
                    tk = str(p.get("access_token") or p.get("token") or "")
                    if tk:
                        return tk
    return ""


def publish_video_to_van_dam_trung_hoa(
    video_path: Path,
    thumb_path: Optional[Path],
    title: str,
    caption: str,
    pillar: str = "scenic_destination",
    highlight_tag: str = "",
    line1: str = "",
    line2: str = "",
    target_page_id: str = PAGE_ID,
    target_page_name: str = PAGE_NAME,
    target_page_slug: str = PAGE_SLUG,
    enforce_quota: bool = True,
    source_video_id: str = "",
    drive_folder_path: str = "",
    drive_source_ids: Optional[List[str]] = None,
    approved_by: str = "",
    draft_id: str = "",
) -> Dict[str, Any]:
    """
    Đăng Video Reels đã gắn Frame Nhận Diện Thương Hiệu kèm Thumbnail chuẩn lên Fanpage
    trong Hệ sinh thái Du lịch Trung Quốc (mặc định: Vạn Dặm Trung Hoa - 668839076903535),
    đồng thời kiểm soát hạn mức 3 bài/ngày (2 Cảnh điểm + 1 Tour tuyến).
    """
    if enforce_quota:
        stats = get_today_page_stats(target_page_id)
        if stats["remaining_total_today"] <= 0:
            return {
                "ok": False,
                "reason": "daily_kpi_reached",
                "error": f"Page {target_page_name} đã đạt đủ định mức {stats['daily_kpi']}/{stats['daily_kpi']} bài trong ngày {stats['date']}.",
                "stats": stats,
            }
        rem_pillar = stats["remaining_by_pillar"].get(pillar, 0)
        if rem_pillar <= 0:
            return {
                "ok": False,
                "reason": "pillar_quota_reached",
                "error": (
                    f"Trụ cột '{pillar}' trên Page {target_page_name} đã đủ định mức hôm nay "
                    f"({stats['published_by_pillar'].get(pillar, 0)}/{stats['quotas_by_pillar'].get(pillar, 0)}). "
                    f"Trụ cột tiếp theo cần đăng: '{stats['next_recommended_pillar']}'."
                ),
                "stats": stats,
            }

    page_token = get_vandam_page_token(target_page_id)
    if not page_token:
        return {"ok": False, "error": f"Không tìm thấy Page Access Token của Fanpage {target_page_name} ({target_page_id})."}

    url = f"https://graph-video.facebook.com/v21.0/{target_page_id}/videos"
    data = {
        "access_token": page_token,
        "title": title[:240],
        "description": caption,
    }
    try:
        with httpx.Client(timeout=300, trust_env=False) as client:
            with open(video_path, "rb") as vf:
                files: Dict[str, Any] = {"source": (video_path.name, vf, "video/mp4")}
                if thumb_path and thumb_path.exists():
                    tf = open(thumb_path, "rb")
                    files["thumb"] = (thumb_path.name, tf, "image/jpeg")
                else:
                    tf = None
                try:
                    resp = client.post(url, data=data, files=files)
                finally:
                    if tf:
                        tf.close()

        res_json = resp.json()
        if resp.status_code == 200 and res_json.get("id"):
            vid_id = str(res_json["id"])
            pub_url = f"https://www.facebook.com/{target_page_slug}/videos/{vid_id}"

            hist = load_history()
            post_entry: Dict[str, Any] = {
                "video_id": vid_id,
                "page_id": target_page_id,
                "page_name": target_page_name,
                "pillar": pillar,
                "highlight_tag": highlight_tag,
                "line1": line1,
                "line2": line2,
                "title": title,
                "url": pub_url,
                "date": datetime.now().strftime("%Y-%m-%d"),
                "published_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
            if source_video_id:
                post_entry["source_video_id"] = str(source_video_id)
            if drive_folder_path:
                post_entry["drive_folder_path"] = str(drive_folder_path)
            if drive_source_ids:
                post_entry["drive_source_ids"] = list(drive_source_ids)
            if approved_by:
                post_entry["approved_by"] = str(approved_by)

            hist.setdefault("published_posts", []).append(post_entry)

            # CHỐT CHẶN KHỬ TRÙNG LẶP TOÀN DIỆN (Comprehensive Deduplication Guard):
            # Tự động cập nhật bản nháp đã xuất bản và hủy bỏ toàn bộ bản nháp trùng nguồn/cảnh điểm
            clean_source_ids = set()
            if source_video_id:
                clean_source_ids.add(str(source_video_id).strip())
            if drive_source_ids:
                for sid in drive_source_ids:
                    if sid:
                        clean_source_ids.add(str(sid).strip())

            norm_folder = str(drive_folder_path).strip().lower()

            for d in hist.get("pending_drafts", []):
                # 1. Bản nháp tương ứng với lần đăng này
                if draft_id and d.get("draft_id") == draft_id:
                    d["status"] = "published"
                    d["published_video_id"] = vid_id
                    d["published_url"] = pub_url
                    d["published_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                    continue

                # 2. Rà soát khử trùng lặp các bản nháp còn tồn tại
                if d.get("status") in ("pending_approval", "approved"):
                    d_source_id = str(d.get("source_video_id") or "").strip()
                    d_source_ids = set(str(sid).strip() for sid in d.get("drive_source_ids", []) if sid)
                    if d_source_id:
                        d_source_ids.add(d_source_id)

                    d_folder = str(d.get("drive_folder_path") or "").strip().lower()

                    is_dup = False
                    dup_reason = ""
                    if clean_source_ids and (clean_source_ids & d_source_ids):
                        is_dup = True
                        dup_reason = f"Trùng source video ID ({list(clean_source_ids & d_source_ids)}) với video vừa xuất bản {vid_id}"
                    elif norm_folder and d_folder and (norm_folder in d_folder or d_folder in norm_folder):
                        is_dup = True
                        dup_reason = f"Trùng cảnh điểm ({d.get('drive_folder_path')}) với video vừa xuất bản {vid_id}"

                    if is_dup:
                        d["status"] = "cancelled_due_to_duplicate_publish"
                        d["cancel_reason"] = dup_reason
                        d["cancelled_at"] = datetime.now().astimezone().isoformat(timespec="seconds")

            save_history(hist)

            try:
                import fb_seeding
                fb_seeding.spawn_auto_seeding_background(
                    target_page_id=target_page_id,
                    post_api_id=vid_id,
                    post_caption=caption,
                    target_page_name=target_page_name,
                )
            except Exception as se:
                print(f"[vandam auto_seeding] {se}", file=sys.stderr)

            zalo_rep = notify_zalo_and_telegram_on_publish(
                pub_url=pub_url,
                video_id=vid_id,
                title=title,
                pillar=pillar,
                highlight_tag=highlight_tag,
                line1=line1,
                line2=line2,
                target_page_id=target_page_id,
                target_page_name=target_page_name,
                video_path=video_path,
                thumb_path=thumb_path,
            )
            return {
                "ok": True,
                "page_id": target_page_id,
                "page_name": target_page_name,
                "pillar": pillar,
                "video_id": vid_id,
                "url": pub_url,
                "zalo_report": zalo_rep,
            }
        return {"ok": False, "error": f"Meta Graph Video API ({resp.status_code}): {res_json}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def notify_zalo_and_telegram_on_publish(
    pub_url: str,
    video_id: str,
    title: str,
    pillar: str = "scenic_destination",
    highlight_tag: str = "",
    line1: str = "",
    line2: str = "",
    target_page_id: str = PAGE_ID,
    target_page_name: str = PAGE_NAME,
    video_path: Optional[Path] = None,
    thumb_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Tự động gửi báo cáo kèm link bài đăng vào nhóm Zalo [Xây Page] Du Lịch - Mr Thuật (6175096079345653680)
    tag trực tiếp anh Nguyễn Tá Thuật (2954935136687315712) qua tài khoản Zalo Mỹ Linh (420e5f8958cc),
    đồng thời báo cáo về Telegram cho Anh Vincent (1864243614).
    """
    import asyncio
    cfg = load_config()
    if not cfg.get("zalo_report_enabled", True):
        return {"ok": False, "reason": "zalo_report_disabled"}

    group_id = str(cfg.get("zalo_report_group_id") or ZALO_REPORT_GROUP_ID).strip()
    client_uid = str(cfg.get("zalo_client_uid") or ZALO_CLIENT_UID).strip()
    client_name = str(cfg.get("zalo_client_name") or ZALO_CLIENT_NAME).strip()
    conn_id = str(cfg.get("zalo_connection_id") or ZALO_CONNECTION_ID).strip()
    tg_chat_id = str(cfg.get("telegram_report_chat_id") or TELEGRAM_REPORT_CHAT_ID).strip()

    stats = get_today_page_stats(target_page_id)
    pub_today = stats.get("total_published_today") or stats.get("published_total_today") or 1
    daily_kpi = stats.get("daily_kpi", 3)

    pillar_label = (
        "Tour tuyến & Lịch trình Khám phá"
        if pillar == "tour_itinerary"
        else "Cảnh điểm & Kỳ quan Trung Hoa"
    )
    hook_clean = f"{line1} - {line2}".strip(" -") if (line1 or line2) else title
    hook_clean = re.sub(r"[!！*`]+", "", hook_clean).strip()
    title_clean = re.sub(r"[!！*`]+", "", str(title or "")).strip()

    mention_tok = f"@{client_name}"
    zalo_msg = (
        f"{mention_tok} Dạ anh Thuật ơi, em gửi anh báo cáo bài đăng Video Reels mới trên Fanpage {target_page_name} ạ:\n"
        f"📌 Chuyên mục: {pillar_label}\n"
        f"🎬 Nội dung: {hook_clean or title_clean}\n"
        f"📊 Tiến độ hôm nay: {pub_today}/{daily_kpi} bài\n"
        f"🔗 Link bài viết: {pub_url}\n"
        f"Anh Thuật bấm vào link trên để xem trực tiếp bài đăng trên Page nhé ạ."
    )
    # Không dùng dấu chấm than trên Zalo cá nhân theo quy chuẩn hệ thống
    zalo_msg = re.sub(r"[!！]+", "", zalo_msg).strip()

    zalo_ok = False
    zalo_err = ""
    try:
        if str(SERVER_DIR) not in sys.path:
            sys.path.insert(0, str(SERVER_DIR))
        import zalo_cli

        conns = zalo_cli.connections()
        conn, pick_err = zalo_cli.pick_connection(conns, conn_id)
        if not conn and conns:
            conn = next((c for c in conns if "linh" in str(c.get("label", "")).lower()), conns[0])
        if not conn:
            zalo_err = pick_err or "Không tìm thấy kết nối Zalo đang bật"
        else:
            utf16_len = len(mention_tok.encode("utf-16-le")) // 2
            mention_spec = f"0:{client_uid}:{utf16_len}"

            async def _do_send_zalo() -> Tuple[bool, Any, str]:
                ok1, data1, err1 = await zalo_cli.run_cli(
                    conn,
                    ["msg", "send"],
                    [group_id, zalo_msg],
                    ["-t", "1", "--mention", mention_spec],
                    timeout=45,
                )
                if ok1 or zalo_cli.is_timeout(err1):
                    return ok1, data1, err1
                return await zalo_cli.run_cli(
                    conn,
                    ["msg", "send"],
                    [group_id, zalo_msg],
                    ["-t", "1"],
                    timeout=45,
                )

            zalo_ok, _, zalo_err = asyncio.run(_do_send_zalo())
    except Exception as ze:
        zalo_err = str(ze)
        print(f"[vandam zalo_report] {ze}", file=sys.stderr)

    tg_ok = False
    if tg_chat_id:
        try:
            tg_msg = (
                f"✅ ĐÃ TỰ ĐỘNG XUẤT BẢN REELS LÊN VẠN DẶM TRUNG HOA\n"
                f"📌 Fanpage: {target_page_name}\n"
                f"🎯 Trụ cột: {pillar_label} ({pub_today}/{daily_kpi} bài hôm nay)\n"
                f"🎬 Tiêu đề Frame: {hook_clean or title_clean}\n"
                f"🔗 Link bài đăng: {pub_url}\n"
                f"💬 Nhóm Zalo [Xây Page] Du Lịch - Mr Thuật: {'Đã gửi báo cáo kèm link' if zalo_ok else f'Lỗi gửi ({zalo_err})'}"
            )
            media_to_send: Optional[Path] = None
            if thumb_path and Path(thumb_path).is_file():
                media_to_send = Path(thumb_path)
            elif video_path and Path(video_path).is_file() and Path(video_path).stat().st_size <= 48 * 1024 * 1024:
                media_to_send = Path(video_path)
            elif CACHED_LOGO_TEXT.is_file():
                media_to_send = CACHED_LOGO_TEXT

            if media_to_send:
                for _port in (7777, 8000):
                    try:
                        r_f = httpx.post(
                            f"http://127.0.0.1:{_port}/telegram/send-file",
                            json={
                                "chat_id": tg_chat_id,
                                "path": str(media_to_send.resolve()),
                                "caption": tg_msg[:980],
                            },
                            timeout=60,
                        )
                        if r_f.status_code == 200:
                            rj = r_f.json()
                            if rj.get("ok"):
                                tg_ok = True
                                break
                    except Exception as e_post:
                        print(f"[vandam tg_send_file {_port}] {e_post}", file=sys.stderr)

            # Fallback direct sendMessage via Telegram Bot API if send-file did not succeed
            if not tg_ok:
                fb_bot_cfg = SERVER_DIR / "fb_group_curator_config.json"
                if fb_bot_cfg.exists():
                    try:
                        with open(fb_bot_cfg, "r", encoding="utf-8") as f_cfg:
                            _tok = json.load(f_cfg).get("telegram_bot_token")
                        if _tok:
                            httpx.post(
                                f"https://api.telegram.org/bot{_tok}/sendMessage",
                                json={"chat_id": tg_chat_id, "text": tg_msg},
                                timeout=15,
                            )
                            tg_ok = True
                    except Exception as _fb_err:
                        print(f"[vandam tg_fallback] {_fb_err}", file=sys.stderr)
        except Exception as te:
            print(f"[vandam telegram_report] {te}", file=sys.stderr)

    return {
        "ok": zalo_ok,
        "zalo_group_id": group_id,
        "zalo_group_name": cfg.get("zalo_report_group_name", ZALO_REPORT_GROUP_NAME),
        "zalo_client_uid": client_uid,
        "zalo_error": zalo_err,
        "telegram_ok": tg_ok,
    }


def send_draft_video_to_telegram_for_approval(
    draft: Dict[str, Any],
    slot_time_str: str = "",
) -> Dict[str, Any]:
    """
    Gửi file video nháp (.mp4) + thông tin tiêu đề/caption vào Telegram của Anh Vincent (chat_id: 1864243614)
    để Anh Vincent xem và duyệt trước khi hệ thống đẩy vào nhóm Zalo [Xây Page] Du Lịch - Mr Thuật.
    """
    cfg = load_config()
    tg_chat_id = str(cfg.get("telegram_report_chat_id") or TELEGRAM_REPORT_CHAT_ID).strip()
    draft_id = str(draft.get("draft_id") or f"draft_{int(time.time())}")
    vid_path = Path(str(draft.get("video_path") or ""))
    if not vid_path.exists():
        return {"ok": False, "error": f"Không tìm thấy file video nháp: {vid_path}"}

    pillar = str(draft.get("pillar") or "scenic_destination")
    pillar_label = (
        "Tour tuyến & Lịch trình Khám phá"
        if pillar == "tour_itinerary"
        else "Cảnh điểm & Kỳ quan Trung Hoa"
    )
    line1 = str(draft.get("line1") or "")
    line2 = str(draft.get("line2") or "")
    title = str(draft.get("title") or "")
    caption = str(draft.get("caption") or "")
    slot_label = slot_time_str or str(draft.get("target_slot_time") or "khung giờ vàng")

    hook_clean = f"{line1} - {line2}".strip(" -") if (line1 or line2) else title
    hook_clean = re.sub(r"[!！*`—]+", "", hook_clean).strip()
    cap_preview = re.sub(r"[!！*`—]+", "", caption).strip()

    if not cfg.get("require_zalo_approval", False):
        tg_caption = (
            f"🎬 [VIDEO DỰNG SẴN CHỜ GIỜ VÀNG] VẠN DẶM TRUNG HOA\n"
            f"⏰ Khung đăng dự kiến: {slot_label} ({pillar_label})\n"
            f"📌 Tiêu đề Frame: {hook_clean}\n"
            f"🆔 Mã sản xuất: {draft_id}\n\n"
            f"📝 Caption bài đăng:\n{cap_preview[:650]}\n\n"
            f"🚀 Hệ thống đã dựng sẵn hoàn chỉnh 100% và sẽ tự động xuất bản lên Page lúc {slot_label} ạ."
        )
    else:
        tg_caption = (
            f"🎬 [DUYỆT TRƯỚC TRÊN TELEGRAM] VIDEO NHÁP VẠN DẶM TRUNG HOA\n"
            f"⏰ Khung đăng dự kiến: {slot_label} ({pillar_label})\n"
            f"📌 Tiêu đề khung: {hook_clean}\n"
            f"🆔 Mã nháp: {draft_id}\n\n"
            f"📝 Caption dự kiến:\n{cap_preview[:650]}\n\n"
            f"👉 Anh Vincent xem video nếu ưng ý nhắn 'Gửi Zalo' để em bắn sang nhóm [Xây Page] Du Lịch - Mr Thuật nhé ạ."
        )

    file_ok = False
    file_err = ""
    if tg_chat_id:
        for _port in (7777, 8000):
            try:
                r_f = httpx.post(
                    f"http://127.0.0.1:{_port}/telegram/send-file",
                    json={
                        "chat_id": tg_chat_id,
                        "path": str(vid_path.resolve()),
                        "caption": tg_caption[:950],
                    },
                    timeout=90.0,
                )
                if r_f.status_code == 200:
                    rj = r_f.json()
                    if rj.get("ok"):
                        file_ok = True
                        break
                    file_err = str(rj)[:240]
                    break
            except Exception as e_tg:
                file_err = str(e_tg)
                continue

    draft["telegram_sent_for_approval"] = file_ok
    draft["telegram_sent_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    if slot_time_str:
        draft["target_slot_time"] = slot_time_str

    return {
        "ok": file_ok,
        "telegram_file_ok": file_ok,
        "error": file_err,
        "draft_id": draft_id,
    }


def send_draft_video_to_zalo_for_approval(
    draft: Dict[str, Any],
    slot_time_str: str = "",
    video_only: bool = False,
) -> Dict[str, Any]:
    """
    Gửi file video nháp (.mp4) + thông tin tiêu đề/caption vào nhóm Zalo [Xây Page] Du Lịch - Mr Thuật (6175096079345653680)
    trước 1 tiếng để anh Nguyễn Tá Thuật (2954935136687315712) hoặc chị Lê Thanh (5955152847992456870) duyệt trước khi đăng.
    """
    import asyncio

    cfg = load_config()
    group_id = str(cfg.get("zalo_report_group_id") or ZALO_REPORT_GROUP_ID).strip()
    client_uid = str(cfg.get("zalo_client_uid") or ZALO_CLIENT_UID).strip()
    client_name = str(cfg.get("zalo_client_name") or ZALO_CLIENT_NAME).strip()
    le_thanh_uid = str(cfg.get("zalo_le_thanh_uid") or ZALO_LE_THANH_UID).strip()
    le_thanh_name = str(cfg.get("zalo_le_thanh_name") or ZALO_LE_THANH_NAME).strip()
    conn_id = str(cfg.get("zalo_connection_id") or ZALO_CONNECTION_ID).strip()
    tg_chat_id = str(cfg.get("telegram_report_chat_id") or TELEGRAM_REPORT_CHAT_ID).strip()

    draft_id = str(draft.get("draft_id") or f"draft_{int(time.time())}")
    vid_path = Path(str(draft.get("video_path") or ""))
    if not vid_path.exists():
        return {"ok": False, "error": f"Không tìm thấy file video nháp: {vid_path}"}

    pillar = str(draft.get("pillar") or "scenic_destination")
    pillar_label = (
        "Tour tuyến & Lịch trình Khám phá"
        if pillar == "tour_itinerary"
        else "Cảnh điểm & Kỳ quan Trung Hoa"
    )
    line1 = str(draft.get("line1") or "")
    line2 = str(draft.get("line2") or "")
    title = str(draft.get("title") or "")
    caption = str(draft.get("caption") or "")
    slot_label = slot_time_str or str(draft.get("target_slot_time") or "khung giờ vàng")

    hook_clean = f"{line1} - {line2}".strip(" -") if (line1 or line2) else title
    hook_clean = re.sub(r"[!！*`—]+", "", hook_clean).strip()
    cap_preview = re.sub(r"[!！*`—]+", "", caption).strip()

    # 1. Copy video sang thư mục outbox cô lập của Zalo Mỹ Linh để gửi qua MCP javis_run_tool -> zalo-my-linh__zalo_send_file
    outbox_dir = SERVER_DIR / "connector-home" / "zalo-my-linh-a50935" / ".zalo-agent-cli" / "outbox"
    outbox_vid_path = outbox_dir / f"vandam_{draft_id}.mp4"
    video_sent_ok = False
    video_err = ""
    try:
        outbox_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(vid_path, outbox_vid_path)

        token_file = SERVER_DIR / ".hub_token"
        token = token_file.read_text(encoding="utf-8").strip() if token_file.exists() else ""
        if not token:
            if str(SERVER_DIR) not in sys.path:
                sys.path.insert(0, str(SERVER_DIR))
            import mcp_hub
            token = mcp_hub.hub_token()

        rpc_payload = {
            "jsonrpc": "2.0",
            "id": int(time.time()),
            "method": "tools/call",
            "params": {
                "name": "javis_run_tool",
                "arguments": {
                    "name": "zalo-my-linh__zalo_send_file",
                    "args": {
                        "threadId": group_id,
                        "paths": [str(outbox_vid_path.resolve())],
                        "threadType": 1,
                        "caption": "",
                    },
                },
            },
        }
        for _port in (7777, 8000):
            try:
                r_mcp = httpx.post(
                    f"http://127.0.0.1:{_port}/hub/mcp",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "X-Javis-Mode": "full",
                        "X-Javis-Vault": str(ROOT_DIR / "brains" / "Brain Default"),
                    },
                    json=rpc_payload,
                    timeout=115.0,
                )
                if r_mcp.status_code == 200:
                    resp_json = r_mcp.json()
                    content_items = ((resp_json.get("result") or {}).get("content") or [])
                    txt_out = " ".join(str(x.get("text") or "") for x in content_items if isinstance(x, dict))
                    if '"success":true' in txt_out.lower().replace(" ", "") or '"sent":1' in txt_out.lower().replace(" ", ""):
                        video_sent_ok = True
                    else:
                        video_err = txt_out[:240]
                    break
            except Exception as he:
                if not video_err:
                    video_err = str(he)
                continue
    except Exception as e_mcp:
        video_err = str(e_mcp)
    finally:
        try:
            if outbox_vid_path.exists():
                outbox_vid_path.unlink()
        except Exception:
            pass

    # 2. Gửi tin nhắn văn bản tag cả anh Nguyễn Tá Thuật và chị Lê Thanh Du Lịch xin duyệt
    # Ràng buộc an toàn: Chỉ gửi tin nhắn chữ khi gửi file video thành công (video_sent_ok == True)
    # và chưa gửi tin nhắn chữ trước đó (hoặc không bật cờ video_only)
    already_sent_msg = bool(draft.get("zalo_msg_sent"))
    msg_sent_ok = already_sent_msg
    msg_err = ""

    if not video_sent_ok:
        msg_err = f"Đã chặn gửi tin nhắn chữ vì gửi file video lỗi: {video_err}"
    elif not video_only and not already_sent_msg:
        tok1 = f"@{client_name}"
        tok2 = f"@{le_thanh_name}"
        zalo_msg = (
            f"{tok1} {tok2} Dạ anh Thuật và chị Lê Thanh ơi, em gửi trước video Reels dự kiến đăng khung {slot_label} "
            f"trên Fanpage {PAGE_NAME} để anh chị xem và duyệt trước 1 tiếng ạ:\n"
            f"📌 Chuyên mục: {pillar_label}\n"
            f"🎬 Tiêu đề khung: {hook_clean}\n"
            f"📝 Nội dung caption dự kiến:\n{cap_preview}\n\n"
            f"⏳ Anh Thuật hoặc chị Lê Thanh xem nếu ưng ý thì nhắn Duyệt hoặc Ok đăng trong nhóm để hệ thống lên bài đúng khung giờ nhé ạ."
        )
        zalo_msg = re.sub(r"[!！*`—]+", "", zalo_msg).strip()

        try:
            if str(SERVER_DIR) not in sys.path:
                sys.path.insert(0, str(SERVER_DIR))
            import zalo_cli

            conns = zalo_cli.connections()
            conn, pick_err = zalo_cli.pick_connection(conns, conn_id)
            if not conn and conns:
                conn = next((c for c in conns if "linh" in str(c.get("label", "")).lower()), conns[0])
            if not conn:
                msg_err = pick_err or "Không tìm thấy kết nối Zalo đang bật"
            else:
                pos1 = 0
                len1 = len(tok1.encode("utf-16-le")) // 2
                pos2 = len((tok1 + " ").encode("utf-16-le")) // 2
                len2 = len(tok2.encode("utf-16-le")) // 2
                spec1 = f"{pos1}:{client_uid}:{len1}"
                spec2 = f"{pos2}:{le_thanh_uid}:{len2}"

                async def _do_send_approval_msg() -> Tuple[bool, Any, str]:
                    ok1, data1, err1 = await zalo_cli.run_cli(
                        conn,
                        ["msg", "send"],
                        [group_id, zalo_msg],
                        ["-t", "1", "--mention", spec1, spec2],
                        timeout=45,
                    )
                    if ok1 or zalo_cli.is_timeout(err1):
                        return ok1, data1, err1
                    return await zalo_cli.run_cli(
                        conn,
                        ["msg", "send"],
                        [group_id, zalo_msg],
                        ["-t", "1"],
                        timeout=45,
                    )

                msg_sent_ok, _, msg_err = asyncio.run(_do_send_approval_msg())
        except Exception as ze:
            msg_err = str(ze)

    draft["zalo_sent_for_approval"] = bool(video_sent_ok and msg_sent_ok)
    draft["zalo_video_sent"] = video_sent_ok
    draft["zalo_msg_sent"] = msg_sent_ok
    draft["zalo_sent_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    draft["zalo_sent_ts"] = time.time()
    if slot_time_str:
        draft["target_slot_time"] = slot_time_str

    # 3. Báo cáo về Telegram cho Anh Vincent
    tg_ok = False
    if tg_chat_id:
        try:
            tg_text = (
                f"📤 {'ĐÃ GỬI VIDEO NHÁP VÀO ZALO CHỜ KHÁCH DUYỆT' if video_sent_ok else 'CẢNH BÁO LỖI GỬI VIDEO NHÁP VÀO ZALO'}\n"
                f"📌 Fanpage: {PAGE_NAME}\n"
                f"⏰ Khung đăng dự kiến: {slot_label} ({pillar_label})\n"
                f"🎬 Tiêu đề: {hook_clean}\n"
                f"🆔 Mã nháp: {draft_id}\n"
                f"💬 Nhóm Zalo [Xây Page] Du Lịch - Mr Thuật: "
                f"{'Đã gửi file Video + Tag anh Thuật & chị Lê Thanh chờ duyệt' if (video_sent_ok and msg_sent_ok) else f'Video={video_sent_ok} ({video_err}), Msg={msg_sent_ok} ({msg_err})'}\n"
                f"🔒 Trạng thái: Khóa chờ anh Thuật hoặc chị Lê Thanh nhắn Duyệt mới đăng lên Page."
            )
            for _port in (7777, 8000):
                try:
                    r_tg = httpx.post(
                        f"http://127.0.0.1:{_port}/telegram/send-message",
                        json={"chat_id": tg_chat_id, "text": tg_text},
                        timeout=15,
                    )
                    if r_tg.status_code == 200:
                        tg_ok = True
                        break
                except Exception:
                    continue
        except Exception:
            pass

    return {
        "ok": bool(video_sent_ok and msg_sent_ok),
        "video_sent_ok": video_sent_ok,
        "video_error": video_err,
        "msg_sent_ok": msg_sent_ok,
        "msg_error": msg_err,
        "telegram_ok": tg_ok,
        "draft_id": draft_id,
    }


_APPROVAL_POSITIVE_RE = re.compile(
    r"\b("
    r"duyệt|duyet|ok\s+đăng|oke\s+đăng|ok\s+dang|oke\s+dang|"
    r"đăng\s+đi|dang\s+di|đăng\s+nhé|dang\s+nhe|đăng\s+luôn|dang\s+luon|"
    r"up\s+đi|up\s+di|up\s+nhé|up\s+nhe|up\s+luôn|up\s+luon|"
    r"chốt\s+đăng|chot\s+dang|duyệt\s+nhé|duyet\s+nhe|duyệt\s+em|duyet\s+em|"
    r"cho\s+lên\s+đi|lên\s+bài\s+đi"
    r")\b",
    re.IGNORECASE,
)

_APPROVAL_NEGATIVE_RE = re.compile(
    r"\b("
    r"chưa\s+được|chua\s+duoc|chưa\s+ổn|chua\s+on|chưa\s+đăng|chua\s+dang|"
    r"không\s+đăng|khong\s+dang|đừng\s+đăng|dung\s+dang|khoan|từ\s+từ|"
    r"sửa\s+lại|sua\s+lai|làm\s+lại|lam\s+lai|lỗi|không\s+có\s+thoại|"
    r"đổi\s+cảnh|doi\s+canh|thay\s+cảnh|thay\s+canh|đổi\s+thành|doi\s+thanh|"
    r"cắt\s+bỏ|cat\s+bo|bỏ\s+đoạn|bo\s+doan|còn\s+thoại|con\s+thoai"
    r")\b",
    re.IGNORECASE,
)


def check_and_sync_zalo_approvals(hist: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Quét tin nhắn mới trong nhóm Zalo [Xây Page] Du Lịch - Mr Thuật (6175096079345653680)
    từ anh Nguyễn Tá Thuật (2954935136687315712), chị Lê Thanh (5955152847992456870) hoặc anh Phan Anh (366383712856596503).
    Nếu có tin nhắn xác nhận Duyệt sau thời điểm gửi bản nháp (zalo_sent_ts), tự động chuyển trạng thái bản nháp sang 'approved'.
    """
    import sqlite3

    pending = [
        d for d in hist.get("pending_drafts", [])
        if d.get("status") == "pending_approval" and d.get("zalo_sent_for_approval")
    ]
    if not pending:
        return []

    cfg = load_config()
    group_id = str(cfg.get("zalo_report_group_id") or ZALO_REPORT_GROUP_ID).strip()
    approver_map = {
        str(ZALO_CLIENT_UID): ZALO_CLIENT_NAME,
        str(ZALO_LE_THANH_UID): ZALO_LE_THANH_NAME,
        str(ZALO_VINCENT_UID): ZALO_VINCENT_NAME,
    }
    for ap in cfg.get("zalo_approvers") or []:
        if isinstance(ap, dict) and ap.get("uid"):
            approver_map[str(ap["uid"]).strip()] = str(ap.get("name") or "Người duyệt").strip()

    min_sent_ts = min(float(d.get("zalo_sent_ts") or 0) for d in pending)
    if min_sent_ts <= 0:
        return []

    candidate_msgs: List[Dict[str, Any]] = []

    # Nguồn 1: history.jsonl của Zalo Mỹ Linh
    if ZALO_MYLINH_HISTORY_JSONL.exists():
        try:
            lines = ZALO_MYLINH_HISTORY_JSONL.read_text(encoding="utf-8", errors="ignore").splitlines()
            for line in lines[-250:]:
                if group_id not in line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if str(obj.get("threadId") or "") != group_id:
                    continue
                sender_id = str(obj.get("senderId") or "").strip()
                if sender_id not in approver_map:
                    continue
                ts_ms = float(obj.get("timestamp") or 0)
                ts_sec = ts_ms / 1000.0 if ts_ms > 1e11 else ts_ms
                if ts_sec <= min_sent_ts:
                    continue
                txt = str(obj.get("text") or "").strip()
                if txt:
                    candidate_msgs.append(
                        {
                            "sender_id": sender_id,
                            "sender_name": approver_map[sender_id],
                            "text": txt,
                            "ts": ts_sec,
                        }
                    )
        except Exception:
            pass

    # Nguồn 2: customer_conversations.sqlite3
    if CUSTOMER_DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(CUSTOMER_DB_PATH))
            c = conn.cursor()
            c.execute(
                """
                SELECT m.sender_id, m.sender_name, m.text, m.created_at
                FROM messages m
                JOIN conversations conv ON m.conversation_id = conv.id
                WHERE conv.external_chat_id = ? AND m.created_at > ?
                ORDER BY m.created_at ASC
                """,
                (group_id, min_sent_ts),
            )
            for s_id, s_name, m_txt, m_ts in c.fetchall():
                sid_str = str(s_id or "").strip()
                if sid_str in approver_map and m_txt:
                    candidate_msgs.append(
                        {
                            "sender_id": sid_str,
                            "sender_name": approver_map[sid_str] or str(s_name or ""),
                            "text": str(m_txt).strip(),
                            "ts": float(m_ts or 0),
                        }
                    )
            conn.close()
        except Exception:
            pass

    if not candidate_msgs:
        return []

    candidate_msgs.sort(key=lambda x: x["ts"])
    newly_approved: List[Dict[str, Any]] = []

    for d in pending:
        d_sent_ts = float(d.get("zalo_sent_ts") or 0)
        revision_after_send = False
        approved_msg = None
        for msg in candidate_msgs:
            if msg["ts"] <= d_sent_ts:
                continue
            txt = msg["text"]
            if _APPROVAL_NEGATIVE_RE.search(txt):
                revision_after_send = True
                approved_msg = None
                continue
            if not revision_after_send and _APPROVAL_POSITIVE_RE.search(txt):
                approved_msg = msg
        if approved_msg:
            d["status"] = "approved"
            d["approved_by"] = approved_msg["sender_name"]
            d["approved_by_uid"] = approved_msg["sender_id"]
            d["approved_at"] = datetime.fromtimestamp(approved_msg["ts"]).astimezone().isoformat(timespec="seconds")
            d["approval_message"] = approved_msg["text"]
            newly_approved.append(d)

    if newly_approved:
        save_history(hist)
        tg_chat_id = str(cfg.get("telegram_report_chat_id") or TELEGRAM_REPORT_CHAT_ID).strip()
        if tg_chat_id:
            for d in newly_approved:
                try:
                    tg_msg = (
                        f"✅ ĐÃ NHẬN LỆNH DUYỆT VIDEO TRÊN NHÓM ZALO\n"
                        f"👤 Người duyệt: {d.get('approved_by')} ({d.get('approval_message')})\n"
                        f"🎬 Bản nháp: {d.get('line1')} - {d.get('line2')} ({d.get('draft_id')})\n"
                        f"⏰ Khung đăng: {d.get('target_slot_time', 'Khung giờ vàng')}\n"
                        f"🚀 Hệ thống sẽ tự động xuất bản lên Fanpage {PAGE_NAME} đúng khung giờ."
                    )
                    for _port in (7777, 8000):
                        try:
                            r = httpx.post(
                                f"http://127.0.0.1:{_port}/telegram/send-message",
                                json={"chat_id": tg_chat_id, "text": tg_msg},
                                timeout=15,
                            )
                            if r.status_code == 200:
                                break
                        except Exception:
                            continue
                except Exception:
                    pass

    return newly_approved


FALLBACK_SCENIC_HOOKS: List[Dict[str, str]] = [
    {
        "tag": "KỲ QUAN ĐÊM TRUNG HOA :",
        "line1": "CHI HÀNG TỶ ĐÔ DỰNG CỔ TRẤN ĐÊM",
        "line2": "THẾ GIỚI CỔ TRANG RỰC RỠ BẠN TIN KHÔNG",
        "title": "CHI HÀNG TỶ ĐÔ DỰNG CỔ TRẤN ĐÊM RỰC RỠ | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "KỲ QUAN TRUNG HOA :",
        "line1": "TUYỆT TÁC NGHÌN NĂM BẠN ĐÃ BIẾT CHƯA",
        "line2": "CẢNH SẮC KỲ VĨ NGỠ XUYÊN KHÔNG PHIM CỔ TRANG",
        "title": "TUYỆT TÁC NGHÌN NĂM NGỠ XUYÊN KHÔNG PHIM CỔ TRANG | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "KỲ QUAN TRUNG HOA :",
        "line1": "NGỠ NGÀNG CỔ TRẤN NGÀN NĂM LÊN ĐÈN",
        "line2": "KHUNG CẢNH ĐẸP NHƯ BƯỚC RA TỪ PHIM CỔ TRANG",
        "title": "NGỠ NGÀNG CỔ TRẤN NGÀN NĂM LÊN ĐÈN RỰC RỠ | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "VĂN HÓA & CẢNH ĐIỂM :",
        "line1": "GÓC CHECK IN TRIỆU VIEW TẠI TRUNG HOA",
        "line2": "ĐỨNG VÀO LÀ CÓ NGAY BỘ ẢNH ĐỂ ĐỜI",
        "title": "GÓC CHECK IN TRIỆU VIEW ĐẸP MÊ HỒN TẠI TRUNG HOA | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "TUYỆT TÁC THIÊN NHIÊN :",
        "line1": "THIÊN ĐƯỜNG HẠ GIỚI GIỮA LÒNG TRUNG HOA",
        "line2": "NON NƯỚC HỮU TÌNH KHIẾN DU KHÁCH SAY ĐẮM",
        "title": "THIÊN ĐƯỜNG HẠ GIỚI ĐẸP QUÊN LỐI VỀ TẠI TRUNG HOA | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "KỲ QUAN ĐÊM TRUNG HOA :",
        "line1": "BỨC TRANH ĐÊM RỰC RỠ SẮC MÀU TRUNG HOA",
        "line2": "TRẢI NGHIỆM THỊ GIÁC KHÔNG THỂ RỜI MẮT",
        "title": "BỨC TRANH ĐÊM RỰC RỠ SẮC MÀU TẠI TRUNG HOA | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "VĂN HÓA & CẢNH ĐIỂM :",
        "line1": "KIẾN TRÚC ĐỘC ĐÁO CÓ MỘT KHÔNG HAI",
        "line2": "ĐIỂM ĐẾN HÚT KHÁCH BẬC NHẤT MÙA NÀY",
        "title": "KIẾN TRÚC ĐỘC ĐÁO CÓ MỘT KHÔNG HAI TẠI TRUNG HOA | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "TUYỆT TÁC THIÊN NHIÊN :",
        "line1": "MÙA ĐẸP NHẤT ĐỂ VI VU KHÁM PHÁ TRUNG HOA",
        "line2": "KHÍ HẬU MÁT LÀNH CÙNG CẢNH SẮC TUYỆT MỸ",
        "title": "MÙA ĐẸP NHẤT ĐỂ VI VU KHÁM PHÁ CẢNH SẮC TRUNG HOA | VẠN DẶM TRUNG HOA",
    },
]

FALLBACK_TOUR_HOOKS: List[Dict[str, str]] = [
    {
        "tag": "LỊCH TRÌNH TOUR TUYẾN :",
        "line1": "VI VU TRUNG HOA KHÔNG LO RÀO CẢN NGÔN NGỮ",
        "line2": "LỊCH TRÌNH TRỌN GÓI TỪ A ĐẾN Z CỰC NHÀN",
        "title": "VI VU TRUNG HOA TRỌN GÓI KHÔNG LO NGÔN NGỮ | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "CẨM NANG TOUR TRUNG HOA :",
        "line1": "BÍ KÍP ĐI TOUR TRUNG QUỐC VUI HẾT NẤC",
        "line2": "ĂN NGON Ở ĐẸP CHECK IN TRỌN ĐIỂM HOT",
        "title": "BÍ KÍP ĐI TOUR TRUNG QUỐC TRỌN GÓI VUI HẾT NẤC | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "HÀNH TRÌNH ĐẶC SẮC :",
        "line1": "TUYẾN ĐIỂM VÀNG ĐƯỢC YÊU THÍCH NHẤT NĂM",
        "line2": "KHỞI HÀNH LIÊN TỤC DỊCH VỤ CHUẨN CHỈNH",
        "title": "TUYẾN ĐIỂM DU LỊCH TRUNG HOA ĐƯỢC YÊU THÍCH NHẤT | VẠN DẶM TRUNG HOA",
    },
    {
        "tag": "KINH NGHIỆM ĐI TOUR :",
        "line1": "LẦN ĐẦU ĐI TRUNG QUỐC CẦN CHUẨN BỊ GÌ",
        "line2": "ĐÃ CÓ VẠN DẶM TRUNG HOA LO TRỌN GÓI",
        "title": "KINH NGHIỆM ĐI DU LỊCH TRUNG QUỐC TRỌN GÓI UY TÍN | VẠN DẶM TRUNG HOA",
    },
]


def get_all_used_video_ids(hist: Dict[str, Any]) -> set[str]:
    """
    Thu thập đầy đủ CẢ video_id (bài đã đăng trên Page), source_video_id VÀ drive_source_ids (danh sách ID file Google Drive đã dùng)
    từ lịch sử published_posts, deleted_posts và pending_drafts để khóa chặn tuyệt đối việc lấy lại video đã đăng.
    """
    used: set[str] = set()
    for bucket in ("published_posts", "deleted_posts", "pending_drafts"):
        for p in hist.get(bucket, []):
            for key in ("video_id", "source_video_id"):
                val = str(p.get(key) or "").strip()
                if val:
                    used.add(val)
            for drv_id in p.get("drive_source_ids") or []:
                s_id = str(drv_id or "").strip()
                if s_id:
                    used.add(s_id)
    return used


def is_already_branded_vandam_video(v: Dict[str, Any]) -> bool:
    """
    Kiểm tra xem một video trên Fanpage có phải là video đã qua xử lý đóng khung Vạn Dặm Trung Hoa hay không,
    tránh tuyệt đối việc tải lại video đã gắn Frame đem đóng khung đè lần 2.
    """
    title_str = str(v.get("title") or "").upper()
    desc_str = str(v.get("description") or "")
    created_str = str(v.get("created_time") or "")
    if "| VẠN DẶM TRUNG HOA" in title_str or "| VẠN DẶM TRUNG HOA" in desc_str.upper():
        return True
    if "Đồng hành cùng Vạn Dặm Trung Hoa" in desc_str or "Follow kênh và nhắn tin ngay cho Vạn Dặm Trung Hoa" in desc_str:
        return True
    if created_str >= "2026-10-30":
        return True
    return False


def generate_unique_vandam_hook_and_caption(
    raw_mp4: Path,
    raw_desc: str,
    target_pillar: str,
    hist: Dict[str, Any],
) -> Dict[str, str]:
    """
    Sử dụng Grok Vision + mô tả gốc của video để biên tập bộ Hook 2 dòng (line1, line2),
    nhãn tag, tiêu đề và caption riêng biệt cho từng video, tuyệt đối không trùng lặp với các bài trước.
    """
    used_lines: set[str] = set()
    used_titles: set[str] = set()
    for p in hist.get("published_posts", []):
        l1 = str(p.get("line1") or "").strip().upper()
        l2 = str(p.get("line2") or "").strip().upper()
        tt = str(p.get("title") or "").strip().upper()
        if l1:
            used_lines.add(l1)
        if l2:
            used_lines.add(l2)
        if tt:
            used_titles.add(tt)

    valid_tags = (
        ["LỊCH TRÌNH TOUR TUYẾN :", "CẨM NANG TOUR TRUNG HOA :", "HÀNH TRÌNH ĐẶC SẮC :", "KINH NGHIỆM ĐI TOUR :"]
        if target_pillar == "tour_itinerary"
        else ["KỲ QUAN TRUNG HOA :", "KỲ QUAN ĐÊM TRUNG HOA :", "VĂN HÓA & CẢNH ĐIỂM :", "TUYỆT TÁC THIÊN NHIÊN :"]
    )

    preview_jpg = MEDIA_DIR / f"_preview_{raw_mp4.stem}.jpg"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "00:00:02.50", "-i", str(raw_mp4), "-frames:v", "1", "-q:v", "3", str(preview_jpg)],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except Exception:
        pass

    try:
        if str(SERVER_DIR) not in sys.path:
            sys.path.insert(0, str(SERVER_DIR))
        import grok_engine

        recent_hooks_str = "\n".join(f"- {x}" for x in list(used_lines)[-12:])
        pillar_desc = (
            "Tour tuyến, lịch trình khám phá, kinh nghiệm đi tour Trung Quốc trọn gói"
            if target_pillar == "tour_itinerary"
            else "Cảnh điểm kỳ quan, cổ trấn, thiên nhiên, điểm check-in đặc sắc tại Trung Quốc"
        )
        prompt = (
            f"Bạn là Giám đốc Sáng tạo & Nội dung của Fanpage du lịch 'Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín'.\n"
            f"Hãy xem khung hình video đính kèm và mô tả gốc của video: \"{raw_desc}\"\n"
            f"Chuyên mục cần viết: {pillar_desc} ({target_pillar}).\n"
            f"Danh sách các câu Hook đã dùng trước đó (TUYỆT ĐỐI KHÔNG ĐƯỢC LẶP LẠI):\n{recent_hooks_str}\n\n"
            f"QUY CHUẨN HOOK MỞ ĐẦU GIỮ CHÂN NGƯỜI XEM (Theo chuẩn Viral Video mẫu anh Thuật):\n"
            f"- Đặt tiêu đề và câu mở đầu theo công thức: CON SỐ GÂY SỐC, SỰ THẬT BẤT NGỜ hoặc CÂU HỎI KÍCH THÍCH TÒ MÒ (học theo mẫu: 'Chi 5 tỷ NDT để biến khu phố cũ thành thế giới cổ trang - bạn có tin không?').\n"
            f"- Tránh hoàn toàn cách đặt tên hành chính/giới thiệu khô khan như 'Khám phá thủ đô Bắc Kinh', 'Tham quan khu du lịch'.\n\n"
            f"Hãy trả về ĐÚNG 1 JSON hợp lệ (không bọc markdown) với các trường sau:\n"
            f"- \"tag\": Chọn 1 nhãn phù hợp nhất trong {json.dumps(valid_tags, ensure_ascii=False)}\n"
            f"- \"line1\": Dòng tiêu đề 1 in hoa (từ 24 đến 42 ký tự, nêu bật con số/nghịch lý/điểm đắt giá nhất, không dùng dấu chấm than)\n"
            f"- \"line2\": Dòng tiêu đề 2 in hoa (từ 24 đến 42 ký tự, bổ nghĩa giật hook cho dòng 1, không trùng bất kỳ câu nào đã dùng)\n"
            f"- \"title\": Tiêu đề video in hoa hấp dẫn kết thúc bằng ' | VẠN DẶM TRUNG HOA'\n"
            f"- \"lead\": Đoạn mở đầu caption (2-3 câu tự nhiên, cuốn hút, bắt đầu bằng con số hoặc câu hỏi gây tò mò, không dùng dấu *, **, ` hay ký tự gạch ngang dài em dash)\n"
        )
        img_list = [str(preview_jpg)] if preview_jpg.exists() and preview_jpg.stat().st_size > 2000 else None
        raw_resp = grok_engine.call_grok_chat(
            prompt=prompt,
            temperature=0.65,
            max_tokens=500,
            timeout=25,
            image_urls=img_list,
        )
        m = re.search(r"\{.*\}", raw_resp, re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            tag = str(parsed.get("tag") or valid_tags[0]).strip().upper()
            if not tag.endswith(":"):
                tag = f"{tag} :"
            l1 = re.sub(r"[*`!！—]+", "", str(parsed.get("line1") or "")).strip().upper()
            l2 = re.sub(r"[*`!！—]+", "", str(parsed.get("line2") or "")).strip().upper()
            tt = re.sub(r"[*`!！—]+", "", str(parsed.get("title") or "")).strip().upper()
            lead = re.sub(r"[*`—]+", "", str(parsed.get("lead") or "")).strip()
            if l1 and l2 and l1 not in used_lines and l2 not in used_lines:
                if not tt.endswith("VẠN DẶM TRUNG HOA"):
                    tt = f"{tt} | VẠN DẶM TRUNG HOA"
                caption = (
                    f"{tt}\n\n"
                    f"🔥 {lead or raw_desc[:280]}\n\n"
                    f"📌 Đồng hành cùng Vạn Dặm Trung Hoa, bạn sẽ được tư vấn lịch trình tối ưu nhất, điểm check-in đắt giá và dịch vụ trọn gói uy tín hàng đầu.\n\n"
                    f"👉 Follow kênh và nhắn tin ngay cho Vạn Dặm Trung Hoa để nhận lịch trình tour đẹp nhất mùa này nhé!\n\n"
                    f"#vandamtrunghoa #dulichtrungquoc #tourtrungquoc #khamphatrunghoa"
                )
                return {
                    "tag": tag,
                    "line1": l1[:46],
                    "line2": l2[:46],
                    "title": tt,
                    "caption": caption,
                }
    except Exception as ge:
        print(f"[generate_unique_vandam_hook_and_caption] Fallback do lỗi AI: {ge}", file=sys.stderr)
    finally:
        try:
            preview_jpg.unlink(missing_ok=True)
        except Exception:
            pass

    pool = FALLBACK_TOUR_HOOKS if target_pillar == "tour_itinerary" else FALLBACK_SCENIC_HOOKS
    chosen = next(
        (item for item in pool if item["line1"].upper() not in used_lines and item["line2"].upper() not in used_lines),
        pool[len(hist.get("published_posts", [])) % len(pool)],
    )
    clean_desc = re.sub(r"(LỊCH TRÌNH|TUYỆT TÁC).*?VẠN DẶM TRUNG HOA", "", raw_desc, flags=re.IGNORECASE).strip()
    caption = (
        f"{chosen['title']}\n\n"
        f"🔥 {clean_desc[:280] if clean_desc else 'Khung cảnh tuyệt mỹ cùng những trải nghiệm văn hóa bản địa đặc sắc luôn khiến du khách nhớ mãi trong mỗi chuyến vi vu Trung Hoa.'}\n\n"
        f"📌 Đồng hành cùng Vạn Dặm Trung Hoa, bạn sẽ được tư vấn lịch trình tối ưu nhất, điểm check-in đắt giá và dịch vụ trọn gói uy tín hàng đầu.\n\n"
        f"👉 Follow kênh và nhắn tin ngay cho Vạn Dặm Trung Hoa để nhận lịch trình tour đẹp nhất mùa này nhé!\n\n"
        f"#vandamtrunghoa #dulichtrungquoc #tourtrungquoc #khamphatrunghoa"
    )
    return {
        "tag": chosen["tag"],
        "line1": chosen["line1"],
        "line2": chosen["line2"],
        "title": chosen["title"],
        "caption": caption,
    }


def _has_published_in_window_today(posts_today: List[Dict[str, Any]], start_min: int, end_min: int) -> bool:
    """Kiểm tra xem trong khung giờ [start_min, end_min] hôm nay đã có bài đăng nào chưa để tránh đăng đúp 2 bài liên tiếp."""
    for p in posts_today:
        pub_at = str(p.get("published_at") or "")
        if "T" in pub_at:
            try:
                dt = datetime.fromisoformat(pub_at)
                mins = dt.hour * 60 + dt.minute
                if start_min <= mins <= end_min:
                    return True
            except Exception:
                pass
    return False


_DRIVE_VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm")
_DRIVE_BLACKLIST_NAMES = {"IMG_0085.MOV", "img_0085.mov"}
_DRIVE_SKIP_FOLDER_KEYWORDS = ("gặp gỡ đối tác", "gap go doi tac")


def _scan_single_drive_folder(
    client: httpx.Client,
    folder_id: str,
    root_id: str,
    path_prefix: str = "",
    depth: int = 0,
    visited: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    if visited is None:
        visited = set()
    if folder_id in visited or depth > 6:
        return []
    visited.add(folder_id)

    url = f"https://drive.google.com/embeddedfolderview?id={folder_id}#list"
    try:
        r = client.get(url)
    except Exception:
        return []

    html = r.text
    title_m = re.search(r"<title>(.*?)</title>", html, re.S)
    folder_title = title_m.group(1).strip() if title_m else folder_id
    folder_title = re.sub(r"\s*-\s*Google Drive\s*$", "", folder_title, flags=re.I).strip()
    cur_path = f"{path_prefix} / {folder_title}".strip(" /") if path_prefix else folder_title

    parts = html.split('<div class="flip-entry" id="entry-')[1:]
    videos: List[Dict[str, Any]] = []
    subfolders: List[Tuple[str, str]] = []
    for part in parts:
        eid_m = re.match(r'([a-zA-Z0-9_-]+)"', part)
        if not eid_m:
            continue
        eid = eid_m.group(1)
        t_m = re.search(r'<div class="flip-entry-title">(.*?)</div>', part, re.S)
        name = t_m.group(1).strip() if t_m else eid
        is_folder = f"drive.google.com/drive/folders/{eid}" in part or 'aria-label="Folder"' in part

        if is_folder:
            subfolders.append((eid, name))
        elif any(name.lower().endswith(ext) for ext in _DRIVE_VIDEO_EXTS):
            if name not in _DRIVE_BLACKLIST_NAMES:
                combined = f"{cur_path} {name}".lower()
                sug_pillar = (
                    "tour_itinerary"
                    if any(k in combined for k in ("lịch trình", "lich trinh", "tour", "ngày", "ngay", "hành trình"))
                    else "scenic_destination"
                )
                videos.append(
                    {
                        "file_id": eid,
                        "name": name,
                        "root_folder_id": root_id,
                        "folder_id": folder_id,
                        "folder_title": folder_title,
                        "folder_path": cur_path,
                        "suggested_pillar": sug_pillar,
                    }
                )

    for sub_id, _ in subfolders:
        videos.extend(_scan_single_drive_folder(client, sub_id, root_id, cur_path, depth + 1, visited))
    return videos


def sync_google_drive_video_catalog(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Quét và đồng bộ danh mục toàn bộ video (.mp4 / .mov) từ 5 thư mục Google Drive của khách hàng Nguyễn Tá Thuật.
    """
    if DRIVE_CATALOG_FILE.exists() and not force_refresh:
        try:
            data = json.loads(DRIVE_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("videos"):
                return data
        except Exception:
            pass

    cfg = load_config()
    root_folders = cfg.get("google_drive_folders") or GOOGLE_DRIVE_ROOT_FOLDERS
    all_videos: List[Dict[str, Any]] = []
    visited: set[str] = set()
    folder_summary: List[Dict[str, Any]] = []

    with httpx.Client(follow_redirects=True, timeout=30.0) as client:
        for fid in root_folders:
            vids = _scan_single_drive_folder(client, fid, fid, "", 0, visited)
            root_title = vids[0]["folder_path"].split(" / ")[0] if vids else fid
            folder_summary.append({"root_folder_id": fid, "root_title": root_title, "video_count": len(vids)})
            all_videos.extend(vids)

    unique: Dict[str, Dict[str, Any]] = {}
    for v in all_videos:
        unique[v["file_id"]] = v
    res = list(unique.values())
    payload = {
        "updated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "root_folders": folder_summary,
        "total": len(res),
        "videos": res,
    }
    DRIVE_CATALOG_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def download_drive_video_file(file_id: str, dest_path: Path) -> bool:
    """Tải trực tiếp file video từ Google Drive về bộ nhớ đệm DRIVE_CACHE_DIR."""
    if dest_path.exists() and dest_path.stat().st_size > 25000:
        return True
    url = f"https://drive.google.com/uc?export=download&id={file_id}"
    try:
        with httpx.Client(follow_redirects=True, timeout=120.0) as client:
            resp = client.get(url)
            if resp.status_code == 200 and b"<!DOCTYPE html>" in resp.content[:300]:
                text = resp.text
                m_uuid = re.search(r'name="uuid"\s+value="([^"]+)"', text)
                if m_uuid:
                    confirm_url = (
                        f"https://drive.usercontent.google.com/download?id={file_id}"
                        f"&export=download&confirm=t&uuid={m_uuid.group(1)}"
                    )
                    resp = client.get(confirm_url)
            if resp.status_code == 200 and len(resp.content) > 25000 and b"<!DOCTYPE html>" not in resp.content[:300]:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_bytes(resp.content)
                return True
    except Exception as e:
        print(f"[download_drive_video_file] Lỗi tải Drive file {file_id}: {e}", file=sys.stderr)
    return False


def _probe_video_duration_sec(video_path: Path) -> float:
    try:
        pr = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=12,
        )
        if pr.returncode == 0 and pr.stdout.strip():
            return float(pr.stdout.strip())
    except Exception:
        pass
    return 0.0


def select_and_prepare_drive_video(
    hist: Dict[str, Any],
    target_pillar: str,
) -> Optional[Dict[str, Any]]:
    """
    Lấy 100% nguồn video từ 5 thư mục Google Drive của khách hàng Nguyễn Tá Thuật (1.006+ video):
    - Chống trùng lặp tuyệt đối qua used_source_ids.
    - Luân phiên đa dạng vùng miền/địa danh (Vân Nam, Bắc Kinh, Quảng Tây, Trùng Khánh) để không lặp liên tiếp cùng 1 thư mục.
    - Nếu clip đơn trên Drive ngắn (< 13.5s), tự động ghép nối mượt 2-3 cảnh quay cùng thư mục địa danh thành video 15s-28s.
    """
    catalog = sync_google_drive_video_catalog(force_refresh=False)
    videos = catalog.get("videos") or []
    if not videos:
        return None

    used_ids = get_all_used_video_ids(hist)
    recent_folders: List[str] = []
    for p in hist.get("published_posts", [])[-6:]:
        fp = str(p.get("drive_folder_path") or "").strip()
        if fp:
            recent_folders.append(fp)

    valid_candidates: List[Dict[str, Any]] = []
    for v in videos:
        fid = str(v.get("file_id") or "").strip()
        fpath = str(v.get("folder_path") or "").strip()
        fname = str(v.get("name") or "").strip()
        if not fid or fid in used_ids or fname in _DRIVE_BLACKLIST_NAMES:
            continue
        if any(k in fpath.lower() for k in _DRIVE_SKIP_FOLDER_KEYWORDS):
            continue
        valid_candidates.append(v)

    if not valid_candidates:
        return None

    # Ưu tiên thư mục địa danh chưa xuất hiện trong các bài gần nhất, xoay vòng theo vùng miền
    by_folder: Dict[str, List[Dict[str, Any]]] = {}
    for v in valid_candidates:
        by_folder.setdefault(v["folder_path"], []).append(v)

    def get_macro_region(fp: str) -> str:
        fpl = (fp or "").lower()
        if "bắc kinh" in fpl or "bac kinh" in fpl:
            return "Bắc Kinh"
        if "trùng khánh" in fpl or "trung khanh" in fpl:
            return "Trùng Khánh"
        if any(k in fpl for k in ("quảng tây", "quang tay", "quế lâm", "que lam", "nam ninh", "đông hưng")):
            return "Quảng Tây"
        if any(k in fpl for k in ("lệ giang", "đại lý", "shangri", "hỷ châu", "sa khê", "lam nguyệt", "ngọc long", "balakezhong", "yila")):
            return "Tây Bắc Vân Nam"
        if any(k in fpl for k in ("bình biên", "di lặc", "kiến thủy", "mông tự", "cái cựu", "hà khẩu", "hồng hà")):
            return "Đông Nam Vân Nam"
        if any(k in fpl for k in ("côn minh", "thúy hồ", "đấu nam", "kiệu tử", "thạch lâm", "điền trì", "quan độ", "tây sơn", "tý hon")):
            return "Trung Tâm Côn Minh"
        return "Vân Nam Mở Rộng"

    all_published = hist.get("published_posts", [])
    folder_last_pub_index: Dict[str, int] = {}
    for p_idx, p in enumerate(all_published):
        fp_val = str(p.get("drive_folder_path") or p.get("folder_name") or "").strip()
        if fp_val:
            folder_last_pub_index[fp_val] = p_idx

    last_macro_region = ""
    for p in reversed(all_published):
        fp_val = str(p.get("drive_folder_path") or p.get("folder_name") or "").strip()
        if fp_val:
            last_macro_region = get_macro_region(fp_val)
            break

    # Phân nhóm theo Macro-Region và đan xen đa dạng các vùng miền để khai thác cạn 100% kho Drive
    reg_groups: Dict[str, List[Tuple[int, int, int, str]]] = defaultdict(list)
    for fk, items in by_folder.items():
        if len(items) < 3:
            continue
        reg = get_macro_region(fk)
        is_used = 1 if fk in folder_last_pub_index else 0
        last_idx = folder_last_pub_index.get(fk, -1)
        reg_groups[reg].append((is_used, last_idx, -len(items), fk))

    for reg in reg_groups:
        reg_groups[reg].sort()

    MACRO_CYCLE = [
        "Trung Tâm Côn Minh",
        "Bắc Kinh",
        "Tây Bắc Vân Nam",
        "Quảng Tây",
        "Đông Nam Vân Nam",
        "Trùng Khánh",
        "Vân Nam Mở Rộng",
    ]

    try:
        last_idx_cycle = MACRO_CYCLE.index(last_macro_region)
    except ValueError:
        last_idx_cycle = -1

    ordered_cycle = MACRO_CYCLE[last_idx_cycle + 1:] + MACRO_CYCLE[:last_idx_cycle + 1]

    interleaved_folders: List[str] = []
    if reg_groups:
        max_group_len = max(len(v) for v in reg_groups.values())
        for i in range(max_group_len):
            for r in ordered_cycle:
                if r in reg_groups and i < len(reg_groups[r]):
                    interleaved_folders.append(reg_groups[r][i][3])

    chosen_pool_keys = interleaved_folders if interleaved_folders else list(by_folder.keys())
    chosen_folder = chosen_pool_keys[0] if chosen_pool_keys else ""
    if not chosen_folder:
        return None
    folder_items = by_folder[chosen_folder]

    candidate_clips: List[Tuple[Dict[str, Any], Path, float, float]] = []
    for item in folder_items[:8]:
        fid = str(item["file_id"])
        ext = Path(str(item.get("name") or "clip.mp4")).suffix.lower()
        if ext not in _DRIVE_VIDEO_EXTS:
            ext = ".mp4"
        local_p = DRIVE_CACHE_DIR / f"drive_{fid}{ext}"
        if not download_drive_video_file(fid, local_p):
            continue
        dur = _probe_video_duration_sec(local_p)
        if dur < 2.2 or dur > 180.0:
            continue
        v_score = score_video_hook_visual(local_p)
        candidate_clips.append((item, local_p, dur, v_score))
        if len(candidate_clips) >= 5:
            break

    # Sắp xếp để clip có visual hook rực rỡ, tương phản và mãn nhãn nhất lên vị trí ĐẦU TIÊN (Best-Shot Hook theo chỉ đạo anh Thuật)
    selected_clips: List[Tuple[Dict[str, Any], Path, float]] = []
    if candidate_clips:
        candidate_clips.sort(key=lambda x: x[3], reverse=True)
        best_clip = candidate_clips[0]
        selected_clips.append((best_clip[0], best_clip[1], best_clip[2]))
        total_dur = min(best_clip[2], 12.0)
        for c in candidate_clips[1:]:
            if total_dur >= 14.5 or len(selected_clips) >= 3:
                break
            selected_clips.append((c[0], c[1], c[2]))
            total_dur += min(c[2], 10.5)

    if not selected_clips:
        # Fallback: thử bất kỳ ứng viên hợp lệ nào trong kho Drive
        fb_candidates: List[Tuple[Dict[str, Any], Path, float, float]] = []
        for item in valid_candidates[:25]:
            fid = str(item["file_id"])
            ext = Path(str(item.get("name") or "clip.mp4")).suffix.lower()
            if ext not in _DRIVE_VIDEO_EXTS:
                ext = ".mp4"
            local_p = DRIVE_CACHE_DIR / f"drive_{fid}{ext}"
            if download_drive_video_file(fid, local_p):
                dur = _probe_video_duration_sec(local_p)
                if 3.5 <= dur <= 180.0:
                    v_score = score_video_hook_visual(local_p)
                    fb_candidates.append((item, local_p, dur, v_score))
                    if len(fb_candidates) >= 3:
                        break
        if fb_candidates:
            fb_candidates.sort(key=lambda x: x[3], reverse=True)
            selected_clips.append((fb_candidates[0][0], fb_candidates[0][1], fb_candidates[0][2]))
            chosen_folder = fb_candidates[0][0]["folder_path"]

    if not selected_clips:
        return None

    primary_item = selected_clips[0][0]
    primary_id = str(primary_item["file_id"])
    all_ids = [str(x[0]["file_id"]) for x in selected_clips]

    if len(selected_clips) == 1:
        prepared_raw = selected_clips[0][1]
    else:
        merged_mp4 = MEDIA_DIR / f"drive_merged_{primary_id}.mp4"
        if not merged_mp4.exists() or merged_mp4.stat().st_size < 25000:
            norm_parts: List[Path] = []
            for idx, (it, cp, cdur) in enumerate(selected_clips):
                clip_lim = min(cdur, 10.5)
                np_path = MEDIA_DIR / f"_tmp_drv_{primary_id}_{idx}.mp4"
                cmd_norm = [
                    "ffmpeg", "-y", "-t", f"{clip_lim:.2f}", "-i", str(cp),
                    "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
                    "-af", "aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    str(np_path),
                ]
                r_n = subprocess.run(cmd_norm, capture_output=True, text=True, timeout=90)
                if r_n.returncode == 0 and np_path.exists() and np_path.stat().st_size > 15000:
                    norm_parts.append(np_path)

            if len(norm_parts) >= 2:
                inputs_args: List[str] = []
                filter_parts: List[str] = []
                for idx, np_p in enumerate(norm_parts):
                    inputs_args.extend(["-i", str(np_p)])
                    filter_parts.append(f"[{idx}:v][{idx}:a]")
                fc_str = "".join(filter_parts) + f"concat=n={len(norm_parts)}:v=1:a=1[v][a]"
                cmd_cat = [
                    "ffmpeg", "-y", *inputs_args,
                    "-filter_complex", fc_str,
                    "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    str(merged_mp4),
                ]
                subprocess.run(cmd_cat, capture_output=True, text=True, timeout=120)
            for np_p in norm_parts:
                try:
                    np_p.unlink(missing_ok=True)
                except Exception:
                    pass
        prepared_raw = merged_mp4 if (merged_mp4.exists() and merged_mp4.stat().st_size > 25000) else selected_clips[0][1]

    folder_clean = chosen_folder.replace("\\", "").strip(" /")
    raw_desc = (
        f"Video quay thực tế từ kho tư liệu Google Drive của Vạn Dặm Trung Hoa tại địa danh/chủ đề: {folder_clean} "
        f"(File gốc: {', '.join(x[0]['name'] for x in selected_clips)})."
    )
    return {
        "source_id": primary_id,
        "all_source_ids": all_ids,
        "raw_mp4": prepared_raw,
        "raw_desc": raw_desc,
        "folder_path": folder_clean,
    }


def _produce_and_send_zalo_draft_for_slot(
    hist: Dict[str, Any],
    target_pillar: str,
    slot_time_str: str,
) -> Dict[str, Any]:
    """
    Dựng 1 bản nháp video hoàn chỉnh từ kho Google Drive và tự động đăng lên Fanpage (nếu require_zalo_approval=False)
    hoặc gửi vào nhóm Zalo [Xây Page] Du Lịch - Mr Thuật trước 1 tiếng để anh Thuật / chị Lê Thanh duyệt (nếu require_zalo_approval=True).
    """
    import asyncio
    import importlib
    import van_dam_drive_video_producer as vd_producer
    importlib.reload(vd_producer)

    prod = asyncio.run(
        vd_producer.produce_auto_narrated_drive_reel(
            hist=hist,
            target_pillar=target_pillar,
            append_outro=True,
        )
    )
    if not prod.get("ok"):
        return {"ok": False, "error": prod.get("error", "drive_narrated_render_failed")}

    draft_id = f"draft_{int(time.time())}"
    out_vid = Path(prod["video_path"])
    out_thumb = Path(prod["thumb_path"]) if prod.get("thumb_path") else MEDIA_DIR / f"vandam_{draft_id}.jpg"
    src_id = str(prod.get("source_id") or out_vid.stem)
    folder_path = str(prod.get("folder_path") or "")

    cfg = load_config()
    require_approval = cfg.get("require_zalo_approval", False)

    draft_obj: Dict[str, Any] = {
        "draft_id": draft_id,
        "page_id": PAGE_ID,
        "page_name": PAGE_NAME,
        "pillar": target_pillar,
        "highlight_tag": str(prod.get("highlight_tag") or "KỲ QUAN TRUNG HOA :"),
        "line1": str(prod.get("line1") or ""),
        "line2": str(prod.get("line2") or ""),
        "title": str(prod.get("title") or ""),
        "caption": str(prod.get("caption") or ""),
        "video_path": str(out_vid),
        "thumb_path": str(out_thumb),
        "source_video_id": src_id,
        "drive_folder_path": folder_path,
        "drive_source_ids": prod.get("all_source_ids", [src_id]),
        "target_slot_time": slot_time_str,
        "status": "approved" if not require_approval else "pending_approval",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "zalo_sent_for_approval": False,
    }

    now = datetime.now()
    cur_mins = now.hour * 60 + now.minute
    slot_min = 9 * 60
    if ":" in slot_time_str:
        try:
            sh, sm = slot_time_str.split(":", 1)
            slot_min = int(sh) * 60 + int(sm)
        except Exception:
            slot_min = 9 * 60

    if not require_approval:
        draft_obj["approved_by"] = "Auto-System (Kích hoạt tự động)"
        draft_obj["approved_at"] = datetime.now().astimezone().isoformat(timespec="seconds")

        # Nếu đã đến sát giờ đăng (trước tối đa 15 phút) hoặc đã qua giờ đăng -> Đăng ngay lập tức
        if cur_mins >= (slot_min - 15):
            pub = publish_video_to_van_dam_trung_hoa(
                video_path=out_vid,
                thumb_path=out_thumb,
                title=draft_obj["title"],
                caption=draft_obj["caption"],
                pillar=target_pillar,
                highlight_tag=draft_obj["highlight_tag"],
                line1=draft_obj["line1"],
                line2=draft_obj["line2"],
                enforce_quota=True,
                source_video_id=src_id,
            )
            if pub.get("ok"):
                hist = load_history()
                draft_obj["status"] = "published"
                draft_obj["published_video_id"] = pub.get("video_id")
                draft_obj["published_url"] = pub.get("url")
                draft_obj["published_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                if hist.get("published_posts"):
                    hist["published_posts"][-1]["drive_folder_path"] = folder_path
                    hist["published_posts"][-1]["drive_source_ids"] = prod.get("all_source_ids", [src_id])
                    hist["published_posts"][-1]["approved_by"] = draft_obj.get("approved_by", "")
                hist.setdefault("pending_drafts", []).append(draft_obj)
                save_history(hist)
                return pub
            else:
                hist = load_history()
                hist.setdefault("pending_drafts", []).append(draft_obj)
                save_history(hist)
                return pub
        else:
            # Dựng trước 60 phút thành công -> Lưu nháp ở trạng thái approved chờ tới đúng giờ vàng
            draft_obj["status"] = "approved"
            hist = load_history()
            hist.setdefault("pending_drafts", []).append(draft_obj)
            save_history(hist)
            # Gửi video thành phẩm sang Telegram để anh Vincent xem trước
            tg_res = send_draft_video_to_telegram_for_approval(draft_obj, slot_time_str=slot_time_str)
            return {
                "ok": True,
                "action": "pre_produced_and_ready_for_scheduled_slot",
                "draft_id": draft_id,
                "target_slot_time": slot_time_str,
                "pillar": target_pillar,
                "telegram_preview": tg_res,
                "message": f"Đã dựng sẵn video thành phẩm lúc {datetime.now().strftime('%H:%M')}, xếp hàng chờ xuất bản lúc {slot_time_str}",
            }

    tg_res = send_draft_video_to_telegram_for_approval(draft_obj, slot_time_str=slot_time_str)
    hist.setdefault("pending_drafts", []).append(draft_obj)
    save_history(hist)
    return {
        "ok": False,
        "action": "produced_and_sent_to_telegram_for_vincent_approval_before_zalo",
        "reason": "waiting_for_vincent_telegram_approval_before_sending_zalo",
        "draft_id": draft_id,
        "target_slot_time": slot_time_str,
        "pillar": target_pillar,
        "telegram_approval_request": tg_res,
        "draft": draft_obj,
    }


def run_van_dam_trung_hoa_cycle(force_publish: bool = False) -> Dict[str, Any]:
    """
    Chu kỳ tự động Quản trị & Xuất bản Fanpage Vạn Dặm Trung Hoa (668839076903535):
    - Đăng 3 bài/ngày theo 3 Khung Giờ Vàng:
      * Ca 1: 09:00 Sáng (Cảnh điểm 1)
      * Ca 2: 14:30 Chiều (Tour tuyến)
      * Ca 3: 20:00 Tối (Cảnh điểm 2)
    - Nếu require_zalo_approval = False: Tự động sản xuất (quét Google Drive, Grok Vision lọc cảnh đẹp, Grok AI viết kịch bản, render khung nhận diện + Outro CTA) và đăng trực tiếp lên Fanpage, sau đó gửi báo cáo kèm link sang nhóm Zalo và Telegram.
    - Nếu require_zalo_approval = True: Sản xuất trước 1 tiếng và gửi Zalo/Telegram chờ duyệt.
    """
    cfg = load_config()
    if not force_publish and (not cfg.get("enabled", False) or not cfg.get("auto_publish", False)):
        return {"ok": False, "reason": "disabled_in_config"}

    require_zalo_approval = cfg.get("require_zalo_approval", False)
    hist = load_history()

    # Tự động đánh dấu expired cho các nháp cũ không phải hôm nay để giải phóng slot
    today_str = datetime.now().strftime("%Y-%m-%d")
    pending_modified = False
    for d in hist.get("pending_drafts", []):
        if d.get("status") == "pending_approval":
            c_at = str(d.get("created_at") or "")
            if c_at and not c_at.startswith(today_str):
                d["status"] = "expired"
                d["expired_reason"] = f"Bản nháp cũ ngày {c_at} tự động hết hạn sang ngày mới {today_str}"
                pending_modified = True
    if pending_modified:
        save_history(hist)

    # 1. Đồng bộ tự động các phản hồi Duyệt trên nhóm Zalo (nếu bật duyệt)
    if require_zalo_approval:
        newly_approved = check_and_sync_zalo_approvals(hist)
    else:
        newly_approved = []
        for d in hist.get("pending_drafts", []):
            if d.get("status") == "pending_approval":
                d["status"] = "approved"
                d["approved_by"] = "Auto-System (Kích hoạt tự động)"
                d["approved_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                pending_modified = True
        if pending_modified:
            save_history(hist)

    stats = get_today_page_stats(PAGE_ID)
    if stats["remaining_total_today"] <= 0 and not force_publish:
        return {"ok": False, "reason": "daily_kpi_reached", "stats": stats, "newly_approved": len(newly_approved)}

    now = datetime.now()
    cur_mins = now.hour * 60 + now.minute
    posts_today = stats.get("posts_today", [])
    scenic_done = stats["published_by_pillar"].get("scenic_destination", 0)
    tour_done = stats["published_by_pillar"].get("tour_itinerary", 0)

    # Chốt chặn giãn cách an toàn tối thiểu (Cooldown Guard): Không đăng 2 bài cách nhau dưới 120 phút
    last_pub_dt = None
    for p in posts_today:
        pub_at_str = str(p.get("published_at") or "")
        if pub_at_str:
            try:
                dt_p = datetime.fromisoformat(pub_at_str)
                if last_pub_dt is None or dt_p > last_pub_dt:
                    last_pub_dt = dt_p
            except Exception:
                pass
    if last_pub_dt and not force_publish:
        diff_mins = (datetime.now().astimezone() - last_pub_dt).total_seconds() / 60.0
        if diff_mins < 120:
            return {
                "ok": False,
                "reason": "cooldown_active",
                "message": f"Bài gần nhất đăng cách đây {diff_mins:.1f} phút (< 120 phút). Đang giãn cách an toàn chống đăng dồn dập.",
                "last_published_at": last_pub_dt.isoformat(),
            }

    # 2. Kiểm tra xem có bản nháp nào ĐÃ ĐƯỢC DUYỆT (status == 'approved') đang chờ đăng không
    raw_approved_drafts = [d for d in hist.get("pending_drafts", []) if d.get("status") == "approved"]

    # CHỐT CHẶN RÀ SOÁT KHỬ TRÙNG LẶP: Lọc bỏ và tự động hủy những approved_draft đã bị trùng lặp với bài đã xuất bản
    valid_approved_drafts = []
    published_source_ids = set()
    published_folders = set()
    for p in hist.get("published_posts", []):
        if p.get("source_video_id"):
            published_source_ids.add(str(p.get("source_video_id")).strip())
        for sid in p.get("drive_source_ids", []):
            if sid:
                published_source_ids.add(str(sid).strip())
        if p.get("drive_folder_path"):
            published_folders.add(str(p.get("drive_folder_path")).strip().lower())

    for d in raw_approved_drafts:
        d_src = str(d.get("source_video_id") or "").strip()
        d_sids = set(str(sid).strip() for sid in d.get("drive_source_ids", []) if sid)
        if d_src:
            d_sids.add(d_src)
        d_folder = str(d.get("drive_folder_path") or "").strip().lower()

        is_dup = False
        dup_reason = ""
        if d_sids and (d_sids & published_source_ids):
            is_dup = True
            dup_reason = f"Source video ID ({list(d_sids & published_source_ids)}) đã xuất hiện trong bài đã xuất bản"
        elif d_folder and any((d_folder in pf or pf in d_folder) for pf in published_folders if pf):
            is_dup = True
            dup_reason = f"Cảnh điểm ({d.get('drive_folder_path')}) đã xuất hiện trong bài đã xuất bản"

        if is_dup:
            d["status"] = "cancelled_due_to_duplicate_publish"
            d["cancel_reason"] = dup_reason
            d["cancelled_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
            save_history(hist)
            continue
        valid_approved_drafts.append(d)

    if valid_approved_drafts:
        draft = valid_approved_drafts[0]
        slot_str = str(draft.get("target_slot_time") or "09:00")
        slot_min = 9 * 60
        if ":" in slot_str:
            try:
                sh, sm = slot_str.split(":", 1)
                slot_min = int(sh) * 60 + int(sm)
            except Exception:
                slot_min = 9 * 60

        # Nếu đã tới khung giờ đăng dự kiến (trước tối đa 15 phút) hoặc force_publish hoặc đã qua giờ đăng -> Đăng ngay bản đã duyệt
        if force_publish or cur_mins >= (slot_min - 15):
            pub = publish_video_to_van_dam_trung_hoa(
                video_path=Path(draft["video_path"]),
                thumb_path=Path(draft["thumb_path"]) if draft.get("thumb_path") else None,
                title=draft.get("title", ""),
                caption=draft.get("caption", ""),
                pillar=draft.get("pillar", "scenic_destination"),
                highlight_tag=draft.get("highlight_tag", ""),
                line1=draft.get("line1", ""),
                line2=draft.get("line2", ""),
                enforce_quota=not force_publish,
                source_video_id=str(draft.get("source_video_id") or ""),
                drive_folder_path=str(draft.get("drive_folder_path") or ""),
                drive_source_ids=draft.get("drive_source_ids", []),
                approved_by=str(draft.get("approved_by") or ""),
                draft_id=str(draft.get("draft_id") or ""),
            )
            return pub
        return {
            "ok": False,
            "reason": "approved_draft_waiting_for_scheduled_slot",
            "draft_id": draft.get("draft_id"),
            "target_slot_time": slot_str,
            "approved_by": draft.get("approved_by"),
        }

    # 3. Nếu require_zalo_approval == True: gửi Telegram duyệt trước
    pending_drafts = [d for d in hist.get("pending_drafts", []) if d.get("status") == "pending_approval"]
    if require_zalo_approval:
        for pd in pending_drafts:
            if not pd.get("telegram_sent_for_approval") and not pd.get("zalo_sent_for_approval"):
                send_draft_video_to_telegram_for_approval(pd, slot_time_str=str(pd.get("target_slot_time") or "09:00"))
                save_history(hist)

    # Nếu force_publish được gọi tường minh và có bản pending_approval
    if force_publish and pending_drafts:
        draft = pending_drafts[-1]
        pub = publish_video_to_van_dam_trung_hoa(
            video_path=Path(draft["video_path"]),
            thumb_path=Path(draft["thumb_path"]) if draft.get("thumb_path") else None,
            title=draft.get("title", ""),
            caption=draft.get("caption", ""),
            pillar=draft.get("pillar", "scenic_destination"),
            highlight_tag=draft.get("highlight_tag", ""),
            line1=draft.get("line1", ""),
            line2=draft.get("line2", ""),
            enforce_quota=False,
            source_video_id=str(draft.get("source_video_id") or ""),
            drive_folder_path=str(draft.get("drive_folder_path") or ""),
            drive_source_ids=draft.get("drive_source_ids", []),
            approved_by=str(draft.get("approved_by") or ""),
            draft_id=str(draft.get("draft_id") or ""),
        )
        return pub

    # 4. Kiểm tra các Khung Sản Xuất & Xuất Bản:
    # - Ca 1 (Đăng 09:00 Sáng - Cảnh điểm 1): Sản xuất & đăng từ 07:55 -> 11:30 nếu chưa có bài ca sáng
    # - Ca 2 (Đăng 14:30 Chiều - Tour tuyến): Sản xuất & đăng từ 13:25 -> 17:30 nếu chưa có bài ca chiều
    # - Ca 3 (Đăng 20:00 Tối - Cảnh điểm 2): Sản xuất & đăng từ 18:55 -> 22:30 nếu chưa có bài ca tối
    target_pillar: Optional[str] = None
    target_slot_str: str = ""

    if 7 * 60 + 55 <= cur_mins <= 11 * 60 + 30 and scenic_done < 1 and not _has_published_in_window_today(posts_today, 7 * 60 + 50, 11 * 60 + 35):
        target_pillar = "scenic_destination"
        target_slot_str = "09:00"
    elif 13 * 60 + 25 <= cur_mins <= 17 * 60 + 30 and tour_done < 1 and not _has_published_in_window_today(posts_today, 13 * 60 + 20, 17 * 60 + 35):
        target_pillar = "tour_itinerary"
        target_slot_str = "14:30"
    elif 18 * 60 + 55 <= cur_mins <= 22 * 60 + 30 and scenic_done < 2 and not _has_published_in_window_today(posts_today, 18 * 60 + 50, 22 * 60 + 35):
        target_pillar = "scenic_destination"
        target_slot_str = "20:00"

    if not target_pillar:
        return {
            "ok": False,
            "reason": "not_in_pre_production_or_golden_slot",
            "pending_approval_count": len(pending_drafts),
            "stats": stats,
        }

    # Nếu require_zalo_approval: Kiểm tra nháp đang chờ duyệt
    if require_zalo_approval:
        existing_for_slot = [
            d for d in pending_drafts
            if d.get("pillar") == target_pillar or d.get("target_slot_time") == target_slot_str
        ]
        if existing_for_slot or pending_drafts:
            wait_d = existing_for_slot[0] if existing_for_slot else pending_drafts[0]
            return {
                "ok": False,
                "reason": "waiting_for_zalo_approval_from_mr_thuat_or_ms_le_thanh",
                "draft_id": wait_d.get("draft_id"),
                "target_slot_time": wait_d.get("target_slot_time", target_slot_str),
                "zalo_sent_at": wait_d.get("zalo_sent_at"),
            }

    # Chưa có bài cho ca này -> Tự động sản xuất từ Google Drive và xuất bản
    return _produce_and_send_zalo_draft_for_slot(
        hist=hist,
        target_pillar=target_pillar,
        slot_time_str=target_slot_str,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Quản lý cấu hình & xuất bản Hệ sinh thái Fanpage Du lịch Trung Quốc (Vạn Dặm Trung Hoa)")
    parser.add_argument("--status", action="store_true", help="Hiển thị trạng thái cấu hình và hạn mức 3 bài/ngày (2 Cảnh điểm + 1 Tour tuyến)")
    parser.add_argument("--sync-drive", action="store_true", help="Đồng bộ lại danh mục video từ 5 thư mục Google Drive của khách hàng")
    parser.add_argument("--enable", action="store_true", help="Bật chế độ tự động đăng theo lịch")
    parser.add_argument("--disable", action="store_true", help="Tạm dừng chế độ tự động đăng")
    parser.add_argument("--list-pending", action="store_true", help="Xem danh sách các bản nháp đang chờ duyệt")
    parser.add_argument("--create-draft", action="store_true", help="Tạo bản nháp video gắn Frame + Thumbnail và gửi vào Zalo chờ duyệt")
    parser.add_argument("--no-zalo", action="store_true", help="Khi đi kèm --create-draft, chỉ lưu nháp không tự gửi vào nhóm Zalo")
    parser.add_argument("--slot-time", type=str, default="", help="Khung giờ dự kiến đăng (vd: 09:00, 14:30, 20:00)")
    parser.add_argument("--raw-video", type=str, default="", help="Đường dẫn video gốc cần xử lý (nếu để trống sẽ tự lấy từ Google Drive)")
    parser.add_argument("--pillar", type=str, default="scenic_destination", help="scenic_destination hoặc tour_itinerary")
    parser.add_argument("--tag", type=str, default="KỲ QUAN TRUNG HOA :", help="Nhãn tag trên Frame")
    parser.add_argument("--line1", type=str, default="", help="Dòng tiêu đề 1 trên Frame")
    parser.add_argument("--line2", type=str, default="", help="Dòng tiêu đề 2 trên Frame")
    parser.add_argument("--title", type=str, default="", help="Tiêu đề video trên Facebook")
    parser.add_argument("--caption", type=str, default="", help="Nội dung caption bài đăng")
    parser.add_argument("--thumb-ss", type=str, default="00:00:03.20", help="Mốc thời gian trích xuất Thumbnail")
    parser.add_argument("--approve", type=str, default="", help="Duyệt và đăng bản nháp theo draft_id hoặc 'latest'")
    parser.add_argument("--check-zalo-approval", action="store_true", help="Quét tin nhắn duyệt từ anh Thuật / chị Lê Thanh trên nhóm Zalo")
    parser.add_argument("--send-pending-telegram", type=str, default="", help="Gửi bản nháp đang chờ duyệt (draft_id hoặc 'latest') vào Telegram cho Anh Vincent xem trước")
    parser.add_argument("--send-pending-zalo", type=str, default="", help="Gửi lại bản nháp đang chờ duyệt (draft_id hoặc 'latest') vào nhóm Zalo")
    parser.add_argument("--run-cycle", action="store_true", help="Chạy chu kỳ sản xuất trước 1 tiếng gửi Zalo & đăng bài đã duyệt (09:00, 14:30, 20:00)")
    parser.add_argument("--force-publish", action="store_true", help="Ép xuất bản ngay lập tức 1 bài kèm Outro chính thức")
    parser.add_argument("--report-latest-zalo", action="store_true", help="Gửi báo cáo bài đăng mới nhất vào nhóm Zalo [Xây Page] Du Lịch - Mr Thuật")
    args = parser.parse_args()

    cfg = load_config()
    cfg["video_source_mode"] = "google_drive_only"
    cfg["google_drive_folders"] = GOOGLE_DRIVE_ROOT_FOLDERS
    if "require_zalo_approval" not in cfg:
        cfg["require_zalo_approval"] = False
    cfg["approval_lead_time_minutes"] = 60
    cfg["zalo_approvers"] = ZALO_APPROVERS
    cfg["zalo_le_thanh_uid"] = ZALO_LE_THANH_UID
    cfg["zalo_le_thanh_name"] = ZALO_LE_THANH_NAME
    cfg["schedule_slots"] = DEFAULT_CONFIG["schedule_slots"]
    if args.enable:
        cfg["enabled"] = True
        cfg["auto_publish"] = True
        cfg["require_zalo_approval"] = False
        cfg["outro_enabled"] = True
        cfg["outro_video_path"] = str(OFFICIAL_OUTRO_MP4)
        cfg["zalo_report_enabled"] = True
        cfg["zalo_report_group_id"] = ZALO_REPORT_GROUP_ID
        cfg["zalo_report_group_name"] = ZALO_REPORT_GROUP_NAME
        cfg["zalo_client_uid"] = ZALO_CLIENT_UID
        cfg["zalo_client_name"] = ZALO_CLIENT_NAME
        cfg["zalo_connection_id"] = ZALO_CONNECTION_ID
        cfg["telegram_report_chat_id"] = TELEGRAM_REPORT_CHAT_ID
        cfg["pause_reason"] = ""
        save_config(cfg)
    elif args.disable:
        cfg["enabled"] = False
        cfg["auto_publish"] = False
        cfg["pause_reason"] = "Tạm dừng theo lệnh điều khiển"
        save_config(cfg)

    if args.sync_drive:
        cat = sync_google_drive_video_catalog(force_refresh=True)
        print(
            json.dumps(
                {
                    "ok": True,
                    "updated_at": cat.get("updated_at"),
                    "total_videos": cat.get("total"),
                    "root_folders": cat.get("root_folders"),
                    "catalog_file": str(DRIVE_CATALOG_FILE),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.check_zalo_approval:
        hist = load_history()
        approved = check_and_sync_zalo_approvals(hist)
        print(json.dumps({"ok": True, "newly_approved_count": len(approved), "newly_approved": approved}, ensure_ascii=False, indent=2))
        return

    if args.send_pending_telegram:
        hist = load_history()
        drafts = [d for d in hist.get("pending_drafts", []) if d.get("status") in ("pending_approval", "approved")]
        if not drafts:
            print(json.dumps({"ok": False, "error": "Không có bản nháp nào đang chờ duyệt"}, ensure_ascii=False))
            return
        target = drafts[-1] if args.send_pending_telegram.strip().lower() == "latest" else next((d for d in drafts if d.get("draft_id") == args.send_pending_telegram.strip()), None)
        if not target:
            print(json.dumps({"ok": False, "error": f"Không tìm thấy bản nháp {args.send_pending_telegram}"}, ensure_ascii=False))
            return
        res_tg = send_draft_video_to_telegram_for_approval(target, slot_time_str=args.slot_time or str(target.get("target_slot_time") or ""))
        save_history(hist)
        print(json.dumps(res_tg, ensure_ascii=False, indent=2))
        return

    if args.send_pending_zalo:
        hist = load_history()
        drafts = [d for d in hist.get("pending_drafts", []) if d.get("status") in ("pending_approval", "approved")]
        if not drafts:
            print(json.dumps({"ok": False, "error": "Không có bản nháp nào đang chờ duyệt"}, ensure_ascii=False))
            return
        target = drafts[-1] if args.send_pending_zalo.strip().lower() == "latest" else next((d for d in drafts if d.get("draft_id") == args.send_pending_zalo.strip()), None)
        if not target:
            print(json.dumps({"ok": False, "error": f"Không tìm thấy bản nháp {args.send_pending_zalo}"}, ensure_ascii=False))
            return
        res_z = send_draft_video_to_zalo_for_approval(target, slot_time_str=args.slot_time or str(target.get("target_slot_time") or ""))
        save_history(hist)
        print(json.dumps(res_z, ensure_ascii=False, indent=2))
        return

    if args.report_latest_zalo:
        hist = load_history()
        posts = hist.get("published_posts", [])
        if not posts:
            print(json.dumps({"ok": False, "error": "Chưa có bài đăng nào trong lịch sử"}, ensure_ascii=False))
            return
        last_p = posts[-1]
        rep = notify_zalo_and_telegram_on_publish(
            pub_url=str(last_p.get("url") or ""),
            video_id=str(last_p.get("video_id") or ""),
            title=str(last_p.get("title") or ""),
            pillar=str(last_p.get("pillar") or "scenic_destination"),
            highlight_tag=str(last_p.get("highlight_tag") or ""),
            line1=str(last_p.get("line1") or ""),
            line2=str(last_p.get("line2") or ""),
            target_page_id=str(last_p.get("page_id") or PAGE_ID),
            target_page_name=str(last_p.get("page_name") or PAGE_NAME),
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return

    if args.run_cycle or args.force_publish:
        res = run_van_dam_trung_hoa_cycle(force_publish=args.force_publish)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.list_pending:
        hist = load_history()
        check_and_sync_zalo_approvals(hist)
        drafts = [d for d in hist.get("pending_drafts", []) if d.get("status") in ("pending_approval", "approved")]
        print(json.dumps({"ok": True, "pending_count": len(drafts), "pending_drafts": drafts}, ensure_ascii=False, indent=2))
        return

    if args.create_draft:
        hist = load_history()
        draft_id = f"draft_{int(time.time())}"
        slot_label = args.slot_time.strip() or ("14:30" if args.pillar == "tour_itinerary" else "09:00")
        if not args.raw_video.strip():
            import asyncio
            import van_dam_drive_video_producer as vd_producer

            prod = asyncio.run(
                vd_producer.produce_auto_narrated_drive_reel(
                    hist=hist,
                    target_pillar=args.pillar,
                    append_outro=True,
                )
            )
            if not prod.get("ok"):
                print(json.dumps({"ok": False, "error": prod.get("error", "Lỗi dựng video lồng tiếng từ Google Drive")}, ensure_ascii=False))
                return
            out_vid = Path(prod["video_path"])
            out_thumb = Path(prod["thumb_path"]) if prod.get("thumb_path") else MEDIA_DIR / f"vandam_{draft_id}.jpg"
            draft_obj = {
                "draft_id": draft_id,
                "page_id": PAGE_ID,
                "page_name": PAGE_NAME,
                "pillar": args.pillar,
                "highlight_tag": args.tag if args.line1 else prod.get("highlight_tag", "KỲ QUAN TRUNG HOA :"),
                "line1": args.line1 or prod.get("line1", ""),
                "line2": args.line2 or prod.get("line2", ""),
                "title": args.title or prod.get("title", ""),
                "caption": args.caption or prod.get("caption", ""),
                "video_path": str(out_vid),
                "thumb_path": str(out_thumb),
                "source_video_id": str(prod.get("source_id") or out_vid.stem),
                "drive_folder_path": str(prod.get("folder_path") or ""),
                "drive_source_ids": prod.get("all_source_ids", []),
                "target_slot_time": slot_label,
                "status": "pending_approval",
                "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
            zalo_res = {}
            if not args.no_zalo:
                zalo_res = send_draft_video_to_zalo_for_approval(draft_obj, slot_time_str=slot_label)
            hist.setdefault("pending_drafts", []).append(draft_obj)
            save_history(hist)
            print(json.dumps({"ok": True, "draft": draft_obj, "zalo_approval_request": zalo_res}, ensure_ascii=False, indent=2))
            return

        raw_p = Path(args.raw_video)
        if not raw_p.exists():
            print(json.dumps({"ok": False, "error": f"Không tìm thấy video gốc: {raw_p}"}, ensure_ascii=False))
            return
        raw_desc = args.caption or args.title or raw_p.stem
        tag_val = args.tag
        l1_val = args.line1
        l2_val = args.line2
        title_val = args.title
        cap_val = args.caption
        if not l1_val or not l2_val or not cap_val:
            gen = generate_unique_vandam_hook_and_caption(
                raw_mp4=raw_p,
                raw_desc=raw_desc,
                target_pillar=args.pillar,
                hist=hist,
            )
            tag_val = args.tag if args.line1 else gen["tag"]
            l1_val = l1_val or gen["line1"]
            l2_val = l2_val or gen["line2"]
            title_val = title_val or gen["title"]
            cap_val = cap_val or gen["caption"]

        out_vid = MEDIA_DIR / f"vandam_{draft_id}.mp4"
        out_thumb = MEDIA_DIR / f"vandam_{draft_id}.jpg"
        ok = render_branded_video_and_thumbnail(
            raw_video_path=raw_p,
            out_video_path=out_vid,
            out_thumb_path=out_thumb,
            highlight_tag=tag_val,
            line1=l1_val,
            line2=l2_val,
            thumb_ss=args.thumb_ss,
        )
        if not ok:
            print(json.dumps({"ok": False, "error": "Lỗi xử lý FFmpeg khi dựng bản nháp"}, ensure_ascii=False))
            return
        draft_obj = {
            "draft_id": draft_id,
            "page_id": PAGE_ID,
            "page_name": PAGE_NAME,
            "pillar": args.pillar,
            "highlight_tag": tag_val,
            "line1": l1_val,
            "line2": l2_val,
            "title": title_val or f"{l1_val} - {PAGE_NAME}",
            "caption": cap_val,
            "video_path": str(out_vid),
            "thumb_path": str(out_thumb),
            "drive_folder_path": "",
            "target_slot_time": slot_label,
            "status": "pending_approval",
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        zalo_res = {}
        if not args.no_zalo:
            zalo_res = send_draft_video_to_zalo_for_approval(draft_obj, slot_time_str=slot_label)
        hist.setdefault("pending_drafts", []).append(draft_obj)
        save_history(hist)
        print(json.dumps({"ok": True, "draft": draft_obj, "zalo_approval_request": zalo_res}, ensure_ascii=False, indent=2))
        return

    if args.approve:
        hist = load_history()
        drafts = [d for d in hist.get("pending_drafts", []) if d.get("status") in ("pending_approval", "approved")]
        if not drafts:
            print(json.dumps({"ok": False, "error": "Hiện không có bản nháp nào đang chờ duyệt."}, ensure_ascii=False))
            return
        target_draft = drafts[-1] if args.approve.strip().lower() == "latest" else next((d for d in drafts if d.get("draft_id") == args.approve.strip()), None)
        if not target_draft:
            print(json.dumps({"ok": False, "error": f"Không tìm thấy bản nháp có mã '{args.approve}'."}, ensure_ascii=False))
            return
        pub = publish_video_to_van_dam_trung_hoa(
            video_path=Path(target_draft["video_path"]),
            thumb_path=Path(target_draft["thumb_path"]) if target_draft.get("thumb_path") else None,
            title=target_draft.get("title", ""),
            caption=target_draft.get("caption", ""),
            pillar=target_draft.get("pillar", "scenic_destination"),
            highlight_tag=target_draft.get("highlight_tag", ""),
            line1=target_draft.get("line1", ""),
            line2=target_draft.get("line2", ""),
            enforce_quota=True,
            source_video_id=str(target_draft.get("source_video_id") or ""),
        )
        if pub.get("ok"):
            target_draft["status"] = "published"
            target_draft["published_video_id"] = pub.get("video_id")
            target_draft["published_url"] = pub.get("url")
            target_draft["published_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
            save_history(hist)
        print(json.dumps(pub, ensure_ascii=False, indent=2))
        return

    if args.status or args.enable or args.disable:
        save_config(cfg)
        stats = get_today_page_stats(PAGE_ID)
        hist = load_history()
        check_and_sync_zalo_approvals(hist)
        pending_count = len([d for d in hist.get("pending_drafts", []) if d.get("status") == "pending_approval"])
        approved_count = len([d for d in hist.get("pending_drafts", []) if d.get("status") == "approved"])
        cat = sync_google_drive_video_catalog(force_refresh=False)
        summary = {
            "config_file": str(CONFIG_FILE),
            "enabled": cfg.get("enabled", False),
            "auto_publish": cfg.get("auto_publish", False),
            "require_zalo_approval": cfg.get("require_zalo_approval", True),
            "approval_lead_time_minutes": cfg.get("approval_lead_time_minutes", 60),
            "zalo_approvers": cfg.get("zalo_approvers", ZALO_APPROVERS),
            "video_source_mode": cfg.get("video_source_mode", "google_drive_only"),
            "google_drive_catalog": {
                "catalog_file": str(DRIVE_CATALOG_FILE),
                "total_videos": cat.get("total", 0),
                "root_folders": cat.get("root_folders", []),
            },
            "pause_reason": cfg.get("pause_reason", ""),
            "daily_kpi": cfg.get("daily_kpi", 3),
            "daily_quota_by_pillar": cfg.get("daily_quota_by_pillar"),
            "schedule_slots": cfg.get("schedule_slots"),
            "pages_ecosystem_count": len(cfg.get("pages_ecosystem", [])),
            "pending_drafts_count": pending_count,
            "approved_drafts_count": approved_count,
            "today_stats": stats,
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
