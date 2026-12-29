"""Helper gửi thông báo văn bản về Telegram trực tiếp bằng Bot API (đọc token từ settings.json)."""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "8944162382")


def _get_bot_token() -> str:
    env_tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if env_tok:
        return env_tok
    try:
        if str(SERVER_DIR) not in sys.path:
            sys.path.insert(0, str(SERVER_DIR))
        import config as cfgmod  # type: ignore

        data = cfgmod.read_settings()
        return str((data.get("telegram") or {}).get("token") or "").strip()
    except Exception:
        return ""


def send_telegram_text(text: str, chat_id: str = DEFAULT_CHAT_ID) -> bool:
    """Gửi tin nhắn text về Telegram chat_id qua Telegram Bot API."""
    token = _get_bot_token()
    if not token or not text.strip():
        return False

    target_chat = (chat_id or DEFAULT_CHAT_ID).strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    msg = text.strip()
    # Chia khúc an toàn dưới giới hạn 4096 ký tự của Telegram
    chunks = [msg[i : i + 3900] for i in range(0, len(msg), 3900)]
    ok_all = True
    for chunk in chunks:
        try:
            payload = {
                "chat_id": target_chat,
                "text": chunk,
                "disable_web_page_preview": True,
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status != 200:
                    ok_all = False
        except Exception as exc:
            print(f"[WARN] Telegram Bot API send failed: {exc}")
            ok_all = False
    return ok_all
