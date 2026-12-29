"""
Module Đo Lường & Báo Cáo Chỉ Số Tăng Trưởng Tự Nhiên Đa Kênh YouTube (Shorts 9:16 & Video Dài 5 Phút 16:9)
Theo dõi sát sao 3 kênh YouTube chủ lực của Nova qua YouTube Data API v3:
1. Nova (@novadigital - UCkQM02lgNwzoXvnxUabbyrw)
2. NOVA TV - Tin Tức Việt Kiều (@novatv03 - UCR8imyrMPVR2f1535yS5XXA)
3. NOVA TV - Công Nghệ & Kinh Doanh (@novatv01 - UCHkY7rJDGiUPvZrvbsS4WHQ)

Đo lường:
- Biến động Subscribers, Tổng lượt xem toàn kênh (Total Views + tăng trưởng 24h), Tổng video đã xuất bản.
- Phân tách hiệu suất tự nhiên giữa YouTube Shorts (<= 90s) và Bản tin Dài 5 Phút (>= 180s).
- Kiểm tra tiến độ hoàn thành Timeline hàng ngày:
  + YouTube Shorts (9:16): 3 video/kênh/ngày (12:00, 17:00, 21:00)
  + Video Dài 5 Phút (16:9): 1 bản tin tổng hợp/kênh/ngày (19:30)
- Xếp hạng Top Video tăng trưởng tự nhiên tốt nhất trên từng kênh kèm tỷ lệ tương tác (Engagement Rate).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
SCRIPTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "Javis" / "scripts"

for _p in (str(SERVER_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import youtube_publisher as yp
import youtube_shorts_sync as yss

HISTORY_FILE = DATA_DIR / "youtube_organic_growth_history.json"
LONGFORM_STATE_FILE = DATA_DIR / "youtube_longform_state.json"

TRACKED_CHANNELS: List[Dict[str, Any]] = [
    {
        "brand_key": "nova",
        "display_name": "Nova",
        "handle": "@novadigital",
        "channel_id": "UCkQM02lgNwzoXvnxUabbyrw",
        "daily_shorts_target": 3,
        "daily_longform_target": 1,
    },
    {
        "brand_key": "novatv02",
        "display_name": "NOVA TV - Tin Tức Việt Kiều",
        "handle": "@novatv03",
        "channel_id": "UCR8imyrMPVR2f1535yS5XXA",
        "daily_shorts_target": 3,
        "daily_longform_target": 1,
    },
    {
        "brand_key": "novatv01",
        "display_name": "NOVA TV - Công Nghệ & Kinh Doanh",
        "handle": "@novatv01",
        "channel_id": "UCHkY7rJDGiUPvZrvbsS4WHQ",
        "daily_shorts_target": 3,
        "daily_longform_target": 1,
    },
]


def _parse_iso8601_duration_sec(dur_str: str) -> int:
    """Chuyển đổi chuỗi thời lượng ISO 8601 của YouTube (vd: PT4M58S, PT42S) sang tổng số giây."""
    if not dur_str:
        return 0
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", dur_str.strip())
    if not m:
        return 0
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def _format_duration_mmss(sec: int) -> str:
    if sec <= 0:
        return "00:00"
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _yt_get_json(url: str, access_token: str) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_channel_live_metrics(channel_cfg: Dict[str, Any], max_videos: int = 30) -> Dict[str, Any]:
    """Lấy toàn bộ chỉ số kênh và danh sách video gần nhất trực tiếp từ YouTube Data API v3."""
    cid = channel_cfg["channel_id"]
    brand_key = channel_cfg["brand_key"]
    try:
        access_token = yp.get_valid_access_token(cid)
    except Exception as e:
        return {
            "ok": False,
            "brand_key": brand_key,
            "channel_id": cid,
            "error": f"OAuth token error: {e}",
        }

    try:
        ch_url = (
            "https://www.googleapis.com/youtube/v3/channels"
            f"?part=snippet,statistics,contentDetails&id={urllib.parse.quote(cid)}"
        )
        ch_data = _yt_get_json(ch_url, access_token)
        items = ch_data.get("items") or []
        if not items:
            return {"ok": False, "brand_key": brand_key, "channel_id": cid, "error": "Channel not found"}

        ch_item = items[0]
        snippet = ch_item.get("snippet") or {}
        stats = ch_item.get("statistics") or {}
        content_details = ch_item.get("contentDetails") or {}
        uploads_playlist = ((content_details.get("relatedPlaylists") or {}).get("uploads")) or ""

        subscriber_count = int(stats.get("subscriberCount") or 0)
        total_view_count = int(stats.get("viewCount") or 0)
        total_video_count = int(stats.get("videoCount") or 0)

        video_ids: List[str] = []
        if uploads_playlist:
            pl_url = (
                "https://www.googleapis.com/youtube/v3/playlistItems"
                f"?part=contentDetails,snippet&playlistId={urllib.parse.quote(uploads_playlist)}"
                f"&maxResults={min(50, max(5, max_videos))}"
            )
            pl_data = _yt_get_json(pl_url, access_token)
            for it in pl_data.get("items") or []:
                vid = ((it.get("contentDetails") or {}).get("videoId")) or ""
                if vid and vid not in video_ids:
                    video_ids.append(vid)

        videos_detail: List[Dict[str, Any]] = []
        if video_ids:
            ids_str = ",".join(video_ids[:50])
            v_url = (
                "https://www.googleapis.com/youtube/v3/videos"
                f"?part=snippet,contentDetails,statistics,status&id={urllib.parse.quote(ids_str)}"
            )
            v_data = _yt_get_json(v_url, access_token)
            for vit in v_data.get("items") or []:
                vid = vit.get("id") or ""
                vsnip = vit.get("snippet") or {}
                vstat = vit.get("statistics") or {}
                vcd = vit.get("contentDetails") or {}
                vst = vit.get("status") or {}
                if vst.get("privacyStatus") not in ("public", "unlisted"):
                    continue
                dur_sec = _parse_iso8601_duration_sec(vcd.get("duration") or "")
                vtitle = vsnip.get("title") or ""
                is_longform = (dur_sec >= 210) and ("#shorts" not in vtitle.lower())
                views = int(vstat.get("viewCount") or 0)
                likes = int(vstat.get("likeCount") or 0)
                comments = int(vstat.get("commentCount") or 0)
                pub_at = vsnip.get("publishedAt") or ""
                # Chuyển sang giờ VN (UTC+7) để đối chiếu ngày đăng
                pub_vn_date = ""
                pub_vn_str = pub_at
                try:
                    dt_utc = datetime.fromisoformat(pub_at.replace("Z", "+00:00"))
                    dt_vn = dt_utc.astimezone(timezone(timedelta(hours=7)))
                    pub_vn_date = dt_vn.strftime("%Y-%m-%d")
                    pub_vn_str = dt_vn.strftime("%Y-%m-%d %H:%M")
                except Exception:
                    pub_vn_date = pub_at[:10]

                eng_rate = round(((likes + comments) / views * 100.0), 2) if views > 0 else 0.0
                videos_detail.append(
                    {
                        "video_id": vid,
                        "title": vsnip.get("title") or "",
                        "published_at_vn": pub_vn_str,
                        "published_date_vn": pub_vn_date,
                        "duration_sec": dur_sec,
                        "duration_mmss": _format_duration_mmss(dur_sec),
                        "format": "longform_16x9" if is_longform else "shorts_9x16",
                        "url": (
                            f"https://www.youtube.com/watch?v={vid}"
                            if is_longform
                            else f"https://www.youtube.com/shorts/{vid}"
                        ),
                        "views": views,
                        "likes": likes,
                        "comments": comments,
                        "engagement_rate_pct": eng_rate,
                    }
                )

        now_vn = datetime.now(timezone(timedelta(hours=7)))
        today_vn = now_vn.strftime("%Y-%m-%d")

        shorts_list = [v for v in videos_detail if v["format"] == "shorts_9x16"]
        longform_list = [v for v in videos_detail if v["format"] == "longform_16x9"]

        shorts_today = [v for v in shorts_list if v["published_date_vn"] == today_vn]
        longform_today = [v for v in longform_list if v["published_date_vn"] == today_vn]

        shorts_views = sum(v["views"] for v in shorts_list)
        shorts_likes = sum(v["likes"] for v in shorts_list)
        shorts_comments = sum(v["comments"] for v in shorts_list)

        longform_views = sum(v["views"] for v in longform_list)
        longform_likes = sum(v["likes"] for v in longform_list)
        longform_comments = sum(v["comments"] for v in longform_list)

        top_short = max(shorts_list, key=lambda x: (x["views"], x["likes"], x["comments"])) if shorts_list else None
        top_longform = max(longform_list, key=lambda x: (x["views"], x["likes"], x["comments"])) if longform_list else None

        return {
            "ok": True,
            "brand_key": brand_key,
            "display_name": channel_cfg["display_name"],
            "handle": channel_cfg["handle"],
            "channel_id": cid,
            "channel_title_live": snippet.get("title") or channel_cfg["display_name"],
            "custom_url": snippet.get("customUrl") or channel_cfg["handle"],
            "subscriber_count": subscriber_count,
            "total_view_count": total_view_count,
            "total_video_count": total_video_count,
            "today_vn": today_vn,
            "shorts_summary": {
                "total_count_sampled": len(shorts_list),
                "published_today_count": len(shorts_today),
                "daily_target": channel_cfg["daily_shorts_target"],
                "total_views": shorts_views,
                "total_likes": shorts_likes,
                "total_comments": shorts_comments,
                "avg_views": round(shorts_views / len(shorts_list), 1) if shorts_list else 0.0,
                "top_video": top_short,
            },
            "longform_summary": {
                "total_count_sampled": len(longform_list),
                "published_today_count": len(longform_today),
                "daily_target": channel_cfg["daily_longform_target"],
                "total_views": longform_views,
                "total_likes": longform_likes,
                "total_comments": longform_comments,
                "avg_views": round(longform_views / len(longform_list), 1) if longform_list else 0.0,
                "top_video": longform_list[0] if longform_list else top_longform,
            },
            "videos": videos_detail,
        }
    except Exception as e:
        return {
            "ok": False,
            "brand_key": brand_key,
            "channel_id": cid,
            "error": str(e),
        }


def load_growth_history() -> Dict[str, Any]:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"snapshots": [], "latest_by_brand": {}}


def save_growth_history(data: Dict[str, Any]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def collect_and_save_snapshot() -> Dict[str, Any]:
    """Thu thập chỉ số trực tiếp của cả 3 kênh YouTube, tính toán chênh lệch (Delta) so với mốc đầu ngày/hôm qua và lưu lịch sử."""
    hist = load_growth_history()
    now_vn = datetime.now(timezone(timedelta(hours=7)))
    now_iso = now_vn.isoformat()
    today_str = now_vn.strftime("%Y-%m-%d")

    # Tìm snapshot cơ sở (baseline đầu ngày hoặc 24h trước) để tính tốc độ tăng trưởng
    snapshots: List[Dict[str, Any]] = hist.get("snapshots") or []
    baseline_by_brand: Dict[str, Dict[str, Any]] = {}
    for snap in snapshots:
        snap_date = str(snap.get("timestamp_vn") or "")[:10]
        for bkey, bdata in (snap.get("channels") or {}).items():
            if bkey not in baseline_by_brand and bdata.get("ok"):
                baseline_by_brand[bkey] = bdata
            elif snap_date < today_str and bdata.get("ok"):
                baseline_by_brand[bkey] = bdata

    current_channels: Dict[str, Any] = {}
    for cfg in TRACKED_CHANNELS:
        bkey = cfg["brand_key"]
        live = fetch_channel_live_metrics(cfg, max_videos=35)
        if live.get("ok"):
            base = baseline_by_brand.get(bkey) or {}
            base_subs = int(base.get("subscriber_count") or live["subscriber_count"])
            base_views = int(base.get("total_view_count") or live["total_view_count"])
            base_videos = int(base.get("total_video_count") or live["total_video_count"])
            live["delta"] = {
                "subscribers": live["subscriber_count"] - base_subs,
                "views": live["total_view_count"] - base_views,
                "videos": live["total_video_count"] - base_videos,
            }
        current_channels[bkey] = live

    snapshot_entry = {
        "timestamp_vn": now_iso,
        "date_vn": today_str,
        "channels": {
            k: {
                "ok": v.get("ok"),
                "subscriber_count": v.get("subscriber_count", 0),
                "total_view_count": v.get("total_view_count", 0),
                "total_video_count": v.get("total_video_count", 0),
                "shorts_views": (v.get("shorts_summary") or {}).get("total_views", 0),
                "longform_views": (v.get("longform_summary") or {}).get("total_views", 0),
                "shorts_today": (v.get("shorts_summary") or {}).get("published_today_count", 0),
                "longform_today": (v.get("longform_summary") or {}).get("published_today_count", 0),
            }
            for k, v in current_channels.items()
        },
    }
    snapshots.append(snapshot_entry)
    # Giữ tối đa 180 snapshots gần nhất
    hist["snapshots"] = snapshots[-180:]
    hist["latest_by_brand"] = current_channels
    hist["updated_at_vn"] = now_iso
    save_growth_history(hist)
    return {
        "ok": True,
        "timestamp_vn": now_iso,
        "date_vn": today_str,
        "channels": current_channels,
    }


def format_telegram_growth_report(snapshot_res: Dict[str, Any]) -> str:
    """Định dạng Báo cáo Tăng trưởng Tự nhiên 3 Kênh YouTube (không dùng bảng Markdown, không dùng em-dash)."""
    now_vn = datetime.now(timezone(timedelta(hours=7)))
    channels = snapshot_res.get("channels") or {}

    total_subs_all = sum(int(c.get("subscriber_count") or 0) for c in channels.values() if c.get("ok"))
    total_views_all = sum(int(c.get("total_view_count") or 0) for c in channels.values() if c.get("ok"))
    total_videos_all = sum(int(c.get("total_video_count") or 0) for c in channels.values() if c.get("ok"))

    lines: List[str] = [
        f"📊 BÁO CÁO ĐO LƯỜNG TĂNG TRƯỞNG TỰ NHIÊN HỆ THỐNG 3 KÊNH YOUTUBE ({now_vn.strftime('%H:%M %d/%m/%Y')})",
        f"• Tổng quy mô 3 kênh: {total_subs_all:,} Subscribers | {total_views_all:,} Lượt xem tích lũy | {total_videos_all} Video công khai",
        "• Timeline chuẩn hàng ngày: Shorts 9:16 (12:00, 17:00, 21:00) | Bản tin dài 5 phút 16:9 (19:30)",
        "",
    ]

    for idx, cfg in enumerate(TRACKED_CHANNELS, 1):
        bkey = cfg["brand_key"]
        ch = channels.get(bkey) or {}
        if not ch.get("ok"):
            lines.append(f"{idx}. {cfg['display_name']} ({cfg['handle']}): Lỗi kết nối ({ch.get('error')})")
            lines.append("")
            continue

        delta = ch.get("delta") or {}
        d_subs = int(delta.get("subscribers") or 0)
        d_views = int(delta.get("views") or 0)
        sub_sign = f"+{d_subs}" if d_subs >= 0 else str(d_subs)
        view_sign = f"+{d_views:,}" if d_views >= 0 else f"{d_views:,}"

        ss = ch.get("shorts_summary") or {}
        lf = ch.get("longform_summary") or {}

        lines.append(f"📺 {idx}. KÊNH {ch['display_name'].upper()} ({ch['handle']})")
        lines.append(
            f"• Chỉ số tổng kênh: {ch['subscriber_count']:,} Sub ({sub_sign}) | "
            f"{ch['total_view_count']:,} Views ({view_sign}) | {ch['total_video_count']} Video"
        )
        lines.append(
            f"• Tiến độ hôm nay ({ch['today_vn']}): "
            f"Shorts 9:16 đạt {ss.get('published_today_count', 0)}/{ss.get('daily_target', 3)} video | "
            f"Bản tin 5 Phút 16:9 đạt {lf.get('published_today_count', 0)}/{lf.get('daily_target', 1)} video"
        )
        lines.append(
            f"• Hiệu suất Shorts (9:16): {ss.get('total_count_sampled', 0)} video | "
            f"Tổng {ss.get('total_views', 0):,} views (TB {ss.get('avg_views', 0):,} views/video) | "
            f"{ss.get('total_likes', 0)} likes | {ss.get('total_comments', 0)} bình luận"
        )
        lines.append(
            f"• Hiệu suất Bản tin 5 Phút (16:9): {lf.get('total_count_sampled', 0)} bản tin | "
            f"Tổng {lf.get('total_views', 0):,} views (TB {lf.get('avg_views', 0):,} views/bản tin) | "
            f"{lf.get('total_likes', 0)} likes | {lf.get('total_comments', 0)} bình luận"
        )

        top_s = ss.get("top_video")
        if top_s:
            lines.append(
                f"• Top Shorts dẫn đầu: \"{top_s['title']}\" ({top_s['views']:,} views, "
                f"{top_s['likes']} likes, {top_s['comments']} cmt) -> {top_s['url']}"
            )
        top_l = lf.get("top_video")
        if top_l:
            lines.append(
                f"• Bản tin 5 Phút mới nhất: \"{top_l['title']}\" ({top_l['duration_mmss']}, "
                f"{top_l['views']:,} views, {top_l['likes']} likes, {top_l['comments']} cmt) -> {top_l['url']}"
            )
        lines.append("")

    return "\n".join(lines).strip()


def run_daily_longform_schedule_if_due(force: bool = False, target_hour: int = 19) -> Dict[str, Any]:
    """Kiểm tra khung giờ vàng (mặc định 19h tối) và tự động sản xuất + xuất bản 1 Bản tin dài 5 phút (16:9)
    cho mỗi kênh trong 3 kênh nếu hôm nay kênh đó chưa xuất bản bản tin khung giờ tối."""
    now_vn = datetime.now(timezone(timedelta(hours=7)))
    today_str = now_vn.strftime("%Y-%m-%d")

    state: Dict[str, Any] = {}
    if LONGFORM_STATE_FILE.exists():
        try:
            state = json.loads(LONGFORM_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = {}

    daily_log = state.setdefault("daily_longform_log", {})
    today_done: List[str] = daily_log.setdefault(today_str, [])

    if not force and now_vn.hour != target_hour:
        return {"ok": False, "reason": f"not_in_target_hour_{now_vn.hour}_expected_{target_hour}"}

    import youtube_longform_news_producer as ylp

    results: Dict[str, Any] = {}
    any_published = False
    for cfg in TRACKED_CHANNELS:
        bkey = cfg["brand_key"]
        # Kiểm tra xem hôm nay kênh này đã có bản tin dài 5 phút trên YouTube chưa
        live = fetch_channel_live_metrics(cfg, max_videos=15)
        already_today_on_yt = False
        if live.get("ok"):
            lf_today = (live.get("longform_summary") or {}).get("published_today_count", 0)
            if lf_today >= cfg["daily_longform_target"] and not force:
                already_today_on_yt = True

        if (bkey in today_done or already_today_on_yt) and not force:
            results[bkey] = {"ok": False, "reason": "already_published_longform_today"}
            continue

        res = asyncio.run(ylp.produce_and_publish_longform_for_brand(bkey, upload=True))
        results[bkey] = res
        if res.get("ok"):
            any_published = True
            if bkey not in today_done:
                today_done.append(bkey)
            LONGFORM_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            LONGFORM_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    return {"ok": any_published, "date_vn": today_str, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Đo lường tăng trưởng tự nhiên và điều phối lịch YouTube Shorts + Long-form")
    parser.add_argument("--report", action="store_true", help="In báo cáo tổng hợp tăng trưởng tự nhiên định dạng Telegram")
    parser.add_argument("--json", action="store_true", help="In dữ liệu JSON chi tiết")
    parser.add_argument("--run-longform-due", action="store_true", help="Kiểm tra và chạy lịch Bản tin dài 5 phút nếu tới khung giờ")
    parser.add_argument("--force-longform", action="store_true", help="Ép sản xuất Bản tin dài 5 phút ngay lập tức")
    args = parser.parse_args()

    if args.run_longform_due or args.force_longform:
        res = run_daily_longform_schedule_if_due(force=args.force_longform)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    snap = collect_and_save_snapshot()
    if args.json:
        print(json.dumps(snap, ensure_ascii=False, indent=2))
    else:
        print(format_telegram_growth_report(snap))


if __name__ == "__main__":
    main()
