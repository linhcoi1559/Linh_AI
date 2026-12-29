"""
=============================================================================
FACEBOOK L&A SPORT OPERATIONS (PLAYWRIGHT)
=============================================================================
Công cụ mở rộng cho vận hành Fanpage L&A Sport qua trình duyệt Chrome Playwright:
1. search-targets : Tìm và kiểm tra các Fanpage / Nhóm bóng đá & áo bóng đá thực tế trên Facebook.
2. scan-orders    : Quét hộp thư Messenger & bình luận bài viết trên Fanpage L&A Sport để lọc khách hỏi mua / chốt đơn.
3. seed           : Bình luận seeding an toàn có giới hạn tần suất, chống trùng bài viết và khóa bảo vệ tài khoản.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from playwright.sync_api import sync_playwright, Page

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import fb_personal_publisher as fb_pub  # noqa: E402

ROOT_DIR = TOOLS_DIR.parent
DATA_DIR = ROOT_DIR / "data"
LOGS_DIR = DATA_DIR / "fb_personal_logs"
TARGETS_FILE = DATA_DIR / "la_sport_seeding_targets.json"
SEED_HISTORY_FILE = DATA_DIR / "la_sport_seeding_history.json"
GROUP_HISTORY_FILE = DATA_DIR / "la_sport_group_history.json"
ORDERS_STATE_FILE = DATA_DIR / "la_sport_orders_state.json"

LA_SPORT_PAGE_ID = "100063454729141"
LA_SPORT_PAGE_URL = f"https://www.facebook.com/profile.php?id={LA_SPORT_PAGE_ID}"
LA_SPORT_HOTLINE = "0389586668"
DEFAULT_TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
TELEGRAM_API_PORT = os.environ.get("JAVIS_PORT", "7788")

ORDER_KEYWORDS = [
    "giá", "bao nhiêu", "bn", "size", "đặt", "mua", "chốt", "ship",
    "địa chỉ", "sđt", "sdt", "zalo", "in áo", "in tên", "theo đội",
    "lấy bộ", "còn hàng", "tư vấn", "inbox", "ib", "check ib",
]
PHONE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]*\d){8,10}")


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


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
    """Gửi thông báo văn bản về Telegram."""
    from tg_notify import send_telegram_text as _tg_send

    return _tg_send(text, chat_id=chat_id)


def _ensure_logged_in(context, page: Page, account_id: str) -> bool:
    sess = fb_pub._has_fb_session(context)
    cur = (page.url or "").lower()
    if not sess or "login" in cur or "checkpoint" in cur:
        return False
    return True


def _extract_order_signals(text: str) -> Dict[str, Any]:
    # Loai bo hotline cua chinh shop L&A Sport de tranh tu nhan nham la SDT khach hang
    cleaned = (text or "").replace(LA_SPORT_HOTLINE, "")
    low = cleaned.lower()
    phones = [re.sub(r"[\s.\-]", "", m) for m in PHONE_RE.findall(cleaned)]
    phones = [p for p in phones if p != LA_SPORT_HOTLINE]
    matched_kw = [kw for kw in ORDER_KEYWORDS if kw in low]
    is_lead = bool(phones) or len(matched_kw) >= 1
    return {
        "is_lead": is_lead,
        "phones": list(dict.fromkeys(phones)),
        "keywords": matched_kw,
    }


def search_targets(
    account_id: str = "main",
    queries: Optional[List[str]] = None,
    limit_per_query: int = 8,
    headless: bool = True,
) -> Dict[str, Any]:
    """Tìm các Page và Group thật trên Facebook theo từ khóa bóng đá / áo bóng đá."""
    if not queries:
        queries = [
            "áo bóng đá",
            "quần áo bóng đá Hà Nội",
            "bóng đá phủi Hà Nội",
            "cộng đồng bóng đá",
        ]

    profile_dir = fb_pub.get_profile_path(account_id)
    found_pages: Dict[str, Dict[str, Any]] = {}
    found_groups: Dict[str, Dict[str, Any]] = {}

    with sync_playwright() as p:
        ctx = fb_pub.get_browser_context(p, profile_dir, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto("https://www.facebook.com/", timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            if not _ensure_logged_in(ctx, page, account_id):
                return {"ok": False, "error": f"Phiên Facebook [{account_id}] chưa đăng nhập hoặc bị checkpoint."}

            for q in queries:
                q_enc = urllib.parse.quote(q)
                # 1. Tìm Fanpage
                page.goto(f"https://www.facebook.com/search/pages?q={q_enc}", timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(3500)
                page.mouse.wheel(0, 1000)
                page.wait_for_timeout(1500)
                raw_pages = page.evaluate(
                    """(maxItems) => {
                        const out = [];
                        const seen = new Set();
                        const articles = document.querySelectorAll('div[role="article"]');
                        for (const el of articles) {
                            const links = el.querySelectorAll('a[href*="facebook.com"]');
                            let best = null;
                            for (const a of links) {
                                const t = (a.innerText || '').trim();
                                const href = (a.href || '').split('?')[0];
                                if (href && !href.includes('/search/') && !href.includes('/hashtag/') && !href.endsWith('/profile.php')) {
                                    if (!best || t.length > best.name.length) {
                                        best = { name: t, url: href };
                                    }
                                }
                            }
                            if (!best || seen.has(best.url)) continue;
                            seen.add(best.url);
                            const snippet = (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 220);
                            const finalName = best.name || snippet.split('·')[0].trim().slice(0, 80);
                            out.push({ name: finalName, url: best.url, snippet });
                            if (out.length >= maxItems) break;
                        }
                        return out;
                    }""",
                    limit_per_query,
                )
                for item in raw_pages or []:
                    u = item["url"]
                    if u not in found_pages:
                        found_pages[u] = {
                            "type": "page",
                            "name": item["name"],
                            "url": u,
                            "query": q,
                            "snippet": item["snippet"],
                            "approved": False,
                        }

                # 2. Tìm Nhóm (Groups)
                page.goto(f"https://www.facebook.com/search/groups?q={q_enc}", timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(3500)
                page.mouse.wheel(0, 1000)
                page.wait_for_timeout(1500)
                raw_groups = page.evaluate(
                    """(maxItems) => {
                        const out = [];
                        const seen = new Set();
                        const links = document.querySelectorAll('a[href*="/groups/"]');
                        for (const a of links) {
                            const href = (a.href || '').split('?')[0];
                            const name = (a.innerText || '').trim();
                            if (!href.includes('/groups/') || name.length < 4 || seen.has(href)) continue;
                            if (/^(Nhóm|Groups|Tham gia|Join)$/i.test(name)) continue;
                            seen.add(href);
                            const box = a.closest('div[role="article"]') || a.parentElement?.parentElement?.parentElement;
                            const snippet = box ? (box.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 220) : name;
                            out.push({ name, url: href, snippet });
                            if (out.length >= maxItems) break;
                        }
                        return out;
                    }""",
                    limit_per_query,
                )
                for item in raw_groups or []:
                    u = item["url"]
                    if u not in found_groups:
                        found_groups[u] = {
                            "type": "group",
                            "name": item["name"],
                            "url": u,
                            "query": q,
                            "snippet": item["snippet"],
                            "approved": False,
                        }
        finally:
            ctx.close()

    payload = {
        "updated_at": _now_iso(),
        "pages": list(found_pages.values()),
        "groups": list(found_groups.values()),
    }
    _save_json(TARGETS_FILE, payload)
    return {
        "ok": True,
        "pages_count": len(payload["pages"]),
        "groups_count": len(payload["groups"]),
        "targets_file": str(TARGETS_FILE),
        "pages": payload["pages"],
        "groups": payload["groups"],
    }


def scan_orders(
    account_id: str = "main",
    page_id: str = LA_SPORT_PAGE_ID,
    notify: bool = False,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    headless: bool = True,
) -> Dict[str, Any]:
    """
    Chuyển sang tư cách Fanpage L&A Sport, mở Meta Business Suite Inbox (/messages/t/)
    để quét cả Messenger và Bình luận trên Facebook nhằm phát hiện khách hỏi mua / chốt đơn.
    """
    profile_dir = fb_pub.get_profile_path(account_id)
    accounts_data = fb_pub.load_accounts()
    personal_name = accounts_data.get("accounts", {}).get(account_id, {}).get("display_name", "")
    state = _load_json(ORDERS_STATE_FILE, {"seen_ids": []})
    seen_ids = set(state.get("seen_ids", []))

    inbox_items: List[Dict[str, Any]] = []
    comment_items: List[Dict[str, Any]] = []
    new_leads: List[Dict[str, Any]] = []
    inbox_source_url = ""
    switched = False

    def _scrape_mbs_list(page_obj: Page, source_label: str) -> List[Dict[str, Any]]:
        has_empty_unread = page_obj.evaluate(
            """() => {
                const body = document.body.innerText || '';
                return body.includes('Không có cuộc trò chuyện chưa đọc nào') || body.includes('No unread conversations');
            }"""
        )
        if source_label == "messenger_inbox" and has_empty_unread:
            return []

        raw_threads = page_obj.evaluate(
            """() => {
                const out = [];
                const seen = new Set();
                const candidates = document.querySelectorAll(
                    'div[role="grid"] div[role="row"], div[role="listbox"] div[role="option"], [data-testid*="thread"]'
                );
                for (const r of candidates) {
                    const t = (r.innerText || '').trim().replace(/\\s+/g, ' ');
                    if (t.length < 4 || t.length > 350) continue;
                    if (t.includes('Meta Business Agent')) continue;
                    if (/^(Tất cả tin nhắn|Messenger|Instagram|WhatsApp|Bình luận trên Facebook|Chưa đọc|Ưu tiên)$/i.test(t)) continue;
                    if (seen.has(t)) continue;
                    seen.add(t);
                    out.push(t);
                    if (out.length >= 25) break;
                }
                return out;
            }"""
        )
        items = []
        for txt in raw_threads or []:
            sig = _extract_order_signals(txt)
            digest = hashlib.sha256(txt.encode("utf-8", errors="ignore")).hexdigest()[:16]
            item_id = f"{source_label}:{digest}"
            items.append({
                "id": item_id,
                "source": source_label,
                "raw": txt,
                "is_lead": sig["is_lead"],
                "phones": sig["phones"],
                "keywords": sig["keywords"],
                "is_new": item_id not in seen_ids,
            })
        return items

    with sync_playwright() as p:
        ctx = fb_pub.get_browser_context(p, profile_dir, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page_url = f"https://www.facebook.com/profile.php?id={page_id}"
            page.goto(page_url, timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)

            if not _ensure_logged_in(ctx, page, account_id):
                return {"ok": False, "error": f"Phiên Facebook [{account_id}] chưa đăng nhập hoặc hết hạn."}

            switched = fb_pub._switch_to_page_profile(page, page_name="L&A Sport")
            if not switched and fb_pub._is_still_personal_on_page(page):
                return {"ok": False, "error": "Không chuyển được sang tư cách Fanpage L&A Sport."}

            # Mở /messages/t/ dưới tư cách Page -> Facebook tự chuyển vào Meta Business Suite Inbox
            page.goto("https://www.facebook.com/messages/t/", timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(5500)
            inbox_source_url = page.url

            # Đóng popup gợi ý kết nối Instagram nếu có
            for dismiss_lbl in ["Lúc khác", "Not now", "Not Now", "Đóng"]:
                try:
                    btn = page.get_by_text(dismiss_lbl, exact=True).first
                    if btn.count() > 0 and btn.is_visible(timeout=800):
                        btn.click(force=True)
                        page.wait_for_timeout(800)
                        break
                except Exception:
                    continue

            # 1. Quét tab Messenger / Tất cả tin nhắn (ưu tiên lọc Chưa đọc nếu bấm được)
            try:
                unread_btn = page.locator('[role="button"]:has-text("Chưa đọc"), [role="tab"]:has-text("Chưa đọc")').first
                if unread_btn.count() > 0 and unread_btn.is_visible(timeout=1500):
                    unread_btn.click()
                    page.wait_for_timeout(2000)
            except Exception:
                pass

            inbox_items = _scrape_mbs_list(page, "messenger_inbox")

            # 2. Chuyển sang tab Bình luận trên Facebook trong Meta Business Suite
            try:
                fb_cmt_tab = page.locator('text="Bình luận trên Facebook"').first
                if fb_cmt_tab.count() > 0 and fb_cmt_tab.is_visible(timeout=2000):
                    fb_cmt_tab.click()
                    page.wait_for_timeout(2500)
                    comment_items = _scrape_mbs_list(page, "fb_comments_inbox")
            except Exception:
                pass

            for rec in inbox_items + comment_items:
                if rec["is_lead"] and rec["is_new"]:
                    new_leads.append(rec)
                    seen_ids.add(rec["id"])

            # Chuyển lại về trang cá nhân để giữ phiên sạch
            page.goto("https://www.facebook.com/", timeout=30000, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            switch_back_name = personal_name if personal_name and personal_name != "Thông báo" else "Nguyễn Văn Linh"
            fb_pub._switch_back_to_personal(page, switch_back_name)

        finally:
            ctx.close()

    state["seen_ids"] = list(seen_ids)[-500:]
    state["last_scan_at"] = _now_iso()
    _save_json(ORDERS_STATE_FILE, state)

    if notify and new_leads:
        lines = [f"PHAT HIEN {len(new_leads)} TIN NHAN / BINH LUAN CO DAU HIEU DON HANG (L&A Sport):"]
        for i, ld in enumerate(new_leads[:10], 1):
            phone_str = ", ".join(ld["phones"]) if ld["phones"] else "Chua co SDT"
            lines.append(f"{i}. [{ld['source']}] ({phone_str}) {ld['raw'][:180]}")
        send_telegram_text("\n".join(lines), chat_id=chat_id)

    return {
        "ok": True,
        "switched": switched,
        "scanned_at": _now_iso(),
        "inbox_url": inbox_source_url,
        "inbox_items_count": len(inbox_items),
        "comment_items_count": len(comment_items),
        "new_leads_count": len(new_leads),
        "inbox_sample": inbox_items[:5],
        "comment_sample": comment_items[:5],
        "new_leads": new_leads,
    }


def seed_targets(
    account_id: str,
    target_urls: List[str],
    comments_pool: List[str],
    as_page: str = "",
    max_comments: int = 3,
    delay_min: int = 45,
    delay_max: int = 90,
    dry_run: bool = True,
    headless: bool = True,
) -> Dict[str, Any]:
    """
    Đi seeding có kiểm soát trên danh sách URL Page/Group đã duyệt:
    - Chống trùng bài viết qua la_sport_seeding_history.json.
    - Giới hạn cứng tối đa 8 bình luận/lượt để bảo vệ tài khoản.
    - Hỗ trợ --dry-run để xem trước bài mới mà chưa bấm gửi bình luận.
    """
    hard_cap = min(max(1, max_comments), 8)
    profile_dir = fb_pub.get_profile_path(account_id)
    accounts_data = fb_pub.load_accounts()
    personal_name = accounts_data.get("accounts", {}).get(account_id, {}).get("display_name", "")
    history = _load_json(SEED_HISTORY_FILE, {"commented_posts": [], "logs": []})
    seen_posts = set(history.get("commented_posts", []))

    actions: List[Dict[str, Any]] = []
    commented_count = 0

    with sync_playwright() as p:
        ctx = fb_pub.get_browser_context(p, profile_dir, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto("https://www.facebook.com/", timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            if not _ensure_logged_in(ctx, page, account_id):
                return {"ok": False, "error": f"Phiên Facebook [{account_id}] chưa đăng nhập hoặc bị checkpoint."}

            if as_page:
                resolved = fb_pub._resolve_page_target(account_id, as_page, page)
                page.goto(resolved["url"], timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(3500)
                if not fb_pub._switch_to_page_profile(page, page_name=resolved["name"]):
                    return {"ok": False, "error": f"Không chuyển được sang tư cách Page [{resolved['name']}]."}

            for target_url in target_urls:
                if commented_count >= hard_cap:
                    break
                page.goto(target_url, timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(4000)
                if "checkpoint" in page.url.lower():
                    return {"ok": False, "error": "Phát hiện checkpoint Facebook, đã dừng khẩn cấp.", "actions": actions}

                page.mouse.wheel(0, 700)
                page.wait_for_timeout(2000)

                # Tìm link bài viết đầu tiên trên page/group
                post_info = page.evaluate(
                    """() => {
                        const articles = document.querySelectorAll('div[role="article"]');
                        for (const art of articles) {
                            const link = art.querySelector(
                                'a[href*="/posts/"], a[href*="/permalink/"], a[href*="permalink.php"], a[href*="/videos/"], a[href*="/reel/"]'
                            );
                            const snippet = (art.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 180);
                            if (link && snippet.length > 10) {
                                let href = link.href || '';
                                if (!href.includes('permalink.php')) {
                                    href = href.split('?')[0];
                                }
                                return { url: href, snippet };
                            }
                        }
                        return null;
                    }"""
                )
                if not post_info or not post_info.get("url"):
                    actions.append({"target": target_url, "status": "no_post_found"})
                    continue

                post_url = post_info["url"]
                if post_url in seen_posts:
                    actions.append({"target": target_url, "post_url": post_url, "status": "already_commented"})
                    continue

                chosen_comment = random.choice(comments_pool)
                if dry_run:
                    actions.append({
                        "target": target_url,
                        "post_url": post_url,
                        "snippet": post_info["snippet"],
                        "planned_comment": chosen_comment,
                        "status": "dry_run",
                    })
                    commented_count += 1
                    continue

                page.goto(post_url, timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(3500)
                box = page.locator(
                    'div[role="textbox"][contenteditable="true"][aria-label*="Bình luận"], '
                    'div[role="textbox"][contenteditable="true"][aria-label*="Comment"], '
                    'div[role="textbox"][contenteditable="true"][aria-label*="Viết bình luận"], '
                    'div[role="textbox"][contenteditable="true"][aria-label*="Write a comment"]'
                ).first
                if box.count() == 0 or not box.is_visible(timeout=4000):
                    actions.append({"target": target_url, "post_url": post_url, "status": "comment_box_not_found"})
                    continue

                box.click()
                page.wait_for_timeout(600)
                page.keyboard.insert_text(chosen_comment)
                page.wait_for_timeout(800)
                page.keyboard.press("Enter")
                page.wait_for_timeout(2500)

                seen_posts.add(post_url)
                commented_count += 1
                rec = {
                    "target": target_url,
                    "post_url": post_url,
                    "comment": chosen_comment,
                    "at": _now_iso(),
                    "status": "commented",
                }
                actions.append(rec)
                history.setdefault("logs", []).append(rec)

                if commented_count < hard_cap:
                    time.sleep(random.randint(delay_min, delay_max))

            if as_page:
                switch_back_name = personal_name if personal_name and personal_name != "Thông báo" else "Nguyễn Văn Linh"
                fb_pub._switch_back_to_personal(page, switch_back_name)

        finally:
            ctx.close()

    if not dry_run:
        history["commented_posts"] = list(seen_posts)[-500:]
        history["logs"] = history.get("logs", [])[-200:]
        _save_json(SEED_HISTORY_FILE, history)

    return {
        "ok": True,
        "dry_run": dry_run,
        "processed": len(actions),
        "commented_count": commented_count,
        "actions": actions,
    }


def join_groups(
    account_id: str = "seed1",
    targets_file: Path = TARGETS_FILE,
    target_urls: Optional[List[str]] = None,
    max_joins: int = 5,
    delay_min: int = 15,
    delay_max: int = 35,
    dry_run: bool = True,
    headless: bool = True,
) -> Dict[str, Any]:
    """
    Kiểm tra và gửi yêu cầu tham gia các hội nhóm đã duyệt bằng tài khoản phụ.
    """
    tf = _load_json(targets_file, {"pages": [], "groups": []})
    groups = tf.get("groups", [])
    urls = list(target_urls or [])
    if not urls:
        for g in groups:
            if g.get("approved") and g.get("url"):
                if g.get("joined_status") in {"joined", "pending_approval"}:
                    continue
                urls.append(g["url"])

    if not urls:
        return {"ok": True, "dry_run": dry_run, "joined_count": 0, "actions": [], "note": "Khong con nhom moi can tham gia."}

    hard_cap = min(max_joins, 10)
    urls = urls[:hard_cap]
    if dry_run:
        return {"ok": True, "dry_run": True, "planned_urls": urls, "count": len(urls)}

    profile_dir = fb_pub.get_profile_path(account_id)
    actions: List[Dict[str, Any]] = []
    joined_count = 0

    def _update_group_status(url: str, status: str) -> None:
        for g in groups:
            if g.get("url") == url:
                g["joined_status"] = status
                g["joined_checked_at"] = _now_iso()

    with sync_playwright() as p:
        ctx = fb_pub.get_browser_context(p, profile_dir, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto("https://www.facebook.com/", timeout=60000, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            if not _ensure_logged_in(ctx, page, account_id):
                return {"ok": False, "error": f"Phien Facebook [{account_id}] chua dang nhap."}

            for idx, url in enumerate(urls):
                status = "unknown"
                try:
                    page.goto(url, timeout=45000, wait_until="domcontentloaded")
                    page.wait_for_timeout(3500)

                    composer_vis = False
                    for csel in [
                        '[role="button"]:has-text("Bạn viết gì đi")',
                        '[role="button"]:has-text("Write something")',
                        '[role="button"]:has-text("Tạo bài viết công khai")',
                    ]:
                        loc = page.locator(csel).first
                        if loc.count() > 0 and loc.is_visible(timeout=1200):
                            composer_vis = True
                            break

                    if composer_vis:
                        status = "joined"
                    else:
                        pending_loc = page.locator(
                            '[role="button"]:has-text("Hủy yêu cầu"), [role="button"]:has-text("Cancel request"), '
                            '[role="button"]:has-text("Đang chờ"), [role="button"]:has-text("Pending")'
                        ).first
                        if pending_loc.count() > 0 and pending_loc.is_visible(timeout=1200):
                            status = "pending_approval"
                        else:
                            join_btn = page.locator(
                                '[role="button"]:has-text("Tham gia nhóm"), [role="button"]:has-text("Join group")'
                            ).first
                            if join_btn.count() > 0 and join_btn.is_visible(timeout=2000):
                                join_btn.click()
                                page.wait_for_timeout(3000)

                                q_dialog = page.locator('[role="dialog"]:has(textarea)').first
                                if q_dialog.count() > 0 and q_dialog.is_visible(timeout=1500):
                                    status = "needs_questions"
                                    close_btn = q_dialog.locator('[aria-label="Đóng"], [aria-label="Close"]').first
                                    if close_btn.count() > 0:
                                        close_btn.click()
                                else:
                                    # Kiểm tra lại xem đã vào thẳng hay đang chờ duyệt
                                    joined_now = False
                                    for csel in [
                                        '[role="button"]:has-text("Bạn viết gì đi")',
                                        '[role="button"]:has-text("Write something")',
                                        '[role="button"]:has-text("Đã tham gia")',
                                        '[role="button"]:has-text("Joined")',
                                    ]:
                                        if page.locator(csel).first.count() > 0 and page.locator(csel).first.is_visible(timeout=1200):
                                            joined_now = True
                                            break
                                    status = "joined" if joined_now else "pending_approval"
                                    joined_count += 1
                            else:
                                status = "join_button_not_found"
                except Exception as exc:
                    status = f"error:{exc}"

                _update_group_status(url, status)
                actions.append({"url": url, "status": status, "at": _now_iso()})
                if idx < len(urls) - 1:
                    time.sleep(random.randint(delay_min, delay_max))
        finally:
            ctx.close()

    _save_json(targets_file, tf)
    return {
        "ok": True,
        "dry_run": False,
        "processed": len(actions),
        "joined_or_requested": joined_count,
        "actions": actions,
    }


def post_groups(
    account_id: str = "seed1",
    targets_file: Path = TARGETS_FILE,
    target_urls: Optional[List[str]] = None,
    texts: Optional[List[str]] = None,
    media_paths: Optional[List[str]] = None,
    max_posts: int = 3,
    cooldown_hours: int = 24,
    delay_min: int = 300,
    delay_max: int = 600,
    dry_run: bool = True,
    headless: bool = True,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> Dict[str, Any]:
    """
    Đăng bài bán hàng kèm ảnh lên các Group đã tham gia (xoay vòng nội dung, chống trùng 24h).
    """
    if not texts:
        return {"ok": False, "error": "Can it nhat 1 noi dung bai dang (--texts)."}

    history = _load_json(GROUP_HISTORY_FILE, {"last_posted": {}, "logs": []})
    last_posted: Dict[str, str] = history.get("last_posted", {})
    now = datetime.datetime.now()

    urls = list(target_urls or [])
    if not urls:
        tf = _load_json(targets_file, {"groups": []})
        for g in tf.get("groups", []):
            if g.get("approved") and g.get("joined_status") == "joined" and g.get("url"):
                urls.append(g["url"])

    eligible: List[str] = []
    for u in urls:
        prev_iso = last_posted.get(u)
        if prev_iso:
            try:
                prev_dt = datetime.datetime.fromisoformat(prev_iso)
                if (now - prev_dt).total_seconds() < cooldown_hours * 3600:
                    continue
            except Exception:
                pass
        eligible.append(u)

    hard_cap = min(max_posts, 5)
    selected = eligible[:hard_cap]

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "eligible_count": len(eligible),
            "planned_posts": [
                {"url": u, "text_preview": texts[i % len(texts)][:80], "media": media_paths or []}
                for i, u in enumerate(selected)
            ],
        }

    results: List[Dict[str, Any]] = []
    posted_count = 0
    for i, u in enumerate(selected):
        chosen_text = texts[i % len(texts)]
        ok = fb_pub.publish_post(
            account_id=account_id,
            text=chosen_text,
            media_paths=media_paths,
            group_url=u,
            headless=headless,
            chat_id=chat_id,
        )
        rec = {
            "url": u,
            "ok": ok,
            "at": _now_iso(),
            "text_preview": chosen_text[:80],
        }
        results.append(rec)
        if ok:
            posted_count += 1
            last_posted[u] = _now_iso()
            history.setdefault("logs", []).append(rec)
        if i < len(selected) - 1:
            time.sleep(random.randint(delay_min, delay_max))

    history["last_posted"] = last_posted
    history["logs"] = history.get("logs", [])[-200:]
    _save_json(GROUP_HISTORY_FILE, history)
    return {
        "ok": True,
        "dry_run": False,
        "posted_count": posted_count,
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Facebook L&A Sport Seeding & Order Scanner")
    sub = parser.add_subparsers(dest="command", required=True)

    p_search = sub.add_parser("search-targets", help="Tim Page/Group bong da & ao bong da thuc te")
    p_search.add_argument("--account", default="main")
    p_search.add_argument("--queries", nargs="*", default=[])
    p_search.add_argument("--limit", type=int, default=8)
    p_search.add_argument("--show-browser", action="store_true")

    p_scan = sub.add_parser("scan-orders", help="Quet hop thu va binh luan L&A Sport tim don hang")
    p_scan.add_argument("--account", default="main")
    p_scan.add_argument("--page-id", default=LA_SPORT_PAGE_ID)
    p_scan.add_argument("--notify", action="store_true")
    p_scan.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)
    p_scan.add_argument("--show-browser", action="store_true")

    p_seed = sub.add_parser("seed", help="Di binh luan seeding co kiem soat")
    p_seed.add_argument("--account", default="main")
    p_seed.add_argument("--as-page", default="")
    p_seed.add_argument("--urls", nargs="*", default=[])
    p_seed.add_argument("--targets-file", default="")
    p_seed.add_argument("--comments", nargs="+", required=True)
    p_seed.add_argument("--max-comments", type=int, default=3)
    p_seed.add_argument("--delay-min", type=int, default=45)
    p_seed.add_argument("--delay-max", type=int, default=90)
    p_seed.add_argument("--live", action="store_true", help="Thuc su gui binh luan (mac dinh la dry-run)")
    p_seed.add_argument("--show-browser", action="store_true")

    p_join = sub.add_parser("join-groups", help="Tham gia cac nhom da duyet bang tai khoan phu")
    p_join.add_argument("--account", default="seed1")
    p_join.add_argument("--targets-file", default=str(TARGETS_FILE))
    p_join.add_argument("--urls", nargs="*", default=[])
    p_join.add_argument("--max-joins", type=int, default=5)
    p_join.add_argument("--delay-min", type=int, default=15)
    p_join.add_argument("--delay-max", type=int, default=35)
    p_join.add_argument("--live", action="store_true")
    p_join.add_argument("--show-browser", action="store_true")

    p_gpost = sub.add_parser("post-groups", help="Dang bai kem anh vao cac nhom da tham gia")
    p_gpost.add_argument("--account", default="seed1")
    p_gpost.add_argument("--targets-file", default=str(TARGETS_FILE))
    p_gpost.add_argument("--urls", nargs="*", default=[])
    p_gpost.add_argument("--texts", nargs="+", required=True)
    p_gpost.add_argument("--media", nargs="*", default=[])
    p_gpost.add_argument("--max-posts", type=int, default=3)
    p_gpost.add_argument("--cooldown-hours", type=int, default=24)
    p_gpost.add_argument("--delay-min", type=int, default=300)
    p_gpost.add_argument("--delay-max", type=int, default=600)
    p_gpost.add_argument("--live", action="store_true")
    p_gpost.add_argument("--show-browser", action="store_true")
    p_gpost.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)

    args = parser.parse_args()
    if args.command == "search-targets":
        res = search_targets(
            account_id=args.account,
            queries=args.queries or None,
            limit_per_query=args.limit,
            headless=not args.show_browser,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "join-groups":
        res = join_groups(
            account_id=args.account,
            targets_file=Path(args.targets_file),
            target_urls=args.urls or None,
            max_joins=args.max_joins,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "post-groups":
        res = post_groups(
            account_id=args.account,
            targets_file=Path(args.targets_file),
            target_urls=args.urls or None,
            texts=args.texts,
            media_paths=args.media or None,
            max_posts=args.max_posts,
            cooldown_hours=args.cooldown_hours,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
            chat_id=args.chat_id,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "scan-orders":
        res = scan_orders(
            account_id=args.account,
            page_id=args.page_id,
            notify=args.notify,
            chat_id=args.chat_id,
            headless=not args.show_browser,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "join-groups":
        res = join_groups(
            account_id=args.account,
            targets_file=Path(args.targets_file),
            target_urls=args.urls or None,
            max_joins=args.max_joins,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "post-groups":
        res = post_groups(
            account_id=args.account,
            targets_file=Path(args.targets_file),
            target_urls=args.urls or None,
            texts=args.texts,
            media_paths=args.media or None,
            max_posts=args.max_posts,
            cooldown_hours=args.cooldown_hours,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
            chat_id=args.chat_id,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "seed":
        urls = list(args.urls or [])
        if args.targets_file:
            tf = _load_json(Path(args.targets_file), {})
            for item in tf.get("pages", []) + tf.get("groups", []):
                if item.get("approved") and item.get("url"):
                    urls.append(item["url"])
        res = seed_targets(
            account_id=args.account,
            target_urls=urls,
            comments_pool=args.comments,
            as_page=args.as_page,
            max_comments=args.max_comments,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "join-groups":
        res = join_groups(
            account_id=args.account,
            targets_file=Path(args.targets_file),
            target_urls=args.urls or None,
            max_joins=args.max_joins,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    elif args.command == "post-groups":
        res = post_groups(
            account_id=args.account,
            targets_file=Path(args.targets_file),
            target_urls=args.urls or None,
            texts=args.texts,
            media_paths=args.media or None,
            max_posts=args.max_posts,
            cooldown_hours=args.cooldown_hours,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            dry_run=not args.live,
            headless=not args.show_browser,
            chat_id=args.chat_id,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
