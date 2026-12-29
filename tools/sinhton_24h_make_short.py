#!/usr/bin/env python3
"""
Dựng 1 YouTube Short cho kênh Camera Sự Thật 24h (1080x1920, 60fps, -14 LUFS)
áp dụng 4 lớp Transformative chống bản quyền.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "brains" / "Brain Default" / "sinh-ton-24h"
TMP_DIR = ROOT / "tmp" / "sinhton_test"
AUDIO_ASSETS = ROOT / ".agents" / "skills" / "form-video-tin-tuc-1" / "assets" / "audio"
FONT_DIR = ROOT / ".agents" / "skills" / "edit-video-dai-youtube" / "fonts"

BGM_PATH = AUDIO_ASSETS / "bgm" / "investigative_mystery.mp3"
SFX_IMPACT = AUDIO_ASSETS / "sfx" / "impact-bass-1.mp3"

VOICE = "vi-VN-NamMinhNeural"
RATE = "+14%"


def _run(cmd: List[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stderr[-1500:]}")
    return res.stdout


def _probe_duration(path: Path) -> float:
    out = _run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]).strip()
    return float(out)


async def _gen_tts_line(text: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE, rate=RATE)
    await comm.save(str(out_mp3))


def _fmt_ass_time(sec: float) -> str:
    if sec < 0:
        sec = 0.0
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _wrap_vi(text: str, max_chars: int = 34) -> str:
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
    return r"\N".join(lines)


def build_short(
    raw_video: Path,
    out_mp4: Path,
    out_json: Path,
    hook_title: str,
    yt_title: str,
    yt_desc: str,
    segments: List[Tuple[float, float, str]],
) -> None:
    work = TMP_DIR / "build"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Sinh TTS từng câu và đo chính xác duration
    tts_files: List[Path] = []
    durations: List[float] = []
    for i, (_, _, text) in enumerate(segments):
        p = work / f"tts_{i:02d}.mp3"
        asyncio.run(_gen_tts_line(text, p))
        dur = _probe_duration(p) + 0.18  # nghỉ nhẹ 0.18s giữa câu
        tts_files.append(p)
        durations.append(dur)

    total_dur = sum(durations)
    print(f"[INFO] Total voiceover duration: {total_dur:.2f}s across {len(segments)} segments")

    # Ghép voiceover thành 1 file wav (thêm pad 0.18s sau mỗi câu)
    voice_parts: List[Path] = []
    for i, (p, dur) in enumerate(zip(tts_files, durations)):
        wav_p = work / f"tts_{i:02d}.wav"
        _run([
            "ffmpeg", "-y", "-i", str(p),
            "-af", f"apad=whole_dur={dur:.3f}",
            "-ar", "48000", "-ac", "2",
            str(wav_p), "-loglevel", "error",
        ])
        voice_parts.append(wav_p)

    voice_concat_txt = work / "voice_concat.txt"
    voice_concat_txt.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in voice_parts),
        encoding="utf-8",
    )
    voice_all = work / "voice_all.wav"
    _run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(voice_concat_txt),
        "-c", "copy", str(voice_all), "-loglevel", "error",
    ])

    # 2. Tạo file phụ đề ASS (gồm Hook header cố định + Watermark + Sub từng câu)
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
        # Sub chính: trắng viền đen đậm ở vùng an toàn dưới (MarginV=340)
        "Style: Sub,Montserrat ExtraBold,54,&H00FFFFFF,&H0000FFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,340,1",
        # Hook tiêu đề trên cùng: vàng rực viền đen, nền hộp đỏ sẫm
        "Style: Hook,Montserrat ExtraBold,64,&H0000D7FF,&H00FFFFFF,&H00000000,&HCC1111AA,-1,0,0,0,100,100,1,0,3,14,0,8,50,50,180,1",
        # Watermark thương hiệu kênh ở dưới tiêu đề
        "Style: Watermark,Montserrat Bold,30,&H88FFFFFF,&H00FFFFFF,&H66000000,&H00000000,-1,0,0,0,100,100,1,0,1,2,1,8,40,40,300,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 2,0:00:00.00,{_fmt_ass_time(total_dur)},Hook,,0,0,0,,{hook_title}",
        f"Dialogue: 1,0:00:00.00,{_fmt_ass_time(total_dur)},Watermark,,0,0,0,,CAMERA SỰ THẬT 24H",
    ]

    t_cur = 0.0
    sfx_times: List[float] = [0.0]
    for i, ((_, _, text), dur) in enumerate(zip(segments, durations)):
        t_end = t_cur + dur
        wrapped = _wrap_vi(text, max_chars=30)
        ass_lines.append(
            f"Dialogue: 3,{_fmt_ass_time(t_cur)},{_fmt_ass_time(t_end - 0.05)},Sub,,0,0,0,,{wrapped}"
        )
        if i == 3:  # mốc giải cứu giật dù
            sfx_times.append(t_cur)
        t_cur = t_end

    ass_path.write_text("\n".join(ass_lines), encoding="utf-8")

    # 3. Cắt từng đoạn video nguồn + biến đổi Transformative (crop 9:16, zoom nhẹ, chỉnh màu, 60fps)
    # Chia các đoạn >5.5s thành 2 sub-clip đổi góc zoom nhẹ để tăng nhịp cắt 3-5s
    clip_parts: List[Path] = []
    part_idx = 0
    for seg_idx, ((src_start, src_end, _), target_dur) in enumerate(zip(segments, durations)):
        src_len = max(1.0, src_end - src_start)
        sub_count = 2 if target_dur > 5.5 and src_len > 4.0 else 1
        for k in range(sub_count):
            sub_target = target_dur / sub_count
            sub_src_start = src_start + (src_len / sub_count) * k
            sub_src_len = src_len / sub_count
            speed_factor = sub_src_len / sub_target
            # Giới hạn tốc độ để hình mượt tự nhiên (0.75x - 1.45x)
            if speed_factor < 0.75 or speed_factor > 1.45:
                pts_mult = 1.0
                src_take = min(sub_src_len, sub_target)
            else:
                pts_mult = sub_target / sub_src_len
                src_take = sub_src_len

            # Đổi nhẹ zoom crop giữa các đoạn (1.06 -> 1.14) để phá fingerprint
            zoom = 1.08 + ((part_idx % 3) * 0.04)
            out_seg = work / f"seg_{part_idx:02d}.mp4"
            vf = (
                f"setpts={pts_mult:.4f}*PTS,"
                f"crop=ih*9/16/{zoom:.2f}:ih/{zoom:.2f}:(iw-ow)/2:(ih-oh)/2,"
                f"scale=1080:1920:flags=lanczos,"
                f"eq=contrast=1.08:saturation=1.14:brightness=0.02,"
                f"fps=60"
            )
            _run([
                "ffmpeg", "-y",
                "-ss", f"{sub_src_start:.2f}",
                "-t", f"{src_take:.2f}",
                "-i", str(raw_video),
                "-vf", vf,
                "-t", f"{sub_target:.3f}",
                "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                str(out_seg), "-loglevel", "error",
            ])
            clip_parts.append(out_seg)
            part_idx += 1

    vid_concat_txt = work / "vid_concat.txt"
    vid_concat_txt.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in clip_parts),
        encoding="utf-8",
    )
    vid_merged = work / "vid_merged.mp4"
    _run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(vid_concat_txt),
        "-c", "copy", str(vid_merged), "-loglevel", "error",
    ])

    # 4. Burn phụ đề ASS + Hook + Watermark và mix âm thanh (Voice + BGM + SFX + Loudnorm -14 LUFS)
    ass_escaped = ass_path.as_posix().replace(":", r"\:")
    fonts_escaped = FONT_DIR.as_posix().replace(":", r"\:")

    # Tạo filter_complex cho audio: voice (0), bgm (1), sfx1 (2), sfx2 (3)
    sfx_delay_1 = int(sfx_times[0] * 1000)
    sfx_delay_2 = int(sfx_times[1] * 1000) if len(sfx_times) > 1 else 15000

    filter_complex = (
        f"[1:a]volume=1.0[v];"
        f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},volume=0.14[bgm];"
        f"[3:a]adelay={sfx_delay_1}|{sfx_delay_1},volume=0.35[s1];"
        f"[4:a]adelay={sfx_delay_2}|{sfx_delay_2},volume=0.38[s2];"
        f"[v][bgm][s1][s2]amix=inputs=4:duration=first:dropout_transition=2,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )

    _run([
        "ffmpeg", "-y",
        "-i", str(vid_merged),
        "-i", str(voice_all),
        "-i", str(BGM_PATH),
        "-i", str(SFX_IMPACT),
        "-i", str(SFX_IMPACT),
        "-vf", f"ass='{ass_escaped}':fontsdir='{fonts_escaped}'",
        "-filter_complex", filter_complex,
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{total_dur:.3f}",
        "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "60",
        "-c:a", "aac", "-b:a", "192k",
        str(out_mp4), "-loglevel", "error",
    ])

    meta = {
        "title": yt_title,
        "description": yt_desc,
    }
    out_json.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Built Short: {out_mp4} ({_probe_duration(out_mp4):.2f}s)")


if __name__ == "__main__":
    raw = TMP_DIR / "raw_sky.mp4"
    out_v = OUT_DIR / "shorts-2026-12-05-1.mp4"
    out_j = OUT_DIR / "shorts-2026-12-05-1.json"

    segs = [
        (14.5, 22.0, "Ở độ cao gần 3.000 mét, người đàn ông này bất ngờ lên cơn co giật và bất tỉnh giữa không trung!"),
        (25.0, 36.0, "Cơ thể anh mất hoàn toàn kiểm soát, xoay tròn dữ dội và lao thẳng xuống mặt đất với tốc độ kinh hoàng."),
        (40.0, 52.0, "Chỉ còn vài chục giây trước khi quá muộn, huấn luyện viên đi cùng lập tức tăng tốc lao theo giữa bầu trời."),
        (58.0, 68.5, "Trong khoảnh khắc sinh tử, anh đã tóm gọn được học viên đang bất tỉnh và kịp thời giật bung dù cứu sống bạn mình."),
        (69.5, 76.5, "Cả hai đáp xuống mặt đất an toàn trong gang tấc. Nếu là bạn, bạn có dám lao theo cứu đồng đội không? Bình luận bên dưới nhé!"),
    ]

    build_short(
        raw_video=raw,
        out_mp4=out_v,
        out_json=out_j,
        hook_title="THOÁT CHẾT Ở ĐỘ CAO 3.000M!",
        yt_title="Bất tỉnh khi nhảy dù ở độ cao 3.000m và pha cứu sống nghẹt thở! #Shorts",
        yt_desc=(
            "Khoảnh khắc sinh tử được camera mũ bảo hiểm ghi lại: một người nhảy dù bất ngờ lên cơn co giật "
            "và bất tỉnh giữa không trung ở độ cao hàng nghìn mét. May mắn huấn luyện viên đi cùng đã lao theo "
            "kịp thời giật dù cứu sống anh trong gang tấc.\n\n"
            "Nếu rơi vào tình huống này, bạn có dám lao theo cứu đồng đội không? Hãy để lại bình luận bên dưới!\n\n"
            "#CameraSuThat24h #CameraGhiLai #SinhTon #Shorts"
        ),
        segments=segs,
    )
