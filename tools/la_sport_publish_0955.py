"""
Script gop dang Video khung 09:55 hang ngay cho L&A Sport:
- Kiem tra file video va caption theo ngay (mac dinh hom nay YYYY-MM-DD).
- Co khoa chong chay song song va luu trang thai tung kenh theo ngay
  de tranh dang trung neu he thong thu lai.
- Dang tuan tu len Fanpage L&A Sport (100063454729141), TikTok main va YouTube main.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from publish_dedup_guard import acquire_pid_lock, release_pid_lock

ROOT_DIR = Path(__file__).resolve().parent.parent
LA_SPORT_DIR = ROOT_DIR / "brains" / "Brain Default" / "la-sport"
DATA_DIR = ROOT_DIR / "data"
STATE_FILE = DATA_DIR / "la_sport_publish_state.json"
LOCK_FILE = DATA_DIR / "la_sport_0955.lock"
YT_PROFILE_LOCK_FILE = DATA_DIR / "yt_profile_main.lock"

FB_PAGE_ID = "100063454729141"
ACCOUNT_ID = "main"
LOCK_STALE_SECONDS = 1200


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


def _acquire_lock() -> bool:
    return acquire_pid_lock(LOCK_FILE, stale_sec=LOCK_STALE_SECONDS, owner="la_sport_0955")


def _release_lock() -> None:
    release_pid_lock(LOCK_FILE)


def _extract_last_json(text: str) -> Optional[Dict[str, Any]]:
    idx = text.rfind("{")
    while idx != -1:
        candidate = text[idx:].strip()
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
        idx = text.rfind("{", 0, idx)
    return None


def _run_fb(video_path: Path, caption_text: str, ai_label: bool = False) -> Dict[str, Any]:
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        str(ROOT_DIR / "tools" / "fb_personal_publisher.py"),
        "publish",
        "--account",
        ACCOUNT_ID,
        "--page",
        FB_PAGE_ID,
        "--text",
        caption_text,
        "--media",
        str(video_path),
    ]
    if ai_label:
        cmd.append("--ai-label")
    proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=420)
    return {
        "success": proc.returncode == 0,
        "returncode": proc.returncode,
        "tail": (proc.stdout + "\n" + proc.stderr).strip()[-600:],
    }


def _run_tiktok(video_path: Path, caption_text: str) -> Dict[str, Any]:
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        str(ROOT_DIR / "tools" / "tiktok_publisher.py"),
        "post",
        "--account",
        ACCOUNT_ID,
        "--video",
        str(video_path),
        "--caption",
        caption_text,
        "--privacy",
        "PUBLIC",
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=420)
    parsed = _extract_last_json(proc.stdout)
    ok = proc.returncode == 0 and bool(parsed and parsed.get("success") is True)
    return {
        "success": ok,
        "returncode": proc.returncode,
        "result": parsed,
        "tail": (proc.stdout + "\n" + proc.stderr).strip()[-600:],
    }


def _extract_youtube_title(caption_text: str, target_date: str) -> str:
    first_line = ""
    for line in caption_text.splitlines():
        cleaned = line.strip()
        if cleaned:
            first_line = cleaned
            break
    # Loai bo emoji/ky tu dac biet o dau va cuoi dong
    first_line = re.sub(r"^[^\w\dÀ-ỹ]+|[^\w\dÀ-ỹ!?.,&+\-()]+$", "", first_line, flags=re.UNICODE).strip()
    if not first_line:
        first_line = f"Diem tin bong da {target_date} - L&A Sport"
    if len(first_line) > 90:
        cut = first_line[:90].rsplit(" ", 1)[0].strip()
        first_line = cut or first_line[:90]
    if "#shorts" not in first_line.lower() and len(first_line) + 8 <= 100:
        first_line = f"{first_line} #Shorts"
    return first_line


def _wait_yt_profile_lock(stale_sec: int = 900) -> bool:
    return acquire_pid_lock(YT_PROFILE_LOCK_FILE, stale_sec=stale_sec, owner="la_sport_0955", wait_sec=180)


def _release_yt_profile_lock() -> None:
    release_pid_lock(YT_PROFILE_LOCK_FILE)


def _run_youtube(video_path: Path, title: str, caption_text: str, privacy: str = "PUBLIC") -> Dict[str, Any]:
    if not _wait_yt_profile_lock():
        return {"success": False, "returncode": 1, "result": None, "tail": "yt_profile_main.lock timeout"}
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        str(ROOT_DIR / "tools" / "youtube_publisher_pw.py"),
        "post",
        "--account",
        ACCOUNT_ID,
        "--video",
        str(video_path),
        "--title",
        title,
        "--description",
        caption_text,
        "--privacy",
        privacy,
    ]
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=420)
    finally:
        _release_yt_profile_lock()
    parsed = _extract_last_json(proc.stdout)
    from publisher_receipts import is_processing_receipt
    ok = proc.returncode == 0 and bool(parsed and parsed.get("success") is True) and not is_processing_receipt(parsed)
    return {
        "success": ok,
        "returncode": proc.returncode,
        "result": parsed,
        "tail": (proc.stdout + "\n" + proc.stderr).strip()[-600:],
    }


def main() -> None:
    from la_sport_highlight_policy import highlights_only
    if highlights_only():
        print("L&A Sport: lượt quảng cáo áo đã dừng. Highlight chạy theo lịch kênh.")
        return
    parser = argparse.ArgumentParser(description="Dang Video 09:55 L&A Sport len Facebook, TikTok va YouTube")
    parser.add_argument("--date", default=datetime.date.today().strftime("%Y-%m-%d"), help="Ngay dang YYYY-MM-DD")
    parser.add_argument("--yt-privacy", default="PUBLIC", choices=["PUBLIC", "UNLISTED", "PRIVATE"], help="Che do hien thi YouTube")
    parser.add_argument("--force", action="store_true", help="Bo qua trang thai da dang trong ngay")
    parser.add_argument("--ai-label", action="store_true", help="Bat nhan AI tren Facebook khi media co chinh sua/tao bang AI")
    parser.add_argument("--dry-run", action="store_true", help="Chi kiem tra file va trang thai, khong dang")
    args = parser.parse_args()

    target_date = args.date.strip()
    video_path = LA_SPORT_DIR / f"{target_date}-0955-video.mp4"
    caption_path = LA_SPORT_DIR / f"{target_date}-0955-caption.txt"
    yt_video_path = LA_SPORT_DIR / f"{target_date}-0955-yt-video.mp4"
    yt_caption_path = LA_SPORT_DIR / f"{target_date}-0955-yt-caption.txt"
    if not yt_video_path.exists():
        yt_video_path = video_path
    if not yt_caption_path.exists():
        yt_caption_path = caption_path

    if not video_path.exists() or not caption_path.exists():
        missing = []
        if not video_path.exists():
            missing.append(str(video_path))
        if not caption_path.exists():
            missing.append(str(caption_path))
        print(json.dumps({"success": False, "date": target_date, "error": "Thieu file bat buoc", "missing": missing}, ensure_ascii=False, indent=2))
        sys.exit(1)

    caption_text = caption_path.read_text(encoding="utf-8").strip()
    if not caption_text:
        print(json.dumps({"success": False, "date": target_date, "error": "File caption rong", "caption_path": str(caption_path)}, ensure_ascii=False, indent=2))
        sys.exit(1)

    yt_caption_text = yt_caption_path.read_text(encoding="utf-8").strip() if yt_caption_path.exists() else caption_text
    if not yt_caption_text:
        yt_caption_text = caption_text

    state = _load_state()
    day_key = f"{target_date}_0955"
    day_state = state.get(day_key, {})
    yt_title = _extract_youtube_title(yt_caption_text, target_date)

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "date": target_date,
            "video": str(video_path),
            "yt_video": str(yt_video_path),
            "caption_chars": len(caption_text),
            "yt_caption_chars": len(yt_caption_text),
            "youtube_title": yt_title,
            "youtube_privacy": args.yt_privacy,
            "already_state": day_state,
        }, ensure_ascii=False, indent=2))
        sys.exit(0)

    if not _acquire_lock():
        print(json.dumps({"success": False, "date": target_date, "error": "Dang co mot tien trinh 09:55 khac chay"}, ensure_ascii=False, indent=2))
        sys.exit(1)

    try:
        summary: Dict[str, Any] = {"date": target_date, "video": str(video_path)}

        if day_state.get("fb_done") and not args.force:
            summary["facebook"] = {"success": True, "skipped": True, "reason": "Da dang trong ngay", "at": day_state.get("fb_at")}
        else:
            meta_path = LA_SPORT_DIR / f"{target_date}-0955-meta.json"
            use_ai_label = bool(args.ai_label)
            if not use_ai_label and meta_path.exists():
                try:
                    use_ai_label = bool(json.loads(meta_path.read_text(encoding="utf-8")).get("ai_label"))
                except Exception:
                    pass
            fb_res = _run_fb(video_path, caption_text, ai_label=use_ai_label)
            summary["facebook"] = fb_res
            if fb_res["success"]:
                day_state["fb_done"] = True
                day_state["fb_at"] = _now_iso()
                state[day_key] = day_state
                _save_state(state)

        if day_state.get("tiktok_done") and not args.force:
            summary["tiktok"] = {
                "success": True,
                "skipped": True,
                "reason": "Da dang trong ngay",
                "at": day_state.get("tiktok_at"),
                "video_url": day_state.get("tiktok_url", ""),
            }
        else:
            tt_res = _run_tiktok(video_path, caption_text)
            summary["tiktok"] = tt_res
            if tt_res["success"]:
                day_state["tiktok_done"] = True
                day_state["tiktok_at"] = _now_iso()
                day_state["tiktok_url"] = (tt_res.get("result") or {}).get("video_url", "")
                state[day_key] = day_state
                _save_state(state)

        if day_state.get("youtube_done") and not args.force:
            summary["youtube"] = {
                "success": True,
                "skipped": True,
                "reason": "Da dang trong ngay",
                "at": day_state.get("youtube_at"),
                "video_url": day_state.get("youtube_url"),
            }
        else:
            yt_res = _run_youtube(yt_video_path, yt_title, yt_caption_text, privacy=args.yt_privacy)
            summary["youtube"] = yt_res
            from publisher_receipts import is_processing_receipt
            if is_processing_receipt(yt_res.get('result')):
                summary['youtube']['pending'] = True
                day_state['youtube_pending'] = True
                day_state['youtube_url'] = yt_res['result']['video_url']
                state[day_key] = day_state
                _save_state(state)
            if yt_res["success"]:
                day_state['youtube_pending'] = False
                day_state["youtube_done"] = True
                day_state["youtube_at"] = _now_iso()
                day_state["youtube_url"] = (yt_res.get("result") or {}).get("video_url", "")
                state[day_key] = day_state
                _save_state(state)

        all_ok = bool(
            summary["facebook"].get("success")
            and summary["tiktok"].get("success")
            and summary["youtube"].get("success")
        )
        summary["success"] = all_ok
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        accepted = bool(summary['facebook'].get('success') and summary['tiktok'].get('success')
                        and (summary['youtube'].get('success') or summary['youtube'].get('pending')))
        sys.exit(0 if accepted else 1)
    finally:
        _release_lock()


if __name__ == "__main__":
    main()
