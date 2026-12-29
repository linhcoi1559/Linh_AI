#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
billing_threshold_monitor.py
Tự động quét số liệu Tiền (Billing & Thresholds) từ http://127.0.0.1:7788
Phát hiện:
  1. Số dư sắp chạm ngưỡng / vượt ngưỡng thanh toán (Headroom <= 500.000 đ hoặc <= $20 USD).
  2. TKQC rủi ro cao, nợ thẻ hoặc gần chạm spend cap (risk_level == 'high').
Gửi cảnh báo qua Zalo cá nhân từ Trợ lý Tracky Nguyen tới Sếp Nguyễn Hải Nam (4834742474070640013).
Lặp lại cảnh báo mỗi 5 phút cho đến khi được xử lý/xác nhận.
"""

import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import json
import time
import re
import ssl
import subprocess
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

BASE_URL = "http://127.0.0.1:7788"
STATE_DIR = Path(r"C:/Users/Admin/Desktop/Nova\system\memory")
STATE_FILE = STATE_DIR / "billing_alert_state.json"
TOKEN_CACHE_FILE = STATE_DIR / "adscheck_token_cache.json"
CREDENTIALS_FILE = STATE_DIR / "adscheck_credentials.json"

def get_credentials() -> Tuple[str, str]:
    email = os.environ.get("ADSCHECK_EMAIL")
    password = os.environ.get("ADSCHECK_PASSWORD")
    if email and password:
        return email, password
    if CREDENTIALS_FILE.exists():
        try:
            with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("email", ""), data.get("password", "")
        except Exception:
            pass
    return "phananh27103@gmail.com", "27012003"

ZALO_CONNECTOR_HOME = r"C:/Users/Admin/Desktop/Nova\server\connector-home\zalo-nguyen-hai-nam-5d4283"
ZALO_CLI_ENTRY = r"C:/Users/Admin/Desktop/Nova\server\tools\javis-zalo\node_modules\javis-zalo\src\index.js"
TARGET_ZALO_CHAT_ID = "4834742474070640013"  # Sếp Nguyễn Hải Nam

HEADROOM_LIMIT_VND = 500000.0
HEADROOM_LIMIT_USD = 20.0
REPEAT_INTERVAL_SECONDS = 300  # 5 phút
DISABLED_ACCOUNT_IDS = {"act_61366200", "act_139389574"}  # Tài khoản die đã gỡ theo chỉ đạo Sếp Nam

SSL_CTX = ssl.create_default_context()


def to_num(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "")
    if s.count(".") > 1:
        s = s.replace(".", "")
    m = re.search(r"[-+]?\d*\.?\d+", s)
    if m:
        try:
            return float(m.group(0))
        except ValueError:
            return 0.0
    return 0.0


def format_money(val: float, currency: str) -> str:
    if currency == "USD":
        return f"${val:,.2f}"
    return f"{int(round(val)):,} đ".replace(",", ".")


def get_token() -> str:
    """Lấy JWT token từ cache hoặc đăng nhập mới."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if TOKEN_CACHE_FILE.exists():
        try:
            with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
                c = json.load(f)
                token = c.get("token")
                exp = c.get("exp", 0)
                # Còn hạn ít nhất 1 giờ
                if token and exp > (time.time() + 3600):
                    return token
        except Exception:
            pass

    # Đăng nhập mới
    email, password = get_credentials()
    url = f"{BASE_URL}/api/auth/login"
    payload = json.dumps({"email": email, "password": password}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Nova-Agent/1.0 (+http://127.0.0.1:7788)",
            "Accept": "application/json"
        }
    )
    with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as r:
        res = json.loads(r.read().decode("utf-8"))
        if not res.get("ok") or not res.get("token"):
            raise RuntimeError(f"Đăng nhập adscheck thất bại: {res}")
        token = res["token"]
        exp = res.get("exp", time.time() + 7 * 86400)
        with open(TOKEN_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"token": token, "exp": exp, "user": res.get("user")}, f, ensure_ascii=False, indent=2)
        return token


def fetch_api(endpoint: str, token: str, timeout: int = 40, retries: int = 1) -> dict:
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "Nova-Agent/1.0 (+http://127.0.0.1:7788)",
            "Accept": "application/json"
        }
    )
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if attempt == retries:
                raise
            time.sleep(2)
    return {}


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_run": 0, "active_alerts": {}, "history": []}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def scan_violations() -> Tuple[List[dict], List[dict], List[str]]:
    """
    Quét tất cả tài khoản từ Adscheck.
    Độ bền cao: kết hợp /api/fb/accounts (nhanh), /api/fb/thresholds (nhanh)
    và /api/fb/billing?active=1 (chi tiết rủi ro). Nếu billing timeout, fallback sang thresholds.
    """
    token = get_token()

    # 1. Lấy danh sách tài khoản và trạng thái active (cực nhanh ~2s)
    name_map = {}
    active_account_ids = set()
    try:
        acc_data = fetch_api("/api/fb/accounts", token, timeout=10, retries=1)
        for a in acc_data.get("accounts", []):
            aid = a.get("id")
            if aid:
                name_map[aid] = a.get("name") or aid
                # Chỉ coi là active khi active == True và account_status == 1 (ACTIVE)
                if a.get("active") is True and a.get("account_status") == 1:
                    active_account_ids.add(aid)
    except Exception as e:
        print(f"[WARN] Không lấy được fb/accounts: {e}", file=sys.stderr)

    # 2. Lấy dữ liệu ngưỡng & số dư từ Billing Hub (cực nhanh ~1s)
    thresholds_map = {}
    try:
        th_data = fetch_api("/api/fb/thresholds", token, timeout=15, retries=1)
        thresholds_map = th_data.get("thresholds", {})
    except Exception as e:
        print(f"[WARN] Không lấy được fb/thresholds: {e}", file=sys.stderr)

    # 3. Thử lấy dữ liệu billing chi tiết (chứa rủi ro & Graph balance)
    billing_accounts = []
    try:
        b_data = fetch_api("/api/fb/billing?active=1", token, timeout=50, retries=1)
        billing_accounts = b_data.get("accounts", [])
    except Exception as e:
        print(f"[WARN] /api/fb/billing timed out hoặc lỗi ({e}), fallback sang thresholds cache", file=sys.stderr)

    # Nếu có billing_accounts, dùng làm nguồn chính
    # Nếu không có (do timeout), tổng hợp từ thresholds_map + name_map
    near_threshold = []
    high_risk = []
    all_account_ids = []

    if billing_accounts:
        for acc in billing_accounts:
            aid = acc.get("id")
            if not aid:
                continue
            # Bỏ qua tài khoản die / bị vô hiệu hoá theo danh sách cứng và status
            if aid in DISABLED_ACCOUNT_IDS:
                continue
            if active_account_ids and aid not in active_account_ids:
                continue
            if acc.get("active") is False or (acc.get("account_status") is not None and acc.get("account_status") != 1):
                continue

            all_account_ids.append(aid)
            name = acc.get("name") or name_map.get(aid, aid)
            currency = acc.get("currency", "VND")
            th_info = thresholds_map.get(aid, {})

            th_amount = to_num(th_info.get("amount"))
            bal_acc = to_num(acc.get("balance"))
            bal_th = to_num(th_info.get("balance"))
            curr_bal = bal_acc if bal_acc > 0 else bal_th

            spend_today = to_num(acc.get("spend_today"))
            risks = acc.get("risks", [])
            risk_level = acc.get("risk_level", "ok")

            # Nhận diện lỗi nợ thẻ / thanh toán không thành công
            has_payment_failed = False
            for r in risks:
                code = str(r.get("code", "")).upper()
                if "PAYMENT_FAILED" in code or "UNSETTLED" in code:
                    has_payment_failed = True
                    break

            # QUY TẮC CỐT LÕI (Sếp Nam duyệt 13-14/10/2026):
            # Nếu tài khoản không phát sinh chi tiêu hôm nay (spend_today <= 0) VÀ không bị nợ thẻ:
            # Bỏ qua hoàn toàn, không quét HIGH_BALANCE và không quét chạm ngưỡng.
            if spend_today <= 0 and not has_payment_failed:
                continue

            limit = HEADROOM_LIMIT_USD if currency == "USD" else HEADROOM_LIMIT_VND
            is_near = False
            headroom = 0.0

            if th_amount > 0:
                headroom = th_amount - curr_bal
                if headroom <= limit:
                    is_near = True
                    near_threshold.append({
                        "id": aid,
                        "name": name,
                        "currency": currency,
                        "balance": curr_bal,
                        "threshold": th_amount,
                        "headroom": headroom,
                        "risks": risks,
                        "risk_level": risk_level,
                        "reason": "near_threshold",
                        "spend_today": spend_today,
                        "has_payment_failed": has_payment_failed,
                    })

            is_high_risk = (risk_level == "high") or has_payment_failed
            for r in risks:
                code = str(r.get("code", "")).upper()
                if code in ["HIGH_BALANCE", "SPEND_CAP_CRITICAL", "PAYMENT_FAILED", "UNSETTLED"]:
                    is_high_risk = True

            if is_high_risk and not is_near:
                high_risk.append({
                    "id": aid,
                    "name": name,
                    "currency": currency,
                    "balance": curr_bal,
                    "threshold": th_amount,
                    "headroom": headroom,
                    "risks": risks,
                    "risk_level": risk_level,
                    "reason": "high_risk",
                    "spend_today": spend_today,
                    "has_payment_failed": has_payment_failed,
                })
    else:
        # Fallback từ thresholds_map (chỉ lấy tài khoản active)
        for aid, th_info in thresholds_map.items():
            if aid in DISABLED_ACCOUNT_IDS:
                continue
            if active_account_ids and aid not in active_account_ids:
                continue
            all_account_ids.append(aid)
            name = name_map.get(aid, aid)
            currency = th_info.get("currency", "VND")
            th_amount = to_num(th_info.get("amount"))
            curr_bal = to_num(th_info.get("balance"))

            limit = HEADROOM_LIMIT_USD if currency == "USD" else HEADROOM_LIMIT_VND
            if th_amount > 0:
                headroom = th_amount - curr_bal
                if headroom <= limit:
                    near_threshold.append({
                        "id": aid,
                        "name": name,
                        "currency": currency,
                        "balance": curr_bal,
                        "threshold": th_amount,
                        "headroom": headroom,
                        "risks": [],
                        "risk_level": "medium" if headroom > 0 else "high",
                        "reason": "near_threshold"
                    })

    return near_threshold, high_risk, all_account_ids, active_account_ids


def build_alert_message(near_th: List[dict], high_rk: List[dict], is_repeat: bool = False, repeat_count: int = 1) -> str:
    """Tạo nội dung tin nhắn gửi Sếp Nam theo đúng văn phong Tracky Nguyen trên Zalo."""
    lines = []
    
    if is_repeat:
        lines.append(f"Dạ sếp Nam, Tracky xin nhắc lại lần {repeat_count} về cảnh báo tiền và rủi ro TKQC ạ:")
    else:
        lines.append("Dạ sếp Nam, Tracky báo cáo cảnh báo tiền và rủi ro TKQC trên Adscheck ạ:")
    lines.append("")

    # 1. Tách riêng các tài khoản bị NỢ TIỀN / LỖI THANH TOÁN THẺ (ưu tiên cao nhất theo chỉ đạo Sếp Nam)
    payment_failed_items = [it for it in (near_th + high_rk) if it.get("has_payment_failed")]
    other_near_th = [it for it in near_th if not it.get("has_payment_failed")]
    other_high_rk = [it for it in high_rk if not it.get("has_payment_failed")]

    if payment_failed_items:
        lines.append("🚨 CÁC TÀI KHOẢN BỊ NỢ TIỀN / LỖI THANH TOÁN THẺ:")
        seen_failed = set()
        for item in payment_failed_items:
            aid = item["id"]
            if aid in seen_failed:
                continue
            seen_failed.add(aid)
            name = item["name"]
            curr = item["currency"]
            bal_str = format_money(item["balance"], curr)
            lines.append(f"• {name} ({aid}):")
            lines.append(f"  - Số tiền nợ: {bal_str}")
            lines.append("  - Tình trạng: Thanh toán thẻ không thành công, cần sếp xử lý thanh toán gấp để tránh dừng ads")
        lines.append("")

    if other_near_th:
        lines.append("🔴 CÁC TÀI KHOẢN SẮP CHẠM HOẶC ĐÃ VƯỢT NGƯỠNG:")
        for item in other_near_th:
            name = item["name"]
            aid = item["id"]
            curr = item["currency"]
            bal_str = format_money(item["balance"], curr)
            th_str = format_money(item["threshold"], curr)
            hr = item["headroom"]

            lines.append(f"• {name} ({aid}):")
            lines.append(f"  - Số dư: {bal_str} / Ngưỡng: {th_str}")
            if hr < 0:
                vượt = format_money(abs(hr), curr)
                lines.append(f"  - Tình trạng: Đã vượt ngưỡng {vượt}, cần thanh toán để tránh ngắt ads")
            else:
                còn = format_money(hr, curr)
                lines.append(f"  - Còn cách ngưỡng: {còn} (dưới hạn mức 500k)")
        lines.append("")

    if other_high_rk:
        lines.append("⚠️ CÁC TÀI KHOẢN RỦI RO CAO / TÍCH BILL LỚN (ĐANG CHI TIÊU):")
        for item in other_high_rk:
            name = item["name"]
            aid = item["id"]
            curr = item["currency"]
            bal_str = format_money(item["balance"], curr)
            th_str = format_money(item["threshold"], curr) if item["threshold"] > 0 else "Chưa rõ"
            risk_codes = ", ".join([r.get("label", r.get("code", "")) for r in item.get("risks", [])]) or "Rủi ro cao"

            lines.append(f"• {name} ({aid}):")
            lines.append(f"  - Số dư hiện tại: {bal_str} (Ngưỡng: {th_str})")
            lines.append(f"  - Rủi ro ghi nhận: {risk_codes}")
        lines.append("")

    lines.append("Sếp kiểm tra thẻ nạp và xác nhận giúp em trên Adscheck để hệ thống chạy ổn định nha sếp.")
    
    # Chuẩn hoá văn phong: Không dùng em dash, không dùng dấu chấm than, bỏ markdown sao
    msg = "\n".join(lines)
    msg = msg.replace("—", "-").replace("–", "-").replace("!", "")
    return msg


def build_resolved_message(resolved_items: List[dict]) -> str:
    """Báo cáo khi một TKQC đã được xử lý/thanh toán xong."""
    lines = [
        "Dạ sếp Nam, Tracky xin cập nhật: các TKQC sau đã thanh toán hoặc đã xử lý xong ngưỡng an toàn ạ:",
        ""
    ]
    for item in resolved_items:
        name = item.get("name", item.get("id"))
        aid = item.get("id")
        curr = item.get("currency", "VND")
        bal_str = format_money(item.get("balance", 0), curr)
        lines.append(f"• {name} ({aid}): Số dư hiện tại {bal_str} (đã an toàn)")
    lines.append("")
    lines.append("Tracky đã tự động gỡ cảnh báo cho các tài khoản này nha sếp.")
    msg = "\n".join(lines)
    msg = msg.replace("—", "-").replace("–", "-").replace("!", "")
    return msg


def _split_zalo_chunks(text: str, max_chars: int = 1500) -> List[str]:
    """Tách tin nhắn dài thành các đoạn <= max_chars theo dòng để Zalo không từ chối tin quá dài (>2000 ký tự)."""
    clean = str(text or "").strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    chunks: List[str] = []
    current_lines: List[str] = []
    current_len = 0
    for line in clean.splitlines():
        line_len = len(line) + (1 if current_lines else 0)
        if current_lines and current_len + line_len > max_chars:
            chunks.append("\n".join(current_lines).strip())
            current_lines = [line]
            current_len = len(line)
        else:
            current_lines.append(line)
            current_len += line_len
    if current_lines:
        chunks.append("\n".join(current_lines).strip())
    return [c for c in chunks if c]


def send_zalo_message(text: str) -> Tuple[bool, str]:
    """Gửi tin nhắn qua Zalo CLI từ tài khoản Tracky Nguyen tới Sếp Nam (tự động chia đoạn và xác thực msgId)."""
    if not os.path.exists(ZALO_CLI_ENTRY):
        return False, f"Không tìm thấy Zalo CLI tại {ZALO_CLI_ENTRY}"

    env = os.environ.copy()
    env["HOME"] = ZALO_CONNECTOR_HOME
    env["USERPROFILE"] = ZALO_CONNECTOR_HOME

    chunks = _split_zalo_chunks(text, max_chars=1500)
    if not chunks:
        return False, "Nội dung tin nhắn trống"

    msg_ids: List[str] = []
    for idx, chunk in enumerate(chunks):
        if idx > 0:
            time.sleep(1.2)
        cmd = [
            "node",
            ZALO_CLI_ENTRY,
            "--json",
            "msg",
            "send",
            "-t", "0",
            "--md",
            "--",
            TARGET_ZALO_CHAT_ID,
            chunk,
        ]
        try:
            res = subprocess.run(cmd, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=25)
            out_str = (res.stdout or "").strip()
            err_str = (res.stderr or "").strip()
            if res.returncode != 0:
                return False, f"Exit {res.returncode} (chunk {idx + 1}/{len(chunks)}): {err_str or out_str}"
            if '"msgId"' not in out_str:
                return False, f"Zalo CLI không trả về msgId (chunk {idx + 1}/{len(chunks)}): stderr={err_str} | stdout={out_str}"
            msg_ids.append(out_str)
        except Exception as e:
            return False, f"Lỗi gửi chunk {idx + 1}/{len(chunks)}: {e}"

    return True, " | ".join(msg_ids)


def check_user_acknowledgement() -> Optional[float]:
    """Kiểm tra tin nhắn xác nhận đã nạp tiền từ Sếp Nam trong bot_c2228d321e.jsonl."""
    log_file = Path(r"C:/Users/Admin/Desktop/Nova\server\chatbot-logs\bot_c2228d321e.jsonl")
    if not log_file.exists():
        return None
    try:
        keywords = ["nạp được rồi", "đã nạp", "nạp rồi", "check và nạp", "đã thanh toán", "xác nhận nạp", "chốt phương án"]
        last_ack_ts = 0.0
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                    if entry.get("chat_id") == TARGET_ZALO_CHAT_ID:
                        text = str(entry.get("hoi", "")).lower()
                        if any(k in text for k in keywords):
                            ts = float(entry.get("ts", 0))
                            if ts > last_ack_ts:
                                last_ack_ts = ts
                except Exception:
                    pass
        return last_ack_ts if last_ack_ts > 0 else None
    except Exception:
        return None


def run_monitor(dry_run: bool = False, force: bool = False) -> dict:
    """Hàm chạy chu kỳ giám sát."""
    now = time.time()
    state = load_state()
    active_alerts = state.get("active_alerts", {})

    # Kiểm tra xác nhận nạp tiền từ Sếp Nam để áp dụng snooze 24h
    latest_ack_ts = check_user_acknowledgement()
    if latest_ack_ts:
        for aid, ainfo in active_alerts.items():
            # Nếu sếp đã xác nhận sau thời điểm cảnh báo lần đầu, hoặc trong vòng 24h qua
            if (now - latest_ack_ts) < (24 * 3600):
                ainfo["acknowledged"] = True
                ainfo["snooze_until"] = latest_ack_ts + (24 * 3600)

    near_th, high_rk, _, active_ids = scan_violations()
    current_violations = {item["id"]: item for item in (near_th + high_rk)}

    # Dọn dẹp âm thầm các tài khoản die / không còn active khỏi active_alerts
    if active_ids:
        for aid in list(active_alerts.keys()):
            if aid not in active_ids:
                active_alerts.pop(aid, None)

    # 1. Kiểm tra tài khoản đã hết vi phạm (Resolved - chỉ tính tài khoản active)
    resolved_ids = []
    resolved_items = []
    for aid, alert_info in list(active_alerts.items()):
        if aid not in current_violations:
            resolved_ids.append(aid)
            resolved_items.append(alert_info)

    # 2. Phân loại vi phạm mới vs vi phạm lặp lại
    new_violations = []
    repeat_violations = []

    for aid, item in current_violations.items():
        if aid not in active_alerts:
            # Tài khoản vi phạm mới hoàn toàn: kiểm tra xem sếp có đang snooze không
            # Nếu sếp vừa xác nhận nạp chung trong 24h, tạm đưa vào active nhưng không spam nếu không có lỗi thanh toán thẻ
            is_critical = False
            for r in item.get("risks", []):
                code = str(r.get("code", "")).upper()
                if "PAYMENT_FAILED" in code or "DISABLED" in code:
                    is_critical = True

            if latest_ack_ts and (now - latest_ack_ts) < (24 * 3600) and not is_critical:
                # Đang trong 24h sau khi sếp nạp: ghi nhận nhưng snooze
                active_alerts[aid] = {
                    "id": aid,
                    "name": item["name"],
                    "currency": item["currency"],
                    "balance": item["balance"],
                    "threshold": item["threshold"],
                    "reason": item["reason"],
                    "first_alerted_at": now,
                    "last_alerted_at": now,
                    "alert_count": 1,
                    "acknowledged": True,
                    "snooze_until": latest_ack_ts + (24 * 3600)
                }
            else:
                new_violations.append(item)
        else:
            alert_info = active_alerts[aid]
            snooze_until = alert_info.get("snooze_until", 0)
            is_snoozed = (now < snooze_until) or alert_info.get("acknowledged", False)

            # Chỉ vượt rào snooze khi phát sinh lỗi thẻ thật (PAYMENT_FAILED)
            is_critical = False
            for r in item.get("risks", []):
                code = str(r.get("code", "")).upper()
                if "PAYMENT_FAILED" in code:
                    is_critical = True

            last_alerted = alert_info.get("last_alerted_at", 0)
            if force or is_critical or (not is_snoozed and (now - last_alerted) >= REPEAT_INTERVAL_SECONDS):
                repeat_violations.append(item)

    summary_result = {
        "timestamp": now,
        "total_violations": len(current_violations),
        "near_threshold_count": len(near_th),
        "high_risk_count": len(high_rk),
        "new_count": len(new_violations),
        "repeat_count": len(repeat_violations),
        "resolved_count": len(resolved_ids),
        "sent_alert": False,
        "sent_resolved": False,
        "dry_run": dry_run,
        "force": force
    }

    # 3. Gửi cảnh báo mới hoặc nhắc lại
    items_to_alert = []
    is_repeat = False
    repeat_num = 1

    if new_violations:
        # Có tài khoản vi phạm mới -> cảnh báo toàn bộ danh sách vi phạm hiện hành
        items_to_alert = list(current_violations.values())
        is_repeat = False
    elif repeat_violations or (force and current_violations):
        # Không có vi phạm mới, nhưng đã đủ 5 phút để nhắc lại (hoặc force)
        items_to_alert = list(current_violations.values())
        is_repeat = True
        # Lấy số lần nhắc cao nhất
        counts = [active_alerts[aid].get("alert_count", 1) for aid in current_violations if aid in active_alerts]
        max_rep = max(counts) if counts else 1
        repeat_num = max_rep + 1

    if items_to_alert:
        near_sub = [x for x in items_to_alert if x["reason"] == "near_threshold"]
        risk_sub = [x for x in items_to_alert if x["reason"] == "high_risk"]
        alert_msg = build_alert_message(near_sub, risk_sub, is_repeat=is_repeat, repeat_count=repeat_num)

        if dry_run:
            print("[DRY-RUN] Tin nhắn cảnh báo sẽ gửi:")
            print(alert_msg)
            summary_result["sent_alert"] = True
        else:
            ok, err = send_zalo_message(alert_msg)
            if ok:
                summary_result["sent_alert"] = True
                print(f"[SUCCESS] Đã gửi cảnh báo Zalo tới {TARGET_ZALO_CHAT_ID}")
            else:
                print(f"[ERROR] Gửi Zalo thất bại: {err}", file=sys.stderr)

        # Cập nhật trạng thái active_alerts (chỉ khi không phải dry_run)
        if summary_result["sent_alert"] and not dry_run:
            for item in current_violations.values():
                aid = item["id"]
                if aid in active_alerts:
                    active_alerts[aid]["last_alerted_at"] = now
                    active_alerts[aid]["alert_count"] = active_alerts[aid].get("alert_count", 1) + (1 if is_repeat else 0)
                    active_alerts[aid]["balance"] = item["balance"]
                else:
                    active_alerts[aid] = {
                        "id": aid,
                        "name": item["name"],
                        "currency": item["currency"],
                        "balance": item["balance"],
                        "threshold": item["threshold"],
                        "reason": item["reason"],
                        "first_alerted_at": now,
                        "last_alerted_at": now,
                        "alert_count": 1,
                        "acknowledged": False
                    }

    # 4. Gửi thông báo khi có tài khoản đã xử lý (resolved)
    if resolved_items:
        resolved_msg = build_resolved_message(resolved_items)
        if dry_run:
            print("[DRY-RUN] Tin nhắn gỡ cảnh báo:")
            print(resolved_msg)
            summary_result["sent_resolved"] = True
        else:
            ok, err = send_zalo_message(resolved_msg)
            if ok:
                summary_result["sent_resolved"] = True
                print(f"[SUCCESS] Đã gửi thông báo xử lý thành công tới {TARGET_ZALO_CHAT_ID}")
            else:
                print(f"[ERROR] Gửi Zalo thông báo xử lý thất bại: {err}", file=sys.stderr)

        # Xoá khỏi active_alerts và lưu history (chỉ khi không phải dry_run)
        if not dry_run:
            history = state.get("history", [])
            for aid in resolved_ids:
                if aid in active_alerts:
                    item = active_alerts.pop(aid)
                    item["resolved_at"] = now
                    history.append(item)
            state["history"] = history[-50:]  # Giữ 50 bản ghi gần nhất

    if not dry_run:
        state["last_run"] = now
        state["active_alerts"] = active_alerts
        save_state(state)

    try:
        import ads_new_page_monitor
        pw_res = ads_new_page_monitor.run_new_page_watch(dry_run=dry_run)
        summary_result["new_page_watch"] = {
            "accounts_scanned": pw_res.get("accounts_scanned", 0),
            "new_page_alerts_count": pw_res.get("new_page_alerts_count", 0)
        }
    except Exception as pw_err:
        print(f"[WARN] ads_new_page_monitor error: {pw_err}", file=sys.stderr)

    return summary_result


def acknowledge_alerts(account_id: Optional[str] = None) -> bool:
    """Xác nhận đã tiếp nhận cảnh báo để dừng lặp lại 5 phút."""
    state = load_state()
    active_alerts = state.get("active_alerts", {})
    if not active_alerts:
        return False
    if account_id:
        if account_id in active_alerts:
            active_alerts[account_id]["acknowledged"] = True
            save_state(state)
            return True
        return False
    for aid in active_alerts:
        active_alerts[aid]["acknowledged"] = True
    save_state(state)
    return True


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    force = "--force" in sys.argv
    if "--ack-all" in sys.argv:
        acknowledge_alerts()
        print("Đã xác nhận (acknowledge) toàn bộ cảnh báo đang hoạt động.")
        sys.exit(0)
    res = run_monitor(dry_run=dry, force=force)
    print("\nKết quả giám sát:")
    print(json.dumps(res, indent=2, ensure_ascii=False))
