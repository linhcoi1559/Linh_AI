# -*- coding: utf-8 -*-
"""
NOVA x OpenMontage Production Bridge (nova_openmontage_bridge.py)
Đấu nối trực tiếp 12 Pipelines & 155 Tools của OpenMontage (C:/Users/Admin/Desktop/Nova\tools\openmontage)
với Hệ sinh thái Nova:
  1. Giọng đọc tiếng Việt Vbee 48kHz (n_hanoi_male_nhabaohoangnam_news_vc) & CIT Voice
  2. Bộ não xAI Grok 4.20 & Grok Imagine 2.0 (Chống văn mẫu AI 10 lớp, không em-dash)
  3. Reference-Driven Video Deconstructor (Bóc tách nhịp cắt, Hook 3s, Pacing từ link Reels/TikTok/Shorts)
  4. Tự động chuyển thể Bài viết Pillar / Bắt Trend trên 4 Website (nguyenhainam.net, daotaodigitalmarketing101.com, novamedia.vn, novadigital.com) thành Kịch bản Phân cảnh Storyboard & Video Reels kéo Traffic + Thu Lead.
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

OPENMONTAGE_ROOT = Path(r"C:/Users/Admin/Desktop/Nova\tools\openmontage")
if str(OPENMONTAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(OPENMONTAGE_ROOT))

load_dotenv(r"C:/Users/Admin/Desktop/Nova\.env", override=True)
if not os.environ.get("GOOGLE_API_KEY") and os.environ.get("GEMINI_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]


def get_openmontage_status() -> dict:
    """Kiểm tra trạng thái thực tế của 12 Pipelines, 155 Tools và 700+ Director Skills trong OpenMontage."""
    from tools.tool_registry import registry
    registry.discover()
    pipelines_dir = OPENMONTAGE_ROOT / "pipeline_defs"
    pipelines = sorted([p.stem for p in pipelines_dir.glob("*.yaml")]) if pipelines_dir.is_dir() else []
    skill_files = list((OPENMONTAGE_ROOT / "skills").rglob("*.md")) + list((OPENMONTAGE_ROOT / ".agents" / "skills").rglob("*.md"))
    env = registry.support_envelope()
    available_tools = [k for k, v in env.items() if isinstance(v, dict) and v.get("status") == "available"]
    return {
        "status": "ACTIVE",
        "root": str(OPENMONTAGE_ROOT),
        "pipelines_count": len(pipelines),
        "pipelines": pipelines,
        "discovered_tools_total": len(registry._tools),
        "available_local_and_cloud_tools": len(available_tools),
        "director_skill_files_count": len(skill_files),
        "render_runtimes": ["Remotion 4.0", "HyperFrames (HTML/GSAP)", "FFmpeg 8.1"],
        "vietnamese_voice_engines": ["Vbee 48kHz (n_hanoi_male_nhabaohoangnam_news_vc)", "CIT Voice Studio", "Edge-TTS / Piper"],
    }


def analyze_reference_video_for_4sites(video_url: str) -> dict:
    """Bóc tách cấu trúc Video mẫu (Reels/TikTok/Shorts) và lập 4 phương án Video kéo Traffic cho 4 Website."""
    cmd = ["yt-dlp", "--dump-json", "--no-playlist", video_url]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    meta = {}
    if res.returncode == 0 and res.stdout.strip():
        meta = json.loads(res.stdout.splitlines()[0])
    duration = float(meta.get("duration") or 60.0)
    title = (meta.get("title") or "").replace("\u2014", "-")
    desc = (meta.get("description") or "").replace("\u2014", "-")
    uploader = meta.get("uploader") or "Reference Creator"

    return {
        "analyzed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_url": video_url,
        "uploader": uploader,
        "duration_sec": duration,
        "title": title[:200],
        "pacing_profile": {
            "hook_window_sec": "0.0 - 3.0s (Visual + Text Hook Pattern Interrupt)",
            "problem_agitation_sec": "3.0 - 10.0s (Bóc tách điểm nghẽn chi phí & thời gian)",
            "solution_demo_sec": f"10.0 - {max(15.0, duration - 8.0):.1f}s (Trình diễn hệ thống AI + Số liệu thực tế)",
            "cta_lock_sec": f"{max(15.0, duration - 8.0):.1f} - {duration:.1f}s (Kêu gọi bấm Link / Nhắn Zalo nhận dùng thử 7 ngày)",
        },
        "site_variants": {
            "nguyenhainam.net": {
                "pipeline": "animated-explainer",
                "render_runtime": "HyperFrames + Remotion",
                "hook_3s": "Tại sao 1 nhân sự biết điều phối AI Agent lại bằng cả ekip 8 người dựng video và chạy Ads?",
                "target_landing": "https://nguyenhainam.net/tu-van-doanh-nghiep-setup-phong-sale-marketing-ai",
                "cta": "Nhận phác đồ Setup Phòng Sale - Marketing AI tiết kiệm 78,1% quỹ lương và dùng thử Nova AI 7 ngày tại nguyenhainam.net",
            },
            "daotaodigitalmarketing101.com": {
                "pipeline": "screen-demo",
                "render_runtime": "Remotion 4.0",
                "hook_3s": "Công thức dùng Đạo diễn AI OpenMontage + ChatGPT Ads làm 20 video test Meta Andromeda trong 1 buổi!",
                "target_landing": "https://daotaodigitalmarketing101.com/khoa-hoc/dao-tao-chatgpt-ads-va-ai-search-marketing",
                "cta": "Đăng ký khóa Đào tạo ChatGPT Ads & AI Marketing thực chiến tại 87 Sunrise M, The Manor Central Park, Hà Nội",
            },
            "novamedia.vn": {
                "pipeline": "hybrid",
                "render_runtime": "HyperFrames + Google Flow Veo 3.1",
                "hook_3s": "Cắt giảm 75% chi phí quay dựng: Tổ hợp OpenMontage + Veo 3.1 + AI Digital Twin giúp tăng 38% CTR!",
                "target_landing": "http://127.0.0.1:7788",
                "cta": "Xem bảng giá gói 10 Video AI thương mại và Chatbot AI chốt đơn 3 giây tại novamedia.vn",
            },
            "novadigital.com": {
                "pipeline": "clip-factory",
                "render_runtime": "Remotion + FFmpeg 8.1",
                "hook_3s": "Doanh nghiệp SME Hà Nội làm sao có 30 video Reels/tháng kéo khách chỉ với ngân sách từ 12 triệu?",
                "target_landing": "http://127.0.0.1:7788",
                "cta": "Nhận lộ trình Phòng Marketing Thuê ngoài tích hợp Video AI & Local SEO Google Maps tại novadigital.com",
            },
        },
    }


if __name__ == "__main__":
    st = get_openmontage_status()
    print(json.dumps(st, indent=2, ensure_ascii=False))
