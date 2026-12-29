"""
Drive & Fanpage Vision Catalog Engine (Mắt Thần AI cho Kho Ảnh 3 Fanpage).
Quét thị giác (Grok Vision), lập chỉ mục mô tả chi tiết từng bức ảnh trong kho Google Drive / Fanpage,
giúp Bot chọn trúng 100% ảnh theo mô tả của Chủ Page và nhìn trực tiếp ảnh vừa bốc trước khi viết bài nháp.
"""

import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grok_engine

VISION_INDEX_FILE = Path(r"C:/Users/Admin/Desktop/Nova\data\drive_vision_index.json")


def strip_vn_accents(s: str) -> str:
    t = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode("utf-8")
    return t.replace("đ", "d").replace("Đ", "D").lower()


def load_vision_index() -> Dict[str, Dict[str, Dict[str, Any]]]:
    if VISION_INDEX_FILE.exists():
        try:
            data = json.loads(VISION_INDEX_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def save_vision_index(index_data: Dict[str, Dict[str, Dict[str, Any]]]) -> None:
    try:
        VISION_INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
        VISION_INDEX_FILE.write_text(
            json.dumps(index_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def analyze_single_image_vision(
    img_source: str,
    item_name: str,
    folder_label: str,
    brand_context: str,
) -> Dict[str, Any]:
    """Dùng Grok Vision nhìn trực tiếp bức ảnh và trả về mô tả chi tiết + bộ từ khóa tìm kiếm."""
    prompt = (
        f"Bạn là Chuyên gia Thị giác & Biên tập Hình ảnh cho thương hiệu: {brand_context}.\n"
        f"Hãy quan sát kỹ bức ảnh đính kèm (tên file: {item_name}, thư mục: {folder_label}) và trả về đúng định dạng JSON trên 1 dòng duy nhất:\n"
        '{"description": "<Mô tả cụ thể, chính xác những gì nhìn thấy trong ảnh bằng tiếng Việt, tối đa 30 từ: món ăn gì / dịch vụ gì / bối cảnh không gian / con người / màu sắc / chữ trên ảnh>", '
        '"tags": ["<từ khóa 1>", "<từ khóa 2>", "<từ khóa 3>", "<từ khóa 4>", "<từ khóa 5>"]}\n'
        "Chỉ trả về đúng chuỗi JSON hợp lệ, không giải thích thêm."
    )
    res = grok_engine.call_grok_chat(
        prompt=prompt,
        system_prompt="Bạn là AI Vision phân tích hình ảnh chính xác 100%, chỉ xuất JSON.",
        temperature=0.2,
        max_tokens=280,
        image_urls=[img_source],
    )
    desc = ""
    tags: List[str] = []
    if res:
        m = re.search(r"\{.*\}", res, flags=re.DOTALL)
        if m:
            try:
                obj = json.loads(m.group(0))
                desc = str(obj.get("description") or "").strip()
                raw_tags = obj.get("tags") or []
                if isinstance(raw_tags, list):
                    tags = [str(x).strip() for x in raw_tags if str(x).strip()]
            except Exception:
                pass
        if not desc:
            clean_r = re.sub(r"[\{\}\"\[\]]", "", res).strip()
            desc = clean_r[:160]
    if not desc:
        desc = f"Ảnh {folder_label} ({item_name})"
    return {
        "description": desc,
        "tags": tags,
        "updated_at": int(time.time()),
    }


def ensure_items_indexed(
    page_key: str,
    items: List[Dict[str, str]],
    brand_context: str,
    max_new_scans: int = 2,
    force_scan: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Đảm bảo các ảnh trong danh sách có hồ sơ Vision trong drive_vision_index.json (nếu kho đã có >= 8 ảnh được quét sẵn thì trả về tức thì 0.01s để không làm chậm nhịp chat)."""
    idx_all = load_vision_index()
    page_idx = idx_all.setdefault(page_key, {})
    if not force_scan and len(page_idx) >= 8:
        return page_idx
    scanned = 0
    changed = False

    for it in items:
        fid = str(it.get("id") or it.get("name") or "").strip()
        if not fid:
            continue
        existing = page_idx.get(fid)
        if existing and existing.get("description") and not existing["description"].startswith("Ảnh "):
            continue
        if scanned >= max_new_scans:
            break

        img_src = str(it.get("local_path") or it.get("thumb_url") or it.get("url") or "").strip()
        if not img_src and len(fid) >= 20 and not fid.startswith("http"):
            img_src = f"https://drive.google.com/thumbnail?id={fid}&sz=w600"
        if not img_src:
            continue

        folder_label = str(it.get("folder") or "chung")
        name_label = str(it.get("name") or fid[:12])
        vis = analyze_single_image_vision(img_src, name_label, folder_label, brand_context)
        page_idx[fid] = {
            "id": fid,
            "name": name_label,
            "folder": folder_label,
            "description": vis["description"],
            "tags": vis["tags"],
            "updated_at": vis["updated_at"],
        }
        scanned += 1
        changed = True

    if changed:
        save_vision_index(idx_all)
    return page_idx


def select_best_images_by_vision(
    page_key: str,
    query_text: str,
    candidates: List[Dict[str, str]],
    used_ids: List[str],
    count: int = 2,
    brand_context: str = "",
    auto_scan_missing: int = 3,
) -> List[Dict[str, str]]:
    """Chấm điểm ngữ nghĩa & thị giác để chọn đúng bức ảnh khớp nhất với yêu cầu của Chủ Page."""
    if not candidates:
        return []
    page_idx = ensure_items_indexed(page_key, candidates, brand_context, max_new_scans=auto_scan_missing)

    q_raw = str(query_text or "").strip().lower()
    q_norm = strip_vn_accents(q_raw)

    stop_words = {
        "lay", "anh", "hinh", "cho", "anh", "chi", "em", "sep", "viet", "bai", "nhap",
        "dang", "kem", "xem", "thu", "chuan", "bi", "chon", "up", "post", "page", "fanpage",
        "drive", "kho", "trong", "cua", "voi", "nha", "nhe", "di", "luon", "ngay", "tam", "buc",
        "img", "photo", "image",
    }
    raw_tokens = [w for w in re.findall(r"[a-zA-Z0-9À-ỹ]+", q_raw) if len(w) >= 2]
    norm_tokens = [strip_vn_accents(w) for w in raw_tokens if strip_vn_accents(w) not in stop_words and not w.isdigit()]

    # Tạo thêm cụm từ ghép 2 chữ (bigrams) để khớp chính xác các cụm như "lòng cá", "cháo cá", "mắm tôm", "không gian", "chân mày", "phun môi", "áo dài"
    bigrams_norm: List[str] = []
    for i in range(len(norm_tokens) - 1):
        bigrams_norm.append(f"{norm_tokens[i]} {norm_tokens[i+1]}")

    scored_unused: List[Tuple[float, int, Dict[str, str]]] = []
    scored_used: List[Tuple[float, int, Dict[str, str]]] = []
    used_set = {str(u).strip() for u in (used_ids or []) if str(u).strip()}

    for idx_pos, item in enumerate(candidates):
        fid = str(item.get("id") or item.get("name") or "").strip()
        meta = page_idx.get(fid, {})
        desc = str(meta.get("description") or item.get("description") or "")
        tags = meta.get("tags") or []
        folder = str(item.get("folder") or meta.get("folder") or "")
        name = str(item.get("name") or "")

        haystack_raw = f"{name} {folder} {desc} {' '.join(tags)}".lower()
        haystack_norm = strip_vn_accents(haystack_raw)

        score = 0.0
        explicit_file_match = bool(name and name.lower() in q_raw)
        # Khớp tên file trực tiếp
        if explicit_file_match:
            score += 50.0
        # Khớp cụm 2 từ (bigram)
        for bg in bigrams_norm:
            if bg in haystack_norm:
                score += 8.0
        # Khớp từng từ khóa
        for tk in norm_tokens:
            if tk in haystack_norm:
                score += 3.0
        # Ưu tiên ảnh đã có mô tả Vision chi tiết
        if desc and not desc.startswith("Ảnh "):
            score += 0.5

        item_enriched = dict(item)
        if desc:
            item_enriched["vision_description"] = desc
        if tags:
            item_enriched["vision_tags"] = tags

        is_used = (fid in used_set) or (name and name in used_set)
        if not is_used or explicit_file_match:
            scored_unused.append((score, -idx_pos, item_enriched))
        else:
            scored_used.append((score, -idx_pos, item_enriched))

    scored_unused.sort(key=lambda x: (x[0], x[1]), reverse=True)
    scored_used.sort(key=lambda x: (x[0], x[1]), reverse=True)
    combined = scored_unused + scored_used
    return [x[2] for x in combined[:count]]


def get_image_vision_descriptions(
    page_key: str,
    image_paths_or_urls: List[str],
    brand_context: str = "",
) -> List[str]:
    """Lấy (hoặc phân tích tức thì bằng Grok Vision) mô tả thực tế của các bức ảnh vừa được chọn để nạp vào ngữ cảnh viết bài."""
    if not image_paths_or_urls:
        return []
    idx_all = load_vision_index()
    page_idx = idx_all.setdefault(page_key, {})
    descriptions: List[str] = []
    changed = False

    for img_ref in image_paths_or_urls[:4]:
        s = str(img_ref or "").strip()
        if not s:
            continue
        matched_desc = ""
        # Tìm trong index theo id hoặc tên file
        p_name = Path(s).name if not s.startswith("http") else s
        clean_name = re.sub(r"^(?:branded_|designed_|msgprev_)+", "", p_name)
        prefix_id = clean_name.split("_", 1)[0] if "_" in clean_name else ""

        for k, v in page_idx.items():
            v_name = str(v.get("name") or "")
            if (
                k == s
                or (prefix_id and len(prefix_id) >= 6 and k.startswith(prefix_id))
                or (v_name and v_name in clean_name)
            ):
                matched_desc = str(v.get("description") or "")
                break

        if not matched_desc:
            vis = analyze_single_image_vision(s, clean_name[:32], "selected", brand_context)
            matched_desc = vis.get("description") or ""
            key_store = prefix_id if len(prefix_id) >= 6 else clean_name[:40]
            page_idx[key_store] = {
                "id": key_store,
                "name": clean_name[:40],
                "folder": "selected",
                "description": matched_desc,
                "tags": vis.get("tags") or [],
                "updated_at": int(time.time()),
            }
            changed = True

        if matched_desc:
            descriptions.append(f"[{clean_name[:28]}]: {matched_desc}")

    if changed:
        save_vision_index(idx_all)
    return descriptions


def format_vision_catalog_for_prompt(page_key: str, max_items: int = 35) -> str:
    """Xuất danh bạ mô tả thị giác của kho ảnh để AI biết chính xác từng file chụp gì trước khi chọn ảnh."""
    idx_all = load_vision_index()
    page_idx = idx_all.get(page_key) or {}
    if not page_idx:
        return ""
    lines = ["\n=== DANH BẠ THỊ GIÁC KHO ẢNH (MẮT THẦN AI ĐÃ QUÉT NỘI DUNG TỪNG ẢNH) ==="]
    for i, (fid, meta) in enumerate(page_idx.items()):
        if i >= max_items:
            break
        name = meta.get("name") or fid[:12]
        folder = meta.get("folder") or ""
        desc = meta.get("description") or ""
        tags = ", ".join((meta.get("tags") or [])[:4])
        lines.append(f"- File `{name}` (Thư mục `{folder}`): {desc}" + (f" [Từ khóa: {tags}]" if tags else ""))
    lines.append(
        "=> KHI SẾP YÊU CẦU LẤY ẢNH CỤ THỂ: Hãy đối chiếu Danh bạ Thị giác ở trên và ghi chính xác tên file hoặc từ khóa vào thẻ `[ACTION:USE_DRIVE_MEDIA:<tên_file_1>,<tên_file_2>]` để lấy trúng 100% bức ảnh Sếp muốn.\n"
    )
    return "\n".join(lines)


def align_draft_with_selected_images(
    ai_draft: str,
    user_msg: str,
    selected_images: List[str],
    page_key: str,
    brand_context: str,
) -> str:
    """
    Bước 2 (Vision-Grounded Verification):
    Khi Bot vừa bốc ảnh từ Drive ra mà ở bước 1 AI chưa nhìn thấy trực tiếp bức ảnh đó,
    hàm này cho Grok Vision nhìn trực tiếp các tấm ảnh vừa bốc (`selected_images`)
    để tinh chỉnh lại bài nháp sao cho nội dung mô tả khớp 100% với chi tiết thực tế trong ảnh.
    """
    if not selected_images or not ai_draft:
        return ai_draft
    # Không can thiệp nếu là câu trả lời ngắn không phải bài nháp hoặc là lệnh hệ thống khác
    if len(ai_draft.strip()) < 80 or any(
        tag in ai_draft
        for tag in ("[ACTION:REPLY_INBOX:", "[ACTION:REPLY_COMMENT:", "[ACTION:SCHEDULE_REPORT:", "[ACTION:CLEAR_SCHEDULE:")
    ):
        return ai_draft

    has_pub = "[ACTION:PUBLISH_POST]" in ai_draft
    has_sone_m = re.search(r"(\[\s*ACTION\s*:\s*SCHEDULE_ONE_POST\s*:[^\]]+\])", ai_draft, flags=re.IGNORECASE)
    action_prefix = ""
    body_to_check = ai_draft
    if has_pub:
        action_prefix = "[ACTION:PUBLISH_POST]\n"
        body_to_check = ai_draft.split("[ACTION:PUBLISH_POST]", 1)[-1].strip()
    elif has_sone_m:
        action_prefix = has_sone_m.group(1) + "\n"
        body_to_check = ai_draft.split(has_sone_m.group(1), 1)[-1].strip()

    descs = get_image_vision_descriptions(page_key, selected_images, brand_context=brand_context)
    desc_block = "\n".join(f"- {d}" for d in descs)

    prompt = (
        f"Yêu cầu của Chủ Page: \"{user_msg}\"\n\n"
        f"Hệ thống vừa rút {len(selected_images)} bức ảnh thực tế từ kho ra để đi kèm bài viết. "
        f"Mô tả thị giác thực tế của {len(selected_images)} bức ảnh này:\n{desc_block}\n\n"
        f"Bản nháp hiện tại:\n\"\"\"\n{body_to_check}\n\"\"\"\n\n"
        "NHIỆM VỤ CỦA BẠN:\n"
        "1. Hãy NHÌN TRỰC TIẾP vào các bức ảnh đính kèm qua Vision.\n"
        "2. Kiểm tra xem bản nháp hiện tại có mô tả đúng những món ăn / hình ảnh / bối cảnh xuất hiện trong ảnh đính kèm không.\n"
        "3. Giữ nguyên cấu trúc, giọng văn thương hiệu, thông tin liên hệ/chữ ký của bản nháp, NHƯNG hãy tinh chỉnh các chi tiết miêu tả hình ảnh trong bài sao cho KHỚP 100% với những gì nhìn thấy thực tế trong bức ảnh đính kèm (tuyệt đối không để ảnh chụp một kiểu mà bài lại tả món khác).\n"
        "4. Không dùng dấu sao (*, **), không dùng ký tự gạch ngang dài (em dash). Xuất trực tiếp nội dung phản hồi hoàn chỉnh gửi cho Chủ Page."
    )
    refined = grok_engine.call_grok_chat(
        prompt=prompt,
        system_prompt=f"Bạn là Giám đốc Sáng tạo & Kiểm duyệt Thị giác của {brand_context}. Đảm bảo nội dung bài viết khớp 100% với hình ảnh thực tế đính kèm.",
        temperature=0.45,
        max_tokens=1500,
        image_urls=selected_images[:3],
    )
    if refined and len(refined.strip()) > 60:
        clean_ref = refined.strip()
        if action_prefix and not clean_ref.startswith("[ACTION:"):
            return f"{action_prefix}{clean_ref}"
        return clean_ref
    return ai_draft
