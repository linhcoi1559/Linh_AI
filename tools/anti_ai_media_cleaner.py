#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NOVA Anti-AI Media Cleaner CLI & Batch Processing Tool
Công cụ dòng lệnh khử nhãn AI hàng loạt cho Ảnh và Video của Nova.
"""

import os
import sys
import json
import argparse
import subprocess
from pathlib import Path
from typing import Dict, Any

# Thêm đường dẫn server để import anti_ai_cleaner
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server.anti_ai_cleaner import clean_image_anti_ai, CAMERA_PROFILES


def detect_video_watermarks_and_banners(video_path: str) -> Dict[str, Any]:
    """
    Thăm dò video để tự động phát hiện:
    1. Dải banner / header / footer tĩnh ở mép trên và mép dưới (bằng thuật toán motion differential).
    2. Viền đen tĩnh (letterbox / pillarbox).
    3. Logo tĩnh ở các góc màn hình (Corner Logo).
    Trả về Dict chứa bộ lọc FFmpeg crop tối ưu.
    """
    v_path = Path(video_path)
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,width,height:format=duration",
        "-of", "json", str(v_path)
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        data = json.loads(res.stdout or "{}")
    except Exception:
        return {"crop_filter": "", "cleaned": False}

    w, h, dur = 0, 0, 0.0
    for st in data.get("streams", []):
        if st.get("codec_type") == "video" and st.get("width") and st.get("height"):
            w, h = int(st["width"]), int(st["height"])
            break
    dur = float((data.get("format") or {}).get("duration") or 0.0)
    if w <= 0 or h <= 0:
        return {"crop_filter": "", "cleaned": False}

    probes = []
    frames = []
    if dur < 2.0:
        timestamps = [dur * 0.2, dur * 0.5, dur * 0.8]
    else:
        timestamps = [0.8, 2.2, min(dur - 0.5, 3.8), min(dur - 0.2, 5.2)]

    pid = os.getpid()
    try:
        from PIL import Image
        import numpy as np

        for idx, ts in enumerate(timestamps):
            p = v_path.parent / f"_tmp_probe_{idx}_{pid}.jpg"
            probes.append(p)
            subprocess.run(
                ["ffmpeg", "-y", "-ss", str(ts), "-i", str(v_path), "-frames:v", "1", "-q:v", "3", str(p)],
                capture_output=True, timeout=12
            )
            if p.exists():
                with Image.open(p) as im:
                    frames.append(np.array(im.convert("RGB"), dtype=np.float32))

        if len(frames) < 2:
            return {"crop_filter": "", "cleaned": False}

        diffs = [np.abs(frames[i] - frames[i + 1]).mean(axis=2) for i in range(len(frames) - 1)]
        max_diff = np.max(diffs, axis=0)  # ma trận (h, w)
        row_motion = (max_diff > 8.0).mean(axis=1)

        # 1. Phát hiện banner tĩnh mép trên
        top_static = 0
        for y in range(int(h * 0.28)):
            if row_motion[y] < 0.04:
                top_static = y + 1
            else:
                break
        if top_static < int(h * 0.03):
            top_static = 0

        # 2. Phát hiện banner tĩnh mép dưới
        bot_static = h
        for y in range(h - 1, int(h * 0.72), -1):
            if row_motion[y] < 0.04:
                bot_static = y
            else:
                break
        if (h - bot_static) < int(h * 0.03):
            bot_static = h

        # 3. Nếu phát hiện banner trên/dưới
        if (bot_static - top_static) >= int(h * 0.50) and (top_static > 0 or bot_static < h):
            crop_w = w - (w % 2)
            crop_h = (bot_static - top_static) - ((bot_static - top_static) % 2)
            crop_filter = f"crop={crop_w}:{crop_h}:0:{top_static}"
            return {
                "cleaned": True,
                "type": "banner",
                "top_crop": top_static,
                "bottom_crop": h - bot_static,
                "crop_filter": crop_filter
            }

        # 4. Kiểm tra Corner Logo (nếu không có banner mép ngang nhưng có logo tĩnh ở góc)
        avg_motion = float(np.mean(max_diff))
        if avg_motion > 10.0:
            corners = [
                ("top_left", max_diff[:int(h * 0.14), :int(w * 0.25)]),
                ("top_right", max_diff[:int(h * 0.14), int(w * 0.75):]),
                ("bot_right", max_diff[int(h * 0.86):, int(w * 0.75):]),
            ]
            has_corner_logo = False
            for _, c_arr in corners:
                if c_arr.size > 0:
                    static_pts = int(np.sum(c_arr < 4.5))
                    if static_pts >= 400 and (static_pts / c_arr.size) > 0.12:
                        has_corner_logo = True
                        break

            if has_corner_logo:
                return {
                    "cleaned": True,
                    "type": "corner_logo",
                    "crop_filter": "crop=in_w*0.93:in_h*0.93:in_w*0.035:in_h*0.035,scale=in_w:in_h"
                }

        return {"crop_filter": "", "cleaned": False}
    except Exception:
        return {"crop_filter": "", "cleaned": False}
    finally:
        for p in probes:
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass


def clean_video_anti_ai(input_path: str, output_path: str = None, remove_watermark: bool = True) -> str:
    """
    Khử nhãn AI cho Video bằng cách xóa sạch siêu dữ liệu container,
    tự động phát hiện và gọt sạch banner/watermark/logo tĩnh (nếu remove_watermark=True),
    tái nén vi lượng với FFmpeg và nạp handler của Apple QuickTime.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Không tìm thấy video: {input_path}")

    if output_path is None:
        base, ext = os.path.splitext(input_path)
        output_path = f"{base}_clean.mp4"

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    vf_filters = []
    if remove_watermark:
        wm_res = detect_video_watermarks_and_banners(input_path)
        if wm_res.get("cleaned") and wm_res.get("crop_filter"):
            vf_filters.append(wm_res["crop_filter"])

    vf_filters.append("noise=c0s=1:c0f=u")
    vf_str = ",".join(vf_filters)

    # Lệnh FFmpeg: xóa metadata, tái mã hóa CRF 18 (chuẩn mắt nhìn không suy giảm chất lượng),
    # bơm vi nhiễu nhẹ và ngụy trang Apple Video Media Handler
    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-map_metadata", "-1",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-vf", vf_str,
        "-c:a", "aac",
        "-b:a", "192k",
        "-metadata:s:v", "handler_name=Apple Video Media Handler",
        "-metadata", "encoder=",
        output_path
    ]

    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Lỗi khi xử lý video: {res.stderr[:300]}")

    return output_path

def process_file_or_dir(target_path: str, output_dir: str = None, profile: str = "iphone_15_pro_max", scale: float = 1.0):
    target = Path(target_path)
    if not target.exists():
        print(f"Lỗi: Không tìm thấy đường dẫn {target_path}")
        return

    img_exts = {".jpg", ".jpeg", ".png", ".webp"}
    vid_exts = {".mp4", ".mov", ".mkv"}

    files_to_process = []
    if target.is_file():
        files_to_process.append(target)
    else:
        for f in target.iterdir():
            if f.suffix.lower() in img_exts or f.suffix.lower() in vid_exts:
                files_to_process.append(f)

    print(f"Bắt đầu xử lý {len(files_to_process)} tệp phương tiện...")
    success_count = 0

    for f in files_to_process:
        ext = f.suffix.lower()
        clean_ext = ".jpg" if ext in img_exts else ".mp4"
        if output_dir:
            out_file = str(Path(output_dir) / f"{f.stem}_clean{clean_ext}")
        else:
            out_file = str(f.parent / f"{f.stem}_clean{clean_ext}")

        try:
            if ext in img_exts:
                res = clean_image_anti_ai(str(f), out_file, profile_name=profile, upscale=scale)
                print(f"[OK] Đã khử nhãn AI cho ảnh: {f.name} -> {Path(res).name}")
            elif ext in vid_exts:
                res = clean_video_anti_ai(str(f), out_file)
                print(f"[OK] Đã khử nhãn AI cho video: {f.name} -> {Path(res).name}")
            success_count += 1
        except Exception as e:
            print(f"[LỖI] Xử lý {f.name} thất bại: {e}")

    print(f"\nHoàn tất! Đã xử lý thành công {success_count}/{len(files_to_process)} tệp.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NOVA Anti-AI Media Cleaner")
    parser.add_argument("input", help="Đường dẫn tệp hoặc thư mục cần xử lý")
    parser.add_argument("--out", "-o", help="Thư mục đầu ra", default=None)
    parser.add_argument("--profile", "-p", choices=list(CAMERA_PROFILES.keys()), default="iphone_15_pro_max", help="Hồ sơ EXIF camera")
    parser.add_argument("--scale", "-s", type=float, default=1.0, help="Hệ số tăng độ phân giải (upscale)")

    args = parser.parse_args()
    process_file_or_dir(args.input, args.out, args.profile, args.scale)
