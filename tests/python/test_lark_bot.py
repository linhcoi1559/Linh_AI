from _paths import ROOT, SERVER  # noqa: E402,F401

import json
import re
from types import SimpleNamespace

import lark_bot


cfg = lark_bot.LarkBotConfig.from_env({})
assert cfg.configured is False
assert cfg.public_status() == {
    "enabled": False,
    "configured": False,
    "app_id_set": False,
    "app_secret_set": False,
    "domain": "https://open.larksuite.com",
}
assert cfg.domain == "https://open.larksuite.com"

feishu_cfg = lark_bot.LarkBotConfig.from_env({"LARK_DOMAIN": "https://open.feishu.cn/"})
assert feishu_cfg.domain == "https://open.feishu.cn"

cfg = lark_bot.LarkBotConfig.from_env({
    "LARK_BOT_ENABLED": "1",
    "LARK_APP_ID": "cli_test",
    "LARK_APP_SECRET": "secret-test",
})
assert cfg.configured is True
status = cfg.public_status()
assert status["enabled"] is True
assert status["app_id_set"] is True
assert status["app_secret_set"] is True
assert "cli_test" not in repr(status)
assert "secret-test" not in repr(status)


def mention(*, key="@_user_1", open_id="ou_bot", name="Javis"):
    return SimpleNamespace(
        key=key,
        id=SimpleNamespace(open_id=open_id, user_id="", union_id=""),
        name=name,
    )


def event(
    *,
    message_id="om_1",
    chat_id="oc_chat",
    chat_type="p2p",
    text="xin chào",
    sender_type="user",
    mentions=None,
    message_type="text",
    content=None,
):
    return SimpleNamespace(
        event=SimpleNamespace(
            sender=SimpleNamespace(
                sender_id=SimpleNamespace(open_id="ou_user"),
                sender_type=sender_type,
            ),
            message=SimpleNamespace(
                message_id=message_id,
                chat_id=chat_id,
                chat_type=chat_type,
                message_type=message_type,
                content=json.dumps(content if content is not None else {"text": text}, ensure_ascii=False),
                mentions=list(mentions or []),
            ),
        )
    )


msg = lark_bot.parse_message_event(event())
assert msg.message_id == "om_1"
assert msg.chat_id == "oc_chat"
assert msg.sender_open_id == "ou_user"
assert msg.chat_type == "p2p"
assert msg.text == "xin chào"

group_msg = lark_bot.parse_message_event(
    event(chat_type="group", text="@_user_1 lập brief", mentions=[mention()]),
    bot_open_id="ou_bot",
)
assert group_msg is not None
assert group_msg.chat_type == "group"
assert group_msg.text == "lập brief"
group_with_colleague = lark_bot.parse_message_event(
    event(
        chat_type="group",
        text="@_user_1 hỏi @_user_2 về báo cáo",
        mentions=[mention(), mention(key="@_user_2", open_id="ou_nam", name="Nam")],
    ),
    bot_open_id="ou_bot",
)
assert group_with_colleague is not None
assert group_with_colleague.text == "hỏi @Nam về báo cáo"
group_with_similar_keys = lark_bot.parse_message_event(
    event(
        chat_type="group",
        text="@_user_1 hỏi @_user_10",
        mentions=[mention(), mention(key="@_user_10", open_id="ou_lan", name="Lan")],
    ),
    bot_open_id="ou_bot",
)
assert group_with_similar_keys is not None
assert group_with_similar_keys.text == "hỏi @Lan"
assert lark_bot.parse_message_event(
    event(chat_type="group", text="không gọi bot"),
    bot_open_id="ou_bot",
) is None
assert lark_bot.parse_message_event(
    event(chat_type="group", text="@_user_1 hỏi người khác", mentions=[mention(open_id="ou_other", name="Khác")]),
    bot_open_id="ou_bot",
) is None
assert lark_bot.parse_message_event(event(sender_type="app"), bot_open_id="ou_bot") is None

post_msg = lark_bot.parse_message_event(
    event(
        chat_type="group",
        message_type="post",
        content={
            "title": "",
            "content": [[
                {"tag": "at", "user_id": "ou_bot", "user_name": "Javis Agency"},
                {"tag": "text", "text": " hãy giới thiệu ngắn gọn về bạn"},
            ]],
        },
    ),
    bot_open_id="ou_bot",
)
assert post_msg is not None
assert post_msg.text == "hãy giới thiệu ngắn gọn về bạn"
localized_post = lark_bot.parse_message_event(
    event(
        chat_type="group",
        message_type="post",
        content={
            "vi_vn": {
                "title": "",
                "content": [[
                    {"tag": "at", "user_id": "ou_bot", "user_name": "Javis Agency"},
                    {"tag": "text", "text": " lập brief media"},
                ]],
            }
        },
    ),
    bot_open_id="ou_bot",
)
assert localized_post is not None
assert localized_post.text == "lập brief media"
assert lark_bot.parse_message_event(
    event(
        chat_type="group",
        message_type="post",
        content={"title": "", "content": [[{"tag": "text", "text": "không gọi bot"}]]},
    ),
    bot_open_id="ou_bot",
) is None

seen = lark_bot.MessageDeduper(max_items=2)
assert seen.seen("om_1") is False
assert seen.seen("om_1") is True
assert seen.seen("om_2") is False
assert seen.seen("om_3") is False
assert len(seen) == 2

print("PASS: Lark bot config, parser, and dedupe")

import asyncio


async def exercise_turn():
    calls = []
    sent = []

    async def answer(text, meta=None, progress=None):
        calls.append((text, meta))
        return {"text": "Chào từ Javis", "files": []}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: "status-message",
        status_update_fn=lambda message_id, card: None,
        bot_open_id="ou_bot",
    )
    initial_status = bot.status()
    assert initial_status["raw_events"] == 0
    assert initial_status["ignored_events"] == 0
    assert initial_status["last_raw_event_at"] == 0.0

    bot.accept_event(SimpleNamespace(event=None))
    ignored_status = bot.status()
    assert ignored_status["raw_events"] == 1
    assert ignored_status["ignored_events"] == 1
    assert ignored_status["received"] == 0
    assert ignored_status["last_raw_event_at"] > 0
    assert ignored_status["last_ignored_reason"] == "missing_sender_or_message"
    assert ignored_status["last_ignored_event"]["event_present"] is False

    bot.accept_event(event())
    await asyncio.sleep(0)
    await asyncio.sleep(0.05)
    assert calls == [("xin chào", {
        "chat_id": "oc_chat",
        "chat_type": "private",
        "user_id": "ou_user",
        "user_name": "",
        "message_id": "om_1",
    })]
    assert sent == [("oc_chat", "om_1", "Chào từ Javis")]

    bot.accept_event(event())
    await asyncio.sleep(0.05)
    assert len(calls) == 1
    # This exercises suppression at LarkBot.accept_event, not only MessageDeduper.
    assert bot.status()["received"] == 1

    bot.accept_event(event(
        message_id="om_group_a",
        chat_id="oc_group_a",
        chat_type="group",
        text="@_user_1 lập kế hoạch ads",
        mentions=[mention()],
    ))
    bot.accept_event(event(
        message_id="om_group_b",
        chat_id="oc_group_b",
        chat_type="group",
        text="@_user_1 tạo brief media",
        mentions=[mention()],
    ))
    await asyncio.sleep(0.05)
    assert calls[1] == ("lập kế hoạch ads", {
        "chat_id": "oc_group_a",
        "chat_type": "group",
        "user_id": "ou_user",
        "user_name": "",
        "message_id": "om_group_a",
    })
    assert calls[2][1]["chat_id"] == "oc_group_b"
    assert calls[2][1]["chat_type"] == "group"
    assert sent[-2:] == [
        ("oc_group_a", "om_group_a", "Chào từ Javis"),
        ("oc_group_b", "om_group_b", "Chào từ Javis"),
    ]
    assert bot.status()["group_chat_ready"] is True
    assert "ou_bot" not in repr(bot.status())
    assert "secret-test" not in repr(bot.status())


asyncio.run(exercise_turn())
print("PASS: Lark bot turn")


async def exercise_status_cards_and_final_reply_are_separate():
    clock = [0.0]
    created = []
    updated = []
    sent = []

    async def answer(_text, meta=None, progress=None):
        await progress("knowledge_searching")
        clock[0] = 1.1
        await progress("composing_answer")
        clock[0] = 2.2
        await progress("⚙ đang chạy tool")
        clock[0] = 3.3
        await progress("Đường tắt")
        return {"text": "Kết quả cuối"}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: created.append((chat_id, reply_to, card)) or "om_status",
        status_update_fn=lambda message_id, card: updated.append((message_id, card)),
        status_clock=lambda: clock[0],
        long_running_notice_seconds=999,
        bot_open_id="ou_bot",
    )

    bot.accept_event(event(message_id="om_status_turn"))
    for _ in range(100):
        if sent:
            break
        await asyncio.sleep(0.05)

    assert len(created) == 1
    assert len(updated) >= 1
    assert any("soạn câu trả lời" in item[1]["elements"][0]["content"] for item in updated)
    assert any("tool" in item[1]["elements"][0]["content"] or "công việc" in item[1]["elements"][0]["content"] or "xử lý" in item[1]["elements"][0]["content"] for item in updated)
    assert any("nghĩ" in item[1]["elements"][0]["content"] or "phân tích" in item[1]["elements"][0]["content"] for item in updated)
    assert sent == [("oc_chat", "om_status_turn", "Kết quả cuối")]
    assert bot.status()["status_cards_created"] == 1
    assert bot.status()["status_cards_updated"] >= 4
    assert bot.status()["last_status_at"] > 0


asyncio.run(exercise_status_cards_and_final_reply_are_separate())
print("PASS: status cards and final reply are separate")


async def exercise_failed_result_sends_one_reply_and_marks_status_failed():
    created = []
    updated = []
    sent = []
    incident_id = "JV-20260930-A1B2"

    async def answer(_text, meta=None, progress=None):
        return {
            "text": "Javis chưa thể trả lời lúc này. Vui lòng thử lại sau.",
            "files": [],
            "status": "failed",
            "incident_id": incident_id,
        }

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: created.append(card) or "om_failed_status",
        status_update_fn=lambda message_id, card: updated.append(card),
        long_running_notice_seconds=999,
        bot_open_id="ou_bot",
    )

    bot.accept_event(event(message_id="om_failed_result_turn"))
    for _ in range(100):
        failed = any("chưa thể hoàn thành" in card["elements"][0]["content"] for card in updated)
        if sent and failed:
            break
        await asyncio.sleep(0.01)

    assert sent == [(
        "oc_chat", "om_failed_result_turn",
        "Javis chưa thể trả lời lúc này. Vui lòng thử lại sau.",
    )]
    assert len(created) == 1
    assert any("chưa thể hoàn thành" in card["elements"][0]["content"] for card in updated)
    assert not any("Hoàn thành" in card["elements"][0]["content"] for card in updated)
    assert incident_id not in repr(created) and incident_id not in repr(updated)


asyncio.run(exercise_failed_result_sends_one_reply_and_marks_status_failed())
print("PASS: failed result sends one reply and marks status failed")


async def exercise_status_min_interval_controls_intermediate_updates():
    clock = [0.0]
    updated = []

    async def answer(_text, meta=None, progress=None):
        clock[0] = 1.1
        await progress("composing_answer")
        clock[0] = 5.1
        await progress("tool_running")
        return {"text": "Đã xong"}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda *_args: None,
        status_create_fn=lambda chat_id, reply_to, card: "om_interval",
        status_update_fn=lambda message_id, card: updated.append(card),
        status_clock=lambda: clock[0],
        status_min_interval_seconds=5.0,
        long_running_notice_seconds=999,
        bot_open_id="ou_bot",
    )

    await bot._handle_message(lark_bot.LarkInboundMessage(
        message_id="om_interval_turn",
        chat_id="oc_interval",
        chat_type="p2p",
        sender_open_id="ou_user",
        text="xin chào",
    ))
    rendered = [card["elements"][0]["content"] for card in updated]
    assert not any("soạn câu trả lời" in value.lower() for value in rendered)
    assert any("thực hiện công việc" in value.lower() or "xử lý tác vụ" in value.lower() for value in rendered)
    assert any("hoàn thành" in value.lower() for value in rendered)


asyncio.run(exercise_status_min_interval_controls_intermediate_updates())
print("PASS: configured status interval throttles intermediate updates")

async def exercise_status_cards_can_be_disabled_without_losing_final_answer():
    sent = []

    async def answer(_text, meta=None, progress=None):
        await progress("knowledge_searching")
        return {"text": "Câu trả lời khi tắt thẻ"}

    def forbidden(*_args):
        raise AssertionError("status transport must not run when cards are disabled")

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=forbidden,
        status_update_fn=forbidden,
        status_cards_enabled=False,
        bot_open_id="ou_bot",
    )

    await bot._handle_message(lark_bot.LarkInboundMessage(
        message_id="om_status_disabled",
        chat_id="oc_status_disabled",
        chat_type="p2p",
        sender_open_id="ou_user",
        text="xin chào",
    ))
    assert sent == [("oc_status_disabled", "om_status_disabled", "Câu trả lời khi tắt thẻ")]
    assert bot.status()["status_cards_created"] == 0
    assert bot.status()["status_cards_updated"] == 0


asyncio.run(exercise_status_cards_can_be_disabled_without_losing_final_answer())
print("PASS: disabled status cards keep the final answer")

async def exercise_status_create_failure_is_fail_open():
    sent = []

    def fail_create(_chat_id, _reply_to, _card):
        raise RuntimeError("status create unavailable")

    async def answer(_text, meta=None, progress=None):
        return {"text": "Vẫn trả lời khi tạo thẻ lỗi"}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=fail_create,
        status_update_fn=lambda message_id, card: None,
        bot_open_id="ou_bot",
    )

    bot.accept_event(event(message_id="om_status_create_fail_turn"))
    for _ in range(100):
        if len(sent) >= 2:
            break
        await asyncio.sleep(0.01)

    assert len(sent) == 2
    assert "nhận yêu cầu" in sent[0][2] or "nghĩ" in sent[0][2]
    assert sent[1] == ("oc_chat", "om_status_create_fail_turn", "Vẫn trả lời khi tạo thẻ lỗi")
    assert bot.status()["status_cards_created"] == 0
    assert bot.status()["status_card_errors"] == 1


asyncio.run(exercise_status_create_failure_is_fail_open())
print("PASS: status create failure is fail-open")


async def exercise_status_update_failure_is_fail_open():
    clock = [0.0]
    sent = []

    async def answer(_text, meta=None, progress=None):
        await progress("knowledge_searching")
        clock[0] = 1.1
        await progress("composing_answer")
        return {"text": "Vẫn trả lời được"}

    def fail_update(_message_id, _card):
        raise RuntimeError("status update unavailable")

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: "om_status_fail_open",
        status_update_fn=fail_update,
        status_clock=lambda: clock[0],
        long_running_notice_seconds=999,
        bot_open_id="ou_bot",
    )

    bot.accept_event(event(message_id="om_status_fail_open_turn"))
    for _ in range(100):
        if len(sent) >= 2:
            break
        await asyncio.sleep(0.01)

    assert len(sent) == 2
    assert "soạn câu trả lời" in sent[0][2]
    assert sent[1] == ("oc_chat", "om_status_fail_open_turn", "Vẫn trả lời được")
    assert bot.status()["status_card_errors"] >= 1


asyncio.run(exercise_status_update_failure_is_fail_open())
print("PASS: status update failure is fail-open")


async def exercise_empty_answer_becomes_friendly_terminal_failure():
    sent = []
    updated = []

    async def answer(_text, meta=None, progress=None):
        return {"text": ""}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: "om_empty_status",
        status_update_fn=lambda message_id, card: updated.append(card),
        long_running_notice_seconds=999,
        bot_open_id="ou_bot",
    )

    await bot._handle_message(lark_bot.LarkInboundMessage(
        message_id="om_empty_answer",
        chat_id="oc_empty_answer",
        chat_type="p2p",
        sender_open_id="ou_user",
        text="xin chào",
    ))
    assert len(sent) == 1
    assert "chưa thể trả lời" in sent[0][2].lower()
    assert re.search(r"JV-\d{8}-[0-9A-F]{4}", sent[0][2])
    assert any("chưa thể hoàn thành" in card["elements"][0]["content"] for card in updated)
    assert bot.replied == 1


asyncio.run(exercise_empty_answer_becomes_friendly_terminal_failure())
print("PASS: empty answer becomes a terminal friendly failure")

async def exercise_answer_failure_updates_status_before_reraising():
    updated = []

    async def answer(_text, meta=None, progress=None):
        await progress("knowledge_searching")
        raise RuntimeError("provider exploded")

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: None,
        status_create_fn=lambda chat_id, reply_to, card: "om_status_error",
        status_update_fn=lambda message_id, card: updated.append((message_id, card)),
        bot_open_id="ou_bot",
    )

    try:
        await bot._handle_message(lark_bot.LarkInboundMessage(
            message_id="om_status_error_turn",
            chat_id="oc_chat_error",
            chat_type="p2p",
            sender_open_id="ou_user",
            text="lỗi",
        ))
    except RuntimeError as exc:
        assert str(exc) == "provider exploded"
    else:
        raise AssertionError("provider failure did not propagate")

    assert "chưa thể hoàn thành" in updated[-1][1]["elements"][0]["content"]


asyncio.run(exercise_answer_failure_updates_status_before_reraising())
print("PASS: answer failure updates status before reraising")


async def exercise_long_running_timer_and_cancellation_cleanup():
    clock = [0.0]
    timer_started = asyncio.Event()
    release_timer = asyncio.Event()
    timer_cancelled = []
    updated = []
    sent = []

    async def fake_sleep(_seconds):
        timer_started.set()
        try:
            await release_timer.wait()
        except asyncio.CancelledError:
            timer_cancelled.append(True)
            raise

    async def answer(_text, meta=None, progress=None):
        await timer_started.wait()
        clock[0] = 1.1
        release_timer.set()
        await asyncio.sleep(0.02)
        return {"text": "Đã xong"}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: "om_status_timer",
        status_update_fn=lambda message_id, card: updated.append((message_id, card)),
        status_clock=lambda: clock[0],
        long_running_notice_seconds=3600,
        status_sleep_fn=fake_sleep,
        bot_open_id="ou_bot",
    )

    bot.accept_event(event(message_id="om_status_timer_turn"))
    for _ in range(100):
        if sent:
            break
        await asyncio.sleep(0.01)

    assert any("cần thêm thời gian" in item[1]["elements"][0]["content"] or "đang xử lý" in item[1]["elements"][0]["content"] for item in updated)
    assert sent == [("oc_chat", "om_status_timer_turn", "Đã xong")]
    assert timer_cancelled == []

    cancel_started = asyncio.Event()
    cancel_timer_cancelled = []

    async def cancel_sleep(_seconds):
        cancel_started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancel_timer_cancelled.append(True)
            raise

    async def blocking_answer(_text, meta=None, progress=None):
        await cancel_started.wait()
        await asyncio.Event().wait()

    cancel_bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=blocking_answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: None,
        status_create_fn=lambda chat_id, reply_to, card: "om_status_cancel",
        status_update_fn=lambda message_id, card: None,
        long_running_notice_seconds=3600,
        status_sleep_fn=cancel_sleep,
        bot_open_id="ou_bot",
    )
    turn = asyncio.create_task(cancel_bot._handle_message(lark_bot.LarkInboundMessage(
        message_id="om_status_cancel_turn",
        chat_id="oc_chat_cancel",
        chat_type="p2p",
        sender_open_id="ou_user",
        text="hủy",
    )))
    await asyncio.wait_for(cancel_started.wait(), timeout=1)
    turn.cancel()
    try:
        await turn
    except asyncio.CancelledError:
        pass
    else:
        raise AssertionError("cancelled turn did not propagate cancellation")
    assert cancel_timer_cancelled == [True]


asyncio.run(exercise_long_running_timer_and_cancellation_cleanup())
print("PASS: long-running timer cleanup")


def exercise_default_status_sdk_builders():
    requests = []

    class Response:
        def __init__(self, message_id=""):
            self.data = SimpleNamespace(message_id=message_id)

        def success(self):
            return True

    class MessageAPI:
        def create(self, request):
            requests.append(("create", request))
            return Response("om_sdk_status")

        def patch(self, request):
            requests.append(("patch", request))
            return Response()

    fake_client = SimpleNamespace(im=SimpleNamespace(v1=SimpleNamespace(message=MessageAPI())))
    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=lambda *args: None,
        loop=asyncio.new_event_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: None,
        bot_open_id="ou_bot",
    )
    bot._api_client = fake_client
    card = {"elements": [{"tag": "markdown", "content": "✅ Javis"}]}
    assert bot._status_create_default("oc_chat", "om_reply", card) == "om_sdk_status"
    bot._status_update_default("om_sdk_status", card)
    assert [kind for kind, _request in requests] == ["create", "patch"]
    create_request = requests[0][1]
    patch_request = requests[1][1]
    assert create_request.receive_id_type == "chat_id"
    assert create_request.request_body.receive_id == "oc_chat"
    assert create_request.request_body.msg_type == "interactive"
    assert json.loads(create_request.request_body.content) == card
    assert patch_request.message_id == "om_sdk_status"
    assert json.loads(patch_request.request_body.content) == card
    bot.loop.close()


exercise_default_status_sdk_builders()


def exercise_default_send_falls_back_when_reply_sdk_raises_json_error():
    calls = []

    class Response:
        code = 0

        def success(self):
            return True

    class MessageAPI:
        def reply(self, request):
            calls.append(("reply", request))
            raise json.JSONDecodeError("empty response", "", 0)

        def create(self, request):
            calls.append(("create", request))
            return Response()

    fake_client = SimpleNamespace(im=SimpleNamespace(v1=SimpleNamespace(message=MessageAPI())))
    loop = asyncio.new_event_loop()
    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=lambda *args: None,
        loop=loop,
        sdk_factory=lambda config, handler: object(),
        bot_open_id="ou_bot",
    )
    bot._api_client = fake_client
    bot._send_default("oc_chat", "om_reply", "Câu trả lời vẫn phải được gửi")
    assert [kind for kind, _request in calls] == ["reply", "create"]
    assert calls[1][1].request_body.receive_id == "oc_chat"
    loop.close()


exercise_default_send_falls_back_when_reply_sdk_raises_json_error()
print("PASS: Lark send falls back after reply SDK JSON error")
print("PASS: default status SDK builders")

async def exercise_same_chat_is_serialized():
    active = 0
    max_active = 0
    first_started = asyncio.Event()
    release_first = asyncio.Event()
    sent = []

    async def answer(text, meta=None, progress=None):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        try:
            if text == "tin một":
                first_started.set()
                await release_first.wait()
            return {"text": "trả lời " + text}
        finally:
            active -= 1

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: "status-message",
        status_update_fn=lambda message_id, card: None,
        bot_open_id="ou_bot",
    )
    bot.accept_event(event(message_id="om_serial_1", chat_id="oc_same", text="tin một"))
    await asyncio.wait_for(first_started.wait(), timeout=1)
    bot.accept_event(event(message_id="om_serial_2", chat_id="oc_same", text="tin hai"))
    await asyncio.sleep(0.05)
    assert max_active == 1
    assert sent == []
    release_first.set()
    for _ in range(100):
        if len(sent) == 2:
            break
        await asyncio.sleep(0.05)
    assert max_active == 1
    assert sent == [
        ("oc_same", "om_serial_1", "trả lời tin một"),
        ("oc_same", "om_serial_2", "trả lời tin hai"),
    ]


asyncio.run(exercise_same_chat_is_serialized())
print("PASS: messages in the same Lark chat are serialized")

import threading
import time


async def exercise_status_update_worker_drains_before_terminal_update():
    clock = [0.0]
    long_update_started = threading.Event()
    release_long_update = threading.Event()
    terminal_update_started = threading.Event()
    answer_finished = asyncio.Event()
    update_order = []

    async def fake_sleep(_seconds):
        clock[0] = 1.1
        await asyncio.sleep(0)

    def status_update(_message_id, card):
        content = card["elements"][0]["content"]
        if "cần thêm thời gian" in content or "đang xử lý" in content:
            update_order.append("long_started")
            long_update_started.set()
            if not release_long_update.wait(timeout=2):
                raise AssertionError("long-running status update was not released")
            update_order.append("long_drained")
        else:
            update_order.append("terminal_started")
            terminal_update_started.set()

    async def answer(_text, meta=None, progress=None):
        await asyncio.to_thread(long_update_started.wait, 1)
        answer_finished.set()
        return {"text": "Kết quả cuối"}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: None,
        status_create_fn=lambda chat_id, reply_to, card: "om_status_ordering",
        status_update_fn=status_update,
        status_clock=lambda: clock[0],
        long_running_notice_seconds=3600,
        status_sleep_fn=fake_sleep,
        bot_open_id="ou_bot",
    )

    turn = asyncio.create_task(bot._handle_message(lark_bot.LarkInboundMessage(
        message_id="om_status_ordering_turn",
        chat_id="oc_chat_ordering",
        chat_type="p2p",
        sender_open_id="ou_user",
        text="kiểm tra thứ tự",
    )))
    try:
        await asyncio.wait_for(answer_finished.wait(), timeout=1)
        assert not await asyncio.to_thread(terminal_update_started.wait, 0.1)
    finally:
        release_long_update.set()
        await asyncio.wait_for(turn, timeout=2)

    assert update_order == ["long_started", "long_drained", "terminal_started"]


asyncio.run(exercise_status_update_worker_drains_before_terminal_update())
print("PASS: status update worker drains before terminal update")


def exercise_non_stoppable_sdk():
    ready = threading.Event()
    release = threading.Event()

    class BlockingClient:
        def start(self):
            ready.set()
            release.wait(timeout=5)

    async def answer(_text, meta=None, progress=None):
        return {"text": ""}

    loop = asyncio.new_event_loop()
    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=loop,
        sdk_factory=lambda config, handler: BlockingClient(),
        send_fn=lambda chat_id, message_id, text: None,
        status_create_fn=lambda chat_id, reply_to, card: "status-message",
        status_update_fn=lambda message_id, card: None,
        identity_resolver=lambda config: "",
    )
    assert bot.start() is True
    assert ready.wait(timeout=1)
    started = time.monotonic()
    bot.stop()
    elapsed = time.monotonic() - started
    assert elapsed < 0.5
    assert bot.is_alive is True
    assert bot.status()["state"] == "stopping"
    assert bot.status()["restart_required"] is True
    assert "secret-test" not in repr(bot.status())
    release.set()
    bot._thread.join(timeout=1)
    loop.close()


exercise_non_stoppable_sdk()
print("PASS: non-stoppable SDK guard")


def exercise_bot_identity_resolution():
    ready = threading.Event()
    release = threading.Event()

    class BlockingClient:
        def start(self):
            ready.set()
            release.wait(timeout=5)

    async def answer(_text, meta=None, progress=None):
        return {"text": ""}

    loop = asyncio.new_event_loop()
    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=loop,
        sdk_factory=lambda config, handler: BlockingClient(),
        send_fn=lambda chat_id, message_id, text: None,
        status_create_fn=lambda chat_id, reply_to, card: "status-message",
        status_update_fn=lambda message_id, card: None,
        identity_resolver=lambda config: "ou_bot",
    )
    assert bot.start() is True
    assert ready.wait(timeout=1)
    assert bot.status()["group_chat_ready"] is True
    assert "ou_bot" not in repr(bot.status())
    release.set()
    bot._thread.join(timeout=1)
    loop.close()


exercise_bot_identity_resolution()
print("PASS: bot identity resolution enables group chat")


def exercise_identity_failure_keeps_private_chat_running():
    ready = threading.Event()
    release = threading.Event()

    class BlockingClient:
        def start(self):
            ready.set()
            release.wait(timeout=5)

    async def answer(_text, meta=None, progress=None):
        return {"text": ""}

    def fail_identity(_config):
        raise RuntimeError("identity unavailable secret-test")

    loop = asyncio.new_event_loop()
    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=loop,
        sdk_factory=lambda config, handler: BlockingClient(),
        send_fn=lambda chat_id, message_id, text: None,
        status_create_fn=lambda chat_id, reply_to, card: "status-message",
        status_update_fn=lambda message_id, card: None,
        identity_resolver=fail_identity,
    )
    assert bot.start() is True
    assert ready.wait(timeout=1)
    status = bot.status()
    assert status["state"] == "running"
    assert status["group_chat_ready"] is False
    assert "identity unavailable" in status["group_chat_error"]
    assert "secret-test" not in repr(status)
    release.set()
    bot._thread.join(timeout=1)
    loop.close()


exercise_identity_failure_keeps_private_chat_running()
print("PASS: identity failure does not disable private chat")

import inspect

_sdk_src = inspect.getsource(lark_bot.LarkBot._build_default_sdk)
_api_src = inspect.getsource(lark_bot.LarkBot._get_api_client)
assert "LogLevel.CRITICAL" in _sdk_src
assert "LogLevel.CRITICAL" in _api_src
assert "domain=config.domain" in _sdk_src
assert ".domain(self.config.domain)" in _api_src
assert "LogLevel.INFO" not in _sdk_src
print("PASS: SDK logging does not expose connection URLs")

import tempfile


async def exercise_file_delivery():
    sent_text = []
    sent_files = []

    with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as tf:
        tf.write(b"pptx-dummy")
        temp_pptx = tf.name

    try:
        async def answer(text, meta=None, progress=None):
            return {"text": "Dạ slide đây", "files": [temp_pptx]}

        bot = lark_bot.LarkBot(
            lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
            answer_fn=answer,
            loop=asyncio.get_running_loop(),
            sdk_factory=lambda config, handler: object(),
            send_fn=lambda chat_id, message_id, text: sent_text.append((chat_id, message_id, text)),
            send_file_fn=lambda chat_id, file_path, message_id, receive_id_type: (
                sent_files.append((chat_id, file_path, message_id, receive_id_type)) or (True, "")
            ),
            status_create_fn=lambda chat_id, reply_to, card: "status-message",
            status_update_fn=lambda message_id, card: None,
            bot_open_id="ou_bot",
        )

        bot.accept_event(event(message_id="om_slide_1", chat_id="oc_slide_chat", text="làm slide"))
        await asyncio.sleep(0.05)

        assert len(sent_text) == 2
        assert "nhận yêu cầu" in sent_text[0][2].lower()
        assert sent_text[1] == ("oc_slide_chat", "om_slide_1", "Dạ slide đây")
        assert len(sent_files) == 1
        assert sent_files[0][0] == "oc_slide_chat"
        assert sent_files[0][1] == temp_pptx
        assert sent_files[0][2] == "om_slide_1"
    finally:
        try:
            os.remove(temp_pptx)
        except Exception:
            pass


asyncio.run(exercise_file_delivery())
print("PASS: LarkBot attaches files after final text answer")


def test_markdown_headings_converted_to_bold_in_card():
    card = lark_bot.build_lark_interactive_card(
        "Dạ em đã xử lý xong!\n\n"
        "### Phần 1 - Xác nhận thấu hiểu feedback\n"
        "• Nguyên nhân: cỡ chữ 36pt bị đè\n\n"
        "### Phần 2 - Kế hoạch & Giải pháp xử lý\n"
        "• Đã thu nhỏ còn 24pt"
    )
    content = str(card)
    assert "###" not in content
    assert "**Phần 1 - Xác nhận thấu hiểu feedback**" in content
    assert "**Phần 2 - Kế hoạch & Giải pháp xử lý**" in content


test_markdown_headings_converted_to_bold_in_card()
print("PASS: LarkBot converts raw markdown headers to bold text")


async def exercise_schedule_query_immediate_ack():
    sent_text = []

    async def answer(text, meta=None, progress=None):
        return {"text": "Dạ hiện tại có 2 lịch nhắc hẹn tự động: 8h sáng và 17h chiều.", "files": []}

    bot = lark_bot.LarkBot(
        lark_bot.LarkBotConfig(True, "cli_test", "secret-test"),
        answer_fn=answer,
        loop=asyncio.get_running_loop(),
        sdk_factory=lambda config, handler: object(),
        send_fn=lambda chat_id, message_id, text: sent_text.append((chat_id, message_id, text)),
        status_create_fn=lambda chat_id, reply_to, card: "status-message",
        status_update_fn=lambda message_id, card: None,
        bot_open_id="ou_bot",
    )

    bot.accept_event(event(message_id="om_sched_1", chat_id="oc_sched_chat", text="có lịch tự động nhắc hẹn hằng ngày nào không"))
    await asyncio.sleep(0.05)

    assert len(sent_text) == 2
    assert "kiểm tra hệ thống lịch trình" in sent_text[0][2].lower()
    assert "8h sáng" in sent_text[1][2].lower()


asyncio.run(exercise_schedule_query_immediate_ack())
print("PASS: LarkBot sends immediate conversational ack for schedule query")


