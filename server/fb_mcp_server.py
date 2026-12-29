"""
MCP Server chuẩn JSON-RPC (stdio) điều khiển tài khoản Facebook & Messenger cá nhân đã đăng nhập trên Chrome.
Cung cấp đầy đủ bộ công cụ tương đương 100% với Zalo:
- fb_status: Kiểm tra tài khoản Facebook đang đăng nhập
- fb_get_messages: Quét tin nhắn mới trên Facebook Messenger (hỗ trợ cursor chống trùng)
- fb_send_message: Gửi tin nhắn văn bản tự nhiên trên Facebook Messenger
- fb_react_message: Thả cảm xúc (heart, haha, like, wow, sad, angry) trực tiếp lên bong bóng tin nhắn của người khác
- fb_send_mention: Gửi tin nhắn có tag tên thật (@mention hiện chữ xanh/đậm thật) trong nhóm Messenger
- fb_mark_read: Đánh dấu cursor tin nhắn Messenger đã đọc/xử lý
- fb_read_post: Đọc nội dung bài viết và bình luận trên Facebook
- fb_comment_post: Thả cảm xúc và đăng bình luận mới vào bài viết
- fb_reply_comment: Trả lời trực tiếp vào bình luận của một người cụ thể
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import fb_browser_seeder as fbs

SKILL_SCRIPT = SERVER_DIR.parent / "brains" / "Brain Default" / "skills" / "fb-auto-commenter" / "fb_action.py"


TOOLS = [
    {
        "name": "fb_status",
        "description": "Kiểm tra trạng thái đăng nhập và tên tài khoản Facebook hiện tại trên trình duyệt tự động.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "fb_check_inbox",
        "description": "Quét danh sách các cuộc trò chuyện gần nhất trong hộp thư Facebook Messenger.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thread": {"type": "string", "description": "Tuỳ chọn: truyền threadId hoặc tên để đọc chi tiết tin nhắn của hội thoại đó"},
            },
        },
    },
    {
        "name": "fb_get_messages",
        "description": "Quét tin nhắn mới chưa đọc trên Facebook Messenger (tương đương zalo_get_messages). Trả về danh sách new_messages, recent_history và cursor.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thread": {"type": "string", "description": "Tên người dùng hoặc threadId Messenger (mặc định quét cuộc trò chuyện Văn Linh 1973133523371567)"},
            },
        },
    },
    {
        "name": "fb_send_message",
        "description": "Gửi tin nhắn văn bản siêu tốc trên Facebook Messenger (tự động thả cảm xúc nếu truyền reaction và tự động đánh dấu đã đọc).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Tên hiển thị, threadId hoặc URL cuộc trò chuyện Messenger (vd 'Văn Linh' hoặc '1973133523371567')"},
                "text": {"type": "string", "description": "Nội dung tin nhắn cần gửi (không nhồi emoji lòe loẹt giả tạo)"},
                "reaction": {"type": "string", "description": "Tuỳ chọn: thả cảm xúc (heart, haha, like, wow, sad, angry) lên tin nhắn mới nhất ngay trước khi gửi"},
            },
            "required": ["target", "text"],
        },
    },
    {
        "name": "fb_react_message",
        "description": "Thả biểu tượng cảm xúc (heart, haha, like, wow, sad, angry) trực tiếp lên góc bong bóng tin nhắn của người khác trên Facebook Messenger (tương đương zalo_react_message).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Tên người nhận hoặc threadId Messenger (vd 'Văn Linh' hoặc '1973133523371567')"},
                "message": {"type": "string", "description": "Nội dung tin nhắn cần thả cảm xúc hoặc 'last' để thả vào tin nhắn mới nhất của đối phương"},
                "reaction": {
                    "type": "string",
                    "enum": ["heart", "haha", "like", "wow", "sad", "angry"],
                    "description": "Biểu cảm cần thả lên tin nhắn (heart, haha, like, wow, sad, angry)",
                },
            },
            "required": ["target", "reaction"],
        },
    },
    {
        "name": "fb_send_mention",
        "description": "Gửi tin nhắn trong nhóm Facebook Messenger có TAG TÊN (@mention hiện thẻ thật, tự động thả cảm xúc nếu truyền reaction và tự động đánh dấu đã đọc).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Tên nhóm hoặc threadId nhóm Messenger"},
                "mention_user": {"type": "string", "description": "Tên hiển thị của thành viên cần tag (@mention)"},
                "text": {"type": "string", "description": "Nội dung tin nhắn trả lời"},
                "reaction": {"type": "string", "description": "Tuỳ chọn: thả cảm xúc (heart, haha, like, wow, sad, angry) lên tin nhắn mới nhất ngay trước khi gửi"},
            },
            "required": ["target", "mention_user", "text"],
        },
    },
    {
        "name": "fb_mark_read",
        "description": "Đánh dấu cursor tin nhắn Facebook Messenger đã xử lý để vòng lặp không trả lời trùng lặp (tương đương zalo_mark_read).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cursor": {"type": "string", "description": "Mã cursor lấy từ kết quả fb_get_messages"},
            },
            "required": ["cursor"],
        },
    },
    {
        "name": "fb_read_post",
        "description": "Đọc nội dung bài viết và danh sách bình luận trên một đường link Facebook.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Đường link bài viết Facebook"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "fb_comment_post",
        "description": "Thả cảm xúc (Like/Love) và đăng bình luận mới vào bài viết Facebook bằng tài khoản Nguyễn Nam.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Đường link bài viết Facebook"},
                "comment": {"type": "string", "description": "Nội dung bình luận muốn đăng"},
                "reaction": {"type": "string", "description": "LIKE hoặc LOVE (mặc định LIKE)"},
            },
            "required": ["url", "comment"],
        },
    },
    {
        "name": "fb_reply_comment",
        "description": "Trả lời (reply) trực tiếp vào dưới bình luận của một người cụ thể trong bài viết Facebook.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Đường link bài viết Facebook"},
                "reply_to": {"type": "string", "description": "Tên hiển thị của người bình luận cần trả lời"},
                "comment": {"type": "string", "description": "Nội dung phản hồi"},
            },
            "required": ["url", "reply_to", "comment"],
        },
    },
]


async def _run_script(*cli_args: str) -> dict:
    proc = await asyncio.create_subprocess_exec(
        sys.executable, str(SKILL_SCRIPT), *cli_args,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    out, err = await proc.communicate()
    txt = out.decode("utf-8", errors="replace").strip() or err.decode("utf-8", errors="replace").strip()
    return {"content": [{"type": "text", "text": txt}]}


async def handle_call_tool(name: str, arguments: dict) -> dict:
    if name == "fb_status":
        logged = fbs.check_is_logged_in()
        res = {
            "ok": logged,
            "account": "Nguyễn Nam (ID: 61595125730797)" if logged else "Chưa đăng nhập",
            "profile_dir": str(fbs.PROFILE_DIR),
        }
        return {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]}

    if name == "fb_check_inbox":
        thread = str(arguments.get("thread") or "").strip()
        if thread:
            return await _run_script("--get-messages", "--thread", thread)
        return await _run_script("--inbox")

    if name == "fb_get_messages":
        thread = str(arguments.get("thread") or "all").strip()
        return await _run_script("--get-messages", "--thread", thread)

    if name == "fb_send_message":
        target = str(arguments.get("target") or "1973133523371567").strip()
        text = str(arguments.get("text") or "").strip()
        reaction = str(arguments.get("reaction") or "").strip()
        if reaction:
            return await _run_script("--msg-to", target, "--msg", text, "--reaction", reaction)
        return await _run_script("--msg-to", target, "--msg", text)

    if name == "fb_react_message":
        target = str(arguments.get("target") or "1973133523371567").strip()
        message = str(arguments.get("message") or "last").strip()
        reaction = str(arguments.get("reaction") or "heart").strip()
        return await _run_script("--msg-to", target, "--react-msg", message, "--reaction", reaction)

    if name == "fb_send_mention":
        target = str(arguments.get("target") or "").strip()
        mention_user = str(arguments.get("mention_user") or "").strip()
        text = str(arguments.get("text") or "").strip()
        reaction = str(arguments.get("reaction") or "").strip()
        if reaction:
            return await _run_script("--msg-to", target, "--mention-user", mention_user, "--msg", text, "--reaction", reaction)
        return await _run_script("--msg-to", target, "--mention-user", mention_user, "--msg", text)

    if name == "fb_mark_read":
        cursor = str(arguments.get("cursor") or "").strip()
        return await _run_script("--mark-read", cursor)

    if name == "fb_read_post":
        url = str(arguments.get("url") or "").strip()
        return await _run_script("--read", url)

    if name == "fb_comment_post":
        url = str(arguments.get("url") or "").strip()
        comment = str(arguments.get("comment") or "").strip()
        reaction = str(arguments.get("reaction") or "LIKE").strip()
        return await _run_script("--url", url, "--comment", comment, "--reaction", reaction)

    if name == "fb_reply_comment":
        url = str(arguments.get("url") or "").strip()
        reply_to = str(arguments.get("reply_to") or "").strip()
        comment = str(arguments.get("comment") or "").strip()
        return await _run_script("--url", url, "--reply-to", reply_to, "--comment", comment)

    return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}


async def main():
    loop = asyncio.get_running_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue

        method = msg.get("method")
        msg_id = msg.get("id")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "fb-personal-mcp", "version": "2.0.0"},
                },
            }
            print(json.dumps(resp, ensure_ascii=False), flush=True)
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"tools": TOOLS},
            }
            print(json.dumps(resp, ensure_ascii=False), flush=True)
        elif method == "tools/call":
            params = msg.get("params") or {}
            t_name = params.get("name", "")
            t_args = params.get("arguments") or {}
            res = await handle_call_tool(t_name, t_args)
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": res,
            }
            print(json.dumps(resp, ensure_ascii=False), flush=True)
        elif msg_id is not None:
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {},
            }
            print(json.dumps(resp, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
