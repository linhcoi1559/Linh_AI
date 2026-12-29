# -*- coding: utf-8 -*-
"""
Module: google_analytics_manager.py
Quản trị Google Analytics 4 (GA4 Admin API + Data API) & Cloudflare Edge Conversion Tracker
cho Thất Trụ 7 Website của Nova theo kiến trúc 7 PROPERTIES ĐỘC LẬP (1 Website = 1 Property = 1 Mã G-XXXXXXXXXX riêng):
  1. nguyenhainam.net (Property 1: 546154632 | Mã GA4: G-YBRL7V8BTM)
  2. daotaodigitalmarketing101.com (Property 2: 562577734 | Mã GA4: G-GGWN7SM8QM)
  3. novamedia.vn (Property 3: 562571160 | Mã GA4: G-4TYVNLPRLP)
  4. novadigital.com (Property 4: 562563798 | Mã GA4: G-5LS5SXC1ZF)
  5. topcongcuai.net (Property 5: 562549440 | Mã GA4: G-Y2P3HJTCX6)
  6. thuvienprompt.net (Property 6: 562527956 | Mã GA4: G-ZS077WRRPM)
  7. thuvienads.com (Property 7: 563147423 | Mã GA4: G-48LBH11K9Y)
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
SERVER_DIR = ROOT_DIR / "server"
WEB_PROJECTS_DIR = ROOT_DIR / "web-projects"
GA4_CONFIG_PATH = WEB_PROJECTS_DIR / "ga4_config.json"

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import google_sheets_manager as gsm


def load_ga4_config() -> Dict[str, Any]:
    if GA4_CONFIG_PATH.is_file():
        return json.loads(GA4_CONFIG_PATH.read_text(encoding="utf-8"))
    return {"sites": {}}


def save_ga4_config(cfg: Dict[str, Any]) -> None:
    cfg["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    GA4_CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def check_analytics_oauth_status() -> Dict[str, Any]:
    """Kiểm tra xem OAuth Token hiện tại của nhn.novamedia2025@gmail.com đã có quyền Google Analytics API chưa."""
    token_data = gsm.load_token_data() or {}
    raw_scope = token_data.get("scope") or ""
    has_edit = "analytics.edit" in raw_scope
    has_read = "analytics.readonly" in raw_scope or has_edit
    try:
        tok = gsm.get_valid_access_token()
        req = urllib.request.Request(
            "https://analyticsadmin.googleapis.com/v1beta/accountSummaries",
            headers={"Authorization": f"Bearer {tok}"},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "authorized": True,
                "has_edit_scope": has_edit,
                "has_read_scope": has_read,
                "account_summaries": data.get("accountSummaries", []),
                "auth_url": gsm.get_auth_url(),
            }
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="ignore")
        return {
            "authorized": False,
            "http_code": e.code,
            "reason": "ACCESS_TOKEN_SCOPE_INSUFFICIENT" if "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in err_txt else err_txt[:300],
            "current_scopes": raw_scope.split(),
            "missing_scopes": [
                "https://www.googleapis.com/auth/analytics.edit",
                "https://www.googleapis.com/auth/analytics.readonly",
            ],
            "auth_url": gsm.get_auth_url(),
        }
    except Exception as e:
        return {
            "authorized": False,
            "reason": str(e),
            "auth_url": gsm.get_auth_url(),
        }


def _enable_enhanced_measurement(property_res_name: str, stream_id: str, headers: Dict[str, str]) -> None:
    """Bật đầy đủ 7 hạng mục Enhanced Measurement (streamEnabled=True) cho Web Data Stream qua v1alpha API."""
    if not property_res_name or not stream_id:
        return
    try:
        em_body = {
            "streamEnabled": True,
            "scrollsEnabled": True,
            "outboundClicksEnabled": True,
            "siteSearchEnabled": True,
            "videoEngagementEnabled": True,
            "fileDownloadsEnabled": True,
            "pageChangesEnabled": True,
            "formInteractionsEnabled": True,
            "searchQueryParameter": "q,s,search,query,keyword",
        }
        mask = "streamEnabled,scrollsEnabled,outboundClicksEnabled,siteSearchEnabled,videoEngagementEnabled,fileDownloadsEnabled,pageChangesEnabled,formInteractionsEnabled,searchQueryParameter"
        req_em = urllib.request.Request(
            f"https://analyticsadmin.googleapis.com/v1alpha/{property_res_name}/dataStreams/{stream_id}/enhancedMeasurementSettings?updateMask={mask}",
            data=json.dumps(em_body).encode("utf-8"),
            headers=headers,
            method="PATCH",
        )
        urllib.request.urlopen(req_em, timeout=15).read()
    except Exception:
        pass


def _ensure_web_stream_for_property(property_res_name: str, domain: str, role: str, headers: Dict[str, str], tok: str) -> Dict[str, str]:
    """Đảm bảo Property có Web Data Stream cho tên miền `domain`, bật Enhanced Measurement và trả về measurement_id + stream_id."""
    req_s = urllib.request.Request(
        f"https://analyticsadmin.googleapis.com/v1beta/{property_res_name}/dataStreams",
        headers={"Authorization": f"Bearer {tok}"},
    )
    with urllib.request.urlopen(req_s, timeout=15) as r_s:
        streams = json.loads(r_s.read().decode("utf-8")).get("dataStreams", [])

    for st in streams:
        wdata = st.get("webStreamData") or {}
        mid = wdata.get("measurementId", "")
        if mid:
            sid = (st.get("name") or "").split("/")[-1]
            _enable_enhanced_measurement(property_res_name, sid, headers)
            return {
                "measurement_id": mid,
                "stream_id": sid,
            }

    s_body = {
        "type": "WEB_DATA_STREAM",
        "displayName": f"{domain} ({role})",
        "webStreamData": {"defaultUri": f"https://{domain}"},
    }
    req_cs = urllib.request.Request(
        f"https://analyticsadmin.googleapis.com/v1beta/{property_res_name}/dataStreams",
        data=json.dumps(s_body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req_cs, timeout=20) as r_cs:
        created_st = json.loads(r_cs.read().decode("utf-8"))
        sid = (created_st.get("name") or "").split("/")[-1]
        _enable_enhanced_measurement(property_res_name, sid, headers)
        return {
            "measurement_id": (created_st.get("webStreamData") or {}).get("measurementId", ""),
            "stream_id": sid,
        }


def provision_4_separate_ga4_properties_via_api() -> Dict[str, Any]:
    """
    Khi OAuth Token đã có scope `analytics.edit`, tự động thiết lập 4 GA4 Properties ĐỘC LẬP
    (1 Property riêng cho mỗi website trong cột `Properties & Apps` của Account `nova media` `401588781`):
      1. nguyenhainam.net (sử dụng/đổi tên Property 546154632 -> nguyenhainam.net, mã G-YBRL7V8BTM)
      2. daotaodigitalmarketing101.com (tạo Property riêng + mã G-XXXXXXXXXX riêng)
      3. novamedia.vn (tạo Property riêng + mã G-XXXXXXXXXX riêng)
      4. novadigital.com (tạo Property riêng + mã G-XXXXXXXXXX riêng)
    """
    status = check_analytics_oauth_status()
    if not status.get("authorized"):
        return status

    tok = gsm.get_valid_access_token()
    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=utf-8"}
    summaries = status.get("account_summaries", [])
    target_summary = None
    for s in summaries:
        if "401588781" in (s.get("account") or ""):
            target_summary = s
            break
    if not target_summary and summaries:
        target_summary = summaries[0]

    if not target_summary:
        return {
            "authorized": True,
            "provisioned": False,
            "reason": "Không tìm thấy Google Analytics Account `nova media` (401588781).",
        }

    account_res_name = target_summary.get("account", "accounts/401588781")
    prop_summaries = target_summary.get("propertySummaries", [])
    existing_props_by_name = {}
    existing_props_by_id = {}
    for ps in prop_summaries:
        p_res = ps.get("property", "")
        p_id = p_res.split("/")[-1] if p_res else ""
        p_disp = (ps.get("displayName") or "").strip().lower()
        if p_id:
            existing_props_by_id[p_id] = p_res
        if p_disp:
            existing_props_by_name[p_disp] = p_res

    cfg = load_ga4_config()
    cfg["oauth_scope_status"] = "authorized_7_separate_properties"
    provisioned_sites = {}

    for domain, s_info in cfg.get("sites", {}).items():
        role = s_info.get("role", "Nova")
        prop_res_name = ""

        # Website 1 (nguyenhainam.net) ưu tiên giữ Property 546154632 (prova-pick) và đổi tên thành nguyenhainam.net
        if domain == "nguyenhainam.net" and "546154632" in existing_props_by_id:
            prop_res_name = existing_props_by_id["546154632"]
            try:
                patch_body = {
                    "displayName": "nguyenhainam.net",
                    "timeZone": "Asia/Ho_Chi_Minh",
                    "currencyCode": "VND",
                }
                req_patch = urllib.request.Request(
                    f"https://analyticsadmin.googleapis.com/v1beta/{prop_res_name}?updateMask=displayName,timeZone,currencyCode",
                    data=json.dumps(patch_body).encode("utf-8"),
                    headers=headers,
                    method="PATCH",
                )
                urllib.request.urlopen(req_patch, timeout=15).read()
            except Exception:
                pass
        elif domain.lower() in existing_props_by_name:
            prop_res_name = existing_props_by_name[domain.lower()]
        else:
            # Tạo mới GA4 Property riêng biệt cho tên miền này trong Account `nova media` (401588781)
            body = {
                "parent": account_res_name,
                "displayName": domain,
                "timeZone": "Asia/Ho_Chi_Minh",
                "currencyCode": "VND",
            }
            req_p = urllib.request.Request(
                "https://analyticsadmin.googleapis.com/v1beta/properties",
                data=json.dumps(body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req_p, timeout=20) as r_p:
                prop_data = json.loads(r_p.read().decode("utf-8"))
                prop_res_name = prop_data.get("name", "")

        prop_id = prop_res_name.split("/")[-1] if prop_res_name else ""
        st_info = _ensure_web_stream_for_property(prop_res_name, domain, role, headers, tok)
        mid = st_info.get("measurement_id", "")
        sid = st_info.get("stream_id", "")

        s_info["property_id"] = prop_id
        s_info["property_name"] = domain
        s_info["measurement_id"] = mid
        s_info["stream_id"] = sid
        s_info["status"] = "LIVE_DEDICATED_PROPERTY"
        provisioned_sites[domain] = {
            "property_id": prop_id,
            "property_name": domain,
            "measurement_id": mid,
            "stream_id": sid,
        }

    save_ga4_config(cfg)
    injector = WEB_PROJECTS_DIR / "inject_ga4_and_edge_analytics.py"
    if injector.is_file():
        subprocess.run([sys.executable, str(injector)], check=False)

    return {"authorized": True, "provisioned": True, "sites": provisioned_sites}


def fetch_ga4_4_properties_live_report(days: int = 7) -> Dict[str, Any]:
    """
    Truy vấn trực tiếp Google Analytics Data API (v1beta runRealtimeReport + runReport)
    cho cả 4 GA4 Properties độc lập của 4 website, phục vụ tối ưu hóa Traffic, Tỷ lệ tương tác (Engagement Rate),
    Chuyển đổi (CR1) và Thứ hạng từ khóa hàng ngày.
    """
    cfg = load_ga4_config()
    try:
        tok = gsm.get_valid_access_token()
    except Exception as e:
        return {"ok": False, "error": f"OAuth token error: {e}"}

    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=utf-8"}
    report_by_site: Dict[str, Any] = {}

    for domain, s_info in cfg.get("sites", {}).items():
        pid = s_info.get("property_id", "")
        mid = s_info.get("measurement_id", "")
        sid = s_info.get("stream_id", "")
        site_rep: Dict[str, Any] = {
            "property_id": pid,
            "measurement_id": mid,
            "stream_id": sid,
            "realtime_active_users": 0,
            "realtime_page_views": 0,
            "realtime_events": 0,
            "period_active_users": 0,
            "period_sessions": 0,
            "period_page_views": 0,
            "period_events": 0,
            "engagement_rate_pct": 0.0,
            "top_pages": [],
            "optimization_actions": [],
        }
        if not pid:
            report_by_site[domain] = site_rep
            continue

        # 1. Realtime Report (30 phút gần nhất)
        try:
            rt_body = {
                "metrics": [
                    {"name": "activeUsers"},
                    {"name": "screenPageViews"},
                    {"name": "eventCount"},
                ]
            }
            req_rt = urllib.request.Request(
                f"https://analyticsdata.googleapis.com/v1beta/properties/{pid}:runRealtimeReport",
                data=json.dumps(rt_body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req_rt, timeout=12) as r_rt:
                rt_data = json.loads(r_rt.read().decode("utf-8"))
                rows = rt_data.get("rows", [])
                if rows:
                    mvals = rows[0].get("metricValues", [])
                    site_rep["realtime_active_users"] = int(mvals[0].get("value", 0)) if len(mvals) > 0 else 0
                    site_rep["realtime_page_views"] = int(mvals[1].get("value", 0)) if len(mvals) > 1 else 0
                    site_rep["realtime_events"] = int(mvals[2].get("value", 0)) if len(mvals) > 2 else 0
        except Exception as e_rt:
            site_rep["realtime_error"] = str(e_rt)

        # 2. Historical Report (N ngày gần nhất theo trang đích)
        try:
            hist_body = {
                "dateRanges": [{"startDate": f"{days}daysAgo", "endDate": "today"}],
                "dimensions": [{"name": "pagePath"}],
                "metrics": [
                    {"name": "activeUsers"},
                    {"name": "sessions"},
                    {"name": "screenPageViews"},
                    {"name": "eventCount"},
                    {"name": "engagementRate"},
                ],
                "limit": 10,
            }
            req_h = urllib.request.Request(
                f"https://analyticsdata.googleapis.com/v1beta/properties/{pid}:runReport",
                data=json.dumps(hist_body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req_h, timeout=12) as r_h:
                h_data = json.loads(r_h.read().decode("utf-8"))
                rows = h_data.get("rows", [])
                tot_users = 0
                tot_sess = 0
                tot_pvs = 0
                tot_evts = 0
                eng_rates = []
                top_pages = []
                for r in rows:
                    dvals = r.get("dimensionValues", [])
                    mvals = r.get("metricValues", [])
                    ppath = dvals[0].get("value", "/") if dvals else "/"
                    u = int(mvals[0].get("value", 0)) if len(mvals) > 0 else 0
                    s = int(mvals[1].get("value", 0)) if len(mvals) > 1 else 0
                    pv = int(mvals[2].get("value", 0)) if len(mvals) > 2 else 0
                    ev = int(mvals[3].get("value", 0)) if len(mvals) > 3 else 0
                    er = float(mvals[4].get("value", 0.0)) * 100.0 if len(mvals) > 4 else 0.0
                    tot_users += u
                    tot_sess += s
                    tot_pvs += pv
                    tot_evts += ev
                    if s > 0:
                        eng_rates.append(er)
                    top_pages.append(
                        {
                            "path": ppath,
                            "users": u,
                            "sessions": s,
                            "page_views": pv,
                            "events": ev,
                            "engagement_rate_pct": round(er, 1),
                        }
                    )
                site_rep["period_active_users"] = tot_users
                site_rep["period_sessions"] = tot_sess
                site_rep["period_page_views"] = tot_pvs
                site_rep["period_events"] = tot_evts
                site_rep["engagement_rate_pct"] = round(sum(eng_rates) / len(eng_rates), 1) if eng_rates else 0.0
                site_rep["top_pages"] = top_pages
        except Exception as e_h:
            site_rep["report_error"] = str(e_h)

        # 3. Đề xuất tối ưu hóa tự động dựa trên dữ liệu đo lường
        actions = []
        if site_rep["period_page_views"] == 0 and site_rep["realtime_page_views"] > 0:
            actions.append("Dữ liệu Realtime đang hoạt động tốt; GA4 Standard Report đang tổng hợp chu kỳ 24h đầu tiên.")
        if site_rep["engagement_rate_pct"] > 0 and site_rep["engagement_rate_pct"] < 55.0:
            actions.append("Tối ưu hộp TL;DR 40-60 từ đầu bài và bổ sung bảng so sánh/Infographic để giữ chân người đọc (>55% Engagement).")
        else:
            actions.append("Duy trì bơm bài viết Topic Cluster chuẩn 7 khối Answer-First + Ping IndexNow & kéo Social Referral hàng ngày.")
        site_rep["optimization_actions"] = actions
        report_by_site[domain] = site_rep

    return {"ok": True, "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "sites": report_by_site}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", action="store_true", help="Kiểm tra trạng thái quyền OAuth Google Analytics")
    parser.add_argument("--provision", action="store_true", help="Tự động tạo 4 GA4 Properties riêng biệt cho 4 website qua API")
    parser.add_argument("--report", action="store_true", help="Lấy báo cáo chỉ số trực tiếp từ 4 GA4 Properties qua Data API")
    parser.add_argument("--exchange", type=str, help="Đổi mã callback URL/code OAuth sang Refresh Token có quyền GA4")
    parser.add_argument("--listen", type=int, default=0, help="Mở cổng 8766 chờ nhận OAuth callback và tự động tạo 4 GA4 Properties")
    args = parser.parse_args()

    if args.exchange:
        td = gsm.exchange_code(args.exchange)
        print("Đã cập nhật OAuth Token:", td.get("user_email"), "| Scopes:", td.get("scope"))
        res = provision_4_separate_ga4_properties_via_api()
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.listen > 0:
        cb = gsm.serve_oauth_callback(timeout_sec=args.listen)
        if cb.get("ok"):
            res = provision_4_separate_ga4_properties_via_api()
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(cb, ensure_ascii=False, indent=2))
    elif args.provision:
        res = provision_4_separate_ga4_properties_via_api()
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.report:
        res = fetch_ga4_4_properties_live_report()
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        res = check_analytics_oauth_status()
        print(json.dumps(res, ensure_ascii=False, indent=2))
