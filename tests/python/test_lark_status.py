from _paths import ROOT, SERVER  # noqa: E402,F401
import asyncio

from lark_status import StatusReporter


class FakeTransport:
    def __init__(self):
        self.created = []
        self.updated = []

    async def create(self, chat_id, reply_to, card):
        self.created.append((chat_id, reply_to, card))
        return "status-message"

    async def update(self, message_id, card):
        self.updated.append((message_id, card))


class CreateFailingTransport(FakeTransport):
    async def create(self, chat_id, reply_to, card):
        raise RuntimeError("status create unavailable")


class UpdateFailingTransport(FakeTransport):
    async def update(self, message_id, card):
        raise RuntimeError("status update unavailable")


async def lifecycle_is_throttled_and_terminal_updates_are_forced():
    # Break caught: sending an update for every progress event, or throttling away completion.
    now = [100.0]
    tx = FakeTransport()
    reporter = StatusReporter(tx, "oc", "om", min_interval=1.0, clock=lambda: now[0])

    await reporter.start()
    await reporter.start()
    assert len(tx.created) == 1
    assert tx.created[0][0:2] == ("oc", "om")
    assert tx.created[0][2]["header"]["title"]["tag"] == "plain_text"
    assert tx.created[0][2]["elements"][0]["tag"] == "markdown"

    await reporter.emit("route_selecting")
    await reporter.emit("knowledge_searching")
    assert tx.updated == []

    now[0] += 1.1
    await reporter.emit("knowledge_searching")
    assert "kiến thức nội bộ" in str(tx.updated[-1][1]).lower() or "dữ liệu" in str(tx.updated[-1][1]).lower()
    updated_count = len(tx.updated)

    await reporter.complete()
    assert "hoàn thành" in str(tx.updated[-1][1]).lower()
    assert len(tx.updated) == updated_count + 1


async def transport_errors_do_not_raise_or_retry_a_failed_create():
    # Break caught: a card transport failure aborting the AI turn or allowing updates after create fails.
    tx = CreateFailingTransport()
    reporter = StatusReporter(tx, "oc", "om")
    await reporter.start()
    await reporter.start()
    await reporter.emit("provider_calling")
    await reporter.complete()
    assert tx.created == []
    assert tx.updated == []
    assert "status create unavailable" in reporter.last_error

    now = [10.0]
    update_tx = UpdateFailingTransport()
    update_reporter = StatusReporter(update_tx, "oc", "om", clock=lambda: now[0])
    await update_reporter.start()
    now[0] += 1.0
    await update_reporter.emit("tool_running")
    await update_reporter.complete()
    assert "status update unavailable" in update_reporter.last_error


async def provider_details_and_secrets_are_never_rendered_in_the_card():
    # Break caught: displaying provider callback detail such as an engine name or credential.
    now = [50.0]
    tx = FakeTransport()
    reporter = StatusReporter(tx, "oc", "om", clock=lambda: now[0])
    await reporter.start()
    now[0] += 1.0
    secret = "sk-sensitive-status-secret"
    await reporter.emit("provider_calling", f"gemini {secret}")
    card = tx.updated[-1][1]
    assert "Đang phân tích yêu cầu" in str(card) or "Mybis đang nghĩ" in str(card)
    assert "gemini" not in str(card).lower()
    assert secret not in str(card)

    await reporter.fail(secret)
    assert "chưa thể hoàn thành" in str(tx.updated[-1][1]).lower()
    assert secret not in str(tx.updated[-1][1])


async def friendly_step_details_are_rendered_cleanly():
    now = [100.0]
    tx = FakeTransport()
    reporter = StatusReporter(tx, "oc", "om", clock=lambda: now[0])
    await reporter.start()
    now[0] += 1.0

    # Live step with tool action
    await reporter.emit("tool_running", "⚙ Đang tạo slide PowerPoint...")
    card = tx.updated[-1][1]
    assert "tiến trình" in str(card).lower()
    assert "slide powerpoint" in str(card).lower()

    # Step update with composing
    now[0] += 1.0
    await reporter.emit("composing_answer", "✍ Đang soạn câu trả lời…")
    card2 = tx.updated[-1][1]
    assert "đang soạn câu trả lời" in str(card2).lower()

    # Schedule action
    now[0] += 1.0
    await reporter.emit("tool_running", "⚙ Đang dùng công cụ: javis_schedule")
    card3 = tx.updated[-1][1]
    assert "lịch hẹn" in str(card3).lower()

    # Task action
    now[0] += 1.0
    await reporter.emit("tool_running", "⚙ Đang dùng công cụ: javis_tasks")
    card4 = tx.updated[-1][1]
    assert "công việc" in str(card4).lower()

    # Unknown tool hiding raw name
    now[0] += 1.0
    await reporter.emit("tool_running", "⚙ Đang dùng công cụ: unknown_tool_xyz")
    card5 = tx.updated[-1][1]
    assert "unknown_tool_xyz" not in str(card5)
    assert "xử lý tác vụ" in str(card5).lower()


asyncio.run(lifecycle_is_throttled_and_terminal_updates_are_forced())
asyncio.run(transport_errors_do_not_raise_or_retry_a_failed_create())
asyncio.run(provider_details_and_secrets_are_never_rendered_in_the_card())
asyncio.run(friendly_step_details_are_rendered_cleanly())

print("PASS: Lark SDK-independent status lifecycle")

