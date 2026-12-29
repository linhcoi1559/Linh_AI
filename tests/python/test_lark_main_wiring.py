import ast
import asyncio
from copy import deepcopy
import json
from pathlib import Path

from _paths import ROOT, SERVER  # noqa: E402,F401

main_src = (Path(SERVER) / "main.py").read_text(encoding="utf-8")
context_src = (Path(SERVER) / "channel_context.py").read_text(encoding="utf-8")
tree = ast.parse(main_src)


def function(name):
    return next(
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )


def calls(nodes):
    names = []
    for statement in nodes:
        for node in ast.walk(statement):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                names.append(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                names.append(node.func.attr)
    return names


assert "import lark_bot" in main_src
assert "import lark_ai_runtime" in main_src
assert "import lark_provider_policy" in main_src
assert "_LARK_REQUEST_ROUTER = lark_ai_runtime.RequestRouter()" in main_src
assert "_LARK_PROVIDER_POLICY = lark_provider_policy.ProviderPolicy(" in main_src
assert 'usage_saving.dang_phanh()["bat"]' in main_src
assert 'channel="lark"' in main_src
assert 'lark:group:' in main_src
assert 'lark:private:' in main_src
assert "def restart_lark_bot()" in main_src
assert '@app.get("/lark-bot/status")' in main_src
assert '@app.post("/lark-bot/restart")' in main_src
assert "restart_lark_bot()" in main_src
assert "if _LARK_BOT.is_alive:" in main_src
assert "_LARK_BOT.stop()" in main_src
assert "Nguồn tin nhắn này: Lark" in context_src
assert "nhóm Lark" in context_src
assert "LARK_APP_SECRET" not in context_src

answer = function("_tg_answer")
answer_engine = function("_tg_answer_engine")
for node in (answer, answer_engine):
    arg_names = [arg.arg for arg in node.args.args + node.args.kwonlyargs]
    assert "route_decision" in arg_names
    assert "provider_targets" in arg_names

route_branch = next(
    node for node in ast.walk(answer_engine)
    if isinstance(node, ast.If)
    and "route_decision" in ast.unparse(node.test)
    and "provider_targets" in ast.unparse(node.test)
)
route_calls = calls(route_branch.body)
assert "run_provider_chain" in route_calls
assert "_api_stream" in route_calls
assert "_api_stream_mcp" not in route_calls

lark_answer = function("_lark_answer")
lark_calls = calls(lark_answer.body)
assert "_lark_route_decision" in lark_calls
assert "select" in lark_calls

status_payload = function("_lark_status_payload")
status_payload_src = ast.get_source_segment(main_src, status_payload) or ""
runtime_snapshot = function("_lark_runtime_snapshot")
runtime_snapshot_src = ast.get_source_segment(main_src, runtime_snapshot) or ""
assert '"lark_ai_runtime"' in status_payload_src
assert "_lark_runtime_snapshot()" in status_payload_src
for counter in (
    "routes", "provider_attempts", "provider_successes", "fallbacks", "failures",
    "last_route", "last_provider", "last_latency_ms",
):
    assert counter in runtime_snapshot_src
for credential_name in ("api_key", "app_secret", "access_token", "client_secret", "password"):
    assert credential_name not in status_payload_src.lower()
assert '"status_cards_created": 0' in main_src
assert '"status_cards_updated": 0' in main_src
assert '"status_card_errors": 0' in main_src
assert '"last_status_at": 0.0' in main_src
assert '"agent_task": "Codex Agent + MCP"' in main_src

# Behaviour guard: GET /settings must sanitize legacy persisted provider rows, and
# POST /settings must re-apply the fixed agent contract server-side.
import config  # noqa: E402
import main  # noqa: E402
from lark_ai_runtime import AGENT_TASK, FAST_CHAT  # noqa: E402

legacy = deepcopy(config._DEFAULT)
legacy["lark_ai"]["routes"][FAST_CHAT]["providers"] = [{
    "provider": " gemini ",
    "model": " flash ",
    "enabled": "false",
    "timeout_seconds": 999,
    "max_retries": -9,
    "cost_class": " free ",
    "api_key": "legacy-secret",
    "nested": {"prompt": "legacy-private"},
}]
legacy["lark_ai"]["routes"][AGENT_TASK] = {
    "mode": "api",
    "providers": [{"provider": "rogue", "access_token": "legacy-secret"}],
}
original_read = main.cfgmod.read_settings
original_write = main.cfgmod.write_settings
original_providers_view = main._providers_view
original_bot = main._LARK_BOT
written = []

class FakeLiveBot:
    def __init__(self):
        self.status_cards_enabled = True
        self.status_min_interval_seconds = 1
        self.long_running_notice_seconds = 15

    def stop(self):
        raise AssertionError("saving Lark AI settings must not stop the persistent SDK")

live_bot = FakeLiveBot()
try:
    main.cfgmod.read_settings = lambda: deepcopy(legacy)
    main._providers_view = lambda cfg: []
    safe = main.settings_get()
    safe_row = safe["lark_ai"]["routes"][FAST_CHAT]["providers"][0]
    assert set(safe_row) == {
        "provider", "model", "enabled", "timeout_seconds", "max_retries", "cost_class",
    }
    assert safe_row["provider"] == "gemini"
    assert safe_row["timeout_seconds"] == 120
    assert safe_row["max_retries"] == 0
    assert safe["lark_ai"]["routes"][AGENT_TASK] == {"mode": "agent", "providers": []}
    assert "api_key" not in json.dumps(safe["lark_ai"])
    assert "access_token" not in json.dumps(safe["lark_ai"])

    main.cfgmod.write_settings = lambda cfg: written.append(deepcopy(cfg))
    main._LARK_BOT = live_bot
    result = asyncio.run(main.settings_set(
        section="lark_ai",
        data=json.dumps({
            "routes": {
                AGENT_TASK: {"mode": "api", "providers": [{"provider": "bad"}]},
            },
            "status_cards": False,
            "status_min_interval_seconds": 999,
            "long_running_notice_seconds": 0,
        }),
    ))
    assert result["ok"] is True
    assert written[-1]["lark_ai"]["routes"][AGENT_TASK] == {"mode": "agent", "providers": []}
    assert live_bot.status_cards_enabled is False
    assert live_bot.status_min_interval_seconds == 10
    assert live_bot.long_running_notice_seconds == 1
finally:
    main.cfgmod.read_settings = original_read
    main.cfgmod.write_settings = original_write
    main._providers_view = original_providers_view
    main._LARK_BOT = original_bot


# Behaviour guard: restarting applies normalized status-card settings.
original_read = main.cfgmod.read_settings
original_from_env = main.lark_bot.LarkBotConfig.from_env
original_lark_bot = main.lark_bot.LarkBot
original_bot = main._LARK_BOT
constructed = []

class FakeRestartBot:
    def __init__(self, config, **kwargs):
        constructed.append(kwargs)
        self.is_alive = False

    def start(self):
        return True

    def stop(self):
        return None

try:
    main._LARK_BOT = None
    main.cfgmod.read_settings = lambda: {
        "lark_ai": {
            "status_cards": False,
            "status_min_interval_seconds": 999,
            "long_running_notice_seconds": 0,
        }
    }
    main.lark_bot.LarkBotConfig.from_env = classmethod(
        lambda cls: type("Config", (), {"configured": True})()
    )
    main.lark_bot.LarkBot = FakeRestartBot
    async def run_restart():
        loop = asyncio.get_running_loop()
        return main.restart_lark_bot(), loop

    restarted, restart_loop = asyncio.run(run_restart())
    assert restarted is True
    assert len(constructed) == 1
    assert constructed[0].pop("loop") is restart_loop
    assert constructed == [{
        "answer_fn": main._lark_answer,
        "status_cards_enabled": False,
        "status_min_interval_seconds": 10,
        "long_running_notice_seconds": 1,
    }]
finally:
    main.cfgmod.read_settings = original_read
    main.lark_bot.LarkBotConfig.from_env = original_from_env
    main.lark_bot.LarkBot = original_lark_bot
    main._LARK_BOT = original_bot

print("PASS: Lark main wiring")
