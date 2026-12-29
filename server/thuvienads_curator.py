"""
Module Tự Động Săn Tin Chuyên Sâu, Phân Tích Thuật Toán & Quản Trị Fanpage Thư Viện Ads
- Fanpage ID: 107785028904651 (Thư viện ads siêu chuyển đổi - thuvienads.com)
- Định vị: Cổng Tri Thức, Báo Cáo Xu Hướng Thuật Toán & Định Chuẩn Facebook - TikTok Ads Thực Chiến 2026.
- Học liệu cốt lõi: Tích hợp 5 hệ quy chiếu quảng cáo quốc tế hàng đầu:
  1. Jon Loomer Digital (Giải phẫu thuật toán Meta Andromeda, Breakdown Effect, Attribution 7-Day Click, CAPI EMQ >= 8.2).
  2. Meta Blueprint (Công thức đấu giá Total Value = [Bid x EAR] + Ad Quality, vượt ngưỡng máy học 50 chuyển đổi).
  3. Revealbot (Bộ 12 quy tắc tự động hóa Stop-Loss, Vít ngân sách Surfing x3 - x5 không vỡ máy học).
  4. Social Media Examiner (Kiến trúc phễu TOFU - MOFU - BOFU, quy trình thử nghiệm creative 3:2:2).
  5. Sprout Social & Hootsuite Labs (Khung giờ vàng đấu giá, Speed-to-Lead 3 giây và cộng hưởng Seeding 2 chiều).
- Sản lượng mục tiêu: 3 đến 5 bài chất lượng cao/ngày chia đều 4 trụ cột nội dung.
- Kiến trúc kỹ thuật:
  1. Multi-Source RSS & Web Ingestion: Quét trực tiếp các nguồn uy tín thế giới (Jon Loomer, SEJ Paid Media, Sprout Social, Meta News).
  2. Live X & Web Trend Radar: Bắt sóng thời gian thực các biến động bão checkpoint, CPM tăng vọt, cập nhật Advantage+ qua Grok.
  3. Anti-AI Editorial Suite: Xóa sạch 100% dấu markdown (*, **, `) và lối hành văn sáo rỗng.
  4. Visual Card Studio: Dựng ảnh vuông 1200x1200 gradient Midnight Navy & Electric Cyan & Amber Gold chuẩn nhận diện thuvienads.com.
  5. Auto-Publishing, Top Comment & 2-Way Seeding: Xuất bản bài viết qua Meta Graph API v21.0, tự động thả Top Comment điều hướng traffic về web, và kích hoạt dàn seeder 2 chiều.
  6. Telegram Notification: Báo cáo tức thì bài viết và đường dẫn Facebook về Telegram của Sếp Nam (chat_id: 446161379).
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "thuvienads_media"
CONFIG_FILE = SERVER_DIR / "thuvienads_curator_config.json"
HISTORY_FILE = SERVER_DIR / "thuvienads_curator_history.json"

MEDIA_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SERVER_DIR))

PAGE_ID = "107785028904651"
PAGE_NAME = "Thư viện ads siêu chuyển đổi"
PAGE_KEY = "thuvienads"
WEBSITE_URL = "https://thuvienads.com"
DEFAULT_TELEGRAM_CHAT_ID = OWNER_TELEGRAM_ID  # Sếp Nam (CEO Nova)

FALLBACK_PAGE_TOKEN = (
    "EAGOpezbgbbMBS0AZBT4a9ZC1cqzKZBbqpnDu3KOAkRAAQnzoGeI840nZCb3c3fvj6SlSSLF2MdKHMj9RZBBzmAirqWGw82uO2jG3OHPyeaZCnNC9YWZAqpggcE71Tkz7MyfHhmc74ch2Xwfx5JosERyLL7xsU7IPmWUN35CdnCimAqD1DbQ0PgOAzkVqVwczoyfu8gZD"
)

PILLAR_META: Dict[str, Dict[str, Any]] = {
    "radar_thuat_toan": {
        "name": "Radar Thuật Toán & Cảnh Báo Ads",
        "icon": "⚡",
        "url_slug": "/kien-thuc/hieu-ung-breakdown-effect-va-cua-so-phan-bo-attribution-facebook-ads-jon-loomer",
        "radar_keywords": "thuật toán Meta Andromeda mới nhất, Advantage+ audience bug, Conversions API CAPI EMQ, Facebook Ads ban wave checkpoint, breakdown effect Jon Loomer",
        "hashtags": "#ThuVienAds #FacebookAds #ThuatToanMeta #MetaAndromeda #JonLoomer #ChayAdsHieuQua #NguyenHaiNam",
        "default_hook": "THUẬT TOÁN META ANDROMEDA 2026",
        "badge_text": "THƯ VIỆN ADS  •  RADAR THUẬT TOÁN",
        "data_card_title": "RADAR THUẬT TOÁN & BẢO VỆ TÀI KHOẢN ADS",
        "sample_metrics": [
            "⚡ Cửa sổ phân bổ: 7-Day Click / 1-Day View",
            "🛡 Event Match Quality (EMQ): Khuyến nghị >= 8.2/10",
            "🎯 Advantage+ Audience: Mở rộng tệp kết hợp Purchase Pixel",
            "⚠️ Cảnh báo bão quét: Kháng nghị 7 bước theo chuẩn Meta",
        ],
    },
    "benchmark_roas": {
        "name": "Benchmark Chỉ Số & Bảng Tính ROAS",
        "icon": "📊",
        "url_slug": "/bang-benchmark-chi-phi-facebook-ads-24-nganh-hang",
        "radar_keywords": "benchmark Facebook Ads 2026 CPM CTR CPC CPR, break-even ROAS formula, biên lợi nhuận ròng quảng cáo, ngân sách 70/20/10",
        "hashtags": "#ThuVienAds #BenchmarkAds #ROAS #CPMFacebook #ChiPhiQuangCao #KinhDoanhOnline #DigitalMarketing",
        "default_hook": "BẢNG BENCHMARK GIÁ ADS 24 NGÀNH",
        "badge_text": "THƯ VIỆN ADS  •  BENCHMARK & ROAS",
        "data_card_title": "BẢNG ĐỐI CHUẨN HIỆU SUẤT & ROAS 2026",
        "sample_metrics": [
            "📊 CPM Trung Bình Toàn Ngành: 45.000đ - 85.000đ",
            "🎯 Tỷ lệ Click CTR Chuẩn: >= 1.8% (Ngành Thời trang / F&B)",
            "💰 Break-Even ROAS Mục Tiêu: Tối thiểu 1:3.2 để có lãi ròng",
            "⚡ Phân bổ ngân sách tối ưu: 70% Scale - 20% Test - 10% Retarget",
        ],
    },
    "case_study": {
        "name": "Giải Phẫu Case Study Thực Chiến",
        "icon": "🏆",
        "url_slug": "/kien-thuc/chien-luoc-pheu-quang-cao-facebook-3-tang-tofu-mofu-bofu-va-retargeting",
        "radar_keywords": "case study vít ngân sách Facebook Ads 50 triệu ngày, phễu TOFU MOFU BOFU, creative 3:2:2 test bài thắng, giảm CPA 40%",
        "hashtags": "#ThuVienAds #CaseStudyAds #VitNganSach #NovaDigital #NOVAMedia #MarketingThucChien #NguyenHaiNam",
        "default_hook": "GIẢI PHẪU CHIẾN DỊCH VÍT 50 TRIỆU",
        "badge_text": "THƯ VIỆN ADS  •  CASE STUDY THỰC CHIẾN",
        "data_card_title": "GIẢI PHẪU CHIẾN DỊCH VÍT NGÂN SÁCH ĐỈNH CAO",
        "sample_metrics": [
            "🏆 Ngân sách triển khai: 50.000.000đ / ngày an toàn",
            "📈 ROAS Đạt Được: 1:11 - 1:28 sau khi tối ưu phễu 3 tầng",
            "🎬 Công thức Creative 3:2:2: 3 Video - 2 Tiêu đề - 2 Text Hook",
            "💎 Thời gian thoát máy học: Dưới 48 giờ đạt 50 chuyển đổi",
        ],
    },
    "kham_ads_hoc_lieu": {
        "name": "Khám Ads 1:1 & Học Liệu Độc Quyền",
        "icon": "💎",
        "url_slug": "/kien-thuc/bo-12-quy-tac-tu-dong-hoa-facebook-ads-cat-lo-va-vit-ngan-sach-revealbot",
        "radar_keywords": "quy tắc tự động hóa Revealbot Facebook Ads, cắt lỗ stop loss ads, công thức đấu giá Total Value Meta Blueprint, khám tài khoản ads 1:1",
        "hashtags": "#ThuVienAds #KhamAds #HocChayAds #MetaBlueprint #TuDongHoaAds #DichVuQuangCao #NguyenHaiNam",
        "default_hook": "BỘ 12 QUY TẮC TỰ ĐỘNG HÓA ADS",
        "badge_text": "THƯ VIỆN ADS  •  HỌC LIỆU & TỰ ĐỘNG HÓA",
        "data_card_title": "QUY TẮC TỰ ĐỘNG HÓA & HỌC LIỆU NÂNG CAO",
        "sample_metrics": [
            "⚙️ Quy tắc Stop-Loss: Tự tắt nhóm khi chi > 1.5x CPR chuẩn",
            "🚀 Vít Camp Surfing: Tăng 20% ngân sách lúc 10h sáng khi ROAS cao",
            "📘 Công thức Đấu giá: Total Value = [Bid x EAR] + Ad Quality",
            "🎁 Đăng ký Khám Tài Khoản Ads 1:1 miễn phí cùng CEO Nguyễn Hải Nam",
        ],
    },
}

RSS_AUTHORITIES = [
    {
        "name": "Jon Loomer Digital",
        "url": "https://www.jonloomer.com/feed/",
        "pillar": "radar_thuat_toan",
        "authority_focus": "Thuật toán Meta, Pixel/CAPI, Phân bổ Attribution & Advantage+",
    },
    {
        "name": "Search Engine Journal (Paid Media)",
        "url": "https://www.searchenginejournal.com/category/paid-media/feed/",
        "pillar": "radar_thuat_toan",
        "authority_focus": "Chính sách quảng cáo, Đấu thầu, Xu hướng Paid Social & AI Search",
    },
    {
        "name": "Sprout Social Insights",
        "url": "https://sproutsocial.com/insights/feed/",
        "pillar": "benchmark_roas",
        "authority_focus": "Benchmark chỉ số, Khung giờ vàng & Tỷ lệ chuyển đổi mạng xã hội",
    },
    {
        "name": "Meta Official News",
        "url": "https://about.fb.com/news/feed/",
        "pillar": "radar_thuat_toan",
        "authority_focus": "Thông cáo chính thức Meta, Cập nhật hạ tầng AI & Quyền riêng tư",
    },
]

DEFAULT_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "page_id": PAGE_ID,
    "page_name": PAGE_NAME,
    "daily_kpi_min": 3,
    "daily_kpi_max": 5,
    "min_interval_minutes": 120,
    "active_start_hour": 8,
    "active_end_hour": 22,
    "check_interval_minutes": 15,
    "telegram_chat_id": DEFAULT_TELEGRAM_CHAT_ID,
    "auto_publish": True,
    "auto_seed": True,
    "enable_reels": True,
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
        print(f"[thuvienads_curator] Lỗi đọc config: {e}", file=sys.stderr)
        return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict[str, Any]) -> bool:
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[thuvienads_curator] Lỗi ghi config: {e}", file=sys.stderr)
        return False


def load_history() -> Dict[str, Any]:
    if not HISTORY_FILE.exists():
        initial: Dict[str, Any] = {"posts": {}, "last_published_at": None, "seen_sources": []}
        save_history(initial)
        return initial
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[thuvienads_curator] Lỗi đọc history: {e}", file=sys.stderr)
        return {"posts": {}, "last_published_at": None, "seen_sources": []}


def save_history(hist: Dict[str, Any]) -> bool:
    try:
        HISTORY_FILE.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[thuvienads_curator] Lỗi ghi history: {e}", file=sys.stderr)
        return False


def clean_anti_ai_text(text: str) -> str:
    """Xóa bỏ 100% dấu markdown (*, **, `) và khoảng trắng thừa, chuẩn hóa cho Facebook."""
    if not text:
        return ""
    s = re.sub(r"\*{1,3}", "", text)
    s = re.sub(r"`{1,3}", "", s)
    s = s.replace("—", "-").replace("–", "-")
    # Xóa lời thoại dẫn nhập sáo rỗng
    s = re.sub(r"^(Dưới đây là|Chào bạn|Sau đây là|Tôi xin chia sẻ|Bài viết mẫu:)[^\n]*\n*", "", s, flags=re.IGNORECASE)
    lines = [ln.strip() for ln in s.splitlines()]
    clean_lines: List[str] = []
    blank_count = 0
    for ln in lines:
        if not ln:
            blank_count += 1
            if blank_count <= 1:
                clean_lines.append("")
        else:
            blank_count = 0
            clean_lines.append(ln)
    return "\n".join(clean_lines).strip()


def pick_next_pillar(history: Dict[str, Any]) -> str:
    """Chọn trụ cột nội dung tiếp theo theo cơ chế Round-Robin cân bằng."""
    posts = history.get("posts", {})
    pillar_counts = {k: 0 for k in PILLAR_META.keys()}
    today_str = datetime.now().strftime("%Y-%m-%d")

    for p in posts.values():
        pub_at = p.get("published_at") or p.get("created_at") or ""
        if pub_at.startswith(today_str):
            pil = p.get("pillar")
            if pil in pillar_counts:
                pillar_counts[pil] += 1

    sorted_pillars = sorted(pillar_counts.keys(), key=lambda k: (pillar_counts[k], k))
    return sorted_pillars[0]


def fetch_authoritative_rss_posts(pillar: Optional[str] = None) -> List[Dict[str, Any]]:
    """Quét các nguồn RSS chuyên gia quốc tế hàng đầu về Facebook Ads."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    history = load_history()
    seen_sources = set(history.get("seen_sources", []))
    collected: List[Dict[str, Any]] = []

    sources_to_scan = RSS_AUTHORITIES
    if pillar:
        matching = [s for s in RSS_AUTHORITIES if s.get("pillar") == pillar]
        if matching:
            sources_to_scan = matching

    for src in sources_to_scan:
        url = src["url"]
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                content = resp.read()
                root = ET.fromstring(content)
                items = root.findall(".//item")
                for item in items[:6]:
                    title_elem = item.find("title")
                    link_elem = item.find("link")
                    desc_elem = item.find("description")
                    pub_elem = item.find("pubDate")

                    title = html.unescape(title_elem.text.strip()) if (title_elem is not None and title_elem.text) else ""
                    link = link_elem.text.strip() if (link_elem is not None and link_elem.text) else ""
                    desc_raw = desc_elem.text.strip() if (desc_elem is not None and desc_elem.text) else ""
                    # Khử thẻ HTML
                    desc = re.sub(r"<[^>]+>", " ", desc_raw).strip()
                    desc = re.sub(r"\s+", " ", desc)
                    pub_date = pub_elem.text.strip() if (pub_elem is not None and pub_elem.text) else ""

                    if not title or not link or link in seen_sources:
                        continue

                    # Lọc liên quan đến Ads, Meta, Facebook, Instagram, TikTok, Marketing
                    combined_text = f"{title} {desc}".lower()
                    ads_keywords = [
                        "meta", "facebook", "ads", "advertising", "audience", "creative", "campaign",
                        "cpm", "ctr", "cpa", "roas", "pixel", "capi", "conversion", "budget", "bidding",
                        "advantage", "attribution", "algorithm", "leads", "ecommerce", "tiktok",
                    ]
                    if any(k in combined_text for k in ads_keywords):
                        collected.append({
                            "source_name": src["name"],
                            "authority_focus": src["authority_focus"],
                            "default_pillar": src["pillar"],
                            "title": title,
                            "link": link,
                            "summary": desc[:400],
                            "pub_date": pub_date,
                        })
        except Exception as e:
            print(f"[thuvienads_curator rss] Lỗi quét nguồn {src['name']}: {e}", file=sys.stderr)

    return collected


def scan_ads_trend_radar(pillar: str) -> Optional[Dict[str, Any]]:
    """Dùng Grok Live Search quét xu hướng thuật toán và thị trường Facebook Ads mới nhất trên X và Web."""
    try:
        import grok_engine
        p_info = PILLAR_META.get(pillar, PILLAR_META["radar_thuat_toan"])
        query_kw = p_info.get("radar_keywords", "thuật toán Facebook Ads 2026")

        prompt = (
            f"Hãy dùng công cụ tìm kiếm thời gian thực trên X (Twitter), Reddit (r/FacebookAds) và Web để tìm 1 phát hiện kỹ thuật, cập nhật thuật toán, hoặc xu hướng chi phí quảng cáo mới nhất về: {query_kw}.\n"
            f"Yêu cầu:\n"
            f"1. Xác định đúng điểm nghẽn thực tế của nhà quảng cáo (ví dụ: bão quét tài khoản, CPM nhảy vọt, lỗi phân bổ CAPI, Advantage+ không kiểm soát được tệp, cách vít ngân sách không vỡ máy học).\n"
            f"2. Trả về kết quả dưới dạng JSON hợp lệ duy nhất:\n"
            f'{{"topic": "Tên chủ đề kỹ thuật 5-8 từ", "pain_point": "Điểm nghẽn hoặc lỗi sai kỹ thuật thường gặp", "source_name": "Cộng đồng X / Reddit / Meta Engineer", "key_insight": "Nguyên lý giải quyết cốt lõi và số liệu đối chuẩn 2-3 câu", "benchmark_metric": "Chỉ số đo lường hoặc công thức cụ thể"}}\n'
            f"Chỉ trả về JSON, không kèm lời giải thích."
        )

        res = grok_engine.grok_live_search(prompt, timeout=40)
        content = (res.get("content") or "").strip()
        m = re.search(r"\{.*?\}", content, flags=re.DOTALL)
        if m:
            data = json.loads(m.group(0))
            if isinstance(data, dict) and data.get("topic"):
                return data
    except Exception as e:
        print(f"[thuvienads_curator radar] {e}", file=sys.stderr)
    return None


def generate_thuvienads_post_content(
    pillar: str,
    source_item: Optional[Dict[str, Any]] = None,
    trend_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Sinh nội dung bài viết chuyên sâu về Facebook Ads chất lượng cao, chuẩn số liệu, không văn mẫu AI."""
    import grok_engine

    p_info = PILLAR_META.get(pillar, PILLAR_META["radar_thuat_toan"])
    pil_name = p_info["name"]
    target_url = f"{WEBSITE_URL}{p_info['url_slug']}?utm_source=fb_thuvienads&utm_medium=top_comment&utm_campaign=ads_hub_{pillar}"
    hashtags = p_info["hashtags"]

    intel_context = ""
    if source_item:
        intel_context += (
            f"HỌC LIỆU / TIN TỨC GỐC TỪ NGUỒN QUỐC TẾ UY TÍN:\n"
            f"- Đơn vị: {source_item.get('source_name')} ({source_item.get('authority_focus')})\n"
            f"- Tiêu đề bài viết: {source_item.get('title')}\n"
            f"- Tóm tắt nội dung: {source_item.get('summary')}\n"
            f"- Link nguồn: {source_item.get('link')}\n\n"
        )
    if trend_data:
        intel_context += (
            f"XU HƯỚNG NÓNG TỪ X & WEB RADAR:\n"
            f"- Chủ đề: {trend_data.get('topic')}\n"
            f"- Điểm nghẽn thực tế: {trend_data.get('pain_point')}\n"
            f"- Giải pháp cốt lõi: {trend_data.get('key_insight')}\n"
            f"- Chỉ số đối chuẩn: {trend_data.get('benchmark_metric')}\n\n"
        )

    system_prompt = (
        "Bạn là Giám đốc Phân tích Dữ liệu Quảng cáo (Head of Performance Marketing & Ads Data Analytics) của Thư Viện Ads (thuvienads.com) - trực thuộc Nova.\n"
        "Phong cách viết: Chuyên nghiệp, sắc bén, dựa trên dữ liệu và bài toán kinh tế đơn vị (Unit Economics), không sáo rỗng, giải thích cặn kẽ thuật toán Meta và đưa ra giải pháp kỹ thuật thao tác được ngay trong Ads Manager.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. TUYỆT ĐỐI KHÔNG dùng dấu sao (*) hoặc (**) để in đậm. TUYỆT ĐỐI KHÔNG dùng dấu backtick (`).\n"
        "2. Định dạng các ý và đoạn văn bằng hệ icon đầu câu chuyên nghiệp: ⚡, 📊, 💡, 🎯, 📌, 👉.\n"
        "3. Tuyến bài gồm 5 phần phân minh rõ ràng:\n"
        "   - Phần 1 (Hook kỹ thuật): Nêu thẳng nghịch lý hoặc cảnh báo khiến nhà quảng cáo giật mình (ví dụ: tại sao chi tiêu nhiều hơn nhưng CPA lại đắt gấp đôi do Breakdown Effect, vì sao nhóm 0 mess vẫn cắn tiền).\n"
        "   - Phần 2 (Giải phẫu nguyên lý thuật toán): Bóc tách cơ chế máy học của Meta Andromeda, công thức đấu giá Total Value, cửa sổ phân bổ Attribution, hoặc bộ lọc CAPI.\n"
        "   - Phần 3 (Giải pháp hành động 3-4 bước): Các bước thiết lập trực tiếp trong Trình quản lý quảng cáo (Ads Manager) hoặc cài đặt Event Match Quality.\n"
        "   - Phần 4 (Bảng chỉ số đối chuẩn Benchmark): Cung cấp con số định lượng thực tế (CPM, CTR, CPR, ROAS hòa vốn, tỷ lệ chốt đơn).\n"
        "   - Phần 5 (Lời bình & Hướng dẫn nhận tài liệu): Nhắc người đọc xem thêm bài phân tích chi tiết và tải Bảng Benchmark tại đường link đính kèm dưới Top Comment.\n"
    )

    user_prompt = (
        f"Hãy viết một bài phân tích chuyên sâu cho Fanpage Thư Viện Ads thuộc chuyên mục: {pil_name}.\n"
        f"{intel_context}\n"
        f"Link bài viết trên web: {target_url}\n"
        f"Hashtags kèm theo: {hashtags}\n"
        f"Đầu ra yêu cầu:\n"
        f"Dòng 1: [TEXT HOOK]: Câu Text Hook ngắn gọn 4-8 từ in hoa toàn bộ để vẽ lên ảnh bìa (ví dụ: GIẢI MÃ THUẬT TOÁN META ANDROMEDA 2026)\n"
        f"Dòng 2: [METRICS]: 4 dòng gạch đầu dòng ngắn gọn về chỉ số đo lường (mỗi dòng dưới 50 ký tự, phân cách bằng dấu chấm phẩy) để hiển thị trong bảng dữ liệu của ảnh bìa\n"
        f"Dòng 3 trở đi: Toàn bộ nội dung bài viết hoàn chỉnh (không dấu markdown, dùng icon đầu câu, bố cục thoáng đãng)."
    )

    full_output = grok_engine.call_grok_chat(f"{system_prompt}\n\n{user_prompt}", max_tokens=1900, timeout=50)
    clean_all = clean_anti_ai_text(full_output)

    # 1. Trích xuất Text Hook
    hook_match = re.search(r"\[TEXT HOOK\]:\s*(.*?)(?:\n|$)", clean_all, flags=re.IGNORECASE)
    if hook_match:
        hook_text = hook_match.group(1).strip()
        clean_all = clean_all.replace(hook_match.group(0), "").strip()
    else:
        first_line = clean_all.splitlines()[0] if clean_all else ""
        if len(first_line) < 60 and not first_line.startswith(("⚡", "📊", "👉", "📌")):
            hook_text = first_line.strip()
            clean_all = "\n".join(clean_all.splitlines()[1:]).strip()
        else:
            hook_text = p_info["default_hook"]

    hook_text = re.sub(r"[^\w\s\u00C0-\u1EF9]", "", hook_text).strip().upper()
    if len(hook_text) < 10:
        hook_text = p_info["default_hook"]

    # 2. Trích xuất Metrics List cho Data Card
    metrics_list = p_info.get("sample_metrics", [])
    metrics_match = re.search(r"\[METRICS\]:\s*(.*?)(?:\n|$)", clean_all, flags=re.IGNORECASE)
    if metrics_match:
        m_raw = metrics_match.group(1).strip()
        clean_all = clean_all.replace(metrics_match.group(0), "").strip()
        parsed_m = [item.strip() for item in m_raw.split(";") if item.strip()]
        if len(parsed_m) >= 3:
            metrics_list = parsed_m[:4]

    body_caption = clean_all.strip()

    # Đảm bảo bài viết có CTA rõ ràng hướng về Top Comment và Website
    cta_line = (
        f"\n\n👉 Chi tiết tài liệu kỹ thuật, bộ công thức tính ROAS và Bảng Benchmark chi phí Ads 24 ngành hàng đã được ghim trực tiếp ở TOP COMMENT bên dưới bài viết này!\n\n"
        f"🌐 Khám phá hệ thống kiến thức thực chiến tại: {target_url}\n\n"
        f"{hashtags}"
    )
    if WEBSITE_URL not in body_caption:
        body_caption += cta_line

    # Soạn nội dung Top Comment có chứa link kèm UTM tracking và câu hỏi gợi mở thảo luận kèm mời vào nhóm Zalo VIP
    zalo_vip_link = "https://zalo.me/g/rbrcyp644?utm_source=fb_thuvienads&utm_medium=top_comment&utm_campaign=growth_flywheel"
    top_comment_msg = (
        f"👉 Xem bài phân tích kỹ thuật chi tiết, tải trọn bộ Bảng Benchmark 24 ngành hàng và công cụ tính Điểm hòa vốn ROAS miễn phí tại: {target_url}\n\n"
        f"👥 Gia nhập Nhóm Zalo VIP Học Viên & Chủ Doanh Nghiệp (650+ thành viên) để nhận Value Drop & cập nhật thuật toán mỗi ngày cùng Sếp Nam: {zalo_vip_link}\n\n"
        f"💬 Anh em đang triển khai quảng cáo ở ngành hàng nào và gặp vướng mắc gì về giá thầu / tài khoản? Hãy để lại bình luận bên dưới để cùng đội ngũ chuyên gia Thư Viện Ads mổ xẻ nhé!"
    )

    return {
        "pillar": pillar,
        "pillar_name": pil_name,
        "hook_text": hook_text,
        "metrics_list": metrics_list,
        "caption": body_caption,
        "target_url": target_url,
        "top_comment_msg": top_comment_msg,
        "source_used": source_item.get("link") if source_item else None,
    }


def draw_thuvienads_visual_card(
    hook_text: str,
    pillar: str,
    output_path: Path,
    metrics_list: Optional[List[str]] = None,
) -> bool:
    """Tạo ảnh bìa vuông 1200x1200 chuẩn nhận diện Thư Viện Ads (Midnight Navy, Electric Cyan & Amber Gold)."""
    try:
        from PIL import Image, ImageDraw, ImageFont

        output_path.parent.mkdir(parents=True, exist_ok=True)
        w, h = 1200, 1200
        img = Image.new("RGB", (w, h), (6, 11, 25))
        draw = ImageDraw.Draw(img)

        # 1. Gradient nền: Deep Midnight Navy to Dark Slate Blue
        for y in range(h):
            ratio = y / h
            r_c = int(6 + ratio * (14 - 6))
            g_c = int(11 + ratio * (25 - 11))
            b_c = int(25 + ratio * (55 - 25))
            draw.line([(0, y), (w, y)], fill=(r_c, g_c, b_c))

        # 2. Họa tiết viền bo góc phát sáng đôi (Electric Cyan & Amber Gold)
        draw.rounded_rectangle((40, 40, w - 40, h - 40), radius=32, outline=(0, 229, 255), width=3)
        draw.rounded_rectangle((50, 50, w - 50, h - 50), radius=26, outline=(251, 191, 36), width=1)

        # 3. Phông chữ Be Vietnam Pro chuẩn tiếng Việt
        font_dir = DATA_DIR / "fonts"
        f_bold_path = font_dir / "BeVietnamPro-Bold.ttf"
        f_semi_path = font_dir / "BeVietnamPro-SemiBold.ttf"
        f_med_path = font_dir / "BeVietnamPro-Medium.ttf"

        f_pill = ImageFont.truetype(str(f_bold_path), 22) if f_bold_path.exists() else ImageFont.load_default()
        f_hook = ImageFont.truetype(str(f_bold_path), 48) if f_bold_path.exists() else ImageFont.load_default()
        f_sub = ImageFont.truetype(str(f_semi_path), 26) if f_semi_path.exists() else ImageFont.load_default()
        f_body = ImageFont.truetype(str(f_med_path), 23) if f_med_path.exists() else ImageFont.load_default()
        f_foot = ImageFont.truetype(str(f_bold_path), 26) if f_bold_path.exists() else ImageFont.load_default()

        p_info = PILLAR_META.get(pillar, PILLAR_META["radar_thuat_toan"])
        badge_text = p_info.get("badge_text", "THƯ VIỆN ADS  •  BENCHMARK & DATA")

        # 4. Top Badge: Pill nhãn chuyên mục (Electric Cyan background with Dark Navy text)
        b_bbox = draw.textbbox((0, 0), badge_text, font=f_pill)
        b_w = b_bbox[2] - b_bbox[0] + 48
        b_h = 48
        b_x = (w - b_w) // 2
        b_y = 90
        draw.rounded_rectangle((b_x, b_y, b_x + b_w, b_y + b_h), radius=24, fill=(0, 229, 255))
        draw.text((b_x + 24, b_y + 11), badge_text, font=f_pill, fill=(6, 11, 25))

        # 5. Khối Text Hook chính giữa (In hoa, tự động xuống dòng cân đối)
        words = hook_text.upper().split()
        hook_lines: List[str] = []
        cur_line: List[str] = []
        for wd in words:
            test = " ".join(cur_line + [wd])
            bbox = draw.textbbox((0, 0), test, font=f_hook)
            if (bbox[2] - bbox[0]) <= 1020:
                cur_line.append(wd)
            else:
                if cur_line:
                    hook_lines.append(" ".join(cur_line))
                cur_line = [wd]
        if cur_line:
            hook_lines.append(" ".join(cur_line))

        start_y = 210
        line_height = 68
        for idx, line_str in enumerate(hook_lines[:4]):
            l_bbox = draw.textbbox((0, 0), line_str, font=f_hook)
            l_w = l_bbox[2] - l_bbox[0]
            l_x = (w - l_w) // 2
            # Đổ bóng nhẹ cho chữ
            draw.text((l_x + 2, start_y + idx * line_height + 2), line_str, font=f_hook, fill=(0, 0, 0))
            # Dòng cuối in màu vàng ánh kim (Amber Gold), các dòng trên màu trắng sáng
            text_color = (251, 191, 36) if idx == len(hook_lines[:4]) - 1 else (255, 255, 255)
            draw.text((l_x, start_y + idx * line_height), line_str, font=f_hook, fill=text_color)

        # 6. Khung trung tâm mô phỏng Performance Ads Analytics Dashboard (Glassmorphism card)
        card_top = start_y + len(hook_lines[:4]) * line_height + 35
        card_bottom = h - 200
        draw.rounded_rectangle((90, card_top, w - 90, card_bottom), radius=22, fill=(14, 25, 54), outline=(0, 229, 255), width=2)

        # Thanh tiêu đề thẻ (Card Title Bar)
        draw.rounded_rectangle((90, card_top, w - 90, card_top + 54), radius=22, fill=(8, 16, 38))
        draw.rectangle((90, card_top + 34, w - 90, card_top + 54), fill=(8, 16, 38))

        # 3 nút điều khiển window (Cyan, Amber, Green)
        draw.ellipse((120, card_top + 20, 134, card_top + 34), fill=(0, 229, 255))
        draw.ellipse((144, card_top + 20, 158, card_top + 34), fill=(251, 191, 36))
        draw.ellipse((168, card_top + 20, 182, card_top + 34), fill=(16, 185, 129))

        card_title = p_info.get("data_card_title", "META ADS BENCHMARK & PERFORMANCE DATA")
        draw.text((200, card_top + 16), card_title, font=f_pill, fill=(148, 163, 184))

        # Nội dung bên trong thẻ Glassmorphism: 4 metrics/takeaways
        actual_metrics = metrics_list or p_info.get("sample_metrics", [])
        bullet_y = card_top + 76
        for m_item in actual_metrics[:4]:
            # Đảm bảo ký tự đầu có icon
            line_str = m_item.strip()
            draw.text((125, bullet_y), line_str, font=f_body, fill=(226, 232, 240))
            bullet_y += 50

        # 7. Khối Footer nhận diện thương hiệu
        foot_y = h - 140
        draw.line([(90, foot_y - 20), (w - 90, foot_y - 20)], fill=(75, 85, 99), width=1)

        domain_text = "THUVIENADS.COM"
        dom_bbox = draw.textbbox((0, 0), domain_text, font=f_foot)
        dom_w = dom_bbox[2] - dom_bbox[0]
        draw.text(((w - dom_w) // 2, foot_y), domain_text, font=f_foot, fill=(0, 229, 255))

        tagline = "Cổng Tri Thức & Định Chuẩn Facebook - TikTok Ads Thực Chiến 2026"
        tag_bbox = draw.textbbox((0, 0), tagline, font=f_sub)
        tag_w = tag_bbox[2] - tag_bbox[0]
        draw.text(((w - tag_w) // 2, foot_y + 40), tagline, font=f_sub, fill=(161, 161, 170))

        img.save(str(output_path), "JPEG", quality=95)
        return True
    except Exception as e:
        print(f"[draw_thuvienads_visual_card] {e}", file=sys.stderr)
        return False


def get_thuvienads_access_token() -> Optional[str]:
    """Lấy Page Access Token của Fanpage Thư viện ads siêu chuyển đổi (107785028904651)."""
    try:
        import fb_group_curator
        pid, tok, _, _ = fb_group_curator.get_target_page_token(PAGE_KEY)
        if pid == PAGE_ID and tok:
            return tok
    except Exception:
        pass

    try:
        seeding_file = SERVER_DIR / "fb_seeding_pages.json"
        if seeding_file.exists():
            s_data = json.loads(seeding_file.read_text(encoding="utf-8"))
            for p in s_data.get("pages", []):
                if str(p.get("id") or p.get("page_id")) == PAGE_ID and (p.get("token") or p.get("access_token")):
                    return str(p.get("token") or p.get("access_token"))
    except Exception:
        pass

    return FALLBACK_PAGE_TOKEN


def publish_post_to_thuvienads_page(
    caption: str,
    photo_path: Path,
) -> Dict[str, Any]:
    """Xuất bản bài viết kèm ảnh lên Fanpage Thư Viện Ads qua Meta Graph API v21.0."""
    token = get_thuvienads_access_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy Page Access Token của Fanpage Thư Viện Ads!"}

    if not photo_path.exists():
        return {"ok": False, "error": f"Không tìm thấy file ảnh {photo_path}!"}

    url = f"https://graph.facebook.com/v21.0/{PAGE_ID}/photos"
    data = {
        "access_token": token,
        "caption": caption,
    }

    try:
        with httpx.Client(timeout=60, trust_env=False) as client:
            with open(photo_path, "rb") as f:
                files = {"source": (photo_path.name, f, "image/jpeg")}
                resp = client.post(url, data=data, files=files)

        res_json = resp.json()
        if resp.status_code == 200 and res_json.get("id"):
            photo_id = str(res_json["id"])
            post_id = str(res_json.get("post_id") or photo_id)
            fb_url = f"https://www.facebook.com/{PAGE_ID}/posts/{post_id}"
            return {
                "ok": True,
                "photo_id": photo_id,
                "post_id": post_id,
                "url": fb_url,
            }
        else:
            err = res_json.get("error", {}).get("message") or str(res_json)
            return {"ok": False, "error": f"Meta Graph API error ({resp.status_code}): {err}"}
    except Exception as e:
        return {"ok": False, "error": f"Lỗi kết nối Meta Graph API: {e}"}


def post_top_comment_to_fb_post(
    post_id: str,
    comment_text: str,
) -> Dict[str, Any]:
    """Đăng Top Comment bằng danh nghĩa Admin Page Thư Viện Ads điều hướng traffic về web."""
    token = get_thuvienads_access_token()
    if not token:
        return {"ok": False, "error": "Thiếu token"}

    url = f"https://graph.facebook.com/v21.0/{post_id}/comments"
    data = {
        "access_token": token,
        "message": comment_text,
    }

    try:
        with httpx.Client(timeout=30, trust_env=False) as client:
            resp = client.post(url, data=data)
        res_json = resp.json()
        if resp.status_code == 200 and res_json.get("id"):
            return {"ok": True, "comment_id": res_json["id"]}
        else:
            err = res_json.get("error", {}).get("message") or str(res_json)
            return {"ok": False, "error": err}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def publish_video_to_thuvienads_page(
    caption: str,
    video_path: Path,
    title: str = "",
) -> Dict[str, Any]:
    """Xuất bản Video Reels lên Fanpage Thư Viện Ads qua Meta Graph Video API v21.0."""
    token = get_thuvienads_access_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy Page Access Token của Fanpage Thư Viện Ads!"}

    if not video_path.exists():
        return {"ok": False, "error": f"Không tìm thấy file video {video_path}!"}

    url = f"https://graph-video.facebook.com/v21.0/{PAGE_ID}/videos"
    data = {
        "access_token": token,
        "description": caption,
    }
    if title:
        data["title"] = title

    try:
        with httpx.Client(timeout=300, trust_env=False) as client:
            with open(video_path, "rb") as f:
                files = {"source": (video_path.name, f, "video/mp4")}
                resp = client.post(url, data=data, files=files)

        res_json = resp.json()
        if resp.status_code == 200 and res_json.get("id"):
            video_id = str(res_json["id"])
            post_id = str(res_json.get("post_id") or video_id)
            fb_url = f"https://www.facebook.com/{PAGE_ID}/videos/{video_id}"
            return {
                "ok": True,
                "video_id": video_id,
                "post_id": post_id,
                "url": fb_url,
            }
        else:
            err = res_json.get("error", {}).get("message") or str(res_json)
            return {"ok": False, "error": f"Meta Graph Video API error ({resp.status_code}): {err}"}
    except Exception as e:
        return {"ok": False, "error": f"Lỗi kết nối Meta Graph Video API: {e}"}


def notify_telegram_published(
    post_info: Dict[str, Any],
    fb_url: str,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> bool:
    """Gửi thông báo xuất bản thành công về Telegram của Sếp Nam."""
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

        pillar_name = post_info.get("pillar_name", "Quảng Cáo Facebook")
        hook_text = post_info.get("hook_text", "")
        post_id = post_info.get("post_id", "")
        now_str = datetime.now().strftime("%H:%M - %d/%m/%Y")
        target_web_url = post_info.get("target_url", WEBSITE_URL)
        media_type = post_info.get("media_type", "photo")
        top_comment_status = post_info.get("top_comment_status", "Đã ghim tự động")

        header_line = "🎉 [XUẤT BẢN THÀNH CÔNG - THƯ VIỆN ADS]"
        format_line = "📌 Định dạng: Visual Card 1200x1200 (Midnight Navy & Electric Cyan)"
        if media_type == "video":
            header_line = "🎬 [XUẤT BẢN VIDEO REELS THÀNH CÔNG - THƯ VIỆN ADS]"
            format_line = "📌 Định dạng: Video Reels 9:16 (Vbee AI Voice + Ken Burns + Studio SFX)"

        msg = (
            f"{header_line}\n\n"
            f"⏰ Thời gian: {now_str}\n"
            f"🏛 Chuyên mục: {pillar_name}\n"
            f"{format_line}\n"
            f"🔑 Mã bài viết: {post_id}\n"
            f"💎 Text Hook: {hook_text}\n"
            f"🔗 Link Facebook: {fb_url}\n"
            f"🌐 Link Website Điều Hướng: {target_web_url}\n"
            f"💬 Top Comment: {top_comment_status}\n\n"
            f"⚡ Hệ thống đã kích hoạt Auto-Seeding 2 chiều nội bộ để đẩy tương tác bài viết."
        )

        url = f"https://api.telegram.org/bot{bot_tok}/sendMessage"
        payload = json.dumps({"chat_id": str(chat_id), "text": msg}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("ok"))
    except Exception as e:
        print(f"[thuvienads_curator notify_telegram] {e}", file=sys.stderr)
        return False


def curate_and_publish_cycle(
    pillar: Optional[str] = None,
    force_publish: bool = False,
    only_new_check: bool = True,
    create_only: bool = False,
) -> Dict[str, Any]:
    """Quy trình trọn vẹn: Quét tin quốc tế/Radar -> Viết bài Anti-AI -> Dựng Visual Card -> Đăng Facebook -> Top Comment -> Seeding -> Báo Telegram."""
    cfg = load_config()
    history = load_history()
    now = datetime.now()

    today_str = now.strftime("%Y-%m-%d")
    today_posts = [p for p in history.get("posts", {}).values() if (p.get("published_at") or "").startswith(today_str)]
    max_kpi = int(cfg.get("daily_kpi_max", 5))
    min_interval = int(cfg.get("min_interval_minutes", 120))

    if only_new_check and not force_publish and not create_only:
        if len(today_posts) >= max_kpi:
            return {"ok": False, "skipped": True, "reason": f"Đã đạt trần KPI ngày ({len(today_posts)}/{max_kpi} bài)."}

        last_pub = history.get("last_published_at")
        if last_pub:
            try:
                dt_last = datetime.fromisoformat(last_pub)
                diff_min = (now - dt_last).total_seconds() / 60
                if diff_min < min_interval:
                    return {"ok": False, "skipped": True, "reason": f"Chưa đủ giãn cách an toàn ({int(diff_min)}/{min_interval} phút)."}
            except Exception:
                pass

    # 1. Chọn trụ cột nội dung
    target_pillar = pillar if (pillar and pillar in PILLAR_META) else pick_next_pillar(history)
    p_info = PILLAR_META[target_pillar]

    # 2. Quét nguồn RSS chuyên gia quốc tế (Jon Loomer, SEJ, Sprout Social...)
    print(f"[thuvienads_curator] Bắt đầu quét nguồn RSS chuyên gia quốc tế cho trụ cột: {target_pillar}...", flush=True)
    rss_items = fetch_authoritative_rss_posts(target_pillar)
    selected_source = rss_items[0] if rss_items else None
    if selected_source:
        print(f"[thuvienads_curator] ✅ Tìm thấy nguồn học liệu quốc tế: {selected_source['source_name']} - {selected_source['title']}", flush=True)

    # 3. Quét Trend Radar thời gian thực
    print(f"[thuvienads_curator] Quét Trend Radar thời gian thực...", flush=True)
    trend_data = scan_ads_trend_radar(target_pillar)

    # 4. Sinh nội dung bài viết chuyên sâu
    print(f"[thuvienads_curator] Đang sinh nội dung bài viết Facebook Ads...", flush=True)
    post_info = generate_thuvienads_post_content(target_pillar, selected_source, trend_data)
    hook_text = (post_info.get("hook_text") or "").strip()
    caption = (post_info.get("caption") or "").strip()
    metrics_list = post_info.get("metrics_list", [])
    top_comment_msg = post_info.get("top_comment_msg", "")

    if not caption or len(caption) < 80:
        return {"ok": False, "skipped": True, "reason": "Chặn đăng bài do nội dung caption sinh ra bị rỗng hoặc quá ngắn."}

    first_line_norm = caption.splitlines()[0].strip().upper() if caption.splitlines() else ""
    hook_norm = hook_text.upper()
    for old_p in history.get("posts", {}).values():
        old_hook = (old_p.get("hook_text") or "").strip().upper()
        old_cap = (old_p.get("caption") or "").strip()
        old_first = old_cap.splitlines()[0].strip().upper() if old_cap.splitlines() else ""
        if (hook_norm and old_hook == hook_norm) or (first_line_norm and old_first == first_line_norm):
            return {
                "ok": False,
                "skipped": True,
                "reason": f"Khóa chặn đăng trùng nội dung đã xuất bản trước đó trên Thư Viện Ads: {hook_text}",
            }

    # 5. Dựng Visual Card 1200x1200
    uid = hashlib.md5(f"ads_{target_pillar}_{int(time.time())}".encode("utf-8")).hexdigest()[:10]
    local_post_id = f"tva_{target_pillar}_{uid}"
    card_path = MEDIA_DIR / f"{local_post_id}.jpg"
    print(f"[thuvienads_curator] Đang vẽ Visual Card 1200x1200 cho {local_post_id}...", flush=True)
    card_ok = draw_thuvienads_visual_card(hook_text, target_pillar, card_path, metrics_list=metrics_list)
    if not card_ok:
        return {"ok": False, "error": "Không thể tạo file ảnh visual card!"}

    # 6. Xuất bản lên Fanpage (nếu auto_publish hoặc force_publish)
    should_publish = not create_only and (force_publish or cfg.get("auto_publish", True))
    if should_publish:
        print(f"[thuvienads_curator] Đang xuất bản lên Fanpage Thư Viện Ads (ID: {PAGE_ID})...", flush=True)
        pub_res = publish_post_to_thuvienads_page(caption, card_path)
        if not pub_res.get("ok"):
            return {"ok": False, "error": pub_res.get("error")}

        fb_post_id = pub_res.get("post_id") or local_post_id
        fb_url = pub_res.get("url") or f"https://www.facebook.com/{PAGE_ID}/posts/{fb_post_id}"
        post_info["post_id"] = fb_post_id
        post_info["media_type"] = "photo"
        post_info["published_at"] = now.isoformat()
        post_info["fb_url"] = fb_url
        post_info["media_path"] = str(card_path.resolve())

        # 7. Tự động đăng Top Comment điều hướng traffic về thuvienads.com
        print(f"[thuvienads_curator] Đang đăng Top Comment điều hướng traffic...", flush=True)
        time.sleep(3)
        comment_res = post_top_comment_to_fb_post(fb_post_id, top_comment_msg)
        if comment_res.get("ok"):
            print(f"[thuvienads_curator] ✅ Đã đăng Top Comment thành công: {comment_res.get('comment_id')}", flush=True)
            post_info["top_comment_id"] = comment_res.get("comment_id")
            post_info["top_comment_status"] = "Đã ghim kèm link web & UTM"
        else:
            print(f"[thuvienads_curator] ⚠️ Lỗi đăng Top Comment: {comment_res.get('error')}", file=sys.stderr, flush=True)
            post_info["top_comment_status"] = f"Lỗi: {comment_res.get('error')}"

        # 8. Lưu lịch sử
        history["posts"][fb_post_id] = post_info
        history["last_published_at"] = now.isoformat()
        if selected_source and selected_source.get("link"):
            if "seen_sources" not in history:
                history["seen_sources"] = []
            history["seen_sources"].append(selected_source["link"])
            history["seen_sources"] = history["seen_sources"][-200:]
        save_history(history)

        # 9. Kích hoạt Auto-Seeding nội bộ
        if cfg.get("auto_seed", True):
            try:
                import fb_seeding
                print(f"[thuvienads_curator] Kích hoạt Auto-Seeding cho post {fb_post_id}...", flush=True)
                fb_seeding.spawn_auto_seeding_background(
                    target_page_id=PAGE_ID,
                    post_api_id=fb_post_id,
                    post_caption=caption,
                    target_page_name=PAGE_NAME,
                )
            except Exception as se:
                print(f"[thuvienads_curator seeding hook] {se}", file=sys.stderr)

        # 10. Báo cáo Telegram Sếp Nam
        notify_telegram_published(post_info, fb_url, chat_id=cfg.get("telegram_chat_id", DEFAULT_TELEGRAM_CHAT_ID))

        return {
            "ok": True,
            "post_id": fb_post_id,
            "pillar": target_pillar,
            "hook_text": hook_text,
            "url": fb_url,
            "top_comment": top_comment_msg,
            "caption": caption[:160] + "...",
        }
    else:
        return {
            "ok": True,
            "preview_only": True,
            "media_type": "photo",
            "pillar": target_pillar,
            "hook_text": hook_text,
            "card_path": str(card_path.resolve()),
            "caption": caption,
            "top_comment": top_comment_msg,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Thư Viện Ads Auto-Curator Daemon")
    parser.add_argument("--radar", action="store_true", help="Quét xu hướng Trend Radar trên X và Web")
    parser.add_argument("--rss", action="store_true", help="Quét bài viết mới từ các trang tin Facebook Ads quốc tế")
    parser.add_argument("--pillar", type=str, choices=list(PILLAR_META.keys()), help="Chỉ định trụ cột nội dung")
    parser.add_argument("--create-only", action="store_true", help="Tạo bài viết và ảnh nhưng không xuất bản")
    parser.add_argument("--publish-now", action="store_true", help="Tạo và xuất bản ngay lập tức bài ảnh lên Fanpage")
    parser.add_argument("--auto-daemon-cycle", action="store_true", help="Chạy chu kỳ daemon tự động định kỳ")
    args = parser.parse_args()

    if args.rss:
        pil = args.pillar
        print(f"=== QUÉT NGUỒN HỌC LIỆU QUỐC TẾ CHO [{pil or 'TẤT CẢ'}] ===")
        items = fetch_authoritative_rss_posts(pil)
        print(f"Tìm thấy {len(items)} bài:")
        for it in items:
            print(f"- [{it['source_name']}] {it['title']} ({it['link']})")
    elif args.radar:
        pil = args.pillar or "radar_thuat_toan"
        print(f"=== QUÉT X TREND RADAR CHO [{pil}] ===")
        res = scan_ads_trend_radar(pil)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.create_only:
        res = curate_and_publish_cycle(pillar=args.pillar, force_publish=False, only_new_check=False, create_only=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.publish_now:
        res = curate_and_publish_cycle(pillar=args.pillar, force_publish=True, only_new_check=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.auto_daemon_cycle:
        res = curate_and_publish_cycle(pillar=args.pillar, force_publish=False, only_new_check=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
