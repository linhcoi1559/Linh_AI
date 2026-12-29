# -*- coding: utf-8 -*-
"""
Tập 1: Di vật của mẹ — Tự động chạy Google Flow (Veo 3.1) qua Edge CDP (port 9222)
Dùng đúng 2 ảnh nhân vật từ Drive: ba_tao.png & dau_tay_ngheo.png.
"""
from __future__ import annotations

import base64
import json
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"C:\Users\Admin\Desktop\\Nova")
CHAR_DIR = ROOT / "tools" / "video-studio" / "public" / "di_vat_cua_me"
BA_TAO_IMG = CHAR_DIR / "ba_tao.png"
DAU_TAY_IMG = CHAR_DIR / "dau_tay_ngheo.png"

CLIPS_DIR = Path(r"C:\Users\Admin\Desktop\Di_Vat_Cua_Me_Clips")
CLIPS_DIR.mkdir(parents=True, exist_ok=True)
FINAL_OUT = Path(r"C:\Users\Admin\Desktop\Tap_1_Di_Vat_Cua_Me.mp4")

SHOTS = [
    {
        "num": 1,
        "sub": "Mẹ ơi... mẹ đừng bỏ con! Con không muốn mất mẹ đâu!",
        "prompt": (
            "Use the uploaded character images as EXACT VISUAL REFERENCE (Bà Táo red-apple mother and Dâu Tây red-strawberry girl in green dress with white apron). "
            "9:16 vertical 3D Pixar animated drama. Inside a small dimly lit rustic wooden cottage on a rainy evening, faint light through a window. "
            "Wide shot transitioning to close-up: frail Bà Táo lies coughing weakly on an old wooden bed; tearful Dâu Tây rushes to wipe sweat from her forehead and cries out in Vietnamese: "
            "\"Mẹ ơi... mẹ đừng bỏ con! Con không muốn mất mẹ đâu!\" "
            "Audio: Emotional crying young Vietnamese female voice, soft rain outside, sad gentle piano. No text overlays, no subtitles."
        ),
    },
    {
        "num": 2,
        "sub": "Ngoan nào... đừng khóc... Mẹ vẫn ở đây mà con.",
        "prompt": (
            "Use the uploaded character images as EXACT VISUAL REFERENCE (Bà Táo red-apple mother and Dâu Tây strawberry girl). "
            "9:16 vertical 3D Pixar animated drama, warm dim cottage interior. Close-up: Dâu Tây presses her cheek gently to Bà Táo's hand while weeping; "
            "weak Bà Táo softly wipes her daughter's tears and speaks tenderly in Vietnamese: "
            "\"Ngoan nào... đừng khóc... Mẹ vẫn ở đây mà con.\" "
            "Audio: Weak gentle caring older Vietnamese female voice, soft emotional strings music. No text overlays."
        ),
    },
    {
        "num": 3,
        "sub": "Nhất định phải có thứ gì đó bán được... Mình phải kiếm tiền đưa mẹ đi chữa bệnh!",
        "prompt": (
            "Use the uploaded character image of Dâu Tây (strawberry girl in green dress and white apron) as EXACT VISUAL REFERENCE. "
            "9:16 vertical 3D Pixar animated drama. Medium shot inside the rainy wooden cottage: Dâu Tây wipes her tears, looks at an empty coin pouch on a wooden table, "
            "then urgently searches shelves gathering old ceramic bowls and discovers a small wooden box in a cabinet. She speaks determinedly in Vietnamese: "
            "\"Nhất định phải có thứ gì đó bán được... Mình phải kiếm tiền đưa mẹ đi chữa bệnh!\" "
            "Audio: Determined anxious young Vietnamese female voice, rain ambience. No text overlays."
        ),
    },
    {
        "num": 4,
        "sub": "Đẹp quá! Sợi dây chuyền này chắc chắn có giá trị. Bán nó chắc sẽ đủ tiền mua thuốc cho mẹ!",
        "prompt": (
            "Use the uploaded character image of Dâu Tây and the wooden box with jade teardrop necklace from Bà Táo's reference image. "
            "9:16 vertical 3D Pixar animated drama. Close-up of Dâu Tây's hands opening the small wooden box to reveal an exquisite glowing green jade floral pendant necklace, "
            "then medium shot of her amazed joyful face holding the necklace, speaking in Vietnamese: "
            "\"Đẹp quá! Sợi dây chuyền này chắc chắn có giá trị. Bán nó chắc sẽ đủ tiền mua thuốc cho mẹ!\" "
            "Audio: Hopeful surprised young Vietnamese female voice, magical soft chime. No text overlays."
        ),
    },
    {
        "num": 5,
        "sub": "Dâu Tây! Dừng lại! Con không được bán sợi dây chuyền đó!",
        "prompt": (
            "Use the uploaded character images of Bà Táo and Dâu Tây as EXACT VISUAL REFERENCE. "
            "9:16 vertical 3D Pixar animated drama beside the wooden bed. Tense dramatic shot: as Dâu Tây is about to put the jade necklace into a basket, "
            "Bà Táo suddenly sits up in alarm reaching her hand out toward her daughter, shouting urgently in Vietnamese: "
            "\"Dâu Tây! Dừng lại! Con không được bán sợi dây chuyền đó!\" "
            "Audio: Urgent alarmed older Vietnamese female voice, dramatic piano chord. No text overlays."
        ),
    },
    {
        "num": 6,
        "sub": "Đó không phải món đồ bình thường. Nó là tín vật của cha con!",
        "prompt": (
            "Use the uploaded character images of Bà Táo and Dâu Tây as EXACT VISUAL REFERENCE. "
            "9:16 vertical 3D Pixar animated drama. Medium two-shot facing each other beside the wooden bed: Bà Táo clasps Dâu Tây's hand seriously and emotionally, "
            "revealing the truth in Vietnamese: \"Đó không phải món đồ bình thường. Nó là tín vật của cha con!\" "
            "Dâu Tây gasps in shock with wide eyes. Audio: Serious emotional older Vietnamese female voice, dramatic suspense strings. No text overlays."
        ),
    },
    {
        "num": 7,
        "sub": "Mẹ xin lỗi vì đã giấu con... Hãy giữ sợi dây chuyền này, đến Vương quốc Trái Cây tìm cha con.",
        "prompt": (
            "Use the uploaded character images of Bà Táo and Dâu Tây as EXACT VISUAL REFERENCE. "
            "9:16 vertical 3D Pixar animated drama. Golden sunset light fills the small cottage room. Close-up of Bà Táo coughing weakly while tightly holding Dâu Tây's hand "
            "with the jade necklace between them, speaking earnestly in Vietnamese: "
            "\"Mẹ xin lỗi vì đã giấu con... Hãy giữ sợi dây chuyền này, đến Vương quốc Trái Cây tìm cha con.\" "
            "Audio: Weak earnest emotional older Vietnamese female voice, melancholic cello music. No text overlays."
        ),
    },
    {
        "num": 8,
        "sub": "Dâu Tây... hãy hứa với mẹ... đừng bao giờ đánh mất sợi dây chuyền... Mẹ yêu con...",
        "prompt": (
            "Use the uploaded character images of Bà Táo and Dâu Tây as EXACT VISUAL REFERENCE. "
            "9:16 vertical 3D Pixar animated drama in golden sunset light. Close-up of their hands holding tightly, then Bà Táo's hand slowly loosening as her eyes gently close; "
            "Bà Táo whispers softly in Vietnamese: \"Dâu Tây... hãy hứa với mẹ... đừng bao giờ đánh mất sợi dây chuyền... Mẹ yêu con...\" "
            "Dâu Tây hugs her mother weeping desperately. Audio: Whispered fading loving Vietnamese mother voice, tragic emotional orchestral swell. No text overlays."
        ),
    },
]


def is_in_workspace(page) -> bool:
    try:
        url = page.url.lower()
        if "accounts.google.com" in url or "/about" in url:
            return False
        has_new = page.locator('button:has-text("New project"), a:has-text("New project"), div:has-text("New project"), [aria-label*="New project" i]').count() > 0
        has_pm = page.locator("div.ProseMirror").count() > 0
        has_gen = page.locator('button[aria-label="Start generation"]').count() > 0
        return has_new or has_pm or has_gen or ("/project/" in url)
    except Exception:
        return False


def collect_video_srcs(page):
    try:
        return page.evaluate(
            """() => {
                const urls = [];
                for (const v of document.querySelectorAll('video')) {
                    let s = v.getAttribute('src') || v.currentSrc || '';
                    if (!s) {
                        const srcEl = v.querySelector('source');
                        if (srcEl) s = srcEl.getAttribute('src') || '';
                    }
                    if (s && (s.startsWith('http') || s.startsWith('blob:'))) urls.push(s);
                }
                return urls;
            }"""
        )
    except Exception:
        return []


def download_video(context, page, src: str, out_path: Path) -> bool:
    try:
        if src.startswith("http"):
            resp = context.request.get(src, timeout=60000)
            if resp.ok:
                out_path.write_bytes(resp.body())
                return out_path.exists() and out_path.stat().st_size > 10000
        if src.startswith("blob:") or not out_path.exists():
            b64_data = page.evaluate(
                """async (url) => {
                    const r = await fetch(url);
                    const buf = await r.arrayBuffer();
                    let binary = '';
                    const bytes = new Uint8Array(buf);
                    for (let i = 0; i < bytes.length; i += 0x8000) {
                        binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
                    }
                    return btoa(binary);
                }""",
                src,
            )
            if b64_data:
                out_path.write_bytes(base64.b64decode(b64_data))
                return out_path.exists() and out_path.stat().st_size > 10000
    except Exception as e:
        print(f"[Download Error] {e}", flush=True)
    return False


def upload_ingredient(page, img_path: Path):
    if not img_path.exists():
        return
    try:
        page.keyboard.press("Escape")
        time.sleep(0.8)
        add_ing = page.locator('button[aria-label="Add ingredients to the prompt box"]').first
        if add_ing.count() > 0 and add_ing.is_visible():
            add_ing.click(force=True)
            time.sleep(1.8)
        up_btn = page.locator('button:has-text("Upload media"), button:has-text("Upload")').last
        if up_btn.count() > 0 and up_btn.is_visible():
            with page.expect_file_chooser(timeout=20000) as fc:
                up_btn.click(force=True)
            fc.value.set_files(str(img_path.resolve()))
            time.sleep(3.5)
            t0 = time.time()
            while time.time() - t0 < 30:
                add_p = page.locator('button:has-text("Add to prompt")').last
                if add_p.count() > 0 and add_p.is_visible() and not add_p.is_disabled():
                    add_p.click(force=True)
                    time.sleep(1.5)
                    break
                time.sleep(1.0)
        page.keyboard.press("Escape")
        time.sleep(0.8)
    except Exception as e:
        print(f"[Upload {img_path.name} note] {e}", flush=True)


def stitch_clips(clips: list[Path]):
    work = CLIPS_DIR / "_work"
    work.mkdir(exist_ok=True)
    norm_clips = []
    durs = []
    for i, c in enumerate(clips, 1):
        nc = work / f"norm_{i:02d}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-i", str(c),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            str(nc),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(nc)
        ], text=True).strip())
        norm_clips.append(nc)
        durs.append(dur)

    inputs = []
    for nc in norm_clips:
        inputs.extend(["-i", str(nc)])

    fade = 0.35
    vf, af = [], []
    offset = 0.0
    pv, pa = "[0:v]", "[0:a]"
    for i in range(1, len(norm_clips)):
        offset += durs[i - 1] - fade
        ov, oa = f"[v{i}]", f"[a{i}]"
        vf.append(f"{pv}[{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}{ov}")
        af.append(f"{pa}[{i}:a]acrossfade=d={fade}{oa}")
        pv, pa = ov, oa

    if len(norm_clips) == 1:
        subprocess.run(["ffmpeg", "-y", "-i", str(norm_clips[0]), "-c", "copy", str(FINAL_OUT)], check=True)
    else:
        subprocess.run([
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(vf + af),
            "-map", pv, "-map", pa,
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            str(FINAL_OUT),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"🎉 ĐÃ XUẤT VIDEO HOÀN CHỈNH: {FINAL_OUT}", flush=True)


def ensure_character_chips(pg, names: tuple[str, ...]) -> bool:
    for name in names:
        if pg.locator(f'button[aria-label="{name}"]').count() > 0:
            continue
        pg.keyboard.press("Escape")
        time.sleep(0.5)
        add_ing = pg.locator('button[aria-label="Add ingredients to the prompt box"]').first
        add_ing.click(force=True)
        time.sleep(1.2)
        item = pg.locator(f'button:has-text("{name}")').last
        if item.count() > 0 and item.is_visible():
            item.click(force=True)
            time.sleep(0.8)
            add_p = pg.locator('button:has-text("Add to prompt")').last
            if add_p.count() > 0 and add_p.is_visible() and not add_p.is_disabled():
                add_p.click(force=True)
                time.sleep(1.2)
        pg.keyboard.press("Escape")
        time.sleep(0.5)
    ok = all(pg.locator(f'button[aria-label="{n}"]').count() > 0 for n in names)
    print(f"   🔒 Khóa nhân vật trong ô prompt: {names} -> {ok}", flush=True)
    return ok


def main():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        pages = [x for x in ctx.pages if "flow.google.com" in x.url or "accounts.google.com" in x.url]
        page = pages[0] if pages else ctx.pages[0]
        print(f"📍 Đang theo dõi tab Edge CDP: {page.url}", flush=True)

        while not is_in_workspace(page):
            time.sleep(2)

        print(f"✅ Đã vào Google Flow: {page.url}", flush=True)
        time.sleep(2)

        seen_srcs = set(collect_video_srcs(page))
        rendered = []

        for sh in SHOTS:
            out_clip = CLIPS_DIR / f"shot_{sh['num']:02d}.mp4"
            if out_clip.exists() and out_clip.stat().st_size > 300000:
                rendered.append(out_clip)
                continue

            req_chars = ("dau_tay_ngheo.png",) if sh["num"] in (3, 4) else ("ba_tao.png", "dau_tay_ngheo.png")
            if not ensure_character_chips(page, req_chars):
                print(f"   ⛔ Dừng Cảnh {sh['num']}: chưa đính kèm đủ ảnh nhân vật!", flush=True)
                break

            print(f"👉 [Cảnh {sh['num']}/8] Đang nạp prompt & Generate...", flush=True)
            pm = page.locator("div.ProseMirror").first
            if pm.count() > 0:
                pm.click(force=True)
                time.sleep(0.3)
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                time.sleep(0.3)
                page.keyboard.insert_text(sh["prompt"])
                time.sleep(1.0)
                gen = page.locator('button[aria-label="Start generation"]').first
                if gen.count() > 0 and gen.is_visible():
                    gen.click(force=True)
                    t0 = time.time()
                    new_src = None
                    while time.time() - t0 < 240:
                        diff = [s for s in collect_video_srcs(page) if s not in seen_srcs]
                        if diff:
                            new_src = diff[0]
                            seen_srcs.update(diff)
                            break
                        time.sleep(3)
                    if new_src and download_video(ctx, page, new_src, out_clip):
                        print(f"   ✅ Đã tải {out_clip.name}", flush=True)
                        rendered.append(out_clip)

        if rendered:
            stitch_clips(rendered)


if __name__ == "__main__":
    main()
