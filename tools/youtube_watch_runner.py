#!/usr/bin/env python3
"""
Trực và thống kê tuần tự 3 kênh YouTube (L&A Sport, Nhịp Công Nghệ 60s & Khoảnh Khắc Sinh Tồn 24h) theo cơ chế script (0 dính lỗi root agent idle).
"""
from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent.parent
VENV_PY = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
YT_TOOL = ROOT_DIR / "tools" / "youtube_publisher_pw.py"
AGY_BIN = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\Admin\AppData\Local")) / "agy" / "bin" / "agy.EXE"
AGY_MODEL = "Gemini 4 Carbon (Low)"

TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")
JAVIS_PORT = os.environ.get("JAVIS_PORT", "7788")

CHANNELS: List[Tuple[str, str, str]] = [
    ("main", "L&A Sport", "bóng đá & bán đồ bóng đá (Hotline/Zalo 0389586668)"),
    ("nhipcongnghe60s", "Nhịp Công Nghệ 60s", "tin nhanh Công nghệ - AI"),
    ("sinhton24h", "Camera Sự Thật 24h", "khoảnh khắc sinh tồn & camera ghi lại"),
    ("giaimaxephang60s", "Giải Mã & Xếp Hạng 60s", "sự thật lạ, giải mã & xếp hạng 60s"),
]

SENSITIVE_KEYWORDS = [
    "lừa đảo", "lua dao", "scam", "giả mạo", "hang gia", "hàng giả", "rách",
    "bóc phốt", "boc phot", "hoàn tiền", "hoan tien", "khiếu nại", "khieu nai",
    "tẩy chay", "tay chay", "cảnh sát", "công an", "bản quyền", "ban quyen", "copyright",
]


def _now_str() -> str:
    return datetime.datetime.now().strftime("%H:%M %d/%m/%Y")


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


def _run_yt(args: List[str], timeout: int = 180) -> Tuple[int, str, Optional[Dict[str, Any]]]:
    py_exe = str(VENV_PY) if VENV_PY.exists() else sys.executable
    cmd = [py_exe, "-X", "utf8", str(YT_TOOL), *args]
    proc = subprocess.run(
        cmd,
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return proc.returncode, out.strip(), _extract_last_json(out)


def _is_sensitive(comment_text: str) -> bool:
    low = (comment_text or "").lower()
    return any(kw in low for kw in SENSITIVE_KEYWORDS)


def _generate_reply(account_id: str, channel_name: str, topic_desc: str, author: str, comment_text: str) -> str:
    if account_id == "main":
        fallback = (
            "Cảm ơn bạn đã xem video trên L&A Sport ạ! Nếu cần tư vấn mẫu áo bóng đá hoặc đặt đội, "
            "bạn nhắn Hotline/Zalo 0389586668 giúp shop nha!"
        )
    elif account_id == "sinhton24h":
        fallback = (
            "Cảm ơn bạn đã theo dõi Khoảnh Khắc Sinh Tồn 24h nhé! "
            "Đăng ký kênh để xem thêm những tình huống sinh tồn và camera ghi lại kịch tính mỗi ngày ạ."
        )
    else:
        fallback = (
            "Cảm ơn bạn đã theo dõi Nhịp Công Nghệ 60s nhé! "
            "Đăng ký kênh để cập nhật thêm nhiều mẹo AI và tin công nghệ hay mỗi ngày ạ."
        )

    if not AGY_BIN.exists():
        return fallback

    extra_rule = (
        "Nếu người xem hỏi mua áo bóng đá, giá, size hoặc đặt đội thì mời nhắn Hotline/Zalo 0389586668 (lẻ 199k, đội từ 10 bộ 185k, free in)."
        if account_id == "main"
        else (
            "Trả lời ngắn gọn, thân thiện đúng chủ đề tình huống sinh tồn và camera ghi lại."
            if account_id == "sinhton24h"
            else "Trả lời ngắn gọn, thân thiện đúng chủ đề công nghệ/AI."
        )
    )
    prompt = (
        f"Bạn là quản trị viên kênh YouTube {channel_name} ({topic_desc}).\n"
        f"Hãy viết 1 câu trả lời bình luận ngắn gọn (1-2 câu), tự nhiên, thân thiện, tiếng Việt, không dùng dấu gạch ngang dài.\n"
        f"{extra_rule}\n"
        f"- Người bình luận: {author}\n"
        f"- Nội dung: {comment_text[:400]}\n"
        "Chỉ xuất nội dung câu trả lời, không ngoặc kép:"
    )
    try:
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.run(
            [str(AGY_BIN), "-p", prompt, "--output-format", "text", "--model", AGY_MODEL, "--disable-slash-commands"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            creationflags=creationflags,
        )
        ans = (proc.stdout or "").strip()
        if proc.returncode == 0 and len(ans) >= 8 and "error:" not in ans.lower()[:30]:
            if ans.startswith('"') and ans.endswith('"'):
                ans = ans[1:-1].strip()
            return ans.replace("\u2014", "-")
    except Exception as exc:
        print(f"[WARN] AGY reply error ({account_id}): {exc}")
    return fallback


def _parse_views_from_summary(summary: str) -> int:
    # Summary dang: "0:36 | Title | Desc | — | Public | Dec 4, 2026 | Published | 240 | 0"
    parts = [p.strip() for p in (summary or "").split("|")]
    if len(parts) >= 2:
        raw_views = parts[-2].replace(",", "").replace(".", "").strip()
        if raw_views.isdigit():
            return int(raw_views)
    m = re.search(r"\|\s*(\d[\d,\.]*)\s*\|\s*\d+\s*$", summary or "")
    if m:
        digits = re.sub(r"[^\d]", "", m.group(1))
        if digits.isdigit():
            return int(digits)
    return 0


def watch_channel(account_id: str, channel_name: str, topic_desc: str) -> str:
    lines: List[str] = [f"📺 **{channel_name}**"]

    # 1. Quét và trả lời bình luận
    rc_c, out_c, data_c = _run_yt(["comments", "--account", account_id], timeout=180)
    if rc_c == 0 and data_c and data_c.get("success"):
        comments = data_c.get("comments") or []
        replied_n = 0
        flagged: List[str] = []
        # Duyệt từ index cao xuống thấp để tránh dịch vị trí thread sau khi reply
        for c in sorted(comments, key=lambda x: int(x.get("index", 0)), reverse=True):
            idx = int(c.get("index", 0))
            author = str(c.get("author") or "Khán giả").strip()
            txt = str(c.get("text") or "").strip()
            if not txt:
                continue
            if _is_sensitive(txt):
                flagged.append(f"  + {author}: {txt[:120]}")
                continue
            reply_txt = _generate_reply(account_id, channel_name, topic_desc, author, txt)
            rc_r, _, data_r = _run_yt(
                ["reply", "--account", account_id, "--index", str(idx), "--text", reply_txt],
                timeout=120,
            )
            if rc_r == 0 and data_r and data_r.get("success"):
                replied_n += 1
        lines.append(f"- Bình luận mới: **{len(comments)}** | Đã thả tim & trả lời: **{replied_n}**")
        if flagged:
            lines.append("- Cần anh Linh xem (nhạy cảm/khiếu nại):\n" + "\n".join(flagged))
    else:
        err_c = (data_c or {}).get("error") or out_c[-160:]
        lines.append(f"- Quét bình luận lỗi: {err_c}")

    # 2. Thống kê video Public
    rc_l, out_l, data_l = _run_yt(["list", "--account", account_id], timeout=180)
    if rc_l == 0 and data_l and data_l.get("success"):
        videos = data_l.get("videos") or []
        pub_videos = [v for v in videos if str(v.get("visibility", "")).lower() == "public"]
        total_views = sum(_parse_views_from_summary(str(v.get("summary", ""))) for v in pub_videos)
        lines.append(f"- Video công khai: **{len(pub_videos)}** | Tổng lượt xem: **{total_views:,}**")
    else:
        err_l = (data_l or {}).get("error") or out_l[-160:]
        lines.append(f"- Kiểm tra danh sách video lỗi: {err_l}")

    return "\n".join(lines)


def main() -> int:
    sections = [f"📊 **Báo cáo trực YouTube ({_now_str()})**"]
    for acc, name, desc in CHANNELS:
        try:
            sections.append(watch_channel(acc, name, desc))
        except Exception as exc:
            sections.append(f"📺 **{name}**\n- Lỗi khi trực: {exc}")

    report = "\n\n".join(sections)
    print(report)
    send_telegram(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
