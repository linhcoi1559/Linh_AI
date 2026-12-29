"""SDK-independent lifecycle for one Lark processing-status card.

The reporter owns only lifecycle decisions.  A Lark SDK adapter supplies the small
``create``/``update`` transport contract, keeping provider execution and status rendering
decoupled from the SDK.
"""
from __future__ import annotations

import re
import time
from typing import Any, Callable, Protocol


STATUS_COPY = {
    "request_received": ("⏳", "Nova đang nghĩ"),
    "route_selecting": ("🧭", "Nova đang phân tích"),
    "permission_checking": ("🔐", "Nova đang kiểm tra quyền"),
    "knowledge_searching": ("🔎", "Nova đang tìm kiếm dữ liệu"),
    "provider_calling": ("⏳", "Nova đang nghĩ"),
    "tool_running": ("⚙️", "Nova đang xử lý tác vụ"),
    "composing_answer": ("✍️", "Nova đang soạn câu trả lời"),
    "fallback_switching": ("🔄", "Nova đang chuyển phương án dự phòng"),
    "long_running": ("⏳", "Nova đang xử lý"),
    "completed": ("✅", "Hoàn thành"),
    "failed": ("⚠️", "Nova chưa thể hoàn thành yêu cầu lúc này"),
}


def sanitize_live_step(event: str, detail: str) -> str:
    """Sanitize detail into a safe, user-friendly live step description.

    Translates technical tool names (run_command, schedule, view_file...) into
    friendly Vietnamese actions, while strictly hiding provider models, keys,
    tokens, and diagnostics.
    """
    if event in ("provider_calling", "fallback_switching", "long_running", "failed"):
        return ""
    text = str(detail or "").strip()
    if not text:
        return ""
    lower = text.lower()
    if any(s in lower for s in ("sk-", "token", "secret", "bearer", "password", "apikey", "api_key")):
        return ""
    if any(p in lower for p in ("gemini", "openai", "anthropic", "claude", "openrouter", "deepseek", "groq", "ollama")):
        return ""
    if text.startswith("{") and text.endswith("}"):
        return ""

    # 1. Nhận diện ngữ cảnh tạo/sửa slide PowerPoint
    if "pptx" in lower or "slide" in lower:
        return "🎨 Đang tạo và tinh chỉnh slide PowerPoint..."

    # 2. Lịch trình / Nhắc hẹn
    if "javis_schedule" in lower or "schedule" in lower:
        if any(k in lower for k in ("cancel", "hủy", "xóa")):
            return "📅 Đang hủy lịch hẹn..."
        if any(k in lower for k in ("add", "create", "thêm", "tạo")):
            return "📅 Đang thiết lập lịch tự động..."
        return "📅 Đang kiểm tra danh sách lịch hẹn & nhắc nhở..."

    # 3. Tác vụ công việc / Kanban
    if "javis_tasks" in lower or "javis_task" in lower or "kanban" in lower:
        if any(k in lower for k in ("add", "create", "thêm", "tạo")):
            return "📋 Đang tạo tác vụ công việc mới..."
        if any(k in lower for k in ("update", "edit", "done", "cập nhật")):
            return "📋 Đang cập nhật tiến độ công việc..."
        return "📋 Đang kiểm tra danh sách công việc..."

    # 4. Tài liệu & thư mục
    if "javis_read_file" in lower or "view_file" in lower or "read_file" in lower:
        return "🔎 Đang đọc và nghiên cứu tài liệu..."
    if "javis_list_dir" in lower or "list_dir" in lower:
        return "📂 Đang duyệt thư mục tài liệu..."
    if "javis_write_file" in lower or "write_to_file" in lower or "write" in lower:
        return "📝 Đang khởi tạo tệp tài liệu..."
    if "javis_edit_file" in lower or "replace_file_content" in lower or "edit" in lower or "notebookedit" in lower:
        return "✏️ Đang cập nhật nội dung tài liệu..."

    # 5. Tra cứu công cụ & bộ nhớ & kết nối
    if "javis_search_tools" in lower or "search_tools" in lower:
        return "🔎 Đang tra cứu công cụ phù hợp..."
    if "javis_run_tool" in lower or "run_tool" in lower:
        return "⚙️ Đang thực thi công cụ chuyên dụng..."
    if "javis_memory" in lower or "memory" in lower:
        return "🧠 Đang tra cứu bộ nhớ hệ thống..."
    if "javis_connections" in lower or "connections" in lower:
        return "🔌 Đang kiểm tra kết nối hệ thống..."

    # 6. Lệnh & Web
    if "run_command" in lower or "bash" in lower:
        return "⚙️ Đang thực thi mã lệnh xử lý..."
    if "search_web" in lower or "read_url_content" in lower:
        return "🌐 Đang tra cứu thông tin trên Internet..."
    if "generate_image" in lower:
        return "🖼️ Đang thiết kế hình ảnh..."
    if "ask_question" in lower:
        return "💬 Đang chuẩn bị câu hỏi phản hồi..."
    if "manage_task" in lower:
        return "⏳ Đang điều phối tác vụ nền..."

    # Xóa tiền tố "Đang gọi:" hoặc "Đang dùng công cụ:" nếu còn sót tên tiếng Anh kỹ thuật
    clean = re.sub(r"^⚙\s*(?:Đang gọi|Đang dùng công cụ):\s*", "", text).strip()
    if clean.isascii() and "_" in clean:
        return "⚙️ Đang xử lý tác vụ..."

    if text.startswith(("⚙", "✍", "✓", "🔎", "⏳", "[", "•", "-", "📌", "📅", "📋", "📝", "✏️", "📂", "🎨", "🖼️", "🌐")):
        return text[:100]

    return f"⚙️ {text[:90]}"


class StatusTransport(Protocol):
    """The minimal async transport supplied by the Lark integration layer."""

    async def create(self, chat_id: str, reply_to: str, card: dict[str, Any]) -> str:
        """Create the one interactive status card and return its message ID."""

    async def update(self, message_id: str, card: dict[str, Any]) -> None:
        """Patch the existing interactive status card."""


class StatusReporter:
    """Create one neutral status card and update it without disrupting the AI turn."""

    def __init__(
        self,
        transport: StatusTransport,
        chat_id: str,
        reply_to: str,
        min_interval: float = 1.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.transport = transport
        self.chat_id = str(chat_id or "")
        self.reply_to = str(reply_to or "")
        try:
            self.min_interval = max(1.0, float(min_interval))
        except (TypeError, ValueError):
            self.min_interval = 1.0
        self.clock = clock or time.monotonic

        self.message_id = ""
        self.last_error = ""
        self._started = False
        self._terminal = False
        self._last_card: dict[str, Any] | None = None
        self._last_sent_at: float | None = None
        self._start_ts: float | None = None
        self._current_event = "request_received"
        self._current_detail = ""

    async def start(self) -> None:
        """Create the status card once; failed creation disables later update attempts."""
        if self._started or self._terminal:
            return
        self._started = True
        self._start_ts = self.clock()
        self._current_event = "request_received"
        self._current_detail = ""
        card = self._card_for("request_received")
        try:
            message_id = await self.transport.create(self.chat_id, self.reply_to, card)
        except Exception as exc:  # Status transport must never abort the answer turn.
            self._record_error(exc)
            return
        if not message_id:
            self._record_error(RuntimeError("status card create returned no message ID"))
            return
        self.message_id = str(message_id)
        self._last_card = card
        self._last_sent_at = self.clock()

    async def tick(self) -> None:
        """Periodic dynamic elapsed-time tick."""
        if not self._can_update() or self._terminal:
            return
        await self._update(self._card_for(self._current_event), terminal=False)

    async def emit(self, event: str, detail: str = "") -> None:
        """Emit a non-terminal state, subject to duplicate suppression and throttling."""
        if not self._can_update():
            return
        self._current_event = event
        clean_step = sanitize_live_step(event, detail)
        if clean_step:
            self._current_detail = clean_step
        await self._update(self._card_for(event), terminal=False)

    async def complete(self, summary: str = "") -> None:
        """Force the neutral completion state without exposing final-answer content."""
        del summary
        await self._terminal_update("completed")

    async def fail(self, incident_id: str) -> None:
        """Force the neutral failure state without exposing technical incident details."""
        del incident_id
        await self._terminal_update("failed")

    async def _terminal_update(self, event: str) -> None:
        if self._terminal:
            return
        self._terminal = True
        if not self._can_update():
            return
        await self._update(self._card_for(event), terminal=True)

    def _can_update(self) -> bool:
        return self._started and bool(self.message_id)

    async def _update(self, card: dict[str, Any], terminal: bool) -> None:
        if card == self._last_card:
            return
        now = self.clock()
        if not terminal and self._last_sent_at is not None:
            if now - self._last_sent_at < self.min_interval:
                return
        try:
            await self.transport.update(self.message_id, card)
        except Exception as exc:  # Status transport must never abort the answer turn.
            self._record_error(exc)
            return
        self._last_card = card
        self._last_sent_at = now

    def _card_for(self, event: str) -> dict[str, Any]:
        event_str = str(event or "")
        icon, copy = STATUS_COPY.get(event_str, STATUS_COPY["provider_calling"])
        secs = max(0, int(round(self.clock() - self._start_ts))) if self._start_ts else 0

        if event_str == "completed":
            time_suffix = f" (trong {secs}s)" if secs > 0 else ""
            card_text = f"✅ Hoàn thành{time_suffix}"
            template = "green"
        elif event_str == "failed":
            time_suffix = f" ({secs}s)" if secs > 0 else ""
            card_text = f"⚠️ Nova chưa thể hoàn thành yêu cầu lúc này{time_suffix}"
            template = "red"
        else:
            time_suffix = f" ({secs}s)" if secs > 0 else "…"
            card_text = f"{icon} {copy}{time_suffix}"
            if self._current_detail:
                card_text += f"\n\n📌 **Tiến trình:** {self._current_detail}"
            template = "blue"

        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "template": template,
                "title": {"tag": "plain_text", "content": "Nova"},
            },
            "elements": [{"tag": "markdown", "content": card_text}],
        }

    def _record_error(self, error: Exception) -> None:
        self.last_error = str(error)
