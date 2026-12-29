"""
Module Tự Động Săn Tin Bài Hot Thực Tế, Tâm Sự Hôn Nhân Gia Đình, Sản Xuất Video Reels & Quản Trị Nội Dung 24/7 Cho Fanpage CHUYỆN CỦA MỊ (@chuyencuami.eva - ID: 1555248514786422).
- Định vị: Không gian câu chuyện đời sống, hôn nhân, gia đình, tâm sự thật và góc nhìn sắc sảo dành cho phụ nữ Việt Nam (25-44 tuổi).
- Slogan: "Một góc nhỏ cho những điều phụ nữ muốn nói."
- Kỷ luật biên tập (NOVA Humanizer VN):
  1. Xóa bỏ 100% văn mẫu AI sáo rỗng ("Có những ngày...", "Mười giờ tối, cô ngồi...", "Không chỉ... mà còn...", "Bởi suy cho cùng...").
  2. Xóa bỏ hoàn toàn việc gắn icon hoa lá (🌸, 🌷, 🌿, ✨, 🍃) đầu mỗi đoạn văn làm bài viết giống danh sách tự động của bot.
  3. Ưu tiên câu chuyện thật, tình huống mâu thuẫn cụ thể (tiền nong, mẹ chồng nàng dâu, vợ chồng, con cái), có lời thoại đời thường và câu hỏi tranh luận trực diện.
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
FONTS_DIR = DATA_DIR / "fonts"
MEDIA_DIR = DATA_DIR / "chuyencuami_media"
CONFIG_FILE = SERVER_DIR / "chuyen_cua_mi_config.json"
HISTORY_FILE = SERVER_DIR / "chuyen_cua_mi_history.json"
SYSTEM_PROMPT_FILE = DATA_DIR / "chuyen_cua_mi_system_prompt.md"

REEL_FRAME_PATH = DATA_DIR / "chuyen_cua_mi_frame_reel_1080x1920.png"
SQUARE_FRAME_PATH = DATA_DIR / "chuyen_cua_mi_frame_square_1200x1200.png"

MEDIA_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SERVER_DIR))

import fb_group_curator as base_curator
import novatv_page_curator as novatv_base
import build_chuyen_cua_mi_frames as frame_builder
import grok_engine

PAGE_ID = "1555248514786422"
PAGE_NAME = "Chuyện Của Mị"
PAGE_SLUG = "chuyencuami.eva"

DARK_BROWN = (78, 56, 47)   # #4E382F
IVORY = (249, 243, 236)     # #F9F3EC

WOMEN_PORTAL_RSS_FEEDS = [
    {
        "name": "VnExpress Gia đình",
        "url": "https://vnexpress.net/rss/gia-dinh.rss",
        "pillar": "marriage_family",
    },
    {
        "name": "VnExpress Đời sống",
        "url": "https://vnexpress.net/rss/doi-song.rss",
        "pillar": "self_emotion",
    },
    {
        "name": "Dân trí Tình yêu & Gia đình",
        "url": "https://dantri.com.vn/rss/tinh-yeu-gioi-tinh.rss",
        "pillar": "marriage_family",
    },
    {
        "name": "Dân trí Đời sống",
        "url": "https://dantri.com.vn/rss/doi-song.rss",
        "pillar": "daily_touch",
    },
    {
        "name": "VnExpress Giáo dục & Nuôi dạy con",
        "url": "https://vnexpress.net/rss/giao-duc.rss",
        "pillar": "motherhood",
    },
    {
        "name": "Dân trí Giáo dục & Phụ huynh",
        "url": "https://dantri.com.vn/rss/giao-duc.rss",
        "pillar": "motherhood",
    },
    {
        "name": "VnExpress Sức khỏe Phụ nữ & Gia đình",
        "url": "https://vnexpress.net/rss/suc-khoe.rss",
        "pillar": "wellness_beauty",
    },
    {
        "name": "Dân trí Sức khỏe",
        "url": "https://dantri.com.vn/rss/suc-khoe.rss",
        "pillar": "wellness_beauty",
    },
    {
        "name": "Báo Dân Việt Đời sống & Gia đình",
        "url": "https://danviet.vn/rss/doi-song-1007.rss",
        "pillar": "marriage_family",
    },
]

PILLAR_META: Dict[str, Dict[str, Any]] = {
    "marriage_family": {
        "name": "Chuyện gia đình - hôn nhân",
        "icon": "🌸",
        "ratio": "30%",
        "themes": [
            "Chồng lương 25 triệu đưa vợ đúng 5 triệu tiền chợ nhưng em chồng hỏi vay đổi xe thì chuyển khoản ngay trong 1 phút",
            "Đi làm về lúc 7h tối con sốt 38 độ rưỡi, mâm cơm nguội ngắt còn chồng vẫn nằm xem điện thoại bảo ở nhà có mỗi việc trông con cũng không xong",
            "Cưới nhau 4 năm chưa từng cãi to tiếng, nhưng tối qua nhìn chồng lặng lẽ đặt úp màn hình điện thoại khi vợ bước vào phòng",
            "Nàng dâu đi làm quần quật cả năm, Tết về biếu nội 5 triệu biếu ngoại 3 triệu mà vẫn bị nói là con dâu tính toán",
            "Khi nhà trai đưa ra 3 điều kiện vô lý trước ngày cưới vì nghĩ nhà gái đã lỡ có bầu phải chịu nhún nhường",
        ],
        "visual_scene": "Authentic realistic photograph of a modern Vietnamese couple in their 30s at home in the evening, subtle emotional tension at the dining table, warm indoor lighting, natural Vietnamese apartment interior",
        "hashtags": "#ChuyenCuaMi #ChuyenVoChong #TamSuHonNhan #PhuNuVaGiaDinh #ChuyenNhaCua",
        "fallback_hook": "LƯƠNG ĐƯA VỢ ĐẾM TỪNG ĐỒNG\nNGƯỜI NGOÀI HỎI VAY CHUYỂN NGAY",
    },
    "self_emotion": {
        "name": "Phụ nữ & cảm xúc cá nhân",
        "icon": "🌷",
        "ratio": "25%",
        "themes": [
            "32 tuổi tự mua được chiếc xe tay ga mới bằng tiền tiết kiệm nhưng về đến nhà lại phải nói dối là hàng giảm giá vì sợ mang tiếng tiêu hoang",
            "Khoảnh khắc đi khám bệnh một mình giữa hành lang bệnh viện đông đúc mới nhận ra không có tiền riêng trong thẻ là lúc phụ nữ chông chênh nhất",
            "Sau lần bị cắt giảm nhân sự ở tuổi 33, người phụ nữ từng cả nể cả thế giới bắt đầu học cách nói từ Không",
            "Đừng đợi đến lúc cạn kiệt cả tiền bạc lẫn sức lực mới nhận ra sự hy sinh quá mức không làm ai biết ơn hơn",
            "Cuộc trò chuyện lúc nửa đêm giữa hai chị em gái đã lấy chồng: Hạnh phúc nhất hóa ra là lúc tài khoản còn tiền và con cái khỏe mạnh",
        ],
        "visual_scene": "Candid realistic photograph of a 32-year-old Vietnamese woman in casual office attire walking on a Hanoi street after work, natural daylight, authentic urban Vietnam atmosphere",
        "hashtags": "#ChuyenCuaMi #TamSuPhuNu #PhuNuSau30 #DocLapTaiChinh #ChuyenChiEm",
        "fallback_hook": "PHỤ NỮ CÓ TIỀN TRONG THẺ\nĐI ĐÂU CŨNG THẤY VỮNG LÒNG",
    },
    "motherhood": {
        "name": "Chuyện làm mẹ",
        "icon": "🤱",
        "ratio": "15%",
        "themes": [
            "Sinh liền 2 đứa con trong 2 năm khi tổng thu nhập hai vợ chồng chưa tới 18 triệu giữa thành phố lớn",
            "Buổi họp phụ huynh đầu năm: Khi cô giáo đọc bức thư con viết về bữa cơm tối chỉ có hai mẹ con vì bố luôn về muộn",
            "6 tháng sau sinh nhìn lại bức ảnh thời con gái mà nghẹn lời khi nghe câu trêu đùa vô duyên về cân nặng của người quen",
            "Đêm con sốt siêu vi 39 độ ở viện Nhi, một tay bế con một tay cầm túi hồ sơ mới hiểu hết hai chữ làm mẹ",
        ],
        "visual_scene": "Authentic realistic photograph of a young Vietnamese mother holding her small child in a warm Vietnamese living room, candid emotional expression, natural photography",
        "hashtags": "#ChuyenCuaMi #ChuyenLamMe #TamSuMeBim #NuoiConNho #PhuHuynh",
        "fallback_hook": "SINH LIỀN HAI CON KHI LƯƠNG THẤP\nÁP LỰC TIỀN BỈM SỮA MỖI THÁNG",
    },
    "wellness_beauty": {
        "name": "Sức khỏe - chăm sóc bản thân",
        "icon": "🌿",
        "ratio": "15%",
        "themes": [
            "Thức khuya lướt điện thoại đến 1h sáng suốt nhiều năm và cái giá phải trả khi cầm tờ phiếu khám nội tiết ở tuổi 30",
            "Tiếc 500 nghìn đi khám sức khỏe định kỳ nhưng lại mất cả chục triệu tiền thuốc vì chủ quan với những cơn đau đầu mất ngủ",
            "Sự khác biệt rõ rệt trên gương mặt người phụ nữ ngủ đủ 7 tiếng mỗi đêm và ngừng ôm việc của cả nhà vào người",
            "3 dấu hiệu cơ thể phụ nữ sau sinh đang kiệt sức vì thiếu sắt và thiếu ngủ mà nhiều người chồng lại tưởng vợ làm quá",
        ],
        "visual_scene": "Realistic lifestyle photograph of a Vietnamese woman in her early 30s taking a quiet morning walk in a green park in Vietnam, fresh natural morning light",
        "hashtags": "#ChuyenCuaMi #SucKhoePhuNu #ChamSocBanThan #PhuNuSau30 #SongKhoe",
        "fallback_hook": "TIẾC TIỀN KHÁM ĐỊNH KỲ\nĐỪNG ĐỢI CƠ THỂ KÊU CỨU",
    },
    "life_wisdom": {
        "name": "Góc nhìn - bài học sống",
        "icon": "✨",
        "ratio": "10%",
        "themes": [
            "Tại sao nhiều phụ nữ có cuộc hôn nhân nhìn bề ngoài rất êm ấm nhưng khi em gái hỏi lại khuyên đừng vội lấy chồng sớm",
            "Quỹ dự phòng 6 tháng sinh hoạt phí: Tấm lá chắn giúp người phụ nữ không bao giờ phải cúi đầu chịu đựng sự vô lý",
            "Đừng bao giờ nghỉ việc ở nhà toàn thời gian nếu chưa thống nhất rõ ràng về tài chính và sự tôn trọng với chồng",
            "Hiền lành đúng người là phước phần, nhưng nhẫn nhịn sai người trong hôn nhân lại là tự làm khổ mình và khổ con",
        ],
        "visual_scene": "Candid realistic photograph of two Vietnamese women in their 30s talking over iced coffee at a street-side cafe in Vietnam, expressive conversation, natural lighting",
        "hashtags": "#ChuyenCuaMi #GocNhinPhuNu #TuChuTaiChinh #BaiHocHonNhan #PhuNuHienDai",
        "fallback_hook": "QUỸ DỰ PHÒNG RIÊNG CỦA PHỤ NỮ\nLÀ TẤM LÁ CHẮN BÌNH YÊN NHẤT",
    },
    "daily_touch": {
        "name": "Khoảnh khắc đời thường chạm cảm xúc",
        "icon": "🍵",
        "ratio": "5%",
        "themes": [
            "Túi đồ quê mẹ gói ghém gửi xe khách lên thành phố: Từ chục trứng gà đến mớ rau sạch đều cất phần ngon nhất cho con cháu",
            "Cảnh ông bố U60 đứng đợi con gái đi làm ca tối về ở đầu ngõ vì sợ con đi một mình đường vắng",
            "Bữa cơm chiều Chủ nhật khi cả nhà tắt điện thoại để nghe ông bà kể chuyện ngày xưa",
            "Tờ tiền 200 nghìn nhăn nhúm bà ngoại dúi vội vào tay cháu ngoại trước lúc lên xe về lại thành phố",
        ],
        "visual_scene": "Authentic realistic photograph of an elderly Vietnamese mother preparing home-grown vegetables and eggs in a rural Vietnamese courtyard for her children, warm natural light",
        "hashtags": "#ChuyenCuaMi #KhoanhKhacDoiThuong #TinhCamGiaDinh #ChaMeVaConCai #ChuyenNhaMinh",
        "fallback_hook": "TÚI ĐỒ QUÊ MẸ GỬI LÊN PHỐ\nGÓI TRỌN CẢ TẤM LÒNG THƯƠNG CON",
    },
}

WOMEN_LIFE_POSITIVE_KEYWORDS = [
    "vợ chồng", "người vợ", "người chồng", "hôn nhân", "gia đình", "mẹ chồng", "nàng dâu", "con dâu",
    "con gái", "con trai", "làm mẹ", "nuôi con", "mẹ bỉm", "sau sinh", "mang thai", "phụ nữ", "chị em",
    "cô gái", "người mẹ", "mẹ già", "cha mẹ", "bố mẹ", "bữa cơm", "cơm nhà", "chi tiêu", "tiết kiệm",
    "tiền lương", "mua nhà", "tình yêu", "đám cưới", "cô dâu", "chú rể", "ly hôn", "ngoại tình",
    "sức khỏe", "bác sĩ", "bệnh viện", "dinh dưỡng", "làm đẹp", "giấc ngủ", "trường học", "cô giáo",
    "học sinh", "phụ huynh", "xúc động", "ấm lòng", "rơi nước mắt", "nghẹn ngào", "tâm sự", "cưới",
    "con em", "em bé", "bố ", "mẹ ", "vợ ", "chồng ", "ông bà", "nhà ", "quê", "chợ", "tạp hoá", "tạp hóa",
    "bếp", "nấu ăn", "dễ thương", "đáng yêu", "hạnh phúc", "tuổi", "cuộc sống", "sự nghiệp",
]

WOMEN_OFF_TOPIC_KEYWORDS = [
    "iphone", "apple", "samsung", "xiaomi", "chatgpt", "openai", "trí tuệ nhân tạo", "chip bán dẫn",
    "cổ phiếu", "chứng khoán", "bitcoin", "crypto", "bóng đá", "ngoại hạng anh", "champions league",
    "cá độ", "lô đề", "tín dụng đen", "vũ khí", "quân sự", "tên lửa", "chiến sự", "bầu cử tổng thống",
    "tai nạn giao thông", "va chạm giao thông", "xe tải", "xe khách", "container", "công an", "khởi tố",
    "bắt giữ", "tạm giam", "sạt lở", "lũ quét", "điểm danh", "=)))", "khá bảnh", "ăn cơm nhà nước",
    "tuyên truyền pháp luật", "nội dung do", "cung cấp", "tài trợ", "đối tác đồng hành", "ivf tâm anh",
    "#ivftamanh", "#bvta", "fami green", "bigbang", "concert", "trạm y tế", "triển khai mô hình",
    "liên hệ hotline", "inbox ngay", "trâu điên", "sinh vật khó hiểu", "bụt nhà không thiêng",
    "el clasico", "barcelona", "real madrid", "fanchant", "haru haru", "minigame", "atvncg",
    "nhau thai", "bọc nhau", "mèo đẻ", "chó đẻ", "khối mô", "máu tươi", "giông lốc", "tốc mái",
    "lốc xoáy", "mưa đá", "nhặt sticker", "dán sticker", "fanmeeting", "bốc đầu", "tự ngã",
]

DEFAULT_CONFIG: Dict[str, Any] = {
    "page_id": PAGE_ID,
    "page_name": PAGE_NAME,
    "page_slug": PAGE_SLUG,
    "page_url": "https://www.facebook.com/chuyencuami.eva",
    "pillars": list(PILLAR_META.keys()),
    "daily_kpi_min": 5,
    "daily_kpi_max": 7,
    "daily_min_video_reels": 3,
    "pillar_kpi_max": 2,
    "min_interval_minutes": 150,
    "min_engagement_score": 75,
    "scan_interval_minutes": 10,
    "schedule_hours": [8, 11, 14, 17, 20],
    "active_start_hour": 7,
    "active_end_hour": 23,
    "auto_publish": True,
    "enabled": True,
    "telegram_chat_id": OWNER_TELEGRAM_ID,
    "source_pages": [
        {
            "slug": "afamilyvccorp",
            "name": "AFamily Đời sống & Gia đình",
            "pillar": "marriage_family",
            "url": "https://www.facebook.com/afamilyvccorp",
        },
        {
            "slug": "evavietnam",
            "name": "Eva.vn Phụ nữ & Gia đình",
            "pillar": "marriage_family",
            "url": "https://www.facebook.com/evavietnam",
        },
        {
            "slug": "congdongvnexpress",
            "name": "VnExpress Đời sống & Tâm sự",
            "pillar": "marriage_family",
            "url": "https://www.facebook.com/congdongvnexpress",
        },
        {
            "slug": "baodantridientu",
            "name": "Báo Dân trí Đời sống",
            "pillar": "motherhood",
            "url": "https://www.facebook.com/baodantridientu",
        },
        {
            "slug": "yannews",
            "name": "YAN Đời sống & Gia đình",
            "pillar": "self_emotion",
            "url": "https://www.facebook.com/yannews",
        },
        {
            "slug": "beatvn.network",
            "name": "Beatvn Đời sống",
            "pillar": "marriage_family",
            "url": "https://www.facebook.com/beatvn.network",
        },
        {
            "slug": "Theanh28",
            "name": "Theanh28 Entertainment",
            "pillar": "daily_touch",
            "url": "https://www.facebook.com/Theanh28",
        },
        {
            "slug": "tintucvtv24",
            "name": "VTV24 Đời sống & Gia đình",
            "pillar": "wellness_beauty",
            "url": "https://www.facebook.com/tintucvtv24",
        },
        {
            "slug": "baophunuvietnam",
            "name": "Báo Phụ Nữ Việt Nam",
            "pillar": "marriage_family",
            "url": "https://www.facebook.com/baophunuvietnam",
        },
        {
            "slug": "KenhthongtinEva",
            "name": "Kênh Thông Tin Eva",
            "pillar": "self_emotion",
            "url": "https://www.facebook.com/KenhthongtinEva",
        },
    ],
}


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
        return DEFAULT_CONFIG.copy()
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        for k, v in DEFAULT_CONFIG.items():
            if k not in cfg:
                cfg[k] = v
        existing_slugs = {sp.get("slug") for sp in cfg.get("source_pages", []) if isinstance(sp, dict)}
        if "yannews" not in existing_slugs or "daiphatthanh.vn" in existing_slugs:
            cfg["source_pages"] = DEFAULT_CONFIG["source_pages"]
            cfg["daily_min_video_reels"] = 8
            CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        return cfg
    except Exception:
        return DEFAULT_CONFIG.copy()


def load_history() -> Dict[str, Any]:
    if not HISTORY_FILE.exists():
        return {"processed_posts": {}, "seen_baseline_ids": [], "theme_cursor": 0, "mode_cursor": 0}
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"processed_posts": {}, "seen_baseline_ids": [], "theme_cursor": 0, "mode_cursor": 0}


def save_history(data: Dict[str, Any]) -> None:
    HISTORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        main_hist = base_curator.load_history()
        for pid, pinfo in data.get("processed_posts", {}).items():
            main_hist.setdefault("processed_posts", {})[pid] = pinfo
        base_curator.save_history(main_hist)
    except Exception:
        pass


def ensure_minimalist_frames() -> None:
    if not REEL_FRAME_PATH.exists() or not SQUARE_FRAME_PATH.exists():
        frame_builder.main()


def get_today_published_stats(history: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    hist = history or load_history()
    processed = hist.get("processed_posts", {})
    today_prefix = datetime.now().strftime("%Y-%m-%d")

    by_pillar = {k: 0 for k in PILLAR_META}
    total_today = 0
    videos_today = 0
    real_news_today = 0
    story_ai_today = 0
    last_pub_ts: Optional[datetime] = None

    for info in processed.values():
        if not isinstance(info, dict) or info.get("status") != "published":
            continue
        pub_at = str(info.get("published_at") or "")
        if pub_at.startswith(today_prefix):
            total_today += 1
            pil = str(info.get("pillar") or "marriage_family")
            by_pillar[pil] = by_pillar.get(pil, 0) + 1
            if info.get("media_type") == "video":
                videos_today += 1
            elif info.get("source_type") in ("real_news_ssr", "grok_live_trend", "portal_confession_rss"):
                real_news_today += 1
            else:
                story_ai_today += 1
        if pub_at:
            try:
                dt = datetime.fromisoformat(pub_at)
                if last_pub_ts is None or dt > last_pub_ts:
                    last_pub_ts = dt
            except Exception:
                pass

    mins_since_last = 9999
    if last_pub_ts is not None:
        mins_since_last = max(0, int((datetime.now() - last_pub_ts).total_seconds() // 60))

    return {
        "date": today_prefix,
        "total_today": total_today,
        "videos_today": videos_today,
        "real_news_today": real_news_today,
        "story_ai_today": story_ai_today,
        "by_pillar": by_pillar,
        "last_published_at": last_pub_ts.isoformat() if last_pub_ts else None,
        "minutes_since_last": mins_since_last,
    }


def classify_women_pillar(text: str, default_pillar: str = "marriage_family") -> str:
    t = (text or "").lower()
    is_pet = any(p in t for p in ["mèo", "chó ", "chó mẹ", "mèo mẹ", "thú cưng", "cún", "boss", "sen "])
    if not is_pet and any(k in t for k in ["con cái", "làm mẹ", "nuôi con", "mẹ bỉm", "sau sinh", "mang thai", "trường học", "cô giáo", "học sinh", "phụ huynh", "bé "]):
        return "motherhood"
    if any(k in t for k in ["sức khỏe", "bác sĩ", "bệnh viện", "dinh dưỡng", "làm đẹp", "giấc ngủ", "nội tiết", "lão hóa", "ung thư", "khám"]):
        return "wellness_beauty"
    if any(k in t for k in ["vợ chồng", "hôn nhân", "mẹ chồng", "nàng dâu", "con dâu", "ngoại tình", "ly hôn", "đám cưới", "cô dâu", "chú rể", "gia đình", "bạn trai", "cưới"]):
        return "marriage_family"
    if any(k in t for k in ["tiền lương", "chi tiêu", "tiết kiệm", "mua nhà", "vàng", "độc lập", "sự nghiệp", "khôn ngoan", "bài học"]):
        return "life_wisdom"
    if any(k in t for k in ["ấm lòng", "xúc động", "rơi nước mắt", "bữa cơm", "mẹ già", "cha mẹ", "đời thường"]):
        return "daily_touch"
    return default_pillar if default_pillar in PILLAR_META else "self_emotion"


def is_relevant_women_life_post(cand: Dict[str, Any]) -> bool:
    raw_text = (cand.get("text") or "").strip()
    t_low = raw_text.lower()
    if any(bad in t_low for bad in WOMEN_OFF_TOPIC_KEYWORDS):
        return False
    has_vid = bool(cand.get("video_urls"))
    if len(raw_text) < 35 and not has_vid:
        return False
    if has_vid and len(raw_text) >= 12:
        src_low = str(cand.get("source_name") or "").lower()
        if any(w in src_low for w in ["afamily", "eva", "phụ nữ", "gia đình"]):
            return True
    if any(kw in t_low for kw in WOMEN_LIFE_POSITIVE_KEYWORDS):
        return True
    return False


def verify_chuyen_cua_mi_viral_appeal(raw_text: str, media_type: str = "photo") -> bool:
    """
    Kiểm duyệt bằng AI (Grok 4.20) trước khi chọn bài cho Chuyện Của Mị:
    - Với bài Ảnh: Chỉ duyệt những câu chuyện ĐỜI THỰC có tình tiết cụ thể, cảm xúc thật, mâu thuẫn hôn nhân/gia đình/nuôi con/tài chính.
    - Với Video Reels (đã kèm mô tả 8 khung hình thực tế): Duyệt cả các khoảnh khắc gia đình, con cái, vợ chồng, đời sống đáng yêu/xúc động/cảnh báo an toàn gia đình có sức hút viral cao.
    """
    clean = (raw_text or "").strip()
    min_len = 15 if media_type == "video" else 35
    if len(clean) < min_len:
        return False
    low = clean.lower()
    if any(bad in low for bad in WOMEN_OFF_TOPIC_KEYWORDS):
        return False
    try:
        import grok_engine

        prompt = (
            f"Bạn là Giám đốc Nội dung của Fanpage phụ nữ & gia đình 'Chuyện Của Mị' (độc giả: phụ nữ Việt Nam 25-44 tuổi).\n"
            f"Định dạng bài đăng: {media_type.upper()}.\n"
            f"Hãy thẩm định xem nội dung và bối cảnh hình ảnh dưới đây có phù hợp để đăng lên trang phụ nữ & gia đình không:\n"
            f"\"\"\"\n{clean[:1600]}\n\"\"\"\n\n"
            f"QUY TẮC DUYỆT:\n"
            f"1. DUYỆT NGAY (approved = true) nếu là: câu chuyện/video về gia đình, vợ chồng, bố mẹ và con cái, mẹ chồng nàng dâu, bảo vệ/nuôi dạy con, sức khỏe phụ nữ/gia đình, tình huống đời thường hài hước/đáng yêu/xúc động trong gia đình Việt Nam, hoặc tâm sự hôn nhân/tài chính.\n"
            f"2. TỪ CHỐI NGAY (approved = false) nếu là:\n"
            f"   - Bài PR/quảng cáo bệnh viện, phòng khám, nhãn hàng, minigame sự kiện.\n"
            f"   - Hình ảnh/nội dung máu me, nhau thai động vật, chó mèo đẻ, khối mô y tế gây phản cảm thị giác.\n"
            f"   - Tin thiên tai giông lốc tốc mái, va chạm/ngã xe ngoài đường, nhặt sticker sự kiện, hoặc tin vặt không có chiều sâu tâm lý phụ nữ và gia đình.\n"
            f"   - Tin bóng đá, concert ca nhạc Kpop, công an bắt giữ hình sự, tai nạn giao thông thảm khốc.\n"
            f"Trả về JSON: {{\"approved\": true/false, \"reason\": \"...\"}}"
        )
        raw = grok_engine.call_grok_chat(
            prompt=prompt,
            system_prompt="Bạn là biên tập viên kiểm duyệt nội dung. Chỉ trả về JSON hợp lệ.",
            temperature=0.1,
            max_tokens=150,
            timeout=18,
        )
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            return bool(parsed.get("approved"))
    except Exception as e:
        print(f"[verify_chuyen_cua_mi_viral_appeal] {e}", file=sys.stderr)
    return len(clean) >= min_len


def score_women_viral_candidate(cand: Dict[str, Any]) -> int:
    base_eng = int(cand.get("engagement_score") or 0)
    text = (cand.get("text") or "").lower()
    kw_hits = sum(1 for kw in WOMEN_LIFE_POSITIVE_KEYWORDS if kw in text)
    bonus = min(400, kw_hits * 55)
    if cand.get("video_urls"):
        bonus += 250
    return base_eng + bonus


def scan_women_portal_articles(max_per_feed: int = 5) -> List[Dict[str, Any]]:
    """
    Quét trực tiếp các bài tâm sự độc giả & câu chuyện hôn nhân/gia đình có thật đang hot trên
    Dân Trí (Tình yêu - Giới tính) và VnExpress (Tâm sự, Gia đình).
    Trả về danh sách ứng viên giàu tình tiết đời thực kèm ảnh bài báo (nếu có).
    """
    import httpx
    candidates: List[Dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    with httpx.Client(timeout=12.0, follow_redirects=True, trust_env=False, headers=headers) as client:
        for feed in WOMEN_PORTAL_RSS_FEEDS:
            feed_url = feed["url"]
            feed_name = feed["name"]
            default_pil = feed["pillar"]
            try:
                resp = client.get(feed_url)
                if resp.status_code != 200:
                    continue
                root = ET.fromstring(resp.content)
                items = root.findall(".//item")[:max_per_feed]
                for it in items:
                    title = html.unescape((it.findtext("title") or "").strip())
                    link = (it.findtext("link") or "").strip()
                    desc_raw = it.findtext("description") or ""
                    desc_clean = html.unescape(re.sub(r"<[^>]+>", "", desc_raw)).strip()
                    if not link or not title:
                        continue
                    if any(bad in title.lower() for bad in ["mẹo ", "cách làm", "món ngon", "thực đơn", "horoscope", "tử vi"]):
                        continue

                    pid = "portal_" + hashlib.md5(link.encode("utf-8")).hexdigest()[:12]
                    candidates.append(
                        {
                            "post_id": pid,
                            "title": title,
                            "summary": desc_clean,
                            "url": link,
                            "source_name": feed_name,
                            "pillar": classify_women_pillar(f"{title} {desc_clean}", default_pillar=default_pil),
                        }
                    )
            except Exception as e:
                print(f"[scan_women_portal_articles {feed_name}] {e}", file=sys.stderr)

    return candidates


def fetch_portal_article_detail(article_url: str) -> Dict[str, str]:
    """Tải nội dung chi tiết bài tâm sự/gia đình từ Dân Trí hoặc VnExpress kèm ảnh og:image thực tế."""
    import httpx
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, trust_env=False, headers=headers) as client:
            resp = client.get(article_url)
            raw_html = resp.text

        og_img = ""
        m_img = (
            re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', raw_html, flags=re.I)
            or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', raw_html, flags=re.I)
        )
        if m_img:
            cand_img = html.unescape(m_img.group(1).strip())
            if not any(x in cand_img.lower() for x in ["vne_logo", "logo", "default", "avatar"]):
                og_img = cand_img

        if "vnexpress.net" in article_url:
            raw_paras = re.findall(r'<p class=["\']Normal["\'][^>]*>(.*?)</p>', raw_html, flags=re.S | re.I)
        else:
            raw_paras = re.findall(r"<p[^>]*>(.*?)</p>", raw_html, flags=re.S | re.I)

        clean_paras: List[str] = []
        for p in raw_paras:
            txt = html.unescape(re.sub(r"<[^>]+>", "", p)).strip()
            txt = re.sub(r"\s+", " ", txt)
            if len(txt) < 45:
                continue
            if any(skip in txt for skip in ["Liên hệ toà soạn", "Theo dõi Dân trí", "function processSearch", "box-search-header", "Tổng Biên tập", "Bản quyền thuộc"]):
                continue
            clean_paras.append(txt)

        full_text = "\n\n".join(clean_paras[:14])
        return {"text": full_text, "image_url": og_img}
    except Exception as e:
        print(f"[fetch_portal_article_detail] {e}", file=sys.stderr)
        return {"text": "", "image_url": ""}


def _wrap_hook_two_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    """Chia câu Hook thành tối đa 2 dòng cân đối nhất, không cắt đôi từ ghép tiếng Việt."""
    clean = base_curator.clean_hook_text_no_markdown(text).upper()
    if "\n" in text:
        explicit = [base_curator.clean_hook_text_no_markdown(ln).upper() for ln in text.splitlines() if ln.strip()]
        if len(explicit) == 2:
            bb0 = draw.textbbox((0, 0), explicit[0], font=font)
            bb1 = draw.textbbox((0, 0), explicit[1], font=font)
            if (bb0[2] - bb0[0]) <= max_width and (bb1[2] - bb1[0]) <= max_width:
                return explicit

    words = clean.split()
    if not words:
        return ["CHUYỆN CỦA MỊ"]
    if len(words) > 8:
        words = words[:8]

    full_str = " ".join(words)
    bb_full = draw.textbbox((0, 0), full_str, font=font)
    if (bb_full[2] - bb_full[0]) <= max_width and len(words) <= 6:
        return [full_str]

    best_split = None
    best_diff = 999999
    for i in range(2, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        w1 = draw.textbbox((0, 0), l1, font=font)[2]
        w2 = draw.textbbox((0, 0), l2, font=font)[2]
        if w1 <= max_width and w2 <= max_width:
            diff = abs(w1 - w2)
            if diff < best_diff:
                best_diff = diff
                best_split = (l1, l2)

    if best_split:
        return [best_split[0], best_split[1]]

    mid = max(2, len(words) // 2)
    return [" ".join(words[:mid]), " ".join(words[mid:])]


def smart_crop_subject_for_square_frame(src: Image.Image, raw_image_path: Path) -> Image.Image:
    """
    Cắt thông minh vùng chủ thể chính (khuôn mặt, đầu, nửa thân trên) cho khung ảnh ngang 1200x895 (tỷ lệ ~4:3):
    1. Loại bỏ hoàn toàn phần bầu trời trống trải thừa phía trên hoặc dòng chữ caption TikTok/Reels chèn lơ lửng ("Tôi trước khi mang thai =>"...).
    2. Loại bỏ hoàn toàn phần banner/logo/khung chữ của Fanpage nguồn ở dưới đáy hoặc góc ảnh (như "28 NEWS", "BEATVN", "THEANH28"...).
    3. Bảo vệ tuyệt đối phần đầu và khuôn mặt nhân vật không bao giờ bị cắt cụt khi đưa vào khung 1200x895.
    """
    sw, sh = src.size
    if sw < 250 or sh < 250:
        return ImageOps.fit(src, (1200, 895), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))

    crop_box = None
    if raw_image_path and raw_image_path.exists():
        try:
            prompt = (
                "Analyze this image carefully to crop out ONLY the clean main photography area (especially any human face, head, and upper body) "
                "so it fits nicely inside a horizontal 4:3 frame (1200x895) WITHOUT cutting off anyone's head/face and WITHOUT any third-party text banners, "
                "source page logos (e.g., '28 NEWS', 'THEANH28', 'BEATVN', watermarks), or floating TikTok/Reels text captions in the sky/margins.\n"
                "Return ONLY valid JSON: {\"ymin\": float, \"ymax\": float, \"xmin\": float, \"xmax\": float} with normalized coordinates (0.0 to 1.0) "
                "representing the best clean crop box around the main human/subject."
            )
            res = grok_engine.call_grok_chat(
                prompt=prompt,
                system_prompt="You are a precision photo editor. Return ONLY valid JSON with keys ymin, ymax, xmin, xmax.",
                temperature=0.0,
                max_tokens=150,
                image_urls=[str(raw_image_path)],
            )
            if res:
                m = re.search(r"\{.*\}", res, flags=re.S)
                if m:
                    data = json.loads(m.group(0))
                    ymin = max(0.0, min(0.80, float(data.get("ymin", 0.0))))
                    ymax = max(ymin + 0.25, min(1.0, float(data.get("ymax", 1.0))))
                    xmin = max(0.0, min(0.40, float(data.get("xmin", 0.0))))
                    xmax = max(xmin + 0.45, min(1.0, float(data.get("xmax", 1.0))))
                    if (ymax - ymin) >= 0.25 and (xmax - xmin) >= 0.45:
                        crop_box = (
                            int(sw * xmin),
                            int(sh * ymin),
                            int(sw * xmax),
                            int(sh * ymax),
                        )
        except Exception as e:
            print(f"[smart_crop_subject_for_square_frame] Vision crop warning: {e}", file=sys.stderr)

    if crop_box:
        cropped = src.crop(crop_box)
        cw, ch = cropped.size
        # Nếu vùng chủ thể sau khi cắt vẫn quá dọc (portrait hẹp), dựng bố cục 2 lớp nền mờ + ảnh rõ để không cắt đầu/mặt
        if cw / max(1, ch) < 0.68:
            bg = ImageOps.fit(cropped.convert("RGB"), (1200, 895), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
            bg = bg.filter(ImageFilter.GaussianBlur(radius=24))
            fg_h = 895
            fg_w = max(1, int(cw * (fg_h / ch)))
            fg = cropped.convert("RGBA").resize((fg_w, fg_h), Image.Resampling.LANCZOS)
            out = bg.convert("RGBA")
            out.paste(fg, ((1200 - fg_w) // 2, 0), fg)
            return out
        # Ngược lại ưu tiên lấy từ đỉnh đầu nhân vật xuống (centering y=0.22) để không bao giờ phạm vào trán/đầu
        return ImageOps.fit(cropped, (1200, 895), method=Image.Resampling.LANCZOS, centering=(0.5, 0.22))

    # Fallback an toàn khi không có Vision: khử banner đáy bằng novatv_base + xử lý riêng ảnh dọc 9:16
    try:
        from server import novatv_page_curator as novatv_base
        src_clean = novatv_base.clean_photo_watermarks_and_banners(src.convert("RGB")).convert("RGBA")
    except Exception:
        src_clean = src.crop((int(sw * 0.04), int(sh * 0.04), int(sw * 0.96), int(sh * 0.90)))

    cw, ch = src_clean.size
    if cw / max(1, ch) < 0.78:
        bg = ImageOps.fit(src_clean.convert("RGB"), (1200, 895), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=24))
        fg_h = 895
        fg_w = max(1, int(cw * (fg_h / ch)))
        fg = src_clean.convert("RGBA").resize((fg_w, fg_h), Image.Resampling.LANCZOS)
        out = bg.convert("RGBA")
        out.paste(fg, ((1200 - fg_w) // 2, 0), fg)
        return out

    return ImageOps.fit(src_clean, (1200, 895), method=Image.Resampling.LANCZOS, centering=(0.5, 0.30))


def render_chuyen_cua_mi_square_photo(raw_image_path: Path, out_image_path: Path, hook_text: str) -> bool:
    """
    Gắn khung vuông tối giản 1200x1200 (chuyen_cua_mi_frame_square_1200x1200.png) lên ảnh tin tức/minh họa
    và in chữ Hook 2 dòng sắc nét bằng font Be Vietnam Pro Bold (#4E382F trên nền Ivory #F9F3EC).
    """
    try:
        ensure_minimalist_frames()
        fonts = frame_builder.ensure_brand_fonts()
        frame = Image.open(SQUARE_FRAME_PATH).convert("RGBA")
        src = Image.open(raw_image_path).convert("RGBA")

        photo_area = smart_crop_subject_for_square_frame(src, raw_image_path)
        canvas = Image.new("RGBA", (1200, 1200), IVORY + (255,))
        canvas.paste(photo_area, (0, 0))
        canvas.alpha_composite(frame)

        draw = ImageDraw.Draw(canvas)
        font_size = 42
        f_hook = ImageFont.truetype(fonts["bevietnam_bold"], font_size)
        lines = _wrap_hook_two_lines(draw, hook_text, f_hook, max_width=1080)

        while font_size > 24:
            widths = [draw.textbbox((0, 0), ln, font=f_hook)[2] for ln in lines]
            if max(widths) <= 1080:
                break
            font_size -= 2
            f_hook = ImageFont.truetype(fonts["bevietnam_bold"], font_size)
            lines = _wrap_hook_two_lines(draw, hook_text, f_hook, max_width=1080)

        if len(lines) == 1:
            bb = draw.textbbox((0, 0), lines[0], font=f_hook)
            lw = bb[2] - bb[0]
            draw.text(((1200 - lw) // 2, 1068), lines[0], font=f_hook, fill=DARK_BROWN + (255,))
        else:
            for idx, ln in enumerate(lines[:2]):
                bb = draw.textbbox((0, 0), ln, font=f_hook)
                lw = bb[2] - bb[0]
                ly = 1042 + idx * 58
                draw.text(((1200 - lw) // 2, ly), ln, font=f_hook, fill=DARK_BROWN + (255,))

        out_image_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.convert("RGB").save(str(out_image_path), format="JPEG", quality=95)
        is_clean, leak_reason = novatv_base.verify_media_no_third_party_brand_leak(
            out_image_path, own_brand="Chuyện của Mị", media_type="photo"
        )
        if not is_clean:
            print(f"[render_chuyen_cua_mi_square_photo] Phát hiện dính thương hiệu ({leak_reason}) -> Kích hoạt Bóc tách & Tái tạo ảnh sạch...", file=sys.stderr)
            rebuilt_rgb = novatv_base.reconstruct_clean_photo_from_branded_source(
                raw_image_path, hook_text=hook_text, leak_reason=leak_reason
            )
            if rebuilt_rgb is not None:
                from PIL import ImageOps
                rebuilt_area = ImageOps.fit(rebuilt_rgb.convert("RGBA"), (1200, 895), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
                canvas.paste(rebuilt_area, (0, 0))
                canvas.alpha_composite(frame)
                # Vẽ lại Hook trên frame
                draw2 = ImageDraw.Draw(canvas)
                if len(lines) == 1:
                    bb = draw2.textbbox((0, 0), lines[0], font=f_hook)
                    lw = bb[2] - bb[0]
                    draw2.text(((1200 - lw) // 2, 1068), lines[0], font=f_hook, fill=DARK_BROWN + (255,))
                else:
                    for idx, ln in enumerate(lines[:2]):
                        bb = draw2.textbbox((0, 0), ln, font=f_hook)
                        lw = bb[2] - bb[0]
                        ly = 1042 + idx * 58
                        draw2.text(((1200 - lw) // 2, ly), ln, font=f_hook, fill=DARK_BROWN + (255,))
                canvas.convert("RGB").save(str(out_image_path), format="JPEG", quality=95)
                is_clean2, _ = novatv_base.verify_media_no_third_party_brand_leak(
                    out_image_path, own_brand="Chuyện của Mị", media_type="photo"
                )
                if is_clean2:
                    return True
            try:
                out_image_path.unlink(missing_ok=True)
            except Exception:
                pass
            return False
        return True
    except Exception as e:
        print(f"[render_chuyen_cua_mi_square_photo] {e}", file=sys.stderr)
        return False


def render_chuyen_cua_mi_reel_video(raw_video_path: Path, out_video_path: Path, hook_text: str) -> bool:
    """
    Xử lý Video Reels 1080x1920 chuẩn thương hiệu Chuyện Của Mị:
    - Cắt bỏ rìa chứa khung/banner/logo của trang nguồn.
    - Dựng bố cục 2 lớp (nền mờ + video sắc nét chính giữa vùng 1080x1382).
    - Đóng Khung Dọc Tối Giản Chuyện Của Mị kèm 2 dòng Text Hook in hoa sắc nét trên nền Ivory #F9F3EC.
    """
    try:
        ensure_minimalist_frames()
        fonts = frame_builder.ensure_brand_fonts()
        frame_overlay = Image.open(REEL_FRAME_PATH).convert("RGBA")
        draw = ImageDraw.Draw(frame_overlay)

        font_size = 46
        f_hook = ImageFont.truetype(fonts["bevietnam_bold"], font_size)
        lines = _wrap_hook_two_lines(draw, hook_text, f_hook, max_width=980)

        while font_size > 24:
            widths = [draw.textbbox((0, 0), ln, font=f_hook)[2] for ln in lines]
            if max(widths) <= 980:
                break
            font_size -= 2
            f_hook = ImageFont.truetype(fonts["bevietnam_bold"], font_size)
            lines = _wrap_hook_two_lines(draw, hook_text, f_hook, max_width=980)

        if len(lines) == 1:
            bb = draw.textbbox((0, 0), lines[0], font=f_hook)
            lw = bb[2] - bb[0]
            draw.text(((1080 - lw) // 2, 1595), lines[0], font=f_hook, fill=DARK_BROWN + (255,))
        else:
            for idx, ln in enumerate(lines[:2]):
                bb = draw.textbbox((0, 0), ln, font=f_hook)
                lw = bb[2] - bb[0]
                ly = 1562 + idx * 62
                draw.text(((1080 - lw) // 2, ly), ln, font=f_hook, fill=DARK_BROWN + (255,))

        temp_overlay_png = MEDIA_DIR / f"tmp_overlay_{out_video_path.stem}.png"
        frame_overlay.save(str(temp_overlay_png), format="PNG")

        # Tự động phát hiện và cắt sạch banner/logo tĩnh của trang nguồn (AFamily, Eva, Beatvn, Theanh28)
        clean_vf_prefix = "[0:v]crop=iw*0.92:ih*0.84:iw*0.04:ih*0.06[v_clean]"
        try:
            probe_cmd = [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(raw_video_path),
            ]
            pr = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
            if pr.returncode == 0 and "x" in pr.stdout:
                vw, vh = [int(x) for x in pr.stdout.strip().split("x")[:2]]
                clean_chain, _, _ = novatv_base.build_video_clean_filter(raw_video_path, vw, vh)
                clean_vf_prefix = clean_chain.replace("[eq]", "[v_clean]")
        except Exception as ce:
            print(f"[render_chuyen_cua_mi_reel_video clean_filter] {ce}", file=sys.stderr)

        vf_complex = (
            f"{clean_vf_prefix};"
            f"[v_clean]split=2[v_bg][v_fg];"
            f"[v_bg]scale=1080:1382:force_original_aspect_ratio=increase,crop=1080:1382,boxblur=20:2,eq=brightness=-0.04:saturation=0.9[bg];"
            f"[v_fg]scale=1080:1382:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2[v_top];"
            f"color=c=#F9F3EC:s=1080x1920[canvas];"
            f"[canvas][v_top]overlay=0:0[base];"
            f"[base][1:v]overlay=0:0[outv]"
        )

        sfx_path = SERVER_DIR / "assets" / "sfx" / "whoosh_fast.wav"
        if sfx_path.exists():
            sfx_achain = ";[0:a]atempo=1.02,volume=1.05[orig_a];[2:a]volume=0.30,aresample=44100[sfx_a];[orig_a][sfx_a]amix=inputs=2:duration=first:dropout_transition=0[outa]"
            cmd = [
                "ffmpeg", "-y",
                "-i", str(raw_video_path),
                "-i", str(temp_overlay_png),
                "-i", str(sfx_path),
                "-filter_complex", vf_complex + sfx_achain,
                "-map", "[outv]",
                "-map", "[outa]",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_video_path),
            ]
        else:
            cmd = [
                "ffmpeg", "-y",
                "-i", str(raw_video_path),
                "-i", str(temp_overlay_png),
                "-filter_complex", vf_complex,
                "-map", "[outv]",
                "-map", "0:a?",
                "-af", "atempo=1.02,volume=1.05",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_video_path),
            ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if res.returncode != 0 or not out_video_path.exists() or out_video_path.stat().st_size <= 20000:
            try:
                temp_overlay_png.unlink(missing_ok=True)
            except Exception:
                pass
            return False
        is_clean, leak_reason = novatv_base.verify_media_no_third_party_brand_leak(
            out_video_path, own_brand="Chuyện của Mị", media_type="video"
        )
        if not is_clean:
            print(f"[render_chuyen_cua_mi_reel_video] Còn sót thương hiệu ({leak_reason}) -> Kích hoạt Phẫu thuật cắt khung & dựng lại Reels Chuyện Của Mị...", file=sys.stderr)
            if novatv_base.surgical_rerender_clean_video(
                raw_video_path,
                out_video_path,
                temp_overlay_png,
                leak_reason=leak_reason,
                own_brand="Chuyện của Mị",
                target_top_h=1382,
                bg_hex="#F9F3EC",
                audio_filter="atempo=1.02,volume=1.05",
            ):
                try:
                    temp_overlay_png.unlink(missing_ok=True)
                except Exception:
                    pass
                try:
                    import hyperframes_brand_enhancer as _hf_enh
                    _hf_enh.enhance_brand_reel_video(
                        out_video_path,
                        brand="chuyen_cua_mi",
                        hook_text=hook_text,
                        commentary_text=hook_text,
                    )
                except Exception as _hfe:
                    print(f"[render_chuyen_cua_mi_reel_video hf] {_hfe}", file=sys.stderr)
                return True
            try:
                temp_overlay_png.unlink(missing_ok=True)
                out_video_path.unlink(missing_ok=True)
            except Exception:
                pass
            return False
        try:
            temp_overlay_png.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            import hyperframes_brand_enhancer as _hf_enh
            _hf_enh.enhance_brand_reel_video(
                out_video_path,
                brand="chuyen_cua_mi",
                hook_text=hook_text,
                commentary_text=hook_text,
            )
        except Exception as _hfe:
            print(f"[render_chuyen_cua_mi_reel_video hf] {_hfe}", file=sys.stderr)
        return True
    except Exception as e:
        print(f"[render_chuyen_cua_mi_reel_video] {e}", file=sys.stderr)
        return False


def generate_chuyen_cua_mi_news_rewrite(
    raw_text: str,
    media_type: str = "video",
    pillar: str = "marriage_family",
    media_path: Optional[Path] = None,
) -> Dict[str, str]:
    """
    Biên tập lại tin bài / câu chuyện tâm sự có thật theo chuẩn chống văn mẫu AI (NOVA Humanizer VN):
    - Vào thẳng tình tiết đắt giá, con số hoặc lời thoại thật ngay câu đầu tiên.
    - Tuyệt đối không dùng sáo ngữ AI ("Cả mạng xã hội vừa xôn xao...", "Không chỉ... mà còn...", "Mị đọc mà thấy lòng mình rung động...").
    - Đặt câu hỏi hai chiều cụ thể để kích thích tranh luận dưới phần bình luận.
    """
    p_meta = PILLAR_META.get(pillar, PILLAR_META["marriage_family"])
    hashtags = p_meta["hashtags"]
    clean_raw = base_curator.strip_source_credit_lines(raw_text or "").strip()

    if media_path and Path(media_path).exists() and "[DIỄN BIẾN HÌNH ẢNH" not in clean_raw and "[MÔ TẢ HÌNH ẢNH" not in clean_raw:
        try:
            import grok_engine
            vis_ctx = grok_engine.analyze_media_visual_context(media_path, clean_raw, media_type=media_type)
            if vis_ctx:
                clean_raw = f"{clean_raw}\n\n[DIỄN BIẾN HÌNH ẢNH THỰC TẾ TRONG VIDEO/ẢNH]: {vis_ctx}"
        except Exception as ve:
            print(f"[generate_chuyen_cua_mi_news_rewrite vision] {ve}", file=sys.stderr)

    media_note = (
        "Định dạng bài đăng là VIDEO REELS thực tế."
        if media_type == "video"
        else "Định dạng bài đăng là ẢNH CÂU CHUYỆN / TIN TỨC THỰC TẾ (tuyệt đối không mở đầu Hook bằng từ CLIP hay VIDEO)."
    )

    prompt = (
        f"Bạn là Tổng Biên Tập của Fanpage phụ nữ & gia đình 'Chuyện Của Mị' (@chuyencuami.eva).\n"
        f"Dưới đây là một bài báo / câu chuyện đời thực từ nguồn báo chí và trang tin lớn:\n"
        f"\"\"\"\n{clean_raw[:2500]}\n\"\"\"\n\n"
        f"{media_note}\n"
        f"Hãy biên tập lại thành một bài đăng sâu sắc, chân thật 100%, có TIÊU ĐỀ GIẬT TÍT CÓ ĐIỂM NHẤN MẠNH ở dòng đầu tiên:\n"
        f"1. Tạo 'hook_line_1' và 'hook_line_2' (mỗi dòng 4 đến 6 chữ tiếng Việt in hoa, tổng 2 dòng 8-12 chữ) xoáy thẳng vào mâu thuẫn, nghịch lý hoặc con số đắt giá nhất của bài báo để in lên khung ảnh.\n"
        f"2. Tạo 'headline' (14 đến 24 chữ, VIẾT IN HOA TOÀN BỘ) đặt ở dòng đầu tiên của bài viết: Phải có cấu trúc 2 vế đối lập hoặc nêu bật ngay nút thắt kịch tính, con số, nghịch lý khiến phụ nữ đang lướt Facebook phải dừng lại đọc ngay (Ví dụ: 'CĂN HỘ 50M2 VẪN CÒN NỢ NGÂN HÀNG, NÀNG DÂU BỊ TRÁCH ÍCH KỶ VÌ TỪ CHỐI CHO EM CHỒNG Ở CÙNG' hoặc 'VƯỢT KHOẢNG CÁCH 24 TUỔI VÀ ĐỊNH KIẾN GIA ĐÌNH: CẶP ĐÔI TỪ XƯNG CHÚ - CHÁU ĐẾN HÔN NHÂN VIÊN MÃN'). Tuyệt đối không viết tiêu đề cụt lủn hoặc mở đầu bằng câu thoại trống không.\n"
        f"3. Viết 'body' (khoảng 160-230 chữ) chia thành 4 đoạn rõ ràng, bám sát 100% sự thật trong bài nguồn (TUYỆT ĐỐI CẤM tự bịa thêm giờ giấc kiểu 'lúc 6 giờ 40 phút sáng', cấm bịa tên nhân vật không có trong bài gốc):\n"
        f"   - Đoạn 1 (Tóm tắt sắc bén nút thắt): Đi thẳng vào tình huống thật, nhân vật thật, con số hoặc mâu thuẫn chính trong bài báo.\n"
        f"   - Đoạn 2 (Diễn biến & chi tiết thực tế): Kể lại rõ ràng những chi tiết đời thực, lời chia sẻ của người trong cuộc hoặc nhận định chuyên gia từ bài báo (tuyệt đối không ghi tên báo/trang nguồn).\n"
        f"   - Đoạn 3 (Chiều sâu góc nhìn phụ nữ & gia đình): Phân tích thẳng thắn, sâu sắc và thực tế về tâm lý hôn nhân, tài chính gia đình, nuôi dạy con hoặc sức khỏe phụ nữ rút ra từ vụ việc trên. CẤM dùng cấu trúc dịch máy 'Không chỉ... mà còn...', 'Bởi suy cho cùng...'.\n"
        f"   - Đoạn 4 (Câu hỏi tranh luận 2 chiều): Đặt 1 câu hỏi sắc bén đặt người đọc vào đúng tình huống trong bài để hội chị em vào chia sẻ quan điểm.\n"
        f"4. TUYỆT ĐỐI KHÔNG gắn icon hoa lá (🌸, 🌷, 🌿, ✨, 💬) ở đầu các đoạn văn. KHÔNG dùng ký tự Markdown (*, **, #, `) hay dấu gạch ngang dài (em dash).\n\n"
        f"Trả về đúng định dạng JSON hợp lệ:\n"
        f'{{"hook_line_1": "...", "hook_line_2": "...", "headline": "...", "body": "..."}}'
    )

    try:
        import grok_engine

        raw = grok_engine.call_grok_chat(
            prompt=prompt,
            system_prompt=(
                "Bạn là Tổng Biên Tập giàu kinh nghiệm của 'Chuyện Của Mị'. "
                "Chỉ biên tập từ sự thật báo chí có chiều sâu, tiêu đề có điểm nhấn mạnh mẽ, tuyệt đối không tự bịa chuyện hay viết văn mẫu AI. Luôn trả về JSON hợp lệ."
            ),
            temperature=0.45,
            max_tokens=1050,
            timeout=35,
        )
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            h1 = base_curator.clean_hook_text_no_markdown(str(parsed.get("hook_line_1") or "")).upper()
            h2 = base_curator.clean_hook_text_no_markdown(str(parsed.get("hook_line_2") or "")).upper()
            if media_type == "photo":
                h1 = re.sub(r"^(?:XEM\s+CLIP|CLIP|VIDEO)\s*[:\-–]?\s*", "", h1, flags=re.I).strip()
            h1 = grok_engine.ensure_complete_vietnamese_hook(
                grok_engine.proofread_vietnamese_text(h1, is_hook=True, context_text=clean_raw),
                full_title=clean_raw,
            )
            if h2:
                h2 = grok_engine.ensure_complete_vietnamese_hook(
                    grok_engine.proofread_vietnamese_text(h2, is_hook=True, context_text=clean_raw),
                    full_title=clean_raw,
                )
            headline = base_curator.clean_hook_text_no_markdown(str(parsed.get("headline") or "")).upper().strip()
            body = str(parsed.get("body") or parsed.get("caption") or "").strip()
            if headline and not body.upper().startswith(headline[:15]):
                full_cap_raw = f"{headline}\n\n{body}"
            else:
                full_cap_raw = body
            cap = grok_engine.proofread_vietnamese_text(full_cap_raw, is_hook=False)
            if h1 and cap:
                hook_combined = f"{h1}\n{h2}" if h2 else h1
                if hashtags.split()[0] not in cap:
                    cap = f"{cap}\n\n{hashtags}"
                return {
                    "hook_text": hook_combined,
                    "caption": format_chuyen_cua_mi_caption(cap),
                }
    except Exception as e:
        print(f"[generate_chuyen_cua_mi_news_rewrite] {e}", file=sys.stderr)

    return {}


def generate_chuyen_cua_mi_illustration(visual_prompt: str, out_raw_path: Path) -> bool:
    """
    Đã khóa hoàn toàn việc dùng lại ảnh bìa tĩnh (chuyen_cua_mi_cover.jpg) hoặc ảnh AI lặp lại.
    Chuyện Của Mị chỉ sử dụng 100% ảnh/video thật từ các báo điện tử lớn và Fanpage lớn.
    """
    return False


def generate_chuyen_cua_mi_story_package(pillar: str, theme_hint: str = "") -> Dict[str, str]:
    """
    Sáng tác bài tâm sự tình huống đời thực theo chuẩn chống văn mẫu AI (NOVA Humanizer VN):
    - Có nhân vật, con số cụ thể (tiền lương, chi phí, giờ giấc), lời thoại thật ngoài đời và mâu thuẫn rõ ràng.
    - Tuyệt đối cấm kiểu văn mẫu AI tả cảnh 'cô ấy ngồi dưới ánh đèn vàng vọt bên tách trà nguội'.
    """
    p_meta = PILLAR_META.get(pillar, PILLAR_META["marriage_family"])
    pil_name = p_meta["name"]
    hashtags = p_meta["hashtags"]
    chosen_theme = theme_hint or p_meta["themes"][0]

    sys_prompt_text = ""
    if SYSTEM_PROMPT_FILE.exists():
        try:
            sys_prompt_text = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8")[:3500]
        except Exception:
            pass

    prompt = (
        f"Bạn là cây bút kể chuyện đời thực chủ lực của Fanpage 'Chuyện Của Mị' (@chuyencuami.eva).\n"
        f"Trụ cột nội dung: {pil_name}\n"
        f"Tình huống khai thác: {chosen_theme}\n\n"
        f"YÊU CẦU BẮT BUỘC (CHỐNG VĂN MẪU AI 100%):\n"
        f"1. Tạo 'hook_line_1' và 'hook_line_2' (mỗi dòng 4 đến 6 chữ tiếng Việt in hoa, tổng 2 dòng 8-12 chữ) xoáy thẳng vào tình huống/mâu thuẫn đắt nhất để in lên khung ảnh.\n"
        f"2. Viết 'caption' dài khoảng 170-240 chữ kể một câu chuyện tình huống ĐỜI THỰC cụ thể (có thể kể ở ngôi thứ nhất 'Mình/Em' như lời tâm sự thật, hoặc kể một lát cắt có tên nhân vật, con số tiền bạc/giờ giấc cụ thể và câu thoại thật):\n"
        f"   - Đoạn 1 (Mở bài trực diện): Mở ngay bằng một câu nói thật của chồng/mẹ chồng/đồng nghiệp/con cái hoặc một con số/tình huống cụ thể vừa xảy ra. TUYỆT ĐỐI CẤM mở bài bằng: 'Có những ngày...', 'Có những tối...', 'Có những lần, người phụ nữ...', 'Mười giờ tối, cô ngồi một mình...', 'Cô ấy ngồi bên bàn ăn dưới ánh đèn vàng vọt...'.\n"
        f"   - Đoạn 2 (Chi tiết mâu thuẫn đời thực): Kể cụ thể chuyện gì đã xảy ra, ai nói câu gì, phản ứng ra sao. Đan xen câu ngắn (4-6 chữ) và câu dài tự nhiên như người Việt nói chuyện ngoài đời.\n"
        f"   - Đoạn 3 (Góc nhìn sắc sảo): Một nhận định thẳng thắn, thực tế và thấm thía về bài học trong hôn nhân/cuộc sống. CẤM dùng 'Bởi suy cho cùng', 'Không chỉ... mà còn...', 'Hành trình làm mẹ', 'Khí sắc của người phụ nữ'.\n"
        f"   - Đoạn 4 (Câu hỏi kích hoạt bình luận): Đặt 1 câu hỏi cụ thể sát với tình huống trong bài để hội chị em vào chia sẻ hoặc tranh luận.\n"
        f"   - Dòng cuối cùng: {hashtags}\n"
        f"3. Tạo 'visual_prompt' (tiếng Anh, 25-40 từ) mô tả cảnh chụp ảnh đời thực tại Việt Nam (photorealistic candid scene) khớp với tình huống trong bài, tuyệt đối không vẽ tranh màu nước hay cảnh uống trà bên cửa sổ lặp lại.\n"
        f"4. TUYỆT ĐỐI KHÔNG gắn icon hoa lá (🌸, 🌷, 🌿, ✨, 💬) vào đầu đoạn văn. KHÔNG dùng ký tự Markdown (*, **, #, `) hay dấu gạch ngang dài (em dash).\n\n"
        f"Trả về đúng định dạng JSON hợp lệ:\n"
        f'{{"hook_line_1": "...", "hook_line_2": "...", "caption": "...", "visual_prompt": "..."}}'
    )

    try:
        import grok_engine

        raw = grok_engine.call_grok_chat(
            prompt=prompt,
            system_prompt=(
                "Bạn là biên tập viên trưởng của 'Chuyện Của Mị'. "
                "Viết tiếng Việt đời thường, sắc sảo, giàu chi tiết thật, tuyệt đối không viết văn mẫu AI sáo rỗng.\n"
                + sys_prompt_text
            ),
            temperature=0.6,
            max_tokens=1100,
            timeout=35,
        )
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            h1 = base_curator.clean_hook_text_no_markdown(str(parsed.get("hook_line_1") or "")).upper()
            h2 = base_curator.clean_hook_text_no_markdown(str(parsed.get("hook_line_2") or "")).upper()
            raw_cap_ctx = str(parsed.get("caption") or chosen_theme).strip()
            h1 = grok_engine.ensure_complete_vietnamese_hook(
                grok_engine.proofread_vietnamese_text(h1, is_hook=True, context_text=raw_cap_ctx),
                full_title=raw_cap_ctx,
            )
            if h2:
                h2 = grok_engine.ensure_complete_vietnamese_hook(
                    grok_engine.proofread_vietnamese_text(h2, is_hook=True, context_text=raw_cap_ctx),
                    full_title=raw_cap_ctx,
                )
            cap = grok_engine.proofread_vietnamese_text(str(parsed.get("caption") or "").strip(), is_hook=False)
            v_prompt = str(parsed.get("visual_prompt") or p_meta["visual_scene"]).strip()
            if h1 and cap:
                hook_combined = f"{h1}\n{h2}" if h2 else h1
                if hashtags.split()[0] not in cap:
                    cap = f"{cap}\n\n{hashtags}"
                clean_cap = format_chuyen_cua_mi_caption(cap)
                return {
                    "hook_text": hook_combined,
                    "caption": clean_cap,
                    "visual_prompt": v_prompt,
                    "title": f"{h1} {h2}".strip(),
                }
    except Exception as e:
        print(f"[generate_chuyen_cua_mi_story_package] {e}", file=sys.stderr)

    return {}


def strip_ccm_ai_cliches(text: str) -> str:
    """Khử sạch các từ nối dịch máy và cụm từ văn mẫu AI còn sót lại trong văn bản."""
    cleaned = text
    replacements = [
        (r"(?i)\bkhông chỉ\s+([^,\n]+?)\s+mà còn\s+", r"\1 và "),
        (r"(?i)\bđó không chỉ là\s+([^,\n]+?),?\s+mà còn là\s+", r"Đó vừa là \1, vừa là "),
        (r"(?i)\bbởi suy cho cùng,?\s*", ""),
        (r"(?i)\bsuy cho cùng,?\s*", ""),
        (r"(?i)\bhơn thế nữa,?\s*", "Chưa kể, "),
        (r"(?i)\bđáng chú ý là,?\s*", ""),
    ]
    for pat, rep in replacements:
        cleaned = re.sub(pat, rep, cleaned)
    return cleaned


def format_chuyen_cua_mi_caption(text: str) -> str:
    """
    Chuẩn hóa trình bày Caption cho Chuyện Của Mị (Chuẩn Humanizer - Chống Văn Mẫu AI):
    - Xoá sạch 100% dấu *, **, `, __, ### và dấu gạch ngang dài (em dash).
    - Xoá sạch các icon hoa lá máy móc (🌸, 🌷, 🌿, ✨, 🍃, 💬) ở đầu mỗi đoạn văn khiến bài viết trông như danh sách do AI tạo tự động.
    - Giữ bố cục đoạn văn tự nhiên, thoáng mắt như người thật viết.
    """
    if not text:
        return ""
    try:
        import grok_engine
        text = grok_engine.clean_source_artifacts_from_text(text)
    except Exception:
        pass
    cleaned = re.sub(r"[\*`]+", "", text)
    cleaned = re.sub(r"__+", "", cleaned)
    cleaned = re.sub(r"(?m)^#+\s+", "", cleaned)
    cleaned = cleaned.replace("—", "-").replace("–", "-")
    cleaned = strip_ccm_ai_cliches(cleaned)

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned.strip()) if p.strip()]
    if not paragraphs:
        return cleaned.strip()

    out_paras: List[str] = []
    for para in paragraphs:
        para_clean = re.sub(r"^[\*\-\+]\s+", "", para).strip()
        # Xóa các icon hoa lá / cảm xúc đầu đoạn văn kiểu template AI
        para_clean = re.sub(r"^[🌸🌷🌿✨🍃🌺🌻🌼💬👉📌🔸💡🔥❤️]+\s*", "", para_clean).strip()
        if para_clean:
            out_paras.append(para_clean)

    return "\n\n".join(out_paras)


def compose_chuyen_cua_mi_top_comment(pillar: str = "marriage_family", title: str = "") -> str:
    """
    Tạo nội dung Top Comment điều hướng traffic về hệ sinh thái Thất Trụ 7 Website và Zalo Group.
    Áp dụng theo đúng định vị và tệp độc giả phụ nữ, gia đình của Chuyện Của Mị.
    """
    if pillar in ("wellness_beauty", "motherhood"):
        web_url = "http://127.0.0.1:7788"
        web_label = "Cẩm nang chăm sóc sức khỏe, y tế gia đình và nuôi dạy con tại Nova"
    elif pillar in ("self_emotion", "life_wisdom"):
        web_url = "https://thuvienprompt.net?utm_source=fb_chuyencuami&utm_medium=top_comment&utm_campaign=women_ai_tools"
        web_label = "Kho công cụ AI và prompt mẫu giúp phụ nữ kinh doanh, tối ưu hóa công việc tại Thư Viện Prompt"
    else:  # marriage_family, daily_touch
        web_url = "https://nguyenhainam.net?utm_source=fb_chuyencuami&utm_medium=top_comment&utm_campaign=family_growth"
        web_label = "Góc nhìn phát triển bản thân, tư vấn khởi nghiệp và tự chủ tài chính tại nguyenhainam.net"

    zalo_link = "https://zalo.me/g/rbrcyp644?utm_source=fb_chuyencuami&utm_medium=top_comment&utm_campaign=women_community"

    return (
        f"👉 Đọc thêm cẩm nang chi tiết và tài nguyên chia sẻ cùng chủ đề: {web_url} ({web_label})\n\n"
        f"👥 Tham gia Không Gian Giao Lưu & Chia Sẻ Dành Riêng Cho Chị Em (kết nối, nhận tài liệu miễn phí và cùng nhau phát triển): {zalo_link}\n\n"
        f"💬 Chị em có góc nhìn hoặc trải nghiệm nào về câu chuyện này không? Hãy cùng để lại bình luận để tâm sự và chia sẻ cùng Mị nhé!"
    )


def post_top_comment_to_chuyen_cua_mi_post(post_id: str, comment_text: str) -> Dict[str, Any]:
    """Đăng Top Comment bằng danh nghĩa Admin Page Chuyện Của Mị qua Meta Graph API v21.0."""
    import httpx

    page_id, page_token, _, _ = base_curator.get_target_page_token("chuyen_cua_mi")
    if not page_token:
        return {"ok": False, "error": "Thiếu Page Access Token của Chuyện Của Mị"}

    raw_pid = str(post_id).strip()
    target_ids = [raw_pid]
    if "_" not in raw_pid and page_id:
        target_ids.insert(0, f"{page_id}_{raw_pid}")

    for tid in target_ids:
        url = f"https://graph.facebook.com/v21.0/{tid}/comments"
        data = {
            "access_token": page_token,
            "message": comment_text,
        }
        try:
            with httpx.Client(timeout=30, trust_env=False) as client:
                resp = client.post(url, data=data)
            res_json = resp.json()
            if resp.status_code == 200 and res_json.get("id"):
                return {"ok": True, "comment_id": res_json["id"]}
        except Exception as e:
            print(f"[post_top_comment_to_chuyen_cua_mi_post] {tid} error: {e}", file=sys.stderr)

    return {"ok": False, "error": "Không thể đăng Top Comment lên post"}


def publish_media_to_chuyen_cua_mi(
    media_path: Path,
    caption: str,
    media_type: str = "photo",
    title: str = "",
    pillar: str = "marriage_family",
    hook_text: str = "",
) -> Dict[str, Any]:
    """
    Đăng trực tiếp bài Ảnh (1200x1200) hoặc Video Reels (1080x1920) đã gắn khung tối giản
    lên Fanpage Chuyện Của Mị (1555248514786422) qua Meta Graph API v21.0, tự động thả Top Comment
    điều hướng traffic về hệ sinh thái Thất Trụ 7 Website & Zalo Community, và kích hoạt Auto-Seeding 2 chiều.
    """
    import httpx

    page_id, page_token, page_name, page_slug = base_curator.get_target_page_token("chuyen_cua_mi")
    if not page_token:
        return {"ok": False, "error": "Không tìm thấy Page Access Token của Fanpage Chuyện Của Mị."}

    clean_cap = format_chuyen_cua_mi_caption(caption)
    try:
        if media_type == "video":
            url = f"https://graph-video.facebook.com/v21.0/{page_id}/videos"
            data = {
                "access_token": page_token,
                "description": clean_cap,
            }
            if title:
                data["title"] = base_curator.clean_hook_text_no_markdown(title)[:250]
            with httpx.Client(timeout=300, trust_env=False) as client:
                with open(media_path, "rb") as f:
                    files = {"source": (media_path.name, f, "video/mp4")}
                    resp = client.post(url, data=data, files=files)
            res_json = resp.json()
            if resp.status_code == 200 and res_json.get("id"):
                vid_id = str(res_json["id"])
                published_url = f"https://www.facebook.com/{page_slug}/videos/{vid_id}"

                top_comment_txt = compose_chuyen_cua_mi_top_comment(pillar=pillar, title=title or hook_text)
                top_comment_id = ""
                try:
                    c_res = post_top_comment_to_chuyen_cua_mi_post(vid_id, top_comment_txt)
                    if c_res.get("ok"):
                        top_comment_id = c_res.get("comment_id", "")
                        print(f"[chuyen_cua_mi] ✅ Đã thả Top Comment điều hướng traffic: {top_comment_id}", flush=True)
                except Exception as ce:
                    print(f"[chuyen_cua_mi top_comment] {ce}", file=sys.stderr)

                try:
                    import fb_seeding
                    fb_seeding.spawn_auto_seeding_background(
                        target_page_id=page_id,
                        post_api_id=vid_id,
                        post_caption=clean_cap,
                        target_page_name=page_name,
                    )
                except Exception as se:
                    print(f"[chuyen_cua_mi video auto_seeding] {se}", file=sys.stderr)
                try:
                    import fb_story_publisher
                    fb_story_publisher.spawn_auto_story_background(
                        page_id=page_id,
                        page_token=page_token,
                        media_path=media_path,
                        media_type="video",
                        caption=clean_cap,
                        source_post_id=vid_id,
                    )
                except Exception as ste:
                    print(f"[chuyen_cua_mi video auto_story] {ste}", file=sys.stderr)
                return {
                    "ok": True,
                    "media_type": "video",
                    "page_id": page_id,
                    "page_name": page_name,
                    "api_id": vid_id,
                    "url": published_url,
                    "top_comment_id": top_comment_id,
                }
            else:
                err_msg = res_json.get("error", {}).get("message") or str(res_json)
                return {"ok": False, "error": f"Meta Graph Video API error ({resp.status_code}): {err_msg}"}

        else:
            url = f"https://graph.facebook.com/v21.0/{page_id}/photos"
            with httpx.Client(timeout=120, trust_env=False) as client:
                with open(media_path, "rb") as f:
                    files = {"source": (media_path.name, f, "image/jpeg")}
                    resp = client.post(url, data={"access_token": page_token, "caption": clean_cap}, files=files)
            res_json = resp.json()
            if resp.status_code == 200 and res_json.get("id"):
                photo_fbid = str(res_json["id"])
                api_id = str(res_json.get("post_id") or photo_fbid)
                published_url = f"https://www.facebook.com/photo.php?fbid={photo_fbid}"
                try:
                    with httpx.Client(timeout=12, trust_env=False) as client_meta:
                        r_meta = client_meta.get(
                            f"https://graph.facebook.com/v21.0/{api_id}",
                            params={"fields": "permalink_url,attachments{url}", "access_token": page_token},
                        ).json()
                        att_list = ((r_meta.get("attachments") or {}).get("data") or [])
                        att_url = str(att_list[0].get("url") or "").strip() if att_list else ""
                        if att_url.startswith("https://www.facebook.com/photo"):
                            published_url = att_url
                except Exception:
                    pass

                top_comment_txt = compose_chuyen_cua_mi_top_comment(pillar=pillar, title=title or hook_text)
                top_comment_id = ""
                try:
                    c_res = post_top_comment_to_chuyen_cua_mi_post(api_id, top_comment_txt)
                    if c_res.get("ok"):
                        top_comment_id = c_res.get("comment_id", "")
                        print(f"[chuyen_cua_mi] ✅ Đã thả Top Comment điều hướng traffic: {top_comment_id}", flush=True)
                except Exception as ce:
                    print(f"[chuyen_cua_mi top_comment] {ce}", file=sys.stderr)

                try:
                    import fb_seeding
                    fb_seeding.spawn_auto_seeding_background(
                        target_page_id=page_id,
                        post_api_id=api_id,
                        post_caption=clean_cap,
                        target_page_name=page_name,
                    )
                except Exception as se:
                    print(f"[chuyen_cua_mi photo auto_seeding] {se}", file=sys.stderr)
                try:
                    import fb_story_publisher
                    fb_story_publisher.spawn_auto_story_background(
                        page_id=page_id,
                        page_token=page_token,
                        media_path=media_path,
                        media_type="photo",
                        caption=clean_cap,
                        source_post_id=api_id,
                    )
                except Exception as ste:
                    print(f"[chuyen_cua_mi photo auto_story] {ste}", file=sys.stderr)
                return {
                    "ok": True,
                    "media_type": "photo",
                    "page_id": page_id,
                    "page_name": page_name,
                    "photo_fbid": photo_fbid,
                    "api_id": api_id,
                    "url": published_url,
                    "top_comment_id": top_comment_id,
                }
            else:
                err_msg = res_json.get("error", {}).get("message") or str(res_json)
                return {"ok": False, "error": f"Meta Graph Photo API error ({resp.status_code}): {err_msg}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def curate_and_publish_portal_confession_post(
    target_pillar: Optional[str] = None,
    auto_publish: bool = True,
) -> Dict[str, Any]:
    """
    Săn trực tiếp các câu chuyện tâm sự hôn nhân, gia đình, mẹ chồng nàng dâu, chuyện sinh con có thật
    từ chuyên mục Tâm sự / Gia đình / Tình yêu của VnExpress & Dân Trí, kết hợp ảnh thật của bài báo
    (hoặc ảnh chụp đời thực AI nếu bài tâm sự không kèm ảnh) và xuất bản lên Chuyện Của Mị.
    """
    history = load_history()
    processed_map = history.get("processed_posts", {})
    portal_cands = scan_women_portal_articles(max_per_feed=6)
    import grok_engine
    import httpx

    for cand in portal_cands:
        pid = cand["post_id"]
        if pid in processed_map:
            continue
        cand_pillar = cand["pillar"]
        if target_pillar and cand_pillar != target_pillar:
            continue

        detail = fetch_portal_article_detail(cand["url"])
        full_story = detail.get("text") or ""
        img_url = detail.get("image_url") or ""
        if len(full_story) < 200 or not img_url:
            continue

        raw_img_path = MEDIA_DIR / f"raw_portal_{pid}.jpg"
        proc_img_path = MEDIA_DIR / f"ccm_portal_square_{pid}.jpg"
        img_downloaded = False
        try:
            with httpx.Client(timeout=20, follow_redirects=True, trust_env=False) as client:
                ir = client.get(img_url, headers={"User-Agent": "Mozilla/5.0"})
                if ir.status_code == 200 and len(ir.content) > 10000:
                    raw_img_path.write_bytes(ir.content)
                    img_downloaded = True
        except Exception:
            pass

        if not img_downloaded:
            continue

        combined_raw = f"{cand['title']}\n\n{full_story}"
        if grok_engine.is_duplicate_story_content(combined_raw, existing_records=processed_map):
            continue
        if not verify_chuyen_cua_mi_viral_appeal(combined_raw, media_type="photo"):
            continue

        pkg = generate_chuyen_cua_mi_news_rewrite(combined_raw, media_type="photo", pillar=cand_pillar)
        if not pkg or not pkg.get("hook_text") or not pkg.get("caption"):
            continue

        hook_text = pkg["hook_text"]
        caption = pkg["caption"]
        if grok_engine.is_duplicate_story_content(caption, candidate_hook=hook_text, existing_records=processed_map):
            continue

        if not render_chuyen_cua_mi_square_photo(raw_img_path, proc_img_path, hook_text=hook_text):
            continue

        final_media_type = "photo"
        reel_vid_path = MEDIA_DIR / f"ccm_portal_reel_{pid}.mp4"
        voice_used = ""
        try:
            import news_photo_to_reel_producer as p2r
            if p2r.is_suitable_for_photo_to_reel(cand["title"], combined_raw, [raw_img_path]):
                r_res = p2r.build_news_reel_from_photos(
                    brand_key="chuyen_cua_mi",
                    post_id=pid,
                    hook_text=hook_text,
                    title=cand["title"],
                    raw_content=combined_raw,
                    photo_paths=[raw_img_path],
                    output_video_path=reel_vid_path,
                    caption=caption,
                    market_or_pillar=cand_pillar,
                )
                if r_res.get("ok") and reel_vid_path.is_file():
                    final_media_type = "video"
                    voice_used = str(r_res.get("voice_used") or "")
        except Exception as p2r_err:
            print(f"[chuyen_cua_mi portal photo_to_reel {pid}] {p2r_err}", file=sys.stderr)

        pil_name = PILLAR_META.get(cand_pillar, PILLAR_META["marriage_family"])["name"]
        record: Dict[str, Any] = {
            "post_id": pid,
            "page_id": PAGE_ID,
            "page_name": PAGE_NAME,
            "pillar": cand_pillar,
            "pillar_name": pil_name,
            "source_type": "portal_confession_rss",
            "source_name": cand.get("source_name", ""),
            "source_url": cand.get("url", ""),
            "media_type": final_media_type,
            "original_text": combined_raw[:2500],
            "hook_text": hook_text,
            "rewritten_caption": caption,
            "raw_photo": str(raw_img_path),
            "photos": [str(proc_img_path)],
            "processed_video": str(reel_vid_path) if final_media_type == "video" else "",
            "voice_used": voice_used,
            "curated_at": datetime.now().isoformat(),
            "status": "pending_approval",
        }

        pub_res = None
        if auto_publish:
            pub_res = publish_media_to_chuyen_cua_mi(
                reel_vid_path if final_media_type == "video" else proc_img_path,
                caption,
                media_type=final_media_type,
                title=hook_text.replace("\n", " "),
                pillar=cand_pillar,
                hook_text=hook_text,
            )
            if pub_res.get("ok"):
                record["status"] = "published"
                record["published_at"] = datetime.now().isoformat()
                record["published_url"] = pub_res.get("url", "")
                record["published_api_id"] = pub_res.get("api_id", "")

        history.setdefault("processed_posts", {})[pid] = record
        save_history(history)
        return {
            "ok": True,
            "mode": "portal_confession",
            "post_id": pid,
            "pillar": cand_pillar,
            "pillar_name": pil_name,
            "source_name": cand.get("source_name", ""),
            "source_url": cand.get("url", ""),
            "media_type": final_media_type,
            "voice_used": voice_used,
            "hook_text": hook_text,
            "rewritten_caption": caption,
            "processed_media": str(reel_vid_path if final_media_type == "video" else proc_img_path),
            "published": pub_res,
        }

    return {"ok": False, "error": "Chưa tìm thấy bài tâm sự/gia đình mới nào từ cổng báo chí."}


def scan_source_page_reels_ssr(
    page_url: str,
    source_name: str,
    max_reels: int = 6,
    default_pillar: str = "marriage_family",
    processed_map: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Quét nhanh danh sách ID Video Reels 9:16 mới nhất từ tab /reels của các Fanpage lớn
    (chỉ tốn 1 HTTP request/trang, chi tiết từng Reel sẽ được tải on-demand khi duyệt ứng viên).
    """
    proc = processed_map or {}
    reels_url = f"{page_url.rstrip('/')}/reels"
    found_reels: List[Dict[str, Any]] = []
    is_core_women = any(w in source_name.lower() for w in ["afamily", "eva", "phụ nữ", "gia đình"])
    try:
        raw_html = novatv_base.fetch_html(reels_url, use_desktop_ua=False, timeout=15)
        rids = list(
            dict.fromkeys(
                re.findall(r"reel\\?/(\d+)", raw_html)
                + re.findall(r"videos\\?/(\d+)", raw_html)
            )
        )[:max_reels]
        for idx, rid in enumerate(rids):
            pid = f"reel_{rid}"
            if pid in proc or rid in proc:
                continue
            reel_permalink = f"https://www.facebook.com/reel/{rid}"
            found_reels.append({
                "post_id": pid,
                "url": reel_permalink,
                "source_name": source_name,
                "source_page_url": page_url,
                "creation_time": int(time.time()) - idx,
                "text": "",
                "fbids": [],
                "video_urls": [reel_permalink],
                "pillar": default_pillar,
                "is_reel_tab": True,
                "is_core_women_page": is_core_women,
                "viral_score": (2500 if is_core_women else 1500) - idx * 50,
            })
    except Exception as e:
        print(f"[scan_source_page_reels_ssr {source_name}] {e}", file=sys.stderr)
    return found_reels


def enrich_reel_candidate_ssr(cand: Dict[str, Any]) -> bool:
    """Nạp on-demand nội dung caption và kiểm tra luồng MP4 trực tiếp của 1 ứng viên Reel."""
    reel_permalink = cand.get("url") or ""
    if not reel_permalink:
        return False
    try:
        rh = novatv_base.fetch_html(reel_permalink, use_desktop_ua=True, timeout=16)
        if not re.search(r"browser_native_hd_url|playable_url", rh):
            return False
        scripts = re.findall(r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>', rh, flags=re.S)
        msgs: List[str] = []
        for s in scripts:
            if '"message"' in s:
                try:
                    novatv_base._extract_messages_recursive(json.loads(s), msgs)
                except Exception:
                    pass
        main_text = (msgs[0] if msgs else "").strip()
        cand["text"] = main_text
        rx_vals = [int(x) for x in re.findall(r'"reaction_count":\s*\{\s*"count":\s*(\d+)', rh)]
        cm_vals = [int(x) for x in re.findall(r'"comments":\s*\{\s*"total_count":\s*(\d+)', rh)]
        sh_vals = [int(x) for x in re.findall(r'"share_count":\s*\{\s*"count":\s*(\d+)', rh)]
        cand["reactions"] = max(rx_vals) if rx_vals else 150
        cand["comments"] = max(cm_vals) if cm_vals else 25
        cand["shares"] = max(sh_vals) if sh_vals else 15
        cand["pillar"] = classify_women_pillar(main_text, default_pillar=str(cand.get("pillar") or "marriage_family"))
        return True
    except Exception as e:
        print(f"[enrich_reel_candidate_ssr] {e}", file=sys.stderr)
        return False


def curate_and_publish_viral_real_post(
    target_media_type: str = "video",
    target_pillar: Optional[str] = None,
    auto_publish: bool = True,
) -> Dict[str, Any]:
    """
    Quét trực tiếp các bài đăng / Video Reels thực tế đang hot từ dàn Siêu Page đời sống - phụ nữ - gia đình
    (bao gồm cả tab /reels chuyên biệt), phân tích 8 khung hình thực tế bằng Grok Vision,
    khử sạch banner trang nguồn, gắn Bộ Khung Tối Giản Chuyện Của Mị và xuất bản.
    """
    process_pending_ccm_post_edits(max_per_cycle=1)
    cfg = load_config()
    history = load_history()
    processed_map = history.get("processed_posts", {})
    source_pages = cfg.get("source_pages") or DEFAULT_CONFIG["source_pages"]

    from concurrent.futures import ThreadPoolExecutor

    all_candidates: List[Dict[str, Any]] = []

    def _scan_one(sp: Dict[str, Any]) -> List[Dict[str, Any]]:
        sp_url = sp.get("url") or ""
        sp_name = sp.get("name") or ""
        default_pil = str(sp.get("pillar") or "marriage_family")
        found: List[Dict[str, Any]] = []
        try:
            import grok_engine
            if target_media_type == "video":
                reel_items = scan_source_page_reels_ssr(
                    sp_url,
                    source_name=sp_name,
                    max_reels=10,
                    default_pillar=default_pil,
                    processed_map=processed_map,
                )
                found.extend(reel_items)
                if len(reel_items) >= 2:
                    return found

            scanned = novatv_base.scan_source_page_ssr(sp_url, source_name=sp_name, max_posts=10, market=default_pil)
            for item in scanned:
                pid = str(item.get("post_id") or "")
                if not pid or pid in processed_map:
                    continue
                if not is_relevant_women_life_post(item):
                    continue
                if grok_engine.is_duplicate_story_content(item.get("text", ""), existing_records=processed_map):
                    continue
                pil = classify_women_pillar(item.get("text", ""), default_pillar=default_pil)
                if target_pillar and pil != target_pillar:
                    continue
                item["pillar"] = pil
                item["viral_score"] = score_women_viral_candidate(item)
                found.append(item)
        except Exception as se:
            print(f"[chuyen_cua_mi scan {sp_name}] {se}", file=sys.stderr)
        return found

    with ThreadPoolExecutor(max_workers=8) as ex:
        for batch in ex.map(_scan_one, source_pages):
            all_candidates.extend(batch)

    all_candidates.sort(
        key=lambda c: (
            0 if (target_media_type == "video" and c.get("is_reel_tab") and c.get("is_core_women_page")) else (
                1 if (target_media_type == "video" and c.get("is_reel_tab")) else (
                    2 if (target_media_type == "video" and c.get("video_urls")) else (
                        0 if (target_media_type == "photo" and c.get("fbids") and not c.get("video_urls")) else 3
                    )
                )
            ),
            -int(c.get("viral_score") or 0),
            -int(c.get("creation_time") or 0),
        )
    )

    for cand in all_candidates:
        pid = str(cand["post_id"])
        if pid in processed_map:
            continue

        if cand.get("is_reel_tab") and not cand.get("text"):
            if not enrich_reel_candidate_ssr(cand):
                processed_map[pid] = {"status": "skipped_no_mp4", "curated_at": datetime.now().isoformat()}
                continue
            if not is_relevant_women_life_post(cand):
                processed_map[pid] = {"status": "skipped_off_topic", "curated_at": datetime.now().isoformat()}
                continue
            if target_pillar and cand.get("pillar") != target_pillar:
                continue

        cand_pillar = str(cand.get("pillar") or "marriage_family")
        pil_name = PILLAR_META.get(cand_pillar, PILLAR_META["marriage_family"])["name"]

        if not cand.get("fbids") and not cand.get("video_urls"):
            novatv_base.enrich_post_from_permalink_ssr(cand)
        elif len(cand.get("text") or "") < 100 and not pid.startswith("reel_"):
            novatv_base.enrich_post_from_permalink_ssr(cand)

        has_video = bool(cand.get("video_urls"))
        has_photo = bool(cand.get("fbids"))
        import grok_engine
        raw_text = grok_engine.clean_source_artifacts_from_text((cand.get("text") or "").strip())
        min_raw_len = 12 if (target_media_type == "video" and has_video) else 35
        if len(raw_text) < min_raw_len:
            continue
        if grok_engine.is_duplicate_story_content(raw_text, existing_records=processed_map):
            continue

        if target_media_type == "video" and has_video:
            vid_url = cand["video_urls"][0]
            raw_vid_path = MEDIA_DIR / f"raw_vid_{pid}.mp4"
            proc_vid_path = MEDIA_DIR / f"ccm_reel_{pid}.mp4"
            if not novatv_base.download_video_direct_http(vid_url, raw_vid_path):
                processed_map[pid] = {"status": "skipped_dl_fail", "curated_at": datetime.now().isoformat()}
                continue

            vid_dur = base_curator.get_video_duration(raw_vid_path)
            if 0 < vid_dur < 6.0 or vid_dur > 180.0:
                processed_map[pid] = {"status": "skipped_duration", "curated_at": datetime.now().isoformat()}
                save_history(history)
                continue

            # Đọc 8 khung hình thực tế của Video Reels trước khi kiểm duyệt & biên tập
            vis_ctx = grok_engine.analyze_media_visual_context(raw_vid_path, raw_text, media_type="video")
            combined_video_text = f"{raw_text}\n\n[DIỄN BIẾN HÌNH ẢNH THỰC TẾ TRONG VIDEO]: {vis_ctx}" if vis_ctx else raw_text

            if not verify_chuyen_cua_mi_viral_appeal(combined_video_text, media_type="video"):
                processed_map[pid] = {"status": "skipped_appeal", "curated_at": datetime.now().isoformat()}
                save_history(history)
                continue

            cand_pillar = classify_women_pillar(combined_video_text, default_pillar=cand_pillar)
            pil_name = PILLAR_META.get(cand_pillar, PILLAR_META["marriage_family"])["name"]

            pkg = generate_chuyen_cua_mi_news_rewrite(combined_video_text, media_type="video", pillar=cand_pillar, media_path=raw_vid_path)
            if not pkg or not pkg.get("hook_text") or not pkg.get("caption"):
                continue
            hook_text = pkg["hook_text"]
            caption = pkg["caption"]
            if grok_engine.is_duplicate_story_content(caption, candidate_hook=hook_text, existing_records=processed_map):
                continue

            if not render_chuyen_cua_mi_reel_video(raw_vid_path, proc_vid_path, hook_text=hook_text):
                continue

            record: Dict[str, Any] = {
                "post_id": pid,
                "page_id": PAGE_ID,
                "page_name": PAGE_NAME,
                "pillar": cand_pillar,
                "pillar_name": pil_name,
                "source_type": "real_news_ssr",
                "source_name": cand.get("source_name", ""),
                "source_url": cand.get("url", ""),
                "media_type": "video",
                "original_text": raw_text,
                "hook_text": hook_text,
                "rewritten_caption": caption,
                "raw_video": str(raw_vid_path),
                "processed_video": str(proc_vid_path),
                "viral_score": cand.get("viral_score", 0),
                "curated_at": datetime.now().isoformat(),
                "status": "pending_approval",
            }

            pub_res = None
            if auto_publish:
                pub_res = publish_media_to_chuyen_cua_mi(
                    proc_vid_path,
                    caption,
                    media_type="video",
                    title=hook_text.replace("\n", " "),
                    pillar=cand_pillar,
                    hook_text=hook_text,
                )
                if pub_res.get("ok"):
                    record["status"] = "published"
                    record["published_at"] = datetime.now().isoformat()
                    record["published_url"] = pub_res.get("url", "")
                    record["published_api_id"] = pub_res.get("api_id", "")

            history.setdefault("processed_posts", {})[pid] = record
            save_history(history)
            return {
                "ok": True,
                "mode": "reel_video",
                "post_id": pid,
                "pillar": cand_pillar,
                "pillar_name": pil_name,
                "source_name": cand.get("source_name", ""),
                "source_url": cand.get("url", ""),
                "media_type": "video",
                "hook_text": hook_text,
                "rewritten_caption": caption,
                "processed_media": str(proc_vid_path),
                "published": pub_res,
            }

        elif target_media_type == "photo" and has_photo:
            if not verify_chuyen_cua_mi_viral_appeal(raw_text, media_type="photo"):
                continue
            fbid = cand["fbids"][0]
            raw_img_path = MEDIA_DIR / f"raw_news_{pid}.jpg"
            proc_img_path = MEDIA_DIR / f"ccm_news_square_{pid}.jpg"
            if not novatv_base.download_photo_lookaside(fbid, raw_img_path):
                continue

            pkg = generate_chuyen_cua_mi_news_rewrite(raw_text, media_type="photo", pillar=cand_pillar, media_path=raw_img_path)
            if not pkg or not pkg.get("hook_text") or not pkg.get("caption"):
                continue
            hook_text = pkg["hook_text"]
            caption = pkg["caption"]
            if grok_engine.is_duplicate_story_content(caption, candidate_hook=hook_text, existing_records=processed_map):
                continue

            if not render_chuyen_cua_mi_square_photo(raw_img_path, proc_img_path, hook_text=hook_text):
                continue

            record = {
                "post_id": pid,
                "page_id": PAGE_ID,
                "page_name": PAGE_NAME,
                "pillar": cand_pillar,
                "pillar_name": pil_name,
                "source_type": "real_news_ssr",
                "source_name": cand.get("source_name", ""),
                "source_url": cand.get("url", ""),
                "media_type": "photo",
                "original_text": raw_text,
                "hook_text": hook_text,
                "rewritten_caption": caption,
                "raw_photo": str(raw_img_path),
                "photos": [str(proc_img_path)],
                "viral_score": cand.get("viral_score", 0),
                "curated_at": datetime.now().isoformat(),
                "status": "pending_approval",
            }

            pub_res = None
            if auto_publish:
                pub_res = publish_media_to_chuyen_cua_mi(
                    proc_img_path,
                    caption,
                    media_type="photo",
                    title=hook_text.replace("\n", " "),
                    pillar=cand_pillar,
                    hook_text=hook_text,
                )
                if pub_res.get("ok"):
                    record["status"] = "published"
                    record["published_at"] = datetime.now().isoformat()
                    record["published_url"] = pub_res.get("url", "")
                    record["published_api_id"] = pub_res.get("api_id", "")

            history.setdefault("processed_posts", {})[pid] = record
            save_history(history)
            return {
                "ok": True,
                "mode": "real_news",
                "post_id": pid,
                "pillar": cand_pillar,
                "pillar_name": pil_name,
                "source_name": cand.get("source_name", ""),
                "source_url": cand.get("url", ""),
                "media_type": "photo",
                "hook_text": hook_text,
                "rewritten_caption": caption,
                "processed_media": str(proc_img_path),
                "published": pub_res,
            }

    if target_media_type == "photo":
        return curate_and_publish_portal_confession_post(target_pillar=target_pillar, auto_publish=auto_publish)

    return {"ok": False, "error": f"Chưa tìm thấy ứng viên {target_media_type} thực tế mới nào khớp tiêu chí."}


PENDING_CCM_EDITS_FILE = DATA_DIR / "pending_ccm_post_edits.json"


def process_pending_ccm_post_edits(max_per_cycle: int = 1) -> int:
    """
    Cập nhật trực tiếp tại chỗ (in-place edit qua POST /{post_id}, tuyệt đối KHÔNG xoá bài)
    các bài đăng Chuyện Của Mị nằm trong hàng đợi sửa lỗi (pending_ccm_post_edits.json).
    Tự động giãn cách an toàn và dừng ngay nếu gặp mã 368 (tạm khoá chỉnh sửa của Meta).
    """
    if not PENDING_CCM_EDITS_FILE.exists():
        return 0
    try:
        queue = json.loads(PENDING_CCM_EDITS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return 0
    if not isinstance(queue, list) or not queue:
        return 0

    import httpx
    _, page_token, _, _ = base_curator.get_target_page_token("chuyen_cua_mi")
    if not page_token:
        return 0

    edited_count = 0
    changed = False
    for item in queue:
        if item.get("status") == "completed":
            continue
        post_api_id = str(item.get("post_api_id") or "").strip()
        caption = str(item.get("caption") or "").strip()
        media_fbid = str(item.get("media_fbid") or "").strip()
        if not post_api_id or not caption:
            continue

        payload = {"access_token": page_token, "message": caption}
        if media_fbid:
            payload["attached_media"] = json.dumps([{"media_fbid": media_fbid}])

        try:
            with httpx.Client(timeout=30, trust_env=False) as client:
                r = client.post(f"https://graph.facebook.com/v21.0/{post_api_id}", data=payload)
                res_j = r.json()
                if r.status_code == 200 and res_j.get("success"):
                    item["status"] = "completed"
                    item["edited_at"] = datetime.now().isoformat()
                    edited_count += 1
                    changed = True
                elif media_fbid and r.status_code == 400 and (res_j.get("error", {}).get("code") != 368):
                    # Fallback nếu bài đơn ảnh chỉ cho phép sửa message tại chỗ
                    r2 = client.post(
                        f"https://graph.facebook.com/v21.0/{post_api_id}",
                        data={"access_token": page_token, "message": caption},
                    )
                    if r2.status_code == 200 and r2.json().get("success"):
                        item["status"] = "completed"
                        item["edited_at"] = datetime.now().isoformat()
                        edited_count += 1
                        changed = True
                elif res_j.get("error", {}).get("code") == 368:
                    item["last_retry_at"] = datetime.now().isoformat()
                    changed = True
                    break
        except Exception:
            break

        if edited_count >= max_per_cycle:
            break

    if changed:
        PENDING_CCM_EDITS_FILE.write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")
    return edited_count


def produce_and_publish_post(
    target_pillar: Optional[str] = None,
    theme_hint: str = "",
    auto_publish: bool = True,
    respect_rate_limit: bool = False,
    mode: str = "auto",
) -> Dict[str, Any]:
    """
    Điều phối thông minh cho Fanpage Chuyện Của Mị:
    - 'reel_video': Săn Video Reels thực tế đang hot + đóng khung dọc 1080x1920.
    - 'real_news': Săn tin bài/ảnh thực tế + câu chuyện tâm sự/gia đình có thật từ báo lớn + đóng khung vuông 1200x1200.
    - 'story_ai': Ưu tiên khai thác câu chuyện tâm sự độc giả có thật từ VnExpress Tâm sự / Dân trí Tình yêu Gia đình, hoặc dựng tình huống đời thực sắc sảo.
    - 'auto': Tự động xoay vòng ưu tiên Video Reels thực tế + Tin/Tâm sự có thật.
    """
    cfg = load_config()
    history = load_history()
    today_stats = get_today_published_stats(history)

    if respect_rate_limit:
        daily_max = int(cfg.get("daily_kpi_max", 12))
        min_interval = int(cfg.get("min_interval_minutes", 75))
        if today_stats["total_today"] >= daily_max:
            return {"ok": False, "error": f"Đã đạt trần KPI ngày ({today_stats['total_today']}/{daily_max} bài)."}
        if today_stats["minutes_since_last"] < min_interval:
            return {
                "ok": False,
                "error": f"Giãn cách tối thiểu {min_interval} phút giữa 2 bài (mới qua {today_stats['minutes_since_last']} phút).",
            }

    selected_mode = mode
    if selected_mode == "auto":
        # Ưu tiên 75% Video Reels 9:16 để bứt phá Reach, Traffic & Tương tác tự nhiên
        cycle_pattern = ["reel_video", "reel_video", "reel_video", "real_news", "reel_video", "portal_news"]
        m_cur = int(history.get("mode_cursor", 0))
        selected_mode = cycle_pattern[m_cur % len(cycle_pattern)]
        v_today = int(today_stats.get("videos_today", 0))
        t_today = int(today_stats.get("total_today", 0))
        if v_today < 5 or (t_today > 0 and (v_today / max(1, t_today)) < 0.70):
            selected_mode = "reel_video"
        history["mode_cursor"] = m_cur + 1
        save_history(history)

    if selected_mode == "reel_video":
        res_v = curate_and_publish_viral_real_post(target_media_type="video", target_pillar=target_pillar, auto_publish=auto_publish)
        if not res_v.get("ok") and target_pillar:
            res_v = curate_and_publish_viral_real_post(target_media_type="video", target_pillar=None, auto_publish=auto_publish)
        if res_v.get("ok") or mode == "reel_video":
            return res_v
        selected_mode = "real_news"

    if selected_mode == "real_news":
        res_n = curate_and_publish_viral_real_post(target_media_type="photo", target_pillar=target_pillar, auto_publish=auto_publish)
        if res_n.get("ok") or mode == "real_news":
            return res_n

    # Ưu tiên tuyệt đối tin bài thật kèm ảnh báo chí thật từ VnExpress, Dân Trí, Dân Việt và các Fanpage lớn
    res_portal = curate_and_publish_portal_confession_post(target_pillar=target_pillar, auto_publish=auto_publish)
    if res_portal.get("ok"):
        return res_portal

    if target_pillar:
        res_any_portal = curate_and_publish_portal_confession_post(target_pillar=None, auto_publish=auto_publish)
        if res_any_portal.get("ok"):
            return res_any_portal
        res_any_page = curate_and_publish_viral_real_post(target_media_type="photo", target_pillar=None, auto_publish=auto_publish)
        if res_any_page.get("ok"):
            return res_any_page

    return {
        "ok": False,
        "error": "Chưa có tin bài/video thực tế mới từ hệ thống báo lớn và Fanpage nguồn (đã khóa hoàn toàn chế độ tự sáng tác bài AI và ảnh minh họa lặp lại).",
    }


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chuyện Của Mị (@chuyencuami.eva) Automated Viral News, Reels & Storytelling Producer")
    parser.add_argument("--stats", action="store_true", help="Xem thống kê KPI 6 trụ cột hôm nay")
    parser.add_argument("--mode", choices=["auto", "reel_video", "real_news", "story_ai"], default="auto", help="Chế độ sản xuất")
    parser.add_argument("--pillar", choices=list(PILLAR_META.keys()), default=None, help="Chọn trụ cột nội dung")
    parser.add_argument("--theme", type=str, default="", help="Chủ đề/tình huống cụ thể")
    parser.add_argument("--publish", action="store_true", help="Xuất bản trực tiếp lên Fanpage Chuyện Của Mị")
    parser.add_argument("--batch", type=int, default=1, help="Số lượng bài sản xuất liên tiếp")
    parser.add_argument("--auto-daemon-cycle", action="store_true", help="Chạy 1 chu kỳ tự động của Daemon 24/7")
    args = parser.parse_args()

    if args.stats:
        print(json.dumps({"ok": True, "stats": get_today_published_stats()}, ensure_ascii=False, indent=2))
    elif args.auto_daemon_cycle:
        res = produce_and_publish_post(
            target_pillar=args.pillar,
            auto_publish=True,
            respect_rate_limit=True,
            mode="auto",
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        results = []
        for i in range(max(1, args.batch)):
            r = produce_and_publish_post(
                target_pillar=args.pillar,
                theme_hint=args.theme if i == 0 else "",
                auto_publish=args.publish,
                respect_rate_limit=False,
                mode=args.mode,
            )
            results.append(r)
            if i < args.batch - 1:
                time.sleep(3)
        if len(results) == 1:
            print(json.dumps(results[0], ensure_ascii=False, indent=2))
        else:
            print(json.dumps({"ok": True, "count": len(results), "results": results}, ensure_ascii=False, indent=2))
