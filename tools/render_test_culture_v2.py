import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "C:/Users/Admin/Desktop/Nova/tools")
from test_evnhanoi_page_mau_templates import get_font, create_evnhanoi_vector_logo

W, H = 1200, 1200
p = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evn_key_visual\viet_anh_gdrive_59\optimized\632A3020.jpg")
im = Image.open(p).convert("RGB")

# Crop with left=450 so the engineer is shifted comfortably to the right
# 450 + 1280 = 1730 (out of 1920), preserving the full body and chair of the engineer
crop = im.crop((450, 0, 450 + 1280, 1280)).resize((W, H), Image.Resampling.LANCZOS)
canvas = crop.convert("RGBA")

# Gradient vignette ONLY in the upper-left corner
vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
vdr = ImageDraw.Draw(vignette)

for y in range(0, 780):
    for x in range(0, 680, 4):
        dx = x / 680.0
        dy = y / 780.0
        dist = (dx * 1.15 + dy * 0.85) / 1.414
        if dist < 1.0:
            alpha = int(225 * ((1.0 - dist) ** 1.3))
            vdr.rectangle((x, y, x + 4, y + 1), fill=(2, 22, 60, min(alpha, 220)))

canvas = Image.alpha_composite(canvas, vignette)
draw = ImageDraw.Draw(canvas)

# 1. Logo vector EVNHANOI
logo = create_evnhanoi_vector_logo(target_height=58)
canvas.paste(logo, (56, 48), logo)

# 2. Top-right badge: VĂN HÓA EVNHANOI
f_tag_main = get_font(800, 18)
f_tag_sub = get_font(600, 14)
rx = W - 56
t1, t2 = "VĂN HÓA", "EVNHANOI"
bb1 = draw.textbbox((0, 0), t1, font=f_tag_main)
bb2 = draw.textbbox((0, 0), t2, font=f_tag_main)
w_block = max(bb1[2]-bb1[0], bb2[2]-bb2[0])
block_left = rx - w_block

draw.text((block_left + (w_block - (bb1[2]-bb1[0])) // 2, 46), t1, font=f_tag_main, fill=(240, 248, 255, 240))
draw.text((block_left + (w_block - (bb2[2]-bb2[0])) // 2, 70), t2, font=f_tag_main, fill=(240, 248, 255, 240))

line_y = 100
draw.line([(block_left + 12, line_y), (rx - 12, line_y)], fill=(255, 255, 255, 120), width=1)

val_y = line_y + 12
for val in ("AN TOÀN", "TRÁCH NHIỆM", "CHUYÊN NGHIỆP"):
    bb_v = draw.textbbox((0, 0), val, font=f_tag_sub)
    vw = bb_v[2] - bb_v[0]
    draw.text((block_left + (w_block - vw) // 2, val_y), val, font=f_tag_sub, fill=(215, 230, 255, 195))
    val_y += 22

# 3. Headline in upper-left (size 44, max_w < 460)
hx = 56
hy = 160
f_h_white = get_font(800, 44)
f_h_orange = get_font(900, 48)

draw.text((hx, hy), "KỶ LUẬT", font=f_h_white, fill=(255, 255, 255, 255))
bb1 = draw.textbbox((hx, hy), "KỶ LUẬT", font=f_h_white)

hy2 = bb1[3] + 8
draw.text((hx, hy2), "LÀ SỰ NGHIÊM TÚC", font=f_h_orange, fill=(255, 98, 0, 255))
bb2 = draw.textbbox((hx, hy2), "LÀ SỰ NGHIÊM TÚC", font=f_h_orange)

hy3 = bb2[3] + 8
draw.text((hx, hy3), "VỚI CHÍNH MÌNH", font=f_h_white, fill=(255, 255, 255, 255))
bb3 = draw.textbbox((hx, hy3), "VỚI CHÍNH MÌNH", font=f_h_white)

accent_y = bb3[3] + 16
draw.rounded_rectangle((hx, accent_y, hx + 75, accent_y + 4), radius=2, fill=(255, 98, 0, 255))

# 4. Quote block directly below headline accent (y ~ 380..580)
qy = accent_y + 24
f_quote_sym = get_font(900, 44)
draw.text((hx, qy - 12), "“", font=f_quote_sym, fill=(255, 98, 0, 255))

quote_p = [
    "Kỷ luật không chỉ giúp chúng ta",
    "làm đúng, mà còn nhắc mỗi người",
    "phải có trách nhiệm sửa chữa",
    "khi chưa làm tốt."
]
f_q_reg = get_font(400, 21)
f_q_bold = get_font(700, 22)

curr_qy = qy + 36
for idx, ql in enumerate(quote_p):
    if idx >= 2:
        draw.text((hx, curr_qy), ql, font=f_q_bold, fill=(255, 130, 30, 255))
    else:
        draw.text((hx, curr_qy), ql, font=f_q_reg, fill=(240, 246, 255, 230))
    curr_qy += 32

# Tagline mỏng
f_sub_cta = get_font(600, 15)
draw.text((hx, curr_qy + 18), "HỆ THỐNG ĐIỀU ĐỘ VÀ VẬN HÀNH 24/7", font=f_sub_cta, fill=(185, 215, 250, 175))

out_test = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evnhanoi_radar_24h\test_culture_v2.jpg")
canvas.convert("RGB").save(out_test, format="JPEG", quality=95)
print("SUCCESS:", out_test)
