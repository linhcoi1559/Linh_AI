#!/usr/bin/env python3
"""
L&A Sport - Script đăng bài bán áo tự động vào các hội nhóm Facebook (an toàn, xoay vòng ảnh & nội dung).
Dùng tài khoản phụ `seed1` (tuyệt đối không dùng nick `main` đang cầm Fanpage).
"""
from __future__ import annotations

import argparse
import datetime
import json
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image
from tools import fb_la_sport_ops as ops
from tools import fb_personal_publisher as fb_pub

PRODUCTS_DIR = ROOT / "la-sport" / "products"
LOOKBOOK_DIR = ROOT / "brains" / "Brain Default" / "la-sport" / "lookbook-drive"
TARGETS_FILE = ROOT / "data" / "la_sport_seeding_targets.json"
HISTORY_FILE = ROOT / "data" / "la_sport_group_history.json"
DEFAULT_TELEGRAM_CHAT_ID = "8944162382"

POST_TEMPLATES: List[str] = [
    (
        "⚽ LÊN SÂN CHẤT LỪ CÙNG CÁC MẪU ÁO ĐỘI TUYỂN & CLB MỚI NHẤT TẠI L&A SPORT 🔥\n\n"
        "Hàng sẵn đầy đủ size S - M - L - XL - XXL, chất vải mè thể thao thoáng mát, thấm hút mồ hôi cực tốt cho anh em đá phủi cuối tuần.\n\n"
        "✅ Nhận đặt lẻ 1 bộ & đặt nguyên đội số lượng lớn\n"
        "✅ Hỗ trợ in tên, số, logo đội sắc nét theo yêu cầu\n"
        "✅ Giao nhanh nội thành Hà Nội (khu vực Tây Hồ - Ba Đình - ship toàn quốc)\n\n"
        "📩 Anh em cần xem thêm mẫu hoặc lên form cho team nhắn tin trực tiếp hoặc gọi/Zalo: 0389.586.668 nhé!\n"
        "📌 Fanpage L&A Sport: https://www.facebook.com/profile.php?id=100063454729141"
    ),
    (
        "👕 ĐỒ ĐÁ BÓNG CHO ANH EM RA SÂN CUỐI TUẦN - ĐỦ SIZE, FORM CHUẨN, GIÁ TỐT ⚽\n\n"
        "Bên em về nhiều mẫu áo đấu tuyển Quốc gia, CLB châu Âu và áo không logo phối màu cực gọn mắt:\n"
        "- Vải thun lạnh co giãn 4 chiều, mặc nhẹ tênh không bí bách\n"
        "- Nhận in ấn tên số, logo team chuẩn nét, bền màu không bong tróc\n"
        "- Có sẵn hàng tại khu vực Tây Hồ - Ba Đình (Hà Nội), ship cod toàn quốc\n\n"
        "👉 Inbox trực tiếp hoặc liên hệ Hotline/Zalo: 0389.586.668 để bên em gửi bảng mẫu và size chi tiết ạ!\n"
        "📌 Fanpage L&A Sport: https://www.facebook.com/profile.php?id=100063454729141"
    ),
    (
        "🔥 CHỐT ĐỒNG PHỤC ĐỘI BÓNG PHỦI - IN TÊN SỐ THEO YÊU CẦU TẠI HÀ NỘI ⚽\n\n"
        "Đội nào chuẩn bị đá giải hoặc muốn làm bộ đồng phục mới đồng bộ cả team cứ ới L&A Sport nhé:\n"
        "🔸 Mẫu mã cập nhật liên tục (Pháp, Brazil, Anh, CLB, áo không logo)\n"
        "🔸 Đủ size từ S đến XXL cho anh em thoải mái lựa chọn\n"
        "🔸 In nhanh lấy gọn, hỗ trợ giao tận sân hoặc ship tận nơi\n\n"
        "📞 Hotline / Zalo tư vấn nhanh: 0389.586.668 (L&A Sport - Tây Hồ, Ba Đình, Hà Nội)\n"
        "📌 Fanpage L&A Sport: https://www.facebook.com/profile.php?id=100063454729141"
    ),
    (
        "⚡ ÁO BÓNG ĐÁ MẪU MỚI VỀ KHO L&A SPORT - MẶC ĐÁ PHỦI CỰC MÁT 🔥\n\n"
        "Mấy mẫu tuyển hot nhất mùa này bên em đều đang sẵn đủ size:\n"
        "✔ Chất vải mè thoáng khí, lên dáng gọn đẹp\n"
        "✔ Mua lẻ hay đặt cả đội đều có giá đẹp, hỗ trợ in tên số chuẩn form\n"
        "✔ Giao hàng nhanh quanh Hà Nội và gửi hàng toàn quốc\n\n"
        "💬 Anh em để lại bình luận hoặc nhắn Zalo 0389.586.668 để em gửi thêm ảnh mẫu thật nhé!\n"
        "📌 Fanpage L&A Sport: https://www.facebook.com/profile.php?id=100063454729141"
    ),
    (
        "🏆 TÌM ÁO ĐÁ BÓNG ĐẸP, VẢI MÁT, IN NHANH Ở HÀ NỘI? GHÉ NGAY L&A SPORT ⚽\n\n"
        "Chuyên quần áo bóng đá tuyển, CLB và áo đội không logo cho anh em sân 7:\n"
        "• Vải thể thao co giãn tốt, giặt máy thoải mái không nhão\n"
        "• Nhận in tên - số - logo riêng cho công ty, hội bạn, đội phủi\n"
        "• Khu vực Tây Hồ - Ba Đình hỗ trợ giao hỏa tốc trong ngày\n\n"
        "📲 Cần tư vấn size hay xem mẫu mới nhất nhắn ngay Hotline/Zalo: 0389.586.668 ạ!\n"
        "📌 Fanpage L&A Sport: https://www.facebook.com/profile.php?id=100063454729141"
    ),
]


def _get_hd_product_images() -> List[str]:
    imgs: List[str] = []
    if LOOKBOOK_DIR.exists():
        for p in sorted(LOOKBOOK_DIR.glob("lookbook-*.jpg")):
            try:
                with Image.open(p) as im:
                    w, h = im.size
                if w >= 800 and h >= 800:
                    imgs.append(str(p))
            except Exception:
                continue
        if imgs:
            return imgs
    if not PRODUCTS_DIR.exists():
        return imgs
    for p in sorted(PRODUCTS_DIR.glob("full_*.jpg")):
        try:
            with Image.open(p) as im:
                w, h = im.size
            if w >= 800 and h >= 800:
                imgs.append(str(p))
        except Exception:
            continue
    return imgs


def run_daily(
    account_id: str = "seed1",
    max_posts: int = 4,
    cooldown_hours: int = 48,
    delay_min: int = 300,
    delay_max: int = 600,
    dry_run: bool = True,
    ai_label: bool = False,
    headless: bool = True,
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> Dict[str, Any]:
    tf = ops._load_json(TARGETS_FILE, {"groups": []})
    history = ops._load_json(HISTORY_FILE, {"last_posted": {}, "logs": []})
    last_posted: Dict[str, str] = history.get("last_posted", {})
    now = datetime.datetime.now()

    joined_groups = [
        g for g in tf.get("groups", [])
        if g.get("approved") and g.get("joined_status") == "joined" and g.get("url")
    ]

    # Ưu tiên nhóm chưa đăng bao giờ hoặc đã đăng lâu nhất
    eligible: List[tuple[float, Dict[str, Any]]] = []
    for g in joined_groups:
        u = g["url"]
        prev_iso = last_posted.get(u)
        ts = 0.0
        if prev_iso:
            try:
                prev_dt = datetime.datetime.fromisoformat(prev_iso)
                if (now - prev_dt).total_seconds() < cooldown_hours * 3600:
                    continue
                ts = prev_dt.timestamp()
            except Exception:
                ts = 0.0
        eligible.append((ts, g))

    eligible.sort(key=lambda x: x[0])
    hard_cap = min(max_posts, 5)
    selected = [g for _, g in eligible[:hard_cap]]

    all_images = _get_hd_product_images()
    if not all_images:
        return {"ok": False, "error": f"Khong tim thay anh san pham HD trong {PRODUCTS_DIR}"}

    # Xáo trộn nhẹ mẫu text theo ngày để tránh lặp thứ tự cố định
    day_seed = int(now.strftime("%Y%m%d"))
    rng = random.Random(day_seed)
    templates = list(POST_TEMPLATES)
    rng.shuffle(templates)

    if dry_run:
        plan = []
        for idx, g in enumerate(selected):
            img_offset = (idx * 3 + day_seed) % len(all_images)
            chosen_imgs = [all_images[(img_offset + k) % len(all_images)] for k in range(min(3, len(all_images)))]
            plan.append({
                "name": g.get("name"),
                "url": g["url"],
                "text_preview": templates[idx % len(templates)].splitlines()[0],
                "media": [Path(m).name for m in chosen_imgs],
            })
        return {
            "ok": True,
            "dry_run": True,
            "joined_total": len(joined_groups),
            "eligible_total": len(eligible),
            "planned_count": len(plan),
            "planned": plan,
        }

    results: List[Dict[str, Any]] = []
    posted_count = 0
    for idx, g in enumerate(selected):
        u = g["url"]
        chosen_text = templates[idx % len(templates)]
        img_offset = (idx * 3 + day_seed) % len(all_images)
        chosen_imgs = [all_images[(img_offset + k) % len(all_images)] for k in range(min(3, len(all_images)))]

        pause_flag = ROOT / "data" / f"fb_daemon_pause_{account_id}.flag"
        pause_flag.parent.mkdir(parents=True, exist_ok=True)
        pause_flag.write_text(ops._now_iso(), encoding="utf-8")
        time.sleep(15)
        try:
            ok = fb_pub.publish_post(
                account_id=account_id,
                text=chosen_text,
                media_paths=chosen_imgs,
                group_url=u,
                ai_label=ai_label,
                headless=headless,
                chat_id=chat_id,
            )
        finally:
            try:
                if pause_flag.exists():
                    pause_flag.unlink()
            except Exception:
                pass
        rec = {
            "name": g.get("name"),
            "url": u,
            "ok": ok,
            "at": ops._now_iso(),
            "text_preview": chosen_text.splitlines()[0],
            "media": [Path(m).name for m in chosen_imgs],
        }
        results.append(rec)
        if ok:
            posted_count += 1
            last_posted[u] = ops._now_iso()
            history.setdefault("logs", []).append(rec)

        if idx < len(selected) - 1:
            time.sleep(random.randint(delay_min, delay_max))

    history["last_posted"] = last_posted
    history["logs"] = history.get("logs", [])[-200:]
    ops._save_json(HISTORY_FILE, history)
    return {
        "ok": True,
        "dry_run": False,
        "posted_count": posted_count,
        "results": results,
    }


def main() -> None:
    from la_sport_highlight_policy import highlights_only
    if highlights_only():
        print("L&A Sport: lượt quảng cáo áo đã dừng. Highlight chạy theo lịch kênh.")
        return
    parser = argparse.ArgumentParser(description="L&A Sport - Dang bai nhom hang ngay an toan")
    parser.add_argument("--account", default="seed1")
    parser.add_argument("--max-posts", type=int, default=4)
    parser.add_argument("--cooldown-hours", type=int, default=48)
    parser.add_argument("--delay-min", type=int, default=300)
    parser.add_argument("--delay-max", type=int, default=600)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--ai-label", action="store_true", help="Bat Nhan AI cho bai dang nhom neu anh dung AI")
    parser.add_argument("--show-browser", action="store_true")
    parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID)
    args = parser.parse_args()

    res = run_daily(
        account_id=args.account,
        max_posts=args.max_posts,
        cooldown_hours=args.cooldown_hours,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
        dry_run=not args.live,
        ai_label=args.ai_label,
        headless=not args.show_browser,
        chat_id=args.chat_id,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
