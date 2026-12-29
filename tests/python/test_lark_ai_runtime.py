from dataclasses import FrozenInstanceError

from _paths import ROOT, SERVER  # noqa: E402,F401
from lark_ai_runtime import *


router = RequestRouter()
assert router.route("Xin chào Javis", {}).route == FAST_CHAT
skill_decision = router.route("Bạn có skill nào được cài đặt rồi?", {})
assert skill_decision.route == AGENT_TASK
assert skill_decision.reason_code == "skill_inventory"
assert router.route("Lập kế hoạch Meta Ads tháng 10", {}).route == CREATIVE_ANALYSIS
knowledge_decision = router.route("Quy trình duyệt ngân sách nội bộ là gì?", {})
assert knowledge_decision.route == INTERNAL_KNOWLEDGE
assert knowledge_decision.requires_permission_check is True
agent_decision = router.route("Tạo file báo cáo rồi gửi Drive", {})
assert agent_decision.route == AGENT_TASK
assert agent_decision.requires_tools is True
assert agent_decision.requires_permission_check is True
assert router.route("tiếp tục đi", {}, CREATIVE_ANALYSIS).reason_code == "continue_previous_route"

invalid_previous = router.route("Xin chao Javis", {}, "unknown_route")
assert invalid_previous.route == FAST_CHAT
assert invalid_previous.reason_code == "default_fast_chat"

cfg = normalize_lark_ai_settings({})
assert cfg["enabled"] is False
assert cfg["status_cards"] is True
assert cfg["routes"][AGENT_TASK]["mode"] == "agent"

normalized = normalize_lark_ai_settings({
    "status_min_interval_seconds": 99,
    "routes": {
        FAST_CHAT: {"providers": "not-a-list"},
        "unsupported_route": {"mode": "agent"},
    },
})
assert normalized["status_min_interval_seconds"] == 10.0
assert normalized["routes"][FAST_CHAT]["providers"] == []
assert set(normalized["routes"]) == {
    FAST_CHAT,
    INTERNAL_KNOWLEDGE,
    CREATIVE_ANALYSIS,
    AGENT_TASK,
}
assert normalize_lark_ai_settings({"status_min_interval_seconds": -4})["status_min_interval_seconds"] == 1.0

# Supplying one route must retain fully normalized defaults for untouched siblings.
sibling_routes = normalize_lark_ai_settings({
    "routes": {FAST_CHAT: {"providers": []}},
})
assert sibling_routes["routes"][INTERNAL_KNOWLEDGE] == cfg["routes"][INTERNAL_KNOWLEDGE]
assert sibling_routes["routes"][CREATIVE_ANALYSIS] == cfg["routes"][CREATIVE_ANALYSIS]

# RED review coverage: provider rows are an untrusted POST-like boundary. Only the
# bounded routing contract may survive normalization; credential-shaped keys and
# arbitrary nested data must never be copied into settings or GET /settings.
post_like = normalize_lark_ai_settings({
    "members": {"finance": {"enabled": True}},
    "routes": {
        FAST_CHAT: {
            "mode": "api",
            "providers": [
                {
                    "provider": "  gemini  ",
                    "model": "  flash  ",
                    "enabled": "false",
                    "timeout_seconds": 999,
                    "max_retries": -8,
                    "cost_class": " free ",
                    "api_key": "sk-secret",
                    "access_token": "token-secret",
                    "client_secret": "client-secret",
                    "password": "password-secret",
                    "nested": {"prompt": "do not persist", "excerpt": "private"},
                },
                {"provider": "groq", "model": "  llama  ", "timeout_seconds": 1,
                 "max_retries": 99, "enabled": True, "arbitrary": ["drop"]},
                {"provider": {"malformed": True}, "model": "drop-me"},
                "not-a-row",
            ],
        },
        AGENT_TASK: {
            "mode": "api",
            "providers": [{"provider": "rogue", "api_key": "drop"}],
        },
    },
})
rows = post_like["routes"][FAST_CHAT]["providers"]
assert [row["provider"] for row in rows] == ["gemini", "groq"]
assert set(rows[0]) == {
    "provider", "model", "enabled", "timeout_seconds", "max_retries", "cost_class",
}
assert rows[0] == {
    "provider": "gemini",
    "model": "flash",
    "enabled": False,
    "timeout_seconds": 120,
    "max_retries": 0,
    "cost_class": "free",
}
assert rows[1]["timeout_seconds"] == 5
assert rows[1]["max_retries"] == 2
assert post_like["members"] == {"finance": {"enabled": True}}
assert post_like["routes"][AGENT_TASK] == {"mode": "agent", "providers": []}

try:
    agent_decision.route = FAST_CHAT
except FrozenInstanceError:
    pass
else:
    raise AssertionError("RouteDecision must be immutable")

fast_prompt = fast_chat_system_prompt()
assert "Javis" in fast_prompt
assert "không" in fast_prompt.lower()
assert len(fast_prompt) < 1000

print("PASS: Lark AI routing and defaults")
