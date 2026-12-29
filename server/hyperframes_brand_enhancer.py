# -*- coding: utf-8 -*-
"""
Nova - HyperFrames + GSAP + FFmpeg 8.1 Brand-Preserved Video Enhancer
Áp dụng cho toàn bộ hệ thống 4 Fanpage & 3 kênh YouTube Shorts:
1. Nova (`nova` - `nova_frame_reel_1080x1920.png`)
2. NOVA TV Việt Kiều & NOVA TV Công Nghệ - AI - Kinh Doanh (`nova_tv` - `nova_tv_frame_reel_1080x1920.png`)
3. Chuyện Của Mị (`chuyen_cua_mi` - `chuyen_cua_mi_frame_reel_1080x1920.png`)

Giữ nguyên tuyệt đối 100% bộ khung nhận diện thương hiệu gốc, bổ sung:
- GSAP Micro-Animation cho tiêu đề Hook trên khung + Chấm đỏ phát sóng trực tiếp + Tia sáng lướt nhẹ (Light Sweep)
- GSAP Dynamic Camera Zoom nhẹ (1.01x -> 1.07x) trong lòng khung video
- Phụ đề Karaoke 1 dòng (Auto-Captions) nằm gọn ở mép dưới lòng khung video (không chạm khung thương hiệu)
- Chuẩn hóa âm thanh Studio FFmpeg 8.1 (-14 LUFS + hiệu ứng whoosh mở đầu tinh tế)
"""

import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
STUDIO_DIR = ROOT_DIR / "tools" / "video-studio"

BRAND_CONFIGS: Dict[str, Dict] = {
    "nova": {
        "frame_path": DATA_DIR / "nova_frame_reel_1080x1920.png",
        "viewport_h": 1390,
        "badge_text": "BẢN TIN NOVA",
        "badge_bg": "rgba(11, 70, 38, 0.92)",
        "badge_dot": "#FF4444",
        "hook_align": "center",
        "hook_top": 1515,
        "hook_height": 140,
        "hook_font": "Montserrat",
        "hook_size_1": 48,
        "hook_size_2": 45,
        "line1_color": "rgb(11, 70, 38)",
        "line2_color": "rgb(24, 28, 36)",
        "caption_bg": "rgba(8, 28, 18, 0.86)",
        "caption_hl": "#FFD600",
        "shimmer_opacity": "0.52",
    },
    "nova_tv": {
        "frame_path": DATA_DIR / "nova_tv_frame_reel_1080x1920.png",
        "viewport_h": 1340,
        "badge_text": "BẢN TIN ĐẶC BIỆT NOVA TV",
        "badge_bg": "rgba(8, 48, 96, 0.92)",
        "badge_dot": "#FF4444",
        "hook_align": "left",
        "hook_top": 1468,
        "hook_height": 160,
        "hook_font": "Oswald",
        "hook_size_1": 58,
        "hook_size_2": 52,
        "line1_color": "rgb(248, 252, 249)",
        "line2_color": "rgb(248, 252, 249)",
        "caption_bg": "rgba(6, 26, 48, 0.86)",
        "caption_hl": "#00E676",
        "shimmer_opacity": "0.30",
    },
    "chuyen_cua_mi": {
        "frame_path": DATA_DIR / "chuyen_cua_mi_frame_reel_1080x1920.png",
        "viewport_h": 1382,
        "badge_text": "CHUYỆN CỦA MỊ",
        "badge_bg": "rgba(58, 38, 24, 0.90)",
        "badge_dot": "#FF758F",
        "hook_align": "center",
        "hook_top": 1545,
        "hook_height": 140,
        "hook_font": "Be Vietnam Pro",
        "hook_size_1": 44,
        "hook_size_2": 42,
        "line1_color": "rgb(46, 29, 18)",
        "line2_color": "rgb(46, 29, 18)",
        "caption_bg": "rgba(46, 29, 18, 0.86)",
        "caption_hl": "#FFE082",
        "shimmer_opacity": "0.45",
    },
}


def _clean_text(text: str) -> str:
    s = re.sub(r"[*`_~]+", "", text or "")
    s = re.sub(r"^CHECK VAR ĐƯỜNG PHỐ\s*\|\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*\|\s*Facebook$", "", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip()


def split_hook_balanced(text: str) -> Tuple[str, str]:
    clean = _clean_text(text).upper()
    if not clean:
        return "TIN NÓNG TRONG NGÀY", ""
    words = clean.split()
    if len(words) > 14:
        words = words[:14]
        clean = " ".join(words)
    if len(words) <= 5 and len(clean) <= 26:
        return clean, ""
    best_idx = len(words) // 2
    best_diff = 9999
    for i in range(2, len(words) - 1):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        diff = abs(len(l1) - len(l2))
        if diff < best_diff:
            best_diff = diff
            best_idx = i
    return " ".join(words[:best_idx]), " ".join(words[best_idx:])


def build_timed_captions(
    hook_text: str,
    commentary_text: str,
    duration_sec: float,
) -> List[Dict]:
    """Chia kịch bản bình luận/caption thành các cụm phụ đề 1 dòng (6-11 từ) khớp thời lượng video."""
    raw = (commentary_text or hook_text or "").strip()
    clean_lines: List[str] = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#") or "👉" in s or "Theo dõi " in s or "http://" in s or "https://" in s:
            continue
        s_clean = re.sub(
            r"[^\w\s,.;:!?%+-/()\"'àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]",
            " ",
            s,
        )
        s_clean = re.sub(r"\s+", " ", s_clean).strip(" ,.;:-")
        if len(s_clean) >= 10:
            clean_lines.append(s_clean)

    full_text = ". ".join(clean_lines[:3]) if clean_lines else _clean_text(hook_text)
    clauses = [c.strip(" ,.;:-") for c in re.split(r"[.!?;:]|,\s+", full_text) if len(c.strip()) >= 6]

    chunks: List[str] = []
    for cl in clauses:
        words = cl.split()
        if len(words) <= 10:
            chunks.append(cl)
        else:
            for i in range(0, len(words), 9):
                part = " ".join(words[i : i + 9])
                if len(part.split()) >= 3:
                    chunks.append(part)
        if len(chunks) >= 8:
            break

    if not chunks and hook_text:
        chunks = [_clean_text(hook_text)]

    usable_dur = min(max(duration_sec - 0.6, 3.0), 26.0)
    total_words = sum(max(len(c.split()), 3) for c in chunks) or 1
    cur_t = 0.20
    result: List[Dict] = []

    for idx, ch in enumerate(chunks):
        w_cnt = max(len(ch.split()), 3)
        seg_dur = max(1.6, min(4.2, usable_dur * (w_cnt / total_words)))
        if cur_t + seg_dur > duration_sec - 0.25:
            seg_dur = max(1.0, (duration_sec - 0.25) - cur_t)
        if seg_dur < 0.8:
            break

        words = ch.split()
        if len(words) >= 5:
            hl_start = min(2, len(words) // 3)
            hl_end = min(len(words), hl_start + 3)
            prefix = html.escape(" ".join(words[:hl_start]))
            hl = html.escape(" ".join(words[hl_start:hl_end]))
            suffix = html.escape(" ".join(words[hl_end:]))
            parts = []
            if prefix:
                parts.append(prefix)
            if hl:
                parts.append(f'<span class="hl">{hl}</span>')
            if suffix:
                parts.append(suffix)
            html_str = " ".join(parts)
        else:
            html_str = f'<span class="hl">{html.escape(ch)}</span>'

        result.append(
            {
                "id": f"cap-{idx + 1}",
                "html": html_str,
                "text": ch,
                "start": round(cur_t, 2),
                "end": round(cur_t + seg_dur, 2),
            }
        )
        cur_t += seg_dur + 0.06
        if cur_t >= duration_sec - 0.8:
            break

    return result


def _probe_video_info(video_path: Path) -> Tuple[int, int, float, bool]:
    try:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=width,height,codec_type",
            "-of",
            "json",
            str(video_path),
        ]
        out = json.loads(subprocess.check_output(cmd, timeout=15).decode("utf-8", errors="ignore"))
        dur = float(out.get("format", {}).get("duration", 0.0) or 0.0)
        w, h = 0, 0
        has_audio = False
        for st in out.get("streams", []):
            if st.get("codec_type") == "video" and w == 0:
                w = int(st.get("width", 0) or 0)
                h = int(st.get("height", 0) or 0)
            elif st.get("codec_type") == "audio":
                has_audio = True
        return w, h, dur, has_audio
    except Exception:
        return 0, 0, 0.0, False


def _master_audio_with_sfx(
    input_video_path: Path,
    out_mp3_path: Path,
    duration_sec: float,
    has_audio: bool,
) -> bool:
    """Chuẩn hóa âm thanh -14 LUFS kèm tiếng whoosh mở đầu (0.12s) và nhịp nhấn nhẹ (3.5s)."""
    try:
        if has_audio:
            cmd = [
                "ffmpeg",
                "-y",
                "-t",
                f"{duration_sec:.2f}",
                "-i",
                str(input_video_path),
                "-f",
                "lavfi",
                "-i",
                "anoisesrc=d=0.32:c=pink:r=44100:a=0.16,afade=t=in:ss=0:d=0.07,afade=t=out:st=0.10:d=0.22,lowpass=f=1600,highpass=f=220,adelay=120|120",
                "-f",
                "lavfi",
                "-i",
                "sine=f=72:d=0.38,afade=t=in:ss=0:d=0.03,afade=t=out:st=0.08:d=0.30,volume=0.18,adelay=3200|3200",
                "-filter_complex",
                "[0:a]aresample=44100,volume=1.06[main_a];[main_a][1:a][2:a]amix=inputs=3:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5:LRA=11[outa]",
                "-map",
                "[outa]",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(out_mp3_path),
            ]
        else:
            cmd = [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"anullsrc=r=44100:cl=stereo:d={duration_sec:.2f}",
                "-f",
                "lavfi",
                "-i",
                "anoisesrc=d=0.32:c=pink:r=44100:a=0.16,afade=t=in:ss=0:d=0.07,afade=t=out:st=0.10:d=0.22,lowpass=f=1600,highpass=f=220,adelay=120|120",
                "-filter_complex",
                "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=0[outa]",
                "-map",
                "[outa]",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(out_mp3_path),
            ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return res.returncode == 0 and out_mp3_path.exists()
    except Exception as e:
        print(f"[_master_audio_with_sfx] {e}", file=sys.stderr)
        return False


def _generate_hyperframes_html(
    cfg: Dict,
    hook_text: str,
    captions: List[Dict],
    duration_sec: float,
) -> str:
    line1, line2 = split_hook_balanced(hook_text)
    font_size = cfg["hook_size_2"] if line2 else cfg["hook_size_1"]
    longest = max(len(line1), len(line2))
    if longest > 24:
        font_size = max(34, int(font_size * (24.0 / longest)))

    align_css = (
        "align-items: flex-start; padding-left: 84px; padding-right: 140px;"
        if cfg["hook_align"] == "left"
        else "align-items: center; padding: 0 40px;"
    )
    text_align = "left" if cfg["hook_align"] == "left" else "center"
    text_shadow = (
        "text-shadow: 0 3px 12px rgba(0, 24, 16, 0.45);"
        if cfg["hook_align"] == "left"
        else ""
    )

    cap_divs = "\n        ".join(
        f'<div class="caption-pill" id="{c["id"]}">{c["html"]}</div>' for c in captions
    )
    cap_js_list = json.dumps(
        [{"id": f'#{c["id"]}', "start": c["start"], "end": c["end"]} for c in captions],
        ensure_ascii=False,
    )

    line2_html = (
        f'<div class="hook-line-wrap"><div class="hook-line" id="hook-line-2">{html.escape(line2)}</div></div>'
        if line2
        else ""
    )

    shimmer_times = [round(t, 2) for t in [0.65, 6.5, 12.5, 18.5, 24.5, 30.5, 36.5, 42.5] if t < duration_sec - 1.5]
    if not shimmer_times:
        shimmer_times = [0.5]

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <title>NOVA Brand-Preserved HyperFrames Reel</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@700;800&family=Montserrat:wght@700;800;900&family=Oswald:wght@700&display=swap" rel="stylesheet">
  <script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 1080px;
      height: 1920px;
      overflow: hidden;
      background: #000000;
      font-family: '{cfg["hook_font"]}', 'Montserrat', sans-serif;
      -webkit-font-smoothing: antialiased;
    }}
    #root {{
      position: relative;
      width: 1080px;
      height: 1920px;
      overflow: hidden;
      background: #000000;
    }}
    #viewport-wrap {{
      position: absolute;
      left: 0;
      top: 0;
      width: 1080px;
      height: {cfg["viewport_h"]}px;
      overflow: hidden;
      background: #000;
      z-index: 1;
    }}
    #inner-video {{
      position: absolute;
      left: 0;
      top: 0;
      width: 1080px;
      height: {cfg["viewport_h"]}px;
      object-fit: cover;
      transform-origin: 50% 52%;
      will-change: transform;
    }}
    #caption-dock {{
      position: absolute;
      left: 0;
      width: 1080px;
      bottom: 42px;
      display: flex;
      justify-content: center;
      align-items: center;
      z-index: 5;
      pointer-events: none;
    }}
    .caption-pill {{
      position: absolute;
      max-width: 960px;
      padding: 13px 28px;
      border-radius: 18px;
      background: {cfg["caption_bg"]};
      border: 1.5px solid rgba(255, 255, 255, 0.22);
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45);
      color: #FFFFFF;
      font-family: 'Montserrat', sans-serif;
      font-weight: 800;
      font-size: 28px;
      line-height: 1.28;
      text-align: center;
      letter-spacing: -0.2px;
      opacity: 0;
      transform: translateY(14px) scale(0.96);
      will-change: transform, opacity;
    }}
    .caption-pill .hl {{
      color: {cfg["caption_hl"]};
    }}
    #brand-frame-img {{
      position: absolute;
      left: 0;
      top: 0;
      width: 1080px;
      height: 1920px;
      z-index: 10;
      pointer-events: none;
    }}
    #footer-shimmer-mask {{
      position: absolute;
      left: 0;
      top: {cfg["viewport_h"]}px;
      width: 1080px;
      height: {1920 - cfg["viewport_h"]}px;
      overflow: hidden;
      z-index: 11;
      pointer-events: none;
    }}
    #footer-shimmer-bar {{
      position: absolute;
      top: -100px;
      left: -420px;
      width: 260px;
      height: 750px;
      background: linear-gradient(
        90deg,
        rgba(255, 255, 255, 0) 0%,
        rgba(255, 255, 255, {cfg["shimmer_opacity"]}) 50%,
        rgba(255, 255, 255, 0) 100%
      );
      transform: rotate(22deg);
      will-change: transform;
    }}
    #top-news-badge {{
      position: absolute;
      left: 48px;
      top: 54px;
      height: 46px;
      padding: 0 24px 0 44px;
      border-radius: 23px;
      background: {cfg["badge_bg"]};
      display: flex;
      align-items: center;
      z-index: 15;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
      will-change: transform, opacity;
    }}
    #badge-red-dot {{
      position: absolute;
      left: 16px;
      top: 15px;
      width: 16px;
      height: 16px;
      border-radius: 50%;
      background: {cfg["badge_dot"]};
      box-shadow: 0 0 10px {cfg["badge_dot"]};
      will-change: transform, opacity;
    }}
    #badge-text {{
      color: #FFFFFF;
      font-family: 'Montserrat', sans-serif;
      font-weight: 800;
      font-size: 22px;
      letter-spacing: 0.2px;
      line-height: 1;
      white-space: nowrap;
    }}
    #hook-container {{
      position: absolute;
      left: 0;
      top: {cfg["hook_top"]}px;
      width: 1080px;
      height: {cfg["hook_height"]}px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      {align_css}
      z-index: 15;
      pointer-events: none;
    }}
    .hook-line-wrap {{
      overflow: hidden;
      padding: 2px 8px;
    }}
    .hook-line {{
      font-family: '{cfg["hook_font"]}', 'Montserrat', sans-serif;
      font-weight: 800;
      font-size: {font_size}px;
      line-height: 1.22;
      text-transform: uppercase;
      text-align: {text_align};
      letter-spacing: -0.2px;
      white-space: nowrap;
      {text_shadow}
      will-change: transform, opacity;
    }}
    #hook-line-1 {{
      color: {cfg["line1_color"]};
      margin-bottom: 6px;
    }}
    #hook-line-2 {{
      color: {cfg["line2_color"]};
    }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{duration_sec:.2f}" data-width="1080" data-height="1920" data-fps="30">
    <div id="viewport-wrap">
      <video id="inner-video" class="clip" src="assets/viewport.mp4" data-start="0" data-duration="{duration_sec:.2f}" muted playsinline></video>
      <div id="caption-dock">
        {cap_divs}
      </div>
    </div>
    <img id="brand-frame-img" src="assets/brand_frame.png" alt="Brand Frame" />
    <div id="footer-shimmer-mask">
      <div id="footer-shimmer-bar"></div>
    </div>
    <div id="top-news-badge">
      <div id="badge-red-dot"></div>
      <div id="badge-text">{html.escape(cfg["badge_text"])}</div>
    </div>
    <div id="hook-container">
      <div class="hook-line-wrap">
        <div class="hook-line" id="hook-line-1">{html.escape(line1)}</div>
      </div>
      {line2_html}
    </div>
    <audio id="master-audio" class="clip" src="assets/master_audio.mp3" data-start="0" data-duration="{duration_sec:.2f}"></audio>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    const dur = {duration_sec:.2f};

    for (let t = 0.2; t < dur - 1.0; t += 1.2) {{
      tl.to("#badge-red-dot", {{ scale: 1.28, opacity: 0.65, duration: 0.6, ease: "sine.inOut" }}, t);
      tl.to("#badge-red-dot", {{ scale: 1.0, opacity: 1.0, duration: 0.6, ease: "sine.inOut" }}, t + 0.6);
    }}

    tl.fromTo("#hook-line-1",
      {{ y: 40, opacity: 0 }},
      {{ y: 0, opacity: 1, duration: 0.45, ease: "back.out(1.4)" }},
      0.06
    );
    if (document.querySelector("#hook-line-2")) {{
      tl.fromTo("#hook-line-2",
        {{ y: 40, opacity: 0 }},
        {{ y: 0, opacity: 1, duration: 0.48, ease: "back.out(1.4)" }},
        0.20
      );
    }}

    const shimmerTimes = {json.dumps(shimmer_times)};
    shimmerTimes.forEach((startT, idx) => {{
      tl.fromTo("#footer-shimmer-bar",
        {{ x: 0 }},
        {{ x: 1650, duration: 1.35, ease: "power2.inOut", immediateRender: idx === 0 }},
        startT
      );
    }});

    const midT = Math.min(Math.max(dur * 0.35, 3.0), 10.0);
    tl.fromTo("#inner-video",
      {{ scale: 1.01 }},
      {{ scale: 1.068, duration: midT, ease: "sine.inOut" }},
      0.0
    );
    if (dur > midT + 1.0) {{
      tl.to("#inner-video",
        {{ scale: 1.02, duration: dur - midT, ease: "sine.inOut" }},
        midT
      );
    }}

    const captions = {cap_js_list};
    captions.forEach((c) => {{
      tl.fromTo(c.id,
        {{ opacity: 0, y: 14, scale: 0.95 }},
        {{ opacity: 1, y: 0, scale: 1.0, duration: 0.22, ease: "power2.out" }},
        c.start
      );
      tl.to(c.id,
        {{ opacity: 0, y: -8, scale: 0.97, duration: 0.18, ease: "power2.in" }},
        Math.max(c.start + 0.25, c.end - 0.18)
      );
    }});

    window.__timelines = window.__timelines || {{}};
    window.__timelines["main"] = tl;
  </script>
</body>
</html>
"""


def enhance_brand_reel_video(
    video_path: Path,
    brand: str = "nova",
    hook_text: str = "",
    commentary_text: str = "",
    max_hyperframes_duration: float = 55.0,
) -> bool:
    """
    Nâng cấp hậu kỳ video Reels/Shorts (1080x1920) đã qua bước làm sạch bằng HyperFrames + GSAP + FFmpeg 8.1
    mà giữ nguyên 100% khung nhận diện thương hiệu gốc của kênh (`nova`, `nova_tv`, `chuyen_cua_mi`).
    """
    if os.getenv("DISABLE_HYPERFRAMES_ENHANCER", "0") == "1":
        return False
    cfg = BRAND_CONFIGS.get(brand)
    if not cfg or not cfg["frame_path"].exists() or not video_path.exists():
        return False

    marker_path = video_path.with_suffix(video_path.suffix + ".hf_done")
    if marker_path.exists():
        return True

    w, h, dur, has_audio = _probe_video_info(video_path)
    if w != 1080 or h != 1920 or dur <= 1.5:
        return False

    render_dur = min(dur, max_hyperframes_duration)
    viewport_h = cfg["viewport_h"]
    captions = build_timed_captions(hook_text, commentary_text, render_dur)

    work_dir = Path(tempfile.mkdtemp(prefix=f"hf_{brand}_", dir=str(STUDIO_DIR)))
    assets_dir = work_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    rendered_mp4 = work_dir / "out_enhanced.mp4"

    try:
        shutil.copy2(cfg["frame_path"], assets_dir / "brand_frame.png")

        # 1. Tách vùng Inner Viewport (1080 x viewport_h) chuẩn GOP ngắn để HyperFrames render nhanh
        viewport_mp4 = assets_dir / "viewport.mp4"
        cmd_vp = [
            "ffmpeg",
            "-y",
            "-t",
            f"{render_dur:.2f}",
            "-i",
            str(video_path),
            "-vf",
            f"crop=1080:{viewport_h}:0:0,fps=30,unsharp=3:3:0.5:3:3:0.0",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "superfast",
            "-crf",
            "19",
            "-g",
            "30",
            "-keyint_min",
            "30",
            "-pix_fmt",
            "yuv420p",
            str(viewport_mp4),
        ]
        r_vp = subprocess.run(cmd_vp, capture_output=True, text=True, timeout=90)
        if r_vp.returncode != 0 or not viewport_mp4.exists():
            return False

        # 2. Chuẩn hóa âm thanh Studio (-14 LUFS + subtle SFX)
        master_mp3 = assets_dir / "master_audio.mp3"
        if not _master_audio_with_sfx(video_path, master_mp3, render_dur, has_audio):
            return False

        # 3. Sinh file index.html HyperFrames + GSAP
        html_content = _generate_hyperframes_html(cfg, hook_text, captions, render_dur)
        (work_dir / "index.html").write_text(html_content, encoding="utf-8")

        # 4. Chạy HyperFrames CLI render
        npx_cmd = "npx.cmd" if sys.platform.startswith("win") else "npx"
        cmd_hf = [
            npx_cmd,
            "hyperframes",
            "render",
            str(work_dir),
            "--output",
            str(rendered_mp4),
            "--fps",
            "30",
            "--quality",
            "standard",
        ]
        r_hf = subprocess.run(
            cmd_hf,
            cwd=str(STUDIO_DIR),
            capture_output=True,
            text=True,
            timeout=240,
        )
        if r_hf.returncode != 0 or not rendered_mp4.exists() or rendered_mp4.stat().st_size < 100_000:
            print(f"[enhance_brand_reel_video] HyperFrames fallback ({r_hf.stderr[-300:] if r_hf.stderr else 'no output'})", file=sys.stderr)
            return False

        shutil.move(str(rendered_mp4), str(video_path))
        try:
            marker_path.write_text("1", encoding="utf-8")
        except Exception:
            pass
        print(f"[enhance_brand_reel_video] Đã nâng cấp HyperFrames + GSAP thành công cho [{brand}] -> {video_path.name}")
        return True
    except Exception as e:
        print(f"[enhance_brand_reel_video] {e}", file=sys.stderr)
        return False
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
