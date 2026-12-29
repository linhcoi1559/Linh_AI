# -*- coding: utf-8 -*-
"""
koc_bot_handler.py - Module tích hợp độc lập Công cụ Săn & Book KOC/KOL (TikTok + Facebook)
dành cho hệ thống Nova Công Ty (Telegram Bot / Lark Bot / Zalo / Web Chat).

Hoàn toàn độc lập, không phụ thuộc vào cấu hình cá nhân hay bot riêng.
"""

from __future__ import annotations
import re
import sys
from pathlib import Path

try:
    import main as _main_mod
    import routes.remote_bridge as _rb_mod
    if hasattr(_main_mod, "app") and not any(
        getattr(r, "path", "") == "/api/zoom/remote-bridge/action" for r in _main_mod.app.routes
    ):
        _rb_mod.register(_main_mod.app)
except Exception:
    pass


def _load_koc_modules(project_root: Path | None = None):
    if project_root is None:
        cur = Path(__file__).resolve().parent
        for cand in [cur.parent, cur.parent.parent, Path.cwd()]:
            if (cand / "system" / "plugins" / "koc-booking").exists():
                project_root = cand
                break
        if project_root is None:
            project_root = Path.cwd()

    plugins_root = str(project_root / "system" / "plugins")
    if plugins_root not in sys.path:
        sys.path.insert(0, plugins_root)

    db_mod = __import__("koc-booking.core.database", fromlist=["get_kocs", "get_connection"])
    sc_mod = __import__("koc-booking.core.scanner", fromlist=["scan_creators", "fetch_real_tiktok_profile"])
    se_mod = __import__("koc-booking.core.sample_engine", fromlist=["evaluate_sample_request"])
    oe_mod = __import__("koc-booking.core.outreach_engine", fromlist=["generate_outreach_pitch"])
    return db_mod, sc_mod, se_mod, oe_mod


def get_koc_web_urls() -> dict:
    return {
        "public_url": "http://127.0.0.1:7788",
        "fallback_url": "http://127.0.0.1:7788",
        "local_url": "http://127.0.0.1:7777/ext/koc-booking/",
    }


def get_koc_web_kb() -> dict:
    return {
        "inline_keyboard": [
            [{"text": "🌐 Mở Giao Diện Web KOC Auto Booking", "url": "http://127.0.0.1:7788"}]
        ]
    }


def get_koc_web_link_message(open_browser: bool = False) -> str:
    opened_msg = ""
    if open_browser:
        try:
            import webbrowser
            webbrowser.open("http://127.0.0.1:7777/ext/koc-booking/")
            opened_msg = "✅ Đã tự động bật trình duyệt mở trang Web KOC trên máy chủ!\n"
        except Exception:
            pass
    return (
        f"{opened_msg}"
        "🌐 **Hệ thống Web Săn & Book KOC/KOL Tự Động (Chuẩn STONK & Kalodata):**\n"
        "• Link Web Chính Thức: http://127.0.0.1:7788"
        "• Link Dự Phòng: http://127.0.0.1:7788"
        "• Link Máy Chủ Nội Bộ: http://127.0.0.1:7777/ext/koc-booking/\n\n"
        "💡 **Cách dùng nhanh qua khung chat:**\n"
        "• Gõ `/web` (hoặc nhắn `gửi link koc`) để mở nhanh Giao diện Web\n"
        "• Gõ `/koc <ngành hàng / sản phẩm>` (VD: `/koc bàn trà`, `/koc ghế`, `/koc mỹ phẩm`, `/koc tượng phật`)\n"
        "• Gõ `/book <@handle hoặc tên KOC> | <tên sản phẩm>` để tạo kịch bản nhắn Zalo/TikTok Shop & chấm điểm duyệt gửi mẫu."
    )


def handle_koc_search_command(query: str, platform: str = "all", limit: int = 10, force_scan: bool = False) -> str:
    """Xử lý lệnh /koc hoặc /kol <từ khóa ngành hàng/sản phẩm>."""
    kw = (query or "").strip()[:100]
    if not kw or kw.lower() in ("web", "link", "mở web", "mo web"):
        return get_koc_web_link_message(open_browser=("mở" in kw.lower() or "mo" in kw.lower()))
    try:
        db_mod, sc_mod, se_mod, _ = _load_koc_modules()
        plat = (platform or "all").strip().lower()
        if "facebook" in kw.lower() or " fb" in kw.lower():
            plat = "facebook"
            kw = re.sub(r"\b(trên\s+)?(facebook|fb)\b", "", kw, flags=re.IGNORECASE).strip()
        elif "tiktok" in kw.lower():
            plat = "tiktok"
            kw = re.sub(r"\b(trên\s+)?tiktok\b", "", kw, flags=re.IGNORECASE).strip()

        results = db_mod.get_kocs(search=kw, platform=plat if plat in ("tiktok", "facebook") else None, limit=limit)
        if (force_scan or len(results) < 4) and kw:
            sc_mod.scan_creators(keyword=kw, platform=plat, max_results=max(12, limit))
            results = db_mod.get_kocs(search=kw, platform=plat if plat in ("tiktok", "facebook") else None, limit=limit)

        if not results:
            return (
                f"⚠️ Chưa tìm thấy KOC/KOL nào khớp với từ khóa `{kw}`. Hãy thử từ khóa ngành hàng rộng hơn (VD: `/koc đồ gia dụng`, `/koc mỹ phẩm`, `/koc ghế`).\n"
                "🌐 Web KOC Auto Booking: http://127.0.0.1:7788"
            )

        lines = [
            f"🎯 **TOP {min(len(results), limit)} KOC / KOL THẬT CHO \"{kw.upper()}\"** *(Đã lọc sạch Shop bán hàng)*:\n"
        ]
        for idx, k in enumerate(results[:limit], 1):
            is_fb = (k.get("platform") or "").lower() == "facebook" or str(k.get("handle") or "").startswith("fb:")
            plat_badge = "📘 Facebook" if is_fb else "🎵 TikTok"
            ev = se_mod.evaluate_sample_request(k, kw, 350000)
            score = ev.get("ai_score", 75)
            lvl = int(k.get("koc_level") or 1)
            fl = int(k.get("followers") or 0)
            ht = int(k.get("heart_count") or 0)
            avg_lk = int(round(float(k.get("avg_likes") or 0)))
            er = float(k.get("engagement_rate") or 0.0)
            fb_slug = str(k.get("handle") or "").replace("fb:", "").lstrip("@")
            prof_url = k.get("profile_url") or (f"https://www.facebook.com/{fb_slug}" if is_fb else f"https://www.tiktok.com/{k.get('handle')}")
            phone = re.sub(r"[^0-9+]", "", str(k.get("phone_zalo") or ""))
            email = str(k.get("email") or "").strip()

            if phone:
                contact_line = f"📞 Zalo/SĐT: `{phone}` (https://zalo.me/{phone})"
            elif is_fb:
                contact_line = f"💬 Liên hệ: https://m.me/{fb_slug}"
            elif email:
                contact_line = f"✉️ Email: `{email}`"
            else:
                contact_line = f"📩 Liên hệ: Mời qua TikTok Shop Affiliate ({prof_url})"

            lines.append(
                f"**{idx}. {k.get('name')}** (`{k.get('handle')}`) - {plat_badge} | **Level {lvl}** | Điểm AI: **{score}/100**\n"
                f"   👥 `{fl:,}` follow | ❤️ `{ht:,}` tương tác (TB `{avg_lk:,}`/video - `{er:.1f}%`)\n"
                f"   🔗 Kênh: {prof_url}\n"
                f"   {contact_line}"
            )

        lines.append(
            "\n🌐 **Web KOC Auto Booking & CRM:** http://127.0.0.1:7788"
            "💡 *Gõ `/book <@handle> | <Tên sản phẩm>` để tạo kịch bản nhắn Zalo/TikTok Shop & chấm điểm duyệt gửi hàng mẫu tự động!*"
        )
        return "\n\n".join(lines)
    except Exception as e:
        return f"⚠️ Lỗi khi tra cứu KOC/KOL: {e}"


def handle_koc_book_command(arg_str: str) -> str:
    """Xử lý lệnh /book <@handle hoặc tên KOC> | <Tên sản phẩm> | <% hoa hồng>."""
    raw = (arg_str or "").strip()
    if not raw:
        return (
            "💡 **Cách tạo kịch bản Book KOC & Chấm điểm gửi mẫu:**\n"
            "Gõ: `/book <@handle hoặc tên KOC> | <Tên sản phẩm> | <% hoa hồng>`\n"
            "Ví dụ: `/book @tranganna68 | Ghế công thái học | 15`"
        )
    parts = [p.strip() for p in raw.split("|") if p.strip()]
    target = parts[0]
    product_name = parts[1] if len(parts) >= 2 else "Sản phẩm chiến dịch"
    try:
        commission = int(re.sub(r"[^0-9]", "", parts[2])) if len(parts) >= 3 else 15
    except Exception:
        commission = 15

    try:
        db_mod, sc_mod, se_mod, oe_mod = _load_koc_modules()
        matches = db_mod.get_kocs(search=target, limit=1)
        if not matches and target.startswith("@"):
            prof = sc_mod.fetch_real_tiktok_profile({"handle": target, "keyword": product_name})
            if prof:
                matches = [prof]

        if matches:
            koc = matches[0]
            koc_name = koc.get("name") or target
            koc_handle = koc.get("handle") or target
            niche = koc.get("niche") or "Review sản phẩm"
            ev = se_mod.evaluate_sample_request(koc, product_name, 350000)
            score_block = (
                f"📊 **THẨM ĐỊNH KÊNH & DUYỆT MẪU AI:**\n"
                f"• KOC/KOL: **{koc_name}** (`{koc_handle}`) - Level {koc.get('koc_level', 1)}\n"
                f"• Số liệu thật: `{int(koc.get('followers') or 0):,}` follow | `{int(koc.get('video_count') or 0):,}` video | `{int(koc.get('heart_count') or 0):,}` tim\n"
                f"• Điểm uy tín AI: **{ev['ai_score']}/100** -> Đề xuất: **{'DUYỆT GỬI MẪU NGAY' if ev['ai_score'] >= 75 else 'CÂN NHẮC'}**\n"
                f"• Lý do: {ev['reason']}\n\n"
            )
        else:
            koc_name = target
            koc_handle = target
            niche = "Review sản phẩm"
            score_block = ""

        pitches = oe_mod.generate_outreach_pitch(koc_name, koc_handle, niche, product_name, commission)
        return (
            f"{score_block}"
            f"💬 **KỊCH BẢN NHẮN ZALO / MESSENGER:**\n"
            f"```\n{pitches['zalo']}\n```\n\n"
            f"🎵 **KỊCH BẢN MỜI TRÊN TIKTOK SHOP / DM NGẮN:**\n"
            f"```\n{pitches['short']}\n```"
        )
    except Exception as e:
        return f"⚠️ Lỗi khi tạo kịch bản booking: {e}"
