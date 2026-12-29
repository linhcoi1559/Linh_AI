"""
Module Quản Trị Nội Dung & Auto-Seeding Chuyên Biệt cho 2 Fanpage Ấn Phẩm Phật Giáo Mỹ & Canada:
1. Minh Thư - Ấn Phẩm Tu Tập Phật Giáo tại Mỹ (1339921195874511)
   -> Định vị: "Tĩnh Tâm & Chép Kinh Báo Hiếu Nơi Xa Xứ" (70% Sổ Tay Chép Kinh In Mờ & Sách Tụng Chữ Lớn + 30% Lư Hương Hoa Sen & Nụ Trầm).
2. Nova Mỹ & Canada - Ấn Phẩm Phật Giáo (1293432987196142)
   -> Định vị: "Không Gian Thiền Trà, Trầm Hương & An Gia Bắc Mỹ" (70% Lư Hương Hoa Sen & Nụ Trầm/Bách Xanh/Ngọc Am + 30% Sổ Tay Chép Kinh).

Nhiệm vụ cốt lõi:
- Chống trùng lặp 100% nội dung giữa 2 Page, bản địa hóa sâu theo đời sống tâm linh của kiều bào Việt Nam tại Mỹ (California, Texas, Colorado, Massachusetts, Illinois, Georgia...) và Canada (Ontario, Quebec...).
- Tự động xuất bản theo 2 khung giờ vàng Bắc Mỹ (08:30 - 10:30 sáng giờ VN = Tối Bắc Mỹ; 20:00 - 22:00 tối giờ VN = Sáng Bắc Mỹ).
- Tự động kích hoạt Auto-Seeding kịch bản Phật tử Việt kiều Mỹ & Canada (Social Proof) cho cả bài đăng mới và các bài trên tường chưa có bình luận.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import fb_seeding
import grok_engine
import secrets_store

GRAPH_API_VERSION = "v21.0"
GRAPH_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
PHOTOS_DIR = ROOT_DIR / "system" / "memory" / "us_tam_linh_photos"
STATE_FILE = ROOT_DIR / "data" / "us_canada_spiritual_curator_state.json"

US_SPIRITUAL_PAGES: Dict[str, Dict[str, Any]] = {
    "minh_thu_us": {
        "page_id": "1339921195874511",
        "name": "Minh Thư - Ấn Phẩm Tu Tập Phật Giáo tại Mỹ",
        "brand_short": "Minh Thư",
        "positioning": "Tĩnh Tâm & Chép Kinh Báo Hiếu Nơi Xa Xứ",
        "pillars": [
            {
                "key": "dharma_reflection_patience",
                "content_type": "value_80",
                "title": "Chiêm nghiệm Phật pháp: Học cách buông xả và giữ chữ Nhẫn giữa dòng đời vội vã",
                "photos": ["12_vong_tay_108_hat_size_6_8_10_12li.jpg", "15_lu_huong_hoa_sen_chinh_dien.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy chia sẻ triết lý sống tỉnh thức và chữ Nhẫn trong nhà Phật (Value Content 100%, không nhắc bán hàng): "
                    "nhắc nhở bản thân giữa những bộn bề nơi đất khách biết dừng lại một nhịp thở, bớt một lời hơn thua, giữ lòng bao dung để bình an tự nở hoa từ bên trong."
                ),
            },
            {
                "key": "dharma_filial_gratitude",
                "content_type": "value_80",
                "title": "Tâm sự đạo làm con nơi xa xứ: Nhớ giọng cha mẹ già và lời cầu nguyện bình an về quê nhà",
                "photos": ["20_sach_tung_9_bai_chu_lon_bia_cung.jpg", "01_combo_5_cuon_ban_tho_phat.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy chạm vào cảm xúc hiếu đạo của người con xa quê (Value Content 100%, không nhắc bán hàng): "
                    "những cuộc điện thoại ngắn hỏi thăm cha mẹ khi trái múi giờ, nỗi thương cha mẹ tuổi già và tâm nguyện sống tử tế, tích phước lành hồi hướng cho đấng sinh thành luôn khỏe mạnh."
                ),
            },
            {
                "key": "dharma_mindful_speech",
                "content_type": "value_80",
                "title": "Tu tâm từ lời ăn tiếng nói: Giữ ái ngữ để gia đạo êm ấm và tâm hồn nhẹ nhõm",
                "photos": ["18_combo_lu_huong_sen_va_hop_50_nu_bach_xanh.jpg", "12_vong_tay_108_hat_size_6_8_10_12li.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy chia sẻ lời Phật dạy về khẩu nghiệp và ái ngữ trong gia đình, công việc (Value Content 100%, không nhắc bán hàng): "
                    "sau một ngày đi làm nhiều áp lực, về đến nhà biết nói với nhau một lời dịu dàng, biết lắng nghe và thông cảm chính là sự tu tập thiết thực nhất."
                ),
            },
            {
                "key": "dharma_letting_go_peace",
                "content_type": "value_80",
                "title": "Hạnh phúc giản dị bắt đầu từ khoảnh khắc biết buông bớt những lo toan không tên",
                "photos": ["15_lu_huong_hoa_sen_chinh_dien.jpg", "02_can_canh_in_mo_va_but_chep.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy chữa lành tâm thức (Value Content 100%, không nhắc bán hàng): "
                    "có những chuyện càng nghĩ nhiều đêm càng dài; học cách khép lại chuyện đã qua, trân quý hiện tại bên tách trà ấm và giấc ngủ bình yên sau một ngày lao động vất vả."
                ),
            },
            {
                "key": "storytelling_sutra_evening_us",
                "content_type": "storytelling_20",
                "title": "Khoảng lặng bình yên 15 phút mỗi tối bên trang Sổ Tay Chép Kinh dưới ánh đèn vàng",
                "photos": ["05_combo_5_cuon_va_but_vong_tay.jpg", "02_can_canh_in_mo_va_but_chep.jpg"],
                "prompt_angle": (
                    "Tản văn Storytelling kể câu chuyện đời thường sau giờ tan làm: tắt bớt đèn lớn, mở trang giấy ngà dày dặn và đi từng nét bút chậm rãi theo dòng Kinh Vu Lan, Kinh Địa Tạng. "
                    "Cuối phần tiếng Việt gieo duyên nhẹ nhàng 1 câu dành cho quý đồng hương muốn tìm bộ Sổ Tay Chép Kinh in mờ cho góc tĩnh tâm tại gia."
                ),
            },
        ],
    },
    "nova_us": {
        "page_id": "1293432987196142",
        "name": "Nova - Ấn Phẩm Phật Giáo tại Canada",
        "brand_short": "Nova",
        "positioning": "Không Gian Thiền Trà, Trầm Hương & Chép Kinh An Gia Tại Canada",
        "pillars": [
            {
                "key": "dharma_warmth_home_canada",
                "content_type": "value_80",
                "title": "Giữ ngọn lửa bình yên và hơi ấm tình thân trong ngôi nhà Việt giữa xứ lạnh",
                "photos": ["15_lu_huong_hoa_sen_chinh_dien.jpg", "14_bo_3_hop_nu_xong_tram_ngoc_am_bach_xanh.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy chia sẻ giá trị tâm linh và sự gắn kết gia đình nơi xứ lạnh (Value Content 100%, không nhắc bán hàng): "
                    "ngoài trời càng lạnh, sự bao dung, nhường nhịn và ấm áp giữa những người thân trong nhà càng trở nên quý giá biết bao."
                ),
            },
            {
                "key": "dharma_mindfulness_canada",
                "content_type": "value_80",
                "title": "Chiêm nghiệm Phật pháp: Gieo hạt giống thiện lành từ những điều nhỏ bé mỗi ngày",
                "photos": ["12_vong_tay_108_hat_size_6_8_10_12li.jpg", "01_combo_5_cuon_ban_tho_phat.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy chia sẻ giá trị tâm linh và chánh niệm (Value Content 100%, không nhắc bán hàng): "
                    "bình an không phải đợi đến khi hết bận rộn mới đi tìm, mà bắt đầu từ một hơi thở sâu, một suy nghĩ thiện lành và sự biết ơn những gì đang hiện hữu."
                ),
            },
            {
                "key": "dharma_compassion_parents_canada",
                "content_type": "value_80",
                "title": "Niềm an ủi của cha mẹ lớn tuổi nơi xa quê: Khi con cái biết sống chậm lại và lắng nghe",
                "photos": ["20_sach_tung_9_bai_chu_lon_bia_cung.jpg", "15_lu_huong_hoa_sen_chinh_dien.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy về đạo hiếu và sự thấu cảm với ông bà, cha mẹ lớn tuổi đang sống cùng con cháu nơi xứ lạnh (Value Content 100%, không nhắc bán hàng): "
                    "dành thời gian trò chuyện, pha cho cha mẹ tách trà ấm và giữ không gian thờ tự trang nghiêm giúp ông bà luôn thấy ấm lòng như ở quê hương."
                ),
            },
            {
                "key": "dharma_inner_stillness_canada",
                "content_type": "value_80",
                "title": "Bình thản trước được mất, khen chê để giữ trọn sự tự tại trong tâm hồn",
                "photos": ["18_combo_lu_huong_sen_va_hop_50_nu_bach_xanh.jpg", "05_combo_5_cuon_va_but_vong_tay.jpg"],
                "prompt_angle": (
                    "Bài viết thuần túy quán chiếu nội tâm (Value Content 100%, không nhắc bán hàng): "
                    "học cách mỉm cười đón nhận mọi nhân duyên đến đi, sống chân thật và khiêm nhường để mỗi tối khi khép cửa phòng lại, lòng mình luôn thanh thản."
                ),
            },
            {
                "key": "storytelling_incense_tea_canada",
                "content_type": "storytelling_20",
                "title": "Góc thiền trà ấm áp ngày lạnh: Một tách trà nóng, một nụ trầm mộc và vài trang kinh chép tay",
                "photos": ["18_combo_lu_huong_sen_va_hop_50_nu_bach_xanh.jpg", "05_combo_5_cuon_va_but_vong_tay.jpg"],
                "prompt_angle": (
                    "Tản văn Storytelling giàu hình ảnh về góc tĩnh tâm buổi tối ngày lạnh: đặt một nụ Bách Xanh hoặc Trầm Hương tự nhiên vào chiếc lư gốm hoa sen, ngắm làn khói mỏng bên tách trà nóng và trang sổ chép kinh. "
                    "Cuối phần tiếng Việt gieo duyên nhẹ nhàng 1 câu cho quý đồng hương muốn chăm chút góc thiền trà và tĩnh tâm tại gia."
                ),
            },
        ],
    },
}


def load_state() -> Dict[str, Any]:
    if STATE_FILE.is_file():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"published_posts": [], "seeded_post_ids": [], "last_publish_by_page": {}, "pillar_idx_by_page": {}}


def save_state(st: Dict[str, Any]) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"[us_canada_spiritual_curator] Lỗi lưu state: {e}", file=sys.stderr)


AUTO_PUBLISH_DEFAULT: bool = False  # Mặc định tạm dừng theo chỉ đạo của Quản trị viên


def is_publish_enabled() -> bool:
    """Kiểm tra trạng thái kích hoạt tự động đăng bài trên 2 Fanpage Tâm Linh Mỹ & Canada.

    Đọc từ state file data/us_canada_spiritual_curator_state.json để cho phép bật/tắt động.
    Mặc định: False khi Quản trị viên chỉ đạo tạm dừng.
    """
    st = load_state()
    return bool(st.get("auto_publish_enabled", AUTO_PUBLISH_DEFAULT))


def set_publish_enabled(enabled: bool, note: str = "") -> None:
    """Cập nhật trạng thái bật/tắt tự động đăng bài vào state file."""
    st = load_state()
    st["auto_publish_enabled"] = bool(enabled)
    st["auto_publish_updated_at"] = datetime.now().isoformat()
    if note:
        st["auto_publish_note"] = note
    save_state(st)


def resolve_us_page_tokens() -> Dict[str, str]:
    """Lấy Page Access Token cho 2 Fanpage Tâm linh Mỹ & Canada từ fb_seeding_pages.json hoặc .oauth_mcp.json."""
    tokens: Dict[str, str] = {}
    target_ids = {cfg["page_id"] for cfg in US_SPIRITUAL_PAGES.values()}

    s_cfg = fb_seeding.load_config()
    pages_list = s_cfg.get("pages", [])
    for p in pages_list:
        pid = str(p.get("id") or p.get("page_id") or "").strip()
        ptok = str(p.get("token") or p.get("access_token") or "").strip()
        if pid in target_ids and ptok:
            tokens[pid] = ptok

    if len(tokens) == len(target_ids):
        return tokens

    oauth_file = SERVER_DIR / ".oauth_mcp.json"
    if oauth_file.is_file():
        try:
            oauth_data = json.loads(oauth_file.read_text(encoding="utf-8"))
            updated_seeding = False
            with httpx.Client(timeout=15.0, trust_env=False) as client:
                for _, entry in oauth_data.items():
                    if not isinstance(entry, dict) or not entry.get("access_token"):
                        continue
                    u_tok = secrets_store.decrypt(entry["access_token"]) if str(entry["access_token"]).startswith("enc:") else str(entry["access_token"])
                    if not u_tok:
                        continue
                    for pid in target_ids:
                        if pid in tokens:
                            continue
                        r = client.get(
                            f"{GRAPH_URL}/{pid}",
                            params={"fields": "id,name,category,access_token", "access_token": u_tok},
                        )
                        if r.status_code == 200:
                            jd = r.json()
                            ptok = str(jd.get("access_token") or "").strip()
                            pname = str(jd.get("name") or "").strip()
                            if ptok:
                                tokens[pid] = ptok
                                existing = next((x for x in pages_list if str(x.get("id") or x.get("page_id")) == pid), None)
                                if existing:
                                    existing["token"] = ptok
                                    existing["access_token"] = ptok
                                    existing["enabled"] = False
                                    existing["squad"] = "brand_host"
                                else:
                                    pages_list.append({
                                        "id": pid,
                                        "page_id": pid,
                                        "name": pname or f"US Spiritual Page {pid}",
                                        "page_name": pname or f"US Spiritual Page {pid}",
                                        "category": str(jd.get("category") or "Ấn phẩm Phật giáo"),
                                        "token": ptok,
                                        "access_token": ptok,
                                        "persona": "Fanpage Ấn Phẩm Phật Giáo Mỹ & Canada",
                                        "squad": "brand_host",
                                        "tone": "Ấm áp, trang nghiêm, lễ phép",
                                        "enabled": False,
                                    })
                                updated_seeding = True
            if updated_seeding:
                s_cfg["pages"] = pages_list
                fb_seeding.save_config(s_cfg)
        except Exception as e:
            print(f"[us_canada_spiritual_curator resolve_tokens] {e}", file=sys.stderr)

    return tokens


def harvest_live_page_customer_insights(page_id: str, page_token: str, max_convs: int = 20, max_posts: int = 8) -> Dict[str, Any]:
    """Đọc trực tiếp Inbox và Comment thực tế của khách hàng trên từng Page (Mỹ / Canada) để trích xuất Insight,
    nỗi trăn trở, mối quan tâm và ngôn ngữ đời thực của Phật tử hải ngoại phục vụ sản xuất nội dung sát thực tế."""
    s_cfg = fb_seeding.load_config()
    seeding_ids = {str(x.get("id") or x.get("page_id") or "").strip() for x in s_cfg.get("pages", [])}
    seeding_ids.add(page_id)

    inbox_samples: List[str] = []
    comment_samples: List[str] = []
    topic_counts: Dict[str, int] = {
        "so_chep_kinh_5_cuon": 0,
        "kinh_tung_chu_lon_cho_cha_me": 0,
        "lu_huong_sen_va_nu_tram": 0,
        "vong_tram_108_hat": 0,
        "cau_an_cha_me_gia_dao": 0,
        "tinh_tam_sau_gio_lam": 0,
    }

    def _scan_topics(text: str) -> None:
        tl = text.lower()
        if any(w in tl for w in ("chép kinh", "sổ tay", "in mờ", "5 cuốn", "bút nhũ")):
            topic_counts["so_chep_kinh_5_cuon"] += 1
        if any(w in tl for w in ("chữ lớn", "mắt yếu", "lớn tuổi", "kinh tụng", "cha mẹ", "mẹ", "bố", "ba má")):
            topic_counts["kinh_tung_chu_lon_cho_cha_me"] += 1
        if any(w in tl for w in ("lư hương", "nụ trầm", "bách xanh", "ngọc am", "xông trầm", "mùi hương")):
            topic_counts["lu_huong_sen_va_nu_tram"] += 1
        if any(w in tl for w in ("vòng", "108 hạt", "chuỗi hạt", "cổ tay")):
            topic_counts["vong_tram_108_hat"] += 1
        if any(w in tl for w in ("bình an", "cầu an", "sức khỏe", "gia đình", "quê nhà", "hồi hướng")):
            topic_counts["cau_an_cha_me_gia_dao"] += 1
        if any(w in tl for w in ("đi làm", "mệt", "tĩnh tâm", "buổi tối", "ngủ ngon", "nhẹ lòng")):
            topic_counts["tinh_tam_sau_gio_lam"] += 1

    try:
        with httpx.Client(timeout=20.0, trust_env=False) as client:
            r_conv = client.get(
                f"{GRAPH_URL}/{page_id}/conversations",
                params={
                    "fields": "messages.limit(6){from,message,created_time}",
                    "limit": max_convs,
                    "access_token": page_token,
                },
            )
            if r_conv.status_code == 200:
                for conv in r_conv.json().get("data", []):
                    for m in (conv.get("messages") or {}).get("data", []):
                        sender_id = str((m.get("from") or {}).get("id") or "").strip()
                        txt = str(m.get("message") or "").strip()
                        if sender_id and sender_id not in seeding_ids and 12 <= len(txt) <= 280:
                            if not txt.startswith("http"):
                                _scan_topics(txt)
                                if len(inbox_samples) < 12:
                                    inbox_samples.append(txt.replace("\n", " "))

            r_posts = client.get(
                f"{GRAPH_URL}/{page_id}/posts",
                params={
                    "fields": "comments.limit(15){from,message,created_time}",
                    "limit": max_posts,
                    "access_token": page_token,
                },
            )
            if r_posts.status_code == 200:
                for post in r_posts.json().get("data", []):
                    for c in (post.get("comments") or {}).get("data", []):
                        sender_id = str((c.get("from") or {}).get("id") or "").strip()
                        txt = str(c.get("message") or "").strip()
                        if sender_id not in seeding_ids and 10 <= len(txt) <= 240:
                            _scan_topics(txt)
                            if len(comment_samples) < 10:
                                comment_samples.append(txt.replace("\n", " "))
    except Exception as e:
        print(f"[harvest_live_page_customer_insights] {e}", file=sys.stderr)

    sorted_topics = [k for k, v in sorted(topic_counts.items(), key=lambda x: x[1], reverse=True) if v > 0]
    return {
        "page_id": page_id,
        "updated_at": datetime.now().isoformat(),
        "top_topics": sorted_topics[:4],
        "topic_counts": topic_counts,
        "inbox_customer_quotes": inbox_samples[:6],
        "comment_customer_quotes": comment_samples[:6],
    }


def generate_spiritual_post_caption(
    page_cfg: Dict[str, Any],
    pillar: Dict[str, Any],
    customer_insights: Optional[Dict[str, Any]] = None,
) -> str:
    """Dùng xAI Grok biên tập bài đăng Phật giáo theo chuẩn Content Marketing 80/20 & NOVA Humanizer VN,
    kết hợp trực tiếp Insight đọc từ Inbox & Comment thật của khách hàng trên từng Page."""
    brand = page_cfg["brand_short"]
    is_canada = page_cfg.get("page_id") == "1293432987196142"
    content_type = str(pillar.get("content_type") or "value_80")
    hashtags = (
        "#Nova #TramHuongTuNhien #GocThienTra #ZenHome"
        if is_canada
        else "#MinhThu #ChepKinhTaiGia #TamAn #MindfulLiving"
    )

    insight_block = ""
    if customer_insights:
        quotes = (customer_insights.get("inbox_customer_quotes") or [])[:3] + (customer_insights.get("comment_customer_quotes") or [])[:2]
        top_t = ", ".join(customer_insights.get("top_topics") or [])
        if quotes or top_t:
            sample_str = " | ".join(quotes[:4])
            insight_block = (
                f"INSIGHT THỰC TẾ TỪ INBOX & COMMENT KHÁCH HÀNG TRÊN PAGE (dùng để thấu cảm tâm lý độc giả, tuyệt đối không trích dẫn tên riêng hay thông tin mua bán):\n"
                f"- Chủ đề khách đang quan tâm nhất: {top_t or 'tĩnh tâm buổi tối, cầu an cho cha mẹ'}\n"
                f"- Tâm sự/câu hỏi thực tế của khách: {sample_str}\n\n"
            )

    if content_type == "value_80":
        type_instruction = (
            "ĐÂY LÀ BÀI TUYẾN 80% VALUE CONTENT (THUẦN TÂM LINH & CHỮA LÀNH, 0% BÁN HÀNG): "
            "Tuyệt đối KHÔNG nhắc tên sản phẩm, KHÔNG gắn lời mời mua hàng hay nhắn tin cho tiệm. "
            "Tập trung 100% vào sự đồng cảm, triết lý Phật pháp ứng dụng và lời chúc bình an sâu lắng."
        )
    else:
        type_instruction = (
            f"ĐÂY LÀ BÀI TUYẾN 20% SOFT-STORYTELLING ẤN PHẨM: "
            f"Kể câu chuyện cảm xúc về góc tĩnh tâm buổi tối sau giờ làm việc (ánh đèn vàng ấm, trang kinh chép tay hoặc làn khói trầm bên tách trà). "
            f"Kết đoạn tiếng Việt bằng đúng 1 câu gieo duyên nhẹ nhàng, tinh tế ('Quý đồng hương hữu duyên muốn tìm ... cho góc tĩnh tâm tại nhà, cứ nhắn cho {brand} nhé ạ. 🙏')."
        )

    prompt = (
        f"Bạn là Senior Content Marketer kiêm người viết tản văn Phật giáo & Chữa lành song ngữ (Việt - Anh) cho trang '{page_cfg['name']}'.\n"
        f"Chủ đề cảm hứng hôm nay: {pillar['title']} ({pillar.get('prompt_angle', '')})\n"
        f"{type_instruction}\n\n"
        f"{insight_block}"
        f"QUY TẮC BẮT BUỘC (CHỐNG VĂN MẪU AI & CHỐNG BÁN HÀNG LỘ LIỄU - NOVA HUMANIZER VN):\n"
        f"1. Phần Tiếng Việt (khoảng 90 - 130 chữ, chia 3 đoạn ngắn thoáng mắt): Viết như một lời tâm sự, chiêm nghiệm đời thường sau giờ làm việc nơi xa quê. Đi thẳng vào một khoảnh khắc nhỏ có thật.\n"
        f"2. Phần Tiếng Anh cuối bài (2 - 3 câu ngắn gọn, giàu chất thơ và cảm xúc Mindfulness/Zen): Ngăn cách với phần tiếng Việt chỉ bằng 1 dòng có biểu tượng '🪷' (TUYỆT ĐỐI CẤM viết chữ 'English Summary:' hay 'English Note:' hay bất kỳ nhãn tiêu đề nào). Nội dung tiếng Anh phải viết tự nhiên như một lời thủ thỉ nhẹ nhàng thu hút người đọc.\n"
        f"3. TUYỆT ĐỐI CẤM ĐƯA LÊN BÀI ĐĂNG (cả phần Việt và phần Anh): Cấm nhắc tên các cổng thanh toán (Zelle, PayPal, Remitly, e-Transfer); cấm nhắc thời gian giao hàng (10-15 ngày); cấm liệt kê hàng loạt tên tiểu bang/thành phố (như California, Texas, Toronto, Mississauga...); cấm dùng cấu trúc 'Không chỉ... mà còn...' hoặc 'more than X, it is Y'.\n"
        f"4. Không dùng dấu sao (*, **), không dùng gạch ngang dài (em dash). Kết thúc bằng 4 hashtag song ngữ ngắn gọn ({hashtags}).\n"
    )
    try:
        raw = grok_engine.call_grok_chat(
            prompt=prompt,
            system_prompt="Bạn là nhà văn tản văn Phật giáo & Content Marketer song ngữ Việt - Anh tinh tế. Văn phong mộc mạc, chạm cảm xúc, trình bày song ngữ mượt mà qua biểu tượng 🪷, 0% nhãn 'English Summary', 0% mùi quảng cáo lộ liễu, 0% mùi văn mẫu AI.",
            temperature=0.65,
            max_tokens=600,
            timeout=30,
        )
        import re
        cleaned = re.sub(r"[\*`]+", "", str(raw or "")).replace("—", "-").replace("–", "-").strip()
        cleaned = re.sub(r"(?i)🌿?\s*english\s+(?:summary|note)\s*:\s*", "🪷\n", cleaned)
        if len(cleaned) >= 100:
            return cleaned
    except Exception as e:
        print(f"[generate_spiritual_post_caption] {e}", file=sys.stderr)

    return (
        f"Đi làm về muộn, tắt bớt đèn lớn trong phòng, chỉ giữ lại một góc đèn vàng ấm bên bàn nhỏ.\n\n"
        f"Có những ngày nhiều lo toan, chỉ cần ngồi xuống thắp một nụ hương trầm mộc mạc, chậm rãi đặt bút tô từng dòng Kinh Vu Lan hay Chú Đại Bi là lòng đã dịu lại rất nhiều. Mỗi nét chữ buông xuống là một lời cầu nguyện bình an gửi về cha mẹ ở quê nhà và gia đình nhỏ của mình.\n\n"
        f"Quý Phật tử hữu duyên muốn tìm bộ Sổ Tay Chép Kinh hoặc nụ trầm tự nhiên cho góc tĩnh tâm tại nhà, cứ nhắn cho {brand} nhé ạ. 🙏\n\n"
        f"🪷\n"
        f"Coming home after a long day and sitting quietly by a warm lamp. Tracing each line of the sutra amidst the gentle scent of natural incense allows daily worries to settle, leaving room for peace and silent prayers for loved ones.\n\n"
        f"{hashtags}"
    )


def publish_photo_post_to_page(page_id: str, page_token: str, caption: str, photo_filenames: List[str]) -> Dict[str, Any]:
    """Đăng bài kèm ảnh thực tế lên Fanpage qua Meta Graph API."""
    chosen_file: Optional[Path] = None
    for fn in photo_filenames:
        p = PHOTOS_DIR / fn
        if p.is_file():
            chosen_file = p
            break

    try:
        with httpx.Client(timeout=45.0, trust_env=False) as client:
            if chosen_file and chosen_file.is_file():
                with open(chosen_file, "rb") as f:
                    r = client.post(
                        f"{GRAPH_URL}/{page_id}/photos",
                        data={"message": caption, "published": "true", "access_token": page_token},
                        files={"source": (chosen_file.name, f, "image/jpeg")},
                    )
            else:
                r = client.post(
                    f"{GRAPH_URL}/{page_id}/feed",
                    data={"message": caption, "access_token": page_token},
                )
            rj = r.json()
            if r.status_code == 200 and (rj.get("post_id") or rj.get("id")):
                post_api_id = str(rj.get("post_id") or f"{page_id}_{rj.get('id')}")
                if "_" not in post_api_id:
                    post_api_id = f"{page_id}_{post_api_id}"
                return {"ok": True, "post_id": post_api_id, "raw": rj}
            return {"ok": False, "error": rj.get("error", {}).get("message") or str(rj)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def seed_existing_wall_posts(page_id: str, page_token: str, page_name: str, max_posts_to_seed: int = 2) -> List[Dict[str, Any]]:
    """Kiểm tra các bài đăng gần nhất trên tường Page Mỹ & Canada; nếu bài nào đang có < 2 bình luận thì tự động chạy Auto-Seeding kịch bản Việt kiều để lấp đầy Social Proof."""
    st = load_state()
    seeded_ids = set(st.get("seeded_post_ids", []))
    results: List[Dict[str, Any]] = []

    try:
        with httpx.Client(timeout=20.0, trust_env=False) as client:
            r = client.get(
                f"{GRAPH_URL}/{page_id}/posts",
                params={
                    "fields": "id,message,created_time,comments.summary(total_count)",
                    "limit": 6,
                    "access_token": page_token,
                },
            )
            if r.status_code != 200:
                return results
            posts = r.json().get("data", [])

        seeded_now = 0
        for p in posts:
            if seeded_now >= max_posts_to_seed:
                break
            pid = str(p.get("id") or "")
            cmt_count = int((p.get("comments") or {}).get("summary", {}).get("total_count", 0))
            msg = str(p.get("message") or "").strip()
            if not pid or pid in seeded_ids or cmt_count >= 2:
                continue

            s_res = fb_seeding.auto_seed_published_post(
                target_page_id=page_id,
                post_api_id=pid,
                post_caption=msg or page_name,
                target_page_name=page_name,
                max_satellites=3,
                delay_seconds=2,
            )
            if s_res.get("ok"):
                seeded_ids.add(pid)
                seeded_now += 1
            results.append({"post_id": pid, "seeding": s_res})

        st["seeded_post_ids"] = list(seeded_ids)[-200:]
        save_state(st)
    except Exception as e:
        print(f"[seed_existing_wall_posts] {e}", file=sys.stderr)

    return results


def process_pending_post_edits_safely(tokens: Dict[str, str], max_per_page: int = 3, delay_sec: int = 35) -> List[Dict[str, Any]]:
    """Tự động cập nhật giãn cách an toàn (chống lỗi tần suất 368 của Meta) cho các bài đăng trong hàng đợi biên tập chuẩn Content Marketing."""
    pending_file = ROOT_DIR / "data" / "pending_spiritual_post_edits.json"
    if not pending_file.is_file():
        return []
    try:
        q_data = json.loads(pending_file.read_text(encoding="utf-8"))
    except Exception:
        return []

    done_set = set(q_data.get("completed", []))
    edited_log: List[Dict[str, Any]] = []

    with httpx.Client(timeout=25.0, trust_env=False) as client:
        for pid in ("1339921195874511", "1293432987196142"):
            tok = tokens.get(pid, "")
            if not tok:
                continue
            mapping = q_data.get(pid, {})
            cnt = 0
            for post_id, new_msg in mapping.items():
                if post_id in done_set:
                    continue
                if cnt >= max_per_page:
                    break
                r = client.post(
                    f"{GRAPH_URL}/{post_id}",
                    data={"message": new_msg, "access_token": tok},
                )
                if r.status_code == 200 and r.json().get("success") is True:
                    done_set.add(post_id)
                    cnt += 1
                    edited_log.append({"post_id": post_id, "ok": True})
                    q_data["completed"] = list(done_set)
                    pending_file.write_text(json.dumps(q_data, ensure_ascii=False, indent=2), encoding="utf-8")
                    if cnt < max_per_page:
                        time.sleep(delay_sec)
                else:
                    err_code = int((r.json().get("error") or {}).get("code") or 0) if r.headers.get("content-type", "").startswith("application/json") else 0
                    edited_log.append({"post_id": post_id, "ok": False, "code": err_code})
                    if err_code == 368:
                        break
    return edited_log


def run_us_canada_spiritual_cycle(force_publish: bool = False) -> Dict[str, Any]:
    """Chạy 1 chu kỳ kiểm tra, xuất bản nội dung mới (theo khung giờ Bắc Mỹ hoặc khi force_publish=True)
    và bồi đắp tương tác Auto-Seeding trên 2 Fanpage Ấn Phẩm Phật Giáo Mỹ & Canada."""
    report: Dict[str, Any] = {"ok": True, "pages_checked": [], "published": [], "wall_seeded": [], "paced_edits": []}

    publish_active = is_publish_enabled()
    if not publish_active and not force_publish:
        report["status"] = "paused"
        report["message"] = (
            "⏸️ Bot đăng bài tự động trên 2 Fanpage Tâm linh Mỹ & Canada đang TẠM DỪNG "
            "theo chỉ đạo của Quản trị viên (auto_publish_enabled = False). Không có bài mới nào được xuất bản."
        )
        print("[us_canada_spiritual_curator] ⏸️ Bot đăng bài tự động đang TẠM DỪNG (auto_publish_enabled=False).", flush=True)
        return report

    tokens = resolve_us_page_tokens()
    st = load_state()
    last_pub_map = st.setdefault("last_publish_by_page", {})
    pillar_idx_map = st.setdefault("pillar_idx_by_page", {})
    seeded_ids = set(st.setdefault("seeded_post_ids", []))
    published_log = st.setdefault("published_posts", [])

    now = datetime.now()
    now_ts = time.time()
    in_golden_window = (8 <= now.hour <= 11) or (19 <= now.hour <= 22)
    min_cooldown_sec = 5 * 3600

    report: Dict[str, Any] = {"ok": True, "pages_checked": [], "published": [], "wall_seeded": [], "paced_edits": []}

    for p_key, p_cfg in US_SPIRITUAL_PAGES.items():
        pid = p_cfg["page_id"]
        pname = p_cfg["name"]
        ptok = tokens.get(pid, "")
        if not ptok:
            report["pages_checked"].append({"page_id": pid, "name": pname, "has_token": False})
            continue

        live_insights = harvest_live_page_customer_insights(pid, ptok)
        st.setdefault("live_customer_insights", {})[pid] = live_insights
        report["pages_checked"].append({
            "page_id": pid,
            "name": pname,
            "has_token": True,
            "top_customer_topics": live_insights.get("top_topics", []),
            "inbox_quotes_count": len(live_insights.get("inbox_customer_quotes", [])),
            "comment_quotes_count": len(live_insights.get("comment_customer_quotes", [])),
        })

        last_ts = float(last_pub_map.get(pid) or 0.0)
        should_pub = force_publish or (in_golden_window and (now_ts - last_ts) >= min_cooldown_sec)
        if should_pub:
            pillars = p_cfg["pillars"]
            p_idx = int(pillar_idx_map.get(pid) or 0) % len(pillars)
            pillar = pillars[p_idx]
            caption = generate_spiritual_post_caption(p_cfg, pillar, customer_insights=live_insights)
            pub_res = publish_photo_post_to_page(pid, ptok, caption, pillar["photos"])
            if pub_res.get("ok"):
                new_post_id = pub_res["post_id"]
                last_pub_map[pid] = now_ts
                pillar_idx_map[pid] = (p_idx + 1) % len(pillars)
                save_state(st)
                seed_res = fb_seeding.auto_seed_published_post(
                    target_page_id=pid,
                    post_api_id=new_post_id,
                    post_caption=caption,
                    target_page_name=pname,
                    max_satellites=3,
                    delay_seconds=2,
                )
                if seed_res.get("ok"):
                    seeded_ids.add(new_post_id)
                rec = {
                    "page_id": pid,
                    "page_name": pname,
                    "post_id": new_post_id,
                    "pillar": pillar["key"],
                    "caption_excerpt": caption[:140],
                    "seeded_count": seed_res.get("seeded_count", 0),
                    "host_reply_id": seed_res.get("host_reply_id"),
                    "created_at": now.isoformat(),
                }
                published_log.append(rec)
                report["published"].append(rec)
            else:
                report["published"].append({"page_id": pid, "page_name": pname, "ok": False, "error": pub_res.get("error")})

        st["published_posts"] = published_log[-100:]
        st["seeded_post_ids"] = list(seeded_ids)
        save_state(st)
        w_seeded = seed_existing_wall_posts(pid, ptok, pname, max_posts_to_seed=1)
        if w_seeded:
            report["wall_seeded"].extend(w_seeded)
            st_disk = load_state()
            for sid in st_disk.get("seeded_post_ids", []):
                seeded_ids.add(sid)

    st["last_cycle_ts"] = time.time()
    st["last_cycle_iso"] = datetime.now().isoformat()
    st["published_posts"] = published_log[-100:]
    st["seeded_post_ids"] = list(seeded_ids)[-200:]
    save_state(st)
    return report


if __name__ == "__main__":
    force = "--force" in sys.argv
    res = run_us_canada_spiritual_cycle(force_publish=force)
    print(json.dumps(res, ensure_ascii=False, indent=2))
