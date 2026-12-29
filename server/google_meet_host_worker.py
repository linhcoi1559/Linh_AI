"""
Module: google_meet_host_worker.py
Trợ lý Trực Phòng Họp Google Meet Tự Động (Auto-Host & Auto-Admit 24/7):
- Mở ngầm phòng họp Google Meet bằng tài khoản chủ `nhn.novamedia2025@gmail.com` (tắt sẵn Mic & Camera).
- Tự động bấm "Tham gia ngay (Join now)" để giữ phòng (giải quyết triệt để giới hạn chờ chủ phòng của @gmail.com).
- Tự động chuyển "Bộ điều khiển của người tổ chức (Host controls)" -> "Quyền truy cập cuộc họp: Mở (Open)".
- Vòng lặp 1.5 giây/lần tự động bấm "Chấp nhận (Admit)" / "Chấp nhận tất cả (Admit all)" ngay khi có bất kỳ ai vào link.
"""

import argparse
import asyncio
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import websockets

logger = logging.getLogger("google_meet_host_worker")

ROOT_DIR = Path(__file__).resolve().parent.parent
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
USER_DATA_DIR = Path(r"C:/Users/Admin/Desktop/Nova\system\chrome_meet_host_userdata")
EXT_DIR = Path(__file__).resolve().parent / "chrome_meet_auto_admit_ext"
PENDING_MEET_FILE = Path(r"C:/Users/Admin/Desktop/Nova\system\memory\pending_meet_rooms.json")
BRIDGE_PORT = 8767
CDP_PORT = 9233


_BRIDGE_STATE_LOCK = threading.RLock()


def _load_bridge_state() -> Dict[str, Any]:
    with _BRIDGE_STATE_LOCK:
        try:
            if PENDING_MEET_FILE.exists():
                raw = PENDING_MEET_FILE.read_text(encoding="utf-8")
                try:
                    return json.loads(raw)
                except Exception:
                    obj, _ = json.JSONDecoder().raw_decode(raw)
                    if isinstance(obj, dict):
                        return obj
        except Exception:
            pass
        return {"urls": [], "events": []}


def _save_bridge_state(state: Dict[str, Any]) -> None:
    with _BRIDGE_STATE_LOCK:
        try:
            PENDING_MEET_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp_file = PENDING_MEET_FILE.with_suffix(".json.tmp")
            tmp_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp_file, PENDING_MEET_FILE)
        except Exception:
            try:
                PENDING_MEET_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass


def ensure_bridge_server() -> bool:
    for p in (8768, 8767):
        if not _is_cdp_up(p):
            try:
                subprocess.Popen(
                    [
                        sys.executable,
                        "-X",
                        "utf8",
                        str(Path(__file__).resolve()),
                        "--serve-bridge",
                        "--port",
                        str(p),
                    ],
                    creationflags=0x08000000 | 0x00000008,
                    close_fds=True,
                )
            except Exception:
                pass
    for _ in range(10):
        if _is_cdp_up(8768) or _is_cdp_up(8767):
            return True
        time.sleep(0.3)
    return _is_cdp_up(8768) or _is_cdp_up(8767)


def serve_bridge_forever(port: int = BRIDGE_PORT) -> None:
    import http.server

    class BridgeHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _send_json(self, code: int, payload: Dict[str, Any]):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self):
            self._send_json(200, {"ok": True})

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            st = _load_bridge_state()
            if parsed.path == "/pending-meet":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "urls": st.get("urls", []),
                        "outbox": st.get("outbox", []),
                    },
                )
            else:
                self._send_json(200, {"ok": True, "state": st})

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            st = _load_bridge_state()
            if parsed.path == "/ack-meet":
                ack_url = (qs.get("url") or [""])[0]
                st["urls"] = [u for u in st.get("urls", []) if u != ack_url]
                _save_bridge_state(st)
                self._send_json(200, {"ok": True})
            elif parsed.path == "/ack-outbox":
                ack_id = (qs.get("id") or [""])[0]
                st["outbox"] = [
                    x for x in (st.get("outbox") or [])
                    if isinstance(x, dict) and str(x.get("id") or "") != ack_id
                ]
                _save_bridge_state(st)
                self._send_json(200, {"ok": True})
            elif parsed.path == "/meet-ask":
                length = int(self.headers.get("Content-Length") or 0)
                body_raw = self.rfile.read(length).decode("utf-8", errors="ignore") if length > 0 else "{}"
                try:
                    payload = json.loads(body_raw)
                except Exception:
                    payload = {}
                try:
                    import importlib
                    import google_meet_live_assistant as _gmla
                    importlib.reload(_gmla)
                    answer_meeting_question = _gmla.answer_meeting_question
                except Exception:
                    from server.google_meet_live_assistant import answer_meeting_question
                try:
                    ans = answer_meeting_question(payload)
                except Exception as ex:
                    ans = {"ok": False, "error": str(ex)}
                self._send_json(200, ans)
            elif parsed.path == "/report-status":
                length = int(self.headers.get("Content-Length") or 0)
                body_raw = self.rfile.read(length).decode("utf-8", errors="ignore") if length > 0 else "{}"
                try:
                    ev = json.loads(body_raw)
                except Exception:
                    ev = {"raw": body_raw}
                events = st.get("events", [])
                events.append(ev)
                st["events"] = events[-50:]
                _save_bridge_state(st)
                self._send_json(200, {"ok": True})
            elif parsed.path == "/meet-audio-record":
                meet_code = (qs.get("meet_code") or ["hop-nova"])[0]
                length = int(self.headers.get("Content-Length") or 0)
                audio_bytes = self.rfile.read(length) if length > 0 else b""
                if audio_bytes:
                    records_dir = ROOT_DIR / "data" / "meet_records"
                    records_dir.mkdir(parents=True, exist_ok=True)
                    ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
                    rec_path = records_dir / f"{meet_code}_{ts_str}.webm"
                    rec_path.write_bytes(audio_bytes)
                    logger.info("[Bridge] Saved meet audio record to %s (%d bytes)", rec_path, len(audio_bytes))
                    transcripts = st.get("transcripts") or {}
                    tr = transcripts.get(meet_code) or {}
                    tr["audio_file"] = str(rec_path)
                    transcripts[meet_code] = tr
                    st["transcripts"] = transcripts
                    _save_bridge_state(st)
                    self._send_json(200, {"ok": True, "audio_file": str(rec_path), "bytes": len(audio_bytes)})
                else:
                    self._send_json(400, {"ok": False, "error": "empty_audio_data"})
            elif parsed.path == "/meet-transcript":
                length = int(self.headers.get("Content-Length") or 0)
                body_raw = self.rfile.read(length).decode("utf-8", errors="ignore") if length > 0 else "{}"
                try:
                    payload = json.loads(body_raw)
                except Exception:
                    payload = {}
                meet_code = str(payload.get("meet_code") or "hop-nova").strip()
                transcripts = st.get("transcripts") or {}
                prev_tr = transcripts.get(meet_code) if isinstance(transcripts.get(meet_code), dict) else {}
                if prev_tr and not prev_tr.get("is_final"):
                    # Gộp nối tiếp danh sách thành viên và toàn bộ câu thoại từ đầu buổi họp (tránh mất dữ liệu nếu trang/extension nạp lại giữa giờ)
                    merged_parts = list(dict.fromkeys((prev_tr.get("participants") or []) + (payload.get("participants") or [])))
                    prev_entries = prev_tr.get("entries") or []
                    new_entries = payload.get("entries") or []
                    if len(new_entries) < len(prev_entries):
                        seen_pairs = {(e.get("speaker"), e.get("text"), e.get("kind")) for e in prev_entries if isinstance(e, dict)}
                        merged_entries = list(prev_entries)
                        for ne in new_entries:
                            if isinstance(ne, dict):
                                pair = (ne.get("speaker"), ne.get("text"), ne.get("kind"))
                                if pair not in seen_pairs:
                                    seen_pairs.add(pair)
                                    merged_entries.append(ne)
                        payload["entries"] = merged_entries
                    payload["participants"] = merged_parts
                    if prev_tr.get("start_time"):
                        payload["start_time"] = prev_tr["start_time"]
                transcripts[meet_code] = payload
                st["transcripts"] = transcripts
                _save_bridge_state(st)
                if payload.get("is_final"):
                    import threading
                    def _run_minutes(p: Dict[str, Any], m_code: str):
                        try:
                            import time
                            time.sleep(2.5)  # Chờ 2.5s để luồng upload file ghi âm WebRTC hoàn tất ghi đĩa
                            cur_st = _load_bridge_state()
                            cur_tr = (cur_st.get("transcripts") or {}).get(m_code) or {}
                            if cur_tr.get("audio_file") and not p.get("audio_file"):
                                p["audio_file"] = cur_tr["audio_file"]
                        except Exception:
                            pass
                        try:
                            from server.google_meet_minutes import generate_meeting_minutes_report
                        except Exception:
                            import google_meet_minutes as _gmm
                            generate_meeting_minutes_report = _gmm.generate_meeting_minutes_report
                        try:
                            generate_meeting_minutes_report(p, notify_telegram=True)
                        except Exception:
                            pass
                    threading.Thread(target=_run_minutes, args=(payload, meet_code), daemon=True).start()
                self._send_json(200, {"ok": True, "meet_code": meet_code})
            else:
                self._send_json(404, {"ok": False})

    class ThreadedBridgeServer(http.server.ThreadingHTTPServer):
        request_queue_size = 64
        daemon_threads = True
        allow_reuse_address = True

    server = ThreadedBridgeServer(("127.0.0.1", port), BridgeHandler)
    server.serve_forever()


def launch_profile13_auto_host(meet_url: str) -> Dict[str, Any]:
    """
    Đẩy `meet_url` vào hàng đợi Bridge (`http://127.0.0.1:8767/pending-meet`), đồng thời:
    1. Khởi chạy tiến trình CDP độc lập ngầm (`spawn_background_auto_host`) để trợ lý AI
       tự động vào phòng họp trực sẵn 24/7 ngay lập tức, không phụ thuộc vào Chrome đang mở.
    2. Mở tab phòng họp trên Chrome Profile 13 (`nhn.novamedia2025@gmail.com`) của máy chủ.
    """
    st = _load_bridge_state()
    urls = st.get("urls") or []
    if meet_url and meet_url not in urls:
        urls.append(meet_url)
    st["urls"] = urls
    _save_bridge_state(st)
    bridge_up = ensure_bridge_server()

    bg_pid = 0
    try:
        bg_pid = spawn_background_auto_host(meet_url, duration_minutes=90)
    except Exception:
        pass

    if not Path(CHROME_EXE).exists():
        return {"ok": bridge_up, "bridge_up": bridge_up, "meet_url": meet_url, "bg_pid": bg_pid}
    try:
        proc = subprocess.Popen(
            [
                CHROME_EXE,
                "--profile-directory=Profile 13",
                f"--load-extension={EXT_DIR}",
                "--use-fake-ui-for-media-stream",
                "--mute-audio",
                "--no-first-run",
                "--no-default-browser-check",
                meet_url,
            ],
            creationflags=0x08000000 | 0x00000008,
            close_fds=True,
        )
        return {
            "ok": True,
            "pid": proc.pid,
            "bg_pid": bg_pid,
            "bridge_up": bridge_up,
            "profile": "Profile 13 - Nam (nhn.novamedia2025@gmail.com)",
            "extension": str(EXT_DIR),
            "meet_url": meet_url,
        }
    except Exception as e:
        return {"ok": bridge_up, "bridge_up": bridge_up, "error": str(e), "bg_pid": bg_pid}


def _is_cdp_up(port: int = CDP_PORT) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1.0)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def sync_host_chrome_profile() -> None:
    """Đồng bộ phiên đăng nhập Profile 13 (nhn.novamedia2025@gmail.com) sang thư mục Chrome riêng nếu CDP chưa chạy."""
    if _is_cdp_up(CDP_PORT):
        return
    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    src_ud = local_app / "Google" / "Chrome" / "User Data"
    src_p13 = src_ud / "Profile 13"
    if not src_p13.exists():
        return

    dst_prof = USER_DATA_DIR / "Default"
    dst_prof.mkdir(parents=True, exist_ok=True)
    try:
        if (src_ud / "Local State").exists():
            shutil.copy2(src_ud / "Local State", USER_DATA_DIR / "Local State")
    except Exception:
        pass

    for rel in ["Preferences", "Secure Preferences", "Web Data", "Network/Cookies", "Network/Trust Tokens"]:
        sp = src_p13 / rel
        dp = dst_prof / rel
        if sp.exists():
            dp.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(sp, dp)
            except Exception:
                pass


def ensure_chrome_And_open_meet(meet_url: str) -> Dict[str, Any]:
    sync_host_chrome_profile()
    if not _is_cdp_up(CDP_PORT):
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        try:
            subprocess.Popen(
                [
                    CHROME_EXE,
                    f"--user-data-dir={USER_DATA_DIR}",
                    f"--remote-debugging-port={CDP_PORT}",
                    f"--load-extension={EXT_DIR}",
                    "--use-fake-ui-for-media-stream",
                    "--mute-audio",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--window-position=-32000,-32000",
                    "--window-size=1280,800",
                    meet_url,
                ],
                creationflags=flags,
                close_fds=True,
            )
        except PermissionError:
            subprocess.Popen(
                [
                    CHROME_EXE,
                    f"--user-data-dir={USER_DATA_DIR}",
                    f"--remote-debugging-port={CDP_PORT}",
                    f"--load-extension={EXT_DIR}",
                    "--use-fake-ui-for-media-stream",
                    "--mute-audio",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--window-position=-32000,-32000",
                    "--window-size=1280,800",
                    meet_url,
                ],
                creationflags=0x00000200,
                close_fds=True,
            )
        for _ in range(20):
            if _is_cdp_up(CDP_PORT):
                break
            time.sleep(0.5)

    with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json", timeout=5) as r:
        tabs = json.loads(r.read().decode("utf-8"))

    meet_code = meet_url.rstrip("/").split("/")[-1].split("?")[0]
    target = None
    for _ in range(15):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json", timeout=4) as r:
                tabs = json.loads(r.read().decode("utf-8"))
            target = next(
                (t for t in tabs if t.get("type") == "page" and (meet_code in (t.get("url") or "") or "meet.google.com" in (t.get("url") or ""))),
                None,
            )
            if target:
                break
        except Exception:
            pass
        time.sleep(0.8)

    if not target:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json", timeout=4) as r:
                tabs = json.loads(r.read().decode("utf-8"))
            target = next((t for t in tabs if t.get("type") == "page"), None)
        except Exception:
            pass
    return target


AUTO_HOST_JS = r"""
(() => {
    const out = { state: 'checking', actions: [] };
    const buttons = Array.from(document.querySelectorAll('button, [role="button"], [role="radio"]'));

    // 1. Tự động bấm "Tôi hiểu" / "Got it" hoặc đóng thông báo che màn hình
    for (const b of buttons) {
        const txt = (b.innerText || '').trim().toLowerCase();
        if (txt === 'tôi hiểu' || txt === 'got it' || txt === 'đã hiểu' || txt.includes('tiếp tục mà không có micro') || txt.includes('continue without microphone')) {
            b.click();
            out.actions.push('dismissed_modal:' + txt);
        }
    }

    // 1.2. Tự động điền tên hiển thị nếu chưa đăng nhập Google (Chế độ Khách)
    const nameInput = document.querySelector('input[type="text"], input[aria-label*="tên"], input[placeholder*="tên"]');
    if (nameInput && (!nameInput.value || !nameInput.value.includes('Nova'))) {
        nameInput.value = "Trợ lý AI Nova (Ghi biên bản)";
        nameInput.dispatchEvent(new Event('input', { bubbles: true }));
        out.actions.push('set_guest_name');
    }

    // 1.3. Tự động tắt Mic & Camera ở màn hình chờ (nếu đang bật)
    for (const b of buttons) {
        const label = ((b.getAttribute('aria-label') || '') + ' ' + (b.getAttribute('data-tooltip') || '')).toLowerCase();
        if ((label.includes('tắt micro') || label.includes('turn off microphone') || label.includes('tắt máy ảnh') || label.includes('turn off camera')) && b.getAttribute('aria-pressed') !== 'true') {
            b.click();
            out.actions.push('muted:' + label.slice(0, 30));
        }
    }

    // 2. Tự động bấm "Tham gia ngay" / "Join now" / "Yêu cầu tham gia" / "Chuyển sang đây"
    for (const b of buttons) {
        const txt = (b.innerText || '').trim().toLowerCase();
        if (
            txt === 'tham gia ngay' || txt === 'join now' ||
            txt === 'yêu cầu tham gia' || txt === 'ask to join' ||
            txt === 'tham gia ở đây' || txt === 'join here' ||
            txt === 'tham gia ở đây nữa' || txt === 'join here too' ||
            txt === 'chuyển sang đây' || txt === 'switch here'
        ) {
            b.click();
            out.state = 'joined_clicked';
            out.actions.push('clicked_join:' + txt);
            return out;
        }
    }

    // 3. Tự động bấm "Chấp nhận" / "Chấp nhận tất cả" / "Admit" / "Admit all" khi có người xin vào phòng
    for (const b of buttons) {
        const txt = (b.innerText || '').trim().toLowerCase();
        const aria = (b.getAttribute('aria-label') || '').trim().toLowerCase();
        if (
            txt === 'chấp nhận' || txt === 'chấp nhận tất cả' ||
            txt === 'admit' || txt === 'admit all' ||
            txt === 'cho phép' ||
            aria.includes('chấp nhận') || aria.includes('admit')
        ) {
            b.click();
            out.actions.push('admitted:' + (txt || aria));
        }
    }

    // 4. Kiểm tra xem đã ở trong phòng chưa (có nút Rời khỏi cuộc gọi / Leave call)
    const inCall = buttons.some(b => {
        const l = ((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')).toLowerCase();
        return l.includes('rời khỏi cuộc gọi') || l.includes('leave call') || l.includes('kết thúc cuộc gọi');
    });

    if (inCall) {
        out.state = 'in_call_hosting';

        // 4.1. Tự động bật Phụ đề trực tiếp (Live Captions) để thu thập nội dung họp ghi biên bản
        for (const b of buttons) {
            const l = ((b.getAttribute('aria-label') || '') + ' ' + (b.getAttribute('data-tooltip') || '')).toLowerCase();
            if ((l.includes('phụ đề') || l.includes('caption') || l.includes('bật phụ đề') || l.includes('turn on captions')) && b.getAttribute('aria-pressed') !== 'true') {
                b.click();
                out.actions.push('turned_on_captions');
                break;
            }
        }

        // Nếu chưa mở cài đặt Host controls -> Mở (Open), tự động mở 1 lần
        if (!window.__nova_open_access_set) {
            const hostBtn = buttons.find(b => {
                const l = ((b.getAttribute('aria-label') || '') + ' ' + (b.getAttribute('data-tooltip') || '') + ' ' + (b.innerText || '')).toLowerCase();
                return l.includes('bộ điều khiển của người tổ chức') || l.includes('host controls');
            });
            const openRadio = Array.from(document.querySelectorAll('[role="radio"], input[type="radio"], label, span')).find(el => {
                const t = (el.innerText || el.getAttribute('aria-label') || '').trim().toLowerCase();
                return t === 'mở' || t === 'open' || t.includes('không ai phải yêu cầu tham gia') || t.includes('no one has to ask to join');
            });
            if (openRadio) {
                openRadio.click();
                window.__nova_open_access_set = true;
                out.actions.push('set_access_open');
            } else if (hostBtn && !window.__nova_host_panel_opened) {
                hostBtn.click();
                window.__nova_host_panel_opened = true;
                out.actions.push('opened_host_controls');
            }
        }
    }

    return out;
})()
"""


async def run_auto_host_loop(meet_url: str, duration_minutes: int = 60, once: bool = False) -> Dict[str, Any]:
    target = ensure_chrome_And_open_meet(meet_url)
    ws_url = target.get("webSocketDebuggerUrl")
    if not ws_url:
        return {"ok": False, "error": "Không lấy được webSocketDebuggerUrl của tab Google Meet."}

    deadline = time.time() + max(duration_minutes, 1) * 60
    last_result: Dict[str, Any] = {}
    msg_id = 1

    async with websockets.connect(ws_url) as ws:
        # Đợi trang Google Meet tải xong (tối đa 12s ở lượt đầu)
        for _ in range(8 if once else int(max(duration_minutes, 1) * 40)):
            await ws.send(
                json.dumps({
                    "id": msg_id,
                    "method": "Runtime.evaluate",
                    "params": {"expression": AUTO_HOST_JS, "returnByValue": True},
                })
            )
            msg_id += 1
            raw = await ws.recv()
            resp = json.loads(raw)
            val = ((resp.get("result") or {}).get("result") or {}).get("value") or {}
            last_result = val
            if once and val.get("state") == "in_call_hosting" and val.get("actions") == []:
                break
            if time.time() >= deadline:
                break
            await asyncio.sleep(1.8)

    return {
        "ok": True,
        "meet_url": meet_url,
        "host_account": "nhn.novamedia2025@gmail.com",
        "last_state": last_result,
    }


def spawn_background_auto_host(meet_url: str, duration_minutes: int = 90) -> int:
    """Khởi chạy tiến trình ngầm giữ phòng & tự động Admit cho link Google Meet."""
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--meet-url",
        meet_url,
        "--duration",
        str(duration_minutes),
    ]
    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    try:
        proc = subprocess.Popen(cmd, creationflags=flags, close_fds=True)
    except PermissionError:
        proc = subprocess.Popen(cmd, creationflags=0x00000200, close_fds=True)
    return proc.pid


def main():
    parser = argparse.ArgumentParser(description="Nova Google Meet Auto-Host & Auto-Admit Worker")
    parser.add_argument("--meet-url", required=False, help="Link phòng họp Google Meet")
    parser.add_argument("--duration", type=int, default=90, help="Thời gian trực phòng (phút)")
    parser.add_argument("--once", action="store_true", help="Vào phòng + gạt nút Mở rồi trả kết quả ngay")
    parser.add_argument("--dump", action="store_true", help="In nội dung các nút trên trang hiện tại")
    parser.add_argument("--serve-bridge", action="store_true", help="Chạy cổng HTTP Bridge 8767/8768 cho Chrome Extension")
    parser.add_argument("--port", type=int, default=BRIDGE_PORT, help="Cổng chạy HTTP Bridge")
    args = parser.parse_args()

    if args.serve_bridge:
        serve_bridge_forever(port=args.port)
        return

    if not args.meet_url:
        parser.error("--meet-url là bắt buộc khi không dùng --serve-bridge")

    if args.dump:
        async def _dump():
            t = ensure_chrome_And_open_meet(args.meet_url)
            async with websockets.connect(t["webSocketDebuggerUrl"]) as ws:
                await ws.send(json.dumps({"id": 1, "method": "Page.navigate", "params": {"url": args.meet_url}}))
                await ws.recv()
                await asyncio.sleep(7.0)
                expr = "({url: location.href, title: document.title, text: document.body.innerText.slice(0, 800), btns: Array.from(document.querySelectorAll('button, [role=\"button\"]')).map(b => ({txt: b.innerText.trim(), aria: b.getAttribute('aria-label')})).filter(x => x.txt || x.aria).slice(0, 35)})"
                await ws.send(json.dumps({"id": 2, "method": "Runtime.evaluate", "params": {"expression": expr, "returnByValue": True}}))
                raw = json.loads(await ws.recv())
                print(json.dumps(raw.get("result", {}).get("result", {}).get("value"), ensure_ascii=False, indent=2))
        asyncio.run(_dump())
        return

    res = asyncio.run(run_auto_host_loop(args.meet_url, duration_minutes=args.duration, once=args.once))
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
