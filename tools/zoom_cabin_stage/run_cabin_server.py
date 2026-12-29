# -*- coding: utf-8 -*-
"""
Standalone Conference Cabin Live Subtitle & Chinese Speaker Monitor Server (Port 7788)
======================================================================================
100% decoupled from Nova Core (port 7777 / nova.novamedia.vn):
- Dedicated FastAPI + Uvicorn server on port 7788 (restarting Cabin NEVER restarts Nova, and vice versa).
- Dedicated Cloudflare Tunnel (`vsmcamp-cabin-stage`) serving:
    * http://127.0.0.1:7788       -> Màn LED Sân khấu Song ngữ 2 Cột (Việt ⇄ Trung)
    * http://127.0.0.1:7788    -> Màn Riêng 100% Tiếng Trung cho Diễn giả Trung Quốc
    * http://127.0.0.1:7788    -> Tên miền riêng vào thẳng Màn 100% Tiếng Trung cho Diễn giả
- Zero authentication wall for stage LED / speaker iPad / laptop browsers.
"""

from __future__ import annotations

import argparse
import atexit
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVER_DIR = REPO_ROOT / "server"
for _p in (str(REPO_ROOT), str(SERVER_DIR)):
    if _p not in sys.path:
        sys.path.append(_p)

try:
    from dotenv import load_dotenv
    if (REPO_ROOT / ".env").exists():
        load_dotenv(REPO_ROOT / ".env")
    if (SERVER_DIR / ".env").exists():
        load_dotenv(SERVER_DIR / ".env")
except Exception:
    pass

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn

from server.routes.zoom_subtitles import (
    _get_latest_meeting_id,
    _render_subtitles_html,
    _render_vi_speaker_html,
    _render_zh_speaker_html,
    get_active_translator,
    register as register_zoom_subtitles,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("cabin_stage_7788")

TUNNEL_NAME = "vsmcamp-cabin-stage"
STAGE_DOMAIN = os.getenv("CABIN_STAGE_DOMAIN", "cabin.novamedia.vn").strip()
ZH_DOMAIN = os.getenv("CABIN_ZH_DOMAIN", "zh-cabin.novamedia.vn").strip()
VI_DOMAIN = os.getenv("CABIN_VI_DOMAIN", "vi-cabin.novamedia.vn").strip()
CF_DIR = Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".cloudflared"
CERT_PATH = CF_DIR / "cert.pem"
CFG_PATH = CF_DIR / "config-cabin-stage.yml"
LOG_PATH = CF_DIR / "cloudflared-cabin-stage.log"

_TUNNEL_STATE: Dict[str, Any] = {
    "enabled": False,
    "running": False,
    "tunnel_name": TUNNEL_NAME,
    "tunnel_id": "",
    "stage_url": f"https://{STAGE_DOMAIN}",
    "zh_url": f"https://{ZH_DOMAIN}",
    "zh_path_url": f"https://{STAGE_DOMAIN}/zoom-zh",
    "vi_url": f"https://{VI_DOMAIN}",
    "vi_path_url": f"https://{STAGE_DOMAIN}/zoom-vi",
    "error": "",
}
_CF_PROC: Optional[subprocess.Popen] = None
_STOP_EVENT = threading.Event()


def _find_cloudflared() -> Optional[str]:
    candidates = [
        REPO_ROOT / "server" / "bin" / "cloudflared.exe",
        Path(r"C:/Users/Admin/Desktop/Nova\server\bin\cloudflared.exe"),
        Path(r"C:\Users\Public\cloudflared.exe"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    found = shutil.which("cloudflared")
    return found


def ensure_cabin_cloudflare_tunnel(local_port: int) -> Dict[str, Any]:
    """
    Create/reuse dedicated `vsmcamp-cabin-stage` tunnel and route DNS for
    `cabin.novamedia.vn` + `zh-cabin.novamedia.vn` -> `http://127.0.0.1:<local_port>`.
    NEVER touches `nova-company-prod` or any other tunnel.
    """
    cf_bin = _find_cloudflared()
    if not cf_bin:
        err = "cloudflared binary not found"
        _TUNNEL_STATE["error"] = err
        return {"ok": False, "error": err}

    CF_DIR.mkdir(parents=True, exist_ok=True)
    tunnel_id = ""

    # 1. Reuse existing config if credentials JSON already exists on this machine
    if CFG_PATH.exists():
        try:
            raw_cfg = CFG_PATH.read_text(encoding="utf-8", errors="ignore")
            m_id = re.search(r"^tunnel:\s*([0-9a-f-]{36})\s*$", raw_cfg, re.M | re.I)
            if m_id and (CF_DIR / f"{m_id.group(1)}.json").exists():
                tunnel_id = m_id.group(1)
        except Exception:
            pass

    # 2. Otherwise query / create via cert.pem
    if not tunnel_id:
        if not CERT_PATH.exists():
            err = f"Cloudflare cert.pem not found at {CERT_PATH}"
            _TUNNEL_STATE["error"] = err
            return {"ok": False, "error": err}

        list_res = subprocess.run(
            [cf_bin, "tunnel", "list", "-o", "json"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        try:
            items = json.loads(list_res.stdout or "[]")
            for it in items:
                if it.get("name") == TUNNEL_NAME and not it.get("deleted_at"):
                    cand_id = str(it.get("id") or "").strip()
                    if cand_id and (CF_DIR / f"{cand_id}.json").exists():
                        tunnel_id = cand_id
                        break
                    elif cand_id:
                        # Tunnel exists remotely without local cred JSON -> create dedicated machine suffix
                        alt_name = f"{TUNNEL_NAME}-{os.environ.get('COMPUTERNAME', 'node').lower()}"
                        for it2 in items:
                            if it2.get("name") == alt_name and not it2.get("deleted_at"):
                                c2 = str(it2.get("id") or "").strip()
                                if c2 and (CF_DIR / f"{c2}.json").exists():
                                    tunnel_id = c2
                                    break
                        if not tunnel_id:
                            cr_alt = subprocess.run(
                                [cf_bin, "tunnel", "create", alt_name],
                                capture_output=True,
                                text=True,
                                timeout=25,
                            )
                            out_alt = (cr_alt.stdout or "") + "\n" + (cr_alt.stderr or "")
                            m_alt = re.search(
                                r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                                out_alt,
                                re.I,
                            )
                            if m_alt:
                                tunnel_id = m_alt.group(1)
                        break
        except Exception as exc:
            logger.warning("tunnel list parse warning: %s", exc)

        if not tunnel_id:
            cr_res = subprocess.run(
                [cf_bin, "tunnel", "create", TUNNEL_NAME],
                capture_output=True,
                text=True,
                timeout=25,
            )
            out = (cr_res.stdout or "") + "\n" + (cr_res.stderr or "")
            m = re.search(
                r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                out,
                re.I,
            )
            if m:
                tunnel_id = m.group(1)

    if not tunnel_id or not (CF_DIR / f"{tunnel_id}.json").exists():
        err = f"Unable to obtain credentials JSON for tunnel {TUNNEL_NAME}"
        _TUNNEL_STATE["error"] = err
        return {"ok": False, "error": err}

    # 3. Ensure DNS CNAME routes point to this dedicated Cabin tunnel
    if CERT_PATH.exists():
        for host in (STAGE_DOMAIN, ZH_DOMAIN, VI_DOMAIN):
            if host:
                dns_res = subprocess.run(
                    [cf_bin, "tunnel", "route", "dns", "-f", tunnel_id, host],
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                logger.info(
                    "Cloudflare DNS route [%s -> %s]: %s",
                    host,
                    tunnel_id,
                    (dns_res.stdout or dns_res.stderr or "OK").strip(),
                )

    # 4. Write dedicated config-cabin-stage.yml pointing strictly to 127.0.0.1:<local_port>
    cred_path = str(CF_DIR / f"{tunnel_id}.json").replace("\\", "/")
    ingress_lines: List[str] = [
        f"tunnel: {tunnel_id}",
        f"credentials-file: {cred_path}",
        "ingress:",
    ]
    for host in (STAGE_DOMAIN, ZH_DOMAIN, VI_DOMAIN):
        if host:
            ingress_lines.append(f"  - hostname: {host}")
            ingress_lines.append(f"    service: http://127.0.0.1:{local_port}")
    ingress_lines.append("  - service: http_status:404")
    CFG_PATH.write_text("\n".join(ingress_lines) + "\n", encoding="utf-8")

    _TUNNEL_STATE.update(
        {
            "enabled": True,
            "tunnel_id": tunnel_id,
            "error": "",
            "cloudflared_bin": cf_bin,
        }
    )
    return {
        "ok": True,
        "tunnel_id": tunnel_id,
        "config_path": str(CFG_PATH),
        "stage_url": f"https://{STAGE_DOMAIN}",
        "zh_url": f"https://{ZH_DOMAIN}",
        "zh_path_url": f"https://{STAGE_DOMAIN}/zoom-zh",
        "vi_url": f"https://{VI_DOMAIN}",
        "vi_path_url": f"https://{STAGE_DOMAIN}/zoom-vi",
    }


def _stop_cloudflared_child() -> None:
    global _CF_PROC
    _STOP_EVENT.set()
    proc = _CF_PROC
    _CF_PROC = None
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=4)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    _TUNNEL_STATE["running"] = False


atexit.register(_stop_cloudflared_child)


def _start_tunnel_supervisor(local_port: int) -> None:
    setup_info = ensure_cabin_cloudflare_tunnel(local_port=local_port)
    if not setup_info.get("ok"):
        logger.warning("Cloudflare Tunnel disabled/skipped: %s", setup_info.get("error"))
        return

    cf_bin = _TUNNEL_STATE["cloudflared_bin"]
    tunnel_id = setup_info["tunnel_id"]

    def _keepalive_loop() -> None:
        global _CF_PROC
        creationflags = 0x08000000 if os.name == "nt" else 0
        while not _STOP_EVENT.is_set():
            try:
                logger.info(
                    "Starting dedicated Cloudflare Tunnel %s (%s) -> http://127.0.0.1:%d",
                    TUNNEL_NAME,
                    tunnel_id,
                    local_port,
                )
                _CF_PROC = subprocess.Popen(
                    [
                        cf_bin,
                        "tunnel",
                        "--no-autoupdate",
                        "--protocol",
                        "http2",
                        "--logfile",
                        str(LOG_PATH),
                        "--config",
                        str(CFG_PATH),
                        "run",
                        tunnel_id,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    creationflags=creationflags,
                )
                _TUNNEL_STATE["running"] = True
                while not _STOP_EVENT.is_set():
                    if _CF_PROC.poll() is not None:
                        break
                    time.sleep(2.0)
            except Exception as exc:
                _TUNNEL_STATE["error"] = str(exc)
                logger.error("Cloudflare Tunnel supervisor error: %s", exc)
            _TUNNEL_STATE["running"] = False
            if not _STOP_EVENT.is_set():
                time.sleep(3.0)

    threading.Thread(
        target=_keepalive_loop,
        daemon=True,
        name="cabin_cloudflared_supervisor",
    ).start()


def create_cabin_app(local_port: int, enable_tunnel: bool = True) -> FastAPI:
    app = FastAPI(
        title="VSMCamp & CSMOSummit 2026 — Standalone Cabin Stage Server",
        version="2.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register all /zoom-stage, /zoom-zh, /api/zoom/* routes & 24/7 WASAPI audio bridge
    register_zoom_subtitles(app)

    @app.get("/", response_class=HTMLResponse)
    async def cabin_root_router(request: Request) -> HTMLResponse:
        """
        Host-aware entry point:
        - http://127.0.0.1:7788  -> 100% Simplified Chinese Speaker Monitor
        - http://127.0.0.1:7788  -> 100% Vietnamese Monitor
        - http://127.0.0.1:7788     -> 2-Column Bilingual Stage LED Hub (VI ⇄ ZH)
        """
        mid = _get_latest_meeting_id()
        try:
            get_active_translator(meeting_id=mid).record_web_activity()
        except Exception:
            pass
        host = (request.headers.get("host") or "").strip().lower().split(":")[0]
        view_q = (request.query_params.get("view") or "").strip().lower()
        if view_q == "zh" or host.startswith("zh-cabin.") or host.startswith("zh."):
            return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)
        if view_q == "vi" or host.startswith("vi-cabin.") or host.startswith("vi."):
            return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)
        return HTMLResponse(content=_render_subtitles_html(mid), status_code=200)

    @app.get("/zh", response_class=HTMLResponse)
    async def cabin_short_zh_route() -> HTMLResponse:
        mid = _get_latest_meeting_id()
        try:
            get_active_translator(meeting_id=mid).record_web_activity()
        except Exception:
            pass
        return HTMLResponse(content=_render_zh_speaker_html(mid), status_code=200)

    @app.get("/vi", response_class=HTMLResponse)
    async def cabin_short_vi_route() -> HTMLResponse:
        mid = _get_latest_meeting_id()
        try:
            get_active_translator(meeting_id=mid).record_web_activity()
        except Exception:
            pass
        return HTMLResponse(content=_render_vi_speaker_html(mid), status_code=200)

    @app.get("/health")
    async def cabin_health() -> JSONResponse:
        mid = _get_latest_meeting_id()
        translator = get_active_translator(meeting_id=mid)
        return JSONResponse(
            content={
                "ok": True,
                "service": "vsmcamp-cabin-stage-standalone",
                "isolated_from_nova": True,
                "port": local_port,
                "meeting_id": mid,
                "loopback_running": getattr(translator, "_loopback_running", False),
                "seq": getattr(translator, "seq", 0),
                "tunnel": _TUNNEL_STATE,
            }
        )

    @app.on_event("startup")
    async def _on_startup_tunnel() -> None:
        if enable_tunnel:
            _start_tunnel_supervisor(local_port=local_port)

    @app.on_event("shutdown")
    async def _on_shutdown_tunnel() -> None:
        _stop_cloudflared_child()

    return app


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Standalone Conference Cabin Subtitle Server (Port 7788 + Cloudflare Tunnel)"
    )
    parser.add_argument(
        "--host",
        default=os.getenv("CABIN_HOST", "0.0.0.0"),
        help="Bind host (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("CABIN_PORT", "7788")),
        help="Dedicated port isolated from Nova 7777 (default: 7788)",
    )
    parser.add_argument(
        "--no-tunnel",
        action="store_true",
        help="Run local/LAN only without starting Cloudflare Tunnel",
    )
    parser.add_argument(
        "--setup-tunnel-only",
        action="store_true",
        help="Provision Cloudflare Tunnel & DNS CNAMEs, print JSON result, and exit",
    )
    args = parser.parse_args()

    if args.setup_tunnel_only:
        res = ensure_cabin_cloudflare_tunnel(local_port=args.port)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        sys.exit(0 if res.get("ok") else 1)

    logger.info("==============================================================")
    logger.info(" VSMCamp & CSMOSummit 2026 — STANDALONE CABIN SERVER (PORT %d)", args.port)
    logger.info(" 100%% Isolated from Nova (port 7777 is untouched)")
    logger.info(" Local 2-Col Stage : http://127.0.0.1:%d/zoom-stage", args.port)
    logger.info(" Local VI Speaker  : http://127.0.0.1:%d/zoom-vi", args.port)
    logger.info(" Local ZH Speaker  : http://127.0.0.1:%d/zoom-zh", args.port)
    if not args.no_tunnel:
        logger.info(" Online 2-Col Stage: https://%s", STAGE_DOMAIN)
        logger.info(" Online VI Speaker : https://%s (or https://%s/zoom-vi)", VI_DOMAIN, STAGE_DOMAIN)
        logger.info(" Online ZH Speaker : https://%s (or https://%s/zoom-zh)", ZH_DOMAIN, STAGE_DOMAIN)
    logger.info("==============================================================")

    app = create_cabin_app(local_port=args.port, enable_tunnel=not args.no_tunnel)
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        access_log=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
