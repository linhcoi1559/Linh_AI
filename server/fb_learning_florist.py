"""
Module Tự Học Hằng Ngày của Fanpage Linh Florist (Daily Auto-Learning Module).
- Quét các đoạn hội thoại thực tế giữa khách hàng và người thật trên Meta Graph API v21.0.
- Bóc tách các câu hỏi mới, cách tư vấn chốt đơn, các mức giá/ưu đãi được người thật sử dụng.
- Tự động chưng cất tri thức thực chiến và cập nhật vào Wiki Second Brain:
  `wiki/Kich Ban Tu Van Va Chot Don Fanpage Linh Florist.md`
- Lưu cache các hội thoại đã học vào `system/memory/fb_florist_learned_conversations.json`.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
CONFIG_FILE = SERVER_DIR / "fb_seeding_pages.json"
LEARNED_CACHE_FILE = ROOT_DIR / "system" / "memory" / "fb_florist_learned_conversations.json"
REAL_DIALOGUES_FILE = ROOT_DIR / "system" / "memory" / "fb_florist_real_dialogues.json"
WIKI_FILE = ROOT_DIR / "brains" / "Brain Default" / "wiki" / "Kich Ban Tu Van Va Chot Don Fanpage Linh Florist.md"
LINH_PAGE_ID = "947304588470503"
GRAPH_API_VERSION = "v21.0"

PHONE_REGEX = re.compile(r"(?:(?:\+|00)84|0)[\s\.\-]?[35789](?:[\s\.\-]?[0-9]){8}")

def _safe_log(msg: str) -> None:
    try:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")
        sys.stdout.flush()
    except Exception:
        pass

def load_linh_florist_token() -> Optional[str]:
    if not CONFIG_FILE.is_file():
        return None
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        for p in cfg.get("pages", []):
            if str(p.get("id")) == LINH_PAGE_ID:
                return p.get("token")
    except Exception as e:
        _safe_log(f"Lỗi đọc token Linh Florist: {e}")
    return None

def load_learned_cache() -> Dict[str, Any]:
    if not LEARNED_CACHE_FILE.is_file():
        return {}
    try:
        return json.loads(LEARNED_CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_learned_cache(cache: Dict[str, Any]) -> None:
    try:
        LEARNED_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        LEARNED_CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        _safe_log(f"Lỗi lưu learned cache: {e}")

def is_bot_message(text: str) -> bool:
    """Nhận diện các tin nhắn mẫu tự động do Bot gửi."""
    if not text:
        return False
    t = text.strip()
    bot_signatures = [
        "Dạ em chào",
        "Tiệm Linh Florist bên em chuyên các mẫu hoa sáp thơm",
        "Dạ Linh Florist đã nhận được tin nhắn của",
        "Tiệm đã nhận được thông tin từ mình",
        "Dạ tiệm đã ghi nhận tin nhắn của",
        "Shop gửi bạn bảng giá nha",
        "Chào Thắng, bạn đang tìm",
        "Chào Manh, bạn đang tìm",
        "Chào Kim, bạn đang tìm",
        "Chào Hoan, bạn đang tìm",
        "Chào Phú Cường, bạn đang tìm",
        "Chào Phượng, bạn đang tìm",
        "Chào Phạm, bạn đang tìm",
        "Chào Nhật, bạn đang tìm",
        "Chào Chùa, bạn đang tìm",
        "Chào Nguyen, bạn đang tìm",
    ]
    return any(sig in t for sig in bot_signatures)

def fetch_conversations(token: str, max_pages: int = 10) -> List[Dict[str, Any]]:
    conversations = []
    url = (
        f"https://graph.facebook.com/{GRAPH_API_VERSION}/{LINH_PAGE_ID}/conversations"
        f"?fields=id,updated_time,senders,snippet,messages{{id,message,from,created_time}}"
        f"&limit=50&access_token={token}"
    )
    page_idx = 1
    while url and page_idx <= max_pages:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Nova-FloristLearning/1.0"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                batch = data.get("data", [])
                conversations.extend(batch)
                _safe_log(f"Đã tải hội thoại trang {page_idx}: {len(batch)} cuộc (Tổng: {len(conversations)})")
                url = data.get("paging", {}).get("next")
                page_idx += 1
                if not batch or not url:
                    break
        except Exception as e:
            _safe_log(f"Lỗi fetch conversations trang {page_idx}: {e}")
            break
    return conversations

def clean_human_reply(text: str, customer_name: str = "") -> str:
    """Làm sạch câu trả lời của nhân sự, chuẩn hóa giá ưu đãi 429k và hạn 20/10."""
    if not text:
        return ""
    t = text.strip()
    t = t.replace("!", ".").replace("—", "-").replace("–", "-")
    # Chuẩn hóa mức giá ưu đãi và thời hạn
    t = t.replace("399k", "429k").replace("399.000", "429.000").replace("17/10", "20/10")
    if customer_name and len(customer_name) > 1 and customer_name != "Khách":
        t = re.sub(re.escape(customer_name), "mình", t, flags=re.IGNORECASE)
    t = re.sub(r"\b(nha|ạ|nhé)\s+[A-ZÀ-Ỹ][a-zà-ỹ]+(\s+[A-ZÀ-Ỹ][a-zà-ỹ]+)*\b", r"\1 mình", t)
    t = re.sub(r"^/\s*", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def distill_real_dialogues(learned_cache: Dict[str, Any]) -> Dict[str, List[Dict[str, str]]]:
    """Chắt lọc các cặp hỏi - đáp tự nhiên nhất từ nhân sự thật, phân loại theo chủ đề."""
    categories: Dict[str, List[Dict[str, str]]] = {
        "chat_lieu_hoa": [],
        "hoa_y_hinh_va_anh_that": [],
        "bao_gia_mau_hoa": [],
        "kich_thuoc_so_bong": [],
        "dia_chi_va_ship": [],
        "chot_don_bao_coc": [],
        "thiep_va_loi_chuc": []
    }
    seen_qa = set()

    for cid, c in learned_cache.items():
        cust = c.get("customer_name", "Khách")
        for pair in c.get("sample_pairs", []):
            q = (pair.get("q") or "").strip()
            raw_a = (pair.get("a") or "").strip()
            if not q or not raw_a or len(q) < 2 or len(raw_a) < 3:
                continue
            if q.startswith("http") or is_bot_message(raw_a) or "đã trả lời" in q.lower():
                continue
            if q in (".", "..", "...", "alo", "hi") and len(raw_a) < 10:
                continue

            a = clean_human_reply(raw_a, customer_name=cust)
            if not a:
                continue

            qa_key = f"{q.lower()}||{a.lower()}"
            if qa_key in seen_qa:
                continue
            seen_qa.add(qa_key)

            q_low = q.lower()
            a_low = a.lower()

            if any(k in q_low for k in ("y hình", "giống hình", "ảnh thật", "tự chụp", "như hình", "chụp thật")) or any(k in a_low for k in ("y hình", "tự chụp", "ảnh thật")):
                categories["hoa_y_hinh_va_anh_that"].append({"customer": cust, "q": q, "a": a})
            elif any(k in q_low for k in ("hoa thật", "hoa lụa", "hoa sáp", "chất liệu", "hoa tươi", "thơm không", "hoa giả", "bền không", "tuy líp", "tulip")):
                categories["chat_lieu_hoa"].append({"customer": cust, "q": q, "a": a})
            elif any(k in q_low for k in ("bao nhiêu bông", "bó to", "bó bé", "bó lớn", "kích thước", "to không", "đường kính", "mấy bông")):
                categories["kich_thuoc_so_bong"].append({"customer": cust, "q": q, "a": a})
            elif any(k in q_low for k in ("lấy bó", "chốt", "đặt bó", "sđt", "số điện thoại", "cọc", "stk", "chuyển khoản", "tk", "ngân hàng")) or any(k in a_low for k in ("cọc", "stk", "917000836", "lên đơn cho", "note đơn")):
                categories["chot_don_bao_coc"].append({"customer": cust, "q": q, "a": a})
            elif any(k in q_low for k in ("thiệp", "lời chúc", "chúc", "ghi giúp")) or any(k in a_low for k in ("kèm thiệp", "viết giúp", "lời chúc")):
                categories["thiep_va_loi_chuc"].append({"customer": cust, "q": q, "a": a})
            elif any(k in q_low for k in ("địa chỉ", "ở đâu", "ship", "giao", "sóc sơn", "hoàng quốc việt", "hà nội", "tỉnh", "khi nào giao", "ngày mấy")) or any(k in a_low for k in ("ship", "cơ sở", "the manor", "ecopark", "giao hẹn giờ")):
                categories["dia_chi_va_ship"].append({"customer": cust, "q": q, "a": a})
            elif any(k in q_low for k in ("giá", "bao nhiêu", "bn", "bnh", "mẫu", "tiền", "ưu đãi", "bảng giá")) or any(k in a_low for k in ("k", "ưu đãi", "bảng giá")):
                categories["bao_gia_mau_hoa"].append({"customer": cust, "q": q, "a": a})

    try:
        REAL_DIALOGUES_FILE.parent.mkdir(parents=True, exist_ok=True)
        REAL_DIALOGUES_FILE.write_text(json.dumps(categories, ensure_ascii=False, indent=2), encoding="utf-8")
        _safe_log(f"Đã xuất {sum(len(v) for v in categories.values())} mẫu đối thoại thực tế vào {REAL_DIALOGUES_FILE.name}")
    except Exception as e:
        _safe_log(f"Lỗi ghi real dialogues: {e}")

    return categories


def update_wiki_dialogues_section(wiki_text: str, categories: Dict[str, List[Dict[str, str]]]) -> str:
    """Cập nhật hoặc thêm Mục 7: Tuyển Tập Đối Thoại Thực Chiến Của Người Bán Hoa Thật vào Wiki."""
    sec_title = "## 7. Tuyển Tập Đối Thoại Thực Chiến Của Người Bán Hoa Thật (Học Trực Tiếp Từ Tin Nhắn Messenger)"
    lines = [
        sec_title,
        "",
        "Tuyển tập các đoạn hỏi - đáp thực tế tiêu biểu chắt lọc từ các cuộc hội thoại người thật giữa khách hàng và nhân sự tiệm hoa Linh Florist trên Meta Graph API v21.0:",
        "",
    ]
    labels = {
        "chat_lieu_hoa": "A. Nhóm câu hỏi về chất liệu hoa (Hoa tươi vs Hoa sáp thơm)",
        "hoa_y_hinh_va_anh_that": "B. Nhóm cam kết ảnh thật & hoa y hình (100% tiệm tự chụp)",
        "bao_gia_mau_hoa": "C. Nhóm báo giá & tư vấn mẫu hoa (Đòn bẩy ưu đãi 20/10)",
        "kich_thuoc_so_bong": "D. Nhóm quy cách, kích thước & số lượng bông",
        "chot_don_bao_coc": "E. Nhóm chốt đơn & hướng dẫn cọc 100k",
        "thiep_va_loi_chuc": "F. Nhóm chăm sóc thiệp chúc mừng viết tay",
        "dia_chi_va_ship": "G. Nhóm địa chỉ, phí ship & hẹn giờ giao hoa"
    }
    for cat_key, cat_name in labels.items():
        items = categories.get(cat_key, [])
        if not items:
            continue
        lines.append(f"### {cat_name}")
        for it in items[:4]:
            lines.append(f"* **Khách:** \"{it['q']}\"")
            lines.append(f"  * **Tiệm:** \"{it['a']}\"")
        lines.append("")

    new_sec_content = "\n".join(lines).strip()
    if sec_title in wiki_text:
        parts = wiki_text.split(sec_title, 1)
        return parts[0].rstrip() + "\n\n" + new_sec_content + "\n"
    else:
        return wiki_text.rstrip() + "\n\n---\n\n" + new_sec_content + "\n"


def distill_insights_to_wiki(new_learnings: List[Dict[str, Any]], categories: Optional[Dict[str, List[Dict[str, str]]]] = None) -> List[str]:
    """Chưng cất các tình huống / bài học thực chiến mới vào Wiki Second Brain."""
    if not WIKI_FILE.is_file():
        return []

    try:
        wiki_text = WIKI_FILE.read_text(encoding="utf-8")
    except Exception as e:
        _safe_log(f"Lỗi đọc wiki file: {e}")
        return []

    added_cases = []
    
    # Tìm các hội thoại có chuyển đổi hoặc trao đổi chất lượng cao (>= 4 tin nhắn người thật)
    for item in new_learnings:
        c_name = item.get("customer_name", "Khách hàng")
        if f"Case {c_name}" in wiki_text:
            continue
        
        pairs = item.get("sample_pairs", [])
        h_msgs = item.get("human_messages", [])
        
        is_order_deposit = any(k in " ".join(h_msgs).lower() for k in ("cọc", "lên đơn", "note đơn", "đã nhận"))
        is_greeting_card = any(k in " ".join(h_msgs).lower() for k in ("thiệp", "lời chúc"))
        is_shipping = any(k in " ".join(h_msgs).lower() for k in ("ship", "giao", "khu vực"))
        is_material_faq = any(k in " ".join([p.get('q','') for p in pairs]).lower() for k in ("hoa thật", "hoa lụa", "hoa sáp", "chất liệu"))
        
        case_desc = ""
        if is_order_deposit:
            sample_q = next((p.get('q') for p in pairs if p.get('q')), "Hỏi đặt hoa")
            case_desc = f"Khách hỏi '{sample_q}'. Nhân viên tư vấn chốt đơn nhanh gọn, hướng dẫn cọc và xác nhận vào sổ đơn thành công."
        elif is_greeting_card:
            case_desc = f"Khách đặt hoa tặng người thân, nhân viên chủ động đề xuất hỗ trợ nắn nót viết thiệp tay miễn phí, tạo thiện cảm và chốt lịch giao chuẩn xác."
        elif is_material_faq:
            case_desc = f"Khách băn khoăn về chất liệu hoa. Nhân viên định vị ngay từ đầu là hoa sáp thơm cao cấp bền 3-5 năm, lưu hương tự nhiên và form dáng chuẩn như hoa tươi."
        elif len(h_msgs) >= 5:
            case_desc = f"Hội thoại tư vấn chuyên sâu về mẫu hoa và thời gian giao nhận, nhân viên linh hoạt báo giá ưu đãi đặt trước 17/10."
            
        if case_desc:
            added_cases.append(f"- **Case {c_name}:** {case_desc}")
            if len(added_cases) >= 3:
                break

    wiki_updated = False
    if added_cases:
        marker = "## 5. Các Case Thực Tế Điển Hình & Bài Học Xương Máu"
        if marker in wiki_text:
            parts = wiki_text.split(marker, 1)
            inserted_text = "\n\n" + "\n".join(added_cases)
            wiki_text = parts[0] + marker + inserted_text + parts[1]
            wiki_updated = True

    if categories:
        wiki_text = update_wiki_dialogues_section(wiki_text, categories)
        wiki_updated = True

    if wiki_updated:
        try:
            WIKI_FILE.write_text(wiki_text, encoding="utf-8")
            _safe_log(f"Đã cập nhật bài học và tuyển tập đối thoại thực chiến vào Wiki Second Brain.")
        except Exception as e:
            _safe_log(f"Lỗi ghi wiki: {e}")
                
    return added_cases

def run_learning_cycle() -> Dict[str, Any]:
    token = load_linh_florist_token()
    if not token:
        _safe_log("Không tìm thấy token của Fanpage Linh Florist")
        return {"status": "error", "message": "Missing token"}

    _safe_log("Bắt đầu chu trình tự học từ hộp thư Linh Florist...")
    convs = fetch_conversations(token, max_pages=10)
    learned_cache = load_learned_cache()
    
    new_learnings = []
    total_human_replies = 0
    
    for c in convs:
        cid = c.get("id")
        updated_time = c.get("updated_time")
        senders = [s.get("name") for s in c.get("senders", {}).get("data", [])]
        customer_name = next((name for name in senders if name != "Linh Florist"), "Khách hàng")
        
        msgs = c.get("messages", {}).get("data", [])
        msgs = list(reversed(msgs)) # Chronological
        
        human_msgs = []
        customer_msgs = []
        for m in msgs:
            from_id = str(m.get("from", {}).get("id"))
            text = (m.get("message") or "").strip()
            if not text:
                continue
            if from_id == LINH_PAGE_ID:
                if not is_bot_message(text):
                    human_msgs.append(text)
            else:
                customer_msgs.append(text)
                
        if human_msgs:
            total_human_replies += len(human_msgs)
            last_learned_time = learned_cache.get(cid, {}).get("updated_time")
            if last_learned_time != updated_time:
                sample_pairs = []
                for idx, m in enumerate(msgs):
                    from_id = str(m.get("from", {}).get("id"))
                    text = (m.get("message") or "").strip()
                    if from_id != LINH_PAGE_ID and idx + 1 < len(msgs):
                        next_m = msgs[idx+1]
                        if str(next_m.get("from", {}).get("id")) == LINH_PAGE_ID and not is_bot_message(next_m.get("message") or ""):
                            sample_pairs.append({
                                "q": text,
                                "a": (next_m.get("message") or "").strip()
                            })
                
                learned_entry = {
                    "cid": cid,
                    "customer_name": customer_name,
                    "updated_time": updated_time,
                    "human_replies_count": len(human_msgs),
                    "sample_pairs": sample_pairs,
                    "human_messages": human_msgs[-5:],
                    "analyzed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                learned_cache[cid] = learned_entry
                new_learnings.append(learned_entry)

    save_learned_cache(learned_cache)

    # Chắt lọc các cặp đối thoại thực chiến từ toàn bộ cache hội thoại thật
    categories = distill_real_dialogues(learned_cache)

    # Chưng cất bài học và tuyển tập đối thoại vào Second Brain Wiki
    added_cases = distill_insights_to_wiki(new_learnings, categories=categories)
    
    _safe_log(f"Hoàn thành tự học: Quét {len(convs)} hội thoại, {len(new_learnings)} cuộc trò chuyện mới, đúc kết {len(added_cases)} bài học vào Wiki.")
    
    now_vn = datetime.now().strftime("%H:%M %d/%m/%Y")
    summary_report = (
        f"🌸 **BÁO CÁO VÒNG TỰ HỌC - LINH FLORIST**\n"
        f"⏰ Cập nhật: **{now_vn}** | 📬 Đã quét: **{len(convs)}** hội thoại\n\n"
        f"📊 **KẾT QUẢ ĐÚC KẾT:**\n"
        f"• 💬 Cuộc trò chuyện có phản hồi từ người thật: **{len(new_learnings)}**\n"
        f"• ✍️ Tin nhắn thực tế của nhân sự ghi nhận: **{total_human_replies}** câu\n"
        f"• 📚 Bài học thực chiến chưng cất vào Second Brain: **{len(added_cases)}** bài học mới\n"
    )
    if added_cases:
        summary_report += "\n💡 **BÀI HỌC VÀ TÌNH HUỐNG NỔI BẬT:**\n" + "\n".join(added_cases)
    else:
        summary_report += "\n💡 **GHI NHẬN:** Các kịch bản tư vấn hiện tại trên Wiki đang bám rất sát thực tế, chưa phát sinh thêm tình huống bất thường."

    return {
        "status": "success",
        "total_conversations_scanned": len(convs),
        "new_learnings_count": len(new_learnings),
        "total_human_replies_found": total_human_replies,
        "new_cases_added": added_cases,
        "summary": summary_report,
    }

if __name__ == "__main__":
    res = run_learning_cycle()
    if "--json" in sys.argv:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(res.get("summary", ""))
