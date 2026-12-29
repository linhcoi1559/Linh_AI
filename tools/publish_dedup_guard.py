"""
Chốt chặn chống đăng trùng đa lớp dùng chung cho mọi trình xuất bản (YouTube, TikTok, Facebook).
- Khóa file theo (platform, account_id) ngăn 2 tiến trình đăng song song cùng lúc.
- Lưu chữ ký (media SHA-256 + tiêu đề/caption chuẩn hóa + đích đăng) vào data/publish_dedup_guard.json
  để chặn mọi lệnh gọi trùng từ bất kỳ script, lịch chạy hay tác vụ AI nào trong vòng 48 giờ.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
GUARD_FILE = DATA_DIR / "publish_dedup_guard.json"
DEFAULT_COOLDOWN_HOURS = 48


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _norm_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
    return cleaned[:220]


def media_sha256(file_path: str | Path) -> str:
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        return ""
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _load_guard() -> Dict[str, Any]:
    if not GUARD_FILE.exists():
        return {"records": []}
    try:
        data = json.loads(GUARD_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("records"), list):
            return data
    except Exception:
        pass
    return {"records": []}


def _save_guard(data: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data["records"] = data.get("records", [])[-500:]
    tmp = GUARD_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(GUARD_FILE)


def find_recent_duplicate(
    platform: str,
    account_id: str,
    target_id: str = "",
    media_path: str | Path = "",
    title_or_caption: str = "",
    cooldown_hours: int = DEFAULT_COOLDOWN_HOURS,
) -> Optional[Dict[str, Any]]:
    """Kiểm tra xem nội dung này đã được đăng thành công trong `cooldown_hours` gần nhất chưa."""
    data = _load_guard()
    cutoff = time.time() - cooldown_hours * 3600
    fhash = media_sha256(media_path) if media_path else ""
    ntext = _norm_text(title_or_caption)
    tgt = (target_id or account_id or "").strip().lower()
    plat = platform.strip().lower()
    acc = account_id.strip().lower()

    for rec in reversed(data.get("records", [])):
        if rec.get("ts", 0) < cutoff:
            continue
        if rec.get("platform") != plat:
            continue
        if rec.get("account_id") != acc:
            continue
        if tgt and rec.get("target_id") and rec.get("target_id") != tgt:
            continue
        if fhash and rec.get("media_sha256") == fhash:
            return rec
        if ntext and len(ntext) >= 16 and rec.get("norm_text") == ntext:
            return rec
    return None


def record_published(
    platform: str,
    account_id: str,
    target_id: str = "",
    media_path: str | Path = "",
    title_or_caption: str = "",
    result_url: str = "",
) -> None:
    """Ghi nhận đã đăng thành công vào sổ chống trùng."""
    data = _load_guard()
    rec = {
        "ts": time.time(),
        "at": _now_iso(),
        "platform": platform.strip().lower(),
        "account_id": account_id.strip().lower(),
        "target_id": (target_id or account_id or "").strip().lower(),
        "media_sha256": media_sha256(media_path) if media_path else "",
        "media_name": Path(media_path).name if media_path else "",
        "norm_text": _norm_text(title_or_caption),
        "result_url": result_url or "",
    }
    data.setdefault("records", []).append(rec)
    _save_guard(data)


def is_pid_alive(pid: Any) -> bool:
    """Kiem tra PID con ton tai thuc te hay da chet (tranh lock treo khi crash/restart)."""
    try:
        pid_int = int(pid)
    except (TypeError, ValueError):
        return False
    if pid_int <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid_int)
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == STILL_ACTIVE
                return False
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return True
    try:
        os.kill(pid_int, 0)
        return True
    except OSError:
        return False


def _lock_owner_alive(lock_file: Path, stale_sec: int) -> bool:
    if not lock_file.exists():
        return False
    age = time.time() - lock_file.stat().st_mtime
    if age >= stale_sec:
        return False
    try:
        info = json.loads(lock_file.read_text(encoding="utf-8"))
        pid = info.get("pid") if isinstance(info, dict) else None
        if pid is not None and not is_pid_alive(pid):
            return False
    except Exception:
        pass
    return True


def acquire_pid_lock(lock_file: Path, stale_sec: int = 900, owner: str = "", wait_sec: int = 0) -> bool:
    """Chiếm khóa file kèm kiểm tra PID còn sống; chờ tối đa wait_sec nếu đang có tiến trình sống giữ."""
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + max(0, int(wait_sec))
    while True:
        if not _lock_owner_alive(lock_file, stale_sec):
            payload: Dict[str, Any] = {"pid": os.getpid(), "started_at": _now_iso()}
            if owner:
                payload["owner"] = owner
            lock_file.write_text(json.dumps(payload), encoding="utf-8")
            return True
        if time.time() >= deadline:
            return False
        time.sleep(3)


def release_pid_lock(lock_file: Path) -> None:
    try:
        if lock_file.exists():
            lock_file.unlink()
    except Exception:
        pass


class PublishAccountLock:
    """Khóa file theo (platform, account_id) ngăn chạy đè song song, tự dọn lock của PID đã chết."""

    def __init__(self, platform: str, account_id: str, stale_sec: int = 900, wait_sec: int = 0) -> None:
        safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", f"{platform}_{account_id}".lower())
        self.lock_file = DATA_DIR / f"pub_lock_{safe}.lock"
        self.stale_sec = stale_sec
        self.wait_sec = max(0, int(wait_sec))
        self.acquired = False

    def __enter__(self) -> "PublishAccountLock":
        self.acquired = acquire_pid_lock(self.lock_file, stale_sec=self.stale_sec, wait_sec=self.wait_sec)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if not self.acquired:
            return
        release_pid_lock(self.lock_file)
