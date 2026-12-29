"""
Công cụ mở cửa sổ Chrome trên màn hình máy công ty để duyệt quyền pages_messaging cho Linh Florist.
Tự động bắt token mới khi người dùng bấm duyệt quyền và cập nhật vào fb_seeding_pages.json.
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
CONFIG_FILE = SERVER_DIR / "fb_seeding_pages.json"
PROFILE_DIR = Path.home() / ".javis_fb_profile"

PAGE_TARGET_ID = "947304588470503"
PAGE_TARGET_NAME = "Linh Florist"


def notify_telegram(message: str) -> None:
    try:
        url = "http://127.0.0.1:7777/chat/message"
        data = {
            "text": message,
            "chat_id": OWNER_TELEGRAM_ID,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def check_and_save_token(user_token: str) -> bool:
    """Kiểm tra token và cập nhật cấu hình cho Linh Florist nếu đủ quyền messaging."""
    try:
        url = f"https://graph.facebook.com/v21.0/me/accounts?limit=100&access_token={user_token}"
        req = urllib.request.urlopen(url, timeout=10)
        res = json.loads(req.read().decode("utf-8"))
        pages = res.get("data", [])
        
        linh_page = None
        for p in pages:
            if p.get("id") == PAGE_TARGET_ID or "linh florist" in p.get("name", "").lower():
                linh_page = p
                break
                
        if not linh_page:
            print("Chưa tìm thấy page Linh Florist trong danh sách accounts.")
            return False

        page_token = linh_page.get("access_token")
        if not page_token:
            print("Linh Florist không có access_token.")
            return False

        # Kiểm tra thử quyền đọc hội thoại
        test_url = f"https://graph.facebook.com/v21.0/{PAGE_TARGET_ID}/conversations?limit=1&access_token={page_token}"
        try:
            test_req = urllib.request.urlopen(test_url, timeout=10)
            test_res = json.loads(test_req.read().decode("utf-8"))
            print(f"Xác thực thành công! Quyền messaging hợp lệ (trả về {len(test_res.get('data', []))} hội thoại).")
        except Exception as e:
            print(f"Chưa có quyền pages_messaging trên token: {e}")
            return False

        # Cập nhật vào fb_seeding_pages.json
        if not CONFIG_FILE.exists():
            cfg = {"pages": []}
        else:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))

        found = False
        for p in cfg.get("pages", []):
            if p.get("id") == PAGE_TARGET_ID or "linh florist" in p.get("name", "").lower():
                p["id"] = PAGE_TARGET_ID
                p["name"] = PAGE_TARGET_NAME
                p["token"] = page_token
                p["persona"] = "Tiệm hoa / Tư vấn viên hoa sáp & hoa lụa"
                p["tone"] = "Lễ phép, nhiệt tình, gần gũi, chuẩn người thật"
                p["enabled"] = True
                found = True
                break

        if not found:
            cfg["pages"].append({
                "id": PAGE_TARGET_ID,
                "name": PAGE_TARGET_NAME,
                "token": page_token,
                "persona": "Tiệm hoa / Tư vấn viên hoa sáp & hoa lụa",
                "tone": "Lễ phép, nhiệt tình, gần gũi, chuẩn người thật",
                "enabled": True,
            })

        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        print("ĐÃ CẬP NHẬT THÀNH CÔNG LINH FLORIST VÀO fb_seeding_pages.json!")
        return True
    except Exception as e:
        print(f"Lỗi kiểm tra token: {e}")
        return False


def main():
    print("=" * 60)
    print("🌐 ĐANG MỞ TRÌNH DUYỆT CHROME GRAPH API EXPLORER TRÊN MÁY CÔNG TY...")
    print("=" * 60)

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
        page.goto("https://developers.facebook.com/tools/explorer/", timeout=60000)
        page.wait_for_timeout(3000)

        # Lấy token ban đầu
        initial_token = ""
        for inp in page.query_selector_all("input"):
            val = inp.get_attribute("value") or ""
            if val.startswith("EAA"):
                initial_token = val
                break

        print(f"Token ban đầu nhận diện: {initial_token[:20]}...")
        print("Đang chờ người dùng bấm duyệt quyền trên màn hình máy tính...")

        start_time = time.time()
        timeout_seconds = 1800  # 30 phút chờ thao tác

        while time.time() - start_time < timeout_seconds:
            time.sleep(3)
            # Kiểm tra xem trình duyệt còn mở không
            try:
                if page.is_closed() or not context.pages:
                    print("Trình duyệt đã được đóng.")
                    break
            except Exception:
                break

            current_token = ""
            try:
                for inp in page.query_selector_all("input"):
                    val = inp.get_attribute("value") or ""
                    if val.startswith("EAA"):
                        current_token = val
                        break
            except Exception:
                continue

            if current_token and current_token != initial_token:
                print(f"Phát hiện token mới: {current_token[:20]}... Đang kiểm tra quyền...")
                if check_and_save_token(current_token):
                    print("Kích hoạt bot Messenger 24/7 thành công cho Linh Florist!")
                    notify_telegram(
                        "🎉 **Kích hoạt thành công Fanpage Linh Florist 24/7!**\n"
                        "Hệ thống đã nhận diện Token đầy đủ quyền `pages_messaging`. "
                        "Tiến trình túc trực đã bắt đầu đọc và tự động trả lời tin nhắn khách hàng."
                    )
                    time.sleep(3)
                    context.close()
                    return

        print("Hết thời gian chờ hoặc người dùng đã đóng trình duyệt.")
        context.close()


if __name__ == "__main__":
    main()
