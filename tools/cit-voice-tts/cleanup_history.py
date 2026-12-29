#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto-Retention & Quota Cleanup cho CIT Voice Studio va VieNeu-TTS Headless.
Bao ve o he thong C: tren Windows Production Server (ADR-0002) khoi day dung luong
do thu muc %LOCALAPPDATA%\\CitVoiceStudio\\history\\ tich luy (~330 MB/gio WAV 48kHz).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


def get_default_history_dir() -> Path:
    """Xac dinh duong dan thu muc history mac dinh cua CIT Voice Studio theo OS."""
    system = platform.system().lower()
    if system == "windows":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "CitVoiceStudio" / "history"
        return Path.home() / "AppData" / "Local" / "CitVoiceStudio" / "history"
    elif system == "darwin":
        return Path.home() / "Library" / "Application Support" / "CIT Voice Studio" / "history"
    else:
        return Path.home() / "CitVoiceStudio" / "history"


def cleanup_cit_history(
    history_dir: Optional[Path] = None,
    max_age_hours: float = 24.0,
    max_total_mb: float = 2048.0,
    clean_temp: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Don dep thu muc history cua CIT Voice Studio va cac file tam VieNeu-TTS:
    1. Xoa cac file (.wav, .mp3, .srt, .json) cu hon max_age_hours.
    2. Neu tong dung luong van vuot max_total_mb, xoa tiep tu file cu nhat den khi dat nguong.
    3. Don cac file tam temp_clone_optimized_*.wav trong ~/.cache/vieneu/tmp va %TEMP%.
    """
    target_dir = Path(history_dir) if history_dir else get_default_history_dir()
    now = time.time()
    max_age_seconds = max(0.0, max_age_hours * 3600.0)
    max_total_bytes = int(max(0.0, max_total_mb) * 1024 * 1024)

    deleted_files: List[str] = []
    freed_bytes = 0
    errors: List[str] = []

    allowed_exts = {".wav", ".mp3", ".srt", ".vtt", ".json", ".tmp"}

    if target_dir.exists() and target_dir.is_dir():
        entries = []
        for item in target_dir.rglob("*"):
            if not item.is_file():
                continue
            if item.suffix.lower() not in allowed_exts:
                continue
            try:
                stat = item.stat()
                entries.append((item, stat.st_mtime, stat.st_size))
            except OSError as exc:
                errors.append(f"{item}: {exc}")

        # Buoc 1: Xoa theo tuoi file (max_age_hours)
        remaining_entries = []
        for item, mtime, size in entries:
            if max_age_hours >= 0 and (now - mtime) > max_age_seconds:
                if not dry_run:
                    try:
                        item.unlink(missing_ok=True)
                        deleted_files.append(str(item))
                        freed_bytes += size
                    except OSError as exc:
                        errors.append(f"{item}: {exc}")
                        remaining_entries.append((item, mtime, size))
                else:
                    deleted_files.append(str(item))
                    freed_bytes += size
            else:
                remaining_entries.append((item, mtime, size))

        # Buoc 2: Kiem tra han muc tong dung luong (max_total_mb), xoa file cu nhat truoc
        remaining_entries.sort(key=lambda x: x[1])
        total_remaining_bytes = sum(x[2] for x in remaining_entries)

        kept_entries = []
        for item, mtime, size in remaining_entries:
            if total_remaining_bytes > max_total_bytes:
                if not dry_run:
                    try:
                        item.unlink(missing_ok=True)
                        deleted_files.append(str(item))
                        freed_bytes += size
                        total_remaining_bytes -= size
                    except OSError as exc:
                        errors.append(f"{item}: {exc}")
                        kept_entries.append((item, mtime, size))
                else:
                    deleted_files.append(str(item))
                    freed_bytes += size
                    total_remaining_bytes -= size
            else:
                kept_entries.append((item, mtime, size))
    else:
        kept_entries = []
        total_remaining_bytes = 0

    # Buoc 3: Don file tam cua VieNeu-TTS trong ~/.cache/vieneu/tmp va tempdir
    if clean_temp:
        temp_dirs = [
            Path.home() / ".cache" / "vieneu" / "tmp",
            Path(tempfile.gettempdir()),
        ]
        for tdir in temp_dirs:
            if not tdir.exists() or not tdir.is_dir():
                continue
            for pattern in ("temp_clone_optimized_*.wav", "vieneu_tmp_*.wav", "cit_tts_tmp_*.wav"):
                for tmp_file in tdir.glob(pattern):
                    try:
                        stat = tmp_file.stat()
                        if (now - stat.st_mtime) > min(max_age_seconds, 3600.0):
                            if not dry_run:
                                tmp_file.unlink(missing_ok=True)
                            deleted_files.append(str(tmp_file))
                            freed_bytes += stat.st_size
                    except OSError as exc:
                        errors.append(f"{tmp_file}: {exc}")

    return {
        "history_dir": str(target_dir),
        "exists": target_dir.exists(),
        "dry_run": dry_run,
        "deleted_count": len(deleted_files),
        "freed_bytes": freed_bytes,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
        "remaining_count": len(kept_entries),
        "remaining_mb": round(total_remaining_bytes / (1024 * 1024), 2),
        "errors": errors,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Don dep thu muc history cua CIT Voice Studio va file tam VieNeu-TTS."
    )
    parser.add_argument(
        "--history-dir",
        type=str,
        default=None,
        help="Duong dan thu muc history (mac dinh: %%LOCALAPPDATA%%\\CitVoiceStudio\\history).",
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=24.0,
        help="Xoa cac file cu hon so gio nay (mac dinh: 24.0).",
    )
    parser.add_argument(
        "--max-mb",
        type=float,
        default=2048.0,
        help="Gioi han tong dung luong thu muc history tinh bang MB (mac dinh: 2048 MB).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chi thong ke cac file se xoa ma khong xoa that.",
    )
    args = parser.parse_args(argv)

    result = cleanup_cit_history(
        history_dir=Path(args.history_dir) if args.history_dir else None,
        max_age_hours=args.max_age_hours,
        max_total_mb=args.max_mb,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
