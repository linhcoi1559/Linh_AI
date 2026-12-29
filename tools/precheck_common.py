#!/usr/bin/env python3
"""Shared stdlib-only helpers for 0-token schedule pre-check scripts."""
from __future__ import annotations
from nova_media_quality import editorial_block_reason

import datetime
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(r"C:\Users\Admin\Desktop\\Nova")
BRAIN_ROOT = ROOT_DIR / "brains" / "Brain Default"
DATA_DIR = ROOT_DIR / "data"
VENV_PY = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
PORT = os.environ.get("JAVIS_PORT", "7788")


def is_dry_run() -> bool:
    return "--dry-run" in sys.argv or os.environ.get("PRECHECK_DRY_RUN", "") == "1"


def today_str() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d")


def load_json(path: Path, default: Any = None) -> Any:
    if default is None:
        default = {}
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def nonempty_file(path: Path, min_bytes: int = 1) -> bool:
    try:
        if path.suffix.lower() in {".mp4",".mov",".webm",".mkv"} and editorial_block_reason(path):return False
        return path.is_file() and path.stat().st_size >= min_bytes
    except OSError:
        return False


def count_unposted(
    channel_dir: Path,
    state_file: Path,
    pattern: str = "shorts-*.mp4",
    min_bytes: int = 100_000,
) -> List[Path]:
    if not channel_dir.exists():
        return []
    state = load_json(state_file, {"posted": {}})
    unavailable = set()
    if isinstance(state, dict):
        for key in ("posted", "pending"):
            entries = state.get(key)
            if isinstance(entries, dict):
                unavailable.update(entries)

    found: List[Path] = []
    for p in channel_dir.glob(pattern):
        if "mau" in p.name.lower():
            continue
        if p.name in unavailable:
            continue
        if nonempty_file(p, min_bytes=min_bytes):
            found.append(p)
    found.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return found


def _api_base() -> str:
    return f"http://127.0.0.1:{PORT}"


def has_pending_label(label: str) -> bool:
    try:
        url = f"{_api_base()}/reminders?brain={urllib.parse.quote(str(BRAIN_ROOT))}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        for r in data.get("pending") or []:
            if r.get("label") == label:
                return True
    except Exception:
        pass
    return False


def trigger_oneoff_task(
    label: str,
    text: str,
    muc_quyen: str = "full",
    delay_min: float = 0.1,
) -> Dict[str, Any]:
    if is_dry_run():
        return {"ok": True, "dry_run": True, "label": label}
    if has_pending_label(label):
        return {"ok": True, "dedup": True, "label": label}

    text += (
        "\n\nQUY CHUẨN NỘI DUNG MỚI: Đọc E:/Nova/docs/video-content-quality.md. "
        "Không dùng ảnh dự phòng/album pan-zoom, không lặp clip/câu để đủ phút. "
        "Viết đủ lời giải thích và cảnh để đạt thời lượng plan đã chốt; không tự rút video dài xuống vài phút. Có shot plan các khoảng nguồn riêng và visual_purpose. "
        "Thiếu tư liệu thì bổ sung nguồn hợp lệ hoặc hoạt họa giải thích nguyên bản; phải đủ nội dung và thời lượng plan, báo rõ phần còn thiếu, không làm filler. "
        "L&A chỉ dựng highlight bóng đá có quyền dùng và bìa đúng pha bóng; Lò Content chỉ dựng Shorts và phải có thao tác thực từ nguồn được phép dùng. "
        "Kiểm từng cảnh, nguồn dữ kiện, âm thanh và giải mã toàn file. Không thay giờ đăng hay đăng trùng. Video chỉ sẵn sàng khi editorial_block_reason trả None. Tệp duyệt đặt đúng video.with_suffix('.quality-review.json'), ví dụ clip.mp4 đi với clip.quality-review.json, không phải clip.mp4.quality-review.json. SHA256 phải khớp, viết thường; chỉ approved sau khi thật sự kiểm cảnh, lời đọc và dữ kiện, không duyệt dựa riêng technical_verified. Thiếu duyệt phải báo rõ chưa sẵn sàng, không kết thúc SILENT như đã đủ kho."
    )
    payload = {
        "brain": str(BRAIN_ROOT),
        "text": text,
        "label": label[:120],
        "mode": "task",
        "delay_min": delay_min,
        "chat_id": TELEGRAM_CHAT_ID,
        "muc_quyen": muc_quyen,
        "created_by": "precheck_script",
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{_api_base()}/reminders",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def launch_detached_py(script_rel: str, args: List[str], log_name: str) -> int:
    py_exe = str(VENV_PY) if VENV_PY.exists() else sys.executable
    target = ROOT_DIR / script_rel
    if not target.exists():
        raise FileNotFoundError(f"Missing target script: {target}")
    if is_dry_run():
        return 0
    log_file = DATA_DIR / log_name
    log_file.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_file, "a", encoding="utf-8") as lf:
        lf.write(f"\n=== [{ts}] Launch {script_rel} {' '.join(args)} ===\n")
    log_handle = open(log_file, "a", encoding="utf-8")
    flags = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == "win32" else 0
    try:
        proc = subprocess.Popen(
            [py_exe, "-X", "utf8", str(target), *args],
            cwd=str(ROOT_DIR),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
    finally:
        log_handle.close()
    return proc.pid
