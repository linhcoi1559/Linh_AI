# -*- coding: utf-8 -*-
"""
Launcher Python trực tiếp cho Hệ thống EVN AgentBot Hub Độc lập (Port 7788).
Đảm bảo cô lập 100% biến môi trường, State DB, Brains và tắt toàn bộ kênh bot của Nova
trước khi nạp FastAPI `main:app`.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
EVN_ROOT = Path(r"D:\EVN_AgentBot_Data")
EVN_STATE_DIR = EVN_ROOT / "state"
EVN_BRAINS_DIR = EVN_ROOT / "brains"
EVN_DEFAULT_BRAIN = EVN_BRAINS_DIR / "Brain Default"
EVN_VAULT_DIR = EVN_ROOT / "vault"

# 1. Chỉ lấy các API Key của AI Model (Grok/OpenAI/Gemini/Anthropic) từ .env gốc (nếu có)
#    để các Mini Agent EVN có thể suy luận ngay mà KHÔNG lấy bất kỳ token Telegram/Zalo/Lark/Fanpage nào.
ALLOWED_AI_KEY_PREFIXES = (
    "XAI_",
    "GROK_",
    "OPENAI_",
    "ANTHROPIC_",
    "GEMINI_",
    "GOOGLE_API",
    "DEEPSEEK_",
    "OPENROUTER_",
)

env_file = PROJECT_ROOT / ".env"
if env_file.is_file():
    for k, v in (dotenv_values(env_file) or {}).items():
        if k and v and k.startswith(ALLOWED_AI_KEY_PREFIXES):
            os.environ.setdefault(k, v)

# 2. Khóa cứng các biến môi trường cô lập cho Tenant EVN
os.environ["PYTHONUTF8"] = "1"
os.environ["JAVIS_ISOLATED_TENANT"] = "1"
os.environ["JAVIS_PORT"] = "7788"
os.environ["JAVIS_STATE_DIR"] = str(EVN_STATE_DIR)
os.environ["BRAINS_DIR"] = str(EVN_BRAINS_DIR)
os.environ["BRAIN_PATH"] = str(EVN_DEFAULT_BRAIN)
os.environ["OBSIDIAN_VAULT_PATH"] = str(EVN_VAULT_DIR)
os.environ["SOURCES_PATH"] = str(EVN_DEFAULT_BRAIN / "sources")
os.environ["CLAUDE_CWD"] = str(EVN_DEFAULT_BRAIN)

# 3. Chặn tuyệt đối các kênh Telegram / Zalo / Lark của Nova
for blocked_key in (
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "ZALO_BOT_TOKEN",
    "LARK_APP_ID",
    "LARK_APP_SECRET",
    "LARK_VERIFICATION_TOKEN",
    "LARK_ENCRYPT_KEY",
):
    os.environ[blocked_key] = ""
os.environ["LARK_BOT_ENABLED"] = "0"

# 4. Đưa thư mục server/ vào đầu sys.path và khởi chạy uvicorn trên cổng 7788
sys.path.insert(0, str(SERVER_DIR))
os.chdir(str(SERVER_DIR))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("JAVIS_PORT", "7788"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, log_level="info")
