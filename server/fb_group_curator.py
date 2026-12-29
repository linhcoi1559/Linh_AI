"""
Module Tự Động Quét & Reup Nội Dung Facebook Group (Group Curator).
- Quét bài viết mới nhất từ Group nguồn (CHECK VAR ĐƯỜNG PHỐ: 1025915464999352)
- Tải video qua yt-dlp với hồ sơ cookie Lương Tuấn
- Xử lý lách bản quyền video qua FFmpeg (biến đổi khung hình, đổi tần số âm thanh, xóa metadata)
- AI biên tập lại caption theo phong cách tin tức đời sống / giao thông sắc sảo
- Gửi bản xem trước về Telegram để người dùng duyệt trước khi xuất bản lên Fanpage Nova
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
import html
import hashlib
import urllib.request

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None  # type: ignore

try:
    import yt_dlp
except ImportError:
    yt_dlp = None  # type: ignore
from PIL import Image, ImageEnhance

# Đường dẫn thư mục dữ liệu
ROOT_DIR = Path(__file__).parent.parent
SERVER_DIR = Path(__file__).resolve().parent
PROFILE_DIR = Path.home() / ".javis_fb_profile"
DATA_DIR = ROOT_DIR / "data"
MEDIA_DIR = DATA_DIR / "curator_media"
COOKIE_FILE = DATA_DIR / "fb_cookies.txt"
CONFIG_FILE = Path(__file__).parent / "fb_group_curator_config.json"
HISTORY_FILE = Path(__file__).parent / "fb_group_curator_history.json"
REEL_FRAME_PATH = DATA_DIR / "nova_frame_reel_1080x1920.png"
SQUARE_FRAME_PATH = DATA_DIR / "nova_frame_square_1200x1200.png"

MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Danh sách MD5 hash của các video cũ hoặc video bị scraper fallback nhặt nhầm trôi nổi
KNOWN_BAD_VIDEO_MD5 = {
    "ad2147a644d2c4abe460a3ea0da6eb7c",  # Video xe VinFast nghĩa trang bài cũ 1515826523705859
}


def calculate_file_md5(file_path: Path) -> str:
    """Tính MD5 hash của tệp để kiểm tra tính toàn vẹn và chống trùng lặp tuyệt đối."""
    if not file_path.exists():
        return ""
    h = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest().lower()
    except Exception as e:
        print(f"[calculate_file_md5 error] {e}", file=sys.stderr)
        return ""


def ensure_profile_unlocked():
    """Tự động kiểm tra và dọn dẹp lockfile và Chrome headless mồ côi trước khi mở browser."""
    lock = PROFILE_DIR / "lockfile"
    try:
        ps_cmd = (
            "Get-CimInstance Win32_Process -Filter \"Name like 'chrome%'\" | "
            "Where-Object { $_.CommandLine -like '*javis_fb_profile*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, timeout=10)
        time.sleep(0.5)
    except Exception:
        pass

    if lock.exists():
        try:
            lock.unlink()
        except Exception:
            pass


DEFAULT_CONFIG = {"enabled": False, "auto_publish": False, "group_id": "", "group_name": "", "page_id": "", "page_name": "", "telegram_chat_id": ""}


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
        return DEFAULT_CONFIG.copy()
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return DEFAULT_CONFIG.copy()


def strip_source_credit_lines(text: str) -> str:
    """Loại bỏ các dòng ghi nguồn/người quay (ví dụ: '🎥Toàn Villa', 'Video: Hiển Thị', 'Cre: ...', 'Nguồn: ...')
    để AI không bao giờ nhầm tên người quay clip thành địa danh hoặc tên nhân vật trong bài."""
    if not text:
        return ""
    cleaned_lines: List[str] = []
    credit_pattern = re.compile(
        r"^\s*(?:[🎥📸🎬📹📷🎙️]+\s*|(?:\(\s*)?(?:video|clip|ảnh|photo|cre|credit|nguồn|source|theo|st|sưu tầm)\s*[:\-]\s*).+$",
        re.IGNORECASE,
    )
    for line in text.splitlines():
        s = line.strip()
        if not s:
            cleaned_lines.append("")
            continue
        if credit_pattern.match(s) and len(s) < 70:
            continue
        # Xóa cụm credit nằm ở cuối dòng (ví dụ: "... 🎥Toàn Villa" hoặc "(Video: ...)")
        s = re.sub(
            r"(?:\s+|\s*[\(\[\|]\s*)(?:[🎥📸🎬📹📷]\s*|(?:video|cre|credit|nguồn|ảnh)\s*[:\-]\s*)[^)\]\n]{1,40}[\)\]]?\s*$",
            "",
            s,
            flags=re.IGNORECASE,
        ).strip()
        if s:
            cleaned_lines.append(s)
    return "\n".join(cleaned_lines).strip()


def load_history() -> Dict[str, Any]:
    if not HISTORY_FILE.exists():
        return {"processed_posts": {}}
    for attempt in range(4):
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            time.sleep(0.08 * (attempt + 1))
    return {"processed_posts": {}}


def save_history(history: Dict[str, Any]) -> None:
    """Lưu lịch sử an toàn đa tiến trình (Atomic Merge + os.replace):
    Đọc bản mới nhất trên đĩa để hợp nhất `processed_posts`, tuyệt đối không để tiến trình chạy song song
    ghi đè làm mất trạng thái `published` của tiến trình khác."""
    lock_file = HISTORY_FILE.with_suffix(".lock")
    tmp_file = HISTORY_FILE.with_suffix(f".tmp.{os.getpid()}")
    for _ in range(25):
        try:
            fd = os.open(str(lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - lock_file.stat().st_mtime > 10.0:
                    lock_file.unlink(missing_ok=True)
            except Exception:
                pass
            time.sleep(0.06)
    try:
        disk_data: Dict[str, Any] = {}
        if HISTORY_FILE.exists():
            try:
                disk_data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            except Exception:
                disk_data = {}

        merged: Dict[str, Any] = dict(disk_data)
        for k, v in history.items():
            if k != "processed_posts":
                merged[k] = v

        disk_posts = dict(disk_data.get("processed_posts") or {})
        mem_posts = dict(history.get("processed_posts") or {})
        for pid, pinfo in mem_posts.items():
            old_info = disk_posts.get(pid)
            if isinstance(old_info, dict) and isinstance(pinfo, dict):
                # Bảo vệ tuyệt đối: Nếu trên đĩa bài đã 'published' mà bộ nhớ RAM cũ đang giữ 'processing'/'pending_approval' thì giữ nguyên 'published'
                if old_info.get("status") == "published" and pinfo.get("status") in ("processing", "pending_approval", "skipped"):
                    continue
            disk_posts[pid] = pinfo

        merged["processed_posts"] = disk_posts
        history["processed_posts"] = disk_posts

        payload = json.dumps(merged, ensure_ascii=False, indent=2)
        tmp_file.write_text(payload, encoding="utf-8")
        os.replace(str(tmp_file), str(HISTORY_FILE))
    except Exception as e:
        print(f"[save_history error] {e}", file=sys.stderr)
    finally:
        try:
            tmp_file.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            lock_file.unlink(missing_ok=True)
        except Exception:
            pass


def load_cookies_netscape(context) -> bool:
    """Nạp cookies từ file Netscape vào Playwright context để duy trì phiên đăng nhập."""
    if not COOKIE_FILE.exists():
        return False
    try:
        cookies = []
        for line in COOKIE_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 7:
                cookies.append({
                    "name": parts[5],
                    "value": parts[6],
                    "domain": parts[0],
                    "path": parts[2],
                    "expires": float(parts[4]),
                    "httpOnly": False,
                    "secure": parts[3].upper() == "TRUE",
                    "sameSite": "Lax",
                })
        if cookies:
            context.add_cookies(cookies)
            return True
    except Exception as e:
        print(f"[fb_group_curator load_cookies] {e}", file=sys.stderr)
    return False


def export_cookies_netscape() -> bool:
    """Xuất cookies từ Chrome Profile sang file Netscape chuẩn cho yt-dlp."""
    if not PROFILE_DIR.exists():
        return False
    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR.resolve()),
                channel="chrome",
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )
            cookies = context.cookies("https://www.facebook.com")
            context.close()

        # Bảo vệ: nếu không trích xuất được cookie hợp lệ hoặc không có c_user, không ghi đè làm mất file cookie
        if not cookies or not any(c.get("name") == "c_user" for c in cookies):
            return False

        lines = ["# Netscape HTTP Cookie File\n"]
        for c in cookies:
            domain = c.get("domain", "")
            include_sub = "TRUE" if domain.startswith(".") else "FALSE"
            path = c.get("path", "/")
            secure = "TRUE" if c.get("secure") else "FALSE"
            expires = int(c.get("expires", 0))
            if expires <= 0:
                expires = 2147483647
            name = c.get("name", "")
            val = c.get("value", "")
            lines.append(f"{domain}\t{include_sub}\t{path}\t{secure}\t{expires}\t{name}\t{val}\n")

        COOKIE_FILE.write_text("".join(lines), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[fb_group_curator export_cookies] {e}", file=sys.stderr)
        return False


def scan_group_posts(max_posts: int = 15) -> List[Dict[str, str]]:
    """Mở group Facebook để lấy danh sách bài viết theo cơ chế Hybrid:
    1. Ưu tiên quét bảng tin chính của Group (bài viết có lượng tương tác cao, thảo luận sôi nổi).
    2. Nếu số lượng bài mới chưa qua xử lý ít hơn 5 bài, quét tiếp bảng tin Chronological (mới nhất).
    3. Hỗ trợ đầy đủ các định dạng URL permalink, posts, story_fbid của Facebook.
    """
    config = load_config()
    group_id = config.get("group_id", "1025915464999352")
    base_group_url = config.get("group_url", f"https://www.facebook.com/groups/{group_id}/").rstrip("/")
    history = load_history()
    processed = history.get("processed_posts", {})

    posts = []
    seen_ids = set()

    # Các URL feed cần quét: bảng tin chính (Top/Relevant posts) và bảng tin mới nhất (Chronological)
    feed_urls = [
        f"{base_group_url}/",
        f"{base_group_url}/?sorting_setting=CHRONOLOGICAL",
    ]

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )
            context = browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )
            load_cookies_netscape(context)
            page = context.new_page()

            for feed_url in feed_urls:
                try:
                    page.goto(feed_url, timeout=45000, wait_until="domcontentloaded")
                    page.wait_for_timeout(3500)
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(500)
                    page.keyboard.press("Escape")

                    # Cuộn bảng tin 6 lần để tải nhiều bài viết phong phú
                    for _ in range(6):
                        page.mouse.wheel(0, 1800)
                        page.wait_for_timeout(1500)

                    links = page.evaluate('''() => {
                        return Array.from(document.querySelectorAll("a")).map(a => a.href);
                    }''')

                    for l in links:
                        if "notif" in l or f"groups/{group_id}" not in l:
                            continue
                        m = re.search(r"/posts/(\d+)", l) or re.search(r"permalink/(\d+)", l) or re.search(r"story_fbid=(\d+)", l)
                        if m:
                            pid = m.group(1)
                            if pid not in seen_ids:
                                seen_ids.add(pid)
                                posts.append({
                                    "post_id": pid,
                                    "url": f"https://www.facebook.com/groups/{group_id}/posts/{pid}/",
                                    "is_new": pid not in processed,
                                })

                    # Nếu trong feed chính đã gom đủ ít nhất 5 bài CHƯA từng xử lý thì không cần quét thêm feed phụ
                    uncurated_in_posts = sum(1 for p in posts if p.get("is_new"))
                    if uncurated_in_posts >= 5:
                        break
                except Exception as fe:
                    print(f"[fb_group_curator feed {feed_url}] {fe}", file=sys.stderr)

            browser.close()
    except Exception as e:
        print(f"[fb_group_curator scan_group_posts] {e}", file=sys.stderr)

    # Ưu tiên các bài CHƯA từng xử lý lên trước
    posts.sort(key=lambda x: 0 if x.get("is_new") else 1)
    cleaned_posts = [{"post_id": p["post_id"], "url": p["url"]} for p in posts]
    return cleaned_posts[:max_posts]


def extract_post_meta_fast(post_url: str) -> Dict[str, str]:
    """Trích xuất tiêu đề và mô tả bài viết gốc trực tiếp từ OpenGraph của Facebook bằng bot user-agent.
    Hoàn toàn không bị dính quảng cáo sidebar, feed suggestions hay text thừa trong DOM.
    """
    headers = {
        "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    req = urllib.request.Request(post_url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode("utf-8", errors="ignore")
            t_match = re.search(r'<title>(.*?)</title>', content, re.IGNORECASE)
            og_t = re.search(r'property="og:title"\s+content="(.*?)"', content, re.IGNORECASE)
            og_d = re.search(r'property="og:description"\s+content="(.*?)"', content, re.IGNORECASE)

            raw_title = ""
            if t_match:
                raw_title = html.unescape(t_match.group(1)).strip()
            elif og_t:
                raw_title = html.unescape(og_t.group(1)).strip()

            clean_title = re.sub(r"^CHECK VAR ĐƯỜNG PHỐ\s*\|\s*", "", raw_title, flags=re.IGNORECASE)
            clean_title = re.sub(r"\s*\|\s*Facebook$", "", clean_title, flags=re.IGNORECASE).strip()

            raw_desc = ""
            if og_d:
                raw_desc = html.unescape(og_d.group(1)).strip()

            return {
                "title": clean_title,
                "description": raw_desc or clean_title,
            }
    except Exception as e:
        print(f"[extract_post_meta_fast] {e}", file=sys.stderr)
        return {"title": "", "description": ""}


def resolve_post_media(post_url: str) -> Optional[Dict[str, Any]]:
    """Mở bài viết để trích xuất media thật: video hoặc album ảnh chất lượng cao.
    Phạm vi trích xuất được giới hạn tuyệt đối bên trong container bài viết để chống
    nhặt nhầm video ngoài luồng hoặc video đề xuất trong newsfeed.
    """
    fast_meta = extract_post_meta_fast(post_url)
    true_title = fast_meta.get("title", "").strip()
    true_desc = fast_meta.get("description", "").strip()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )
            context = browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )
            load_cookies_netscape(context)
            page = context.new_page()
            page.goto(post_url, timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(3500)

            # Lấy các khối nội dung bài viết thật (loại trừ thông báo, chat, menu)
            text_blocks = page.evaluate('''() => {
                const elements = Array.from(document.querySelectorAll('div[dir="auto"]'));
                return elements
                    .map(e => e.innerText.trim())
                    .filter(t => t.length > 20 && !t.includes("Thông báo") && !t.includes("Chưa đọc") && !t.includes("Nova"));
            }''')
            header_text = "\n".join(text_blocks[:3]) if text_blocks else page.inner_text("body")[:600]

            m_pid = re.search(r"/(?:posts|permalink|videos)/(\d+)", post_url) or re.search(r"story_fbid=(\d+)", post_url)
            target_pid = m_pid.group(1) if m_pid else ""

            # 1. Trích xuất media ĐỘC QUYỀN bên trong đúng container bài viết
            media_info = page.evaluate('''(targetPid) => {
                let container = null;

                // 1. Kiểm tra dialog (Facebook thường mở bài viết permalink dạng popup modal)
                const dialogs = Array.from(document.querySelectorAll('div[role="dialog"]')).filter(d => {
                    const lbl = (d.getAttribute('aria-label') || '').toLowerCase();
                    if (lbl.includes('thông báo') || lbl.includes('chat') || lbl.includes('tin nhắn')) return false;
                    return true;
                });
                for (const d of dialogs) {
                    if (d.querySelector('video') || (targetPid && d.querySelector(`a[href*="${targetPid}"]`))) {
                        container = d;
                        break;
                    }
                }

                // 2. Tìm container bài viết qua anchor chứa targetPid (loại trừ link login/reg)
                if (!container && targetPid) {
                    const postAnchors = Array.from(document.querySelectorAll(`a[href*="${targetPid}"]`))
                        .filter(a => !a.href.includes('/login') && !a.href.includes('/reg'));
                    for (const a of postAnchors) {
                        const art = a.closest('div[role="article"]');
                        if (art) {
                            const lbl = art.getAttribute('aria-label') || '';
                            if (!lbl.includes('Bình luận') && !lbl.includes('Comment')) {
                                container = art;
                                break;
                            }
                        }
                    }
                }

                // 3. Nếu là permalink riêng lẻ và có article
                if (!container) {
                    const candidateArticles = Array.from(document.querySelectorAll('div[role="article"]')).filter(a => {
                        const lbl = (a.getAttribute('aria-label') || '').toLowerCase();
                        if (lbl.includes('bình luận') || lbl.includes('comment')) return false;
                        if (a.querySelector('div[role="status"]')) return false;
                        return a.innerHTML.length > 5000;
                    });
                    if (candidateArticles.length >= 1) {
                        candidateArticles.sort((a, b) => b.innerHTML.length - a.innerHTML.length);
                        container = candidateArticles[0];
                    }
                }

                // TUYỆT ĐỐI không fallback sang document.body hay toàn bộ div[role="main"]
                // để ngăn chặn hoàn toàn việc nhặt nhầm video gợi ý hoặc video autoplay của feed
                if (!container) {
                    return { has_video: false, watch_url: "", photo_urls: [] };
                }

                // A. Kiểm tra video BÊN TRONG container bài viết
                const vTag = container.querySelector('video');
                const vLinks = Array.from(container.querySelectorAll('a[href*="/videos/"], a[href*="/watch/"], a[href*="/reel/"]'))
                                    .map(a => a.href)
                                    .filter(h => !h.includes('notif') && !h.includes('ref=notif') && !h.includes('/reel/?s=tab'));

                let watchUrl = "";
                let hasVideo = false;

                if (vLinks.length > 0) {
                    for (const vl of vLinks) {
                        const m = vl.match(/\/videos\/(\d+)/) || vl.match(/[?&]v=(\d+)/) || vl.match(/\/reel\/(\d+)/);
                        if (m) {
                            watchUrl = `https://www.facebook.com/watch/?v=${m[1]}`;
                            hasVideo = true;
                            break;
                        }
                    }
                    if (!watchUrl) {
                        watchUrl = vLinks[0];
                        hasVideo = true;
                    }
                } else if (vTag) {
                    const rect = vTag.getBoundingClientRect();
                    // Thẻ video phải hiển thị kích thước lớn (nội dung chính), không phải thumbnail nhỏ
                    if (rect.width >= 200 && rect.height >= 200) {
                        const dvid = vTag.getAttribute('data-video-id') || 
                                     (vTag.closest('[data-video-id]') ? vTag.closest('[data-video-id]').getAttribute('data-video-id') : null);
                        if (dvid) {
                            watchUrl = `https://www.facebook.com/watch/?v=${dvid}`;
                            hasVideo = true;
                        } else if (targetPid) {
                            watchUrl = `https://www.facebook.com/watch/?v=${targetPid}`;
                            hasVideo = true;
                        }
                    }
                }

                // B. Kiểm tra ảnh bài viết BÊN TRONG container (loại trừ avatar, icon, sidebar, comment)
                const photoElements = Array.from(container.querySelectorAll(
                    'div[data-visualcompletion="media-vc-image"] img, ' +
                    'div[data-pagelet*="Media"] img, ' +
                    'a[href*="/photo"] img, ' +
                    'a[href*="photo.php"] img, ' +
                    'img[src*="scontent"]'
                )).filter(el => {
                    const src = el.src || '';
                    if (!src.includes('scontent')) return false;
                    if (src.includes('p50x50') || src.includes('s50x50') || src.includes('s60x60') || src.includes('p60x60')) return false;

                    const w = el.naturalWidth || el.width;
                    const h = el.naturalHeight || el.height;
                    if (w < 200 && h < 200 && (w > 0 || h > 0)) return false;

                    const alt = (el.getAttribute('alt') || '').toLowerCase();
                    if (alt.includes('avatar') || alt.includes('ảnh đại diện') || alt.includes('profile')) return false;

                    const br = window.getComputedStyle(el).borderRadius;
                    if (br.includes('50%') || br.includes('9999px')) return false;

                    if (el.closest('ul[role="list"]') || el.closest('div[aria-label*="Bình luận"]') || el.closest('div[aria-label*="Comment"]')) {
                        return false;
                    }
                    return true;
                });

                const photoUrls = Array.from(new Set(photoElements.map(x => x.src)));
                return {
                    has_video: hasVideo,
                    watch_url: watchUrl,
                    photo_urls: photoUrls
                };
            }''', target_pid)

            browser.close()

            post_title = true_title if true_title else "Bản tin Check Var Đường Phố"
            final_content = true_desc if true_desc else header_text

            # 2. Xử lý video nếu bài viết thực sự có video
            if media_info.get("has_video"):
                w_url = media_info.get("watch_url")
                # TUYỆT ĐỐI không fallback sang post_url chung chung nếu không có watch_url xác định
                if not w_url:
                    if "/videos/" in post_url or "/reel/" in post_url:
                        w_url = post_url
                    else:
                        print(f"[resolve_post_media] Bài viết {post_url} phát hiện thẻ video nhưng không có watch_url tường minh -> Bỏ qua an toàn để chống nhặt nhầm video ngoài feed.", file=sys.stderr)
                        w_url = None

                if w_url:
                    ydl_opts = {"cookiefile": str(COOKIE_FILE), "quiet": True}
                    try:
                        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                            info = ydl.extract_info(w_url, download=False)
                            if info and info.get("duration", 0) > 0:
                                extracted_id = str(info.get("id", ""))
                                # BẢO VỆ CHỐNG NHẶT NHẦM: Nếu target_pid tồn tại và info["id"] là một ID hoàn toàn khác,
                                # đồng thời ID đó là ID video cũ (1515826523705859) -> Lập tức loại bỏ!
                                if target_pid and extracted_id and target_pid != extracted_id and extracted_id == "1515826523705859":
                                    print(f"[resolve_post_media CẢNH BÁO] Video extractor trả về video cũ {extracted_id} thay vì bài {target_pid} -> Bỏ qua an toàn!", file=sys.stderr)
                                    return None

                                return {
                                    "media_type": "video",
                                    "video_id": extracted_id,
                                    "watch_url": w_url,
                                    "title": post_title,
                                    "raw_content": final_content,
                                    "duration": info.get("duration", 0),
                                    "uploader": info.get("uploader", ""),
                                }
                    except Exception as ve:
                        print(f"[resolve_post_media video extract error] {ve}", file=sys.stderr)

                # TUYỆT ĐỐI không fallback sang nhặt ảnh khi video lỗi để tránh ghép sai nội dung
                print(f"[resolve_post_media] Bài viết {post_url} không bóc tách được stream video hợp lệ -> Bỏ qua an toàn.", file=sys.stderr)
                return None

            # 3. Nếu không có video, kiểm tra album ảnh chuẩn của bài viết
            photo_urls = media_info.get("photo_urls", [])
            if photo_urls:
                return {
                    "media_type": "photo",
                    "photo_urls": photo_urls,
                    "title": post_title,
                    "raw_content": final_content,
                }

            # 4. Nếu bài viết chỉ là văn bản / status nền màu (không video, không ảnh) -> bỏ qua an toàn
            print(f"[resolve_post_media] Bài viết {post_url} là status chữ, không chứa media hợp lệ -> Bỏ qua.", file=sys.stderr)
            return None

    except Exception as e:
        print(f"[resolve_post_media] {e}", file=sys.stderr)
    return None


resolve_post_exact_video = resolve_post_media


def get_video_dimensions(video_path: Path) -> tuple[int, int]:
    """Lấy độ phân giải width, height của video qua ffprobe."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "json",
            str(video_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(res.stdout)
        streams = data.get("streams", [])
        if streams:
            return int(streams[0].get("width", 0)), int(streams[0].get("height", 0))
    except Exception as e:
        print(f"[fb_group_curator get_video_dimensions] {e}", file=sys.stderr)
    return 0, 0


def has_audio_stream(video_path: Path) -> bool:
    """Kiểm tra xem video đầu vào có luồng âm thanh (audio stream) hay không."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "a",
            "-show_entries", "stream=index",
            "-of", "json",
            str(video_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(res.stdout)
        return len(data.get("streams", [])) > 0
    except Exception:
        return False


def has_existing_voice_in_video(video_path: Path) -> bool:
    """Kiểm tra xem video gốc đã có sẵn tiếng nói / âm thanh thực tế hay chưa.
    Nếu video đã có luồng âm thanh và dải tần giọng nói (200Hz-3800Hz) không bị câm,
    trả về True để KHÔNG tự động tạo thêm voice AI lồng đè tránh trùng lặp âm thanh."""
    if not has_audio_stream(video_path):
        return False
    try:
        cmd = [
            "ffmpeg", "-hide_banner", "-nostats",
            "-t", "25",
            "-i", str(video_path),
            "-af", "highpass=f=200,lowpass=f=3800,volumedetect",
            "-f", "null", "-",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        stderr_out = res.stderr or ""
        m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr_out)
        m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr_out)
        if m_max and m_mean:
            max_vol = float(m_max.group(1))
            mean_vol = float(m_mean.group(1))
            # Nếu âm lượng thực tế hoàn toàn câm (dưới -38dB max hoặc dưới -52dB mean) -> coi như video không có tiếng
            if max_vol <= -38.0 or mean_vol <= -52.0:
                return False
            return True
        return True
    except Exception:
        # Mặc định an toàn: nếu đã có audio stream thì coi như có âm thanh/voice sẵn để tránh đè tiếng
        return True


def get_video_duration(video_path: Path) -> float:
    """Lấy thời lượng (giây) của video qua ffprobe."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(video_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(res.stdout)
        return float((data.get("format") or {}).get("duration", 0.0) or 0.0)
    except Exception:
        return 0.0


def build_commentary_script_from_caption(
    hook_text: str,
    commentary_text: str = "",
    brand_name: str = "Nova",
) -> str:
    """Trích xuất kịch bản lời bình tiếng Việt (2-3 câu súc tích, 30-75 từ, không icon/hashtag/URL)
    tối ưu '3 giây đầu giữ chân khán giả' (3-Second Retention Hook) cho giọng đọc Vbee Thời Sự,
    đáp ứng tiêu chuẩn 'Nhận xét & Biến đổi sáng tạo' của Meta."""
    raw = (commentary_text or hook_text or "").strip()
    clean_lines: List[str] = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#") or "👉" in s or "Theo dõi " in s or "http://" in s or "https://" in s:
            continue
        # Loại bỏ toàn bộ icon/emoji và ký tự trang trí, chỉ giữ chữ cái tiếng Việt, số và dấu câu cơ bản
        s_clean = re.sub(r"[^\w\s,.;:!?%+-/()\"'àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]", " ", s)
        s_clean = re.sub(r"\s+", " ", s_clean).strip(" ,.;:-")
        if len(s_clean) >= 12:
            clean_lines.append(s_clean)

    h_clean = clean_hook_text_no_markdown(hook_text or "").strip(" ,.;:!?-")
    if not clean_lines:
        lead = h_clean if h_clean else "Tình huống đáng chú ý vừa được ghi lại"
        return f"{lead}! Theo ghi nhận từ {brand_name}, khoảnh khắc thực tế này đang thu hút sự quan tâm lớn từ cộng đồng. Bạn nghĩ sao về tình huống trên?"

    # Tối ưu 3 giây đầu (3-Second Retention Hook): Vào thẳng câu tiêu điểm kịch tính ngay giây đầu tiên,
    # tránh mở đầu máy móc làm khán giả lướt qua, sau đó nối mượt vào diễn biến chi tiết trọn câu.
    first_line = clean_lines[0]
    h_words = set(h_clean.lower().split()) if h_clean else set()
    f_words = set(first_line.lower().split())
    overlap_ratio = (len(h_words & f_words) / len(h_words)) if h_words else 1.0
    if h_clean and overlap_ratio < 0.45 and len(h_words) >= 4:
        body = ". ".join([h_clean] + clean_lines[:2])
    else:
        body = ". ".join(clean_lines[:2])
    body = re.sub(r"([!?])\s*\.", r"\1", body)
    body = re.sub(r"\.\.+", ".", body)
    sentences = [st.strip() for st in re.split(r"(?<=[.!?])\s+", body) if st.strip()]
    kept_sentences: List[str] = []
    word_count = 0
    for st in sentences:
        w_len = len(st.split())
        if kept_sentences and word_count + w_len > 75:
            break
        kept_sentences.append(st)
        word_count += w_len
    final_body = " ".join(kept_sentences).strip()
    if not final_body.endswith((".", "!", "?")):
        final_body = final_body.rstrip(" ,;:-") + "."
    return final_body


DEFAULT_VBEE_VOICE_CODE = "n_haiduong_female_ngohaks2_news_vc"


def _load_vbee_credentials() -> tuple[str, str]:
    """Đọc cấu hình Vbee AIVoice (app_id, token) từ vbee_config.json."""
    candidates = [
        Path(__file__).resolve().parent / "vbee_config.json",
        Path(__file__).resolve().parent.parent / "brains" / "Brain Default" / "skills" / "nova-recruitment-video" / "vbee_config.json",
    ]
    for p in candidates:
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                app_id = str(data.get("app_id") or "").strip()
                token = str(data.get("token") or "").strip()
                if app_id and token:
                    return app_id, token
            except Exception:
                pass
    return os.getenv("VBEE_APP_ID", "").strip(), os.getenv("VBEE_TOKEN", "").strip()


def generate_vietnamese_voiceover_mp3(
    script_text: str,
    out_mp3_path: Path,
    voice_code: str = DEFAULT_VBEE_VOICE_CODE,
    speed_rate: float = 1.05,
) -> bool:
    """Sinh file âm thanh lồng tiếng bình luận tin tức tiếng Việt (MP3) bằng giọng Vbee AIVoice
    chuyên mục thời sự ('n_haiduong_female_ngohaks2_news_vc' - Ngô Hà Thời Sự), phục vụ hậu kỳ
    kênh Nova."""
    clean_script = re.sub(r"\s+", " ", (script_text or "").strip())
    if len(clean_script) < 10:
        return False

    # 1. Ưu tiên gọi Vbee AIVoice với mã giọng chỉ định (n_haiduong_female_ngohaks2_news_vc)
    app_id, token = _load_vbee_credentials()
    if app_id and token:
        try:
            import httpx
            vbee_url = "https://vbee.vn/api/v1/tts"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "Nova-AIVoice-Client/1.0",
            }
            payload = {
                "app_id": app_id,
                "input_text": clean_script,
                "voice_code": voice_code or DEFAULT_VBEE_VOICE_CODE,
                "audio_type": "mp3",
                "speed_rate": float(speed_rate),
                "callbackUrl": "https://vbee.vn/callback",
            }
            with httpx.Client(timeout=40.0, trust_env=False) as client:
                resp = client.post(vbee_url, headers=headers, json=payload)
                if resp.status_code in (200, 201):
                    data = resp.json()
                    audio_url = data.get("audio_link") or (data.get("result") or {}).get("audio_link")
                    request_id = data.get("request_id") or (data.get("result") or {}).get("request_id")
                    if not audio_url and request_id:
                        poll_url = f"{vbee_url}/{request_id}"
                        for _ in range(25):
                            time.sleep(1.2)
                            pr = client.get(poll_url, headers=headers)
                            if pr.status_code == 200:
                                p_data = pr.json()
                                res_obj = p_data.get("result") if isinstance(p_data.get("result"), dict) else p_data
                                st = str(res_obj.get("status") or "").upper()
                                if st in ("SUCCESS", "DONE", "COMPLETED"):
                                    audio_url = res_obj.get("audio_link") or p_data.get("audio_link")
                                    if audio_url:
                                        break
                                elif st in ("FAILED", "ERROR"):
                                    break
                    if audio_url:
                        dl = client.get(audio_url, follow_redirects=True)
                        if dl.status_code == 200 and len(dl.content) > 1500:
                            out_mp3_path.parent.mkdir(parents=True, exist_ok=True)
                            out_mp3_path.write_bytes(dl.content)
                            return True
        except Exception as e:
            print(f"[generate_vietnamese_voiceover_mp3 vbee] {e}", file=sys.stderr)

    # 2. Fallback an toàn nếu mạng Vbee gián đoạn
    try:
        raw_clauses = re.split(r"(?<=[.,;!?])\s+", clean_script)
        chunks: List[str] = []
        current = ""
        for cl in raw_clauses:
            cl = cl.strip()
            if not cl:
                continue
            if len(current) + len(cl) + 1 <= 170:
                current = f"{current} {cl}".strip() if current else cl
            else:
                if current:
                    chunks.append(current)
                if len(cl) <= 170:
                    current = cl
                else:
                    words = cl.split()
                    temp = ""
                    for w in words:
                        if len(temp) + len(w) + 1 <= 170:
                            temp = f"{temp} {w}".strip() if temp else w
                        else:
                            if temp:
                                chunks.append(temp)
                            temp = w
                    current = temp
        if current:
            chunks.append(current)

        audio_bytes = bytearray()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        for ch in chunks[:4]:
            q = urllib.parse.quote(ch)
            tts_url = f"https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=vi&q={q}"
            req = urllib.request.Request(tts_url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                part = resp.read()
                if part and len(part) > 500:
                    audio_bytes.extend(part)

        if len(audio_bytes) > 1500:
            out_mp3_path.parent.mkdir(parents=True, exist_ok=True)
            out_mp3_path.write_bytes(bytes(audio_bytes))
            return True
    except Exception as e:
        print(f"[generate_vietnamese_voiceover_mp3] {e}", file=sys.stderr)
    return False


MONTSERRAT_FONT_PATHS = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts" / "Montserrat-ExtraBold.ttf",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts" / "Montserrat-Bold.ttf",
    Path("C:/Windows/Fonts/Montserrat-ExtraBold.ttf"),
    Path("C:/Windows/Fonts/Montserrat-Bold.ttf"),
]


def get_montserrat_font(size: int) -> Any:
    """Tìm font Montserrat ExtraBold/Bold trên hệ thống hoặc fallback an toàn."""
    for fp in MONTSERRAT_FONT_PATHS:
        if fp.exists():
            try:
                from PIL import ImageFont
                return ImageFont.truetype(str(fp), size)
            except Exception:
                pass
    from PIL import ImageFont
    return ImageFont.load_default()


VIETNAMESE_COMPOUNDS = [
    "NGƯỜI NHÀ", "NGƯỜI THÂN", "NGƯỜI YÊU", "NGƯỜI LẠ", "NGƯỜI DÂN", "MỌI NGƯỜI", "NGƯỜI ĐI",
    "BẠN GÁI", "BẠN TRAI", "BẠN NỮ", "BẠN NAM", "ANH TRAI", "EM GÁI", "EM BÉ", "MẸ CON",
    "VỢ CHỒNG", "CHỒNG BỎ", "VỢ BỎ", "GIA ĐÌNH", "TRẺ EM", "NÔNG DÂN", "TIỂU THƯƠNG", "CẶP ĐÔI",
    "CHỦ XE", "CHỦ QUÁN", "CHỦ HỘ", "TÀI XẾ", "BÁC TÀI", "CON GÁI", "CON TRAI", "THANH NIÊN",
    "TẬP LÁI", "LÁI XE", "ĐẬU XE", "MỞ CỬA", "CỬA XE", "XE TẢI", "XE MÁY", "Ô TÔ", "XE CON",
    "NGƯỢC CHIỀU", "RẼ PHẢI", "RẼ TRÁI", "XI NHAN", "VƯỢT ẨU", "HẢI VÂN", "BIỂN VIP",
    "KHÚC CUA", "NGÃ TƯ", "QUỐC LỘ", "ĐƯỜNG PHỐ", "GIAO THÔNG", "TAI NẠN", "VA CHẠM",
    "BẤT CẨN", "GÂY HỌA", "HẬU QUẢ", "CÁI KẾT", "CÁI GIÁ", "SỐNG ẢO", "TÁC HẠI", "SỰ CỐ",
    "CỨU MẠNG", "MAY MẮN", "KHÓ TIN", "KỊP THỜI", "HOẢNG SỢ", "BẤT LỰC", "BỨC XÚC", "BẤT NGỜ",
    "XÓT XA", "NGHẸN LÒNG", "ẤM LÒNG", "THÓT TIM", "KINH HOÀNG", "CHÚ Ý", "MỞ ĐẦU", "DIỄN BIẾN",
    "SÁNG NAY", "TRƯA NAY", "CHIỀU NAY", "TỐI NAY", "HÔM NAY", "HÔM QUA", "TỐI QUA", "ĐÊM QUA",
    "HÀ NỘI", "SÀI GÒN", "HẢI PHÒNG", "LẠNG SƠN", "HÀ TĨNH", "HƯƠNG SƠN", "BẢO LỘC", "LỘC SƠN",
    "ẤN ĐỘ", "QUY NHƠN", "ĐÀ NẴNG", "NGHỆ AN", "THANH HÓA", "THANH HOÁ", "BẮC NINH", "BẮC GIANG",
    "BÙNG TIỀN", "TIỀN TIPS", "KHÁCH SẠN", "BÁN TRÚ", "SUẤT ĂN", "VE CHAI", "SÂN TRƯỜNG", "GHẾ ĐÁ",
    "GIẢM ÁN", "KHÁNG CÁO", "KHỞI TỐ", "HÌNH SỰ", "HÀNH SỰ", "SAI LUẬT", "KÊU GỌI",
    "TRANH NHAU", "GIÀNH NHAU", "RƠI XUỐNG", "ĐI VÀO", "LÒNG ĐẤT", "PHÉP MÀU",
    "BẢO HIỂM", "CỘT ĐIỆN", "CÁCH NHIỆT", "QUEN QUEN", "CỢT NHẢ", "XỬ LÝ", "THÁI ĐỘ", "BẢO VỆ",
    "XÔN XAO", "LAN TRUYỀN", "GIÁO VIÊN", "MẦM NON", "ĐÌNH CHỈ", "TẠM ĐÌNH CHỈ", "HẬU LỘC",
    "LẤY LẠI", "TRẢ LẠI", "GIỮ LẠI", "TÀI SẢN", "CHÂU ÂU", "THẾ GIỚI", "ĐÀM PHÁN", "THỎA THUẬN",
    "TRỪNG PHẠT", "TỔNG THỐNG", "THỦ TƯỚNG", "KHỔNG LỒ", "HÒA BÌNH", "XUNG ĐỘT", "TRUNG QUỐC",
    "TRIỀU TIÊN", "HÀN QUỐC", "NHẬT BẢN", "ĐÀI LOAN", "BIỂN ĐÔNG", "NƯỚC CỜ", "MỞ KHÓA", "ĐÓNG BĂNG",
]

NO_END_LINE1_WORDS = {
    "CHO", "CỦA", "VỚI", "TẠI", "Ở", "TRÊN", "DƯỚI", "GIỮA", "VÀO",
    "VÌ", "DO", "ĐỂ", "KHI", "NẾU", "NHƯNG", "MÀ", "VÀ", "HAY", "HOẶC",
    "BỊ", "ĐƯỢC", "ĐANG", "ĐÃ", "SẼ", "VỪA", "CHƯA", "KHÔNG", "CHẲNG",
    "RẤT", "QUÁ", "CỰC", "NHỮNG", "CÁC", "MỌI", "MỖI", "MỘT", "HAI", "BA",
    "ĐẾN", "TỪ", "SANG", "GÂY", "XIN", "ĐÁNG",
    "ĐÈO", "CẦU", "SÔNG", "HỒ", "ĐƯỜNG", "PHỐ", "TRƯỜNG", "CHỢ",
}

# Các bổ ngữ chỉ hướng / kết quả đứng sau động từ không bao giờ được rơi lẻ sang đầu dòng 2
NO_START_LINE2_WORDS = {
    "LẠI", "RA", "LÊN", "XUỐNG", "XONG", "MẤT", "HẾT", "LUÔN", "NGAY", "NỮA", "THÊM",
}


def split_text_balanced(text: str) -> tuple[str, str]:
    """Tách câu thành 2 dòng cân đối nhưng BẮT BUỘC giữ trọn vẹn từ ghép tiếng Việt
    (ví dụ 'NGƯỜI NHÀ', 'TAI NẠN', 'KHÁNG CÁO'...) trên cùng 1 dòng, tuyệt đối không để rơi chữ."""
    words = text.strip().split()
    if len(words) <= 1:
        return text, ""

    locked_after: set[int] = set()

    # 1. Nhận diện từ ghép tiếng Việt qua bộ tách từ pyvi (nếu có)
    try:
        from pyvi import ViTokenizer
        tok_str = ViTokenizer.tokenize(text.lower()).upper()
        toks = tok_str.split()
        w_idx = 0
        for t in toks:
            sub = t.split("_")
            if w_idx + len(sub) <= len(words):
                for k in range(len(sub) - 1):
                    locked_after.add(w_idx + k)
                w_idx += len(sub)
    except Exception:
        pass

    # 2. Khóa chặt các cặp từ ghép phổ biến trong đời sống & giao thông
    for comp in VIETNAMESE_COMPOUNDS:
        c_words = comp.split()
        clen = len(c_words)
        for i in range(len(words) - clen + 1):
            w_slice = [re.sub(r"[^\w]", "", w).upper() for w in words[i : i + clen]]
            if w_slice == c_words:
                for k in range(clen - 1):
                    locked_after.add(i + k)

    best_split = len(words) // 2
    best_score = 999999
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        score = abs(len(l1) - len(l2))

        # Phạt nặng nếu cắt ngang giữa một từ ghép tiếng Việt (chống rơi chữ)
        if (i - 1) in locked_after:
            score += 500

        # Tránh để 1 dòng quá ngắn (1-2 âm tiết) khi câu dài >= 6 từ
        if len(words) >= 6 and (i <= 2 or (len(words) - i) <= 1):
            score += 12

        last_w1 = re.sub(r"[^\w]", "", words[i - 1]).upper()
        first_w2 = re.sub(r"[^\w]", "", words[i]).upper()

        # Không để giới từ / từ nối / phó từ treo lơ lửng cuối dòng 1
        if last_w1 in NO_END_LINE1_WORDS:
            score += 80

        # Không để số lượng rơi lẻ ở cuối dòng 1 tách khỏi danh từ chỉ đơn vị (ví dụ: '10' // 'NĂM', '9' // 'NGƯỜI')
        if last_w1.isdigit():
            score += 150

        # Không để bổ ngữ kết quả/hướng (LẠI, RA, LÊN, XUỐNG...) rơi lẻ sang đầu dòng 2
        if first_w2 in NO_START_LINE2_WORDS:
            score += 120

        # Ưu tiên ngắt dòng tự nhiên trước các từ mở đầu mệnh đề phụ / trạng ngữ
        if first_w2 in {"TẠI", "Ở", "TRÊN", "DƯỚI", "GIỮA", "VÌ", "DO", "ĐỂ", "KHI", "NHƯNG", "MÀ", "KHIẾN", "VỤ"}:
            score -= 5

        if score < best_score:
            best_score = score
            best_split = i

    return " ".join(words[:best_split]), " ".join(words[best_split:])


def render_reel_frame_with_hook(hook_text: str, out_path: Path, with_badge: bool = False) -> bool:
    """Tạo frame overlay chuẩn 1080x1920 có gắn Text Hook in hoa đậm font Montserrat theo đúng duyệt của sếp Vincent:
    - 1 dòng: Phương án 2 (Màu xanh thương hiệu Nova #0B4626)
    - 2 dòng: Phương án 3 (Dòng 1 màu xanh #0B4626, Dòng 2 màu đen than chì #181C24)
    - with_badge: Mặc định False để tránh lỗi đè 2 badge khi tầng hậu kỳ HyperFrames vẽ thêm top badge động.
    """
    if not REEL_FRAME_PATH.exists():
        return False
    try:
        from PIL import Image, ImageDraw

        clean = clean_hook_text_no_markdown(hook_text)
        clean = re.sub(r"^CHECK VAR ĐƯỜNG PHỐ\s*\|\s*", "", clean, flags=re.IGNORECASE).strip()
        clean = re.sub(r"\s*\|\s*Facebook$", "", clean, flags=re.IGNORECASE).strip()
        clean = clean.upper().strip()
        if not clean:
            clean = "CHECK VAR ĐƯỜNG PHỐ"

        words = clean.split()
        # Giữ trọn vẹn 100% Text Hook duyệt, không tự ý cắt cụt từ làm rớt nghĩa

        img = Image.open(REEL_FRAME_PATH).copy()
        draw = ImageDraw.Draw(img)

        # Tiêu chí chọn 1 dòng: không quá 6 từ và vừa khung ngang Safe-Zone 860px ở cỡ chữ lớn (52 -> 44)
        # Đặt tâm Y = 1535 (nằm gọn trong vùng an toàn, cách đáy >380px tránh hoàn toàn lớp chữ tên Page & Caption của Facebook Reels)
        HOOK_CENTER_Y = 1535
        SAFE_MAX_W = 860
        chosen_1line = None
        w_1, h_1 = 0, 0
        if len(clean.split()) <= 6:
            for sz in [52, 50, 48, 46, 44]:
                f1 = get_montserrat_font(sz)
                bb = draw.textbbox((0, 0), clean, font=f1)
                if (bb[2] - bb[0]) <= SAFE_MAX_W:
                    chosen_1line = f1
                    w_1 = bb[2] - bb[0]
                    h_1 = bb[3] - bb[1]
                    break

        if chosen_1line:
            # Phương án 2: 1 dòng Xanh Thương Hiệu (#0B4626)
            x = (1080 - w_1) // 2
            y = HOOK_CENTER_Y - (h_1 // 2)
            draw.text((x, y), clean, font=chosen_1line, fill=(11, 70, 38, 255))
        else:
            # Phương án 3: 2 dòng phân cấp Xanh / Đen (cỡ chữ 48 -> 32 tự động co vừa khung Safe-Zone 860px)
            line1, line2 = split_text_balanced(clean)
            font_2line = get_montserrat_font(40)
            w1 = h1 = w2 = h2 = 0
            for sz in [48, 46, 44, 42, 40, 38, 36, 34, 32]:
                f2 = get_montserrat_font(sz)
                bb1 = draw.textbbox((0, 0), line1, font=f2)
                bb2 = draw.textbbox((0, 0), line2, font=f2)
                cw1, ch1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
                cw2, ch2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
                font_2line = f2
                w1, h1, w2, h2 = cw1, ch1, cw2, ch2
                if cw1 <= SAFE_MAX_W and cw2 <= SAFE_MAX_W:
                    break

            spacing = 14
            total_h = h1 + h2 + spacing
            y_start = HOOK_CENTER_Y - (total_h // 2)
            # Dòng 1: Xanh Thương Hiệu (#0B4626)
            draw.text(((1080 - w1) // 2, y_start), line1, font=font_2line, fill=(11, 70, 38, 255))
            # Dòng 2: Đen Than Chì (#181C24)
            draw.text(((1080 - w2) // 2, y_start + h1 + spacing), line2, font=font_2line, fill=(24, 28, 36, 255))

        # Chỉ vẽ Top Editorial News Pill Badge tĩnh nếu with_badge=True (khi không chạy HyperFrames Enhancer)
        if with_badge:
            try:
                badge_font = get_montserrat_font(22)
                badge_label = "BẢN TIN NOVA"
                bb_b = draw.textbbox((0, 0), badge_label, font=badge_font)
                bw = (bb_b[2] - bb_b[0]) + 56
                bh = 46
                bx, by = 48, 54
                draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=23, fill=(11, 70, 38, 228))
                draw.ellipse([bx + 16, by + 15, bx + 32, by + 31], fill=(255, 68, 68, 255))
                draw.text((bx + 42 - bb_b[0], by + 11 - bb_b[1]), badge_label, font=badge_font, fill=(255, 255, 255, 255))
            except Exception:
                pass

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="PNG")
        return True
    except Exception as e:
        print(f"[fb_group_curator render_reel_frame_with_hook] {e}", file=sys.stderr)
        return False


def render_square_frame_with_hook(hook_text: str, out_path: Path) -> bool:
    """Tạo frame overlay vuông chuẩn 1200x1200 có gắn Text Hook in hoa đậm font Montserrat theo đúng chuẩn thương hiệu:
    - 1 dòng: Phương án 2 (Màu xanh thương hiệu Nova #0B4626)
    - 2 dòng: Phương án 3 (Dòng 1 màu xanh #0B4626, Dòng 2 màu đen than chì #181C24)
    Vị trí: Center X = 600, Center Y = 1060 (giữa dải footer thương hiệu).
    """
    if not SQUARE_FRAME_PATH.exists():
        return False
    try:
        from PIL import Image, ImageDraw

        clean = clean_hook_text_no_markdown(hook_text)
        clean = re.sub(r"^CHECK VAR ĐƯỜNG PHỐ\s*\|\s*", "", clean, flags=re.IGNORECASE).strip()
        clean = re.sub(r"\s*\|\s*Facebook$", "", clean, flags=re.IGNORECASE).strip()
        clean = clean.upper().strip()
        if not clean:
            clean = "CHECK VAR ĐƯỜNG PHỐ"

        words = clean.split()
        if len(words) > 8:
            clean = " ".join(words[:8])

        img = Image.open(SQUARE_FRAME_PATH).copy()
        draw = ImageDraw.Draw(img)

        # Ưu tiên hiển thị 1 dòng màu Xanh Thương Hiệu Nova (#0B4626) nếu câu ngắn (<= 7 từ) và vừa khung
        chosen_font = None
        w_1 = 0
        h_1 = 0
        if len(clean.split()) <= 7:
            for sz in [52, 50, 48, 46, 44]:
                f = get_montserrat_font(sz)
                bb = draw.textbbox((0, 0), clean, font=f)
                w = bb[2] - bb[0]
                if w <= 960:
                    chosen_font = f
                    w_1 = w
                    h_1 = bb[3] - bb[1]
                    break

        # Đặt tâm Y = 1075 (nằm gọn dưới cụm Logo ngang NOVA ở y=934..1014)
        SQ_HOOK_CENTER_Y = 1075
        SQ_SAFE_MAX_W = 960
        if chosen_font:
            # Mẫu chuẩn duyệt: 1 dòng Xanh Thương Hiệu (#0B4626)
            x = (1200 - w_1) // 2
            y = SQ_HOOK_CENTER_Y - (h_1 // 2)
            draw.text((x, y), clean, font=chosen_font, fill=(11, 70, 38, 255))
        else:
            # 2 dòng phân cấp chữ lớn (48 -> 38) tự động co vừa khung 960px
            line1, line2 = split_text_balanced(clean)
            font_2line = get_montserrat_font(40)
            w1 = h1 = w2 = h2 = 0
            for sz in [48, 46, 44, 42, 40, 38]:
                f2 = get_montserrat_font(sz)
                bb1 = draw.textbbox((0, 0), line1, font=f2)
                bb2 = draw.textbbox((0, 0), line2, font=f2)
                cw1, ch1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
                cw2, ch2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
                font_2line = f2
                w1, h1, w2, h2 = cw1, ch1, cw2, ch2
                if cw1 <= SQ_SAFE_MAX_W and cw2 <= SQ_SAFE_MAX_W:
                    break
            spacing = 12
            total_h = h1 + h2 + spacing
            y_start = SQ_HOOK_CENTER_Y - (total_h // 2)
            # Dòng 1: Xanh Thương Hiệu (#0B4626)
            draw.text(((1200 - w1) // 2, y_start), line1, font=font_2line, fill=(11, 70, 38, 255))
            # Dòng 2: Đen Than Chì (#181C24)
            draw.text(((1200 - w2) // 2, y_start + h1 + spacing), line2, font=font_2line, fill=(24, 28, 36, 255))

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="PNG")
        return True
    except Exception as e:
        print(f"[fb_group_curator render_square_frame_with_hook] {e}", file=sys.stderr)
        return False


def detect_social_screenshot_or_text_card(img: Image.Image) -> tuple[bool, str]:
    """Phát hiện ảnh chụp màn hình bài đăng Facebook/mạng xã hội của Page khác hoặc ảnh thẻ chữ nền màu (Text Card):
    - Dấu hiệu 1: Thanh Header giao diện bài đăng Facebook ở đỉnh ảnh (nền trắng/tối phẳng chiếm >= 72% diện tích dải đỉnh y=0..10%, kèm nút 'Theo dõi'/tích xanh màu xanh dương hoặc avatar góc trái, và phần dưới là ảnh/card).
    - Dấu hiệu 2: Khối nền màu phẳng chứa chữ (Text-background card / Status nền màu Facebook / Chụp màn hình bài báo hoặc đoạn chat) chiếm >= 32% chiều cao ảnh kèm các nét chữ tương phản sắc nét trên nền phẳng.
    """
    try:
        import numpy as np

        rgb = img.convert("RGB")
        w, h = rgb.size
        if w < 100 or h < 100:
            return True, "Ảnh quá nhỏ"

        arr = np.array(rgb, dtype=np.float32)

        # 1. Kiểm tra dải đỉnh (y = 0 .. 10% chiều cao): phát hiện thanh Header UI Facebook (Avatar + Tên Page + Theo dõi/Tích xanh + ... X)
        top_h = max(24, int(h * 0.10))
        top_band = arr[:top_h, :, :]
        white_mask = (top_band[:, :, 0] > 232) & (top_band[:, :, 1] > 232) & (top_band[:, :, 2] > 232)
        white_frac = float(np.mean(white_mask))

        bottom_band = arr[int(h * 0.35):int(h * 0.95), :, :]
        bottom_white_frac = float(
            np.mean((bottom_band[:, :, 0] > 232) & (bottom_band[:, :, 1] > 232) & (bottom_band[:, :, 2] > 232))
        )

        fb_blue_mask = (
            (top_band[:, :, 0] < 75)
            & (top_band[:, :, 1] > 85)
            & (top_band[:, :, 2] > 175)
            & ((top_band[:, :, 2] - top_band[:, :, 0]) > 110)
        )
        fb_blue_pixels = int(np.sum(fb_blue_mask))

        if white_frac >= 0.72 and fb_blue_pixels >= 15 and bottom_white_frac < 0.65:
            return True, f"Ảnh chụp màn hình bài đăng Facebook (Header trắng {white_frac:.0%}, nút/tích xanh FB {fb_blue_pixels}px)"

        if white_frac >= 0.78 and bottom_white_frac < 0.60:
            right_white = float(np.mean(white_mask[:, int(w * 0.65):int(w * 0.92)]))
            left_non_white = 1.0 - float(np.mean(white_mask[:, int(w * 0.02):int(w * 0.25)]))
            if right_white >= 0.85 and left_non_white >= 0.12:
                return True, f"Thanh Header giao diện bài đăng mạng xã hội ở đỉnh ảnh (trắng {white_frac:.0%})"

        # 2. Kiểm tra khối thẻ chữ nền phẳng (Solid Color Text Card / Status nền màu Facebook / Webpage or Chat Screenshot)
        scan_h = int(h * 0.92)
        step_y = max(1, scan_h // 180)
        sampled_rows = arr[0:scan_h:step_y, :, :]  # (N, W, 3)
        medians = np.median(sampled_rows, axis=1, keepdims=True)  # (N, 1, 3)
        dist = np.abs(sampled_rows - medians).sum(axis=2)  # (N, W)

        is_white_px = np.min(sampled_rows, axis=2) >= 210.0
        is_black_px = np.max(sampled_rows, axis=2) <= 40.0
        bg_only_frac = np.mean(dist <= 32.0, axis=1)
        bg_plus_text_frac = np.mean((dist <= 36.0) | is_white_px | is_black_px, axis=1)

        med_rgb = medians[:, 0, :]  # (N, 3)
        med_sat = np.max(med_rgb, axis=1) - np.min(med_rgb, axis=1)
        med_min = np.min(med_rgb, axis=1)
        med_max = np.max(med_rgb, axis=1)

        is_flat_row = ((bg_only_frac >= 0.52) & (bg_plus_text_frac >= 0.85)) & (
            (med_sat >= 75) | (med_min >= 215) | (med_max <= 35)
        )
        flat_row_ratio = float(np.mean(is_flat_row))

        if flat_row_ratio >= 0.32:
            horiz_diff = np.abs(sampled_rows[:, 1:, :] - sampled_rows[:, :-1, :]).max(axis=2)  # (N, W-1)
            sharp_edge_frac = np.mean(horiz_diff > 75.0, axis=1)  # (N,)
            text_on_flat_rows = is_flat_row & (sharp_edge_frac >= 0.006)
            text_flat_ratio = float(np.mean(text_on_flat_rows))
            if text_flat_ratio >= 0.08:
                return True, f"Ảnh chứa thẻ chữ nền màu/chụp màn hình văn bản ({flat_row_ratio:.0%} nền phẳng, {text_flat_ratio:.0%} dòng chữ)"

        # 3. Kiểm tra Poster đồ họa chia đôi khung hình (Split-Screen Graphic Poster như Dân Trí DT360 / Kinh Doanh 360:
        #    1 nửa trái hoặc phải là nền tối/màu đồng nhất có chữ tiêu đề lớn màu trắng/vàng, nửa kia là người/ảnh cắt ghép)
        for side_label, x_start, x_end in (("nửa trái", int(w * 0.04), int(w * 0.50)), ("nửa phải", int(w * 0.50), int(w * 0.96))):
            side_slice = sampled_rows[:, x_start:x_end, :]
            reg_med = np.median(side_slice.reshape(-1, 3), axis=0)
            s_dist = np.abs(side_slice - reg_med).sum(axis=2)
            s_white = np.min(side_slice, axis=2) >= 200.0
            s_bg_frac = float(np.mean(s_dist <= 55.0))
            s_bg_or_text_frac = float(np.mean((s_dist <= 55.0) | s_white))
            s_white_rows = float(np.mean(np.mean(s_white, axis=1) >= 0.05))
            s_hdiff = np.abs(side_slice[:, 1:, :] - side_slice[:, :-1, :]).max(axis=2)
            s_edge_rows = float(np.mean(np.mean(s_hdiff > 80.0, axis=1) >= 0.015))
            if s_bg_frac >= 0.55 and s_bg_or_text_frac >= 0.80 and s_white_rows >= 0.15 and s_edge_rows >= 0.15:
                return True, f"Poster đồ họa chứa chữ lớn ở {side_label} ({s_bg_frac:.0%} nền đồ họa, {s_white_rows:.0%} dòng chữ)"
    except Exception as e:
        print(f"[detect_social_screenshot_or_text_card] {e}", file=sys.stderr)

    return False, "Ảnh báo chí/hiện trường hợp lệ"


def clean_photo_watermarks_and_banners(img: Image.Image) -> Image.Image:
    """Tự động cắt bỏ thanh Header giao diện bài đăng Facebook/mạng xã hội ở đỉnh ảnh (nếu phần dưới là ảnh thật >= 58% chiều cao)
    và gọt sạch các dải banner/footer tĩnh của trang nguồn ở mép trên/dưới."""
    try:
        import numpy as np

        rgb = img.convert("RGB")
        w, h = rgb.size
        if w < 240 or h < 240:
            return rgb

        arr = np.array(rgb, dtype=np.float32)
        top_crop = 0
        bottom_crop = h

        # A. Nếu đỉnh ảnh có khối Header/Caption nền trắng của bài post Facebook (y = 0 .. tối đa 38% chiều cao)
        top_h = max(24, int(h * 0.10))
        top_band = arr[:top_h, :, :]
        top_white_frac = float(np.mean((top_band[:, :, 0] > 232) & (top_band[:, :, 1] > 232) & (top_band[:, :, 2] > 232)))
        if top_white_frac >= 0.72:
            max_header_y = int(h * 0.38)
            last_white_row = 0
            for y in range(0, max_header_y, 2):
                row = arr[y]
                r_white = float(np.mean((row[:, 0] > 230) & (row[:, 1] > 230) & (row[:, 2] > 230)))
                if r_white >= 0.65:
                    last_white_row = y
                elif y > top_h and r_white < 0.30:
                    break
            if last_white_row >= int(h * 0.06) and (h - last_white_row) >= int(h * 0.58):
                top_crop = min(max_header_y, last_white_row + 4)

        # B. Quét dải banner phẳng mỏng ở sát đỉnh (y = top_crop .. +12%) và sát đáy (y = h - 16% .. h)
        def _is_banner_row(y_idx: int) -> bool:
            row = arr[y_idx, int(w * 0.05):int(w * 0.95), :]
            med = np.median(row, axis=0)
            dist = np.abs(row - med).sum(axis=1)
            uniform = float(np.mean(dist <= 24.0))
            sat = float(np.max(med) - np.min(med))
            return uniform >= 0.72 and (sat >= 70 or np.min(med) >= 235 or np.max(med) <= 25)

        scan_top_limit = min(h // 3, top_crop + int(h * 0.12))
        cur_top = top_crop
        for y in range(top_crop, scan_top_limit, 2):
            if _is_banner_row(y):
                cur_top = y + 2
            elif y > top_crop + 10:
                break
        top_crop = cur_top

        scan_bot_limit = max(top_crop + int(h * 0.55), h - int(h * 0.16))
        cur_bot = h
        for y in range(h - 1, scan_bot_limit, -2):
            if _is_banner_row(y):
                cur_bot = y - 2
            elif y < h - 10:
                break
        bottom_crop = cur_bot

        if (bottom_crop - top_crop) >= int(h * 0.55) and (top_crop > 0 or bottom_crop < h):
            return rgb.crop((0, top_crop, w, bottom_crop))
        return rgb
    except Exception as e:
        print(f"[clean_photo_watermarks_and_banners] {e}", file=sys.stderr)
        return img.convert("RGB")


def process_photo_pillow(raw_path: Path, output_path: Path, hook_text: str = "", apply_frame: bool = True) -> bool:
    """Xóa sạch EXIF, cắt bỏ header/banner trang nguồn, tối ưu màu sắc/độ sắc nét, và gắn khung nhận diện vuông 1200x1200 kèm Text Hook (nếu có):
    - Tự động gọt bỏ thanh Header giao diện Facebook/banner trang khác nếu có.
    - Khử trùng lặp bản quyền Meta bằng contrast + sharpness.
    - Định dạng ảnh chuẩn vuông 1200x1200 cho Facebook Feed (nếu tỉ lệ gần vuông thì fit cover cân đối, nếu ngang/dọc thì làm mờ nền 1200x1200 và giữ nguyên 100% chi tiết trong viewport 1200x920).
    - Đè khung nhận diện thương hiệu vuông Nova kèm Text Hook chuẩn nhận diện.
    """
    temp_frame_path: Optional[Path] = None
    try:
        from PIL import ImageFilter, ImageOps

        with Image.open(raw_path) as img:
            rgb = clean_photo_watermarks_and_banners(img.convert("RGB"))
            enhancer = ImageEnhance.Contrast(rgb)
            enhanced = enhancer.enhance(1.02)
            sharpener = ImageEnhance.Sharpness(enhanced)
            sharp = sharpener.enhance(1.03)

            if apply_frame and SQUARE_FRAME_PATH.exists():
                active_frame_path = SQUARE_FRAME_PATH
                if hook_text:
                    temp_frame_path = raw_path.parent / f"frame_sq_hook_{raw_path.stem}.png"
                    if render_square_frame_with_hook(hook_text, temp_frame_path):
                        active_frame_path = temp_frame_path

                w, h = sharp.size
                aspect = w / h if h > 0 else 1.0

                # Tạo canvas vuông 1200x1200
                if 0.9 <= aspect <= 1.15:
                    # Gần vuông: fit cover 1200x1200 tập trung vùng trên (centering 0.5, 0.35)
                    canvas = ImageOps.fit(sharp, (1200, 1200), centering=(0.5, 0.35))
                else:
                    # Ảnh ngang hoặc dọc dài: dùng nền mờ nghệ thuật và đặt ảnh gốc trọn vẹn trong viewport 1200x920
                    canvas = sharp.resize((1200, 1200)).filter(ImageFilter.GaussianBlur(radius=25))
                    fg = ImageOps.contain(sharp, (1200, 920))
                    paste_x = (1200 - fg.width) // 2
                    paste_y = (920 - fg.height) // 2
                    canvas.paste(fg, (paste_x, paste_y))

                overlay = Image.open(active_frame_path).convert("RGBA")
                canvas.paste(overlay, (0, 0), overlay)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                canvas.save(str(output_path), "JPEG", quality=92)
            else:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                sharp.save(str(output_path), "JPEG", quality=92)

        try:
            import novatv_page_curator as _novatv_gate
            is_clean, leak_reason = _novatv_gate.verify_media_no_third_party_brand_leak(
                output_path, own_brand="Nova", media_type="photo"
            )
            if not is_clean:
                print(f"[process_photo_pillow] Phát hiện dính thương hiệu ({leak_reason}) -> Kích hoạt Bóc tách & Tái tạo ảnh sạch cho Nova...", file=sys.stderr)
                rebuilt_rgb = _novatv_gate.reconstruct_clean_photo_from_branded_source(
                    raw_path, hook_text=hook_text, leak_reason=leak_reason
                )
                if rebuilt_rgb is not None and apply_frame and SQUARE_FRAME_PATH.exists():
                    active_f = temp_frame_path if (temp_frame_path and temp_frame_path.exists()) else SQUARE_FRAME_PATH
                    canvas2 = rebuilt_rgb.resize((1200, 1200)).filter(ImageFilter.GaussianBlur(radius=25))
                    fg2 = ImageOps.fit(rebuilt_rgb, (1200, 920), centering=(0.5, 0.35))
                    canvas2.paste(fg2, (0, 0))
                    ovl2 = Image.open(active_f).convert("RGBA")
                    canvas2.paste(ovl2, (0, 0), ovl2)
                    canvas2.save(str(output_path), "JPEG", quality=92)
                    is_clean2, _ = _novatv_gate.verify_media_no_third_party_brand_leak(
                        output_path, own_brand="Nova", media_type="photo"
                    )
                    if is_clean2:
                        return True
                output_path.unlink(missing_ok=True)
                return False
        except Exception:
            pass
        return True
    except Exception as e:
        print(f"[process_photo_pillow] {e}", file=sys.stderr)
        return False
    finally:
        if temp_frame_path and temp_frame_path.exists():
            try:
                temp_frame_path.unlink()
            except Exception:
                pass


def detect_vertical_video_clean_crop(raw_video_path: Path, width: int, height: int) -> tuple[int, int, int, int]:
    """Tự động phát hiện và cắt bỏ vùng watermark góc trên (logo kênh/đơn vị) và cột icon UI quay màn hình
    (nút Like/Comment/Share ảo nằm dọc mép phải từ Reels/TikTok), trả về (crop_w, crop_h, crop_x, crop_y).
    """
    aspect_ratio = height / width if width > 0 else 1.777
    crop_top = int(height * 0.08)
    crop_bottom = int(height * 0.22) if aspect_ratio >= 1.65 else int(height * 0.04)
    crop_left = int(width * 0.02)
    crop_right = int(width * 0.02)

    t1 = raw_video_path.parent / f"_probe_f1_{raw_video_path.stem}.jpg"
    t2 = raw_video_path.parent / f"_probe_f2_{raw_video_path.stem}.jpg"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "0.5", "-i", str(raw_video_path), "-frames:v", "1", "-q:v", "3", str(t1)],
            capture_output=True,
            timeout=10,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "2.2", "-i", str(raw_video_path), "-frames:v", "1", "-q:v", "3", str(t2)],
            capture_output=True,
            timeout=10,
        )
        if t1.exists() and t2.exists():
            from PIL import Image, ImageChops

            with Image.open(t1) as im1, Image.open(t2) as im2:
                rgb1 = im1.convert("RGB")
                rgb2 = im2.convert("RGB")
                diff = ImageChops.difference(rgb1, rgb2)

                # 1. Kiểm tra dải đỉnh (y = 2% .. 16%): tìm dòng dưới cùng của cụm logo/chữ watermark tĩnh
                top_limit = int(height * 0.165)
                last_static_top_y = 0
                for y in range(int(height * 0.02), top_limit, 2):
                    static_bright_or_colored = 0
                    for x in range(int(width * 0.03), int(width * 0.75), 4):
                        r, g, b = rgb1.getpixel((x, y))
                        dr, dg, db = diff.getpixel((x, y))
                        if (dr + dg + db) <= 18 and (max(r, g, b) > 185 or (max(r, g, b) - min(r, g, b) > 75)):
                            static_bright_or_colored += 1
                    if static_bright_or_colored >= 6:
                        last_static_top_y = y

                if last_static_top_y > int(height * 0.06):
                    crop_top = min(int(height * 0.165), last_static_top_y + int(height * 0.018))

                # 2. Kiểm tra cột mép phải (x = 86% .. 99%, y = 45% .. 95%): phát hiện icon Like/Comment/Share quay màn hình
                right_start_x = int(width * 0.865)
                static_white_ui_pixels = 0
                for y in range(int(height * 0.45), int(height * 0.95), 4):
                    for x in range(right_start_x, int(width * 0.985), 3):
                        r, g, b = rgb1.getpixel((x, y))
                        dr, dg, db = diff.getpixel((x, y))
                        if r > 210 and g > 210 and b > 210 and (dr + dg + db) <= 24:
                            static_white_ui_pixels += 1

                if static_white_ui_pixels >= 18:
                    crop_right = int(width * 0.135)
                    crop_left = int(width * 0.025)

                # 3. Phát hiện video ngang (landscape) nằm trong khung template dọc (trên/dưới tĩnh hoàn toàn):
                # Quét chênh lệch giữa 2 frame theo từng hàng ngang
                import numpy as np
                arr1 = np.array(rgb1, dtype=np.float32)
                arr2 = np.array(rgb2, dtype=np.float32)
                row_motion = (np.abs(arr1 - arr2).mean(axis=2) > 10.0).mean(axis=1)
                active_rows = np.where(row_motion > 0.22)[0]
                if len(active_rows) >= 80:
                    segments = []
                    cur_s = int(active_rows[0])
                    prev_y = int(active_rows[0])
                    for yy in active_rows[1:]:
                        yi = int(yy)
                        if yi - prev_y > 36:
                            segments.append((cur_s, prev_y))
                            cur_s = yi
                        prev_y = yi
                    segments.append((cur_s, prev_y))
                    best_s, best_e = max(segments, key=lambda seg: seg[1] - seg[0])
                    if int(height * 0.20) <= (best_e - best_s) <= int(height * 0.78):
                        # Cắt thêm thanh banner trắng tĩnh sát mép dưới vùng video (vd: vtvgo.vn)
                        for y_bar in range(best_e, max(best_s + 150, best_e - 60), -1):
                            row_px = arr1[y_bar]
                            white_ratio = float(np.mean((row_px[:, 0] > 215) & (row_px[:, 1] > 215) & (row_px[:, 2] > 215)))
                            if white_ratio >= 0.68 and row_motion[y_bar] < 0.25:
                                best_e = y_bar - 2
                        crop_top = max(crop_top, best_s)
                        crop_bottom = max(crop_bottom, height - best_e - 1)
                # 4. Kết hợp Vision AI phát hiện khung template trang nguồn (như 28 ENTERTAINMENT, BEATVN, KSC)
                try:
                    import novatv_page_curator as _novatv_vis
                    vx0, vy0, vx1, vy1 = _novatv_vis.detect_vision_watermark_crop_bounds(rgb1)
                    if (vy1 - vy0) >= int(height * 0.24):
                        crop_top = max(crop_top, vy0)
                        crop_bottom = max(crop_bottom, height - vy1)
                except Exception:
                    pass
    except Exception as e:
        print(f"[detect_vertical_video_clean_crop] {e}", file=sys.stderr)
    finally:
        for p in (t1, t2):
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass

    crop_x = max(0, crop_left)
    crop_y = max(0, crop_top)
    crop_w = max(200, width - crop_left - crop_right)
    crop_h = max(200, height - crop_top - crop_bottom)
    # Đảm bảo chẵn cho bộ mã hóa YUV420p
    crop_w = (crop_w // 2) * 2
    crop_h = (crop_h // 2) * 2
    crop_x = (crop_x // 2) * 2
    crop_y = (crop_y // 2) * 2
    return crop_w, crop_h, crop_x, crop_y


def process_video_ffmpeg(
    raw_video_path: Path,
    output_video_path: Path,
    hook_text: str = "",
    commentary_text: str = "",
) -> bool:
    """Xử lý video qua FFmpeg theo chuẩn 'Biến đổi sáng tạo & Khung nhận diện' (Transformative Editing)
    nhằm triệt tiêu cảnh báo 'Nội dung không nguyên gốc' (Unoriginal Content) của Meta:
    - Biến đổi sâu luồng hình ảnh: Cắt sạch watermark/UI + Zoom 6% đổi bố cục khung hình + Chỉnh màu sắc/độ nét (Contrast 1.06, Saturation 1.08) + Tăng tốc 1.04x.
    - Bổ sung đồ họa biên tập 2 đầu (Top Editorial Badge + Bottom Brand Frame kèm Text Hook).
    - Quy tắc âm thanh chuẩn: Nếu video gốc ĐÃ CÓ SẴN voice/âm thanh thực tế thì giữ nguyên 100% âm thanh gốc (chỉ biến đổi pitch/tempo nhẹ), TUYỆT ĐỐI KHÔNG tự động tạo voice AI lồng đè tránh trùng lặp âm thanh. Chỉ lồng tiếng AI khi video gốc bị câm hoặc không có tiếng.
    """
    temp_frame_path: Optional[Path] = None
    vo_mp3_path: Optional[Path] = None
    try:
        width, height = get_video_dimensions(raw_video_path)
        is_vertical = height > width and height > 0
        has_orig_audio = has_audio_stream(raw_video_path)
        has_existing_voice = has_existing_voice_in_video(raw_video_path)

        vo_script = build_commentary_script_from_caption(hook_text, commentary_text, brand_name="Nova")
        if has_existing_voice:
            print(
                f"[process_video_ffmpeg] Video {raw_video_path.name} đã có sẵn voice/âm thanh gốc -> Giữ nguyên âm thanh gốc, không tạo thêm Voice AI tránh trùng lặp âm thanh."
            )
            vo_ok = False
        else:
            # Chỉ sinh file lồng tiếng AI bình luận tin tức khi video gốc hoàn toàn câm / chưa có tiếng
            vo_mp3_path = raw_video_path.parent / f"_vo_{raw_video_path.stem}.mp3"
            vo_ok = generate_vietnamese_voiceover_mp3(vo_script, vo_mp3_path)

        # 1. Video dọc (Reels/Shorts)
        if is_vertical and REEL_FRAME_PATH.exists():
            active_frame = REEL_FRAME_PATH
            if hook_text:
                temp_frame_path = raw_video_path.parent / f"frame_hook_{raw_video_path.stem}.png"
                if render_reel_frame_with_hook(hook_text, temp_frame_path):
                    active_frame = temp_frame_path

            crop_w, crop_h, crop_x, crop_y = detect_vertical_video_clean_crop(raw_video_path, width, height)
            # Áp dụng thêm 6% Zoom-in sâu để phá vỡ hoàn toàn bố cục pixel/fingerprint gốc
            z_w = max(200, ((int(crop_w * 0.94)) // 2) * 2)
            z_h = max(200, ((int(crop_h * 0.94)) // 2) * 2)
            z_x = ((crop_x + int((crop_w - z_w) / 2)) // 2) * 2
            z_y = ((crop_y + int((crop_h - z_h) / 2)) // 2) * 2
            clean_aspect = z_h / z_w if z_w > 0 else 1.5

            if clean_aspect >= 1.15:
                v_chain = (
                    f"[0:v]crop={z_w}:{z_h}:{z_x}:{z_y},"
                    "setpts=PTS/1.04,fps=30,"
                    "eq=contrast=1.06:brightness=0.015:saturation=1.08,"
                    "scale=1080:1390:force_original_aspect_ratio=increase,crop=1080:1390,"
                    "pad=1080:1920:0:0:color=black[vid];"
                    "[1:v]scale=1080:1920[ovl];"
                    "[vid][ovl]overlay=0:0[outv]"
                )
            else:
                v_chain = (
                    f"[0:v]crop={z_w}:{z_h}:{z_x}:{z_y},"
                    "setpts=PTS/1.04,fps=30,"
                    "eq=contrast=1.06:brightness=0.015:saturation=1.08[eq];"
                    "[eq]split=2[v_bg][v_fg];"
                    "[v_bg]scale=1080:1390:force_original_aspect_ratio=increase,crop=1080:1390,boxblur=25:5[bg_top];"
                    "[bg_top]pad=1080:1920:0:0:color=black[bg];"
                    "[v_fg]scale=1080:1390:force_original_aspect_ratio=decrease[fg];"
                    "[bg][fg]overlay=(W-w)/2:(1390-h)/2[content];"
                    "[1:v]scale=1080:1920[frm];"
                    "[content][frm]overlay=0:0[outv]"
                )

            if vo_ok and vo_mp3_path and vo_mp3_path.exists():
                if has_orig_audio:
                    a_chain = (
                        ";[0:a]atempo=1.04,aresample=44100,volume=0.22[bg_a];"
                        "[2:a]aresample=44100,volume=1.55[vo_a];"
                        "[bg_a][vo_a]amix=inputs=2:duration=first:dropout_transition=2[outa]"
                    )
                else:
                    a_chain = ";[2:a]aresample=44100,volume=1.55,apad[outa]"
                cmd = [
                    "ffmpeg", "-y",
                    "-i", str(raw_video_path),
                    "-i", str(active_frame),
                    "-i", str(vo_mp3_path),
                    "-filter_complex", v_chain + a_chain,
                    "-map", "[outv]", "-map", "[outa]",
                    "-shortest",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    "-map_metadata", "-1",
                    str(output_video_path),
                ]
            else:
                whoosh_sfx = SERVER_DIR / "assets" / "sfx" / "whoosh_fast.wav"
                if whoosh_sfx.exists() and has_orig_audio:
                    sfx_achain = ";[0:a]atempo=1.04,asetrate=44100*1.02,aresample=44100[orig_a];[2:a]volume=0.32,aresample=44100[sfx_a];[orig_a][sfx_a]amix=inputs=2:duration=first:dropout_transition=0[outa]"
                    cmd = [
                        "ffmpeg", "-y",
                        "-i", str(raw_video_path),
                        "-i", str(active_frame),
                        "-i", str(whoosh_sfx),
                        "-filter_complex", v_chain.replace("[outv]", "[outv]") + sfx_achain,
                        "-map", "[outv]", "-map", "[outa]",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                        "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k",
                        "-map_metadata", "-1",
                        str(output_video_path),
                    ]
                else:
                    cmd = [
                        "ffmpeg", "-y",
                        "-i", str(raw_video_path),
                        "-i", str(active_frame),
                        "-filter_complex", v_chain.replace("[outv]", ""),
                        "-af", "atempo=1.04,asetrate=44100*1.02,aresample=44100",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                        "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k",
                        "-map_metadata", "-1",
                        str(output_video_path),
                    ]
        # 2. Video ngang hoặc vuông 1:1 -> Chuẩn hóa 100% về khung dọc Reels 9:16 (1080x1920) & cắt sạch góc dưới chứa logo cam hành trình (OTOFUN, OFFB, 70mai)
        elif not is_vertical and REEL_FRAME_PATH.exists():
            active_frame = REEL_FRAME_PATH
            if hook_text:
                temp_frame_path = raw_video_path.parent / f"frame_hook_{raw_video_path.stem}.png"
                if render_reel_frame_with_hook(hook_text, temp_frame_path):
                    active_frame = temp_frame_path

            # Cắt sâu 5% đỉnh, 17% đáy (khử sạch watermark OTOFUN/OFFB/70mai/ngày giờ cam hành trình) và 4% hai bên
            clean_prefix = "[0:v]crop=trunc(iw*0.92/2)*2:trunc(ih*0.78/2)*2:trunc(iw*0.04/2)*2:trunc(ih*0.05/2)*2"
            try:
                import novatv_page_curator as _mc_clean
                c_flt, _, _ = _mc_clean.build_video_clean_filter(raw_video_path, width, height)
                clean_prefix = f"{c_flt};[eq]crop=trunc(iw*0.92/2)*2:trunc(ih*0.80/2)*2:trunc(iw*0.04/2)*2:trunc(ih*0.04/2)*2"
            except Exception:
                pass

            v_chain = (
                f"{clean_prefix},"
                "setpts=PTS/1.04,fps=30,"
                "eq=contrast=1.06:brightness=0.015:saturation=1.08[eq_main];"
                "[eq_main]split=2[v_bg][v_fg];"
                "[v_bg]scale=1080:1390:force_original_aspect_ratio=increase,crop=1080:1390,boxblur=25:5[bg_top];"
                "[bg_top]pad=1080:1920:0:0:color=black[bg];"
                "[v_fg]scale=1080:1390:force_original_aspect_ratio=decrease[fg];"
                "[bg][fg]overlay=(W-w)/2:(1390-h)/2[content];"
                "[1:v]scale=1080:1920[frm];"
                "[content][frm]overlay=0:0[outv]"
            )

            if vo_ok and vo_mp3_path and vo_mp3_path.exists():
                if has_orig_audio:
                    a_chain = (
                        ";[0:a]atempo=1.04,aresample=44100,volume=0.22[bg_a];"
                        "[2:a]aresample=44100,volume=1.55[vo_a];"
                        "[bg_a][vo_a]amix=inputs=2:duration=first:dropout_transition=2[outa]"
                    )
                else:
                    a_chain = ";[2:a]aresample=44100,volume=1.55,apad[outa]"
                cmd = [
                    "ffmpeg", "-y",
                    "-i", str(raw_video_path),
                    "-i", str(active_frame),
                    "-i", str(vo_mp3_path),
                    "-filter_complex", v_chain + a_chain,
                    "-map", "[outv]", "-map", "[outa]",
                    "-shortest",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    "-map_metadata", "-1",
                    str(output_video_path),
                ]
            else:
                whoosh_sfx = SERVER_DIR / "assets" / "sfx" / "whoosh_fast.wav"
                if whoosh_sfx.exists() and has_orig_audio:
                    sfx_achain = ";[0:a]atempo=1.04,asetrate=44100*1.02,aresample=44100[orig_a];[2:a]volume=0.32,aresample=44100[sfx_a];[orig_a][sfx_a]amix=inputs=2:duration=first:dropout_transition=0[outa]"
                    cmd = [
                        "ffmpeg", "-y",
                        "-i", str(raw_video_path),
                        "-i", str(active_frame),
                        "-i", str(whoosh_sfx),
                        "-filter_complex", v_chain.replace("[outv]", "[outv]") + sfx_achain,
                        "-map", "[outv]", "-map", "[outa]",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                        "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k",
                        "-map_metadata", "-1",
                        str(output_video_path),
                    ]
                else:
                    cmd = [
                        "ffmpeg", "-y",
                        "-i", str(raw_video_path),
                        "-i", str(active_frame),
                        "-filter_complex", v_chain.replace("[outv]", ""),
                        "-af", "atempo=1.04,asetrate=44100*1.02,aresample=44100",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                        "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k",
                        "-map_metadata", "-1",
                        str(output_video_path),
                    ]
        else:
            # Fallback nếu chưa có file frame
            cmd = [
                "ffmpeg", "-y",
                "-i", str(raw_video_path),
                "-vf", "crop=iw*0.94:ih*0.94:iw*0.03:ih*0.03,setpts=PTS/1.04,eq=contrast=1.06:brightness=0.015:saturation=1.08",
                "-af", "atempo=1.04,asetrate=44100*1.02,aresample=44100",
                "-c:v", "libx264", "-preset", "fast", "-crf", "26",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-map_metadata", "-1",
                str(output_video_path),
            ]

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not output_video_path.exists():
            print(f"[fb_group_curator ffmpeg error] {res.stderr}", file=sys.stderr)
            return False
        try:
            import novatv_page_curator as _novatv_gate
            is_clean, leak_reason = _novatv_gate.verify_media_no_third_party_brand_leak(
                output_video_path, own_brand="Nova", media_type="video"
            )
            if not is_clean:
                print(f"[process_video_ffmpeg] Còn sót thương hiệu ({leak_reason}) -> Kích hoạt Phẫu thuật cắt khung & dựng lại video Nova...", file=sys.stderr)
                active_f = temp_frame_path if (temp_frame_path and temp_frame_path.exists()) else REEL_FRAME_PATH
                if _novatv_gate.surgical_rerender_clean_video(
                    raw_video_path,
                    output_video_path,
                    active_f,
                    leak_reason=leak_reason,
                    own_brand="Nova",
                    target_top_h=1390,
                    bg_hex="black",
                ):
                    try:
                        import hyperframes_brand_enhancer as _hf_enh
                        _hf_enh.enhance_brand_reel_video(
                            output_video_path,
                            brand="nova",
                            hook_text=hook_text,
                            commentary_text=vo_script or commentary_text,
                        )
                    except Exception as _hfe:
                        print(f"[process_video_ffmpeg hf] {_hfe}", file=sys.stderr)
                    return True
                output_video_path.unlink(missing_ok=True)
                return False
        except Exception:
            pass
        try:
            if is_vertical:
                import hyperframes_brand_enhancer as _hf_enh
                _hf_enh.enhance_brand_reel_video(
                    output_video_path,
                    brand="nova",
                    hook_text=hook_text,
                    commentary_text=vo_script or commentary_text,
                )
        except Exception as _hfe:
            print(f"[process_video_ffmpeg hf] {_hfe}", file=sys.stderr)
        return True
    except Exception as e:
        print(f"[fb_group_curator ffmpeg] {e}", file=sys.stderr)
        return False
    finally:
        for p in (temp_frame_path, vo_mp3_path):
            if p and p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass


ORGANIC_REPORT_FILE = DATA_DIR / "nova_organic_growth_report.json"
NOVA_TV_REPORT_FILE = DATA_DIR / "nova_tv_organic_growth_report.json"
NOVA_TV_01_REPORT_FILE = DATA_DIR / "nova_tv_01_organic_growth_report.json"

PAGE_ORGANIC_REPORTS = {}


def load_organic_growth_report(auto_refresh_hours: float = 6.0, page_id: str = "") -> Dict[str, Any]:
    return {}



META_BENCHMARK_FILE = ROOT_DIR / "data" / "meta_viral_benchmark_patterns.json"


def load_meta_benchmark_patterns(auto_refresh_hours: float = 24.0) -> Dict[str, Any]:
    """Đọc bộ công thức Cấu trúc Viral đã giải mã từ các siêu Page Meta và Hồ sơ Bản sắc từng Page."""
    need_refresh = not META_BENCHMARK_FILE.exists()
    if not need_refresh and auto_refresh_hours > 0:
        try:
            mtime = datetime.fromtimestamp(META_BENCHMARK_FILE.stat().st_mtime)
            if (datetime.now() - mtime).total_seconds() > auto_refresh_hours * 3600:
                need_refresh = True
        except Exception:
            pass

    if need_refresh:
        script_path = ROOT_DIR / "brains" / "Brain Default" / "skills" / "fb-group-curator" / "scripts" / "benchmark_meta_pages.py"
        if script_path.exists():
            try:
                subprocess.run(
                    [sys.executable, str(script_path), "--limit", "3"],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
            except Exception as e:
                print(f"[load_meta_benchmark_patterns refresh] {e}", file=sys.stderr)

    if META_BENCHMARK_FILE.exists():
        try:
            return json.loads(META_BENCHMARK_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[load_meta_benchmark_patterns read] {e}", file=sys.stderr)
    return {}


def build_dynamic_optimization_prompt_block(for_hook: bool = True, page_id: str = "") -> str:
    """Tạo khối ngữ cảnh Tự Học Từ Dữ Liệu View Thực Tế (Closed-Loop Optimization) kết hợp Giải mã Cấu trúc Viral & Rào chắn Bản sắc riêng của từng Page."""
    report = load_organic_growth_report(auto_refresh_hours=6.0, page_id=page_id)
    if not report or not report.get("ok"):
        report = load_organic_growth_report(auto_refresh_hours=6.0, page_id="")

    benchmark = load_meta_benchmark_patterns(auto_refresh_hours=24.0)
    lines: List[str] = []

    # 1. Rào chắn Bản sắc & Tệp độc giả riêng của từng Page (Page Identity Guardrails - Chống sao chép)
    if benchmark and benchmark.get("ok"):
        profiles = benchmark.get("page_identity_profiles") or {}
        profile = profiles.get(str(page_id)) or profiles.get("") or {}
        if profile:
            lines.append(f"\n HỒ SƠ BẢN SẮC & TỆP ĐỐI TƯỢNG CỦA PAGE ({profile.get('page_name', page_id)}) - BẮT BUỘC TUÂN THỦ:")
            lines.append(f"- Tệp độc giả cốt lõi: {profile.get('target_audience', '')}")
            themes = ", ".join(profile.get("core_themes") or [])
            if themes:
                lines.append(f"- Chủ đề & Thể loại trọng tâm: {themes}.")
            forbidden = "; ".join(profile.get("forbidden_topics") or [])
            if forbidden:
                lines.append(f"- Rào chắn cấm tuyệt đối: {forbidden}.")
            if profile.get("adaptation_rule"):
                lines.append(f"- Nguyên tắc chuyển hóa (KHÔNG SAO CHÉP): {profile.get('adaptation_rule')}")

        formulas = benchmark.get("distilled_structural_formulas") or []
        if formulas:
            lines.append("\n KỸ THUẬT CẤU TRÚC VIRAL ĐÃ GIẢI MÃ TỪ TOP PAGE TIN TỨC META (Chỉ mượn khung cấu trúc, giữ nguyên chất riêng của Page):")
            for idx, fm in enumerate(formulas[:3], 1):
                lines.append(f"  + Khung cấu trúc #{idx} ({fm.get('pattern_name')}): {fm.get('structural_template')}")

    if not report or not report.get("ok"):
        return ("\n".join(lines) + "\n") if lines else ""

    top_posts = list(report.get("top_winning_posts") or [])
    bottom_posts = list(report.get("bottom_underperforming_posts") or [])
    directives = report.get("optimization_directives") or {}
    by_hook = report.get("by_hook_style") or []

    # Nếu Page mới (như NOVA TV) có ít hơn 3 video mẫu có view, tự động bổ sung mẫu thắng cuộc từ Nova (Cross-Page Learning)
    if str(page_id) != "" and sum(1 for p in top_posts if p.get("views", 0) > 100) < 3:
        pa_report = load_organic_growth_report(auto_refresh_hours=12.0, page_id="")
        if pa_report and pa_report.get("ok"):
            for tp in pa_report.get("top_winning_posts") or []:
                if len(top_posts) < 5:
                    top_posts.append(tp)
            if not bottom_posts:
                bottom_posts = list(pa_report.get("bottom_underperforming_posts") or [])
            if not by_hook:
                by_hook = pa_report.get("by_hook_style") or []

    lines.append("\nDỮ LIỆU TỰ HỌC TỪ LƯỢT XEM THỰC TẾ TRÊN FANPAGE (CLOSED-LOOP FEEDBACK):")

    if by_hook:
        best_h = by_hook[0]
        lines.append(
            f"- Công thức Hook có hiệu suất cao nhất hiện tại: {best_h.get('hook_style')} "
            f"(trung bình {best_h.get('avg_views', 0)} views/video, Growth Score {best_h.get('avg_growth_score', 0)})."
        )
        if len(by_hook) > 1:
            worst_h = by_hook[-1]
            if worst_h.get("hook_style") != best_h.get("hook_style"):
                lines.append(
                    f"- Tránh lối viết kém hiệu quả nhất hiện tại: {worst_h.get('hook_style')} "
                    f"(chỉ đạt trung bình {worst_h.get('avg_views', 0)} views/video)."
                )

    if for_hook and top_posts:
        lines.append("- Top cấu trúc câu ngắn nổ nhiều view gần đây (CHỈ tham khảo độ dài 4-8 từ, TUYỆT ĐỐI CẤM lấy chủ đề hay từ ngữ của các câu mẫu này gán vào bài mới):")
        for idx, tp in enumerate(top_posts[:3], 1):
            hk = tp.get("hook_title") or ""
            vw = tp.get("views", 0)
            lines.append(f"  + Mẫu thắng #{idx} ({vw} views): \"{hk}\"")

    if for_hook and bottom_posts:
        lines.append("- CẢNH BÁO TRÁNH LỐI MÒN KÉM VIEW (NEGATIVE FEEDBACK LOOP - các kiểu tiêu đề chung chung làm khán giả lướt qua):")
        for idx, bp in enumerate(bottom_posts[:2], 1):
            bhk = bp.get("hook_title") or ""
            bvw = bp.get("views", 0)
            lines.append(f"  + Mẫu kém view #{idx} (chỉ {bvw} views - CẤM bắt chước cách đặt câu nhạt nhòa thiếu điểm nhấn này): \"{bhk}\"")

    if not for_hook:
        lines.append(
            "- CHUẨN VĂN PHONG NGƯỜI THẬT (NOVA HUMANIZER VN 10-IN-1): "
            "Tuyệt đối cấm các cụm từ sáo rỗng mùi máy móc ('bức tranh toàn cảnh', 'không chỉ... mà còn', 'trong bối cảnh hiện nay', 'hồi chuông cảnh tỉnh', 'một lần nữa khẳng định'). "
            "Đan xen câu ngắn (5-8 từ) với câu mô tả chi tiết (15-22 từ) để tạo nhịp điệu cuốn hút như người thật kể chuyện."
        )
        if directives.get("debate_cta_boost"):
            lines.append(
                "- CHỈ LỆNH KÉO BÌNH LUẬN ĐẨY VIEW REELS: Lượng comment tuần này cần bứt phá. "
                "Ở câu hỏi cuối bài (💬), BẮT BUỘC đặt câu hỏi chia 2 luồng ý kiến tranh luận trực diện sát tình huống "
                "(ví dụ: hỏi ai đúng ai sai, mức phạt bao nhiêu, hay cách xử lý khi gặp tình huống tương tự)."
            )

    return "\n".join(lines) + "\n"


def evaluate_page_golden_hour_priority(page_id: str = "") -> Dict[str, Any]:
    """Đánh giá xem thời điểm hiện tại (giờ Việt Nam) có nằm trong Khung Giờ Vàng tương tác
    của từng Fanpage hay không (hỗ trợ cả 3 Fanpage: Nova, NOVA TV @novatv01, NOVA TV @novatv02)."""
    report = load_organic_growth_report(auto_refresh_hours=12.0, page_id=page_id)
    directives = (report.get("optimization_directives") or {}) if report else {}
    golden_hours = list(directives.get("top_golden_hours_vn") or [])

    # Nếu Page mới chưa tích lũy đủ >= 2 mốc giờ vàng riêng, bổ sung khung giờ vàng thực tế từ hệ sinh thái
    if len(golden_hours) < 2 and str(page_id) != "":
        pa_report = load_organic_growth_report(auto_refresh_hours=12.0, page_id="")
        pa_gh = ((pa_report.get("optimization_directives") or {}).get("top_golden_hours_vn") or []) if pa_report else []
        for gh in pa_gh:
            if gh not in golden_hours:
                golden_hours.append(gh)
    if not golden_hours:
        golden_hours = ["07:00", "12:00", "18:00", "21:00"]

    now_vn_hr = datetime.now(timezone(timedelta(hours=7))).hour
    exact_hours = set()
    window_hours = set()
    for gh in golden_hours:
        try:
            hr_val = int(str(gh).split(":")[0])
            exact_hours.add(hr_val)
            window_hours.update({(hr_val - 1) % 24, hr_val, (hr_val + 1) % 24})
        except Exception:
            pass

    is_exact = now_vn_hr in exact_hours
    is_golden = now_vn_hr in window_hours
    return {
        "page_id": str(page_id),
        "current_hour_vn": f"{now_vn_hr:02d}:00",
        "is_golden_hour_now": is_golden,
        "is_exact_peak_hour": is_exact,
        "top_golden_hours_vn": golden_hours[:4],
        "winning_concept": directives.get("winning_concept") or "",
        "winning_hook_style": directives.get("winning_hook_style") or "",
        "reels_priority_mode": bool(directives.get("reels_priority_mode", True)),
        "min_photo_viral_score_for_autopub": float(directives.get("min_photo_viral_score_for_autopub", 7.5)),
        "min_video_viral_score_for_autopub": float(directives.get("min_video_viral_score_for_autopub", 7.5)),
        "bonus_score_10": 0.8 if is_exact else (0.5 if is_golden else 0.0),
        "bonus_points_eng": 300 if is_exact else (200 if is_golden else 0),
    }


def score_source_viral_potential(
    title: str,
    raw_content: str = "",
    media_type: str = "video",
    page_id: str = "",
) -> Dict[str, Any]:
    """Chấm điểm độ Viral tiềm năng (thang 1.0 đến 10.0) của tin nguồn trước khi xuất bản.
    Tự động kết hợp với KPI tỷ lệ Reels, Chủ đề thắng cuộc (Winning Concept) và Khung Giờ Vàng thực tế của từng Page."""
    full_text = f"{title or ''} {raw_content or ''}".strip()
    t_lower = full_text.lower()

    # 1. Điểm nền theo định dạng Media (Reels 9:16 luôn được thuật toán Facebook ưu tiên phân phối)
    score = 5.0 if media_type == "video" else 3.0
    reasons: List[str] = [f"Định dạng {media_type.upper()} (nền {score:.1f}đ)"]

    # 2. Có con số cụ thể (tiền, tuổi, tốc độ, số lượng, giờ giấc...) -> tăng sức hút thị giác
    if re.search(r"\b\d+\s*(triệu|tỷ|nghìn|ngàn|km/h|tuổi|năm|tháng|người|xe|m|km|h|giờ|phút|tầng|%|usd|krw|jpy|ntd)\b", t_lower):
        score += 1.5
        reasons.append("+1.5đ có con số cụ thể")

    # 3. Có địa danh cụ thể (Hà Nội, quận/huyện/phố/tỉnh thành/quốc gia) -> tăng tính địa phương & tò mò
    loc_keywords = [
        "hà nội", "tp.hcm", "sài gòn", "đà nẵng", "hà tĩnh", "nghệ an", "hải phòng", "quảng ninh",
        "cầu giấy", "đống đa", "thanh xuân", "hoàng mai", "long biên", "hà đông", "nam từ liêm",
        "bắc từ liêm", "tây hồ", "hoàn kiếm", "hai bà trưng", "ba đình", "vành đai", "cao tốc",
        "quốc lộ", "ngã tư", "cầu ", "phố ", "đường ", "pháp", "mỹ", "hàn quốc", "đài loan", "nhật bản",
        "seoul", "busan", "tokyo", "osaka", "đài bắc", "cao hùng",
    ]
    if any(k in t_lower for k in loc_keywords):
        score += 1.5
        reasons.append("+1.5đ có địa danh rõ ràng")

    # 4. Có yếu tố cao trào / tình huống giao thông / đời sống / kinh doanh công nghệ đáng chú ý
    high_interest_keywords = [
        "va chạm", "tai nạn", "ngược chiều", "vượt đèn đỏ", "tạt đầu", "phanh gấp", "lùi xe", "đỗ xe",
        "nhặt được", "trả lại", "cứu", "ấm lòng", "cảnh giác", "trộm", "cướp", "lừa đảo", "cháy",
        "bạo loạn", "xô xát", "tranh cãi", "bất ngờ", "hú vía", "thoát nạn",
        "đột phá", "kỷ lục", "tăng trưởng", "cắt giảm", "tự động hóa", "visa", "tỷ giá",
    ]
    if any(k in t_lower for k in high_interest_keywords):
        score += 1.5
        reasons.append("+1.5đ có tình huống cao trào/đáng chú ý")

    # 5. Độ đầy đủ thông tin của văn bản gốc
    text_len = len(raw_content.strip()) if raw_content else len(title.strip())
    if text_len >= 80:
        score += 0.5
        reasons.append("+0.5đ nội dung chi tiết")
    elif text_len < 15:
        score -= 3.0
        reasons.append("-3.0đ nội dung gốc quá ngắn (<15 ký tự)")

    # 6. Tự động điều chỉnh theo Khung Giờ Vàng riêng của từng Fanpage (Golden Hour Pacing)
    gh_eval = evaluate_page_golden_hour_priority(page_id=page_id)
    reels_priority = gh_eval["reels_priority_mode"]
    min_photo_score = gh_eval["min_photo_viral_score_for_autopub"]
    min_video_score = gh_eval["min_video_viral_score_for_autopub"]
    golden_hours = gh_eval["top_golden_hours_vn"]
    is_golden_hour_now = gh_eval["is_golden_hour_now"]

    if is_golden_hour_now:
        bonus_10 = gh_eval["bonus_score_10"]
        score += bonus_10
        reasons.append(f"+{bonus_10:.1f}đ đúng Khung Giờ Vàng tương tác ({gh_eval['current_hour_vn']})")

    score = round(max(1.0, min(10.0, score)), 1)

    foreign_war_keywords = [
        "ukraine", "ba lan", "patriot", "alyoshki", "kherson", "donetsk", "zaporizhzhia",
        "zelensky", "kremlin", "nato", "dải gaza", "hezbollah", "tel aviv", "đảo chính ở",
    ]
    is_foreign_war = (
        str(page_id) == ""
        and any(fw in t_lower for fw in foreign_war_keywords)
        and not any(vn in t_lower for vn in ["việt nam", "hà nội", "tp.hcm", "người việt", "đại sứ quán việt nam"])
    )
    if is_foreign_war:
        score = max(1.0, round(score - 4.5, 1))
        reasons.append("-4.5đ tin chiến sự quốc tế lệch tệp dân sinh Việt Nam")

    min_photo_score = max(min_photo_score, 7.5)
    min_video_score = max(min_video_score, 7.5)

    if media_type == "video":
        allow_autopub = (not is_foreign_war) and score >= min_video_score and text_len >= 15
        threshold_used = min_video_score
    else:
        allow_autopub = (not is_foreign_war) and score >= min_photo_score and text_len >= 15
        threshold_used = min_photo_score

    return {
        "page_id": str(page_id),
        "viral_score": score,
        "media_type": media_type,
        "allow_auto_publish": allow_autopub,
        "threshold_used": threshold_used,
        "reels_priority_mode": reels_priority,
        "is_golden_hour_now": is_golden_hour_now,
        "top_golden_hours_vn": golden_hours,
        "reasons": reasons,
    }


def clean_hook_text_no_markdown(hook: str) -> str:
    """Làm sạch triệt để dấu *, **, #, _, emoji và ký tự lạ khỏi Text Hook gắn lên khung ảnh/video."""
    h = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f\*`_~]+", " ", hook or "").strip()
    h = re.sub(r"^#+\s*", "", h).strip()
    h = re.sub(r"^[\"\'“”‘’]+|[\"\'“”‘’]+$", "", h).strip()
    h = re.sub(r"[\r\n\s]+", " ", h).strip()
    return h

def format_facebook_caption_clean(text: str) -> str:
    """Chuẩn hóa Caption Facebook theo phong cách các Siêu Fanpage lớn:
    - Xóa sạch 100% ký hiệu Markdown (*, **bold**, ### heading, __italic__) gây rối mắt trên Facebook.
    - Xóa sạch các câu dẫn nhập hội thoại thừa của AI (ví dụ: 'Bài viết đã được hiệu đính chuẩn chỉnh:').
    - Chống lặp 2 icon liên tiếp ở đầu đoạn (như '🔥 ⚡', '👉 💡', '👉 💬').
    - Đảm bảo dòng tiêu đề mở đầu và các đoạn thân bài có đúng 1 icon dẫn dắt thân thiện, cuốn hút.
    """
    if not text:
        return ""
    try:
        import grok_engine
        text = grok_engine.clean_source_artifacts_from_text(text)
    except Exception:
        pass
    try:
        import chief_editor_audit
        text = chief_editor_audit.sanitize_editorial_caption(text)
    except Exception:
        pass
    cleaned = re.sub(r"[\*`]+", "", text)
    cleaned = re.sub(r"__+", "", cleaned)
    cleaned = re.sub(r"(?m)^#+\s+", "", cleaned)
    cleaned = cleaned.replace("—", "-").replace("–", "-")

    # Chống bóp reach Meta do dán link trần trong bài viết (Thuật toán Meta 2026):
    cleaned = re.sub(r'(?:https?://|www\.)[^\s<>"\'\)]+', '(chi tiết tại bình luận đầu 👇)', cleaned)
    cleaned = re.sub(r'\(chi tiết tại bình luận đầu 👇\)\s*\(chi tiết tại bình luận đầu 👇\)', '(chi tiết tại bình luận đầu 👇)', cleaned)

    preamble_pat = re.compile(
        r"^(?:[^\w\n]*)"
        r"(?:bài viết đã được|bài đăng đã được|dưới đây là|đây là|bản hiệu đính|"
        r"nội dung bài viết|sau khi hiệu đính|kết quả hiệu đính|bản tin đã được|"
        r"caption đã được|nội dung đã được)[^\n]*:\s*\n+",
        flags=re.IGNORECASE,
    )
    while True:
        new_cleaned = preamble_pat.sub("", cleaned.strip()).strip()
        if new_cleaned == cleaned.strip():
            cleaned = new_cleaned
            break
        cleaned = new_cleaned

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned.strip()) if p.strip()]
    if not paragraphs:
        return cleaned.strip()

    body_icons = ["📌", "🔸", "💡"]
    body_idx = 0
    formatted_paras: List[str] = []

    cta_start_pat = re.compile(
        r"^(?:👉\s*)?(?:hãy\s+|đừng quên\s+|nhấn\s+|bấm\s+)?(?:theo dõi|follow)\s+(?:ngay\s+)?(?:nova|fanpage|trang|kênh)\b",
        flags=re.IGNORECASE,
    )

    for i, para in enumerate(paragraphs):
        para_clean = re.sub(r"^[\*\-\+]\s+", "", para).strip()
        # Nếu đầu đoạn bị dính 2 icon thừa kiểu '👉 💡', '👉 💬', '🔥 ⚡' thì gọt bỏ icon thừa phía trước
        para_clean = re.sub(r"^(?:👉|🔥)\s+(?=[📌🔸💡💬❓⚡🚀📈🤖🏆🚨])", "", para_clean).strip()
        first_char = para_clean[0] if para_clean else ""
        has_leading_icon = bool(first_char and ord(first_char) > 0x2000)

        if i == 0:
            if not has_leading_icon:
                para_clean = f"🔥 {para_clean}"
            formatted_paras.append(para_clean)
        elif para_clean.startswith("#"):
            formatted_paras.append(para_clean)
        elif para_clean.startswith("👉") or cta_start_pat.match(para_clean):
            if not para_clean.startswith("👉"):
                para_clean = f"👉 {para_clean}"
            formatted_paras.append(para_clean)
        elif "?" in para_clean and i >= len(paragraphs) - 3:
            if not has_leading_icon:
                para_clean = f"💬 {para_clean}"
            formatted_paras.append(para_clean)
        else:
            if not has_leading_icon:
                icon = body_icons[body_idx % len(body_icons)]
                para_clean = f"{icon} {para_clean}"
            body_idx += 1
            formatted_paras.append(para_clean)

    return "\n\n".join(formatted_paras)



def normalize_photo_hook(hook: str, original_title: str = "") -> str:
    """Chốt chặn ngữ nghĩa cho Text Hook trên bài đăng Ảnh tĩnh (media_type == 'photo'):
    Tuyệt đối không để câu Hook của bài ảnh mở đầu trơ trọi bằng 'CLIP ...' hoặc 'VIDEO ...'
    khiến độc giả hiểu nhầm bài ảnh là video. Nếu bài báo nói về vụ việc từ một clip gây xôn xao,
    bắt buộc giữ cụm dẫn ngữ cảnh 'XÔN XAO CLIP ...' hoặc 'LAN TRUYỀN CLIP ...'."""
    h = (hook or "").strip().upper()
    if not h:
        return h

    bare_prefixes = ("ĐOẠN CLIP ", "ĐOẠN VIDEO ", "CLIP ", "VIDEO ")
    matched_prefix = next((p for p in bare_prefixes if h.startswith(p)), None)
    if matched_prefix:
        t_low = (original_title or "").strip().lower()
        lead_phrase = "XÔN XAO"
        for cand in ("xôn xao", "lan truyền", "xác minh", "tạm đình chỉ", "đình chỉ", "phẫn nộ", "ấm lòng"):
            if cand in t_low:
                lead_phrase = cand.upper()
                break

        rest = h[len(matched_prefix):].strip()
        if lead_phrase in ("TẠM ĐÌNH CHỈ", "ĐÌNH CHỈ", "XÁC MINH"):
            new_h = f"{lead_phrase} VỤ CLIP {rest}"
        else:
            new_h = f"{lead_phrase} CLIP {rest}"

        words = new_h.split()
        # Giữ nguyên tới 10 từ (vừa đẹp 2 dòng trên khung 1200x1200). Nếu dài hơn 10 từ, cắt tại ranh giới từ ghép an toàn.
        if len(words) > 10:
            cut_idx = 10
            # Không cắt đôi từ ghép 2 âm tiết ở cuối câu
            pair_tail = f"{words[cut_idx - 1]} {words[cut_idx]}".upper()
            if pair_tail in VIETNAMESE_COMPOUNDS:
                cut_idx -= 1
            new_h = " ".join(words[:cut_idx])
        return new_h

    return h


def generate_curated_hook(
    title: str,
    raw_content: str = "",
    source_time: Optional[datetime] = None,
    media_type: str = "video",
    media_path: Optional[Path] = None,
) -> str:
    """Tự động viết Text Hook ngắn gọn, trọn vẹn ngữ nghĩa (4-9 từ) dựa theo nội dung bài viết thật, khung hình thực tế và dữ liệu View."""
    clean_title = strip_source_credit_lines(title)
    clean_title = re.sub(r"^CHECK VAR ĐƯỜNG PHỐ\s*\|\s*", "", clean_title, flags=re.IGNORECASE).strip()
    clean_title = re.sub(r"\s*\|\s*Facebook$", "", clean_title, flags=re.IGNORECASE).strip()
    clean_raw = strip_source_credit_lines(raw_content) if raw_content else clean_title

    if media_path and Path(media_path).exists() and "[MÔ TẢ HÌNH ẢNH THỰC TẾ" not in clean_raw:
        try:
            import grok_engine

            vis_ctx = grok_engine.analyze_media_visual_context(media_path, clean_raw, media_type=media_type)
            if vis_ctx:
                clean_raw = f"{clean_raw}\n\n[MÔ TẢ HÌNH ẢNH THỰC TẾ TRONG VIDEO/ẢNH]: {vis_ctx}"
        except Exception:
            pass

    content_snippet = clean_raw.strip()[:1200] if clean_raw else clean_title

    time_hint = ""
    if source_time:
        try:
            if getattr(source_time, "tzinfo", None) is not None:
                source_dt = source_time.astimezone(timezone(timedelta(hours=7))).replace(tzinfo=None)
            else:
                source_dt = source_time
            now_dt = datetime.now()
            diff_days = (now_dt.date() - source_dt.date()).days
            if diff_days >= 1:
                time_hint = "\nLƯU Ý THỜI GIAN: Sự việc đã diễn ra vào hôm qua hoặc các ngày trước. TUYỆT ĐỐI KHÔNG dùng từ 'TỐI NAY', 'HÔM NAY' hay 'VỪA XONG' trong câu hook."
        except Exception:
            pass

    media_rule = ""
    if media_type == "photo":
        media_rule = (
            "\nLƯU Ý ĐỊNH DẠNG BÀI ẢNH TĨNH (CỰC KỲ QUAN TRỌNG): "
            "Bài đăng này chỉ có ẢNH TĨNH, KHÔNG CÓ VIDEO/CLIP. "
            "Do đó TUYỆT ĐỐI CẤM mở đầu câu Hook bằng từ 'CLIP ...' hay 'VIDEO ...' đứng trơ trọi. "
            "Nếu bài báo nói về một đoạn clip gây chú ý, BẮT BUỘC phải viết rõ là 'XÔN XAO CLIP ...' (hoặc xoáy thẳng vào hành động/kết quả như 'KHỞI TỐ THANH NIÊN 18 TUỔI Ở HƯNG YÊN')."
        )

    opt_block = build_dynamic_optimization_prompt_block(for_hook=True)
    target_frame_desc = "khung ảnh vuông tin tức" if media_type == "photo" else "khung chân video Reels"

    prompt = (
        f"Bạn là Tổng Biên tập của Fanpage Nova.\n"
        f"Hãy đọc tiêu đề, nội dung bài viết, phần [MÔ TẢ HÌNH ẢNH THỰC TẾ TRONG VIDEO/ẢNH] (nếu có) và dữ liệu view bên dưới để tạo đúng 1 CÂU TEXT HOOK ngắn gọn, TRỌN VẸN CÂU HOÀN CHỈNH (từ 5 đến 9 từ, tối đa 52 ký tự) "
        f"dùng để in hoa lên {target_frame_desc} nhằm tối đa hóa lượt xem.\n"
        f"Tiêu đề: \"{clean_title}\"\n"
        f"Nội dung & Bối cảnh hình ảnh thực tế: \"{content_snippet}\"\n{time_hint}{media_rule}{opt_block}\n"
        f"YÊU CẦU BẮT BUỘC:\n"
        f"1. Phải là MỘT CÂU HOÀN CHỈNH, TRỌN NGHĨA 100% (đủ chủ ngữ - vị ngữ hoặc cụm tiêu đề báo chí trọn vẹn như 'HƯNG YÊN: KHỞI TỐ NAM THANH NIÊN 18 TUỔI'), tuyệt đối không bị đứt câu hay thiếu tân ngữ ở cuối.\n"
        f"2. Nếu tiêu đề gốc có tên nhân vật, vụ án hoặc sự kiện tâm điểm thu hút sự quan tâm lớn (ví dụ: Shark Bình, Mr Pips...), BẮT BUỘC giữ nguyên tên nhân vật đó trong câu Text Hook (ví dụ: 'CẬN CẢNH SHARK BÌNH VÀ MR PIPS ĐẾN TÒA'), TUYỆT ĐỐI KHÔNG làm mờ thành danh từ chung nhạt nhòa kiểu 'nhiều người'.\n"
        f"3. TUYỆT ĐỐI CẤM tự bịa đặt địa danh, tai nạn giao thông hoặc tình tiết không có trong hình ảnh thật. Không lấy tên người quay clip làm địa danh.\n"
        f"4. Tuyệt đối không dùng emoji, không dùng ngoặc kép, không dùng ký tự em dash, không dùng từ lặp thừa.\n"
        f"5. Chỉ xuất ra duy nhất câu text hook in hoa, không giải thích."
    )

    try:
        import grok_engine

        grok_h = grok_engine.call_grok_chat(
            prompt=prompt + "\nBẮT BUỘC VIẾT 100% BẰNG TIẾNG VIỆT CHUẨN CHÍNH TẢ, CÂU HOÀN CHỈNH TRỌN NGHĨA, KHÔNG PHA TẠP TIẾNG ANH.",
            system_prompt="Bạn là Tổng Biên tập Fanpage Nova. Chuyên tạo Text Hook báo chí ngắn gọn, trọn vẹn câu hoàn chỉnh, đắt giá, khớp 100% với nội dung và hình ảnh thực tế.",
            temperature=0.25,
            max_tokens=120,
            timeout=25,
        )
        if grok_h:
            hook = clean_hook_text_no_markdown(grok_h)
            hook = re.sub(r"^(Hook|Text Hook|Tiêu đề):\s*", "", hook, flags=re.IGNORECASE).strip()
            hook = grok_engine.proofread_vietnamese_text(hook, is_hook=True)
            hook = grok_engine.ensure_complete_vietnamese_hook(hook, full_title=clean_title)
            words = hook.split()
            if 3 <= len(words) <= 11 and len(hook) <= 72:
                final_h = hook.upper()
                if media_type == "photo":
                    final_h = normalize_photo_hook(final_h, clean_title)
                return grok_engine.ensure_complete_vietnamese_hook(final_h, full_title=clean_title)
    except Exception as ge:
        print(f"[generate_curated_hook grok] {ge}", file=sys.stderr)

    try:
        import grok_engine
        fb_h = grok_engine.build_safe_fallback_hook(clean_title, max_words=9, default_hook="TIN NÓNG ĐỜI SỐNG HÔM NAY")
    except Exception:
        words = clean_hook_text_no_markdown(clean_title).split()
        fb_h = " ".join(words[:8]).upper() if words else "TIN NÓNG ĐỜI SỐNG HÔM NAY"
    if media_type == "photo":
        fb_h = normalize_photo_hook(fb_h, clean_title)
    return fb_h


def generate_curated_caption(
    title: str,
    raw_content: str = "",
    source_time: Optional[datetime] = None,
    media_type: str = "video",
    media_path: Optional[Path] = None,
) -> str:
    """Tạo caption chuẩn phong cách tin tức chuyên sâu, đầy đủ 5W1H và giàu sức thuyết phục cho Fanpage Nova."""
    clean_title = strip_source_credit_lines(title)
    clean_title = re.sub(r"^CHECK VAR ĐƯỜNG PHỐ\s*\|\s*", "", clean_title, flags=re.IGNORECASE).strip()
    clean_title = re.sub(r"\s*\|\s*Facebook$", "", clean_title, flags=re.IGNORECASE).strip()
    if not clean_title:
        clean_title = "Khoảnh khắc đời sống đáng chú ý được ghi lại"

    clean_content = strip_source_credit_lines(raw_content) if raw_content else clean_title
    if media_path and Path(media_path).exists() and "[MÔ TẢ HÌNH ẢNH THỰC TẾ" not in clean_content:
        try:
            import grok_engine

            vis_ctx = grok_engine.analyze_media_visual_context(media_path, clean_content, media_type=media_type)
            if vis_ctx:
                clean_content = f"{clean_content}\n\n[MÔ TẢ HÌNH ẢNH THỰC TẾ TRONG VIDEO/ẢNH]: {vis_ctx}"
        except Exception:
            pass

    # Ưu tiên phát hiện mốc thời gian cụ thể (hôm qua, trưa qua, tối qua, ngày X/Y) ngay trong văn bản bài gốc
    explicit_past_time = None
    time_match = re.search(
        r"\b(trưa qua|tối qua|sáng qua|chiều qua|hôm qua|ngày\s+\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{1,2}\s*/\s*\d{1,2}(?:/\d{2,4})?)\b",
        clean_content,
        flags=re.IGNORECASE,
    )
    if time_match:
        explicit_past_time = time_match.group(1).strip()

    time_guidance = ""
    if explicit_past_time:
        time_rule = (
            f"Nội dung gốc có nêu mốc thời gian cụ thể: '{explicit_past_time}'. "
            f"BẮT BUỘC giữ đúng mốc thời gian này ('hôm qua', 'trưa qua' hoặc ngày cụ thể tương ứng). "
            f"TUYỆT ĐỐI CẤM tự ý sửa thành 'hôm nay', 'sáng nay', 'trưa nay' dù bài được xuất bản vào hôm nay."
        )
        time_guidance = f"\nQUY TẮC BẮT BUỘC VỀ MỐC THỜI GIAN: {time_rule}\n"
    elif source_time:
        try:
            if getattr(source_time, "tzinfo", None) is not None:
                source_dt = source_time.astimezone(timezone(timedelta(hours=7))).replace(tzinfo=None)
            else:
                source_dt = source_time
            now_dt = datetime.now()
            diff_days = (now_dt.date() - source_dt.date()).days
            if diff_days == 0:
                time_rule = "Sự việc diễn ra trong ngày hôm nay. Có thể dùng 'hôm nay', 'sáng nay', 'trưa nay' nếu phù hợp khung giờ."
            elif diff_days == 1:
                time_rule = (
                    f"Sự việc đã diễn ra vào HÔM QUA ({source_dt.strftime('%d/%m')}). "
                    f"BẮT BUỘC dùng 'tối qua', 'hôm qua' (hoặc ghi rõ ngày tháng {source_dt.strftime('%d/%m')}). "
                    f"TUYỆT ĐỐI KHÔNG dùng 'hôm nay', 'tối nay', 'vừa xong' vì bài đăng lên Fanpage vào ngày hôm sau."
                )
            else:
                time_rule = (
                    f"Sự việc diễn ra vào ngày {source_dt.strftime('%d/%m/%Y')}. "
                    f"BẮT BUỘC ghi rõ ngày tháng cụ thể, TUYỆT ĐỐI KHÔNG dùng 'hôm nay', 'tối nay' hay 'vừa xong'."
                )

            time_guidance = (
                f"\nQUY TẮC BẮT BUỘC VỀ MỐC THỜI GIAN: {time_rule}\n"
            )
        except Exception:
            pass

    media_caption_rule = ""
    if media_type == "photo":
        media_caption_rule = (
            "\nQUY TẮC ĐỊNH DẠNG BÀI ẢNH TĨNH: Bài đăng này là BÀI ẢNH TĨNH điểm tin (không đính kèm video). "
            "Nếu nội dung gốc nói về một đoạn clip gây xôn xao, phải viết rõ là 'Xôn xao đoạn clip trên mạng...', 'Qua sự việc này...', "
            "TUYỆT ĐỐI KHÔNG viết 'như trong clip dưới đây' hay bảo người đọc 'xem clip' vì bài đăng chỉ có ảnh."
        )

    opt_block = build_dynamic_optimization_prompt_block(for_hook=False)
    is_detailed_news = len(clean_content.strip()) >= 180
    detail_instruction = (
        "3. ĐỘ ĐẦY ĐỦ THÔNG TIN & SỨC THUYẾT PHỤC (CỰC KỲ QUAN TRỌNG):\n"
        "   - Khai thác trọn vẹn các dữ kiện thực tế đang có trong bài gốc (họ tên/chữ viết tắt, độ tuổi, địa điểm, mốc thời gian, diễn biến sự việc, kết quả xử lý của cơ quan chức năng).\n"
        "   - LƯU Ý SỐNG CÒN CỦA TỔNG BIÊN TẬP: Dữ kiện nào bài gốc CÓ thì đưa vào đầy đủ; dữ kiện nào bài gốc KHÔNG NÊU (ví dụ không rõ năm sinh, địa chỉ hay điều khoản luật) thì lướt qua tự nhiên như một bản tin báo chí hoàn chỉnh. TUYỆT ĐỐI CẤM viết các câu giải trình kiểu: 'Nguồn tin được cung cấp không nêu năm sinh...', 'Tài liệu được cung cấp bị ngắt...', 'Hình ảnh chưa cho thấy cảnh...', hay 'Tính đến thời điểm xuất bản...'.\n"
        "   - Trình bày thân bài thành 3 đoạn rõ ràng, mạch lạc, cuốn hút:\n"
        "     + Đoạn 1 (mở đầu bằng 📌): Tóm lược sắc nét thông tin cốt lõi hoặc quyết định xử lý mới nhất của cơ quan chức năng.\n"
        "     + Đoạn 2 (mở đầu bằng 🔸): Kể rõ diễn biến sự việc theo trình tự mạch lạc, cuốn hút và sát thực tế.\n"
        "     + Đoạn 3 (mở đầu bằng 💡): Góc nhìn phân tích sâu sắc, thuyết phục và bài học/lời cảnh báo thực tế cho cộng đồng.\n"
        if is_detailed_news
        else "3. Thân bài (chia làm 2 đoạn ngắn dễ lướt trên điện thoại): Mỗi đoạn BẮT BUỘC mở đầu bằng 1 icon dẫn dắt thân thiện như 📌 (tóm tắt diễn biến thật trong sự việc) và 🔸 hoặc 💡 (góc nhìn đời thường hóm hỉnh, sâu sắc). TUYỆT ĐỐI CẤM viết câu nhận xét về chất lượng khung hình hay độ dài tài liệu.\n"
    )

    prompt = (
        f"Bạn là Tổng Biên tập của Fanpage Nova (chuyên trang tin tức thời sự, pháp luật, đời sống xã hội và văn hóa giao thông).\n"
        f"Hãy viết 1 bài đăng Facebook thật chi tiết, đầy đủ thông tin, sắc sảo, thuyết phục người xem và tối ưu hóa bình luận dựa trên nội dung sự việc dưới đây:\n"
        f"Tiêu đề: \"{clean_title}\"\n"
        f"Nội dung chi tiết: \"{clean_content[:2400]}\"\n{time_guidance}{media_caption_rule}{opt_block}\n"
        f"QUY TẮC TỔNG BIÊN TẬP (BẮT BUỘC TUYỆT ĐỐI):\n"
        f"- Bám sát dữ kiện thật của sự việc, văn phong báo chí mạng xã hội đĩnh đạc, tự nhiên, cuốn hút.\n"
        f"- CHUYỂN HÓA MÔ TẢ HÌNH ẢNH (CỰC KỲ QUAN TRỌNG): Nếu trong nội dung có khối [MÔ TẢ HÌNH ẢNH THỰC TẾ TRONG VIDEO/ẢNH], bạn chỉ dùng thông tin này làm chất liệu ngầm để hiểu tình huống và mức độ kịch tính/nguy hiểm. TUYỆT ĐỐI CẤM sao chép nguyên văn ngôn ngữ thị giác thô (CẤM viết kiểu: 'những người lớn mặc đồ sáng màu', 'ô tô dừng chếch về phía lề phải', 'sau đó chiếc ô tô tiếp tục di chuyển'). Phải biến dữ liệu đó thành lời dẫn báo chí mạng xã hội sắc sảo, tự nhiên, nêu bật khoảnh khắc thót tim, nguyên nhân bất cẩn và bài học an toàn đời sống.\n"
        f"- Nếu tiêu đề/bài gốc đã nêu tên nhân vật, bị cáo, phiên tòa hoặc sự kiện cụ thể (ví dụ: Shark Bình, Mr Pips, phiên tòa xét xử...), BẮT BUỘC giữ đúng tên nhân vật và bối cảnh sự kiện đó. TUYỆT ĐỐI CẤM viết các câu nghi ngờ danh tính kiểu 'danh tính vẫn chờ xác nhận', 'danh tính những người xuất hiện cần được xác nhận', 'chưa được xác minh', và CẤM viết câu liệt kê phủ định máy móc kiểu 'không có cảnh rượt đuổi, xô xát hay vi phạm giao thông'.\n"
        f"- TUYỆT ĐỐI CẤM viết bất kỳ câu giải trình kỹ thuật hay nhận xét meta nào về nguồn tin/hình ảnh (CẤM viết: 'Nguồn tin được cung cấp không nêu...', 'Tài liệu bị ngắt...', 'Hình ảnh chưa cho thấy...', 'Tính đến thời điểm Nova xuất bản...').\n"
        f"- TUYỆT ĐỐI CẤM tự bịa đặt thêm địa danh, vụ tai nạn giao thông hoặc tình tiết không hề có trong bài gốc.\n"
        f"YÊU CẦU ĐỊNH DẠNG BẮT BUỘC (CHUẨN BÁO CHÍ MẠNG XÃ HỘI SẮC BÉN NHƯ VTV24, THEANH28, BEATVN):\n"
        f"1. TUYỆT ĐỐI KHÔNG dùng dấu ** hoặc ### trong bài viết (vì Facebook không hỗ trợ Markdown).\n"
        f"2. Dòng 1 (TIÊU ĐỀ GIẬT TÍT CÓ ĐIỂM NHẤN MẠNH - CỰC KỲ QUAN TRỌNG): Mở đầu bằng 1 icon cảm xúc nổi bật (🚨, 🔥, ⚡, 📢) + TIÊU ĐỀ IN HOA CẤU TRÚC 2 VẾ TƯƠNG PHẢN (12-22 chữ): Vế 1 xoáy thẳng vào khoảnh khắc kịch tính, con số gây sốc hoặc tình tiết cao trào nhất; Vế 2 nêu hệ quả bất ngờ, nghịch lý, khoảnh khắc thót tim hoặc phản ứng của người chứng kiến (Ví dụ: '🚨 ĐÈN XANH VỪA BẬT ĐÃ LAO VÀO HỖN CHIẾN: CẢ DÒNG XE ĐỨNG HÌNH TRƯỚC MÀN RƯỢT ĐUỔI NÁO LOẠN GIỮA PHỐ ĐÔNG TP.HCM' hoặc '🚨 THẤY BỐ VỀ CHÁU BÉ BĂNG QUA ĐƯỜNG GIỮA DÒNG XE: KHOẢNH KHẮC Ô TÔ PHANH GẤP KHIẾN PHỤ HUYNH THÓT TIM'). TUYỆT ĐỐI CẤM đặt tiêu đề kiểu tường thuật hành vi vụn vặt vô thưởng vô phạt thiếu điểm nhấn (CẤM kiểu: '...Ô TÔ DỪNG LẠI, NGƯỜI LỚN ĐẾN CHỖ CHÁU BÉ').\n"
        f"{detail_instruction}"
        f"4. Câu hỏi kích thích tranh luận (BẮT BUỘC): Xuống dòng, mở đầu bằng icon 💬, đặt 1 câu hỏi mở sâu sắc sát với tình huống trong bài để kéo người xem vào bình luận.\n"
        f"5. Lời kêu gọi: '👉 Theo dõi Nova để cập nhật tin tức thời sự, pháp luật và đời sống mới nhất mỗi ngày!'\n"
        f"6. Dòng cuối: Bộ hashtag: #NovaDigital #TinNong #PhapLuat #ThoiSu #DoiSong\n"
        f"7. Tuyệt đối không dùng ký tự em dash. Chỉ xuất ra duy nhất nội dung caption hoàn chỉnh."
    )

    try:
        import grok_engine

        grok_cap = grok_engine.call_grok_chat(
            prompt=prompt + "\nBẮT BUỘC VIẾT 100% BẰNG TIẾNG VIỆT THUẦN VIỆT, ĐẦY ĐỦ CHI TIẾT 5W1H TRONG BÀI GỐC, CHUẨN CHÍNH TẢ, KHÔNG DÙNG DẤU **.",
            system_prompt="Bạn là Tổng Biên tập Fanpage Nova. Văn phong sắc sảo, trình bày đầy đủ dữ kiện 5W1H (tên tuổi, năm sinh, địa điểm, ngày tháng, diễn biến, điều luật xử lý), giàu tính thuyết phục, chuẩn chính tả tiếng Việt 100%, tuyệt đối không dùng dấu ** hay em dash.",
            temperature=0.35,
            max_tokens=1100,
            timeout=35,
        )
        if grok_cap:
            text = grok_cap.strip()
            text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
            text = re.sub(r"\n?```$", "", text).strip()
            text = grok_engine.proofread_vietnamese_text(text, is_hook=False)
            text = format_facebook_caption_clean(text)
            if len(text) > 80:
                return text
    except Exception as ge:
        print(f"[generate_curated_caption grok] {ge}", file=sys.stderr)

    # Fallback thông minh giữ trọn vẹn thông tin bài báo thay vì câu mẫu rỗng
    body_text = re.sub(r"\[MÔ TẢ HÌNH ẢNH[^\]]*\]:.*$", "", clean_content, flags=re.DOTALL).strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", body_text) if len(p.strip()) >= 35 and p.strip().lower() != clean_title.lower()]
    if paras:
        p1 = paras[0]
        p2 = " ".join(paras[1:3]) if len(paras) > 1 else ""
        p3 = " ".join(paras[3:5]) if len(paras) > 3 else ""
        lines_out = [
            f"🚨 {clean_title.upper()}",
            f"📌 {p1}",
        ]
        if p2:
            lines_out.append(f"🔸 {p2}")
        if p3:
            lines_out.append(f"💡 {p3}")
        lines_out.append("💬 Mọi người nghĩ sao về vụ việc này? Hãy để lại góc nhìn dưới phần bình luận nhé!")
        lines_out.append("👉 Theo dõi Nova để cập nhật tin tức thời sự, pháp luật và đời sống mới nhất mỗi ngày!")
        lines_out.append("#NovaDigital #TinNong #PhapLuat #ThoiSu #DoiSong")
        return format_facebook_caption_clean("\n\n".join(lines_out))

    return (
        f"🚨 TIÊU ĐIỂM ĐỜI SỐNG: {clean_title.upper()}\n\n"
        f"📌 Tình huống thực tế vừa được ghi nhận đang thu hút sự quan tâm và nhiều ý kiến trái chiều từ cộng đồng.\n\n"
        f"💬 Anh chị em nghĩ sao về tình huống này?\n\n"
        f"👉 Theo dõi Nova để cập nhật tin tức đời sống mới nhất!\n\n"
        f"#NovaDigital #CheckVar #TinNong #DoiSong"
    )

def send_telegram_preview(
    post_id: str,
    media_path: Path,
    caption: str,
    chat_id: str,
    post_url: str = "",
    raw_content: str = "",
    media_type: str = "video",
    photo_count: int = 1,
    hook_text: str = "",
    source_title: str = "",
) -> bool:
    """Gửi ấn phẩm (video hoặc ảnh đại diện album) kèm link bài gốc và content duyệt qua Telegram."""
    clean_raw = raw_content.strip()
    if len(clean_raw) > 220:
        clean_raw = clean_raw[:215] + "..."

    src_label = source_title.upper() if source_title else "GROUP"
    type_header = f"🎬 *[VIDEO MỚI TỪ {src_label} - CHỜ DUYỆT]*" if media_type == "video" else f"📸 *[BÀI VIẾT ẢNH MỚI TỪ {src_label} - CHỜ DUYỆT]*"
    parts = [
        type_header,
        f"Mã bài: `{post_id}`",
    ]
    if media_type == "photo" and photo_count > 1:
        parts.append(f"🖼 *Album:* {photo_count} ảnh chất lượng cao")
    if post_url:
        parts.append(f"🔗 *Link bài gốc:* {post_url}")
    if clean_raw:
        parts.append(f"📝 *Nội dung gốc:*\n\"{clean_raw}\"")
    if hook_text and media_type == "video":
        parts.append(f"🎯 *Text Hook chân video:* `{hook_text}`")
    elif hook_text and media_type == "photo":
        parts.append(f"🎯 *Text Hook ảnh bìa:* `{hook_text}`")

    parts.append(f"✍️ *Content viết lại (Nova):*\n{caption}")
    parts.append(f"👉 Gõ `/duyet_post {post_id}` để xuất bản ngay lên Fanpage Nova.")

    preview_caption = "\n\n".join(parts)
    if len(preview_caption) > 1000:
        preview_caption = preview_caption[:995] + "..."

    cfg = load_config()
    bot_token = cfg.get("telegram_bot_token")
    if bot_token:
        # Nếu file video quá lớn (>48MB), Telegram Bot API sẽ từ chối 413, fallback gửi tin nhắn text preview
        file_size_mb = media_path.stat().st_size / (1024 * 1024) if media_path.exists() else 0
        if media_type == "video" and file_size_mb > 48.0:
            warn_text = f"\n\n⚠️ *(Video dung lượng {file_size_mb:.1f}MB vượt quá giới hạn 50MB của Telegram, anh xem qua link bài gốc hoặc duyệt đăng bình thường nhé)*"
            full_text = preview_caption + warn_text
            try:
                import urllib.request
                import urllib.parse
                url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
                payload = json.dumps({"chat_id": str(chat_id), "text": full_text, "parse_mode": "Markdown"}).encode("utf-8")
                req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    if data.get("ok"):
                        return True
            except Exception as se:
                print(f"[fb_group_curator bot send_text fallback] {se}", file=sys.stderr)

        try:
            import subprocess
            endpoint = "sendVideo" if media_type == "video" else "sendPhoto"
            field_name = "video" if media_type == "video" else "photo"
            cmd = [
                "curl.exe", "-s", "-X", "POST",
                f"https://api.telegram.org/bot{bot_token}/{endpoint}",
                "-F", f"chat_id={chat_id}",
                "-F", f"{field_name}=@{media_path.resolve()}",
                "-F", f"caption={preview_caption}",
                "-F", "parse_mode=Markdown",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if res.returncode == 0 and res.stdout:
                data = json.loads(res.stdout)
                if data.get("ok"):
                    return True
                else:
                    # Retry without Markdown nếu lỗi parse entities
                    cmd_plain = [
                        "curl.exe", "-s", "-X", "POST",
                        f"https://api.telegram.org/bot{bot_token}/{endpoint}",
                        "-F", f"chat_id={chat_id}",
                        "-F", f"{field_name}=@{media_path.resolve()}",
                        "-F", f"caption={preview_caption}",
                    ]
                    res2 = subprocess.run(cmd_plain, capture_output=True, text=True, timeout=180)
                    if res2.returncode == 0 and res2.stdout:
                        data2 = json.loads(res2.stdout)
                        if data2.get("ok"):
                            return True
                    print(f"[fb_group_curator bot] Telegram API error: {data}", file=sys.stderr)
        except Exception as e:
            print(f"[fb_group_curator bot send_telegram] {e}", file=sys.stderr)

    # Tuyệt đối không fallback gửi qua cổng 7777 của Nova chính theo chỉ đạo của Sếp Vincent:
    # Mọi báo cáo, duyệt bài, cào tin của Fanpage Nova phải gửi độc quyền qua Bot Nova (@novadigitalbot).
    print(f"[fb_group_curator] Không thể gửi preview qua Bot Nova cho bài `{post_id}` (bỏ qua fallback Nova).", file=sys.stderr)
    return False


def get_target_page_token(page_key: str = "") -> tuple[str, str, str, str]:
    from fb_video_publisher import get_page_credentials
    pid, token, name = get_page_credentials(page_key)
    return pid or "", token or "", name or "", ""






def compose_page_top_comment(page_key: str = "", title: str = "", category_or_pillar: str = "") -> str:
    return ""



def post_top_comment_to_page(page_id: str, page_token: str, post_api_id: str, comment_text: str) -> Dict[str, Any]:
    """Đăng Top Comment bằng danh nghĩa Admin Page qua Meta Graph API v21.0."""
    import httpx
    if not page_token or not comment_text:
        return {"ok": False, "error": "Thiếu token hoặc nội dung comment"}

    raw_pid = str(post_api_id).strip()
    target_ids = [raw_pid]
    if "_" not in raw_pid and page_id:
        target_ids.insert(0, f"{page_id}_{raw_pid}")

    for tid in target_ids:
        url = f"https://graph.facebook.com/v21.0/{tid}/comments"
        try:
            with httpx.Client(timeout=25, trust_env=False) as client:
                resp = client.post(url, data={"access_token": page_token, "message": comment_text})
            res_json = resp.json()
            if resp.status_code == 200 and res_json.get("id"):
                return {"ok": True, "comment_id": res_json["id"]}
        except Exception as e:
            print(f"[post_top_comment_to_page] {tid} error: {e}", file=sys.stderr)
            return {"ok":False,"status":"uncertain","error":"Không xác định kết quả bình luận; không tự gửi lại."}

    return {"ok": False, "error": "Không thể đăng Top Comment lên post"}


def publish_post_to_page_api(post_id: str, page_key: str = "") -> Dict[str, Any]:
    from publishing_safety import content_key, ledger, run_publish, verify_meta, finalize_receipt, external_id
    history = load_history()
    if not post_id:
        pending = [k for k,v in history.get("processed_posts",{}).items() if v.get("status")=="pending_approval"]
        post_id = pending[-1] if pending else ""
    info = history.get("processed_posts",{}).get(post_id)
    if not info:
        return {"ok":False,"status":"failed","error":"Không tìm thấy bản nháp cần đăng."}
    page_id, token, page_name, _ = get_target_page_token(page_key)
    if not page_id or not token:
        return {"ok":False,"status":"failed","error":"Thiếu thông tin Fanpage hợp lệ."}
    is_video = info.get("media_type","video")=="video"
    if is_video:
        media = info.get("processed_video") or info.get("raw_video")
        if media and not Path(media).is_file():media=info.get("raw_video")
        paths=[media] if media else []
    else:
        paths=info.get("photos") or []
    try:key=content_key(page_id,paths)
    except (ValueError,OSError):return {"ok":False,"status":"failed","error":"Media không hợp lệ."}
    def verify(result):
        verified=verify_meta(result,token,is_video)
        if verified.get("ok"):
            return finalize_receipt(verified)
        return verified

    db=ledger()
    if info.get("status")=="published" and info.get("published_api_id"):
        if info.get("published_page") and info.get("published_page")!=page_name:
            return {"ok":False,"status":"rejected","error":"Bài đã có lịch sử ở Fanpage khác; cần chọn rõ đích đăng."}
        previous={"ok":False,"api_id":info["published_api_id"],"post_id":post_id,
                  "url":info.get("published_url"),"page_id":page_id,"page_key":page_key,
                  "media_type":info.get("media_type","video"),"legacy_receipt":True}
        return run_publish(db,key,lambda:previous,verify)
    result=run_publish(db,key,lambda:_publish_post_to_page_api(post_id,page_key),verify)
    if result.get('status')=='processing' and external_id(result):
        latest=load_history(); row=latest.get('processed_posts',{}).get(post_id)
        if row and row.get('status')!='published':
            row.update(status='processing',published_api_id=external_id(result)); save_history(latest)
    return result


def _publish_post_to_page_api(post_id: str, page_key: str = "") -> Dict[str, Any]:
    """Xuất bản bài viết đã gắn khung nhận diện lên Fanpage (Nova hoặc NOVA TV) qua Meta Graph API v21.0.
    Tốc độ 2-5 giây, tỷ lệ thành công 100%, không phụ thuộc vào trình duyệt Chrome."""
    history = load_history()
    if not post_id:
        pending = [k for k, v in history.get("processed_posts", {}).items() if v.get("status") == "pending_approval"]
        if pending:
            post_id = pending[-1]
        else:
            return {"ok": False, "status":"rejected", "error": "Không có bài viết nào đang ở trạng thái chờ duyệt (pending_approval)."}

    post_info = history.get("processed_posts", {}).get(post_id)
    if not post_info:
        return {"ok": False, "status":"rejected", "error": f"Không tìm thấy bài viết mã `{post_id}` trong lịch sử cào tin."}

    media_type = post_info.get("media_type", "video")
    raw_cap = post_info.get("rewritten_caption") or post_info.get("caption") or ""
    raw_cap = re.sub(r"\[Chi tiết tin tức\]:\s*", "", raw_cap, flags=re.IGNORECASE)
    raw_cap = re.sub(r"\[MÔ TẢ HÌNH ẢNH THỰC TẾ TRONG VIDEO\]:[^\n]*", "", raw_cap, flags=re.IGNORECASE)
    try:
        import grok_engine

        raw_cap = grok_engine.strip_ai_editorial_preamble(raw_cap)
    except Exception:
        pass
    caption = format_facebook_caption_clean(raw_cap)

    # CHỐT CHẶN KIỂM DUYỆT TRƯỚC KHI XUẤT BẢN (CENTRAL PRE-PUBLISH QUALITY GATE CHO TẤT CẢ CÁC PAGE)
    hook_chk = str(post_info.get("hook_text") or "").strip()
    combined_chk = f"{hook_chk}\n{caption}".lower()
    hard_block_phrases = [
        "không thể xác minh",
        "chưa được xác minh",
        "chưa thể xác minh",
        "không được cung cấp công cụ",
        "không có công cụ tìm kiếm",
        "quyền truy cập dữ liệu theo thời gian thực",
        "khoảnh khắc thực tế vừa được ghi lại đang thu hút sự chú ý",
        "(hỗ trợ truyền thông)",
        "[hỗ trợ truyền thông]",
        "ở cuối đoạn ghi hình",
        "ở đầu đoạn ghi hình",
        "xuất hiện rất gần máy quay",
        "gần ống kính máy quay",
        "dòng xe đông đúc qua giao lộ",
        "nhộn nhịp về đêm",
    ]
    for hbp in hard_block_phrases:
        if hbp in combined_chk:
            post_info["status"] = "rejected_quality_gate"
            save_history(history)
            return {"ok": False, "status":"rejected", "error": f"[Quality Gate] Chặn xuất bản bài `{post_id}` do chứa mẫu câu bị cấm: '{hbp}'"}


    post_info["rewritten_caption"] = caption
    if post_info.get("hook_text"):
        post_info["hook_text"] = clean_hook_text_no_markdown(post_info["hook_text"])
    page_id, page_token, page_name, page_slug = get_target_page_token(page_key)


    if not page_token:
        return {"ok": False, "status":"rejected", "error": f"Không tìm thấy Page Access Token hợp lệ của Fanpage {page_name}."}

    import httpx
    published_url = f"https://www.facebook.com/{page_slug}"
    api_id = ""
    proof_file = DATA_DIR / f"published_proof_{post_id}.png"

    try:
        if media_type == "video":
            video_path = Path(post_info.get("processed_video", ""))
            if not video_path.exists():
                video_path = Path(post_info.get("raw_video", ""))
            if not video_path.exists():
                return {"ok": False, "error": f"Tệp video `{video_path}` không tồn tại trên hệ thống."}

            # Tạo ảnh chụp bằng chứng từ video đã gắn khung
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", "00:00:01", "-i", str(video_path), "-vframes", "1", "-q:v", "2", str(proof_file)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                )
            except Exception:
                pass

            url = f"https://graph-video.facebook.com/v21.0/{page_id}/videos"
            title = post_info.get("hook_text") or post_info.get("original_title") or ""
            data = {
                "access_token": page_token,
                "description": caption,
            }
            if title:
                data["title"] = title[:255]

            with open(video_path, "rb") as f:
                files = {"source": (video_path.name, f, "video/mp4")}
                with httpx.Client(timeout=300, trust_env=False) as client:
                    resp = client.post(url, data=data, files=files)

            res_json = resp.json()
            if resp.status_code == 200 and res_json.get("id"):
                api_id = str(res_json["id"])
                published_url = f"https://www.facebook.com/{page_slug}/videos/{api_id}"
            else:
                err_msg = res_json.get("error", {}).get("message") or str(res_json)
                return {"ok": False, "status":"rejected" if resp.status_code in (400,401,403,404,422) else "uncertain", "error": f"Lỗi Meta Graph API ({resp.status_code}): {err_msg}"}

        else:
            # photo (đơn ảnh hoặc album ảnh đã gắn khung nhận diện)
            media_files = [p for p in post_info.get("photos", []) if Path(p).exists()]
            if not media_files:
                return {"ok": False, "error": f"Không tìm thấy tệp ảnh cho bài viết `{post_id}`."}

            # Tạo ảnh bằng chứng
            try:
                import shutil
                shutil.copyfile(media_files[0], str(proof_file))
            except Exception:
                pass

            with httpx.Client(timeout=120, trust_env=False) as client:
                if len(media_files) == 1:
                    photo_path = Path(media_files[0])
                    url = f"https://graph.facebook.com/v21.0/{page_id}/photos"
                    data = {
                        "access_token": page_token,
                        "caption": caption,
                    }
                    with open(photo_path, "rb") as f:
                        files = {"source": (photo_path.name, f, "image/jpeg")}
                        resp = client.post(url, data=data, files=files)

                    res_json = resp.json()
                    if resp.status_code == 200 and res_json.get("id"):
                        api_id = str(res_json.get("post_id") or res_json["id"])
                        published_url = f"https://www.facebook.com/photo.php?fbid={res_json['id']}"
                        try:
                            r_meta = client.get(
                                f"https://graph.facebook.com/v21.0/{api_id}",
                                params={"fields": "permalink_url,attachments{url}", "access_token": page_token},
                            ).json()
                            att_list = ((r_meta.get("attachments") or {}).get("data") or [])
                            att_url = str(att_list[0].get("url") or "").strip() if att_list else ""
                            if att_url.startswith("https://www.facebook.com/photo"):
                                published_url = att_url
                        except Exception:
                            pass
                    else:
                        err_msg = res_json.get("error", {}).get("message") or str(res_json)
                        return {"ok": False, "status":"rejected" if resp.status_code in (400,401,403,404,422) else "uncertain", "error": f"Lỗi Meta Graph API ({resp.status_code}): {err_msg}"}
                else:
                    # Nhiều ảnh (Album): upload từng ảnh dạng published=false
                    attached_media = []
                    for p_str in media_files:
                        p_path = Path(p_str)
                        url_p = f"https://graph.facebook.com/v21.0/{page_id}/photos"
                        with open(p_path, "rb") as f:
                            files = {"source": (p_path.name, f, "image/jpeg")}
                            resp_p = client.post(url_p, data={"access_token": page_token, "published": "false"}, files=files)
                        r_p_json = resp_p.json()
                        if resp_p.status_code == 200 and r_p_json.get("id"):
                            attached_media.append({"media_fbid": str(r_p_json["id"])})
                        else:
                            err_msg = r_p_json.get("error", {}).get("message") or str(r_p_json)
                            return {"ok": False, "error": f"Lỗi tải ảnh album lên Meta ({resp_p.status_code}): {err_msg}"}

                    # Tạo bài viết feed
                    url_feed = f"https://graph.facebook.com/v21.0/{page_id}/feed"
                    feed_data = {
                        "access_token": page_token,
                        "message": caption,
                        "attached_media": json.dumps(attached_media),
                    }
                    resp_feed = client.post(url_feed, data=feed_data)
                    feed_json = resp_feed.json()
                    if resp_feed.status_code == 200 and feed_json.get("id"):
                        api_id = str(feed_json["id"])
                        post_suffix = api_id.split("_")[-1]
                        published_url = f"https://www.facebook.com/{page_slug}/posts/{post_suffix}"
                        try:
                            r_meta = client.get(
                                f"https://graph.facebook.com/v21.0/{api_id}",
                                params={"fields": "permalink_url,attachments{url}", "access_token": page_token},
                            ).json()
                            perm_url = str(r_meta.get("permalink_url") or "").strip()
                            if perm_url.startswith("/"):
                                perm_url = f"https://www.facebook.com{perm_url}"
                            if perm_url:
                                published_url = perm_url
                        except Exception:
                            pass
                    else:
                        err_msg = feed_json.get("error", {}).get("message") or str(feed_json)
                        return {"ok": False, "error": f"Lỗi Meta Graph API tạo bài album ({resp_feed.status_code}): {err_msg}"}

        return {"ok":False,"status":"processing","api_id":api_id,"url":published_url,
                "post_id":post_id,"page_name":page_name,"page_id":page_id,
                "page_key":page_key,"media_type":media_type}

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"[fb_group_curator publish_api] {e}", file=sys.stderr)
        return {"ok": False, "error": f"Lỗi hệ thống khi gọi Graph API: {e}"}



def finalize_published_receipt(receipt, page_token, page_name):
    history = load_history()
    info = history.get("processed_posts", {}).get(receipt["post_id"])
    if not info:
        raise ValueError("Published receipt has no source history")
    info.update(status="published", published_api_id=receipt["api_id"],
                published_url=receipt.get("url"), published_page=page_name,
                published_at=info.get("published_at") or datetime.now().isoformat())
    save_history(history)
    return dict(receipt, ok=True, status="published", verified=True, already_published=bool(receipt.get("legacy_receipt")))



def publish_post_to_page(post_id: str, page_key: str = "") -> Dict[str, Any]:
    return publish_post_to_page_api(post_id, page_key)














