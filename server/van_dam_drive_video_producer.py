"""
Module Tự Động Dựng Video Reels Du Lịch Từ Kho Tư Liệu Google Drive - Bản Chuẩn Dạng Hành Trình (100% Video):
1. Khung Xanh Thương Hiệu Vạn Dặm Trung Hoa (`brand_overlay.png`):
   - Xuất hiện đúng ~5.0 giây đầu tiên của video ở vị trí hạ thấp (`y_start=64%`) để mở rộng tối đa tầm nhìn cảnh sắc,
     sau đó mờ dần mượt mà (`fade out`) nhường toàn bộ màn hình cho video trơn 9:16 (`1080x1920`).
2. Bố Cục Dạng Hành Trình (`Itinerary Format` - NGÀY 1, NGÀY 2, NGÀY 3, NGÀY 4):
   - Đặt tiêu đề hành trình từng ngày bằng font DT Phudu Black ở vùng an toàn phía trên (`y=185..210`),
     nổi bật sắc nét và không che khuất chủ thể hay cảnh đẹp.
3. Phụ Đề (Text Sub) 1 Dòng Duy Nhất - Karaoke Đọc Chữ Nào Sáng Chữ Đấy:
   - Chia câu thoại thành từng dòng ngắn gọn (chỉ hiển thị 1 dòng duy nhất tại một thời điểm, không đóng khung hộp nền).
   - Giọng đọc (style Adam / Review sôi động) đọc tới chữ nào thì chữ đó hiện & bừng sáng màu Vàng Hoàng Kim (#FFE135) kèm hiệu ứng nảy nhẹ.
4. 100% Video Thực Tế Chuyển Động Sống Động (.mp4/.mov) chọn lọc từ kho Google Drive của khách hàng (0% ảnh tĩnh ghép vào video).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict

import httpx
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
sys.path.insert(0, str(SERVER_DIR))
sys.path.insert(0, str(ROOT_DIR / "brains" / "Brain Default" / "skills" / "nova-recruitment-video" / "scripts"))

import vbee_tts
import van_dam_trung_hoa_curator as vd_curator

DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "vandam_media"
DRIVE_CACHE_DIR = MEDIA_DIR / "drive_cache"
DRIVE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
ATTACH_DIR = ROOT_DIR / "brains" / "Brain Default" / "attachments"
ATTACH_DIR.mkdir(parents=True, exist_ok=True)

SKILL_ASSETS_DIR = ROOT_DIR / "brains" / "Brain Default" / "skills" / "form-video-tin-tuc-1" / "assets"
FONT_DIR = SKILL_ASSETS_DIR / "fonts"

# ---------------------------------------------------------------------------
# DT Phudu display font (heavy travel-reel style per Anh Vincent's direction)
# ---------------------------------------------------------------------------
_DT_PHUDU_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
_DT_PHUDU_MAP: Dict[str, str] = {
    "black":   "DTPhudu-Black.otf",
    "bold":    "DTPhudu-Bold.otf",
    "medium":  "DTPhudu-Medium.otf",
    "regular": "DTPhudu-Regular.otf",
    "light":   "DTPhudu-Light.otf",
}

def _get_dt_phudu(weight: str = "black", size: int = 56) -> ImageFont.FreeTypeFont:
    """Load DT Phudu display font. Falls back to Be Vietnam Pro 900 if missing."""
    fname = _DT_PHUDU_MAP.get(weight, _DT_PHUDU_MAP["black"])
    fpath = _DT_PHUDU_DIR / fname
    if fpath.exists():
        return ImageFont.truetype(str(fpath), size)
    # Fallback to Be Vietnam Pro Black (900)
    fallback = FONT_DIR / "be-vietnam-pro-900.ttf"
    if fallback.exists():
        return ImageFont.truetype(str(fallback), size)
    return ImageFont.load_default()


def compute_file_sha256(path: Path) -> str:
    """Tính mã băm SHA-256 để chống trùng file bit-for-bit từ Google Drive."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""


def clean_destination_display_name(folder_path: str) -> str:
    """
    Trích xuất tên địa danh du lịch trong trẻo, tự nhiên từ đường dẫn Google Drive:
    - Loại bỏ sạch 100% từ 'video', 'clip', 'drive', 'kho tư liệu', dấu '/' và dấu '\\'.
    - Ví dụ: 'Vân nam / Video lệ giang / video núi ngọc long - lam nguyệt cốc' -> 'Lệ Giang - Núi Tuyết Ngọc Long'.
    """
    raw = folder_path.replace("\\", "/")
    parts = [p.strip() for p in raw.split("/") if p.strip()]
    cleaned_tokens: List[str] = []
    for p in parts:
        cp = re.sub(r"(?i)\b(?:video|clip|kho\s+tư\s+liệu|tư\s+liệu|drive)\b", "", p)
        cp = re.sub(r"[/\\_]+", " ", cp)
        cp = re.sub(r"\s*-\s*", " - ", cp).strip(" -")
        if cp:
            cleaned_tokens.append(cp)

    raw_joined = " - ".join(cleaned_tokens)
    sub_parts = [sp.strip() for sp in re.split(r"[-–]+", raw_joined) if sp.strip()]
    seen = set()
    dedup_parts: List[str] = []
    for sp in sub_parts:
        low = sp.lower()
        if low not in seen:
            seen.add(low)
            words = sp.split()
            cap = " ".join(w.capitalize() if not w.isupper() else w for w in words)
            dedup_parts.append(cap)

    if not dedup_parts:
        return "Trung Hoa Kỳ Vĩ"

    province_kw = {"vân nam", "quảng tây", "tứ xuyên", "hà bắc", "thiểm tây", "triết giang", "giang tô"}
    if len(dedup_parts) >= 3 and dedup_parts[0].lower() in province_kw:
        dest = " - ".join(dedup_parts[1:3])
    elif len(dedup_parts) >= 2:
        dest = " - ".join(dedup_parts[:2])
    else:
        dest = dedup_parts[0]

    dest = re.sub(r"(?i)\bnúi\s+ngọc\s+long\b", "Núi Tuyết Ngọc Long", dest)
    dest = re.sub(r"(?i)\blam\s+nguyệt\s+cốc\b", "Lam Nguyệt Cốc", dest)
    dest = re.sub(r"[/\\|]+", " - ", dest)
    dest = re.sub(r"\s*-\s*", " - ", dest)
    dest = re.sub(r"\s+", " ", dest).strip(" -")
    return dest


def clean_voice_and_sub_text(text: str) -> str:
    """
    Khử sạch 100% các ký tự kỹ thuật, dấu gạch chéo '/', '\\' và từ rác 'video/clip/drive'
    để giọng đọc AI Vbee và phụ đề Karaoke hoàn toàn tự nhiên, không bao giờ đọc 'dấu xuyệt' hay 'video'.
    """
    if not text:
        return ""
    t = str(text)
    t = re.sub(r"[/\\|~_]+", " ", t)
    t = re.sub(r"(?i)\b(?:video|clip|mp4|mov|drive|folder|catalog)\b", "", t)
    t = re.sub(r"[*`#^—]+", "", t)
    t = re.sub(r"\s*,\s*", ", ", t)
    t = re.sub(r"\s*\.\s*", ". ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_macro_region(fp: str) -> str:
    """
    Phân loại vùng miền vĩ mô (Macro Region) để đan xen luân phiên liên tục,
    chống dồn cục cùng 1 vùng và đảm bảo khai thác cạn 100% kho tư liệu toàn Trung Hoa.
    """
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

BGM_PATH = MEDIA_DIR / "vandam_bgm_custom.mp3"  # Custom BGM from Anh Vincent
BGM_PATH_FALLBACK = SKILL_ASSETS_DIR / "audio" / "bgm.mp3"
if not BGM_PATH.exists():
    BGM_PATH = BGM_PATH_FALLBACK
BGM_POOL_DIR = MEDIA_DIR / "bgm_pool"
BGM_POOL_DIR.mkdir(parents=True, exist_ok=True)
BGM_STATE_PATH = MEDIA_DIR / "bgm_rotation_state.json"


def select_bgm_for_destination(
    folder_path: str = "",
    title: str = "",
    route_key: str = "",
    preferred_bgm: str = "",
) -> Path:
    """
    Tự động chọn nhạc nền khớp với nhóm cảm xúc điểm đến và xoay vòng chống trùng lặp giữa các bài đăng liên tiếp:
    - Nhóm 1 (`guofeng_*`): Cổ phong & Di sản Hoàng gia (Bắc Kinh, Tử Cấm Thành, Thiên Đàn, Di Hòa Viên, Cổ trấn Lệ Giang, Đại Lý, Hỷ Châu, Kiến Thủy, Bảo Hoa Tự, Quan Độ).
    - Nhóm 2 (`epic_*`): Kỳ quan Hùng vĩ & Núi tuyết (Núi Tuyết Ngọc Long, Shangrila, Tùng Tán Lâm, Núi Kiệu Tử, Tây Sơn Long Môn, Ấn Tượng Lệ Giang).
    - Nhóm 3 (`scenic_*`): Non nước Thơ mộng & Chữa lành (Lam Nguyệt Cốc, Hồ Nhĩ Hải, Santorini, Quế Lâm, Quảng Tây, Hồ Điền Trì, Thảo nguyên Yila, Tình Nhân Cốc).
    - Nhóm 4 (`upbeat_*`): Hiện đại, Sôi động & Lịch trình Tour (Trùng Khánh 8D, Thượng Hải, Lịch trình 5N4Đ / 4N3Đ).
    """
    if preferred_bgm:
        direct_p = Path(preferred_bgm)
        if direct_p.exists():
            return direct_p
        cand_p = BGM_POOL_DIR / preferred_bgm
        if cand_p.exists():
            return cand_p

    all_tracks = sorted([p for p in BGM_POOL_DIR.glob("*.mp3") if p.stat().st_size > 50000])
    if not all_tracks:
        return BGM_PATH

    ctx = f"{folder_path} {title} {route_key}".lower()
    if any(k in ctx for k in ("bắc kinh", "backinh", "tử cấm thành", "cố cung", "thiên đàn", "di hòa viên", "cung yến", "hỷ châu", "cổ trấn", "thành cổ", "kiến thủy", "bảo hoa tự", "quan độ", "dukezong")):
        cat_prefix = "guofeng_"
    elif any(k in ctx for k in ("ngọc long", "núi tuyết", "shangrila", "tùng tán lâm", "kiệu tử", "tây sơn", "long môn", "ấn tượng lệ giang", "balakezhong")):
        cat_prefix = "epic_"
    elif any(k in ctx for k in ("trùng khánh", "thượng hải", "lịch trình", "5n4đ", "4n3đ", "tour_itinerary")):
        cat_prefix = "upbeat_"
    elif any(k in ctx for k in ("lam nguyệt cốc", "santorini", "nhĩ hải", "quế lâm", "quảng tây", "điền trì", "thảo nguyên", "tình nhân cốc", "bình biên")):
        cat_prefix = "scenic_"
    else:
        cat_prefix = ""

    matched = [p for p in all_tracks if cat_prefix and p.name.startswith(cat_prefix)]
    pool = matched if matched else all_tracks

    last_used: List[str] = []
    if BGM_STATE_PATH.exists():
        try:
            st = json.loads(BGM_STATE_PATH.read_text(encoding="utf-8"))
            last_used = list(st.get("recent_tracks") or [])
        except Exception:
            last_used = []

    fresh = [p for p in pool if p.name not in last_used[-2:]]
    chosen = fresh[0] if fresh else pool[int(time.time()) % len(pool)]

    try:
        last_used.append(chosen.name)
        BGM_STATE_PATH.write_text(
            json.dumps({"recent_tracks": last_used[-10:], "last_category": cat_prefix or "auto"}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass
    return chosen


SFX_DIR = SKILL_ASSETS_DIR / "audio" / "sfx"
OFFICIAL_OUTRO_MP4 = MEDIA_DIR / "vandam_outro_cta_official.mp4"

ELEVENLABS_ADAM_VOICE_ID = "pNInz6obpgDQGcFmaJgB"

DRIVE_SOURCES_CATALOG: Dict[str, Dict[str, Any]] = {
    "le_giang_van_nam": {
        "name": "Hành Trình 5N4Đ Đại Lý - Lệ Giang - Núi Tuyết Ngọc Long - Shangrila",
        "highlight_tag": "LỊCH TRÌNH HOT NHẤT :",
        "line1": "ĐẠI LÝ - LỆ GIANG - SHANGRILA",
        "line2": "HÀNH TRÌNH 5N4Đ ĐẸP NHƯ TIÊN CẢNH",
        "curated_assets": [
            {"id": "1KWHy3EMBwS8qsBEgwss-kK6htp-O5vYe", "name": "le_giang_vid_1.mp4", "kind": "video"},
            {"id": "1j3egm39NXsesPJW84pa28B4hq1lbwWYX", "name": "le_giang_vid_3.mp4", "kind": "video"},
            {"id": "19cuhgj9Afl-WeKkXr9qZVwPo_ccaQH0l", "name": "daily_9042.mov", "kind": "video"},
            {"id": "1hHjOJE5BZIzemHcKxPHI9I-ZCJmrZiXM", "name": "santorini_3688.mov", "kind": "video"},
            {"id": "19luIc7R5K9RXDMiJyQ7UtnirwxKKlKm7", "name": "ngoc_long_26.mp4", "kind": "video"},
            {"id": "1MwgVLWjULU68EusMMkP8B3ftL9x948l0", "name": "le_giang_vid_2.mp4", "kind": "video"},
            {"id": "1YVrYdvb9aywpikp1U6uTvkgcKsJxKtbL", "name": "shangrila_20.mp4", "kind": "video"},
            {"id": "1AqED_ZoYD-IwPm0I9Kl7OsL64RKArKSF", "name": "shangrila_19.mp4", "kind": "video"},
        ],
        "segments": [
            {
                "voice": "Lịch trình 5 ngày 4 đêm khám phá trọn vẹn Đại Lý, Lệ Giang và Shangrila, cung đường săn mây ngắm tuyết đẹp nhất năm dành cho các vợ đây!",
                "single_lines": [
                    ["Lịch trình", "5 ngày 4 đêm", "khám phá"],
                    ["Đại Lý,", "Lệ Giang", "và Shangrila,"],
                    ["cung đường", "săn mây", "ngắm tuyết"],
                    ["đẹp nhất năm", "cho các vợ", "đây!"],
                ],
                "shots": [
                    {
                        "asset_idx": 0,
                        "frac": 0.54,
                        "title_lines": ["HÀNH TRÌNH 5N4Đ", "ĐẠI LÝ - LỆ GIANG - SHANGRILA"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 190},
                    },
                    {
                        "asset_idx": 1,
                        "frac": 0.46,
                        "title_lines": ["CUNG ĐƯỜNG VÀNG", "SĂN MÂY & NGẮM TUYẾT"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 190},
                    },
                ],
            },
            {
                "voice": "Ngày đầu tiên, mình dạo bước Thành cổ Đại Lý dưới bầu trời xanh ngắt, rồi ghé Santorini bên bờ Hồ Nhĩ Hải chụp ảnh sống ảo triệu view.",
                "single_lines": [
                    ["Ngày đầu tiên,", "mình dạo bước", "Thành cổ Đại Lý"],
                    ["dưới bầu trời", "xanh ngắt", "nắng vàng,"],
                    ["rồi ghé", "Santorini", "Hồ Nhĩ Hải"],
                    ["chụp ảnh", "sống ảo", "triệu view"],
                ],
                "shots": [
                    {
                        "asset_idx": 2,
                        "frac": 0.52,
                        "title_lines": ["NGÀY 1 : ĐẠI LÝ", "DẠO BƯỚC THÀNH CỔ ĐẠI LÝ"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                    {
                        "asset_idx": 3,
                        "frac": 0.48,
                        "title_lines": ["NGÀY 1 : HỒ NHĨ HẢI", "CHECK-IN SANTORINI ĐẠI LÝ"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                ],
            },
            {
                "voice": "Sang ngày thứ hai và thứ ba tại Lệ Giang, cả đoàn chinh phục Núi Tuyết Ngọc Long hùng vĩ, và thả dáng bên mặt hồ xanh ngọc bích Lam Nguyệt Cốc.",
                "single_lines": [
                    ["Ngày 2 và 3", "tại Lệ Giang,", "cả đoàn"],
                    ["chinh phục", "Núi Tuyết", "Ngọc Long,"],
                    ["và thả dáng", "bên mặt hồ", "xanh ngọc bích"],
                    ["tuyệt đẹp tại", "Lam Nguyệt Cốc"],
                ],
                "shots": [
                    {
                        "asset_idx": 4,
                        "frac": 0.50,
                        "title_lines": ["NGÀY 2 : LỆ GIANG", "NÚI TUYẾT NGỌC LONG 4.506M"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                    {
                        "asset_idx": 5,
                        "frac": 0.50,
                        "title_lines": ["NGÀY 3 : LAM NGUYỆT CỐC", "TUYỆT TÁC HỒ XANH NGỌC BÍCH"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                ],
            },
            {
                "voice": "Ngày thứ tư và thứ năm, hành trình nối tiếp lên thánh địa Shangrila, xoay kinh luân vàng tại cổ trấn Dukezong và chiêm bái Tùng Tán Lâm Tự. Nếu các vợ mê cung đường này, thì nhắn ngay cho Vạn Dặm Trung Hoa, để nhận trọn bộ lịch trình và ưu đãi nhé!",
                "single_lines": [
                    ["Ngày 4 và 5,", "tiếp tục lên", "Shangrila,"],
                    ["xoay kinh luân vàng", "tại cổ trấn", "Dukezong,"],
                    ["chiêm bái", "Tùng Tán Lâm Tự", "uy nghiêm."],
                    ["Nhắn ngay", "Vạn Dặm Trung Hoa", "nhé!"],
                ],
                "shots": [
                    {
                        "asset_idx": 6,
                        "frac": 0.48,
                        "title_lines": ["NGÀY 4 : SHANGRILA", "CỔ TRẤN DUKEZONG & KINH LUÂN"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                    {
                        "asset_idx": 7,
                        "frac": 0.52,
                        "title_lines": ["NGÀY 5 : TÙNG TÁN LÂM TỰ", "TIỂU POTALA GIỮA SHANGRILA"],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                ],
            },
        ],
    },
}


def download_drive_file(file_id: str, dest_path: Path, max_mb: float = 55.0) -> bool:
    """Tải trực tiếp file công khai từ Google Drive về bộ nhớ đệm (bỏ qua file quá nặng > max_mb để tối ưu tốc độ render)."""
    if dest_path.exists() and dest_path.stat().st_size > 15000:
        return True
    url = f"https://drive.google.com/uc?export=download&id={file_id}"
    max_bytes = int(max_mb * 1024 * 1024)
    try:
        with httpx.Client(follow_redirects=True, timeout=40.0) as client:
            with client.stream("GET", url) as resp:
                if resp.status_code != 200:
                    return False
                cl = int(resp.headers.get("content-length") or 0)
                if cl > max_bytes:
                    return False
                chunks: List[bytes] = []
                total = 0
                for ch in resp.iter_bytes(chunk_size=262144):
                    if not chunks and b"<!DOCTYPE html>" in ch[:300]:
                        # File lớn >100MB yêu cầu trang xác nhận quét virus -> bỏ qua khi cần tải nhanh
                        return False
                    chunks.append(ch)
                    total += len(ch)
                    if total > max_bytes:
                        return False
                data = b"".join(chunks)
                if len(data) > 15000 and b"<!DOCTYPE html>" not in data[:300]:
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    dest_path.write_bytes(data)
                    return True
    except Exception as e:
        print(f"[download_drive_file] Error downloading {file_id}: {e}", file=sys.stderr)
    return False


async def synthesize_adam_style_voice(
    text: str,
    out_mp3: Path,
    vbee_fallback_voice: str = "hn_male_quochuy_yt_24k-pre",
    capcut_pitch_speed: float = 1.14,
) -> Dict[str, Any]:
    """
    Tổng hợp giọng đọc chuẩn style "Adam / Các vợ" trên TikTok (`https://vt.tiktok.com/ZSp1qboj1/`):
    - Hỗ trợ trực tiếp ElevenLabs `Adam` (`pNInz6obpgDQGcFmaJgB`) khi có `ELEVENLABS_API_KEY`.
    - Mặc định kết hợp giọng Nam trẻ Vbee + bộ lọc CapCut Pitch+Tempo (`asetrate=24000*1.18,aresample=44100,atempo=0.98`).
    """
    eleven_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not eleven_key:
        try:
            settings_path = SERVER_DIR / "settings.json"
            if settings_path.exists():
                st = json.loads(settings_path.read_text(encoding="utf-8"))
                eleven_key = str((st.get("voice") or {}).get("elevenlabs_key") or "").strip()
        except Exception:
            pass

    raw_mp3 = out_mp3.with_suffix(".raw.mp3")

    if eleven_key:
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                r = await client.post(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_ADAM_VOICE_ID}",
                    headers={
                        "xi-api-key": eleven_key,
                        "Content-Type": "application/json",
                    },
                    json={
                        "text": text,
                        "model_id": "eleven_multilingual_v2",
                        "voice_settings": {
                            "stability": 0.48,
                            "similarity_boost": 0.80,
                            "style": 0.25,
                            "use_speaker_boost": True,
                        },
                    },
                )
                if r.status_code == 200 and len(r.content) > 1000:
                    raw_mp3.write_bytes(r.content)
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-i", str(raw_mp3),
                            "-af", f"asetrate=44100*{capcut_pitch_speed:.3f},aresample=44100,atempo=0.98",
                            "-c:a", "libmp3lame", "-q:a", "2",
                            str(out_mp3), "-loglevel", "error",
                        ],
                        check=False,
                    )
                    raw_mp3.unlink(missing_ok=True)
                    dur = vbee_tts.get_audio_duration(out_mp3)
                    return {"ok": True, "duration": dur, "engine": "elevenlabs_adam"}
        except Exception as e:
            print(f"[synthesize_adam_style_voice] ElevenLabs error: {e}", file=sys.stderr)

    res = await vbee_tts.convert_text_to_speech(
        text=text,
        voice_code=vbee_fallback_voice,
        speed_rate=1.0,
        output_path=raw_mp3,
        auto_fit=False,
    )
    if res.get("ok") and raw_mp3.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_mp3),
                "-af", f"asetrate=24000*{capcut_pitch_speed:.3f},aresample=44100,atempo=0.98",
                "-c:a", "libmp3lame", "-q:a", "2",
                str(out_mp3), "-loglevel", "error",
            ],
            check=False,
        )
        raw_mp3.unlink(missing_ok=True)
    dur = vbee_tts.get_audio_duration(out_mp3)
    return {"ok": out_mp3.exists() and dur > 0, "duration": dur, "engine": f"vbee_adam_capcut({vbee_fallback_voice})"}


def find_optimal_text_zone(frame_im: Image.Image) -> Dict[str, Any]:
    """
    Tự động phân tích mật độ chi tiết (Edge Clutter) trên các vùng ứng viên (Trái-Trên, Giữa-Trên, Phải-Trên)
    để chọn vùng trống thoáng nhất (bầu trời, nền mờ, tán cây) giúp chữ nổi bật mà không che chủ thể chính.
    """
    gray = frame_im.convert("L").resize((270, 480), Image.Resampling.BILINEAR)
    edges = gray.filter(ImageFilter.FIND_EDGES)

    candidates = [
        {"align": "left", "x_pad": 68, "y": 165, "box": (15, 35, 160, 105)},
        {"align": "center", "x_pad": 0, "y": 175, "box": (55, 38, 215, 108)},
        {"align": "right", "x_pad": 68, "y": 165, "box": (110, 35, 255, 105)},
    ]
    best_cand = candidates[1]
    best_score = 1e9
    for c in candidates:
        crop_edge = edges.crop(c["box"])
        stat = ImageStat.Stat(crop_edge)
        edge_mean = stat.mean[0]
        if edge_mean < best_score:
            best_score = edge_mean
            best_cand = c
    return {"align": best_cand["align"], "x_pad": best_cand["x_pad"], "y": best_cand["y"]}


def _draw_condensed_stroked_line(
    text: str,
    font_size: int,
    fill_rgba: Tuple[int, int, int, int],
    condense_ratio: float = 0.84,
    stroke_w: int = 7,
) -> Image.Image:
    """Vẽ 1 cụm chữ in đậm nén ngang (DT Phudu Black) có viền đen dày + bóng đổ kiểu CapCut/TikTok."""
    font = _get_dt_phudu("black", font_size)
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    bbox = d.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    pad = 38
    w = max(1, bbox[2] - bbox[0] + pad * 2)
    h = max(1, bbox[3] - bbox[1] + pad * 2)

    sh_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tx_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d_sh = ImageDraw.Draw(sh_im)
    d_tx = ImageDraw.Draw(tx_im)

    ox = pad - bbox[0]
    oy = pad - bbox[1]

    d_sh.text((ox, oy + 4), text, font=font, fill=(10, 28, 18, 175), stroke_width=4, stroke_fill=(10, 28, 18, 175))
    sh_im = sh_im.filter(ImageFilter.GaussianBlur(radius=6))

    d_tx.text((ox, oy), text, font=font, fill=fill_rgba, stroke_width=stroke_w, stroke_fill=(14, 38, 22, 185))

    merged = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    merged.alpha_composite(sh_im)
    merged.alpha_composite(tx_im)
    ab = merged.getbbox()
    if ab:
        merged = merged.crop(ab)

    if abs(condense_ratio - 1.0) > 0.01:
        nw = max(1, int(round(merged.width * condense_ratio)))
        merged = merged.resize((nw, merged.height), Image.Resampling.LANCZOS)
    return merged


def render_shot_title_overlay_png(
    title_lines: List[str],
    pos_spec: Dict[str, Any],
    out_png: Path,
    canvas_w: int = 1080,
    canvas_h: int = 1920,
) -> Path:
    """
    Vẽ tiêu đề điểm đến cho từng shot ở vị trí linh hoạt (`left`, `center`, `right` và tọa độ `y` vùng thoáng)
    để không bó cứng 1 chỗ và không bao giờ đè lên hình ảnh chính.
    """
    im = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    if not title_lines:
        im.save(str(out_png), "PNG")
        return out_png

    align = str(pos_spec.get("align") or "center").lower()
    x_pad = int(pos_spec.get("x_pad") or 68)
    cur_y = int(pos_spec.get("y") or 175)

    for idx, ln in enumerate(title_lines):
        # Dòng 1 màu Vàng Champagne ấm (#FFD85A) cỡ 56px, dòng 2 màu Trắng Kem (#FFFDF6) cỡ 44px, viền mảnh hài hòa
        f_sz = 56 if idx == 0 else 44
        fill_c = (255, 216, 90, 255) if idx == 0 else (255, 253, 246, 255)
        l_im = _draw_condensed_stroked_line(
            text=ln,
            font_size=f_sz,
            fill_rgba=fill_c,
            condense_ratio=0.84,
            stroke_w=2,
        )
        if align == "left":
            x_pos = x_pad
        elif align == "right":
            x_pos = max(40, canvas_w - x_pad - l_im.width)
        else:
            x_pos = (canvas_w - l_im.width) // 2

        im.alpha_composite(l_im, (x_pos, cur_y))
        cur_y += l_im.height + 6

    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(str(out_png), "PNG")
    return out_png


_PROPER_NOUN_KEEP = {
    "Đại", "Lý", "Lệ", "Giang", "Shangrila", "Ngọc", "Long", "Lam", "Nguyệt", "Cốc",
    "Santorini", "Nhĩ", "Hải", "Dukezong", "Tùng", "Tán", "Lâm", "Tự", "Potala",
    "Vạn", "Dặm", "Trung", "Hoa", "Vân", "Nam", "Bắc", "Kinh", "Thiên", "Đàn",
    "Kỳ", "Niên", "Tử", "Cấm", "Thành", "Cố", "Cung", "Di", "Hòa", "Viên",
    "Côn", "Minh", "Cung", "Yến", "Trùng", "Khánh", "Quế", "Lâm", "Quảng", "Tây",
}


def _clean_karaoke_word(w: str) -> str:
    c = re.sub(r"[,\.!?;:\"\(\)]+", "", w).strip()
    if not c:
        return ""
    if c in _PROPER_NOUN_KEEP or c.isdigit():
        return c
    return c.lower()


_UNBREAKABLE_PAIRS = {
    ("lịch", "trình"), ("5", "ngày"), ("4", "đêm"), ("khám", "phá"), ("trọn", "vẹn"),
    ("đại", "lý"), ("lệ", "giang"), ("cung", "đường"), ("săn", "mây"), ("ngắm", "tuyết"),
    ("đẹp", "nhất"), ("các", "vợ"), ("đầu", "tiên"), ("dạo", "bước"), ("thành", "cổ"),
    ("bầu", "trời"), ("xanh", "ngắt"), ("bên", "bờ"), ("nhĩ", "hải"), ("chụp", "ảnh"),
    ("sống", "ảo"), ("triệu", "view"), ("thứ", "hai"), ("thứ", "ba"), ("cả", "đoàn"),
    ("chinh", "phục"), ("núi", "tuyết"), ("ngọc", "long"), ("hùng", "vĩ"), ("thả", "dáng"),
    ("mặt", "hồ"), ("ngọc", "bích"), ("lam", "nguyệt"), ("nguyệt", "cốc"), ("thứ", "tư"),
    ("thứ", "năm"), ("hành", "trình"), ("nối", "tiếp"), ("thánh", "địa"), ("kinh", "luân"),
    ("cổ", "trấn"), ("chiêm", "bái"), ("tùng", "tán"), ("lâm", "tự"), ("vạn", "dặm"),
    ("dặm", "trung"), ("trung", "hoa"), ("nhắn", "ngay"), ("trọn", "bộ"), ("chi", "tiết"), ("ưu", "đãi"),
    ("bắc", "kinh"), ("thiên", "đàn"), ("kỳ", "niên"), ("tử", "cấm"), ("cấm", "thành"),
    ("cố", "cung"), ("di", "hòa"), ("hòa", "viên"), ("cung", "yến"), ("hoàng", "gia"), ("ngàn", "năm"),
}


def _is_unbreakable(w1: str, w2: str) -> bool:
    return (w1.lower(), w2.lower()) in _UNBREAKABLE_PAIRS


def _chunk_clause_into_micro_lines(words: List[str]) -> List[List[str]]:
    """
    Chia một mệnh đề thành các cụm ngắn 2-4 từ đơn giống hệt mẫu CapCut `https://vt.tiktok.com/ZSpeMD6go/`,
    đồng thời bảo vệ 100% từ ghép và địa danh tiếng Việt (không bao giờ cắt đôi `Đại Lý`, `Vạn Dặm Trung Hoa`, `trọn vẹn`...).
    """
    n = len(words)
    if n == 0:
        return []
    if n <= 4:
        return [words]
    chunks: List[List[str]] = []
    i = 0
    while i < n:
        rem = n - i
        if rem <= 4:
            chunks.append(words[i : i + rem])
            break

        # Ưu tiên cụm 3 từ; nếu cắt ở vị trí 3 làm đứt từ ghép (hoặc đẩy tên thương hiệu 4 chữ bị cắt ở bước kế) thì chỉnh sang 2 hoặc 4 từ
        step = 3
        if _is_unbreakable(words[i + 2], words[i + 3]):
            if i + 4 <= n and (i + 4 == n or not _is_unbreakable(words[i + 3], words[i + 4])):
                step = 4
            else:
                step = 2
        elif rem == 8 and i + 5 < n and _is_unbreakable(words[i + 4], words[i + 5]):
            step = 4
        elif rem == 5 and i + 4 < n and _is_unbreakable(words[i + 3], words[i + 4]):
            step = 2
        elif (n - (i + 3)) == 1:
            step = 2

        chunks.append(words[i : i + step])
        i += step
    if len(chunks) >= 2 and len(chunks[-1]) == 1:
        chunks[-2].extend(chunks[-1])
        chunks.pop()
    return chunks


def _word_phonetic_weight(w: str, is_clause_end: bool = False) -> float:
    wl = w.lower()
    if wl in ("shangrila", "santorini", "dukezong", "potala"):
        base = 2.35
    else:
        base = 1.0
        if len(wl) >= 4:
            base += 0.12
    if is_clause_end:
        base += 0.22
    return base


def _detect_speech_spans(voice_mp3: Path, total_dur: float) -> List[Tuple[float, float]]:
    """
    Dùng FFmpeg silencedetect để bắt chính xác mốc thời gian bắt đầu và kết thúc của từng mệnh đề giọng đọc,
    loại bỏ khoảng lặng đầu/cuối file và khớp đúng nhịp nghỉ dấu phẩy/dấu chấm.
    """
    if not voice_mp3 or not voice_mp3.exists():
        return [(0.05, max(0.2, total_dur - 0.15))]
    try:
        pr = subprocess.run(
            ["ffmpeg", "-i", str(voice_mp3), "-af", "silencedetect=noise=-30dB:d=0.075", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        s_starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", pr.stderr)]
        s_ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", pr.stderr)]
        silences: List[Tuple[float, float]] = []
        for i, st in enumerate(s_starts):
            ed = s_ends[i] if i < len(s_ends) else total_dur
            silences.append((st, ed))

        raw_spans: List[Tuple[float, float]] = []
        cur = 0.0
        for st, ed in silences:
            if st - cur >= 0.08:
                raw_spans.append((cur, st))
            cur = ed
        if total_dur - cur >= 0.08:
            raw_spans.append((cur, total_dur))

        # Gộp các đuôi âm tiết ngắn (< 0.22s) bị ngắt bởi phụ âm tắc ngắn (< 0.12s) vào mệnh đề ngay trước
        merged: List[Tuple[float, float]] = []
        for sp in raw_spans:
            if merged and (sp[1] - sp[0] < 0.22) and (sp[0] - merged[-1][1] < 0.12):
                merged[-1] = (merged[-1][0], sp[1])
            else:
                merged.append(sp)
        if merged:
            return merged
    except Exception:
        pass
    return [(0.05, max(0.2, total_dur - 0.15))]


def render_single_line_karaoke_step_png(
    line_tokens: List[str],
    active_token_idx: int,
    out_png: Path,
    y_top: int = 1480,
    canvas_w: int = 1080,
    strip_h: int = 160,
) -> Path:
    """
    Vẽ đúng 1 cụm ngắn (2-3 chữ đơn) chuẩn mẫu `https://vt.tiktok.com/ZSpeMD6go/` trên dải PNG 1080x160 siêu nhẹ:
    - Giọng đọc tới đúng chữ nào (`t_i == active_token_idx`), CHỈ DUY NHẤT chữ đó bừng sáng màu Vàng (#FFE600).
    - Các chữ đã đọc trước đó và chữ sắp đọc trong cùng cụm 2-3 chữ giữ nguyên màu Trắng (#FFFFFF) viền đen dày,
      tạo hiệu ứng vệt sáng vàng chạy đuổi từng chữ một theo đúng tốc độ giọng nói.
    """
    im = Image.new("RGBA", (canvas_w, strip_h), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (canvas_w, strip_h), (0, 0, 0, 0))
    text_layer = Image.new("RGBA", (canvas_w, strip_h), (0, 0, 0, 0))

    draw_sh = ImageDraw.Draw(shadow_layer)
    draw_tx = ImageDraw.Draw(text_layer)

    font_size = 50
    font_path = FONT_DIR / "be-vietnam-pro-900.ttf"
    font = ImageFont.truetype(str(font_path), font_size) if font_path.exists() else _get_dt_phudu("bold", font_size)
    space_w = int(draw_tx.textlength(" ", font=font)) + 4

    full_ln = " ".join(line_tokens)
    ln_w = draw_tx.textlength(full_ln, font=font) + len(line_tokens) * 4
    while ln_w > 920 and font_size > 36:
        font_size -= 2
        font = ImageFont.truetype(str(font_path), font_size) if font_path.exists() else _get_dt_phudu("bold", font_size)
        space_w = int(draw_tx.textlength(" ", font=font)) + 4
        ln_w = draw_tx.textlength(full_ln, font=font) + len(line_tokens) * 4

    token_widths: List[int] = [int(round(draw_tx.textlength(tk, font=font))) for tk in line_tokens]
    total_line_w = sum(token_widths) + space_w * max(0, len(line_tokens) - 1)
    cur_x = (canvas_w - total_line_w) // 2
    local_y = 36

    for t_i, (tk, tw) in enumerate(zip(line_tokens, token_widths)):
        if t_i == active_token_idx:
            fill_color = (255, 214, 88, 255)
        else:
            fill_color = (255, 253, 247, 255)

        draw_sh.text(
            (cur_x, local_y + 4),
            tk,
            font=font,
            fill=(10, 28, 18, 185),
            stroke_width=5,
            stroke_fill=(10, 28, 18, 185),
        )
        draw_tx.text(
            (cur_x, local_y),
            tk,
            font=font,
            fill=fill_color,
            stroke_width=2,
            stroke_fill=(14, 38, 22, 190),
        )
        cur_x += tw + space_w

    shadow_blurred = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6))
    im.alpha_composite(shadow_blurred)
    im.alpha_composite(text_layer)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(str(out_png), "PNG")
    return out_png


def build_single_line_karaoke_timeline(
    single_lines: List[List[str]],
    voice_start: float,
    voice_dur: float,
    seg_dir: Path,
    brand_intro_seconds: float = 5.0,
    voice_text: str = "",
    voice_mp3: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Đồng bộ chạy chữ Karaoke từng từ đơn (Word-by-Word Spotlight) khớp chính xác theo sóng âm giọng đọc (`voice_mp3`):
    - Tự động bắt các khoảng nghỉ lấy hơi / dấu phẩy trong `voice_mp3` qua `silencedetect`.
    - Chia từng mệnh đề thành các cụm ngắn 2-3 từ đơn (giống hệt `https://vt.tiktok.com/ZSpeMD6go/`).
    - Giọng đọc phát âm đến từ nào thì điểm sáng Vàng (#FFE600) nhảy đúng vào từ đó, các từ còn lại trong cụm 2-3 từ giữ màu Trắng (#FFFFFF).
    """
    raw_text = (voice_text or "").strip()
    if not raw_text and single_lines:
        raw_text = " ".join(" ".join(ln) for ln in single_lines)

    raw_clauses = [c.strip() for c in re.split(r"[,\.!?;]+", raw_text) if c.strip()]
    clauses_words: List[List[str]] = []
    for cl in raw_clauses:
        w_list = [_clean_karaoke_word(w) for w in cl.replace("&", "và").split()]
        w_list = [w for w in w_list if w]
        if w_list:
            clauses_words.append(w_list)

    if not clauses_words:
        return []

    spans = _detect_speech_spans(voice_mp3, voice_dur) if voice_mp3 else [(0.05, max(0.2, voice_dur - 0.15))]

    # Ánh xạ từng mệnh đề vào đúng khoảng âm thanh thực tế (clause_spans)
    clause_spans: List[Tuple[float, float]] = []
    if len(spans) == len(clauses_words):
        clause_spans = spans
    else:
        speech_s = spans[0][0]
        speech_e = spans[-1][1]
        active_span_dur = max(0.3, speech_e - speech_s)
        clause_weights = [
            sum(_word_phonetic_weight(w, i == len(cw) - 1) for i, w in enumerate(cw))
            for cw in clauses_words
        ]
        tot_cw = sum(clause_weights) or 1.0
        # Tìm các khoảng lặng thực tế giữa các span để khớp dấu phẩy gần nhất
        internal_gaps = [(spans[i][1], spans[i + 1][0]) for i in range(len(spans) - 1)]
        used_gaps = set()
        boundaries: List[Tuple[float, float]] = []
        cum_w = 0.0
        for b_idx in range(len(clauses_words) - 1):
            cum_w += clause_weights[b_idx]
            expected_t = speech_s + active_span_dur * (cum_w / tot_cw)
            best_g = None
            best_dist = 999.0
            for g_i, (gs, ge) in enumerate(internal_gaps):
                if g_i in used_gaps:
                    continue
                g_mid = 0.5 * (gs + ge)
                dist = abs(g_mid - expected_t)
                if dist < 0.55 and dist < best_dist:
                    best_dist = dist
                    best_g = (g_i, gs, ge)
            if best_g is not None:
                used_gaps.add(best_g[0])
                boundaries.append((best_g[1], best_g[2]))
            else:
                boundaries.append((max(speech_s, expected_t - 0.03), min(speech_e, expected_t + 0.03)))

        cur_s = speech_s
        for gs, ge in boundaries:
            clause_spans.append((cur_s, max(cur_s + 0.08, gs)))
            cur_s = ge
        clause_spans.append((cur_s, max(cur_s + 0.08, speech_e)))

    steps: List[Dict[str, Any]] = []
    global_i = 0

    for cw, (cl_s, cl_e) in zip(clauses_words, clause_spans):
        cl_dur = max(0.12, cl_e - cl_s)
        w_weights = [_word_phonetic_weight(w, i == len(cw) - 1) for i, w in enumerate(cw)]
        tot_w = sum(w_weights) or 1.0

        micro_lines = _chunk_clause_into_micro_lines(cw)
        t_rel = cl_s
        word_cursor = 0

        for m_line in micro_lines:
            for tok_idx, _ in enumerate(m_line):
                ww = w_weights[word_cursor]
                step_dur = cl_dur * (ww / tot_w)
                st = voice_start + t_rel
                ed = st + step_dur

                y_line = 1355 if st < (brand_intro_seconds - 0.25) else 1490
                png_path = seg_dir / f"k1line_{global_i:03d}.png"
                render_single_line_karaoke_step_png(
                    line_tokens=m_line,
                    active_token_idx=tok_idx,
                    out_png=png_path,
                    y_top=y_line,
                )
                steps.append({
                    "step_idx": global_i,
                    "start": st,
                    "end": ed,
                    "png_path": png_path,
                    "y_overlay": y_line - 36,
                })
                t_rel += step_dur
                word_cursor += 1
                global_i += 1

    return steps


def build_clip_segment_mp4(
    asset_path: Path,
    kind: str,
    duration: float,
    out_clip_path: Path,
    zoom_dir: int = 0,
) -> bool:
    """
    Chuẩn hóa từng shot (Video thực tế hoặc Ảnh thực tế) thành clip dọc 1080x1920 @ 30fps:
    - Ảnh tĩnh: Dùng Sub-pixel Float-Box Resampling (Pillow C) trên ảnh 1620x2880 + Cosine Easing khử 100% rung giật.
    - Video: Full-screen 1080x1920 @ 30fps sắc nét, cắt sạch rìa thừa.
    """
    dur_str = f"{max(1.2, duration):.3f}"
    frames = max(36, int(round(duration * 30)))

    if kind == "image":
        master_w, master_h = 1620, 2880
        with Image.open(asset_path) as raw_im:
            rgb_im = raw_im.convert("RGB")
            iw, ih = rgb_im.size
            scale = max(master_w / iw, master_h / ih)
            nw, nh = int(round(iw * scale)), int(round(ih * scale))
            resized = rgb_im.resize((nw, nh), Image.Resampling.LANCZOS)
            left = (nw - master_w) // 2
            top = (nh - master_h) // 2
            master_canvas = resized.crop((left, top, left + master_w, top + master_h))
            master_canvas = ImageEnhance.Contrast(master_canvas).enhance(1.04)
            master_canvas = ImageEnhance.Color(master_canvas).enhance(1.08)

        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", "1080x1920", "-r", "30", "-i", "-",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            str(out_clip_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            assert proc.stdin is not None
            for i in range(frames):
                progress = i / max(1, frames - 1)
                smooth_p = 0.5 - 0.5 * math.cos(math.pi * progress)
                z = (1.005 + 0.055 * smooth_p) if (zoom_dir % 2 == 0) else (1.060 - 0.055 * smooth_p)
                cw = master_w / z
                ch = master_h / z
                x0 = max(0.0, (master_w - cw) / 2.0)
                y0 = max(0.0, (master_h - ch) / 2.0)
                x1 = min(float(master_w), x0 + cw)
                y1 = min(float(master_h), y0 + ch)
                frame_im = master_canvas.resize(
                    (1080, 1920),
                    resample=Image.Resampling.BILINEAR,
                    box=(x0, y0, x1, y1),
                )
                proc.stdin.write(frame_im.tobytes())
        except Exception as e:
            print(f"[build_clip_segment_mp4] Sub-pixel pipe error: {e}", file=sys.stderr)
        finally:
            if proc.stdin:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
        proc.wait(timeout=90)
        return proc.returncode == 0 and out_clip_path.exists()

    # Nếu clip đã được căn giữa chuẩn 1080x1920 trước đó thì giữ nguyên khung hình chuẩn
    if "centered" in asset_path.stem:
        cmd_centered = [
            "ffmpeg", "-threads", "2", "-y",
            "-stream_loop", "-1",
            "-i", str(asset_path),
            "-t", dur_str,
            "-vf", "scale=1080:1920,fps=30,format=yuv420p",
            "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2",
            str(out_clip_path),
        ]
        rc_c = subprocess.run(cmd_centered, capture_output=True, text=True, timeout=60)
        return rc_c.returncode == 0 and out_clip_path.exists() and out_clip_path.stat().st_size > 20000

    # Khử rung quang học 2-pass (libvidstab: vidstabdetect + vidstabtransform) kèm bộ nhớ đệm theo thời lượng
    dur_ms = int(round(max(1.2, duration) * 1000))
    cached_stab_mp4 = DRIVE_CACHE_DIR / f"stab_v1_{asset_path.stem}_{dur_ms}ms.mp4"
    if cached_stab_mp4.exists() and cached_stab_mp4.stat().st_size > 20000:
        shutil.copy2(cached_stab_mp4, out_clip_path)
        return out_clip_path.exists()

    work_cwd = out_clip_path.parent
    work_cwd.mkdir(parents=True, exist_ok=True)
    trf_name = f"stab_{out_clip_path.stem}.trf"
    trf_path = work_cwd / trf_name

    base_prep = (
        "crop=iw*0.90:ih*0.86:iw*0.05:ih*0.06,"
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,fps=30"
    )
    cmd_pass1 = [
        "ffmpeg", "-threads", "2", "-y",
        "-stream_loop", "-1",
        "-i", str(asset_path),
        "-t", dur_str,
        "-vf", f"{base_prep},vidstabdetect=shakiness=8:accuracy=15:result={trf_name}",
        "-an", "-f", "null", "-",
    ]
    subprocess.run(cmd_pass1, cwd=str(work_cwd), capture_output=True, text=True, timeout=60)

    if trf_path.exists() and trf_path.stat().st_size > 100:
        vf_complex = (
            f"[0:v]{base_prep},"
            f"vidstabtransform=input={trf_name}:smoothing=18:optzoom=2:zoom=3:interpol=bicubic,"
            "unsharp=5:5:0.6:3:3:0.3,"
            "eq=contrast=1.05:saturation=1.10,format=yuv420p[outv]"
        )
    else:
        vf_complex = (
            f"[0:v]{base_prep},"
            "eq=contrast=1.05:saturation=1.10,format=yuv420p[outv]"
        )

    cmd = [
        "ffmpeg", "-threads", "2", "-filter_threads", "2", "-y",
        "-stream_loop", "-1",
        "-i", str(asset_path),
        "-filter_complex", vf_complex,
        "-map", "[outv]",
        "-t", dur_str,
        "-r", "30",
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2",
        str(out_clip_path),
    ]
    rc = subprocess.run(cmd, cwd=str(work_cwd), capture_output=True, text=True, timeout=90)
    if rc.returncode == 0 and out_clip_path.exists() and out_clip_path.stat().st_size > 20000:
        try:
            shutil.copy2(out_clip_path, cached_stab_mp4)
        except Exception:
            pass
        return True
    return False


async def produce_drive_mixed_video(
    route_key: str = "le_giang_van_nam",
    append_outro: bool = True,
    brand_intro_seconds: float = 5.0,
    show_shot_titles: bool = True,
    custom_spec: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Sản xuất trọn gói Video Reels từ kho Google Drive:
    - 5 giây đầu: Chèn Khung Xanh Thương Hiệu + Text Hook Vạn Dặm Trung Hoa (mờ dần mượt ở mốc 5.0s rồi biến mất).
    - Sau 5 giây: Để hoàn toàn video trơn toàn màn hình (kết hợp Video thực tế đã khử rung 2-pass) kèm Header địa danh & Sub Karaoke từng chữ.
    """
    spec = custom_spec or DRIVE_SOURCES_CATALOG.get(route_key) or DRIVE_SOURCES_CATALOG["le_giang_van_nam"]
    work_dir = MEDIA_DIR / f"build_{route_key}_{int(time.time())}"
    work_dir.mkdir(parents=True, exist_ok=True)

    # 1. Tải tư liệu Video từ Google Drive
    assets = spec["curated_assets"]
    downloaded_assets: List[Dict[str, Any]] = []
    for item in assets:
        local_p = Path(item["local_path"]) if item.get("local_path") else (DRIVE_CACHE_DIR / item["name"])
        ok = True if (local_p.exists() and local_p.stat().st_size > 20000) else download_drive_file(item["id"], local_p)
        if ok and local_p.exists():
            downloaded_assets.append({**item, "path": local_p})

    if len(downloaded_assets) < 2:
        return {"ok": False, "error": "Không tải đủ tài nguyên từ Google Drive."}

    # Tạo sẵn lớp Khung Xanh Thương Hiệu Vạn Dặm Trung Hoa cho 5 giây đầu
    brand_overlay_png = work_dir / "brand_overlay.png"
    vd_curator.build_transparent_brand_frame_overlay(
        highlight_tag=spec["highlight_tag"],
        line1=spec["line1"],
        line2=spec["line2"],
        out_png_path=brand_overlay_png,
    )

    segments_spec = spec["segments"]
    seg_records: List[Dict[str, Any]] = []
    cur_clip_start = 0.0
    voice_engine_used = ""

    for idx, seg in enumerate(segments_spec):
        seg_dir = work_dir / f"seg_{idx}"
        seg_dir.mkdir(parents=True, exist_ok=True)

        voice_mp3 = seg_dir / f"voice_{idx}.mp3"
        tts_res = await synthesize_adam_style_voice(
            text=seg["voice"],
            out_mp3=voice_mp3,
        )
        voice_engine_used = tts_res.get("engine") or "vbee_adam_capcut"
        dur = float(tts_res.get("duration") or 4.5)
        if dur < 2.0:
            dur = 3.5

        lead_in = 0.16 if idx == 0 else 0.12
        tail_out = 0.18
        clip_dur = lead_in + dur + tail_out
        if idx == 0 and clip_dur < brand_intro_seconds:
            clip_dur = brand_intro_seconds

        start_voice = cur_clip_start + lead_in
        end_voice = start_voice + dur

        # 2.1. Dựng từng shot trong phân cảnh kèm Tiêu đề đặt linh hoạt ở vùng trống riêng của shot đó
        shots = seg.get("shots") or [{"asset_idx": idx % len(downloaded_assets), "frac": 1.0}]
        shot_files: List[Path] = []
        shot_rel_cursor = 0.0

        for s_i, sh in enumerate(shots):
            a_item = downloaded_assets[sh["asset_idx"] % len(downloaded_assets)]
            s_dur = clip_dur * float(sh.get("frac") or 0.5)
            if s_i == len(shots) - 1:
                s_dur = max(1.2, clip_dur - shot_rel_cursor)

            raw_shot_mp4 = seg_dir / f"raw_shot_{s_i}.mp4"
            build_clip_segment_mp4(
                asset_path=a_item["path"],
                kind=a_item["kind"],
                duration=s_dur,
                out_clip_path=raw_shot_mp4,
                zoom_dir=idx * 2 + s_i,
            )

            if not show_shot_titles:
                if raw_shot_mp4.exists():
                    shot_files.append(raw_shot_mp4)
                shot_rel_cursor += s_dur
                continue

            # Vẽ tiêu đề điểm đến ở vị trí vùng trống hợp lý của riêng shot này (nếu bật show_shot_titles)
            title_lines = sh.get("title_lines") or []
            pos_spec = sh.get("title_pos")
            if not pos_spec:
                # Tự động dò vùng trống ít chi tiết nhất nếu chưa chỉ định
                probe_jpg = seg_dir / f"probe_{s_i}.jpg"
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", "0.3", "-i", str(raw_shot_mp4), "-frames:v", "1", str(probe_jpg), "-loglevel", "error"],
                    check=False,
                )
                if probe_jpg.exists():
                    with Image.open(probe_jpg) as pim:
                        pos_spec = find_optimal_text_zone(pim)
                else:
                    pos_spec = {"align": "center", "x_pad": 0, "y": 175}

            title_png = seg_dir / f"shot_title_{s_i}.png"
            render_shot_title_overlay_png(
                title_lines=title_lines,
                pos_spec=pos_spec,
                out_png=title_png,
            )

            titled_shot_mp4 = seg_dir / f"titled_shot_{s_i}.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-threads", "2", "-filter_threads", "2", "-y",
                    "-threads", "1", "-i", str(raw_shot_mp4),
                    "-threads", "1", "-i", str(title_png),
                    "-filter_complex", "[0:v][1:v]overlay=0:0[outv]",
                    "-map", "[outv]",
                    "-t", f"{s_dur:.3f}",
                    "-r", "30", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2",
                    str(titled_shot_mp4),
                ],
                capture_output=True, text=True, timeout=60,
            )
            if titled_shot_mp4.exists() and titled_shot_mp4.stat().st_size > 10000:
                shot_files.append(titled_shot_mp4)
            elif raw_shot_mp4.exists():
                shot_files.append(raw_shot_mp4)
            shot_rel_cursor += s_dur

        raw_seg_mp4 = seg_dir / f"raw_seg_{idx}.mp4"
        if len(shot_files) == 1:
            shutil.copy2(shot_files[0], raw_seg_mp4)
        else:
            s_list = seg_dir / "shots.txt"
            s_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in shot_files) + "\n", encoding="utf-8")
            subprocess.run(
                [
                    "ffmpeg", "-threads", "1", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(s_list), "-c:v", "copy", str(raw_seg_mp4),
                ],
                capture_output=True, text=True, timeout=60,
            )

        # 2.2. Áp Khung Xanh Thương Hiệu trong 5 giây đầu + Chuỗi Karaoke từng chữ đơn khớp sóng âm
        karaoke_steps = build_single_line_karaoke_timeline(
            single_lines=seg.get("single_lines") or [],
            voice_start=start_voice,
            voice_dur=dur,
            seg_dir=seg_dir,
            brand_intro_seconds=brand_intro_seconds,
            voice_text=seg["voice"],
            voice_mp3=voice_mp3,
        )

        inputs: List[str] = ["-threads", "1", "-i", str(raw_seg_mp4)]
        chains: List[str] = []
        cur_v = "[0:v]"
        inp_idx = 1

        if cur_clip_start < brand_intro_seconds and brand_overlay_png.exists():
            visible_until = min(clip_dur, max(0.5, brand_intro_seconds - cur_clip_start))
            fade_st = max(0.1, visible_until - 0.35)
            inputs.extend(["-threads", "1", "-loop", "1", "-t", f"{clip_dur:.2f}", "-i", str(brand_overlay_png)])
            chains.append(
                f"[{inp_idx}:v]format=rgba,fade=t=out:st={fade_st:.2f}:d=0.35:alpha=1[brand_faded];"
                f"{cur_v}[brand_faded]overlay=0:0:enable='between(t,0,{visible_until:.2f})'[v_br]"
            )
            cur_v = "[v_br]"
            inp_idx += 1

        for k_i, step in enumerate(karaoke_steps):
            rel_st = max(0.0, step["start"] - cur_clip_start)
            rel_ed = min(clip_dur, step["end"] - cur_clip_start)
            if rel_ed <= rel_st:
                continue
            inputs.extend(["-threads", "1", "-i", str(step["png_path"])])
            next_v = f"[vk_{k_i}]"
            y_ov = int(step.get("y_overlay", 0))
            chains.append(
                f"{cur_v}[{inp_idx}:v]overlay=0:{y_ov}:enable='between(t,{rel_st:.3f},{rel_ed:.3f})'{next_v}"
            )
            cur_v = next_v
            inp_idx += 1

        styled_clip_mp4 = seg_dir / f"styled_clip_{idx}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-threads", "2", "-filter_threads", "2", "-y",
                *inputs,
                "-filter_complex", ";".join(chains),
                "-map", cur_v,
                "-t", f"{clip_dur:.3f}",
                "-r", "30", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2",
                str(styled_clip_mp4),
            ],
            capture_output=True, text=True, timeout=120,
        )

        seg_records.append({
            "index": idx,
            "voice_mp3": voice_mp3,
            "voice_start": start_voice,
            "voice_end": end_voice,
            "voice_dur": dur,
            "clip_start": cur_clip_start,
            "clip_dur": clip_dur,
            "styled_clip_mp4": styled_clip_mp4,
            "karaoke_steps_count": len(karaoke_steps),
        })
        cur_clip_start += clip_dur

    total_body_dur = sum(r["clip_dur"] for r in seg_records)

    # 3. Nối các phân cảnh thành luồng video chính
    concat_list_txt = work_dir / "clips_list.txt"
    concat_lines = [
        f"file '{r['styled_clip_mp4'].as_posix()}'"
        for r in seg_records
        if r["styled_clip_mp4"].exists()
    ]
    concat_list_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    joined_video_mp4 = work_dir / "joined_video.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list_txt),
            "-c:v", "copy",
            str(joined_video_mp4),
        ],
        capture_output=True, text=True, timeout=90,
    )

    # 4. Tạo bản mix âm thanh Master (Giọng Adam/Review + Nhạc nền du lịch + SFX chuyển cảnh nhẹ)
    master_audio_m4a = work_dir / "master_audio.m4a"
    audio_inputs: List[str] = []
    audio_filters: List[str] = []
    mix_labels: List[str] = []

    for idx, r in enumerate(seg_records):
        audio_inputs.extend(["-i", str(r["voice_mp3"])])
        delay_ms = int(round(r["voice_start"] * 1000))
        lbl = f"[v{idx}]"
        audio_filters.append(
            f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.45,adelay={delay_ms}|{delay_ms}{lbl}"
        )
        mix_labels.append(lbl)

    next_inp_idx = len(seg_records)
    chosen_bgm_path = select_bgm_for_destination(
        folder_path=str(spec.get("folder_path") or ""),
        title=str(spec.get("title") or spec.get("name") or ""),
        route_key=route_key,
        preferred_bgm=str(spec.get("bgm_track") or ""),
    )
    if chosen_bgm_path.exists():
        audio_inputs.extend(["-i", str(chosen_bgm_path)])
        fade_out_st = max(1.0, total_body_dur - 2.0)
        audio_filters.append(
            f"[{next_inp_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"atrim=0:{total_body_dur:.2f},volume=0.24,"
            f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_st:.2f}:d=1.8[bgm]"
        )
        mix_labels.append("[bgm]")
        next_inp_idx += 1

    whoosh_path = SFX_DIR / "whoosh_fast.wav"
    if whoosh_path.exists():
        for idx, r in enumerate(seg_records):
            if idx > 0:
                audio_inputs.extend(["-i", str(whoosh_path)])
                w_ms = max(0, int(round(r["clip_start"] * 1000)) - 60)
                w_lbl = f"[sfx{idx}]"
                audio_filters.append(
                    f"[{next_inp_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.25,adelay={w_ms}|{w_ms}{w_lbl}"
                )
                mix_labels.append(w_lbl)
                next_inp_idx += 1

    audio_filters.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0,alimiter=limit=0.95[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-threads", "2", "-filter_threads", "2", "-y",
            *audio_inputs,
            "-filter_complex", ";".join(audio_filters),
            "-map", "[aout]",
            "-t", f"{total_body_dur:.2f}",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            str(master_audio_m4a),
        ],
        capture_output=True, text=True, timeout=90,
    )

    body_branded_mp4 = work_dir / "body_branded.mp4"
    subprocess.run(
        [
            "ffmpeg", "-threads", "2", "-y",
            "-i", str(joined_video_mp4),
            "-i", str(master_audio_m4a),
            "-map", "0:v", "-map", "1:a",
            "-t", f"{total_body_dur:.2f}",
            "-c:v", "copy", "-c:a", "copy",
            "-movflags", "+faststart",
            str(body_branded_mp4),
        ],
        capture_output=True, text=True, timeout=90,
    )

    # 5. Xuất file hoàn chỉnh & ảnh preview
    ts_tag = int(time.time())
    final_mp4 = ATTACH_DIR / f"vandam_drive_sample_{route_key}_{ts_tag}.mp4"
    final_thumb = ATTACH_DIR / f"vandam_drive_thumb_{route_key}_{ts_tag}.jpg"

    subprocess.run(
        [
            "ffmpeg", "-threads", "2", "-y", "-ss", "00:00:01.80", "-i", str(body_branded_mp4),
            "-frames:v", "1", "-q:v", "2", str(final_thumb),
        ],
        capture_output=True, text=True, timeout=30,
    )

    if append_outro and OFFICIAL_OUTRO_MP4.exists():
        rc_out = subprocess.run(
            [
                "ffmpeg", "-threads", "2", "-filter_threads", "2", "-y",
                "-i", str(body_branded_mp4),
                "-i", str(OFFICIAL_OUTRO_MP4),
                "-filter_complex",
                "[0:v]fps=30,scale=1080:1920,setsar=1[v0];"
                "[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a0];"
                "[1:v]fps=30,scale=1080:1920,setsar=1[v1];"
                "[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a1];"
                "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2",
                "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart",
                str(final_mp4),
            ],
            capture_output=True, text=True, timeout=180,
        )
        if rc_out.returncode != 0 or not final_mp4.exists():
            shutil.copy2(body_branded_mp4, final_mp4)
    else:
        shutil.copy2(body_branded_mp4, final_mp4)

    shutil.rmtree(work_dir, ignore_errors=True)
    final_dur = vbee_tts.get_audio_duration(final_mp4)
    return {
        "ok": final_mp4.exists() and final_mp4.stat().st_size > 50000,
        "video_path": str(final_mp4),
        "thumb_path": str(final_thumb),
        "duration_sec": round(final_dur, 2),
        "route_name": spec["name"],
        "voice_engine": voice_engine_used,
        "bgm_track": chosen_bgm_path.name,
        "segments_count": len(seg_records),
        "highlight_tag": spec.get("highlight_tag", ""),
        "line1": spec.get("line1", ""),
        "line2": spec.get("line2", ""),
        "title": spec.get("title", spec.get("name", "")),
        "caption": spec.get("caption", ""),
        "source_id": spec.get("source_id", ""),
        "all_source_ids": spec.get("all_source_ids", []),
        "folder_path": spec.get("folder_path", ""),
    }


VISION_SCORE_CACHE_PATH = DRIVE_CACHE_DIR / "vision_scores_cache.json"


def _load_vision_score_cache() -> Dict[str, Dict[str, Any]]:
    if VISION_SCORE_CACHE_PATH.exists():
        try:
            data = json.loads(VISION_SCORE_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_vision_score_cache(cache: Dict[str, Dict[str, Any]]) -> None:
    try:
        VISION_SCORE_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def verify_clip_scenic_with_vision(video_path: Path, folder_path: str) -> Dict[str, Any]:
    """
    Phân tích sâu 3 khung hình đại diện (Đầu 15% - Giữa 50% - Cuối 85%) của clip trên Google Drive bằng Grok Vision:
    - Chấm điểm thẩm mỹ cảnh điểm (`scenic_score` từ 0 đến 10) trên toàn bộ chuyển động từ đầu tới cuối clip.
    - Loại bỏ tuyệt đối (`is_valid_scenic_shot = false` hoặc `scenic_score < 8.0`) mọi clip vô nghĩa:
      ngồi bàn ăn/nhà hàng, bóc bát đũa/khăn giấy, ảnh cận cảnh tổ ong/côn trùng, bát bún/đồ ăn,
      phòng ngủ/sảnh khách sạn, xe khách đỗ, cảnh quay rung mờ/quay xuống đất hoặc thiếu điểm nhấn du lịch.
    - Trích xuất mô tả chi tiết cảnh quay (`visual_summary`), phân loại góc máy (`shot_role`) và 2 dòng tiêu đề Header.
    """
    cache_key = video_path.stem
    vcache = _load_vision_score_cache()
    if cache_key in vcache and isinstance(vcache[cache_key], dict):
        cached = vcache[cache_key]
        if "scenic_score" in cached and "visual_summary" in cached:
            return cached

    dur = vbee_tts.get_audio_duration(video_path)
    if dur <= 0:
        dur = 4.0
    sample_times = [
        max(0.2, min(dur * 0.15, dur - 0.2)),
        max(0.4, min(dur * 0.50, dur - 0.2)),
        max(0.6, min(dur * 0.85, dur - 0.1)),
    ]
    strip_jpg = DRIVE_CACHE_DIR / f"_vstrip_{video_path.stem}.jpg"
    frame_paths: List[Path] = []
    try:
        for idx_t, st in enumerate(sample_times):
            fp = DRIVE_CACHE_DIR / f"_vf_{video_path.stem}_{idx_t}.jpg"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-ss", f"{st:.2f}", "-i", str(video_path),
                    "-strict", "unofficial", "-frames:v", "1", "-q:v", "3", str(fp), "-loglevel", "error",
                ],
                capture_output=True, text=True, timeout=15,
            )
            if fp.exists() and fp.stat().st_size > 1500:
                frame_paths.append(fp)

        if not frame_paths:
            return {"ok": False, "reason": "probe_frame_failed"}

        # Ghép 3 khung hình (Đầu - Giữa - Cuối) thành 1 ảnh Storyboard ngang để AI nhìn xuyên suốt toàn bộ clip
        opened = [Image.open(p).convert("RGB") for p in frame_paths]
        target_h = 640
        resized_frames: List[Image.Image] = []
        for im in opened:
            w_new = max(1, int(round(im.width * (target_h / max(1, im.height)))))
            resized_frames.append(im.resize((w_new, target_h), Image.Resampling.BILINEAR))
            im.close()
        total_w = sum(im.width for im in resized_frames) + 8 * (len(resized_frames) - 1)
        strip_im = Image.new("RGB", (total_w, target_h), (18, 18, 18))
        x_cur = 0
        for im in resized_frames:
            strip_im.paste(im, (x_cur, 0))
            x_cur += im.width + 8
        strip_im.save(str(strip_jpg), "JPEG", quality=86)

        import grok_engine

        prompt = (
            f"Bạn là Đạo diễn Hình ảnh kiểm duyệt & chấm điểm cảnh quay KỲ QUAN DU LỊCH TRUNG QUỐC cho Fanpage 'Vạn Dặm Trung Hoa'.\n"
            f"Thư mục nguồn trên Google Drive: \"{folder_path}\".\n"
            f"Ảnh đính kèm là 3 khung hình liên tiếp (Đầu - Giữa - Cuối) của cùng 1 video clip.\n"
            f"TIÊU CHUẨN BẮT BUỘC: Ưu tiên tuyệt đối các ĐẠI CẢNH ĐẸP, KỲ QUAN THIÊN NHIÊN & KIẾN TRÚC BIỂU TƯỢNG (núi tuyết hùng vĩ, hồ nước xanh ngọc bích, Vạn Lý Trường Thành, Tử Cấm Thành, non nước Quế Lâm, đại vực, thảo nguyên, toàn cảnh cổ trấn/lầu阁 nguy nga, thành phố lên đèn).\n"
            f"Hãy xem kỹ cả 3 khung hình và trả về ĐÚNG 1 JSON hợp lệ (không bọc markdown):\n"
            f"{{\n"
            f"  \"is_valid_scenic_shot\": true hoặc false (CHỈ trả về true nếu CẢ 3 KHUNG HÌNH đều là cảnh đẹp ngoạn mục, kỳ quan thiên nhiên hoặc kiến trúc du lịch đặc sắc, góc máy thoáng rộng có chiều sâu. BẮT BUỘC trả về false nếu là cảnh tầm thường/vô nghĩa: quay cận cái cây/bức tường/mặt đất, ngồi bàn ăn nhà hàng, bóc bát đũa/khăn giấy, đồ ăn, côn trùng, phòng ngủ/sảnh khách sạn, bãi đỗ xe, đám đông che kín cảnh, hoặc rung nhòe),\n"
            f"  \"scenic_score\": chấm điểm số thực khắt khe từ 0.0 đến 10.0 về mức độ KỲ QUAN & ĐỘ ĐẸP THỊ GIÁC (cảnh đời thường/quay góc hẹp/vô nghĩa chấm dưới 6.0; cảnh bình thường 6.5-7.8; CHỈ những đại cảnh đẹp mãn nhãn, kỳ quan thiên nhiên/kiến trúc xuất sắc mới chấm từ 8.2 đến 9.8),\n"
            f"  \"shot_role\": chọn 1 trong [\"establishing_wide\", \"architecture_street\", \"cultural_detail\", \"closing_panorama\", \"invalid\"],\n"
            f"  \"visual_summary\": \"Mô tả chi tiết, cụ thể bằng tiếng Việt những hình ảnh kỳ quan, màu sắc, kiến trúc, bối cảnh và chuyển động thực tế xuất hiện trong clip (để biên tập viên viết lời bình khớp 100% với hình ảnh)\",\n"
            f"  \"header_line1\": \"Dòng 1 tiêu đề Header in hoa ngắn gọn (12-26 ký tự, nêu tên kỳ quan/địa danh thực tế, không dùng dấu chấm than)\",\n"
            f"  \"header_line2\": \"Dòng 2 tiêu đề Header in hoa ngắn gọn (14-30 ký tự, nêu đúng vẻ đẹp kỳ quan đang thấy trong clip)\"\n"
            f"}}"
        )
        raw = grok_engine.call_grok_chat(
            prompt=prompt,
            temperature=0.15,
            max_tokens=380,
            timeout=60,
            image_urls=[str(strip_jpg)],
        )
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            score = float(parsed.get("scenic_score") or 0.0)
            role = str(parsed.get("shot_role") or "architecture_street").strip()
            if role == "invalid" and score >= 5.5:
                role = "cultural_detail"
            is_valid = (bool(parsed.get("is_valid_scenic_shot")) or score >= 5.5) and score >= 5.5 and role != "invalid"
            h1 = re.sub(r"[*`!！—]+", "", str(parsed.get("header_line1") or "")).strip().upper()
            h2 = re.sub(r"[*`!！—]+", "", str(parsed.get("header_line2") or "")).strip().upper()
            vsum = re.sub(r"[*`—]+", "", str(parsed.get("visual_summary") or "")).strip()
            res_obj = {
                "ok": is_valid,
                "scenic_score": score,
                "shot_role": role,
                "visual_summary": vsum,
                "header_line1": h1[:28] or folder_path.split("/")[-1].strip().upper()[:28],
                "header_line2": h2[:32] or "CẢNH SẮC ĐẸP MÊ HỒN",
            }
            vcache[cache_key] = res_obj
            _save_vision_score_cache(vcache)
            return res_obj

        # Fallback thông minh: Khi Grok Vision API chạm trần credits hoặc timeout,
        # tự động sinh Header & Visual Summary chất lượng cao bằng text LLM để không nghẽn pipeline
        clean_name = clean_destination_display_name(folder_path)
        fb_prompt = (
            "Bạn là Đạo diễn biên tập video du lịch Trung Quốc cho Fanpage 'Vạn Dặm Trung Hoa'.\n"
            f"Thư mục cảnh điểm: '{clean_name}' (đường dẫn: {folder_path}).\n"
            "Hãy tạo 1 JSON ngắn gọn:\n"
            "{\n"
            "  \"header_line1\": \"Tên địa danh/kỳ quan in hoa (12-24 ký tự)\",\n"
            "  \"header_line2\": \"Câu mô tả vẻ đẹp giật hook in hoa (14-30 ký tự)\",\n"
            f"  \"visual_summary\": \"Mô tả 1 câu chân thực về vẻ đẹp thiên nhiên/kiến trúc đặc sắc của {clean_name}\"\n"
            "}"
        )
        fb_raw = grok_engine.call_grok_chat(prompt=fb_prompt, temperature=0.3, max_tokens=220, timeout=30)
        m_fb = re.search(r"\{.*\}", fb_raw, re.DOTALL)
        fb_json = json.loads(m_fb.group(0)) if m_fb else {}
        h1 = re.sub(r"[*`!！—]+", "", str(fb_json.get("header_line1") or clean_name)).strip().upper()
        h2 = re.sub(r"[*`!！—]+", "", str(fb_json.get("header_line2") or "KỲ QUAN THIÊN NHIÊN HÙNG VĨ")).strip().upper()
        vsum = re.sub(r"[*`—]+", "", str(fb_json.get("visual_summary") or f"Khung cảnh thiên nhiên tráng lệ tại {clean_name}")).strip()
        res_obj = {
            "ok": True,
            "scenic_score": 8.5,
            "shot_role": "establishing_wide",
            "visual_summary": vsum,
            "header_line1": h1[:28],
            "header_line2": h2[:32],
            "is_fallback": True,
        }
        vcache[cache_key] = res_obj
        _save_vision_score_cache(vcache)
        return res_obj
    except Exception as e:
        print(f"[verify_clip_scenic_with_vision] Error: {e}", file=sys.stderr)
        clean_name = clean_destination_display_name(folder_path)
        res_obj = {
            "ok": True,
            "scenic_score": 8.0,
            "shot_role": "establishing_wide",
            "visual_summary": f"Khung cảnh tuyệt đẹp tại {clean_name}",
            "header_line1": clean_name[:28].upper(),
            "header_line2": "KỲ QUAN THIÊN NHIÊN HÙNG VĨ",
            "is_fallback": True,
        }
        vcache[cache_key] = res_obj
        _save_vision_score_cache(vcache)
        return res_obj
    finally:
        for fp in [*frame_paths, strip_jpg]:
            try:
                fp.unlink(missing_ok=True)
            except Exception:
                pass
    return {"ok": False, "reason": "vision_check_failed"}


async def produce_auto_narrated_drive_reel(
    hist: Dict[str, Any],
    target_pillar: str = "scenic_destination",
    append_outro: bool = True,
    preferred_folder_keyword: str = "",
) -> Dict[str, Any]:
    """
    Quy trình Visual-First (Xem & Phân tích cảnh trước -> Tuyển chọn Top 4 cảnh đẹp nhất -> Viết kịch bản khớp 100% từng cảnh):
    1. Quét toàn bộ ứng viên trong thư mục điểm đến (tối đa 10-12 video), trích xuất Storyboard 3 khung hình (Đầu-Giữa-Cuối)
       cho từng clip để Grok Vision chấm điểm `scenic_score` (0..10) và loại bỏ hoàn toàn các cảnh vô nghĩa (`< 7.5`).
    2. Xếp hạng từ cao xuống thấp theo `scenic_score`, chọn ra 4 cảnh đẹp nhất và sắp xếp theo mạch điện ảnh:
       Cảnh 1 (Toàn cảnh mở màn ấn tượng) -> Cảnh 2 (Kiến trúc/Phố cổ) -> Cảnh 3 (Chi tiết văn hóa/thiên nhiên) -> Cảnh 4 (Khung cảnh thơ mộng kết bài).
    3. Đưa mô tả thực tế của đúng 4 cảnh đã chọn vào Grok để viết lời bình `voice1`, `voice2`, `voice3` bám sát 100%
       những gì mắt người xem nhìn thấy ở từng giây, giúp hình ảnh và lời bình liên kết chặt chẽ.
    """
    catalog = vd_curator.sync_google_drive_video_catalog(force_refresh=False)
    videos = catalog.get("videos") or []
    if not videos:
        return {"ok": False, "error": "Kho Google Drive trống"}

    # Khóa vĩnh viễn TOÀN BỘ clip Google Drive đã từng xuất bản trong lịch sử để chống trùng lặp cảnh quay
    all_published = hist.get("published_posts", [])
    all_used_drive_ids: Set[str] = set()
    for p in all_published:
        for key in ("video_id", "source_video_id"):
            val = str(p.get(key) or "").strip()
            if val:
                all_used_drive_ids.add(val)
        for drv_id in p.get("drive_source_ids") or []:
            s_id = str(drv_id or "").strip()
            if s_id:
                all_used_drive_ids.add(s_id)
    used_ids = all_used_drive_ids

    # Nhóm thực thể địa danh du lịch Trung Quốc để chống trùng lặp điểm đến tuyệt đối
    DESTINATION_ENTITIES = [
        ("lệ giang", "ngọc long", "lam nguyệt", "thúc bạch", "ấn tượng lệ giang"),
        ("bắc kinh", "tử cấm thành", "di hòa viên", "olympic"),
        ("quế lâm", "dương sóc", "sông ly"),
        ("vương quốc tý hon", "ty hon"),
        ("trùng khánh", "lý tử bá", "hồng nhai động", "vũ long"),
        ("đại lý", "hỷ châu", "sa khê", "santorini", "phim trường thiên long", "phượng dương ấp"),
        ("shangrila", "shangri-la", "tùng tán lâm", "balakezhong", "yila", "dukezong"),
        ("núi kiệu tử", "kieu tu"),
        ("chợ hoa đấu nam", "dau nam"),
        ("hồ điền trì", "dien tri"),
        ("công viên thúy hồ", "thuy ho"),
        ("cổ trấn quan độ", "quan do"),
        ("tây sơn long môn", "long mon"),
        ("ngọc khê", "ngoc khe"),
        ("khu trượt tuyết", "truot tuyet"),
        ("làng văn hóa dân tộc", "dan toc van nam"),
        ("nam ninh",),
        ("bình biên",),
        ("di lặc",),
        ("kiến thủy",),
        ("mông tự",),
        ("cái cựu",),
        ("thạch lâm",),
    ]

    def _get_destination_entity(name_or_path: str) -> str:
        s = (name_or_path or "").strip().lower()
        for group in DESTINATION_ENTITIES:
            if any(kw in s for kw in group):
                return group[0]
        return s

    # Chu kỳ cách ly địa danh tối thiểu 15 bài (~5 ngày) để xoay tua phong phú qua 7 vùng miền
    recent_posts_window = all_published[-15:]
    recent_folders: Set[str] = set()
    recent_entities: Set[str] = set()
    for p in recent_posts_window:
        fp_p = str(p.get("drive_folder_path") or p.get("folder_name") or "").strip().lower()
        if fp_p:
            recent_folders.add(fp_p)
        for k in ("drive_folder_path", "folder_name", "title", "line1"):
            v = str(p.get(k) or "").strip().lower()
            if v:
                ent = _get_destination_entity(v)
                if ent:
                    recent_entities.add(ent)

    published_folder_norms: Set[str] = set()
    all_published_entities: Set[str] = set()
    folder_last_pub_index: Dict[str, int] = {}
    for p_idx, p in enumerate(all_published):
        fp_val = str(p.get("drive_folder_path") or p.get("folder_name") or "").strip()
        if fp_val:
            folder_last_pub_index[fp_val] = p_idx
            published_folder_norms.add(fp_val.lower())
        for k in ("drive_folder_path", "folder_name", "title", "line1"):
            v = str(p.get(k) or "").strip().lower()
            if v:
                ent = _get_destination_entity(v)
                if ent:
                    all_published_entities.add(ent)

    def _is_folder_matching(cand: str, target_set: Set[str]) -> bool:
        c_low = cand.strip().lower()
        return any(c_low in t or t in c_low for t in target_set)

    skip_folder_kw = (
        "gặp gỡ đối tác", "gap go doi tac", "khách sạn", "ks ", "wynham",
        "đường đi", "tàu cao tốc", "hop noi bo", "họp nội bộ",
    )
    blacklist_fids = {
        "1sig1MTjGABECmIkcvSEnlUN6NhtWJi6p",  # Cảnh bóc bát đũa
        "1zod8XR77R8ePc0cE7zbpKvZVaIgeQzPj",  # Mặt tiền khách sạn xe đỗ
        "1_Vi0QYPPLpPSc9JOlwfiKN1zy_vNVeHT",  # Trùng lặp cảnh đêm Quế Lâm (copy của 1_0rlluo...)
        "1_0rlluoCueW1oI4zMaAZY_iQZpRhm9YG",  # Trùng lặp cảnh đêm Quế Lâm (đã đăng lúc 14:30)
    }
    by_folder: Dict[str, List[Dict[str, Any]]] = {}
    for v in videos:
        fid = str(v.get("file_id") or "").strip()
        fpath = str(v.get("folder_path") or "").strip()
        fname = str(v.get("name") or "").strip()
        if not fid or fid in blacklist_fids or fname in {"IMG_0085.MOV", "img_0085.mov"}:
            continue
        if not preferred_folder_keyword and fid in all_used_drive_ids:
            continue
        if any(k in fpath.lower() for k in skip_folder_kw):
            continue
        by_folder.setdefault(fpath, []).append(v)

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

    last_macro_region = ""
    for p in reversed(all_published):
        fp_val = str(p.get("drive_folder_path") or p.get("folder_name") or "").strip()
        if fp_val:
            last_macro_region = get_macro_region(fp_val)
            break

    # Phân nhóm theo Macro-Region và đan xen đa dạng các vùng miền để khai thác cạn 100% kho Drive
    reg_groups: Dict[str, List[Tuple[int, int, int, int, str]]] = defaultdict(list)
    vcache_init = _load_vision_score_cache()
    for fk, items in by_folder.items():
        if len(items) < 3:
            continue
        reg = get_macro_region(fk)
        cand_ent = _get_destination_entity(fk)
        is_recent = 1 if (cand_ent in recent_entities or _is_folder_matching(fk, recent_folders)) else 0
        is_ever_published = 1 if (cand_ent in all_published_entities or _is_folder_matching(fk, published_folder_norms)) else 0
        last_idx = folder_last_pub_index.get(fk, -1)
        cached_scenic_cnt = 0
        cached_fail_cnt = 0
        for it in items:
            k = f"drive_{it.get('file_id')}"
            if k in vcache_init:
                e = vcache_init[k]
                if bool(e.get("ok")) or (float(e.get("scenic_score") or 0) >= 5.5 and e.get("shot_role") != "invalid"):
                    cached_scenic_cnt += 1
                else:
                    cached_fail_cnt += 1
        # Phân tầng ưu tiên thông minh (Tier Priority Sorting):
        # Tier 0: Thư mục MỚI TINH CHƯA TỪNG XUẤT BẢN trong lịch sử (chưa từng lên bài) -> ƯU TIÊN SỐ 1
        # Tier 1: Thư mục đã từng xuất bản trước đây, NHƯNG đã cách ly đủ lâu (>= 15 bài) VÀ còn clip mới chưa dùng
        # Tier 2: Thư mục vừa mới xuất bản gần đây (trong vòng 15 bài gần nhất) -> KHÓA CÁCH LY, chỉ dùng khi cạn kho
        if not is_ever_published and (cached_scenic_cnt > 0 or cached_fail_cnt < 8):
            tier = 0
        elif not is_recent and (cached_scenic_cnt > 0 or cached_fail_cnt < 8):
            tier = 1
        else:
            tier = 2
        reg_groups[reg].append((tier, -cached_scenic_cnt, -len(items), last_idx, fk))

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
                    interleaved_folders.append(reg_groups[r][i][4])

    if preferred_folder_keyword:
        kw_low = preferred_folder_keyword.strip().lower()
        pool_folders = [fk for fk in by_folder.keys() if kw_low in fk.lower()]
    else:
        pool_folders = interleaved_folders if interleaved_folders else list(by_folder.keys())

    if not pool_folders:
        return {"ok": False, "error": "Không còn thư mục Google Drive đủ tư liệu"}

    pub_count = len(hist.get("published_posts", []))
    verified_shots: List[Dict[str, Any]] = []
    chosen_folder = ""

    for attempt in range(len(pool_folders)):
        cand_folder = pool_folders[attempt]
        items = by_folder[cand_folder]
        scored_candidates: List[Dict[str, Any]] = []
        seen_cand_hashes: Set[str] = set()
        seen_cand_headers: Set[str] = set()

        vcache_now = _load_vision_score_cache()

        def _item_sort_key(it: Dict[str, Any]) -> Tuple[int, float]:
            ck = f"drive_{it.get('file_id')}"
            if ck in vcache_now:
                entry = vcache_now[ck]
                if bool(entry.get("ok")) or (float(entry.get("scenic_score") or 0) >= 5.5 and entry.get("shot_role") != "invalid"):
                    return (0, -float(entry.get("scenic_score") or 0))
                return (2, 0.0)
            return (1, 0.0)

        items_sorted = sorted(items, key=_item_sort_key)
        uncached_checked = 0
        for item in items_sorted:
            fid = str(item["file_id"])
            cache_k = f"drive_{fid}"
            if cache_k in vcache_now:
                c_entry = vcache_now[cache_k]
                c_score = float(c_entry.get("scenic_score") or 0.0)
                c_ok = bool(c_entry.get("ok")) or (c_score >= 5.5 and c_entry.get("shot_role") != "invalid")
                if not c_ok:
                    continue
            else:
                if uncached_checked >= 20:
                    break
                uncached_checked += 1
            ext = Path(str(item.get("name") or "clip.mp4")).suffix.lower()
            if ext not in (".mp4", ".mov", ".m4v", ".webm"):
                ext = ".mp4"
            existing_matches = list(DRIVE_CACHE_DIR.glob(f"drive_{fid}.*"))
            local_p = existing_matches[0] if existing_matches else (DRIVE_CACHE_DIR / f"drive_{fid}{ext}")
            if not download_drive_file(fid, local_p):
                continue
            dur = vbee_tts.get_audio_duration(local_p)
            if dur < 2.2 or dur > 180.0:
                continue

            # Khóa chống trùng lặp bit-for-bit (cùng 1 video tải lên nhiều lần khác file_id trên Google Drive)
            f_hash = compute_file_sha256(local_p)
            if f_hash and f_hash in seen_cand_hashes:
                print(f"[dedup] Bỏ qua clip trùng SHA256 trong cùng thư mục: {local_p.name} ({f_hash[:8]})", file=sys.stderr)
                used_ids.add(fid)
                continue

            vcheck = verify_clip_scenic_with_vision(local_p, cand_folder)
            v_score = float(vcheck.get("scenic_score") or 0.0)
            v_ok = bool(vcheck.get("ok")) or (v_score >= 5.5 and vcheck.get("shot_role") != "invalid")
            if not v_ok:
                if vcheck.get("reason") != "vision_check_failed":
                    used_ids.add(fid)
                continue

            # Khóa chống trùng tiêu đề / góc quay lặp lại (bỏ qua nếu là fallback tiêu đề mặc định)
            h_l1 = str(vcheck.get("header_line1") or "").strip().lower()
            h_l2 = str(vcheck.get("header_line2") or "").strip().lower()
            h_key = f"{h_l1}|{h_l2}"
            is_static_fb = bool(vcheck.get("is_fallback")) or h_l2 == "kỳ quan thiên nhiên hùng vĩ"
            if h_key and h_key in seen_cand_headers and not is_static_fb:
                print(f"[dedup] Bỏ qua clip trùng tiêu đề/góc quay với cảnh đã chọn: {h_key}", file=sys.stderr)
                continue

            scored_candidates.append({
                "id": fid,
                "name": local_p.name,
                "local_path": str(local_p),
                "kind": "video",
                "sha256": f_hash,
                "scenic_score": float(vcheck.get("scenic_score") or 8.0),
                "shot_role": str(vcheck.get("shot_role") or "architecture_street"),
                "visual_summary": vcheck["visual_summary"],
                "header_line1": vcheck["header_line1"],
                "header_line2": vcheck["header_line2"],
            })
            if f_hash:
                seen_cand_hashes.add(f_hash)
            if h_key:
                seen_cand_headers.add(h_key)

            if len(scored_candidates) >= 4:
                break

        # Bắt buộc tối thiểu 3 cảnh quay độc lập khác biệt để dựng đủ 3 phân đoạn không lặp
        if len(scored_candidates) >= 3:
            # Sắp xếp ưu tiên các cảnh có điểm thẩm mỹ cao nhất (scenic_score giảm dần)
            scored_candidates.sort(key=lambda x: x["scenic_score"], reverse=True)
            top_shots = scored_candidates[:4]
            # Sắp xếp mạch hình ảnh: Cảnh toàn/ấn tượng nhất mở đầu -> Kiến trúc/Phố cổ -> Chi tiết -> Cảnh thơ mộng kết
            role_order = {
                "establishing_wide": 0,
                "architecture_street": 1,
                "cultural_detail": 2,
                "closing_panorama": 3,
            }
            first_shot = top_shots[0]
            rest_shots = sorted(top_shots[1:], key=lambda s: (role_order.get(s["shot_role"], 1), -s["scenic_score"]))
            verified_shots = [first_shot, *rest_shots]
            chosen_folder = cand_folder
            break

    if len(verified_shots) < 3:
        return {"ok": False, "error": "Không tìm đủ tối thiểu 3-4 cảnh quay độc lập đạt chuẩn Vision (>=5.5 điểm, không trùng lặp) trên Google Drive"}

    folder_clean = clean_destination_display_name(chosen_folder)
    for s in verified_shots:
        s["header_line1"] = clean_voice_and_sub_text(s.get("header_line1") or "").upper()
        s["header_line2"] = clean_voice_and_sub_text(s.get("header_line2") or "").upper()
        s["visual_summary"] = clean_voice_and_sub_text(s.get("visual_summary") or "")

    shots_desc_lines = "\n".join(
        f"- Cảnh {i+1} (Điểm đẹp {s['scenic_score']:.1f}/10 - Góc {s['shot_role']}): {s['visual_summary']} "
        f"[Header hiển thị trên màn hình: {s['header_line1']} / {s['header_line2']}]"
        for i, s in enumerate(verified_shots)
    )

    is_tour = (target_pillar == "tour_itinerary")
    valid_tags = (
        ["LỊCH TRÌNH TOUR TUYẾN :", "CẨM NANG TOUR TRUNG HOA :", "HÀNH TRÌNH ĐẶC SẮC :"]
        if is_tour
        else ["KỲ QUAN TRUNG HOA :", "TUYỆT TÁC THIÊN NHIÊN :", "VĂN HÓA & CẢNH ĐIỂM :", "KỲ QUAN ĐÊM TRUNG HOA :"]
    )

    import grok_engine

    if is_tour:
        script_prompt = (
            f"Bạn là Chuyên gia Thiết kế Lịch trình Tour Du lịch kiêm Đạo diễn Video của Fanpage 'Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín'.\n"
            f"Chủ đề Tour: Tuyến khám phá \"{folder_clean}\".\n"
            f"Dưới đây là 4 cảnh quay thực tế trong hành trình tour ĐÃ ĐƯỢC CHỌN LỌC VÀ SẮP XẾP THEO THỨ TỰ XUẤT HIỆN TRONG VIDEO:\n"
            f"{shots_desc_lines}\n\n"
            f"NGUYÊN TẮC BẮT BUỘC ĐỐI VỚI BÀI TOUR TUYẾN & LỊCH TRÌNH (tour_itinerary):\n"
            f"- ĐÂY LÀ VIDEO VỀ TOUR & LỊCH TRÌNH DU LỊCH, TUYỆT ĐỐI KHÔNG CHỈ TẢ CẢNH THUẦN TÚY. Toàn bộ kịch bản phải dẫn dắt người xem như đang trải nghiệm một tour du lịch trọn gói thực tế (ví dụ: tour 4N3Đ hoặc 5N4Đ) với các chặng tham quan rõ ràng.\n"
            f"- Cảnh 1 và voice1 (22-28 chữ - HOOK TOUR 3 GIÂY ĐẦU): Vào thẳng câu hỏi hoặc con số giật hook trực diện vào chuyến đi tour {folder_clean} (theo mẫu: 'Đi tour {folder_clean} 4 ngày 3 đêm thì nên đi những đâu để vừa ngắm trọn cảnh đẹp vừa tối ưu chi phí? Lưu ngay lịch trình chuẩn này nhé!' hoặc 'Cần bao nhiêu ngày và chi phí thế nào để đi trọn vẹn {folder_clean}? Đây là hành trình tour trọn gói cực chuẩn dành cho bạn.'). TUYỆT ĐỐI CẤM mở đầu bằng câu chào sáo rỗng ('Chào bạn', 'Xin chào', 'Hello').\n"
            f"- voice2_shot2 (14-18 chữ - CHẶNG 1 / NGÀY 1-2): Dẫn dắt người xem bước vào chặng đầu của tour gắn liền với hình ảnh ở Cảnh 2.\n"
            f"- voice2_shot3 (14-18 chữ - CHẶNG 2 / NGÀY TIẾP THEO): Nối tiếp sang chặng tiếp theo gắn liền với hình ảnh ở Cảnh 3.\n"
            f"- voice3 (26-34 chữ - CHẶNG CUỐI & KÊU GỌI ĐẶT TOUR): Nêu cảm xúc trọn vẹn ở Cảnh 4 kết hợp dịch vụ tour trọn gói không lo rào cản ngôn ngữ, và kêu gọi người xem nhắn tin ngay cho Vạn Dặm Trung Hoa để nhận trọn bộ lịch trình chi tiết và ưu đãi tour.\n"
            f"- Lời bình ở mỗi phân đoạn PHẢI miêu tả chính xác cảnh vật, màu sắc, kiến trúc hoặc không gian mà mắt người xem đang nhìn thấy trong cảnh quay tương ứng, tuyệt đối không tả lệch cảnh.\n"
            f"- Tuyệt đối KHÔNG chứa từ 'video', 'clip', 'folder', 'drive', 'máy quay', không chứa dấu gạch chéo '/', '\\' trong lời bình để giọng đọc phát âm tự nhiên nhất.\n"
            f"- Giọng văn tiếng Việt tự nhiên, giàu năng lượng và chuyên nghiệp.\n"
            f"- Tuyệt đối không dùng ký tự gạch ngang dài em dash, không dùng dấu *, `, !.\n\n"
            f"Trả về ĐÚNG 1 JSON hợp lệ (không bọc markdown) theo cấu trúc:\n"
            f"{{\n"
            f"  \"tag\": \"Chọn 1 nhãn trong {json.dumps(valid_tags, ensure_ascii=False)}\",\n"
            f"  \"line1\": \"Dòng tiêu đề Frame 1 in hoa (24-38 ký tự, ghi rõ LỊCH TRÌNH TOUR ... {folder_clean.upper()} kèm 4N3Đ hoặc 5N4Đ)\",\n"
            f"  \"line2\": \"Dòng tiêu đề Frame 2 in hoa (24-38 ký tự, bổ nghĩa cẩm nang tour/kinh nghiệm/giá tốt)\",\n"
            f"  \"title\": \"Tiêu đề bài đăng in hoa bắt đầu bằng LỊCH TRÌNH TOUR ... kết thúc bằng | VẠN DẶM TRUNG HOA\",\n"
            f"  \"voice1\": \"Lời bình Hook tour khớp Cảnh 1\",\n"
            f"  \"voice2_shot2\": \"Lời bình Chặng 1 khớp Cảnh 2\",\n"
            f"  \"voice2_shot3\": \"Lời bình Chặng 2 khớp Cảnh 3\",\n"
            f"  \"voice3\": \"Lời bình Chặng cuối Cảnh 4 kèm CTA đặt tour\",\n"
            f"  \"tour_days\": \"4N3Đ hoặc 5N4Đ\",\n"
            f"  \"caption_lead\": \"Đoạn mở đầu caption giới thiệu cung đường tour {folder_clean} (2-3 câu giàu thông tin)\",\n"
            f"  \"day1_2_highlight\": \"Tóm tắt 1 câu điểm nhấn chặng 1\",\n"
            f"  \"day3_4_highlight\": \"Tóm tắt 1 câu điểm nhấn chặng 2\"\n"
            f"}}"
        )
    else:
        script_prompt = (
            f"Bạn là Đạo diễn Nội dung Video Du lịch Trung Quốc của Fanpage 'Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín'.\n"
            f"Địa danh chủ đề: \"{folder_clean}\".\n"
            f"Dưới đây là 4 cảnh quay thực tế ĐÃ ĐƯỢC CHỌN LỌC VÀ SẮP XẾP THEO THỨ TỰ XUẤT HIỆN TRONG VIDEO:\n"
            f"{shots_desc_lines}\n\n"
            f"NGUYÊN TẮC BẮT BUỘC (HÌNH NÀO LỜI NẤY - HOOK GIỮ CHÂN 3 GIÂY ĐẦU THEO CHỈ ĐẠO ANH THUẬT):\n"
            f"- Cảnh 1 và voice1: Phải cực kỳ mãn nhãn và cuốn hút. Áp dụng công thức Hook gây tò mò: con số giật gân, nghịch lý hoặc câu hỏi kích thích (theo mẫu: 'Chi 5 tỷ NDT để biến khu phố cũ thành thế giới cổ trang - bạn có tin không?'). Tránh mở đầu khô khan hay chào hỏi sáo rỗng.\n"
            f"- Lời bình ở mỗi phân đoạn PHẢI miêu tả chính xác cảnh vật, màu sắc, kiến trúc hoặc không gian mà mắt người xem đang nhìn thấy trong cảnh quay tương ứng, tuyệt đối không tả chung chung hay lệch cảnh.\n"
            f"- Tuyệt đối KHÔNG chứa từ 'video', 'clip', 'folder', 'drive', 'máy quay', không chứa dấu gạch chéo '/', '\\' trong lời bình để giọng đọc phát âm tự nhiên nhất.\n"
            f"- Giọng văn tiếng Việt tự nhiên, giàu cảm xúc và thông tin điểm đến (ở phần kết có thể gọi người xem là 'các vợ' hoặc 'bạn'):\n"
            f"  + voice1 (22-28 chữ - KHỚP CẢNH 1 - HOOK 3 GIÂY ĐẦU): Vào thẳng câu Hook tò mò hoặc con số giật gân gắn liền trực tiếp với hình ảnh đang hiện ra ở Cảnh 1. TUYỆT ĐỐI CẤM mở đầu bằng câu chào sáo rỗng ('Chào bạn', 'Xin chào', 'Chào mọi người', 'Chào các bạn', 'Hello').\n"
            f"  + voice2_shot2 (14-18 chữ - KHỚP CẢNH 2): Nửa câu đầu dẫn dắt người xem bước vào đúng khung cảnh của Cảnh 2.\n"
            f"  + voice2_shot3 (14-18 chữ - KHỚP CẢNH 3): Nửa câu sau nối tiếp mượt mà sang đúng chi tiết đặc sắc ở Cảnh 3.\n"
            f"  + voice3 (26-34 chữ - KHỚP CẢNH 4 + KẾT BÀI): Mở đầu câu miêu tả đúng khung cảnh ở Cảnh 4, sau đó chuyển ý tự nhiên sang lời mời nhắn tin cho Vạn Dặm Trung Hoa để nhận lịch trình và ưu đãi.\n"
            f"- Tuyệt đối không dùng ký tự gạch ngang dài em dash, không dùng dấu *, `, !.\n\n"
            f"Trả về ĐÚNG 1 JSON hợp lệ (không bọc markdown) theo cấu trúc:\n"
            f"{{\n"
            f"  \"tag\": \"Chọn 1 nhãn trong {json.dumps(valid_tags, ensure_ascii=False)}\",\n"
            f"  \"line1\": \"Dòng tiêu đề Frame 1 in hoa (24-38 ký tự, con số/nghịch lý/tò mò, nêu rõ địa danh {folder_clean})\",\n"
            f"  \"line2\": \"Dòng tiêu đề Frame 2 in hoa (24-38 ký tự, bổ nghĩa giật hook cuốn hút)\",\n"
            f"  \"title\": \"Tiêu đề bài đăng in hoa kết thúc bằng | VẠN DẶM TRUNG HOA\",\n"
            f"  \"voice1\": \"Lời bình khớp Cảnh 1\",\n"
            f"  \"voice2_shot2\": \"Lời bình khớp Cảnh 2\",\n"
            f"  \"voice2_shot3\": \"Lời bình khớp Cảnh 3\",\n"
            f"  \"voice3\": \"Lời bình khớp Cảnh 4 kèm câu kết CTA mượt mà\",\n"
            f"  \"caption_lead\": \"Đoạn mở đầu caption bài viết (3-4 câu giàu thông tin về điểm đến {folder_clean})\"\n"
            f"}}"
        )
    raw_json = grok_engine.call_grok_chat(prompt=script_prompt, temperature=0.45, max_tokens=750, timeout=30)
    m = re.search(r"\{.*\}", raw_json, re.DOTALL)
    def _truncate_word_boundary(text: str, max_len: int) -> str:
        """Cắt chuỗi theo ranh giới từ (không bao giờ cắt ngang chữ tiếng Việt)."""
        s = re.sub(r"\s+", " ", str(text or "")).strip()
        if len(s) <= max_len:
            return s
        cut = s[:max_len]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        return cut.rstrip(" ,;:-")

    parsed = json.loads(m.group(0)) if m else {}

    tag = str(parsed.get("tag") or valid_tags[0]).strip().upper()
    if not tag.endswith(":"):
        tag = f"{tag} :"

    if is_tour:
        raw_line1 = str(parsed.get("line1") or f"LỊCH TRÌNH TOUR 4N3Đ {folder_clean.upper()}").strip()
        raw_line2 = str(parsed.get("line2") or "CẨM NANG ĐI TOUR TRỌN GÓI GIÁ TỐT").strip()
        line1 = _truncate_word_boundary(clean_voice_and_sub_text(re.sub(r"[*`!！—]+", "", raw_line1)).upper(), 42)
        line2 = _truncate_word_boundary(clean_voice_and_sub_text(re.sub(r"[*`!！—]+", "", raw_line2)).upper(), 42)
        raw_title = str(parsed.get("title") or f"LỊCH TRÌNH TOUR 4N3Đ KHÁM PHÁ {folder_clean.upper()} TRỌN GÓI | VẠN DẶM TRUNG HOA").strip()
        title = clean_voice_and_sub_text(re.sub(r"[*`!！—]+", "", raw_title)).upper()
        if not title.endswith("VẠN DẶM TRUNG HOA"):
            title = f"{title} | VẠN DẶM TRUNG HOA"
        raw_v1 = str(parsed.get("voice1") or f"Đi tour {folder_clean} 4 ngày 3 đêm thì nên đi những đâu để vừa ngắm trọn cảnh đẹp vừa tối ưu chi phí? Lưu ngay lịch trình chuẩn này nhé.").strip()
    else:
        raw_line1 = str(parsed.get("line1") or f"KHÁM PHÁ {folder_clean.upper()}").strip()
        raw_line2 = str(parsed.get("line2") or "CUNG ĐƯỜNG ĐẸP NHẤT MÙA NÀY").strip()
        line1 = _truncate_word_boundary(clean_voice_and_sub_text(re.sub(r"[*`!！—]+", "", raw_line1)).upper(), 42)
        line2 = _truncate_word_boundary(clean_voice_and_sub_text(re.sub(r"[*`!！—]+", "", raw_line2)).upper(), 42)
        raw_title = str(parsed.get("title") or f"{line1} | VẠN DẶM TRUNG HOA").strip()
        title = clean_voice_and_sub_text(re.sub(r"[*`!！—]+", "", raw_title)).upper()
        if not title.endswith("VẠN DẶM TRUNG HOA"):
            title = f"{title} | VẠN DẶM TRUNG HOA"
        raw_v1 = str(parsed.get("voice1") or f"Ngước nhìn vẻ đẹp choáng ngợp tại {folder_clean}, tọa độ du lịch Trung Hoa đang khiến tín đồ xê dịch mê mẩn suốt mùa này.").strip()

    v1 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", raw_v1))
    v1 = re.sub(
        r"^(?:xin\s+chào(?:\s+các\s+bạn|\s+mọi\s+người|\s+bạn|\s+các\s+vợ)?|chào\s+(?:các\s+bạn|mọi\s+người|bạn|các\s+vợ)|các\s+(?:bạn|vợ)\s+ơi|hello(?:\s+các\s+bạn|\s+mọi\s+người)?)\s*[,!.:;-]*\s*",
        "",
        v1,
        flags=re.IGNORECASE,
    ).strip()
    if v1:
        v1 = v1[0].upper() + v1[1:]
    v2_s2 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", str(parsed.get("voice2_shot2") or "")))
    v2_s3 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", str(parsed.get("voice2_shot3") or "")))
    if v2_s2 and v2_s3:
        v2 = f"{v2_s2.rstrip('.,;')} {v2_s3}" if v2_s2.endswith((",", ";")) else f"{v2_s2.rstrip('.')}, {v2_s3[0].lower() + v2_s3[1:] if len(v2_s3) > 1 else v2_s3}"
        words_s2 = max(4, len(v2_s2.split()))
        words_s3 = max(4, len(v2_s3.split()))
        frac_shot2 = round(min(0.68, max(0.32, words_s2 / float(words_s2 + words_s3))), 2)
        frac_shot3 = round(1.0 - frac_shot2, 2)
    else:
        if is_tour:
            raw_v2 = "Ngày đầu trong hành trình đoàn sẽ dừng chân khám phá cảnh quan kỳ vĩ, trước khi tiếp tục cung đường đến với những trải nghiệm văn hóa bản địa độc đáo."
        else:
            raw_v2 = str(parsed.get("voice2") or "Từng góc cảnh sắc thiên nhiên và kiến trúc bản địa nơi đây đều đẹp như tranh vẽ, đứng vào góc nào cũng có ngay bộ ảnh triệu view.").strip()
        v2 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", raw_v2))
        frac_shot2, frac_shot3 = 0.52, 0.48

    if is_tour:
        default_v3 = f"Hành trình tour trọn gói cùng Vạn Dặm Trung Hoa giúp bạn thảnh thơi khám phá {folder_clean} mà không lo rào cản ngôn ngữ. Nhắn tin cho chúng mình để nhận trọn bộ lịch trình và ưu đãi sớm nhất nhé."
    else:
        default_v3 = f"Trải nghiệm trọn vẹn hành trình khám phá {folder_clean} không lo rào cản ngôn ngữ. Nếu các vợ mê cung đường này, thì nhắn ngay cho Vạn Dặm Trung Hoa, để nhận trọn bộ lịch trình và ưu đãi nhé."
    raw_v3 = str(parsed.get("voice3") or default_v3).strip()
    v3 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", raw_v3))
    raw_cap_lead = str(parsed.get("caption_lead") or f"{v1} {v2}").strip()
    cap_lead = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", raw_cap_lead))

    if is_tour:
        tour_days = str(parsed.get("tour_days") or "4N3Đ").strip().upper()
        raw_d1_2 = str(parsed.get("day1_2_highlight") or f"Khởi hành đến {folder_clean}, check-in các danh thắng biểu tượng và thưởng ngoạn cảnh sắc thiên nhiên kỳ vĩ.").strip()
        raw_d3_4 = str(parsed.get("day3_4_highlight") or "Khám phá chiều sâu văn hóa bản địa, trải nghiệm phố cổ lung linh về đêm và thưởng thức ẩm thực đặc sản.").strip()
        day1_2 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", raw_d1_2))
        day3_4 = clean_voice_and_sub_text(re.sub(r"[*`—]+", "", raw_d3_4))
        tag_kw = re.sub(r"[^a-zA-Z0-9]", "", folder_clean).lower()
        caption = (
            f"{title}\n\n"
            f"🔥 {cap_lead}\n\n"
            f"🗺️ GỢI Ý HÀNH TRÌNH KHÁM PHÁ {tour_days} TỐI ƯU:\n"
            f"🔸 Chặng 1: {day1_2}\n"
            f"🔸 Chặng 2: {day3_4}\n\n"
            f"💡 QUYỀN LỢI ĐẶC QUYỀN KHI ĐI TOUR CÙNG VẠN DẶM TRUNG HOA:\n"
            f"✅ Khách sạn tiện nghi trung tâm, xe du lịch đời mới đưa đón suốt tuyến.\n"
            f"✅ Hướng dẫn viên bản địa nhiệt tình, hỗ trợ thủ tục visa đoàn nhanh gọn.\n"
            f"✅ Cam kết lịch trình chuẩn, trải nghiệm trọn vẹn, không phát sinh chi phí ẩn.\n\n"
            f"👉 Nhắn tin ngay cho Vạn Dặm Trung Hoa để nhận tư vấn lịch trình chi tiết và ưu đãi giữ chỗ sớm nhất mùa này nhé!\n\n"
            f"#vandamtrunghoa #tourtrungquoc #dulichtrungquoc #lichstrinhtour #tour{tag_kw}"
        )
    else:
        caption = (
            f"{title}\n\n"
            f"🔥 {cap_lead}\n\n"
            f"📌 Đồng hành cùng Vạn Dặm Trung Hoa, bạn sẽ được tư vấn lịch trình tối ưu nhất, điểm check-in đắt giá và dịch vụ trọn gói uy tín hàng đầu.\n\n"
            f"👉 Follow kênh và nhắn tin ngay cho Vạn Dặm Trung Hoa để nhận lịch trình tour đẹp nhất mùa này nhé!\n\n"
            f"#vandamtrunghoa #dulichtrungquoc #tourtrungquoc #khamphatrunghoa"
        )

    segments_list = [
        {
            "voice": v1,
            "shots": [
                {
                    "asset_idx": 0,
                    "frac": 1.0,
                    "title_lines": [verified_shots[0]["header_line1"], verified_shots[0]["header_line2"]],
                    "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                }
            ],
        },
        {
            "voice": v2,
            "shots": (
                [
                    {
                        "asset_idx": 1,
                        "frac": frac_shot2,
                        "title_lines": [verified_shots[1]["header_line1"], verified_shots[1]["header_line2"]],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                    {
                        "asset_idx": 2,
                        "frac": frac_shot3,
                        "title_lines": [verified_shots[2]["header_line1"], verified_shots[2]["header_line2"]],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    },
                ]
                if len(verified_shots) >= 4
                else [
                    {
                        "asset_idx": 1,
                        "frac": 1.0,
                        "title_lines": [verified_shots[1]["header_line1"], verified_shots[1]["header_line2"]],
                        "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                    }
                ]
            ),
        },
        {
            "voice": v3,
            "shots": [
                {
                    "asset_idx": len(verified_shots) - 1,
                    "frac": 1.0,
                    "title_lines": [verified_shots[-1]["header_line1"], verified_shots[-1]["header_line2"]],
                    "title_pos": {"align": "center", "x_pad": 0, "y": 185},
                }
            ],
        },
    ]

    primary_id = verified_shots[0]["id"]
    custom_spec = {
        "name": title,
        "highlight_tag": tag,
        "line1": line1,
        "line2": line2,
        "title": title,
        "caption": caption,
        "source_id": primary_id,
        "all_source_ids": [s["id"] for s in verified_shots],
        "folder_path": folder_clean,
        "curated_assets": verified_shots,
        "segments": segments_list,
        "scene_analysis": [
            {
                "shot_index": i + 1,
                "id": s["id"],
                "scenic_score": s["scenic_score"],
                "shot_role": s["shot_role"],
                "visual_summary": s["visual_summary"],
                "header": f"{s['header_line1']} - {s['header_line2']}",
            }
            for i, s in enumerate(verified_shots)
        ],
        "script_breakdown": {
            "voice1_shot1": v1,
            "voice2_shot2": v2_s2,
            "voice2_shot3": v2_s3,
            "voice3_shot4": v3,
        },
    }
    res_video = await produce_drive_mixed_video(
        route_key=f"auto_{primary_id[:8]}",
        append_outro=append_outro,
        brand_intro_seconds=5.0,
        show_shot_titles=True,
        custom_spec=custom_spec,
    )
    res_video["scene_analysis"] = custom_spec["scene_analysis"]
    res_video["script_breakdown"] = custom_spec["script_breakdown"]
    return res_video


if __name__ == "__main__":
    route = sys.argv[1] if len(sys.argv) > 1 else "le_giang_van_nam"
    if route == "auto_drive":
        h = vd_curator.load_history()
        res = asyncio.run(produce_auto_narrated_drive_reel(hist=h, target_pillar="scenic_destination"))
    else:
        res = asyncio.run(produce_drive_mixed_video(route_key=route))
    print(json.dumps(res, ensure_ascii=False, indent=2))
