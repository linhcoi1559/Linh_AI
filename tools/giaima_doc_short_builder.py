#!/usr/bin/env python3
"""
Documentary & Real-Footage 60fps Shorts Builder cho Giải Mã & Xếp Hạng 60s (@GiaiMaXepHang60s).
- Tuyệt đối KHÔNG dùng khung hộp HTML tối màu, thanh tiến trình hay sóng âm giả.
- Dùng 100% video clip thật (yt-dlp section / file cục bộ) + ảnh tư liệu độ nét cao (Wikimedia/thực tế)
  với chuyển động 60fps, dải tối gradient điện ảnh, chữ editorial BeVietnamPro & phụ đề sạch -14 LUFS.
"""
from __future__ import annotations
from nova_video_motion import motion_builder, subtitle_cues, reframe_filter, current_tts_provider
from nova_media_quality import MediaQualityError, plan_shots, reserve_shots, reset_usage, require_video_range, validate_visual_mix

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

import edge_tts
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "brains" / "Brain Default" / "giai-ma-xep-hang-60s"
AUDIO_ASSETS = ROOT / ".agents" / "skills" / "form-video-tin-tuc-1" / "assets" / "audio"
FONT_DIR = ROOT / ".agents" / "skills" / "edit-video-toan-dien" / "fonts"
FONT_BLACK = FONT_DIR / "BeVietnamPro-Black.ttf"
FONT_BOLD = FONT_DIR / "BeVietnamPro-Bold.ttf"

DEFAULT_BGM = AUDIO_ASSETS / "bgm" / "investigative_mystery.mp3"
SFX_IMPACT = AUDIO_ASSETS / "sfx" / "impact-bass-1.mp3"
SFX_WHOOSH = AUDIO_ASSETS / "sfx" / "whoosh-short.mp3"

VOICE = "vi-VN-NamMinhNeural"
RATE = "+14%"
W, H = 1080, 1920


def _run(cmd: List[str], timeout: int = 180) -> str:
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd[:8])}...\n{res.stderr[-1200:]}")
    return res.stdout


def _probe_duration(path: Path) -> float:
    out = _run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]).strip()
    return float(out)


def _has_video_stream(path: Path) -> bool:
    try:
        out = _run([
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "json",
            str(path),
        ])
        d = json.loads(out)
        streams = d.get("streams") or []
        return bool(streams and streams[0].get("width", 0) >= 360)
    except Exception:
        return False


def _is_clip_visually_valid(vid_path: Path, work_dir: Path, idx: int) -> bool:
    """Chặn clip đen hoặc khung hình đồng nhất sau khi cắt từ yt-dlp."""
    try:
        if not vid_path.exists() or vid_path.stat().st_size < 250_000:
            return False
        dur = max(1.0, _probe_duration(vid_path))
        for k, frac in enumerate((0.25, 0.65)):
            probe_jpg = work_dir / f"probe_{idx:02d}_{k}.jpg"
            _run([
                "ffmpeg", "-y",
                "-ss", f"{dur * frac:.2f}",
                "-i", str(vid_path),
                "-frames:v", "1",
                str(probe_jpg), "-loglevel", "error",
            ], timeout=20)
            if not probe_jpg.exists():
                return False
            with Image.open(probe_jpg) as im:
                st = ImageStat.Stat(im.convert("L"))
                if st.mean[0] < 14.0 or st.stddev[0] < 12.0:
                    return False
        return True
    except Exception:
        return False


def _prepare_beat_media(b, work, idx, dur, is_16x9=False):
    """Render the planned, non-overlapping source intervals. Never fill gaps."""
    prepared = dict(b)
    if not prepared.get('shots') and not prepared.get('local_media'):
        if b.get('yt_query') or b.get('yt_id'):
            got = fetch_yt_clip(query=b.get('yt_query',''), out_path=work/f'raw_{idx:02d}.mp4',
                                start_sec=int(b.get('yt_start',15)), dur_sec=max(8,int(dur)+3),
                                video_id=b.get('yt_id',''))
            if not got:
                raise MediaQualityError(f'Scene {idx}: real footage unavailable; image fallback disabled. Add a source or shorten the story.')
            prepared['local_media'] = str(got)
        elif b.get('img_query') and b.get('image_role'):
            got = fetch_wikimedia_image(b['img_query'],work/f'raw_{idx:02d}.jpg',index=int(b.get('img_index',0)))
            if not got: raise MediaQualityError(f'Scene {idx}: evidence image unavailable.')
            prepared['local_media'] = str(got)
        else:
            raise MediaQualityError(f'Scene {idx}: missing a relevant shot plan.')
    shots = plan_shots(prepared, dur)
    reserve_shots(work, shots, idx)
    parts=[]
    for j,shot in enumerate(shots):
        target=work/f'base_{idx:02d}_{j:02d}.mp4';source=Path(shot['file'])
        if shot['kind']=='image':
            if not b.get('caption'): b['caption']=shot['visual_purpose']
            fn=_prepare_image_clip_16x9 if is_16x9 else _prepare_image_clip
            fn(source,target,shot['duration'],idx+j)
        else:
            fn=_prepare_video_clip_16x9 if is_16x9 else _prepare_video_clip
            fn(source,target,shot['duration'],idx+j,source_start=shot['start'])
        if abs(_probe_duration(target)-shot['duration'])>.07:
            raise MediaQualityError(f'Scene {idx}: rendered visual duration does not cover its plan.')
        parts.append(target)
    base=work/f'base_{idx:02d}.mp4'
    if len(parts)==1: shutil.copyfile(parts[0],base)
    else:
        listing=work/f'base_{idx:02d}.txt'
        listing.write_text('\n'.join("file '"+str(p.resolve()).replace('\\','/')+"'" for p in parts),encoding='utf-8')
        _run(['ffmpeg','-y','-f','concat','-safe','0','-i',str(listing),'-c','copy',str(base),'-loglevel','error'])
    if not _is_clip_visually_valid(base,work,idx):
        raise MediaQualityError(f'Scene {idx}: visual checks failed; no image fallback was substituted.')
    return base


def fetch_wikimedia_image(query: str, out_path: Path, index: int = 0) -> Optional[Path]:
    """Tải ảnh tư liệu độ nét cao từ Wikimedia Commons (bypass system proxy)."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    opener.addheaders = [("User-Agent", "NovaDocBuilder/1.0")]
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": "6",
        "gsrlimit": "8",
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
        "iiurlwidth": "1440",
        "format": "json",
    })
    try:
        with opener.open(url, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        pages = list((data.get("query") or {}).get("pages", {}).values())
        candidates: List[str] = []
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            mime = ii.get("mime", "")
            w = ii.get("width", 0)
            h = ii.get("height", 0)
            if "image/jpeg" in mime or "image/png" in mime:
                if w >= 800 and h >= 500:
                    candidates.append(ii.get("thumburl") or ii.get("url"))
        if candidates:
            chosen_url = candidates[index % len(candidates)]
            with opener.open(chosen_url, timeout=20) as img_resp:
                out_path.write_bytes(img_resp.read())
            if out_path.exists() and out_path.stat().st_size > 20_000:
                return out_path
    except Exception:
        pass
    # Fallback: Wikipedia lead image via REST API
    try:
        wp_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": "3",
            "prop": "pageimages",
            "piprop": "original|thumbnail",
            "pithumbsize": "1440",
            "format": "json",
        })
        with opener.open(wp_url, timeout=15) as r:
            wdata = json.loads(r.read().decode("utf-8"))
        for p in (wdata.get("query") or {}).get("pages", {}).values():
            src = (p.get("original") or {}).get("source") or (p.get("thumbnail") or {}).get("source")
            if src and any(ext in src.lower() for ext in (".jpg", ".jpeg", ".png")):
                with opener.open(src, timeout=20) as ir:
                    out_path.write_bytes(ir.read())
                if out_path.exists() and out_path.stat().st_size > 20_000:
                    return out_path
    except Exception:
        pass
    return None


def fetch_yt_clip(
    query: str,
    out_path: Path,
    start_sec: int = 12,
    dur_sec: int = 10,
    video_id: str = "",
) -> Optional[Path]:
    """Tải 1 đoạn clip ngắn thực tế qua yt-dlp (--download-sections) để tránh tải cả video dài."""
    try:
        target = f"https://www.youtube.com/watch?v={video_id}" if video_id else f"ytsearch1:{query}"
        end_sec = start_sec + dur_sec
        sm, ss = divmod(start_sec, 60)
        em, es = divmod(end_sec, 60)
        sec_spec = f"*{sm:02d}:{ss:02d}-{em:02d}:{es:02d}"
        if out_path.exists():
            out_path.unlink()
        download = subprocess.run(
            [
                "yt-dlp",
                target,
                "--no-warnings",
                "--no-playlist",
                "--no-simulate",
                "--print", "after_move:SOURCE_ID=%(id)s",
                "-f", "bv*[height<=1080][ext=mp4]/b[height<=1080][ext=mp4]/b",
                "--download-sections", sec_spec,
                "--force-keyframes-at-cuts",
                "-o", str(out_path),
            ],
            capture_output=True,
            text=True,
            timeout=50,
            check=False,
        )
        if out_path.exists() and out_path.stat().st_size > 80_000 and _has_video_stream(out_path):
            found=re.search(r'SOURCE_ID=([A-Za-z0-9_-]+)',download.stdout or '')
            resolved_id=found.group(1) if found else video_id
            if not resolved_id:return None
            out_path.with_suffix('.source.json').write_text(json.dumps({
                'origin_id':'youtube:'+resolved_id,'origin_start':start_sec,
                'source_url':'https://www.youtube.com/watch?v='+resolved_id},indent=2),encoding='utf-8')
            return out_path
    except Exception:
        pass
    return None


def _load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(path), size)
    except Exception:
        return ImageFont.load_default()


def _wrap_lines_px(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        test = " ".join(cur + [w])
        bbox = draw.textbbox((0, 0), test, font=font)
        if (bbox[2] - bbox[0]) <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def _render_editorial_overlay(
    out_png: Path,
    hook_line1: str,
    hook_line2: str,
    scene_tag: str,
    scene_caption: str = "",
    accent_hex: str = "#FFD43B",
    brand_label: str = "GIẢI MÃ & XẾP HẠNG 60S",
    watermark: str = "@GiaiMaXepHang60s",
) -> None:
    """Vẽ lớp phủ trong suốt kiểu báo chí/phóng sự: gradient trên/dưới + chữ đậm sạch, KHÔNG khung hộp AI."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Top gradient scrim (y: 0 -> 430)
    for y in range(430):
        alpha = int(205 * ((1.0 - y / 430.0) ** 1.35))
        draw.line([(0, y), (W, y)], fill=(6, 8, 12, alpha))

    # Bottom gradient scrim (y: 1320 -> 1920)
    for y in range(1320, H):
        t = (y - 1320) / float(H - 1320)
        alpha = int(215 * (t ** 1.25))
        draw.line([(0, y), (W, y)], fill=(6, 8, 12, alpha))

    # Parse accent color
    ah = accent_hex.lstrip("#")
    accent_rgb = tuple(int(ah[i : i + 2], 16) for i in (0, 2, 4))

    # Top subtle channel signature
    f_brand = _load_font(FONT_BOLD, 26)
    draw.text((64, 96), brand_label, font=f_brand, fill=(255, 255, 255, 165))

    # Editorial Hook Header (2 lines max, no glowing card box!)
    f_hook = _load_font(FONT_BLACK, 54)
    y_cur = 144
    for idx, raw_line in enumerate([hook_line1, hook_line2]):
        if not raw_line.strip():
            continue
        wrapped = _wrap_lines_px(draw, raw_line.strip().upper(), f_hook, W - 128)
        fill_col = (255, 255, 255, 255) if idx == 0 else (*accent_rgb, 255)
        for ln in wrapped[:2]:
            draw.text((64 + 3, y_cur + 4), ln, font=f_hook, fill=(0, 0, 0, 200))
            draw.text((64, y_cur), ln, font=f_hook, fill=fill_col)
            y_cur += 66

    # Minimal Left-Bar Scene Tag — no box!
    if scene_tag.strip():
        tag_y = y_cur + 22
        f_tag = _load_font(FONT_BLACK, 34)
        draw.rectangle([(64, tag_y + 4), (72, tag_y + 40)], fill=(*accent_rgb, 255))
        draw.text((88 + 2, tag_y + 2), scene_tag.strip().upper(), font=f_tag, fill=(0, 0, 0, 190))
        draw.text((88, tag_y), scene_tag.strip().upper(), font=f_tag, fill=(245, 248, 255, 245))
        if scene_caption.strip():
            f_sub = _load_font(FONT_BOLD, 28)
            draw.text((88 + 2, tag_y + 48 + 2), scene_caption.strip(), font=f_sub, fill=(0, 0, 0, 190))
            draw.text((88, tag_y + 48), scene_caption.strip(), font=f_sub, fill=(215, 222, 235, 230))

    # Subtle watermark at bottom right safe zone
    f_wm = _load_font(FONT_BOLD, 24)
    wm_bbox = draw.textbbox((0, 0), watermark, font=f_wm)
    wm_w = wm_bbox[2] - wm_bbox[0]
    draw.text((W - 64 - wm_w, H - 155), watermark, font=f_wm, fill=(255, 255, 255, 130))

    img.save(out_png)


def _render_editorial_overlay_16x9(
    out_png: Path,
    scene_tag: str,
    scene_title: str,
    scene_caption: str = "",
    accent_hex: str = "#00E5FF",
    brand_label: str = "NHỊP CÔNG NGHỆ 60S",
    watermark: str = "@NhipCongNghe60s",
) -> None:
    """Lớp phủ phóng sự 16:9 (1920x1080): tiêu đề chương góc trên trái + dải tối đáy cho phụ đề, không chồng chữ."""
    W16, H16 = 1920, 1080
    img = Image.new("RGBA", (W16, H16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    for y in range(320):
        alpha = int(205 * ((1.0 - y / 320.0) ** 1.35))
        draw.line([(0, y), (W16, y)], fill=(6, 8, 12, alpha))

    for y in range(800, H16):
        t = (y - 800) / float(H16 - 800)
        alpha = int(215 * (t ** 1.25))
        draw.line([(0, y), (W16, y)], fill=(6, 8, 12, alpha))

    ah = accent_hex.lstrip("#")
    accent_rgb = tuple(int(ah[i : i + 2], 16) for i in (0, 2, 4))

    f_brand = _load_font(FONT_BOLD, 24)
    draw.text((72, 40), brand_label, font=f_brand, fill=(255, 255, 255, 175))

    f_wm = _load_font(FONT_BOLD, 24)
    wm_bbox = draw.textbbox((0, 0), watermark, font=f_wm)
    wm_w = wm_bbox[2] - wm_bbox[0]
    draw.text((W16 - 72 - wm_w, 40), watermark, font=f_wm, fill=(255, 255, 255, 155))

    # Top-left editorial chapter header (never overlaps bottom subtitles!)
    base_y = 86
    if scene_tag.strip():
        f_tag = _load_font(FONT_BLACK, 26)
        draw.rectangle([(72, base_y + 4), (80, base_y + 32)], fill=(*accent_rgb, 255))
        draw.text((96 + 2, base_y + 2), scene_tag.strip().upper(), font=f_tag, fill=(0, 0, 0, 190))
        draw.text((96, base_y), scene_tag.strip().upper(), font=f_tag, fill=(*accent_rgb, 255))
        base_y += 42

    if scene_title.strip():
        f_title = _load_font(FONT_BLACK, 42)
        for ln in _wrap_lines_px(draw, scene_title.strip().upper(), f_title, 1520)[:2]:
            draw.text((72 + 2, base_y + 3), ln, font=f_title, fill=(0, 0, 0, 200))
            draw.text((72, base_y), ln, font=f_title, fill=(255, 255, 255, 250))
            base_y += 50

    if scene_caption.strip():
        f_sub = _load_font(FONT_BOLD, 26)
        draw.text((72 + 2, base_y + 4), scene_caption.strip(), font=f_sub, fill=(0, 0, 0, 190))
        draw.text((72, base_y + 2), scene_caption.strip(), font=f_sub, fill=(220, 228, 240, 230))

    img.save(out_png)


def _prepare_image_clip_16x9(img_path: Path, out_mp4: Path, dur: float, motion_idx: int) -> None:
    """Biến ảnh tư liệu thật thành đoạn video 1920x1080 60fps Ken Burns mượt."""
    if not 0 < dur <= 6: raise MediaQualityError("Still detail duration must be within 6 seconds.")
    frames = max(60, int(round(dur * 60)))
    mode = motion_idx % 3
    if mode == 0:
        z_expr = "min(1.14,1.0+0.12*(on/{f}))".format(f=frames)
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif mode == 1:
        z_expr = "1.12"
        x_expr = "(iw-iw/zoom)*(on/{f})".format(f=frames)
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        z_expr = "max(1.0,1.13-0.12*(on/{f}))".format(f=frames)
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    vf = (
        "scale=2208:1242:force_original_aspect_ratio=increase,"
        "crop=2208:1242,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s=1920x1080:fps=60,"
        "eq=contrast=1.05:saturation=1.08,"
        "format=yuv420p"
    )
    _run([
        "ffmpeg", "-y", "-i", str(img_path),
        "-vf", vf,
        "-t", f"{dur:.3f}",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        str(out_mp4), "-loglevel", "error",
    ])


def _prepare_video_clip_16x9(vid_path: Path, out_mp4: Path, dur: float, motion_idx: int, source_start: float = 0) -> None:
    """Chuyển đổi clip video thật sang 1920x1080 60fps toàn màn hình."""
    require_video_range(vid_path, source_start, dur)
    zoom = 1.04 + (motion_idx % 2) * 0.04
    vf = (
        "scale=1920:1080:force_original_aspect_ratio=increase,"
        "crop=1920:1080,"
        f"scale=iw*{zoom:.2f}:ih*{zoom:.2f},"
        "crop=1920:1080,"
        "eq=contrast=1.05:saturation=1.10,"
        "fps=60,format=yuv420p"
    )
    vf += "," + reframe_filter(1920, 1080, dur, interval=6)
    _run([
        "ffmpeg", "-y",
        "-ss", str(source_start), "-i", str(vid_path),
        "-t", f"{dur:.3f}",
        "-vf", vf,
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        str(out_mp4), "-loglevel", "error",
    ])


def _load_vbee_cfg() -> Dict[str, Any]:
    for p in (
        ROOT / "brains" / "Brain Default" / "_archived_skills" / "nova-recruitment-video" / "vbee_config.json",
        ROOT / "brains" / "Brain Default" / "skills" / "nova-recruitment-video" / "vbee_config.json",
        ROOT / "server" / "vbee_config.json",
    ):
        if p.exists():
            try:
                cfg = json.loads(p.read_text(encoding="utf-8"))
                if cfg.get("app_id") and cfg.get("token"):
                    return cfg
            except Exception:
                pass
    return {}


def _gen_vbee_tts_line(text: str, out_mp3: Path, speed_rate: str = "1.08") -> bool:
    cfg = _load_vbee_cfg()
    app_id = cfg.get("app_id") or os.environ.get("VBEE_APP_ID", "")
    token = cfg.get("token") or os.environ.get("VBEE_TOKEN", "")
    if not app_id or not token:
        return False
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "NovaDocBuilder/1.0",
    }
    payload = json.dumps({
        "app_id": app_id,
        "response_type": "indirect",
        "input_text": text.strip(),
        "voice_code": cfg.get("voice_code") or "hn_male_manhdung_news_48k-fhg",
        "audio_type": "mp3",
        "bitrate": 128,
        "speed_rate": speed_rate,
        "callback_url": "https://vbee.vn/callback",
    }).encode("utf-8")
    req = urllib.request.Request("https://vbee.vn/api/v1/tts", data=payload, headers=headers, method="POST")
    with opener.open(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    res = data.get("result") if isinstance(data.get("result"), dict) else data
    audio_url = data.get("audio_link") or res.get("audio_link")
    req_id = data.get("request_id") or res.get("request_id")
    if not audio_url and req_id:
        poll_url = f"https://vbee.vn/api/v1/tts/{req_id}"
        for _ in range(30):
            time.sleep(1.0)
            preq = urllib.request.Request(poll_url, headers=headers, method="GET")
            with opener.open(preq, timeout=20) as presp:
                pdata = json.loads(presp.read().decode("utf-8"))
            pres = pdata.get("result") if isinstance(pdata.get("result"), dict) else pdata
            st = str(pres.get("status") or "").upper()
            if st in ("SUCCESS", "DONE", "COMPLETED"):
                audio_url = pres.get("audio_link") or pdata.get("audio_link")
                if audio_url:
                    break
            elif st in ("FAILED", "ERROR"):
                raise RuntimeError(f"Vbee failed: {pdata}")
    if not audio_url:
        raise RuntimeError(f"Vbee no audio_link: {data}")
    with opener.open(audio_url, timeout=30) as aresp:
        out_mp3.write_bytes(aresp.read())
    return out_mp3.exists() and out_mp3.stat().st_size > 1000


async def _gen_edge_line(text: str, out_mp3: Path, voice: str) -> None:
    comm = edge_tts.Communicate(text, voice, rate=RATE)
    await asyncio.wait_for(comm.save(str(out_mp3)), timeout=20)


def _gen_tts_line_best(text: str, out_mp3: Path) -> None:
    # Owner preference: free E-drive offline voice before network services.
    try:
        from nova_free_tts import synthesize
        if synthesize(text, out_mp3):
            return
    except Exception as exc:
        print(f"[WARN] Local free TTS unavailable: {type(exc).__name__}", flush=True)
    try:
        if _gen_vbee_tts_line(text, out_mp3):
            return
    except Exception as exc:
        print(f"[WARN] Vbee fallback to Edge TTS: {exc}", flush=True)
    last_err: Optional[Exception] = None
    for i in range(4):
        v = VOICE if i < 2 else "vi-VN-HoaiMyNeural"
        try:
            asyncio.run(_gen_edge_line(text, out_mp3, v))
            if out_mp3.exists() and out_mp3.stat().st_size > 500:
                return
        except Exception as exc:
            last_err = exc
            time.sleep(2)
    try:
        from gtts import gTTS
        gTTS(text=text, lang="vi").save(str(out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 500:
            return
    except Exception as exc:
        last_err = exc
    raise RuntimeError(f"All TTS failed: {last_err}")


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _wrap_vi(text: str, max_chars: int = 30) -> str:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        if sum(len(x) for x in cur) + len(cur) + len(w) <= max_chars:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return r"\\N".join(lines)


def _prepare_image_clip(img_path: Path, out_mp4: Path, dur: float, motion_idx: int) -> None:
    """Biến ảnh tư liệu thật thành đoạn video 1080x1920 60fps chuyển động Ken Burns mượt."""
    if not 0 < dur <= 6: raise MediaQualityError("Still detail duration must be within 6 seconds.")
    frames = max(60, int(round(dur * 60)))
    # Alternate zoom-in, pan-left-to-right, zoom-out-gentle
    mode = motion_idx % 3
    if mode == 0:
        z_expr = "min(1.16,1.0+0.14*(on/{f}))".format(f=frames)
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif mode == 1:
        z_expr = "1.14"
        x_expr = "(iw-iw/zoom)*(on/{f})".format(f=frames)
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        z_expr = "max(1.0,1.15-0.14*(on/{f}))".format(f=frames)
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    # First normalize photo to cover 1242x2208 so zoompan has crisp pixels & correct 9:16 aspect
    vf = (
        "scale=1242:2208:force_original_aspect_ratio=increase,"
        "crop=1242:2208,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s=1080x1920:fps=60,"
        "eq=contrast=1.06:saturation=1.10,"
        "format=yuv420p"
    )
    _run([
        "ffmpeg", "-y", "-i", str(img_path),
        "-vf", vf,
        "-t", f"{dur:.3f}",
        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        str(out_mp4), "-loglevel", "error",
    ])


def _prepare_video_clip(vid_path: Path, out_mp4: Path, dur: float, motion_idx: int, source_start: float = 0) -> None:
    """Cắt và chuyển đổi clip video thật sang 1080x1920 60fps toàn màn hình (không viền mờ xấu)."""
    require_video_range(vid_path, source_start, dur)
    zoom = 1.04 + (motion_idx % 2) * 0.04
    vf = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,"
        f"scale=iw*{zoom:.2f}:ih*{zoom:.2f},"
        f"crop=1080:1920,"
        "eq=contrast=1.06:saturation=1.12,"
        "fps=60,format=yuv420p"
    )
    vf += "," + reframe_filter(1080, 1920, dur, interval=3.5)
    _run([
        "ffmpeg", "-y",
        "-ss", str(source_start), "-i", str(vid_path),
        "-t", f"{dur:.3f}",
        "-vf", vf,
        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        str(out_mp4), "-loglevel", "error",
    ])


def select_bgm_for_content(
    title: str = "",
    desc: str = "",
    body_text: str = "",
    brand_label: str = "",
    requested_bgm: str = "auto",
) -> Path:
    """Chọn nhạc nền phù hợp nhất với chủ đề & sắc thái nội dung từ kho BGM."""
    bgm_dir = AUDIO_ASSETS / "bgm"
    req = (requested_bgm or "").strip()
    if req and req.lower() != "auto":
        cand = Path(req) if Path(req).is_absolute() else (bgm_dir / req)
        if cand.exists():
            return cand

    blob = f" {title} {desc} {body_text} ".lower()
    brand = (brand_label or "").upper()

    def _hits(kws: tuple[str, ...]) -> int:
        return sum(1 for k in kws if k in blob)

    heartfelt_kw = (
        "cứu sống", "giải cứu", "mèo con", "chú chó", "cá voi", "em bé",
        "tình người", "nhân văn", "kỳ diệu", "cảm động", "ấm lòng", "hồi sinh",
    )
    survival_kw = (
        "sạt lở", "lũ quét", "lốc xoáy", "hỏa hoạn", "nhà cháy", "co giật",
        "bất tỉnh", "rơi tự do", "sinh tử", "tử thần", "tai nạn", "đổ sập",
        "thót tim", "kinh hoàng", "camera an ninh", "camera hành trình",
        "camera mũ bảo hiểm", "truy bắt", "đột kích", "cá mập", "vụ #",
    )
    breaking_kw = (
        "hủy diệt", "địa chấn", "derby", "đại chiến", "phút bù giờ", "bùng nổ",
        "trảm", "cú sốc", "bắt tay lịch sử", "60 tỷ", "thâu tóm", "cảnh báo khẩn",
        "chấn động", "vùi dập", "đại tiệc", "lội ngược dòng",
    )
    tech_kw = (
        "openai", "chatgpt", "gemini", "grok", "claude", "ai ", "trí tuệ nhân tạo",
        "robot", "chip", "lượng tử", "phần mềm", "công nghệ", "spacex", "tên lửa",
        "đám mây", "app ", "iphone", "apple", "google", "youtube", "tự trị",
    )
    ranking_kw = (
        "top ", "xếp hạng", "so sánh", "kỷ lục", "nhất hành tinh", "nhất thế giới",
        "đắt nhất", "lớn nhất", "nhanh nhất", "giàu nhất", "kỳ lạ nhất",
    )
    mystery_kw = (
        "bí ẩn", "cổ đại", "khảo cổ", "kim tự tháp", "nam cực", "rãnh mariana",
        "điểm nemo", "vũ trụ", "hành tinh", "đại dương", "quái vật", "không đóng băng",
        "mất tích", "lời giải", "tảng đá",
    )

    h_heart = _hits(heartfelt_kw)
    h_surv = _hits(survival_kw)
    h_brk = _hits(breaking_kw)
    h_tech = _hits(tech_kw)
    h_rank = _hits(ranking_kw)
    h_myst = _hits(mystery_kw)

    chosen = "investigative_mystery.mp3"
    if h_heart >= 1:
        chosen = "social_heartfelt.mp3"
    elif "CAMERA SỰ THẬT" in brand or "SINH TỒN" in brand:
        if h_surv >= 1:
            chosen = "crime_hitman.mp3"
        elif h_brk >= 1:
            chosen = "breaking_volatile.mp3"
        else:
            chosen = "crime_hitman.mp3"
    elif "L&A SPORT" in brand or "BÓNG ĐÁ" in brand:
        chosen = "breaking_volatile.mp3" if h_brk >= 1 else "general_broadcast.mp3"
    elif "NHỊP CÔNG NGHỆ" in brand:
        if h_brk >= 2 and h_tech <= 2:
            chosen = "breaking_volatile.mp3"
        elif h_myst >= 2 and h_tech <= 1:
            chosen = "investigative_mystery.mp3"
        else:
            chosen = "tech_live.mp3"
    else:
        scores = {
            "investigative_mystery.mp3": h_myst * 2,
            "general_broadcast.mp3": h_rank * 3,
            "tech_live.mp3": h_tech * 2,
            "crime_hitman.mp3": h_surv * 2,
            "breaking_volatile.mp3": h_brk * 2,
            "social_heartfelt.mp3": h_heart * 4,
        }
        best_name = max(scores, key=lambda k: scores[k])
        if scores[best_name] > 0:
            chosen = best_name

    cand = bgm_dir / chosen
    return cand if cand.exists() else DEFAULT_BGM


def build_audio_mix_filter(
    total_dur: float,
    bgm_vol: float,
    sfx_events: List[tuple[int, Path]],
    voice_delay_ms: int = 0,
    sfx_vol: float = 0.30,
    max_sfx: int = 20,
) -> tuple[List[str], List[str]]:
    """Tạo bộ lọc mix Voice + BGM (chuẩn hóa + giảm dải trung + voice ducking) + SFX -> -14 LUFS."""
    fade_out_d = min(0.8, max(0.2, total_dur * 0.12))
    fade_out_st = max(0.0, total_dur - fade_out_d)

    v_prefix = f"adelay={voice_delay_ms}|{voice_delay_ms}," if voice_delay_ms > 0 else ""
    filters = [
        f"[1:a]{v_prefix}volume=1.08,asplit=2[v][v_sc]",
        (
            f"[2:a]atrim=0:{total_dur:.3f},dynaudnorm=f=150:g=15,"
            f"equalizer=f=2600:t=q:w=1.4:g=-3.5,"
            f"afade=t=in:st=0:d=0.60,afade=t=out:st={fade_out_st:.3f}:d={fade_out_d:.3f},"
            f"volume={bgm_vol:.3f}[bgm_raw]"
        ),
        "[bgm_raw][v_sc]sidechaincompress=threshold=0.025:ratio=3.2:attack=25:release=260[bgm]",
    ]
    mix_labels = ["[v]", "[bgm]"]
    sfx_inputs: List[str] = []
    idx_in = 3
    for j, (ms, sfx_path) in enumerate(sfx_events[:max_sfx]):
        if not sfx_path.exists():
            continue
        sfx_inputs.extend(["-i", str(sfx_path)])
        delay_part = f"adelay={ms}|{ms}," if ms > 0 else ""
        filters.append(f"[{idx_in}:a]{delay_part}volume={sfx_vol:.2f}[s{j}]")
        mix_labels.append(f"[s{j}]")
        idx_in += 1

    filters.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )
    return sfx_inputs, filters


def _extract_best_hero_frame(video_paths: List[Path], work_dir: Path, max_candidates: int = 8) -> Optional[Path]:
    """Trích xuất khung hình sắc nét và tương phản tốt nhất từ các đoạn video gốc."""
    best_path: Optional[Path] = None
    best_score = -1.0
    cand_list = [p for p in video_paths if p and p.exists()][:max_candidates]
    for i, vp in enumerate(cand_list):
        try:
            dur = max(1.0, _probe_duration(vp))
            jpg_p = work_dir / f"hero_cand_{i:02d}.jpg"
            _run([
                "ffmpeg", "-y",
                "-ss", f"{dur * 0.42:.2f}",
                "-i", str(vp),
                "-frames:v", "1", "-q:v", "2",
                str(jpg_p), "-loglevel", "error",
            ], timeout=20)
            if not jpg_p.exists():
                continue
            with Image.open(jpg_p) as im:
                gray = im.convert("L")
                st = ImageStat.Stat(gray)
                if st.mean[0] < 26.0 or st.mean[0] > 235.0:
                    continue
                edge_st = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES))
                score = st.stddev[0] * 0.65 + edge_st.stddev[0] * 1.15
                if score > best_score:
                    best_score = score
                    best_path = jpg_p
        except Exception:
            continue
    return best_path


def _extract_thumb_badge(title: str, tag: str = "") -> str:
    """Rút gọn nhãn nổi bật cho thumbnail (vd TOP 5, 6 KHOẢNH KHẮC) nếu có trong tiêu đề."""
    m = re.search(r"\b(TOP\s*\d+|\d+\s*KHOẢNH KHẮC|\d+\s*SỰ THẬT|\d+\s*BÍ ẨN)\b", (title or "").upper())
    if m:
        return m.group(1)
    clean_tag = (tag or "").strip().upper()
    if clean_tag and len(clean_tag) <= 26:
        return clean_tag
    return ""


def generate_long_thumbnail(
    hero_img_path: Path,
    out_thumb: Path,
    title: str,
    brand_label: str,
    tag: str = "",
    accent_hex: str = "#FFD43B",
) -> Path:
    """Tạo thumbnail 1280x720 độ tương phản cao, chữ lớn dễ đọc trên điện thoại."""
    TW, TH = 1280, 720
    with Image.open(hero_img_path) as raw_im:
        base = ImageOps.fit(raw_im.convert("RGB"), (TW, TH), method=Image.Resampling.LANCZOS)
    base = ImageEnhance.Contrast(base).enhance(1.14)
    base = ImageEnhance.Color(base).enhance(1.18)
    base = ImageEnhance.Sharpness(base).enhance(1.16)

    canvas = base.convert("RGBA")

    # Left directional dark scrim (strong on left 60%, preserves hero subject on right)
    left_scrim = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(left_scrim)
    fade_x_end = int(TW * 0.72)
    for x in range(fade_x_end):
        t = 1.0 - (x / float(fade_x_end))
        alpha = int(228 * (t ** 1.15))
        ldraw.line([(x, 0), (x, TH)], fill=(6, 9, 15, alpha))

    # Bottom subtle vignette (separate layer so it never overwrites left scrim alpha)
    bot_scrim = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bot_scrim)
    for y in range(int(TH * 0.65), TH):
        t = (y - int(TH * 0.65)) / float(TH - int(TH * 0.65))
        alpha = int(175 * (t ** 1.35))
        bdraw.line([(0, y), (TW, y)], fill=(6, 9, 15, alpha))

    canvas = Image.alpha_composite(canvas, left_scrim)
    canvas = Image.alpha_composite(canvas, bot_scrim)
    draw = ImageDraw.Draw(canvas)

    ah = accent_hex.lstrip("#")
    accent_rgb = tuple(int(ah[i : i + 2], 16) for i in (0, 2, 4))

    # Top-left accent bar + brand & pill badge
    f_brand = _load_font(FONT_BOLD, 28)
    draw.rectangle([(56, 52), (66, 90)], fill=(*accent_rgb, 255))
    draw.text((82, 54), brand_label.upper(), font=f_brand, fill=(255, 255, 255, 240))

    badge = _extract_thumb_badge(title, tag)
    if badge:
        f_badge = _load_font(FONT_BLACK, 34)
        bw = draw.textbbox((0, 0), badge, font=f_badge)[2] + 40
        by = 122
        draw.rounded_rectangle([(56, by), (56 + bw, by + 56)], radius=10, fill=(*accent_rgb, 255))
        draw.text((76, by + 9), badge, font=f_badge, fill=(10, 12, 18, 255))
        headline_y = 204
    else:
        headline_y = 148

    # High-CTR headline (2-3 bold lines, white + accent highlight)
    clean_title = re.sub(r"\s*#Shorts\b", "", title or "", flags=re.I).strip().upper()
    if badge and clean_title.startswith(badge):
        rest = clean_title[len(badge):].strip(" :-•")
        if len(rest) >= 12:
            clean_title = rest
    max_text_w = 790
    chosen_font = _load_font(FONT_BLACK, 60)
    wrapped: List[str] = []
    for fsize in (74, 66, 60, 54):
        f_try = _load_font(FONT_BLACK, fsize)
        cand_lines = _wrap_lines_px(draw, clean_title, f_try, max_text_w)
        if len(cand_lines) <= 3:
            chosen_font = f_try
            wrapped = cand_lines
            break
    if not wrapped:
        wrapped = _wrap_lines_px(draw, clean_title, chosen_font, max_text_w)[:3]

    line_step = int(chosen_font.size * 1.18)
    total_h = len(wrapped) * line_step
    if headline_y + total_h > TH - 48:
        headline_y = max(120, TH - 48 - total_h)

    for idx, ln in enumerate(wrapped):
        fill_col = (255, 255, 255, 255) if idx == 0 else (*accent_rgb, 255)
        draw.text(
            (56 + 4, headline_y + 5),
            ln,
            font=chosen_font,
            fill=(0, 0, 0, 210),
        )
        draw.text(
            (56, headline_y),
            ln,
            font=chosen_font,
            fill=fill_col,
            stroke_width=4,
            stroke_fill=(8, 10, 16, 240),
        )
        headline_y += line_step

    out_thumb.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_thumb, format="JPEG", quality=94)
    return out_thumb


def generate_shorts_cover(
    hero_img_path: Path,
    out_thumb: Path,
    hook_line1: str,
    hook_line2: str,
    brand_label: str,
    accent_hex: str = "#FFD43B",
) -> Path:
    """Tạo khung bìa Shorts 1080x1920 sắc nét (làm Frame 0 & ảnh bìa) chữ lớn dễ đọc trên lưới kênh."""
    with Image.open(hero_img_path) as raw_im:
        base = ImageOps.fit(raw_im.convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
    base = ImageEnhance.Contrast(base).enhance(1.13)
    base = ImageEnhance.Color(base).enhance(1.18)
    base = ImageEnhance.Sharpness(base).enhance(1.16)

    canvas = base.convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Strong upper-center dark gradient so cover headline pops at grid thumbnail scale
    for y in range(1060):
        t = 1.0 - (y / 1060.0)
        alpha = int(225 * (t ** 1.15))
        odraw.line([(0, y), (W, y)], fill=(6, 8, 14, alpha))
    for y in range(1480, H):
        t = (y - 1480) / float(H - 1480)
        alpha = int(185 * (t ** 1.3))
        odraw.line([(0, y), (W, y)], fill=(6, 8, 14, alpha))

    canvas = Image.alpha_composite(canvas, overlay)
    draw = ImageDraw.Draw(canvas)

    ah = accent_hex.lstrip("#")
    accent_rgb = tuple(int(ah[i : i + 2], 16) for i in (0, 2, 4))

    # Top brand tag
    f_brand = _load_font(FONT_BOLD, 30)
    draw.rectangle([(64, 184), (74, 222)], fill=(*accent_rgb, 255))
    draw.text((90, 186), brand_label.upper(), font=f_brand, fill=(255, 255, 255, 240))

    # Big cover headline in upper-middle safe zone (clear of Shorts top/bottom/right buttons)
    y_cur = 258
    for idx, raw_line in enumerate([hook_line1, hook_line2]):
        txt = (raw_line or "").strip().upper()
        if not txt:
            continue
        f_cov = _load_font(FONT_BLACK, 58)
        lines: List[str] = []
        sizes = (70, 62, 54) if idx == 0 else (76, 66, 58)
        for sz in sizes:
            f_try = _load_font(FONT_BLACK, sz)
            cand = _wrap_lines_px(draw, txt, f_try, W - 128)
            if len(cand) <= 1 or (len(cand) == 2 and len(cand[-1]) >= 8):
                f_cov = f_try
                lines = cand[:2]
                break
        if not lines:
            lines = _wrap_lines_px(draw, txt, f_cov, W - 128)[:2]
        fill_col = (255, 255, 255, 255) if idx == 0 else (*accent_rgb, 255)
        step = int(f_cov.size * 1.18)
        for ln in lines:
            draw.text((64 + 4, y_cur + 5), ln, font=f_cov, fill=(0, 0, 0, 210))
            draw.text(
                (64, y_cur),
                ln,
                font=f_cov,
                fill=fill_col,
                stroke_width=5,
                stroke_fill=(6, 8, 14, 240),
            )
            y_cur += step
        y_cur += 10

    out_thumb.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_thumb, format="JPEG", quality=94)
    return out_thumb


@motion_builder('documentary_short')
def build_doc_short(spec: Dict[str, Any], out_dir: Path = OUT_DIR) -> Path:
    """
    spec schema:
      slug: str (vd "shorts-2026-12-06-1")
      yt_title: str
      yt_desc: str
      hook_line1: str
      hook_line2: str
      accent_hex: str (default "#FFD43B")
      bgm_name: str (optional, default "investigative_mystery.mp3")
      beats: list of {
          "text": str (lời đọc cho beat này),
          "tag": str (vd "#3 • SACSAYHUAMÁN"),
          "caption": str (mô tả nhỏ 1 dòng dưới tag, optional),
          "yt_query": str (từ khóa tìm video clip thật trên yt-dlp, optional),
          "yt_id": str (id video YouTube cụ thể nếu có, optional),
          "yt_start": int (giây bắt đầu cắt clip, default 15),
          "img_query": str (từ khóa tìm ảnh tư liệu Wikimedia Commons, fallback/bổ sung),
          "img_index": int (chỉ số ảnh kết quả Wikimedia, default 0),
          "local_media": str (đường dẫn ảnh/video có sẵn nếu có, optional),
      }
    """
    slug = spec["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "build_tmp" / f"doc_{slug}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    reset_usage(work)

    beats: List[Dict[str, Any]] = spec["beats"]
    tts_fn = current_tts_provider() or _gen_tts_line_best
    accent_hex = spec.get("accent_hex", "#FFD43B")

    # 1. Generate per-beat Vbee (or Edge TTS fallback) & measure exact durations
    voice_parts: List[Path] = []
    durations: List[float] = []
    for i, b in enumerate(beats):
        mp3_p = work / f"tts_{i:02d}.mp3"
        tts_fn(b["text"], mp3_p)
        dur = _probe_duration(mp3_p) + 0.16
        wav_p = work / f"tts_{i:02d}.wav"
        _run([
            "ffmpeg", "-y", "-i", str(mp3_p),
            "-af", f"apad=whole_dur={dur:.3f}",
            "-ar", "48000", "-ac", "2",
            str(wav_p), "-loglevel", "error",
        ])
        voice_parts.append(wav_p)
        durations.append(dur)

    total_dur = sum(durations)
    voice_concat = work / "voice_concat.txt"
    voice_concat.write_text("\n".join(f"file '{p.as_posix()}'" for p in voice_parts), encoding="utf-8")
    voice_all = work / "voice_all.wav"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(voice_concat), "-c", "copy", str(voice_all), "-loglevel", "error"])

    # 2. Fetch real footage/photos and render 60fps clips + overlay per beat
    base_segs: List[Path] = []
    beat_mp4s: List[Path] = []
    sfx_events: List[tuple[int, Path]] = [(0, SFX_IMPACT)]
    cursor = 0.0
    brand_label = spec.get("brand_label", "GIẢI MÃ & XẾP HẠNG 60S")
    watermark = spec.get("watermark", "@GiaiMaXepHang60s")
    for i, (b, dur) in enumerate(zip(beats, durations)):
        base_seg = _prepare_beat_media(b, work, i, dur, is_16x9=False)
        base_segs.append(base_seg)

        ov_png = work / f"ov_{i:02d}.png"
        _render_editorial_overlay(
            out_png=ov_png,
            hook_line1=spec["hook_line1"],
            hook_line2=spec["hook_line2"],
            scene_tag=b.get("tag", ""),
            scene_caption=b.get("caption", ""),
            accent_hex=accent_hex,
            brand_label=brand_label,
            watermark=watermark,
        )

        beat_out = work / f"beat_{i:02d}.mp4"
        _run([
            "ffmpeg", "-y",
            "-i", str(base_seg),
            "-i", str(ov_png),
            "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
            "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", "60",
            str(beat_out), "-loglevel", "error",
        ])
        beat_mp4s.append(beat_out)
        if i > 0 and b.get("tag") != beats[i - 1].get("tag"):
            sfx_events.append((int(cursor * 1000), SFX_WHOOSH if i < len(beats) - 1 else SFX_IMPACT))
        cursor += dur

    # 2b. Build high-CTR Shorts cover image & prepend 0.22s Frame-0 cover beat
    validate_visual_mix(work)
    out_thumb = out_dir / f"{slug}-thumb.jpg"
    hero_jpg = _extract_best_hero_frame(base_segs, work)
    cover_delay_s = 0.0
    concat_parts: List[Path] = list(beat_mp4s)
    if hero_jpg:
        generate_shorts_cover(
            hero_img_path=hero_jpg,
            out_thumb=out_thumb,
            hook_line1=spec["hook_line1"],
            hook_line2=spec["hook_line2"],
            brand_label=brand_label,
            accent_hex=accent_hex,
        )
        cover_mp4 = work / "cover_00.mp4"
        _run([
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(out_thumb),
            "-t", "0.22",
            "-vf", "scale=1080:1920,fps=60,format=yuv420p",
            "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            str(cover_mp4), "-loglevel", "error",
        ])
        if cover_mp4.exists() and cover_mp4.stat().st_size > 10_000:
            cover_delay_s = 0.22
            concat_parts = [cover_mp4] + beat_mp4s

    delay_ms = int(round(cover_delay_s * 1000))
    shifted_sfx = [(ms if ms == 0 else ms + delay_ms, p) for ms, p in sfx_events]
    final_dur = total_dur + cover_delay_s

    # 3. Concat beats
    vid_concat = work / "vid_concat.txt"
    vid_concat.write_text("\n".join(f"file '{p.as_posix()}'" for p in concat_parts), encoding="utf-8")
    merged_v = work / "merged_v.mp4"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vid_concat), "-c", "copy", str(merged_v), "-loglevel", "error"])

    # 4. Build clean ASS subtitles (no white box! Delayed past Frame-0 cover)
    ass_path = work / "subs.ass"
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Sub,Be Vietnam Pro Bold,52,&H00FFFFFF,&H0000D4FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,1,4,2,2,64,64,335,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    t_cur = cover_delay_s
    for b, dur in zip(beats, durations):
        t_end = t_cur + dur
        for cs, ce, wrapped in _split_sub_cues(b["text"], t_cur, t_end - 0.04, max_chars=32):
            ass_lines.append(f"Dialogue: 0,{_fmt_ass_time(cs)},{_fmt_ass_time(ce)},Sub,,0,0,0,,{wrapped}")
        t_cur = t_end
    ass_path.write_text("\n".join(ass_lines), encoding="utf-8")

    # 5. Content-aware BGM + ducked audio mix (-14 LUFS) + metadata strip
    all_text = " ".join(str(b.get("text") or "") for b in beats)
    bgm_file = select_bgm_for_content(
        title=spec.get("yt_title", ""),
        desc=spec.get("yt_desc", ""),
        body_text=all_text,
        brand_label=brand_label,
        requested_bgm=spec.get("bgm_name", "auto"),
    )

    ass_esc = ass_path.as_posix().replace(":", r"\:")
    fonts_esc = FONT_DIR.as_posix().replace(":", r"\:")

    inputs = ["-i", str(merged_v), "-i", str(voice_all), "-stream_loop", "-1", "-i", str(bgm_file)]
    sfx_inputs, filters = build_audio_mix_filter(
        total_dur=final_dur,
        bgm_vol=0.17,
        sfx_events=shifted_sfx,
        voice_delay_ms=delay_ms,
        sfx_vol=0.32,
        max_sfx=6,
    )
    inputs.extend(sfx_inputs)

    out_mp4 = out_dir / f"{slug}.mp4"
    out_json = out_dir / f"{slug}.json"
    _run([
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-vf", f"ass='{ass_esc}':fontsdir='{fonts_esc}',format=yuv420p",
        "-map", "0:v", "-map", "[aout]",
        "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-r", "60",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-t", f"{final_dur:.3f}",
        str(out_mp4),
        "-loglevel", "error",
    ], timeout=240)

    meta_payload: Dict[str, Any] = {
        "title": spec["yt_title"],
        "description": spec["yt_desc"],
        "bgm": bgm_file.name,
    }
    if out_thumb.exists():
        meta_payload["thumbnail"] = str(out_thumb)
    out_json.write_text(
        json.dumps(meta_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"BUILT_DOC_SHORT: {out_mp4.name} | {final_dur:.2f}s | bgm={bgm_file.name} | thumb={out_thumb.exists()} | {out_mp4.stat().st_size} bytes")
    if (work / "visual-plan.json").exists():
        shutil.copyfile(work / "visual-plan.json", out_mp4.with_suffix(".visual-plan.json"))
    return out_mp4


def _fmt_yt_chapter_time(sec: float) -> str:
    sec_i = max(0, int(round(sec)))
    h, rem = divmod(sec_i, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def _split_sub_cues(text: str, start: float, end: float, max_chars: int = 72):
    return subtitle_cues(text, start, end, max_words=7, max_chars=max_chars)


@motion_builder('documentary_long')
def build_doc_long(spec: Dict[str, Any], out_dir: Path = OUT_DIR) -> Path:
    """Dựng video phóng sự 16:9 (1920x1080, 60fps) bằng clip video thật & ảnh tư liệu thật."""
    slug = spec["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "build_tmp" / f"doc_{slug}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    reset_usage(work)

    beats: List[Dict[str, Any]] = spec["beats"]
    tts_fn = current_tts_provider() or _gen_tts_line_best
    default_accent = spec.get("accent_hex", "#00E5FF")
    brand_label = spec.get("brand_label", "NHỊP CÔNG NGHỆ 60S")
    watermark = spec.get("watermark", "@NhipCongNghe60s")

    def _build_tts_item(idx_b: tuple[int, Dict[str, Any]]) -> tuple[int, Path, float]:
        i, b = idx_b
        mp3_p = work / f"tts_{i:02d}.mp3"
        tts_fn(b["text"], mp3_p)
        dur = _probe_duration(mp3_p) + 0.18
        wav_p = work / f"tts_{i:02d}.wav"
        _run([
            "ffmpeg", "-y", "-i", str(mp3_p),
            "-af", f"apad=whole_dur={dur:.3f}",
            "-ar", "48000", "-ac", "2",
            str(wav_p), "-loglevel", "error",
        ])
        return i, wav_p, dur

    voice_parts: List[Optional[Path]] = [None] * len(beats)
    durations: List[float] = [0.0] * len(beats)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, wav_p, dur in pool.map(_build_tts_item, enumerate(beats)):
            voice_parts[i] = wav_p
            durations[i] = dur

    total_dur = sum(durations)
    voice_concat = work / "voice_concat.txt"
    voice_concat.write_text("\n".join(f"file '{p.as_posix()}'" for p in voice_parts if p), encoding="utf-8")
    voice_all = work / "voice_all.wav"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(voice_concat), "-c", "copy", str(voice_all), "-loglevel", "error"])

    def _build_beat_video(idx_item: tuple[int, Dict[str, Any], float]) -> tuple[int, Path, Path]:
        i, b, dur = idx_item
        base_seg = _prepare_beat_media(b, work, i, dur, is_16x9=True)
        ov_png = work / f"ov_{i:02d}.png"
        _render_editorial_overlay_16x9(
            out_png=ov_png,
            scene_tag=b.get("tag", ""),
            scene_title=b.get("title", ""),
            scene_caption=b.get("caption", ""),
            accent_hex=b.get("accent_hex") or default_accent,
            brand_label=brand_label,
            watermark=watermark,
        )
        beat_out = work / f"beat_{i:02d}.mp4"
        _run([
            "ffmpeg", "-y",
            "-i", str(base_seg),
            "-i", str(ov_png),
            "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
            "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-r", "60",
            str(beat_out), "-loglevel", "error",
        ])
        return i, base_seg, beat_out

    base_segs: List[Optional[Path]] = [None] * len(beats)
    beat_mp4s: List[Optional[Path]] = [None] * len(beats)
    with ThreadPoolExecutor(max_workers=4) as pool:
        items = [(i, b, dur) for i, (b, dur) in enumerate(zip(beats, durations))]
        for i, base_seg, beat_out in pool.map(_build_beat_video, items):
            base_segs[i] = base_seg
            beat_mp4s[i] = beat_out

    validate_visual_mix(work)
    out_thumb = out_dir / f"{slug}-thumb.jpg"
    hero_jpg = _extract_best_hero_frame([p for p in base_segs if p], work)
    if hero_jpg:
        generate_long_thumbnail(
            hero_img_path=hero_jpg,
            out_thumb=out_thumb,
            title=spec.get("thumb_title") or spec["yt_title"],
            brand_label=brand_label,
            tag=beats[0].get("tag", "") if beats else "",
            accent_hex=default_accent,
        )

    sfx_events: List[tuple[int, Path]] = [(0, SFX_IMPACT)]
    chapter_lines: List[str] = []
    seen_chapters: set[str] = set()
    cursor = 0.0
    for i, (b, dur) in enumerate(zip(beats, durations)):
        ch_name = str(b.get("chapter") or "").strip()
        if ch_name and ch_name not in seen_chapters:
            seen_chapters.add(ch_name)
            ts_str = "00:00" if i == 0 else _fmt_yt_chapter_time(cursor)
            chapter_lines.append(f"{ts_str} {ch_name}")
        if i > 0 and b.get("tag") != beats[i - 1].get("tag"):
            sfx_events.append((int(cursor * 1000), SFX_WHOOSH))
        cursor += dur

    vid_concat = work / "vid_concat.txt"
    vid_concat.write_text("\n".join(f"file '{p.as_posix()}'" for p in beat_mp4s if p), encoding="utf-8")
    merged_v = work / "merged_v.mp4"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vid_concat), "-c", "copy", str(merged_v), "-loglevel", "error"])

    ass_path = work / "subs.ass"
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Sub,Be Vietnam Pro Bold,40,&H00FFFFFF,&H0000D4FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,1,3,2,2,160,160,36,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    t_cur = 0.0
    for b, dur in zip(beats, durations):
        t_end = t_cur + dur
        for cs, ce, wrapped in _split_sub_cues(b["text"], t_cur, max(t_cur + 0.1, t_end - 0.04), max_chars=74):
            ass_lines.append(f"Dialogue: 0,{_fmt_ass_time(cs)},{_fmt_ass_time(ce)},Sub,,0,0,0,,{wrapped}")
        t_cur = t_end
    ass_path.write_text("\n".join(ass_lines), encoding="utf-8")

    all_text = " ".join(str(b.get("text") or "") for b in beats[:12])
    bgm_file = select_bgm_for_content(
        title=spec.get("yt_title", ""),
        desc=spec.get("yt_desc", ""),
        body_text=all_text,
        brand_label=brand_label,
        requested_bgm=spec.get("bgm_name", "auto"),
    )

    ass_esc = ass_path.as_posix().replace(":", r"\:")
    fonts_esc = FONT_DIR.as_posix().replace(":", r"\:")

    inputs = ["-i", str(merged_v), "-i", str(voice_all), "-stream_loop", "-1", "-i", str(bgm_file)]
    sfx_inputs, filters = build_audio_mix_filter(
        total_dur=total_dur,
        bgm_vol=0.15,
        sfx_events=sfx_events,
        voice_delay_ms=0,
        sfx_vol=0.28,
        max_sfx=20,
    )
    inputs.extend(sfx_inputs)

    out_mp4 = out_dir / f"{slug}.mp4"
    out_json = out_dir / f"{slug}.json"
    _run([
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-vf", f"ass='{ass_esc}':fontsdir='{fonts_esc}',format=yuv420p",
        "-map", "0:v", "-map", "[aout]",
        "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-r", "60",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-t", f"{total_dur:.3f}",
        str(out_mp4),
        "-loglevel", "error",
    ], timeout=1200)

    yt_desc = spec["yt_desc"]
    if "{CHAPTERS}" in yt_desc:
        yt_desc = yt_desc.replace("{CHAPTERS}", "\n".join(chapter_lines))
    elif chapter_lines and "00:00" not in yt_desc:
        yt_desc = yt_desc.rstrip() + "\n\nMục lục:\n" + "\n".join(chapter_lines)

    meta_payload: Dict[str, Any] = {
        "title": spec["yt_title"],
        "description": yt_desc,
        "bgm": bgm_file.name,
    }
    if out_thumb.exists():
        meta_payload["thumbnail"] = str(out_thumb)
    out_json.write_text(
        json.dumps(meta_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"BUILT_DOC_LONG: {out_mp4.name} | {total_dur:.2f}s | bgm={bgm_file.name} | thumb={out_thumb.exists()} | {out_mp4.stat().st_size} bytes")
    if (work / "visual-plan.json").exists():
        shutil.copyfile(work / "visual-plan.json", out_mp4.with_suffix(".visual-plan.json"))
    return out_mp4
