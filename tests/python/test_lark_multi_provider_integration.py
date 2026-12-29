"""Task 5: Lark route decisions must use provider fallback without changing Agent behavior."""
from _paths import ROOT, SERVER  # noqa: E402,F401

import asyncio
import copy
import os
import re
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("JAVIS_STATE_DIR", tempfile.mkdtemp(prefix="javis-lark-multi-provider-"))

import main  # noqa: E402
import lark_provider_policy  # noqa: E402


class FakeStore:
    def __init__(self):
        self.sessions = {}
        self.messages = []
        self.titles = []

    def create_session(self, *, brain=None, engine=None, model=None, channel="web", **_kwargs):
        sid = f"sid-{len(self.sessions) + 1}"
        self.sessions[sid] = {
            "id": sid,
            "brain": brain,
            "engine": engine,
            "model": model,
            "channel": channel,
            "updated_at": time.time(),
            "msg_count": 0,
        }
        return sid

    def get_or_create(self, session_id, *, brain, engine, model):
        row = self.sessions[session_id]
        row.update({"brain": brain, "engine": engine, "model": model, "updated_at": time.time()})
        return session_id

    def get_session(self, sid):
        return self.sessions.get(sid)

    def get_messages(self, sid):
        return [
            {"role": role, "content": content}
            for msg_sid, role, content in self.messages
            if msg_sid == sid
        ]

    def append_message(self, sid, role, content, tool_calls=None):
        del tool_calls
        self.messages.append((sid, role, content))
        row = self.sessions[sid]
        row["msg_count"] += 1
        row["updated_at"] = time.time()
        return len(self.messages)

    def auto_title(self, sid, first_user_message):
        self.titles.append((sid, first_user_message))

    def archive_stale(self, channel, before_ts):
        del channel, before_ts
        return 0


class FakeAdaptiveContext:
    def prepare(self, *_args, **_kwargs):
        return SimpleNamespace(action="reject")


async def run():
    brain = tempfile.mkdtemp(prefix="javis-lark-brain-")
    store = FakeStore()
    attempts = []
    attempt_inputs = []
    agent_calls = []
    usage = []
    progress_events = []
    trace_routes = []
    runtime_events = []
    conversation_logs = []
    learned_turns = []
    provider_messages = []

    settings = {
        "locale": {},
        "model": {
            "engine": "anthropic-cli",
            "claude_model": "opus",
            "gemini_api_key": "gem-key",
            "groq_api_key": "groq-key",
        },
        "lark_ai": {
            "enabled": True,
            "members": {"u-1": {"role": "employee", "department": "Ads"}},
            "routes": {
                "fast_chat": {"providers": [
                    {"provider": "gemini", "model": "flash", "enabled": True,
                     "timeout_seconds": 5, "max_retries": 0},
                    {"provider": "groq", "model": "llama", "enabled": True,
                     "timeout_seconds": 5, "max_retries": 0},
                ]},
                "creative_analysis": {"providers": [
                    {"provider": "groq", "model": "creative", "enabled": True,
                     "timeout_seconds": 5, "max_retries": 0},
                ]},
                "internal_knowledge": {"providers": [
                    {"provider": "groq", "model": "knowledge", "enabled": True,
                     "timeout_seconds": 5, "max_retries": 0},
                ]},
                "agent_task": {"providers": []},
            },
        },
    }

    class FakeCLI:
        def __init__(self, **_kwargs):
            self.system_prompt = ""
            self.model = None
            self.session_id = "existing-agent-thread"
            self.cwd = brain

        def reset_session(self):
            self.session_id = None

        async def query(self, prompt):
            agent_calls.append(prompt)
            yield {
                "type": "final",
                "content": "Agent đã xử lý",
                "tokens_in": 9,
                "tokens_out": 3,
                "cost_usd": 0,
            }

    async def fake_stream(provider, key, model, messages, reasoning="off"):
        del key, reasoning
        attempts.append((provider, model))
        attempt_inputs.append(messages[-1]["content"])
        provider_messages.append(copy.deepcopy(messages))
        if messages[-1]["content"] == "Một câu khác":
            yield {"type": "error", "content": (
                "429 rate limit reached" if provider == "gemini" else "503 overloaded"
            )}
            return
        if provider == "gemini":
            messages[-1]["content"] = "mutated by failed attempt"
            yield {"type": "error", "content": "429 rate limit reached"}
            return
        yield {"type": "meta", "model": "groq/actual-llama"}
        yield {"type": "usage", "input": 13, "output": 5}
        yield {"type": "text", "content": "Câu trả lời nhanh"}

    async def no_schedule(_text, _brain):
        return None

    async def no_warning(*_args, **_kwargs):
        return ""

    async def no_learn(*args, **kwargs):
        learned_turns.append((args, kwargs))
        return None

    main.cfgmod.read_settings = lambda: settings
    main.get_store = lambda: store
    main._tg_brain = lambda _chat_id: brain
    main._brain_root = lambda _brain: brain
    main._chat_provider_kenh = lambda _mcfg, _channel: ("anthropic-cli", "cli", "", "opus")
    main._reasoning_level = lambda _mcfg: "off"
    main.build_system_prompt = lambda *_args, **_kwargs: "SYSTEM"
    main.channel_context.build_channel_block = lambda *_args, **_kwargs: ""
    main.channel_context.collect_turn_files = lambda *_args, **_kwargs: []
    main._get_adaptive_context = lambda: FakeAdaptiveContext()
    main._FAST_PATH = None
    main._schedule_cancel_action = no_schedule
    main._schedule_registry_discovery_shadow = lambda *_args, **_kwargs: None
    main._apply_mcp = lambda *_args, **_kwargs: None
    main.claude_engine = lambda **kwargs: FakeCLI(**kwargs)
    main._api_stream = fake_stream
    main.usage_store.record = lambda *args, **kwargs: usage.append((args, kwargs))
    main.log_conversation = lambda *args, **kwargs: conversation_logs.append((args, kwargs))
    main.learn_feature.enqueue = no_learn
    main._canh_bao_hua_suong = no_warning
    main._link_file_khong_thay = lambda *_args, **_kwargs: []
    main._record_quality_shadow = lambda *_args, **_kwargs: None

    real_context_runtime = main._CONTEXT_RUNTIME

    class CapturingContextRuntime:
        def __getattr__(self, name):
            return getattr(real_context_runtime, name)

        def set_route(self, trace, provider, model):
            trace_routes.append((provider, model))
            return real_context_runtime.set_route(trace, provider, model)

        def record_runtime_event(self, trace, event_type, data=None):
            runtime_events.append((event_type, copy.deepcopy(data or {})))
            return real_context_runtime.record_runtime_event(trace, event_type, data)

    main._CONTEXT_RUNTIME = CapturingContextRuntime()
    lark_provider_policy.availability = lambda _spec, _settings: (True, "")
    main._TG_SESS.clear()
    main._TG_SID_MAP.clear()

    async def progress(value):
        progress_events.append(value)

    private_meta = {"chat_id": "chat-1", "chat_type": "private", "user_id": "u-1"}
    fast = await main._lark_answer("Xin chào", private_meta, progress)
    assert fast["text"] == "Câu trả lời nhanh"
    assert attempts == [("gemini", "flash"), ("groq", "llama")]
    assert attempt_inputs == ["Xin chào", "Xin chào"]
    assert agent_calls == []
    assert progress_events[0] == "Đang trả lời"
    assert "fallback_switching" in progress_events

    fast_system_prompts = [messages[0]["content"] for messages in provider_messages[:2]]
    assert all("Bạn là Javis" in prompt for prompt in fast_system_prompts)
    assert all("SYSTEM" not in prompt for prompt in fast_system_prompts)
    assert all(len(prompt) < 1500 for prompt in fast_system_prompts)

    async def local_skills(_brain):
        return "🧩 Skill có sẵn: research, summarize"

    main._tg_skills_text = local_skills
    attempts_before_skills = list(attempts)
    skill_answer = await main._lark_answer(
        "Bạn có skill nào được cài đặt rồi?", private_meta, progress)
    assert skill_answer["text"] == "🧩 Skill có sẵn: research, summarize"
    assert attempts == attempts_before_skills
    assert agent_calls == []

    fast_messages = list(store.messages)
    assert [(role, content) for _sid, role, content in fast_messages] == [
        ("user", "Xin chào"),
        ("assistant", "Câu trả lời nhanh"),
    ]
    assert len({sid for sid, _role, _content in fast_messages}) == 1

    route_usage = [args for args, _kwargs in usage if args and args[0] == "groq"]
    assert route_usage == [("groq", "groq/actual-llama", 13, 5)]
    assert ("groq", "groq/actual-llama") in trace_routes

    lark_session = main._tg_session("lark:private:chat-1")
    memory_roles = [message["role"] for message in lark_session["or"]]
    assert memory_roles.count("user") == 1
    assert memory_roles.count("assistant") == 1
    assert lark_session["or"][-1] == {"role": "assistant", "content": "Câu trả lời nhanh"}

    store.append_message(lark_session["sid"], "assistant", "OLD-RESTRICTED-HISTORY")

    brain_path = Path(brain)
    (brain_path / "wiki").mkdir(parents=True, exist_ok=True)
    (brain_path / "wiki" / "shared.md").write_text(
        "---\naccess: internal\n---\n# Báo cáo nội bộ\nSố được phép là ALLOWED-42.\n",
        encoding="utf-8",
    )
    (brain_path / "wiki" / "restricted.md").write_text(
        "---\naccess: department\naccess_departments: [Media]\n---\n"
        "# Báo cáo nội bộ Media\nMật mã tuyệt đối không được lộ: RESTRICTED-99.\n",
        encoding="utf-8",
    )
    attempts_before_knowledge = list(attempts)
    agent_before_knowledge = list(agent_calls)
    knowledge = await main._lark_answer("Báo cáo nội bộ có số nào?", private_meta, progress)
    assert knowledge["text"] == "Câu trả lời nhanh"
    assert attempts == attempts_before_knowledge + [("groq", "knowledge")]
    assert agent_calls == agent_before_knowledge
    knowledge_payload = repr(provider_messages[-1])
    assert "ALLOWED-42" in knowledge_payload
    assert "[[wiki/shared.md]]" in knowledge_payload
    assert "RESTRICTED-99" not in knowledge_payload
    assert "OLD-RESTRICTED-HISTORY" not in knowledge_payload
    assert "wiki/restricted.md" not in knowledge_payload

    attempts_before_no_hit = list(attempts)
    no_hit = await main._lark_answer("Chính sách về UNAVAILABLE-ZZZ?", private_meta, progress)
    assert "không tìm thấy" in no_hit["text"].lower()
    assert attempts == attempts_before_no_hit
    assert agent_calls == agent_before_knowledge

    agent_text = "Tạo file báo cáo và gửi Drive"
    agent = await main._lark_answer(agent_text, private_meta, progress)
    assert agent["text"] == "Agent đã xử lý"
    assert agent_calls == [agent_text]
    assert attempts == attempts_before_no_hit

    settings["lark_ai"]["routes"]["fast_chat"]["providers"] = []
    empty_target = await main._lark_answer(
        "Xin chào lần nữa", {"chat_id": "chat-empty", "chat_type": "private"}, progress
    )
    assert empty_target["text"] == "Agent đã xử lý"
    assert agent_calls[-1] == "Xin chào lần nữa"

    settings["lark_ai"]["routes"]["fast_chat"]["providers"] = [
        {"provider": "gemini", "model": "flash", "enabled": True,
         "timeout_seconds": 5, "max_retries": 0},
    ]
    # Break caught: the production monthly brake must block configured paid providers
    # without falling through to the legacy paid Agent path.
    settings["lark_ai"]["routes"]["fast_chat"]["providers"] = [
        {"provider": "gemini", "model": "paid-only", "enabled": True,
         "timeout_seconds": 5, "max_retries": 0, "cost_class": "paid"},
    ]
    attempts_before_budget = list(attempts)
    agent_before_budget = list(agent_calls)
    main.usage_saving.dat_phanh(True, "monthly budget")
    try:
        budget_blocked = await main._lark_answer(
            "Xin chào khi hết ngân sách",
            {"chat_id": "chat-budget", "chat_type": "private"},
            progress,
        )
    finally:
        main.usage_saving.dat_phanh(False, "")
    assert budget_blocked["status"] == "failed"
    assert "ngân sách" in budget_blocked["text"].lower()
    assert attempts == attempts_before_budget
    assert agent_calls == agent_before_budget

    secret_model_one = "sk-1234567890ABCDEF"
    secret_model_two = (
        "AIzaSyDabcdefghijklmnopqrstuvwx1234567890 "
        "Authorization: Bearer opaque-sensitive-token api_key=plain-sensitive-value"
    )
    settings["lark_ai"]["routes"]["fast_chat"]["providers"] = [
        {"provider": "gemini", "model": secret_model_one, "enabled": True,
         "timeout_seconds": 5, "max_retries": 0},
        {"provider": "groq", "model": secret_model_two, "enabled": True,
         "timeout_seconds": 5, "max_retries": 0},
    ]
    persistence_before_failure = (len(conversation_logs), len(learned_turns))
    incident = await main._lark_answer(
        "Một câu khác", {"chat_id": "chat-fail", "chat_type": "private"}, progress
    )
    assert isinstance(incident, dict)
    assert incident["status"] == "failed"
    assert incident["files"] == []
    assert re.fullmatch(r"JV-\d{8}-[0-9A-F]{4}", incident["incident_id"])
    assert incident["incident_id"].startswith(f"JV-{time.strftime('%Y%m%d')}-")
    assert "429" not in incident["text"] and "rate limit" not in incident["text"].lower()
    assert "thử lại" in incident["text"].lower()
    assert incident["incident_id"] in incident["text"]
    failure_events = [
        data for event_type, data in runtime_events
        if event_type == "lark.provider_chain_failed"
    ]
    assert len(failure_events) == 1
    failure_event = failure_events[0]
    assert failure_event["incident_id"] == incident["incident_id"]
    assert failure_event["route"] == "fast_chat"
    assert failure_event["provider"] == "groq"
    assert failure_event["attempt_count"] == 2
    assert failure_event["fallback_count"] == 1
    assert len(failure_event["attempted_targets"]) == 2
    assert failure_event["attempted_target_count"] == 2
    assert failure_event["attempted_targets_truncated"] is False
    assert failure_event["attempted_targets"][0].startswith("gemini:")
    assert failure_event["attempted_targets"][1].startswith("groq:")
    sensitive_values = [
        "sk-1234567890ABCDEF",
        "AIzaSyDabcdefghijklmnopqrstuvwx1234567890",
        "opaque-sensitive-token",
        "plain-sensitive-value",
    ]
    assert all(value not in repr(failure_event) for value in sensitive_values)
    assert failure_event["error_classes"] == ["transient"]
    assert "429" not in repr(failure_event)
    assert "rate limit" not in repr(failure_event).lower()
    assert (len(conversation_logs), len(learned_turns)) == persistence_before_failure

    settings["lark_ai"]["routes"]["fast_chat"]["providers"] = [
        {"provider": "gemini", "model": "flash", "enabled": True,
         "timeout_seconds": 5, "max_retries": 0},
    ]
    # Break caught: production turns must share cooldown state across independent calls.
    cooldown_now = [1000.0]
    main._LARK_PROVIDER_POLICY = lark_provider_policy.ProviderPolicy()
    main._LARK_PROVIDER_POLICY.fallback_state = lark_provider_policy.ProviderFallbackState(
        clock=lambda: cooldown_now[0]
    )
    attempts_before_cooldown = len(attempts)
    cooldown_results = []
    for index in range(4):
        cooldown_results.append(await main._lark_answer(
            "Lượt cooldown",
            {"chat_id": f"chat-cooldown-{index}", "chat_type": "private"},
            progress,
        ))
    assert all(result["status"] == "failed" for result in cooldown_results)
    assert attempts[attempts_before_cooldown:] == [
        ("gemini", "flash"),
        ("gemini", "flash"),
        ("gemini", "flash"),
    ]
    legacy_calls = []

    async def legacy_answer(text, meta=None, progress=None, channel="telegram", **kwargs):
        legacy_calls.append((text, meta, progress, channel, kwargs))
        return {"text": "legacy", "files": []}

    class BombRouter:
        def route(self, *_args, **_kwargs):
            raise AssertionError("feature-off must not route")

    class BombPolicy:
        def targets(self, *_args, **_kwargs):
            raise AssertionError("feature-off must not select provider targets")

    settings["lark_ai"]["enabled"] = False
    main._tg_answer = legacy_answer
    main._LARK_REQUEST_ROUTER = BombRouter()
    main._LARK_PROVIDER_POLICY = BombPolicy()
    legacy_progress = object()
    legacy = await main._lark_answer(
        "Legacy", {"chat_id": "legacy-chat", "chat_type": "group"}, legacy_progress
    )
    assert legacy["text"] == "legacy"
    assert legacy_calls == [(
        "Legacy",
        {"chat_id": "lark:group:legacy-chat", "chat_type": "group"},
        legacy_progress,
        "lark",
        {},
    )]


asyncio.run(run())
print("PASS: Lark multi-provider integration")
