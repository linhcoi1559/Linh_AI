#!/usr/bin/env python3
"""
English Faceless Storytelling Video Builder (60fps, -14 LUFS)
- Reuses giaima_doc_short_builder FFmpeg 60fps pipeline, BGM ducking, SFX, and thumbnails.
- Uses English Neural voices via edge_tts (default: en-US-AndrewNeural).
- Supports both 16:9 YouTube long-form (1920x1080) and 9:16 Shorts/TikTok (1080x1920).
"""
from __future__ import annotations
from nova_video_motion import motion_builder, tts_provider

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import edge_tts

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import giaima_doc_short_builder as gds  # noqa: E402

ROOT = TOOLS_DIR.parent
DEFAULT_OUT_DIR = ROOT / "brains" / "Brain Default" / "english-story-preview"

EN_VOICE = "en-US-AndrewNeural"
EN_RATE = "+6%"
EN_FALLBACK_VOICE = "en-US-GuyNeural"


async def _gen_en_edge_line(text: str, out_mp3: Path, voice: str, rate: str) -> None:
    comm = edge_tts.Communicate(text, voice, rate=rate)
    await asyncio.wait_for(comm.save(str(out_mp3)), timeout=25)


def make_english_tts_fn(voice: str = EN_VOICE, rate: str = EN_RATE):
    def _tts(text: str, out_mp3: Path) -> None:
        last_err: Optional[Exception] = None
        for i in range(4):
            v = voice if i < 2 else EN_FALLBACK_VOICE
            try:
                asyncio.run(_gen_en_edge_line(text, out_mp3, v, rate))
                if out_mp3.exists() and out_mp3.stat().st_size > 500:
                    return
            except Exception as exc:
                last_err = exc
                time.sleep(1.5)
        raise RuntimeError(f"English Edge-TTS failed: {last_err}")

    return _tts


@motion_builder('english_story')
def build_english_story(
    spec: Dict[str, Any],
    mode: str = "long",
    out_dir: Path = DEFAULT_OUT_DIR,
) -> Path:
    voice = str(spec.get("voice") or EN_VOICE)
    rate = str(spec.get("rate") or EN_RATE)
    with tts_provider(make_english_tts_fn(voice=voice, rate=rate)):
        if mode == "short":
            return gds.build_doc_short(spec, out_dir=out_dir)
        out_mp4 = gds.build_doc_long(spec, out_dir=out_dir)
        # Replace Vietnamese chapter header with English if added
        meta_path = out_dir / f"{spec['slug']}.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            desc = str(meta.get("description") or "")
            if "\n\nMục lục:\n" in desc:
                meta["description"] = desc.replace("\n\nMục lục:\n", "\n\nChapters:\n")
                meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Build English 60fps storytelling video from JSON spec")
    parser.add_argument("--spec", required=True, help="Path to JSON spec")
    parser.add_argument("--mode", choices=["long", "short"], default="long")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out_mp4 = build_english_story(spec, mode=args.mode, out_dir=Path(args.out_dir))
    print(f"OK: {out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
