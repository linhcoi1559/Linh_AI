import asyncio
import math
import os
import subprocess
import sys
import wave
import struct
from pathlib import Path
from typing import Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\server")
sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\skills\nova-recruitment-video\scripts")
import vbee_tts

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "vandam_media"
ATTACH_DIR = ROOT_DIR / "brains" / "Brain Default" / "attachments"
ATTACH_DIR.mkdir(parents=True, exist_ok=True)

LOGO_SOURCE_PATH = ROOT_DIR / "brains" / "Brain Default" / "inbox" / "telegram" / "photo_5522.jpg"
FONT_DIR = ROOT_DIR / "brains" / "Brain Default" / "skills" / "form-video-tin-tuc-1" / "assets" / "fonts"


def get_font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    fmap = {
        400: "be-vietnam-pro-600.ttf",
        500: "be-vietnam-pro-600.ttf",
        600: "be-vietnam-pro-600.ttf",
        700: "be-vietnam-pro-700.ttf",
        800: "be-vietnam-pro-800.ttf",
        900: "be-vietnam-pro-900.ttf",
    }
    fpath = FONT_DIR / fmap.get(weight, "be-vietnam-pro-700.ttf")
    if fpath.exists():
        return ImageFont.truetype(str(fpath), size)
    return ImageFont.load_default()


SFX_ASSET_DIR = ROOT_DIR / "brains" / "Brain Default" / "skills" / "form-video-tin-tuc-1" / "assets" / "audio" / "sfx"
YELLOW_ARROW_PATH = MEDIA_DIR / "clean_yellow_arrow.png"


TIKTOK_CLICK_WAV = MEDIA_DIR / "tiktok_mouse_click.wav"
TIKTOK_BELL_DING_WAV = MEDIA_DIR / "tiktok_bell_ding.wav"


def generate_sfx_wav(wav_path: Path, duration: float = 4.5, sr: int = 44100) -> None:
    """
    Tạo âm thanh chuẩn 100% theo 2 clip TikTok anh Vincent gửi:
    - Nhịp 1 (t=0.60s - nhấn Follow): Dùng nguyên bản tiếng Mouse Click (tiktok_mouse_click.wav từ https://vt.tiktok.com/ZSg3mqmYx/).
    - Nhịp 2 (t=2.62s - đoạn Nhắn tin): Dùng nguyên bản tiếng Bell Ding (tiktok_bell_ding.wav từ https://vt.tiktok.com/ZSgTPAn8Y/).
    """
    n_samples = int(duration * sr)
    samples = [0.0] * n_samples

    def mix_wav_path(p: Path, t_start: float, gain: float = 1.0):
        if not p.exists():
            return
        with wave.open(str(p), "r") as wf:
            ch = wf.getnchannels()
            n = wf.getnframes()
            vals = struct.unpack(f"<{n * ch}h", wf.readframes(n))
            mono = vals[0::ch] if ch > 1 else vals
            s0 = int(t_start * sr)
            for idx, v in enumerate(mono):
                if 0 <= s0 + idx < n_samples:
                    samples[s0 + idx] += (v / 32768.0) * gain

    # 1. Nhịp 1 (t=0.60s): Tiếng Click chuột gốc từ TikTok lúc nhấn nút Follow
    mix_wav_path(TIKTOK_CLICK_WAV, 0.60, gain=1.0)

    # 2. Nhịp 2 (t=2.62s): Tiếng Bell Ding gốc từ TikTok (https://vt.tiktok.com/ZSgTPAn8Y/) lúc kích hoạt nút Nhắn tin
    mix_wav_path(TIKTOK_BELL_DING_WAV, 2.62, gain=1.0)

    with wave.open(str(wav_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for s in samples:
            val = int(max(-0.99, min(0.99, s)) * 32767)
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


def prepare_circular_avatar(logo_path: Path, size: int = 204) -> Image.Image:
    im = Image.open(logo_path).convert("RGBA")
    # Find bounding box of non-white content or center smoothly with padding so text is never clipped
    w, h = im.size
    side = int(max(w, h) * 1.12)
    square = Image.new("RGBA", (side, side), (255, 255, 255, 255))
    square.alpha_composite(im, ((side - w) // 2, (side - h) // 2 - int(side * 0.02)))
    resized = square.resize((size, size), Image.Resampling.LANCZOS)

    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.ellipse((2, 2, size - 3, size - 3), fill=255)

    avatar = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    avatar.paste(resized, (0, 0), mask)
    return avatar


def make_topbar_icons(bell_color=(22, 24, 35, 255), bell_ringing=False) -> Tuple[Image.Image, Image.Image, Image.Image]:
    """
    Vẽ 3 icon thanh Top Bar chuẩn TikTok UI (Back Arrow, Bell, Hollow Share Arrow)
    với Supersampling 4x để khử răng cưa tuyệt đối và đúng tỷ lệ mẫu photo_5767.jpg.
    """
    ss = 4

    # 1. Back Arrow (64x64)
    w, h = 64 * ss, 64 * ss
    im_back = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im_back)
    col = (22, 24, 35, 255)
    cy = h // 2
    d.line((12 * ss, cy, 50 * ss, cy), fill=col, width=4 * ss)
    d.line((12 * ss, cy, 28 * ss, cy - 16 * ss), fill=col, width=4 * ss)
    d.line((12 * ss, cy, 28 * ss, cy + 16 * ss), fill=col, width=4 * ss)
    im_back = im_back.resize((64, 64), Image.Resampling.LANCZOS)

    # 2. Tall Slender Bell Icon chuẩn TikTok (72x72) - KHÔNG BỊ BẸP
    bw, bh = 72 * ss, 72 * ss
    im_bell = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    db = ImageDraw.Draw(im_bell)
    cx = bw // 2
    stroke = int(3.8 * ss)

    # Núm chuông nhỏ đặc trên đỉnh (y = 9..15)
    db.pieslice((cx - 4 * ss, 9 * ss, cx + 4 * ss, 17 * ss), 180, 360, fill=bell_color)

    # Vòm chuông cao thon (rộng 28, cao 34: từ y=14 đến y=48)
    db.arc((cx - 14 * ss, 14 * ss, cx + 14 * ss, 40 * ss), 180, 360, fill=bell_color, width=stroke)
    db.line((cx - 14 * ss, 27 * ss, cx - 16 * ss, 43 * ss), fill=bell_color, width=stroke)
    db.line((cx + 14 * ss, 27 * ss, cx + 16 * ss, 43 * ss), fill=bell_color, width=stroke)
    db.line((cx - 16 * ss, 43 * ss, cx - 21 * ss, 48 * ss), fill=bell_color, width=stroke)
    db.line((cx + 16 * ss, 43 * ss, cx + 21 * ss, 48 * ss), fill=bell_color, width=stroke)
    db.line((cx - 21 * ss, 48 * ss, cx + 21 * ss, 48 * ss), fill=bell_color, width=stroke)
    # Quả lắc chuông đặc bên dưới cách đáy chuông 2px (y=51..59) giống hệt mẫu photo_5767.jpg
    db.pieslice((cx - 6 * ss, 49 * ss, cx + 6 * ss, 59 * ss), 0, 180, fill=bell_color)

    if bell_ringing:
        db.arc((cx - 24 * ss, 12 * ss, cx + 24 * ss, 44 * ss), 195, 240, fill=bell_color, width=int(3.0 * ss))
        db.arc((cx - 24 * ss, 12 * ss, cx + 24 * ss, 44 * ss), 300, 345, fill=bell_color, width=int(3.0 * ss))

    im_bell = im_bell.resize((72, 72), Image.Resampling.LANCZOS)

    # 3. Hollow Share Arrow chuẩn TikTok (72x72) khép kín hoàn toàn
    sw, sh = 72 * ss, 72 * ss
    im_share = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ds = ImageDraw.Draw(im_share)
    scol = (22, 24, 35, 255)
    s_stroke = int(3.6 * ss)
    pts_upper = []
    for i in range(31):
        u = i / 30.0
        px = (1 - u) ** 2 * 14 + 2 * (1 - u) * u * 16 + u ** 2 * 38
        py = (1 - u) ** 2 * 51 + 2 * (1 - u) * u * 23 + u ** 2 * 23
        pts_upper.append((int(px * ss), int(py * ss)))
    pts_lower = []
    for i in range(31):
        u = i / 30.0
        px = (1 - u) ** 2 * 38 + 2 * (1 - u) * u * 23 + u ** 2 * 14
        py = (1 - u) ** 2 * 37 + 2 * (1 - u) * u * 37 + u ** 2 * 51
        pts_lower.append((int(px * ss), int(py * ss)))

    poly = (
        pts_upper
        + [(38 * ss, 23 * ss), (38 * ss, 13 * ss), (58 * ss, 30 * ss), (38 * ss, 47 * ss), (38 * ss, 37 * ss)]
        + pts_lower
    )
    ds.line(poly + [poly[0]], fill=scol, width=s_stroke, joint="curve")
    im_share = im_share.resize((72, 72), Image.Resampling.LANCZOS)

    return im_back, im_bell, im_share


def make_ui_small_icons() -> dict:
    """
    Vẽ bộ icon chuẩn trong thẻ Profile mẫu photo_5767.jpg (Supersampling 4x):
    - shop: icon cửa hàng nhỏ màu xám trước dòng chữ hạng mục
    - plane: icon máy bay giấy đen đặc trong nút 'Nhắn tin'
    - plane_white: icon máy bay giấy trắng
    - user_follow: icon hình người + bánh răng/tick đen đặc trong nút tròn đã follow
    """
    ss = 4
    icons = {}

    # 1. Shop / Storefront icon (30x30) màu xám #8A8B91
    w, h = 30 * ss, 30 * ss
    im_shop = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im_shop)
    sc = (138, 139, 145, 255)
    st = int(2.4 * ss)
    # Mái hiên cửa hàng (hình thang trên)
    d.polygon([(4 * ss, 12 * ss), (7 * ss, 5 * ss), (23 * ss, 5 * ss), (26 * ss, 12 * ss)], outline=sc, width=st)
    # Thân cửa hàng bên dưới
    d.rectangle((6 * ss, 12 * ss, 24 * ss, 25 * ss), outline=sc, width=st)
    d.line((12 * ss, 18 * ss, 18 * ss, 18 * ss), fill=sc, width=st)
    icons["shop"] = im_shop.resize((30, 30), Image.Resampling.LANCZOS)

    # 2. Paper Plane icon chuẩn TikTok 'Nhắn tin' (38x38)
    for key, col in [("plane_black", (22, 24, 35, 255)), ("plane_white", (255, 255, 255, 255))]:
        pw, ph = 38 * ss, 38 * ss
        im_p = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        dp = ImageDraw.Draw(im_p)
        # Cánh trên bên trái máy bay giấy
        dp.polygon([(3 * ss, 14 * ss), (34 * ss, 5 * ss), (16 * ss, 20 * ss)], fill=col)
        # Cánh dưới bên phải máy bay giấy (tách khe chéo ở giữa giống hệt mẫu photo_5767.jpg)
        dp.polygon([(19 * ss, 22 * ss), (34 * ss, 5 * ss), (23 * ss, 34 * ss)], fill=col)
        icons[key] = im_p.resize((38, 38), Image.Resampling.LANCZOS)

    # 3. User + Gear/Check icon chuẩn nút tròn bên cạnh 'Nhắn tin' (44x44)
    uw, uh = 44 * ss, 44 * ss
    im_u = Image.new("RGBA", (uw, uh), (0, 0, 0, 0))
    du = ImageDraw.Draw(im_u)
    ucol = (22, 24, 35, 255)
    # Đầu người tròn
    du.ellipse((11 * ss, 6 * ss, 25 * ss, 20 * ss), fill=ucol)
    # Vai người bo tròn bên dưới
    du.pieslice((5 * ss, 23 * ss, 29 * ss, 46 * ss), 180, 360, fill=ucol)
    # Khoét nhẹ góc phải dưới của vai để đặt bánh răng nhỏ giống mẫu photo_5767.jpg
    du.ellipse((22 * ss, 22 * ss, 40 * ss, 40 * ss), fill=(0, 0, 0, 0))
    # Bánh răng nhỏ (gear) ở góc phải dưới (tâm 31, 31)
    gcx, gcy = 31 * ss, 31 * ss
    du.ellipse((gcx - 6 * ss, gcy - 6 * ss, gcx + 6 * ss, gcy + 6 * ss), fill=ucol)
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        x1 = gcx + int(4 * ss * math.cos(rad))
        y1 = gcy + int(4 * ss * math.sin(rad))
        x2 = gcx + int(8 * ss * math.cos(rad))
        y2 = gcy + int(8 * ss * math.sin(rad))
        du.line((x1, y1, x2, y2), fill=ucol, width=int(2.6 * ss))
    du.ellipse((gcx - 3 * ss, gcy - 3 * ss, gcx + 3 * ss, gcy + 3 * ss), fill=(241, 241, 242, 255))
    icons["user_follow"] = im_u.resize((44, 44), Image.Resampling.LANCZOS)

    return icons


def draw_cursor_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, pressed: bool = False) -> None:
    """Vẽ con trỏ bàn tay / mũi tên hiện đại có bóng đổ, vòng chạm rỗng không che chữ."""
    scale = 0.88 if pressed else 1.0
    if pressed:
        r_touch = 22
        draw.ellipse(
            (cx - r_touch, cy - r_touch, cx + r_touch, cy + r_touch),
            outline=(254, 44, 85, 210),
            width=4,
        )
    pts = [
        (cx, cy),
        (cx + int(12 * scale), cy + int(42 * scale)),
        (cx + int(24 * scale), cy + int(31 * scale)),
        (cx + int(38 * scale), cy + int(48 * scale)),
        (cx + int(46 * scale), cy + int(41 * scale)),
        (cx + int(32 * scale), cy + int(24 * scale)),
        (cx + int(46 * scale), cy + int(18 * scale)),
    ]
    shadow_pts = [(x + 3, y + 4) for x, y in pts]
    draw.polygon(shadow_pts, fill=(0, 0, 0, 110))
    draw.polygon(pts, fill=(255, 255, 255, 255), outline=(17, 24, 39, 255))


TOPBAR_NORMAL = None
TOPBAR_RING = None
SMALL_ICONS = None


def render_profile_header_overlay(
    t: float,
    duration: float,
    avatar_im: Image.Image,
    w: int = 1080,
    h: int = 1920,
) -> Image.Image:
    """
    Vẽ toàn bộ khung 1080x1920 tại thời điểm t (giây):
    - Nửa trên (y=0..780): Thẻ Hồ Sơ Kênh (Social Profile Header) giống hệt mẫu Deer Education (photo_5767.jpg)
      với chuông cao thon chuẩn TikTok, mũi tên chia sẻ rỗng, icon cửa hàng, và bộ 3 nút chuẩn mẫu.
    - Nửa dưới (y=780..1920): Khung trong suốt có phủ nhẹ Gradient Emerald Green ở đáy + Sub CTA.
    """
    global TOPBAR_NORMAL, TOPBAR_RING, SMALL_ICONS
    if TOPBAR_NORMAL is None:
        TOPBAR_NORMAL = make_topbar_icons(bell_color=(22, 24, 35, 255), bell_ringing=False)
        TOPBAR_RING = make_topbar_icons(bell_color=(22, 24, 35, 255), bell_ringing=True)
        SMALL_ICONS = make_ui_small_icons()

    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Slide-down entrance in first 0.25s
    slide_u = min(1.0, t / 0.25)
    ease_out = 1.0 - pow(1.0 - slide_u, 3)
    card_h = 775
    y_offset = int(-120 * (1.0 - ease_out))

    # Subtle bottom border & shadow below white profile card
    for sh in range(14):
        alpha = int(65 * (1.0 - sh / 14.0))
        draw.line((0, card_h + y_offset + sh, w, card_h + y_offset + sh), fill=(0, 0, 0, alpha))

    # White background for top half
    draw.rectangle((0, 0, w, card_h + y_offset), fill=(255, 255, 255, 255))

    # Top bar icons: Back arrow (left), Tall Slender Bell & Hollow Share Arrow (right)
    top_y = 62 + y_offset
    ringing = 0.70 <= t <= 1.35
    im_back, im_bell, im_share = TOPBAR_RING if ringing else TOPBAR_NORMAL
    canvas.alpha_composite(im_back, (36, top_y - 32))
    # Slight swing on bell when ringing
    if ringing:
        angle = 10.0 * math.sin((t - 1.22) * 32.0)
        bell_rot = im_bell.rotate(angle, resample=Image.Resampling.BICUBIC)
        canvas.alpha_composite(bell_rot, (838, top_y - 36))
    else:
        canvas.alpha_composite(im_bell, (838, top_y - 36))
    canvas.alpha_composite(im_share, (952, top_y - 36))

    # Avatar center & delicate double LIVE ring (Supersampled 4x for silky smoothness)
    av_cx, av_cy = w // 2, 184 + y_offset
    av_r = 102
    pulse = 0.5 + 0.5 * math.sin(t * 6.5)

    ring_box = 248
    ss_r = 4
    ring_im = Image.new("RGBA", (ring_box * ss_r, ring_box * ss_r), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ring_im)
    rc = (ring_box * ss_r) // 2
    outer_r = (av_r + 10 + 2.5 * pulse) * ss_r
    dr.ellipse(
        (rc - outer_r, rc - outer_r, rc + outer_r, rc + outer_r),
        outline=(238, 67, 108, int(115 + 65 * pulse)),
        width=int(1.8 * ss_r),
    )
    inner_r = (av_r + 4.5) * ss_r
    dr.ellipse(
        (rc - inner_r, rc - inner_r, rc + inner_r, rc + inner_r),
        outline=(238, 67, 108, 255),
        width=int(2.8 * ss_r),
    )
    ring_im = ring_im.resize((ring_box, ring_box), Image.Resampling.LANCZOS)
    canvas.alpha_composite(ring_im, (av_cx - ring_box // 2, av_cy - ring_box // 2))
    canvas.alpha_composite(avatar_im, (av_cx - av_r, av_cy - av_r))

    # LIVE badge at bottom of avatar (matching photo_5767.jpg proportions)
    live_w, live_h = 92, 36
    live_x = av_cx - live_w // 2
    live_y = av_cy + av_r - 17
    draw.rounded_rectangle(
        (live_x - 3, live_y - 3, live_x + live_w + 3, live_y + live_h + 3),
        radius=9,
        fill=(255, 255, 255, 255),
    )
    draw.rounded_rectangle(
        (live_x, live_y, live_x + live_w, live_y + live_h),
        radius=7,
        fill=(254, 44, 85, 255),
    )
    f_live = get_font(800, 22)
    lb = f_live.getbbox("LIVE")
    draw.text(
        (live_x + (live_w - (lb[2] - lb[0])) // 2, live_y + (live_h - (lb[3] - lb[1])) // 2 - lb[1]),
        "LIVE",
        font=f_live,
        fill=(255, 255, 255, 255),
    )

    # Channel Name, Handle, Business Category with Shop icon
    f_title = get_font(800, 40)
    title_str = "Vạn Dặm Trung Hoa"
    tb = f_title.getbbox(title_str)
    ty = 312 + y_offset
    draw.text(((w - (tb[2] - tb[0])) // 2, ty - tb[1]), title_str, font=f_title, fill=(22, 24, 35, 255))

    f_handle = get_font(500, 26)
    handle_str = "@vandamtrunghoa2024"
    hb = f_handle.getbbox(handle_str)
    hy = ty + 52
    draw.text(((w - (hb[2] - hb[0])) // 2, hy - hb[1]), handle_str, font=f_handle, fill=(138, 139, 145, 255))

    f_sub = get_font(500, 25)
    sub_str = "Vạn Dặm Trung Hoa"
    sb = f_sub.getbbox(sub_str)
    sub_tw = sb[2] - sb[0]
    sy = hy + 38
    shop_ic = SMALL_ICONS["shop"]
    total_sub_w = 30 + 8 + sub_tw
    sub_start_x = (w - total_sub_w) // 2
    canvas.alpha_composite(shop_ic, (sub_start_x, sy - 2))
    draw.text((sub_start_x + 38, sy - sb[1]), sub_str, font=f_sub, fill=(138, 139, 145, 255))

    # 3 Stats Columns: Đã follow | Follower | Thích (matching photo_5767.jpg black numbers + subtle gray dividers)
    stat_y = sy + 52
    f_num = get_font(800, 38)
    f_lbl = get_font(500, 25)
    followed = t >= 0.85
    follower_str = "128,6K" if followed else "128,5K"
    stats = [
        ("12", "Đã follow", 255),
        (follower_str, "Follower", 540),
        ("1,8Tr", "Thích", 825),
    ]
    for num_s, lbl_s, cx_col in stats:
        nb = f_num.getbbox(num_s)
        draw.text((cx_col - (nb[2] - nb[0]) // 2, stat_y - nb[1]), num_s, font=f_num, fill=(22, 24, 35, 255))
        lb2 = f_lbl.getbbox(lbl_s)
        draw.text((cx_col - (lb2[2] - lb2[0]) // 2, stat_y + 46 - lb2[1]), lbl_s, font=f_lbl, fill=(138, 139, 145, 255))

    # Subtle vertical dividers between stat columns
    div_y1, div_y2 = stat_y + 12, stat_y + 58
    draw.line((395, div_y1, 395, div_y2), fill=(232, 232, 235, 255), width=2)
    draw.line((685, div_y1, 685, div_y2), fill=(232, 232, 235, 255), width=2)

    # Action Buttons Row (y = 602..698) - GIỐNG HỆT 100% CLIP MẪU DEER (top_18.jpg -> top_23.jpg):
    btn_y = stat_y + 98
    btn_h = 96
    f_btn = get_font(700, 31)

    if not followed:
        # Trạng thái 1 (Trước khi bấm Follow: t < 0.85s) - Giống hệt top_18.jpg của Deer:
        # Nút 1 (Trái): Đỏ hồng '#F21C58' chữ 'Follow' | Nút 2 (Giữa): Xám '#F1F1F2' chữ 'Nhắn tin' | Nút 3 (Phải): Tròn '▾'
        u1_x1, u1_x2 = 142, 468
        u2_x1, u2_x2 = 484, 808
        u3_x1, u3_x2 = 824, 938

        draw.rounded_rectangle((u1_x1, btn_y, u1_x2, btn_y + btn_h), radius=48, fill=(242, 28, 88, 255))
        b1_txt = "Follow"
        b1_box = f_btn.getbbox(b1_txt)
        b1_tw = b1_box[2] - b1_box[0]
        draw.text(
            ((u1_x1 + u1_x2 - b1_tw) // 2, btn_y + (btn_h - (b1_box[3] - b1_box[1])) // 2 - b1_box[1]),
            b1_txt,
            font=f_btn,
            fill=(255, 255, 255, 255),
        )

        draw.rounded_rectangle((u2_x1, btn_y, u2_x2, btn_y + btn_h), radius=48, fill=(241, 241, 242, 255))
        b2_txt = "Nhắn tin"
        b2_box = f_btn.getbbox(b2_txt)
        b2_tw = b2_box[2] - b2_box[0]
        draw.text(
            ((u2_x1 + u2_x2 - b2_tw) // 2, btn_y + (btn_h - (b2_box[3] - b2_box[1])) // 2 - b2_box[1]),
            b2_txt,
            font=f_btn,
            fill=(22, 24, 35, 255),
        )

        draw.rounded_rectangle((u3_x1, btn_y, u3_x2, btn_y + btn_h), radius=48, fill=(241, 241, 242, 255))
        b3_cx, b3_cy = (u3_x1 + u3_x2) // 2, btn_y + btn_h // 2
        draw.polygon(
            [(b3_cx - 11, b3_cy - 5), (b3_cx + 11, b3_cy - 5), (b3_cx, b3_cy + 8)],
            fill=(22, 24, 35, 255),
        )
    else:
        # Trạng thái 2 (Từ t >= 0.85s trở đi): Giống hệt 100% top_23.jpg & photo_5767.jpg!
        b1_x1, b1_x2 = 165, 615
        b2_x1, b2_x2 = 635, 765
        b3_x1, b3_x2 = 785, 915

        msg_clicked = t >= 2.65
        # Hiệu ứng lún & nảy đàn hồi của nút Nhắn tin đúng khoảnh khắc mũi tên vàng click vào (2.54s .. 2.82s)
        if 2.54 <= t < 2.65:
            u_press = (t - 2.54) / 0.11
            btn_sc = 1.0 - 0.08 * math.sin(u_press * math.pi)
        elif 2.65 <= t < 2.82:
            u_rebound = (t - 2.65) / 0.17
            btn_sc = 1.0 + 0.05 * math.sin(u_rebound * math.pi)
        else:
            btn_sc = 1.0

        bw_cur = int((b1_x2 - b1_x1) * btn_sc)
        bh_cur = int(btn_h * btn_sc)
        bx1_cur = (b1_x1 + b1_x2 - bw_cur) // 2
        by1_cur = btn_y + (btn_h - bh_cur) // 2
        bx2_cur = bx1_cur + bw_cur
        by2_cur = by1_cur + bh_cur

        if not msg_clicked:
            b1_bg = (228, 229, 231, 255) if (2.54 <= t < 2.65) else (241, 241, 242, 255)
            b1_fg = (22, 24, 35, 255)
            plane_ic = SMALL_ICONS["plane_black"]
        else:
            # Khi mũi tên vàng click vào Nhắn tin (t >= 2.65s): Nút Nhắn tin bật sang màu Đỏ Hồng TikTok (#FE2C55) chữ trắng đồng bộ 100% với nút Follow của video mẫu
            b1_bg = (254, 44, 85, 255)
            b1_fg = (255, 255, 255, 255)
            plane_ic = SMALL_ICONS["plane_white"]

        draw.rounded_rectangle(
            (bx1_cur, by1_cur, bx2_cur, by2_cur),
            radius=max(24, int(48 * btn_sc)),
            fill=b1_bg,
        )

        b1_txt = "Nhắn tin"
        b1_box = f_btn.getbbox(b1_txt)
        b1_tw = b1_box[2] - b1_box[0]
        total_w = 38 + 12 + b1_tw
        start_x = (b1_x1 + b1_x2 - total_w) // 2
        canvas.alpha_composite(plane_ic, (start_x, btn_y + (btn_h - 38) // 2))
        draw.text(
            (start_x + 50, btn_y + (btn_h - (b1_box[3] - b1_box[1])) // 2 - b1_box[1]),
            b1_txt,
            font=f_btn,
            fill=b1_fg,
        )

        draw.rounded_rectangle((b2_x1, btn_y, b2_x2, btn_y + btn_h), radius=48, fill=(241, 241, 242, 255))
        canvas.alpha_composite(SMALL_ICONS["user_follow"], ((b2_x1 + b2_x2 - 44) // 2, btn_y + (btn_h - 44) // 2))

        draw.rounded_rectangle((b3_x1, btn_y, b3_x2, btn_y + btn_h), radius=48, fill=(241, 241, 242, 255))
        b3_cx, b3_cy = (b3_x1 + b3_x2) // 2, btn_y + btn_h // 2
        draw.polygon(
            [(b3_cx - 11, b3_cy - 5), (b3_cx + 11, b3_cy - 5), (b3_cx, b3_cy + 8)],
            fill=(22, 24, 35, 255),
        )

    # MŨI TÊN VÀNG NHẤP NHÁY CHUẨN CLIP MẪU DEER EDUCATION:
    # - Nhịp 1 (t=0.55..0.98s): Nhấp nút Follow + Tiếng Mouse Click gốc
    # - Nhịp 2 (t=2.50..2.94s): Nhấp nút Nhắn tin + Tiếng Mouse Click gốc ngay khi giọng đọc đến đoạn "và nhắn tin ngay..."
    arrow_scales = [0.95, 1.38, 1.04, 0.85, 0.95, 1.04, 1.01, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00]
    if YELLOW_ARROW_PATH.exists():
        if 0.55 <= t <= 0.98:
            f_idx = min(len(arrow_scales) - 1, max(0, int((t - 0.55) * 30)))
            sc = arrow_scales[f_idx]
            base_arrow = Image.open(YELLOW_ARROW_PATH).convert("RGBA")
            aw, ah = max(1, int(base_arrow.width * sc)), max(1, int(base_arrow.height * sc))
            scaled_arrow = base_arrow.resize((aw, ah), Image.Resampling.LANCZOS)
            acx, acy = 232, btn_y + 128
            canvas.alpha_composite(scaled_arrow, (acx - aw // 2, acy - ah // 2))
        elif 2.50 <= t <= 2.94:
            f_idx = min(len(arrow_scales) - 1, max(0, int((t - 2.50) * 30)))
            sc = arrow_scales[f_idx]
            base_arrow = Image.open(YELLOW_ARROW_PATH).convert("RGBA")
            aw, ah = max(1, int(base_arrow.width * sc)), max(1, int(base_arrow.height * sc))
            scaled_arrow = base_arrow.resize((aw, ah), Image.Resampling.LANCZOS)
            acx, acy = 335, btn_y + 128
            canvas.alpha_composite(scaled_arrow, (acx - aw // 2, acy - ah // 2))

    # Bottom half: Emerald Green gradient footer + Call-To-Action Subtitle Card
    y_grad_start = 1320
    grad_h = h - y_grad_start
    strip = Image.new("RGBA", (1, grad_h))
    spx = strip.load()
    for i in range(grad_h):
        gt = i / max(1, grad_h - 1)
        alpha = int(min(255, gt * gt * 255 * 1.15))
        r = int(27 + (8 - 27) * gt)
        g = int(127 + (44 - 127) * gt)
        b = int(61 + (20 - 61) * gt)
        spx[0, i] = (r, g, b, alpha)
    canvas.alpha_composite(strip.resize((w, grad_h), Image.Resampling.BILINEAR), (0, y_grad_start))

    # Synchronized CTA Text Box at bottom (y = 1520..1760)
    cta_box_x1, cta_box_x2 = 64, w - 64
    cta_box_y1, cta_box_y2 = 1515, 1755
    draw.rounded_rectangle(
        (cta_box_x1, cta_box_y1, cta_box_x2, cta_box_y2),
        radius=28,
        fill=(10, 56, 26, 230),
        outline=(249, 178, 24, 255),
        width=4,
    )

    f_cta1 = get_font(800, 38)
    f_cta2 = get_font(700, 31)
    if t < 2.15:
        line_top = "FOLLOW VẠN DẶM TRUNG HOA"
        line_bot = "Bỏ túi kinh nghiệm vi vu Trung Quốc mỗi ngày"
    else:
        line_top = "NHẮN TIN NHẬN LỊCH TRÌNH TOUR"
        line_bot = "Tư vấn hành trình trọn gói - Uy tín hàng đầu"

    b_top = f_cta1.getbbox(line_top)
    draw.text(
        ((w - (b_top[2] - b_top[0])) // 2, cta_box_y1 + 52 - b_top[1]),
        line_top,
        font=f_cta1,
        fill=(249, 178, 24, 255),
    )
    b_bot = f_cta2.getbbox(line_bot)
    draw.text(
        ((w - (b_bot[2] - b_bot[0])) // 2, cta_box_y1 + 132 - b_bot[1]),
        line_bot,
        font=f_cta2,
        fill=(255, 255, 255, 255),
    )

    return canvas


async def main():
    out_dir = Path(r"C:\Users\AZURE\.gemini\antigravity-cli\brain\a5adeaa7-6a91-4bc0-b609-42c38c0caea3\scratch\outro_build")
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate Vbee Voiceover for the Outro (or reuse if already synthesized)
    voice_path = out_dir / "outro_voice.mp3"
    cta_script = "Follow Vạn Dặm Trung Hoa để bỏ túi kinh nghiệm vi vu, và nhắn tin ngay để nhận lịch trình tour đẹp nhất nhé!"
    if not voice_path.exists():
        res = await vbee_tts.convert_text_to_speech(
            text=cta_script,
            voice_code="hn_male_manhdung_news_48k-fhg",
            speed_rate=1.08,
            output_path=voice_path,
            auto_fit=False,
        )
        print("Vbee TTS result:", res)
    voice_dur = vbee_tts.get_audio_duration(voice_path)
    outro_dur = max(4.2, min(5.2, voice_dur + 0.35))
    fps = 30
    total_frames = int(outro_dur * fps)
    print(f"Outro duration: {outro_dur:.2f}s ({total_frames} frames)")

    # 2. Generate Studio SFX WAV
    sfx_wav = out_dir / "outro_sfx.wav"
    generate_sfx_wav(sfx_wav, duration=outro_dur)

    # 3. Render transparent PNG sequence for the Outro overlay (reuse if already rendered)
    if not (frames_dir / f"overlay_{total_frames - 1:04d}.png").exists() or os.environ.get("FORCE_RENDER_FRAMES") == "1":
        avatar_im = prepare_circular_avatar(LOGO_SOURCE_PATH, size=204)
        for idx in range(total_frames):
            t = idx / fps
            frame_im = render_profile_header_overlay(t, outro_dur, avatar_im)
            frame_path = frames_dir / f"overlay_{idx:04d}.png"
            frame_im.save(str(frame_path), "PNG")

    # 4. Composite over the scenic footage (bottom half) using FFmpeg
    bg_video = MEDIA_DIR / "raw_1.mp4"
    if not bg_video.exists():
        bg_video = MEDIA_DIR / "vandam_reel_thuong_hai_len_den.mp4"

    outro_mp4 = ATTACH_DIR / "vandam_outro_cta_phuong_an_B.mp4"
    filter_complex = (
        f"[0:v]scale=1080:1200:force_original_aspect_ratio=increase,crop=1080:1200,"
        f"pad=1080:1920:0:720:white,fps={fps},trim=0:{outro_dur:.2f},setpts=PTS-STARTPTS[bg];"
        f"[1:v]fps={fps},setpts=PTS-STARTPTS[ov];"
        f"[bg][ov]overlay=0:0:shortest=1[vout];"
        f"[2:a]volume='if(between(t,0.60,0.82)+between(t,2.58,2.85),0.40,1.20)':eval=frame[va];"
        f"[3:a]volume=2.20[sa];"
        f"[va][sa]amix=inputs=2:duration=longest:dropout_transition=1:normalize=0[aout]"
    )
    cmd = [
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-i", str(bg_video),
        "-framerate", str(fps), "-i", str(frames_dir / "overlay_%04d.png"),
        "-i", str(voice_path),
        "-i", str(sfx_wav),
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{outro_dur:.2f}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        str(outro_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("FFmpeg outro rc:", r.returncode)
    if r.returncode != 0:
        print("FFmpeg stderr:", r.stderr[-800:])
        sys.exit(1)

    import shutil
    official_outro_mp4 = MEDIA_DIR / "vandam_outro_cta_official.mp4"
    shutil.copy2(outro_mp4, official_outro_mp4)

    # Extract high-res preview image from rendered MP4 at t=2.70s (showing the Yellow Arrow clicking Nhắn tin & clean scenic footage)
    preview_jpg = ATTACH_DIR / "vandam_outro_cta_preview.jpg"
    subprocess.run([
        "ffmpeg", "-y", "-ss", "2.70", "-i", str(outro_mp4),
        "-frames:v", "1", "-q:v", "2", str(preview_jpg)
    ], capture_output=True)

    # 5. Also create a full demo Reel = last 8 seconds of Thượng Hải Reel + Outro CTA
    main_reel = MEDIA_DIR / "vandam_reel_thuong_hai_len_den.mp4"
    full_demo_mp4 = ATTACH_DIR / "vandam_demo_full_kem_outro_B.mp4"
    if main_reel.exists():
        cmd_concat = [
            "ffmpeg", "-y",
            "-i", str(main_reel),
            "-i", str(outro_mp4),
            "-filter_complex",
            "[0:v]fps=30,scale=1080:1920,setsar=1[v0];"
            "[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a0];"
            "[1:v]fps=30,scale=1080:1920,setsar=1[v1];"
            "[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(full_demo_mp4),
        ]
        rc2 = subprocess.run(cmd_concat, capture_output=True, text=True)
        print("FFmpeg concat full demo rc:", rc2.returncode)

    print("DONE! Files:", outro_mp4, preview_jpg, full_demo_mp4)


if __name__ == "__main__":
    asyncio.run(main())
