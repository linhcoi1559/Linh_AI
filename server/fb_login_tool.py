"""
Công cụ mở trình duyệt Chrome để người dùng đăng nhập Facebook 1 lần duy nhất.
Phiên đăng nhập được lưu vĩnh viễn tại server/fb_browser_profile/
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

# Đảm bảo in tiếng Việt và emoji không bị lỗi trên Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / ".javis_fb_profile"


def check_is_logged_in() -> bool:
    """Kiểm tra xem profile hiện tại đã có cookie đăng nhập Facebook chưa."""
    if not PROFILE_DIR.exists():
        return False
    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR.resolve()),
                channel="chrome",
                headless=True,
            )
            cookies = context.cookies("https://www.facebook.com")
            c_user = any(c.get("name") == "c_user" for c in cookies)
            context.close()
            return c_user
    except Exception as e:
        print(f"[check_is_logged_in error] {e}", file=sys.stderr)
        return False


def run_login_flow(timeout_seconds: int = 600) -> bool:
    """Mở cửa sổ Chrome trên màn hình để người dùng đăng nhập Facebook."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 60, flush=True)
    print("🌐 ĐANG MỞ TRÌNH DUYỆT CHROME ĐỂ ĐĂNG NHẬP FACEBOOK...", flush=True)
    print("👉 Anh hãy đăng nhập tài khoản Facebook của mình trên cửa sổ Chrome vừa hiện ra.", flush=True)
    print("👉 Hệ thống sẽ tự động phát hiện khi anh đăng nhập thành công và lưu lại.", flush=True)
    print("=" * 60, flush=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR.resolve()),
            channel="chrome",
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--start-maximized",
            ],
            viewport=None,
        )
        page = context.pages[0] if context.pages else context.new_page()
        try:
            page.goto("https://www.facebook.com", timeout=30000)
        except Exception as e:
            print(f"[fb_login_tool] Lỗi mở facebook.com: {e}", flush=True)

        start_time = time.time()
        logged_in = False

        while time.time() - start_time < timeout_seconds:
            try:
                cookies = context.cookies("https://www.facebook.com")
                has_c_user = any(c.get("name") == "c_user" for c in cookies)
                if has_c_user:
                    logged_in = True
                    break
            except Exception:
                # Cửa sổ có thể đã bị người dùng đóng
                break
            time.sleep(2)

        if logged_in:
            print("\n🎉 ĐĂNG NHẬP THÀNH CÔNG!", flush=True)
            print("✅ Phiên đăng nhập đã được lưu an toàn trong hệ thống.", flush=True)
            print("Cửa sổ trình duyệt sẽ đóng lại sau 3 giây...", flush=True)
            time.sleep(3)
            try:
                context.close()
            except Exception:
                pass
            return True
        else:
            print(f"\n⚠️ Đã hết thời gian chờ hoặc cửa sổ đã đóng. Vui lòng gửi /fb_login trên Telegram để thử lại.", flush=True)
            try:
                context.close()
            except Exception:
                pass
            return False


if __name__ == "__main__":
    success = run_login_flow()
    sys.exit(0 if success else 1)
