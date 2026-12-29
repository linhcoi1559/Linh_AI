"""
Module quét và tải về toàn bộ ảnh mẫu hoa do nhân sự sale người thật gửi cho khách.
- Tự động phân tích hội thoại trên Fanpage Linh Florist qua Meta Graph API v21.0.
- Loại trừ các tin nhắn và ảnh tự động do Bot bắn ra.
- Lọc trùng bằng mã băm MD5 và dung lượng file: chỉ lưu trữ ảnh gốc duy nhất.
- Đếm tần suất sử dụng (sent_count) để nhận diện các mẫu hoa chốt đơn hot nhất (Best-Seller).
- Lưu kèm ngữ cảnh khách hàng và lời thoại tư vấn thực tế.
- Xuất dữ liệu vào:
  + Thư mục ảnh: `system/memory/florist_human_photos/`
  + File chỉ mục: `system/memory/florist_human_photos_index.json`
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
CONFIG_FILE = SERVER_DIR / "fb_seeding_pages.json"
PHOTOS_DIR = ROOT_DIR / "system" / "memory" / "florist_human_photos"
INDEX_FILE = ROOT_DIR / "system" / "memory" / "florist_human_photos_index.json"
SENT_MAP_FILE = ROOT_DIR / "system" / "memory" / "fb_florist_photo_sent_map.json"
BOT_MSG_IDS_FILE = ROOT_DIR / "system" / "memory" / "fb_bot_sent_msg_ids.json"

LINH_PAGE_ID = "947304588470503"
GRAPH_API_VERSION = "v21.0"


def _safe_log(msg: str) -> None:
    try:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        sys.stdout.write(f"[{now_str}] {msg}\n")
        sys.stdout.flush()
    except Exception:
        pass


def load_token() -> Optional[str]:
    if not CONFIG_FILE.is_file():
        return None
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        for p in cfg.get("pages", []):
            if str(p.get("id")) == LINH_PAGE_ID:
                return p.get("token")
    except Exception as e:
        _safe_log(f"Lỗi đọc cấu hình: {e}")
    return None


def fetch_all_conversations(token: str, max_pages: int = 10) -> List[Dict[str, Any]]:
    """Lấy danh sách toàn bộ cuộc hội thoại từ Fanpage Linh Florist kèm phân trang."""
    conversations = []
    url = (
        f"https://graph.facebook.com/{GRAPH_API_VERSION}/{LINH_PAGE_ID}/conversations"
        f"?fields=id,senders,snippet,updated_time,messages{{id,message,from,created_time,attachments{{id,name,size,image_data}}}}"
        f"&limit=50&access_token={token}"
    )

    page_idx = 1
    while url and page_idx <= max_pages:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Nova-LinhFloristPhotoHarvester/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                batch = data.get("data", [])
                conversations.extend(batch)
                _safe_log(f"Đã tải trang {page_idx}: {len(batch)} cuộc hội thoại (Tổng tích lũy: {len(conversations)})")
                paging = data.get("paging", {})
                url = paging.get("next")
                page_idx += 1
                if not batch or not url:
                    break
        except Exception as e:
            _safe_log(f"Lỗi fetch hội thoại trang {page_idx}: {e}")
            break

    return conversations


def download_image_bytes(url: str, max_retries: int = 3) -> Optional[bytes]:
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read()
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(1.0)
            else:
                _safe_log(f"Lỗi tải ảnh sau {max_retries} lần: {e}")
    return None


def run_harvest() -> Dict[str, Any]:
    token = load_token()
    if not token:
        _safe_log("Không tìm thấy token của Fanpage Linh Florist")
        return {"status": "error", "message": "Missing page token"}

    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    # Đọc danh sách ID tin nhắn/ảnh do Bot gửi để loại trừ
    sent_map: Dict[str, str] = {}
    if SENT_MAP_FILE.is_file():
        try:
            sent_map = json.loads(SENT_MAP_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    bot_mids: Set[str] = set()
    if BOT_MSG_IDS_FILE.is_file():
        try:
            bot_mids = set(json.loads(BOT_MSG_IDS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass

    # Đọc chỉ mục hiện tại nếu đã từng quét trước đó
    existing_index: Dict[str, Dict[str, Any]] = {}
    if INDEX_FILE.is_file():
        try:
            raw = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            for item in raw.get("photos", []):
                existing_index[item["md5"]] = item
        except Exception:
            pass

    _safe_log("Bắt đầu quét toàn bộ hộp thư Fanpage Linh Florist...")
    convs = fetch_all_conversations(token, max_pages=10)
    _safe_log(f"Tổng số cuộc trò chuyện quét được: {len(convs)}")

    total_sale_images_found = 0
    bot_images_skipped = 0
    duplicate_images_filtered = 0
    new_images_downloaded = 0

    photos_by_md5 = dict(existing_index)

    for c in convs:
        cid = c.get("id")
        senders = [s.get("name") for s in c.get("senders", {}).get("data", [])]
        cust_name = next((n for n in senders if n != "Linh Florist"), "Khách hàng")

        msgs = c.get("messages", {}).get("data", [])
        # Duyệt theo thứ tự thời gian tăng dần
        msgs_chrono = list(reversed(msgs))

        for idx, m in enumerate(msgs_chrono):
            from_id = str(m.get("from", {}).get("id"))
            mid = m.get("id")
            text = (m.get("message") or "").strip()
            created_time = m.get("created_time")

            # Chỉ xét tin nhắn do Page (nhân viên sale) gửi đi
            if from_id != LINH_PAGE_ID:
                continue

            # Bỏ qua nếu là tin nhắn/ảnh của Bot
            if mid in sent_map or mid in bot_mids:
                bot_images_skipped += 1
                continue

            atts = m.get("attachments", {}).get("data", [])
            for att in atts:
                img_data = att.get("image_data") or {}
                img_url = img_data.get("url")
                if not img_url:
                    continue

                total_sale_images_found += 1

                # Tìm ngữ cảnh lời thoại đi kèm (tin nhắn hiện tại hoặc tin nhắn gần kề của sale)
                nearby_texts = []
                if text:
                    nearby_texts.append(text)
                if idx > 0:
                    prev_m = msgs_chrono[idx - 1]
                    if str(prev_m.get("from", {}).get("id")) == LINH_PAGE_ID:
                        prev_t = (prev_m.get("message") or "").strip()
                        if prev_t and len(prev_t) > 3 and prev_t not in nearby_texts:
                            nearby_texts.append(prev_t)
                if idx + 1 < len(msgs_chrono):
                    next_m = msgs_chrono[idx + 1]
                    if str(next_m.get("from", {}).get("id")) == LINH_PAGE_ID:
                        next_t = (next_m.get("message") or "").strip()
                        if next_t and len(next_t) > 3 and next_t not in nearby_texts:
                            nearby_texts.append(next_t)

                # Tải nội dung ảnh và tính mã băm MD5
                content = download_image_bytes(img_url)
                if not content:
                    continue

                file_md5 = hashlib.md5(content).hexdigest()
                size_bytes = len(content)
                width = img_data.get("width")
                height = img_data.get("height")

                if file_md5 in photos_by_md5:
                    # Ảnh đã tồn tại -> Khử trùng, tăng số lần xuất hiện
                    duplicate_images_filtered += 1
                    item = photos_by_md5[file_md5]
                    item["sent_count"] += 1
                    item["last_seen"] = created_time
                    if cust_name not in item["customers"]:
                        item["customers"].append(cust_name)
                    for t_item in nearby_texts:
                        if t_item not in item["context_messages"] and len(item["context_messages"]) < 10:
                            item["context_messages"].append(t_item)
                else:
                    # Ảnh mới -> Lưu file và tạo bản ghi
                    file_idx = len(photos_by_md5) + 1
                    filename = f"sale_flower_{file_idx:02d}_{file_md5[:8]}.jpg"
                    file_path = PHOTOS_DIR / filename
                    file_path.write_bytes(content)

                    photos_by_md5[file_md5] = {
                        "id": f"sale_flower_{file_idx:02d}",
                        "filename": filename,
                        "file_path": str(file_path),
                        "md5": file_md5,
                        "size_bytes": size_bytes,
                        "width": width,
                        "height": height,
                        "sent_count": 1,
                        "first_seen": created_time,
                        "last_seen": created_time,
                        "customers": [cust_name],
                        "context_messages": nearby_texts[:10],
                    }
                    new_images_downloaded += 1
                    _safe_log(f"-> Đã lưu ảnh mới #{file_idx:02d}: {filename} ({size_bytes:,} bytes, {width}x{height}) - Gửi cho: {cust_name}")

    # Sắp xếp danh sách ảnh theo độ phổ biến (sent_count giảm dần)
    sorted_photos = sorted(photos_by_md5.values(), key=lambda x: x["sent_count"], reverse=True)

    # Cập nhật số thứ tự xếp hạng (rank)
    for rank, p in enumerate(sorted_photos, start=1):
        p["rank"] = rank

    output_data = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_unique_photos": len(sorted_photos),
        "total_sale_images_scanned": total_sale_images_found,
        "duplicate_filtered_count": duplicate_images_filtered,
        "new_photos_downloaded": new_images_downloaded,
        "photos_dir": str(PHOTOS_DIR),
        "photos": sorted_photos,
    }

    INDEX_FILE.write_text(json.dumps(output_data, ensure_ascii=False, indent=2), encoding="utf-8")
    _safe_log(f"Đã lưu file chỉ mục thành công vào {INDEX_FILE.name}")

    return output_data


if __name__ == "__main__":
    res = run_harvest()
    print("\n" + "=" * 60)
    print("KẾT QUẢ QUÉT VÀ TẢI ẢNH SALE LINH FLORIST:")
    print(f"- Tổng lượt ảnh sale gửi cho khách quét được: {res['total_sale_images_scanned']}")
    print(f"- Số lượt trùng lặp đã loại bỏ: {res['duplicate_filtered_count']}")
    print(f"- Số ảnh gốc duy nhất đã tải & lưu trữ: {res['total_unique_photos']}")
    print(f"- Thư mục lưu trữ: {res['photos_dir']}")
    print("=" * 60)
    print("\nTOP 10 MẪU HOA NHÂN SỰ SALE GỬI NHIỀU NHẤT:")
    for p in res["photos"][:10]:
        custs = ", ".join(p["customers"][:3])
        if len(p["customers"]) > 3:
            custs += f" (+{len(p['customers']) - 3} khách khác)"
        print(f"Top {p['rank']:02d}: {p['filename']} | Đã gửi: {p['sent_count']} lần | Cỡ: {p['width']}x{p['height']} | Khách nhận: {custs}")
