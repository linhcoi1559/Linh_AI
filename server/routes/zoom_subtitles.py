# -*- coding: utf-8 -*-
"""
NOVA AI - Minimalist Conference Cabin & ChatGPT Live 2-Column Stage LED Hub.
Designed for VSMCamp & CSMOSummit 2026:
1. Clean, zero-clutter dark studio layout focused on 2-Column Split Screen (Tiếng Việt | Tiếng Trung Giản Thể).
2. Direct real-time bridge with ChatGPT Live Voice (VB-Cable) + DeepSeek 1-1 Auto-Fix fallback.
3. True full-viewport LED Stage Mode & Zoom Closed Caption injection.
"""

from __future__ import annotations
import os
import json
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger("zoom_subtitles")

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
try:
    from zoom_live_translator import (
        get_active_translator,
        ZoomLiveTranslator,
        _get_gtx_session,
        get_groq_keys_status,
        save_groq_api_keys,
        get_deepseek_key_status,
        save_deepseek_api_key,
        BASE_DIR,
    )
except ImportError:
    from server.zoom_live_translator import (
        get_active_translator,
        ZoomLiveTranslator,
        _get_gtx_session,
        get_groq_keys_status,
        save_groq_api_keys,
        get_deepseek_key_status,
        save_deepseek_api_key,
        BASE_DIR,
    )

_APP_ROOT = Path(__file__).resolve().parents[2]


def _get_latest_meeting_id() -> str:
    try:
        session_dir = _APP_ROOT / "data" / "zoom_sessions"
        token_files = list(session_dir.glob("token_*.txt"))
        if token_files:
            token_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            for tf in token_files:
                mid = tf.stem.replace("token_", "").replace(" ", "").replace("-", "")
                if mid and mid.isdigit():
                    return mid
    except Exception:
        pass
    return ""


def register(app: FastAPI) -> None:


    @app.get("/zoom-subtitles", response_class=HTMLResponse)
    async def get_zoom_subtitles_ui(request: Request) -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        vw = str(request.query_params.get("view") or "").strip().lower()
        if vw == "zh":
            return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)
        if vw == "vi":
            return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)
        return HTMLResponse(content=_render_subtitles_html(mid), status_code=200)

    @app.get("/zoom-live", response_class=HTMLResponse)
    async def get_zoom_live_alias(request: Request) -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        vw = str(request.query_params.get("view") or "").strip().lower()
        if vw == "zh":
            return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)
        if vw == "vi":
            return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)
        return HTMLResponse(content=_render_subtitles_html(mid), status_code=200)

    @app.get("/zoom-stage", response_class=HTMLResponse)
    async def get_zoom_stage_led_view(request: Request) -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        vw = str(request.query_params.get("view") or "").strip().lower()
        if vw == "zh":
            return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)
        if vw == "vi":
            return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)
        return HTMLResponse(content=_render_subtitles_html(mid), status_code=200)

    @app.get("/zoom-zh", response_class=HTMLResponse)
    async def get_zoom_zh_speaker_monitor() -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)

    @app.get("/zoom-stage-zh", response_class=HTMLResponse)
    async def get_zoom_stage_zh_alias() -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)

    @app.get("/zoom-vi", response_class=HTMLResponse)
    async def get_zoom_vi_speaker_monitor() -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)

    @app.get("/zoom-stage-vi", response_class=HTMLResponse)
    async def get_zoom_stage_vi_alias() -> HTMLResponse:
        mid = _get_latest_meeting_id()
        get_active_translator(meeting_id=mid).record_web_activity()
        return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)

    @app.get("/api/zoom/tts")
    async def api_zoom_tts(text: str = "", lang: str = "zh-CN", meeting_id: str = "") -> Response:
        """
        Zero-cost Neural Voice 1-to-1 TTS stream with Anti-Echo Loopback Guard.
        Automatically mutes WASAPI Loopback while speaking so the AI never re-captures its own voice.
        """
        clean_text = (text or "").strip()
        if not clean_text:
            return Response(content=b"", media_type="audio/mpeg", status_code=204)
        mid = (meeting_id or _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        try:
            translator = get_active_translator(meeting_id=mid)
            est_dur = max(2.2, min(14.0, len(clean_text) * 0.16 + 1.4))
            translator.mute_loopback_for(est_dur)
        except Exception:
            pass
        try:
            sess = _get_gtx_session()
            r = sess.get(
                "https://translate.googleapis.com/translate_tts",
                params={"ie": "UTF-8", "client": "tw-ob", "tl": lang, "q": clean_text[:200]},
                timeout=3.5,
            )
            if r.status_code == 200 and r.content:
                return Response(
                    content=r.content,
                    media_type="audio/mpeg",
                    headers={"Cache-Control": "public, max-age=3600"},
                )
        except Exception:
            pass
        return Response(content=b"", media_type="audio/mpeg", status_code=204)

    @app.get("/api/zoom/chatgpt-bridge.js")
    async def api_chatgpt_bridge_js() -> Response:
        js_path = _APP_ROOT / "tools" / "chatgpt_live_bridge" / "bridge.js"
        if not js_path.exists():
            js_path = BASE_DIR / "tools" / "chatgpt_live_bridge" / "bridge.js"
        content = js_path.read_text(encoding="utf-8") if js_path.exists() else ""
        return Response(
            content=content,
            media_type="application/javascript",
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Private-Network": "true",
            },
        )

    @app.options("/api/zoom/chatgpt-bridge")
    async def api_chatgpt_bridge_options() -> Response:
        return Response(
            content=b"",
            status_code=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
                "Access-Control-Allow-Private-Network": "true",
            },
        )

    @app.post("/api/zoom/chatgpt-bridge")
    async def api_chatgpt_bridge(request: Request) -> JSONResponse:
        """
        Receives live conversation turns directly from the ChatGPT Live Voice Web Orb (chatgpt.com)
        and pushes them onto the 2-Column Stage LED Screen (/zoom-stage) + Zoom CC.
        """
        cors_headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Private-Network": "true",
        }
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            return JSONResponse(content={"success": False, "error": "Invalid JSON"}, status_code=400, headers=cors_headers)

        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()

        translator = get_active_translator(meeting_id=meeting_id)

        action = str(body.get("action") or "").strip()
        if action == "pull_zoom_audio":
            since_id = int(body.get("since_id") or 0)
            audio_b64, next_id = translator.pull_zoom_speaker_pcm_since(since_id)
            return JSONResponse(
                content={"success": True, "audio_b64": audio_b64, "next_id": next_id},
                status_code=200,
                headers=cors_headers,
            )

        user_text = str(body.get("user_text") or "").strip()
        assistant_text = str(body.get("assistant_text") or "").strip()
        single_text = str(body.get("text") or "").strip()
        translator.last_bridge_push_ts = time.time()

        if single_text and not (user_text and assistant_text):
            res = translator.push_subtitle(text=single_text, speaker="ChatGPT Live")
            return JSONResponse(content=res, status_code=200, headers=cors_headers)

        primary = assistant_text or user_text
        if not primary:
            return JSONResponse(content={"success": False, "error": "Empty turn"}, status_code=400, headers=cors_headers)

        def _has_cjk(s: str) -> bool:
            return any("\u4e00" <= ch <= "\u9fff" for ch in s)

        if user_text and assistant_text:
            if _has_cjk(user_text) and not _has_cjk(assistant_text):
                zh_val, vi_val, s_lang = user_text, assistant_text, "zh"
            elif _has_cjk(assistant_text) and not _has_cjk(user_text):
                vi_val, zh_val, s_lang = user_text, assistant_text, "vi"
            else:
                res = translator.push_subtitle(text=assistant_text, speaker="ChatGPT Live")
                return JSONResponse(content=res, status_code=200, headers=cors_headers)

            with translator._lock:
                seq_num = translator.seq
                translator.seq = seq_num + 1
                translator._save_seq(translator.seq)
                fmt = f"[VI] {vi_val}\n[ZH] {zh_val}"
                record = {
                    "seq": seq_num,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "speaker": "ChatGPT Live 1-1",
                    "source_lang": s_lang,
                    "target_lang": "zh" if s_lang == "vi" else "vi",
                    "trilingual": True,
                    "vi": vi_val,
                    "en": "",
                    "zh": zh_val,
                    "original": user_text,
                    "translated": assistant_text,
                    "formatted": fmt,
                    "translate_ms": 15.0,
                    "latency_ms": 15.0,
                    "ai_refined": True,
                    "refine_ver": 2,
                    "status": "sent",
                }
                translator.history.append(record)
            if hasattr(translator, "notify_stream_update"):
                translator.notify_stream_update()
            return JSONResponse(content={"success": True, **record}, status_code=200, headers=cors_headers)

        res = translator.push_subtitle(text=primary, speaker="ChatGPT Live")
        return JSONResponse(content=res, status_code=200, headers=cors_headers)

    @app.post("/api/zoom/live-push")
    async def api_live_push(request: Request) -> JSONResponse:
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            return JSONResponse(content={"success": False, "error": "Invalid JSON body"}, status_code=400)

        text = (body.get("text") or "").strip()
        if not text:
            return JSONResponse(content={"success": False, "error": "Empty text provided"}, status_code=400)

        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        source_lang = str(body.get("source_lang") or "auto").strip().lower()
        target_lang = str(body.get("target_lang") or "all").strip().lower()
        bilingual = bool(body.get("bilingual", True))
        trilingual = bool(body.get("trilingual", target_lang in ("all", "trilingual", "multi", "3way")))
        speaker = str(body.get("speaker") or "Speaker").strip()
        caption_url = str(body.get("caption_url") or "").strip()

        translator = get_active_translator(
            meeting_id=meeting_id,
            caption_url=caption_url,
            source_lang=source_lang,
            target_lang=target_lang,
            bilingual=bilingual,
            trilingual=trilingual
        )

        res = translator.push_subtitle(
            text=text,
            source_lang=source_lang,
            target_lang=target_lang,
            speaker=speaker,
            trilingual=trilingual
        )

        return JSONResponse(content=res, status_code=200 if res.get("success") else 500)

    @app.get("/api/zoom/status/{meeting_id}")
    async def api_meeting_status(meeting_id: str) -> JSONResponse:
        translator = get_active_translator(meeting_id=meeting_id)
        has_url = bool(translator.caption_url)
        groq_st = get_groq_keys_status()
        return JSONResponse(content={
            "meeting_id": translator.meeting_id,
            "has_caption_url": has_url,
            "caption_url_masked": translator.caption_url[:35] + "..." if has_url else "",
            "seq": translator.seq,
            "history_count": len(translator.history),
            "source_lang": translator.source_lang,
            "target_lang": translator.target_lang,
            "bilingual": translator.bilingual,
            "trilingual": translator.trilingual,
            "loopback_running": getattr(translator, "_loopback_running", False),
            "voice_into_zoom": getattr(translator, "voice_into_zoom_enabled", False),
            "loopback_device": getattr(translator, "loopback_device_name", ""),
            "loopback_rec_lang": getattr(translator, "loopback_rec_lang", "auto"),
            "loopback_rms": getattr(translator, "loopback_rms", 0),
            "stt_engine": getattr(translator, "last_stt_engine", "groq-whisper-v3-turbo" if groq_st.get("enabled") else "google-3way"),
            "groq_status": groq_st,
            "deepseek_status": get_deepseek_key_status(),
            "last_loopback_text": getattr(translator, "last_loopback_text", ""),
            "stream_version": getattr(translator, "stream_version", 0),
            "recent_items": translator.history[-10:] if translator.history else []
        })

    @app.get("/api/zoom/stream/{meeting_id}")
    async def api_meeting_sse_stream(meeting_id: str, request: Request) -> StreamingResponse:
        """
        Ultra-low-latency Server-Sent Events (SSE) push channel (~15ms delivery over HTTP/2 Cloudflare Tunnel).
        Eliminates 250ms polling wait while periodically streaming live RMS meter ticks and loopback device status.
        Auto Wake-on-Web: keeps loopback alive while viewers are connected.
        """
        import asyncio
        translator = get_active_translator(meeting_id=meeting_id)
        translator.record_web_activity()
        translator.active_web_viewers = getattr(translator, "active_web_viewers", 0) + 1

        async def _event_gen():
            last_ver = -1
            try:
                while True:
                    if await request.is_disconnected():
                        break
                    translator.record_web_activity()
                    cur_ver = getattr(translator, "stream_version", 0)
                    is_first_frame = last_ver < 0
                    if not is_first_frame and cur_ver <= last_ver:
                        cur_ver = await asyncio.to_thread(translator.wait_for_stream_update, last_ver, 0.85)
                    last_ver = cur_ver
                    payload: Dict[str, Any] = {
                        "stream_version": cur_ver,
                        "history_count": len(translator.history),
                        "loopback_running": getattr(translator, "_loopback_running", False),
                        "loopback_device": getattr(translator, "loopback_device_name", ""),
                        "loopback_rms": getattr(translator, "loopback_rms", 0),
                        "manual_paused": getattr(translator, "manual_paused", False),
                        "active_viewers": getattr(translator, "active_web_viewers", 0),
                        "recent_items": translator.history[-8:] if translator.history else [],
                    }
                    if is_first_frame:
                        payload["groq_status"] = get_groq_keys_status()
                        payload["deepseek_status"] = get_deepseek_key_status()
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            finally:
                translator.active_web_viewers = max(0, getattr(translator, "active_web_viewers", 1) - 1)
                translator.record_web_activity()

        return StreamingResponse(
            _event_gen(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/zoom/set-deepseek-key")
    async def api_set_deepseek_key(request: Request) -> JSONResponse:
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            return JSONResponse(content={"success": False, "error": "Invalid JSON"}, status_code=400)
        raw_key = str(body.get("deepseek_key") or body.get("deepseek_api_key") or "").strip()
        st = save_deepseek_api_key(raw_key)
        return JSONResponse(content={"success": True, **st})

    @app.post("/api/zoom/set-groq-keys")
    async def api_set_groq_keys(request: Request) -> JSONResponse:
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            return JSONResponse(content={"success": False, "error": "Invalid JSON"}, status_code=400)
        raw_keys = str(body.get("groq_keys") or body.get("groq_api_key") or "").strip()
        st = save_groq_api_keys(raw_keys)
        raw_mid = str(body.get("meeting_id") or "").replace(" ", "").replace("-", "").strip()
        mid = raw_mid if raw_mid else _get_latest_meeting_id()
        try:
            translator = get_active_translator(meeting_id=mid)
            translator.last_stt_engine = "groq-whisper-v3-turbo" if st.get("enabled") else "google-3way"
        except Exception:
            pass
        return JSONResponse(content={"success": True, **st})

    @app.post("/api/zoom/loopback-toggle")
    async def api_loopback_toggle(request: Request) -> JSONResponse:
        body = await request.json()
        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        enable = body.get("enable")
        rec_lang = str(body.get("rec_lang") or "auto").strip()
        rms_threshold = int(body.get("rms_threshold") or 16)

        translator = get_active_translator(meeting_id=meeting_id)
        translator.record_web_activity()
        voice_into_zoom = body.get("voice_into_zoom")
        if voice_into_zoom is not None:
            translator.voice_into_zoom_enabled = bool(voice_into_zoom)
        is_running = getattr(translator, "_loopback_running", False)
        should_start = (not is_running) if enable is None else bool(enable)

        # Explicit user manual pause toggle
        manual_pause = body.get("manual_pause")
        if manual_pause is not None:
            translator.manual_paused = bool(manual_pause)
        elif enable is not None:
            translator.manual_paused = not bool(enable)
        else:
            translator.manual_paused = is_running

        if should_start:
            translator.loopback_rec_lang = rec_lang
            res = translator.start_loopback_stream(rec_lang=rec_lang, rms_threshold=rms_threshold)
        else:
            res = translator.stop_loopback_stream()
        res["manual_paused"] = translator.manual_paused
        return JSONResponse(content=res)

    @app.post("/api/zoom/allocate-seq")
    async def api_allocate_stream_seq(request: Request) -> JSONResponse:
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            body = {}
        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        translator = get_active_translator(meeting_id=meeting_id)
        return JSONResponse(content={"success": True, "seq": translator.allocate_stream_seq()})

    @app.post("/api/zoom/audio-stream-chunk")
    async def api_audio_stream_chunk(request: Request) -> JSONResponse:
        import base64
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            return JSONResponse(content={"success": False, "error": "Invalid JSON"}, status_code=400)

        wav_b64 = (body.get("wav_b64") or "").strip()
        if not wav_b64:
            return JSONResponse(content={"success": False, "error": "Empty audio chunk"}, status_code=400)

        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        preferred_lang = str(body.get("preferred_lang") or "auto").strip()
        is_partial = bool(body.get("is_partial", False))
        frames_len = int(body.get("frames_len") or 0)
        client_seq = body.get("seq")
        speaker = str(body.get("speaker") or "Web Online Audio").strip()

        try:
            wav_bytes = base64.b64decode(wav_b64)
        except Exception as e:
            return JSONResponse(content={"success": False, "error": f"Base64 decode error: {e}"}, status_code=400)

        translator = get_active_translator(meeting_id=meeting_id)
        res = translator.process_browser_stream_chunk(
            wav_bytes=wav_bytes,
            client_seq=int(client_seq) if client_seq else None,
            is_partial=is_partial,
            frames_len=frames_len,
            preferred_lang=preferred_lang,
            speaker=speaker,
        )
        return JSONResponse(content=res, status_code=200)

    @app.post("/api/zoom/audio-chunk")
    async def api_audio_chunk(request: Request) -> JSONResponse:
        import base64
        try:
            body: Dict[str, Any] = await request.json()
        except Exception:
            return JSONResponse(content={"success": False, "error": "Invalid JSON"}, status_code=400)

        wav_b64 = (body.get("wav_b64") or "").strip()
        if not wav_b64:
            return JSONResponse(content={"success": False, "error": "Empty audio chunk"}, status_code=400)

        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        preferred_lang = str(body.get("preferred_lang") or "auto").strip()
        auto_multi = bool(body.get("auto_multi", True))
        caption_url = str(body.get("caption_url") or "").strip()
        source_lang = str(body.get("source_lang") or "auto").strip().lower()
        target_lang = str(body.get("target_lang") or "all").strip().lower()
        trilingual = bool(body.get("trilingual", target_lang in ("all", "trilingual", "multi", "3way")))

        try:
            wav_bytes = base64.b64decode(wav_b64)
        except Exception as e:
            return JSONResponse(content={"success": False, "error": f"Base64 decode error: {e}"}, status_code=400)

        translator = get_active_translator(
            meeting_id=meeting_id,
            caption_url=caption_url,
            source_lang=source_lang,
            target_lang=target_lang,
            trilingual=trilingual
        )
        res = translator.process_wav_bytes_and_push(
            wav_bytes=wav_bytes,
            preferred_lang=preferred_lang,
            auto_multi=auto_multi,
            speaker="Laptop Zoom Audio"
        )
        return JSONResponse(content=res, status_code=200)

    @app.post("/api/zoom/set-mode")
    async def api_set_mode(request: Request) -> JSONResponse:
        body = await request.json()
        raw_mid = body.get("meeting_id")
        meeting_id = str(raw_mid if raw_mid is not None else _get_latest_meeting_id()).replace(" ", "").replace("-", "").strip()
        source_lang = str(body.get("source_lang") or "auto").strip().lower()
        target_lang = str(body.get("target_lang") or "all").strip().lower()
        bilingual = bool(body.get("bilingual", True))
        trilingual = bool(body.get("trilingual", target_lang in ("all", "trilingual", "multi", "3way")))

        translator = get_active_translator(
            meeting_id=meeting_id,
            source_lang=source_lang,
            target_lang=target_lang,
            bilingual=bilingual,
            trilingual=trilingual
        )
        return JSONResponse(content={
            "success": True,
            "meeting_id": meeting_id,
            "source_lang": translator.source_lang,
            "target_lang": translator.target_lang,
            "trilingual": translator.trilingual
        })

    @app.post("/api/zoom/set-token")
    async def api_set_token(request: Request) -> JSONResponse:
        import urllib.parse
        body = await request.json()
        token = str(body.get("token") or body.get("caption_url") or "").strip()
        if not token:
            return JSONResponse(content={"success": False, "error": "Token is empty"}, status_code=400)

        raw_mid = str(body.get("meeting_id") or "").replace(" ", "").replace("-", "").strip()
        try:
            parsed = urllib.parse.urlparse(token)
            qs = urllib.parse.parse_qs(parsed.query)
            if "id" in qs and qs["id"][0].strip().isdigit():
                raw_mid = qs["id"][0].strip()
        except Exception:
            pass

        meeting_id = raw_mid if raw_mid else _get_latest_meeting_id()
        translator = get_active_translator(meeting_id=meeting_id, caption_url=token)
        translator._save_token(token)
        return JSONResponse(content={
            "success": True,
            "meeting_id": meeting_id,
            "token_saved": True
        })

    @app.get("/api/zoom/transcript/{meeting_id}")
    async def api_download_transcript(meeting_id: str) -> Response:
        translator = get_active_translator(meeting_id=meeting_id)
        file_path = translator.export_transcript()
        content = Path(file_path).read_text(encoding="utf-8")
        filename = f"zoom_transcript_{meeting_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        return PlainTextResponse(
            content=content,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )


def _render_subtitles_html(active_meeting_id: str = "84818197609") -> str:
    """Minimalist, neutral-dark 2-Column Conference Stage LED Hub (Pure Zoom Audio -> LED Subtitles)."""
    html = r"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Dịch Cabin Song Ngữ 2 Cột — VSMCamp & CSMOSummit 2026</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background-color: #111315;
      color: #f3f4f6;
      margin: 0;
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .panel-card {
      background-color: #1a1d21;
      border: 1px solid #2b2f36;
    }
    .panel-card-right {
      background-color: #21252b;
      border: 1px solid #323741;
    }
    .btn-neutral {
      background-color: #1f2329;
      border: 1px solid #323741;
      color: #e5e7eb;
      transition: background-color 0.15s, border-color 0.15s;
    }
    .btn-neutral:hover {
      background-color: #2a2f37;
      border-color: #4b5563;
    }
    .btn-active-mode {
      background-color: #2563eb;
      border: 1px solid #3b82f6;
      color: #ffffff;
    }
  </style>
</head>
<body>

  <!-- 1. TOP MINIMALIST CONTROL BAR -->
  <header id="topBar" class="px-5 py-3 bg-[#15171a] border-b border-[#262930] flex flex-wrap items-center justify-between gap-3 shrink-0">
    <!-- Brand & Status -->
    <div class="flex items-center gap-3">
      <div class="w-2.5 h-2.5 rounded-full bg-emerald-400" id="statusDot"></div>
      <span class="font-bold text-sm tracking-tight text-white">MÀN LED DỊCH SONG NGỮ</span>
      <button type="button" id="pauseLoopbackBtn" onclick="togglePauseLoopback()" class="px-2.5 py-1 rounded-md text-xs font-semibold bg-[#1a1d24] border border-[#323741] text-amber-300 hover:bg-[#252a35] transition" title="Tạm dừng hoặc tiếp tục thu âm">
        ⏸ Tạm dừng thu
      </button>
      <span class="text-xs text-neutral-400 hidden xl:inline" id="connStatus">Đang chuẩn bị âm thanh...</span>
    </div>

    <!-- Mode Switcher: 1. Pure LED Subtitle via Zoom (Default, No Voice) | 2. ChatGPT Live | 3. Voice-into-Zoom -->
    <div class="flex items-center bg-[#111315] p-1 rounded-lg border border-[#262930] gap-1">
      <button type="button" id="modeLedOnlyBtn" onclick="switchCabinMode('led_only')" class="px-3 py-1.5 rounded-md text-xs font-semibold btn-active-mode" title="Bắt trực tiếp âm thanh từ Zoom qua Whisper v3-Turbo + DeepSeek V3 và chỉ chiếu phụ đề 2 cột lên màn LED (Không phát tiếng)">
        🖥️ 1. Phụ đề LED qua Zoom (Tắt Voice)
      </button>
      <button type="button" id="modeChatgptBtn" onclick="switchCabinMode('chatgpt')" class="px-2.5 py-1.5 rounded-md text-xs font-medium text-neutral-300 hover:text-white" title="Dùng kèm Quả cầu ChatGPT Live">
        🔵 2. ChatGPT Live
      </button>
      <button type="button" id="modeInternalBtn" onclick="switchCabinMode('internal')" class="px-2.5 py-1.5 rounded-md text-xs font-medium text-neutral-300 hover:text-white" title="Tự động đọc giọng dịch vào phòng Zoom">
        🔊 3. Có Đọc Voice
      </button>
    </div>

    <!-- Right Utilities -->
    <div class="flex flex-wrap items-center gap-2">
      <select id="recLangSelect" onchange="changeRecLang(this.value)" class="px-2.5 py-1.5 rounded-lg bg-[#111315] border border-[#323741] text-xs font-semibold text-sky-300 focus:outline-none focus:border-sky-500 cursor-pointer" title="Khóa ngôn ngữ diễn giả đang nói để đạt độ chính xác 99.5% & tốc độ bắt tức thì">
        <option value="auto">🌐 Tự nhận diện (Việt ⇄ Trung)</option>
        <option value="vi-VN">🇻🇳 Đang nói Tiếng Việt (Chuẩn 100%)</option>
        <option value="zh-CN">🇨🇳 Đang nói Tiếng Trung (Chuẩn 100%)</option>
      </select>
      <button type="button" id="webAudioBtn" onclick="toggleWebAudioModal()" class="btn-neutral px-2.5 py-1.5 rounded-lg text-xs font-semibold text-amber-300 border-amber-500/40" title="Thu âm trực tiếp trên Trình duyệt Web (Dùng khi mở link Online nova.novamedia.vn trên máy bất kỳ)">
        🌐 Thu âm Web
      </button>
      <button type="button" onclick="openViSpeakerScreen()" class="btn-neutral px-2.5 py-1.5 rounded-lg text-xs font-semibold text-emerald-300 border-emerald-500/40" title="Mở trang riêng chỉ hiển thị 100% lời dịch Tiếng Việt cỡ lớn">
        🇻🇳 Màn Tiếng Việt ↗
      </button>
      <button type="button" onclick="openZhSpeakerScreen()" class="btn-neutral px-2.5 py-1.5 rounded-lg text-xs font-semibold text-rose-300 border-rose-500/40" title="Mở trang riêng chỉ hiển thị lời dịch Tiếng Trung cho màn hình / iPad của diễn giả Trung Quốc">
        🇨🇳 Màn Diễn Giả Trung ↗
      </button>
      <button type="button" id="sttEngineBadge" onclick="toggleSettingsModal()" class="px-2.5 py-1.5 rounded-lg bg-[#111315] border border-[#2b2f36] text-xs font-medium text-emerald-400 inline-flex items-center gap-1.5 hover:border-emerald-500/60 transition" title="Bấm để cấu hình Groq Whisper Large-v3-Turbo API Key">
        🎯 Whisper / STT: Đang kiểm tra...
      </button>
      <button type="button" id="enToggleBtn" onclick="toggleEnglishSub()" class="btn-neutral px-2.5 py-1.5 rounded-lg text-xs font-medium" title="Ẩn/Hiện dòng phụ Tiếng Anh">
        🇬🇧 EN: TẮT
      </button>
      <div class="flex items-center rounded-lg overflow-hidden border border-[#323741]">
        <button type="button" onclick="adjustStageFont(-4)" class="px-2.5 py-1.5 bg-[#1f2329] hover:bg-[#2a2f37] text-xs font-bold text-neutral-200" title="Giảm cỡ chữ">A-</button>
        <button type="button" onclick="adjustStageFont(4)" class="px-2.5 py-1.5 bg-[#1f2329] hover:bg-[#2a2f37] text-xs font-bold text-neutral-200 border-l border-[#323741]" title="Tăng cỡ chữ">A+</button>
      </div>
      <button type="button" onclick="toggleSettingsModal()" class="btn-neutral px-3 py-1.5 rounded-lg text-xs font-medium">
        ⚙️ Cài đặt
      </button>
      <button type="button" id="fullscreenBtn" onclick="toggleStageFullscreen()" class="px-3.5 py-1.5 rounded-lg bg-white hover:bg-neutral-200 text-neutral-950 text-xs font-bold transition">
        ⛶ Phóng to Màn LED
      </button>
    </div>
  </header>

  <!-- 2. MAIN 2-COLUMN SPLIT-SCREEN STAGE BOARD (Fills Viewport) -->
  <main class="flex-1 p-4 md:p-6 flex flex-col min-h-0">
    <!-- Language Header Bar (Matches BTC Reference Image) -->
    <div class="grid grid-cols-2 gap-4 mb-3 shrink-0">
      <div class="px-4 py-2.5 rounded-lg panel-card flex items-center justify-between">
        <span class="text-sm font-semibold text-sky-400">Tiếng Việt</span>
        <span id="leftModeTag" class="text-[11px] text-neutral-400 font-mono">Tự nhận diện Việt ⇄ Trung</span>
      </div>
      <div class="px-4 py-2.5 rounded-lg panel-card flex items-center justify-between">
        <span class="text-sm font-semibold text-sky-400">Tiếng Trung (Giản Thể)</span>
        <span id="stageAiStatus" class="text-[11px] text-emerald-400 font-mono">Sẵn sàng</span>
      </div>
    </div>

    <!-- 2 Equal Columns: Left = Vietnamese, Right = Simplified Chinese -->
    <div class="flex-1 grid grid-cols-1 md:grid-cols-2 gap-4 min-h-0">
      <!-- Left Column: Tiếng Việt -->
      <section class="panel-card rounded-xl p-6 md:p-8 flex flex-col justify-between overflow-y-auto">
        <div class="space-y-4">
          <div id="stageViPrev" class="text-base md:text-lg text-neutral-400 space-y-2 leading-relaxed"></div>
          <div id="stageViMain" style="font-size: 34px; line-height: 1.38;" class="font-semibold text-white tracking-tight break-words">
            Xin chào các bạn. Rất vui được xuất hiện trong sân khấu của VSMCamp ngày hôm nay.
          </div>
        </div>
        <div class="pt-4 mt-4 border-t border-[#2b2f36] flex items-center justify-between text-neutral-400 text-xs shrink-0">
          <button type="button" onclick="copyStageText('vi')" class="hover:text-white transition flex items-center gap-1.5">
            <span>📋</span> <span>Sao chép Tiếng Việt</span>
          </button>
          <span id="stageSeqLabel" class="font-mono text-neutral-500">VSMCamp &amp; CSMOSummit 2026</span>
        </div>
      </section>

      <!-- Right Column: Tiếng Trung (Giản Thể) -->
      <section class="panel-card-right rounded-xl p-6 md:p-8 flex flex-col justify-between overflow-y-auto">
        <div class="space-y-4">
          <div id="stageZhPrev" class="text-base md:text-lg text-neutral-400 space-y-2 leading-relaxed"></div>
          <div id="stageZhMain" style="font-size: 34px; line-height: 1.38;" class="font-semibold text-white tracking-wide break-words">
            大家好。很高兴今天能来到 VSMCamp 的舞台上。
          </div>
          <div id="stageEnSub" style="display: none;" class="text-sm md:text-base text-neutral-300 pt-3 border-t border-[#323741]">
            Hello everyone. Very glad to be on the stage of VSMCamp today.
          </div>
        </div>
        <div class="pt-4 mt-4 border-t border-[#323741] flex items-center justify-between text-neutral-400 text-xs shrink-0">
          <div class="flex items-center gap-4">
            <button type="button" onclick="copyStageText('zh')" class="hover:text-white transition flex items-center gap-1.5">
              <span>📋</span> <span>Sao chép Tiếng Trung</span>
            </button>
          </div>
          <button type="button" onclick="clearStageScreen()" class="hover:text-rose-400 transition">
            Xóa màn hình
          </button>
        </div>
      </section>
    </div>
  </main>

  <!-- 3. COMPACT BOTTOM BAR (Quick Manual Input + History Drawer Toggle) -->
  <footer id="bottomBar" class="px-5 py-2.5 bg-[#15171a] border-t border-[#262930] flex flex-wrap items-center justify-between gap-3 shrink-0">
    <div class="flex items-center gap-2 flex-1 max-w-2xl">
      <input id="testInput" type="text" placeholder="Gõ câu thông báo hoặc test dịch nhanh lên màn hình LED (Enter để gửi)..." class="flex-1 px-3 py-1.5 bg-[#111315] border border-[#2b2f36] rounded-lg text-xs text-white focus:outline-none focus:border-neutral-500" onkeydown="if(event.key==='Enter') sendManualTest()">
      <button type="button" onclick="sendManualTest()" class="btn-neutral px-3.5 py-1.5 rounded-lg text-xs font-semibold">
        Hiển thị
      </button>
    </div>
    <div class="flex items-center gap-3 text-xs text-neutral-400">
      <span id="zoomRmsIndicator" class="font-mono text-[11px] text-neutral-400">🎙️ Tín hiệu Zoom: 0</span>
      <span>Đã dịch: <b id="totalSentCount" class="text-white font-mono">0</b> câu</span>
      <button type="button" onclick="toggleHistoryModal()" class="btn-neutral px-3 py-1.5 rounded-lg text-xs">
        💬 Lịch sử
      </button>
      <button type="button" onclick="downloadTranscript()" class="btn-neutral px-3 py-1.5 rounded-lg text-xs">
        📥 Xuất biên bản .md
      </button>
    </div>
  </footer>

  <!-- 4. SETTINGS MODAL (Hidden by default to keep main screen 100% clean) -->
  <div id="settingsModal" class="hidden fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
    <div class="bg-[#181a1f] border border-[#2e323b] rounded-xl max-w-xl w-full p-6 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between border-b border-[#2b2f36] pb-3">
        <h2 class="text-sm font-bold text-white">⚙️ Cài đặt AI Cabin (DeepSeek V3 · Groq Whisper v3-Turbo · Zoom)</h2>
        <button type="button" onclick="toggleSettingsModal()" class="text-neutral-400 hover:text-white text-lg leading-none">✕</button>
      </div>

      <!-- DeepSeek V3 API Key (Stage-2 Conference Interpreter) -->
      <div class="p-3.5 rounded-lg bg-[#111315] border border-sky-500/35 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-sky-400">🧠 DeepSeek V3 API Key (Chuốt Dịch Trung ⇄ Việt Chuẩn Cabin 98%)</span>
          <a href="https://platform.deepseek.com/api_keys" target="_blank" rel="noopener" class="text-[11px] text-sky-400 hover:underline">Lấy key tại platform.deepseek.com ↗</a>
        </div>
        <p class="text-[11px] text-neutral-400 leading-relaxed">
          Dán mã <code class="text-sky-300">sk-...</code> để bật AI tầng 2 đối chiếu ngữ cảnh 5 câu, sửa từ đồng âm chữ Hán &amp; chuốt văn phong hội nghị. <i>(Nếu chưa có DeepSeek mà đã dán Groq bên dưới, hệ thống tự dùng luôn Groq Llama-70B miễn phí để chuốt câu!)</i>
        </p>
        <div id="deepseekSavedStatus" class="text-[11px] font-mono text-neutral-300">Trạng thái: Đang kiểm tra...</div>
        <input id="deepseekKeyInput" type="password" autocomplete="off" placeholder="sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" class="w-full px-3 py-2 bg-[#181a1f] border border-[#2b2f36] rounded-lg text-xs font-mono text-sky-200 focus:outline-none focus:border-sky-500">
      </div>

      <!-- Groq Whisper Large-v3-Turbo API Keys -->
      <div class="p-3.5 rounded-lg bg-[#111315] border border-emerald-500/30 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-emerald-400">🎯 Groq Whisper Large-v3-Turbo API Key (Miễn phí · Chuẩn 98%)</span>
          <a href="https://console.groq.com/keys" target="_blank" rel="noopener" class="text-[11px] text-sky-400 hover:underline">Lấy key miễn phí tại console.groq.com ↗</a>
        </div>
        <p class="text-[11px] text-neutral-400 leading-relaxed">
          Dán 1 hoặc 2–3 key <code class="text-emerald-300">gsk_...</code> (mỗi dòng 1 key hoặc cách nhau dấu phẩy) để hệ thống tự động xoay vòng không bao giờ hết hạn mức. Nếu để trống, hệ thống tự chạy STT đa luồng dự phòng.
        </p>
        <div id="groqSavedStatus" class="text-[11px] font-mono text-neutral-300">Trạng thái: Đang kiểm tra...</div>
        <textarea id="groqKeysInput" rows="2" placeholder="gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxx&#10;gsk_yyyyyyyyyyyyyyyyyyyyyyyyyyyy" class="w-full p-2.5 bg-[#181a1f] border border-[#2b2f36] rounded-lg text-xs font-mono text-emerald-200 focus:outline-none focus:border-emerald-500"></textarea>
      </div>

      <!-- Pure Zoom Audio Guide -->
      <div class="p-3.5 rounded-lg bg-[#111315] border border-[#2b2f36] space-y-1.5 text-xs text-neutral-300">
        <div class="font-semibold text-white">🔊 Cách lấy luồng âm thanh qua Zoom (Chế độ Phụ đề LED · Tắt Voice):</div>
        <div>1. Mở <b>Zoom</b> trên máy chạy Server này và cho vào phòng họp hội nghị (nhận đường tiếng từ bàn mixer hội trường vào Zoom).</div>
        <div>2. Trong <b>Zoom Audio Settings</b>: Mục <b>Speaker (Loa)</b> để <code class="text-sky-400">Speakers</code> mặc định hoặc <code class="text-sky-400">CABLE Input</code> đều tự động bắt được 100% âm thanh gốc kỹ thuật số (WASAPI Loopback), không sợ ồn hội trường.</div>
        <div>3. Mục <b>Micrô Zoom</b> trên máy này có thể <b>Mute (Tắt tiếng)</b> hoàn toàn vì chúng ta chỉ xuất màn hình LED 2 cột.</div>
      </div>

      <!-- Zoom Meeting ID & Closed Caption Token -->
      <div class="space-y-3">
        <div>
          <label class="block text-xs font-medium text-neutral-300 mb-1">Mã phòng Zoom (Meeting ID)</label>
          <input id="meetingId" type="text" value="__MEETING_ID__" class="w-full px-3 py-2 bg-[#111315] border border-[#2b2f36] rounded-lg text-xs font-mono text-white">
        </div>
        <div>
          <label class="block text-xs font-medium text-neutral-300 mb-1">Zoom Closed Caption API Token (Tùy chọn nếu muốn bắn thêm phụ đề CC vào trong Zoom)</label>
          <textarea id="captionUrlInput" rows="2" oninput="autoExtractMeetingId(this.value)" placeholder="Dán API Token từ Zoom (Show Captions -> Set up manual captioner -> Copy API token)..." class="w-full p-2.5 bg-[#111315] border border-[#2b2f36] rounded-lg text-xs font-mono text-neutral-200"></textarea>
        </div>
        <div class="flex items-center justify-between pt-1">
          <button type="button" onclick="copyChatgptPrompt()" class="btn-neutral px-3 py-2 rounded-lg text-xs font-medium">
            📋 Copy Lệnh ChatGPT (Nếu cần)
          </button>
          <button type="button" onclick="saveCaptionToken()" class="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold">
            💾 Lưu cấu hình &amp; Key
          </button>
        </div>
      </div>
    </div>
  </div>

  <!-- 5. HISTORY MODAL -->
  <div id="historyModal" class="hidden fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
    <div class="bg-[#181a1f] border border-[#2e323b] rounded-xl max-w-2xl w-full p-6 space-y-4 shadow-2xl max-h-[80vh] flex flex-col">
      <div class="flex items-center justify-between border-b border-[#2b2f36] pb-3 shrink-0">
        <h2 class="text-sm font-bold text-white">💬 Lịch sử các câu đã dịch</h2>
        <div class="flex items-center gap-3">
          <button type="button" onclick="clearHistory()" class="text-xs text-neutral-400 hover:text-rose-400">Xóa lịch sử</button>
          <button type="button" onclick="toggleHistoryModal()" class="text-neutral-400 hover:text-white text-lg leading-none">✕</button>
        </div>
      </div>
      <div id="transcriptFeed" class="space-y-2.5 overflow-y-auto flex-1 pr-1 text-xs"></div>
    </div>
  </div>

  <!-- 6. WEB BROWSER AUDIO CAPTURE MODAL (For Online Web Mode on Any Laptop) -->
  <div id="webAudioModal" class="hidden fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
    <div class="bg-[#181a1f] border border-[#2e323b] rounded-xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
      <div class="flex items-center justify-between border-b border-[#2b2f36] pb-3">
        <h2 class="text-sm font-bold text-white">🌐 Thu âm Trực tiếp trên Trình duyệt Web (Online Mode)</h2>
        <button type="button" onclick="toggleWebAudioModal()" class="text-neutral-400 hover:text-white text-lg leading-none">✕</button>
      </div>
      <p class="text-xs text-neutral-300 leading-relaxed">
        Dùng khi anh mở trang Online <code class="text-sky-400">nova.novamedia.vn/zoom-stage</code> trên bất kỳ Laptop nào ở hội trường mà không cần cài Python trên máy đó:
      </p>
      <div class="grid grid-cols-1 gap-2.5">
        <button type="button" onclick="startWebBrowserAudio('system')" class="p-3.5 rounded-lg bg-[#111315] hover:bg-[#1e232b] border border-sky-500/40 text-left transition">
          <div class="text-xs font-bold text-sky-300">🖥️ 1. Bắt âm thanh Hệ thống / Tab Web (Zoom Web, YouTube, Video)</div>
          <div class="text-[11px] text-neutral-400 mt-1">Khi hộp thoại hiện ra, chọn Tab hoặc Toàn màn hình và nhớ tích ô <b>"Chia sẻ âm thanh hệ thống / Share audio"</b>.</div>
        </button>
        <button type="button" onclick="startWebBrowserAudio('mic')" class="p-3.5 rounded-lg bg-[#111315] hover:bg-[#1e232b] border border-emerald-500/40 text-left transition">
          <div class="text-xs font-bold text-emerald-300">🎙️ 2. Bắt từ Cổng Mic / Dây Line-In Bàn Mixer Hội trường</div>
          <div class="text-[11px] text-neutral-400 mt-1">Dùng khi cắm dây âm thanh từ bàn Mixer sân khấu hoặc USB Soundcard trực tiếp vào Laptop này.</div>
        </button>
        <button type="button" id="stopWebAudioModalBtn" onclick="stopWebBrowserAudio()" class="hidden p-3 rounded-lg bg-rose-950/60 hover:bg-rose-900/70 border border-rose-500/50 text-xs font-bold text-rose-200 text-center transition">
          ⏹️ Dừng Thu âm Trình duyệt Web
        </button>
      </div>
    </div>
  </div>

  <script>
    let currentMode = "led_only"; // 'led_only' (default: Zoom Audio -> Pure 2-Column LED, 0% Voice) | 'chatgpt' | 'internal'
    let seenSeqs = new Set();
    let seenRefineVers = new Map();
    let spokenSeqs = new Set();
    let isVoice1to1Enabled = false;
    let isStageFullscreen = false;
    let showEnglishSub = false;
    let stageFontSize = 36;
    let totalSent = 0;
    let stageHistoryItems = [];
    let currentTtsAudio = null;

    function renderDeepseekBadge(dsSt) {
      const el = document.getElementById("deepseekSavedStatus");
      if (!el || !dsSt) return;
      if (dsSt.enabled && dsSt.masked_key) {
        el.className = "text-[11px] font-mono text-emerald-400";
        el.textContent = `✅ Đang bật DeepSeek V3: ${dsSt.masked_key} (Gõ 'clear' rồi Lưu nếu muốn gỡ)`;
      } else {
        el.className = "text-[11px] font-mono text-neutral-400";
        el.textContent = "⚡ Chưa gắn DeepSeek Key (Đang chạy Neural Ghép Câu + Groq dự phòng)";
      }
    }

    function renderGroqBadge(groqSt) {
      const badge = document.getElementById("sttEngineBadge");
      const modalSt = document.getElementById("groqSavedStatus");
      if (!groqSt) return;
      if (groqSt.enabled && groqSt.count > 0) {
        if (badge) {
          badge.className = "px-2.5 py-1.5 rounded-lg bg-[#111315] border border-emerald-500/40 text-xs font-medium text-emerald-400 inline-flex items-center gap-1.5 hover:border-emerald-400 transition";
          badge.textContent = `🎯 Whisper v3-Turbo (${groqSt.ready_count}/${groqSt.count} key)`;
        }
        if (modalSt) {
          modalSt.className = "text-[11px] font-mono text-emerald-400";
          modalSt.textContent = `✓ Đang kích hoạt ${groqSt.count} key: ${(groqSt.masked_keys || []).join(", ")}`;
        }
      } else {
        if (badge) {
          badge.className = "px-2.5 py-1.5 rounded-lg bg-[#111315] border border-amber-500/40 text-xs font-medium text-amber-300 inline-flex items-center gap-1.5 hover:border-amber-400 transition";
          badge.textContent = "🎙️ STT Đa luồng (Bấm ⚙️ gắn Groq Key)";
        }
        if (modalSt) {
          modalSt.className = "text-[11px] font-mono text-amber-300";
          modalSt.textContent = "Chưa gắn key gsk_... (Đang chạy Google STT 3 luồng dự phòng)";
        }
      }
    }

    function updateModeButtonsUI(mode) {
      const btnLed = document.getElementById("modeLedOnlyBtn");
      const btnChat = document.getElementById("modeChatgptBtn");
      const btnInt = document.getElementById("modeInternalBtn");
      const inactiveCls = "px-2.5 py-1.5 rounded-md text-xs font-medium text-neutral-300 hover:text-white";
      const activeCls = "px-3 py-1.5 rounded-md text-xs font-semibold btn-active-mode";
      if (btnLed) btnLed.className = mode === "led_only" ? activeCls : inactiveCls;
      if (btnChat) btnChat.className = mode === "chatgpt" ? activeCls : inactiveCls;
      if (btnInt) btnInt.className = mode === "internal" ? activeCls : inactiveCls;
    }

    // On load: automatically ensure pure Zoom digital listener is active in Pure LED Subtitle Mode (voice_into_zoom = false)
    window.addEventListener("DOMContentLoaded", async () => {
      try {
        document.getElementById("stageViMain").style.fontSize = stageFontSize + "px";
        document.getElementById("stageZhMain").style.fontSize = stageFontSize + "px";
        const meetingId = document.getElementById("meetingId").value.trim();
        const resp = await fetch("/api/zoom/status/" + encodeURIComponent(meetingId));
        const st = await resp.json();
        if (st && st.groq_status) renderGroqBadge(st.groq_status);
        const savedRecLang = (st && st.loopback_rec_lang) ? st.loopback_rec_lang : "auto";
        const langSel = document.getElementById("recLangSelect");
        if (langSel && ["auto", "vi-VN", "zh-CN"].includes(savedRecLang)) {
          langSel.value = savedRecLang;
        }

        if (st && st.voice_into_zoom) {
          await fetch("/api/zoom/loopback-toggle", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ meeting_id: meetingId, enable: true, voice_into_zoom: false, rec_lang: savedRecLang })
          });
        } else if (st && !st.loopback_running) {
          await fetch("/api/zoom/loopback-toggle", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ meeting_id: meetingId, enable: true, voice_into_zoom: false, rec_lang: savedRecLang })
          });
        }
        updateModeButtonsUI("led_only");
      } catch (e) {}
    });

    async function changeRecLang(newLang) {
      const meetingId = document.getElementById("meetingId").value.trim();
      const voiceFlag = currentMode === "internal";
      await fetch("/api/zoom/loopback-toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ meeting_id: meetingId, enable: true, voice_into_zoom: voiceFlag, rec_lang: newLang })
      }).catch(() => {});
      const tagEl = document.getElementById("leftModeTag");
      if (tagEl) {
        tagEl.textContent = newLang === "vi-VN"
          ? "🇻🇳 Đã khóa: Diễn giả nói Tiếng Việt ➔ Dịch Trung"
          : (newLang === "zh-CN" ? "🇨🇳 Đã khóa: Diễn giả nói Tiếng Trung ➔ Dịch Việt" : "🌐 Tự nhận diện Việt ⇄ Trung");
      }
    }

    async function switchCabinMode(mode) {
      currentMode = mode;
      updateModeButtonsUI(mode);
      const meetingId = document.getElementById("meetingId").value.trim();
      const selLang = (document.getElementById("recLangSelect") || {}).value || "auto";

      if (mode === "led_only") {
        isVoice1to1Enabled = false;
        document.getElementById("connStatus").textContent = "Đang bắt trực tiếp âm thanh Zoom (Nói đến đâu dịch đến đó · Tắt Voice)";
        await fetch("/api/zoom/loopback-toggle", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ meeting_id: meetingId, enable: true, voice_into_zoom: false, rec_lang: selLang })
        }).catch(() => {});
      } else if (mode === "chatgpt") {
        isVoice1to1Enabled = false;
        document.getElementById("connStatus").textContent = "Đang dùng kèm ChatGPT Live (VB-Cable + Hiện 2 cột)";
        await fetch("/api/zoom/loopback-toggle", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ meeting_id: meetingId, enable: true, voice_into_zoom: false, rec_lang: selLang })
        }).catch(() => {});
      } else {
        isVoice1to1Enabled = false;
        document.getElementById("connStatus").textContent = "🔊 Đang bật đọc giọng dịch tự động vào Zoom + Hiện 2 cột";
        await fetch("/api/zoom/loopback-toggle", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ meeting_id: meetingId, enable: true, voice_into_zoom: true, rec_lang: selLang })
        }).catch(() => {});
      }
    }

    function adjustStageFont(delta) {
      stageFontSize = Math.max(20, Math.min(72, stageFontSize + delta));
      document.getElementById("stageViMain").style.fontSize = stageFontSize + "px";
      document.getElementById("stageZhMain").style.fontSize = stageFontSize + "px";
    }

    function toggleEnglishSub() {
      showEnglishSub = !showEnglishSub;
      const el = document.getElementById("stageEnSub");
      const btn = document.getElementById("enToggleBtn");
      if (el) el.style.display = (showEnglishSub && el.textContent.trim()) ? "block" : "none";
      if (btn) btn.textContent = showEnglishSub ? "🇬🇧 EN: BẬT" : "🇬🇧 EN: TẮT";
    }

    function toggleStageFullscreen() {
      const topBar = document.getElementById("topBar");
      const bottomBar = document.getElementById("bottomBar");
      const btn = document.getElementById("fullscreenBtn");
      isStageFullscreen = !isStageFullscreen;
      if (isStageFullscreen) {
        if (document.documentElement.requestFullscreen) {
          document.documentElement.requestFullscreen().catch(() => {});
        }
        topBar.style.display = "none";
        bottomBar.style.display = "none";
        if (stageFontSize < 42) adjustStageFont(42 - stageFontSize);
      } else {
        if (document.fullscreenElement && document.exitFullscreen) {
          document.exitFullscreen().catch(() => {});
        }
        topBar.style.display = "flex";
        bottomBar.style.display = "flex";
        if (btn) btn.textContent = "⛶ Phóng to Màn LED";
      }
    }

    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && isStageFullscreen) {
        isStageFullscreen = false;
        document.getElementById("topBar").style.display = "flex";
        document.getElementById("bottomBar").style.display = "flex";
      }
    });

    function toggleSettingsModal() {
      document.getElementById("settingsModal").classList.toggle("hidden");
    }

    function toggleHistoryModal() {
      document.getElementById("historyModal").classList.toggle("hidden");
    }

    function copyChatgptPrompt() {
      const prompt =
        "Từ bây giờ bạn đóng vai trò Phiên dịch viên Cabin 1-1 thời gian thực Trung - Việt cho hội nghị VSMCamp & CSMOSummit 2026. " +
        "QUY TẮC BẮT BUỘC: 1. Tuyệt đối KHÔNG trả lời câu hỏi, KHÔNG nói 'Vâng', 'Mình nghe đây' hay giải thích. " +
        "2. Nghe Tiếng Việt -> Dịch và đọc ngay sang Tiếng Trung. " +
        "3. Nghe Tiếng Trung -> Dịch và đọc ngay sang Tiếng Việt. " +
        "4. Giữ nguyên tên riêng và thuật ngữ VSMCamp, CSMOSummit, Le Bros, Keynote, Panel, Agentic Marketplace.";
      navigator.clipboard.writeText(prompt).then(() => {
        document.getElementById("connStatus").textContent = "✅ Đã Copy lệnh khóa dịch 1-1 vào Clipboard!";
      });
    }

    function clearStageScreen() {
      stageHistoryItems = [];
      document.getElementById("stageViPrev").innerHTML = "";
      document.getElementById("stageZhPrev").innerHTML = "";
      document.getElementById("stageViMain").textContent = "Sẵn sàng hiển thị bản dịch Tiếng Việt...";
      document.getElementById("stageZhMain").textContent = "准备显示中文翻译...";
      document.getElementById("stageEnSub").textContent = "";
    }

    function copyStageText(col) {
      const el = col === "vi" ? document.getElementById("stageViMain") : document.getElementById("stageZhMain");
      if (el && el.innerText) {
        navigator.clipboard.writeText(el.innerText.trim()).catch(() => {});
        document.getElementById("stageAiStatus").textContent = "✓ Đã sao chép";
      }
    }

    const VN_DIACRITIC_RE = /[àáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]/i;

    function sanitizeZhForStage(zhRaw, viRaw) {
      const z = (zhRaw || "").trim();
      if (!z) return "";
      // Never allow Vietnamese-diacritic sentences to appear in the Simplified Chinese LED column!
      if (VN_DIACRITIC_RE.test(z)) return "";
      const v = (viRaw || "").trim();
      if (v && z.toLowerCase() === v.toLowerCase() && v.split(/\s+/).length >= 3) return "";
      return z;
    }

    function joinZhClauses(parts) {
      let out = "";
      const endPunc = /[。！？；，、…,.!?;:]$/;
      for (const raw of parts) {
        const p = sanitizeZhForStage(raw, "");
        if (!p) continue;
        if (!out) {
          out = p;
        } else if (endPunc.test(out)) {
          out += p;
        } else {
          out += "，" + p;
        }
      }
      return out;
    }

    function updateStageBoard(item) {
      if (item.stitched_drop_seq) {
        const dropIdx = stageHistoryItems.findIndex(x => x.seq === item.stitched_drop_seq);
        if (dropIdx >= 0) stageHistoryItems.splice(dropIdx, 1);
        const dropCard = document.getElementById("card-seq-" + item.stitched_drop_seq);
        if (dropCard) dropCard.remove();
      }

      let viText = item.vi || (item.source_lang === "vi" ? item.original : item.translated) || "";
      const rawZh = item.zh || (item.source_lang === "zh" ? item.original : "") || "";
      let zhText = sanitizeZhForStage(rawZh, viText);
      const enText = item.en || "";
      if (!viText && !zhText) return;

      const nowMs = Date.now();
      const existingIdx = stageHistoryItems.findIndex(x => x.seq === item.seq);
      if (existingIdx >= 0) {
        const oldIt = stageHistoryItems[existingIdx];
        // Preserve previous valid VI / ZH / cohesive turn translation during 2-phase instant source flash
        if (!zhText && oldIt.zh) zhText = oldIt.zh;
        if (!viText && oldIt.vi) viText = oldIt.vi;
        const turnVi = item.turn_vi || oldIt.turn_vi || "";
        const turnZh = item.turn_zh || oldIt.turn_zh || "";
        const turnStartSeq = item.turn_start_seq || oldIt.turn_start_seq || item.seq;
        stageHistoryItems[existingIdx] = {
          ...oldIt, ...item,
          vi: viText, zh: zhText, en: enText,
          turn_vi: turnVi, turn_zh: turnZh, turn_start_seq: turnStartSeq,
          receivedAt: nowMs
        };
      } else {
        stageHistoryItems.push({ ...item, vi: viText, zh: zhText, en: enText, receivedAt: nowMs });
        if (stageHistoryItems.length > 14) stageHistoryItems.shift();
      }

      // Group consecutive clauses spoken in the SAME source language within <= 8.5s (up to ~360 chars) so viewers track live words effortlessly
      let turnStartIdx = stageHistoryItems.length - 1;
      let accLen = (stageHistoryItems[turnStartIdx].vi || "").length;
      while (turnStartIdx > 0) {
        const curr = stageHistoryItems[turnStartIdx];
        const prev = stageHistoryItems[turnStartIdx - 1];
        const sameLang = (curr.source_lang || "vi") === (prev.source_lang || "vi");
        const gapMs = (curr.receivedAt || nowMs) - (prev.receivedAt || 0);
        const nextLen = accLen + 1 + (prev.vi || "").length;
        if (sameLang && gapMs <= 8500 && nextLen <= 360) {
          turnStartIdx--;
          accLen = nextLen;
        } else {
          break;
        }
      }

      const latest = stageHistoryItems[stageHistoryItems.length - 1];
      let fullVi = "";
      let fullZh = "";
      let prevItems = [];

      // Use backend Cohesive Whole-Turn Paragraph Translation whenever available (both ZH->VI and AI-refined VI->ZH)!
      if (latest.turn_vi && ((latest.source_lang || "") === "zh" || latest.ai_refined)) {
        const backendStartIdx = latest.turn_start_seq
          ? stageHistoryItems.findIndex(x => x.seq === latest.turn_start_seq)
          : -1;
        const effIdx = backendStartIdx >= 0 ? backendStartIdx : turnStartIdx;
        prevItems = stageHistoryItems.slice(Math.max(0, effIdx - 2), effIdx);
        fullVi = latest.turn_vi;
        fullZh = sanitizeZhForStage(latest.turn_zh || "", fullVi) || joinZhClauses(stageHistoryItems.slice(effIdx).map(x => x.zh || ""));
      } else {
        const activeTurnItems = stageHistoryItems.slice(turnStartIdx);
        prevItems = stageHistoryItems.slice(Math.max(0, turnStartIdx - 2), turnStartIdx);
        fullVi = activeTurnItems.map(x => (x.vi || "").trim()).filter(Boolean).join(" ");
        fullZh = joinZhClauses(activeTurnItems.map(x => x.zh || ""));
      }
      const fullEn = stageHistoryItems.slice(turnStartIdx).map(x => (x.en || "").trim()).filter(Boolean).join(" ");

      const viMainEl = document.getElementById("stageViMain");
      const zhMainEl = document.getElementById("stageZhMain");
      viMainEl.textContent = fullVi;
      zhMainEl.textContent = fullZh;

      // Auto-fit font size when displaying a long paragraph so the full text stays visible on 1 screen
      const effectiveSize = fullVi.length > 250 ? Math.max(23, stageFontSize - 9) : (fullVi.length > 155 ? Math.max(27, stageFontSize - 4) : stageFontSize);
      viMainEl.style.fontSize = effectiveSize + "px";
      zhMainEl.style.fontSize = effectiveSize + "px";

      const enSub = document.getElementById("stageEnSub");
      if (enSub) {
        enSub.textContent = fullEn;
        enSub.style.display = (showEnglishSub && fullEn) ? "block" : "none";
      }

      const srcUpper = (latest.source_lang || "vi").toUpperCase();
      document.getElementById("leftModeTag").textContent = srcUpper === "ZH" ? "🇨🇳 Diễn giả nói Tiếng Trung ➔ Dịch Việt" : (srcUpper === "EN" ? "🇬🇧 Diễn giả nói Tiếng Anh ➔ Dịch Việt & Trung" : "🇻🇳 Diễn giả nói Tiếng Việt ➔ Dịch Trung");

      document.getElementById("stageViPrev").innerHTML = prevItems.map(p => (p.vi || "").trim()).filter(Boolean).map(t => `<div>${escapeHtml(t)}</div>`).join("");
      document.getElementById("stageZhPrev").innerHTML = prevItems.map(p => sanitizeZhForStage(p.zh, p.vi)).filter(Boolean).map(t => `<div>${escapeHtml(t)}</div>`).join("");
      document.getElementById("stageSeqLabel").textContent = `Câu #${latest.seq || "-"} · ${latest.speaker || "Zoom Audio"}`;
      document.getElementById("stageAiStatus").textContent = latest.is_partial
        ? "🟢 Đang bắt & dịch trực tiếp..."
        : (latest.ai_refined ? "✓ DeepSeek V3 Chuẩn Sân Khấu" : "⚡ Dịch Tức Thời");
    }

    function appendFeedItem(item) {
      updateStageBoard(item);
      if (item.is_partial) return; // Only add completed clauses to History Drawer so history stays clean
      const feed = document.getElementById("transcriptFeed");
      if (!feed) return;
      const cardId = item.seq ? ("card-seq-" + item.seq) : "";
      let card = cardId ? document.getElementById(cardId) : null;
      const isUpdate = !!card;
      if (!card) {
        card = document.createElement("div");
        if (cardId) card.id = cardId;
      }
      card.className = "p-3 rounded-lg bg-[#111315] border border-[#2b2f36] space-y-1";
      card.innerHTML = `
        <div class="flex items-center justify-between text-neutral-400 text-[11px]">
          <span class="font-mono">Câu #${item.seq || "-"} · ${escapeHtml(item.speaker || "")}</span>
          <span>${escapeHtml(item.timestamp || "")}</span>
        </div>
        <div class="text-white font-medium">🇻🇳 ${escapeHtml(item.vi || "")}</div>
        <div class="text-sky-300 font-medium">🇨🇳 ${escapeHtml(item.zh || "")}</div>
      `;
      if (!isUpdate) {
        feed.insertBefore(card, feed.firstChild);
      }
    }

    // Ultra-low-latency SSE Push Stream (~15ms) + Automatic Polling Fallback
    let isFirstPoll = true;
    let pollBusy = false;
    let stageSse = null;

    async function togglePauseLoopback() {
      const meetingId = document.getElementById("meetingId").value.trim() || "84818197609";
      const pauseBtn = document.getElementById("pauseLoopbackBtn");
      const isPaused = pauseBtn && pauseBtn.textContent.includes("Tiếp tục");
      await fetch("/api/zoom/loopback-toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ meeting_id: meetingId, enable: isPaused, manual_pause: !isPaused })
      }).catch(() => {});
    }

    function processStagePayload(st) {
      if (!st) return;
      if (st.groq_status) renderGroqBadge(st.groq_status);
      if (st.deepseek_status) renderDeepseekBadge(st.deepseek_status);

      const connEl = document.getElementById("connStatus");
      const dotEl = document.getElementById("statusDot");
      const pauseBtn = document.getElementById("pauseLoopbackBtn");
      if (connEl && dotEl && pauseBtn && !webAudioActive) {
        if (st.loopback_running) {
          dotEl.className = "w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse";
          pauseBtn.innerHTML = "⏸ Tạm dừng thu";
          pauseBtn.className = "px-2.5 py-1 rounded-md text-xs font-semibold bg-[#1a1d24] border border-[#323741] text-amber-300 hover:bg-[#252a35] transition";
          const devClean = (st.loopback_device || "Loa/Tai nghe").replace(" [Loopback]", "");
          connEl.textContent = "🟢 Đang thu: " + devClean;
        } else if (st.manual_paused) {
          dotEl.className = "w-2.5 h-2.5 rounded-full bg-amber-400";
          pauseBtn.innerHTML = "▶ Tiếp tục thu";
          pauseBtn.className = "px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-900/60 border border-emerald-500 text-emerald-300 hover:bg-emerald-800/80 transition";
          connEl.textContent = "⏸ Đang tạm dừng (Bấm 'Tiếp tục thu' để bật lại)";
        } else {
          dotEl.className = "w-2.5 h-2.5 rounded-full bg-neutral-500";
          connEl.textContent = "💤 Đang ngủ (Mở web để thức dậy · Tiết kiệm API)";
        }
      }

      const rmsEl = document.getElementById("zoomRmsIndicator");
      if (rmsEl && !webAudioActive) {
        const rmsVal = st.loopback_rms || 0;
        rmsEl.textContent = st.loopback_running ? `🎙️ Tín hiệu Zoom: ${rmsVal}` : "⚠️ Chưa bật thu âm Zoom";
        rmsEl.className = rmsVal >= 22 ? "font-mono text-[11px] text-emerald-400" : "font-mono text-[11px] text-neutral-400";
      }
      if (st.recent_items && Array.isArray(st.recent_items)) {
        if (isFirstPoll) {
          isFirstPoll = false;
          if (st.recent_items.length > 0) {
            st.recent_items.forEach((item, idx) => {
              if (item.seq) {
                seenSeqs.add(item.seq);
                seenRefineVers.set(item.seq, item.refine_ver || 0);
                if (idx >= st.recent_items.length - 3) {
                  appendFeedItem(item);
                }
              }
            });
            totalSent = st.history_count || st.recent_items.length;
            document.getElementById("totalSentCount").textContent = totalSent;
          }
          return;
        }
        st.recent_items.forEach(item => {
          if (!item.seq) return;
          const rev = item.refine_ver || 0;
          if (!seenSeqs.has(item.seq)) {
            seenSeqs.add(item.seq);
            seenRefineVers.set(item.seq, rev);
            totalSent++;
            document.getElementById("totalSentCount").textContent = totalSent;
            appendFeedItem(item);
          } else if (rev > (seenRefineVers.get(item.seq) || 0)) {
            seenRefineVers.set(item.seq, rev);
            appendFeedItem(item);
          }
        });
      }
    }

    function connectStageSse() {
      try {
        if (stageSse) stageSse.close();
        const meetingId = document.getElementById("meetingId").value.trim() || "84818197609";
        stageSse = new EventSource("/api/zoom/stream/" + encodeURIComponent(meetingId));
        stageSse.onmessage = (ev) => {
          try {
            processStagePayload(JSON.parse(ev.data));
          } catch (e) {}
        };
      } catch (e) {}
    }
    connectStageSse();

    // Lightweight fallback poll ONLY if SSE stream is temporarily reconnecting
    setInterval(async () => {
      if (stageSse && stageSse.readyState === EventSource.OPEN) return;
      if (pollBusy) return;
      pollBusy = true;
      try {
        const meetingId = document.getElementById("meetingId").value.trim();
        const resp = await fetch("/api/zoom/status/" + encodeURIComponent(meetingId));
        const st = await resp.json();
        processStagePayload(st);
      } catch (e) {
      } finally {
        pollBusy = false;
      }
    }, 450);

    // Cross-window postMessage listener from ChatGPT Live tab
    window.addEventListener("message", async (ev) => {
      if (!ev.data || ev.data.type !== "NOVA_CHATGPT_TURN") return;
      try {
        const meetingId = document.getElementById("meetingId").value.trim();
        const resp = await fetch("/api/zoom/chatgpt-bridge", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            meeting_id: meetingId,
            user_text: ev.data.user_text || "",
            assistant_text: ev.data.assistant_text || "",
            text: ev.data.text || ""
          })
        });
        const data = await resp.json();
        if (data && data.seq) {
          seenSeqs.add(data.seq);
          seenRefineVers.set(data.seq, data.refine_ver || 2);
          totalSent++;
          document.getElementById("totalSentCount").textContent = totalSent;
          appendFeedItem(data);
        }
      } catch (e) {}
    });

    async function sendManualTest() {
      const input = document.getElementById("testInput");
      const text = (input.value || "").trim();
      if (!text) return;
      input.value = "";
      const meetingId = document.getElementById("meetingId").value.trim();
      const captionUrl = document.getElementById("captionUrlInput").value.trim();
      const resp = await fetch("/api/zoom/live-push", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          meeting_id: meetingId,
          text: text,
          source_lang: "auto",
          target_lang: "all",
          trilingual: true,
          caption_url: captionUrl
        })
      });
      const data = await resp.json();
      if (data && data.seq) {
        seenSeqs.add(data.seq);
        seenRefineVers.set(data.seq, data.refine_ver || 0);
        totalSent++;
        document.getElementById("totalSentCount").textContent = totalSent;
        appendFeedItem(data);
      }
    }

    function clearHistory() {
      document.getElementById("transcriptFeed").innerHTML = "";
      clearStageScreen();
    }

    function escapeHtml(text) {
      const div = document.createElement("div");
      div.innerText = text || "";
      return div.innerHTML;
    }

    function downloadTranscript() {
      const meetingId = document.getElementById("meetingId").value.trim();
      window.location.href = `/api/zoom/transcript/${meetingId}`;
    }

    function autoExtractMeetingId(val) {
      const m = (val || "").match(/[?&]id=(\d{8,14})/);
      if (m && m[1]) document.getElementById("meetingId").value = m[1];
    }

    async function saveCaptionToken() {
      const token = document.getElementById("captionUrlInput").value.trim();
      const groqKeys = document.getElementById("groqKeysInput").value.trim();
      const deepseekKey = (document.getElementById("deepseekKeyInput")?.value || "").trim();
      const meetingId = document.getElementById("meetingId").value.trim();

      if (deepseekKey) {
        const dr = await fetch("/api/zoom/set-deepseek-key", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ meeting_id: meetingId, deepseek_key: deepseekKey })
        });
        const dd = await dr.json();
        if (dd) renderDeepseekBadge(dd);
        document.getElementById("deepseekKeyInput").value = "";
      }

      if (groqKeys) {
        const gr = await fetch("/api/zoom/set-groq-keys", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ meeting_id: meetingId, groq_keys: groqKeys })
        });
        const gd = await gr.json();
        if (gd) renderGroqBadge(gd);
        document.getElementById("groqKeysInput").value = "";
      }

      if (token) {
        await fetch("/api/zoom/set-token", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ meeting_id: meetingId, token: token })
        });
      }
      toggleSettingsModal();
    }

    function openViSpeakerScreen() {
      window.open("/zoom-vi", "_blank", "noopener");
    }

    function openZhSpeakerScreen() {
      window.open("/zoom-zh", "_blank", "noopener");
    }

    function toggleWebAudioModal() {
      document.getElementById("webAudioModal").classList.toggle("hidden");
    }

    let webAudioStream = null;
    let webAudioCtx = null;
    let webAudioProcessor = null;
    let webAudioActive = false;

    function encodeWav16kBase64(int16Samples) {
      const numBytes = int16Samples.length * 2;
      const buf = new ArrayBuffer(44 + numBytes);
      const view = new DataView(buf);
      const writeStr = (off, str) => { for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i)); };
      writeStr(0, "RIFF");
      view.setUint32(4, 36 + numBytes, true);
      writeStr(8, "WAVE");
      writeStr(12, "fmt ");
      view.setUint32(16, 16, true);
      view.setUint16(20, 1, true);
      view.setUint16(22, 1, true);
      view.setUint32(24, 16000, true);
      view.setUint32(28, 32000, true);
      view.setUint16(32, 2, true);
      view.setUint16(34, 16, true);
      writeStr(36, "data");
      view.setUint32(40, numBytes, true);
      let byteOff = 44;
      for (let i = 0; i < int16Samples.length; i++, byteOff += 2) {
        view.setInt16(byteOff, int16Samples[i], true);
      }
      const bytes = new Uint8Array(buf);
      let bin = "";
      const step = 0x8000;
      for (let i = 0; i < bytes.length; i += step) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
      }
      return btoa(bin);
    }

    async function startWebBrowserAudio(sourceType) {
      try {
        await stopWebBrowserAudio(true);
        let stream = null;
        if (sourceType === "system") {
          stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
          const audioTracks = stream.getAudioTracks();
          if (!audioTracks || audioTracks.length === 0) {
            stream.getTracks().forEach(t => t.stop());
            alert("Chưa bật tích ô 'Chia sẻ âm thanh / Share audio'! Anh vui lòng chọn lại và tích ô chia sẻ âm thanh nhé.");
            return;
          }
        } else {
          stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
        }

        // Pause local server WASAPI loopback if running on the same server so audio isn't captured twice
        const meetingId = document.getElementById("meetingId").value.trim();
        if (location.hostname === "127.0.0.1" || location.hostname === "localhost") {
          await fetch("/api/zoom/loopback-toggle", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ meeting_id: meetingId, enable: false })
          }).catch(() => {});
        }

        webAudioStream = stream;
        webAudioCtx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
        const srcNode = webAudioCtx.createMediaStreamSource(stream);
        webAudioProcessor = webAudioCtx.createScriptProcessor(2048, 1, 1);

        let preRoll = [];
        let activeChunks = [];
        let silentTicks = 0;
        let currentClauseSeq = null;
        let lastPartialFrames = 0;
        let partialInFlight = false;

        async function allocClauseSeq() {
          const r = await fetch("/api/zoom/allocate-seq", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ meeting_id: document.getElementById("meetingId").value.trim() })
          });
          const d = await r.json();
          return d.seq || Date.now();
        }

        async function dispatchWebChunk(chunksArr, seqVal, isPart) {
          let totalSamples = 0;
          for (const c of chunksArr) totalSamples += c.length;
          if (totalSamples < 3200) return;
          const merged = new Int16Array(totalSamples);
          let pos = 0;
          for (const c of chunksArr) { merged.set(c, pos); pos += c.length; }
          const wavB64 = encodeWav16kBase64(merged);
          const prefLang = (document.getElementById("recLangSelect") || {}).value || "auto";
          const mid = document.getElementById("meetingId").value.trim();
          try {
            const resp = await fetch("/api/zoom/audio-stream-chunk", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                meeting_id: mid,
                wav_b64: wavB64,
                seq: seqVal,
                is_partial: isPart,
                frames_len: chunksArr.length,
                preferred_lang: prefLang,
                speaker: sourceType === "system" ? "Web Tab Audio" : "Web Mixer Mic"
              })
            });
            const data = await resp.json();
            if (data && data.success && data.seq) {
              seenSeqs.add(data.seq);
              seenRefineVers.set(data.seq, data.refine_ver || 1);
              appendFeedItem(data);
            }
          } catch (e) {
          } finally {
            if (isPart) partialInFlight = false;
          }
        }

        webAudioProcessor.onaudioprocess = (ev) => {
          if (!webAudioActive) return;
          const f32 = ev.inputBuffer.getChannelData(0);
          const pcm16 = new Int16Array(f32.length);
          let sumSq = 0;
          for (let i = 0; i < f32.length; i++) {
            const s = Math.max(-1, Math.min(1, f32[i]));
            const v = s < 0 ? s * 0x8000 : s * 0x7FFF;
            pcm16[i] = v;
            sumSq += v * v;
          }
          const rms = Math.round(Math.sqrt(sumSq / f32.length));
          const rmsEl = document.getElementById("zoomRmsIndicator");
          if (rmsEl) {
            rmsEl.textContent = `🌐 Tín hiệu Web: ${rms}`;
            rmsEl.className = rms >= 110 ? "font-mono text-[11px] text-emerald-400" : "font-mono text-[11px] text-amber-300";
          }

          const gate = activeChunks.length > 0 ? 85 : 125;
          if (rms >= gate) {
            if (activeChunks.length === 0 && preRoll.length > 0) {
              activeChunks.push(...preRoll);
              preRoll = [];
            }
            activeChunks.push(pcm16);
            silentTicks = 0;

            const nChunks = activeChunks.length; // each chunk = 2048/16000 = 128ms
            if (nChunks >= 4 && (nChunks - lastPartialFrames) >= 3 && nChunks < 35 && !partialInFlight) {
              partialInFlight = true;
              lastPartialFrames = nChunks;
              const snap = activeChunks.slice();
              (async () => {
                if (!currentClauseSeq) currentClauseSeq = await allocClauseSeq();
                await dispatchWebChunk(snap, currentClauseSeq, true);
              })();
            }

            if (nChunks >= 38) { // ~4.8s max clause rollover (full sentence context preserved)
              const snap = activeChunks.slice();
              activeChunks = activeChunks.slice(-3);
              lastPartialFrames = 3;
              const oldSeq = currentClauseSeq;
              currentClauseSeq = null;
              (async () => {
                const sId = oldSeq || await allocClauseSeq();
                await dispatchWebChunk(snap, sId, false);
              })();
            }
          } else {
            if (activeChunks.length > 0) {
              silentTicks++;
              activeChunks.push(pcm16);
              if (silentTicks >= 2) { // ~256ms natural breath pause commits full clause
                const snap = activeChunks.slice();
                const oldSeq = currentClauseSeq;
                activeChunks = [];
                currentClauseSeq = null;
                lastPartialFrames = 0;
                silentTicks = 0;
                if (snap.length >= 3) {
                  (async () => {
                    const sId = oldSeq || await allocClauseSeq();
                    await dispatchWebChunk(snap, sId, false);
                  })();
                }
              }
            } else {
              preRoll.push(pcm16);
              if (preRoll.length > 4) preRoll.shift();
            }
          }
        };

        srcNode.connect(webAudioProcessor);
        webAudioProcessor.connect(webAudioCtx.destination);
        webAudioActive = true;

        stream.getTracks().forEach(t => {
          t.addEventListener("ended", () => stopWebBrowserAudio(false));
        });

        const btn = document.getElementById("webAudioBtn");
        if (btn) {
          btn.textContent = "🟢 Đang Thu Âm Web";
          btn.className = "px-2.5 py-1.5 rounded-lg text-xs font-bold bg-emerald-600 text-white border border-emerald-400";
        }
        document.getElementById("stopWebAudioModalBtn").classList.remove("hidden");
        document.getElementById("webAudioModal").classList.add("hidden");
        document.getElementById("connStatus").textContent = "🌐 Đang thu âm trực tiếp trên Trình duyệt Web (Online Streaming)";
      } catch (err) {
        console.error(err);
      }
    }

    async function stopWebBrowserAudio(silent) {
      webAudioActive = false;
      try { if (webAudioProcessor) webAudioProcessor.disconnect(); } catch (e) {}
      try { if (webAudioCtx) await webAudioCtx.close(); } catch (e) {}
      try { if (webAudioStream) webAudioStream.getTracks().forEach(t => t.stop()); } catch (e) {}
      webAudioProcessor = null;
      webAudioCtx = null;
      webAudioStream = null;
      const btn = document.getElementById("webAudioBtn");
      if (btn) {
        btn.textContent = "🌐 Thu âm Web";
        btn.className = "btn-neutral px-2.5 py-1.5 rounded-lg text-xs font-semibold text-amber-300 border-amber-500/40";
      }
      const stopBtn = document.getElementById("stopWebAudioModalBtn");
      if (stopBtn) stopBtn.classList.add("hidden");
      if (!silent) {
        document.getElementById("webAudioModal").classList.add("hidden");
      }
    }

    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && isStageFullscreen) toggleStageFullscreen();
    });
  </script>
</body>
</html>"""
    return html.replace("__MEETING_ID__", active_meeting_id)


def _render_zh_speaker_html(active_meeting_id: str = "84818197609") -> str:
    """
    Dedicated 100% Simplified Chinese Confidence Monitor / Teleprompter (`/zoom-zh`).
    Designed specifically for Chinese Guest Speakers' Stage Monitors, Laptops, or iPads (Read-Only, Zero Vietnamese Clutter).
    """
    html = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>实时中文同传提词屏 — VSMCamp & CSMOSummit 2026</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", -apple-system, sans-serif;
      background-color: #0b0d10;
      color: #f9fafb;
      margin: 0;
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .monitor-card {
      background: linear-gradient(180deg, #13161c 0%, #0f1217 100%);
      border: 1px solid #252a34;
    }
    .ctrl-btn {
      background-color: #1a1e26;
      border: 1px solid #2e3442;
      color: #e5e7eb;
      transition: all 0.15s ease;
    }
    .ctrl-btn:hover {
      background-color: #252b36;
      border-color: #4b5563;
    }
  </style>
</head>
<body>
  <!-- Top Minimal Chinese Speaker Bar (Auto-hidden in Fullscreen) -->
  <header id="zhTopBar" class="px-6 py-3 bg-[#111318] border-b border-[#222630] flex flex-wrap items-center justify-between gap-3 shrink-0">
    <div class="flex items-center gap-3">
      <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" id="zhConnDot"></span>
      <span class="font-bold text-sm tracking-wide text-white">VSMCamp &amp; CSMOSummit 2026 · 实时中文同传屏幕</span>
      <span id="zhLiveBadge" class="text-xs font-mono text-emerald-400">实时同步已连接</span>
    </div>
    <div class="flex items-center gap-2">
      <div class="flex items-center rounded-lg overflow-hidden border border-[#2e3442]">
        <button type="button" onclick="adjustZhFont(-6)" class="px-3 py-1.5 bg-[#1a1e26] hover:bg-[#252b36] text-xs font-bold text-neutral-200" title="缩小字号">字号 A-</button>
        <button type="button" onclick="adjustZhFont(6)" class="px-3 py-1.5 bg-[#1a1e26] hover:bg-[#252b36] text-xs font-bold text-neutral-200 border-l border-[#2e3442]" title="放大字号">字号 A+</button>
      </div>
      <button type="button" onclick="clearZhMonitor()" class="ctrl-btn px-3 py-1.5 rounded-lg text-xs font-medium">
        清空屏幕
      </button>
      <button type="button" id="zhFsBtn" onclick="toggleZhFullscreen()" class="px-4 py-1.5 rounded-lg bg-white hover:bg-neutral-200 text-neutral-950 text-xs font-bold transition">
        ⛶ 全屏显示
      </button>
    </div>
  </header>

  <!-- Main Single-Column Giant Chinese Teleprompter Display -->
  <main class="flex-1 p-5 md:p-8 flex flex-col min-h-0">
    <section class="monitor-card flex-1 rounded-2xl p-8 md:p-12 flex flex-col justify-between overflow-y-auto shadow-2xl">
      <div class="space-y-6">
        <!-- Previous 2 Completed Chinese Turns (Context Retention) -->
        <div id="zhPrevLines" class="text-xl md:text-2xl text-neutral-400/85 space-y-3 leading-relaxed font-normal"></div>

        <!-- Current Live Streaming Chinese Translation -->
        <div id="zhMainLine" style="font-size: 54px; line-height: 1.42;" class="font-bold text-white tracking-wide break-words transition-all duration-100">
          大家好。欢迎来到 VSMCamp &amp; CSMOSummit 2026 峰会现场，同传字幕已准备就绪。
        </div>
      </div>

      <div class="pt-5 mt-6 border-t border-[#222731] flex items-center justify-between text-xs text-neutral-500 shrink-0">
        <span id="zhSpeakerDir" class="text-sky-400/90 font-medium">实时同声传译 · 简体中文专屏</span>
        <span id="zhSeqInfo" class="font-mono">准备就绪</span>
      </div>
    </section>
  </main>

  <input type="hidden" id="zhMeetingId" value="__MEETING_ID__">

  <script>
    let zhFontSize = 54;
    let zhFullscreen = false;
    let zhHistory = [];
    let zhSeenSeqs = new Set();
    let zhSeenRevs = new Map();
    let zhFirstPoll = true;
    let zhPollBusy = false;

    const VN_DIAC_RE = /[àáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]/i;

    function cleanZhOnly(zhRaw, viRaw) {
      const z = (zhRaw || "").trim();
      if (!z) return "";
      if (VN_DIAC_RE.test(z)) return "";
      const v = (viRaw || "").trim();
      if (v && z.toLowerCase() === v.toLowerCase() && v.split(/\s+/).length >= 3) return "";
      return z;
    }

    function mergeZhClauses(parts) {
      let out = "";
      const endPunc = /[。！？；，、…,.!?;:]$/;
      for (const raw of parts) {
        const p = cleanZhOnly(raw, "");
        if (!p) continue;
        if (!out) out = p;
        else if (endPunc.test(out)) out += p;
        else out += "，" + p;
      }
      return out;
    }

    function escHtml(s) {
      const d = document.createElement("div");
      d.innerText = s || "";
      return d.innerHTML;
    }

    function adjustZhFont(delta) {
      zhFontSize = Math.max(28, Math.min(92, zhFontSize + delta));
      document.getElementById("zhMainLine").style.fontSize = zhFontSize + "px";
    }

    function clearZhMonitor() {
      zhHistory = [];
      document.getElementById("zhPrevLines").innerHTML = "";
      document.getElementById("zhMainLine").textContent = "等待下一句同传翻译...";
    }

    function toggleZhFullscreen() {
      const topBar = document.getElementById("zhTopBar");
      zhFullscreen = !zhFullscreen;
      if (zhFullscreen) {
        if (document.documentElement.requestFullscreen) {
          document.documentElement.requestFullscreen().catch(() => {});
        }
        topBar.style.display = "none";
      } else {
        if (document.fullscreenElement && document.exitFullscreen) {
          document.exitFullscreen().catch(() => {});
        }
        topBar.style.display = "flex";
      }
    }

    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && zhFullscreen) {
        zhFullscreen = false;
        document.getElementById("zhTopBar").style.display = "flex";
      }
    });

    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && zhFullscreen) toggleZhFullscreen();
    });

    function renderZhItem(item) {
      if (item.stitched_drop_seq) {
        const dIdx = zhHistory.findIndex(x => x.seq === item.stitched_drop_seq);
        if (dIdx >= 0) zhHistory.splice(dIdx, 1);
      }
      const viRef = item.vi || "";
      const rawZh = item.zh || (item.source_lang === "zh" ? item.original : "") || "";
      let zhClean = cleanZhOnly(rawZh, viRef);
      if (!zhClean) return;

      const nowMs = Date.now();
      const idx = zhHistory.findIndex(x => x.seq === item.seq);
      if (idx >= 0) {
        zhHistory[idx] = { ...zhHistory[idx], ...item, zh: zhClean, receivedAt: nowMs };
      } else {
        zhHistory.push({ ...item, zh: zhClean, receivedAt: nowMs });
        if (zhHistory.length > 14) zhHistory.shift();
      }

      let startIdx = zhHistory.length - 1;
      let accChars = (zhHistory[startIdx].zh || "").length;
      while (startIdx > 0) {
        const cur = zhHistory[startIdx];
        const prv = zhHistory[startIdx - 1];
        const sameLang = (cur.source_lang || "vi") === (prv.source_lang || "vi");
        const gap = (cur.receivedAt || nowMs) - (prv.receivedAt || 0);
        const nextChars = accChars + 1 + (prv.zh || "").length;
        if (sameLang && gap <= 8500 && nextChars <= 165) {
          startIdx--;
          accChars = nextChars;
        } else {
          break;
        }
      }

      const activeItems = zhHistory.slice(startIdx);
      const prevItems = zhHistory.slice(Math.max(0, startIdx - 2), startIdx);
      const latest = zhHistory[zhHistory.length - 1];

      const fullZh = mergeZhClauses(activeItems.map(x => x.zh || ""));
      if (!fullZh) return;

      const mainEl = document.getElementById("zhMainLine");
      mainEl.textContent = fullZh;

      const autoSize = fullZh.length > 120 ? Math.max(34, zhFontSize - 14) : (fullZh.length > 70 ? Math.max(40, zhFontSize - 8) : zhFontSize);
      mainEl.style.fontSize = autoSize + "px";

      document.getElementById("zhPrevLines").innerHTML = prevItems
        .map(p => cleanZhOnly(p.zh, p.vi))
        .filter(Boolean)
        .map(t => `<div>${escHtml(t)}</div>`)
        .join("");

      const srcLang = (latest.source_lang || "vi").toLowerCase();
      document.getElementById("zhSpeakerDir").textContent = srcLang === "zh"
        ? "🇨🇳 嘉宾中文发言（原文实时上屏）"
        : "🇻🇳 现场发言 ➔ 实时中文同声传译";
      document.getElementById("zhSeqInfo").textContent = `#${latest.seq || "-"} · ${latest.is_partial ? "正在实时听译..." : "已校准"}`;
      document.getElementById("zhLiveBadge").textContent = latest.is_partial ? "🟢 正在实时翻译..." : "✓ 实时同步中";
    }

    let zhSse = null;

    function processZhPayload(st) {
      if (!st) return;
      if (st.loopback_running !== undefined) {
        const zhBadge = document.getElementById("zhLiveBadge");
        const zhDot = document.getElementById("zhConnDot");
        if (zhBadge && zhDot) {
          if (st.loopback_running) {
            zhDot.className = "w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse";
            const devClean = (st.loopback_device || "实时收音").replace(" [Loopback]", "");
            zhBadge.textContent = "🟢 " + devClean;
          } else if (st.manual_paused) {
            zhDot.className = "w-2.5 h-2.5 rounded-full bg-amber-400";
            zhBadge.textContent = "⏸ 已暂停";
          } else {
            zhDot.className = "w-2.5 h-2.5 rounded-full bg-neutral-500";
            zhBadge.textContent = "💤 待机节能中";
          }
        }
      }
      if (st && Array.isArray(st.recent_items)) {
        if (zhFirstPoll) {
          zhFirstPoll = false;
          st.recent_items.forEach((it, i) => {
            if (it.seq) {
              zhSeenSeqs.add(it.seq);
              zhSeenRevs.set(it.seq, it.refine_ver || 0);
              if (i >= st.recent_items.length - 3) renderZhItem(it);
            }
          });
          return;
        }
        st.recent_items.forEach(it => {
          if (!it.seq) return;
          const rev = it.refine_ver || 0;
          if (!zhSeenSeqs.has(it.seq)) {
            zhSeenSeqs.add(it.seq);
            zhSeenRevs.set(it.seq, rev);
            renderZhItem(it);
          } else if (rev > (zhSeenRevs.get(it.seq) || 0)) {
            zhSeenRevs.set(it.seq, rev);
            renderZhItem(it);
          }
        });
      }
    }

    function connectZhSse() {
      try {
        if (zhSse) zhSse.close();
        const qsMid = new URLSearchParams(window.location.search).get("mid");
        const mid = (qsMid || document.getElementById("zhMeetingId").value || "84818197609").trim();
        zhSse = new EventSource("/api/zoom/stream/" + encodeURIComponent(mid));
        zhSse.onmessage = (ev) => {
          try {
            processZhPayload(JSON.parse(ev.data));
          } catch (e) {}
        };
      } catch (e) {}
    }
    connectZhSse();

    // Automatic fallback poll ONLY when SSE connection is reconnecting
    setInterval(async () => {
      if (zhSse && zhSse.readyState === EventSource.OPEN) return;
      if (zhPollBusy) return;
      zhPollBusy = true;
      try {
        const qsMid = new URLSearchParams(window.location.search).get("mid");
        const mid = (qsMid || document.getElementById("zhMeetingId").value || "84818197609").trim();
        const resp = await fetch("/api/zoom/status/" + encodeURIComponent(mid));
        const st = await resp.json();
        processZhPayload(st);
      } catch (e) {
      } finally {
        zhPollBusy = false;
      }
    }, 450);
  </script>
</body>
</html>"""
    return html.replace("__MEETING_ID__", active_meeting_id)


def _render_vi_speaker_html(active_meeting_id: str = "84818197609") -> str:
    """
    Dedicated 100% Vietnamese Confidence Monitor / Single-Language Teleprompter (/zoom-vi & vi-cabin.novamedia.vn):
    - Displays ONLY Vietnamese subtitles in giant high-contrast studio typography (54px default, adjustable 28px-92px).
    - Zero Chinese Hanzi leakage (`cleanViOnly` strict script guard).
    - Read-only safe mode so audience/speaker screens never accidentally alter mixer/settings.
    """
    html = r"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Màn Phụ Đề Tiếng Việt Trực Tiếp — VSMCamp & CSMOSummit 2026</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: "Be Vietnam Pro", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background-color: #0b0d10;
      color: #f9fafb;
      margin: 0;
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .monitor-card {
      background: linear-gradient(180deg, #13161c 0%, #0f1217 100%);
      border: 1px solid #252a34;
    }
    .ctrl-btn {
      background-color: #1a1e26;
      border: 1px solid #2e3442;
      color: #e5e7eb;
      transition: all 0.15s ease;
    }
    .ctrl-btn:hover {
      background-color: #252b36;
      border-color: #4b5563;
    }
  </style>
</head>
<body>
  <!-- Top Minimal Vietnamese Monitor Bar (Auto-hidden in Fullscreen) -->
  <header id="viTopBar" class="px-6 py-3 bg-[#111318] border-b border-[#222630] flex flex-wrap items-center justify-between gap-3 shrink-0">
    <div class="flex items-center gap-3">
      <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" id="viConnDot"></span>
      <span class="font-bold text-sm tracking-wide text-white">VSMCamp &amp; CSMOSummit 2026 · MÀN PHỤ ĐỀ TIẾNG VIỆT</span>
      <span id="viLiveBadge" class="text-xs font-mono text-emerald-400">Đã kết nối trực tuyến</span>
    </div>
    <div class="flex items-center gap-2">
      <div class="flex items-center rounded-lg overflow-hidden border border-[#2e3442]">
        <button type="button" onclick="adjustViFont(-6)" class="px-3 py-1.5 bg-[#1a1e26] hover:bg-[#252b36] text-xs font-bold text-neutral-200" title="Giảm cỡ chữ">Cỡ chữ A-</button>
        <button type="button" onclick="adjustViFont(6)" class="px-3 py-1.5 bg-[#1a1e26] hover:bg-[#252b36] text-xs font-bold text-neutral-200 border-l border-[#2e3442]" title="Tăng cỡ chữ">Cỡ chữ A+</button>
      </div>
      <button type="button" onclick="clearViMonitor()" class="ctrl-btn px-3 py-1.5 rounded-lg text-xs font-medium">
        Xóa màn hình
      </button>
      <button type="button" id="viFsBtn" onclick="toggleViFullscreen()" class="px-4 py-1.5 rounded-lg bg-white hover:bg-neutral-200 text-neutral-950 text-xs font-bold transition">
        ⛶ Toàn màn hình
      </button>
    </div>
  </header>

  <!-- Main Single-Column Giant Vietnamese Teleprompter Display -->
  <main class="flex-1 p-5 md:p-8 flex flex-col min-h-0">
    <section class="monitor-card flex-1 rounded-2xl p-8 md:p-12 flex flex-col justify-between overflow-y-auto shadow-2xl">
      <div class="space-y-6">
        <!-- Previous 2 Completed Vietnamese Turns (Context Retention) -->
        <div id="viPrevLines" class="text-xl md:text-2xl text-neutral-400/85 space-y-3 leading-relaxed font-normal"></div>

        <!-- Active Live Vietnamese Translation (Giant High-Contrast Text) -->
        <div id="viMainLine" style="font-size: 52px; line-height: 1.42;" class="font-semibold text-white tracking-tight break-words transition-all duration-100">
          Sẵn sàng hiển thị lời dịch Tiếng Việt theo thời gian thực...
        </div>
      </div>

      <div class="pt-4 border-t border-[#1e232d] flex items-center justify-between text-xs text-neutral-500">
        <span id="viSpeakerDir">🇻🇳 Phiên dịch Cabin Trực tiếp Tiếng Việt</span>
        <span id="viSeqInfo" class="font-mono">Chế độ Hiển thị Độc lập</span>
      </div>
    </section>
  </main>

  <input type="hidden" id="viMeetingId" value="__MEETING_ID__">

  <script>
    let viFontSize = 52;
    let viFullscreen = false;
    let viFirstPoll = true;
    let viPollBusy = false;
    let viSeenSeqs = new Set();
    let viSeenRevs = new Map();
    let viHistory = [];

    const CJK_CHAR_RE = /[\u4e00-\u9fff]/;

    function cleanViOnly(viRaw) {
      const v = (viRaw || "").trim();
      if (!v) return "";
      if (CJK_CHAR_RE.test(v)) return "";
      return v;
    }

    function mergeViClauses(parts) {
      let out = "";
      const endPunc = /[.!?;:…]$/;
      for (const raw of parts) {
        const p = cleanViOnly(raw);
        if (!p) continue;
        if (!out) out = p;
        else if (endPunc.test(out)) out += " " + p;
        else out += ". " + p;
      }
      return out;
    }

    function escViHtml(s) {
      const d = document.createElement("div");
      d.innerText = s || "";
      return d.innerHTML;
    }

    function adjustViFont(delta) {
      viFontSize = Math.max(26, Math.min(92, viFontSize + delta));
      document.getElementById("viMainLine").style.fontSize = viFontSize + "px";
    }

    function clearViMonitor() {
      viHistory = [];
      document.getElementById("viPrevLines").innerHTML = "";
      document.getElementById("viMainLine").textContent = "Đang chờ câu dịch tiếp theo...";
    }

    function toggleViFullscreen() {
      const topBar = document.getElementById("viTopBar");
      viFullscreen = !viFullscreen;
      if (viFullscreen) {
        if (document.documentElement.requestFullscreen) {
          document.documentElement.requestFullscreen().catch(() => {});
        }
        topBar.style.display = "none";
      } else {
        if (document.fullscreenElement && document.exitFullscreen) {
          document.exitFullscreen().catch(() => {});
        }
        topBar.style.display = "flex";
      }
    }

    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && viFullscreen) {
        viFullscreen = false;
        document.getElementById("viTopBar").style.display = "flex";
      }
    });

    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && viFullscreen) toggleViFullscreen();
    });

    function renderViItem(item) {
      if (item.stitched_drop_seq) {
        const dIdx = viHistory.findIndex(x => x.seq === item.stitched_drop_seq);
        if (dIdx >= 0) viHistory.splice(dIdx, 1);
      }
      const rawVi = item.vi || (item.source_lang === "vi" ? item.original : item.translated) || "";
      const viClean = cleanViOnly(rawVi);
      if (!viClean) return;

      const nowMs = Date.now();
      const idx = viHistory.findIndex(x => x.seq === item.seq);
      if (idx >= 0) {
        const oldIt = viHistory[idx];
        viHistory[idx] = {
          ...oldIt, ...item,
          vi: viClean,
          turn_vi: cleanViOnly(item.turn_vi || "") || oldIt.turn_vi || "",
          turn_start_seq: item.turn_start_seq || oldIt.turn_start_seq || item.seq,
          receivedAt: nowMs
        };
      } else {
        viHistory.push({
          ...item,
          vi: viClean,
          turn_vi: cleanViOnly(item.turn_vi || ""),
          receivedAt: nowMs
        });
        if (viHistory.length > 14) viHistory.shift();
      }

      let startIdx = viHistory.length - 1;
      let accChars = (viHistory[startIdx].vi || "").length;
      while (startIdx > 0) {
        const cur = viHistory[startIdx];
        const prv = viHistory[startIdx - 1];
        const sameLang = (cur.source_lang || "zh") === (prv.source_lang || "zh");
        const gap = (cur.receivedAt || nowMs) - (prv.receivedAt || 0);
        const nextChars = accChars + 1 + (prv.vi || "").length;
        if (sameLang && gap <= 8500 && nextChars <= 340) {
          startIdx--;
          accChars = nextChars;
        } else {
          break;
        }
      }

      const latest = viHistory[viHistory.length - 1];
      let fullVi = "";
      let prevItems = [];

      if (latest.turn_vi) {
        const bIdx = latest.turn_start_seq ? viHistory.findIndex(x => x.seq === latest.turn_start_seq) : -1;
        const effIdx = bIdx >= 0 ? bIdx : startIdx;
        prevItems = viHistory.slice(Math.max(0, effIdx - 2), effIdx);
        fullVi = latest.turn_vi;
      } else {
        const activeItems = viHistory.slice(startIdx);
        prevItems = viHistory.slice(Math.max(0, startIdx - 2), startIdx);
        fullVi = mergeViClauses(activeItems.map(x => x.vi || ""));
      }
      if (!fullVi) return;

      const mainEl = document.getElementById("viMainLine");
      mainEl.textContent = fullVi;

      const autoSize = fullVi.length > 230 ? Math.max(32, viFontSize - 14) : (fullVi.length > 140 ? Math.max(38, viFontSize - 8) : viFontSize);
      mainEl.style.fontSize = autoSize + "px";

      document.getElementById("viPrevLines").innerHTML = prevItems
        .map(p => cleanViOnly(p.vi))
        .filter(Boolean)
        .map(t => `<div>${escViHtml(t)}</div>`)
        .join("");

      const srcLang = (latest.source_lang || "zh").toLowerCase();
      document.getElementById("viSpeakerDir").textContent = srcLang === "vi"
        ? "🇻🇳 Diễn giả nói Tiếng Việt (Phụ đề trực tiếp)"
        : "🇨🇳 Diễn giả nói Tiếng Trung ➔ Dịch Cabin Tiếng Việt";
      document.getElementById("viSeqInfo").textContent = `#${latest.seq || "-"} · ${latest.is_partial ? "Đang dịch trực tiếp..." : "Đã chuẩn hóa"}`;
      document.getElementById("viLiveBadge").textContent = latest.is_partial ? "🟢 Đang dịch trực tiếp..." : "✓ Đồng bộ tức thì";
    }

    let viSse = null;

    function processViPayload(st) {
      if (!st) return;
      if (st.loopback_running !== undefined) {
        const viBadge = document.getElementById("viLiveBadge");
        const viDot = document.getElementById("viConnDot");
        if (viBadge && viDot) {
          if (st.loopback_running) {
            viDot.className = "w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse";
            const devClean = (st.loopback_device || "Trực tiếp").replace(" [Loopback]", "");
            viBadge.textContent = "🟢 Đang thu: " + devClean;
          } else if (st.manual_paused) {
            viDot.className = "w-2.5 h-2.5 rounded-full bg-amber-400";
            viBadge.textContent = "⏸ Tạm dừng thu";
          } else {
            viDot.className = "w-2.5 h-2.5 rounded-full bg-neutral-500";
            viBadge.textContent = "💤 Đang ngủ";
          }
        }
      }
      if (st && Array.isArray(st.recent_items)) {
        if (viFirstPoll) {
          viFirstPoll = false;
          st.recent_items.forEach((it, i) => {
            if (it.seq) {
              viSeenSeqs.add(it.seq);
              viSeenRevs.set(it.seq, it.refine_ver || 0);
              if (i >= st.recent_items.length - 3) renderViItem(it);
            }
          });
          return;
        }
        st.recent_items.forEach(it => {
          if (!it.seq) return;
          const rev = it.refine_ver || 0;
          if (!viSeenSeqs.has(it.seq)) {
            viSeenSeqs.add(it.seq);
            viSeenRevs.set(it.seq, rev);
            renderViItem(it);
          } else if (rev > (viSeenRevs.get(it.seq) || 0)) {
            viSeenRevs.set(it.seq, rev);
            renderViItem(it);
          }
        });
      }
    }

    function connectViSse() {
      try {
        if (viSse) viSse.close();
        const qsMid = new URLSearchParams(window.location.search).get("mid");
        const mid = (qsMid || document.getElementById("viMeetingId").value || "84818197609").trim();
        viSse = new EventSource("/api/zoom/stream/" + encodeURIComponent(mid));
        viSse.onmessage = (ev) => {
          try {
            processViPayload(JSON.parse(ev.data));
          } catch (e) {}
        };
      } catch (e) {}
    }
    connectViSse();

    setInterval(async () => {
      if (viSse && viSse.readyState === EventSource.OPEN) return;
      if (viPollBusy) return;
      viPollBusy = true;
      try {
        const qsMid = new URLSearchParams(window.location.search).get("mid");
        const mid = (qsMid || document.getElementById("viMeetingId").value || "84818197609").trim();
        const resp = await fetch("/api/zoom/status/" + encodeURIComponent(mid));
        const st = await resp.json();
        processViPayload(st);
      } catch (e) {
      } finally {
        viPollBusy = false;
      }
    }, 450);
  </script>
</body>
</html>"""
    return html.replace("__MEETING_ID__", active_meeting_id)
