"""
Script thiet ke Avatar & Cover Banner chuyen nghiep va cap nhat len Fanpage Thu Vien Prompt
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import httpx
import json

SERVER_DIR = Path(__file__).resolve().parent.parent / "server"
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "thuvienprompt_media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SERVER_DIR))

import fb_group_curator

PAGE_ID = "1492839623905509"
PAGE_KEY = "thuvien_prompt"


def create_avatar_square(raw_img_path: Path, out_path: Path) -> bool:
    """Bien tap anh Avatar 1024x1024 tron tria, sang trong mang chat cong nghe cao."""
    try:
        w, h = 1024, 1024
        base = Image.new("RGB", (w, h), (18, 18, 24))

        if raw_img_path.exists():
            with Image.open(raw_img_path) as raw:
                raw_rgb = raw.convert("RGB")
                raw_resized = raw_rgb.resize((w, h), Image.Resampling.LANCZOS)
                base.paste(raw_resized, (0, 0))

        draw = ImageDraw.Draw(base)

        # Vien kep phat sang tron (Neon Violet & Neon Teal)
        center = (w // 2, h // 2)
        radius = 480
        draw.ellipse(
            [(center[0] - radius, center[1] - radius), (center[0] + radius, center[1] + radius)],
            outline=(124, 58, 237),
            width=6,
        )
        draw.ellipse(
            [(center[0] - radius + 8, center[1] - radius + 8), (center[0] + radius - 8, center[1] + radius - 8)],
            outline=(13, 148, 136),
            width=3,
        )

        # Nhan thuong hieu o duoi
        font_path = DATA_DIR / "fonts" / "BeVietnamPro-Bold.ttf"
        f_brand = ImageFont.truetype(str(font_path), 36) if font_path.exists() else ImageFont.load_default()
        f_sub = ImageFont.truetype(str(font_path), 20) if font_path.exists() else ImageFont.load_default()

        # Pill brand banner duoi chan
        badge_text = "THƯ VIỆN PROMPT"
        bb = draw.textbbox((0, 0), badge_text, font=f_brand)
        bw = bb[2] - bb[0] + 50
        bh = 58
        bx = (w - bw) // 2
        by = h - 140

        draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=29, fill=(15, 23, 42), outline=(13, 148, 136), width=2)
        draw.text((bx + 25, by + 9), badge_text, font=f_brand, fill=(255, 255, 255))

        base.save(str(out_path), "JPEG", quality=95)
        print(f"[create_avatar] Saved avatar to {out_path}")
        return True
    except Exception as e:
        print(f"[create_avatar error] {e}", file=sys.stderr)
        return False


def create_cover_banner(out_path: Path) -> bool:
    """Thiet ke Cover Banner 1640x624 chuan Facebook Desktop & Mobile cho Thu Vien Prompt."""
    try:
        w, h = 1640, 624
        img = Image.new("RGB", (w, h), (18, 18, 24))
        draw = ImageDraw.Draw(img)

        # 1. Gradient Background Deep Violet to Deep Navy
        for x in range(w):
            rx = x / w
            for y in range(0, h, 4):
                ry = y / h
                r_c = int(18 + ry * 12 + rx * 8)
                g_c = int(18 + ry * 10 + rx * 20)
                b_c = int(35 + ry * 35 + rx * 30)
                draw.rectangle([(x, y), (x, min(h, y + 4))], fill=(r_c, g_c, b_c))

        # 2. Cac duong luoi cong nghe tinh te (Subtle Cyber Grid)
        for gy in range(0, h, 60):
            draw.line([(0, gy), (w, gy)], fill=(30, 41, 59), width=1)
        for gx in range(0, w, 80):
            draw.line([(gx, 0), (gx, h)], fill=(30, 41, 59), width=1)

        # 3. Vien bo vien phat sang kep
        draw.rectangle([(16, 16), (w - 16, h - 16)], outline=(124, 58, 237), width=3)
        draw.rectangle([(22, 22), (w - 22, h - 22)], outline=(13, 148, 136), width=1)

        font_dir = DATA_DIR / "fonts"
        f_bold = font_dir / "BeVietnamPro-Bold.ttf"
        f_semi = font_dir / "BeVietnamPro-SemiBold.ttf"

        font_top = ImageFont.truetype(str(f_semi), 20) if f_semi.exists() else ImageFont.load_default()
        font_brand = ImageFont.truetype(str(f_bold), 62) if f_bold.exists() else ImageFont.load_default()
        font_tag = ImageFont.truetype(str(f_bold), 28) if f_bold.exists() else ImageFont.load_default()
        font_sub = ImageFont.truetype(str(f_semi), 22) if f_semi.exists() else ImageFont.load_default()
        font_card_h = ImageFont.truetype(str(f_bold), 21) if f_bold.exists() else ImageFont.load_default()
        font_card_b = ImageFont.truetype(str(f_semi), 17) if f_semi.exists() else ImageFont.load_default()
        font_foot = ImageFont.truetype(str(f_bold), 22) if f_bold.exists() else ImageFont.load_default()

        # 4. Top Eyebrow Badge
        eyebrow = "HỆ SINH THÁI TỰ ĐỘNG HÓA AI & MARKETING  •  NOVA MEDIA"
        e_bb = draw.textbbox((0, 0), eyebrow, font=font_top)
        e_w = e_bb[2] - e_bb[0] + 40
        e_x = (w - e_w) // 2
        draw.rounded_rectangle((e_x, 42, e_x + e_w, 82), radius=20, fill=(30, 27, 75), outline=(124, 58, 237), width=2)
        draw.text((e_x + 20, 50), eyebrow, font=font_top, fill=(196, 181, 253))

        # 5. Brand Name chính giữa to hoành tráng
        brand_title = "THƯ VIỆN PROMPT"
        b_bb = draw.textbbox((0, 0), brand_title, font=font_brand)
        b_w = b_bb[2] - b_bb[0]
        # Do bong chu
        draw.text(((w - b_w) // 2 + 3, 98 + 3), brand_title, font=font_brand, fill=(0, 0, 0))
        draw.text(((w - b_w) // 2, 98), brand_title, font=font_brand, fill=(255, 255, 255))

        # 6. Tagline & Subtitle
        tagline = "KHO 500+ MASTER PROMPTS TIẾNG VIỆT THỰC CHIẾN 2026"
        t_bb = draw.textbbox((0, 0), tagline, font=font_tag)
        t_w = t_bb[2] - t_bb[0]
        draw.text(((w - t_w) // 2, 178), tagline, font=font_tag, fill=(45, 212, 191))

        subtitle = "Bộ Điền Biến Số Tự Động 1-Chạm  •  Khử Sạch 100% Văn Mẫu AI & Từ Ngữ Sáo Rỗng"
        s_bb = draw.textbbox((0, 0), subtitle, font=font_sub)
        s_w = s_bb[2] - s_bb[0]
        draw.text(((w - s_w) // 2, 222), subtitle, font=font_sub, fill=(226, 232, 240))

        # 7. 4 Thẻ tính năng Grid ngang (4 Cards)
        card_w = 360
        card_h = 175
        gap = 26
        total_grid_w = 4 * card_w + 3 * gap
        grid_start_x = (w - total_grid_w) // 2
        card_y = 280

        cards_data = [
            ("🎯 ADS & MARKETING", "Facebook / TikTok GMV Max\nHook 3s chuyển đổi cao\nTarget & phân tích chỉ số", (124, 58, 237)),
            ("🔥 FANPAGE & SEEDING", "Viết bài Anti-AI tự nhiên\nKịch bản seeding 2 chiều\nLập kế hoạch 30 ngày", (13, 148, 136)),
            ("🌐 SEO - GEO - AIO", "Chuẩn 7 khối Answer-First\nĐể AI Search trích dẫn\nTopic Cluster & Schema", (14, 165, 233)),
            ("🎬 VIDEO & STUDIO AI", "Google Veo 3 & Kling AI\nMidjourney v7 & Flux\nChân dung & ảnh sản phẩm", (245, 158, 11)),
        ]

        for idx, (c_head, c_body, c_acc) in enumerate(cards_data):
            cx = grid_start_x + idx * (card_w + gap)
            # Khung the
            draw.rounded_rectangle((cx, card_y, cx + card_w, card_y + card_h), radius=16, fill=(15, 23, 42), outline=c_acc, width=2)
            # Vach dau the
            draw.rectangle((cx, card_y, cx + 8, card_y + card_h), fill=c_acc)
            # Header card
            draw.text((cx + 22, card_y + 16), c_head, font=font_card_h, fill=(255, 255, 255))
            draw.line([(cx + 22, card_y + 48), (cx + card_w - 22, card_y + 48)], fill=(51, 65, 85), width=1)
            # Body lines
            by_txt = card_y + 58
            for line_item in c_body.splitlines():
                draw.text((cx + 22, by_txt), f"• {line_item}", font=font_card_b, fill=(203, 213, 225))
                by_txt += 32

        # 8. Footer Bar
        foot_y = 485
        draw.line([(80, foot_y), (w - 80, foot_y)], fill=(51, 65, 85), width=1)

        foot_left = "🌐 Website tương tác: https://thuvienprompt.net  |  Trải nghiệm Bộ Điền Biến Số 1-Chạm"
        foot_right = "Hỗ trợ & Đào tạo Phòng AI Doanh nghiệp: 0868.931.691 (CEO Hải Nam)"

        draw.text((100, foot_y + 20), foot_left, font=font_foot, fill=(45, 212, 191))
        f_r_bb = draw.textbbox((0, 0), foot_right, font=font_foot)
        f_r_w = f_r_bb[2] - f_r_bb[0]
        draw.text((w - 100 - f_r_w, foot_y + 20), foot_right, font=font_foot, fill=(244, 244, 245))

        img.save(str(out_path), "JPEG", quality=95)
        print(f"[create_cover] Saved cover to {out_path}")
        return True
    except Exception as e:
        print(f"[create_cover error] {e}", file=sys.stderr)
        return False


def upload_avatar_to_page(av_path: Path) -> dict:
    """Cap nhat Avatar truc tiep len Fanpage qua Graph API."""
    pid, tok, _, _ = fb_group_curator.get_target_page_token(PAGE_KEY)
    if not tok:
        return {"ok": False, "error": "No token"}

    url = f"https://graph.facebook.com/v21.0/{PAGE_ID}/picture"
    try:
        with open(av_path, "rb") as f:
            files = {"source": (av_path.name, f, "image/jpeg")}
            with httpx.Client(timeout=60, trust_env=False) as client:
                resp = client.post(url, params={"access_token": tok}, files=files)
        return {"ok": resp.status_code == 200, "status": resp.status_code, "resp": resp.text[:200]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def upload_cover_to_page(cover_path: Path) -> dict:
    """Cap nhat Cover Banner truc tiep len Fanpage qua Graph API."""
    pid, tok, _, _ = fb_group_curator.get_target_page_token(PAGE_KEY)
    if not tok:
        return {"ok": False, "error": "No token"}

    # 1. Upload photo to page photos
    url_upload = f"https://graph.facebook.com/v21.0/{PAGE_ID}/photos"
    try:
        with open(cover_path, "rb") as f:
            files = {"source": (cover_path.name, f, "image/jpeg")}
            with httpx.Client(timeout=60, trust_env=False) as client:
                r1 = client.post(url_upload, data={"access_token": tok, "published": "false"}, files=files)
        r1_data = r1.json()
        photo_id = r1_data.get("id")
        if not photo_id:
            return {"ok": False, "error": f"Upload photo failed: {r1_data}"}

        # 2. Set cover photo
        url_page = f"https://graph.facebook.com/v21.0/{PAGE_ID}"
        with httpx.Client(timeout=60, trust_env=False) as client:
            r2 = client.post(url_page, data={"access_token": tok, "cover": photo_id})
        r2_data = r2.json()
        return {"ok": r2.status_code == 200 and r2_data.get("success", False), "photo_id": photo_id, "resp": r2_data}
    except Exception as e:
        return {"ok": False, "error": str(e)}


if __name__ == "__main__":
    raw_av = MEDIA_DIR / "avatar_raw.jpg"
    final_av = MEDIA_DIR / "thuvienprompt_avatar.jpg"
    final_cover = MEDIA_DIR / "thuvienprompt_cover.jpg"

    print("=== DỰNG AVATAR & COVER CHO THƯ VIỆN PROMPT ===")
    av_ok = create_avatar_square(raw_av, final_av)
    cv_ok = create_cover_banner(final_cover)

    if av_ok:
        res_av = upload_avatar_to_page(final_av)
        print("Upload avatar result:", res_av)

    if cv_ok:
        res_cv = upload_cover_to_page(final_cover)
        print("Upload cover result:", res_cv)
