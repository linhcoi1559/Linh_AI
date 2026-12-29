#!/usr/bin/env python3
"""
Script độc lập cho lịch đăng YouTube kênh Giải Mã & Xếp Hạng 60s (@GiaiMaXepHang60s, account: giaimaxephang60s).
Hỗ trợ 2 định dạng:
- --kind shorts: tìm file shorts-*.mp4 chưa đăng trong brains/Brain Default/giai-ma-xep-hang-60s/ (bỏ qua file mẫu).
- --kind long: tìm file long-*.mp4 chưa đăng trong brains/Brain Default/giai-ma-xep-hang-60s/.
Lưu trạng thái vào data/giai_ma_xep_hang_posted.json và báo Telegram.
"""
from __future__ import annotations
from nova_media_quality import editorial_block_reason
from publisher_receipts import is_processing_receipt

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from publish_dedup_guard import acquire_pid_lock, release_pid_lock

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent.parent
VENV_PY = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
CHANNEL_DIR = ROOT_DIR / "brains" / "Brain Default" / "giai-ma-xep-hang-60s"
DATA_DIR = ROOT_DIR / "data"
POSTED_STATE = DATA_DIR / "giai_ma_xep_hang_posted.json"
LOCK_FILE = DATA_DIR / "giai_ma_xep_hang_runner.lock"
PROFILE_LOCK_FILE = DATA_DIR / "yt_profile_sinhton24h.lock"
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _load_posted() -> Dict[str, Any]:
    if not POSTED_STATE.exists():
        return {"posted": {}}
    try:
        return json.loads(POSTED_STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"posted": {}}


def _save_posted(data: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    POSTED_STATE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def send_telegram(text: str) -> None:
    from tg_notify import send_telegram_text

    if not send_telegram_text(text, chat_id=TELEGRAM_CHAT_ID):
        print("[WARN] Telegram send failed")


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


def _find_unposted_video(kind: str, posted_map: Dict[str, Any]) -> Optional[Path]:
    if not CHANNEL_DIR.exists():
        return None
    pattern = "shorts-*.mp4" if kind == "shorts" else "long-*.mp4"
    candidates: List[Path] = []
    for p in CHANNEL_DIR.glob(pattern):
        if not p.is_file() or "mau" in p.name.lower():
            continue
        if p.name not in posted_map and not editorial_block_reason(p):
            candidates.append(p)
    candidates.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def _metadata_for_video(video_path: Path, kind: str) -> tuple[str, str]:
    meta_json = video_path.with_suffix(".json")
    if meta_json.exists():
        try:
            meta = json.loads(meta_json.read_text(encoding="utf-8"))
            title = str(meta.get("title") or "").strip()
            desc = str(meta.get("description") or "").strip()
            if title:
                default_tags = (
                    "#Shorts #GiaiMa #XepHang #GiaiMaXepHang60s"
                    if kind == "shorts"
                    else "#GiaiMa #XepHang #SuThatLa #TongHop #GiaiMaXepHang60s"
                )
                return title[:95], desc or f"{title} {default_tags}"
        except Exception:
            pass

    prefix = "shorts-" if kind == "shorts" else "long-"
    stem = video_path.stem.replace(prefix, "")
    parts = [w for w in stem.split("-") if not w.isdigit()]
    topic = " ".join(parts).strip() or (
        "Sự thật lạ và bảng xếp hạng thú vị hôm nay"
        if kind == "shorts"
        else "Giải mã sâu và xếp hạng những sự thật bí ẩn ít người biết"
    )
    if kind == "shorts":
        title = f"{topic[:82]} #Shorts"
        desc = (
            f"{topic}. Theo dõi Giải Mã & Xếp Hạng 60s (@GiaiMaXepHang60s) để khám phá thêm các bảng xếp hạng và sự thật thú vị mỗi ngày! "
            "#Shorts #GiaiMa #XepHang #SuThatLa #GiaiMaXepHang60s"
        )
    else:
        title = topic[:95]
        desc = (
            f"{topic}. Phân tích chuyên sâu và xếp hạng trực quan trên kênh Giải Mã & Xếp Hạng 60s (@GiaiMaXepHang60s). "
            "Đăng ký kênh để đón xem các tập giải mã dài mỗi tuần! "
            "#GiaiMa #XepHang #SuThatLa #KhoaHoc #GiaiMaXepHang60s"
        )
    return title, desc


def _wait_profile_lock(stale_sec: int = 900) -> bool:
    return acquire_pid_lock(PROFILE_LOCK_FILE, stale_sec=stale_sec, owner="giaimaxephang60s", wait_sec=180)


def _release_file(path: Path) -> None:
    release_pid_lock(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Runner đăng video Giải Mã & Xếp Hạng 60s")
    parser.add_argument("--kind", choices=["shorts", "long"], default="shorts")
    args = parser.parse_args()

    if not acquire_pid_lock(LOCK_FILE, stale_sec=900, owner="giaimaxephang60s"):
        print("Tiến trình Giải Mã & Xếp Hạng 60s khác đang chạy, bỏ qua lượt kích hoạt trùng.")
        return 0
    try:
        return _run_main(args.kind)
    finally:
        _release_file(LOCK_FILE)


def _run_main(kind: str) -> int:
    state = _load_posted()
    posted_map = state.setdefault("posted", {})
    posted_slots = state.setdefault("posted_slots", {})
    slot_key = f"{datetime.datetime.now().strftime('%Y-%m-%d_%H')}_{kind}"
    pending_map=state.setdefault('pending',{})
    if any(entry.get('slot')==slot_key for entry in pending_map.values() if isinstance(entry,dict)):
        print(f'Khung {slot_key}: video đã tải xong, đang chờ YouTube xử lý; không tải bản khác.')
        return 0
    if slot_key in posted_slots:
        print(f"Khung {slot_key} của Giải Mã & Xếp Hạng 60s đã đăng ({posted_slots[slot_key]}), bỏ qua không đăng trùng.")
        return 0
    kind_label = "YouTube Shorts" if kind == "shorts" else "Video dài 10-15 phút"

    video = _find_unposted_video(kind, {**posted_map, **pending_map})
    if not video:
        msg = (
            f"⚠️ Giải Mã & Xếp Hạng 60s: Chưa có {kind_label} mới chưa đăng trong kho "
            f"({CHANNEL_DIR.name}) cho khung giờ hiện tại. Anh Linh nhắn em tạo thêm lô mới hoặc kiểm tra lại nhé."
        )
        print(msg)
        send_telegram(msg)
        return 1

    title, desc = _metadata_for_video(video, kind)
    py_exe = str(VENV_PY) if VENV_PY.exists() else sys.executable
    cmd = [
        py_exe,
        "-X",
        "utf8",
        str(ROOT_DIR / "tools" / "youtube_publisher_pw.py"),
        "post",
        "--account",
        "giaimaxephang60s",
        "--video",
        str(video),
        "--title",
        title,
        "--description",
        desc,
        "--privacy",
        "PUBLIC",
        "--headed",
    ]
    timeout_sec = 2700 if kind == "long" else 420
    if not _wait_profile_lock():
        send_telegram("⚠️ Giải Mã & Xếp Hạng 60s: Hồ sơ Chrome sinhton24h đang bị kênh khác giữ quá lâu, bỏ qua lượt này.")
        return 1
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout_sec)
    finally:
        _release_file(PROFILE_LOCK_FILE)
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    print(out.strip())
    parsed = _extract_last_json(out)
    if is_processing_receipt(parsed):
        pending_map[video.name]={
            'status':'processing','upload_complete':True,'publish_requested':True,
            'video_url':parsed['video_url'],'title':title,'kind':kind,'slot':slot_key,
            'checked_at':parsed.get('checked_at') or _now_iso(),
        }
        _save_posted(state)
        print('Đã tải xong, đang chờ YouTube xử lý SD: '+parsed['video_url']+'; không tải lại.')
        return 0
    if proc.returncode == 0 and parsed and parsed.get("success") is True:
        url = (parsed or {}).get("video_url", "")
        posted_map[video.name] = {"posted_at": _now_iso(), "kind": kind, "video_url": url, "title": title, "slot": slot_key}
        posted_slots[slot_key] = video.name
        _save_posted(state)
        if os.environ.get("NOVA_NOTIFY_SUCCESS", "0") == "1":
            send_telegram(f"✅ Đã đăng {kind_label} Giải Mã & Xếp Hạng 60s:\n- Tiêu đề: {title}\n- Link: {url}")
        return 0

    send_telegram(f"⚠️ Lỗi đăng {kind_label} Giải Mã & Xếp Hạng 60s ({video.name}):\n{out.strip()[-400:]}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
