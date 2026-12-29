"""Task-based multi-model router for Antigravity CLI (3-tier complexity routing).

Routes each turn to the most cost-effective and capable model tier:
- Tier 1 (light):    gemini-4-hydrogen-low    -> fast Q&A, greetings, simple lookups, fast-path
- Tier 2 (standard): gemini-4-hydrogen-medium -> daily tasks, writing, summarizing, standard tools
- Tier 3 (deep):     gemini-4-hydrogen-high   -> debugging, coding, architecture, planning, deep analysis
                     (rotates to gemini-4-argon-high / gemini-4-neon-high if quota is reached)

Respects explicit user pins (e.g. /model or non-default model families).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable, Optional

_AUTO_ROUTABLE_MODELS = frozenset({
    "",
    "mặc định",
    "default",
    "gemini-4-hydrogen-low",
    "gemini-4-hydrogen-medium",
    "gemini-4-hydrogen-high",
    "gemini-3.8-flash-low",
    "gemini-3.8-flash-medium",
    "gemini-3.8-flash-high",
})

_TIER_CANDIDATES = {
    "light": (
        ("gemini-4-hydrogen-low", "gemini-3.8-flash-low"),
        "off",
    ),
    "standard": (
        ("gemini-4-hydrogen-medium", "gemini-3.8-flash-medium"),
        "medium",
    ),
    "deep": (
        ("gemini-4-hydrogen-high", "gemini-4-argon-high", "gemini-4-neon-high", "gemini-3.8-flash-high"),
        "high",
    ),
}

_DEEP_KEYWORDS = (
    "kien truc",
    "thiet ke he thong",
    "lap ke hoach",
    "chien luoc",
    "phan tich sau",
    "so sanh chi tiet",
    "toi uu hoa",
    "sua loi",
    "viet code",
    "tao module",
    "viet script",
    "bao mat",
    "debug",
    "refactor",
    "fix bug",
    "architecture",
    "strategy",
    "roadmap",
    "security",
    "audit",
    "traceback",
    "stacktrace",
    "exception",
)

_ACTION_KEYWORDS = (
    "tao ",
    "viet ",
    "sua ",
    "xoa ",
    "chay ",
    "kiem tra",
    "tim ",
    "tong hop",
    "bao cao",
    "doc ",
    "mo ",
    "gui ",
    "dang ",
    "cai ",
    "tai ",
    "edit",
    "run",
    "check",
    "search",
    "create",
    "write",
    "build",
    "deploy",
    "test",
    "code",
    "file",
    "server",
    "log",
)

_LIGHT_SHORT_MAX_CHARS = 90
_DEEP_LONG_MIN_CHARS = 450
_DEEP_MIN_LINES = 6


@dataclass(frozen=True)
class TaskRouteResult:
    tier: str
    model: str
    reasoning: str
    overridden: bool


def _norm(text: str) -> str:
    raw = str(text or "").replace("đ", "d").replace("Đ", "D")
    raw = unicodedata.normalize("NFKD", raw.casefold())
    return " ".join("".join(c for c in raw if not unicodedata.combining(c)).split())


def classify_task_tier(
    user_text: str,
    *,
    is_fast_path: bool = False,
    has_attachments: bool = False,
) -> str:
    """Classify a prompt into 'light', 'standard', or 'deep'."""
    if is_fast_path:
        return "light"

    raw = str(user_text or "").strip()
    if not raw:
        return "light"

    normed = _norm(raw)
    if normed.startswith(("/plan", "/boost", "/grill-me")):
        return "deep"

    if "```" in raw or len(raw) >= _DEEP_LONG_MIN_CHARS or raw.count("\n") + 1 >= _DEEP_MIN_LINES:
        return "deep"

    if any(kw in normed for kw in _DEEP_KEYWORDS):
        return "deep"

    if has_attachments:
        return "standard"

    if len(raw) <= _LIGHT_SHORT_MAX_CHARS and "\n" not in raw:
        padded = f" {normed} "
        if not any(kw in padded for kw in _ACTION_KEYWORDS):
            return "light"

    return "standard"


def select_antigravity_model(
    user_text: str,
    requested_model: Optional[str] = None,
    default_reasoning: str = "medium",
    *,
    is_fast_path: bool = False,
    has_attachments: bool = False,
    is_pinned: bool = False,
    resolver: Optional[Callable[[Optional[str]], str]] = None,
) -> TaskRouteResult:
    """Select an Antigravity model and reasoning level for the task."""
    req = str(requested_model or "").strip()
    req_low = req.lower()

    if is_pinned or (req_low and req_low not in _AUTO_ROUTABLE_MODELS):
        resolved = resolver(req) if resolver else req
        return TaskRouteResult(
            tier="pinned",
            model=resolved,
            reasoning=default_reasoning,
            overridden=False,
        )

    tier = classify_task_tier(
        user_text,
        is_fast_path=is_fast_path,
        has_attachments=has_attachments,
    )
    candidates, tier_reasoning = _TIER_CANDIDATES[tier]

    chosen = candidates[0]
    if resolver:
        for cand in candidates:
            picked = resolver(cand)
            if picked and picked.strip().lower() == cand:
                chosen = picked
                break
        else:
            chosen = resolver(candidates[0])

    return TaskRouteResult(
        tier=tier,
        model=chosen,
        reasoning=tier_reasoning,
        overridden=True,
    )
