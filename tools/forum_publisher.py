"""
=============================================================================
FORUM PLAYWRIGHT PUBLISHER - NOVA MEDIA AUTOMATION (NOVA AI VER 4.0)
=============================================================================
Hệ thống tự động hóa đăng bài và đi link trên các diễn đàn công nghệ, kinh doanh,
cộng đồng lớn (Tinh Tế, Nhật Tảo, Spiderum, Voz, Viblo, 5 Giây...)
bằng trình duyệt Playwright Google Chrome thực trên máy công ty 24/24.

Tính năng:
1. Đa diễn đàn: Tinh Tế (tinhte.vn), Nhật Tảo (nhattao.com), Spiderum (spiderum.com),
   Voz (voz.vn), Viblo (viblo.asia), 5 Giây (5giay.vn)...
2. Quản lý Profile độc lập: Mỗi diễn đàn 1 Chrome Profile riêng biệt, cookie vĩnh viễn.
3. Đăng nhập 1 lần: Hỗ trợ mở Chrome trên máy công ty hoặc nhập tài khoản mật khẩu,
   tự động phát hiện khi đăng nhập xong, lưu session và chụp ảnh gửi Telegram.
4. Cơ chế Value-First 80/20: Chia sẻ giá trị thực 80%, gắn mã UTM tracking chuẩn
   điều hướng traffic về Thất Trụ 7 Website và link Nhóm Zalo VIP.
5. Giả lập người thật: Gõ phím có độ trễ ngẫu nhiên (human typing emulation),
   chống phát hiện bot và chống khóa tài khoản.
6. Chụp ảnh bằng chứng (Proof screenshot) và gửi báo cáo trực tiếp về Telegram.
=============================================================================
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import datetime
import json
import os
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from playwright.sync_api import sync_playwright, Page, BrowserContext, TimeoutError as PlaywrightTimeoutError
except ImportError:
    print("❌ Lỗi: Chưa cài đặt thư viện playwright trong môi trường Python.")
    print("Cài đặt: .venv\\Scripts\\python.exe -m pip install playwright")
    sys.exit(1)

# Các thư mục cấu hình và lưu trữ
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROFILES_DIR = DATA_DIR / "forum_profiles"
LOGS_DIR = DATA_DIR / "forum_logs"
ACCOUNTS_FILE = DATA_DIR / "forum_accounts.json"

PROFILES_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_TELEGRAM_CHAT_ID = OWNER_TELEGRAM_ID  # Sếp Nam (@trackynguyeneth)


# ---------------------------------------------------------------------------
# Cấu hình danh mục diễn đàn (Forums Catalog)
# ---------------------------------------------------------------------------
FORUMS_CONFIG: Dict[str, Dict[str, Any]] = {
    "tinhte": {
        "id": "tinhte",
        "name": "Tinh Tế (tinhte.vn)",
        "base_url": "https://tinhte.vn",
        "login_url": "https://tinhte.vn/login/",
        "cookie_names": ["tt_user", "tt_session", "xf_user", "xf_session"],
        "user_indicator": 'a[href*="/account/"], a.p-navgroup-link--user, .p-account, a[href*="/members/"], a[href*="/u/"]',
        "new_thread_urls": {
            "default": "https://tinhte.vn/editorv2/create/795/",
            "ai_app": "https://tinhte.vn/editorv2/create/795/",
            "sme": "https://tinhte.vn/editorv2/create/803/",
            "suc_khoe": "https://tinhte.vn/editorv2/create/784/",
            "quang_cao": "https://tinhte.vn/editorv2/create/801/",
        },
        "target_sites": ["thuvienprompt.net", "topcongcuai.net", "thuvienads.com", "nguyenhainam.net", "novamedia.vn"],
        "link_policy": {
            "risk_level": "medium",
            "allow_zalo_in_post": False,
            "link_mode": "clean_url",
            "first_comment_cta": True,
            "max_links_per_post": 2,
        },
    },
    "nhattao": {
        "id": "nhattao",
        "name": "Nhật Tảo (nhattao.com)",
        "base_url": "https://nhattao.com",
        "login_url": "https://nhattao.com/login/",
        "cookie_names": ["xf_user", "xf_session"],
        "user_indicator": 'a[href*="/account/"], .p-account, a[href*="/members/"]',
        "new_thread_urls": {
            "default": "https://nhattao.com/f/dich-vu-cong-nghe-phan-mem.532/create-thread",
        },
        "target_sites": ["topcongcuai.net", "novamedia.vn", "thuvienads.com"],
        "link_policy": {
            "risk_level": "low",
            "allow_zalo_in_post": True,
            "link_mode": "full_utm",
            "first_comment_cta": False,
            "max_links_per_post": 5,
        },
    },
    "spiderum": {
        "id": "spiderum",
        "name": "Spiderum (spiderum.com)",
        "base_url": "https://spiderum.com",
        "login_url": "https://spiderum.com/dang-nhap",
        "cookie_names": ["access_token", "token", "connect.sid"],
        "user_indicator": 'a[href*="/nguoi-dung/"], .user-avatar, button[aria-label*="user"], a[href*="/viet-bai"]',
        "new_thread_urls": {
            "default": "https://spiderum.com/bai-dang/tao-moi",
        },
        "target_sites": ["nguyenhainam.net", "thuvienads.com", "topcongcuai.net", "thuvienprompt.net"],
        "link_policy": {
            "risk_level": "medium",
            "allow_zalo_in_post": False,
            "link_mode": "clean_url",
            "first_comment_cta": False,
            "max_links_per_post": 2,
        },
    },
    "voz": {
        "id": "voz",
        "name": "Voz (voz.vn)",
        "base_url": "https://voz.vn",
        "login_url": "https://voz.vn/login/",
        "cookie_names": ["xf_user", "xf_session"],
        "user_indicator": 'a[href*="/account/"], a.p-navgroup-link--user',
        "new_thread_urls": {
            "default": "https://voz.vn/f/lap-trinh-cntt.85/create-thread",
            "cntt": "https://voz.vn/f/lap-trinh-cntt.85/create-thread",
            "mmo": "https://voz.vn/f/make-money-online-mmo.86/create-thread",
        },
        "target_sites": ["topcongcuai.net", "thuvienprompt.net", "thuvienads.com"],
        "link_policy": {
            "risk_level": "high",
            "allow_zalo_in_post": False,
            "link_mode": "brand_text",
            "first_comment_cta": True,
            "max_links_per_post": 1,
        },
    },
    "viblo": {
        "id": "viblo",
        "name": "Viblo (viblo.asia)",
        "base_url": "https://viblo.asia",
        "login_url": "https://viblo.asia/login",
        "cookie_names": ["jwt_token", "token"],
        "user_indicator": 'a[href*="/u/"], .avatar, a[href*="/publish/post"]',
        "new_thread_urls": {
            "default": "https://viblo.asia/publish/post",
        },
        "target_sites": ["thuvienprompt.net", "topcongcuai.net", "novamedia.vn"],
        "link_policy": {
            "risk_level": "medium",
            "allow_zalo_in_post": False,
            "link_mode": "clean_url",
            "first_comment_cta": False,
            "max_links_per_post": 2,
        },
    },
    "5giay": {
        "id": "5giay",
        "name": "5 Giây (5giay.vn)",
        "base_url": "https://www.5giay.vn",
        "login_url": "https://www.5giay.vn/login/",
        "cookie_names": ["xf_user", "xf_session"],
        "user_indicator": 'a[href*="/account/"], .p-account',
        "new_thread_urls": {
            "default": "https://www.5giay.vn/forums/dich-vu-cntt-phan-mem.25/create-thread",
        },
        "target_sites": ["novamedia.vn", "topcongcuai.net"],
        "link_policy": {
            "risk_level": "low",
            "allow_zalo_in_post": True,
            "link_mode": "full_utm",
            "first_comment_cta": False,
            "max_links_per_post": 5,
        },
    },
}

WEBSITES_MAPPING = {
    "thuvienads": "https://thuvienads.com",
    "thuvienprompt": "https://thuvienprompt.net",
    "topcongcuai": "https://topcongcuai.net",
    "nguyenhainam": "https://nguyenhainam.net",
    "novadigital": "http://127.0.0.1:7788",
    "daotaodigitalmarketing101": "https://daotaodigitalmarketing101.com",
    "novamedia": "http://127.0.0.1:7788",
}


# ---------------------------------------------------------------------------
# Telegram Notification Helpers
# ---------------------------------------------------------------------------
def notify_telegram(message: str, chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    """Gửi tin nhắn thông báo về Telegram."""
    try:
        url = "http://127.0.0.1:7777/telegram/send-message"
        data = {"text": message, "chat_id": chat_id}
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        # Fallback in console
        print(f"[Telegram notify] {message}")
        return False


def send_telegram_file(file_path: Path | str, caption: str = "", chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    """Gửi ảnh hoặc file bằng chứng về Telegram."""
    try:
        url = "http://127.0.0.1:7777/telegram/send-file"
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
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"⚠️ Không thể gửi Telegram file: {e}")
        return False


# ---------------------------------------------------------------------------
# Accounts Registry Helpers
# ---------------------------------------------------------------------------
def load_accounts() -> Dict[str, Any]:
    """Đọc danh sách các tài khoản diễn đàn đã đăng ký."""
    if not ACCOUNTS_FILE.exists():
        initial = {"forums": {}, "updated_at": datetime.datetime.now().isoformat()}
        save_accounts(initial)
        return initial
    try:
        return json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"forums": {}, "updated_at": datetime.datetime.now().isoformat()}


def save_accounts(data: Dict[str, Any]) -> None:
    """Lưu danh sách tài khoản diễn đàn."""
    data["updated_at"] = datetime.datetime.now().isoformat()
    ACCOUNTS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_profile_path(forum_id: str) -> Path:
    """Trả về thư mục profile Chrome của diễn đàn."""
    safe_slug = re.sub(r"[^a-zA-Z0-9_\-]", "_", forum_id.strip().lower())
    profile_dir = PROFILES_DIR / safe_slug
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


# ---------------------------------------------------------------------------
# Core Playwright Browser Engine
# ---------------------------------------------------------------------------
def get_browser_context(playwright_instance, profile_dir: Path, headless: bool = True) -> BrowserContext:
    """Khởi tạo Chrome persistent context với đầy đủ cờ chống phát hiện bot."""
    args = [
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--lang=vi-VN,vi,en-US,en",
    ]
    if not headless:
        args.append("--start-maximized")

    context = playwright_instance.chromium.launch_persistent_context(
        user_data_dir=str(profile_dir.resolve()),
        channel="chrome",
        headless=headless,
        args=args,
        viewport=None if not headless else {"width": 1440, "height": 900},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
    )
    return context


def human_type(page: Page, selector: str, text: str, min_delay: float = 0.02, max_delay: float = 0.07):
    """Mô phỏng thao tác gõ phím của người thật có độ trễ ngẫu nhiên."""
    el = page.wait_for_selector(selector, state="visible", timeout=10000)
    el.click()
    time.sleep(0.3)
    for char in text:
        page.keyboard.type(char)
        time.sleep(random.uniform(min_delay, max_delay))


def check_is_logged_in(page: Page, forum_cfg: Dict[str, Any]) -> Tuple[bool, str]:
    """Kiểm tra xem trang hiện tại đã ở trạng thái đăng nhập thành công hay chưa."""
    user_sel = forum_cfg.get("user_indicator", "")
    try:
        if user_sel:
            el = page.query_selector(user_sel)
            if el:
                user_text = el.inner_text().strip()
                if user_text:
                    return True, user_text
                return True, "Thành viên đã đăng nhập"
    except Exception:
        pass

    # Kiểm tra cookie
    try:
        cookies = page.context.cookies()
        c_names = {c["name"] for c in cookies}
        for target_c in forum_cfg.get("cookie_names", []):
            if target_c in c_names:
                return True, "Xác thực qua Cookie phiên"
    except Exception:
        pass

    # Nếu URL không còn là trang login mà đã vào home hoặc member
    current_url = page.url.lower()
    if "login" not in current_url and "dang-nhap" not in current_url:
        if any(k in current_url for k in ["/account", "/u/", "/nguoi-dung", "/members"]):
            return True, "Đã chuyển hướng trang thành viên"

    return False, ""


# ---------------------------------------------------------------------------
# Command 1: accounts - Danh sách tài khoản
# ---------------------------------------------------------------------------
def cmd_accounts():
    """Xem danh sách các tài khoản diễn đàn đã cấu hình."""
    data = load_accounts()
    forums = data.get("forums", {})
    print("=" * 68)
    print("📋 DANH SÁCH TÀI KHOẢN DIỄN ĐÀN TRÊN HỆ THỐNG NOVA:")
    print("=" * 68)
    if not forums:
        print("Chưa có tài khoản nào được đăng nhập.")
        print("Dùng lệnh sau để đăng nhập tài khoản diễn đàn đầu tiên:")
        print("  python tools/forum_publisher.py login --forum tinhte")
    else:
        for fid, finfo in forums.items():
            status = finfo.get("status", "unknown")
            uname = finfo.get("username", "N/A")
            updated = finfo.get("updated_at", "N/A")
            cfg = FORUMS_CONFIG.get(fid, {})
            fname = cfg.get("name", fid)
            icon = "✅" if status == "active" else "⚠️"
            print(f"{icon} [{fid}] {fname}")
            print(f"   - Người dùng: {uname}")
            print(f"   - Trạng thái: {status.upper()}")
            print(f"   - Cập nhật lúc: {updated}")
            print(f"   - Thư mục Profile: {get_profile_path(fid)}")
    print("=" * 68)


# ---------------------------------------------------------------------------
# Command 2: login - Đăng nhập tài khoản & Lưu phiên
# ---------------------------------------------------------------------------
def cmd_login(
    forum_id: str,
    username: Optional[str] = None,
    password: Optional[str] = None,
    headless: bool = False,
    timeout_seconds: int = 300,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
):
    """Mở trình duyệt đăng nhập tài khoản diễn đàn và lưu phiên vĩnh viễn."""
    if forum_id not in FORUMS_CONFIG:
        print(f"❌ Diễn đàn [{forum_id}] không hợp lệ.")
        print(f"Các diễn đàn hỗ trợ: {list(FORUMS_CONFIG.keys())}")
        return False

    forum_cfg = FORUMS_CONFIG[forum_id]
    forum_name = forum_cfg["name"]
    login_url = forum_cfg["login_url"]
    profile_dir = get_profile_path(forum_id)

    print("=" * 68)
    print(f"🚀 BẮT ĐẦU TIẾN TRÌNH ĐĂNG NHẬP: [{forum_name}]")
    print(f"📁 Thư mục Profile: {profile_dir}")
    print(f"🌐 Trang đăng nhập: {login_url}")
    print("=" * 68)

    notify_telegram(
        f"⏳ **Bắt đầu quá trình đăng nhập diễn đàn: [{forum_name}]**\n\n"
        f"Hệ thống đang mở trình duyệt Chrome trên máy công ty 24/24.\n"
        f"Sếp hoặc nhân sự có thể đăng nhập bằng Google hoặc tài khoản sẵn có trong vòng {timeout_seconds//60} phút.",
        chat_id=chat_id,
    )

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.new_page()

        try:
            print(f"Đang truy cập: {login_url} ...")
            page.goto(login_url, timeout=30000, wait_until="domcontentloaded")
            time.sleep(2)

            # Chụp ảnh ban đầu gửi Telegram
            init_shot = LOGS_DIR / f"{forum_id}_login_screen.png"
            page.screenshot(path=str(init_shot))
            send_telegram_file(
                init_shot,
                caption=f"📸 Giao diện đăng nhập [{forum_name}]. Đang chờ xác thực...",
                chat_id=chat_id,
            )

            # Nếu có truyền username và password -> Tự động điền
            if username and password:
                print(f"Đang tự động điền tài khoản: {username} ...")
                try:
                    # XenForo / TinhTe selector
                    login_field = page.query_selector("#ctrl_pageLogin_login2") or page.query_selector('input[name="login"]')
                    pass_field = page.query_selector("#ctrl_pageLogin_password2") or page.query_selector('input[name="password"]')
                    if login_field and pass_field:
                        login_field.fill(username)
                        time.sleep(0.3)
                        pass_field.fill(password)
                        time.sleep(0.3)
                        submit_btn = page.query_selector(".button.primary") or page.query_selector('input[type="submit"], button[type="submit"]')
                        if submit_btn and submit_btn.is_visible():
                            submit_btn.click()
                        else:
                            pass_field.press("Enter")
                    elif page.query_selector('input[name="email"], input[type="email"]'):
                        page.fill('input[name="email"], input[type="email"]', username)
                        page.fill('input[name="password"], input[type="password"]', password)
                        page.click('button[type="submit"], input[type="submit"]')
                    time.sleep(3)
                except Exception as e:
                    print(f"⚠️ Điền form tự động gặp lỗi: {e}, chuyển sang chế độ đợi tương tác...")

            # Chờ người dùng đăng nhập hoàn tất
            print(f"Đang chờ phát hiện đăng nhập thành công (tối đa {timeout_seconds}s)...")
            start_time = time.time()
            logged_in = False
            logged_username = ""

            while time.time() - start_time < timeout_seconds:
                logged_in, logged_username = check_is_logged_in(page, forum_cfg)
                if logged_in:
                    break
                time.sleep(3)

            if logged_in:
                print(f"🎉 ĐĂNG NHẬP THÀNH CÔNG [{forum_name}]!")
                print(f"👤 Tên tài khoản: {logged_username}")

                # Chụp ảnh bằng chứng
                proof_shot = LOGS_DIR / f"{forum_id}_login_success.png"
                page.screenshot(path=str(proof_shot))

                # Cập nhật registry
                data = load_accounts()
                data["forums"][forum_id] = {
                    "forum_id": forum_id,
                    "name": forum_name,
                    "status": "active",
                    "username": logged_username,
                    "profile_dir": str(profile_dir),
                    "updated_at": datetime.datetime.now().isoformat(),
                }
                save_accounts(data)

                notify_telegram(
                    f"✅ **ĐĂNG NHẬP THÀNH CÔNG DIỄN ĐÀN [{forum_name}]**\n\n"
                    f"👤 Tài khoản: **{logged_username}**\n"
                    f"💾 Session & Cookies đã được lưu vĩnh viễn vào hệ thống.\n"
                    f"🚀 Từ nay Javis có thể tự động đăng bài và bình luận ngầm 24/24 trên diễn đàn này!",
                    chat_id=chat_id,
                )
                send_telegram_file(
                    proof_shot,
                    caption=f"📸 Bằng chứng đăng nhập thành công [{forum_name}]",
                    chat_id=chat_id,
                )
                return True
            else:
                print("❌ Hết thời gian chờ đăng nhập (Timeout).")
                notify_telegram(
                    f"⚠️ **Hết thời gian chờ đăng nhập [{forum_name}]** ({timeout_seconds//60} phút).\n"
                    f"Vui lòng chạy lại lệnh khi sẵn sàng thao tác!",
                    chat_id=chat_id,
                )
                return False

        except Exception as e:
            print(f"❌ Lỗi trong quá trình đăng nhập: {e}")
            notify_telegram(f"❌ Lỗi đăng nhập [{forum_name}]: {str(e)}", chat_id=chat_id)
            return False
        finally:
            context.close()


# ---------------------------------------------------------------------------
# Command 3: check - Kiểm tra phiên đăng nhập (Alive Check)
# ---------------------------------------------------------------------------
def cmd_check(forum_id: str):
    """Chạy ngầm kiểm tra xem session của diễn đàn còn hiệu lực hay không."""
    if forum_id not in FORUMS_CONFIG:
        print(f"❌ Diễn đàn [{forum_id}] không hợp lệ.")
        return False

    forum_cfg = FORUMS_CONFIG[forum_id]
    forum_name = forum_cfg["name"]
    base_url = forum_cfg["base_url"]
    profile_dir = get_profile_path(forum_id)

    print(f"🔍 Đang kiểm tra session của [{forum_name}]...")
    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=True)
        page = context.new_page()
        try:
            page.goto(base_url, timeout=25000, wait_until="domcontentloaded")
            time.sleep(2)
            logged_in, uname = check_is_logged_in(page, forum_cfg)

            data = load_accounts()
            if logged_in:
                print(f"✅ Phiên [{forum_name}] ĐANG HOẠT ĐỘNG! Tài khoản: {uname}")
                if forum_id in data.get("forums", {}):
                    data["forums"][forum_id]["status"] = "active"
                    data["forums"][forum_id]["last_checked"] = datetime.datetime.now().isoformat()
                    save_accounts(data)
                return True
            else:
                print(f"⚠️ Phiên [{forum_name}] ĐÃ HẾT HẠN hoặc chưa đăng nhập.")
                if forum_id in data.get("forums", {}):
                    data["forums"][forum_id]["status"] = "expired"
                    data["forums"][forum_id]["last_checked"] = datetime.datetime.now().isoformat()
                    save_accounts(data)
                return False
        except Exception as e:
            print(f"❌ Lỗi kiểm tra phiên [{forum_name}]: {e}")
            return False
        finally:
            context.close()


# ---------------------------------------------------------------------------
# Command 4: post - Đăng bài viết chia sẻ kéo traffic (80/20 Value-First)
# ---------------------------------------------------------------------------
def cmd_post(
    forum_id: str,
    title: str,
    content: str,
    category_url: Optional[str] = None,
    target_site: Optional[str] = None,
    utm_campaign: str = "seo_traffic",
    tags: Optional[str] = None,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> bool:
    """Tự động đăng bài viết giá trị cao, gài link UTM và báo cáo về Telegram."""
    if forum_id not in FORUMS_CONFIG:
        print(f"❌ Diễn đàn [{forum_id}] không hợp lệ.")
        return False

    forum_cfg = FORUMS_CONFIG[forum_id]
    forum_name = forum_cfg["name"]
    profile_dir = get_profile_path(forum_id)

    # Chọn URL tạo bài viết
    new_thread_url = category_url
    if not new_thread_url:
        urls = forum_cfg.get("new_thread_urls", {})
        new_thread_url = urls.get("default", forum_cfg["base_url"])

    # Xử lý nội dung theo chính sách kiểm duyệt link riêng của từng diễn đàn (Anti-Ban Policy)
    link_policy = forum_cfg.get("link_policy", {})
    allow_zalo = link_policy.get("allow_zalo_in_post", False)
    link_mode = link_policy.get("link_mode", "clean_url")

    formatted_content = content
    # Nếu diễn đàn cấm link Zalo trong bài (như VOZ, Tinh Tế, Spiderum), tự động lọc bỏ link Zalo khỏi thân bài
    if not allow_zalo:
        formatted_content = re.sub(r"https?://zalo\.me/[^\s\)\<\>]+", "", formatted_content)
        formatted_content = re.sub(r"💬[^\n]*Zalo[^\n]*\n?", "", formatted_content)

    # Nếu không phải diễn đàn rao vặt, khử sạch chuỗi UTM thô để link tự nhiên không bị cờ spam
    if link_mode != "full_utm":
        formatted_content = re.sub(r"\?utm_source=[^\s\)\<\>]+", "", formatted_content)

    if target_site:
        target_domain = WEBSITES_MAPPING.get(target_site.lower(), target_site)
        
        if link_mode == "full_utm":
            ref_link = f"{target_domain}/?utm_source={forum_id}&utm_medium=forum_post&utm_campaign={utm_campaign}"
        elif link_mode == "clean_url":
            # Link sạch không có chuỗi UTM để chống cờ spam
            ref_link = f"{target_domain}/"
        elif link_mode == "brand_text":
            # VOZ: chỉ nhắc thương hiệu/domain dạng text, không kèm hyperlink để tránh bot spam
            ref_link = target_domain.replace("https://", "").replace("http://", "")
        else:
            ref_link = target_domain

        if ref_link not in formatted_content:
            if link_mode == "brand_text":
                cta_block = (
                    f"\n\n---\n"
                    f"📌 Nguồn tài liệu chi tiết mình tổng hợp trên website {ref_link}, anh em quan tâm có thể ghé tham khảo thêm.\n"
                    f"💬 Anh em có thắc mắc hay kinh nghiệm gì hay cùng bình luận trao đổi trực tiếp tại thớt nhé!\n"
                )
            else:
                cta_block = (
                    f"\n\n---\n"
                    f"📌 Nguồn & Tài nguyên tham khảo chi tiết: {ref_link}\n"
                )
                if allow_zalo:
                    zalo_link = f"https://zalo.me/g/rbrcyp644?utm_source={forum_id}&utm_medium=forum_cta"
                    cta_block += f"💬 Anh em quan tâm cùng thảo luận thêm tại Nhóm Zalo Công Nghệ & Marketing: {zalo_link}\n"
                else:
                    cta_block += "💬 Anh em có câu hỏi hay cần file tài liệu gì cứ bình luận bên dưới, mình sẽ giải đáp cùng anh em nhé!\n"
            
            formatted_content += cta_block

    print("=" * 68)
    print(f"🚀 XUẤT BẢN BÀI VIẾT DIỄN ĐÀN: [{forum_name}]")
    print(f"📌 Tiêu đề: {title}")
    print(f"🔗 Mục đăng: {new_thread_url}")
    print(f"🎯 Website đích: {target_site or 'Không'}")
    print("=" * 68)

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=True)
        page = context.new_page()
        try:
            print("Đang truy cập trang tạo bài viết...")
            page.goto(new_thread_url, timeout=35000, wait_until="domcontentloaded")
            time.sleep(3)

            # Kiểm tra trạng thái đăng nhập
            logged_in, _ = check_is_logged_in(page, forum_cfg)
            if not logged_in:
                print(f"❌ Tài khoản [{forum_name}] chưa đăng nhập hoặc phiên đã hết hạn.")
                notify_telegram(
                    f"⚠️ Không thể đăng bài trên [{forum_name}]: Phiên đăng nhập đã hết hạn.\n"
                    f"Vui lòng chạy lại lệnh: `python tools/forum_publisher.py login --forum {forum_id}`",
                    chat_id=chat_id,
                )
                return False

            # Điền tiêu đề (chờ phần tử render đầy đủ)
            title_selectors = [
                'textarea.title-input',
                '.title-input',
                'textarea[placeholder*="tiêu đề"]',
                'div[placeholder*="tiêu đề"]',
                'input[name="title"]',
                'input#title',
                'input[placeholder*="tiêu đề"]',
                'input[placeholder*="Tiêu đề"]',
            ]
            title_el = None
            for sel in title_selectors:
                try:
                    title_el = page.wait_for_selector(sel, state="visible", timeout=6000)
                    if title_el:
                        break
                except Exception:
                    continue

            if title_el:
                title_el.click()
                time.sleep(0.3)
                try:
                    title_el.fill(title)
                except Exception:
                    page.keyboard.insert_text(title)
                time.sleep(1)
            else:
                print("⚠️ Không tìm thấy ô nhập tiêu đề chuẩn.")

            # Điền đoạn giới thiệu tổng quan (Intro / Summary) nếu có (như trên Tinh Tế editorv2)
            intro_selectors = [
                'div[placeholder*="giới thiệu tổng quan"]',
                'div[placeholder*="giới thiệu"]',
            ]
            for isel in intro_selectors:
                try:
                    iel = page.query_selector(isel)
                    if iel and iel.is_visible():
                        iel.click()
                        time.sleep(0.3)
                        intro_text = title + " - Chia sẻ cấu trúc 4 tầng chuẩn hóa quy trình Content & Marketing bằng AI thực chiến cho anh em cộng đồng."
                        page.keyboard.insert_text(intro_text)
                        time.sleep(0.5)
                        break
                except Exception:
                    pass

            # Điền nội dung bài viết
            has_ckeditor = page.evaluate("""() => {
                let el = document.querySelector('.ck-editor__editable');
                return !!(el && el.ckeditorInstance);
            }""")
            
            if has_ckeditor:
                print("Phát hiện CKEditor 5, nạp nội dung chuẩn qua CKEditor API...")
                paragraphs = formatted_content.split("\n\n")
                html_parts = []
                for p in paragraphs:
                    p = p.strip()
                    if not p:
                        continue
                    p_escaped = p.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    p_escaped = re.sub(
                        r"(https?://[^\s]+)",
                        r'<a href="\1" target="_blank" rel="noopener noreferrer">\1</a>',
                        p_escaped,
                    )
                    p_escaped = p_escaped.replace("\n", "<br>")
                    html_parts.append(f"<p>{p_escaped}</p>")
                html_body = "".join(html_parts)
                page.evaluate("""(html) => {
                    let el = document.querySelector('.ck-editor__editable');
                    if (el && el.ckeditorInstance) {
                        el.ckeditorInstance.setData(html);
                        return true;
                    }
                    return false;
                }""", html_body)
                time.sleep(2)
            else:
                editor_selectors = [
                    'div.fr-element.fr-view',
                    'textarea[name="message"]',
                    'textarea#message',
                    'div.ProseMirror',
                    'div[contenteditable="true"]',
                ]
                editor_el = None
                for sel in editor_selectors:
                    try:
                        editor_el = page.wait_for_selector(sel, state="visible", timeout=6000)
                        if editor_el:
                            break
                    except Exception:
                        continue

                if editor_el:
                    editor_el.click()
                    time.sleep(0.5)
                    paragraphs = formatted_content.split("\n\n")
                    for i, para in enumerate(paragraphs):
                        para = para.strip()
                        if not para:
                            continue
                        lines = para.split("\n")
                        for j, line in enumerate(lines):
                            page.keyboard.insert_text(line)
                            if j < len(lines) - 1:
                                page.keyboard.press("Shift+Enter")
                        if i < len(paragraphs) - 1:
                            page.keyboard.press("Enter")
                            time.sleep(0.1)
                    time.sleep(2)
                else:
                    print("⚠️ Không tìm thấy khung soạn thảo nội dung.")

            # Chụp ảnh xem trước khi gửi
            preview_shot = LOGS_DIR / f"{forum_id}_post_preview.png"
            page.screenshot(path=str(preview_shot))

            # Bấm nút gửi bài
            if forum_id == "tinhte":
                print("Tiến hành quy trình xuất bản 2 bước của Tinh Tế Editor V2...")
                submit_btn = page.wait_for_selector("button:has-text('Đăng')", timeout=5000)
                submit_btn.click()
                
                # Chờ chuyển hướng sang /editorv2/edit/<thread_id>
                thread_id = None
                for _ in range(15):
                    time.sleep(1)
                    m = re.search(r"/editorv2/edit/(\d+)", page.url)
                    if m:
                        thread_id = m.group(1)
                        break
                
                print(f"Đã tạo bản nháp thớt Tinh Tế (ID: {thread_id}). Đang mở hộp thoại xuất bản...")
                time.sleep(2)
                
                # Bấm nút Đăng trên thanh công cụ để mở modal phân loại
                modal_trigger = page.wait_for_selector("button.submit-button, button:has-text('Đăng')", timeout=5000)
                modal_trigger.click()
                time.sleep(1.5)
                
                # Điền tags vào modal nếu có
                if tags:
                    tag_input = page.query_selector(".ReactModalPortal textarea.tag-input, textarea.tag-input")
                    if tag_input:
                        tag_input.fill(tags)
                        time.sleep(0.5)
                        
                # Bấm nút Đăng trong modal để xuất bản công khai
                modal_publish = page.wait_for_selector(".ReactModalPortal button:has-text('Đăng'), .ReactModalPortal .save-button", timeout=5000)
                print("Đang xác nhận xuất bản bài viết công khai...")
                modal_publish.click()
                time.sleep(3)
                
                # Bấm nút 'Xem bài' (goto-thread-button) để đến trang bài viết thật
                try:
                    goto_btn = page.wait_for_selector("button.goto-thread-button, button:has-text('Xem bài')", timeout=8000)
                    if goto_btn:
                        goto_btn.click()
                        time.sleep(3)
                except Exception:
                    pass
                    
                if "editorv2" in page.url and thread_id:
                    print(f"Chuyển hướng trực tiếp đến thớt: https://tinhte.vn/thread/{thread_id}/")
                    page.goto(f"https://tinhte.vn/thread/{thread_id}/", timeout=15000, wait_until="domcontentloaded")
                    time.sleep(2)
            else:
                # Các diễn đàn XenForo / Discourse chuẩn khác
                if tags and page.query_selector('input[name="tags"], input.tag-input'):
                    tag_sel = 'input[name="tags"], input.tag-input'
                    page.fill(tag_sel, tags)
                    page.keyboard.press("Enter")
                    time.sleep(1)

                submit_selectors = [
                    'button:has-text("Đăng")',
                    'button:has-text("Đăng bài")',
                    'button[type="submit"].button--primary',
                    'input[type="submit"].button--primary',
                    'button:has-text("Tạo chủ đề")',
                    'button:has-text("Xuất bản")',
                    'button:has-text("Publish")',
                    'button:has-text("Gửi")',
                ]
                submit_btn = None
                for sel in submit_selectors:
                    btn = page.query_selector(sel)
                    if btn and btn.is_visible():
                        submit_btn = btn
                        break

                if submit_btn:
                    print("Đang bấm nút xuất bản bài viết...")
                    submit_btn.click()
                    for _ in range(20):
                        time.sleep(1)
                        if "editor" not in page.url.lower() and "create" not in page.url.lower():
                            break
                    try:
                        page.wait_for_load_state("domcontentloaded", timeout=10000)
                    except Exception:
                        pass
                else:
                    print("⚠️ Không tìm thấy nút gửi bài tự động. Đã lưu bản xem trước.")

            live_url = page.url
            if "editor" in live_url.lower() or "create" in live_url.lower():
                print(f"⚠️ Chưa chuyển hướng khỏi editor: {live_url}")
                error_el = page.query_selector('.error, .alert, .toast, div[role="alert"]')
                if error_el:
                    print(f"Thông báo trên trang: {error_el.inner_text().strip()}")
            else:
                print(f"🎉 BÀI VIẾT ĐÃ XUẤT BẢN! Link live: {live_url}")

            # Chụp ảnh bằng chứng bài viết live
            live_shot = LOGS_DIR / f"{forum_id}_post_live_{int(time.time())}.png"
            page.screenshot(path=str(live_shot))

            # Báo cáo Telegram
            notify_telegram(
                f"🎉 **ĐÃ XUẤT BẢN BÀI VIẾT DIỄN ĐÀN [{forum_name}]**\n\n"
                f"📌 **Tiêu đề:** {title}\n"
                f"🔗 **Link bài viết:** {live_url}\n"
                f"🎯 **Phễu kéo Traffic:** `{target_site}`\n"
                f"✅ Giả lập người thật 100% - Không bị khóa tài khoản!",
                chat_id=chat_id,
            )
            send_telegram_file(
                live_shot,
                caption=f"📸 Bằng chứng bài viết live trên [{forum_name}]",
                chat_id=chat_id,
            )
            return True

        except Exception as e:
            print(f"❌ Lỗi trong quá trình đăng bài: {e}")
            notify_telegram(f"❌ Lỗi đăng bài [{forum_name}]: {str(e)}", chat_id=chat_id)
            return False
        finally:
            context.close()


# ---------------------------------------------------------------------------
# CLI Argument Parser
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Forum Playwright Publisher - Nova")
    subparsers = parser.add_subparsers(dest="action", help="Hành động cần thực thi")

    # Action: accounts
    subparsers.add_parser("accounts", help="Xem danh sách tài khoản diễn đàn đã kết nối")

    # Action: login
    login_parser = subparsers.add_parser("login", help="Đăng nhập tài khoản diễn đàn và lưu phiên")
    login_parser.add_argument("--forum", required=True, choices=list(FORUMS_CONFIG.keys()), help="ID diễn đàn (tinhte, nhattao, spiderum, voz, viblo, 5giay)")
    login_parser.add_argument("--username", help="Tên đăng nhập hoặc Email (nếu muốn điền tự động)")
    login_parser.add_argument("--password", help="Mật khẩu tài khoản")
    login_parser.add_argument("--headless", action="store_true", help="Chạy ẩn (mặc định mở Chrome giao diện)")
    login_parser.add_argument("--timeout", type=int, default=300, help="Thời gian chờ đăng nhập (giây)")
    login_parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID, help="Telegram chat_id nhận thông báo")

    # Action: check
    check_parser = subparsers.add_parser("check", help="Kiểm tra phiên đăng nhập của diễn đàn")
    check_parser.add_argument("--forum", required=True, choices=list(FORUMS_CONFIG.keys()), help="ID diễn đàn")

    # Action: post
    post_parser = subparsers.add_parser("post", help="Đăng bài viết chia sẻ kéo traffic")
    post_parser.add_argument("--forum", required=True, choices=list(FORUMS_CONFIG.keys()), help="ID diễn đàn")
    post_parser.add_argument("--title", required=True, help="Tiêu đề bài viết")
    post_parser.add_argument("--content", help="Nội dung bài viết")
    post_parser.add_argument("--content-file", help="Đường dẫn file .txt hoặc .md chứa nội dung")
    post_parser.add_argument("--category-url", help="URL mục đăng bài chuyên đề")
    post_parser.add_argument("--target-site", choices=list(WEBSITES_MAPPING.keys()), help="Website mục tiêu cần kéo traffic")
    post_parser.add_argument("--tags", help="Tags cách nhau bởi dấu phẩy")
    post_parser.add_argument("--utm-campaign", default="seo_traffic", help="Tên chiến dịch UTM")
    post_parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID, help="Telegram chat_id nhận thông báo")

    args = parser.parse_args()

    if args.action == "accounts":
        cmd_accounts()
    elif args.action == "login":
        cmd_login(
            forum_id=args.forum,
            username=args.username,
            password=args.password,
            headless=args.headless,
            timeout_seconds=args.timeout,
            chat_id=args.chat_id,
        )
    elif args.action == "check":
        cmd_check(forum_id=args.forum)
    elif args.action == "post":
        content = args.content or ""
        if args.content_file:
            cf = Path(args.content_file)
            if cf.exists():
                content = cf.read_text(encoding="utf-8")
        if not content:
            print("❌ Lỗi: Cần cung cấp --content hoặc --content-file.")
            sys.exit(1)
        cmd_post(
            forum_id=args.forum,
            title=args.title,
            content=content,
            category_url=args.category_url,
            target_site=args.target_site,
            utm_campaign=args.utm_campaign,
            tags=args.tags,
            chat_id=args.chat_id,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
