import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "C:/Users/Admin/Desktop/Nova/tools")
from test_evnhanoi_page_mau_templates import get_font, create_evnhanoi_vector_logo

W, H = 1200, 1200
p = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evn_key_visual\viet_anh_gdrive_59\optimized\632A3020.jpg")
im = Image.open(p).convert("RGB")

# Crop 380: leaves plenty of space on the right, pushing person to right quadrant
crop = im.crop((380, 0, 380 + 1280, 1280)).resize((W, H), Image.Resampling.LANCZOS)
canvas = crop.convert("RGBA")

# Vignette strictly confined to upper-left quadrant (x: 0..580, y: 0..650)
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

# 1. Logo vector EVNHANOI
logo = create_evnhanoi_vector_logo(target_height=56)
canvas.paste(logo, (56, 46), logo)

# 2. Top-right badge: VĂN HÓA EVNHANOI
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
for val in ("AN TOÀN", "TRÁCH NHIỆM", "CHUYÊN NGHIỆP"):
    bb_v = draw.textbbox((0, 0), val, font=f_tag_sub)
    vw = bb_v[2] - bb_v[0]
    draw.text((block_left + (w_block - vw) // 2, val_y), val, font=f_tag_sub, fill=(215, 230, 255, 190))
    val_y += 20

# 3. Headline: chia dòng cân đối, kết thúc trước x=450
hx = 56
hy = 155
f_h_sub = get_font(800, 38)
f_h_main = get_font(900, 48)

draw.text((hx, hy), "KỶ LUẬT LÀ", font=f_h_sub, fill=(255, 255, 255, 255))
bb1 = draw.textbbox((hx, hy), "KỶ LUẬT LÀ", font=f_h_sub)

hy2 = bb1[3] + 8
draw.text((hx, hy2), "SỰ NGHIÊM TÚC", font=f_h_main, fill=(255, 98, 0, 255))
bb2 = draw.textbbox((hx, hy2), "SỰ NGHIÊM TÚC", font=f_h_main)

hy3 = bb2[3] + 8
draw.text((hx, hy3), "VỚI CHÍNH MÌNH", font=f_h_sub, fill=(255, 255, 255, 255))
bb3 = draw.textbbox((hx, hy3), "VỚI CHÍNH MÌNH", font=f_h_sub)

accent_y = bb3[3] + 16
draw.rounded_rectangle((hx, accent_y, hx + 70, accent_y + 4), radius=2, fill=(255, 98, 0, 255))

# 4. Quote block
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
        draw.text((hx, curr_qy), ql, font=f_q_bold, fill=(255, 135, 35, 255))
    else:
        draw.text((hx, curr_qy), ql, font=f_q_reg, fill=(240, 246, 255, 235))
    curr_qy += 32

# Tagline định danh
f_sub_cta = get_font(600, 14)
draw.text((hx, curr_qy + 18), "HỆ THỐNG ĐIỀU ĐỘ VÀ VẬN HÀNH 24/7", font=f_sub_cta, fill=(185, 215, 250, 175))

out_test = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evnhanoi_radar_24h\test_culture_v3.jpg")
canvas.convert("RGB").save(out_test, format="JPEG", quality=95)
print("SUCCESS V3:", out_test)
