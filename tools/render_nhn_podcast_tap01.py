# -*- coding: utf-8 -*-
"""
Script sản xuất tự động Video Podcast chuẩn The Coming Wave (Shorts/Reels 9:16 - 1080x1920)
Nhận diện thương hiệu Nguyễn Hải Nam (NHN) - Dịch vụ Quảng cáo Online & Cố vấn CMO B2B.
Tập 01: "Vì sao 80% doanh nghiệp SME đang đốt tiền Ads vô ích năm 2026?"
"""
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
DATA_DIR = ROOT_DIR / "data"
OUT_DIR = DATA_DIR / "podcast_tap01"
OUT_DIR.mkdir(parents=True, exist_ok=True)

ATTACH_DIR = ROOT_DIR / "brains" / "Brain Default" / "attachments"
ATTACH_DIR.mkdir(parents=True, exist_ok=True)

FONTS_DIR = DATA_DIR / "fonts"
FONT_BOLD = str(FONTS_DIR / "BeVietnamPro-Bold.ttf")
FONT_SEMIBOLD = str(FONTS_DIR / "BeVietnamPro-SemiBold.ttf")
FONT_MEDIUM = str(FONTS_DIR / "BeVietnamPro-Medium.ttf")

AUDIO_PATH = OUT_DIR / "master_audio_tap01.mp3"
OUT_VIDEO_PATH = OUT_DIR / "nhn_podcast_tap01_fb_ads_sme_2026.mp4"
PREVIEW_IMG_PATH = ATTACH_DIR / "nhn_podcast_tap01_preview.jpg"

DESK_PATH = ROOT_DIR / "brains" / "Brain Default" / "exports" / "nguyenhainam-assets" / "nhn-ceo-desk-v4.jpg"
PORTRAIT_1_PATH = DATA_DIR / "nguyenhainam_media" / "08_nhn_portrait_thought_leader_pose.jpg"
PORTRAIT_2_PATH = DATA_DIR / "nguyenhainam_media" / "07_nhn_portrait_hand_chin_modern.jpg"
PORTRAIT_3_PATH = DATA_DIR / "nguyenhainam_media" / "01_nhn_portrait_arms_crossed_front.jpg"

W, H = 1080, 1920
FPS = 30
TOTAL_DURATION = 43.03
TOTAL_FRAMES = int(TOTAL_DURATION * FPS) # ~1291 frames

def load_fonts():
    return {
        "badge": ImageFont.truetype(FONT_BOLD, 22),
        "ep": ImageFont.truetype(FONT_BOLD, 18),
        "hook_l1": ImageFont.truetype(FONT_BOLD, 34),
        "hook_l2": ImageFont.truetype(FONT_BOLD, 34),
        "sub_tag": ImageFont.truetype(FONT_BOLD, 18),
        "sub_l1": ImageFont.truetype(FONT_MEDIUM, 25),
        "sub_l2": ImageFont.truetype(FONT_BOLD, 29),
        "srv_title": ImageFont.truetype(FONT_BOLD, 26),
        "bullet": ImageFont.truetype(FONT_MEDIUM, 20),
        "cta_contact": ImageFont.truetype(FONT_BOLD, 21),
        "card_badge": ImageFont.truetype(FONT_BOLD, 20),
        "card_title": ImageFont.truetype(FONT_BOLD, 24),
        "card_bullet": ImageFont.truetype(FONT_SEMIBOLD, 20),
    }

def draw_rounded_rect(draw, bbox, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(bbox, radius=radius, fill=fill, outline=outline, width=width)

def pre_render_base_frame(fonts):
    """Vẽ nền và các phần tĩnh của frame nhận diện (Header & Footer)"""
    base = Image.new("RGB", (W, H), "#0b1120")
    draw = ImageDraw.Draw(base)

    # 1. Studio background gradient
    for y in range(H):
        ratio = y / H
        r = int(11 * (1 - ratio) + 8 * ratio)
        g = int(17 * (1 - ratio) + 20 * ratio)
        b = int(32 * (1 - ratio) + 40 * ratio)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Glow spots
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([(100, 300), (980, 1200)], fill=(37, 99, 235, 30))
    gdraw.ellipse([(-100, 1200), (600, 1800)], fill=(217, 119, 6, 25))
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    base.paste(glow, (0, 0), glow)
    draw = ImageDraw.Draw(base)

    # 2. TOP BRANDING & HOOK CARD (Y: 45 - 250)
    # Episode tag
    draw_rounded_rect(draw, [W - 250, 48, W - 50, 100], radius=26, fill="#0f172a", outline="#64748b", width=1)
    draw.text((W - 215, 64), "TẬP 01 · 2026", fill="#38bdf8", font=fonts["ep"])

    # Headline Card
    draw_rounded_rect(draw, [40, 115, W - 40, 248], radius=20, fill="#0f172a", outline="#fbbf24", width=2)
    draw.text((65, 134), "VÌ SAO 80% DOANH NGHIỆP SME", fill="#ffffff", font=fonts["hook_l1"])
    draw.text((65, 182), "ĐANG ĐỐT TIỀN ADS VÔ ÍCH NĂM 2026?", fill="#f59e0b", font=fonts["hook_l2"])

    # 3. BOTTOM CTA FOOTER (Y: 1570 - 1875)
    draw_rounded_rect(draw, [40, 1570, W - 40, 1870], radius=22, fill="#0f172a", outline="#3b82f6", width=2)
    draw.text((70, 1598), "DỊCH VỤ QUẢNG CÁO ONLINE & CỐ VẤN CMO B2B", fill="#60a5fa", font=fonts["srv_title"])

    bullets = [
        "Quản trị Facebook/TikTok Ads chuyển đổi · Giảm 35-50% chi phí CPA",
        "Xưởng sản xuất Creative AI & Video ngắn Modular · Ra đơn bền vững",
        "Setup Phòng Sale - Marketing AI trọn gói · Tiết kiệm 78,1% quỹ lương"
    ]
    by = 1646
    for b in bullets:
        draw.ellipse([75, by + 6, 87, by + 18], fill="#38bdf8")
        draw.text((100, by), b, fill="#e2e8f0", font=fonts["bullet"])
        by += 38

    draw_rounded_rect(draw, [65, 1785, W - 65, 1845], radius=14, fill="#1e3a8a", outline="#60a5fa", width=1)
    draw.text((95, 1800), "Cố vấn trực tiếp: nguyenhainam.net  |  Hotline/Zalo: 0868 931 691", fill="#ffffff", font=fonts["cta_contact"])

    return base

# Kịch bản phụ đề khớp chính xác 9 mốc thời gian của voiceover
SUBTITLE_TRACKS = [
    # (start_s, end_s, line1, line2, line2_color)
    (0.0, 3.5, "Càng tăng ngân sách Ads thì doanh số tăng,", "NHƯNG CUỐI THÁNG LẠI ÂM TIỀN!", "#ef4444"),
    (3.5, 7.2, "Doanh thu tăng ảo nhưng chi phí phình to,", "TIỀN LÃI KHÔNG THẤY ĐÂU!", "#ef4444"),
    (7.2, 10.0, "Tại sao 80% chủ doanh nghiệp SME", "ĐANG MẮC KẸT Ở CÁI BẪY NÀY?", "#fbbf24"),
    (10.0, 14.0, "Chạy Ads theo tư duy của 5 năm trước:", "CẮM ĐẦU NHẮM SỞ THÍCH CHI TIẾT!", "#ef4444"),
    (14.0, 17.5, "Chia nhỏ tệp li ti khiến cho máy học", "META BỊ BÓP NGHẸT DỮ LIỆU!", "#ef4444"),
    (17.5, 21.0, "Trong khi thuật toán Andromeda hiện nay", "PHÂN PHỐI HOÀN TOÀN THEO CREATIVE HOOK!", "#fbbf24"),
    (21.0, 24.5, "Hạ tầng tín hiệu CAPI Server-to-Server", "ĐO LƯỜNG ĐIỂM EMQ >= 8.5/10!", "#38bdf8"),
    (24.5, 28.0, "Một mẫu video mở đầu buồn ngủ", "SẼ BỊ LƯỚT QUA TRONG TÍCH TẮC!", "#ef4444"),
    (28.0, 31.0, "Càng cố nhồi tiền thì CPM càng đắt,", "LỢI NHUẬN THỰC TẾ CÀNG TEO TÓP!", "#ef4444"),
    (31.0, 35.0, "Để thoát bẫy doanh thu ảo, doanh nghiệp cần", "CẤU TRÚC CHIẾN DỊCH CBO TINH GỌN!", "#fbbf24"),
    (35.0, 38.5, "Và xưởng sản xuất video ngắn Modular", "TỐC ĐỘ CAO - CHUYỂN ĐỔI BỀN VỮNG!", "#10b981"),
    (38.5, 43.05, "Truy cập nguyenhainam.net hoặc liên hệ", "NGUYỄN HẢI NAM TEAM ĐỂ KIỂM TOÁN!", "#fbbf24"),
]

# Thông tin 4 Scene chính
SCENES = [
    # (start_s, end_s, image_path, card_data)
    (0.0, 10.0, DESK_PATH, {
        "tag": "⚠️ CẢNH BÁO TÀI CHÍNH",
        "title": "BẪY DOANH THU ẢO & LỢI NHUẬN ÂM",
        "bullets": [
            "• 80% SME tăng ngân sách ads nhưng cuối tháng lỗ",
            "• Nhầm lẫn doanh thu hiển thị và tiền thực thu về",
        ],
        "tag_color": "#ef4444",
        "border_color": "#ef4444",
    }),
    (10.0, 21.0, PORTRAIT_1_PATH, {
        "tag": "⚡ THUẬT TOÁN META ADS 2026",
        "title": "TARGETING INVERSION & ANDROMEDA AI",
        "bullets": [
            "• TƯ DUY CŨ: Target sở thích sâu -> Bóp nghẹt máy học",
            "• THUẬT TOÁN MỚI: Broad Targeting + CAPI Signal EMQ 8.5+",
        ],
        "tag_color": "#38bdf8",
        "border_color": "#3b82f6",
    }),
    (21.0, 31.0, PORTRAIT_2_PATH, {
        "tag": "📊 CHẨN ĐOÁN FOREPLAY BENCHMARK",
        "title": "LỖI FIRST-FRAME PROBLEM (HOOK < 15%)",
        "bullets": [
            "• Mở đầu buồn ngủ -> Khách lướt qua trong 3 giây",
            "• Càng nhồi tiền -> CPM càng đắt, lợi nhuận teo tóp",
        ],
        "tag_color": "#f59e0b",
        "border_color": "#f59e0b",
    }),
    (31.0, 43.05, PORTRAIT_3_PATH, {
        "tag": "🚀 GIẢI PHÁP TĂNG TRƯỞNG THỰC CHIẾN",
        "title": "CẤU TRÚC CBO & MODULAR CREATIVE AI",
        "bullets": [
            "• Cấu trúc CBO tinh gọn: 1 Thân video ghép 5 Hook 3s",
            "• Tặng Bảng Kiểm Toán 12 Chỉ Số: NGUYENHAINAM.NET",
        ],
        "tag_color": "#10b981",
        "border_color": "#10b981",
    }),
]

def prepare_scene_images():
    """Tải và cắt chuẩn tỷ lệ ảnh cho khung video trung tâm (992 x 1282)"""
    box_w, box_h = 992, 1282
    prepared = {}
    for sc in SCENES:
        img_path = sc[2]
        if img_path in prepared:
            continue
        if os.path.exists(img_path):
            src = Image.open(img_path).convert("RGB")
            # Fit crop to 992x1282
            target_ratio = box_w / box_h
            src_ratio = src.width / src.height
            if src_ratio > target_ratio:
                new_w = int(src.height * target_ratio)
                left = (src.width - new_w) // 2
                cropped = src.crop((left, 0, left + new_w, src.height))
            else:
                new_h = int(src.width / target_ratio)
                top = max(0, int((src.height - new_h) * 0.15))
                cropped = src.crop((0, top, src.width, top + new_h))
            final_img = cropped.resize((box_w, box_h), Image.Resampling.LANCZOS)
        else:
            final_img = Image.new("RGB", (box_w, box_h), "#111827")
        prepared[img_path] = final_img
    return prepared

def main():
    print("=" * 60)
    print("Bắt đầu quy trình sản xuất Video Podcast NHN Tập 01")
    print(f"File âm thanh: {AUDIO_PATH}")
    print(f"Tổng thời lượng: {TOTAL_DURATION}s ({TOTAL_FRAMES} frames @ {FPS}fps)")
    print("=" * 60)

    fonts = load_fonts()
    base_frame = pre_render_base_frame(fonts)
    scene_imgs = prepare_scene_images()

    # Tạo mask bo tròn góc 20px cho khung video giữa
    box_w, box_h = 992, 1282
    video_mask = Image.new("L", (box_w, box_h), 0)
    ImageDraw.Draw(video_mask).rounded_rectangle([0, 0, box_w, box_h], radius=20, fill=255)

    # Tạo gradient vignette phía dưới ảnh để làm nổi phụ đề
    vignette = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vignette)
    for y in range(800, box_h):
        alpha = int(230 * ((y - 800) / (box_h - 800)) ** 1.3)
        vdraw.line([(0, y), (box_w, y)], fill=(11, 17, 32, alpha))

    # Khởi động tiến trình FFmpeg pipe
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{W}x{H}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-", # stdin
        "-i", str(AUDIO_PATH),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(OUT_VIDEO_PATH)
    ]

    print("Khởi chạy FFmpeg encoder...")
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    t0 = time.time()
    preview_saved = False

    for frame_idx in range(TOTAL_FRAMES):
        t_sec = frame_idx / FPS

        # 1. Xác định Scene hiện tại
        cur_scene = SCENES[0]
        for sc in SCENES:
            if sc[0] <= t_sec < sc[1]:
                cur_scene = sc
                break

        # 2. Lấy ảnh host với hiệu ứng Ken Burns Zoom nhẹ (1.00 -> 1.04)
        sc_dur = cur_scene[1] - cur_scene[0]
        progress = (t_sec - cur_scene[0]) / max(0.1, sc_dur)
        zoom = 1.0 + 0.04 * progress

        src_host = scene_imgs[cur_scene[2]]
        # Crop & scale according to zoom
        crop_w = int(box_w / zoom)
        crop_h = int(box_h / zoom)
        cx, cy = box_w // 2, box_h // 2
        cl = max(0, cx - crop_w // 2)
        ct = max(0, cy - crop_h // 2)
        host_cropped = src_host.crop((cl, ct, cl + crop_w, ct + crop_h))
        host_frame = host_cropped.resize((box_w, box_h), Image.Resampling.BILINEAR)

        # Áp lớp vignette bóng mờ cho phần chân ảnh
        host_frame.paste(vignette, (0, 0), vignette)

        # Ghép ảnh host vào base canvas
        frame = base_frame.copy()
        frame.paste(host_frame, (44, 269), video_mask)
        draw = ImageDraw.Draw(frame)

        # Viền khung video trung tâm
        draw_rounded_rect(draw, [40, 265, W - 40, 1555], radius=24, outline="#3b82f6", width=3)

        # 3. Nút REC nhấp nháy trên Header (chu kỳ 1s)
        rec_on = (frame_idx % FPS) < (FPS * 0.7)
        draw_rounded_rect(draw, [50, 48, 570, 100], radius=26, fill="#1e293b", outline="#3b82f6", width=2)
        rec_color = "#ef4444" if rec_on else "#7f1d1d"
        draw.ellipse([68, 64, 88, 84], fill=rec_color)
        draw.text((104, 62), "NGUYỄN HẢI NAM PODCAST", fill="#ffffff", font=fonts["badge"])

        # 4. Floating Info Card theo từng Scene
        card = cur_scene[3]
        card_box = [65, 290, W - 65, 455]
        draw_rounded_rect(draw, card_box, radius=18, fill="#0f172a", outline=card["border_color"], width=2)
        # Badge
        draw_rounded_rect(draw, [85, 305, 480, 342], radius=10, fill="#1e293b")
        draw.text((98, 312), card["tag"], fill=card["tag_color"], font=fonts["card_badge"])
        # Title
        draw.text((85, 355), card["title"], fill="#ffffff", font=fonts["card_title"])
        # Bullets
        by_c = 392
        for cb in card["bullets"]:
            draw.text((85, by_c), cb, fill="#cbd5e1", font=fonts["card_bullet"])
            by_c += 28

        # 5. Phụ đề Kinetic / Karaoke theo thời gian
        cur_sub = SUBTITLE_TRACKS[0]
        for sub in SUBTITLE_TRACKS:
            if sub[0] <= t_sec < sub[1]:
                cur_sub = sub
                break

        # Khung phụ đề
        draw_rounded_rect(draw, [75, 1340, W - 75, 1520], radius=18, fill="#000000", outline="#fbbf24", width=2)
        draw.text((105, 1354), "🎙 PODCAST INSIGHTS (SPEAKER: CEO NGUYỄN HẢI NAM)", fill="#38bdf8", font=fonts["sub_tag"])
        draw.text((105, 1395), cur_sub[2], fill="#ffffff", font=fonts["sub_l1"])
        draw.text((105, 1442), cur_sub[3], fill=cur_sub[4], font=fonts["sub_l2"])

        # Gửi raw bytes vào FFmpeg
        proc.stdin.write(frame.tobytes())

        # Lưu 1 ảnh preview đại diện ở giây thứ 5
        if not preview_saved and t_sec >= 5.0:
            frame.save(PREVIEW_IMG_PATH, quality=94)
            preview_saved = True

        if frame_idx % 150 == 0:
            elapsed = time.time() - t0
            cur_fps = (frame_idx + 1) / max(0.001, elapsed)
            print(f"Tiến độ: frame {frame_idx}/{TOTAL_FRAMES} ({t_sec:.1f}s) - {cur_fps:.1f} fps")

    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="ignore")
    proc.wait()

    if proc.returncode == 0:
        dt = time.time() - t0
        v_size_mb = OUT_VIDEO_PATH.stat().st_size / (1024 * 1024)
        print("=" * 60)
        print(f"XUẤT VIDEO THÀNH CÔNG: {OUT_VIDEO_PATH}")
        print(f"Dung lượng: {v_size_mb:.2f} MB - Thời gian render: {dt:.1f}s")
        print(f"Ảnh preview: {PREVIEW_IMG_PATH}")
        print("=" * 60)
    else:
        print("LỖI RENDER FFMPEG:", stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
