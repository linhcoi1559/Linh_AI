"""
Module ket noi Vbee AIVoice (Text-to-Speech) cho NOVA Recruitment Video.
- Goi API Vbee chuyen van ban tieng Viet thanh giong doc AI (MP3).
- Tu dong do thoi luong bang ffprobe va can chinh nhip do khop voi video 11.8 giay.
- Luu file am thanh chat luong cao phuc vu render video.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional
import httpx

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

VBEE_API_URL = "https://vbee.vn/api/v1/tts"
DEFAULT_VOICE = "hn_male_manhdung_news_48k-fhg"  # Manh Dung (Nam Ha Noi - Chuan TVC/Quang cao)
DEFAULT_SPEED = 1.05

# Tim file config theo thu tu uu tien
HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
CONFIG_PATHS = [
    SKILL_ROOT / "vbee_config.json",
    SKILL_ROOT.parent.parent / "server" / "vbee_config.json",
    HERE / "vbee_config.json"
]


def get_config_file() -> Path:
    for p in CONFIG_PATHS:
        if p.is_file():
            return p
    return CONFIG_PATHS[0]


def load_config() -> Dict[str, Any]:
    cfg_file = get_config_file()
    cfg = {
        "app_id": os.getenv("VBEE_APP_ID", ""),
        "token": os.getenv("VBEE_TOKEN", ""),
        "voice_code": os.getenv("VBEE_VOICE_CODE", DEFAULT_VOICE),
        "speed_rate": float(os.getenv("VBEE_SPEED_RATE", DEFAULT_SPEED)),
        "audio_type": "mp3"
    }
    if cfg_file.is_file():
        try:
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cfg.update({k: v for k, v in data.items() if v is not None})
        except Exception as e:
            print(f"[vbee_tts] Canh bao doc config: {e}", file=sys.stderr)
    return cfg


def save_config(data: Dict[str, Any]) -> bool:
    cfg_file = get_config_file()
    try:
        cfg = load_config()
        cfg.update(data)
        cfg_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[vbee_tts] Loi ghi config: {e}", file=sys.stderr)
        return False


def get_audio_duration(file_path: str | Path) -> float:
    """Do thoi luong file am thanh bang ffprobe (tinh bang giay)."""
    p = Path(file_path)
    if not p.is_file():
        return 0.0
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(p)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(res.stdout.strip())
    except Exception as e:
        print(f"[vbee_tts] Canh bao do duration: {e}", file=sys.stderr)
        return 0.0


def fit_audio_duration(input_path: str | Path, target_duration: float = 10.8, output_path: Optional[str | Path] = None) -> Path:
    """
    Neu audio dai hon 11.2s hoac ngan hon 9.0s, dung FFmpeg filter atempo
    de co/gian nhip doc tu nhien, vua khit khung thoi luong mong muon.
    """
    inp = Path(input_path).resolve()
    out = Path(output_path).resolve() if output_path else inp.with_name(f"{inp.stem}_fitted.mp3")
    dur = get_audio_duration(inp)
    if dur <= 0:
        return inp

    # Vung an toan cua video 11.8s la 9.5s den 11.2s (chua 0.6s - 1.0s cuoi cho End-Card)
    if 9.5 <= dur <= 11.2:
        return inp

    # Tinh ti le atempo can dieu chinh (gioi han 0.85x den 1.35x de giong khong bi meo)
    factor = dur / target_duration
    factor = max(0.85, min(1.35, factor))

    temp_out = inp.with_name(f"temp_{int(time.time())}.mp3")
    try:
        cmd = [
            "ffmpeg", "-y", "-i", str(inp),
            "-filter:a", f"atempo={factor:.3f}",
            "-vn", "-c:a", "libmp3lame", "-q:a", "2",
            str(temp_out)
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        if temp_out.is_file() and temp_out.stat().st_size > 0:
            if out == inp:
                inp.unlink(missing_ok=True)
                temp_out.rename(inp)
                return inp
            else:
                temp_out.rename(out)
                return out
    except Exception as e:
        print(f"[vbee_tts] Khong the fit duration qua ffmpeg: {e}", file=sys.stderr)
        if temp_out.is_file():
            temp_out.unlink(missing_ok=True)
    return inp


async def convert_text_to_speech(
    text: str,
    voice_code: Optional[str] = None,
    speed_rate: Optional[float] = None,
    output_path: Optional[str | Path] = None,
    auto_fit: bool = True
) -> Dict[str, Any]:
    """
    Chuyen doi van ban thanh giong doc qua Vbee AIVoice API.
    Tra ve: {"ok": bool, "file": Path, "duration": float, "error": str}
    """
    cfg = load_config()
    app_id = cfg.get("app_id") or ""
    token = cfg.get("token") or ""

    voice = voice_code or cfg.get("voice_code") or DEFAULT_VOICE
    speed = float(speed_rate if speed_rate is not None else cfg.get("speed_rate") or DEFAULT_SPEED)
    out_file = Path(output_path).resolve() if output_path else SKILL_ROOT / "renders" / "vbee_voice.mp3"
    out_file.parent.mkdir(parents=True, exist_ok=True)

    # Chuyen doi phien am chuan theo yeu cau thuong hieu Nova
    processed_text = str(text).strip()
    import re
    processed_text = re.sub(r'\bnova\s+media\b', 'Mai Bi Mê Đi A', processed_text, flags=re.IGNORECASE)
    processed_text = re.sub(r'\bnova\b', 'Mai Bi', processed_text, flags=re.IGNORECASE)
    processed_text = re.sub(r'\bdeadline\b', 'đét lai', processed_text, flags=re.IGNORECASE)
    processed_text = re.sub(r'\binbox\b', 'in bốc', processed_text, flags=re.IGNORECASE)

    if not app_id or not token:
        try:
            import edge_tts
            tts_voice = "vi-VN-NamMinhNeural"
            rate_pct = int((speed - 1.0) * 100) + 15
            rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
            communicate = edge_tts.Communicate(processed_text, tts_voice, rate=rate_str)
            await communicate.save(str(out_file))
            if auto_fit:
                fit_audio_duration(out_file, target_duration=10.8)
            dur = get_audio_duration(out_file)
            return {
                "ok": True,
                "file": out_file,
                "duration": dur,
                "error": ""
            }
        except Exception as e:
            return {
                "ok": False,
                "error": f"Chua cau hinh Vbee va loi fallback Edge-TTS: {e}",
                "file": None,
                "duration": 0.0
            }

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "Nova-AIVoice-Client/1.0"
    }

    payload = {
        "app_id": app_id,
        "input_text": processed_text,
        "voice_code": voice,
        "audio_type": "mp3",
        "speed_rate": speed,
        "callbackUrl": "https://vbee.vn/callback"
    }

    try:
        async with httpx.AsyncClient(timeout=45.0, trust_env=False) as client:
            # 1. Gui yeu cau tao giong
            resp = await client.post(VBEE_API_URL, headers=headers, json=payload)
            if resp.status_code not in (200, 201):
                return {
                    "ok": False,
                    "error": f"Vbee API bao loi ({resp.status_code}): {resp.text[:200]}",
                    "file": None,
                    "duration": 0.0
                }

            data = resp.json()

            # Boc request_id hoac link truc tiep
            audio_url = data.get("audio_link") or (data.get("result") or {}).get("audio_link")
            request_id = data.get("request_id") or (data.get("result") or {}).get("request_id")

            # 2. Neu can poll trang thai
            if not audio_url and request_id:
                poll_url = f"{VBEE_API_URL}/{request_id}"
                max_polls = 25
                for _ in range(max_polls):
                    await asyncio.sleep(1.2)
                    poll_resp = await client.get(poll_url, headers=headers)
                    if poll_resp.status_code == 200:
                        p_data = poll_resp.json()
                        res_obj = p_data.get("result") if isinstance(p_data.get("result"), dict) else p_data
                        gen_status = str(res_obj.get("status") or "").upper()
                        if gen_status in ("SUCCESS", "DONE", "COMPLETED"):
                            audio_url = res_obj.get("audio_link") or p_data.get("audio_link")
                            if audio_url:
                                break
                        elif gen_status in ("FAILED", "ERROR"):
                            return {
                                "ok": False,
                                "error": f"Vbee render audio that bai: {p_data}",
                                "file": None,
                                "duration": 0.0
                            }

            if not audio_url:
                return {
                    "ok": False,
                    "error": f"Vbee khong tra ve audio_link. Du lieu: {data}",
                    "file": None,
                    "duration": 0.0
                }

            # 3. Tai file MP3 ve
            dl_resp = await client.get(audio_url, follow_redirects=True)
            if dl_resp.status_code != 200:
                return {
                    "ok": False,
                    "error": f"Khong the tai audio tu link ({dl_resp.status_code}): {audio_url}",
                    "file": None,
                    "duration": 0.0
                }

            out_file.write_bytes(dl_resp.content)

            # 4. Do thoi luong & Auto-fit nhan tin
            orig_dur = get_audio_duration(out_file)
            final_file = out_file
            if auto_fit:
                final_file = fit_audio_duration(out_file, target_duration=10.8, output_path=out_file)

            final_dur = get_audio_duration(final_file)
            return {
                "ok": True,
                "file": str(final_file),
                "duration": final_dur,
                "original_duration": orig_dur,
                "voice_code": voice,
                "text": text
            }

    except Exception as e:
        return {
            "ok": False,
            "error": f"Ngoai le khi goi Vbee: {e}",
            "file": None,
            "duration": 0.0
        }


def main():
    parser = argparse.ArgumentParser(description="Vbee AIVoice TTS cho NOVA Recruitment Video")
    parser.add_argument("--text", type=str, help="Van ban can doc")
    parser.add_argument("--voice", type=str, default=None, help="Ma giong doc voice_code")
    parser.add_argument("--speed", type=float, default=None, help="Toc do doc (mac dinh 1.05)")
    parser.add_argument("--out", type=str, default=None, help="File MP3 dau ra")
    parser.add_argument("--test", action="store_true", help="Kiem tra ket noi Vbee API")
    args = parser.parse_args()

    if args.test:
        cfg = load_config()
        if not cfg.get("app_id") or not cfg.get("token"):
            print("❌ CHUA CAU HINH: Vui long cap nhat app_id va token trong vbee_config.json")
            sys.exit(1)
        print(f"🔄 Dang kiem tra ket noi Vbee voi App ID: {cfg['app_id']}...")
        test_txt = "Xin chào, đây là kiểm tra kết nối giọng đọc Vbee cho Nova."
        res = asyncio.run(convert_text_to_speech(test_txt, output_path="test_vbee.mp3"))
        if res.get("ok"):
            print(f"✅ KET NOI THANH CONG! File luu tai: {res['file']} (Thoi luong: {res['duration']:.2f}s)")
            sys.exit(0)
        else:
            print(f"❌ KET NOI THAT BAI: {res.get('error')}")
            sys.exit(1)

    if not args.text:
        parser.print_help()
        sys.exit(0)

    res = asyncio.run(convert_text_to_speech(args.text, voice_code=args.voice, speed_rate=args.speed, output_path=args.out))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
