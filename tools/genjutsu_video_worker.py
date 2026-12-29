"""
Detached Multi-Character AI Video Transformation Worker (Higgsfield Genjutsu Style)
-----------------------------------------------------------------------------------
Biến hóa nhân vật liên hoàn tại các điểm cắt cử chỉ (0s -> 6.8s -> 14.5s -> 21.8s -> 28.87s)
giữ nguyên 100% căn phòng gốc, ghế da, góc máy, giọng nói thật, biểu cảm và khẩu hình môi.

Kiến trúc:
- Chạy ngầm hoàn toàn (--spawn) qua DETACHED_PROCESS để trả PID ngay trong < 1s.
- Render song song 4 phân cảnh (ThreadPoolExecutor max_workers=4) qua:
  + Stage 1 (Fast Preview ~90-120s): PrunaAI p-video-animate (720p Motion + Lip-Sync)
  + Stage 2 (Cinema Pro ~4-5 phút): Kling v2.6 / v3 Motion Control (keep_original_sound=True, character_orientation='video')
- Tự động tải từng phân cảnh qua Telegram Cloud Relay (vượt chặn SNI replicate.delivery của nhà mạng VN),
  ghép nối 4 phân cảnh kèm hiệu ứng Flash Cut chuyển nhân vật tại đúng các nhịp 6.8s, 14.5s, 21.8s và giữ nguyên
  luồng âm thanh gốc sắc nét của video mẫu.
- Tự động đẩy file MP4 hoàn chỉnh về đúng chat_id Telegram của Sếp Nam (446161379).
"""

from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "tools"))
import replicate_doctor_video as rdv


def download_replicate_video_via_tg_relay(video_url: str, dest_path: Path, bot_token: str, cache_chat_id: str = OWNER_TELEGRAM_ID) -> Path:
    """Tải video từ replicate.delivery thông qua Telegram Cloud Relay để không bao giờ bị treo bởi ISP,
    sau đó tự động xóa ngay tin nhắn trung chuyển tạm thời (deleteMessage)."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    # Thử tải trực tiếp với timeout ngắn 8s trước
    try:
        req = urllib.request.Request(video_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw = resp.read()
            if len(raw) > 50000:
                dest_path.write_bytes(raw)
                return dest_path
    except Exception:
        pass

    # Tải qua Telegram Cloud Relay (sendVideo tới đúng chat_id người yêu cầu -> getFile -> tải -> deleteMessage ngay)
    send_url = f"https://api.telegram.org/bot{bot_token}/sendVideo"
    payload = json.dumps({
        "chat_id": str(cache_chat_id),
        "video": video_url,
        "disable_notification": True,
        "caption": f"[Relay Cache] {dest_path.name}",
    }).encode("utf-8")
    req = urllib.request.Request(
        send_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if not res.get("ok"):
        raise RuntimeError(f"Telegram Relay sendVideo failed: {res}")

    result_obj = res.get("result") or {}
    relay_msg_id = result_obj.get("message_id")
    video_obj = result_obj.get("video") or result_obj.get("document") or {}
    file_id = video_obj.get("file_id")
    if not file_id:
        raise RuntimeError(f"Telegram Relay missing file_id: {res}")

    try:
        gf_url = f"https://api.telegram.org/bot{bot_token}/getFile?file_id={file_id}"
        with urllib.request.urlopen(gf_url, timeout=30) as gf_resp:
            gf_data = json.loads(gf_resp.read().decode("utf-8"))
        tg_file_path = (gf_data.get("result") or {}).get("file_path")
        if not tg_file_path:
            raise RuntimeError(f"Telegram Relay missing file_path: {gf_data}")

        dl_url = f"https://api.telegram.org/file/bot{bot_token}/{tg_file_path}"
        with urllib.request.urlopen(dl_url, timeout=90) as dl_resp:
            dest_path.write_bytes(dl_resp.read())
    finally:
        if relay_msg_id:
            try:
                del_url = f"https://api.telegram.org/bot{bot_token}/deleteMessage"
                del_payload = json.dumps({
                    "chat_id": str(cache_chat_id),
                    "message_id": int(relay_msg_id),
                }).encode("utf-8")
                del_req = urllib.request.Request(
                    del_url,
                    data=del_payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(del_req, timeout=10).read()
            except Exception:
                pass
    return dest_path


def send_video_directly_to_telegram(video_path: Path, caption: str, chat_id: str, bot_token: str) -> bool:
    """Đẩy file MP4 hoàn chỉnh tới Telegram (ưu tiên cổng local 127.0.0.1:7777, fallback multipart trực tiếp lên api.telegram.org)."""
    try:
        rdv.notify_telegram_file(video_path, caption, chat_id)
        return True
    except Exception as e:
        print(f"[Local Gateway Fallback] {e}", flush=True)

    try:
        import httpx
        with httpx.Client(timeout=90) as client:
            with open(video_path, "rb") as fh:
                r = client.post(
                    f"https://api.telegram.org/bot{bot_token}/sendVideo",
                    data={"chat_id": str(chat_id), "caption": caption, "supports_streaming": "true"},
                    files={"video": (video_path.name, fh, "video/mp4")},
                )
                return r.status_code == 200
    except Exception as e2:
        print(f"[Direct Telegram Upload Error] {e2}", flush=True)
        return False


def stitch_genjutsu_segments(
    seg_videos: list[Path],
    target_durations: list[float],
    master_video: Path,
    out_mp4: Path,
) -> Path:
    """Chuẩn hóa 4 đoạn video nhân vật về đúng thời lượng gốc (720x1280, 30fps), thêm hiệu ứng lóe sáng nhẹ (Flash Cut)
    ở đầu các cảnh biến hình (cảnh 2, 3, 4) và ghép khớp 100% với âm thanh gốc của master_video."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    norm_files: list[Path] = []
    for idx, (sv, dur) in enumerate(zip(seg_videos, target_durations)):
        nf = out_mp4.parent / f"_norm_seg_{idx+1}_{out_mp4.stem}.mp4"
        # Thêm hiệu ứng flash trắng nhẹ 0.12s ngay khoảnh khắc biến hình sang nhân vật mới (idx >= 1)
        vf_chain = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,format=yuv420p"
        if idx >= 1:
            vf_chain += ",fade=t=in:st=0:d=0.12:color=white"
        cmd = [
            "ffmpeg", "-y",
            "-i", str(sv),
            "-t", str(dur),
            "-vf", vf_chain,
            "-an",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            str(nf),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        norm_files.append(nf)

    concat_list = out_mp4.parent / f"_concat_{out_mp4.stem}.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in norm_files),
        encoding="utf-8",
    )

    cmd_merge = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-i", str(master_video),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd_merge, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Detached Genjutsu Multi-Character Video Worker")
    parser.add_argument("--spawn", action="store_true", help="Chạy ngầm Detached Process")
    parser.add_argument("--job-id", default="", help="Mã job")
    parser.add_argument("--work-dir", required=True, help="Thư mục chứa 4 ảnh nhân vật và 4 đoạn video")
    parser.add_argument("--master-video", required=True, help="Đường dẫn video gốc IMG_4182.MOV")
    parser.add_argument("--out", required=True, help="Đường dẫn file MP4 đầu ra")
    parser.add_argument("--chat-id", default=OWNER_TELEGRAM_ID, help="Telegram chat_id nhận video")
    args = parser.parse_args()

    job_id = args.job_id or f"genjutsu_{int(time.time())}"
    job_dir = rdv.DEFAULT_LOG_DIR / job_id
    log_path = job_dir / "worker.log"
    status_path = job_dir / "status.json"

    if args.spawn:
        raw_args = [a for a in sys.argv[1:] if a != "--spawn"]
        if "--job-id" not in raw_args:
            raw_args += ["--job-id", job_id]
        rdv.write_status(status_path, {
            "job_id": job_id,
            "status": "RUNNING",
            "step": "1_spawned",
            "out": str(Path(args.out).resolve()),
            "log": str(log_path.resolve()),
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        cmd = [sys.executable, "-X", "utf8", str(Path(__file__).resolve())] + raw_args
        pid = 0
        if os.name == "nt":
            cmd_line_str = subprocess.list2cmdline(cmd)
            escaped_cmd = cmd_line_str.replace("'", "''")
            escaped_cwd = str(ROOT_DIR).replace("'", "''")
            ps_cmd = (
                f"$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
                f"-Arguments @{{CommandLine='{escaped_cmd}'; CurrentDirectory='{escaped_cwd}'}}; "
                f"$r.ProcessId"
            )
            try:
                res = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=0x08000000,
                )
                pid_str = (res.stdout or "").strip().splitlines()[-1].strip()
                if pid_str.isdigit() and int(pid_str) > 0:
                    pid = int(pid_str)
            except Exception:
                pass
        if not pid:
            creationflags = (
                getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=str(ROOT_DIR),
                creationflags=creationflags,
                close_fds=True,
            )
            pid = proc.pid
        rdv.write_status(status_path, {"pid": pid})
        print(json.dumps({
            "ok": True,
            "spawned": True,
            "job_id": job_id,
            "pid": pid,
            "status_file": str(status_path.resolve()),
            "log_file": str(log_path.resolve()),
        }, ensure_ascii=False))
        return

    log_path.parent.mkdir(parents=True, exist_ok=True)
    _log_fh = open(log_path, "a", encoding="utf-8", buffering=1)
    sys.stdout = _log_fh
    sys.stderr = _log_fh

    try:
        token = rdv.load_env_key("REPLICATE_API_TOKEN")
        bot_token = rdv.load_telegram_bot_token()
        work_dir = Path(args.work_dir)
        master_video = Path(args.master_video)
        out_path = Path(args.out)

        segments = [
            (1, work_dir / "char0_sep_nam_blazer.jpg", work_dir / "seg_1.mp4", 6.8),
            (2, work_dir / "char2_female_ai.jpg", work_dir / "seg_2.mp4", 7.7),
            (3, work_dir / "char1_nam_ceo.jpg", work_dir / "seg_3.mp4", 7.3),
            (4, work_dir / "char4_korean_director.jpg", work_dir / "seg_4.mp4", 7.07),
        ]

        # STAGE 1: Parallel PrunaAI p-video-animate (Fast 720p Motion + Lip-Sync transfer ~90-120s)
        rdv.write_status(status_path, {"status": "PROCESSING", "step": "2_stage1_parallel_p_video"})
        print("[Stage 1] Khởi chạy song song 4 phân cảnh qua p-video-animate...", flush=True)

        def render_stage1_seg(item):
            idx, img_p, vid_p, dur = item
            out_seg = work_dir / f"stage1_anim_{idx}.mp4"
            if out_seg.exists() and out_seg.stat().st_size > 100000:
                return out_seg
            if idx > 1:
                time.sleep((idx - 1) * 11)
            url = rdv.run_replicate_prediction(
                rdv.REPLICATE_MODELS["p-video-animate"],
                {
                    "image": rdv.file_to_data_uri(str(img_p)),
                    "video": rdv.file_to_data_uri(str(vid_p)),
                    "resolution": "720p",
                    "save_audio": True,
                },
                token,
                status_path=status_path,
                step_label=f"p-video-seg-{idx}",
                timeout_sec=600,
            )
            return download_replicate_video_via_tg_relay(url, out_seg, bot_token, cache_chat_id=OWNER_TELEGRAM_ID)

        with ThreadPoolExecutor(max_workers=4) as ex:
            stage1_videos = list(ex.map(render_stage1_seg, segments))

        stage1_out = out_path.parent / f"{out_path.stem}_fast.mp4"
        stitch_genjutsu_segments(
            stage1_videos,
            [s[3] for s in segments],
            master_video,
            stage1_out,
        )
        # Copy sang out_path chính
        out_path.write_bytes(stage1_out.read_bytes())

        caption_s1 = (
            "🎬 [Bản Render Tốc Độ Cao 720p] Video AI Biến Hóa Đa Nhân Vật (Higgsfield Genjutsu Style) từ clip gốc của Sếp Nam!\n"
            "• 0.0s - 6.8s: Sếp Nam (Vest đen lịch lãm)\n"
            "• 6.8s - 14.5s: Biến hình -> Nữ Creator Công nghệ\n"
            "• 14.5s - 21.8s: Biến hình -> CEO Startup Silicon Valley\n"
            "• 21.8s - 28.8s: Biến hình -> Giám đốc Sáng tạo Hàn Quốc\n"
            "(Bản Cinema Pro Kling Motion đang tiếp tục hoàn thiện ở tầng 2 và sẽ tự động gửi tiếp ngay khi xong!)"
        )
        send_video_directly_to_telegram(out_path, caption_s1, args.chat_id, bot_token)
        rdv.write_status(status_path, {
            "status": "STAGE1_SENT_RUNNING_STAGE2",
            "stage1_out": str(out_path.resolve()),
        })

        # STAGE 2: Parallel Kling v2.6 / v3 Motion Control (Cinema Pro Quality)
        print("[Stage 2] Khởi chạy song song 4 phân cảnh bản Cinema Pro (Kling Motion Control)...", flush=True)

        def render_stage2_seg(item):
            idx, img_p, vid_p, dur = item
            out_seg = work_dir / f"stage2_kling_{idx}.mp4"
            if out_seg.exists() and out_seg.stat().st_size > 100000:
                return out_seg
            if idx > 1:
                time.sleep((idx - 1) * 11)
            url = rdv.run_replicate_prediction(
                rdv.REPLICATE_MODELS["kling-v2.6-motion"],
                {
                    "image": rdv.file_to_data_uri(str(img_p)),
                    "video": rdv.file_to_data_uri(str(vid_p)),
                    "mode": "std",
                    "character_orientation": "video",
                    "keep_original_sound": True,
                    "prompt": "A person sitting in a black leather office chair speaking naturally to the camera with expressive hand gestures, photorealistic indoor lighting, steady camera.",
                },
                token,
                status_path=status_path,
                step_label=f"kling-seg-{idx}",
                timeout_sec=900,
            )
            return download_replicate_video_via_tg_relay(url, out_seg, bot_token, cache_chat_id=OWNER_TELEGRAM_ID)

        with ThreadPoolExecutor(max_workers=4) as ex:
            stage2_videos = list(ex.map(render_stage2_seg, segments))

        stage2_out = out_path.parent / f"{out_path.stem}_cinema_pro.mp4"
        stitch_genjutsu_segments(
            stage2_videos,
            [s[3] for s in segments],
            master_video,
            stage2_out,
        )
        caption_s2 = (
            "🔥 [Bản Cinema Pro - Kling Motion Control] Video AI Biến Hóa Liên Hoàn 4 Nhân Vật của Sếp Nam đã hoàn tất!\n"
            "Giữ nguyên 100% căn phòng thật, ghế da, ánh sáng, chuyển động tay, thần thái và giọng nói gốc."
        )
        send_video_directly_to_telegram(stage2_out, caption_s2, args.chat_id, bot_token)
        rdv.write_status(status_path, {
            "status": "COMPLETED",
            "stage1_out": str(out_path.resolve()),
            "stage2_out": str(stage2_out.resolve()),
            "completed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        print("ALL STAGES COMPLETED SUCCESSFULLY!", flush=True)

    except Exception as e:
        rdv.write_status(status_path, {
            "status": "FAILED",
            "error": str(e),
            "failed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        print(f"FATAL WORKER ERROR: {e}", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
