"""
=============================================================================
YOUTUBE STUDIO PLAYWRIGHT PUBLISHER
=============================================================================
Công cụ tự động hóa đăng video/Shorts lên YouTube Studio bằng trình duyệt
Playwright Chrome thực trên máy tính, lưu Chrome Profile riêng cho từng kênh.

Tính năng:
1. Đa kênh: Mỗi kênh 1 Chrome Profile riêng biệt tại data/youtube_profiles/<id>.
2. Đăng nhập 1 lần: Mở Chrome thực trên màn hình để đăng nhập Google/YouTube
   và lưu phiên lâu dài, không cần cấu hình Google Cloud OAuth API.
3. Tự động mở YouTube Studio -> Tải video lên -> Điền Tiêu đề, Mô tả ->
   Chọn "Không dành cho trẻ em" -> Chuyển bước -> Chọn chế độ hiển thị
   (UNLISTED / PRIVATE / PUBLIC) -> Xuất bản và lấy link video.
4. Chụp ảnh bằng chứng gửi về Telegram.
=============================================================================
"""
from __future__ import annotations
from nova_media_quality import editorial_block_reason

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urljoin
from pathlib import Path
from typing import Any, Dict, Optional

try:
    from playwright.sync_api import sync_playwright, BrowserContext, Page, TimeoutError as PlaywrightTimeoutError
except ImportError:
    print("[ERROR] Chua cai dat thu vien playwright trong moi truong Python hien tai.")
    print("Chay lenh: .venv\\Scripts\\python.exe -m pip install playwright")
    sys.exit(1)

try:
    from tools.publish_dedup_guard import PublishAccountLock, find_recent_duplicate, record_published
except ImportError:
    from publish_dedup_guard import PublishAccountLock, find_recent_duplicate, record_published

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROFILES_DIR = DATA_DIR / "youtube_profiles"
LOGS_DIR = DATA_DIR / "youtube_logs"
ACCOUNTS_FILE = DATA_DIR / "youtube_pw_accounts.json"

PROFILES_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
TELEGRAM_API_PORT = os.environ.get("JAVIS_PORT", "7788")


def send_telegram_file(file_path: Path | str, caption: str = "", chat_id: str = DEFAULT_TELEGRAM_CHAT_ID) -> bool:
    """Gui anh/tep bang chung ve Telegram qua server noi bo."""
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
        print(f"[WARN] Khong the gui Telegram file: {e}")
        return False


def load_accounts() -> Dict[str, Any]:
    """Doc danh sach kenh YouTube da luu."""
    if not ACCOUNTS_FILE.exists():
        initial = {"accounts": {}, "updated_at": datetime.datetime.now().isoformat()}
        save_accounts(initial)
        return initial
    try:
        return json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"accounts": {}, "updated_at": datetime.datetime.now().isoformat()}


def save_accounts(data: Dict[str, Any]) -> None:
    """Luu danh sach kenh YouTube."""
    data["updated_at"] = datetime.datetime.now().isoformat()
    ACCOUNTS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_profile_key(account_id: str) -> str:
    """Tra ve khoa Chrome Profile dung chung (ho tro field 'profile' trong accounts.json)."""
    data = load_accounts()
    profile_key = data.get("accounts", {}).get(account_id, {}).get("profile") or account_id
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", profile_key.strip().lower())


def get_profile_path(account_id: str) -> Path:
    """Tra ve thu muc Chrome Profile cua kenh (ho tro dung chung profile qua field 'profile')."""
    profile_dir = PROFILES_DIR / get_profile_key(account_id)
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


def _studio_url(account_id: str) -> str:
    """Tra ve URL YouTube Studio dung theo channel_id neu da luu."""
    data = load_accounts()
    cid = data.get("accounts", {}).get(account_id, {}).get("channel_id", "")
    if cid:
        return f"https://studio.youtube.com/channel/{cid}"
    return "https://studio.youtube.com"


def get_browser_context(playwright_instance, profile_dir: Path, headless: bool = True) -> BrowserContext:
    """Khoi tao Chrome persistent context voi co han che bi nhan dien automation."""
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
    ctx_kwargs: Dict[str, Any] = {
        "user_data_dir": str(profile_dir.resolve()),
        "channel": "chrome",
        "headless": headless,
        "args": args,
        "viewport": None if not headless else {"width": 1440, "height": 900},
    }
    if headless:
        ctx_kwargs["user_agent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/134.0.0.0 Safari/537.36"
        )
    for attempt in range(3):
        try:
            return playwright_instance.chromium.launch_persistent_context(**ctx_kwargs)
        except Exception as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(5)
    raise last_err  # type: ignore[misc]


def _is_studio_logged_in(page: Page) -> bool:
    """Kiem tra da vao duoc trang quan tri kenh YouTube Studio chua."""
    url = (page.url or "").lower()
    if "accounts.google.com" in url or "signin" in url:
        return False
    if "studio.youtube.com" in url:
        try:
            create_btn = page.locator(
                "#create-icon, ytcp-header #create-icon, "
                "button[aria-label*='Tạo'], button[aria-label*='Create'], "
                "#entity-name, ytcp-home-page"
            )
            if create_btn.count() > 0:
                return True
        except Exception:
            pass
        if "studio.youtube.com/channel/" in url:
            return True
    return False


def _extract_channel_id(url: str) -> str:
    m = re.search(r"studio\.youtube\.com/channel/([^/?#]+)", url or "", re.IGNORECASE)
    return m.group(1) if m else ""


def login_account(
    account_id: str,
    timeout_seconds: int = 300,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    headless: bool = False,
) -> Dict[str, Any]:
    """Mo Chrome len YouTube Studio de nguoi dung dang nhap va luu phien."""
    profile_dir = get_profile_path(account_id)
    print(f"Mo trinh duyet dang nhap YouTube Studio cho kenh [{account_id}]...")
    print(f"Profile: {profile_dir}")

    with sync_playwright() as p:
        context = get_browser_context(p, profile_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            print(f"[WARN] Load studio.youtube.com cham: {e}")

        deadline = time.time() + timeout_seconds
        logged_in = False
        while time.time() < deadline:
            time.sleep(2)
            try:
                if _is_studio_logged_in(page):
                    # Cho them 2s cho giao dien on dinh
                    time.sleep(2)
                    logged_in = True
                    break
            except Exception:
                pass

        if not logged_in:
            shot = LOGS_DIR / f"login_timeout_{account_id}.png"
            try:
                page.screenshot(path=str(shot))
            except Exception:
                pass
            context.close()
            return {"success": False, "error": f"Het thoi gian cho dang nhap ({timeout_seconds}s)", "screenshot": str(shot)}

        channel_id = _extract_channel_id(page.url)
        channel_name = ""
        try:
            name_el = page.locator("#channel-name, ytcp-navigation-drawer #entity-name").first
            if name_el.count() > 0:
                channel_name = name_el.inner_text(timeout=3000).strip()
        except Exception:
            pass

        shot = LOGS_DIR / f"login_ok_{account_id}.png"
        try:
            page.screenshot(path=str(shot))
        except Exception:
            pass

        data = load_accounts()
        data.setdefault("accounts", {})[account_id] = {
            "status": "active",
            "channel_id": channel_id,
            "channel_name": channel_name,
            "last_login": datetime.datetime.now().isoformat(),
            "total_posts": data.get("accounts", {}).get(account_id, {}).get("total_posts", 0),
        }
        save_accounts(data)

        send_telegram_file(
            shot,
            caption=f"Da dang nhap va luu phien YouTube Studio [{account_id}] ({channel_name or channel_id}) thanh cong.",
            chat_id=chat_id,
        )
        context.close()
        return {
            "success": True,
            "account": account_id,
            "channel_id": channel_id,
            "channel_name": channel_name,
            "screenshot": str(shot),
        }


def check_session(account_id: str, cdp_url: str = "", headless: bool = True) -> Dict[str, Any]:
    """Kiem tra phien dang nhap YouTube Studio con song hay khong."""
    with sync_playwright() as p:
        browser = None
        context = None
        page = None
        try:
            if cdp_url:
                browser = p.chromium.connect_over_cdp(cdp_url, timeout=10000)
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = context.new_page()
            else:
                profile_dir = get_profile_path(account_id)
                context = get_browser_context(p, profile_dir, headless=headless)
                page = context.pages[0] if context.pages else context.new_page()

            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=45000)
            time.sleep(4)
            ok = _is_studio_logged_in(page)
            channel_id = _extract_channel_id(page.url)
            url = page.url
            if cdp_url:
                page.close()
            else:
                context.close()
            return {"success": ok, "account": account_id, "channel_id": channel_id, "url": url, "cdp": cdp_url or None}
        except Exception as e:
            if cdp_url and page:
                try:
                    page.close()
                except Exception:
                    pass
            elif context and not cdp_url:
                try:
                    context.close()
                except Exception:
                    pass
            return {"success": False, "account": account_id, "error": str(e)}


def _click_first_visible(page: Page, selectors: list[str], timeout_ms: int = 5000) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=timeout_ms):
                loc.click(timeout=timeout_ms)
                return True
        except Exception:
            continue
    return False


def _wait_and_click_enabled(page: Page, selector: str, timeout_sec: int = 180) -> None:
    """Doi nut hien thi va het trang thai disabled/aria-disabled truoc khi bam."""
    deadline = time.time() + timeout_sec
    btn = page.locator(selector).first
    btn.wait_for(state="visible", timeout=min(30000, timeout_sec * 1000))
    while time.time() < deadline:
        try:
            aria_dis = (btn.get_attribute("aria-disabled") or "").lower()
            is_dis = btn.get_attribute("disabled") is not None
            if aria_dis != "true" and not is_dis and btn.is_enabled():
                btn.click()
                return
        except Exception:
            pass
        time.sleep(1.5)
    btn.click()


def _resolve_thumbnail_file(video_file: Path, explicit_thumb: str = "") -> Optional[Path]:
    """Tim file thumbnail di kem video (chi dinh, trong .json, hoac -thumb.jpg/-preview.jpg)."""
    if explicit_thumb:
        p = Path(explicit_thumb).resolve()
        if p.exists() and p.stat().st_size > 5000:
            return p
    meta_json = video_file.with_suffix(".json")
    if meta_json.exists():
        try:
            meta = json.loads(meta_json.read_text(encoding="utf-8"))
            t = str(meta.get("thumbnail") or "").strip()
            if t:
                tp = Path(t)
                if not tp.is_absolute():
                    tp = video_file.parent / tp
                if tp.exists() and tp.stat().st_size > 5000:
                    return tp.resolve()
        except Exception:
            pass
    for cand in (
        video_file.with_name(f"{video_file.stem}-thumb.jpg"),
        video_file.with_name(f"{video_file.stem}-thumb.png"),
        video_file.with_name(f"{video_file.stem}.thumb.jpg"),
        video_file.with_name(f"{video_file.stem}-preview.jpg"),
    ):
        if cand.exists() and cand.stat().st_size > 5000:
            return cand.resolve()
    return None


def _long_video_duration(video_file):
    ffprobe = shutil.which('ffprobe')
    if not ffprobe:
        raise RuntimeError('ffprobe is required to verify long-video duration before upload')
    proc = subprocess.run([ffprobe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(video_file)],
                          capture_output=True, text=True, timeout=30,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    if proc.returncode:
        raise RuntimeError('Cannot verify long-video duration')
    duration = float(json.loads(proc.stdout)['format']['duration'])
    if not 0 < duration < float('inf'):
        raise ValueError('Invalid long-video duration')
    return duration


def _intermediate_features_enabled(text):
    match = re.search(r'2\. Intermediate features(.*?)(?:3\. Advanced features|$)', text, re.S)
    if not match:
        raise ValueError('Cannot verify Intermediate features status')
    lines = [line.strip() for line in match.group(1).splitlines()]
    if 'Enabled' in lines:
        return True
    if 'Eligible' in lines or 'Disabled' in lines:
        return False
    raise ValueError('Unknown Intermediate features status')


def _check_long_upload_access(page):
    page.get_by_text('Settings', exact=True).click(timeout=15000)
    page.get_by_text('Channel', exact=True).click(timeout=15000)
    page.get_by_text('Feature eligibility', exact=True).click(timeout=15000)
    page.wait_for_function("document.body.innerText.includes('Videos over 15 minutes')", timeout=15000)
    try:
        deadline = time.monotonic() + 15
        while True:
            try:
                return _intermediate_features_enabled(page.locator('body').inner_text())
            except ValueError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
    finally:
        page.get_by_role('button', name='Close', exact=True).last.click(timeout=15000)


def _start_new_upload(page, video_file):
    clicked_create = _click_first_visible(
        page,
        [
            "#create-icon",
            "ytcp-header #create-icon",
            "button[aria-label*='Tạo']",
            "button[aria-label*='Create']",
        ],
        timeout_ms=8000,
    )
    if clicked_create:
        time.sleep(1)
        _click_first_visible(
            page,
            [
                "#text-item-0",
                "tp-yt-paper-item:has-text('Tải video lên')",
                "tp-yt-paper-item:has-text('Upload videos')",
            ],
            timeout_ms=6000,
        )
    else:
        # Thu bam truc tiep nut upload tren dashboard neu kenh chua co video
        _click_first_visible(
            page,
            [
                "#upload-button",
                "ytcp-button:has-text('Tải video lên')",
                "ytcp-button:has-text('Upload videos')",
            ],
            timeout_ms=6000,
        )

    time.sleep(2)
    file_input = page.locator("ytcp-uploads-file-picker input[type='file'], input[type='file']").first
    try:
        file_input.wait_for(state="attached", timeout=30000)
    except Exception:
        # Retry clicking Upload button once if Studio dialog was slow to open
        try:
            page.locator("ytcp-button:has-text('Tạo'), ytcp-button:has-text('Create'), ytcp-button:has-text('Tải video lên'), ytcp-button:has-text('Upload videos')").first.click(timeout=5000)
            time.sleep(2)
        except Exception:
            pass
        file_input.wait_for(state="attached", timeout=30000)
    file_input.set_input_files(str(video_file))
    print(f"Da nap file video: {video_file.name}")



def _next_video_page(page) -> bool:
    button = page.locator('#navigate-after').first
    if not button.count():
        raise RuntimeError('Cannot verify Studio pagination; refusing a new long upload')
    if button.get_attribute('disabled') is not None or button.get_attribute('aria-disabled') == 'true':
        return False
    before = '\n'.join(page.locator('ytcp-video-row').all_inner_texts())
    button.click(force=True, timeout=15000)
    page.wait_for_function("before => [...document.querySelectorAll('ytcp-video-row')].map(e=>e.innerText).join('\\n') !== before", arg=before, timeout=15000)
    return True


def _find_existing_long_upload(page, video_file: Path, title: str):
    list_url = page.url
    matches = []
    current = 0
    names = {title, video_file.name, video_file.stem}
    while True:
        for index, row in enumerate(page.locator('ytcp-video-row').all()):
            lines = [s.strip() for s in row.inner_text(timeout=3000).splitlines() if s.strip()]
            if names.intersection(lines):
                matches.append((current, index))
        if len(matches) > 1:
            raise RuntimeError('Multiple existing long videos match title/file; inspect before retry')
        if not _next_video_page(page):
            break
        current += 1
        if current >= 100:
            raise RuntimeError('Studio scan limit reached; refusing unverified new upload')
    if not matches:
        return None
    target_page, index = matches[0]
    if current != target_page:
        page.goto(list_url, wait_until='domcontentloaded', timeout=45000)
        page.locator('ytcp-video-row').first.wait_for(state='visible', timeout=15000)
        for _ in range(target_page):
            if not _next_video_page(page):
                raise RuntimeError('Studio pages changed during verification')
    row = page.locator('ytcp-video-row').nth(index)
    if not names.intersection(s.strip() for s in row.inner_text(timeout=3000).splitlines()):
        raise RuntimeError('Studio row changed during verification')
    return row


def _existing_processing_receipt(account_id, video_file, title):
    """Reserve a known completed transfer before any new browser/upload starts."""
    path = DATA_DIR / 'youtube_pending_uploads' / f'{account_id}-{video_file.stem}.json'
    try:
        item = json.loads(path.read_text(encoding='utf-8'))
        if (isinstance(item, dict) and item.get('account') == account_id
                and Path(item.get('video', '')).resolve() == video_file.resolve()
                and isinstance(item.get('title'), str)
                and item.get('title', '').strip() == title.strip()[:100]
                and item.get('upload_complete') is True
                and item.get('pending') is True
                and ((item.get('status') == 'highlight_draft_thumbnail_pending'
                      and item.get('do_not_reupload') is True)
                     or (item.get('publish_requested') is True and item.get('status') == 'processing'
                         and re.match(r'^https://(?:youtube\.com/shorts/|youtu\.be/)[A-Za-z0-9_-]+$', item.get('video_url', ''))))):
            return item
    except (OSError, ValueError, TypeError):
        pass
    return None


def _save_processing_receipt(account_id, video_file, title, video_url):
    item = {'success': True, 'pending': True, 'status': 'processing', 'account': account_id,
            'video': str(video_file), 'title': title, 'video_url': video_url,
            'upload_complete': True, 'publish_requested': True,
            'checked_at': datetime.datetime.now().isoformat(),
            'note': 'Upload complete; YouTube is processing SD. Verify this video; do not upload another copy.'}
    folder = DATA_DIR / 'youtube_pending_uploads'
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / f'{account_id}-{video_file.stem}.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)
    return item


def _fill_studio_textbox(box, text: str, limit: int) -> None:
    # Studio's animated upload dialog can keep click/scroll stability checks pending.
    box.fill(text.strip()[:limit], force=True, timeout=15000)


def _finish_resumed_editor(page, privacy, account_id, video_file, title, screenshot):
    # Resume upload may open /video/ID/edit, which has Save, not the upload wizard's Next.
    _wait_for_upload_transfer(page)
    trigger = page.locator('ytcp-video-metadata-visibility ytcp-text-dropdown-trigger, ytcp-video-metadata-visibility').first
    trigger.wait_for(state='visible', timeout=15000)
    trigger.click(force=True, timeout=15000)
    radio = page.locator(f"tp-yt-paper-radio-button[name='{privacy}']").first
    radio.wait_for(state='visible', timeout=15000)
    radio.click(force=True, timeout=15000)
    done = page.locator('#save-button').first
    if done.count() and done.get_attribute('disabled') is None and done.get_attribute('aria-disabled') != 'true':
        done.click(force=True, timeout=15000)
    else:
        page.keyboard.press('Escape')
    save = page.locator('ytcp-button#save, button#save').first
    if save.count() and save.get_attribute('disabled') is None and save.get_attribute('aria-disabled') != 'true':
        save.click(force=True, timeout=15000)
    time.sleep(3)
    page.screenshot(path=str(screenshot))
    video_id = re.search(r'/video/([^/]+)/', page.url).group(1)
    item = _save_processing_receipt(account_id, video_file, title, 'https://youtu.be/' + video_id)
    item['screenshot'] = str(screenshot)
    return item


def _upload_transfer_state(text: str) -> str:
    text = text.lower()
    if any(s in text for s in ('upload interrupted', 'upload failed', 'tải lên bị gián đoạn', 'tải lên không thành công')):
        return 'failed'
    if any(s in text for s in ('upload complete', 'uploaded successfully', 'đã tải lên xong', 'tải lên hoàn tất')):
        return 'complete'
    if any(s in text for s in ('uploading', 'đang tải lên')) or re.search(r'\d+\s*%\s*uploaded', text):
        return 'uploading'
    if any(s in text for s in ('processing', 'checks complete', 'no issues found', 'đang xử lý', 'kiểm tra xong', 'đã xử lý xong')):
        return 'complete'
    return 'unknown'


def _wait_for_upload_transfer(page, timeout_sec: int = 1800) -> None:
    deadline = time.monotonic() + timeout_sec
    previous = None
    while time.monotonic() < deadline:
        texts = page.locator('ytcp-video-upload-progress:visible, .progress-label:visible').all_inner_texts()
        text = ' | '.join(texts)
        if not text.strip():
            text = ' | '.join(page.locator('ytcp-uploads-dialog #dialog:visible').all_inner_texts())
        if not text.strip() and re.search(r'/video/[^/]+/edit', page.url):
            text = page.locator('body').inner_text(timeout=3000)
        state = _upload_transfer_state(text)
        if text != previous:
            print('Upload transfer: ' + text[-400:], flush=True)
            previous = text
        if state == 'complete':
            return
        if state == 'failed':
            raise RuntimeError('YouTube transfer interrupted: ' + text[:400])
        time.sleep(3)
    raise TimeoutError('YouTube upload transfer not complete; inspect existing draft before retry: ' + str(previous))


def upload_and_publish(
    account_id: str,
    video_path: str,
    title: str,
    description: str = "",
    privacy: str = "UNLISTED",
    headless: bool = True,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
    cdp_url: str = "",
    force: bool = False,
    thumbnail_path: str = "",
) -> Dict[str, Any]:
    """Tai video len YouTube Studio va xuat ban theo che do chi dinh."""
    video_file = Path(video_path).resolve()
    content_hold = editorial_block_reason(video_file)
    if content_hold:
        return {"success":False,"editorial_hold":True,"error":content_hold}

    if not video_file.is_file():
        return {"success": False, "error": f"Khong tim thay file video: {video_file}"}
    thumb_file = _resolve_thumbnail_file(video_file, thumbnail_path)
    try:
        from la_sport_highlight_policy import highlight_path, highlights_only
    except ModuleNotFoundError:
        from tools.la_sport_highlight_policy import highlight_path, highlights_only
    require_thumbnail = highlight_path(video_file) and highlights_only()
    if require_thumbnail:
        approved_thumb = video_file.with_name(video_file.stem + "-thumb.jpg").resolve()
        if thumb_file != approved_thumb:
            return {"success": False, "error": "L&A Sport: phải dùng đúng ảnh bìa của gói highlight."}

    pending = _existing_processing_receipt(account_id, video_file, title)
    if pending:
        return pending  # Even --force must not duplicate an unsettled upload.

    if not force:
        dup = find_recent_duplicate(
            "youtube",
            account_id,
            media_path=video_file,
            title_or_caption=title,
        )
        if dup:
            return {
                "success": True,
                "skipped": True,
                "duplicate_blocked": True,
                "account": account_id,
                "title": title.strip()[:100],
                "video_url": dup.get("result_url", ""),
                "reason": f"Chong trung lap YouTube: video/tieu de da dang luc {dup.get('at')}",
            }

    privacy = privacy.upper()
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    profile_lock_key = f"profile_{get_profile_key(account_id)}"
    with PublishAccountLock("youtube", profile_lock_key, stale_sec=3600, wait_sec=180) as pub_lock:
        if not pub_lock.acquired:
            return {"success": False, "error": f"Dang co tien trinh khac su dung ho so Chrome YouTube [{profile_lock_key}]."}
        return _upload_and_publish_inner(
            account_id=account_id,
            video_file=video_file,
            title=title,
            description=description,
            privacy=privacy,
            headless=headless,
            chat_id=chat_id,
            cdp_url=cdp_url,
            ts=ts,
            thumb_file=thumb_file,
            require_thumbnail=require_thumbnail,
        )


def _upload_and_publish_inner(
    account_id: str,
    video_file: Path,
    title: str,
    description: str,
    privacy: str,
    headless: bool,
    chat_id: str,
    cdp_url: str,
    ts: str,
    thumb_file: Optional[Path] = None,
    require_thumbnail: bool = False,
) -> Dict[str, Any]:
    with sync_playwright() as p:
        browser = None
        context = None
        page = None
        try:
            if cdp_url:
                browser = p.chromium.connect_over_cdp(cdp_url, timeout=10000)
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = context.new_page()
            else:
                profile_dir = get_profile_path(account_id)
                context = get_browser_context(p, profile_dir, headless=headless)
                page = context.pages[0] if context.pages else context.new_page()

            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=60000)
            time.sleep(4)
            _click_first_visible(
                page,
                [
                    "a:has-text('SKIP TO YOUTUBE STUDIO')",
                    "button:has-text('SKIP TO YOUTUBE STUDIO')",
                    ":text('SKIP TO YOUTUBE STUDIO')",
                    ":text('Chuyển thẳng đến YouTube Studio')",
                ],
                timeout_ms=2500,
            )
            time.sleep(2)

            if not _is_studio_logged_in(page):
                shot = LOGS_DIR / f"need_login_{account_id}_{ts}.png"
                page.screenshot(path=str(shot))
                if cdp_url:
                    page.close()
                else:
                    context.close()
                return {
                    "success": False,
                    "error": "Chua dang nhap hoac phien YouTube Studio da het han. Can chay lenh login.",
                    "screenshot": str(shot),
                }

            resumed = False
            clean_title = title.strip()[:100]
            if video_file.name.startswith('long-'):
                duration = _long_video_duration(video_file)
                if duration > 900 and not _check_long_upload_access(page):
                    shot = LOGS_DIR / f'long_access_required_{account_id}_{ts}.png'
                    page.screenshot(path=str(shot))
                    if cdp_url:
                        page.close()
                    else:
                        context.close()
                    return {'success': False, 'blocked': True, 'needs_user_action': True,
                            'account': account_id, 'duration_seconds': duration,
                            'error': 'Intermediate features is not enabled. Verify the channel phone number before uploading videos over 15 minutes.',
                            'verification_url': 'https://www.youtube.com/verify', 'screenshot': str(shot)}
                channel_id = _resolve_channel_id(page, account_id)
                if not channel_id:
                    raise RuntimeError('Cannot verify target channel before long upload')
                page.goto(f'https://studio.youtube.com/channel/{channel_id}/videos/upload', wait_until='domcontentloaded', timeout=45000)
                page.locator('ytcp-video-row').first.wait_for(state='visible', timeout=15000)
                row = _find_existing_long_upload(page, video_file, clean_title)
                if row is not None:
                    # Studio initially paints cached Pending/Edit-draft before the
                    # server changes an interrupted transfer to Resume upload.
                    previous = None
                    stable_since = time.monotonic()
                    deadline = time.monotonic() + 20
                    while time.monotonic() < deadline:
                        current = row.inner_text(timeout=3000)
                        if current != previous:
                            stable_since = time.monotonic()
                            previous = current
                        if time.monotonic() - stable_since >= 5:
                            break
                        time.sleep(1)
                    resume = row.get_by_text(re.compile(r'^(Resume upload|Tiếp tục tải lên)$', re.I)).first
                    edit_draft = row.get_by_text(re.compile(r'^(Edit draft|Chỉnh sửa bản nháp)$', re.I)).first
                    if resume.count() and resume.is_visible():
                        with page.expect_file_chooser(timeout=15000) as chooser:
                            resume.click(force=True, timeout=15000)
                        chooser.value.set_files(str(video_file))
                    elif edit_draft.count() and edit_draft.is_visible():
                        edit_draft.click(force=True, timeout=15000)
                    else:
                        # Chrome can automatically resume its retained upload queue.
                        # Keep that same browser alive and finish the existing ID.
                        lines = [s.strip() for s in row.inner_text(timeout=3000).splitlines()]
                        link = row.locator("a[href*='/video/'][href*='/edit']").first
                        if 'Public' in lines or 'Công khai' in lines or not link.count():
                            raise RuntimeError('Existing long video found; inspect public/status instead of uploading another copy')
                        href = link.get_attribute('href') or ''
                        if not re.search(r'/video/[A-Za-z0-9_-]{11}/edit', href):
                            raise RuntimeError('Existing upload ID could not be verified')
                        page.goto(urljoin(page.url, href), wait_until='domcontentloaded', timeout=45000)
                    resumed = True
                    print('Continuing existing long upload/draft; no new video created.', flush=True)

            # Mo hop thoai tai video len chi khi chua co ban dang tai bi gian doan.
            if not resumed:
                _start_new_upload(page, video_file)

            # Cho hop thoai chi tiet video mo ra
            title_box = page.locator("#title-textarea #textbox, ytcp-social-suggestions-textbox#title-textarea div#textbox").first
            title_box.wait_for(state="visible", timeout=30000)
            time.sleep(1.5)

            # Dien tieu de (toi da 100 ky tu)
            _fill_studio_textbox(title_box, clean_title, 100)
            print(f"Da dien tieu de: {clean_title}")

            # Dien mo ta
            if description:
                desc_box = page.locator("#description-textarea #textbox, ytcp-social-suggestions-textbox#description-textarea div#textbox").first
                if desc_box.count() > 0:
                    _fill_studio_textbox(desc_box, description, 5000)
                    print("Da dien mo ta.")

            # Only a confirmed custom thumbnail allows an L&A highlight to proceed.
            thumbnail_confirmed = False
            custom_images = page.locator(
                "ytcp-thumbnail-uploader img, #custom-thumbnail img, "
                "ytcp-thumbnail[is-custom] img, ytcp-video-thumbnail-editor img[alt*='custom' i]"
            )
            before_images = custom_images.evaluate_all(
                "(nodes) => nodes.map(img => img.currentSrc || img.src).filter(Boolean)"
            ) if require_thumbnail else []
            if thumb_file and thumb_file.is_file():
                try:
                    thumb_input = page.locator(
                        "ytcp-video-thumbnail-editor input[type='file'], "
                        "ytcp-thumbnails-compact-editor-uploader input[type='file'], "
                        "#still-picker input[type='file'], "
                        "input[type='file'][accept*='image']"
                    ).first
                    if thumb_input.count() > 0:
                        thumb_input.set_input_files(str(thumb_file))
                        time.sleep(2.0)
                        print(f"Da nap thumbnail: {thumb_file.name}")
                        if require_thumbnail:
                            deadline = time.monotonic() + 14
                            while time.monotonic() < deadline:
                                after_images = custom_images.evaluate_all(
                                    "(nodes) => nodes.filter(img => img.complete && img.naturalWidth > 0)"
                                    ".map(img => img.currentSrc || img.src).filter(Boolean)"
                                )
                                if any(url not in before_images for url in after_images):
                                    thumbnail_confirmed = True
                                    break
                                time.sleep(0.5)
                except Exception as thumb_exc:
                    print(f"[WARN] Bo qua upload thumbnail: {thumb_exc}")

            if require_thumbnail and not thumbnail_confirmed:
                shot = LOGS_DIR / f"highlight_thumbnail_pending_{account_id}_{ts}.png"
                page.screenshot(path=str(shot))
                links = page.locator(
                    "ytcp-uploads-dialog a[href*='youtu.be/'], ytcp-uploads-dialog a[href*='youtube.com/shorts/'], "
                    "ytcp-uploads-dialog a[href*='youtube.com/watch']"
                ).evaluate_all("(nodes) => nodes.map(a => a.href)")
                item = {"success": False, "pending": True, "status": "highlight_draft_thumbnail_pending",
                        "account": account_id, "video": str(video_file), "title": clean_title,
                        "video_url": next(iter(links), ""), "publish_requested": False,
                        "do_not_reupload": True, "checked_at": datetime.datetime.now().isoformat(),
                        "screenshot": str(shot),
                        "error": "L&A Sport: Studio chưa xác nhận ảnh bìa đã chọn. Giữ mục tải hiện có."}
                folder = DATA_DIR / 'youtube_pending_uploads'
                folder.mkdir(exist_ok=True, parents=True)
                receipt = folder / f'{account_id}-{video_file.stem}.json'
                temp = receipt.with_suffix('.tmp')
                temp.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding='utf-8')
                temp.replace(receipt)
                if cdp_url:
                    page.close()
                else:
                    context.close()
                return item

            # Chon "Khong, day khong phai la noi dung danh cho tre em"
            not_kids = page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").first
            if not_kids.count() > 0:
                not_kids.click(force=True, timeout=15000)
                print("Da chon: Khong danh cho tre em.")

            if resumed and re.search(r'/video/[^/]+/edit', page.url):
                shot = LOGS_DIR / f'pending_editor_{account_id}_{ts}.png'
                item = _finish_resumed_editor(page, privacy, account_id, video_file, clean_title, shot)
                if cdp_url:
                    page.close()
                else:
                    context.close()
                return item

            # Bam Tiep (Next) 3 lan de sang buoc Che do hien thi (Visibility)
            for step_idx in range(3):
                time.sleep(1.5)
                _wait_and_click_enabled(page, "#next-button", timeout_sec=60)
                print(f"Da bam Tiep buoc {step_idx + 1}/3")

            time.sleep(2)
            # Chon che do hien thi
            privacy_name_map = {
                "PUBLIC": "PUBLIC",
                "UNLISTED": "UNLISTED",
                "PRIVATE": "PRIVATE",
            }
            radio_name = privacy_name_map.get(privacy, "UNLISTED")
            vis_radio = page.locator(f"tp-yt-paper-radio-button[name='{radio_name}']").first
            vis_radio.wait_for(state="visible", timeout=15000)
            vis_radio.click()
            print(f"Da chon che do hien thi: {radio_name}")

            # A large file must finish transferring before publication/browser shutdown.
            _wait_for_upload_transfer(page)

            # Lay du phong link ben trong hop thoai upload (neu da sinh ID)
            video_url = ""
            try:
                dlg_link = page.locator(
                    "ytcp-uploads-dialog a[href*='youtu.be/'], "
                    "ytcp-uploads-dialog a[href*='youtube.com/shorts/'], "
                    "ytcp-uploads-dialog a[href*='youtube.com/watch']"
                ).first
                if dlg_link.count() > 0:
                    href = (dlg_link.get_attribute("href") or "").strip()
                    if href:
                        video_url = href
            except Exception:
                pass

            _wait_and_click_enabled(page, "#done-button", timeout_sec=180)
            print("Da bam Luu / Xuat ban.")
            time.sleep(2.5)

            # Cho hop thoai xac nhan chia se (ytcp-video-share-dialog) hoac hop thoai upload dong han.
            # Neu YouTube bat popup "We're still checking your content", bam ngay "Publish anyway" / "Van xuat ban".
            def _check_published_state() -> tuple[bool, str]:
                found_url = ""
                share_dlg = page.locator("ytcp-video-share-dialog").first
                share_link_loc = page.locator(
                    "ytcp-video-share-dialog a[href*='youtu.be/'], "
                    "ytcp-video-share-dialog a[href*='youtube.com/shorts/'], "
                    "ytcp-video-share-dialog a[href*='youtube.com/watch'], "
                    "a[href*='youtube.com/shorts/'][href*='feature=share'], "
                    "a[href*='youtu.be/'][href*='feature=share']"
                ).first
                share_url_el = page.locator("ytcp-video-share-dialog #share-url, #share-url").first
                is_share_visible = False
                for loc in (
                    share_dlg,
                    page.get_by_text("Video published", exact=False).first,
                    page.get_by_text("Video đã xuất bản", exact=False).first,
                    share_link_loc,
                ):
                    try:
                        if loc.count() > 0 and loc.is_visible(timeout=400):
                            is_share_visible = True
                            break
                    except Exception:
                        pass
                if is_share_visible:
                    try:
                        if share_link_loc.count() > 0:
                            href = (share_link_loc.get_attribute("href") or "").strip()
                            if href:
                                found_url = href.split("?")[0]
                    except Exception:
                        pass
                    if not found_url:
                        try:
                            if share_url_el.count() > 0:
                                txt_url = (share_url_el.inner_text(timeout=500) or "").strip()
                                if "youtu" in txt_url:
                                    found_url = txt_url.split("?")[0]
                        except Exception:
                            pass
                    return True, found_url
                try:
                    inner_dlg = page.locator("ytcp-uploads-dialog #dialog, ytcp-uploads-dialog #done-button").first
                    if inner_dlg.count() == 0 or not inner_dlg.is_visible(timeout=400):
                        return True, ""
                except Exception:
                    pass
                return False, ""

            # Long SD processing can take several minutes after all bytes arrive.
            confirm_deadline = time.time() + (600 if video_file.name.startswith('long-') else 120)
            published_confirmed = False
            while time.time() < confirm_deadline:
                try:
                    clicked_pa = False
                    for pa_sel in (
                        "ytcp-prechecks-warning-dialog ytcp-button:has-text('Publish anyway')",
                        "ytcp-prechecks-warning-dialog button:has-text('Publish anyway')",
                        "ytcp-confirmation-dialog ytcp-button:has-text('Publish anyway')",
                        "ytcp-confirmation-dialog ytcp-button:has-text('Vẫn xuất bản')",
                        "ytcp-button:has-text('Publish anyway')",
                        "ytcp-button:has-text('Vẫn xuất bản')",
                        "button:has-text('Publish anyway')",
                        "button:has-text('Vẫn xuất bản')",
                        "[aria-label='Publish anyway']",
                        "[aria-label='Vẫn xuất bản']",
                    ):
                        pa_btn = page.locator(pa_sel).first
                        if pa_btn.count() > 0 and pa_btn.is_visible(timeout=400):
                            pa_btn.click()
                            print("Da bam xac nhan: Publish anyway / Van xuat ban.")
                            clicked_pa = True
                            time.sleep(2.5)
                            break
                    if clicked_pa:
                        continue

                    is_pub, extracted_url = _check_published_state()
                    if is_pub:
                        published_confirmed = True
                        if extracted_url:
                            video_url = extracted_url
                        break
                except Exception:
                    pass
                time.sleep(1.5)

            time.sleep(2)
            if not published_confirmed:
                is_pub, extracted_url = _check_published_state()
                if is_pub:
                    published_confirmed = True
                    if extracted_url and not video_url:
                        video_url = extracted_url
            shot = LOGS_DIR / f"post_ok_{account_id}_{ts}.png"
            page.screenshot(path=str(shot))

            if not published_confirmed:
                processing = page.locator(":text-is('Video processing'):visible, :text-is('Video đang xử lý'):visible").first
                if processing.count() and processing.is_visible():
                    item = _save_processing_receipt(account_id, video_file, clean_title, video_url)
                    item['screenshot'] = str(shot)
                    if cdp_url:
                        page.close()
                    else:
                        context.close()
                    return item
                if cdp_url:
                    page.close()
                else:
                    context.close()
                return {
                    "success": False,
                    "error": "Hop thoai xuat ban YouTube van chua dong (co the bi ket ban nhap).",
                    "screenshot": str(shot),
                }

            # Cap nhat bo dem va so chong trung lap
            data = load_accounts()
            acc = data.setdefault("accounts", {}).setdefault(account_id, {"status": "active", "total_posts": 0})
            acc["total_posts"] = int(acc.get("total_posts", 0)) + 1
            acc["last_post"] = datetime.datetime.now().isoformat()
            save_accounts(data)

            record_published(
                "youtube",
                account_id,
                media_path=video_file,
                title_or_caption=clean_title,
                result_url=video_url,
            )

            if os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
                send_telegram_file(
                    shot,
                    caption=f"Da dang video len YouTube [{account_id}] ({radio_name})\nTieu de: {clean_title}\nLink: {video_url or '(xem trong YouTube Studio)'}",
                    chat_id=chat_id,
                )
            if cdp_url:
                page.close()
            else:
                context.close()
            return {
                "success": True,
                "account": account_id,
                "privacy": radio_name,
                "title": clean_title,
                "video_url": video_url,
                "screenshot": str(shot),
            }
        except Exception as e:
            err_shot = LOGS_DIR / f"post_err_{account_id}_{ts}.png"
            if page:
                try:
                    page.screenshot(path=str(err_shot))
                except Exception:
                    pass
            if cdp_url and page:
                try:
                    page.close()
                except Exception:
                    pass
            elif context and not cdp_url:
                try:
                    context.close()
                except Exception:
                    pass
            return {"success": False, "error": str(e), "screenshot": str(err_shot)}


def _open_studio_page(playwright_instance, account_id: str, cdp_url: str = "", headless: bool = False):
    """Mo trang YouTube Studio da dang nhap, tra ve (context_or_browser, page, is_cdp)."""
    if cdp_url:
        browser = playwright_instance.chromium.connect_over_cdp(cdp_url, timeout=10000)
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.new_page()
        return context, page, True
    profile_dir = get_profile_path(account_id)
    context = get_browser_context(playwright_instance, profile_dir, headless=headless)
    page = context.pages[0] if context.pages else context.new_page()
    return context, page, False


def _close_studio_session(context, page, is_cdp: bool) -> None:
    """Dong tab (neu CDP) hoac dong context (neu profile rieng)."""
    try:
        if is_cdp and page:
            page.close()
        elif context and not is_cdp:
            context.close()
    except Exception:
        pass


def _resolve_channel_id(page: Page, account_id: str) -> str:
    """Lay channel_id tu URL hien tai hoac tu file tai khoan."""
    cid = _extract_channel_id(page.url)
    if cid:
        return cid
    data = load_accounts()
    return data.get("accounts", {}).get(account_id, {}).get("channel_id", "")


def list_videos(
    account_id: str,
    tabs: tuple[str, ...] = ("upload", "short", "live"),
    headless: bool = False,
    cdp_url: str = "",
) -> Dict[str, Any]:
    """Liet ke video tren cac tab Content cua YouTube Studio."""
    with sync_playwright() as p:
        context = None
        page = None
        is_cdp = bool(cdp_url)
        try:
            context, page, is_cdp = _open_studio_page(p, account_id, cdp_url=cdp_url, headless=headless)
            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=45000)
            time.sleep(4)
            if not _is_studio_logged_in(page):
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": "Chua dang nhap YouTube Studio."}

            channel_id = _resolve_channel_id(page, account_id)
            if not channel_id:
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": "Khong lay duoc channel_id."}

            all_items: list[Dict[str, Any]] = []
            for tab in tabs:
                page.goto(
                    f"https://studio.youtube.com/channel/{channel_id}/videos/{tab}",
                    wait_until="domcontentloaded",
                    timeout=45000,
                )
                try:
                    page.locator("ytcp-video-row").first.wait_for(state="visible", timeout=12000)
                except Exception:
                    pass
                time.sleep(2)
                rows = page.locator("ytcp-video-row").all()
                for r in rows:
                    try:
                        raw_text = r.inner_text(timeout=2000)
                        parts = [line.strip() for line in raw_text.splitlines() if line.strip()]
                        hrefs = [a.get_attribute("href") or "" for a in r.locator("a").all()]
                        vid = ""
                        for h in hrefs:
                            m = re.search(r"/video/([^/]+)/", h)
                            if m:
                                vid = m.group(1)
                                break
                        vis = ""
                        for token in ("Public", "Unlisted", "Private", "Draft", "Công khai", "Không công khai", "Riêng tư", "Bản nháp"):
                            if any(token.lower() == p_txt.lower() for p_txt in parts):
                                vis = token
                                break
                        all_items.append({
                            "tab": tab,
                            "video_id": vid,
                            "visibility": vis,
                            "summary": " | ".join(parts),
                        })
                    except Exception:
                        continue

            _close_studio_session(context, page, is_cdp)
            return {"success": True, "account": account_id, "channel_id": channel_id, "count": len(all_items), "videos": all_items}
        except Exception as e:
            _close_studio_session(context, page, is_cdp)
            return {"success": False, "error": str(e)}


def edit_videos(
    account_id: str,
    video_ids: list[str],
    title: str = "",
    description: str = "",
    privacy: str = "",
    headless: bool = False,
    cdp_url: str = "",
) -> Dict[str, Any]:
    """Sua tieu de, mo ta hoac che do hien thi cho mot hay nhieu video trong 1 phien."""
    clean_ids = [v.strip() for v in video_ids if v.strip()]
    if not clean_ids:
        return {"success": False, "error": "Thieu video_id can sua."}
    privacy_upper = privacy.strip().upper() if privacy else ""

    with sync_playwright() as p:
        context = None
        page = None
        is_cdp = bool(cdp_url)
        results: list[Dict[str, Any]] = []
        try:
            context, page, is_cdp = _open_studio_page(p, account_id, cdp_url=cdp_url, headless=headless)
            for vid in clean_ids:
                item_res: Dict[str, Any] = {"video_id": vid, "success": False}
                try:
                    page.goto(f"https://studio.youtube.com/video/{vid}/edit", wait_until="domcontentloaded", timeout=45000)
                    time.sleep(3.5)
                    if "accounts.google.com" in (page.url or "").lower():
                        item_res["error"] = "Phien dang nhap het han."
                        results.append(item_res)
                        continue

                    changed = False
                    if title:
                        title_box = page.locator("#title-textarea #textbox, ytcp-social-suggestions-textbox#title-textarea div#textbox").first
                        title_box.wait_for(state="visible", timeout=15000)
                        title_box.click()
                        page.keyboard.press("Control+A")
                        page.keyboard.press("Backspace")
                        title_box.fill(title.strip()[:100])
                        changed = True

                    if description:
                        desc_box = page.locator("#description-textarea #textbox, ytcp-social-suggestions-textbox#description-textarea div#textbox").first
                        desc_box.wait_for(state="visible", timeout=15000)
                        desc_box.click()
                        page.keyboard.press("Control+A")
                        page.keyboard.press("Backspace")
                        desc_box.fill(description.strip()[:5000])
                        changed = True

                    if privacy_upper in ("PUBLIC", "UNLISTED", "PRIVATE"):
                        vis_trigger = page.locator("ytcp-video-metadata-visibility ytcp-text-dropdown-trigger, ytcp-video-metadata-visibility").first
                        vis_trigger.wait_for(state="visible", timeout=15000)
                        vis_trigger.click()
                        time.sleep(1.5)

                        radio = page.locator(f"tp-yt-paper-radio-button[name='{privacy_upper}']").first
                        radio.wait_for(state="visible", timeout=10000)
                        radio.click()
                        time.sleep(0.8)

                        dlg_done = page.locator("#save-button").first
                        if dlg_done.count() > 0 and dlg_done.is_visible(timeout=3000):
                            is_disabled = dlg_done.get_attribute("disabled") is not None or dlg_done.get_attribute("aria-disabled") == "true"
                            if not is_disabled:
                                dlg_done.click()
                                changed = True
                            else:
                                # Da o dung che do nay roi, bam Cancel hoac Escape de dong popup
                                page.keyboard.press("Escape")
                        time.sleep(1.2)

                    if changed:
                        top_save = page.locator("ytcp-button#save").first
                        if top_save.count() > 0 and top_save.is_visible(timeout=5000):
                            is_disabled = top_save.get_attribute("disabled") is not None or top_save.get_attribute("aria-disabled") == "true"
                            if is_disabled:
                                # Video cu chua chon muc Audience se bi khoa nut Save
                                mfk_not = page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").first
                                mfk_yes = page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_MFK']").first
                                if (
                                    mfk_not.count() > 0
                                    and mfk_not.get_attribute("aria-checked") != "true"
                                    and (mfk_yes.count() == 0 or mfk_yes.get_attribute("aria-checked") != "true")
                                ):
                                    mfk_not.scroll_into_view_if_needed()
                                    mfk_not.click()
                                    time.sleep(1)
                                    is_disabled = top_save.get_attribute("disabled") is not None or top_save.get_attribute("aria-disabled") == "true"
                            if not is_disabled:
                                top_save.click()
                                time.sleep(3.5)

                    item_res["success"] = True
                    item_res["changed"] = changed
                    item_res["privacy"] = privacy_upper or None
                except Exception as inner_e:
                    item_res["error"] = str(inner_e)
                results.append(item_res)

            _close_studio_session(context, page, is_cdp)
            all_ok = all(r.get("success") for r in results)
            return {"success": all_ok, "account": account_id, "results": results}
        except Exception as e:
            _close_studio_session(context, page, is_cdp)
            return {"success": False, "error": str(e), "results": results}


def delete_videos(
    account_id: str,
    video_ids: list[str] | None = None,
    title_matches: list[str] | None = None,
    headless: bool = False,
    cdp_url: str = "",
) -> Dict[str, Any]:
    """Xoa vinh vien video hoac ban nhap trong YouTube Studio theo video_id hoac tu khoa tieu de."""
    clean_ids = [v.strip() for v in (video_ids or []) if v.strip()]
    clean_matches = [m.strip().lower() for m in (title_matches or []) if m.strip()]
    if not clean_ids and not clean_matches:
        return {"success": False, "error": "Thieu video_id hoac tu khoa can xoa."}

    with sync_playwright() as p:
        context = None
        page = None
        is_cdp = bool(cdp_url)
        results: list[Dict[str, Any]] = []
        try:
            context, page, is_cdp = _open_studio_page(p, account_id, cdp_url=cdp_url, headless=headless)
            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=45000)
            time.sleep(3.5)
            if not _is_studio_logged_in(page):
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": "Chua dang nhap YouTube Studio."}

            channel_id = _resolve_channel_id(page, account_id)
            if not channel_id:
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": "Khong lay duoc channel_id."}

            remaining = set(clean_ids)
            remaining_kw = list(clean_matches)
            deleted: list[str] = []
            for tab in ("short", "upload"):
                if not remaining and not remaining_kw:
                    break
                page.goto(
                    f"https://studio.youtube.com/channel/{channel_id}/videos/{tab}",
                    wait_until="domcontentloaded",
                    timeout=45000,
                )
                try:
                    page.locator("ytcp-video-row").first.wait_for(state="visible", timeout=15000)
                except Exception:
                    continue
                time.sleep(2)

                targets: list[tuple[str, Any]] = []
                for vid in list(remaining):
                    row = page.locator(f"ytcp-video-row:has(a[href*='/video/{vid}/'])").first
                    if row.count() > 0:
                        targets.append((vid, row))
                for kw in list(remaining_kw):
                    for r in page.locator("ytcp-video-row").all():
                        txt_low = (r.inner_text(timeout=2000) or "").lower()
                        if kw in txt_low:
                            targets.append((kw, r))
                            break

                for key, row in targets:
                    try:
                        row.scroll_into_view_if_needed()
                        row.hover()
                        time.sleep(0.5)
                        opt_btn = row.locator(
                            "ytcp-icon-button[aria-label*='Options'], "
                            "ytcp-icon-button[aria-label*='Tùy chọn'], "
                            "#overflow-menu-button"
                        ).first
                        opt_btn.click(timeout=5000)
                        time.sleep(0.8)

                        del_item = page.locator(
                            "tp-yt-paper-item:has-text('Delete forever'), "
                            "tp-yt-paper-item:has-text('Delete draft'), "
                            "tp-yt-paper-item:has-text('Xóa vĩnh viễn'), "
                            "tp-yt-paper-item:has-text('Xóa bản nháp'), "
                            "yt-formatted-string:has-text('Delete forever'), "
                            "yt-formatted-string:has-text('Delete draft'), "
                            "yt-formatted-string:has-text('Xóa vĩnh viễn'), "
                            "yt-formatted-string:has-text('Xóa bản nháp')"
                        ).first
                        del_item.wait_for(state="visible", timeout=6000)
                        del_item.click()
                        time.sleep(1)

                        chk = page.locator("ytcp-confirmation-dialog #confirm-checkbox, tp-yt-paper-checkbox#confirm-checkbox, #confirm-checkbox").first
                        if chk.count() > 0 and chk.is_visible(timeout=1500):
                            chk.click(timeout=5000)
                            time.sleep(0.5)

                        confirm_btn = page.locator(
                            "ytcp-confirmation-dialog #confirm-button, "
                            "ytcp-button#confirm-button, "
                            "ytcp-confirmation-dialog ytcp-button:has-text('Delete forever'), "
                            "ytcp-confirmation-dialog ytcp-button:has-text('Delete draft'), "
                            "ytcp-confirmation-dialog ytcp-button:has-text('Xóa vĩnh viễn'), "
                            "ytcp-confirmation-dialog ytcp-button:has-text('Xóa bản nháp')"
                        ).first
                        confirm_btn.wait_for(state="visible", timeout=6000)
                        confirm_btn.click()
                        time.sleep(2.5)
                        remaining.discard(key)
                        if key in remaining_kw:
                            remaining_kw.remove(key)
                        deleted.append(key)
                        results.append({"target": key, "deleted": True, "tab": tab})
                    except Exception as inner_e:
                        results.append({"target": key, "deleted": False, "error": str(inner_e)})

            for vid in sorted(remaining):
                if not any(r.get("target") == vid for r in results):
                    results.append({"target": vid, "deleted": False, "error": "Khong tim thay tren Studio"})
            for kw in remaining_kw:
                if not any(r.get("target") == kw for r in results):
                    results.append({"target": kw, "deleted": False, "error": "Khong tim thay ban nhap khop tu khoa"})

            _close_studio_session(context, page, is_cdp)
            total_req = len(clean_ids) + len(clean_matches)
            return {
                "success": len(deleted) == total_req,
                "account": account_id,
                "deleted_count": len(deleted),
                "deleted_ids": deleted,
                "results": results,
            }
        except Exception as e:
            _close_studio_session(context, page, is_cdp)
            return {"success": False, "error": str(e), "results": results}


def list_comments(
    account_id: str,
    headless: bool = False,
    cdp_url: str = "",
) -> Dict[str, Any]:
    """Quet danh sach binh luan chua phan hoi tren YouTube Studio."""
    with sync_playwright() as p:
        context = None
        page = None
        is_cdp = bool(cdp_url)
        try:
            context, page, is_cdp = _open_studio_page(p, account_id, cdp_url=cdp_url, headless=headless)
            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=45000)
            time.sleep(3.5)
            if not _is_studio_logged_in(page):
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": "Chua dang nhap YouTube Studio."}

            channel_id = _resolve_channel_id(page, account_id)
            page.goto(f"https://studio.youtube.com/channel/{channel_id}/comments/inbox", wait_until="domcontentloaded", timeout=45000)
            time.sleep(4)

            threads = page.locator("ytcp-comment-thread").all()
            comments_out: list[Dict[str, Any]] = []
            for idx, th in enumerate(threads[:20]):
                try:
                    author = ""
                    text = ""
                    author_el = th.locator("#author-text, a.author-text").first
                    if author_el.count() > 0:
                        author = author_el.inner_text(timeout=1000).strip()
                    content_el = th.locator("#content-text, yt-formatted-string#content-text").first
                    if content_el.count() > 0:
                        text = content_el.inner_text(timeout=1000).strip()
                    if not text:
                        text = th.inner_text(timeout=1000).strip()
                    comments_out.append({"index": idx, "author": author, "text": text})
                except Exception:
                    continue

            _close_studio_session(context, page, is_cdp)
            return {"success": True, "account": account_id, "channel_id": channel_id, "count": len(comments_out), "comments": comments_out}
        except Exception as e:
            _close_studio_session(context, page, is_cdp)
            return {"success": False, "error": str(e)}


def reply_comment(
    account_id: str,
    index: int = 0,
    reply_text: str = "",
    heart: bool = True,
    headless: bool = False,
    cdp_url: str = "",
) -> Dict[str, Any]:
    """Tha tim va tra loi mot binh luan trong hop thu YouTube Studio."""
    if not reply_text.strip() and not heart:
        return {"success": False, "error": "Can it nhat reply_text hoac heart=True."}
    with sync_playwright() as p:
        context = None
        page = None
        is_cdp = bool(cdp_url)
        try:
            context, page, is_cdp = _open_studio_page(p, account_id, cdp_url=cdp_url, headless=headless)
            page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=45000)
            time.sleep(3.5)
            if not _is_studio_logged_in(page):
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": "Chua dang nhap YouTube Studio."}

            channel_id = _resolve_channel_id(page, account_id)
            page.goto(f"https://studio.youtube.com/channel/{channel_id}/comments/inbox", wait_until="domcontentloaded", timeout=45000)
            time.sleep(4)

            threads = page.locator("ytcp-comment-thread").all()
            if index < 0 or index >= len(threads):
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": f"Khong tim thay binh luan o vi tri {index} (tong {len(threads)})."}

            target = threads[index]
            hearted = False
            replied = False
            if heart:
                heart_btn = target.locator("#creator-heart-button, ytcp-icon-button[aria-label*='Heart'], ytcp-icon-button[aria-label*='tim']").first
                if heart_btn.count() > 0:
                    heart_btn.click()
                    hearted = True
                    time.sleep(0.8)

            if reply_text.strip():
                reply_btn = target.locator("#reply-button button, #reply-button, ytcp-button:has-text('Reply'), ytcp-button:has-text('Phản hồi')").first
                reply_btn.click()
                time.sleep(1)
                box = target.locator("textarea, #textarea, #contenteditable-root").first
                box.wait_for(state="visible", timeout=8000)
                box.fill(reply_text.strip())
                time.sleep(0.6)
                sub_btn = target.locator("#submit-button button, #submit-button").first
                sub_btn.click()
                replied = True
                time.sleep(2)

            _close_studio_session(context, page, is_cdp)
            return {"success": True, "index": index, "hearted": hearted, "replied": replied}
        except Exception as e:
            _close_studio_session(context, page, is_cdp)
            return {"success": False, "error": str(e)}


def publish_drafts(
    account_id: str,
    title_matches: list[str],
    tab: str = "short",
    privacy: str = "PUBLIC",
    headless: bool = False,
    cdp_url: str = "",
) -> Dict[str, Any]:
    """Mo tung ban nhap khop tieu de trong YouTube Studio va day xuat ban."""
    clean_matches = [m.strip().lower() for m in title_matches if m.strip()]
    if not clean_matches:
        return {"success": False, "error": "Can it nhat 1 tu khoa khop tieu de ban nhap."}
    privacy_upper = privacy.strip().upper() if privacy else "PUBLIC"

    with PublishAccountLock("youtube", account_id, stale_sec=900) as pub_lock:
        if not pub_lock.acquired:
            return {"success": False, "error": f"Dang co tien trinh khac su dung YouTube [{account_id}]."}

        with sync_playwright() as p:
            context = None
            page = None
            is_cdp = bool(cdp_url)
            results: list[Dict[str, Any]] = []
            try:
                context, page, is_cdp = _open_studio_page(p, account_id, cdp_url=cdp_url, headless=headless)
                page.goto(_studio_url(account_id), wait_until="domcontentloaded", timeout=45000)
                time.sleep(3.5)
                if not _is_studio_logged_in(page):
                    _close_studio_session(context, page, is_cdp)
                    return {"success": False, "error": "Chua dang nhap YouTube Studio."}

                channel_id = _resolve_channel_id(page, account_id)
                if not channel_id:
                    _close_studio_session(context, page, is_cdp)
                    return {"success": False, "error": "Khong lay duoc channel_id."}

                list_url = f"https://studio.youtube.com/channel/{channel_id}/videos/{tab}"
                for kw in clean_matches:
                    item_res: Dict[str, Any] = {"match": kw, "success": False}
                    try:
                        page.goto(list_url, wait_until="domcontentloaded", timeout=45000)
                        try:
                            page.locator("ytcp-video-row").first.wait_for(state="visible", timeout=12000)
                        except Exception:
                            pass
                        time.sleep(2)

                        target_row = None
                        row_title = ""
                        for r in page.locator("ytcp-video-row").all():
                            txt = (r.inner_text(timeout=2000) or "")
                            txt_low = txt.lower()
                            if kw in txt_low and ("draft" in txt_low or "bản nháp" in txt_low):
                                target_row = r
                                lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
                                row_title = lines[1] if len(lines) > 1 else (lines[0] if lines else kw)
                                break

                        if target_row is None:
                            item_res["error"] = "Khong tim thay ban nhap khop tu khoa."
                            results.append(item_res)
                            continue

                        item_res["title"] = row_title
                        target_row.scroll_into_view_if_needed()
                        edit_btn = target_row.locator(
                            "ytcp-button:has-text('Edit draft'), "
                            "ytcp-button:has-text('Chỉnh sửa bản nháp'), "
                            "button:has-text('Edit draft'), "
                            "button:has-text('Chỉnh sửa bản nháp')"
                        ).first
                        edit_btn.wait_for(state="visible", timeout=8000)
                        edit_btn.click()

                        dlg = page.locator("ytcp-uploads-dialog").first
                        page.locator("ytcp-uploads-dialog #next-button, ytcp-uploads-dialog #title-textarea #textbox").first.wait_for(state="visible", timeout=20000)
                        time.sleep(2)

                        not_kids = page.locator("ytcp-uploads-dialog tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").first
                        yes_kids = page.locator("ytcp-uploads-dialog tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_MFK']").first
                        if (
                            not_kids.count() > 0
                            and not_kids.get_attribute("aria-checked") != "true"
                            and (yes_kids.count() == 0 or yes_kids.get_attribute("aria-checked") != "true")
                        ):
                            not_kids.scroll_into_view_if_needed()
                            not_kids.click()
                            time.sleep(0.8)

                        for _ in range(4):
                            vis_radio = page.locator(f"ytcp-uploads-dialog tp-yt-paper-radio-button[name='{privacy_upper}']").first
                            if vis_radio.count() > 0 and vis_radio.is_visible(timeout=500):
                                break
                            nxt = page.locator("ytcp-uploads-dialog #next-button").first
                            if nxt.count() > 0 and nxt.is_visible(timeout=2000):
                                nxt.click()
                                time.sleep(1.2)
                            else:
                                break

                        vis_radio = page.locator(f"ytcp-uploads-dialog tp-yt-paper-radio-button[name='{privacy_upper}']").first
                        vis_radio.wait_for(state="visible", timeout=12000)
                        vis_radio.click()
                        time.sleep(1.0)

                        video_url = ""
                        try:
                            vid_attr = (dlg.get_attribute("video-id") or "").strip()
                            if vid_attr:
                                video_url = f"https://youtube.com/shorts/{vid_attr}" if tab == "short" else f"https://youtu.be/{vid_attr}"
                            dlg_link = page.locator(
                                "ytcp-uploads-dialog a[href*='youtu.be/'], "
                                "ytcp-uploads-dialog a[href*='youtube.com/shorts/'], "
                                "ytcp-uploads-dialog a[href*='youtube.com/watch']"
                            ).first
                            if dlg_link.count() > 0:
                                href = (dlg_link.get_attribute("href") or "").strip()
                                if href:
                                    video_url = href
                        except Exception:
                            pass

                        done_btn = page.locator("ytcp-uploads-dialog #done-button").first
                        done_btn.wait_for(state="visible", timeout=12000)
                        done_btn.click()
                        time.sleep(2.5)

                        confirm_deadline = time.time() + 60
                        published_ok = False
                        while time.time() < confirm_deadline:
                            clicked_pa = False
                            for pa_sel in (
                                "ytcp-prechecks-warning-dialog ytcp-button:has-text('Publish anyway')",
                                "ytcp-prechecks-warning-dialog button:has-text('Publish anyway')",
                                "ytcp-confirmation-dialog ytcp-button:has-text('Publish anyway')",
                                "ytcp-confirmation-dialog ytcp-button:has-text('Vẫn xuất bản')",
                                "ytcp-button:has-text('Publish anyway')",
                                "ytcp-button:has-text('Vẫn xuất bản')",
                                "button:has-text('Publish anyway')",
                                "button:has-text('Vẫn xuất bản')",
                                "[aria-label='Publish anyway']",
                                "[aria-label='Vẫn xuất bản']",
                            ):
                                pa_btn = page.locator(pa_sel).first
                                if pa_btn.count() > 0 and pa_btn.is_visible(timeout=400):
                                    pa_btn.click()
                                    time.sleep(2.5)
                                    clicked_pa = True
                                    break
                            if clicked_pa:
                                continue

                            share_dlg = page.locator("ytcp-video-share-dialog").first
                            if share_dlg.count() > 0 and share_dlg.is_visible(timeout=500):
                                published_ok = True
                                share_link = share_dlg.locator(
                                    "a[href*='youtu.be/'], a[href*='youtube.com/shorts/'], a[href*='youtube.com/watch']"
                                ).first
                                if share_link.count() > 0:
                                    href = (share_link.get_attribute("href") or "").strip()
                                    if href:
                                        video_url = href
                                close_share = share_dlg.locator("#close-button").first
                                if close_share.count() > 0 and close_share.is_visible(timeout=1000):
                                    close_share.click()
                                break

                            done_vis = page.locator("ytcp-uploads-dialog #dialog, ytcp-uploads-dialog #done-button").first
                            if done_vis.count() == 0 or not done_vis.is_visible(timeout=400):
                                published_ok = True
                                break
                            time.sleep(1.5)

                        item_res["success"] = published_ok
                        item_res["privacy"] = privacy_upper
                        item_res["video_url"] = video_url
                        if not published_ok:
                            item_res["error"] = "Hop thoai xuat ban chua dong."
                    except Exception as inner_e:
                        item_res["error"] = str(inner_e)
                    results.append(item_res)

                _close_studio_session(context, page, is_cdp)
                return {"success": all(r.get("success") for r in results), "account": account_id, "results": results}
            except Exception as e:
                _close_studio_session(context, page, is_cdp)
                return {"success": False, "error": str(e), "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="YouTube Studio Playwright Publisher")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("accounts", help="Liet ke cac kenh YouTube da ket noi")

    login_p = subparsers.add_parser("login", help="Mo Chrome dang nhap YouTube Studio")
    login_p.add_argument("--account", default="main", help="Ten dinh danh kenh (mac dinh: main)")
    login_p.add_argument("--timeout", type=int, default=300, help="Thoi gian cho dang nhap (giay)")
    login_p.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)
    login_p.add_argument("--headless", action="store_true")

    check_p = subparsers.add_parser("check", help="Kiem tra phien dang nhap")
    check_p.add_argument("--account", default="main")
    check_p.add_argument("--headed", action="store_true", help="Mo cua so Chrome (mac dinh)")
    check_p.add_argument("--headless", action="store_true", help="Chay an trinh duyet")
    check_p.add_argument("--cdp", default="", help="URL CDP Chrome Debug (vd: http://127.0.0.1:9222)")

    post_p = subparsers.add_parser("post", help="Dang video len YouTube Studio")
    post_p.add_argument("--account", default="main")
    post_p.add_argument("--video", required=True)
    post_p.add_argument("--title", required=True)
    post_p.add_argument("--description", default="")
    post_p.add_argument("--privacy", default="UNLISTED", choices=["PUBLIC", "UNLISTED", "PRIVATE"])
    post_p.add_argument("--headed", action="store_true", help="Mo cua so Chrome (mac dinh)")
    post_p.add_argument("--headless", action="store_true", help="Chay an trinh duyet")
    post_p.add_argument("--cdp", default="", help="URL CDP Chrome Debug (vd: http://127.0.0.1:9222)")
    post_p.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)
    post_p.add_argument("--force", action="store_true", help="Bo qua chot chan chong trung lap")
    post_p.add_argument("--thumbnail", default="", help="Duong dan anh thumbnail tuy chinh (neu co)")

    del_p = subparsers.add_parser("delete", help="Xoa vinh vien video hoac ban nhap tren YouTube Studio")
    del_p.add_argument("--account", default="main")
    del_p.add_argument("--video-id", default="", help="Mot hoac nhieu video_id cach nhau bang dau phay")
    del_p.add_argument("--matches", default="", help="Tu khoa tieu de (dung cho ban nhap) cach nhau bang dau phay")
    del_p.add_argument("--headless", action="store_true")
    del_p.add_argument("--cdp", default="")

    list_p = subparsers.add_parser("list", help="Liet ke video tren YouTube Studio")
    list_p.add_argument("--account", default="main")
    list_p.add_argument("--tabs", default="upload,short,live")
    list_p.add_argument("--headless", action="store_true")
    list_p.add_argument("--cdp", default="")

    edit_p = subparsers.add_parser("edit", help="Sua tieu de, mo ta hoac che do hien thi video")
    edit_p.add_argument("--account", default="main")
    edit_p.add_argument("--video-id", required=True, help="Mot hoac nhieu video_id cach nhau bang dau phay")
    edit_p.add_argument("--title", default="")
    edit_p.add_argument("--description", default="")
    edit_p.add_argument("--privacy", default="", choices=["", "PUBLIC", "UNLISTED", "PRIVATE"])
    edit_p.add_argument("--headless", action="store_true")
    edit_p.add_argument("--cdp", default="")

    cmt_p = subparsers.add_parser("comments", help="Quet binh luan chua phan hoi")
    cmt_p.add_argument("--account", default="main")
    cmt_p.add_argument("--headless", action="store_true")
    cmt_p.add_argument("--cdp", default="")

    reply_p = subparsers.add_parser("reply", help="Tra loi va tha tim binh luan")
    reply_p.add_argument("--account", default="main")
    reply_p.add_argument("--index", type=int, default=0)
    reply_p.add_argument("--text", default="")
    reply_p.add_argument("--no-heart", action="store_true")
    reply_p.add_argument("--headless", action="store_true")
    reply_p.add_argument("--cdp", default="")

    pd_p = subparsers.add_parser("publish-drafts", help="Mo cac ban nhap khop tieu de va xuat ban")
    pd_p.add_argument("--account", default="main")
    pd_p.add_argument("--matches", required=True, help="Cac chuoi khop tieu de cach nhau boi dau phay")
    pd_p.add_argument("--tab", default="short")
    pd_p.add_argument("--privacy", default="PUBLIC", choices=["PUBLIC", "UNLISTED", "PRIVATE"])
    pd_p.add_argument("--headless", action="store_true")
    pd_p.add_argument("--cdp", default="")

    args = parser.parse_args()

    if args.command == "accounts":
        data = load_accounts()
        print(json.dumps(data, indent=2, ensure_ascii=False))
    elif args.command == "login":
        res = login_account(
            account_id=args.account,
            timeout_seconds=args.timeout,
            chat_id=args.chat_id,
            headless=args.headless,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "check":
        res = check_session(args.account, cdp_url=args.cdp, headless=bool(args.headless))
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "post":
        res = upload_and_publish(
            account_id=args.account,
            video_path=args.video,
            title=args.title,
            description=args.description,
            privacy=args.privacy,
            headless=bool(args.headless),
            chat_id=args.chat_id,
            cdp_url=args.cdp,
            force=bool(args.force),
            thumbnail_path=args.thumbnail,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "delete":
        vids = [v.strip() for v in args.video_id.split(",") if v.strip()]
        matches = [m.strip() for m in args.matches.split(",") if m.strip()]
        res = delete_videos(
            args.account,
            video_ids=vids,
            title_matches=matches,
            headless=bool(args.headless),
            cdp_url=args.cdp,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "list":
        tabs = tuple(t.strip() for t in args.tabs.split(",") if t.strip())
        res = list_videos(args.account, tabs=tabs, headless=bool(args.headless), cdp_url=args.cdp)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "edit":
        vids = [v.strip() for v in args.video_id.split(",") if v.strip()]
        res = edit_videos(
            args.account,
            video_ids=vids,
            title=args.title,
            description=args.description,
            privacy=args.privacy,
            headless=bool(args.headless),
            cdp_url=args.cdp,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "comments":
        res = list_comments(args.account, headless=bool(args.headless), cdp_url=args.cdp)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "reply":
        res = reply_comment(
            args.account,
            index=args.index,
            reply_text=args.text,
            heart=not bool(args.no_heart),
            headless=bool(args.headless),
            cdp_url=args.cdp,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "publish-drafts":
        matches = [m.strip() for m in args.matches.split(",") if m.strip()]
        res = publish_drafts(
            args.account,
            title_matches=matches,
            tab=args.tab,
            privacy=args.privacy,
            headless=bool(args.headless),
            cdp_url=args.cdp,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
