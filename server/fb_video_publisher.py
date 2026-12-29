"""
Module hỗ trợ đăng video tự động lên Fanpage Facebook (đặc biệt: Nova Agency Tuyển dụng).
Sử dụng Meta Graph API v21.0 qua endpoint graph-video.facebook.com.
Tự động lấy Page Access Token từ server/fb_seeding_pages.json.

Tính năng nâng cấp:
1. Deduplication Lock (Khóa chống đăng trùng lặp):
   - Quét mã băm video + tiêu đề + page_id trong server/fb_video_publisher_history.json.
   - Bỏ qua tự động nếu video hoặc tiêu đề đã được đăng trong 24h (hoặc dùng --force để ghi đè).
2. Chuẩn chống Flop (TUYỆT ĐỐI KHÔNG ĐĂNG LINK TRẦN):
   - Tự động phát hiện và bóc tách toàn bộ đường link (URL) ra khỏi thân bài viết (caption).
   - Tự động đăng đường link và thông tin liên hệ vào Bình luận đầu tiên (First Comment) qua API.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import mimetypes
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import httpx

GRAPH_API_VERSION = "v21.0"
GRAPH_VIDEO_URL = f"https://graph-video.facebook.com/{GRAPH_API_VERSION}"
GRAPH_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

SERVER_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SERVER_DIR / "fb_seeding_pages.json"
HISTORY_FILE = SERVER_DIR / "fb_video_publisher_history.json"
DEFAULT_PAGE_ID = ""

URL_REGEX = re.compile(r'(?:https?://|www\.)[^\s<>"\')]+', re.IGNORECASE)


def get_video_fingerprint(v_path: Path) -> str:
    """Tạo mã băm fingerprint nhanh cho video (SHA-256 từ kích thước + 1MB đầu + 1MB cuối)."""
    h = hashlib.sha256()
    size = v_path.stat().st_size
    h.update(str(size).encode())
    with open(v_path, "rb") as f:
        h.update(f.read(1024 * 1024))
        if size > 2 * 1024 * 1024:
            f.seek(max(0, size - 1024 * 1024))
            h.update(f.read(1024 * 1024))
    return h.hexdigest()


def load_history() -> List[Dict[str, Any]]:
    """Đọc lịch sử đăng video từ file JSON."""
    if not HISTORY_FILE.is_file():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[fb_video_publisher] Lỗi đọc history: {e}", file=sys.stderr)
        return []


def save_history(history: List[Dict[str, Any]]) -> None:
    """Lưu lịch sử đăng video (giữ tối đa 200 bản ghi gần nhất)."""
    try:
        trimmed = history[-200:]
        HISTORY_FILE.write_text(json.dumps(trimmed, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"[fb_video_publisher] Lỗi lưu history: {e}", file=sys.stderr)


def check_deduplication(
    v_path: Path,
    page_id: str,
    title: str = "",
    hash_window_hours: float = 24.0,
    title_window_minutes: float = 60.0,
) -> Optional[Dict[str, Any]]:
    """
    Kiểm tra xem video hoặc tiêu đề này đã được đăng gần đây hay chưa.
    Trả về dict của bài đã đăng nếu phát hiện trùng lặp, ngược lại trả về None.
    """
    history = load_history()
    if not history:
        return None

    v_fingerprint = get_video_fingerprint(v_path)
    now_ts = time.time()
    clean_title = title.strip().lower() if title else ""

    for item in reversed(history):
        if str(item.get("page_id")) != str(page_id):
            continue

        item_ts = item.get("timestamp", 0)
        age_seconds = now_ts - item_ts

        # 1. Trùng mã băm video trong vòng hash_window_hours
        if item.get("video_hash") == v_fingerprint:
            if age_seconds < (hash_window_hours * 3600):
                return item

        # 2. Trùng tiêu đề trong vòng title_window_minutes
        if clean_title and len(clean_title) >= 6:
            item_title = str(item.get("title", "")).strip().lower()
            if item_title and item_title == clean_title:
                if age_seconds < (title_window_minutes * 60):
                    return item

    return None


def sanitize_caption_and_extract_first_comment(
    description: str,
    custom_first_comment: Optional[str] = None,
    allow_links: bool = False,
) -> Tuple[str, Optional[str]]:
    """
    Khử sạch 100% đường link (URL) trần trong thân bài viết để tránh bóp reach Meta.
    Chuyển toàn bộ link sang First Comment (hoặc dùng custom_first_comment nếu có).
    """
    if allow_links or not description:
        return description, custom_first_comment

    found_urls = URL_REGEX.findall(description)
    if not found_urls:
        return description, custom_first_comment

    lines = description.split("\n")
    clean_lines = []
    extracted_link_lines = []

    for line in lines:
        if URL_REGEX.search(line):
            line_str = line.strip()
            extracted_link_lines.append(line_str)
            subbed = URL_REGEX.sub("", line).strip()
            residual = re.sub(r'^[^\w\s]+|[^\w\s]+$', '', subbed).strip()
            is_just_label = bool(re.match(r'^(facebook|website|fanpage|link|đường link|xem thêm|chi tiết|ứng tuyển|hồ sơ|form|đăng ký)?\s*[:\-\|]?\s*$', residual, re.IGNORECASE))
            if not is_just_label and len(residual) > 15:
                replaced = URL_REGEX.sub("(chi tiết tại bình luận đầu 👇)", line).strip()
                clean_lines.append(replaced)
        else:
            clean_lines.append(line)

    clean_desc = "\n".join(clean_lines).strip()
    clean_desc = re.sub(r'\n{3,}', '\n\n', clean_desc)
    clean_desc += "\n\n(Chi tiết liên hệ & đường link ứng tuyển xem tại bình luận đầu tiên bên dưới 👇)"

    if custom_first_comment and custom_first_comment.strip():
        final_comment = custom_first_comment.strip()
    else:
        final_comment = "📌 THÔNG TIN LIÊN HỆ & ĐƯỜNG LINK CHI TIẾT:\n" + "\n".join(extracted_link_lines)

    return clean_desc, final_comment


def get_page_credentials(page_ref: str = "") -> Tuple[Optional[str], Optional[str], Optional[str]]:
    ref = str(page_ref or "").strip()
    if not ref:
        return None, None, None
    pages = []
    if CONFIG_FILE.is_file():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
            pages = data.get("pages", []) if isinstance(data, dict) else data
        except (ValueError, OSError):
            return None, None, None
    matches = [p for p in pages if isinstance(p, dict) and p.get("enabled", True)
               and (str(p.get("id") or p.get("page_id") or "") == ref
                    or str(p.get("name") or "").casefold() == ref.casefold())]
    if len(matches) != 1:
        return None, None, None
    page = matches[0]
    page_id = str(page.get("id") or page.get("page_id") or "")
    token = page.get("access_token") or page.get("token")
    if not page_id or not token:
        return None, None, None
    return page_id, str(token), str(page.get("name") or page_id)



async def post_first_comment(
    page_id: str,
    page_token: str,
    video_id: str,
    comment_text: str,
    max_retries: int = 2,
) -> Optional[str]:
    """Tự động đăng bình luận đầu tiên dưới video qua Meta Graph API."""
    if not comment_text or not page_token or not video_id:
        return None

    # Danh sách target ID (thử video_id thuần hoặc page_id_video_id)
    target_ids = [video_id, f"{page_id}_{video_id}"]

    async with httpx.AsyncClient(timeout=30, trust_env=False) as client:
        for attempt in range(max_retries):
            # Nghỉ ngắn để Meta khởi tạo node đối tượng video
            await asyncio.sleep(3 + attempt * 3)
            for tid in target_ids:
                url = f"{GRAPH_URL}/{tid}/comments"
                try:
                    resp = await client.post(url, data={
                        "access_token": page_token,
                        "message": comment_text,
                    })
                    res_json = resp.json()
                    if resp.status_code == 200 and res_json.get("id"):
                        return str(res_json["id"])
                except Exception as e:
                    print(f"[fb_video_publisher] Lỗi thử post comment ({tid}): {e}", file=sys.stderr)
                    return None  # Timeout may occur after Meta accepted the comment.

    return None


async def publish_video_to_facebook(
    video_path: Union[str,Path], description: str = "", title: str = "",
    page_ref: str = DEFAULT_PAGE_ID, first_comment: Optional[str] = None,
    force: bool = False, allow_links: bool = False, timeout_seconds: int = 600,
) -> Dict[str, Any]:
    from publishing_safety import content_key,ledger,run_publish_async,verify_meta_async,finalize_receipt
    if force:
        return {"ok":False,"status":"rejected","error":"--force không được dùng để vượt khóa chống trùng; cần xác minh lịch sử trước khi tạo lần đăng mới."}
    page_id,token,_=get_page_credentials(page_ref)
    if not page_id or not token:return {"ok":False,"status":"failed","error":"Thiếu thông tin Fanpage hợp lệ."}
    try:key=content_key(page_id,[video_path])
    except (ValueError,OSError):return {"ok":False,"status":"failed","error":"Media không hợp lệ."}
    async def verify(result):
        checked=await verify_meta_async(result,token)
        if checked.get("ok"):
            return await asyncio.to_thread(finalize_receipt,checked)
        return checked
    return await run_publish_async(ledger(),key,lambda:_publish_video_to_facebook(
        video_path,description,title,page_ref,first_comment,force,allow_links,timeout_seconds),verify)


async def _publish_video_to_facebook(
    video_path: Union[str, Path],
    description: str = "",
    title: str = "",
    page_ref: str = DEFAULT_PAGE_ID,
    first_comment: Optional[str] = None,
    force: bool = False,
    allow_links: bool = False,
    timeout_seconds: int = 600,
) -> Dict[str, Any]:
    """
    Tải video lên Fanpage Facebook qua Meta Graph API với Deduplication Lock và No-Link Sanitization.
    Trả về dict kết quả: {ok, page_id, page_name, video_id, post_url, comment_id, already_published, error}.
    """
    v_path = Path(video_path).resolve()
    if not v_path.is_file():
        return {"ok": False, "error": f"Không tìm thấy file video: {video_path}"}

    page_id, page_token, page_name = get_page_credentials(page_ref)
    if not page_id or not page_token:
        return {"ok": False, "error": f"Không tìm thấy token hợp lệ cho Page: {page_ref}"}

    # 1. Deduplication Lock (Khóa chống đăng trùng lặp)
    if not force:
        dup = check_deduplication(v_path, page_id, title)
        if dup:
            return {
                "ok": True,
                "already_published": True,
                "page_id": page_id,
                "page_name": page_name,
                "video_id": dup.get("video_id"),
                "post_url": dup.get("post_url"),
                "comment_id": dup.get("comment_id"),
                "note": f"Bỏ qua: Video này hoặc tiêu đề tương tự vừa được đăng thành công lúc {dup.get('published_at')} (Video ID: {dup.get('video_id')}). Tránh đăng trùng lặp gây flop tương tác.",
            }

    # 2. Chuẩn hóa Caption & tách Link sang First Comment
    clean_desc, resolved_first_comment = sanitize_caption_and_extract_first_comment(
        description=description,
        custom_first_comment=first_comment,
        allow_links=allow_links,
    )

    mime_type = mimetypes.guess_type(str(v_path))[0] or "video/mp4"
    url = f"{GRAPH_VIDEO_URL}/{page_id}/videos"

    data: Dict[str, Any] = {
        "access_token": page_token,
    }
    if clean_desc:
        data["description"] = clean_desc.strip()
    if title:
        data["title"] = title.strip()

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds, trust_env=False) as client:
            with open(v_path, "rb") as f:
                files = {"source": (v_path.name, f, mime_type)}
                resp = await client.post(url, data=data, files=files)

            res_json = resp.json()
            if resp.status_code == 200 and res_json.get("id"):
                video_id = str(res_json["id"])
                post_url = f"https://www.facebook.com/{page_id}/videos/{video_id}"

                return {"ok":False,"status":"processing","video_id":video_id,"post_url":post_url,
                        "page_id":page_id,"page_name":page_name,"video_path":str(v_path),
                        "title":title,"first_comment":resolved_first_comment}

            err_msg = res_json.get("error", {}).get("message") or str(res_json)
            return {"ok": False, "status":"rejected" if resp.status_code in (400,401,403,404,422) else "uncertain", "error": f"Lỗi Meta Graph API ({resp.status_code}): {err_msg}"}

    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def finalize_published_receipt(receipt,page_token):
    from publishing_safety import ledger,followup_once
    db=ledger(); errors=[]
    if receipt.get("already_published"):
        return dict(receipt,ok=True,status="published",verified=True)
    def comment():
        if receipt.get("first_comment"):
            cid=asyncio.run(post_first_comment(receipt["page_id"],page_token,receipt["video_id"],receipt["first_comment"]))
            if not cid:raise RuntimeError("First comment was not confirmed")
    try:followup_once(db,receipt["page_id"]+":"+receipt["video_id"]+":comment",comment)
    except Exception:errors.append("first_comment_uncertain")
    def history():
        records=load_history()
        if any(r.get("video_id")==receipt["video_id"] and r.get("page_id")==receipt["page_id"] for r in records):return
        video=Path(receipt.get("video_path") or "")
        records.append(dict(receipt,video_hash=get_video_fingerprint(video) if video.is_file() else "",
                            published_at=datetime.now().isoformat(),timestamp=time.time()))
        save_history(records)
    history()
    return dict(receipt,ok=True,status="published",verified=True,followup_errors=errors)


def main():
    parser = argparse.ArgumentParser(description="Đăng video lên Fanpage Facebook (Có Deduplication Lock & First Comment)")
    parser.add_argument("--video", required=True, help="Đường dẫn file video .mp4")
    parser.add_argument("--description", "--message", "-m", default="", help="Nội dung caption bài viết")
    parser.add_argument("--title", "-t", default="", help="Tiêu đề video")
    parser.add_argument("--page", default=DEFAULT_PAGE_ID, help="ID hoặc tên Fanpage (mặc định: Nova Agency Tuyển dụng)")
    parser.add_argument("--first-comment", default=None, help="Nội dung bình luận đầu tiên (First Comment chứa link/CTA)")
    parser.add_argument("--force", action="store_true", help="Bỏ qua cơ chế kiểm tra trùng lặp (Deduplication Lock)")
    parser.add_argument("--allow-links", action="store_true", help="Cho phép giữ link trần trong bài (không khuyến khích)")
    args = parser.parse_args()

    res = asyncio.run(publish_video_to_facebook(
        video_path=args.video,
        description=args.description,
        title=args.title,
        page_ref=args.page,
        first_comment=args.first_comment,
        force=args.force,
        allow_links=args.allow_links,
    ))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    if not res.get("ok"):
        sys.exit(1)


if __name__ == "__main__":
    main()
