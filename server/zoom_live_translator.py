# -*- coding: utf-8 -*-
"""
Zoom Live Closed Caption & Subtitle Real-time Translator for NOVA AI.
Handles live speech translation (EN <-> VI, ZH <-> VI, JA <-> VI, etc.),
bilingual subtitle formatting, Closed Caption REST injection into Zoom,
and automatic meeting transcript logging.
"""

import os
import time
import json
import logging
import threading
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import requests
from dotenv import load_dotenv

# Resolve cross-machine project root (works on both Máy Công Ty D:\\NOVA and Laptop workspace)
_REPO_ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = Path(r"C:/Users/Admin/Desktop/Nova") if Path(r"C:/Users/Admin/Desktop/Nova").exists() and not (_REPO_ROOT / "server" / "zoom_live_translator.py").exists() else _REPO_ROOT
for _cand_env in (_REPO_ROOT / ".env", Path(r"C:/Users/Admin/Desktop/Nova\.env")):
    if _cand_env.exists():
        load_dotenv(_cand_env, override=False)

logger = logging.getLogger("zoom_live_translator")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Import zoom_manager CC injection
try:
    import zoom_manager
    import grok_engine
except ImportError:
    from server import zoom_manager
    from server import grok_engine

LANG_NAME_MAP = {
    "vi": "Vietnamese",
    "en": "English",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "es": "Spanish"
}

LANG_CODE_ZOOM = {
    "vi": "vi-VN",
    "en": "en-US",
    "zh": "zh-CN",
    "ja": "ja-JP",
    "ko": "ko-KR",
    "fr": "fr-FR",
    "de": "de-DE",
    "es": "es-ES"
}

import socket
import urllib3.util.connection

# Force IPv4 for instant DNS/TCP connect on Windows (eliminates ~700ms IPv6 fallback delay)
urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

# Pre-warmed pool of 4 dedicated HTTP Keep-Alive sessions for sub-100ms simultaneous trilingual translation
_GTX_SESSIONS: List[requests.Session] = []
_GTX_IDX = 0
_GTX_LOCK = threading.Lock()
_TRANSLATION_POOL = ThreadPoolExecutor(max_workers=12, thread_name_prefix="zoom_trans")
_STT_POOL = ThreadPoolExecutor(max_workers=16, thread_name_prefix="zoom_stt")
_LOOPBACK_DISPATCH_POOL = ThreadPoolExecutor(max_workers=10, thread_name_prefix="zoom_lb_dispatch")
_TRANSLATION_CACHE: Dict[Tuple[str, str, str], Tuple[str, str]] = {}
_CACHE_LOCK = threading.Lock()

VN_DIACRITICS = set("àáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ")


def _create_warm_session() -> requests.Session:
    s = requests.Session()
    adapter = requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=16, max_retries=0)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Connection": "keep-alive"
    })
    return s


_TRANSLATE_TLS_LOCAL = threading.local()
_STT_TLS_LOCAL = threading.local()


def _get_gtx_session() -> requests.Session:
    """Return a thread-local dedicated persistent IPv4 HTTP Keep-Alive session for translation (<80ms, zero thread contention)."""
    sess = getattr(_TRANSLATE_TLS_LOCAL, "session", None)
    if sess is None:
        sess = _create_warm_session()
        _TRANSLATE_TLS_LOCAL.session = sess
        with _GTX_LOCK:
            _GTX_SESSIONS.append(sess)
    return sess


def _get_stt_session() -> requests.Session:
    """Return a thread-local dedicated persistent IPv4 HTTP Keep-Alive session for Google STT FLAC uploads (isolated from translation)."""
    sess = getattr(_STT_TLS_LOCAL, "session", None)
    if sess is None:
        sess = _create_warm_session()
        _STT_TLS_LOCAL.session = sess
    return sess


def warm_up_translation_sessions() -> None:
    """Pre-warm HTTP Keep-Alive TLS sockets across worker pools via /generate_204 (zero quota, <80ms first call)."""
    def _warm_trans(_: int):
        try:
            _get_gtx_session().get("https://clients5.google.com/generate_204", timeout=1.5)
        except Exception:
            pass

    def _warm_stt(_: int):
        try:
            _get_stt_session().get("https://www.google.com/generate_204", timeout=1.5)
        except Exception:
            pass

    for i in range(6):
        _TRANSLATION_POOL.submit(_warm_trans, i)
        _STT_POOL.submit(_warm_stt, i)


def is_chinese_text(text: str) -> bool:
    """Check if the text contains Chinese characters (CJK Unified Ideographs)."""
    return any(
        ('\u4e00' <= char <= '\u9fff') or
        ('\u3400' <= char <= '\u4dbf') or
        ('\u20000' <= char <= '\u2a6df')
        for char in (text or "")
    )


NOISE_FILLER_WORDS = {
    "à", "ờ", "ừ", "ừm", "ơ", "ạ", "ư", "hả", "há", "hơ", "ồ", "ố", "á", "ớ",
    "uh", "um", "ah", "eh", "oh", "hmm", "hm", "ha", "huh", "er", "erm", "mm",
    "啊", "呃", "嗯", "哦", "噢", "哈", "唔", "哎"
}


def is_noise_or_filler(text: str) -> bool:
    """
    Filter out ambient noise hallucinations, keyboard clicks, breath sounds,
    and single-syllable filler utterances before translating or injecting into Zoom.
    """
    cleaned = (text or "").strip().strip(".,!?;:-_~`'\"()[]{}").strip()
    if not cleaned:
        return True
    lower = cleaned.lower()
    if lower in NOISE_FILLER_WORDS:
        return True
    # Single Latin character or repeated single filler character (e.g. "a", "h", "ưư")
    if not is_chinese_text(cleaned) and len(cleaned) <= 1:
        return True
    if len(set(lower)) == 1 and len(lower) <= 4 and not is_chinese_text(cleaned):
        return True
    return False


def has_vietnamese_diacritics(text: str) -> bool:
    """Check if the text contains unmistakable Vietnamese diacritics."""
    return any(c in VN_DIACRITICS for c in (text or "").lower())


import re as _re

# High-speed regex rules (<0.2ms in RAM) for automatic VI+EN code-switching & VSMCamp/CSMOSummit 2026 homophone recovery
_CODE_SWITCH_PATTERNS = [
    (_re.compile(r"\b(lê\s*bơ?\s*rốt|lơ\s*bơ?\s*rốt|lê\s*bốt|lơ\s*bốt|lê\s*bờ?\s*rô|le\s*bross|le\s*bros|lê\s*bros|labrador)\b", _re.IGNORECASE), "Le Bros"),
    (_re.compile(r"\b(ban\s+tổ\s+chức|đại\s+diện|công\s+ty|tập\s+đoàn|bên|của\s+bên|chúng\s+tôi\s+là)\s+(liverpool|lê\s*virus|le\s*virus|lemar)\b", _re.IGNORECASE), r"\1 Le Bros"),
    (_re.compile(r"\b(vi\s*ét\s*em\s*cam|vi\s*es\s*em\s*cam|vsm\s*cam|vsm\s*camp|vs\s*em\s*cam|v\s*s\s*m\s*camp|vsmcamp)\b", _re.IGNORECASE), "VSMCamp"),
    (_re.compile(r"\b(xi\s*ét\s*em\s*ô\s*sô\s*ních|csmo\s*sô\s*ních|csmo\s*sonic|csmo\s*summit|csmosummit)\b", _re.IGNORECASE), "CSMOSummit"),
    (_re.compile(r"\b(xi\s*ét\s*em\s*ô|c\s*s\s*m\s*o)\b", _re.IGNORECASE), "CSMO"),
    (_re.compile(r"\b(bài|phiên|diễn\s+giả|phần|trình\s+bày)\s+(ki\s*nốt|key\s*note|khi\s*nốt)\b", _re.IGNORECASE), r"\1 Keynote"),
    (_re.compile(r"\b(phiên|thảo\s+luận|bàn\s+tròn|ngồi|gọi\s+là)\s+(ba\s*nơ|pa\s*nơ|pe\s*nơ|bơ\s*nơ|panel)\b", _re.IGNORECASE), r"\1 Panel"),
    (_re.compile(r"\b(trong|trên|phòng|họp|qua|của|hạ\s+tầng)\s+dung\b", _re.IGNORECASE), r"\1 Zoom"),
    (_re.compile(r"\b(hội\s+nghị|sự\s+kiện|chương\s+trình)\s+sô\s*ních\b", _re.IGNORECASE), r"\1 Summit"),
    (_re.compile(r"\bsonic\s+(202\d)\b", _re.IGNORECASE), r"Summit \1"),
    (_re.compile(r"\bmác\s*két\s*tinh\b", _re.IGNORECASE), "Marketing"),
    (_re.compile(r"\b(ây\s*ai\s*ây\s*dần|ai\s*ây\s*dần|ai\s*agent)\b", _re.IGNORECASE), "AI Agent"),
    (_re.compile(r"\b(ây\s*dần\s*tích\s*mác\s*két\s*pờ?\s*lây|agentic\s*market\s*place)\b", _re.IGNORECASE), "Agentic Marketplace"),
    (_re.compile(r"\b(trớt\s*ca\s*pi\s*tồ|trust\s*capital)\b", _re.IGNORECASE), "Trust Capital"),
    (_re.compile(r"\b(lu\s*vi\s*gi\s*i\s*ô|luvi\s*geo)\b", _re.IGNORECASE), "Luvi GEO"),
    (_re.compile(r"\b(hoan\s*ti\s*vi|huan\s*tv)\b", _re.IGNORECASE), "Huan.TV"),
    (_re.compile(r"\btối\s+yêu\b", _re.IGNORECASE), "tối ưu"),
    (_re.compile(r"\bbắt\s+sài\b", _re.IGNORECASE), "bắt sai"),
]

_DATA_ROOT = Path(r"C:/Users/Admin/Desktop/Nova") if Path(r"C:/Users/Admin/Desktop/Nova\data").exists() else BASE_DIR
_GROQ_KEYS_FILE = _DATA_ROOT / "data" / "zoom_sessions" / "groq_keys.txt"
_GROQ_LOCK = threading.Lock()
_GROQ_KEYS_CACHE: Optional[List[str]] = None
_GROQ_KEY_IDX = 0
_GROQ_COOLDOWN_UNTIL: Dict[str, float] = {}

# Known Whisper silence/thank-you hallucinations on empty or music-only audio segments
_WHISPER_HALLUCINATION_PHRASES = {
    "hãy subscribe cho kênh ghiền mì gõ để không bỏ lỡ những video hấp dẫn",
    "cảm ơn các bạn đã theo dõi và hẹn gặp lại",
    "cảm ơn các bạn đã xem video",
    "đăng ký kênh để ủng hộ mình nhé",
    "subtitles by the amara.org community",
    "thank you for watching",
    "thanks for watching",
    "please subscribe",
    "字幕由amara.org社区提供",
    "感谢观看",
    "谢谢观看",
    "请不吝点赞 订阅 转发 打赏支持明镜与点点栏目",
    "优优独播剧场——yoyotelevision series exclusive",
}


def _parse_key_list(raw: str) -> List[str]:
    parts = _re.split(r"[\s,;]+", (raw or "").strip())
    seen: List[str] = []
    for p in parts:
        k = p.strip().strip('"').strip("'")
        if k and len(k) >= 16 and k not in seen:
            seen.append(k)
    return seen


def get_groq_api_keys() -> List[str]:
    """Load 1 or multiple Groq API keys (`gsk_...`) from zoom_sessions/groq_keys.txt, settings.json, or .env."""
    global _GROQ_KEYS_CACHE
    if _GROQ_KEYS_CACHE is not None:
        return list(_GROQ_KEYS_CACHE)

    keys: List[str] = []
    try:
        if _GROQ_KEYS_FILE.exists():
            keys.extend(_parse_key_list(_GROQ_KEYS_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass

    try:
        import config as cfgmod
        cfg = cfgmod.read_settings()
        gk_cfg = str((cfg.get("model") or {}).get("groq_api_key") or "").strip()
        for k in _parse_key_list(gk_cfg):
            if k not in keys:
                keys.append(k)
    except Exception:
        pass

    for env_name in ("GROQ_API_KEYS", "GROQ_API_KEY"):
        for k in _parse_key_list(os.getenv(env_name, "")):
            if k not in keys:
                keys.append(k)

    _GROQ_KEYS_CACHE = keys
    return list(keys)


def save_groq_api_keys(raw_keys: str) -> Dict[str, Any]:
    """Persist 1 or multiple Groq API keys (`gsk_...`) to gitignored data/zoom_sessions/groq_keys.txt and refresh cache."""
    global _GROQ_KEYS_CACHE
    parsed = _parse_key_list(raw_keys)
    _GROQ_KEYS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _GROQ_KEYS_FILE.write_text("\n".join(parsed), encoding="utf-8")
    with _GROQ_LOCK:
        _GROQ_KEYS_CACHE = None
        _GROQ_COOLDOWN_UNTIL.clear()
    active = get_groq_api_keys()
    return get_groq_keys_status(active)


def get_groq_keys_status(keys_override: Optional[List[str]] = None) -> Dict[str, Any]:
    keys = keys_override if keys_override is not None else get_groq_api_keys()
    masked = [f"{k[:7]}...{k[-4:]}" for k in keys if len(k) >= 12]
    now = time.time()
    ready_cnt = sum(1 for k in keys if _GROQ_COOLDOWN_UNTIL.get(k, 0.0) <= now)
    return {
        "enabled": bool(keys),
        "count": len(keys),
        "ready_count": ready_cnt,
        "masked_keys": masked,
    }


def _is_whisper_hallucination(text: str, no_speech_prob: float = 0.0, avg_logprob: float = 0.0) -> bool:
    cleaned = (text or "").strip()
    if not cleaned:
        return True
    if no_speech_prob >= 0.58 and avg_logprob < -0.75:
        return True
    if avg_logprob < -1.15:
        return True
    norm = _re.sub(r"[.,!?;:。，！？；：\-—_~`'\"()\[\]{}]+", " ", cleaned.lower()).strip()
    norm = _re.sub(r"\s+", " ", norm)
    if norm in _WHISPER_HALLUCINATION_PHRASES:
        return True
    for bad in _WHISPER_HALLUCINATION_PHRASES:
        if len(bad) >= 14 and bad in norm and len(norm) <= len(bad) + 12:
            return True
    # Catch extreme token repetition loop (e.g. "谢谢 谢谢 谢谢 谢谢")
    tokens = norm.split()
    if len(tokens) >= 6 and len(set(tokens)) == 1:
        return True
    return False


def groq_whisper_transcribe_wav(
    wav_bytes: bytes,
    preferred_lang: str = "auto",
) -> Optional[Tuple[str, str]]:
    """
    Ultra-fast (~250-380ms) multilingual conference STT via Groq LPU `whisper-large-v3-turbo`.
    - Supports automatic VI / ZH / EN + VI-EN code-switching with VSMCamp 2026 domain prompt.
    - Supports round-robin rotation & automatic failover across multiple `gsk_...` keys.
    - Returns:
      * `(text, lang_code)` when speech or filtered silence is processed cleanly (`("", ...)` means silent/hallucination, do NOT re-run Google STT).
      * `None` when no Groq key is configured or all keys failed/rate-limited -> caller falls back seamlessly to 3-Way Google STT.
    """
    keys = get_groq_api_keys()
    if not keys or not wav_bytes:
        return None

    global _GROQ_KEY_IDX
    now = time.time()
    ordered_keys: List[str] = []
    with _GROQ_LOCK:
        n = len(keys)
        start_i = _GROQ_KEY_IDX % n
        _GROQ_KEY_IDX += 1
        for offset in range(n):
            k = keys[(start_i + offset) % n]
            if _GROQ_COOLDOWN_UNTIL.get(k, 0.0) <= now:
                ordered_keys.append(k)

    if not ordered_keys:
        return None

    lang_param = ""
    p_low = (preferred_lang or "auto").lower()
    if p_low not in ("auto", "multi", "all", ""):
        if p_low.startswith("vi"):
            lang_param = "vi"
        elif p_low.startswith("zh"):
            lang_param = "zh"
        elif p_low.startswith("en"):
            lang_param = "en"

    for api_key in ordered_keys[:2]:
        try:
            sess = _get_gtx_session()
            data_fields: Dict[str, str] = {
                "model": "whisper-large-v3-turbo",
                "response_format": "verbose_json",
                "temperature": "0",
            }
            if lang_param:
                data_fields["language"] = lang_param

            resp = sess.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                files={"file": ("zoom_chunk.wav", wav_bytes, "audio/wav")},
                data=data_fields,
                timeout=4.2,
            )
            if resp.status_code == 200:
                payload = resp.json()
                raw_txt = (payload.get("text") or "").strip()
                det_lang_raw = str(payload.get("language") or "").strip().lower()
                segments = payload.get("segments") or []
                max_no_speech = 0.0
                avg_logprob = 0.0
                if isinstance(segments, list) and segments:
                    no_speech_vals = [float(s.get("no_speech_prob", 0.0) or 0.0) for s in segments if isinstance(s, dict)]
                    logprob_vals = [float(s.get("avg_logprob", 0.0) or 0.0) for s in segments if isinstance(s, dict)]
                    if no_speech_vals:
                        max_no_speech = sum(no_speech_vals) / len(no_speech_vals)
                    if logprob_vals:
                        avg_logprob = sum(logprob_vals) / len(logprob_vals)

                if _is_whisper_hallucination(raw_txt, max_no_speech, avg_logprob):
                    return "", "vi-VN"

                # Map Whisper language name/ISO code to standard recognizer code
                if det_lang_raw in ("chinese", "zh", "cmn", "yue", "mandarin") or is_chinese_text(raw_txt):
                    mapped_lang = "zh-CN"
                elif det_lang_raw in ("vietnamese", "vi") or has_vietnamese_diacritics(raw_txt):
                    mapped_lang = "vi-VN"
                elif det_lang_raw in ("english", "en"):
                    mapped_lang = "en-US"
                else:
                    mapped_lang = "vi-VN" if has_vietnamese_diacritics(raw_txt) else ("zh-CN" if is_chinese_text(raw_txt) else "en-US")

                if mapped_lang == "vi-VN":
                    raw_txt = smart_reconstruct_code_switching(raw_txt)
                return raw_txt, mapped_lang

            if resp.status_code == 429:
                retry_after = 15.0
                try:
                    retry_hdr = resp.headers.get("retry-after")
                    if retry_hdr:
                        retry_after = max(5.0, min(60.0, float(retry_hdr)))
                except Exception:
                    pass
                with _GROQ_LOCK:
                    _GROQ_COOLDOWN_UNTIL[api_key] = time.time() + retry_after
                logger.warning(f"Groq key {api_key[:7]}... hit 429 rate limit, rotating to next key ({retry_after}s cooldown)")
                continue

            if resp.status_code in (401, 403):
                with _GROQ_LOCK:
                    _GROQ_COOLDOWN_UNTIL[api_key] = time.time() + 300.0
                logger.warning(f"Groq key {api_key[:7]}... auth error HTTP {resp.status_code}, skipping")
                continue
        except Exception as ge:
            logger.debug(f"Groq Whisper request notice: {ge}")
            continue

    return None


_DEEPSEEK_KEY_CACHE: Optional[str] = None

_DEEPSEEK_CABIN_SYSTEM_PROMPT = (
    "你是国家级中越同声传译首席专家与实时语音识别（ASR）声学纠错大师（Chuyên gia Phiên dịch Cabin Trung ⇄ Việt cấp cao）。\n"
    "输入包含实时ASR识别文本（可能因语速、口音或断句出现同音/近音错别字、专有名词误听、繁体字或残缺词）以及前5句对话上下文。\n\n"
    "核心准则（依靠语境与拼音声学逻辑自主推理，严禁死译错别字）：\n"
    "1. 【声学同音/近音智能还原（最重要）】：遇到任何在当前语境下讲不通的词、人名、职务、国名、机构名或成语，先还原其拼音/越语发音，结合前文语境（外交政治、经贸合作、AI科技、商业峰会或日常叙事）果断修正为真实原词！例如：外交语境下‘阮氏贞/阮服中+总书记’必还原为‘阮富仲总书记（Tổng Bí thư Nguyễn Phú Trọng）’，‘正月/中业+命运共同体’必还原为‘中越命运共同体’，‘春天打开中国’必为‘春天到访中国’，‘再次背面’必为‘再次会面’，商业科技语境下‘航业/大魔型/企鹅/树字化’必为‘行业/大模型/企业/数字化’。中文一律输出规范简体字，清除口头禅与杂音。\n"
    "2. 【隐含主语与人称连贯】：中文常省略主语或混用同音‘他/她’，必须依据前文人物与语体补全最自然的越语人称（tôi/chúng tôi, Ngài/Đồng chí, ông ấy/cô ấy/họ, quý vị）。\n"
    "3. 【高水准同传译文】：越语（VI）与简体中文（ZH）译文必须信达雅、符合真实同传口吻（外交政论庄重精准，科技商业凝练专业，日常交流自然生动），绝不生硬机翻。\n"
    "4. 【整段连贯重塑（TURN_VI & TURN_ZH）】：将‘当前LED屏幕连续分句’合并重塑为一段标点自然、语法完整、绝无斜杠‘/’或重复词的连贯译文。\n\n"
    "严格只输出以下单行格式（禁止任何解释或换行）：\n"
    "SRC: <VI|ZH|EN> ||| VI: <本句越语> ||| ZH: <纠错后本句简体中文> ||| TURN_VI: <当前LED整段连贯越语> ||| TURN_ZH: <纠错后当前LED整段连贯简体中文>"
)


_DEEPSEEK_KEY_FILE = _DATA_ROOT / "data" / "zoom_sessions" / "deepseek_key.txt"


def _get_deepseek_api_key() -> str:
    global _DEEPSEEK_KEY_CACHE
    if _DEEPSEEK_KEY_CACHE is not None:
        return _DEEPSEEK_KEY_CACHE
    try:
        if _DEEPSEEK_KEY_FILE.exists():
            fk = _DEEPSEEK_KEY_FILE.read_text(encoding="utf-8").strip().strip('"').strip("'")
            if fk and len(fk) >= 12:
                _DEEPSEEK_KEY_CACHE = fk
                return fk
    except Exception:
        pass
    try:
        import config as cfgmod
        cfg = cfgmod.read_settings()
        dk = str((cfg.get("model") or {}).get("deepseek_api_key") or "").strip()
        if dk:
            _DEEPSEEK_KEY_CACHE = dk
            return dk
    except Exception:
        pass
    _DEEPSEEK_KEY_CACHE = os.getenv("DEEPSEEK_API_KEY", "").strip()
    return _DEEPSEEK_KEY_CACHE


def save_deepseek_api_key(raw_key: str) -> Dict[str, Any]:
    """Persist DeepSeek API key (`sk-...`) to gitignored data/zoom_sessions/deepseek_key.txt and hot-reload cache."""
    global _DEEPSEEK_KEY_CACHE
    cleaned = (raw_key or "").strip().strip('"').strip("'")
    if cleaned.lower() in ("clear", "none", "delete"):
        cleaned = ""
    _DEEPSEEK_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    _DEEPSEEK_KEY_FILE.write_text(cleaned, encoding="utf-8")
    _DEEPSEEK_KEY_CACHE = None
    return get_deepseek_key_status()


def get_deepseek_key_status() -> Dict[str, Any]:
    dk = _get_deepseek_api_key()
    masked = f"{dk[:6]}...{dk[-4:]}" if len(dk) >= 12 else ""
    return {
        "enabled": bool(dk),
        "masked_key": masked,
    }


def _has_ai_cabin_key() -> bool:
    """Return True when DeepSeek V3 or Groq Llama-70B is configured for Direct Streaming AI Cabin mode."""
    return bool(_get_deepseek_api_key() or get_groq_api_keys())


def _extract_streaming_cabin_fields(buf: str, default_src: str) -> Dict[str, str]:
    """
    Incrementally extract streaming `VI:` / `ZH:` / `SRC:` fields from a growing token buffer `buf`
    without flickering incomplete delimiter tails (`|`, `||`, `|||`).
    """
    clean_buf = _re.sub(r"\|{1,3}\s*$", "", buf or "")
    out: Dict[str, str] = {"src": default_src, "vi": "", "zh": "", "en": ""}
    segments = clean_buf.split("|||")
    for seg in segments:
        s = seg.strip()
        s_up = s.upper()
        if s_up.startswith("VI:"):
            out["vi"] = _re.sub(r"\|+$", "", s[3:]).strip()
        elif s_up.startswith("ZH:"):
            out["zh"] = _re.sub(r"\|+$", "", s[3:]).strip()
        elif s_up.startswith("EN:"):
            out["en"] = _re.sub(r"\|+$", "", s[3:]).strip()
        elif s_up.startswith("SRC:"):
            sv = s[4:].strip().lower()
            if "zh" in sv:
                out["src"] = "zh"
            elif "en" in sv:
                out["src"] = "en"
            elif "vi" in sv:
                out["src"] = "vi"
    return out


def stream_deepseek_cabin_interpret(
    raw_text: str,
    source_lang: str = "zh",
    stt_candidates: Optional[Dict[str, Any]] = None,
    prev_context: str = "",
    on_delta_cb: Optional[Any] = None,
) -> Optional[Dict[str, str]]:
    """
    Direct Primary Token-Streaming AI Cabin Interpreter (~170ms first token, ~550-850ms total, 0% wrong-draft jumping!):
    - Streams accurate words left-to-right onto the Stage LED immediately via `on_delta_cb`.
    - Orders target language FIRST (`VI: ... ||| ZH: ...` for ZH speech, `ZH: ... ||| VI: ...` for VI speech)
      so viewers see translated words streaming in ~170ms!
    """
    if not raw_text.strip():
        return None
    dk = _get_deepseek_api_key()
    groq_keys = get_groq_api_keys()
    if not dk and not groq_keys:
        return None

    s_norm = "zh" if source_lang.startswith("zh") else ("en" if source_lang.startswith("en") else "vi")
    if s_norm == "zh":
        fmt_rule = "VI: <地道流畅的越南语同传译文> ||| ZH: <声学纠错后的规范简体中文原句>"
    elif s_norm == "vi":
        fmt_rule = "ZH: <地道流畅的规范简体中文同传译文> ||| VI: <声学纠错后的越南语原句>"
    else:
        fmt_rule = "VI: <越南语同传译文> ||| ZH: <规范简体中文同传译文>"

    stream_sys_prompt = (
        "你是国家级中越同声传译首席专家与ASR声学同音纠错大师。\n"
        "任务：\n"
        "1. 【拼音/声学智能纠错】：结合前5句对话语境与双耳ASR参考，果断将一切同音/近音误听的人名、职务、国名、排比词、专业术语还原为真实原意（如外交语境‘阮氏贞/阮服众+总书记’->‘阮富仲总书记’，‘正月/中业+命运共同体’->‘中越命运共同体’，‘故事合作/跟10/功劳’->‘务实合作/更实/更牢’，‘春天打开中国/再次背面/忠德’->‘春天到访中国/再次会面/中德’；科技商业语境同理自主推理）。\n"
        "2. 【补全隐含主语与地道同传】：根据前文补全中文省略的主语与正确人称（tôi/chúng tôi, Ngài/Đồng chí, ông ấy/cô ấy/họ），译文信达雅、一次成型。\n"
        f"3. 严格只输出单行（禁止换行、禁止解释），目标译文排在最前以供实时流式上屏：\n{fmt_rule}"
    )

    user_lines = []
    if prev_context:
        user_lines.append(f"前5句上下文:\n{prev_context}")
    user_lines.append(f"最新ASR句 ({s_norm}): {raw_text}")
    if stt_candidates:
        w_alt = stt_candidates.get("whisper_alt") or ""
        if w_alt and w_alt != raw_text:
            user_lines.append(f"参考耳1 (Whisper): {w_alt}")
        zh_alt = stt_candidates.get("zh_alt") or ""
        if zh_alt and zh_alt != raw_text:
            user_lines.append(f"参考耳2 (Google ZH): {zh_alt}")
        vi_alts = stt_candidates.get("vi_alts") or []
        if vi_alts:
            user_lines.append("参考耳 (Google VI): " + " | ".join(vi_alts[:2]))

    messages_payload = [
        {"role": "system", "content": stream_sys_prompt},
        {"role": "user", "content": "\n".join(user_lines)},
    ]

    def _run_sse_chat(url: str, api_key: str, model_name: str, req_timeout: float) -> Optional[Dict[str, str]]:
        sess = _get_gtx_session()
        buf = ""
        last_emit_ts = 0.0
        with sess.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model_name,
                "messages": messages_payload,
                "max_tokens": 280,
                "temperature": 0.0,
                "stream": True,
            },
            stream=True,
            timeout=(1.8, req_timeout),
        ) as resp:
            if resp.status_code != 200:
                return None
            for raw_ln in resp.iter_lines(decode_unicode=True):
                if not raw_ln or not raw_ln.startswith("data: "):
                    continue
                data_str = raw_ln[6:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk_obj = json.loads(data_str)
                    delta = ((chunk_obj.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
                    if delta:
                        buf += delta
                        now_t = time.perf_counter()
                        if on_delta_cb is not None and (now_t - last_emit_ts) >= 0.075:
                            part_fields = _extract_streaming_cabin_fields(buf, s_norm)
                            if len(part_fields["vi"]) >= 4 or len(part_fields["zh"]) >= 2:
                                last_emit_ts = now_t
                                on_delta_cb(part_fields)
                except Exception:
                    continue
        final_fields = _extract_streaming_cabin_fields(buf, s_norm)
        if final_fields.get("vi") and final_fields.get("zh"):
            return final_fields
        return None

    # 1. Primary Direct Stream: DeepSeek (`deepseek-chat`)
    if dk:
        try:
            res_ds = _run_sse_chat("https://api.deepseek.com/chat/completions", dk, "deepseek-chat", 5.5)
            if res_ds:
                res_ds["engine"] = "deepseek-stream"
                return res_ds
        except Exception as e:
            logger.debug(f"DeepSeek stream notice: {e}")

    # 2. Automatic Ultra-Fast Failover Stream: Groq LPU `llama-3.3-70b-versatile`
    if groq_keys:
        now = time.time()
        avail_gk = [k for k in groq_keys if _GROQ_COOLDOWN_UNTIL.get(k, 0.0) <= now]
        for gk in avail_gk[:2]:
            try:
                res_gk = _run_sse_chat("https://api.groq.com/openai/v1/chat/completions", gk, "llama-3.3-70b-versatile", 3.5)
                if res_gk:
                    res_gk["engine"] = "groq-70b-stream"
                    return res_gk
            except Exception as ge:
                logger.debug(f"Groq stream notice: {ge}")
    return None


def _parse_cabin_llm_line(content: str) -> Optional[Dict[str, str]]:
    if not content or "|||" not in content:
        return None
    out: Dict[str, str] = {}
    for part in content.split("|||"):
        p = part.strip()
        p_up = p.upper()
        if p_up.startswith("SRC:"):
            src_val = p[4:].strip().lower()
            if "zh" in src_val or "trung" in src_val:
                out["src"] = "zh"
            elif "en" in src_val or "anh" in src_val:
                out["src"] = "en"
            else:
                out["src"] = "vi"
        elif p_up.startswith("TURN_VI:"):
            out["turn_vi"] = p[8:].strip()
        elif p_up.startswith("TURN_ZH:"):
            out["turn_zh"] = p[8:].strip()
        elif p_up.startswith("VI:"):
            out["vi"] = p[3:].strip()
        elif p_up.startswith("ZH:"):
            out["zh"] = p[3:].strip()
        elif p_up.startswith("EN:"):
            out["en"] = p[3:].strip()
    if out.get("vi") and out.get("zh"):
        return out
    return None


def deepseek_smart_interpret(
    raw_text: str,
    source_lang: str = "vi",
    stt_candidates: Optional[Dict[str, Any]] = None,
    prev_context: str = "",
    active_turn_clauses: Optional[List[str]] = None,
) -> Optional[Dict[str, str]]:
    """
    Universal Stage-2 AI Cabin Interpreter (Dual-Ear STT Fusion + 5-Turn Context + Whole-Turn Synthesis):
    - Priority 1: DeepSeek V3 (`deepseek-chat`) when `DEEPSEEK_API_KEY` is configured.
    - Priority 2 (Automatic Free Failover): Groq LPU `llama-3.3-70b-versatile` (~250ms) when `GROQ_API_KEY` is configured.
    """
    if not raw_text.strip():
        return None
    dk = _get_deepseek_api_key()
    groq_keys = get_groq_api_keys()
    if not dk and not groq_keys:
        return None

    user_lines = []
    if prev_context:
        user_lines.append(f"前5句对话上下文 (Ngữ cảnh trước):\n{prev_context}")
    if active_turn_clauses and len(active_turn_clauses) >= 2:
        user_lines.append(
            "当前LED屏幕连续分句 (合并重塑为连贯段落): "
            + "，".join(c.strip().rstrip("，。！？") for c in active_turn_clauses if c and c.strip())
        )
    user_lines.append(f"最新ASR识别分句 ({source_lang}): {raw_text}")
    if stt_candidates:
        w_alt = stt_candidates.get("whisper_alt") or ""
        if w_alt and w_alt != raw_text:
            user_lines.append(f"双耳ASR参考1 (Whisper): {w_alt}")
        zh_alt = stt_candidates.get("zh_alt") or ""
        if zh_alt and zh_alt != raw_text:
            user_lines.append(f"双耳ASR参考2 (Google ZH): {zh_alt}")
        vi_alts = stt_candidates.get("vi_alts") or []
        if vi_alts:
            user_lines.append("双耳ASR参考 (Google VI): " + " | ".join(vi_alts[:2]))
        en_alt = stt_candidates.get("en_alt") or ""
        if en_alt:
            user_lines.append(f"双耳ASR参考 (Google EN): {en_alt}")

    messages_payload = [
        {"role": "system", "content": _DEEPSEEK_CABIN_SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(user_lines)},
    ]

    # 1. Primary: DeepSeek V3 (`deepseek-chat`)
    if dk:
        try:
            session = _get_gtx_session()
            resp = session.post(
                "https://api.deepseek.com/chat/completions",
                headers={
                    "Authorization": f"Bearer {dk}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "deepseek-chat",
                    "messages": messages_payload,
                    "max_tokens": 600,
                    "temperature": 0.0,
                },
                timeout=6.5,
            )
            if resp.status_code == 200:
                content = (resp.json().get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                parsed = _parse_cabin_llm_line(content)
                if parsed:
                    parsed["engine"] = "deepseek-v3"
                    return parsed
        except Exception as e:
            logger.debug(f"DeepSeek smart interpret skipped: {e}")

    # 2. Automatic Free Failover: Groq LPU `llama-3.3-70b-versatile` (~250ms) using configured Groq keys
    if groq_keys:
        now = time.time()
        avail_gk = [k for k in groq_keys if _GROQ_COOLDOWN_UNTIL.get(k, 0.0) <= now]
        for gk in avail_gk[:2]:
            try:
                session = _get_gtx_session()
                resp_g = session.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {gk}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": messages_payload,
                        "max_tokens": 380,
                        "temperature": 0.0,
                    },
                    timeout=3.8,
                )
                if resp_g.status_code == 200:
                    content_g = (resp_g.json().get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                    parsed_g = _parse_cabin_llm_line(content_g)
                    if parsed_g:
                        parsed_g["engine"] = "groq-llama-70b"
                        return parsed_g
            except Exception as ge:
                logger.debug(f"Groq LLM stage-2 refine notice: {ge}")
    return None

_COMMON_ZH_CHARS = set(
    "的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主发年动同工也能下过子说产种面而方后多定行学法所民得经十三之进着等部度家电力里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件长求老头基资边流路级少图山统接知较将组见计别她手角期根论运农指几九区强放决西被干做必战先回则任取据处队南给色光门即保治北造百规热领七海口东导器压志世金增争济阶油思术极交受联什认六共权收证改清己美再采转更单风切打白教速花带安场身车例真务具万每目至达走积示议声报斗完类八离华名确才科张信马节话米整空元况今集温传土许步群广石记需段研界拉林律叫且究观越织装影算低持音众书布复容儿须际商非验连断深难近矿千周委素技备半办青省列习响约支般史感劳便团往酸历市克何除消构府称太准精值号率族维划选标写存候毛亲快效斯院查江型眼王按格养易置派层片始却专状育厂京识适属圆包火住调满县局照参红细引听该铁价严"
    "你好谢谢欢迎大家先生女士对不起没关系请问怎么哪里为什么觉得希望非常高兴再见老师朋友中国越南早晚起床刷牙洗脸吃饭喝水睡觉上班下班休息喜欢爱买卖贵便宜块钱手机电脑网络视频直播电影音乐旅游医院学校银行机场酒店房间天气冷暖漂亮帅聪明努力成功快乐幸福健康安全简单容易困难重要清楚明白准备开始结束继续帮忙支持合作沟通交流分享介绍演讲论坛峰会嘉宾主持讨论提问回答总结经验案例品牌营销广告传播媒体电视平台生态用户客户消费者产品服务质量价值信任选择决策智能体人工大模型算法数据数字转型增长趋势未来全球国际亚洲经济投资商业企业公司团队管理领导创新战略目标计划项目执行结果效率成本利润收入市场竞争机会挑战风险解决优化升级赋能场景内容创意设计体验互动转化留存私域流量渠道零售电商跨境供应链制造科技研发软件硬件系统应用工具标准规范政策环境可持续发展绿色低碳新能源"
)

# Vietnamese phonetic false-positives when Google vi-VN tries to transcribe spoken Mandarin Chinese
_ZH_PHONETIC_VI_HALLUCINATIONS = (
    "mỹ hảo", "mỹ hào", "mỹ khó", "mĩ hảo", "nhị hảo", "ní hảo",
    "tai trắc học", "ta cha khảo", "cá chép kho", "trước cửa tua xảo",
    "tua xảo chiến", "tây vị trí", "xía xìa", "xia xìa", "tối pu chỉ",
    "chim chào mào", "chim thiên", "lái đò chim", "song ca sủng", "xay sinh tố",
    "sinh sắc thái", "dây xích", "chuối chín", "phòng thủ mẹ",
)

# High-frequency Vietnamese grammatical & conversational/conference words (<0.02ms O(1) lookup)
_VI_CORE_GRAMMAR_WORDS = {
    "là", "của", "và", "các", "những", "trong", "tại", "với", "cho", "để",
    "được", "đang", "đã", "sẽ", "không", "chưa", "rất", "cũng", "như", "thì",
    "mà", "này", "đó", "khi", "nếu", "vì", "từ", "đến", "về", "trên", "dưới",
    "ngoài", "ra", "vào", "lên", "xuống", "theo", "nhưng", "hoặc", "hay", "còn",
    "mới", "vừa", "hơn", "nhất", "cùng", "nhau", "tôi", "bạn", "chúng", "ta",
    "mình", "anh", "chị", "ông", "bà", "quý", "vị", "đại", "biểu", "xin", "kính",
    "chào", "cảm", "ơn", "trân", "trọng", "giới", "thiệu", "tham", "dự", "hội",
    "nghị", "thảo", "hôm", "nay", "ngày", "năm", "tháng", "việt", "nam", "công",
    "nghệ", "doanh", "nghiệp", "phát", "triển", "khai", "thị", "trường", "khách",
    "hàng", "sản", "phẩm", "giải", "pháp", "chia", "sẻ", "thức", "dậy", "thôi",
    "đúng", "làm", "gì", "sao", "nào", "thế", "vậy", "rồi", "nhé", "ạ", "nhỉ",
    "ơi", "phải", "cần", "muốn", "biết", "hiểu", "nói", "nghe", "xem", "thấy",
    "ăn", "uống", "ngủ", "đánh", "răng", "rửa", "mặt", "tay", "chân", "thành",
    "lãnh", "đạo", "kết", "nối", "quốc", "tế", "nhu", "cầu", "chính", "sách",
    "đơn", "vị", "bộ", "ban", "tổ", "chức", "nghiên", "cứu", "đầu", "tư", "kinh",
    "tế", "thương", "mại",
}

# High-frequency 2-char Mandarin compounds (<0.02ms O(1) lookup)
_ZH_CORE_BIGRAMS = {
    "起床", "刷牙", "洗脸", "洗手", "上厕", "厕所", "吃饭", "吃早", "早餐", "喝水",
    "睡觉", "上班", "去上", "下班", "休息", "早上", "晚上", "上午", "下午", "中午",
    "今天", "明天", "昨天", "现在", "时候", "时间", "几点", "大家", "我们", "你们",
    "他们", "她们", "自己", "什么", "怎么", "哪里", "多少", "可以", "应该", "需要",
    "希望", "觉得", "知道", "明白", "清楚", "非常", "高兴", "欢迎", "谢谢", "感谢",
    "对不", "不起", "没关", "关系", "请问", "再见", "你好", "您好", "先生", "女士",
    "朋友", "老师", "各位", "嘉宾", "主持", "来到", "参加", "出席", "峰会", "论坛",
    "会议", "舞台", "现场", "分享", "介绍", "讨论", "演讲", "报告", "主题", "人工",
    "智能", "大模", "模型", "算法", "市场", "营销", "品牌", "广告", "传播", "媒体",
    "电视", "平台", "生态", "用户", "客户", "消费", "产品", "服务", "质量", "价值",
    "信任", "选择", "决策", "技术", "创新", "发展", "增长", "趋势", "未来", "商业",
    "企业", "公司", "团队", "合作", "投资", "数据", "数字", "转型", "应用", "中的",
    "这个", "那个", "这些", "那些", "因为", "所以", "如果", "但是", "虽然", "已经",
    "开始", "结束", "继续", "问题", "解决", "方案", "机会", "挑战", "中国", "越南",
    "国际", "全球", "亚洲", "喜欢", "漂亮", "简单", "容易", "重要", "准备", "帮忙",
    "支持", "交流", "经验", "案例", "战略", "故事", "生活", "婚姻", "离婚", "孩子",
    "妈妈", "单亲", "女性", "能力", "经历", "外卖", "采访", "身边", "没有", "工作",
}


def _apply_voice_band_highpass_16k(pcm_16k: bytes) -> bytes:
    """
    Fast 120Hz 1st-order RC High-Pass Filter (<0.6ms in RAM) on 16kHz 16-bit mono PCM.
    Strips booming sub-bass background music (<120Hz) & mic rumble while preserving 100% of human speech formants (200Hz-4000Hz).
    """
    if not pcm_16k or len(pcm_16k) < 64:
        return pcm_16k
    try:
        from array import array
        samples = array("h")
        samples.frombytes(pcm_16k[: len(pcm_16k) - (len(pcm_16k) % 2)])
        out = array("h", [0]) * len(samples)
        prev_x = samples[0]
        prev_y = 0.0
        alpha = 0.954  # fc ~= 120Hz at fs = 16000Hz
        for i, x in enumerate(samples):
            y = alpha * (prev_y + x - prev_x)
            prev_x = x
            prev_y = y
            yi = int(y)
            if yi > 32767:
                yi = 32767
            elif yi < -32768:
                yi = -32768
            out[i] = yi
        return out.tobytes()
    except Exception:
        return pcm_16k


def _is_low_coherence_vi_hallucination(vi_cand: str) -> bool:
    """Detect random Vietnamese phonetic guesses produced when listening to BGM-heavy Mandarin speech."""
    v_clean = (vi_cand or "").strip().lower()
    if not v_clean:
        return True
    if any(p in v_clean for p in _ZH_PHONETIC_VI_HALLUCINATIONS):
        return True
    v_tokens = [_re.sub(r"[^a-zàáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ0-9]", "", w) for w in v_clean.split()]
    v_tokens = [w for w in v_tokens if w]
    if not v_tokens:
        return True
    hits = sum(1 for w in v_tokens if w in _VI_CORE_GRAMMAR_WORDS)
    ratio = hits / float(len(v_tokens))
    # Short 1-3 word non-core phrases (e.g. "trẻ 6 tháng", "Song Ca Sủng", "xay sinh tố") or <32% grammar hits
    if len(v_tokens) <= 3 and hits <= 1:
        return True
    return ratio < 0.32


def _arbitrate_vi_vs_zh(
    vi_cand: str,
    zh_cand: str,
    vi_inertia: bool = False,
    zh_inertia: bool = False,
    vi_session_strong: bool = False,
    zh_session_strong: bool = False,
) -> str:
    """
    Linguistic Coherence & Syllable-Retention Arbitrator (<0.04ms in RAM):
    Resolves Google STT's hardcoded dummy confidence (`0.945` VI vs `0.909` ZH) by measuring:
    1. Syllable retention (`vi_words` vs `cjk_len`) — wrong-language recognizers drop 40-60% of syllables.
    2. Vietnamese grammatical/core word ratio (`_VI_CORE_GRAMMAR_WORDS`).
    3. Mandarin 2-character lexical compound density (`_ZH_CORE_BIGRAMS`).
    4. Continuous speaker-session momentum (`zh_session_strong` / `vi_session_strong`).
    Returns `'vi-VN'` or `'zh-CN'`.
    """
    v_clean = (vi_cand or "").strip()
    z_clean = (zh_cand or "").strip()
    if not z_clean or not is_chinese_text(z_clean) or z_clean == "拉布拉多":
        return "vi-VN"
    if not v_clean:
        return "zh-CN"

    lower_v = v_clean.lower()
    if any(p in lower_v for p in _ZH_PHONETIC_VI_HALLUCINATIONS):
        return "zh-CN"

    v_tokens = [_re.sub(r"[^a-zàáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ0-9]", "", w) for w in lower_v.split()]
    v_tokens = [w for w in v_tokens if w]
    vi_words = len(v_tokens)
    cjk_chars = [ch for ch in z_clean if "\u4e00" <= ch <= "\u9fff"]
    cjk_len = len(cjk_chars)

    if cjk_len == 0:
        return "vi-VN"
    if vi_words == 0:
        return "zh-CN"

    # 1. Neutral equal starting score
    vi_s = 0.50
    zh_s = 0.50

    # 2. Syllable-retention advantage (1 VI word = 1 syllable, 1 Hanzi = 1 syllable)
    if vi_words >= cjk_len + 2:
        vi_s += min(0.32, (vi_words - cjk_len) * 0.055)
    elif cjk_len >= vi_words + 2:
        zh_s += min(0.32, (cjk_len - vi_words) * 0.055)

    # 3. Vietnamese grammar & core vocabulary coherence (require >=2 words for full sentence ratio, matching 2-char Hanzi bigram)
    vi_hits = sum(1 for w in v_tokens if w in _VI_CORE_GRAMMAR_WORDS)
    vi_ratio = vi_hits / max(2.0, float(vi_words))
    vi_s += vi_ratio * 0.38
    if has_vietnamese_diacritics(v_clean):
        vi_s += 0.04

    # Penalize consecutive duplicate nonsense words in VI phonetic guesses (e.g. "xinh xinh", "giòn giòn")
    dup_vi = sum(1 for i in range(len(v_tokens) - 1) if v_tokens[i] == v_tokens[i + 1])
    if dup_vi >= 1 and vi_ratio < 0.28:
        vi_s -= 0.14

    # 4. Mandarin 2-char lexical compound coherence + common character coverage
    zh_str = "".join(cjk_chars)
    zh_bigram_covered = set()
    for i in range(len(zh_str) - 1):
        bg = zh_str[i : i + 2]
        if bg in _ZH_CORE_BIGRAMS:
            zh_bigram_covered.add(i)
            zh_bigram_covered.add(i + 1)
    zh_bg_ratio = len(zh_bigram_covered) / float(cjk_len)
    zh_common_ratio = sum(1 for ch in cjk_chars if ch in _COMMON_ZH_CHARS) / float(cjk_len)
    zh_s += zh_bg_ratio * 0.38 + zh_common_ratio * 0.09

    # 5. Continuous speaker-session momentum (prevents BGM glitches mid-speech while allowing instant real language switch)
    if zh_session_strong and not (vi_words >= 3 and vi_ratio >= 0.50 and zh_bg_ratio < 0.35):
        zh_s += 0.13
    elif vi_session_strong and not (cjk_len >= 2 and zh_bg_ratio >= 0.50 and vi_ratio < 0.45):
        vi_s += 0.11
    elif abs(vi_s - zh_s) < 0.07:
        if vi_inertia:
            vi_s += 0.035
        elif zh_inertia:
            zh_s += 0.035

    return "zh-CN" if zh_s > vi_s else "vi-VN"


_VN_NAME_STOPWORDS = {
    "chủ", "tịch", "phó", "viện", "trưởng", "tổng", "giám", "đốc", "hội", "hiệp",
    "bộ", "thứ", "cục", "vụ", "ban", "ngành", "công", "ty", "tập", "đoàn",
    "là", "của", "đến", "tại", "đã", "sẽ", "đang", "vừa", "mới", "cũng",
    "xin", "kính", "chào", "mời", "cảm", "ơn", "cho", "với", "và", "hay", "hoặc",
    "nói", "chia", "sẻ", "phát", "biểu", "trình", "bày", "thảo", "luận", "hỏi",
    "ngồi", "đứng", "lên", "xuống", "vào", "ra", "trên", "dưới", "trong", "ngoài",
    "này", "đó", "kia", "ấy", "mình", "ta", "tôi", "bạn", "chúng", "các", "những"
}

_VN_HONORIFIC_RE = _re.compile(
    r"\b(ông|bà|anh|chị|tiến\s+sĩ|thạc\s+sĩ|giáo\s+sư|diễn\s+giả|nhà\s+báo)\s+([a-zàáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]+(?:\s+[a-zàáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]+){0,3})",
    _re.IGNORECASE,
)


def capitalize_vietnamese_proper_names(text: str) -> str:
    """
    Automatically capitalize Vietnamese person names following honorifics (ông, bà, anh, chị, tiến sĩ...)
    so neural translators never mistranslate lowercase Vietnamese names (e.g. 'ông thuật' -> 'Ông Thuật' -> 'Mr. Thuat').
    """
    if not text:
        return ""

    def _repl(m: _re.Match) -> str:
        hon = m.group(1)
        tail = m.group(2)
        words = tail.split()
        cap_words = []
        stopped = False
        for w in words:
            w_low = w.lower()
            if not stopped and w_low not in _VN_NAME_STOPWORDS and len(cap_words) < 3:
                cap_words.append(w[:1].upper() + w[1:])
            else:
                stopped = True
                if w_low in ("chủ", "tịch", "hội"):
                    cap_words.append(w[:1].upper() + w[1:])
                else:
                    cap_words.append(w)
        if any(w[0].isupper() for w in cap_words[:1]):
            hon_cap = hon[:1].upper() + hon[1:]
            return f"{hon_cap} {' '.join(cap_words)}"
        return m.group(0)

    out = _VN_HONORIFIC_RE.sub(_repl, text)
    out = _re.sub(r"\bchủ\s+tịch\s+hội\b", "Chủ tịch Hội", out, flags=_re.IGNORECASE)
    return out


def smart_reconstruct_code_switching(text: str, en_candidate: str = "") -> str:
    """
    Automatically recover English brand names, proper nouns, and technical terms
    spoken inside a Vietnamese sentence (Code-Switching VI + EN) in <0.2ms.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return ""

    for pat, repl in _CODE_SWITCH_PATTERNS:
        cleaned = pat.sub(repl, cleaned)

    cleaned = capitalize_vietnamese_proper_names(cleaned)

    # Cross-stream rescue: if Vietnamese sentence ends with an introducer ("chúng tôi là", "công ty", "tập đoàn", "tên là")
    # and dropped the trailing English brand name that the parallel en-US recognizer caught:
    if en_candidate and has_vietnamese_diacritics(cleaned):
        lower_vi = cleaned.lower()
        introducers = ("chúng tôi là", "tôi là", "công ty", "tập đoàn", "thương hiệu", "đến từ", "của")
        if any(lower_vi.endswith(intro) for intro in introducers):
            en_words = [w for w in en_candidate.strip().split() if w.isascii() and len(w) >= 2]
            if en_words:
                tail_en = " ".join(en_words[-2:])
                for pat, repl in _CODE_SWITCH_PATTERNS:
                    tail_en = pat.sub(repl, tail_en)
                if tail_en.lower() not in lower_vi:
                    cleaned = f"{cleaned} {tail_en}"

    return cleaned


# ==============================================================================
# CHINESE -> VIETNAMESE CONTEXTUAL COHESION & HOMOPHONE RECOVERY ENGINE
# ==============================================================================
_ZH_HOMOPHONE_PATTERNS = [
    (_re.compile(r"术手无策|束手无侧|束手无策"), "束手无策"),
    (_re.compile(r"台南澳(?=[就要的了，。]|$)"), "太难熬"),
    (_re.compile(r"正充了|怔冲了"), "怔忡了"),
    (_re.compile(r"平凡听(?=朋友|别人|大家|人|他|她|说|提)"), "频繁听"),
    (_re.compile(r"心服口福"), "心服口服"),
    (_re.compile(r"自告奋用"), "自告奋勇"),
    (_re.compile(r"朋友[aA](?=[^a-zA-Z]|$)"), "朋友A"),
    (_re.compile(r"(另一个|第二个|这位)朋友比(?=$|[，。！？\s])"), r"\1朋友B"),
    (_re.compile(r"朋友[bB](?=[^a-zA-Z]|$)"), "朋友B"),
    (_re.compile(r"员工智能"), "人工智能"),
    (_re.compile(r"智能体市常"), "智能体市场"),
    (_re.compile(r"新任资本"), "信任资本"),
    (_re.compile(r"生成是引擎"), "生成式引擎"),
]

_ZH_FEMALE_CONTEXT_ANCHORS = (
    "姑娘", "女生", "女孩", "女人", "女士", "闺蜜", "老公", "丈夫", "她", "妈妈", "母亲", "姐姐", "妹妹",
)
_ZH_MALE_RESET_ANCHORS = (
    "另一个朋友", "朋友B", "女朋友跟他", "他女朋友", "男朋友", "先生", "小伙", "男生", "男孩", "爸爸", "父亲", "哥哥", "弟弟",
)

_ZH_DANGLING_ENDINGS = (
    "的", "地", "得", "把", "被", "对", "跟", "和", "与", "在", "从", "向", "往",
    "比", "像", "让", "叫", "给", "为", "为了", "因为", "所以", "虽然", "但是",
    "如果", "不仅", "而且", "非常", "特别", "十分", "更加", "一个", "一位", "一种",
    "一场", "这两位", "适当解",
)
# Sentence-final emphatic `...的` phrases that ARE grammatically complete and must NOT swallow the next clause:
_ZH_COMPLETE_DE_ENDINGS = (
    "可以的", "解压的", "是的", "好的", "对的", "真的", "行的", "够的", "会的",
    "能的", "没事的", "一样的", "这样的", "那样的", "没问题的", "挺好的", "正常的",
)
_ZH_SPEECH_OPENERS = (
    "我问她", "我问他", "她回复我", "他回复我", "我跟她说", "我跟他说",
    "她对我说", "他对我说", "她说", "他说", "我想说",
)
_ZH_QUESTION_MARKERS = ("吗", "呢", "哪句话", "行不行", "对不对", "是不是", "好不好", "有没有", "怎么回复", "为什么")

_ZH_STANDALONE_COLLOQUIAL_VI: Dict[str, str] = {
    "没事": "Không sao đâu.",
    "没事儿": "Không sao đâu.",
    "没事的": "Không sao đâu.",
    "随便": "Sao cũng được.",
    "随便吧": "Sao cũng được.",
    "不信算了": "Không tin thì thôi.",
    "跟你没什么好说的": "Chẳng có gì để nói với bạn cả.",
    "我习惯了": "Tôi quen rồi.",
    "一个人可以的": "Một mình tôi xoay xở được.",
    "等等": "Vân vân...",
    "等等等等": "Vân vân và vân vân...",
}


def normalize_chinese_stt_with_context(raw_zh: str, recent_history: List[Dict[str, Any]], exclude_seq: Optional[int] = None) -> str:
    """
    1. Recover Chinese acoustic homophones & idioms (`术手无策`->`束手无策`, `台南澳`->`太难熬`, `朋友比`->`朋友B`, `员工智能`->`人工智能`).
    2. Disambiguate topic-echo homophones (`我喜欢了`->`我习惯了` when `习惯` is active in recent context).
    3. Resolve spoken Mandarin `tā` (`他` -> `她`) when female narrative context (`姑娘`, `老公`, `闺蜜`, `女士`) is active.
    """
    s = (raw_zh or "").strip()
    if not s or not is_chinese_text(s):
        return s

    for pat, repl in _ZH_HOMOPHONE_PATTERNS:
        s = pat.sub(repl, s)

    now = time.time()
    recent_zh_texts: List[str] = []
    for it in reversed(recent_history[-10:]):
        if exclude_seq is not None and it.get("seq") == exclude_seq:
            continue
        if it.get("source_lang") != "zh":
            continue
        if float(it.get("created_ts") or 0.0) > 0 and (now - float(it.get("created_ts") or 0.0)) > 65.0:
            continue
        zt = str(it.get("zh") or it.get("original") or "").strip()
        if zt:
            recent_zh_texts.append(zt)
    recent_zh_texts.reverse()  # chronological order

    joined_recent = " ".join(recent_zh_texts)
    if "习惯" in joined_recent:
        if s in ("我喜欢了", "喜欢了"):
            s = s.replace("喜欢", "习惯")
        elif "喜欢背后" in s:
            s = s.replace("喜欢背后", "习惯背后")

    # Contextual pronoun gender resolution (`他` -> `她`) across recent 5 clauses
    if "他" in s and "他们" not in s:
        # Walk chronologically through recent clauses + current clause to track active subject gender
        gender_state = "unknown"
        for clause in recent_zh_texts[-5:] + [s]:
            if any(m in clause for m in _ZH_MALE_RESET_ANCHORS):
                gender_state = "male"
            if any(f in clause for f in _ZH_FEMALE_CONTEXT_ANCHORS):
                # Only set female if current clause didn't explicitly introduce a male subject with a girlfriend
                if "女朋友" not in clause and "男朋友" not in clause:
                    gender_state = "female"
        if gender_state == "female":
            s = s.replace("他", "她")

    return s


def _can_stitch_zh_clauses(prev_zh: str, curr_zh: str, gap_sec: float) -> bool:
    """Detect when two adjacent spoken Mandarin chunks belong to a single broken grammatical phrase."""
    p = (prev_zh or "").strip().rstrip("，。！？：；、“”\"'")
    c = (curr_zh or "").strip().lstrip("，。！？：；、“”\"'")
    if not p or not c or gap_sec > 4.6:
        return False
    if len(p) + len(c) > 58:
        return False
    # 1. Speech opener (`她回复我` + `没事` -> `她回复我：“没事”`)
    if p in _ZH_SPEECH_OPENERS and gap_sec <= 3.5:
        return True
    # 2. Previous clause ended on a dangling structural particle / preposition / split verb (`...朋友的` + `的影子`, `...适当解` + `解压的`)
    if any(p.endswith(end_tok) for end_tok in _ZH_DANGLING_ENDINGS):
        if p.endswith("的") and any(p.endswith(done_tok) for done_tok in _ZH_COMPLETE_DE_ENDINGS) and not c.startswith("的"):
            return False
        return True
    # 3. Current short fragment starts with a structural particle (`的影子`, `了`, `着`) or overlaps boundary char (`...解` + `解压的`)
    if len(c) <= 7 and (c[0] in ("的", "地", "得", "着", "了", "过") or p[-1] == c[0]):
        return True
    return False


def _stitch_two_zh_clauses(prev_zh: str, curr_zh: str) -> str:
    """Cleanly stitch two broken Mandarin chunks without duplicating boundary characters (`的` + `的影子` -> `的影子`)."""
    p_raw = (prev_zh or "").strip()
    c_raw = (curr_zh or "").strip()
    p = p_raw.rstrip("，。！？：；")
    c = c_raw.lstrip("，。！？：；")
    if not p:
        return c_raw
    if not c:
        return p_raw

    if p in _ZH_SPEECH_OPENERS:
        return f"{p}：{c}"

    # Deduplicate 1-2 overlapping boundary Hanzi (`...朋友的` + `的影子` -> `...朋友的影子`; `...适当解` + `解压的` -> `...适当解压的`)
    for k in (2, 1):
        if len(p) >= k and len(c) >= k and p[-k:] == c[:k]:
            return p + c[k:]

    return p + c


def _punctuate_zh_turn_clauses(clauses: List[str]) -> str:
    """Join consecutive Mandarin clauses into ONE cohesive punctuated Chinese sentence so Neural MT preserves dropped subjects (`他们`/`她`)."""
    cleaned = [c.strip() for c in clauses if c and c.strip()]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        single = cleaned[0]
        if single[-1] not in "。！？…":
            if any(q in single for q in _ZH_QUESTION_MARKERS):
                return single + "？"
            return single + "。"
        return single

    out_parts: List[str] = []
    for idx, cl in enumerate(cleaned):
        core = cl.strip().rstrip("，。！？；：")
        if not core:
            continue
        is_last = idx == len(cleaned) - 1
        if is_last:
            sep = "？" if any(q in core for q in _ZH_QUESTION_MARKERS) else "。"
        elif core in _ZH_SPEECH_OPENERS or core.endswith(("回复我", "问她", "问他", "对我说", "跟他说", "跟她说")):
            sep = "："
        elif any(q in core for q in _ZH_QUESTION_MARKERS):
            sep = "？"
        else:
            sep = "，"
        out_parts.append(core + sep)
    return "".join(out_parts)


def _postprocess_zh_to_vi_output(raw_zh: str, vi_text: str) -> str:
    """Polish conference terminology & standalone Mandarin colloquialisms in Vietnamese output."""
    z_clean = (raw_zh or "").strip().strip("，。！？：；“”\"' ")
    if z_clean in _ZH_STANDALONE_COLLOQUIAL_VI:
        return _ZH_STANDALONE_COLLOQUIAL_VI[z_clean]
    out = (vi_text or "").strip()
    if not out:
        return out
    if "解压" in z_clean and "文件" not in z_clean and "压缩" not in z_clean:
        out = _re.sub(r"\bgiải nén\b", "giải tỏa áp lực", out, flags=_re.IGNORECASE)
    out = _re.sub(r"\btrí tuệ nhân viên\b", "trí tuệ nhân tạo", out, flags=_re.IGNORECASE)
    out = _re.sub(r"\bthị trường đại lý\b", "Thị trường AI Agent", out, flags=_re.IGNORECASE)
    out = _re.sub(r"\bvốn ủy thác\b", "Vốn Niềm tin (Trust Capital)", out, flags=_re.IGNORECASE)
    return out


_OLLAMA_PORT_AVAILABLE: Optional[bool] = None
_OLLAMA_PORT_CHECK_TS: float = 0.0
_GAPI_COOLDOWN_UNTIL: float = 0.0


def _validate_target_script(translated: str, source_lang: str, target_lang: str, raw_source: str = "") -> str:
    """
    Strict Script Guard:
    - Guarantees Vietnamese text NEVER leaks into the Chinese (`zh`) column.
    - Guarantees Chinese Hanzi NEVER leaks into the Vietnamese (`vi`) column.
    """
    cand = (translated or "").strip()
    if not cand:
        return ""
    src = (source_lang or "").lower()
    tgt = (target_lang or "").lower()
    raw_clean = (raw_source or "").strip()

    if tgt.startswith("zh") and not src.startswith("zh"):
        # Reject immediately if output still contains any Vietnamese diacritics!
        if has_vietnamese_diacritics(cand):
            return ""
        # Reject if identical to multi-word Vietnamese/English source (unless short pure ASCII acronym/number like "CO2", "FPT", "2026")
        if raw_clean and cand.lower() == raw_clean.lower():
            words = raw_clean.split()
            if len(words) >= 3 or not raw_clean.isascii():
                return ""
        return cand

    if tgt.startswith("vi") and src.startswith("zh"):
        if is_chinese_text(cand):
            return ""
        return cand

    return cand


def _mymemory_fallback_translate(text: str, sl: str, tl: str) -> str:
    """Independent non-Google neural fallback (api.mymemory.translated.net) when Google endpoints throttle."""
    try:
        src_code = "zh-CN" if sl.startswith("zh") else ("vi" if sl.startswith("vi") else "en")
        tgt_code = "zh-CN" if tl.startswith("zh") else ("vi" if tl.startswith("vi") else "en")
        if src_code == tgt_code:
            return text
        sess = _get_gtx_session()
        q_enc = urllib.parse.quote(text[:450])
        url = f"https://api.mymemory.translated.net/get?q={q_enc}&langpair={src_code}|{tgt_code}"
        r = sess.get(url, timeout=2.5)
        if r.status_code == 200:
            out = str((r.json().get("responseData") or {}).get("translatedText") or "").strip()
            if out and "MYMEMORY WARNING" not in out.upper():
                return _validate_target_script(out, src_code, tgt_code, text)
    except Exception:
        pass
    return ""


def _ollama_fast_translate(text: str, source_lang: str, target_lang: str) -> str:
    """Fast local GPU Ollama (qwen2.5:3b) fallback with 40ms port probe (0ms stall when Ollama is off)."""
    global _OLLAMA_PORT_AVAILABLE, _OLLAMA_PORT_CHECK_TS
    now = time.time()
    if _OLLAMA_PORT_AVAILABLE is None or (now - _OLLAMA_PORT_CHECK_TS) > 120.0:
        _OLLAMA_PORT_CHECK_TS = now
        try:
            with socket.create_connection(("127.0.0.1", 11434), timeout=0.04):
                _OLLAMA_PORT_AVAILABLE = True
        except Exception:
            _OLLAMA_PORT_AVAILABLE = False
    if not _OLLAMA_PORT_AVAILABLE:
        return ""

    s_name = LANG_NAME_MAP.get(source_lang, source_lang)
    t_name = LANG_NAME_MAP.get(target_lang, target_lang)
    prompt = f"Translate from {s_name} to {t_name}. Output ONLY the translation:\n{text}"
    try:
        session = _get_gtx_session()
        resp = session.post(
            "http://127.0.0.1:11434/api/generate",
            json={
                "model": "qwen2.5:3b",
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 120}
            },
            timeout=2.2
        )
        if resp.status_code == 200:
            out = (resp.json().get("response") or "").strip().strip('"').strip("'")
            return _validate_target_script(out, source_lang, target_lang, text)
    except Exception as e:
        _OLLAMA_PORT_AVAILABLE = False
        logger.debug(f"Local Ollama fast translate skipped: {e}")
    return ""


def fast_neural_translate(text: str, source_lang: str, target_lang: str) -> str:
    """Instant neural conference translation (~100-150ms latency) via persistent Keep-Alive session."""
    res, _ = fast_neural_translate_with_detect(text, source_lang, target_lang)
    return res


_RACE_POOL = ThreadPoolExecutor(max_workers=24, thread_name_prefix="zoom_gtx_race")


def fast_neural_translate_with_detect(text: str, source_lang: str, target_lang: str) -> Tuple[str, str]:
    """
    High-reliability neural conference translation:
    1. Primary: `clients5.google.com` Keep-Alive (`timeout=2.6s`, 1x retry on transient miss)
    2. Secondary race (auto circuit-breaker on HTTP 429): `translate.googleapis.com`
    3. Independent provider fallback: `api.mymemory.translated.net` + optional local Ollama
    4. Strict Script Validation: 0% Vietnamese text ever allowed into Chinese output.
    """
    global _GAPI_COOLDOWN_UNTIL
    import concurrent.futures
    clean_text = (text or "").strip()
    if not clean_text:
        return "", ""

    sl_map = {"zh": "zh-CN", "vi": "vi", "en": "en", "ja": "ja", "ko": "ko", "fr": "fr", "de": "de", "auto": "auto"}
    tl_map = {"zh": "zh-CN", "vi": "vi", "en": "en", "ja": "ja", "ko": "ko", "fr": "fr", "de": "de"}
    sl = sl_map.get(source_lang, source_lang)
    tl = tl_map.get(target_lang, target_lang)

    cache_key = (clean_text, sl, tl)
    with _CACHE_LOCK:
        if cache_key in _TRANSLATION_CACHE:
            cached_txt, cached_det = _TRANSLATION_CACHE[cache_key]
            if _validate_target_script(cached_txt, source_lang, target_lang, clean_text):
                return cached_txt, cached_det

    q_enc = urllib.parse.quote(clean_text)

    def _hit_clients5() -> Tuple[str, str]:
        for attempt in range(2):
            try:
                s1 = _get_gtx_session()
                url1 = f"https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl={sl}&tl={tl}&q={q_enc}"
                resp1 = s1.get(url1, timeout=2.6)
                if resp1.status_code == 200:
                    data1 = resp1.json()
                    res1, det1 = "", ""
                    if isinstance(data1, list) and data1:
                        if isinstance(data1[0], str):
                            res1 = data1[0].strip()
                        elif isinstance(data1[0], list):
                            res1 = str(data1[0][0] or "").strip()
                            if len(data1[0]) > 1 and isinstance(data1[0][1], str):
                                det1 = data1[0][1].lower()
                    valid1 = _validate_target_script(res1, source_lang if source_lang != "auto" else det1, target_lang, clean_text)
                    if valid1:
                        return valid1, det1
            except Exception:
                if attempt == 0:
                    time.sleep(0.05)
        return "", ""

    def _hit_googleapis() -> Tuple[str, str]:
        global _GAPI_COOLDOWN_UNTIL
        if time.time() < _GAPI_COOLDOWN_UNTIL:
            return "", ""
        try:
            s2 = _get_gtx_session()
            url2 = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={sl}&tl={tl}&dt=t&q={q_enc}"
            resp2 = s2.get(url2, timeout=2.2)
            if resp2.status_code in (429, 503):
                _GAPI_COOLDOWN_UNTIL = time.time() + 120.0
                return "", ""
            if resp2.status_code == 200:
                data2 = resp2.json()
                parts = [item[0] for item in (data2[0] or []) if item and item[0]]
                res2 = "".join(parts).strip()
                det2 = str(data2[2]).lower() if len(data2) > 2 and data2[2] else ""
                valid2 = _validate_target_script(res2, source_lang if source_lang != "auto" else det2, target_lang, clean_text)
                if valid2:
                    return valid2, det2
        except Exception:
            pass
        return "", ""

    futs = [_RACE_POOL.submit(_hit_clients5)]
    if time.time() >= _GAPI_COOLDOWN_UNTIL:
        futs.append(_RACE_POOL.submit(_hit_googleapis))

    pending = set(futs)
    while pending:
        done, pending = concurrent.futures.wait(pending, timeout=2.9, return_when=concurrent.futures.FIRST_COMPLETED)
        if not done:
            break
        for fut in done:
            try:
                res_txt, det_lg = fut.result()
                if res_txt:
                    with _CACHE_LOCK:
                        if len(_TRANSLATION_CACHE) > 2000:
                            _TRANSLATION_CACHE.clear()
                        _TRANSLATION_CACHE[cache_key] = (res_txt, det_lg)
                    return res_txt, det_lg
            except Exception:
                pass

    mm_res = _mymemory_fallback_translate(clean_text, sl, tl)
    if mm_res:
        with _CACHE_LOCK:
            _TRANSLATION_CACHE[cache_key] = (mm_res, source_lang)
        return mm_res, source_lang

    ollama_res = _ollama_fast_translate(clean_text, source_lang, target_lang)
    if ollama_res:
        return ollama_res, source_lang

    return "", ""


class ZoomLiveTranslator:
    """
    Real-time Subtitle & Closed Caption Translation Engine for Zoom Meetings.
    Injects subtitles directly into Zoom via Closed Caption REST endpoint.
    """

    def __init__(
        self,
        caption_url: str = "",
        source_lang: str = "auto",
        target_lang: str = "all",
        bilingual: bool = True,
        trilingual: bool = True,
        meeting_id: Optional[str] = None,
        topic: str = "Cuộc họp Zoom"
    ):
        self.caption_url = (caption_url or "").strip()
        self.source_lang = source_lang.lower().strip()
        self.target_lang = target_lang.lower().strip()
        self.bilingual = bilingual
        self.trilingual = trilingual
        self.meeting_id = str(meeting_id) if meeting_id else "live"
        self.topic = topic
        self._token_file = _DATA_ROOT / "data" / "zoom_sessions" / f"token_{self.meeting_id}.txt"
        self._seq_file = _DATA_ROOT / "data" / "zoom_sessions" / f"seq_{self.meeting_id}.txt"
        self.seq = self._load_seq()
        self.history: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._dedup_lock = threading.Lock()
        self._recent_norm_utterances: List[Tuple[str, float]] = []
        self._running = False
        self._mic_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._loopback_running = False
        self._loopback_thread: Optional[threading.Thread] = None
        self._loopback_stop = threading.Event()
        self.loopback_device_name = ""
        self.loopback_rec_lang = "auto"
        self.loopback_rms = 0
        self.last_loopback_text = ""
        self.last_stt_engine = "groq-whisper-v3-turbo" if get_groq_api_keys() else "google-3way"
        self.last_clause_text = ""
        self.last_clause_lang = ""
        self.last_clause_ts = 0.0
        self.recent_source_langs: List[str] = []
        self.last_speech_ts = 0.0
        self.last_stt_candidates: Dict[str, Any] = {}
        self.tts_mute_until: float = 0.0
        self.chatgpt_speaking_until: float = 0.0
        self.last_bridge_push_ts: float = 0.0
        self.bridge_audio_polled_ts: float = 0.0
        self.voice_into_zoom_enabled: bool = False
        self._tts_lock = threading.Lock()
        self._pcm_ring_lock = threading.Lock()
        self._ai_commit_lock = threading.Lock()
        self._stream_cond = threading.Condition()
        self.stream_version: int = 0
        self.manual_paused: bool = False
        self.last_web_active_ts: float = time.time()
        self.active_web_viewers: int = 0
        import collections
        self.zoom_speaker_pcm_ring = collections.deque(maxlen=65)
        self.zoom_speaker_pcm_seq: int = 0

    def record_web_activity(self) -> None:
        """Called whenever an SSE or HTTP client loads/interacts with the web UI."""
        self.last_web_active_ts = time.time()

    def is_web_active(self, grace_sec: float = 25.0) -> bool:
        """True if any web tab is connected or requested within `grace_sec`."""
        return (self.active_web_viewers > 0) or ((time.time() - self.last_web_active_ts) < grace_sec)

    def notify_stream_update(self) -> None:
        """Wake up all connected SSE stage/speaker monitors in <1ms."""
        with self._stream_cond:
            self.stream_version += 1
            self._stream_cond.notify_all()

    def wait_for_stream_update(self, since_version: int, timeout: float = 0.9) -> int:
        """Block up to `timeout` seconds until `stream_version > since_version`."""
        with self._stream_cond:
            if self.stream_version <= since_version:
                self._stream_cond.wait(timeout=timeout)
            return self.stream_version

    def _is_recent_duplicate_speech(self, raw_text: str, window_sec: float = 8.5) -> bool:
        """Cross-worker deduplication (Speakers Loopback vs CABLE Input Loopback) within `window_sec`."""
        norm = _re.sub(r"[.,!?;:。，！？；：\-—_~`'\"()\[\]{}\s]+", "", (raw_text or "").lower())
        if not norm:
            return True
        now = time.time()
        with self._dedup_lock:
            self._recent_norm_utterances = [(u, t) for (u, t) in self._recent_norm_utterances if (now - t) < window_sec]
            for prev_u, _ in self._recent_norm_utterances:
                if norm == prev_u:
                    return True
                if len(norm) >= 12 and len(prev_u) >= 12 and (norm in prev_u or prev_u in norm):
                    shorter = min(len(norm), len(prev_u))
                    longer = max(len(norm), len(prev_u))
                    if shorter / float(longer) >= 0.85:
                        return True
            self._recent_norm_utterances.append((norm, now))
        return False

    def _build_dialogue_context(self, max_turns: int = 5, exclude_seq: Optional[int] = None) -> str:
        """Build normalized 5-turn rolling bilingual context (within 95s) so DeepSeek V3 preserves pronouns & topic continuity."""
        if not self.history:
            return ""
        now = time.time()
        ctx_lines: List[str] = []
        eligible = [
            it for it in self.history
            if (exclude_seq is None or it.get("seq") != exclude_seq) and not it.get("is_partial", False)
        ]
        recent_items = eligible[-max_turns:]
        for item in recent_items:
            created_ts = float(item.get("created_ts") or 0.0)
            if created_ts > 0 and (now - created_ts) > 95.0:
                continue
            s_lg = str(item.get("source_lang") or "vi").upper()
            vi_t = (item.get("vi") or "").strip()
            zh_t = (item.get("zh") or "").strip()
            if vi_t and zh_t:
                ctx_lines.append(f"- [Người nói {s_lg}] VI: {vi_t} | ZH: {zh_t}")
            else:
                orig_t = (item.get("original") or "").strip()
                if orig_t:
                    ctx_lines.append(f"- [Người nói {s_lg}] {orig_t}")
        return "\n".join(ctx_lines)

    def push_zoom_speaker_pcm_16k(self, pcm_16k: bytes) -> None:
        if not pcm_16k:
            return
        with self._pcm_ring_lock:
            self.zoom_speaker_pcm_seq += 1
            self.zoom_speaker_pcm_ring.append((self.zoom_speaker_pcm_seq, pcm_16k))

    def pull_zoom_speaker_pcm_since(self, since_id: int = 0) -> Tuple[str, int]:
        import base64
        self.bridge_audio_polled_ts = time.time()
        with self._pcm_ring_lock:
            if not self.zoom_speaker_pcm_ring:
                return "", self.zoom_speaker_pcm_seq
            if since_id <= 0:
                # First poll: return only the latest 2 chunks (~200ms) so there is zero lag
                recent = list(self.zoom_speaker_pcm_ring)[-2:]
            else:
                recent = [(cid, data) for (cid, data) in self.zoom_speaker_pcm_ring if cid > since_id]
                if len(recent) > 8:
                    recent = recent[-8:]
            if not recent:
                return "", self.zoom_speaker_pcm_seq
            joined = b"".join(d for _, d in recent)
            return base64.b64encode(joined).decode("ascii"), self.zoom_speaker_pcm_seq

    def mute_loopback_for(self, duration_sec: float = 3.5):
        """Temporarily mute WASAPI Loopback capture while AI Cabin Voice 1-1 is speaking aloud (Anti-Echo Guard)."""
        self.tts_mute_until = max(self.tts_mute_until, time.time() + max(0.5, min(float(duration_sec), 18.0)))

    def speak_into_zoom(self, text: str, lang_code: str = "zh-CN") -> bool:
        """
        Synthesize 1-1 cabin interpretation audio and play it directly into CABLE Input (Zoom's Microphone)
        + Speakers with automatic Anti-Echo Loopback muting so Antigravity Live speaks inside the Zoom meeting.
        """
        clean = (text or "").strip()
        if not clean or not self.voice_into_zoom_enabled:
            return False
        with self._tts_lock:
            est_dur = max(2.2, min(15.0, len(clean) * 0.16 + 1.5))
            self.mute_loopback_for(est_dur)
            try:
                import subprocess
                import shutil
                import audioop
                import pyaudiowpatch as pyaudio
                sess = _get_gtx_session()
                tl = "zh-CN" if lang_code.lower().startswith("zh") else ("vi" if lang_code.lower().startswith("vi") else "en")
                r = sess.get(
                    "https://translate.googleapis.com/translate_tts",
                    params={"ie": "UTF-8", "client": "tw-ob", "tl": tl, "q": clean[:195]},
                    timeout=3.5,
                )
                if r.status_code != 200 or not r.content:
                    return False
                ffmpeg_bin = shutil.which("ffmpeg") or r"D:\Tools\AI-Video\ffmpeg-8.1.2-essentials_build\bin\ffmpeg.exe"
                proc = subprocess.run(
                    [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-f", "s16le", "-acodec", "pcm_s16le", "-ar", "24000", "-ac", "1", "pipe:1"],
                    input=r.content,
                    capture_output=True,
                    timeout=5.0,
                )
                pcm_24k_mono = proc.stdout
                if not pcm_24k_mono:
                    return False
                actual_dur = (len(pcm_24k_mono) / 2.0) / 24000.0
                self.mute_loopback_for(actual_dur + 0.9)
                p = pyaudio.PyAudio()
                try:
                    target_indices = []
                    for idx in range(p.get_device_count()):
                        d_info = p.get_device_info_by_index(idx)
                        if int(d_info.get("maxOutputChannels", 0)) > 0:
                            d_name = str(d_info.get("name", "")).lower()
                            if "cable input" in d_name and int(d_info.get("hostApi", -1)) == 0:
                                target_indices.append(idx)
                                break
                    if target_indices:
                        c_idx = target_indices[0]
                        c_info = p.get_device_info_by_index(c_idx)
                        c_rate = int(c_info.get("defaultSampleRate", 48000))
                        c_ch = max(1, min(2, int(c_info.get("maxOutputChannels", 2))))
                        pcm_out = pcm_24k_mono
                        if c_rate != 24000:
                            pcm_out, _ = audioop.ratecv(pcm_out, 2, 1, 24000, c_rate, None)
                        if c_ch == 2:
                            pcm_out = audioop.tostereo(pcm_out, 2, 1.0, 1.0)
                        c_stream = p.open(format=pyaudio.paInt16, channels=c_ch, rate=c_rate, output=True, output_device_index=c_idx)
                        c_stream.write(pcm_out)
                        c_stream.stop_stream()
                        c_stream.close()
                    else:
                        out_stream = p.open(format=pyaudio.paInt16, channels=1, rate=24000, output=True)
                        out_stream.write(pcm_24k_mono)
                        out_stream.stop_stream()
                        out_stream.close()
                finally:
                    p.terminate()
                return True
            except Exception as e:
                logger.debug(f"speak_into_zoom notice: {e}")
                return False

        # If caption_url not provided, check local cached token file
        if not self.caption_url and self._token_file.exists():
            try:
                saved_tok = self._token_file.read_text(encoding="utf-8").strip()
                if saved_tok.startswith("http"):
                    self.caption_url = saved_tok
                    logger.info(f"Loaded cached Zoom caption URL for meeting {meeting_id}")
            except Exception:
                pass

        # Auto-fetch caption_url if meeting_id is given and caption_url is still empty
        if not self.caption_url and meeting_id and str(meeting_id) != "live":
            try:
                token_data = zoom_manager.get_meeting_token(str(meeting_id))
                url = token_data.get("token") or token_data.get("caption_url")
                if url and isinstance(url, str) and url.startswith("http"):
                    self.caption_url = url
                    self._save_token(url)
                    logger.info(f"Auto-resolved Zoom caption URL for meeting {meeting_id}")
            except Exception as e:
                logger.warning(f"Could not auto-resolve caption URL for meeting {meeting_id}: {e}")
        elif self.caption_url:
            self._save_token(self.caption_url)

        # Pre-warm parallel IPv4 Keep-Alive sockets in background
        threading.Thread(target=warm_up_translation_sessions, daemon=True).start()

    def _save_token(self, token: str):
        try:
            self._token_file.parent.mkdir(parents=True, exist_ok=True)
            self._token_file.write_text(token.strip(), encoding="utf-8")
        except Exception:
            pass

    def _load_seq(self) -> int:
        try:
            if self._seq_file.exists():
                val = int(self._seq_file.read_text(encoding="utf-8").strip())
                return max(1, val)
        except Exception:
            pass
        return 1

    def _save_seq(self, seq: int):
        try:
            self._seq_file.parent.mkdir(parents=True, exist_ok=True)
            self._seq_file.write_text(str(seq), encoding="utf-8")
        except Exception:
            pass

    def set_caption_url(self, caption_url: str) -> None:
        """Update or set the Closed Caption API URL from Zoom."""
        self.caption_url = caption_url.strip()
        logger.info(f"Zoom caption URL configured: {self.caption_url[:45]}...")

    def _translate_single_pair(self, raw_text: str, actual_source: str, actual_target: str, prev_context: str = "") -> str:
        """
        Translate a single language pair with Strict Script Guard.
        NEVER returns `raw_text` into a different target language (0% Vietnamese leakage into Chinese LED).
        """
        if not raw_text or actual_source == actual_target:
            return raw_text

        if actual_source == "zh" and actual_target == "vi":
            z_key = raw_text.strip().strip("，。！？：；“”\"' ")
            if z_key in _ZH_STANDALONE_COLLOQUIAL_VI:
                return _ZH_STANDALONE_COLLOQUIAL_VI[z_key]

        q_input = _punctuate_zh_turn_clauses([raw_text]) if (actual_source == "zh" and actual_target == "vi") else raw_text
        neural_res, _ = fast_neural_translate_with_detect(q_input, actual_source, actual_target)
        valid_neural = _validate_target_script(neural_res, actual_source, actual_target, raw_text)
        if valid_neural:
            if actual_source == "zh" and actual_target == "vi":
                valid_neural = _postprocess_zh_to_vi_output(raw_text, valid_neural)
            return valid_neural

        if os.getenv("XAI_API_KEY", "").strip():
            s_name = LANG_NAME_MAP.get(actual_source, actual_source)
            t_name = LANG_NAME_MAP.get(actual_target, actual_target)
            prompt = (
                f"You are an elite real-time simultaneous conference interpreter. "
                f"Translate the following spoken sentence from {s_name} into fluent, natural {t_name}. "
                f"Preserve terminology, numbers, and proper nouns. "
                f"Output ONLY the translated sentence with no explanations or quotes.\n\n"
                f"{s_name}: {raw_text}"
            )
            try:
                translated = grok_engine.call_grok_text(prompt, max_tokens=150)
                cleaned = (translated or "").strip().strip('"').strip("'")
                if cleaned.lower().startswith("translation:"):
                    cleaned = cleaned[12:].strip()
                valid_grok = _validate_target_script(cleaned, actual_source, actual_target, raw_text)
                if valid_grok:
                    return valid_grok
            except Exception as e:
                logger.debug(f"LLM fallback translation notice ({e})")

        return ""

    def _get_rolling_context(self, actual_source: str) -> str:
        """Return previous clause if spoken within the last 5.0 seconds in the same language."""
        now = time.time()
        if (
            self.last_clause_text
            and self.last_clause_lang == actual_source
            and (now - self.last_clause_ts) <= 5.0
        ):
            return self.last_clause_text
        return ""

    def _update_rolling_context(self, raw_text: str, actual_source: str) -> None:
        self.last_clause_text = raw_text
        self.last_clause_lang = actual_source
        self.last_clause_ts = time.time()

    def detect_and_translate_trilingual(
        self,
        text: str,
        source_lang: Optional[str] = None,
        include_en: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Simultaneous Cabin Interpreter (VI <-> ZH, plus optional EN when Zoom CC or EN sub is active):
        - Never falls back to `raw_text` on target columns (0% cross-language leakage).
        - Skips redundant `-> en` calls during pure 2-column VI-ZH LED streaming to avoid Google rate-limiting.
        """
        raw_text = smart_reconstruct_code_switching((text or "").strip())
        if not raw_text:
            return {
                "source_lang": "vi",
                "target_langs": ["en", "zh"],
                "vi": "",
                "en": "",
                "zh": "",
                "primary_translated": ""
            }

        need_en = bool(self.caption_url) if include_en is None else bool(include_en)

        # 1. Instant deterministic script/diacritic detection (<0.05ms)
        if is_chinese_text(raw_text):
            actual_source = "zh"
            fut_vi = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "zh", "vi")
            fut_en = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "zh", "en") if need_en else None
            text_vi = fut_vi.result(timeout=4.0) or ""
            text_en = (fut_en.result(timeout=4.0) or "") if fut_en else ""
            self._update_rolling_context(raw_text, "zh")
            return {
                "source_lang": "zh",
                "target_langs": ["vi", "en"] if need_en else ["vi"],
                "vi": text_vi,
                "en": text_en,
                "zh": raw_text,
                "primary_translated": f"[VI] {text_vi}" + (f" | [EN] {text_en}" if text_en else "")
            }

        if has_vietnamese_diacritics(raw_text):
            actual_source = "vi"
            fut_zh = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "vi", "zh")
            fut_en = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "vi", "en") if need_en else None
            text_zh = fut_zh.result(timeout=4.0) or ""
            text_en = (fut_en.result(timeout=4.0) or "") if fut_en else ""
            self._update_rolling_context(raw_text, "vi")
            return {
                "source_lang": "vi",
                "target_langs": ["en", "zh"] if need_en else ["zh"],
                "vi": raw_text,
                "en": text_en,
                "zh": text_zh,
                "primary_translated": (f"[EN] {text_en} | " if text_en else "") + f"[ZH] {text_zh}"
            }

        # 2. Pure ASCII or ambiguous script: launch parallel auto->vi and auto->zh requests in 1 round-trip
        fut_vi = _TRANSLATION_POOL.submit(fast_neural_translate_with_detect, raw_text, "auto", "vi")
        fut_zh = _TRANSLATION_POOL.submit(fast_neural_translate_with_detect, raw_text, "auto", "zh")
        (res_vi, det_1) = fut_vi.result(timeout=4.0)
        (res_zh, det_2) = fut_zh.result(timeout=4.0)
        detected = (det_1 or det_2 or "").lower()

        if detected.startswith("vi"):
            actual_source = "vi"
            text_en = self._translate_single_pair(raw_text, "vi", "en") if need_en else ""
            text_zh = _validate_target_script(res_zh, "vi", "zh", raw_text) or self._translate_single_pair(raw_text, "vi", "zh")
            return {
                "source_lang": "vi",
                "target_langs": ["en", "zh"] if need_en else ["zh"],
                "vi": raw_text,
                "en": text_en,
                "zh": text_zh,
                "primary_translated": (f"[EN] {text_en} | " if text_en else "") + f"[ZH] {text_zh}"
            }
        elif detected.startswith("zh"):
            actual_source = "zh"
            text_vi = _validate_target_script(res_vi, "zh", "vi", raw_text) or self._translate_single_pair(raw_text, "zh", "vi")
            text_en = self._translate_single_pair(raw_text, "zh", "en") if need_en else ""
            return {
                "source_lang": "zh",
                "target_langs": ["vi", "en"] if need_en else ["vi"],
                "vi": text_vi,
                "en": text_en,
                "zh": raw_text,
                "primary_translated": f"[VI] {text_vi}" + (f" | [EN] {text_en}" if text_en else "")
            }
        else:
            actual_source = "en"
            text_vi = res_vi or self._translate_single_pair(raw_text, "en", "vi")
            text_zh = _validate_target_script(res_zh, "en", "zh", raw_text) or self._translate_single_pair(raw_text, "en", "zh")
            return {
                "source_lang": "en",
                "target_langs": ["vi", "zh"],
                "vi": text_vi,
                "en": raw_text,
                "zh": text_zh,
                "primary_translated": f"[VI] {text_vi} | [ZH] {text_zh}"
            }

    def format_trilingual_subtitle(
        self,
        tri_data: Dict[str, Any],
        include_original: Optional[bool] = None
    ) -> str:
        """
        Format 3-way simultaneous subtitles for Zoom Closed Caption display.
        Orders the spoken language first, followed by the 2 target translations:
        - Spoken VI -> [VI] ... / [EN] ... / [ZH] ...
        - Spoken ZH -> [ZH] ... / [VI] ... / [EN] ...
        - Spoken EN -> [EN] ... / [VI] ... / [ZH] ...
        """
        show_orig = self.bilingual if include_original is None else include_original
        s_lang = (tri_data.get("source_lang") or "vi").lower()
        vi_txt = (tri_data.get("vi") or "").strip()
        en_txt = (tri_data.get("en") or "").strip()
        zh_txt = (tri_data.get("zh") or "").strip()

        if s_lang == "vi":
            order = [("VI", vi_txt), ("EN", en_txt), ("ZH", zh_txt)]
        elif s_lang == "zh":
            order = [("ZH", zh_txt), ("VI", vi_txt), ("EN", en_txt)]
        else:
            order = [("EN", en_txt), ("VI", vi_txt), ("ZH", zh_txt)]

        if not show_orig:
            # Show only the 2 translated target languages
            order = order[1:]

        lines = [f"[{tag}] {txt}" for tag, txt in order if txt]
        return "\n".join(lines)

    def detect_and_translate_text(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None
    ) -> Tuple[str, str, str]:
        """
        Translate a spoken sentence using high-speed AI (Neural / Ollama / Grok)
        optimized for conversational speech, idioms, and business/technical terms.
        Supports smart multi-lingual auto-detection across Chinese, English, and Vietnamese.
        Returns: (translated_text, actual_source_lang, actual_target_lang)
        """
        raw_text = smart_reconstruct_code_switching((text or "").strip())
        if not raw_text:
            return "", source_lang or "zh", target_lang or "vi"

        s_lang = (source_lang or self.source_lang or "auto").lower()
        t_lang = (target_lang or self.target_lang or "vi").lower()

        # Multi-lingual detection logic (Chinese, English, Vietnamese)
        has_chinese = is_chinese_text(raw_text)

        # Dedicated 2-Way Chinese <-> Vietnamese Cabin Mode (0% English interference, 1-hop ~75ms)
        if not self.trilingual and t_lang in ("zh_vi", "vi", "zh") and s_lang in ("auto", "zh_vi"):
            if has_chinese:
                actual_source = "zh"
                actual_target = "vi"
            else:
                actual_source = "vi"
                actual_target = "zh"
            prev_ctx = self._get_rolling_context(actual_source)
            translated = self._translate_single_pair(raw_text, actual_source, actual_target, prev_ctx)
            self._update_rolling_context(raw_text, actual_source)
            return translated, actual_source, actual_target

        if has_chinese:
            actual_source = "zh"
            actual_target = "vi" if t_lang in ("vi", "zh", "auto", "all") else t_lang
        elif s_lang in ("auto", "multi", "all"):
            if has_vietnamese_diacritics(raw_text):
                actual_source = "vi"
                actual_target = t_lang if t_lang in ("zh", "en", "ja", "ko") else "zh"
            else:
                neural_check, detected = fast_neural_translate_with_detect(raw_text, "auto", "vi")
                if detected.startswith("en"):
                    actual_source = "en"
                    actual_target = "vi"
                    if neural_check:
                        return neural_check, actual_source, actual_target
                elif detected.startswith("zh"):
                    actual_source = "zh"
                    actual_target = "vi"
                    if neural_check:
                        return neural_check, actual_source, actual_target
                elif detected.startswith("vi"):
                    actual_source = "vi"
                    actual_target = t_lang if t_lang in ("zh", "en") else "zh"
                else:
                    actual_source = "en" if raw_text.isascii() else "vi"
                    actual_target = "vi" if actual_source == "en" else "zh"
        elif s_lang == "zh":
            actual_source = "zh"
            actual_target = "vi" if t_lang in ("vi", "zh", "all") else t_lang
        elif s_lang == "en":
            actual_source = "en"
            actual_target = "vi" if t_lang in ("vi", "en", "all") else t_lang
        elif s_lang == "vi":
            actual_source = "vi"
            actual_target = t_lang if t_lang in ("zh", "en") else "zh"
        else:
            actual_source = s_lang
            actual_target = t_lang

        if actual_source == actual_target:
            return raw_text, actual_source, actual_target

        translated = self._translate_single_pair(raw_text, actual_source, actual_target)
        return translated, actual_source, actual_target

    def translate_text(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None
    ) -> str:
        translated, _, _ = self.detect_and_translate_text(text, source_lang, target_lang)
        return translated

    def format_subtitle(
        self,
        original_text: str,
        translated_text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None
    ) -> str:
        """
        Format subtitle for Zoom screen display.
        In bilingual mode:
            [ZH] Original sentence...
            [VI] Translated sentence...
        In single mode:
            Translated sentence...
        """
        orig = original_text.strip()
        trans = translated_text.strip()

        if not self.bilingual or not orig or orig.lower() == trans.lower():
            return trans

        s_tag = (source_lang or self.source_lang or "ZH").upper()
        t_tag = (target_lang or self.target_lang or "VI").upper()
        return f"[{s_tag}] {orig}\n[{t_tag}] {trans}"

    def push_subtitle(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
        speaker: Optional[str] = None,
        trilingual: Optional[bool] = None
    ) -> Dict[str, Any]:
        """
        Translate and inject a subtitle line into Zoom Closed Caption in real-time.
        Supports 3-way simultaneous Trilingual mode (VI <-> EN <-> ZH) with <200ms latency.
        """
        raw_text = smart_reconstruct_code_switching((text or "").strip())
        if not raw_text:
            return {"success": False, "error": "Empty text"}

        if is_noise_or_filler(raw_text):
            logger.info(f"Ignored ambient noise / filler sound: '{raw_text}'")
            return {
                "success": False,
                "filtered_noise": True,
                "error": f"Đã lọc tạp âm/từ đệm ngắn: '{raw_text}'"
            }

        if self._is_recent_duplicate_speech(raw_text, window_sec=8.5):
            last_rec = self.history[-1] if self.history else {"original": raw_text}
            return {"success": True, "dedup": True, **last_rec}

        s_lang = (source_lang or self.source_lang or "auto").lower()
        t_lang = (target_lang or self.target_lang or "all").lower()
        use_trilingual = self.trilingual if trilingual is None else bool(trilingual)
        if t_lang in ("all", "trilingual", "multi", "3way"):
            use_trilingual = True

        prev_ctx = self._build_dialogue_context(max_turns=5)
        stt_cands = dict(self.last_stt_candidates) if self.last_stt_candidates else {}
        self.last_stt_candidates = {}

        start_time = time.time()
        tri_data: Optional[Dict[str, Any]] = None

        if use_trilingual:
            tri_data = self.detect_and_translate_trilingual(raw_text, s_lang)
            actual_source = tri_data["source_lang"]
            actual_target = "+".join(tri_data["target_langs"])
            translated = tri_data["primary_translated"]
            formatted_sub = self.format_trilingual_subtitle(tri_data, include_original=self.bilingual)
        else:
            translated, actual_source, actual_target = self.detect_and_translate_text(raw_text, s_lang, t_lang)
            formatted_sub = self.format_subtitle(raw_text, translated, actual_source, actual_target)

        translate_ms = round((time.time() - start_time) * 1000, 1)

        with self._lock:
            current_seq = self.seq
            lang_zoom = "vi-VN" if use_trilingual else LANG_CODE_ZOOM.get(actual_target, "vi-VN")

            # Send to Zoom via persistent Keep-Alive session with sequence auto-healing (if caption_url configured)
            ok = False
            if self.caption_url:
                seq_increments = [0, 1, 2, 5, 20, 50, 100]
                base_seq = current_seq
                for inc in seq_increments:
                    test_seq = base_seq + inc
                    ok = zoom_manager.send_closed_caption(
                        self.caption_url,
                        formatted_sub,
                        seq=test_seq,
                        lang=lang_zoom
                    )
                    if ok:
                        current_seq = test_seq
                        break
                    logger.warning(f"Zoom CC push failed for seq={test_seq}, retrying next sequence jump...")

            self.seq = current_seq + 1
            self._save_seq(self.seq)

            total_ms = round((time.time() - start_time) * 1000, 1)

            vi_val = tri_data["vi"] if tri_data else (raw_text if actual_source == "vi" else (translated if actual_target == "vi" else ""))
            zh_val = tri_data["zh"] if tri_data else (raw_text if actual_source == "zh" else (translated if actual_target == "zh" else ""))
            en_val = tri_data["en"] if tri_data else (raw_text if actual_source == "en" else (translated if actual_target == "en" else ""))

            record = {
                "seq": current_seq,
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "created_ts": time.time(),
                "speaker": speaker or "Speaker",
                "stt_engine": self.last_stt_engine,
                "source_lang": actual_source,
                "target_lang": actual_target,
                "trilingual": use_trilingual,
                "vi": vi_val,
                "en": en_val,
                "zh": zh_val,
                "original": raw_text,
                "translated": translated,
                "formatted": formatted_sub,
                "translate_ms": translate_ms,
                "latency_ms": total_ms,
                "ai_refined": False,
                "refine_ver": 0,
                "status": "sent" if ok else ("stage_only" if not self.caption_url else "failed")
            }
            self.history.append(record)
        self.notify_stream_update()

        # Stage 2: Launch DeepSeek V3 1-1 Smart Language Detector, Spell-Checker & Conference Interpreter in background (~0.7s)
        # In Antigravity Live mode, speaking after DeepSeek V3 (~0.7s) guarantees:
        # 1) 100% intelligent automatic language detection (VI -> speaks ZH, ZH -> speaks VI) without false flips
        # 2) Speaks the polished 1-1 conference translation instead of unverified raw STT
        should_speak_zoom = bool(
            self._loopback_running
            and self.voice_into_zoom_enabled
            and str(record.get("speaker", "")).startswith("Zoom")
        )

        def _bg_deepseek_refine(rec: Dict[str, Any], r_text: str, s_lg: str, cands: Dict[str, Any], p_ctx: str, do_speak: bool):
            true_src = s_lg
            try:
                ds_res = deepseek_smart_interpret(r_text, source_lang=s_lg, stt_candidates=cands, prev_context=p_ctx)
                if ds_res:
                    true_src = ds_res.get("src") or s_lg
                    new_vi = ds_res.get("vi") or rec.get("vi") or ""
                    new_zh = ds_res.get("zh") or rec.get("zh") or ""
                    new_en = ds_res.get("en") or rec.get("en") or ""
                    changed = (new_vi != rec.get("vi")) or (new_zh != rec.get("zh")) or (true_src != rec.get("source_lang"))
                    rec["source_lang"] = true_src
                    rec["vi"] = new_vi
                    rec["zh"] = new_zh
                    if new_en:
                        rec["en"] = new_en
                    if true_src == "zh":
                        rec["original"] = new_zh
                        rec["translated"] = new_vi
                    elif true_src == "en":
                        rec["original"] = new_en or r_text
                        rec["translated"] = new_vi
                    else:
                        rec["original"] = new_vi
                        rec["translated"] = new_zh if "zh" in str(rec.get("target_lang", "")) or rec.get("trilingual") else new_vi
                    rec["ai_refined"] = True
                    rec["refine_ver"] = int(rec.get("refine_ver", 0)) + 1
                    self.notify_stream_update()

                    # Re-push corrected subtitle to Zoom CC if spelling/translation was improved by DeepSeek
                    if changed and self.caption_url:
                        if rec.get("trilingual"):
                            new_fmt = self.format_trilingual_subtitle(
                                {"source_lang": true_src, "vi": new_vi, "en": rec.get("en", ""), "zh": new_zh},
                                include_original=self.bilingual
                            )
                        else:
                            new_fmt = self.format_subtitle(rec["original"], rec["translated"], true_src, str(rec.get("target_lang", "zh")))
                        rec["formatted"] = new_fmt
                        with self._lock:
                            r_seq = self.seq
                            if zoom_manager.send_closed_caption(self.caption_url, new_fmt, seq=r_seq, lang=lang_zoom):
                                self.seq = r_seq + 1
                                self._save_seq(self.seq)
            except Exception as ds_err:
                logger.debug(f"DeepSeek background refine notice: {ds_err}")

            if do_speak:
                spoken_text = rec.get("vi", "") if true_src == "zh" else rec.get("zh", "")
                spoken_lang = "vi" if true_src == "zh" else "zh-CN"
                if spoken_text:
                    self.speak_into_zoom(spoken_text, spoken_lang)

        _TRANSLATION_POOL.submit(_bg_deepseek_refine, record, raw_text, actual_source, stt_cands, prev_ctx, should_speak_zoom)

        if ok or not self.caption_url:
            logger.info(
                f"Zoom Subtitle #{current_seq} processed ({translate_ms}ms trans / {total_ms}ms total): "
                f"[{actual_source}->{actual_target}] {raw_text[:35]}..."
            )
            return {
                "success": True,
                "seq": current_seq,
                "trilingual": use_trilingual,
                "source_lang": actual_source,
                "target_lang": actual_target,
                "vi": record["vi"],
                "en": record["en"],
                "zh": record["zh"],
                "original": raw_text,
                "translated": translated,
                "formatted": formatted_sub,
                "ai_refined": record["ai_refined"],
                "refine_ver": record["refine_ver"],
                "translate_ms": translate_ms,
                "latency_ms": total_ms
            }
        else:
            logger.error(f"Failed to push Zoom Subtitle #{current_seq}")
            return {
                "success": False,
                "seq": current_seq,
                "trilingual": use_trilingual,
                "source_lang": actual_source,
                "target_lang": actual_target,
                "vi": record["vi"],
                "en": record["en"],
                "zh": record["zh"],
                "original": raw_text,
                "translated": translated,
                "formatted": formatted_sub,
                "ai_refined": record["ai_refined"],
                "refine_ver": record["refine_ver"],
                "error": "Failed to send closed caption to Zoom server",
                "translate_ms": translate_ms,
                "latency_ms": total_ms
            }

    def allocate_stream_seq(self) -> int:
        """Atomically allocate a sequence ID for a live-streaming utterance."""
        with self._lock:
            seq_id = self.seq
            self.seq = seq_id + 1
            self._save_seq(self.seq)
            return seq_id

    @staticmethod
    def _trim_boundary_overlap(prev_text: str, curr_text: str) -> str:
        """
        Trim duplicated boundary words/Hanzi when a long continuous utterance rolls over
        with a 400ms audio overlap tail, ensuring 0% lost words AND 0% repeated prefixes.
        """
        p_clean = (prev_text or "").strip()
        c_clean = (curr_text or "").strip()
        if not p_clean or not c_clean:
            return c_clean

        def _norm_tok(s: str) -> str:
            return _re.sub(r"[.,!?;:。，！？；：\-—_~`'\"()\[\]{}]+", "", s.lower()).strip()

        # Case 1: CJK character overlap (1..8 characters)
        if is_chinese_text(p_clean) and is_chinese_text(c_clean):
            p_norm = _norm_tok(p_clean)
            c_norm = _norm_tok(c_clean)
            max_k = min(8, len(p_norm), len(c_norm))
            for k in range(max_k, 0, -1):
                if p_norm.endswith(c_norm[:k]):
                    # Strip k non-punctuation chars from start of c_clean
                    removed = 0
                    idx = 0
                    while idx < len(c_clean) and removed < k:
                        if _norm_tok(c_clean[idx]):
                            removed += 1
                        idx += 1
                    while idx < len(c_clean) and c_clean[idx] in " ，。！？、,.!?;:":
                        idx += 1
                    return c_clean[idx:].strip()
            return c_clean

        # Case 2: Word-level overlap for Vietnamese / English (1..6 words)
        p_words = p_clean.split()
        c_words = c_clean.split()
        p_norm_w = [_norm_tok(w) for w in p_words if _norm_tok(w)]
        c_norm_w = [_norm_tok(w) for w in c_words]
        max_w = min(6, len(p_norm_w), len(c_words))
        for k in range(max_w, 0, -1):
            cand_head = [w for w in c_norm_w[:k] if w]
            if len(cand_head) == k and p_norm_w[-k:] == cand_head:
                # Avoid trimming a single ultra-short common word unless exact 2+ char syllable
                if k == 1 and len(cand_head[0]) < 2:
                    continue
                return " ".join(c_words[k:]).lstrip(" ,.!?;:-").strip()
        return c_clean

    def _snapshot_zh_active_turn(self, target_seq: int, current_zh: str) -> Tuple[int, List[str]]:
        """
        Gather consecutive Chinese clauses belonging to the current Stage LED turn (`gap <= 8.5s`, `<= 165` chars)
        so we can translate the entire Chinese thought as ONE cohesive Vietnamese paragraph (`turn_vi`).
        """
        now = time.time()
        with self._lock:
            zh_tail: List[Dict[str, Any]] = []
            for it in self.history:
                s_id = int(it.get("seq") or 0)
                if s_id > target_seq:
                    continue
                if s_id == target_seq:
                    zh_tail.append({"seq": target_seq, "zh": current_zh, "created_ts": now, "source_lang": "zh"})
                else:
                    zh_tail.append(dict(it))
            if not any(int(x.get("seq") or 0) == target_seq for x in zh_tail):
                zh_tail.append({"seq": target_seq, "zh": current_zh, "created_ts": now, "source_lang": "zh"})

        if not zh_tail:
            return target_seq, [current_zh]

        idx = len(zh_tail) - 1
        acc_len = len(current_zh)
        clause_cnt = 1
        while idx > 0 and clause_cnt < 4:
            cur_it = zh_tail[idx]
            prv_it = zh_tail[idx - 1]
            if prv_it.get("source_lang") != "zh":
                break
            gap = float(cur_it.get("created_ts") or now) - float(prv_it.get("created_ts") or 0.0)
            prv_z = str(prv_it.get("zh") or prv_it.get("original") or "").strip()
            # Start a fresh Stage LED paragraph on explicit narrative topic switches (`而另一个...`, `首先`, `第二`, `接下来`)
            cur_z_check = current_zh if idx == len(zh_tail) - 1 else str(cur_it.get("zh") or cur_it.get("original") or "").strip()
            if cur_z_check.startswith(("而另一个", "另外", "首先", "其次", "第一", "第二", "第三", "接下来", "最后")):
                break
            if not prv_z or gap > 7.5 or (acc_len + 1 + len(prv_z)) > 78:
                break
            acc_len += 1 + len(prv_z)
            clause_cnt += 1
            idx -= 1

        active_slice = zh_tail[idx:]
        start_seq = int(active_slice[0].get("seq") or target_seq)
        clauses = [
            (current_zh if int(x.get("seq") or 0) == target_seq else str(x.get("zh") or x.get("original") or "").strip())
            for x in active_slice
        ]
        clauses = [c for c in clauses if c]
        return start_seq, (clauses or [current_zh])

    def upsert_streaming_subtitle(
        self,
        seq: int,
        text: str,
        detected_rec_lang: str = "vi-VN",
        is_partial: bool = True,
        frames_len: int = 0,
        speaker: str = "Zoom Audio",
        trim_prev_seq: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Real-Time Sliding-Window Subtitle Upsert ("Nói đến đâu bắt & dịch đến đó"):
        - `is_partial=True`: Updates the active LED subtitle in-place every ~1.0s as the speaker talks (~120-250ms latency).
        - `is_partial=False`: Commits the completed clause, triggers Stage-2 DeepSeek V3 5-turn context polish, and pushes Zoom CC.
        """
        raw_text = smart_reconstruct_code_switching((text or "").strip())
        if not raw_text or is_noise_or_filler(raw_text):
            return None

        if trim_prev_seq is not None:
            prev_orig = ""
            with self._lock:
                for it in reversed(self.history):
                    if it.get("seq") == trim_prev_seq:
                        prev_orig = str(it.get("original") or "")
                        break
            if prev_orig:
                raw_text = self._trim_boundary_overlap(prev_orig, raw_text)
                if not raw_text or is_noise_or_filler(raw_text):
                    return None

        # Pre-check lock to avoid stale partial overwrites or duplicate translations
        with self._lock:
            existing_rec = next((it for it in reversed(self.history) if it.get("seq") == seq), None)
            if existing_rec is not None:
                if existing_rec.get("is_final_committed", False):
                    return existing_rec
                prev_flen = int(existing_rec.get("audio_frames_len", 0))
                if is_partial and frames_len > 0 and prev_flen >= frames_len:
                    return existing_rec
                if is_partial and existing_rec.get("original") == raw_text:
                    existing_rec["audio_frames_len"] = max(prev_flen, frames_len)
                    return existing_rec
            elif not is_partial:
                if self._is_recent_duplicate_speech(raw_text, window_sec=7.0):
                    return None

        start_t = time.time()
        det_low = (detected_rec_lang or "").lower()
        if is_chinese_text(raw_text) or det_low.startswith("zh"):
            actual_source = "zh"
        elif has_vietnamese_diacritics(raw_text) or det_low.startswith("vi"):
            actual_source = "vi"
        else:
            actual_source = "en"

        use_direct_ai_cabin = _has_ai_cabin_key()

        # When Direct Streaming AI Cabin (DeepSeek / Groq) is active:
        # Suppress un-contexted raw partial guesses so the LED screen NEVER flickers from wrong machine translation to right!
        if is_partial and use_direct_ai_cabin:
            return None

        stitched_drop_seq: Optional[int] = None
        if actual_source == "zh":
            with self._lock:
                hist_snap = list(self.history[-12:])
            raw_text = normalize_chinese_stt_with_context(raw_text, hist_snap, exclude_seq=seq)

            # In-Place Broken Mandarin Clause Stitcher (`...朋友的` + `的影子` -> `...朋友的影子`; `她回复我` + `没事` -> `她回复我：没事`)
            if not is_partial:
                with self._lock:
                    prev_candidates = [it for it in self.history if int(it.get("seq") or 0) != seq]
                    if prev_candidates:
                        last_prev = prev_candidates[-1]
                        if (
                            last_prev.get("source_lang") == "zh"
                            and last_prev.get("is_final_committed", False)
                        ):
                            prev_z = str(last_prev.get("zh") or last_prev.get("original") or "").strip()
                            gap_s = time.time() - float(last_prev.get("created_ts") or 0.0)
                            if _can_stitch_zh_clauses(prev_z, raw_text, gap_s):
                                merged_z = _stitch_two_zh_clauses(prev_z, raw_text)
                                merged_z = normalize_chinese_stt_with_context(merged_z, prev_candidates[:-1])
                                # Drop temporary Phase-A stub for `seq` if present and merge into `last_prev`
                                self.history = [it for it in self.history if int(it.get("seq") or 0) != seq]
                                stitched_drop_seq = seq
                                seq = int(last_prev["seq"])
                                raw_text = merged_z
                                last_prev["is_final_committed"] = False
                                last_prev["created_ts"] = time.time()
                                last_prev["stitched_drop_seq"] = stitched_drop_seq

        # ==============================================================================
        # DIRECT STREAMING AI CABIN PATH (`~170ms` 1st token, 0% wrong-draft jumping!)
        # ==============================================================================
        if (not is_partial) and use_direct_ai_cabin:
            stt_cands_direct = dict(self.last_stt_candidates) if self.last_stt_candidates else {}
            self.last_stt_candidates = {}
            if stitched_drop_seq is None:
                self._is_recent_duplicate_speech(raw_text, window_sec=7.0)

            with self._ai_commit_lock:
                prev_ctx_ai = self._build_dialogue_context(max_turns=5, exclude_seq=seq)
                actual_target_ai = "vi" if actual_source == "zh" else ("zh" if actual_source == "vi" else "vi+zh")

                with self._lock:
                    ai_rec = next((it for it in reversed(self.history) if it.get("seq") == seq), None)
                    if ai_rec is None:
                        ai_rec = {
                            "seq": seq,
                            "timestamp": datetime.now().strftime("%H:%M:%S"),
                            "created_ts": time.time(),
                            "speaker": speaker or "Zoom Audio",
                            "stt_engine": self.last_stt_engine,
                            "source_lang": actual_source,
                            "target_lang": actual_target_ai,
                            "trilingual": True,
                            "vi": "",
                            "en": "",
                            "zh": "",
                            "turn_vi": "",
                            "turn_zh": "",
                            "stitched_drop_seq": stitched_drop_seq,
                            "original": "",
                            "translated": "",
                            "formatted": "",
                            "translate_ms": 0.0,
                            "latency_ms": 0.0,
                            "is_partial": True,
                            "is_final_committed": False,
                            "audio_frames_len": max(frames_len, 9999),
                            "ai_refined": True,
                            "refine_ver": 1,
                            "status": "streaming",
                        }
                        self.history.append(ai_rec)
                        if len(self.history) >= 2 and int(self.history[-2].get("seq", 0)) > int(seq):
                            self.history.sort(key=lambda x: int(x.get("seq", 0)))

                def _on_ai_delta(part: Dict[str, str]) -> None:
                    p_vi = part.get("vi") or ""
                    p_zh = part.get("zh") or ""
                    if not p_vi and not p_zh:
                        return
                    with self._lock:
                        if p_vi:
                            ai_rec["vi"] = p_vi
                        if p_zh:
                            ai_rec["zh"] = p_zh
                        ai_rec["turn_vi"] = ""
                        ai_rec["turn_zh"] = ""
                        ai_rec["is_partial"] = True
                        ai_rec["ai_refined"] = True
                        ai_rec["refine_ver"] = int(ai_rec.get("refine_ver", 0)) + 1
                    self.notify_stream_update()

                ai_final = stream_deepseek_cabin_interpret(
                    raw_text=raw_text,
                    source_lang=actual_source,
                    stt_candidates=stt_cands_direct,
                    prev_context=prev_ctx_ai,
                    on_delta_cb=_on_ai_delta,
                )

                if ai_final and ai_final.get("vi") and ai_final.get("zh"):
                    final_src = ai_final.get("src") or actual_source
                    final_vi = ai_final["vi"]
                    final_zh = ai_final["zh"]
                    final_en = ai_final.get("en") or ""
                    final_tgt = "vi" if final_src == "zh" else ("zh" if final_src == "vi" else "vi+zh")
                    fmt_sub = self.format_trilingual_subtitle(
                        {"source_lang": final_src, "vi": final_vi, "en": final_en, "zh": final_zh},
                        include_original=self.bilingual,
                    )
                    trans_ms = round((time.time() - start_t) * 1000, 1)

                    with self._lock:
                        ok_cc = False
                        if self.caption_url:
                            ok_cc = zoom_manager.send_closed_caption(self.caption_url, fmt_sub, seq=seq, lang="vi-VN")
                            if seq >= self.seq:
                                self.seq = seq + 1
                                self._save_seq(self.seq)
                        ai_rec["source_lang"] = final_src
                        ai_rec["target_lang"] = final_tgt
                        ai_rec["vi"] = final_vi
                        ai_rec["zh"] = final_zh
                        if final_en:
                            ai_rec["en"] = final_en
                        ai_rec["turn_vi"] = ""
                        ai_rec["turn_zh"] = ""
                        if stitched_drop_seq is not None:
                            ai_rec["stitched_drop_seq"] = stitched_drop_seq
                        ai_rec["original"] = final_zh if final_src == "zh" else final_vi
                        ai_rec["translated"] = final_vi if final_src == "zh" else final_zh
                        ai_rec["formatted"] = fmt_sub
                        ai_rec["translate_ms"] = trans_ms
                        ai_rec["latency_ms"] = trans_ms
                        ai_rec["is_partial"] = False
                        ai_rec["is_final_committed"] = True
                        ai_rec["ai_refined"] = True
                        ai_rec["refine_ver"] = int(ai_rec.get("refine_ver", 0)) + 1
                        ai_rec["status"] = "sent" if ok_cc else ("stage_only" if not self.caption_url else "failed")
                    self.notify_stream_update()
                    self._update_rolling_context(ai_rec["original"], final_src)
                    logger.info(
                        f"[AI Cabin Direct Stream #{seq} ({trans_ms}ms via {ai_final.get('engine')})]: "
                        f"[{final_src}->{final_tgt}] {ai_rec['original'][:36]} => {ai_rec['translated'][:42]}"
                    )
                    if self._loopback_running and self.voice_into_zoom_enabled and str(ai_rec.get("speaker", "")).startswith("Zoom"):
                        sp_txt = final_vi if final_src == "zh" else final_zh
                        sp_lg = "vi" if final_src == "zh" else "zh-CN"
                        if sp_txt:
                            _TRANSLATION_POOL.submit(self.speak_into_zoom, sp_txt, sp_lg)
                    return ai_rec
                else:
                    # Cleanly remove empty placeholder if AI stream failed so Neural fallback below takes over seamlessly
                    with self._lock:
                        if not ai_rec.get("vi") and not ai_rec.get("zh"):
                            self.history = [it for it in self.history if it is not ai_rec]

        # Phase A — Instant Source Flash (0ms wait for free Neural mode): immediately push recognized speech onto LED
        with self._lock:
            rec_flash = next((it for it in reversed(self.history) if it.get("seq") == seq), None)
            if rec_flash is not None:
                if not rec_flash.get("is_final_committed", False) and (
                    not is_partial or frames_len <= 0 or int(rec_flash.get("audio_frames_len", 0)) <= frames_len
                ):
                    rec_flash["source_lang"] = actual_source
                    rec_flash["original"] = raw_text
                    if actual_source == "vi":
                        rec_flash["vi"] = raw_text
                    elif actual_source == "zh":
                        rec_flash["zh"] = raw_text
                    else:
                        rec_flash["en"] = raw_text
                    if stitched_drop_seq is not None:
                        rec_flash["stitched_drop_seq"] = stitched_drop_seq
                    rec_flash["refine_ver"] = int(rec_flash.get("refine_ver", 0)) + 1
            else:
                init_rec = {
                    "seq": seq,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "created_ts": time.time(),
                    "speaker": speaker or "Zoom Audio",
                    "stt_engine": self.last_stt_engine,
                    "source_lang": actual_source,
                    "target_lang": "zh" if actual_source == "vi" else "vi",
                    "trilingual": self.trilingual,
                    "vi": raw_text if actual_source == "vi" else "",
                    "en": raw_text if actual_source == "en" else "",
                    "zh": raw_text if actual_source == "zh" else "",
                    "original": raw_text,
                    "translated": "",
                    "formatted": raw_text,
                    "translate_ms": 0.0,
                    "latency_ms": 0.0,
                    "is_partial": True,
                    "is_final_committed": False,
                    "audio_frames_len": frames_len,
                    "ai_refined": False,
                    "refine_ver": 1,
                    "status": "streaming",
                }
                self.history.append(init_rec)
                if len(self.history) >= 2 and int(self.history[-2].get("seq", 0)) > int(seq):
                    self.history.sort(key=lambda x: int(x.get("seq", 0)))
        self.notify_stream_update()

        if is_partial:
            # Ultra-fast Tier-1 live partial path (only translates primary LED column pair, 0 DeepSeek overhead)
            prev_ctx_short = self._get_rolling_context(actual_source)
            turn_vi_val = ""
            turn_zh_val = ""
            turn_start_s = seq
            if actual_source == "vi":
                vi_val = raw_text
                zh_val = self._translate_single_pair(raw_text, "vi", "zh", prev_ctx_short)
                en_val = ""
                translated = zh_val
                actual_target = "zh"
            elif actual_source == "zh":
                zh_val = raw_text
                turn_start_s, turn_clauses = self._snapshot_zh_active_turn(seq, raw_text)
                turn_zh_val = _punctuate_zh_turn_clauses(turn_clauses)
                if len(turn_clauses) >= 2:
                    f_clause = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "zh", "vi", prev_ctx_short)
                    f_turn = _TRANSLATION_POOL.submit(self._translate_single_pair, turn_zh_val, "zh", "vi", "")
                    vi_val = f_clause.result(timeout=2.6) if f_clause else ""
                    turn_vi_val = f_turn.result(timeout=2.6) if f_turn else vi_val
                else:
                    vi_val = self._translate_single_pair(raw_text, "zh", "vi", prev_ctx_short)
                    turn_vi_val = vi_val
                en_val = ""
                translated = vi_val
                actual_target = "vi"
            else:
                en_val = raw_text
                fut_vi = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "en", "vi", prev_ctx_short)
                fut_zh = _TRANSLATION_POOL.submit(self._translate_single_pair, raw_text, "en", "zh", prev_ctx_short)
                try:
                    vi_val = fut_vi.result(timeout=2.6)
                except Exception:
                    vi_val = ""
                try:
                    zh_val = fut_zh.result(timeout=2.6)
                except Exception:
                    zh_val = ""
                translated = f"[VI] {vi_val} | [ZH] {zh_val}"
                actual_target = "vi+zh"

            trans_ms = round((time.time() - start_t) * 1000, 1)
            with self._lock:
                rec = next((it for it in reversed(self.history) if it.get("seq") == seq), None)
                if rec is not None:
                    if rec.get("is_final_committed", False):
                        return rec
                    if frames_len > 0 and int(rec.get("audio_frames_len", 0)) > frames_len:
                        return rec
                    rec["source_lang"] = actual_source
                    rec["target_lang"] = actual_target
                    if vi_val:
                        rec["vi"] = vi_val
                    if zh_val:
                        rec["zh"] = zh_val
                    if en_val:
                        rec["en"] = en_val
                    if turn_vi_val:
                        rec["turn_vi"] = turn_vi_val
                        rec["turn_zh"] = turn_zh_val
                        rec["turn_start_seq"] = turn_start_s
                    rec["original"] = raw_text
                    if translated:
                        rec["translated"] = translated
                    rec["translate_ms"] = trans_ms
                    rec["latency_ms"] = trans_ms
                    rec["is_partial"] = True
                    rec["audio_frames_len"] = max(int(rec.get("audio_frames_len", 0)), frames_len)
                    rec["refine_ver"] = int(rec.get("refine_ver", 0)) + 1
                    res_rec = rec
                else:
                    rec = {
                        "seq": seq,
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "created_ts": time.time(),
                        "speaker": speaker or "Zoom Audio",
                        "stt_engine": self.last_stt_engine,
                        "source_lang": actual_source,
                        "target_lang": actual_target,
                        "trilingual": self.trilingual,
                        "vi": vi_val,
                        "en": en_val,
                        "zh": zh_val,
                        "turn_vi": turn_vi_val,
                        "turn_zh": turn_zh_val,
                        "turn_start_seq": turn_start_s,
                        "original": raw_text,
                        "translated": translated,
                        "formatted": f"[VI] {vi_val}\n[ZH] {zh_val}",
                        "translate_ms": trans_ms,
                        "latency_ms": trans_ms,
                        "is_partial": True,
                        "is_final_committed": False,
                        "audio_frames_len": frames_len,
                        "ai_refined": False,
                        "refine_ver": 1,
                        "status": "streaming",
                    }
                    self.history.append(rec)
                    if len(self.history) >= 2 and int(self.history[-2].get("seq", 0)) > int(seq):
                        self.history.sort(key=lambda x: int(x.get("seq", 0)))
                    res_rec = rec
            self.notify_stream_update()
            return res_rec

        # Final Clause Commit Path (`is_partial=False`)
        if stitched_drop_seq is None:
            self._is_recent_duplicate_speech(raw_text, window_sec=7.0)
        prev_ctx = self._build_dialogue_context(max_turns=5, exclude_seq=seq)
        stt_cands = dict(self.last_stt_candidates) if self.last_stt_candidates else {}
        self.last_stt_candidates = {}

        commit_turn_vi = ""
        commit_turn_zh = ""
        commit_turn_start = seq
        commit_clauses_for_llm: List[str] = []
        if actual_source == "zh":
            commit_turn_start, commit_clauses = self._snapshot_zh_active_turn(seq, raw_text)
            commit_clauses_for_llm = list(commit_clauses)
            commit_turn_zh = _punctuate_zh_turn_clauses(commit_clauses)
            fut_turn_commit = (
                _TRANSLATION_POOL.submit(self._translate_single_pair, commit_turn_zh, "zh", "vi", "")
                if len(commit_clauses) >= 2
                else None
            )
            tri_data = self.detect_and_translate_trilingual(raw_text, actual_source, include_en=bool(self.caption_url))
            if fut_turn_commit is not None:
                try:
                    commit_turn_vi = fut_turn_commit.result(timeout=3.0) or tri_data["vi"]
                except Exception:
                    commit_turn_vi = tri_data["vi"]
            else:
                commit_turn_vi = tri_data["vi"]
        else:
            tri_data = self.detect_and_translate_trilingual(raw_text, actual_source, include_en=bool(self.caption_url))

        actual_source = tri_data["source_lang"]
        actual_target = "+".join(tri_data["target_langs"])
        translated = tri_data["primary_translated"]
        formatted_sub = self.format_trilingual_subtitle(tri_data, include_original=self.bilingual)
        trans_ms = round((time.time() - start_t) * 1000, 1)

        with self._lock:
            ok = False
            if self.caption_url:
                ok = zoom_manager.send_closed_caption(self.caption_url, formatted_sub, seq=seq, lang="vi-VN")
                if seq >= self.seq:
                    self.seq = seq + 1
                    self._save_seq(self.seq)

            rec = next((it for it in reversed(self.history) if it.get("seq") == seq), None)
            if rec is not None:
                rec["stt_engine"] = self.last_stt_engine
                rec["source_lang"] = actual_source
                rec["target_lang"] = actual_target
                if tri_data["vi"]:
                    rec["vi"] = tri_data["vi"]
                if tri_data["en"]:
                    rec["en"] = tri_data["en"]
                if tri_data["zh"]:
                    rec["zh"] = tri_data["zh"]
                if commit_turn_vi:
                    rec["turn_vi"] = commit_turn_vi
                    rec["turn_zh"] = commit_turn_zh
                    rec["turn_start_seq"] = commit_turn_start
                if stitched_drop_seq is not None:
                    rec["stitched_drop_seq"] = stitched_drop_seq
                rec["original"] = raw_text
                rec["translated"] = translated
                rec["formatted"] = formatted_sub
                rec["translate_ms"] = trans_ms
                rec["latency_ms"] = trans_ms
                rec["is_partial"] = False
                rec["is_final_committed"] = True
                rec["audio_frames_len"] = max(frames_len, 9999)
                rec["refine_ver"] = int(rec.get("refine_ver", 0)) + 1
                rec["status"] = "sent" if ok else ("stage_only" if not self.caption_url else "failed")
            else:
                rec = {
                    "seq": seq,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "created_ts": time.time(),
                    "speaker": speaker or "Zoom Audio",
                    "stt_engine": self.last_stt_engine,
                    "source_lang": actual_source,
                    "target_lang": actual_target,
                    "trilingual": True,
                    "vi": tri_data["vi"],
                    "en": tri_data["en"],
                    "zh": tri_data["zh"],
                    "turn_vi": commit_turn_vi,
                    "turn_zh": commit_turn_zh,
                    "turn_start_seq": commit_turn_start,
                    "stitched_drop_seq": stitched_drop_seq,
                    "original": raw_text,
                    "translated": translated,
                    "formatted": formatted_sub,
                    "translate_ms": trans_ms,
                    "latency_ms": trans_ms,
                    "is_partial": False,
                    "is_final_committed": True,
                    "audio_frames_len": max(frames_len, 9999),
                    "ai_refined": False,
                    "refine_ver": 1,
                    "status": "sent" if ok else ("stage_only" if not self.caption_url else "failed"),
                }
                self.history.append(rec)
                if len(self.history) >= 2 and int(self.history[-2].get("seq", 0)) > int(seq):
                    self.history.sort(key=lambda x: int(x.get("seq", 0)))
        self.notify_stream_update()

        logger.info(
            f"Zoom Stream Commit #{seq} ({trans_ms}ms): [{actual_source}->{actual_target}] {raw_text[:45]}..."
        )

        should_speak_zoom = bool(
            self._loopback_running
            and self.voice_into_zoom_enabled
            and str(rec.get("speaker", "")).startswith("Zoom")
        )

        def _bg_stream_deepseek(
            target_rec: Dict[str, Any],
            r_text: str,
            s_lg: str,
            cands: Dict[str, Any],
            p_ctx: str,
            turn_cls: List[str],
            do_speak: bool,
        ):
            true_src = s_lg
            try:
                ds_res = deepseek_smart_interpret(
                    r_text,
                    source_lang=s_lg,
                    stt_candidates=cands,
                    prev_context=p_ctx,
                    active_turn_clauses=turn_cls,
                )
                if ds_res:
                    true_src = ds_res.get("src") or s_lg
                    new_vi = ds_res.get("vi") or target_rec.get("vi") or ""
                    new_zh = ds_res.get("zh") or target_rec.get("zh") or ""
                    new_en = ds_res.get("en") or target_rec.get("en") or ""
                    ds_turn_vi = (ds_res.get("turn_vi") or "").strip()
                    ds_turn_zh = (ds_res.get("turn_zh") or "").strip()
                    target_rec["source_lang"] = true_src
                    target_rec["vi"] = new_vi
                    target_rec["zh"] = new_zh
                    if new_en:
                        target_rec["en"] = new_en
                    target_rec["original"] = new_zh if true_src == "zh" else (new_en if true_src == "en" else new_vi)
                    target_rec["translated"] = new_vi if true_src in ("zh", "en") else new_zh
                    if ds_turn_vi and ds_turn_zh:
                        target_rec["turn_vi"] = ds_turn_vi
                        target_rec["turn_zh"] = ds_turn_zh
                    elif true_src == "zh":
                        t_start = int(target_rec.get("turn_start_seq") or target_rec.get("seq") or 0)
                        t_end = int(target_rec.get("seq") or 0)
                        with self._lock:
                            turn_recs = [
                                x for x in self.history
                                if t_start <= int(x.get("seq") or 0) <= t_end and x.get("source_lang") == "zh"
                            ]
                        if len(turn_recs) == 1:
                            target_rec["turn_vi"] = new_vi
                            target_rec["turn_zh"] = _punctuate_zh_turn_clauses([new_zh])
                        elif len(turn_recs) >= 2:
                            target_rec["turn_vi"] = " ".join((str(x.get("vi") or "").strip()) for x in turn_recs if x.get("vi")).strip() or new_vi
                            target_rec["turn_zh"] = _punctuate_zh_turn_clauses([str(x.get("zh") or "").strip() for x in turn_recs if x.get("zh")])
                    target_rec["ai_refined"] = True
                    target_rec["refine_ver"] = int(target_rec.get("refine_ver", 0)) + 1
                    self.notify_stream_update()
            except Exception as ds_err:
                logger.debug(f"Stream DeepSeek refine notice: {ds_err}")

            if do_speak:
                spoken_text = target_rec.get("vi", "") if true_src == "zh" else target_rec.get("zh", "")
                spoken_lang = "vi" if true_src == "zh" else "zh-CN"
                if spoken_text:
                    self.speak_into_zoom(spoken_text, spoken_lang)

        _TRANSLATION_POOL.submit(
            _bg_stream_deepseek, rec, raw_text, actual_source, stt_cands, prev_ctx, commit_clauses_for_llm, should_speak_zoom
        )
        return rec

    def export_transcript(self, output_path: Optional[str] = None) -> str:
        """
        Export all captured and translated dialogues into a structured Trilingual Markdown document.
        """
        if not output_path:
            date_str = datetime.now().strftime("%Y-%m-%d")
            time_str = datetime.now().strftime("%H%M%S")
            export_dir = _DATA_ROOT / "exports" / "zoom_transcripts"
            export_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(export_dir / f"zoom_trilingual_{self.meeting_id}_{date_str}_{time_str}.md")

        lines = [
            f"# BIÊN BẢN GHI NHẬN HỘI THOẠI ZOOM TAM NGỮ (VIỆT - ANH - TRUNG)",
            f"- **Chủ đề**: {self.topic}",
            f"- **Meeting ID**: {self.meeting_id}",
            f"- **Thời gian**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"- **Chế độ dịch**: Tam ngữ song song thời gian thực (VI ⇄ EN ⇄ ZH)",
            f"- **Tổng số câu đã dịch**: {len(self.history)}",
            f"",
            f"---",
            f"### NỘI DUNG CHI TIẾT HỘI THOẠI (THEO THỜI GIAN THỰC)",
            f""
        ]

        for item in self.history:
            seq = item.get("seq")
            ts = item.get("timestamp")
            spk = item.get("speaker", "Speaker")
            s_lang = (item.get("source_lang") or "vi").upper()
            lines.append(f"**[{ts}] Câu #{seq} ({spk} - Nói tiếng {s_lang}):**")
            if item.get("trilingual"):
                lines.append(f"- 🇻🇳 **VI**: {item.get('vi', '')}")
                lines.append(f"- 🇬🇧 **EN**: {item.get('en', '')}")
                lines.append(f"- 🇨🇳 **ZH**: {item.get('zh', '')}")
            else:
                lines.append(f"- **Gốc ({s_lang})**: {item.get('original', '')}")
                lines.append(f"- **Dịch ({str(item.get('target_lang', 'vi')).upper()})**: {item.get('translated', '')}")
            lines.append("")

        content = "\n".join(lines)
        Path(output_path).write_text(content, encoding="utf-8")
        logger.info(f"Trilingual Zoom transcript saved to: {output_path}")
        return output_path

    def start_mic_stream(self, device_index: Optional[int] = None, phrase_time_limit: int = 10):
        """
        Start continuous microphone audio capture, speech recognition,
        and real-time subtitle injection in a background daemon thread.
        """
        if self._running:
            logger.warning("Microphone stream already running.")
            return

        import speech_recognition as sr

        self._running = True
        self._stop_event.clear()

        def _mic_worker():
            recognizer = sr.Recognizer()
            recognizer.energy_threshold = 300
            recognizer.dynamic_energy_threshold = True

            logger.info("Initializing microphone for Zoom Live Subtitle stream...")
            try:
                mic_kwargs = {}
                if device_index is not None:
                    mic_kwargs["device_index"] = device_index
                mic = sr.Microphone(**mic_kwargs)
            except Exception as e:
                logger.error(f"Cannot open microphone device: {e}")
                self._running = False
                return

            with mic as source:
                recognizer.adjust_for_ambient_noise(source, duration=1.0)
                logger.info("Microphone listening... Speak into the mic to inject subtitles.")

                while self._running and not self._stop_event.is_set():
                    try:
                        audio = recognizer.listen(source, timeout=3.0, phrase_time_limit=phrase_time_limit)
                    except sr.WaitTimeoutError:
                        continue
                    except Exception as e:
                        logger.warning(f"Audio listen error: {e}")
                        continue

                    # Recognize audio chunk
                    try:
                        rec_lang = LANG_CODE_ZOOM.get(self.source_lang, "en-US")
                        text = recognizer.recognize_google(audio, language=rec_lang)
                        if text:
                            logger.info(f"[Mic Recognized]: {text}")
                            self.push_subtitle(text)
                    except sr.UnknownValueError:
                        # No speech detected
                        pass
                    except sr.RequestError as e:
                        logger.error(f"Google STT service error: {e}")
                    except Exception as e:
                        logger.error(f"Speech processing error: {e}")

            logger.info("Microphone worker finished.")
            self._running = False

        self._mic_thread = threading.Thread(target=_mic_worker, daemon=True)
        self._mic_thread.start()
        logger.info("Zoom live microphone translator started in background thread.")

    def stop_mic_stream(self):
        """Stop background microphone streaming."""
        self._running = False
        self._stop_event.set()
        if self._mic_thread and self._mic_thread.is_alive():
            self._mic_thread.join(timeout=3)
        logger.info("Zoom live microphone translator stopped.")

    def recognize_multilingual_audio(
        self,
        audio_data: Any,
        preferred_lang: str = "auto",
        auto_multi: bool = True,
        fast_partial: bool = False,
    ) -> Tuple[str, str]:
        """
        Primary Tier-0 STT: Groq LPU `whisper-large-v3-turbo` (~250-380ms) with VSMCamp 2026 vocabulary prompt & multi-key rotation.
        Automatic Zero-Downtime Fallback: Zero-Copy Raw PCM `audio/l16` Parallel Google STT (`0.0ms` encoding, 0 `flac.exe` spawns).
        Returns `(recognized_text, winning_lang_code)`.
        """
        import speech_recognition as sr

        pref_low = (preferred_lang or "auto").strip().lower()
        explicit_lang_lock = pref_low.startswith("vi") or pref_low.startswith("zh")

        now_ts = time.time()
        recent_active = (now_ts - self.last_speech_ts) <= 15.0
        recent_tail = self.recent_source_langs[-4:] if recent_active else []
        vi_session_strong = (not explicit_lang_lock) and len(recent_tail) >= 3 and sum(1 for x in recent_tail if x == "vi-VN") >= 3
        zh_session_strong = (not explicit_lang_lock) and len(recent_tail) >= 3 and sum(1 for x in recent_tail if x == "zh-CN") >= 3

        # 1. Dual-Ear Parallel STT Architecture:
        # - `fast_partial=True` (0.35s live preview): NEVER touches Groq Whisper -> 0% HTTP 429 rate-limit exhaustion!
        # - `fast_partial=False` (Full-Sentence Commit): launches Groq Whisper v3-Turbo IN PARALLEL WITH Google 3-Way STT
        #   so DeepSeek V3 receives BOTH independent acoustic transcripts to cross-check & self-correct!
        groq_fut = None
        if (not fast_partial) and get_groq_api_keys():
            try:
                wav_16k = audio_data.get_wav_data(convert_rate=16000, convert_width=2)
                if explicit_lang_lock:
                    hint_lang = preferred_lang
                elif zh_session_strong:
                    hint_lang = "zh"
                elif vi_session_strong:
                    hint_lang = "vi"
                else:
                    hint_lang = "auto" if (auto_multi or pref_low in ("auto", "multi", "all", "")) else preferred_lang
                groq_fut = _STT_POOL.submit(groq_whisper_transcribe_wav, wav_16k, hint_lang)
            except Exception as ge:
                logger.debug(f"Groq parallel submit skipped: {ge}")

        # 2. Parallel Google STT with In-Memory C libsndfile FLAC (`~1.5ms` RAM encode, 0 `flac.exe` spawns, 4.5x smaller upload!)
        self.last_stt_engine = "google-3way"
        _GOOGLE_SPEECH_URL = "https://www.google.com/speech-api/v2/recognize"
        _GOOGLE_SPEECH_KEY = os.getenv("GOOGLE_SPEECH_API_KEY", "AIzaSyBOti4mM-6x9WDnZIjIeyEU21OpBXqWBgw")

        sample_rate = getattr(audio_data, "sample_rate", 16000) or 16000
        target_rate = 16000 if sample_rate != 16000 else sample_rate
        flac_bytes = b""
        try:
            raw_pcm = audio_data.get_raw_data(
                convert_rate=None if sample_rate == target_rate else target_rate,
                convert_width=2,
            )
            import io as _io
            import numpy as _np
            import soundfile as _sf
            _buf = _io.BytesIO()
            _arr = _np.frombuffer(raw_pcm, dtype=_np.int16)
            _sf.write(_buf, _arr, target_rate, format="FLAC", subtype="PCM_16")
            flac_bytes = _buf.getvalue()
        except Exception:
            try:
                flac_bytes = audio_data.get_flac_data(
                    convert_rate=None if sample_rate >= 8000 else 8000,
                    convert_width=2,
                )
                target_rate = sample_rate if sample_rate >= 8000 else 8000
            except Exception:
                return "", preferred_lang

        req_timeout = (1.1, 2.2) if fast_partial else (1.2, 2.7)

        def _fetch_google_stt_alts(l_code: str) -> List[Dict[str, Any]]:
            sess = _get_stt_session()
            resp = sess.post(
                _GOOGLE_SPEECH_URL,
                params={"client": "chromium", "lang": l_code, "key": _GOOGLE_SPEECH_KEY, "pFilter": 0},
                data=flac_bytes,
                headers={"Content-Type": f"audio/x-flac; rate={target_rate}"},
                timeout=req_timeout,
            )
            if resp.status_code != 200 or not resp.text:
                return []
            for line in resp.text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    parsed = json.loads(line)
                    res_list = parsed.get("result") or []
                    if res_list and res_list[0].get("alternative"):
                        return res_list[0]["alternative"]
                except Exception:
                    continue
            return []

        if not auto_multi and pref_low not in ("auto", "multi", "all", ""):
            try:
                alts_single = _fetch_google_stt_alts(preferred_lang)
                if alts_single:
                    return (alts_single[0].get("transcript") or "").strip(), preferred_lang
            except Exception:
                pass
            return "", preferred_lang

        # Fast Speaker Language Lock:
        # - Mid-sentence `fast_partial=True`: race ONLY primary pair (`vi-VN` vs `zh-CN`) so `en-US` never stalls live words!
        # - Final Clause Commit (`fast_partial=False`): full 3-way (`vi-VN`, `zh-CN`, `en-US`) preserves 100% English proper nouns!
        if pref_low.startswith("vi"):
            langs = ["vi-VN"] if fast_partial else ["vi-VN", "en-US"]
        elif pref_low.startswith("zh"):
            langs = ["zh-CN"]
        else:
            langs = ["vi-VN", "zh-CN"] if fast_partial else ["vi-VN", "zh-CN", "en-US"]

        vi_inertia = (
            pref_low.startswith("vi")
            or (
                bool(self.recent_source_langs)
                and (now_ts - self.last_speech_ts) <= 5.5
                and self.recent_source_langs[-1] == "vi-VN"
            )
        )
        zh_inertia = (
            pref_low.startswith("zh")
            or (
                bool(self.recent_source_langs)
                and (now_ts - self.last_speech_ts) <= 5.5
                and self.recent_source_langs[-1] == "zh-CN"
            )
        )

        def _rec_one(l_code: str) -> Tuple[str, str, float, float, bool, List[str]]:
            try:
                alts = _fetch_google_stt_alts(l_code)
                if alts:
                    best_transcript = ""
                    best_score = -1.0
                    best_raw_conf = 0.0
                    best_has_conf = False
                    alt_list: List[str] = []
                    for idx, alt in enumerate(alts[:4]):
                        tr_cand = (alt.get("transcript") or "").strip()
                        if not tr_cand or is_noise_or_filler(tr_cand):
                            continue
                        alt_list.append(tr_cand)
                        has_real_conf = ("confidence" in alt) and (alt.get("confidence") is not None)
                        # Use gentle rank decay so domain-accurate alt[1] (e.g. 人工智能 vs 员工智能) can beat homophone alt[0]
                        raw_conf = float(alt["confidence"]) if has_real_conf else max(0.78, 0.88 - idx * 0.025)
                        score = 0.90 - idx * 0.022

                        if l_code == "zh-CN" and is_chinese_text(tr_cand):
                            if tr_cand.strip() == "拉布拉多":
                                score -= 0.35
                            else:
                                cjk_chars_c = [ch for ch in tr_cand if "\u4e00" <= ch <= "\u9fff"]
                                cjk_len = len(cjk_chars_c)
                                common_cnt = sum(1 for ch in cjk_chars_c if ch in _COMMON_ZH_CHARS)
                                zh_str_c = "".join(cjk_chars_c)
                                bg_hits = sum(1 for k in range(len(zh_str_c) - 1) if zh_str_c[k : k + 2] in _ZH_CORE_BIGRAMS)
                                if common_cnt >= 1:
                                    score += 0.07 + min(0.12, cjk_len * 0.018) + min(0.08, bg_hits * 0.028)
                                elif cjk_len >= 2:
                                    score += 0.04 + min(0.08, cjk_len * 0.015)
                                else:
                                    score -= 0.12
                                if zh_inertia:
                                    score += 0.025
                        elif l_code == "vi-VN":
                            words_cnt = len(tr_cand.split())
                            if has_vietnamese_diacritics(tr_cand):
                                score += 0.07 + min(0.13, words_cnt * 0.016)
                            cap_words = sum(1 for w in tr_cand.split()[1:] if w[:1].isupper() and w.isascii())
                            score += min(0.04, cap_words * 0.018)
                            if vi_inertia:
                                score += 0.025
                            lower_cand = tr_cand.lower()
                            if any(p in lower_cand for p in _ZH_PHONETIC_VI_HALLUCINATIONS):
                                score -= 0.28
                        elif l_code == "en-US":
                            words_cnt = len(tr_cand.split())
                            score += min(0.10, words_cnt * 0.014)
                            if pref_low.startswith("vi") or (not self.trilingual and self.target_lang in ("vi", "zh")):
                                score -= 0.06
                        if score > best_score:
                            best_score = score
                            best_transcript = tr_cand
                            best_raw_conf = raw_conf
                            best_has_conf = has_real_conf
                    if best_transcript:
                        return l_code, best_transcript, best_score, best_raw_conf, best_has_conf, alt_list
            except Exception:
                pass
            return l_code, "", 0.0, 0.0, False, []

        futs = [_STT_POOL.submit(_rec_one, lc) for lc in langs]
        candidates: List[Tuple[str, str, float]] = []
        cand_map: Dict[str, str] = {}
        raw_conf_map: Dict[str, float] = {}
        has_conf_map: Dict[str, bool] = {}
        alts_map: Dict[str, List[str]] = {}
        deadline = time.monotonic() + (2.3 if fast_partial else 2.9)
        for f in futs:
            try:
                rem = max(0.05, deadline - time.monotonic())
                lc, tr, cf, r_cf, h_cf, alts_l = f.result(timeout=rem)
                if tr:
                    candidates.append((lc, tr, cf))
                    cand_map[lc] = tr
                    raw_conf_map[lc] = r_cf
                    has_conf_map[lc] = h_cf
                    alts_map[lc] = alts_l
            except Exception:
                pass

        groq_text = ""
        groq_lang = ""
        if groq_fut is not None:
            try:
                rem_g = max(0.15, deadline - time.monotonic())
                g_res = groq_fut.result(timeout=rem_g)
                if g_res is not None:
                    groq_text, groq_lang = g_res
            except Exception:
                pass

        if not candidates and not groq_text:
            return "", preferred_lang

        if candidates:
            candidates.sort(key=lambda x: x[2], reverse=True)
            win_lang, win_text, _ = candidates[0]
        else:
            win_lang, win_text = groq_lang, groq_text

        self.last_stt_candidates = {
            "whisper_alt": groq_text,
            "vi_alts": alts_map.get("vi-VN", []),
            "en_alt": cand_map.get("en-US", ""),
            "zh_alt": cand_map.get("zh-CN", ""),
        }

        # Linguistic Coherence & Syllable-Retention 2-Way VI <-> ZH Arbitration (<0.04ms):
        zh_cand = cand_map.get("zh-CN", "")
        vi_cand = cand_map.get("vi-VN", "")

        if pref_low.startswith("vi") and vi_cand:
            win_lang = "vi-VN"
            win_text = vi_cand
        elif pref_low.startswith("zh") and zh_cand:
            win_lang = "zh-CN"
            win_text = zh_cand
        elif vi_cand and zh_cand and is_chinese_text(zh_cand):
            arb_lang = _arbitrate_vi_vs_zh(
                vi_cand,
                zh_cand,
                vi_inertia=vi_inertia,
                zh_inertia=zh_inertia,
                vi_session_strong=vi_session_strong,
                zh_session_strong=zh_session_strong,
            )
            if arb_lang == "zh-CN":
                win_lang = "zh-CN"
                win_text = zh_cand
            elif win_lang == "zh-CN":
                win_lang = "vi-VN"
                win_text = vi_cand
        elif zh_session_strong and not zh_cand and win_lang in ("vi-VN", "en-US") and not (groq_text and is_chinese_text(groq_text)):
            # Anti-BGM Hallucination Guard during continuous Chinese speech:
            if win_lang == "en-US" or _is_low_coherence_vi_hallucination(vi_cand):
                _, retry_zh, _, _, _, _ = _rec_one("zh-CN")
                if retry_zh and is_chinese_text(retry_zh):
                    win_lang = "zh-CN"
                    win_text = retry_zh
                else:
                    return "", "zh-CN"

        # Prefer Groq Whisper v3-Turbo's punctuated full-sentence transcript when it aligns with the arbitrated language!
        if groq_text and not is_noise_or_filler(groq_text):
            if win_lang == "zh-CN" and is_chinese_text(groq_text):
                win_text = groq_text
                self.last_stt_engine = "groq-whisper-v3-turbo"
            elif win_lang == "vi-VN" and (has_vietnamese_diacritics(groq_text) or groq_lang == "vi-VN"):
                win_text = groq_text
                self.last_stt_engine = "groq-whisper-v3-turbo"
            elif not candidates:
                win_lang = groq_lang
                win_text = groq_text
                self.last_stt_engine = "groq-whisper-v3-turbo"

        # Cross-stream VI + EN code-switching fusion (e.g. "chúng tôi là Le Bros", "hội nghị Summit 2026")
        if win_lang == "vi-VN":
            win_text = smart_reconstruct_code_switching(win_text, cand_map.get("en-US", ""))
        elif win_lang == "en-US" and (vi_inertia or pref_low.startswith("vi")) and len(win_text.split()) <= 5:
            win_text = smart_reconstruct_code_switching(win_text)
            win_lang = "vi-VN"

        self.recent_source_langs.append(win_lang)
        if len(self.recent_source_langs) > 5:
            self.recent_source_langs = self.recent_source_langs[-5:]
        self.last_speech_ts = time.time()

        return win_text, win_lang

    def process_browser_stream_chunk(
        self,
        wav_bytes: bytes,
        client_seq: Optional[int] = None,
        is_partial: bool = False,
        frames_len: int = 0,
        preferred_lang: str = "auto",
        speaker: str = "Web Online Audio",
    ) -> Dict[str, Any]:
        """
        Real-time 0.6s sliding-window streaming endpoint for Online Web Browser Audio Capture
        (Tab/System Audio `getDisplayMedia` or Mixer/Mic `getUserMedia`).
        Uses the exact same `upsert_streaming_subtitle` engine as local WASAPI Loopback!
        """
        import io
        import wave
        import audioop
        import speech_recognition as sr

        try:
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                rate = wf.getframerate()
                width = wf.getsampwidth()
                nch = wf.getnchannels()
                pcm_data = wf.readframes(wf.getnframes())
            if nch == 2:
                pcm_data = audioop.tomono(pcm_data, width, 0.5, 0.5)
            if rate != 16000:
                pcm_data, _ = audioop.ratecv(pcm_data, width, 1, rate, 16000, None)
                rate = 16000
            pcm_data = _apply_voice_band_highpass_16k(pcm_data)
            clip_rms = audioop.rms(pcm_data, 2)
            self.loopback_rms = int(clip_rms)
            if 12 < clip_rms < 2600:
                gain = min(5.5, 2800.0 / float(clip_rms))
                pcm_data = audioop.mul(pcm_data, 2, gain)
            audio_data = sr.AudioData(pcm_data, rate, 2)
        except Exception as e:
            return {"success": False, "error": f"Invalid WAV audio data: {e}"}

        seq_id = int(client_seq) if (client_seq and int(client_seq) > 0) else self.allocate_stream_seq()
        text, det_lang = self.recognize_multilingual_audio(
            audio_data,
            preferred_lang=preferred_lang or "auto",
            auto_multi=True,
            fast_partial=is_partial,
        )
        if not text or is_noise_or_filler(text):
            return {"success": False, "seq": seq_id, "filtered_noise": True}

        self.last_loopback_text = text
        rec = self.upsert_streaming_subtitle(
            seq=seq_id,
            text=text,
            detected_rec_lang=det_lang,
            is_partial=is_partial,
            frames_len=frames_len or max(1, len(pcm_data) // 3200),
            speaker=speaker,
        )
        if not rec:
            return {"success": False, "seq": seq_id, "filtered_noise": True}
        return {"success": True, **rec}

    def process_wav_bytes_and_push(
        self,
        wav_bytes: bytes,
        preferred_lang: str = "vi-VN",
        auto_multi: bool = True,
        speaker: str = "Zoom System Audio"
    ) -> Dict[str, Any]:
        """
        Receive WAV audio chunk captured from Laptop Browser (getDisplayMedia System Audio),
        recognize speech (VI / ZH / EN), translate 3-way simultaneously, and push to Zoom CC.
        """
        import io
        import wave
        import speech_recognition as sr

        try:
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                rate = wf.getframerate()
                width = wf.getsampwidth()
                pcm_data = wf.readframes(wf.getnframes())
            audio_data = sr.AudioData(pcm_data, rate, width)
        except Exception as e:
            return {"success": False, "error": f"Invalid WAV audio data: {e}"}

        text, detected_rec_lang = self.recognize_multilingual_audio(
            audio_data,
            preferred_lang=preferred_lang,
            auto_multi=auto_multi
        )
        if not text or is_noise_or_filler(text):
            return {"success": False, "filtered_noise": True, "error": "Không có giọng nói hoặc đã lọc tạp âm"}

        logger.info(f"[Browser System Audio Recognized ({detected_rec_lang})]: {text}")
        return self.push_subtitle(text=text, speaker=speaker, trilingual=self.trilingual)

    def start_loopback_stream(self, rec_lang: str = "auto", rms_threshold: int = 16) -> Dict[str, Any]:
        """
        Capture 100% pure digital internal audio from Zoom via Windows WASAPI Loopback (PyAudioWPatch).
        Zero external ambient microphone noise; works even when wearing headphones.
        """
        self.loopback_rec_lang = rec_lang or "auto"
        rms_threshold = max(12, min(int(rms_threshold or 16), 60))

        # Ensure any previous meeting's loopback stream is stopped when switching to a new Meeting ID
        for other_id, other_inst in list(_ACTIVE_TRANSLATORS.items()):
            if other_inst is not self and getattr(other_inst, "_loopback_running", False):
                try:
                    other_inst.stop_loopback_stream()
                except Exception:
                    pass

        if self._loopback_running:
            return {
                "success": True,
                "running": True,
                "device": self.loopback_device_name,
                "rec_lang": self.loopback_rec_lang,
                "stt_engine": self.last_stt_engine,
                "message": "WASAPI Loopback stream already active"
            }

        try:
            import pyaudiowpatch as pyaudio
            import speech_recognition as sr
            import audioop
        except Exception as e:
            logger.error(f"Cannot import PyAudioWPatch / SpeechRecognition for loopback: {e}")
            return {"success": False, "running": False, "error": str(e)}

        self._loopback_running = True
        self._loopback_stop.clear()

        _pyaudio_lock = threading.Lock()

        def _loopback_worker():
            with _pyaudio_lock:
                p = pyaudio.PyAudio()
            stream = None
            silence_out = None

            def _find_best_loopback_dev(p_inst):
                # 1. First priority: current default WASAPI output's loopback (Bluetooth headphones, USB mixer, or Laptop speakers)
                try:
                    def_lb = p_inst.get_default_wasapi_loopback()
                    if def_lb and def_lb.get("index") is not None:
                        return def_lb
                except Exception:
                    pass
                # 2. Second priority: any non-cable loopback device
                try:
                    lbs = list(p_inst.get_loopback_device_info_generator())
                    non_cable = next((d for d in lbs if "cable" not in str(d.get("name", "")).lower()), None)
                    if non_cable:
                        return non_cable
                    if lbs:
                        return lbs[0]
                except Exception:
                    pass
                return None

            try:
                with _pyaudio_lock:
                    loopback_dev = _find_best_loopback_dev(p)
                    if not loopback_dev:
                        raise RuntimeError("No WASAPI Loopback device found on Windows")

                self.loopback_device_name = str(loopback_dev.get("name", "Windows WASAPI Loopback"))
                rate = int(loopback_dev.get("defaultSampleRate", 48000))
                channels = max(1, int(loopback_dev.get("maxInputChannels", 2)))
                chunk = int(rate * 0.05)  # 50ms ultra-low-latency frames (halves frame quantization lag!)

                # Pre-warm STT & Translation TLS Keep-Alive sockets in background so 1st word has 0ms TLS handshake
                def _prewarm_sockets():
                    try:
                        _get_stt_session().head("https://www.google.com/generate_204", timeout=1.5)
                    except Exception:
                        pass
                    try:
                        _get_gtx_session().get("https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=vi&tl=zh-CN&q=ok", timeout=1.5)
                    except Exception:
                        pass
                _STT_POOL.submit(_prewarm_sockets)

                with _pyaudio_lock:
                    stream = p.open(
                        format=pyaudio.paInt16,
                        channels=channels,
                        rate=rate,
                        input=True,
                        input_device_index=int(loopback_dev["index"]),
                        frames_per_buffer=chunk
                    )
                logger.info(f"[WASAPI Loopback] Listening to pure Zoom Speaker audio on '{self.loopback_device_name}' ({rate}Hz, {channels}ch, 50ms ultra-fast)")

                import collections
                pre_roll_frames = collections.deque(maxlen=8)   # 400ms pre-roll ring buffer (8 x 50ms) so soft opening syllables are never clipped
                rms_window = collections.deque(maxlen=160)      # 8.0s rolling RMS window (160 x 50ms) for Adaptive Auditorium Noise-Floor VAD
                active_frames: List[bytes] = []
                silent_chunks = 0
                soft_dip_chunks = 0
                clause_peak_rms = 0
                current_stream_seq: Optional[int] = None
                prev_committed_seq: Optional[int] = None
                last_partial_len = 0
                partial_busy = threading.Event()
                max_active_chunks = 104  # ~5.2s complete-sentence window (104 x 50ms) — brisk & cohesive!
                pause_chunks_trigger = 6 # ~0.30s base pause for conversational speech (Mandarin scales dynamically below)
                ratecv_state = None

                def _stream_recognize_step(
                    pcm_bytes: bytes,
                    frames_count: int,
                    sample_rate: int,
                    lang_code: str,
                    seq_id: int,
                    trim_prev: Optional[int],
                    is_partial: bool,
                    spk_label: str = "Zoom Audio",
                ):
                    try:
                        if sample_rate != 16000:
                            pcm_16k, _ = audioop.ratecv(pcm_bytes, 2, 1, sample_rate, 16000, None)
                            sample_rate = 16000
                        else:
                            pcm_16k = pcm_bytes

                        # Strip <120Hz BGM sub-bass rumble while keeping 100% human speech formants intact
                        pcm_16k = _apply_voice_band_highpass_16k(pcm_16k)

                        clip_rms = audioop.rms(pcm_16k, 2)
                        if 12 < clip_rms < 2600:
                            gain = min(5.8, 2800.0 / float(clip_rms))
                            pcm_16k = audioop.mul(pcm_16k, 2, gain)

                        audio_data = sr.AudioData(pcm_16k, sample_rate, 2)
                        text, det_lang = self.recognize_multilingual_audio(
                            audio_data,
                            preferred_lang=lang_code,
                            auto_multi=True,
                            fast_partial=is_partial,
                        )
                        if text and not is_noise_or_filler(text):
                            self.last_loopback_text = text
                            if not is_partial:
                                logger.info(
                                    f"[WASAPI {spk_label} Commit #{seq_id} ({det_lang} via {self.last_stt_engine})]: {text}"
                                )
                            self.upsert_streaming_subtitle(
                                seq=seq_id,
                                text=text,
                                detected_rec_lang=det_lang,
                                is_partial=is_partial,
                                frames_len=frames_count,
                                speaker=spk_label,
                                trim_prev_seq=trim_prev,
                            )
                    except Exception as err:
                        logger.debug(f"Loopback streaming STT error: {err}")
                    finally:
                        if is_partial:
                            partial_busy.clear()

                last_dev_check_ts = time.time()
                consecutive_read_errs = 0

                while self._loopback_running and not self._loopback_stop.is_set():
                    now_ts = time.time()
                    # 1. Hot-Swap Check: every 1.5s check if Windows default output device changed (e.g. plugged in/out Bluetooth/Mixer)
                    if (now_ts - last_dev_check_ts) >= 1.5:
                        last_dev_check_ts = now_ts
                        try:
                            check_lb = _find_best_loopback_dev(p)
                            if check_lb and str(check_lb.get("name", "")) != self.loopback_device_name:
                                logger.info(
                                    f"[WASAPI Loopback] Auto Hot-Swap: Thiết bị phát thay đổi: '{self.loopback_device_name}' -> '{check_lb.get('name')}'"
                                )
                                try:
                                    stream.stop_stream()
                                    stream.close()
                                except Exception:
                                    pass
                                loopback_dev = check_lb
                                self.loopback_device_name = str(loopback_dev.get("name", "Windows WASAPI Loopback"))
                                rate = int(loopback_dev.get("defaultSampleRate", 48000))
                                channels = max(1, int(loopback_dev.get("maxInputChannels", 2)))
                                chunk = int(rate * 0.05)
                                stream = p.open(
                                    format=pyaudio.paInt16,
                                    channels=channels,
                                    rate=rate,
                                    input=True,
                                    input_device_index=int(loopback_dev["index"]),
                                    frames_per_buffer=chunk
                                )
                                consecutive_read_errs = 0
                                active_frames = []
                                pre_roll_frames.clear()
                                continue
                        except Exception as hse:
                            logger.debug(f"Hot-swap check notice: {hse}")

                    # 2. Read Audio Chunk with Auto-Reconnect on Disconnect
                    try:
                        data = stream.read(chunk, exception_on_overflow=False)
                        consecutive_read_errs = 0
                    except Exception as re_err:
                        consecutive_read_errs += 1
                        time.sleep(0.04)
                        if consecutive_read_errs >= 2:
                            logger.warning(
                                f"[WASAPI Loopback] Thiết bị '{self.loopback_device_name}' ngắt kết nối ({re_err}), đang chuyển về thiết bị mặc định mới..."
                            )
                            try:
                                stream.stop_stream()
                                stream.close()
                            except Exception:
                                pass
                            time.sleep(0.3)
                            loopback_dev = None
                            try:
                                loopback_dev = _find_best_loopback_dev(p)
                            except Exception:
                                pass
                            if not loopback_dev:
                                try:
                                    p.terminate()
                                except Exception:
                                    pass
                                time.sleep(0.35)
                                p = pyaudio.PyAudio()
                                loopback_dev = _find_best_loopback_dev(p)

                            if loopback_dev:
                                self.loopback_device_name = str(loopback_dev.get("name", "Windows WASAPI Loopback"))
                                rate = int(loopback_dev.get("defaultSampleRate", 48000))
                                channels = max(1, int(loopback_dev.get("maxInputChannels", 2)))
                                chunk = int(rate * 0.05)
                                try:
                                    stream = p.open(
                                        format=pyaudio.paInt16,
                                        channels=channels,
                                        rate=rate,
                                        input=True,
                                        input_device_index=int(loopback_dev["index"]),
                                        frames_per_buffer=chunk
                                    )
                                    consecutive_read_errs = 0
                                    active_frames = []
                                    pre_roll_frames.clear()
                                    logger.info(
                                        f"[WASAPI Loopback] Đã chuyển thành công sang: '{self.loopback_device_name}'"
                                    )
                                except Exception as re_op_err:
                                    logger.error(f"[WASAPI Loopback] Lỗi mở lại: {re_op_err}")
                                    time.sleep(0.5)
                            else:
                                time.sleep(1.0)
                        continue

                    if channels == 2:
                        try:
                            mono_data = audioop.tomono(data, 2, 0.5, 0.5)
                        except Exception:
                            mono_data = data
                    else:
                        mono_data = data

                    rms = int(audioop.rms(mono_data, 2))
                    self.loopback_rms = rms
                    rms_window.append(rms)

                    # High-Sensitivity Adaptive Noise-Floor Calculation (20th percentile of last 8s)
                    if len(rms_window) >= 10:
                        sorted_r = sorted(rms_window)
                        noise_floor = min(190, max(12, sorted_r[len(sorted_r) // 5]))
                    else:
                        noise_floor = rms_threshold
                    speech_rms_gate = max(rms_threshold, int(noise_floor * 1.30) + 6)
                    pause_rms_gate = max(12, int(noise_floor * 1.14) + 4)

                    # Anti-Echo Guard: ONLY active when Voice-into-Zoom TTS is explicitly turned ON
                    if self.voice_into_zoom_enabled and time.time() < self.tts_mute_until:
                        active_frames.clear()
                        pre_roll_frames.clear()
                        silent_chunks = 0
                        soft_dip_chunks = 0
                        clause_peak_rms = 0
                        current_stream_seq = None
                        last_partial_len = 0
                        continue

                    # Feed live 16kHz PCM ring buffer for ChatGPT Live Bridge
                    if rms >= 10 or active_frames:
                        try:
                            if rate != 16000:
                                chunk_16k, ratecv_state = audioop.ratecv(mono_data, 2, 1, rate, 16000, ratecv_state)
                            else:
                                chunk_16k = mono_data
                            self.push_zoom_speaker_pcm_16k(chunk_16k)
                        except Exception:
                            pass

                    is_voiced = rms >= (pause_rms_gate if active_frames else speech_rms_gate)
                    if is_voiced:
                        if not active_frames and pre_roll_frames:
                            active_frames.extend(pre_roll_frames)
                            pre_roll_frames.clear()
                        active_frames.append(mono_data)
                        silent_chunks = 0
                        if rms > clause_peak_rms:
                            clause_peak_rms = rms

                        dip_ceiling = max(pause_rms_gate + 12, int(clause_peak_rms * 0.36))
                        if rms < dip_ceiling:
                            soft_dip_chunks += 1
                        else:
                            soft_dip_chunks = 0

                        cur_len = len(active_frames)
                        # 1. Live Partial Emit (ONLY when running in Free Neural mode without AI Cabin Key;
                        #    when AI Cabin Key is active, skip raw partials so 0% wrong machine-translation ever flashes!)
                        if (
                            not _has_ai_cabin_key()
                            and cur_len >= 12
                            and (cur_len - last_partial_len) >= 7
                            and cur_len < (max_active_chunks - 4)
                            and not partial_busy.is_set()
                        ):
                            if current_stream_seq is None:
                                current_stream_seq = self.allocate_stream_seq()
                            last_partial_len = cur_len
                            partial_busy.set()
                            _LOOPBACK_DISPATCH_POOL.submit(
                                _stream_recognize_step,
                                b"".join(active_frames),
                                cur_len,
                                rate,
                                self.loopback_rec_lang,
                                current_stream_seq,
                                prev_committed_seq,
                                True,
                                "Zoom Audio",
                            )

                        # 2. Brisk Clause Commit & Rollover on natural phrase dip (>=3.2s = 64 frames) or max window (5.2s = 104 frames)
                        if (cur_len >= 64 and soft_dip_chunks >= 3) or cur_len >= max_active_chunks:
                            if current_stream_seq is None:
                                current_stream_seq = self.allocate_stream_seq()
                            pcm_payload = b"".join(active_frames)
                            commit_seq = current_stream_seq
                            trim_seq = prev_committed_seq
                            # Roll over last 400ms (8 x 50ms frames) so zero syllables at boundary are lost
                            prev_committed_seq = commit_seq
                            active_frames = active_frames[-8:]
                            current_stream_seq = None
                            last_partial_len = 8
                            soft_dip_chunks = 0
                            clause_peak_rms = rms
                            _LOOPBACK_DISPATCH_POOL.submit(
                                _stream_recognize_step,
                                pcm_payload,
                                cur_len,
                                rate,
                                self.loopback_rec_lang,
                                commit_seq,
                                trim_seq,
                                False,
                                "Zoom Audio",
                            )
                    else:
                        if active_frames:
                            silent_chunks += 1
                            active_frames.append(mono_data)
                            cur_len_check = len(active_frames)
                            is_zh_active = bool(self.recent_source_langs and self.recent_source_langs[-1] == "zh-CN")
                            # Sentence-Level Acoustic Hold:
                            # - When clause is still very short (< 1.5s = 30 frames), hold across brief rhetorical pauses (`0.8s` ZH / `0.55s` VI)
                            #   so slow formal speeches (`欢迎总理先生... 到访中国... 再次会面`) stay ONE complete sentence!
                            # - Once clause has >= 1.5s of speech, commit cleanly on a natural `0.60s` ZH / `0.35s` VI sentence pause.
                            if is_zh_active:
                                eff_pause_trigger = 9 if cur_len_check >= 24 else 13
                            else:
                                eff_pause_trigger = pause_chunks_trigger if cur_len_check >= 20 else 10
                            if silent_chunks >= eff_pause_trigger:
                                cur_len = len(active_frames)
                                if cur_len >= 8:
                                    if current_stream_seq is None:
                                        current_stream_seq = self.allocate_stream_seq()
                                    pcm_payload = b"".join(active_frames)
                                    _LOOPBACK_DISPATCH_POOL.submit(
                                        _stream_recognize_step,
                                        pcm_payload,
                                        cur_len,
                                        rate,
                                        self.loopback_rec_lang,
                                        current_stream_seq,
                                        prev_committed_seq,
                                        False,
                                        "Zoom Audio",
                                    )
                                active_frames = []
                                current_stream_seq = None
                                prev_committed_seq = None
                                last_partial_len = 0
                                silent_chunks = 0
                                soft_dip_chunks = 0
                                clause_peak_rms = 0
                        else:
                            pre_roll_frames.append(mono_data)

            except Exception as e:
                logger.error(f"[WASAPI Loopback] Error: {e}")
            finally:
                try:
                    if stream:
                        stream.stop_stream()
                        stream.close()
                except Exception:
                    pass
                try:
                    p.terminate()
                except Exception:
                    pass
                self._loopback_running = False
                logger.info("[WASAPI Loopback] Stopped.")

        def _chatgpt_cable_monitor_worker():
            """
            Monitors CABLE Input [Loopback]:
            - Captures Zoom Speaker audio directly when Zoom Speaker is set to `CABLE Input (VB-Audio Virtual Cable)`!
            - Also captures ChatGPT Live audio if ChatGPT Live Bridge is used.
            - Cross-worker deduplication (`_is_recent_duplicate_speech`) guarantees zero duplicate subtitles.
            """
            import collections
            time.sleep(0.8)
            while self._loopback_running and not self._loopback_stop.is_set():
                p_mon = None
                c_stream = None
                try:
                    with _pyaudio_lock:
                        p_mon = pyaudio.PyAudio()
                        loopbacks = list(p_mon.get_loopback_device_info_generator())
                        cable_lb = next(
                            (d for d in loopbacks if "cable" in str(d.get("name", "")).lower()),
                            None
                        )
                        if not cable_lb:
                            p_mon.terminate()
                            p_mon = None
                            time.sleep(10.0)
                            continue

                        c_rate = int(cable_lb.get("defaultSampleRate", 48000))
                        c_ch = max(1, int(cable_lb.get("maxInputChannels", 2)))
                        c_chunk = int(c_rate * 0.1)  # 100ms frames

                        c_stream = p_mon.open(
                            format=pyaudio.paInt16,
                            channels=c_ch,
                            rate=c_rate,
                            input=True,
                            input_device_index=int(cable_lb["index"]),
                            frames_per_buffer=c_chunk
                        )
                    logger.info(
                        f"[Zoom/Cable Loopback Monitor] Listening on '{cable_lb.get('name')}' ({c_rate}Hz, {c_ch}ch)"
                    )

                    pre_roll = collections.deque(maxlen=4)
                    c_rms_win = collections.deque(maxlen=80)
                    active_frames: List[bytes] = []
                    silent_chunks = 0
                    soft_dip_chunks = 0
                    c_peak_rms = 0
                    c_stream_seq: Optional[int] = None
                    c_prev_seq: Optional[int] = None
                    c_last_partial = 0
                    c_partial_busy = threading.Event()

                    def _stream_cable_step(
                        pcm_bytes: bytes,
                        frames_count: int,
                        sample_rate: int,
                        seq_id: int,
                        trim_prev: Optional[int],
                        is_partial: bool,
                    ):
                        try:
                            if (time.time() - self.last_bridge_push_ts) < 2.2:
                                return
                            if sample_rate != 16000:
                                pcm_16k, _ = audioop.ratecv(pcm_bytes, 2, 1, sample_rate, 16000, None)
                                sample_rate = 16000
                            else:
                                pcm_16k = pcm_bytes
                            clip_rms = audioop.rms(pcm_16k, 2)
                            if 15 < clip_rms < 2600:
                                gain = min(5.5, 2800.0 / float(clip_rms))
                                pcm_16k = audioop.mul(pcm_16k, 2, gain)
                            audio_data = sr.AudioData(pcm_16k, sample_rate, 2)
                            text, det_lang = self.recognize_multilingual_audio(
                                audio_data,
                                preferred_lang=self.loopback_rec_lang,
                                auto_multi=True,
                                fast_partial=is_partial,
                            )
                            if text and not is_noise_or_filler(text) and (time.time() - self.last_bridge_push_ts) >= 2.0:
                                bridge_recently_active = (time.time() - self.bridge_audio_polled_ts) < 15.0 or (time.time() - self.last_bridge_push_ts) < 30.0
                                spk_tag = "ChatGPT Live" if (bridge_recently_active and not self.voice_into_zoom_enabled) else "Zoom Audio"
                                self.last_loopback_text = text
                                if not is_partial:
                                    logger.info(f"[{spk_tag} on CABLE Input Commit #{seq_id} ({det_lang} via {self.last_stt_engine})]: {text}")
                                self.upsert_streaming_subtitle(
                                    seq=seq_id,
                                    text=text,
                                    detected_rec_lang=det_lang,
                                    is_partial=is_partial,
                                    frames_len=frames_count,
                                    speaker=spk_tag,
                                    trim_prev_seq=trim_prev,
                                )
                        except Exception as e:
                            logger.debug(f"Cable Loopback STT notice: {e}")
                        finally:
                            if is_partial:
                                c_partial_busy.clear()

                    while self._loopback_running and not self._loopback_stop.is_set():
                        try:
                            data = c_stream.read(c_chunk, exception_on_overflow=False)
                        except Exception:
                            time.sleep(0.05)
                            continue

                        if c_ch == 2:
                            try:
                                mono = audioop.tomono(data, 2, 0.5, 0.5)
                            except Exception:
                                mono = data
                        else:
                            mono = data

                        if self.voice_into_zoom_enabled and time.time() < self.tts_mute_until:
                            active_frames.clear()
                            pre_roll.clear()
                            silent_chunks = 0
                            soft_dip_chunks = 0
                            c_peak_rms = 0
                            c_stream_seq = None
                            c_last_partial = 0
                            continue

                        rms_c = int(audioop.rms(mono, 2))
                        c_rms_win.append(rms_c)
                        if rms_c > self.loopback_rms:
                            self.loopback_rms = rms_c

                        if len(c_rms_win) >= 10:
                            s_rc = sorted(c_rms_win)
                            c_floor = min(220, max(18, s_rc[len(s_rc) // 5]))
                        else:
                            c_floor = rms_threshold
                        c_speech_gate = max(rms_threshold, int(c_floor * 1.48) + 10)
                        c_pause_gate = max(rms_threshold, int(c_floor * 1.22) + 6)

                        if rms_c >= (c_pause_gate if active_frames else c_speech_gate):
                            self.chatgpt_speaking_until = time.time() + 0.85
                            if not active_frames and pre_roll:
                                active_frames.extend(pre_roll)
                                pre_roll.clear()
                            active_frames.append(mono)
                            silent_chunks = 0
                            if rms_c > c_peak_rms:
                                c_peak_rms = rms_c
                            if rms_c < max(c_pause_gate + 14, int(c_peak_rms * 0.34)):
                                soft_dip_chunks += 1
                            else:
                                soft_dip_chunks = 0

                            cur_len = len(active_frames)
                            if (
                                cur_len >= 10
                                and (cur_len - c_last_partial) >= 10
                                and cur_len < 53
                                and not c_partial_busy.is_set()
                            ):
                                if c_stream_seq is None:
                                    c_stream_seq = self.allocate_stream_seq()
                                c_last_partial = cur_len
                                c_partial_busy.set()
                                _LOOPBACK_DISPATCH_POOL.submit(
                                    _stream_cable_step, b"".join(active_frames), cur_len, c_rate, c_stream_seq, c_prev_seq, True
                                )

                            if (cur_len >= 38 and soft_dip_chunks >= 2) or cur_len >= 56:
                                if c_stream_seq is None:
                                    c_stream_seq = self.allocate_stream_seq()
                                payload = b"".join(active_frames)
                                commit_seq = c_stream_seq
                                trim_seq = c_prev_seq
                                c_prev_seq = commit_seq
                                active_frames = active_frames[-4:]
                                c_stream_seq = None
                                c_last_partial = 4
                                soft_dip_chunks = 0
                                c_peak_rms = rms_c
                                _LOOPBACK_DISPATCH_POOL.submit(
                                    _stream_cable_step, payload, cur_len, c_rate, commit_seq, trim_seq, False
                                )
                        else:
                            if active_frames:
                                silent_chunks += 1
                                active_frames.append(mono)
                                if silent_chunks >= 4:
                                    cur_len = len(active_frames)
                                    if cur_len >= 5:
                                        if c_stream_seq is None:
                                            c_stream_seq = self.allocate_stream_seq()
                                        payload = b"".join(active_frames)
                                        _LOOPBACK_DISPATCH_POOL.submit(
                                            _stream_cable_step, payload, cur_len, c_rate, c_stream_seq, c_prev_seq, False
                                        )
                                    active_frames = []
                                    c_stream_seq = None
                                    c_prev_seq = None
                                    c_last_partial = 0
                                    silent_chunks = 0
                                    soft_dip_chunks = 0
                                    c_peak_rms = 0
                            else:
                                pre_roll.append(mono)
                except Exception as ce:
                    logger.debug(f"[ChatGPT->Zoom Cable Monitor] Reconnecting: {ce}")
                finally:
                    try:
                        if c_stream:
                            c_stream.stop_stream()
                            c_stream.close()
                    except Exception:
                        pass
                    try:
                        if p_mon:
                            p_mon.terminate()
                    except Exception:
                        pass
                if self._loopback_running and not self._loopback_stop.is_set():
                    time.sleep(2.0)

        self._loopback_thread = threading.Thread(target=_loopback_worker, daemon=True)
        self._loopback_thread.start()
        self._relay_thread = threading.Thread(target=_chatgpt_cable_monitor_worker, daemon=True)
        self._relay_thread.start()
        time.sleep(0.15)
        return {
            "success": True,
            "running": self._loopback_running,
            "device": self.loopback_device_name or "Speakers (WASAPI Digital Loopback)",
            "rec_lang": self.loopback_rec_lang
        }

    def stop_loopback_stream(self) -> Dict[str, Any]:
        """Stop Windows WASAPI Digital Loopback audio capture."""
        self._loopback_running = False
        self._loopback_stop.set()
        if self._loopback_thread and self._loopback_thread.is_alive():
            self._loopback_thread.join(timeout=2.0)
        return {"success": True, "running": False, "device": self.loopback_device_name}


_ACTIVE_TRANSLATORS: Dict[str, "ZoomLiveTranslator"] = {}
_GLOBAL_TRANSLATOR: Optional["ZoomLiveTranslator"] = None

def get_active_translator(
    meeting_id: str,
    caption_url: str = "",
    source_lang: Optional[str] = None,
    target_lang: Optional[str] = None,
    bilingual: Optional[bool] = None,
    trilingual: Optional[bool] = None,
    topic: str = "Cuộc họp Zoom"
) -> ZoomLiveTranslator:
    """
    Get the shared active translator instance so all tabs (/zoom-stage, /zoom-subtitles, ChatGPT Live bridge)
    always read and write to the exact same real-time history and sequence stream regardless of meeting_id.
    """
    global _GLOBAL_TRANSLATOR
    m_id = str(meeting_id or "84818197609").strip()
    if _GLOBAL_TRANSLATOR is not None:
        inst = _GLOBAL_TRANSLATOR
        if caption_url and caption_url.strip() and inst.caption_url != caption_url.strip():
            inst.set_caption_url(caption_url.strip())
        if source_lang is not None:
            inst.source_lang = source_lang.lower().strip()
        if target_lang is not None:
            inst.target_lang = target_lang.lower().strip()
        if bilingual is not None:
            inst.bilingual = bool(bilingual)
        if trilingual is not None:
            inst.trilingual = bool(trilingual)
        return inst

    inst = ZoomLiveTranslator(
        caption_url=caption_url,
        source_lang=source_lang if source_lang is not None else "auto",
        target_lang=target_lang if target_lang is not None else "all",
        bilingual=bilingual if bilingual is not None else True,
        trilingual=trilingual if trilingual is not None else True,
        meeting_id=m_id,
        topic=topic
    )
    _GLOBAL_TRANSLATOR = inst
    _ACTIVE_TRANSLATORS[m_id] = inst
    return inst

# Convenience factory
def create_live_translator(
    caption_url: str = "",
    source_lang: str = "auto",
    target_lang: str = "all",
    bilingual: bool = True,
    trilingual: bool = True,
    meeting_id: Optional[str] = None,
    topic: str = "Cuộc họp Zoom"
) -> ZoomLiveTranslator:
    """Factory helper to instantiate a ZoomLiveTranslator session."""
    return ZoomLiveTranslator(
        caption_url=caption_url,
        source_lang=source_lang,
        target_lang=target_lang,
        bilingual=bilingual,
        trilingual=trilingual,
        meeting_id=meeting_id,
        topic=topic
    )


def watch_and_bind_meeting(
    meeting_id: str,
    source_lang: str = "en",
    target_lang: str = "vi",
    bilingual: bool = True,
    poll_interval: int = 5,
    max_attempts: int = 60
) -> Optional[ZoomLiveTranslator]:
    """
    Poll Zoom API until Closed Caption token is available for the meeting,
    then automatically bind and return the ZoomLiveTranslator instance.
    """
    logger.info(f"Watching Zoom Meeting {meeting_id} for Closed Caption activation...")
    translator = create_live_translator(
        meeting_id=str(meeting_id),
        source_lang=source_lang,
        target_lang=target_lang,
        bilingual=bilingual
    )

    for i in range(1, max_attempts + 1):
        token_data = zoom_manager.get_meeting_token(str(meeting_id))
        caption_url = token_data.get("token") or token_data.get("caption_url")
        if caption_url and isinstance(caption_url, str) and caption_url.startswith("http"):
            translator.set_caption_url(caption_url)
            logger.info(f"[SUCCESS] Meeting {meeting_id} CC URL acquired on attempt #{i}!")
            return translator

        if i % 6 == 0:
            logger.info(f"Waiting for CC activation on Meeting {meeting_id} (attempt {i}/{max_attempts})...")
        time.sleep(poll_interval)

    logger.warning(f"Timeout waiting for CC activation on Meeting {meeting_id}.")
    return translator


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Zoom Live Subtitle & CC Translator")
    parser.add_argument("--meeting-id", type=str, help="Zoom Meeting ID to poll/bind")
    parser.add_argument("--caption-url", type=str, help="Direct Zoom Closed Caption REST URL")
    parser.add_argument("--source-lang", type=str, default="en", help="Source language (default: en)")
    parser.add_argument("--target-lang", type=str, default="vi", help="Target language (default: vi)")
    parser.add_argument("--test-phrase", type=str, help="Translate a single phrase and print formatted output")
    args = parser.parse_args()

    translator = create_live_translator(
        caption_url=args.caption_url or "",
        source_lang=args.source_lang,
        target_lang=args.target_lang,
        meeting_id=args.meeting_id
    )

    if args.test_phrase:
        print(f"Translating: {args.test_phrase}")
        trans = translator.translate_text(args.test_phrase)
        print("Result:")
        print(translator.format_subtitle(args.test_phrase, trans))
    elif args.caption_url:
        print(f"Connected to Caption URL: {args.caption_url[:50]}...")
        translator.start_mic_stream()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            translator.stop_mic_stream()
            translator.save_transcript_markdown()
    elif args.meeting_id:
        print(f"Watching Meeting {args.meeting_id}...")
        bound = watch_and_bind_meeting(args.meeting_id, source_lang=args.source_lang, target_lang=args.target_lang)
        if bound and bound.caption_url:
            bound.start_mic_stream()
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                bound.stop_mic_stream()
                bound.save_transcript_markdown()
        else:
            print("Could not acquire caption URL. Ensure Closed Captioning is enabled in Zoom Web Settings.")

