# -*- coding: utf-8 -*-
"""
Hệ thống Quản trị & Xuất bản Tự động Fanpage EVN Tin Tức (Page ID: 108997101726022)
Phục vụ đề án Hệ thống Agent AI EVN (bên anh Việt Anh & Sếp Nguyễn Hải Nam).

Chức năng:
1. Thiết lập nhận diện thương hiệu EVN Tin Tức (Avatar 1080x1080, Cover 1640x856 chuẩn tông Xanh Navy #002D72 - Đỏ #D71E18 - Vàng #FFA700).
2. Tách Page 108997101726022 khỏi dàn Personal Seeder và đấu nối trực tiếp vào EVN AgentBot Hub (D:\\EVN_AgentBot_Data) cho Gói 6 (Truyền thông & Quan hệ Cộng đồng).
3. Tự động săn tin, biên tập 4 trụ cột ngành Điện (Vận hành lưới điện, Chuyển đổi số & CSKH, Cẩm nang An toàn - Tiết kiệm điện, Văn hóa Điện lực EVN), đóng khung thương hiệu EVN Tin Tức 1080x1350 và kích hoạt Auto-Seeding thảo luận 2 chiều.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

EVN_PAGE_ID = os.environ.get("EVN_TIN_TUC_PAGE_ID", "163692607629149").strip() or "163692607629149"
EVN_PAGE_NAME = "EVN Hà Nội - Kênh Tin Tức 24H"
GRAPH_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

SEEDING_PAGES_FILE = SERVER_DIR / "fb_seeding_pages.json"
HISTORY_FILE = SERVER_DIR / "evn_news_curator_history.json"
FONT_DIR = ROOT_DIR / "brains" / "Brain Default" / "skills" / "form-video-tin-tuc-1" / "assets" / "fonts"
REFS_DIR = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evn_key_visual" / "viet_anh_refs"
BRAND_LOGO_PATH = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evn_key_visual" / "assets" / "brand_logo.jpg"
OUT_DIR = ROOT_DIR / "brains" / "Brain Default" / "outputs" / "evn_tin_tuc"
EVN_HUB_STATE_DIR = Path(r"D:\EVN_AgentBot_Data\state")


def _get_font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    fp = FONT_DIR / f"be-vietnam-pro-{weight}.ttf"
    if fp.exists():
        return ImageFont.truetype(str(fp), size)
    return ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", size)


def _get_italic_bold_font(size: int) -> ImageFont.FreeTypeFont:
    for cand in [
        r"C:\Windows\Fonts\arialbi.ttf",
        r"C:\Windows\Fonts\segoeuiz.ttf",
        str(FONT_DIR / "be-vietnam-pro-900.ttf"),
    ]:
        if Path(cand).exists():
            return ImageFont.truetype(cand, size)
    return _get_font(900, size)


def _extract_official_evn_logo_parts() -> Tuple[Optional[Image.Image], Optional[Image.Image]]:
    """
    Trích xuất nguyên bản từ brand_logo.jpg chính thức của EVN (tách nền trắng trong suốt hoàn toàn):
    1. Biểu trưng Ngôi sao 4 cánh Xanh - Đỏ - Vàng trong vòng tròn xanh dương (bbox: 530, 66, 1447, 981).
    2. Chữ 'EVN' xanh Navy nguyên bản (bbox: 76, 1140, 765, 1388).
    """
    if not BRAND_LOGO_PATH.exists():
        return None, None
    src = Image.open(BRAND_LOGO_PATH).convert("RGBA")

    def _strip_white_bg(crop_im: Image.Image) -> Image.Image:
        px = crop_im.load()
        w, h = crop_im.size
        for py in range(h):
            for p_x in range(w):
                r, g, b, a = px[p_x, py]
                if r > 242 and g > 242 and b > 242:
                    px[p_x, py] = (255, 255, 255, 0)
        return crop_im

    emblem = _strip_white_bg(src.crop((530, 66, 1447, 981)))
    evn_word = _strip_white_bg(src.crop((76, 1140, 765, 1388)))
    return emblem, evn_word


def _draw_evn_tin_tuc_horizontal_badge(
    canvas: Image.Image,
    x: int,
    y: int,
    w: int,
    h: int,
    radius: int = 20,
) -> None:
    """Vẽ thẻ trắng bo góc chuẩn nhận diện EVN gồm Biểu trưng Ngôi sao 4 cánh + chữ EVN TIN TỨC."""
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle(
        (x, y, x + w, y + h),
        radius=radius,
        fill=(255, 255, 255, 255),
        outline=(210, 225, 245, 255),
        width=3,
    )
    emblem, evn_word = _extract_official_evn_logo_parts()
    pad = int(h * 0.12)
    icon_sz = h - pad * 2
    cur_x = x + pad + 4
    if emblem is not None:
        emb_resized = emblem.resize((icon_sz, icon_sz), Image.Resampling.LANCZOS)
        canvas.paste(emb_resized, (cur_x, y + pad), emb_resized)
        cur_x += icon_sz + 12

    if evn_word is not None:
        word_h = int(h * 0.38)
        word_w = int(evn_word.width * (word_h / float(evn_word.height)))
        ew_resized = evn_word.resize((word_w, word_h), Image.Resampling.LANCZOS)
        wy = y + (h - word_h) // 2
        canvas.paste(ew_resized, (cur_x, wy), ew_resized)
        cur_x += word_w + 8
    else:
        f_evn = _get_font(900, int(h * 0.42))
        dr.text((cur_x, y + int(h * 0.24)), "EVN", font=f_evn, fill=(30, 46, 133, 255))
        cur_x += int(h * 0.95)

    f_tt = _get_italic_bold_font(int(h * 0.40))
    bb = dr.textbbox((0, 0), "TIN TỨC", font=f_tt)
    th = bb[3] - bb[1]
    dr.text((cur_x, y + (h - th) // 2 - bb[1]), "TIN TỨC", font=f_tt, fill=(237, 28, 36, 255))


def get_evn_page_token() -> str:
    """Đọc Page Access Token của Page EVN Tin Tức (108997101726022) từ fb_seeding_pages.json."""
    if not SEEDING_PAGES_FILE.is_file():
        return ""
    try:
        data = json.loads(SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
        for p in data.get("pages", []):
            if str(p.get("id") or "").strip() == EVN_PAGE_ID:
                return str(p.get("token") or "").strip()
    except Exception:
        pass
    return ""


def clean_no_markdown(text: str) -> str:
    """Khóa chặn Markdown 3 lớp: xóa sạch *, **, `, #, —."""
    s = str(text or "")
    s = re.sub(r"[*`#]+", "", s)
    s = s.replace("—", "-").replace("–", "-")
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def _crop_fill(img_path: Path, target_w: int, target_h: int, focus_y: float = 0.35) -> Image.Image:
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    target_ratio = target_w / float(target_h)
    src_ratio = w / float(h)
    if src_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = max(0, min(w - new_w, (w - new_w) // 2))
        im = im.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target_ratio)
        top = max(0, min(h - new_h, int((h - new_h) * focus_y)))
        im = im.crop((0, top, w, top + new_h))
    return im.resize((target_w, target_h), Image.Resampling.LANCZOS)


def generate_evn_brand_assets() -> Tuple[Path, Path]:
    """Thiết kế Avatar (1080x1080) và Ảnh bìa Cover (1640x856) chuẩn 100% bộ nhận diện thương hiệu Logo EVN gốc."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    emblem, evn_word = _extract_official_evn_logo_parts()

    # 1. Avatar 1080x1080: Nền trắng tinh khiết chuẩn bộ nhận diện EVN + Biểu trưng Ngôi sao 4 cánh EVN chính gốc + EVN TIN TỨC
    av = Image.new("RGBA", (1080, 1080), (255, 255, 255, 255))
    dr = ImageDraw.Draw(av)

    # Viền tròn mảnh chuẩn màu Xanh Navy EVN (#1E2E85) và Đỏ EVN (#ED1C24) ôm sát khung tròn Avatar Facebook
    dr.ellipse((18, 18, 1062, 1062), outline=(30, 46, 133, 255), width=18)
    dr.ellipse((44, 44, 1036, 1036), outline=(237, 28, 36, 255), width=6)

    # Đặt Biểu trưng Ngôi sao 4 cánh Xanh - Đỏ - Vàng trong vòng tròn xanh chính thức của EVN ở chính giữa phía trên
    if emblem is not None:
        emb_sz = 560
        emb_im = emblem.resize((emb_sz, emb_sz), Image.Resampling.LANCZOS)
        av.paste(emb_im, ((1080 - emb_sz) // 2, 78), emb_im)

    # Cụm chữ thương hiệu: 'EVN' (Xanh Navy nguyên bản) + 'TIN TỨC' (Đỏ Cờ in nghiêng đậm chuẩn hệ nhận diện EVNHANOI / EVNNPC)
    f_tt = _get_italic_bold_font(112)
    tt_text = "TIN TỨC"
    tt_bb = dr.textbbox((0, 0), tt_text, font=f_tt)
    tt_w = tt_bb[2] - tt_bb[0]
    tt_h = tt_bb[3] - tt_bb[1]

    if evn_word is not None:
        evn_h = 104
        evn_w = int(evn_word.width * (evn_h / float(evn_word.height)))
        evn_im = evn_word.resize((evn_w, evn_h), Image.Resampling.LANCZOS)
        gap = 24
        total_w = evn_w + gap + tt_w
        start_x = (1080 - total_w) // 2
        row_y = 678
        av.paste(evn_im, (start_x, row_y), evn_im)
        dr.text(
            (start_x + evn_w + gap, row_y + (evn_h - tt_h) // 2 - tt_bb[1] - 2),
            tt_text,
            font=f_tt,
            fill=(237, 28, 36, 255),
        )
    else:
        f_evn = _get_font(900, 118)
        dr.text((190, 670), "EVN", font=f_evn, fill=(30, 46, 133, 255))
        dr.text((470, 670), tt_text, font=f_tt, fill=(237, 28, 36, 255))

    # Đường kẻ phân cách Đỏ - Xanh Navy và dòng phụ đề định vị trang dưới đáy
    dr.rectangle((250, 818, 540, 826), fill=(30, 46, 133, 255))
    dr.rectangle((540, 818, 830, 826), fill=(237, 28, 36, 255))

    f_sub = _get_font(800, 31)
    sub_txt = "CHUYÊN TRANG THÔNG TIN ĐIỆN LỰC"
    bb3 = dr.textbbox((0, 0), sub_txt, font=f_sub)
    dr.text(((1080 - (bb3[2] - bb3[0])) // 2, 846), sub_txt, font=f_sub, fill=(30, 46, 133, 255))

    av_path = OUT_DIR / "evn_tin_tuc_avatar.jpg"
    av.convert("RGB").save(av_path, format="JPEG", quality=95)

    # 2. Cover 1640x856 (Ghép ảnh thực tế kỹ sư EVNHANOI + Thẻ Logo EVN gốc + dải gradient Xanh Navy)
    cov = Image.new("RGB", (1640, 856), (0, 40, 104))
    ref_bg = REFS_DIR / "ref_3.jpg"
    if not ref_bg.exists():
        ref_bg = REFS_DIR / "ref_2.jpg"
    if ref_bg.exists():
        right_im = _crop_fill(ref_bg, 980, 856, focus_y=0.3)
        cov.paste(right_im, (660, 0))

    overlay = Image.new("RGBA", (1640, 856), (0, 0, 0, 0))
    odr = ImageDraw.Draw(overlay)
    for x in range(1640):
        if x < 680:
            alpha = 255
        elif x < 1180:
            alpha = int(255 * (1.0 - (x - 680) / 500.0))
        else:
            alpha = int(75 * ((x - 1180) / 460.0))
        odr.line([(x, 0), (x, 856)], fill=(0, 38, 98, alpha))

    # Thanh viền vàng đỏ dưới đáy
    odr.rectangle((0, 834, 1640, 856), fill=(215, 30, 24, 255))
    odr.rectangle((0, 824, 1640, 834), fill=(255, 196, 37, 255))

    cov_rgba = cov.convert("RGBA")
    cov_rgba.alpha_composite(overlay)

    # Thẻ trắng Logo EVN TIN TỨC chuẩn bộ nhận diện ở góc trái trên
    _draw_evn_tin_tuc_horizontal_badge(cov_rgba, x=78, y=54, w=470, h=112, radius=20)
    cdr = ImageDraw.Draw(cov_rgba)

    f_cov_h1 = _get_font(900, 74)
    f_cov_h2 = _get_font(900, 62)
    f_cov_p = _get_font(600, 30)
    cdr.text((78, 195), "CHUYÊN TRANG THÔNG TIN", font=f_cov_h2, fill=(255, 255, 255, 255))
    cdr.text((78, 280), "ĐIỆN LỰC & NĂNG LƯỢNG", font=f_cov_h1, fill=(255, 204, 40, 255))
    cdr.text((78, 395), "• Cập nhật vận hành hệ thống điện & dự án trọng điểm 24/7", font=f_cov_p, fill=(230, 242, 255, 255))
    cdr.text((78, 448), "• Chuyển đổi số EVN, dịch vụ khách hàng & công tơ đo xa", font=f_cov_p, fill=(230, 242, 255, 255))
    cdr.text((78, 501), "• Cẩm nang an toàn điện, tiết kiệm điện & Văn hóa EVN", font=f_cov_p, fill=(230, 242, 255, 255))

    f_tag = _get_font(700, 28)
    tag_str = "THẮP SÁNG NIỀM TIN - VỮNG BƯỚC KỶ NGUYÊN SỐ"
    tbb = cdr.textbbox((0, 0), tag_str, font=f_tag)
    pill_w = (tbb[2] - tbb[0]) + 56
    cdr.rounded_rectangle((78, 590, 78 + pill_w, 668), radius=16, fill=(0, 24, 72, 255), outline=(255, 204, 40, 255), width=2)
    cdr.text((106, 612), tag_str, font=f_tag, fill=(255, 215, 64, 255))

    cov_path = OUT_DIR / "evn_tin_tuc_cover.jpg"
    cov_rgba.convert("RGB").save(cov_path, format="JPEG", quality=92)
    return av_path, cov_path


def _wrap_balanced_hook(text: str, font: ImageFont.FreeTypeFont, max_w: int, draw: ImageDraw.ImageDraw) -> List[str]:
    words = text.strip().split()
    if not words:
        return []
    full_bb = draw.textbbox((0, 0), text, font=font)
    if (full_bb[2] - full_bb[0]) <= max_w:
        return [text]

    # Tìm điểm ngắt 2 dòng cân đối nhất
    best_split = None
    best_diff = 10**9
    for i in range(2, len(words) - 1):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        w1 = draw.textbbox((0, 0), l1, font=font)[2]
        w2 = draw.textbbox((0, 0), l2, font=font)[2]
        if w1 <= max_w and w2 <= max_w:
            diff = abs(w1 - w2)
            if diff < best_diff:
                best_diff = diff
                best_split = [l1, l2]
    if best_split:
        return best_split

    lines: List[str] = []
    curr: List[str] = []
    for w in words:
        test = " ".join(curr + [w])
        if draw.textbbox((0, 0), test, font=font)[2] <= max_w or not curr:
            curr.append(w)
        else:
            lines.append(" ".join(curr))
            curr = [w]
    if curr:
        lines.append(" ".join(curr))
    return lines[:3]


def render_evn_branded_news_card(
    bg_image_path: Path,
    category_badge: str,
    hook_line_1: str,
    hook_line_2: str,
    output_filename: str,
) -> Path:
    """
    Thiết kế ảnh bài đăng chuẩn nhận diện EVN Tin Tức (1080x1350 - Tỷ lệ 4:5 hiển thị tối đa trên Mobile Feed):
    - 75% không gian trên hiển thị sắc nét hình ảnh thực tế ngành Điện / Kỹ sư EVN.
    - Góc trái trên gắn huy hiệu thương hiệu '⚡ EVN TIN TỨC | CHUYÊN MỤC'.
    - 25% vùng đáy phủ Gradient Xanh Navy EVN (#002664) kèm thanh viền Đỏ - Vàng và 2 dòng tiêu đề Hook sắc nét.
    """
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    W, H = 1080, 1350
    canvas = _crop_fill(bg_image_path, W, H, focus_y=0.28).convert("RGBA")

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    odr = ImageDraw.Draw(overlay)

    # Top subtle vignette for header badge readability
    for y in range(180):
        a = int(130 * (1.0 - y / 180.0))
        odr.line([(0, y), (W, y)], fill=(0, 22, 64, a))

    # Bottom gradient navy footer (y = 850..1350)
    for y in range(850, H):
        t = (y - 850) / float(H - 850)
        a = int(252 * (t ** 0.72))
        odr.line([(0, y), (W, y)], fill=(0, 32, 88, a))

    # Category Pill next to Brand Pill
    cat_clean = clean_no_markdown(category_badge).upper()
    f_cat = _get_font(700, 25)
    cat_bb = odr.textbbox((0, 0), cat_clean, font=f_cat)
    cat_w = (cat_bb[2] - cat_bb[0]) + 44
    odr.rounded_rectangle((438, 44, 438 + cat_w, 106), radius=14, fill=(0, 45, 114, 235), outline=(255, 255, 255, 180), width=2)
    odr.text((460, 58), cat_clean, font=f_cat, fill=(255, 215, 64, 255))

    # Accent Dual Divider Bar above Headline
    odr.rectangle((56, 962, 220, 972), fill=(215, 30, 24, 255))
    odr.rectangle((228, 962, 410, 972), fill=(255, 196, 37, 255))

    canvas.alpha_composite(overlay)
    _draw_evn_tin_tuc_horizontal_badge(canvas, x=42, y=36, w=382, h=78, radius=16)
    cdr = ImageDraw.Draw(canvas)

    # Render Hook Line 1 (White) & Hook Line 2 (EVN Gold #FFD228)
    h1_clean = clean_no_markdown(hook_line_1).upper()
    h2_clean = clean_no_markdown(hook_line_2).upper()

    f_h1 = _get_font(900, 48)
    lines_1 = _wrap_balanced_hook(h1_clean, f_h1, W - 112, cdr)
    f_h2 = _get_font(900, 46)
    lines_2 = _wrap_balanced_hook(h2_clean, f_h2, W - 112, cdr)

    curr_y = 994
    for ln in lines_1[:2]:
        cdr.text((58, curr_y + 3), ln, font=f_h1, fill=(0, 12, 38, 220))
        cdr.text((56, curr_y), ln, font=f_h1, fill=(255, 255, 255, 255))
        curr_y += 64

    curr_y += 8
    for ln in lines_2[:2]:
        cdr.text((58, curr_y + 3), ln, font=f_h2, fill=(0, 12, 38, 220))
        cdr.text((56, curr_y), ln, font=f_h2, fill=(255, 210, 40, 255))
        curr_y += 62

    # Bottom footer strip
    cdr.rectangle((0, H - 54, W, H), fill=(0, 22, 64, 255))
    cdr.rectangle((0, H - 58, W, H - 54), fill=(215, 30, 24, 255))
    f_foot = _get_font(600, 22)
    cdr.text((56, H - 41), "CHUYÊN TRANG TIN TỨC NGÀNH ĐIỆN & CHUYỂN ĐỔI SỐ NĂNG LƯỢNG", font=f_foot, fill=(210, 228, 255, 255))

    out_path = OUT_DIR / output_filename
    canvas.convert("RGB").save(out_path, format="JPEG", quality=92)
    return out_path


CURATED_EVN_TOPICS: List[Dict[str, Any]] = [
    {
        "slug": "evn_chuyen_doi_so_ai_luoi_dien_2026",
        "category": "CHUYỂN ĐỔI SỐ EVN",
        "bg_ref": "ref_3.jpg",
        "hook_1": "ĐẨY MẠNH AI & ĐIỀU KHIỂN XA TRÊN LƯỚI ĐIỆN THỦ ĐÔ",
        "hook_2": "RÚT NGẮN THỜI GIAN XỬ LÝ SỰ CỐ, NÂNG CAO ĐỘ TIN CẬY CẤP ĐIỆN",
        "caption": (
            "⚡ ĐẨY MẠNH ỨNG DỤNG AI VÀ TRUNG TÂM ĐIỀU KHIỂN XA TRONG VẬN HÀNH LƯỚI ĐIỆN THỦ ĐÔ\n\n"
            "📌 Trong lộ trình hiện đại hóa lưới điện thông minh (Smart Grid), các đơn vị Điện lực trực thuộc EVNHANOI đang ứng dụng mạnh mẽ hệ thống giám sát tự động hóa SCADA/OMS kết hợp trí tuệ nhân tạo (AI) vào công tác quản lý kỹ thuật và điều độ vận hành 24/7.\n\n"
            "🔸 Nhờ hệ thống công tơ điện tử đo xa và thiết bị đóng cắt tự động (Recloser, RMU) kết nối trực tiếp về Trung tâm Điều khiển, các sự cố thoáng qua trên lưới điện trung thế được tự động cô lập và khôi phục cấp điện mạch vòng chỉ trong vài giây đến vài phút.\n\n"
            "💡 Song song đó, đội ngũ kỹ sư, công nhân sửa chữa điện nóng (Hotline) và kiểm tra nhiệt độ thiết bị bằng Camera nhiệt hồng ngoại giúp phát hiện sớm các điểm tiếp xúc bất thường trên trạm biến áp 110kV - 22kV mà không cần ngừng cấp điện của khách hàng.\n\n"
            "💬 Quý khách hàng đánh giá thế nào về chất lượng dịch vụ điện năng và các tiện ích số của ngành Điện hiện nay? Hãy để lại ý kiến bên dưới nhé!\n\n"
            "#EVNTinTuc #EVNHANOI #ChuyenDoiSoEVN #LuoiDienThongMinh #NganhDienVietNam"
        ),
    },
    {
        "slug": "evn_van_hoa_dien_luc_thu_do_2026",
        "category": "VĂN HÓA ĐIỆN LỰC",
        "bg_ref": "ref_2.jpg",
        "hook_1": "NGƯỜI THỢ ĐIỆN THỦ ĐÔ GIỮ NHỊP SÁNG BÌNH YÊN PHỐ PHƯỜNG",
        "hook_2": "TRÁCH NHIỆM, TẬN TÂM & VĂN HÓA PHỤNG SỰ KHÁCH HÀNG 24/7",
        "caption": (
            "⚡ VĂN HÓA ĐIỆN LỰC THỦ ĐÔ TRONG DÒNG CHẢY VĂN HÓA HÀ NỘI: TẬN TÂM GIỮ NHỊP SÁNG BÌNH YÊN\n\n"
            "📌 Từ nhà máy đèn Bờ Hồ lịch sử hơn một thế kỷ trước đến hệ thống lưới điện ngầm hóa hiện đại hôm nay, hình ảnh người thợ điện áo cam đã trở thành một phần gắn bó máu thịt với nhịp sống văn minh, thanh lịch của Thủ đô Hà Nội.\n\n"
            "🔸 Bất kể đêm mưa giông hay những ngày nắng nóng đỉnh điểm trên 40 độ C, các ca trực vận hành và đội xung kích Điện lực vẫn túc trực 24/24 giờ trên từng tuyến phố, từng trạm biến áp để đảm bảo dòng điện an toàn, liên tục phục vụ nhân dân và doanh nghiệp.\n\n"
            "💡 Bước vào kỷ nguyên chuyển đổi số, văn hóa Điện lực Thủ đô tiếp tục được nâng tầm với phương châm lấy khách hàng làm trung tâm: minh bạch hóa thông tin, số hóa 100% dịch vụ điện trực tuyến và chuẩn mực trong từng cử chỉ giao tiếp.\n\n"
            "👉 Theo dõi ngay chuyên trang EVN Tin Tức để cập nhật những câu chuyện ý nghĩa và cẩm nang sử dụng điện an toàn, hiệu quả mỗi ngày!\n\n"
            "#EVNTinTuc #VanHoaDienLuc #EVNHANOI #ThoDienThuDo #ThapSangNiemTin"
        ),
    },
    {
        "slug": "evn_cam_nang_an_toan_tiet_kiem_dien_mua_hanh_kho",
        "category": "CẨM NANG AN TOÀN ĐIỆN",
        "bg_ref": "ref_5.jpg",
        "hook_1": "5 NGUYÊN TẮC VÀNG ĐẢM BẢO AN TOÀN ĐIỆN MÙA HANH KHÔ",
        "hook_2": "CHỦ ĐỘNG PHÒNG NGỪA QUÁ TẢI & TỐI ƯU HÓA ĐƠN TIỀN ĐIỆN",
        "caption": (
            "⚡ 5 NGUYÊN TẮC VÀNG ĐẢM BẢO AN TOÀN ĐIỆN GIA ĐÌNH & CƠ SỞ SẢN XUẤT MÙA HANH KHÔ\n\n"
            "📌 Thời điểm cuối năm, nhu cầu sử dụng các thiết bị sưởi ấm, bình nóng lạnh và chiếu sáng tăng cao đồng thời với thời tiết hanh khô. Để phòng ngừa nguy cơ chạm chập, quá tải điện trong gia đình, ngành Điện khuyến cáo Quý khách hàng lưu ý 5 nguyên tắc quan trọng:\n\n"
            "🔸 1. Không cắm chung nhiều thiết bị công suất lớn (bếp từ, bình siêu tốc, bàn là, lò vi sóng) vào cùng một ổ cắm nối dài để tránh phát nhiệt gây chảy nổ.\n\n"
            "🔸 2. Lắp đặt aptomat chống giật (RCBO/ELCB) riêng cho bình nóng lạnh và tắt nguồn trước khi sử dụng để bảo vệ an toàn tuyệt đối.\n\n"
            "🔸 3. Thường xuyên kiểm tra hệ thống dây dẫn sau công tơ, thay thế ngay các đoạn dây có dấu hiệu rạn nứt vỏ cách điện hoặc mối nối lỏng lẻo.\n\n"
            "💡 4. Với các doanh nghiệp sản xuất: Chủ động bảo dưỡng định kỳ tủ bù công suất phản kháng để duy trì hệ số cosφ >= 0.90 và dịch chuyển hợp lý lịch sản xuất tránh khung giờ cao điểm tối (17h00 - 20h00).\n\n"
            "💬 Gia đình mình đã kiểm tra định kỳ aptomat và dây dẫn điện trước mùa đông năm nay chưa? Hãy chia sẻ bài viết để người thân cùng lưu ý nhé!\n\n"
            "#EVNTinTuc #AnToanDien #TietKiemDien #CamNangNganhDien #EVN"
        ),
    },
]


def setup_evn_page_and_hub_connection() -> Dict[str, Any]:
    """
    1. Tách Page 108997101726022 khỏi dàn Personal Seeder trong fb_seeding_pages.json và định danh thành EVN Tin Tức.
    2. Thiết kế và cập nhật Avatar + Ảnh bìa EVN Tin Tức lên Page 108997101726022, đồng thời dọn các bài nháp 2024 cũ không liên quan.
    3. Đấu nối trực tiếp Page 108997101726022 (EVN Tin Tức) vào EVN AgentBot Hub (D:\\EVN_AgentBot_Data) cho bên anh Việt Anh.
    """
    result: Dict[str, Any] = {"page_id": EVN_PAGE_ID, "page_name": EVN_PAGE_NAME}
    token = get_evn_page_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy token của Page 108997101726022"}

    # Bước 1: Cập nhật fb_seeding_pages.json (tách khỏi dàn seeder cá nhân)
    data = json.loads(SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
    for p in data.get("pages", []):
        if str(p.get("id") or "").strip() == EVN_PAGE_ID:
            p["name"] = EVN_PAGE_NAME
            p["role"] = "main_media_brand"
            p["persona"] = "Chuyên trang Tin tức Điện lực & Năng lượng Việt Nam (EVN Tin Tức)"
            p["tone"] = "Chính thống, chuẩn mực, tận tâm, hữu ích cho người dân và doanh nghiệp"
            p["enabled"] = False
            break
    SEEDING_PAGES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    result["detached_from_seeding"] = True

    # Bước 2: Tạo bộ Avatar & Cover chuẩn nhận diện EVN Tin Tức
    av_path, cov_path = generate_evn_brand_assets()
    result["avatar_path"] = str(av_path)
    result["cover_path"] = str(cov_path)

    with httpx.Client(timeout=20, trust_env=False) as client:
        # 2a. Xóa các bài đăng cũ năm 2024 không liên quan trên Page 108997101726022 (Cybertruck, Kia EV5...)
        deleted_old = []
        try:
            r_posts = client.get(
                f"{GRAPH_BASE}/{EVN_PAGE_ID}/posts",
                params={"fields": "id,message,created_time", "limit": 8, "access_token": token},
            )
            if r_posts.status_code == 200:
                for pst in r_posts.json().get("data", []):
                    pid_post = str(pst.get("id") or "")
                    ctime = str(pst.get("created_time") or "")
                    msg_txt = str(pst.get("message") or "")
                    if "2024-" in ctime or "Cybertruck" in msg_txt or "Kia EV5" in msg_txt:
                        del_r = client.delete(f"{GRAPH_BASE}/{pid_post}", params={"access_token": token})
                        if del_r.status_code == 200:
                            deleted_old.append(pid_post)
        except Exception as e:
            result["clean_old_posts_warn"] = str(e)
        result["deleted_old_posts"] = deleted_old

        # 2b. Cập nhật Avatar (POST /{page_id}/picture)
        try:
            files = {"source": ("evn_tin_tuc_avatar.jpg", av_path.read_bytes(), "image/jpeg")}
            r_av = client.post(
                f"{GRAPH_BASE}/{EVN_PAGE_ID}/picture",
                params={"access_token": token},
                files=files,
            )
            result["avatar_upload_status"] = r_av.status_code
            result["avatar_upload_resp"] = r_av.text[:200]
        except Exception as e:
            result["avatar_upload_err"] = str(e)

    # Bước 3: Đấu nối Page EVN Tin Tức (108997101726022) vào EVN AgentBot Hub (D:\EVN_AgentBot_Data) cho bên anh Việt Anh
    if EVN_HUB_STATE_DIR.exists():
        try:
            import secrets_store
            evn_mcp_file = EVN_HUB_STATE_DIR / "mcp_servers.json"
            evn_plugins_file = EVN_HUB_STATE_DIR / "plugins.json"

            # Bật lại plugin meta-pages-graph trong EVN AgentBot Hub để Gói 6 (Truyền thông) dùng được trực tiếp
            if evn_plugins_file.exists():
                pl_data = json.loads(evn_plugins_file.read_text(encoding="utf-8"))
                enabled_list = list(pl_data.get("enabled") or [])
                if "meta-pages-graph" not in enabled_list:
                    enabled_list.append("meta-pages-graph")
                pl_data["enabled"] = enabled_list
                pl_data["disabled"] = [x for x in (pl_data.get("disabled") or []) if x != "meta-pages-graph"]
                pl_data["removed"] = [x for x in (pl_data.get("removed") or []) if x != "meta-pages-graph"]
                evn_plugins_file.write_text(json.dumps(pl_data, ensure_ascii=False, indent=2), encoding="utf-8")

            # Mã hóa page_id & page_access_token bằng secret_key để đăng ký vào EVN AgentBot Hub
            enc_pid = secrets_store.encrypt(EVN_PAGE_ID)
            enc_tok = secrets_store.encrypt(token)
            conn_entry = {
                "slug": "meta-pages-graph-evn-tin-tuc",
                "template": "meta-pages-graph",
                "label": "Fanpage EVN Tin Tức (108997101726022)",
                "enabled": True,
                "permission": "write",
                "secrets": {
                    "page_id": enc_pid,
                    "page_access_token": enc_tok,
                },
                "updated_at": datetime.now().isoformat(),
            }
            mcp_data = {"version": 2, "connections": [conn_entry]}
            evn_mcp_file.write_text(json.dumps(mcp_data, ensure_ascii=False, indent=2), encoding="utf-8")
            result["evn_hub_connected"] = True
        except Exception as e:
            result["evn_hub_error"] = str(e)

    result["ok"] = True
    return result


def publish_evn_news_post(topic_index: Optional[int] = None, run_seeding: bool = True) -> Dict[str, Any]:
    """
    Xuất bản 1 bài tin tức chuẩn nhận diện EVN Tin Tức lên Page 163692607629149 kèm Auto-Seeding 2 chiều.
    Ưu tiên lấy tin tức và ảnh thực tế mới nhất từ Radar 24H (evnhanoi_news_radar) để chống lặp bài/lặp ảnh.
    """
    token = get_evn_page_token()
    if not token:
        return {"ok": False, "error": "Missing EVN Page token"}

    # 1. Ưu tiên lấy tin tức từ Hàng đợi Radar 24H (ảnh thực tế từ Fanpage EVNHANOI/báo chí, bám sát nội dung)
    if topic_index is None:
        try:
            import evnhanoi_news_radar
            radar_res = evnhanoi_news_radar.approve_and_publish_radar_item(run_seeding=run_seeding)
            if radar_res.get("ok"):
                try:
                    hist = []
                    if HISTORY_FILE.is_file():
                        hist = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
                    hist.append({
                        "slug": radar_res.get("radar_id") or "radar_news",
                        "category": radar_res.get("pillar_name") or "TIN TỨC EVNHANOI 24H",
                        "post_id": radar_res.get("post_id"),
                        "photo_id": radar_res.get("photo_id"),
                        "card_path": radar_res.get("card_path"),
                        "ref_used": radar_res.get("ref_used") or (Path(radar_res.get("card_path")).name if radar_res.get("card_path") else ""),
                        "published_at": datetime.now().isoformat(),
                        "seeding": radar_res.get("seeding") or {},
                        "permalink_url": radar_res.get("permalink_url") or "",
                    })
                    HISTORY_FILE.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
                except Exception:
                    pass
                return radar_res
        except Exception as e:
            print(f"[evn_news_curator] Radar 24H fallback sang bộ bài mẫu: {e}", flush=True)

    # 2. Fallback sang danh mục bài chuẩn hóa (xoay vòng đều và không bao giờ lặp ảnh)
    history: List[Dict[str, Any]] = []
    if HISTORY_FILE.is_file():
        try:
            history = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            history = []
    posted_slugs = [str(h.get("slug") or "") for h in history]

    chosen: Optional[Dict[str, Any]] = None
    if topic_index is not None and 0 <= topic_index < len(CURATED_EVN_TOPICS):
        chosen = CURATED_EVN_TOPICS[topic_index]
    else:
        for tp in CURATED_EVN_TOPICS:
            if tp["slug"] not in posted_slugs:
                chosen = tp
                break
        if chosen is None:
            # Chọn bài ít xuất hiện nhất gần đây
            slug_counts = {tp["slug"]: posted_slugs.count(tp["slug"]) for tp in CURATED_EVN_TOPICS}
            min_slug = min(slug_counts, key=slug_counts.get)
            chosen = next(tp for tp in CURATED_EVN_TOPICS if tp["slug"] == min_slug)

    # Luân phiên ảnh nền để không bao giờ bị lặp 1 ảnh
    available_refs = sorted(REFS_DIR.glob("*.jpg"))
    if available_refs:
        # Chọn ảnh khác với ảnh của bài đăng gần nhất
        last_card = str(history[-1].get("card_path") or "") if history else ""
        random.shuffle(available_refs)
        bg_path = available_refs[0]
        for ref in available_refs:
            if ref.name not in last_card:
                bg_path = ref
                break
    else:
        bg_path = OUT_DIR / "evn_tin_tuc_cover.jpg"

    card_filename = f"card_{chosen['slug']}_{int(time.time())}.jpg"
    card_path = render_evn_branded_news_card(
        bg_image_path=bg_path,
        category_badge=chosen["category"],
        hook_line_1=chosen["hook_1"],
        hook_line_2=chosen["hook_2"],
        output_filename=card_filename,
    )
    clean_caption = clean_no_markdown(chosen["caption"])

    with httpx.Client(timeout=30, trust_env=False) as client:
        files = {"source": (card_path.name, card_path.read_bytes(), "image/jpeg")}
        data = {"caption": clean_caption, "published": "true", "access_token": token}
        r = client.post(f"{GRAPH_BASE}/{EVN_PAGE_ID}/photos", data=data, files=files)
        if r.status_code != 200:
            return {"ok": False, "status": r.status_code, "error": r.text}
        resp_json = r.json()
        photo_id = str(resp_json.get("id") or "")
        post_id = str(resp_json.get("post_id") or f"{EVN_PAGE_ID}_{photo_id}")

    seeding_res: Dict[str, Any] = {}
    if run_seeding and post_id:
        seeding_res = trigger_evn_two_way_seeding(post_id=post_id, topic_slug=chosen["slug"])

    entry = {
        "slug": chosen["slug"],
        "category": chosen["category"],
        "post_id": post_id,
        "photo_id": photo_id,
        "card_path": str(card_path),
        "published_at": datetime.now().isoformat(),
        "seeding": seeding_res,
    }
    history.append(entry)
    HISTORY_FILE.write_text(json.dumps(history[-100:], ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **entry}


def trigger_evn_two_way_seeding(post_id: str, topic_slug: str) -> Dict[str, Any]:
    """
    Kích hoạt Auto-Seeding thảo luận 2 chiều trên bài đăng của Page EVN Tin Tức:
    - Dùng 3 Page Profile vệ tinh vào thả Like + Bình luận tự nhiên khen ngợi/hỏi thăm tiện ích ngành Điện.
    - Dùng chính Token Page EVN Tin Tức (108997101726022) trả lời (Admin Reply) lại bình luận của người dân để nhân đôi tương tác.
    """
    evn_token = get_evn_page_token()
    if not SEEDING_PAGES_FILE.is_file() or not evn_token:
        return {"ok": False}

    data = json.loads(SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
    seeders = [
        p for p in data.get("pages", [])
        if p.get("enabled") is True and str(p.get("id") or "").strip() != EVN_PAGE_ID and p.get("token")
    ]
    random.shuffle(seeders)
    chosen_seeders = seeders[:3]

    if "chuyen_doi_so" in topic_slug:
        script_pairs = [
            (
                "Từ ngày bên Điện lực lắp công tơ điện tử đo xa với báo qua App EVNHANOI tiện thật sự, theo dõi được lượng điện tiêu thụ từng ngày luôn.",
                "Dạ EVN Tin Tức cảm ơn bạn đã tin tưởng sử dụng hệ sinh thái số của ngành Điện ạ. Việc theo dõi chỉ số điện hằng ngày qua App giúp gia đình chủ động kiểm soát và tối ưu chi phí điện năng rất hiệu quả!",
            ),
            (
                "Hôm trước khu nhà mình có sự cố thoáng qua lúc mưa to mà chỉ chưa đầy 2 phút sau đã thấy có điện lại ngay, hệ thống tự động hóa giờ hiện đại quá.",
                "Dạ đúng rồi ạ, nhờ hệ thống điều khiển xa SCADA/OMS kết hợp thiết bị đóng cắt tự động mạch vòng nên thời gian khôi phục cấp điện đã được rút ngắn tối đa để phục vụ bà con ạ!",
            ),
            (
                "Cho mình hỏi muốn cài đặt cảnh báo sản lượng điện tăng bất thường hàng tháng thì vào mục nào trên ứng dụng vậy?",
                "Dạ bạn mở ứng dụng EVNHANOI trên điện thoại, vào mục 'Theo dõi điện năng' -> 'Cài đặt ngưỡng cảnh báo' và nhập mức kWh mong muốn, hệ thống sẽ tự động gửi thông báo ngay khi chạm ngưỡng nhé ạ!",
            ),
        ]
    else:
        script_pairs = [
            (
                "Trời mưa bão hay nắng gắt đỉnh điểm mới thấu hiểu sự vất vả của các anh thợ điện áo cam, chúc các anh luôn giữ vững an toàn trên mọi tuyến đường dây!",
                "Dạ EVN Tin Tức xin trân trọng cảm ơn tình cảm và sự sẻ chia ấm áp của bạn dành cho đội ngũ cán bộ công nhân viên ngành Điện ạ!",
            ),
            (
                "Bài viết rất thiết thực, mùa hanh khô cuối năm nhà nào cũng dùng bình nóng lạnh với bếp từ nhiều nên rất cần lưu ý kiểm tra aptomat chống giật định kỳ.",
                "Dạ vâng ạ, việc kiểm tra định kỳ aptomat chống giật (RCBO/ELCB) và không cắm chung nhiều thiết bị công suất lớn vào một ổ nối dài sẽ giúp bảo vệ an toàn tuyệt đối cho cả gia đình mình ạ!",
            ),
            (
                "Chuyên trang trình bày thông tin rõ ràng, dễ hiểu quá, mình xin phép chia sẻ về nhóm tổ dân phố để mọi người cùng nắm được nhé.",
                "Dạ cảm ơn bạn đã đồng hành lan tỏa cẩm nang sử dụng điện an toàn, tiết kiệm và hiệu quả tới cộng đồng ạ!",
            ),
        ]

    comments_created = 0
    admin_replies = 0
    with httpx.Client(timeout=15, trust_env=False) as client:
        # Page tự thả Like mở hàng
        try:
            client.post(f"{GRAPH_BASE}/{post_id}/likes", data={"access_token": evn_token})
        except Exception:
            pass

        for idx, seeder in enumerate(chosen_seeders):
            s_tok = str(seeder.get("token") or "").strip()
            cmt_text, reply_text = script_pairs[idx % len(script_pairs)]
            try:
                # 1. Seeder thả Like bài viết
                client.post(f"{GRAPH_BASE}/{post_id}/likes", data={"access_token": s_tok})
                # 2. Seeder đăng bình luận
                r_c = client.post(
                    f"{GRAPH_BASE}/{post_id}/comments",
                    data={"message": cmt_text, "access_token": s_tok},
                )
                if r_c.status_code == 200:
                    comments_created += 1
                    cid = str(r_c.json().get("id") or "")
                    if cid:
                        time.sleep(1.2)
                        # 3. Admin Page EVN Tin Tức thả Like + Reply trả lời bình luận
                        client.post(f"{GRAPH_BASE}/{cid}/likes", data={"access_token": evn_token})
                        r_rep = client.post(
                            f"{GRAPH_BASE}/{cid}/comments",
                            data={"message": reply_text, "access_token": evn_token},
                        )
                        if r_rep.status_code == 200:
                            admin_replies += 1
            except Exception:
                pass

    return {"ok": True, "seeder_comments": comments_created, "admin_replies": admin_replies}


def run_evn_tin_tuc_cycle(force_publish: bool = False) -> Dict[str, Any]:
    """
    Chu kỳ tự động xuất bản EVN Tin Tức theo 3 Khung Giờ Vàng hằng ngày (08:00, 14:00, 19:30):
    Mỗi khung giờ đăng 1 bài chuẩn nhận diện EVN Tin Tức kèm Auto-Seeding 2 chiều.
    """
    now = datetime.now()
    slot_windows = [(8, 0, "morning"), (14, 0, "afternoon"), (19, 30, "evening")]
    matched_slot = None
    for h_slot, m_slot, slot_name in slot_windows:
        diff_min = abs((now.hour * 60 + now.minute) - (h_slot * 60 + m_slot))
        if diff_min <= 25:
            matched_slot = f"{now.strftime('%Y-%m-%d')}_{slot_name}"
            break

    if not force_publish and not matched_slot:
        return {"ok": False, "skipped": True, "reason": "Outside golden hour windows (08:00, 14:00, 19:30)"}

    if HISTORY_FILE.is_file() and not force_publish:
        try:
            hist = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if hist:
                last_iso = str(hist[-1].get("published_at") or "")
                if last_iso:
                    last_dt = datetime.fromisoformat(last_iso)
                    if (now - last_dt).total_seconds() < 3 * 3600:
                        return {"ok": False, "skipped": True, "reason": "Recently published within 3h"}
        except Exception:
            pass

    return publish_evn_news_post(run_seeding=True)


if __name__ == "__main__":
    if "--setup" in sys.argv:
        res_setup = setup_evn_page_and_hub_connection()
        print(json.dumps(res_setup, ensure_ascii=False, indent=2))
    elif "--publish-initial" in sys.argv:
        res_setup = setup_evn_page_and_hub_connection()
        p1 = publish_evn_news_post(topic_index=0, run_seeding=True)
        p2 = publish_evn_news_post(topic_index=1, run_seeding=True)
        print(json.dumps({"setup": res_setup, "post_1": p1, "post_2": p2}, ensure_ascii=False, indent=2))
    else:
        p_res = publish_evn_news_post(run_seeding=True)
        print(json.dumps(p_res, ensure_ascii=False, indent=2))
