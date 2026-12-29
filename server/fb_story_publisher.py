"""
Module Tự Động Hóa Xuất Bản Tin Nổi Bật (Facebook Page Stories 9:16 - 1080x1920)
Cho Cả 4 Fanpage Chủ Lực Qua Meta Graph API v21.0:
4. Chuyện Của Mị (1555248514786422 - @chuyencuami.eva)

Cơ chế hoạt động:
- Với bài Ảnh (1200x1200): Tự động chuyển đổi sang Canvas Story dọc 1080x1920 (nền mờ nghệ thuật theo tông màu thương hiệu + ảnh gắn khung ở tâm điểm + Pill 'TIN NỔI BẬT' + Thanh CTA điều hướng khách bấm vào Page đọc chi tiết), sau đó tải lên /{page_id}/photos (published=false) và xuất bản qua /{page_id}/photo_stories.
- Với bài Video Reels (1080x1920): Tự động kiểm tra thời lượng (nếu > 58 giây sẽ cắt mượt 58 giây cao trào đầu tiên bằng FFmpeg theo chuẩn giới hạn Story của Meta) và xuất bản 3 bước qua /{page_id}/video_stories (start -> rupload -> finish).
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
FONTS_DIR = DATA_DIR / "fonts"
STORY_MEDIA_DIR = DATA_DIR / "story_media"
STORY_HISTORY_FILE = DATA_DIR / "fb_story_history.json"

STORY_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SERVER_DIR))

PAGE_STORY_THEMES: Dict[str, Dict[str, Any]] = {}


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        FONTS_DIR / ("BeVietnamPro-ExtraBold.ttf" if bold else "BeVietnamPro-SemiBold.ttf"),
        FONTS_DIR / ("BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-Medium.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"),
    ]
    for c in candidates:
        if c.exists():
            try:
                return ImageFont.truetype(str(c), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int, max_lines: int = 3) -> list[str]:
    words = (text or "").strip().split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        test = f"{cur} {w}"
        bbox = draw.textbbox((0, 0), test, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        if not lines[-1].endswith("..."):
            lines[-1] = lines[-1].rstrip(".,;:!? ") + "..."
    return lines


def _extract_clean_teaser(caption: str) -> str:
    if not caption:
        return ""
    lines = [ln.strip() for ln in caption.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        return ""
    # Ưu tiên lấy dòng thứ 2 (nếu dòng 1 là tiêu đề đã in trong ảnh) hoặc ghép 2 dòng đầu
    teaser = lines[1] if len(lines) > 1 and len(lines[1]) > 35 else lines[0]
    for prefix in ("🔥", "📌", "🔸", "💡", "💬", "👉", "•", "-"):
        if teaser.startswith(prefix):
            teaser = teaser[len(prefix):].strip()
    return teaser


def render_story_card_from_photo(
    photo_path: Path,
    page_id: str,
    caption: str = "",
    out_path: Optional[Path] = None,
) -> Optional[Path]:
    """
    Chuyển đổi ảnh bài đăng (1200x1200 hoặc bất kỳ tỷ lệ nào) thành ảnh Story dọc 9:16 (1080x1920)
    tối ưu vùng an toàn (Safe Zone) của Facebook Story & Tin nổi bật.
    """
    if not photo_path.exists():
        return None

    theme = PAGE_STORY_THEMES.get(str(page_id), PAGE_STORY_THEMES["1645130462467373"])
    if out_path is None:
        out_path = STORY_MEDIA_DIR / f"story_{page_id}_{int(time.time())}.jpg"

    W, H = 1080, 1920
    src_img = Image.open(photo_path).convert("RGB")

    # 1. Tạo lớp nền mờ 1080x1920 từ ảnh gốc + phủ màu thương hiệu
    bg_img = src_img.resize((W, H), Image.Resampling.LANCZOS)
    bg_img = bg_img.filter(ImageFilter.GaussianBlur(radius=38))
    bg_img = ImageEnhance.Brightness(bg_img).enhance(0.42)

    tint_layer = Image.new("RGB", (W, H), theme["bg_tint"])
    canvas = Image.blend(bg_img, tint_layer, alpha=0.52).convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    # 2. Vẽ Pill Badge "TIN NỔI BẬT" ở vùng an toàn phía trên (y = 225, dưới thanh Avatar Facebook Story)
    font_badge = _load_font(28, bold=True)
    badge_text = theme["badge_text"]
    b_box = draw.textbbox((0, 0), badge_text, font=font_badge)
    b_w = (b_box[2] - b_box[0]) + 56
    b_h = 64
    b_x = (W - b_w) // 2
    b_y = 220

    draw.rounded_rectangle(
        [b_x, b_y, b_x + b_w, b_y + b_h],
        radius=32,
        fill=theme["accent"] + (245,),
        outline=(255, 255, 255, 210),
        width=2,
    )
    draw.text(
        (W // 2, b_y + b_h // 2),
        badge_text,
        font=font_badge,
        fill=(255, 255, 255, 255),
        anchor="mm",
    )

    # 3. Đặt ảnh chính đã gắn khung ở chính giữa (kích thước tối đa 1000x1000)
    card_max_w = 1000
    card_max_h = 1020
    src_w, src_h = src_img.size
    scale = min(card_max_w / max(src_w, 1), card_max_h / max(src_h, 1))
    new_w = int(src_w * scale)
    new_h = int(src_h * scale)
    fg_img = src_img.resize((new_w, new_h), Image.Resampling.LANCZOS).convert("RGBA")

    # Bo góc 28px cho ảnh chính
    mask = Image.new("L", (new_w, new_h), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([0, 0, new_w, new_h], radius=28, fill=255)

    card_x = (W - new_w) // 2
    card_y = 330 + (card_max_h - new_h) // 2

    # Đổ bóng và viền trắng mỏng quanh thẻ ảnh
    draw.rounded_rectangle(
        [card_x - 4, card_y - 4, card_x + new_w + 4, card_y + new_h + 4],
        radius=31,
        fill=(255, 255, 255, 230),
    )
    canvas.paste(fg_img, (card_x, card_y), mask)

    # 4. Vẽ hộp Teaser + Nút CTA ở vùng an toàn phía dưới (y = 1400..1690)
    teaser_text = _extract_clean_teaser(caption)
    box_x1, box_y1, box_x2, box_y2 = 56, 1395, W - 56, 1685
    draw.rounded_rectangle(
        [box_x1, box_y1, box_x2, box_y2],
        radius=26,
        fill=(15, 18, 22, 215),
        outline=(255, 255, 255, 90),
        width=2,
    )

    if teaser_text:
        font_teaser = _load_font(30, bold=False)
        t_lines = _wrap_text(draw, f'"{teaser_text}"', font_teaser, max_width=(box_x2 - box_x1 - 56), max_lines=3)
        ty = box_y1 + 34
        for ln in t_lines:
            draw.text((W // 2, ty), ln, font=font_teaser, fill=(248, 245, 240, 255), anchor="mt")
            ty += 42

    # Nút CTA nổi bật ở đáy hộp
    cta_w = box_x2 - box_x1 - 48
    cta_h = 66
    cta_x = (W - cta_w) // 2
    cta_y = box_y2 - cta_h - 22
    draw.rounded_rectangle(
        [cta_x, cta_y, cta_x + cta_w, cta_y + cta_h],
        radius=33,
        fill=theme["accent"] + (255,),
    )
    font_cta = _load_font(25, bold=True)
    draw.text(
        (W // 2, cta_y + cta_h // 2),
        theme["cta_text"],
        font=font_cta,
        fill=(255, 255, 255, 255),
        anchor="mm",
    )

    final_rgb = canvas.convert("RGB")
    final_rgb.save(str(out_path), format="JPEG", quality=93)
    return out_path


def prepare_story_video_clip(video_path: Path, page_id: str) -> Optional[Path]:
    """
    Đảm bảo video đăng Story tuân thủ chuẩn Meta Graph API (/video_stories: từ 3s đến tối đa 58s).
    """
    if not video_path.exists():
        return None
    try:
        probe = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
            ],
            capture_output=True, text=True, timeout=15
        )
        duration = float((probe.stdout or "0").strip() or 0)
    except Exception:
        duration = 0.0

    if 0 < duration <= 58.0:
        return video_path

    trimmed_path = STORY_MEDIA_DIR / f"story_vid_{page_id}_{int(time.time())}.mp4"
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(video_path),
                "-t", "58", "-c:v", "copy", "-c:a", "copy",
                "-movflags", "+faststart", str(trimmed_path)
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
        )
        if trimmed_path.exists() and trimmed_path.stat().st_size > 10000:
            return trimmed_path
    except Exception:
        pass
    return video_path


def _record_story_history(entry: Dict[str, Any]) -> None:
    try:
        data = {"stories": []}
        if STORY_HISTORY_FILE.exists():
            data = json.loads(STORY_HISTORY_FILE.read_text(encoding="utf-8"))
        if "stories" not in data or not isinstance(data["stories"], list):
            data["stories"] = []
        data["stories"].append(entry)
        data["stories"] = data["stories"][-300:]
        STORY_HISTORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"[fb_story_publisher history] {e}", file=sys.stderr)


def publish_page_story(
    page_id: str,
    page_token: str,
    media_path: str | Path,
    media_type: str = "photo",
    caption: str = "",
    source_post_id: str = "",
) -> Dict[str, Any]:
    """
    Xuất bản Story (Ảnh hoặc Video 9:16) lên Fanpage qua Meta Graph API v21.0:
    - Photo Story: POST /{page_id}/photos (published=false) -> POST /{page_id}/photo_stories
    - Video Story: POST /{page_id}/video_stories (start -> rupload -> finish)
    """
    m_path = Path(media_path)
    if not m_path.exists():
        return {"ok": False, "error": f"File media không tồn tại: {m_path}"}

    theme = PAGE_STORY_THEMES.get(str(page_id), {"name": f"Page {page_id}"})
    page_name = theme.get("name", str(page_id))

    try:
        if media_type == "video":
            story_vid = prepare_story_video_clip(m_path, str(page_id))
            if not story_vid or not story_vid.exists():
                return {"ok": False, "error": "Không thể chuẩn bị video story."}

            file_size = story_vid.stat().st_size
            with httpx.Client(timeout=300, trust_env=False) as client:
                # Phase 1: start
                r_start = client.post(
                    f"https://graph.facebook.com/v21.0/{page_id}/video_stories",
                    data={"upload_phase": "start", "access_token": page_token},
                )
                j_start = r_start.json()
                video_id = j_start.get("video_id")
                upload_url = j_start.get("upload_url")
                if not video_id or not upload_url:
                    return {"ok": False, "error": f"Lỗi khởi tạo video_stories: {j_start}"}

                # Phase 2: binary upload to rupload.facebook.com
                with open(story_vid, "rb") as vf:
                    video_bytes = vf.read()
                r_up = client.post(
                    upload_url,
                    headers={
                        "Authorization": f"OAuth {page_token}",
                        "offset": "0",
                        "file_size": str(file_size),
                        "Content-Type": "application/octet-stream",
                    },
                    content=video_bytes,
                )
                j_up = r_up.json()
                if not j_up.get("success"):
                    return {"ok": False, "error": f"Lỗi tải binary video_stories: {j_up}"}

                # Phase 3: finish
                r_fin = client.post(
                    f"https://graph.facebook.com/v21.0/{page_id}/video_stories",
                    data={
                        "upload_phase": "finish",
                        "video_id": str(video_id),
                        "access_token": page_token,
                    },
                )
                j_fin = r_fin.json()
                if r_fin.status_code == 200 and j_fin.get("success"):
                    story_post_id = str(j_fin.get("post_id") or video_id)
                    res_obj = {
                        "ok": True,
                        "story_type": "video_story",
                        "page_id": str(page_id),
                        "page_name": page_name,
                        "story_post_id": story_post_id,
                        "video_id": str(video_id),
                        "source_post_id": source_post_id,
                        "published_at": datetime.now().isoformat(),
                    }
                    _record_story_history(res_obj)
                    return res_obj
                return {"ok": False, "error": f"Lỗi hoàn tất video_stories: {j_fin}"}

        else:
            # Photo Story: render 1080x1920 vertical story card first
            story_img_path = render_story_card_from_photo(m_path, str(page_id), caption=caption)
            if not story_img_path or not story_img_path.exists():
                story_img_path = m_path

            with httpx.Client(timeout=120, trust_env=False) as client:
                # Step 1: Upload unpublished photo
                with open(story_img_path, "rb") as pf:
                    files = {"source": (story_img_path.name, pf, "image/jpeg")}
                    r_photo = client.post(
                        f"https://graph.facebook.com/v21.0/{page_id}/photos",
                        data={"access_token": page_token, "published": "false"},
                        files=files,
                    )
                j_photo = r_photo.json()
                photo_id = j_photo.get("id")
                if not photo_id:
                    return {"ok": False, "error": f"Lỗi tải ảnh tạm cho photo_stories: {j_photo}"}

                # Step 2: Publish to /{page_id}/photo_stories
                r_story = client.post(
                    f"https://graph.facebook.com/v21.0/{page_id}/photo_stories",
                    data={"photo_id": str(photo_id), "access_token": page_token},
                )
                j_story = r_story.json()
                if r_story.status_code == 200 and j_story.get("success"):
                    story_post_id = str(j_story.get("post_id") or photo_id)
                    res_obj = {
                        "ok": True,
                        "story_type": "photo_story",
                        "page_id": str(page_id),
                        "page_name": page_name,
                        "story_post_id": story_post_id,
                        "photo_id": str(photo_id),
                        "story_image": str(story_img_path),
                        "source_post_id": source_post_id,
                        "published_at": datetime.now().isoformat(),
                    }
                    _record_story_history(res_obj)
                    return res_obj
                return {"ok": False, "error": f"Lỗi gọi photo_stories: {j_story}"}

    except Exception as e:
        return {"ok": False, "error": f"Ex in publish_page_story: {e}"}


def spawn_auto_story_background(
    page_id: str,
    page_token: str,
    media_path: str | Path,
    media_type: str = "photo",
    caption: str = "",
    source_post_id: str = "",
) -> bool:
    """
    Kích hoạt tiến trình ngầm đăng Story ngay sau khi bài viết chính lên sóng trên Fanpage.
    """
    try:
        cmd = [
            sys.executable, "-X", "utf8", str( Path(__file__).resolve() ),
            "--page-id", str(page_id),
            "--media-path", str(media_path),
            "--media-type", str(media_type),
            "--source-post-id", str(source_post_id or ""),
            "--caption", str(caption or "")[:1200],
        ]
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        return True
    except Exception as e:
        print(f"[spawn_auto_story_background] {e}", file=sys.stderr)
        return False


if __name__ == "__main__":
    import argparse
    from fb_video_publisher import get_page_credentials

    parser = argparse.ArgumentParser(description="Publish Facebook Page Story (Photo/Video 9:16)")
    parser.add_argument("--page-id", required=True)
    parser.add_argument("--media-path", required=True)
    parser.add_argument("--media-type", default="photo", choices=["photo", "video"])
    parser.add_argument("--caption", default="")
    parser.add_argument("--source-post-id", default="")
    args = parser.parse_args()

    tok = ""
    for store_path in [
        SERVER_DIR / "fb_seeding_pages.json",
        DATA_DIR / "clients" / "client_pages_tokens.json",
        DATA_DIR / "fb_via_phuong_que_tokens.json",
    ]:
        if tok or not store_path.exists():
            continue
        try:
            s_data = json.loads(store_path.read_text(encoding="utf-8"))
            pages_list = s_data.get("pages", s_data) if isinstance(s_data, dict) else s_data
            if isinstance(pages_list, dict):
                pages_list = list(pages_list.values())
            for p in pages_list:
                if not isinstance(p, dict):
                    continue
                pid = str(p.get("page_id") or p.get("id") or "")
                ptok = str(p.get("access_token") or p.get("token") or "")
                if pid == str(args.page_id) and ptok:
                    tok = ptok
                    break
        except Exception:
            pass

    if not tok:
        print(json.dumps({"ok": False, "error": f"No token found for page {args.page_id}"}))
        sys.exit(1)

    res = publish_page_story(
        page_id=args.page_id,
        page_token=tok,
        media_path=args.media_path,
        media_type=args.media_type,
        caption=args.caption,
        source_post_id=args.source_post_id,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
