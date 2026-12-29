# -*- coding: utf-8 -*-
"""
Render sạch 100% Tập 58 Sâm Group (6 phân cảnh 3D Pixar + lồng tiếng Việt + phụ đề + Outro Sếp Nam).
Không dính bất kỳ chữ hay giao diện của Bảng Đạo Diễn.
"""
import subprocess
from pathlib import Path

ROOT = Path(r"c:\Users\Admin\Desktop\\Nova")
ASSETS = ROOT / "tools" / "video-studio" / "public" / "sam_tap58"
OUTRO = ROOT / "templates" / "sep_nam_outro_1080x1920.mp4"
BGM = ROOT / ".agents" / "skills" / "video-shotcraft" / "assets" / "audio" / "bgm" / "house-vibez.mp3"
WORK = ROOT / "tools" / "video-studio" / "out" / "sam_tap58_work"
WORK.mkdir(parents=True, exist_ok=True)
FINAL_OUT = Path(r"C:\Users\Admin\Desktop\Tap_58_Sam_Group_Demo.mp4")

SCENES = [
    {
        "num": 1,
        "img": ASSETS / "scene_01.jpg",
        "voice": ASSETS / "audio" / "voice_01.mp3",
        "dur": 6.6,
        "sub": "Trời ơi... văn phòng tầng lửng cũ kỹ phủ đầy bụi thế này mà ban giám đốc bắt chúng ta làm việc sao?",
        "zp": "z='min(zoom+0.00045,1.10)':x='iw/2-(iw/zoom/2)':y='ih*0.35-(ih/zoom/2)'",
    },
    {
        "num": 2,
        "img": ASSETS / "scene_02.jpg",
        "voice": ASSETS / "audio" / "voice_02.mp3",
        "dur": 6.7,
        "sub": "Khó khăn này chỉ là tạm thời thôi. Quan trọng là bốn người chúng ta vẫn đồng lòng ở đây.",
        "zp": "z='1.04+0.05*on/201':x='iw*0.48-(iw/zoom/2)+on*0.25':y='ih*0.42-(ih/zoom/2)'",
    },
    {
        "num": 3,
        "img": ASSETS / "scene_03.jpg",
        "voice": ASSETS / "audio" / "voice_03.mp3",
        "dur": 6.6,
        "sub": "Chỉ cần chúng ta cùng nhau dọn dẹp, nơi này sẽ trở thành khởi đầu mới rực rỡ nhất của dự án.",
        "zp": "z='min(zoom+0.0004,1.08)':x='iw/2-(iw/zoom/2)':y='ih*0.45-(ih/zoom/2)'",
    },
    {
        "num": 4,
        "img": ASSETS / "scene_04.jpg",
        "voice": ASSETS / "audio" / "voice_04.mp3",
        "dur": 5.8,
        "sub": "Cẩn thận! Đừng với cao quá, cứ để việc nặng này cho anh.",
        "zp": "z='min(zoom+0.00065,1.12)':x='iw/2-(iw/zoom/2)':y='ih*0.38-(ih/zoom/2)'",
    },
    {
        "num": 5,
        "img": ASSETS / "scene_05.jpg",
        "voice": ASSETS / "audio" / "voice_05.mp3",
        "dur": 5.5,
        "sub": "Nhìn kìa, hai người họ ngại ngùng trông đáng yêu chưa kìa!",
        "zp": "z='1.03+0.05*on/165':x='iw*0.52-(iw/zoom/2)-on*0.2':y='ih*0.42-(ih/zoom/2)'",
    },
    {
        "num": 6,
        "img": ASSETS / "scene_06.jpg",
        "voice": ASSETS / "audio" / "voice_06.mp3",
        "dur": 7.7,
        "sub": "Văn phòng đã sáng bóng rồi! Bắt đầu từ gian khó này, chúng ta nhất định sẽ thành công!",
        "zp": "z='max(1.10-0.00042*on,1.0)':x='iw/2-(iw/zoom/2)':y='ih*0.45-(ih/zoom/2)'",
    },
]


def fmt_ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def main():
    fps = 30
    fade_d = 0.40
    scene_clips = []

    # 1. Render từng phân cảnh với chuyển động camera + lồng tiếng
    for sc in SCENES:
        out_clip = WORK / f"sc_{sc['num']:02d}.mp4"
        frames = int(round(sc["dur"] * fps))
        vf = (
            f"scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
            f"zoompan={sc['zp']}:d={frames}:s=1080x1920:fps={fps},"
            f"format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(sc["img"]),
            "-i", str(sc["voice"]),
            "-vf", vf,
            "-af", "adelay=250|250,apad,volume=1.35",
            "-t", f"{sc['dur']:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            str(out_clip),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        scene_clips.append(out_clip)
        print(f"Rendered scene {sc['num']}")

    # 2. Tạo phụ đề ASS sạch ở đáy màn hình
    ass_path = WORK / "tap58_clean.ass"
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Arial,52,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,3.5,1.5,2,60,60,170,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    t_cur = 0.0
    for idx, sc in enumerate(SCENES):
        start_t = t_cur + 0.25
        end_t = t_cur + sc["dur"] - 0.15
        ass_lines.append(f"Dialogue: 0,{fmt_ass_time(start_t)},{fmt_ass_time(end_t)},Default,,0,0,0,,{sc['sub']}")
        t_cur += sc["dur"] - (fade_d if idx < len(SCENES) - 1 else 0.0)
    ass_path.write_text("\n".join(ass_lines), encoding="utf-8")

    # 3. Ghép 6 cảnh với xfade mượt + burn phụ đề
    body_mp4 = WORK / "body_xfade.mp4"
    inputs = []
    for c in scene_clips:
        inputs.extend(["-i", str(c)])

    v_filters = []
    a_filters = []
    offset = 0.0
    prev_v = "[0:v]"
    prev_a = "[0:a]"
    for i in range(1, len(scene_clips)):
        offset += SCENES[i - 1]["dur"] - fade_d
        out_v = f"[v{i}]"
        out_a = f"[a{i}]"
        v_filters.append(f"{prev_v}[{i}:v]xfade=transition=fade:duration={fade_d}:offset={offset:.3f}{out_v}")
        a_filters.append(f"{prev_a}[{i}:a]acrossfade=d={fade_d}{out_a}")
        prev_v = out_v
        prev_a = out_a

    ass_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
    v_filters.append(f"{prev_v}subtitles='{ass_escaped}'[vsub]")

    filter_complex = ";".join(v_filters + a_filters)
    cmd_body = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", filter_complex,
        "-map", "[vsub]", "-map", prev_a,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
        str(body_mp4),
    ]
    subprocess.run(cmd_body, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("Stitched body with xfade + subtitles")

    # 4. Mix nhạc nền nhẹ dưới giọng đọc (nếu có BGM)
    body_bgm_mp4 = WORK / "body_bgm.mp4"
    if BGM.exists():
        cmd_bgm = [
            "ffmpeg", "-y",
            "-i", str(body_mp4),
            "-stream_loop", "-1", "-i", str(BGM),
            "-filter_complex", "[1:a]volume=0.14[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            str(body_bgm_mp4),
        ]
        subprocess.run(cmd_bgm, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        body_bgm_mp4 = body_mp4

    # 5. Chuẩn hóa Outro Sếp Nam về 1080x1920 30fps rồi nối mượt thành Master sạch
    outro_norm = WORK / "outro_30fps.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(OUTRO),
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
        str(outro_norm),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(body_bgm_mp4),
        "-i", str(outro_norm),
        "-filter_complex", "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
        str(FINAL_OUT),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"DONE! Saved clean master to {FINAL_OUT}")


if __name__ == "__main__":
    main()
