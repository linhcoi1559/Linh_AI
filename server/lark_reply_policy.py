"""Lark group chat reply policy (Bộ phán xử hội thoại nhóm cho Lark)."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import chatbot_reply_policy
import chatbot_reply_policy_store

LARK_BOT_ID = "lark"
LARK_BOT_NAME = "Nova"

# Các từ khoá nhận diện ý định hỏi / cần hỗ trợ trong nhóm
_RE_QUESTION = re.compile(
    r"\b(?:sao|gì|gi|thế nào|the nao|làm sao|lam sao|ở đâu|o dau|bao nhiêu|bao nhieu|"
    r"chi phí|chi phi|báo cáo|bao cao|ads|meta|hướng dẫn|huong dan|giúp|giup|có ai|co ai|"
    r"kiểm tra|kiem tra|cho mình hỏi|cho minh hoi|lỗi|loi|hỏng|hong)\b|\?",
    re.IGNORECASE,
)

# Nhận diện lời dạy / chỉ thị huấn luyện
_RE_TEACH = re.compile(
    r"(?:nhớ|nho|từ nay|tu nay|lưu ý|luu y|quy tắc|quy tac|bài học|bai hoc)\s*[:：]?"
    r"|(?:khi nào|khi|neu|nếu).+(?:thì|thi)\s+(?:trả lời|tra loi|làm|lam|im|im lặng)",
    re.IGNORECASE,
)


def get_lark_bot_profile() -> chatbot_reply_policy.BotProfile:
    """Tạo BotProfile chuẩn cho Nova trên Lark."""
    cfg = {
        "id": LARK_BOT_ID,
        "name": LARK_BOT_NAME,
        "reply_policy": {
            "aliases": ["nova", "bot", "javis", "trợ lý", "tro ly"],
            "trainer_ids": [],
            "learning_enabled": True,
        },
    }
    return chatbot_reply_policy.BotProfile.from_bot(
        cfg,
        auto_aliases=["nova", "javis"],
        role_text="Trợ lý AI Nova của công ty, hỗ trợ quản lý vận hành, báo cáo Meta Ads, tự động hóa và tra cứu tài liệu.",
    )


def record_group_message(chat_id: str, sender_id: str, sender_name: str, text: str) -> None:
    """Lưu tin nhắn vào lịch sử trượt quan sát của nhóm."""
    raw_cid = chat_id.replace("lark:group:", "").replace("lark:private:", "")
    msg = chatbot_reply_policy.Message(
        ts=time.time(),
        sender_id=str(sender_id or "user"),
        name=str(sender_name or ""),
        is_bot=False,
        text=str(text or ""),
    )
    chatbot_reply_policy.push_message(LARK_BOT_ID, raw_cid, msg)


def is_teaching_instruction(text: str) -> bool:
    """Kiểm tra xem câu nói có mang hàm ý huấn luyện / dạy việc cho Nova không."""
    import memory_saver
    if memory_saver.is_memory_instruction(text):
        return True
    return bool(_RE_TEACH.search(str(text or "")))


async def execute_teaching(
    text: str,
    ask_fn: Callable[..., Any],
    brain_root: Optional[Path] = None,
) -> str:
    """Xử lý và lưu bài học / quy tắc mới cho Nova vào cả Brain Memory lẫn Lark Policy."""
    import memory_saver

    mem_result = ""
    if brain_root is not None:
        try:
            mem_result = await memory_saver.save_memory_instruction(brain_root, text, ask_fn)
        except Exception:
            pass

    prompt = (
        f"Người dùng vừa gửi chỉ thị huấn luyện cho bot:\n\"{text}\"\n\n"
        "Hãy rút gọn thành một quy tắc ứng xử ngắn gọn (1 câu), rõ ràng, mang tính quy định cho bot.\n"
        "Ví dụ: 'Khi khách hỏi về X thì hướng dẫn Y và không cam kết Z'.\n"
        "Chỉ trả về duy nhất câu quy tắc, không thêm lời dẫn."
    )
    rule = ""
    try:
        res = await ask_fn(prompt)
        rule = str(res.get("text") if isinstance(res, dict) else res or "").strip()
        rule = rule.strip("\"'")
        chatbot_reply_policy_store.add_lesson(LARK_BOT_ID, rule, time.time())
    except Exception:
        pass

    if mem_result:
        return mem_result

    if rule:
        return (
            "🎓 **ĐÃ GHI NHẬN BÀI HỌC MỚI!**\n\n"
            f"Nova đã cập nhật quy tắc vào bộ nhớ ứng xử:\n"
            f"• *{rule}*"
        )
    return "✅ Đã ghi nhận chỉ thị của bạn vào hệ thống."


async def should_reply_unmentioned(
    chat_id: str,
    sender_id: str,
    sender_name: str,
    text: str,
    ask_fn: Callable[..., Any],
) -> Tuple[bool, str]:
    """Phán xử xem tin nhắn không tag bot có đáng để Nova lên tiếng không."""
    raw = str(text or "").strip()
    
    # 1. Bộ lọc nhanh
    if len(raw) < 5:
        return False, "too_short"
    if raw.startswith(("/", "#", "!", "http", "www")):
        return False, "command_or_url"
    
    # Nếu không có dấu hiệu câu hỏi hay từ khoá nghiệp vụ thì giữ im lặng
    if not _RE_QUESTION.search(raw):
        return False, "no_question_signal"

    # 2. Lấy 5 tin nhắn gần nhất làm ngữ cảnh
    raw_cid = chat_id.replace("lark:group:", "").replace("lark:private:", "")
    window = chatbot_reply_policy.window_of(LARK_BOT_ID, raw_cid, time.time())
    context_lines = []
    for msg in window[-5:]:
        context_lines.append(f"- {msg.sender_id}: {msg.text}")
    ctx_text = "\n".join(context_lines) or f"- {sender_id}: {raw}"

    # 3. Chạy đánh giá nhẹ bằng mô hình phán xử
    judge_prompt = (
        "Bạn là bộ phán xử quyết định xem trợ lý AI Nova có nên tự động lên tiếng trong nhóm hay không.\n"
        "Quy tắc vàng:\n"
        "- Trả lời 'reply' NẾU câu nói là một câu hỏi nhờ vả, hỏi số liệu, hỏi báo cáo ads, kỹ thuật, hoặc quy trình mà cần trợ lý giải đáp.\n"
        "- Trả lời 'silent' NẾU đây là các thành viên đang nói chuyện riêng với nhau, chào hỏi xã giao, đùa vui, hoặc thảo luận nội bộ không cần bot can thiệp.\n\n"
        f"Ngữ cảnh gần đây trong nhóm:\n{ctx_text}\n\n"
        f"Tin nhắn mới nhất của {sender_id}: \"{raw}\"\n\n"
        "Chỉ trả về đúng một từ duy nhất: 'reply' hoặc 'silent'."
    )
    try:
        verdict_raw = await ask_fn(judge_prompt)
        verdict = str(verdict_raw.get("text") if isinstance(verdict_raw, dict) else verdict_raw or "").strip().lower()
        if "reply" in verdict:
            return True, "judge_approved"
        return False, "judge_silent"
    except Exception:
        # Nếu model phán xử lỗi thì an toàn nhất là giữ im lặng
        return False, "judge_error_fallback_silent"
