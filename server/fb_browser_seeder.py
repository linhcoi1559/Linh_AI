"""
Module Seeding Fanpage Vệ Tinh qua Trình Duyệt Tự Động (Browser Automation).
- Dùng Google Chrome thật với hồ sơ lưu tại C:/Users/DELL/.javis_fb_profile
- Tự động mở bài viết Facebook, chuyển vai sang các Fanpage vệ tinh do người dùng quản trị.
- Thả cảm xúc (Tim / Like) và Đăng bình luận theo kịch bản vai diễn tự nhiên.
- 100% không bị chặn bởi Meta Graph API vì đây là thao tác người dùng thật trên trình duyệt.
"""
from __future__ import annotations

import asyncio
import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from playwright.async_api import async_playwright, BrowserContext, Page

# Đường dẫn ASCII chuẩn để tránh lỗi mã hóa dấu tiếng Việt trên Windows
PROFILE_DIR = Path.home() / ".javis_fb_profile"
CONFIG_FILE = Path(__file__).parent / "fb_seeding_pages.json"


def resolve_facebook_url(url: str) -> str:
    """Giải mã link chia sẻ / rút gọn (share/p, fb.watch, bit.ly) thành URL canonical."""
    url = str(url or "").strip()
    if not url:
        return url
    if any(k in url for k in ["/share/", "fb.watch", "bit.ly", "t.co"]):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "curl/7.88.1"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                resolved = resp.geturl()
                if resolved:
                    return resolved
        except Exception as e:
            print(f"[fb_browser_seeder resolve_url] {e}", file=sys.stderr)
    return url


def check_is_logged_in() -> bool:
    """Kiểm tra xem profile browser đã đăng nhập Facebook chưa."""
    cookie_db = PROFILE_DIR / "Default" / "Network" / "Cookies"
    if not cookie_db.exists():
        return False
    try:
        import sqlite3, shutil, tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
            tmp_path = Path(tmp.name)
        shutil.copy2(cookie_db, tmp_path)
        conn = sqlite3.connect(tmp_path)
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM cookies WHERE name = 'c_user' LIMIT 1")
        row = cur.fetchone()
        conn.close()
        tmp_path.unlink(missing_ok=True)
        return bool(row)
    except Exception:
        return False


def load_pages_config() -> List[Dict[str, Any]]:
    """Tải danh sách các Page vệ tinh cần điều phối."""
    if not CONFIG_FILE.exists():
        return []
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        pages = data.get("pages", [])
        return [p for p in pages if p.get("enabled", True)]
    except Exception as e:
        print(f"[fb_browser_seeder load_pages_config] {e}", file=sys.stderr)
        return []


def generate_fallback_comments(page_role: str, post_text: str = "") -> str:
    """Sinh comment thông minh theo vai trò của Page vệ tinh."""
    role = page_role.lower()
    if "agency" in role or "chuyên gia" in role or "lãnh đạo" in role:
        options = [
            "Chiến lược triển khai rất thực tế và đúng trọng tâm! Bên mình khi tối ưu cho các dự án cũng ưu tiên giải pháp cốt lõi như thế này để đảm bảo tỷ lệ chuyển đổi bền vững.",
            "Góc nhìn quản trị rất chuẩn xác. Việc tự động hóa quy trình giúp tối ưu rất nhiều chi phí vận hành cho doanh nghiệp.",
            "Bài chia sẻ rất giá trị! Rất đồng tình với quan điểm tối ưu hệ thống ngay từ những bước đầu tiên.",
        ]
    elif "cộng đồng" in role or "khởi nghiệp" in role or "trẻ" in role:
        options = [
            "Kiến thức thực chiến quá hữu ích cho các anh em làm kinh doanh tự do! Cho mình hỏi thêm là phần tối ưu chi phí này áp dụng cho mô hình nhỏ có nhanh thấy hiệu quả không ạ?",
            "Rất truyền cảm hứng cho cộng đồng khởi nghiệp! Cảm ơn anh đã chia sẻ những đúc kết thực tế như thế này.",
            "Tuyệt vời quá! Đọc xong thấy mở mang thêm nhiều cách làm mới cho dự án sắp tới của bên mình.",
        ]
    else:
        options = [
            "Bài viết phân tích rất hay và chi tiết, cảm ơn bạn đã chia sẻ!",
            "Rất hữu ích! Đang cần tìm hiểu thêm về hướng đi này.",
            "Thông tin rất giá trị cho anh em trong ngành tham khảo.",
        ]
    return random.choice(options)


async def find_comment_textbox(page: Page):
    """Tìm ô nhập bình luận trên trang hoặc trong popup dialog."""
    cmt = await page.query_selector('div[role="textbox"]')
    if not cmt:
        dialogs = await page.query_selector_all('div[role="dialog"]')
        if dialogs:
            cmt = await dialogs[-1].query_selector('div[role="textbox"]')
    return cmt


async def switch_page_identity(page: Page, target_page_name: str) -> bool:
    """
    Chuyển đổi danh tính tương tác trên bài viết sang Fanpage mục tiêu.
    Cơ chế chuẩn:
    1. Bắt tọa độ icon Avatar cạnh ô comment: (rect.x - 25, rect.y + rect.height/2).
    2. Click avatar để Facebook mở modal popup 'Trang & trang cá nhân của bạn'.
    3. Tìm và click đúng Fanpage mục tiêu bên trong modal dialog switcher.
    """
    try:
        cmt = await find_comment_textbox(page)
        if not cmt:
            # Cuộn trang nhẹ để kích hoạt ô comment
            await page.evaluate("window.scrollBy(0, 300)")
            await page.wait_for_timeout(1000)
            cmt = await find_comment_textbox(page)

        if not cmt:
            print(f"[switch_page_identity] Không tìm thấy ô comment để xác định avatar switcher", file=sys.stderr)
            return False

        rect = await cmt.bounding_box()
        if not rect:
            return False

        avatar_x = rect["x"] - 25
        avatar_y = rect["y"] + rect["height"] / 2

        # Click icon avatar để mở menu đổi vai
        await page.mouse.click(avatar_x, avatar_y)
        await page.wait_for_timeout(2000)

        # Lấy modal popup danh sách Trang & trang cá nhân
        dialogs = await page.query_selector_all('div[role="dialog"]')
        if not dialogs:
            print("[switch_page_identity] Không xuất hiện dialog danh sách Page", file=sys.stderr)
            return False

        switcher_dialog = dialogs[-1]
        target_el = await switcher_dialog.query_selector(f'text="{target_page_name}"')
        if not target_el:
            # Tìm kiếm linh hoạt theo text bên trong switcher dialog
            elements = await switcher_dialog.query_selector_all('div[role="radio"], div[role="button"], span')
            for el in elements:
                txt = (await el.inner_text()).strip()
                if target_page_name.lower() in txt.lower():
                    target_el = el
                    break

        if target_el:
            await target_el.click(force=True)
            await page.wait_for_timeout(3000)
            return True
        else:
            print(f"[switch_page_identity] Không tìm thấy '{target_page_name}' trong switcher dialog", file=sys.stderr)
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(1000)
            return False
    except Exception as e:
        print(f"[switch_page_identity] Lỗi khi đổi vai {target_page_name}: {e}", file=sys.stderr)
        return False


async def react_to_post(page: Page, reaction_type: str = "LOVE") -> bool:
    """Thả cảm xúc Tim (Love) hoặc Like vào bài viết."""
    try:
        dialogs = await page.query_selector_all('div[role="dialog"]')
        container = dialogs[-1] if dialogs else page

        like_btn = None
        for sel in [
            'div[aria-label="Thích"]',
            'div[aria-label="Like"]',
            'div[aria-label="Bày tỏ cảm xúc thích"]',
            'div[aria-label*="Thích"]',
        ]:
            btn = await container.query_selector(sel)
            if btn and await btn.is_visible():
                like_btn = btn
                break

        if not like_btn:
            # Fallback tìm role=button
            buttons = await container.query_selector_all('div[role="button"]')
            for b in buttons:
                txt = (await b.inner_text()).strip()
                if txt in ("Thích", "Like"):
                    like_btn = b
                    break

        if not like_btn:
            return False

        if reaction_type.upper() == "LOVE":
            try:
                await like_btn.hover()
                await page.wait_for_timeout(1000)
                love_btn = await page.query_selector('div[aria-label="Yêu thích"], div[aria-label="Love"]')
                if love_btn and await love_btn.is_visible():
                    await love_btn.click(force=True)
                    await page.wait_for_timeout(1000)
                    return True
            except Exception:
                pass

        await like_btn.click(force=True)
        await page.wait_for_timeout(1000)
        return True
    except Exception as e:
        print(f"[react_to_post] {e}", file=sys.stderr)
        return False


async def post_comment(page: Page, comment_text: str) -> bool:
    """Gõ và gửi bình luận vào bài viết."""
    try:
        cmt = await find_comment_textbox(page)
        if not cmt:
            await page.evaluate("window.scrollBy(0, 300)")
            await page.wait_for_timeout(1000)
            cmt = await find_comment_textbox(page)

        if not cmt:
            return False

        await cmt.click(force=True)
        await page.wait_for_timeout(500)

        # Gõ bình luận mô phỏng tốc độ gõ người thật
        await page.keyboard.type(comment_text, delay=random.randint(15, 30))
        await page.wait_for_timeout(1000)

        # Gửi bình luận
        await page.keyboard.press("Enter")
        await page.wait_for_timeout(3500)
        return True
    except Exception as e:
        print(f"[post_comment] {e}", file=sys.stderr)
        return False


async def run_browser_seeding(
    post_url: str,
    custom_comments: Optional[List[str]] = None,
    delay_seconds: int = 8,
    progress_callback: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    """
    Quy trình điều phối Seeding tự động qua Trình duyệt:
    1. Chuẩn hóa link bài viết sang link canonical.
    2. Mở Chrome với hồ sơ đăng nhập Facebook thật.
    3. Lần lượt đổi vai sang các Fanpage vệ tinh và thả Tim/Like + Bình luận.
    4. Giãn cách thời gian tự nhiên.
    5. Đóng trình duyệt và trả về báo cáo chi tiết.
    """
    pages = load_pages_config()
    if not pages:
        return {
            "ok": False,
            "error": "Chưa có Fanpage vệ tinh nào trong cấu hình. Kiểm tra file server/fb_seeding_pages.json",
        }

    resolved_url = resolve_facebook_url(post_url)

    if progress_callback:
        await progress_callback(f"🌐 Đang khởi động trình duyệt tự động để tương tác {len(pages)} Fanpage…")

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    results = []

    async with async_playwright() as p:
        try:
            # Khởi động Chrome thật với profile đã đăng nhập sẵn
            context = await p.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR.resolve()),
                channel="chrome",
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                ],
            )

            page = context.pages[0] if context.pages else await context.new_page()

            # Mở bài viết
            if progress_callback:
                await progress_callback(f"📄 Đang tải bài viết: {resolved_url}…")

            await page.goto(resolved_url, timeout=40000, wait_until="domcontentloaded")
            await page.wait_for_timeout(4000)

            # Cuộn nhẹ để các phần tử tương tác xuất hiện
            await page.evaluate("window.scrollBy(0, 300)")
            await page.wait_for_timeout(1500)

            for idx, p_cfg in enumerate(pages):
                p_name = p_cfg.get("name") or f"Page #{idx+1}"
                p_role = p_cfg.get("persona") or "Thành viên"

                if custom_comments and idx < len(custom_comments) and custom_comments[idx]:
                    comment_text = custom_comments[idx]
                else:
                    comment_text = generate_fallback_comments(p_role)

                reaction = "LOVE" if idx == 0 else "LIKE"

                if progress_callback:
                    await progress_callback(f"⏳ [{p_name}] Đang đổi vai trò và thực hiện tương tác…")

                # 1. Đổi vai trò tương tác sang Fanpage vệ tinh
                switch_ok = await switch_page_identity(page, p_name)
                if not switch_ok:
                    status_item = {
                        "page_name": p_name,
                        "reaction": "failed",
                        "comment_text": comment_text,
                        "ok": False,
                        "error": f"Không thể chuyển vai sang Fanpage '{p_name}'. Bỏ qua để tuyệt đối không comment bằng nick cá nhân.",
                    }
                    results.append(status_item)
                    if progress_callback:
                        await progress_callback(f"⚠ [{p_name}] Không chuyển được vai, đã hủy tương tác để bảo vệ nick cá nhân.")
                    continue

                # 2. Thả cảm xúc
                react_ok = await react_to_post(page, reaction)

                # 3. Đăng bình luận
                cmt_ok = await post_comment(page, comment_text)

                status_item = {
                    "page_name": p_name,
                    "reaction": reaction if react_ok else "failed",
                    "comment_text": comment_text,
                    "ok": cmt_ok,
                    "error": "" if cmt_ok else "Không tìm thấy khung bình luận hoặc lỗi gửi",
                }
                results.append(status_item)

                if progress_callback:
                    if cmt_ok:
                        await progress_callback(f"✓ [{p_name}] Đã tương tác: {reaction} + bình luận.")
                    else:
                        await progress_callback(f"⚠ [{p_name}] Chưa đăng được bình luận.")

                # Giãn cách tự nhiên giữa các Page
                if idx < len(pages) - 1 and delay_seconds > 0:
                    if progress_callback:
                        await progress_callback(f"⏳ Giãn cách {delay_seconds}s trước khi Page tiếp theo tương tác…")
                    await asyncio.sleep(delay_seconds)

            await context.close()

        except Exception as e:
            return {"ok": False, "error": f"Lỗi trong quá trình duyệt web: {str(e)}"}

    success_count = sum(1 for r in results if r["ok"])
    err_msg = ""
    if success_count == 0:
        err_msg = "; ".join(r.get("error", "Lỗi gửi bình luận") for r in results) or "Không thể tương tác bình luận trên trình duyệt"

    return {
        "ok": success_count > 0,
        "total_pages": len(pages),
        "success_count": success_count,
        "details": results,
        "error": err_msg,
    }
