"""
=============================================================================
FACEBOOK PERSONAL PLAYWRIGHT PUBLISHER
=============================================================================
Công cụ tự động hóa đăng bài (text, ảnh, video) lên trang Facebook cá nhân
bằng trình duyệt Playwright Chrome thực, lưu phiên đăng nhập vĩnh viễn.

Tính năng:
1. Đa tài khoản: Mỗi tài khoản 1 Chrome Profile riêng tại data/fb_personal_profiles/.
2. Đăng nhập 1 lần: Mở Chrome trên màn hình để quét QR / đăng nhập, tự động lưu cookie & thông tin.
3. Đăng bài đầy đủ: Hỗ trợ chỉ chữ, chữ + ảnh (nhiều ảnh), chữ + video.
4. Xác thực thật: Chỉ báo thành công khi hộp thoại đăng bài đóng và kiểm tra lại trên tường cá nhân,
   chụp ảnh bằng chứng gửi thẳng về Telegram.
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
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

try:
    from playwright.sync_api import sync_playwright, BrowserContext, Page, TimeoutError as PlaywrightTimeoutError
except ImportError:
    print("Loi: Chua cai dat thu vien playwright trong moi truong Python hien tai.")
    print("Chay lenh: .venv\\Scripts\\python.exe -m pip install playwright")
    sys.exit(1)

try:
    from tools.publish_dedup_guard import PublishAccountLock, find_recent_duplicate, record_published
except ImportError:
    from publish_dedup_guard import PublishAccountLock, find_recent_duplicate, record_published

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROFILES_DIR = DATA_DIR / "fb_personal_profiles"
LOGS_DIR = DATA_DIR / "fb_personal_logs"
ACCOUNTS_FILE = DATA_DIR / "fb_personal_accounts.json"

PROFILES_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
TELEGRAM_API_PORT = os.environ.get("JAVIS_PORT", "7788")


# ---------------------------------------------------------------------------
# Telegram Notification Helpers
# ---------------------------------------------------------------------------
def send_telegram_file(file_path: Path | str, caption: str = "", chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    """Gửi ảnh hoặc video bằng chứng về Telegram qua gateway local."""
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
        print(f"Khong the gui Telegram file: {e}")
        return False


# ---------------------------------------------------------------------------
# Accounts Registry Helpers
# ---------------------------------------------------------------------------
def load_accounts() -> Dict[str, Any]:
    """Đọc danh sách tài khoản Facebook cá nhân đã lưu."""
    if not ACCOUNTS_FILE.exists():
        initial = {"accounts": {}, "updated_at": datetime.datetime.now().isoformat()}
        save_accounts(initial)
        return initial
    try:
        return json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"accounts": {}, "updated_at": datetime.datetime.now().isoformat()}


def save_accounts(data: Dict[str, Any]) -> None:
    """Lưu danh sách tài khoản Facebook cá nhân."""
    data["updated_at"] = datetime.datetime.now().isoformat()
    ACCOUNTS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_profile_path(account_id: str) -> Path:
    """Trả về thư mục Chrome Profile riêng cho tài khoản."""
    safe_slug = re.sub(r"[^a-zA-Z0-9_\-]", "_", account_id.strip().lower())
    profile_dir = PROFILES_DIR / safe_slug
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


# ---------------------------------------------------------------------------
# Core Playwright Browser Engine
# ---------------------------------------------------------------------------
def get_browser_context(playwright_instance, profile_dir: Path, headless: bool = True) -> BrowserContext:
    """Khởi tạo Chrome persistent context với cờ chống phát hiện bot."""
    args = [
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-notifications",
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
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
                ),
            )
            return context
        except Exception as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(8)
    raise last_err  # type: ignore[misc]


def _has_fb_session(context: BrowserContext) -> Dict[str, str]:
    """Kiểm tra cookie đăng nhập Facebook thật (c_user + xs)."""
    cookies = context.cookies("https://www.facebook.com")
    cookie_map = {c.get("name"): c.get("value", "") for c in cookies}
    if cookie_map.get("c_user") and cookie_map.get("xs"):
        return {
            "c_user": cookie_map["c_user"],
            "xs": cookie_map["xs"],
        }
    return {}


# ---------------------------------------------------------------------------
# Action 1: Đăng nhập & Lưu phiên
# ---------------------------------------------------------------------------
def login_account(
    account_id: str,
    timeout_seconds: int = 600,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    headless: bool = False,
) -> bool:
    """
    Mở trình duyệt Chrome để người dùng đăng nhập Facebook cá nhân.
    Tự động phát hiện cookie c_user + xs, truy cập /me để lấy tên + link tường cá nhân và lưu lại.
    """
    profile_dir = get_profile_path(account_id)
    print("=" * 65, flush=True)
    print(f"MO TRINH DUYET DANG NHAP FACEBOOK CA NHAN: [{account_id}]", flush=True)
    print(f"Thu muc Profile: {profile_dir}", flush=True)
    print("=" * 65, flush=True)

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            page.goto("https://www.facebook.com/", timeout=60000)
        except Exception as e:
            print(f"Loi mo facebook.com: {e}", flush=True)

        start_time = time.time()
        session_info: Dict[str, str] = {}

        print("Dang cho nguoi dung dang nhap Facebook...", flush=True)
        while time.time() - start_time < timeout_seconds:
            try:
                if page.is_closed() or not context.pages:
                    print("Trinh duyet da bi dong.", flush=True)
                    break
            except Exception:
                break

            session_info = _has_fb_session(context)
            cur_url = page.url.lower()
            if session_info and "login" not in cur_url and "checkpoint" not in cur_url:
                print(f"Phat hien dang nhap thanh cong! c_user={session_info['c_user']}", flush=True)
                break

            time.sleep(2.0)

        if not session_info:
            print("Het thoi gian cho hoac chua hoan tat dang nhap.", flush=True)
            try:
                context.close()
            except Exception:
                pass
            return False

        # Lấy thông tin tường cá nhân (/me)
        profile_url = f"https://www.facebook.com/profile.php?id={session_info['c_user']}"
        display_name = account_id
        try:
            page.goto("https://www.facebook.com/me", timeout=30000, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            if "facebook.com" in page.url and "login" not in page.url:
                profile_url = page.url.split("?")[0]
            h1_loc = page.locator("h1").first
            if h1_loc.count() > 0:
                name_text = (h1_loc.inner_text() or "").strip()
                if name_text:
                    display_name = name_text
        except Exception as e:
            print(f"Khong doc duoc ten trang ca nhan: {e}", flush=True)

        proof_img = LOGS_DIR / f"fb_login_{account_id}.png"
        try:
            page.screenshot(path=str(proof_img))
        except Exception:
            pass

        accounts_data = load_accounts()
        accounts_data["accounts"][account_id] = {
            "account_id": account_id,
            "c_user": session_info["c_user"],
            "display_name": display_name,
            "profile_url": profile_url,
            "profile_dir": str(profile_dir),
            "status": "active",
            "last_login": datetime.datetime.now().isoformat(),
            "total_posts": accounts_data["accounts"].get(account_id, {}).get("total_posts", 0),
        }
        save_accounts(accounts_data)

        if proof_img.exists():
            send_telegram_file(
                proof_img,
                caption=(
                    f"Da luu phien Facebook ca nhan [{account_id}]!\n"
                    f"Ten: {display_name}\n"
                    f"Link: {profile_url}"
                ),
                chat_id=chat_id,
            )

        print(f"Da luu tai khoan [{account_id}] ({display_name}) -> {profile_url}", flush=True)
        time.sleep(2)
        try:
            context.close()
        except Exception:
            pass
        return True


# ---------------------------------------------------------------------------
# Action 1.5: Liệt kê & Chuyển đổi Fanpage quản trị
# ---------------------------------------------------------------------------
def _extract_managed_pages_from_dom(page: Page) -> List[Dict[str, str]]:
    """Trích xuất danh sách Fanpage đang quản trị từ trang pages/?category=your_pages."""
    raw = page.evaluate(
        """() => {
            const out = [];
            const seen = new Set();
            const links = document.querySelectorAll('a[href]');
            for (const a of links) {
                const href = a.getAttribute('href') || '';
                const text = (a.innerText || '').trim();
                if (!text || text.length < 2 || text.length > 100) continue;
                const isProfileLink = href.includes('facebook.com/profile.php?id=') || /^\\/\\d{8,}$/.test(href);
                if (!isProfileLink) continue;
                const fullUrl = href.startsWith('http') ? href : ('https://www.facebook.com' + href);
                const cleanUrl = fullUrl.split('&')[0];
                const m = cleanUrl.match(/(?:id=|facebook\\.com\\/)(\\d{8,})/);
                const pageId = m ? m[1] : cleanUrl;
                if (seen.has(pageId)) continue;
                seen.add(pageId);
                const normUrl = m ? ('https://www.facebook.com/profile.php?id=' + m[1]) : cleanUrl;
                out.push({ page_id: pageId, name: text, url: normUrl });
            }
            return out;
        }"""
    )
    return raw or []


def list_managed_pages(account_id: str = "main", headless: bool = True) -> List[Dict[str, str]]:
    """Quét và lưu danh sách các Fanpage mà tài khoản Facebook cá nhân đang quản trị."""
    profile_dir = get_profile_path(account_id)
    pages_list: List[Dict[str, str]] = []

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()
        try:
            page.goto("https://www.facebook.com/pages/?category=your_pages", timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(4500)
            session_info = _has_fb_session(context)
            if not session_info or "login" in page.url.lower():
                print(f"Loi: Phien Facebook [{account_id}] chua dang nhap hoac da het han.", flush=True)
                context.close()
                return []
            pages_list = _extract_managed_pages_from_dom(page)
        except Exception as e:
            print(f"Loi quet danh sach Fanpage: {e}", flush=True)
        finally:
            try:
                context.close()
            except Exception:
                pass

    accounts_data = load_accounts()
    if account_id in accounts_data.get("accounts", {}):
        accounts_data["accounts"][account_id]["managed_pages"] = pages_list
        save_accounts(accounts_data)

    if not pages_list:
        print(f"Khong tim thay Fanpage nao thuoc quyen quan tri cua [{account_id}].")
    else:
        print(f"Danh sach Fanpage cua [{account_id}] ({len(pages_list)}):")
        for pg in pages_list:
            print(f"  - {pg['name']} | id={pg['page_id']} | {pg['url']}")
    return pages_list


def _resolve_page_target(account_id: str, page_target: str, page: Page) -> Dict[str, str]:
    """Chuẩn hóa --page (URL, Page ID hoặc tên Fanpage) thành dict {name, url}."""
    target = page_target.strip()
    if target.startswith("http://") or target.startswith("https://"):
        return {"name": target, "url": target}
    if re.fullmatch(r"\d{8,}", target):
        return {"name": target, "url": f"https://www.facebook.com/profile.php?id={target}"}

    accounts_data = load_accounts()
    cached = accounts_data.get("accounts", {}).get(account_id, {}).get("managed_pages", [])
    for pg in cached:
        if target.lower() in pg.get("name", "").lower():
            return {"name": pg["name"], "url": pg["url"]}

    # Nếu chưa có trong cache, quét trực tiếp trên trang your_pages
    page.goto("https://www.facebook.com/pages/?category=your_pages", timeout=45000, wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    fresh = _extract_managed_pages_from_dom(page)
    if fresh and account_id in accounts_data.get("accounts", {}):
        accounts_data["accounts"][account_id]["managed_pages"] = fresh
        save_accounts(accounts_data)
    for pg in fresh:
        if target.lower() in pg.get("name", "").lower():
            return {"name": pg["name"], "url": pg["url"]}

    return {"name": target, "url": f"https://www.facebook.com/{target}"}


def _is_still_personal_on_page(page: Page) -> bool:
    """Kiểm tra xem trên giao diện Fanpage vẫn còn nút yêu cầu chuyển tư cách Page hay không."""
    for sel in [
        '[role="button"]:has-text("Chuyển ngay")',
        '[role="button"]:has-text("Switch Now")',
        'span:text-is("Chuyển ngay")',
        'span:text-is("Switch Now")',
    ]:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=1000):
                return True
        except Exception:
            continue
    return False


def _switch_to_page_profile(page: Page, page_name: str = "") -> bool:
    """Nếu đang đứng ở giao diện Fanpage bằng nick cá nhân, bấm nút Chuyển/Switch (hoặc qua menu Tài khoản) và xác minh đã sang tư cách Page."""
    switch_selectors = [
        '[role="button"]:has-text("Chuyển ngay")',
        'span:text-is("Chuyển ngay")',
        '[aria-label="Chuyển ngay"]',
        '[role="button"]:text-is("Chuyển")',
        '[role="button"]:has-text("Switch Now")',
        'span:text-is("Switch Now")',
        '[aria-label="Switch Now"]',
        '[role="button"]:text-is("Switch")',
        '[aria-label="Chuyển sang Trang"]',
        '[aria-label="Switch to Page"]',
    ]
    clicked = False
    for sel in switch_selectors:
        try:
            btn = page.locator(sel).first
            if btn.count() > 0 and btn.is_visible(timeout=1800):
                print(f"Dang bam nut chuyen tu cach Fanpage ({sel})...", flush=True)
                btn.click()
                page.wait_for_timeout(2000)
                # Nếu Facebook hiện hộp thoại xác nhận "Chuyển trang cá nhân"
                for confirm_sel in [
                    '[role="dialog"] [role="button"]:text-is("Chuyển")',
                    '[role="dialog"] [role="button"]:has-text("Chuyển ngay")',
                    '[role="dialog"] [role="button"]:text-is("Switch")',
                    '[role="dialog"] [role="button"]:has-text("Switch Now")',
                ]:
                    cbtn = page.locator(confirm_sel).first
                    if cbtn.count() > 0 and cbtn.is_visible(timeout=1500):
                        cbtn.click()
                        break
                page.wait_for_timeout(5000)
                clicked = True
                break
        except Exception:
            continue

    # Dự phòng: mở menu Tài khoản góc trên bên phải để chuyển sang Page theo tên
    if (not clicked or _is_still_personal_on_page(page)) and page_name:
        try:
            acc_btn = page.locator('[aria-label*="Tài khoản"], [aria-label*="Account"]').first
            if acc_btn.count() > 0 and acc_btn.is_visible(timeout=2500):
                acc_btn.click()
                page.wait_for_timeout(1800)
                see_all = page.locator('[role="button"]:has-text("Xem tất cả trang cá nhân"), [role="button"]:has-text("See all profiles")').first
                if see_all.count() > 0 and see_all.is_visible(timeout=1800):
                    see_all.click()
                    page.wait_for_timeout(1800)
                target_btn = page.locator(f'[role="button"]:has-text("{page_name}"), [role="menuitem"]:has-text("{page_name}")').first
                if target_btn.count() > 0 and target_btn.is_visible(timeout=2500):
                    print(f"Dang chuyen qua menu Tai khoan sang Page: {page_name}", flush=True)
                    target_btn.click()
                    page.wait_for_timeout(5000)
                    clicked = True
        except Exception:
            pass

    return clicked and not _is_still_personal_on_page(page)


def _switch_back_to_personal(page: Page, personal_name: str) -> None:
    """Chuyển lại về trang cá nhân sau khi đăng bài Fanpage để giữ trạng thái profile sạch."""
    if not personal_name:
        return
    try:
        acc_btn = page.locator('[aria-label*="Tài khoản"], [aria-label*="Account"]').first
        if acc_btn.count() > 0 and acc_btn.is_visible(timeout=2000):
            acc_btn.click()
            page.wait_for_timeout(1500)
            target_btn = page.locator(f'[role="button"]:has-text("{personal_name}")').first
            if target_btn.count() > 0 and target_btn.is_visible(timeout=2000):
                target_btn.click()
                page.wait_for_timeout(3500)
                print(f"Da chuyen lai ve trang ca nhan: {personal_name}", flush=True)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Action 2: Đăng bài lên tường Facebook cá nhân hoặc Fanpage
# ---------------------------------------------------------------------------
def _click_first_visible(page: Page, selectors: List[str], timeout_ms: int = 4000) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=timeout_ms):
                loc.click(timeout=timeout_ms)
                return True
        except Exception:
            continue
    return False


def _set_privacy_in_dialog(dialog, privacy: str) -> None:
    """Chuyển chế độ quyền riêng tư trong hộp thoại đăng bài nếu người dùng yêu cầu."""
    if not privacy:
        return
    privacy_map = {
        "public": ["Công khai", "Public"],
        "friends": ["Bạn bè", "Friends"],
        "only_me": ["Chỉ mình tôi", "Only me"],
    }
    targets = privacy_map.get(privacy.lower())
    if not targets:
        return

    # Nếu đã đang ở đúng quyền riêng tư yêu cầu thì bỏ qua, tránh mở dialog thừa
    for lbl in targets:
        try:
            already = dialog.locator(f'[role="button"]:has-text("{lbl}")').first
            if already.count() > 0 and already.is_visible(timeout=800):
                return
        except Exception:
            pass

    # Tìm nút chọn quyền riêng tư hiện tại trong dialog
    trigger_selectors = [
        '[aria-label*="Chỉnh sửa quyền riêng tư"]',
        '[aria-label*="Edit privacy"]',
        '[role="button"]:has-text("Công khai")',
        '[role="button"]:has-text("Bạn bè")',
        '[role="button"]:has-text("Chỉ mình tôi")',
        '[role="button"]:has-text("Public")',
        '[role="button"]:has-text("Friends")',
        '[role="button"]:has-text("Only me")',
    ]
    opened = False
    for sel in trigger_selectors:
        try:
            btn = dialog.locator(sel).first
            if btn.count() > 0 and btn.is_visible(timeout=1500):
                btn.click()
                opened = True
                break
        except Exception:
            continue

    if not opened:
        return

    page = dialog.page
    page.wait_for_timeout(1200)
    for label in targets:
        try:
            opt = page.locator(f'[role="radio"]:has-text("{label}"), [role="menuitem"]:has-text("{label}"), span:text-is("{label}")').first
            if opt.count() > 0 and opt.is_visible(timeout=2000):
                opt.click()
                page.wait_for_timeout(800)
                # Nếu có nút Xong / Done
                for done_lbl in ["Xong", "Done", "Lưu", "Save"]:
                    done_btn = page.locator(f'[role="button"]:has-text("{done_lbl}")').last
                    if done_btn.count() > 0 and done_btn.is_visible(timeout=1000):
                        done_btn.click()
                        page.wait_for_timeout(600)
                        break
                return
        except Exception:
            continue


def _enable_ai_label_in_composer(page: Page, dialog) -> bool:
    """
    Bật tùy chọn 'Nhãn AI' / 'AI label' ('Thêm nhãn AI') trong hộp thoại tạo bài viết Facebook
    đối với ảnh/video tạo hoặc chỉnh sửa bằng AI (tuân thủ chính sách Meta từ 02/12/2026).
    """
    # Full-page Reel composer exposes the AI disclosure as an inline switch,
    # sometimes below the caption scroll area, rather than a button/dialog.
    inline = page.locator('[role="switch"]').filter(
        has_text=re.compile(r'Thêm nhãn AI|Add AI label', re.I)
    ).first
    try:
        inline.wait_for(state='attached', timeout=15000)
        inline.scroll_into_view_if_needed(timeout=3000)
        if inline.get_attribute('aria-checked') != 'true':
            inline.click(timeout=3000)
            page.wait_for_timeout(500)
        if inline.get_attribute('aria-checked') == 'true':
            print('Da bat Nhan AI: xac minh inline Reel switch aria-checked=true.', flush=True)
            return True
    except Exception:
        pass

    already_on_selectors = [
        '[role="button"][aria-label*="Nhãn AI đang bật"]',
        '[role="button"]:has-text("Nhãn AI đang bật")',
        '[role="button"][aria-label*="AI label on"]',
        '[role="button"]:has-text("AI label on")',
        '[role="button"][aria-label*="AI info on"]',
        '[role="button"]:has-text("AI info on")',
    ]
    for sel in already_on_selectors:
        try:
            loc = dialog.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=600):
                print("Nhan AI da o trang thai bat san.", flush=True)
                return True
        except Exception:
            continue

    trigger_selectors = [
        '[role="button"][aria-label*="Nhãn AI đang tắt"]',
        '[role="button"]:has-text("Nhãn AI đang tắt")',
        '[role="button"][aria-label*="Nhãn AI"]',
        '[role="button"]:has-text("Nhãn AI")',
        '[role="button"][aria-label*="AI label off"]',
        '[role="button"]:has-text("AI label off")',
        '[role="button"][aria-label*="AI label"]',
        '[role="button"]:has-text("AI label")',
        '[role="button"][aria-label*="AI info"]',
        '[role="button"]:has-text("AI info")',
        '[role="button"][aria-label*="Thông tin về AI"]',
        '[role="button"]:has-text("Thông tin về AI")',
    ]

    opened = False
    for sel in trigger_selectors:
        try:
            btn = dialog.locator(sel).first
            if btn.count() > 0 and btn.is_visible(timeout=1200):
                btn.click()
                opened = True
                break
        except Exception:
            continue

    # Dự phòng: nếu nút chưa hiện thẳng, thử mở menu "Lựa chọn khác cho bài viết"
    if not opened:
        for more_sel in [
            '[role="button"][aria-label*="Lựa chọn khác cho bài viết"]',
            '[role="button"][aria-label*="More options"]',
            '[role="button"][aria-label*="Xem thêm"]',
        ]:
            try:
                mbtn = dialog.locator(more_sel).first
                if mbtn.count() > 0 and mbtn.is_visible(timeout=1000):
                    mbtn.click()
                    page.wait_for_timeout(1200)
                    for item_sel in [
                        '[role="button"]:has-text("Thêm nhãn AI")',
                        '[role="menuitem"]:has-text("Thêm nhãn AI")',
                        '[role="button"]:has-text("Add AI label")',
                        '[role="menuitem"]:has-text("Add AI label")',
                        '[role="button"]:has-text("Nhãn AI")',
                        '[role="button"]:has-text("AI info")',
                    ]:
                        ibtn = page.locator(item_sel).last
                        if ibtn.count() > 0 and ibtn.is_visible(timeout=1200):
                            ibtn.click()
                            opened = True
                            break
                    if opened:
                        break
            except Exception:
                continue

    if not opened:
        print("Canh bao: Khong tim thay nut bat Nhan AI trong hop thoai dang bai.", flush=True)
        return False

    page.wait_for_timeout(1200)

    # Tìm đúng hộp thoại "Gắn nhãn nội dung" chứa công tắc "Thêm nhãn AI"
    label_dlg = page.locator(
        '[role="dialog"]:has(input[role="switch"][aria-label*="AI"]), '
        '[role="dialog"]:has-text("Thêm nhãn AI"), '
        '[role="dialog"]:has-text("Add AI label")'
    ).last

    try:
        label_dlg.wait_for(state="visible", timeout=5000)
    except Exception:
        print("Canh bao: Hop thoai Gan nhan noi dung AI khong hien thi.", flush=True)
        return False

    switch_loc = label_dlg.locator(
        'input[role="switch"][aria-label*="AI"], '
        'input[type="checkbox"][aria-label*="AI"], '
        '[role="switch"][aria-label*="AI"], '
        'input[role="switch"], '
        '[role="switch"]'
    ).first

    if switch_loc.count() == 0:
        print("Canh bao: Khong tim thay cong tac Them nhan AI.", flush=True)
        return False

    try:
        is_checked = switch_loc.get_attribute("aria-checked") == "true" or switch_loc.is_checked()
    except Exception:
        is_checked = False

    if not is_checked:
        try:
            switch_loc.click(force=True)
        except Exception:
            row_btn = label_dlg.locator('[role="button"]:has-text("Thêm nhãn AI"), [role="button"]:has-text("Add AI label")').first
            if row_btn.count() > 0:
                row_btn.click(force=True)
        page.wait_for_timeout(800)

    try:
        confirmed_on = switch_loc.get_attribute("aria-checked") == "true" or switch_loc.is_checked()
    except Exception:
        confirmed_on = False

    # Bấm nút xác nhận đóng hộp thoại nhãn AI
    for done_sel in [
        '[role="button"][aria-label="Đã hiểu"]',
        '[role="button"]:text-is("Đã hiểu")',
        '[role="button"][aria-label="Got it"]',
        '[role="button"]:text-is("Got it")',
        '[role="button"]:text-is("Xong")',
        '[role="button"]:text-is("Done")',
        '[role="button"]:text-is("Lưu")',
        '[role="button"]:text-is("Save")',
    ]:
        try:
            dbtn = label_dlg.locator(done_sel).last
            if dbtn.count() > 0 and dbtn.is_visible(timeout=1200):
                dbtn.click()
                page.wait_for_timeout(1200)
                break
        except Exception:
            continue

    if confirmed_on:
        print("Da bat Nhan AI (Them nhan AI) cho bai dang Facebook.", flush=True)
        return True

    # Kiểm tra lại trạng thái pill trên composer sau khi đóng hộp thoại
    for sel in already_on_selectors:
        try:
            loc = dialog.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=800):
                print("Da bat Nhan AI (xac minh qua nut trang thai) cho bai dang Facebook.", flush=True)
                return True
        except Exception:
            continue

    print("Canh bao: Chua xac minh duoc trang thai da bat Nhan AI.", flush=True)
    return False


def publish_post(
    account_id: str,
    text: str = "",
    media_paths: Optional[List[str]] = None,
    privacy: str = "",
    page_target: str = "",
    group_url: str = "",
    ai_label: bool = False,
    headless: bool = True,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    force: bool = False,
) -> bool:
    """
    Đăng bài viết (chữ, ảnh hoặc video) trực tiếp lên tường Facebook cá nhân, Fanpage hoặc Group.
    """
    media_files: List[Path] = []
    if media_paths:
        for m in media_paths:
            p = Path(m).resolve()
            if not p.is_file():
                print(f"Loi: Khong tim thay file media: {p}")
                return False
            if p.suffix.lower() in {'.mp4','.mov','.webm','.mkv'}:
                hold=editorial_block_reason(p)
                if hold:
                    print(hold)
                    return False
            media_files.append(p)

    if not text.strip() and not media_files:
        print("Loi: Can nhap it nhat noi dung chu (--text) hoac file anh/video (--media).")
        return False

    dedup_target = group_url.strip() or page_target.strip() or "personal"
    if not force:
        dup = find_recent_duplicate(
            "facebook",
            account_id,
            target_id=dedup_target,
            media_path=(media_files[0] if media_files else ""),
            title_or_caption=text,
        )
        if dup:
            print(f"Chong trung lap Facebook [{account_id}] -> [{dedup_target}]: da dang luc {dup.get('at')}, bo qua.")
            return True

    with PublishAccountLock("facebook", account_id, stale_sec=900, wait_sec=120) as pub_lock:
        if not pub_lock.acquired:
            print(f"Dang co tien trinh khac dang dang bai Facebook [{account_id}], bo qua.")
            return False
        return _publish_post_inner(
            account_id=account_id,
            text=text,
            media_files=media_files,
            privacy=privacy,
            page_target=page_target,
            group_url=group_url,
            ai_label=ai_label,
            headless=headless,
            chat_id=chat_id,
            dedup_target=dedup_target,
        )


def _publish_post_inner(
    account_id: str,
    text: str,
    media_files: List[Path],
    privacy: str,
    page_target: str,
    group_url: str,
    ai_label: bool,
    headless: bool,
    chat_id: str,
    dedup_target: str,
) -> bool:

    accounts_data = load_accounts()
    acc_info = accounts_data.get("accounts", {}).get(account_id)
    profile_dir = get_profile_path(account_id)
    is_group = bool(group_url.strip())
    is_fanpage = bool(page_target.strip()) and not is_group

    print("=" * 65, flush=True)
    if is_group:
        print(f"DANG BAI LEN GROUP [{group_url}] QUA TAI KHOAN [{account_id}]", flush=True)
    elif is_fanpage:
        print(f"DANG BAI LEN FANPAGE [{page_target}] QUA TAI KHOAN [{account_id}]", flush=True)
    else:
        print(f"DANG BAI LEN FACEBOOK CA NHAN: [{account_id}]", flush=True)
    if media_files:
        print(f"Media ({len(media_files)}): {[f.name for f in media_files]}", flush=True)
    print("=" * 65, flush=True)

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            resolved_page_name = ""
            if is_group:
                target_url = group_url.strip()
                print(f"Dang mo Group: {target_url}", flush=True)
            elif is_fanpage:
                resolved = _resolve_page_target(account_id, page_target, page)
                target_url = resolved["url"]
                resolved_page_name = resolved["name"]
                print(f"Dang mo Fanpage: {resolved_page_name} ({target_url})", flush=True)
            else:
                target_url = (acc_info or {}).get("profile_url") or "https://www.facebook.com/me"
                print(f"Dang mo trang ca nhan: {target_url}", flush=True)

            page.goto(target_url, timeout=60000, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)

            session_info = _has_fb_session(context)
            cur_url = page.url.lower()
            if not session_info or "login" in cur_url or "checkpoint" in cur_url:
                err_img = LOGS_DIR / f"fb_auth_err_{account_id}.png"
                page.screenshot(path=str(err_img))
                send_telegram_file(
                    err_img,
                    caption=f"Phien Facebook [{account_id}] da het han hoac can xac minh. Vui long chay login lai.",
                    chat_id=chat_id,
                )
                print("Loi: Chua dang nhap hoac phien bi het han.", flush=True)
                context.close()
                return False

            if is_fanpage:
                switched = _switch_to_page_profile(page, page_name=resolved_page_name)
                if target_url not in page.url:
                    page.goto(target_url, timeout=45000, wait_until="domcontentloaded")
                    page.wait_for_timeout(3500)
                if not switched and _is_still_personal_on_page(page):
                    err_img = LOGS_DIR / f"fb_switch_err_{account_id}.png"
                    page.screenshot(path=str(err_img))
                    send_telegram_file(
                        err_img,
                        caption=f"Khong the chuyen sang tu cach Fanpage [{resolved_page_name}] cho [{account_id}]. Da dung de tranh dang nham trang ca nhan.",
                        chat_id=chat_id,
                    )
                    print(f"Loi: Khong chuyen duoc sang tu cach Fanpage [{resolved_page_name}].", flush=True)
                    context.close()
                    return False

            # Mở hộp thoại Tạo bài viết trên tường cá nhân, Fanpage hoặc Group
            print("Dang tim o tao bai viet...", flush=True)
            composer_selectors = [
                '[role="button"]:has-text("Bạn viết gì đi")',
                '[role="button"]:has-text("Write something")',
                '[role="button"]:has-text("Tạo bài viết công khai")',
                '[role="button"]:has-text("Create a public post")',
                '[role="button"]:has-text("Bạn đang nghĩ gì")',
                '[role="button"]:has-text("What\'s on your mind")',
                '[role="button"]:has-text("Tạo bài viết")',
                '[role="button"]:has-text("Create post")',
                'span:has-text("Bạn viết gì đi")',
                'span:has-text("Write something")',
                'span:has-text("Bạn đang nghĩ gì")',
                'span:has-text("What\'s on your mind")',
            ]
            composer_opened = _click_first_visible(page, composer_selectors, timeout_ms=5000)

            if not composer_opened and not is_fanpage and not is_group:
                # Chỉ dùng dự phòng về trang chủ facebook.com khi đăng lên trang cá nhân
                page.goto("https://www.facebook.com/", timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(3500)
                composer_opened = _click_first_visible(page, composer_selectors, timeout_ms=5000)

            if not composer_opened:
                err_img = LOGS_DIR / f"fb_composer_err_{account_id}.png"
                page.screenshot(path=str(err_img))
                send_telegram_file(err_img, caption=f"Khong mo duoc o dang bai cho [{account_id}].", chat_id=chat_id)
                print("Loi: Khong tim thay nut mo hop thoai dang bai.", flush=True)
                context.close()
                return False

            # Chờ hộp thoại Tạo bài viết xuất hiện (hỗ trợ cả popup [role="dialog"] lẫn giao diện toàn trang mới)
            dialog_loc = page.locator('[role="dialog"]:has([role="textbox"][contenteditable="true"])').last
            try:
                dialog_loc.wait_for(state="visible", timeout=8000)
                dialog = dialog_loc
            except Exception:
                # Giao diện Tạo bài viết toàn trang mới (không dùng role="dialog")
                fullpage_textbox = page.locator('[role="textbox"][contenteditable="true"]:visible').first
                fullpage_textbox.wait_for(state="visible", timeout=8000)
                dialog = page.locator("body")
            page.wait_for_timeout(1500)

            # Đổi quyền riêng tư nếu có yêu cầu (chỉ áp dụng cho trang cá nhân)
            if privacy and not is_fanpage and not is_group:
                _set_privacy_in_dialog(dialog, privacy)

            # Nhập nội dung chữ
            if text.strip():
                print("Dang nhap noi dung bai viet...", flush=True)
                textbox = dialog.locator('[role="textbox"][contenteditable="true"]:visible').first
                if textbox.count() == 0:
                    textbox = page.locator('[role="dialog"] [role="textbox"][contenteditable="true"]:visible').last
                textbox.wait_for(state="visible", timeout=10000)
                textbox.click()
                page.wait_for_timeout(500)
                lines = text.split("\n")
                for idx, line in enumerate(lines):
                    if line:
                        page.keyboard.insert_text(line)
                    if idx < len(lines) - 1:
                        page.keyboard.press("Shift+Enter")
                        page.wait_for_timeout(100)
                page.wait_for_timeout(1000)

            # Tải lên ảnh / video nếu có
            if media_files:
                print(f"Dang tai len {len(media_files)} tep media...", flush=True)
                has_video = any(f.suffix.lower() in {".mp4", ".mov", ".mkv", ".avi", ".webm"} for f in media_files)
                input_sel = 'input[type="file"][accept*="video"]' if has_video else 'input[type="file"]'
                file_input = dialog.locator(input_sel).first
                if file_input.count() == 0:
                    # Bấm nút Ảnh/video để Facebook render input[type="file"]
                    for media_btn_sel in [
                        '[aria-label*="Ảnh/video"]',
                        '[aria-label*="Photo/video"]',
                        '[role="button"]:has-text("Ảnh/video")',
                        '[role="button"]:has-text("Photo/video")',
                    ]:
                        btn = dialog.locator(media_btn_sel).first
                        if btn.count() > 0 and btn.is_visible(timeout=2000):
                            btn.click()
                            page.wait_for_timeout(1200)
                            break
                    file_input = dialog.locator(input_sel).first

                if file_input.count() == 0:
                    file_input = page.locator(input_sel).last
                if file_input.count() == 0:
                    file_input = dialog.locator('input[type="file"]').first
                if file_input.count() == 0:
                    file_input = page.locator('input[type="file"]').last

                file_input.set_input_files([str(f) for f in media_files])
                print("Da chon tep media, dang cho tai len xong...", flush=True)

                # Chờ nút Đăng hoặc Tiếp hết trạng thái disabled (tối đa 120s cho video)
                wait_limit = 120 if has_video else 45
                upload_start = time.time()
                while time.time() - upload_start < wait_limit:
                    page.wait_for_timeout(2000)
                    action_btn_check = dialog.locator(
                        '[role="button"][aria-label="Đăng"], [role="button"][aria-label="Post"], '
                        '[role="button"][aria-label="Tiếp"], [role="button"][aria-label="Next"], '
                        'div[role="button"]:text-is("Tiếp"), div[role="button"]:text-is("Next"), '
                        'button:has-text("Đăng"), button:has-text("Post")'
                    ).last
                    if action_btn_check.count() > 0:
                        disabled = action_btn_check.get_attribute("aria-disabled")
                        if disabled != "true":
                            break
                page.wait_for_timeout(1500)

            # Bật nhãn AI nếu bài viết có sử dụng ảnh/video tạo hoặc chỉnh sửa bằng AI
            ai_label_done = False
            if ai_label:
                print("Dang bat Nhan AI cho bai dang co media AI...", flush=True)
                ai_label_done = _enable_ai_label_in_composer(page, dialog)

            # Nếu Facebook chia bước (ví dụ Reels/Video trên Fanpage hiện nút "Tiếp" / "Next" trước khi hiện "Đăng")
            next_selectors = [
                '[role="button"][aria-label="Tiếp"]',
                '[role="button"][aria-label="Next"]',
                'div[role="button"]:text-is("Tiếp")',
                'div[role="button"]:text-is("Next")',
                'button:text-is("Tiếp")',
                'button:text-is("Next")',
            ]
            for _ in range(2):
                clicked_next = False
                for nsel in next_selectors:
                    nbtn = dialog.locator(nsel).last
                    if nbtn.count() > 0 and nbtn.is_visible(timeout=1500):
                        if nbtn.get_attribute("aria-disabled") == "true":
                            continue
                        print(f"Dang bam nut 'Tiep' ({nsel}) de sang buoc Dang...", flush=True)
                        nbtn.scroll_into_view_if_needed()
                        nbtn.click()
                        page.wait_for_timeout(2500)
                        clicked_next = True
                        break
                if not clicked_next:
                    break

            if ai_label and not ai_label_done:
                print("Thu bat Nhan AI o buoc xuat ban tiep theo...", flush=True)
                ai_label_done = _enable_ai_label_in_composer(page, dialog)
                if not ai_label_done:
                    err_img = LOGS_DIR / f"fb_ai_label_err_{account_id}.png"
                    page.screenshot(path=str(err_img))
                    send_telegram_file(
                        err_img,
                        caption=f"Khong bat duoc Nhan AI cho bai dang co media AI [{account_id}]. Da tam dung de tranh vi pham chinh sach Meta.",
                        chat_id=chat_id,
                    )
                    print("Loi: Khong bat duoc Nhan AI du da yeu cau (--ai-label). Da dung dang bai.", flush=True)
                    context.close()
                    return False

            # Bấm nút Đăng
            print("Dang bam nut Dang bai...", flush=True)
            post_selectors = [
                '[role="button"][aria-label="Đăng"]',
                '[role="button"][aria-label="Post"]',
                'div[role="button"]:has-text("Đăng")',
                'div[role="button"]:has-text("Post")',
                'button:has-text("Đăng")',
                'button:has-text("Post")',
            ]
            clicked_post = False
            for sel in post_selectors:
                btn = dialog.locator(sel).last
                if btn.count() > 0 and btn.is_visible(timeout=2000):
                    if btn.get_attribute("aria-disabled") == "true":
                        continue
                    btn.scroll_into_view_if_needed()
                    btn.click()
                    clicked_post = True
                    break

            if not clicked_post:
                err_img = LOGS_DIR / f"fb_postbtn_err_{account_id}.png"
                page.screenshot(path=str(err_img))
                send_telegram_file(err_img, caption=f"Khong bam duoc nut Dang cho [{account_id}].", chat_id=chat_id)
                print("Loi: Nut Dang khong kha dung hoac bi vo hieu hoa.", flush=True)
                context.close()
                return False

            # Chờ hộp thoại đóng hẳn để xác nhận đăng thành công thật
            print("Dang cho Facebook hoan tat xuat ban...", flush=True)
            published = False
            wait_pub_start = time.time()
            while time.time() - wait_pub_start < 45:
                page.wait_for_timeout(2000)
                if dialog.count() == 0 or not dialog.is_visible():
                    published = True
                    break
                # Đóng các hộp thoại gợi ý phụ của Fanpage (vd: "Trò chuyện trực tiếp với mọi người" -> "Lúc khác")
                dismissed_popup = False
                for label in ["Lúc khác", "Not now", "Not Now", "Bỏ qua", "Skip"]:
                    try:
                        dbtn = page.get_by_text(label, exact=True).last
                        if dbtn.count() > 0 and dbtn.is_visible(timeout=500):
                            print(f"Dang dong hop thoai goi y ({label})...", flush=True)
                            dbtn.click(force=True)
                            dismissed_popup = True
                            break
                    except Exception:
                        continue
                if not dismissed_popup:
                    try:
                        promo = page.get_by_text("Trò chuyện trực tiếp với mọi người").first
                        if promo.count() > 0 and promo.is_visible(timeout=400):
                            cbtn = page.locator('[aria-label="Đóng"], [aria-label="Close"]').last
                            if cbtn.count() > 0 and cbtn.is_visible(timeout=500):
                                print("Dang dong hop thoai goi y bang nut X...", flush=True)
                                cbtn.click(force=True)
                                dismissed_popup = True
                    except Exception:
                        pass
                if dismissed_popup:
                    page.wait_for_timeout(1500)
                    for sel in post_selectors:
                        try:
                            pbtn = dialog.locator(sel).last
                            if pbtn.count() > 0 and pbtn.is_visible(timeout=800) and pbtn.get_attribute("aria-disabled") != "true":
                                pbtn.click()
                                break
                        except Exception:
                            continue

            if not published:
                err_img = LOGS_DIR / f"fb_publish_timeout_{account_id}.png"
                page.screenshot(path=str(err_img))
                send_telegram_file(
                    err_img,
                    caption=f"Hop thoai dang bai [{account_id}] chua dong sau 45s. Kiem tra anh dinh kem.",
                    chat_id=chat_id,
                )
                print("Loi: Hop thoai dang bai van mo sau khi bam Dang.", flush=True)
                context.close()
                return False

            # Tải lại tường cá nhân để chụp bằng chứng thật
            page.wait_for_timeout(3000)
            try:
                page.goto(target_url, timeout=30000, wait_until="domcontentloaded")
                page.wait_for_timeout(4000)
                page.evaluate("window.scrollBy(0, 380)")
                page.wait_for_timeout(1500)
            except Exception:
                pass

            proof_img = LOGS_DIR / f"fb_posted_{account_id}_{int(time.time())}.png"
            page.screenshot(path=str(proof_img))

            # Cập nhật số bài đã đăng
            if account_id in accounts_data.get("accounts", {}):
                accounts_data["accounts"][account_id]["total_posts"] = (
                    accounts_data["accounts"][account_id].get("total_posts", 0) + 1
                )
                accounts_data["accounts"][account_id]["last_post_at"] = datetime.datetime.now().isoformat()
                save_accounts(accounts_data)

            preview = text.strip()[:120] + ("..." if len(text.strip()) > 120 else "")
            if is_group:
                cap_header = f"Da gui bai len Group [{target_url}] (tai khoan [{account_id}])!"
            elif is_fanpage:
                cap_header = f"Da dang bai thanh cong len Fanpage [{resolved_page_name}] (tai khoan [{account_id}])!"
            else:
                cap_header = f"Da dang bai thanh cong len Facebook ca nhan [{account_id}]!"
            if os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
                send_telegram_file(
                    proof_img,
                    caption=f"{cap_header}\nNoi dung: {preview or '(Chi co media)'}",
                    chat_id=chat_id,
                )

            if is_fanpage:
                _switch_back_to_personal(page, (acc_info or {}).get("display_name", ""))

            record_published(
                "facebook",
                account_id,
                target_id=dedup_target,
                media_path=(media_files[0] if media_files else ""),
                title_or_caption=text,
            )

            print("DANG BAI THANH CONG!", flush=True)
            context.close()
            return True

        except Exception as e:
            err_img = LOGS_DIR / f"fb_fatal_err_{account_id}.png"
            try:
                page.screenshot(path=str(err_img))
                send_telegram_file(err_img, caption=f"Loi dang bai Facebook [{account_id}]: {e}", chat_id=chat_id)
            except Exception:
                pass
            print(f"Loi khi dang bai: {e}", flush=True)
            try:
                context.close()
            except Exception:
                pass
            return False


# ---------------------------------------------------------------------------
# Action 3: Liệt kê tài khoản đã lưu
# ---------------------------------------------------------------------------
def list_accounts() -> None:
    data = load_accounts()
    accounts = data.get("accounts", {})
    if not accounts:
        print("Chua co tai khoan Facebook ca nhan nao duoc luu.")
        return
    print(f"Danh sach tai khoan Facebook ca nhan ({len(accounts)}):")
    for acc_id, info in accounts.items():
        print(
            f"  - [{acc_id}] {info.get('display_name', '')} | "
            f"status={info.get('status')} | posts={info.get('total_posts', 0)} | "
            f"{info.get('profile_url', '')}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Facebook Personal Playwright Publisher")
    sub = parser.add_subparsers(dest="command", required=True)

    p_login = sub.add_parser("login", help="Mo Chrome dang nhap Facebook ca nhan va luu phien")
    p_login.add_argument("--account", default="main", help="Ten dinh danh tai khoan (mac dinh: main)")
    p_login.add_argument("--timeout", type=int, default=600, help="Thoi gian cho dang nhap (giay)")
    p_login.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)

    p_pub = sub.add_parser("publish", help="Dang bai len tuong Facebook ca nhan, Fanpage hoac Group")
    p_pub.add_argument("--account", default="main", help="Ten dinh danh tai khoan")
    p_pub.add_argument("--page", default="", help="Ten, ID hoac link Fanpage (bo trong = dang tuong ca nhan)")
    p_pub.add_argument("--group", default="", help="URL Group Facebook muon dang bai")
    p_pub.add_argument("--text", default="", help="Noi dung bai viet")
    p_pub.add_argument("--media", nargs="*", default=[], help="Danh sach duong dan anh/video")
    p_pub.add_argument("--privacy", default="", choices=["", "public", "friends", "only_me"], help="Che do hien thi")
    p_pub.add_argument("--ai-label", action="store_true", help="Bat Nhan AI ('Them nhan AI') khi bai co anh/video chinh sua hoac tao bang AI")
    p_pub.add_argument("--show-browser", action="store_true", help="Hien cua so trinh duyet khi dang")
    p_pub.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)
    p_pub.add_argument("--force", action="store_true", help="Bo qua chot chan chong trung lap")

    p_pages = sub.add_parser("pages", help="Quet va liet ke cac Fanpage dang quan tri")
    p_pages.add_argument("--account", default="main", help="Ten dinh danh tai khoan")
    p_pages.add_argument("--show-browser", action="store_true", help="Hien cua so trinh duyet khi quet")

    sub.add_parser("accounts", help="Liet ke cac tai khoan Facebook ca nhan da luu")

    args = parser.parse_args()
    if args.command == "login":
        ok = login_account(args.account, timeout_seconds=args.timeout, chat_id=args.chat_id, headless=False)
        sys.exit(0 if ok else 1)
    elif args.command == "publish":
        ok = publish_post(
            account_id=args.account,
            text=args.text,
            media_paths=args.media,
            privacy=args.privacy,
            page_target=args.page,
            group_url=args.group,
            ai_label=args.ai_label,
            headless=not args.show_browser,
            chat_id=args.chat_id,
            force=bool(args.force),
        )
        sys.exit(0 if ok else 1)
    elif args.command == "pages":
        pages = list_managed_pages(account_id=args.account, headless=not args.show_browser)
        sys.exit(0 if pages else 1)
    elif args.command == "accounts":
        list_accounts()


if __name__ == "__main__":
    main()
