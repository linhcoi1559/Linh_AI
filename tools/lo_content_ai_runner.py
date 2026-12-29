#!/usr/bin/env python3
"""
Script độc lập cho lịch đăng Lò Content AI (YouTube: locontentai, TikTok: l.content.ai).
Chỉ đăng file shorts-*.mp4 chưa đăng; video dài đã dừng theo yêu cầu chủ.
Tìm file chưa đăng trong brains/Brain Default/lo-content-ai/.
"""
from __future__ import annotations
from nova_media_quality import editorial_block_reason

import argparse
import datetime
import json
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
CHANNEL_DIR = ROOT_DIR / "brains" / "Brain Default" / "lo-content-ai"
DATA_DIR = ROOT_DIR / "data"
POSTED_STATE = DATA_DIR / "lo_content_ai_posted.json"
LOCK_FILE = DATA_DIR / "lo_content_ai_runner.lock"
YT_POST_SCRIPT = ROOT_DIR / "tools" / "youtube_publisher_pw.py"
TT_POST_SCRIPT = ROOT_DIR / "tools" / "tiktok_publisher.py"
YT_ACCOUNT = "locontentai"
TT_ACCOUNT = "l.content.ai"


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
    if kind != "shorts":
        return None
    if not CHANNEL_DIR.exists():
        return None
    prefix = "shorts-" if kind == "shorts" else "long-"
    candidates: List[Path] = sorted(
        [p for p in CHANNEL_DIR.glob(f"{prefix}*.mp4") if p.is_file() and not editorial_block_reason(p)
         and not posted.get(p.name, {}).get("old_youtube_duplicate")
         and not ((posted.get(p.name, {}).get("youtube_ok") or posted.get(p.name, {}).get("youtube_pending"))
                  and (kind != "shorts" or posted.get(p.name, {}).get("tiktok_ok")))],
        key=lambda p: p.name,
    )
    return candidates[0] if candidates else None


def _get_meta(video_path: Path, kind: str) -> tuple[str, str, Optional[Path]]:
    stem = video_path.stem
    title = stem.replace("-", " ").title()
    if kind == "shorts" and "#Shorts" not in title:
        title = f"{title} #Shorts"
    desc = "Lò Content AI | Contact: linhnguyenhn1559@gmail.com | TikTok: @l.content.ai"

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


def _publish_succeeded(proc: subprocess.CompletedProcess) -> bool:
    if proc.returncode != 0:
        return False
    text = proc.stdout or ""
    index = text.rfind("{")
    while index >= 0:
        try:
            result = json.loads(text[index:].strip())
            if isinstance(result, dict):
                return result.get("success") is True
        except json.JSONDecodeError:
            pass
        index = text.rfind("{", 0, index)
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=["shorts", "long"], default="shorts")
    args = parser.parse_args()
    if args.kind != "shorts":
        print("[SKIP] Lò Content chỉ đăng Shorts theo yêu cầu chủ ngày 16/12/2026.")
        return 0

    if not acquire_pid_lock(LOCK_FILE):
        print("[SKIP] Tiến trình Lò Content AI khác đang chạy.")
        return 0

    try:
        state = _load_posted()
        posted = state.setdefault("posted", {})
        while True:
            video = _find_next_video(args.kind, posted)
            if not video:
                print(f"[SKIP] Không còn video {args.kind} chưa đăng trong {CHANNEL_DIR}")
                return 0

            previous = posted.get(video.name, {})
            yt_result = {}
            tt_result = {}
            title, desc, thumb = _get_meta(video, args.kind)
            yt_cmd = [
                str(VENV_PY),
                "-X",
                "utf8",
                str(YT_POST_SCRIPT),
                "post",
                "--account",
                YT_ACCOUNT,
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
                yt_cmd.extend(["--thumbnail", str(thumb)])

            yt_ok = bool(previous.get("youtube_ok"))
            yt_pending = bool(previous.get("youtube_pending"))
            if not yt_ok and not yt_pending:
                print(f"[RUN] Đăng {video.name} lên YouTube ({YT_ACCOUNT})...")
                yt_proc = subprocess.run(yt_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
                print(yt_proc.stdout)
                yt_result = publisher_result(yt_proc, accept_processing=True)
                if is_processing_receipt(yt_result):
                    previous = dict(previous, kind=args.kind, youtube_pending=True, youtube_url=yt_result["video_url"], youtube_checked_at=yt_result.get("checked_at"))
                    posted[video.name] = previous
                    _save_posted(state)
                    yt_pending = True
                yt_ok = yt_result.get("success") is True and not is_processing_receipt(yt_result)
                if yt_ok:
                    # Persist YouTube before TikTok can time out or the process can stop.
                    saved = dict(previous)
                    saved.update({
                        "kind": args.kind, "youtube_ok": True,
                        "tiktok_ok": previous.get("tiktok_ok", False) if args.kind == "shorts" else None,
                        "youtube_url": yt_result.get("video_url", ""),
                        "youtube_posted_at": receipt_time(yt_result, _now_iso()),
                        "youtube_existing_duplicate": is_existing(yt_result),
                        "posted_at": receipt_time(yt_result, _now_iso()),
                    })
                    if is_existing(yt_result):
                        saved["old_youtube_duplicate"] = True
                    posted[video.name] = saved
                    _save_posted(state)
                    previous = saved
                    if is_existing(yt_result):
                        print(f"[OLD] {video.name}: YouTube already published; choose a new video before posting TikTok.")
                        continue
                if not yt_ok and not yt_pending:
                    print(yt_proc.stderr, file=sys.stderr)

            tt_ok = bool(previous.get("tiktok_ok")) if args.kind == "shorts" else None
            if args.kind == "shorts" and not tt_ok and TT_POST_SCRIPT.exists():
                tt_cmd = [
                    str(VENV_PY),
                    "-X",
                    "utf8",
                    str(TT_POST_SCRIPT),
                    "post",
                    "--account",
                    TT_ACCOUNT,
                    "--video",
                    str(video),
                    "--caption",
                    title,
                ]
                print(f"[RUN] Đăng {video.name} lên TikTok ({TT_ACCOUNT})...")
                tt_proc = subprocess.run(tt_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
                print(tt_proc.stdout)
                tt_result = publisher_result(tt_proc)
                tt_ok = tt_result.get("success") is True
                if not tt_ok:
                    print(tt_proc.stderr, file=sys.stderr)

            if args.kind == "shorts" and not tt_ok and not TT_POST_SCRIPT.exists():
                print(f"[ERR] Thiếu bộ đăng TikTok: {TT_POST_SCRIPT}", file=sys.stderr)

            complete = yt_ok and (args.kind != "shorts" or tt_ok)
            if yt_ok or tt_ok or yt_pending:
                entry = dict(previous)
                entry.update({"kind": args.kind, "youtube_ok": yt_ok, "tiktok_ok": tt_ok})
                for prefix, result in (("youtube", yt_result), ("tiktok", tt_result)):
                    if result.get("success") is True:
                        entry[prefix + "_url"] = result.get("video_url", "")
                        entry[prefix + "_posted_at"] = (
                            previous.get("youtube_posted_at") if prefix == "youtube" else None
                        ) or receipt_time(result, _now_iso())
                        entry[prefix + "_existing_duplicate"] = is_existing(result)
                times = [entry.get(k) for k in ("youtube_posted_at", "tiktok_posted_at") if entry.get(k)]
                entry["posted_at"] = max(times) if times else previous.get("posted_at")
                posted[video.name] = entry
                _save_posted(state)
                new_upload = any(r.get("success") is True and not is_existing(r) for r in (yt_result, tt_result))
                duplicate_only = any(is_existing(r) for r in (yt_result, tt_result)) and not new_upload
                if complete and duplicate_only:
                    print(f"[OLD] {video.name} already published; advancing queue, not a new upload.")
                    continue
                # An old TikTok receipt is not a fresh post for this run.
                slot_complete = complete and not is_existing(tt_result)
                status = "PROCESSING" if yt_pending else "OK" if slot_complete else "PARTIAL"
                print(f"[{status}] {video.name} (YT={yt_ok}, TT={tt_ok})")
                return 0 if slot_complete or (yt_pending and (args.kind != "shorts" or tt_ok)) else 1
            return 1
    finally:
        release_pid_lock(LOCK_FILE)


if __name__ == "__main__":
    sys.exit(main())
