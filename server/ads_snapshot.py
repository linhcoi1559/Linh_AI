"""
ads_snapshot.py - Engine chốt sổ và tích lũy dữ liệu Meta Ads hàng ngày của Nova.

Mục tiêu:
1. Tự động lưu bản ghi chốt sổ (Snapshot) chi tiết theo ngày vào <brain>/memory/ads_history/<YYYY-MM-DD>.json.
2. Bóc tách tới từng chiến dịch (Camp), phân loại dự án (Tâm linh, Rượu, Spa, Media).
3. Cho phép truy vấn lịch sử nhiều ngày, so sánh xu hướng (Hôm nay vs Hôm qua, Tuần này vs Tuần trước).
4. Phục vụ cảnh báo sớm: Camp nào CPR tăng vọt, Camp nào tiêu nhiều tiền nhưng không ra chuyển đổi.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import secrets_store

PROJECT_ROOT = Path(__file__).parent.parent
VN_TZ = timezone(timedelta(hours=7))

# 5 tài khoản quảng cáo cốt lõi của công ty
CORE_ACCOUNTS = [
    {"id": "act_1775619873765035", "name": "PA 13", "currency": "USD"},
    {"id": "act_244792934644890", "name": "PA 25", "currency": "VND"},
    {"id": "act_230387959917641", "name": "OTA 02", "currency": "VND"},
    {"id": "act_1016779804737139", "name": "PA 28", "currency": "VND"},
    {"id": "act_918826837678271", "name": "PA 27", "currency": "VND"},
]

# Quy tắc phân loại chiến dịch theo Dự án / Sản phẩm
PROJECT_RULES = [
    {
        "project": "tam_linh_chep_kinh",
        "label": "Tâm Linh - Sách Chép Kinh",
        "keywords": ["chép kinh", "chep kinh", "sách chép kinh", "minh thư - chép kinh"]
    },
    {
        "project": "tam_linh_nu_lu",
        "label": "Tâm Linh - Nụ Lư Trầm",
        "keywords": ["nụ lư", "nu lu", "nụ trầm", "nu tram", "trầm hương"]
    },
    {
        "project": "tam_linh_vong_hat",
        "label": "Tâm Linh - Vòng Hạt 108",
        "keywords": ["vòng hạt", "vong hat", "108", "vòng chuỗi"]
    },
    {
        "project": "tam_linh_chung",
        "label": "Tâm Linh - Đức Hạnh chung",
        "keywords": ["tâm linh", "tam linh", "đức hạnh", "duc hanh"]
    },
    {
        "project": "ruou_hoang_hoa",
        "label": "Rượu Hoàng Hóa",
        "keywords": ["rượu", "ruou", "hoàng hóa", "hoang hoa"]
    },
    {
        "project": "spa_tmv",
        "label": "Spa / Thẩm Mỹ Viện",
        "keywords": ["spa", "tmv", "thẩm mỹ", "thẩm mỹ", "tham my"]
    },
    {
        "project": "agency_media",
        "label": "Dịch vụ Agency / Thuê TK",
        "keywords": ["dvu-nova", "thuê tk", "thue tk", "tk ads"]
    }
]


def classify_campaign(name: str) -> Tuple[str, str]:
    """Phân loại chiến dịch theo tên dự án / nhãn."""
    name_lower = (name or "").lower()
    for rule in PROJECT_RULES:
        for kw in rule["keywords"]:
            if kw in name_lower:
                return rule["project"], rule["label"]
    return "khac", "Dự án khác"


def get_meta_access_token() -> str:
    """Giải mã access token từ server/.oauth_mcp.json."""
    oauth_file = PROJECT_ROOT / "server" / ".oauth_mcp.json"
    if not oauth_file.is_file():
        raise RuntimeError(f"Không tìm thấy file oauth: {oauth_file}")
    data = json.loads(oauth_file.read_text(encoding="utf-8"))
    entry = data.get("98024e3271d4") or {}
    enc_token = entry.get("access_token") or ""
    if not enc_token:
        raise RuntimeError("Không tìm thấy access_token trong .oauth_mcp.json")
    if enc_token.startswith("enc:"):
        token = secrets_store.decrypt(enc_token)
    else:
        token = enc_token
    if not token:
        raise RuntimeError("Không thể giải mã access token Meta Ads")
    return token


def fetch_account_insights(act_id: str, date_preset: str = "today", token: str = "", date_str: str = "") -> dict:
    """Quét dữ liệu Meta Insights cấp chiến dịch cho 1 tài khoản (fallback tự động qua Ads Metrics Hub khi token local hết hạn)."""
    try:
        if not token:
            token = get_meta_access_token()
        fields = "campaign_id,campaign_name,spend,actions,impressions,clicks"
        url = f"https://graph.facebook.com/v25.0/{act_id}/insights?date_preset={date_preset}&level=campaign&fields={fields}&limit=100&access_token={token}"
        ctx = ssl.create_default_context()
        req = urllib.request.Request(url, headers={"User-Agent": "Nova-OS/1.0"})
        with urllib.request.urlopen(req, context=ctx, timeout=25) as res:
            return json.loads(res.read().decode("utf-8"))
    except Exception:
        import billing_threshold_monitor as btm
        jwt = btm.get_token()
        d_str = date_str or datetime.now(VN_TZ).strftime("%Y-%m-%d")
        res = btm.fetch_api(f"/api/metrics?mode=account&ad_account_id={act_id}&since={d_str}&until={d_str}", jwt, timeout=55, retries=1)
        data_items = []
        for c in res.get("campaigns", []):
            actions = []
            mess = int(c.get("messaging") or c.get("conversations") or 0)
            purchases = int(c.get("purchases") or 0)
            if mess > 0:
                actions.append({"action_type": "onsite_conversion.messaging_conversation_started_7d", "value": str(mess)})
            if purchases > 0:
                actions.append({"action_type": "purchase", "value": str(purchases)})
            data_items.append({
                "campaign_id": str(c.get("campaign_id") or ""),
                "campaign_name": c.get("campaign_name") or "Không tên",
                "spend": str(c.get("spend") or 0),
                "impressions": str(c.get("impressions") or 0),
                "clicks": str(c.get("clicks") or 0),
                "actions": actions,
            })
        return {"data": data_items}


def parse_campaign_data(raw_item: dict, currency: str) -> dict:
    """Bóc tách 5 chỉ số vàng từ 1 raw campaign insight."""
    name = raw_item.get("campaign_name", "Không tên")
    cid = raw_item.get("campaign_id", "")
    spend = float(raw_item.get("spend", 0.0))
    actions = raw_item.get("actions", []) or []

    mess = 0
    orders = 0
    comments = 0

    has_purchase = any(a.get("action_type") == "purchase" for a in actions)
    for a in actions:
        atype = a.get("action_type", "")
        aval = int(float(a.get("value", 0)))
        if atype in ("onsite_conversion.messaging_conversation_started_7d", "messaging_conversation_started_7d"):
            mess += aval
        elif atype == "purchase":
            orders += aval
        elif atype == "onsite_web_purchase" and not has_purchase:
            orders += aval
        elif atype == "comment":
            comments += aval

    cpr = round(spend / mess, 2 if currency == "USD" else 0) if mess > 0 else 0
    proj_key, proj_label = classify_campaign(name)

    return {
        "id": cid,
        "name": name,
        "spend": spend,
        "currency": currency,
        "messages": mess,
        "orders": orders,
        "comments": comments,
        "cpr": cpr,
        "impressions": int(raw_item.get("impressions", 0)),
        "clicks": int(raw_item.get("clicks", 0)),
        "project_key": proj_key,
        "project_label": proj_label
    }


def create_daily_snapshot(brain_root: Optional[Path] = None, date_preset: str = "today", date_str: str = "") -> dict:
    """Tạo bản snapshot dữ liệu Ads hoàn chỉnh của ngày hôm nay và ghi vào memory/ads_history/."""
    now = datetime.now(VN_TZ)
    if not date_str:
        date_str = now.strftime("%Y-%m-%d")

    token = get_meta_access_token()
    accounts_result = {}
    summary = {
        "total_spend_vnd": 0.0,
        "total_spend_usd": 0.0,
        "total_messages": 0,
        "total_orders": 0,
        "total_comments": 0,
        "total_impressions": 0,
        "total_clicks": 0,
        "active_campaigns_count": 0
    }
    project_summary = {}

    for acc in CORE_ACCOUNTS:
        act_id = acc["id"]
        acc_name = acc["name"]
        currency = acc["currency"]
        try:
            raw_data = fetch_account_insights(act_id, date_preset=date_preset, token=token)
            campaigns = []
            acc_spend = 0.0
            acc_mess = 0
            acc_orders = 0
            acc_comments = 0

            for item in raw_data.get("data", []):
                camp = parse_campaign_data(item, currency)
                if camp["spend"] > 0:
                    campaigns.append(camp)
                    acc_spend += camp["spend"]
                    acc_mess += camp["messages"]
                    acc_orders += camp["orders"]
                    acc_comments += camp["comments"]

                    # Cộng dồn summary
                    if currency == "USD":
                        summary["total_spend_usd"] += camp["spend"]
                    else:
                        summary["total_spend_vnd"] += camp["spend"]
                    summary["total_messages"] += camp["messages"]
                    summary["total_orders"] += camp["orders"]
                    summary["total_comments"] += camp["comments"]
                    summary["total_impressions"] += camp["impressions"]
                    summary["total_clicks"] += camp["clicks"]
                    summary["active_campaigns_count"] += 1

                    # Nhóm theo dự án
                    pkey = camp["project_key"]
                    if pkey not in project_summary:
                        project_summary[pkey] = {
                            "label": camp["project_label"],
                            "spend_vnd": 0.0,
                            "spend_usd": 0.0,
                            "messages": 0,
                            "orders": 0,
                            "comments": 0,
                            "campaigns": []
                        }
                    if currency == "USD":
                        project_summary[pkey]["spend_usd"] += camp["spend"]
                    else:
                        project_summary[pkey]["spend_vnd"] += camp["spend"]
                    project_summary[pkey]["messages"] += camp["messages"]
                    project_summary[pkey]["orders"] += camp["orders"]
                    project_summary[pkey]["comments"] += camp["comments"]
                    project_summary[pkey]["campaigns"].append(camp["name"])

            # Sắp xếp các camp chi tiêu nhiều nhất lên đầu
            campaigns.sort(key=lambda x: x["spend"], reverse=True)

            accounts_result[act_id] = {
                "name": acc_name,
                "currency": currency,
                "spend": round(acc_spend, 2 if currency == "USD" else 0),
                "messages": acc_mess,
                "orders": acc_orders,
                "comments": acc_comments,
                "campaigns_count": len(campaigns),
                "campaigns": campaigns
            }
        except Exception as e:
            accounts_result[act_id] = {
                "name": acc_name,
                "currency": currency,
                "error": str(e),
                "spend": 0.0,
                "messages": 0,
                "campaigns": []
            }

    summary["total_spend_usd"] = round(summary["total_spend_usd"], 2)
    summary["total_spend_vnd"] = round(summary["total_spend_vnd"], 0)

    snapshot_data = {
        "date": date_str,
        "updated_at": now.timestamp(),
        "updated_at_human": now.strftime("%H:%M %d/%m/%Y"),
        "summary": summary,
        "projects": project_summary,
        "accounts": accounts_result
    }

    # Ghi vào file trong brain
    target_dirs = []
    if brain_root:
        target_dirs.append(Path(brain_root) / "memory" / "ads_history")
    else:
        target_dirs.append(PROJECT_ROOT / "brains" / "Brain Default" / "memory" / "ads_history")
        target_dirs.append(PROJECT_ROOT / "system" / "memory" / "ads_history")

    for d in target_dirs:
        try:
            d.mkdir(parents=True, exist_ok=True)
            snapshot_file = d / f"{date_str}.json"
            snapshot_file.write_text(json.dumps(snapshot_data, ensure_ascii=False, indent=2), encoding="utf-8")

            # Cập nhật index timeline
            index_file = d / "index.json"
            index_data = {}
            if index_file.is_file():
                try:
                    index_data = json.loads(index_file.read_text(encoding="utf-8"))
                except Exception:
                    index_data = {}
            index_data[date_str] = {
                "spend_vnd": summary["total_spend_vnd"],
                "spend_usd": summary["total_spend_usd"],
                "messages": summary["total_messages"],
                "orders": summary["total_orders"],
                "active_camps": summary["active_campaigns_count"],
                "updated_at": snapshot_data["updated_at_human"]
            }
            index_file.write_text(json.dumps(index_data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[ads_snapshot] Ghi lỗi tại {d}: {e}", file=sys.stderr)

    return snapshot_data


def get_snapshot(date_str: str, brain_root: Optional[Path] = None) -> Optional[dict]:
    """Đọc snapshot của một ngày cụ thể."""
    base = Path(brain_root) if brain_root else (PROJECT_ROOT / "brains" / "Brain Default")
    file_path = base / "memory" / "ads_history" / f"{date_str}.json"
    if not file_path.is_file():
        file_path = PROJECT_ROOT / "system" / "memory" / "ads_history" / f"{date_str}.json"
    if file_path.is_file():
        try:
            return json.loads(file_path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def compare_with_yesterday(brain_root: Optional[Path] = None) -> dict:
    """So sánh số liệu hôm nay với ngày hôm qua để phát hiện xu hướng và bất thường."""
    now = datetime.now(VN_TZ)
    today_str = now.strftime("%Y-%m-%d")
    yesterday = now - timedelta(days=1)
    yesterday_str = yesterday.strftime("%Y-%m-%d")

    today_snap = get_snapshot(today_str, brain_root)
    yesterday_snap = get_snapshot(yesterday_str, brain_root)

    if not today_snap:
        today_snap = create_daily_snapshot(brain_root, date_preset="today", date_str=today_str)

    res = {
        "today_date": today_str,
        "yesterday_date": yesterday_str,
        "has_yesterday": bool(yesterday_snap),
        "today": today_snap.get("summary", {}),
        "yesterday": (yesterday_snap or {}).get("summary", {}),
        "diff": {},
        "alerts": []
    }

    if yesterday_snap:
        t_sum = today_snap.get("summary", {})
        y_sum = yesterday_snap.get("summary", {})
        diff_spend_vnd = t_sum.get("total_spend_vnd", 0) - y_sum.get("total_spend_vnd", 0)
        diff_spend_usd = t_sum.get("total_spend_usd", 0) - y_sum.get("total_spend_usd", 0)
        diff_mess = t_sum.get("total_messages", 0) - y_sum.get("total_messages", 0)

        res["diff"] = {
            "spend_vnd": diff_spend_vnd,
            "spend_usd": round(diff_spend_usd, 2),
            "messages": diff_mess
        }

    # Cảnh báo các camp tiêu nhiều mà 0 mess hôm nay
    for acc in today_snap.get("accounts", {}).values():
        for camp in acc.get("campaigns", []):
            if camp.get("messages", 0) == 0:
                spend = camp.get("spend", 0)
                curr = camp.get("currency", "")
                if (curr == "VND" and spend >= 50000) or (curr == "USD" and spend >= 3.0):
                    res["alerts"].append({
                        "account": acc.get("name"),
                        "campaign": camp.get("name"),
                        "spend": f"{spend:,.0f} đ" if curr == "VND" else f"{spend} USD",
                        "issue": "Đã chi tiêu nhưng chưa phát sinh tin nhắn mới"
                    })

    return res


if __name__ == "__main__":
    print("=== Đang chạy thử nghiệm chụp Snapshot Ads hôm nay ===")
    snap = create_daily_snapshot()
    print("Chụp thành công!")
    print(f"Ngày: {snap['date']} lúc {snap['updated_at_human']}")
    print(f"Tổng chi: {snap['summary']['total_spend_vnd']:,.0f} đ (+{snap['summary']['total_spend_usd']} USD)")
    print(f"Tổng tin nhắn: {snap['summary']['total_messages']} mess | Số Camp đang chạy: {snap['summary']['active_campaigns_count']}")
    print(f"Số nhóm dự án: {len(snap.get('projects', {}))}")
    for pkey, pinfo in snap.get("projects", {}).items():
        print(f" * {pinfo['label']}: Chi {pinfo['spend_vnd']:,.0f} đ (+{pinfo['spend_usd']} USD) | {pinfo['messages']} mess ({len(pinfo['campaigns'])} camps)")
