from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Awaitable, Callable, Mapping

from channel_context import generate_immediate_ack
from lark_status import STATUS_COPY, StatusReporter


DEFAULT_LARK_DOMAIN = "https://open.larksuite.com"


def _bat(value: str) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class LarkBotConfig:
    enabled: bool
    app_id: str
    app_secret: str
    domain: str = DEFAULT_LARK_DOMAIN

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "LarkBotConfig":
        source = os.environ if env is None else env
        return cls(
            enabled=_bat(source.get("LARK_BOT_ENABLED", "")),
            app_id=str(source.get("LARK_APP_ID", "")).strip(),
            app_secret=str(source.get("LARK_APP_SECRET", "")).strip(),
            domain=(str(source.get("LARK_DOMAIN", DEFAULT_LARK_DOMAIN)).strip() or DEFAULT_LARK_DOMAIN).rstrip("/"),
        )

    @property
    def configured(self) -> bool:
        return self.enabled and bool(self.app_id) and bool(self.app_secret)

    def public_status(self) -> dict:
        return {
            "enabled": self.enabled,
            "configured": self.configured,
            "app_id_set": bool(self.app_id),
            "app_secret_set": bool(self.app_secret),
            "domain": self.domain,
        }


@dataclass(frozen=True)
class LarkInboundMessage:
    message_id: str
    chat_id: str
    chat_type: str
    sender_open_id: str
    text: str
    bot_mentioned: bool = True
    root_id: str = ""
    parent_id: str = ""
    thread_id: str = ""


class MessageDeduper:
    def __init__(self, max_items: int = 1000):
        self.max_items = max(1, int(max_items))
        self._order = deque()
        self._items = set()

    def seen(self, message_id: str) -> bool:
        key = str(message_id or "").strip()
        if not key:
            return False
        if key in self._items:
            return True
        self._items.add(key)
        self._order.append(key)
        while len(self._order) > self.max_items:
            old = self._order.popleft()
            self._items.discard(old)
        return False

    def __len__(self) -> int:
        return len(self._items)


def _mention_open_id(mention: object) -> str:
    ident = getattr(mention, "id", None)
    return str(getattr(ident, "open_id", "") or "").strip()


def _strip_bot_mention(text: str, mentions: object, bot_open_id: str) -> str:
    cleaned = str(text or "")
    replacements = {}
    for mention in mentions or []:
        key = str(getattr(mention, "key", "") or "").strip()
        if not key:
            continue
        if _mention_open_id(mention) == bot_open_id:
            replacements[key] = ""
        else:
            name = str(getattr(mention, "name", "") or "").strip()
            replacements[key] = f"@{name}" if name else key
    if replacements:
        pattern = re.compile("|".join(re.escape(key) for key in sorted(replacements, key=len, reverse=True)))
        cleaned = pattern.sub(lambda match: replacements[match.group(0)], cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _post_payload(content: object) -> dict:
    if not isinstance(content, dict):
        return {}
    if isinstance(content.get("content"), list):
        return content
    for value in content.values():
        if isinstance(value, dict) and isinstance(value.get("content"), list):
            return value
    return {}


def _parse_post_content(content: object, bot_open_id: str = "") -> tuple[str, list[str]]:
    payload = _post_payload(content)
    bot_id = str(bot_open_id or "").strip()
    mentioned_ids: list[str] = []
    paragraphs: list[str] = []
    title = str(payload.get("title") or "").strip()
    if title:
        paragraphs.append(title)
    for block in payload.get("content") or []:
        if not isinstance(block, list):
            continue
        parts: list[str] = []
        for item in block:
            if not isinstance(item, dict):
                continue
            tag = str(item.get("tag") or "").lower()
            if tag == "at":
                user_id = str(item.get("user_id") or "").strip()
                if user_id:
                    mentioned_ids.append(user_id)
                if not bot_id or user_id != bot_id:
                    name = str(item.get("user_name") or "").strip()
                    parts.append(f"@{name}" if name else "")
            elif tag in ("text", "a"):
                parts.append(str(item.get("text") or ""))
        paragraph = "".join(parts).strip()
        if paragraph:
            paragraphs.append(paragraph)
    return "\n".join(paragraphs).strip(), mentioned_ids


def parse_message_event(
    data: object,
    bot_open_id: str = "",
    allow_unmentioned: bool = False,
) -> LarkInboundMessage | None:
    event = getattr(data, "event", None)
    sender = getattr(event, "sender", None)
    message = getattr(event, "message", None)
    if not sender or not message:
        return None
    if str(getattr(sender, "sender_type", "") or "").lower() in ("app", "bot"):
        return None
    chat_type = str(getattr(message, "chat_type", "") or "").lower()
    if chat_type not in ("p2p", "private", "group", "topic"):
        return None
    message_type = str(getattr(message, "message_type", "") or "").lower()
    if message_type not in ("text", "post"):
        return None
    try:
        content = json.loads(str(getattr(message, "content", "") or "{}"))
    except (TypeError, ValueError):
        return None
    bot_id = str(bot_open_id or "").strip()
    post_mentions: list[str] = []
    if message_type == "post":
        text, post_mentions = _parse_post_content(content, bot_id)
    else:
        text = str(content.get("text") or "").strip()
    bot_mentioned = True
    if chat_type in ("group", "topic"):
        mentions = getattr(message, "mentions", None) or []
        bot_mentioned = bool(bot_id) and (
            any(_mention_open_id(item) == bot_id for item in mentions)
            or bot_id in post_mentions
        )
        if not bot_mentioned and not allow_unmentioned:
            return None
        if message_type == "text" and bot_mentioned:
            text = _strip_bot_mention(text, mentions, bot_id)
    sender_id = getattr(sender, "sender_id", None)
    result = LarkInboundMessage(
        message_id=str(getattr(message, "message_id", "") or "").strip(),
        chat_id=str(getattr(message, "chat_id", "") or "").strip(),
        chat_type=chat_type,
        sender_open_id=str(getattr(sender_id, "open_id", "") or "").strip(),
        text=text,
        bot_mentioned=bot_mentioned,
        root_id=str(getattr(message, "root_id", "") or "").strip(),
        parent_id=str(getattr(message, "parent_id", "") or "").strip(),
        thread_id=str(getattr(message, "thread_id", "") or "").strip(),
    )
    return result if result.message_id and result.chat_id and result.text else None


def ignored_event_diagnostic(
    data: object,
    bot_open_id: str = "",
    allow_unmentioned: bool = False,
) -> dict:
    """Return metadata-only diagnostics for a rejected event, without message content or IDs."""
    event = getattr(data, "event", None)
    sender = getattr(event, "sender", None)
    message = getattr(event, "message", None)
    diagnostic = {
        "event_present": event is not None,
        "sender_present": sender is not None,
        "message_present": message is not None,
        "sender_type": str(getattr(sender, "sender_type", "") or "").lower(),
        "chat_type": str(getattr(message, "chat_type", "") or "").lower(),
        "message_type": str(getattr(message, "message_type", "") or "").lower(),
        "mention_count": 0,
        "bot_mentioned": False,
    }
    if not sender or not message:
        diagnostic["reason"] = "missing_sender_or_message"
        return diagnostic
    if diagnostic["sender_type"] in ("app", "bot"):
        diagnostic["reason"] = "sender_is_bot"
        return diagnostic
    if diagnostic["chat_type"] not in ("p2p", "private", "group", "topic"):
        diagnostic["reason"] = "unsupported_chat_type"
        return diagnostic
    if diagnostic["message_type"] not in ("text", "post"):
        diagnostic["reason"] = "unsupported_message_type"
        return diagnostic
    try:
        content = json.loads(str(getattr(message, "content", "") or "{}"))
    except (TypeError, ValueError):
        diagnostic["reason"] = "invalid_content_json"
        return diagnostic
    bot_id = str(bot_open_id or "").strip()
    post_mentions: list[str] = []
    if diagnostic["message_type"] == "post":
        text, post_mentions = _parse_post_content(content, bot_id)
    else:
        text = str(content.get("text") or "").strip()
    if diagnostic["chat_type"] in ("group", "topic"):
        mentions = list(getattr(message, "mentions", None) or [])
        diagnostic["mention_count"] = len(mentions) + len(post_mentions)
        diagnostic["bot_mentioned"] = bool(bot_id) and (
            any(_mention_open_id(item) == bot_id for item in mentions)
            or bot_id in post_mentions
        )
        if not bot_id:
            diagnostic["reason"] = "bot_identity_missing"
            return diagnostic
        if not diagnostic["bot_mentioned"] and not allow_unmentioned:
            diagnostic["reason"] = "bot_not_mentioned"
            return diagnostic
    required_present = bool(
        str(getattr(message, "message_id", "") or "").strip()
        and str(getattr(message, "chat_id", "") or "").strip()
        and text
    )
    diagnostic["reason"] = "accepted" if required_present else "missing_required_fields"
    return diagnostic


def _redact_error(value: object, config: LarkBotConfig) -> str:
    text = str(value or "")
    for secret in (config.app_id, config.app_secret):
        if secret:
            text = text.replace(secret, "[redacted]")
    text = re.sub(r"(wss?://[^\s?]+)\?[^\s]+", r"\1?[redacted]", text)
    text = re.sub(
        r"([?&](?:access_token|app_secret|token)=)[^&\s]+",
        r"\1[redacted]",
        text,
        flags=re.IGNORECASE,
    )
    return text[:1000]


def _status_event(progress: object) -> str:
    value = str(progress or "").strip()
    if value in STATUS_COPY:
        return value
    lowered = value.lower()
    if (
        value.startswith(("⚙", "✓", "🎨", "📌", "🔎", "["))
        or "đang dùng" in lowered
        or "đang gọi" in lowered
        or "công cụ" in lowered
    ):
        return "tool_running"
    if "soạn câu trả lời" in lowered:
        return "composing_answer"
    if "đường tắt" in lowered:
        return "provider_calling"
    return "provider_calling"


class _LarkStatusTransport:
    """Async adapter around the synchronous Lark status-card functions."""

    def __init__(self, bot: "LarkBot") -> None:
        self.bot = bot
        self._chat_id = ""
        self._reply_to = ""
        self._text_fallback_sent = False

    async def create(self, chat_id: str, reply_to: str, card: dict) -> str:
        self._chat_id = str(chat_id or "")
        self._reply_to = str(reply_to or "")
        try:
            result = await self._await_sync(self.bot.status_create_fn, chat_id, reply_to, card)
        except Exception:
            self.bot.status_card_errors += 1
            await self._send_text_fallback(card)
            return ""
        message_id = str(result or "").strip()
        if not message_id:
            self.bot.status_card_errors += 1
            await self._send_text_fallback(card)
            return ""
        self.bot.status_cards_created += 1
        self.bot.last_status_at = time.time()
        return message_id

    async def update(self, message_id: str, card: dict) -> None:
        try:
            await self._await_sync(self.bot.status_update_fn, message_id, card)
        except Exception:
            self.bot.status_card_errors += 1
            await self._send_text_fallback(card)
            return
        self.bot.status_cards_updated += 1
        self.bot.last_status_at = time.time()

    async def _send_text_fallback(self, card: dict) -> None:
        """Send at most one neutral text status if card transport is unavailable."""
        if self._text_fallback_sent or not self._chat_id or not self._reply_to:
            return
        self._text_fallback_sent = True
        try:
            elements = card.get("elements") if isinstance(card, dict) else []
            content = str((elements or [{}])[0].get("content") or "").strip()[:240]
            if content:
                await self._await_sync(
                    self.bot.send_fn, self._chat_id, self._reply_to, content)
        except Exception:
            return

    @staticmethod
    async def _await_sync(fn: Callable, *args):
        """Drain the worker thread before allowing cancellation to propagate."""
        worker = asyncio.create_task(asyncio.to_thread(fn, *args))
        cancellation_requested = False
        while True:
            try:
                result = await asyncio.shield(worker)
            except asyncio.CancelledError:
                cancellation_requested = True
                continue
            except BaseException:
                if cancellation_requested:
                    raise asyncio.CancelledError
                raise
            else:
                break
        if cancellation_requested:
            raise asyncio.CancelledError
        return result


def build_lark_interactive_card(text: str, default_title: str = "Nova") -> dict:
    raw = _clean_channel_reply(str(text or "")).strip()
    if not raw:
        return {
            "config": {"wide_screen_mode": True},
            "header": {"template": "blue", "title": {"tag": "plain_text", "content": default_title}},
            "elements": [{"tag": "markdown", "content": "..."}],
        }

    # 1. Phát hiện và trích xuất thông báo loop nền nếu có
    loop_match = re.search(
        r"(?:✅|⚠|❌)?\s*Loop ['\"]?([^'\"\n]+?)['\"]?\s+vừa chạy(?:\s*\([^)]*\))?\.?",
        raw,
        re.IGNORECASE,
    )
    loop_name = ""
    if loop_match:
        loop_name = loop_match.group(1).strip()
        raw = raw.replace(loop_match.group(0), "").strip()

    # 2. Làm sạch các dòng trạng thái trung gian của agent / log kỹ thuật
    cleaned_lines = []
    for line in raw.split("\n"):
        l = line.strip()
        if re.match(r"^(?:I have launched|Waiting for|Đang thực hiện truy xuất|\*{0,2}Nova\*{0,2}\s+đang\s+(?:tiến hành|tính toán|kiểm tra|quét|chờ))", l, re.I):
            continue
        if re.match(r"^(?:###\s*)?(?:\*{0,2}(?:Báo cáo thực hiện|Báo cáo thao tác|Nhật ký thao tác|File cập nhật|Hành động)\*{0,2}:?)", l, re.I):
            continue
        if re.match(r"^-\s+\*{0,2}(?:Hành động|File cập nhật)\*{0,2}:", l, re.I):
            continue
        cleaned_lines.append(line)
    raw = "\n".join(cleaned_lines).strip()

    title = default_title
    template = "blue"

    if loop_name:
        title = f"📊 {loop_name}" if any(k in loop_name.lower() for k in ("ads", "báo cáo", "chi tiêu")) else f"⚡ {loop_name}"

    lines = [line for line in raw.split("\n")]
    first_line = lines[0].strip() if lines else ""
    if (
        first_line.startswith(("#", "📊", "🎯", "📢", "💰", "📌", "🚨", "🔔", "✅", "⚠"))
        or (len(first_line) <= 50 and not first_line.startswith(("-", "*", "•")) and ":" not in first_line)
    ):
        extracted = re.sub(r"^#+\s*", "", first_line).strip().replace("**", "").replace("*", "")
        if 2 < len(extracted) <= 50:
            title = extracted
            lines = lines[1:]
            raw = "\n".join(lines).strip()

    # Xóa các vạch phân cách dư thừa ở đầu và cuối
    raw = re.sub(r"(\n\s*---\s*)+\Z", "", raw).strip()
    raw = re.sub(r"\A(\s*---\s*\n)+", "", raw).strip()

    low = (title + " " + raw).lower()
    if any(k in low for k in ("lỗi", "thất bại", "failed", "error")):
        template = "red"
    elif any(k in low for k in ("cảnh báo", "warning", "chú ý", "lưu ý")):
        template = "orange"
    elif any(k in low for k in ("ads", "meta", "báo cáo", "chi tiêu", "doanh thu")):
        template = "blue"
    elif any(k in low for k in ("thành công", "hoàn thành", "success")):
        template = "green"

    raw_sections = re.split(r"\n\s*---\s*\n", raw)
    elements = []
    for idx, sec in enumerate(raw_sections):
        sec_text = sec.strip()
        if not sec_text:
            continue
        sec_lines = []
        for l in sec_text.split("\n"):
            sl = l.strip()
            if sl.startswith(("- ", "* ")):
                sec_lines.append("• " + sl[2:])
            elif re.match(r"^#{1,6}\s+", sl):
                heading_text = re.sub(r"^#{1,6}\s+", "", sl).strip()
                clean_heading = heading_text.strip("*").strip()
                sec_lines.append(f"**{clean_heading}**")
            else:
                sec_lines.append(l)
        formatted_sec = "\n".join(sec_lines).strip()
        # Chuyển đổi triệt để mọi cú pháp heading (#, ##, ###) thành chữ in đậm
        formatted_sec = re.sub(
            r"(?m)^#{1,6}\s+(.+)$",
            lambda m: f"**{m.group(1).strip().strip('*').strip()}**",
            formatted_sec,
        )
        # Bọc đường dẫn tệp tương đối như presentations/... trong inline code `...`
        # để Lark markdown không tự biến thành hyperlink giả làm lỗi DNS khi bấm.
        formatted_sec = re.sub(
            r"(?<![`'\"A-Za-z0-9_])(presentations/[^\s`'\"()\[\]<>]+)",
            r"`\1`",
            formatted_sec,
        )
        if formatted_sec:
            elements.append({"tag": "markdown", "content": formatted_sec})
            if idx < len(raw_sections) - 1:
                elements.append({"tag": "hr"})

    if not elements:
        clean_raw = re.sub(
            r"(?m)^#{1,6}\s+(.+)$",
            lambda m: f"**{m.group(1).strip().strip('*').strip()}**",
            raw,
        )
        clean_raw = re.sub(
            r"(?<![`'\"A-Za-z0-9_])(presentations/[^\s`'\"()\[\]<>]+)",
            r"`\1`",
            clean_raw,
        )
        elements.append({"tag": "markdown", "content": clean_raw})

    if loop_name:
        elements.append({
            "tag": "note",
            "elements": [{"tag": "plain_text", "content": f"⚡ Tự động: {loop_name}"}],
        })

    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": template,
            "title": {"tag": "plain_text", "content": title[:60]},
        },
        "elements": elements,
    }


def _clean_channel_reply(text: str) -> str:
    cleaned = str(text or "").strip()
    cleaned = re.sub(r"\n*_\(\s*Lưu ý của Javis:.*?\)_", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"\n*_\(\s*Note from Javis:.*?\)_", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"\n*\(\s*Lưu ý của Javis:.*?\)", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"\n*\(\s*Note from Javis:.*?\)", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"\n*\(\s*(?:Em|Tôi|Bot|Nova)?\s*đã\s+(?:xuất|gửi|lưu).*?\)", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"\n*\(\s*(?:Báo cáo thực hiện|Nhật ký thao tác|File cập nhật).*?\)", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return cleaned.strip()


class LarkBot:
    def __init__(
        self,
        config: LarkBotConfig,
        answer_fn: Callable[..., Awaitable[dict | str]],
        loop: asyncio.AbstractEventLoop,
        sdk_factory: Callable[[LarkBotConfig, Callable[[object], None]], object] | None = None,
        send_fn: Callable[[str, str, str], None] | None = None,
        send_file_fn: Callable[[str, str, str, str], tuple[bool, str]] | None = None,
        bot_open_id: str = "",
        identity_resolver: Callable[[LarkBotConfig], str] | None = None,
        status_create_fn: Callable[[str, str, dict], str] | None = None,
        status_update_fn: Callable[[str, dict], None] | None = None,
        status_clock: Callable[[], float] | None = None,
        status_cards_enabled: bool = True,
        status_min_interval_seconds: float = 1.0,
        long_running_notice_seconds: float = 15.0,
        status_sleep_fn: Callable[[float], Awaitable[None]] | None = None,
    ):
        self.config = config
        self.answer_fn = answer_fn
        self.loop = loop
        self.sdk_factory = sdk_factory or self._build_default_sdk
        self.send_fn = send_fn or self._send_default
        self.send_file_fn = send_file_fn or self._send_file_default
        self.bot_open_id = str(bot_open_id or "").strip()
        self.identity_resolver = identity_resolver or self._resolve_default_bot_open_id
        self.status_create_fn = status_create_fn or self._status_create_default
        self.status_update_fn = status_update_fn or self._status_update_default
        self.status_clock = status_clock or time.monotonic
        self.status_cards_enabled = bool(status_cards_enabled)
        try:
            self.status_min_interval_seconds = max(1.0, float(status_min_interval_seconds))
        except (TypeError, ValueError):
            self.status_min_interval_seconds = 1.0
        try:
            self.long_running_notice_seconds = max(0.0, float(long_running_notice_seconds))
        except (TypeError, ValueError):
            self.long_running_notice_seconds = 15.0
        self.status_sleep_fn = status_sleep_fn or asyncio.sleep
        self.state = "off"
        self.last_error = ""
        self.group_chat_error = ""
        self.last_raw_event_at = 0.0
        self.last_event_at = 0.0
        self.last_reply_at = 0.0
        self.raw_events = 0
        self.ignored_events = 0
        self.last_ignored_reason = ""
        self.last_ignored_event: dict = {}
        self.received = 0
        self.replied = 0
        self.status_cards_created = 0
        self.status_cards_updated = 0
        self.status_card_errors = 0
        self.last_status_at = 0.0
        self._thread: threading.Thread | None = None
        self._sdk_client = None
        self._api_client = None
        self._deduper = MessageDeduper()
        self._dedupe_lock = threading.Lock()
        # Mỗi chat chỉ có một lượt engine đang chạy. Lark có thể đẩy hai tin gần như đồng thời;
        # nếu cả hai cùng resume một Codex thread thì thread-store báo "active writer".
        # Khóa theo chat_id giữ thứ tự trong cùng cuộc chat nhưng không chặn các chat khác.
        self._chat_locks: dict[str, asyncio.Lock] = {}
        self._stop_requested = threading.Event()

    @property
    def is_alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def status(self) -> dict:
        return {
            **self.config.public_status(),
            "state": self.state,
            "last_error": _redact_error(self.last_error, self.config),
            "last_raw_event_at": self.last_raw_event_at,
            "last_event_at": self.last_event_at,
            "last_reply_at": self.last_reply_at,
            "raw_events": self.raw_events,
            "ignored_events": self.ignored_events,
            "last_ignored_reason": self.last_ignored_reason,
            "last_ignored_event": dict(self.last_ignored_event),
            "received": self.received,
            "replied": self.replied,
            "status_cards_created": self.status_cards_created,
            "status_cards_updated": self.status_cards_updated,
            "status_card_errors": self.status_card_errors,
            "last_status_at": self.last_status_at,
            "group_chat_ready": bool(self.bot_open_id),
            "group_chat_error": _redact_error(self.group_chat_error, self.config),
            "restart_required": self.state == "stopping" and self.is_alive,
        }

    def start(self) -> bool:
        if not self.config.configured:
            self.state = "not_configured"
            return False
        if self._thread and self._thread.is_alive():
            return True
        self.last_error = ""
        self.state = "starting"
        self._stop_requested.clear()
        self._thread = threading.Thread(
            target=self._run_sdk,
            name="javis-lark-bot",
            daemon=True,
        )
        self._thread.start()
        return True

    def _run_sdk(self) -> None:
        try:
            if not self.bot_open_id:
                try:
                    self.bot_open_id = str(self.identity_resolver(self.config) or "").strip()
                    self.group_chat_error = "" if self.bot_open_id else "Không lấy được bot open_id từ Lark."
                except Exception as exc:
                    self.group_chat_error = _redact_error(exc, self.config)
            client = self.sdk_factory(self.config, self.accept_event)
            self._sdk_client = client
            if self._stop_requested.is_set():
                self.state = "off"
                return
            self.state = "running"
            starter = getattr(client, "start", None)
            if not callable(starter):
                raise RuntimeError("Lark SDK client does not provide start()")
            starter()
            if not self._stop_requested.is_set():
                self.state = "stopped"
        except Exception as exc:
            self.last_error = _redact_error(exc, self.config)
            self.state = "error"

    def stop(self) -> None:
        self._stop_requested.set()
        thread = self._thread
        client = self._sdk_client
        if client is None:
            self.state = "stopping" if thread and thread.is_alive() else "off"
            return
        self.state = "stopping"
        stopper = None
        for method_name in ("stop", "close", "disconnect"):
            candidate = getattr(client, method_name, None)
            if callable(candidate):
                stopper = candidate
                break
        if stopper is None:
            self.last_error = (
                "Lark SDK không hỗ trợ dừng persistent connection trong tiến trình; "
                "hãy restart tiến trình Javis để áp dụng cấu hình mới."
            )
            return
        try:
            stopper()
        except Exception as exc:
            self.last_error = _redact_error(exc, self.config)
        if thread and thread.is_alive():
            thread.join(timeout=3.0)
        self.state = "off" if not thread or not thread.is_alive() else "stopping"

    def accept_event(self, data: object) -> None:
        self.raw_events += 1
        self.last_raw_event_at = time.time()
        message = parse_message_event(data, self.bot_open_id, allow_unmentioned=True)
        if message is None:
            diagnostic = ignored_event_diagnostic(data, self.bot_open_id, allow_unmentioned=True)
            self.ignored_events += 1
            self.last_ignored_reason = str(diagnostic.get("reason") or "unknown")
            self.last_ignored_event = diagnostic
            return
        with self._dedupe_lock:
            if self._deduper.seen(message.message_id):
                return
        self.received += 1
        self.last_event_at = time.time()
        try:
            future = asyncio.run_coroutine_threadsafe(self._handle_message(message), self.loop)
            future.add_done_callback(self._record_future_error)
        except Exception as exc:
            self.last_error = _redact_error(exc, self.config)

    def _record_future_error(self, future) -> None:
        try:
            future.result()
        except Exception as exc:
            self.last_error = _redact_error(exc, self.config)

    async def _handle_message(self, message: LarkInboundMessage) -> None:
        lock = self._chat_locks.setdefault(message.chat_id, asyncio.Lock())
        async with lock:
            reporter = (StatusReporter(
                _LarkStatusTransport(self),
                message.chat_id,
                message.message_id,
                min_interval=self.status_min_interval_seconds,
                clock=self.status_clock,
            ) if self.status_cards_enabled else None)
            long_running_task: asyncio.Task | None = None
            ticker_task: asyncio.Task | None = None
            meta = {
                "chat_id": message.chat_id,
                "chat_type": "group" if message.chat_type in ("group", "topic") else "private",
                "user_id": message.sender_open_id,
                "user_name": "",
                "message_id": message.message_id,
            }
            if not message.bot_mentioned:
                meta["bot_mentioned"] = False
            if message.root_id:
                meta["root_id"] = message.root_id
            if message.parent_id:
                meta["parent_id"] = message.parent_id
            if message.thread_id:
                meta["thread_id"] = message.thread_id

            # Nếu tin nhắn trong nhóm không tag bot: chạy phán xử, nếu im lặng thì thoát không tạo card rác
            if not message.bot_mentioned:
                try:
                    result = await self.answer_fn(message.text, meta, None)
                except Exception as exc:
                    self.last_error = _redact_error(exc, self.config)
                    return
                is_silent = False
                if isinstance(result, dict) and (result.get("silent") or not result.get("text")):
                    is_silent = True
                elif not result:
                    is_silent = True
                if is_silent:
                    return
                text = str(result.get("text") or "") if isinstance(result, dict) else str(result or "")
                text = _clean_channel_reply(text)
                if text:
                    await asyncio.to_thread(self.send_fn, message.chat_id, message.message_id, text)
                    if isinstance(result, dict):
                        for f in (result.get("files") or []):
                            fpath = f.get("path") if isinstance(f, dict) else f
                            fpath = str(fpath or "").strip()
                            if fpath and os.path.isfile(fpath):
                                await asyncio.to_thread(self.send_file, message.chat_id, fpath, message.message_id)
                    self.replied += 1
                    self.last_reply_at = time.time()
                return

            async def progress(progress_text: str) -> None:
                if reporter is not None:
                    await reporter.emit(_status_event(progress_text), str(progress_text or ""))

            try:
                if reporter is not None:
                    await reporter.start()
                    long_running_task = asyncio.create_task(self._emit_long_running(reporter))
                    ticker_task = asyncio.create_task(self._run_status_ticker(reporter))

                # Gửi phản hồi tư duy & xác nhận tức thì (Phương án 1)
                ack_text = generate_immediate_ack(message.text)
                if ack_text:
                    try:
                        await asyncio.to_thread(self.send_fn, message.chat_id, message.message_id, ack_text)
                    except Exception as ack_err:
                        self.last_error = _redact_error(ack_err, self.config)

                result = await self.answer_fn(message.text, meta, progress)
                text = str(result.get("text") or "") if isinstance(result, dict) else str(result or "")
                text = _clean_channel_reply(text)
                if not text:
                    incident_id = f"JV-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
                    text = (
                        "⚠ Nova chưa thể trả lời lúc này. Vui lòng thử lại sau. "
                        f"Mã sự cố: {incident_id}"
                    )
                    result = {"text": text, "status": "failed", "incident_id": incident_id}
                failed_result = (
                    isinstance(result, dict)
                    and str(result.get("status") or "").strip().lower() == "failed"
                )
                incident_id = str(result.get("incident_id") or "") if failed_result else ""
                if failed_result and not incident_id:
                    incident_id = f"JV-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
                await asyncio.to_thread(self.send_fn, message.chat_id, message.message_id, text)
                await self._finish_status(
                    reporter, long_running_task, ticker_task,
                    complete=not failed_result,
                    incident_id=incident_id,
                )
                long_running_task = None
                ticker_task = None
                if not failed_result and isinstance(result, dict):
                    for f in (result.get("files") or []):
                        fpath = f.get("path") if isinstance(f, dict) else f
                        fpath = str(fpath or "").strip()
                        if fpath and os.path.isfile(fpath):
                            try:
                                ok, err = await asyncio.to_thread(self.send_file, message.chat_id, fpath, message.message_id)
                                if not ok:
                                    print(f"[lark send_file] {fpath}: {err}", file=sys.stderr)
                            except Exception as _fe:
                                print(f"[lark send_file] {type(_fe).__name__}: {_fe}", file=sys.stderr)
                self.replied += 1
                self.last_reply_at = time.time()
            except asyncio.CancelledError:
                await self._finish_status(reporter, long_running_task, ticker_task, incident_id="cancelled")
                long_running_task = None
                ticker_task = None
                raise
            except Exception:
                incident_id = uuid.uuid4().hex[:12]
                await self._finish_status(reporter, long_running_task, ticker_task, incident_id=incident_id)
                long_running_task = None
                ticker_task = None
                raise
            finally:
                await self._cancel_task(long_running_task)
                await self._cancel_task(ticker_task)

    async def _emit_long_running(self, reporter: StatusReporter) -> None:
        await self.status_sleep_fn(self.long_running_notice_seconds)
        await reporter.emit("long_running")

    async def _run_status_ticker(self, reporter: StatusReporter) -> None:
        try:
            while True:
                await asyncio.sleep(2.0)
                await reporter.tick()
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    async def _finish_status(
        self,
        reporter: StatusReporter | None,
        long_running_task: asyncio.Task | None,
        ticker_task: asyncio.Task | None = None,
        *,
        complete: bool = False,
        incident_id: str = "",
    ) -> None:
        await self._cancel_task(long_running_task)
        await self._cancel_task(ticker_task)
        if reporter is None:
            return
        if complete:
            await reporter.complete()
        elif incident_id:
            await reporter.fail(incident_id)

    @staticmethod
    async def _cancel_task(task: asyncio.Task | None) -> None:
        if task is None:
            return
        if not task.done():
            task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            return
        except Exception:
            return

    def _status_create_default(self, chat_id: str, reply_to: str, card: dict) -> str:
        del reply_to
        from lark_oapi.api.im.v1 import CreateMessageRequest, CreateMessageRequestBody

        request = (
            CreateMessageRequest.builder()
            .receive_id_type("chat_id")
            .request_body(
                CreateMessageRequestBody.builder()
                .receive_id(chat_id)
                .msg_type("interactive")
                .content(json.dumps(card, ensure_ascii=False))
                .build()
            )
            .build()
        )
        response = self._get_api_client().im.v1.message.create(request)
        if not response.success():
            raise RuntimeError("Lark status card create failed")
        return str(getattr(getattr(response, "data", None), "message_id", "") or "")

    def _status_update_default(self, message_id: str, card: dict) -> None:
        from lark_oapi.api.im.v1 import PatchMessageRequest, PatchMessageRequestBody

        request = (
            PatchMessageRequest.builder()
            .message_id(message_id)
            .request_body(
                PatchMessageRequestBody.builder()
                .content(json.dumps(card, ensure_ascii=False))
                .build()
            )
            .build()
        )
        response = self._get_api_client().im.v1.message.patch(request)
        if not response.success():
            raise RuntimeError("Lark status card update failed")

    def _resolve_default_bot_open_id(self, config: LarkBotConfig) -> str:
        import httpx
        try:
            r1 = httpx.post(f"{config.domain}/open-apis/auth/v3/tenant_access_token/internal", json={
                "app_id": config.app_id,
                "app_secret": config.app_secret,
            }, timeout=10, trust_env=False)
            tok = (r1.json() or {}).get("tenant_access_token")
            if not tok:
                return ""
            r2 = httpx.get(f"{config.domain}/open-apis/bot/v3/info", headers={
                "Authorization": f"Bearer {tok}",
            }, timeout=10, trust_env=False)
            return str(((r2.json() or {}).get("bot") or {}).get("open_id") or "").strip()
        except Exception as e:
            print(f"[lark bot_identity] {type(e).__name__}: {e}", file=sys.stderr)
            return ""

    @staticmethod
    def _build_default_sdk(
        config: LarkBotConfig,
        event_handler: Callable[[object], None],
    ) -> object:
        import lark_oapi as lark

        dispatcher = (
            lark.EventDispatcherHandler.builder("", "", lark.LogLevel.CRITICAL)
            .register_p2_im_message_receive_v1(event_handler)
            .build()
        )
        return lark.ws.Client(
            config.app_id,
            config.app_secret,
            event_handler=dispatcher,
            log_level=lark.LogLevel.CRITICAL,
            domain=config.domain,
        )

    def _get_api_client(self):
        if self._api_client is None:
            import lark_oapi as lark

            self._api_client = (
                lark.Client.builder()
                .app_id(self.config.app_id)
                .app_secret(self.config.app_secret)
                .domain(self.config.domain)
                .log_level(lark.LogLevel.CRITICAL)
                .build()
            )
        return self._api_client

    def _send_default(self, chat_id: str, message_id: str, text: str) -> None:
        from lark_oapi.api.im.v1 import (
            CreateMessageRequest,
            CreateMessageRequestBody,
            ReplyMessageRequest,
            ReplyMessageRequestBody,
        )

        client = self._get_api_client()
        # 1. Ưu tiên gửi Interactive Card
        try:
            card = build_lark_interactive_card(text)
            card_content = json.dumps(card, ensure_ascii=False)
            reply_request = (
                ReplyMessageRequest.builder()
                .message_id(message_id)
                .request_body(
                    ReplyMessageRequestBody.builder()
                    .msg_type("interactive")
                    .content(card_content)
                    .build()
                )
                .build()
            )
            response = client.im.v1.message.reply(reply_request)
            if response.success():
                return
        except Exception:
            pass

        # 2. Thử tạo message card mới nếu reply không thành công
        try:
            card = build_lark_interactive_card(text)
            card_content = json.dumps(card, ensure_ascii=False)
            create_request = (
                CreateMessageRequest.builder()
                .receive_id_type("chat_id")
                .request_body(
                    CreateMessageRequestBody.builder()
                    .receive_id(chat_id)
                    .msg_type("interactive")
                    .content(card_content)
                    .build()
                )
                .build()
            )
            fallback = client.im.v1.message.create(create_request)
            if fallback.success():
                return
        except Exception:
            pass

        # 3. Fallback sang văn bản thuần nếu card bị từ chối
        from zalo_bot import clean_zalo_markdown
        clean_text = clean_zalo_markdown(str(text or ""))[:20000]
        content = json.dumps({"text": clean_text}, ensure_ascii=False)
        reply_request = (
            ReplyMessageRequest.builder()
            .message_id(message_id)
            .request_body(
                ReplyMessageRequestBody.builder()
                .msg_type("text")
                .content(content)
                .build()
            )
            .build()
        )
        response = None
        try:
            response = client.im.v1.message.reply(reply_request)
            if response.success():
                return
        except Exception:
            response = None
        create_request = (
            CreateMessageRequest.builder()
            .receive_id_type("chat_id")
            .request_body(
                CreateMessageRequestBody.builder()
                .receive_id(chat_id)
                .msg_type("text")
                .content(content)
                .build()
            )
            .build()
        )
        fallback = client.im.v1.message.create(create_request)
        if not fallback.success():
            raise RuntimeError(
                "Lark reply failed: reply_code=%s create_code=%s"
                % (getattr(response, "code", "exception"), getattr(fallback, "code", "unknown"))
            )

    def send_text(self, chat_id: str, text: str, receive_id_type: str = "chat_id") -> tuple[bool, str]:
        from lark_oapi.api.im.v1 import (
            CreateMessageRequest,
            CreateMessageRequestBody,
        )

        client = self._get_api_client()
        # 1. Ưu tiên gửi Interactive Card
        try:
            card = build_lark_interactive_card(text)
            card_content = json.dumps(card, ensure_ascii=False)
            create_request = (
                CreateMessageRequest.builder()
                .receive_id_type(receive_id_type)
                .request_body(
                    CreateMessageRequestBody.builder()
                    .receive_id(chat_id)
                    .msg_type("interactive")
                    .content(card_content)
                    .build()
                )
                .build()
            )
            resp = client.im.v1.message.create(create_request)
            if resp.success():
                return True, ""
        except Exception:
            pass

        # 2. Fallback text thuần nếu card lỗi
        from zalo_bot import clean_zalo_markdown
        clean_text = clean_zalo_markdown(str(text or ""))[:20000]
        content = json.dumps({"text": clean_text}, ensure_ascii=False)
        create_request = (
            CreateMessageRequest.builder()
            .receive_id_type(receive_id_type)
            .request_body(
                CreateMessageRequestBody.builder()
                .receive_id(chat_id)
                .msg_type("text")
                .content(content)
                .build()
            )
            .build()
        )
        try:
            resp = client.im.v1.message.create(create_request)
            if resp.success():
                return True, ""
            return False, f"Lark code={resp.code}: {resp.msg}"
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def upload_file(self, file_path: str, file_name: str = "", file_type: str = "") -> tuple[bool, str, str]:
        """Upload file lên Lark Open API để lấy file_key. Trả về (success, file_key, error_message)."""
        from lark_oapi.api.im.v1 import CreateFileRequest, CreateFileRequestBody

        if not os.path.isfile(file_path):
            return False, "", f"File không tồn tại: {file_path}"

        fname = str(file_name or "").strip() or os.path.basename(file_path)
        ftype = str(file_type or "").strip().lower()
        if not ftype:
            ext = os.path.splitext(fname)[1].lower()
            if ext in (".pptx", ".ppt"):
                ftype = "ppt"
            elif ext == ".pdf":
                ftype = "pdf"
            elif ext in (".docx", ".doc"):
                ftype = "doc"
            elif ext in (".xlsx", ".xls"):
                ftype = "xls"
            elif ext in (".mp4", ".mov"):
                ftype = "mp4"
            elif ext in (".opus", ".ogg"):
                ftype = "opus"
            else:
                ftype = "stream"

        client = self._get_api_client()
        try:
            with open(file_path, "rb") as f:
                request = (
                    CreateFileRequest.builder()
                    .request_body(
                        CreateFileRequestBody.builder()
                        .file_type(ftype)
                        .file_name(fname)
                        .file(f)
                        .build()
                    )
                    .build()
                )
                resp = client.im.v1.file.create(request)
                if not resp.success():
                    return False, "", f"Lark upload error code={resp.code}: {resp.msg}"
                file_key = str(getattr(resp.data, "file_key", "") or "").strip()
                if not file_key:
                    return False, "", "Lark upload không trả về file_key"
                return True, file_key, ""
        except Exception as exc:
            return False, "", f"{type(exc).__name__}: {exc}"

    def _send_file_default(
        self,
        chat_id: str,
        file_path: str,
        message_id: str = "",
        receive_id_type: str = "chat_id",
    ) -> tuple[bool, str]:
        from lark_oapi.api.im.v1 import (
            CreateMessageRequest,
            CreateMessageRequestBody,
            ReplyMessageRequest,
            ReplyMessageRequestBody,
        )

        ok, file_key, err = self.upload_file(file_path)
        if not ok:
            return False, err

        client = self._get_api_client()
        payload = json.dumps({"file_key": file_key})
        cid = str(chat_id or "").strip()
        rec_type = receive_id_type
        if rec_type == "chat_id" and cid.startswith("ou_"):
            rec_type = "open_id"

        # 1. Thử reply vào message_id nếu có
        if message_id:
            try:
                reply_req = (
                    ReplyMessageRequest.builder()
                    .message_id(message_id)
                    .request_body(
                        ReplyMessageRequestBody.builder()
                        .msg_type("file")
                        .content(payload)
                        .build()
                    )
                    .build()
                )
                resp = client.im.v1.message.reply(reply_req)
                if resp.success():
                    return True, ""
            except Exception:
                pass

        # 2. Gửi trực tiếp vào chat_id
        try:
            create_req = (
                CreateMessageRequest.builder()
                .receive_id_type(rec_type)
                .request_body(
                    CreateMessageRequestBody.builder()
                    .receive_id(cid)
                    .msg_type("file")
                    .content(payload)
                    .build()
                )
                .build()
            )
            resp = client.im.v1.message.create(create_req)
            if resp.success():
                return True, ""
            return False, f"Lark code={resp.code}: {resp.msg}"
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def send_file(
        self,
        chat_id: str,
        file_path: str,
        message_id: str = "",
        receive_id_type: str = "chat_id",
    ) -> tuple[bool, str]:
        return self.send_file_fn(chat_id, file_path, message_id, receive_id_type)

