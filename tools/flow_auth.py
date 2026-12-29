#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nova — Google Flow Accounts & Live 2FA TOTP Generator
=========================================================
Quản lý và sinh mã 2FA 6 số tự động theo thời gian thực (RFC 6238)
cho 4 tài khoản Google Flow của Nova.
"""

import sys
import json
import time
import hmac
import hashlib
import struct
import base64
from pathlib import Path

ACCOUNTS_FILE = Path(__file__).resolve().parent.parent / "data" / "google_flow_accounts.json"


def generate_totp(secret: str) -> tuple[str, int]:
    """Sinh mã 6 số TOTP và số giây còn lại của chu kỳ 30s."""
    clean_secret = secret.replace(" ", "").upper()
    key = base64.b32decode(clean_secret)
    now = time.time()
    intervals_no = int(now // 30)
    seconds_remaining = 30 - int(now % 30)
    
    msg = struct.pack(">Q", intervals_no)
    h = hmac.new(key, msg, hashlib.sha1).digest()
    offset = h[19] & 15
    code_int = (struct.unpack(">I", h[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000
    return f"{code_int:06d}", seconds_remaining


def load_accounts() -> list[dict]:
    if not ACCOUNTS_FILE.exists():
        print(f"Lỗi: Không tìm thấy file {ACCOUNTS_FILE}", file=sys.stderr)
        return []
    with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("accounts", [])


def cmd_list():
    accounts = load_accounts()
    print("=" * 70)
    print("DANH SÁCH TÀI KHOẢN GOOGLE FLOW & MÃ 2FA LIVE (NOVA MEDIA)")
    print("=" * 70)
    for idx, acc in enumerate(accounts, 1):
        totp_code, rem = generate_totp(acc["totp_secret"])
        print(f"[{idx}] {acc['email']}")
        print(f"    Mật khẩu : {acc['password']}")
        print(f"    Mã 2FA   : {totp_code} (hết hạn sau {rem}s)")
        print(f"    Trạng thái: {acc['status']}")
        print("-" * 70)


def cmd_get(identifier: str):
    accounts = load_accounts()
    target = None
    if identifier.isdigit():
        idx = int(identifier) - 1
        if 0 <= idx < len(accounts):
            target = accounts[idx]
    else:
        for acc in accounts:
            if identifier.lower() in acc["email"].lower() or identifier.lower() == acc["id"].lower():
                target = acc
                break

    if not target:
        print(f"Không tìm thấy tài khoản với từ khóa: {identifier}", file=sys.stderr)
        sys.exit(1)

    totp_code, rem = generate_totp(target["totp_secret"])
    res = {
        "id": target["id"],
        "email": target["email"],
        "password": target["password"],
        "totp_code": totp_code,
        "seconds_remaining": rem,
        "totp_secret": target["totp_secret"]
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "get" and len(sys.argv) > 2:
        cmd_get(sys.argv[2])
    else:
        cmd_list()
