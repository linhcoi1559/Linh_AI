"""
Module: google_meet_minutes.py
Hệ thống Tự Động Ghi Biên Bản Cuộc Họp Google Meet & Xuất Báo Cáo Google Docs + Word (.docx)
Dành cho Nova (Nova, Mỹ Linh, Tracky).

Quy trình tự động khép kín:
1. Trong cuộc họp: Chrome Extension (`chrome_meet_auto_admit_ext`) tự động bật Phụ đề trực tiếp (Live Captions Tiếng Việt),
   thu thập lời nói theo thời gian thực (`[HH:MM:SS] Người nói: Nội dung`), tin nhắn Chat trong phòng và danh sách người tham gia.
2. Khi cuộc họp kết thúc (hoặc khi được yêu cầu xuất biên bản):
   - Tổng hợp nội dung cuộc họp theo chuẩn 5 phần của Nova (Thông tin chung, Tóm tắt nội dung chính, Quyết định đã chốt,
     Bảng phân công Action Items, Phụ lục toàn văn bản ghi lời nói & chat).
   - Tự động khởi tạo 01 file **Google Docs Online** (`https://docs.google.com/document/d/.../edit?usp=sharing`) mở sẵn quyền chỉnh sửa.
   - Tự động xuất kèm 01 file **Word (`.docx`)** lưu tại `C:/Users/Admin/Desktop/Nova\\data\\meet_minutes\\`.
   - Tự động gửi Báo cáo + Link Google Docs + File `.docx` về Telegram cho anh Vincent (`1864243614`) hoặc nhóm dự án tương ứng.
"""

from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import html
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
MINUTES_DIR = ROOT_DIR / "data" / "meet_minutes"
REGISTRY_FILE = ROOT_DIR / "system" / "memory" / "meet_rooms_registry.json"
PROCESSED_FILE = ROOT_DIR / "system" / "memory" / "meet_minutes_processed.json"

try:
    from server.google_meet_recording_manager import get_recording_metadata
except Exception:
    try:
        from google_meet_recording_manager import get_recording_metadata
    except Exception:
        def get_recording_metadata(meet_code: str, audio_file_hint: Optional[str] = None) -> Dict[str, Any]:
            return {"meet_code": meet_code, "has_recording": False, "drive_recording": None, "local_audio_path": ""}


def _now_vn() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


def _extract_meet_code(url_or_code: str) -> str:
    s = (url_or_code or "").strip()
    m = re.search(r"([a-z]{3}-[a-z]{4}-[a-z]{3})", s.lower())
    if m:
        return m.group(1)
    s_clean = s.rstrip("/").split("/")[-1].split("?")[0].strip()
    return s_clean or "hop-nova"


def _load_registry_meta(meet_code: str) -> Dict[str, Any]:
    if not REGISTRY_FILE.exists():
        return {}
    try:
        data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        return data.get(meet_code) or {}
    except Exception:
        return {}


def _ai_summarize_transcript(
    title: str,
    participants: List[str],
    transcript_lines: List[str],
    raw_notes: str = "",
) -> Optional[Dict[str, Any]]:
    """Dùng Grok Fast để tóm tắt biên bản cuộc họp nếu có bản chép lời thực tế."""
    if not transcript_lines and not raw_notes.strip():
        return None
    try:
        from server.grok_engine import get_xai_api_key, XAI_BASE_URL, DEFAULT_FAST_MODEL
    except Exception:
        try:
            from grok_engine import get_xai_api_key, XAI_BASE_URL, DEFAULT_FAST_MODEL
        except Exception:
            return None

    api_key = get_xai_api_key()
    if not api_key:
        return None

    joined_transcript = "\n".join(transcript_lines[-250:])
    prompt = (
        f"Bạn là Thư ký cuộc họp cấp cao của tổ chức Nova.\n"
        f"Hãy phân tích dữ liệu cuộc họp Google Meet dưới đây và trích xuất thành JSON chuẩn.\n"
        f"- Chủ đề cuộc họp: {title}\n"
        f"- Thành viên tham dự: {', '.join(participants) if participants else 'Đội ngũ Nova'}\n"
        f"- Ghi chú bổ sung: {raw_notes}\n"
        f"- Bản chép lời & tin nhắn trong phòng họp:\n{joined_transcript}\n\n"
        f"Trả về ĐÚNG 1 JSON object (không bọc markdown) với cấu trúc:\n"
        f'{{\n'
        f'  "executive_summary": ["Ý chính 1", "Ý chính 2", "Ý chính 3"],\n'
        f'  "decisions": ["Quyết định 1", "Quyết định 2"],\n'
        f'  "action_items": [\n'
        f'    {{"task": "Đầu việc cụ thể", "owner": "Người phụ trách", "deadline": "Thời hạn", "note": "Ghi chú"}}\n'
        f'  ]\n'
        f'}}'
    )
    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                f"{XAI_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": DEFAULT_FAST_MODEL,
                    "messages": [
                        {"role": "system", "content": "Chỉ trả về JSON hợp lệ bằng tiếng Việt chuẩn mực, không dùng ký tự em-dash."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                },
            )
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"].strip()
                content = re.sub(r"^```(?:json)?\s*", "", content)
                content = re.sub(r"\s*```$", "", content)
                return json.loads(content)
    except Exception:
        pass
    return None


def _build_html_minutes(
    title: str,
    meet_url: str,
    meet_code: str,
    start_str: str,
    end_str: str,
    participants: List[str],
    summary_points: List[str],
    decisions: List[str],
    action_items: List[Dict[str, str]],
    transcript_lines: List[str],
    end_reason: str = "",
    recording_info: Optional[Dict[str, Any]] = None,
) -> str:
    esc = html.escape
    part_html = "".join(f"<li>{esc(p)}</li>" for p in participants) if participants else "<li>Ban lãnh đạo & Đội ngũ dự án Nova</li>"
    sum_html = "".join(f"<li style='margin-bottom:6px;'>{esc(s)}</li>" for s in summary_points)
    dec_html = "".join(f"<li style='margin-bottom:6px;'>{esc(d)}</li>" for d in decisions)

    rows_html = ""
    for idx, item in enumerate(action_items, 1):
        rows_html += (
            f"<tr>"
            f"<td style='border:1px solid #cbd5e1;padding:8px;text-align:center;'>{idx}</td>"
            f"<td style='border:1px solid #cbd5e1;padding:8px;'><b>{esc(str(item.get('task') or ''))}</b></td>"
            f"<td style='border:1px solid #cbd5e1;padding:8px;'>{esc(str(item.get('owner') or 'Đội dự án Nova'))}</td>"
            f"<td style='border:1px solid #cbd5e1;padding:8px;text-align:center;'>{esc(str(item.get('deadline') or 'Trong ngày'))}</td>"
            f"<td style='border:1px solid #cbd5e1;padding:8px;'>{esc(str(item.get('note') or 'Hoàn thành và báo cáo tiến độ'))}</td>"
            f"</tr>"
        )

    if transcript_lines:
        trans_html = "".join(
            f"<p style='margin:4px 0;font-family:Consolas,monospace;font-size:10.5pt;color:#334155;'>{esc(line)}</p>"
            for line in transcript_lines
        )
    else:
        trans_html = (
            "<p style='color:#475569;font-style:italic;'>"
            "Cuộc họp kết thúc mà chưa phát sinh đoạn hội thoại phụ đề trực tiếp hoặc các thành viên trao đổi nhanh qua tài liệu."
            "</p>"
        )

    rec_sec_html = ""
    if recording_info and recording_info.get("has_recording"):
        d_rec = recording_info.get("drive_recording") or {}
        loc_a = recording_info.get("local_audio_path") or ""
        items = []
        if d_rec.get("found"):
            d_link = esc(str(d_rec.get("drive_view_link") or ""))
            d_name = esc(str(d_rec.get("name") or "Video Ghi Hình Cuộc Họp Google Drive"))
            items.append(
                f"<p style='margin:4px 0;'>🎥 <b>Video Ghi hình Google Drive (Chất lượng gốc):</b> "
                f"<a href='{d_link}' target='_blank' style='color:#1d4ed8;font-weight:bold;'>{d_name} (Mở xem trực tiếp)</a></p>"
            )
        if loc_a:
            items.append(
                f"<p style='margin:4px 0;'>🎙️ <b>File ghi âm WebRTC 2 chiều (Máy chủ):</b> "
                f"<code>{esc(loc_a)}</code></p>"
            )
        if items:
            rec_sec_html = f"""
  <h2 style="color:#1e3a8a;margin-top:18px;">VI. BẢN GHI HÌNH &amp; GHI ÂM CUỘC HỌP (CALL RECORDING)</h2>
  <div style="background:#f0fdf4;border:1px solid #bbf7d0;padding:12px;border-radius:6px;margin-bottom:14px;">
    {"".join(items)}
  </div>"""

    return f"""<html>
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
</head>
<body style="font-family:Arial,sans-serif;color:#0f172a;line-height:1.55;">
  <h1 style="color:#1e3a8a;border-bottom:2px solid #1e3a8a;padding-bottom:8px;margin-bottom:4px;">
    BIÊN BẢN CUỘC HỌP (MEETING MINUTES) - NOVA MEDIA
  </h1>
  <p style="color:#475569;margin-top:2px;font-size:10.5pt;">
    Tài liệu được ghi nhận và tổng hợp tự động bởi Hệ thống Trợ lý AI Doanh nghiệp Nova (Nova Auto-Minutes).
  </p>

  <h2 style="color:#1e3a8a;margin-top:18px;">I. THÔNG TIN CHUNG CUỘC HỌP</h2>
  <table style="border-collapse:collapse;width:100%;margin-bottom:14px;">
    <tr>
      <td style="border:1px solid #cbd5e1;padding:8px;background:#f8fafc;width:28%;"><b>Chủ đề cuộc họp</b></td>
      <td style="border:1px solid #cbd5e1;padding:8px;"><b>{esc(title)}</b></td>
    </tr>
    <tr>
      <td style="border:1px solid #cbd5e1;padding:8px;background:#f8fafc;"><b>Phòng họp Google Meet</b></td>
      <td style="border:1px solid #cbd5e1;padding:8px;"><a href="{esc(meet_url)}">{esc(meet_url)}</a> (Mã phòng: <b>{esc(meet_code)}</b>)</td>
    </tr>
    <tr>
      <td style="border:1px solid #cbd5e1;padding:8px;background:#f8fafc;"><b>Thời gian diễn ra</b></td>
      <td style="border:1px solid #cbd5e1;padding:8px;">Bắt đầu: {esc(start_str)} | Kết thúc: {esc(end_str)}</td>
    </tr>
    <tr>
      <td style="border:1px solid #cbd5e1;padding:8px;background:#f8fafc;"><b>Chủ trì / Giữ phòng tự động</b></td>
      <td style="border:1px solid #cbd5e1;padding:8px;">Nova Auto-Host (nhn.novamedia2025@gmail.com)</td>
    </tr>
  </table>

  <h2 style="color:#1e3a8a;margin-top:18px;">II. TÓM TẮT NỘI DUNG TRỌNG TÂM</h2>
  <ul>
    {sum_html}
  </ul>

  <h2 style="color:#1e3a8a;margin-top:18px;">III. CÁC QUYẾT ĐỊNH &amp; THỐNG NHẤT TRONG CUỘC HỌP</h2>
  <ul>
    {dec_html}
  </ul>

  <h2 style="color:#1e3a8a;margin-top:18px;">IV. BẢNG PHÂN CÔNG HÀNH ĐỘNG (ACTION ITEMS)</h2>
  <table style="border-collapse:collapse;width:100%;margin-bottom:16px;">
    <thead>
      <tr style="background:#1e3a8a;color:#ffffff;">
        <th style="border:1px solid #1e3a8a;padding:8px;width:7%;">STT</th>
        <th style="border:1px solid #1e3a8a;padding:8px;width:41%;">Hạng Mục Công Việc (Action Item)</th>
        <th style="border:1px solid #1e3a8a;padding:8px;width:20%;">Người Phụ Trách</th>
        <th style="border:1px solid #1e3a8a;padding:8px;width:14%;">Thời Hạn</th>
        <th style="border:1px solid #1e3a8a;padding:8px;width:18%;">Ghi Chú / Đầu Ra</th>
      </tr>
    </thead>
    <tbody>
      {rows_html}
    </tbody>
  </table>

  {rec_sec_html}

  <h2 style="color:#1e3a8a;margin-top:18px;">V. PHỤ LỤC: TOÀN VĂN BẢN GHI LỜI NÓI &amp; TIN NHẮN PHÒNG HỌP</h2>
  <div style="background:#f8fafc;border:1px solid #e2e8f0;padding:12px;border-radius:6px;">
    {trans_html}
  </div>
</body>
</html>"""


def _clean_xml_str(text: Any) -> str:
    if text is None:
        return ""
    return re.sub(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]", "", str(text))


def _build_docx_minutes(
    docx_path: Path,
    title: str,
    meet_url: str,
    meet_code: str,
    start_str: str,
    end_str: str,
    participants: List[str],
    summary_points: List[str],
    decisions: List[str],
    action_items: List[Dict[str, str]],
    transcript_lines: List[str],
    recording_info: Optional[Dict[str, Any]] = None,
) -> Optional[Path]:
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
    except Exception:
        return None

    try:
        doc = Document()
        h = doc.add_heading("BIÊN BẢN CUỘC HỌP (MEETING MINUTES) - NOVA MEDIA", level=0)
        for run in h.runs:
            run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

        p_sub = doc.add_paragraph("Tài liệu được ghi nhận và tổng hợp tự động bởi Hệ thống Trợ lý AI Doanh nghiệp Nova.")
        p_sub.runs[0].italic = True

        doc.add_heading("I. THÔNG TIN CHUNG CUỘC HỌP", level=1)
        info_items = [
            ("Chủ đề cuộc họp", _clean_xml_str(title)),
            ("Link Google Meet", _clean_xml_str(f"{meet_url} (Mã phòng: {meet_code})")),
            ("Thời gian diễn ra", _clean_xml_str(f"Bắt đầu: {start_str} | Kết thúc: {end_str}")),
        ]
        for k, v in info_items:
            p = doc.add_paragraph(style="List Bullet")
            r_k = p.add_run(f"{k}: ")
            r_k.bold = True
            p.add_run(str(v))

        doc.add_heading("II. TÓM TẮT NỘI DUNG TRỌNG TÂM", level=1)
        for s in summary_points:
            doc.add_paragraph(_clean_xml_str(s), style="List Bullet")

        doc.add_heading("III. CÁC QUYẾT ĐỊNH & THỐNG NHẤT TRONG CUỘC HỌP", level=1)
        for d in decisions:
            doc.add_paragraph(_clean_xml_str(d), style="List Bullet")

        doc.add_heading("IV. BẢNG PHÂN CÔNG HÀNH ĐỘNG (ACTION ITEMS)", level=1)
        table = doc.add_table(rows=1, cols=5)
        table.style = "Table Grid"
        hdr_cells = table.rows[0].cells
        headers = ["STT", "Hạng Mục Công Việc", "Người Phụ Trách", "Thời Hạn", "Ghi Chú"]
        for i, h_text in enumerate(headers):
            hdr_cells[i].text = h_text
            for run in hdr_cells[i].paragraphs[0].runs:
                run.bold = True

        for idx, item in enumerate(action_items, 1):
            row_cells = table.add_row().cells
            row_cells[0].text = str(idx)
            row_cells[1].text = _clean_xml_str(item.get("task") or "")
            row_cells[2].text = _clean_xml_str(item.get("owner") or "Đội dự án Nova")
            row_cells[3].text = _clean_xml_str(item.get("deadline") or "Trong ngày")
            row_cells[4].text = _clean_xml_str(item.get("note") or "")

        if recording_info and recording_info.get("has_recording"):
            doc.add_heading("VI. BẢN GHI HÌNH & GHI ÂM CUỘC HỌP (CALL RECORDING)", level=1)
            d_rec = recording_info.get("drive_recording") or {}
            loc_a = recording_info.get("local_audio_path") or ""
            if d_rec.get("found"):
                p_r = doc.add_paragraph(style="List Bullet")
                p_r.add_run("Video Ghi hình Google Drive (Chất lượng gốc): ").bold = True
                p_r.add_run(f"{d_rec.get('name')} - Link xem trực tiếp: {d_rec.get('drive_view_link')}")
            if loc_a:
                p_a = doc.add_paragraph(style="List Bullet")
                p_a.add_run("File Ghi âm WebRTC Cục bộ (Máy chủ): ").bold = True
                p_a.add_run(str(loc_a))

        doc.add_heading("V. PHỤ LỤC: TOÀN VĂN BẢN GHI LỜI NÓI & TIN NHẮN PHÒNG HỌP", level=1)
        if transcript_lines:
            for line in transcript_lines:
                p = doc.add_paragraph(_clean_xml_str(line))
                for r in p.runs:
                    r.font.size = Pt(9.5)
        else:
            doc.add_paragraph("Cuộc họp kết thúc mà chưa phát sinh đoạn hội thoại phụ đề trực tiếp hoặc các thành viên trao đổi nhanh qua tài liệu.")

        docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(docx_path))
        return docx_path
    except Exception:
        return None


def _get_telegram_bot_token() -> str:
    env_tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if env_tok:
        return env_tok
    try:
        from dotenv import dotenv_values
        env = dotenv_values(ROOT_DIR / ".env")
        for k in ("TELEGRAM_BOT_TOKEN", "NOVA_TELEGRAM_BOT_TOKEN", "JAVIS_TELEGRAM_TOKEN"):
            if env.get(k):
                return str(env[k]).strip()
    except Exception:
        pass
    try:
        settings_path = ROOT_DIR / "server" / "settings.json"
        if settings_path.exists():
            st = json.loads(settings_path.read_text(encoding="utf-8"))
            ch = st.get("channels") or {}
            tg = ch.get("telegram") or {}
            if isinstance(tg, dict):
                if tg.get("bot_token"):
                    return str(tg["bot_token"]).strip()
                if tg.get("token"):
                    return str(tg["token"]).strip()
                accs = tg.get("accounts") or tg.get("connections") or []
                if isinstance(accs, list):
                    for a in accs:
                        if isinstance(a, dict) and (a.get("bot_token") or a.get("token")):
                            return str(a.get("bot_token") or a.get("token")).strip()
    except Exception:
        pass
    try:
        fb_cfg = ROOT_DIR / "server" / "fb_group_curator_config.json"
        if fb_cfg.exists():
            data = json.loads(fb_cfg.read_text(encoding="utf-8"))
            if data.get("telegram_bot_token"):
                return str(data["telegram_bot_token"]).strip()
    except Exception:
        pass
    return ""


def _send_telegram_minutes_notification(
    chat_id: str,
    title: str,
    meet_url: str,
    doc_url: str,
    docx_path: Optional[Path],
    participants: List[str],
    summary_points: List[str],
    decisions: List[str],
    action_items: List[Dict[str, str]],
    recording_link: str = "",
) -> Dict[str, Any]:
    target_chat = str(chat_id or OWNER_TELEGRAM_ID).strip()
    part_str = ", ".join(participants[:10]) if participants else "Ban lãnh đạo & Đội ngũ Nova"
    sum_preview = "\n".join(f"• {s}" for s in summary_points[:4])
    act_preview = "\n".join(
        f"• {a.get('task')} (Phụ trách: {a.get('owner', 'Nova')} | Hạn: {a.get('deadline', 'Trong ngày')})"
        for a in action_items[:4]
    )

    caption = (
        f"📋 BÁO CÁO BIÊN BẢN CUỘC HỌP GOOGLE MEET (TỰ ĐỘNG)\n\n"
        f"🔹 Chủ đề: {title}\n"
        f"🔹 Phòng họp: {meet_url}\n\n"
        f"📌 Tóm tắt nội dung chính:\n{sum_preview}\n\n"
        f"✅ Đầu việc cần triển khai (Action Items):\n{act_preview}\n\n"
        f"📄 Link Google Docs Biên bản cuộc họp (mở quyền chỉnh sửa trực tuyến):\n{doc_url}"
    )
    if recording_link:
        caption += f"\n\n🎬 Link Video Ghi hình Cuộc họp (Google Drive):\n{recording_link}"

    tg_token = _get_telegram_bot_token()
    if tg_token:
        try:
            with httpx.Client(timeout=25.0) as client:
                if docx_path and docx_path.exists():
                    with open(docx_path, "rb") as f:
                        r = client.post(
                            f"https://api.telegram.org/bot{tg_token}/sendDocument",
                            data={"chat_id": target_chat, "caption": caption[:1000]},
                            files={"document": (docx_path.name, f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
                        )
                    if r.status_code == 200:
                        return {"ok": True, "method": "telegram_bot_api_document"}
                r2 = client.post(
                    f"https://api.telegram.org/bot{tg_token}/sendMessage",
                    json={"chat_id": target_chat, "text": caption},
                )
                if r2.status_code == 200:
                    return {"ok": True, "method": "telegram_bot_api_message"}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "missing_telegram_token"}


# Cấu hình mặc định cho Nhóm Zalo nội bộ: [NOVA] Nhóm TT Công Ty
# Ưu tiên Mỹ Linh (420e5f8958cc -> 8318978334848545136) vì Mỹ Linh giữ quyền Phó nhóm (gửi được vào nhóm khóa chat),
# dự phòng Tracky Nguyen (e16bf69441fa -> 2025641658424827529).
ZALO_COMPANY_GROUP_TARGETS = [
    ("420e5f8958cc", "8318978334848545136", "Mỹ Linh", "zalo-my-linh__zalo_send_file"),
    ("e16bf69441fa", "2025641658424827529", "Tracky Nguyen", "zalo-tracky-nguyen__zalo_send_file"),
]


def _resolve_zalo_company_group_targets() -> List[tuple]:
    """Lấy danh sách (connection_id, thread_id, label, mcp_file_tool) của nhóm '[NOVA] Nhóm TT Công Ty' (ưu tiên Mỹ Linh làm Phó nhóm)."""
    targets = list(ZALO_COMPANY_GROUP_TARGETS)
    db_path = ROOT_DIR / "server" / "customer_conversations.sqlite3"
    if db_path.exists():
        try:
            import sqlite3
            conn = sqlite3.connect(str(db_path))
            cur = conn.cursor()
            rows = cur.execute(
                "SELECT channel_account_id, external_chat_id, title FROM conversations "
                "WHERE chat_type='group' AND (title LIKE '%Nhóm TT Công Ty%' OR title LIKE '%Nhom TT Cong Ty%') "
                "ORDER BY updated_at DESC"
            ).fetchall()
            conn.close()
            for ch_acc, ext_id, _title in rows:
                cid = str(ch_acc or "").replace("zalo_personal:", "").strip()
                gid = str(ext_id or "").strip()
                if cid and gid and not any(t[0] == cid and t[1] == gid for t in targets):
                    lbl = "Mỹ Linh" if cid == "420e5f8958cc" else ("Tracky Nguyen" if cid == "e16bf69441fa" else cid)
                    ftool = "zalo-my-linh__zalo_send_file" if cid == "420e5f8958cc" else "zalo-tracky-nguyen__zalo_send_file"
                    targets.append((cid, gid, lbl, ftool))
        except Exception:
            pass
    return targets


def _send_zalo_company_group_minutes_notification(
    title: str,
    meet_url: str,
    start_str: str,
    end_str: str,
    doc_url: str,
    docx_path: Optional[Path],
    participants: List[str],
    summary_points: List[str],
    decisions: List[str],
    action_items: List[Dict[str, str]],
    recording_link: str = "",
) -> Dict[str, Any]:
    """
    Tự động gửi Biên bản cuộc họp (Tóm tắt + Link Google Docs + File Word .docx)
    vào nhóm Zalo '[NOVA] Nhóm TT Công Ty' thông qua Mỹ Linh (Phó nhóm) hoặc Tracky Nguyen.
    """
    import asyncio
    import shutil
    import sys

    srv_dir = str(ROOT_DIR / "server")
    if srv_dir not in sys.path:
        sys.path.insert(0, srv_dir)

    part_str = ", ".join(participants[:12]) if participants else "Ban lãnh đạo & Đội ngũ Nova"
    sum_preview = "\n".join(f"- {s}" for s in summary_points[:6])
    dec_preview = "\n".join(f"- {d}" for d in decisions[:5])
    act_preview = "\n".join(
        f"- {a.get('task')} (Phụ trách: {a.get('owner', 'Nova')} | Hạn: {a.get('deadline', 'Trong ngày')})"
        for a in action_items[:6]
    )

    msg_text = (
        f"📋 BÁO CÁO BIÊN BẢN CUỘC HỌP GOOGLE MEET\n\n"
        f"🔹 Chủ đề: {title}\n"
        f"🔹 Thời gian: {start_str} - {end_str}\n"
        f"🔹 Phòng họp: {meet_url}\n\n"
        f"📌 Tóm tắt nội dung trọng tâm:\n{sum_preview}\n\n"
        f"🎯 Quyết định thống nhất:\n{dec_preview}\n\n"
        f"✅ Phân công triển khai (Action Items):\n{act_preview}\n\n"
        f"📄 Link Google Docs Biên bản cuộc họp (mở sẵn quyền chỉnh sửa):\n{doc_url}"
    )
    if recording_link:
        msg_text += f"\n\n🎬 Link Video Ghi hình Cuộc họp (Google Drive):\n{recording_link}"
    # Làm sạch ký tự Markdown/em-dash theo chuẩn Zalo
    msg_text = msg_text.replace("\u2014", "-").replace("\u2013", "-").replace("**", "").replace("`", "")

    targets = _resolve_zalo_company_group_targets()
    sent_info: Dict[str, Any] = {"ok": False, "group_name": "[NOVA] Nhóm TT Công Ty"}

    try:
        import zalo_cli
        conns = zalo_cli.connections()
    except Exception as e:
        return {"ok": False, "error": f"zalo_cli_import_error: {e}"}

    for cid, gid, lbl, ftool in targets:
        conn_obj, _ = zalo_cli.pick_connection(conns, cid)
        if not conn_obj:
            continue

        async def _do_send_text():
            return await zalo_cli.run_cli(
                conn_obj,
                ["msg", "send"],
                [gid, msg_text],
                ["-t", "1"],
                timeout=45,
            )

        try:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop and loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    ok_msg, data_msg, err_msg = pool.submit(lambda: asyncio.run(_do_send_text())).result(timeout=50)
            else:
                ok_msg, data_msg, err_msg = asyncio.run(_do_send_text())
        except Exception as ex:
            ok_msg, data_msg, err_msg = False, None, str(ex)

        if ok_msg or zalo_cli.is_timeout(str(err_msg or "")):
            sent_info = {
                "ok": True,
                "assistant": lbl,
                "connection_id": cid,
                "group_id": gid,
                "group_name": "[NOVA] Nhóm TT Công Ty",
                "file_sent": False,
            }
            # Gửi kèm file Word (.docx) vào nhóm qua MCP Hub (zalo_send_file từ outbox của kết nối)
            if docx_path and docx_path.exists():
                try:
                    home_dir = Path(str(conn_obj.get("home") or ""))
                    outbox_dir = home_dir / ".zalo-agent-cli" / "outbox"
                    outbox_dir.mkdir(parents=True, exist_ok=True)
                    dst_docx = outbox_dir / docx_path.name
                    shutil.copy2(docx_path, dst_docx)

                    import config as _cfg
                    hub_tok_file = Path(_cfg.STATE_DIR) / ".hub_token"
                    if not hub_tok_file.exists():
                        hub_tok_file = ROOT_DIR / "server" / ".hub_token"
                    hub_tok = hub_tok_file.read_text(encoding="utf-8").strip() if hub_tok_file.exists() else ""
                    if hub_tok:
                        vault_dir = ROOT_DIR / "brains" / "Brain Default"
                        rpc_body = {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "method": "tools/call",
                            "params": {
                                "name": "javis_run_tool",
                                "arguments": {
                                    "name": ftool,
                                    "args": {
                                        "threadId": gid,
                                        "threadType": 1,
                                        "paths": [str(dst_docx)],
                                        "caption": "",
                                    },
                                },
                            },
                        }
                        for port in (7777, 8000):
                            try:
                                r_hub = httpx.post(
                                    f"http://127.0.0.1:{port}/hub/mcp",
                                    headers={
                                        "Authorization": f"Bearer {hub_tok}",
                                        "X-Javis-Mode": "full",
                                        "X-Javis-Vault": str(vault_dir),
                                    },
                                    json=rpc_body,
                                    timeout=65.0,
                                )
                                if r_hub.status_code == 200:
                                    r_json = r_hub.json()
                                    res_block = r_json.get("result") or {}
                                    if not res_block.get("isError") and "success" in json.dumps(res_block).lower():
                                        sent_info["file_sent"] = True
                                    break
                            except Exception:
                                continue
                except Exception as f_err:
                    sent_info["file_error"] = str(f_err)
            return sent_info
        else:
            sent_info["last_error"] = str(err_msg)

    return sent_info


def generate_meeting_minutes_report(
    meet_data: Dict[str, Any],
    notify_telegram: bool = True,
    notify_zalo_group: bool = True,
    chat_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Hàm trung tâm tạo Biên bản cuộc họp Google Meet ra Google Docs Online + File Word (.docx)
    và tự động gửi báo cáo khi cuộc họp kết thúc hoặc khi được gọi qua công cụ `google_meet_minutes_export`.
    """
    try:
        from server.google_sheets_manager import create_google_doc
    except Exception:
        import google_sheets_manager as _gs
        create_google_doc = _gs.create_google_doc

    raw_url = str(meet_data.get("meet_url") or meet_data.get("url") or "").strip()
    meet_code = _extract_meet_code(str(meet_data.get("meet_code") or raw_url or "hop-nova"))
    if not raw_url and "-" in meet_code:
        raw_url = f"https://meet.google.com/{meet_code}"

    # Chống trùng lặp nếu cả 2 kênh (Bridge HTTP & Downloads Watcher) cùng bắn sự kiện kết thúc trong vòng 90 giây
    if not meet_data.get("force_regenerate"):
        try:
            if PROCESSED_FILE.exists():
                proc_map = json.loads(PROCESSED_FILE.read_text(encoding="utf-8"))
                prev = proc_map.get(meet_code)
                if isinstance(prev, dict) and time.time() - float(prev.get("ts") or 0) < 90:
                    return prev.get("result") or {"ok": True, "dedup": True, "meet_code": meet_code}
        except Exception:
            pass

    reg_meta = _load_registry_meta(meet_code)
    now_dt = _now_vn()

    title = (
        str(meet_data.get("title") or meet_data.get("summary") or reg_meta.get("summary") or "").strip()
        or f"Biên bản cuộc họp Google Meet ({meet_code}) - {now_dt.strftime('%d/%m/%Y')}"
    )
    start_str = str(
        meet_data.get("start_time")
        or reg_meta.get("start_time")
        or (now_dt - timedelta(minutes=30)).strftime("%d/%m/%Y %H:%M")
    )
    end_str = str(meet_data.get("end_time") or now_dt.strftime("%d/%m/%Y %H:%M"))
    end_reason = str(meet_data.get("reason") or "completed").strip()

    # Danh sách thành viên tham gia
    participants: List[str] = []
    for p in (meet_data.get("participants") or []):
        ps = str(p or "").strip()
        if ps and ps not in participants:
            participants.append(ps)
    if not participants and reg_meta.get("attendees"):
        participants = [str(x) for x in reg_meta.get("attendees")[:9]]

    # Bản chép lời (entries từ Chrome Extension hoặc transcript_lines truyền vào)
    transcript_lines: List[str] = []
    raw_entries = meet_data.get("entries") or meet_data.get("transcript") or []
    if isinstance(raw_entries, list):
        for entry in raw_entries:
            if isinstance(entry, dict):
                t_str = str(entry.get("time") or "").strip()
                speaker = str(entry.get("speaker") or "Thành viên").strip()
                txt = str(entry.get("text") or "").strip()
                kind = str(entry.get("kind") or "caption").strip()
                if txt:
                    prefix = f"[{t_str}] " if t_str else ""
                    tag = " (Chat)" if kind == "chat" else ""
                    line = f"{prefix}{speaker}{tag}: {txt}"
                    if not transcript_lines or transcript_lines[-1] != line:
                        transcript_lines.append(line)
            elif isinstance(entry, str) and entry.strip():
                transcript_lines.append(entry.strip())
    elif isinstance(raw_entries, str) and raw_entries.strip():
        for ln in raw_entries.splitlines():
            if ln.strip():
                transcript_lines.append(ln.strip())

    raw_notes = str(meet_data.get("notes") or reg_meta.get("description") or "").strip()

    # Tổng hợp bằng AI nếu có transcript/notes, kết hợp dữ liệu truyền trực tiếp
    ai_res = _ai_summarize_transcript(title, participants, transcript_lines, raw_notes) or {}

    summary_points: List[str] = (
        list(meet_data.get("summary_points") or [])
        or list(ai_res.get("executive_summary") or [])
    )
    if not summary_points:
        if transcript_lines:
            summary_points = [
                f"Cuộc họp diễn ra tại phòng Google Meet {meet_code} với {len(transcript_lines)} lượt phát biểu/tin nhắn được ghi nhận.",
                f"Nội dung thảo luận trọng tâm xoay quanh chủ đề: {title}.",
            ]
        elif raw_notes:
            summary_points = [s.strip() for s in raw_notes.splitlines() if s.strip()][:5]
        else:
            summary_points = [
                f"Phòng họp Google Meet ({meet_code}) đã hoàn tất phiên làm việc lúc {end_str}.",
                f"Chủ đề đăng ký: {title}.",
            ]

    decisions: List[str] = (
        list(meet_data.get("decisions") or [])
        or list(ai_res.get("decisions") or [])
    )
    if not decisions:
        decisions = [
            f"Thống nhất nội dung trao đổi trong phiên họp '{title}' và lưu trữ biên bản trực tuyến trên Google Docs của Nova.",
            "Các bộ phận phụ trách cập nhật tiến độ thực hiện vào nhóm dự án và bảng theo dõi 21:00 hàng ngày.",
        ]

    action_items: List[Dict[str, str]] = (
        list(meet_data.get("action_items") or [])
        or list(ai_res.get("action_items") or [])
    )
    if not action_items:
        action_items = [
            {
                "task": f"Rà soát biên bản cuộc họp '{title}' và triển khai các hạng mục đã thống nhất",
                "owner": "Đội ngũ dự án Nova",
                "deadline": now_dt.strftime("%d/%m/%Y"),
                "note": "Báo cáo kết quả sau khi hoàn thành",
            }
        ]

    doc_title = f"Biên Bản Cuộc Họp - {title} ({now_dt.strftime('%d/%m/%Y %H:%M')})"
    rec_meta = get_recording_metadata(meet_code, audio_file_hint=meet_data.get("audio_file"))
    drive_rec_url = ""
    if rec_meta.get("has_recording") and rec_meta.get("drive_recording"):
        drive_rec_url = str(rec_meta["drive_recording"].get("drive_view_link") or "")

    html_content = _build_html_minutes(
        title=title,
        meet_url=raw_url or f"https://meet.google.com/{meet_code}",
        meet_code=meet_code,
        start_str=start_str,
        end_str=end_str,
        participants=participants,
        summary_points=summary_points,
        decisions=decisions,
        action_items=action_items,
        transcript_lines=transcript_lines,
        end_reason=end_reason,
        recording_info=rec_meta,
    )

    gdoc_info = create_google_doc(
        title=doc_title,
        html_content=html_content,
        share_anyone=True,
        share_role="writer",
    )
    doc_url = gdoc_info.get("doc_url", "")

    safe_code = re.sub(r"[^a-zA-Z0-9_-]+", "_", meet_code)
    docx_filename = f"Bien_Ban_Hop_{safe_code}_{now_dt.strftime('%Y%m%d_%H%M%S')}.docx"
    docx_path = _build_docx_minutes(
        docx_path=MINUTES_DIR / docx_filename,
        title=title,
        meet_url=raw_url or f"https://meet.google.com/{meet_code}",
        meet_code=meet_code,
        start_str=start_str,
        end_str=end_str,
        participants=participants,
        summary_points=summary_points,
        decisions=decisions,
        action_items=action_items,
        transcript_lines=transcript_lines,
        recording_info=rec_meta,
    )

    target_chat_id = str(chat_id or meet_data.get("chat_id") or reg_meta.get("notify_chat_id") or OWNER_TELEGRAM_ID)
    tg_res: Dict[str, Any] = {}
    if notify_telegram:
        tg_res = _send_telegram_minutes_notification(
            chat_id=target_chat_id,
            title=title,
            meet_url=raw_url or f"https://meet.google.com/{meet_code}",
            doc_url=doc_url,
            docx_path=docx_path,
            participants=participants,
            summary_points=summary_points,
            decisions=decisions,
            action_items=action_items,
            recording_link=drive_rec_url,
        )

    zalo_res: Dict[str, Any] = {}
    if notify_zalo_group and meet_data.get("notify_zalo_group", True):
        zalo_res = _send_zalo_company_group_minutes_notification(
            title=title,
            meet_url=raw_url or f"https://meet.google.com/{meet_code}",
            start_str=start_str,
            end_str=end_str,
            doc_url=doc_url,
            docx_path=docx_path,
            participants=participants,
            summary_points=summary_points,
            decisions=decisions,
            action_items=action_items,
            recording_link=drive_rec_url,
        )

    result_obj = {
        "ok": True,
        "meet_code": meet_code,
        "meet_url": raw_url or f"https://meet.google.com/{meet_code}",
        "title": title,
        "doc_id": gdoc_info.get("doc_id", ""),
        "doc_url": doc_url,
        "docx_path": str(docx_path) if docx_path else "",
        "participants_count": len(participants),
        "transcript_lines_count": len(transcript_lines),
        "summary_points": summary_points,
        "decisions": decisions,
        "action_items": action_items,
        "recording_metadata": rec_meta,
        "telegram_notified": tg_res,
        "zalo_group_notified": zalo_res,
    }
    try:
        PROCESSED_FILE.parent.mkdir(parents=True, exist_ok=True)
        proc_map = json.loads(PROCESSED_FILE.read_text(encoding="utf-8")) if PROCESSED_FILE.exists() else {}
        proc_map[meet_code] = {"ts": time.time(), "result": result_obj}
        PROCESSED_FILE.write_text(json.dumps(proc_map, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return result_obj


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Nova Google Meet Auto-Minutes Exporter")
    parser.add_argument("--test", action="store_true", help="Chạy kiểm thử xuất biên bản cuộc họp lên Google Docs & Word")
    parser.add_argument("--json-file", type=str, help="Đường dẫn file JSON transcript cần xuất báo cáo")
    args = parser.parse_args()
    if args.json_file and Path(args.json_file).exists():
        data = json.loads(Path(args.json_file).read_text(encoding="utf-8"))
        out = generate_meeting_minutes_report(data, notify_telegram=True)
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif args.test:
        sample = {
            "title": "Họp Triển Khai Hệ Thống Google Meet Auto-Host & Auto-Minutes Nova",
            "meet_url": "https://meet.google.com/tbb-ywzx-fwg",
            "meet_code": "tbb-ywzx-fwg",
            "start_time": "05/11/2026 08:25",
            "end_time": "05/11/2026 08:55",
            "participants": [
                "Sếp Nguyễn Hải Nam (CEO Nova)",
                "Anh Phan Anh - Vincent",
                "Chị Phương Anh",
                "Trợ lý AI Nova (Auto-Host & Thư ký phòng họp)",
            ],
            "entries": [
                {
                    "time": "08:26:10",
                    "speaker": "Anh Phan Anh (Vincent)",
                    "text": "Triển khai cơ chế vào thẳng phòng họp Google Meet không cần chờ duyệt cho toàn bộ 9 Gmail của đội ngũ Nova và tự động Admit 24/7 cho khách vãng lai.",
                    "kind": "caption",
                },
                {
                    "time": "08:35:20",
                    "speaker": "Anh Phan Anh (Vincent)",
                    "text": "Cấu hình tự động rời phòng và đóng tab sau 3 phút khi mọi người đã thoát hết, hoặc sau 20 phút nếu không có khách vào phòng.",
                    "kind": "caption",
                },
                {
                    "time": "08:43:15",
                    "speaker": "Anh Phan Anh (Vincent)",
                    "text": "Xử lý chế độ Tham gia ở đây nữa (Join here too) và Tự động tham gia lại (Rejoin) khi có nhân sự dùng chung tài khoản chủ phòng.",
                    "kind": "caption",
                },
                {
                    "time": "08:49:30",
                    "speaker": "Anh Phan Anh (Vincent)",
                    "text": "Kích hoạt tự động bật Phụ đề trực tiếp (Live Captions) ghi biên bản cuộc họp và tự động xuất báo cáo bằng Google Docs kèm file Word khi kết thúc cuộc họp.",
                    "kind": "caption",
                },
            ],
            "force_regenerate": True,
        }
        out = generate_meeting_minutes_report(sample, notify_telegram=True, chat_id=OWNER_TELEGRAM_ID)
        print(json.dumps(out, ensure_ascii=False, indent=2))

