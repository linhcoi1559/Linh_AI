import subprocess
from pathlib import Path

proj_dir = Path(r"D:\Javis trợ Lý\renders\news_tphcm_i_vo_dich")
aud_dir = proj_dir / "assets" / "audio"
sfx_dir = aud_dir / "sfx"
out_audio = proj_dir / "renders" / "master_audio.m4a"

# 1. Build master_audio.m4a (43.8s) with Hoang Nam voice (n_hanoi_male_nhabaohoangnam_news_vc),
# user's uploaded BGM (bgm.mp3), and 38 synchronized studio SFX layers.
# Voice offsets:
# seg1_hn: 0.35s (dur 8.568s -> ends 8.918s) | Scene 1: 0.00s - 9.20s
# seg2_hn: 9.40s (dur 11.208s -> ends 20.608s) | Scene 2: 9.20s - 20.85s
# seg3_hn: 21.05s (dur 10.920s -> ends 31.970s) | Scene 3: 20.85s - 32.25s
# seg4_hn: 32.45s (dur 10.056s -> ends 42.506s) | Scene 4: 32.25s - 43.80s

inputs = [
    "-i", str(aud_dir / "seg1_hn.mp3"),            # 0
    "-i", str(aud_dir / "seg2_hn.mp3"),            # 1
    "-i", str(aud_dir / "seg3_hn.mp3"),            # 2
    "-i", str(aud_dir / "seg4_hn.mp3"),            # 3
    "-i", str(aud_dir / "bgm.mp3"),                # 4: User's uploaded BGM
    "-i", str(sfx_dir / "whoosh_fast.wav"),        # 5
    "-i", str(sfx_dir / "whoosh_deep.wav"),        # 6
    "-i", str(sfx_dir / "whoosh_long.wav"),        # 7
    "-i", str(sfx_dir / "chime_victory.wav"),      # 8
    "-i", str(sfx_dir / "chime_silver.wav"),       # 9
    "-i", str(sfx_dir / "chime_grand.wav"),        # 10
    "-i", str(sfx_dir / "notif_1.wav"),            # 11
    "-i", str(sfx_dir / "notif_2.wav"),            # 12
    "-i", str(sfx_dir / "notif_3.wav"),            # 13
    "-i", str(sfx_dir / "confirm_1.wav"),          # 14
    "-i", str(sfx_dir / "confirm_2.wav"),          # 15
    "-i", str(sfx_dir / "glass_ping.wav"),         # 16
    "-i", str(sfx_dir / "card_slide.wav"),         # 17
    "-i", str(sfx_dir / "bong.wav"),               # 18
    "-i", str(sfx_dir / "impact.wav"),             # 19
    "-i", str(sfx_dir / "sparkle.wav"),            # 20
    "-i", str(sfx_dir / "pop.wav"),                # 21
    "-i", str(sfx_dir / "rise.wav"),               # 22
]

sfx_events = [
    # SCENE 1 (0.00s - 9.20s): Hook & Trophy Lift
    (5, 60, 0.85, "s1_open_whoosh"),
    (19, 80, 0.65, "s1_open_impact"),
    (17, 650, 0.75, "s1_photo_slide"),
    (8, 2800, 0.92, "s1_cup_chime"),          # "nâng cao chiếc cúp vô địch" (~2.8s)
    (20, 2850, 0.68, "s1_cup_sparkle"),
    (16, 5650, 0.78, "s1_tsb_ping"),          # "Cúp Thái Sơn Bắc năm 2026" (~5.65s)
    (22, 8700, 0.60, "s1_riser"),

    # SCENE 2 (9.20s - 20.85s): Unprecedented Record (8 consecutive, 15 total)
    (6, 9150, 0.95, "s2_trans_whoosh"),
    (17, 9350, 0.80, "s2_photo_slide"),
    (16, 12300, 0.80, "s2_milestone_ping"),   # "cột mốc vô tiền khoáng hậu" (12.30s)
    (14, 13700, 0.95, "s2_rec8_confirm"),     # "8 lần liên tiếp đăng quang" (13.70s)
    (19, 13720, 0.68, "s2_rec8_impact"),
    (15, 15300, 0.95, "s2_rec15_confirm"),    # "tổng cộng 15 lần" (15.30s)
    (8, 15350, 0.88, "s2_rec15_chime"),
    (9, 17250, 0.90, "s2_dom_chime"),         # "khẳng định vị thế thống trị tuyệt đối" (17.25s)
    (20, 17300, 0.70, "s2_dom_sparkle"),
    (22, 20350, 0.60, "s2_riser"),

    # SCENE 3 (20.85s - 32.25s): Rain Match TP.HCM I 1-2 Thái Nguyên T&T
    (7, 20800, 0.95, "s3_trans_whoosh"),
    (19, 21000, 0.75, "s3_match_impact"),
    (17, 21050, 0.80, "s3_match_slide"),
    (11, 23800, 0.92, "s3_goal1_notif"),      # Phút 9: Bích Thùy 0-1 (23.80s)
    (21, 23820, 0.75, "s3_goal1_pop"),
    (12, 26200, 0.92, "s3_goal2_notif"),      # Phút 28: Phan Thị Trang 1-1 (26.20s)
    (21, 26220, 0.75, "s3_goal2_pop"),
    (18, 28550, 0.95, "s3_goal3_bong"),       # Phút 80: Thu Thìn 1-2 (28.55s)
    (19, 28570, 0.68, "s3_goal3_impact"),
    (14, 30250, 0.90, "s3_final_confirm"),    # "chiến thắng 2-1 cho Thái Nguyên" (30.25s)

    # SCENE 4 (32.25s - 43.80s): Round 13 Results & Grand Trophy Ceremony
    (5, 32200, 0.95, "s4_trans_whoosh"),
    (17, 32400, 0.80, "s4_photo_slide"),
    (12, 33900, 0.90, "s4_m1_notif"),         # Than KSVN 7-0 Hà Nội II (33.90s)
    (21, 33920, 0.75, "s4_m1_pop"),
    (13, 36650, 0.90, "s4_m2_notif"),         # PP Hà Nam 4-0 TP.HCM II (36.65s)
    (21, 36670, 0.75, "s4_m2_pop"),
    (8, 38550, 0.92, "s4_ceremony_chime"),    # "khép lại ngày hội trao cúp rực rỡ" (38.55s)
    (10, 40500, 0.95, "s4_pride_grand_chime"),# "nhà vô địch TP.HCM I!" (40.50s)
    (20, 40600, 0.75, "s4_pride_sparkle"),
]

filters = [
    "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.35,adelay=350|350[v1]",
    "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.35,adelay=9400|9400[v2]",
    "[2:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.35,adelay=21050|21050[v3]",
    "[3:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.35,adelay=32450|32450[v4]",
    "[4:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:43.8,volume=0.38,afade=t=in:st=0:d=0.6,afade=t=out:st=41.6:d=2.2[bgm]",
]

mix_tags = ["[v1]", "[v2]", "[v3]", "[v4]", "[bgm]"]
for idx, (inp_i, delay_ms, vol, label) in enumerate(sfx_events):
    tag = f"[sfx{idx}]"
    filters.append(
        f"[{inp_i}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={round(vol * 0.48, 3)},adelay={delay_ms}|{delay_ms}{tag}"
    )
    mix_tags.append(tag)

total_inputs = len(mix_tags)
filters.append(
    f"{''.join(mix_tags)}amix=inputs={total_inputs}:duration=longest:normalize=0,alimiter=limit=0.96[aout]"
)

cmd = [
    "ffmpeg", "-y",
    *inputs,
    "-filter_complex", ";".join(filters),
    "-map", "[aout]",
    "-t", "43.8",
    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
    str(out_audio)
]

subprocess.run(cmd, check=True)
print("Master audio created:", out_audio, out_audio.stat().st_size, "bytes")

# 2. Build Karaoke Word-by-Word Timeline synced to Hoang Nam voice (seg1_hn..seg4_hn)
islands_spec = [
    # SEG 1 HN (offset 0.35s)
    (0.35 + 0.12, 0.35 + 1.36, [
        [("CLB", 2.5, True), ("TP.HCM", 4.0, True), ("I", 1.2, True)]
    ]),
    (0.35 + 1.61, 0.35 + 3.54, [
        [("vừa", 1, False), ("chính", 1, False), ("thức", 1, False), ("nâng", 1, True), ("cao", 1, True), ("chiếc", 1, False), ("cúp", 1.2, True), ("vô", 1, True), ("địch", 1.2, True)]
    ]),
    (0.35 + 3.74, 0.35 + 5.14, [
        [("Giải", 1, False), ("bóng", 1, True), ("đá", 1, True), ("nữ", 1, True), ("Vô", 1, True), ("địch", 1, True), ("Quốc", 1, True), ("gia,", 1.2, True)]
    ]),
    (0.35 + 5.30, 0.35 + 6.97, [
        [("Cúp", 1, True), ("Thái", 1, True), ("Sơn", 1, True), ("Bắc", 1.2, True), ("năm", 1, False), ("2026", 5.5, True)]
    ]),
    (0.35 + 7.07, 0.35 + 8.27, [
        [("trên", 1, False), ("sân", 1, False), ("Ngãi", 1, True), ("Giao", 1.2, True), ("chiều", 1, False), ("18/10.", 4.2, True)]
    ]),

    # SEG 2 HN (offset 9.40s)
    (9.40 + 0.13, 9.40 + 0.91, [
        [("Chiến", 1, True), ("tích", 1, True), ("lịch", 1, True), ("sử", 1, True), ("này", 1, False)]
    ]),
    (9.40 + 1.17, 9.40 + 2.77, [
        [("giúp", 1, False), ("đại", 1, False), ("diện", 1, False), ("thành", 1, False), ("phố", 1, False), ("mang", 1, False), ("tên", 1, True), ("Bác", 1.2, True)]
    ]),
    (9.40 + 2.90, 9.40 + 3.96, [
        [("thiết", 1, False), ("lập", 1, False), ("cột", 1, False), ("mốc", 1, False), ("vô", 1, True), ("tiền", 1, True), ("khoáng", 1, True), ("hậu:", 1.2, True)]
    ]),
    (9.40 + 4.30, 9.40 + 5.67, [
        [("8", 1.3, True), ("lần", 1, True), ("liên", 1, True), ("tiếp", 1.2, True), ("đăng", 1, False), ("quang", 1, False), ("ngôi", 1, True), ("hậu", 1.2, True)]
    ]),
    (9.40 + 5.76, 9.40 + 7.67, [
        [("và", 1, False), ("tổng", 1, False), ("cộng", 1, False), ("15", 2.2, True), ("lần", 1, True)],
        [("bước", 1, False), ("lên", 1, False), ("đỉnh", 1, True), ("vinh", 1, True), ("quang,", 1.2, True)]
    ]),
    (9.40 + 7.83, 9.40 + 9.79, [
        [("khẳng", 1, False), ("định", 1, False), ("vị", 1, False), ("thế", 1, False), ("thống", 1, True), ("trị", 1, True), ("tuyệt", 1, True), ("đối", 1.2, True)]
    ]),
    (9.40 + 10.01, 9.40 + 10.89, [
        [("của", 1, False), ("bóng", 1, True), ("đá", 1, True), ("nữ", 1, True), ("TP.HCM.", 4.0, True)]
    ]),

    # SEG 3 HN (offset 21.05s)
    (21.05 + 0.13, 21.05 + 1.85, [
        [("Ở", 1, False), ("trận", 1, False), ("đấu", 1, False), ("vòng", 1, True), ("13", 2.2, True), ("dưới", 1, False), ("cơn", 1, False), ("mưa", 1, True), ("nặng", 1, False), ("hạt,", 1.2, False)]
    ]),
    (21.05 + 1.99, 21.05 + 3.42, [
        [("Thái", 1, True), ("Nguyên", 1, True), ("T&T", 3.0, True), ("mở", 1, False), ("tỷ", 1, False), ("số", 1, False), ("ở", 1, False), ("phút", 1, False), ("thứ", 1, False), ("9", 1.4, True)]
    ]),
    (21.05 + 3.51, 21.05 + 4.65, [
        [("nhờ", 1, False), ("công", 1, False), ("Bích", 1.2, True), ("Thùy.", 1.4, True)]
    ]),
    (21.05 + 5.10, 21.05 + 6.28, [
        [("Dù", 1, False), ("Phan", 1, True), ("Thị", 1, True), ("Trang", 1.2, True), ("gỡ", 1, False), ("hòa", 1, False), ("1-1", 2.2, True)]
    ]),
    (21.05 + 6.38, 21.05 + 7.34, [
        [("ở", 1, False), ("phút", 1, False), ("28,", 3.0, True)]
    ]),
    (21.05 + 7.49, 21.05 + 8.89, [
        [("pha", 1, False), ("đánh", 1, False), ("đầu", 1, False), ("của", 1, False), ("Thu", 1, True), ("Thìn", 1.2, True), ("phút", 1, False), ("80", 2.2, True)]
    ]),
    (21.05 + 9.16, 21.05 + 10.61, [
        [("đã", 1, False), ("ấn", 1, False), ("định", 1, False), ("chiến", 1, True), ("thắng", 1, True), ("2-1", 2.2, True), ("cho", 1, False), ("Thái", 1, True), ("Nguyên.", 1.2, True)]
    ]),

    # SEG 4 HN (offset 32.45s)
    (32.45 + 0.13, 32.45 + 0.81, [
        [("Tại", 1, False), ("các", 1, False), ("sân", 1, False), ("đấu", 1, False), ("khác,", 1.2, False)]
    ]),
    (32.45 + 0.94, 32.45 + 2.87, [
        [("Than", 1, True), ("KSVN", 4.0, True), ("thắng", 1, False), ("đậm", 1, False), ("Hà", 1, True), ("Nội", 1, True), ("II", 1, True), ("7-0,", 2.2, True)]
    ]),
    (32.45 + 3.26, 32.45 + 5.79, [
        [("còn", 1, False), ("Phong", 1, True), ("Phú", 1, True), ("Hà", 1, True), ("Nam", 1.2, True)],
        [("vượt", 1, False), ("qua", 1, False), ("TP.HCM", 4.0, True), ("II", 1, True), ("4-0,", 2.2, True)]
    ]),
    (32.45 + 6.06, 32.45 + 7.42, [
        [("khép", 1, False), ("lại", 1, False), ("ngày", 1, False), ("hội", 1, False), ("trao", 1, True), ("cúp", 1, True), ("rực", 1, True), ("rỡ", 1.2, True)]
    ]),
    (32.45 + 7.69, 32.45 + 9.76, [
        [("và", 1, False), ("đầy", 1, False), ("tự", 1, True), ("hào", 1, True), ("của", 1, False), ("nhà", 1, True), ("vô", 1, True), ("địch", 1, True), ("TP.HCM", 4.0, True), ("I!", 1.3, True)]
    ]),
]

karaoke_chunks = []
for istart, iend, groups in islands_spec:
    idur = iend - istart
    total_w = sum(sum(w[1] for w in g) for g in groups)
    cur_t = istart
    for g in groups:
        gw = sum(w[1] for w in g)
        gdur = idur * (gw / total_w)
        w_list = []
        wc = cur_t
        for w_text, w_weight, is_kw in g:
            wdur = gdur * (w_weight / gw)
            w_list.append({
                "text": w_text,
                "start": round(wc, 3),
                "end": round(wc + wdur, 3),
                "kw": is_kw
            })
            wc += wdur
        karaoke_chunks.append({
            "start": round(cur_t, 3),
            "end": round(wc, 3),
            "words": w_list
        })
        cur_t = wc

karaoke_html_lines = []
karaoke_gsap_lines = []

for c_idx, chunk in enumerate(karaoke_chunks):
    cid = f"k-chunk-{c_idx}"
    spans = []
    for w_idx, w in enumerate(chunk["words"]):
        wid = f"kw-{c_idx}-{w_idx}"
        cls = "k-word kw-accent" if w["kw"] else "k-word"
        spans.append(f'<span class="{cls}" id="{wid}">{w["text"]}</span>')
    karaoke_html_lines.append(f'    <div class="karaoke-line" id="{cid}">{" ".join(spans)}</div>')

    c_start = max(0.0, round(chunk["start"] - 0.04, 3))
    c_end = round(chunk["end"] + 0.08, 3)
    if c_idx + 1 < len(karaoke_chunks):
        next_start = max(0.0, round(karaoke_chunks[c_idx + 1]["start"] - 0.04, 3))
        if c_end > next_start:
            c_end = next_start

    karaoke_gsap_lines.append(f"tl.set('#{cid}', {{ visibility: 'visible', opacity: 1 }}, {c_start});")
    for w_idx, w in enumerate(chunk["words"]):
        wid = f"#kw-{c_idx}-{w_idx}"
        ws = w["start"]
        we = w["end"]
        dur_in = round(min(0.10, (we - ws) * 0.45), 3)
        after_color = "#FBBF24" if w["kw"] else "#FFFFFF"
        karaoke_gsap_lines.append(
            f"tl.to('{wid}', {{ color: '#060D1A', backgroundColor: '#FBBF24', scale: 1.14, y: -4, boxShadow: '0 0 24px rgba(251,191,36,0.85)', duration: {dur_in}, ease: 'back.out(2)' }}, {ws});"
        )
        karaoke_gsap_lines.append(
            f"tl.to('{wid}', {{ color: '{after_color}', backgroundColor: 'rgba(251,191,36,0)', scale: 1.0, y: 0, boxShadow: '0 0 0px rgba(0,0,0,0)', duration: 0.08 }}, {we});"
        )
    karaoke_gsap_lines.append(f"tl.set('#{cid}', {{ visibility: 'hidden', opacity: 0 }}, {c_end});")

karaoke_html_block = "\n".join(karaoke_html_lines)
karaoke_gsap_block = "\n".join(karaoke_gsap_lines)

html_content = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>CLB TP.HCM I Vô Địch · Lập Kỷ Lục Bóng Đá Việt Nam</title>
<style>
@font-face {{
  font-family: 'Be Vietnam Pro';
  font-style: normal;
  font-weight: 400;
  font-display: block;
  src: url('assets/fonts/be-vietnam-pro-400.ttf') format('truetype');
}}
@font-face {{
  font-family: 'Be Vietnam Pro';
  font-style: normal;
  font-weight: 600;
  font-display: block;
  src: url('assets/fonts/be-vietnam-pro-600.ttf') format('truetype');
}}
@font-face {{
  font-family: 'Be Vietnam Pro';
  font-style: normal;
  font-weight: 700;
  font-display: block;
  src: url('assets/fonts/be-vietnam-pro-700.ttf') format('truetype');
}}
@font-face {{
  font-family: 'Be Vietnam Pro';
  font-style: normal;
  font-weight: 800;
  font-display: block;
  src: url('assets/fonts/be-vietnam-pro-800.ttf') format('truetype');
}}
@font-face {{
  font-family: 'Be Vietnam Pro';
  font-style: normal;
  font-weight: 900;
  font-display: block;
  src: url('assets/fonts/be-vietnam-pro-900.ttf') format('truetype');
}}

:root {{
  --bg-deep: #060D1A;
  --ink: #FFFFFF;
  --gold: #F59E0B;
  --gold-bright: #FBBF24;
  --crimson: #EF4444;
  --emerald: #10B981;
  --cyan: #38BDF8;
}}

* {{ box-sizing: border-box; }}
html, body {{
  margin: 0;
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  background: var(--bg-deep);
  color: var(--ink);
  font-family: 'Be Vietnam Pro', sans-serif;
  -webkit-font-smoothing: antialiased;
}}

#composition {{
  position: relative;
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  background: radial-gradient(circle at 50% 35%, #2A1228 0%, #0B1328 65%, #040914 100%);
}}

/* ANIMATED BACKGROUND LAYERS */
.grid-bg {{
  position: absolute;
  inset: -180px;
  background-image:
    linear-gradient(rgba(251, 191, 36, 0.07) 1.5px, transparent 1.5px),
    linear-gradient(90deg, rgba(251, 191, 36, 0.07) 1.5px, transparent 1.5px);
  background-size: 68px 68px;
  transform: rotate(-3deg) scale(1.06);
  pointer-events: none;
}}

.glow-orb {{
  position: absolute;
  width: 780px;
  height: 780px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(245, 158, 11, 0.20) 0%, transparent 68%);
  top: 300px;
  left: 150px;
  pointer-events: none;
}}

.glow-orb-2 {{
  position: absolute;
  width: 720px;
  height: 720px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(239, 68, 68, 0.17) 0%, transparent 68%);
  top: 760px;
  left: 200px;
  pointer-events: none;
}}

.glow-orb-3 {{
  position: absolute;
  width: 640px;
  height: 640px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(56, 189, 248, 0.14) 0%, transparent 68%);
  top: 160px;
  left: 220px;
  pointer-events: none;
}}

.bg-particles {{
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 5;
}}

.bg-spark {{
  position: absolute;
  border-radius: 50%;
  background: radial-gradient(circle, #FBBF24 0%, rgba(251, 191, 36, 0) 72%);
  opacity: 0.45;
}}

.bg-spark.crimson {{
  background: radial-gradient(circle, #EF4444 0%, rgba(239, 68, 68, 0) 72%);
}}

.progress-bar-container {{
  position: absolute;
  top: 0;
  left: 0;
  width: 1080px;
  height: 10px;
  background: rgba(255, 255, 255, 0.12);
  z-index: 120;
}}

.progress-bar {{
  height: 100%;
  width: 0%;
  background: linear-gradient(90deg, #EF4444, #F59E0B, #10B981);
  box-shadow: 0 0 16px rgba(245, 158, 11, 0.8);
}}

/* VERTICAL SAFE ZONE FOR MAIN VISUALS (CENTERED HORIZONTALLY & VERTICALLY) */
.scene {{
  position: absolute;
  top: 150px;
  bottom: 450px;
  left: 72px;
  right: 72px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
  visibility: hidden;
  opacity: 0;
  z-index: 30;
}}

#scene-1 {{
  visibility: visible;
  opacity: 1;
}}

.eyebrow {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 23px;
  font-weight: 800;
  color: var(--gold-bright);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 18px;
}}

.eyebrow-pill {{
  background: rgba(245, 158, 11, 0.18);
  border: 1.5px solid rgba(251, 191, 36, 0.65);
  padding: 10px 26px;
  border-radius: 999px;
  box-shadow: 0 0 24px rgba(245, 158, 11, 0.25);
}}

.headline {{
  font-size: 54px;
  line-height: 1.22;
  font-weight: 800;
  letter-spacing: 0.01em;
  margin: 0 0 24px 0;
  text-transform: uppercase;
  color: #FFFFFF;
  text-align: center;
  width: 100%;
}}

.headline .accent-gold {{ color: var(--gold-bright); }}
.headline .accent-green {{ color: #34D399; }}
.headline .accent-red {{ color: #F87171; }}

/* REAL IMAGE FRAME */
.news-photo-frame {{
  position: relative;
  width: 100%;
  height: 510px;
  border-radius: 32px;
  overflow: hidden;
  border: 3px solid rgba(251, 191, 36, 0.7);
  box-shadow: 0 25px 60px rgba(0, 0, 0, 0.65);
  margin-bottom: 24px;
  background: #000;
}}

.news-photo-frame img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transform-origin: center center;
}}

.photo-badge {{
  position: absolute;
  top: 18px;
  left: 50%;
  transform: translateX(-50%);
  background: rgba(6, 13, 26, 0.9);
  border: 1.5px solid rgba(251, 191, 36, 0.5);
  color: #F8FAFC;
  font-size: 19px;
  font-weight: 700;
  padding: 9px 22px;
  border-radius: 999px;
  white-space: nowrap;
}}

.photo-caption-strip {{
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 36px 26px 18px;
  background: linear-gradient(to top, rgba(4, 9, 20, 0.95) 0%, rgba(4, 9, 20, 0.65) 65%, transparent 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}

.photo-caption-strip .name {{
  font-size: 28px;
  font-weight: 800;
  color: #FFFFFF;
  letter-spacing: 0.01em;
}}

.photo-caption-strip .sub {{
  font-size: 21px;
  font-weight: 600;
  color: #FBBF24;
  margin-top: 2px;
}}

/* HERO INFO CARD SCENE 1 */
.medal-card {{
  width: 100%;
  background: linear-gradient(135deg, rgba(42, 18, 38, 0.94), rgba(20, 36, 72, 0.92));
  border: 2px solid rgba(251, 191, 36, 0.65);
  border-radius: 28px;
  padding: 26px 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 24px;
  text-align: left;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45);
}}

.medal-icon {{
  width: 96px;
  height: 96px;
  border-radius: 24px;
  background: linear-gradient(135deg, #FDE68A, #F59E0B);
  display: grid;
  place-items: center;
  font-size: 54px;
  flex-shrink: 0;
  box-shadow: 0 0 32px rgba(245, 158, 11, 0.65);
  transform-origin: center center;
}}

.medal-info h3 {{
  margin: 0 0 6px 0;
  font-size: 31px;
  font-weight: 800;
  color: #FBBF24;
  letter-spacing: 0.01em;
}}

.medal-info p {{
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  color: #F1F5F9;
  line-height: 1.35;
}}

/* SCENE 2: RECORD STATS & DOMINANCE */
.scale-grid {{
  width: 100%;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 20px;
}}

.stat-box {{
  background: rgba(15, 28, 54, 0.92);
  border: 2px solid rgba(251, 191, 36, 0.5);
  border-radius: 26px;
  padding: 24px 20px;
  text-align: center;
  transform-origin: center center;
}}

.stat-num {{
  font-size: 58px;
  font-weight: 900;
  color: #FBBF24;
  line-height: 1.08;
  margin-bottom: 8px;
  transform-origin: center center;
}}

.stat-label {{
  font-size: 23px;
  font-weight: 700;
  color: #E2E8F0;
}}

.dominance-banner {{
  width: 100%;
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.24), rgba(245, 158, 11, 0.24));
  border: 2.5px solid #FBBF24;
  border-radius: 24px;
  padding: 22px 28px;
  text-align: center;
  font-size: 28px;
  font-weight: 800;
  color: #FFFFFF;
  line-height: 1.35;
  box-shadow: 0 0 40px rgba(245, 158, 11, 0.3);
}}

/* SCENE 3: RAIN MATCH TIMELINE */
.scoreboard-card {{
  width: 100%;
  display: grid;
  grid-template-columns: 1fr 180px 1fr;
  align-items: center;
  gap: 14px;
  background: rgba(12, 26, 48, 0.94);
  border: 2px solid rgba(251, 191, 36, 0.55);
  border-radius: 26px;
  padding: 20px 24px;
  margin-bottom: 18px;
}}

.team-col {{
  text-align: center;
}}

.team-name {{
  font-size: 28px;
  font-weight: 900;
  color: #FFFFFF;
  margin-bottom: 4px;
}}

.team-tag {{
  font-size: 20px;
  font-weight: 700;
  color: #FBBF24;
}}

.score-center {{
  background: #0F172A;
  border: 2.5px solid #F59E0B;
  border-radius: 18px;
  padding: 10px 18px;
  font-size: 40px;
  font-weight: 900;
  color: #FBBF24;
  text-align: center;
  box-shadow: 0 0 28px rgba(245, 158, 11, 0.45);
  transform-origin: center center;
}}

.match-list {{
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 13px;
}}

.match-row {{
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(15, 28, 50, 0.86);
  border: 2px solid rgba(255, 255, 255, 0.16);
  border-radius: 20px;
  padding: 16px 24px;
  transform-origin: center center;
}}

.match-round {{
  font-size: 22px;
  font-weight: 900;
  color: #FBBF24;
  width: 130px;
  text-align: left;
}}

.match-players {{
  flex: 1;
  font-size: 26px;
  font-weight: 700;
  color: #FFFFFF;
  text-align: center;
}}

.match-players span {{
  color: #38BDF8;
  font-weight: 800;
}}

.match-players span.tphcm {{
  color: #F87171;
}}

.match-score {{
  background: rgba(16, 185, 129, 0.22);
  border: 2px solid #10B981;
  color: #34D399;
  font-size: 26px;
  font-weight: 800;
  padding: 6px 20px;
  border-radius: 14px;
  min-width: 120px;
  text-align: center;
  transform-origin: center center;
}}

/* SCENE 4: ROUND 13 & CEREMONY */
.kata-card {{
  width: 100%;
  background: linear-gradient(135deg, rgba(30, 41, 59, 0.94), rgba(15, 23, 42, 0.94));
  border: 2.5px solid #FBBF24;
  border-radius: 24px;
  padding: 22px 28px;
  text-align: center;
  margin-top: 18px;
  box-shadow: 0 0 38px rgba(251, 191, 36, 0.35);
}}

.kata-card h4 {{
  margin: 0 0 8px 0;
  font-size: 29px;
  font-weight: 800;
  color: #FBBF24;
}}

.kata-card p {{
  margin: 0;
  font-size: 24px;
  line-height: 1.38;
  color: #F1F5F9;
  font-weight: 600;
}}

/* KARAOKE SUBTITLE SAFE ZONE (caption_bottom = 290px) */
.karaoke-stage {{
  position: absolute;
  left: 64px;
  right: 64px;
  bottom: 290px;
  height: 145px;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 110;
  pointer-events: none;
}}

.karaoke-line {{
  position: absolute;
  width: 100%;
  background: rgba(5, 11, 24, 0.92);
  border: 2.5px solid rgba(251, 191, 36, 0.7);
  border-radius: 26px;
  padding: 22px 28px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 10px 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.8), 0 0 30px rgba(245, 158, 11, 0.22);
  visibility: hidden;
  opacity: 0;
}}

.k-word {{
  display: inline-block;
  font-size: 36px;
  font-weight: 800;
  line-height: 1.25;
  color: rgba(255, 255, 255, 0.45);
  padding: 3px 10px;
  border-radius: 12px;
  letter-spacing: 0.01em;
  transform-origin: center center;
}}
</style>
</head>
<body>
<div id="composition" data-composition-id="news-tphcm-i-vo-dich" data-start="0" data-duration="43.8" data-width="1080" data-height="1920" data-fps="30">
  <div class="grid-bg" id="bg-grid"></div>
  <div class="glow-orb" id="orb-1"></div>
  <div class="glow-orb-2" id="orb-2"></div>
  <div class="glow-orb-3" id="orb-3"></div>

  <!-- FLOATING AMBIENT LIGHT PARTICLES -->
  <div class="bg-particles">
    <div class="bg-spark" id="sp-1" style="width:22px;height:22px;left:110px;top:1550px;"></div>
    <div class="bg-spark crimson" id="sp-2" style="width:28px;height:28px;left:920px;top:1480px;"></div>
    <div class="bg-spark" id="sp-3" style="width:18px;height:18px;left:240px;top:1220px;"></div>
    <div class="bg-spark crimson" id="sp-4" style="width:24px;height:24px;left:840px;top:980px;"></div>
    <div class="bg-spark" id="sp-5" style="width:20px;height:20px;left:140px;top:680px;"></div>
    <div class="bg-spark crimson" id="sp-6" style="width:26px;height:26px;left:910px;top:520px;"></div>
    <div class="bg-spark" id="sp-7" style="width:16px;height:16px;left:520px;top:1620px;"></div>
    <div class="bg-spark crimson" id="sp-8" style="width:22px;height:22px;left:460px;top:360px;"></div>
  </div>

  <div class="progress-bar-container">
    <div class="progress-bar" id="pbar"></div>
  </div>

  <!-- SCENE 1: HOOK & TROPHY LIFT (0.0s - 9.20s) - FRAME 0 THUMBNAIL ANCHOR -->
  <section class="scene" id="scene-1">
    <div class="eyebrow" id="s1-eyebrow"><span class="eyebrow-pill">🏆 GIẢI BÓNG ĐÁ NỮ VĐQG · CÚP THÁI SƠN BẮC 2026</span></div>
    <h1 class="headline" id="s1-headline">CHÍNH THỨC: <span class="accent-gold">CLB TP.HCM I</span><br>ĐĂNG QUANG NGÔI VÔ ĐỊCH!</h1>

    <div class="news-photo-frame" id="s1-photo">
      <img src="assets/images/03-tphcm-hero.jpg" alt="CLB TP.HCM I nâng cúp vô địch quốc gia 2026">
      <div class="photo-badge" id="s1-badge">📍 SÂN NGÃI GIAO · CHIỀU 18/10/2026</div>
      <div class="photo-caption-strip">
        <div class="name">CLB TP.HCM I NÂNG CÚP VÀNG LỊCH SỬ</div>
        <div class="sub">Đăng quang sớm 2 vòng đấu · Thưởng 500 Triệu VNĐ</div>
      </div>
    </div>

    <div class="medal-card" id="s1-card">
      <div class="medal-icon" id="s1-medal-icon">🏆</div>
      <div class="medal-info">
        <h3>NHÀ VÔ ĐỊCH QUỐC GIA 2026</h3>
        <p>Thầy trò HLV Đoàn Thị Kim Chi chính thức rinh cúp vàng danh giá trong ngày hội bóng đá tại sân Ngãi Giao</p>
      </div>
    </div>
  </section>

  <!-- SCENE 2: UNPRECEDENTED RECORD (9.20s - 20.85s) -->
  <section class="scene" id="scene-2">
    <div class="eyebrow" id="s2-eyebrow"><span class="eyebrow-pill">👑 KỶ LỤC VÔ TIỀN KHOÁNG HẬU</span></div>
    <h2 class="headline" id="s2-headline">THỐNG TRỊ TUYỆT ĐỐI<br><span class="accent-gold">BÓNG ĐÁ NỮ VIỆT NAM</span></h2>

    <div class="news-photo-frame" style="height: 410px; margin-bottom: 22px;" id="s2-photo">
      <img id="s2-photo-img" src="assets/images/02-tphcm-ky-luc.jpg" alt="Lễ đăng quang rực rỡ pháo sáng của CLB TP.HCM I">
      <div class="photo-badge">🎆 LỄ ĐĂNG QUANG RỰC RỠ · V-WOMEN'S LEAGUE 2026</div>
    </div>

    <div class="scale-grid">
      <div class="stat-box" id="s2-stat1">
        <div class="stat-num" id="s2-num1">8 LẦN</div>
        <div class="stat-label">Vô địch liên tiếp (Kỷ lục)</div>
      </div>
      <div class="stat-box" id="s2-stat2">
        <div class="stat-num" id="s2-num2">15 LẦN</div>
        <div class="stat-label">Đăng quang trong lịch sử</div>
      </div>
    </div>

    <div class="dominance-banner" id="s2-dom">
      🔥 CỘT MỐC ĐỘC TÔN: Vị thế số 1 không thể lay chuyển của đại diện Thành phố mang tên Bác!
    </div>
  </section>

  <!-- SCENE 3: RAIN MATCH VS THÁI NGUYÊN T&T (20.85s - 32.25s) -->
  <section class="scene" id="scene-3">
    <div class="eyebrow" id="s3-eyebrow"><span class="eyebrow-pill">🌧️ TÂM ĐIỂM VÒNG 13 · SÂN NGÃI GIAO</span></div>
    <h2 class="headline" id="s3-headline">THỦY CHIẾN KỊCH TÍNH<br><span class="accent-gold">DƯỚI CƠN MƯA NẶNG HẠT</span></h2>

    <div class="news-photo-frame" style="height: 350px; margin-bottom: 18px;" id="s3-photo">
      <img id="s3-photo-img" src="assets/images/01-tphcm-nang-cup.jpg" alt="Trận đấu dưới mưa giữa TP.HCM I và Thái Nguyên T&T">
      <div class="photo-badge">⚽ VÒNG 13 GIẢI NỮ VĐQG 2026</div>
    </div>

    <div class="scoreboard-card" id="s3-board">
      <div class="team-col">
        <div class="team-name">TP.HCM I</div>
        <div class="team-tag">🏆 Tân Vương VĐQG</div>
      </div>
      <div class="score-center" id="s3-score">1 - 2</div>
      <div class="team-col">
        <div class="team-name">THÁI NGUYÊN T&amp;T</div>
        <div class="team-tag" style="color:#38BDF8;">⚡ Đua Á Quân</div>
      </div>
    </div>

    <div class="match-list">
      <div class="match-row" id="g-1">
        <div class="match-round">PHÚT 09'</div>
        <div class="match-players"><span>Bích Thùy</span> mở tỷ số cho Thái Nguyên T&amp;T</div>
        <div class="match-score" id="gs-1">0 - 1</div>
      </div>
      <div class="match-row" id="g-2">
        <div class="match-round">PHÚT 28'</div>
        <div class="match-players"><span class="tphcm">Phan Thị Trang</span> bứt tốc gỡ hòa tinh tế</div>
        <div class="match-score" id="gs-2">1 - 1</div>
      </div>
      <div class="match-row" id="g-3">
        <div class="match-round">PHÚT 80'</div>
        <div class="match-players"><span>Thu Thìn</span> đánh đầu ấn định từ quả tạt Bích Thùy</div>
        <div class="match-score" id="gs-3">1 - 2</div>
      </div>
    </div>
  </section>

  <!-- SCENE 4: FULL ROUND 13 RESULTS & GRAND FINALE (32.25s - 43.80s) -->
  <section class="scene" id="scene-4">
    <div class="eyebrow" id="s4-eyebrow"><span class="eyebrow-pill">⚽ TOÀN CẢNH VÒNG 13 &amp; LỄ TRAO CÚP</span></div>
    <h2 class="headline" id="s4-headline">MƯA BÀN THẮNG &amp;<br><span class="accent-gold">NGÀY HỘI TÂN VƯƠNG</span></h2>

    <div class="news-photo-frame" style="height: 350px; margin-bottom: 18px;" id="s4-photo">
      <img id="s4-photo-img" src="assets/images/04-tphcm-social.jpg" alt="CLB TP.HCM I nâng cúp vô địch">
      <div class="photo-badge">🏅 LĐBĐ VIỆT NAM (VFF) &amp; SỞ VH-TT TP.HCM TRAO CÚP</div>
    </div>

    <div class="match-list">
      <div class="match-row" id="r4-m1">
        <div class="match-round">SÂN CỬA ÔNG</div>
        <div class="match-players"><span style="color:#FBBF24;">Than KSVN</span> thắng hủy diệt Hà Nội II</div>
        <div class="match-score" id="r4-s1">7 - 0</div>
      </div>
      <div class="match-row" id="r4-m2">
        <div class="match-round">SÂN HÀ NAM</div>
        <div class="match-players"><span style="color:#34D399;">PP Hà Nam</span> thắng áp đảo TP.HCM II</div>
        <div class="match-score" id="r4-s2">4 - 0</div>
      </div>
    </div>

    <div class="kata-card" id="s4-finale">
      <h4>👑 TỰ HÀO NHÀ VÔ ĐỊCH TP.HCM I</h4>
      <p>Khép lại mùa giải Cúp Thái Sơn Bắc 2026 bùng nổ với kỷ lục <b>8 năm liên tiếp</b> thống trị đỉnh cao bóng đá nữ Việt Nam!</p>
    </div>
  </section>

  <!-- KARAOKE WORD-BY-WORD SAFE ZONE SUBTITLES -->
  <div class="karaoke-stage" id="k-stage">
{karaoke_html_block}
  </div>
</div>

<script src="assets/gsap.min.js"></script>
<script>
const tl = gsap.timeline({{ paused: true, defaults: {{ immediateRender: false }} }});

// Progress bar 0 -> 43.8s
tl.to('#pbar', {{ width: '100%', duration: 43.8, ease: 'none' }}, 0);

// Initial visibility
tl.set(['#scene-2', '#scene-3', '#scene-4'], {{ visibility: 'hidden', opacity: 0 }}, 0);

// ==========================================
// 1. CONTINUOUS BACKGROUND & PARTICLE MOTION (0.0s - 43.8s)
// ==========================================
tl.fromTo('#bg-grid',
  {{ x: 0, y: 0, rotation: -3, scale: 1.05 }},
  {{ x: -136, y: -136, rotation: 1.5, scale: 1.14, duration: 43.8, ease: 'none' }}, 0
);

tl.fromTo('#orb-1',
  {{ x: -90, y: -50, scale: 0.9, opacity: 0.75 }},
  {{ x: 130, y: 110, scale: 1.28, opacity: 1.0, duration: 5.4, yoyo: true, repeat: 7, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#orb-2',
  {{ x: 120, y: 80, scale: 1.22, opacity: 0.85 }},
  {{ x: -110, y: -90, scale: 0.88, opacity: 0.55, duration: 6.2, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#orb-3',
  {{ x: -60, y: 100, scale: 0.85 }},
  {{ x: 90, y: -70, scale: 1.25, duration: 4.3, yoyo: true, repeat: 9, ease: 'sine.inOut' }}, 0
);

const sparks = ['#sp-1', '#sp-2', '#sp-3', '#sp-4', '#sp-5', '#sp-6', '#sp-7', '#sp-8'];
sparks.forEach((sel, i) => {{
  const dx = (i % 2 === 0 ? 1 : -1) * (45 + i * 8);
  tl.fromTo(sel,
    {{ y: 0, x: 0, scale: 0.7, opacity: 0.25 }},
    {{ y: -260 - (i * 20), x: dx, scale: 1.45, opacity: 0.85, duration: 3.6 + (i * 0.35), yoyo: true, repeat: 11, ease: 'sine.inOut' }}, 0
  );
}});

tl.fromTo('#k-stage',
  {{ y: -3 }},
  {{ y: 4, duration: 1.5, yoyo: true, repeat: 28, ease: 'sine.inOut' }}, 0
);

// ==========================================
// 2. KARAOKE WORD-BY-WORD TIMELINE (HOANG NAM VOICE)
// ==========================================
{karaoke_gsap_block}

// ==========================================
// 3. SCENE 1 (0.0s - 9.20s) - HOOK & TROPHY LIFT
// ==========================================
tl.fromTo('#s1-photo img',
  {{ scale: 1.0, x: -10, y: -6 }},
  {{ scale: 1.14, x: 12, y: 8, duration: 9.0, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#s1-photo',
  {{ y: -5, rotation: -0.35 }},
  {{ y: 6, rotation: 0.35, duration: 1.8, yoyo: true, repeat: 4, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#s1-eyebrow',
  {{ y: -3, scale: 0.98 }},
  {{ y: 3, scale: 1.03, duration: 1.4, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#s1-headline',
  {{ scale: 0.99, y: -2 }},
  {{ scale: 1.02, y: 3, duration: 1.6, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#s1-medal-icon',
  {{ rotation: -7, scale: 0.96 }},
  {{ rotation: 7, scale: 1.08, duration: 1.1, yoyo: true, repeat: 7, ease: 'sine.inOut' }}, 0
);
tl.fromTo('#s1-card',
  {{ y: 5 }},
  {{ y: -6, duration: 1.5, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 0
);

// 2.80s: "nâng cao chiếc cúp vô địch"
tl.to('#s1-card',
  {{ scale: 1.045, borderColor: '#FBBF24', boxShadow: '0 0 55px rgba(251, 191, 36, 0.8)', duration: 0.45, ease: 'back.out(2)' }}, 2.80
);
tl.to('#s1-card', {{ scale: 1.0, duration: 0.4 }}, 3.50);
tl.to('#scene-1', {{ y: -60, opacity: 0, duration: 0.35, ease: 'power2.in' }}, 8.85);

// ==========================================
// 4. SCENE 2 (9.20s - 20.85s) - KỶ LỤC 8 LẦN LIÊN TIẾP & 15 LẦN VÔ ĐỊCH
// ==========================================
tl.set('#scene-2', {{ visibility: 'visible', opacity: 1 }}, 9.20);
tl.fromTo('#s2-photo', {{ y: 20, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.4 }}, 9.25);
tl.set(['#s2-stat1', '#s2-stat2', '#s2-dom'], {{ opacity: 0.42, scale: 0.95 }}, 9.25);

tl.fromTo('#s2-eyebrow', {{ y: -3, scale: 0.98 }}, {{ y: 3, scale: 1.03, duration: 1.4, yoyo: true, repeat: 7, ease: 'sine.inOut' }}, 9.25);
tl.fromTo('#s2-headline', {{ scale: 0.99, y: -2 }}, {{ scale: 1.02, y: 3, duration: 1.6, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 9.25);
tl.fromTo('#s2-photo-img', {{ scale: 1.0, x: -10, y: 0 }}, {{ scale: 1.14, x: 10, y: -8, duration: 11.4, ease: 'sine.inOut' }}, 9.25);
tl.fromTo('#s2-photo', {{ y: -5, rotation: -0.3 }}, {{ y: 5, rotation: 0.3, duration: 1.8, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 9.65);
tl.fromTo('#s2-stat1', {{ y: -5 }}, {{ y: 5, duration: 1.5, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 9.35);
tl.fromTo('#s2-stat2', {{ y: 5 }}, {{ y: -5, duration: 1.5, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 9.35);
tl.fromTo('#s2-dom', {{ y: -4 }}, {{ y: 5, duration: 1.6, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 9.35);

// 13.70s: "8 lần liên tiếp đăng quang"
tl.to('#s2-stat1', {{ opacity: 1, scale: 1.06, borderColor: '#FBBF24', backgroundColor: 'rgba(245, 158, 11, 0.22)', boxShadow: '0 0 45px rgba(251, 191, 36, 0.75)', duration: 0.38, ease: 'back.out(2)' }}, 13.70);
tl.to('#s2-stat1', {{ scale: 1.0, duration: 0.3 }}, 14.40);
tl.fromTo('#s2-num1', {{ scale: 0.95 }}, {{ scale: 1.07, duration: 0.75, yoyo: true, repeat: 7, ease: 'sine.inOut' }}, 13.90);

// 15.30s: "tổng cộng 15 lần bước lên đỉnh vinh quang"
tl.to('#s2-stat2', {{ opacity: 1, scale: 1.06, borderColor: '#FBBF24', backgroundColor: 'rgba(245, 158, 11, 0.22)', boxShadow: '0 0 45px rgba(251, 191, 36, 0.75)', duration: 0.38, ease: 'back.out(2)' }}, 15.30);
tl.to('#s2-stat2', {{ scale: 1.0, duration: 0.3 }}, 16.00);
tl.fromTo('#s2-num2', {{ scale: 0.95 }}, {{ scale: 1.07, duration: 0.75, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 15.50);

// 17.25s: "khẳng định vị thế thống trị tuyệt đối"
tl.to('#s2-dom', {{ opacity: 1, scale: 1.04, borderColor: '#FBBF24', boxShadow: '0 0 50px rgba(251, 191, 36, 0.8)', duration: 0.4, ease: 'back.out(2)' }}, 17.25);
tl.to('#s2-dom', {{ scale: 1.01, duration: 0.6, yoyo: true, repeat: 4, ease: 'sine.inOut' }}, 17.75);

tl.to('#scene-2', {{ x: -70, opacity: 0, duration: 0.35, ease: 'power2.in' }}, 20.50);

// ==========================================
// 5. SCENE 3 (20.85s - 32.25s) - THỦY CHIẾN DƯỚI MƯA VÒNG 13
// ==========================================
tl.set('#scene-3', {{ visibility: 'visible', opacity: 1 }}, 20.85);
tl.fromTo('#s3-photo', {{ y: 20, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.4 }}, 20.90);
tl.fromTo('#s3-board', {{ scale: 0.94, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.4, ease: 'back.out(1.6)' }}, 21.00);
tl.set(['#g-1', '#g-2', '#g-3'], {{ opacity: 0.42, scale: 0.96 }}, 21.00);

tl.fromTo('#s3-eyebrow', {{ y: -3, scale: 0.98 }}, {{ y: 3, scale: 1.03, duration: 1.4, yoyo: true, repeat: 7, ease: 'sine.inOut' }}, 20.90);
tl.fromTo('#s3-headline', {{ scale: 0.99, y: -2 }}, {{ scale: 1.02, y: 3, duration: 1.6, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 20.90);
tl.fromTo('#s3-photo-img', {{ scale: 1.0, x: -10, y: 0 }}, {{ scale: 1.14, x: 12, y: -8, duration: 11.2, ease: 'sine.inOut' }}, 20.90);
tl.fromTo('#s3-photo', {{ y: -4, rotation: -0.3 }}, {{ y: 5, rotation: 0.3, duration: 1.7, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 21.30);
tl.fromTo('#s3-score', {{ scale: 0.95 }}, {{ scale: 1.08, duration: 0.85, yoyo: true, repeat: 12, ease: 'sine.inOut' }}, 21.10);

['#g-1', '#g-2', '#g-3'].forEach((id, idx) => {{
  tl.fromTo(id,
    {{ x: -5 }},
    {{ x: 5, duration: 1.4 + idx * 0.15, yoyo: true, repeat: 6, ease: 'sine.inOut' }},
    21.05 + idx * 0.2
  );
}});

function popGoal(id, scoreId, t, isGold) {{
  tl.to(id, {{
    opacity: 1,
    scale: 1.04,
    borderColor: isGold ? '#FBBF24' : '#38BDF8',
    backgroundColor: isGold ? 'rgba(245, 158, 11, 0.22)' : 'rgba(56, 189, 248, 0.18)',
    boxShadow: isGold ? '0 0 42px rgba(251, 191, 36, 0.7)' : '0 0 35px rgba(56, 189, 248, 0.55)',
    duration: 0.35,
    ease: 'back.out(2)'
  }}, t);
  tl.to(id, {{ scale: 1.0, duration: 0.3 }}, t + 0.65);
  tl.fromTo(scoreId, {{ scale: 0.9 }}, {{ scale: 1.14, duration: 0.45, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, t);
}}

popGoal('#g-1', '#gs-1', 23.80, false); // Phút 9: Bích Thùy 0-1
popGoal('#g-2', '#gs-2', 26.20, true);  // Phút 28: Phan Thị Trang 1-1
popGoal('#g-3', '#gs-3', 28.55, false); // Phút 80: Thu Thìn 1-2

tl.to('#scene-3', {{ y: -60, opacity: 0, duration: 0.35, ease: 'power2.in' }}, 31.90);

// ==========================================
// 6. SCENE 4 (32.25s - 43.80s) - TOÀN CẢNH VÒNG 13 & NGÀY HỘI TRAO CÚP
// ==========================================
tl.set('#scene-4', {{ visibility: 'visible', opacity: 1 }}, 32.25);
tl.fromTo('#s4-photo', {{ y: 20, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.4 }}, 32.30);
tl.set(['#r4-m1', '#r4-m2', '#s4-finale'], {{ opacity: 0.42, scale: 0.95 }}, 32.30);

tl.fromTo('#s4-eyebrow', {{ y: -3, scale: 0.98 }}, {{ y: 3, scale: 1.03, duration: 1.4, yoyo: true, repeat: 7, ease: 'sine.inOut' }}, 32.30);
tl.fromTo('#s4-headline', {{ scale: 0.99, y: -2 }}, {{ scale: 1.02, y: 3, duration: 1.6, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 32.30);
tl.fromTo('#s4-photo-img', {{ scale: 1.0, x: -10, y: 0 }}, {{ scale: 1.14, x: 10, y: -10, duration: 11.4, ease: 'sine.inOut' }}, 32.30);
tl.fromTo('#s4-photo', {{ y: -5, rotation: -0.3 }}, {{ y: 5, rotation: 0.3, duration: 1.8, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 32.70);
tl.fromTo('#r4-m1', {{ x: -5 }}, {{ x: 5, duration: 1.5, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 32.40);
tl.fromTo('#r4-m2', {{ x: 5 }}, {{ x: -5, duration: 1.5, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 32.40);
tl.fromTo('#s4-finale', {{ y: -4 }}, {{ y: 5, duration: 1.6, yoyo: true, repeat: 6, ease: 'sine.inOut' }}, 32.40);

// 33.90s: "Than KSVN thắng đậm Hà Nội II 7-0"
popGoal('#r4-m1', '#r4-s1', 33.90, true);

// 36.65s: "Phong Phú Hà Nam vượt qua TP.HCM II 4-0"
popGoal('#r4-m2', '#r4-s2', 36.65, false);

// 38.55s: "khép lại ngày hội trao cúp rực rỡ và đầy tự hào của nhà vô địch TP.HCM I!"
tl.to('#s4-finale', {{
  opacity: 1,
  scale: 1.045,
  borderColor: '#FBBF24',
  backgroundColor: 'rgba(245, 158, 11, 0.22)',
  boxShadow: '0 0 52px rgba(251, 191, 36, 0.8)',
  duration: 0.42,
  ease: 'back.out(2)'
}}, 38.55);
tl.to('#s4-finale', {{ scale: 1.015, duration: 0.8, yoyo: true, repeat: 5, ease: 'sine.inOut' }}, 39.10);

tl.to({{}}, {{ duration: 0.01 }}, 43.79);

window.__timelines = window.__timelines || {{}};
window.__timelines["news-tphcm-i-vo-dich"] = tl;
</script>
</body>
</html>
"""

(proj_dir / "index.html").write_text(html_content, encoding="utf-8")
print("Updated index.html written with", len(karaoke_chunks), "karaoke chunks!")
