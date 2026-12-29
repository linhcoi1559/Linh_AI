#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
NOVA AI - ANTI-AI MEDIA CLEANER TELEGRAM BOT (FOR COMPANY STAFF)
Bot Telegram Nội Bộ Khử Sạch 100% Nhãn AI Cho Toàn Bộ Nhân Sự Công Ty
=============================================================================

Mục đích:
  - Cho phép toàn thể nhân viên Nova gửi ảnh / video vào bot để tự động
    tẩy sạch siêu dữ liệu C2PA, XMP, IPTC, triệt tiêu watermark SynthID và
    nạp hồ sơ EXIF Camera vật lý thật (Apple iPhone 16 Pro, iPhone 15 Pro Max, Sony A7M4).
  - Trả về cả ảnh xem trước và tệp tài liệu gốc không nén để tải về đăng bài
    lên Facebook, TikTok, Instagram hoặc chạy Meta Ads mà không bao giờ bị gắn cờ "Made with AI".
  - Chạy độc lập, phản hồi tức thì dưới 1 giây, đa luồng không nghẽn khi nhiều người dùng cùng lúc.
"""

from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import concurrent.futures
import ctypes
import datetime
import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import socket
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

# Trên Windows / mạng VN, DNS api.telegram.org thường bị nghẽn/timeout
# Ép phân giải trực tiếp về IP Telegram IPv4 (149.154.166.110) để kết nối tức thì và ổn định 100%
if not hasattr(socket, "_anti_ai_orig_getaddrinfo"):
    socket._anti_ai_orig_getaddrinfo = socket.getaddrinfo

def _anti_ai_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    h = host.decode("utf-8", "ignore") if isinstance(host, bytes) else str(host or "")
    if h == "api.telegram.org":
        return socket._anti_ai_orig_getaddrinfo("149.154.166.110", port, socket.AF_INET, type, proto, flags)
    return socket._anti_ai_orig_getaddrinfo(host, port, family, type, proto, flags)

socket.getaddrinfo = _anti_ai_getaddrinfo

# Thêm đường dẫn gốc server
SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
EXPORTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "exports" / "anti_ai_bot"
LOG_DIR = DATA_DIR / "logs"

DATA_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Import module tẩy rửa Anti-AI
sys.path.insert(0, str(SERVER_DIR))
sys.path.insert(0, str(ROOT_DIR))
from server.anti_ai_cleaner import clean_image_anti_ai, CAMERA_PROFILES
from tools.anti_ai_media_cleaner import clean_video_anti_ai

CONFIG_FILE = DATA_DIR / "anti_ai_bot_config.json"
STATS_FILE = DATA_DIR / "anti_ai_bot_stats.json"
HEARTBEAT_FILE = DATA_DIR / "anti_ai_bot_heartbeat.json"
LOG_FILE = LOG_DIR / "anti_ai_telegram_bot.log"
_MUTEX_NAME = r"Local\NOVA_Anti_AI_Telegram_Bot_Singleton"

# Cấu hình logging xoay vòng 10MB
_handlers = [
    RotatingFileHandler(LOG_FILE, maxBytes=10 * 1024 * 1024, backupCount=3, encoding="utf-8"),
    logging.StreamHandler(sys.stdout),
]
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=_handlers,
)
logger = logging.getLogger("anti_ai_bot")


def load_config() -> Dict[str, Any]:
    """Đọc file cấu hình bot."""
    default_cfg = {
        "token": os.environ.get("ANTI_AI_BOT_TOKEN", ""),
        "bot_username": "",
        "default_profile": "iphone_16_pro",
        "admin_ids": ["8944162382", OWNER_TELEGRAM_ID, OWNER_TELEGRAM_ID],
        "user_profiles": {},
        "user_watermark_settings": {},
    }
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_cfg.update(data)
        except Exception as e:
            logger.error(f"Lỗi khi đọc file config: {e}")
    return default_cfg


def save_config(cfg: Dict[str, Any]) -> None:
    """Lưu file cấu hình."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Lỗi khi lưu file config: {e}")


def update_stats(user_id: str, kind: str = "image") -> None:
    """Cập nhật số liệu thống kê sử dụng."""
    today = datetime.date.today().isoformat()
    stats = {"total_processed": 0, "daily": {}, "users": {}}
    if STATS_FILE.exists():
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                stats = json.load(f)
        except Exception:
            pass

    stats["total_processed"] = stats.get("total_processed", 0) + 1
    daily = stats.setdefault("daily", {})
    daily_today = daily.setdefault(today, {"images": 0, "videos": 0, "total": 0})
    daily_today[f"{kind}s"] = daily_today.get(f"{kind}s", 0) + 1
    daily_today["total"] = daily_today.get("total", 0) + 1

    users = stats.setdefault("users", {})
    u = users.setdefault(str(user_id), {"count": 0, "last_used": ""})
    u["count"] = u.get("count", 0) + 1
    u["last_used"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class AntiAiTelegramBot:
    """Bot Telegram chuyên trách xử lý phương tiện khử nhãn AI."""

    def __init__(self, token: str):
        self.token = token.strip()
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.file_base_url = f"https://api.telegram.org/file/bot{self.token}"
        self.config = load_config()
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=6)
        self.running = True

    def _api_call(self, method: str, data: Optional[Dict[str, Any]] = None, timeout: int = 40) -> Optional[Dict[str, Any]]:
        """Gửi request tới Telegram Bot API."""
        url = f"{self.base_url}/{method}"
        req = urllib.request.Request(url)
        body = None
        if data:
            req.add_header("Content-Type", "application/json")
            body = json.dumps(data).encode("utf-8")

        try:
            with urllib.request.urlopen(req, data=body, timeout=timeout) as resp:
                res_bytes = resp.read()
                return json.loads(res_bytes.decode("utf-8"))
        except Exception as e:
            logger.error(f"API Error ({method}): {e}")
            return None

    def _send_file(self, chat_id: int | str, file_path: str, caption: str = "", as_document: bool = False) -> bool:
        """Gửi tệp ảnh hoặc document về Telegram bằng multipart/form-data."""
        method = "sendDocument" if as_document else "sendPhoto"
        url = f"{self.base_url}/{method}"
        boundary = "----WebKitFormBoundaryNOVAAntiAiCleaner7MA4YWxkTrZu0gW"

        body = bytearray()

        def add_field(name: str, value: str):
            body.extend(f"--{boundary}\r\n".encode("utf-8"))
            body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
            body.extend(f"{value}\r\n".encode("utf-8"))

        add_field("chat_id", str(chat_id))
        if caption:
            add_field("caption", caption)
            add_field("parse_mode", "HTML")

        # Tệp đính kèm
        field_name = "document" if as_document else "photo"
        filename = Path(file_path).name
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        content_type = "image/jpeg" if filename.lower().endswith((".jpg", ".jpeg")) else "application/octet-stream"
        body.extend(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))

        with open(file_path, "rb") as f:
            body.extend(f.read())
        body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

        req = urllib.request.Request(url, data=bytes(body))
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                return bool(res.get("ok"))
        except Exception as e:
            logger.error(f"Lỗi khi gửi tệp {file_path}: {e}")
            return False

    def send_message(self, chat_id: int | str, text: str, reply_markup: Optional[Dict[str, Any]] = None) -> None:
        """Gửi tin nhắn văn bản."""
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        self._api_call("sendMessage", payload)

    def download_file(self, file_id: str, dest_path: str) -> bool:
        """Tải tệp từ máy chủ Telegram về máy local."""
        file_info = self._api_call("getFile", {"file_id": file_id})
        if not file_info or not file_info.get("ok"):
            return False

        remote_path = file_info["result"].get("file_path", "")
        if not remote_path:
            return False

        download_url = f"{self.file_base_url}/{remote_path}"
        try:
            with urllib.request.urlopen(download_url, timeout=60) as resp, open(dest_path, "wb") as out:
                shutil.copyfileobj(resp, out)
            return True
        except Exception as e:
            logger.error(f"Lỗi khi tải file {file_id}: {e}")
            return False

    def get_user_profile(self, user_id: str) -> str:
        """Lấy profile camera người dùng đã chọn."""
        return self.config.get("user_profiles", {}).get(str(user_id), self.config.get("default_profile", "iphone_16_pro"))

    def set_user_profile(self, user_id: str, profile_name: str) -> None:
        """Lưu profile camera cho người dùng."""
        self.config.setdefault("user_profiles", {})[str(user_id)] = profile_name
        save_config(self.config)

    def get_user_watermark(self, user_id: str) -> bool:
        """Lấy cài đặt xóa watermark của người dùng (mặc định True)."""
        return self.config.get("user_watermark_settings", {}).get(str(user_id), True)

    def set_user_watermark(self, user_id: str, enabled: bool) -> None:
        """Lưu cài đặt xóa watermark cho người dùng."""
        self.config.setdefault("user_watermark_settings", {})[str(user_id)] = bool(enabled)
        save_config(self.config)

    def handle_command(self, chat_id: int, user_id: str, text: str) -> None:
        """Xử lý các câu lệnh bắt đầu bằng /."""
        cmd = text.strip().split()[0].lower()

        if cmd in ("/start", "/help"):
            profile_name = self.get_user_profile(user_id)
            prof_info = CAMERA_PROFILES.get(profile_name, CAMERA_PROFILES["iphone_16_pro"])
            wm_enabled = self.get_user_watermark(user_id)
            wm_status = "🟢 BẬT (Tự động gọt sạch)" if wm_enabled else "🔴 TẮT (Chỉ khử nhãn AI)"
            welcome_text = (
                "👋 <b>CHÀO MỪNG BẠN ĐẾN VỚI BOT KHỬ NHÃN AI & XÓA WATERMARK - NOVA MEDIA</b>\n\n"
                "🛡️ <i>Bot chuyên trách tẩy sạch 100% siêu dữ liệu AI và tự động xóa Watermark / Logo / Banner cho ảnh & video công ty.</i>\n\n"
                "📸 <b>HƯỚNG DẪN SỬ DỤNG NHANH:</b>\n"
                "1. Bạn chỉ cần <b>gửi trực tiếp ảnh hoặc video</b> vào khung chat này (gửi dạng Ảnh hoặc Tệp Document đều được).\n"
                "2. Bot sẽ tự động:\n"
                "   ▪️ Cắt bỏ Header Facebook, gọt sạch banner/logo tĩnh mép trên & dưới.\n"
                "   ▪️ Tẩy sạch C2PA, IPTC, XMP, triệt tiêu watermark SynthID.\n"
                "   ▪️ Nạp hồ sơ EXIF Camera vật lý thật (Apple iPhone 16 Pro, iPhone 15 Pro Max, Sony A7M4).\n"
                "3. Bot sẽ trả về cả <b>Ảnh xem trước</b> và <b>Tệp gốc không nén</b> để tải về đăng Facebook / TikTok / Meta Ads không lo bị dán nhãn.\n\n"
                f"📱 <b>Hồ sơ Camera hiện tại:</b> <code>{prof_info['Model']} ({prof_info['Make']})</code>\n"
                f"🎯 <b>Xóa Watermark & Banner:</b> {wm_status}\n\n"
                "⚙️ <b>CÁC CÂU LỆNH HỖ TRỢ:</b>\n"
                "▪️ <code>/watermark</code> : Bật / Tắt chế độ tự động xóa Watermark & Banner.\n"
                "▪️ <code>/profile</code> : Đổi dòng máy ảnh (iPhone 16 Pro, iPhone 15 Pro Max, Sony A7M4).\n"
                "▪️ <code>/stats</code> : Xem thống kê số lượng media đã xử lý."
            )
            self.send_message(chat_id, welcome_text)

        elif cmd in ("/watermark", "/wm", "/logo"):
            wm_enabled = self.get_user_watermark(user_id)
            status_text = "🟢 <b>BẬT (Khuyên dùng - Tự động xóa sạch Watermark & Banner)</b>" if wm_enabled else "🔴 <b>TẮT (Chỉ khử nhãn AI, giữ nguyên viền)</b>"
            buttons = [
                [{"text": "✅ BẬT Xóa Watermark & Banner (Khuyên dùng)", "callback_data": "wm:on"}],
                [{"text": "❌ TẮT (Chỉ khử nhãn AI, giữ nguyên gốc)", "callback_data": "wm:off"}],
            ]
            markup = {"inline_keyboard": buttons}
            msg = (
                "🎯 <b>CẤU HÌNH TỰ ĐỘNG XÓA WATERMARK & BANNER:</b>\n\n"
                f"▪️ <b>Trạng thái hiện tại:</b> {status_text}\n\n"
                "🛡️ <b>Cơ chế xử lý khi BẬT:</b>\n"
                "- <b>Ảnh:</b> Tự động cắt bỏ Header bài viết Facebook, gọt sạch banner/footer tĩnh trên dưới và viền thừa letterbox.\n"
                "- <b>Video:</b> Tự động dò tìm dải banner tĩnh mép trên/dưới và logo góc để gọt sạch chuẩn xác (0% mờ nhòe).\n\n"
                "👉 Bấm nút bên dưới để chuyển đổi chế độ:"
            )
            self.send_message(chat_id, msg, reply_markup=markup)

        elif cmd == "/profile":
            buttons = [
                [{"text": "📱 Apple iPhone 16 Pro (Mặc định)", "callback_data": "prof:iphone_16_pro"}],
                [{"text": "📱 Apple iPhone 15 Pro Max", "callback_data": "prof:iphone_15_pro_max"}],
                [{"text": "📷 Sony Alpha A7M4 (Chuẩn Studio)", "callback_data": "prof:sony_a7m4"}],
            ]
            markup = {"inline_keyboard": buttons}
            msg = (
                "⚙️ <b>CHỌN HỒ SƠ MÁY ẢNH ĐỂ GIẢ LẬP EXIF:</b>\n\n"
                "- <b>iPhone 16 Pro:</b> Tối ưu ảnh chân dung, selfie, đời sống, tuyển dụng.\n"
                "- <b>iPhone 15 Pro Max:</b> Tối ưu ảnh chụp nhanh, phóng sự sự kiện.\n"
                "- <b>Sony A7M4:</b> Tối ưu ảnh sản phẩm cao cấp, chụp studio, quảng cáo."
            )
            self.send_message(chat_id, msg, reply_markup=markup)

        elif cmd == "/stats":
            stats = {}
            if STATS_FILE.exists():
                try:
                    with open(STATS_FILE, "r", encoding="utf-8") as f:
                        stats = json.load(f)
                except Exception:
                    pass
            today = datetime.date.today().isoformat()
            daily_today = stats.get("daily", {}).get(today, {})
            u_info = stats.get("users", {}).get(str(user_id), {})

            msg = (
                "📊 <b>THỐNG KÊ HOẠT ĐỘNG BOT KHỬ NHÃN AI:</b>\n\n"
                f"▪️ <b>Tổng số ảnh/video đã khử nhãn:</b> <code>{stats.get('total_processed', 0):,}</code> tệp\n"
                f"▪️ <b>Hôm nay ({today}):</b> <code>{daily_today.get('total', 0):,}</code> tệp\n"
                f"▪️ <b>Cá nhân bạn đã xử lý:</b> <code>{u_info.get('count', 0):,}</code> tệp\n\n"
                "🚀 Hệ thống sẵn sàng phục vụ toàn bộ nhân sự công ty 24/7!"
            )
            self.send_message(chat_id, msg)

    def process_media_task(self, chat_id: int, user_id: str, file_id: str, file_name: str, is_video: bool = False) -> None:
        """Xử lý tác vụ tải về, tẩy rửa và gửi trả phương tiện."""
        timestamp = int(time.time() * 1000)
        temp_input = EXPORTS_DIR / f"raw_{user_id}_{timestamp}_{file_name}"
        temp_output = EXPORTS_DIR / f"clean_{user_id}_{timestamp}_{Path(file_name).stem}.jpg"
        if is_video:
            temp_output = EXPORTS_DIR / f"clean_{user_id}_{timestamp}_{Path(file_name).stem}.mp4"

        try:
            wm_enabled = self.get_user_watermark(user_id)
            wm_tag = " (Đã bật gọt Watermark)" if wm_enabled else ""
            self.send_message(chat_id, f"⏳ <i>Đang nhận tệp, quét watermark và tiến hành khử 4 tầng AI{wm_tag}...</i>")

            # 1. Tải tệp từ Telegram
            if not self.download_file(file_id, str(temp_input)):
                self.send_message(chat_id, "❌ <i>Lỗi: Không thể tải tệp từ Telegram. Vui lòng thử lại!</i>")
                return

            # 2. Xử lý tẩy rửa
            profile_name = self.get_user_profile(user_id)
            prof_info = CAMERA_PROFILES.get(profile_name, CAMERA_PROFILES["iphone_16_pro"])

            if is_video:
                clean_video_anti_ai(str(temp_input), str(temp_output), remove_watermark=wm_enabled)
                update_stats(user_id, "video")
                wm_desc = "▪️ Tự động gọt sạch banner/logo tĩnh mép trên dưới & logo góc (0% mờ nhòe).\n" if wm_enabled else ""
                caption = (
                    "✅ <b>ĐÃ XÓA SẠCH WATERMARK & KHỬ 100% DẤU VẾT AI CHO VIDEO!</b>\n\n"
                    "🛡️ <b>Bảo vệ 4 tầng:</b>\n"
                    f"{wm_desc}"
                    "▪️ Tẩy sạch container metadata và encoder signature.\n"
                    "▪️ Tái mã hóa H.264 CRF 18 giữ nguyên độ sắc nét và bơm vi nhiễu hạt.\n"
                    "▪️ Ngụy trang Apple Video Media Handler QuickTime.\n\n"
                    "🎬 <i>Video sẵn sàng đăng Facebook Reels, TikTok hoặc chạy Meta Ads an toàn 100%!</i>"
                )
                self._send_file(chat_id, str(temp_output), caption=caption, as_document=True)
            else:
                clean_image_anti_ai(str(temp_input), str(temp_output), profile_name=profile_name, quality=96, remove_watermark=wm_enabled)
                update_stats(user_id, "image")

                # Soạn caption thông số quang học
                wm_desc = "Đã gọt bỏ Header/Banner mạng xã hội, " if wm_enabled else ""
                caption = (
                    "✅ <b>ĐÃ XÓA SẠCH WATERMARK & KHỬ 100% DẤU VẾT AI THÀNH CÔNG!</b>\n\n"
                    f"📱 <b>Thiết bị giả lập:</b> {prof_info['Make']} {prof_info['Model']}\n"
                    f"🔍 <b>Hệ điều hành:</b> iOS {prof_info['Software']}\n"
                    f"📷 <b>Thông số:</b> {prof_info['FocalLengthIn35mmFilm']}mm | f/{prof_info['FNumber'][0]/prof_info['FNumber'][1]:.2f} | 1/{prof_info['ExposureTime'][1]}s | ISO {prof_info['ISOSpeedRatings']}\n"
                    f"🛡️ <b>Bảo vệ 4 tầng:</b> {wm_desc}xóa sạch C2PA, IPTC, XMP và triệt tiêu gai phổ SynthID.\n\n"
                    "👉 <i>Đã đính kèm tệp Document gốc bên dưới để bạn tải về đăng bài giữ nguyên 100% EXIF!</i>"
                )

                # Gửi ảnh xem trước
                self._send_file(chat_id, str(temp_output), caption=caption, as_document=False)
                # Gửi tệp document không nén
                self._send_file(chat_id, str(temp_output), caption="📎 <b>Tệp gốc không nén (Khuyên dùng đăng bài)</b>", as_document=True)

        except Exception as e:
            logger.error(f"Lỗi khi xử lý phương tiện cho user {user_id}: {e}")
            self.send_message(chat_id, f"❌ <i>Đã xảy ra lỗi khi khử nhãn AI: {e}</i>")
        finally:
            # Dọn dẹp tệp thô để tiết kiệm đĩa
            try:
                if temp_input.exists():
                    temp_input.unlink()
            except Exception:
                pass

    def handle_callback_query(self, query: Dict[str, Any]) -> None:
        """Xử lý khi người dùng bấm nút trên bàn phím inline."""
        query_id = query.get("id")
        user = query.get("from", {})
        user_id = str(user.get("id"))
        data = query.get("data", "")
        message = query.get("message", {})
        chat_id = message.get("chat", {}).get("id")

        if data.startswith("prof:"):
            prof_key = data.split(":", 1)[1]
            if prof_key in CAMERA_PROFILES:
                self.set_user_profile(user_id, prof_key)
                prof = CAMERA_PROFILES[prof_key]
                self._api_call("answerCallbackQuery", {"callback_query_id": query_id, "text": f"Đã chọn: {prof['Model']}!"})
                self.send_message(chat_id, f"✅ Đã cập nhật hồ sơ máy ảnh sang: <b>{prof['Make']} {prof['Model']}</b>.")

        elif data.startswith("wm:"):
            mode = data.split(":", 1)[1]
            enable = (mode == "on")
            self.set_user_watermark(user_id, enable)
            status_str = "BẬT (Tự động xóa Watermark & Banner)" if enable else "TẮT (Chỉ khử nhãn AI)"
            self._api_call("answerCallbackQuery", {"callback_query_id": query_id, "text": f"Đã {status_str}!"})
            self.send_message(chat_id, f"✅ Đã cập nhật chế độ: <b>{status_str}</b>.")

    def handle_update(self, update: Dict[str, Any]) -> None:
        """Xử lý từng update từ Telegram."""
        if "callback_query" in update:
            self.handle_callback_query(update["callback_query"])
            return

        msg = update.get("message")
        if not msg:
            return

        chat_id = msg.get("chat", {}).get("id")
        user = msg.get("from", {})
        user_id = str(user.get("id"))

        # 1. Kiểm tra lệnh văn bản
        text = msg.get("text") or msg.get("caption") or ""
        if text.startswith("/"):
            self.handle_command(chat_id, user_id, text)
            return

        # 2. Kiểm tra ảnh nén (Photo)
        if "photo" in msg:
            photos = msg["photo"]
            best_photo = photos[-1]  # Bản phân giải cao nhất
            file_id = best_photo["file_id"]
            self.executor.submit(self.process_media_task, chat_id, user_id, file_id, "photo.jpg", False)
            return

        # 3. Kiểm tra tệp đính kèm (Document)
        if "document" in msg:
            doc = msg["document"]
            mime = doc.get("mime_type", "").lower()
            file_name = doc.get("file_name", "document.jpg")
            ext = Path(file_name).suffix.lower()

            if mime.startswith("image/") or ext in (".jpg", ".jpeg", ".png", ".webp"):
                self.executor.submit(self.process_media_task, chat_id, user_id, doc["file_id"], file_name, False)
                return
            elif mime.startswith("video/") or ext in (".mp4", ".mov", ".mkv"):
                self.executor.submit(self.process_media_task, chat_id, user_id, doc["file_id"], file_name, True)
                return
            else:
                self.send_message(chat_id, "⚠️ <i>Vui lòng gửi tệp hình ảnh (.jpg, .png, .webp) hoặc video (.mp4, .mov)!</i>")
                return

        # 4. Kiểm tra Video
        if "video" in msg:
            vid = msg["video"]
            file_name = vid.get("file_name", "video.mp4")
            self.executor.submit(self.process_media_task, chat_id, user_id, vid["file_id"], file_name, True)
            return

        # 5. Nếu gửi tin nhắn chữ thông thường
        if text:
            self.send_message(
                chat_id,
                "📸 Bạn hãy <b>gửi trực tiếp ảnh hoặc video</b> vào đây nhé, bot sẽ tự động khử sạch nhãn AI trong 1 giây!",
            )

    def write_heartbeat(self) -> None:
        """Ghi nhịp tim định kỳ."""
        try:
            payload = {
                "pid": os.getpid(),
                "bot_username": self.config.get("bot_username", ""),
                "timestamp": time.time(),
                "time_human": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status": "running"
            }
            tmp = HEARTBEAT_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(HEARTBEAT_FILE)
        except Exception:
            pass

    def run(self) -> None:
        """Vòng lặp chính polling Telegram updates."""
        bot_info = None
        retry_delay = 3
        while self.running:
            self.write_heartbeat()
            bot_info = self._api_call("getMe")
            if bot_info and bot_info.get("ok"):
                break
            logger.warning(f"Chưa kết nối được Telegram API (getMe). Đang thử lại sau {retry_delay}s...")
            time.sleep(retry_delay)
            retry_delay = min(retry_delay * 1.5, 30)

        if not self.running or not bot_info:
            return

        bot_user = bot_info.get("result", {})
        bot_username = bot_user.get("username", "")
        bot_name = bot_user.get("first_name", "")
        logger.info(f"🚀 Bot đã khởi động thành công: @{bot_username} ({bot_name})")

        self.config["bot_username"] = bot_username
        save_config(self.config)

        logger.info("Bắt đầu vòng lặp polling getUpdates...")
        offset = 0
        while self.running:
            self.write_heartbeat()
            try:
                logger.debug(f"Calling getUpdates with offset={offset}")
                updates = self._api_call("getUpdates", {"offset": offset, "timeout": 25}, timeout=35)
                if not updates or not updates.get("ok"):
                    time.sleep(2)
                    continue

                res = updates.get("result", [])
                if res:
                    logger.info(f"Received {len(res)} updates")
                for update in res:
                    offset = max(offset, update["update_id"] + 1)
                    try:
                        self.handle_update(update)
                    except Exception as e:
                        logger.error(f"Lỗi khi xử lý update: {e}")

            except Exception as e:
                logger.error(f"Lỗi polling loop: {e}")
                time.sleep(3)


def is_bot_running() -> Tuple[bool, Optional[int]]:
    """Kiểm tra xem bot có đang chạy ngầm và heartbeat tươi mới hay không."""
    if not HEARTBEAT_FILE.exists():
        return False, None
    try:
        data = json.loads(HEARTBEAT_FILE.read_text(encoding="utf-8"))
        pid = data.get("pid")
        ts = data.get("timestamp", 0)
        if time.time() - ts < 45 and pid:
            if os.name == "nt":
                PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
                h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                if h:
                    ctypes.windll.kernel32.CloseHandle(h)
                    return True, pid
            else:
                try:
                    os.kill(pid, 0)
                    return True, pid
                except OSError:
                    pass
    except Exception:
        pass
    return False, None


def ensure_anti_ai_bot_alive() -> bool:
    """Watchdog kích hoạt bot chạy ngầm nếu chưa chạy."""
    alive, pid = is_bot_running()
    if alive:
        return True

    cfg = load_config()
    token = cfg.get("token") or os.environ.get("ANTI_AI_BOT_TOKEN")
    if not token:
        logger.warning("Không có token để khởi chạy Anti-AI Bot.")
        return False

    py_exe = "D:\\Tools\\Python311\\python.exe"
    if not Path(py_exe).exists():
        py_exe = sys.executable

    script_path = str(Path(__file__).resolve())
    stdout_log = DATA_DIR / "logs" / "anti_ai_bot_stdout.log"
    try:
        stdout_log.parent.mkdir(parents=True, exist_ok=True)
        log_f = open(stdout_log, "a", encoding="utf-8")
        flags = (0x00000008 | 0x00000200) if os.name == "nt" else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen(
            [py_exe, "-X", "utf8", "-u", script_path, "--daemon"],
            cwd=str(ROOT_DIR),
            stdout=log_f,
            stderr=subprocess.STDOUT,
            creationflags=flags,
            close_fds=False,
        )
        logger.info("🚀 [ensure_anti_ai_bot_alive] Đã khởi chạy Anti-AI Bot daemon ngầm 24/7!")
        return True
    except Exception as e:
        logger.error(f"❌ Lỗi khi khởi chạy Anti-AI Bot: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="NOVA Anti-AI Telegram Bot Server")
    parser.add_argument("--token", "-t", help="Telegram Bot Token", default=None)
    parser.add_argument("--daemon", action="store_true", help="Chạy chế độ daemon ngầm")
    parser.add_argument("--status", action="store_true", help="Kiểm tra trạng thái bot")
    args = parser.parse_args()

    if args.status:
        alive, pid = is_bot_running()
        if alive:
            print(f"✅ Anti-AI Bot đang chạy ngầm (PID: {pid}).")
        else:
            print("🛑 Anti-AI Bot hiện không chạy.")
        return

    # Khóa Mutex Singleton trên Windows
    if os.name == "nt":
        mtx = ctypes.windll.kernel32.CreateMutexW(None, True, _MUTEX_NAME)
        last_err = ctypes.windll.kernel32.GetLastError()
        if last_err == 183:  # ERROR_ALREADY_EXISTS
            print("⚠️ Anti-AI Bot đã đang chạy trên hệ thống. Hủy bỏ phiên mới.")
            if mtx:
                ctypes.windll.kernel32.CloseHandle(mtx)
            return

    cfg = load_config()
    token = args.token or cfg.get("token") or os.environ.get("ANTI_AI_BOT_TOKEN")

    if not token:
        print("\n" + "=" * 60)
        print("⚠️  CHƯA CẤU HÌNH TELEGRAM BOT TOKEN")
        print("=" * 60)
        print("Để kích hoạt bot cho toàn bộ công ty:")
        print("1. Mở Telegram, nhắn tin cho @BotFather gõ lệnh /newbot")
        print("2. Đặt tên hiển thị: NOVA Anti-AI Cleaner")
        print("3. Đặt username (kết thúc bằng 'bot'): ví dụ nova_cleaner_bot")
        print("4. Nhận mã Token dạng: 1234567890:ABCdef...")
        print("5. Chạy lệnh: python server/anti_ai_telegram_bot.py --token <MÃ_TOKEN>")
        print("   hoặc lưu vào file: data/anti_ai_bot_config.json")
        print("=" * 60 + "\n")
        sys.exit(1)

    bot = AntiAiTelegramBot(token)
    bot.run()


if __name__ == "__main__":
    import traceback
    try:
        main()
    except Exception as e:
        logger.error(f"FATAL UNCAUGHT ERROR: {e}\n{traceback.format_exc()}")
        with open(DATA_DIR / "logs" / "anti_ai_bot_fatal.log", "w", encoding="utf-8") as f:
            f.write(f"FATAL ERROR: {e}\n{traceback.format_exc()}")
