#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nova — Detached Background Worker for Doctor Talking Video (Replicate + Vbee + FFmpeg)
===========================================================================================
Giải phóng luồng hội thoại chính khỏi thời gian chờ render video:
  - AI chính gọi `replicate_doctor_video.py --spawn ...` -> trả ngay PID trong < 0.5 giây.
  - Hỗ trợ kiểm tra tiến độ thời gian thực bất kỳ lúc nào qua `replicate_doctor_video.py --status`.
  - Tiến trình ngầm tự động cập nhật `status.json` ở từng bước (tạo voice, tạo video nền, nhép môi, đóng sub)
    kèm mã `prediction_id` trên Replicate và tự động bắn thông báo / file `.mp4` về Telegram khi hoàn tất hoặc lỗi.
"""

from nova_owner import OWNER_TELEGRAM_ID

import os
import sys
import time
import json
import base64
import argparse
import subprocess
import urllib.request
import urllib.error
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT_DIR / ".env"
DEFAULT_LOG_DIR = ROOT_DIR / "data" / "doctor_video_jobs"

# Bypass dead system proxy on Windows so Replicate CDN (replicate.delivery) never throws WinError 10061
urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({})))

REPLICATE_MODELS = {
    "seedance-1-lite": "6e47dd83529ee0599c68f274f225635080e4fd218360a85e2a3a78396d388b73",
    "seedance-1-pro-fast": "155d6d446da5e7cd4a2ef72725461ba8687bdf63a2a1fb7bb574f25af24dc7b5",
    "seedance-2.0": "9d81317f58059c832bd001ac5906824c1b2b09f8c30330a5072e201cc8bcf7ec",
    "live-portrait": "067dd98cc3e5cb396c4a9efb4bba3eec6c4a9d271211325c477518fc6485e146",
    "latentsync": "637ce1919f807ca20da3a448ddc2743535d2853649574cd52a933120e9b9e293",
    "video-retalking": "db5a650c807b007dc5f9e5abe27c53e1b62880d1f94d218d27ce7fa802711d67",
    "sadtalker": "a519cc0cfebaaeade068b23899165a11ec76aaa1d2b313d40d214f204ec957a3",
    "omni-human": "566f1b03016969ac39e242c1ae4a39034686ca8850fc3dba83dceaceb96f74b2",
    "sonic": "c6d80220ce71d8df04d5dbf2b189b70b9f4937aea6a030de12cb46951b24d134",
    "memo": "be54f93bc72d562ab2577f57b7eec44707efde55d058ee504c8b65a62d70fdf3",
    "pixverse-lipsync": "3ca6d73f4fb9e1d77a4b6e14f8998ee18926e4dc462838e31fa2bb5e662c1e2c",
    "sync-lipsync-2": "4f8dc3cfda4ff844a6158ac347d21fcd025210f6dad4b16265fc53074ee4f77f",
    "kling-v3-motion": "15430b300f8c044e8f9e3567fd6daadf6d62e9bb0cee23fdb7969d3b26542f40",
    "kling-v2.6-motion": "cdfd1d85d50b9fb970f0e864e871129f7abcfbd5caa546eb533ab12d322b06ea",
    "p-video-animate": "134a7618754c5c52f2fce423591ed1133de549aca5de933ea6a75722822a1f75",
    "mimic-motion": "b3edd455f68ec4ccf045da8732be7db837cb8832d1a2459ef057ddcd3ff87dea",
}


def load_env_key(key_name: str) -> str:
    val = os.environ.get(key_name, "").strip()
    if val:
        return val
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line.startswith(f"{key_name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def spawn_detached_worker(args_list: list[str], log_path: Path) -> int:
    """Khởi chạy bản sao worker ở chế độ ngầm hoàn toàn:
    1. Ưu tiên WMI Win32_Process.Create trên Windows để tách hẳn khỏi Job Object của Claude/Javis
       và không kế thừa bất kỳ Pipe Handle nào.
    2. Dự phòng subprocess.Popen với stdin/stdout/stderr=DEVNULL và close_fds=True (trả kết quả sau 0.1s).
    Tiến trình con tự mở file `log_path` bên trong hàm main().
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-X", "utf8", str(Path(__file__).resolve())] + [
        a for a in args_list if a != "--spawn"
    ]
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
                return int(pid_str)
        except Exception:
            pass

        DETACHED_PROCESS = 0x00000008
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
        creationflags = (
            DETACHED_PROCESS
            | CREATE_NEW_PROCESS_GROUP
            | BELOW_NORMAL_PRIORITY_CLASS
        )
    else:
        creationflags = 0

    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT_DIR),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True,
        start_new_session=(os.name != "nt"),
    )
    return proc.pid


def write_status(status_path: Path, updates: dict):
    status_path.parent.mkdir(parents=True, exist_ok=True)
    current = {}
    if status_path.exists():
        try:
            current = json.loads(status_path.read_text(encoding="utf-8"))
        except Exception:
            current = {}
    current.update(updates)
    current["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    status_path.write_text(
        json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def notify_telegram_file(file_path: Path, caption: str, chat_id: str | None = None) -> bool:
    if not file_path.exists():
        return False
    resolved = str(file_path.resolve())
    payload = {
        "path": resolved,
        "file_path": resolved,
        "caption": caption,
    }
    if chat_id:
        payload["chat_id"] = str(chat_id)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    for port in (7777, 7788):
        url = f"http://127.0.0.1:{port}/telegram/send-file"
        try:
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status == 200:
                    print(f"[Telegram] Đã gửi file hoàn tất qua cổng {port}: {resolved}", flush=True)
                    return True
        except Exception as e:
            print(f"[Telegram Warning port {port}] {e}", flush=True)
    return False


def check_job_status(job_id: str = "") -> dict:
    """Đọc trạng thái tiến trình ngầm và đối chiếu trực tiếp với Replicate API nếu đang chạy."""
    if not DEFAULT_LOG_DIR.exists():
        return {"ok": True, "jobs": [], "message": "Chưa có tác vụ tạo video nào."}
    if job_id:
        target_dir = DEFAULT_LOG_DIR / job_id
    else:
        dirs = sorted([d for d in DEFAULT_LOG_DIR.iterdir() if d.is_dir()], key=lambda x: x.stat().st_mtime, reverse=True)
        if not dirs:
            return {"ok": True, "jobs": [], "message": "Chưa có tác vụ tạo video nào."}
        target_dir = dirs[0]

    status_file = target_dir / "status.json"
    log_file = target_dir / "worker.log"
    data = {}
    if status_file.exists():
        try:
            data = json.loads(status_file.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    pred_id = data.get("replicate_prediction_id")
    token = load_env_key("REPLICATE_API_TOKEN")
    if pred_id and token and data.get("status") in ("RUNNING", "PROCESSING"):
        try:
            req = urllib.request.Request(
                f"https://api.replicate.com/v1/predictions/{pred_id}",
                headers={"Authorization": f"Bearer {token}", "User-Agent": "Replicate-Python/1.0"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                rep = json.loads(resp.read().decode("utf-8"))
                data["replicate_live_status"] = rep.get("status")
                logs_str = rep.get("logs") or ""
                if logs_str:
                    data["replicate_logs_tail"] = logs_str.strip().splitlines()[-5:]
        except Exception as e:
            data["replicate_live_check_error"] = str(e)

    if log_file.exists():
        lines = log_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        data["worker_log_tail"] = lines[-10:]
    return data


def file_to_data_uri(file_path: str) -> str:
    if str(file_path).startswith(("http://", "https://")):
        return str(file_path)
    p = Path(file_path).resolve()
    try:
        res = subprocess.run(
            ["curl.exe", "-s", "-m", "30", "-F", f"files[]=@{p}", "https://uguu.se/upload"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=35,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        d = json.loads(res.stdout or "{}")
        files = d.get("files") or []
        if files and files[0].get("url"):
            cloud_url = str(files[0]["url"]).replace("\\/", "/")
            print(f"[Cloud Staging] Đã đẩy {p.name} lên {cloud_url}", flush=True)
            return cloud_url
    except Exception as e:
        print(f"[Cloud Staging Fallback] {e}", flush=True)
    ext = p.suffix.lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".mp4": "video/mp4",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
    }
    mime = mime_map.get(ext, "application/octet-stream")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def run_replicate_prediction(
    version: str,
    inputs: dict,
    token: str,
    status_path: Path | None = None,
    step_label: str = "",
    timeout_sec: int = 900,
) -> str:
    url = "https://api.replicate.com/v1/predictions"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "Replicate-Python/1.0",
    }
    payload = json.dumps({"version": version, "input": inputs}).encode("utf-8")
    pred = None
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=60) as resp:
                pred = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            if e.code == 429 and attempt < 7:
                wait_s = 12
                try:
                    wait_s = int(json.loads(err_body).get("retry_after") or 10) + 2
                except Exception:
                    pass
                print(f"[Replicate 429 Rate Limit] Chờ {wait_s}s rồi thử lại ({attempt+1}/7)...", flush=True)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"Replicate HTTP {e.code}: {err_body}")
        except Exception as post_err:
            if attempt == 7:
                raise
            print(f"[Replicate POST Retry {attempt+1}/7] {post_err}", flush=True)
            time.sleep(3)

    pred_id = pred["id"]
    print(f"[Replicate] Đã khởi tạo job {pred_id} ({step_label}), đang chờ GPU xử lý...", flush=True)
    if status_path:
        write_status(status_path, {
            "replicate_prediction_id": pred_id,
            "replicate_status": pred.get("status", "starting"),
            "step_detail": f"Đang chạy Replicate job {pred_id} ({step_label})",
        })

    get_url = f"https://api.replicate.com/v1/predictions/{pred_id}"
    start_t = time.time()
    while time.time() - start_t < timeout_sec:
        try:
            req_get = urllib.request.Request(get_url, headers=headers, method="GET")
            with urllib.request.urlopen(req_get, timeout=30) as resp:
                state = json.loads(resp.read().decode("utf-8"))
        except Exception as poll_err:
            print(f"[Replicate Poll Retry] {poll_err}", flush=True)
            time.sleep(3)
            continue
        status = state.get("status")
        elapsed = round(time.time() - start_t, 1)
        if status_path:
            logs_tail = (state.get("logs") or "").strip().splitlines()[-3:]
            write_status(status_path, {
                "replicate_status": status,
                "elapsed_sec": elapsed,
                "replicate_logs_tail": logs_tail,
            })
        if status == "succeeded":
            output = state.get("output")
            if isinstance(output, list):
                return output[0]
            return str(output)
        elif status in ("failed", "canceled"):
            raise RuntimeError(f"Replicate prediction {status}: {state.get('error')}")
        time.sleep(3)
    raise TimeoutError(f"Prediction {pred_id} timed out after {timeout_sec}s")


def load_telegram_bot_token() -> str:
    val = load_env_key("TELEGRAM_BOT_TOKEN")
    if val:
        return val
    settings_path = ROOT_DIR / "server" / "settings.json"
    if settings_path.exists():
        try:
            s = json.loads(settings_path.read_text(encoding="utf-8"))
            raw_tok = (s.get("telegram") or {}).get("token", "")
            if raw_tok.startswith("enc:"):
                sys.path.insert(0, str(ROOT_DIR / "server"))
                import secrets_store
                return secrets_store.decrypt(raw_tok)
            return raw_tok
        except Exception:
            pass
    return ""


def deliver_and_download_via_telegram(
    url: str,
    dest_path: str,
    caption: str = "",
    chat_id: str = OWNER_TELEGRAM_ID,
    silent_relay_only: bool = False,
) -> bool:
    """
    Khi nhà mạng VN chặn TLS SNI replicate.delivery, sử dụng trực tiếp Telegram Cloud API (sendVideo bằng URL)
    để máy chủ Telegram quốc tế tải file từ replicate.delivery, bắn thẳng về chat_id của người dùng,
    đồng thời tải bản sao từ api.telegram.org/file về ổ cứng máy chủ local.
    Nếu silent_relay_only=True (cần hậu kỳ đóng sub trước khi gửi bản cuối), gửi ẩn thông báo rồi xóa tin nhắn tạm ngay sau khi tải xong.
    """
    bot_token = load_telegram_bot_token()
    if not bot_token or not chat_id:
        return False
    send_url = f"https://api.telegram.org/bot{bot_token}/sendVideo"
    payload_dict = {
        "chat_id": str(chat_id),
        "video": url,
    }
    if silent_relay_only:
        payload_dict["disable_notification"] = True
    else:
        payload_dict["caption"] = caption or "🎬 Video Bác sĩ tư vấn AI đã render hoàn tất!"
    payload = json.dumps(payload_dict).encode("utf-8")
    req = urllib.request.Request(
        send_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if not res.get("ok"):
        return False
    result_obj = res.get("result") or {}
    msg_id = result_obj.get("message_id")
    video_obj = result_obj.get("video") or result_obj.get("document") or {}
    file_id = video_obj.get("file_id")
    if file_id and dest_path:
        try:
            gf_url = f"https://api.telegram.org/bot{bot_token}/getFile?file_id={file_id}"
            with urllib.request.urlopen(gf_url, timeout=30) as gf_resp:
                gf_data = json.loads(gf_resp.read().decode("utf-8"))
            tg_file_path = (gf_data.get("result") or {}).get("file_path")
            if tg_file_path:
                dl_url = f"https://api.telegram.org/file/bot{bot_token}/{tg_file_path}"
                with urllib.request.urlopen(dl_url, timeout=120) as dl_resp:
                    Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
                    Path(dest_path).write_bytes(dl_resp.read())
        except Exception as e:
            print(f"[Telegram Local Save Warning] {e}", flush=True)
    if silent_relay_only and msg_id:
        try:
            del_url = f"https://api.telegram.org/bot{bot_token}/deleteMessage"
            del_payload = json.dumps({"chat_id": str(chat_id), "message_id": msg_id}).encode("utf-8")
            del_req = urllib.request.Request(del_url, data=del_payload, headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(del_req, timeout=15).read()
        except Exception:
            pass
        return False
    return True


def download_file(
    url: str,
    dest_path: str,
    caption: str = "",
    chat_id: str = OWNER_TELEGRAM_ID,
    silent_relay_only: bool = False,
) -> bool:
    """Trả về True nếu đã gửi thẳng qua Telegram Cloud Relay (không cần gửi lại lần 2)."""
    Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            Path(dest_path).write_bytes(resp.read())
            return False
    except Exception as e:
        print(f"[Download Direct Fallback -> Telegram Cloud Relay] {e}", flush=True)
        if deliver_and_download_via_telegram(
            url, dest_path, caption=caption, chat_id=chat_id, silent_relay_only=silent_relay_only
        ):
            return True
        if Path(dest_path).exists() and Path(dest_path).stat().st_size > 1000:
            return False
        raise


def generate_vbee_voice(text: str, out_mp3: Path, voice_code: str = "hn_male_manhdung_news_48k-fhg") -> Path:
    cfg_candidates = [
        ROOT_DIR / "brains" / "Brain Default" / "skills" / "nova-recruitment-video" / "vbee_config.json",
        ROOT_DIR / "server" / "vbee_config.json",
        ROOT_DIR / ".claude" / "skills" / "nova-recruitment-video" / "vbee_config.json",
    ]
    cfg = {}
    for p in cfg_candidates:
        if p.exists():
            try:
                cfg = json.loads(p.read_text(encoding="utf-8"))
                if cfg.get("app_id") and cfg.get("token"):
                    break
            except Exception:
                pass
    app_id = cfg.get("app_id") or load_env_key("VBEE_APP_ID")
    token = cfg.get("token") or load_env_key("VBEE_TOKEN")
    if not app_id or not token:
        raise RuntimeError("Missing Vbee app_id or token in vbee_config.json")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "Nova-AIVoice-Client/1.0",
    }
    payload = json.dumps({
        "app_id": app_id,
        "input_text": text.strip(),
        "voice_code": voice_code or cfg.get("voice_code") or "hn_male_manhdung_news_48k-fhg",
        "audio_type": "mp3",
        "speed_rate": 1.0,
        "callbackUrl": "https://vbee.vn/callback",
    }).encode("utf-8")

    req = urllib.request.Request("https://vbee.vn/api/v1/tts", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    audio_url = data.get("audio_link") or (data.get("result") or {}).get("audio_link")
    request_id = data.get("request_id") or (data.get("result") or {}).get("request_id")
    if not audio_url and request_id:
        poll_url = f"https://vbee.vn/api/v1/tts/{request_id}"
        for _ in range(35):
            time.sleep(1.5)
            preq = urllib.request.Request(poll_url, headers=headers, method="GET")
            with urllib.request.urlopen(preq, timeout=30) as presp:
                pdata = json.loads(presp.read().decode("utf-8"))
            res_obj = pdata.get("result") if isinstance(pdata.get("result"), dict) else pdata
            gen_status = str(res_obj.get("status") or "").upper()
            if gen_status in ("SUCCESS", "DONE", "COMPLETED"):
                audio_url = res_obj.get("audio_link") or pdata.get("audio_link")
                if audio_url:
                    break
            elif gen_status in ("FAILED", "ERROR"):
                raise RuntimeError(f"Vbee TTS failed: {pdata}")

    if not audio_url:
        raise RuntimeError(f"Vbee did not return audio_link: {data}")

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    download_file(audio_url, str(out_mp3))
    return out_mp3


def loop_video_to_match_audio(base_video: Path, audio_path: Path, looped_out: Path) -> Path:
    """Nối đảo chiều mượt (Ping-Pong Loop) đoạn video nền 8-10s cho khớp toàn bộ độ dài file âm thanh."""
    looped_out.parent.mkdir(parents=True, exist_ok=True)
    pingpong = looped_out.parent / f"_pingpong_{base_video.stem}.mp4"
    cmd_pp = [
        "ffmpeg", "-y",
        "-i", str(base_video),
        "-filter_complex", "[0:v]reverse[r];[0:v][r]concat=n=2:v=1:a=0[v]",
        "-map", "[v]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        str(pingpong),
    ]
    subprocess.run(cmd_pp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cmd_loop = [
        "ffmpeg", "-y",
        "-stream_loop", "-1",
        "-i", str(pingpong),
        "-i", str(audio_path),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-shortest",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(looped_out),
    ]
    subprocess.run(cmd_loop, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return looped_out


def run_hf_liveportrait_fallback(
    image_path: Path,
    driving_video: Path,
    audio_path: Path | None,
    out_path: Path,
) -> Path:
    """
    Fallback tự động qua cụm NVIDIA A10G ZeroGPU (https://innoai-liveportrait.hf.space)
    khi tài khoản Replicate tạm hết credit (HTTP 402).
    """
    import uuid
    import httpx

    host = "https://innoai-liveportrait.hf.space"
    sh = uuid.uuid4().hex[:11]
    with httpx.Client(timeout=180) as c:
        up_img = c.post(
            f"{host}/upload",
            files={"files": (image_path.name, image_path.read_bytes(), "image/jpeg")},
        ).json()[0]
        up_vid = c.post(
            f"{host}/upload",
            files={"files": (driving_video.name, driving_video.read_bytes(), "video/mp4")},
        ).json()[0]
        payload = {
            "data": [
                {
                    "path": up_img,
                    "url": f"{host}/file={up_img}",
                    "orig_name": image_path.name,
                    "meta": {"_type": "gradio.FileData"},
                },
                {
                    "video": {
                        "path": up_vid,
                        "url": f"{host}/file={up_vid}",
                        "orig_name": driving_video.name,
                        "meta": {"_type": "gradio.FileData"},
                    },
                    "subtitles": None,
                },
                True,
                True,
                True,
            ],
            "fn_index": 6,
            "session_hash": sh,
        }
        c.post(f"{host}/queue/join", json=payload)
        vid_url = None
        with c.stream("GET", f"{host}/queue/data?session_hash={sh}") as s:
            for line in s.iter_lines():
                if line and "process_completed" in line:
                    obj = json.loads(line.replace("data: ", "", 1))
                    vid_url = obj["output"]["data"][0]["video"]["url"]
                    break
        if not vid_url:
            raise RuntimeError("HF ZeroGPU LivePortrait did not return video URL")
        raw_lp = out_path.parent / f"_lp_raw_{out_path.name}"
        raw_lp.parent.mkdir(parents=True, exist_ok=True)
        raw_lp.write_bytes(c.get(vid_url).content)

    if audio_path and audio_path.exists():
        cmd = [
            "ffmpeg", "-y",
            "-i", str(raw_lp),
            "-i", str(audio_path),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(out_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            raw_lp.unlink()
        except Exception:
            pass
    else:
        raw_lp.replace(out_path)
    return out_path


def burn_top_subtitles(video_path: Path, text: str, out_path: Path) -> Path:
    """
    Đóng phụ đề chữ xanh cổ vịt (#0E6B75) viền trắng dày (8px) bo tròn nằm ở khoảng trống
    phía trên đầu Bác sĩ (y ~ 18% chiều cao khung hình 9:16), chia cụm từ tự nhiên theo thời lượng video.
    """
    from PIL import Image, ImageDraw, ImageFont

    probe_cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-show_entries", "format=duration",
        "-of", "json",
        str(video_path),
    ]
    probe_res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
    probe_json = json.loads(probe_res.stdout or "{}")
    streams = probe_json.get("streams") or [{}]
    W = int(streams[0].get("width") or 720)
    H = int(streams[0].get("height") or 1280)
    dur = float(
        streams[0].get("duration")
        or (probe_json.get("format") or {}).get("duration")
        or 5.0
    )

    clean_txt = " ".join((text or "").replace("\n", " ").split()).strip()
    if not clean_txt:
        if video_path.resolve() != out_path.resolve():
            out_path.write_bytes(video_path.read_bytes())
        return out_path

    words = clean_txt.split()
    phrases = []
    chunk = []
    for w in words:
        chunk.append(w)
        if len(chunk) >= 5 or w.endswith((",", ".", "!", "?", ";")):
            phrases.append(" ".join(chunk).strip(" ,.;"))
            chunk = []
    if chunk:
        phrases.append(" ".join(chunk).strip(" ,.;"))
    if not phrases:
        phrases = [clean_txt]

    font_candidates = [
        ROOT_DIR / "tools" / "video-studio" / "public" / "fonts" / "BeVietnamPro-ExtraBold.ttf",
        ROOT_DIR / "tools" / "video-studio" / "public" / "fonts" / "BeVietnamPro-Bold.ttf",
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ]
    font_path = None
    for fc in font_candidates:
        if fc.exists():
            font_path = str(fc)
            break
    font_size = max(28, int(W * 0.056))
    font = ImageFont.truetype(font_path, font_size) if font_path else ImageFont.load_default()

    overlay_dir = video_path.parent / "_sub_overlays"
    overlay_dir.mkdir(parents=True, exist_ok=True)

    total_words = sum(max(1, len(p.split())) for p in phrases)
    cur_t = 0.05
    usable_dur = max(1.0, dur - 0.15)
    inputs_cmd = ["-i", str(video_path)]
    filter_parts = []
    last_stream = "[0:v]"

    for idx, phrase in enumerate(phrases):
        w_count = max(1, len(phrase.split()))
        seg_dur = usable_dur * (w_count / total_words)
        start_t = round(cur_t, 2)
        end_t = round(min(dur - 0.05, cur_t + seg_dur), 2)
        cur_t = end_t

        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        p_words = phrase.split()
        lines = []
        cur_line = []
        for pw in p_words:
            test_line = " ".join(cur_line + [pw])
            bbox = draw.textbbox((0, 0), test_line, font=font, stroke_width=8)
            if (bbox[2] - bbox[0]) > int(W * 0.84) and cur_line:
                lines.append(" ".join(cur_line))
                cur_line = [pw]
            else:
                cur_line.append(pw)
        if cur_line:
            lines.append(" ".join(cur_line))

        line_h = int(font_size * 1.28)
        total_h = len(lines) * line_h
        start_y = int(H * 0.18) - (total_h // 2)

        for l_idx, line_str in enumerate(lines):
            bbox = draw.textbbox((0, 0), line_str, font=font, stroke_width=8)
            tw = bbox[2] - bbox[0]
            tx = (W - tw) // 2
            ty = start_y + l_idx * line_h
            draw.text(
                (tx, ty + 3),
                line_str,
                font=font,
                fill=(0, 0, 0, 90),
                stroke_width=10,
                stroke_fill=(0, 0, 0, 90),
            )
            draw.text(
                (tx, ty),
                line_str,
                font=font,
                fill=(14, 107, 117, 255),
                stroke_width=8,
                stroke_fill=(255, 255, 255, 255),
            )

        png_path = overlay_dir / f"sub_{idx:02d}.png"
        img.save(png_path)
        inputs_cmd.extend(["-i", str(png_path)])
        in_idx = idx + 1
        next_stream = f"[v{in_idx}]"
        filter_parts.append(
            f"{last_stream}[{in_idx}:v]overlay=0:0:enable='between(t,{start_t},{end_t})'{next_stream}"
        )
        last_stream = next_stream

    tmp_out = out_path.parent / f"_subbed_{out_path.name}"
    cmd = [
        "ffmpeg", "-y",
        *inputs_cmd,
        "-filter_complex", ";".join(filter_parts),
        "-map", last_stream,
        "-map", "0:a?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(tmp_out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    tmp_out.replace(out_path)
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Detached Replicate Doctor Talking Video Worker")
    parser.add_argument("--status", action="store_true", help="Kiểm tra tiến độ thực tế của job đang chạy")
    parser.add_argument("--spawn", action="store_true", help="Chạy ngầm hoàn toàn (Detached Process), trả ngay PID")
    parser.add_argument("--job-id", default="", help="Mã định danh job")
    parser.add_argument("--mode", choices=[
        "latentsync", "video-retalking", "live-portrait", "seedance-latentsync",
        "sadtalker", "sonic", "omni-human", "memo",
        "kling-v3-motion", "kling-v2.6-motion", "p-video-animate", "mimic-motion"
    ], default="sonic")
    parser.add_argument("--image", help="Đường dẫn ảnh tĩnh của Bác sĩ")
    parser.add_argument("--video", help="Đường dẫn video gốc hoặc video mẫu chuyển động của Bác sĩ")
    parser.add_argument("--audio", help="Đường dẫn file âm thanh MP3/WAV (nếu đã tạo sẵn)")
    parser.add_argument("--text", help="Kịch bản tiếng Việt để tự động tạo giọng đọc Vbee")
    parser.add_argument("--voice", default="hn_male_manhdung_news_48k-fhg", help="Mã giọng Vbee")
    parser.add_argument("--duration", type=int, default=10, help="Thời lượng video nền Seedance (5 hoặc 10 giây)")
    parser.add_argument("--top-sub", action="store_true", help="Đóng phụ đề chữ xanh cổ vịt viền trắng phía trên đầu Bác sĩ")
    parser.add_argument("--prompt", default="A professional Vietnamese doctor in a clinic coat sitting calmly on a sofa talking to the camera, natural subtle hand gestures and gentle head nods, steady camera.", help="Prompt tạo chuyển động cho Seedance")
    parser.add_argument("--out", help="Đường dẫn file MP4 đầu ra")
    parser.add_argument("--chat-id", default=OWNER_TELEGRAM_ID, help="Telegram chat_id nhận video khi hoàn tất")
    parser.add_argument("--caption", default="🎬 Video Bác sĩ tư vấn AI đã render hoàn tất!", help="Caption khi gửi Telegram")
    args = parser.parse_args()

    if args.status:
        st = check_job_status(args.job_id)
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return

    if not args.out:
        raise ValueError("Cần truyền --out khi khởi chạy tạo video")

    job_id = args.job_id or f"docvid_{int(time.time())}"
    job_dir = DEFAULT_LOG_DIR / job_id
    log_path = job_dir / "worker.log"
    status_path = job_dir / "status.json"

    if args.spawn:
        raw_args = list(sys.argv[1:])
        if "--job-id" not in raw_args:
            raw_args += ["--job-id", job_id]
        write_status(status_path, {
            "job_id": job_id,
            "status": "RUNNING",
            "step": "1_spawned",
            "mode": args.mode,
            "out": str(Path(args.out).resolve()),
            "log": str(log_path.resolve()),
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        pid = spawn_detached_worker(raw_args, log_path)
        write_status(status_path, {"pid": pid})
        print(json.dumps({
            "ok": True,
            "spawned": True,
            "job_id": job_id,
            "pid": pid,
            "status_file": str(status_path.resolve()),
            "log_file": str(log_path.resolve()),
        }, ensure_ascii=False))
        return

    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        _log_fh = open(log_path, "a", encoding="utf-8", buffering=1)
        sys.stdout = _log_fh
        sys.stderr = _log_fh

        token = load_env_key("REPLICATE_API_TOKEN")
        if not token:
            raise RuntimeError("Missing REPLICATE_API_TOKEN in .env")

        write_status(status_path, {"job_id": job_id, "status": "PROCESSING", "step": "1_init"})

        audio_file = Path(args.audio) if args.audio else None
        if not audio_file and args.text:
            write_status(status_path, {"status": "PROCESSING", "step": "2_vbee_tts", "step_detail": "Đang tổng hợp giọng đọc Vbee TTS"})
            audio_file = job_dir / "voiceover.mp3"
            print(f"[1/3] Đang tạo giọng đọc Vbee TTS...", flush=True)
            generate_vbee_voice(args.text, audio_file, args.voice)

        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        already_sent_tg = False
        need_post_sub = bool(args.top_sub and args.text)
        if args.mode == "seedance-latentsync":
            if not args.image or not audio_file:
                raise ValueError("Cần --image và (--audio hoặc --text) cho chế độ seedance-latentsync")
            seedance_dur = 5 if int(args.duration or 10) <= 5 else 10
            write_status(status_path, {"status": "PROCESSING", "step": "3_seedance_base_video"})
            print(f"[2/3] Đang tạo video nền {seedance_dur}s từ ảnh tĩnh qua ByteDance Seedance-1-Lite...", flush=True)
            base_url = run_replicate_prediction(
                REPLICATE_MODELS["seedance-1-lite"],
                {
                    "image": file_to_data_uri(args.image),
                    "prompt": args.prompt,
                    "duration": seedance_dur,
                    "resolution": "720p",
                    "camera_fixed": True,
                },
                token,
                status_path=status_path,
                step_label="seedance-1-lite",
            )
            video_input_for_latentsync = base_url
            try:
                base_vid = job_dir / f"seedance_base_{seedance_dur}s.mp4"
                req = urllib.request.Request(base_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    base_vid.write_bytes(resp.read())
                looped_vid = job_dir / "seedance_looped_full.mp4"
                loop_video_to_match_audio(base_vid, audio_file, looped_vid)
                video_input_for_latentsync = file_to_data_uri(str(looped_vid))
            except Exception as e:
                print(f"[Cloud Direct Chain] Tải trung gian replicate.delivery bị chặn bởi nhà mạng ({e}), truyền thẳng URL trên Cloud sang LatentSync...", flush=True)

            write_status(status_path, {"status": "PROCESSING", "step": "4_latentsync_lipsync"})
            print("[3/3] Đang nhép môi xuyên suốt qua ByteDance LatentSync...", flush=True)
            final_url = run_replicate_prediction(
                REPLICATE_MODELS["latentsync"],
                {
                    "video": video_input_for_latentsync,
                    "audio": file_to_data_uri(str(audio_file)),
                    "guidance_scale": 1.5,
                    "seed": 42,
                },
                token,
                status_path=status_path,
                step_label="latentsync",
            )
            already_sent_tg = download_file(
                final_url, str(out_path), caption=args.caption, chat_id=args.chat_id, silent_relay_only=need_post_sub
            )

        elif args.mode == "live-portrait":
            if not args.image or not args.video:
                raise ValueError("--image and --video required for live-portrait")
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["live-portrait"],
                {
                    "face_image": file_to_data_uri(args.image),
                    "driving_video": args.video if str(args.video).startswith("http") else file_to_data_uri(args.video),
                    "live_portrait_dsize": 512,
                    "live_portrait_scale": 2.3,
                    "live_portrait_stitching": True,
                    "live_portrait_relative": True,
                },
                token,
                status_path=status_path,
                step_label="live-portrait",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "latentsync":
            if not args.video or not audio_file:
                raise ValueError("--video and (--audio or --text) required for latentsync")
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["latentsync"],
                {
                    "video": args.video if str(args.video).startswith("http") else file_to_data_uri(args.video),
                    "audio": file_to_data_uri(str(audio_file)),
                    "guidance_scale": 1.5,
                    "seed": 42,
                },
                token,
                status_path=status_path,
                step_label="latentsync",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "video-retalking":
            if not args.video or not audio_file:
                raise ValueError("--video and (--audio or --text) required for video-retalking")
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["video-retalking"],
                {
                    "face": args.video if str(args.video).startswith("http") else file_to_data_uri(args.video),
                    "input_audio": file_to_data_uri(str(audio_file)),
                },
                token,
                status_path=status_path,
                step_label="video-retalking",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "sadtalker":
            if not args.image or not audio_file:
                raise ValueError("--image and (--audio or --text) required for sadtalker")
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["sadtalker"],
                {
                    "source_image": file_to_data_uri(args.image),
                    "driven_audio": file_to_data_uri(str(audio_file)),
                    "preprocess": "full",
                    "still_mode": False,
                    "use_enhancer": True,
                },
                token,
                status_path=status_path,
                step_label="sadtalker",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "sonic":
            if not args.image or not audio_file:
                raise ValueError("--image and (--audio or --text) required for sonic")
            write_status(status_path, {"status": "PROCESSING", "step": "3_sonic_single_stage"})
            print("[2/2] Đang chạy mô hình 1 bước nguyên khối Tencent Sonic (dynamic_scale=0.5 chống méo mặt)...", flush=True)
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["sonic"],
                {
                    "image": file_to_data_uri(args.image),
                    "audio": file_to_data_uri(str(audio_file)),
                    "dynamic_scale": 0.5,
                    "keep_resolution": True,
                    "inference_steps": 30,
                },
                token,
                status_path=status_path,
                step_label="sonic-antiwarp",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "omni-human":
            if not args.image or not audio_file:
                raise ValueError("--image and (--audio or --text) required for omni-human")
            write_status(status_path, {"status": "PROCESSING", "step": "3_omnihuman_single_stage"})
            print("[2/2] Đang chạy mô hình 1 bước nguyên khối ByteDance OmniHuman (Image + Audio -> Talking Video)...", flush=True)
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["omni-human"],
                {
                    "image": file_to_data_uri(args.image),
                    "audio": file_to_data_uri(str(audio_file)),
                },
                token,
                status_path=status_path,
                step_label="omni-human",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "memo":
            if not args.image or not audio_file:
                raise ValueError("--image and (--audio or --text) required for memo")
            write_status(status_path, {"status": "PROCESSING", "step": "3_memo_single_stage"})
            print("[2/2] Đang chạy mô hình 1 bước nguyên khối MEMO (Image + Audio -> Talking Video)...", flush=True)
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["memo"],
                {
                    "image": file_to_data_uri(args.image),
                    "audio": file_to_data_uri(str(audio_file)),
                    "resolution": 512,
                    "inference_steps": 20,
                },
                token,
                status_path=status_path,
                step_label="memo",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode in ("kling-v3-motion", "kling-v2.6-motion"):
            if not args.image or not args.video:
                raise ValueError(f"--image and --video required for {args.mode}")
            write_status(status_path, {"status": "PROCESSING", "step": f"3_{args.mode}"})
            print(f"[2/2] Đang chạy {args.mode} (Dance / Motion Control từ ảnh mẫu + video gốc)...", flush=True)
            out_url = run_replicate_prediction(
                REPLICATE_MODELS[args.mode],
                {
                    "image": file_to_data_uri(args.image),
                    "video": args.video if str(args.video).startswith("http") else file_to_data_uri(args.video),
                    "mode": "std",
                    "character_orientation": "video",
                    "keep_original_sound": True,
                    "prompt": args.prompt if args.prompt and "Vietnamese doctor" not in args.prompt else "",
                },
                token,
                status_path=status_path,
                step_label=args.mode,
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "p-video-animate":
            if not args.image or not args.video:
                raise ValueError("--image and --video required for p-video-animate")
            write_status(status_path, {"status": "PROCESSING", "step": "3_p_video_animate"})
            print("[2/2] Đang chạy PrunaAI p-video-animate (Dance / Motion + Audio Transfer)...", flush=True)
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["p-video-animate"],
                {
                    "image": file_to_data_uri(args.image),
                    "video": args.video if str(args.video).startswith("http") else file_to_data_uri(args.video),
                    "resolution": "720p",
                    "save_audio": True,
                },
                token,
                status_path=status_path,
                step_label="p-video-animate",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        elif args.mode == "mimic-motion":
            if not args.image or not args.video:
                raise ValueError("--image and --video required for mimic-motion")
            write_status(status_path, {"status": "PROCESSING", "step": "3_mimic_motion"})
            print("[2/2] Đang chạy MimicMotion (Pose-Guided Human Dance Video Generation)...", flush=True)
            out_url = run_replicate_prediction(
                REPLICATE_MODELS["mimic-motion"],
                {
                    "appearance_image": file_to_data_uri(args.image),
                    "motion_video": args.video if str(args.video).startswith("http") else file_to_data_uri(args.video),
                    "resolution": 576,
                    "chunk_size": 16,
                    "frames_overlap": 6,
                    "denoising_steps": 25,
                    "guidance_scale": 2.0,
                    "sample_stride": 2,
                    "output_frames_per_second": 15,
                    "checkpoint_version": "v1-1",
                },
                token,
                status_path=status_path,
                step_label="mimic-motion",
            )
            already_sent_tg = download_file(out_url, str(out_path), caption=args.caption, chat_id=args.chat_id)

        if need_post_sub and out_path.exists():
            write_status(status_path, {
                "status": "PROCESSING",
                "step": "4b_burn_top_subtitles",
                "step_detail": "Đang đóng phụ đề chữ xanh cổ vịt viền trắng phía trên đầu Bác sĩ",
            })
            print("[4/4] Đang đóng phụ đề chữ xanh cổ vịt viền trắng phía trên đầu Bác sĩ...", flush=True)
            burn_top_subtitles(out_path, args.text, out_path)

        write_status(status_path, {
            "status": "COMPLETED",
            "step": "5_done",
            "out": str(out_path.resolve()),
            "completed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        if args.chat_id and not already_sent_tg:
            notify_telegram_file(out_path, args.caption, args.chat_id)
        print(f"OK: {out_path}", flush=True)

    except Exception as e:
        write_status(status_path, {
            "status": "FAILED",
            "error": str(e),
            "failed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        print(f"ERROR: {e}", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
