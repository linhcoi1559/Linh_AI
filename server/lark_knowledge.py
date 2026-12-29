"""Permission-aware, bounded retrieval for Lark internal-knowledge routes."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable


_MAX_FILE_BYTES = 1024 * 1024
_MAX_HITS = 6
_MAX_EXCERPT_CHARS = 1200
_ROLE_RANK = {"employee": 0, "admin": 1, "department_head": 2}
_ACCESS_KEYS = {"access", "access_departments", "access_roles"}
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
_HEADING_RE = re.compile(r"^\s*#\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class LarkPrincipal:
    user_id: str
    role: str
    department: str


class _UnknownPrincipal(LarkPrincipal):
    """Internal marker without widening LarkPrincipal's public three-field contract."""


@dataclass(frozen=True)
class KnowledgeHit:
    path: str
    title: str
    excerpt: str
    score: float


def _clean_scalar(value: str) -> str:
    value = str(value or "").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].strip()
    return value


def _list_value(value: str) -> list[str] | None:
    raw = str(value or "").strip()
    if not (raw.startswith("[") and raw.endswith("]")):
        return None
    raw = raw[1:-1].strip()
    if not raw:
        return []
    values = [_clean_scalar(item) for item in raw.split(",")]
    return values if all(values) else None


def _frontmatter(text: str) -> tuple[dict[str, object], str, bool]:
    """Parse access fields, reporting malformed present frontmatter separately."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text, True
    closing = next((index for index in range(1, len(lines)) if lines[index].strip() == "---"), None)
    if closing is None:
        return {}, "", False

    access: dict[str, object] = {}
    list_key = ""
    valid = True
    seen_keys: set[str] = set()
    for raw_line in lines[1:closing]:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("-") and list_key:
            item = _clean_scalar(stripped[1:])
            if item:
                access.setdefault(list_key, []).append(item)
            else:
                valid = False
            continue
        list_key = ""
        if ":" not in stripped:
            continue
        key, raw_value = stripped.split(":", 1)
        key = key.strip()
        if key not in _ACCESS_KEYS:
            continue
        if key in seen_keys:
            valid = False
        seen_keys.add(key)
        raw_value = raw_value.strip()
        if key == "access":
            access[key] = _clean_scalar(raw_value).casefold()
        else:
            parsed = _list_value(raw_value)
            access[key] = parsed
            if parsed is None:
                valid = False
            if not raw_value:
                access[key] = []
                list_key = key
    return access, "\n".join(lines[closing + 1:]).lstrip(), valid


def _terms(value: str) -> list[str]:
    return [match.group(0).casefold() for match in _WORD_RE.finditer(str(value or ""))]


def _title(body: str, path: Path) -> str:
    match = _HEADING_RE.search(body)
    return match.group(1).strip() if match else path.stem


def _permitted(access: dict[str, object], principal: LarkPrincipal, frontmatter_valid: bool = True) -> bool:
    if not frontmatter_valid:
        return False
    if "access" not in access:
        mode = "internal"
    else:
        mode = str(access.get("access") or "").strip().casefold()
    if mode == "internal":
        return True
    if isinstance(principal, _UnknownPrincipal):
        return False
    if mode == "department":
        raw_allowed = access.get("access_departments")
        if not isinstance(raw_allowed, list) or not raw_allowed or any(
            not str(item).strip() for item in raw_allowed
        ):
            return False
        allowed = {str(item).strip().casefold() for item in raw_allowed}
        return bool(principal.department) and principal.department.strip().casefold() in allowed
    if mode == "role":
        raw_required = access.get("access_roles")
        if not isinstance(raw_required, list) or not raw_required or any(
            not str(item).strip() for item in raw_required
        ):
            return False
        current = _ROLE_RANK.get(principal.role, _ROLE_RANK["employee"])
        required = [
            _ROLE_RANK[str(item).strip().casefold()]
            for item in raw_required
            if str(item).strip().casefold() in _ROLE_RANK
        ]
        return bool(required) and current >= min(required)
    return False


def _score(query_terms: Iterable[str], title: str, body: str) -> tuple[float, int]:
    title_terms = _terms(title)
    body_terms = _terms(body)
    body_folded = body.casefold()
    score = 0.0
    first = -1
    for term in query_terms:
        title_count = title_terms.count(term)
        body_count = body_terms.count(term)
        score += title_count * 10.0 + body_count * 1.0
        if first < 0 and body_count:
            first = body_folded.find(term)
    return score, first


def _excerpt(body: str, first_match: int) -> str:
    clean = body.strip()
    if len(clean) <= _MAX_EXCERPT_CHARS:
        return clean
    center = first_match if first_match >= 0 else 0
    start = max(0, center - (_MAX_EXCERPT_CHARS // 3))
    end = min(len(clean), start + _MAX_EXCERPT_CHARS)
    start = max(0, end - _MAX_EXCERPT_CHARS)
    excerpt = clean[start:end]
    if start:
        excerpt = "…" + excerpt[1:]
    if end < len(clean):
        excerpt = excerpt[:-1] + "…"
    return excerpt


def _hit_sort_key(hit: KnowledgeHit) -> tuple[float, str]:
    return (-hit.score, hit.path.casefold())


class _BoundedTopHits:
    """Keep only the deterministic best N hits while scanning the full vault."""

    def __init__(self, limit: int):
        self._limit = max(0, int(limit))
        self._hits: list[KnowledgeHit] = []

    def add(self, hit: KnowledgeHit) -> None:
        if self._limit <= 0:
            return
        self._hits.append(hit)
        self._hits.sort(key=_hit_sort_key)
        if len(self._hits) > self._limit:
            self._hits.pop()

    def values(self) -> list[KnowledgeHit]:
        return list(self._hits)

    def __len__(self) -> int:
        return len(self._hits)


class KnowledgeService:
    def principal(self, meta, settings) -> LarkPrincipal:
        meta = meta if isinstance(meta, dict) else {}
        settings = settings if isinstance(settings, dict) else {}
        user_id = str(
            meta.get("user_id") or meta.get("open_id") or meta.get("sender_id") or ""
        ).strip()
        members = (settings.get("lark_ai") or {}).get("members") or {}
        member = members.get(user_id) if isinstance(members, dict) else None
        if not isinstance(member, dict):
            return _UnknownPrincipal(user_id, "employee", "")
        role = str(member.get("role") or "employee").strip().casefold()
        if role not in _ROLE_RANK:
            role = "employee"
        department = str(member.get("department") or "").strip()
        return LarkPrincipal(user_id, role, department)

    def search(self, query, principal, vault_root, limit=6) -> list[KnowledgeHit]:
        if not isinstance(principal, LarkPrincipal):
            return []
        query_terms = list(dict.fromkeys(_terms(query)))
        if not query_terms:
            return []
        try:
            root = Path(vault_root).expanduser().resolve()
        except (OSError, TypeError, ValueError):
            return []
        if not root.is_dir():
            return []

        try:
            requested = int(limit)
        except (TypeError, ValueError):
            requested = _MAX_HITS
        requested = max(0, min(_MAX_HITS, requested))
        if requested == 0:
            return []
        top_hits = _BoundedTopHits(requested)
        for collection in ("wiki", "sources"):
            base = root / collection
            if not base.is_dir():
                continue
            try:
                candidates = sorted(base.rglob("*.md"), key=lambda item: item.as_posix().casefold())
            except OSError:
                continue
            for candidate in candidates:
                try:
                    resolved = candidate.resolve()
                    relative = resolved.relative_to(root).as_posix()
                    if resolved.stat().st_size > _MAX_FILE_BYTES:
                        continue
                    raw = resolved.read_bytes()
                    if len(raw) > _MAX_FILE_BYTES:
                        continue
                    text = raw.decode("utf-8", errors="replace")
                except (OSError, ValueError):
                    continue
                access, body, frontmatter_valid = _frontmatter(text)
                if not _permitted(access, principal, frontmatter_valid):
                    continue
                title = _title(body, resolved)
                score, first_match = _score(query_terms, title, body)
                if score <= 0:
                    continue
                top_hits.add(KnowledgeHit(
                    path=relative,
                    title=title,
                    excerpt=_excerpt(body, first_match),
                    score=score,
                ))

        return top_hits.values()

    def context(self, hits) -> str:
        blocks = []
        for hit in list(hits or [])[:_MAX_HITS]:
            if not isinstance(hit, KnowledgeHit):
                continue
            blocks.append(f"[[{hit.path}]]\nTiêu đề: {hit.title}\n{hit.excerpt[:_MAX_EXCERPT_CHARS]}")
        return "\n\n".join(blocks)
