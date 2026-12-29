"""
Module: ig_publisher.py
Tự động hóa xuất bản nội dung lên Instagram Business / Creator qua Meta Graph API v21.0:
- Photo (ảnh đơn)
- Reels (video dọc 9:16, hỗ trợ Resumable Upload trực tiếp từ file MP4 local không cần hosting ngoài)
- Carousel (album nhiều ảnh/video)
- Story (ảnh hoặc video 9:16)

Nguồn tài khoản & Token:
- Tự động đọc từ `channel_accounts` (tài khoản Meta Page đã liên kết Instagram Professional trong `meta.ig_id`).
- Hỗ trợ truyền trực tiếp `ig_id`, `page_id`, `access_token` qua API hoặc CLI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
HISTORY_FILE = DATA_DIR / "ig_publish_history.json"
GRAPH_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
RUPLOAD_BASE = f"https://rupload.facebook.com/ig-api-upload/{GRAPH_VERSION}"

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def clean_caption_no_markdown(text: str) -> str:
    """Xóa sạch ký tự markdown (*, **, `) khỏi caption trước khi đăng Instagram."""
    s = str(text or "")
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    s = s.replace("**", "").replace("`", "")
    return s.strip()


def _load_history() -> List[Dict[str, Any]]:
    if HISTORY_FILE.exists():
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _save_history(items: List[Dict[str, Any]]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(items[-500:], ensure_ascii=False, indent=2), encoding="utf-8")


def _append_history(entry: Dict[str, Any]) -> None:
    items = _load_history()
    items.append(entry)
    _save_history(items)


def list_ig_accounts() -> List[Dict[str, Any]]:
    """Liệt kê toàn bộ tài khoản Instagram Business đã liên kết qua channel_accounts."""
    accounts: List[Dict[str, Any]] = []
    try:
        import channel_accounts
        rows = channel_accounts.list_accounts() or []
    except Exception:
        rows = []

    for row in rows:
        acc_id = str(row.get("id") or "")
        meta = row.get("meta") or {}
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {}
        ig_id = str(meta.get("ig_id") or "").strip()
        if not ig_id:
            continue
        tok_raw = ""
        try:
            import channel_accounts
            tok_raw = channel_accounts.get_token(acc_id) or ""
        except Exception:
            pass
        token = ""
        page_id = str(meta.get("page_id") or row.get("external_id") or "").strip()
        if tok_raw:
            try:
                tj = json.loads(tok_raw)
                token = str(tj.get("access_token") or tj.get("page_token") or "").strip()
                if not page_id:
                    page_id = str(tj.get("page_id") or "").strip()
            except Exception:
                token = tok_raw.strip()

        accounts.append({
            "account_id": acc_id,
            "name": str(row.get("name") or ""),
            "page_id": page_id,
            "ig_id": ig_id,
            "ig_username": str(meta.get("ig_username") or "").strip(),
            "has_token": bool(token),
            "access_token": token,
        })
    return accounts


def resolve_ig_account(
    ig_query: str = "",
    ig_id: str = "",
    access_token: str = "",
    page_id: str = "",
) -> Tuple[str, str, str, str]:
    """Trả về (ig_id, access_token, page_id, ig_username). Tự tra channel_accounts nếu thiếu."""
    if ig_id and access_token:
        return str(ig_id).strip(), str(access_token).strip(), str(page_id).strip(), ""

    accounts = list_ig_accounts()
    q = str(ig_query or ig_id or page_id or "").strip().lower().lstrip("@")
    for acc in accounts:
        if not acc.get("has_token"):
            continue
        if not q:
            return acc["ig_id"], acc["access_token"], acc["page_id"], acc["ig_username"]
        if q in (
            acc["ig_id"].lower(),
            acc["ig_username"].lower(),
            acc["page_id"].lower(),
            acc["account_id"].lower(),
            acc["name"].lower(),
        ):
            return acc["ig_id"], acc["access_token"], acc["page_id"], acc["ig_username"]

    if page_id and access_token:
        with httpx.Client(timeout=20) as client:
            r = client.get(
                f"{GRAPH_BASE}/{page_id}",
                params={"fields": "instagram_business_account{id,username}", "access_token": access_token},
            )
            d = r.json()
            ig = d.get("instagram_business_account") or {}
            if ig.get("id"):
                return str(ig["id"]), access_token, str(page_id), str(ig.get("username") or "")

    raise RuntimeError(
        "Chưa tìm thấy tài khoản Instagram Business có token hợp lệ. "
        "Hãy kết nối Facebook Page có gắn Instagram chuyên nghiệp trên trang Kết nối."
    )


def _is_http_url(path_or_url: str) -> bool:
    s = str(path_or_url or "").strip().lower()
    return s.startswith("http://") or s.startswith("https://")


def _stage_local_image_via_fb_page(
    image_path: Path,
    page_id: str,
    access_token: str,
) -> str:
    """Upload ảnh local dưới dạng chưa xuất bản lên Facebook Page liên kết để lấy Meta CDN URL cho Instagram."""
    if not page_id:
        raise RuntimeError(
            "Instagram Graph API cần image_url công khai hoặc page_id của Trang Facebook liên kết để tải ảnh tạm."
        )
    with httpx.Client(timeout=60) as client:
        with image_path.open("rb") as f:
            r = client.post(
                f"{GRAPH_BASE}/{page_id}/photos",
                data={"published": "false", "temporary": "true", "access_token": access_token},
                files={"source": (image_path.name, f, "image/jpeg")},
            )
        d = r.json()
        if d.get("error") or not d.get("id"):
            raise RuntimeError(f"Không stage được ảnh tạm lên Page {page_id}: {d}")
        photo_id = str(d["id"])
        r2 = client.get(
            f"{GRAPH_BASE}/{photo_id}",
            params={"fields": "images,webp_images", "access_token": access_token},
        )
        d2 = r2.json()
        imgs = d2.get("images") or d2.get("webp_images") or []
        if not imgs:
            raise RuntimeError(f"Không lấy được CDN URL từ ảnh tạm {photo_id}: {d2}")
        return str(imgs[0]["source"])


def _resolve_image_url(image_path_or_url: str, page_id: str, access_token: str) -> str:
    if _is_http_url(image_path_or_url):
        return str(image_path_or_url).strip()
    p = Path(image_path_or_url)
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp ảnh: {image_path_or_url}")
    return _stage_local_image_via_fb_page(p, page_id, access_token)


def _wait_container_finished(
    client: httpx.Client,
    container_id: str,
    access_token: str,
    timeout_sec: int = 180,
) -> Tuple[bool, Dict[str, Any]]:
    deadline = time.time() + timeout_sec
    last_data: Dict[str, Any] = {}
    while time.time() < deadline:
        r = client.get(
            f"{GRAPH_BASE}/{container_id}",
            params={"fields": "status_code,status", "access_token": access_token},
        )
        last_data = r.json()
        code = str(last_data.get("status_code") or "").upper()
        if code in ("FINISHED", "PUBLISHED"):
            return True, last_data
        if code in ("ERROR", "EXPIRED"):
            return False, last_data
        time.sleep(3)
    return False, {"status_code": "TIMEOUT", "last": last_data}


def _publish_container(
    client: httpx.Client,
    ig_id: str,
    creation_id: str,
    access_token: str,
) -> Dict[str, Any]:
    r = client.post(
        f"{GRAPH_BASE}/{ig_id}/media_publish",
        data={"creation_id": creation_id, "access_token": access_token},
    )
    d = r.json()
    if d.get("error") or not d.get("id"):
        return {"ok": False, "error": d.get("error") or d}
    media_id = str(d["id"])
    permalink = ""
    try:
        pr = client.get(
            f"{GRAPH_BASE}/{media_id}",
            params={"fields": "id,permalink", "access_token": access_token},
        )
        permalink = str((pr.json() or {}).get("permalink") or "")
    except Exception:
        pass
    return {"ok": True, "media_id": media_id, "permalink": permalink}


def publish_photo(
    image_path_or_url: str,
    caption: str = "",
    ig_query: str = "",
    ig_id: str = "",
    access_token: str = "",
    page_id: str = "",
) -> Dict[str, Any]:
    """Đăng bài ảnh đơn lên Instagram."""
    resolved_ig, tok, resolved_page, username = resolve_ig_account(ig_query, ig_id, access_token, page_id)
    img_url = _resolve_image_url(image_path_or_url, resolved_page, tok)
    clean_cap = clean_caption_no_markdown(caption)

    with httpx.Client(timeout=60) as client:
        cr = client.post(
            f"{GRAPH_BASE}/{resolved_ig}/media",
            data={"image_url": img_url, "caption": clean_cap, "access_token": tok},
        ).json()
        cid = str(cr.get("id") or "")
        if not cid:
            return {"ok": False, "step": "create_container", "error": cr.get("error") or cr}

        ok_wait, wait_info = _wait_container_finished(client, cid, tok, timeout_sec=60)
        if not ok_wait:
            return {"ok": False, "step": "container_status", "container_id": cid, "error": wait_info}

        pub = _publish_container(client, resolved_ig, cid, tok)
        if pub.get("ok"):
            _append_history({
                "type": "photo",
                "ig_id": resolved_ig,
                "ig_username": username,
                "media_id": pub["media_id"],
                "permalink": pub.get("permalink", ""),
                "caption_preview": clean_cap[:120],
                "published_at": datetime.now(timezone.utc).isoformat(),
            })
        return pub


def publish_reel(
    video_path_or_url: str,
    caption: str = "",
    share_to_feed: bool = True,
    cover_url: str = "",
    ig_query: str = "",
    ig_id: str = "",
    access_token: str = "",
    page_id: str = "",
) -> Dict[str, Any]:
    """Đăng Reels lên Instagram (hỗ trợ cả URL public lẫn file MP4 local qua Resumable Upload)."""
    resolved_ig, tok, resolved_page, username = resolve_ig_account(ig_query, ig_id, access_token, page_id)
    clean_cap = clean_caption_no_markdown(caption)
    is_url = _is_http_url(video_path_or_url)

    payload: Dict[str, Any] = {
        "media_type": "REELS",
        "caption": clean_cap,
        "share_to_feed": "true" if share_to_feed else "false",
        "access_token": tok,
    }
    if cover_url:
        payload["cover_url"] = _resolve_image_url(cover_url, resolved_page, tok)

    with httpx.Client(timeout=180) as client:
        if is_url:
            payload["video_url"] = str(video_path_or_url).strip()
            cr = client.post(f"{GRAPH_BASE}/{resolved_ig}/media", data=payload).json()
            cid = str(cr.get("id") or "")
            if not cid:
                return {"ok": False, "step": "create_reel_container", "error": cr.get("error") or cr}
        else:
            vp = Path(video_path_or_url)
            if not vp.exists():
                return {"ok": False, "error": f"Không tìm thấy tệp video: {video_path_or_url}"}
            payload["upload_type"] = "resumable"
            cr = client.post(f"{GRAPH_BASE}/{resolved_ig}/media", data=payload).json()
            cid = str(cr.get("id") or "")
            upload_uri = str(cr.get("uri") or f"{RUPLOAD_BASE}/{cid}")
            if not cid:
                return {"ok": False, "step": "create_resumable_container", "error": cr.get("error") or cr}

            video_bytes = vp.read_bytes()
            up_resp = client.post(
                upload_uri,
                content=video_bytes,
                headers={
                    "Authorization": f"OAuth {tok}",
                    "offset": "0",
                    "file_size": str(len(video_bytes)),
                },
            )
            up_json = up_resp.json() if up_resp.text.strip() else {}
            if up_resp.status_code >= 400 or up_json.get("error") or not up_json.get("success", True):
                return {"ok": False, "step": "rupload_video", "status": up_resp.status_code, "error": up_json}

        ok_wait, wait_info = _wait_container_finished(client, cid, tok, timeout_sec=240)
        if not ok_wait:
            return {"ok": False, "step": "container_status", "container_id": cid, "error": wait_info}

        pub = _publish_container(client, resolved_ig, cid, tok)
        if pub.get("ok"):
            _append_history({
                "type": "reel",
                "ig_id": resolved_ig,
                "ig_username": username,
                "media_id": pub["media_id"],
                "permalink": pub.get("permalink", ""),
                "caption_preview": clean_cap[:120],
                "published_at": datetime.now(timezone.utc).isoformat(),
            })
        return pub


def publish_story(
    media_path_or_url: str,
    is_video: bool = False,
    ig_query: str = "",
    ig_id: str = "",
    access_token: str = "",
    page_id: str = "",
) -> Dict[str, Any]:
    """Đăng Story ảnh hoặc video lên Instagram."""
    resolved_ig, tok, resolved_page, username = resolve_ig_account(ig_query, ig_id, access_token, page_id)
    is_url = _is_http_url(media_path_or_url)

    with httpx.Client(timeout=180) as client:
        if is_video:
            data: Dict[str, Any] = {"media_type": "STORIES", "access_token": tok}
            if is_url:
                data["video_url"] = str(media_path_or_url).strip()
                cr = client.post(f"{GRAPH_BASE}/{resolved_ig}/media", data=data).json()
                cid = str(cr.get("id") or "")
            else:
                vp = Path(media_path_or_url)
                if not vp.exists():
                    return {"ok": False, "error": f"Không tìm thấy tệp video Story: {media_path_or_url}"}
                data["upload_type"] = "resumable"
                cr = client.post(f"{GRAPH_BASE}/{resolved_ig}/media", data=data).json()
                cid = str(cr.get("id") or "")
                upload_uri = str(cr.get("uri") or f"{RUPLOAD_BASE}/{cid}")
                if not cid:
                    return {"ok": False, "step": "create_story_container", "error": cr.get("error") or cr}
                vb = vp.read_bytes()
                up = client.post(
                    upload_uri,
                    content=vb,
                    headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(vb))},
                )
                if up.status_code >= 400:
                    return {"ok": False, "step": "rupload_story", "error": up.text}
        else:
            img_url = _resolve_image_url(media_path_or_url, resolved_page, tok)
            cr = client.post(
                f"{GRAPH_BASE}/{resolved_ig}/media",
                data={"media_type": "STORIES", "image_url": img_url, "access_token": tok},
            ).json()
            cid = str(cr.get("id") or "")

        if not cid:
            return {"ok": False, "step": "create_story_container", "error": cr.get("error") or cr}

        ok_wait, wait_info = _wait_container_finished(client, cid, tok, timeout_sec=180)
        if not ok_wait:
            return {"ok": False, "step": "container_status", "container_id": cid, "error": wait_info}

        pub = _publish_container(client, resolved_ig, cid, tok)
        if pub.get("ok"):
            _append_history({
                "type": "story",
                "ig_id": resolved_ig,
                "ig_username": username,
                "media_id": pub["media_id"],
                "permalink": pub.get("permalink", ""),
                "published_at": datetime.now(timezone.utc).isoformat(),
            })
        return pub


def publish_carousel(
    image_paths_or_urls: List[str],
    caption: str = "",
    ig_query: str = "",
    ig_id: str = "",
    access_token: str = "",
    page_id: str = "",
) -> Dict[str, Any]:
    """Đăng bài Carousel nhiều ảnh (2-10 ảnh) lên Instagram."""
    if len(image_paths_or_urls) < 2 or len(image_paths_or_urls) > 10:
        return {"ok": False, "error": "Carousel Instagram cần từ 2 đến 10 ảnh."}

    resolved_ig, tok, resolved_page, username = resolve_ig_account(ig_query, ig_id, access_token, page_id)
    clean_cap = clean_caption_no_markdown(caption)
    child_ids: List[str] = []

    with httpx.Client(timeout=90) as client:
        for item in image_paths_or_urls:
            img_url = _resolve_image_url(item, resolved_page, tok)
            cr = client.post(
                f"{GRAPH_BASE}/{resolved_ig}/media",
                data={"image_url": img_url, "is_carousel_item": "true", "access_token": tok},
            ).json()
            cid = str(cr.get("id") or "")
            if not cid:
                return {"ok": False, "step": "create_carousel_item", "item": item, "error": cr.get("error") or cr}
            child_ids.append(cid)

        parent_r = client.post(
            f"{GRAPH_BASE}/{resolved_ig}/media",
            data={
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": clean_cap,
                "access_token": tok,
            },
        ).json()
        parent_id = str(parent_r.get("id") or "")
        if not parent_id:
            return {"ok": False, "step": "create_carousel_parent", "error": parent_r.get("error") or parent_r}

        ok_wait, wait_info = _wait_container_finished(client, parent_id, tok, timeout_sec=120)
        if not ok_wait:
            return {"ok": False, "step": "container_status", "container_id": parent_id, "error": wait_info}

        pub = _publish_container(client, resolved_ig, parent_id, tok)
        if pub.get("ok"):
            _append_history({
                "type": "carousel",
                "ig_id": resolved_ig,
                "ig_username": username,
                "media_id": pub["media_id"],
                "permalink": pub.get("permalink", ""),
                "caption_preview": clean_cap[:120],
                "published_at": datetime.now(timezone.utc).isoformat(),
            })
        return pub


def main() -> int:
    parser = argparse.ArgumentParser(description="Instagram Graph API Publisher (Photo, Reels, Story, Carousel)")
    parser.add_argument("--list", action="store_true", help="Liệt kê tài khoản Instagram Business đã kết nối")
    parser.add_argument("--ig", type=str, default="", help="IG ID, username hoặc Page ID")
    parser.add_argument("--photo", type=str, default="", help="Đường dẫn hoặc URL ảnh để đăng")
    parser.add_argument("--reel", type=str, default="", help="Đường dẫn hoặc URL video để đăng Reels")
    parser.add_argument("--story", type=str, default="", help="Đường dẫn hoặc URL media để đăng Story")
    parser.add_argument("--story-video", action="store_true", help="Đánh dấu Story là video")
    parser.add_argument("--carousel", nargs="+", default=[], help="Danh sách 2-10 ảnh để đăng Carousel")
    parser.add_argument("--caption", type=str, default="", help="Nội dung caption")
    args = parser.parse_args()

    if args.list:
        accs = list_ig_accounts()
        safe = [
            {
                "account_id": a["account_id"],
                "name": a["name"],
                "page_id": a["page_id"],
                "ig_id": a["ig_id"],
                "ig_username": a["ig_username"],
                "has_token": a["has_token"],
            }
            for a in accs
        ]
        print(json.dumps({"ok": True, "count": len(safe), "accounts": safe}, ensure_ascii=False, indent=2))
        return 0

    if args.photo:
        res = publish_photo(args.photo, caption=args.caption, ig_query=args.ig)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.reel:
        res = publish_reel(args.reel, caption=args.caption, ig_query=args.ig)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.story:
        res = publish_story(args.story, is_video=args.story_video, ig_query=args.ig)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.carousel:
        res = publish_carousel(args.carousel, caption=args.caption, ig_query=args.ig)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
