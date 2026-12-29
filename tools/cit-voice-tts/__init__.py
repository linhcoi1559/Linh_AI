# -*- coding: utf-8 -*-
"""
Goi Tool Dual-Adapter CIT Voice Studio & VieNeu-TTS Headless (48kHz WAV + SRT Sync).
"""

from .cleanup_history import cleanup_cit_history, get_default_history_dir
from .dual_adapter import (
    DEFAULT_API_URL,
    DEFAULT_DICT_PATH,
    TARGET_SAMPLE_RATE,
    CitStudioLocalApiAdapter,
    CitVoiceDualAdapter,
    SrtCue,
    TtsSynthesisResult,
    VieNeuHeadlessAdapter,
    apply_pronunciation_dict,
    load_pronunciation_dict,
    normalize_wav_48khz,
    parse_srt_content,
    write_wav_48khz,
)

__all__ = [
    "DEFAULT_API_URL",
    "DEFAULT_DICT_PATH",
    "TARGET_SAMPLE_RATE",
    "CitStudioLocalApiAdapter",
    "CitVoiceDualAdapter",
    "SrtCue",
    "TtsSynthesisResult",
    "VieNeuHeadlessAdapter",
    "apply_pronunciation_dict",
    "cleanup_cit_history",
    "get_default_history_dir",
    "load_pronunciation_dict",
    "normalize_wav_48khz",
    "parse_srt_content",
    "write_wav_48khz",
]
