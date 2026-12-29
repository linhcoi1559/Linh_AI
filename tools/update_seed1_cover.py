#!/usr/bin/env python3
"""
Thiết kế & cập nhật ảnh bìa mới chuẩn điện ảnh cho tài khoản phụ `seed1` (Nguyễn Diệu Linh) - L&A Sport.
Render bằng HTML/CSS + Playwright Chrome, khử dấu vết AI + nạp EXIF iPhone, rồi upload lên Facebook.
"""
from __future__ import annotations

import argparse
import base64
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright
from server.anti_ai_cleaner import clean_image_anti_ai
from tools import fb_personal_publisher as fb_pub

PRODUCTS_DIR = ROOT / "la-sport" / "products"
LOGS_DIR = ROOT / "data" / "fb_personal_logs"
DEFAULT_BG = PRODUCTS_DIR / "cover_bg_cinema.jpg"
RAW_OUT = PRODUCTS_DIR / "seed1_cover_v2_raw.png"
CLEAN_OUT = PRODUCTS_DIR / "seed1_cover_v2_clean.jpg"
PROFILE_URL = "https://www.facebook.com/profile.php?id=61595125730797&locale=vi_VN"


def build_cover_html(bg_path: Path) -> str:
    bg_b64 = base64.b64encode(bg_path.read_bytes()).decode("ascii")
    mime = "image/jpeg" if bg_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1640px;
    height: 624px;
    overflow: hidden;
    font-family: "Segoe UI", "Be Vietnam Pro", "Montserrat", Arial, sans-serif;
    background: #060d1a;
  }}
  .canvas {{
    position: relative;
    width: 1640px;
    height: 624px;
    background-image: url("data:{mime};base64,{bg_b64}");
    background-size: cover;
    background-position: center center;
  }}
  /* Gradient tối mượt bên trái để chữ nổi bật, giữ nguyên sân cỏ ánh đèn bên phải */
  .overlay {{
    position: absolute;
    inset: 0;
    background:
      linear-gradient(90deg, rgba(5, 11, 22, 0.90) 0%, rgba(7, 17, 34, 0.74) 44%, rgba(7, 17, 34, 0.25) 78%, rgba(5, 11, 22, 0.15) 100%),
      linear-gradient(180deg, rgba(5, 11, 22, 0.28) 0%, rgba(5, 11, 22, 0.05) 55%, rgba(5, 11, 22, 0.55) 100%);
  }}
  .content {{
    position: relative;
    z-index: 2;
    width: 100%;
    height: 100%;
    padding: 108px 110px 105px 110px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    align-items: flex-start;
  }}
  .eyebrow {{
    display: inline-flex;
    align-items: center;
    gap: 14px;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 4.5px;
    color: #cbd5e1;
    text-transform: uppercase;
    margin-bottom: 18px;
  }}
  .eyebrow-bar {{
    width: 42px;
    height: 3px;
    background: #f5b700;
    border-radius: 2px;
    box-shadow: 0 0 12px rgba(245, 183, 0, 0.6);
  }}
  .brand {{
    font-size: 92px;
    font-weight: 900;
    letter-spacing: 2px;
    line-height: 1.0;
    color: #ffffff;
    text-shadow: 0 6px 28px rgba(0, 0, 0, 0.55);
    margin-bottom: 18px;
  }}
  .brand span {{
    color: #f5b700;
    text-shadow: 0 0 28px rgba(245, 183, 0, 0.35), 0 6px 28px rgba(0, 0, 0, 0.55);
  }}
  .subtitle {{
    font-size: 31px;
    font-weight: 500;
    color: #e2e8f0;
    letter-spacing: 0.4px;
    margin-bottom: 26px;
    text-shadow: 0 2px 12px rgba(0, 0, 0, 0.6);
  }}
  .highlights {{
    display: flex;
    align-items: center;
    gap: 24px;
    font-size: 22px;
    font-weight: 600;
    color: #f8fafc;
    margin-bottom: 30px;
  }}
  .dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #f5b700;
    box-shadow: 0 0 10px rgba(245, 183, 0, 0.8);
  }}
  .contact {{
    display: inline-flex;
    align-items: center;
    gap: 14px;
    padding: 14px 28px;
    border: 1.5px solid rgba(245, 183, 0, 0.75);
    background: rgba(10, 20, 38, 0.55);
    backdrop-filter: blur(8px);
    border-radius: 10px;
    font-size: 24px;
    font-weight: 700;
    color: #ffffff;
    letter-spacing: 0.6px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
  }}
  .contact-label {{
    color: #f5b700;
    font-weight: 800;
    text-transform: uppercase;
    font-size: 19px;
    letter-spacing: 1.5px;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="overlay"></div>
    <div class="content">
      <div class="eyebrow">
        <span class="eyebrow-bar"></span>
        <span>Tây Hồ · Ba Đình · Hà Nội</span>
      </div>
      <div class="brand">L&amp;A <span>SPORT</span></div>
      <div class="subtitle">Áo Bóng Đá Tuyển Quốc Gia · CLB · Đặt Đội Theo Yêu Cầu</div>
      <div class="highlights">
        <span>Đủ size S - XXL</span>
        <span class="dot"></span>
        <span>In tên số sắc nét</span>
        <span class="dot"></span>
        <span>Ship nhanh toàn quốc</span>
      </div>
      <div class="contact">
        <span class="contact-label">Hotline / Zalo</span>
        <span>0389.586.668</span>
      </div>
    </div>
  </div>
</body>
</html>
"""


def render_and_clean_cover(bg_path: Path) -> Path:
    html = build_cover_html(bg_path)
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1640, "height": 624}, device_scale_factor=1)
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(300)
        page.screenshot(path=str(RAW_OUT), type="png")
        browser.close()

    clean_path = clean_image_anti_ai(
        str(RAW_OUT),
        str(CLEAN_OUT),
        profile_name="iphone_15_pro_max",
        quality=96,
        noise_sigma=0.6,
        upscale=1.0,
        remove_watermark=False,
    )
    return Path(clean_path)


def upload_cover_to_seed1(cover_path: Path, headless: bool = True) -> Path:
    profile_dir = fb_pub.get_profile_path("seed1")
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    after_shot = LOGS_DIR / "seed1_cover_v2_after.png"

    with sync_playwright() as p:
        ctx = fb_pub.get_browser_context(p, profile_dir, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(PROFILE_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4500)

        edit_btn = None
        for sel in [
            'div[role="button"]:has-text("Chỉnh sửa ảnh bìa")',
            'div[role="button"]:has-text("Thêm ảnh bìa")',
            'div[role="button"]:has-text("Edit cover photo")',
            'span:has-text("Chỉnh sửa ảnh bìa")',
        ]:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible():
                edit_btn = loc
                break
        if edit_btn is None:
            err_shot = LOGS_DIR / "seed1_cover_v2_err_no_edit_btn.png"
            page.screenshot(path=str(err_shot))
            ctx.close()
            raise RuntimeError(f"Không tìm thấy nút Chỉnh sửa ảnh bìa. Xem {err_shot}")

        edit_btn.click()
        page.wait_for_timeout(1800)

        upload_btn = None
        for sel in [
            'div[role="menuitem"]:has-text("Tải ảnh lên")',
            'span:has-text("Tải ảnh lên")',
            'div[role="menuitem"]:has-text("Upload photo")',
            'span:has-text("Upload photo")',
        ]:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible():
                upload_btn = loc
                break

        if upload_btn is None:
            err_shot = LOGS_DIR / "seed1_cover_v2_err_no_upload_btn.png"
            page.screenshot(path=str(err_shot))
            ctx.close()
            raise RuntimeError(f"Không tìm thấy nút Tải ảnh lên. Xem {err_shot}")

        with page.expect_file_chooser(timeout=15000) as fc_info:
            upload_btn.click()
        fc_info.value.set_files(str(cover_path))
        page.wait_for_timeout(5000)

        save_btn = None
        for sel in [
            '[aria-label="Lưu thay đổi"]',
            'div[role="button"]:has-text("Lưu thay đổi")',
            'button:has-text("Lưu thay đổi")',
            'span:has-text("Lưu thay đổi")',
            '[aria-label="Save changes"]',
            'div[role="button"]:has-text("Save changes")',
            'button:has-text("Save changes")',
        ]:
            loc = page.locator(sel).last
            if loc.count() > 0 and loc.is_visible():
                save_btn = loc
                break
        if save_btn is None:
            for txt in ("Lưu thay đổi", "Save changes"):
                loc = page.get_by_text(txt, exact=True).last
                if loc.count() > 0 and loc.is_visible():
                    save_btn = loc
                    break

        if save_btn is None:
            err_shot = LOGS_DIR / "seed1_cover_v2_err_no_save_btn.png"
            page.screenshot(path=str(err_shot))
            ctx.close()
            raise RuntimeError(f"Không tìm thấy nút Lưu thay đổi. Xem {err_shot}")

        save_btn.click()
        page.wait_for_timeout(6000)

        page.goto(PROFILE_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4500)
        page.screenshot(path=str(after_shot))
        ctx.close()
    return after_shot


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bg", default=str(DEFAULT_BG))
    parser.add_argument("--render-only", action="store_true")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()

    bg_path = Path(args.bg)
    if not bg_path.exists():
        raise FileNotFoundError(f"Chưa có ảnh nền: {bg_path}")

    clean_cover = render_and_clean_cover(bg_path)
    print(f"RENDERED_AND_CLEANED: {clean_cover}")
    if args.render_only:
        return

    after_shot = upload_cover_to_seed1(clean_cover, headless=not args.headed)
    print(f"UPLOADED_COVER_SHOT: {after_shot}")
    fb_pub.send_telegram_file(
        after_shot,
        caption="✅ Đã thay ảnh bìa mới chuẩn điện ảnh (đã khử AI) cho trang cá nhân Nguyễn Diệu Linh (seed1) - L&A Sport.",
    )


if __name__ == "__main__":
    main()
