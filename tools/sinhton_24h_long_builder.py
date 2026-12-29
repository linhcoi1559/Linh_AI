#!/usr/bin/env python3
"""
Reusable 16:9 (1920x1080, 60fps, -14 LUFS) Long-form Compilation Builder
cho kênh Camera Sự Thật 24h (@CameraSựThật24h).
- 4 lớp Transformative chống bản quyền: zoom/crop 1.07-1.15x, chỉnh tốc độ nhẹ 0.96-1.08x,
  nâng tương phản/màu sắc điện ảnh, phủ badge tình huống + watermark @CameraSựThật24h + phụ đề Việt + Vbee/Edge TTS + BGM + SFX.
- Tự động tính mốc chương chính xác theo thời lượng thực tế và ghi vào .json.
"""
from __future__ import annotations
from nova_video_motion import motion_builder
from nova_media_quality import reset_usage, require_video_range, validate_visual_mix
from giaima_doc_short_builder import _prepare_beat_media

from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from giaima_doc_short_builder import (  # noqa: E402
    AUDIO_ASSETS,
    FONT_BLACK,
    FONT_BOLD,
    FONT_DIR,
    SFX_IMPACT,
    SFX_WHOOSH,
    _extract_best_hero_frame,
    _fmt_ass_time,
    _fmt_yt_chapter_time,
    _gen_tts_line_best,
    _is_clip_visually_valid,
    _load_font,
    _prepare_image_clip_16x9,
    _probe_duration,
    _run,
    _split_sub_cues,
    _wrap_lines_px,
    build_audio_mix_filter,
    build_doc_short,
    fetch_wikimedia_image,
    fetch_yt_clip,
    generate_long_thumbnail,
    select_bgm_for_content,
)

OUT_DIR = ROOT / "brains" / "Brain Default" / "sinh-ton-24h"
DEFAULT_BGM = AUDIO_ASSETS / "bgm" / "investigative_mystery.mp3"


def _render_sinhton_overlay_16x9(
    out_png: Path,
    case_tag: str,
    case_title: str,
    case_caption: str = "",
    accent_hex: str = "#EF4444",
    watermark: str = "@CameraSựThật24h",
) -> None:
    """Vẽ khung phủ phóng sự sinh tồn 16:9: dải tối trên/dưới + nhãn vụ việc góc trên trái + watermark."""
    W16, H16 = 1920, 1080
    img = Image.new("RGBA", (W16, H16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    for y in range(290):
        alpha = int(200 * ((1.0 - y / 290.0) ** 1.35))
        draw.line([(0, y), (W16, y)], fill=(8, 8, 12, alpha))

    for y in range(810, H16):
        t = (y - 810) / float(H16 - 810)
        alpha = int(215 * (t ** 1.25))
        draw.line([(0, y), (W16, y)], fill=(8, 8, 12, alpha))

    ah = accent_hex.lstrip("#")
    accent_rgb = tuple(int(ah[i : i + 2], 16) for i in (0, 2, 4))

    f_brand = _load_font(FONT_BOLD, 24)
    draw.text((72, 38), "CAMERA SỰ THẬT 24H", font=f_brand, fill=(255, 255, 255, 185))

    f_wm = _load_font(FONT_BOLD, 24)
    wm_bbox = draw.textbbox((0, 0), watermark, font=f_wm)
    wm_w = wm_bbox[2] - wm_bbox[0]
    draw.text((W16 - 72 - wm_w, 38), watermark, font=f_wm, fill=(255, 255, 255, 165))

    base_y = 82
    if case_tag.strip():
        f_tag = _load_font(FONT_BLACK, 26)
        draw.rectangle([(72, base_y + 4), (80, base_y + 32)], fill=(*accent_rgb, 255))
        draw.text((96 + 2, base_y + 2), case_tag.strip().upper(), font=f_tag, fill=(0, 0, 0, 195))
        draw.text((96, base_y), case_tag.strip().upper(), font=f_tag, fill=(*accent_rgb, 255))
        base_y += 40

    if case_title.strip():
        f_title = _load_font(FONT_BLACK, 40)
        for ln in _wrap_lines_px(draw, case_title.strip().upper(), f_title, 1500)[:2]:
            draw.text((72 + 2, base_y + 3), ln, font=f_title, fill=(0, 0, 0, 200))
            draw.text((72, base_y), ln, font=f_title, fill=(255, 255, 255, 250))
            base_y += 48

    if case_caption.strip():
        f_sub = _load_font(FONT_BOLD, 25)
        draw.text((72 + 2, base_y + 4), case_caption.strip(), font=f_sub, fill=(0, 0, 0, 195))
        draw.text((72, base_y + 2), case_caption.strip(), font=f_sub, fill=(220, 226, 236, 230))

    img.save(out_png)


def _transform_survival_clip_16x9(vid_path: Path, out_mp4: Path, dur: float, idx: int) -> None:
    """Biến đổi 4 lớp Transformative sang 1920x1080 60fps: crop/zoom, speed shift, color grade."""
    require_video_range(vid_path, 0, dur)
    zoom = 1.07 + (idx % 3) * 0.04
    pts_mult = 1.0  # Preserve the timing of real events; no speed/loop padding.
    vf = (
        f"setpts={pts_mult:.3f}*PTS,"
        "scale=1920:1080:force_original_aspect_ratio=increase,"
        "crop=1920:1080,"
        f"scale=iw*{zoom:.2f}:ih*{zoom:.2f},"
        "crop=1920:1080,"
        "eq=contrast=1.08:saturation=1.14:brightness=0.01,"
        "fps=60,format=yuv420p"
    )
    _run([
        "ffmpeg", "-y",
        "-i", str(vid_path),
        "-t", f"{dur:.3f}",
        "-vf", vf,
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        str(out_mp4), "-loglevel", "error",
    ])


def _prepare_survival_beat_media(b, work, idx, dur):
    """Use the same range/provenance rules as the documentary and English builders."""
    return _prepare_beat_media(b, work, idx, dur, is_16x9=True)


@motion_builder('survival_long')
def build_sinhton_long(spec: Dict[str, Any], out_dir: Path = OUT_DIR) -> Path:
    """Dựng video dài 16:9 60fps hoàn chỉnh cho Camera Sự Thật 24h."""
    slug = spec["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "build_tmp" / f"sinhton_{slug}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    reset_usage(work)

    beats: List[Dict[str, Any]] = spec["beats"]
    default_accent = spec.get("accent_hex", "#EF4444")
    watermark = spec.get("watermark", "@CameraSựThật24h")

    def _build_tts_item(idx_b: tuple[int, Dict[str, Any]]) -> tuple[int, Path, float]:
        i, b = idx_b
        mp3_p = work / f"tts_{i:02d}.mp3"
        _gen_tts_line_best(b["text"], mp3_p)
        dur = _probe_duration(mp3_p) + 0.20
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
        base_seg = _prepare_survival_beat_media(b, work, i, dur)
        ov_png = work / f"ov_{i:02d}.png"
        _render_sinhton_overlay_16x9(
            out_png=ov_png,
            case_tag=b.get("tag", ""),
            case_title=b.get("title", ""),
            case_caption=b.get("caption", ""),
            accent_hex=b.get("accent_hex") or default_accent,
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
            brand_label="CAMERA SỰ THẬT 24H",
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
            if i > 0:
                sfx_events.append((int(cursor * 1000), SFX_IMPACT))
        elif i > 0 and b.get("tag") != beats[i - 1].get("tag"):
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
        brand_label="CAMERA SỰ THẬT 24H",
        requested_bgm=spec.get("bgm_name", "auto"),
    )

    ass_esc = ass_path.as_posix().replace(":", r"\:")
    fonts_esc = FONT_DIR.as_posix().replace(":", r"\:")

    inputs = ["-i", str(merged_v), "-i", str(voice_all), "-stream_loop", "-1", "-i", str(bgm_file)]
    sfx_inputs, filters = build_audio_mix_filter(
        total_dur=total_dur,
        bgm_vol=0.16,
        sfx_events=sfx_events,
        voice_delay_ms=0,
        sfx_vol=0.30,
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
    ], timeout=1500)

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
    print(f"BUILT_SINHTON_LONG: {out_mp4.name} | {total_dur:.2f}s | bgm={bgm_file.name} | thumb={out_thumb.exists()} | {out_mp4.stat().st_size} bytes")
    if (work / "visual-plan.json").exists():
        shutil.copyfile(work / "visual-plan.json", out_mp4.with_suffix(".visual-plan.json"))
    return out_mp4


@motion_builder('survival_short')
def build_sinhton_short(spec: Dict[str, Any], out_dir: Path = OUT_DIR) -> Path:
    """Dựng 1 YouTube Short 9:16 (1080x1920, 60fps, -14 LUFS) cho Camera Sự Thật 24h."""
    merged = {
        "brand_label": "CAMERA SỰ THẬT 24H",
        "watermark": "@CameraSựThật24h",
        "accent_hex": "#EF4444",
        "bgm_name": "auto",
        **spec,
    }
    return build_doc_short(merged, out_dir=out_dir)
