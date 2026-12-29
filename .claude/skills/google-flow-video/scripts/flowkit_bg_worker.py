#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nova — Detached Background Worker for Google Flow AI Video (FlowKit)
=========================================================================
Giải phóng luồng hội thoại chính khỏi thời gian chờ 15–20 phút của Google Flow:
  - AI chính viết kịch bản & Master Prompt 18 bước tự do 100% (PATCH vào DB FlowKit).
  - Sau đó AI gọi `flowkit_bg_worker.py --spawn ...` -> trả kết quả PID trong < 0.5 giây.
  - Tiến trình ngầm (`DETACHED_PROCESS | BELOW_NORMAL_PRIORITY_CLASS`) tự động:
      1. Chờ cooldown của Google Flow (`wait_for_flow_cooldown`).
      2. Chạy tuần tự từng cảnh (`1 request at a time` chống `PUBLIC_ERROR_UNUSUAL_ACTIVITY`).
      3. Watchdog tự động xử lý nếu cảnh bị treo hậu kiểm `as29s` quá 100s và thử lại tối đa 3 lần.
      4. Tự động xuất Review Contact Sheets (`/review-sheets`) và nối file `.mp4` (`/concat`).
      5. Tự động gửi ảnh Storyboard / Video `.mp4` hoàn chỉnh về Telegram cho người dùng.
"""

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = SKILL_DIR.parent.parent.parent
FLOWKIT_DIR = WORKSPACE_ROOT / "tools" / "flowkit"
OUTPUT_DIR = FLOWKIT_DIR / "output"
BASE_URL = os.environ.get("FLOWKIT_BASE_URL", "http://127.0.0.1:8100")


def spawn_detached_worker(args_list: list[str], log_path: pathlib.Path) -> int:
    """Khởi chạy bản sao worker ở chế độ ngầm hoàn toàn (Detached + Below Normal Priority).
    Cắt đứt 100% Pipe Handle (DEVNULL + close_fds=True) để giải phóng khung chat ngay sau 0.1s.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-X", "utf8", str(pathlib.Path(__file__).resolve())] + [
        a for a in args_list if a != "--spawn"
    ]
    creationflags = 0
    if os.name == "nt":
        DETACHED_PROCESS = 0x00000008
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
        creationflags = (
            DETACHED_PROCESS
            | CREATE_NEW_PROCESS_GROUP
            | BELOW_NORMAL_PRIORITY_CLASS
        )

    proc = subprocess.Popen(
        cmd,
        cwd=str(FLOWKIT_DIR if FLOWKIT_DIR.exists() else WORKSPACE_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True,
        start_new_session=(os.name != "nt"),
    )
    return proc.pid


def api_call(method: str, path: str, payload: dict | None = None, timeout: int = 180):
    data = (
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if payload is not None
        else None
    )
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_for_flow_cooldown():
    while True:
        try:
            st = api_call("GET", "/api/flow/status", timeout=20)
            gt = st.get("generation_throttle") or {}
            rem = float(gt.get("cooldown_remaining_s") or 0.0)
            if not gt.get("cooldown_active") and rem <= 0:
                break
            wait_s = max(5, int(rem) + 3)
            print(
                f"  [Cooldown] Đang chờ Google Flow xả hạn mức ({wait_s}s)...",
                flush=True,
            )
            time.sleep(wait_s)
        except Exception as e:
            print(f"  [Cooldown Check Warning] {e}", flush=True)
            time.sleep(5)
            break


def restart_flowkit_if_stuck(rid: str):
    print(
        f"  [Watchdog] Request {rid[:8]} vượt quá ngưỡng 105s (nghi hậu kiểm as29s). Đánh dấu FAILED và khởi động lại FlowKit...",
        flush=True,
    )
    try:
        api_call(
            "PATCH",
            f"/api/requests/{rid}",
            {"status": "FAILED", "error_message": "Watchdog timeout (as29s post-filter)"},
            timeout=15,
        )
    except Exception:
        pass
    start_ps1 = FLOWKIT_DIR / "start-flowkit.ps1"
    if start_ps1.exists():
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(start_ps1),
            ],
            check=False,
        )
        time.sleep(5)


def write_status(status_path: pathlib.Path, data: dict):
    status_path.parent.mkdir(parents=True, exist_ok=True)
    status_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def notify_telegram_file(file_path: pathlib.Path, caption: str, chat_id: str | None = None):
    if not file_path.exists():
        return False
    payload = {"file_path": str(file_path.resolve()), "caption": caption}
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
            with urllib.request.urlopen(req, timeout=45) as resp:
                if resp.status == 200:
                    print(f"[Telegram] Đã gửi file qua cổng {port}: {file_path}", flush=True)
                    return True
        except Exception:
            continue
    return False


def resolve_scenes(project_id: str, video_id: str, scenes_filter: list[int] | None):
    """Lấy danh sách `(display_order_1based, scene_id)` từ FlowKit API."""
    scenes_data = api_call("GET", f"/api/scenes?video_id={video_id}")
    if isinstance(scenes_data, dict) and "scenes" in scenes_data:
        scenes_data = scenes_data["scenes"]
    scenes_sorted = sorted(scenes_data, key=lambda x: int(x.get("display_order", 0)))
    result = []
    for idx, sc in enumerate(scenes_sorted, start=1):
        order_num = int(sc.get("display_order", idx - 1)) + 1
        if scenes_filter and order_num not in scenes_filter and idx not in scenes_filter:
            continue
        result.append((order_num, sc["id"]))
    return result


def run_images_phase(
    project_id: str,
    video_id: str,
    scenes: list[tuple[int, str]],
    orientation: str,
    force_regenerate: bool,
    status_path: pathlib.Path,
    status_obj: dict,
):
    img_status_key = (
        "vertical_image_status"
        if orientation.upper() == "VERTICAL"
        else "horizontal_image_status"
    )
    img_media_key = (
        "vertical_image_media_id"
        if orientation.upper() == "VERTICAL"
        else "horizontal_image_media_id"
    )

    for order, sid in scenes:
        sc_info = api_call("GET", f"/api/scenes/{sid}")
        if (
            not force_regenerate
            and sc_info.get(img_status_key) == "COMPLETED"
            and sc_info.get(img_media_key)
        ):
            print(
                f"[Scene {order}] Ảnh đã COMPLETED ({sc_info[img_media_key][:8]}), bỏ qua.",
                flush=True,
            )
            continue

        req_type = (
            "REGENERATE_IMAGE"
            if sc_info.get(img_media_key) or force_regenerate
            else "GENERATE_IMAGE"
        )
        for attempt in range(1, 4):
            wait_for_flow_cooldown()
            r_img = api_call(
                "POST",
                "/api/requests/batch",
                {
                    "requests": [
                        {
                            "type": req_type,
                            "project_id": project_id,
                            "video_id": video_id,
                            "scene_id": sid,
                            "orientation": orientation.upper(),
                        }
                    ]
                },
            )[0]
            rid = r_img["id"]
            status_obj["current_step"] = f"Scene {order} Image (attempt {attempt})"
            write_status(status_path, status_obj)
            print(
                f"[Scene {order}] Đã xếp hàng {req_type} (lần {attempt}, req={rid[:8]})...",
                flush=True,
            )
            status = "PENDING"
            for _ in range(40):
                time.sleep(3)
                reqs = api_call("GET", f"/api/requests?video_id={video_id}")
                cur = next((x for x in reqs if x["id"] == rid), None)
                if not cur:
                    continue
                status = cur["status"]
                if status in ("COMPLETED", "FAILED"):
                    print(
                        f"  -> [Scene {order}] Ảnh {status} media={cur.get('media_id')} err={cur.get('error_message')}",
                        flush=True,
                    )
                    break
            if status == "COMPLETED":
                time.sleep(10)
                break
            else:
                req_type = "REGENERATE_IMAGE"
                time.sleep(15)


def run_videos_phase(
    project_id: str,
    video_id: str,
    scenes: list[tuple[int, str]],
    orientation: str,
    force_regenerate: bool,
    status_path: pathlib.Path,
    status_obj: dict,
):
    vid_status_key = (
        "vertical_video_status"
        if orientation.upper() == "VERTICAL"
        else "horizontal_video_status"
    )
    vid_media_key = (
        "vertical_video_media_id"
        if orientation.upper() == "VERTICAL"
        else "horizontal_video_media_id"
    )

    for order, sid in scenes:
        sc_info = api_call("GET", f"/api/scenes/{sid}")
        if (
            not force_regenerate
            and sc_info.get(vid_status_key) == "COMPLETED"
            and sc_info.get(vid_media_key)
        ):
            print(
                f"[Scene {order}] Video đã COMPLETED ({sc_info[vid_media_key][:8]}), bỏ qua.",
                flush=True,
            )
            continue

        for attempt in range(1, 4):
            wait_for_flow_cooldown()
            req_type = (
                "GENERATE_VIDEO"
                if (attempt == 1 and not sc_info.get(vid_media_key) and not force_regenerate)
                else "REGENERATE_VIDEO"
            )
            r_vid = api_call(
                "POST",
                "/api/requests/batch",
                {
                    "requests": [
                        {
                            "type": req_type,
                            "project_id": project_id,
                            "video_id": video_id,
                            "scene_id": sid,
                            "orientation": orientation.upper(),
                        }
                    ]
                },
            )[0]
            rid = r_vid["id"]
            status_obj["current_step"] = f"Scene {order} Video (attempt {attempt})"
            write_status(status_path, status_obj)
            print(
                f"[Scene {order}] Đã xếp hàng {req_type} (lần {attempt}, req={rid[:8]})...",
                flush=True,
            )
            status = "PENDING"
            for step in range(26):  # 26 * 4s = 104s watchdog
                time.sleep(4)
                reqs = api_call("GET", f"/api/requests?video_id={video_id}")
                cur = next((x for x in reqs if x["id"] == rid), None)
                if not cur:
                    continue
                status = cur["status"]
                if step % 4 == 0 or status in ("COMPLETED", "FAILED"):
                    print(
                        f"  -> [Scene {order} Video {(step+1)*4}s] status={status} media={cur.get('media_id')} err={cur.get('error_message')}",
                        flush=True,
                    )
                if status in ("COMPLETED", "FAILED"):
                    break
            else:
                restart_flowkit_if_stuck(rid)
                status = "FAILED"

            if status == "COMPLETED":
                time.sleep(12)
                break
            else:
                time.sleep(15)


def main():
    parser = argparse.ArgumentParser(
        description="Detached Background Worker for Google Flow AI Video (FlowKit)"
    )
    parser.add_argument(
        "--spawn",
        action="store_true",
        help="Tách tiến trình chạy ngầm và trả về PID ngay lập tức (<0.5s)",
    )
    parser.add_argument("--project-id", type=str, default=None, help="FlowKit Project ID")
    parser.add_argument("--video-id", type=str, default=None, help="FlowKit Video ID")
    parser.add_argument(
        "--meta-file",
        type=str,
        default=None,
        help="File JSON chứa project_id, video_id, scenes (ví dụ ep2_meta.json)",
    )
    parser.add_argument(
        "--scripts",
        nargs="+",
        default=None,
        help="Hoặc chạy danh sách script Python tùy biến tuần tự trong nền",
    )
    parser.add_argument(
        "--mode",
        choices=["images", "videos", "full"],
        default="full",
        help="Chế độ chạy: chỉ tạo ảnh (images), chỉ render video (videos), hoặc trọn gói (full)",
    )
    parser.add_argument(
        "--scenes",
        type=str,
        default=None,
        help="Danh sách số thứ tự cảnh cần chạy, cách nhau dấu phẩy (VD: 1,2,5). Bỏ trống = tất cả cảnh",
    )
    parser.add_argument(
        "--orientation",
        type=str,
        default="VERTICAL",
        help="VERTICAL (9:16) hoặc HORIZONTAL (16:9)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bắt buộc tạo lại (REGENERATE) kể cả khi cảnh đã COMPLETED",
    )
    parser.add_argument(
        "--output-video",
        type=str,
        default=None,
        help="Đường dẫn hoặc tên file MP4 đầu ra sau khi concat",
    )
    parser.add_argument(
        "--chat-id",
        type=str,
        default=None,
        help="Telegram Chat ID để gửi video hoàn chỉnh",
    )
    parser.add_argument(
        "--caption",
        type=str,
        default="🎬 Video Google Flow 3D đã render hoàn tất trong tiến trình ngầm!",
        help="Chú thích khi gửi Telegram",
    )
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    log_path = OUTPUT_DIR / "flowkit_bg_worker.log"
    status_path = OUTPUT_DIR / "flowkit_bg_worker_status.json"

    if args.spawn:
        pid = spawn_detached_worker(sys.argv[1:], log_path)
        write_status(
            status_path,
            {
                "status": "running",
                "pid": pid,
                "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "mode": args.mode,
                "log_path": str(log_path),
            },
        )
        print(
            json.dumps(
                {
                    "ok": True,
                    "message": "Đã tách tiến trình Google Flow (FlowKit) chạy ngầm thành công.",
                    "pid": pid,
                    "log_path": str(log_path),
                    "status_path": str(status_path),
                },
                ensure_ascii=False,
            )
        )
        return

    start_ts = time.time()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    _log_fh = open(log_path, "a", encoding="utf-8", buffering=1)
    sys.stdout = _log_fh
    sys.stderr = _log_fh

    status_obj = {
        "status": "running",
        "pid": os.getpid(),
        "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mode": args.mode,
        "current_step": "initializing",
    }
    write_status(status_path, status_obj)

    try:
        # Hỗ trợ chạy script tùy biến nếu AI truyền --scripts
        if args.scripts:
            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            for idx, sp in enumerate(args.scripts, start=1):
                script_file = pathlib.Path(sp).resolve()
                status_obj["current_step"] = f"[{idx}/{len(args.scripts)}] {script_file.name}"
                write_status(status_path, status_obj)
                print(f"\n>>> Running custom FlowKit script: {script_file}", flush=True)
                res = subprocess.run(
                    [sys.executable, "-X", "utf8", str(script_file)],
                    cwd=str(script_file.parent),
                    env=env,
                )
                if res.returncode != 0:
                    raise RuntimeError(f"Script {script_file.name} exited with {res.returncode}")
        else:
            project_id = args.project_id
            video_id = args.video_id
            scenes = None

            if args.meta_file:
                meta = json.loads(
                    pathlib.Path(args.meta_file).read_text(encoding="utf-8")
                )
                project_id = project_id or meta.get("project_id")
                video_id = video_id or meta.get("video_id")
                if "scenes" in meta and not args.scenes:
                    scenes = [(int(o), s) for o, s in meta["scenes"]]

            if not project_id or not video_id:
                raise ValueError(
                    "Cần truyền --project-id và --video-id hoặc --meta-file (hoặc --scripts)."
                )

            scenes_filter = (
                [int(x.strip()) for x in args.scenes.split(",") if x.strip()]
                if args.scenes
                else None
            )
            if scenes is None:
                scenes = resolve_scenes(project_id, video_id, scenes_filter)
            elif scenes_filter:
                scenes = [(o, s) for o, s in scenes if o in scenes_filter]

            print(
                f"=== BẮT ĐẦU FLOWKIT BACKGROUND WORKER (PID {os.getpid()}) | mode={args.mode} | scenes={[o for o, _ in scenes]} ===",
                flush=True,
            )

            if args.mode in ("images", "full"):
                run_images_phase(
                    project_id,
                    video_id,
                    scenes,
                    args.orientation,
                    args.force,
                    status_path,
                    status_obj,
                )

            if args.mode in ("videos", "full"):
                run_videos_phase(
                    project_id,
                    video_id,
                    scenes,
                    args.orientation,
                    args.force,
                    status_path,
                    status_obj,
                )

                # Xuất contact-sheet kiểm tra & nối video hoàn chỉnh
                status_obj["current_step"] = "Generating review contact sheets"
                write_status(status_path, status_obj)
                try:
                    rev = api_call(
                        "POST",
                        f"/api/videos/{video_id}/review-sheets",
                        {"orientation": args.orientation.upper()},
                    )
                    print(
                        f"Đã tạo Review Contact Sheets cho {len(rev.get('scenes', []))} cảnh.",
                        flush=True,
                    )
                except Exception as e:
                    print(f"[Warning] Không tạo được review-sheets: {e}", flush=True)

                out_name = (
                    pathlib.Path(args.output_video).name
                    if args.output_video
                    else f"flow_video_{video_id[:8]}.mp4"
                )
                status_obj["current_step"] = f"Concatenating {out_name}"
                write_status(status_path, status_obj)
                concat_res = api_call(
                    "POST",
                    f"/api/videos/{video_id}/concat",
                    {
                        "orientation": args.orientation.upper(),
                        "output_filename": out_name,
                    },
                )
                final_mp4_str = concat_res.get("output_path")
                if final_mp4_str:
                    final_mp4 = pathlib.Path(final_mp4_str)
                    if args.output_video:
                        dest = pathlib.Path(args.output_video)
                        if dest.is_absolute() and dest.resolve() != final_mp4.resolve():
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(final_mp4, dest)
                            final_mp4 = dest
                    status_obj["output_video"] = str(final_mp4)
                    notify_telegram_file(final_mp4, args.caption, args.chat_id)

        elapsed = round(time.time() - start_ts, 1)
        status_obj.update(
            {
                "status": "completed",
                "elapsed_seconds": elapsed,
                "completed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        write_status(status_path, status_obj)
        print(f"=== HOÀN TẤT FLOWKIT WORKER SAU {elapsed} GIÂY ===", flush=True)
    except Exception as e:
        elapsed = round(time.time() - start_ts, 1)
        status_obj.update(
            {
                "status": "failed",
                "error": str(e),
                "elapsed_seconds": elapsed,
                "failed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        write_status(status_path, status_obj)
        print(f"=== LỖI FLOWKIT WORKER: {e} ===", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
