#!/usr/bin/env python3
"""
L&A Sport - Tự động seeding (Thích + Bình luận mồi) bài mới nhất trên Fanpage L&A Sport
bằng tài khoản phụ `seed1` (Nguyễn Diệu Linh) sau giờ đăng bài sáng (09:55) và tối (19:55).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright
from tools import fb_la_sport_ops as ops
from tools import fb_personal_publisher as fb_pub

LA_SPORT_PAGE_URL = "https://www.facebook.com/profile.php?id=100063454729141"
SEED_HISTORY_FILE = ROOT / "data" / "la_sport_seeding_history.json"
DEFAULT_TELEGRAM_CHAT_ID = "8944162382"

COMMENTS_FOOTBALL_NEWS: List[str] = [
    "Đọc tin mà hóng cuối tuần ra sân quá, anh em chuẩn bị kèo chưa ⚽🔥",
    "Khoảnh khắc này xem lại vẫn thấy cuốn thật sự 👏⚽",
    "Mùa này xem đá bóng cảm xúc thật, cuối tuần lại tụ tập làm trận sân 7 thôi anh em!",
    "Quá chất lượng luôn, chúc page L&A Sport ngày càng nhiều tin hay cho anh em phủi nhé 🔥",
    "Nhìn là muốn xỏ giày ra sân ngay buổi tối rồi ⚽💪",
    "Pha này đẳng cấp thật, anh em team mình tuần này đá sân nào đấy?",
]

COMMENTS_JERSEY_SHOP: List[str] = [
    "Mẫu này lên form gọn đẹp quá, mặc đá sân 7 cuối tuần là hết bài luôn ⚽🔥",
    "Chất vải mè bên L&A Sport mặc nhẹ thoáng thật, anh em đặt đội in tên số cũng nhanh nữa 👍",
    "Đợt trước team em lấy 10 bộ bên shop in số nét căng, giặt máy mãi chưa bong 👏",
    "Màu này ra sân buổi tối bắt đèn cực kỳ nổi luôn, ưng quá ạ 🔥",
    "Shop có sẵn đủ size từ S tới XL không ạ, để em rủ anh em trong đội qua xem mẫu!",
    "Form áo đẹp quá, mặc vừa đá bóng vừa đi chơi đều hợp ⚽✨",
]


def _pick_comment(snippet: str) -> str:
    low = (snippet or "").lower()
    shop_keywords = ["áo", "size", "in tên", "đặt đội", "bộ", "vải", "giá", "mẫu", "đồng phục", "hotline"]
    pool = COMMENTS_JERSEY_SHOP if any(k in low for k in shop_keywords) else COMMENTS_FOOTBALL_NEWS
    return random.choice(pool)


def seed_latest_page_post(
    account_id: str = "seed1",
    page_url: str = LA_SPORT_PAGE_URL,
    dry_run: bool = True,
    headless: bool = True,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> Dict[str, Any]:
    """Quét bài mới nhất trên Fanpage L&A Sport, thả Thích và bình luận mồi bằng tài khoản phụ."""
    profile_dir = fb_pub.get_profile_path(account_id)
    history = ops._load_json(SEED_HISTORY_FILE, {"commented_posts": [], "logs": []})
    seen_posts = set(history.get("commented_posts", []))

    with sync_playwright() as p:
        ctx = fb_pub.get_browser_context(p, profile_dir, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto("https://www.facebook.com/", timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            if not ops._ensure_logged_in(ctx, page, account_id):
                return {"ok": False, "error": f"Phiên Facebook [{account_id}] chưa đăng nhập hoặc bị checkpoint."}

            page.goto(page_url, timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(3500)
            if "checkpoint" in page.url.lower():
                return {"ok": False, "error": "Phát hiện checkpoint Facebook, đã dừng khẩn cấp."}

            for _ in range(4):
                has_like = page.evaluate(
                    """() => {
                        const mainEl = document.querySelector('div[role="main"]') || document.body;
                        return mainEl.querySelectorAll(
                            'div[role="button"][aria-label*="Thích"], div[role="button"][aria-label*="Like"], ' +
                            'div[role="button"][aria-label*="Bỏ thích"], div[role="button"][aria-label*="Unlike"]'
                        ).length > 0;
                    }"""
                )
                if has_like:
                    break
                page.mouse.wheel(0, 800)
                page.wait_for_timeout(2000)

            post_info = page.evaluate(
                """() => {
                    const mainEl = document.querySelector('div[role="main"]') || document.body;
                    const likeSel = (
                        'div[role="button"][aria-label*="Thích"], div[role="button"][aria-label*="Like"], ' +
                        'div[role="button"][aria-label*="Bỏ thích"], div[role="button"][aria-label*="Unlike"]'
                    );
                    const likeBtns = Array.from(mainEl.querySelectorAll(likeSel));
                    const seenCards = new Set();
                    for (const btn of likeBtns) {
                        const aria = (btn.getAttribute('aria-label') || '').toLowerCase();
                        if (aria.includes('bình luận') || aria.includes('comment')) continue;
                        let card = btn;
                        let matchedCard = null;
                        for (let i = 0; i < 16 && card && card !== mainEl; i++) {
                            const txt = (card.innerText || '').trim();
                            const cmtBtn = card.querySelector('div[role="button"][aria-label*="Bình luận"], div[role="button"][aria-label*="Comment"]');
                            const subLikes = Array.from(card.querySelectorAll(likeSel)).filter(b => {
                                const ba = (b.getAttribute('aria-label') || '').toLowerCase();
                                return !ba.includes('bình luận') && !ba.includes('comment');
                            });
                            if (subLikes.length > 2) break;
                            if (txt.includes('L&A Sport') && cmtBtn && card.querySelectorAll('a[href]').length >= 2) {
                                matchedCard = card;
                                break;
                            }
                            card = card.parentElement;
                        }
                        if (!matchedCard || seenCards.has(matchedCard)) continue;
                        seenCards.add(matchedCard);

                        const rawText = (matchedCard.innerText || '').replace(/\\s+/g, ' ').trim();
                        if (rawText.length <= 15) continue;
                        if (
                            rawText.includes('Bài viết đã ghim') ||
                            rawText.includes('Pinned post') ||
                            rawText.includes('đã cập nhật ảnh bìa') ||
                            rawText.includes('đã cập nhật ảnh đại diện') ||
                            rawText.includes('updated their cover photo') ||
                            rawText.includes('updated their profile picture')
                        ) {
                            continue;
                        }

                        const links = Array.from(matchedCard.querySelectorAll('a[href]'));
                        let bestUrl = '';
                        for (const link of links) {
                            let href = link.href || '';
                            if (!href || href.includes('/groups/') || href.includes('sk=photos') || href.includes('set=pb.') || href.includes('/stories/')) continue;
                            if (
                                href.includes('/posts/') ||
                                href.includes('/permalink') ||
                                href.includes('permalink.php') ||
                                href.includes('/videos/') ||
                                href.includes('/reel/') ||
                                href.includes('/watch/') ||
                                href.includes('photo/?fbid=') ||
                                href.includes('photo.php')
                            ) {
                                try {
                                    const u = new URL(href);
                                    for (const k of Array.from(u.searchParams.keys())) {
                                        if (k.startsWith('__') || k === 'mibextid' || k === 'notif_id') {
                                            u.searchParams.delete(k);
                                        }
                                    }
                                    bestUrl = u.toString();
                                } catch (e) {
                                    bestUrl = href.split('&__')[0];
                                }
                                break;
                            }
                        }
                        const cleanText = rawText
                            .replace(/(?:Facebook\\s*)+/gi, ' ')
                            .replace(/Chỉ báo trạng thái online\\s*Đang hoạt động\\s*/gi, '')
                            .trim();
                        const snippet = cleanText.slice(0, 360);
                        matchedCard.setAttribute('data-seed-target', '1');
                        return {
                            url: bestUrl || ('feed_card:' + cleanText.slice(0, 200)),
                            has_direct_url: Boolean(bestUrl),
                            snippet,
                            card_index: seenCards.size - 1
                        };
                    }
                    return null;
                }"""
            )

            if not post_info or not post_info.get("url"):
                return {"ok": False, "error": "Không tìm thấy bài viết mới trên Fanpage L&A Sport."}

            post_url = post_info["url"]
            has_direct_url = bool(post_info.get("has_direct_url"))
            snippet = post_info.get("snippet", "")
            if post_url in seen_posts:
                return {
                    "ok": True,
                    "skipped": True,
                    "reason": "already_seeded",
                    "post_url": post_url,
                    "snippet": snippet,
                }

            chosen_comment = _pick_comment(snippet)
            if dry_run:
                return {
                    "ok": True,
                    "dry_run": True,
                    "account": account_id,
                    "post_url": post_url,
                    "has_direct_url": has_direct_url,
                    "snippet": snippet,
                    "planned_like": True,
                    "planned_comment": chosen_comment,
                }

            if has_direct_url:
                page.goto(post_url, timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(3500)
                scope = page
            else:
                scope = page.locator('[data-seed-target="1"]').first

            liked = False
            like_btn = scope.locator(
                'div[role="button"][aria-label="Thích"], '
                'div[role="button"][aria-label="Like"], '
                'div[role="button"][aria-label*="Bày tỏ cảm xúc Thích"]'
            ).first
            if like_btn.count() > 0 and like_btn.is_visible(timeout=3000):
                try:
                    pressed = like_btn.get_attribute("aria-pressed")
                    if pressed != "true":
                        like_btn.click()
                        page.wait_for_timeout(1200)
                    liked = True
                except Exception:
                    liked = False

            box_sel = (
                'div[role="textbox"][contenteditable="true"][aria-label*="Bình luận"], '
                'div[role="textbox"][contenteditable="true"][aria-label*="Comment"], '
                'div[role="textbox"][contenteditable="true"][aria-label*="Viết bình luận"], '
                'div[role="textbox"][contenteditable="true"][aria-label*="Write a comment"]'
            )
            box = scope.locator(box_sel).first
            if box.count() == 0 or not box.is_visible(timeout=3000):
                cmt_btn = scope.locator(
                    'div[role="button"][aria-label*="Bình luận"], '
                    'div[role="button"][aria-label*="Comment"], '
                    'div[role="button"][aria-label*="Viết bình luận"]'
                ).first
                if cmt_btn.count() > 0 and cmt_btn.is_visible(timeout=3000):
                    cmt_btn.click()
                    page.wait_for_timeout(1500)
                    box = scope.locator(box_sel).last
                    if box.count() == 0 or not box.is_visible(timeout=2000):
                        box = page.locator(box_sel).last
            if box.count() == 0 or not box.is_visible(timeout=4000):
                return {
                    "ok": False,
                    "error": "Không tìm thấy ô nhập bình luận trên bài viết.",
                    "post_url": post_url,
                    "liked": liked,
                }

            box.click()
            page.wait_for_timeout(600)
            page.keyboard.insert_text(chosen_comment)
            page.wait_for_timeout(800)
            page.keyboard.press("Enter")
            page.wait_for_timeout(3000)

            screenshot_path = ROOT / "data" / "la_sport_seed1_latest.png"
            page.screenshot(path=str(screenshot_path), full_page=False)
            import os
            if chat_id and os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
                fb_pub.send_telegram_file(
                    screenshot_path,
                    caption=f"✅ seed1 (Nguyễn Diệu Linh) đã Thích & bình luận bài mới L&A Sport:\n{chosen_comment}\n{post_url}",
                    chat_id=chat_id,
                )

            seen_posts.add(post_url)
            rec = {
                "target": page_url,
                "post_url": post_url,
                "liked": liked,
                "comment": chosen_comment,
                "at": ops._now_iso(),
                "status": "seeded",
            }
            history["commented_posts"] = list(seen_posts)[-500:]
            history.setdefault("logs", []).append(rec)
            history["logs"] = history["logs"][-200:]
            ops._save_json(SEED_HISTORY_FILE, history)

            return {
                "ok": True,
                "dry_run": False,
                "account": account_id,
                "post_url": post_url,
                "liked": liked,
                "comment": chosen_comment,
                "screenshot": str(screenshot_path),
            }
        finally:
            ctx.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="L&A Sport - Tu dong seeding bai moi tren Fanpage bang seed1")
    parser.add_argument("--account", default="seed1")
    parser.add_argument("--page-url", default=LA_SPORT_PAGE_URL)
    parser.add_argument("--live", action="store_true", help="Thuc su tha Thich va binh luan (mac dinh la dry-run)")
    parser.add_argument("--show-browser", action="store_true")
    parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)
    args = parser.parse_args()

    res = seed_latest_page_post(
        account_id=args.account,
        page_url=args.page_url,
        dry_run=not args.live,
        headless=not args.show_browser,
        chat_id=args.chat_id,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
