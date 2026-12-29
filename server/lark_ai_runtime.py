"""Deterministic, opt-in Lark AI request routing contracts."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import math
import re

from config import _DEFAULT


FAST_CHAT = "fast_chat"
INTERNAL_KNOWLEDGE = "internal_knowledge"
CREATIVE_ANALYSIS = "creative_analysis"
AGENT_TASK = "agent_task"

_ROUTE_NAMES = (FAST_CHAT, INTERNAL_KNOWLEDGE, CREATIVE_ANALYSIS, AGENT_TASK)

_ACTION_PATTERN = re.compile(
    r"\b(?:add|create|delete|export|schedule|send|update|upload|write|"
    r"cập nhật|gửi|lập|tạo|thêm|xuất|xóa|xoá)\b",
    re.IGNORECASE,
)
_EXTERNAL_TARGET_PATTERN = re.compile(
    r"\b(?:calendar|document|drive|file|lark|sheet|"
    r"bảng tính|lịch|tài liệu|tệp)\b",
    re.IGNORECASE,
)
_KNOWLEDGE_PATTERN = re.compile(
    r"\b(?:company|internal|policy|process|project|report|"
    r"báo cáo|công ty|dự án|ngân sách|nội bộ|quy trình|chính sách)\b",
    re.IGNORECASE,
)
_CREATIVE_PATTERN = re.compile(
    r"\b(?:ad|ads|analysis|brief|campaign|creative|marketing|meta ads|strategy|"
    r"chiến lược|phân tích|quảng cáo)\b",
    re.IGNORECASE,
)
_CONTINUATION_PATTERN = re.compile(
    r"^\s*(?:and then|carry on|continue(?:\s+please)?|go on|"
    r"còn nữa|làm tiếp|tiếp đi|tiếp tục(?:\s+đi)?)\b",
    re.IGNORECASE,
)
_SKILL_INVENTORY_PATTERN = re.compile(
    r"(?:\b(?:skill|skills)\b|kỹ năng)"
    r".{0,48}(?:đã cài|cài đặt|đang có|có sẵn|danh sách|installed|available)"
    r"|(?:đã cài|cài đặt|đang có|có sẵn|danh sách|installed|available)"
    r".{0,48}(?:\b(?:skill|skills)\b|kỹ năng)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RouteDecision:
    route: str
    reason_code: str
    requires_tools: bool
    requires_permission_check: bool
    initial_status: str
    confidence: float


_ROUTE_DECISIONS = {
    FAST_CHAT: (False, False, "Đang trả lời", 0.55),
    INTERNAL_KNOWLEDGE: (False, True, "Đang tìm tri thức nội bộ", 0.85),
    CREATIVE_ANALYSIS: (False, False, "Đang phân tích", 0.85),
    AGENT_TASK: (True, True, "Đang xử lý tác vụ", 0.95),
}


_PROVIDER_ROW_KEYS = (
    "provider", "model", "enabled", "timeout_seconds", "max_retries", "cost_class",
)
_COST_CLASSES = {"paid", "free", "subscription", "local"}


def _normalized_text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _normalized_bool(value, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "on"}:
            return True
        if lowered in {"false", "0", "no", "off", ""}:
            return False
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _bounded_int(value, default: int, low: int, high: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        numeric = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, numeric))


def _normalized_cost_class(value) -> str:
    cost_class = _normalized_text(value).lower()
    return cost_class if cost_class in _COST_CLASSES else "paid"


def _normalize_provider_row(value) -> dict | None:
    if not isinstance(value, dict):
        return None
    provider = _normalized_text(value.get("provider"))
    if not provider:
        return None
    return {
        "provider": provider,
        "model": _normalized_text(value.get("model")),
        "enabled": _normalized_bool(value.get("enabled"), False),
        "timeout_seconds": _bounded_int(value.get("timeout_seconds"), 30, 5, 120),
        "max_retries": _bounded_int(value.get("max_retries"), 0, 0, 2),
        "cost_class": _normalized_cost_class(value.get("cost_class")),
    }


def _valid_provider_list(value) -> list:
    if not isinstance(value, list):
        return []
    return [normalized for row in value
            if (normalized := _normalize_provider_row(row)) is not None]


def normalize_lark_ai_settings(settings: dict) -> dict:
    """Return a safe Lark AI configuration shape with only known route entries."""
    normalized = deepcopy(_DEFAULT["lark_ai"])
    if not isinstance(settings, dict):
        return normalized

    for key in ("enabled", "status_cards"):
        if key in settings:
            normalized[key] = _normalized_bool(settings[key], normalized[key])
    if "long_running_notice_seconds" in settings:
        normalized["long_running_notice_seconds"] = _bounded_int(
            settings["long_running_notice_seconds"],
            normalized["long_running_notice_seconds"],
            1,
            3600,
        )
    if isinstance(settings.get("members"), dict):
        normalized["members"] = deepcopy(settings["members"])

    interval = settings.get("status_min_interval_seconds", normalized["status_min_interval_seconds"])
    if isinstance(interval, bool):
        interval = normalized["status_min_interval_seconds"]
    try:
        interval = float(interval)
    except (TypeError, ValueError):
        interval = normalized["status_min_interval_seconds"]
    if not math.isfinite(interval):
        interval = normalized["status_min_interval_seconds"]
    normalized["status_min_interval_seconds"] = max(1.0, min(10.0, interval))

    route_patches = settings.get("routes")
    for route in _ROUTE_NAMES:
        default_route = _DEFAULT["lark_ai"]["routes"][route]
        route_config = normalized["routes"][route]
        patch = route_patches.get(route) if isinstance(route_patches, dict) else None
        if not isinstance(patch, dict):
            patch = {}

        # agent_task is a fixed capability boundary. Never allow persisted or
        # client-supplied route data to turn it into a provider/API route.
        if route == AGENT_TASK:
            normalized["routes"][route] = {"mode": "agent", "providers": []}
            continue

        mode = default_route.get("mode", "api")
        requested_mode = _normalized_text(patch.get("mode"))
        if requested_mode in {"api", "knowledge"}:
            mode = requested_mode
        providers = (patch["providers"] if "providers" in patch
                     else route_config.get("providers", default_route.get("providers", [])))
        normalized["routes"][route] = {
            "mode": mode,
            "providers": _valid_provider_list(providers),
        }
    return normalized


def fast_chat_system_prompt() -> str:
    """Small, provider-neutral prompt for low-latency Lark conversation."""
    return (
        "Bạn là Javis, trợ lý AI nội bộ thân thiện. Trả lời cùng ngôn ngữ với người dùng, "
        "đi thẳng vào câu hỏi và ưu tiên ngắn gọn. Đây là tuyến trò chuyện nhanh: không gọi "
        "công cụ, không tự nhận đã đọc kho nội bộ, không bịa dữ liệu hoặc hành động đã thực "
        "hiện. Nếu yêu cầu cần tra cứu nội bộ, xem skill/cấu hình, đọc tệp hay thao tác bên "
        "ngoài, hãy nói ngắn gọn rằng yêu cầu cần được chuyển sang tuyến phù hợp."
    )

class RequestRouter:
    """Choose the initial Lark AI handling path without invoking providers or tools."""

    def route(self, text: str, meta: dict, previous_route: str = "") -> RouteDecision:
        del meta
        message = str(text or "")
        if previous_route in _ROUTE_NAMES and _CONTINUATION_PATTERN.search(message):
            return self._decision(previous_route, "continue_previous_route")
        if _SKILL_INVENTORY_PATTERN.search(message):
            return self._decision(AGENT_TASK, "skill_inventory")
        if _ACTION_PATTERN.search(message) and _EXTERNAL_TARGET_PATTERN.search(message):
            return self._decision(AGENT_TASK, "external_action")
        if _KNOWLEDGE_PATTERN.search(message):
            return self._decision(INTERNAL_KNOWLEDGE, "internal_knowledge_terms")
        if _CREATIVE_PATTERN.search(message):
            return self._decision(CREATIVE_ANALYSIS, "creative_analysis_terms")
        return self._decision(FAST_CHAT, "default_fast_chat")

    @staticmethod
    def _decision(route: str, reason_code: str) -> RouteDecision:
        requires_tools, requires_permission_check, initial_status, confidence = _ROUTE_DECISIONS[route]
        return RouteDecision(
            route=route,
            reason_code=reason_code,
            requires_tools=requires_tools,
            requires_permission_check=requires_permission_check,
            initial_status=initial_status,
            confidence=confidence,
        )
