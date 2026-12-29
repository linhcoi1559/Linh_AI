"""
Module Tu Dong San Tin Xu Huong, Bien Tap Master Prompt & Quan Tri Fanpage Thu Vien Prompt
- Fanpage ID: 1492839623905509 (Thu Vien Prompt - thuvienprompt.net)
- Dinh vi: Kho Master Prompt Tieng Viet Thuc Chien 2026, Chuyen sau ChatGPT, Claude 3.7,
  Grok, Midjourney, Flux, Facebook/TikTok Ads, SEO-GEO-AIO va Tu Dong Hoa Doanh Nghiep.
- San luong muc tieu: 4 den 8 bai chat luong cao/ngay chia deu 7 tru cot noi dung.
- Kien truc ky thuat:
  1. X Trend & Social Radar: Quet tin nong thoi gian thuc ve AI Prompting qua Grok Live Search.
  2. Anti-AI Editorial Suite: Loai bo 100% dau markdown *, **, ` va van mau AI sao rong.
  3. Visual Card Studio: Dung anh vuong 1200x1200 gradient tim-teal chuan nhan dien thuvienprompt.net.
  4. Auto-Publishing & 2-Way Seeding: Xuat ban qua Meta Graph API v21.0 va kich hoat dan seeder.
  5. Telegram Notification: Bao cao tien do va link bai viet ve Sep Nam (chat_id: 446161379).
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "thuvienprompt_media"
CONFIG_FILE = SERVER_DIR / "thuvienprompt_curator_config.json"
HISTORY_FILE = SERVER_DIR / "thuvienprompt_curator_history.json"

MEDIA_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SERVER_DIR))

PAGE_ID = "1492839623905509"
PAGE_NAME = "Thư Viện Prompt"
PAGE_KEY = "thuvien_prompt"
WEBSITE_URL = "https://thuvienprompt.net"
DEFAULT_TELEGRAM_CHAT_ID = OWNER_TELEGRAM_ID  # Sep Nam

PILLAR_META: Dict[str, Dict[str, Any]] = {
    "prompt_ads": {
        "name": "Prompt Quảng Cáo Facebook & TikTok Ads",
        "icon": "🎯",
        "url_slug": "/prompt-ads/bo-prompt-viet-quang-cao-facebook-ads-chuyen-doi-cao",
        "radar_keywords": "xu hướng viết prompt Facebook Ads, TikTok Ads GMV Max, hook quảng cáo viral, target tệp khách hàng bằng ChatGPT mới nhất trên X",
        "hashtags": "#ThuVienPrompt #FacebookAds #TikTokAds #MarketingAI #PromptAds #CopywritingAI #NguyenHaiNam",
        "default_hook": "BỘ MASTER PROMPT VIẾT QUẢNG CÁO ADS CHUYỂN ĐỔI CAO",
    },
    "prompt_fanpage": {
        "name": "Prompt Viết Bài Fanpage & Kịch Bản Seeding",
        "icon": "🔥",
        "url_slug": "/prompt-fanpage/bo-prompt-viet-bai-fanpage-anti-ai-xoa-mui-van-mau",
        "radar_keywords": "prompt viết bài fanpage chống văn mẫu AI, kịch bản seeding tranh luận 2 chiều, kế hoạch nội dung 30 ngày cho social media",
        "hashtags": "#ThuVienPrompt #QuanTriFanpage #AntiAI #SeedingFacebook #ContentCreator #ViralMarketing",
        "default_hook": "BỘ PROMPT VIẾT BÀI FANPAGE CHỐNG VĂN MẪU AI",
    },
    "prompt_seo_geo": {
        "name": "Prompt Viết Bài SEO, GEO & AIO Chuẩn 7 Khối",
        "icon": "🌐",
        "url_slug": "/prompt-seo-geo/bo-prompt-viet-bai-seo-geo-aio-chuan-7-khoi-answer-first",
        "radar_keywords": "prompt SEO AIO GEO, tối ưu bài viết được AI Overviews và ChatGPT Perplexity trích dẫn nguồn, topic cluster schema markup",
        "hashtags": "#ThuVienPrompt #SEOAIO #GEO #AIOverviews #ContentSEO #ChatGPTSEO #EntityBuilding",
        "default_hook": "BỘ PROMPT VIẾT BÀI SEO & GEO ĐƯỢC AI TRÍCH DẪN",
    },
    "prompt_sale_cskh": {
        "name": "Prompt Trực Page Chốt Sale & Follow-up CSKH",
        "icon": "💬",
        "url_slug": "/prompt-sale-cskh/bo-prompt-kich-ban-truc-page-chot-don-xu-ly-20-loi-tu-choi",
        "radar_keywords": "kịch bản chốt đơn fanpage Zalo bằng AI, xử lý lời từ chối khách hàng, prompt follow-up 4 chạm nuôi dưỡng khách chưa mua",
        "hashtags": "#ThuVienPrompt #ChotSaleAI #CSKH #ZaloMarketing #KichBanBanHang #TuDongHoaSale",
        "default_hook": "BỘ PROMPT KỊCH BẢN TRỰC PAGE XỬ LÝ 20 LỜI TỪ CHỐI",
    },
    "prompt_video_anh": {
        "name": "Prompt Đạo Diễn Video AI & Ảnh Thương Mại",
        "icon": "🎬",
        "url_slug": "/prompt-video-anh/bo-prompt-dao-dien-video-ai-google-veo-3-kling-seedance",
        "radar_keywords": "prompt Midjourney v7, Flux 1.1 Pro, Google Veo 3 camera movement, Seedance, Kling AI video director prompt tips on X",
        "hashtags": "#ThuVienPrompt #VideoAI #MidjourneyV7 #GoogleVeo #FluxAI #DaoDienVideoAI #StudioAI",
        "default_hook": "BỘ PROMPT ĐẠO DIỄN VIDEO AI & ẢNH STUDIO THƯƠNG MẠI",
    },
    "prompt_ceo_sme": {
        "name": "Prompt Cố Vấn Chiến Lược & Quản Trị SME",
        "icon": "💡",
        "url_slug": "/prompt-ceo-sme/bo-prompt-co-van-chien-luoc-cmo-phan-tich-doi-thu-thi-truong-ngach",
        "radar_keywords": "AI prompt cho CEO SME, cố vấn CMO phân tích đối thủ, tính điểm hòa vốn ROAS, xây dựng KPI OKR tự động bằng LLM",
        "hashtags": "#ThuVienPrompt #QuanTriSME #ChienLuocDoanhNghiep #CMO #CEO #TangTruongKinhDoanh",
        "default_hook": "BỘ PROMPT CỐ VẤN CHIẾN LƯỢC DÀNH CHO CEO & CHỦ SHOP",
    },
    "huong_dan_anti_ai": {
        "name": "Công Thức Master Prompt 6 Tầng Chuẩn Tiếng Việt",
        "icon": "💎",
        "url_slug": "/huong-dan/cong-thuc-viet-master-prompt-6-tang-chuan-tieng-viet-2026",
        "radar_keywords": "kỹ thuật viết prompt chuyên sâu, prompt engineering framework, system prompt, chain of thought tiếng Việt loại bỏ từ ngữ sáo rỗng",
        "hashtags": "#ThuVienPrompt #MasterPrompt #KyThuatPrompt #AntiAIHumanizer #ChatGPT4 #Claude37",
        "default_hook": "CÔNG THỨC MASTER PROMPT 6 TẦNG CHUẨN TIẾNG VIỆT",
    },
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "page_id": PAGE_ID,
    "page_name": PAGE_NAME,
    "daily_kpi_min": 4,
    "daily_kpi_max": 8,
    "min_interval_minutes": 90,
    "telegram_chat_id": DEFAULT_TELEGRAM_CHAT_ID,
    "auto_publish": True,
    "auto_seed": True,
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
        print(f"[thuvienprompt_curator] Lỗi đọc config: {e}", file=sys.stderr)
        return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict[str, Any]) -> bool:
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[thuvienprompt_curator] Lỗi ghi config: {e}", file=sys.stderr)
        return False


def load_history() -> Dict[str, Any]:
    if not HISTORY_FILE.exists():
        initial = {"posts": {}, "last_published_at": None, "seen_trends": []}
        save_history(initial)
        return initial
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[thuvienprompt_curator] Lỗi đọc history: {e}", file=sys.stderr)
        return {"posts": {}, "last_published_at": None, "seen_trends": []}


def save_history(hist: Dict[str, Any]) -> bool:
    try:
        HISTORY_FILE.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[thuvienprompt_curator] Lỗi ghi history: {e}", file=sys.stderr)
        return False


def clean_anti_ai_text(text: str) -> str:
    """Xóa bỏ 100% dấu markdown (*, **, `) và khoảng trắng thừa, chuẩn hóa cho Facebook."""
    if not text:
        return ""
    # Xóa dấu nháy đơn, nháy kép markdown, dấu sao in đậm/nghiêng
    s = re.sub(r"\*{1,3}", "", text)
    s = re.sub(r"`{1,3}", "", s)
    # Xóa lời thoại dẫn nhập thừa
    s = re.sub(r"^(Dưới đây là|Chào bạn|Sau đây là|Tôi xin chia sẻ|Bài viết mẫu:)[^\n]*\n*", "", s, flags=re.IGNORECASE)
    # Chuẩn hóa khoảng trống giữa các đoạn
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

    # Ưu tiên trụ cột có số bài hôm nay ít nhất
    sorted_pillars = sorted(pillar_counts.keys(), key=lambda k: (pillar_counts[k], k))
    return sorted_pillars[0]


def scan_prompt_trend_radar(pillar: str) -> Optional[Dict[str, Any]]:
    """Dùng Grok Live Search quét xu hướng bàn luận thời gian thực trên X và Web."""
    try:
        import grok_engine
        p_info = PILLAR_META.get(pillar, PILLAR_META["prompt_fanpage"])
        query_kw = p_info.get("radar_keywords", "xu hướng prompt AI mới nhất")

        prompt = (
            f"Hãy dùng công cụ tìm kiếm thời gian thực trên X (Twitter) và Web để tìm 1 xu hướng, phát hiện hoặc mẹo thực chiến mới nhất về: {query_kw}.\n"
            f"Yêu cầu:\n"
            f"1. Xác định góc nhìn độc đáo, trúng nỗi đau thực tế của người dùng tiếng Việt (ví dụ: viết bài bị sáo rỗng, quảng cáo đắt, AI không hiểu ngữ cảnh).\n"
            f"2. Trả về kết quả dưới dạng JSON hợp lệ duy nhất:\n"
            f'{{"topic": "Tên chủ đề ngắn gọn 5-8 từ", "pain_point": "Nỗi đau hoặc lỗi sai thường gặp khi ra lệnh cho AI", "trend_source": "X/Twitter hoặc cộng đồng AI", "key_insight": "Nguyên lý giải quyết triệt để 2-3 câu"}}\n'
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
        print(f"[thuvienprompt_curator radar] {e}", file=sys.stderr)
    return None


def generate_prompt_post_content(pillar: str, trend_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Sinh nội dung bài viết Master Prompt thực chiến chất lượng cao bằng Grok."""
    import grok_engine

    p_info = PILLAR_META.get(pillar, PILLAR_META["prompt_fanpage"])
    pil_name = p_info["name"]
    target_url = f"{WEBSITE_URL}{p_info['url_slug']}?utm_source=facebook&utm_medium=fanpage&utm_campaign=prompt_hub_{pillar}"
    hashtags = p_info["hashtags"]

    topic_context = ""
    if trend_data:
        topic_context = (
            f"Xu hướng nóng vừa quét từ Radar: {trend_data.get('topic')}\n"
            f"Nỗi đau thực tế: {trend_data.get('pain_point')}\n"
            f"Góc nhìn đột phá: {trend_data.get('key_insight')}\n"
        )

    system_prompt = (
        "Bạn là Chuyên gia Prompt Engineering Trưởng kiêm Cố vấn Chiến lược Nội dung của Thư Viện Prompt (thuvienprompt.net) - thuộc Nova.\n"
        "Phong cách viết: Sắc sảo, thực chiến, đĩnh đạc, không sáo rỗng, trực tiếp chỉ ra lỗi sai tư duy và cung cấp giải pháp làm được ngay.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. TUYỆT ĐỐI KHÔNG dùng dấu sao (*) hoặc (**) để in đậm. TUYỆT ĐỐI KHÔNG dùng dấu backtick (`).\n"
        "2. Định dạng các ý và đoạn văn bằng icon đầu câu: 🔥, 📌, 💡, 💎, 👉, 🎯, ⚡.\n"
        "3. Bài viết gồm 5 phần rõ ràng:\n"
        "   - Phần 1 (Hook): Nêu thẳng vấn đề/nghịch lý khiến người đọc giật mình về cách họ đang ra lệnh cho AI.\n"
        "   - Phần 2 (Phân tích lỗi sai): Tại sao prompt ngắn 1 dòng hay prompt chung chung lại cho ra kết quả dở tệ.\n"
        "   - Phần 3 (Master Prompt mẫu): Cung cấp nguyên văn 1 câu lệnh Master Prompt hoàn chỉnh có cấu trúc đa tầng (Bối cảnh, Vai trò, Nhiệm vụ, Rào cản cấm, Biến số [Tên sản phẩm], [Khách hàng mục tiêu]).\n"
        "   - Phần 4 (Lời khuyên thực chiến): Cách tinh chỉnh kết quả đầu ra.\n"
        "   - Phần 5 (Kêu gọi hành động CTA): Dẫn link tương tác để người đọc trải nghiệm Bộ Điền Biến Số Tự Động 1-Chạm và tải hơn 500+ Master Prompts trên thuvienprompt.net.\n"
    )

    user_prompt = (
        f"Hãy viết một bài đăng Fanpage hoàn chỉnh cho chuyên mục: {pil_name}.\n"
        f"{topic_context}\n"
        f"Link bài viết trên web: {target_url}\n"
        f"Hashtags kèm theo: {hashtags}\n"
        f"Đầu ra yêu cầu:\n"
        f"Dòng 1: [TEXT HOOK]: Câu Text Hook ngắn gọn 4-8 từ in hoa toàn bộ để vẽ lên ảnh bìa (ví dụ: BỘ PROMPT CHỐNG VĂN MẪU AI 2026)\n"
        f"Dòng 2 trở đi: Toàn bộ nội dung bài viết hoàn chỉnh (không dấu markdown, dùng icon đầu câu)."
    )

    full_output = grok_engine.call_grok_chat(f"{system_prompt}\n\n{user_prompt}", max_tokens=1800, timeout=50)
    clean_all = clean_anti_ai_text(full_output)

    hook_match = re.search(r"\[TEXT HOOK\]:\s*(.*?)(?:\n|$)", clean_all, flags=re.IGNORECASE)
    if hook_match:
        hook_text = hook_match.group(1).strip()
        body_caption = clean_all.replace(hook_match.group(0), "").strip()
    else:
        first_line = clean_all.splitlines()[0] if clean_all else ""
        if len(first_line) < 60 and not first_line.startswith(("🔥", "📌", "👉")):
            hook_text = first_line.strip()
            body_caption = "\n".join(clean_all.splitlines()[1:]).strip()
        else:
            hook_text = p_info["default_hook"]
            body_caption = clean_all

    hook_text = re.sub(r"[^\w\s\u00C0-\u1EF9]", "", hook_text).strip().upper()
    if len(hook_text) < 10:
        hook_text = p_info["default_hook"]

    # Đảm bảo cuối bài có link CTA và hashtags nếu LLM quên
    if WEBSITE_URL not in body_caption:
        body_caption += f"\n\n👉 Khám phá và sử dụng miễn phí Bộ Điền Biến Số 1-Chạm cho 500+ câu lệnh Master Prompt tại: {target_url}\n\n{hashtags}"

    return {
        "pillar": pillar,
        "pillar_name": pil_name,
        "hook_text": hook_text,
        "caption": body_caption,
        "target_url": target_url,
    }


def draw_thuvienprompt_visual_card(
    hook_text: str,
    pillar_name: str,
    output_path: Path,
    subtitle: str = "THƯ VIỆN 500+ MASTER PROMPTS THỰC CHIẾN 2026",
) -> bool:
    """Tạo ảnh bìa vuông 1200x1200 chuẩn nhận diện ThuVienPrompt.net (Deep Violet & Vibrant Teal)."""
    try:
        from PIL import Image, ImageDraw, ImageFont

        output_path.parent.mkdir(parents=True, exist_ok=True)
        w, h = 1200, 1200
        img = Image.new("RGB", (w, h), (24, 24, 27))
        draw = ImageDraw.Draw(img)

        # 1. Gradient nền: Deep violet to dark navy
        for y in range(h):
            ratio = y / h
            r_c = int(24 + ratio * (15 - 24))
            g_c = int(20 + ratio * (23 - 20))
            b_c = int(45 + ratio * (50 - 45))
            draw.line([(0, y), (w, y)], fill=(r_c, g_c, b_c))

        # 2. Họa tiết viền bo góc phát sáng đôi (Neon Violet & Teal)
        draw.rounded_rectangle((40, 40, w - 40, h - 40), radius=32, outline=(124, 58, 237), width=3)
        draw.rounded_rectangle((50, 50, w - 50, h - 50), radius=26, outline=(13, 148, 136), width=1)

        # 3. Phông chữ Be Vietnam Pro chuẩn tiếng Việt
        font_dir = DATA_DIR / "fonts"
        f_bold_path = font_dir / "BeVietnamPro-Bold.ttf"
        f_semi_path = font_dir / "BeVietnamPro-SemiBold.ttf"
        f_med_path = font_dir / "BeVietnamPro-Medium.ttf"

        f_pill = ImageFont.truetype(str(f_bold_path), 22) if f_bold_path.exists() else ImageFont.load_default()
        f_hook = ImageFont.truetype(str(f_bold_path), 50) if f_bold_path.exists() else ImageFont.load_default()
        f_sub = ImageFont.truetype(str(f_semi_path), 28) if f_semi_path.exists() else ImageFont.load_default()
        f_body = ImageFont.truetype(str(f_med_path), 24) if f_med_path.exists() else ImageFont.load_default()
        f_foot = ImageFont.truetype(str(f_bold_path), 26) if f_bold_path.exists() else ImageFont.load_default()

        # 4. Top Badge: Pill nhãn chuyên mục
        badge_text = f"THƯ VIỆN PROMPT  •  {pillar_name.upper()}"
        b_bbox = draw.textbbox((0, 0), badge_text, font=f_pill)
        b_w = b_bbox[2] - b_bbox[0] + 48
        b_h = 48
        b_x = (w - b_w) // 2
        b_y = 90
        draw.rounded_rectangle((b_x, b_y, b_x + b_w, b_y + b_h), radius=24, fill=(124, 58, 237))
        draw.text((b_x + 24, b_y + 11), badge_text, font=f_pill, fill=(255, 255, 255))

        # 5. Khối Text Hook chính giữa (In hoa, tự động xuống dòng cân đối)
        words = hook_text.upper().split()
        hook_lines: List[str] = []
        cur_line: List[str] = []
        for wd in words:
            test = " ".join(cur_line + [wd])
            bbox = draw.textbbox((0, 0), test, font=f_hook)
            if (bbox[2] - bbox[0]) <= 1000:
                cur_line.append(wd)
            else:
                if cur_line:
                    hook_lines.append(" ".join(cur_line))
                cur_line = [wd]
        if cur_line:
            hook_lines.append(" ".join(cur_line))

        # Vẽ từng dòng Text Hook với màu vàng ánh kim hoặc trắng tinh
        start_y = 220
        line_height = 70
        for idx, line_str in enumerate(hook_lines[:4]):
            l_bbox = draw.textbbox((0, 0), line_str, font=f_hook)
            l_w = l_bbox[2] - l_bbox[0]
            l_x = (w - l_w) // 2
            # Đổ bóng nhẹ cho chữ
            draw.text((l_x + 2, start_y + idx * line_height + 2), line_str, font=f_hook, fill=(0, 0, 0))
            draw.text((l_x, start_y + idx * line_height), line_str, font=f_hook, fill=(255, 255, 255))

        # 6. Khung trung tâm mô phỏng Workspace Prompt (Glassmorphism dark card)
        card_top = start_y + len(hook_lines[:4]) * line_height + 40
        card_bottom = h - 210
        draw.rounded_rectangle((90, card_top, w - 90, card_bottom), radius=20, fill=(30, 27, 75), outline=(13, 148, 136), width=2)

        # Thanh tiêu đề thẻ (Card Title Bar)
        draw.rounded_rectangle((90, card_top, w - 90, card_top + 54), radius=20, fill=(15, 23, 42))
        draw.rectangle((90, card_top + 34, w - 90, card_top + 54), fill=(15, 23, 42))
        # 3 nút điều khiển window (macOS style: red, yellow, green)
        draw.ellipse((120, card_top + 20, 134, card_top + 34), fill=(239, 68, 68))
        draw.ellipse((144, card_top + 20, 158, card_top + 34), fill=(245, 158, 11))
        draw.ellipse((168, card_top + 20, 182, card_top + 34), fill=(16, 185, 129))
        draw.text((200, card_top + 16), "MASTER PROMPT 6-LAYER FRAMEWORK", font=f_pill, fill=(148, 163, 184))

        # Nội dung bên trong thẻ Glassmorphism
        bullet_y = card_top + 80
        bullets = [
            "⚡ Tích hợp Bộ Điền Biến Số 1-Chạm (Tên SP, Khách hàng, USP)",
            "🛡 Bộ Lọc Khử Sạch 100% Văn Mẫu AI & Từ Ngữ Sáo Rỗng",
            "🎯 Tối ưu riêng cho ChatGPT, Claude 3.7, Grok, Midjourney & Veo 3",
            "💎 Bản quyền công thức thuộc Hệ sinh thái Nova",
        ]
        for b_item in bullets:
            draw.text((130, bullet_y), b_item, font=f_body, fill=(226, 232, 240))
            bullet_y += 52

        # 7. Khối Footer nhận diện thương hiệu
        foot_y = h - 140
        draw.line([(90, foot_y - 20), (w - 90, foot_y - 20)], fill=(75, 85, 99), width=1)

        domain_text = "THUVIENPROMPT.NET"
        dom_bbox = draw.textbbox((0, 0), domain_text, font=f_foot)
        dom_w = dom_bbox[2] - dom_bbox[0]
        draw.text(((w - dom_w) // 2, foot_y), domain_text, font=f_foot, fill=(45, 212, 191))

        tagline = "Kho Master Prompt Tiếng Việt Thực Chiến & Điền Biến Tự Động"
        tag_bbox = draw.textbbox((0, 0), tagline, font=f_sub)
        tag_w = tag_bbox[2] - tag_bbox[0]
        draw.text(((w - tag_w) // 2, foot_y + 40), tagline, font=f_sub, fill=(161, 161, 170))

        img.save(str(output_path), "JPEG", quality=95)
        return True
    except Exception as e:
        print(f"[draw_thuvienprompt_visual_card] {e}", file=sys.stderr)
        return False


def draw_thuvienprompt_software_ui_card(pillar_name: str, hook_text: str, output_path: Path) -> bool:
    """Tạo giao diện Software Code Editor / Prompt IDE (960x680) mô phỏng môi trường Prompt Engineering chuyên nghiệp."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        w, h = 960, 680
        img = Image.new("RGB", (w, h), (15, 17, 26))
        draw = ImageDraw.Draw(img)

        # Editor background
        draw.rectangle([(0, 0), (w, h)], fill=(15, 17, 26))

        # Left sidebar (w: 220)
        draw.rectangle([(0, 0), (220, h)], fill=(11, 13, 20))
        draw.line([(220, 0), (220, h)], fill=(30, 41, 59), width=1)

        font_dir = DATA_DIR / "fonts"
        f_bold = font_dir / "BeVietnamPro-Bold.ttf"
        f_semi = font_dir / "BeVietnamPro-SemiBold.ttf"
        font_b = str(f_bold) if f_bold.exists() else "arialbd.ttf"
        font_s = str(f_semi) if f_semi.exists() else "arial.ttf"

        f_xs = ImageFont.truetype(font_s, 13)
        f_sm = ImageFont.truetype(font_s, 14)
        f_code = ImageFont.truetype(font_s, 15)

        # Sidebar items
        draw.text((20, 18), "EXPLORER", font=f_xs, fill=(100, 116, 139))
        files = [
            ("📁 PROMPTS_2026", (148, 163, 184)),
            ("  📄 master_role.sys", (45, 212, 191)),
            ("  📄 6_layer_chain.ai", (148, 163, 184)),
            ("  📄 anti_slop_rules.md", (148, 163, 184)),
            ("  📄 meta_ads_flow.json", (148, 163, 184)),
            ("⚙️ SETTINGS", (100, 116, 139)),
            ("  ⚡ model: claude-3.7", (168, 85, 247)),
            ("  ⚡ temp: 0.2", (168, 85, 247)),
        ]
        sy = 46
        for f_name, col in files:
            draw.text((20, sy), f_name, font=f_sm, fill=col)
            sy += 28

        # Main Editor area
        # Tab bar
        draw.rectangle([(220, 0), (w, 36)], fill=(18, 20, 31))
        draw.line([(220, 36), (w, 36)], fill=(30, 41, 59), width=1)
        draw.rectangle([(220, 0), (440, 36)], fill=(15, 17, 26))
        draw.line([(440, 0), (440, 36)], fill=(30, 41, 59), width=1)
        draw.text((238, 9), "📄 master_role.sys  ×", font=f_sm, fill=(45, 212, 191))

        # Editor Code lines
        code_lines = [
            (1, "// 1. SYSTEM ROLE & PERSONA DEFINITION", (100, 116, 139)),
            (2, f"# ROLE: Chuyên gia Prompt Architecture - {pillar_name[:24]}", (244, 114, 182)),
            (3, "# CONTEXT: SME & Doanh nghiệp Việt thực chiến 2026", (148, 163, 184)),
            (4, "", (148, 163, 184)),
            (5, "// 2. SIX-LAYER MASTER PROMPT ARCHITECTURE", (100, 116, 139)),
            (6, "def execute_master_prompt(user_intent, context):", (56, 189, 248)),
            (7, "    layer_1 = define_expert_identity(domain=context)", (253, 186, 116)),
            (8, "    layer_2 = inject_anti_ai_constraints(zero_slop=True)", (45, 212, 191)),
            (9, "    layer_3 = inject_dynamic_variables({intent, audience})", (253, 186, 116)),
            (10, "    layer_4 = structure_few_shot_examples(vietnamese=True)", (253, 186, 116)),
            (11, "    layer_5 = enforce_chain_of_thought_reasoning()", (168, 85, 247)),
            (12, "    layer_6 = validate_actionable_output_schema()", (56, 189, 248)),
            (13, "    return render_ready_to_use_prompt()", (74, 222, 128)),
            (14, "", (148, 163, 184)),
            (15, "// STATUS: 100% PRODUCTION READY | thuvienprompt.net", (45, 212, 191)),
        ]

        cy = 50
        for l_num, code_txt, col in code_lines:
            draw.text((235, cy), str(l_num).rjust(2), font=f_code, fill=(71, 85, 105))
            draw.text((270, cy), code_txt, font=f_code, fill=col)
            cy += 34

        # Bottom status bar
        draw.rectangle([(220, h - 28), (w, h)], fill=(13, 148, 136))
        draw.text((235, h - 22), "UTF-8   •   Python / SystemPrompt   •   thuvienprompt.net   •   100% Verified", font=f_xs, fill=(255, 255, 255))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(output_path), "PNG")
        return output_path.exists()
    except Exception as e:
        print(f"[draw_thuvienprompt_software_ui_card] {e}", file=sys.stderr)
        return False


def get_thuvienprompt_access_token() -> Optional[str]:
    """Lấy Page Access Token của Fanpage Thư Viện Prompt (1492839623905509)."""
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
    return None


def publish_post_to_thuvienprompt_page(
    caption: str,
    photo_path: Path,
) -> Dict[str, Any]:
    """Xuất bản bài viết kèm ảnh lên Fanpage Thư Viện Prompt qua Meta Graph API v21.0."""
    token = get_thuvienprompt_access_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy Page Access Token của Fanpage Thư Viện Prompt!"}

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


REEL_FRAME_PATH = DATA_DIR / "thuvienprompt_frame_reel_1080x1920.png"


def clean_hook_text_no_markdown(text: str) -> str:
    """Xóa sạch các ký tự markdown *, **, `, và các dấu gạch ngang bất thường."""
    if not text:
        return ""
    s = str(text).replace("**", "").replace("*", "").replace("`", "").replace("—", "-").replace("–", "-")
    return s.strip()


def split_text_balanced(text: str) -> tuple[str, str]:
    """Chia văn bản thành 2 nửa cân đối số từ."""
    words = text.split()
    if len(words) <= 1:
        return text, ""
    mid = len(words) // 2
    return " ".join(words[:mid]), " ".join(words[mid:])


def ensure_thuvienprompt_reel_frame() -> Path:
    """Đảm bảo file frame thương hiệu 1080x1920 chuẩn Thư Viện Prompt luôn sẵn sàng (Mobile Safe Zone Optimized)."""
    from PIL import Image, ImageDraw, ImageFont
    w, h = 1080, 1920
    frame = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame)

    font_dir = DATA_DIR / "fonts"
    f_bold = font_dir / "BeVietnamPro-Bold.ttf"
    f_semi = font_dir / "BeVietnamPro-SemiBold.ttf"
    font_b = str(f_bold) if f_bold.exists() else "arialbd.ttf"
    font_s = str(f_semi) if f_semi.exists() else "arial.ttf"

    # Top Safe Zone Brand Pill (Y: 230 -> 266, hoàn toàn dưới status bar và header Facebook)
    f_tag = ImageFont.truetype(font_b, 17)
    tag_txt = "THƯ VIỆN PROMPT  •  KHO MASTER PROMPTS 2026"
    tb = draw.textbbox((0, 0), tag_txt, font=f_tag)
    tw = tb[2] - tb[0]
    pill_w = tw + 44
    draw.rounded_rectangle([((w - pill_w) // 2, 230), ((w + pill_w) // 2, 266)], radius=14, fill=(24, 26, 40, 245), outline=(45, 212, 191, 255), width=1)
    draw.text(((w - tw) // 2, 237), tag_txt, font=f_tag, fill=(45, 212, 191, 255))

    # Bottom Subtle Watermark (Y: 1355 -> 1385, trên vùng caption Facebook)
    f_foot = ImageFont.truetype(font_s, 19)
    foot_txt = "thuvienprompt.net  •  Phòng Tự Động Hóa AI Doanh Nghiệp"
    fb = draw.textbbox((0, 0), foot_txt, font=f_foot)
    draw.text(((w - (fb[2] - fb[0])) // 2, 1360), foot_txt, font=f_foot, fill=(148, 163, 184, 230))

    REEL_FRAME_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame.save(str(REEL_FRAME_PATH), "PNG")
    return REEL_FRAME_PATH


def render_thuvienprompt_reel_frame_with_hook(hook_text: str, out_path: Path) -> bool:
    """Tạo frame overlay dọc 1080x1920 Thư Viện Prompt có gắn Text Hook in hoa căn giữa cân đối ở Top Safe Zone."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        ensure_thuvienprompt_reel_frame()
        if not REEL_FRAME_PATH.exists():
            return False

        clean = clean_hook_text_no_markdown(hook_text).upper().strip()
        if not clean:
            clean = "KHO MASTER PROMPTS TIẾNG VIỆT THỰC CHIẾN"

        font_dir = DATA_DIR / "fonts"
        f_bold_p = font_dir / "BeVietnamPro-Bold.ttf"
        font_b = str(f_bold_p) if f_bold_p.exists() else "arialbd.ttf"

        img = Image.open(REEL_FRAME_PATH).convert("RGBA").copy()
        draw = ImageDraw.Draw(img)

        words = clean.split()
        if len(words) > 16:
            clean = " ".join(words[:16])

        # Hook nằm trong khoảng Y: 275 -> 370 (Top Safe Zone)
        SAFE_MAX_W = 920
        chosen_1line = None
        bb_1 = (0, 0, 0, 0)
        if len(words) <= 5:
            for sz in [42, 38, 36, 34]:
                f_test = ImageFont.truetype(font_b, sz)
                bb = draw.textbbox((0, 0), clean, font=f_test)
                if (bb[2] - bb[0]) <= SAFE_MAX_W:
                    chosen_1line = f_test
                    bb_1 = bb
                    break

        if chosen_1line:
            w1 = bb_1[2] - bb_1[0]
            draw.text(((1080 - w1) // 2, 305), clean, font=chosen_1line, fill=(255, 255, 255, 255))
        else:
            line1, line2 = split_text_balanced(clean)
            f_hook = ImageFont.truetype(font_b, 38)
            bb1 = draw.textbbox((0, 0), line1, font=f_hook)
            bb2 = draw.textbbox((0, 0), line2, font=f_hook)
            sz = 38
            while (bb1[2] - bb1[0] > SAFE_MAX_W or bb2[2] - bb2[0] > SAFE_MAX_W) and sz > 26:
                sz -= 2
                f_hook = ImageFont.truetype(font_b, sz)
                bb1 = draw.textbbox((0, 0), line1, font=f_hook)
                bb2 = draw.textbbox((0, 0), line2, font=f_hook)

            w1 = bb1[2] - bb1[0]
            w2 = bb2[2] - bb2[0]
            draw.text(((1080 - w1) // 2, 280), line1, font=f_hook, fill=(255, 255, 255, 255))
            draw.text(((1080 - w2) // 2, 330), line2, font=f_hook, fill=(45, 212, 191, 255))

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(out_path), "PNG")
        return out_path.exists()
    except Exception as e:
        print(f"[render_thuvienprompt_reel_frame_with_hook] {e}", file=sys.stderr)
        return False
        return out_path.exists()
    except Exception as e:
        print(f"[render_thuvienprompt_reel_frame_with_hook] {e}", file=sys.stderr)
        return False


def publish_video_to_thuvienprompt_page(
    caption: str,
    video_path: Path,
    title: str = "",
) -> Dict[str, Any]:
    """Xuất bản Video Reels lên Fanpage Thư Viện Prompt qua Meta Graph Video API v21.0."""
    token = get_thuvienprompt_access_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy Page Access Token của Fanpage Thư Viện Prompt!"}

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


def get_javis_telegram_bot_token() -> Optional[str]:
    """Lấy Telegram Bot Token chính thức của Javis từ settings.json."""
    try:
        import secrets_store
        cfg_path = SERVER_DIR / "settings.json"
        if cfg_path.exists():
            d = json.loads(cfg_path.read_text(encoding="utf-8"))
            enc_tok = d.get("telegram", {}).get("token")
            if enc_tok:
                tok = secrets_store.decrypt(enc_tok)
                if tok:
                    return tok
    except Exception:
        pass
    return None


def notify_telegram_published(
    post_info: Dict[str, Any],
    fb_url: str,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> bool:
    """Gửi thông báo bài viết hoặc Video Reels xuất bản thành công về Telegram của Sếp Nam."""
    try:
        import urllib.request
        bot_tok = get_javis_telegram_bot_token()
        if not bot_tok:
            import fb_group_curator
            cfg = fb_group_curator.load_config()
            bot_tok = cfg.get("telegram_bot_token")
            if not bot_tok:
                return False

        pillar_name = post_info.get("pillar_name", "Prompt AI")
        hook_text = post_info.get("hook_text", "")
        post_id = post_info.get("post_id", "")
        now_str = datetime.now().strftime("%H:%M - %d/%m/%Y")
        target_web_url = post_info.get("target_url", WEBSITE_URL)
        media_type = post_info.get("media_type", "photo")

        if media_type == "video":
            header_line = "🎬 [XUẤT BẢN VIDEO REELS THÀNH CÔNG - THƯ VIỆN PROMPT]"
            format_line = "📌 Định dạng: Video Reels 9:16 (Vbee AI Voice + Ken Burns + Studio SFX)"
            voice_line = f"🎙 Giọng đọc: {post_info.get('voice_used', 'Vbee TTS')}\n"
        else:
            header_line = "🎉 [XUẤT BẢN BÀI VIẾT THÀNH CÔNG - THƯ VIỆN PROMPT]"
            format_line = "📌 Định dạng: Visual Card 1200x1200 (Deep Violet & Vibrant Teal)"
            voice_line = ""

        msg = (
            f"{header_line}\n\n"
            f"⏰ Thời gian: {now_str}\n"
            f"🏛 Chuyên mục: {pillar_name}\n"
            f"{format_line}\n"
            f"{voice_line}"
            f"🔑 Mã bài viết: {post_id}\n"
            f"💎 Text Hook: {hook_text}\n"
            f"🔗 Link Facebook: {fb_url}\n"
            f"🌐 Link Website: {target_web_url}\n\n"
            f"⚡ Hệ thống đã tự động kích hoạt luồng Auto-Seeding 2 chiều nội bộ."
        )

        url = f"https://api.telegram.org/bot{bot_tok}/sendMessage"
        payload = json.dumps({"chat_id": str(chat_id), "text": msg}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        msg_ok = False
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            msg_ok = bool(data.get("ok"))

        # Nếu là Video Reels: gửi trực tiếp file video MP4 tới Telegram của Sếp Nam
        media_path_str = post_info.get("media_path")
        if media_type == "video" and media_path_str and Path(media_path_str).exists():
            v_p = Path(media_path_str)
            try:
                # 1. Thử gửi qua endpoint /telegram/send-file nội bộ
                with httpx.Client(timeout=60, trust_env=False) as c_local:
                    c_local.post(
                        "http://127.0.0.1:7777/telegram/send-file",
                        json={"path": str(v_p.resolve()), "caption": f"🎬 {hook_text} | Thư Viện Prompt", "chat_id": str(chat_id)},
                    )
            except Exception:
                pass

            try:
                # 2. Gửi trực tiếp file MP4 qua Telegram Bot API sendVideo
                with httpx.Client(timeout=180, trust_env=False) as c_tg:
                    with open(v_p, "rb") as vf:
                        c_tg.post(
                            f"https://api.telegram.org/bot{bot_tok}/sendVideo",
                            data={"chat_id": str(chat_id), "caption": f"🎬 {hook_text}\n🔗 {fb_url}"},
                            files={"video": (v_p.name, vf, "video/mp4")},
                        )
            except Exception as ve:
                print(f"[notify_telegram_published sendVideo] {ve}", file=sys.stderr)

        return msg_ok
    except Exception as e:
        print(f"[notify_telegram_published] {e}", file=sys.stderr)
        return False


def produce_and_publish_prompt_reel(
    pillar: Optional[str] = None,
    force_publish: bool = True,
    only_new_check: bool = False,
    create_only: bool = False,
) -> Dict[str, Any]:
    """Sản xuất và xuất bản Video Reels 9:16 (1080x1920, 30fps) cho Fanpage Thư Viện Prompt."""
    cfg = load_config()
    history = load_history()
    now = datetime.now()

    today_str = now.strftime("%Y-%m-%d")
    today_posts = [p for p in history.get("posts", {}).values() if (p.get("published_at") or "").startswith(today_str)]
    max_kpi = int(cfg.get("daily_kpi_max", 8))
    min_interval = int(cfg.get("min_interval_minutes", 90))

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

    # 2. Quét Trend Radar
    print(f"[thuvienprompt_reel] Bắt đầu quét Trend Radar cho trụ cột: {target_pillar}...", flush=True)
    trend_data = scan_prompt_trend_radar(target_pillar)

    # 3. Tạo nội dung bài viết Master Prompt
    print(f"[thuvienprompt_reel] Đang sinh nội dung kịch bản Master Prompt...", flush=True)
    post_info = generate_prompt_post_content(target_pillar, trend_data)
    hook_text = (post_info.get("hook_text") or "").strip()
    caption = (post_info.get("caption") or "").strip()
    pillar_name = post_info["pillar_name"]

    if not caption or len(caption) < 80:
        return {"ok": False, "skipped": True, "reason": "Chặn đăng Reel do nội dung kịch bản sinh ra bị rỗng hoặc quá ngắn."}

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
                "reason": f"Khóa chặn đăng trùng Reel đã xuất bản trước đó trên Thư Viện Prompt: {hook_text}",
            }

    # 4. Dựng Visual Card 1200x1200 làm một trong các cảnh chính
    uid = hashlib.md5(f"reel_{target_pillar}_{int(time.time())}".encode("utf-8")).hexdigest()[:10]
    local_post_id = f"tvp_reel_{target_pillar}_{uid}"
    card_path = MEDIA_DIR / f"{local_post_id}_card.jpg"
    print(f"[thuvienprompt_reel] Đang vẽ Visual Card 1200x1200 cho {local_post_id}...", flush=True)
    draw_thuvienprompt_visual_card(hook_text, pillar_name, card_path)

    # 4b. Dựng Software Code Editor Plate cho Faceless Tech Showcase
    editor_path = MEDIA_DIR / f"{local_post_id}_editor.png"
    print(f"[thuvienprompt_reel] Đang dựng Software Code Editor Plate cho {local_post_id}...", flush=True)
    draw_thuvienprompt_software_ui_card(pillar_name, hook_text, editor_path)

    # 5. Sinh thêm ảnh AI minh họa Concept bằng Grok Imagine nếu có thể
    concept_img_path = MEDIA_DIR / f"{local_post_id}_concept.jpg"
    try:
        import grok_engine
        p_desc = PILLAR_META.get(target_pillar, {}).get("name", "AI Prompting")
        img_prompt = (
            f"Futuristic AI prompt engineer workstation with glowing holographic neon violet and teal code interfaces, "
            f"minimalist cyberpunk aesthetic, studio cinematic lighting, photorealistic, 8k resolution, {p_desc}"
        )
        print(f"[thuvienprompt_reel] Đang sinh ảnh concept AI minh họa...", flush=True)
        grok_engine.generate_grok_image(img_prompt, concept_img_path, aspect_ratio="1:1")
    except Exception as ie:
        print(f"[thuvienprompt_reel concept image] {ie}", file=sys.stderr)

    photo_candidates: List[Path] = []
    if editor_path.exists():
        photo_candidates.append(editor_path)
    if concept_img_path.exists() and concept_img_path.stat().st_size > 1000:
        photo_candidates.append(concept_img_path)
    if card_path.exists():
        photo_candidates.append(card_path)

    # 6. Dựng Video Reel qua news_photo_to_reel_producer
    import news_photo_to_reel_producer as p2r
    reel_mp4_path = MEDIA_DIR / f"{local_post_id}.mp4"
    print(f"[thuvienprompt_reel] Bắt đầu sản xuất Video Reel 9:16 (1080x1920, 30fps)...", flush=True)

    reel_res = p2r.build_news_reel_from_photos(
        brand_key="thuvien_prompt",
        post_id=local_post_id,
        hook_text=hook_text,
        title=hook_text,
        raw_content=caption,
        photo_paths=photo_candidates,
        output_video_path=reel_mp4_path,
        caption=caption,
        market_or_pillar=target_pillar,
    )

    if not reel_res.get("ok") or not reel_mp4_path.exists():
        return {"ok": False, "error": f"Không thể tạo video reel: {reel_res.get('error')}"}

    print(f"[thuvienprompt_reel] Video Reel dựng thành công: {reel_mp4_path} ({reel_mp4_path.stat().st_size} bytes)", flush=True)

    # 7. Xuất bản lên Fanpage (nếu không phải create_only)
    should_publish = not create_only and (force_publish or cfg.get("auto_publish", True))
    if should_publish:
        print(f"[thuvienprompt_reel] Đang tải Video Reel lên Fanpage Thư Viện Prompt (ID: {PAGE_ID})...", flush=True)
        pub_res = publish_video_to_thuvienprompt_page(caption, reel_mp4_path, title=hook_text)
        if not pub_res.get("ok"):
            return {"ok": False, "error": pub_res.get("error")}

        video_id = pub_res.get("video_id") or local_post_id
        fb_url = pub_res.get("url") or f"https://www.facebook.com/{PAGE_ID}/videos/{video_id}"
        post_info["post_id"] = video_id
        post_info["media_type"] = "video"
        post_info["media_path"] = str(reel_mp4_path.resolve())
        post_info["published_at"] = now.isoformat()
        post_info["fb_url"] = fb_url
        post_info["voice_used"] = reel_res.get("voice_used", "Vbee TTS")

        # Lưu lịch sử
        history["posts"][video_id] = post_info
        history["last_published_at"] = now.isoformat()
        save_history(history)

        # 8. Kích hoạt Auto-Seeding nội bộ
        if cfg.get("auto_seed", True):
            try:
                import fb_seeding
                print(f"[thuvienprompt_reel] Kích hoạt Auto-Seeding cho video {video_id}...", flush=True)
                fb_seeding.spawn_auto_seeding_background(
                    target_page_id=PAGE_ID,
                    post_api_id=video_id,
                    post_caption=caption,
                    target_page_name=PAGE_NAME,
                )
            except Exception as se:
                print(f"[thuvienprompt_reel seeding hook] {se}", file=sys.stderr)

        # 9. Báo cáo Telegram Sếp Nam
        notify_telegram_published(post_info, fb_url, chat_id=cfg.get("telegram_chat_id", DEFAULT_TELEGRAM_CHAT_ID))

        return {
            "ok": True,
            "media_type": "video",
            "video_id": video_id,
            "post_id": video_id,
            "pillar": target_pillar,
            "hook_text": hook_text,
            "url": fb_url,
            "video_path": str(reel_mp4_path.resolve()),
            "caption": caption[:160] + "...",
        }
    else:
        return {
            "ok": True,
            "preview_only": True,
            "media_type": "video",
            "pillar": target_pillar,
            "hook_text": hook_text,
            "video_path": str(reel_mp4_path.resolve()),
            "caption": caption,
        }


def curate_and_publish_cycle(
    pillar: Optional[str] = None,
    force_publish: bool = False,
    only_new_check: bool = True,
    create_only: bool = False,
) -> Dict[str, Any]:
    """Quy trình trọn vẹn: Quét radar -> Viết bài -> Dựng visual card -> Đăng Facebook -> Seeding -> Báo Telegram."""
    cfg = load_config()
    history = load_history()
    now = datetime.now()

    # Kiểm tra giới hạn số bài trong ngày
    today_str = now.strftime("%Y-%m-%d")
    today_posts = [p for p in history.get("posts", {}).values() if (p.get("published_at") or "").startswith(today_str)]
    max_kpi = int(cfg.get("daily_kpi_max", 8))
    min_interval = int(cfg.get("min_interval_minutes", 90))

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

    # Nếu bật luân phiên Video Reels và bài trước là ảnh: tự động chuyển sang sản xuất Video Reel
    if cfg.get("enable_reels", True):
        posts_list = list(history.get("posts", {}).values())
        last_media = posts_list[-1].get("media_type", "photo") if posts_list else "photo"
        if last_media != "video":
            return produce_and_publish_prompt_reel(
                pillar=target_pillar,
                force_publish=force_publish,
                only_new_check=only_new_check,
                create_only=create_only,
            )

    # 2. Quét Trend Radar
    print(f"[thuvienprompt_curator] Bắt đầu quét Trend Radar cho trụ cột: {target_pillar}...", flush=True)
    trend_data = scan_prompt_trend_radar(target_pillar)

    # 3. Tạo nội dung bài viết Anti-AI
    print(f"[thuvienprompt_curator] Đang sinh nội dung bài viết Master Prompt...", flush=True)
    post_info = generate_prompt_post_content(target_pillar, trend_data)
    hook_text = (post_info.get("hook_text") or "").strip()
    caption = (post_info.get("caption") or "").strip()

    if not caption or len(caption) < 80:
        return {"ok": False, "skipped": True, "reason": "Chặn đăng bài do nội dung kịch bản sinh ra bị rỗng hoặc quá ngắn."}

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
                "reason": f"Khóa chặn đăng trùng nội dung đã xuất bản trước đó trên Thư Viện Prompt: {hook_text}",
            }

    # 4. Dựng Visual Card
    uid = hashlib.md5(f"{target_pillar}_{int(time.time())}".encode("utf-8")).hexdigest()[:10]
    local_post_id = f"tvp_{target_pillar}_{uid}"
    card_path = MEDIA_DIR / f"{local_post_id}.jpg"
    print(f"[thuvienprompt_curator] Đang vẽ Visual Card 1200x1200 cho {local_post_id}...", flush=True)
    card_ok = draw_thuvienprompt_visual_card(hook_text, post_info["pillar_name"], card_path)
    if not card_ok:
        return {"ok": False, "error": "Không thể tạo file ảnh visual card!"}

    # 5. Xuất bản lên Fanpage (nếu auto_publish hoặc force_publish)
    should_publish = not create_only and (force_publish or cfg.get("auto_publish", True))
    pub_res = {}
    if should_publish:
        print(f"[thuvienprompt_curator] Đang xuất bản lên Fanpage Thư Viện Prompt (ID: {PAGE_ID})...", flush=True)
        pub_res = publish_post_to_thuvienprompt_page(caption, card_path)
        if not pub_res.get("ok"):
            return {"ok": False, "error": pub_res.get("error")}

        fb_post_id = pub_res.get("post_id") or local_post_id
        fb_url = pub_res.get("url") or f"https://www.facebook.com/{PAGE_ID}"
        post_info["post_id"] = fb_post_id
        post_info["media_type"] = "photo"
        post_info["published_at"] = now.isoformat()
        post_info["fb_url"] = fb_url
        post_info["media_path"] = str(card_path.resolve())

        # Lưu lịch sử
        history["posts"][fb_post_id] = post_info
        history["last_published_at"] = now.isoformat()
        save_history(history)

        # 6. Kích hoạt Auto-Seeding nội bộ
        if cfg.get("auto_seed", True):
            try:
                import fb_seeding
                print(f"[thuvienprompt_curator] Kích hoạt Auto-Seeding cho post {fb_post_id}...", flush=True)
                fb_seeding.spawn_auto_seeding_background(
                    target_page_id=PAGE_ID,
                    post_api_id=fb_post_id,
                    post_caption=caption,
                    target_page_name=PAGE_NAME,
                )
            except Exception as se:
                print(f"[thuvienprompt_curator seeding hook] {se}", file=sys.stderr)

        # 7. Báo cáo Telegram
        notify_telegram_published(post_info, fb_url, chat_id=cfg.get("telegram_chat_id", DEFAULT_TELEGRAM_CHAT_ID))

        return {
            "ok": True,
            "post_id": fb_post_id,
            "pillar": target_pillar,
            "hook_text": hook_text,
            "url": fb_url,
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
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Thu Vien Prompt Auto-Curator Daemon")
    parser.add_argument("--radar", action="store_true", help="Quét xu hướng Trend Radar trên X và Web")
    parser.add_argument("--pillar", type=str, choices=list(PILLAR_META.keys()), help="Chỉ định trụ cột nội dung")
    parser.add_argument("--create-only", action="store_true", help="Tạo bài viết và ảnh nhưng không xuất bản")
    parser.add_argument("--publish-now", action="store_true", help="Tạo và xuất bản ngay lập tức bài ảnh")
    parser.add_argument("--reel", "--video", action="store_true", dest="reel", help="Sản xuất và xuất bản Video Reels 9:16 (Vbee TTS + Ken Burns + Studio SFX)")
    parser.add_argument("--create-reel-only", action="store_true", help="Dựng video reel nhưng không xuất bản")
    parser.add_argument("--auto-daemon-cycle", action="store_true", help="Chạy chu kỳ daemon tự động định kỳ")
    args = parser.parse_args()

    if args.radar:
        pil = args.pillar or "prompt_ads"
        print(f"=== QUÉT X TREND RADAR CHO [{pil}] ===")
        res = scan_prompt_trend_radar(pil)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.reel:
        res = produce_and_publish_prompt_reel(pillar=args.pillar, force_publish=True, only_new_check=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.create_reel_only:
        res = produce_and_publish_prompt_reel(pillar=args.pillar, force_publish=False, only_new_check=False, create_only=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.create_only:
        res = curate_and_publish_cycle(pillar=args.pillar, force_publish=False, only_new_check=False, create_only=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.publish_now:
        res = curate_and_publish_cycle(pillar=args.pillar, force_publish=True, only_new_check=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.auto_daemon_cycle:
        # Tự động luân phiên: nếu bài gần nhất là photo thì đăng reel, ngược lại đăng photo
        history = load_history()
        posts = list(history.get("posts", {}).values())
        last_media = posts[-1].get("media_type", "photo") if posts else "photo"
        if last_media == "photo":
            res = produce_and_publish_prompt_reel(pillar=args.pillar, force_publish=False, only_new_check=True)
        else:
            res = curate_and_publish_cycle(pillar=args.pillar, force_publish=False, only_new_check=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
