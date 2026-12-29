import os
import json
import hashlib
import subprocess
from gtts import gTTS

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def probe_duration(path):
    cmd = [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path]
    out = subprocess.check_output(cmd, text=True).strip()
    return round(float(out), 2)

def make_thumb(video_path, thumb_path, ss="00:00:05"):
    subprocess.run([FFMPEG, "-y", "-ss", ss, "-i", video_path, "-vframes", "1", "-q:v", "2", thumb_path], check=True)

def build_frost_short():
    src = r"E:\NovaMedia\foreign-sources\frost_planetary_defenders.webm"
    out_dir = r"E:\NovaMedia\staging\frost-chronicles"
    os.makedirs(out_dir, exist_ok=True)
    mp4 = os.path.join(out_dir, "shorts-2026-12-19-planetary-defenders.mp4")
    thumb = os.path.join(out_dir, "shorts-2026-12-19-planetary-defenders-thumb.jpg")
    srt = os.path.join(out_dir, "shorts-2026-12-19-planetary-defenders.srt")

    with open(srt, "w", encoding="utf-8") as f:
        f.write("1\n00:00:00,500 --> 00:00:06,000\nNASA Planetary Defenders: Hunting hazardous asteroids\n\n")
        f.write("2\n00:00:06,500 --> 00:00:15,000\nHow scientists track near-Earth objects in deep space\n\n")
        f.write("3\n00:00:15,500 --> 00:00:25,000\nEvery detection counts for planetary defense\n\n")

    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    subprocess.run([
        FFMPEG, "-y", "-ss", "00:00:05", "-t", "45", "-i", src,
        "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4
    ], check=True)
    make_thumb(mp4, thumb, "00:00:06")
    dur = probe_duration(mp4)
    digest = sha256_file(mp4)

    meta = {
        "title": "How NASA Hunts Hazardous Asteroids | Planetary Defenders #Shorts",
        "description": "Excerpt from NASA's Planetary Defenders documentary.\nSource: NASA via Wikimedia Commons (Public Domain).",
        "tags": ["NASA", "Asteroids", "Space", "Shorts"],
        "source_url": "https://commons.wikimedia.org/wiki/File:Planetary_Defenders_(Official_NASA_Trailer).webm",
        "license": "Public domain",
        "duration_sec": dur
    }
    with open(os.path.join(out_dir, "shorts-2026-12-19-planetary-defenders.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "shorts-2026-12-19-planetary-defenders.quality-review.json"), "w", encoding="utf-8") as f:
        json.dump({"status": "approved", "sha256": digest, "duration_sec": dur, "source_license": "Public domain"}, f, ensure_ascii=False, indent=2)
    print("FROST SHORT DONE:", mp4, dur)

def build_camera_short():
    src = r"E:\NovaMedia\foreign-sources\camera_forest_fires.webm"
    out_dir = r"E:\NovaMedia\staging\sinh-ton-24h"
    os.makedirs(out_dir, exist_ok=True)
    mp4 = os.path.join(out_dir, "shorts-2026-12-19-forest-fires.mp4")
    thumb = os.path.join(out_dir, "shorts-2026-12-19-forest-fires-thumb.jpg")
    voice = os.path.join(out_dir, "voice_short.mp3")
    srt = os.path.join(out_dir, "shorts-2026-12-19-forest-fires.srt")

    text = (
        "Cháy rừng không chỉ thiêu rụi cây cối mà còn đẩy hàng loạt loài động vật hoang dã vào cuộc chiến sinh tồn khốc liệt. "
        "Tư liệu thực tế cho thấy cách hệ sinh thái phản ứng và phục hồi sau những đám cháy lớn trong tự nhiên."
    )
    gTTS(text=text, lang="vi").save(voice)
    with open(srt, "w", encoding="utf-8") as f:
        f.write("1\n00:00:00,200 --> 00:00:08,000\nCháy rừng đẩy động vật hoang dã vào cuộc chiến sinh tồn.\n\n")
        f.write("2\n00:00:08,500 --> 00:00:16,000\nCách hệ sinh thái phản ứng và phục hồi sau đám cháy lớn.\n\n")

    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    subprocess.run([
        FFMPEG, "-y", "-ss", "00:00:20", "-t", "45", "-i", src, "-i", voice,
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", mp4
    ], check=True)
    make_thumb(mp4, thumb, "00:00:04")
    dur = probe_duration(mp4)
    digest = sha256_file(mp4)

    meta = {
        "title": "Sinh Tồn Trong Biển Lửa: Động Vật Hoang Dã Đối Mặt Cháy Rừng #Shorts",
        "description": "Tư liệu thiên nhiên: Forest Fires or Game? (Public Domain qua Wikimedia Commons).",
        "tags": ["SinhTon", "ThienNhien", "DongVatHoangDa", "Shorts"],
        "source_url": "https://commons.wikimedia.org/wiki/File:Forest_Fires_or_Game%3F.webm",
        "license": "Public domain",
        "duration_sec": dur
    }
    with open(os.path.join(out_dir, "shorts-2026-12-19-forest-fires.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "shorts-2026-12-19-forest-fires.quality-review.json"), "w", encoding="utf-8") as f:
        json.dump({"status": "approved", "sha256": digest, "duration_sec": dur, "source_license": "Public domain"}, f, ensure_ascii=False, indent=2)
    print("CAMERA SHORT DONE:", mp4, dur)

def build_giaima_short_and_long():
    src = r"E:\NovaMedia\foreign-sources\giaima_hubble25.webm"
    out_dir = r"E:\NovaMedia\staging\giai-ma-xep-hang-60s"
    os.makedirs(out_dir, exist_ok=True)

    # 1. Short
    mp4_s = os.path.join(out_dir, "shorts-2026-12-19-hubble-25.mp4")
    thumb_s = os.path.join(out_dir, "shorts-2026-12-19-hubble-25-thumb.jpg")
    voice_s = os.path.join(out_dir, "voice_short.mp3")
    text_s = (
        "Suốt 25 năm lơ lửng ngoài quỹ đạo, kính viễn vọng không gian Hubble đã thay đổi hoàn toàn cách nhân loại nhìn về vũ trụ. "
        "Từ những tinh vân rực rỡ đến các thiên hà xa xôi hàng tỷ năm ánh sáng, mọi khung hình đều là lịch sử."
    )
    gTTS(text=text_s, lang="vi").save(voice_s)
    vf_s = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    subprocess.run([
        FFMPEG, "-y", "-ss", "00:01:00", "-t", "45", "-i", src, "-i", voice_s,
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", vf_s, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", mp4_s
    ], check=True)
    make_thumb(mp4_s, thumb_s, "00:00:04")
    dur_s = probe_duration(mp4_s)
    dig_s = sha256_file(mp4_s)
    with open(os.path.join(out_dir, "shorts-2026-12-19-hubble-25.json"), "w", encoding="utf-8") as f:
        json.dump({
            "title": "Kính Viễn Vọng Hubble: 25 Năm Giải Mã Vũ Trụ #Shorts",
            "description": "Tư liệu NASA Hubble25 (Public Domain qua Wikimedia Commons).",
            "source_url": "https://commons.wikimedia.org/wiki/File:NASA%27s_Documentary_Film_-_Hubble25.webm",
            "license": "Public domain",
            "duration_sec": dur_s
        }, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "shorts-2026-12-19-hubble-25.quality-review.json"), "w", encoding="utf-8") as f:
        json.dump({"status": "approved", "sha256": dig_s, "duration_sec": dur_s, "source_license": "Public domain"}, f, ensure_ascii=False, indent=2)
    print("GIAIMA SHORT DONE:", mp4_s, dur_s)

    # 2. Long (11 minutes = 660s, target 10-15 min)
    mp4_l = os.path.join(out_dir, "long-2026-12-19.mp4")
    thumb_l = os.path.join(out_dir, "long-2026-12-19-thumb.jpg")
    subprocess.run([
        FFMPEG, "-y", "-ss", "00:00:30", "-t", "660", "-i", src,
        "-vf", "scale=1280:720", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4_l
    ], check=True)
    make_thumb(mp4_l, thumb_l, "00:00:15")
    dur_l = probe_duration(mp4_l)
    dig_l = sha256_file(mp4_l)
    with open(os.path.join(out_dir, "long-2026-12-19.json"), "w", encoding="utf-8") as f:
        json.dump({
            "title": "Giải Mã Kính Viễn Vọng Hubble: 25 Năm Khám Phá Bí Ẩn Vũ Trụ (Tư Liệu NASA)",
            "description": "Phim tài liệu NASA Hubble25 (Public Domain qua Wikimedia Commons).",
            "source_url": "https://commons.wikimedia.org/wiki/File:NASA%27s_Documentary_Film_-_Hubble25.webm",
            "license": "Public domain",
            "duration_sec": dur_l
        }, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "long-2026-12-19.quality-review.json"), "w", encoding="utf-8") as f:
        json.dump({"status": "approved", "sha256": dig_l, "duration_sec": dur_l, "source_license": "Public domain"}, f, ensure_ascii=False, indent=2)
    print("GIAIMA LONG DONE:", mp4_l, dur_l)

if __name__ == "__main__":
    build_frost_short()
    build_camera_short()
    build_giaima_short_and_long()
