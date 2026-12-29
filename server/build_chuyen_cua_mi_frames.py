"""
Xây dựng bộ khung nhận diện thị giác TỐI GIẢN (Minimalist Feminine Editorial) cho Fanpage CHUYỆN CỦA MỊ (@chuyencuami.eva - 1555248514786422).
Triết lý thiết kế theo chỉ đạo của Sếp Nam:
- Chỉ làm nổi bật LOGO và MÀU SẮC THƯƠNG HIỆU (Ivory #F7F1EB, Dusty Rose #D8A7A7, Warm Beige #DCC9B6, Soft Brown #8B6F63).
- Triệt tiêu toàn bộ chi tiết rườm rà (bỏ icon tim/comment/share, bỏ slogan phụ nhỏ, bỏ đường kẻ giữa, bỏ chữ dưới đáy, bỏ hoa chìm góc dưới).
- Dành tối đa khoảng trắng tinh khiết (Ivory #F7F1EB) để chữ Hook đạt độ tương phản và trải nghiệm đọc tối ưu nhất trên di động.
"""
from __future__ import annotations

from pathlib import Path
import requests
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
FONTS_DIR = DATA_DIR / "fonts"
FONTS_DIR.mkdir(parents=True, exist_ok=True)

COVER_PATH = DATA_DIR / "chuyen_cua_mi_cover.jpg"
AVATAR_PATH = DATA_DIR / "chuyen_cua_mi_avatar.jpg"

REEL_FRAME_PATH = DATA_DIR / "chuyen_cua_mi_frame_reel_1080x1920.png"
SQUARE_FRAME_PATH = DATA_DIR / "chuyen_cua_mi_frame_square_1200x1200.png"
MOCKUP_PATH = DATA_DIR / "chuyen_cua_mi_brand_mockup.png"

# Brand Palette chuẩn từ System Prompt & Avatar/Cover gốc
IVORY = (249, 243, 236)          # #F9F3EC (Đồng nhất 100% với màu nền trong Avatar gốc để hoà quyện tuyệt đối)
DUSTY_ROSE = (216, 167, 167)     # #D8A7A7
DEEP_ROSE = (196, 124, 120)      # #C47C78
WARM_BEIGE = (220, 201, 182)     # #DCC9B6
SOFT_BROWN = (139, 111, 99)      # #8B6F63
DARK_BROWN = (78, 56, 47)        # #4E382F (Độ tương phản cao trên nền Ivory giúp đọc siêu rõ)
SAGE_LIGHT = (201, 214, 194)     # #C9D6C2


def ensure_brand_fonts() -> dict[str, str]:
    """Đảm bảo bộ font Playfair Display và Be Vietnam Pro có sẵn trong data/fonts/."""
    font_urls = {
        "playfair_bold": (
            FONTS_DIR / "PlayfairDisplay-Bold.ttf",
            "https://github.com/google/fonts/raw/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
        ),
        "bevietnam_bold": (
            FONTS_DIR / "BeVietnamPro-Bold.ttf",
            "https://github.com/google/fonts/raw/main/ofl/bevietnampro/BeVietnamPro-Bold.ttf",
        ),
        "bevietnam_semibold": (
            FONTS_DIR / "BeVietnamPro-SemiBold.ttf",
            "https://github.com/google/fonts/raw/main/ofl/bevietnampro/BeVietnamPro-SemiBold.ttf",
        ),
        "bevietnam_medium": (
            FONTS_DIR / "BeVietnamPro-Medium.ttf",
            "https://github.com/google/fonts/raw/main/ofl/bevietnampro/BeVietnamPro-Medium.ttf",
        ),
    }
    paths: dict[str, str] = {}
    for key, (fp, url) in font_urls.items():
        if not fp.exists() or fp.stat().st_size < 10000:
            try:
                r = requests.get(url, timeout=20)
                if r.status_code == 200 and len(r.content) > 10000:
                    fp.write_bytes(r.content)
            except Exception:
                pass
        paths[key] = str(fp) if (fp.exists() and fp.stat().st_size > 10000) else r"C:\Windows\Fonts\georgiab.ttf"
    return paths


def extract_crisp_logo_from_avatar(avatar_img: Image.Image, target_height: int) -> Image.Image:
    """
    Trích xuất trực tiếp cụm Logo 'Chuyện của Mị' + Hoa mộc lan + Trăng khuyết từ file Avatar gốc độ phân giải cao (1254x1254).
    Khử nền mượt và cắt mask tròn chuẩn xác để tiệp 100% vào mặt phẳng Ivory của Frame.
    """
    av_rgba = avatar_img.convert("RGBA")
    # Vùng chữ và hoa bên trong Avatar 1254x1254: (145, 175, 1145, 1015)
    x0, y0, x1, y1 = 145, 175, 1145, 1015
    crop = av_rgba.crop((x0, y0, x1, y1))
    w, h = crop.size
    scale = target_height / float(h)
    new_w = int(w * scale)
    crop = crop.resize((new_w, target_height), Image.Resampling.LANCZOS)

    arr = np.array(crop, dtype=np.float32)
    bg_color = np.median(arr[10:40, 10:40, :3], axis=(0, 1))
    dist = np.sqrt(np.sum((arr[:, :, :3] - bg_color) ** 2, axis=2))
    alpha = np.clip((dist - 4.5) / 14.0, 0.0, 1.0)

    # Mask tròn theo tâm Avatar gốc (627, 627) với bán kính an toàn 560px để loại bỏ hoàn toàn viền tròn hồng ngoài rìa ở 4 góc
    yy, xx = np.mgrid[0:target_height, 0:new_w]
    orig_x = x0 + xx / scale
    orig_y = y0 + yy / scale
    r_from_center = np.sqrt((orig_x - 627.0) ** 2 + (orig_y - 627.0) ** 2)
    circle_fade = np.clip((570.0 - r_from_center) / 18.0, 0.0, 1.0)

    arr[:, :, 3] = (alpha * circle_fade * 255.0).astype(np.uint8)
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def make_circular_badge_logo(avatar_img: Image.Image, size: int) -> Image.Image:
    """Tạo huy hiệu Logo tròn nguyên bản từ Avatar với viền Dusty Rose sắc nét."""
    av = avatar_img.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((1, 1, size - 2, size - 2), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(av, (0, 0), mask)
    d_out = ImageDraw.Draw(out)
    d_out.ellipse((1, 1, size - 2, size - 2), outline=DUSTY_ROSE + (255,), width=4)
    return out


def build_reel_frame(avatar_img: Image.Image) -> Image.Image:
    """
    Khung dọc Reels 1080x1920 TỐI GIẢN:
    - Vùng video/ảnh trong suốt: y = 0..1377
    - Vùng thẻ Ivory #F9F3EC: y = 1378..1919
    - Điểm nhấn duy nhất:
      1) Đường viền chuyển tiếp Dusty Rose (#D8A7A7) & Warm Beige (#DCC9B6)
      2) Cụm Logo 'Chuyện của Mị' nổi bật, sắc nét ở góc trái trên của thẻ
      3) Dải màu thương hiệu tối giản (16px) ở sát mép dưới cùng
      4) Toàn bộ không gian trung tâm để trống 100% cho chữ Hook.
    """
    W, H = 1080, 1920
    Y_TOP = 1378
    arr = np.zeros((H, W, 4), dtype=np.uint8)

    # Bóng đổ mềm nhẹ 14px phía trên đường viền để tách lớp với video
    for y in range(Y_TOP - 14, Y_TOP):
        t = (y - (Y_TOP - 14)) / 14.0
        alpha = int((t ** 2) * 55)
        arr[y, :, :] = [139, 111, 99, alpha]

    # Nền Ivory thuần khiết đồng nhất từ Y_TOP đến hết khung
    arr[Y_TOP:H, :, 0] = IVORY[0]
    arr[Y_TOP:H, :, 1] = IVORY[1]
    arr[Y_TOP:H, :, 2] = IVORY[2]
    arr[Y_TOP:H, :, 3] = 255

    frame = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(frame)

    # 1. Đường viền thương hiệu mảnh, tinh tế ở mép trên thẻ (6px)
    draw.rectangle((0, Y_TOP, W, Y_TOP + 6), fill=WARM_BEIGE + (255,))
    draw.rectangle((0, Y_TOP, int(W * 0.35), Y_TOP + 6), fill=DUSTY_ROSE + (255,))
    draw.rectangle((int(W * 0.65), Y_TOP, W, Y_TOP + 6), fill=DUSTY_ROSE + (255,))

    # 2. Cụm Logo 'Chuyện của Mị' nổi bật chính giữa phía trên thẻ (cao 160px), dành trọn Safe-Zone cho 2 dòng Hook bên trên UI Reels
    logo = extract_crisp_logo_from_avatar(avatar_img, target_height=160)
    frame.alpha_composite(logo, dest=((W - logo.width) // 2, Y_TOP + 10))

    # 3. Dải màu nhận diện thương hiệu tối giản ở sát đáy (cao 16px, không chữ)
    bar_h = 16
    bar_y = H - bar_h
    draw.rectangle((0, bar_y, W, H), fill=SOFT_BROWN + (255,))
    draw.rectangle((0, bar_y, int(W * 0.35), H), fill=DUSTY_ROSE + (255,))
    draw.rectangle((int(W * 0.35), bar_y, int(W * 0.50), H), fill=SAGE_LIGHT + (255,))

    return frame


def build_square_frame(avatar_img: Image.Image) -> Image.Image:
    """
    Khung vuông 1200x1200 TỐI GIẢN:
    - Vùng ảnh trong suốt: y = 0..889
    - Vùng thẻ Ivory #F9F3EC: y = 890..1199 (cao 310px)
    - Chỉ gồm đường viền thương hiệu, cụm Logo 'Chuyện của Mị' nổi bật chính giữa phía trên và dải màu thương hiệu 12px dưới đáy.
    """
    W, H = 1200, 1200
    Y_TOP = 890
    arr = np.zeros((H, W, 4), dtype=np.uint8)

    for y in range(Y_TOP - 12, Y_TOP):
        t = (y - (Y_TOP - 12)) / 12.0
        alpha = int((t ** 2) * 50)
        arr[y, :, :] = [139, 111, 99, alpha]

    arr[Y_TOP:H, :, 0] = IVORY[0]
    arr[Y_TOP:H, :, 1] = IVORY[1]
    arr[Y_TOP:H, :, 2] = IVORY[2]
    arr[Y_TOP:H, :, 3] = 255

    frame = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(frame)

    # 1. Đường viền thương hiệu mép trên thẻ (5px)
    draw.rectangle((0, Y_TOP, W, Y_TOP + 5), fill=WARM_BEIGE + (255,))
    draw.rectangle((0, Y_TOP, int(W * 0.35), Y_TOP + 5), fill=DUSTY_ROSE + (255,))
    draw.rectangle((int(W * 0.65), Y_TOP, W, Y_TOP + 5), fill=DUSTY_ROSE + (255,))

    # 2. Cụm Logo 'Chuyện của Mị' sắc nét, nổi bật chính giữa phía trên của thẻ (cao 130px)
    logo = extract_crisp_logo_from_avatar(avatar_img, target_height=130)
    frame.alpha_composite(logo, dest=((W - logo.width) // 2, Y_TOP + 12))

    # 3. Dải màu nhận diện thương hiệu tối giản ở sát đáy (cao 12px, không chữ)
    bar_h = 12
    bar_y = H - bar_h
    draw.rectangle((0, bar_y, W, H), fill=SOFT_BROWN + (255,))
    draw.rectangle((0, bar_y, int(W * 0.35), H), fill=DUSTY_ROSE + (255,))
    draw.rectangle((int(W * 0.35), bar_y, int(W * 0.50), H), fill=SAGE_LIGHT + (255,))

    return frame


def build_brand_showcase_mockup(
    cover_img: Image.Image,
    avatar_img: Image.Image,
    reel_frame: Image.Image,
    sq_frame: Image.Image,
    fonts: dict[str, str],
) -> Image.Image:
    """Tạo bảng xem trước trực quan 2 mẫu khung tối giản để gửi Sếp Nam."""
    W, H = 1520, 1120
    board = Image.new("RGBA", (W, H), (242, 234, 225, 255))
    draw = ImageDraw.Draw(board)

    # Thanh tiêu đề mỏng gọn
    draw.rectangle((0, 0, W, 88), fill=SOFT_BROWN + (255,))
    draw.rectangle((0, 82, W, 88), fill=DUSTY_ROSE + (255,))
    f_title = ImageFont.truetype(fonts["bevietnam_bold"], 28)
    draw.text((48, 26), "CHUYỆN CỦA MỊ  •  BỘ KHUNG NHẬN DIỆN TỐI GIẢN (MINIMALIST BRAND FRAMES)", font=f_title, fill=IVORY + (255,))

    # Xoá logo phụ góc phải trên của ảnh minh hoạ mẫu để tránh trùng lặp thị giác khi demo
    clean_cover = cover_img.convert("RGBA").copy()
    d_cov = ImageDraw.Draw(clean_cover)
    d_cov.ellipse((1132, 12, 1272, 152), fill=(250, 243, 235, 255))

    # 1. Cột trái: Khung dọc Reels 1080x1920
    reel_demo = Image.new("RGBA", (1080, 1920), IVORY + (255,))
    art_crop = clean_cover.crop((715, 0, 1280, 487)).resize((1080, 1385), Image.Resampling.LANCZOS)
    reel_demo.paste(art_crop, (0, 0))
    reel_demo.alpha_composite(reel_frame)

    d_reel = ImageDraw.Draw(reel_demo)
    f_hook_reel = ImageFont.truetype(fonts["bevietnam_bold"], 46)
    r_lines = [
        "PHỤ NỮ SAU 30 KHÔNG SỢ CÔ ĐƠN",
        "CHỈ SỢ Ở BÊN NGƯỜI VÔ TÂM",
    ]
    for idx, ln in enumerate(r_lines):
        bb = d_reel.textbbox((0, 0), ln, font=f_hook_reel)
        lw = bb[2] - bb[0]
        ly = 1632 + idx * 72
        d_reel.text(((1080 - lw) // 2, ly), ln, font=f_hook_reel, fill=DARK_BROWN + (255,))

    reel_thumb = reel_demo.resize((504, 896), Image.Resampling.LANCZOS)
    draw.text((64, 112), "1. KHUNG DỌC REELS (1080x1920)", font=ImageFont.truetype(fonts["bevietnam_bold"], 22), fill=DARK_BROWN + (255,))
    draw.rounded_rectangle((68, 156, 68 + 504 + 10, 156 + 896 + 10), radius=14, fill=(205, 190, 178, 180))
    board.paste(reel_thumb, (64, 152))
    draw.rectangle((64, 152, 64 + 504, 152 + 896), outline=SOFT_BROWN + (255,), width=2)

    # 2. Cột phải: Khung vuông 1200x1200
    sq_demo = Image.new("RGBA", (1200, 1200), IVORY + (255,))
    art_sq = clean_cover.crop((715, 0, 1280, 487)).resize((1200, 895), Image.Resampling.LANCZOS)
    sq_demo.paste(art_sq, (0, 0))
    sq_demo.alpha_composite(sq_frame)

    d_sq = ImageDraw.Draw(sq_demo)
    f_hook_sq = ImageFont.truetype(fonts["bevietnam_bold"], 42)
    s_lines = [
        "BÌNH YÊN LỚN NHẤT CỦA NGƯỜI PHỤ NỮ",
        "LÀ BIẾT YÊU THƯƠNG CHÍNH MÌNH",
    ]
    for idx, ln in enumerate(s_lines):
        bb = d_sq.textbbox((0, 0), ln, font=f_hook_sq)
        lw = bb[2] - bb[0]
        ly = 1044 + idx * 58
        d_sq.text(((1200 - lw) // 2, ly), ln, font=f_hook_sq, fill=DARK_BROWN + (255,))

    sq_thumb = sq_demo.resize((680, 680), Image.Resampling.LANCZOS)
    draw.text((640, 112), "2. KHUNG VUÔNG ẢNH / STORYTELLING (1200x1200)", font=ImageFont.truetype(fonts["bevietnam_bold"], 22), fill=DARK_BROWN + (255,))
    draw.rounded_rectangle((644, 156, 644 + 680 + 10, 156 + 680 + 10), radius=14, fill=(205, 190, 178, 180))
    board.paste(sq_thumb, (640, 152))
    draw.rectangle((640, 152, 640 + 680, 152 + 680), outline=SOFT_BROWN + (255,), width=2)

    # 3. Thẻ ghi chú tối giản bên dưới cột phải
    draw.rounded_rectangle((640, 868, 1456, 1048), radius=14, fill=IVORY + (255,), outline=DUSTY_ROSE + (255,), width=2)
    f_note_b = ImageFont.truetype(fonts["bevietnam_bold"], 20)
    f_note = ImageFont.truetype(fonts["bevietnam_medium"], 18)
    draw.text((668, 888), "CẢI TIẾN TỐI GIẢN THEO CHỈ ĐẠO:", font=f_note_b, fill=DARK_BROWN + (255,))
    notes = [
        "• Chỉ giữ duy nhất cụm Logo 'Chuyện của Mị' độ phân giải cao và bảng màu thương hiệu.",
        "• Xoá bỏ hoàn toàn icon tim/share, câu slogan phụ, vạch kẻ giữa và hoa chìm ở góc.",
        "• Dành trọn khoảng trắng Ivory (#F9F3EC) thoáng đãng giúp chữ tiêu đề nổi bật, dễ đọc nhất.",
    ]
    for i, nt in enumerate(notes):
        draw.text((668, 926 + i * 34), nt, font=f_note, fill=DARK_BROWN + (255,))

    return board.convert("RGB")


def main() -> None:
    fonts = ensure_brand_fonts()
    cover_img = Image.open(COVER_PATH)
    avatar_img = Image.open(AVATAR_PATH)

    reel_frame = build_reel_frame(avatar_img)
    reel_frame.save(REEL_FRAME_PATH, format="PNG")

    sq_frame = build_square_frame(avatar_img)
    sq_frame.save(SQUARE_FRAME_PATH, format="PNG")

    mockup = build_brand_showcase_mockup(cover_img, avatar_img, reel_frame, sq_frame, fonts)
    mockup.save(MOCKUP_PATH, format="PNG")
    print("Saved minimalist frames and mockup successfully!")


if __name__ == "__main__":
    main()
