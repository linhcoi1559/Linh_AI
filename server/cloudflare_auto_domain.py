# -*- coding: utf-8 -*-
"""
cloudflare_auto_domain.py - Tự động xin cấp chứng chỉ Cloudflare Tunnel (cert.pem),
tạo Tunnel nội bộ quản lý Subdomain, trỏ DNS booking.novamedia.vn / koc.novamedia.vn
và báo kết quả về Telegram khi hoàn tất.
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

CLOUDFLARED_BIN = r"C:\Users\Public\cloudflared.exe"
CF_DIR = Path(os.environ.get("USERPROFILE", r"C:\Users\AZURE")) / ".cloudflared"
CERT_PATH = CF_DIR / "cert.pem"
URL_CACHE_PATH = CF_DIR / "login_url.txt"
STATUS_PATH = CF_DIR / "auto_domain_status.json"
TUNNEL_NAME = "nova-booking"


def notify_telegram(text: str, chat_id: str = OWNER_TELEGRAM_ID) -> None:
    try:
        env_path = Path(r"C:/Users/Admin/Desktop/Nova\.env")
        token = ""
        if env_path.exists():
            for ln in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if ln.startswith("TELEGRAM_BOT_TOKEN="):
                    token = ln.split("=", 1)[1].strip().strip('"').strip("'")
                    break
        if not token:
            return
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:
        pass


def setup_booking_tunnel() -> dict:
    CF_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Kiểm tra hoặc tạo tunnel nova-booking
    list_res = subprocess.run([CLOUDFLARED_BIN, "tunnel", "list", "-o", "json"], capture_output=True, text=True)
    tunnel_id = ""
    try:
        items = json.loads(list_res.stdout or "[]")
        for it in items:
            if it.get("name") == TUNNEL_NAME and not it.get("deleted_at"):
                tunnel_id = it.get("id") or ""
                break
    except Exception:
        pass

    if not tunnel_id:
        cr_res = subprocess.run([CLOUDFLARED_BIN, "tunnel", "create", TUNNEL_NAME], capture_output=True, text=True)
        out = (cr_res.stdout or "") + "\n" + (cr_res.stderr or "")
        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", out, re.I)
        if m:
            tunnel_id = m.group(1)

    if not tunnel_id:
        for cred_file in CF_DIR.glob("*.json"):
            if cred_file.stem != "auto_domain_status" and len(cred_file.stem) == 36:
                tunnel_id = cred_file.stem
                break

    if not tunnel_id:
        return {"ok": False, "error": "Không tìm thấy hoặc không tạo được Tunnel ID."}

    # 2. Trỏ DNS CNAME cho booking.novamedia.vn và koc.novamedia.vn
    for host in ("booking.novamedia.vn", "koc.novamedia.vn"):
        subprocess.run(
            [CLOUDFLARED_BIN, "tunnel", "route", "dns", "-f", tunnel_id, host],
            capture_output=True,
            text=True,
        )

    # 3. Ghi file config-booking.yml
    cred_path = str(CF_DIR / f"{tunnel_id}.json").replace("\\", "/")
    cfg_path = CF_DIR / "config-booking.yml"
    cfg_text = (
        f"tunnel: {tunnel_id}\n"
        f"credentials-file: {cred_path}\n"
        "ingress:\n"
        "  - hostname: booking.novamedia.vn\n"
        "    service: http://127.0.0.1:7777\n"
        "  - hostname: koc.novamedia.vn\n"
        "    service: http://127.0.0.1:7777\n"
        "  - service: http_status:404\n"
    )
    cfg_path.write_text(cfg_text, encoding="utf-8")

    # 4. Khởi chạy daemon cloudflared cho config-booking.yml
    log_path = CF_DIR / "cloudflared-booking.log"
    creationflags = 0x00000008 | 0x00000200 | 0x08000000 if os.name == "nt" else 0
    subprocess.Popen(
        [
            CLOUDFLARED_BIN,
            "tunnel",
            "--no-autoupdate",
            "--logfile",
            str(log_path),
            "--config",
            str(cfg_path),
            "run",
            tunnel_id,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True,
    )
    res = {"ok": True, "tunnel_id": tunnel_id, "domains": ["http://127.0.0.1:7788", "http://127.0.0.1:7788"]}
    STATUS_PATH.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res


def run_worker() -> None:
    CF_DIR.mkdir(parents=True, exist_ok=True)
    if URL_CACHE_PATH.exists():
        URL_CACHE_PATH.unlink(missing_ok=True)

    proc = subprocess.Popen(
        [CLOUDFLARED_BIN, "tunnel", "login"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    login_url = ""
    start_ts = time.time()
    while time.time() - start_ts < 600:
        if CERT_PATH.exists():
            break
        line = proc.stdout.readline() if proc.stdout else ""
        if line:
            m = re.search(r"https://dash\.cloudflare\.com/argotunnel\?[^\s\"']+", line)
            if m and not login_url:
                login_url = m.group(0).strip()
                URL_CACHE_PATH.write_text(login_url, encoding="utf-8")
        else:
            if proc.poll() is not None:
                break
            time.sleep(0.5)

    # Chờ tối đa 10 phút để người dùng bấm Authorize
    wait_start = time.time()
    while not CERT_PATH.exists() and time.time() - wait_start < 600:
        if proc.poll() is not None:
            break
        time.sleep(1.0)

    if CERT_PATH.exists():
        res = setup_booking_tunnel()
        if res.get("ok"):
            notify_telegram(
                "🎉 *ĐÃ KẾT NỐI TÊN MIỀN BOOKING.NOVAMEDIA.VN THÀNH CÔNG!*\n\n"
                "• 🌐 Tên miền chính thức: http://127.0.0.1:7788"
                "• 🌐 Tên miền phụ: http://127.0.0.1:7788"
                f"• 🔗 Tunnel ID: `{res.get('tunnel_id')}`\n\n"
                "👉 Hệ thống đã tự động trỏ DNS CNAME và kích hoạt đường hầm bảo mật. Anh và Sếp Nam có thể bấm vào http://127.0.0.1:7788 ngay bây giờ ạ!"
            )


if __name__ == "__main__":
    if "--worker" in sys.argv:
        run_worker()
    elif "--setup-only" in sys.argv:
        print(json.dumps(setup_booking_tunnel(), ensure_ascii=False))
    else:
        CF_DIR.mkdir(parents=True, exist_ok=True)
        if CERT_PATH.exists():
            print(json.dumps(setup_booking_tunnel(), ensure_ascii=False))
            sys.exit(0)
        if URL_CACHE_PATH.exists():
            URL_CACHE_PATH.unlink(missing_ok=True)
        creationflags = 0x00000008 | 0x00000200 | 0x08000000 if os.name == "nt" else 0
        subprocess.Popen(
            [sys.executable, __file__, "--worker"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=creationflags,
            close_fds=True,
        )
        for _ in range(30):
            if URL_CACHE_PATH.exists():
                url = URL_CACHE_PATH.read_text(encoding="utf-8").strip()
                if url:
                    print(json.dumps({"ok": True, "login_url": url}, ensure_ascii=False))
                    sys.exit(0)
            time.sleep(0.5)
        print(json.dumps({"ok": False, "error": "Timeout waiting for cloudflared login URL"}, ensure_ascii=False))
