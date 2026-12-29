"""Safe provider selection and bounded fallback for opt-in Lark AI routes."""
from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
from copy import deepcopy
from dataclasses import dataclass, field
import inspect
import re
import time
import threading
from typing import Any, AsyncIterator, Awaitable, Callable, Iterable

import engine
from aux_engine import API_PROVIDERS, availability


TRANSIENT, PERMISSION, SAFETY, CONFIRMATION, PERMANENT = (
    "transient", "permission", "safety", "confirmation", "permanent")

_TRANSIENT = (
    "429", "rate limit", "timeout", "timed out", "overloaded",
    "502", "503", "504", "529", "connection reset",
)
_SAFETY = ("safety policy", "content policy", "refusal")
_PERMISSION = ("permission denied", "not authorized", "forbidden", "access denied")
_CONFIRMATION = ("confirmation required", "requires confirmation")
_COST_CLASSES = {"paid", "free", "subscription", "local"}
_SECRET_PATTERNS = (
    re.compile(r"(?i)\bauthorization\s*:\s*bearer\s+(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"),
    re.compile(r"(?i)\bbearer\s+(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"),
    re.compile(
        r"(?i)\b(?:api[_ -]?key|access[_ -]?token|client[_ -]?secret|secret|token|password|passwd)"
        r"\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
    ),
    re.compile(r"(?i)\b(?:gsk|sk|rk|xai|ghp|gho|github_pat)_[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bAIza[A-Za-z0-9_-]{16,}\b"),
)


@dataclass(frozen=True)
class ProviderTarget:
    provider: str
    model: str
    timeout_seconds: int
    max_retries: int
    cost_class: str


@dataclass(frozen=True)
class ProviderSelection:
    targets: list[ProviderTarget]
    eligible_count: int
    budget_blocked_count: int

    @property
    def all_blocked_by_budget(self) -> bool:
        return (
            self.eligible_count > 0
            and not self.targets
            and self.budget_blocked_count == self.eligible_count
        )

@dataclass(frozen=True, repr=False)
class ProviderOutcome:
    text: str
    provider: str
    model: str
    errors: list[str]
    fallback_count: int
    usage: dict[str, int | float]
    attempt_count: int = 0
    attempted_targets: list[tuple[str, str]] = field(default_factory=list)

    def __repr__(self) -> str:
        """Never include provider output, model names, error detail, or credentials in logs."""
        return f"ProviderOutcome(result=<redacted>, errors=<redacted>, fallback_count={self.fallback_count})"


class ProviderFallbackState:
    """Bounded, concurrency-safe transient-failure memory shared across Lark turns."""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        max_entries: int = 256,
    ):
        self._clock = clock
        self._max_entries = max(1, int(max_entries))
        self._entries: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def _key(target: ProviderTarget) -> str:
        return f"{target.provider}:{target.model}"

    @property
    def entry_count(self) -> int:
        with self._lock:
            return len(self._entries)

    def _entry(self, key: str, now: float) -> dict[str, Any]:
        entry = self._entries.get(key)
        if entry is None:
            entry = {"failures": deque(), "cooldown_until": 0.0}
            self._entries[key] = entry
        else:
            self._entries.move_to_end(key)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)
        failures = entry["failures"]
        while failures and failures[0] < now - 300.0:
            failures.popleft()
        return entry

    def cooling_down(self, target: ProviderTarget) -> bool:
        now = self._clock()
        key = self._key(target)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False
            self._entries.move_to_end(key)
            return now < float(entry["cooldown_until"])

    def record_transient_failure(self, target: ProviderTarget) -> None:
        now = self._clock()
        key = self._key(target)
        with self._lock:
            entry = self._entry(key, now)
            failures = entry["failures"]
            failures.append(now)
            if len(failures) >= 3:
                entry["cooldown_until"] = now + 60.0
                failures.clear()


def _bounded_int(value: Any, default: int, low: int, high: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        numeric = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, numeric))


def _cost_class(value: Any) -> str:
    normalized = str(value or "paid").strip().lower()
    return normalized if normalized in _COST_CLASSES else "paid"


class ProviderPolicy:
    """Filter route configuration to available, credential-free call targets."""

    def __init__(
        self,
        budget_brake: Callable[[], bool] | bool | None = None,
        fallback_state: ProviderFallbackState | None = None,
    ):
        self._budget_brake = budget_brake
        self.fallback_state = fallback_state or ProviderFallbackState()

    def _budget_brake_active(self) -> bool:
        if callable(self._budget_brake):
            return bool(self._budget_brake())
        return bool(self._budget_brake)

    def select(self, route: str, settings: dict) -> ProviderSelection:
        if not isinstance(settings, dict):
            return ProviderSelection([], 0, 0)
        lark_ai = settings.get("lark_ai")
        if not isinstance(lark_ai, dict):
            return ProviderSelection([], 0, 0)
        routes = lark_ai.get("routes")
        if not isinstance(routes, dict):
            return ProviderSelection([], 0, 0)
        route_config = routes.get(route)
        if not isinstance(route_config, dict):
            return ProviderSelection([], 0, 0)
        providers = route_config.get("providers")
        if not isinstance(providers, list):
            return ProviderSelection([], 0, 0)

        budget_brake_active = self._budget_brake_active()
        targets: list[ProviderTarget] = []
        eligible_count = 0
        budget_blocked_count = 0
        for configured in providers:
            if not isinstance(configured, dict) or not configured.get("enabled", False):
                continue
            provider = str(configured.get("provider") or "").strip()
            if provider not in API_PROVIDERS:
                continue
            try:
                usable, _reason = availability({"provider": provider}, settings)
            except Exception:
                continue
            if not usable:
                continue
            eligible_count += 1
            cost_class = _cost_class(configured.get("cost_class"))
            if budget_brake_active and cost_class == "paid":
                budget_blocked_count += 1
                continue
            targets.append(ProviderTarget(
                provider=provider,
                model=str(configured.get("model") or ""),
                timeout_seconds=_bounded_int(configured.get("timeout_seconds"), 30, 5, 120),
                max_retries=_bounded_int(configured.get("max_retries"), 0, 0, 2),
                cost_class=cost_class,
            ))
        return ProviderSelection(targets, eligible_count, budget_blocked_count)

    def targets(self, route: str, settings: dict) -> list[ProviderTarget]:
        return self.select(route, settings).targets


def classify_error(detail: Any, *, temporary: bool = False) -> str:
    """Map engine/provider error detail to the only fallback classes this policy permits."""
    text = str(detail or "").lower()
    if any(marker in text for marker in _SAFETY):
        return SAFETY
    if any(marker in text for marker in _PERMISSION):
        return PERMISSION
    if any(marker in text for marker in _CONFIRMATION):
        return CONFIRMATION
    if temporary:
        return TRANSIENT
    if any(marker in text for marker in _TRANSIENT):
        return TRANSIENT
    engine_transient = getattr(engine, "_is_transient_body", None)
    if callable(engine_transient) and engine_transient(text):
        return TRANSIENT
    return PERMANENT


def _redact(detail: Any) -> str:
    redacted = " ".join(str(detail or "").split())
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    return redacted[:300]


def _error_summary(error_class: str, detail: Any) -> str:
    return f"{error_class}: {_redact(detail)}"[:300]


def telemetry_identifier(value: Any, max_length: int = 120) -> str:
    """Bound and redact provider/model identifiers before operational telemetry."""
    return _redact(value)[:max(1, int(max_length))]


def _usage_from(event: dict) -> dict[str, int | float]:
    usage: dict[str, int | float] = {}
    raw_usage = event.get("usage")
    if isinstance(raw_usage, dict):
        usage.update({
            str(key): value
            for key, value in raw_usage.items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        })
    for key in ("input", "output", "input_tokens", "output_tokens"):
        value = event.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            usage[key] = value
    return usage


async def _emit(progress: Callable[[str, str], Awaitable[None] | None], event: str, detail: str = "") -> None:
    result = progress(event, detail)
    if inspect.isawaitable(result):
        await result


async def _consume_attempt(
    target: ProviderTarget,
    messages: list[dict],
    stream_factory: Callable[[ProviderTarget, list[dict]], AsyncIterator[dict]],
) -> tuple[str, str, dict[str, int | float], bool, str]:
    """Return buffered text/error, usage, retry hint, and provider-reported model."""
    text_parts: list[str] = []
    usage: dict[str, int | float] = {}
    actual_model = ""
    try:
        async with asyncio.timeout(target.timeout_seconds):
            async for event in stream_factory(target, deepcopy(messages)):
                if not isinstance(event, dict):
                    continue
                event_type = event.get("type")
                if event_type == "text":
                    text_parts.append(str(event.get("content") or ""))
                elif event_type == "meta":
                    reported_model = event.get("model")
                    if isinstance(reported_model, str) and reported_model.strip():
                        actual_model = reported_model.strip()
                elif event_type == "usage":
                    usage.update(_usage_from(event))
                elif event_type == "error":
                    return ("", _redact(event.get("content")), {},
                            bool(event.get("tam_thoi")), actual_model)
    except TimeoutError:
        return "", "timeout", {}, True, actual_model
    except Exception as exc:
        return "", _redact(exc), {}, False, actual_model

    text = "".join(text_parts)
    if text.strip():
        return text, "", usage, False, actual_model
    return "", "empty provider response", {}, True, actual_model


async def run_provider_chain(
    targets: Iterable[ProviderTarget],
    messages: list[dict],
    stream_factory: Callable[[ProviderTarget, list[dict]], AsyncIterator[dict]],
    progress: Callable[[str, str], Awaitable[None] | None],
    *,
    state: ProviderFallbackState | None = None,
) -> ProviderOutcome:
    """Try policy targets in order, retrying transient failures only and returning one outcome."""
    fallback_state = state or ProviderFallbackState()
    safe_messages = deepcopy(messages)
    errors: list[str] = []
    fallback_count = 0
    attempt_count = 0
    attempted_targets: list[tuple[str, str]] = []
    last_target: ProviderTarget | None = None
    target_list = list(targets)

    for index, target in enumerate(target_list):
        last_target = target
        if fallback_state.cooling_down(target):
            errors.append(f"{TRANSIENT}: cooldown active")
            if index < len(target_list) - 1:
                fallback_count += 1
                await _emit(progress, "fallback_switching", target.provider)
                continue
            break

        attempts = target.max_retries + 1
        for attempt in range(attempts):
            await _emit(progress, "provider_calling", target.provider)
            attempt_count += 1
            attempted_targets.append((target.provider, target.model))
            text, error_detail, usage, temporary, actual_model = await _consume_attempt(
                target, safe_messages, stream_factory)
            outcome_model = actual_model or target.model
            attempted_targets[-1] = (target.provider, outcome_model)
            if text:
                return ProviderOutcome(
                    text, target.provider, outcome_model, errors, fallback_count, usage,
                    attempt_count, list(attempted_targets))

            error_class = classify_error(error_detail, temporary=temporary)
            errors.append(_error_summary(error_class, error_detail))
            if error_class == TRANSIENT:
                fallback_state.record_transient_failure(target)
            if error_class != TRANSIENT:
                return ProviderOutcome(
                    "", target.provider, outcome_model, errors, fallback_count, {},
                    attempt_count, list(attempted_targets))
            if attempt < attempts - 1:
                continue

        if index < len(target_list) - 1:
            fallback_count += 1
            await _emit(progress, "fallback_switching", target.provider)

    provider = last_target.provider if last_target else ""
    model = last_target.model if last_target else ""
    if not errors:
        errors.append(f"{PERMANENT}: no eligible provider target")
    return ProviderOutcome(
        "", provider, model, errors, fallback_count, {}, attempt_count,
        list(attempted_targets))
