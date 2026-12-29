#!/usr/bin/env python3
"""
Bộ điều phối chạy các lịch định kỳ L&A Sport theo cơ chế script độc lập (0 tốn token):
- publish-0955: Nhường profile main, chạy la_sport_publish_0955.py, trả profile, báo Telegram.
- publish-1955: Nhường profile main, đăng Poster + Caption 19:55 lên Fanpage L&A Sport, báo Telegram.
- publish-2015: Đăng Video bán hàng TikTok + nhường profile main đăng YouTube Shorts viral 20:15, báo Telegram.
- seed-post   : Nhường profile seed1, chạy la_sport_page_seed_daily.py --live.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

from publish_dedup_guard import acquire_pid_lock, find_recent_duplicate, release_pid_lock
from la_sport_highlight_policy import highlights_only
from nova_media_quality import editorial_block_reason
from publisher_receipts import is_processing_receipt

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent.parent
VENV_PY = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
LA_SPORT_DIR = ROOT_DIR / "brains" / "Brain Default" / "la-sport"
DATA_DIR = ROOT_DIR / "data"
STATE_FILE = DATA_DIR / "la_sport_publish_state.json"

FB_PAGE_ID = "100063454729141"
ACCOUNT_MAIN = "main"
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
JAVIS_PORT = os.environ.get("JAVIS_PORT", "7788")


def _today_str() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d")


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _load_state() -> Dict[str, Any]:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def send_telegram(text: str) -> None:
    from tg_notify import send_telegram_text

    if not send_telegram_text(text, chat_id=TELEGRAM_CHAT_ID):
        print("[WARN] Telegram send failed")


class _SlotLock:
    """Khóa file chống chạy song song cùng 1 khung giờ (tự dọn lock của PID đã chết)."""

    def __init__(self, slot_name: str, stale_sec: int = 900, raw_name: bool = False, wait_sec: int = 0) -> None:
        fname = f"{slot_name}.lock" if raw_name else f"la_sport_{slot_name}.lock"
        self.lock_file = DATA_DIR / fname
        self.stale_sec = stale_sec
        self.wait_sec = wait_sec
        self.acquired = False

    def __enter__(self) -> "_SlotLock":
        self.acquired = acquire_pid_lock(self.lock_file, stale_sec=self.stale_sec, wait_sec=self.wait_sec)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if not self.acquired:
            return
        release_pid_lock(self.lock_file)


class ChromePauseGuard:
    """Tạo flag nhường Chrome profile cho daemon trực khách 24/7 và tự xóa khi xong."""

    def __init__(self, account: str, wait_sec: int = 15) -> None:
        self.flag = DATA_DIR / f"fb_daemon_pause_{account}.flag"
        self.wait_sec = wait_sec

    def __enter__(self) -> "ChromePauseGuard":
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.flag.write_text(_now_iso(), encoding="utf-8")
        time.sleep(self.wait_sec)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if self.flag.exists():
                self.flag.unlink()
        except Exception:
            pass


def _extract_last_json(text: str) -> Optional[Dict[str, Any]]:
    idx = text.rfind("{")
    while idx != -1:
        try:
            obj = json.loads(text[idx:].strip())
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
        idx = text.rfind("{", 0, idx)
    return None


def _run_py(script_rel: str, args: list[str], timeout: int = 420) -> subprocess.CompletedProcess[str]:
    py_exe = str(VENV_PY) if VENV_PY.exists() else sys.executable
    cmd = [py_exe, "-X", "utf8", str(ROOT_DIR / script_rel), *args]
    return subprocess.run(
        cmd,
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def cmd_publish_0955(date_str: str, ai_label: bool = False, skip_youtube: bool = False) -> int:
    with _SlotLock("runner_0955", stale_sec=900) as lock:
        if not lock.acquired:
            print(f"Khung 10:30/09:55 ({date_str}) đang có tiến trình khác chạy, bỏ qua lượt kích hoạt trùng.")
            return 0
        if highlights_only():
            return _publish_highlight_slot(date_str, "0955", skip_youtube=skip_youtube)
        state = _load_state()
        day_state = state.get(f"{date_str}_0955", {})
        if day_state.get("fb_done") and day_state.get("tiktok_done") and day_state.get("youtube_done"):
            print(f"Khung 10:30/09:55 ({date_str}) đã đăng đủ 3 kênh trước đó, bỏ qua không đăng trùng.")
            return 0
        run_args = ["--date", date_str]
        # Không bật nhãn AI trên Facebook theo chỉ đạo mới của anh Linh (13/12/2026)
        with ChromePauseGuard("main", wait_sec=20):
            proc = _run_py("tools/la_sport_publish_0955.py", run_args, timeout=900)
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    print(out.strip())
    parsed = _extract_last_json(out)
    has_err = proc.returncode != 0 or not parsed
    if parsed:
        fb_ok = (parsed.get("facebook") or {}).get("success")
        tt_info = parsed.get("tiktok") or {}
        tt_ok = tt_info.get("success")
        tt_url = tt_info.get("video_url") or (tt_info.get("result") or {}).get("video_url", "")
        yt_info = parsed.get("youtube") or {}
        yt_ok = yt_info.get("success")
        yt_pending = is_processing_receipt(yt_info.get('result'))
        yt_url = yt_info.get("video_url") or (yt_info.get('result') or {}).get('video_url', '')
        if not (fb_ok and tt_ok and (yt_ok or yt_pending)):
            has_err = True
        msg = (
            f"⚠️ Báo cáo lỗi đăng L&A Sport khung 10:30 ({date_str}):\n"
            f"- Facebook: {'OK' if fb_ok else 'Lỗi'}\n"
            f"- TikTok: {'OK ' + tt_url if tt_ok else 'Lỗi'}\n"
            f"- YouTube: {'OK ' + yt_url if yt_ok else 'Đã tải xong, đang xử lý ' + yt_url if yt_pending else 'Lỗi'}"
        )
    else:
        msg = f"⚠️ Đăng L&A Sport khung 10:30 ({date_str}) kết thúc với mã {proc.returncode}."
    if has_err or os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
        send_telegram(msg)
    return 0 if proc.returncode == 0 else 1


def _slot_wants_ai_label(meta_file: Path, cli_flag: bool) -> bool:
    if cli_flag:
        return True
    if meta_file.exists():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            return bool(meta.get("ai_label"))
        except Exception:
            pass
    return False


def _store_youtube_result(state, slot, results, proc, output):
    result = _extract_last_json(output)
    if is_processing_receipt(result):
        slot.update(youtube_pending=True, youtube_url=result['video_url'],
                    youtube_checked_at=result.get('checked_at') or _now_iso())
        _save_state(state)
        results.append('- YouTube: Đã tải xong, đang xử lý; không tải lại ' + result['video_url'])
    elif proc.returncode == 0 and result and result.get('success') is True:
        slot.update(youtube_done=True, youtube_pending=False,
                    youtube_at=_now_iso(), youtube_url=result.get('video_url', ''))
        _save_state(state)
        results.append('- YouTube: Đăng thành công ' + slot['youtube_url'])
    else:
        results.append(f'- YouTube: Lỗi ({output.strip()[-200:]})')


def _la_sport_tiktok_accounts() -> list[str]:
    accounts = [ACCOUNT_MAIN]
    acc_file = DATA_DIR / "tiktok_accounts.json"
    if acc_file.exists():
        try:
            reg = json.loads(acc_file.read_text(encoding="utf-8")).get("accounts", {})
            extra = reg.get("la_sport_2")
            if isinstance(extra, dict) and extra.get("status") == "active":
                accounts.append("la_sport_2")
        except Exception:
            pass
    return accounts


def _publish_tiktok_extra(state, slot, results, video: Path, caption: str) -> None:
    extra_accounts = [acc for acc in _la_sport_tiktok_accounts() if acc != ACCOUNT_MAIN]
    if not extra_accounts:
        return
    extra_state = slot.setdefault("tiktok_extra", {})
    for acc in extra_accounts:
        acc_state = extra_state.setdefault(acc, {})
        if acc_state.get("done"):
            results.append(f"- TikTok ({acc}): Đã đăng trước đó")
            continue
        try:
            proc = _run_py(
                "tools/tiktok_publisher.py",
                ["post", "--account", acc, "--video", str(video),
                 "--caption", caption, "--privacy", "PUBLIC", "--headed"],
                timeout=420,
            )
        except subprocess.TimeoutExpired:
            results.append(f"- TikTok ({acc}): Lỗi (hết thời gian chờ xác nhận)")
            continue
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        print(output)
        posted = _extract_last_json(output) or {}
        if proc.returncode or posted.get("success") is not True:
            results.append(f"- TikTok ({acc}): Lỗi ({posted.get('error') or output[-200:]})")
            continue
        url = posted.get("video_url", "")
        acc_state.update(done=True, at=_now_iso(), url=url)
        _save_state(state)
        results.append(f"- TikTok ({acc}): Đăng công khai thành công {url}".rstrip())


def _publish_highlight_slot(date_str: str, code: str, skip_youtube: bool = False) -> int:
    state = _load_state()
    slot = state.setdefault(f"{date_str}_{code}", {})
    video = LA_SPORT_DIR / f"{date_str}-{code}-yt-video.mp4"
    reason = editorial_block_reason(video)
    if reason or not video.is_file():
        print(f"L&A Sport: {reason or 'chưa có highlight đã duyệt cho khung này.'}")
        return 0
    metadata = video.with_name(f"{date_str}-{code}-yt-meta.json")
    if not metadata.is_file():
        print("L&A Sport: thiếu tiêu đề và thông tin ghi công nguồn.")
        return 0
    thumb = video.with_name(video.stem + "-thumb.jpg")
    if not thumb.is_file():
        print(f"L&A Sport: thiếu ảnh bìa chuẩn mẫu {thumb.name}, dừng đăng để kiểm tra bìa.")
        return 1
    title, description = _football_news_text(date_str, metadata, metadata)
    caption = f"{title}\n\n{description}".strip()
    results = []

    if skip_youtube:
        results.append("- YouTube: Bỏ qua theo --skip-youtube")
    elif slot.get("youtube_done") or slot.get("youtube_pending"):
        results.append(f"- YouTube: Đã có biên nhận trước đó ({slot.get('youtube_url', '')})")
    else:
        with ChromePauseGuard("main", wait_sec=20), _SlotLock("yt_profile_main", stale_sec=900, raw_name=True, wait_sec=180) as profile:
            if not profile.acquired:
                print("L&A Sport: hồ sơ YouTube đang được sử dụng.")
                return 1
            result = _run_py("tools/youtube_publisher_pw.py", [
                "post", "--account", ACCOUNT_MAIN, "--video", str(video), "--title", title,
                "--description", description, "--thumbnail", str(thumb), "--privacy", "PUBLIC", "--headed",
            ], timeout=2700)
        output = (result.stdout or "") + "\n" + (result.stderr or "")
        print(output.strip())
        _store_youtube_result(state, slot, results, result, output)

    if slot.get("fb_done"):
        results.append(f"- Facebook: Đã đăng trước đó ({slot.get('fb_at')})")
    else:
        fb_cmd_args = [
            "publish",
            "--account",
            ACCOUNT_MAIN,
            "--page",
            FB_PAGE_ID,
            "--text",
            caption,
            "--media",
            str(video),
        ]
        with ChromePauseGuard("main", wait_sec=20):
            proc_fb = _run_py("tools/fb_personal_publisher.py", fb_cmd_args, timeout=420)
        out_fb = (proc_fb.stdout or "") + "\n" + (proc_fb.stderr or "")
        print(out_fb.strip())
        if proc_fb.returncode == 0:
            slot["fb_done"] = True
            slot["fb_at"] = _now_iso()
            _save_state(state)
            results.append("- Facebook: Đăng thành công")
        else:
            results.append(f"- Facebook: Lỗi ({out_fb.strip()[-200:]})")

    _publish_tiktok_video(state, slot, results, video, caption[:2000], news=True)
    _publish_tiktok_extra(state, slot, results, video, caption[:2000])
    for line in results:
        print(line)
    yt_ok = skip_youtube or bool(slot.get("youtube_done") or slot.get("youtube_pending"))
    return 0 if (yt_ok and slot.get("fb_done") and slot.get("tiktok_news_done")) else 1



def cmd_publish_1515(date_str: str, ai_label: bool = False, skip_youtube: bool = False) -> int:
    with _SlotLock("1515", stale_sec=900) as lock:
        if not lock.acquired:
            print(f"Khung 15:00 ({date_str}) đang có tiến trình khác chạy, bỏ qua lượt kích hoạt trùng.")
            return 0
        if highlights_only():
            return _publish_highlight_slot(date_str, "1515", skip_youtube=skip_youtube)
        return _cmd_publish_1515_inner(date_str, ai_label=ai_label)


def _football_news_text(date_str: str, meta_file: Path, caption_file: Path) -> tuple[str, str]:
    title = f"Khoảnh khắc bóng đá cực cháy ngày {date_str} #Shorts"
    desc = "Khoảnh khắc bóng đá ấn tượng nhất! Ghé L&A Sport lên đồ ra sân (Hotline/Zalo 0389586668). #Shorts #BongDa #LASport"
    if meta_file.exists():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            title = meta.get("title") or title
            desc = meta.get("description") or desc
        except Exception:
            pass
    elif caption_file.exists():
        lines = [ln.strip() for ln in caption_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            title = lines[0][:95]
            desc = "\n".join(lines)

    return title, desc


def _publish_tiktok_video(state, slot, results, video: Path, caption: str, *, news: bool) -> None:
    prefix = "tiktok_news" if news else "tiktok_sales"
    label = "TikTok (Bản tin)" if news else "TikTok (Bán hàng)"
    if slot.get(f"{prefix}_done"):
        results.append(f"- {label}: Đã đăng trước đó")
        return
    if not video.is_file() or not caption.strip():
        results.append(f"- {label}: Thiếu file hoặc caption cho {video.name}")
        return

    try:
        proc = _run_py(
            "tools/tiktok_publisher.py",
            ["post", "--account", ACCOUNT_MAIN, "--video", str(video),
             "--caption", caption, "--privacy", "PUBLIC"],
            timeout=420,
        )
    except subprocess.TimeoutExpired:
        results.append(f"- {label}: Lỗi (hết thời gian chờ xác nhận)")
        return
    output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    print(output)
    posted = _extract_last_json(output) or {}
    if proc.returncode or posted.get("success") is not True:
        results.append(f"- {label}: Lỗi ({posted.get('error') or output[-200:]})")
        return

    url = posted.get("video_url", "")
    slot[f"{prefix}_done"] = True
    slot[f"{prefix}_at"] = _now_iso()
    slot[f"{prefix}_url"] = url
    if not news:
        slot.update(tiktok_done=True, tiktok_at=slot[f"{prefix}_at"], tiktok_url=url)
    _save_state(state)
    if posted.get("duplicate_blocked"):
        results.append(f"- {label}: Đã đăng trước đó (chống trùng)")
    else:
        results.append(f"- {label}: Đăng công khai thành công {url}".rstrip())


def _reconcile_evening_tiktok(state, slot, sales_video: Path, news_video: Path) -> bool:
    if not slot.get("tiktok_done") or slot.get("tiktok_sales_done"):
        return True

    sales = find_recent_duplicate("tiktok", ACCOUNT_MAIN, media_path=sales_video)
    news = find_recent_duplicate("tiktok", ACCOUNT_MAIN, media_path=news_video)
    if not sales and not news:
        return False
    for prefix, record in (("tiktok_sales", sales), ("tiktok_news", news)):
        if record:
            slot[f"{prefix}_done"] = True
            if record.get("at"):
                slot[f"{prefix}_at"] = record["at"]
            if record.get("result_url"):
                slot[f"{prefix}_url"] = record["result_url"]
    if sales:
        slot.update(tiktok_done=True, tiktok_at=slot.get("tiktok_sales_at", ""),
                    tiktok_url=slot.get("tiktok_sales_url", ""))
    else:
        slot.pop("tiktok_done")
    _save_state(state)
    return True


def _cmd_publish_1515_inner(date_str: str, ai_label: bool = False) -> int:
    state = _load_state()
    slot_key = f"{date_str}_1515"
    slot = state.setdefault(slot_key, {})
    if all(slot.get(key) for key in ("fb_done", "tiktok_done", "tiktok_news_done", "youtube_done")):
        print(f"Khung 15:00 ngày {date_str} đã đăng đủ bài trước đó, bỏ qua không đăng trùng.")
        return 0

    sales_video = LA_SPORT_DIR / f"{date_str}-1515-sales-video.mp4"
    if not sales_video.is_file():
        sales_video = LA_SPORT_DIR / f"{date_str}-1515-video.mp4"
    sales_cap_file = LA_SPORT_DIR / f"{date_str}-1515-sales-caption.txt"
    if not sales_cap_file.exists():
        sales_cap_file = LA_SPORT_DIR / f"{date_str}-1515-caption.txt"
    sales_meta_file = LA_SPORT_DIR / f"{date_str}-1515-meta.json"
    use_ai_label = _slot_wants_ai_label(sales_meta_file, ai_label)

    yt_video = LA_SPORT_DIR / f"{date_str}-1515-yt-video.mp4"
    yt_meta_file = LA_SPORT_DIR / f"{date_str}-1515-yt-meta.json"
    yt_cap_file = LA_SPORT_DIR / f"{date_str}-1515-yt-caption.txt"

    results = []

    if slot.get("fb_done"):
        results.append(f"- Facebook: Đã đăng trước đó ({slot.get('fb_at')})")
    elif sales_video.is_file() and sales_cap_file.exists():
        sales_cap = sales_cap_file.read_text(encoding="utf-8").strip()
        fb_cmd_args = [
            "publish",
            "--account",
            ACCOUNT_MAIN,
            "--page",
            FB_PAGE_ID,
            "--text",
            sales_cap,
            "--media",
            str(sales_video),
        ]
        # Không bật nhãn AI trên Facebook theo chỉ đạo mới của anh Linh (13/12/2026)
        with ChromePauseGuard("main", wait_sec=20):
            proc_fb = _run_py(
                "tools/fb_personal_publisher.py",
                fb_cmd_args,
                timeout=420,
            )
        out_fb = (proc_fb.stdout or "") + "\n" + (proc_fb.stderr or "")
        print(out_fb.strip())
        if proc_fb.returncode == 0:
            slot["fb_done"] = True
            slot["fb_at"] = _now_iso()
            _save_state(state)
            results.append("- Facebook: Đăng thành công")
        else:
            results.append(f"- Facebook: Lỗi ({out_fb.strip()[-200:]})")
    else:
        results.append(f"- Facebook: Thiếu file {sales_video.name} hoặc {sales_cap_file.name}")

    if slot.get("tiktok_done"):
        results.append(f"- TikTok: Đã đăng trước đó ({slot.get('tiktok_url') or slot.get('tiktok_at')})")
    elif sales_video.is_file() and sales_cap_file.exists():
        sales_cap = sales_cap_file.read_text(encoding="utf-8").strip()
        proc_tt = _run_py(
            "tools/tiktok_publisher.py",
            [
                "post",
                "--account",
                ACCOUNT_MAIN,
                "--video",
                str(sales_video),
                "--caption",
                sales_cap,
                "--privacy",
                "PUBLIC",
            ],
            timeout=420,
        )
        out_tt = (proc_tt.stdout or "") + "\n" + (proc_tt.stderr or "")
        print(out_tt.strip())
        parsed_tt = _extract_last_json(out_tt)
        if proc_tt.returncode == 0 and bool(parsed_tt and parsed_tt.get("success") is True):
            tt_url = (parsed_tt or {}).get("video_url", "")
            slot["tiktok_done"] = True
            slot["tiktok_at"] = _now_iso()
            slot["tiktok_url"] = tt_url
            _save_state(state)
            results.append(f"- TikTok: Đăng công khai thành công {tt_url}".rstrip())
        else:
            err_detail = (parsed_tt or {}).get("error") or out_tt.strip()[-200:]
            results.append(f"- TikTok: Lỗi ({err_detail})")
    else:
        results.append(f"- TikTok: Thiếu file {sales_video.name} hoặc {sales_cap_file.name}")

    title, desc = _football_news_text(date_str, yt_meta_file, yt_cap_file)
    _publish_tiktok_video(state, slot, results, yt_video, f"{title}\n\n{desc}"[:2000], news=True)

    if slot.get("youtube_done"):
        results.append(f"- YouTube: Đã đăng trước đó ({slot.get('youtube_url', '')})")
    elif yt_video.is_file():
        with ChromePauseGuard("main", wait_sec=20), _SlotLock("yt_profile_main", stale_sec=900, raw_name=True, wait_sec=180):
            proc_yt = _run_py(
                "tools/youtube_publisher_pw.py",
                [
                    "post",
                    "--account",
                    ACCOUNT_MAIN,
                    "--video",
                    str(yt_video),
                    "--title",
                    title,
                    "--description",
                    desc,
                    "--privacy",
                    "PUBLIC",
                    "--headed",
                ],
                timeout=420,
            )
        out_yt = (proc_yt.stdout or "") + "\n" + (proc_yt.stderr or "")
        print(out_yt.strip())
        _store_youtube_result(state, slot, results, proc_yt, out_yt)
    else:
        results.append(f"- YouTube: Thiếu file {yt_video.name}")

    has_err = any(("Lỗi" in r or "Thiếu file" in r) for r in results)
    if has_err or os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
        send_telegram(f"⚠️ Báo cáo L&A Sport khung 15:00 ({date_str}):\n" + "\n".join(results))
    return 0


def cmd_publish_1955(date_str: str, ai_label: bool = False) -> int:
    with _SlotLock("1955", stale_sec=900) as lock:
        if not lock.acquired:
            print(f"Khung 20:00 ({date_str}) đang có tiến trình khác chạy, bỏ qua lượt kích hoạt trùng.")
            return 0
        if highlights_only():
            print("L&A Sport: đã tắt poster bán áo.")
            return 0
        return _cmd_publish_1955_inner(date_str, ai_label=ai_label)


def _cmd_publish_1955_inner(date_str: str, ai_label: bool = False) -> int:
    state = _load_state()
    slot_key = f"{date_str}_1955"
    slot = state.setdefault(slot_key, {})
    if slot.get("fb_done"):
        print(f"Khung 20:00 ngày {date_str} đã đăng trước đó ({slot.get('fb_at')}), bỏ qua.")
        return 0

    poster = LA_SPORT_DIR / f"{date_str}-1955-poster.png"
    caption_file = LA_SPORT_DIR / f"{date_str}-1955-caption.txt"
    meta_file = LA_SPORT_DIR / f"{date_str}-1955-meta.json"
    use_ai_label = _slot_wants_ai_label(meta_file, ai_label)

    if not poster.exists():
        lookbook_dir = LA_SPORT_DIR / "lookbook-drive"
        lookbooks = sorted(lookbook_dir.glob("lookbook-*.jpg")) if lookbook_dir.exists() else []
        if lookbooks:
            import random
            poster = random.choice(lookbooks)

    if not poster.exists():
        msg = f"⚠️ Chưa thể đăng Facebook L&A Sport khung 19:55 ({date_str}): thiếu file poster và không có ảnh trong lookbook-drive."
        print(msg)
        send_telegram(msg)
        return 1

    if caption_file.exists():
        caption = caption_file.read_text(encoding="utf-8").strip()
    else:
        caption = (
            "⚽ LÊN ĐỒ RA SÂN CÙNG L&A SPORT!\n"
            "Bộ sưu tập áo bóng đá mới nhất — vải mè thoáng mát, form chuẩn, lên sân cực nét.\n"
            "🔥 Giá lẻ: 199K/bộ (Free in tên số)\n"
            "🔥 Đặt đội từ 10 bộ: 185K/bộ (Free in tên số)\n"
            "📍 Tây Hồ - Ba Đình, Hà Nội | 📲 Zalo/Hotline: 0389.586.668\n"
            "#LASport #AoBongDa #DoDaBong #BongDaPhui"
        )
    if not caption:
        send_telegram(f"⚠️ File caption 19:55 ({date_str}) bị rỗng, dừng đăng.")
        return 1

    fb_cmd_args = [
        "publish",
        "--account",
        ACCOUNT_MAIN,
        "--page",
        FB_PAGE_ID,
        "--text",
        caption,
        "--media",
        str(poster),
    ]
    if use_ai_label:
        fb_cmd_args.append("--ai-label")

    with ChromePauseGuard("main", wait_sec=20):
        proc = _run_py(
            "tools/fb_personal_publisher.py",
            fb_cmd_args,
            timeout=420,
        )

    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    print(out.strip())
    ok = proc.returncode == 0
    if ok:
        slot["fb_done"] = True
        slot["fb_at"] = _now_iso()
        _save_state(state)
        if os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
            send_telegram(f"✅ Đã đăng Poster bán hàng L&A Sport khung 19:55 ({date_str}) lên Fanpage.")
        return 0

    send_telegram(f"⚠️ Lỗi đăng Poster Facebook L&A Sport khung 19:55 ({date_str}):\n{out.strip()[-400:]}")
    return 1


def cmd_publish_2015(date_str: str, skip_youtube: bool = False) -> int:
    with _SlotLock("2015", stale_sec=900) as lock:
        if not lock.acquired:
            print(f"Khung 20:05 ({date_str}) đang có tiến trình khác chạy, bỏ qua lượt kích hoạt trùng.")
            return 0
        if highlights_only():
            return _publish_highlight_slot(date_str, "2015", skip_youtube=skip_youtube)
        return _cmd_publish_2015_inner(date_str)


def _cmd_publish_2015_inner(date_str: str) -> int:
    state = _load_state()
    slot_key = f"{date_str}_2015"
    slot = state.setdefault(slot_key, {})
    if all(slot.get(key) for key in ("tiktok_sales_done", "tiktok_news_done", "youtube_done")):
        print(f"Khung 20:05 ngày {date_str} đã đăng đủ bài trước đó, bỏ qua không đăng trùng.")
        return 0

    tt_video = LA_SPORT_DIR / f"{date_str}-2015-tiktok-sales.mp4"
    tt_cap_file = LA_SPORT_DIR / f"{date_str}-2015-tiktok-caption.txt"
    yt_video = LA_SPORT_DIR / f"{date_str}-2015-yt-video.mp4"
    yt_meta_file = LA_SPORT_DIR / f"{date_str}-2015-yt-meta.json"
    yt_cap_file = LA_SPORT_DIR / f"{date_str}-2015-yt-caption.txt"

    results = []

    title, desc = _football_news_text(date_str, yt_meta_file, yt_cap_file)
    if _reconcile_evening_tiktok(state, slot, tt_video, yt_video):
        sales_caption = tt_cap_file.read_text(encoding="utf-8") if tt_cap_file.is_file() else ""
        _publish_tiktok_video(state, slot, results, tt_video, sales_caption, news=False)
        _publish_tiktok_video(state, slot, results, yt_video, f"{title}\n\n{desc}"[:2000], news=True)
    else:
        results.append("- TikTok: Lỗi (chưa xác định được video đã đăng trong lịch sử cũ)")

    # 2. YouTube Shorts
    if slot.get("youtube_done"):
        results.append(f"- YouTube: Đã đăng trước đó ({slot.get('youtube_url', '')})")
    elif yt_video.is_file():
        with ChromePauseGuard("main", wait_sec=20), _SlotLock("yt_profile_main", stale_sec=900, raw_name=True, wait_sec=180):
            proc_yt = _run_py(
                "tools/youtube_publisher_pw.py",
                [
                    "post",
                    "--account",
                    ACCOUNT_MAIN,
                    "--video",
                    str(yt_video),
                    "--title",
                    title,
                    "--description",
                    desc,
                    "--privacy",
                    "PUBLIC",
                    "--headed",
                ],
                timeout=420,
            )
        out_yt = (proc_yt.stdout or "") + "\n" + (proc_yt.stderr or "")
        print(out_yt.strip())
        _store_youtube_result(state, slot, results, proc_yt, out_yt)
    else:
        results.append(f"- YouTube: Thiếu file {yt_video.name}")

    has_err = any(("Lỗi" in r or "Thiếu file" in r) for r in results)
    if has_err or os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
        send_telegram(f"⚠️ Báo cáo L&A Sport khung 20:05 ({date_str}):\n" + "\n".join(results))
    return 0


def cmd_seed_post() -> int:
    with _SlotLock("seed_post", stale_sec=600) as lock:
        if not lock.acquired:
            print("Tiến trình seed1 đang chạy ở lượt khác, bỏ qua lượt kích hoạt trùng.")
            return 0
        with ChromePauseGuard("seed1", wait_sec=20):
            proc = _run_py("tools/la_sport_page_seed_daily.py", ["--live"], timeout=300)
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        print(out.strip(), flush=True)
        return 0 if proc.returncode == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="L&A Sport schedule runner")
    parser.add_argument("action", choices=["publish-0955", "publish-1515", "publish-1955", "publish-2015", "seed-post"])
    parser.add_argument("--date", default=_today_str(), help="YYYY-MM-DD")
    parser.add_argument("--ai-label", action="store_true", help="Bật nhãn AI trên Facebook nếu bài dùng ảnh/video AI")
    parser.add_argument("--skip-youtube", action="store_true", help="Bỏ qua bước đăng YouTube (dùng khi kênh YouTube đang tạm dừng)")
    args = parser.parse_args()

    if args.action == "publish-0955":
        return cmd_publish_0955(args.date, ai_label=args.ai_label, skip_youtube=args.skip_youtube)
    if args.action == "publish-1515":
        return cmd_publish_1515(args.date, ai_label=args.ai_label, skip_youtube=args.skip_youtube)
    if args.action == "publish-1955":
        return cmd_publish_1955(args.date, ai_label=args.ai_label)
    if args.action == "publish-2015":
        return cmd_publish_2015(args.date, skip_youtube=args.skip_youtube)
    if args.action == "seed-post":
        return cmd_seed_post()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
