#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests cho goi Dual-Adapter CIT Voice Studio & VieNeu-TTS (tools/cit-voice-tts).
"""

from __future__ import annotations

import array
import math
import tempfile
import unittest
from pathlib import Path

from cleanup_history import cleanup_cit_history
from dual_adapter import (
    CitStudioLocalApiAdapter,
    CitVoiceDualAdapter,
    SrtCue,
    apply_pronunciation_dict,
    clean_subtitle_display_text,
    format_cues_to_srt,
    join_chunks_with_natural_pauses,
    lay_cues_on_timeline,
    load_pronunciation_dict,
    normalize_wav_48khz,
    parse_srt_content,
    split_sentences_quote_aware,
    write_wav_48khz,
)


class TestCitVoiceDualAdapter(unittest.TestCase):
    def test_pronunciation_dict(self) -> None:
        pron_dict = load_pronunciation_dict()
        self.assertIn("Nova", pron_dict)
        spoken = apply_pronunciation_dict("Giải pháp AI và SaaS B2B của Nova.", pron_dict)
        self.assertIn("Em Oai Bi Mê Đi A", spoken)
        self.assertIn("ây ai", spoken)
        self.assertIn("bi tu bi", spoken)

    def test_quote_aware_sentence_splitting_and_pause_tags(self) -> None:
        raw = 'Chuyên gia nhận định: "AI sẽ thay đổi hoàn toàn B2B!" [nghỉ 600ms] [cười] Câu thứ hai tiếp nối.'
        pairs = split_sentences_quote_aware(raw, max_chars=240)
        self.assertEqual(len(pairs), 2)
        self.assertAlmostEqual(pairs[0][1], 0.6, places=2)
        clean_sub = clean_subtitle_display_text(pairs[1][0])
        self.assertEqual(clean_sub, "Câu thứ hai tiếp nối.")

    def test_wav_48khz_normalization(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_in = Path(tmpdir) / "tone_24k.wav"
            tmp_out = Path(tmpdir) / "tone_48k.wav"
            samples_24k = array.array(
                "f", (math.sin(2.0 * math.pi * 440.0 * i / 24000.0) * 0.5 for i in range(12000))
            )
            write_wav_48khz(samples_24k, tmp_in, orig_sr=24000)
            info = normalize_wav_48khz(tmp_in, tmp_out)
            self.assertEqual(info["sample_rate"], 48000)
            self.assertAlmostEqual(info["duration_seconds"], 0.5, delta=0.02)
            self.assertTrue(tmp_out.exists())

    def test_srt_parse_and_timeline_layout(self) -> None:
        srt_raw = (
            "1\n00:00:00,200 --> 00:00:01,000\nCâu mở đầu ngắn.\n\n"
            "2\n00:00:01,200 --> 00:00:02,000\nCâu thứ hai dài hơn khung thời gian.\n"
        )
        cues = parse_srt_content(srt_raw)
        self.assertEqual(len(cues), 2)

        # Cue 1: 0.6s audio in 0.8s slot; Cue 2: 1.4s audio in 0.8s slot (will speed up to 1.5x)
        tone_06s = array.array(
            "f", (math.sin(2.0 * math.pi * 300.0 * i / 48000.0) * 0.3 for i in range(int(0.6 * 48000)))
        )
        tone_14s = array.array(
            "f", (math.sin(2.0 * math.pi * 300.0 * i / 48000.0) * 0.3 for i in range(int(1.4 * 48000)))
        )
        timeline, synced_cues = lay_cues_on_timeline(
            [(cues[0], tone_06s), (cues[1], tone_14s)], sr=48000
        )
        self.assertGreater(len(timeline), 48000)
        self.assertEqual(len(synced_cues), 2)
        srt_out = format_cues_to_srt(synced_cues)
        self.assertIn("-->", srt_out)

    def test_join_chunks_with_natural_pauses(self) -> None:
        chunk1 = array.array(
            "f", (math.sin(2.0 * math.pi * 400.0 * i / 48000.0) * 0.4 for i in range(24000))
        )
        chunk2 = array.array(
            "f", (math.sin(2.0 * math.pi * 500.0 * i / 48000.0) * 0.4 for i in range(24000))
        )
        audio, cues = join_chunks_with_natural_pauses(
            [(chunk1, 0.5, "Câu 1 [cười]"), (chunk2, 0.3, "Câu 2")], sr=48000
        )
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].text, "Câu 1")
        self.assertAlmostEqual(len(audio) / 48000.0, 1.5, delta=0.05)

    def test_security_blocks_lan_http_by_default(self) -> None:
        with self.assertRaises(ValueError):
            CitStudioLocalApiAdapter(base_url="http://192.168.1.50:8001")

    def test_cleanup_history_quota_and_age(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            hist_dir = Path(tmpdir)
            f1 = hist_dir / "a.wav"
            f2 = hist_dir / "b.wav"
            f1.write_bytes(b"0" * (600 * 1024))
            f2.write_bytes(b"0" * (600 * 1024))
            # Tong ~1.17 MB, dat max_total_mb=0.8 -> xoa bớt 1 file cu nhat
            res = cleanup_cit_history(
                history_dir=hist_dir,
                max_age_hours=999.0,
                max_total_mb=0.8,
                clean_temp=False,
            )
            self.assertEqual(res["deleted_count"], 1)
            self.assertEqual(res["remaining_count"], 1)

    def test_dual_adapter_routing(self) -> None:
        adapter = CitVoiceDualAdapter(mode="auto", auto_cleanup_history=False)
        self.assertEqual(adapter.select_active_adapter(require_cloning=True), "headless")


if __name__ == "__main__":
    unittest.main()
