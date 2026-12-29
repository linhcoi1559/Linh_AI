from _paths import ROOT, SERVER  # noqa: E402,F401
import asyncio
from concurrent.futures import ThreadPoolExecutor

from lark_provider_policy import (
    CONFIRMATION,
    PERMANENT,
    PERMISSION,
    SAFETY,
    TRANSIENT,
    ProviderFallbackState,
    ProviderOutcome,
    ProviderPolicy,
    ProviderTarget,
    classify_error,
    run_provider_chain,
)


# Break caught: accepting unavailable OpenAI or failing to switch only after a transient error.
settings = {"model": {"gemini_api_key": "g", "groq_api_key": "q"}, "lark_ai": {
    "routes": {"fast_chat": {"providers": [
        {"provider": "gemini", "model": "flash", "enabled": True, "timeout_seconds": 5, "max_retries": 0},
        {"provider": "groq", "model": "llama", "enabled": True, "timeout_seconds": 5, "max_retries": 0},
        {"provider": "openai", "model": "mini", "enabled": True, "timeout_seconds": 5, "max_retries": 0},
    ]}},
}}
targets = ProviderPolicy().targets("fast_chat", settings)
assert [(x.provider, x.model) for x in targets] == [("gemini", "flash"), ("groq", "llama")]

seen = []


async def progress(event, detail=""):
    seen.append(event)


async def factory(target, messages):
    if target.provider == "gemini":
        yield {"type": "error", "content": "429 rate limit reached"}
        return
    yield {"type": "text", "content": "Xin chào từ Groq"}


out = asyncio.run(run_provider_chain(targets, [], factory, progress))
assert out.text == "Xin chào từ Groq" and out.provider == "groq"
assert out.fallback_count == 1 and "fallback_switching" in seen
assert "g" not in repr(out) and "q" not in repr(out)


# Break caught: allowing paid routes during an active brake, or reordering retained routes.
budget_settings = {"model": {"gemini_api_key": "g", "groq_api_key": "q"}, "lark_ai": {
    "routes": {"fast_chat": {"providers": [
        {"provider": "gemini", "model": "paid-first", "enabled": True, "cost_class": "paid"},
        {"provider": "groq", "model": "free-second", "enabled": True, "cost_class": "free"},
        {"provider": "gemini", "model": "local-third", "enabled": True, "cost_class": "local"},
    ]}},
}}
assert [(target.provider, target.model) for target in ProviderPolicy(budget_brake=lambda: True).targets("fast_chat", budget_settings)] == [
    ("groq", "free-second"), ("gemini", "local-third")
]
assert [(target.provider, target.model) for target in ProviderPolicy(budget_brake=lambda: False).targets("fast_chat", budget_settings)] == [
    ("gemini", "paid-first"), ("groq", "free-second"), ("gemini", "local-third")
]


# Break caught: callers must distinguish no configured target from all eligible targets
# being removed by the production budget brake.
paid_only_settings = {"model": {"gemini_api_key": "g"}, "lark_ai": {
    "routes": {"fast_chat": {"providers": [
        {"provider": "gemini", "model": "paid-only", "enabled": True, "cost_class": "paid"},
    ]}},
}}
paid_only_selection = ProviderPolicy(budget_brake=lambda: True).select(
    "fast_chat", paid_only_settings
)
assert paid_only_selection.targets == []
assert paid_only_selection.all_blocked_by_budget is True
empty_selection = ProviderPolicy(budget_brake=lambda: True).select(
    "fast_chat", {"lark_ai": {"routes": {"fast_chat": {"providers": []}}}}
)
assert empty_selection.targets == []
assert empty_selection.all_blocked_by_budget is False

# Break caught: raw config values escaping policy limits or unknown cost classes evading the brake.
normalized_settings = {"model": {"gemini_api_key": "g"}, "lark_ai": {
    "routes": {"fast_chat": {"providers": [
        {"provider": "gemini", "model": "normal", "enabled": True,
         "timeout_seconds": 1, "max_retries": 9, "cost_class": "mystery"},
    ]}},
}}
normal_target = ProviderPolicy().targets("fast_chat", normalized_settings)[0]
assert (normal_target.timeout_seconds, normal_target.max_retries, normal_target.cost_class) == (5, 2, "paid")
assert ProviderPolicy(budget_brake=lambda: True).targets("fast_chat", normalized_settings) == []
assert ProviderPolicy().targets("fast_chat", {"lark_ai": {"routes": {"fast_chat": []}}}) == []


# Break caught: a safety, permission, confirmation, or configuration error incorrectly triggers fallback.
assert classify_error("429 rate limit reached") == TRANSIENT
assert classify_error("content policy refusal") == SAFETY
assert classify_error("permission denied") == PERMISSION
assert classify_error("confirmation required") == CONFIRMATION
assert classify_error("invalid model configuration") == PERMANENT

terminal_target = ProviderTarget("gemini", "terminal", 5, 0, "free")
backup_target = ProviderTarget("groq", "backup", 5, 0, "free")
for expected_class, message in (
    (SAFETY, "safety policy refusal"),
    (PERMISSION, "forbidden"),
    (CONFIRMATION, "requires confirmation"),
    (PERMANENT, "invalid model configuration"),
):
    terminal_attempts = []

    async def terminal_factory(target, messages, failure=message):
        terminal_attempts.append(target.provider)
        yield {"type": "error", "content": failure}

    terminal_out = asyncio.run(run_provider_chain(
        [terminal_target, backup_target], [], terminal_factory, progress,
    ))
    assert terminal_attempts == ["gemini"]
    assert terminal_out.text == "" and terminal_out.fallback_count == 0
    assert terminal_out.errors[0].startswith(expected_class + ":")


# Break caught: retrying a non-transient error or failing to keep usage from a successful retry.
retry_target = ProviderTarget("gemini", "retry", 5, 1, "free")
retry_attempts = []


async def retry_factory(target, messages):
    retry_attempts.append(target.provider)
    if len(retry_attempts) == 1:
        yield {"type": "error", "content": "timeout"}
        return
    yield {"type": "usage", "usage": {"input_tokens": 3, "output_tokens": 2}}
    yield {"type": "text", "content": "recovered"}


retry_out = asyncio.run(run_provider_chain([retry_target], [], retry_factory, progress))
assert retry_attempts == ["gemini", "gemini"]
assert retry_out.text == "recovered" and retry_out.fallback_count == 0
assert retry_out.usage == {"input_tokens": 3, "output_tokens": 2}


# Break caught: real engine usage events expose numeric input/output at the top level.
engine_usage_target = ProviderTarget("gemini", "engine-usage", 5, 0, "free")


async def engine_usage_factory(target, messages):
    yield {"type": "usage", "input": 7, "output": 4}
    yield {"type": "text", "content": "metered answer"}


engine_usage_out = asyncio.run(run_provider_chain(
    [engine_usage_target], [], engine_usage_factory, progress,
))
assert engine_usage_out.usage == {"input": 7, "output": 4}


# Break caught: dropping provider meta.model records usage against the configured alias instead
# of the actual model selected and billed by the provider (notably OpenRouter).
actual_model_target = ProviderTarget("openrouter", "configured/alias", 5, 0, "paid")


async def actual_model_factory(target, messages):
    yield {"type": "meta", "model": "provider/actual-model"}
    yield {"type": "usage", "input": 17, "output": 6}
    yield {"type": "text", "content": "actual model answer"}


actual_model_out = asyncio.run(run_provider_chain(
    [actual_model_target], [], actual_model_factory, progress,
))
assert actual_model_out.model == "provider/actual-model"
assert actual_model_out.usage == {"input": 17, "output": 6}


# Break caught: engine temporary metadata must trigger fallback even when text is not recognizable.
temporary_attempts = []
temporary_targets = [
    ProviderTarget("gemini", "temporary", 5, 0, "free"),
    ProviderTarget("groq", "temporary-backup", 5, 0, "free"),
]


async def temporary_factory(target, messages):
    temporary_attempts.append(target.provider)
    if target.provider == "gemini":
        yield {"type": "error", "content": "transport dropped", "tam_thoi": True}
        return
    yield {"type": "text", "content": "backup after temporary transport failure"}


temporary_out = asyncio.run(run_provider_chain(
    temporary_targets, [], temporary_factory, progress,
))
assert temporary_attempts == ["gemini", "groq"]
assert temporary_out.text == "backup after temporary transport failure"
assert temporary_out.fallback_count == 1


# Break caught: an empty pre-final response must be recoverable so the next provider can answer.
empty_attempts = []
empty_targets = [
    ProviderTarget("gemini", "empty", 5, 0, "free"),
    ProviderTarget("groq", "empty-backup", 5, 0, "free"),
]


async def empty_factory(target, messages):
    del messages
    empty_attempts.append(target.provider)
    if target.provider == "gemini":
        if False:
            yield {}
        return
    yield {"type": "text", "content": "backup after empty response"}


empty_out = asyncio.run(run_provider_chain(
    empty_targets, [], empty_factory, progress,
))
assert empty_attempts == ["gemini", "groq"]
assert empty_out.text == "backup after empty response"
assert empty_out.fallback_count == 1
assert empty_out.errors[0].startswith(TRANSIENT + ":")

# Break caught: whitespace-only output is not a valid answer and must fall back.
whitespace_attempts = []


async def whitespace_factory(target, messages):
    del messages
    whitespace_attempts.append(target.provider)
    if target.provider == "gemini":
        yield {"type": "text", "content": "  \n\t "}
        return
    yield {"type": "text", "content": "backup after whitespace response"}


whitespace_out = asyncio.run(run_provider_chain(
    empty_targets, [], whitespace_factory, progress,
))
assert whitespace_attempts == ["gemini", "groq"]
assert whitespace_out.text == "backup after whitespace response"
assert whitespace_out.errors[0].startswith(TRANSIENT + ":")


# Break caught: every transient retry attempt must count toward the provider cooldown exactly once.
retry_cooldown_now = [700.0]
retry_cooldown_state = ProviderFallbackState(clock=lambda: retry_cooldown_now[0])
retry_cooldown_target = ProviderTarget("gemini", "retry-cooldown", 5, 2, "free")
retry_cooldown_attempts = []


async def retry_cooldown_factory(target, messages):
    retry_cooldown_attempts.append(target.provider)
    yield {"type": "error", "content": "transport dropped", "tam_thoi": True}


asyncio.run(run_provider_chain(
    [retry_cooldown_target], [], retry_cooldown_factory, progress, state=retry_cooldown_state,
))
retry_cooldown_out = asyncio.run(run_provider_chain(
    [retry_cooldown_target], [], retry_cooldown_factory, progress, state=retry_cooldown_state,
))
assert retry_cooldown_attempts == ["gemini", "gemini", "gemini"]
assert "cooldown" in retry_cooldown_out.errors[0]


# Break caught: leaking failed partial text or handing a mutated message list to the fallback provider.
source_messages = [{"role": "user", "content": "original"}]
partial_targets = [
    ProviderTarget("gemini", "partial", 5, 0, "free"),
    ProviderTarget("groq", "clean", 5, 0, "free"),
]
received_contents = []


async def partial_factory(target, messages):
    received_contents.append(messages[0]["content"])
    messages[0]["content"] = "mutated"
    if target.provider == "gemini":
        yield {"type": "text", "content": "do not leak"}
        yield {"type": "error", "content": "503 overloaded"}
        return
    yield {"type": "text", "content": "clean answer"}


partial_out = asyncio.run(run_provider_chain(partial_targets, source_messages, partial_factory, progress))
assert partial_out.text == "clean answer" and "do not leak" not in partial_out.text
assert received_contents == ["original", "original"] and source_messages[0]["content"] == "original"


# Break caught: transient failures do not establish a cooldown, or cooldown lasts beyond 60 seconds.
now = [100.0]
state = ProviderFallbackState(clock=lambda: now[0])
cooldown_target = ProviderTarget("gemini", "cooldown", 5, 0, "free")
cooldown_attempts = []


async def cooldown_factory(target, messages):
    cooldown_attempts.append(target.provider)
    yield {"type": "error", "content": "429 rate limit"}


for _ in range(3):
    cooldown_out = asyncio.run(run_provider_chain(
        [cooldown_target], [], cooldown_factory, progress, state=state,
    ))
    assert cooldown_out.errors and cooldown_out.fallback_count == 0
    now[0] += 30.0

blocked_out = asyncio.run(run_provider_chain(
    [cooldown_target], [], cooldown_factory, progress, state=state,
))
assert cooldown_attempts == ["gemini", "gemini", "gemini"]
assert "cooldown" in blocked_out.errors[0]
now[0] += 61.0
asyncio.run(run_provider_chain([cooldown_target], [], cooldown_factory, progress, state=state))
assert cooldown_attempts == ["gemini", "gemini", "gemini", "gemini"]


# Break caught: shared cooldown memory must remain bounded and safe under concurrent chats.
bounded_state = ProviderFallbackState(max_entries=8)
bounded_targets = [ProviderTarget("gemini", f"model-{index}", 5, 0, "free") for index in range(64)]


def exercise_state(target):
    for _ in range(3):
        bounded_state.record_transient_failure(target)
    return bounded_state.cooling_down(target)


with ThreadPoolExecutor(max_workers=8) as pool:
    list(pool.map(exercise_state, bounded_targets))
assert bounded_state.entry_count <= 8

# Break caught: provider error text leaks a credential or exceeds the bounded error-summary size.
secret = "sk-sensitive-credential"
bearer_secret = "opaque-sensitive-token"
groq_secret = "gsk_abcdefghijklmnopqrstuvwxyz0123456789"
gemini_secret = "AIzaSyDabcdefghijklmnopqrstuvwx1234567890"
generic_secret = "plain-unprefixed-secret-value"
redaction_target = ProviderTarget("gemini", "redaction", 5, 0, "free")


async def redaction_factory(target, messages):
    yield {"type": "error", "content": (
        f"api_key={secret} Authorization: Bearer {bearer_secret} {groq_secret} {gemini_secret} "
        f"client_secret={generic_secret} " + ("x" * 500)
    )}


redaction_out = asyncio.run(run_provider_chain(
    [redaction_target], [], redaction_factory, progress,
))
assert secret not in " ".join(redaction_out.errors)
assert bearer_secret not in " ".join(redaction_out.errors)
assert groq_secret not in " ".join(redaction_out.errors)
assert gemini_secret not in " ".join(redaction_out.errors)
assert generic_secret not in " ".join(redaction_out.errors)
assert all(len(error) <= 300 for error in redaction_out.errors)
assert isinstance(redaction_out, ProviderOutcome)

print("PASS: Lark provider policy and bounded fallback")
