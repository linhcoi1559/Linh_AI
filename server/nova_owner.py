"""Personal notification target; no inherited staff or company group defaults."""
import json
import os
from pathlib import Path


def owner_telegram_id():
    try:
        root = Path(os.environ.get('JAVIS_STATE_DIR', str(Path(__file__).parent)))
        settings = json.loads((root/'settings.json').read_text(encoding='utf-8-sig'))
        telegram = settings.get('telegram') or {}
        return str(telegram.get('owner_chat_id') or telegram.get('chat_id') or '').strip()
    except (OSError, ValueError, TypeError):
        return ''


OWNER_TELEGRAM_ID = owner_telegram_id()
