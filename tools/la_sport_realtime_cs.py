"""
=============================================================================
L&A SPORT 24/7 REAL-TIME CUSTOMER SERVICE DAEMON (PLAYWRIGHT)
=============================================================================
Giữ sẵn phiên trình duyệt (Meta Business Suite cho Fanpage L&A Sport và
Messenger cho tài khoản phụ seed1) để phát hiện và trả lời khách hàng gần như
tức thì (chu kỳ quét DOM 8-10 giây/lần).

Nguyên tắc tiết kiệm token:
- Khi không có tin nhắn / bình luận mới: chỉ đọc DOM bằng Python + Playwright
  (0 token, 0 gọi AI).
- Chỉ gọi AI (Antigravity CLI `agy` với model nhẹ Gemini 4 Carbon Low) khi có
  tin nhắn hoặc bình luận mới thực sự từ khách hàng.

Tự động nhường profile Chrome cho các lịch đăng bài / seeding định kỳ:
- main  : nhường 09:52-09:59, 19:52-19:59 hoặc khi có file data/fb_daemon_pause_main.flag
- seed1 : nhường 10:00-10:06, 14:13-14:45, 20:00-20:06 hoặc khi có file data/fb_daemon_pause_seed1.flag
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from playwright.sync_api import sync_playwright, Page, BrowserContext

TOOLS_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import fb_personal_publisher as fb_pub  # noqa: E402

DATA_DIR = ROOT_DIR / "data"
STATE_FILE = DATA_DIR / "la_sport_cs_state.json"
HEARTBEAT_FILE = DATA_DIR / "la_sport_cs_heartbeat.json"
LOG_FILE = DATA_DIR / "la_sport_cs.log"
ORDERS_LOG_FILE = DATA_DIR / "la_sport_orders_log.json"

LA_SPORT_PAGE_ID = "100063454729141"
LA_SPORT_PAGE_NAME = "L&A Sport"
LA_SPORT_HOTLINE = "0389586668"
GOOGLE_SHEET_URL = "https://docs.google.com/spreadsheets/d/17EOW0Ls5vW0l1MzEWMgpc1UfKKl-svvD-D0A4P6UUeQ/edit"
DEFAULT_TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
TELEGRAM_API_PORT = os.environ.get("JAVIS_PORT", "7788")

AGY_BIN = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\Admin\AppData\Local")) / "agy" / "bin" / "agy.EXE"
AGY_MODEL = "Gemini 4 Carbon (Low)"

# Bỏ qua tin nhắn/bình luận từ chính page hoặc nick seeding nội bộ (cho phép trả lời tin nhắn test của anh Linh)
SELF_NAMES = {"l&a sport", "nguyễn diệu linh", "meta business agent"}

PHONE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]*\d){8,10}")

YIELD_WINDOWS: Dict[str, List[Tuple[str, str]]] = {
    "main": [("10:28", "10:40"), ("14:58", "15:10"), ("19:58", "20:16")],
    "seed1": [("10:35", "10:42"), ("14:13", "14:50"), ("15:05", "15:12"), ("20:05", "20:12")],
}


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def log_msg(msg: str) -> None:
    line = f"[{_now_iso()}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def send_telegram_text(text: str, chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    from tg_notify import send_telegram_text as _tg_send

    ok = _tg_send(text, chat_id=chat_id)
    if not ok:
        log_msg("Telegram send error")
    return ok


def _should_yield(account_id: str) -> Optional[str]:
    flag = DATA_DIR / f"fb_daemon_pause_{account_id}.flag"
    if flag.exists():
        try:
            age_sec = time.time() - flag.stat().st_mtime
            if age_sec > 720:
                flag.unlink()
                log_msg(f"[{account_id.upper()}] Tự dọn pause_flag treo quá {int(age_sec)}s.")
            else:
                return "pause_flag"
        except Exception:
            return "pause_flag"
    now_hhmm = datetime.datetime.now().strftime("%H:%M")
    for start_t, end_t in YIELD_WINDOWS.get(account_id, []):
        if start_t <= now_hhmm <= end_t:
            return f"scheduled_window_{start_t}_{end_t}"
    return None


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:16]


def _extract_phones(text: str) -> List[str]:
    cleaned = (text or "").replace(LA_SPORT_HOTLINE, "")
    phones = [re.sub(r"[\s.\-]", "", m) for m in PHONE_RE.findall(cleaned)]
    return list(dict.fromkeys(p for p in phones if p != LA_SPORT_HOTLINE))


def _fallback_reply(customer_text: str, is_comment: bool = False) -> str:
    low = (customer_text or "").lower()
    if is_comment:
        return (
            "Dạ áo bên L&A Sport đang có giá lẻ 199k/bộ, đặt đội từ 10 bộ 185k/bộ "
            "và miễn phí in tên số ạ. B check tin nhắn hoặc nhắn Zalo 0389586668 shop tư vấn mẫu & size nhé ạ!"
        )
    if any(k in low for k in ["đội", "nhiều", "10 bộ", "team", "lớp"]):
        return (
            "Dạ đặt đội từ 10 bộ bên em giá chỉ 185k/bộ và miễn phí in tên số luôn ạ (in khoảng 3-5 ngày). "
            "Mình dự kiến đặt khoảng bao nhiêu bộ và ưng mẫu nào rồi để em tư vấn size nhé ạ?"
        )
    if any(k in low for k in ["ship", "địa chỉ", "sđt", "sdt", "giao", "chốt", "đặt"]):
        return (
            "Dạ bên em ship toàn quốc ạ (đơn ship xa anh/chị cho em xin mẫu áo, size, nội dung in, "
            "SĐT và địa chỉ để bên em lên đơn và trao đổi cọc trước khi in nhé ạ)."
        )
    return (
        "Dạ shop nghe ạ! Bộ bóng đá bên em giá lẻ 199k/bộ, đặt đội từ 10 bộ 185k/bộ, "
        "miễn phí in tên số ạ. Mình đang tham khảo mẫu nào và đặt lẻ hay đặt đội b nhỉ?"
    )


def generate_cs_reply(
    channel: str,
    customer_name: str,
    conversation_text: str,
    is_comment: bool = False,
) -> str:
    """
    Chỉ được gọi khi phát hiện tin nhắn hoặc bình luận mới từ khách.
    Sử dụng `agy.EXE -p` (gói Google cá nhân) để sinh câu trả lời chuẩn văn phong L&A Sport.
    """
    prompt = (
        "Bạn là nhân viên trực tin nhắn shop đồ bóng đá L&A Sport (Hà Nội, Hotline/Zalo 0389586668).\n"
        "QUY TẮC BẮT BUỘC:\n"
        "- Giá lẻ (dưới 10 bộ): 199.000đ/bộ (miễn phí in tên số).\n"
        "- Giá đặt đội (từ 10 bộ trở lên): 185.000đ/bộ (miễn phí in tên số).\n"
        "- Thời gian in tên số: 3-5 ngày. Bán online (Tây Hồ - Ba Đình) và ship toàn quốc.\n"
        "- Đơn ship xa / chốt đơn: hỏi đủ mẫu áo, size, số lượng, tên số in, SĐT, địa chỉ để báo shop lên đơn & chốt cọc.\n"
        "- Văn phong: ngắn gọn 1-3 câu tự nhiên như người thật nhắn tin, không dùng dấu gạch ngang dài, không emoji lòe loẹt.\n"
        "- Xưng 'em' hoặc 'shop', gọi khách 'bạn'/'b' hoặc 'anh/chị', cuối câu hay có 'ạ' hoặc 'nha b'.\n"
        f"- Kênh: {channel} ({'Bình luận bài viết' if is_comment else 'Tin nhắn trực tiếp'})\n"
        f"- Khách hàng: {customer_name}\n"
        f"- Nội dung khách nhắn gần nhất:\n{conversation_text[-900:]}\n\n"
        "Hãy viết DUY NHẤT nội dung tin nhắn trả lời khách (không giải thích thêm, không ngoặc kép):"
    )
    if AGY_BIN.exists():
        try:
            creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            proc = subprocess.run(
                [
                    str(AGY_BIN),
                    "-p",
                    prompt,
                    "--output-format",
                    "text",
                    "--model",
                    AGY_MODEL,
                    "--disable-slash-commands",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=35,
                creationflags=creationflags,
            )
            ans = (proc.stdout or "").strip()
            if proc.returncode == 0 and ans and len(ans) >= 8 and "error:" not in ans.lower()[:30]:
                # Làm sạch dấu ngoặc kép bao quanh nếu có
                if ans.startswith('"') and ans.endswith('"'):
                    ans = ans[1:-1].strip()
                return ans.replace("\u2014", "-")
        except Exception as exc:
            log_msg(f"AGY reply error ({channel}): {exc}")

    return _fallback_reply(conversation_text, is_comment=is_comment)


def _record_lead_and_notify(
    channel: str,
    customer_name: str,
    customer_text: str,
    reply_text: str,
    is_comment: bool = False,
) -> None:
    phones = _extract_phones(customer_text)
    lead = {
        "ts": _now_iso(),
        "channel": channel,
        "type": "comment" if is_comment else "message",
        "customer_name": customer_name,
        "customer_text": customer_text[:500],
        "reply_text": reply_text[:500],
        "phones": phones,
    }
    orders = _load_json(ORDERS_LOG_FILE, [])
    orders.append(lead)
    _save_json(ORDERS_LOG_FILE, orders[-300:])

    has_order_info = bool(phones) or any(
        k in customer_text.lower() for k in ["địa chỉ", "ship", "chốt", "đặt", "size", "10 bộ", "đội"]
    )
    tag = "🚨 KHÁCH HỎI ĐƠN / SHIP XA" if has_order_info else "💬 KHÁCH MỚI NHẮN TIN"
    tg_msg = (
        f"{tag} ({channel})\n"
        f"👤 Khách: {customer_name}\n"
        f"📩 Khách nhắn: {customer_text[:300]}\n"
        f"🤖 Em đã rep: {reply_text[:300]}"
    )
    if phones:
        tg_msg += f"\n📞 SĐT: {', '.join(phones)}"
    if has_order_info:
        tg_msg += f"\n📊 Bảng theo dõi đơn: {GOOGLE_SHEET_URL}"
    send_telegram_text(tg_msg)


def _dismiss_mbs_popups(page: Page) -> None:
    for lbl in ["Lúc khác", "Not now", "Not Now", "Đóng"]:
        try:
            btn = page.get_by_text(lbl, exact=True).first
            if btn.count() > 0 and btn.is_visible(timeout=500):
                btn.click(force=True)
                page.wait_for_timeout(400)
                break
        except Exception:
            continue


def _process_mbs_messenger(page: Page, state: Dict[str, Any], dry_run: bool = False) -> int:
    """Quét và trả lời tin nhắn chưa đọc trên Meta Business Suite của Fanpage L&A Sport."""
    handled = 0
    seen_map: Dict[str, str] = state.setdefault("mbs_msg_seen", {})

    # Đảm bảo đang ở tab Messenger / Chưa đọc
    try:
        unread_btn = page.locator('[role="button"]:has-text("Chưa đọc"), [role="tab"]:has-text("Chưa đọc")').first
        if unread_btn.count() > 0 and unread_btn.is_visible(timeout=800):
            aria_pressed = unread_btn.get_attribute("aria-pressed") or ""
            aria_sel = unread_btn.get_attribute("aria-selected") or ""
            if aria_pressed != "true" and aria_sel != "true":
                unread_btn.click()
                page.wait_for_timeout(1200)
    except Exception:
        pass

    has_empty = page.evaluate(
        """() => {
            const b = document.body.innerText || '';
            return b.includes('Không có cuộc trò chuyện chưa đọc nào') || b.includes('No unread conversations');
        }"""
    )
    if has_empty:
        return 0

    threads = page.evaluate(
        """() => {
            const out = [];
            const rows = document.querySelectorAll('div[role="grid"] div[role="row"], div[role="listbox"] div[role="option"]');
            for (let i = 0; i < rows.length; i++) {
                const txt = (rows[i].innerText || '').trim().replace(/\\s+/g, ' ');
                if (txt.length < 3 || txt.length > 320) continue;
                if (txt.includes('Meta Business Agent')) continue;
                if (/^(Tất cả tin nhắn|Messenger|Instagram|WhatsApp|Bình luận trên Facebook|Chưa đọc|Ưu tiên)$/i.test(txt)) continue;
                out.push({ idx: i, text: txt });
                if (out.length >= 10) break;
            }
            return out;
        }"""
    )
    if not threads:
        return 0

    for item in threads:
        raw_preview = item["text"]
        first_line = raw_preview.split(" ")[0:4]
        preview_low = raw_preview.lower()
        if any(s in preview_low for s in SELF_NAMES):
            # Nếu đoạn preview chứa tên chính shop hoặc seed1 thì vẫn kiểm tra kỹ hơn khi mở thread
            pass

        msg_sig = _hash_text(raw_preview)
        if seen_map.get(raw_preview[:40]) == msg_sig:
            continue

        # Click mở hội thoại
        try:
            row_loc = page.locator('div[role="grid"] div[role="row"], div[role="listbox"] div[role="option"]').nth(item["idx"])
            row_loc.click()
            page.wait_for_timeout(1500)
        except Exception:
            continue

        conv = page.evaluate(
            """() => {
                const header = document.querySelector('h2, h3, [data-testid*="thread_name"]');
                const name = header ? (header.innerText || '').trim() : '';
                const main = document.querySelector('div[role="main"]') || document.body;
                const lines = (main.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return { name, tail: lines.slice(-12).join('\\n') };
            }"""
        )
        cust_name = conv.get("name") or "Khách hàng"
        if cust_name.lower().strip() in SELF_NAMES:
            seen_map[raw_preview[:40]] = msg_sig
            continue

        tail_text = conv.get("tail") or raw_preview
        reply = generate_cs_reply("Fanpage L&A Sport", cust_name, tail_text, is_comment=False)

        if dry_run:
            log_msg(f"[DRY-RUN MBS MSG] {cust_name}: {reply}")
            seen_map[raw_preview[:40]] = msg_sig
            handled += 1
            continue

        sent = False
        for sel in [
            'div[role="textbox"][contenteditable="true"]',
            'textarea[placeholder*="Trả lời"]',
            'textarea[placeholder*="Reply"]',
            'div[aria-label*="Trả lời"][contenteditable="true"]',
            'div[aria-label*="Reply"][contenteditable="true"]',
        ]:
            try:
                box = page.locator(sel).last
                if box.count() > 0 and box.is_visible(timeout=1200):
                    box.click()
                    page.wait_for_timeout(250)
                    page.keyboard.insert_text(reply)
                    page.wait_for_timeout(300)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(1000)
                    sent = True
                    break
            except Exception:
                continue

        if sent:
            seen_map[raw_preview[:40]] = msg_sig
            handled += 1
            log_msg(f"[MBS MSG REPLIED] {cust_name} -> {reply}")
            _record_lead_and_notify("Fanpage L&A Sport", cust_name, tail_text, reply, is_comment=False)
        else:
            log_msg(f"[MBS MSG WARN] Khong tim thay o nhap tin nhan cho {cust_name}")

    # Giới hạn kích thước state
    if len(seen_map) > 300:
        keys = list(seen_map.keys())[-200:]
        state["mbs_msg_seen"] = {k: seen_map[k] for k in keys}
    return handled


def _process_mbs_comments(page: Page, state: Dict[str, Any], dry_run: bool = False) -> int:
    """Quét và trả lời bình luận mới trên tab Bình luận Facebook của Meta Business Suite."""
    handled = 0
    seen_cmt: Dict[str, str] = state.setdefault("mbs_cmt_seen", {})

    try:
        fb_tab = page.locator('text="Bình luận trên Facebook"').first
        if fb_tab.count() == 0 or not fb_tab.is_visible(timeout=1000):
            return 0
        fb_tab.click()
        page.wait_for_timeout(1800)
    except Exception:
        return 0

    comments = page.evaluate(
        """() => {
            const out = [];
            const rows = document.querySelectorAll('div[role="grid"] div[role="row"], div[role="listbox"] div[role="option"]');
            for (let i = 0; i < rows.length; i++) {
                const txt = (rows[i].innerText || '').trim().replace(/\\s+/g, ' ');
                if (txt.length < 4 || txt.length > 350) continue;
                if (/^(Tất cả tin nhắn|Messenger|Instagram|WhatsApp|Bình luận trên Facebook|Chưa đọc|Ưu tiên)$/i.test(txt)) continue;
                out.push({ idx: i, text: txt });
                if (out.length >= 10) break;
            }
            return out;
        }"""
    )
    if not comments:
        # Quay lại tab Tin nhắn
        try:
            page.locator('text="Messenger"').first.click()
        except Exception:
            pass
        return 0

    for item in comments:
        raw_txt = item["text"]
        low = raw_txt.lower()
        if any(s in low for s in SELF_NAMES):
            # Bỏ qua bình luận từ chính L&A Sport hoặc Nguyễn Diệu Linh (seed1)
            continue

        sig = _hash_text(raw_txt)
        key = raw_txt[:45]
        if seen_cmt.get(key) == sig:
            continue

        try:
            page.locator('div[role="grid"] div[role="row"], div[role="listbox"] div[role="option"]').nth(item["idx"]).click()
            page.wait_for_timeout(1200)
        except Exception:
            continue

        cust_name = raw_txt.split(" ")[0]
        reply = generate_cs_reply("Fanpage L&A Sport", cust_name, raw_txt, is_comment=True)

        if dry_run:
            log_msg(f"[DRY-RUN MBS CMT] {raw_txt[:60]} -> {reply}")
            seen_cmt[key] = sig
            handled += 1
            continue

        sent = False
        for sel in [
            'div[role="textbox"][contenteditable="true"]',
            'textarea[placeholder*="Viết bình luận"]',
            'textarea[placeholder*="Trả lời"]',
        ]:
            try:
                box = page.locator(sel).last
                if box.count() > 0 and box.is_visible(timeout=1000):
                    box.click()
                    page.wait_for_timeout(200)
                    page.keyboard.insert_text(reply)
                    page.wait_for_timeout(300)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(1000)
                    sent = True
                    break
            except Exception:
                continue

        if sent:
            seen_cmt[key] = sig
            handled += 1
            log_msg(f"[MBS CMT REPLIED] {raw_txt[:50]} -> {reply}")
            _record_lead_and_notify("Fanpage L&A Sport", cust_name, raw_txt, reply, is_comment=True)

    # Quay lại tab Messenger để vòng lặp 8s tiếp tục trực Messenger
    try:
        msg_tab = page.locator('text="Messenger"').first
        if msg_tab.count() > 0 and msg_tab.is_visible(timeout=800):
            msg_tab.click()
            page.wait_for_timeout(1000)
    except Exception:
        pass

    if len(seen_cmt) > 300:
        keys = list(seen_cmt.keys())[-200:]
        state["mbs_cmt_seen"] = {k: seen_cmt[k] for k in keys}
    return handled


def _open_mbs_inbox(ctx: BrowserContext) -> Optional[Page]:
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(f"https://www.facebook.com/profile.php?id={LA_SPORT_PAGE_ID}", timeout=45000, wait_until="domcontentloaded")
    page.wait_for_timeout(3500)

    if not fb_pub._has_fb_session(ctx):
        log_msg("[MAIN] Phiên Facebook main chưa đăng nhập.")
        return None

    switched = fb_pub._switch_to_page_profile(page, page_name=LA_SPORT_PAGE_NAME)
    if not switched and fb_pub._is_still_personal_on_page(page):
        log_msg("[MAIN] Không chuyển được sang tư cách Fanpage L&A Sport.")
        return None

    page.goto("https://www.facebook.com/messages/t/", timeout=45000, wait_until="domcontentloaded")
    page.wait_for_timeout(4500)
    _dismiss_mbs_popups(page)
    log_msg(f"[MAIN] Đã mở sẵn Meta Business Suite Inbox: {page.url}")
    return page


def _process_seed1_messenger(page: Page, state: Dict[str, Any], dry_run: bool = False) -> int:
    """Quét và trả lời tin nhắn chưa đọc trên Messenger cá nhân của seed1 (Nguyễn Diệu Linh)."""
    handled = 0
    seen_seed1: Dict[str, str] = state.setdefault("seed1_msg_seen", {})

    threads = page.evaluate(
        """() => {
            const out = [];
            const links = document.querySelectorAll(
                'div[role="navigation"] a[href*="/messages/t/"], ' +
                'div[role="navigation"] a[href*="/messages/e2ee/t/"], ' +
                'div[role="grid"] a[href*="/messages/t/"], ' +
                'div[role="grid"] a[href*="/messages/e2ee/t/"]'
            );
            for (let i = 0; i < links.length; i++) {
                const el = links[i];
                const href = el.getAttribute('href') || '';
                if (!href || href === '/messages/t/' || href === '/messages/new/') continue;
                const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                if (!txt || txt.length < 2) continue;
                // Dấu hiệu chưa đọc trên Messenger cá nhân: có dot/badge hoặc chữ "Tin nhắn mới"
                const html = el.innerHTML || '';
                const hasUnreadDot = html.includes('Tin nhắn chưa đọc') || html.includes('Unread') || txt.includes('Tin nhắn mới');
                if (hasUnreadDot) {
                    out.push({ href, text: txt });
                }
                if (out.length >= 8) break;
            }
            return out;
        }"""
    )
    if not threads:
        return 0

    for th in threads:
        sig = _hash_text(th["text"])
        key = th["href"] or th["text"][:40]
        if seen_seed1.get(key) == sig:
            continue

        try:
            if th["href"]:
                url = th["href"] if th["href"].startswith("http") else f"https://www.facebook.com{th['href']}"
                page.goto(url, timeout=30000, wait_until="domcontentloaded")
                page.wait_for_timeout(2000)
        except Exception:
            continue

        conv = page.evaluate(
            """() => {
                const main = document.querySelector('div[role="main"]') || document.body;
                const h = main.querySelector('h1, h2, a[role="link"] span[dir="auto"], span[dir="auto"]');
                const name = h ? (h.innerText || '').trim() : '';
                const lines = (main.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return { name, tail: lines.slice(-10).join('\\n') };
            }"""
        )
        raw_name = (conv.get("name") or "").strip()
        if not raw_name or raw_name.lower() in {"thông báo", "notifications", "đoạn chat", "chats", "soạn"}:
            raw_name = th["text"].split("Tin nhắn chưa đọc")[0].strip() or "Khách hàng"
        cust_name = raw_name
        if cust_name.lower().strip() in SELF_NAMES:
            seen_seed1[key] = sig
            continue

        tail_text = f"{th['text']}\n{conv.get('tail') or ''}".strip()
        reply = generate_cs_reply("Nick Nguyễn Diệu Linh (seed1)", cust_name, tail_text, is_comment=False)

        if dry_run:
            log_msg(f"[DRY-RUN SEED1] {cust_name}: {reply}")
            seen_seed1[key] = sig
            handled += 1
            continue

        sent = False
        try:
            box = page.locator('div[role="textbox"][contenteditable="true"]').last
            if box.count() > 0 and box.is_visible(timeout=1500):
                box.click()
                page.wait_for_timeout(250)
                page.keyboard.insert_text(reply)
                page.wait_for_timeout(300)
                page.keyboard.press("Enter")
                page.wait_for_timeout(1000)
                sent = True
        except Exception:
            pass

        if sent:
            seen_seed1[key] = sig
            handled += 1
            log_msg(f"[SEED1 REPLIED] {cust_name} -> {reply}")
            _record_lead_and_notify("Nick Nguyễn Diệu Linh (seed1)", cust_name, tail_text, reply, is_comment=False)

    if len(seen_seed1) > 300:
        keys = list(seen_seed1.keys())[-200:]
        state["seed1_msg_seen"] = {k: seen_seed1[k] for k in keys}
    return handled


def run_worker_main(stop_event: threading.Event, poll_sec: int = 8, dry_run: bool = False) -> None:
    """Luồng trực 24/7 Fanpage L&A Sport (tài khoản main)."""
    profile_dir = fb_pub.get_profile_path("main")
    cycle = 0
    while not stop_event.is_set():
        reason = _should_yield("main")
        if reason:
            log_msg(f"[MAIN] Tạm nhường profile Chrome ({reason})...")
            stop_event.wait(20)
            continue

        try:
            with sync_playwright() as p:
                ctx = fb_pub.get_browser_context(p, profile_dir, headless=True)
                try:
                    page = _open_mbs_inbox(ctx)
                    if not page:
                        stop_event.wait(30)
                        continue

                    while not stop_event.is_set():
                        if _should_yield("main"):
                            log_msg("[MAIN] Đóng trình duyệt để nhường lịch đăng bài...")
                            break

                        state = _load_json(STATE_FILE, {})
                        cnt = _process_mbs_messenger(page, state, dry_run=dry_run)
                        # Mỗi 3 vòng (~24 giây) quét thêm tab Bình luận trên Facebook
                        if cycle % 3 == 2:
                            cnt += _process_mbs_comments(page, state, dry_run=dry_run)
                        if cnt > 0:
                            _save_json(STATE_FILE, state)

                        _save_json(
                            HEARTBEAT_FILE,
                            {
                                "ts": _now_iso(),
                                "main_status": "watching",
                                "main_cycle": cycle,
                                "pid": os.getpid(),
                            },
                        )
                        cycle += 1
                        stop_event.wait(poll_sec)
                finally:
                    try:
                        ctx.close()
                    except Exception:
                        pass
        except Exception as exc:
            log_msg(f"[MAIN] Lỗi phiên trình duyệt (sẽ tự mở lại sau 15s): {exc}")
            stop_event.wait(15)


def run_worker_seed1(stop_event: threading.Event, poll_sec: int = 12, dry_run: bool = False) -> None:
    """Luồng trực 24/7 Messenger tài khoản phụ seed1 (Nguyễn Diệu Linh)."""
    profile_dir = fb_pub.get_profile_path("seed1")
    while not stop_event.is_set():
        reason = _should_yield("seed1")
        if reason:
            log_msg(f"[SEED1] Tạm nhường profile Chrome ({reason})...")
            stop_event.wait(25)
            continue

        try:
            with sync_playwright() as p:
                ctx = fb_pub.get_browser_context(p, profile_dir, headless=True)
                try:
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto("https://www.facebook.com/messages/t/", timeout=45000, wait_until="domcontentloaded")
                    page.wait_for_timeout(4000)

                    if not fb_pub._has_fb_session(ctx):
                        log_msg("[SEED1] Phiên Facebook seed1 chưa đăng nhập.")
                        stop_event.wait(60)
                        continue

                    log_msg(f"[SEED1] Đã mở sẵn Messenger seed1: {page.url}")
                    while not stop_event.is_set():
                        if _should_yield("seed1"):
                            log_msg("[SEED1] Đóng trình duyệt để nhường lịch seeding...")
                            break

                        state = _load_json(STATE_FILE, {})
                        cnt = _process_seed1_messenger(page, state, dry_run=dry_run)
                        if cnt > 0:
                            _save_json(STATE_FILE, state)
                        stop_event.wait(poll_sec)
                finally:
                    try:
                        ctx.close()
                    except Exception:
                        pass
        except Exception as exc:
            # Thường xảy ra nếu la_sport_group_daily.py đang giữ profile seed1 -> đợi 20s thử lại
            log_msg(f"[SEED1] Profile đang bận hoặc lỗi nhẹ (thử lại sau 20s): {exc}")
            stop_event.wait(20)


def main() -> None:
    parser = argparse.ArgumentParser(description="L&A Sport 24/7 Real-time CS Daemon")
    parser.add_argument("--daemon", action="store_true", help="Chạy vòng lặp 24/7")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ quét và sinh nháp, không gửi tin thật")
    parser.add_argument("--poll-main", type=int, default=8, help="Chu kỳ quét Fanpage (giây)")
    parser.add_argument("--poll-seed1", type=int, default=12, help="Chu kỳ quét seed1 (giây)")
    args = parser.parse_args()

    log_msg("=== KHỞI ĐỘNG L&A SPORT 24/7 REAL-TIME CS DAEMON ===")
    stop_event = threading.Event()

    t_main = threading.Thread(
        target=run_worker_main,
        args=(stop_event, args.poll_main, args.dry_run),
        daemon=True,
        name="cs-main",
    )
    t_seed1 = threading.Thread(
        target=run_worker_seed1,
        args=(stop_event, args.poll_seed1, args.dry_run),
        daemon=True,
        name="cs-seed1",
    )
    t_main.start()
    t_seed1.start()

    try:
        while not stop_event.is_set():
            time.sleep(2)
    except KeyboardInterrupt:
        log_msg("Đang dừng daemon theo yêu cầu...")
        stop_event.set()
        t_main.join(timeout=10)
        t_seed1.join(timeout=10)


if __name__ == "__main__":
    main()
