"""
memory_saver.py - Module nhan dien va tu dong luu fact vao Brain Memory khi nguoi dung yeu cau ghi nho.
Hoat dong tren moi kenh: Lark (nhom & ca nhan), Zalo, Telegram, Web Dashboard.
"""
from __future__ import annotations

import json
import os
import re
import time
import unicodedata
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

_RE_MEM_TRIGGER = re.compile(
    r"^\s*(?:nova\s*,?\s*|javis\s*,?\s*|bot\s*,?\s*)?"
    r"(?:hãy\s+|hãy\s+giúp\s+anh\s+|giúp\s+anh\s+|anh\s+bảo\s+|cho\s+anh\s+)?"
    r"(?:ghi\s+nhớ|lưu\s+vào\s+bộ\s+nhớ|lưu\s+bộ\s+nhớ|nhớ\s+rằng|nhớ\s+cho\s+anh|lưu\s+lại\s+rằng|học\s+thuộc)\s*[:：,\-]?\s+(.+)$",
    re.IGNORECASE | re.DOTALL,
)

_RE_IS_QUESTION = re.compile(
    r"\b(?:có\s+nhớ|nhớ\s+không|nhớ\s+chưa|nhớ\s+được\s+không|nhớ\s+gì)\b|\?\s*$",
    re.IGNORECASE,
)


def _slugify(text: str) -> str:
    t = (text or "").strip().lower()
    t = t.replace("đ", "d").replace("Đ", "d")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^\w\s-]", "", t).strip()
    t = re.sub(r"[\s_]+", "-", t).strip("-")
    return t[:60] or "kien-thuc"


def is_memory_instruction(text: str) -> bool:
    """Kiem tra xem tin nhan co phai la lenh ghi nho truc tiep hay khong."""
    raw = str(text or "").strip()
    if len(raw) < 5:
        return False
    if _RE_IS_QUESTION.search(raw):
        return False
    return bool(_RE_MEM_TRIGGER.search(raw))


def extract_memory_content(text: str) -> str:
    """Trich xuat phan noi dung can ghi nho tu cau lenh."""
    raw = str(text or "").strip()
    m = _RE_MEM_TRIGGER.search(raw)
    if m:
        return m.group(1).strip()
    return raw


async def save_memory_instruction(
    brain_root: Path,
    text: str,
    ask_fn: Optional[Callable[..., Any]] = None,
) -> str:
    """Phan tich va luu vao brain_root/memory/facts va MEMORY.md."""
    content_raw = extract_memory_content(text)
    today_str = time.strftime("%Y-%m-%d")

    title = ""
    fact_body = content_raw
    fact_type = "user"
    tags = ["ghi-nho", "tu-dong"]

    # 1. Neu co ask_fn (LLM), yeu cau trich xuat thong tin chuan xac
    if ask_fn is not None:
        prompt = (
            f"Người dùng vừa gửi yêu cầu ghi nhớ:\n\"{content_raw}\"\n\n"
            "Hãy phân tích và trả về DUY NHẤT một chuỗi JSON hợp lệ theo định dạng:\n"
            "{\n"
            '  "title": "Tiêu đề ngắn gọn 3-7 từ (ví dụ: Thông tin Trang Nhung, Quy định chiết khấu)",\n'
            '  "fact": "Nội dung kiến thức cốt lõi, rõ ràng, chính xác, tự nhiên để sau này tra cứu",\n'
            '  "type": "user|preference|business|decision",\n'
            '  "tags": ["tag1", "tag2"]\n'
            "}\n"
            "Chỉ trả về JSON, không thêm lời dẫn."
        )
        try:
            res = await ask_fn(prompt)
            raw_out = str(res.get("text") if isinstance(res, dict) else res or "").strip()
            json_match = re.search(r"\{.*\}", raw_out, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(0))
                title = str(data.get("title") or "").strip()
                fact_body = str(data.get("fact") or content_raw).strip()
                fact_type = str(data.get("type") or "user").strip()
                tags = list(data.get("tags") or tags)
        except Exception:
            pass

    if not title:
        words = content_raw.split()
        title = " ".join(words[:5]) if len(words) > 5 else content_raw[:40]

    slug = _slugify(title)

    try:
        mem_dir = Path(brain_root) / "memory"
        facts_dir = mem_dir / "facts"
        facts_dir.mkdir(parents=True, exist_ok=True)
        idx_path = mem_dir / "MEMORY.md"

        idx_content = idx_path.read_text(encoding="utf-8") if idx_path.exists() else "# Bộ nhớ Javis - Index\n\n"

        fact_file = facts_dir / f"{slug}.md"
        if fact_file.exists():
            # Neu da co file cung slug, cap nhat noi dung
            pass

        tags_str = ", ".join(f'"{t}"' for t in tags)
        file_text = (
            f"---\n"
            f"type: {fact_type}\n"
            f"title: \"{title}\"\n"
            f"tags: [{tags_str}]\n"
            f"created: \"{today_str}\"\n"
            f"updated: \"{today_str}\"\n"
            f"provenance: user\n"
            f"origin: user-instruction\n"
            f"always_on: true\n"
            f"---\n\n"
            f"{fact_body}\n"
        )
        fact_file.write_text(file_text, encoding="utf-8")

        # Cap nhat MEMORY.md neu chua co
        fact_ref_pattern = f"facts/{slug}.md"
        new_line = f"- [{title}](facts/{slug}.md) - {fact_body[:100]}"
        if fact_ref_pattern not in idx_content:
            idx_content = idx_content.rstrip() + f"\n{new_line}\n"
            idx_path.write_text(idx_content, encoding="utf-8")

        return (
            "🧠 **ĐÃ LƯU VÀO BỘ NHỚ TOÀN CỤC!**\n\n"
            "Nova đã tạo bản ghi bộ nhớ mới:\n"
            f"• **Tiêu đề:** {title}\n"
            f"• **Nội dung:** {fact_body}\n"
            f"• **Vị trí lưu:** `memory/facts/{slug}.md`\n\n"
            "✅ Kiến thức này đã sẵn sàng và được đồng bộ cho tất cả các kênh (Lark, Zalo, Web)."
        )
    except Exception as exc:
        return f"⚠ Gặp lỗi khi lưu vào bộ nhớ: {exc}"
