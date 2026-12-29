"""
Module: google_meet_recording_manager.py
Quản lý & Tự Động Định Vị Bản Ghi Cuộc Họp Google Meet (Call Recording):
1. Tìm kiếm file ghi hình tự động (.mp4) trong Google Drive (thư mục 'Meet Recordings' của tài khoản chủ phòng nhn.novamedia2025@gmail.com).
2. Tự động cấp quyền 'anyone can view' (share_anyone) cho file video trên Google Drive để các thành viên click xem trực tiếp.
3. Quản lý file ghi âm WebRTC chất lượng cao (.webm) được trợ lý AI Nova thu trực tiếp tại C:/Users/Admin/Desktop/Nova\\data\\meet_records\\.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("google_meet_recording_manager")
ROOT_DIR = Path(__file__).resolve().parent.parent
RECORDS_DIR = ROOT_DIR / "data" / "meet_records"


def _now_vn() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


def find_local_recording_audio(meet_code: str) -> Optional[Path]:
    """Tìm file ghi âm WebRTC cục bộ (.webm) mới nhất tương ứng với mã phòng meet_code."""
    if not RECORDS_DIR.exists():
        return None
    clean_code = (meet_code or "").strip().lower()
    matches = list(RECORDS_DIR.glob(f"{clean_code}_*.webm"))
    if not matches and "-" in clean_code:
        # Thử tìm theo mã phòng không dấu gạch ngang
        no_dash = clean_code.replace("-", "")
        matches = list(RECORDS_DIR.glob(f"*{no_dash}*.webm"))
    if not matches:
        return None
    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0]


def find_google_drive_recording(meet_code: str, search_hours: float = 48.0) -> Optional[Dict[str, Any]]:
    """
    Truy vấn Google Drive API của tài khoản chủ phòng nhn.novamedia2025@gmail.com
    để tìm file ghi hình Google Meet (.mp4).
    Tên file Google Meet thường đặt theo định dạng:
    'tbb-ywzx-fwg (2026-11-09 09:35 GMT+7)' hoặc chứa mã phòng meet_code.
    """
    try:
        from server.google_sheets_manager import get_valid_access_token
    except Exception:
        try:
            from google_sheets_manager import get_valid_access_token
        except Exception:
            return None

    token = get_valid_access_token()
    if not token:
        return None

    clean_code = (meet_code or "").strip().lower()
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Tìm trực tiếp file video có tên chứa meet_code
    q_candidates = [
        f"name contains '{clean_code}' and mimeType = 'video/mp4' and trashed = false",
        f"name contains '{clean_code}' and trashed = false",
    ]

    for q in q_candidates:
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get(
                    "https://www.googleapis.com/drive/v3/files",
                    headers=headers,
                    params={
                        "q": q,
                        "fields": "files(id, name, mimeType, webViewLink, createdTime, size, parents)",
                        "pageSize": 5,
                        "orderBy": "createdTime desc",
                    },
                )
                if r.status_code == 200:
                    files = r.json().get("files") or []
                    for f in files:
                        fid = f.get("id")
                        fname = f.get("name") or ""
                        # Mở quyền share cho bất kỳ ai có link (anyone reader)
                        _ensure_drive_file_public_read(fid, token)
                        view_link = f.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view?usp=sharing"
                        return {
                            "found": True,
                            "file_id": fid,
                            "name": fname,
                            "drive_view_link": view_link,
                            "created_time": f.get("createdTime"),
                            "size": f.get("size"),
                        }
        except Exception as e:
            logger.warning("[RecordManager] Error searching Drive for meet_code %s: %s", clean_code, e)

    # 2. Tìm trong thư mục 'Meet Recordings' nếu có file video mới nhất được tạo gần đây
    try:
        with httpx.Client(timeout=15.0) as client:
            folder_q = "name = 'Meet Recordings' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
            rf = client.get(
                "https://www.googleapis.com/drive/v3/files",
                headers=headers,
                params={"q": folder_q, "fields": "files(id, name)", "pageSize": 1},
            )
            folder_id = None
            if rf.status_code == 200 and rf.json().get("files"):
                folder_id = rf.json()["files"][0].get("id")

            if folder_id:
                # Quét file trong thư mục Meet Recordings
                child_q = f"'{folder_id}' in parents and trashed = false"
                rc = client.get(
                    "https://www.googleapis.com/drive/v3/files",
                    headers=headers,
                    params={
                        "q": child_q,
                        "fields": "files(id, name, mimeType, webViewLink, createdTime, size)",
                        "pageSize": 5,
                        "orderBy": "createdTime desc",
                    },
                )
                if rc.status_code == 200:
                    c_files = rc.json().get("files") or []
                    for cf in c_files:
                        fname = cf.get("name") or ""
                        if clean_code in fname.lower():
                            fid = cf.get("id")
                            _ensure_drive_file_public_read(fid, token)
                            view_link = cf.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view?usp=sharing"
                            return {
                                "found": True,
                                "file_id": fid,
                                "name": fname,
                                "drive_view_link": view_link,
                                "created_time": cf.get("createdTime"),
                                "size": cf.get("size"),
                                "folder_id": folder_id,
                            }
    except Exception as e:
        logger.warning("[RecordManager] Error searching Meet Recordings folder: %s", e)

    return None


def _ensure_drive_file_public_read(file_id: str, access_token: str) -> bool:
    """Cấp quyền 'anyone can view' để ai có link cũng xem được file video mà không bị chặn phân quyền."""
    if not file_id or not access_token:
        return False
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.post(
                f"https://www.googleapis.com/drive/v3/files/{file_id}/permissions",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={"role": "reader", "type": "anyone"},
            )
            return r.status_code in (200, 201)
    except Exception:
        return False


def get_recording_metadata(meet_code: str, audio_file_hint: Optional[str] = None) -> Dict[str, Any]:
    """Tổng hợp metadata bản ghi âm và video của cuộc họp."""
    res: Dict[str, Any] = {
        "meet_code": meet_code,
        "has_recording": False,
        "drive_recording": None,
        "local_audio_path": "",
    }

    # 1. Tìm file ghi âm WebRTC cục bộ
    if audio_file_hint and Path(audio_file_hint).exists():
        res["local_audio_path"] = str(Path(audio_file_hint).resolve())
        res["has_recording"] = True
    else:
        local_p = find_local_recording_audio(meet_code)
        if local_p and local_p.exists():
            res["local_audio_path"] = str(local_p.resolve())
            res["has_recording"] = True

    # 2. Tìm bản ghi Google Drive
    drive_rec = find_google_drive_recording(meet_code)
    if drive_rec:
        res["drive_recording"] = drive_rec
        res["has_recording"] = True

    return res
