# -*- coding: utf-8 -*-
"""Bộ dựng & ghép lớp Key Visual Hội thảo EVNHANOI (V6 - Chuẩn phong cách & font chữ mẫu EVN, Bố cục Siêu Thoáng).

Cải tiến trọng tâm theo yêu cầu "thiết kế cho thông thoáng":
1. Loại bỏ hoàn toàn sự trùng lặp thông tin (không lặp lại bảng Thời gian/Đề tài 2 lần), dành trọn không gian
   trung tâm nền trắng (#FFFFFF) rộng rãi, thoáng mắt cho 05 Diễn giả (chân dung lớn 218px, nhiều khoảng thở trắng)
   và 1 dải Tiến trình Chương trình 5 bước thanh thoát.
2. Mở rộng chiều cao vùng Header (y = 0..326) để cụm Tiêu đề 3 tầng (Trắng - Vàng Cam Condensed - Trắng) và
   Viên nang Lịch trắng có khoảng cách thoáng đạt; bên phải là cảnh Hồ Gươm Tháp Rùa nắng sáng và Kỹ sư áo cam EVNHANOI.
3. Giữ nguyên 100% hệ font chữ, màu sắc (Xanh Navy #002D72, Vàng Cam #FFA700, Đỏ #D71E18 trên nền Trắng #FFFFFF)
   và Chân trang 4 cột chuẩn mẫu Điện lực EVN (`photo_5983.jpg`).
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import List, Optional
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ASSETS_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evn_key_visual\assets")
REFS_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evn_key_visual\viet_anh_refs")
FONT_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\skills\form-video-tin-tuc-1\assets\fonts")
ATTACH_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\attachments")
OUT_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evn_key_visual")


def _get_font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    fp = FONT_DIR / f"be-vietnam-pro-{weight}.ttf"
    if fp.exists():
        return ImageFont.truetype(str(fp), size)
    return ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", size)


def _crop_fill(img_path: Path, target_w: int, target_h: int, focus_x: float = 0.5, focus_y: float = 0.25) -> Image.Image:
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    target_ratio = target_w / float(target_h)
    src_ratio = w / float(h)
    if src_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = int((w - new_w) * focus_x)
        left = max(0, min(w - new_w, left))
        im = im.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target_ratio)
        top = int((h - new_h) * focus_y)
        top = max(0, min(h - new_h, top))
        im = im.crop((0, top, w, top + new_h))
    return im.resize((target_w, target_h), Image.Resampling.LANCZOS)


def _extract_blue_studio_worker(img_path: Path, target_h: int) -> Optional[Image.Image]:
    """Tách nền xanh coban studio (`ref_1.jpg`) lấy chân dung kỹ sư EVNHANOI áo cam mũ trắng."""
    if not img_path.exists():
        return None
    im = Image.open(img_path).convert("RGBA")
    w, h = im.size
    crop_im = im.crop((int(w * 0.16), int(h * 0.12), int(w * 0.84), int(h * 0.72)))
    cw, ch = crop_im.size
    new_w = int(cw * (target_h / float(ch)))
    crop_im = crop_im.resize((new_w, target_h), Image.Resampling.LANCZOS)

    px = crop_im.load()
    alpha = Image.new("L", (new_w, target_h), 255)
    apx = alpha.load()
    for y in range(target_h):
        for x in range(new_w):
            r, g, b, _ = px[x, y]
            if b > 95 and r < 70 and (b - r) > 75 and (b - g) > 38:
                apx[x, y] = 0
            elif b > 85 and r < 95 and (b - r) > 55 and (b - g) > 25:
                ratio = max(0.0, min(1.0, (75.0 - (b - r)) / 20.0))
                apx[x, y] = int(255 * ratio)
                px[x, y] = (r, g, min(b, max(r, g) + 15), 255)
            else:
                apx[x, y] = 255

    alpha = alpha.filter(ImageFilter.GaussianBlur(radius=0.8))
    crop_im.putalpha(alpha)
    return crop_im


def _draw_gradient_headline(canvas: Image.Image, center_x: int, y: int, text: str, font_size: int = 58, stretch_y: float = 1.20):
    """Vẽ chữ tiêu đề Vàng Cam đậm chuyển sắc (giống dòng LỊCH TẠM NGỪNG CUNG CẤP ĐIỆN trong ảnh mẫu)."""
    font = _get_font(900, font_size)
    dummy = ImageDraw.Draw(canvas)
    bb = dummy.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0] + 24
    th = bb[3] - bb[1] + 24

    txt_mask = Image.new("L", (tw, th), 0)
    mdraw = ImageDraw.Draw(txt_mask)
    mdraw.text((12 - bb[0], 12 - bb[1]), text, font=font, fill=255)

    grad = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for py in range(th):
        t = py / float(max(1, th - 1))
        r = int(255 * (1 - t) + 235 * t)
        g = int(206 * (1 - t) + 120 * t)
        b = int(38 * (1 - t) + 0 * t)
        gdraw.line([(0, py), (tw, py)], fill=(r, g, b, 255))

    sh_h = int(th * stretch_y)
    txt_mask_s = txt_mask.resize((tw, sh_h), Image.Resampling.LANCZOS)
    grad_s = grad.resize((tw, sh_h), Image.Resampling.LANCZOS)

    shadow = Image.new("RGBA", (tw + 12, sh_h + 12), (0, 0, 0, 0))
    shadow.paste((0, 14, 48, 215), (6, 6), txt_mask_s)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=3))

    px_x = center_x - tw // 2
    canvas.alpha_composite(shadow, (px_x - 2, y - 2))
    canvas.paste(grad_s, (px_x, y), txt_mask_s)


def _draw_calendar_icon(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 38):
    """Vẽ icon Lịch + Đồng hồ đỏ trắng chuẩn phong cách EVN."""
    draw.rounded_rectangle((x, y + 4, x + size, y + size + 2), radius=7, fill=(255, 255, 255, 255), outline=(215, 30, 24, 255), width=2)
    draw.rounded_rectangle((x, y + 4, x + size, y + 15), radius=6, fill=(215, 30, 24, 255))
    draw.rounded_rectangle((x + 8, y, x + 13, y + 8), radius=2, fill=(0, 45, 114, 255))
    draw.rounded_rectangle((x + size - 13, y, x + size - 8, y + 8), radius=2, fill=(0, 45, 114, 255))
    for r_i in range(2):
        for c_i in range(3):
            dx = x + 7 + c_i * 8
            dy = y + 20 + r_i * 7
            draw.rectangle((dx, dy, dx + 4, dy + 4), fill=(215, 30, 24, 255) if (r_i + c_i) % 2 == 0 else (0, 45, 114, 255))
    cx, cy = x + size - 4, y + size - 2
    draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(255, 255, 255, 255), outline=(215, 30, 24, 255), width=2)
    draw.line([(cx, cy), (cx, cy - 4)], fill=(0, 45, 114, 255), width=2)
    draw.line([(cx, cy), (cx + 4, cy)], fill=(215, 30, 24, 255), width=2)


def _crop_portrait_circle(img_path: Path, size: int, crop_box_ratio=None) -> Image.Image:
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    if crop_box_ratio:
        rx1, ry1, rx2, ry2 = crop_box_ratio
        im = im.crop((int(w * rx1), int(h * ry1), int(w * rx2), int(h * ry2)))
        w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = max(0, int((h - side) * 0.12))
    im = im.crop((left, top, left + side, top + side)).resize((size, size), Image.Resampling.LANCZOS)

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im.convert("RGBA"), (0, 0), mask)
    return out


def _draw_text_shadow(draw: ImageDraw.ImageDraw, pos, text: str, font, fill, shadow=(0, 14, 48, 220), offset=2):
    x, y = pos
    for dx in (-offset, 0, offset):
        for dy in (-offset, 0, offset):
            if dx != 0 or dy != 0:
                draw.text((x + dx, y + dy), text, font=font, fill=shadow)
    draw.text((x, y), text, font=font, fill=fill)


def _wrap_lines(draw, text: str, font, max_w: int) -> List[str]:
    words = text.split()
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        bb = draw.textbbox((0, 0), test, font=font)
        if bb[2] - bb[0] <= max_w:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def composite_evn_key_visual(
    bg_image_path: Optional[Path] = None,
    user_request: str = "",
) -> Path:
    """Dựng Key Visual Poster 1920x1080 chuẩn mẫu EVN với bố cục siêu thông thoáng, rộng rãi."""
    W, H = 1920, 1080

    # =========================================================================
    # 1. NỀN XANH NAVY ĐIỆN LỰC & BANNER TRÊN CÙNG MỞ RỘNG THOÁNG ĐẠT (y = 0..324)
    # =========================================================================
    canvas = Image.new("RGBA", (W, H), (0, 38, 108, 255))
    draw = ImageDraw.Draw(canvas)
    for y in range(H):
        ty = y / float(H)
        r = int(0 * (1 - ty) + 2 * ty)
        g = int(48 * (1 - ty) + 32 * ty)
        b = int(132 * (1 - ty) + 92 * ty)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    ref_sky = REFS_DIR / "ref_6.jpg"
    ref_worker_studio = REFS_DIR / "ref_1.jpg"
    ref_khue_van = REFS_DIR / "ref_9.jpg"

    # Bên trái dưới thẻ trắng: hòa trộn chìm nhẹ Khuê Văn Các (opacity 18%) tạo chiều sâu văn hóa Hà Nội
    if ref_khue_van.exists():
        kv_w, kv_h = 520, 324
        kv_im = _crop_fill(ref_khue_van, kv_w, kv_h, focus_x=0.5, focus_y=0.22).convert("RGBA")
        kv_mask = Image.new("L", (kv_w, kv_h), 0)
        mp_kv = kv_mask.load()
        for py in range(kv_h):
            for px in range(kv_w):
                vx = max(0.0, 1.0 - (px / float(kv_w)) ** 1.2)
                mp_kv[px, py] = int(42 * vx)
        canvas.paste(kv_im, (0, 0), kv_mask)

    # Bên phải Header (x = 1140..1920, y = 0..324): Cảnh Hồ Gươm Tháp Rùa bầu trời nắng sáng + Kỹ sư áo cam EVNHANOI
    if ref_sky.exists():
        sky_w, sky_h = 780, 324
        im_full = Image.open(ref_sky).convert("RGB")
        fw, fh = im_full.size
        im_left_scenery = im_full.crop((0, int(fh * 0.06), int(fw * 0.47), int(fh * 0.84)))
        sky_im = im_left_scenery.resize((sky_w, sky_h), Image.Resampling.LANCZOS)
        sky_im = ImageEnhance.Brightness(sky_im).enhance(1.08)
        sky_im = ImageEnhance.Color(sky_im).enhance(1.12)
        sky_rgba = sky_im.convert("RGBA")

        sky_mask = Image.new("L", (sky_w, sky_h), 0)
        mp = sky_mask.load()
        for py in range(sky_h):
            for px in range(sky_w):
                vx = min(1.0, (px / 260.0) ** 1.4)
                mp[px, py] = int(245 * vx)
        canvas.paste(sky_rgba, (W - sky_w, 0), sky_mask)

    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(sun)
    sdraw.ellipse((1710, -70, 1960, 170), fill=(255, 250, 210, 215))
    sun = sun.filter(ImageFilter.GaussianBlur(radius=40))
    canvas = Image.alpha_composite(canvas, sun)

    worker_cutout = _extract_blue_studio_worker(ref_worker_studio, target_h=316)
    if worker_cutout is not None:
        canvas.alpha_composite(worker_cutout, (1515, 6))

    draw = ImageDraw.Draw(canvas)

    # =========================================================================
    # 2. THẺ TRẮNG GÓC TRÁI TRÊN (Logo EVNHANOI + CÔNG TY ĐIỆN LỰC TỪ LIÊM)
    # =========================================================================
    badge_w, badge_h = 390, 162
    draw.rounded_rectangle(
        (22, 18, 22 + badge_w, 18 + badge_h),
        radius=20,
        fill=(255, 255, 255, 255),
        outline=(210, 225, 245, 255),
        width=2,
    )
    logo_path = ASSETS_DIR / "brand_logo.jpg"
    if logo_path.exists():
        logo_im = Image.open(logo_path).convert("RGBA")
        logo_im.thumbnail((245, 94), Image.Resampling.LANCZOS)
        lx = 22 + (badge_w - logo_im.width) // 2
        canvas.paste(logo_im, (lx, 26), logo_im)

    f_unit = _get_font(800, 20)
    unit_txt = "CÔNG TY ĐIỆN LỰC TỪ LIÊM"
    ubb = draw.textbbox((0, 0), unit_txt, font=f_unit)
    draw.text(
        (22 + (badge_w - (ubb[2] - ubb[0])) // 2, 134),
        unit_txt,
        font=f_unit,
        fill=(0, 45, 114, 255),
    )

    # Nhãn kỷ niệm 23/11 gọn gàng ngay dưới thẻ Logo góc trái (giúp phần bảng dưới hoàn toàn thông thoáng)
    draw.rounded_rectangle(
        (22, 196, 22 + badge_w, 242),
        radius=23,
        fill=(215, 30, 24, 245),
        outline=(255, 212, 80, 240),
        width=2,
    )
    f_anni_tag = _get_font(800, 14)
    anni_str = "CHÀO MỪNG NGÀY DI SẢN VĂN HÓA VN 23/11"
    abb = draw.textbbox((0, 0), anni_str, font=f_anni_tag)
    draw.text((22 + (badge_w - (abb[2] - abb[0])) // 2, 210), anni_str, font=f_anni_tag, fill=(255, 255, 255, 255))

    # =========================================================================
    # 3. CỤM TIÊU ĐỀ 3 TẦNG THOÁNG RỘNG + VIÊN NANG LỊCH TRẮNG (x = 420..1500)
    # =========================================================================
    header_cx = 955
    f_h1 = _get_font(800, 35)
    f_h3 = _get_font(800, 33)

    h1_txt = "HỘI THẢO CHUYÊN ĐỀ"
    h1_bb = draw.textbbox((0, 0), h1_txt, font=f_h1)
    _draw_text_shadow(
        draw,
        (header_cx - (h1_bb[2] - h1_bb[0]) // 2, 18),
        h1_txt,
        f_h1,
        (255, 255, 255, 255),
        offset=2,
    )

    _draw_gradient_headline(canvas, header_cx, 66, "VĂN HOÁ ĐIỆN LỰC THỦ ĐÔ", font_size=56, stretch_y=1.20)
    draw = ImageDraw.Draw(canvas)

    h3_txt = "TRONG DÒNG CHẢY VĂN HOÁ HÀ NỘI"
    h3_bb = draw.textbbox((0, 0), h3_txt, font=f_h3)
    _draw_text_shadow(
        draw,
        (header_cx - (h3_bb[2] - h3_bb[0]) // 2, 162),
        h3_txt,
        f_h3,
        (255, 255, 255, 255),
        offset=2,
    )

    # Viên nang trắng bo tròn có khoảng thở rộng rãi (y = 226..288)
    pill_w = 1010
    pill_x1 = header_cx - pill_w // 2
    pill_y1, pill_y2 = 226, 288
    draw.rounded_rectangle(
        (pill_x1, pill_y1, pill_x1 + pill_w, pill_y2),
        radius=31,
        fill=(255, 255, 255, 255),
        outline=(220, 232, 248, 255),
        width=2,
    )
    _draw_calendar_icon(draw, pill_x1 + 26, pill_y1 + 10, size=38)

    f_pill_b = _get_font(800, 22)
    segments = [
        ("Thời gian: ", (0, 45, 114, 255)),
        ("08h30", (215, 30, 24, 255)),
        (" ngày ", (0, 45, 114, 255)),
        ("23/11/2026", (215, 30, 24, 255)),
        ("   •   Tại: ", (0, 45, 114, 255)),
        ("Hội trường Công ty Điện lực Từ Liêm", (215, 30, 24, 255)),
    ]
    seg_total_w = sum(draw.textbbox((0, 0), s_txt, font=f_pill_b)[2] for s_txt, _ in segments)
    cur_px = pill_x1 + 78 + (pill_w - 96 - seg_total_w) // 2
    for s_txt, s_col in segments:
        draw.text((cur_px, pill_y1 + 17), s_txt, font=f_pill_b, fill=s_col)
        cur_px += draw.textbbox((0, 0), s_txt, font=f_pill_b)[2]

    # =========================================================================
    # 4. THÂN BẢNG TRẮNG SIÊU THOÁNG (y = 314..914, x = 22..1898)
    # =========================================================================
    table_x1, table_x2 = 22, 1898
    table_y1, table_y2 = 314, 914

    draw.rounded_rectangle(
        (table_x1, table_y1, table_x2, table_y2),
        radius=18,
        fill=(255, 255, 255, 255),
        outline=(180, 200, 228, 255),
        width=2,
    )

    # Thanh tiêu đề Xanh Navy chuẩn mẫu EVN (y = 314..366)
    sh_y1, sh_y2 = 314, 366
    draw.rounded_rectangle((table_x1, sh_y1, table_x2, sh_y2), radius=18, fill=(0, 50, 135, 255))
    draw.rectangle((table_x1, sh_y1 + 18, table_x2, sh_y2), fill=(0, 50, 135, 255))

    f_th = _get_font(800, 19)
    sh_title = "DIỄN GIẢ KHÁCH MỜI & CÁC CHỦ ĐỀ THAM LUẬN TRỌNG TÂM TẠI HỘI THẢO"
    sbb = draw.textbbox((0, 0), sh_title, font=f_th)
    draw.text((W // 2 - (sbb[2] - sbb[0]) // 2, sh_y1 + 14), sh_title, font=f_th, fill=(255, 255, 255, 255))

    # --- 5 CỘT KHÁCH MỜI THÔNG THOÁNG (y = 366..816, cao 450px nhiều khoảng trắng) ---
    guests = [
        {
            "name": "Nhà văn Nguyễn Ngọc Tiến",
            "role": "Nhà văn, Nhà khảo cứu văn hóa Hà Nội",
            "topic": "Chủ đề: Dòng điện & hành trình hiện đại hóa, ký ức đô thị Thủ đô",
            "img": ASSETS_DIR / "guest_3.jpg",
            "crop": (0.24, 0.12, 0.76, 0.70),
        },
        {
            "name": "PGS.TS Từ Thị Loan",
            "role": "Nguyên Quyền Viện trưởng Viện VHNTQG",
            "topic": "Chủ đề: Bảo tồn di sản & giá trị truyền thống trong dòng chảy Hà Nội",
            "img": ASSETS_DIR / "guest_2.jpg",
            "crop": (0.30, 0.05, 0.70, 0.60),
        },
        {
            "name": "PGS.TS Vũ Thanh Vân",
            "role": "GĐ TT Thông tin KH - HV Báo chí & Tuyên truyền",
            "topic": "Chủ đề: Văn hóa người thợ điện Thủ đô & trách nhiệm cộng đồng",
            "img": ASSETS_DIR / "guest_5.jpg",
            "crop": (0.24, 0.04, 0.76, 0.44),
        },
        {
            "name": "Chuyên gia Nguyễn Đình Thành",
            "role": "Chuyên gia Văn hóa DN & Truyền thông",
            "topic": "Chủ đề: Từ văn hóa phục vụ đến trải nghiệm khách hàng thời đại số",
            "img": ASSETS_DIR / "guest_1.jpg",
            "crop": (0.20, 0.08, 0.80, 0.68),
        },
        {
            "name": "Ông Nguyễn Viết Quang",
            "role": "Nguyên Tổng Giám đốc Điện lực Hà Nội",
            "topic": "Chủ đề: Dấu ấn lịch sử & truyền thống tự hào ngành Điện Thủ đô",
            "img": ASSETS_DIR / "guest_4.jpg",
            "crop": (0.18, 0.05, 0.64, 0.68),
        },
    ]

    speaker_bot_y = 816
    col_w = (table_x2 - table_x1) / 5.0
    avatar_size = 216
    f_gname = _get_font(800, 20)
    f_grole = _get_font(600, 15)
    f_gtopic = _get_font(700, 15)

    for idx, g in enumerate(guests):
        gx1 = int(table_x1 + idx * col_w)
        gx2 = int(table_x1 + (idx + 1) * col_w)
        gcx = (gx1 + gx2) // 2

        if idx % 2 == 1:
            draw.rectangle((gx1 + 1, sh_y2 + 1, gx2 - 1, speaker_bot_y - 1), fill=(248, 251, 255, 255))
        if idx > 0:
            draw.line([(gx1, sh_y2), (gx1, speaker_bot_y)], fill=(205, 218, 238, 255), width=2)

        # Khoảng đệm trắng rộng rãi phía trên avatar (28px)
        av_y = sh_y2 + 26
        ring_r = avatar_size // 2 + 6
        draw.ellipse(
            (gcx - ring_r, av_y - 6, gcx + ring_r, av_y + avatar_size + 6),
            fill=(245, 158, 11, 255),
            outline=(0, 50, 135, 255),
            width=3,
        )
        if g["img"].exists():
            av_im = _crop_portrait_circle(g["img"], avatar_size, g["crop"])
            canvas.paste(av_im, (gcx - avatar_size // 2, av_y), av_im)

        ny = av_y + avatar_size + 18
        nbb = draw.textbbox((0, 0), g["name"], font=f_gname)
        draw.text((gcx - (nbb[2] - nbb[0]) // 2, ny), g["name"], font=f_gname, fill=(215, 30, 24, 255))

        ry = ny + 30
        for ln in _wrap_lines(draw, g["role"], f_grole, (gx2 - gx1) - 32)[:2]:
            rbb = draw.textbbox((0, 0), ln, font=f_grole)
            draw.text((gcx - (rbb[2] - rbb[0]) // 2, ry), ln, font=f_grole, fill=(0, 45, 114, 255))
            ry += 21

        # Thẻ Chủ đề tham luận thoáng rộng ở chân cột
        tbox_top = 720
        tbox_bot = speaker_bot_y - 18
        draw.rounded_rectangle(
            (gx1 + 18, tbox_top, gx2 - 18, tbox_bot),
            radius=12,
            fill=(238, 246, 255, 255),
            outline=(147, 197, 253, 255),
            width=1,
        )
        t_lines = _wrap_lines(draw, g["topic"], f_gtopic, (gx2 - gx1) - 52)[:2]
        ty_cur = tbox_top + (tbox_bot - tbox_top - len(t_lines) * 22) // 2 - 2
        for ln in t_lines:
            if ln.startswith("Chủ đề:"):
                lbl_cd = "Chủ đề:"
                rest_cd = ln[len(lbl_cd):]
                w_lbl = draw.textbbox((0, 0), lbl_cd, font=f_gtopic)[2]
                w_all = draw.textbbox((0, 0), ln, font=f_gtopic)[2]
                sx = gcx - w_all // 2
                draw.text((sx, ty_cur), lbl_cd, font=f_gtopic, fill=(215, 30, 24, 255))
                draw.text((sx + w_lbl, ty_cur), rest_cd, font=f_gtopic, fill=(15, 23, 42, 255))
            else:
                tbb = draw.textbbox((0, 0), ln, font=f_gtopic)
                draw.text((gcx - (tbb[2] - tbb[0]) // 2, ty_cur), ln, font=f_gtopic, fill=(15, 23, 42, 255))
            ty_cur += 22

    # --- DẢI TIẾN TRÌNH CHƯƠNG TRÌNH 5 BƯỚC NGANG THOÁNG ĐẠT (y = 816..914) ---
    draw.line([(table_x1, speaker_bot_y), (table_x2, speaker_bot_y)], fill=(185, 202, 225, 255), width=2)
    draw.rounded_rectangle(
        (table_x1 + 2, speaker_bot_y + 2, table_x2 - 2, table_y2 - 2),
        radius=16,
        fill=(244, 248, 255, 255),
    )

    # Nhãn CHƯƠNG TRÌNH bên trái
    draw.rounded_rectangle((table_x1 + 22, speaker_bot_y + 20, table_x1 + 226, table_y2 - 20), radius=12, fill=(0, 50, 135, 255))
    f_plbl = _get_font(800, 17)
    draw.text((table_x1 + 42, speaker_bot_y + 37), "CHƯƠNG TRÌNH", font=f_plbl, fill=(255, 212, 60, 255))

    prog_steps = [
        ("Phần 1:", "Khai mạc Hội thảo"),
        ("Phần 2:", "Phim: Dòng điện trong dòng chảy văn hoá HN"),
        ("Phần 3:", "Tham luận của 05 khách mời"),
        ("Phần 4:", "Thảo luận mở"),
        ("Phần 5:", "Tiệc văn hoá"),
    ]
    px_cur = table_x1 + 248
    step_w_list = [255, 450, 330, 245, 245]
    f_s_red = _get_font(800, 16)
    f_s_blk = _get_font(700, 16)
    for (s_lbl, s_val), sw in zip(prog_steps, step_w_list):
        draw.rounded_rectangle(
            (px_cur, speaker_bot_y + 18, px_cur + sw, table_y2 - 18),
            radius=12,
            fill=(255, 255, 255, 255),
            outline=(185, 205, 235, 255),
            width=1,
        )
        w_l = draw.textbbox((0, 0), s_lbl + " ", font=f_s_red)[2]
        w_v = draw.textbbox((0, 0), s_val, font=f_s_blk)[2]
        sx_p = px_cur + (sw - (w_l + w_v)) // 2
        draw.text((sx_p, speaker_bot_y + 37), s_lbl, font=f_s_red, fill=(215, 30, 24, 255))
        draw.text((sx_p + w_l, speaker_bot_y + 37), s_val, font=f_s_blk, fill=(15, 23, 42, 255))
        px_cur += sw + 18

    # =========================================================================
    # 5. CHÂN TRANG XANH NAVY CHUẨN MẪU EVN (y = 930..1062, x = 22..1898)
    # =========================================================================
    fy1, fy2 = 930, 1062
    draw.rounded_rectangle(
        (table_x1, fy1, table_x2, fy2),
        radius=16,
        fill=(0, 36, 98, 255),
        outline=(147, 197, 253, 220),
        width=2,
    )

    for div_x in (430, 880, 1295):
        draw.line([(div_x, fy1 + 18), (div_x, fy2 - 18)], fill=(147, 197, 253, 180), width=2)

    # Cột Footer 1: Icon Quả địa cầu + WEBSITE EVNHANOI
    gx_c, gy_c, gr = 82, (fy1 + fy2) // 2, 36
    draw.ellipse((gx_c - gr, gy_c - gr, gx_c + gr, gy_c + gr), outline=(255, 255, 255, 255), width=3)
    draw.ellipse((gx_c - gr // 2, gy_c - gr, gx_c + gr // 2, gy_c + gr), outline=(255, 255, 255, 255), width=2)
    draw.line([(gx_c - gr, gy_c), (gx_c + gr, gy_c)], fill=(255, 255, 255, 255), width=2)
    draw.line([(gx_c - gr + 6, gy_c - 17), (gx_c + gr - 6, gy_c - 17)], fill=(255, 255, 255, 255), width=2)
    draw.line([(gx_c - gr + 6, gy_c + 17), (gx_c + gr - 6, gy_c + 17)], fill=(255, 255, 255, 255), width=2)
    draw.line([(gx_c, gy_c - gr), (gx_c, gy_c + gr)], fill=(255, 255, 255, 255), width=2)
    draw.text((138, fy1 + 30), "WEBSITE", font=_get_font(800, 21), fill=(255, 208, 44, 255))
    draw.text((138, fy1 + 64), "evnhanoi.vn", font=_get_font(700, 21), fill=(255, 255, 255, 255))

    # Cột Footer 2: Icon Facebook tròn + ĐƠN VỊ TỔ CHỨC
    fx_c, fy_c, fr = 500, (fy1 + fy2) // 2, 36
    draw.ellipse((fx_c - fr, fy_c - fr, fx_c + fr, fy_c + fr), outline=(255, 255, 255, 255), width=3)
    draw.text((fx_c - 11, fy_c - 29), "f", font=_get_font(900, 50), fill=(255, 255, 255, 255))
    draw.text((556, fy1 + 30), "ĐƠN VỊ TỔ CHỨC", font=_get_font(800, 21), fill=(255, 208, 44, 255))
    draw.text((556, fy1 + 64), "Công ty Điện lực Từ Liêm", font=_get_font(700, 20), fill=(255, 255, 255, 255))

    # Cột Footer 3: Logo EVNHANOI trong khung vuông trắng + APP EVNHANOI CSKH
    draw.rounded_rectangle((908, fy1 + 20, 996, fy2 - 20), radius=12, fill=(255, 255, 255, 255))
    if logo_path.exists():
        l_sm = Image.open(logo_path).convert("RGBA")
        l_sm.thumbnail((76, 76), Image.Resampling.LANCZOS)
        canvas.paste(l_sm, (908 + (88 - l_sm.width) // 2, fy1 + 20 + (92 - l_sm.height) // 2), l_sm)
    draw.text((1014, fy1 + 30), "APP EVNHANOI", font=_get_font(800, 21), fill=(255, 208, 44, 255))
    draw.text((1014, fy1 + 64), "TỔNG ĐÀI: 1900 1288", font=_get_font(800, 18), fill=(56, 189, 248, 255))

    # Cột Footer 4: 03 Chủ đề trọng tâm (Trình bày gọn gàng, không trùng lặp với thanh Chương trình)
    draw.text((1322, fy1 + 14), "03 Chủ đề trao đổi trọng tâm:", font=_get_font(800, 18), fill=(255, 208, 44, 255))
    f_bul = _get_font(600, 15)
    draw.text((1322, fy1 + 44), "• Dòng điện và hành trình hiện đại hóa Thủ đô", font=f_bul, fill=(255, 255, 255, 255))
    draw.text((1322, fy1 + 69), "• Văn hóa người thợ điện Thủ đô trong dòng chảy văn hóa HN", font=f_bul, fill=(255, 255, 255, 255))
    draw.text((1322, fy1 + 94), "• Từ văn hóa phục vụ đến trải nghiệm khách hàng thời đại số", font=f_bul, fill=(255, 255, 255, 255))

    ATTACH_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    out_path = ATTACH_DIR / f"Key_Visual_EVNHANOI_23_11_{ts}.jpg"
    rgb_final = canvas.convert("RGB")
    rgb_final.save(str(out_path), "JPEG", quality=96, subsampling=0)
    shutil.copy2(out_path, ATTACH_DIR / "Key_Visual_Hoi_Thao_Van_Hoa_Dien_Luc_EVNHANOI_23_11.jpg")
    shutil.copy2(out_path, OUT_DIR / "key_visual_evnhanoi_23_11_v6_airy.jpg")
    return out_path
