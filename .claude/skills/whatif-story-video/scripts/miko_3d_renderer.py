import json
import os
import subprocess
import time
from playwright.sync_api import sync_playwright

SCRATCH = r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33\scratch"
ARTIFACT_DIR = r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33"
TIMELINE_PATH = os.path.join(SCRATCH, "miko_audio", "timeline.json")
AUDIO_WAV = os.path.join(SCRATCH, "miko_audio", "miko_master.wav")
HTML_URL = "file:///C:/Users/DELL/.gemini/antigravity/brain/52c2c96a-5827-4af5-b23c-e6c418706c33/scratch/miko_scene.html"
OUT_MP4 = os.path.join(ARTIFACT_DIR, "miko_sleep_dead_demo.mp4")

def render_video():
    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)

    fps = meta["fps"]
    total_frames = meta["total_frames"]
    print(f"Rendering {total_frames} frames at {fps} fps -> {OUT_MP4}")

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(fps),
        "-i", "-",
        "-i", AUDIO_WAV,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        OUT_MP4
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(HTML_URL)

        for fi in range(total_frames):
            t_sec = round(fi / fps, 4)
            page.evaluate(f"window.renderAtTime({t_sec})")
            jpg_bytes = page.screenshot(type="jpeg", quality=94)
            proc.stdin.write(jpg_bytes)
            if fi % 150 == 0 or fi == total_frames - 1:
                elapsed = time.time() - t0
                print(f"  Frame {fi+1}/{total_frames} ({t_sec:.2f}s) - elapsed {elapsed:.1f}s")

        browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Done! Saved to {OUT_MP4} ({os.path.getsize(OUT_MP4) / (1024*1024):.2f} MB)")

if __name__ == "__main__":
    render_video()
