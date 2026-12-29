#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
zalo_group_mention_monitor.py
Giám sát tin nhắn tag/nhắc tên Sếp Nguyễn Hải Nam trong các nhóm Zalo công việc.
Nếu quá 5 phút mà Sếp Nam chưa phản hồi trong nhóm, Trợ lý Tracky Nguyen
sẽ chủ động gửi tin nhắn riêng tới Zalo cá nhân của Sếp Nam (4834742474070640013)
kèm tóm tắt nội dung để thông báo và nhắc việc.
"""

import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import json
import time
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

STATE_DIR = Path(r"C:/Users/Admin/Desktop/Nova\system\memory")
STATE_FILE = STATE_DIR / "zalo_group_mention_state.json"
CHATBOT_LOG_FILE = Path(r"C:/Users/Admin/Desktop/Nova\server\chatbot-logs\bot_c2228d321e.jsonl")
CUSTOMER_DB_PATH = Path(r"C:/Users/Admin/Desktop/Nova\server\customer_conversations.sqlite3")

TARGET_ZALO_CHAT_ID = "4834742474070640013"  # Sếp Nguyễn Hải Nam
ZALO_CONNECTOR_HOME = r"C:/Users/Admin/Desktop/Nova\server\connector-home\zalo-nguyen-hai-nam-5d4283"
ZALO_CLI_ENTRY = r"C:/Users/Admin/Desktop/Nova\server\tools\javis-zalo\node_modules\javis-zalo\src\index.js"

DELAY_SECONDS = 300       # 5 phút
MAX_AGE_SECONDS = 7200    # Chỉ quét tin trong vòng 2 giờ gần nhất
SNOOZE_GROUP_SECONDS = 900 # Tối thiểu 15 phút giữa 2 lần nhắc cùng một nhóm nếu chưa xử lý

MENTION_PATTERN = re.compile(
    r"(@Nguyễn\s+Hải\s+Nam|@nguyen\s+hai\s+nam|@Nam\b|@sếp\s+Nam|@sep\s+nam|@sếp\b|@sep\b)",
    re.IGNORECASE
)


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_run": 0, "processed_events": {}, "group_last_notified": {}}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def get_group_title(chat_id: str) -> str:
    """Tra cứu tên hiển thị của nhóm từ database customer_conversations."""
    if not CUSTOMER_DB_PATH.exists():
        return "nhóm công việc"
    try:
        conn = sqlite3.connect(CUSTOMER_DB_PATH)
        c = conn.cursor()
        c.execute(
            "SELECT title FROM conversations WHERE external_chat_id = ? AND channel_account_id = 'zalo_personal:e16bf69441fa' LIMIT 1",
            (chat_id,)
        )
        row = c.fetchone()
        conn.close()
        if row and row[0]:
            return str(row[0]).strip()
    except Exception:
        pass
    return "nhóm công việc"


def check_owner_replied_in_group(chat_id: str, after_ts: float) -> bool:
    """Kiểm tra xem Sếp Nam đã nhắn vào nhóm này sau thời điểm mention chưa."""
    if not CUSTOMER_DB_PATH.exists():
        return False
    try:
        conn = sqlite3.connect(CUSTOMER_DB_PATH)
        c = conn.cursor()
        # Sếp Nam gửi tin từ app/web Zalo sẽ mang sender_type = 'human' hoặc sender_name chứa 'Nguyễn Hải Nam'
        c.execute(
            """
            SELECT count(*) FROM messages m
            JOIN conversations c ON m.conversation_id = c.id
            WHERE c.external_chat_id = ?
              AND c.channel_account_id = 'zalo_personal:e16bf69441fa'
              AND m.created_at > ?
              AND (m.sender_type = 'human' OR m.sender_name LIKE '%Nguyễn Hải Nam%')
            """,
            (chat_id, after_ts)
        )
        row = c.fetchone()
        conn.close()
        return bool(row and row[0] > 0)
    except Exception:
        return False


def scan_group_mentions(now: float) -> List[dict]:
    """Quét nhật ký bot để tìm các sự kiện tag tên Sếp Nam trong nhóm."""
    if not CHATBOT_LOG_FILE.exists():
        return []

    events = []
    cutoff_ts = now - MAX_AGE_SECONDS

    try:
        with open(CHATBOT_LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except Exception:
                    continue

                if data.get("chat_type") != "group":
                    continue

                ts = float(data.get("ts", 0))
                if ts < cutoff_ts:
                    continue

                hoi = str(data.get("hoi", "")).strip()
                # Kiểm tra xem có phải sự kiện hệ thống (vào nhóm, rời nhóm) không
                if hoi.startswith("[Sự kiện") or hoi.startswith("[Tin nhắn"):
                    continue

                # Kiểm tra có tag/nhắc Sếp Nam
                if MENTION_PATTERN.search(hoi):
                    chat_id = str(data.get("chat_id", "")).strip()
                    user_name = str(data.get("user_name", "")).strip() or "Nhân sự"
                    
                    # Bỏ qua nếu chính Sếp Nam nhắn
                    if "Nguyễn Hải Nam" in user_name:
                        continue

                    event_key = f"{chat_id}_{int(ts)}"
                    events.append({
                        "key": event_key,
                        "chat_id": chat_id,
                        "user_name": user_name,
                        "text": hoi,
                        "ts": ts
                    })
    except Exception as e:
        print(f"[WARN] Lỗi khi đọc chatbot log: {e}", file=sys.stderr)

    return events


def format_nudge_message(group_title: str, user_name: str, raw_text: str) -> str:
    """Tạo tin nhắn nhắc việc theo đúng văn phong Tracky Nguyen trên Zalo."""
    # Làm sạch nội dung tin nhắn, bỏ bớt tag thừa
    clean_text = MENTION_PATTERN.sub("", raw_text).strip()
    clean_text = re.sub(r"\s+", " ", clean_text)
    if len(clean_text) > 180:
        clean_text = clean_text[:177] + "..."

    lines = [
        f"Dạ sếp Nam ơi, bên nhóm {group_title} bạn {user_name} vừa nhắn nhờ sếp việc này hơn 5 phút trước mà chưa thấy sếp phản hồi ạ:",
        "",
        f'"{clean_text}"',
        "",
        "Em tóm tắt báo nhanh để sếp nắm được và vào kiểm tra nhé ạ."
    ]

    msg = "\n".join(lines)
    # Tuân thủ nghiêm ngặt chuẩn giao tiếp: không em dash, không dấu chấm than, không markdown sao
    msg = msg.replace("—", "-").replace("–", "-").replace("!", "").replace("**", "")
    return msg


def send_zalo_message(text: str) -> Tuple[bool, str]:
    """Gửi tin nhắn riêng qua Zalo CLI từ Tracky Nguyen tới Sếp Nam."""
    if not os.path.exists(ZALO_CLI_ENTRY):
        return False, f"Không tìm thấy Zalo CLI tại {ZALO_CLI_ENTRY}"

    env = os.environ.copy()
    env["HOME"] = ZALO_CONNECTOR_HOME
    env["USERPROFILE"] = ZALO_CONNECTOR_HOME

    cmd = [
        "node",
        ZALO_CLI_ENTRY,
        "msg",
        "send",
        "-t", "0",
        "--md",
        TARGET_ZALO_CHAT_ID,
        text
    ]

    try:
        res = subprocess.run(cmd, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=25)
        if res.returncode == 0:
            return True, res.stdout
        return False, f"Exit {res.returncode}: {res.stderr or res.stdout}"
    except Exception as e:
        return False, str(e)


def run_monitor(dry_run: bool = False, force: bool = False) -> dict:
    now = time.time()
    state = load_state()
    processed_events = state.get("processed_events", {})
    group_last_notified = state.get("group_last_notified", {})

    events = scan_group_mentions(now)
    notifications_sent = 0
    resolved_by_replies = 0

    results = []

    for ev in events:
        key = ev["key"]
        chat_id = ev["chat_id"]
        mention_ts = ev["ts"]
        user_name = ev["user_name"]
        text = ev["text"]

        # 1. Kiểm tra trạng thái đã xử lý trước đó
        prev_status = processed_events.get(key, {}).get("status")
        if prev_status in ["notified", "resolved_by_reply"]:
            continue

        # 2. Kiểm tra xem sếp đã phản hồi trong nhóm chưa
        if check_owner_replied_in_group(chat_id, mention_ts):
            processed_events[key] = {
                "chat_id": chat_id,
                "ts": mention_ts,
                "status": "resolved_by_reply",
                "resolved_at": now
            }
            resolved_by_replies += 1
            continue

        # 3. Kiểm tra độ trễ 5 phút (300 giây)
        elapsed = now - mention_ts
        if not force and elapsed < DELAY_SECONDS:
            # Chưa đủ 5 phút, tiếp tục chờ
            processed_events[key] = {
                "chat_id": chat_id,
                "ts": mention_ts,
                "status": "waiting",
                "elapsed": round(elapsed, 1)
            }
            continue

        # 4. Kiểm tra giới hạn tần suất nhắc của cùng nhóm (chống dồn dập trong 15 phút)
        last_notified_group_ts = float(group_last_notified.get(chat_id, 0))
        if not force and (now - last_notified_group_ts) < SNOOZE_GROUP_SECONDS:
            # Đã có cảnh báo nhóm này gần đây, đánh dấu chờ
            continue

        # 5. Đủ điều kiện gửi tin nhắn riêng thúc giục Sếp Nam!
        group_title = get_group_title(chat_id)
        nudge_msg = format_nudge_message(group_title, user_name, text)

        if dry_run:
            print(f"[DRY-RUN] Sẽ gửi tin riêng thúc giục tới Sếp Nam ({TARGET_ZALO_CHAT_ID}):")
            print(nudge_msg)
            print("-" * 50)
            ok = True
        else:
            ok, err = send_zalo_message(nudge_msg)
            if ok:
                print(f"[SUCCESS] Đã gửi tin riêng nhắc việc Sếp Nam cho sự kiện {key}")
            else:
                print(f"[ERROR] Gửi tin riêng Zalo thất bại: {err}", file=sys.stderr)

        if ok:
            notifications_sent += 1
            group_last_notified[chat_id] = now
            processed_events[key] = {
                "chat_id": chat_id,
                "group_title": group_title,
                "user_name": user_name,
                "ts": mention_ts,
                "status": "notified",
                "notified_at": now,
                "text": text[:100]
            }
            results.append({
                "key": key,
                "group_title": group_title,
                "user_name": user_name,
                "elapsed_minutes": round(elapsed / 60, 1)
            })

    # Dọn dẹp các sự kiện cũ hơn 24h trong state
    clean_cutoff = now - 86400
    cleaned_events = {
        k: v for k, v in processed_events.items()
        if float(v.get("ts", 0)) > clean_cutoff
    }

    if not dry_run:
        state["last_run"] = now
        state["processed_events"] = cleaned_events
        state["group_last_notified"] = group_last_notified
        save_state(state)

    return {
        "timestamp": now,
        "total_scanned_events": len(events),
        "notifications_sent": notifications_sent,
        "resolved_by_replies": resolved_by_replies,
        "details": results,
        "dry_run": dry_run
    }


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    force = "--force" in sys.argv
    res = run_monitor(dry_run=dry, force=force)
    print("\nKết quả giám sát tag nhóm:")
    print(json.dumps(res, indent=2, ensure_ascii=False))
