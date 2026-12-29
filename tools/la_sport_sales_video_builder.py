#!/usr/bin/env python3
"""
Reusable 60fps Lookbook Editorial Sales Video Builder for L&A Sport (1080x1920).

Replaces old static zoompan + rounded-box Pillow videos with crisp, high-contrast
editorial lookbook motion graphics rendered deterministically via Playwright
(System Chrome) + HTML5/CSS (`window.renderAt(t)`) piped to FFmpeg at 60fps,
synced to Edge-TTS voiceover, ducked BGM, and subtle transition SFX (-14 LUFS).
"""
from __future__ import annotations
from nova_video_motion import motion_builder
from nova_media_quality import validate_sales_timeline

import argparse
import asyncio
import base64
import html as html_lib
import io
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
from PIL import Image, ImageEnhance, ImageFilter
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TOOLS_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
LA_SPORT_DIR = ROOT_DIR / "brains" / "Brain Default" / "la-sport"
DRIVE_NEW = LA_SPORT_DIR / "mau-drive-new"
SKILL_AUDIO = ROOT_DIR / ".agents" / "skills" / "form-video-tin-tuc-1" / "assets" / "audio"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

FONT_TOAN_DIEN = ROOT_DIR / ".agents" / "skills" / "edit-video-toan-dien" / "fonts"
FONT_CAO_CAP = ROOT_DIR / ".agents" / "skills" / "edit-video-cao-cap" / "fonts"

DEFAULT_BGM = LA_SPORT_DIR / "assets" / "bgm_beat.wav"
ALT_BGM = SKILL_AUDIO / "bgm" / "tech_live.mp3"
SFX_IMPACT = SKILL_AUDIO / "sfx" / "impact-bass-1.mp3"
SFX_WHOOSH = SKILL_AUDIO / "sfx" / "whoosh-short.mp3"
SFX_CARD = SKILL_AUDIO / "sfx" / "card_slide.wav"

W, H = 1080, 1920
FPS = 60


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


async def _tts_segment(text: str, out_mp3: Path, voice: str = "vi-VN-NamMinhNeural", rate: str = "+8%") -> None:
    try:
        from nova_free_tts import synthesize
        if await asyncio.to_thread(synthesize, text, out_mp3):
            return
    except Exception as exc:
        print(f"[WARN] Local free TTS: {type(exc).__name__}", flush=True)
    voices = [voice, "vi-VN-HoaiMyNeural"]
    last_err: Optional[Exception] = None
    for attempt in range(6):
        v = voices[attempt % len(voices)] if attempt >= 3 else voice
        try:
            tmp = out_mp3.with_suffix(".tmp.mp3")
            comm = edge_tts.Communicate(text, v, rate=rate)
            await comm.save(str(tmp))
            if tmp.exists() and tmp.stat().st_size > 600:
                tmp.replace(out_mp3)
                return
            tmp.unlink(missing_ok=True)
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Edge-TTS failed for '{text[:40]}...': {last_err}")


async def _prepare_all_voices(
    scenes: List[Dict[str, Any]],
    work_dir: Path,
    voice: str,
    rate: str,
) -> Tuple[List[Dict[str, Any]], float]:
    """Synthesize each scene voiceover first and lock exact timeline timestamps."""
    timeline: List[Dict[str, Any]] = []
    t_cursor = 0.0
    lead_pad = 0.25
    tail_pad = 0.35

    for idx, sc in enumerate(scenes):
        raw_mp3 = work_dir / f"vo_{idx:02d}.mp3"
        fit_wav = work_dir / f"vo_{idx:02d}_fit.wav"
        if not raw_mp3.exists() or raw_mp3.stat().st_size < 600:
            await _tts_segment(sc["voice_text"], raw_mp3, voice=voice, rate=rate)
            await asyncio.sleep(0.2)

        raw_dur = _get_dur(raw_mp3)
        max_slot = float(sc.get("max_dur", 5.8))
        tempo = 1.0
        if raw_dur + lead_pad + tail_pad > max_slot:
            tempo = min(1.24, raw_dur / max(2.0, max_slot - lead_pad - tail_pad))

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_mp3),
                "-af",
                f"atempo={tempo:.3f},aresample=48000",
                "-ac",
                "2",
                str(fit_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        fit_dur = _get_dur(fit_wav)
        slot_dur = round(fit_dur + lead_pad + tail_pad, 2)  # Story length, never a minimum hold.

        timeline.append(
            {
                "idx": idx,
                "start": round(t_cursor, 3),
                "end": round(t_cursor + slot_dur, 3),
                "dur": slot_dur,
                "vo_start": round(t_cursor + lead_pad, 3),
                "vo_wav": fit_wav,
                "scene": sc,
            }
        )
        t_cursor += slot_dur

    total_dur = round(t_cursor, 2)  # Every output frame belongs to a validated scene.
    return timeline, total_dur


def _build_master_audio(
    timeline: List[Dict[str, Any]],
    total_dur: float,
    bgm_path: Path,
    out_wav: Path,
) -> Path:
    cmd: List[str] = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(bgm_path)]
    fc: List[str] = []

    # Duck BGM subtly while voice is active, swell slightly on final beat
    fc.append(f"[0:a]atrim=0:{total_dur:.2f},aresample=48000,volume=0.14[bgm]")
    mix_labels = ["[bgm]"]
    in_idx = 1

    for item in timeline:
        cmd.extend(["-i", str(item["vo_wav"])])
        ms = int(item["vo_start"] * 1000)
        fc.append(f"[{in_idx}:a]aresample=48000,adelay={ms}|{ms},volume=1.42[v{in_idx}]")
        mix_labels.append(f"[v{in_idx}]")
        in_idx += 1

    if SFX_IMPACT.exists():
        cmd.extend(["-i", str(SFX_IMPACT)])
        fc.append(f"[{in_idx}:a]aresample=48000,volume=0.22[imp]")
        mix_labels.append("[imp]")
        in_idx += 1

    for i, item in enumerate(timeline[1:], start=1):
        sfx = SFX_CARD if (item["scene"].get("highlight_price") and SFX_CARD.exists()) else SFX_WHOOSH
        if not sfx.exists():
            continue
        cmd.extend(["-i", str(sfx)])
        ms = max(0, int((item["start"] - 0.10) * 1000))
        fc.append(f"[{in_idx}:a]aresample=48000,adelay={ms}|{ms},volume=0.24[s{i}]")
        mix_labels.append(f"[s{i}]")
        in_idx += 1

    fc.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0,"
        f"afade=t=out:st={max(0.0, total_dur - 0.45):.2f}:d=0.45,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )
    cmd.extend(
        [
            "-filter_complex",
            ";".join(fc),
            "-map",
            "[aout]",
            "-t",
            f"{total_dur:.2f}",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(out_wav),
        ]
    )
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_wav


def _prepare_photo_uris(path: Path) -> Tuple[str, str]:
    """Return (hero_data_uri, preblurred_ambient_data_uri) sized cleanly for 60fps Chrome render."""
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        hero = rgb.copy()
        hero.thumbnail((1350, 1350), Image.Resampling.LANCZOS)
        buf_hero = io.BytesIO()
        hero.save(buf_hero, format="JPEG", quality=93)
        hero_uri = "data:image/jpeg;base64," + base64.b64encode(buf_hero.getvalue()).decode("ascii")

        amb = rgb.resize((270, 270), Image.Resampling.BILINEAR)
        amb = amb.filter(ImageFilter.GaussianBlur(radius=14))
        amb = ImageEnhance.Brightness(amb).enhance(0.36)
        amb = ImageEnhance.Color(amb).enhance(1.25)
        buf_amb = io.BytesIO()
        amb.save(buf_amb, format="JPEG", quality=82)
        amb_uri = "data:image/jpeg;base64," + base64.b64encode(buf_amb.getvalue()).decode("ascii")
        return hero_uri, amb_uri


def _font_uri(path: Path) -> str:
    return path.resolve().as_uri() if path.exists() else ""


def _build_scene_html(
    spec: Dict[str, Any],
    timeline: List[Dict[str, Any]],
    total_dur: float,
    out_html: Path,
) -> Path:
    accent = spec.get("accent_color", "#f5c542")
    title_html = "<br />".join(html_lib.escape(ln) for ln in spec.get("title_lines", ["MẪU ÁO MỚI", "L&A SPORT"]))
    kicker = html_lib.escape(spec.get("kicker", "NEW COLLECTION 2026 • VẢI MÈ THÁI"))
    subtitle_default = html_lib.escape(spec.get("subtitle", "Miễn phí in tên số • Tặng bóng khi đặt đội"))

    # Collect unique images as pre-sized data URIs so rendering is fast & sharp
    photo_uris: Dict[str, Tuple[str, str]] = {}
    scenes_js: List[Dict[str, Any]] = []
    for item in timeline:
        sc = item["scene"]
        video_uri = ''
        if sc.get('demo_type'):
            hero_uri,amb_uri='',''
            p_str=''
        elif sc.get('video'):
            source=Path(sc['video']).resolve(); video_uri=source.as_uri()
            poster=out_html.parent/f'video-poster-{item["idx"]}.jpg'
            subprocess.run(['ffmpeg','-y','-v','error','-ss',str(sc.get('source_start',0)),
                            '-i',str(source),'-frames:v','1',str(poster)],check=True)
            p_str=str(poster)
        else:
            p_str = str(Path(sc["photo"]).resolve())
        if p_str and p_str not in photo_uris:
            photo_uris[p_str] = _prepare_photo_uris(Path(p_str))
        if p_str: hero_uri, amb_uri = photo_uris[p_str]
        scenes_js.append(
            {
                "idx": item["idx"],
                "start": item["start"],
                "end": item["end"],
                "dur": item["dur"],
                "photoUri": hero_uri,
                "videoUri": video_uri,
                "demoType": sc.get("demo_type", ""),
                "demoSteps": sc.get("demo_steps", []),
                "sourceStart": float(sc.get("source_start",0)),
                "ambUri": amb_uri,
                "motion": sc.get("motion", "zoom_in"),
                "focusX": float(sc.get("focus_x", 50.0)),
                "focusY": float(sc.get("focus_y", 46.0)),
                "caption": sc.get("caption", ""),
                "subline": sc.get("subline", subtitle_default),
                "highlightPrice": bool(sc.get("highlight_price", False)),
                "highlightCta": bool(sc.get("highlight_cta", False)),
            }
        )

    f_black = _font_uri(FONT_TOAN_DIEN / "BeVietnamPro-Black.ttf")
    f_bold = _font_uri(FONT_TOAN_DIEN / "BeVietnamPro-Bold.ttf")
    f_mblack = _font_uri(FONT_TOAN_DIEN / "Montserrat-Black.ttf")
    f_mbold = _font_uri(FONT_TOAN_DIEN / "Montserrat-Bold.ttf")
    f_isemi = _font_uri(FONT_CAO_CAP / "Inter-SemiBold.ttf")

    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<style>
  @font-face {{ font-family: 'BVP'; src: url('{f_bold}') format('truetype'); font-weight: 700; }}
  @font-face {{ font-family: 'BVP'; src: url('{f_black}') format('truetype'); font-weight: 900; }}
  @font-face {{ font-family: 'Mont'; src: url('{f_mbold}') format('truetype'); font-weight: 700; }}
  @font-face {{ font-family: 'Mont'; src: url('{f_mblack}') format('truetype'); font-weight: 900; }}
  @font-face {{ font-family: 'Int'; src: url('{f_isemi}') format('truetype'); font-weight: 600; }}

  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    width: {W}px;
    height: {H}px;
    overflow: hidden;
    position: relative;
    background: #090c10;
    color: #f8fafc;
    font-family: 'BVP', 'Int', sans-serif;
  }}

  /* Pre-blurred studio background behind square product frame (zero runtime blur lag) */
  .amb-layer {{
    position: absolute;
    inset: -30px;
    background-size: cover;
    background-position: center;
    transform: scale(1.12);
    will-change: opacity;
  }}

  /* Subtle dark radial studio vignette */
  .studio-vignette {{
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 50% 40%, rgba(255,255,255,0.06) 0%, rgba(9,12,16,0.55) 68%, rgba(9,12,16,0.92) 100%);
    pointer-events: none;
  }}

  /* Main sharp product viewport: keeps 1:1 jersey+shorts intact without clipping sleeves */
  .hero-stage {{
    position: absolute;
    top: 138px;
    left: 0;
    width: 1080px;
    height: 1130px;
    overflow: hidden;
    -webkit-mask-image: linear-gradient(to bottom, rgba(0,0,0,0) 0%, rgba(0,0,0,1) 6%, rgba(0,0,0,1) 89%, rgba(0,0,0,0) 100%);
    mask-image: linear-gradient(to bottom, rgba(0,0,0,0) 0%, rgba(0,0,0,1) 6%, rgba(0,0,0,1) 89%, rgba(0,0,0,0) 100%);
  }}

  .slide-img {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    filter: contrast(1.06) saturate(1.12) brightness(1.02);
    transform-origin: center center;
    will-change: transform, opacity;
  }}

  /* Subtle diagonal light sweep across fabric */
  .light-sheen {{
    position: absolute;
    top: -10%;
    width: 320px;
    height: 120%;
    background: linear-gradient(105deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.11) 50%, rgba(255,255,255,0) 100%);
    pointer-events: none;
    transform: skewX(-18deg);
  }}

  .top-scrim {{
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 280px;
    background: linear-gradient(180deg, rgba(9,12,16,0.94) 0%, rgba(9,12,16,0.58) 54%, rgba(9,12,16,0) 100%);
    pointer-events: none;
  }}

  .bot-scrim {{
    position: absolute;
    left: 0; right: 0; bottom: 0;
    height: 760px;
    background: linear-gradient(0deg, rgba(9,12,16,0.99) 0%, rgba(9,12,16,0.95) 56%, rgba(9,12,16,0.68) 80%, rgba(9,12,16,0) 100%);
    pointer-events: none;
  }}

  /* Clean Editorial Top Stamp (no rounded pills) */
  .top-header {{
    position: absolute;
    top: 62px;
    left: 54px;
    right: 54px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .brand-stamp {{
    display: inline-flex;
    align-items: stretch;
    background: rgba(11, 14, 18, 0.88);
    border: 1px solid rgba(255, 255, 255, 0.24);
  }}
  .brand-mark {{
    background: #f8fafc;
    color: #0b0e12;
    font-family: 'Mont', 'BVP', sans-serif;
    font-weight: 900;
    font-size: 22px;
    letter-spacing: 1.5px;
    padding: 9px 16px;
    text-transform: uppercase;
  }}
  .brand-loc {{
    color: #e2e8f0;
    font-family: 'Int', 'BVP', sans-serif;
    font-size: 15px;
    font-weight: 600;
    letter-spacing: 2px;
    padding: 9px 16px;
    display: flex;
    align-items: center;
    text-transform: uppercase;
  }}
  .size-tag {{
    font-family: 'Mont', 'BVP', sans-serif;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 2.2px;
    color: rgba(248, 250, 252, 0.94);
    text-transform: uppercase;
    text-shadow: 0 2px 10px rgba(0, 0, 0, 0.75);
  }}

  /* Thin editorial progress hairline */
  .progress-track {{
    position: absolute;
    top: 122px;
    left: 54px;
    right: 54px;
    height: 3px;
    background: rgba(255, 255, 255, 0.14);
  }}
  .progress-fill {{
    height: 100%;
    width: 0%;
    background: {accent};
  }}

  /* Clean beat caption line floating cleanly above editorial footer (no heavy AI box) */
  .beat-caption {{
    position: absolute;
    left: 54px;
    right: 54px;
    bottom: 622px;
    display: flex;
    align-items: center;
    gap: 14px;
  }}
  .beat-bar {{
    width: 5px;
    height: 36px;
    background: {accent};
    flex-shrink: 0;
  }}
  .beat-text {{
    font-family: 'BVP', sans-serif;
    font-size: 31px;
    font-weight: 900;
    line-height: 1.2;
    color: #ffffff;
    text-shadow: 0 3px 16px rgba(0, 0, 0, 0.92), 0 1px 4px rgba(0, 0, 0, 0.95);
    letter-spacing: 0.2px;
  }}

  /* Footer editorial block sitting safely ABOVE bottom 220px FB/TikTok UI */
  .footer-wrap {{
    position: absolute;
    bottom: 224px;
    left: 54px;
    right: 54px;
    display: flex;
    flex-direction: column;
    gap: 22px;
  }}
  .main-row {{
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 26px;
  }}
  .title-col {{ flex: 1; min-width: 0; }}
  .kicker {{
    font-family: 'Mont', 'BVP', sans-serif;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 2.3px;
    text-transform: uppercase;
    color: {accent};
    margin-bottom: 18px;
  }}
  .title {{
    font-family: 'BVP', 'Mont', sans-serif;
    font-size: 56px;
    font-weight: 900;
    line-height: 1.18;
    letter-spacing: -0.4px;
    text-transform: uppercase;
    color: #ffffff;
  }}
  .subtitle {{
    margin-top: 14px;
    font-family: 'Int', 'BVP', sans-serif;
    font-size: 22px;
    font-weight: 600;
    color: #cbd5e1;
    line-height: 1.35;
  }}

  /* Sharp 2-tier Lookbook Price Block */
  .price-box {{
    width: 332px;
    flex-shrink: 0;
    border: 1px solid rgba(255, 255, 255, 0.26);
    background: rgba(15, 20, 26, 0.92);
    transform-origin: right bottom;
  }}
  .price-tier {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding: 15px 20px;
  }}
  .price-tier.team {{
    background: #f8fafc;
    color: #0b0e12;
  }}
  .tier-name {{
    font-family: 'BVP', sans-serif;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #94a3b8;
  }}
  .price-tier.team .tier-name {{ color: #334155; }}
  .tier-num {{
    font-family: 'Mont', 'BVP', sans-serif;
    font-size: 40px;
    font-weight: 900;
    line-height: 1;
    color: #ffffff;
  }}
  .price-tier.team .tier-num {{ color: #0b0e12; }}
  .tier-unit {{
    font-size: 15px;
    font-weight: 700;
    margin-left: 3px;
    opacity: 0.82;
  }}

  .meta-bar {{
    border-top: 1px solid rgba(255, 255, 255, 0.22);
    padding-top: 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .meta-left {{
    font-family: 'Int', 'BVP', sans-serif;
    font-size: 18px;
    font-weight: 600;
    letter-spacing: 1px;
    color: #e2e8f0;
    text-transform: uppercase;
  }}
  .meta-right {{
    font-family: 'Mont', 'BVP', sans-serif;
    font-size: 27px;
    font-weight: 900;
    letter-spacing: 1px;
    color: #f8fafc;
  }}
  .meta-right span {{
    color: {accent};
    margin-right: 8px;
  }}
</style>
</head>
<body>
  <div id="ambPrev" class="amb-layer"></div>
  <div id="ambCur" class="amb-layer"></div>
  <div class="studio-vignette"></div>

  <div class="hero-stage">
    <img id="imgPrev" class="slide-img" />
    <video id="vidPrev" class="slide-img" muted playsinline preload="auto"></video>
    <img id="imgCur" class="slide-img" />
    <video id="vidCur" class="slide-img" muted playsinline preload="auto"></video>
    <div id="demoStage" style="position:absolute;inset:0;z-index:3"></div>
    <div id="sheen" class="light-sheen"></div>
  </div>

  <div class="top-scrim"></div>
  <div class="bot-scrim"></div>

  <div class="top-header">
    <div class="brand-stamp">
      <div class="brand-mark">L&amp;A SPORT</div>
      <div class="brand-loc">Hà Nội</div>
    </div>
    <div class="size-tag">Sẵn Full Size S - XXL</div>
  </div>

  <div class="progress-track">
    <div id="progFill" class="progress-fill"></div>
  </div>

  <div id="beatCap" class="beat-caption">
    <div class="beat-bar"></div>
    <div id="beatText" class="beat-text"></div>
  </div>

  <div id="footerWrap" class="footer-wrap">
    <div class="main-row">
      <div id="titleCol" class="title-col">
        <div class="kicker">{kicker}</div>
        <div class="title">{title_html}</div>
        <div id="subLine" class="subtitle">{subtitle_default}</div>
      </div>

      <div id="priceBox" class="price-box">
        <div class="price-tier">
          <div class="tier-name">Đặt lẻ</div>
          <div class="tier-num">199K<span class="tier-unit">/bộ</span></div>
        </div>
        <div class="price-tier team">
          <div class="tier-name">Đặt đội (10+)</div>
          <div class="tier-num">185K<span class="tier-unit">/bộ</span></div>
        </div>
      </div>
    </div>

    <div class="meta-bar">
      <div id="metaLeft" class="meta-left">Inbox hoặc bình luận để chốt size</div>
      <div id="metaRight" class="meta-right"><span>ZALO</span>0389.586.668</div>
    </div>
  </div>

<script src="file:///E:/Nova/tools/product-demo.js"></script>
<script>
const SCENES = {json.dumps(scenes_js, ensure_ascii=False)};
const TOTAL_DUR = {total_dur};

const ambPrev = document.getElementById('ambPrev');
const ambCur = document.getElementById('ambCur');
const imgPrev = document.getElementById('imgPrev');
const imgCur = document.getElementById('imgCur');
const vidCur = document.getElementById('vidCur');
const vidPrev = document.getElementById('vidPrev');
const sheen = document.getElementById('sheen');
const progFill = document.getElementById('progFill');
const beatCap = document.getElementById('beatCap');
const beatText = document.getElementById('beatText');
const titleCol = document.getElementById('titleCol');
const subLine = document.getElementById('subLine');
const priceBox = document.getElementById('priceBox');
const metaLeft = document.getElementById('metaLeft');
const metaRight = document.getElementById('metaRight');

function easeOutCubic(x) {{
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}}
function easeInOutQuad(x) {{
  const c = Math.max(0, Math.min(1, x));
  return c < 0.5 ? 2 * c * c : 1 - Math.pow(-2 * c + 2, 2) / 2;
}}

function transformForScene(sc, localT) {{
  const u = Math.max(0, Math.min(1, localT / Math.max(0.1, sc.dur)));
  const e = easeInOutQuad(u);
  const detail = 0; // No periodic breathing/pulsing masquerading as a new shot.
  let scale = 1.02;
  let tx = 0;
  let ty = 0;
  if (sc.motion === 'zoom_in') {{
    scale = 1.00 + 0.09 * e;
    ty = -8 * e;
  }} else if (sc.motion === 'detail_zoom') {{
    scale = 1.14 + 0.14 * e;
    tx = (50 - sc.focusX) * 3.2;
    ty = (50 - sc.focusY) * 4.0 + 18 * (1 - e);
  }} else if (sc.motion === 'pan_left') {{
    scale = 1.08;
    tx = 22 - 44 * e;
  }} else if (sc.motion === 'pan_right') {{
    scale = 1.08;
    tx = -22 + 44 * e;
  }} else {{
    scale = 1.09 - 0.08 * e;
  }}
  return `translate3d(${{tx.toFixed(2)}}px, ${{ty.toFixed(2)}}px, 0) scale(${{(scale + detail).toFixed(4)}})`;
}}

let lastCurIdx = -1;
let lastPrevIdx = -2;

async function seekVideo(el, uri, t) {{
  if (el.dataset.uri !== uri) {{ el.src=uri; el.dataset.uri=uri; el.load(); }}
  if (el.readyState < 1) await new Promise((resolve,reject)=>{{
    const timer=setTimeout(()=>reject(new Error('Source video metadata timeout')),10000);
    el.addEventListener('loadedmetadata',()=>{{clearTimeout(timer);resolve();}},{{once:true}});
    el.addEventListener('error',()=>{{clearTimeout(timer);reject(new Error('Source video decode failed'));}},{{once:true}});
  }});
  const target=Math.max(0,Math.min(t,el.duration-1/120));
  if (Math.abs(el.currentTime-target)>.00001 || el.readyState<2) await new Promise((resolve,reject)=>{{
    const timer=setTimeout(()=>reject(new Error('Source video seek timeout')),10000);
    el.addEventListener('seeked',()=>{{clearTimeout(timer);resolve();}},{{once:true}});
    el.currentTime=target;
  }});
}}
window.renderAt = async function(t) {{
  const tc = Math.max(0, Math.min(TOTAL_DUR, t));
  progFill.style.width = `${{(tc / TOTAL_DUR * 100).toFixed(2)}}%`;

  let sIdx = SCENES.length - 1;
  for (let i = 0; i < SCENES.length; i++) {{
    if (tc < SCENES[i].end || i === SCENES.length - 1) {{
      sIdx = i;
      break;
    }}
  }}
  const cur = SCENES[sIdx];
  const prev = sIdx > 0 ? SCENES[sIdx - 1] : null;
  const localT = Math.max(0, tc - cur.start);

  if (lastCurIdx !== sIdx) {{
    imgCur.src = cur.photoUri;
    ambCur.style.backgroundImage = `url(${{cur.ambUri}})`;
    lastCurIdx = sIdx;
  }}
  const pIdx = prev ? prev.idx : -1;
  if (lastPrevIdx !== pIdx) {{
    if (prev) {{
      imgPrev.src = prev.photoUri;
      ambPrev.style.backgroundImage = `url(${{prev.ambUri}})`;
    }} else {{
      imgPrev.removeAttribute('src');
      ambPrev.style.backgroundImage = 'none';
    }}
    lastPrevIdx = pIdx;
  }}

  const xfadeDur = 0.40;
  const alphaIn = sIdx === 0 ? 1 : easeOutCubic(localT / xfadeDur);
  imgCur.style.opacity = alphaIn.toFixed(4);
  ambCur.style.opacity = alphaIn.toFixed(4);
  imgCur.style.transform = transformForScene(cur, localT);

  if (prev && localT < xfadeDur) {{
    imgPrev.style.opacity = (1 - alphaIn).toFixed(4);
    ambPrev.style.opacity = (1 - alphaIn).toFixed(4);
    imgPrev.style.transform = transformForScene(prev, tc - prev.start);
  }} else {{
    imgPrev.style.opacity = '0';
    ambPrev.style.opacity = '0';
  }}

  vidCur.style.opacity = cur.videoUri ? alphaIn.toFixed(4) : '0';
  vidCur.style.transform = imgCur.style.transform;
  if (cur.videoUri) {{ imgCur.style.opacity='0'; await seekVideo(vidCur,cur.videoUri,cur.sourceStart+localT); }}
  vidPrev.style.opacity = prev && prev.videoUri && localT<xfadeDur ? (1-alphaIn).toFixed(4) : '0';
  if (prev && prev.videoUri && localT<xfadeDur) {{
    imgPrev.style.opacity='0'; vidPrev.style.transform=imgPrev.style.transform;
    await seekVideo(vidPrev,prev.videoUri,prev.sourceStart+Math.min(prev.dur-1/60,tc-prev.start));
  }}
  window.renderProductDemo(cur,localT);
  if(cur.demoType) {{imgCur.style.opacity='0';imgPrev.style.opacity='0';vidCur.style.opacity='0';vidPrev.style.opacity='0';}}
  // Specular light sheen sweep during first 1.8s of each scene
  const sheenP = Math.min(1, localT / 1.8);
  sheen.style.left = `${{(-420 + sheenP * 1950).toFixed(1)}}px`;
  sheen.style.opacity = sheenP < 1 ? (0.85 * Math.sin(sheenP * Math.PI)).toFixed(3) : '0';

  // Kinetic intro entrance for footer title & price block
  const introE = easeOutCubic(tc / 0.55);
  titleCol.style.opacity = introE.toFixed(4);
  titleCol.style.transform = `translate3d(0, ${{(26 * (1 - introE)).toFixed(1)}}px, 0)`;

  const priceIn = easeOutCubic((tc - 0.15) / 0.55);
  const pricePulse = cur.highlightPrice ? (1 + 0.045 * Math.sin(Math.min(1, localT / 0.65) * Math.PI)) : 1.0;
  priceBox.style.opacity = priceIn.toFixed(4);
  priceBox.style.transform = `translate3d(${{(28 * (1 - priceIn)).toFixed(1)}}px, 0, 0) scale(${{pricePulse.toFixed(4)}})`;
  priceBox.style.borderColor = cur.highlightPrice ? '{accent}' : 'rgba(255, 255, 255, 0.26)';

  // Beat caption slide-in
  const capE = easeOutCubic(localT / 0.32);
  const capOut = (cur.dur - localT < 0.18 && sIdx < SCENES.length - 1) ? Math.max(0, (cur.dur - localT) / 0.18) : 1;
  beatCap.style.opacity = (capE * capOut).toFixed(4);
  beatCap.style.transform = `translate3d(0, ${{(18 * (1 - capE)).toFixed(1)}}px, 0)`;
  beatText.textContent = cur.caption;
  subLine.textContent = cur.subline;

  if (cur.highlightCta) {{
    metaLeft.textContent = 'Tây Hồ - Ba Đình • Giao hàng toàn quốc';
    metaRight.style.transform = `scale(${{(1 + 0.05 * Math.sin(Math.min(1, localT / 0.8) * Math.PI)).toFixed(4)}})`;
  }} else {{
    metaLeft.textContent = 'Inbox hoặc bình luận để chốt size';
    metaRight.style.transform = 'scale(1)';
  }}
}};
</script>
</body>
</html>
"""
    out_html.write_text(html_doc, encoding="utf-8")
    return out_html


@motion_builder('sports_sales')
def build_sales_video(spec: Dict[str, Any], out_mp4: Path, work_dir: Optional[Path] = None) -> Dict[str, Any]:
    out_mp4 = out_mp4.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if work_dir is None:
        work_dir = out_mp4.parent / "assets" / f"work_{out_mp4.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    voice = spec.get("voice", "vi-VN-NamMinhNeural")
    rate = spec.get("voice_rate", "+8%")
    scenes = spec["scenes"]

    timeline, total_dur = asyncio.run(_prepare_all_voices(scenes, work_dir, voice=voice, rate=rate))
    validate_sales_timeline(timeline)

    bgm_path = Path(spec["bgm"]) if spec.get("bgm") else (DEFAULT_BGM if DEFAULT_BGM.exists() else ALT_BGM)
    master_wav = work_dir / "master_audio.wav"
    _build_master_audio(timeline, total_dur, bgm_path, master_wav)

    scene_html = _build_scene_html(spec, timeline, total_dur, work_dir / "scene.html")

    ff_log_path = work_dir / "ffmpeg.log"
    total_frames = int(round(total_dur * FPS))

    ff_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(master_wav),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-map_metadata",
        "-1",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-maxrate",
        "5500k",
        "-bufsize",
        "11000k",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-metadata:s:v",
        "handler_name=Apple Video Media Handler",
        "-metadata",
        "encoder=",
        "-movflags",
        "+faststart",
        "-shortest",
        str(out_mp4),
    ]

    qa_dir = work_dir / "qa_frames"
    qa_dir.mkdir(parents=True, exist_ok=True)
    qa_indices = {int(round((item["start"] + min(1.5, item["dur"] * 0.5)) * FPS)): f"scene_{i}.jpg" for i, item in enumerate(timeline)}

    t0 = time.time()
    with ff_log_path.open("wb") as ff_log:
        ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log)
        try:
            with sync_playwright() as p:
                launch_kwargs: Dict[str, Any] = {"headless": True}
                if CHROME_EXE.exists():
                    launch_kwargs["executable_path"] = str(CHROME_EXE)
                browser = p.chromium.launch(**launch_kwargs)
                page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
                page.goto(scene_html.as_uri(), wait_until="load", timeout=20000)
                page.evaluate("() => Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 3000))])")
                page.wait_for_timeout(200)

                for idx in range(total_frames):
                    page.evaluate("t => window.renderAt(t)", idx / FPS)
                    jpg = page.screenshot(type="jpeg", quality=92)
                    ff.stdin.write(jpg)
                    if idx in qa_indices:
                        (qa_dir / qa_indices[idx]).write_bytes(jpg)
                browser.close()
        finally:
            if ff.stdin:
                ff.stdin.close()
        ret = ff.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg pipe failed (code {ret}), see {ff_log_path}")

    thumb_path = out_mp4.with_name(f"{out_mp4.stem}-thumb.jpg")
    subprocess.run(
        ["ffmpeg", "-y", "-ss", "1.5", "-i", str(out_mp4), "-frames:v", "1", "-q:v", "2", str(thumb_path)],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    return {
        "ok": True,
        "output": str(out_mp4),
        "thumbnail": str(thumb_path) if thumb_path.exists() else "",
        "qa_frames": [str(qa_dir / name) for name in qa_indices.values() if (qa_dir / name).exists()],
        "duration_s": total_dur,
        "frames": total_frames,
        "render_elapsed_s": round(time.time() - t0, 2),
        "size_bytes": out_mp4.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 60fps Editorial Lookbook Sales Video for L&A Sport")
    parser.add_argument("--spec", required=True, help="Path to JSON spec")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    parser.add_argument("--work-dir", default="", help="Optional working directory")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    work_dir = Path(args.work_dir) if args.work_dir else None
    res = build_sales_video(spec, Path(args.out), work_dir=work_dir)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
