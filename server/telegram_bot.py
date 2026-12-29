"""
Telegram bot cho Javis - long-polling getUpdates, whitelist theo chat_id (MỘT hoặc NHIỀU ID).
- Trả lời chạy ở BACKGROUND task → vẫn nhận /stop giữa chừng.
- Lệnh /...: command_fn(cmd, arg, chat, meta) -> {"reply": str} | {"ask": str} | None
  (chat = chat_id người gõ → /reset //stop /retry chỉ tác động PHIÊN của họ).
- answer_fn(text, meta) nhận thêm META KÊNH (chat/user/loại chat) để engine biết
  mình đang trả lời qua đâu (port ý tưởng gateway hermes-agent), và có thể trả
  dict {"text":..., "files":[...]} để bot gửi file đính kèm sau câu trả lời.
- Gửi tin: thử MarkdownV2 (đậm/nghiêng/code hiện đẹp) → hỏng thì gửi lại plain
  (mirror vòng (True, False) trong telegram adapter của hermes).
- Nhận file/ảnh từ user: tự tải về download_dir rồi đưa đường dẫn vào tin nhắn.
- Nhận TIN THOẠI: stt_fn(bytes, tên) -> dict (xem server/stt.py, Whisper qua Groq) → nghe
  thành chữ rồi chạy như câu user gõ tay. Không có stt_fn / chưa đấu key Groq thì trả lời là
  cần dán API key Groq ở trang Models mới ra lệnh bằng ghi âm được.
- precheck_fn(text, meta) -> None|{"reply":...}: chặn một tin TRƯỚC khi tốn lượt (bot chuyên
  trách dùng để không mở miệng trong nhóm chưa được cho phép).
- event_fn(loai, thong_tin): tin DỊCH VỤ của nhóm (bot vào nhóm / bị đá / nhóm nâng cấp lên
  siêu nhóm và đổi id). Telegram gửi mấy tin này bất kể chế độ riêng tư.
Decoupled: main.py cấp answer_fn (1 lượt chat) + command_fn (xử lý lệnh).
"""

from nova_owner import OWNER_TELEGRAM_ID
import asyncio
import os
import re
import socket
import sys
import time
from pathlib import Path

import httpx

import importlib
import stt
import localefmt
import bot_gateway
importlib.reload(bot_gateway)
from bot_gateway import HangLuot, dong_vet, ten_tool

# Trên Windows / mạng VN, api.telegram.org qua IPv6 thường bị nghẽn/drop gói khiến TLS handshake nổ ConnectError.
# Ép riêng hostname api.telegram.org phân giải qua IPv4 (AF_INET) để kết nối tức thì và ổn định 100%.
# Lưu ý: Khi reload module telegram_bot, socket.getaddrinfo đã bị bọc bởi _tg_getaddrinfo.
# Phải lưu hàm gốc nguyên bản trên socket._tg_orig_getaddrinfo để chống đệ quy vô hạn (RecursionError).
if not hasattr(socket, "_tg_orig_getaddrinfo"):
    socket._tg_orig_getaddrinfo = socket.getaddrinfo

_orig_getaddrinfo = socket._tg_orig_getaddrinfo

def _tg_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    h = host.decode("utf-8", "ignore") if isinstance(host, bytes) else str(host or "")
    if h == "api.telegram.org" and family in (0, socket.AF_UNSPEC):
        family = socket.AF_INET
    return _orig_getaddrinfo(host, port, family, type, proto, flags)

socket.getaddrinfo = _tg_getaddrinfo

import json
from config import STATE_DIR

_ACTIVE_TURNS_FILE = STATE_DIR / "telegram_active_turns.json"

def _load_active_turns() -> dict:
    try:
        if _ACTIVE_TURNS_FILE.exists():
            return json.loads(_ACTIVE_TURNS_FILE.read_text("utf-8")) or {}
    except Exception:
        pass
    return {}

def _save_active_turns(turns: dict) -> None:
    try:
        if turns:
            _ACTIVE_TURNS_FILE.write_text(json.dumps(turns, ensure_ascii=False), "utf-8")
        elif _ACTIVE_TURNS_FILE.exists():
            _ACTIVE_TURNS_FILE.unlink(missing_ok=True)
    except Exception:
        pass

def _record_active_turn(chat_id: str, mid: int, text: str = "") -> None:
    if not mid:
        return
    turns = _load_active_turns()
    turns[str(chat_id)] = {"mid": mid, "ts": time.time(), "text": (text or "")[:100]}
    _save_active_turns(turns)

def _clear_active_turn(chat_id: str) -> None:
    turns = _load_active_turns()
    if str(chat_id) in turns:
        turns.pop(str(chat_id), None)
        _save_active_turns(turns)


def parse_chat_ids(raw):
    """Chuẩn hoá whitelist chat_id: nhận chuỗi 'id1, id2 id3' (phẩy/chấm phẩy/khoảng trắng)
    hoặc list → trả list str đã strip, bỏ trùng, giữ thứ tự. RỖNG = cho phép MỌI người
    (giữ hành vi cũ). ID nhóm Telegram là số ÂM nên không ép kiểu/không lọc dấu '-'."""
    if raw is None:
        return []
    items = raw if isinstance(raw, (list, tuple)) else re.split(r"[,;\s]+", str(raw))
    out = []
    for x in items:
        x = str(x).strip()
        if x and x not in out:
            out.append(x)
    return out


def _persist_group_chat_id(group_id: str) -> None:
    """Lưu thêm chat_id (ID nhóm) vào settings.json để nhóm được cấp quyền vĩnh viễn."""
    try:
        import config as cfgmod
        settings = cfgmod.read_settings()
        tg_cfg = settings.get("telegram") or {}
        raw_ids = tg_cfg.get("chat_id", "")
        ids = [x.strip() for x in str(raw_ids).split(",") if x.strip()]
        gid_str = str(group_id).strip()
        if gid_str and gid_str not in ids:
            ids.append(gid_str)
            cfgmod.update_settings({"telegram": {"chat_id": ",".join(ids)}})
            print(f"[telegram] Đã lưu vĩnh viễn ID {gid_str} vào settings.json", file=sys.stderr)
    except Exception as e:
        print(f"[telegram persist_group_chat_id error] {e}", file=sys.stderr)


def _refresh_chat_ids_from_settings(chat_ids_list: list) -> None:
    """Đồng bộ nóng danh sách chat_id mới nhất từ settings.json vào RAM mà không cần restart bot."""
    try:
        import config as cfgmod
        settings = cfgmod.read_settings()
        tg_cfg = settings.get("telegram") or {}
        fresh_ids = parse_chat_ids(tg_cfg.get("chat_id", ""))
        for fid in fresh_ids:
            if fid not in chat_ids_list:
                chat_ids_list.append(fid)
    except Exception:
        pass



TG_API_BASE = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").strip().rstrip("/")
TG_API = TG_API_BASE + "/bot{token}/{method}"

# Lệnh hiện trong menu Telegram (gõ "/" hoặc nút Menu). Tên chỉ a-z0-9_ (skill có dấu "-" gõ tay).
BOT_COMMANDS = [
    {"command": "help", "description": "Trợ giúp"},
    {"command": "status", "description": "Engine, model, vault, trạng thái"},
    {"command": "skills", "description": "Liệt kê skill có sẵn"},
    {"command": "notes", "description": "Lưu tin nhắn (kèm ảnh) vào Sources của brain"},
    {"command": "agents", "description": "Liệt kê agent + việc đang chạy"},
    # Pick the agent (partner) that answers this chat; `@<agent name> ...` does it for one message.
    {"command": "agent", "description": "Chọn cộng sự trả lời chat này (/agent off: về Nova)"},
    {"command": "workflows", "description": "Liệt kê workflow"},
    {"command": "model", "description": "Xem hoặc đổi model"},
    {"command": "brain", "description": "Xem hoặc đổi brain (vault) của phiên này"},
    {"command": "retry", "description": "Gửi lại câu hỏi gần nhất"},
    {"command": "usage", "description": "Token và chi phí đã dùng"},
    {"command": "tasks", "description": "Việc nền đang chạy hoặc xếp hàng"},
    {"command": "memory", "description": "Mục lục bộ nhớ dài hạn của brain"},
    {"command": "plan", "description": "Chỉ lập kế hoạch, chưa làm gì ra ngoài"},
    {"command": "stop", "description": "Dừng câu đang trả lời"},
    {"command": "reset", "description": "Bắt đầu hội thoại mới"},
    {"command": "cli", "description": "Engine Claude Code (MCP Nova + lệnh máy)"},
    {"command": "or", "description": "Engine OpenRouter (MCP Nova, không lệnh máy)"},
    {"command": "web", "description": "Mở Giao diện Web Săn & Book KOC/KOL"},
    {"command": "koc", "description": "Tìm & soi chỉ số KOC/KOL TikTok + Facebook"},
    {"command": "book", "description": "Tạo kịch bản mời & AI chấm điểm duyệt mẫu KOC/KOL"},
    {"command": "seeding", "description": "Seeding bài viết bằng Fanpage vệ tinh"},
    {"command": "media_status", "description": "Kiểm tra tiến độ tác vụ media/video ngầm"},
    {"command": "sync", "description": "Đẩy tính năng vừa nâng cấp lên GitHub"},
    {"command": "update", "description": "Kéo tính năng mới nhất từ GitHub về"},
]

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm"}
# 0.202.0: audio (voice notes) goes as sendAudio so Telegram shows a player instead of a file.
AUDIO_EXTS = {".mp3", ".m4a"}
MAX_DOC_MB = 50     # trần sendDocument của bot API
MAX_PHOTO_MB = 10   # trần sendPhoto
MAX_DOWNLOAD_MB = 20  # bot API chỉ cho TẢI VỀ file ≤ 20MB

# ---- Chế độ "nói như người thật" (giau_trang_thai=True) ----
# Chủ repo gửi ảnh chụp một nhóm Telegram (2026-08-07): bot chuyên trách đang nói chuyện như
# một người, rồi giữa cuộc nói chuyện hiện ra "⏳ Đang xử lý câu trước. Gửi /stop để dừng rồi
# hỏi lại." trước mặt cả nhóm. Một câu như vậy là khai ngay đây là máy, và còn dạy người lạ
# một lệnh quản trị. Yêu cầu: "các phần trạng thái của Javis anh không muốn để lộ ra như vậy,
# anh muốn ẩn đi để như cảm giác người thật nói chứ ko phải bot."
#
# Ở chế độ này, thứ THAY THẾ tin trạng thái là chấm "đang nhập…" của chính Telegram - đúng thứ
# một người thật để lại khi họ đang gõ. Và tin nhắn tới lúc bot đang bận thì XẾP HÀNG rồi trả
# lời một thể, chứ không bị chặn: im lặng mà đánh rơi câu hỏi của khách còn tệ hơn cả tin
# trạng thái.
TYPING_MOI_GIAY = 4.0   # Telegram tắt chấm "đang nhập" sau ~5 giây, phải nhắc lại trước đó
# Hàng đợi lượt, luật /stop, cổng precheck và dòng vết công cụ nằm ở `bot_gateway`: chúng là
# luật hành vi của Javis, không phải chi tiết của Telegram, nên kênh Zalo dùng chung y hệt.

# Câu xin lỗi CŨ khi một lượt gãy ở chế độ người thật. Từ 15/10/2026 không kênh nào gửi nó nữa:
# chủ repo chốt trục trặc kỹ thuật là việc của chủ, khách không nhận gì (xem
# chatbot_runtime.CAU_LUOT_HONG). Giữ tên để mã cũ import không gãy.
CAU_LOI_NGUOI_THAT = ("Dạ em xin lỗi, chỗ này em đang trục trặc nên chưa trả lời ngay được ạ. "
                      "Anh chị nhắn lại giúp em một chút nữa nhé.")


def _im_khi_hong() -> dict:
    """Kết quả 'im lặng' cho một lượt gãy ở chế độ người thật: kênh thấy im_lang thì không gửi gì."""
    return {"text": "", "files": [], "im_lang": True}



# Dòng mở đầu khối tin thoại đã nghe thành chữ. Nằm ở `stt` vì kênh nào cũng dùng, và
# `_caption_command_text` (Zalo mượn luôn hàm này) phải nhận ra khối của MỌI kênh.
MARK_THOAI = stt.MARK_THOAI


def _caption_command_text(ingested, caption):
    """Text cuối cho tin CHỈ có đính kèm (ảnh/file/thoại). Nếu caption là LỆNH ('/...', vd
    '/notes ...') thì đưa LỆNH lên ĐẦU + dòng marker '[... đã tải về: path]' để _dispatch nhận
    đúng lệnh mà skill vẫn thấy đường dẫn file; caption thường hoặc rỗng thì giữ NGUYÊN ingested
    (hành vi cũ). Cần vì gửi ảnh + caption '/notes' trước đây bị chôn lệnh giữa text ingest nên
    không route được như lệnh - đúng ca dùng chính của /notes (chộp ảnh lưu vào Sources).
    _ingest_attachment ghép caption vào CUỐI marker, nên ở nhánh lệnh ta lấy lại dòng marker
    (dòng đầu, marker luôn 1 dòng) rồi đặt SAU lệnh.

    NGOẠI LỆ tin thoại: khối của nó là NHIỀU dòng (dòng dặn + câu đã nghe, câu nói dài thì
    xuống dòng thoải mái). Cắt lấy dòng đầu như file đính kèm là vứt luôn câu người ta vừa
    nói - im lặng, không lỗi. Nên khối thoại đi nguyên vẹn xuống sau lệnh."""
    cap = (caption or "").strip()
    ing = ingested or ""
    if cap.startswith("/") and ing:
        if ing.startswith(MARK_THOAI):
            return cap + "\n" + ing
        return cap + "\n" + ing.split("\n", 1)[0]
    return ing


# ---- Markdown thường → Telegram MarkdownV2 (port rút gọn từ hermes-agent
#      plugins/platforms/telegram/adapter.py:format_message) ----
_MDV2_ESC_RE = re.compile(r"([_*\[\]()~`>#+\-=|{}.!\\])")


def _esc_mdv2(s: str) -> str:
    return _MDV2_ESC_RE.sub(r"\\\1", s)


def _bold_mdv2(inner: str) -> str:
    """Bọc *đậm* từng đoạn chữ thường, nhả các placeholder (code/link) ra ngoài
    để Telegram MarkdownV2 không báo lỗi lồng code trong bold hoặc rỗng **."""
    parts = re.split(r"(\x00\d+\x00)", _esc_mdv2(inner))
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
        elif part:
            out.append("*" + part + "*")
    return "".join(out)


def md_to_mdv2(text: str) -> str:
    """Bảo toàn code/link bằng placeholder, dịch heading/**bold** → MDV2, escape phần còn lại."""
    ph = {}
    idx = [0]

    def _stash(v):
        k = "\x00%d\x00" % idx[0]
        idx[0] += 1
        ph[k] = v
        return k

    t = text or ""
    # 1) code block ```...``` (escape \ và ` trong thân theo spec MDV2)
    def _fence(m):
        head = m.group(1) or ""
        body = (m.group(2) or "").replace("\\", "\\\\").replace("`", "\\`")
        return _stash("```" + head + "\n" + body + "```")
    t = re.sub(r"```([^\n`]*)\n?([\s\S]*?)```", _fence, t)
    # 2) inline code
    t = re.sub(r"`([^`\n]+)`",
               lambda m: _stash("`" + m.group(1).replace("\\", "\\\\").replace("`", "\\`") + "`"), t)
    # 3) link [text](url) - trong URL chỉ cần escape ')' và '\'; cho phép 1 tầng
    #    ngoặc lồng trong URL (kiểu wikipedia .../Python_(language))
    t = re.sub(r"\[([^\]\n]+)\]\((https?://(?:[^()\s]|\([^()\s]*\))+)\)",
               lambda m: _stash("[" + _esc_mdv2(m.group(1)) + "](" +
                                m.group(2).replace("\\", "\\\\").replace(")", "\\)") + ")"), t)
    # 4) heading → đậm
    t = re.sub(r"^#{1,6}\s+(.+?)\s*$",
               lambda m: _stash(_bold_mdv2(m.group(1))), t, flags=re.M)
    # 5) **đậm**
    t = re.sub(r"\*\*([^*\n]+)\*\*", lambda m: _stash(_bold_mdv2(m.group(1))), t)
    # 6) escape toàn bộ phần còn lại rồi trả placeholder về chỗ cũ (duyệt ngược từ ngoài vào trong)
    t = _esc_mdv2(t)
    for k, v in reversed(list(ph.items())):
        t = t.replace(k, v)
    return t


if not hasattr(sys, "_javis_relayed_group_mids"):
    sys._javis_relayed_group_mids = set()
if not hasattr(sys, "_javis_group_follow_up"):
    sys._javis_group_follow_up = {}
if not hasattr(sys, "_javis_group_last_spoke"):
    sys._javis_group_last_spoke = {}


class TelegramBot(HangLuot):
    def __init__(self, token, chat_id, answer_fn, command_fn=None, callback_fn=None,
                 download_dir=None, commands=None, precheck_fn=None, event_fn=None,
                 giau_trang_thai=False, stt_fn=None):
        self.token = token
        # Giấu MỌI tin trạng thái/kỹ thuật của Javis, để cuộc trò chuyện đọc như người thật.
        # Bot của CHỦ để False (chủ cần thấy "đang gọi công cụ…", cần lệnh /stop); bot chuyên
        # trách nói với khách thì True. Xem khối chú thích ở đầu file.
        self.giau_trang_thai = bool(giau_trang_thai)
        if not self.giau_trang_thai and answer_fn is not None:
            sys._javis_owner_tg_bot = self
        # chat_id nhận chuỗi "id1,id2" hoặc list → whitelist NHIỀU người dùng chung 1 bot.
        self.chat_ids = parse_chat_ids(chat_id)
        # Menu lệnh đẩy lên Telegram. Mặc định là menu của CHỦ; bot chuyên trách truyền menu
        # riêng vào đây. Trước đây ghim cứng BOT_COMMANDS nên bot chăm sóc khách hiện cho
        # khách thấy "/brain - Xem hoặc đổi brain (vault) của phiên này" - khai ra cả một tập
        # lệnh quản trị mà chính nó từ chối chạy.
        self.commands = BOT_COMMANDS if commands is None else list(commands)
        self.answer_fn = answer_fn          # async (text, meta, progress) -> str | {"text":..., "files":[...]}; progress(txt) = báo trạng thái trung gian
        self.command_fn = command_fn        # async (cmd, arg, chat, meta) -> dict|None
        self.callback_fn = callback_fn      # async (data, chat) -> dict|None (bấm nút inline; chat = ai bấm)
        # Chốt chặn TRƯỚC khi tốn một lượt: sync (text, meta) -> None|dict. CHỈ `None` là chạy
        # tiếp; MỌI dict đều bỏ lượt, kể cả `{}` (chặn mà không nói gì). Đừng đổi thành kiểm
        # tra truthy: `{}` falsy nên lượt sẽ chạy tiếp, và đó đúng là con bọ đã sống ở đây.
        # `reply` trong dict (nếu có) được gửi thẳng như một câu nói thường.
        #
        # Vì sao chặn ở ĐÂY chứ không để answer_fn trả chuỗi rỗng: `_handle_turn` gửi tin
        # "🤔 đang xử lý…" NGAY trước khi gọi answer_fn, nên bot từ chối một tin trong nhóm lạ
        # vẫn kịp nhấp nháy một tin rồi xoá, và cuối cùng gửi "(không có nội dung)" vào mặt
        # người ngoài. Im lặng phải là im lặng thật, quyết ngay từ lúc chưa gửi gì.
        self.precheck_fn = precheck_fn
        # Tin DỊCH VỤ của nhóm: async (loai, thong_tin) -> None. Xem `_bao_su_kien`.
        self.event_fn = event_fn
        self.download_dir = download_dir    # str | callable(chat) -> str: nơi lưu file user gửi lên
        # Nghe tin thoại: async (bytes, tên file) -> dict như `stt.groq_nghe`. None = chưa đấu
        # (gửi tin thoại sẽ được trả lời là cần dán API key Groq ở trang Models). Nhận qua tham
        # số chứ không tự đọc settings: module này cố ý không biết gì về config của Javis.
        self.stt_fn = stt_fn
        self._task = None
        # ĐA PHIÊN: mỗi chat_id có lượt trả lời RIÊNG → các tài khoản chạy song song,
        # cùng 1 tài khoản vẫn tuần tự (1 lượt/lúc). Map chat_id(str) -> asyncio.Task.
        self._current = {}
        # Tin đến trong lúc chat đó đang bận, chờ trả lời xong lượt trước rồi gộp làm một lượt.
        # Human mode merges them here. Owner mode (0.213.0) hands them to the running turn first
        # (bot_gateway._steer); whatever that turn never read lands here too, for the next turn.
        # chat_id(str) -> {"texts": [str], "meta": dict}
        self._cho = {}
        self._stop = False
        self.offset = 0
        self.status = "off"      # off | starting | polling | conflict | error | stopped
        self.last_error = ""
        # Danh tính của CHÍNH con bot này, lấy bằng getMe lúc khởi động. Cần để biết một tin
        # trong nhóm có nhắc tên nó hay reply vào nó không - xem _build_meta.
        self.bot_id = 0
        self.bot_username = ""
        # Chế độ riêng tư của Telegram, đọc từ getMe (`can_read_all_group_messages`). True =
        # ĐÃ TẮT riêng tư ở BotFather, bot nhận mọi tin trong nhóm. False = còn bật (mặc định),
        # trong nhóm bot chỉ nhận tin nhắc tên nó, tin trả lời vào nó, và lệnh.
        #
        # Cần phơi ra vì nó im lặng vô hiệu hoá một tuỳ chọn của Javis: đặt bot "trả lời mọi
        # tin trong nhóm" mà riêng tư còn bật thì Telegram chặn từ trước khi Javis nhìn thấy,
        # và trang Chatbot cứ hiện xanh trong khi bot điếc một nửa.
        self.doc_moi_tin_nhom = False
        # getMe hỏng thì bot KHÔNG biết @username của chính nó, và lúc đó `_co_nhac_ten` trả
        # False cho MỌI tin - bot điếc trong mọi nhóm trong khi tin nhắn riêng vẫn chạy ngon
        # lành. Bản trước nuốt lỗi này bằng một dòng stderr rồi đặt trạng thái "polling", nên
        # thẻ vẫn xanh và không có chỗ nào nói ra. Giữ riêng khỏi `last_error` vì vòng lặp xoá
        # `last_error` sau mỗi lượt poll thành công, còn lỗi này thì vẫn còn nguyên đó.
        self.loi_danh_tinh = ""
        self._lan_hoi_danh_tinh = 0.0
        # Menu lệnh "/" đẩy lên Telegram hỏng thì cũng phải có chỗ nói ra. Xem `_day_menu_lenh`.
        self.loi_menu_lenh = ""
        # Tích hợp Quick Chat Router & Background Media Worker (Non-blocking Media Processing)
        try:
            import telegram_media_router
            self.media_router = telegram_media_router.quick_chat_router
            self.media_worker = telegram_media_router.background_media_worker
        except Exception as me:
            print(f"[telegram init media router error] {me}", file=sys.stderr)
            self.media_router = None
            self.media_worker = None
        self._update_tasks = set()

    async def _dispatch(self, client, chat, text, meta=None):
        clean_t = (text or "").strip()
        # Lệnh tra cứu trạng thái media ngầm
        if clean_t.startswith("/media_status"):
            if self.media_worker:
                st_text = self.media_worker.get_status_report(chat)
                await self._send(client, chat, st_text)
                return
        # Lệnh hủy tác vụ
        if clean_t.startswith("/stop"):
            if self.media_worker:
                self.media_worker.cancel_tasks(chat)
        # Phản hồi nhanh tiến độ khi khung chat đang bận xử lý
        if self._busy(chat) and self.media_router and self.media_router.is_status_query(clean_t):
            st_text = self.media_worker.get_status_report(chat) if self.media_worker else "Đang xử lý..."
            await self._send(client, chat, f"⏳ *Tiến độ hiện tại:*\n{st_text}")
            return
        await super()._dispatch(client, chat, text, meta)

    def _url(self, method):
        return TG_API.format(token=self.token, method=method)

    async def _day_menu_lenh(self, client):
        """Đẩy menu lệnh `/` lên Telegram - có KIỂM kết quả và đặt cho TỪNG PHẠM VI.

        Hai chỗ hỏng âm thầm mà bản cũ (`client.post(...)` trần trong try/except) không thấy:

        1. **Không đọc `ok`.** Telegram từ chối là trả HTTP 200 kèm `{"ok": false, "description":
           ...}` chứ không ném lỗi mạng, nên `except` không bắt được gì và code đi tiếp như đã
           đặt xong. Bot vẫn chạy hoàn hảo, chỉ là gõ `/` không sổ ra gì - đúng triệu chứng
           người dùng báo, và không để lại một dòng log nào.

        2. **Chỉ đặt phạm vi MẶC ĐỊNH.** Telegram chọn menu theo phạm vi HẸP nhất đang có, nên
           một danh sách cũ từng đặt cho `all_private_chats` (BotFather, hay một app khác từng
           dùng chung token này) sẽ CHE danh sách mặc định vĩnh viễn. Ghi đè thẳng vào hai
           phạm vi hẹp là chạm đúng chỗ đang che.

        Hỏng thì giữ lý do trong `loi_menu_lenh` (không dùng `last_error` vì vòng poll xoá nó
        sau mỗi lượt thành công) để trang Chatbot / trạng thái Telegram nói ra được.
        """
        loi = []
        for scope in (None, {"type": "all_private_chats"}, {"type": "all_group_chats"}):
            payload = {"commands": self.commands}
            if scope:
                payload["scope"] = scope
            ten = scope["type"] if scope else "default"
            try:
                r = await client.post(self._url("setMyCommands"), json=payload)
                d = r.json() or {}
                if not d.get("ok"):
                    loi.append(f"{ten}: {d.get('description') or f'HTTP {r.status_code}'}")
            except Exception as e:
                loi.append(f"{ten}: {type(e).__name__}: {e}")
        if loi:
            self.loi_menu_lenh = localefmt.chu(
                "Không đặt được menu lệnh / trên Telegram (" + "; ".join(loi) + "). "
                "Bot vẫn hiểu lệnh khi gõ tay, chỉ là danh sách không tự sổ ra.",
                "Could not set the / command menu on Telegram (" + "; ".join(loi) + "). "
                "The bot still understands typed commands, the list just does not pop up.")
            print(f"[telegram setMyCommands] {'; '.join(loi)}", file=sys.stderr)
        else:
            self.loi_menu_lenh = ""

    async def _send(self, client, chat, text, reply_markup=None):
        # "(không có nội dung)" là một dòng gỡ lỗi. Ở chế độ người thật thì thà không nói gì
        # còn hơn nói ra một câu chỉ có nghĩa với người viết code.
        if not str(text or "").strip() and self.giau_trang_thai:
            return
        text = localefmt.rebrand(text or "(không có nội dung)")
        # 3500 (không phải 4096) để chừa chỗ cho ký tự escape MarkdownV2
        chunks = [text[i:i + 3500] for i in range(0, len(text), 3500)] or [text]
        for idx, chunk in enumerate(chunks):
            base = {"chat_id": chat, "text": chunk}
            if reply_markup is not None and idx == len(chunks) - 1:
                base["reply_markup"] = reply_markup   # nút chỉ gắn vào tin cuối
            # MDV2 trước, hỏng escape (400 can't parse entities) → gửi lại plain; retry tối đa 3 lần khi nghẽn mạng
            sent_ok = False
            for attempt in range(3):
                net_err = False
                for use_md in (True, False):
                    payload = dict(base)
                    if use_md:
                        payload["text"] = md_to_mdv2(chunk)
                        payload["parse_mode"] = "MarkdownV2"
                    try:
                        r = await client.post(self._url("sendMessage"), json=payload)
                        try:
                            ok = bool(r.json().get("ok"))
                        except Exception:
                            ok = r.status_code == 200
                        if ok:
                            sent_ok = True
                            break
                        if not use_md:
                            print(f"[telegram send] plain vẫn lỗi: {r.text[:200]}", file=sys.stderr)
                    except Exception as e:
                        print(f"[telegram send] lần {attempt + 1} lỗi {type(e).__name__}: {e}", file=sys.stderr)
                        net_err = True
                        break   # lỗi mạng: retry cả chu kỳ sau backoff
                if sent_ok or not net_err:
                    break
                await asyncio.sleep(1.5 * (attempt + 1))

    async def send_text(self, chat, text):
        """Gửi MỘT tin chữ và NÓI KẾT QUẢ. Trả (ok, lỗi).

        `_send` ở trên nuốt lỗi (nó phục vụ vòng trả lời, nơi không có ai để báo). Hộp thư
        hội thoại thì cần biết tin có đi hay không, vì chủ đang nhìn vào ô soạn tin và một
        câu "đã gửi" sai còn tệ hơn một câu lỗi. Không cần poller đang chạy: mở client riêng.
        """
        text = str(text or "").strip()
        if not text:
            return False, "tin rỗng"
        loi = ""
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
            for chunk in [text[i:i + 3500] for i in range(0, len(text), 3500)]:
                da_gui = False
                for use_md in (True, False):
                    payload = {"chat_id": chat, "text": chunk}
                    if use_md:
                        payload["text"] = md_to_mdv2(chunk)
                        payload["parse_mode"] = "MarkdownV2"
                    try:
                        r = await client.post(self._url("sendMessage"), json=payload)
                        d = r.json() if r.content else {}
                    except Exception as e:
                        return False, f"{type(e).__name__}: {e}"
                    if d.get("ok"):
                        da_gui = True
                        break
                    loi = str(d.get("description") or f"HTTP {r.status_code}")
                if not da_gui:
                    return False, loi or "Telegram từ chối"
        return True, ""

    async def send_file(self, path, caption="", chat=None):
        """Gửi 1 file tới chat (mặc định ID ĐẦU TIÊN trong whitelist - chủ bot).
        Ảnh nhỏ → sendPhoto (có preview), còn lại / ảnh bị từ chối → sendDocument.
        Trả (ok, error)."""
        chat = chat or (self.chat_ids[0] if self.chat_ids else "")
        if not chat:
            return False, "Chưa cấu hình chat_id"
        try:
            p = Path(str(path))
            if not p.is_file():
                return False, f"File không tồn tại: {path}"
            size = p.stat().st_size
            if size == 0:
                return False, "File rỗng"
            if size > MAX_DOC_MB * 1024 * 1024:
                return False, f"File {size // (1024 * 1024)}MB vượt trần {MAX_DOC_MB}MB của Telegram bot"
            content = p.read_bytes()
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"
        caption = (caption or "")[:1000]
        data = {"chat_id": chat}
        if caption:
            data["caption"] = caption
        async with httpx.AsyncClient(timeout=httpx.Timeout(300.0)) as client:
            try:
                if p.suffix.lower() in IMG_EXTS and size <= MAX_PHOTO_MB * 1024 * 1024:
                    r = await client.post(self._url("sendPhoto"), data=data,
                                          files={"photo": (p.name, content)})
                    try:
                        if r.json().get("ok"):
                            return True, ""
                    except Exception:
                        pass
                    # ảnh bị từ chối (kích thước/định dạng lạ) → rơi xuống gửi dạng document
                elif p.suffix.lower() in VIDEO_EXTS and size <= MAX_DOC_MB * 1024 * 1024:
                    v_data = dict(data)
                    v_data["supports_streaming"] = "true"
                    try:
                        import subprocess
                        pr = subprocess.run(
                            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(p)],
                            capture_output=True, text=True, timeout=4, check=False
                        )
                        wh = [x for x in (pr.stdout or "").strip().split("x") if x.isdigit()]
                        if len(wh) >= 2:
                            v_data["width"] = wh[0]
                            v_data["height"] = wh[1]
                    except Exception:
                        pass
                    r = await client.post(self._url("sendVideo"), data=v_data,
                                          files={"video": (p.name, content)})
                    try:
                        if r.json().get("ok"):
                            return True, ""
                    except Exception:
                        pass
                    # video bị từ chối → rơi xuống gửi dạng document
                elif p.suffix.lower() in AUDIO_EXTS:
                    r = await client.post(self._url("sendAudio"), data=data, files={"audio": (p.name, content)})
                    try:
                        if r.json().get("ok"):
                            return True, ""
                    except Exception:
                        pass
                r = await client.post(self._url("sendDocument"), data=data,
                                      files={"document": (p.name, content)})
                d = {}
                try:
                    d = r.json()
                except Exception:
                    pass
                if d.get("ok"):
                    return True, ""
                return False, str(d.get("description") or f"sendDocument HTTP {r.status_code}")
            except Exception as e:
                return False, f"{type(e).__name__}: {e}"

    async def _typing(self, client, chat):
        try:
            await client.post(self._url("sendChatAction"), json={"chat_id": chat, "action": "typing"},
                              timeout=httpx.Timeout(5.0))
        except Exception:
            pass

    async def _giu_typing(self, client, chat):
        """Giữ chấm "đang nhập…" sáng suốt cả lượt trả lời (chế độ người thật).

        Đây là thứ THAY THẾ tin "🤔 Nova đang xử lý…": người đang chờ vẫn thấy đầu kia có
        động tĩnh, nhưng thấy đúng cái một người thật để lại chứ không phải một tin nhắn máy.
        Telegram tự tắt chấm sau ~5 giây nên phải nhắc lại đều.
        """
        while True:
            await self._typing(client, chat)
            await asyncio.sleep(TYPING_MOI_GIAY)

    # ---- Tin TRẠNG THÁI: gửi IM LẶNG → cập nhật theo tiến trình → ở lại làm dòng vết ----
    async def _send_status(self, client, chat, text):
        """Gửi 1 tin trạng thái (plain, không markdown) → trả message_id để sửa sau.

        `disable_notification` là phần quan trọng chứ không phải chi tiết làm đẹp. Trước đây
        mỗi lượt hỏi nổ HAI thông báo lên điện thoại: một cái "🤔 Nova đang xử lý…" hoàn toàn
        vô nghĩa, rồi mới tới câu trả lời. Tin này chỉ để NHÌN trong lúc chờ, không phải để
        gọi người ta ra xem, nên nó đi im. Sửa tin (`editMessageText`) vốn không nổ thông báo,
        nên cả lượt chỉ còn đúng một tiếng chuông: lúc câu trả lời thật được gửi.
        """
        for lan in range(2):
            try:
                r = await client.post(self._url("sendMessage"),
                                      json={"chat_id": chat, "text": text,
                                            "disable_notification": True},
                                      timeout=httpx.Timeout(10.0))
                d = r.json() if r.content else {}
                if d.get("ok"):
                    return d["result"]["message_id"]
                print(f"[telegram status send] Telegram từ chối: {d.get('description') or d}", file=sys.stderr)
            except Exception as e:
                print(f"[telegram status send] lần {lan+1} lỗi: {type(e).__name__}: {e}", file=sys.stderr)
                if lan == 0:
                    await asyncio.sleep(0.3)
        return None

    async def _edit_status(self, client, chat, mid, text):
        if not mid:
            return
        for lan in range(2):
            try:
                r = await client.post(self._url("editMessageText"),
                                      json={"chat_id": chat, "message_id": mid, "text": text},
                                      timeout=httpx.Timeout(10.0))
                d = r.json() if r.content else {}
                if d.get("ok"):
                    return
                desc = str(d.get("description") or "")
                if "not modified" in desc.lower():
                    return
                print(f"[telegram status edit] Telegram: {desc}", file=sys.stderr)
                break
            except Exception as e:
                print(f"[telegram status edit] lần {lan+1} lỗi: {type(e).__name__}: {e}", file=sys.stderr)
                if lan == 0:
                    await asyncio.sleep(0.3)

    def _dong_vet(self, tools, giay):
        """Chữ CUỐI CÙNG của tin trạng thái. Luật nằm ở `bot_gateway.dong_vet` (dùng chung
        với kênh Zalo); giữ phương thức này làm cửa cho test và cho chỗ gọi đọc dễ."""
        return dong_vet(tools, giay)

    async def _recover_active_turns(self, client):
        """Khôi phục các tin nhắn trạng thái bị treo do server reload/restart bất ngờ."""
        turns = _load_active_turns()
        if not turns:
            return
        for cid, info in list(turns.items()):
            mid = info.get("mid")
            if not mid:
                continue
            txt = ("⚠️ Hệ thống vừa khởi động lại do nạp bản vá hoặc tối ưu dịch vụ. "
                   "Tác vụ trước đó có thể đã hoàn tất trên máy chủ. Anh kiểm tra lại giúp em nhé!")
            try:
                await self._edit_status(client, cid, mid, txt)
            except Exception as e:
                print(f"[telegram recover active turn] {cid}/{mid}: {e}", file=sys.stderr)
        _save_active_turns({})

    # ---- Meta kênh: engine cần biết tin đến từ đâu (DM/nhóm, ai gửi) ----
    def _build_meta(self, msg):
        chat_obj = msg.get("chat") or {}
        frm = msg.get("from") or {}
        contact = msg.get("contact") or {}
        name = " ".join(x for x in (frm.get("first_name", ""), frm.get("last_name", "")) if x).strip()
        return {
            "platform": "telegram",
            "chat_id": str(chat_obj.get("id", "")),
            "chat_type": chat_obj.get("type", ""),
            "chat_title": chat_obj.get("title", ""),
            "user_name": name,
            "username": frm.get("username", ""),
            # id NGƯỜI gửi (khác chat_id trong nhóm). Hộp thư hội thoại dùng nó làm khoá khách.
            "user_id": str(frm.get("id") or ""),
            "message_id": msg.get("message_id"),
            "bot_username": self.bot_username,
            "mentioned": self._co_nhac_ten(msg),
            "reply_to_bot": self._la_reply_bot(msg) or self._la_follow_up_nhom(msg),
            "contact_phone": str(contact.get("phone_number") or ""),
        }

    def _co_nhac_ten(self, msg):
        """Tin này có nhắc tên CHÍNH con bot này không.

        Cần cho bot chuyên trách trong nhóm: mặc định nó chỉ mở miệng khi được gọi tên. Trước
        0.19.1 hai cờ này không ai gắn, nên luật "chỉ trả lời khi được gọi tên" đọc phải None
        và bot IM trong mọi nhóm - hỏng đúng kiểu im lặng, không log, không báo.

        Hai đường nhắc của Telegram, phải nhận cả hai:
          - `mention`: khách gõ "@ten_bot", entity chỉ cho offset/length nên phải cắt chuỗi ra so.
          - `text_mention`: khách bấm chọn từ danh sách thành viên, không có "@" trong chữ,
            danh tính nằm ở `entity.user.id`.
        """
        if not (self.bot_username or self.bot_id):
            return False
        u = "@" + str(self.bot_username or "").lower()
        for khoa_text, khoa_ent in (("text", "entities"), ("caption", "caption_entities")):
            s = msg.get(khoa_text) or ""
            for e in (msg.get(khoa_ent) or []):
                loai = e.get("type")
                if loai == "mention" and self.bot_username:
                    off, ln = e.get("offset") or 0, e.get("length") or 0
                    if s[off:off + ln].lower() == u:
                        return True
                elif loai == "text_mention" and self.bot_id:
                    if (e.get("user") or {}).get("id") == self.bot_id:
                        return True
        # Không có entity nào khớp: rơi xuống so chuỗi thô. Cần vì `entities` là thứ Telegram
        # gắn thêm chứ không phải một bảo đảm - tin chuyển tiếp, tin do bot khác dựng lại, và
        # vài client đã thấy về tới nơi mà không kèm entity nào. Bỏ nhánh này thì đúng cái ca
        # "gọi tên mà bot im" quay lại, và nó im lặng không log gì.
        #
        # Chặn hậu tố ở cuối: "@shopbot" và "@shopbotvn" là hai username hợp lệ khác nhau, và
        # so chuỗi trần trụi thì con thứ nhất nhận vơ mọi câu gọi con thứ hai.
        if self.bot_username:
            re_ten = re.compile(re.escape(u) + r"(?![A-Za-z0-9_])", re.I)
            for khoa_text in ("text", "caption"):
                if re_ten.search(str(msg.get(khoa_text) or "")):
                    return True
        return False

    def _anh_cua_tin_duoc_tra_loi(self, msg):
        """Tin này trả lời vào một ẢNH / FILE TÀI LIỆU (.docx, .pdf, .xlsx...) / VIDEO / VOICE VÀ đang gọi bot:
        trả một tin giả mang đính kèm đó để `_ingest_attachment` tải về. Không gọi bot (trong nhóm) thì None.

        Telegram gửi kèm nguyên tin được trả lời trong `reply_to_message`, kể cả khi tin gốc chưa từng tới bot (chế độ riêng
        tư đang bật), nên đây là cách chắc nhất để bot thấy file/ảnh được reply trong nhóm."""
        rep = msg.get("reply_to_message") or {}
        doc = rep.get("document") or {}
        vid = rep.get("video") or rep.get("video_note") or {}
        thoai = rep.get("voice") or rep.get("audio") or {}
        if not (rep.get("photo") or doc or vid or thoai):
            return None
        rieng = str((msg.get("chat") or {}).get("type") or "") == "private"
        raw_txt = str(msg.get("text") or msg.get("caption") or "").strip()
        if not (rieng or self._co_nhac_ten(msg) or self._la_reply_bot(msg) or raw_txt.startswith("/")):
            return None
        return {"photo": rep.get("photo") or [], "document": doc if doc else None,
                "video": vid if vid else None, "voice": rep.get("voice"), "audio": rep.get("audio"),
                "caption": rep.get("caption") or rep.get("text") or "",
                "chat": msg.get("chat") or {}, "message_id": rep.get("message_id")}

    def _la_reply_bot(self, msg):
        """Tin này có phải reply vào một tin của CHÍNH con bot này không.

        So theo id chứ không theo cờ `is_bot`: trong nhóm có thể có nhiều bot, reply vào bot
        khác mà tính là gọi mình thì bot chen ngang vào việc của người ta.
        """
        rep = msg.get("reply_to_message") or {}
        return bool(self.bot_id) and (rep.get("from") or {}).get("id") == self.bot_id

    def _la_follow_up_nhom(self, msg):
        """Tin nối tiếp (follow-up) trong nhóm dành cho Bot tổng (@novaagentbot):
        Khi bot vừa trả lời một người trong nhóm (trong vòng 300s / 5 phút), hoặc bot vừa gửi báo cáo
        trong nhóm (trong vòng 600s / 10 phút) và Ban lãnh đạo (Admin/Sếp Nam/Anh Vincent) nhắn chỉ đạo
        nối tiếp mà không tag tên hay bấm Reply, bot vẫn tự động bắt mạch hội thoại để trả lời."""
        if self.giau_trang_thai:
            return False
        chat = str((msg.get("chat") or {}).get("id", ""))
        uid = str((msg.get("from") or {}).get("id", ""))
        if not (chat and uid and chat.startswith("-")):
            return False
        raw = str(msg.get("text") or msg.get("caption") or "").strip()
        if not raw:
            return False
        if raw.startswith("@") and not self._co_nhac_ten(msg):
            return False
        rep = msg.get("reply_to_message") or {}
        if rep and self.bot_id and (rep.get("from") or {}).get("id") != self.bot_id:
            return False
        now = time.time()
        f_map = getattr(sys, "_javis_group_follow_up", None) or getattr(self, "_group_follow_up", None) or {}
        if now - f_map.get((chat, uid), 0.0) <= 300.0:
            return True
        l_map = getattr(sys, "_javis_group_last_spoke", None) or getattr(self, "_group_last_spoke", None) or {}
        try:
            import telegram_users
            leader_ids = telegram_users.LEADERSHIP_TELEGRAM_IDS
        except Exception:
            leader_ids = {OWNER_TELEGRAM_ID, OWNER_TELEGRAM_ID, "8944162382"}
        leaders = set([x for x in (self.chat_ids or []) if not x.startswith("-")]).union(leader_ids)
        if uid in leaders and now - l_map.get(chat, 0.0) <= 600.0:
            return True
        return False

    async def _relay_from_peer_bot(self, msg):
        """Khi @novaagentbot đang bật Privacy Mode trên BotFather (Telegram không gửi tin nhóm không tag về getUpdates của bot tổng),
        bot chuyên trách đứng chung nhóm sẽ chuyển tiếp nguyên vẹn tin nhắn follow-up của Ban lãnh đạo sang cho @novaagentbot xử lý."""
        try:
            chat = str((msg.get("chat") or {}).get("id", ""))
            if self.chat_ids and chat not in self.chat_ids:
                _refresh_chat_ids_from_settings(self.chat_ids)
            if self.chat_ids and chat not in self.chat_ids:
                return
            text = (msg.get("text") or msg.get("caption") or "").strip()
            if not text:
                return
            async with httpx.AsyncClient(timeout=httpx.Timeout(40.0)) as client:
                await self._dispatch(client, chat, text, self._build_meta(msg))
        except Exception as e:
            print(f"[telegram relay_from_peer_bot] {e}", file=sys.stderr)

    async def _hoi_danh_tinh(self, client, lan=3):
        """getMe: bot phải biết @username và id của CHÍNH NÓ. Hỏng cái này là điếc trong nhóm.

        Vì sao đáng một hàm riêng có thử lại: getMe hỏng thì bot vẫn poll, vẫn trả lời tin
        nhắn riêng hoàn hảo, chỉ **im trong mọi nhóm** -
        vì `_co_nhac_ten` không có gì để so nên trả False cho mọi tin. Triệu chứng đó (riêng
        thì được, nhóm im re) trùng khít với chế độ riêng tư của Telegram, nên đứng ngoài nhìn
        không thể phân biệt được hai nguyên nhân, và cả hai đều không để lại dấu vết nào.

        Một cú mạng hỏng đúng giây khởi động là đủ. Nên: thử lại, và thất bại thì GIỮ LẠI lý do
        cho trang Chatbot nói ra, chứ không nuốt bằng một dòng stderr.
        """
        self._lan_hoi_danh_tinh = time.monotonic()
        loi = ""
        for i in range(max(1, lan)):
            try:
                r = await client.get(self._url("getMe"))
                d = r.json() or {}
                me = d.get("result") or {}
                if me.get("id"):
                    self.bot_id = me["id"]
                    self.bot_username = me.get("username") or ""
                    self.doc_moi_tin_nhom = bool(me.get("can_read_all_group_messages"))
                    self.loi_danh_tinh = ""
                    return True
                loi = str(d.get("description") or f"getMe HTTP {r.status_code}")
            except Exception as e:
                loi = f"{type(e).__name__}: {e}"
            if i < lan - 1:
                await asyncio.sleep(2 ** i)
        self.loi_danh_tinh = localefmt.chu(
            f"Không hỏi được danh tính bot từ Telegram ({loi}). Bot vẫn trả lời tin nhắn RIÊNG, "
            "nhưng trong nhóm nó không nhận ra được ai đang gọi tên mình nên sẽ im. "
            "Tắt rồi bật lại bot để thử lại.",
            f"Could not get the bot's identity from Telegram ({loi}). The bot still answers PRIVATE "
            "messages, but in groups it cannot tell who is calling it, so it stays silent. "
            "Turn the bot off and on again to retry.")
        print(f"[telegram getMe] {loi}", file=sys.stderr)
        return False

    async def _bao_su_kien(self, msg):
        """Tin DỊCH VỤ của nhóm - thứ Javis nghe được BẤT KỂ chế độ riêng tư của Telegram.

        Ba loại đáng quan tâm, cả ba đều là lúc "im lặng" nghĩa là hỏng:

          - **vao_nhom**: có người vừa thả bot vào một nhóm. Đây là lúc DUY NHẤT biết được id
            nhóm mà không bắt chủ đi gõ /id rồi chép tay sang dashboard.
          - **roi_nhom**: bot bị đá ra. Không dọn thì trang Chatbot còn nhắc mãi một nhóm
            không còn nữa.
          - **nhom_nang_cap**: nhóm thường lên siêu nhóm thì Telegram ĐỔI id (thêm tiền tố
            -100). Danh sách nhóm chủ khai lúc trước lập tức trỏ vào một id không còn tồn tại,
            và bot im trong đúng cái nhóm nó vừa trả lời được hôm qua.
        """
        if not self.event_fn:
            return
        chat_obj = msg.get("chat") or {}
        loai = ""
        if self.bot_id and any((u or {}).get("id") == self.bot_id
                               for u in (msg.get("new_chat_members") or [])):
            loai = "vao_nhom"
        elif self.bot_id and (msg.get("left_chat_member") or {}).get("id") == self.bot_id:
            loai = "roi_nhom"
        elif msg.get("migrate_to_chat_id"):
            loai = "nhom_nang_cap"
        elif str(chat_obj.get("type") or "private") != "private":
            # Bất kỳ tin nào về từ một nhóm. Nghe cả loại này vì nó là đường DUY NHẤT còn chắc
            # chắn khi chế độ riêng tư của Telegram đang bật: lệnh `/...` luôn về tới nơi, còn
            # tin nhắc tên thì chưa chắc. Không nghe thì gõ /id trong nhóm xong quay lại
            # dashboard vẫn không thấy nhóm nào - đúng ngõ cụt cần tránh.
            loai = "thay_nhom"
        if not loai:
            return
        try:
            await self.event_fn(loai, {
                "chat_id": str(chat_obj.get("id", "")),
                "chat_title": chat_obj.get("title", ""),
                "chat_type": chat_obj.get("type", ""),
                "chat_id_moi": str(msg.get("migrate_to_chat_id") or ""),
            })
        except Exception as e:
            print(f"[telegram sự kiện nhóm] {type(e).__name__}: {e}", file=sys.stderr)

    # ---- Tải một file từ Telegram về BỘ NHỚ (không ghi đĩa) ----
    async def _tai_ve_ram(self, client, file_id):
        """Trả (bytes, loi). Dùng cho tin thoại: nghe xong là xong, không cần để lại file."""
        try:
            r = await client.get(self._url("getFile"), params={"file_id": file_id})
            fp = ((r.json() or {}).get("result") or {}).get("file_path")
            if not fp:
                return b"", "Telegram không trả đường dẫn file"
            rr = await client.get(f"{TG_API_BASE}/file/bot{self.token}/{fp}",
                                  timeout=httpx.Timeout(180.0))
            rr.raise_for_status()
            return rr.content, ""
        except Exception as e:
            return b"", f"{type(e).__name__}: {e}"

    # ---- Tin THOẠI → chữ (Whisper qua Groq) → chạy như câu người dùng gõ tay ----
    async def _nghe_tin_thoai(self, client, media, caption):
        """Trả chuỗi đưa vào lượt chat. `stt_fn` do main.py cấp: async (bytes, tên) -> dict.

        Chưa cấu hình `stt_fn`, chưa đấu key, nghe hỏng: mọi ngả đều trả một dòng DẶN Javis
        nói gì, không phải câu nói sẵn - kênh nào cũng đi qua engine nên giọng còn hợp ngữ
        cảnh (chủ hay khách). Im lặng nuốt tin thoại là ngả duy nhất không được phép.
        """
        if not self.stt_fn:
            return stt.loi_thanh_dong("thieu_key")
        fsize = media.get("file_size") or 0
        if fsize and fsize > MAX_DOWNLOAD_MB * 1024 * 1024:
            return stt.loi_thanh_dong("qua_lon", f"({fsize // (1024 * 1024)}MB, "
                                                 f"trần tải về của Telegram bot là {MAX_DOWNLOAD_MB}MB)")
        ten = media.get("file_name") or f"voice_{int(time.time())}.ogg"
        data, loi = await self._tai_ve_ram(client, media.get("file_id"))
        if loi:
            return stt.loi_thanh_dong("loi", "không tải được tin thoại về (" + loi + ")")
        try:
            kq = await self.stt_fn(data, ten)
        except Exception as e:
            kq = {"ok": False, "noi_voi_javis": stt.loi_thanh_dong("loi", f"{type(e).__name__}: {e}")}
        if not (kq or {}).get("ok"):
            return (kq or {}).get("noi_voi_javis") or stt.loi_thanh_dong("loi")
        # Caption là LỆNH thì để `_caption_command_text` đưa nó lên đầu (khối này đi nguyên
        # vẹn xuống dưới); ghép ở đây nữa là lệnh xuất hiện hai lần trong cùng một lượt.
        khoi = stt.khoi_thoai(kq.get("text"), "Telegram")
        return khoi + ("\n" + caption if caption and not caption.startswith("/") else "")

    # ---- User gửi file/ảnh lên bot → tải về, trả dòng mô tả (đường dẫn) cho engine ----
    async def _ingest_attachment(self, client, msg):
        doc = msg.get("document")
        photos = msg.get("photo") or []
        thoai = msg.get("voice") or msg.get("audio")
        media_khac = msg.get("video") or msg.get("video_note")
        caption = (msg.get("caption") or "").strip()

        def _with_cap(s):
            return s + ("\n" + caption if caption else "")

        if thoai:
            # Tin thoại có đường đi RIÊNG: nghe thành chữ rồi chạy như một câu hỏi, chứ không
            # tải về đĩa rồi báo "đã tải về path" như file thường - người ta ghi âm để RA LỆNH,
            # không phải để gửi Javis một file .ogg.
            return await self._nghe_tin_thoai(client, thoai, caption)
        if doc:
            kind = "file"
            file_id = doc.get("file_id")
            name = doc.get("file_name") or f"file_{msg.get('message_id')}"
            fsize = doc.get("file_size") or 0
        elif photos:
            big = photos[-1]   # Telegram xếp size tăng dần → phần tử cuối nét nhất
            kind = "ảnh"
            file_id = big.get("file_id")
            name = f"photo_{msg.get('message_id')}.jpg"
            fsize = big.get("file_size") or 0
        elif media_khac:
            kind = "video"
            file_id = media_khac.get("file_id")
            name = media_khac.get("file_name") or f"video_{msg.get('message_id')}.mp4"
            fsize = media_khac.get("file_size") or 0
        else:
            return None

        if fsize and fsize > MAX_DOWNLOAD_MB * 1024 * 1024:
            return _with_cap(f"[Người dùng gửi {kind} '{name}' ({fsize // (1024 * 1024)}MB) nhưng "
                             f"Telegram bot chỉ cho tải file dưới {MAX_DOWNLOAD_MB}MB - không tải về được. "
                             "Hãy báo user và gợi ý cách gửi khác.]")
        try:
            r = await client.get(self._url("getFile"), params={"file_id": file_id})
            fp = ((r.json() or {}).get("result") or {}).get("file_path")
            if not fp:
                return _with_cap(f"[Người dùng gửi {kind} '{name}' nhưng không lấy được từ Telegram.]")
            rr = await client.get(f"{TG_API_BASE}/file/bot{self.token}/{fp}",
                                  timeout=httpx.Timeout(180.0))
            rr.raise_for_status()
            # download_dir nhận chat_id → file rơi vào inbox của ĐÚNG brain phiên người gửi
            chat = str((msg.get("chat") or {}).get("id", ""))
            ddir = self.download_dir(chat) if callable(self.download_dir) else self.download_dir
            d = Path(ddir) if ddir else Path("telegram-inbox")
            d.mkdir(parents=True, exist_ok=True)
            safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip() or "file"
            dest = d / safe
            i = 1
            while dest.exists():
                dest = d / f"{Path(safe).stem}_{i}{Path(safe).suffix}"
                i += 1
            await asyncio.to_thread(dest.write_bytes, rr.content)
            return _with_cap(f"[Người dùng gửi {kind} qua Telegram, gateway đã tải về: {dest}]")
        except Exception as e:
            return _with_cap(f"[Người dùng gửi {kind} qua Telegram nhưng tải về lỗi: "
                             f"{type(e).__name__}: {e}]")

    async def _handle_turn(self, client, chat, text, meta=None):
        is_unmentioned_grp = str((meta or {}).get("chat_type") or "") in ("group", "supergroup") and not (
            (meta or {}).get("mentioned") or (meta or {}).get("reply_to_bot")
        )
        if not is_unmentioned_grp:
            await self._typing(client, chat)
        files = []
        # Chờ dài mà đầu kia im hẳn thì người ta tưởng hỏng. Hai cách nói điều đó:
        #   - bot của CHỦ: một tin trạng thái gửi IM LẶNG, cập nhật theo tiến trình (đang gọi
        #     công cụ / nhận data / soạn trả lời), xong thì Ở LẠI thành một dòng vết gọn;
        #   - chế độ NGƯỜI THẬT: không tin nào cả, chỉ giữ chấm "đang nhập…" của Telegram.
        #
        # Trước 0.26.4 tin trạng thái bị XOÁ rồi mới gửi câu trả lời. Hai chỗ sai: người dùng
        # thấy một tin nhấp nháy rồi biến mất (đọc như lỗi, và ai đang đọc dở thì mất chữ), và
        # mỗi lượt nổ hai thông báo mà cái đầu chỉ nói "đang xử lý". Nay không xoá gì nữa.
        # Telegram KHÔNG có bề mặt nào hiện chữ tuỳ ý ngoài tin nhắn (`sendChatAction` chỉ nhận
        # một bộ hành động cố định, không nhận chữ), nên "hiện trạng thái mà không gửi tin" là
        # bất khả; thứ sửa được là đừng để tin nào biến mất và đừng nổ thông báo thừa.
        status_mid = None
        giu = None
        if self.giau_trang_thai:
            if not is_unmentioned_grp:
                giu = asyncio.create_task(self._giu_typing(client, chat))
        else:
            status_mid = await self._send_status(client, chat, "🤔 Nova đang xử lý…")
            if status_mid:
                _record_active_turn(str(chat), status_mid, text)
        _last = [0.0]
        t0 = time.monotonic()
        tools = []          # tên công cụ đã gọi trong lượt, giữ thứ tự, không trùng

        async def progress(txt):
            if self.giau_trang_thai:
                return              # đã có chấm "đang nhập…" chạy đều, không cần tin nào
            # Gom tên công cụ TRƯỚC cửa throttle. Throttle sinh ra để đỡ spam Telegram, không
            # phải để quên bớt việc đã làm: gom sau cửa thì mấy tool chạy nhanh (2 tool trong
            # cùng một giây) rụng khỏi dòng vết, và dòng vết là thứ nằm lại vĩnh viễn.
            ten = ten_tool(txt)
            if ten and ten not in tools:
                tools.append(ten)
            now = time.monotonic()
            if now - _last[0] < 2.5:      # throttle ~2.5s → không spam / dính rate-limit Telegram
                return
            _last[0] = now
            await self._typing(client, chat)
            # Chuỗi nói về công cụ thì hiện NHÃN đã rút gọn, không hiện nguyên chuỗi engine gửi
            # (Codex từng gửi cả câu lệnh shell dài vài dòng làm "tên").
            await self._edit_status(client, chat, status_mid,
                                    "⏳ " + (f"⚙ {ten}…" if ten else (txt or "Đang xử lý…")))

        try:
            try:
                reply = await self.answer_fn(text, meta, progress)
            except asyncio.CancelledError:
                # /stop: tin trạng thái ở lại nói rõ lượt này đã bị cắt, thay vì biến mất không
                # dấu vết rồi để người ta tự đoán câu hỏi của mình đã đi đâu.
                await self._edit_status(client, chat, status_mid, "⏹ Đã dừng.")
                return   # /stop sẽ tự báo, không gửi trùng
            except Exception as e:
                print(f"[telegram lượt hỏng] {type(e).__name__}: {e}", file=sys.stderr)
                # Chế độ người thật: trục trặc kỹ thuật không gửi gì cho khách (chủ repo 15/10/2026).
                # Lỗi đã vào stderr; chủ và người trực được báo ở tầng chatbot_runtime.
                reply = (_im_khi_hong() if self.giau_trang_thai
                         else f"⚠ Lỗi: {type(e).__name__}: {e}")
            im_lang = False
            reply_markup = None
            if isinstance(reply, dict):
                files = reply.get("files") or []
                reply_markup = reply.get("reply_markup")
                # Im lặng CÓ CHỦ Ý (bot không được phép mở miệng ở nhóm này) khác hẳn câu trả lời
                # rỗng vì hỏng. Không phân biệt thì cả hai cùng ra "(không có nội dung)" - vừa lộ
                # với người ngoài, vừa che mất lượt hỏng thật.
                im_lang = bool(reply.get("im_lang"))
                reply = reply.get("text") or reply.get("reply") or ""
            # Chốt tin trạng thái thành dòng vết rồi ĐỂ NGUYÊN ĐÓ. Câu trả lời đi sau, là một
            # tin MỚI có chuông - nên thông báo trên điện thoại hiện đúng nội dung trả lời.
            await self._edit_status(client, chat, status_mid,
                                    self._dong_vet(tools, time.monotonic() - t0))
            if im_lang and not str(reply or "").strip() and not files:
                return
            # Nếu câu trả lời chỉ là ![](local-path) và file đã được tách để gửi riêng, không gửi
            # thêm tin "(không có nội dung)" trước ảnh.
            if str(reply or "").strip() or not files:
                await self._send(client, chat, reply, reply_markup=reply_markup)
                if str(chat).startswith("-"):
                    now_ts = time.time()
                    if not hasattr(self, "_group_last_spoke"):
                        self._group_last_spoke = {}
                    self._group_last_spoke[str(chat)] = now_ts
                    if not self.giau_trang_thai:
                        if not hasattr(sys, "_javis_group_last_spoke"):
                            sys._javis_group_last_spoke = {}
                        sys._javis_group_last_spoke[str(chat)] = now_ts
                    sender_uid = str((meta or {}).get("user_id") or "")
                    if sender_uid:
                        if not hasattr(self, "_group_follow_up"):
                            self._group_follow_up = {}
                        self._group_follow_up[(str(chat), sender_uid)] = now_ts
                        if not self.giau_trang_thai:
                            if not hasattr(sys, "_javis_group_follow_up"):
                                sys._javis_group_follow_up = {}
                            sys._javis_group_follow_up[(str(chat), sender_uid)] = now_ts
            # Gửi file SAU câu trả lời để thứ tự đọc tự nhiên (text trước, đính kèm sau)
            for f in files:
                fpath, fcap = (f.get("path"), f.get("caption", "")) if isinstance(f, dict) else (f, "")
                ok, err = await self.send_file(fpath, fcap, chat=chat)
                if not ok:
                    print(f"[telegram gửi file] {fpath}: {err}", file=sys.stderr)
                    if not self.giau_trang_thai:
                        await self._send(client, chat,
                                         f"⚠ Không gửi được file {Path(str(fpath)).name}: {err}")
        finally:
            if status_mid:
                _clear_active_turn(str(chat))
            if giu:
                giu.cancel()

    async def _loop(self):
        async with httpx.AsyncClient(timeout=httpx.Timeout(40.0)) as client:
            try:
                r = await client.get(self._url("getUpdates"), params={"offset": -1, "timeout": 0})
                res = r.json().get("result", [])
                if res:
                    self.offset = res[-1]["update_id"] + 1
            except Exception:
                pass
            try:
                # Webhook bật thì getUpdates trả 409 → xoá webhook trước khi long-poll (no-op nếu không có).
                await client.post(self._url("deleteWebhook"))
            except Exception as e:
                print(f"[telegram deleteWebhook] {e}", file=sys.stderr)
            await self._hoi_danh_tinh(client)
            await self._day_menu_lenh(client)
            await self._recover_active_turns(client)
            print(f"[telegram] bot started (chat_id={','.join(self.chat_ids) or 'mọi người'})", file=sys.stderr)
            self.status = "polling"
            while not self._stop:
                try:
                    r = await client.get(self._url("getUpdates"), params={"offset": self.offset, "timeout": 25})
                    data = r.json()
                    if not data.get("ok"):
                        if data.get("error_code") == 409:
                            self.status = "conflict"
                            self.last_error = data.get("description") or localefmt.chu(
                                "409 - token bị poll nơi khác hoặc còn webhook.",
                                "409 - the token is being polled elsewhere or a webhook is still set.")
                            print("[telegram] 409 CONFLICT - cùng token đang poll ở nơi khác. Chỉ chạy 1 nơi.", file=sys.stderr)
                            await asyncio.sleep(20)
                        else:
                            self.status = "error"
                            self.last_error = data.get("description") or localefmt.chu("getUpdates lỗi", "getUpdates failed")
                            print(f"[telegram] getUpdates lỗi: {data.get('description')}", file=sys.stderr)
                            await asyncio.sleep(10)
                        continue
                    self.status = "polling"; self.last_error = ""
                    # Danh tính hỏng lúc khởi động thì hỏi lại mỗi phút. Mạng rớt đúng giây
                    # khởi động là chuyện thường, và không có nhánh này thì bot điếc trong nhóm
                    # cho tới khi có người nghĩ ra việc tắt bật lại nó.
                    if not self.bot_id and time.monotonic() - self._lan_hoi_danh_tinh > 60:
                        await self._hoi_danh_tinh(client, lan=1)
                    for upd in data.get("result", []):
                        self.offset = upd["update_id"] + 1
                        t = asyncio.create_task(self._process_update(client, upd))
                        self._update_tasks.add(t)
                        t.add_done_callback(self._update_tasks.discard)
                except Exception as e:
                    print(f"[telegram loop] {type(e).__name__}: {e}", file=sys.stderr)
                    await asyncio.sleep(5)
            print("[telegram] bot stopped", file=sys.stderr)

    async def _process_update(self, client, upd):
        """Xử lý từng update độc lập trong task riêng:
        - Không làm nghẽn vòng lặp polling getUpdates khi tải file/ảnh lớn.
        - Tách riêng Quick Chat Router (phản hồi tức thì) và Background Media Worker (render ngầm)."""
        try:
            cq = upd.get("callback_query")
            if cq:
                await self._handle_callback(client, cq)
                return
            msg = upd.get("message") or upd.get("edited_message") or {}
            chat = str((msg.get("chat") or {}).get("id", ""))
            if not chat:
                return
            # Tin dịch vụ đi TRƯỚC whitelist: "bot vừa bị thả vào nhóm nào" là
            # chuyện phải biết kể cả (nhất là) khi nhóm đó chưa được cho phép.
            await self._bao_su_kien(msg)

            # Tự động cập nhật ID mới khi nhóm nâng cấp lên siêu nhóm (supergroup)
            migrate_to = str(msg.get("migrate_to_chat_id") or "")
            if migrate_to and chat in self.chat_ids:
                if migrate_to not in self.chat_ids:
                    self.chat_ids.append(migrate_to)
                    _persist_group_chat_id(migrate_to)

            user_id = str((msg.get("from") or {}).get("id", ""))
            chat_type = str((msg.get("chat") or {}).get("type") or "")
            is_group = chat_type in ("group", "supergroup", "channel")

            if self.chat_ids and chat not in self.chat_ids:
                _refresh_chat_ids_from_settings(self.chat_ids)
            if self.chat_ids and chat not in self.chat_ids:
                admin_ids = [x for x in self.chat_ids if not x.startswith("-")]
                if user_id and user_id in admin_ids:
                    self.chat_ids.append(chat)
                    _persist_group_chat_id(chat)
                    print(f"[telegram] Admin {user_id} đã kích hoạt chat/nhóm {chat}", file=sys.stderr)
                    new_members = msg.get("new_chat_members") or []
                    bot_added = bool(self.bot_id) and any((u or {}).get("id") == self.bot_id for u in new_members)
                    u_tag = f"@{self.bot_username}" if self.bot_username else "@novaagentbot"
                    if bot_added:
                        await self._send(client, chat, f"🎉 Xin chào cả nhóm! Em là Nova. Nhóm đã được Quản trị viên kích hoạt thành công.\n\n👉 Để tương tác với em, mọi người hãy tag {u_tag} hoặc reply trực tiếp vào tin nhắn của em nhé!")
                        return
                    else:
                        await self._send(client, chat, f"🎉 Nhóm đã được Quản trị viên kích hoạt quyền sử dụng Nova thành công!\n\n👉 Từ bây giờ, tất cả thành viên trong nhóm đều có thể tương tác với em bằng cách tag {u_tag} hoặc reply tin nhắn của em nhé.")
                else:
                    if is_group:
                        await self._send(client, chat, f"Bạn không có quyền dùng bot Nova này (ID nhóm: {chat}). Vui lòng nhờ Quản trị viên nhắn tin hoặc tag bot trong nhóm để kích hoạt nhé ạ.")
                    else:
                        await self._send(client, chat, "Bạn không có quyền dùng bot Nova này.")
                    return

            raw_text_or_cap = (msg.get("text") or msg.get("caption") or "").strip()
            owner_bot = getattr(sys, "_javis_owner_tg_bot", None) or getattr(
                sys.modules.get("main") or sys.modules.get("__main__"), "_TG_BOT", None
            )
            relayed_mids = getattr(sys, "_javis_relayed_group_mids", None)
            if is_group and self.giau_trang_thai and owner_bot is not None and not getattr(owner_bot, "doc_moi_tin_nhom", False):
                if not (self._co_nhac_ten(msg) or self._la_reply_bot(msg)):
                    mid_key = (chat, msg.get("message_id"))
                    if mid_key[1] and relayed_mids is not None and mid_key not in relayed_mids and TelegramBot._la_follow_up_nhom(owner_bot, msg):
                        relayed_mids.add(mid_key)
                        if len(relayed_mids) > 500:
                            relayed_mids.clear()
                        asyncio.create_task(TelegramBot._relay_from_peer_bot(owner_bot, msg))
            if is_group and not (self.doc_moi_tin_nhom or self._co_nhac_ten(msg) or self._la_reply_bot(msg) or self._la_follow_up_nhom(msg) or raw_text_or_cap.startswith("/")):
                return

            text = (msg.get("text") or "").strip()
            caption = (msg.get("caption") or "").strip()

            # 1. Nhánh có TỆP ĐÍNH KÈM (Media Ingestion qua QuickChatRouter)
            media_info = self.media_router.detect_media(msg) if self.media_router else None
            if media_info:
                is_heavy = self.media_router.is_heavy_media_task(media_info, caption) if self.media_router else False
                # Gửi ACK tức thì (< 500ms) để người dùng nắm được ngay trạng thái
                if self.media_router:
                    await self.media_router.send_immediate_ack(self, client, chat, media_info, is_heavy, caption)
                # Tải file về inbox (chạy trong task riêng không làm nghẽn polling loop)
                ingested = await self._ingest_attachment(client, msg) or ""
                # Nếu là tác vụ render / video nặng -> Giao cho Background Media Worker xử lý ngầm
                if is_heavy and self.media_worker:
                    m_path = re.search(r"tải về:\s*([^\]\n]+)", ingested)
                    if m_path:
                        dl_path = Path(m_path.group(1).strip())
                        if dl_path.exists():
                            self.media_worker.submit_task(self, client, chat, dl_path, caption, self._build_meta(msg))
                            return
                text = _caption_command_text(ingested, caption)
            else:
                # 2. Nhánh TIN CHỮ / TIN THƯỜNG / REPLY
                if not text and msg.get("contact"):
                    c_phone = str((msg.get("contact") or {}).get("phone_number") or "").strip()
                    if c_phone:
                        text = f"Số điện thoại của tôi là: {c_phone}"

                # Trả lời vào một ẢNH / FILE (.docx, .pdf...) rồi gọi bot ("@bot xem giúp file này")
                anh_rep = self._anh_cua_tin_duoc_tra_loi(msg)
                if anh_rep:
                    rep_media = self.media_router.detect_media(anh_rep) if self.media_router else None
                    if rep_media and self.media_router:
                        rep_heavy = self.media_router.is_heavy_media_task(rep_media, text)
                        await self.media_router.send_immediate_ack(self, client, chat, rep_media, rep_heavy, text)
                    phu = await self._ingest_attachment(client, anh_rep) or ""
                    if phu:
                        if rep_media and self.media_router and self.media_router.is_heavy_media_task(rep_media, text) and self.media_worker:
                            m_path = re.search(r"tải về:\s*([^\]\n]+)", phu)
                            if m_path:
                                dl_path = Path(m_path.group(1).strip())
                                if dl_path.exists():
                                    self.media_worker.submit_task(self, client, chat, dl_path, text, self._build_meta(msg))
                                    return
                        text = (text + "\n" + phu).strip()
                else:
                    rep = msg.get("reply_to_message") or {}
                    rep_txt = str(rep.get("text") or rep.get("caption") or "").strip()
                    if rep_txt and not self._la_reply_bot(msg):
                        rep_from = rep.get("from") or {}
                        rep_name = " ".join(x for x in (rep_from.get("first_name", ""), rep_from.get("last_name", "")) if x).strip() or "Người dùng"
                        text = f"[Nội dung tin nhắn được reply từ {rep_name}: {rep_txt}]\n{text}"

            if not text:
                return

            await self._dispatch(client, chat, text, self._build_meta(msg))
        except Exception as e:
            print(f"[telegram _process_update] {type(e).__name__}: {e}", file=sys.stderr)

    async def _handle_callback(self, client, cq):
        """Xử lý bấm nút inline: trả lời callback (tắt spinner) + sửa tin để hiện bước kế."""
        cq_id = cq.get("id")
        data = cq.get("data") or ""
        msg = cq.get("message") or {}
        chat = str((msg.get("chat") or {}).get("id", ""))
        mid = msg.get("message_id")
        user_id = str((cq.get("from") or {}).get("id", ""))
        if self.chat_ids and chat not in self.chat_ids:
            _refresh_chat_ids_from_settings(self.chat_ids)
        if self.chat_ids and chat not in self.chat_ids:
            admin_ids = [x for x in self.chat_ids if not x.startswith("-")]
            if user_id and user_id in admin_ids:
                self.chat_ids.append(chat)
                _persist_group_chat_id(chat)
                print(f"[telegram callback] Admin {user_id} đã kích hoạt chat/nhóm {chat}", file=sys.stderr)
            else:
                try:
                    await client.post(self._url("answerCallbackQuery"),
                                      json={"callback_query_id": cq_id, "text": "Không có quyền"})
                except Exception:
                    pass
                return
        res = await self.callback_fn(data, chat) if self.callback_fn else None
        # luôn answer để Telegram tắt vòng xoay; alert hiện toast nếu có
        try:
            await client.post(self._url("answerCallbackQuery"),
                              json={"callback_query_id": cq_id, "text": (res or {}).get("alert", "")})
        except Exception as e:
            print(f"[telegram answerCallback] {e}", file=sys.stderr)
        if not res or "text" not in res:
            return
        payload = {"chat_id": chat, "message_id": mid, "text": res["text"]}
        rm = res.get("reply_markup")
        if rm is not None:
            payload["reply_markup"] = rm   # bỏ trống → gỡ bàn phím nút (khi chọn xong/đóng)
        try:
            await client.post(self._url("editMessageText"), json=payload)
        except Exception as e:
            print(f"[telegram editMessage] {e}", file=sys.stderr)
        if res.get("extra_reply"):
            try:
                await self._send(client, chat, res["extra_reply"], res.get("extra_reply_markup"))
            except Exception as e:
                print(f"[telegram extra_reply] {e}", file=sys.stderr)

    def start(self):
        self._stop = False
        self.status = "starting"
        if not self._task or self._task.done():
            self._task = asyncio.create_task(self._loop())

    def stop(self):
        self._stop = True
        self.status = "stopped"
        for t in list(self._current.values()):
            if t and not t.done():
                t.cancel()
        self._current.clear()
        self._cho.clear()
        if self._task:
            self._task.cancel()
            self._task = None
