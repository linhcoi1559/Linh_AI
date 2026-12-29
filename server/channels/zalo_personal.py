"""Kênh Zalo CÁ NHÂN: tài khoản đã quét QR ở trang Kết nối (MCP `javis-zalo`). Đọc tin bằng
vòng cursor ở `zalo_personal_channel`, gửi tin bằng tool `zalo_send_message` của chính MCP đó.

Gửi từ kênh này là gửi DƯỚI DANH TÍNH CHỦ (không phải bot), nên Hộp thư nói rõ điều đó ở ô
soạn tin; ngoài ra nó là một kênh như mọi kênh khác, không có mục riêng nào trên giao diện.

Từ 0.64.80 kênh này gắn được Bot chuyên trách (lớp `Transport` cuối file). Bot tự trả lời và tự
quyết có nên trả lời không; các rào nằm ở `Transport.xu_ly`. Từ 0.64.82 bot còn đứng được trong
NHÓM đã cho phép: trả lời khi được tag/reply, hoặc (chế độ Tự đánh giá) khi tin là một câu hỏi
mà tài liệu của bot trả lời được, xem `chatbot_tu_dong`. Từ 0.65.7 trong nhóm bot tự tag người nó đang trả lời (`gui(..., mention=)`).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from typing import Dict, List, Optional

from channels import KenhSpec
import localefmt
import zalo_markup

SPEC = KenhSpec(
    id="zalo_personal", nhan="Zalo cá nhân", kind="account", logo="zalo", mau="#0068FF",
    tom_tat="Tài khoản Zalo của chính bạn. Bot trực thì tự trả lời chat riêng và nhóm đã cho phép, dưới tên bạn.",
    nang_luc={"nhom": True, "gui_chu": True, "gui_file": True},
)


def la_bot_noi_bo(sender_id: Any, sender_name: Any = "") -> bool:
    """Kiểm tra xem người gửi có phải là tài khoản AI Bot nội bộ (Tracky / Mỹ Linh...) hay không."""
    try:
        import zalo_personal_channel as _zc
        if hasattr(_zc, "la_bot_noi_bo"):
            return _zc.la_bot_noi_bo(sender_id, sender_name)
    except Exception:
        pass
    sid = str(sender_id or "").strip()
    sname = str(sender_name or "").lower().strip()
    if sid in ("629006930701593647", "696990319124960686"):
        return True
    if any(k in sname for k in ("tracky nguyen", "tracky", "mỹ linh", "my linh", "tro ly tracky", "bot my linh", "tro ly sep nam")):
        return True
    return False


def cau_vao_nhom(ev: dict) -> str:
    """What the Agent reads when someone joins a group (0.84.2). Written for the model, so Vietnamese like the
    rest of the bot prompts. It says plainly this is an event and not a message, gives the join time Zalo
    reported, and tells the Agent to stay silent unless its own instructions cover newcomers: Javis has no
    greeting of its own, so a bot whose owner never asked for one must not start greeting people."""
    from datetime import datetime
    md = (ev.get("metadata") or {}).get("member_join") or {}
    ten = str(ev.get("sender_name") or "").strip() or str(ev.get("sender_id") or "").strip() or "Một người"
    try:
        luc = datetime.fromtimestamp(float(md.get("time") or ev.get("created_at") or time.time()), localefmt.tz())
        gio = luc.strftime("%H:%M ngày %d/%m/%Y")
    except (TypeError, ValueError, OverflowError, OSError):
        gio = ""
    if md.get("added_by_me"):
        cach = ", do chính tài khoản này thêm vào"
    elif md.get("added_by"):
        cach = ", do một thành viên khác thêm vào"
    else:
        cach = ""
    return (f"[Sự kiện nhóm, KHÔNG phải tin nhắn: {ten} vừa vào nhóm"
            + (f" lúc {gio}" if gio else "") + cach + ". "
            "Làm đúng theo chỉ dẫn của bạn về người mới vào nhóm; câu bạn gửi sẽ tự tag người này. "
            "Chỉ dẫn của bạn không nói gì về người mới vào nhóm thì trả đúng [IM_LANG].]")


def tai_khoan():
    import zalo_personal_channel
    return zalo_personal_channel.tai_khoan()


def bat(account_id: str, on: bool) -> dict:
    import zalo_personal_channel
    return zalo_personal_channel.bat(account_id, on)


async def nhap_lich_su(account_id: str) -> dict:
    """Nhập tin cũ (khoảng 2 tuần javis-zalo giữ được) vào Hộp thư, xem `zalo_personal_channel.nhap_lich_su`."""
    import zalo_personal_channel
    return await zalo_personal_channel.nhap_lich_su(account_id)


def trang_thai() -> dict:
    import zalo_personal_channel
    return zalo_personal_channel.trang_thai()


# ---- tag người được trả lời (0.65.6) -----------------------------------------------------------
# Tool gửi tin của MCP chỉ nhận chữ nên không tag được ai. Trong nhóm, bot trả lời ai thì tag đúng người đó
# bằng chính CLI `zalo-agent-cli` (`msg send --mention`), xem `zalo_cli`. Không có công tắc nào: tag hỏng
# thì tin vẫn đi như cũ, chỉ mất cái tag.
TAG_TIMEOUT = 40            # giây: gửi một dòng chữ mà quá thế là bất thường; gồm cả lần đầu npx nạp package
TAG_FAIL_LIMIT = 3          # từng đó lần tag hỏng LIÊN TIẾP thì nghỉ, khỏi lần nào cũng trả thêm vài giây cho một thứ đang hỏng
TAG_PAUSE = 600             # giây nghỉ tag sau khi hỏng liên tiếp; tin vẫn đi bằng MCP như cũ
# Trần một tin (0.171.2). Zalo từ chối cả tin quá dài (quanh 2000 ký tự) và khách không nhận được gì: chủ repo
# 16/10/2026 gặp lần thứ ba, hai lần trước ở khách Khang Duy Dao. 1500 chừa chỗ cho "@Tên" khi tag trong nhóm.
TIN_TOI_DA = 1500
NGHI_GIUA_DOAN = 1.2        # giây nghỉ giữa hai đoạn của một câu trả lời dài, cho giống người gõ và giữ thứ tự
# Chỗ cắt tốt theo thứ tự ưu tiên: hết đoạn văn, hết dòng, hết câu, rồi mới tới khoảng trắng.
_CHO_CAT = (re.compile(r"\n\s*\n"), re.compile(r"\n"), re.compile(r"[.!?…:;](?=\s)"), re.compile(r"\s"))
_TAG_STATE: dict = {}       # conn_id -> {"fails": số lần hỏng liên tiếp, "until": giờ hết nghỉ}
# "Đang soạn tin" while the bot writes a private reply (0.413.0, owner 30/10/2026: customers should not be able to tell
# the bot from a person). Needs the MCP tool `zalo_send_typing` (javis-zalo >= 1.9.0); an older MCP answers "tool not
# found" and the indicator is simply skipped for TYPING_OFF seconds, the reply itself never waits on it.
TYPING_TOOL = "zalo_send_typing"
TYPING_DELAY = 1.5          # seconds: a turn that ends quickly (silence, takeover) never shows the indicator
TYPING_EVERY = 4.0          # Zalo drops the indicator after a few seconds without a new event
TYPING_OFF = 3600           # seconds without trying again once the MCP lacks the tool
_TYPING_OFF_UNTIL: dict = {}  # conn_id -> time the indicator may be tried again
# Groups (owner request 09/11/2026, a bot used as an advisor in a company group: 20 to 30 seconds of silence read as
# "the bot did not hear"): the indicator starts only once the turn is really going to be answered, i.e. after the
# reply-policy judge said "reply" and the chat is not taken over (`chatbot_runtime` calls `meta["_on_compose"]`), and
# lasts until the reply is sent. Most group messages end in silence by design, so it never starts before that point.
# Each bot can switch it off on the Chatbot page (`group_typing`, on when never set).
_TOOL_MISSING = ("not found", "unknown tool", "no such tool")
_UID_RE = re.compile(r"\d{3,25}")


def _utf16_len(s: str) -> int:
    """Zalo (như JavaScript) đo vị trí chữ theo đơn vị UTF-16: emoji chiếm 2, khác ký tự Python."""
    return len(s.encode("utf-16-le")) // 2


def tagged_text(text: str, name: str) -> tuple:
    """`(chữ gửi đi, vị trí, độ dài)` của đoạn tag người tên `name`.

    Model đã tự viết "@Tên" thì tag đúng chỗ đó (khỏi tag hai lần), chưa thì đặt "@Tên " ở ĐẦU tin. Tên phải kết thúc ở ranh giới
    chữ: "@Quý" không được ăn vào đầu "@Quýnh".
    """
    tok = "@" + name
    m = re.search(re.escape(tok) + r"(?!\w)", text, re.IGNORECASE)
    if m:
        return text, _utf16_len(text[:m.start()]), _utf16_len(text[m.start():m.end()])
    return tok + " " + text, 0, _utf16_len(tok)


def _bo_dau(s: str) -> str:
    """Lowercase without Vietnamese diacritics, SAME length as the input (one char in, one out), so a
    match found on this form maps back to the same positions in the real text."""
    import unicodedata
    out = []
    for ch in s:
        if ch in "đĐ":
            out.append("d")
            continue
        base = unicodedata.normalize("NFD", ch)[0]
        out.append(base.lower() if len(base) == 1 else ch.lower())
    return "".join(out)


def tag_ten_trong_cau(text: str, danh_ba, bo_qua=(), chiem=()) -> list:
    """`[(pos, uid, len)]` (UTF-16 units) for every "@Name" in `text` that names someone in `danh_ba`.

    Field report 2026-10-14: a bot told to tag "@Minh Quý" and "@Phạm Đại" wrote both names, but only
    the person it was answering got a real Zalo tag; the others were plain text and Zalo notified no
    one. `danh_ba` is `[{uid, name}]` (conversations.group_speakers: everyone who has written in the
    group). Longest names are tried first ("@Minh Quý Phạm" beats "@Minh Quý"), case and diacritics
    are ignored ("@minh quy" still tags), a name must end on a word boundary, and `bo_qua` holds uids
    already tagged (the person being answered) or never to tag (the account itself).

    `chiem` holds `(pos, len)` stretches that already carry a tag (the person being answered). An "@" inside one is
    skipped: "@Tuan Fernel" must not also become "@Tuan" for another member (0.331.0, see `_khong_chong`)."""
    import re as _re
    ten = []
    for d in danh_ba or []:
        uid = str((d or {}).get("uid") or "").strip()
        name = " ".join(str((d or {}).get("name") or "").split())
        if _UID_RE.fullmatch(uid) and len(name) >= 2 and uid not in bo_qua:
            ten.append((_bo_dau(name), uid, len(name)))
    if not ten or "@" not in text:
        return []
    ten.sort(key=lambda x: -x[2])
    chuan = _bo_dau(text)
    ra, da_tag = [], set(bo_qua)
    for m in _re.finditer("@", text):
        i = m.start() + 1
        at = _utf16_len(text[:m.start()])
        if any(p <= at < p + n_ for p, n_ in chiem):
            continue
        for key, uid, n in ten:
            if uid in da_tag or chuan[i:i + n] != key:
                continue
            nxt = text[i + n:i + n + 1]
            if nxt and (nxt.isalnum() or nxt == "_"):
                continue
            ra.append((_utf16_len(text[:m.start()]), uid, _utf16_len(text[m.start():i + n])))
            da_tag.add(uid)
            break
    return ra


def _khong_chong(specs) -> list:
    """`[(pos, uid, len)]` with no two tags over the same text, sorted by position. The first claim wins.

    Field report 2026-10-26: the reply tag covered "@Tuan Fernel" and the name finder also tagged "@Tuan" at the same
    spot for another member. Zalo on a computer drew one tag; Zalo on a phone laid the second tag over the markup
    of the first and showed `@Tuannntion href="zm://Profile/..._mention">@Tuan Fernel</a_mention>` as text."""
    giu = []
    for pos, uid, ln in specs:
        if all(pos + ln <= p or p + n <= pos for p, _u, n in giu):
            giu.append((pos, uid, ln))
    return sorted(giu)


def _danh_ba_nhom(conn_id: str, chat_id: str) -> list:
    """Everyone who has written in this group, from the inbox store (instant, no network call)."""
    try:
        import conversations
        return conversations.group_speakers(f"zalo_personal:{conn_id}", str(chat_id))
    except Exception as e:      # noqa: BLE001 - no directory = only the answered person gets tagged
        print(f"[zalo-personal] danh bạ nhóm lỗi: {type(e).__name__}: {e}", file=sys.stderr)
        return []


def _clean_mention(mention) -> tuple:
    """`(uid, tên)` dùng được, hoặc `("", "")`. uid phải là số (nó đi vào tham số lệnh); tên chưa biết thì không có gì để tô."""
    if not isinstance(mention, dict):
        return "", ""
    uid = str(mention.get("uid") or "").strip()
    name = " ".join(str(mention.get("name") or "").split())[:80]
    if not _UID_RE.fullmatch(uid) or not name:
        return "", ""
    return uid, name


def _tag_paused(conn_id: str) -> bool:
    return time.time() < float((_TAG_STATE.get(conn_id) or {}).get("until") or 0)


def _tag_result(conn_id: str, ok: bool) -> None:
    st = _TAG_STATE.setdefault(conn_id, {"fails": 0, "until": 0})
    if ok:
        st["fails"], st["until"] = 0, 0
        return
    st["fails"] += 1
    if st["fails"] >= TAG_FAIL_LIMIT:
        st["fails"], st["until"] = 0, time.time() + TAG_PAUSE
        print(f"[zalo-personal] gửi qua CLI (tag người, định dạng) hỏng {TAG_FAIL_LIMIT} lần liên tiếp, nghỉ "
              f"{TAG_PAUSE // 60} phút (tin vẫn gửi như thường)", file=sys.stderr)


def _style_args(styles) -> list:
    """`--style` arguments of `javis-zalo msg send` for `zalo_markup.to_zalo` styles (positions in UTF-16 units)."""
    specs = [f"{int(a)}:{int(n)}:{name}" for a, n, name in styles or () if int(n) > 0 and name in zalo_markup.STYLE_NAMES]
    return ["--style"] + specs if specs else []


async def _send_styled(conn: dict, chat_id: str, text: str, loai: int, styles) -> Optional[tuple]:
    """Send one message WITH text styles (bold, colours...) through `javis-zalo msg send --style` (0.413.0): the MCP
    send tool took plain text only before javis-zalo 1.9.0. Returns `(ok, error)` once there is an outcome, or None when
    nothing was sent and the caller should send the plain text through the MCP. A timeout is an outcome (the CLI may
    have sent it already), like `_send_tagged`."""
    import zalo_cli
    home = zalo_cli.home_of(conn)
    cid = str(conn.get("id") or "")
    args = _style_args(styles)
    if not home or not args or _tag_paused(cid):
        return None
    ok, _data, err = await zalo_cli.run_cli(
        {"home": home}, ["msg", "send"], [chat_id, text], ["-t", str(int(loai))] + args, timeout=TAG_TIMEOUT)
    if ok:
        _tag_result(cid, True)
        return True, ""
    _tag_result(cid, False)
    if zalo_cli.is_timeout(err):
        return False, f"không rõ tin có định dạng đã đi chưa ({err})"
    print(f"[zalo-personal] gửi có định dạng lỗi, gửi lại chữ thường: {err[:200]}", file=sys.stderr)
    return None


async def _send_tagged(conn: dict, chat_id: str, text: str, mention, styles=()) -> Optional[tuple]:
    """Gửi một tin nhóm CÓ TAG. Trả `(ok, lỗi)` khi đã có kết cục, hoặc None khi chưa gửi gì và người gọi nên gửi thường.

    Hết giờ là kết cục KHÔNG RÕ: CLI có thể đã gửi xong mới bị giết. Gửi lại bằng đường khác thì có thể thành hai tin dưới tên chủ trong
    nhóm, còn không gửi lại thì cùng lắm thiếu một câu (và Hộp thư/nhật ký bot ghi lỗi), nên hết giờ trả lỗi chứ không rơi về gửi thường.
    """
    import zalo_cli
    import zalo_personal_channel as zc
    uid, name = _clean_mention(mention)
    home = zalo_cli.home_of(conn)
    cid = str(conn.get("id") or "")
    if not home or _tag_paused(cid):
        return None
    if os.name == "nt" and zalo_cli.direct_command() is None and ("\n" in str(text or "") or "\r" in str(text or "")):
        zalo_cli.start_install()
        return None
    final, specs = text, []
    if uid:
        final, pos, ln = tagged_text(text, name)
        specs.append((pos, uid, ln))
    # Every other "@Name" the message carries (0.123.0), never the account itself, never inside the reply tag.
    minh = str((zc._ID_MINH.get(cid) or {}).get("uid") or "")
    specs += tag_ten_trong_cau(final, _danh_ba_nhom(cid, chat_id), bo_qua={u for u in (uid, minh) if u},
                               chiem=[(p, n) for p, _u, n in specs])
    if not specs:
        return None
    specs = _khong_chong(specs)
    # "@Name " put in front of the text moves every style by its length.
    lech = _utf16_len(final) - _utf16_len(text)
    styles = [(a + lech, n, name) for a, n, name in styles or ()]
    # Tiếng vọng của tin có tag mang cả "@Tên": nhớ luôn bản này, không thì vòng đọc tưởng chủ vừa tự tay nhắn và bot im 10 phút.
    zc.ghi_da_gui(cid, chat_id, final)
    ok, _data, err = await zalo_cli.run_cli(
        {"home": home}, ["msg", "send"], [chat_id, final],
        ["-t", "1", "--mention"] + [f"{p}:{u}:{n}" for p, u, n in specs] + _style_args(styles), timeout=TAG_TIMEOUT)
    if ok:
        _tag_result(cid, True)
        return True, ""
    _tag_result(cid, False)
    if zalo_cli.is_timeout(err):
        return False, f"không rõ tin có tag đã đi chưa ({err})"
    print(f"[zalo-personal] gửi có tag lỗi, gửi lại không tag: {err[:200]}", file=sys.stderr)
    return None


def cat_tin(text: str, toi_da: int = TIN_TOI_DA) -> list:
    """Cắt một câu trả lời dài thành các đoạn không quá `toi_da` ký tự (0.171.2).

    Cắt ở chỗ hết đoạn văn trước, rồi hết dòng, hết câu, cuối cùng là khoảng trắng: không cắt giữa chữ,
    và không cắt giữa một link (link không có khoảng trắng). Chỉ khi cả cửa sổ không có khoảng trắng nào
    (một chuỗi dài liền) mới cắt cứng. Chỗ cắt nằm ở nửa sau cửa sổ, kẻo đoạn đầu cụt lủn."""
    con = str(text or "").strip()
    if len(con) <= toi_da:
        return [con] if con else []
    ra = []
    while len(con) > toi_da:
        cua_so = con[:toi_da + 1]
        cat = 0
        for mau in _CHO_CAT:
            vt = [m.end() for m in mau.finditer(cua_so) if toi_da // 2 <= m.end() <= toi_da]
            if vt:
                cat = vt[-1]
                break
        if not cat:
            cat = toi_da
        doan = con[:cat].strip()
        if doan:
            ra.append(doan)
        con = con[cat:].strip()
    if con:
        ra.append(con)
    return ra


async def gui(tk: dict, chat_id: str, text: str, chat_type: str = "private", mention=None):
    """Gửi qua MCP: `threadId`, `text` và kiểu cuộc chat (0 = chat riêng, 1 = nhóm).

    `mention={"uid", "name"}` (chỉ có nghĩa trong nhóm): tag người đó, xem `_send_tagged`.

    Khoá kiểu cuộc chat mà MCP javis-zalo (và zalo-agent-cli 1.6.2 trước nó) THẬT SỰ đọc là `threadType` (mcp-tools.js), không
    phải `type` như tài liệu mcp-guide ghi. MCP bỏ qua khoá lạ mà không báo lỗi, nên gửi `type` một
    mình thì tin nhóm đi như chat riêng và Zalo không giao được (chủ thấy bot trả lời trong Hộp thư
    mà nhóm im, 29/09/2026). Gửi cả hai: `threadType` cho bản đang ghim, `type` cho bản khác
    đọc theo tài liệu; khoá thừa bị MCP bỏ qua.
    """
    import zalo_personal_channel
    # Bỏ triệt để dấu chấm than (!) theo yêu cầu của chủ: người thật chat Zalo không dùng dấu chấm than, nhìn rất máy móc / AI
    text = re.sub(r"[!！]+", "", str(text or "")).strip()
    conn = zalo_personal_channel.ket_noi_theo_id(str(tk.get("id") or tk.get("external_id") or ""))
    if not conn:
        return False, localefmt.chu("tài khoản Zalo này không còn ở trang Kết nối (hoặc đang tắt)",
                                     "this Zalo account is no longer on the Connections page (or is turned off)")
    # Zalo shows its own tag markup as plain code (2026-10-19): keep only the "@Name", which `_send_tagged` turns into a real tag.
    sach = zalo_personal_channel.strip_mention_markup(text)
    if sach != str(text or ""):
        # The caller remembered the raw text as our echo; remember the cleaned one too, or the read loop takes it for the owner.
        try:
            zalo_personal_channel.ghi_da_gui(str(conn.get("id") or ""), str(chat_id), sach)
        except Exception:      # noqa: BLE001 - worst case one duplicate line in the inbox
            pass
    text = sach
    # Several short messages the bot chose to send (0.281.0, bot_split): each part is its own message, and a part
    # still longer than `TIN_TOI_DA` is cut as before. Without the marker this is exactly the old single split.
    import bot_split
    doan = [d for p in (bot_split.parts(text) or [str(text or "")]) for d in (cat_tin(p) or [])] or [str(text or "")]
    if len(doan) == 1:
        return await _gui_mot(conn, chat_id, doan[0], chat_type, mention)
    # Tin dài: gửi lần lượt từng đoạn. Mỗi đoạn về vòng đọc như một tin riêng, nên phải nhớ TỪNG đoạn là
    # tiếng vọng (người gọi chỉ nhớ cả câu). Thiếu bước này thì đoạn hai trở đi bị coi là chủ nhắn tay: Hộp thư
    # hiện đôi và bot im TAY_IM giây.
    cid = str(conn.get("id") or "")
    for i, phan in enumerate(doan):
        if i:
            await asyncio.sleep(NGHI_GIUA_DOAN)
        try:
            zalo_personal_channel.ghi_da_gui(cid, str(chat_id), phan)
        except Exception:      # noqa: BLE001 - không nhớ được tiếng vọng thì vẫn gửi, tệ nhất là một dòng trùng
            pass
        # Trong nhóm chỉ tag người được trả lời ở đoạn ĐẦU, kẻo một người bị tag mấy lần cho một câu trả lời.
        ok, loi = await _gui_mot(conn, chat_id, phan, chat_type, mention if i == 0 else None)
        if not ok:
            return False, localefmt.chu(f"đoạn {i + 1}/{len(doan)}: {loi}", f"part {i + 1}/{len(doan)}: {loi}")[:300]
    return True, ""


# What `gui` says when it cannot tell whether Zalo took the message: a call that ran out of time, or a styled or
# tagged send whose answer never came back. Matched in both languages: `gui` answers in the machine's language.
_UNCERTAIN_SEND = ("không rõ", "timeout", "timed out", "hết giờ")
# A long reply that stopped at part 2 or later: the earlier parts did arrive ("đoạn 2/3: ...", "part 2/3: ...").
_PART_SENT = re.compile(r"^(?:đoạn|part) (\d+)/\d+:")


def send_uncertain(err) -> bool:
    """True when a failed send may still have reached the customer, wholly or in part, so the inbox must not call
    it "not sent"."""
    low = str(err or "").strip().lower()
    m = _PART_SENT.match(low)
    return bool(m and int(m.group(1)) > 1) or any(x in low for x in _UNCERTAIN_SEND)


async def _gui_mot(conn: dict, chat_id: str, text: str, chat_type: str, mention=None):
    """Gửi MỘT tin (đã vừa trần `TIN_TOI_DA`). `(ok, lỗi)`.

    Markdown in the reply becomes Zalo text styles (0.413.0, `zalo_markup.to_zalo`): the customer sees bold or coloured
    words, never the stars. When the styled send cannot run, the plain text still goes out through the MCP."""
    import zalo_personal_channel
    loai = 1 if str(chat_type or "") == "group" else 0
    text, styles = zalo_markup.to_zalo(str(text or ""))
    if loai == 1 and (mention or "@" in text):
        r = await _send_tagged(conn, str(chat_id), text, mention, styles)
        if r is not None:
            return r
    if styles:
        r = await _send_styled(conn, str(chat_id), text, loai, styles)
        if r is not None:
            return r
    try:
        d = await zalo_personal_channel._goi(conn, "zalo_send_message", {
            "threadId": str(chat_id), "text": str(text or ""),
            "threadType": loai, "type": loai,
        })
    except Exception as e:
        return False, str(e)[:300]
    if isinstance(d, dict) and d.get("success") is False:
        return False, str(d.get("error") or d.get("message") or localefmt.chu("Zalo từ chối", "Zalo refused"))[:300]
    # javis-zalo returns the id Zalo gave the message. "success" without one means Zalo never confirmed it (0.283.0,
    # 22/10/2026: replies in the bot history that never reached the customer): report a failure, so the inbox marks the
    # reply as not sent instead of showing it as delivered.
    if isinstance(d, dict) and d.get("success") is True and "messageId" in d and not d.get("messageId"):
        return False, localefmt.chu("Zalo không xác nhận đã nhận tin (không có mã tin)",
                                    "Zalo did not confirm the message (no message id)")
    return True, ""


async def send_typing(conn_id: str, chat_id: str, chat_type: str = "private") -> bool:
    """Show "đang soạn tin" in one chat (0.413.0, `zalo_send_typing` of javis-zalo >= 1.9.0). True when Zalo took it.

    Never raises: the indicator is a nicety. Only an MCP WITHOUT the tool mutes the whole connection for TYPING_OFF
    seconds. Any other failure (Zalo refused this one chat, the MCP was restarting, a timeout) only ends the indicator
    for the current turn: before 09/11/2026 one refused chat switched typing off in every chat of the account for an
    hour, and a group that refused would have done the same to every private chat."""
    import zalo_personal_channel
    cid = str(conn_id or "")
    if time.time() < float(_TYPING_OFF_UNTIL.get(cid) or 0):
        return False
    conn = zalo_personal_channel.ket_noi_theo_id(cid)
    if not conn:
        return False
    try:
        d = await zalo_personal_channel._goi(conn, TYPING_TOOL, {
            "threadId": str(chat_id), "threadType": 1 if str(chat_type or "") == "group" else 0})
    except asyncio.CancelledError:
        raise
    except Exception as e:      # noqa: BLE001 - older javis-zalo: "Tool zalo_send_typing not found"
        msg = str(e)
        if any(k in msg.lower() for k in _TOOL_MISSING):
            _TYPING_OFF_UNTIL[cid] = time.time() + TYPING_OFF
            print(f"[zalo-personal] không bật được \"đang soạn tin\" ({msg[:120]}), thử lại sau "
                  f"{TYPING_OFF // 60} phút", file=sys.stderr)
        else:
            print(f"[zalo-personal] \"đang soạn tin\" lỗi ở {chat_type} {chat_id}: {msg[:120]}", file=sys.stderr)
        return False
    if isinstance(d, dict) and d.get("success") is False:
        return False
    return True


async def keep_typing(conn_id: str, chat_id: str, chat_type: str = "private", delay: float = None) -> None:
    """Run while a reply is being written; the caller cancels it. Starts after `delay` (TYPING_DELAY when not given),
    repeats every TYPING_EVERY seconds, stops for the turn as soon as one attempt fails."""
    await asyncio.sleep(TYPING_DELAY if delay is None else max(0.0, float(delay)))
    while await send_typing(conn_id, chat_id, chat_type):
        await asyncio.sleep(TYPING_EVERY)


LONG_TASK_ACK_DELAY_S = 15.0
LONG_TASK_PROGRESS_DELAY_S = 180.0
LONG_TASK_WATCHDOG_DELAY_S = 360.0
ZALO_ACTIVE_TURN_TTL_S = 300.0
ZALO_TURN_TIMEOUT_S = 240.0   # Trần thời gian tối đa cho 1 lượt gọi model/answer_fn (4 phút) chống treo khóa luồng

_SHORT_CLOSING_ACKS = {
    "ok", "oke", "oki", "okie", "ok e", "ok em", "ok a", "ok anh", "ok chị",
    "vâng", "vâng ạ", "dạ", "dạ vâng", "dạ vâng ạ", "cảm ơn", "cảm ơn em",
    "cám ơn", "thanks", "thank you", "tks", "noted", "đã nhận", "nhận thông tin",
}

_GROUP_UNTAGGED_TASK_RE = re.compile(
    r"\b(?:ok(?:i|e)?\s+(?:e|em)\b|(?:e|em)\s+(?:triển\s+khai|làm|sửa|chỉnh|gửi|đăng|lên\s+bài|tạo|check|kiểm\s+tra|xử\s+lý|báo\s+cáo|cập\s+nhật|thêm|xóa|đổi|viết|dựng|xuất|cài\s+đặt|thiết\s+kế)"
    r"|triển\s+khai\s+(?:theo\s+hướng\s+này|luôn|ngay|cho\s+(?:a|anh|chị|mình))"
    r"|(?:làm|sửa|chỉnh|gửi|đăng|tạo|xử\s+lý|cập\s+nhật|lên\s+bài|thiết\s+kế|dựng)\s+(?:theo\s+hướng\s+này\s+)?(?:giúp|hộ|cho)\s+(?:a|anh|chị)"
    r"|để\s+thông\s+tin\s+liên\s+hệ|mỹ\s+linh|my\s+linh|tracky|trợ\s+lý)\b",
    re.IGNORECASE,
)

# Ghi nhận bot nào vừa trả lời gần nhất trong nhóm (thread -> (conn_id, ts)) để tin nhắn nối tiếp không tag vẫn bật đúng 15s ack của bot đó
_LAST_GROUP_BOT_REPLY: Dict[str, tuple] = {}


def _mark_group_bot_reply(conn_id: str, thread: str) -> None:
    if conn_id and thread:
        _LAST_GROUP_BOT_REPLY[str(thread)] = (str(conn_id), time.time())


import json as _json
import threading as _threading
from config import STATE_DIR as _STATE_DIR

_ZALO_ACTIVE_TURNS_FILE = _STATE_DIR / "zalo_active_turns.json"
_ACTIVE_TURNS_LOCK = _threading.Lock()


def _load_zalo_active_turns() -> dict:
    try:
        if _ZALO_ACTIVE_TURNS_FILE.exists():
            return _json.loads(_ZALO_ACTIVE_TURNS_FILE.read_text("utf-8")) or {}
    except Exception:
        pass
    return {}


def _save_zalo_active_turns(turns: dict) -> None:
    try:
        _ZALO_ACTIVE_TURNS_FILE.parent.mkdir(parents=True, exist_ok=True)
        if turns:
            _ZALO_ACTIVE_TURNS_FILE.write_text(_json.dumps(turns, ensure_ascii=False, indent=2), "utf-8")
        elif _ZALO_ACTIVE_TURNS_FILE.exists():
            _ZALO_ACTIVE_TURNS_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def _record_zalo_active_turn(
    conn_id: str,
    thread: str,
    chat_type: str,
    text: str,
    meta: Optional[dict],
    duoc_goi: bool = False,
    co_gom: bool = False,
) -> str:
    """Lưu dấu lượt Zalo đang xử lý xuống đĩa trước khi gọi Agent để tự động phục hồi nếu máy chủ khởi động lại giữa chừng."""
    m = dict(meta or {})
    msg_id = str(m.get("message_id") or m.get("cli_msg_id") or int(time.time() * 1000))
    turn_key = f"{conn_id}:{thread}:{msg_id}"
    now = time.time()
    with _ACTIVE_TURNS_LOCK:
        turns = _load_zalo_active_turns()
        # Dọn các lượt quá hạn TTL trước khi lưu
        turns = {k: v for k, v in turns.items() if isinstance(v, dict) and now - float(v.get("ts") or 0) <= ZALO_ACTIVE_TURN_TTL_S}
        turns[turn_key] = {
            "conn_id": str(conn_id or ""),
            "thread": str(thread or ""),
            "chat_type": str(chat_type or "private"),
            "text": str(text or ""),
            "meta": m,
            "duoc_goi": bool(duoc_goi),
            "co_gom": bool(co_gom),
            "ts": now,
        }
        _save_zalo_active_turns(turns)
    return turn_key


def _clear_zalo_active_turn(turn_key: str) -> None:
    if not turn_key:
        return
    with _ACTIVE_TURNS_LOCK:
        turns = _load_zalo_active_turns()
        if turn_key in turns:
            turns.pop(turn_key, None)
            _save_zalo_active_turns(turns)


def _pop_recoverable_zalo_turns(conn_id: str) -> list:
    """Lấy và xóa khỏi đĩa các lượt của `conn_id` bị ngắt giữa chừng trong vòng `ZALO_ACTIVE_TURN_TTL_S` (5 phút) gần nhất."""
    cid = str(conn_id or "")
    now = time.time()
    recovered = []
    with _ACTIVE_TURNS_LOCK:
        turns = _load_zalo_active_turns()
        if not turns:
            return []
        remaining = {}
        for k, v in turns.items():
            if not isinstance(v, dict):
                continue
            age = now - float(v.get("ts") or 0)
            if age > ZALO_ACTIVE_TURN_TTL_S:
                continue
            if str(v.get("conn_id") or "") == cid:
                recovered.append(v)
            else:
                remaining[k] = v
        _save_zalo_active_turns(remaining)
    recovered.sort(key=lambda x: float(x.get("ts") or 0))
    return recovered


def _already_replied_in_conversations(conn_id: str, thread: str, since_ts: float) -> bool:
    """Kiểm tra trong DB conversations xem từ mốc `since_ts` đã có câu trả lời của AI hoặc chủ nick chưa."""
    try:
        import conversations
        import sqlite3
        if not conversations.DB_PATH.exists():
            return False
        with sqlite3.connect(str(conversations.DB_PATH), timeout=5.0) as con:
            row = con.execute(
                """
                SELECT m.sender_type, m.created_at
                FROM messages m
                JOIN conversations c ON m.conversation_id = c.id
                WHERE c.external_chat_id = ?
                  AND m.created_at >= ?
                  AND m.sender_type IN ('ai', 'human')
                ORDER BY m.created_at DESC
                LIMIT 1
                """,
                (str(thread), float(since_ts)),
            ).fetchone()
            return bool(row)
    except Exception:
        return False


def _resolve_xung_ho_for_ack(conn_id: str, chat_type: str, meta: Optional[dict]) -> str:
    """Xác định cách xưng hô tự nhiên với người gửi dựa trên user_id / user_name và trợ lý."""
    m = meta or {}
    uid = str(m.get("user_id") or "").strip()
    raw_name = str(m.get("user_name") or "").strip()
    uname = raw_name.lower()
    is_mylinh = str(conn_id or "").strip() == "420e5f8958cc"

    if uid in ("4834742474070640013", "3203748499410463348") or "hải nam" in uname:
        return "anh Nam" if is_mylinh else "Sếp Nam"
    if uid == "366383712856596503" or "phan anh" in uname:
        return "anh" if is_mylinh else "anh Phan Anh"
    if "phương anh" in uname:
        return "chị Phương Anh"
    if "phượng" in uname or "phuong" in uname:
        return "chị Phượng"
    if raw_name and len(raw_name.split()) <= 4:
        if uname.startswith(("chị ", "anh ", "cô ", "chú ", "bác ", "sếp ")):
            return raw_name
    return "anh chị"


def _sanitize_natural_ack_text(text: str, is_mylinh: bool = False) -> str:
    """Làm sạch câu báo chờ do AI sinh: xóa sạch icon/emoji, dấu chấm than (!), gạch ngang dài (—), markdown và văn mẫu 'đã nhận lệnh'."""
    s = str(text or "").strip().strip('"\'')
    if not s:
        return ""
    s = re.sub(r"[*_`~]+", "", s)
    s = s.replace("—", ", ").replace("–", "-")
    s = s.replace("!", "." if not is_mylinh else "")
    # Xóa emoji / pictographs
    s = re.sub(
        r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\uFE0F\u200D]+",
        "",
        s,
    )
    # Khử cụm từ robot nếu AI vô tình lọt vào
    s = re.sub(r"đã nhận lệnh và đang xử lý dữ liệu rồi ạ", "đang kiểm tra và xử lý yêu cầu này rồi ạ", s, flags=re.IGNORECASE)
    s = re.sub(r"đã nhận lệnh", "nhận được yêu cầu", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip()
    if is_mylinh:
        s = s.rstrip(".")
    return s


def _should_send_long_task_ack(
    conn_id: str,
    chat_type: str,
    text: str,
    meta: Optional[dict],
    duoc_goi: bool,
) -> bool:
    """Cửa lọc nhanh đồng bộ (Fast Gate) trước khi kích hoạt tiến trình typing & AI Pre-Judge."""
    import zalo_personal_channel as zc
    m = meta or {}
    if m.get("reaction") or m.get("member_join") or m.get("log_only"):
        return False
    # Chặn không đánh giá hay gửi ack nếu người gửi là tài khoản bot nội bộ (Tracky / Mỹ Linh)
    if la_bot_noi_bo(m.get("user_id"), m.get("user_name")):
        return False
    raw = str(text or "").strip()
    if not raw or len(raw) < 6 or raw.startswith("[Sự kiện nhóm"):
        return False
    if zc.goi_chu_tai_khoan_con_nguoi(conn_id, raw):
        return False
    low = re.sub(r"^\[[^\]]+\]\s*", "", raw).strip().lower()
    if low in _SHORT_CLOSING_ACKS:
        return False
    cid = str(conn_id or "").strip()
    # Nếu trong nhóm có gọi đích danh bot kia thì không gửi ack từ bot này
    if cid == "420e5f8958cc" and ("tracky" in low or "trợ lý sếp nam" in low) and not any(k in low for k in ("mỹ linh", "my linh", "linh")):
        return False
    if cid == "e16bf69441fa" and any(k in low for k in ("mỹ linh", "my linh", "@mỹ linh")) and "tracky" not in low:
        return False
    if str(chat_type or "") == "group" and not duoc_goi:
        thread = str(m.get("chat_id") or "")
        last_bot, last_ts = _LAST_GROUP_BOT_REPLY.get(thread, ("", 0.0))
        if not _GROUP_UNTAGGED_TASK_RE.search(low):
            return False
        # Tránh 2 bot cùng bắn ack cho 1 tin không tag trong nhóm có cả 2 bot
        if last_bot and last_bot != cid and (time.time() - float(last_ts or 0)) <= 900.0:
            return False
    return True


def _build_long_task_ack_messages(conn_id: str, chat_type: str, meta: Optional[dict]) -> tuple[str, str]:
    """Tạo cặp tin nhắn dự phòng tự nhiên (khi AI sinh thiếu chuỗi ack_15s nhưng đã xác nhận heavy_task)."""
    is_mylinh = str(conn_id or "").strip() == "420e5f8958cc"
    xung_ho = _resolve_xung_ho_for_ack(conn_id, chat_type, meta)

    if is_mylinh:
        ack_15s = f"Dạ {xung_ho} chờ em một lát để em kiểm tra và tổng hợp nội dung này rồi gửi {xung_ho} ngay nhé ạ"
        prog_180s = f"Dạ nội dung này nhiều mục nên em vẫn đang hoàn thiện nốt, xong em gửi {xung_ho} luôn nhé ạ"
    else:
        ack_15s = f"Dạ {xung_ho} chờ em ít phút để em kiểm tra và tổng hợp rồi báo lại {xung_ho} ngay nhé ạ."
        prog_180s = f"Dạ em vẫn đang hoàn thiện nốt các bước cuối cùng, xong em gửi kết quả lên ngay ạ."
    return ack_15s, prog_180s


def _parse_ai_intent_json(raw_resp: str) -> Optional[dict]:
    s = str(raw_resp or "").strip()
    if not s:
        return None
    m = re.search(r"\{.*\}", s, flags=re.DOTALL)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        if isinstance(obj, dict) and obj.get("intent") in ("ignore_other_person", "social_or_quick", "heavy_task"):
            return obj
    except Exception:
        return None
    return None


async def _call_tier1_grok_intent_judge(sys_prompt: str, user_prompt: str, timeout_s: float = 3.5) -> Optional[dict]:
    """Tầng 1 (Primary ~0.8s): Gọi trực tiếp xAI Grok Fast API (grok-4.20-0309-non-reasoning)."""
    try:
        if r"C:/Users/Admin/Desktop/Nova\server" not in sys.path:
            sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\server")
        import grok_engine
        import httpx
        grok_engine._load_llm_cooldown_state()
        if time.time() < getattr(grok_engine, "_XAI_SKIP_UNTIL", 0.0):
            return None
        api_key = grok_engine.get_xai_api_key()
        if not api_key:
            return None
        payload = {
            "model": getattr(grok_engine, "DEFAULT_FAST_MODEL", "grok-4.20-0309-non-reasoning"),
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 220,
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=timeout_s, trust_env=False) as client:
            resp = await client.post(f"{grok_engine.XAI_BASE_URL}/chat/completions", headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                choices = data.get("choices") or []
                if choices:
                    content = (choices[0].get("message", {}).get("content") or "").strip()
                    return _parse_ai_intent_json(content)
            elif resp.status_code in (402, 403, 429):
                grok_engine._XAI_SKIP_UNTIL = time.time() + 900
                grok_engine._save_llm_cooldown_state()
    except Exception as e:
        print(f"[zalo-personal ai-judge tier1] {type(e).__name__}: {e}", file=sys.stderr)
    return None


async def _call_tier2_multi_brain_intent_judge(sys_prompt: str, user_prompt: str, timeout_s: float = 9.5) -> Optional[dict]:
    """Tầng 2 (Fallback đa não): Gọi ChatGPT OAuth (gpt-5.6-sol) và bộ phán xử phụ của Javis (antigravity-cli / openai-oauth / anthropic-cli)."""
    try:
        if r"C:/Users/Admin/Desktop/Nova\server" not in sys.path:
            sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\server")
        import grok_engine
        raw2 = await asyncio.wait_for(
            asyncio.to_thread(
                grok_engine._call_chatgpt_oauth_fallback,
                user_prompt,
                sys_prompt,
                None,
                None,
                None,
                9,
                None,
            ),
            timeout=timeout_s,
        )
        parsed2 = _parse_ai_intent_json(raw2)
        if parsed2:
            return parsed2
    except Exception as e:
        print(f"[zalo-personal ai-judge tier2-oauth] {type(e).__name__}: {e}", file=sys.stderr)

    combined_prompt = f"{sys_prompt}\n\n{user_prompt}"
    try:
        import chatbot_reply_policy
        ask = chatbot_reply_policy.ask_fn()
        if callable(ask):
            raw = await asyncio.wait_for(ask(combined_prompt), timeout=timeout_s)
            parsed = _parse_ai_intent_json(raw)
            if parsed:
                return parsed
    except Exception as e:
        print(f"[zalo-personal ai-judge tier2-policy] {type(e).__name__}: {e}", file=sys.stderr)
    return None


async def _ai_evaluate_turn_intent_and_ack(
    conn_id: str,
    chat_type: str,
    text: str,
    meta: Optional[dict],
    duoc_goi: bool,
) -> dict:
    """
    Bộ Phán Xử Ngữ Cảnh AI 3 Lớp (3-Tier AI Context Pre-Judge):
    - Phân loại chính xác ý định tin nhắn (ignore_other_person | social_or_quick | heavy_task).
    - Tự động chặn 'đang soạn tin' nếu tin nhắn trong nhóm gọi người khác (ví dụ gọi riêng @Nguyễn Hải Nam).
    - Tự động chặn tin nhắn báo chờ 15s đối với mọi câu cảm ơn, khen ngợi, chào hỏi, trò chuyện xã giao hoặc hỏi đáp ngắn.
    - Tự động biên tập câu báo chờ 15s tự nhiên bám sát đúng nội dung công việc khi khách thực sự giao tác vụ nặng.
    """
    import zalo_personal_channel as zc
    cid = str(conn_id or "").strip()
    is_mylinh = cid == "420e5f8958cc"
    raw = str(text or "").strip()
    m = meta or {}

    if m.get("reaction") or m.get("member_join") or m.get("log_only") or not raw or raw.startswith("[Sự kiện nhóm"):
        return {
            "should_type": False,
            "should_ack_15s": False,
            "ack_15s": "",
            "prog_180s": "",
            "intent": "ignore_other_person",
            "tier": "fast_gate",
        }

    if zc.goi_chu_tai_khoan_con_nguoi(cid, raw):
        return {
            "should_type": False,
            "should_ack_15s": False,
            "ack_15s": "",
            "prog_180s": "",
            "intent": "ignore_other_person",
            "tier": "human_owner_gate",
        }

    if not _should_send_long_task_ack(cid, chat_type, raw, m, duoc_goi):
        should_type_fast = (str(chat_type or "") != "group") or bool(duoc_goi)
        return {
            "should_type": should_type_fast,
            "should_ack_15s": False,
            "ack_15s": "",
            "prog_180s": "",
            "intent": "social_or_quick",
            "tier": "fast_gate",
        }

    bot_name = "Mỹ Linh" if is_mylinh else "Tracky Nguyen"
    human_owner = "Phan Anh (Vincent)" if is_mylinh else "Nguyễn Hải Nam (Sếp Nam)"
    sender_name = str(m.get("user_name") or "khách").strip()
    xung_ho = _resolve_xung_ho_for_ack(cid, chat_type, m)
    clean_msg = re.sub(r"\[Kèm ảnh[^\]]*\]", "", raw).strip()[:600]

    sys_prompt = (
        f"Bạn là bộ phân tích ngữ cảnh tức thời cho trợ lý '{bot_name}' (chạy trên tài khoản Zalo của {human_owner}). "
        "Nhiệm vụ: Phân loại tin nhắn của người gửi vào đúng 1 trong 3 nhãn `intent` và trả về DUY NHẤT 1 JSON hợp lệ:\n"
        "1. \"ignore_other_person\": Tin nhắn trong nhóm đang gọi/nói chuyện riêng với một người thật khác "
        f"(ví dụ tag @Nguyễn Hải Nam, gọi anh Nam ơi, chị Phượng ơi, anh Vinh ơi... mà KHÔNG gọi {bot_name}), "
        "hoặc các thành viên đang bàn luận riêng với nhau. "
        f"LƯU Ý: Nếu tin nhắn (hoặc lượt tin gộp) CÓ tag/gọi đích danh @{bot_name} hoặc reply tin của {bot_name}, "
        "kể cả khi câu sau có tag thêm người khác (ví dụ vừa hỏi @Mỹ Linh vừa tag @Phan Anh), TUYỆT ĐỐI KHÔNG được chọn \"ignore_other_person\".\n"
        "2. \"social_or_quick\": Tin nhắn cảm ơn, khen ngợi (ví dụ: 'Sịn quá. Cảm ơn @Tracky Nguyen nhé', 'Tốt quá cảm ơn em', 'Ok em nhé'), "
        "chào hỏi, xác nhận ngắn, trò chuyện xã giao, hoặc câu hỏi trao đổi ngắn không bắt bot phải chạy công cụ tra cứu/xuất file nặng. "
        "Với nhóm này, bot tuyệt đối KHÔNG gửi câu thông báo chờ 15 giây.\n"
        "3. \"heavy_task\": Người gửi thực sự giao một công việc cụ thể cần thời gian tra cứu dữ liệu hoặc chạy công cụ "
        "(ví dụ: kiểm tra bài đăng trên Fanpage, tra cứu số liệu Ads/Google Sheet, tạo/cập nhật file Sheet/Excel/Word/báo cáo, "
        "dựng video, thiết kế ảnh, đăng bài, phân tích dữ liệu dài).\n\n"
        "Quy tắc viết `ack_15s` và `prog_180s` (chỉ viết khi intent == \"heavy_task\", còn lại để chuỗi rỗng \"\"):\n"
        f"- Xưng 'em', gọi người gửi là '{xung_ho}'.\n"
        "- `ack_15s`: 1 câu ngắn gọn, tự nhiên như người thật, nhắc đúng việc vừa được nhờ (ví dụ: "
        f"'Dạ {xung_ho} chờ em một lát để em kiểm tra bài đăng trên trang rồi báo lại {xung_ho} ngay nhé ạ').\n"
        "- `prog_180s`: 1 câu ngắn gọn báo tiến độ nếu việc đó xử lý quá 3 phút.\n"
        "- CẤM TUYỆT ĐỐI cụm từ máy móc: 'đã nhận lệnh', 'đang xử lý dữ liệu rồi ạ', 'tác vụ'.\n"
        "- CẤM dùng icon/emoji, CẤM dùng dấu chấm than (!), CẤM dùng dấu gạch ngang dài (—).\n"
        "Chỉ trả về JSON: {\"intent\": \"...\", \"ack_15s\": \"...\", \"prog_180s\": \"...\"}"
    )
    user_prompt = (
        f"Loại hội thoại: {chat_type}\n"
        f"Người gửi: {sender_name} (cách gọi: {xung_ho})\n"
        f"Có tag/reply tài khoản: {bool(duoc_goi)}\n"
        f"Nội dung tin nhắn: {clean_msg}"
    )

    # Tầng 1: xAI Grok Fast API
    parsed = await _call_tier1_grok_intent_judge(sys_prompt, user_prompt, timeout_s=3.5)
    tier_used = "tier1_grok"

    # Tầng 2: Multi-Brain AI Fallback (antigravity-cli / openai-oauth / anthropic-cli)
    if not parsed:
        parsed = await _call_tier2_multi_brain_intent_judge(sys_prompt, user_prompt, timeout_s=9.5)
        tier_used = "tier2_multibrain"

    # Tầng 3: Fail-safe (An toàn tuyệt đối - không bao giờ bắn câu chờ 15s bừa bãi nếu cả 2 tầng AI bận)
    if not parsed:
        return {
            "should_type": (str(chat_type or "") != "group") or bool(duoc_goi),
            "should_ack_15s": False,
            "ack_15s": "",
            "prog_180s": "",
            "intent": "failsafe_no_ack",
            "tier": "tier3_failsafe",
        }

    intent = str(parsed.get("intent") or "social_or_quick").strip()
    if intent == "ignore_other_person":
        if duoc_goi:
            intent = "social_or_quick"
        else:
            return {
                "should_type": False,
                "should_ack_15s": False,
                "ack_15s": "",
                "prog_180s": "",
                "intent": intent,
                "tier": tier_used,
            }

    if intent != "heavy_task":
        return {
            "should_type": True,
            "should_ack_15s": False,
            "ack_15s": "",
            "prog_180s": "",
            "intent": intent,
            "tier": tier_used,
        }

    fb_ack, fb_prog = _build_long_task_ack_messages(cid, chat_type, m)
    ack_15s = _sanitize_natural_ack_text(parsed.get("ack_15s") or "", is_mylinh=is_mylinh) or fb_ack
    prog_180s = _sanitize_natural_ack_text(parsed.get("prog_180s") or "", is_mylinh=is_mylinh) or fb_prog
    return {
        "should_type": True,
        "should_ack_15s": True,
        "ack_15s": ack_15s,
        "prog_180s": prog_180s,
        "intent": "heavy_task",
        "tier": tier_used,
    }


class TypingHandle:
    """The indicator of one turn: `start` at most once (a second call is a no-op), `stop` always safe."""

    def __init__(self, conn_id: str, chat_id: str, chat_type: str):
        self.conn_id, self.chat_id, self.chat_type = conn_id, chat_id, chat_type
        self.task = None

    def start(self, delay: float = None) -> None:
        if self.task is not None:
            return
        try:
            self.task = asyncio.get_running_loop().create_task(
                keep_typing(self.conn_id, self.chat_id, self.chat_type, delay))
        except RuntimeError:        # no running loop (a sync test caller): nothing to show
            self.task = None

    def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()


async def send_reaction(tk: dict, chat_id: str, msg_id: str, name: str, chat_type: str = "private",
                      cli_msg_id: str = ""):
    """Disabled per CEO Nguyen Hai Nam request (2026-11-02): do not put emoji reactions on Zalo messages."""
    return False, ""


async def gui_anh(tk: dict, chat_id: str, paths, chat_type: str = "private"):
    """Send images and document files (.xlsx, .pdf, .docx, .mp4...) the bot asked for, after its text. `(ok, error)`.

    Images go through CLI (`msg send-image`), while non-image files (.xlsx, .pdf, .docx, .mp4...) go through
    `zalo_cli.send_files` (MCP `zalo_send_file`). `paths` are absolute and already checked by `bot_images.pick`."""
    from pathlib import Path
    import zalo_cli
    import zalo_personal_channel
    conn = zalo_personal_channel.ket_noi_theo_id(str(tk.get("id") or tk.get("external_id") or ""))
    if not conn:
        return False, localefmt.chu("tài khoản Zalo này không còn ở trang Kết nối (hoặc đang tắt)",
                                     "this Zalo account is no longer on the Connections page (or is turned off)")
    home = zalo_cli.home_of(conn)
    ds = [str(x) for x in (paths or []) if str(x or "").strip()]
    if not home or not ds:
        return False, localefmt.chu("không có ảnh hoặc thư mục phiên để gửi", "no image or session folder to send with")
    loai = "1" if str(chat_type or "") == "group" else "0"
    cid = str(conn.get("id") or "")
    imgs = [p for p in ds if not zalo_cli.needs_live_confirm(p)]
    docs = [Path(p) for p in ds if zalo_cli.needs_live_confirm(p)]
    errors = []
    if imgs:
        ok_img, _data, err_img = await zalo_cli.run_cli({"home": home}, ["msg", "send-image"], [str(chat_id)] + imgs, ["-t", loai])
        if not ok_img:
            errors.append(str(err_img or "")[:200])
    if docs:
        for df in docs:
            try:
                zalo_personal_channel.ghi_da_gui(cid, str(chat_id), df.name)
            except Exception:
                pass
        ok_doc, _data_doc, err_doc = await zalo_cli.send_files(
            cid, home, str(chat_id), docs, thread_type=int(loai), caption=""
        )
        if not ok_doc:
            errors.append(str(err_doc or "")[:200])
    return (False, "; ".join(errors)[:300]) if errors else (True, "")


_AUTO_HEART_RE = re.compile(
    r"\b(?:thank(?:s|iu|\s+you|\s+e|\s+em)?|tks|tkx|c[ảaá]m\s*ơ+n|ok(?:i|ie|ela)?\s+(?:e|em)|v[âa]ng\s+(?:e|em|ạ)|đ[ãa]\s+nh[ậa]n"
    r"|ch[àa]o|hello|hi\b|xinh|đ[ẹe]p\s+đ[ôo]i|đ[áa]ng\s+y[êe]u|y[êe]u|th[ươ]+ng|tuy[ệe]t\s+v[ờo]i|đ[ỉi]nh)\b"
    r"|[❤️🥰😍💕💖♥️]",
    re.IGNORECASE,
)
_AUTO_HAHA_RE = re.compile(
    r"(?:\b(?:haha+|hehe+|hihi+|kaka+|hoho+|kk+|v[ợo]|ch[ồo]ng|b[ồo]|ng[ườ]+i\s+y[êe]u|c[ơo]m\s+tr[óo]|g[àa]i|n[ịi]nh"
    r"|c[àa]\s+kh[ịi]a|tr[êe]u|b[ắa]t\s+n[ạa]t|v[ôo]\s+duy[êe]n|m[ơo]\s+đi|t[áa]n|nh[ảa]m|l[ầa]y|gi[ỡo]n)\b"
    r"|:\)\)+|=\)\)+|:[vVdD]\b|[😂🤣😆😎😤👊])",
    re.IGNORECASE,
)
_AUTO_LIKE_RE = re.compile(
    r"\b(?:đ[ãa]\s+r[õo]|nh[ậa]n\s+th[ôo]ng\s+tin|noted|duy[ệe]t|ch[ốo]t\s+nh[ée]|ok\s+(?:anh|ch[ịi]|b[ạa]n|nha|nh[ée]))\b",
    re.IGNORECASE,
)


def _auto_react_code(text: str, reply_text: str = "") -> str:
    """Đã tắt hoàn toàn tự động thả cảm xúc (haha, tim, like) trên Zalo theo yêu cầu của Sếp Nam (02/11/2026)."""
    return ""


async def tha_cam_xuc(tk: dict, chat_id: str, msg_id: str, reaction: str, chat_type: str = "private", cli_msg_id: str = ""):
    """Đã tắt hoàn toàn thả cảm xúc (reaction) vào tin nhắn Zalo theo yêu cầu của Sếp Nam (02/11/2026)."""
    return False, ""


def _debounce_wait_s() -> float:
    """Thời gian chờ gom tin nhắn dồn dập (giây). Rút ngắn khi chạy test tự động."""
    if ("unittest" in sys.modules or "pytest" in sys.modules
            or os.environ.get("PYTEST_CURRENT_TEST") or "test" in sys.argv[0].lower()):
        return 0.05
    return 0.6


def tach_cac_cau(cau: str, co_gom: bool = False) -> list:
    """Tách câu trả lời thành từng tin nhắn riêng để gửi lần lượt lên Zalo."""
    if not cau or not str(cau).strip():
        return []
    s = str(cau).strip()
    # 1. Ưu tiên tách theo dấu '---'
    if "---" in s:
        parts = [c.strip() for c in re.split(r"\n\s*---\s*\n|---", s) if c.strip()]
        if parts:
            return parts
    # 2. Nếu là lượt gom nhiều tin mà model không dùng '---', tách theo các đoạn \n\n (tối đa 4 tin)
    if co_gom and "\n\n" in s:
        doan = [d.strip() for d in s.split("\n\n") if d.strip()]
        if 1 < len(doan) <= 4:
            return doan
    return [s]


class Transport:
    """Lớp vận chuyển cho bot trên Zalo cá nhân, đúng khế ước của `chatbot_runtime.start_bot`.

    KHÔNG tự đọc tin: vòng đọc của `zalo_personal_channel` là nguồn duy nhất (một cursor, hai
    người đọc là mất tin của nhau). Lớp này đăng ký ở đó, được đưa từng tin khách mới, và gửi
    câu trả lời bằng `gui`. `token` ở đây là id kết nối Zalo (xem `channel_accounts.get_token`).
    """

    def __init__(self, token, whitelist, answer_fn, command_fn=None, download_dir=None,
                 commands=None, precheck_fn=None, event_fn=None, giau_trang_thai=True,
                 cfg_fn=None, policy=None, **_):
        self.download_dir = download_dir
        self.conn_id = str(token or "")
        self.answer_fn = answer_fn
        self.precheck_fn = precheck_fn
        self.event_fn = event_fn        # tin dịch vụ của nhóm: ở đây chỉ dùng "thay_nhom"
        self.cfg_fn = cfg_fn            # đọc cấu hình bot SỐNG (chế độ trả lời trong nhóm)
        self.policy = policy            # móc bộ phán xử hội thoại nhóm (0.65.0), xem chatbot_runtime.PolicyHooks
        self.account_id = self.conn_id
        self.status = "off"
        self.last_error = ""
        self._task = None
        self._khoa = {}         # thread -> Lock: một cuộc chat một lượt, khỏi trả lời chồng nhau
        self._buffer: Dict[str, list] = {}      # thread -> list các tin gom chờ xử lý
        self._debounce_task: Dict[str, asyncio.Task] = {}
        self._last_msg_ts: Dict[str, float] = {}
        self._active_task_info: Dict[str, dict] = {}  # thread -> {"text": str, "start_ts": float, "meta": dict, "task": asyncio.Task}

    def _nhuong_phut(self):
        """The bot's saved `nhuong_tay_phut` as an int, or None when the owner never set it (old records, blank)."""
        v = ((self.cfg_fn() if self.cfg_fn else {}) or {}).get("nhuong_tay_phut")
        if v is None or str(v).strip() == "":
            return None
        return max(0, int(v))

    def tay_im(self) -> int:
        """Giây bot nhường sau khi chủ nhắn tay (0.172.0): cài đặt `nhuong_tay_phut` của bot, 0 = không nhường. Không
        khai thì mặc định của kênh (`zalo_personal_channel.TAY_IM`, 10 phút)."""
        import zalo_personal_channel as zc
        n = self._nhuong_phut()
        return zc.TAY_IM if n is None else n * 60

    def yield_explicit(self) -> bool:
        """True when the owner saved a yield time on this bot. Only then do groups get the 0.172.0 logic (tags answered
        during the window, held messages released afterwards); otherwise groups stay silent as before."""
        return self._nhuong_phut() is not None

    def group_typing(self) -> bool:
        """Show "đang soạn tin" in groups once the bot has decided to answer (on when the owner never set it)."""
        import chatbot_store
        return chatbot_store.group_typing_on((self.cfg_fn() if self.cfg_fn else {}) or {})

    def nhan_ket_ban(self) -> bool:
        """Bot này tự nhận lời mời kết bạn và đọc lời giới thiệu kèm theo (0.172.0, `zalo_friend_intake`)."""
        v = ((self.cfg_fn() if self.cfg_fn else {}) or {}).get("nhan_ket_ban")
        return v is True or str(v).strip().lower() in ("1", "true", "yes", "on")

    # ---- vòng đời ------------------------------------------------------------------
    def start(self):
        import zalo_personal_channel as zc
        zc.dang_ky_bot(self.conn_id, self)
        self.status = "starting"
        loop = asyncio.get_running_loop()
        self._task = loop.create_task(self._giam_sat())
        loop.create_task(self._recover_interrupted_turns())

    async def _recover_interrupted_turns(self):
        """Tự động chạy lại các lượt trả lời Zalo bị ngắt giữa chừng do máy chủ khởi động lại (trong vòng 5 phút gần nhất)."""
        import zalo_personal_channel as zc
        try:
            await asyncio.sleep(3.5)
            if zc._BOTS.get(self.conn_id) is not self:
                return
            pending = _pop_recoverable_zalo_turns(self.conn_id)
            if not pending:
                return
            for item in pending:
                if zc._BOTS.get(self.conn_id) is not self:
                    return
                thread = str(item.get("thread") or "")
                chat_type = str(item.get("chat_type") or "private")
                text = str(item.get("text") or "").strip()
                meta = dict(item.get("meta") or {})
                duoc_goi = bool(item.get("duoc_goi"))
                co_gom = bool(item.get("co_gom"))
                turn_ts = float(item.get("ts") or 0)
                if not thread or not text:
                    continue
                if zc.chu_vua_nhan_tay(self.conn_id, thread) or zc.owner_typed_after(self.conn_id, thread, turn_ts):
                    continue
                if _already_replied_in_conversations(self.conn_id, thread, turn_ts):
                    continue
                print(
                    f"[zalo-personal bot {self.conn_id}] phục hồi lượt bị ngắt khi restart: thread={thread} text={text[:80]!r}",
                    file=sys.stderr,
                )
                khoa = self._khoa.setdefault(thread, asyncio.Lock())
                async with khoa:
                    if zc._BOTS.get(self.conn_id) is not self:
                        return
                    if _already_replied_in_conversations(self.conn_id, thread, turn_ts):
                        continue
                    can_ack = _should_send_long_task_ack(self.conn_id, chat_type, text, meta, duoc_goi)
                    go = (
                        asyncio.create_task(self._keep_typing_and_ack(thread, chat_type, text, meta, duoc_goi))
                        if (chat_type != "group" or duoc_goi or can_ack)
                        else None
                    )
                    self._active_task_info[thread] = {
                        "text": text,
                        "start_ts": time.time(),
                        "meta": meta,
                        "task": asyncio.current_task(),
                    }
                    try:
                        out = await asyncio.wait_for(
                            self.answer_fn(text, meta, None),
                            timeout=ZALO_TURN_TIMEOUT_S,
                        )
                    except asyncio.TimeoutError:
                        self._active_task_info.pop(thread, None)
                        xung_ho = _resolve_xung_ho_for_ack(self.conn_id, chat_type, meta)
                        timeout_msg = (
                            f"Dạ yêu cầu này của {xung_ho} cần nhiều thời gian xử lý nên em chuyển sang tác vụ chạy ngầm trong hệ thống. "
                            f"Em vẫn đang theo dõi tiến độ và sẽ gửi lại kết quả ngay khi hoàn tất nhé ạ"
                        )
                        timeout_msg = _sanitize_natural_ack_text(timeout_msg, is_mylinh=(self.conn_id == "420e5f8958cc"))
                        print(f"[zalo-personal bot {self.conn_id}] lượt phục hồi quá hạn {ZALO_TURN_TIMEOUT_S}s trên thread={thread}", file=sys.stderr)
                        if zc._BOTS.get(self.conn_id) is self:
                            await self._gui(thread, timeout_msg, chat_type, meta)
                        continue
                    finally:
                        self._active_task_info.pop(thread, None)
                        if go is not None:
                            go.cancel()
                    anh = []
                    if isinstance(out, dict):
                        if out.get("im_lang") or out.get("khach_nhan_them"):
                            continue
                        cau = str(out.get("text") or "").strip()
                        anh = [str((f.get("path") if isinstance(f, dict) else f) or "") for f in (out.get("files") or [])]
                        anh = [x for x in anh if x]
                    else:
                        cau = str(out or "").strip()
                    if (cau or anh) and zc._BOTS.get(self.conn_id) is self:
                        if cau:
                            cac_cau = tach_cac_cau(cau, co_gom=co_gom)
                            # Đăng ký trước câu gốc và toàn bộ các câu con vào _DA_GUI để chống nhận nhầm tiếng vọng
                            zc.ghi_da_gui(self.conn_id, thread, cau)
                            for c in cac_cau:
                                zc.ghi_da_gui(self.conn_id, thread, c)
                            for i, mot_cau in enumerate(cac_cau):
                                if i > 0:
                                    await asyncio.sleep(0.8)
                                await self._gui(thread, mot_cau, chat_type, meta)
                        if anh:
                            await self._gui_anh(thread, anh, chat_type)
                        if cau and chat_type == "group":
                            _mark_group_bot_reply(self.conn_id, thread)
                            if self.policy is not None:
                                self.policy.replied(meta, cau)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[zalo-personal bot {self.conn_id}] lỗi phục hồi lượt bị ngắt: {type(e).__name__}: {e}", file=sys.stderr)

    def stop(self):
        import zalo_personal_channel as zc
        zc.huy_dang_ky_bot(self.conn_id, self)
        if self._task and not self._task.done():
            self._task.cancel()
        self._task = None
        for t in self._debounce_task.values():
            if t and not t.done():
                t.cancel()
        self._debounce_task.clear()
        self._buffer.clear()
        self.status = "off"

    async def _giam_sat(self):
        """Đo sức khoẻ để thẻ bot nói thật: chấm xanh chỉ khi vòng đọc đang đọc được."""
        import zalo_personal_channel as zc
        while True:
            try:
                tt = zc._TT.get(self.conn_id) or {}
                if not zc.ket_noi_theo_id(self.conn_id):
                    self.status = "error"
                    self.last_error = localefmt.chu(
                        "Kết nối Zalo này không còn (hoặc đang tắt) ở trang Kết nối, "
                        "bot không nhận được tin.",
                        "This Zalo connection is gone (or turned off) on the Connections page, "
                        "so the bot receives no messages.")
                elif tt.get("loi"):
                    self.status = "error"
                    self.last_error = str(tt["loi"])
                elif zc.evicted_recently(self.conn_id):
                    # 0.283.0: reading answers, but another session of the account holds the live socket, so the bot
                    # hears only seconds after each reconnect. Green here hid three hours of missed tags (22/10/2026).
                    self.status = "error"
                    self.last_error = localefmt.chu(
                        "Một phiên khác của cùng nick đang giành kết nối Zalo, bot lỡ phần lớn tin. Đóng Zalo Web của "
                        "nick này và các Javis hay Claude khác dùng cùng nick.",
                        "Another session of this account keeps taking the Zalo connection, so the bot misses most "
                        "messages. Close Zalo Web for this account and any other Javis or Claude client using it.")
                elif tt.get("lan_cuoi"):
                    self.status = "polling"
                    self.last_error = ""
                else:
                    self.status = "starting"
            except Exception:
                pass
            await asyncio.sleep(10)

    # ---- một tin khách ---------------------------------------------------------------
    def _che_do_nhom(self) -> str:
        try:
            return str((self.cfg_fn() if self.cfg_fn else {}).get("reply_when") or "")
        except Exception:
            return ""

    async def _bao_nhom(self, thread: str, ev: dict):
        """Báo cho bộ giám sát THẤY một nhóm (có tin bất kỳ về từ đó) để nhóm chưa cho phép hiện
        lên hàng chờ của thẻ bot, kèm nút Cho phép. Không thì chủ phải tự đi tìm id nhóm Zalo."""
        if not self.event_fn:
            return
        try:
            r = self.event_fn("thay_nhom", {"chat_id": thread,
                                            "chat_title": str(ev.get("chat_title") or "")})
            if asyncio.iscoroutine(r):
                await r
        except Exception as e:
            print(f"[zalo-personal bot {self.conn_id}] báo nhóm lỗi: {e}", file=sys.stderr)

    def _nho_anh_tron(self, ev: dict, thread: str):
        import zalo_personal_channel as zc
        minh = (zc._ID_MINH.get(self.conn_id) or {}).get("uid")
        nguoi = str(ev.get("sender_id") or "")
        url = str((ev.get("metadata") or {}).get("image_url") or "")
        if not nguoi or not url or (minh and nguoi == minh):
            return
        if time.time() - float(ev.get("created_at") or 0) > zc.TUOI_TOI_DA:
            return
        try:
            self.policy.nho_anh({"chat_id": thread, "chat_type": "group", "user_id": nguoi, "co_anh": True,
                                 "image_url": url, "message_id": str(ev.get("external_message_id") or ""),
                                 "account_id": self.conn_id})
        except Exception as e:      # noqa: BLE001 - nhớ ảnh hỏng không được làm sập vòng đọc tin
            print(f"[zalo-personal bot {self.conn_id}] nhớ ảnh trơn lỗi: {type(e).__name__}: {e}", file=sys.stderr)

    async def _tai_file(self, files: list, text: str, meta: dict, thread: str, chi_file: bool) -> tuple:
        """Tải các file khách gửi về `inbox/khach` của brain bot, rồi gắn dấu file vào lượt.

        Trả `(text, các file đã tải, đi tiếp không)`. Gọi khi đã cầm khoá cuộc chat, nên rào lại những
        gì có thể đổi trong lúc chờ khoá (bot tắt, chủ tự nhắn, Tiếp quản). Lưu file là GHI vào brain,
        nên cần mức quyền Được ghi trở lên: bot Chỉ đọc không tải. Lượt chỉ có file mà không được tải
        thì dừng cả lượt; lượt có chữ thì báo cho Agent biết khách có gửi file. Lượt bị huỷ sau khi đã
        tải thì xoá file vừa tải, không để rác trong brain."""
        import conversations
        import zalo_attachments
        import zalo_personal_channel as zc
        from pathlib import Path
        import chatbot_store
        # Per-chat exception (0.172.0): a chat raised to "Can write" may send files even when the bot is read only.
        cfg = chatbot_store.ap_ngoai_le((self.cfg_fn() if self.cfg_fn else {}) or {}, meta)
        if cfg.get("muc_quyen") not in ("auto", "full"):
            if chi_file:
                return text, [], False
            return text + "\n[Khách có gửi kèm file; bot này không có quyền lưu file nên không mở được.]", [], True
        # A group message that tags the account or replies to it is answered during the owner's yield when the
        # bot's yield time was set explicitly (0.172.0, see `xu_ly`), so its file must be downloaded too.
        goi_trong_nhuong = meta.get("chat_type") == "group" and (meta.get("mentioned") or meta.get("reply_to_bot"))
        if (zc._BOTS.get(self.conn_id) is not self or not zc.ket_noi_theo_id(self.conn_id)
                or (zc.chu_vua_nhan_tay(self.conn_id, thread) and not goi_trong_nhuong)
                or conversations.che_do("zalo_personal", self.conn_id, thread) == "human"):
            return text, [], False
        r = self.precheck_fn(text, meta)
        if asyncio.iscoroutine(r):
            r = await r
        if r is not None:
            return text, [], False
        ddir = self.download_dir(thread) if callable(self.download_dir) else self.download_dir
        inbox = Path(ddir) if ddir else None
        if inbox is None or inbox.parts[-2:] != ("inbox", "khach"):
            raise ValueError("thiếu thư mục inbox/khach của brain bot")
        da_tai = []
        for att in files:
            saved, why = await zalo_attachments.fetch_file(att, inbox)
            if saved:
                da_tai.append(saved)
                # Off the event loop: a long PDF takes a moment to turn into text (0.336.0).
                text += "\n" + await asyncio.to_thread(zalo_attachments.turn_text, saved)
            else:
                text += "\n[Không tải được file Zalo: " + why + ". Không suy đoán nội dung.]"
        if zc._BOTS.get(self.conn_id) is not self:
            for f in da_tai:
                f.unlink(missing_ok=True)
            return text, [], False
        return text, da_tai, True

    async def xu_ly(self, ev: dict):
        """Quyết định có trả lời một tin khách không, và trả lời nếu có.

        Các rào, theo thứ tự rẻ tới đắt (cái nào chặn thì KHÔNG tốn một lượt model):
          - tin dạng CHỮ, FILE, hoặc tin ẢNH có CHÚ THÍCH (0.65.13: chú thích coi như nội dung tin, nên "@bot ..." viết trong chú thích ảnh là một cái tag thật),
            ở chat riêng hoặc nhóm (tiếng bỏ qua; file tải sau precheck; ảnh trơn trong nhóm không trả lời nhưng được NHỚ cho lần người đó gọi bot ngay sau);
          - tin cũ quá `TUOI_TOI_DA` bỏ qua (bộ đệm MCP lúc mới bật);
          - chủ vừa TỰ TAY nhắn cuộc chat này thì nhường;
          - nhóm: phải được chủ cho phép (chưa thì im TUYỆT ĐỐI và hiện lên hàng chờ duyệt);
          - chế độ Tự đánh giá, tin không ai gọi tên: giống câu hỏi không, rồi chờ `NHUONG_GIAY`
            để nhường nếu có người nhắn tay trong lúc đó;
          - rồi tới các luật chung của bot (Tiếp quản, hạn mức, tra tài liệu) trong `answer_fn`;
          - cuối cùng chính bot tự quyết: Agent viết `[IM_LANG]` nghĩa là không gửi gì.

        Trong NHÓM bot KHÔNG bao giờ nói một câu cố định nào (như "em chưa được bật cho nhóm
        này" của Telegram): nick này là người thật, câu đó khai với cả nhóm rằng đây là máy.
        """
        import chatbot_tu_dong
        import conversations      # nhập trễ: conversations nạp sổ kênh lúc import, nhập ở đầu file là vòng import
        import zalo_personal_channel as zc
        loai = ev.get("chat_type")
        kieu = ev.get("message_type")
        md0 = ev.get("metadata") or {}
        vao_nhom = md0.get("member_join")
        if vao_nhom and loai != "group":
            return
        if loai not in ("private", "group") or (kieu not in ("text", "image", "file", "reaction", "video", "audio")
                                                and not vao_nhom):
            return
        # Tuyệt đối không xử lý tin nhắn do AI Bot nội bộ (Tracky / Mỹ Linh) gửi
        if la_bot_noi_bo(ev.get("sender_id"), ev.get("sender_name")):
            return
        nhom = loai == "group"
        # A customer's emoji reaction (0.334.0) reaches the bot as its describing line. Nothing here decides whether it
        # deserves an answer: the judge does in a group ("Tự đánh giá"), the Agent everywhere else.
        is_reaction = kieu == "reaction"
        # File khách gửi (một tin file, hoặc các file đi theo lượt gộp chat riêng của `zc.gop_tin`).
        # Rào chặt: sai tài khoản, không phải khách, thiếu người gửi, chat riêng mà người gửi không phải
        # chủ cuộc chat, hoặc không có precheck thì KHÔNG tải. Lượt chỉ có file thì bỏ cả lượt; lượt có
        # chữ thì vẫn trả lời chữ, chỉ bỏ file.
        if md0.get("gop"):
            files = md0.get("attachments") or []
        else:
            files = [md0.get("attachment")] if kieu == "file" else []
        files = [a for a in files if isinstance(a, dict)]
        if files and (str(ev.get("account_id") or "") != self.conn_id
                      or ev.get("sender_type") != "customer" or not ev.get("sender_id")
                      or not self.precheck_fn or not zc.ket_noi_theo_id(self.conn_id)
                      or (not nhom and str(ev.get("sender_id")) != str(ev.get("external_chat_id")))):
            files = []
        chi_file = kieu == "file"
        if chi_file and not files:
            return
        # Tin ảnh có CHÚ THÍCH (0.65.13) xử lý như tin chữ với chú thích làm nội dung: "@Javis Vũ ..." viết trong phần chú thích của ảnh
        # là một cái tag thật. Trước đây mọi tin không phải chữ bị bỏ, nên tag kèm ảnh không bao giờ tới bot. Ảnh trơn: xem `_nho_anh_tron`.
        co_anh = kieu == "image"
        # 0.433.0: a video the customer sent in this private turn; the bot looks at its frames (`chatbot_runtime`).
        video_url = str(md0.get("video_url") or "") if loai == "private" and not vao_nhom else ""
        # 0.435.0: voice messages of this private turn (a merged turn carries a list, a single message its own link).
        audio_urls = ([] if loai != "private" or vao_nhom
                      else list(md0.get("audio_urls") or []) if md0.get("gop")
                      else [md0["audio_url"]] if kieu == "audio" and md0.get("audio_url") else [])
        if vao_nhom:
            # 0.84.2: someone joined the group. The newcomer is the "sender", so a reply tags them (`_gui`).
            # Javis writes no greeting of its own: the bot's Agent decides, and stays silent when its
            # instructions say nothing about newcomers.
            text = cau_vao_nhom(ev)
        else:
            # Lượt gộp (0.128.0, `zalo_personal_channel.gop_tin`) đã bóc chú thích ảnh từng tin rồi nối lại: lấy nguyên.
            gop = bool(md0.get("gop"))
            text = (conversations.chu_thich_anh(ev.get("text")) if co_anh and not gop
                    else "" if kieu in ("video", "audio") and not gop      # its text is only its link
                    else str(ev.get("text") or "").strip())
        if chi_file and not text:
            text = "(người dùng gửi file)"
        thread = str(ev.get("external_chat_id") or "")
        if not thread:
            return
        if not text:
            # Ảnh TRƠN trong nhóm (không chú thích) không gọi bot, nhưng phải được NHỚ: cách gửi hay gặp nhất là
            # gửi ảnh rồi nhắn "@bot xem giúp". Trước 0.88.3 ảnh trơn bị bỏ ngay ở đây, trước cả bước nhớ ảnh
            # (nằm trong precheck), nên bot báo "chưa thấy ảnh"; ảnh có vài chữ chú thích thì lại thấy - đúng
            # cảnh "lúc thấy lúc không" chủ repo báo 09/10. Chạy TRƯỚC mọi await: ảnh và câu tag về cùng một
            # nhịp đọc thì ảnh đã được nhớ trước khi lượt của câu tag cần tới nó.
            if co_anh and loai == "group" and self.policy is not None:
                self._nho_anh_tron(ev, thread)
                return
            # Chat riêng: ảnh không kèm chữ vẫn là người ta đang nhờ xem ảnh (gửi đề, gửi bài làm). Trước đây bị bỏ hẳn
            # ở đây, nên bot không bao giờ thấy ảnh gửi trơn (15/10/2026). Đưa cho bot kèm ảnh, Agent tự quyết hỏi gì.
            if audio_urls and not co_anh and not video_url:
                import chatbot_runtime
                text = chatbot_runtime.AUDIO_TRON
            elif video_url and not co_anh:
                import chatbot_runtime
                text = chatbot_runtime.VIDEO_TRON
            elif not (co_anh and loai == "private" and (ev.get("metadata") or {}).get("image_url")):
                return
            else:
                text = "[Khách gửi một ảnh, không kèm lời nhắn]"
        # Không biết cuộc chat là nhóm hay chat riêng (đã hỏi lại bảng mà vẫn không thấy): KHÔNG trả
        # lời. Đoán là chat riêng nghĩa là trả lời từng tin của một nhóm, dưới tên người thật.
        if (ev.get("metadata") or {}).get("chua_ro_loai"):
            return
        # Tin do CHÍNH nick này gửi (id đã học từ tin của nó) hoặc Bot nội bộ:
        # không bao giờ là khách, không thì bot tự trả lời chính nó hoặc lặp bot-to-bot.
        minh = (zc._ID_MINH.get(self.conn_id) or {}).get("uid")
        if (minh and str(ev.get("sender_id") or "") == minh) or la_bot_noi_bo(ev.get("sender_id"), ev.get("sender_name")):
            return
        if nhom:
            await self._bao_nhom(thread, ev)
        # Lượt "chủ chưa trả lời" (0.136.0, `zc.xa_cho_chu`) cũ là có chủ ý. Since 0.172.0 it is released once the
        # bot's yield time (`zc.tay_im_cua`, default `CHO_CHU_TRA_LOI`) has passed since the owner's LAST hand-typed
        # message; in groups this happens only when the bot's yield time was saved explicitly (`zc.yield_explicit`).
        sau_chu_im = bool((ev.get("metadata") or {}).get("sau_chu_im"))
        if time.time() - float(ev.get("created_at") or 0) > zc.TUOI_TOI_DA and not sau_chu_im:
            return
        # With a 0-minute yield the bot does not go quiet, but a private message the owner has already answered by
        # hand is not answered again under the owner's name (held turns are filtered the same way in `xa_cho_chu`).
        if not nhom and self.tay_im() > 0 and zc.owner_typed_after(self.conn_id, thread, float(ev.get("created_at") or 0)):
            return
        # Chủ vừa nhắn tay thì bot nhường (`nhuong_tay_phut` của bot). Riêng NHÓM của bot ĐÃ ĐẶT số phút nhường, tin
        # TAG thẳng nick hoặc trả lời tin của nick vẫn được trả lời ngay (0.172.0, chủ nick MTM chốt 14/10/2026):
        # người ta gọi đích danh thì im 3 phút là bỏ rơi họ. Xét sau khi biết tin có gọi hay không, ở nhánh nhóm bên
        # dưới. A bot without the setting keeps the old group rule: silent for the whole window.
        chu_nhuong = zc.chu_vua_nhan_tay(self.conn_id, thread)
        if chu_nhuong and not nhom:
            return
        meta = {
            "chat_id": thread, "chat_type": "group" if nhom else "private",
            "chat_title": str(ev.get("chat_title") or "") if nhom else "",
            # Trong nhóm id NGƯỜI gửi khác id nhóm: hạn mức và Hộp thư khoá theo người.
            "user_id": str(ev.get("sender_id") or ("" if nhom else thread)),
            "user_name": str(ev.get("sender_name") or ""), "username": "",
            "message_id": str(ev.get("external_message_id") or ""),
            "cli_msg_id": str(md0.get("cliMsgId") or ""),
            "account_id": self.conn_id,
            # The message a reaction from the bot would go on (0.334.0): this one, or the last real message of a merged
            # private turn. Never a reaction.
            "react_to": (str(md0.get("react_to") or "") if md0.get("gop")
                         else "" if is_reaction else str(ev.get("external_message_id") or "")),
            "react_to_cli": str((md0.get("react_to_cli") if md0.get("gop") else md0.get("cliMsgId")) or ""),
        }
        if is_reaction:
            meta["reaction"] = True
        # Labels the owner put on this chat in the Zalo app (0.281.0, javis-zalo 1.6.0): the bot can skip chats tagged
        # e.g. "Gia đình" (`chatbot_runtime._ly_do_im`) and sees the tags in its prompt. Cached per connection, so this
        # await costs nothing on most messages; any failure leaves the list empty and the turn runs as before.
        try:
            meta["zalo_labels"] = await zc.labels_of_chat(self.conn_id, thread)
        except Exception as e:      # noqa: BLE001
            meta["zalo_labels"] = []
            print(f"[zalo-personal bot {self.conn_id}] tag Zalo lỗi: {type(e).__name__}", file=sys.stderr)
        if co_anh:
            meta["co_anh"] = True
            # 0.74.1: the photo's link, so the bot can actually look at it (see `chatbot_runtime.anh_cho_bot`).
            meta["image_url"] = str((ev.get("metadata") or {}).get("image_url") or "")
            if not nhom:
                zc.nho_anh_rieng(self.conn_id, thread, meta["image_url"])
        elif not vao_nhom and not is_reaction:
            # 0.141.0: a message that QUOTES a photo ("@bot xem ảnh này" as a reply to it) shows the bot that photo.
            # Checked BEFORE the remembered private photo (0.172.0): a quoted photo is the one the person means, the
            # latest photo is only a guess.
            url_quote = zc.anh_duoc_quote(self.conn_id, thread, md0)
            if url_quote:
                meta.update(co_anh=True, image_url=url_quote, anh_quote=True)
            elif not nhom and zc.anh_rieng_gan_day(self.conn_id, thread):
                # Lượt chữ ngay sau một ảnh ở chat riêng ("check xem đúng chưa", trả lời câu hỏi danh tính rồi nhờ
                # tiếp): kèm lại ảnh đó để bot vẫn thấy, kèm một dòng nói rõ ảnh từ tin trước. Giờ theo múi giờ trong
                # Cài đặt, không theo giờ máy: VPS thường chạy UTC.
                from datetime import datetime
                gio, url = zc.anh_rieng_gan_day(self.conn_id, thread)
                meta.update(co_anh=True, image_url=url, anh_truoc=True)
                text = (text + "\n[Kèm ảnh khách gửi lúc " + datetime.fromtimestamp(gio, localefmt.tz()).strftime("%H:%M")
                        + " trong cuộc chat này, có thể liên quan tới tin trên]")
        if audio_urls:
            meta["audio_urls"] = audio_urls
        if video_url:
            meta["video_url"] = video_url
            meta["video_msg"] = str(md0.get("video_msg") or ev.get("external_message_id") or "")
            _rem_vid = getattr(zc, "remember_private_video", None)
            if callable(_rem_vid):
                _rem_vid(self.conn_id, thread, video_url, meta["video_msg"])
        elif not nhom and not vao_nhom and not is_reaction and callable(getattr(zc, "recent_private_video", None)) and zc.recent_private_video(self.conn_id, thread):
            # A text right after a video ("anh xem hỗ trợ em với"): show that video again, saying it came earlier.
            from datetime import datetime
            gio, url, mid = zc.recent_private_video(self.conn_id, thread)
            meta.update(video_url=url, video_msg=mid,
                        video_truoc=datetime.fromtimestamp(gio, localefmt.tz()).strftime("%H:%M"))
        duoc_goi = False
        pol = None
        if vao_nhom:
            # An event, not chat: it reaches the Agent in every enabled group whatever "reply when" says
            # (see `chatbot_runtime._ly_do_im`), and skips the reply-policy judge, which scores chat.
            meta["member_join"] = True
            duoc_goi = True
            if chu_nhuong:
                return
        elif nhom:
            if zc.goi_chu_tai_khoan_con_nguoi(self.conn_id, text):
                # Tin nhắn trong nhóm đang gọi trực tiếp Sếp Nguyễn Hải Nam (con người) trên tài khoản dùng chung với Tracky:
                # Tracky tuyệt đối không bật 'đang soạn tin' và không nhảy vào trả lời thay Sếp Nam.
                return
            conn = zc.ket_noi_theo_id(self.conn_id) or {}
            nguoi_id = str(ev.get("sender_id") or "")
            tag, rep = zc.nhan_dien_goi(self.conn_id, ev, (conn.get("label") or "",))
            if not tag and nguoi_id and getattr(zc, "co_bo_do_goi", None) and zc.co_bo_do_goi(self.conn_id, thread, nguoi_id):
                tag = True
            meta["mentioned"], meta["reply_to_bot"] = tag, rep
            duoc_goi = tag or rep
            if self.policy is not None:
                # Tên gọi tự suy của nick (nhãn kết nối, tên hiển thị học được) để nhận ra gọi tên trơn
                # ("nhi mai ơi"); tin nào gọi chắc chắn thì `prepare` đặt `meta["mentioned"]`.
                raw_aliases = [conn.get("label") or "", (zc._ID_MINH.get(self.conn_id) or {}).get("ten") or ""]
                if self.conn_id == "e16bf69441fa":
                    raw_aliases = [
                        a for a in raw_aliases
                        if zc._chuan_ten(a) not in ("nguyen hai nam", "hai nam")
                    ]
                meta["aliases_auto"] = raw_aliases
                meta["ts"] = float(ev.get("created_at") or time.time())
                try:
                    pol = self.policy.prepare(text, meta)
                except Exception as e:      # noqa: BLE001 - bộ phán xử hỏng thì giữ luật cũ, không được nuốt tin
                    pol = None
                    print(f"[zalo-personal bot {self.conn_id}] bộ phán xử lỗi: {type(e).__name__}: {e}", file=sys.stderr)
                duoc_goi = duoc_goi or bool(meta.get("mentioned"))
            if chu_nhuong and not duoc_goi:
                return      # chủ đang nói chuyện trong nhóm và tin này không gọi ai: nhường như cũ
        if nhom and not vao_nhom and not is_reaction:
            # Files in a group (0.336.0, see `zc.remember_bare_file`): a file nobody addressed to the bot waits for its
            # sender's next call; a call that quotes a file, or comes right after the sender's bare file, gets it.
            nguoi = str(ev.get("sender_id") or "")
            if chi_file and files and not duoc_goi and self._che_do_nhom() != "always":
                _rbf = getattr(zc, "remember_bare_file", None)
                if _rbf:
                    _rbf(self.conn_id, thread, nguoi, files[0], float(ev.get("created_at") or 0))
            elif (duoc_goi and not files and nguoi and ev.get("sender_type") == "customer" and self.precheck_fn
                  and str(ev.get("account_id") or "") == self.conn_id):
                _qf = getattr(zc, "quoted_file", None)
                _tbf = getattr(zc, "take_bare_files", None)
                files = (_qf(self.conn_id, thread, md0) if _qf else None) or (_tbf(self.conn_id, thread, nguoi) if _tbf else None) or []
        # Tự động xử lý lệnh thu hồi tin nhắn Zalo hai chiều (0.460.0)
        txt_raw = str(text or "").lower().strip()
        la_lenh_thu_hoi = any(k in txt_raw for k in (
            "thu hồi tin nhắn", "thu hồi lại tin", "thu hồi tin này", "thu hồi tin vừa gửi",
            "xóa tin nhắn vừa gửi", "xóa tin vừa gửi", "gỡ tin nhắn này", "gỡ tin vừa gửi",
            "thu hồi tin nhắn này lại cho anh", "thu hồi tin nhắn này"
        ))
        if la_lenh_thu_hoi and not is_reaction and not vao_nhom:
            fn_th = getattr(zc, "thu_hoi_tin_nhan", None)
            if callable(fn_th):
                kq_th = fn_th(self.conn_id, thread, is_group=nhom)
                if kq_th.get("ok"):
                    dap_th = "Dạ em đã thu hồi tin nhắn vừa gửi rồi anh nhé!"
                    try:
                        await gui({"id": self.conn_id}, thread, dap_th, chat_type=loai)
                    except Exception as e:
                        print(f"[zalo-personal bot {self.conn_id}] lỗi gửi xác nhận thu hồi: {e}", file=sys.stderr)
                    return

        # Tự động phản hồi tiến độ tức thì hoặc hủy tác vụ khi đang có tác vụ chạy ngầm trên cùng cuộc chat (0.465.0)
        active_task = getattr(self, "_active_task_info", {}).get(thread)
        if active_task and not is_reaction and not vao_nhom:
            txt_norm = re.sub(r"[?!.,~*`\s]+", " ", str(text or "").lower()).strip()
            # 1. Lệnh hủy / dừng tác vụ đang chạy
            is_cancel = any(k in txt_norm for k in (
                "dừng lại", "dung lai", "hủy đi", "huy di", "thôi khỏi làm", "thoi khoi lam",
                "hủy tác vụ", "huy tac vu", "dừng việc này", "dung viec nay", "stop", "cancel"
            ))
            if is_cancel:
                task_obj = active_task.get("task")
                if task_obj and not task_obj.done():
                    task_obj.cancel()
                self._active_task_info.pop(thread, None)
                xung_ho = _resolve_xung_ho_for_ack(self.conn_id, loai, meta)
                dap_cancel = f"Dạ em đã dừng tác vụ đang xử lý rồi nhé {xung_ho}"
                dap_cancel = _sanitize_natural_ack_text(dap_cancel, is_mylinh=(self.conn_id == "420e5f8958cc"))
                try:
                    await self._gui(thread, dap_cancel, loai, meta)
                except Exception as e:
                    print(f"[zalo-personal bot {self.conn_id}] lỗi gửi hủy tác vụ: {e}", file=sys.stderr)
                return

            # 2. Câu hỏi thăm tiến độ / giục giã / ping nhanh ("xong chưa", "alo", "sao rồi", "tiến độ")
            is_progress_check = (
                txt_norm in (
                    "xong chưa", "xong chua", "xong chưa em", "xong chua em", "xong chưa e", "xong chua e",
                    "alo", "alo e", "alo em", "alo bạn",
                    "sao rồi", "sao roi", "sao rồi em", "sao rồi e", "sao roi em", "sao roi e",
                    "được chưa", "duoc chua", "được chưa em", "duoc chua em", "được chưa e",
                    "tiến độ", "tien do", "tiến độ sao rồi", "tien do sao roi", "tiến độ thế nào", "tien do the nao",
                    "lâu thế", "lau the", "sao lâu thế", "lâu thế em", "sao lau the",
                    "chưa em", "chua em", "chưa e", "chua e",
                    "đang làm gì đấy", "dang lam gi day", "đang làm gì thế", "dang lam gi the"
                )
                or any(txt_norm.startswith(k) for k in ("xong chưa", "xong chua", "sao rồi", "tiến độ", "được chưa"))
            )
            if is_progress_check:
                xung_ho = _resolve_xung_ho_for_ack(self.conn_id, loai, meta)
                task_content = str(active_task.get("text") or "").strip()
                task_clean = re.sub(r"\[.*?\]", "", task_content).strip()
                task_brief = (task_clean[:60] + "...") if len(task_clean) > 60 else task_clean

                if "alo" in txt_norm and len(txt_norm.split()) <= 2:
                    dap_check = f"Dạ em đây ạ. Em vẫn đang tập trung hoàn thiện yêu cầu của {xung_ho}, {xung_ho} đợi em một chút nhé ạ"
                else:
                    if task_brief:
                        dap_check = f"Dạ em vẫn đang tiến hành xử lý yêu cầu \"{task_brief}\" cho {xung_ho} ạ. Hệ thống đang chạy công cụ và kiểm tra mã, xong em sẽ báo lại {xung_ho} ngay nhé ạ"
                    else:
                        dap_check = f"Dạ em vẫn đang tiến hành xử lý yêu cầu cho {xung_ho} ạ. Hệ thống đang chạy công cụ và kiểm tra mã, xong em sẽ báo lại {xung_ho} ngay nhé ạ"

                dap_check = _sanitize_natural_ack_text(dap_check, is_mylinh=(self.conn_id == "420e5f8958cc"))
                try:
                    await self._gui(thread, dap_check, loai, meta)
                except Exception as e:
                    print(f"[zalo-personal bot {self.conn_id}] lỗi gửi phản hồi tiến độ: {e}", file=sys.stderr)
                return

        try:
            if self.precheck_fn:
                r = self.precheck_fn(text, meta)
                if asyncio.iscoroutine(r):
                    r = await r
                if r is not None:           # {} = im, {"reply": ...} = một câu cố định
                    cau = str((r or {}).get("reply") or "").strip()
                    if cau and not nhom:
                        await self._gui(thread, cau, "private")
                    return
            if chi_file and nhom and not duoc_goi and self._che_do_nhom() != "always":
                return  # file thả vào nhóm mà không ai gọi bot: không tải, không đưa qua bộ phán xử
            if nhom and not duoc_goi and self._che_do_nhom() == "auto":
                if is_reaction:
                    return
                if pol and pol.get("mode") == "on":
                    # Bộ phán xử thay cửa từ khoá: tin hiển nhiên không đáng đã được ghi vết và bỏ ở `prepare`.
                    if pol.get("action") == "drop":
                        auto_rc = _auto_react_code(text)
                        if auto_rc:
                            await self._tha_cam_xuc(thread, str((meta or {}).get("message_id") or ""), auto_rc, loai, str((meta or {}).get("cli_msg_id") or ""))
                        return
                elif not chatbot_tu_dong.nhin_nhu_cau_hoi(text)[0]:
                    # Without the judge, "auto" only answers what looks like a question; a reaction never is one.
                    auto_rc = _auto_react_code(text)
                    if auto_rc:
                        await self._tha_cam_xuc(thread, str((meta or {}).get("message_id") or ""), auto_rc, loai, str((meta or {}).get("cli_msg_id") or ""))
                    return
                # Chờ TRƯỚC khi cầm khoá cuộc chat: khoá là của các lượt được tag, đừng bắt chúng
                # xếp hàng sau một lượt đang ngủ.
                await asyncio.sleep(zc.NHUONG_GIAY)
                if zc.chu_vua_nhan_tay(self.conn_id, thread):
                    return
                if zc._BOTS.get(self.conn_id) is not self:
                    return      # bot bị tắt lúc đang chờ: nút Tắt phải có tác dụng ngay
            if nhom or duoc_goi or vao_nhom or files or md0.get("seq_cuoi") is not None or _debounce_wait_s() <= 0.05:
                khoa = self._khoa.setdefault(thread, asyncio.Lock())
                async with khoa:
                    da_tai = []
                    chu_khach = text        # chữ của khách trong lượt này, trước khi gắn kết quả đọc file
                    if files:
                        text, da_tai, dung = await self._tai_file(files, text, meta, thread, chi_file)
                        if not dung:
                            return
                    # Câu trả lời đã cũ (0.172.0, `zc.bo_do_gui`): lượt này tới sau một lượt bị bỏ vì khách nhắn thêm.
                    cu = {}
                    sid_seq = str(ev.get("sender_id") or "") if nhom else ""
                    if md0.get("seq_cuoi") is not None and (not nhom or duoc_goi):
                        meta["seq_cuoi"] = int(md0["seq_cuoi"])
                        meta["seq_sender"] = sid_seq
                        cu = zc.lay_bo_do(self.conn_id, thread, sender_id=sid_seq)
                        meta["bo_do_n"] = int(cu.get("n") or 0)
                        if cu:
                            meta["ghi_chu_dau"] = ("[Ghi chú của Javis, không phải lời khách: câu trả lời trước của bạn CHƯA được gửi "
                                                   "vì khách nhắn thêm trong lúc bạn soạn. Các tin khách chưa được đáp, theo thứ tự: "
                                                   + " / ".join(cu["texts"]) + ". Hãy trả lời MỘT lần cho các tin này cùng tin mới "
                                                   "bên dưới, đừng hỏi lại điều khách đã nói. Việc lượt trước đã làm bằng công cụ (ghi file, gửi tin, "
                                                   "đặt lịch) là ĐÃ xong, đừng làm lại.]")
                    # "Đang soạn tin" while the reply is written. Private chat (0.413.0): from the start of the turn, after
                    # TYPING_DELAY so a quick silent turn shows nothing. Group: only once `chatbot_runtime` knows the turn
                    # will be answered (judge said reply, not taken over), with no delay: most group turns end in silence
                    # by design, and an indicator followed by nothing reads as a person who changed their mind.
                    go = TypingHandle(self.conn_id, thread, loai)
                    if not nhom:
                        go.start()
                    elif self.group_typing():
                        meta["_on_compose"] = lambda: go.start(0)
                    can_ack_turn = _should_send_long_task_ack(self.conn_id, loai, text, meta, bool(duoc_goi))
                    ack_task = (
                        asyncio.create_task(self._keep_typing_and_ack(thread, loai, text, meta, bool(duoc_goi), send_typing_signals=False))
                        if (not nhom or duoc_goi or can_ack_turn)
                        else None
                    )
                    turn_key = _record_zalo_active_turn(
                        self.conn_id, thread, loai, text, meta, duoc_goi=bool(duoc_goi), co_gom=False
                    )
                    self._active_task_info[thread] = {
                        "text": text,
                        "start_ts": time.time(),
                        "meta": meta,
                        "task": asyncio.current_task(),
                    }
                    try:
                        try:
                            out = await asyncio.wait_for(
                                self.answer_fn(text, meta, None),
                                timeout=ZALO_TURN_TIMEOUT_S,
                            )
                        except asyncio.CancelledError:
                            self._active_task_info.pop(thread, None)
                            for f in da_tai:
                                f.unlink(missing_ok=True)
                            if cu:
                                zc.bo_do_gui(self.conn_id, thread, cu["texts"], int(cu.get("n") or 0), sender_id=sid_seq, duoc_goi=bool(duoc_goi or cu.get("duoc_goi")))
                            raise
                        except asyncio.TimeoutError:
                            self._active_task_info.pop(thread, None)
                            _clear_zalo_active_turn(turn_key)
                            for f in da_tai:
                                f.unlink(missing_ok=True)
                            xung_ho = _resolve_xung_ho_for_ack(self.conn_id, loai, meta)
                            timeout_msg = (
                                f"Dạ yêu cầu này của {xung_ho} cần nhiều thời gian xử lý nên em chuyển sang tác vụ chạy ngầm trong hệ thống. "
                                f"Em vẫn đang theo dõi tiến độ và sẽ gửi lại kết quả ngay khi hoàn tất nhé ạ"
                            )
                            timeout_msg = _sanitize_natural_ack_text(timeout_msg, is_mylinh=(self.conn_id == "420e5f8958cc"))
                            print(f"[zalo-personal bot {self.conn_id}] lượt quá hạn {ZALO_TURN_TIMEOUT_S}s trên thread={thread}", file=sys.stderr)
                            if zc._BOTS.get(self.conn_id) is self:
                                await self._gui(thread, timeout_msg, loai, meta)
                            return
                        except BaseException:
                            self._active_task_info.pop(thread, None)
                            _clear_zalo_active_turn(turn_key)
                            for f in da_tai:
                                f.unlink(missing_ok=True)
                            if cu:
                                zc.bo_do_gui(self.conn_id, thread, cu["texts"], int(cu.get("n") or 0), sender_id=sid_seq, duoc_goi=bool(duoc_goi or cu.get("duoc_goi")))
                            raise
                        finally:
                            self._active_task_info.pop(thread, None)
                            if ack_task is not None:
                                ack_task.cancel()
                        anh = []
                        receipt_row = int(out.get("_zalo_delivery_row_id") or 0) if isinstance(out, dict) else 0
                        if isinstance(out, dict):
                            if out.get("khach_nhan_them"):
                                _clear_zalo_active_turn(turn_key)
                                # Soạn xong mà khách đã nhắn thêm: không gửi câu cũ, giữ chữ khách cho lượt kế tiếp (đang chờ khoá).
                                for f in da_tai:
                                    f.unlink(missing_ok=True)
                                zc.bo_do_gui(self.conn_id, thread, list(cu.get("texts") or []) + [chu_khach], int(cu.get("n") or 0) + 1, sender_id=sid_seq, duoc_goi=bool(duoc_goi or cu.get("duoc_goi")))
                                self._set_delivery(receipt_row, "cancelled", reason="superseded")
                                return
                            if out.get("reaction") and zc._BOTS.get(self.conn_id) is self:
                                await self._react(thread, loai, meta, str(out["reaction"]))
                            elif not is_reaction and zc._BOTS.get(self.conn_id) is self:
                                cau_check = str(out.get("text") or "").strip()
                                react_single = str(out.get("react") or (_auto_react_code(text, cau_check) if (not nhom or duoc_goi or cau_check) else "") or "").strip()
                                if react_single:
                                    await self._tha_cam_xuc(thread, str((meta or {}).get("message_id") or ""), react_single, loai, str((meta or {}).get("cli_msg_id") or ""))
                            if out.get("im_lang"):
                                _clear_zalo_active_turn(turn_key)
                                self._set_delivery(receipt_row, "cancelled", reason="silent")
                                return
                            cau = str(out.get("text") or "").strip()
                            # 0.84.3: images the Agent asked to send, already checked by `bot_images.pick`.
                            anh = [str((f.get("path") if isinstance(f, dict) else f) or "") for f in (out.get("files") or [])]
                            anh = [x for x in anh if x]
                        else:
                            cau = str(out or "").strip()
                        if (cau or anh) and zc._BOTS.get(self.conn_id) is self:
                            sent = None
                            if cau:
                                cac_cau = tach_cac_cau(cau, co_gom=False)
                                # Đăng ký trước câu gốc và toàn bộ các câu con vào _DA_GUI để chống nhận nhầm tiếng vọng
                                zc.ghi_da_gui(self.conn_id, thread, cau)
                                for c in cac_cau:
                                    zc.ghi_da_gui(self.conn_id, thread, c)
                                for i, mot_cau in enumerate(cac_cau):
                                    if i > 0:
                                        await asyncio.sleep(0.8)
                                    r_row = receipt_row if i == len(cac_cau) - 1 else 0
                                    sent = await self._gui(thread, mot_cau, loai, meta, receipt_row=r_row)
                            if anh:
                                image_sent = await self._gui_anh(thread, anh, loai)
                                if not cau and image_sent:
                                    self._set_delivery(receipt_row, "accepted")
                                elif not cau:
                                    self._set_delivery(receipt_row, "unknown", reason="image_unconfirmed")
                            if cau and nhom:
                                _mark_group_bot_reply(self.conn_id, thread)
                                if self.policy is not None and sent is not False:
                                    self.policy.replied(meta, cau)
                        elif receipt_row:
                            self._set_delivery(receipt_row, "cancelled", reason="bot_stopped")
                        _clear_zalo_active_turn(turn_key)
                    finally:
                        # Kept until the reply (and its images) has gone out, so the group never sees a gap between the
                        # indicator and the message.
                        go.stop()
                return

            # Gom tin nhắn liên tục (Debounce)
            if not hasattr(self, "_last_msg_ts"):
                self._last_msg_ts = {}
            if not hasattr(self, "_buffer"):
                self._buffer = {}
            if not hasattr(self, "_debounce_task"):
                self._debounce_task = {}
            now = time.time()
            self._last_msg_ts[thread] = now
            self._buffer.setdefault(thread, []).append({
                "text": text, "meta": meta, "loai": loai, "ts": now,
            })
            if thread not in self._debounce_task or self._debounce_task[thread].done():
                self._debounce_task[thread] = asyncio.create_task(self._chay_batch(thread))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"[:300]
            print(f"[zalo-personal bot {self.conn_id}] lượt hỏng: {self.last_error}",
                  file=sys.stderr)

    async def _chay_batch(self, thread: str):
        import zalo_personal_channel as zc
        wait_s = _debounce_wait_s()
        max_wait_s = 6.0 if wait_s > 0.5 else 0.2
        start_ts = time.time()

        while True:
            now = time.time()
            last_ts = self._last_msg_ts.get(thread, now)
            con_lai = wait_s - (now - last_ts)
            da_cho = now - start_ts
            if con_lai <= 0 or da_cho >= max_wait_s:
                break
            await asyncio.sleep(min(max(con_lai, 0.05), 0.3))

        batch = self._buffer.pop(thread, [])
        if not batch:
            return

        khoa = self._khoa.setdefault(thread, asyncio.Lock())
        async with khoa:
            if zc.chu_vua_nhan_tay(self.conn_id, thread):
                return
            if zc._BOTS.get(self.conn_id) is not self:
                return

            if len(batch) == 1:
                item = batch[0]
                text_run = item["text"]
                meta_run = item["meta"]
                loai_run = item["loai"]
                co_gom = False
            else:
                co_gom = True
                meta_run = dict(batch[-1]["meta"])
                loai_run = batch[-1]["loai"]
                for it in batch:
                    if (it.get("meta") or {}).get("co_anh"):
                        meta_run["co_anh"] = True
                        if it["meta"].get("image_url"):
                            meta_run["image_url"] = it["meta"]["image_url"]
                nhieu_cau = [str(it["text"]).strip() for it in batch if str(it["text"]).strip()]
                prompt_lines = [
                    f"[Khách vừa nhắn liên tiếp {len(nhieu_cau)} tin sau:"
                ]
                for i, c in enumerate(nhieu_cau, 1):
                    prompt_lines.append(f"- Tin {i}: {c}")
                prompt_lines.append(
                    "Hãy trả lời tương ứng từng tin nhắn/từng ý. "
                    "Phân tách câu trả lời của mỗi tin bằng dấu '---' trên một dòng riêng biệt "
                    "để hệ thống gửi thành từng tin nhắn riêng cho khách.]"
                )
                text_run = "\n".join(prompt_lines)

            duoc_goi_batch = bool((meta_run or {}).get("mentioned") or (meta_run or {}).get("reply_to_bot"))
            can_ack_batch = _should_send_long_task_ack(self.conn_id, loai_run, text_run, meta_run, duoc_goi_batch)
            go = (
                asyncio.create_task(self._keep_typing_and_ack(thread, loai_run, text_run, meta_run, duoc_goi_batch))
                if (loai_run != "group" or duoc_goi_batch or can_ack_batch)
                else None
            )
            turn_key_batch = _record_zalo_active_turn(
                self.conn_id, thread, loai_run, text_run, meta_run, duoc_goi=duoc_goi_batch, co_gom=co_gom
            )
            self._active_task_info[thread] = {
                "text": text_run,
                "start_ts": time.time(),
                "meta": meta_run,
                "task": asyncio.current_task(),
            }
            try:
                try:
                    out = await asyncio.wait_for(
                        self.answer_fn(text_run, meta_run, None),
                        timeout=ZALO_TURN_TIMEOUT_S,
                    )
                finally:
                    if go is not None:
                        go.cancel()
                    self._active_task_info.pop(thread, None)
                anh = []
                if isinstance(out, dict):
                    cau_raw = str(out.get("text") or "").strip()
                    if out.get("im_lang"):
                        _clear_zalo_active_turn(turn_key_batch)
                        return
                    cau = cau_raw
                    anh = [str((f.get("path") if isinstance(f, dict) else f) or "") for f in (out.get("files") or [])]
                    anh = [x for x in anh if x]
                else:
                    cau = str(out or "").strip()

                if (cau or anh) and zc._BOTS.get(self.conn_id) is self:
                    if cau:
                        cac_cau = tach_cac_cau(cau, co_gom=co_gom)
                        # Đăng ký trước câu gốc và toàn bộ các câu con vào _DA_GUI để chống nhận nhầm tiếng vọng
                        zc.ghi_da_gui(self.conn_id, thread, cau)
                        for c in cac_cau:
                            zc.ghi_da_gui(self.conn_id, thread, c)
                        for i, mot_cau in enumerate(cac_cau):
                            if i > 0:
                                await asyncio.sleep(1.2)
                            await self._gui(thread, mot_cau, loai_run, meta_run)
                    if anh:
                        await self._gui_anh(thread, anh, loai_run)
                    if cau and loai_run == "group":
                        _mark_group_bot_reply(self.conn_id, thread)
                        if self.policy is not None:
                            self.policy.replied(meta_run, cau)
                _clear_zalo_active_turn(turn_key_batch)
            except asyncio.CancelledError:
                self._active_task_info.pop(thread, None)
                _clear_zalo_active_turn(turn_key_batch)
                raise
            except asyncio.TimeoutError:
                self._active_task_info.pop(thread, None)
                _clear_zalo_active_turn(turn_key_batch)
                xung_ho = _resolve_xung_ho_for_ack(self.conn_id, loai_run, meta_run)
                timeout_msg = (
                    f"Dạ yêu cầu này của {xung_ho} cần nhiều thời gian xử lý nên em chuyển sang tác vụ chạy ngầm trong hệ thống. "
                    f"Em vẫn đang theo dõi tiến độ và sẽ gửi lại kết quả ngay khi hoàn tất nhé ạ"
                )
                timeout_msg = _sanitize_natural_ack_text(timeout_msg, is_mylinh=(self.conn_id == "420e5f8958cc"))
                print(f"[zalo-personal bot {self.conn_id}] lượt batch quá hạn {ZALO_TURN_TIMEOUT_S}s trên thread={thread}", file=sys.stderr)
                if zc._BOTS.get(self.conn_id) is self:
                    await self._gui(thread, timeout_msg, loai_run, meta_run)
                return
            except Exception as e:
                self._active_task_info.pop(thread, None)
                _clear_zalo_active_turn(turn_key_batch)
                self.last_error = f"{type(e).__name__}: {e}"[:300]
                print(f"[zalo-personal bot {self.conn_id}] lượt batch hỏng: {self.last_error}",
                      file=sys.stderr)

    async def _keep_typing_and_ack(
        self,
        thread: str,
        chat_type: str,
        text: str,
        meta: Optional[dict] = None,
        duoc_goi: bool = False,
        send_typing_signals: bool = True,
    ) -> None:
        """
        Cơ chế Phản hồi 3 tầng thông minh tích hợp Bộ Phán Xử Ngữ Cảnh AI 3 Lớp (Fallback 3 lớp):
        - Tầng AI Pre-Judge chạy song song ngay từ giây 0:
          + Nếu phát hiện tin nhắn trong nhóm đang gọi người khác (vd: @Nguyễn Hải Nam): ngắt ngay, không bật 'đang soạn tin'.
          + Nếu phát hiện tin nhắn cảm ơn, khen ngợi, chào hỏi, xã giao hoặc hỏi đáp ngắn: giữ 'đang soạn tin' nhưng khóa hoàn toàn câu báo chờ 15s.
          + Chỉ khi phát hiện giao tác vụ nặng thực sự ('heavy_task'): nếu xử lý vượt 15s mới gửi câu báo chờ tự nhiên bám sát đúng nội dung việc được giao.
        """
        import zalo_personal_channel as zc
        if zc.goi_chu_tai_khoan_con_nguoi(self.conn_id, text):
            return

        start_t = time.time()
        judge_task = asyncio.create_task(
            _ai_evaluate_turn_intent_and_ack(self.conn_id, chat_type, text, meta, duoc_goi)
        )
        try:
            await asyncio.sleep(TYPING_DELAY)
            # Với nhóm chat, chờ thêm tối đa 1.2s nếu AI Tầng 1 (Grok ~0.8s) sắp trả kết quả để không bật typing nhầm
            if str(chat_type or "") == "group" and not judge_task.done():
                await asyncio.wait({judge_task}, timeout=1.2)

            can_ack = False
            ack_15s, prog_180s = _build_long_task_ack_messages(self.conn_id, chat_type, meta)
            judge_applied = False

            if judge_task.done():
                judge_applied = True
                try:
                    jres = judge_task.result() or {}
                except Exception:
                    jres = {}
                if not jres.get("should_type", True):
                    return
                can_ack = bool(jres.get("should_ack_15s", False))
                if jres.get("ack_15s"):
                    ack_15s = str(jres["ack_15s"])
                if jres.get("prog_180s"):
                    prog_180s = str(jres["prog_180s"])

            sent_15s = False
            sent_180s = False
            sent_watchdog = False
            typing_ok = True

            while True:
                if zc._BOTS.get(self.conn_id) is not self:
                    return

                if not judge_applied and judge_task.done():
                    judge_applied = True
                    try:
                        jres = judge_task.result() or {}
                    except Exception:
                        jres = {}
                    if not jres.get("should_type", True):
                        return
                    can_ack = bool(jres.get("should_ack_15s", False))
                    if jres.get("ack_15s"):
                        ack_15s = str(jres["ack_15s"])
                    if jres.get("prog_180s"):
                        prog_180s = str(jres["prog_180s"])

                if typing_ok and send_typing_signals:
                    typing_ok = await send_typing(self.conn_id, thread, chat_type)

                elapsed = time.time() - start_t
                if not sent_15s and elapsed >= LONG_TASK_ACK_DELAY_S:
                    if not judge_applied:
                        try:
                            await asyncio.wait({judge_task}, timeout=1.5)
                        except Exception:
                            pass
                        if judge_task.done():
                            judge_applied = True
                            try:
                                jres = judge_task.result() or {}
                            except Exception:
                                jres = {}
                            if not jres.get("should_type", True):
                                return
                            can_ack = bool(jres.get("should_ack_15s", False))
                            if jres.get("ack_15s"):
                                ack_15s = str(jres["ack_15s"])
                            if jres.get("prog_180s"):
                                prog_180s = str(jres["prog_180s"])

                    sent_15s = True
                    if (
                        can_ack
                        and ack_15s
                        and (not zc.chu_vua_nhan_tay(self.conn_id, thread) or (chat_type == "group" and duoc_goi))
                        and not _already_replied_in_conversations(self.conn_id, thread, start_t)
                    ):
                        try:
                            await self._gui(thread, ack_15s, chat_type, meta=None)
                        except Exception:
                            pass

                if can_ack and sent_15s and not sent_180s and elapsed >= LONG_TASK_PROGRESS_DELAY_S:
                    sent_180s = True
                    msg_to_send = prog_180s
                    if not msg_to_send:
                        xung_ho = _resolve_xung_ho_for_ack(self.conn_id, chat_type, meta)
                        msg_to_send = f"Dạ {xung_ho} chờ em thêm một chút nhé, việc này cần xử lý kỹ nên em đang kiểm tra hoàn thiện ạ"
                        msg_to_send = _sanitize_natural_ack_text(msg_to_send, is_mylinh=(self.conn_id == "420e5f8958cc"))
                    if (
                        msg_to_send
                        and (not zc.chu_vua_nhan_tay(self.conn_id, thread) or (chat_type == "group" and duoc_goi))
                        and not _already_replied_in_conversations(self.conn_id, thread, start_t)
                    ):
                        try:
                            await self._gui(thread, msg_to_send, chat_type, meta=None)
                        except Exception:
                            pass

                if can_ack and not sent_watchdog and elapsed >= LONG_TASK_WATCHDOG_DELAY_S:
                    sent_watchdog = True
                    try:
                        if r"C:/Users/Admin/Desktop/Nova\server" not in sys.path:
                            sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\server")
                        import customer_bot_ops as _cbo
                        bot_label = "Mỹ Linh" if self.conn_id == "420e5f8958cc" else "Tracky Nguyen"
                        chat_title = str((meta or {}).get("chat_title") or thread)
                        alert_msg = (
                            f"⚠️ CẢNH BÁO WATCHDOG TÁC VỤ DÀI ({bot_label})\n"
                            f"- Kênh/Nhóm: {chat_title} ({thread})\n"
                            f"- Người giao: {(meta or {}).get('user_name') or (meta or {}).get('user_id')}\n"
                            f"- Thời gian chạy: Đã vượt {int(elapsed)} giây\n"
                            f"- Nội dung lệnh: {str(text or '')[:180]}"
                        )
                        await asyncio.to_thread(_cbo._send_notification_to_vincent, alert_msg, bot_label)
                    except Exception:
                        pass

                await asyncio.sleep(TYPING_EVERY)
        finally:
            if not judge_task.done():
                judge_task.cancel()

    async def _tha_cam_xuc(self, thread: str, msg_id: str, reaction: str, chat_type: str = "private", cli_msg_id: str = ""):
        return

    async def _react(self, thread: str, chat_type: str, meta: dict, name: str) -> None:
        return

    @staticmethod
    def _set_delivery(receipt_row: int, state: str, error: str = "", reason: str = "") -> None:
        """Settle one inbox reply. `error`: the gateway's own words. `reason`: a code of
        `conversations.ZALO_DELIVERY_REASONS` the inbox translates, for an outcome decided here."""
        if not receipt_row:
            return
        try:
            import conversations
            conversations.set_zalo_delivery(receipt_row, state, error, reason)
        except Exception as e:  # noqa: BLE001 - a receipt failure must not resend a message
            print(f"[zalo-personal] storing delivery receipt failed: {type(e).__name__}: {e}", file=sys.stderr)

    async def _gui(self, thread: str, cau: str, chat_type: str = "private",
                   meta: Optional[dict] = None, receipt_row: int = 0):
        import zalo_personal_channel as zc
        # Remember BEFORE sending, so a Zalo echo isn't misread as the owner typing.
        zc.ghi_da_gui(self.conn_id, thread, cau)
        tag = {"uid": (meta or {}).get("user_id"), "name": (meta or {}).get("user_name")} if chat_type == "group" else None
        try:
            ok, loi = await gui({"id": self.conn_id}, thread, cau, chat_type, tag)
        except asyncio.CancelledError:
            self._set_delivery(receipt_row, "unknown", reason="interrupted")
            raise
        except Exception as e:  # noqa: BLE001 - a clear exception is a failed attempt, never auto-retry
            ok, loi = False, f"{type(e).__name__}: {e}"
        if ok:
            # Provider/adapter accepted the send; does NOT prove recipient display or read.
            self._set_delivery(receipt_row, "accepted")
        else:
            self._set_delivery(receipt_row, "unknown" if send_uncertain(loi) else "failed", str(loi or ""))
            self.last_error = localefmt.chu(f"Gửi Zalo lỗi: {loi}", f"Zalo send failed: {loi}")[:300]
            print(f"[zalo-personal bot {self.conn_id}] {self.last_error}", file=sys.stderr)
            self._ghi_loi_gui(thread, cau, loi, chat_type)
        return bool(ok)

    async def _gui_anh(self, thread: str, anh: list, chat_type: str = "private"):
        import zalo_personal_channel as zc
        # Remember BEFORE sending, like _gui: each image comes back in the read loop as the account's own message.
        zc.ghi_da_gui_anh(self.conn_id, thread, len(anh))
        ok, loi = await gui_anh({"id": self.conn_id}, thread, anh, chat_type)
        if not ok:
            self.last_error = localefmt.chu(f"Gửi ảnh Zalo lỗi: {loi}", f"Zalo image send failed: {loi}")[:300]
            print(f"[zalo-personal bot {self.conn_id}] {self.last_error}", file=sys.stderr)
            self._ghi_loi_gui(thread, localefmt.chu(f"({len(anh)} ảnh)", f"({len(anh)} image(s))"), loi, chat_type)
        return bool(ok)

    def _ghi_loi_gui(self, thread: str, cau: str, loi: str, chat_type: str):
        """Để lại dấu ở nhật ký bot khi gửi lỗi.

        Câu trả lời đã vào Hộp thư TRƯỚC khi gửi (xem `chatbot_runtime._answer`), còn `last_error`
        bị vòng giám sát xoá sau vài giây. Không có dòng này thì "bot đã trả lời" trong Hộp thư và
        "khách không nhận được gì" nhìn giống hệt nhau, và không chỗ nào cho biết vì sao.
        """
        try:
            import chatbot_log
            cfg = self.cfg_fn() if self.cfg_fn else {}
            bid = str((cfg or {}).get("id") or "")
            if not bid:
                return
            chatbot_log.ghi(bid, {
                "chat_id": thread, "chat_type": chat_type, "user_name": "",
                "hoi": "(bot gửi tin vào " + ("nhóm" if chat_type == "group" else "chat riêng") + ")",
                "dap": cau,
                "loi": f"Gửi Zalo lỗi: {loi}. Câu định gửi: {cau[:200]}",
                "muc_quyen": (cfg or {}).get("muc_quyen") or "suggest",
            })
        except Exception as e:
            print(f"[zalo-personal bot {self.conn_id}] ghi nhật ký lỗi gửi: {e}", file=sys.stderr)
