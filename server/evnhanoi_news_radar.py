# -*- coding: utf-8 -*-
"""
Hệ thống Radar Dò Tìm Tin Tức Ngành Điện 24/7 (EVNHANOI 24H News Radar)
Phục vụ Fanpage: EVN Hà Nội - Kênh Tin Tức 24H (Page ID: 163692607629149 - @evnhn.kenhtintuc24h)

Chức năng cốt lõi:
1. Quét tự động 24/7 đa nguồn tin tức chính thống (Google News RSS thời gian thực, Báo chí chính thống, Cổng thông tin Điện lực) theo Ma trận Từ khóa 7 Trụ cột nội dung EVNHANOI + Nhóm Tin Nóng Bất Thường.
2. Tự động phân loại trụ cột (1 trong 7 tuyến nội dung), trích xuất từ khóa khớp và chấm điểm Độ nóng / Tính thời sự (Urgency Score thang 10.0).
3. Ngay khi phát hiện tin nóng/tin nhanh đạt ngưỡng (>= 6.5 điểm), hệ thống tự động:
   - Biên tập bản nháp Caption chuẩn văn phong EVNHANOI - Kênh Tin Tức 24H (khóa chặn 100% ký tự Markdown rác).
   - Thiết kế ấn phẩm Ảnh Tin Tức 24H (1080x1350) gắn bộ nhận diện EVNHANOI (Xanh Navy #002D72 - Đỏ #ED1C24 - Vàng #FFD228 + Ngôi sao 4 cánh EVN).
   - Đẩy vào hàng đợi trình duyệt (Approval Queue) và gửi thông báo trình duyệt kèm ảnh về Telegram Ban biên tập / Lãnh đạo để duyệt đăng ngay lên Page 163692607629149.
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import hashlib
import html
import io
import json
import os
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFont

try:
    from googlenewsdecoder import gnewsdecoder
except ImportError:
    gnewsdecoder = None

_CUR_DIR = Path(__file__).resolve().parent
SERVER_DIR = Path(r"C:/Users/Admin/Desktop/Nova\server") if Path(r"C:/Users/Admin/Desktop/Nova\server").is_dir() else _CUR_DIR
ROOT_DIR = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

EVNHANOI_PAGE_ID = "163692607629149"
EVNHANOI_PAGE_NAME = "EVNHANOI - Kênh Tin Tức 24H"
GRAPH_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

EVNHANOI_PORTAL_BASE = "https://www.evnhanoi.vn"
EVNHANOI_PORTAL_API_BASE = "https://apicskh.evnhanoi.vn/api/PublicNews"
EVNHANOI_PORTAL_CATEGORY_URL = "https://www.evnhanoi.vn/cms/category?k=tin-hoat-dong"

SEEDING_PAGES_FILE = SERVER_DIR / "fb_seeding_pages.json"
RADAR_STATE_FILE = SERVER_DIR / "evnhanoi_news_radar_state.json"
RADAR_QUEUE_FILE = SERVER_DIR / "evnhanoi_news_radar_queue.json"
HISTORY_FILE = SERVER_DIR / "evn_news_curator_history.json"
OUT_DIR = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evnhanoi_radar_24h"
REFS_DIR = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evn_key_visual" / "viet_anh_refs"
GDRIVE_59_DIR = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evn_key_visual" / "viet_anh_gdrive_59" / "optimized"
ASSETS_DIR = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evn_key_visual" / "assets"
BRAND_LOGO_PATH = ASSETS_DIR / "brand_logo.jpg"
HORIZ_LOGO_PATH = ASSETS_DIR / "evnhanoi_logo_horizontal.jpg"
VERT_LOGO_PATH = ASSETS_DIR / "evnhanoi_logo_vertical.jpg"
FONT_DIR = ROOT_DIR / "brains" / "Brain Default" / "skills" / "form-video-tin-tuc-1" / "assets" / "fonts"

# Kho ảnh nền 7 Trụ Cột: Kết hợp 59 ảnh Canon DSLR thật từ anh Việt Anh (EVNHANOI) và bộ ref chuẩn
PILLAR_REF_POOLS: Dict[str, List[str]] = {
    "DAM_BAO_DIEN_THU_DO": [
        "632A3861.jpg", "632A3788.jpg", "632A5253.jpg", "632A5265.jpg",
        "632A7007.jpg", "632A6836.jpg", "632A5291.jpg", "632A6687.jpg",
        "ref_3.jpg", "ref_1.jpg", "ref_7.jpg", "ref_9.jpg"
    ],
    "AN_TOAN_DIEN_DAN_SINH": [
        "632A4757.JPG", "632A4389.jpg", "632A4348.jpg", "632A3015.jpg",
        "632A3429.jpg", "632A3260.jpg", "ref_5.jpg", "ref_4.jpg", "ref_8.jpg", "ref_2.jpg"
    ],
    "HANH_LANG_LUOI_DIEN": [
        "632A6816.jpg", "632A6898.jpg", "632A6974.jpg", "632A5986.JPG",
        "632A6065.JPG", "632A6112.JPG", "ref_1.jpg", "ref_7.jpg", "ref_9.jpg", "ref_6.jpg"
    ],
    "TIET_KIEM_DIEN": [
        "632A3020.jpg", "632A3225.jpg", "632A3293.jpg", "632A3152.jpg",
        "632A5129.jpg", "632A5165.jpg", "ref_4.jpg", "ref_2.jpg", "ref_5.jpg", "ref_8.jpg"
    ],
    "NANG_LUONG_XANH": [
        "632A5925.JPG", "632A5060.jpg", "632A4878.jpg", "632A6503.jpg",
        "632A3632.jpg", "ref_8.jpg", "ref_4.jpg", "ref_2.jpg", "ref_3.jpg", "ref_7.jpg"
    ],
    "UNG_DUNG_SO_EVNHANOI": [
        "632A3716.jpg", "632A6529.jpg", "632A4160.jpg", "632A5890.jpg",
        "632A6111.JPG", "632A5874.jpg", "ref_2.jpg", "ref_6.jpg", "ref_8.jpg", "ref_5.jpg"
    ],
    "VAN_HOA_EVNHANOI": [
        "632A3861.jpg", "632A3788.jpg", "632A4695.JPG", "632A6597.jpg",
        "632A5761.jpg", "632A5564.jpg", "632A5756.jpg", "632A5834.jpg",
        "632A5482.jpg", "632A5570.jpg", "632A3202.jpg", "632A5155.jpg",
        "632A5685.JPG", "632A4999.jpg", "632A5004.jpg", "632A5028.jpg",
        "632A5140.jpg", "632A6548.jpg", "632A6425.jpg", "632A6462.jpg",
        "632A3964.jpg", "632A4025.jpg", "632A4848.jpg", "632A5227.jpg",
        "ref_2.jpg", "ref_3.jpg", "ref_5.jpg", "ref_1.jpg"
    ],
}

# ==============================================================================
# 1. MA TRẬN TỪ KHÓA 7 TRỤ CỘT NỘI DUNG EVNHANOI & NHÓM TIN NÓNG KHẨN CẤP
# ==============================================================================

EVNHANOI_PILLAR_KEYWORD_MATRIX: Dict[str, Dict[str, Any]] = {
    "DAM_BAO_DIEN_THU_DO": {
        "pillar_id": 1,
        "name": "Đảm bảo điện Thủ đô",
        "badge": "ĐẢM BẢO ĐIỆN 24/7",
        "default_ref": "ref_3.jpg",
        "keywords": [
            "đảm bảo điện", "cấp điện an toàn", "cung ứng điện", "vận hành lưới điện",
            "phụ tải điện", "công suất đỉnh", "trạm biến áp 110kv", "trạm biến áp 220kv",
            "đường dây 500kv", "đường dây 220kv", "đường dây 110kv", "đóng điện dự án",
            "hạ ngầm lưới điện", "điện phục vụ sự kiện", "điện mùa nắng nóng", "điều độ hệ thống điện",
            "lưới điện thủ đô", "lưới điện hà nội", "không để thiếu điện", "trực vận hành điện",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #DamBaoDienThuDo #LuoiDienHaNoi #AnNinhNangLuong",
    },
    "AN_TOAN_DIEN_DAN_SINH": {
        "pillar_id": 2,
        "name": "Khuyến cáo sử dụng điện an toàn",
        "badge": "AN TOÀN ĐIỆN",
        "default_ref": "ref_5.jpg",
        "keywords": [
            "an toàn điện", "chập điện", "cháy nổ do điện", "rò điện", "tai nạn điện",
            "aptomat chống giật", "an toàn điện mùa mưa bão", "ngập úng cắt điện",
            "thiết bị điện công suất lớn", "cảnh báo cháy nổ điện", "sử dụng điện mùa hanh khô",
            "bình nóng lạnh", "ổ cắm quá tải", "phòng chống cháy nổ điện", "sự cố chạm chập",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #AnToanDien #PhongChongChayNo #CamNangDienLuc",
    },
    "HANH_LANG_LUOI_DIEN": {
        "pillar_id": 3,
        "name": "Bảo vệ an toàn hành lang lưới điện",
        "badge": "HÀNH LANG LƯỚI ĐIỆN",
        "default_ref": "ref_1.jpg",
        "keywords": [
            "hành lang lưới điện", "hành lang an toàn lưới điện", "vi phạm hành lang lưới điện",
            "thả diều vướng dây điện", "thả diều gần đường dây", "phóng điện cao áp",
            "cây đổ vào đường dây", "vật bay vướng đường dây", "cẩu chạm đường dây",
            "bảo vệ lưới điện cao áp", "khoảng cách an toàn phóng điện", "cơi nới dưới đường dây",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #HanhLangLuoiDien #BaoVeLuoiDien #AnToanCaoAp",
    },
    "TIET_KIEM_DIEN": {
        "pillar_id": 4,
        "name": "Sử dụng điện tiết kiệm, hiệu quả",
        "badge": "TIẾT KIỆM ĐIỆN",
        "default_ref": "ref_4.jpg",
        "keywords": [
            "tiết kiệm điện", "sử dụng điện hiệu quả", "hóa đơn tiền điện", "tiền điện tăng cao",
            "điều chỉnh phụ tải", "dịch chuyển phụ tải", "giờ cao điểm điện", "nhãn năng lượng",
            "giờ trái đất", "công suất tiêu thụ điện", "mẹo tiết kiệm điện", "điều hòa 26 độ",
            "tiết kiệm năng lượng", "sản lượng điện tiêu thụ",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #TietKiemDien #SuDungDienHieuQua #GiaDinhTietKiemDien",
    },
    "NANG_LUONG_XANH": {
        "pillar_id": 5,
        "name": "Năng lượng xanh & Năng lượng tái tạo",
        "badge": "NĂNG LƯỢNG XANH",
        "default_ref": "ref_3.jpg",
        "keywords": [
            "điện mặt trời mái nhà", "điện mặt trời áp mái", "năng lượng tái tạo", "năng lượng xanh",
            "tự sản tự tiêu", "chuyển dịch năng lượng", "trạm sạc xe điện", "lưới điện thông minh",
            "smart grid", "net zero", "giảm phát thải", "năng lượng sạch", "điện gió", "lưu trữ năng lượng",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #NangLuongXanh #DienMatTroiMaiNha #ChuyenDichNangLuong",
    },
    "UNG_DUNG_SO_EVNHANOI": {
        "pillar_id": 6,
        "name": "Hệ sinh thái ứng dụng số EVNHANOI",
        "badge": "ỨNG DỤNG SỐ EVNHANOI",
        "default_ref": "ref_2.jpg",
        "keywords": [
            "app evnhanoi", "ứng dụng evnhanoi", "công tơ điện tử", "công tơ đo xa",
            "dịch vụ điện trực tuyến", "hệ sinh thái số", "hệ sinh thái dịch vụ",
            "chăm sóc khách hàng", "dịch vụ khách hàng", "tổng đài 19001288", "1900 1288",
            "thanh toán tiền điện", "không dùng tiền mặt", "cảnh báo sản lượng điện",
            "chuyển đổi số", "tra cứu chỉ số điện", "dịch vụ công quốc gia", "hợp đồng mua bán điện",
            "ứng dụng ai", "trí tuệ nhân tạo", "zalo evnhanoi",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #AppEVNHANOI #ChuyenDoiSoEVN #CongToDienTu",
    },
    "VAN_HOA_EVNHANOI": {
        "pillar_id": 7,
        "name": "Văn hóa doanh nghiệp EVNHANOI",
        "badge": "VĂN HÓA EVNHANOI",
        "default_ref": "ref_2.jpg",
        "keywords": [
            "thợ điện thủ đô", "người thợ điện", "văn hóa evnhanoi", "văn hóa doanh nghiệp",
            "sửa chữa điện nóng", "đội hotline", "tháng tri ân khách hàng", "tri ân khách hàng",
            "tuần lễ hồng", "hiến máu", "nét đẹp thợ điện", "thắp sáng niềm tin",
            "an sinh xã hội", "công nhân điện lực", "nữ công nhân ngành điện",
        ],
        "hashtags": "#EVNHANOI #KenhTinTuc24H #VanHoaEVNHANOI #ThoDienThuDo #ThapSangNiemTin",
    },
}

# Nhóm từ khóa kích hoạt luồng Khẩn cấp / Bất thường (Breaking / Emergency Boost)
BREAKING_URGENCY_KEYWORDS: List[str] = [
    "khẩn cấp", "cảnh báo khẩn", "sự cố bất thường", "sự cố lưới điện", "mất điện diện rộng", "quá tải đột biến",
    "mưa giông lốc", "lốc xoáy", "bão số", "ngập úng diện rộng", "nắng nóng gay gắt", "nắng nóng kỷ lục",
    "giả mạo nhân viên điện lực", "giả danh điện lực", "lừa đảo tiền điện", "cháy trạm biến áp",
    "chập cháy", "phóng điện", "vừa xảy ra", "thông báo khẩn",
]

# Từ khóa mỏ neo xác nhận liên quan trực tiếp ngành Điện / Hà Nội
ELECTRICITY_ANCHOR_KEYWORDS: List[str] = [
    "evnhanoi", "evn hà nội", "điện lực hà nội", "tổng công ty điện lực tp hà nội",
    "evn", "tập đoàn điện lực", "ngành điện", "lưới điện", "cấp điện", "tiền điện",
    "trạm biến áp", "đường dây", "công tơ điện", "thợ điện", "phụ tải điện",
    "điện mặt trời", "tiết kiệm điện", "an toàn điện", "hành lang lưới điện",
]

HANOI_LOCAL_BOOST_KEYWORDS: List[str] = [
    "hà nội", "thủ đô", "evnhanoi", "điện lực hà nội", "hoàn kiếm", "ba đình", "đống đa",
    "hai bà trưng", "cầu giấy", "thanh xuân", "hoàng mai", "long biên", "tây hồ",
    "hà đông", "nam từ liêm", "bắc từ liêm", "đông anh", "gia lâm", "sóc sơn", "thanh trì",
]

# Nguồn RSS Google News Thời Gian Thực & Báo Chính Thống
RADAR_RSS_SOURCES: List[Dict[str, str]] = [
    {
        "source_id": "gnews_evnhanoi_24h",
        "source_name": "Google News 24H - EVNHANOI & Điện lực Hà Nội",
        "url": "https://news.google.com/rss/search?q=" + urllib.parse.quote(
            '("EVNHANOI" OR "Điện lực Hà Nội" OR "lưới điện Hà Nội" OR "cấp điện Hà Nội") when:7d'
        ) + "&hl=vi&gl=VN&ceid=VN:vi",
    },
    {
        "source_id": "gnews_an_toan_hanh_lang_24h",
        "source_name": "Google News 24H - An toàn điện & Hành lang lưới điện",
        "url": "https://news.google.com/rss/search?q=" + urllib.parse.quote(
            '("an toàn điện" OR "hành lang lưới điện" OR "chập điện" OR "tiết kiệm điện" OR "giả mạo nhân viên điện lực") when:3d'
        ) + "&hl=vi&gl=VN&ceid=VN:vi",
    },
    {
        "source_id": "gnews_nang_luong_chuyen_doi_so_24h",
        "source_name": "Google News 24H - Điện mặt trời & Ứng dụng số EVN",
        "url": "https://news.google.com/rss/search?q=" + urllib.parse.quote(
            '("điện mặt trời mái nhà" OR "công tơ điện tử" OR "phụ tải điện" OR "đảm bảo điện" OR "EVN") when:3d'
        ) + "&hl=vi&gl=VN&ceid=VN:vi",
    },
    {
        "source_id": "gnews_evnhanoi_broad",
        "source_name": "Google News - Chuyên đề EVNHANOI",
        "url": "https://news.google.com/rss/search?q=" + urllib.parse.quote(
            '"EVNHANOI" OR "Tổng công ty Điện lực TP Hà Nội"'
        ) + "&hl=vi&gl=VN&ceid=VN:vi",
    },
    {
        "source_id": "vnexpress_thoi_su",
        "source_name": "VnExpress Thời sự",
        "url": "https://vnexpress.net/rss/thoi-su.rss",
    },
    {
        "source_id": "vnexpress_kinh_doanh",
        "source_name": "VnExpress Kinh doanh",
        "url": "https://vnexpress.net/rss/kinh-doanh.rss",
    },
    {
        "source_id": "tuoitre_thoi_su",
        "source_name": "Báo Tuổi Trẻ Thời sự",
        "url": "https://tuoitre.vn/rss/thoi-su.rss",
    },
    {
        "source_id": "thanhnien_thoi_su",
        "source_name": "Báo Thanh Niên Thời sự",
        "url": "https://thanhnien.vn/rss/thoi-su.rss",
    },
    {
        "source_id": "dantri_xa_hoi",
        "source_name": "Báo Dân Trí Xã hội",
        "url": "https://dantri.com.vn/rss/xa-hoi.rss",
    },
]


def clean_no_markdown(text: str) -> str:
    """Khóa chặn Markdown 3 lớp: xóa sạch *, **, `, — và chuẩn hóa phiên hiệu bắt buộc 'EVNHANOI'."""
    s = str(text or "")
    s = re.sub(r"[*`]+", "", s)
    s = s.replace("—", "-").replace("–", "-")
    # Chuẩn hóa phiên hiệu bắt buộc là EVNHANOI (không viết EVN Hà Nội hay EVN HANOI)
    s = re.sub(
        r"\bEVN\s*[-–]?\s*(?:HÀ\s+NỘI|Hà\s+Nội|hà\s+nội|HANOI|Hanoi|Ha\s+Noi)\b",
        "EVNHANOI",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def _strip_html(raw_html: str) -> str:
    s = html.unescape(str(raw_html or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _is_vietnamese_text(text: str) -> bool:
    """Đảm bảo bản tin là tiếng Việt có dấu (loại bỏ các bản dịch tiếng Anh trùng lặp)."""
    vn_chars = set("àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ")
    low = (text or "").lower()
    return sum(1 for ch in low if ch in vn_chars) >= 3


def get_evnhanoi_page_token() -> str:
    """Lấy Page Access Token của Page EVN Hà Nội - Kênh Tin Tức 24H (163692607629149)."""
    if not SEEDING_PAGES_FILE.is_file():
        return ""
    try:
        data = json.loads(SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
        for p in data.get("pages", []):
            if str(p.get("id") or "").strip() == EVNHANOI_PAGE_ID:
                return str(p.get("token") or "").strip()
    except Exception:
        pass
    return ""


def classify_and_score_article(title: str, summary: str, pub_date_str: str = "") -> Dict[str, Any]:
    """
    Phân tích bài báo theo Ma trận 7 Trụ cột EVNHANOI + Nhóm Tin Nóng Bất Thường:
    - Trả về trụ cột khớp nhất, danh sách từ khóa khớp, mức độ khẩn cấp và điểm Urgency Score (0 - 10.0).
    """
    combined = f"{title} {summary}".lower()

    # Loại bỏ các tin tức thuần địa phương của Tổng công ty miền khác (EVNNPC, EVNSPC, EVNCPC, EVNHCMC) nếu không nhắc tới Hà Nội / EVNHANOI
    other_regional_corps = ["evnnpc", "evnspc", "evncpc", "evnhcmc", "điện lực miền bắc", "điện lực miền nam", "điện lực miền trung", "điện lực tp.hcm"]
    has_hanoi_ref = any(h in combined for h in ["evnhanoi", "evn hà nội", "điện lực hà nội", "thủ đô", "hà nội"])
    if any(rc in combined for rc in other_regional_corps) and not has_hanoi_ref:
        return {"relevant": False, "score": 0.0}

    # Kiểm tra mỏ neo ngành điện
    matched_anchors = [kw for kw in ELECTRICITY_ANCHOR_KEYWORDS if kw in combined]
    if not matched_anchors:
        return {"relevant": False, "score": 0.0}

    pillar_scores: Dict[str, Tuple[int, List[str]]] = {}
    for pillar_key, cfg in EVNHANOI_PILLAR_KEYWORD_MATRIX.items():
        matched_kws = [kw for kw in cfg["keywords"] if kw in combined]
        if matched_kws:
            pillar_scores[pillar_key] = (len(matched_kws), matched_kws)

    # Nếu có mỏ neo EVNHANOI / ngành điện nhưng chưa khớp từ khóa hẹp, mặc định phân về DAM_BAO_DIEN_THU_DO
    if not pillar_scores:
        best_pillar = "DAM_BAO_DIEN_THU_DO"
        matched_pillar_kws = matched_anchors[:3]
    else:
        best_pillar = max(pillar_scores.keys(), key=lambda k: pillar_scores[k][0])
        matched_pillar_kws = pillar_scores[best_pillar][1]

    matched_breaking = [kw for kw in BREAKING_URGENCY_KEYWORDS if kw in combined]
    matched_hanoi = [kw for kw in HANOI_LOCAL_BOOST_KEYWORDS if kw in combined]

    # Tính điểm Urgency Score (thang 10.0)
    score = 4.5
    score += min(2.5, len(matched_pillar_kws) * 0.85)
    if matched_hanoi:
        score += min(1.8, 1.0 + len(matched_hanoi) * 0.3)
    if matched_breaking:
        score += min(2.0, 1.0 + len(matched_breaking) * 0.5)

    # Điểm thưởng độ mới thời gian (nếu bài đăng trong 24h-48h gần nhất)
    freshness_hours = 48.0
    if pub_date_str:
        try:
            dt = parsedate_to_datetime(pub_date_str)
            now_utc = datetime.now(dt.tzinfo)
            freshness_hours = max(0.1, (now_utc - dt).total_seconds() / 3600.0)
            if freshness_hours <= 6:
                score += 1.2
            elif freshness_hours <= 24:
                score += 0.8
            elif freshness_hours > 168:
                score -= 1.5
        except Exception:
            pass

    final_score = round(min(10.0, max(1.0, score)), 1)
    is_breaking_emergency = bool(matched_breaking) and final_score >= 8.0
    priority_level = "KHẨN CẤP (BREAKING 24H)" if is_breaking_emergency else (
        "TIN NHANH ƯU TIÊN" if final_score >= 6.8 else "TIN TỨC THƯỜNG NHẬT"
    )

    pillar_cfg = EVNHANOI_PILLAR_KEYWORD_MATRIX[best_pillar]
    return {
        "relevant": True,
        "pillar_key": best_pillar,
        "pillar_id": pillar_cfg["pillar_id"],
        "pillar_name": pillar_cfg["name"],
        "badge": "CẢNH BÁO KHẨN 24H" if is_breaking_emergency else pillar_cfg["badge"],
        "score": final_score,
        "priority_level": priority_level,
        "is_breaking": is_breaking_emergency,
        "matched_keywords": list(dict.fromkeys(matched_pillar_kws + matched_breaking + matched_hanoi))[:8],
        "freshness_hours": round(freshness_hours, 1),
    }


def fetch_live_radar_candidates(max_per_feed: int = 12) -> List[Dict[str, Any]]:
    """
    Quét đồng thời:
    1. Nguồn Fanpage chính thức EVN HANOI (https://www.facebook.com/Ngoinhaevnhanoi) qua Pure-HTTP SSR (Googlebot/2.1).
    2. Toàn bộ các nguồn RSS báo chí & Google News 24H trong RADAR_RSS_SOURCES.
    """
    state = {"seen_ids": []}
    if RADAR_STATE_FILE.is_file():
        try:
            state = json.loads(RADAR_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = {"seen_ids": []}
    seen_set = set(state.get("seen_ids") or [])

    candidates: List[Dict[str, Any]] = []
    seen_titles_norm = set()

    # 1. Quét trực tiếp Fanpage nguồn EVN HANOI (https://www.facebook.com/Ngoinhaevnhanoi)
    try:
        fb_posts = scan_ngoinha_evnhanoi_fb_page(max_posts=8)
        for fp in fb_posts:
            raw_text = (fp.get("text") or "").strip()
            if not raw_text or len(raw_text) < 30:
                continue
            lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            first_line = re.sub(r"^[^\wÀ-ỹ]+", "", lines[0]).strip() if lines else raw_text[:90]
            if len(first_line) < 18 and len(lines) > 1:
                sec_line = re.sub(r"^[^\wÀ-ỹ]+", "", lines[1]).strip()
                first_line = f"{first_line}: {sec_line}"
            raw_title = first_line[:125]

            # Lọc các đoạn văn nội dung chính trọn vẹn (bỏ dòng footer/CTA của bài gốc để không bị cụt chữ)
            clean_body_paras: List[str] = []
            for ln in lines[1:]:
                low_ln = ln.lower()
                if any(skip in low_ln for skip in ["tải app", "hotline", "website:", "----", "cùng khám phá", "chi tiết tại đây", "#"]):
                    continue
                clean_body_paras.append(ln)
            body_summary = "\n\n".join(clean_body_paras[:3]).strip() or lines[0]

            title_norm = re.sub(r"\W+", "", raw_title.lower())[:65]
            if not title_norm or title_norm in seen_titles_norm:
                continue

            eval_res = classify_and_score_article(raw_title, f"{raw_text} EVNHANOI Hà Nội", "")
            if not eval_res.get("relevant"):
                continue

            # Cộng điểm ưu tiên nguồn Fanpage chính thức EVNHANOI (+1.2 điểm)
            boosted_score = round(min(10.0, eval_res["score"] + 1.2), 1)
            eval_res["score"] = boosted_score
            if boosted_score >= 6.8 and not eval_res.get("is_breaking"):
                eval_res["priority_level"] = "TIN NHANH ƯU TIÊN (NGUỒN EVNHANOI)"

            ctime = fp.get("creation_time")
            if ctime:
                fresh_h = max(0.1, (time.time() - float(ctime)) / 3600.0)
                eval_res["freshness_hours"] = round(fresh_h, 1)

            item_hash = hashlib.md5(f"fb_ngoinha_{fp.get('post_id') or title_norm}".encode("utf-8")).hexdigest()[:12]
            seen_titles_norm.add(title_norm)

            candidates.append({
                "radar_id": f"evnhn_{item_hash}",
                "title": raw_title,
                "summary": body_summary,
                "full_source_text": raw_text,
                "url": fp.get("url") or "https://www.facebook.com/Ngoinhaevnhanoi",
                "source_press": "Fanpage EVNHANOI (@Ngoinhaevnhanoi)",
                "source_fbids": fp.get("fbids") or [],
                "source_video_urls": fp.get("video_urls") or [],
                "pub_date": datetime.fromtimestamp(ctime).isoformat() if ctime else "",
                "already_processed": item_hash in seen_set,
                **eval_res,
            })
    except Exception:
        pass

    # 2. Quét trực tiếp Cổng thông tin điện tử EVNHANOI (https://www.evnhanoi.vn/cms/category?k=tin-hoat-dong)
    try:
        portal_items = scan_evnhanoi_portal_news(category_key="tin-hoat-dong", max_items=10)
        for pi in portal_items:
            raw_title = pi["title"]
            raw_summary = pi["summary"]
            title_norm = re.sub(r"\W+", "", raw_title.lower())[:65]
            if not title_norm or title_norm in seen_titles_norm:
                continue

            eval_res = classify_and_score_article(raw_title, f"{raw_summary} EVNHANOI Hà Nội", pi.get("pub_date", ""))
            if not eval_res.get("relevant"):
                # Tin trên cổng EVNHANOI luôn là tin ngành điện Thủ đô
                eval_res = classify_and_score_article(f"EVNHANOI {raw_title}", f"{raw_summary} EVNHANOI Hà Nội", pi.get("pub_date", ""))

            # Cộng điểm ưu tiên nguồn Cổng thông tin chính thức EVNHANOI (+1.2 điểm)
            boosted_score = round(min(10.0, eval_res.get("score", 5.0) + 1.2), 1)
            eval_res["score"] = boosted_score
            if boosted_score >= 6.8 and not eval_res.get("is_breaking"):
                eval_res["priority_level"] = "TIN NHANH ƯU TIÊN (CỔNG EVNHANOI)"

            # Tính độ mới theo giờ
            pub_date_str = pi.get("pub_date", "")
            freshness_h = 24.0
            if pub_date_str:
                try:
                    dt = datetime.fromisoformat(pub_date_str.replace("Z", "+00:00"))
                    now_dt = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
                    freshness_h = max(0.1, (now_dt - dt).total_seconds() / 3600.0)
                except Exception:
                    pass
            eval_res["freshness_hours"] = round(freshness_h, 1)

            item_hash = hashlib.md5(f"portal_{pi.get('portal_id') or pi['news_key']}".encode("utf-8")).hexdigest()[:12]
            seen_titles_norm.add(title_norm)

            candidates.append({
                "radar_id": f"evnhn_{item_hash}",
                "title": raw_title,
                "summary": raw_summary[:450],
                "full_source_text": f"{raw_title}\n\n{raw_summary}",
                "url": pi["url"],
                "source_press": "Cổng Thông Tin EVNHANOI (evnhanoi.vn)",
                "portal_thumb_url": pi.get("portal_thumb_url") or "",
                "author": pi.get("author") or "EVNHANOI",
                "pub_date": pub_date_str,
                "already_processed": item_hash in seen_set,
                **eval_res,
            })
    except Exception:
        pass

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }

    with httpx.Client(timeout=12, follow_redirects=True, headers=headers, trust_env=False) as client:
        for feed in RADAR_RSS_SOURCES:
            try:
                resp = client.get(feed["url"])
                if resp.status_code != 200:
                    continue
                root = ET.fromstring(resp.text)
                items = root.findall(".//item")[:max_per_feed]
                for item in items:
                    raw_title = _strip_html(item.findtext("title") or "")
                    # Làm sạch hậu tố tên báo của Google News (vd: "Tiêu đề - Báo Công Thương")
                    source_press = feed["source_name"]
                    if " - " in raw_title and feed["source_id"].startswith("gnews_"):
                        parts = raw_title.rsplit(" - ", 1)
                        if len(parts[1]) < 45:
                            raw_title, source_press = parts[0].strip(), parts[1].strip()

                    link = (item.findtext("link") or "").strip()
                    desc = _strip_html(item.findtext("description") or "")
                    if source_press and desc.endswith(source_press):
                        desc = desc[: -len(source_press)].strip(" -–|")
                    pub_date = (item.findtext("pubDate") or "").strip()

                    if not raw_title or len(raw_title) < 20 or not _is_vietnamese_text(raw_title):
                        continue
                    title_norm = re.sub(r"\W+", "", raw_title.lower())[:65]
                    if title_norm in seen_titles_norm:
                        continue

                    eval_res = classify_and_score_article(raw_title, desc, pub_date)
                    if not eval_res.get("relevant"):
                        continue

                    item_hash = hashlib.md5(f"{title_norm}".encode("utf-8")).hexdigest()[:12]
                    seen_titles_norm.add(title_norm)

                    candidates.append({
                        "radar_id": f"evnhn_{item_hash}",
                        "title": raw_title,
                        "summary": desc[:400],
                        "url": link,
                        "source_press": source_press,
                        "pub_date": pub_date,
                        "already_processed": item_hash in seen_set,
                        **eval_res,
                    })
            except Exception:
                continue

    candidates.sort(key=lambda x: (x["is_breaking"], x["score"], -x["freshness_hours"]), reverse=True)
    return candidates


NGOINHA_EVNHANOI_URL = "https://www.facebook.com/Ngoinhaevnhanoi"
GOOGLEBOT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
}


def _extract_fb_messages_recursive(obj: Any, results: Optional[List[str]] = None) -> List[str]:
    if results is None:
        results = []
    if isinstance(obj, dict):
        msg = obj.get("message")
        if isinstance(msg, dict) and isinstance(msg.get("text"), str):
            txt = msg["text"].strip()
            if txt and txt not in results:
                results.append(txt)
        for v in obj.values():
            _extract_fb_messages_recursive(v, results)
    elif isinstance(obj, list):
        for it in obj:
            _extract_fb_messages_recursive(it, results)
    return results


def _find_fb_timeline_edges(obj: Any, edges: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    if edges is None:
        edges = []
    if isinstance(obj, dict):
        tl = obj.get("timeline_list_feed_units")
        if isinstance(tl, dict) and isinstance(tl.get("edges"), list):
            edges.extend(tl["edges"])
        for v in obj.values():
            _find_fb_timeline_edges(v, edges)
    elif isinstance(obj, list):
        for it in obj:
            _find_fb_timeline_edges(it, edges)
    return edges


def scan_ngoinha_evnhanoi_fb_page(max_posts: int = 8) -> List[Dict[str, Any]]:
    """
    Quét trực tiếp các bài viết mới nhất từ Fanpage EVN HANOI (https://www.facebook.com/Ngoinhaevnhanoi)
    bằng kiến trúc Pure-HTTP SSR (Googlebot/2.1, 0% Playwright).
    """
    edges: List[Dict[str, Any]] = []
    with httpx.Client(timeout=20, follow_redirects=True, headers=GOOGLEBOT_HEADERS, trust_env=False) as client:
        r = client.get(NGOINHA_EVNHANOI_URL)
        if r.status_code != 200:
            return []
        scripts = re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', r.text, re.DOTALL)
        for s in scripts:
            if '"timeline_list_feed_units"' in s:
                try:
                    data = json.loads(s)
                    _find_fb_timeline_edges(data, edges)
                except Exception:
                    pass

    posts: List[Dict[str, Any]] = []
    seen_pids: set[str] = set()
    for edge in edges:
        node = edge.get("node") or {}
        pid = str(node.get("post_id") or "").strip()
        if not pid or pid in seen_pids:
            continue
        seen_pids.add(pid)
        dump = json.dumps(node, ensure_ascii=False)
        ctime = node.get("creation_time")
        if not ctime:
            m_ct = re.search(r'"creation_time":\s*(\d+)', dump)
            if m_ct:
                ctime = int(m_ct.group(1))
        msgs = _extract_fb_messages_recursive(node)
        main_text = "\n\n".join(msgs).strip()
        fbids = list(dict.fromkeys(
            re.findall(r"fbid=(\d+)", dump)
            + re.findall(r'"__typename":\s*"Photo",\s*"__isMedia":\s*"Photo",\s*"id":\s*"(\d+)"', dump)
        ))
        video_urls = list(dict.fromkeys(
            re.findall(r"https://www\.facebook\.com/[^\"\s]+/videos/\d+/?", dump)
            + re.findall(r"https://www\.facebook\.com/reel/\d+/?", dump)
        ))
        perm_m = re.search(r'"permalink_url":\s*"(https://www\.facebook\.com/[^"]+)"', dump) or re.search(
            r'"wwwURL":\s*"(https://www\.facebook\.com/[^"]+)"', dump
        )
        permalink = perm_m.group(1) if perm_m else f"{NGOINHA_EVNHANOI_URL}/posts/{pid}"
        posts.append({
            "post_id": pid,
            "url": permalink,
            "creation_time": ctime,
            "text": main_text,
            "fbids": fbids,
            "video_urls": video_urls,
        })
    return posts[:max_posts]


def scan_evnhanoi_portal_news(category_key: str = "tin-hoat-dong", max_items: int = 10) -> List[Dict[str, Any]]:
    """
    Quét trực tiếp các bài viết mới nhất từ Cổng thông tin điện tử EVNHANOI
    (https://www.evnhanoi.vn/cms/category?k=tin-hoat-dong) qua REST API nội bộ apicskh.evnhanoi.vn.
    """
    api_url = f"{EVNHANOI_PORTAL_API_BASE}/GetNewsByCategoryKey?key={category_key}&pageIndex=1&pageSize={max_items}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
    }
    articles: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=15, follow_redirects=True, headers=headers, verify=False, trust_env=False) as client:
            resp = client.get(api_url)
            if resp.status_code != 200:
                return []
            data = resp.json()
            items = data.get("newsList") or []
            for it in items:
                title = clean_no_markdown(it.get("newsTitle") or "")
                summary = clean_no_markdown(it.get("newsSummary") or "")
                news_key = str(it.get("newsKey") or "").strip()
                if not title or not news_key:
                    continue
                pub_date = it.get("newsPublishedDate") or it.get("createdDate") or ""
                thumb_url = it.get("newsPictureThumbnailUrl") or it.get("newsPictureLargeThumbnailUrl") or ""
                article_url = f"{EVNHANOI_PORTAL_BASE}/cms/detail?k={news_key}"
                author = it.get("newsAuthor") or "EVNHANOI"

                articles.append({
                    "portal_id": it.get("id"),
                    "title": title,
                    "summary": summary,
                    "news_key": news_key,
                    "url": article_url,
                    "portal_thumb_url": thumb_url,
                    "pub_date": pub_date,
                    "author": author,
                    "category_key": category_key,
                })
    except Exception:
        pass
    return articles


def download_portal_photo(img_url: str, radar_id: str) -> Optional[Path]:
    """Tải ảnh gốc độ phân giải cao từ Cổng thông tin chính thức EVNHANOI (evnhanoi.vn / apicskh.evnhanoi.vn)."""
    if not img_url:
        return None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = OUT_DIR / f"src_portal_{radar_id}.jpg"
    if out_file.exists() and out_file.stat().st_size > 10000:
        return out_file
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        }
        with httpx.Client(timeout=15, follow_redirects=True, headers=headers, verify=False, trust_env=False) as client:
            r = client.get(img_url)
            if r.status_code == 200 and len(r.content) > 10000:
                out_file.write_bytes(r.content)
                return out_file
    except Exception:
        pass
    return None


def download_fb_lookaside_photo(fbid: str, radar_id: str) -> Optional[Path]:
    """Tải ảnh gốc độ phân giải cao từ bài viết của Fanpage EVN HANOI (@Ngoinhaevnhanoi) qua Lookaside Media."""
    if not fbid:
        return None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = OUT_DIR / f"src_fb_{radar_id}_{fbid}.jpg"
    if out_file.exists() and out_file.stat().st_size > 10000:
        return out_file
    url = f"https://lookaside.fbsbx.com/lookaside/crawler/media/?media_id={fbid}"
    try:
        with httpx.Client(timeout=15, follow_redirects=True, headers=GOOGLEBOT_HEADERS, trust_env=False) as client:
            r = client.get(url)
            if r.status_code == 200 and len(r.content) > 10000:
                out_file.write_bytes(r.content)
                return out_file
    except Exception:
        pass
    return None


def get_recently_used_refs(limit: int = 10) -> List[str]:
    """Lấy danh sách các ảnh nền đã được sử dụng gần đây nhất để chống trùng lặp visual."""
    used: List[str] = []
    if HISTORY_FILE.is_file():
        try:
            hist = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            for h in reversed(hist[-limit:]):
                ref = h.get("ref_used") or ""
                card = h.get("card_path") or ""
                if ref:
                    used.append(ref)
                elif card:
                    for i in range(1, 10):
                        if f"ref_{i}.jpg" in card:
                            used.append(f"ref_{i}.jpg")
        except Exception:
            pass
    return used


def extract_press_article_image(url: str, radar_id: str) -> Optional[Path]:
    """
    Tự động giải mã link Google News RSS và bóc tách ảnh đại diện gốc (og:image) của bài báo chính thống.
    Đảm bảo ảnh ấn phẩm luôn bám sát 100% nội dung thực tế của bài báo và không bị trùng lặp.
    """
    if not url or "facebook.com" in url:
        return None

    target_url = url
    if "news.google.com" in url and gnewsdecoder is not None:
        try:
            res = gnewsdecoder(url)
            if res.get("success") or res.get("status"):
                target_url = res.get("decoded_url") or url
        except Exception:
            pass

    if not target_url or "facebook.com" in target_url:
        return None

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }
    try:
        with httpx.Client(timeout=12, follow_redirects=True, headers=headers, trust_env=False) as client:
            r = client.get(target_url)
            if r.status_code != 200:
                return None
            m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', r.text, re.I)
            if not m:
                m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', r.text, re.I)
            if not m:
                m = re.search(r'<meta[^>]+name=["\'](?:twitter:image|thumbnail)["\'][^>]+content=["\']([^"\']+)["\']', r.text, re.I)
            if not m:
                return None
            img_url = m.group(1).strip()
            if not img_url.startswith("http"):
                return None
            # Bỏ qua các ảnh icon hoặc placeholder mặc định của Google News
            if "googleusercontent.com" in img_url and ("=s0-w300" in img_url or "=s0" in img_url):
                return None

            img_resp = client.get(img_url)
            if img_resp.status_code == 200 and len(img_resp.content) > 15000:
                im = Image.open(io.BytesIO(img_resp.content))
                w, h = im.size
                if w >= 400 and h >= 250:
                    OUT_DIR.mkdir(parents=True, exist_ok=True)
                    out_path = OUT_DIR / f"src_press_{radar_id}.jpg"
                    im.convert("RGB").save(out_path, format="JPEG", quality=92)
                    return out_path
    except Exception:
        pass
    return None


def select_dynamic_evn_radar_image(item: Dict[str, Any]) -> Tuple[Optional[Path], bool, str]:
    """
    Tự động chọn ảnh nền thông minh và chống trùng lặp tuyệt đối cho ấn phẩm EVNHANOI 24H:
    1. Ưu tiên 1: Ảnh Lookaside từ bài viết Fanpage EVNHANOI (@Ngoinhaevnhanoi) nếu có source_fbids.
    2. Ưu tiên 2: Ảnh gốc của bài báo (og:image) trích xuất từ link báo chí / Google News.
    3. Ưu tiên 3: Kho ảnh mẫu chuẩn (viet_anh_refs ref_1..ref_9) với cơ chế Xoay tua thông minh (Anti-duplicate Pool):
       - Kiểm tra lịch sử các bài gần nhất đã xuất bản.
       - Loại trừ toàn bộ ảnh nền đã dùng gần đây.
       - Xoay tua theo danh mục ưu tiên của từng trụ cột.
    """
    radar_id = item.get("radar_id", "fb")
    pillar_key = item.get("pillar_key", "DAM_BAO_DIEN_THU_DO")
    src_fbids = item.get("source_fbids") or []
    portal_thumb = item.get("portal_thumb_url")

    # 1. Ưu tiên 1: Ảnh gốc chính thức từ Cổng thông tin EVNHANOI (evnhanoi.vn)
    if portal_thumb:
        dl_portal = download_portal_photo(portal_thumb, str(radar_id))
        if dl_portal and dl_portal.exists():
            return dl_portal, False, dl_portal.name

    # 2. Ưu tiên 2: Ảnh Lookaside từ Facebook chính thức
    if src_fbids:
        dl_img = download_fb_lookaside_photo(str(src_fbids[0]), str(radar_id))
        if dl_img and dl_img.exists():
            return dl_img, True, dl_img.name

    # 3. Ưu tiên 3: Ảnh gốc bài báo trích xuất từ link báo chí
    press_img = extract_press_article_image(item.get("url", ""), radar_id)
    if press_img and press_img.exists():
        return press_img, False, press_img.name

    # 3. Ưu tiên 3: Kho ảnh mẫu với cơ chế CHỐNG TRÙNG THÔNG MINH
    recent_refs = get_recently_used_refs(limit=8)
    pool = PILLAR_REF_POOLS.get(
        pillar_key,
        ["ref_1.jpg", "ref_2.jpg", "ref_3.jpg", "ref_4.jpg", "ref_5.jpg", "ref_6.jpg", "ref_7.jpg", "ref_8.jpg", "ref_9.jpg"],
    )

    # Chọn ảnh trong pool mà chưa xuất hiện gần đây
    avail = [r for r in pool if r not in recent_refs]
    if not avail:
        all_refs = [f"ref_{i}.jpg" for i in range(1, 10)]
        avail = [r for r in all_refs if r not in recent_refs]
    if not avail:
        avail = pool

    chosen_name = avail[0]
    chosen_path = GDRIVE_59_DIR / chosen_name if GDRIVE_59_DIR.exists() and (GDRIVE_59_DIR / chosen_name).exists() else (REFS_DIR / chosen_name)
    if not chosen_path.exists():
        all_canon = sorted(list(GDRIVE_59_DIR.glob("*.jpg")) + list(GDRIVE_59_DIR.glob("*.JPG"))) if GDRIVE_59_DIR.exists() else []
        if all_canon:
            chosen_path = all_canon[0]
            chosen_name = chosen_path.name
        else:
            all_existing = sorted(REFS_DIR.glob("*.jpg"))
            chosen_path = all_existing[0] if all_existing else None
            chosen_name = chosen_path.name if chosen_path else ""

    return chosen_path, False, chosen_name


# ==============================================================================
# 2. BỘ THIẾT KẾ ẤN PHẨM TIN NÓNG EVNHANOI 24H (1080x1350) & BIÊN TẬP CAPTION
# ==============================================================================

def _get_font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    fp = FONT_DIR / f"be-vietnam-pro-{weight}.ttf"
    if fp.exists():
        return ImageFont.truetype(str(fp), size)
    return ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", size)


VN_COMPOUND_PAIRS = [
    # Ngành điện & kỹ thuật
    "HỆ SINH THÁI", "CHĂM SÓC", "KHÁCH HÀNG", "DỊCH VỤ", "TOÀN DIỆN",
    "THỦ ĐÔ", "HÀ NỘI", "ĐẢM BẢO", "CUNG CẤP", "CUNG ỨNG", "LƯỚI ĐIỆN",
    "AN TOÀN", "TIẾT KIỆM", "HIỆU QUẢ", "NĂNG LƯỢNG", "TÁI TẠO",
    "MẶT TRỜI", "MÁI NHÀ", "ỨNG DỤNG", "CHUYỂN ĐỔI SỐ", "TRỰC TUYẾN",
    "CÔNG TƠ", "ĐIỆN TỬ", "VẬN HÀNH", "HÀNH LANG", "CAO ÁP", "TRUNG ÁP",
    "HẠ ÁP", "THỢ ĐIỆN", "DOANH NGHIỆP", "VĂN HÓA", "BỒI DƯỠNG", "NGHIỆP VỤ",
    "THANH TRA", "KIỂM TRA", "NỘI BỘ", "PHỐI HỢP", "ĐỒNG BỘ", "ĐẦU TƯ",
    "CẢNH BÁO", "KHẨN CẤP", "SỰ CỐ", "MƯA BÃO", "NẮNG NÓNG",
    "CÔNG NGHỆ", "ĐỒNG HÀNH", "NGƯỜI THỢ ĐIỆN", "ĐƯỜNG DÂY", "TUẦN TRA",
    "SÁNG TẠO", "TIÊN PHONG", "ĐỔI MỚI", "THỰC HIỆN", "QUY TRÌNH", "QUEN THUỘC",
    "TRẠM BIẾN ÁP", "PHÓNG ĐIỆN", "CHẬP CHÁY", "TRUYỀN TẢI", "ĐƯỜNG DÂY TRUYỀN TẢI",
    "CÔNG TRÌNH ĐIỆN LỰC", "CÔNG TRÌNH", "ĐIỆN LỰC", "CÔNG SUẤT ĐỈNH", "PHỤ TẢI",
    # Hành lang & an toàn dân sinh
    "THẢ DIỀU", "VẬT BAY", "BẮN PHÁO GIẤY", "PHÁO GIẤY", "TRÁNG KIM LOẠI", "CƠI NỚI", 
    "NHÀ Ở", "BIỂN QUẢNG CÁO", "GIÀN GIÁO KIM LOẠI", "GIÀN GIÁO", "KHOẢNG CÁCH AN TOÀN", 
    "KHOẢNG CÁCH", "PHÁT QUANG", "TỈA CÀNH CÂY", "TỈA CÀNH", "MÙA MƯA BÃO", 
    "CÂY ĐỔ", "HIỆN TƯỢNG BẤT THƯỜNG", "HIỆN TƯỢNG", "BẤT THƯỜNG", 
    "VI PHẠM", "TỔNG ĐÀI", "CƠ QUAN CHỨC NĂNG", "CHỨC NĂNG", 
    "THÔNG BÁO", "LIỀN KỀ", "ĐỊNH KỲ", "TỐI THIỂU", "QUY ĐỊNH",
    "GẦN ĐƯỜNG DÂY",
    # Văn hóa & doanh nghiệp
    "KỶ LUẬT", "NGHIÊM TÚC", "CHÍNH MÌNH", "TRÁCH NHIỆM", "SỬA CHỮA", 
    "CHÚNG TA", "MỖI NGƯỜI", "KHÔNG CHỈ", "MÀ CÒN", "LÀM TỐT", "LÀM ĐÚNG",
    "KHI CHƯA", "TĂNG CƯỜNG", "CHỦ ĐỘNG", "KỊP THỜI", "PHÁT HIỆN", "TUYỆT ĐỐI", 
    "CHUYÊN NGHIỆP", "TẬN TÂM"
]

DANGLING_CONJUNCTIONS = ["và", "hoặc", "của", "cho", "ở", "với", "để", "là", "trong", "khi", "do", "tại", "theo", "nhằm", "mà", "gần"]


def bind_vietnamese_compounds(text: str) -> str:
    """Khóa chặt từ ghép và liên từ tiếng Việt bằng NBSP để không bao giờ bị bẻ đôi giữa 2 dòng."""
    s = text.strip()
    for comp in sorted(VN_COMPOUND_PAIRS, key=len, reverse=True):
        pattern = rf"(?i)\b{re.escape(comp)}\b"
        def repl(m):
            return m.group(0).replace(" ", "\u00a0")
        s = re.sub(pattern, repl, s)
    for conj in DANGLING_CONJUNCTIONS:
        pattern = rf"(?i)\b({re.escape(conj)})\s+([a-zA-ZÀ-ỹ0-9\u00a0]+)"
        def repl_c(m):
            return f"{m.group(1)}\u00a0{m.group(2)}"
        s = re.sub(pattern, repl_c, s)
    return s


def wrap_vietnamese_balanced(
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
    draw: ImageDraw.ImageDraw,
    min_words_last: int = 4
) -> List[str]:
    """
    Tự động phân dòng cân đối, chống rơi chữ mồ côi (widows/orphans) chuẩn Typography Agency.
    Khóa 100% từ ghép và liên từ, không bao giờ để lại 1-2 từ côi cút ở dòng cuối.
    """
    if "\n" in text:
        final_lines: List[str] = []
        for raw_p in text.split("\n"):
            p = raw_p.strip()
            if p:
                final_lines.extend(wrap_vietnamese_balanced(p, font, max_w, draw, min_words_last))
        return final_lines

    bound = bind_vietnamese_compounds(text)
    tokens = [t for t in bound.split(" ") if t]
    if not tokens:
        return []

    lines_tokens: List[List[str]] = []
    curr: List[str] = []
    for tok in tokens:
        test_line = " ".join(curr + [tok]).replace("\u00a0", " ")
        bb = draw.textbbox((0, 0), test_line, font=font)
        if (bb[2] - bb[0]) <= max_w or not curr:
            curr.append(tok)
        else:
            lines_tokens.append(curr)
            curr = [tok]
    if curr:
        lines_tokens.append(curr)

    # Cân bằng dòng: Nếu dòng cuối có < min_words_last từ hoặc chiều rộng < 40% dòng trước, mượn từ dòng trên xuống
    if len(lines_tokens) > 1:
        while len(lines_tokens) > 1:
            last_line_str = " ".join(lines_tokens[-1]).replace("\u00a0", " ")
            prev_line_str = " ".join(lines_tokens[-2]).replace("\u00a0", " ")
            w_last = draw.textbbox((0, 0), last_line_str, font=font)[2]
            w_prev = draw.textbbox((0, 0), prev_line_str, font=font)[2]
            last_words = len(last_line_str.split())
            prev_words = len(prev_line_str.split())

            if (last_words < min_words_last or w_last < max_w * 0.40) and prev_words >= 4:
                shifted = lines_tokens[-2].pop()
                lines_tokens[-1].insert(0, shifted)
                test_w = draw.textbbox((0, 0), " ".join(lines_tokens[-1]).replace("\u00a0", " "), font=font)[2]
                if test_w > max_w:
                    # Hoàn tác nếu dòng dưới bị tràn chiều rộng
                    lines_tokens[-1].pop(0)
                    lines_tokens[-2].append(shifted)
                    break
            else:
                break

    return [" ".join(lt).replace("\u00a0", " ") for lt in lines_tokens]


def _lock_compounds(text: str) -> List[str]:
    """Gom các từ ghép tiếng Việt bằng ký tự nối tạm '\u00a0' để không bao giờ bị ngắt đôi giữa 2 dòng."""
    bound = bind_vietnamese_compounds(text)
    return bound.split(" ")


def _split_headline_into_two_parts(raw_title: str) -> Tuple[str, str]:
    """Ưu tiên tách tiêu đề thành Phần 1 (Trắng) và Phần 2 (Vàng) tại dấu gạch ngang, dấu phẩy, dấu hai chấm hoặc cụm từ ghép trọn vẹn."""
    clean_t = clean_no_markdown(raw_title).upper()
    if " - " in clean_t:
        p1, p2 = clean_t.split(" - ", 1)
        if len(p1.strip()) >= 10 and len(p2.strip()) >= 10:
            return p1.strip(" -"), p2.strip(" -")
    if "," in clean_t:
        p1, p2 = clean_t.split(",", 1)
        if len(p1.strip()) >= 14 and len(p2.strip()) >= 12:
            return p1.strip(" -") + ",", p2.strip(" -")
    if ":" in clean_t:
        p1, p2 = clean_t.split(":", 1)
        if len(p1.strip()) >= 10 and len(p2.strip()) >= 12:
            return p1.strip(" -"), p2.strip(" -")

    tokens = _lock_compounds(clean_t)
    mid = max(2, len(tokens) // 2)
    p1 = " ".join(tokens[:mid]).replace("\u00a0", " ").strip(" -")
    p2 = " ".join(tokens[mid:]).replace("\u00a0", " ").strip(" -")
    return p1.strip(), p2.strip()


def _split_balanced_two_lines(text: str, font: ImageFont.FreeTypeFont, max_w: int, draw: ImageDraw.ImageDraw) -> List[str]:
    tokens = _lock_compounds(text)
    if not tokens:
        return []
    plain_full = " ".join(tokens).replace("\u00a0", " ")
    if draw.textbbox((0, 0), plain_full, font=font)[2] <= max_w:
        return [plain_full]
    best_pair = None
    best_diff = 10**9
    for i in range(1, len(tokens)):
        l1 = " ".join(tokens[:i]).replace("\u00a0", " ")
        l2 = " ".join(tokens[i:]).replace("\u00a0", " ")
        w1 = draw.textbbox((0, 0), l1, font=font)[2]
        w2 = draw.textbbox((0, 0), l2, font=font)[2]
        if w1 <= max_w and w2 <= max_w:
            d = abs(w1 - w2)
            if d < best_diff:
                best_diff = d
                best_pair = [l1, l2]
    if best_pair:
        return best_pair
    # Fallback word-by-word
    words = plain_full.split()
    lines: List[str] = []
    curr: List[str] = []
    for w in words:
        t = " ".join(curr + [w])
        if draw.textbbox((0, 0), t, font=font)[2] <= max_w or not curr:
            curr.append(w)
        else:
            lines.append(" ".join(curr))
            curr = [w]
    if curr:
        lines.append(" ".join(curr))
    return lines[:2]


def _split_text_to_fit_width(text: str, font: ImageFont.FreeTypeFont, max_w: int, draw: ImageDraw.ImageDraw) -> List[str]:
    """Tách văn bản thành nhiều dòng vừa vặn với chiều rộng tối đa max_w."""
    words = text.split()
    lines: List[str] = []
    curr: List[str] = []
    for w in words:
        test_line = " ".join(curr + [w])
        bb = draw.textbbox((0, 0), test_line, font=font)
        if (bb[2] - bb[0]) <= max_w:
            curr.append(w)
        else:
            if curr:
                lines.append(" ".join(curr))
                curr = [w]
            else:
                lines.append(w)
                curr = []
    if curr:
        lines.append(" ".join(curr))
    return lines


# ==============================================================================
# TEMPLATES THIẾT KẾ CHUẨN 100% THEO PAGE MẪU (https://www.facebook.com/Ngoinhaevnhanoi)
# Tỷ lệ: VUÔNG 1:1 (1200x1200) - Chấm dứt hoàn toàn tình trạng cắt xén hình ảnh
# ==============================================================================

def create_evnhanoi_vector_logo(target_height: int = 60) -> Image.Image:
    """Tạo logo EVNHANOI chuẩn transparent không khung cho nền tối (chuẩn photo_9645)"""
    if not HORIZ_LOGO_PATH.exists():
        return Image.new("RGBA", (100, target_height), (0, 0, 0, 0))
    try:
        logo_orig = Image.open(HORIZ_LOGO_PATH).convert('RGB')
        emblem = logo_orig.crop((40, 20, 340, 320))
        emw, emh = emblem.size

        earr = np.array(emblem)
        cy, cx = emh // 2, emw // 2
        r = int(min(emw, emh) * 0.46)
        y_idx, x_idx = np.ogrid[:emh, :emw]
        dist = np.sqrt((x_idx - cx)**2 + (y_idx - cy)**2)

        em_arr = np.zeros((emh, emw, 4), dtype=np.uint8)
        for c in range(3):
            em_arr[:, :, c] = earr[:, :, c]
        em_arr[:, :, 3] = np.where(dist <= r, 255, 0)
        emblem_clean = Image.fromarray(em_arr, 'RGBA')

        em_ratio = target_height / float(emh)
        target_em_w = int(emw * em_ratio)
        em_res = emblem_clean.resize((target_em_w, target_height), Image.Resampling.LANCZOS)

        f_size = int(target_height * 0.70)
        f_evn = _get_font(900, f_size)
        f_hanoi = _get_font(900, f_size)

        dummy_c = Image.new('RGBA', (10, 10))
        d_dum = ImageDraw.Draw(dummy_c)
        bb_hn = d_dum.textbbox((0, 0), "HANOI", font=f_hanoi)
        raw_hn_w = bb_hn[2] - bb_hn[0]
        hn_h = target_height + 20
        pad_x = 30
        hn_w = raw_hn_w + pad_x * 2

        hn_img = Image.new('RGBA', (hn_w, hn_h), (0, 0, 0, 0))
        hn_draw = ImageDraw.Draw(hn_img)
        hn_draw.text((pad_x, (hn_h - (bb_hn[3] - bb_hn[1])) // 2 - 4), "HANOI", font=f_hanoi, fill=(237, 28, 36, 255))
        # Nghiêng thuận sang phải (italic chuẩn)
        hn_sheared = hn_img.transform(hn_img.size, Image.Transform.AFFINE, (1, 0.20, 0, 0, 1, 0), Image.Resampling.BILINEAR)

        bb_evn = d_dum.textbbox((0, 0), "EVN", font=f_evn)
        evn_w = bb_evn[2] - bb_evn[0]

        total_w = target_em_w + 14 + evn_w + 4 + raw_hn_w + 16
        logo_canvas = Image.new('RGBA', (total_w, target_height + 10), (0, 0, 0, 0))
        logo_canvas.paste(em_res, (0, 5), em_res)

        ldr = ImageDraw.Draw(logo_canvas)
        evn_x = target_em_w + 12
        evn_y = (target_height - (bb_evn[3] - bb_evn[1])) // 2 + 2
        ldr.text((evn_x, evn_y), "EVN", font=f_evn, fill=(255, 255, 255, 255))

        hn_x = evn_x + evn_w + 4 - pad_x + 6
        logo_canvas.paste(hn_sheared, (hn_x, -4), hn_sheared)
        return logo_canvas
    except Exception:
        return Image.new("RGBA", (100, target_height), (0, 0, 0, 0))


def render_template_culture_1to1(
    bg_img_path: Optional[Path],
    tag_category: str = "VĂN HÓA EVNHANOI",
    tag_sub: str = "AN TOÀN - TRÁCH NHIỆM - TẬN TÂM",
    headline_p1: str = "KỶ LUẬT LÀ SỰ NGHIÊM TÚC",
    headline_p2: str = "VỚI CHÍNH MÌNH",
    quote_text: str = "Kỷ luật không chỉ giúp chúng ta làm đúng, mà còn nhắc mỗi người có trách nhiệm sửa chữa khi chưa làm tốt.",
    out_path: Optional[Path] = None,
    crop_align: str = "right"
) -> Path:
    """
    Template 1: Văn hóa EVNHANOI & Người Thợ Điện Thủ Đô (Photo Hero 1:1)
    - Thiết kế tối giản, chỉn chu, chuyên nghiệp chuẩn agency & editorial (xóa bỏ 100% cảm giác AI).
    - Tận dụng kho 59 ảnh Canon DSLR gốc từ anh Việt Anh (EVNHANOI).
    - Căn lề thông minh sang phải để tạo Negative Space thoáng đãng bên trái.
    - Không đóng hộp cứng: Logo và Quote đặt trực tiếp trên dải gradient vignette sâu.
    """
    W, H = 1200, 1200
    canvas = Image.new("RGBA", (W, H), (0, 24, 64, 255))

    if bg_img_path and Path(bg_img_path).exists():
        im = Image.open(bg_img_path).convert("RGB")
        iw, ih = im.size
        min_dim = min(iw, ih)
        if crop_align == "right":
            left = iw - min_dim
        elif crop_align == "center":
            left = (iw - min_dim) // 2
        else:
            left = 0
        top = max(0, int((ih - min_dim) * 0.15))
        im_square = im.crop((left, top, left + min_dim, top + min_dim))
        im_resized = im_square.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")
        canvas.paste(im_resized, (0, 0))

    # Gradient Vignette tạp chí cao cấp
    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdr = ImageDraw.Draw(vignette)
    for y in range(H):
        for x in range(0, W, 4):
            dist = (x * 0.75 + y * 0.45) / 1000.0
            if dist < 0.85:
                alpha = int(225 * (1.0 - dist / 0.85)**1.35)
                vdr.rectangle((x, y, x + 4, y + 1), fill=(2, 22, 62, min(alpha, 210)))

    for y in range(650, H):
        factor = (y - 650) / float(H - 650)
        for x in range(0, 620, 4):
            xfact = max(0.0, 1.0 - x / 580.0)
            alpha = int(190 * factor * xfact)
            if alpha > 0:
                vdr.rectangle((x, y, x + 4, y + 1), fill=(0, 18, 52, alpha))

    canvas = Image.alpha_composite(canvas, vignette)
    draw = ImageDraw.Draw(canvas)

    # Logo EVNHANOI vector không khung
    logo = create_evnhanoi_vector_logo(target_height=62)
    canvas.paste(logo, (56, 52), logo)

    # Top-right brand text
    f_tag_main = _get_font(800, 18)
    f_tag_sub = _get_font(600, 14)
    rx = W - 56
    t1, t2 = "VĂN HÓA", "EVNHANOI"
    bb1 = draw.textbbox((0, 0), t1, font=f_tag_main)
    bb2 = draw.textbbox((0, 0), t2, font=f_tag_main)
    w_block = max(bb1[2]-bb1[0], bb2[2]-bb2[0])
    block_left = rx - w_block

    draw.text((block_left + (w_block - (bb1[2]-bb1[0])) // 2, 48), t1, font=f_tag_main, fill=(240, 248, 255, 235))
    draw.text((block_left + (w_block - (bb2[2]-bb2[0])) // 2, 72), t2, font=f_tag_main, fill=(240, 248, 255, 235))

    line_y = 104
    draw.line([(block_left + 12, line_y), (rx - 12, line_y)], fill=(255, 255, 255, 120), width=1)

    tag_values = [v.strip() for v in tag_sub.split("-") if v.strip()]
    if not tag_values:
        tag_values = ["AN TOÀN", "TRÁCH NHIỆM", "CHUYÊN NGHIỆP"]
    val_y = line_y + 12
    for val in tag_values:
        bb_v = draw.textbbox((0, 0), val, font=f_tag_sub)
        vw = bb_v[2] - bb_v[0]
        draw.text((block_left + (w_block - vw) // 2, val_y), val, font=f_tag_sub, fill=(215, 230, 255, 190))
        val_y += 22

    # Headline 3 dòng
    hx = 56
    hy = 175
    f_h_white = _get_font(800, 52)
    f_h_orange = _get_font(900, 62)

    # Phân tách headline
    h_p1 = "KỶ LUẬT"
    h_hl = "LÀ SỰ NGHIÊM TÚC"
    h_p2 = "VỚI CHÍNH MÌNH"
    if headline_p1 and headline_p2:
        parts = headline_p1.split()
        if len(parts) >= 3:
            h_p1 = parts[0]
            h_hl = " ".join(parts[1:])
            h_p2 = headline_p2
        else:
            h_p1 = headline_p1
            h_hl = headline_p2
            h_p2 = ""

    draw.text((hx, hy), h_p1, font=f_h_white, fill=(255, 255, 255, 255))
    bb_l1 = draw.textbbox((hx, hy), h_p1, font=f_h_white)

    hy_2 = bb_l1[3] + 8
    draw.text((hx, hy_2), h_hl, font=f_h_orange, fill=(255, 98, 0, 255))
    bb_l2 = draw.textbbox((hx, hy_2), h_hl, font=f_h_orange)

    last_y = bb_l2[3]
    if h_p2:
        hy_3 = bb_l2[3] + 8
        draw.text((hx, hy_3), h_p2, font=f_h_white, fill=(255, 255, 255, 255))
        bb_l3 = draw.textbbox((hx, hy_3), h_p2, font=f_h_white)
        last_y = bb_l3[3]

    accent_y = last_y + 18
    draw.rounded_rectangle((hx, accent_y, hx + 85, accent_y + 4), radius=2, fill=(255, 98, 0, 255))

    # Quote
    qy = 820
    f_quote_symbol = _get_font(900, 64)
    draw.text((hx, qy - 18), "“", font=f_quote_symbol, fill=(255, 98, 0, 255))

    f_quote_regular = _get_font(400, 23)
    f_quote_bold_orange = _get_font(700, 24)

    # Chia dòng quote chuẩn chống rơi chữ mồ côi
    q_lines = wrap_vietnamese_balanced(quote_text, f_quote_regular, 480, draw, min_words_last=4)

    curr_qy = qy + 52
    for idx, line in enumerate(q_lines[:5]):
        if idx >= len(q_lines) - 2:
            draw.text((hx, curr_qy), line, font=f_quote_bold_orange, fill=(255, 120, 20, 255))
        else:
            draw.text((hx, curr_qy), line, font=f_quote_regular, fill=(245, 248, 255, 235))
        curr_qy += 36

    draw.rounded_rectangle((hx, curr_qy + 10, hx + 65, curr_qy + 13), radius=2, fill=(255, 98, 0, 255))

    final_img = canvas.convert("RGB")
    if not out_path:
        out_path = OUT_DIR / "radar_card_culture_1to1.jpg"
    final_img.save(out_path, format="JPEG", quality=95)
    return out_path


def render_template_infographic_1to1(
    headline: str = "KHUYẾN CÁO AN TOÀN HÀNH LANG LƯỚI ĐIỆN",
    items: Optional[list] = None,
    out_path: Optional[Path] = None
) -> Path:
    """
    Template 2: Infographic An Toàn & Khuyến Cáo (Modern Flat Cards 1:1)
    - Thiết kế đồ họa phẳng hiện đại chuẩn editorial, xóa bỏ 100% cảm giác AI.
    - 4 Thẻ trắng phẳng bo góc 16px với viền 1px siêu mỏng, badge số 01-04 rõ ràng.
    - Chân trang Deep Navy tối giản, thanh lịch.
    """
    if not items:
        items = [
            ("KHÔNG THẢ DIỀU, VẬT BAY", 
             "Tuyệt đối không thả diều, flycam hoặc bắn pháo giấy tráng kim loại gần đường dây truyền tải và trạm biến áp.",
             "LƯU Ý: Nguy cơ phóng điện & chập cháy diện rộng"),
            ("KHÔNG CƠI NỚI, DỰNG GIÀN GIÁO", 
             "Không tự ý cơi nới nhà ở, lắp đặt biển quảng cáo hoặc dựng giàn giáo kim loại vi phạm khoảng cách an toàn lưới điện.",
             "QUY ĐỊNH: Giữ khoảng cách an toàn tối thiểu 4m"),
            ("KHÔNG TRỒNG CÂY QUÁ GẦN", 
             "Chủ động phối hợp kiểm tra, phát quang tỉa cành cây trong và liền kề hành lang an toàn trước mùa mưa bão.",
             "HÀNH ĐỘNG: Phát quang định kỳ trước mùa mưa bão"),
            ("BẢO VỆ CÔNG TRÌNH ĐIỆN LỰC", 
             "Kịp thời thông báo cơ quan chức năng khi phát hiện hiện tượng bất thường, cây đổ hoặc vi phạm hành lang an toàn.",
             "KHẨN CẤP: Báo ngay Tổng đài CSKH 1900 1288")
        ]

    W, H = 1200, 1200
    canvas = Image.new("RGB", (W, H), (243, 246, 251))
    draw = ImageDraw.Draw(canvas)

    header_h = 160
    for y in range(header_h):
        ratio = y / float(header_h)
        r = int(0 + 4 * ratio)
        g = int(24 + 14 * ratio)
        b = int(72 + 24 * ratio)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    draw.line([(0, header_h), (W, header_h)], fill=(255, 98, 0), width=3)

    logo = create_evnhanoi_vector_logo(target_height=56)
    canvas.paste(logo, (56, 44), logo)

    f_tag = _get_font(700, 15)
    f_h_main = _get_font(900, 26)

    tag_txt = "CẨM NANG AN TOÀN ĐIỆN THỦ ĐÔ"
    bb_tag = draw.textbbox((0, 0), tag_txt, font=f_tag)
    draw.text((W - 56 - (bb_tag[2] - bb_tag[0]), 42), tag_txt, font=f_tag, fill=(255, 185, 40))

    draw.text((W - 56 - 690, 78), headline, font=f_h_main, fill=(255, 255, 255))
    bb_main = draw.textbbox((W - 56 - 690, 78), headline, font=f_h_main)
    draw.rounded_rectangle((W - 56 - 690, bb_main[3] + 8, W - 56 - 590, bb_main[3] + 11), radius=1, fill=(255, 98, 0))

    card_w = (W - 56 * 2 - 28) // 2
    card_h = 420
    start_y = header_h + 36

    coords = [
        (56, start_y),
        (56 + card_w + 28, start_y),
        (56, start_y + card_h + 24),
        (56 + card_w + 28, start_y + card_h + 24)
    ]

    f_num = _get_font(900, 24)
    f_card_title = _get_font(800, 22)
    f_card_body = _get_font(400, 19)
    f_card_warn = _get_font(700, 16)

    for i, (title, desc, warning) in enumerate(items):
        cx, cy = coords[i]

        draw.rounded_rectangle(
            (cx, cy, cx + card_w, cy + card_h),
            radius=16,
            fill=(255, 255, 255),
            outline=(218, 228, 242),
            width=1
        )

        draw.rounded_rectangle(
            (cx + 20, cy, cx + 90, cy + 4),
            radius=2,
            fill=(255, 98, 0)
        )

        badge_size = 46
        bx1 = cx + 24
        by1 = cy + 28
        draw.rounded_rectangle(
            (bx1, by1, bx1 + badge_size, by1 + badge_size),
            radius=10,
            fill=(0, 45, 114)
        )
        num_str = f"0{i+1}"
        bb_n = draw.textbbox((0, 0), num_str, font=f_num)
        nw = bb_n[2] - bb_n[0]
        nh = bb_n[3] - bb_n[1]
        draw.text(
            (bx1 + (badge_size - nw) // 2, by1 + (badge_size - nh) // 2 - 2),
            num_str,
            font=f_num,
            fill=(255, 190, 40)
        )

        tx = bx1 + badge_size + 16
        ty = by1 + (badge_size - 24) // 2
        draw.text((tx, ty), title, font=f_card_title, fill=(0, 32, 90))

        draw.line([(cx + 24, by1 + badge_size + 20), (cx + card_w - 24, by1 + badge_size + 20)], fill=(240, 243, 248), width=1)

        max_txt_w = card_w - 48
        lines = wrap_vietnamese_balanced(desc, f_card_body, max_txt_w, draw, min_words_last=4)

        body_y = by1 + badge_size + 36
        for line in lines:
            draw.text((cx + 24, body_y), line, font=f_card_body, fill=(70, 85, 105))
            body_y += 32

        warn_y = cy + card_h - 56
        draw.rounded_rectangle(
            (cx + 24, warn_y, cx + card_w - 24, warn_y + 36),
            radius=8,
            fill=(255, 248, 235),
            outline=(255, 215, 160),
            width=1
        )
        draw.text((cx + 38, warn_y + 8), warning, font=f_card_warn, fill=(185, 65, 0))

    footer_h = 70
    draw.rectangle((0, H - footer_h, W, H), fill=(0, 24, 68))
    draw.line([(0, H - footer_h), (W, H - footer_h)], fill=(255, 98, 0), width=2)

    f_foot_label = _get_font(600, 19)
    f_foot_val = _get_font(800, 21)

    foot_y = H - footer_h + (footer_h - 24) // 2 - 2
    draw.text((56, foot_y), "☎  TỔNG ĐÀI CSKH (24/7):", font=f_foot_label, fill=(215, 230, 255))
    draw.text((310, foot_y), "1900 1288  |  1558", font=f_foot_val, fill=(255, 190, 40))

    right_txt = "📲  TẢI APP EVNHANOI:  app.evnhanoi.vn"
    bb_rt = draw.textbbox((0, 0), right_txt, font=f_foot_label)
    draw.text((W - 56 - (bb_rt[2] - bb_rt[0]), foot_y), right_txt, font=f_foot_label, fill=(235, 245, 255))

    if not out_path:
        out_path = OUT_DIR / "radar_card_infographic_1to1.jpg"
    canvas.save(out_path, format="JPEG", quality=95)
    return out_path


def render_template_news_frame_1to1(
    news_img_path: Optional[Path],
    category_badge: str = "ĐỒNG BỘ ĐẦU TƯ LƯỚI ĐIỆN",
    headline_p1: str = "EVNNPT VÀ EVNHANOI TĂNG CƯỜNG PHỐI HỢP,",
    headline_p2: str = "ĐẢM BẢO CUNG CẤP ĐIỆN CHO THỦ ĐÔ",
    source_label: str = "Nguồn: Báo Lao Động / EVNNPT & EVNHANOI",
    out_path: Optional[Path] = None
) -> Path:
    """
    Template 3: Bản Tin Nghiệp Vụ & Đồng Bộ Đầu Tư (Branded News Frame 1:1)
    - Thiết kế khung báo chí cao cấp, xóa bỏ các badge to bản viền vàng/đỏ.
    - Giữ nguyên 100% tỷ lệ gốc của ảnh tin tức bài báo.
    """
    W, H = 1200, 1200
    canvas = Image.new("RGB", (W, H), (0, 22, 58))
    draw = ImageDraw.Draw(canvas)

    for y in range(H):
        t = y / float(H)
        r = int(0 + 8 * t)
        g = int(22 + 16 * t)
        b = int(58 + 24 * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    logo = create_evnhanoi_vector_logo(target_height=56)
    canvas.paste(logo, (56, 40), logo)

    f_cat = _get_font(700, 16)
    bb_cat = draw.textbbox((0, 0), category_badge, font=f_cat)
    cat_w = bb_cat[2] - bb_cat[0]
    cat_x = W - 56 - cat_w - 24
    cat_y = 48
    draw.rounded_rectangle((cat_x, cat_y, W - 56, cat_y + 36), radius=6, fill=(237, 28, 36))
    draw.text((cat_x + 12, cat_y + 8), category_badge, font=f_cat, fill=(255, 255, 255))

    frame_x, frame_y = 56, 116
    frame_w, frame_h = W - 112, 690

    if news_img_path and Path(news_img_path).exists():
        try:
            im = Image.open(news_img_path).convert("RGB")
            iw, ih = im.size
            scale = min(frame_w / float(iw), frame_h / float(ih))
            nw, nh = int(iw * scale), int(ih * scale)
            im_scaled = im.resize((nw, nh), Image.Resampling.LANCZOS)

            draw.rounded_rectangle(
                (frame_x, frame_y, frame_x + frame_w, frame_y + frame_h),
                radius=12,
                fill=(0, 14, 38),
                outline=(255, 255, 255, 80),
                width=1
            )
            off_x = frame_x + (frame_w - nw) // 2
            off_y = frame_y + (frame_h - nh) // 2
            canvas.paste(im_scaled, (off_x, off_y))
        except Exception:
            draw.rounded_rectangle((frame_x, frame_y, frame_x + frame_w, frame_y + frame_h), radius=12, fill=(0, 20, 50), outline=(255, 255, 255, 80), width=1)
    else:
        draw.rounded_rectangle((frame_x, frame_y, frame_x + frame_w, frame_y + frame_h), radius=12, fill=(0, 20, 50), outline=(255, 255, 255, 80), width=1)

    draw.rounded_rectangle((56, 836, 140, 840), radius=2, fill=(255, 98, 0))

    f_title = _get_font(900, 36)
    full_headline = f"{headline_p1} {headline_p2}".strip()
    lines = wrap_vietnamese_balanced(full_headline, f_title, frame_w, draw, min_words_last=4)

    ty = 858
    for idx, l in enumerate(lines[:3]):
        fill_col = (255, 255, 255) if idx == 0 else (255, 185, 40)
        draw.text((56, ty), l, font=f_title, fill=fill_col)
        ty += 46

    f_src = _get_font(600, 18)
    draw.text((56, ty + 12), f"📌 Nguồn: {source_label}", font=f_src, fill=(180, 205, 240))

    footer_h = 60
    draw.rectangle((0, H - footer_h, W, H), fill=(0, 16, 42))
    draw.line([(0, H - footer_h), (W, H - footer_h)], fill=(255, 255, 255, 40), width=1)

    f_foot = _get_font(600, 18)
    draw.text((56, H - footer_h + 20), "EVNHANOI - KÊNH TIN TỨC 24H  •  TỔNG ĐÀI CSKH: 1900 1288 - 1558", font=f_foot, fill=(200, 220, 250))
    bb_app = draw.textbbox((0, 0), "app.evnhanoi.vn", font=f_foot)
    draw.text((W - 56 - (bb_app[2] - bb_app[0]), H - footer_h + 20), "app.evnhanoi.vn", font=f_foot, fill=(255, 190, 40))

    if not out_path:
        out_path = OUT_DIR / "radar_card_news_frame_1to1.jpg"
    canvas.save(out_path, format="JPEG", quality=95)
    return out_path


def render_evnhanoi_24h_radar_card(item: Dict[str, Any]) -> Path:
    """
    Thiết kế ảnh bài đăng chuẩn 100% nhận diện Page Mẫu EVNHANOI (1200x1200 - Vuông 1:1):
    - Tuyệt đối không cắt xén, không làm biến dạng hình ảnh nhân vật hay thiết bị.
    - Định tuyến thông minh theo 3 Templates:
      1. is_official_fb_poster: Giữ trọn 100% poster gốc 1:1, chỉ ghép chân trang mỏng tinh tế.
      2. Infographic / Khuyến cáo / Hành lang an toàn: Render Vector Infographic 1:1.
      3. Bài báo / Tin tức báo chí / Cổng thông tin: Render Branded News Frame 1:1.
      4. Văn hóa / Chân dung thợ điện: Render Photo Hero 1:1 với kho 59 ảnh Canon DSLR thật.
    """
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    radar_id = item.get("radar_id", "draft")
    out_path = OUT_DIR / f"radar_card_{radar_id}.jpg"

    pillar_key = item.get("pillar_key", "DAM_BAO_DIEN_THU_DO")
    pillar_cfg = EVNHANOI_PILLAR_KEYWORD_MATRIX.get(pillar_key, EVNHANOI_PILLAR_KEYWORD_MATRIX["DAM_BAO_DIEN_THU_DO"])
    ref_img_path, is_official_fb_poster, chosen_name = select_dynamic_evn_radar_image(item)
    item["ref_used"] = chosen_name

    raw_title = clean_no_markdown(item.get("title", ""))
    part1, part2 = _split_headline_into_two_parts(raw_title)

    # 1. Nếu là Poster chính thức từ Fanpage EVNHANOI (@Ngoinhaevnhanoi): Đã chuẩn 1:1 sẵn
    if is_official_fb_poster and ref_img_path and ref_img_path.exists():
        try:
            im = Image.open(ref_img_path).convert("RGB")
            iw, ih = im.size
            W, H = 1200, 1200
            # Scale vừa vặn 1:1 chất lượng cao
            im_resized = im.resize((W, H), Image.Resampling.LANCZOS)
            draw = ImageDraw.Draw(im_resized)
            # Thêm thanh chân trang nhận diện rất mỏng (44px) ở đáy
            draw.rectangle((0, H - 44, W, H), fill=(0, 20, 56))
            draw.rectangle((0, H - 48, W, H - 44), fill=(237, 28, 36))
            f_foot = _get_font(600, 18)
            draw.text((36, H - 34), "EVNHANOI - KÊNH TIN TỨC 24H  •  TỔNG ĐÀI CSKH 24/7: 1900 1288 - 1558", font=f_foot, fill=(215, 235, 255))
            draw.text((W - 200, H - 34), "app.evnhanoi.vn", font=f_foot, fill=(255, 210, 40))
            im_resized.save(out_path, format="JPEG", quality=95)
            return out_path
        except Exception:
            pass

    # 2. Nếu là nội dung Khuyến Cáo An Toàn / Hành Lang Lưới Điện / Tiết Kiệm Điện: Render Infographic 1:1
    low_title = raw_title.lower()
    if pillar_key in ["HANH_LANG_LUOI_DIEN", "AN_TOAN_DIEN_DAN_SINH", "TIET_KIEM_DIEN"] and any(k in low_title for k in ["khuyến cáo", "an toàn", "hành lang", "tiết kiệm", "phòng ngừa", "cháy nổ"]):
        return render_template_infographic_1to1(
            headline=raw_title.upper()[:75],
            out_path=out_path
        )

    # 3. Nếu là tin tức từ Báo chí / Cổng thông tin có ảnh ngang: Render Branded News Frame 1:1 (0% Cắt xén)
    if ref_img_path and ref_img_path.exists() and any(prefix in ref_img_path.name for prefix in ["src_press", "src_portal"]):
        source_press = clean_no_markdown(item.get("source_press", "Cổng thông tin EVNHANOI"))
        return render_template_news_frame_1to1(
            news_img_path=ref_img_path,
            category_badge=pillar_cfg["badge"],
            headline_p1=part1,
            headline_p2=part2,
            source_label=f"Nguồn: {source_press}",
            out_path=out_path
        )

    # 4. Mặc định: Render Photo Hero 1:1 (Văn hóa EVNHANOI / Người thợ điện Thủ đô) với kho ảnh Canon 59 tấm
    quote_text = clean_no_markdown(item.get("summary") or item.get("title") or "")
    if len(quote_text) > 130:
        quote_text = quote_text[:127] + "..."
    if not quote_text or quote_text == raw_title:
        quote_text = "Nỗ lực thầm lặng vì dòng điện an toàn, liên tục và văn minh phục vụ nhân dân Thủ đô."

    return render_template_culture_1to1(
        bg_img_path=ref_img_path,
        tag_category=pillar_cfg["badge"],
        tag_sub="AN TOÀN - TRÁCH NHIỆM - TẬN TÂM",
        headline_p1=part1,
        headline_p2=part2,
        quote_text=quote_text,
        out_path=out_path
    )


def generate_evnhanoi_draft_caption(item: Dict[str, Any]) -> str:
    """
    Biên tập Caption chuẩn văn phong hiện đại của Page Mẫu EVNHANOI (Ngoinhaevnhanoi):
    - Hook tiêu đề nổi bật kèm icon chủ đề, in hoa toàn bộ.
    - Thân bài 2-3 đoạn ngắn tự nhiên, gần gũi, xóa bỏ triệt để văn mẫu hành chính rập khuôn.
    - CTA hướng dẫn tải App EVNHANOI tự nhiên.
    - Thông tin liên hệ Hotline 24/7 và Website chuẩn mực.
    - Tuyệt đối không sử dụng ký tự em dash.
    """
    pillar_key = item.get("pillar_key", "DAM_BAO_DIEN_THU_DO")
    pillar_cfg = EVNHANOI_PILLAR_KEYWORD_MATRIX.get(pillar_key, EVNHANOI_PILLAR_KEYWORD_MATRIX["DAM_BAO_DIEN_THU_DO"])
    is_breaking = item.get("is_breaking", False)
    title = clean_no_markdown(item.get("title", "")).strip()
    summary = clean_no_markdown(item.get("summary", "")).strip()
    source_press = clean_no_markdown(item.get("source_press", "")).strip()

    # 1. Headline Hook
    emoji_map = {
        "DAM_BAO_DIEN_THU_DO": "⚡",
        "AN_TOAN_DIEN_DAN_SINH": "🛡️",
        "HANH_LANG_LUOI_DIEN": "🚫",
        "TIET_KIEM_DIEN": "💡",
        "NANG_LUONG_XANH": "☀️",
        "UNG_DUNG_SO_EVNHANOI": "📱",
        "VAN_HOA_EVNHANOI": "✨",
    }
    hook_emoji = "🚨" if is_breaking else emoji_map.get(pillar_key, "⚡")
    clean_title = re.sub(r"^[^\wÀ-ỹ]+", "", title).strip().upper()
    hook_line = f"{hook_emoji} {clean_title}"

    lines = [hook_line, ""]

    # 2. Xử lý đoạn mở đầu trích xuất từ nội dung thực tế (lược bỏ tên báo ở đuôi nếu có)
    clean_summary = summary
    for pub in ["Laodong.vn", "Báo Lao Động", "VnExpress", "Dân trí", "Vietnamnet", "Tập đoàn Điện lực Việt Nam (EVN)", "Báo Thanh tra", "Vietnam.vn"]:
        clean_summary = re.sub(re.escape(pub) + r"\s*$", "", clean_summary, flags=re.IGNORECASE).strip()

    if clean_summary and len(clean_summary) > 40 and clean_summary.lower() != clean_title.lower():
        lines.append(clean_summary)
        lines.append("")

    # 3. Đoạn phân tích / thông điệp giá trị cho người dân Thủ đô theo từng trụ cột
    pillar_narratives = {
        "DAM_BAO_DIEN_THU_DO": (
            "Nhằm đảm bảo cung ứng điện an toàn, liên tục phục vụ nhu cầu sinh hoạt và phát triển kinh tế - xã hội của Thủ đô, "
            "EVNHANOI luôn chủ động ứng trực 24/7, ứng dụng mạnh mẽ chuyển đổi số và công nghệ điều khiển xa SCADA/OMS "
            "để sẵn sàng xử lý mọi tình huống nhanh chóng, hiệu quả."
        ),
        "AN_TOAN_DIEN_DAN_SINH": (
            "An toàn điện bắt đầu từ những thói quen nhỏ nhất trong mỗi gia đình. Quý khách hàng lưu ý thường xuyên kiểm tra "
            "hệ thống dây dẫn sau công tơ, lắp đặt thiết bị đóng cắt chống giật (RCBO/ELCB) và ngắt các thiết bị điện công suất lớn khi không sử dụng."
        ),
        "HANH_LANG_LUOI_DIEN": (
            "Bảo vệ hành lang an toàn lưới điện là trách nhiệm chung của toàn cộng đồng. Tuyệt đối không thả diều, vật bay, "
            "không cơi nới công trình hoặc trồng cây vi phạm khoảng cách an toàn phóng điện dọc các tuyến đường dây cao áp, trung áp."
        ),
        "TIET_KIEM_DIEN": (
            "Sử dụng điện tiết kiệm không chỉ giúp tối ưu chi phí sinh hoạt cho mỗi gia đình mà còn góp phần giảm áp lực cho hệ thống điện Thủ đô. "
            "Hãy duy trì nhiệt độ điều hòa từ 26 - 27 độ C kết hợp quạt gió và hạn chế sử dụng đồng thời nhiều thiết bị công suất lớn trong giờ cao điểm."
        ),
        "NANG_LUONG_XANH": (
            "Phát triển điện mặt trời mái nhà tự sản, tự tiêu và ứng dụng các giải pháp năng lượng sạch là xu thế tất yếu, "
            "vừa mang lại lợi ích kinh tế lâu dài vừa đồng hành cùng Thủ đô hướng tới phát triển bền vững và mục tiêu Net Zero."
        ),
        "UNG_DUNG_SO_EVNHANOI": (
            "Chủ động kiểm soát sản lượng điện tiêu thụ hằng ngày và trải nghiệm hệ sinh thái chăm sóc khách hàng 100% trực tuyến ngay trên App EVNHANOI. "
            "Mọi thủ tục cấp điện, tra cứu hóa đơn, thông báo sự cố đều được giải quyết nhanh chóng, minh bạch chỉ với vài thao tác."
        ),
        "VAN_HOA_EVNHANOI": (
            "Phía sau mỗi ánh đèn rực sáng của Thủ đô là sự nỗ lực, trách nhiệm và kỷ luật thầm lặng của đội ngũ Người thợ điện áo cam. "
            "Trách nhiệm với từng ca trực chính là trách nhiệm với sự an tâm và niềm tin yêu của nhân dân."
        ),
    }

    narrative = pillar_narratives.get(pillar_key, pillar_narratives["DAM_BAO_DIEN_THU_DO"])
    lines.append(narrative)
    lines.append("")

    # 4. CTA tự nhiên chuẩn Page Mẫu
    lines.append("📥 Tải app EVNHANOI tại: http://dl.evnhanoi.vn")
    lines.append("")

    # 5. Hashtags chuẩn mực
    hashtags_map = {
        "DAM_BAO_DIEN_THU_DO": "#EVNHANOI #NguoiThoDienThuDo #DamBaoDienThuDo #KenhTinTuc24H",
        "AN_TOAN_DIEN_DAN_SINH": "#EVNHANOI #AnToanDien #PhongChongChayNo #CamNangDienLuc",
        "HANH_LANG_LUOI_DIEN": "#EVNHANOI #HanhLangLuoiDien #AnToanDien #ThuDoHaNoi",
        "TIET_KIEM_DIEN": "#EVNHANOI #TietKiemDien #TietKiemNangLuong #NetZero",
        "NANG_LUONG_XANH": "#EVNHANOI #NangLuongXanh #DienMatTroi #PhatTrienBenVung",
        "UNG_DUNG_SO_EVNHANOI": "#EVNHANOI #AppEVNHANOI #ChuyenDoiSo #TienIchSo",
        "VAN_HOA_EVNHANOI": "#EVNHANOI #VanHoaEVNHANOI #NguoiThoDienThuDo #KyLuat #TrachNhiem",
    }
    lines.append(hashtags_map.get(pillar_key, "#EVNHANOI #KenhTinTuc24H"))

    # 6. Thông tin liên hệ
    lines.append("-----------------")
    lines.append("☎️ Hotline CSKH 24/7: 1900 1288 | 1558")
    lines.append("🌐 Website: https://evnhanoi.vn")

    raw_caption = "\n".join(lines)
    # Loại bỏ triệt để ký tự em dash nếu còn sót
    raw_caption = raw_caption.replace("—", "-").replace("–", "-")
    return clean_no_markdown(raw_caption)


def run_radar_scan_and_prepare_drafts(top_n: int = 3, send_telegram_chat_id: str = "") -> Dict[str, Any]:
    """
    Quét Radar 24H, chọn ra top_n tin tức ngành điện có điểm Urgency cao nhất,
    tự động sản xuất bộ bài nháp (Caption + Ảnh Card 1080x1350) và lưu vào hàng đợi trình duyệt.
    """
    candidates = fetch_live_radar_candidates(max_per_feed=15)
    selected = candidates[:top_n]

    queue_items: List[Dict[str, Any]] = []
    if RADAR_QUEUE_FILE.is_file():
        try:
            queue_items = json.loads(RADAR_QUEUE_FILE.read_text(encoding="utf-8"))
        except Exception:
            queue_items = []
    existing_map = {str(x.get("radar_id")): idx for idx, x in enumerate(queue_items)}

    prepared_drafts: List[Dict[str, Any]] = []
    for item in selected:
        card_path = render_evnhanoi_24h_radar_card(item)
        draft_caption = generate_evnhanoi_draft_caption(item)
        draft_obj = {
            **item,
            "card_path": str(card_path),
            "ref_used": item.get("ref_used") or card_path.name,
            "draft_caption": draft_caption,
            "status": "pending_approval",
            "created_at": datetime.now().isoformat(),
        }
        prepared_drafts.append(draft_obj)
        if item["radar_id"] in existing_map:
            queue_items[existing_map[item["radar_id"]]] = draft_obj
        else:
            existing_map[item["radar_id"]] = len(queue_items)
            queue_items.append(draft_obj)

    RADAR_QUEUE_FILE.write_text(json.dumps(queue_items[-50:], ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "scanned_at": datetime.now().isoformat(),
        "total_matched_articles": len(candidates),
        "top_drafts_prepared": len(prepared_drafts),
        "drafts": prepared_drafts,
    }


def trigger_evnhanoi_two_way_seeding(post_id: str, pillar_key: str) -> Dict[str, Any]:
    """
    Kích hoạt Auto-Seeding thảo luận 2 chiều văn minh trên bài đăng của Page EVN Hà Nội - Kênh Tin Tức 24H (163692607629149):
    - 3 Page Profile vệ tinh thả Like + Bình luận hỏi đáp/chia sẻ thông tin hữu ích.
    - Admin Page EVN Hà Nội - Kênh Tin Tức 24H thả Like + Reply phản hồi chuẩn mực.
    """
    import random
    page_token = get_evnhanoi_page_token()
    if not SEEDING_PAGES_FILE.is_file() or not page_token:
        return {"ok": False}

    data = json.loads(SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
    seeders = [
        p for p in data.get("pages", [])
        if p.get("enabled") is True and str(p.get("id") or "").strip() not in (EVNHANOI_PAGE_ID, "108997101726022") and p.get("token")
    ]
    random.shuffle(seeders)
    chosen_seeders = seeders[:3]

    script_pairs = [
        (
            "Từ ngày cài ứng dụng App EVNHANOI trên điện thoại tiện thật sự, gia đình mình tra cứu được chỉ số công tơ điện tử từng ngày và thanh toán trực tuyến rất nhanh.",
            "Dạ EVNHANOI - Kênh Tin Tức 24H cảm ơn bạn đã tin tưởng sử dụng hệ sinh thái dịch vụ số của EVNHANOI ạ. Chúc bạn và gia đình luôn sử dụng điện an toàn, tiết kiệm và hiệu quả!",
        ),
        (
            "Các dịch vụ điện trực tuyến của EVNHANOI ngày càng đồng bộ và hiện đại, hỗ trợ người dân Thủ đô rất kịp thời 24/7.",
            "Dạ trân trọng cảm ơn sự ghi nhận của bạn ạ. EVNHANOI luôn nỗ lực không ngừng để mở rộng hệ sinh thái dịch vụ và nâng cao chất lượng chăm sóc khách hàng trên địa bàn Thủ đô!",
        ),
        (
            "Cho mình hỏi muốn cài đặt ngưỡng cảnh báo sản lượng điện tăng bất thường hàng tháng cho gia đình thì thao tác ở mục nào trên App vậy ạ?",
            "Dạ bạn mở ứng dụng App EVNHANOI, chọn mục 'Theo dõi điện năng' -> 'Cài đặt ngưỡng cảnh báo' và nhập mức sản lượng (kWh) mong muốn, hệ thống sẽ tự động gửi thông báo ngay khi chạm ngưỡng nhé ạ!",
        ),
    ]

    comments_created = 0
    admin_replies = 0
    with httpx.Client(timeout=15, trust_env=False) as client:
        try:
            client.post(f"{GRAPH_BASE}/{post_id}/likes", data={"access_token": page_token})
        except Exception:
            pass

        for idx, seeder in enumerate(chosen_seeders):
            s_tok = str(seeder.get("token") or "").strip()
            cmt_text, reply_text = script_pairs[idx % len(script_pairs)]
            try:
                client.post(f"{GRAPH_BASE}/{post_id}/likes", data={"access_token": s_tok})
                r_c = client.post(
                    f"{GRAPH_BASE}/{post_id}/comments",
                    data={"message": cmt_text, "access_token": s_tok},
                )
                if r_c.status_code == 200:
                    comments_created += 1
                    cid = str(r_c.json().get("id") or "")
                    if cid:
                        time.sleep(1.0)
                        client.post(f"{GRAPH_BASE}/{cid}/likes", data={"access_token": page_token})
                        r_rep = client.post(
                            f"{GRAPH_BASE}/{cid}/comments",
                            data={"message": reply_text, "access_token": page_token},
                        )
                        if r_rep.status_code == 200:
                            admin_replies += 1
            except Exception:
                pass

    return {"ok": True, "seeder_comments": comments_created, "admin_replies": admin_replies}


def publish_evnhanoi_story_from_card(card_path: Path, token: str) -> Dict[str, Any]:
    """Tạo ảnh Story 9:16 (1080x1920) từ Card 1:1 (1200x1200) và đăng lên Story Page 163692607629149."""
    try:
        story_canvas = Image.new("RGB", (1080, 1920), (0, 28, 78))
        dr = ImageDraw.Draw(story_canvas)
        for y in range(1920):
            r = int(0 + 8 * (y / 1920.0))
            g = int(22 + 24 * (y / 1920.0))
            b = int(64 + 50 * (y / 1920.0))
            dr.line([(0, y), (1080, y)], fill=(r, g, b))

        card_im = Image.open(card_path).convert("RGB")
        # Scale vừa vặn chiều ngang 1080 và đặt chính giữa chiều dọc (y=420..1500)
        card_res = card_im.resize((1080, 1080), Image.Resampling.LANCZOS)
        story_canvas.paste(card_res, (0, 420))

        dr.rectangle((0, 414, 1080, 420), fill=(255, 210, 40))
        dr.rectangle((0, 1500, 1080, 1506), fill=(237, 28, 36))

        f_top = _get_font(900, 38)
        top_txt = "⚡ BẢN TIN NHANH 24H - EVNHANOI"
        bb = dr.textbbox((0, 0), top_txt, font=f_top)
        dr.text(((1080 - (bb[2] - bb[0])) // 2, 220), top_txt, font=f_top, fill=(255, 215, 64))

        f_bot = _get_font(700, 28)
        bot_txt = "TỔNG ĐÀI CSKH 24/7: 1900 1288  •  APP EVNHANOI"
        bb2 = dr.textbbox((0, 0), bot_txt, font=f_bot)
        dr.text(((1080 - (bb2[2] - bb2[0])) // 2, 1620), bot_txt, font=f_bot, fill=(230, 242, 255))

        story_path = card_path.parent / f"story_{card_path.name}"
        story_canvas.save(story_path, format="JPEG", quality=92)

        with httpx.Client(timeout=30, trust_env=False) as client:
            files = {"source": (story_path.name, story_path.read_bytes(), "image/jpeg")}
            r_up = client.post(
                f"{GRAPH_BASE}/{EVNHANOI_PAGE_ID}/photos",
                data={"published": "false", "access_token": token},
                files=files,
            )
            if r_up.status_code == 200:
                ph_id = str(r_up.json().get("id") or "")
                r_st = client.post(
                    f"{GRAPH_BASE}/{EVNHANOI_PAGE_ID}/photo_stories",
                    data={"photo_id": ph_id, "access_token": token},
                )
                return {"ok": r_st.status_code == 200, "story_resp": r_st.json() if r_st.status_code == 200 else r_st.text}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": False}


def approve_and_publish_radar_item(radar_id: Optional[str] = None, run_seeding: bool = True) -> Dict[str, Any]:
    """
    Duyệt và đăng ngay 1 bản tin từ Hàng đợi Radar (evnhanoi_news_radar_queue.json)
    lên Fanpage EVN Hà Nội - Kênh Tin Tức 24H (163692607629149) kèm Story 9:16 và Auto-Seeding 2 chiều.
    """
    token = get_evnhanoi_page_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy Page Access Token của Page 163692607629149"}

    if not RADAR_QUEUE_FILE.is_file():
        return {"ok": False, "error": "Hàng đợi Radar hiện đang trống"}

    queue_items = json.loads(RADAR_QUEUE_FILE.read_text(encoding="utf-8"))
    target_item = None
    for it in reversed(queue_items):
        if radar_id and it.get("radar_id") == radar_id:
            target_item = it
            break
        if not radar_id and it.get("status") == "pending_approval":
            target_item = it
            break

    if not target_item:
        return {"ok": False, "error": f"Không tìm thấy bản tin chờ duyệt khớp mã {radar_id}"}

    card_path = Path(target_item["card_path"])
    if not card_path.exists():
        card_path = render_evnhanoi_24h_radar_card(target_item)

    caption = clean_no_markdown(target_item["draft_caption"])
    permalink_url = ""
    with httpx.Client(timeout=30, trust_env=False) as client:
        files = {"source": (card_path.name, card_path.read_bytes(), "image/jpeg")}
        data = {"caption": caption, "published": "true", "access_token": token}
        r = client.post(f"{GRAPH_BASE}/{EVNHANOI_PAGE_ID}/photos", data=data, files=files)
        if r.status_code != 200:
            return {"ok": False, "status": r.status_code, "error": r.text}
        resp_json = r.json()
        photo_id = str(resp_json.get("id") or "")
        post_id = str(resp_json.get("post_id") or f"{EVNHANOI_PAGE_ID}_{photo_id}")

        # Lấy permalink_url chuẩn pfbid cho Mobile App
        try:
            r_perm = client.get(
                f"{GRAPH_BASE}/{post_id}",
                params={"fields": "permalink_url", "access_token": token},
            )
            if r_perm.status_code == 200:
                permalink_url = str(r_perm.json().get("permalink_url") or "")
        except Exception:
            pass

    if not permalink_url:
        permalink_url = f"https://www.facebook.com/{post_id}"

    story_res = publish_evnhanoi_story_from_card(card_path, token)
    seeding_res = trigger_evnhanoi_two_way_seeding(post_id, target_item.get("pillar_key", "UNG_DUNG_SO_EVNHANOI")) if run_seeding else {}

    target_item["status"] = "published"
    target_item["post_id"] = post_id
    target_item["permalink_url"] = permalink_url
    target_item["published_at"] = datetime.now().isoformat()
    target_item["card_path"] = str(card_path)
    target_item["ref_used"] = target_item.get("ref_used") or card_path.name
    target_item["story"] = story_res
    target_item["seeding"] = seeding_res
    RADAR_QUEUE_FILE.write_text(json.dumps(queue_items, ensure_ascii=False, indent=2), encoding="utf-8")

    # Đánh dấu đã xử lý vào RADAR_STATE_FILE
    state = {"seen_ids": []}
    if RADAR_STATE_FILE.is_file():
        try:
            state = json.loads(RADAR_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = {"seen_ids": []}
    seen_list = list(state.get("seen_ids") or [])
    short_hash = target_item["radar_id"].replace("evnhn_", "")
    if short_hash not in seen_list:
        seen_list.append(short_hash)
    state["seen_ids"] = seen_list[-300:]
    RADAR_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "radar_id": target_item["radar_id"],
        "post_id": post_id,
        "photo_id": photo_id,
        "permalink_url": permalink_url,
        "card_path": str(card_path),
        "ref_used": target_item.get("ref_used") or card_path.name,
        "title": target_item["title"],
        "pillar_name": target_item["pillar_name"],
        "story": story_res,
        "seeding": seeding_res,
    }


def run_silent_cron_alert(chat_id: str = OWNER_TELEGRAM_ID) -> None:
    """
    Chế độ chạy định kỳ (mỗi 60 phút) qua Javis Script Scheduler:
    - Chỉ khi phát hiện bài báo MỚI (chưa có trong seen_ids và điểm Urgency >= 7.0) mới render ảnh, gửi ảnh về Telegram và in thông báo duyệt ra stdout.
    - Nếu không có tin nóng mới thì giữ stdout rỗng để không làm phiền người duyệt.
    """
    candidates = fetch_live_radar_candidates(max_per_feed=12)
    new_hot = [c for c in candidates if not c.get("already_processed") and c.get("score", 0) >= 7.0]
    if not new_hot:
        return

    top_item = new_hot[0]
    card_path = render_evnhanoi_24h_radar_card(top_item)
    draft_caption = generate_evnhanoi_draft_caption(top_item)

    # Lưu vào queue
    queue_items: List[Dict[str, Any]] = []
    if RADAR_QUEUE_FILE.is_file():
        try:
            queue_items = json.loads(RADAR_QUEUE_FILE.read_text(encoding="utf-8"))
        except Exception:
            queue_items = []
    draft_obj = {
        **top_item,
        "card_path": str(card_path),
        "ref_used": top_item.get("ref_used") or card_path.name,
        "draft_caption": draft_caption,
        "status": "pending_approval",
        "created_at": datetime.now().isoformat(),
    }
    queue_items.append(draft_obj)
    RADAR_QUEUE_FILE.write_text(json.dumps(queue_items[-50:], ensure_ascii=False, indent=2), encoding="utf-8")

    # Cập nhật seen_ids để không báo lặp lại
    state = {"seen_ids": []}
    if RADAR_STATE_FILE.is_file():
        try:
            state = json.loads(RADAR_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = {"seen_ids": []}
    seen_list = list(state.get("seen_ids") or [])
    short_hash = top_item["radar_id"].replace("evnhn_", "")
    if short_hash not in seen_list:
        seen_list.append(short_hash)
    state["seen_ids"] = seen_list[-300:]
    RADAR_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # Gửi ảnh thiết kế qua gateway Telegram
    try:
        with httpx.Client(timeout=15, trust_env=False) as c:
            c.post(
                "http://127.0.0.1:7777/telegram/send-file",
                json={
                    "path": str(card_path),
                    "caption": f"⚡ [RADAR EVNHANOI 24H] Bản nháp tin mới chờ duyệt ({top_item['radar_id']})",
                    "chat_id": chat_id,
                },
            )
    except Exception:
        pass

    print(
        f"⚡ **RADAR EVNHANOI 24H PHÁT HIỆN TIN MỚI**\n"
        f"- **Mã duyệt:** `{top_item['radar_id']}`\n"
        f"- **Tiêu đề:** {top_item['title']}\n"
        f"- **Trụ cột:** {top_item['pillar_name']} (Điểm độ nóng: **{top_item['score']}/10**)\n"
        f"- **Nguồn:** {top_item['source_press']}\n"
        f"👉 Nhắn **Duyệt {top_item['radar_id']}** để đăng ngay lên Page EVN Hà Nội - Kênh Tin Tức 24H."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="EVNHANOI 24H News Radar")
    parser.add_argument("--scan", action="store_true", help="Quét tin tức 24H và tạo bản nháp trình duyệt")
    parser.add_argument("--cron-alert", action="store_true", help="Chạy ngầm định kỳ, chỉ báo khi có tin nóng mới")
    parser.add_argument("--top", type=int, default=3, help="Số lượng tin nóng chuẩn bị bản nháp")
    parser.add_argument("--publish", type=str, default="", help="Mã radar_id cần duyệt đăng ngay lên Page")
    args = parser.parse_args()

    if args.publish:
        res = approve_and_publish_radar_item(args.publish if args.publish != "latest" else None)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.cron_alert:
        run_silent_cron_alert()
    elif args.scan:
        res = run_radar_scan_and_prepare_drafts(top_n=args.top)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        # Mặc định khi chạy từ Javis mode="script" không truyền tham số
        run_silent_cron_alert()
