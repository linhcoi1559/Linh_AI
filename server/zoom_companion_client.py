# -*- coding: utf-8 -*-
"""
NOVA AI - Zoom Companion Client for Personal Laptop / Host Machine.
Run this lightweight client directly on your laptop while attending Zoom.
It captures your microphone or stereo mix in real time, translates via NOVA AI,
and pushes subtitles directly into your Zoom meeting screen.

Usage:
  python server/zoom_companion_client.py --meeting-id 86222814111 --source-lang en --target-lang vi
"""

import sys
import time
import argparse
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from server.zoom_live_translator import get_active_translator, LANG_NAME_MAP


def run_interactive_client(meeting_id: str, source_lang: str = "auto", target_lang: str = "all", bilingual: bool = True):
    print("=" * 65)
    print("  NOVA AI - ZOOM LIVE TRILINGUAL SUBTITLE COMPANION (VI-EN-ZH)")
    print(f"  Meeting ID: {meeting_id}")
    print(f"  Mode: Tam ngữ song song 3 chiều (VI <-> EN <-> ZH)")
    print("=" * 65)

    translator = get_active_translator(
        meeting_id=meeting_id,
        source_lang=source_lang,
        target_lang=target_lang,
        bilingual=bilingual,
        trilingual=(target_lang in ("all", "trilingual", "multi"))
    )

    if not translator.caption_url:
        print("[!] Chưa có Caption URL. Vui lòng nhập link Caption Token từ Zoom Host:")
        url = input("Link Token (Copy API Token từ Zoom CC): ").strip()
        if url:
            translator.set_caption_url(url)
            translator._save_token(url)
        else:
            print("[X] Không có token, thoát.")
            return

    print("\n[+] Trạng thái: SẴN SÀNG KẾT NỐI VÀO PHÒNG ZOOM!")
    print("[*] Nhập câu hội thoại (Việt / Anh / Trung) và nhấn Enter để dịch 3 chiều & bắn phụ đề.")
    print("[*] Gõ 'exit' hoặc 'quit' để kết thúc và xuất biên bản Markdown.\n")

    try:
        while True:
            text = input("Nói / Nhập câu: ").strip()
            if not text:
                continue
            if text.lower() in ["exit", "quit", "q"]:
                break

            res = translator.push_subtitle(text)
            if res.get("success"):
                print(f"  -> Zoom SEQ #{res.get('seq')} (dịch {res.get('translate_ms')}ms / tổng {res.get('latency_ms')}ms):")
                if res.get("trilingual"):
                    print(f"     [VI] {res.get('vi')}")
                    print(f"     [EN] {res.get('en')}")
                    print(f"     [ZH] {res.get('zh')}\n")
                else:
                    print(f"     [Gốc]  {res.get('original')}")
                    print(f"     [Dịch] {res.get('translated')}\n")
            else:
                print(f"  [X] Thất bại: {res.get('error')}\n")

    except KeyboardInterrupt:
        pass

    out_file = translator.export_transcript()
    print("\n" + "=" * 65)
    print(f"[V] Đã lưu biên bản cuộc họp: {out_file}")
    print("=" * 65)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Zoom Subtitle Companion Client")
    parser.add_argument("--meeting-id", type=str, default="86222814111", help="Zoom Meeting ID")
    parser.add_argument("--source-lang", type=str, default="auto", help="Source language (default: auto)")
    parser.add_argument("--target-lang", type=str, default="all", help="Target language (default: all for VI+EN+ZH)")
    parser.add_argument("--single", action="store_true", help="Display only translated text (not original)")
    args = parser.parse_args()

    run_interactive_client(
        meeting_id=args.meeting_id,
        source_lang=args.source_lang,
        target_lang=args.target_lang,
        bilingual=not args.single
    )
