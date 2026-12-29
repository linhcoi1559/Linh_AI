"""
=============================================================================
TIKTOK PLAYWRIGHT PUBLISHER - NOVA MEDIA AUTOMATION
=============================================================================
Bộ công cụ tự động hóa đăng video TikTok chuẩn hóa cho nhiều kênh khách hàng
bằng trình duyệt Playwright Chrome thực trên máy công ty 24/24.

Tính năng:
1. Đa tài khoản: Mỗi kênh 1 Chrome Profile riêng biệt, cookie vĩnh viễn.
2. Đăng công khai (Public) 100% không qua xét duyệt Developer App.
3. Tự động phát hiện iframe upload, thanh tiến trình, nhập Caption/Hashtags.
4. Tự động chụp mã QR gửi về Telegram để quét bằng điện thoại cực nhanh.
5. Chụp ảnh bằng chứng đăng bài và gửi báo cáo trực tiếp về Telegram.
6. Chạy ngầm 100% (headless) sau khi đăng nhập phiên ban đầu.
=============================================================================
"""
from __future__ import annotations
from nova_media_quality import editorial_block_reason

import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

# Đảm bảo import được Playwright
try:
    from playwright.sync_api import sync_playwright, Page, BrowserContext, TimeoutError as PlaywrightTimeoutError
except ImportError:
    print("❌ Lỗi: Chưa cài đặt thư viện playwright trong môi trường Python hiện tại.")
    print("Chạy lệnh: .venv\\Scripts\\python.exe -m pip install playwright")
    sys.exit(1)

# Các thư mục cấu hình và lưu trữ
try:
    from tools.publish_dedup_guard import PublishAccountLock, find_recent_duplicate, record_published
except ImportError:
    from publish_dedup_guard import PublishAccountLock, find_recent_duplicate, record_published

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROFILES_DIR = DATA_DIR / "tiktok_profiles"
LOGS_DIR = DATA_DIR / "tiktok_logs"
ACCOUNTS_FILE = DATA_DIR / "tiktok_accounts.json"

PROFILES_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
TELEGRAM_API_PORT = os.environ.get("JAVIS_PORT", "7788")


# ---------------------------------------------------------------------------
# Telegram Notification Helpers
# ---------------------------------------------------------------------------
def notify_telegram(message: str, chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    """Gửi tin nhắn thông báo về Telegram qua endpoint file hoặc Bot API."""
    badge = DATA_DIR / "tiktok_badge.png"
    if badge.exists():
        return send_telegram_file(badge, caption=message, chat_id=chat_id)
    try:
        from tg_notify import send_telegram_text

        return send_telegram_text(message, chat_id=chat_id)
    except Exception:
        return False


def send_telegram_file(file_path: Path | str, caption: str = "", chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    """Gửi ảnh hoặc video bằng chứng về Telegram."""
    try:
        url = f"http://127.0.0.1:{TELEGRAM_API_PORT}/telegram/send-file"
        data = {
            "path": str(Path(file_path).resolve()),
            "caption": caption,
            "chat_id": chat_id,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=15) as response:
            return response.status == 200
    except Exception as e:
        print(f"⚠️ Không thể gửi Telegram file: {e}")
        return False


# ---------------------------------------------------------------------------
# Accounts Registry Helpers
# ---------------------------------------------------------------------------
def load_accounts() -> Dict[str, Any]:
    """Đọc dữ liệu các tài khoản TikTok đã đăng ký."""
    if not ACCOUNTS_FILE.exists():
        initial = {"accounts": {}, "updated_at": datetime.datetime.now().isoformat()}
        save_accounts(initial)
        return initial
    try:
        return json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"accounts": {}, "updated_at": datetime.datetime.now().isoformat()}


def save_accounts(data: Dict[str, Any]) -> None:
    """Lưu dữ liệu danh sách tài khoản TikTok."""
    data["updated_at"] = datetime.datetime.now().isoformat()
    ACCOUNTS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_profile_path(account_id: str) -> Path:
    """Trả về thư mục profile Chrome của tài khoản."""
    safe_slug = re.sub(r"[^a-zA-Z0-9_\-]", "_", account_id.strip().lower())
    profile_dir = PROFILES_DIR / safe_slug
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


# ---------------------------------------------------------------------------
# Core Playwright Browser Engine
# ---------------------------------------------------------------------------
def get_browser_context(playwright_instance, profile_dir: Path, headless: bool = True) -> BrowserContext:
    """
    Khởi tạo Chrome persistent context với đầy đủ cờ chống phát hiện bot.
    Dùng Chrome thật được cài đặt trên Windows.
    """
    args = [
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--lang=vi-VN,vi,en-US,en",
    ]
    if not headless:
        args.append("--start-maximized")

    last_err: Optional[Exception] = None
    for attempt in range(3):
        try:
            context = playwright_instance.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir.resolve()),
                channel="chrome",
                headless=headless,
                args=args,
                viewport=None if not headless else {"width": 1440, "height": 900},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            )
            return context
        except Exception as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(5)
    raise last_err  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Action 1: Đăng nhập tài khoản & Lưu phiên (Interactive Login with QR Code)
# ---------------------------------------------------------------------------
def login_account(
    account_id: str,
    timeout_seconds: int = 300,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    headless: bool = False,
) -> bool:
    """
    Mở trình duyệt Chrome trên máy công ty, chuyển sang giao diện Mã QR,
    chụp ảnh mã QR gửi trực tiếp về Telegram cho người dùng quét trên điện thoại.
    Tự động phát hiện khi đăng nhập thành công và lưu session vào profile.
    """
    profile_dir = get_profile_path(account_id)
    print("=" * 65)
    print(f"🚀 MỞ TIẾN TRÌNH ĐĂNG NHẬP CHO KÊNH TIKTOK: [{account_id}]")
    print(f"📁 Thư mục Profile: {profile_dir}")
    print("=" * 65)

    notify_telegram(
        f"⏳ **Bắt đầu quá trình đăng nhập kênh TikTok: [{account_id}]**\n\n"
        f"Hệ thống đang mở trình duyệt Chrome trên máy công ty và lấy mã QR cho anh...\n"
        f"Vui lòng đợi vài giây để nhận ảnh mã QR!",
        chat_id=chat_id,
    )

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()

        login_url = "https://www.tiktok.com/login"
        print(f"Đang điều hướng tới: {login_url}")
        page.goto(login_url, timeout=60000)
        page.wait_for_timeout(3500)

        # Chuyển sang tab "Sử dụng mã QR"
        print("Đang tìm nút 'Sử dụng mã QR'...")
        qr_btn = page.locator('text=/Sử dụng mã QR|QR code/i').first
        if qr_btn.count() > 0:
            qr_btn.click()
            page.wait_for_timeout(3000)
            print("Đã bấm chọn 'Sử dụng mã QR'.")

        # Chụp ảnh mã QR gửi về Telegram
        qr_screenshot = LOGS_DIR / f"tiktok_qr_{account_id}.png"
        qr_sent = False

        # Thử chụp canvas hoặc container chứa QR
        try:
            canvas = page.locator('canvas').first
            if canvas.count() > 0:
                parent_box = canvas.locator('xpath=../..')
                if parent_box.count() > 0:
                    parent_box.screenshot(path=str(qr_screenshot))
                else:
                    canvas.screenshot(path=str(qr_screenshot))
                qr_sent = True
            else:
                # Chụp toàn màn hình modal
                page.screenshot(path=str(qr_screenshot))
                qr_sent = True
        except Exception as e:
            print(f"Lỗi chụp QR: {e}")
            page.screenshot(path=str(qr_screenshot))
            qr_sent = True

        if qr_sent and qr_screenshot.exists():
            caption_qr = (
                f"📱 **MÃ QR ĐĂNG NHẬP TIKTOK - KÊNH [{account_id}]**\n\n"
                f"Anh mở ứng dụng TikTok trên điện thoại (đã chọn đúng kênh **{account_id}**):\n"
                f"1️⃣ Vào tab **Hồ sơ** (Profile)\n"
                f"2️⃣ Bấm Menu **3 gạch** ở góc trên bên phải\n"
                f"3️⃣ Chọn **Mã QR của tôi**\n"
                f"4️⃣ Bấm biểu tượng **Quét mã** ở góc trên bên phải và quét mã này (hoặc lưu ảnh quét từ Album)\n"
                f"5️⃣ Bấm nút đỏ **Xác nhận / Confirm** trên điện thoại để duyệt đăng nhập!\n\n"
                f"*(Mã QR có hiệu lực trong khoảng 60-90 giây. Khi quét xong Nova sẽ tự động lưu phiên vĩnh viễn)*"
            )
            send_telegram_file(qr_screenshot, caption=caption_qr, chat_id=chat_id)
            print(f"📸 Đã gửi ảnh mã QR về Telegram ({qr_screenshot})!")

        # Vòng lặp chờ người dùng quét mã đăng nhập
        start_time = time.time()
        logged_in = False
        last_refresh_check = time.time()

        print("Đang chờ quét mã QR trên điện thoại...")

        while time.time() - start_time < timeout_seconds:
            time.sleep(2.5)

            # Kiểm tra xem user có đóng trình duyệt bằng tay không (nếu có UI)
            try:
                if page.is_closed() or not context.pages:
                    print("⚠️ Trình duyệt đã bị đóng.")
                    break
            except Exception:
                break

            current_url = page.url

            # Kiểm tra cookie phiên thực sự (chỉ có khi đã đăng nhập thành công)
            cookies = context.cookies()
            has_session_cookie = any(
                c.get("name") in ["sessionid", "sessionid_ss", "sid_tt"] for c in cookies
            )

            # Kiểm tra URL điều hướng (nếu đã rời khỏi login sang trang chủ hoặc creator center)
            not_in_login = "login" not in current_url and "tiktok.com" in current_url and not current_url.endswith("/login")

            if has_session_cookie or not_in_login:
                print(f"✅ Phát hiện đăng nhập thành công! URL: {page.url}")

                # Điều hướng thử vào Creator Center Upload để khởi tạo đầy đủ phiên làm việc
                try:
                    page.goto("https://www.tiktok.com/creator-center/upload?from=upload", timeout=30000)
                    page.wait_for_timeout(4000)
                except Exception:
                    pass

                # Chụp ảnh xác thực phiên đăng nhập
                screenshot_success = LOGS_DIR / f"login_success_{account_id}_{int(time.time())}.png"
                page.screenshot(path=str(screenshot_success))

                # Cập nhật danh sách tài khoản
                db = load_accounts()
                db["accounts"][account_id] = {
                    "account_id": account_id,
                    "profile_dir": str(profile_dir.resolve()),
                    "status": "active",
                    "last_login": datetime.datetime.now().isoformat(),
                    "total_posts": db["accounts"].get(account_id, {}).get("total_posts", 0),
                }
                save_accounts(db)

                send_telegram_file(
                    screenshot_success,
                    caption=(
                        f"🎉 **ĐĂNG NHẬP TIKTOK KÊNH [{account_id}] THÀNH CÔNG!**\n\n"
                        f"Phiên làm việc (Cookie/Session) đã được lưu vĩnh viễn trên máy công ty.\n"
                        f"Từ bây giờ Nova có thể tự động xuất bản video công khai lên kênh này bất kỳ lúc nào!"
                    ),
                    chat_id=chat_id,
                )
                logged_in = True
                break

            # Kiểm tra nếu mã QR bị hết hạn (TikTok hiện nút 'Nhấn để làm mới')
            if time.time() - last_refresh_check > 50:
                last_refresh_check = time.time()
                try:
                    refresh_btn = page.locator('text=/làm mới|refresh|nhấn để làm mới/i').first
                    if refresh_btn.count() > 0 and refresh_btn.is_visible():
                        print("Mã QR hết hạn, đang nhấn làm mới...")
                        refresh_btn.click()
                        page.wait_for_timeout(2500)
                        # Chụp lại QR mới và gửi
                        canvas = page.locator('canvas').first
                        if canvas.count() > 0:
                            parent_box = canvas.locator('xpath=../..')
                            if parent_box.count() > 0:
                                parent_box.screenshot(path=str(qr_screenshot))
                            else:
                                canvas.screenshot(path=str(qr_screenshot))
                            send_telegram_file(
                                qr_screenshot,
                                caption=f"🔄 **Mã QR TikTok kênh [{account_id}] đã được làm mới.**\nAnh quét mã mới này nhé!",
                                chat_id=chat_id,
                            )
                except Exception:
                    pass

        context.close()

        if logged_in:
            print(f"✅ Hoàn tất! Kênh [{account_id}] đã sẵn sàng để tự động xuất bản video.")
            return True
        else:
            print(f"❌ Hết thời gian chờ ({timeout_seconds}s) hoặc chưa hoàn tất đăng nhập.")
            notify_telegram(
                f"⚠️ Kênh TikTok [{account_id}] chưa hoàn tất quét mã hoặc đã hết thời gian chờ.",
                chat_id=chat_id,
            )
            return False


# ---------------------------------------------------------------------------
# Action 2: Kiểm tra trạng thái đăng nhập (Check Session)
# ---------------------------------------------------------------------------
def check_session(account_id: str, headless: bool = True) -> Dict[str, Any]:
    """Kiểm tra xem session của kênh TikTok còn sống hay đã bị logout."""
    profile_dir = get_profile_path(account_id)
    if not profile_dir.exists():
        return {"account_id": account_id, "logged_in": False, "error": "Profile chưa tồn tại"}

    print(f"🔍 Đang kiểm tra phiên đăng nhập cho kênh: [{account_id}]...")

    with sync_playwright() as p:
        try:
            context = get_browser_context(p, profile_dir, headless=headless)
            page = context.pages[0] if context.pages else context.new_page()

            page.goto("https://www.tiktok.com/creator-center/upload?from=upload", timeout=45000)
            page.wait_for_timeout(4000)

            current_url = page.url
            is_login_page = "login" in current_url
            logged_in = not is_login_page and ("creator-center/upload" in current_url or "/upload" in current_url)

            # Cập nhật status
            db = load_accounts()
            if account_id in db.get("accounts", {}):
                db["accounts"][account_id]["status"] = "active" if logged_in else "need_login"
                db["accounts"][account_id]["last_checked"] = datetime.datetime.now().isoformat()
                save_accounts(db)

            context.close()
            return {
                "account_id": account_id,
                "logged_in": logged_in,
                "current_url": current_url,
                "status": "active" if logged_in else "need_login",
            }
        except Exception as e:
            return {"account_id": account_id, "logged_in": False, "error": str(e)}


# ---------------------------------------------------------------------------
# Action 3: Tự động Tải lên & Đăng Video (Upload & Publish)
# ---------------------------------------------------------------------------
def upload_and_publish(
    account_id: str,
    video_path: str | Path,
    caption: str,
    privacy: str = "PUBLIC",
    allow_comments: bool = True,
    allow_duet: bool = True,
    allow_stitch: bool = True,
    headless: bool = True,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Tự động hóa hoàn toàn quy trình tải video lên TikTok Creator Center và nhấn Đăng công khai.
    """
    video_file = Path(video_path).resolve()
    content_hold = editorial_block_reason(video_file)
    if content_hold:
        return {"success":False,"editorial_hold":True,"error":content_hold}

    if not video_file.is_file():
        err_msg = f"❌ Tệp video không tồn tại: {video_file}"
        print(err_msg)
        return {"success": False, "error": err_msg}

    if not force:
        dup = find_recent_duplicate(
            "tiktok",
            account_id,
            media_path=video_file,
            title_or_caption=caption,
        )
        if dup:
            return {
                "success": True,
                "skipped": True,
                "duplicate_blocked": True,
                "account_id": account_id,
                "video": str(video_file),
                "caption": caption,
                "reason": f"Chong trung lap TikTok: da dang luc {dup.get('at')}",
            }

    with PublishAccountLock("tiktok", account_id, stale_sec=900, wait_sec=120) as pub_lock:
        if not pub_lock.acquired:
            return {"success": False, "error": f"Dang co tien trinh khac dang tai video len TikTok [{account_id}]."}
        return _upload_and_publish_inner(
            account_id=account_id,
            video_file=video_file,
            caption=caption,
            privacy=privacy,
            allow_comments=allow_comments,
            allow_duet=allow_duet,
            allow_stitch=allow_stitch,
            headless=headless,
            chat_id=chat_id,
        )


def _is_valid_publish_button(cand, viewport_w: int) -> bool:
    """Xác nhận phần tử đúng là nút Đăng ở cuối form, không phải nút Posts ở menu trái."""
    try:
        if not cand.is_visible() or not cand.is_enabled():
            return False
        if (cand.get_attribute("aria-disabled") or "").lower() == "true":
            return False
        text = " ".join((cand.inner_text() or "").split()).strip().lower()
        if text in ("posts", "upload", "home", "analytics", "comments", "exit", "cancel", "discard", "replace"):
            return False
        if text and text not in ("post", "đăng", "đăng video", "post now", "đăng ngay"):
            return False
        in_nav = cand.evaluate(
            "el => Boolean(el.closest('nav, aside, [data-e2e*=\"sidebar\" i], [class*=\"sidebar\" i]'))"
        )
        if in_nav:
            return False
        e2e = (cand.get_attribute("data-e2e") or "").strip().lower()
        box = cand.bounding_box()
        if not box:
            return False
        if e2e != "post_video_button" and viewport_w >= 1000 and box.get("x", 0) < 80:
            return False
        return True
    except Exception:
        return False


def _find_publish_button(page: Page):
    """Tìm đúng nút Đăng video trên TikTok Studio (ưu tiên data-e2e và khớp chính xác nhãn)."""
    post_selectors = [
        'button[data-e2e="post_video_button"]',
        'div[data-e2e="post_video_button"]',
        '[data-e2e="post_video_button"]',
        'button:text-is("Đăng")',
        'button:text-is("Post")',
        '[role="button"]:text-is("Đăng")',
        '[role="button"]:text-is("Post")',
    ]
    try:
        viewport_w = int(page.evaluate("() => window.innerWidth || 1440"))
    except Exception:
        viewport_w = 1440

    scopes = [page, *page.frames]
    for p_sel in post_selectors:
        for scope in scopes:
            try:
                loc = scope.locator(p_sel)
                cnt = min(loc.count(), 10)
                for idx in range(cnt):
                    cand = loc.nth(idx)
                    if _is_valid_publish_button(cand, viewport_w):
                        return cand
            except Exception:
                continue
    return None


def _norm_match_text(text: str) -> str:
    cleaned = re.sub(r"[^\w\sÀ-ỹ]", " ", (text or "").lower(), flags=re.UNICODE)
    return " ".join(cleaned.split())


def _fetch_published_video_url(page: Page, caption: str) -> str:
    """Mở TikTok Studio Posts (và trang kênh nếu cần) để lấy chính xác URL video vừa đăng."""
    norm_cap = _norm_match_text(caption)
    cap_prefix = norm_cap[:28].strip()
    cap_words = " ".join(norm_cap.split()[:5]).strip()

    for attempt in range(5):
        try:
            if attempt == 0:
                page.goto("https://www.tiktok.com/tiktokstudio/content", timeout=45000)
            else:
                page.reload(timeout=45000)
            page.wait_for_timeout(4000)
        except Exception:
            continue

        try:
            items = page.evaluate(
                """() => {
                    return Array.from(document.querySelectorAll('a[href*="/video/"]')).slice(0, 12).map(a => {
                        const row = a.closest('tr, [class*="row" i], [class*="item" i], div') || a;
                        return {
                            href: a.href || '',
                            text: (a.innerText || row.innerText || '').trim().slice(0, 180)
                        };
                    });
                }"""
            )
        except Exception:
            items = []

        for item in items:
            href = (item.get("href") or "").split("?")[0].strip()
            if "/video/" not in href:
                continue
            item_norm = _norm_match_text(item.get("text") or "")
            if cap_prefix and len(cap_prefix) >= 10 and cap_prefix in item_norm:
                return href
            if cap_words and len(cap_words) >= 10 and cap_words in item_norm:
                return href
            item_head = item_norm[:24].strip()
            if len(item_head) >= 12 and item_head in norm_cap:
                return href

    # Fallback: nếu tìm được handle từ danh sách bài, thử mở trang @handle kiểm tra bài đầu
    try:
        handle = ""
        for item in items if "items" in locals() else []:
            m = re.search(r"tiktok\.com/(@[^/]+)/video/", item.get("href") or "")
            if m:
                handle = m.group(1)
                break
        if handle:
            page.goto(f"https://www.tiktok.com/{handle}", timeout=45000)
            page.wait_for_timeout(4000)
            plinks = page.evaluate(
                """() => Array.from(document.querySelectorAll('a[href*="/video/"]')).slice(0, 8).map(a => ({
                    href: (a.href || '').split('?')[0],
                    alt: (a.querySelector('img')?.alt || a.getAttribute('title') || a.innerText || '').trim()
                }))"""
            )
            for item in plinks:
                href = item.get("href") or ""
                alt_norm = _norm_match_text(item.get("alt") or "")
                if "/video/" in href and cap_words and len(cap_words) >= 10 and cap_words in alt_norm:
                    return href
    except Exception:
        pass
    return ""


def _upload_and_publish_inner(
    account_id: str,
    video_file: Path,
    caption: str,
    privacy: str,
    allow_comments: bool,
    allow_duet: bool,
    allow_stitch: bool,
    headless: bool,
    chat_id: str,
) -> Dict[str, Any]:

    profile_dir = get_profile_path(account_id)
    timestamp_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_prefix = LOGS_DIR / f"post_{account_id}_{timestamp_str}"

    print("=" * 65)
    print(f"🎬 BẮT ĐẦU ĐĂNG VIDEO LÊN KÊNH: [{account_id}]")
    print(f"📹 Tệp video: {video_file.name} ({round(video_file.stat().st_size / (1024*1024), 2)} MB)")
    print(f"📝 Caption: {caption[:60]}...")
    print(f"👁️ Quyền riêng tư: {privacy}")
    print("=" * 65)

    if os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
        notify_telegram(
            f"⏳ **Bắt đầu tải video lên kênh TikTok [{account_id}]**\n"
            f"- Video: `{video_file.name}`\n"
            f"- Caption: {caption[:80]}...\n"
            f"- Chế độ: **{privacy}** (Công khai)",
            chat_id=chat_id,
        )

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            # 1. Mở trang tải lên
            print("1. Đang truy cập TikTok Creator Center Upload...")
            page.goto("https://www.tiktok.com/creator-center/upload?from=upload", timeout=60000)
            page.wait_for_timeout(4000)

            # Kiểm tra xem có bị chuyển về trang login không
            if "login" in page.url:
                err_msg = f"❌ Kênh [{account_id}] đã hết hạn phiên đăng nhập. Vui lòng chạy lệnh login lại."
                print(err_msg)
                notify_telegram(f"⚠️ Kênh TikTok [{account_id}] đã hết hạn đăng nhập. Cần xác thực lại.", chat_id=chat_id)
                context.close()
                return {"success": False, "error": err_msg}

            # 2. Tìm input file và nạp video
            print("2. Đang tìm nút tải tệp video lên...")
            file_input = None

            # Tìm trong top-level
            if page.locator('input[type="file"]').count() > 0:
                file_input = page.locator('input[type="file"]').first
            else:
                # Tìm trong các iframe con
                for frame in page.frames:
                    if frame.locator('input[type="file"]').count() > 0:
                        file_input = frame.locator('input[type="file"]').first
                        print(f"Phát hiện file input trong iframe: {frame.name or frame.url}")
                        break

            if not file_input:
                try:
                    page.wait_for_selector('input[type="file"]', timeout=15000)
                    file_input = page.locator('input[type="file"]').first
                except Exception:
                    pass

            if not file_input:
                screenshot_err = f"{log_prefix}_no_file_input.png"
                page.screenshot(path=screenshot_err)
                err_msg = "Không tìm thấy ô chọn tệp tải video lên trên trang TikTok."
                context.close()
                return {"success": False, "error": err_msg, "screenshot": screenshot_err}

            print("Đang nạp video vào trình duyệt...")
            file_input.set_input_files(str(video_file))

            # 3. Đợi quá trình tải lên và xử lý video
            print("3. Đang đợi video tải lên và hoàn tất xử lý...")
            page.wait_for_timeout(8000)

            # Chụp ảnh tiến độ upload
            progress_shot = f"{log_prefix}_uploading.png"
            try:
                page.screenshot(path=progress_shot)
            except Exception:
                pass

            # Đợi ô nhập Caption xuất hiện
            print("4. Đang tìm và điền nội dung Caption...")
            caption_elem = None
            caption_selectors = [
                'div[contenteditable="true"]',
                '.notranslate.public-DraftEditor-content',
                'div[data-placeholder]',
                'textarea[placeholder*="caption"]',
                'textarea',
            ]

            target_frame = page
            for sel in caption_selectors:
                if page.locator(sel).count() > 0:
                    caption_elem = page.locator(sel).first
                    target_frame = page
                    break
                for frame in page.frames:
                    if frame.locator(sel).count() > 0:
                        caption_elem = frame.locator(sel).first
                        target_frame = frame
                        break
                if caption_elem:
                    break

            if caption_elem:
                # Đóng/gỡ tour hướng dẫn hoặc modal popup lần đầu của TikTok Studio nếu đang che ô nhập
                try:
                    for btn_sel in (
                        '#react-joyride-portal button[data-action="skip"]',
                        '#react-joyride-portal button[data-action="close"]',
                        '#react-joyride-portal button[aria-label="Close"]',
                        '#react-joyride-portal button:has-text("Skip")',
                        '#react-joyride-portal button:has-text("Got it")',
                        '#react-joyride-portal button:has-text("Đã hiểu")',
                        '#react-joyride-portal button:has-text("Bỏ qua")',
                        '[role="dialog"] button:has-text("Got it")',
                        '[role="dialog"] button:has-text("Đã hiểu")',
                        'button:text-is("Got it")',
                        'button:text-is("Đã hiểu")',
                    ):
                        btn = page.locator(btn_sel).first
                        if btn.count() > 0 and btn.is_visible():
                            btn.click(timeout=2000)
                            page.wait_for_timeout(400)
                            break
                    if page.locator('#react-joyride-portal, .react-joyride__overlay').count() > 0:
                        page.evaluate(
                            "document.querySelectorAll('#react-joyride-portal, .react-joyride__overlay').forEach(el => { el.style.pointerEvents = 'none'; el.style.visibility = 'hidden'; })"
                        )
                        page.wait_for_timeout(300)
                except Exception:
                    pass

                caption_elem.click()
                page.wait_for_timeout(500)
                # Xóa sạch text mặc định
                page.keyboard.press("Control+A")
                page.wait_for_timeout(200)
                page.keyboard.press("Backspace")
                page.wait_for_timeout(300)

                # Nhập caption mới với tốc độ gõ tự nhiên
                print(f"Đang gõ caption ({len(caption)} ký tự)...")
                page.keyboard.type(caption, delay=20)
                page.wait_for_timeout(600)
                # Đóng popup gợi ý hashtag (nếu đang mở) để không che nút bên dưới
                try:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(400)
                except Exception:
                    pass
            else:
                print("⚠️ Cảnh báo: Không định vị được ô Caption, bỏ qua bước nhập text.")

            # 5. Cấu hình Quyền riêng tư (Privacy)
            print("5. Thiết lập quyền riêng tư: CÔNG KHAI...")
            try:
                public_radio = page.locator(
                    'label:has-text("Công khai"), label:has-text("Public"), '
                    '[role="radio"]:has-text("Công khai"), [role="radio"]:has-text("Public")'
                ).first
                if public_radio.count() > 0:
                    public_radio.click()
            except Exception:
                pass

            # 6. Chờ nút Đăng (Post) sáng lên (loại trừ triệt để nút "Posts" ở thanh menu trái)
            print("6. Đợi nút ĐĂNG sẵn sàng...")
            post_button = None
            max_wait_upload = 90
            start_wait = time.time()
            while time.time() - start_wait < max_wait_upload:
                post_button = _find_publish_button(page)
                if post_button:
                    break
                time.sleep(3)

            ready_shot = f"{log_prefix}_ready_to_post.png"
            try:
                page.screenshot(path=ready_shot)
            except Exception:
                pass

            if not post_button:
                try:
                    debug_btns = page.evaluate("""() => {
                        return Array.from(document.querySelectorAll('button, [role="button"], [data-e2e*="post" i]'))
                            .map(el => ({
                                tag: el.tagName,
                                e2e: el.getAttribute('data-e2e'),
                                text: (el.innerText || '').trim().slice(0, 40),
                                disabled: el.disabled,
                                ariaDisabled: el.getAttribute('aria-disabled'),
                                x: Math.round(el.getBoundingClientRect().x),
                                y: Math.round(el.getBoundingClientRect().y),
                            }))
                            .filter(b => b.e2e || /post|đăng/i.test(b.text));
                    }""")
                    print("DEBUG_BUTTONS:", json.dumps(debug_btns, ensure_ascii=False))
                except Exception as dbg_e:
                    print("DEBUG_BUTTONS_ERR:", dbg_e)
                err_msg = "Nút Đăng (Post) chưa sẵn sàng hoặc video tải lên bị treo."
                print(f"❌ {err_msg}")
                context.close()
                return {"success": False, "error": err_msg, "screenshot": ready_shot}

            # 7. Nhấn ĐĂNG VIDEO
            print("🚀 Đang bấm nút ĐĂNG VIDEO...")
            try:
                post_button.scroll_into_view_if_needed()
                page.wait_for_timeout(400)
            except Exception:
                pass
            post_button.click()

            # 8. Đợi thông báo thành công hoặc chuyển trang (tuyệt đối không xác nhận giả)
            print("7. Đang đợi xác nhận bài viết xuất bản thành công...")
            success_published = False
            exit_modal_hit = False
            start_post_wait = time.time()

            success_keywords = [
                "đã được tải lên",
                "đã được đăng",
                "your video has been published",
                "your video is being uploaded",
                "manage your posts",
                "quản lý bài đăng",
                "tải lên video khác",
                "upload another video",
            ]

            while time.time() - start_post_wait < 60:
                time.sleep(2)
                page_text = page.content().lower()
                if "are you sure you want to exit" in page_text or "bạn có chắc chắn muốn thoát" in page_text:
                    exit_modal_hit = True
                    try:
                        cancel_btn = page.locator('button:text-is("Cancel"), button:text-is("Hủy")').first
                        if cancel_btn.count() > 0 and cancel_btn.is_visible(timeout=500):
                            cancel_btn.click()
                    except Exception:
                        pass
                    break

                # Nếu TikTok bật modal "Content may be restricted" (có chữ "You can still post" + nút Replace video),
                # đóng modal đó rồi bấm lại nút Post (tuyệt đối không bấm Replace video).
                if (
                    "content may be restricted" in page_text
                    or "nội dung có thể bị hạn chế" in page_text
                ) and (
                    "you can still post" in page_text
                    or "bạn vẫn có thể đăng" in page_text
                    or "replace video" in page_text
                ):
                    print("⚠️ Phát hiện hộp thoại 'Content may be restricted', đang tìm nút đóng (X)...")
                    closed_restricted = False
                    try:
                        closed_restricted = bool(page.evaluate("""() => {
                            const needles = ['content may be restricted', 'nội dung có thể bị hạn chế'];
                            const all = Array.from(document.querySelectorAll('div, section, [role="dialog"]'));
                            let modal = null;
                            for (const el of all) {
                                const txt = (el.innerText || '').toLowerCase();
                                if (!needles.some(n => txt.includes(n))) continue;
                                const r = el.getBoundingClientRect();
                                if (r.width >= 320 && r.height >= 260 && r.width <= window.innerWidth * 0.95) {
                                    // Lấy container nhỏ nhất bao trọn modal (hoặc gần nhất chứa nút Replace video)
                                    if (!modal || (r.width * r.height <= modal.getBoundingClientRect().width * modal.getBoundingClientRect().height)) {
                                        modal = el;
                                    }
                                }
                            }
                            if (!modal) return false;
                            const mr = modal.getBoundingClientRect();
                            const candidates = Array.from(modal.querySelectorAll('button, [role="button"], svg, span, div'));
                            for (const c of candidates) {
                                const cr = c.getBoundingClientRect();
                                if (cr.width <= 0 || cr.height <= 0 || cr.width > 64 || cr.height > 64) continue;
                                if (cr.top <= mr.top + 90 && cr.right >= mr.right - 100 && cr.left >= mr.left + mr.width * 0.6) {
                                    const target = c.closest('button, [role="button"]') || c;
                                    target.click();
                                    return true;
                                }
                            }
                            return false;
                        }"""))
                    except Exception:
                        closed_restricted = False

                    if not closed_restricted:
                        try:
                            page.keyboard.press("Escape")
                        except Exception:
                            pass
                    time.sleep(1.2)
                    still_open = "you can still post" in page.content().lower() or "bạn vẫn có thể đăng" in page.content().lower()
                    if not still_open:
                        retry_btn = _find_publish_button(page)
                        if retry_btn:
                            try:
                                retry_btn.click()
                                print("🚀 Đã đóng cảnh báo và bấm lại nút ĐĂNG VIDEO...")
                                time.sleep(2)
                            except Exception:
                                pass
                    else:
                        print("⚠️ Hộp thoại 'Content may be restricted' vẫn chưa đóng được.")
                    continue

                for confirm_sel in (
                    '[role="dialog"] button:has-text("Đăng ngay")',
                    '[role="dialog"] button:has-text("Post now")',
                    'button:has-text("Đăng ngay")',
                    'button:has-text("Post now")',
                    '[role="button"]:has-text("Đăng ngay")',
                    '[role="button"]:has-text("Post now")',
                    'button:has-text("Tiếp tục đăng")',
                    'button:has-text("Continue to post")',
                ):
                    clicked_confirm = False
                    for scope in [page, *page.frames]:
                        try:
                            cbtn = scope.locator(confirm_sel).first
                            if cbtn.count() > 0 and cbtn.is_visible(timeout=400):
                                print(f"👉 Bấm xác nhận hộp thoại: {confirm_sel}")
                                cbtn.click(force=True)
                                time.sleep(3)
                                clicked_confirm = True
                                break
                        except Exception:
                            continue
                    if clicked_confirm:
                        break

                cur_url = page.url.lower()
                if ("/tiktokstudio/content" in cur_url or "/creator-center/content" in cur_url) and "/upload" not in cur_url:
                    success_published = True
                    break

                page_text = page.content().lower()
                for kw in success_keywords:
                    if kw in page_text:
                        success_published = True
                        break
                if success_published:
                    break

            if exit_modal_hit or not success_published:
                fail_shot = f"{log_prefix}_publish_failed.png"
                try:
                    page.screenshot(path=fail_shot)
                except Exception:
                    pass
                err_msg = (
                    "Bấm nhầm nút điều hướng gây mở hộp thoại xác nhận rời trang (Are you sure you want to exit?)."
                    if exit_modal_hit
                    else "Hết thời gian chờ xác nhận xuất bản TikTok (không thấy thông báo đăng thành công)."
                )
                print(f"❌ {err_msg}")
                try:
                    context.close()
                except Exception:
                    pass
                return {"success": False, "error": err_msg, "screenshot": str(fail_shot)}

            success_shot = f"{log_prefix}_success.png"
            try:
                page.screenshot(path=success_shot)
            except Exception:
                pass

            # 9. Lấy link video thực tế vừa xuất bản từ TikTok Studio / trang kênh
            print("8. Đang lấy đường dẫn video vừa xuất bản...")
            video_url = _fetch_published_video_url(page, caption=caption)
            if video_url:
                print(f"🔗 Link video TikTok: {video_url}")
            else:
                print("⚠️ Đã xuất bản thành công nhưng chưa lấy được link video ngay lúc này.")

            # Cập nhật số bài đã đăng và sổ chống trùng
            db = load_accounts()
            if account_id in db.get("accounts", {}):
                db["accounts"][account_id]["total_posts"] = db["accounts"][account_id].get("total_posts", 0) + 1
                db["accounts"][account_id]["last_post_at"] = datetime.datetime.now().isoformat()
                save_accounts(db)

            record_published(
                "tiktok",
                account_id,
                media_path=video_file,
                title_or_caption=caption,
                result_url=video_url,
            )

            # Bắn ảnh bằng chứng về Telegram (chi gui khi bat NOVA_NOTIFY_SUCCESS=1)
            link_line = f"\n🔗 Link: {video_url}" if video_url else ""
            caption_notify = (
                f"🎉 **ĐĂNG TIKTOK THÀNH CÔNG (CÔNG KHAI 100%)**\n\n"
                f"👤 Kênh: **@{account_id}**\n"
                f"📹 Video: `{video_file.name}`\n"
                f"📝 Caption: {caption[:90]}...{link_line}\n"
                f"⏰ Thời gian: {datetime.datetime.now().strftime('%H:%M:%S %d/%m/%Y')}"
            )
            if os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
                send_telegram_file(success_shot, caption=caption_notify, chat_id=chat_id)

            print("=" * 65)
            print("✅ VIDEO ĐÃ ĐƯỢC XUẤT BẢN THÀNH CÔNG LÊN TIKTOK!")
            if video_url:
                print(f"🔗 Link: {video_url}")
            print(f"📸 Bằng chứng: {success_shot}")
            print("=" * 65)

            context.close()
            return {
                "success": True,
                "account_id": account_id,
                "video": str(video_file),
                "video_url": video_url,
                "caption": caption,
                "screenshot": str(success_shot),
                "timestamp": datetime.datetime.now().isoformat(),
            }

        except Exception as e:
            err_shot = f"{log_prefix}_exception.png"
            try:
                page.screenshot(path=err_shot)
            except Exception:
                pass
            try:
                context.close()
            except Exception:
                pass
            raw_err = str(e)
            if "Target page, context or browser has been closed" in raw_err:
                err_msg = "Trình duyệt Chrome bị đóng giữa chừng trong lúc đăng TikTok."
            else:
                err_msg = f"Lỗi trong quá trình đăng video: {e}"
            print(f"❌ {err_msg}")
            notify_telegram(f"❌ **Lỗi đăng TikTok kênh [{account_id}]:** {err_msg}", chat_id=chat_id)
            return {"success": False, "error": err_msg, "screenshot": err_shot}


# ---------------------------------------------------------------------------
# CLI Commands Interface
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="TikTok Playwright Multi-Account Publisher")
    subparsers = parser.add_subparsers(dest="command", help="Lệnh thực thi")

    # accounts: Liệt kê tài khoản
    subparsers.add_parser("accounts", help="Liệt kê danh sách các kênh TikTok đã kết nối")

    # login: Đăng nhập kênh mới
    login_parser = subparsers.add_parser("login", help="Mở trình duyệt để đăng nhập tài khoản TikTok")
    login_parser.add_argument("--account", required=True, help="Tên định danh kênh (vd: phan27113, novamedia...)")
    login_parser.add_argument("--timeout", type=int, default=300, help="Thời gian chờ đăng nhập (giây)")
    login_parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID, help="Telegram chat_id nhận thông báo và QR")
    login_parser.add_argument("--headless", action="store_true", help="Chạy chế độ ẩn hoàn toàn")

    # check: Kiểm tra session
    check_parser = subparsers.add_parser("check", help="Kiểm tra trạng thái đăng nhập của kênh")
    check_parser.add_argument("--account", required=True, help="Tên định danh kênh")
    check_parser.add_argument("--headed", action="store_true", help="Chạy có hiện giao diện trình duyệt")

    # post: Đăng video
    post_parser = subparsers.add_parser("post", help="Tải lên và đăng video lên TikTok")
    post_parser.add_argument("--account", required=True, help="Tên định danh kênh")
    post_parser.add_argument("--video", required=True, help="Đường dẫn tệp video MP4")
    post_parser.add_argument("--caption", required=True, help="Nội dung Caption và Hashtags")
    post_parser.add_argument("--privacy", default="PUBLIC", choices=["PUBLIC", "FRIENDS", "PRIVATE"], help="Quyền riêng tư")
    post_parser.add_argument("--headed", action="store_true", help="Chạy có hiện giao diện trình duyệt (để debug)")
    post_parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID, help="Telegram chat_id")
    post_parser.add_argument("--force", action="store_true", help="Bỏ qua chốt chặn chống trùng lặp")

    args = parser.parse_args()

    if args.command == "accounts":
        data = load_accounts()
        accs = data.get("accounts", {})
        print(f"\n📋 DANH SÁCH KÊNH TIKTOK ĐÃ KẾT NỐI ({len(accs)} kênh):")
        print("-" * 65)
        for acc_id, acc_info in accs.items():
            status = acc_info.get("status", "unknown")
            last_login = acc_info.get("last_login", "Chưa rõ")
            posts = acc_info.get("total_posts", 0)
            icon = "🟢" if status == "active" else "🔴"
            print(f"{icon} Kênh: @{acc_id:<15} | Trạng thái: {status:<10} | Đã đăng: {posts:<4} | Login: {last_login}")
        print("-" * 65)

    elif args.command == "login":
        login_account(
            account_id=args.account,
            timeout_seconds=args.timeout,
            chat_id=args.chat_id,
            headless=args.headless,
        )

    elif args.command == "check":
        res = check_session(args.account, headless=not args.headed)
        print(json.dumps(res, indent=2, ensure_ascii=False))

    elif args.command == "post":
        res = upload_and_publish(
            account_id=args.account,
            video_path=args.video,
            caption=args.caption,
            privacy=args.privacy,
            headless=not args.headed,
            chat_id=args.chat_id,
            force=bool(args.force),
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        sys.exit(0 if res.get("success") else 1)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
