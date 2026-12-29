# -*- coding: utf-8 -*-
"""
Script thực thi đồng bộ 4 kênh thực tế (Website, Fanpage Reels, YouTube Shorts, Threads)
cho hệ thống Đạo diễn Video AI OpenMontage + Giọng đọc Vbee 48kHz.
"""
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(r"C:/Users/Admin/Desktop/Nova\.env", override=True)
sys.stdout.reconfigure(encoding="utf-8")

WEB_DIR = Path(r"C:/Users/Admin/Desktop/Nova\web-projects")
SERVER_DIR = Path(r"C:/Users/Admin/Desktop/Nova\server")
SCRIPTS_DIR = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\Javis\scripts")
for _p in (str(SERVER_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def step1_inject_and_deploy_4_websites() -> dict:
    # 1. nguyenhainam.net
    p1 = WEB_DIR / "build_90day_nguyenhainam.py"
    t1 = p1.read_text(encoding="utf-8")
    v1 = (
        "<div style='margin:18px 0;padding:18px;border:1px solid #cbd5e1;border-radius:14px;background:#f8fafc;'>"
        "<p style='margin:0 0 10px;font-weight:700;color:#0f172a;'>Video Thực Chiến (OpenMontage AI Director · Vbee 48kHz): "
        "Tại sao 1 nhân sự biết điều phối AI Agent lại bằng cả ekip 8 người dựng video và chạy Ads?</p>"
        "<video controls preload='metadata' style='width:100%;max-width:420px;border-radius:12px;display:block;margin:0 auto;' "
        "src='http://127.0.0.1:7788'></video></div>"
    )
    if "openmontage_nguyenhainam_net.mp4" not in t1:
        t1 = t1.replace(
            '"deep_html": "<p>Trước khi rót thêm tiền',
            '"deep_html": "' + v1 + "<p>Trước khi rót thêm tiền",
        )
        p1.write_text(t1, encoding="utf-8")

    # 2. daotaodigitalmarketing101.com
    p2 = WEB_DIR / "daotao101_pages_data.py"
    t2 = p2.read_text(encoding="utf-8")
    v2 = (
        "<div style='margin:16px 0;padding:16px;border:1px solid #cbd5e1;border-radius:14px;background:#f8fafc;'>"
        "<p style='margin:0 0 10px;font-weight:700;color:#0f172a;'>Video Thực Hành (OpenMontage AI Director · Vbee 48kHz): "
        "Công thức làm 20 video test Meta Andromeda trong 1 buổi</p>"
        "<video controls preload='metadata' style='width:100%;max-width:420px;border-radius:12px;display:block;margin:0 auto;' "
        "src='http://127.0.0.1:7788'></video></div>"
    )
    if "openmontage_daotao101_com.mp4" not in t2:
        t2 = t2.replace(
            "để hạ 42% giá Mess và đạt ROAS 1:11 - 1:28.</p>",
            "để hạ 42% giá Mess và đạt ROAS 1:11 - 1:28.</p>" + v2,
        )
        p2.write_text(t2, encoding="utf-8")

    # 3. novamedia.vn
    p3 = WEB_DIR / "build_90day_nova.py"
    t3 = p3.read_text(encoding="utf-8")
    v3 = (
        "<div style='margin:16px 0;padding:16px;border:1px solid #cbd5e1;border-radius:14px;background:#f8fafc;'>"
        "<p style='margin:0 0 10px;font-weight:700;color:#0f172a;'>Video Thực Tế (OpenMontage AI Director · Vbee 48kHz): "
        "Cắt giảm 75% chi phí quay dựng &amp; tăng 38% CTR</p>"
        "<video controls preload='metadata' style='width:100%;max-width:420px;border-radius:12px;display:block;margin:0 auto;' "
        "src='http://127.0.0.1:7788'></video></div>"
    )
    if "openmontage_novamedia_vn.mp4" not in t3:
        t3 = t3.replace(
            "tăng +38% tỷ lệ nhấp (CTR)</strong>.</p>",
            "tăng +38% tỷ lệ nhấp (CTR)</strong>.</p>" + v3,
        )
        p3.write_text(t3, encoding="utf-8")

    # 4. novadigital.com
    p4 = WEB_DIR / "build_90day_nova.py"
    t4 = p4.read_text(encoding="utf-8")
    v4 = (
        "<div style='margin:16px 0;padding:16px;border:1px solid #cbd5e1;border-radius:14px;background:#f8fafc;'>"
        "<p style='margin:0 0 10px;font-weight:700;color:#0f172a;'>Video Thực Chiến (OpenMontage Clip Factory · Vbee 48kHz): "
        "30 Video Reels/tháng kéo khách cho SME Hà Nội từ 12 triệu</p>"
        "<video controls preload='metadata' style='width:100%;max-width:420px;border-radius:12px;display:block;margin:0 auto;' "
        "src='http://127.0.0.1:7788'></video></div>"
    )
    if "openmontage_novadigital_com.mp4" not in t4:
        t4 = t4.replace(
            "ROAS trung bình 1:4.2 đến 1:8.5</strong>.</p>",
            "ROAS trung bình 1:4.2 đến 1:8.5</strong>.</p>" + v4,
        )
        p4.write_text(t4, encoding="utf-8")

    deploy_out = {}
    for script_name in [
        "build_90day_nguyenhainam.py",
        "build_90day_daotao101.py",
        "build_90day_nova.py",
        "build_90day_nova.py",
    ]:
        r = subprocess.run(
            ["python", str(WEB_DIR / script_name)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
        deploy_out[script_name] = {
            "returncode": r.returncode,
            "stdout_tail": r.stdout.strip().splitlines()[-2:] if r.stdout else [],
        }
    return deploy_out


def step2_publish_threads_pillar6() -> dict:
    import nova_threads_curator as mtc
    # Pillar index 5 is pillar_6_openmontage_ai_director
    res = mtc.publish_campaign_to_threads(
        campaign_idx=5,
        slot_name="openmontage_live",
        media_mode="video",
    )
    return res


def step3_publish_fanpage_video_reel() -> dict:
    pages_cfg = json.loads((SERVER_DIR / "fb_seeding_pages.json").read_text(encoding="utf-8"))
    # Page Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing (110372860388496)
    target_page_id = "110372860388496"
    token = None
    for p in pages_cfg.get("pages", []):
        if str(p.get("id")) == target_page_id:
            token = p.get("access_token")
            break
    if not token:
        # fallback to NOVA TV Công Nghệ - AI (1629568210588129)
        target_page_id = "1629568210588129"
        for p in pages_cfg.get("pages", []):
            if str(p.get("id")) == target_page_id:
                token = p.get("access_token")
                break

    video_url = "http://127.0.0.1:7788"
    desc = (
        "ĐÀO TẠO VÀ TƯ VẤN ỨNG DỤNG AI: Tại sao 1 nhân sự biết điều phối AI Agent lại bằng cả ekip 8 người dựng video và chạy Ads?\n\n"
        "🔥 Thay vì tốn 60 - 80 triệu/tháng cho bộ máy sản xuất video thủ công chậm chạp, hệ thống Đạo diễn Video AI OpenMontage (13 Pipelines, 155 Tools) tích hợp trong Nova AI giúp doanh nghiệp:\n"
        "🔸 Bóc tách tự động cấu trúc Hook 3 giây đầu từ các video chuyển đổi cao (Reference-Driven Video).\n"
        "🔸 Tự động kết hợp đồ họa chuyển động HyperFrames/Remotion, kho B-Roll thật và giọng đọc tiếng Việt Vbee 48kHz.\n"
        "🔸 Đồng bộ xuất bản lên Website, Fanpage Reels, YouTube Shorts, Threads và gắn Trợ lý AI chốt đơn 24/7 trong 3 giây.\n\n"
        "👉 Xem trọn bộ lộ trình Setup Phòng Sale - Marketing AI và đăng ký dùng thử Nova AI 7 ngày miễn phí ở bình luận đầu tiên bên dưới!\n\n"
        "#DaoTaoVaTuVanUngDungAI #DaoTaoFacebookAds #DaoTaoTikTokAds #NguyenHaiNam #NOVAMedia #OpenMontage"
    )
    api_url = f"https://graph.facebook.com/v21.0/{target_page_id}/videos"
    data = urllib.parse.urlencode(
        {
            "file_url": video_url,
            "description": desc,
            "title": "Đạo Diễn Video AI OpenMontage: 1 Nhân Sự AI = Ekip 8 Người Dựng Video & Chạy Ads",
            "access_token": token,
        }
    ).encode("utf-8")
    req = urllib.request.Request(api_url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        v_res = json.loads(resp.read().decode("utf-8"))

    vid_id = v_res.get("id")
    cmt_id = None
    if vid_id:
        cmt_msg = (
            "📌 Trọn bộ Phác đồ Setup Phòng Sale - Marketing AI (Tiết kiệm 78,1% quỹ lương) & Cổng đăng ký dùng thử Nova AI 7 ngày:\n"
            "👉 1. Tư vấn Setup Phòng AI: https://nguyenhainam.net/tu-van-doanh-nghiep-setup-phong-sale-marketing-ai?utm_source=fb_reel&utm_medium=top_comment&utm_campaign=openmontage_video\n"
            "👉 2. Khóa học ChatGPT Ads & Video AI Hà Nội: https://daotaodigitalmarketing101.com/khoa-hoc/dao-tao-chatgpt-ads-va-ai-search-marketing?utm_source=fb_reel\n"
            "👉 3. Dịch vụ Sản xuất Video AI thương mại: http://127.0.0.1:7788"
            "👉 4. Phòng Marketing thuê ngoài SME Hà Nội: http://127.0.0.1:7788"
            "📞 Hotline/Zalo trực tiếp CEO Nguyễn Hải Nam: 0868.93.16.91"
        )
        c_data = urllib.parse.urlencode({"message": cmt_msg, "access_token": token}).encode("utf-8")
        try:
            c_req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{vid_id}/comments", data=c_data, method="POST")
            with urllib.request.urlopen(c_req, timeout=30) as c_resp:
                cmt_id = json.loads(c_resp.read().decode("utf-8")).get("id")
        except Exception as ce:
            cmt_id = f"err:{ce}"

    return {
        "ok": bool(vid_id),
        "page_id": target_page_id,
        "video_id": vid_id,
        "video_link": f"https://www.facebook.com/{target_page_id}/videos/{vid_id}" if vid_id else None,
        "comment_id": cmt_id,
    }


def step4_publish_youtube_short() -> dict:
    import youtube_publisher as yp
    video_path = r"C:/Users/Admin/Desktop/Nova\dashboard\threads_media\openmontage_novamedia_vn.mp4"
    title = "Đạo Diễn Video AI OpenMontage: Giảm 75% Chi Phí Quay Dựng Ads #Shorts"
    desc = (
        "Ứng dụng tổ hợp Đạo diễn Video AI OpenMontage (13 Pipelines, 155 Tools), Google Veo 3.1, "
        "AI Digital Twin và giọng đọc Vbee 48kHz tại Nova giúp doanh nghiệp cắt giảm 75% chi phí quay dựng và tăng 38% CTR.\n\n"
        "📌 Xem chi tiết giải pháp tại:\n"
        "- http://127.0.0.1:7788"
        "- https://nguyenhainam.net/tu-van-doanh-nghiep-setup-phong-sale-marketing-ai\n"
        "- https://daotaodigitalmarketing101.com\n"
        "- http://127.0.0.1:7788"
        "📞 Hotline/Zalo CEO Nguyễn Hải Nam: 0868.93.16.91\n\n"
        "#NOVATV #CongNghe #AI #OpenMontage #VideoAI #Marketing #Shorts"
    )
    tags = ["NOVA TV", "OpenMontage", "Video AI", "Nguyễn Hải Nam", "Nova", "Shorts"]
    res = yp.upload_video(
        video_path=video_path,
        title=title,
        description=desc,
        tags=tags,
        category_id="28",
        privacy="public",
        channel_query="UCHkY7rJDGiUPvZrvbsS4WHQ",
    )
    return res


if __name__ == "__main__":
    out = {}
    print(">>> [1/4] Deploying 4 Websites with embedded OpenMontage MP4 videos...")
    out["websites"] = step1_inject_and_deploy_4_websites()
    print(json.dumps(out["websites"], ensure_ascii=False, indent=2))

    print(">>> [2/4] Publishing OpenMontage Video Reel to Fanpage...")
    out["fanpage"] = step3_publish_fanpage_video_reel()
    print(json.dumps(out["fanpage"], ensure_ascii=False, indent=2))

    print(">>> [3/4] Publishing OpenMontage Short to YouTube (@novatv01)...")
    out["youtube"] = step4_publish_youtube_short()
    print(json.dumps(out["youtube"], ensure_ascii=False, indent=2))

    print(">>> [4/4] Publishing Pillar 6 OpenMontage Video Chain to Threads (@nhn.novamedia2025)...")
    out["threads"] = step2_publish_threads_pillar6()
    print(json.dumps(out["threads"], ensure_ascii=False, indent=2))

    Path(r"C:/Users/Admin/Desktop/Nova\data\openmontage_4channel_live_proof.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
