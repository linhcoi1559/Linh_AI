#!/usr/bin/env python3
"""
Script độc lập cho lịch đăng YouTube kênh Frost Chronicles (@FrostChroniclesUS, account: loannguyenhn1559).
Tìm file shorts-*.mp4 hoặc long-*.mp4 chưa đăng trong brains/Brain Default/frost-chronicles/ để đăng.
"""
from __future__ import annotations
from nova_media_quality import editorial_block_reason

import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from publish_dedup_guard import acquire_pid_lock, release_pid_lock
from publisher_receipts import publisher_result, is_existing, receipt_time, is_processing_receipt

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent.parent
VENV_PY = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
CHANNEL_DIR = ROOT_DIR / "brains" / "Brain Default" / "frost-chronicles"
DATA_DIR = ROOT_DIR / "data"
POSTED_STATE = DATA_DIR / "frost_chronicles_posted.json"
LOCK_FILE = DATA_DIR / "frost_chronicles_runner.lock"
YT_POST_SCRIPT = ROOT_DIR / "tools" / "youtube_publisher_pw.py"
ACCOUNT = "loannguyenhn1559"


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _load_posted() -> Dict[str, Any]:
    if POSTED_STATE.exists():
        try:
            return json.loads(POSTED_STATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"posted": {}}


def _save_posted(state: Dict[str, Any]) -> None:
    POSTED_STATE.parent.mkdir(parents=True, exist_ok=True)
    POSTED_STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _find_next_video(kind: str, posted: Dict[str, Any]) -> Optional[Path]:
    if not CHANNEL_DIR.exists():
        return None
    prefix = "shorts-" if kind == "shorts" else "long-"
    candidates: List[Path] = sorted(
        [p for p in CHANNEL_DIR.glob(f"{prefix}*.mp4") if p.is_file() and p.name not in posted and not editorial_block_reason(p)],
        key=lambda p: p.name,
    )
    return candidates[0] if candidates else None


def _get_meta(video_path: Path, kind: str) -> tuple[str, str, Optional[Path]]:
    stem = video_path.stem
    title = stem.replace("-", " ").title()
    if kind == "shorts" and "#Shorts" not in title:
        title = f"{title} #Shorts"
    desc = "Frost Chronicles | Contact: linhnguyenhn1559@gmail.com | TikTok: @linhsport_"

    for ext in (".json", ".txt"):
        meta_file = video_path.with_suffix(ext)
        if meta_file.exists():
            try:
                raw = meta_file.read_text(encoding="utf-8").strip()
                if ext == ".json":
                    data = json.loads(raw)
                    title = data.get("title") or title
                    desc = data.get("description") or desc
                else:
                    lines = [l.strip() for l in raw.splitlines() if l.strip()]
                    if lines:
                        title = lines[0][:100]
                        if len(lines) > 1:
                            desc = "\n".join(lines[1:])
                break
            except Exception:
                pass

    thumb: Optional[Path] = None
    for ext in (".jpg", ".jpeg", ".png"):
        cand = video_path.with_suffix(ext)
        if cand.exists():
            thumb = cand
            break
    return title, desc, thumb


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=["shorts", "long"], default="shorts")
    args = parser.parse_args()

    if not acquire_pid_lock(LOCK_FILE):
        print("[SKIP] Tiến trình Frost Chronicles khác đang chạy.")
        return 0

    try:
        state = _load_posted()
        posted = state.setdefault("posted", {})
        pending = state.setdefault("pending", {})
        while True:
            video = _find_next_video(args.kind, {**posted, **pending})
            if not video:
                print(f"[SKIP] Không còn video {args.kind} chưa đăng trong {CHANNEL_DIR}")
                return 0

            title, desc, thumb = _get_meta(video, args.kind)
            cmd = [
                str(VENV_PY),
                "-X",
                "utf8",
                str(YT_POST_SCRIPT),
                "post",
                "--account",
                ACCOUNT,
                "--video",
                str(video),
                "--title",
                title,
                "--description",
                desc,
                "--privacy",
                "PUBLIC",
            ]
            if thumb:
                cmd.extend(["--thumbnail", str(thumb)])

            print(f"[RUN] Đăng {video.name} lên YouTube ({ACCOUNT})...")
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            print(proc.stdout)
            result = publisher_result(proc, accept_processing=True)
            if is_processing_receipt(result):
                pending[video.name] = dict(result, kind=args.kind)
                _save_posted(state)
                print('[PROCESSING] Đã tải xong, chờ YouTube xử lý; không tải lại: ' + result['video_url'])
                return 0
            if proc.returncode != 0:
                print(proc.stderr, file=sys.stderr)
                return proc.returncode

            if result.get("success") is not True:
                print("[ERR] Publisher did not confirm success.", file=sys.stderr)
                return 1
            duplicate = is_existing(result)
            posted[video.name] = {
                "posted_at": receipt_time(result, _now_iso()), "kind": args.kind, "account": ACCOUNT,
                "video_url": result.get("video_url", ""), "existing_duplicate": duplicate,
            }
            _save_posted(state)
            if duplicate:
                print(f"[OLD] {video.name} already published; advancing queue, not a new upload.")
                continue
            print(f"[OK] Đã đăng xong {video.name}")
            return 0
    finally:
        release_pid_lock(LOCK_FILE)


if __name__ == "__main__":
    sys.exit(main())
