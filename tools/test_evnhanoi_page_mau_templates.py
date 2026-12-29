"""
test_evnhanoi_page_mau_templates.py
Bộ công cụ dựng ấn phẩm mẫu EVNHANOI chuẩn thiết kế Agency & Editorial:
- Tỷ lệ chuẩn: Vuông 1:1 (1200x1200) - Tối ưu cho Facebook Feed
- Phong cách: Đơn giản, chỉn chu, chuyên nghiệp - Xóa bỏ 100% cảm giác AI/hộp thô cứng
- 3 Templates thiết kế:
  1. Template 1 (Văn Hóa Doanh Nghiệp & Người Thợ Điện): Photo Hero 1:1, ảnh thật máy ảnh Canon 59 tấm, typography phân cấp, không đóng hộp.
  2. Template 2 (Infographic An Toàn & Khuyến Cáo): Thiết kế đồ họa phẳng hiện đại, 4 thẻ thông tin cân đối, badge số trực quan.
  3. Template 3 (Bản Tin Sự Kiện & Vận Hành): Khung báo chí trang trọng, bảo toàn 100% tỷ lệ ảnh chụp, tiêu đề 2 tông màu.
"""

import os
import re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
SERVER_DIR = ROOT_DIR / "server"
BRAIN_DIR = ROOT_DIR / "brains" / "Brain Default"
ASSETS_DIR = BRAIN_DIR / "outputs" / "evn_key_visual" / "assets"
GDRIVE_59_DIR = BRAIN_DIR / "outputs" / "evn_key_visual" / "viet_anh_gdrive_59" / "optimized"
OUT_DIR = BRAIN_DIR / "outputs" / "evnhanoi_radar_24h"
FONT_DIR = BRAIN_DIR / "skills" / "form-video-tin-tuc-1" / "assets" / "fonts"

OUT_DIR.mkdir(parents=True, exist_ok=True)

def get_font(weight, size):
    weights = [400, 600, 700, 800, 900]
    best_w = min(weights, key=lambda w: abs(w - weight))
    fp = FONT_DIR / f"be-vietnam-pro-{best_w}.ttf"
    if fp.exists():
        return ImageFont.truetype(str(fp), size)
    return ImageFont.load_default()

def create_evnhanoi_vector_logo(target_height=60):
    """Tạo logo EVNHANOI chuẩn transparent không khung cho nền tối"""
    logo_orig = Image.open(ASSETS_DIR / "evnhanoi_logo_horizontal.jpg").convert('RGB')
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
    f_evn = get_font(900, f_size)
    f_hanoi = get_font(900, f_size)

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


# ==========================================
# THUẬT TOÁN CHỐNG RƠI CHỮ & MỒ CÔI TIẾNG VIỆT
# ==========================================
VN_COMPOUNDS = [
    # Ngành điện & kỹ thuật
    "trạm biến áp", "lưới điện", "hành lang an toàn", "hành lang", "an toàn điện", 
    "an toàn", "phóng điện", "chập cháy", "truyền tải", "đường dây truyền tải", 
    "đường dây", "công trình điện lực", "công trình", "điện lực", "thủ đô", 
    "công suất đỉnh", "phụ tải", "cao áp", "trung áp", "hạ áp", "công tơ điện tử", 
    "chuyển đổi số", "tiết kiệm điện", "năng lượng tái tạo", "mặt trời mái nhà",
    # Hành lang & an toàn dân sinh
    "thả diều", "vật bay", "bắn pháo giấy", "pháo giấy", "tráng kim loại", "cơi nới", 
    "nhà ở", "biển quảng cáo", "giàn giáo kim loại", "giàn giáo", "khoảng cách an toàn", 
    "khoảng cách", "phát quang", "tỉa cành cây", "tỉa cành", "mùa mưa bão", 
    "mưa bão", "cây đổ", "hiện tượng bất thường", "hiện tượng", "bất thường", 
    "vi phạm", "khẩn cấp", "tổng đài", "cơ quan chức năng", "chức năng", 
    "thông báo", "kiểm tra", "liền kề", "định kỳ", "tối thiểu", "quy định",
    "gần đường dây",
    # Văn hóa & doanh nghiệp
    "kỷ luật", "nghiêm túc", "chính mình", "trách nhiệm", "sửa chữa", 
    "chúng ta", "mỗi người", "không chỉ", "mà còn", "làm tốt", "làm đúng",
    "khi chưa", "tăng cường", "phối hợp", "đảm bảo", "cung cấp", "cung ứng",
    "chủ động", "kịp thời", "phát hiện", "tuyệt đối", "chuyên nghiệp", "tận tâm"
]

DANGLING_CONJUNCTIONS = ["và", "hoặc", "của", "cho", "ở", "với", "để", "là", "trong", "khi", "do", "tại", "theo", "nhằm", "mà", "gần"]

def bind_vietnamese_compounds(text: str) -> str:
    """Khóa chặt từ ghép và liên từ tiếng Việt bằng NBSP để không bao giờ bị bẻ đôi giữa 2 dòng."""
    s = text.strip()
    for comp in sorted(VN_COMPOUNDS, key=lambda c: len(c), reverse=True):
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

def wrap_vietnamese_balanced(text: str, font: ImageFont.FreeTypeFont, max_w: int, draw: ImageDraw.ImageDraw, min_words_last: int = 4) -> list:
    """Tự động phân dòng cân đối, triệt tiêu 100% hiện tượng rơi chữ mồ côi (widows/orphans)."""
    if "\n" in text:
        final_lines = []
        for raw_p in text.split("\n"):
            p = raw_p.strip()
            if p:
                final_lines.extend(wrap_vietnamese_balanced(p, font, max_w, draw, min_words_last))
        return final_lines

    bound = bind_vietnamese_compounds(text)
    tokens = [t for t in bound.split(" ") if t]
    if not tokens:
        return []

    lines_tokens = []
    curr = []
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


# ==========================================
# 1. TEMPLATE 1: VĂN HÓA & CON NGƯỜI (EDITORIAL 1:1)
# ==========================================
# TEMPLATE 1: VĂN HÓA DOANH NGHIỆP & NGƯỜI THỢ ĐIỆN THỦ ĐÔ (1:1)
# ==========================================
def render_template_culture_1to1(
    bg_img_path,
    headline_lines=("KỶ LUẬT LÀ", "SỰ NGHIÊM TÚC", "VỚI CHÍNH MÌNH"),
    tag_values=("AN TOÀN", "TRÁCH NHIỆM", "CHUYÊN NGHIỆP"),
    quote_lines=(
        "Kỷ luật không chỉ giúp chúng ta",
        "làm đúng, mà còn nhắc mỗi người",
        "phải có trách nhiệm sửa chữa",
        "khi chưa làm tốt."
    ),
    highlight_quote_indices=(2, 3),
    crop_align="right",
    out_filename="sample_page_mau_1_culture.jpg"
):
    """
    Template 1: Bố cục Photo Hero 1:1 chuẩn tạp chí (Editorial Magazine Layout):
    - Đẩy chủ thể sang góc 1/3 bên phải (Rule of Thirds), không cắt lưng hay ghế.
    - Cụm chữ (Logo, Headline, Quote) gom gọn trong vùng không gian âm (Negative Space) góc trên bên trái.
    - Tuyệt đối không đè chữ lên người, mũ bảo hộ, khuôn mặt hay đôi bàn tay thao tác.
    """
    W, H = 1200, 1200
    canvas = Image.new("RGBA", (W, H), (0, 24, 64, 255))

    if bg_img_path and Path(bg_img_path).exists():
        im = Image.open(bg_img_path).convert("RGB")
        iw, ih = im.size
        min_dim = min(iw, ih)
        # Sử dụng offset 380px để đưa chủ thể dịch sang phải, nhường toàn bộ góc trái cho text
        if crop_align == "right":
            left = min(iw - min_dim, 380)
        elif crop_align == "center":
            left = (iw - min_dim) // 2
        else:
            left = 0
        top = 0
        im_square = im.crop((left, top, left + min_dim, top + min_dim))
        im_resized = im_square.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")
        canvas.paste(im_resized, (0, 0))

    # Gradient Vignette cao cấp CHỈ giới hạn ở góc trên bên trái (x: 0..600, y: 0..700)
    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdr = ImageDraw.Draw(vignette)
    for y in range(0, 700):
        for x in range(0, 600, 4):
            dx = x / 600.0
            dy = y / 700.0
            dist = (dx * 1.25 + dy * 0.75) / 1.414
            if dist < 1.0:
                alpha = int(220 * ((1.0 - dist) ** 1.35))
                vdr.rectangle((x, y, x + 4, y + 1), fill=(1, 18, 52, min(alpha, 215)))

    canvas = Image.alpha_composite(canvas, vignette)
    draw = ImageDraw.Draw(canvas)

    # 1. Logo EVNHANOI vector không khung
    logo = create_evnhanoi_vector_logo(target_height=56)
    canvas.paste(logo, (56, 46), logo)

    # 2. Top-right brand text
    f_tag_main = get_font(800, 17)
    f_tag_sub = get_font(600, 13)
    rx = W - 56
    t1, t2 = "VĂN HÓA", "EVNHANOI"
    bb1 = draw.textbbox((0, 0), t1, font=f_tag_main)
    bb2 = draw.textbbox((0, 0), t2, font=f_tag_main)
    w_block = max(bb1[2]-bb1[0], bb2[2]-bb2[0])
    block_left = rx - w_block

    draw.text((block_left + (w_block - (bb1[2]-bb1[0])) // 2, 46), t1, font=f_tag_main, fill=(240, 248, 255, 240))
    draw.text((block_left + (w_block - (bb2[2]-bb2[0])) // 2, 68), t2, font=f_tag_main, fill=(240, 248, 255, 240))

    line_y = 96
    draw.line([(block_left + 10, line_y), (rx - 10, line_y)], fill=(255, 255, 255, 110), width=1)

    val_y = line_y + 10
    for val in tag_values:
        bb_v = draw.textbbox((0, 0), val, font=f_tag_sub)
        vw = bb_v[2] - bb_v[0]
        draw.text((block_left + (w_block - vw) // 2, val_y), val, font=f_tag_sub, fill=(215, 230, 255, 190))
        val_y += 20

    # 3. Headline 3 dòng gom gọn bên trái
    hx = 56
    hy = 155
    f_h_sub = get_font(800, 38)
    f_h_main = get_font(900, 48)

    draw.text((hx, hy), headline_lines[0], font=f_h_sub, fill=(255, 255, 255, 255))
    bb_l1 = draw.textbbox((hx, hy), headline_lines[0], font=f_h_sub)

    hy_2 = bb_l1[3] + 8
    draw.text((hx, hy_2), headline_lines[1], font=f_h_main, fill=(255, 98, 0, 255))
    bb_l2 = draw.textbbox((hx, hy_2), headline_lines[1], font=f_h_main)

    hy_3 = bb_l2[3] + 8
    draw.text((hx, hy_3), headline_lines[2], font=f_h_sub, fill=(255, 255, 255, 255))
    bb_l3 = draw.textbbox((hx, hy_3), headline_lines[2], font=f_h_sub)

    accent_y = bb_l3[3] + 16
    draw.rounded_rectangle((hx, accent_y, hx + 70, accent_y + 4), radius=2, fill=(255, 98, 0, 255))

    # 4. Quote đặt ngay dưới Accent (y ~ 380..520), hoàn toàn không chạm vào người hay bàn phím
    qy = accent_y + 24
    f_quote_symbol = get_font(900, 44)
    draw.text((hx, qy - 12), "“", font=f_quote_symbol, fill=(255, 98, 0, 255))

    f_quote_regular = get_font(400, 21)
    f_quote_bold_orange = get_font(700, 22)

    curr_qy = qy + 36
    for idx, line in enumerate(quote_lines):
        if idx in highlight_quote_indices:
            draw.text((hx, curr_qy), line, font=f_quote_bold_orange, fill=(255, 135, 35, 255))
        else:
            draw.text((hx, curr_qy), line, font=f_quote_regular, fill=(240, 246, 255, 235))
        curr_qy += 32

    # Subtitle điều độ 24/7
    f_sub_cta = get_font(600, 14)
    draw.text((hx, curr_qy + 18), "HỆ THỐNG ĐIỀU ĐỘ VÀ VẬN HÀNH 24/7", font=f_sub_cta, fill=(185, 215, 250, 175))

    final_img = canvas.convert("RGB")
    out_p = OUT_DIR / out_filename
    final_img.save(out_p, format="JPEG", quality=95)
    return out_p


# ==========================================
# 2. TEMPLATE 2: INFOGRAPHIC AN TOÀN (MODERN FLAT CARDS)
# ==========================================
def render_template_infographic_1to1(
    headline="KHUYẾN CÁO AN TOÀN HÀNH LANG LƯỚI ĐIỆN",
    items=(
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
    ),
    out_filename="sample_page_mau_2_infographic.jpg"
):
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

    f_tag = get_font(700, 15)
    f_h_main = get_font(900, 26)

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

    f_num = get_font(900, 24)
    f_card_title = get_font(800, 22)
    f_card_body = get_font(400, 19)
    f_card_warn = get_font(700, 16)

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

    f_foot_label = get_font(600, 19)
    f_foot_val = get_font(800, 21)

    foot_y = H - footer_h + (footer_h - 24) // 2 - 2
    draw.text((56, foot_y), "☎  TỔNG ĐÀI CSKH (24/7):", font=f_foot_label, fill=(215, 230, 255))
    draw.text((310, foot_y), "1900 1288  |  1558", font=f_foot_val, fill=(255, 190, 40))

    right_txt = "📲  TẢI APP EVNHANOI:  app.evnhanoi.vn"
    bb_rt = draw.textbbox((0, 0), right_txt, font=f_foot_label)
    draw.text((W - 56 - (bb_rt[2] - bb_rt[0]), foot_y), right_txt, font=f_foot_label, fill=(235, 245, 255))

    out_p = OUT_DIR / out_filename
    canvas.save(out_p, format="JPEG", quality=95)
    return out_p


# ==========================================
# 3. TEMPLATE 3: BẢN TIN SỰ KIỆN (EDITORIAL NEWS 1:1)
# ==========================================
def render_template_news_frame_1to1(
    news_img_path,
    headline="EVNNPT VÀ EVNHANOI TĂNG CƯỜNG PHỐI HỢP, ĐẢM BẢO CUNG CẤP ĐIỆN CHO THỦ ĐÔ",
    category_badge="ĐỒNG BỘ ĐẦU TƯ LƯỚI ĐIỆN",
    source_label="Báo Lao Động / EVNNPT & EVNHANOI",
    out_filename="sample_page_mau_3_news_frame.jpg"
):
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

    f_cat = get_font(700, 16)
    bb_cat = draw.textbbox((0, 0), category_badge, font=f_cat)
    cat_w = bb_cat[2] - bb_cat[0]
    cat_x = W - 56 - cat_w - 24
    cat_y = 48
    draw.rounded_rectangle((cat_x, cat_y, W - 56, cat_y + 36), radius=6, fill=(237, 28, 36))
    draw.text((cat_x + 12, cat_y + 8), category_badge, font=f_cat, fill=(255, 255, 255))

    frame_x, frame_y = 56, 116
    frame_w, frame_h = W - 112, 690

    if news_img_path and Path(news_img_path).exists():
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

    draw.rounded_rectangle((56, 836, 140, 840), radius=2, fill=(255, 98, 0))

    f_title = get_font(900, 36)
    lines = wrap_vietnamese_balanced(headline, f_title, frame_w, draw, min_words_last=4)

    ty = 858
    for idx, l in enumerate(lines[:3]):
        fill_col = (255, 255, 255) if idx == 0 else (255, 185, 40)
        draw.text((56, ty), l, font=f_title, fill=fill_col)
        ty += 46

    f_src = get_font(600, 18)
    draw.text((56, ty + 12), f"📌 Nguồn: {source_label}", font=f_src, fill=(180, 205, 240))

    footer_h = 60
    draw.rectangle((0, H - footer_h, W, H), fill=(0, 16, 42))
    draw.line([(0, H - footer_h), (W, H - footer_h)], fill=(255, 255, 255, 40), width=1)

    f_foot = get_font(600, 18)
    draw.text((56, H - footer_h + 20), "EVNHANOI - KÊNH TIN TỨC 24H  •  TỔNG ĐÀI CSKH: 1900 1288 - 1558", font=f_foot, fill=(200, 220, 250))
    bb_app = draw.textbbox((0, 0), "app.evnhanoi.vn", font=f_foot)
    draw.text((W - 56 - (bb_app[2] - bb_app[0]), H - footer_h + 20), "app.evnhanoi.vn", font=f_foot, fill=(255, 190, 40))

    out_p = OUT_DIR / out_filename
    canvas.save(out_p, format="JPEG", quality=95)
    return out_p

if __name__ == "__main__":
    print("Render 3 bản mẫu hoàn thiện chuẩn agency...")
    img_worker = GDRIVE_59_DIR / "632A3020.jpg"
    p1 = render_template_culture_1to1(img_worker, crop_align="right", out_filename="sample_page_mau_1_culture.jpg")
    p2 = render_template_infographic_1to1(out_filename="sample_page_mau_2_infographic.jpg")
    news_img = BRAIN_DIR / "outputs" / "evnhanoi_radar_24h" / "src_press_evnhn_151bbe10e29b.jpg"
    if not news_img.exists():
        news_img = GDRIVE_59_DIR / "632A3788.jpg"
    p3 = render_template_news_frame_1to1(news_img, out_filename="sample_page_mau_3_news_frame.jpg")
    print("Hoàn thành:", p1, p2, p3)
