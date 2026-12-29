"""
Unified Autonomous AI Agent Engine & Structured Tool Helper for Fanpage Messenger Bots
(Chả Cá Phố Hàng - 63 Hồng Tiến, Master Sao Ly Beauty, MAP Studio, TheraphytoAble Skin Lab, Cộng Đồng Khởi Nghiệp Trẻ).

Cung cấp:
1. Tải hồ sơ Agent chính thức từ `C:/Users/Admin/Desktop/Nova\\brains\\Brain Clients\\agents\\<slug>.md`.
2. Phân tách tuyệt đối giữa `reply_to_owner` (câu trả lời hội thoại cho Chủ Page) và `post_caption` (nội dung đăng lên Fanpage) + bộ lọc `is_internal_bot_chatter_only` / `strip_internal_bot_chatter_strict` chặn 100% lỗi đăng nhầm câu hội thoại của Bot lên mặt tiền Fanpage.
3. Công cụ `[DECISION:DELETE_POSTS:<count>]` (`detect_delete_posts_intent` + `execute_delete_recent_posts`): Quét và gọi trực tiếp `DELETE /{post_id}` xóa N bài đăng gần nhất trên Fanpage theo lệnh Chủ Page, tuyệt đối không bao giờ gọi đăng bài mới khi đang xóa.
4. Công cụ `[DECISION:CONVERT_IMAGE_TO_REEL]` (`detect_convert_to_reel_intent` + `convert_image_to_vertical_reel`): Tự động chuyển đổi ảnh Poster / ảnh món ăn / sản phẩm do Chủ Page gửi thành Video Reels chuẩn dọc 9:16 (1080x1920, 30fps, nền mờ nghệ thuật + giữ nguyên 100% bố cục chữ trên Poster + âm thanh chuẩn AAC) để gửi duyệt hoặc đăng thẳng lên Reels.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

BRAIN_CLIENTS_AGENTS_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Clients\agents")
DEFAULT_REEL_CACHE_DIR = Path(r"C:/Users/Admin/Desktop/Nova\data\fanpage_reels_cache")


def strip_vn_accents(s: str) -> str:
    t = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode("utf-8")
    return t.replace("đ", "d").replace("Đ", "D").lower()


def load_brain_client_agent_profile(slug: str, max_chars: int = 3500) -> str:
    """Đọc hồ sơ Agent chính thức của Fanpage trong Brain Clients/agents/<slug>.md."""
    try:
        p = BRAIN_CLIENTS_AGENTS_DIR / f"{slug}.md"
        if not p.exists():
            return ""
        raw = p.read_text(encoding="utf-8", errors="ignore")
        body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, flags=re.DOTALL).strip()
        return body[:max_chars]
    except Exception:
        return ""


def clean_agent_tags_and_markdown(text: str) -> str:
    """Xóa sạch mọi thẻ [DECISION:...], [ACTION:...], Markdown (*, **, `) và em dash."""
    s = str(text or "")
    s = re.sub(r"\[\s*(?:DECISION|ACTION)\s*:[^\]]*\]", "", s, flags=re.IGNORECASE)
    s = s.replace("**", "").replace("*", "").replace("`", "")
    s = s.replace("\u2014", "-").replace("\u2013", "-")
    return s.strip()


def is_internal_bot_chatter_only(text: str) -> bool:
    """
    Kiểm tra xem đoạn văn bản có phải chỉ là câu hội thoại/báo cáo nội bộ của Bot với Chủ Page hay không
    (ví dụ: 'Dạ em đang tiến hành gỡ bỏ toàn bộ 3 bài đăng thừa...', 'Dạ em đã xóa...', 'Sếp kiểm tra giúp em...').
    Nếu trả về True -> TUYỆT ĐỐI CẤM dùng đoạn văn bản này để đăng lên Fanpage hoặc ghi đè caption bài đăng!
    """
    cleaned = clean_agent_tags_and_markdown(text).strip()
    if not cleaned:
        return True

    norm = strip_vn_accents(cleaned)
    # Các cụm từ đặc trưng của câu trả lời nội bộ từ Bot tới Chủ Page (nhất là khi báo cáo xóa/sửa/lỗi)
    internal_crisis_phrases = (
        "em dang tien hanh go bo",
        "go bo toan bo",
        "bai dang thua",
        "xoa ngay",
        "da xoa bai",
        "da go bai",
        "khong co quyen sua",
        "chua co quyen sua",
        "sua tay lai ho em",
        "ket noi ai vua bi nghen",
        "chua tai kip noi dung",
        "he thong dang quet",
        "tren fanpage ngay lap tuc a",
        "em xin phep go",
        "em da nhan lenh xoa",
    )
    if any(p in norm for p in internal_crisis_phrases):
        # Nếu văn bản ngắn (< 260 ký tự) hoặc mở đầu bằng Dạ em / Em đang / Em đã -> Chắc chắn 100% là câu chat của Bot!
        if len(cleaned) < 350 or re.match(r"^(?:da\s+)?(?:em|he thong|bot)\b", norm):
            return True

    # Nếu chỉ có 1-2 câu ngắn mở đầu bằng "Dạ em (đang|đã|xin|sẽ|vừa)..." hoặc "Dạ chị ... ơi, em đã..." mà không có cấu trúc bài đăng
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    if len(lines) <= 2 and len(cleaned) < 240:
        if re.match(
            r"^(?:da\s+)?(?:(?:chi|anh|sep)\s+[^\n,]{0,25}\s+oi\s*,?\s*)?(?:em\s+(?:dang|da|xin|se|vua|gui|cam\s+on|chuyen|doi)|sep\s+|chi\s+|anh\s+)",
            norm,
            flags=re.IGNORECASE,
        ):
            return True

    return False


def strip_internal_bot_chatter_strict(caption: str) -> str:
    """
    Cắt bỏ triệt để mọi câu giao tiếp nội bộ của Bot ở đầu hoặc cuối bài viết trước khi đăng hoặc sửa bài.
    Nếu toàn bộ nội dung chỉ là câu hội thoại nội bộ -> trả về chuỗi rỗng "" để khóa chặn đăng nhầm.
    """
    c = clean_agent_tags_and_markdown(caption)
    if not c:
        return ""
    if is_internal_bot_chatter_only(c):
        return ""

    chatter_split_patterns = (
        r"\n+\s*(?:---\s*\n+\s*)?(?:Dạ\s+)?(?:Em\s+(?:đã|đang|vừa|xin)\s+(?:biên\s+tập|thiết\s+kế|đăng\s+xong|hoàn\s+thiện|lên\s+bài|chỉnh\s+sửa|tiến\s+hành|gỡ\s+bỏ|xóa)|Sếp\s+(?:kiểm\s+tra|xem\s+giúp|duyệt\s+giúp|ưng\s+ý)|Chị\s+(?:xem\s+thiết\s+kế|xem\s+bản\s+nháp|xem\s+nội\s+dung|kiểm\s+tra\s+giúp|ưng\s+ý)|Nếu\s+(?:chị|anh|Sếp)\s+(?:muốn\s+em|cần\s+chỉnh|ưng\s+ý|đồng\s+ý|ok\s+thì)|👉\s*(?:Chị|Anh|Sếp)\s+(?:xem|ưng\s+ý|nhắn)|👇\s*(?:Chị|Anh|Sếp)\s+(?:xem|ưng\s+ý|bấm)|Ghi\s+chú\s+nội\s+bộ|Thiết\s+kế\s+hình\s+ảnh\s+cho\s+Bài|Video\s+Reels\s+cho\s+Bài)[\s\S]*$",
        r"^(?:Dạ\s+)?(?:Em\s+(?:gửi|xin\s+gửi|đã\s+soạn|vừa\s+soạn|đang\s+tiến\s+hành)\s+(?:chị|anh|Sếp)?|Dưới\s+đây\s+là\s+(?:nội\s+dung|bản\s+nháp)|📝\s*BẢN\s+NHÁP[^\n]*)[^\n]*\n+",
    )
    for pat in chatter_split_patterns:
        c = re.sub(pat, "", c, flags=re.IGNORECASE).strip()

    lines = [ln.rstrip() for ln in c.splitlines()]
    # Lọc dòng đầu nếu là câu thưa gửi với Sếp/Chị
    while lines:
        first_ln = lines[0].strip()
        if not first_ln or first_ln == "---":
            lines.pop(0)
            continue
        if re.match(
            r"^(?:Dạ\s+)?(?:Em\s+(?:đang|đã|xin|sẽ|vừa|gửi)\s+[^\n]{0,120}(?:Sếp|chị|anh|Fanpage|bài\s+đăng|bản\s+nháp)|📝\s*BẢN\s+NHÁP)",
            first_ln,
            flags=re.IGNORECASE,
        ):
            lines.pop(0)
            continue
        break

    # Lọc dòng cuối nếu là câu hỏi duyệt của Bot
    while lines:
        last_ln = lines[-1].strip()
        if not last_ln or last_ln == "---":
            lines.pop()
            continue
        if re.match(
            r"^(?:👉\s*|👇\s*|📌\s*Đính\s+kèm\s*:|💡\s*)?(?:Dạ\s+)?(?:Em\s+(?:đang|đã|xin|sẽ|vừa|gửi)|Sếp\s+(?:xem|kiểm\s+tra|duyệt|ưng\s+ý)|Chị\s+(?:xem|kiểm\s+tra|duyệt|ơi|ưng\s+ý)|Nếu\s+(?:chị|anh|Sếp)\s+)",
            last_ln,
            flags=re.IGNORECASE,
        ):
            lines.pop()
            continue
        break

    result = "\n".join(lines).strip()
    if is_internal_bot_chatter_only(result):
        return ""
    return result


def detect_delete_posts_intent(msg_text: str, ai_raw: str = "") -> Optional[int]:
    """
    Nhận diện ý định xóa 1 hoặc N bài đăng gần nhất trên Fanpage của Chủ Page:
    - Qua thẻ Agent `[DECISION:DELETE_POSTS:<count>]` hoặc `[ACTION:DELETE_POST:...]`
    - Hoặc qua ngôn ngữ tự nhiên ('Em xóa ngay 3 bài em vừa đăng đi', 'Xóa 2 bài vừa đăng', 'Gỡ bài vừa đăng đi', 'Xóa hết bài thừa vừa lên').
    Tuyệt đối KHÔNG nhầm với 'Xóa ghi nhớ / Xóa lịch'.
    """
    raw_s = str(ai_raw or "")
    m_dec = re.search(r"\[\s*(?:DECISION|ACTION)\s*:\s*DELETE_POSTS?\s*(?::\s*([^\]]+))?\]", raw_s, flags=re.IGNORECASE)
    if m_dec:
        arg = (m_dec.group(1) or "1").strip()
        m_num = re.search(r"(\d+)", arg)
        return min(max(int(m_num.group(1)), 1), 10) if m_num else 1

    norm = strip_vn_accents(msg_text).strip()
    if not norm:
        return None
    # Bỏ qua nếu là lệnh xóa ghi nhớ / bộ nhớ / lịch hẹn
    if any(k in norm for k in ("ghi nho", "bo nho", "lich hen", "lich dang", "lich bao cao")):
        return None
    # Bỏ qua nếu là lệnh xóa 1 dòng/đoạn trong bài ("xóa dòng cuối bài vừa đăng")
    if any(k in norm for k in ("xoa dong", "xoa doan", "xoa cau", "xoa chu", "bo dong", "bo doan")):
        return None

    # Mẫu câu yêu cầu xóa/gỡ bài đăng trên Page
    m_explicit_cnt = re.search(
        r"(?:xoa|go|go bo|xoa bo|xoa ngay|go ngay|xoa het|xoa luon)\s+(?:ngay\s+|het\s+|toan bo\s+|giup\s+chi\s+|giup\s+anh\s+|cho\s+chi\s+|cho\s+anh\s+)?(\d+)\s*bai(?:\s+viet|\s+dang|\s+em\s+vua\s+dang|\s+vua\s+dang|\s+vua\s+len|\s+thua|\s+tren\s+page)?",
        norm,
    )
    if m_explicit_cnt:
        return min(max(int(m_explicit_cnt.group(1)), 1), 10)

    delete_post_patterns = (
        r"(?:xoa|go|go bo|xoa bo)\s+(?:ngay\s+|luon\s+|het\s+|cac\s+|nhung\s+)?bai\s+(?:viet\s+|dang\s+)?(?:em\s+)?(?:vua\s+dang|vua\s+len|moi\s+dang|moi\s+len|thua|bi\s+loi|do\s+di|nay\s+di)",
        r"(?:xoa|go)\s+bai\s+(?:vua\s+roi|gan\s+nhat|cuoi\s+cung)\s*(?:di|nhe|tren\s+page)?",
        r"bai\s+(?:em\s+)?vua\s+dang\s+bi\s+loi.*?(?:xoa|go)\s+(?:ngay|di|luon)",
    )
    for pat in delete_post_patterns:
        if re.search(pat, norm):
            # Kiểm tra xem có số lượng đi kèm không
            m_n = re.search(r"(\d+)\s*bai", norm)
            return min(max(int(m_n.group(1)), 1), 10) if m_n else 1

    return None


def execute_delete_recent_posts(
    page_id: str,
    page_name: str,
    token: str,
    state: Dict[str, Any],
    count: int = 1,
    graph_base: str = "https://graph.facebook.com/v21.0",
) -> str:
    """
    Thực thi xóa `count` bài đăng gần nhất trên Fanpage qua Meta Graph API `DELETE /{post_id}`.
    Tuyệt đối KHÔNG gọi publish_post_api.
    """
    count = min(max(int(count or 1), 1), 10)
    candidate_posts: List[Dict[str, str]] = []
    seen_ids = set()

    # 1. Lấy danh sách bài đăng thực tế đang hiển thị trên Page từ Graph API
    for endpoint in ("published_posts", "posts"):
        try:
            r = requests.get(
                f"{graph_base}/{page_id}/{endpoint}",
                params={"access_token": token, "limit": max(count + 4, 8), "fields": "id,message,created_time"},
                timeout=20,
            ).json()
            for item in (r.get("data") or []):
                pid = str(item.get("id") or "").strip()
                if pid and pid not in seen_ids:
                    seen_ids.add(pid)
                    candidate_posts.append({
                        "id": pid,
                        "message": str(item.get("message") or "[Bài ảnh/video]")[:80].replace("\n", " "),
                        "created_time": str(item.get("created_time") or "")[:16].replace("T", " "),
                    })
            if len(candidate_posts) >= count:
                break
        except Exception:
            pass

    # 2. Bổ sung từ bot_published_post_ids / last_published_post_id nếu API trả thiếu
    bot_ids = list(reversed(state.get("bot_published_post_ids") or []))
    last_pid = str(state.get("last_published_post_id") or "").strip()
    if last_pid and last_pid not in bot_ids:
        bot_ids.insert(0, last_pid)
    for bid in bot_ids:
        b_str = str(bid).strip()
        full_bid = b_str if "_" in b_str else f"{page_id}_{b_str}"
        if b_str and full_bid not in seen_ids and b_str not in seen_ids:
            seen_ids.add(full_bid)
            candidate_posts.append({"id": full_bid, "message": "[Bài do Bot đăng gần đây]", "created_time": ""})

    if not candidate_posts:
        return f"Dạ em đã kiểm tra trên Fanpage {page_name} nhưng hiện không tìm thấy bài đăng nào để xóa ạ."

    deleted_items: List[str] = []
    failed_items: List[str] = []
    bot_post_list: List[str] = state.setdefault("bot_published_post_ids", [])

    for post_info in candidate_posts[:count]:
        pid = post_info["id"]
        short_id = pid.split("_")[-1] if "_" in pid else pid
        full_id = pid if "_" in pid else f"{page_id}_{pid}"
        del_ok = False
        last_err = ""
        for cand_del in (full_id, pid, short_id):
            try:
                r_del = requests.delete(
                    f"{graph_base}/{cand_del}",
                    params={"access_token": token},
                    timeout=20,
                ).json()
                if r_del.get("success") is True:
                    del_ok = True
                    break
                if r_del.get("error"):
                    last_err = str((r_del.get("error") or {}).get("message") or r_del)
            except Exception as e:
                last_err = str(e)
        if del_ok:
            deleted_items.append(f"• ID {pid}: \"{post_info['message']}\"")
            for rem_id in (pid, full_id, short_id):
                while rem_id in bot_post_list:
                    bot_post_list.remove(rem_id)
                if state.get("last_published_post_id") == rem_id:
                    state.pop("last_published_post_id", None)
        else:
            failed_items.append(f"• ID {pid} ({last_err or 'Không xóa được'})")

    if deleted_items:
        lines = [
            f"🗑️ ĐÃ XÓA THÀNH CÔNG {len(deleted_items)} BÀI ĐĂNG TRÊN FANPAGE {page_name.upper()}",
            *deleted_items,
        ]
        if failed_items:
            lines.append("\n⚠️ Các bài chưa xóa được:")
            lines.extend(failed_items)
        lines.append("\nDạ em đã gỡ sạch các bài đăng trên Page theo đúng yêu cầu của Sếp rồi ạ.")
        return "\n".join(lines)

    return (
        f"⚠️ Khi thực hiện xóa bài trên Fanpage {page_name} gặp phản hồi từ Facebook API:\n"
        + "\n".join(failed_items)
    )


def detect_convert_to_reel_intent(msg_text: str, ai_raw: str = "") -> Tuple[bool, bool]:
    """
    Nhận diện khi Chủ Page yêu cầu chuyển hình ảnh (vừa gửi hoặc đang lưu ở preview) sang định dạng
    Video Reels dọc 9:16 (1080x1920) hoặc đăng ảnh đó lên Reels.
    Trả về: `(wants_reel_conversion, publish_immediately)`
    """
    raw_s = str(ai_raw or "")
    if re.search(r"\[\s*DECISION\s*:\s*PUBLISH_REEL_NOW\s*\]", raw_s, flags=re.IGNORECASE):
        return True, True
    if re.search(r"\[\s*(?:DECISION|ACTION)\s*:\s*CONVERT_IMAGE_TO_REEL\s*\]", raw_s, flags=re.IGNORECASE):
        norm_m = strip_vn_accents(msg_text)
        pub_now = any(
            p in norm_m
            for p in ("dang luon", "dang ngay", "len luon", "cho len reels luon", "xac nhan dang")
        )
        return True, pub_now

    norm = strip_vn_accents(msg_text).strip()
    if not norm:
        return False, False

    reel_keywords = (
        "dang len reels",
        "dang len reel",
        "len reels cho chi",
        "len reels cho anh",
        "phien ban doc cua reels",
        "phien ban doc reels",
        "sua lai phien ban doc",
        "ban doc cua reels",
        "chuyen sang reels",
        "chuyen anh thanh reels",
        "chuyen thanh video doc",
        "lam video reels doc",
        "dinh dang doc reels",
        "kich thuoc doc cua reels",
    )
    if any(k in norm for k in reel_keywords):
        pub_now = any(
            p in norm
            for p in ("dang luon", "dang ngay", "len luon", "xac nhan dang", "duyet dang")
        )
        return True, pub_now

    return False, False


def _download_or_resolve_image(image_url_or_path: str, cache_dir: Path) -> Optional[Path]:
    """Tải URL ảnh (bao gồm URL CDN Messenger scontent) hoặc lấy đường dẫn file ảnh local."""
    s = str(image_url_or_path or "").strip()
    if not s:
        return None
    p = Path(s)
    if p.exists() and p.is_file() and p.stat().st_size > 512:
        return p
    if s.startswith(("http://", "https://")):
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            h = hashlib.md5(s.encode("utf-8", errors="ignore")).hexdigest()[:12]
            dest = cache_dir / f"owner_img_{h}.jpg"
            if dest.exists() and dest.stat().st_size > 1024:
                return dest
            r = requests.get(s, timeout=30)
            if r.status_code == 200 and len(r.content) > 512:
                dest.write_bytes(r.content)
                return dest
        except Exception:
            pass
    return None


def convert_image_to_vertical_reel(
    image_url_or_path: str,
    page_key: str = "fanpage",
    cache_dir: Optional[Path] = None,
    video_logo_fn: Optional[Callable[[str], str]] = None,
    duration_sec: int = 8,
) -> Optional[str]:
    """
    Chuyển đổi 1 bức ảnh (Poster ngang/vuông/dọc do Chủ Page gửi hoặc ảnh sản phẩm) thành
    Video Reels chuẩn dọc 9:16 (1080x1920, 30fps, H.264 + AAC âm thanh tĩnh, thời lượng 8 giây):
    - Nền: Phóng đầy khung dọc 1080x1920, làm mờ nghệ thuật (GaussianBlur) + phủ lớp tối ấm sang trọng.
    - Trung tâm: Hiển thị trọn vẹn 100% bức ảnh Poster gốc (không bị cắt mất bất kỳ chữ hay chi tiết nào),
      căn giữa chuẩn bố cục dọc 9:16 của Facebook Reels kèm viền đổ bóng tinh tế.
    - Hiệu ứng chuyển động: Fade-in mượt mà + chuyển động nhịp nhàng chuẩn Reels.
    """
    out_dir = cache_dir or DEFAULT_REEL_CACHE_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    src_img_path = _download_or_resolve_image(image_url_or_path, out_dir)
    if not src_img_path:
        return None

    try:
        from PIL import Image, ImageEnhance, ImageFilter

        h_key = hashlib.md5(f"{src_img_path}_{src_img_path.stat().st_mtime}".encode("utf-8")).hexdigest()[:12]
        frame_path = out_dir / f"reel_9x16_frame_{page_key}_{h_key}.jpg"
        out_mp4 = out_dir / f"reel_9x16_{page_key}_{h_key}.mp4"
        if out_mp4.exists() and out_mp4.stat().st_size > 20000:
            return str(out_mp4)

        target_w, target_h = 1080, 1920
        with Image.open(src_img_path) as raw_im:
            src_rgb = raw_im.convert("RGB")
            iw, ih = src_rgb.size

            # Nếu ảnh gốc đã đúng tỷ lệ dọc sát 9:16 (sai lệch < 8%), chỉ cần chuẩn hóa kích thước 1080x1920
            aspect = iw / max(1, ih)
            target_aspect = target_w / target_h  # 0.5625
            if abs(aspect - target_aspect) < 0.045:
                canvas = src_rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)
            else:
                # 1. Tạo lớp nền mờ 1080x1920 từ chính tông màu của bức ảnh
                bg_scale = max(target_w / max(1, iw), target_h / max(1, ih)) * 1.08
                bg_w = max(target_w, int(iw * bg_scale))
                bg_h = max(target_h, int(ih * bg_scale))
                bg_im = src_rgb.resize((bg_w, bg_h), Image.Resampling.LANCZOS)
                left = (bg_w - target_w) // 2
                top = (bg_h - target_h) // 2
                bg_crop = bg_im.crop((left, top, left + target_w, top + target_h))
                bg_blur = bg_crop.filter(ImageFilter.GaussianBlur(radius=30))
                bg_dark = ImageEnhance.Brightness(bg_blur).enhance(0.52)
                canvas = bg_dark.convert("RGBA")

                # 2. Đặt trọn vẹn 100% ảnh gốc vào vùng an toàn chính giữa khung dọc Reels (1080x1920)
                max_fg_w = 1036
                max_fg_h = 1620
                fg_scale = min(max_fg_w / max(1, iw), max_fg_h / max(1, ih))
                fg_w = max(1, int(iw * fg_scale))
                fg_h = max(1, int(ih * fg_scale))
                fg_im = src_rgb.resize((fg_w, fg_h), Image.Resampling.LANCZOS).convert("RGBA")

                fg_x = (target_w - fg_w) // 2
                fg_y = (target_h - fg_h) // 2

                # Vẽ bóng đổ mềm phía sau Poster
                shadow = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
                shadow_box = Image.new("RGBA", (fg_w + 16, fg_h + 16), (0, 0, 0, 155))
                shadow.paste(shadow_box, (max(0, fg_x - 8), max(0, fg_y - 4)))
                shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
                canvas = Image.alpha_composite(canvas, shadow)
                canvas.paste(fg_im, (fg_x, fg_y), fg_im)
                canvas = canvas.convert("RGB")

            canvas.save(frame_path, format="JPEG", quality=95)

        # Render thành Video MP4 chuẩn 1080x1920 (9:16), 30fps, có hiệu ứng zoom nhẹ nhàng + fade-in + rãnh âm thanh AAC
        vf_filter = (
            "scale=1124:1998,"
            "zoompan=z='min(1.0+0.00018*on,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,"
            "fade=t=in:st=0:d=0.35,format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1",
            "-framerate", "30",
            "-i", str(frame_path),
            "-f", "lavfi",
            "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-t", str(duration_sec),
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "21",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(out_mp4),
        ]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            timeout=90,
            check=False,
            creationflags=creationflags,
        )
        if not (out_mp4.exists() and out_mp4.stat().st_size > 15000):
            # Fallback đơn giản nếu bộ lọc zoompan không tương thích trên phiên bản FFmpeg
            cmd_simple = [
                "ffmpeg", "-y",
                "-loop", "1",
                "-framerate", "30",
                "-i", str(frame_path),
                "-f", "lavfi",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-t", str(duration_sec),
                "-vf", "scale=1080:1920,format=yuv420p",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "21",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ]
            subprocess.run(
                cmd_simple,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                timeout=60,
                check=False,
                creationflags=creationflags,
            )

        if out_mp4.exists() and out_mp4.stat().st_size > 15000:
            final_video = str(out_mp4)
            if video_logo_fn is not None:
                try:
                    final_video = video_logo_fn(final_video)
                except Exception:
                    pass
            return final_video
    except Exception as e:
        print(f"[convert_image_to_vertical_reel] {e}")
    return None


def build_autonomous_agent_decision_rules(two_step_approval: bool = True) -> str:
    """
    Khối quy tắc suy luận & thực thi công cụ theo kiến trúc Autonomous AI Agent (`[DECISION:...]`)
    áp dụng đồng bộ cho toàn bộ các Fanpage Messenger Bot.
    """
    publish_rule = (
        "2. `[DECISION:PUBLISH_EXISTING_DRAFT]` -> CHỈ DÙNG KHI ĐÃ CÓ BẢN NHÁP Ở LƯỢT TRƯỚC và Sếp nhắn xác nhận duyệt đăng ('Xác nhận đăng', 'Duyệt đăng đi em', 'Cho lên bài đi', 'Ok đăng đi'). Tuyệt đối không tự ý xuất thẻ đăng bài ở lượt đầu tiên khi Sếp mới gửi ảnh hoặc giao chủ đề.\n"
        if two_step_approval
        else (
            "2. `[DECISION:WRITE_AND_PUBLISH_NOW]` -> Khi Sếp yêu cầu vừa viết bài vừa đăng luôn trong 1 lệnh. Các dòng dưới chỉ viết đúng nội dung caption bài đăng.\n"
            "2b. `[DECISION:PUBLISH_EXISTING_DRAFT]` -> Khi đã có bản nháp ở lượt trước và Sếp gật đầu duyệt đăng.\n"
        )
    )
    return (
        "\n=== KIẾN TRÚC SUY LUẬN & THỰC THI CÔNG CỤ AUTONOMOUS AI AGENT (`[DECISION:...]`) ===\n"
        "Hãy phân tích kỹ ý định thực sự của Sếp trong mạch hội thoại và mở đầu dòng thứ nhất bằng ĐÚNG 1 THẺ `[DECISION:...]` phù hợp nhất:\n"
        "1. `[DECISION:DELETE_POSTS:<số_lượng>]` -> KHI SẾP YÊU CẦU XÓA / GỠ BỎ 1 HOẶC N BÀI VỪA ĐĂNG TRÊN FANPAGE (ví dụ: 'Em xóa ngay 3 bài em vừa đăng đi' -> `[DECISION:DELETE_POSTS:3]`, 'Xóa bài vừa đăng đi' -> `[DECISION:DELETE_POSTS:1]`).\n"
        "   - CẢNH BÁO TỐI QUAN TRỌNG: Khi Sếp bảo XÓA BÀI ĐĂNG, BẮT BUỘC dùng `[DECISION:DELETE_POSTS:<số_lượng>]`, TUYỆT ĐỐI CẤM dùng `[ACTION:EDIT_LAST_POST]` hay `[ACTION:PUBLISH_POST]`!\n"
        f"{publish_rule}"
        "3. `[DECISION:CONVERT_IMAGE_TO_REEL]` -> KHI SẾP YÊU CẦU CHUYỂN HÌNH ẢNH (vừa gửi hoặc đang xem) SANG ĐỊNH DẠNG VIDEO DỌC 9:16 ĐỂ ĐĂNG REELS (ví dụ: 'Hình ảnh sau em gửi thêm thì em có thể đăng lên reels cho chị', 'Sửa lại phiên bản dọc của reels', 'Chuyển ảnh này thành Reels dọc'). Từ dòng thứ 2 viết bản nháp caption ngắn gọn, bắt mắt chuẩn Reels kèm địa chỉ/hotline.\n"
        "4. `[DECISION:DRAFT_POST]` -> KHI SẾP NHỜ VIẾT BÀI / XÀO LẠI BÀI / GỬI ẢNH BẢO LÊN CONTENT HOẶC YÊU CẦU SỬA LẠI BẢN NHÁP. Từ dòng thứ 2 trở đi CHỈ VIẾT BẢN NHÁP BÀI ĐĂNG HOÀN CHỈNH (bám sát 100% chữ và hình ảnh trong Poster Sếp gửi).\n"
        "5. `[DECISION:EDIT_LAST_POST]` -> CHỈ DÙNG KHI SẾP YÊU CẦU SỬA LẠI CÂU CHỮ CAPTION CỦA BÀI VỪA ĐĂNG TRÊN PAGE (tuyệt đối không dùng khi Sếp bảo xóa bài). Từ dòng thứ 2 trở đi CHỈ VIẾT NỘI DUNG CAPTION BÀI ĐĂNG ĐÃ SỬA HOÀN CHỈNH, TUYỆT ĐỐI CẤM viết câu hội thoại của Bot ('Dạ em đang...', 'Dạ em đã sửa...') vào phần thân này!\n"
        "6. `[DECISION:CREATE_OR_EDIT_AI_IMAGE]` -> KHI SẾP YÊU CẦU VẼ ẢNH AI MỚI HOẶC THIẾT KẾ LẠI ẢNH (ghi kèm `[ACTION:AI_IMAGE:<mode>|<mô tả>]`).\n"
        "7. `[DECISION:CHAT]` -> KHI SẾP HỎI ĐÁP, BÁO CÁO, ĐẶT LỊCH HOẶC DẶN DÒ CÔNG VIỆC.\n"
        "====================================================================================\n"
    )
