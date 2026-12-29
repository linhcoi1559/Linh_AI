"""
Module Tự Động Biên Tập, Xuất Bản & Điều Hướng Traffic Nền Tảng Meta Threads (@nhn.novamedia2025)
- Tài khoản: Nova (Username: @nhn.novamedia2025 - ID: 27930493936627124)
- Mục tiêu chiến lược: Phủ sóng mạng xã hội Threads (nền tảng có độ phủ tự nhiên cao nhất Meta hiện nay),
  kéo Social Referral Traffic chất lượng cao trực tiếp về hệ thống Thất Trụ 7 Website:
  1. thuvienads.com (Benchmark Ads, CAPI, Break-even ROAS)
  2. thuvienprompt.net (500+ Master Prompts tiếng Việt thực chiến)
  3. topcongcuai.net (Kho công cụ AI & tài nguyên số miễn phí)
  4. nguyenhainam.net (Tư vấn Setup phòng Marketing AI, Đào tạo CEO)
  5. daotaodigitalmarketing101.com (Học viện thực chiến Digital Marketing)
  6. novadigital.com (Marketing Y tế, Thẩm mỹ, Nha khoa)
  7. novamedia.vn (Agency truyền thông tổng thể & giải pháp AI)
- Cơ chế kỹ thuật:
  - Sinh bài viết ngắn, sắc sảo dưới 480 ký tự (Meta Threads giới hạn 500 ký tự) bằng Grok Engine.
  - Xóa 100% dấu markdown (*, **, `) và văn mẫu sáo rỗng.
  - Tự động đăng bài qua Meta Threads Graph API v1.0.
  - Tự động đăng First Reply (Bình luận đầu tiên) ghim link dẫn thẳng về website kèm mã theo dõi UTM.
  - Gửi báo cáo kèm link bài đăng Threads về Telegram của Sếp Nam (chat_id: 446161379).
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
CONFIG_FILE = SERVER_DIR / "threads_curator_config.json"
HISTORY_FILE = SERVER_DIR / "threads_curator_history.json"

sys.path.insert(0, str(SERVER_DIR))

ACCOUNT_ID = "acc_1602f0960a"
DEFAULT_USER_ID = "27930493936627124"
DEFAULT_USERNAME = "nhn.novamedia2025"
DEFAULT_TELEGRAM_CHAT_ID = OWNER_TELEGRAM_ID  # Sếp Nam

THREADS_PILLARS: Dict[str, Dict[str, Any]] = {
    "ads_benchmark": {
        "name": "Benchmark & Chiến Lược Facebook/TikTok Ads",
        "icon": "⚡",
        "target_web": "https://thuvienads.com",
        "url_slug": "/bang-benchmark-chi-phi-facebook-ads-24-nganh-hang",
        "utm_campaign": "threads_ads_benchmark",
        "radar_prompt": "1 nghịch lý kỹ thuật Facebook Ads 2026 (Advantage+ audience, Breakdown Effect, bão checkpoint hoặc giá CPM)",
        "hashtags": "#FacebookAds #TikTokAds #Marketing #ThuVienAds #NguyenHaiNam",
    },
    "ai_prompts": {
        "name": "Master Prompts & Công Thức Điều Khiển AI",
        "icon": "💡",
        "target_web": "https://thuvienprompt.net",
        "url_slug": "/prompt-fanpage/bo-prompt-viet-bai-fanpage-anti-ai-xoa-mui-van-mau",
        "utm_campaign": "threads_ai_prompts",
        "radar_prompt": "1 lỗi sai kinh điển khi ra lệnh cho AI (ChatGPT/Claude) khiến văn phong bị sáo rỗng và cách khắc phục bằng framework 6 tầng",
        "hashtags": "#PromptEngineering #AI #ChatGPT #Claude #ThuVienPrompt",
    },
    "ai_tools": {
        "name": "Kho Công Cụ AI & Tự Động Hóa Doanh Nghiệp",
        "icon": "🛠",
        "target_web": "https://topcongcuai.net",
        "url_slug": "/",
        "utm_campaign": "threads_ai_tools",
        "radar_prompt": "1 phát hiện công cụ AI mới giúp tự động hóa khâu sản xuất nội dung, hình ảnh hoặc chăm sóc khách hàng",
        "hashtags": "#CongCuAI #TuDongHoa #AIWorkflow #TopCongCuAI #NOVAMedia",
    },
    "ceo_strategy": {
        "name": "Quản Trị Doanh Nghiệp & Setup Phòng Marketing AI",
        "icon": "🎯",
        "target_web": "https://nguyenhainam.net",
        "url_slug": "/tu-van-doanh-nghiep-setup-phong-sale-marketing-ai",
        "utm_campaign": "threads_ceo_strategy",
        "radar_prompt": "1 bài học thực tế về tái cấu trúc bộ máy Marketing - Sale ứng dụng AI giúp giảm 50% chi phí nhân sự",
        "hashtags": "#QuanTriDoanhNghiep #CEO #MarketingAI #NguyenHaiNam #NOVAMedia",
    },
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "account_id": ACCOUNT_ID,
    "user_id": DEFAULT_USER_ID,
    "username": DEFAULT_USERNAME,
    "daily_kpi_min": 2,
    "daily_kpi_max": 4,
    "min_interval_minutes": 180,
    "active_start_hour": 8,
    "active_end_hour": 22,
    "telegram_chat_id": DEFAULT_TELEGRAM_CHAT_ID,
    "auto_publish": True,
    "auto_reply": True,
}


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        cfg = DEFAULT_CONFIG.copy()
        cfg.update(data)
        return cfg
    except Exception as e:
        print(f"[threads_curator] Lỗi đọc config: {e}", file=sys.stderr)
        return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict[str, Any]) -> bool:
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[threads_curator] Lỗi ghi config: {e}", file=sys.stderr)
        return False


def load_history() -> Dict[str, Any]:
    if not HISTORY_FILE.exists():
        initial: Dict[str, Any] = {"posts": {}, "last_published_at": None}
        save_history(initial)
        return initial
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[threads_curator] Lỗi đọc history: {e}", file=sys.stderr)
        return {"posts": {}, "last_published_at": None}


def save_history(hist: Dict[str, Any]) -> bool:
    try:
        HISTORY_FILE.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[threads_curator] Lỗi ghi history: {e}", file=sys.stderr)
        return False


def get_threads_token() -> tuple[str, str]:
    """Lấy Threads user_id và access_token từ channel_accounts."""
    try:
        import channel_accounts
        from threads_bot import split_credentials
        tok_str = channel_accounts.get_token(ACCOUNT_ID)
        cr = split_credentials(tok_str)
        uid = cr.get("user_id") or DEFAULT_USER_ID
        tok = cr.get("access_token") or ""
        return uid, tok
    except Exception as e:
        print(f"[threads_curator] Lỗi lấy token Threads: {e}", file=sys.stderr)
        return DEFAULT_USER_ID, ""


def clean_threads_text(text: str) -> str:
    """Xóa bỏ 100% dấu markdown và chuẩn hóa cho Threads (dưới 480 ký tự)."""
    if not text:
        return ""
    s = re.sub(r"\*{1,3}", "", text)
    s = re.sub(r"`{1,3}", "", s)
    s = s.replace("—", "-").replace("–", "-")
    s = re.sub(r"^(Dưới đây là|Chào bạn|Sau đây là|Tôi xin chia sẻ)[^\n]*\n*", "", s, flags=re.IGNORECASE)
    lines = [ln.strip() for ln in s.splitlines()]
    clean_lines = [ln for ln in lines if ln]
    res = "\n\n".join(clean_lines).strip()
    if len(res) > 480:
        res = res[:477] + "..."
    return res


def pick_next_pillar(history: Dict[str, Any]) -> str:
    """Chọn trụ cột nội dung tiếp theo theo cơ chế xoay vòng."""
    posts = history.get("posts", {})
    pillar_counts = {k: 0 for k in THREADS_PILLARS.keys()}
    today_str = datetime.now().strftime("%Y-%m-%d")

    for p in posts.values():
        pub_at = p.get("published_at") or ""
        if pub_at.startswith(today_str):
            pil = p.get("pillar")
            if pil in pillar_counts:
                pillar_counts[pil] += 1

    sorted_pillars = sorted(pillar_counts.keys(), key=lambda k: (pillar_counts[k], k))
    return sorted_pillars[0]


def generate_threads_post_content(pillar: str) -> Dict[str, Any]:
    """Sinh nội dung bài viết Threads sắc sảo, ngắn gọn dưới 480 ký tự và nội dung First Reply điều hướng."""
    import grok_engine

    p_info = THREADS_PILLARS.get(pillar, THREADS_PILLARS["ads_benchmark"])
    pil_name = p_info["name"]
    target_web = p_info["target_web"]
    url_slug = p_info["url_slug"]
    utm_campaign = p_info["utm_campaign"]
    target_link = f"{target_web}{url_slug}?utm_source=threads_nova&utm_medium=first_reply&utm_campaign={utm_campaign}"
    hashtags = p_info["hashtags"]

    system_prompt = (
        "Bạn là Giám đốc Sáng tạo Nội dung của Nova chuyên viết bài cho nền tảng Meta Threads (@nhn.novamedia2025).\n"
        "Phong cách viết Threads: Rất đời, sắc bén, thẳng thắn, bóc tách thực tế, không văn mẫu sáo rỗng, dùng góc nhìn đa chiều kích thích người đọc tranh luận.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. TUYỆT ĐỐI KHÔNG dùng dấu sao (*) hoặc (**) để in đậm. TUYỆT ĐỐI KHÔNG dùng dấu backtick (`).\n"
        "2. ĐỘ DÀI: BẮT BUỘC DƯỚI 450 KÝ TỰ (Meta Threads giới hạn 500 ký tự).\n"
        "3. Cấu trúc bài:\n"
        "   - Câu 1: Hook giật mình về một lỗi sai tư duy hoặc con số thực tế.\n"
        "   - Đoạn giữa: 2-3 gạch đầu dòng phân tích nguyên lý cốt lõi.\n"
        "   - Câu kết: Câu hỏi gợi mở tranh luận hoặc nhắc nhẹ 'Chi tiết giải pháp em để dưới bình luận đầu tiên nhé'.\n"
        "   - Kèm 2-3 hashtag ngắn gọn ở cuối.\n"
    )

    user_prompt = (
        f"Hãy viết 1 bài đăng Threads cho chuyên đề: {pil_name}.\n"
        f"Chủ đề trọng tâm: {p_info['radar_prompt']}.\n"
        f"Hashtags: {hashtags}\n"
        f"Đầu ra yêu cầu: Chỉ trả về nội dung bài viết hoàn chỉnh, không kèm lời giải thích rườm rà."
    )

    full_output = grok_engine.call_grok_chat(f"{system_prompt}\n\n{user_prompt}", max_tokens=600, timeout=35)
    clean_post = clean_threads_text(full_output)

    # Nội dung First Reply ghim link điều hướng về website kèm lời mời gia nhập Nhóm Zalo VIP
    zalo_vip_link = "https://zalo.me/g/rbrcyp644?utm_source=meta_threads&utm_medium=first_reply&utm_campaign=growth_flywheel"
    first_reply_text = (
        f"👉 Chi tiết tài liệu kỹ thuật, bộ công cụ và bảng đối chuẩn số liệu thực tế em để sẵn ở đây nhé:\n"
        f"{target_link}\n\n"
        f"💬 Bác nào muốn trao đổi sâu hoặc nhận template thực chiến mỗi ngày thì ghé Nhóm Zalo VIP Marketing & AI cùng Sếp Nam tại:\n"
        f"{zalo_vip_link}\n\n"
        f"Anh em đang vướng ở khâu nào cứ thả bình luận bên dưới, em hỗ trợ giải đáp trực tiếp ạ!"
    )

    return {
        "pillar": pillar,
        "pillar_name": pil_name,
        "post_text": clean_post,
        "first_reply_text": first_reply_text,
        "target_url": target_link,
    }


def publish_threads_post(post_text: str, first_reply_text: Optional[str] = None) -> Dict[str, Any]:
    """Tạo container và xuất bản bài viết lên Meta Threads, sau đó tự động trả lời bằng First Reply điều hướng."""
    uid, token = get_threads_token()
    if not token:
        return {"ok": False, "error": "Không tìm thấy token Meta Threads của tài khoản Nova!"}

    clean_content = clean_threads_text(post_text)
    if not clean_content:
        return {"ok": False, "error": "Nội dung bài viết rỗng"}

    try:
        # 1. Tạo container cho bài đăng chính
        create_url = f"https://graph.threads.net/v1.0/{uid}/threads"
        data_create = urllib.parse.urlencode({
            "media_type": "TEXT",
            "text": clean_content,
            "access_token": token,
        }).encode("utf-8")

        req_c = urllib.request.Request(create_url, data=data_create)
        with urllib.request.urlopen(req_c, timeout=15) as resp_c:
            res_c = json.loads(resp_c.read().decode("utf-8"))
            creation_id = res_c.get("id")

        if not creation_id:
            return {"ok": False, "error": f"Không tạo được container Threads: {res_c}"}

        # 2. Đợi container sẵn sàng (FINISHED)
        time.sleep(2)
        status_url = f"https://graph.threads.net/v1.0/{creation_id}?fields=id,status&access_token={token}"
        for _ in range(6):
            try:
                req_st = urllib.request.Request(status_url)
                with urllib.request.urlopen(req_st, timeout=10) as resp_st:
                    st_data = json.loads(resp_st.read().decode("utf-8"))
                    if st_data.get("status") == "FINISHED":
                        break
            except Exception:
                pass
            time.sleep(1.5)

        # 3. Xuất bản bài đăng chính
        publish_url = f"https://graph.threads.net/v1.0/{uid}/threads_publish"
        data_pub = urllib.parse.urlencode({
            "creation_id": creation_id,
            "access_token": token,
        }).encode("utf-8")

        req_p = urllib.request.Request(publish_url, data=data_pub)
        with urllib.request.urlopen(req_p, timeout=15) as resp_p:
            res_p = json.loads(resp_p.read().decode("utf-8"))
            post_id = res_p.get("id")

        if not post_id:
            return {"ok": False, "error": f"Không xuất bản được bài viết Threads: {res_p}"}

        threads_url = f"https://www.threads.net/@{DEFAULT_USERNAME}/post/{post_id}"
        reply_id = None

        # 4. Tự động đăng First Reply điều hướng (Top Comment) nếu có
        if first_reply_text:
            time.sleep(6)  # Meta cần 5-6s để ghi nhận post_id trên cluster trước khi nhận reply
            try:
                clean_reply = clean_threads_text(first_reply_text)
                data_rep_c = urllib.parse.urlencode({
                    "media_type": "TEXT",
                    "text": clean_reply,
                    "reply_to_id": post_id,
                    "access_token": token,
                }).encode("utf-8")

                req_rc = urllib.request.Request(create_url, data=data_rep_c)
                with urllib.request.urlopen(req_rc, timeout=15) as resp_rc:
                    res_rc = json.loads(resp_rc.read().decode("utf-8"))
                    rep_creation_id = res_rc.get("id")

                if rep_creation_id:
                    time.sleep(2)
                    rep_st_url = f"https://graph.threads.net/v1.0/{rep_creation_id}?fields=id,status&access_token={token}"
                    for _ in range(6):
                        try:
                            req_rst = urllib.request.Request(rep_st_url)
                            with urllib.request.urlopen(req_rst, timeout=10) as resp_rst:
                                r_st = json.loads(resp_rst.read().decode("utf-8"))
                                if r_st.get("status") == "FINISHED":
                                    break
                        except Exception:
                            pass
                        time.sleep(1.5)

                    data_rpub = urllib.parse.urlencode({
                        "creation_id": rep_creation_id,
                        "access_token": token,
                    }).encode("utf-8")
                    req_rp = urllib.request.Request(publish_url, data=data_rpub)
                    with urllib.request.urlopen(req_rp, timeout=15) as resp_rp:
                        res_rp = json.loads(resp_rp.read().decode("utf-8"))
                        reply_id = res_rp.get("id")
            except Exception as re:
                print(f"[threads_curator first_reply] Lỗi đăng first reply: {re}", file=sys.stderr)

        return {
            "ok": True,
            "post_id": post_id,
            "url": threads_url,
            "reply_id": reply_id,
        }
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        return {"ok": False, "error": f"Threads Graph API HTTP {e.code}: {err_msg}"}
    except Exception as e:
        return {"ok": False, "error": f"Lỗi xuất bản Threads: {e}"}


def notify_telegram_threads(
    post_info: Dict[str, Any],
    threads_url: str,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> bool:
    """Gửi thông báo bài viết Threads xuất bản thành công về Telegram của Sếp Nam."""
    try:
        import secrets_store
        bot_tok = None
        cfg_path = SERVER_DIR / "settings.json"
        if cfg_path.exists():
            try:
                d = json.loads(cfg_path.read_text(encoding="utf-8"))
                enc_tok = d.get("telegram", {}).get("token")
                if enc_tok:
                    bot_tok = secrets_store.decrypt(enc_tok)
            except Exception:
                pass

        if not bot_tok:
            import fb_group_curator
            cfg = fb_group_curator.load_config()
            bot_tok = cfg.get("telegram_bot_token")

        if not bot_tok:
            return False

        pillar_name = post_info.get("pillar_name", "Threads")
        post_id = post_info.get("post_id", "")
        now_str = datetime.now().strftime("%H:%M - %d/%m/%Y")
        target_web_url = post_info.get("target_url", "")
        post_text = post_info.get("post_text", "")

        msg = (
            f"🧵 [XUẤT BẢN THÀNH CÔNG - META THREADS]\n\n"
            f"⏰ Thời gian: {now_str}\n"
            f"🏛 Chuyên đề: {pillar_name}\n"
            f"👤 Kênh: @{DEFAULT_USERNAME} (Nova)\n"
            f"🔑 Mã bài viết: {post_id}\n"
            f"🔗 Link Threads: {threads_url}\n"
            f"🌐 Link Web Điều Hướng: {target_web_url}\n\n"
            f"📝 Nội dung:\n{post_text}\n\n"
            f"💬 Đã tự động ghim First Reply kèm link kéo traffic về website."
        )

        url = f"https://api.telegram.org/bot{bot_tok}/sendMessage"
        payload = json.dumps({"chat_id": str(chat_id), "text": msg}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("ok"))
    except Exception as e:
        print(f"[threads_curator notify_telegram] {e}", file=sys.stderr)
        return False


def curate_and_publish_threads_cycle(
    pillar: Optional[str] = None,
    force_publish: bool = False,
    only_new_check: bool = True,
    create_only: bool = False,
) -> Dict[str, Any]:
    """Chu kỳ trọn gói: Sinh bài Threads -> Xuất bản Graph API -> Đăng First Reply kéo traffic -> Báo Telegram."""
    cfg = load_config()
    history = load_history()
    now = datetime.now()

    today_str = now.strftime("%Y-%m-%d")
    today_posts = [p for p in history.get("posts", {}).values() if (p.get("published_at") or "").startswith(today_str)]
    max_kpi = int(cfg.get("daily_kpi_max", 4))
    min_interval = int(cfg.get("min_interval_minutes", 180))

    if only_new_check and not force_publish and not create_only:
        if len(today_posts) >= max_kpi:
            return {"ok": False, "skipped": True, "reason": f"Đã đạt trần KPI ngày ({len(today_posts)}/{max_kpi} bài)."}

        last_pub = history.get("last_published_at")
        if last_pub:
            try:
                dt_last = datetime.fromisoformat(last_pub)
                diff_min = (now - dt_last).total_seconds() / 60
                if diff_min < min_interval:
                    return {"ok": False, "skipped": True, "reason": f"Chưa đủ giãn cách an toàn ({int(diff_min)}/{min_interval} phút)."}
            except Exception:
                pass

    # 1. Chọn trụ cột nội dung
    target_pillar = pillar if (pillar and pillar in THREADS_PILLARS) else pick_next_pillar(history)

    # 2. Sinh nội dung bài đăng
    print(f"[threads_curator] Bắt đầu sinh nội dung Threads cho trụ cột: {target_pillar}...", flush=True)
    post_info = generate_threads_post_content(target_pillar)
    post_text = post_info["post_text"]
    first_reply_text = post_info["first_reply_text"]

    should_publish = not create_only and (force_publish or cfg.get("auto_publish", True))
    if should_publish:
        print(f"[threads_curator] Đang tải bài viết lên Meta Threads (@{DEFAULT_USERNAME})...", flush=True)
        pub_res = publish_threads_post(post_text, first_reply_text=first_reply_text)
        if not pub_res.get("ok"):
            return {"ok": False, "error": pub_res.get("error")}

        post_id = pub_res.get("post_id")
        threads_url = pub_res.get("url")
        post_info["post_id"] = post_id
        post_info["threads_url"] = threads_url
        post_info["reply_id"] = pub_res.get("reply_id")
        post_info["published_at"] = now.isoformat()

        # Lưu lịch sử
        history["posts"][post_id] = post_info
        history["last_published_at"] = now.isoformat()
        save_history(history)

        # Báo cáo Telegram
        notify_telegram_threads(post_info, threads_url, chat_id=cfg.get("telegram_chat_id", DEFAULT_TELEGRAM_CHAT_ID))

        return {
            "ok": True,
            "post_id": post_id,
            "pillar": target_pillar,
            "url": threads_url,
            "post_text": post_text,
            "reply_id": pub_res.get("reply_id"),
        }
    else:
        return {
            "ok": True,
            "preview_only": True,
            "pillar": target_pillar,
            "post_text": post_text,
            "first_reply_text": first_reply_text,
            "target_url": post_info["target_url"],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Meta Threads Multi-Site Traffic Curator")
    parser.add_argument("--pillar", type=str, choices=list(THREADS_PILLARS.keys()), help="Chỉ định chuyên đề")
    parser.add_argument("--create-only", action="store_true", help="Tạo nội dung thử nghiệm nhưng không xuất bản")
    parser.add_argument("--publish-now", action="store_true", help="Tạo và xuất bản ngay lập tức lên Threads")
    parser.add_argument("--auto-daemon-cycle", action="store_true", help="Chạy chu kỳ daemon tự động")
    args = parser.parse_args()

    if args.create_only:
        res = curate_and_publish_threads_cycle(pillar=args.pillar, force_publish=False, only_new_check=False, create_only=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.publish_now:
        res = curate_and_publish_threads_cycle(pillar=args.pillar, force_publish=True, only_new_check=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.auto_daemon_cycle:
        res = curate_and_publish_threads_cycle(pillar=args.pillar, force_publish=False, only_new_check=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
