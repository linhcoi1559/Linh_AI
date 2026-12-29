"""
Module: google_sheets_manager.py
Quản lý kết nối Google Sheets API v4 & Google Drive API v3 cho Nova, Mỹ Linh và Tracky:
- Xác thực OAuth 2.0 (dùng chung Desktop OAuth Client nova-hr-360 với youtube_publisher.py)
- Tự động tạo mới Google Sheet online (https://docs.google.com/spreadsheets/d/.../edit?usp=sharing)
- Tự động định dạng bảng chuyên nghiệp (Header xanh Navy #1E3A8A, chữ trắng in đậm, cố định dòng 1, tự căn cột)
- Tự động mở quyền chia sẻ link (Anyone with the link can view/edit) qua Google Drive API v3
- Đọc/ghi nhiều Tab và nối dòng báo cáo tiến độ 21:00 hàng ngày cho các nhóm Zalo khách hàng.
"""

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import http.server
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
SCRIPTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "Javis" / "scripts"
MEMORY_DIR = ROOT_DIR / "system" / "memory"

CLIENT_SECRET_CANDIDATES = [
    SCRIPTS_DIR / "youtube_client_secret.json",
    ROOT_DIR / "brains" / "Brain Default" / "inbox" / "telegram" / "client_secret_652939012553_mv5b0esthqpfeonhduj8j0eslvv1uovr_apps.json",
]

TOKEN_FILE_PRIMARY = SCRIPTS_DIR / "google_sheets_token.json"
TOKEN_FILE_BACKUP = MEMORY_DIR / "google_sheets_token.json"

REDIRECT_PORT = 8766
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}"

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/analytics.edit",
    "https://www.googleapis.com/auth/analytics.readonly",
]


def load_client_config() -> Dict[str, Any]:
    for candidate in CLIENT_SECRET_CANDIDATES:
        if candidate.exists():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            cfg = data.get("installed") or data.get("web")
            if cfg:
                return cfg
    raise FileNotFoundError("Không tìm thấy file OAuth Client Secret JSON (youtube_client_secret.json).")


def get_auth_url(redirect_uri: str = REDIRECT_URI) -> str:
    cfg = load_client_config()
    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent select_account",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)


def load_token_data() -> Optional[Dict[str, Any]]:
    for fp in (TOKEN_FILE_PRIMARY, TOKEN_FILE_BACKUP):
        if fp.exists():
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                if data.get("refresh_token") or data.get("access_token"):
                    return data
            except Exception:
                pass
    return None


def save_token_data(token_data: Dict[str, Any]) -> None:
    existing = load_token_data() or {}
    if "refresh_token" not in token_data and "refresh_token" in existing:
        token_data["refresh_token"] = existing["refresh_token"]
    if "user_email" not in token_data and "user_email" in existing:
        token_data["user_email"] = existing["user_email"]
    token_data["updated_at"] = datetime.now().isoformat(timespec="seconds")

    for fp in (TOKEN_FILE_PRIMARY, TOKEN_FILE_BACKUP):
        try:
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(json.dumps(token_data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    # Đồng bộ tự động sang kho token của thẻ Google Workspace (workspace-mcp) trên trang Kết nối Javis
    user_email = (token_data.get("user_email") or "").strip()
    if user_email:
        try:
            cfg = load_client_config()
            raw_scope = token_data.get("scope") or ""
            scopes_list = raw_scope.split() if isinstance(raw_scope, str) and raw_scope else list(SCOPES)
            ws_cred_data = {
                "token": token_data.get("access_token"),
                "refresh_token": token_data.get("refresh_token"),
                "token_uri": cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "scopes": scopes_list,
                "expiry": None,
            }
            if str(ROOT_DIR / "server") not in sys.path:
                sys.path.insert(0, str(ROOT_DIR / "server"))
            import mcp_store
            for conn in mcp_store.list_connections():
                if conn.get("connector_id") == "google-workspace":
                    mcp_store.update_connection(conn["id"], {"fields": {"user_email": user_email}})
            for r in mcp_store.resolved(enabled_only=False):
                if r.get("connector_id") == "google-workspace":
                    cred_dir = (r.get("env") or {}).get("WORKSPACE_MCP_CREDENTIALS_DIR")
                    if cred_dir:
                        cpath = Path(cred_dir)
                        cpath.mkdir(parents=True, exist_ok=True)
                        safe_email = urllib.parse.quote(user_email, safe="@._-")
                        (cpath / f"{safe_email}.json").write_text(
                            json.dumps(ws_cred_data, ensure_ascii=False, indent=2), encoding="utf-8"
                        )
        except Exception:
            pass


def fetch_user_email(access_token: str) -> str:
    req = urllib.request.Request(
        "https://www.googleapis.com/oauth2/v2/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            return info.get("email") or ""
    except Exception:
        return ""


def exchange_code(code_or_url: str, redirect_uri: str = REDIRECT_URI) -> Dict[str, Any]:
    raw = code_or_url.strip()
    code = raw
    # Nếu người dùng dán nguyên URL http://localhost:8766/?code=... thì tự trích redirect_uri và code
    if "code=" in raw:
        if raw.startswith("http://localhost"):
            parsed = urllib.parse.urlparse(raw)
            redirect_uri = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
            qs = urllib.parse.parse_qs(parsed.query)
            if "code" in qs:
                code = qs["code"][0]
        else:
            qs = urllib.parse.parse_qs(raw.split("?", 1)[-1])
            if "code" in qs:
                code = qs["code"][0]
    code = urllib.parse.unquote(code)

    cfg = load_client_config()
    payload = urllib.parse.urlencode({
        "code": code,
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode("utf-8")

    req = urllib.request.Request(
        cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        token_data = json.loads(resp.read().decode("utf-8"))

    email = fetch_user_email(token_data.get("access_token", ""))
    if email:
        token_data["user_email"] = email
    save_token_data(token_data)
    return token_data


def get_valid_access_token() -> str:
    token_data = load_token_data()
    if not token_data:
        raise RuntimeError(
            "Chưa kết nối tài khoản Google Sheets/Drive. "
            f"Vui lòng mở link cấp quyền OAuth: {get_auth_url()}"
        )
    refresh_token = token_data.get("refresh_token")
    if not refresh_token:
        return token_data["access_token"]

    cfg = load_client_config()
    payload = urllib.parse.urlencode({
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")

    req = urllib.request.Request(
        cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        refreshed = json.loads(resp.read().decode("utf-8"))

    token_data["access_token"] = refreshed["access_token"]
    save_token_data(token_data)
    return token_data["access_token"]


def _api_request(url: str, method: str = "GET", body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    access_token = get_valid_access_token()
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {"ok": True}
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        raise RuntimeError(f"Google API HTTP {e.code}: {err_body or e.reason}")


def extract_spreadsheet_id(id_or_url: str) -> str:
    s = (id_or_url or "").strip()
    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", s)
    if m:
        return m.group(1)
    return s


def share_spreadsheet_public(spreadsheet_id: str, role: str = "writer") -> Dict[str, Any]:
    """Mở quyền truy cập bằng link (anyone with link) cho Google Sheet / Google Doc."""
    sid = extract_spreadsheet_id(spreadsheet_id)
    m = re.search(r"/document/d/([a-zA-Z0-9-_]+)", sid)
    if m:
        sid = m.group(1)
    url = f"https://www.googleapis.com/drive/v3/files/{sid}/permissions"
    payload = {
        "role": role if role in ("reader", "writer", "commenter") else "writer",
        "type": "anyone",
    }
    try:
        res = _api_request(url, method="POST", body=payload)
        return {"ok": True, "permission": res}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def create_google_doc(
    title: str,
    html_content: str,
    share_anyone: bool = True,
    share_role: str = "writer",
) -> Dict[str, Any]:
    """Tạo mới một file Google Docs online (application/vnd.google-apps.document) từ nội dung HTML chuẩn."""
    token = get_valid_access_token()
    meta = {
        "name": (title or "Biên Bản Cuộc Họp Nova").strip(),
        "mimeType": "application/vnd.google-apps.document",
    }
    boundary = "===NOVA_GDOC_BOUNDARY_2026==="
    html_str = html_content or "<html><head><meta charset='utf-8'></head><body></body></html>"
    if "<meta" not in html_str.lower():
        html_str = f"<html><head><meta charset='utf-8'></head><body>{html_str}</body></html>"

    body_bytes = (
        f"--{boundary}\r\n"
        f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{json.dumps(meta, ensure_ascii=False)}\r\n"
        f"--{boundary}\r\n"
        f"Content-Type: text/html; charset=UTF-8\r\n\r\n"
        f"{html_str}\r\n"
        f"--{boundary}--\r\n"
    ).encode("utf-8")

    last_err = None
    created: Dict[str, Any] = {}
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,webViewLink",
                data=body_bytes,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": f"multipart/related; boundary={boundary}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                created = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as e:
            last_err = e
            import time as _t
            _t.sleep(1.5 * (attempt + 1))
    if not created and last_err:
        raise last_err

    doc_id = created.get("id", "")
    share_res = {"ok": False}
    if share_anyone and doc_id:
        share_res = share_spreadsheet_public(doc_id, role=share_role)

    doc_url = f"https://docs.google.com/document/d/{doc_id}/edit?usp=sharing"
    return {
        "ok": True,
        "doc_id": doc_id,
        "title": created.get("name") or title,
        "doc_url": doc_url,
        "web_view_link": created.get("webViewLink") or doc_url,
        "shared_public": share_res.get("ok", False),
        "share_role": share_role if share_anyone else "private",
    }


def update_google_doc(
    doc_id: str,
    html_content: str,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Cập nhật nội dung HTML vào một file Google Docs online cố định (giữ nguyên doc_id và link chia sẻ)."""
    token = get_valid_access_token()
    m = re.search(r"/document/d/([a-zA-Z0-9-_]+)", str(doc_id or ""))
    clean_id = m.group(1) if m else str(doc_id or "").strip()
    meta: Dict[str, Any] = {"mimeType": "application/vnd.google-apps.document"}
    if title:
        meta["name"] = title.strip()

    boundary = "===NOVA_GDOC_UPDATE_BOUNDARY_2026==="
    html_str = html_content or "<html><head><meta charset='utf-8'></head><body></body></html>"
    if "<meta" not in html_str.lower():
        html_str = f"<html><head><meta charset='utf-8'></head><body>{html_str}</body></html>"

    body_bytes = (
        f"--{boundary}\r\n"
        f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{json.dumps(meta, ensure_ascii=False)}\r\n"
        f"--{boundary}\r\n"
        f"Content-Type: text/html; charset=UTF-8\r\n\r\n"
        f"{html_str}\r\n"
        f"--{boundary}--\r\n"
    ).encode("utf-8")

    req = urllib.request.Request(
        f"https://www.googleapis.com/upload/drive/v3/files/{clean_id}?uploadType=multipart&fields=id,name,webViewLink",
        data=body_bytes,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/related; boundary={boundary}",
        },
        method="PATCH",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        updated = json.loads(resp.read().decode("utf-8"))

    doc_url = f"https://docs.google.com/document/d/{clean_id}/edit?usp=sharing"
    return {
        "ok": True,
        "doc_id": clean_id,
        "title": updated.get("name") or title or "",
        "doc_url": doc_url,
    }



def _safe_sheet_cell(cell: Any) -> str:
    """Bảo vệ chuỗi bắt đầu bằng '+' hoặc '-' khỏi bị Google Sheets USER_ENTERED hiểu nhầm là công thức gây lỗi #ERROR!."""
    if cell is None:
        return ""
    s = str(cell)
    if s.startswith(("+", "-")) and not re.match(r"^[+-]?\d+(?:[.,]\d+)?%?$", s.strip()):
        return "'" + s
    return s


def _build_header_format_requests(sheet_meta_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Tạo chuỗi batchUpdate định dạng dòng 1 (Header xanh Navy #1E3A8A, chữ trắng in đậm, căn giữa, tự giãn cột)."""
    requests = []
    for sm in sheet_meta_list:
        sheet_id = sm["sheetId"]
        col_count = max(int(sm.get("colCount") or 10), 1)
        requests.append({
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 0,
                    "endRowIndex": 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": col_count,
                },
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": {"red": 0.118, "green": 0.227, "blue": 0.541},
                        "horizontalAlignment": "CENTER",
                        "verticalAlignment": "MIDDLE",
                        "wrapStrategy": "WRAP",
                        "textFormat": {
                            "foregroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
                            "fontSize": 10,
                            "bold": True,
                        },
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment,wrapStrategy)",
            }
        })
        requests.append({
            "updateSheetProperties": {
                "properties": {
                    "sheetId": sheet_id,
                    "gridProperties": {"frozenRowCount": 1},
                },
                "fields": "gridProperties.frozenRowCount",
            }
        })
        requests.append({
            "autoResizeDimensions": {
                "dimensions": {
                    "sheetId": sheet_id,
                    "dimension": "COLUMNS",
                    "startIndex": 0,
                    "endIndex": col_count,
                }
            }
        })
    return requests


def create_spreadsheet(
    title: str,
    tabs: Optional[List[Dict[str, Any]]] = None,
    share_anyone: bool = True,
    share_role: str = "writer",
) -> Dict[str, Any]:
    """
    Tạo mới một file Google Sheet online trên Google Drive, đổ dữ liệu các Tab,
    định dạng Header chuyên nghiệp và mở quyền chia sẻ qua link.
    tabs: [{"name": "Tên Tab", "rows": [["Cột 1", "Cột 2"], ["Giá trị 1", "Giá trị 2"]]}]
    """
    if not tabs:
        tabs = [{"name": "Trang tính 1", "rows": []}]

    sheets_spec = []
    for idx, t in enumerate(tabs):
        tab_name = (t.get("name") or f"Tab {idx + 1}").strip()[:95]
        sheets_spec.append({
            "properties": {
                "title": tab_name,
                "index": idx,
                "gridProperties": {
                    "rowCount": max(len(t.get("rows") or []) + 50, 100),
                    "columnCount": max(len((t.get("rows") or [[]])[0]) if t.get("rows") else 10, 12),
                    "frozenRowCount": 1,
                },
            }
        })

    create_body = {
        "properties": {
            "title": title.strip(),
            "locale": "vi_VN",
            "timeZone": "Asia/Ho_Chi_Minh",
        },
        "sheets": sheets_spec,
    }
    created = _api_request("https://sheets.googleapis.com/v4/spreadsheets", method="POST", body=create_body)
    spreadsheet_id = created["spreadsheetId"]
    spreadsheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit?usp=sharing"

    # Map sheet title -> sheetId
    sheet_id_map = {}
    for s in created.get("sheets") or []:
        props = s.get("properties") or {}
        sheet_id_map[props.get("title")] = props.get("sheetId")

    # Đổ dữ liệu vào từng tab
    value_data = []
    format_targets = []
    for idx, t in enumerate(tabs):
        tab_name = (t.get("name") or f"Tab {idx + 1}").strip()[:95]
        rows = t.get("rows") or []
        if rows:
            value_data.append({
                "range": f"'{tab_name}'!A1",
                "majorDimension": "ROWS",
                "values": [[_safe_sheet_cell(cell) for cell in r] for r in rows],
            })
            sid = sheet_id_map.get(tab_name)
            if sid is not None:
                format_targets.append({
                    "sheetId": sid,
                    "colCount": max((len(r) for r in rows), default=8),
                })

    if value_data:
        _api_request(
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values:batchUpdate",
            method="POST",
            body={
                "valueInputOption": "USER_ENTERED",
                "data": value_data,
            },
        )

    if format_targets:
        fmt_reqs = _build_header_format_requests(format_targets)
        if fmt_reqs:
            try:
                _api_request(
                    f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}:batchUpdate",
                    method="POST",
                    body={"requests": fmt_reqs},
                )
            except Exception:
                pass

    share_res = {}
    if share_anyone:
        share_res = share_spreadsheet_public(spreadsheet_id, role=share_role)

    return {
        "ok": True,
        "spreadsheet_id": spreadsheet_id,
        "spreadsheet_url": spreadsheet_url,
        "title": title,
        "tabs": [t.get("name") for t in tabs],
        "shared_public": share_res.get("ok", False),
        "share_role": share_role,
    }


def update_spreadsheet_tabs(
    spreadsheet_id_or_url: str,
    tabs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Cập nhật (hoặc tạo thêm) các Tab vào một file Google Sheet đang có sẵn."""
    spreadsheet_id = extract_spreadsheet_id(spreadsheet_id_or_url)
    meta = _api_request(
        f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}?fields=properties.title,sheets.properties"
    )
    existing_sheets = {}
    for s in meta.get("sheets") or []:
        p = s.get("properties") or {}
        existing_sheets[p.get("title")] = p.get("sheetId")

    add_requests = []
    for t in tabs:
        tab_name = (t.get("name") or "Tab").strip()[:95]
        if tab_name not in existing_sheets:
            add_requests.append({
                "addSheet": {
                    "properties": {
                        "title": tab_name,
                        "gridProperties": {"frozenRowCount": 1},
                    }
                }
            })

    if add_requests:
        add_res = _api_request(
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}:batchUpdate",
            method="POST",
            body={"requests": add_requests},
        )
        for reply in add_res.get("replies") or []:
            added = (reply.get("addSheet") or {}).get("properties") or {}
            if added.get("title") is not None:
                existing_sheets[added["title"]] = added.get("sheetId")

    value_data = []
    format_targets = []
    for t in tabs:
        tab_name = (t.get("name") or "Tab").strip()[:95]
        rows = t.get("rows") or []
        if t.get("clear", True):
            try:
                encoded_range = urllib.parse.quote(f"'{tab_name}'!A1:Z1000", safe='')
                _api_request(
                    f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{encoded_range}:clear",
                    method="POST",
                    body={},
                )
            except Exception:
                pass
        if rows:
            value_data.append({
                "range": f"'{tab_name}'!A1",
                "majorDimension": "ROWS",
                "values": [[_safe_sheet_cell(cell) for cell in r] for r in rows],
            })
            sid = existing_sheets.get(tab_name)
            if sid is not None:
                format_targets.append({
                    "sheetId": sid,
                    "colCount": max((len(r) for r in rows), default=8),
                })

    if value_data:
        _api_request(
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values:batchUpdate",
            method="POST",
            body={
                "valueInputOption": "USER_ENTERED",
                "data": value_data,
            },
        )

    if format_targets:
        fmt_reqs = _build_header_format_requests(format_targets)
        if fmt_reqs:
            try:
                _api_request(
                    f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}:batchUpdate",
                    method="POST",
                    body={"requests": fmt_reqs},
                )
            except Exception:
                pass

    return {
        "ok": True,
        "spreadsheet_id": spreadsheet_id,
        "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit?usp=sharing",
        "title": (meta.get("properties") or {}).get("title", ""),
        "tabs_updated": [t.get("name") for t in tabs],
    }


def append_spreadsheet_row(
    spreadsheet_id_or_url: str,
    tab_name: str,
    row: List[Any],
) -> Dict[str, Any]:
    """Nối thêm 1 dòng mới vào cuối Tab chỉ định trong Google Sheet."""
    spreadsheet_id = extract_spreadsheet_id(spreadsheet_id_or_url)
    meta = _api_request(
        f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}?fields=sheets.properties"
    )
    existing_sheets = {
        (s.get("properties") or {}).get("title"): (s.get("properties") or {}).get("sheetId")
        for s in (meta.get("sheets") or [])
    }
    clean_tab = tab_name.strip()[:95]
    if clean_tab not in existing_sheets:
        _api_request(
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}:batchUpdate",
            method="POST",
            body={"requests": [{"addSheet": {"properties": {"title": clean_tab}}}]},
        )

    encoded_range = urllib.parse.quote(f"'{clean_tab}'!A1")
    res = _api_request(
        f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{encoded_range}:append"
        "?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS",
        method="POST",
        body={"values": [[str(c) if c is not None else "" for c in row]]},
    )
    return {
        "ok": True,
        "spreadsheet_id": spreadsheet_id,
        "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit?usp=sharing",
        "tab_name": clean_tab,
        "updates": res.get("updates", {}),
    }


DEFAULT_MEET_ATTENDEES = [
    "phananh27103@gmail.com",
    "hainam1211.nova@gmail.com",
    "namphuonganhmedia@gmail.com",
    "trangnhungmkt101@gmail.com",
    "ndva07102004@gmail.com",
    "phthaoa1k16yp2@gmail.com",
    "hungtuyenvan3@gmail.com",
    "kimdung93maya@gmail.com",
    "nhn.novamedia2025@gmail.com",
]


def create_google_meet(
    summary: str = "Cuộc họp trực tuyến Nova",
    start_time_iso: Optional[str] = None,
    duration_minutes: int = 60,
    description: str = "",
    attendees_emails: Optional[List[str]] = None,
    auto_host: bool = True,
    notify_chat_id: str = OWNER_TELEGRAM_ID,
) -> Dict[str, Any]:
    """
    Tạo phòng họp Google Meet online (https://meet.google.com/...) kèm lịch Google Calendar.
    - Tầng 1 (API Pre-Invite & Co-Host): Tự động thêm danh sách Gmail Ban lãnh đạo & Đội ngũ Nova
      (cùng các email khách mời truyền vào) với trạng thái `accepted` và `guestsCanModify=True`
      để vào thẳng phòng họp không cần chờ duyệt (No-Knock Direct Entry).
    - Tầng 2 (Auto-Host & Auto-Admit 24/7): Tự động kích hoạt Chrome Profile 13 (`nhn.novamedia2025@gmail.com`)
      kèm Extension `chrome_meet_auto_admit_ext` vào giữ phòng, tắt Mic/Cam, chuyển Quyền truy cập sang
      "Mở (Open)" và tự động bấm "Chấp nhận (Admit)" mỗi 1.5 giây cho mọi khách vãng lai.
    - Tầng 3 (Auto-Minutes & Google Docs Report): Tự động bật Phụ đề trực tiếp (Live Captions), ghi nhận toàn bộ
      lời nói & tin nhắn chat trong phòng họp, và tự động xuất Báo cáo Biên bản cuộc họp bằng Google Docs + Word (.docx)
      ngay khi cuộc họp kết thúc.
    """
    from datetime import timedelta, timezone
    import uuid

    tz_vn = timezone(timedelta(hours=7))
    now_dt = datetime.now(tz_vn)
    if start_time_iso:
        try:
            start_dt = datetime.fromisoformat(start_time_iso)
            if start_dt.tzinfo is None:
                start_dt = start_dt.replace(tzinfo=tz_vn)
        except Exception:
            start_dt = now_dt
    else:
        start_dt = now_dt

    end_dt = start_dt + timedelta(minutes=max(int(duration_minutes or 60), 15))

    merged_emails: List[str] = []
    for e in list(DEFAULT_MEET_ATTENDEES) + list(attendees_emails or []):
        if isinstance(e, str) and "@" in e:
            ce = e.strip().lower()
            if ce and ce not in merged_emails:
                merged_emails.append(ce)

    body: Dict[str, Any] = {
        "summary": summary.strip() or "Cuộc họp Nova",
        "description": description.strip(),
        "start": {
            "dateTime": start_dt.isoformat(timespec="seconds"),
            "timeZone": "Asia/Ho_Chi_Minh",
        },
        "end": {
            "dateTime": end_dt.isoformat(timespec="seconds"),
            "timeZone": "Asia/Ho_Chi_Minh",
        },
        "guestsCanModify": True,
        "guestsCanInviteOthers": True,
        "guestsCanSeeOtherGuests": True,
        "attendees": [{"email": e, "responseStatus": "accepted"} for e in merged_emails],
        "conferenceData": {
            "createRequest": {
                "requestId": f"nova-meet-{uuid.uuid4().hex[:12]}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }

    res = _api_request(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events?conferenceDataVersion=1&sendUpdates=none",
        method="POST",
        body=body,
    )
    meet_link = res.get("hangoutLink") or ""
    if not meet_link:
        for ep in (res.get("conferenceData") or {}).get("entryPoints") or []:
            if ep.get("entryPointType") == "video" and ep.get("uri"):
                meet_link = ep["uri"]
                break

    if meet_link:
        try:
            meet_code = meet_link.rstrip("/").split("/")[-1].split("?")[0]
            reg_path = ROOT_DIR / "system" / "memory" / "meet_rooms_registry.json"
            reg_path.parent.mkdir(parents=True, exist_ok=True)
            reg_data: Dict[str, Any] = {}
            if reg_path.exists():
                reg_data = json.loads(reg_path.read_text(encoding="utf-8"))
            reg_data[meet_code] = {
                "meet_code": meet_code,
                "meet_url": meet_link,
                "summary": body["summary"],
                "description": body["description"],
                "start_time": body["start"]["dateTime"],
                "end_time": body["end"]["dateTime"],
                "attendees": merged_emails,
                "notify_chat_id": str(notify_chat_id or OWNER_TELEGRAM_ID),
                "created_at": now_dt.isoformat(timespec="seconds"),
            }
            reg_path.write_text(json.dumps(reg_data, ensure_ascii=False, indent=2), encoding="utf-8")

            # Đẩy trực tiếp meet_link vào hàng đợi pending_meet_rooms.json để daemon Bridge tự động kích hoạt bot vào trực phòng 24/7
            pending_file = ROOT_DIR / "system" / "memory" / "pending_meet_rooms.json"
            if pending_file.exists():
                pst = json.loads(pending_file.read_text(encoding="utf-8"))
                purls = pst.get("urls") or []
                if meet_link not in purls:
                    purls.append(meet_link)
                pst["urls"] = purls
                pending_file.write_text(json.dumps(pst, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    auto_host_info: Dict[str, Any] = {}
    if meet_link and auto_host:
        try:
            from server.google_meet_host_worker import launch_profile13_auto_host
            auto_host_info = launch_profile13_auto_host(meet_link)
        except Exception:
            try:
                import google_meet_host_worker
                auto_host_info = google_meet_host_worker.launch_profile13_auto_host(meet_link)
            except Exception as ex:
                auto_host_info = {"ok": False, "error": str(ex)}

    return {
        "ok": bool(meet_link),
        "meet_url": meet_link,
        "calendar_event_url": res.get("htmlLink", ""),
        "event_id": res.get("id", ""),
        "summary": body["summary"],
        "start_time": body["start"]["dateTime"],
        "end_time": body["end"]["dateTime"],
        "pre_approved_attendees": merged_emails,
        "auto_host": auto_host_info,
        "auto_minutes_enabled": True,
    }


def serve_oauth_callback(timeout_sec: int = 900) -> Dict[str, Any]:
    """Chạy HTTP listener tại http://localhost:8766 để tự động hứng OAuth code nếu mở trình duyệt trên máy chủ."""
    result_holder: Dict[str, Any] = {"ok": False}

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if "code" in qs:
                code = qs["code"][0]
                try:
                    td = exchange_code(code, redirect_uri=REDIRECT_URI)
                    result_holder["ok"] = True
                    result_holder["user_email"] = td.get("user_email", "")
                    html = (
                        "<html><head><meta charset='utf-8'><title>Nova - Google Sheets Connected</title></head>"
                        "<body style='font-family:sans-serif;text-align:center;padding:60px;background:#f0fdf4;'>"
                        "<h1 style='color:#166534;'>Đã kết nối Google Sheets & Drive thành công!</h1>"
                        f"<p>Tài khoản: <b>{td.get('user_email') or 'Đã xác thực'}</b></p>"
                        "<p>Anh có thể đóng tab trình duyệt này lại. Nova, Mỹ Linh và Tracky đã sẵn sàng tạo Google Sheet online.</p>"
                        "</body></html>"
                    )
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(html.encode("utf-8"))
                except Exception as e:
                    result_holder["error"] = str(e)
                    self.send_response(500)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(f"Lỗi đổi token: {e}".encode("utf-8"))
            else:
                self.send_response(400)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write("Thiếu tham số code.".encode("utf-8"))

    server = http.server.HTTPServer(("127.0.0.1", REDIRECT_PORT), CallbackHandler)
    server.timeout = 2.0
    deadline = datetime.now().timestamp() + timeout_sec
    while datetime.now().timestamp() < deadline and not result_holder.get("ok") and "error" not in result_holder:
        server.handle_request()
    server.server_close()
    return result_holder


def get_status() -> Dict[str, Any]:
    td = load_token_data()
    if not td:
        return {
            "ok": False,
            "connected": False,
            "auth_url": get_auth_url(),
            "message": "Chưa có token Google Sheets/Drive.",
        }
    try:
        access_token = get_valid_access_token()
        email = td.get("user_email") or fetch_user_email(access_token)
        return {
            "ok": True,
            "connected": True,
            "user_email": email,
            "scope": td.get("scope", ""),
            "updated_at": td.get("updated_at", ""),
        }
    except Exception as e:
        return {
            "ok": False,
            "connected": False,
            "error": str(e),
            "auth_url": get_auth_url(),
        }


def main():
    parser = argparse.ArgumentParser(description="Nova Google Sheets & Drive Manager")
    parser.add_argument("--auth-url", action="store_true", help="In URL cấp quyền OAuth Google Sheets + Drive")
    parser.add_argument("--listen", type=int, default=0, help="Chạy cổng 8766 chờ nhận OAuth callback (giây)")
    parser.add_argument("--exchange", type=str, help="Đổi URL callback hoặc authorization code lấy token")
    parser.add_argument("--status", action="store_true", help="Kiểm tra trạng thái kết nối Google Sheets")
    parser.add_argument("--create-test", type=str, help="Tạo thử 1 file Google Sheet mới với tiêu đề chỉ định")
    args = parser.parse_args()

    if args.auth_url:
        print(get_auth_url())
    elif args.listen > 0:
        res = serve_oauth_callback(timeout_sec=args.listen)
        print(json.dumps(res, ensure_ascii=False))
    elif args.exchange:
        td = exchange_code(args.exchange)
        print(json.dumps({
            "ok": True,
            "user_email": td.get("user_email", ""),
            "has_refresh_token": bool(td.get("refresh_token")),
            "scope": td.get("scope", ""),
        }, ensure_ascii=False))
    elif args.status:
        print(json.dumps(get_status(), ensure_ascii=False))
    elif args.create_test:
        res = create_spreadsheet(
            title=args.create_test,
            tabs=[
                {
                    "name": "1. Tổng Quan & Mục Tiêu",
                    "rows": [
                        ["Hạng Mục", "Nội Dung", "Trạng Thái", "Cập Nhật Lúc"],
                        ["Khách hàng / Dự án", args.create_test, "Đang triển khai", datetime.now().strftime("%Y-%m-%d %H:%M")],
                    ],
                }
            ],
            share_anyone=True,
            share_role="writer",
        )
        print(json.dumps(res, ensure_ascii=False))
    else:
        print(json.dumps(get_status(), ensure_ascii=False))


if __name__ == "__main__":
    main()
