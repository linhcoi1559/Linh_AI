#!/usr/bin/env python3
"""
Reusable 60fps Split-Frame Sports News Video Builder for L&A Sport.

Layout (1080x1920, 60fps):
- Top geometric red-orange accent bar (y=0..72)
- Upper video viewport (y=72..1162, 1080x1090): real HD clips, animated Lower-Third
  pills, blurred-bg Motion Info Cards, diagonal wipe sweeps, and L&A Sport brand bar
- White ticker strip (y=1162..1208)
- Lower red-orange geometric headline panel (y=1208..1920): fixed bold headline +
  auto-wrapped safe-zone captions (leaving bottom 360px clear for TikTok/Shorts UI)
"""
from __future__ import annotations
from nova_video_motion import motion_builder, shot_plan, karaoke_phrase
from nova_media_quality import plan_shots, reserve_shots, reset_usage

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
from PIL import Image, ImageDraw, ImageFont

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from giaima_doc_short_builder import _gen_vbee_tts_line, build_audio_mix_filter, select_bgm_for_content  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
FONTS_DIR = ROOT_DIR / ".agents" / "skills" / "edit-video-dai-youtube" / "fonts"
AUDIO_DIR = ROOT_DIR / ".agents" / "skills" / "form-video-tin-tuc-1" / "assets" / "audio"

FONT_EXTRABOLD = FONTS_DIR / "Montserrat-ExtraBold.ttf"
FONT_BOLD = FONTS_DIR / "Montserrat-Bold.ttf"
FONT_SEMIBOLD = FONTS_DIR / "Montserrat-SemiBold.ttf"
FONT_MEDIUM = FONTS_DIR / "Montserrat-Medium.ttf"

DEFAULT_BGM = AUDIO_DIR / "bgm" / "breaking_volatile.mp3"
SFX_IMPACT = AUDIO_DIR / "sfx" / "impact-bass-1.mp3"
SFX_WHOOSH = AUDIO_DIR / "sfx" / "whoosh-cinematic.mp3"
SFX_CARD = AUDIO_DIR / "sfx" / "card_slide.wav"

W, H = 1080, 1920
TOP_BAR_H = 72
VIEW_Y = 72
VIEW_H = 1090
TICKER_Y = VIEW_Y + VIEW_H  # 1162
TICKER_H = 46
LOWER_Y = TICKER_Y + TICKER_H  # 1208


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    target = path if path.exists() else Path(r"C:\Windows\Fonts\segoeuib.ttf")
    return ImageFont.truetype(str(target), size)


def _get_dur(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        test = " ".join(cur + [w])
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def _fit_single_line(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: Path,
    start_size: int,
    min_size: int,
    max_w: int,
) -> ImageFont.FreeTypeFont:
    for size in range(start_size, min_size - 1, -2):
        f = _font(font_path, size)
        bbox = draw.textbbox((0, 0), text, font=f)
        if bbox[2] - bbox[0] <= max_w:
            return f
    return _font(font_path, min_size)


async def _tts_with_words(text: str, out_mp3: Path, voice: str = "vi-VN-NamMinhNeural") -> List[Dict[str, Any]]:
    try:
        from nova_free_tts import synthesize
        if await asyncio.to_thread(synthesize, text, out_mp3):
            return []  # No invented word boundaries; existing phrase-timing fallback handles this.
    except Exception as exc:
        print(f"[WARN] Local free TTS: {type(exc).__name__}", flush=True)
    last_err: Optional[Exception] = None
    voices = [voice, "vi-VN-HoaiMyNeural"]
    for attempt in range(3):
        v = voices[attempt % len(voices)] if attempt >= 1 else voice
        try:
            comm = edge_tts.Communicate(text, v)
            words: List[Dict[str, Any]] = []
            tmp = out_mp3.with_suffix(".tmp.mp3")
            with open(tmp, "wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                        words.append(
                            {
                                "offset_s": chunk["offset"] / 10_000_000.0,
                                "duration_s": chunk["duration"] / 10_000_000.0,
                                "text": chunk["text"],
                            }
                        )
            if tmp.exists() and tmp.stat().st_size > 800:
                tmp.replace(out_mp3)
                return words
            tmp.unlink(missing_ok=True)
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.2 * (attempt + 1))
    try:
        if _gen_vbee_tts_line(text, out_mp3):
            return []
    except Exception as vexc:
        last_err = vexc
    raise RuntimeError(f"All TTS failed: {last_err}")


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _build_safe_ass(
    word_events: List[Dict[str, Any]],
    script_text: str,
    tempo: float,
    total_dur: float,
    out_ass: Path,
) -> Path:
    """Build wrapped safe-zone subtitles positioned inside the lower headline panel."""
    # MarginV=415 places subtitle center at y~1460..1510, cleanly below headline & above bottom 380px UI
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 1

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Montserrat Bold,36,&H00FFFFFF,&H0000D7FF,&H0012141C,&H990F1117,-1,0,0,0,100,100,0,0,4,2,0,2,80,80,415,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    dummy = ImageDraw.Draw(Image.new("RGBA", (1080, 100)))
    f_sub = _font(FONT_BOLD, 36)
    lines: List[str] = []

    def _emit_chunked_span(txt: str, t0: float, t1: float) -> None:
        words = txt.split()
        if not words:
            return
        chunks: List[str] = []
        buf: List[str] = []
        for w in words:
            buf.append(w)
            if len(buf) >= 7 or (len(buf) >= 4 and w.endswith((",", ".", "!", "?", ";", ":"))):
                chunks.append(" ".join(buf))
                buf = []
        if buf:
            if len(buf) <= 2 and chunks:
                chunks[-1] = chunks[-1] + " " + " ".join(buf)
            else:
                chunks.append(" ".join(buf))

        total_chars = max(1, sum(len(c) for c in chunks))
        cur_t = t0
        span = max(0.4, t1 - t0)
        for idx, ch in enumerate(chunks):
            dur_c = span * (len(ch) / total_chars)
            nxt_t = t1 if idx == len(chunks) - 1 else min(t1, cur_t + dur_c)
            wrapped = _wrap_text(dummy, ch, f_sub, 880)
            ass_txt = r"\N".join(wrapped[:2])
            lines.append(f"Dialogue: 0,{_fmt_ass_time(cur_t)},{_fmt_ass_time(nxt_t)},Default,,0,0,0,,{ass_txt}")
            cur_t = nxt_t

    # Use fine word boundaries if available (avg <= 3 words/event); otherwise chunk full script proportionally
    avg_words = (sum(len(w["text"].split()) for w in word_events) / len(word_events)) if word_events else 99
    if word_events and avg_words <= 3.0:
        chunk_size = 6
        for i in range(0, len(word_events), chunk_size):
            grp = word_events[i : i + chunk_size]
            start = max(0.22, grp[0]["offset_s"] / tempo + 0.12)
            end = max(start + 0.25, (grp[-1]["offset_s"] + grp[-1]["duration_s"]) / tempo + 0.20)
            if i + chunk_size < len(word_events):
                nxt = word_events[i + chunk_size]["offset_s"] / tempo + 0.12
                if end > nxt:
                    end = nxt
            raw_txt = " ".join(w["text"] for w in grp).strip()
            wrapped = _wrap_text(dummy, raw_txt, f_sub, 880)
            ass_txt = karaoke_phrase(grp, start, end, tempo=tempo, max_chars=42)
            lines.append(f"Dialogue: 0,{_fmt_ass_time(start)},{_fmt_ass_time(end)},Default,,0,0,0,,{ass_txt}")
    elif word_events:
        for i, ev in enumerate(word_events):
            start = max(0.22, ev["offset_s"] / tempo + 0.12)
            end = max(start + 0.25, (ev["offset_s"] + ev["duration_s"]) / tempo + 0.12)
            if i + 1 < len(word_events):
                nxt = word_events[i + 1]["offset_s"] / tempo + 0.12
                end = max(end, nxt)
            else:
                end = max(end, total_dur - 0.35)
            _emit_chunked_span(ev["text"].strip(), start, end)
    else:
        _emit_chunked_span(script_text, 0.22, total_dur - 0.35)

    out_ass.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return out_ass


def render_base_frame(headline: str, ticker: str, brand_name: str, out_png: Path) -> Path:
    """Render 2x supersampled Split-Frame backdrop with transparent upper video window."""
    s = 2
    img = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 1. Top geometric red-orange accent bar (y=0..72)
    d.rectangle([0, 0, W * s, TOP_BAR_H * s], fill=(225, 29, 72, 255))
    d.polygon([(0, 0), (540 * s, 0), (420 * s, TOP_BAR_H * s), (0, TOP_BAR_H * s)], fill=(234, 88, 12, 255))
    d.polygon([(540 * s, 0), (920 * s, 0), (800 * s, TOP_BAR_H * s), (420 * s, TOP_BAR_H * s)], fill=(244, 63, 94, 255))

    # 2. Subtle bottom dark gradient scrim inside upper viewport (for brand bar contrast)
    scrim_top = (VIEW_Y + VIEW_H - 160) * s
    scrim_bot = TICKER_Y * s
    for y in range(scrim_top, scrim_bot):
        t = (y - scrim_top) / max(1, scrim_bot - scrim_top)
        alpha = int(190 * (t ** 1.4))
        d.line([(0, y), (W * s, y)], fill=(8, 10, 18, alpha))

    # 3. Brand bar at bottom of upper viewport (y=1086..1148)
    # Left: white rounded Play icon + bold brand name
    icon_x, icon_y = 48 * s, 1094 * s
    d.rounded_rectangle([icon_x, icon_y, icon_x + 48 * s, icon_y + 40 * s], radius=10 * s, fill=(255, 255, 255, 255))
    d.polygon(
        [(icon_x + 18 * s, icon_y + 10 * s), (icon_x + 18 * s, icon_y + 30 * s), (icon_x + 35 * s, icon_y + 20 * s)],
        fill=(220, 38, 38, 255),
    )
    f_brand = _font(FONT_EXTRABOLD, 34 * s)
    d.text((icon_x + 62 * s, icon_y + 20 * s), brand_name, font=f_brand, fill=(255, 255, 255, 255), anchor="lm")

    # Right: compact shop pill
    f_badge = _font(FONT_BOLD, 22 * s)
    badge_txt = "ĐỒ ĐÁ BÓNG 199K  •  ZALO 0389.586.668"
    bw = d.textbbox((0, 0), badge_txt, font=f_badge)[2] + 34 * s
    bx2 = (W - 44) * s
    bx1 = bx2 - bw
    d.rounded_rectangle([bx1, icon_y + 2 * s, bx2, icon_y + 38 * s], radius=10 * s, fill=(15, 23, 42, 210), outline=(250, 204, 21, 220), width=2 * s)
    d.text(((bx1 + bx2) // 2, icon_y + 20 * s), badge_txt, font=f_badge, fill=(250, 204, 21, 255), anchor="mm")

    # 4. Middle white ticker strip (y=1162..1208)
    d.rectangle([0, TICKER_Y * s, W * s, LOWER_Y * s], fill=(255, 255, 255, 255))
    f_tick = _fit_single_line(d, ticker, FONT_SEMIBOLD, 22 * s, 16 * s, (W - 60) * s)
    d.text((W * s // 2, (TICKER_Y + TICKER_H // 2) * s), ticker, font=f_tick, fill=(24, 24, 27, 255), anchor="mm")

    # 5. Lower geometric red-orange headline panel (y=1208..1920)
    d.rectangle([0, LOWER_Y * s, W * s, H * s], fill=(234, 88, 12, 255))
    # Dynamic diagonal stripes matching FPT Play energetic style
    d.polygon(
        [(210 * s, LOWER_Y * s), (760 * s, LOWER_Y * s), (W * s, 1650 * s), (W * s, H * s), (540 * s, H * s)],
        fill=(225, 29, 72, 255),
    )
    d.polygon(
        [(760 * s, LOWER_Y * s), (W * s, LOWER_Y * s), (W * s, 1650 * s)],
        fill=(249, 115, 22, 255),
    )
    d.polygon(
        [(0, 1740 * s), (540 * s, H * s), (0, H * s)],
        fill=(220, 38, 38, 255),
    )

    # Left white jagged/sawtooth accent strip (x=0..40, y=1242..1920)
    strip_top = (LOWER_Y + 34) * s
    pts: List[Tuple[int, int]] = [(0, strip_top), (42 * s, strip_top)]
    y_cur = strip_top + 45 * s
    while y_cur < H * s:
        pts.append((30 * s, y_cur - 16 * s))
        pts.append((44 * s, y_cur))
        y_cur += 56 * s
    pts.extend([(44 * s, H * s), (0, H * s)])
    d.polygon(pts, fill=(245, 245, 247, 245))

    # 6. Fixed Headline in upper part of lower panel (x=76..1026, y=1244..1410)
    f_head = _font(FONT_EXTRABOLD, 42 * s)
    lines = _wrap_text(d, headline.upper(), f_head, 945 * s)[:3]
    if len(lines) == 3:
        f_head = _font(FONT_EXTRABOLD, 36 * s)
        lines = _wrap_text(d, headline.upper(), f_head, 945 * s)[:3]

    y_text = (LOWER_Y + 42) * s
    line_step = int(f_head.size * 1.24)
    for ln in lines:
        d.text((78 * s, y_text + 3 * s), ln, font=f_head, fill=(120, 20, 10, 120), anchor="lt")
        d.text((76 * s, y_text), ln, font=f_head, fill=(255, 255, 255, 255), anchor="lt")
        y_text += line_step

    final = img.resize((W, H), Image.Resampling.LANCZOS)
    final.save(out_png)
    return out_png


def render_lower_third_png(kicker: str, title: str, out_png: Path) -> Path:
    """Render 2x supersampled white rounded lower-third pill with red left bar."""
    s = 2
    pw, ph = 980, 124
    img = Image.new("RGBA", (pw * s, ph * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Soft drop shadow
    d.rounded_rectangle([8 * s, 10 * s, (pw - 4) * s, (ph - 2) * s], radius=18 * s, fill=(0, 0, 0, 90))
    # White card body
    d.rounded_rectangle([4 * s, 4 * s, (pw - 8) * s, (ph - 8) * s], radius=18 * s, fill=(255, 255, 255, 250))
    # Red left vertical accent bar
    d.rounded_rectangle([4 * s, 4 * s, 20 * s, (ph - 8) * s], radius=8 * s, fill=(220, 38, 38, 255))
    d.rectangle([12 * s, 4 * s, 22 * s, (ph - 8) * s], fill=(220, 38, 38, 255))

    f_kicker = _fit_single_line(d, kicker.upper(), FONT_BOLD, 21 * s, 16 * s, (pw - 80) * s)
    f_title = _fit_single_line(d, title.upper(), FONT_EXTRABOLD, 38 * s, 26 * s, (pw - 80) * s)

    d.text((42 * s, 24 * s), kicker.upper(), font=f_kicker, fill=(185, 28, 28, 255), anchor="lt")
    d.text((42 * s, 54 * s), title.upper(), font=f_title, fill=(17, 24, 39, 255), anchor="lt")

    img.resize((pw, ph), Image.Resampling.LANCZOS).save(out_png)
    return out_png


def render_info_card_png(card: Dict[str, Any], out_png: Path) -> Path:
    """Render 2x supersampled dark Motion Info Card with red top accent and stat boxes."""
    s = 2
    cw, ch = 940, 560
    img = Image.new("RGBA", (cw * s, ch * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Shadow & dark slate body
    d.rounded_rectangle([8 * s, 12 * s, (cw - 4) * s, (ch - 2) * s], radius=22 * s, fill=(0, 0, 0, 140))
    d.rounded_rectangle([4 * s, 4 * s, (cw - 8) * s, (ch - 10) * s], radius=20 * s, fill=(15, 17, 23, 246))
    # Top red accent bar
    d.rounded_rectangle([4 * s, 4 * s, (cw - 8) * s, 18 * s], radius=10 * s, fill=(239, 68, 68, 255))
    d.rectangle([4 * s, 12 * s, (cw - 8) * s, 18 * s], fill=(239, 68, 68, 255))

    f_title = _fit_single_line(d, card["title"].upper(), FONT_EXTRABOLD, 46 * s, 30 * s, (cw - 90) * s)
    f_sub = _fit_single_line(d, card["subtitle"].upper(), FONT_BOLD, 24 * s, 18 * s, (cw - 90) * s)
    d.text((44 * s, 44 * s), card["title"].upper(), font=f_title, fill=(255, 255, 255, 255), anchor="lt")
    d.text((44 * s, 102 * s), card["subtitle"].upper(), font=f_sub, fill=(250, 204, 21, 255), anchor="lt")

    items = card.get("items", [])
    layout = card.get("layout", "grid" if len(items) == 2 and all("value" in it for it in items) else "rows")

    if layout == "grid" and len(items) >= 2:
        box_w = (cw - 110) // 2
        box_y1, box_y2 = 165 * s, 470 * s
        for idx, it in enumerate(items[:2]):
            bx1 = (44 + idx * (box_w + 22)) * s
            bx2 = bx1 + box_w * s
            d.rounded_rectangle([bx1, box_y1, bx2, box_y2], radius=14 * s, fill=(30, 34, 43, 255))
            d.rectangle([bx1, box_y1 + 10 * s, bx1 + 8 * s, box_y2 - 10 * s], fill=(239, 68, 68, 255))

            f_lbl = _fit_single_line(d, it["label"].upper(), FONT_BOLD, 24 * s, 18 * s, (box_w - 50) * s)
            f_val = _fit_single_line(d, it["value"].upper(), FONT_EXTRABOLD, 88 * s, 46 * s, (box_w - 50) * s)
            f_note = _fit_single_line(d, it.get("note", "").upper(), FONT_MEDIUM, 21 * s, 16 * s, (box_w - 50) * s)

            d.text((bx1 + 30 * s, box_y1 + 26 * s), it["label"].upper(), font=f_lbl, fill=(250, 204, 21, 255), anchor="lt")
            d.text((bx1 + 30 * s, box_y1 + 82 * s), it["value"].upper(), font=f_val, fill=(239, 68, 68, 255), anchor="lt")
            if it.get("note"):
                d.text((bx1 + 30 * s, box_y2 - 48 * s), it["note"].upper(), font=f_note, fill=(203, 213, 225, 255), anchor="lt")
    else:
        y0 = 162 * s
        row_h = 112 * s
        gap = 18 * s
        for idx, it in enumerate(items[:3]):
            ry1 = y0 + idx * (row_h + gap)
            ry2 = ry1 + row_h
            d.rounded_rectangle([44 * s, ry1, (cw - 44) * s, ry2], radius=14 * s, fill=(30, 34, 43, 255))
            d.rectangle([44 * s, ry1 + 10 * s, 52 * s, ry2 - 10 * s], fill=(239, 68, 68, 255))
            f_row_t = _fit_single_line(d, it["label"].upper(), FONT_EXTRABOLD, 34 * s, 24 * s, (cw - 140) * s)
            f_row_n = _fit_single_line(d, it.get("note", "").upper(), FONT_MEDIUM, 22 * s, 16 * s, (cw - 140) * s)
            d.text((76 * s, ry1 + 20 * s), it["label"].upper(), font=f_row_t, fill=(255, 255, 255, 255), anchor="lt")
            if it.get("note"):
                d.text((76 * s, ry1 + 66 * s), it["note"].upper(), font=f_row_n, fill=(203, 213, 225, 255), anchor="lt")

    img.resize((cw, ch), Image.Resampling.LANCZOS).save(out_png)
    return out_png


def render_end_card_png(end_cfg: Dict[str, Any], out_png: Path) -> Path:
    """Render 2x supersampled debate climax overlay for the final ~3.2s inside upper viewport."""
    s = 2
    ew, eh = 980, 440
    img = Image.new("RGBA", (ew * s, eh * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Matchup VS pill
    matchup = end_cfg.get("matchup", "L&A SPORT").upper()
    f_vs = _fit_single_line(d, matchup, FONT_EXTRABOLD, 40 * s, 26 * s, (ew - 80) * s)
    d.rounded_rectangle([90 * s, 20 * s, (ew - 90) * s, 96 * s], radius=20 * s, fill=(15, 17, 23, 235), outline=(250, 204, 21, 235), width=2 * s)
    d.text((ew * s // 2, 58 * s), matchup, font=f_vs, fill=(250, 204, 21, 255), anchor="mm")

    # Main bold climax line
    climax = end_cfg.get("title", "BẠN NGHĨ SAO VỀ TÌNH HUỐNG NÀY?").upper()
    f_big = _fit_single_line(d, climax, FONT_EXTRABOLD, 52 * s, 32 * s, (ew - 40) * s)
    d.text((ew * s // 2 + 3 * s, 175 * s), climax, font=f_big, fill=(0, 0, 0, 170), anchor="mm")
    d.text((ew * s // 2, 172 * s), climax, font=f_big, fill=(255, 255, 255, 255), anchor="mm")

    # Debate question CTA pill
    q = end_cfg.get("question", "CHIA SẺ Ý KIẾN CỦA BẠN").upper()
    f_q = _fit_single_line(d, q, FONT_EXTRABOLD, 34 * s, 24 * s, (ew - 140) * s)
    d.rounded_rectangle([90 * s, 250 * s, (ew - 90) * s, 340 * s], radius=20 * s, fill=(220, 38, 38, 242), outline=(255, 255, 255, 220), width=2 * s)
    d.text((ew * s // 2, 295 * s), q, font=f_q, fill=(255, 255, 255, 255), anchor="mm")

    img.resize((ew, eh), Image.Resampling.LANCZOS).save(out_png)
    return out_png


def render_wipe_png(out_png: Path) -> Path:
    """Render 1080x1090 diagonal red-orange wipe banner for fast act transitions."""
    img = Image.new("RGBA", (1400, VIEW_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(260, 0), (1400, 0), (1140, VIEW_H), (0, VIEW_H)], fill=(234, 88, 12, 255))
    d.polygon([(380, 0), (1260, 0), (1000, VIEW_H), (120, VIEW_H)], fill=(225, 29, 72, 255))
    d.polygon([(520, 0), (620, 0), (360, VIEW_H), (260, VIEW_H)], fill=(255, 255, 255, 235))
    img.save(out_png)
    return out_png


@motion_builder('sports_news')
def build_video(spec: Dict[str, Any], work_dir: Path, out_mp4: Path) -> Dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    script_text = spec["script"]
    voice_raw = work_dir / "voice_raw.mp3"
    words = asyncio.run(_tts_with_words(script_text, voice_raw, spec.get("voice", "vi-VN-NamMinhNeural")))
    raw_dur = _get_dur(voice_raw)

    target_dur = float(spec.get("target_duration", 23.5))
    tempo = max(1.0, min(1.32, raw_dur / max(15.0, target_dur - 0.8)))
    voice_fit = work_dir / "voice_fit.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_raw),
            "-af",
            f"atempo={tempo:.3f},aresample=48000",
            "-ac",
            "2",
            str(voice_fit),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    duration_range = spec.get("duration_range", [20.5, 25.0])
    if len(duration_range) != 2 or not 0 < float(duration_range[0]) <= float(duration_range[1]):
        raise ValueError("duration_range must be [positive minimum, maximum]")
    total_dur = _get_dur(voice_fit) + 0.9  # No filler to satisfy a minimum or narration truncation.

    # 1. Prepare 60fps 1080x1090 HD footage segments (cropped cleanly below broadcast scoreboards)
    source_clips = spec["clips"]
    if not source_clips:
        raise ValueError("Sports news needs at least one source clip")
    reset_usage(work_dir)
    # Each supplied source is used once, in order. Never cycle clips modulo their count.
    normalized=[];remaining=total_dur
    for i,c in enumerate(source_clips):
        span=float(c.get('duration',remaining/max(1,len(source_clips)-i)))
        span=min(span,remaining)
        if span<=0: break
        normalized.append(dict(c,file=c['src'],duration=span));remaining-=span
    planned=plan_shots({'shots':normalized},total_dur)
    reserve_shots(work_dir,planned,'sports_news')
    clips=[dict(c,**shot) for c,shot in zip(normalized,planned)]
    seg_files: List[Path] = []
    for idx, c in enumerate(clips):
        seg_dur=c["duration"]
        seg_out = work_dir / f"seg_{idx}.mp4"
        crop_expr = c.get("crop", "crop=ih*0.86:ih*0.86:(iw-ih*0.86)/2:ih*0.12")
        vf = (
            f"{crop_expr},"
            "setpts=PTS-STARTPTS,"
            f"scale=1080:{VIEW_H}:force_original_aspect_ratio=increase,"
            f"crop=1080:{VIEW_H},"
            "eq=contrast=1.08:saturation=1.12:brightness=0.02,"
            "unsharp=5:5:0.45,"
            "fps=60"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(c["start"]),
                "-t",
                f"{seg_dur:.6f}",
                "-i",
                str(Path(c["src"])),
                "-an",
                "-vf",
                vf,
                "-t",
                f"{seg_dur:.2f}",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "17",
                str(seg_out),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        seg_files.append(seg_out)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    viewport_raw = work_dir / "viewport_raw.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-t",
            f"{total_dur:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            str(viewport_raw),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Render 2x supersampled graphic overlays
    base_png = render_base_frame(
        headline=spec["headline"],
        ticker=spec.get("ticker", "L&A SPORT  •  ĐỒ ĐÁ BÓNG 199K/BỘ  •  ĐỘI 10+ CHỈ 185K  •  FREE IN TÊN SỐ"),
        brand_name=spec.get("brand", "L&A SPORT"),
        out_png=work_dir / "base_frame.png",
    )
    wipe_png = render_wipe_png(work_dir / "wipe.png")
    end_png = render_end_card_png(spec.get("end_card", {}), work_dir / "end_card.png")

    lt_specs = spec.get("lower_thirds", [])
    lt_files = [
        render_lower_third_png(lt["kicker"], lt["title"], work_dir / f"lt_{i}.png")
        for i, lt in enumerate(lt_specs)
    ]

    card_specs = spec.get("info_cards", [])
    card_files = [
        render_info_card_png(card, work_dir / f"card_{i}.png")
        for i, card in enumerate(card_specs)
    ]

    ass_path = _build_safe_ass(words, script_text, tempo, total_dur, work_dir / "subs.ass")
    ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")

    # 3. Compose 60fps Split-Frame video with blur-dim behind Info Cards & ease-out animations
    inputs = ["-i", str(viewport_raw), "-i", str(base_png), "-i", str(wipe_png), "-i", str(end_png)]
    for p in lt_files:
        inputs.extend(["-i", str(p)])
    for p in card_files:
        inputs.extend(["-i", str(p)])

    fc_parts: List[str] = []
    # Base canvas + viewport placement + conditional blur during Info Cards or End Card
    end_dur = float(spec.get("end_card", {}).get("duration", 3.3))
    end_t0 = max(0.0, total_dur - end_dur)

    blur_conds = [f"between(t,{c['start']:.2f},{c['end']:.2f})" for c in card_specs]
    blur_conds.append(f"gte(t,{end_t0:.2f})")
    blur_expr = "+".join(blur_conds)

    fc_parts.append(f"color=c=black:s={W}x{H}:r=60:d={total_dur:.2f}[bg]")
    fc_parts.append(f"[0:v]split=2[v_sharp][v_blur_src]")
    fc_parts.append(f"[v_blur_src]boxblur=22:3,eq=brightness=-0.22[v_blurred]")
    fc_parts.append(f"[v_sharp][v_blurred]overlay=0:0:enable='{blur_expr}'[v_vp]")
    fc_parts.append(f"[bg][v_vp]overlay=0:{VIEW_Y}[s0]")

    cur_lbl = "s0"
    in_idx = 4

    # Animated Lower-Third Pills (slide up + ease-out cubic)
    for i, lt in enumerate(lt_specs):
        t0, t1 = float(lt["start"]), float(lt["end"])
        y_target = 948
        y_expr = f"if(lt(t-{t0:.2f},0.28), {y_target}+90*pow(1-(t-{t0:.2f})/0.28,3), {y_target})"
        nxt_lbl = f"slt{i}"
        fc_parts.append(
            f"[{cur_lbl}][{in_idx}:v]overlay=x=50:y='{y_expr}':enable='between(t,{t0:.2f},{t1:.2f})'[{nxt_lbl}]"
        )
        cur_lbl = nxt_lbl
        in_idx += 1

    # Animated Motion Info Cards (slide up smoothly over blurred viewport)
    for i, card in enumerate(card_specs):
        t0, t1 = float(card["start"]), float(card["end"])
        y_target = 285
        y_expr = f"if(lt(t-{t0:.2f},0.32), {y_target}+140*pow(1-(t-{t0:.2f})/0.32,3), {y_target})"
        nxt_lbl = f"scard{i}"
        fc_parts.append(
            f"[{cur_lbl}][{in_idx}:v]overlay=x=70:y='{y_expr}':enable='between(t,{t0:.2f},{t1:.2f})'[{nxt_lbl}]"
        )
        cur_lbl = nxt_lbl
        in_idx += 1

    # Animated Diagonal Wipe sweeps
    wipes = spec.get("wipes", [])
    for i, wt in enumerate(wipes):
        t0 = float(wt)
        dur_w = 0.34
        x_expr = f"-1400+(2480)*(t-{t0:.2f})/{dur_w:.2f}"
        nxt_lbl = f"swp{i}"
        fc_parts.append(
            f"[{cur_lbl}][2:v]overlay=x='{x_expr}':y={VIEW_Y}:enable='between(t,{t0:.2f},{t0 + dur_w:.2f})'[{nxt_lbl}]"
        )
        cur_lbl = nxt_lbl

    # End Debate Card
    y_end_expr = f"if(lt(t-{end_t0:.2f},0.28), 355+110*pow(1-(t-{end_t0:.2f})/0.28,3), 355)"
    fc_parts.append(f"[{cur_lbl}][3:v]overlay=x=50:y='{y_end_expr}':enable='gte(t,{end_t0:.2f})'[send]")

    # Apply static Split-Frame shell on top + crisp safe-zone subtitles
    fc_parts.append(f"[send][1:v]overlay=0:0[with_shell]")
    fc_parts.append(f"[with_shell]ass='{ass_esc}',fps=60,format=yuv420p[vout]")

    video_only = work_dir / "video_only.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(fc_parts),
            "-map",
            "[vout]",
            "-t",
            f"{total_dur:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "21",
            str(video_only),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 4. Mix audio: Content-aware BGM (normalized + voice-ducked) + Transition SFX -> -14 LUFS
    bgm_file = select_bgm_for_content(
        title=spec.get("headline", ""),
        desc=spec.get("ticker", ""),
        body_text=spec.get("script", ""),
        brand_label=spec.get("brand_name", "L&A SPORT"),
        requested_bgm=spec.get("bgm_name", "auto"),
    )
    sfx_events: List[Tuple[int, Path]] = []
    if SFX_IMPACT.exists():
        sfx_events.append((0, SFX_IMPACT))
    if SFX_CARD.exists():
        for card in card_specs:
            sfx_events.append((int(float(card["start"]) * 1000), SFX_CARD))
    if SFX_WHOOSH.exists():
        for wt in wipes:
            sfx_events.append((int(float(wt) * 1000), SFX_WHOOSH))

    extra_sfx_inputs, audio_filters = build_audio_mix_filter(
        total_dur=total_dur,
        bgm_vol=0.16,
        sfx_events=sfx_events,
        voice_delay_ms=120,
        sfx_vol=0.38,
        max_sfx=16,
    )
    sfx_inputs = ["-i", str(video_only), "-i", str(voice_fit), "-stream_loop", "-1", "-i", str(bgm_file), *extra_sfx_inputs]

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            *sfx_inputs,
            "-filter_complex",
            ";".join(audio_filters),
            "-map",
            "0:v",
            "-map",
            "[aout]",
            "-map_metadata",
            "-1",
            "-t",
            f"{total_dur:.2f}",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    thumb_path = out_mp4.with_name(f"{out_mp4.stem}-thumb.jpg")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            "0.03",
            "-i",
            str(out_mp4),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(thumb_path),
        ],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    return {
        "ok": True,
        "output": str(out_mp4),
        "thumbnail": str(thumb_path) if thumb_path.exists() else "",
        "bgm": bgm_file.name,
        "duration_s": round(total_dur, 2),
        "size_bytes": out_mp4.stat().st_size,
        "tempo": round(tempo, 3),
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Build 60fps Split-Frame Sports News Video")
    parser.add_argument("--spec", required=True, help="Path to JSON video spec")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    parser.add_argument("--work-dir", default="", help="Optional working directory")
    args = parser.parse_args()

    spec_path = Path(args.spec)
    out_path = Path(args.out)
    work_dir = Path(args.work_dir) if args.work_dir else out_path.parent / f"tmp_{out_path.stem}"

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    res = build_video(spec, work_dir, out_path)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
