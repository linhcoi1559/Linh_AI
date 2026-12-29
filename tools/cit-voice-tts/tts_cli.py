#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI thong nhat cho CIT Voice Studio & VieNeu-TTS Dual-Adapter (Chuan ADR-0002 NOVA).
Ho tro:
1. Tong hop giong doc 48kHz WAV + xuat phu de .srt khop cau (--text / --text-file).
2. Long tieng bam sat file phu de .srt/.vtt co san (--srt-input).
3. Nhan ban giong Zero-shot 3-8s khong bi chan boi UI (--ref-audio, --ref-text).
4. Chuan hoa file bat ky ve WAV 48kHz 16-bit PCM (--normalize-input).
5. Tu dong don rac thu muc %LOCALAPPDATA%\\CitVoiceStudio\\history\\ (--cleanup-only).
"""

from __future__ import annotations

import argparse
import dataclasses
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from cleanup_history import cleanup_cit_history, get_default_history_dir  # type: ignore
from dual_adapter import (  # type: ignore
    DEFAULT_API_URL,
    CitVoiceDualAdapter,
    normalize_wav_48khz,
)


def check_environment_status(api_url: str = DEFAULT_API_URL) -> Dict[str, Any]:
    """Kiem tra trang thai ca 2 Adapter (Local API :8001 va Headless VieNeu-TTS)."""
    adapter = CitVoiceDualAdapter(mode="auto", api_url=api_url, auto_cleanup_history=False)
    api_health = adapter.api_adapter.health(timeout=1.5)
    vieneu_installed = importlib.util.find_spec("vieneu") is not None
    onnx_installed = importlib.util.find_spec("onnxruntime") is not None
    soundfile_installed = importlib.util.find_spec("soundfile") is not None
    model_dir = adapter.headless_adapter.model_dir
    hist_dir = get_default_history_dir()

    return {
        "local_api_url": api_url,
        "local_api_online": api_health is not None,
        "local_api_health": api_health,
        "headless_vieneu_installed": vieneu_installed,
        "onnxruntime_installed": onnx_installed,
        "soundfile_installed": soundfile_installed,
        "discovered_model_dir": str(model_dir) if model_dir else None,
        "history_dir": str(hist_dir),
        "history_dir_exists": hist_dir.exists(),
        "active_adapter_auto": "cit_local_api" if api_health is not None else "vieneu_headless",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="CIT Voice Studio & VieNeu-TTS Dual-Adapter CLI (WAV 48kHz + SRT Sync)."
    )
    parser.add_argument(
        "--mode",
        choices=["auto", "api", "headless"],
        default="auto",
        help="Che do chay: auto (uu tien API :8001 roi fallback Headless), api, hoac headless.",
    )
    parser.add_argument(
        "--api-url",
        type=str,
        default=DEFAULT_API_URL,
        help="URL Local API cua CIT Voice Studio (mac dinh: http://127.0.0.1:8001).",
    )
    parser.add_argument(
        "--text",
        type=str,
        default=None,
        help="Chuoi van ban can doc.",
    )
    parser.add_argument(
        "--text-file",
        type=str,
        default=None,
        help="Duong dan file van ban (.txt, .md) can doc.",
    )
    parser.add_argument(
        "--srt-input",
        type=str,
        default=None,
        help="Duong dan file phu de (.srt, .vtt) de long tieng khop timeline (SRT Dubbing).",
    )
    parser.add_argument(
        "--voice",
        type=str,
        default="Minh Đức",
        help="Ten hoac ID giong doc (mac dinh: 'Minh Đức').",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Toc do doc (0.5 - 2.0, mac dinh: 1.0).",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.7,
        help="Do bien thien giong doc (0.1 - 1.2, mac dinh: 0.7).",
    )
    parser.add_argument(
        "--ref-audio",
        type=str,
        default=None,
        help="Duong dan file giong mau 3-8s (.wav, .mp3) de nhan ban giong Zero-shot.",
    )
    parser.add_argument(
        "--ref-text",
        type=str,
        default=None,
        help="Noi dung van ban tuong ung voi file giong mau --ref-audio (tuy chon).",
    )
    parser.add_argument(
        "--out-audio",
        type=str,
        default=None,
        help="Duong dan xuat file audio WAV 48kHz.",
    )
    parser.add_argument(
        "--out-srt",
        type=str,
        default=None,
        help="Duong dan xuat file phu de .srt da dong bo.",
    )
    parser.add_argument(
        "--dict-path",
        type=str,
        default=None,
        help="Duong dan file JSON tu dien phat am tuy chinh.",
    )
    parser.add_argument(
        "--no-dict",
        action="store_true",
        help="Tat tu dien phat am.",
    )
    parser.add_argument(
        "--normalize-input",
        type=str,
        default=None,
        help="Chuan hoa 1 file audio bat ky ve WAV 48kHz 16-bit PCM (ket hop --out-audio).",
    )
    parser.add_argument(
        "--cleanup-only",
        action="store_true",
        help="Chi chay don dep thu muc history cua CIT Voice Studio va file tam.",
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=24.0,
        help="So gio giu file trong history khi don dep (mac dinh: 24.0).",
    )
    parser.add_argument(
        "--max-mb",
        type=float,
        default=2048.0,
        help="Dung luong toi da (MB) cua thu muc history (mac dinh: 2048.0).",
    )
    parser.add_argument(
        "--check-health",
        action="store_true",
        help="Kiem tra trang thai ket noi Local API :8001 va thu vien Headless VieNeu-TTS.",
    )
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="Liet ke danh sach giong doc tren Local API :8001.",
    )

    args = parser.parse_args(argv)

    if args.check_health:
        status = check_environment_status(api_url=args.api_url)
        print(json.dumps(status, ensure_ascii=False, indent=2))
        return 0

    if args.cleanup_only:
        res = cleanup_cit_history(
            max_age_hours=args.max_age_hours,
            max_total_mb=args.max_mb,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.normalize_input:
        norm_res = normalize_wav_48khz(
            input_audio_path=args.normalize_input,
            output_wav_path=args.out_audio,
        )
        print(json.dumps(norm_res, ensure_ascii=False, indent=2))
        return 0

    adapter = CitVoiceDualAdapter(
        mode=args.mode,
        api_url=args.api_url,
        dict_path=args.dict_path,
        use_pronunciation_dict=not args.no_dict,
    )

    if args.list_voices:
        voices = adapter.api_adapter.list_voices()
        print(json.dumps(voices, ensure_ascii=False, indent=2))
        return 0

    if not args.out_audio:
        parser.error("Can truyen --out-audio de chi dinh duong dan xuat file WAV 48kHz.")

    if args.srt_input:
        result = adapter.dub_from_srt(
            srt_input_path=args.srt_input,
            out_audio_path=args.out_audio,
            out_srt_path=args.out_srt,
            voice_id=args.voice,
            speed=args.speed,
            temperature=args.temperature,
            ref_audio=args.ref_audio,
            ref_text=args.ref_text,
        )
        print(json.dumps(dataclasses.asdict(result), ensure_ascii=False, indent=2))
        return 0

    text_content = args.text
    if args.text_file:
        text_path = Path(args.text_file).resolve()
        if not text_path.exists():
            parser.error(f"Khong tim thay file van ban: {text_path}")
        text_content = text_path.read_text(encoding="utf-8")

    if not text_content or not text_content.strip():
        parser.error("Can truyen --text, --text-file, hoac --srt-input.")

    result = adapter.synthesize(
        text=text_content,
        out_audio_path=args.out_audio,
        voice_id=args.voice,
        speed=args.speed,
        temperature=args.temperature,
        out_srt_path=args.out_srt,
        ref_audio=args.ref_audio,
        ref_text=args.ref_text,
    )
    print(json.dumps(dataclasses.asdict(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
