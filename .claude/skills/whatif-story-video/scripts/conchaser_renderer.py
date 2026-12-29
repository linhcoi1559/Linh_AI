import json
import shutil
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

SCRATCH = Path(r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33\scratch")
ART_DIR = Path(r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33")
WORKSPACE_RENDERS = Path(r"d:\Javis trợ Lý\renders")
WORKSPACE_RENDERS.mkdir(parents=True, exist_ok=True)

HTML_PATH = SCRATCH / "conchaser_scene_v3.html"
TIMELINE_PATH = SCRATCH / "conchaser_v3_audio" / "timeline_v3.json"
AUDIO_PATH = SCRATCH / "conchaser_v3_audio" / "conchaser_master_v3.wav"
OUT_ART_MP4 = ART_DIR / "conchaser_director_v3.mp4"
OUT_WS_MP4 = WORKSPACE_RENDERS / "conchaser_director_v3.mp4"

with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    tl = json.load(f)

fps = tl["fps"]
total_frames = tl["total_frames"]
print(f"Rendering {total_frames} frames at {fps} fps ({total_frames / fps:.2f}s) across 11 shots...", flush=True)

ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-loglevel", "error",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-r", str(fps),
    "-i", "-",
    "-i", str(AUDIO_PATH),
    "-c:v", "libx264",
    "-preset", "fast",
    "-crf", "17",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac",
    "-b:a", "192k",
    "-shortest",
    "-movflags", "+faststart",
    str(OUT_ART_MP4)
]

proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 720})
    page.goto(HTML_PATH.as_uri())
    page.wait_for_timeout(200)

    for frame_idx in range(total_frames):
        t = frame_idx / float(fps)
        page.evaluate(f"window.renderAtTime({t:.4f})")
        jpg_bytes = page.screenshot(type="jpeg", quality=92)
        proc.stdin.write(jpg_bytes)
        if frame_idx % 100 == 0 or frame_idx == total_frames - 1:
            print(f"  Frame {frame_idx + 1}/{total_frames} ({t:.2f}s)", flush=True)

    browser.close()

proc.stdin.close()
ret = proc.wait()
if ret != 0:
    raise RuntimeError(f"FFmpeg exited with error code {ret}")

shutil.copy2(OUT_ART_MP4, OUT_WS_MP4)
print(f"SUCCESS! Video size: {OUT_ART_MP4.stat().st_size / (1024*1024):.2f} MB", flush=True)
