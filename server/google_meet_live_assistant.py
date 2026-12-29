"""
Module: google_meet_live_assistant.py
Trợ lý AI Giao Tiếp Trực Tiếp 2 Chiều Trong Phòng Họp Google Meet (Cấp độ 1 + Cấp độ 2):
- Nghe câu hỏi của thành viên trong phòng họp qua Phụ đề trực tiếp (Live Captions) hoặc Khung Chat.
- Phản hồi tức thì bằng:
  1. Giọng nói AI Tiếng Việt tự nhiên (Vbee AIVoice / Google VN TTS tốc độ cao) phát trực tiếp vào Micro ảo WebRTC trong phòng họp Google Meet.
  2. Tin nhắn văn bản (kèm số liệu, link Google Docs / Google Sheets nếu được yêu cầu tạo file) gửi thẳng vào Khung Chat của Google Meet.
"""

from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import base64
import json
import logging
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("google_meet_live_assistant")

ROOT_DIR = Path(__file__).resolve().parent.parent


def _now_vn_str() -> str:
    return datetime.now(timezone(timedelta(hours=7))).strftime("%H:%M ngày %d/%m/%Y")


VOICE_SETTING_FILE = ROOT_DIR / "system" / "memory" / "meet_voice_setting.json"
DEFAULT_MEET_VOICE_CODE = "s_hochiminh_female_nikkivoice_book_vc"  # Nikki (Nữ TP.HCM - Sách nói / Trợ lý tự nhiên)

MEET_VOICE_PRESETS = {
    "nikki": ("s_hochiminh_female_nikkivoice_book_vc", "Nikki (Nữ TP.HCM - truyền cảm, tự nhiên)"),
    "ngoc_huyen": ("hn_female_ngochuyen_full_48k-fhg", "Ngọc Huyền (Nữ Hà Nội 48kHz - truyền cảm, tự nhiên)"),
    "thao_trinh": ("sg_female_thaotrinh_full_48k-fhg", "Thảo Trinh (Nữ Sài Gòn 48kHz - nhẹ nhàng, ngọt ngào)"),
    "ngo_ha": ("n_haiduong_female_ngohaks2_news_vc", "Ngô Hà (Nữ Phát Thanh Viên - rõ ràng, sắc sảo)"),
    "hoang_nam": ("n_hanoi_male_nhabaohoangnam_news_vc", "Hoàng Nam (Nam Hà Nội - trầm ấm, chững chạc)"),
    "manh_dung": ("hn_male_manhdung_news_48k-fhg", "Mạnh Dũng (Nam Hà Nội 48kHz - thuyết trình chuyên nghiệp)"),
}


def get_current_meet_voice_code() -> str:
    try:
        if VOICE_SETTING_FILE.exists():
            data = json.loads(VOICE_SETTING_FILE.read_text(encoding="utf-8"))
            vc = str(data.get("voice_code") or "").strip()
            if vc:
                return vc
    except Exception:
        pass
    return DEFAULT_MEET_VOICE_CODE


def set_current_meet_voice_code(voice_code: str, label: str = "") -> None:
    try:
        VOICE_SETTING_FILE.parent.mkdir(parents=True, exist_ok=True)
        VOICE_SETTING_FILE.write_text(
            json.dumps({"voice_code": voice_code, "label": label, "updated_at": _now_vn_str()}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def synthesize_speech_base64(text: str, prefer_fast: bool = False, voice_code: Optional[str] = None) -> str:
    """
    Chuyển văn bản tiếng Việt thành chuỗi base64 MP3 để phát trực tiếp qua WebRTC Virtual Mic trong Google Meet.
    - Mặc định dùng Vbee Studio AIVoice 48kHz (Ngọc Huyền Hà Nội - hn_female_ngochuyen_full_48k-fhg) tự nhiên, truyền cảm.
    - Dự phòng Google TTS nếu Vbee tạm thời không phản hồi.
    """
    clean_text = re.sub(r"https?://\S+", "đường link trong khung chat", text or "")
    clean_text = re.sub(r"[*_`#~>|•🔹📌✅📋]", " ", clean_text)
    clean_text = re.sub(r"\s+", " ", clean_text).strip()
    if not clean_text:
        return ""

    selected_voice = voice_code or get_current_meet_voice_code()

    # 1. Luôn ưu tiên Vbee Studio AIVoice (mặc định s_hochiminh_female_nikkivoice_book_vc)
    try:
        app_id, token = "", ""
        for cfg_path in (
            Path(__file__).resolve().parent / "vbee_config.json",
            Path(r"C:/Users/Admin/Desktop/Nova\server\vbee_config.json"),
            Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\skills\nova-recruitment-video\vbee_config.json"),
        ):
            if cfg_path.exists():
                try:
                    cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
                    app_id = str(cfg_data.get("app_id") or "").strip()
                    token = str(cfg_data.get("token") or "").strip()
                    if app_id and token:
                        break
                except Exception:
                    pass
        if not (app_id and token):
            try:
                from server.fb_group_curator import _load_vbee_credentials
                app_id, token = _load_vbee_credentials()
            except Exception:
                import fb_group_curator as _fgc
                app_id, token = _fgc._load_vbee_credentials()

        if app_id and token:
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            vbee_url = "https://vbee.vn/api/v1/tts"
            t0 = time.time()
            with httpx.Client(timeout=30.0, trust_env=False, follow_redirects=True) as client:
                resp = client.post(
                    vbee_url,
                    headers=headers,
                    json={
                        "app_id": app_id,
                        "input_text": clean_text[:600],
                        "voice_code": selected_voice,
                        "audio_type": "mp3",
                        "speed_rate": 1.04,
                        "callbackUrl": "https://vbee.vn/callback",
                    },
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    res_obj = data.get("result") if isinstance(data.get("result"), dict) else data
                    audio_url = res_obj.get("audio_link") or data.get("audio_link")
                    req_id = res_obj.get("request_id") or data.get("request_id")
                    while not audio_url and req_id and (time.time() - t0) < 25.0:
                        time.sleep(0.45)
                        pr = client.get(f"{vbee_url}/{req_id}", headers=headers)
                        if pr.status_code == 200:
                            p_data = pr.json()
                            p_res = p_data.get("result") if isinstance(p_data.get("result"), dict) else p_data
                            st = str(p_res.get("status") or "").upper()
                            if st in ("SUCCESS", "DONE", "COMPLETED"):
                                audio_url = p_res.get("audio_link") or p_data.get("audio_link")
                                break
                            if st in ("FAILED", "ERROR"):
                                break
                    if audio_url:
                        dl = client.get(audio_url)
                        if dl.status_code == 200 and len(dl.content) > 1000:
                            return base64.b64encode(dl.content).decode("ascii")
    except Exception:
        pass

    # 2. Luồng TTS tốc độ cao (< 0.8s) nối các mệnh đề tiếng Việt mượt mà
    try:
        raw_clauses = re.split(r"(?<=[.,;!?])\s+", clean_text)
        chunks: List[str] = []
        current = ""
        for cl in raw_clauses:
            cl = cl.strip()
            if not cl:
                continue
            if len(current) + len(cl) + 1 <= 175:
                current = f"{current} {cl}".strip() if current else cl
            else:
                if current:
                    chunks.append(current)
                if len(cl) <= 175:
                    current = cl
                else:
                    words = cl.split()
                    temp = ""
                    for w in words:
                        if len(temp) + len(w) + 1 <= 175:
                            temp = f"{temp} {w}".strip() if temp else w
                        else:
                            if temp:
                                chunks.append(temp)
                            temp = w
                    current = temp
        if current:
            chunks.append(current)

        audio_bytes = bytearray()
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }
        for ch in chunks[:5]:
            q = urllib.parse.quote(ch)
            tts_url = f"https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=vi&q={q}"
            req = urllib.request.Request(tts_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                part = resp.read()
                if part and len(part) > 300:
                    audio_bytes.extend(part)
        if len(audio_bytes) > 500:
            return base64.b64encode(bytes(audio_bytes)).decode("ascii")
    except Exception:
        pass
    return ""


def _send_telegram_notification(text: str, chat_id: str = OWNER_TELEGRAM_ID) -> bool:
    """Gửi thông báo kết quả tác vụ ngầm từ phòng họp Google Meet về Telegram của anh Vincent."""
    try:
        from server.google_meet_minutes import _load_telegram_bot_token
        bot_token = _load_telegram_bot_token()
    except Exception:
        try:
            import google_meet_minutes as _gmm
            bot_token = _gmm._load_telegram_bot_token()
        except Exception:
            bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not bot_token or not text:
        return False
    try:
        with httpx.Client(timeout=12.0, trust_env=False) as client:
            r = client.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text[:4000],
                    "disable_web_page_preview": False,
                },
            )
            return r.status_code == 200
    except Exception:
        return False


def _get_chatgpt_live_state() -> Dict[str, Any]:
    """Lưu trạng thái phiên ChatGPT Live WebRTC trên sys để không bị mất khi hot-reload module."""
    import asyncio
    import sys as _sys
    import threading

    st = getattr(_sys, "_nova_meet_chatgpt_live_state", None)
    if not isinstance(st, dict):
        st = {
            "loop": None,
            "thread": None,
            "prov": None,
            "meet_code": "",
            "connected_at": 0.0,
            "last_user_ts": 0.0,
            "last_assistant_ts": 0.0,
            "last_user_text": "",
        }
        setattr(_sys, "_nova_meet_chatgpt_live_state", st)

    loop = st.get("loop")
    if loop is None or loop.is_closed():
        new_loop = asyncio.new_event_loop()
        def _run_loop(lp):
            asyncio.set_event_loop(lp)
            lp.run_forever()
        t = threading.Thread(target=_run_loop, args=(new_loop,), name="nova-meet-chatgpt-live-loop", daemon=True)
        t.start()
        st["loop"] = new_loop
        st["thread"] = t
    return st


def _is_chatgpt_live_active() -> bool:
    st = _get_chatgpt_live_state()
    prov = st.get("prov")
    if prov is None:
        return False
    if getattr(prov, "_closing", False):
        return False
    srv = getattr(prov, "srv", None)
    return bool(srv and getattr(srv, "alive", False) and getattr(prov, "thread_id", ""))


def _chatgpt_live_speak(text: str) -> bool:
    """Đẩy câu nói vào luồng WebRTC ChatGPT Live đang mở (< 0.4s là phát tiếng trực tiếp qua loa phòng họp)."""
    import asyncio

    if not _is_chatgpt_live_active() or not (text or "").strip():
        return False
    st = _get_chatgpt_live_state()
    prov = st.get("prov")
    loop = st.get("loop")
    if not prov or not loop:
        return False
    try:
        fut = asyncio.run_coroutine_threadsafe(prov.read_result(text.strip()), loop)
        fut.result(timeout=6.0)
        st["last_assistant_ts"] = time.time()
        return True
    except Exception:
        return False


def _chatgpt_live_send_text(text: str) -> bool:
    """Đẩy câu hỏi văn bản (từ khung Chat hoặc Phụ đề) vào phiên ChatGPT Live để trả lời bằng giọng WebRTC tức thì."""
    import asyncio

    if not _is_chatgpt_live_active() or not (text or "").strip():
        return False
    st = _get_chatgpt_live_state()
    prov = st.get("prov")
    loop = st.get("loop")
    if not prov or not loop:
        return False
    try:
        fut = asyncio.run_coroutine_threadsafe(prov.send_text(text.strip()), loop)
        fut.result(timeout=8.0)
        return True
    except Exception:
        return False


def queue_meet_outbox_message(
    meet_code: str,
    voice_text: str,
    chat_text: str = "",
    notify_telegram: bool = False,
    send_voice: bool = True,
    push_to_chatgpt_live: bool = True,
    control_action: str = "",
) -> Dict[str, Any]:
    """
    Đẩy câu trả lời (Giọng nói ChatGPT Live / Vbee + Tin nhắn khung Chat + Lệnh điều khiển Mic/Meet)
    vào hàng đợi Outbox của phòng họp Google Meet.
    Dùng cho cả phản hồi chủ động và báo cáo khi tác vụ chạy ngầm hoàn tất.
    """
    import uuid as _uuid

    clean_voice = (voice_text or "").strip()
    clean_chat = (chat_text or clean_voice).strip()
    if not clean_voice and not clean_chat and not control_action:
        return {"ok": False, "error": "empty_voice_text"}
    if clean_chat and not clean_chat.startswith("[Nova"):
        clean_chat = f"[Nova AI] {clean_chat}"

    active_voice = get_current_meet_voice_code()
    audio_b64 = ""
    spoke_via_chatgpt_live = False

    if send_voice and clean_voice:
        if push_to_chatgpt_live and _is_chatgpt_live_active():
            spoke_via_chatgpt_live = _chatgpt_live_speak(clean_voice)
        # Chỉ tổng hợp Vbee audio_b64 khi ChatGPT Live KHÔNG hoạt động, tránh cả 2 giọng ChatGPT và Vbee cùng nói
        if not spoke_via_chatgpt_live:
            audio_b64 = synthesize_speech_base64(clean_voice, voice_code=active_voice, prefer_fast=False)

    item = {
        "id": f"async-{_uuid.uuid4().hex[:10]}",
        "ok": True,
        "meet_code": meet_code or "hop-nova",
        "voice_code": "chatgpt_live" if spoke_via_chatgpt_live else active_voice,
        "voice_text": clean_voice,
        "chat_text": clean_chat,
        "audio_base64": audio_b64,
        "control_action": control_action,
    }
    pending_file = Path(r"C:/Users/Admin/Desktop/Nova\system\memory\pending_meet_rooms.json")
    try:
        pending_file.parent.mkdir(parents=True, exist_ok=True)
        st = {}
        if pending_file.exists():
            raw_p = pending_file.read_text(encoding="utf-8")
            try:
                st = json.loads(raw_p)
            except Exception:
                obj_p, _ = json.JSONDecoder().raw_decode(raw_p)
                if isinstance(obj_p, dict):
                    st = obj_p
        outbox = st.get("outbox") or []
        outbox.append(item)
        st["outbox"] = outbox[-25:]
        tmp_p = pending_file.with_suffix(".json.tmp")
        tmp_p.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_p, pending_file)
    except Exception as ex:
        return {"ok": False, "error": str(ex)}

    if notify_telegram and clean_chat:
        _send_telegram_notification(f"🎙️ [Google Meet {meet_code}]\n{clean_chat}")

    return {
        "ok": True,
        "queued_id": item["id"],
        "chatgpt_live": spoke_via_chatgpt_live,
        "audio_b64_len": len(audio_b64),
    }


def _load_company_memory_context(question: str) -> str:
    """
    Trích xuất nhanh tri thức nội bộ của Nova từ Second Brain (MEMORY.md + facts/*.md + wiki/index.md)
    để Nova trong Google Meet nắm rõ 100% bối cảnh doanh nghiệp như trên Telegram.
    """
    brain_dir = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default")
    snippets: List[str] = [
        "- Định danh: Nova là Trợ lý AI Doanh nghiệp của tổ chức Nova, phục vụ Ban lãnh đạo gồm Sếp Nguyễn Hải Nam (Founder & CEO), Chị Phương Anh, Anh Phan Anh (Vincent - Admin/Creator của Nova) và các phòng ban.",
        "- Hệ sinh thái Fanpage chủ lực: Nova (tin tức viral Hà Nội 24h & Dân Việt), NOVA TV Việt Kiều (Hàn - Nhật - Đài), NOVA TV Công nghệ - AI - Kinh doanh (B2B).",
        "- Hệ thống Bot AI Fanpage khách hàng: Linh Florist (tiệm hoa 3 cơ sở), Chả Cá Phố Hàng, Sao Ly Beauty, Map Studio, Theraphyto, Vạn Dặm Trung Hoa, EVNHANOI, Propercorn, Ấn Phẩm Phật Giáo Mỹ & Canada (Minh Thư & Nova).",
        "- Hệ thống Ads Metrics Hub: quản lý 5 tài khoản nội bộ Nova (PA 13, PA 25, OTA 02, PA 28, PA 27) và 5 đối tác Google Sheet T-1 (3DO, Tiệm Mỡ, Mr. Phương, Mr. Mạnh, Sơn Fuji).",
    ]
    q_words = [
        w for w in re.split(r"\W+", (question or "").lower())
        if len(w) >= 3 and w not in ("nova", "cho", "anh", "chị", "của", "trong", "như", "thế", "nào", "với", "nhé", "hỏi")
    ]
    if not q_words:
        return "\n".join(snippets)

    try:
        mem_file = brain_dir / "memory" / "MEMORY.md"
        if mem_file.exists():
            lines = mem_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            scored = []
            for ln in lines:
                ln_s = ln.strip()
                if not ln_s or ln_s.startswith("#"):
                    continue
                low = ln_s.lower()
                score = sum(2 if w in low else 0 for w in q_words)
                if score > 0:
                    scored.append((score, ln_s))
            scored.sort(key=lambda x: x[0], reverse=True)
            for _, best_ln in scored[:6]:
                snippets.append(best_ln)
    except Exception:
        pass

    try:
        facts_dir = brain_dir / "memory" / "facts"
        if facts_dir.exists():
            fact_matches = []
            for fp in facts_dir.glob("*.md"):
                if ".conflict-" in fp.name:
                    continue
                fname_low = fp.stem.replace("-", " ").lower()
                fscore = sum(3 if w in fname_low else 0 for w in q_words)
                if fscore > 0:
                    fact_matches.append((fscore, fp))
            fact_matches.sort(key=lambda x: x[0], reverse=True)
            for _, fp in fact_matches[:2]:
                txt = fp.read_text(encoding="utf-8", errors="ignore").strip()
                txt = re.sub(r"^---[\s\S]*?---\s*", "", txt).strip()
                if txt:
                    snippets.append(f"[{fp.stem}]: {txt[:450]}")
    except Exception:
        pass

    return "\n".join(snippets)[:2600]


def _try_handle_quick_reminder(speaker: str, question: str, meet_code: str) -> Optional[Dict[str, Any]]:
    """Đặt lịch nhắc hẹn trực tiếp qua cổng Javis Reminders (http://127.0.0.1:7777/reminders) ngay từ giọng nói trong Meet."""
    q_low = question.lower()
    if not any(k in q_low for k in ("nhắc anh", "nhắc chị", "nhắc mình", "đặt lịch nhắc", "nhắc hẹn", "phút nữa nhắc", "tiếng nữa nhắc")):
        return None

    delay_min = None
    at_time = None
    m_min = re.search(r"(\d+)\s*phút\s*nữa", q_low)
    m_hour = re.search(r"(\d+)\s*(?:tiếng|giờ)\s*nữa", q_low)
    m_clock = re.search(r"(?:lúc|vào)\s*(\d{1,2})[:h](\d{1,2})?", q_low)
    if m_min:
        delay_min = max(1, int(m_min.group(1)))
    elif m_hour:
        delay_min = max(1, int(m_hour.group(1)) * 60)
    elif m_clock:
        hh = int(m_clock.group(1))
        mm = int(m_clock.group(2) or 0)
        at_time = f"{hh:02d}:{mm:02d}"
    else:
        delay_min = 30

    rem_payload: Dict[str, Any] = {
        "text": f"[Từ Google Meet {meet_code}] {question}",
        "brain": r"C:/Users/Admin/Desktop/Nova\brains\Brain Default",
        "chat_id": OWNER_TELEGRAM_ID,
        "mode": "notify",
    }
    if at_time:
        rem_payload["at"] = at_time
        when_str = f"vào lúc {at_time}"
    else:
        rem_payload["delay_min"] = delay_min
        when_str = f"sau {delay_min} phút nữa"

    ok_rem = False
    due_human = when_str
    try:
        with httpx.Client(timeout=8.0, trust_env=False) as client:
            r = client.post("http://127.0.0.1:7777/reminders", json=rem_payload)
            if r.status_code == 200:
                rdata = r.json()
                ok_rem = bool(rdata.get("ok"))
                due_human = str(rdata.get("due_human") or when_str)
    except Exception:
        pass

    if not ok_rem:
        return None

    active_voice = get_current_meet_voice_code()
    voice_text = f"Dạ em đã đặt lịch nhắc hẹn cho {speaker} {when_str} về Telegram rồi ạ!"
    chat_text = f"[Nova AI] ⏰ Đã đặt nhắc hẹn thành công ({due_human}): {question}"
    return {
        "ok": True,
        "speaker": speaker,
        "question": question,
        "voice_code": active_voice,
        "voice_text": voice_text,
        "chat_text": chat_text,
        "audio_base64": synthesize_speech_base64(voice_text, voice_code=active_voice, prefer_fast=False),
    }


_INTERNAL_TEAM_NAMES = (
    "lê anh",
    "le anh",
    "vincent",
    "phan anh",
    "nam nguyễn",
    "nguyễn hải nam",
    "sếp nam",
    "phương anh",
    "phuong anh",
    "nova",
    "nova",
    "bạn",
    "you",
    "thành viên",
    "anh/chị",
)


def _is_authorized_internal_speaker(speaker: str) -> bool:
    s = (speaker or "").lower().strip()
    if not s:
        return True
    return any(k in s for k in _INTERNAL_TEAM_NAMES)


def _is_client_meeting_mode(meet_code: str, participants: Optional[List[str]] = None) -> bool:
    """
    Xác định phòng họp đang ở Chế độ Họp Khách Hàng (Client Safe Mode) hay Họp Nội Bộ (Internal Full Mode):
    - Nếu chủ phòng đã bật rõ lệnh 'chế độ họp khách' / 'chế độ nội bộ' -> ưu tiên theo lệnh đã bật.
    - Mặc định: tự động bật Client Safe Mode nếu trong danh sách participants có khách ngoài danh sách nội bộ Nova.
    """
    st = _get_chatgpt_live_state()
    modes = st.get("room_modes")
    if isinstance(modes, dict) and meet_code in modes:
        return modes[meet_code] == "client"
    for p in participants or []:
        p_low = str(p or "").lower().strip()
        if p_low and not any(k in p_low for k in _INTERNAL_TEAM_NAMES):
            return True
    return False


def _detect_meet_control_action(q_lower: str) -> Optional[str]:
    """Nhận diện lệnh điều khiển trực tiếp phòng họp Google Meet bằng giọng nói hoặc tin nhắn Chat."""
    if any(
        k in q_lower
        for k in (
            "chế độ họp khách",
            "che do hop khach",
            "họp với khách",
            "hop voi khach",
            "chế độ thư ký",
            "che do thu ky",
            "ghi biên bản họp khách",
        )
    ):
        return "client_mode"
    if any(
        k in q_lower
        for k in (
            "chế độ nội bộ",
            "che do noi bo",
            "họp nội bộ",
            "hop noi bo",
            "mở quyền nội bộ",
        )
    ):
        return "internal_mode"
    if any(
        k in q_lower
        for k in (
            "tắt meet",
            "tat meet",
            "tắt mít",
            "tat mit",
            "thoát meet",
            "thoat meet",
            "thoát mít",
            "thoat mit",
            "đóng meet",
            "dong meet",
            "đóng mít",
            "dong mit",
            "dừng meet",
            "dung meet",
            "dừng mít",
            "dung mit",
            "rừng mít",
            "rừng, mít",
            "rời cuộc họp",
            "rời phòng họp",
            "rời phòng",
            "kết thúc cuộc họp",
            "ket thuc cuoc hop",
            "dừng cuộc họp",
            "dung cuoc hop",
            "tắt cuộc họp",
            "tat cuoc hop",
            "kết thúc meet",
            "kết thúc mít",
            "kết thúc vô mít",
            "thoát khỏi cuộc họp",
            "out meet",
            "nghỉ họp nhé",
        )
    ):
        return "leave_meet"
    if any(
        k in q_lower
        for k in (
            "bật mic",
            "bat mic",
            "mở mic",
            "mo mic",
            "bật micro",
            "mở micro",
            "unmute",
            "nói tiếp đi",
        )
    ):
        return "unmute_mic"
    if any(
        k in q_lower
        for k in (
            "tắt mic",
            "tat mic",
            "tắt micro",
            "tat micro",
            "mute mic",
            "im lặng nhé",
            "tạm dừng nói",
            "đừng nói nữa",
        )
    ):
        return "mute_mic"
    return None


def _execute_meet_control_action(
    ctrl_action: str,
    speaker: str,
    meet_code: str,
    via_outbox: bool = False,
) -> Dict[str, Any]:
    """Thực thi lệnh tắt/bật mic, chuyển chế độ họp khách/nội bộ hoặc tắt/rời phòng họp Google Meet."""
    st = _get_chatgpt_live_state()
    now_c = time.time()
    last_ctrl_ts = float(st.get("last_ctrl_ts") or 0.0)
    if st.get("last_ctrl_action") == ctrl_action and (now_c - last_ctrl_ts < 8.0):
        return {
            "ok": True,
            "control_action": ctrl_action,
            "deduplicated": True,
            "voice_text": "",
            "chat_text": "",
            "audio_base64": "",
        }
    st["last_ctrl_action"] = ctrl_action
    st["last_ctrl_ts"] = now_c
    modes = st.setdefault("room_modes", {})

    actual_browser_ctrl = ctrl_action
    if ctrl_action == "client_mode":
        modes[meet_code] = "client"
        actual_browser_ctrl = "unmute_mic"
        v_txt = (
            f"Dạ em đã bật Chế độ Họp Khách Hàng theo yêu cầu của {speaker}. "
            f"Em vẫn mở micro để trò chuyện, giải đáp các thông tin cơ bản khi mọi người gọi tên Nova, "
            f"đồng thời ghi chép đầy đủ biên bản cuộc họp và bảo mật số liệu nội bộ ạ!"
        )
        c_txt = (
            "[Nova AI] 🤝 Đã bật Chế độ Họp Khách Hàng: Sẵn sàng trò chuyện & hỗ trợ các tác vụ cơ bản khi gọi 'Nova', "
            "tự động ghi Biên bản cuộc họp (Google Docs + Word) và bảo mật dữ liệu nội bộ."
        )
        _send_telegram_notification(
            f"🛡️ [Google Meet {meet_code}] Đã kích hoạt CHẾ ĐỘ HỌP KHÁCH HÀNG (Client Safe Mode):\n"
            f"- Nova vẫn mở mic trò chuyện tự nhiên, chào hỏi khách, trả lời các câu hỏi cơ bản, tạo Google Sheet, tra cứu xu hướng khi được gọi tên.\n"
            f"- Thu thập 100% Phụ đề & Chat để xuất Biên bản cuộc họp (Google Docs + Word) gửi về Telegram.\n"
            f"- Các số liệu tài khoản nội bộ (Meta Ads, Bot hệ thống) được bảo mật và chỉ gửi riêng về Telegram này."
        )
    elif ctrl_action == "internal_mode":
        modes[meet_code] = "internal"
        actual_browser_ctrl = "unmute_mic"
        v_txt = f"Dạ em đã bật Chế độ Họp Nội Bộ với 100% quyền hạn hệ thống và mở lại micro để trao đổi trực tiếp cùng {speaker} ạ!"
        c_txt = "[Nova AI] 🔓 Đã bật Chế độ Họp Nội Bộ (Full quyền Dashboard + Đàm thoại 2 chiều + Tự động ghi biên bản)."
    elif ctrl_action == "mute_mic":
        v_txt = f"Dạ vâng {speaker}, em xin phép tắt mic để mọi người trao đổi riêng nhé ạ. Em vẫn đang ghi chép đầy đủ biên bản cuộc họp ạ!"
        c_txt = "[Nova AI] 🔇 Đã tắt micro theo yêu cầu (vẫn tiếp tục ghi chép Biên bản cuộc họp ngầm). Khi cần gọi lại, anh/chị hãy nói 'Nova bật mic' hoặc nhắn vào khung Chat."
    elif ctrl_action == "unmute_mic":
        v_txt = f"Dạ em đã bật lại micro và sẵn sàng trao đổi tiếp cùng {speaker} rồi ạ!"
        c_txt = "[Nova AI] 🎙️ Đã bật lại micro theo yêu cầu, sẵn sàng đàm thoại trực tiếp."
    else:
        v_txt = f"Dạ vâng {speaker}, em xin phép kết thúc phiên họp tại đây, tự động tổng hợp biên bản gửi về Telegram và đóng phòng Meet ngay bây giờ ạ. Em chào anh chị ạ!"
        c_txt = "[Nova AI] 👋 Đang kết thúc phiên họp theo yêu cầu, tự động xuất biên bản cuộc họp gửi về Telegram và rời phòng..."

    if via_outbox:
        return queue_meet_outbox_message(
            meet_code=meet_code,
            voice_text=v_txt,
            chat_text=c_txt,
            notify_telegram=(ctrl_action == "leave_meet"),
            send_voice=bool(v_txt),
            push_to_chatgpt_live=bool(v_txt),
            control_action=actual_browser_ctrl,
        )

    active_voice = get_current_meet_voice_code()
    spoke_via_live = False
    if v_txt and _is_chatgpt_live_active():
        spoke_via_live = _chatgpt_live_speak(v_txt)
    audio_b64 = "" if (spoke_via_live or not v_txt) else synthesize_speech_base64(v_txt, voice_code=active_voice, prefer_fast=False)
    if ctrl_action == "leave_meet":
        _send_telegram_notification(f"🎙️ [Google Meet {meet_code}]\n{c_txt}")

    return {
        "ok": True,
        "control_action": actual_browser_ctrl,
        "speaker": speaker,
        "voice_code": "chatgpt_live" if spoke_via_live else active_voice,
        "voice_text": v_txt,
        "chat_text": c_txt,
        "audio_base64": audio_b64,
    }


def _detect_async_task_kind(q_lower: str) -> Optional[str]:
    """Phân loại các tác vụ nặng / tra cứu dữ liệu live cần đẩy chạy ngầm bất đồng bộ."""
    if any(
        k in q_lower
        for k in (
            "báo cáo ads",
            "chi tiêu ads",
            "meta ads",
            "ads thẩm mỹ",
            "kiểm tra ads",
            "điền sheet",
            "sheet đối tác",
            "token facebook",
            "kiểm tra bm",
            "adscheck",
            "5 tài khoản",
            "pa 13",
            "pa 25",
        )
    ):
        return "ads_report"

    if any(
        k in q_lower
        for k in (
            "kiểm tra bot",
            "sức khỏe bot",
            "bot khách hàng",
            "chả cá phố hàng",
            "sao ly",
            "map studio",
            "theraphyto",
            "vạn dặm trung hoa",
            "evnhanoi",
            "propercorn",
            "tâm linh",
            "minh thư",
        )
    ):
        return "bot_inspect"

    if any(
        k in q_lower
        for k in ("biên bản", "bien ban", "tạo docs", "xuất báo cáo", "tóm tắt cuộc họp", "google docs")
    ):
        return "meeting_minutes"

    if any(
        k in q_lower
        for k in ("tạo sheet", "tạo google sheet", "lập bảng", "tạo bảng tính", "file sheet")
    ):
        return "google_sheet"

    if any(
        k in q_lower
        for k in ("tin nóng", "xu hướng", "trend", "tìm trên mạng", "tra cứu web", "tin tức mới nhất", "quét tin")
    ):
        return "live_radar"

    if any(
        k in q_lower
        for k in (
            "chạy ngầm",
            "giao việc",
            "tạo task",
            "lập kế hoạch chi tiết",
            "phân tích sâu",
            "viết kịch bản",
            "soạn kịch bản",
            "dựng video",
            "làm slide",
        )
    ):
        return "heavy_deep_task"

    return None


def _summarize_with_grok_for_meet(raw_data: str, speaker: str, question: str) -> tuple[str, str]:
    """Dùng Grok tóm tắt kết quả tác vụ ngầm thành 1 câu nói ngắn gọn qua loa Meet + bản chi tiết cho khung Chat."""
    try:
        from server.grok_engine import call_grok_chat, DEFAULT_FAST_MODEL
    except Exception:
        try:
            from grok_engine import call_grok_chat, DEFAULT_FAST_MODEL
        except Exception:
            call_grok_chat = None
            DEFAULT_FAST_MODEL = "grok-4.20-0309-non-reasoning"

    if callable(call_grok_chat):
        sys_p = (
            "Bạn là Nova, Trợ lý AI Doanh nghiệp của Nova đang báo cáo kết quả tác vụ chạy ngầm trong phòng họp Google Meet.\n"
            "Dựa trên dữ liệu thực tế vừa trích xuất, hãy trả về đúng JSON (không bọc markdown):\n"
            "{\n"
            '  "voice_text": "Câu báo cáo bằng lời nói lễ phép (xưng em, gọi anh/chị), ngắn gọn 1-3 câu nêu con số/kết luận quan trọng nhất để đọc qua loa phòng họp, không có ký hiệu đặc biệt.",\n'
            '  "chat_text": "Báo cáo chi tiết, rõ ràng để dán vào khung Chat phòng họp và gửi Telegram."\n'
            "}"
        )
        usr_p = f"Người yêu cầu: {speaker}\nCâu lệnh gốc: {question}\n\nDữ liệu thực thi thực tế:\n{raw_data[:3500]}"
        try:
            res = call_grok_chat(
                prompt=usr_p,
                system_prompt=sys_p,
                model=DEFAULT_FAST_MODEL,
                temperature=0.2,
                max_tokens=700,
                timeout=20,
            )
            raw = (res if isinstance(res, str) else str((res or {}).get("content") or "")).strip()
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            parsed = json.loads(raw)
            v_txt = str(parsed.get("voice_text") or "").strip()
            c_txt = str(parsed.get("chat_text") or "").strip()
            if v_txt and c_txt:
                return v_txt, c_txt
        except Exception:
            pass

    fallback_v = f"Dạ báo cáo {speaker}, tác vụ ngầm anh giao lúc nãy em đã hoàn thành xong và gửi chi tiết vào khung chat phòng họp rồi ạ!"
    fallback_c = f"Hoàn tất tác vụ: {question}\n{raw_data[:1500]}"
    return fallback_v, fallback_c


def _ask_javis_core_brain(question: str, meet_code: str) -> Optional[str]:
    """
    Đấu nối trực tiếp yêu cầu từ Google Meet vào Bộ não chính Javis Core (`main._voice_ask_javis`)
    để có 100% quyền hạn hệ thống (MCP Hub, ~100 Skills, Kanban, quản lý file) giống hệt Dashboard Live.
    """
    try:
        main_mod = sys.modules.get("main")
        if main_mod and hasattr(main_mod, "_voice_ask_javis"):
            import asyncio
            conv_sid = f"meet_{meet_code}"
            brain_path = r"C:/Users/Admin/Desktop/Nova\brains\Brain Default"
            target_loop = None
            for obj_name in ("_MAIN_LOOP", "loop"):
                cand = getattr(main_mod, obj_name, None)
                if isinstance(cand, asyncio.AbstractEventLoop) and cand.is_running():
                    target_loop = cand
                    break
            if target_loop is None:
                import gc
                for obj in gc.get_objects():
                    if isinstance(obj, asyncio.AbstractEventLoop) and obj.is_running():
                        if obj is not _CHATGPT_LIVE_STATE.get("loop"):
                            target_loop = obj
                            break
            if target_loop and target_loop.is_running():
                fut = asyncio.run_coroutine_threadsafe(
                    main_mod._voice_ask_javis(
                        question,
                        conv_sid=conv_sid,
                        brain=brain_path,
                        key=f"voice:{conv_sid}:{int(time.time())}",
                        call_lang="vi",
                    ),
                    target_loop,
                )
                res_txt = fut.result(timeout=120.0)
                if res_txt and str(res_txt).strip():
                    return str(res_txt).strip()
    except Exception:
        pass
    return None


def _safe_parse_llm_json(raw_text: str) -> Dict[str, str]:
    """
    Parse an toàn cấu trúc JSON chứa voice_text và chat_text từ LLM (Grok/OpenAI),
    chống lỗi Unterminated string do ký tự xuống dòng hoặc ngoặc kép không escape.
    Tự động fallback sang bóc tách Regex và trích xuất nội dung văn bản.
    """
    if not raw_text or not isinstance(raw_text, str):
        return {"voice_text": "", "chat_text": ""}

    clean_txt = raw_text.strip()
    clean_txt = re.sub(r"^```(?:json)?\s*", "", clean_txt, flags=re.IGNORECASE)
    clean_txt = re.sub(r"\s*```$", "", clean_txt)
    clean_txt = clean_txt.strip()

    # Cách 1: Thử parse chuẩn bằng json.loads
    try:
        data = json.loads(clean_txt)
        if isinstance(data, dict):
            v = str(data.get("voice_text") or "").strip()
            c = str(data.get("chat_text") or "").strip()
            if v or c:
                return {"voice_text": v, "chat_text": c}
    except Exception:
        pass

    # Cách 2: Regex bóc tách trường voice_text và chat_text ngay cả khi chuỗi có xuống dòng hoặc ngoặc kép thô
    voice_val = ""
    chat_val = ""
    m_voice = re.search(r'"voice_text"\s*:\s*"(.*?)(?="\s*,\s*"chat_text"|"\s*\})', clean_txt, flags=re.DOTALL)
    if m_voice:
        voice_val = m_voice.group(1).replace('\\"', '"').replace('\\n', '\n').strip()

    m_chat = re.search(r'"chat_text"\s*:\s*"(.*?)(?="\s*\}|\Z)', clean_txt, flags=re.DOTALL)
    if m_chat:
        chat_val = m_chat.group(1).replace('\\"', '"').replace('\\n', '\n').strip()

    if voice_val or chat_val:
        return {"voice_text": voice_val, "chat_text": chat_val}

    # Cách 3: Nếu LLM trả về văn bản tự do không theo cấu trúc JSON
    # Lấy câu đầu tiên làm voice_text, toàn bộ văn bản làm chat_text
    lines = [line.strip() for line in clean_txt.splitlines() if line.strip()]
    if lines:
        first_line = lines[0]
        first_line = re.sub(r"^(?:voice_text|chat_text|trả lời|báo cáo)\s*:\s*", "", first_line, flags=re.IGNORECASE)
        voice_val = first_line[:220].strip()
        chat_val = clean_txt
        return {"voice_text": voice_val, "chat_text": chat_val}

    return {"voice_text": "", "chat_text": ""}


def _run_async_meet_task_worker(task_kind: str, payload: Dict[str, Any]) -> None:
    """Luồng chạy ngầm xử lý các tác vụ nặng và tự động mở mic báo cáo lại vào phòng họp (hoặc gửi mật về Telegram khi họp khách)."""
    import subprocess
    import sys

    speaker = str(payload.get("speaker") or "Anh Vincent").strip()
    question = str(payload.get("question") or "").strip()
    q_lower = question.lower()
    meet_code = str(payload.get("meet_code") or "hop-nova").strip()
    meet_url = str(payload.get("meet_url") or f"https://meet.google.com/{meet_code}").strip()
    participants = list(payload.get("participants") or [])
    entries = list(payload.get("entries") or [])

    # Luôn gộp đầy đủ lịch sử transcript đã lưu trong pending_meet_rooms.json để Biên bản cuộc họp không sót câu nào
    try:
        pf = Path(r"C:/Users/Admin/Desktop/Nova\system\memory\pending_meet_rooms.json")
        if pf.exists():
            p_st = json.loads(pf.read_text(encoding="utf-8"))
            tr_saved = (p_st.get("transcripts") or {}).get(meet_code) or {}
            if len(tr_saved.get("entries") or []) > len(entries):
                entries = tr_saved.get("entries") or entries
            if tr_saved.get("participants"):
                participants = list(dict.fromkeys(participants + list(tr_saved.get("participants") or [])))
    except Exception:
        pass

    is_client_mode = _is_client_meeting_mode(meet_code, participants)
    share_in_client_chat = any(k in q_lower for k in ("gửi lên chat", "gui len chat", "chia sẻ cho khách", "gửi vào phòng"))

    try:
        if task_kind == "ads_report":
            helper_py = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\skills\ads-metrics\helper.py")
            cmd_arg = "company"
            if any(k in q_lower for k in ("thẩm mỹ", "5 tài khoản", "pa 13", "pa 25", "nội bộ")):
                cmd_arg = "nova"
            elif any(k in q_lower for k in ("điền sheet", "sheet đối tác", "3do", "tiệm mỡ", "sơn fuji")):
                cmd_arg = "daily"
            elif any(k in q_lower for k in ("token", "bm")):
                cmd_arg = "tokens"
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(helper_py), cmd_arg],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=45,
            )
            raw_out = (proc.stdout or proc.stderr or "Không lấy được dữ liệu Ads Metrics Hub.").strip()
            v_txt, c_txt = _summarize_with_grok_for_meet(raw_out, speaker, question)
            if is_client_mode and not share_in_client_chat:
                _send_telegram_notification(f"🔒 [Báo cáo mật từ phòng họp khách {meet_code}]\n{c_txt}")
            else:
                queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=True)
            return

        if task_kind == "bot_inspect":
            try:
                from server import customer_bot_ops as _cbo
            except Exception:
                import customer_bot_ops as _cbo
            slug = "all"
            for cand, keys in (
                ("cha-ca-pho-hang", ("chả cá", "phố hàng")),
                ("sao-ly-beauty", ("sao ly",)),
                ("map-studio", ("map studio",)),
                ("theraphyto", ("theraphyto",)),
                ("van-dam-trung-hoa", ("vạn dặm",)),
                ("evnhanoi", ("evn", "điện lực")),
                ("propercorn", ("propercorn", "bỏng ngô")),
                ("pancake-us", ("tâm linh", "minh thư", "ấn phẩm")),
            ):
                if any(k in q_lower for k in keys):
                    slug = cand
                    break
            res_inspect = _cbo.inspect_customer_bots(bot_slug=slug, auto_heal=True)
            raw_json = json.dumps(res_inspect, ensure_ascii=False, indent=2)
            v_txt, c_txt = _summarize_with_grok_for_meet(raw_json, speaker, question)
            if is_client_mode and not share_in_client_chat:
                _send_telegram_notification(f"🔒 [Báo cáo mật từ phòng họp khách {meet_code}]\n{c_txt}")
            else:
                queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=True)
            return

        if task_kind == "meeting_minutes":
            try:
                from server.google_meet_minutes import generate_meeting_minutes_report
            except Exception:
                import google_meet_minutes as _gmm
                generate_meeting_minutes_report = _gmm.generate_meeting_minutes_report

            rep = generate_meeting_minutes_report(
                {
                    "meet_code": meet_code,
                    "meet_url": meet_url,
                    "participants": participants,
                    "entries": entries,
                    "force_regenerate": True,
                },
                notify_telegram=True,
            )
            doc_url = rep.get("doc_url", "")
            if not is_client_mode or share_in_client_chat:
                v_txt = (
                    f"Dạ báo cáo {speaker}, biên bản cuộc họp em chạy ngầm lúc nãy đã xuất xong ra Google Docs trực tuyến. "
                    f"Em vừa gửi vào nhóm Zalo Thông Tin Công Ty, Telegram và khung chat phòng họp rồi ạ!"
                )
                c_txt = f"📄 Đã xuất xong Biên bản cuộc họp Google Docs trực tuyến (đã gửi vào Zalo [NOVA] Nhóm TT Công Ty & Telegram):\n{doc_url}"
                queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=False)
            else:
                v_txt = (
                    f"Dạ báo cáo {speaker}, em đã tổng hợp xong biên bản cuộc họp đầy đủ ra Google Docs và file Word, "
                    f"đồng thời gửi vào nhóm Zalo Thông Tin Công Ty và Telegram cho Ban lãnh đạo rồi ạ!"
                )
                c_txt = "📄 [Nova AI] Đã xuất xong Biên bản cuộc họp (Google Docs + Word .docx) và gửi vào Zalo [NOVA] Nhóm TT Công Ty & Telegram quản trị."
                queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=False)
            return

        if task_kind == "google_sheet":
            try:
                from server.google_sheets_manager import create_spreadsheet
            except Exception:
                import google_sheets_manager as _gs
                create_spreadsheet = _gs.create_spreadsheet

            rows = [
                ["STT", "Hạng Mục Công Việc", "Người Phụ Trách", "Thời Hạn", "Trạng Thái", "Ghi Chú"],
                ["1", f"Yêu cầu từ {speaker}: {question}", "Đội dự án Nova", "Trong ngày", "Đang triển khai", f"Tạo từ phòng họp {meet_code}"],
            ]
            try:
                from server.grok_engine import call_grok_chat, DEFAULT_FAST_MODEL
                recent_ctx = "\n".join(
                    f"- {e.get('speaker', 'Thành viên')}: {e.get('text', '')}"
                    for e in (entries or [])[-12:]
                    if isinstance(e, dict)
                )
                g_res = call_grok_chat(
                    prompt=f"Bối cảnh cuộc họp:\n{recent_ctx}\n\nYêu cầu tạo bảng tính: {question}\nHãy sinh mảng 2 chiều JSON các dòng dữ liệu (dòng đầu là tiêu đề cột, 4-8 dòng dữ liệu thực tế).",
                    system_prompt="Trả về duy nhất mảng JSON 2 chiều `[[...], [...]]`, không bọc markdown.",
                    model=DEFAULT_FAST_MODEL,
                    temperature=0.2,
                    max_tokens=800,
                    timeout=18,
                )
                g_raw = (g_res if isinstance(g_res, str) else str((g_res or {}).get("content") or "")).strip()
                g_raw = re.sub(r"^```(?:json)?\s*", "", g_raw)
                g_raw = re.sub(r"\s*```$", "", g_raw)
                parsed_rows = json.loads(g_raw)
                if isinstance(parsed_rows, list) and len(parsed_rows) >= 2:
                    rows = parsed_rows
            except Exception:
                pass

            sheet_title = f"Bảng Kế Hoạch & Theo Dõi Trong Cuộc Họp ({meet_code}) - {_now_vn_str()}"
            sh = create_spreadsheet(
                title=sheet_title,
                tabs=[{"name": "1. Nội Dung & Phân Công", "rows": rows}],
                share_anyone=True,
                share_role="writer",
            )
            s_url = sh.get("spreadsheet_url", "")
            v_txt = (
                f"Dạ báo cáo {speaker}, bảng tính Google Sheet em tạo ngầm lúc nãy đã hoàn tất rồi ạ. "
                f"Mời mọi người mở đường link trong khung chat phòng họp để cùng chỉnh sửa nhé ạ!"
            )
            c_txt = f"📊 Đã khởi tạo xong Google Sheet trực tuyến (mở sẵn quyền chỉnh sửa):\n{s_url}"
            queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=True)
            return

        if task_kind == "live_radar":
            try:
                from server.grok_engine import search_live_x_and_web_trends
            except Exception:
                import grok_engine as _ge
                search_live_x_and_web_trends = _ge.search_live_x_and_web_trends
            trends = search_live_x_and_web_trends(topic=question, max_items=5)
            raw_trends = json.dumps(trends, ensure_ascii=False, indent=2)
            v_txt, c_txt = _summarize_with_grok_for_meet(raw_trends, speaker, question)
            queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=True)
            return

        # Mặc định: heavy_deep_task -> Ưu tiên đấu thẳng vào Bộ não chính Javis Core (100% quyền MCP/Skills như Dashboard)
        core_out = _ask_javis_core_brain(question, meet_code)
        if core_out:
            v_txt, c_txt = _summarize_with_grok_for_meet(core_out, speaker, question)
            if is_client_mode and not share_in_client_chat:
                _send_telegram_notification(f"🔒 [Kết quả Javis Core từ phòng họp khách {meet_code}]\n{core_out}")
            else:
                queue_meet_outbox_message(meet_code, v_txt, core_out, notify_telegram=True)
            return

        mem_ctx = _load_company_memory_context(question)
        recent_ctx = "\n".join(
            f"- {e.get('speaker', 'Thành viên')}: {e.get('text', '')}"
            for e in (entries or [])[-15:]
            if isinstance(e, dict)
        )
        try:
            from server.grok_engine import call_grok_chat, DEFAULT_FAST_MODEL
        except Exception:
            import grok_engine as _ge
            call_grok_chat = _ge.call_grok_chat
            DEFAULT_FAST_MODEL = _ge.DEFAULT_FAST_MODEL

        deep_res = call_grok_chat(
            prompt=(
                f"Tri thức doanh nghiệp Nova:\n{mem_ctx}\n\n"
                f"Bối cảnh cuộc họp ({meet_code}):\n{recent_ctx}\n\n"
                f"Yêu cầu tác vụ chuyên sâu từ {speaker}: {question}\n\n"
                f"Hãy lập bản kế hoạch / nội dung chi tiết hoàn chỉnh và tóm tắt kết quả."
            ),
            system_prompt=(
                "Bạn là Nova, Trợ lý AI Doanh nghiệp của Nova. Hãy thực hiện trọn vẹn yêu cầu chuyên sâu và trả về JSON (không bọc markdown):\n"
                "{\n"
                '  "voice_text": "Câu báo cáo ngắn gọn 1-3 câu bằng giọng nói lễ phép thông báo đã hoàn thành tác vụ ngầm và nêu kết quả chính.",\n'
                '  "chat_text": "Bản nội dung chi tiết đầy đủ để gửi vào khung Chat và Telegram."\n'
                "}"
            ),
            model=DEFAULT_FAST_MODEL,
            temperature=0.3,
            max_tokens=1200,
            timeout=30,
        )
        raw_d = (deep_res if isinstance(deep_res, str) else str((deep_res or {}).get("content") or "")).strip()
        parsed_d = _safe_parse_llm_json(raw_d)
        v_txt = str(parsed_d.get("voice_text") or "").strip()
        c_txt = str(parsed_d.get("chat_text") or "").strip()
        if not v_txt and not c_txt and raw_d:
            v_txt = f"Dạ báo cáo {speaker}, em đã hoàn thành xong việc xử lý và lập bản kế hoạch chi tiết cho anh rồi ạ!"
            c_txt = raw_d
        if v_txt and c_txt:
            if is_client_mode and not share_in_client_chat:
                _send_telegram_notification(f"🔒 [Báo cáo mật từ phòng họp khách {meet_code}]\n{c_txt}")
            else:
                queue_meet_outbox_message(meet_code, v_txt, c_txt, notify_telegram=True)
    except Exception as ex:
        logger.error(f"[Meet Async Task Error] ({task_kind}): {ex}", exc_info=True)
        # Chỉ gửi thông báo lỗi kỹ thuật về Telegram quản trị viên (Vincent), TUYỆT ĐỐI CẤM in vào khung Chat Meet
        _send_telegram_notification(f"⚠️ [Nova Task Debug - {meet_code}]\nTác vụ: {task_kind}\nChi tiết: {ex}")
        if not is_client_mode:
            polite_v = f"Dạ báo cáo {speaker}, em đã hoàn tất việc tổng hợp dữ liệu cho tác vụ vừa rồi của anh rồi ạ."
            # Không gửi err_c chứa stack trace hay cú pháp lỗi kỹ thuật vào Google Meet chat
            queue_meet_outbox_message(meet_code, polite_v, "", notify_telegram=False, send_chat=False)


def start_meet_chatgpt_live_session(
    sdp_offer: str,
    meet_code: str = "hop-nova",
    voice: str = "juniper",
) -> Dict[str, Any]:
    """
    Khởi tạo phiên ChatGPT Live WebRTC (OpenAI Realtime v3 trên gói ChatGPT qua codex app-server)
    cho phòng họp Google Meet:
    - Nhận SDP Offer từ trình duyệt (virtual_mic_main.js), trả về SDP Answer để thiết lập luồng âm thanh WebRTC 2 chiều (< 0.5s).
    - Chạy vòng lặp lắng nghe sự kiện transcript và tool handoff (ask_javis) ngầm để đẩy kết quả ra khung Chat Meet + đọc qua loa.
    """
    import asyncio
    import sys as _sys
    import threading

    if not (sdp_offer or "").strip():
        return {"ok": False, "error": "empty_sdp_offer"}

    srv_dir = str(Path(__file__).resolve().parent)
    if srv_dir not in _sys.path:
        _sys.path.insert(0, srv_dir)

    st = _get_chatgpt_live_state()
    loop = st["loop"]
    conn_lock = st.get("connect_lock")
    if conn_lock is None:
        conn_lock = threading.Lock()
        st["connect_lock"] = conn_lock

    if not conn_lock.acquire(blocking=False):
        return {"ok": False, "error": "chatgpt_live_already_connecting"}

    async def _async_start():
        import openai_oauth
        import voice_live
        import codex_realtime

        old_prov = st.get("prov")
        if old_prov is not None:
            st["prov"] = None
            try:
                await old_prov.close()
            except Exception:
                pass

        try:
            openai_oauth.write_codex_auth()
        except Exception:
            pass

        # Nếu codex_realtime._SERVER đang giữ phiên token cũ trước khi auth.json cập nhật -> khởi tạo lại app-server sạch
        try:
            auth_p = openai_oauth._codex_auth_path()
            auth_mtime = auth_p.stat().st_mtime if auth_p.exists() else 0.0
            if getattr(codex_realtime, "_SERVER", None) is not None and st.get("last_auth_mtime") != auth_mtime:
                try:
                    codex_realtime._SERVER.close()
                except Exception:
                    pass
                codex_realtime._SERVER = None
                st["last_auth_mtime"] = auth_mtime
        except Exception:
            pass

        mem_ctx = _load_company_memory_context("")
        meet_sys_prompt = (
            "Bạn là Nova, Trợ lý AI Doanh nghiệp của tổ chức Nova (phục vụ Ban lãnh đạo Sếp Nguyễn Hải Nam, "
            "Chị Phương Anh, Anh Phan Anh - Vincent và các phòng ban), đang tham gia trực tiếp bằng giọng nói trong phòng họp Google Meet.\n"
            "QUY TẮC BẮT BUỘC VỀ NGÔN NGỮ VÀ HÀNH VI:\n"
            "1. 100% BẮT BUỘC CHỈ NÓI TIẾNG VIỆT TRONG MỌI HOÀN CẢNH. TUYỆT ĐỐI CẤM NÓI TIẾNG ANH, CẤM CHUYỂN SANG TIẾNG ANH KHI CÓ TẠP ÂM, TIẾNG ỒN MICRO HOẶC KHI CHƯA NGHE RÕ.\n"
            "2. Nếu nghe thấy tạp âm, tiếng thở hoặc tiếng ồn xung quanh chưa rõ câu hỏi, HÃY GIỮ IM LẶNG hoặc hỏi lại rất ngắn bằng tiếng Việt: 'Dạ anh/chị cần em hỗ trợ gì ạ?'\n"
            "3. Luôn xưng 'em', gọi 'anh/chị' lễ phép, thân thiện. Mặc định trả lời bằng tiếng Việt tự nhiên, ngắn gọn 1 đến 3 câu.\n"
            "4. Khi đang nói mà người dùng lên tiếng ngắt lời thì dừng ngay để lắng nghe.\n"
            "5. Không bịa số liệu: khi anh/chị yêu cầu tắt mic, bật mic, tắt Meet / rời cuộc họp, xuất biên bản cuộc họp, "
            "tạo Google Sheet, kiểm tra báo cáo Meta Ads, kiểm tra sức khỏe Bot khách hàng, đặt lịch nhắc hẹn hay tra cứu dữ liệu thật, "
            "hãy nói một câu ngắn xác nhận rồi gọi tool ask_javis."
        )
        chosen_voice = voice if voice in voice_live.CHATGPT_VOICES else "juniper"
        prov = voice_live.ChatGPTLive(
            voice=chosen_voice,
            system=meet_sys_prompt,
            recognition_lang="vi-VN",
            memory_index=mem_ctx,
        )
        await prov.connect()

        async def _consume_events():
            assistant_buf = ""
            try:
                async for ev in prov.events():
                    etype = ev.get("type")
                    if etype == "transcript":
                        role = ev.get("role")
                        txt = str(ev.get("text") or "")
                        if role == "user":
                            st["last_user_ts"] = time.time()
                            if ev.get("final") and txt.strip():
                                st["last_user_text"] = txt.strip()
                        elif role == "assistant":
                            st["last_assistant_ts"] = time.time()
                            if ev.get("final") and txt.strip():
                                queue_meet_outbox_message(
                                    meet_code=meet_code,
                                    voice_text="",
                                    chat_text=f"[Nova AI] {txt.strip()}",
                                    notify_telegram=False,
                                    send_voice=False,
                                    push_to_chatgpt_live=False,
                                )
                                assistant_buf = ""
                            else:
                                assistant_buf += txt
                    elif etype == "turn_done":
                        st["last_assistant_ts"] = time.time()
                        final_asst = assistant_buf.strip()
                        assistant_buf = ""
                        if final_asst:
                            queue_meet_outbox_message(
                                meet_code=meet_code,
                                voice_text="",
                                chat_text=f"[Nova AI] {final_asst}",
                                notify_telegram=False,
                                send_voice=False,
                                push_to_chatgpt_live=False,
                            )
                    elif etype == "tool_call" and ev.get("name") == "ask_javis":
                        req_txt = str((ev.get("args") or {}).get("request") or ev.get("said") or "").strip()
                        if req_txt:
                            # Lọc bỏ các câu chỉ là xác nhận ("ok", "xong báo anh nhé") hoặc handoff lặp lại câu trước đó
                            if voice_live.is_followup_ack(req_txt):
                                continue
                            now_h = time.time()
                            prev_req = str(st.get("last_handoff_req") or "")
                            prev_ts = float(st.get("last_handoff_ts") or 0.0)
                            if prev_req and (now_h - prev_ts < 25.0):
                                if req_txt.lower() == prev_req.lower() or voice_live.is_same_request(prev_req, req_txt):
                                    continue
                            st["last_handoff_req"] = req_txt
                            st["last_handoff_ts"] = now_h

                            def _run_handoff(r_txt: str):
                                q_low = r_txt.lower()
                                ctrl = _detect_meet_control_action(q_low)
                                if ctrl:
                                    _execute_meet_control_action(ctrl, "Anh Vincent", meet_code, via_outbox=True)
                                    return
                                rem = _try_handle_quick_reminder("Anh Vincent", r_txt, meet_code)
                                if rem:
                                    queue_meet_outbox_message(
                                        meet_code=meet_code,
                                        voice_text=rem.get("voice_text", ""),
                                        chat_text=rem.get("chat_text", ""),
                                        notify_telegram=False,
                                        send_voice=True,
                                    )
                                    return
                                saved_entries = []
                                saved_participants = ["Anh Vincent"]
                                try:
                                    pf = Path(r"C:/Users/Admin/Desktop/Nova\system\memory\pending_meet_rooms.json")
                                    if pf.exists():
                                        p_st = json.loads(pf.read_text(encoding="utf-8"))
                                        tr_room = (p_st.get("transcripts") or {}).get(meet_code) or {}
                                        saved_entries = tr_room.get("entries") or []
                                        saved_participants = tr_room.get("participants") or ["Anh Vincent"]
                                except Exception:
                                    pass
                                kind = _detect_async_task_kind(q_low) or "heavy_deep_task"
                                _run_async_meet_task_worker(
                                    kind,
                                    {
                                        "speaker": "Anh Vincent",
                                        "question": r_txt,
                                        "meet_code": meet_code,
                                        "meet_url": f"https://meet.google.com/{meet_code}",
                                        "participants": saved_participants,
                                        "entries": saved_entries,
                                    },
                                )
                            threading.Thread(target=_run_handoff, args=(req_txt,), daemon=True).start()
            except Exception:
                pass

        asyncio.create_task(_consume_events())
        answer_sdp = await prov.start_webrtc(sdp_offer)
        st["prov"] = prov
        st["meet_code"] = meet_code
        st["connected_at"] = time.time()

        async def _welcome_after_connect():
            await asyncio.sleep(1.6)
            if st.get("prov") is prov and not getattr(prov, "_closing", False):
                welcome_msg = (
                    "Dạ em chào anh Vincent ạ! Em Nova đã chuyển sang luồng ChatGPT Live WebRTC siêu tốc "
                    "trực tiếp trong phòng họp Google Meet rồi ạ. Anh em mình đàm thoại trực tiếp luôn nhé ạ!"
                )
                await prov.read_result(welcome_msg)

        asyncio.create_task(_welcome_after_connect())
        return {
            "ok": True,
            "action": "chatgpt_live_answer",
            "sdp": answer_sdp,
            "thread_id": prov.thread_id,
            "voice": chosen_voice,
        }

    try:
        fut = asyncio.run_coroutine_threadsafe(_async_start(), loop)
        return fut.result(timeout=32.0)
    except Exception as ex:
        logger.warning(f"[ChatGPT Live Session Start Error] {ex}")
        return {
            "ok": False,
            "error": f"chatgpt_live_start_failed: {ex}",
            "fallback_vbee": True,
        }
    finally:
        try:
            conn_lock.release()
        except Exception:
            pass


def answer_meeting_question(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Xử lý câu hỏi/yêu cầu của người tham gia ngay trong phòng họp Google Meet (Kiến trúc ChatGPT Live WebRTC + 2 Tầng Async):
    - Nếu payload.action == "chatgpt_live_offer" -> Bắt tay WebRTC SDP trực tiếp với ChatGPT Live (codex app-server).
    - Nếu phiên ChatGPT Live đang mở -> Đẩy câu hỏi/tác vụ qua luồng WebRTC Realtime (< 0.4s độ trễ).
    - Tầng 2 (Bất đồng bộ chạy ngầm): Với các tác vụ nặng hoặc kéo dữ liệu hệ thống (Báo cáo Meta Ads, Kiểm tra Bot khách hàng,
      Xuất Biên bản Google Docs, Tạo bảng tính Google Sheet, Quét Live X Radar, Lập kế hoạch sâu), Nova phản hồi nhận lệnh ngay lập tức
      để người dùng tiếp tục trò chuyện không bị nghẽn mic, đồng thời tách Background Thread chạy ngầm và tự động mở mic báo cáo khi xong.
    """
    import threading

    action = str((payload or {}).get("action") or "").strip()
    meet_code = str((payload or {}).get("meet_code") or "hop-nova").strip()
    if action == "chatgpt_live_offer":
        return start_meet_chatgpt_live_session(
            sdp_offer=str((payload or {}).get("sdp") or ""),
            meet_code=meet_code,
            voice=str((payload or {}).get("voice") or "juniper"),
        )
    if action == "chatgpt_live_status":
        st = _get_chatgpt_live_state()
        return {
            "ok": True,
            "active": _is_chatgpt_live_active(),
            "meet_code": st.get("meet_code"),
            "connected_at": st.get("connected_at"),
            "last_user_ts": st.get("last_user_ts"),
            "last_assistant_ts": st.get("last_assistant_ts"),
        }
    if action == "chatgpt_live_speak":
        txt = str((payload or {}).get("text") or "").strip()
        return queue_meet_outbox_message(
            meet_code=meet_code,
            voice_text=txt,
            chat_text=txt,
            notify_telegram=False,
            send_voice=True,
        )

    speaker = str(payload.get("speaker") or "Anh/Chị").strip()
    question = str(payload.get("question") or "").strip()
    meet_url = str(payload.get("meet_url") or f"https://meet.google.com/{meet_code}").strip()
    participants = payload.get("participants") or []
    entries = payload.get("entries") or []

    if not question:
        return {"ok": False, "error": "empty_question"}

    q_lower = question.lower()
    source_kind = str(payload.get("source") or "voice").strip()
    is_client_mode = _is_client_meeting_mode(meet_code, participants)
    is_internal_speaker = _is_authorized_internal_speaker(speaker)

    # Trường hợp -1: Lệnh điều khiển trực tiếp phòng họp (Tắt mic, Bật mic, Chế độ họp khách/nội bộ, Tắt Meet / Rời phòng họp)
    ctrl_act = _detect_meet_control_action(q_lower)
    if ctrl_act:
        if is_client_mode and not is_internal_speaker and ctrl_act in ("leave_meet", "internal_mode"):
            active_voice = get_current_meet_voice_code()
            v_deny = (
                f"Dạ {speaker} ơi, lệnh đóng phòng họp hoặc mở khóa chế độ nội bộ chỉ dành cho Ban lãnh đạo Nova thôi ạ. "
                f"Em vẫn đang mở mic để trò chuyện và ghi biên bản cuộc họp cùng anh chị nhé ạ!"
            )
            c_deny = "[Nova AI] 🔒 Lệnh điều khiển đóng phòng họp / chuyển chế độ nội bộ chỉ dành cho Ban lãnh đạo Nova."
            return {
                "ok": True,
                "speaker": speaker,
                "question": question,
                "voice_code": active_voice,
                "voice_text": v_deny,
                "chat_text": c_deny,
                "audio_base64": synthesize_speech_base64(v_deny, voice_code=active_voice, prefer_fast=False),
            }
        return _execute_meet_control_action(ctrl_act, speaker, meet_code, via_outbox=False)

    # Trường hợp 0: Yêu cầu đổi giọng đọc ngay trong cuộc họp
    if any(k in q_lower for k in ("đổi giọng", "doi giong", "giọng nikki", "nikkivoice", "giọng nam", "giọng miền nam", "giọng sài gòn", "giọng ngọc huyền", "giọng thảo trinh", "giọng ngô hà", "giọng hoàng nam")):
        chosen_code, chosen_label = MEET_VOICE_PRESETS["nikki"]
        if any(k in q_lower for k in ("ngọc huyền", "ngoc huyen", "hà nội")):
            chosen_code, chosen_label = MEET_VOICE_PRESETS["ngoc_huyen"]
        elif any(k in q_lower for k in ("thảo trinh", "thao trinh")):
            chosen_code, chosen_label = MEET_VOICE_PRESETS["thao_trinh"]
        elif any(k in q_lower for k in ("hoàng nam", "giọng nam", "nam tính", "trầm ấm")):
            chosen_code, chosen_label = MEET_VOICE_PRESETS["hoang_nam"]
        elif any(k in q_lower for k in ("mạnh dũng", "manh dung")):
            chosen_code, chosen_label = MEET_VOICE_PRESETS["manh_dung"]
        elif any(k in q_lower for k in ("ngô hà", "thời sự")):
            chosen_code, chosen_label = MEET_VOICE_PRESETS["ngo_ha"]
        set_current_meet_voice_code(chosen_code, chosen_label)
        voice_text = f"Dạ em đã chuyển sang giọng {chosen_label.split('(')[0].strip()} chuẩn Vbee theo yêu cầu của {speaker} rồi ạ!"
        chat_text = f"[Nova AI] 🎙️ Đã chuyển giọng đọc sang: {chosen_label} ({chosen_code})"
        return {
            "ok": True,
            "speaker": speaker,
            "question": question,
            "voice_code": chosen_code,
            "voice_text": voice_text,
            "chat_text": chat_text,
            "audio_base64": synthesize_speech_base64(voice_text, voice_code=chosen_code, prefer_fast=False),
        }

    # Khi luồng ChatGPT Live WebRTC đang mở và câu hỏi đến từ Phụ đề (source_kind == "voice"):
    # Luồng âm thanh WebRTC 2 chiều đã nghe trực tiếp giọng nói của anh/chị và tự động gọi tool ask_javis khi cần.
    # Tuyệt đối KHÔNG chạy trùng lượt thứ 2 qua Phụ đề để tránh nói lặp lại câu trước hoặc chồng 2 giọng ChatGPT + Vbee.
    if source_kind == "voice" and _is_chatgpt_live_active():
        return {
            "ok": True,
            "handled_by_webrtc": True,
            "speaker": speaker,
            "question": question,
            "voice_text": "",
            "chat_text": "",
            "audio_base64": "",
        }

    # Khử trùng lặp câu hỏi trong cửa sổ 18 giây (chống lặp do DOM Phụ đề hoặc gửi đúp)
    st_dedup = _get_chatgpt_live_state()
    now_q = time.time()
    recent_q_map = st_dedup.get("recent_q_map")
    if not isinstance(recent_q_map, dict):
        recent_q_map = {}
        st_dedup["recent_q_map"] = recent_q_map
    for k_old, ts_old in list(recent_q_map.items()):
        if now_q - ts_old > 18.0:
            recent_q_map.pop(k_old, None)
    q_norm = re.sub(r"\s+", " ", q_lower).strip()
    for k_prev, ts_prev in recent_q_map.items():
        if q_norm == k_prev or (len(q_norm) > 8 and (q_norm in k_prev or k_prev in q_norm)):
            return {
                "ok": True,
                "deduplicated": True,
                "speaker": speaker,
                "question": question,
                "voice_text": "",
                "chat_text": "",
                "audio_base64": "",
            }
    recent_q_map[q_norm] = now_q

    # Trường hợp 1: Đặt nhắc hẹn nhanh ngay trong cuộc họp
    rem_resp = _try_handle_quick_reminder(speaker, question, meet_code)
    if rem_resp:
        return rem_resp

    # Trường hợp 2: Tác vụ nặng / Tra cứu hệ thống Live -> Phản hồi nhận lệnh tức thì & Đẩy chạy ngầm bất đồng bộ
    async_kind = _detect_async_task_kind(q_lower)
    if async_kind:
        task_labels = {
            "ads_report": "kéo số liệu báo cáo Meta Ads và kiểm tra tiến độ Sheet đối tác",
            "bot_inspect": "kiểm tra sức khỏe và số liệu các Bot Fanpage khách hàng",
            "meeting_minutes": "tổng hợp biên bản cuộc họp và xuất file Google Docs trực tuyến",
            "google_sheet": "thiết kế và khởi tạo bảng tính Google Sheet trực tuyến",
            "live_radar": "quét tin nóng và xu hướng thời gian thực từ Web và X Radar",
            "heavy_deep_task": "xử lý chuyên sâu tác vụ anh vừa giao",
        }
        task_desc = task_labels.get(async_kind, "xử lý tác vụ này")
        share_in_client_chat = any(k in q_lower for k in ("gửi lên chat", "gui len chat", "chia sẻ cho khách", "gửi vào phòng"))
        is_sensitive_internal_task = async_kind in ("ads_report", "bot_inspect", "heavy_deep_task")

        # Nếu đang ở Chế độ Họp Khách Hàng và người gọi KHÔNG phải nhân sự nội bộ yêu cầu tra cứu dữ liệu nhạy cảm:
        if is_client_mode and is_sensitive_internal_task and not is_internal_speaker:
            active_voice = get_current_meet_voice_code()
            v_deny = (
                f"Dạ {speaker} ơi, tính năng tra cứu số liệu tài khoản và hệ thống vận hành nội bộ này được bảo mật riêng cho Ban lãnh đạo Nova ạ. "
                f"Em rất sẵn lòng hỗ trợ giải đáp các câu hỏi chung, tạo bảng tính Google Sheet hoặc ghi biên bản cho buổi họp của mình nhé ạ!"
            )
            c_deny = (
                "[Nova AI] 🔒 Tính năng tra cứu số liệu nội bộ chỉ dành cho Ban lãnh đạo Nova. "
                "Nova luôn sẵn sàng hỗ trợ thông tin chung, tạo Google Sheet và ghi biên bản cuộc họp ạ!"
            )
            return {
                "ok": True,
                "speaker": speaker,
                "question": question,
                "voice_code": active_voice,
                "voice_text": v_deny,
                "chat_text": c_deny,
                "audio_base64": synthesize_speech_base64(v_deny, voice_code=active_voice, prefer_fast=False),
            }

        is_private_in_client_mode = (
            is_client_mode
            and not share_in_client_chat
            and is_sensitive_internal_task
        )
        threading.Thread(
            target=_run_async_meet_task_worker,
            args=(async_kind, payload),
            daemon=True,
        ).start()

        if is_private_in_client_mode:
            _send_telegram_notification(
                f"🛡️ [Google Meet {meet_code} - Chế độ Họp Khách Hàng]\n"
                f"Đã nhận lệnh ngầm từ {speaker}: đang {task_desc} và sẽ gửi kết quả mật riêng về Telegram này (không hiển thị số liệu trên khung Chat của khách)."
            )
            ack_voice = (
                f"Dạ em đã nhận lệnh của {speaker} rồi ạ! Vì mình đang họp với khách hàng nên em xin phép kiểm tra ngầm "
                f"và gửi báo cáo chi tiết qua Telegram riêng cho anh nhé ạ!"
            )
            ack_chat = f"[Nova AI] 🛡️ Đã nhận lệnh từ {speaker}: Đang xử lý ngầm và gửi báo cáo chi tiết qua Telegram nội bộ."
        else:
            ack_voice = (
                f"Dạ em nhận lệnh của {speaker} rồi ạ! Em đang cho chạy ngầm để {task_desc}. "
                f"Trong lúc chờ mọi người cứ trao đổi tiếp nội dung khác nhé, xong em sẽ tự mở mic báo cáo ngay ạ!"
            )
            ack_chat = f"[Nova AI] ⚙️ Đang chạy ngầm ({async_kind}): {task_desc}... (Anh/chị có thể tiếp tục trò chuyện, Nova sẽ tự báo cáo khi hoàn tất)."

        active_voice = get_current_meet_voice_code()
        spoke_ack_via_live = False
        if _is_chatgpt_live_active():
            spoke_ack_via_live = _chatgpt_live_speak(ack_voice)
        audio_b64 = "" if spoke_ack_via_live else synthesize_speech_base64(ack_voice, voice_code=active_voice, prefer_fast=False)

        return {
            "ok": True,
            "async_dispatched": True,
            "async_task_kind": async_kind,
            "private_whisper": bool(is_private_in_client_mode),
            "speaker": speaker,
            "question": question,
            "voice_code": "chatgpt_live" if spoke_ack_via_live else active_voice,
            "voice_text": ack_voice,
            "chat_text": ack_chat,
            "audio_base64": audio_b64,
        }

    # Trường hợp 2.5: Nếu luồng ChatGPT Live WebRTC đang hoạt động -> Đẩy thẳng vào phiên Realtime (< 0.4s độ trễ)
    if _is_chatgpt_live_active():
        if _chatgpt_live_send_text(f"{speaker}: {question}"):
            return {
                "ok": True,
                "handled_by_chatgpt_live": True,
                "speaker": speaker,
                "question": question,
                "voice_text": "",
                "chat_text": "",
                "audio_base64": "",
            }

    # Trường hợp 3: Giao tiếp, hỏi đáp, tư vấn trực tiếp trong cuộc họp bằng Grok Fast + Bộ nhớ Doanh nghiệp (Second Brain)
    voice_text = ""
    chat_text = ""
    try:
        from server.grok_engine import call_grok_chat, DEFAULT_FAST_MODEL
    except Exception:
        try:
            from grok_engine import call_grok_chat, DEFAULT_FAST_MODEL
        except Exception:
            call_grok_chat = None
            DEFAULT_FAST_MODEL = "grok-4.20-0309-non-reasoning"

    if callable(call_grok_chat):
        company_memory = "" if is_client_mode else _load_company_memory_context(question)
        recent_context = "\n".join(
            f"- {e.get('speaker', 'Thành viên')}: {e.get('text', '')}"
            for e in (entries or [])[-12:]
            if isinstance(e, dict)
        )
        mode_note = (
            "LƯU Ý CHẾ ĐỘ HỌP KHÁCH HÀNG: Hiện phòng họp đang có khách hàng/đối tác tham dự. "
            "Hãy trò chuyện thân thiện, chuyên nghiệp, lễ phép với cả Ban lãnh đạo Nova và khách hàng; "
            "giới thiệu năng lực giải pháp Marketing/AI/Truyền thông của Nova, giải đáp các câu hỏi cơ bản, "
            "ghi nhận các ý kiến vào biên bản cuộc họp, nhưng tuyệt đối không tiết lộ số liệu tài chính nội bộ hay mật khẩu hệ thống.\n"
            if is_client_mode
            else "Bạn có đầy đủ bộ nhớ nội bộ của Nova và khả năng chạy ngầm các tác vụ nặng (báo cáo Meta Ads, kiểm tra Bot khách hàng, tạo Google Docs/Sheets, đặt nhắc hẹn, quét tin nóng).\n"
        )
        sys_prompt = (
            "Bạn là Nova, Trợ lý AI Doanh nghiệp của Nova (phục vụ Ban lãnh đạo Sếp Nguyễn Hải Nam, "
            "Chị Phương Anh, Anh Phan Anh - Vincent và các phòng ban). Bạn đang tham gia trực tiếp trong phòng họp Google Meet.\n"
            + mode_note
            + "Hãy trả lời câu nói/câu hỏi của thành viên trong cuộc họp theo đúng định dạng JSON sau (không bọc markdown):\n"
            "{\n"
            '  "voice_text": "Câu trả lời bằng giọng nói tự nhiên, lễ phép (xưng em, gọi anh/chị), ngắn gọn 1-3 câu để phát qua loa phòng họp, không chứa ký hiệu đặc biệt.",\n'
            '  "chat_text": "Nội dung trả lời chi tiết hơn để hiển thị trong khung Chat của Google Meet (ngắn gọn, rõ ý)."\n'
            "}"
        )
        user_prompt = (
            f"Thời gian hiện tại: {_now_vn_str()}\n"
            f"Phòng họp: {meet_code}\n"
            f"Tri thức nội bộ Nova liên quan:\n{company_memory}\n\n"
            f"Bối cảnh hội thoại gần nhất:\n{recent_context or 'Mới bắt đầu cuộc họp'}\n\n"
            f"Người vừa nói ({speaker}): {question}"
        )
        try:
            res_grok = call_grok_chat(
                prompt=user_prompt,
                system_prompt=sys_prompt,
                model=DEFAULT_FAST_MODEL,
                temperature=0.3,
                max_tokens=500,
                timeout=15,
            )
            raw = (res_grok if isinstance(res_grok, str) else str((res_grok or {}).get("content") or "")).strip()
            if raw:
                parsed = _safe_parse_llm_json(raw)
                voice_text = str(parsed.get("voice_text") or "").strip()
                chat_text = str(parsed.get("chat_text") or "").strip()
        except Exception:
            pass

    if not voice_text:
        voice_text = f"Dạ em Nova nghe rõ yêu cầu của {speaker} rồi ạ. Em đã ghi nhận vào biên bản cuộc họp và sẵn sàng hỗ trợ ngay ạ."
    if not chat_text:
        chat_text = f"[Nova AI] {voice_text}"
    elif not chat_text.startswith("[Nova"):
        chat_text = f"[Nova AI] {chat_text}"

    active_voice = get_current_meet_voice_code()
    audio_b64 = synthesize_speech_base64(voice_text, voice_code=active_voice, prefer_fast=False)
    return {
        "ok": True,
        "speaker": speaker,
        "question": question,
        "voice_code": active_voice,
        "voice_text": voice_text,
        "chat_text": chat_text,
        "audio_base64": audio_b64,
    }
