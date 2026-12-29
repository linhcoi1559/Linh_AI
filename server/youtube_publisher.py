"""
Module: youtube_publisher.py
Quản lý xác thực OAuth 2.0, thiết lập thương hiệu kênh (Branding) và tải video lên YouTube (Shorts & 16:9)
qua YouTube Data API v3 (Resumable Upload).

Tương thích ngược 100% với:
- server/youtube_shorts_sync.py
- server/youtube_longform_news_producer.py
- server/youtube_organic_growth_tracker.py
- server/chief_editor_audit.py
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
SCRIPTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "Javis" / "scripts"
MEMORY_DIR = ROOT_DIR / "system" / "memory"

CHANNELS_FILE_PRIMARY = SCRIPTS_DIR / "youtube_channels.json"
CHANNELS_FILE_FALLBACK = DATA_DIR / "youtube_channels.json"

CLIENT_SECRET_CANDIDATES = [
    SCRIPTS_DIR / "youtube_client_secret.json",
    DATA_DIR / "youtube_client_secret.json",
    MEMORY_DIR / "youtube_client_secret.json",
]

DEFAULT_REDIRECT_PORT = 8765
DEFAULT_REDIRECT_URI = f"http://localhost:{DEFAULT_REDIRECT_PORT}"

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/userinfo.email",
]

OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
YT_API_BASE = "https://www.googleapis.com/youtube/v3"
YT_UPLOAD_BASE = "https://www.googleapis.com/upload/youtube/v3"


def _find_channels_file() -> Path:
    if CHANNELS_FILE_PRIMARY.exists():
        return CHANNELS_FILE_PRIMARY
    if CHANNELS_FILE_FALLBACK.exists():
        return CHANNELS_FILE_FALLBACK
    return CHANNELS_FILE_PRIMARY


def load_channels() -> Dict[str, Any]:
    """Đọc danh sách kênh YouTube đã kết nối từ youtube_channels.json."""
    for p in (CHANNELS_FILE_PRIMARY, CHANNELS_FILE_FALLBACK):
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    return {}


def save_channels(data: Dict[str, Any]) -> None:
    """Lưu danh sách kênh YouTube xuống youtube_channels.json."""
    target = _find_channels_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_client_secret() -> Tuple[str, str, str]:
    """Đọc client_id, client_secret, redirect_uri từ file client_secret hoặc biến môi trường."""
    env_cid = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    env_csec = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    env_ruri = os.environ.get("YOUTUBE_REDIRECT_URI", "").strip()
    if env_cid and env_csec:
        return env_cid, env_csec, env_ruri or DEFAULT_REDIRECT_URI

    for p in CLIENT_SECRET_CANDIDATES:
        if p.exists():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                cfg = raw.get("installed") or raw.get("web") or raw
                cid = str(cfg.get("client_id") or "").strip()
                csec = str(cfg.get("client_secret") or "").strip()
                uris = cfg.get("redirect_uris") or []
                ruri = str(uris[0]).strip() if uris else DEFAULT_REDIRECT_URI
                if ruri == "http://localhost":
                    ruri = DEFAULT_REDIRECT_URI
                if cid and csec:
                    return cid, csec, ruri
            except Exception:
                continue

    raise FileNotFoundError(
        "Chưa tìm thấy youtube_client_secret.json (tại brains/Brain Default/Javis/scripts/ hoặc data/) "
        "và chưa cấu hình YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET."
    )


def get_auth_url(redirect_uri: str = "") -> str:
    """Tạo URL xác thực OAuth 2.0 để chủ kênh đăng nhập Google và cấp quyền YouTube."""
    client_id, _, default_ruri = _load_client_secret()
    ruri = redirect_uri or default_ruri
    params = {
        "client_id": client_id,
        "redirect_uri": ruri,
        "response_type": "code",
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "prompt": "consent select_account",
    }
    return f"{OAUTH_AUTH_URL}?{urllib.parse.urlencode(params)}"


def _extract_code_and_redirect(code_or_url: str, default_ruri: str) -> Tuple[str, str]:
    raw = str(code_or_url or "").strip()
    if raw.startswith("http://") or raw.startswith("https://"):
        parsed = urllib.parse.urlparse(raw)
        qs = urllib.parse.parse_qs(parsed.query)
        code = (qs.get("code") or [""])[0].strip()
        if not code:
            raise ValueError("URL không chứa tham số ?code= hợp lệ.")
        ruri = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/") or default_ruri
        if parsed.netloc.startswith("localhost") and not parsed.port:
            ruri = default_ruri
        return code, ruri
    return raw, default_ruri


def _http_json(url: str, method: str = "GET", data: Optional[bytes] = None,
               headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Dict[str, Any]:
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_body)
        except Exception:
            err_json = {"raw": err_body}
        raise RuntimeError(f"HTTP {e.code} tại {url}: {json.dumps(err_json, ensure_ascii=False)}") from e


def exchange_code(code_or_url: str, redirect_uri: str = "") -> Dict[str, Any]:
    """Đổi OAuth code (hoặc redirect URL) lấy token, đọc thông tin kênh và lưu vào youtube_channels.json."""
    client_id, client_secret, default_ruri = _load_client_secret()
    code, ruri = _extract_code_and_redirect(code_or_url, redirect_uri or default_ruri)

    payload = urllib.parse.urlencode({
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": ruri,
        "grant_type": "authorization_code",
    }).encode("utf-8")
    token_data = _http_json(
        OAUTH_TOKEN_URL,
        method="POST",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    access_token = str(token_data.get("access_token") or "")
    if not access_token:
        raise RuntimeError(f"Không nhận được access_token từ Google: {token_data}")

    expires_in = int(token_data.get("expires_in") or 3600)
    token_data["expires_at"] = int(time.time()) + expires_in - 60

    ch_resp = _http_json(
        f"{YT_API_BASE}/channels?part=snippet,contentDetails,statistics,brandingSettings&mine=true",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    items = ch_resp.get("items") or []
    if not items:
        return {"ok": False, "reason": "no_youtube_channel_on_account", "token": token_data, "channel": {}}

    ch = items[0]
    sn = ch.get("snippet") or {}
    cid = str(ch.get("id") or "")
    ch_info = {
        "id": cid,
        "title": sn.get("title") or "",
        "description": sn.get("description") or "",
        "customUrl": sn.get("customUrl") or "",
        "publishedAt": sn.get("publishedAt") or "",
        "statistics": ch.get("statistics") or {},
    }

    channels = load_channels()
    old_entry = channels.get(cid) or {}
    if not token_data.get("refresh_token") and (old_entry.get("token") or {}).get("refresh_token"):
        token_data["refresh_token"] = old_entry["token"]["refresh_token"]

    channels[cid] = {
        "channel": ch_info,
        "token": token_data,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    save_channels(channels)
    return {"ok": True, "channel": ch_info, "token": token_data}


def _resolve_channel_entry(channel_query: str) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    channels = load_channels()
    if not channels:
        raise RuntimeError("Chưa có kênh YouTube nào được kết nối trong youtube_channels.json.")

    q = str(channel_query or "").strip()
    if not q:
        cid = next(iter(channels.keys()))
        return cid, channels[cid], channels

    if q in channels:
        return q, channels[q], channels

    ql = q.lower()
    for cid, entry in channels.items():
        ch = entry.get("channel") or {}
        if ql in str(ch.get("title") or "").lower() or ql in str(ch.get("customUrl") or "").lower():
            return cid, entry, channels

    raise RuntimeError(f"Không tìm thấy kênh YouTube khớp '{channel_query}' trong youtube_channels.json.")


def get_valid_access_token(channel_query: str) -> str:
    """Lấy access_token còn hạn cho kênh; tự động refresh bằng refresh_token nếu đã hết hạn."""
    cid, entry, channels = _resolve_channel_entry(channel_query)
    tok = entry.get("token") or {}
    access_token = str(tok.get("access_token") or "")
    expires_at = float(tok.get("expires_at") or 0)

    if access_token and time.time() < expires_at:
        return access_token

    refresh_token = str(tok.get("refresh_token") or "").strip()
    if not refresh_token:
        if access_token:
            return access_token
        raise RuntimeError(f"Kênh {cid} thiếu refresh_token, cần xác thực OAuth lại.")

    client_id, client_secret, _ = _load_client_secret()
    payload = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")

    refreshed = _http_json(
        OAUTH_TOKEN_URL,
        method="POST",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    new_tok = str(refreshed.get("access_token") or "")
    if not new_tok:
        raise RuntimeError(f"Không refresh được token cho kênh {cid}: {refreshed}")

    tok["access_token"] = new_tok
    tok["expires_at"] = int(time.time()) + int(refreshed.get("expires_in") or 3600) - 60
    if refreshed.get("scope"):
        tok["scope"] = refreshed["scope"]
    entry["token"] = tok
    entry["updated_at"] = datetime.now(timezone.utc).isoformat()
    channels[cid] = entry
    save_channels(channels)
    return new_tok


def _upload_binary(url: str, file_path: Path, access_token: str, mime_type: str,
                   method: str = "POST", extra_headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    data = file_path.read_bytes()
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": mime_type,
        "Content-Length": str(len(data)),
    }
    if extra_headers:
        headers.update(extra_headers)
    return _http_json(url, method=method, data=data, headers=headers, timeout=120)


def setup_channel_branding(
    channel_query: str,
    description: str = "",
    keywords: str = "",
    banner_path: str = "",
    watermark_path: str = "",
) -> Dict[str, Any]:
    """Cập nhật mô tả SEO, từ khóa kênh, banner và watermark trên YouTube Data API v3."""
    cid, _, _ = _resolve_channel_entry(channel_query)
    token = get_valid_access_token(cid)
    result: Dict[str, Any] = {"ok": True, "channel_id": cid, "steps": {}}

    banner_ext_url = ""
    if banner_path and Path(banner_path).exists():
        bp = Path(banner_path)
        mime = "image/png" if bp.suffix.lower() == ".png" else "image/jpeg"
        try:
            b_res = _upload_binary(
                f"{YT_UPLOAD_BASE}/channelBanners/insert?uploadType=media",
                bp,
                token,
                mime,
            )
            banner_ext_url = str(b_res.get("url") or "")
            result["steps"]["banner_upload"] = {"ok": bool(banner_ext_url), "url": banner_ext_url}
        except Exception as e:
            result["steps"]["banner_upload"] = {"ok": False, "error": str(e)}

    if description or keywords or banner_ext_url:
        try:
            ch_cur = _http_json(
                f"{YT_API_BASE}/channels?part=brandingSettings&id={urllib.parse.quote(cid)}",
                headers={"Authorization": f"Bearer {token}"},
            )
            items = ch_cur.get("items") or []
            bs = (items[0].get("brandingSettings") or {}) if items else {}
            ch_bs = bs.get("channel") or {}
            img_bs = bs.get("image") or {}

            if description:
                ch_bs["description"] = description
            if keywords:
                ch_bs["keywords"] = keywords
            if banner_ext_url:
                img_bs["bannerExternalUrl"] = banner_ext_url

            body = json.dumps({
                "id": cid,
                "brandingSettings": {
                    "channel": ch_bs,
                    "image": img_bs,
                },
            }).encode("utf-8")
            upd = _http_json(
                f"{YT_API_BASE}/channels?part=brandingSettings",
                method="PUT",
                data=body,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            )
            result["steps"]["branding_update"] = {"ok": bool(upd.get("id"))}
        except Exception as e:
            result["steps"]["branding_update"] = {"ok": False, "error": str(e)}

    if watermark_path and Path(watermark_path).exists():
        wp = Path(watermark_path)
        mime = "image/png" if wp.suffix.lower() == ".png" else "image/jpeg"
        try:
            wm_meta = json.dumps({
                "timing": {"type": "offsetFromStart", "offsetMs": "3000"},
                "position": {"type": "corner", "cornerPosition": "bottomRight"},
            }).encode("utf-8")
            boundary = f"----NovaYTWatermark{int(time.time() * 1000)}"
            img_bytes = wp.read_bytes()
            multipart = (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode("utf-8")
                + wm_meta
                + f"\r\n--{boundary}\r\nContent-Type: {mime}\r\n\r\n".encode("utf-8")
                + img_bytes
                + f"\r\n--{boundary}--\r\n".encode("utf-8")
            )
            req = urllib.request.Request(
                f"{YT_UPLOAD_BASE}/watermarks/set?channelId={urllib.parse.quote(cid)}&uploadType=multipart",
                data=multipart,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": f"multipart/related; boundary={boundary}",
                    "Content-Length": str(len(multipart)),
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                result["steps"]["watermark"] = {"ok": resp.status in (200, 204)}
        except Exception as e:
            result["steps"]["watermark"] = {"ok": False, "error": str(e)}

    return result


def upload_video(
    video_path: str,
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    privacy: str = "public",
    category_id: str = "25",
    channel_query: str = "",
    made_for_kids: bool = False,
    chunk_size: int = 8 * 1024 * 1024,
) -> Dict[str, Any]:
    """Tải video (Shorts hoặc 16:9) lên YouTube bằng Resumable Upload API v3."""
    vp = Path(video_path)
    if not vp.exists():
        return {"ok": False, "error": f"Không tìm thấy tệp video: {video_path}"}

    cid, _, _ = _resolve_channel_entry(channel_query)
    token = get_valid_access_token(cid)
    file_size = vp.stat().st_size

    clean_title = str(title or vp.stem).strip()[:100]
    clean_tags = [str(t).strip().lstrip("#") for t in (tags or []) if str(t).strip()][:30]
    metadata = {
        "snippet": {
            "title": clean_title,
            "description": str(description or "").strip()[:5000],
            "tags": clean_tags,
            "categoryId": str(category_id or "25"),
            "defaultLanguage": "vi",
        },
        "status": {
            "privacyStatus": privacy if privacy in ("public", "unlisted", "private") else "public",
            "selfDeclaredMadeForKids": bool(made_for_kids),
        },
    }

    init_body = json.dumps(metadata, ensure_ascii=False).encode("utf-8")
    init_req = urllib.request.Request(
        f"{YT_UPLOAD_BASE}/videos?uploadType=resumable&part=snippet,status",
        data=init_body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/*",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(init_req, timeout=30) as resp:
            upload_url = resp.headers.get("Location") or ""
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return {"ok": False, "error": f"Khởi tạo upload thất bại HTTP {e.code}: {err_body}"}

    if not upload_url:
        return {"ok": False, "error": "YouTube không trả về Location resumable upload URL."}

    offset = 0
    uploaded_resp: Dict[str, Any] = {}
    with vp.open("rb") as f:
        while offset < file_size:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            end = offset + len(chunk) - 1
            put_req = urllib.request.Request(
                upload_url,
                data=chunk,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "video/*",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end}/{file_size}",
                },
                method="PUT",
            )
            try:
                with urllib.request.urlopen(put_req, timeout=180) as resp:
                    body = resp.read().decode("utf-8", errors="replace")
                    if body.strip():
                        uploaded_resp = json.loads(body)
                    offset = end + 1
            except urllib.error.HTTPError as e:
                if e.code == 308:
                    rng = e.headers.get("Range") or ""
                    if "-" in rng:
                        offset = int(rng.split("-")[-1]) + 1
                        f.seek(offset)
                    else:
                        offset = end + 1
                    continue
                err_body = e.read().decode("utf-8", errors="replace")
                return {"ok": False, "error": f"Upload chunk lỗi HTTP {e.code}: {err_body}"}

    vid = str(uploaded_resp.get("id") or "")
    if not vid:
        return {"ok": False, "error": f"Upload hoàn tất nhưng không có video_id: {uploaded_resp}"}

    return {
        "ok": True,
        "channel_id": cid,
        "video_id": vid,
        "url": f"https://www.youtube.com/watch?v={vid}",
        "shorts_url": f"https://www.youtube.com/shorts/{vid}",
        "title": clean_title,
        "privacy": metadata["status"]["privacyStatus"],
    }


def listen_oauth_callback(port: int = DEFAULT_REDIRECT_PORT, timeout_sec: int = 180) -> Dict[str, Any]:
    """Mở local HTTP server lắng nghe callback OAuth 2.0 và tự động đổi code lấy token."""
    result_box: Dict[str, Any] = {}
    done_ev = threading.Event()
    ruri = f"http://localhost:{port}"

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            code = (qs.get("code") or [""])[0].strip()
            err = (qs.get("error") or [""])[0].strip()
            if code:
                try:
                    result_box["res"] = exchange_code(code, redirect_uri=ruri)
                    msg = "Ket noi YouTube thanh cong! Anh co the dong tab nay."
                except Exception as exc:
                    result_box["res"] = {"ok": False, "error": str(exc)}
                    msg = f"Loi doi token: {exc}"
            else:
                result_box["res"] = {"ok": False, "error": err or "missing_code"}
                msg = f"Xac thuc khong thanh cong: {err}"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode("utf-8"))
            done_ev.set()

        def log_message(self, format, *args):
            return

    srv = http.server.HTTPServer(("127.0.0.1", port), _Handler)
    srv.timeout = 1.0
    deadline = time.time() + timeout_sec
    try:
        while not done_ev.is_set() and time.time() < deadline:
            srv.handle_request()
    finally:
        srv.server_close()

    return result_box.get("res") or {"ok": False, "error": "oauth_timeout"}


def main() -> int:
    parser = argparse.ArgumentParser(description="YouTube Publisher (OAuth 2.0 & Resumable Upload v3)")
    parser.add_argument("--list", action="store_true", help="Liệt kê các kênh YouTube đã kết nối")
    parser.add_argument("--auth-url", action="store_true", help="In URL đăng nhập Google OAuth 2.0")
    parser.add_argument("--listen", action="store_true", help="Mở cổng localhost:8765 chờ callback OAuth")
    parser.add_argument("--exchange", type=str, default="", help="Đổi code hoặc redirect URL lấy token")
    parser.add_argument("--upload", type=str, default="", help="Đường dẫn file video cần tải lên")
    parser.add_argument("--title", type=str, default="", help="Tiêu đề video")
    parser.add_argument("--description", type=str, default="", help="Mô tả video")
    parser.add_argument("--tags", type=str, default="", help="Danh sách tags cách nhau bởi dấu phẩy")
    parser.add_argument("--channel", type=str, default="", help="Channel ID hoặc tên kênh")
    parser.add_argument("--privacy", type=str, default="public", choices=["public", "unlisted", "private"])
    parser.add_argument("--category", type=str, default="25", help="Category ID (mặc định 25 = News & Politics)")
    args = parser.parse_args()

    if args.list:
        chs = load_channels()
        out = [
            {
                "id": cid,
                "title": (v.get("channel") or {}).get("title"),
                "customUrl": (v.get("channel") or {}).get("customUrl"),
                "has_refresh_token": bool((v.get("token") or {}).get("refresh_token")),
            }
            for cid, v in chs.items()
        ]
        print(json.dumps({"ok": True, "count": len(out), "channels": out}, ensure_ascii=False, indent=2))
        return 0

    if args.auth_url:
        print(get_auth_url())
        return 0

    if args.listen:
        print("Mở URL sau trên trình duyệt để cấp quyền YouTube:")
        print(get_auth_url())
        res = listen_oauth_callback()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.exchange:
        res = exchange_code(args.exchange)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.upload:
        tag_list = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []
        res = upload_video(
            video_path=args.upload,
            title=args.title or Path(args.upload).stem,
            description=args.description,
            tags=tag_list,
            privacy=args.privacy,
            category_id=args.category,
            channel_query=args.channel,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
