"""
Module tích hợp xAI Grok (Grok-4.7 / Grok-4.20 Fast / Grok Live X & Web Search / Grok Imagine 2.0)
Bổ sung sức mạnh Săn Trend Thời Gian Thực (X/Twitter & Web) và Biên Tập Content Sắc Bén cho Nova Agent.
Tuyệt đối KHÔNG thay thế bộ não điều hành chính của Nova, chỉ đóng vai trò Động Cơ Phụ Trợ (Co-Processor).
"""

import argparse
import json
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from publishing_safety import editorial_job, editorial_post, admit_editorial, editorial_scope

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT_DIR / ".env"
SETTINGS_FILE = ROOT_DIR / "server" / "settings.json"

XAI_BASE_URL = "https://api.x.ai/v1"
DEFAULT_FAST_MODEL = "grok-4.20-0309-non-reasoning"
DEFAULT_REASONING_MODEL = "grok-4.7"
DEFAULT_MULTI_AGENT_MODEL = "grok-4.20-multi-agent-0309"
DEFAULT_IMAGE_MODEL = "grok-imagine-image-2.0"

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_FAST_MODEL = "deepseek-flash"
DEFAULT_DEEPSEEK_REASONING_MODEL = "deepseek-v4-pro"


def get_xai_api_key() -> str:
    """Đọc xAI API Key từ biến môi trường, tệp .env hoặc server/settings.json."""
    env_key = os.environ.get("XAI_API_KEY", "").strip()
    if env_key:
        return env_key

    if ENV_FILE.exists():
        try:
            for line in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if line.startswith("XAI_API_KEY="):
                    val = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
        except Exception:
            pass

    if SETTINGS_FILE.exists():
        try:
            try:
                from server import config as _cfg
                data = _cfg.read_settings()
            except Exception:
                import config as _cfg
                data = _cfg.read_settings()
            model_cfg = data.get("model", {})
            if model_cfg.get("xai_api_key"):
                return str(model_cfg["xai_api_key"]).strip()
            if "api.x.ai" in str(model_cfg.get("openai_compat_base", "")):
                return str(model_cfg.get("openai_compat_key", "")).strip()
        except Exception:
            try:
                data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                model_cfg = data.get("model", {})
                k = str(model_cfg.get("xai_api_key") or model_cfg.get("openai_compat_key") or "").strip()
                if k and not k.startswith("enc:"):
                    return k
            except Exception:
                pass

    return ""


def get_deepseek_api_key() -> str:
    """Đọc DeepSeek API Key từ biến môi trường, tệp .env hoặc server/settings.json."""
    env_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if env_key:
        return env_key

    if ENV_FILE.exists():
        try:
            for line in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if line.startswith("DEEPSEEK_API_KEY="):
                    val = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
        except Exception:
            pass

    if SETTINGS_FILE.exists():
        try:
            try:
                from server import config as _cfg
                data = _cfg.read_settings()
            except Exception:
                import config as _cfg
                data = _cfg.read_settings()
            model_cfg = data.get("model", {})
            k = model_cfg.get("deepseek_api_key")
            if k:
                return str(k).strip()
        except Exception:
            try:
                data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                model_cfg = data.get("model", {})
                k = str(model_cfg.get("deepseek_api_key") or "").strip()
                if k and not k.startswith("enc:"):
                    return k
            except Exception:
                pass

    return ""


def _compress_raw_image_bytes(raw: bytes) -> Optional[str]:
    import base64
    import io
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGB")
            im.thumbnail((768, 768), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=76)
            return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"
    except Exception:
        return None


def _encode_image_for_grok(img_ref: str) -> Optional[str]:
    """Chuyển đổi đường dẫn ảnh local hoặc URL ảnh Facebook Messenger thành data URI base64 gọn nhẹ (~40KB) cho Grok Vision."""
    import base64
    s = str(img_ref or "").strip()
    if not s:
        return None
    if s.startswith("data:image/"):
        return s
    try:
        p = Path(s)
        if p.exists() and p.is_file():
            raw = p.read_bytes()
            comp = _compress_raw_image_bytes(raw)
            if comp:
                return comp
            mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    except Exception:
        pass
    if s.startswith(("http://", "https://")):
        try:
            with httpx.Client(timeout=15, follow_redirects=True, trust_env=False) as c:
                r = c.get(s)
                if r.status_code == 200 and len(r.content) > 256:
                    comp = _compress_raw_image_bytes(r.content)
                    if comp:
                        return comp
                    ct = (r.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
                    if not ct.startswith("image/"):
                        ct = "image/jpeg"
                    return f"data:{ct};base64,{base64.b64encode(r.content).decode('ascii')}"
        except Exception:
            pass
        return s
    return None


@editorial_job
def call_grok_chat(
    prompt: str,
    system_prompt: str = "",
    model: str = DEFAULT_FAST_MODEL,
    temperature: float = 0.5,
    max_tokens: int = 900,
    timeout: int = 35,
    history: Optional[List[Dict[str, str]]] = None,
    image_urls: Optional[List[str]] = None,
) -> str:
    """Gọi xAI Grok Chat Completions (mặc định dùng grok-4.20-0309-non-reasoning phản hồi tức thì 1-2s,
    tự động fallback sang grok-4.7 nếu cần). Hỗ trợ truyền history đa lượt (multi-turn) và Vision (image_urls)."""
    api_key = get_xai_api_key()
    if not api_key:
        return ""

    messages: List[Dict[str, Any]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if history:
        for h in history:
            r = str(h.get("role") or "").strip()
            c = str(h.get("content") or "").strip()
            if r in ("user", "assistant") and c:
                messages.append({"role": r, "content": c})

    valid_imgs: List[str] = []
    if image_urls:
        for u in image_urls[:4]:
            enc = _encode_image_for_grok(u)
            if enc:
                valid_imgs.append(enc)

    if valid_imgs:
        user_content: List[Dict[str, Any]] = [{"type": "text", "text": prompt or "Hãy xem hình ảnh đính kèm."}]
        for enc_u in valid_imgs:
            user_content.append({"type": "image_url", "image_url": {"url": enc_u}})
        messages.append({"role": "user", "content": user_content})
    else:
        messages.append({"role": "user", "content": prompt})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    candidates = [model]
    if model != DEFAULT_FAST_MODEL:
        candidates.append(DEFAULT_FAST_MODEL)
    if DEFAULT_REASONING_MODEL not in candidates:
        candidates.append(DEFAULT_REASONING_MODEL)

    global _XAI_SKIP_UNTIL, _LAST_XAI_KEY
    import time as _time

    if api_key != globals().get("_LAST_XAI_KEY", ""):
        _LAST_XAI_KEY = api_key
        _XAI_SKIP_UNTIL = 0.0
        _save_llm_cooldown_state()

    if _time.time() >= globals().get("_XAI_SKIP_UNTIL", 0.0):
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            for cand_model in candidates:
                try:
                    payload: Dict[str, Any] = {
                        "model": cand_model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    }
                    resp = editorial_post(client,"xai",api_key,f"{XAI_BASE_URL}/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices") or []
                        if choices:
                            content = (choices[0].get("message", {}).get("content") or "").strip()
                            if content:
                                if _XAI_SKIP_UNTIL != 0.0:
                                    _XAI_SKIP_UNTIL = 0.0
                                    _save_llm_cooldown_state()
                                return content
                    elif resp.status_code in (402, 403, 429) and not resp.headers.get("X-Nova-Local-Budget"):
                        # Lỗi 402/403 (hết tín dụng / chạm trần chi tiêu tháng) nghỉ 60 phút tránh thử lại vô ích; 429 nghỉ 3 phút
                        _XAI_SKIP_UNTIL = _time.time() + (3600 if resp.status_code in (402, 403) else 180)
                        _save_llm_cooldown_state()
                        break
                except Exception as e:
                    print(f"[grok_engine call_grok_chat {cand_model}] {e}", file=sys.stderr)

    # Ưu tiên Tier-1.5: DeepSeek API (tốc độ cao 1-2s, chi phí siêu rẻ, bảo toàn 100% quota ChatGPT OAuth & Antigravity)
    is_reasoning_call = (model == DEFAULT_REASONING_MODEL)
    ds_res = _call_deepseek_fallback(
        prompt=prompt,
        system_prompt=system_prompt,
        history=history,
        valid_imgs=valid_imgs,
        image_urls=image_urls,
        timeout=timeout,
        temperature=temperature,
        max_tokens=max_tokens,
        enable_thinking=is_reasoning_call,
    )
    if ds_res:
        return ds_res

    return _call_chatgpt_oauth_fallback(
        prompt=prompt,
        system_prompt=system_prompt,
        history=history,
        valid_imgs=valid_imgs,
        image_urls=image_urls,
        timeout=timeout,
        reasoning_effort="medium" if model == DEFAULT_REASONING_MODEL else None,
    )


@editorial_job
def call_reasoning_chat(
    prompt: str,
    system_prompt: str = "",
    reasoning_effort: str = "medium",
    temperature: float = 0.2,
    max_tokens: int = 1200,
    timeout: int = 40,
    history: Optional[List[Dict[str, str]]] = None,
    image_urls: Optional[List[str]] = None,
) -> str:
    """
    Gọi trực tiếp Model AI Suy Luận (Reasoning Model: DeepSeek Reasoning / GPT-5.6-sol Reasoning / Grok-4.7 Reasoning)
    với cơ chế suy luận ngữ cảnh chuyên sâu (Chain-of-Thought) để phân tích toàn bộ lịch sử hội thoại,
    trạng thái đơn hàng và ra quyết định chính xác.
    """
    valid_imgs: List[str] = []
    if image_urls:
        for u in image_urls[:4]:
            enc = _encode_image_for_grok(u)
            if enc:
                valid_imgs.append(enc)

    # Nếu chỉ xử lý văn bản (không có ảnh), ưu tiên DeepSeek API trước để phản hồi 1-2s và giữ dành quota ChatGPT OAuth cho Vision
    if not valid_imgs:
        ds_out = _call_deepseek_fallback(
            prompt=prompt,
            system_prompt=system_prompt,
            history=history,
            timeout=timeout,
            temperature=temperature,
            max_tokens=max_tokens,
            enable_thinking=True,
        )
        if ds_out:
            return ds_out

    # Gọi GPT-5.6-sol ở chế độ Reasoning (suy luận sâu & hỗ trợ Vision đọc hiểu hình ảnh 100%)
    out = _call_chatgpt_oauth_fallback(
        prompt=prompt,
        system_prompt=system_prompt,
        history=history,
        valid_imgs=valid_imgs,
        image_urls=image_urls,
        timeout=timeout,
        reasoning_effort=reasoning_effort or "medium",
    )
    if out:
        return out

    return call_grok_chat(
        prompt=prompt,
        system_prompt=system_prompt,
        model=DEFAULT_REASONING_MODEL,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        history=history,
        image_urls=image_urls,
    )


_XAI_SKIP_UNTIL: float = 0.0
_OAUTH_SKIP_UNTIL: float = 0.0
_DEEPSEEK_SKIP_UNTIL: float = 0.0
_AGY_SKIP_UNTIL: float = 0.0
_COOLDOWN_CACHE_FILE = Path(os.environ.get("TEMP", "/tmp")) / "nova_llm_cooldown.json"


def _load_llm_cooldown_state() -> None:
    global _XAI_SKIP_UNTIL, _OAUTH_SKIP_UNTIL, _DEEPSEEK_SKIP_UNTIL
    try:
        if _COOLDOWN_CACHE_FILE.is_file():
            data = json.loads(_COOLDOWN_CACHE_FILE.read_text(encoding="utf-8"))
            _XAI_SKIP_UNTIL = max(_XAI_SKIP_UNTIL, float(data.get("xai_skip_until", 0.0)))
            _OAUTH_SKIP_UNTIL = max(_OAUTH_SKIP_UNTIL, float(data.get("oauth_skip_until", 0.0)))
            _DEEPSEEK_SKIP_UNTIL = max(_DEEPSEEK_SKIP_UNTIL, float(data.get("deepseek_skip_until", 0.0)))
    except Exception:
        pass


def _save_llm_cooldown_state() -> None:
    try:
        _COOLDOWN_CACHE_FILE.write_text(
            json.dumps({
                "xai_skip_until": _XAI_SKIP_UNTIL,
                "oauth_skip_until": _OAUTH_SKIP_UNTIL,
                "deepseek_skip_until": _DEEPSEEK_SKIP_UNTIL,
            }),
            encoding="utf-8",
        )
    except Exception:
        pass


_load_llm_cooldown_state()
_AGY_SEMAPHORE = threading.Semaphore(2)  # Giới hạn tối đa 2 tác vụ agy.exe đồng thời chống nghẽn socket Windows


def reset_xai_cooldown() -> None:
    """Xóa bỏ ngay lập tức trạng thái chờ cooldown để nạp và kích hoạt lại xAI Grok API tức thì."""
    global _XAI_SKIP_UNTIL
    _XAI_SKIP_UNTIL = 0.0
    _save_llm_cooldown_state()


def reset_deepseek_cooldown() -> None:
    """Xóa bỏ ngay lập tức trạng thái chờ cooldown của DeepSeek API."""
    global _DEEPSEEK_SKIP_UNTIL
    _DEEPSEEK_SKIP_UNTIL = 0.0
    _save_llm_cooldown_state()


def _call_antigravity_cli_fallback(
    prompt: str,
    system_prompt: str = "",
    timeout: int = 35,
    image_urls: Optional[List[str]] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Tier-3 Fallback tự động sang Antigravity CLI (linh hoạt Flash/Argon) khi cả xAI và ChatGPT OAuth đều chạm trần 429."""
    import hashlib
    import os
    import shutil
    import subprocess
    import tempfile

    try:
        sys_dir = str(Path(__file__).resolve().parent)
        if sys_dir not in sys.path:
            sys.path.insert(0, sys_dir)
        import antigravity_cli

        agy_bin = antigravity_cli.find_antigravity_cli()
        if not agy_bin:
            return ""

        local_img_paths: List[Path] = []
        extra_dirs: List[str] = []
        if image_urls:
            tmp_dir = Path(tempfile.gettempdir())
            for u in image_urls[:4]:
                s = str(u or "").strip()
                if not s:
                    continue
                if s.startswith(("http://", "https://")):
                    try:
                        h_img = hashlib.md5(s.encode("utf-8", errors="ignore")).hexdigest()[:12]
                        dl_p = tmp_dir / f"agy_vision_{h_img}.jpg"
                        if not (dl_p.exists() and dl_p.stat().st_size > 512):
                            with httpx.Client(timeout=15, follow_redirects=True, trust_env=False) as hc:
                                r_img = hc.get(s)
                                if r_img.status_code == 200 and len(r_img.content) > 512:
                                    dl_p.write_bytes(r_img.content)
                        if dl_p.exists() and dl_p.stat().st_size > 512:
                            local_img_paths.append(dl_p.resolve())
                            p_dir = str(dl_p.resolve().parent)
                            if p_dir not in extra_dirs:
                                extra_dirs.append(p_dir)
                    except Exception:
                        pass
                elif not s.startswith("data:"):
                    p = Path(s)
                    if p.exists() and p.is_file():
                        try:
                            tmp_p = tmp_dir / f"agy_vision_{p.name}"
                            shutil.copy2(str(p), str(tmp_p))
                            local_img_paths.append(tmp_p.resolve())
                            p_dir = str(tmp_dir.resolve())
                            if p_dir not in extra_dirs:
                                extra_dirs.append(p_dir)
                        except Exception:
                            local_img_paths.append(p.resolve())
                            p_dir = str(p.resolve().parent)
                            if p_dir not in extra_dirs:
                                extra_dirs.append(p_dir)

        img_directive = ""
        if local_img_paths:
            joined_paths = ", ".join(f'"{str(p)}"' for p in local_img_paths)
            img_directive = f"\n\n[BẮT BUỘC: Hãy gọi ngay công cụ read_file để xem trực tiếp file ảnh tại đường dẫn {joined_paths} trước khi trả lời.]"

        hist_block = ""
        if history:
            h_lines = ["=== LỊCH SỬ HỘI THOẠI GẦN ĐÂY ==="]
            for h in history[-8:]:
                r = str(h.get("role") or "").strip()
                c = str(h.get("content") or "").strip()
                if r in ("user", "assistant") and c:
                    role_label = "Người dùng/Sếp" if r == "user" else "Trợ lý AI"
                    h_lines.append(f"[{role_label}]: {c[:900]}")
            h_lines.append("=================================\n")
            hist_block = "\n".join(h_lines) + "\n"

        full_prompt = (
            f"{system_prompt.strip()}\n\n{hist_block}{prompt.strip()}{img_directive}\n\n"
            "CHỈ XUẤT RA TRỰC TIẾP KẾT QUẢ CUỐI CÙNG, TUYỆT ĐỐI KHÔNG GIẢI THÍCH THỪA."
            if system_prompt and system_prompt.strip()
            else f"{hist_block}{prompt.strip()}{img_directive}\n\nCHỈ XUẤT RA TRỰC TIẾP KẾT QUẢ CUỐI CÙNG, TUYỆT ĐỐI KHÔNG GIẢI THÍCH THỪA."
        )
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        eff_timeout = max(22, min(timeout, 30)) if local_img_paths else max(18, min(timeout, 25))

        global _AGY_SKIP_UNTIL
        import time as _time
        if _time.time() < globals().get("_AGY_SKIP_UNTIL", 0.0):
            return ""

        # Điều phối linh hoạt model Antigravity theo tài nguyên live
        best_cand = antigravity_cli.get_best_available_model()
        model_candidates = [best_cand]
        if "flash" in best_cand:
            model_candidates.append("gemini-3.8-flash-medium")
        else:
            model_candidates.append("gemini-3.8-flash-high")

        # Kiểm soát đồng thời: tối đa 2 lệnh agy.exe cùng lúc để chống nghẽn socket và WinError 64/121
        acquired = _AGY_SEMAPHORE.acquire(timeout=min(eff_timeout, 10))
        if not acquired:
            print("[grok_engine agy_fallback] Hàng đợi agy đang bận, chuyển sang tầng dự phòng tiếp theo", file=sys.stderr)
            return ""

        try:
            for cand_m in model_candidates:
                try:
                    cmd = [agy_bin, "--model", cand_m, "--output-format", "text", "--dangerously-skip-permissions"]
                    for d in extra_dirs:
                        cmd.extend(["--add-dir", d])
                    cmd.extend(["-p", full_prompt])
                    if not admit_editorial("antigravity","default"):return ""
                    r = subprocess.run(
                        cmd,
                        cwd=tempfile.gettempdir(),
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=eff_timeout,
                        creationflags=creationflags,
                    )
                    if r.returncode == 0 and (r.stdout or "").strip():
                        out_txt = (r.stdout or "").strip()
                        if out_txt and not is_llm_refusal_or_meta_leak(out_txt):
                            _AGY_SKIP_UNTIL = 0.0
                            return out_txt
                except subprocess.TimeoutExpired as te:
                    print(f"[grok_engine agy_fallback {cand_m}] {te}", file=sys.stderr)
                    _AGY_SKIP_UNTIL = _time.time() + 300
                    break
                except Exception as ae:
                    print(f"[grok_engine agy_fallback {cand_m}] {ae}", file=sys.stderr)
        finally:
            _AGY_SEMAPHORE.release()
    except Exception as e:
        print(f"[grok_engine agy_fallback_init] {e}", file=sys.stderr)
    return ""


def _call_ollama_local_fallback(
    prompt: str,
    system_prompt: str = "",
    timeout: int = 35,
) -> str:
    """Tier-4 Lưới an toàn cuối cùng: Tự động gọi Ollama Local (qwen2.5:3b) trên GPU GTX 1650 (100% offline, 0đ)."""
    try:
        url = "http://127.0.0.1:11434/api/chat"
        messages = []
        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt.strip()})
        messages.append({"role": "user", "content": prompt.strip()})
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            resp = editorial_post(client,"ollama","local",
                url,
                json={
                    "model": "qwen2.5:3b",
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": 0.3},
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                content = (data.get("message", {}).get("content") or "").strip()
                if content and not is_llm_refusal_or_meta_leak(content):
                    return content
    except Exception as e:
        print(f"[grok_engine ollama_fallback] {e}", file=sys.stderr)
    return ""


def _call_deepseek_fallback(
    prompt: str,
    system_prompt: str = "",
    history: Optional[List[Dict[str, str]]] = None,
    valid_imgs: Optional[List[str]] = None,
    image_urls: Optional[List[str]] = None,
    timeout: int = 35,
    temperature: float = 0.7,
    max_tokens: int = 1500,
    enable_thinking: bool = False,
    model: Optional[str] = None,
) -> str:
    """
    Tier-1.5 Fallback tự động sang DeepSeek API (deepseek-flash / deepseek-v4-pro) khi xAI Grok chạm hạn mức 402/429.
    Tốc độ phản hồi cực nhanh (1-2s), chi phí siêu rẻ, hỗ trợ Vision và tiếng Việt bản ngữ sắc sảo.
    Bảo toàn 100% quota ChatGPT Plus/Team và Antigravity CLI cho công việc chính của người dùng.
    """
    api_key = get_deepseek_api_key()
    if not api_key:
        return ""

    global _DEEPSEEK_SKIP_UNTIL
    import time as _time

    if _time.time() < globals().get("_DEEPSEEK_SKIP_UNTIL", 0.0):
        return ""

    messages: List[Dict[str, Any]] = []
    sys_instruction = system_prompt.strip() if system_prompt else "Bạn là Tổng Biên tập nội dung tiếng Việt sắc sảo, chuẩn chính tả 100%."
    messages.append({"role": "system", "content": sys_instruction})

    if history:
        for h in history:
            r = str(h.get("role") or "").strip()
            c = str(h.get("content") or "").strip()
            if r in ("user", "assistant") and c:
                messages.append({"role": r, "content": c})

    all_valid_imgs = list(valid_imgs or [])
    if not all_valid_imgs and image_urls:
        for u in image_urls[:4]:
            enc = _encode_image_for_grok(u)
            if enc:
                all_valid_imgs.append(enc)

    if all_valid_imgs:
        # API chuẩn của DeepSeek (chat/completions) chỉ xử lý văn bản, không nhận khối image_url -> nhường ngay cho ChatGPT OAuth Vision
        return ""
    messages.append({"role": "user", "content": prompt})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    target_model = model or (DEFAULT_DEEPSEEK_REASONING_MODEL if enable_thinking else DEFAULT_DEEPSEEK_FAST_MODEL)
    candidates = [target_model]
    if DEFAULT_DEEPSEEK_FAST_MODEL not in candidates:
        candidates.append(DEFAULT_DEEPSEEK_FAST_MODEL)

    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            for cand_m in candidates:
                try:
                    payload: Dict[str, Any] = {
                        "model": cand_m,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    }
                    if not enable_thinking:
                        payload["thinking"] = {"type": "disabled"}

                    resp = editorial_post(client,"deepseek",api_key,f"{DEEPSEEK_BASE_URL}/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices") or []
                        if choices:
                            msg = choices[0].get("message", {})
                            content = (msg.get("content") or "").strip()
                            if not content and msg.get("reasoning_content"):
                                content = (msg.get("reasoning_content") or "").strip()
                            if content and not is_llm_refusal_or_meta_leak(content):
                                if _DEEPSEEK_SKIP_UNTIL != 0.0:
                                    _DEEPSEEK_SKIP_UNTIL = 0.0
                                    _save_llm_cooldown_state()
                                return content
                    elif resp.status_code in (402, 403, 429) and not resp.headers.get("X-Nova-Local-Budget"):
                        _DEEPSEEK_SKIP_UNTIL = _time.time() + 180
                        _save_llm_cooldown_state()
                        break
                except Exception as ce:
                    print(f"[grok_engine deepseek_fallback {cand_m}] {ce}", file=sys.stderr)
    except Exception as e:
        print(f"[grok_engine deepseek_fallback_init] {e}", file=sys.stderr)

    return ""


def _call_chatgpt_oauth_fallback(
    prompt: str,
    system_prompt: str = "",
    history: Optional[List[Dict[str, str]]] = None,
    valid_imgs: Optional[List[str]] = None,
    image_urls: Optional[List[str]] = None,
    timeout: int = 35,
    reasoning_effort: Optional[str] = None,
) -> str:
    """Fallback tự động sang ChatGPT OAuth (gpt-5.6-sol / gpt-5.6-terra) khi xAI Grok chạm hạn mức 403/429,
    và tự động chuyển tiếp sang Antigravity CLI (gemini-3.8-flash-low) nếu OAuth chạm hạn mức 429."""
    global _OAUTH_SKIP_UNTIL
    import time as _time

    if _time.time() >= globals().get("_OAUTH_SKIP_UNTIL", 0.0):
        try:
            sys_dir = str(Path(__file__).resolve().parent)
            if sys_dir not in sys.path:
                sys.path.insert(0, sys_dir)
            import openai_oauth
            import image_gen

            creds = openai_oauth.valid_creds()
            if creds and creds.get("access_token"):
                headers = image_gen._headers(creds["access_token"], creds.get("account_id") or "")
                models = image_gen.host_model_candidates() or ["gpt-5.6-sol"]

                input_items: List[Dict[str, Any]] = []
                if history:
                    for h in history:
                        r = str(h.get("role") or "").strip()
                        c = str(h.get("content") or "").strip()
                        if r in ("user", "assistant") and c:
                            c_type = "output_text" if r == "assistant" else "input_text"
                            input_items.append({"type": "message", "role": r, "content": [{"type": c_type, "text": c}]})

                user_parts: List[Dict[str, Any]] = [{"type": "input_text", "text": prompt or "Hãy xem hình ảnh đính kèm."}]
                if valid_imgs:
                    for img_u in valid_imgs[:4]:
                        user_parts.append({"type": "input_image", "image_url": img_u})
                input_items.append({"type": "message", "role": "user", "content": user_parts})

                instructions = system_prompt.strip() if system_prompt else "Bạn là Tổng Biên tập nội dung tiếng Việt sắc sảo, chuẩn chính tả 100%."

                with httpx.Client(timeout=timeout, trust_env=False) as client:
                    for cand_m in models[:3]:
                        try:
                            payload: Dict[str, Any] = {
                                "model": cand_m,
                                "store": False,
                                "instructions": instructions,
                                "input": input_items,
                                "stream": True,
                            }
                            if reasoning_effort in ("low", "medium", "high"):
                                payload["reasoning"] = {"effort": reasoning_effort}
                            resp = editorial_post(client,"openai",creds.get("account_id") or "default",image_gen.CODEX_RESPONSES_URL, headers=headers, json=payload)
                            if resp.status_code == 200:
                                deltas: List[str] = []
                                completed_txt = ""
                                for line in resp.text.splitlines():
                                    line = line.strip()
                                    if not line.startswith("data:"):
                                        continue
                                    data_str = line[5:].strip()
                                    if data_str == "[DONE]":
                                        break
                                    try:
                                        obj = json.loads(data_str)
                                    except Exception:
                                        continue
                                    if not isinstance(obj, dict):
                                        continue
                                    kind = obj.get("type")
                                    if kind == "response.output_text.delta":
                                        deltas.append(str(obj.get("delta") or ""))
                                    elif kind == "response.completed":
                                        resp_obj = obj.get("response") or {}
                                        for out_item in resp_obj.get("output") or []:
                                            if isinstance(out_item, dict):
                                                for c_blk in out_item.get("content") or []:
                                                    if isinstance(c_blk, dict) and c_blk.get("text"):
                                                        completed_txt += str(c_blk["text"])
                                final_out = ("".join(deltas) or completed_txt).strip()
                                if final_out and not is_llm_refusal_or_meta_leak(final_out):
                                    return final_out
                            elif resp.status_code == 429 and not resp.headers.get("X-Nova-Local-Budget"):
                                wait_sec = 600
                                try:
                                    err_j = resp.json().get("error") or {}
                                    wait_sec = min(1200, max(120, int(err_j.get("resets_in_seconds") or 600)))
                                except Exception:
                                    pass
                                _OAUTH_SKIP_UNTIL = _time.time() + wait_sec
                                _save_llm_cooldown_state()
                                break
                        except Exception as ce:
                            print(f"[grok_engine chatgpt_oauth_fallback {cand_m}] {ce}", file=sys.stderr)
        except Exception as oe:
            print(f"[grok_engine chatgpt_oauth_init] {oe}", file=sys.stderr)

    # Dự phòng sang DeepSeek API trước khi gọi Antigravity CLI và Ollama
    ds_res = _call_deepseek_fallback(
        prompt=prompt,
        system_prompt=system_prompt,
        history=history,
        valid_imgs=valid_imgs,
        image_urls=image_urls,
        timeout=timeout,
        enable_thinking=(reasoning_effort in ("medium", "high", "low")),
    )
    if ds_res:
        return ds_res

    res = _call_antigravity_cli_fallback(
        prompt=prompt,
        system_prompt=system_prompt,
        timeout=timeout,
        image_urls=image_urls,
        history=history,
    )
    if res:
        return res

    return _call_ollama_local_fallback(
        prompt=prompt,
        system_prompt=system_prompt,
        timeout=timeout,
    )


_REFUSAL_AND_META_PATTERNS = (
    "không thể giả danh",
    "không thể soạn",
    "không thể hỗ trợ",
    "mình không thể hỗ trợ",
    "tôi không thể hỗ trợ",
    "thao túng thứ hạng",
    "giả mạo người dùng",
    "khuyến khích thảo luận thật",
    "tài khoản quản trị",
    "thảo luận công khai",
    "thảo luận minh bạch",
    "dẫn dắt thảo luận",
    "nhân vật hư cấu",
    "nội dung mô phỏng",
    "tôi có thể viết",
    "fanpage hỏi:",
    "câu hỏi mở:",
    "gợi ý thảo luận:",
    "video có dòng chữ",
    "hình ảnh chưa cho thấy",
    "hình ảnh không cho thấy",
    "chưa có căn cứ xác định",
    "viện dẫn điều khoản pháp luật để quy trách nhiệm",
    "i cannot fulfill",
    "i cannot assist",
)


def is_llm_refusal_or_meta_leak(text: str) -> bool:
    """Chốt chặn phát hiện câu từ chối của bộ lọc an toàn LLM hoặc câu mô tả phân tích kỹ thuật bị rò rỉ."""
    if not text:
        return False
    low = str(text).strip().lower()
    return any(pat in low for pat in _REFUSAL_AND_META_PATTERNS)


def strip_comment_uppercase_headline(text: str) -> str:
    """Xóa dòng tiêu đề IN HOA ở đầu bình luận (nếu LLM vô tình thêm tiêu đề kiểu bài báo vào comment)."""
    if not text:
        return ""
    lines = [ln.strip() for ln in str(text).strip().splitlines() if ln.strip()]
    if len(lines) >= 2:
        first = lines[0]
        alpha_chars = [ch for ch in first if ch.isalpha()]
        if alpha_chars and sum(1 for ch in alpha_chars if ch.isupper()) / len(alpha_chars) >= 0.80 and len(first) <= 95:
            return "\n".join(lines[1:]).strip()
    return str(text).strip()


_VN_STOPWORDS = {
    "những", "trong", "được", "người", "của", "cho", "với", "không", "này", "một", "các", "khi",
    "đến", "như", "vừa", "đang", "tại", "theo", "trên", "cùng", "nhiều", "rất", "cũng", "sau",
    "trước", "rồi", "nói", "làm", "thấy", "biết", "chia", "sẻ", "câu", "chuyện", "nghĩ", "sao",
    "chị", "anh", "mình", "chúng", "hôm", "nay", "ngày", "giờ", "sáng", "trưa", "chiều", "tối",
    "qua", "hãy", "nhé", "vào", "còn", "nhưng", "hay", "hoặc", "nếu", "thì", "mà", "đã", "sẽ",
    "vẫn", "chỉ", "hơn", "nhất", "quá", "lại", "ra", "lên", "xuống", "đi", "về", "từ", "bị",
    "bởi", "vì", "do", "để", "cần", "phải", "nên", "có", "là", "và", "ở", "đây", "đó", "ấy",
    "thế", "nào", "ai", "gì", "đâu", "bao", "nhiêu", "mấy", "tất", "cả", "mọi", "mỗi", "từng",
    "góc", "nhìn", "cộng", "đồng", "mạng", "xã", "hội", "khiến", "việc", "chuyện", "thật",
}

_SOURCE_TAG_PATTERNS = re.compile(
    r"(?i)(#[a-z0-9_]*(?:beatvn|ksc|khongsocho|theanh28|vtv24|kenh14|cafef|cafebiz|vnexpress|dantri|danviet|tuoitre|thanhnien|offb|kienkhongngu|checkvar|hanoi24h|daiphatthanh|chuyencuami|novatv|novadigital)[a-z0-9_]*)"
)


def clean_source_artifacts_from_text(text: str) -> str:
    """Xóa sạch 100% hashtag trang nguồn (#Beatvn, #ksc, #Theanh28...), nhãn nội bộ ([Chi tiết tin tức]:, (Hỗ trợ truyền thông))
    và ký tự chữ Hán/Nhật/Hàn rơi rớt trong văn bản trước khi biên tập hoặc đăng bài."""
    if not text:
        return ""
    s = str(text)
    s = re.sub(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]+", " ", s)
    s = re.sub(r"\[\s*(?:Chi tiết tin tức|MÔ TẢ HÌNH ẢNH[^]]*|Tóm tắt|Nguồn|Ghi chú)\s*\]\s*:?", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^\s*\(\s*Hỗ trợ truyền thông\s*\)\s*", "", s, flags=re.IGNORECASE | re.MULTILINE)
    # Xóa sạch số điện thoại/Zalo quảng cáo dịch vụ bên thứ ba và dòng quảng cáo Podcast/kênh nguồn rò rỉ
    s = re.sub(r"(?im)^.*(?:hotline|số điện thoại|zalo|liên hệ)\s*[:/\-]?\s*0\d{2}[\.\s]?\d{3}[\.\s]?\d{3,4}.*$", "", s)
    s = re.sub(r"(?i)(?:số điện thoại/zalo|hotline/zalo|liên hệ zalo)\s*:\s*[^.\n]+(?:\.|$)", "", s)
    s = re.sub(r"(?im)^\s*(?:xem|đón xem|nghe)\s+(?:phiên bản\s+)?đầy đủ\s+tập\s+\d+.*$", "", s)
    s = re.sub(r"(?im)^\s*10[\.,]000\s*hours\s+là\s+series.*$", "", s)
    s = re.sub(r"(?im)^\s*[–\-—_]{1,5}\s*$", "", s)
    s = re.sub(
        r"(?i)(?:^|\s)#(?:beatvn|ksc|khongsocho\w*|theanh28\w*|vtv24\w*|kenh14\w*|cafef\w*|cafebiz\w*|vnexpress\w*|dantri\w*|danviet\w*|offb\w*|kienkhongngu\w*|daiphatthanh\w*|hanoi24\w*|hong\w*|tintuchanquoc\w*|osa\w*|taiwan\w*)\b",
        " ",
        s,
    )
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    try:
        import chief_editor_audit
        s = chief_editor_audit.sanitize_editorial_caption(s)
    except Exception:
        pass
    return s.strip()


import functools


@functools.lru_cache(maxsize=4096)
def _extract_content_tokens_and_bigrams(text: str) -> tuple[frozenset[str], frozenset[str]]:
    if not text:
        return frozenset(), frozenset()
    s = str(text).lower()
    s = _SOURCE_TAG_PATTERNS.sub(" ", s)
    s = re.sub(r"https?://\S+", " ", s)
    words = [
        w for w in re.findall(r"[a-zA-ZÀ-ỹ0-9]+", s)
        if len(w) >= 3 and w not in _VN_STOPWORDS and not w.isdigit()
    ]
    token_set = frozenset(words[:95])
    bigrams = frozenset(f"{words[i]}_{words[i+1]}" for i in range(min(len(words) - 1, 80)))
    return token_set, bigrams


def is_duplicate_story_content(
    candidate_text: str,
    candidate_hook: str = "",
    existing_records: Optional[Any] = None,
) -> bool:
    """Bộ lọc chống đăng lặp bài giống nhau đa tầng dùng chung cho cả 4 Fanpage:
    - Chặn 100% trường hợp 2 trang nguồn (vd Beatvn và KSC) cùng đăng 1 sự việc/bản tin với từ ngữ hơi khác nhau.
    - Chặn 100% trường hợp lặp lại câu Text Hook hoặc chủ đề (theme) đã xuất bản trước đó."""
    if not existing_records:
        return False

    raw_iter = existing_records.values() if isinstance(existing_records, dict) else existing_records
    active_records = [
        rec for rec in raw_iter
        if isinstance(rec, dict) and (not rec.get("status") or str(rec.get("status")) in ("published", "pending_approval", "curated"))
    ]
    if len(active_records) > 220:
        active_records = active_records[-220:]

    cand_tokens, cand_bigrams = _extract_content_tokens_and_bigrams(candidate_text)
    hook_tokens, _ = _extract_content_tokens_and_bigrams(candidate_hook)

    for rec in active_records:

        # 1. Kiểm tra trùng lặp Text Hook
        ex_hook = str(rec.get("hook_text") or "").strip()
        if candidate_hook and ex_hook:
            if candidate_hook.strip().upper() == ex_hook.upper():
                return True
            ex_hook_tokens, _ = _extract_content_tokens_and_bigrams(ex_hook)
            if len(hook_tokens) >= 3 and len(ex_hook_tokens) >= 3:
                h_overlap = len(hook_tokens & ex_hook_tokens) / max(1, min(len(hook_tokens), len(ex_hook_tokens)))
                if h_overlap >= 0.72:
                    return True

        # 2. Kiểm tra trùng lặp nội dung câu chuyện (ưu tiên so với văn bản gốc để không bị nhiễu bởi câu CTA/hashtag mẫu của Page)
        ex_orig = " \n ".join(
            str(rec.get(k) or "")
            for k in ("original_title", "original_text", "title")
            if rec.get(k)
        ).strip()
        if not ex_orig:
            ex_orig = " \n ".join(
                str(rec.get(k) or "")
                for k in ("rewritten_caption", "caption", "theme")
                if rec.get(k)
            ).strip()
        if not ex_orig:
            continue

        ex_tokens, ex_bigrams = _extract_content_tokens_and_bigrams(ex_orig)
        if not cand_tokens or not ex_tokens:
            continue

        shared_tokens = cand_tokens & ex_tokens
        generic_bigrams = {
            "công_nghệ", "doanh_nghiệp", "việt_nam", "thị_trường", "khách_hàng", "người_dùng",
            "trí_tuệ", "nhân_tạo", "hàn_quốc", "nhật_bản", "đài_loan", "người_việt",
            "hà_nội", "thành_phố", "giao_thông", "kinh_doanh", "phát_triển", "chính_sách",
        }
        shared_bigrams = (cand_bigrams & ex_bigrams) - generic_bigrams
        min_len = max(1, min(len(cand_tokens), len(ex_tokens)))
        union_len = max(1, len(cand_tokens | ex_tokens))

        overlap_ratio = len(shared_tokens) / min_len
        jaccard_ratio = len(shared_tokens) / union_len

        if len(shared_bigrams) >= 3 and overlap_ratio >= 0.26:
            return True
        if min_len >= 5 and overlap_ratio >= 0.42:
            return True
        if min_len >= 6 and jaccard_ratio >= 0.28:
            return True
        if len(shared_bigrams) >= 2 and overlap_ratio >= 0.34 and len(shared_tokens) >= 6:
            return True

        # 3. Kiểm tra trùng cụm chủ đề nóng đặc trưng (Topic Cluster Deduplication)
        cand_low = f"{candidate_text} {candidate_hook}".lower()
        ex_low = f"{ex_orig} {ex_hook}".lower()
        topic_clusters = [
            ("hiến tạng", "hiến mô", "ghép tạng"),
            ("luật đầu tư", "sửa luật đầu tư"),
            ("cạo mủ cao su", "robot cạo mủ"),
            ("thuế token", "token ẩn"),
            ("siết ram", "ram máy tính"),
            ("vàng thế giới", "3.900 usd", "3900 usd"),
            ("visa e8", "lao động thời vụ e8"),
        ]
        for cluster in topic_clusters:
            if any(k in cand_low for k in cluster) and any(k in ex_low for k in cluster):
                return True

    return False


# Alias tương thích ngược cho các module gọi call_grok_text
call_grok_text = call_grok_chat


def analyze_media_visual_context(
    media_path: str | Path,
    raw_caption: str = "",
    media_type: str = "video",
    timeout: int = 25,
) -> str:
    """Trích xuất khung hình thực tế từ Video (.mp4) hoặc đọc trực tiếp Ảnh (.jpg/.png)
    rồi đưa qua mắt nhìn Multimodal Vision của Grok để mô tả chính xác cảnh thật trong media,
    giúp phát hiện các câu caption nói kháy/mỉa mai và chống bịa đặt sai bối cảnh."""
    import base64
    import subprocess
    import tempfile

    api_key = get_xai_api_key()
    p = Path(media_path) if media_path else None
    if not api_key or not p or not p.exists():
        return ""

    temp_frames: List[Path] = []
    image_paths: List[Path] = []

    try:
        is_vid = media_type == "video" or p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm")
        if is_vid:
            # Đo thời lượng video để lấy 3 mốc đại diện (đầu, giữa, cuối)
            dur = 9.0
            try:
                probe = subprocess.run(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration",
                        "-of",
                        "default=noprint_wrappers=1:nokey=1",
                        str(p),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=8,
                )
                if probe.returncode == 0 and probe.stdout.strip():
                    dur = max(2.0, float(probe.stdout.strip()))
            except Exception:
                pass

            ratios = [0.10, 0.22, 0.35, 0.48, 0.60, 0.72, 0.84, 0.94]
            timestamps = [round(max(0.3, dur * r), 1) for r in ratios]
            extracted_frames: List[Path] = []
            for idx, ts in enumerate(timestamps):
                tf = Path(tempfile.gettempdir()) / f"grok_vis_{os.getpid()}_{idx}.jpg"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-ss",
                        str(ts),
                        "-i",
                        str(p),
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale='min(480,iw)':-2",
                        "-q:v",
                        "4",
                        str(tf),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                )
                if tf.exists() and tf.stat().st_size > 1000:
                    temp_frames.append(tf)
                    extracted_frames.append(tf)

            if extracted_frames:
                try:
                    from PIL import Image
                    grid_w, grid_h = 320, 420
                    cols, rows = 4, 2
                    storyboard = Image.new("RGB", (grid_w * cols, grid_h * rows), (15, 15, 15))
                    for i, fp in enumerate(extracted_frames[:8]):
                        with Image.open(fp) as im:
                            im_r = im.convert("RGB").resize((grid_w, grid_h), Image.Resampling.LANCZOS)
                            c_idx = i % cols
                            r_idx = i // cols
                            storyboard.paste(im_r, (c_idx * grid_w, r_idx * grid_h))
                    sb_path = Path(tempfile.gettempdir()) / f"grok_sb_{os.getpid()}.jpg"
                    storyboard.save(str(sb_path), "JPEG", quality=85)
                    temp_frames.append(sb_path)
                    image_paths.append(sb_path)
                except Exception:
                    pass
                # Gửi kèm 2 khung hình cao trào ở giữa và nửa cuối video để nhìn rõ hành vi chi tiết
                if len(extracted_frames) >= 6:
                    image_paths.append(extracted_frames[4])
                    image_paths.append(extracted_frames[5])
                else:
                    image_paths.extend(extracted_frames[:2])
        else:
            image_paths.append(p)

        if not image_paths:
            return ""

        prompt_text = (
            f"Caption bài đăng gốc đi kèm: \"{raw_caption.strip()[:400]}\"\n"
            "Hình đầu tiên là bảng Storyboard 8 khung hình liên tiếp từ đầu đến cuối video, kèm theo các khung hình cận cảnh cao trào.\n"
            "Hãy nhìn kỹ toàn bộ diễn biến qua 8 khung hình và trả lời ngắn gọn trong 2-3 câu tiếng Việt:\n"
            "1. DIỄN BIẾN & CAO TRÀO CHÍNH: Mô tả trực diện tình huống nguy hiểm, va chạm, phản xạ phanh gấp hoặc hành vi cao trào cốt lõi trong video. "
            "TUYỆT ĐỐI KHÔNG mô tả chi tiết quần áo, màu sắc trang phục ('mặc đồ sáng màu', 'mặc áo thun đen') hay màu sơn phương tiện vụn vặt nếu không phục vụ nhận diện vi phạm pháp luật.\n"
            "2. QUY TẮC BỐI CẢNH & NHÂN VẬT: Nếu caption gốc đã nêu rõ tên nhân vật của công chúng, bị cáo, sự kiện, phiên tòa hoặc địa danh cụ thể (ví dụ: Shark Bình, Mr Pips, phiên tòa, tên phố...), hãy coi đó là dữ kiện gốc của bản tin; TUYỆT ĐỐI CẤM viết các câu nghi ngờ máy móc kiểu 'danh tính chưa được xác minh', 'danh tính vẫn chờ xác nhận', hay 'chưa thể xác minh qua hình ảnh'.\n"
            "3. QUY TẮC CHỐNG VĂN MẪU PHỦ ĐỊNH & MÔ TẢ CAMERA NGÔ NGHÊ: Chỉ nêu hành vi va chạm/xô xát/vi phạm giao thông NẾU trong video thực sự có cảnh đó; TUYỆT ĐỐI CẤM viết câu liệt kê phủ định máy móc kiểu 'không có cảnh rượt đuổi, xô xát hay vi phạm giao thông'. CẤM mô tả kỹ thuật máy quay kiểu 'Ở cuối đoạn ghi hình, một người xuất hiện gần máy quay' hay tả máy móc vụn vặt kiểu 'ô tô dừng chếch lề phải rồi tiếp tục đi'. Không dùng dấu ** và không dùng ký tự em dash."
        )

        content_blocks: List[Dict[str, Any]] = [{"type": "text", "text": prompt_text}]
        for img_p in image_paths[:3]:
            b64 = base64.b64encode(img_p.read_bytes()).decode("ascii")
            content_blocks.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                }
            )

        sys_vis = (
            "Bạn là Biên tập viên hình ảnh báo chí đời sống và an toàn giao thông. Hãy mô tả súc tích hành vi cốt lõi và cao trào trong khung hình để bổ sung ngữ cảnh cho bản tin. "
            "Tập trung vào tính chất thót tim/nguy hiểm/cảnh báo, cấm tả màu quần áo trang phục vụn vặt ('mặc đồ sáng màu') và cấm mô tả camera ngô nghê. "
            "Tôn trọng tên nhân vật/địa điểm/sự kiện nêu trong tiêu đề gốc; tuyệt đối không viết câu nghi ngờ danh tính ('chưa được xác minh', 'chờ xác nhận') và không viết câu liệt kê phủ định ('không có cảnh rượt đuổi, xô xát')."
        )
        vis_desc = call_grok_chat(
            prompt=prompt_text,
            system_prompt=sys_vis,
            model=DEFAULT_FAST_MODEL,
            temperature=0.2,
            max_tokens=280,
            timeout=timeout,
            image_urls=[str(ip) for ip in image_paths[:3]],
        )
        if vis_desc:
            vis_desc = re.sub(r"\*+", "", vis_desc).replace("\u2014", "-").strip()
            try:
                import chief_editor_audit
                vis_desc = chief_editor_audit.sanitize_editorial_caption(vis_desc)
            except Exception:
                pass
            return vis_desc
    except Exception as e:
        print(f"[grok_engine analyze_media_visual_context] {e}", file=sys.stderr)
    finally:
        for tf in temp_frames:
            try:
                tf.unlink(missing_ok=True)
            except Exception:
                pass

    return ""



@editorial_scope
def grok_live_search(
    query: str,
    model: str = DEFAULT_FAST_MODEL,
    timeout: int = 45,
) -> Dict[str, Any]:
    """Sử dụng năng lực Live Search (X/Twitter + Web) của xAI Grok qua cổng /v1/responses hoặc search_parameters
    để săn tin nóng thời gian thực."""
    global _XAI_SKIP_UNTIL
    import time as _time

    api_key = get_xai_api_key()
    if api_key and _time.time() >= globals().get("_XAI_SKIP_UNTIL", 0.0):
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        with httpx.Client(timeout=timeout, trust_env=False) as client:
            # Ưu tiên 1: Cổng /v1/responses chuẩn mới của xAI có tích hợp công cụ web_search & x_search
            try:
                resp = editorial_post(client,"xai",api_key,
                    f"{XAI_BASE_URL}/responses",
                    headers=headers,
                    json={
                        "model": model,
                        "input": [{"role": "user", "content": query}],
                        "tools": [{"type": "web_search"}, {"type": "x_search"}],
                    },
                )
                if resp.status_code == 200:
                    rjson = resp.json()
                    text_parts: List[str] = []
                    citations: List[str] = []
                    for item in rjson.get("output", []):
                        for c in item.get("content", []):
                            if c.get("type") == "output_text" and c.get("text"):
                                text_parts.append(c["text"])
                            for ann in c.get("annotations", []):
                                if ann.get("url") and ann["url"] not in citations:
                                    citations.append(ann["url"])
                    if text_parts:
                        return {
                            "ok": True,
                            "model": model,
                            "content": "\n".join(text_parts).strip(),
                            "citations": citations[:10],
                        }
                elif resp.status_code in (402, 403, 429) and not resp.headers.get("X-Nova-Local-Budget"):
                    _XAI_SKIP_UNTIL = _time.time() + (3600 if resp.status_code in (402, 403) else 180)
                    _save_llm_cooldown_state()
            except Exception as e:
                print(f"[grok_engine /v1/responses] {e}", file=sys.stderr)

            # Ưu tiên 2: Cổng /v1/chat/completions kèm search_parameters
            if _time.time() >= globals().get("_XAI_SKIP_UNTIL", 0.0):
                try:
                    resp2 = editorial_post(client,"xai",api_key,
                        f"{XAI_BASE_URL}/chat/completions",
                        headers=headers,
                        json={
                            "model": model,
                            "messages": [{"role": "user", "content": query}],
                            "search_parameters": {"mode": "auto", "return_citations": True},
                        },
                    )
                    if resp2.status_code == 200:
                        rj2 = resp2.json()
                        choices = rj2.get("choices") or []
                        content = (choices[0].get("message", {}).get("content") or "").strip() if choices else ""
                        citations = rj2.get("citations") or []
                        if content:
                            return {
                                "ok": True,
                                "model": model,
                                "content": content,
                                "citations": citations[:10],
                            }
                    elif resp2.status_code in (402, 403, 429) and not resp2.headers.get("X-Nova-Local-Budget"):
                        _XAI_SKIP_UNTIL = _time.time() + (3600 if resp2.status_code in (402, 403) else 180)
                        _save_llm_cooldown_state()
                except Exception as e:
                    print(f"[grok_engine search_parameters] {e}", file=sys.stderr)

    # Fallback: Gọi chat trực tiếp qua hệ thống (hỗ trợ DeepSeek/ChatGPT fallback)
    fallback_txt = call_grok_chat(
        prompt=f"Hãy tóm tắt thông tin xu hướng mới nhất về: {query}",
        system_prompt="Bạn là chuyên gia săn tin tức và tóm tắt xu hướng thời gian thực sắc sảo.",
        timeout=timeout,
    )
    return {
        "ok": bool(fallback_txt),
        "model": model,
        "content": fallback_txt,
        "citations": [],
    }


def _sanitize_image_anti_ai(path_str: str) -> str:
    """Tự động khử sạch 100% siêu dữ liệu C2PA/AI và nạp EXIF Camera thật cho ảnh vừa sinh."""
    try:
        try:
            from server.anti_ai_cleaner import clean_image_anti_ai
        except ImportError:
            from anti_ai_cleaner import clean_image_anti_ai
        clean_image_anti_ai(path_str, path_str)
    except Exception as e:
        print(f"[anti_ai_cleaner auto-clean] {e}", file=sys.stderr)
    return path_str


@editorial_scope
def generate_grok_image(
    prompt: str,
    output_path: str | Path,
    aspect_ratio: str = "4:3",
    ref_images: Optional[List[str]] = None,
) -> Optional[str]:
    """Tạo ảnh AI báo chí/thương mại đa tầng (xAI Grok Imagine 2.0 -> ChatGPT OAuth -> Antigravity Image Generator)
    và lưu ra `output_path`. Trả về đường dẫn chuỗi nếu thành công, hoặc None."""
    global _XAI_SKIP_UNTIL
    import time as _time

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return None

    api_key = get_xai_api_key()
    if api_key and _time.time() >= globals().get("_XAI_SKIP_UNTIL", 0.0):
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=40, trust_env=False) as client:
                r = editorial_post(client,"xai",api_key,
                    f"{XAI_BASE_URL}/images/generations",
                    headers=headers,
                    json={
                        "model": DEFAULT_IMAGE_MODEL,
                        "prompt": clean_prompt[:600],
                        "n": 1,
                    },
                )
                if r.status_code == 200:
                    data = r.json().get("data") or []
                    if data:
                        img_url = data[0].get("url")
                        b64_data = data[0].get("b64_json")
                        if img_url:
                            ir = client.get(img_url, timeout=30)
                            if ir.status_code == 200 and len(ir.content) > 5000:
                                out_p.write_bytes(ir.content)
                                return _sanitize_image_anti_ai(str(out_p))
                        elif b64_data:
                            import base64
                            raw_bytes = base64.b64decode(b64_data)
                            if len(raw_bytes) > 5000:
                                out_p.write_bytes(raw_bytes)
                                return _sanitize_image_anti_ai(str(out_p))
                elif r.status_code in (402, 403, 429) and not r.headers.get("X-Nova-Local-Budget"):
                    _XAI_SKIP_UNTIL = _time.time() + 900
                    _save_llm_cooldown_state()
        except Exception as e:
            print(f"[generate_grok_image xai] {e}", file=sys.stderr)

    # Tầng 2 & 3: ChatGPT OAuth -> Antigravity Image Generator (`image-generator`)
    try:
        import fanpage_ai_image_studio

        ar_norm = "landscape" if aspect_ratio in ("16:9", "4:3", "landscape") else ("portrait" if aspect_ratio in ("9:16", "3:4", "portrait") else "square")
        raw_bytes = fanpage_ai_image_studio._call_gpt_image_2_with_refs(clean_prompt, ref_images or [], aspect=ar_norm)
        if raw_bytes and len(raw_bytes) > 5000:
            out_p.write_bytes(raw_bytes)
            return _sanitize_image_anti_ai(str(out_p))
    except Exception as ge:
        print(f"[generate_grok_image fallback] {ge}", file=sys.stderr)

    return None


@editorial_scope
def generate_grok_trend_image(prompt: str, out_path: Path, headline: str = "") -> bool:
    """Tạo ảnh minh họa báo chí/công nghệ chất lượng cao cho bản tin X Trend bằng grok-imagine-image-2.0
    (tự động chuyển sang ChatGPT OAuth / Antigravity Image Generator, và dựng Editorial Visual Card 1200x840 nếu cả 3 bận)."""
    global _XAI_SKIP_UNTIL
    import time as _time

    api_key = get_xai_api_key()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    clean_prompt = (
        f"Professional editorial photojournalism in Vietnam, high contrast, authentic realistic photography, "
        f"no text overlay, no watermark, 4k resolution: {prompt[:350]}"
    )

    if api_key and _time.time() >= globals().get("_XAI_SKIP_UNTIL", 0.0):
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=40, trust_env=False) as client:
                r = editorial_post(client,"xai",api_key,
                    f"{XAI_BASE_URL}/images/generations",
                    headers=headers,
                    json={
                        "model": DEFAULT_IMAGE_MODEL,
                        "prompt": clean_prompt,
                        "n": 1,
                    },
                )
                if r.status_code == 200:
                    data = r.json().get("data") or []
                    if data:
                        img_url = data[0].get("url")
                        b64_data = data[0].get("b64_json")
                        if img_url:
                            ir = client.get(img_url, timeout=30)
                            if ir.status_code == 200 and len(ir.content) > 5000:
                                out_path.write_bytes(ir.content)
                                return True
                        elif b64_data:
                            import base64
                            raw_bytes = base64.b64decode(b64_data)
                            if len(raw_bytes) > 5000:
                                out_path.write_bytes(raw_bytes)
                                return True
                elif r.status_code in (402, 403, 429) and not r.headers.get("X-Nova-Local-Budget"):
                    _XAI_SKIP_UNTIL = _time.time() + 900
                    _save_llm_cooldown_state()
        except Exception as e:
            print(f"[generate_grok_trend_image api] {e}", file=sys.stderr)

    # Ưu tiên 2 & 3: Fallback tự động sang gpt-image-2 (ChatGPT OAuth) và Antigravity CLI (`image-generator`)
    try:
        import fanpage_ai_image_studio

        gpt_bytes = fanpage_ai_image_studio._call_gpt_image_2_with_refs(clean_prompt, [], aspect="landscape")
        if gpt_bytes and len(gpt_bytes) > 5000:
            out_path.write_bytes(gpt_bytes)
            return True
    except Exception as ge:
        print(f"[generate_grok_trend_image gpt_image_2 fallback] {ge}", file=sys.stderr)

    # Fallback: Dựng thẻ đồ họa Editorial Tech Card 1200x840
    try:
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new("RGB", (1200, 840), (10, 24, 38))
        draw = ImageDraw.Draw(img)
        for y in range(840):
            r_c = int(8 + (y / 840) * 14)
            g_c = int(24 + (y / 840) * 48)
            b_c = int(38 + (y / 840) * 52)
            draw.line([(0, y), (1200, y)], fill=(r_c, g_c, b_c))

        draw.rounded_rectangle((70, 70, 1130, 770), radius=28, outline=(16, 185, 129), width=3)
        font_path = ROOT_DIR / "data" / "fonts" / "Montserrat-ExtraBold.ttf"
        f_tag = ImageFont.truetype(str(font_path), 28) if font_path.exists() else ImageFont.load_default()
        f_head = ImageFont.truetype(str(font_path), 46) if font_path.exists() else ImageFont.load_default()

        draw.rounded_rectangle((110, 115, 520, 175), radius=14, fill=(16, 185, 129))
        draw.text((135, 128), "X TREND RADAR LIVE", font=f_tag, fill=(255, 255, 255))

        words = (headline or prompt or "XU HƯỚNG CÔNG NGHỆ & KINH DOANH MỚI NHẤT").upper().split()
        lines: List[str] = []
        cur: List[str] = []
        for w in words[:24]:
            test = " ".join(cur + [w])
            bb = draw.textbbox((0, 0), test, font=f_head)
            if (bb[2] - bb[0]) <= 960:
                cur.append(w)
            else:
                if cur:
                    lines.append(" ".join(cur))
                cur = [w]
        if cur:
            lines.append(" ".join(cur))

        y_txt = 240
        for ln in lines[:6]:
            draw.text((110, y_txt), ln, font=f_head, fill=(245, 250, 248))
            y_txt += 72

        img.save(str(out_path), "JPEG", quality=92)
        return True
    except Exception as e:
        print(f"[generate_grok_trend_image fallback] {e}", file=sys.stderr)
        return False


def strip_ai_editorial_preamble(text: str) -> str:
    """Loại bỏ triệt để các câu dẫn nhập hội thoại thừa của AI ở đầu bài viết
    (ví dụ: 'Bài viết đã được hiệu đính chuẩn chỉnh:', 'Dưới đây là bài viết...')."""
    if not text:
        return ""
    cleaned = text.strip()
    preamble_pat = re.compile(
        r"^(?:[^\w\n]*)"
        r"(?:bài viết đã được|bài đăng đã được|dưới đây là|đây là|bản hiệu đính|"
        r"nội dung bài viết|sau khi hiệu đính|kết quả hiệu đính|bản tin đã được|"
        r"caption đã được|nội dung đã được)[^\n]*:\s*\n+",
        flags=re.IGNORECASE,
    )
    while True:
        new_cleaned = preamble_pat.sub("", cleaned).strip()
        if new_cleaned == cleaned:
            break
        cleaned = new_cleaned
    return cleaned


_INCOMPLETE_COMPOUND_DEFAULT_SUFFIX = {
    "THANH": "NIÊN",
    "THIẾU": "NIÊN",
}

_KNOWN_VIETNAMESE_COMPOUND_PAIRS = {
    "THANH NIÊN", "THIẾU NIÊN", "HỌC SINH", "SINH VIÊN", "GIÁO VIÊN", "BÉ GÁI", "BÉ TRAI",
    "NGƯỜI DÂN", "NGƯỜI NHÀ", "NGƯỜI THÂN", "NGƯỜI HỌC", "NHÀ NGHỈ", "KHÁCH SẠN", "ĐƯỜNG SẮT",
    "NGUYÊN LIỆU", "THỨC ĂN", "ĐƯỜNG PHỐ", "TẠM GIAM", "KHỞI TỐ", "CÔNG AN", "CẢNH SÁT",
    "BỆNH VIỆN", "TRƯỜNG HỌC", "TÀU ĐIỆN", "THẾ KỶ", "LÃNH THỔ", "NGUỒN GỐC", "GIAO THÔNG",
    "TAI NẠN", "VA CHẠM", "LAO ĐỘNG", "TUYỂN DỤNG", "DOANH NGHIỆP", "THƯƠNG MẠI",
}



def verify_genuine_tech_biz_relevance(text: str, source_name: str = "") -> bool:
    """Chốt chặn Kiểm duyệt Ngữ nghĩa Chủ đề cho NOVA TV (@novatv01):
    Đảm bảo tin tức gốc thực sự thuộc lĩnh vực Công nghệ, AI, Kinh doanh, Tài chính, Thương mại, Quản trị hoặc Marketing.
    Loại bỏ triệt để các tin y tế sản khoa, đời sống dân sinh, nghệ nhân nước hoa, trưởng thôn, hài nhảm để không bao giờ phải gán ghép gượng ép sang B2B."""
    if not text or len(text.strip()) < 30:
        return False
    snippet = text.strip()[:700]
    prompt = (
        f"Bạn là Giám đốc Nội dung của chuyên trang Công nghệ - AI - Kinh doanh NOVA TV (@novatv01).\n"
        f"Nguồn tin: {source_name or 'Facebook'}\n"
        f"Nội dung tin gốc:\n\"{snippet}\"\n\n"
        "HÃY PHÂN LOẠI NGHIÊM NGẶT:\n"
        "- Trả lời YES nếu bản thân tin gốc THỰC SỰ nói về: Công nghệ, Trí tuệ nhân tạo (AI), Phần mềm, Thiết bị số, Kinh doanh, Doanh nghiệp, Tài chính, Thị trường, Thương mại điện tử, Marketing, Khởi nghiệp, Quản trị nhân sự/vận hành.\n"
        "- Trả lời NO nếu tin gốc là: Ca mổ y tế/sản phụ/bệnh viện, chuyện đời sống dân sinh/vỉa hè, phỏng vấn nghệ thuật/nước hoa/ẩm thực đơn thuần, chuyện làng xã/trưởng thôn, câu nói đùa/meme mạng xã hội, tai nạn, vụ án hình sự, showbiz.\n"
        "Chỉ trả lời đúng 1 từ: YES hoặc NO."
    )
    out = call_grok_chat(
        prompt=prompt,
        system_prompt="Bạn là bộ lọc kiểm duyệt chủ đề báo chí Công nghệ & Kinh doanh. Chỉ trả lời YES hoặc NO.",
        model=DEFAULT_FAST_MODEL,
        temperature=0.0,
        max_tokens=10,
        timeout=15,
    )
    if not out:
        return True
    ans = out.strip().upper()
    if ans.startswith("NO"):
        return False
    return True


def ensure_complete_vietnamese_hook(hook: str, full_title: str = "") -> str:
    """Đảm bảo câu Text Hook in trên khung ảnh/video luôn trọn nghĩa, đúng chính tả dấu thanh,
    không chứa emoji lỗi font và tuyệt đối không bị cắt cụt từ ghép ở cuối câu."""
    if not hook:
        return ""
    h = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]+", " ", hook)
    h = re.sub(r"\s+", " ", h.strip()).upper()
    h = re.sub(r"\bANS\s+AN\b", "ANSAN", h)
    h = re.sub(r"\bIN\s+CHEON\b", "INCHEON", h)
    h = re.sub(r"\bBU\s+SAN\b", "BUSAN", h)
    h = re.sub(r"\bHONG\s+DAE\b", "HONGDAE", h)
    h = re.sub(r"\bLA\s+HET\b", "LA HÉT", h)
    h = re.sub(r"\bGAO\s+THET\b", "GÀO THÉT", h)
    h = re.sub(r"\bĐANG\s+ĐÂU\b", "ĐANG Ở ĐÂU", h)
    h = re.sub(r"\bLAO\s+ĐỘNG\s+VIỆT\s+LO$", "LAO ĐỘNG VIỆT LO LẮNG", h)
    h = re.sub(r"\bNGƯỜI\s+VIỆT\s+LO$", "NGƯỜI VIỆT LO LẮNG", h)
    h = re.sub(r"\bTẤN\s+CÔNG\s+CHO$", "TẤN CÔNG", h)

    # Khóa chặn lỗi đổi nhầm tiền tệ Hàn/Nhật/Đài sang ĐỒNG/VNĐ trên câu Hook
    if ("HÀN QUỐC" in h or "SEOUL" in h or "WON" in h) and "TIỀN VIỆT" not in (full_title or "").upper():
        h = re.sub(r"\b(\d{2,4})[\.,]?000\s*(?:ĐỒNG|VNĐ|VND)\b", r"\1 NGHÌN WON", h)
        h = re.sub(r"\b(\d+(?:[\.,]\d+)?\s*(?:NGHÌN|NGÀN|TRIỆU|TỶ)?)\s*(?:ĐỒNG|VNĐ|VND)\b", lambda m: f"{m.group(1).strip()} WON", h)
        h = re.sub(
            r"((?:THU NHẬP|LƯƠNG|GIÁ|CÒN|MỨC|ĐẾN)\s+(?:MỘT|HAI|BA|BỐN|NĂM|SÁU|BẢY|TÁM|CHÍN|MƯỜI|\d+(?:[\.,]\d+)?)\s+(?:TRIỆU|NGHÌN|NGÀN))$",
            r"\1 WON",
            h,
        )
    elif ("NHẬT BẢN" in h or "TOKYO" in h or "OSAKA" in h) and "TIỀN VIỆT" not in (full_title or "").upper():
        h = re.sub(r"\b(\d+(?:[\.,]\d+)?\s*(?:NGHÌN|NGÀN|TRIỆU|TỶ)?)\s*(?:ĐỒNG|VNĐ|VND)\b", lambda m: f"{m.group(1).strip()} YÊN", h)
    elif ("ĐÀI LOAN" in h or "ĐÀI BẮC" in h) and "TIỀN VIỆT" not in (full_title or "").upper():
        h = re.sub(r"\b(\d+(?:[\.,]\d+)?\s*(?:NGHÌN|NGÀN|TRIỆU|TỶ)?)\s*(?:ĐỒNG|VNĐ|VND)\b", lambda m: f"{m.group(1).strip()} ĐÀI TỆ", h)

    compound_completions = [
        (r"\bCHO\s+CÁC\s+DỰ$", "CHO CÁC DỰ ÁN"),
        (r"\bCÁC\s+DỰ$", "CÁC DỰ ÁN"),
        (r"\bDỰ$", "DỰ ÁN"),
        (r"\bƯU\s+ĐÃI\s+CHO\s+CÁC\s+DỰ$", "ƯU ĐÃI CHO CÁC DỰ ÁN"),
        (r"\bCHÍNH\s+SÁCH$", "CHÍNH SÁCH"),
        (r"\bCHÍNH$", "CHÍNH SÁCH"),
        (r"\bDOANH\s+NGHIỆP$", "DOANH NGHIỆP"),
        (r"\bDOANH$", "DOANH NGHIỆP"),
        (r"\bQUY\s+ĐỊNH$", "QUY ĐỊNH"),
        (r"\bQUY$", "QUY ĐỊNH"),
        (r"\bTHU\s+NHẬP$", "THU NHẬP"),
        (r"\bTHU$", "THU NHẬP"),
        (r"\bTÀI\s+KHOẢN$", "TÀI KHOẢN"),
        (r"\bTÀI$", "TÀI KHOẢN"),
        (r"\bNGÂN\s+HÀNG$", "NGÂN HÀNG"),
        (r"\bNGÂN$", "NGÂN HÀNG"),
        (r"\bBẢO\s+HIỂM$", "BẢO HIỂM"),
        (r"\bBẢO$", "BẢO HIỂM"),
        (r"\bDU\s+LỊCH$", "DU LỊCH"),
        (r"\bDU$", "DU LỊCH"),
        (r"\bNGUỒN\s+VỐN$", "NGUỒN VỐN"),
        (r"\bNGUỒN$", "NGUỒN VỐN"),
        (r"\bDÒNG\s+VỐN$", "DÒNG VỐN"),
        (r"\bDÒNG$", "DÒNG VỐN"),
        (r"\bTỐI\s+ĐA$", "TỐI ĐA"),
        (r"\bTỐI$", "TỐI ĐA"),
        (r"\b(?:MỘT|NAM|NỮ)\s+THANH$", "NAM THANH NIÊN"),
        (r"\bBẮT\s+MỘT\s+THANH$", "BẮT NAM THANH NIÊN"),
        (r"\bBẮT\s+THANH$", "BẮT THANH NIÊN"),
        (r"\bBẮT\s+TẠM$", "BẮT TẠM GIAM"),
        (r"\bKHỞI\s+TỐ\s+BỊ$", "KHỞI TỐ BỊ CAN"),
        (r"\bGIAO\s+CẤU\s+VỚI\s+BÉ$", "GIAO CẤU VỚI BÉ GÁI"),
        (r"\bVỚI\s+BÉ$", "VỚI BÉ GÁI"),
        (r"\bTRONG\s+NHÀ$", "TRONG NHÀ NGHỈ"),
        (r"\bNHÓM\s+HỌC$", "NHÓM HỌC SINH"),
        (r"\bBỆNH\s+VIỆN\s+PHỤ$", "BỆNH VIỆN PHỤ SẢN"),
        (r"\bCÙNG\s+HY$", "CÙNG HY SINH"),
        (r"\bĐÔI\s+TRẺ\s+HY$", "ĐÔI TRẺ HY SINH"),
        (r"\bHY$", "HY SINH"),
        (r"\bDAO\s+LÀM\s+THỦNG\b", "DAO LAM THỦNG"),
        (r"\bNUỐT\s+DAO\s+LÀM\b", "NUỐT DAO LAM"),
        (r"\bĐỐI$", "ĐỐI MẶT NGUY CƠ GÌ?"),
        (r"\bCÒN\s+ĐỐI$", "CÒN ĐỐI MẶT NGUY CƠ GÌ?"),
        (r"\b(?:'|\")?VƯỚNG(?:'|\")?\s+GÌ\s+THÌ\s+LUẬT$", "VƯỚNG GÌ VỀ PHÁP LÝ?"),
        (r"\bTHÌ\s+LUẬT$", "THEO LUẬT"),
    ]
    for pat, repl in compound_completions:
        h = re.sub(pat, repl, h)

    if full_title:
        ft_clean = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f\*`\"\'“”‘’]+", " ", full_title).upper()
        ft_words = [w.strip(",.:;!?-") for w in ft_clean.split() if w.strip(",.:;!?-")]
        h_words = [w.strip(",.:;!?-") for w in h.split() if w.strip(",.:;!?-")]
        if h_words and len(ft_words) > len(h_words) and ft_words[: len(h_words)] == h_words:
            next_w = ft_words[len(h_words)]
            common_second_syllables = {
                "ÁN", "SÁCH", "HIỂM", "ĐỊNH", "LỊCH", "TỆ", "USD", "VỐN", "KHOẢN", "HÀNG",
                "PHÁP", "ĐA", "THIỂU", "TRUNG", "CHUNG", "BÁO", "THẢO", "MÔ", "TRÌNH", "HỒI",
                "NIÊN", "SINH", "GÁI", "TRAI", "NGHỈ", "GIAM", "CAN", "TỐ",
                "VIỆN", "SẢN", "PHỤ", "TƯỢNG", "CẤU", "THÔNG", "ĐỘNG", "MẠNG",
                "QUỐC", "BẢN", "LOAN", "NỘI", "YÊN", "NGHỆ", "AN", "TĨNH", "TUỔI",
                "THỂ", "NGHIỆP", "TRƯỜNG", "DOANH", "LỰC", "QUẢ",
            }
            if next_w in common_second_syllables and len(h_words) <= 11:
                h_words.append(next_w)
                h = " ".join(h_words)

    dangling_tail_words = {
        "CHO", "VÀ", "CỦA", "ĐỂ", "TẠI", "Ở", "VỚI", "TRONG", "TRÊN",
        "NHƯNG", "KHI", "DO", "BỞI", "MÀ", "THÌ", "LÀ", "ĐƯỢC", "BỊ",
        "VỀ", "TỪ", "ĐẾN", "HAY", "HOẶC", "CÙNG", "NHƯ", "ĐANG", "SẼ", "ĐÃ",
        "MỘT", "HAI", "BA", "CÁC", "NHỮNG", "MỌI", "VÌ", "BẮT", "KHỞI", "THANH", "HY",
        "GIÚP", "KHIẾN", "THỂ", "CÓ", "RẤT", "QUÁ", "LẠI", "TRỞ", "THÀNH", "TẬP",
        "DỰ", "BẢO", "QUY", "CHÍNH", "THU", "DOANH", "DU", "KHÁCH", "VỐN", "GIA", "TÀI", "NGÂN", "TỐI", "ĐỐI",
    }
    words = h.split()
    while len(words) > 3:
        tail_w = words[-1].strip(",.:;!?-")
        # Khóa chặn từ đơn 1 ký tự chữ cái bị cắt cụt (vd: "TẬP T", "CÔNG N")
        if (len(tail_w) == 1 and tail_w.isalpha()) or tail_w in dangling_tail_words:
            if tail_w == "HY":
                words[-1] = "HY SINH"
                break
            words.pop()
        else:
            break
    return " ".join(words).strip()


def build_safe_fallback_hook(
    title: str,
    max_words: int = 9,
    default_hook: str = "TIN NÓNG ĐỜI SỐNG HÔM NAY",
) -> str:
    """Tạo câu Hook dự phòng trọn vẹn ngữ nghĩa từ tiêu đề khi AI bận, tuyệt đối không cắt cụt giữa từ ghép."""
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f\*`\"\'“”‘’]+", " ", title or "").strip()
    cleaned = re.sub(r"^\s*\([^\)]*\)\s*", "", cleaned).strip()
    if not cleaned:
        return default_hook
    clauses = [c.strip() for c in re.split(r"[,.;:!?–\-]+", cleaned) if c.strip()]
    if clauses:
        first_c_words = clauses[0].split()
        if 4 <= len(first_c_words) <= max_words + 1:
            return ensure_complete_vietnamese_hook(" ".join(first_c_words), full_title=cleaned)

    words = cleaned.split()
    if len(words) <= max_words:
        return ensure_complete_vietnamese_hook(cleaned, full_title=cleaned)

    break_markers = {"VÌ", "ĐỂ", "DO", "KHI", "SAU", "TRƯỚC", "NHẰM", "TRONG", "TẠI", "NHƯNG", "HOẶC", "MÀ"}
    for idx in range(min(len(words), max_words + 1) - 1, 4, -1):
        if words[idx].upper().strip(",.:;!?-") in break_markers:
            cand = " ".join(words[:idx])
            return ensure_complete_vietnamese_hook(cand, full_title=cleaned)

    cand = " ".join(words[:max_words])
    return ensure_complete_vietnamese_hook(cand, full_title=cleaned)


def build_safe_fallback_headline(
    text: str,
    max_words: int = 16,
    default_headline: str = "TIÊU ĐIỂM CÔNG NGHỆ & KINH DOANH",
) -> str:
    """Tạo dòng tiêu đề IN HOA đầu bài đăng trọn vẹn câu/mệnh đề, TUYỆT ĐỐI KHÔNG cắt theo chỉ số ký tự [:100] hay [:90] giữa từ."""
    first_ln = (text or "").strip().splitlines()[0].strip() if text else ""
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f\*`]+", " ", first_ln).strip()
    if not cleaned:
        return default_headline
    # Ưu tiên lấy trọn vẹn câu đầu tiên nếu độ dài hợp lý
    sentences = [s.strip() for s in re.split(r"[.!?]+", cleaned) if s.strip()]
    target = sentences[0] if sentences else cleaned
    words = target.split()
    if len(words) <= max_words:
        return ensure_complete_vietnamese_hook(target, full_title=cleaned)
    # Nếu câu đầu dài hơn max_words, ưu tiên ngắt tại dấu phẩy/dấu chấm phẩy gần nhất
    clauses = [c.strip() for c in re.split(r"[,;:–\-]+", target) if c.strip()]
    if clauses:
        acc: List[str] = []
        for cl in clauses:
            cl_w = cl.split()
            if len(acc) + len(cl_w) <= max_words + 2:
                acc.extend(cl_w)
            else:
                break
        if len(acc) >= 5:
            return ensure_complete_vietnamese_hook(" ".join(acc), full_title=cleaned)
    return build_safe_fallback_hook(target, max_words=max_words, default_hook=default_headline)

def proofread_vietnamese_text(
    text: str,
    is_hook: bool = False,
    is_comment: bool = False,
    context_text: str = "",
) -> str:
    """Chốt chặn Kiểm duyệt Chính tả & Ngữ nghĩa Tiếng Việt tự động (Editorial Proofreading Gate):
    1. Quét và sửa tức thì các lỗi gõ sai dấu tiếng Việt hoặc từ vô nghĩa thường gặp khi LLM sinh chữ in hoa (vd: 'ĐẦT THÊM' -> 'HUY ĐỘNG THÊM', 'TỴ' -> 'TỶ USD', 'ANS AN' -> 'ANSAN', 'LA HET' -> 'LA HÉT').
    2. Chuyển hóa các từ tiếng Anh chuyên ngành pha trộn lủng củng sang tiếng Việt chuẩn xác, mượt mà (trừ tên thương hiệu/thuật ngữ quốc tế quen thuộc như AI, IPO, CEO, SME, Marketing, USD).
    3. Luôn chạy bước kiểm duyệt Chính tả & Độ trọn nghĩa nhiệt độ thấp (temperature=0.1) kèm ngữ cảnh bài gốc (context_text) cho mọi câu Text Hook (is_hook=True) và mọi bài Caption để đảm bảo 100% rõ nghĩa và KHÔNG BAO GIỜ tự sửa nhầm sang từ khác lệch nội dung bài."""
    if not text:
        return ""

    orig_has_2026 = "2026" in text and "2024" not in text
    cleaned = strip_ai_editorial_preamble(text.strip())
    if is_hook:
        cleaned = re.sub(r"\s*[\(\[]\s*\d+\s*(?:ký\s*tự|từ|chữ|words?|chars?)?[^\)\]]*[\)\]]?\s*$", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"\s*[\(\[]\s*\d+\s*$", "", cleaned).strip()

    # 1. Bộ từ điển sửa nhanh các lỗi chính tả dấu tiếng Việt, ký tự chữ Hán rò rỉ và từ tiếng Anh pha tạp phổ biến
    fast_replacements = [
        (r"落后", "lạc hậu"),
        (r"[\u4e00-\u9fff]+", ""),
        (r"\btránh cãi\b", "tranh cãi"),
        (r"\bTRÁNH CÃI\b", "TRANH CÃI"),
        (r"\bnó thuế\b", "nợ thuế"),
        (r"\bNÓ THUẾ\b", "NỢ THUẾ"),
        (r"\bvướng gì thì luật\b", "vướng gì theo luật"),
        (r"\bVƯỚNG GÌ THÌ LUẬT\b", "VƯỚNG GÌ THEO LUẬT"),
        (r"\btới đa\b", "tối đa"),
        (r"\bTỚI ĐA\b", "TỐI ĐA"),
        (r"\bsát nhập\b", "sáp nhập"),
        (r"\bSÁT NHẬP\b", "SÁP NHẬP"),
        (r"\bchuẩn đoán\b", "chẩn đoán"),
        (r"\bCHUẨN ĐOÁN\b", "CHẨN ĐOÁN"),
        (r"\bxử lí\b", "xử lý"),
        (r"\bXỬ LÍ\b", "XỬ LÝ"),
        (r"\bquản lí\b", "quản lý"),
        (r"\bQUẢN LÍ\b", "QUẢN LÝ"),
        (r"\bvô hình chung\b", "vô hình trung"),
        (r"\bVÔ HÌNH CHUNG\b", "VÔ HÌNH TRUNG"),
        (r"\bđường xá\b", "đường sá"),
        (r"\bĐƯỜNG XÁ\b", "ĐƯỜNG SÁ"),
        (r"\bxoay sở\b", "xoay xở"),
        (r"\bXOAY SỞ\b", "XOAY XỞ"),
        (r"\bdành giật\b", "giành giật"),
        (r"\bDÀNH GIẬT\b", "GIÀNH GIẬT"),
        (r"\bbổ xung\b", "bổ sung"),
        (r"\bBỔ XUNG\b", "BỔ SUNG"),
        (r"\bcọ sát\b", "cọ xát"),
        (r"\bCỌ SÁT\b", "CỌ XÁT"),
        (r"\bchín chu\b", "chỉn chu"),
        (r"\bCHÍN CHU\b", "CHỈN CHU"),
        (r"\bdư giả\b", "dư dả"),
        (r"\bDƯ GIẢ\b", "DƯ DẢ"),
        (r"\bđọc giả\b", "độc giả"),
        (r"\bĐỌC GIẢ\b", "ĐỘC GIẢ"),
        (r"\blãng mạng\b", "lãng mạn"),
        (r"\bLÃNG MẠNG\b", "LÃNG MẠN"),
        (r"\bphố xá\b", "phố sá"),
        (r"\bPHỐ XÁ\b", "PHỐ SÁ"),
        (r"\bsơ xuất\b", "sơ suất"),
        (r"\bSƠ XUẤT\b", "SƠ SUẤT"),
        (r"\bsuôn xẻ\b", "suôn sẻ"),
        (r"\bSUÔN XẺ\b", "SUÔN SẺ"),
        (r"\btựu chung\b", "tựu trung"),
        (r"\bTỰU CHUNG\b", "TỰU TRUNG"),
        (r"\bsuất sắc\b", "xuất sắc"),
        (r"\bSUẤT SẮC\b", "XUẤT SẮC"),
        (r"\bgiãi bầy\b", "giãi bày"),
        (r"\bgiải bầy\b", "giãi bày"),
        (r"\bĐẦT THÊM\b", "HUY ĐỘNG THÊM"),
        (r"\bĐẤT THÊM\b", "HUY ĐỘNG THÊM"),
        (r"\bđầt thêm\b", "huy động thêm"),
        (r"\bđất thêm\b", "huy động thêm"),
        (r"\bDAO\s+LÀM\s+THỦNG\b", "DAO LAM THỦNG"),
        (r"\bdao\s+làm\s+thủng\b", "dao lam thủng"),
        (r"\bANS\s+AN\b", "ANSAN"),
        (r"\bLA\s+HET\b", "LA HÉT"),
        (r"\bĐANG\s+ĐÂU\b", "ĐANG Ở ĐÂU"),
        (r"\b(\d+(?:[\.,]\d+)?)\s*TỴ\b", r"\1 TỶ USD"),
        (r"\b(\d+(?:[\.,]\d+)?)\s*tỵ\b", r"\1 tỷ USD"),
        (r"\bpre-money\b", "trước vòng gọi vốn"),
        (r"\bpost-money\b", "sau vòng gọi vốn"),
        (r"\bcomputing capacity\b", "năng lực tính toán siêu máy tính"),
        (r"\bopportunistic\b", "chiến lược đón đầu cơ hội"),
        (r"\bdeal\b", "thương vụ"),
        (r"\bcác công ty AI private\b", "các công ty AI tư nhân"),
        (r"\bcông ty private\b", "công ty tư nhân"),
        (r"\bnhu cầu compute\b", "nhu cầu hạ tầng tính toán AI"),
        (r"\bbài toán compute\b", "bài toán hạ tầng tính toán"),
        (r"\boverstayers?\s+visa\b", "quá hạn visa"),
        (r"\bvisa\s+overstayers?\b", "quá hạn visa"),
        (r"\boverstayers?\b", "quá hạn lưu trú"),
        (r"\boverstay\b", "quá hạn lưu trú"),
        (r"\bconversion\s+rate\b", "tỷ lệ chuyển đổi"),
        (r"\bconversion\s+value\b", "giá trị chuyển đổi"),
        (r"\bconversions?\b", "tỷ lệ chuyển đổi"),
        (r"\borganic\s+clicks?\b", "lượt nhấp tự nhiên"),
        (r"\bbookings?\b", "lượt đặt dịch vụ"),
        (r"\bLÀM\s+GIẦU\b", "LÀM GIÀU"), (r"\blàm\s+giầu\b", "làm giàu"), (r"\bBẨN\s+THẢI\b", "BẨN THỈU"),
        (r"\bbẩn\s+thải\b", "bẩn thỉu"), (r"\bbức tranh toàn cảnh\b", "thực tế"), (r"\bhành trình đầy cảm hứng\b", "câu chuyện thực tế"), (r"\btrong bối cảnh hiện nay,?\s*", ""), (r"\bđáng chú ý là,?\s*", ""), (r"\bmột lần nữa khẳng định\b", "cho thấy"), (r"\bhồi chuông cảnh tỉnh\b", "lời nhắc nhở đắt giá"),
    ]
    for pat, repl in fast_replacements:
        cleaned = re.sub(pat, repl, cleaned, flags=re.IGNORECASE if not pat.isupper() else 0)

    if is_hook:
        cleaned = ensure_complete_vietnamese_hook(cleaned, full_title=context_text)

    # 2. Bắt buộc chạy cổng kiểm duyệt LLM cho 100% câu Text Hook trên ảnh/video (is_hook=True) và bài đăng dài (caption)
    if is_llm_refusal_or_meta_leak(cleaned):
        return ""
    if is_comment or (not is_hook and len(cleaned) < 280 and "\n\n" not in cleaned):
        return strip_comment_uppercase_headline(cleaned)
    import time as _time
    all_tiers_cooldown = (
        _time.time() < globals().get("_XAI_SKIP_UNTIL", 0.0)
        and _time.time() < globals().get("_DEEPSEEK_SKIP_UNTIL", 0.0)
        and _time.time() < globals().get("_OAUTH_SKIP_UNTIL", 0.0)
    )
    needs_llm_proofread = (
        not all_tiers_cooldown
        and (True if (is_hook and len(cleaned) >= 5) or (not is_hook and len(cleaned) > 60) else False)
    )

    if needs_llm_proofread:
        if is_hook:
            ctx_block = (
                f"NGỮ CẢNH BÀI VIẾT GỐC (bắt buộc bám sát 100%, cấm sửa lệch nghĩa):\n\"\"\"\n{context_text[:550]}\n\"\"\"\n\n"
                if context_text and context_text.strip()
                else ""
            )
            pr_prompt = (
                "Bạn là Tổng Biên tập Kiểm duyệt Chính tả & Ngữ nghĩa Tiếng Việt khắt khe nhất.\n"
                f"{ctx_block}"
                "Hãy kiểm tra câu tiêu đề ngắn (Text Hook) in trên khung ảnh/video dưới đây:\n"
                f"\"{cleaned}\"\n"
                "YÊU CẦU BẮT BUỘC:\n"
                "1. Sửa triệt để mọi từ viết sai chính tả, thiếu dấu tiếng Việt (ví dụ: 'LA HET' -> 'LA HÉT', 'ĐẦT THÊM' -> 'HUY ĐỘNG THÊM', 'DAO LÀM THỦNG' -> 'DAO LAM THỦNG'), viết tách tên địa danh sai (ví dụ: 'ANS AN' -> 'ANSAN'), hoặc thiếu giới từ làm câu ngô nghê ('ĐANG ĐÂU' -> 'ĐANG Ở ĐÂU').\n"
                "2. TUYỆT ĐỐI CẤM tự ý đổi các từ/cụm từ tiếng Việt đã đúng nghĩa trong ngữ cảnh bài gốc sang từ khác làm lệch nội dung (ví dụ: cấm đổi 'BÓNG GIÓ' thành 'CÁI BÓNG', cấm đổi 'DAO LAM' thành 'DAO LÀM', cấm đổi 'SUẤT ĂN' thành 'HỌC PHÍ/VÉ', cấm đổi 'KHỐI MÔ' thành 'KHỐI NHÀ'). Nếu câu đã đúng chính tả và khớp ngữ cảnh thì GIỮ NGUYÊN 100%.\n"
                "3. Đảm bảo câu TRỌN NGHĨA, RÕ NGHĨA 100%. Tuyệt đối KHÔNG để câu bị cắt cụt lửng lơ ở cuối (như '... ĐÔI TRẺ CÙNG HY', '... TẤN CÔNG CHO').\n"
                "4. Dịch các từ tiếng Anh pha tạp không cần thiết sang tiếng Việt, NHƯNG TUYỆT ĐỐI GIỮ NGUYÊN ĐƠN VỊ TIỀN TỆ BẢN ĐỊA/QUỐC TẾ (WON, YÊN, MAN, ĐÀI TỆ, USD).\n"
                "5. Chỉ trả về đúng câu kết quả IN HOA, tuyệt đối không giải thích, không dùng dấu ** hay ngoặc kép."
            )
            fixed = call_grok_chat(
                prompt=pr_prompt,
                system_prompt="Bạn là Giám đốc Kiểm duyệt Ngôn ngữ Tiếng Việt. Mọi tiêu đề trên ảnh phải chuẩn chính tả dấu thanh 100%, trung thành tuyệt đối với bài viết gốc và đọc lên hiểu ngay lập tức.",
                model=DEFAULT_FAST_MODEL,
                temperature=0.05,
                max_tokens=80,
                timeout=20,
            )
            if fixed:
                fixed_clean = strip_ai_editorial_preamble(fixed)
                fixed_clean = re.sub(r"[\*`\"\'“”‘’]+", "", fixed_clean).strip().upper()
                fixed_clean = re.sub(r"\s*[\(\[]\s*\d+\s*(?:KÝ\s*TỰ|TỪ|CHỮ|WORDS?|CHARS?)?[^\)\]]*[\)\]]?\s*$", "", fixed_clean, flags=re.IGNORECASE).strip()
                fixed_clean = ensure_complete_vietnamese_hook(fixed_clean, full_title=context_text)
                if 3 <= len(fixed_clean.split()) <= 12:
                    cleaned = fixed_clean
        else:
            pr_prompt = (
                "Bạn là Tổng Biên tập Kiểm duyệt Chính tả & Ngữ nghĩa Tiếng Việt kiêm Chuyên gia Khử Văn Mẫu AI (NOVA Humanizer VN).\n"
                "Hãy rà soát và hiệu đính bài viết Facebook dưới đây:\n\n"
                f"{cleaned}\n\n"
                "QUY TẮC KIỂM DUYỆT BẮT BUỘC:\n"
                "1. Sửa triệt để 100% các từ sai chính tả tiếng Việt, sai/thiếu dấu thanh, gõ tách chữ địa danh ('ANS AN' -> 'ANSAN') hoặc cụm từ tối nghĩa, ngô nghê.\n"
                "2. Dịch toàn bộ các từ tiếng Anh pha trộn lủng củng trong câu (như pre-money, post-money, computing capacity, opportunistic, compute, private, deal, overstayer...) sang thuật ngữ tiếng Việt chuẩn xác, tự nhiên, dễ hiểu (chỉ giữ lại các từ viết tắt quốc tế quen thuộc như AI, IPO, CEO, SME, Marketing, USD).\n"
                "3. Áp dụng chuẩn NOVA Humanizer VN: Xóa sạch các cụm từ sáo rỗng mùi máy móc ('bức tranh toàn cảnh', 'không chỉ... mà còn', 'trong bối cảnh hiện nay', 'hồi chuông cảnh tỉnh'), đan xen nhịp câu ngắn - dài tự nhiên như người thật kể chuyện. Giữ nguyên bố cục đoạn văn, các icon ở đầu mỗi đoạn (🔥, 🤖, 📌, 🔸, 💡, 💬, ❓, 👉), giữ nguyên năm 2026 (tuyệt đối không đổi 2026 thành 2024) và dòng #Hashtag cuối bài. Tuyệt đối KHÔNG thêm dấu ** hay ###.\n"
                "4. TUYỆT ĐỐI KHÔNG viết câu dẫn nhập như 'Bài viết đã được hiệu đính...', 'Dưới đây là bài viết...'. Chỉ xuất ra trực tiếp nội dung bài viết bắt đầu ngay bằng dòng tiêu đề."
            )
            fixed = call_grok_chat(
                prompt=pr_prompt,
                system_prompt="Bạn là Tổng Biên tập Kiểm duyệt Ngôn ngữ Tiếng Việt. Mọi bài viết qua tay bạn phải chuẩn chính tả 100%, thuần Việt, rõ nghĩa, mạch lạc. Không bao giờ viết câu dẫn nhập hay lời bình trước bài viết.",
                model=DEFAULT_FAST_MODEL,
                temperature=0.1,
                max_tokens=950,
                timeout=25,
            )
            if fixed and len(fixed.strip()) > 80 and not is_llm_refusal_or_meta_leak(fixed):
                cleaned = re.sub(r"[\*`]+", "", fixed.strip())
                cleaned = strip_ai_editorial_preamble(cleaned)

    if orig_has_2026 and "2024" in cleaned:
        cleaned = cleaned.replace("2024", "2026")

    return strip_ai_editorial_preamble(cleaned)


def fetch_grok_x_trend_candidates(
    page_type: str = "novatv01",
    pillar: str = "ai_tech",
    max_items: int = 2,
) -> List[Dict[str, Any]]:
    """Quét tin nóng thời gian thực trên mạng xã hội X (Twitter) và Web bằng Grok Live Search
    để bổ sung nguồn tin chất lượng cao cho 3 Fanpage (NOVA TV @novatv01, NOVA TV Hàn Quốc, Nova)."""
    import hashlib
    import time

    pillar_queries = {
        "ai_tech": "tin nóng mới nhất trong 24h qua trên X (Twitter) và thế giới về AI, OpenAI, робот, bán dẫn, công nghệ đột phá ứng dụng cho doanh nghiệp (kèm số liệu cụ thể)",
        "marketing": "xu hướng Marketing 4.0, chiến dịch quảng cáo viral, thương mại điện tử, hành vi người tiêu dùng hoặc AI Marketing mới nhất đang được bàn luận trên X và mạng xã hội",
        "case_study": "câu chuyện kinh doanh thực chiến, bài học thành công/thất bại của CEO, startup, tập đoàn lớn vừa công bố báo cáo hoặc gây chú ý trong 24h qua (kèm số liệu doanh thu/tăng trưởng)",
        "biz_solution": "giải pháp tối ưu vận hành doanh nghiệp SME, tự động hóa quy trình bằng AI Agent, cắt giảm chi phí và tăng năng suất làm việc mới nhất",
        "kr_expat": "tin nóng mới nhất hôm nay liên quan đến Hàn Quốc, tỷ giá KRW, chính sách visa lao động EPS, du học sinh và đời sống người Việt tại Hàn Quốc",
        "kr": "tin nóng mới nhất hôm nay liên quan đến Hàn Quốc, tỷ giá KRW, chính sách visa lao động EPS, du học sinh và đời sống người Việt tại Hàn Quốc",
        "jp_expat": "tin nóng mới nhất hôm nay liên quan đến Nhật Bản, tỷ giá đồng Yên (JPY), thực tập sinh, kỹ năng đặc định Tokutei, du học sinh và đời sống người Việt tại Nhật Bản (chỉ lấy tin Nhật Bản, tuyệt đối không lấy tin Hàn Quốc hay Đài Loan)",
        "jp": "tin nóng mới nhất hôm nay liên quan đến Nhật Bản, tỷ giá đồng Yên (JPY), thực tập sinh, kỹ năng đặc định Tokutei, du học sinh và đời sống người Việt tại Nhật Bản (chỉ lấy tin Nhật Bản, tuyệt đối không lấy tin Hàn Quốc hay Đài Loan)",
        "tw_expat": "tin nóng mới nhất hôm nay liên quan đến Đài Loan, tỷ giá Đài tệ (NTD), quy định Bộ Lao động Đài Loan, thời tiết bão/động đất tại Đài Loan, lao động và du học sinh Việt Nam tại Đài Loan (chỉ lấy tin Đài Loan, tuyệt đối không lấy tin Hàn Quốc hay Nhật Bản)",
        "tw": "tin nóng mới nhất hôm nay liên quan đến Đài Loan, tỷ giá Đài tệ (NTD), quy định Bộ Lao động Đài Loan, thời tiết bão/động đất tại Đài Loan, lao động và du học sinh Việt Nam tại Đài Loan (chỉ lấy tin Đài Loan, tuyệt đối không lấy tin Hàn Quốc hay Nhật Bản)",
        "vn_traffic": "tình huống giao thông đáng chú ý, quy định xử phạt giao thông mới hoặc câu chuyện đời sống tích cực đang lan truyền mạnh tại Việt Nam hôm nay",
    }
    q_topic = pillar_queries.get(pillar)
    if not q_topic:
        if page_type == "novatv_kr":
            q_topic = pillar_queries["kr_expat"]
        elif page_type == "nova":
            q_topic = pillar_queries["vn_traffic"]
        else:
            q_topic = pillar_queries["ai_tech"]

    query = (
        f"Hãy dùng công cụ tìm kiếm thời gian thực trên X (Twitter) và Web để tìm đúng {max_items} {q_topic}.\n"
        f"QUY TẮC NGÔN NGỮ BẮT BUỘC: Toàn bộ trường 'title' và 'summary' phải viết 100% bằng tiếng Việt chuẩn xác, dễ hiểu, tuyệt đối không pha trộn từ tiếng Anh như overstayer, conversion, deal, booking (phải dịch sang tiếng Việt như quá hạn visa, tỷ lệ chuyển đổi...).\n"
        f"Trả về kết quả dưới dạng mảng JSON hợp lệ (không bọc giải thích thừa) với cấu trúc:\n"
        f'[{{"title": "Tiêu đề 100% tiếng Việt sắc bén có con số/tên riêng", "summary": "Tóm tắt chi tiết 4-5 câu tiếng Việt đầy đủ số liệu, bối cảnh và bài học thực tế", "image_prompt": "Mô tả bằng tiếng Anh cảnh chụp báo chí thực tế minh họa cho bản tin này (không chữ)", "source_url": "Link nguồn X hoặc báo chí nếu có"}}]'
    )

    res = grok_live_search(query, model=DEFAULT_FAST_MODEL, timeout=45)
    raw = (res.get("content") or "").strip()
    if not raw:
        return []

    m = re.search(r"\[.*\]", raw, flags=re.DOTALL)
    json_str = m.group(0) if m else raw
    try:
        items = json.loads(json_str)
    except Exception:
        return []

    if not isinstance(items, list):
        return []

    now_ts = int(time.time())
    citations = res.get("citations") or []
    candidates: List[Dict[str, Any]] = []
    for idx, it in enumerate(items[:max_items]):
        if not isinstance(it, dict):
            continue
        title = str(it.get("title") or "").strip()
        summary = str(it.get("summary") or "").strip()
        img_prompt = str(it.get("image_prompt") or title).strip()
        src_url = str(it.get("source_url") or (citations[idx] if idx < len(citations) else "https://x.com")).strip()
        if len(title) < 15 or len(summary) < 40:
            continue
        if any(rm in f'{title} {summary}'.lower() for rm in [
            'không thể xác minh', 'chưa được xác minh', 'chưa thể xác minh',
            'không được cung cấp công cụ', 'phiên làm việc', 'quyền truy cập dữ liệu',
            'tìm kiếm trực tuyến', 'không có công cụ tìm kiếm', 'cannot verify', 'no access'
        ]):
            continue

        digest = hashlib.md5(title.lower().encode("utf-8")).hexdigest()[:10]
        pid = f"grok_x_{digest}"
        full_text = f"{title}\n\n{summary}"
        candidates.append({
            "post_id": pid,
            "url": src_url,
            "source_name": "Grok X Trend Radar",
            "source_page_url": "https://x.com",
            "market": pillar,
            "pillar": pillar,
            "creation_time": now_ts - idx * 60,
            "text": full_text,
            "fbids": [],
            "video_urls": [],
            "is_bg_card": False,
            "is_grok_x_trend": True,
            "image_prompt": img_prompt,
            "reactions": 450,
            "comments": 95,
            "shares": 60,
            "engagement_score": 1500,
            "b2b_score": 1850,
            "is_new": True,
        })

    return candidates


def main() -> None:
    parser = argparse.ArgumentParser(description="Nova xAI Grok Co-Processor CLI")
    parser.add_argument("--status", action="store_true", help="Kiểm tra trạng thái kết nối xAI Grok API")
    parser.add_argument("--prompt", type=str, default="", help="Gửi prompt tới Grok")
    parser.add_argument("--search", type=str, default="", help="Tìm kiếm tin nóng thời gian thực trên X/Twitter & Web")
    parser.add_argument("--model", type=str, default=DEFAULT_FAST_MODEL, help="Tên model Grok")
    args = parser.parse_args()

    if args.status:
        key = get_xai_api_key()
        if not key:
            print(json.dumps({"ok": False, "error": "Missing XAI_API_KEY"}, ensure_ascii=False))
            return
        headers = {"Authorization": f"Bearer {key}"}
        with httpx.Client(timeout=20, trust_env=False) as client:
            r = client.get(f"{XAI_BASE_URL}/models", headers=headers)
            models = [m.get("id") for m in r.json().get("data", [])] if r.status_code == 200 else []
        print(
            json.dumps(
                {
                    "ok": r.status_code == 200,
                    "status_code": r.status_code,
                    "fast_model": DEFAULT_FAST_MODEL,
                    "reasoning_model": DEFAULT_REASONING_MODEL,
                    "available_models": models,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.search:
        res = grok_live_search(args.search, model=args.model)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.prompt:
        out = call_grok_chat(args.prompt, model=args.model)
        print(out)


if __name__ == "__main__":
    main()
