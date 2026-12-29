"""Lark thread summarization and learning contracts (on-demand thread learning)."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import unicodedata

# Regex nhận diện các lệnh thread
RE_SUMMARY = re.compile(
    r"(?:tóm tắt|tom tat).*?(?:thread|chủ đề|chu de|cuộc trò chuyện|cuoc tro chuyen|đoạn chat|doan chat|cuộc thảo luận|cuoc thao luan|thảo luận|thao luan)",
    re.IGNORECASE,
)
RE_LEARN = re.compile(
    r"(?:học|hoc).*?(?:thread|chủ đề|chu de|cuộc trò chuyện|cuoc tro chuyen|đoạn chat|doan chat|cuộc thảo luận|cuoc thao luan|thảo luận|thao luan)",
    re.IGNORECASE,
)
RE_CONFIRM = re.compile(
    r"(?:xác nhận|xac nhan)\s+(?:lưu|luu|học|hoc)",
    re.IGNORECASE,
)

PROPOSAL_TTL_SECONDS = 1800.0  # 30 phút


@dataclass
class ThreadProposal:
    chat_id: str
    thread_id: str
    requester_id: str
    created_at: float
    summary: str
    facts: List[dict]  # [{"title": str, "content": str, "tags": list}]
    source_count: int = 0


# Bộ nhớ tạm lưu các đề xuất học đang chờ xác nhận
_PENDING_PROPOSALS: Dict[str, ThreadProposal] = {}


def is_summary_command(text: str) -> bool:
    return bool(RE_SUMMARY.search(str(text or "")))


def is_learn_command(text: str) -> bool:
    return bool(RE_LEARN.search(str(text or "")))


def is_confirm_save_command(text: str) -> bool:
    return bool(RE_CONFIRM.search(str(text or "")))


def _clean_text(text: str) -> str:
    t = str(text or "").strip()
    return re.sub(r"\s+", " ", t)


def _slugify(text: str) -> str:
    t = (text or "").strip().lower()
    t = unicodedata.normalize("NFKD", t)
    t = re.sub(r"[^\w\s-]", "", t).strip()
    t = re.sub(r"[\s_]+", "-", t).strip("-")
    return t[:60] or "kien-thuc"


async def fetch_thread_messages(
    client: Any,
    chat_id: str,
    thread_id: str = "",
    limit: int = 40,
) -> List[dict]:
    """Lấy danh sách tin nhắn từ Lark API hoặc fallback sang bộ đệm quan sát."""
    messages: List[dict] = []
    
    # 1. Thử lấy từ Lark API nếu có client
    if client is not None:
        try:
            from lark_oapi.api.im.v1 import ListMessageRequest
            cid = chat_id.replace("lark:group:", "").replace("lark:private:", "")
            req = (
                ListMessageRequest.builder()
                .container_id_type("chat")
                .container_id(cid)
                .page_size(min(limit, 50))
                .sort_type("ByCreateTimeDesc")
                .build()
            )
            resp = await asyncio.to_thread(client.im.v1.message.list, req)
            if resp.success():
                items = getattr(resp.data, "items", []) or []
                # Đảo ngược lại theo thứ tự thời gian (cũ -> mới)
                for item in reversed(items):
                    msg_id = getattr(item, "message_id", "")
                    body = getattr(item, "body", None)
                    content_raw = getattr(body, "content", "") if body else ""
                    msg_type = getattr(item, "msg_type", "")
                    sender = getattr(item, "sender", None)
                    sender_id = getattr(sender, "id", "") if sender else ""
                    
                    text_val = ""
                    if msg_type == "text":
                        try:
                            text_val = json.loads(content_raw).get("text", "")
                        except Exception:
                            text_val = content_raw
                    elif msg_type == "post":
                        text_val = content_raw
                    
                    if text_val and not text_val.startswith(("/", "📊")):
                        messages.append({
                            "message_id": msg_id,
                            "sender_id": sender_id,
                            "text": _clean_text(text_val),
                            "create_time": float(getattr(item, "create_time", 0) or 0) / 1000.0,
                        })
        except Exception:
            pass

    # 2. Fallback sang bộ nhớ trượt của Javis nếu không lấy được qua API
    if not messages:
        try:
            import chatbot_reply_policy
            raw_cid = chat_id
            for pref in ("lark:group:", "lark:private:", "lark:"):
                if raw_cid.startswith(pref):
                    raw_cid = raw_cid[len(pref):]
                    break
            recent = chatbot_reply_policy.window_of("lark", raw_cid, time.time())
            for msg in recent:
                if msg.text and not msg.text.startswith(("/", "📊")):
                    messages.append({
                        "message_id": "",
                        "sender_id": msg.sender_id,
                        "text": _clean_text(msg.text),
                        "create_time": msg.ts,
                    })
        except Exception:
            pass

    return messages[-limit:]


def format_context_for_ai(messages: List[dict]) -> str:
    lines = []
    for idx, m in enumerate(messages, 1):
        sender = m.get("sender_id", "Thành viên")
        text = m.get("text", "")
        lines.append(f"{idx}. {sender}: {text}")
    return "\n".join(lines)


async def execute_thread_summary(
    client: Any,
    chat_id: str,
    thread_id: str,
    ask_fn: Callable[..., Any],
) -> str:
    """Tóm tắt nội dung thảo luận gần đây trong nhóm."""
    msgs = await fetch_thread_messages(client, chat_id, thread_id, limit=30)
    if not msgs:
        return (
            "📌 **Tóm tắt thảo luận nhóm**\n\n"
            "Chưa ghi nhận đủ tin nhắn thảo luận gần đây trong nhóm để tóm tắt."
        )

    ctx = format_context_for_ai(msgs)
    prompt = (
        "Dưới đây là đoạn hội thoại thảo luận gần nhất trong nhóm:\n\n"
        f"{ctx}\n\n"
        "Hãy đóng vai trợ lý điều hành Javis. Tóm tắt ngắn gọn cuộc thảo luận trên:\n"
        "- Các vấn đề chính được nêu ra.\n"
        "- Kết luận hoặc quyết định đã thống nhất.\n"
        "- Các đầu việc cần làm tiếp theo (nếu có).\n"
        "Trình bày rõ ràng, gạch đầu dòng, súc tích và dễ đọc."
    )
    try:
        res = await ask_fn(prompt)
        text = str(res.get("text") if isinstance(res, dict) else res or "").strip()
        return f"📋 **TÓM TẮT CUỘC THẢO LUẬN GẦN ĐÂY**\n\n{text}"
    except Exception as e:
        return f"⚠ Không thể tóm tắt lúc này: {e}"


async def execute_thread_learn(
    client: Any,
    chat_id: str,
    thread_id: str,
    requester_id: str,
    ask_fn: Callable[..., Any],
) -> str:
    """Đọc thảo luận và trích xuất kiến thức/quy tắc mới để đề xuất học."""
    msgs = await fetch_thread_messages(client, chat_id, thread_id, limit=30)
    if not msgs:
        return (
            "🧠 **Tự học từ nhóm thảo luận**\n\n"
            "Chưa có đủ dữ liệu trao đổi gần đây trong nhóm để trích xuất bài học."
        )

    ctx = format_context_for_ai(msgs)
    prompt = (
        "Dưới đây là đoạn trao đổi công việc trong nhóm:\n\n"
        f"{ctx}\n\n"
        "Hãy phân tích và trích xuất các KIẾN THỨC, QUY ĐỊNH, KINH NGHIỆM hoặc SỰ THẬT QUAN TRỌNG (Facts) "
        "được chốt trong đoạn chat trên để nạp vào bộ nhớ trợ lý AI.\n\n"
        "Yêu cầu trả về DUY NHẤT một chuỗi JSON hợp lệ theo cấu trúc sau, không kèm lời dẫn:\n"
        "{\n"
        '  "summary": "Tóm tắt 1 câu ngắn về nội dung đã học",\n'
        '  "facts": [\n'
        '    {"title": "Tiêu đề ngắn", "content": "Nội dung chi tiết của quy tắc hoặc kiến thức", "tags": ["tag1"]}\n'
        "  ]\n"
        "}"
    )
    try:
        res = await ask_fn(prompt)
        raw_out = str(res.get("text") if isinstance(res, dict) else res or "").strip()
        # Tìm khối JSON
        json_match = re.search(r"\{.*\}", raw_out, re.DOTALL)
        if not json_match:
            return "⚠ Không trích xuất được kiến thức có cấu trúc từ đoạn chat này."
        
        data = json.loads(json_match.group(0))
        summary = str(data.get("summary") or "Kiến thức từ thảo luận nhóm")
        facts = list(data.get("facts") or [])
        
        if not facts:
            return "💡 Không phát hiện quy định hoặc kiến thức mới nào cần lưu trong đoạn chat này."

        # Lưu bản đề xuất pending
        prop_key = f"{chat_id}:{thread_id or 'default'}"
        proposal = ThreadProposal(
            chat_id=chat_id,
            thread_id=thread_id or "default",
            requester_id=requester_id,
            created_at=time.time(),
            summary=summary,
            facts=facts,
            source_count=len(msgs),
        )
        _PENDING_PROPOSALS[prop_key] = proposal

        # Định dạng thẻ đề xuất
        lines = [
            "🧠 **ĐỀ XUẤT HỌC KIẾN THỨC MỚI TỪ NHÓM**",
            f"📝 *{summary}*",
            "",
            "---",
            "",
            "**Các điểm kiến thức đề xuất lưu vào Bộ nhớ (Memory):**",
        ]
        for idx, f in enumerate(facts, 1):
            lines.append(f"• **{f.get('title')}:** {f.get('content')}")
        
        lines.extend([
            "",
            "---",
            "",
            "👉 Hãy gõ **`@Nova xác nhận lưu`** để chính thức nạp các kiến thức này vào Brain.",
        ])
        return "\n".join(lines)
    except Exception as e:
        return f"⚠ Lỗi trong quá trình phân tích học hỏi: {e}"


def confirm_save_proposal(
    chat_id: str,
    thread_id: str,
    requester_id: str,
    brain_root: Path,
) -> str:
    """Xác nhận lưu proposal vào Brain Memory."""
    prop_key = f"{chat_id}:{thread_id or 'default'}"
    proposal = _PENDING_PROPOSALS.get(prop_key)
    
    # Thử tìm theo chat_id nếu thread_id rỗng
    if not proposal:
        for k, p in _PENDING_PROPOSALS.items():
            if p.chat_id == chat_id and (time.time() - p.created_at) < PROPOSAL_TTL_SECONDS:
                proposal = p
                prop_key = k
                break

    if not proposal:
        return "⚠ Không tìm thấy bản đề xuất học nào đang chờ, hoặc bản đề xuất đã hết hạn (quá 30 phút)."

    if time.time() - proposal.created_at > PROPOSAL_TTL_SECONDS:
        _PENDING_PROPOSALS.pop(prop_key, None)
        return "⚠ Bản đề xuất học đã hết hạn (quá 30 phút). Vui lòng yêu cầu học lại."

    # Ghi các facts vào Memory
    saved_count = 0
    try:
        mem_dir = brain_root / "memory"
        facts_dir = mem_dir / "facts"
        facts_dir.mkdir(parents=True, exist_ok=True)
        idx_path = mem_dir / "MEMORY.md"

        idx_content = idx_path.read_text(encoding="utf-8") if idx_path.exists() else "# Memory\n\n"

        today_str = time.strftime("%Y-%m-%d")
        for f in proposal.facts:
            title = str(f.get("title") or "Kiến thức").strip()
            content = str(f.get("content") or "").strip()
            tags = f.get("tags") or ["lark", "group-learning"]
            slug = _slugify(title)
            
            fact_file = facts_dir / f"{slug}.md"
            if fact_file.exists():
                slug = f"{slug}-{uuid.uuid4().hex[:4]}"
                fact_file = facts_dir / f"{slug}.md"

            tags_str = ", ".join(f'"{t}"' for t in tags)
            fact_body = (
                f"---\n"
                f"type: fact\n"
                f"title: \"{title}\"\n"
                f"tags: [{tags_str}]\n"
                f"created: \"{today_str}\"\n"
                f"source: \"lark-group-discussion\"\n"
                f"---\n\n"
                f"{content}\n"
            )
            fact_file.write_text(fact_body, encoding="utf-8")

            # Cập nhật MEMORY.md
            fact_ref = f"- [{title}](facts/{slug}.md) - {content[:80]}"
            if f"facts/{slug}.md" not in idx_content:
                idx_content = idx_content.rstrip() + f"\n{fact_ref}\n"
            saved_count += 1

        idx_path.write_text(idx_content, encoding="utf-8")
        _PENDING_PROPOSALS.pop(prop_key, None)
        return (
            f"✅ **ĐÃ LƯU THÀNH CÔNG VÀO BỘ NHỚ!**\n\n"
            f"Đã nạp **{saved_count}** kiến thức mới từ nhóm vào **Memory** của Nova.\n"
            f"Nova sẽ áp dụng các kiến thức này vào những câu hỏi và tác vụ kế tiếp."
        )
    except Exception as e:
        return f"⚠ Gặp lỗi khi lưu vào Brain: {e}"
