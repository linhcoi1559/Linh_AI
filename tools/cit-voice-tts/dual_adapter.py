#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kiến trúc Dual-Adapter cho CIT Voice Studio & VieNeu-TTS (Chuẩn ADR-0002 NOVA).
- Adapter 1 (Local API 127.0.0.1:8001): Gọi FastAPI nội bộ của CIT Voice Studio + tự dọn history.
- Adapter 2 (Headless VieNeu-TTS ONNX/CUDA): Nhúng trực tiếp engine mở, hỗ trợ kịch bản dài,
  đồng bộ phụ đề .srt và nhân bản giọng Zero-shot 3-8s không vướng hộp thoại GUI.
- Chuẩn hóa đầu ra âm thanh WAV 48kHz PCM16 chuẩn phòng thu (hỗ trợ cả numpy/soundfile và stdlib wave/array/ffmpeg).
"""

from __future__ import annotations

import array
import base64
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

try:
    import numpy as np  # type: ignore

    HAS_NUMPY = True
except ImportError:
    np = None  # type: ignore
    HAS_NUMPY = False

try:
    from .cleanup_history import cleanup_cit_history
except ImportError:
    from cleanup_history import cleanup_cit_history  # type: ignore


TARGET_SAMPLE_RATE = 48000
PEAK_LIMIT = 0.98
MAX_SRT_SPEEDUP = 1.50
DEFAULT_API_URL = "http://127.0.0.1:8001"
DEFAULT_DICT_PATH = Path(__file__).resolve().parent / "pronunciation-nova.json"

PAUSE_TAG_RE = re.compile(
    r"\[(?:nghỉ|nghi|pause)\s+(\d+(?:\.\d+)?)\s*(ms|s)\]",
    flags=re.IGNORECASE,
)


@dataclass
class SrtCue:
    index: int
    start_sec: float
    end_sec: float
    text: str

    def to_srt_block(self, idx: Optional[int] = None) -> str:
        real_idx = idx if idx is not None else self.index
        return (
            f"{real_idx}\n"
            f"{format_srt_timestamp(self.start_sec)} --> {format_srt_timestamp(self.end_sec)}\n"
            f"{self.text.strip()}\n"
        )


@dataclass
class TtsSynthesisResult:
    audio_path: str
    sample_rate: int
    duration_seconds: float
    adapter_used: str
    srt_path: Optional[str] = None
    srt_content: Optional[str] = None
    cues: List[Dict[str, Any]] = field(default_factory=list)
    cleanup_summary: Optional[Dict[str, Any]] = None


def format_srt_timestamp(seconds: float) -> str:
    """Chuyen so giay sang dinh dang timestamp SRT HH:MM:SS,mmm."""
    sec = max(0.0, float(seconds))
    total_ms = int(round(sec * 1000.0))
    hours = total_ms // 3_600_000
    rem = total_ms % 3_600_000
    minutes = rem // 60_000
    rem = rem % 60_000
    secs = rem // 1000
    millis = rem % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def parse_srt_timestamp(ts_str: str) -> float:
    """Chuyen chuoi HH:MM:SS,mmm (hoac .mmm) sang so giay."""
    clean = ts_str.strip().replace(".", ",")
    parts = clean.split(":")
    if len(parts) == 3:
        h, m, rest = parts
    elif len(parts) == 2:
        h = "0"
        m, rest = parts
    else:
        raise ValueError(f"Timestamp SRT khong hop le: {ts_str}")
    if "," in rest:
        s, ms = rest.split(",", 1)
    else:
        s, ms = rest, "0"
    return int(h) * 3600.0 + int(m) * 60.0 + int(s) + (int(ms.ljust(3, "0")[:3]) / 1000.0)


def parse_srt_content(content: str) -> List[SrtCue]:
    """Doc noi dung file .srt/.vtt thanh danh sach SrtCue."""
    text = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    if text.startswith("WEBVTT"):
        text = text.split("\n", 1)[1].strip()
    blocks = re.split(r"\n\s*\n", text)
    cues: List[SrtCue] = []
    cue_idx = 1
    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        time_line_idx = -1
        for i, ln in enumerate(lines):
            if "-->" in ln:
                time_line_idx = i
                break
        if time_line_idx == -1:
            continue
        time_parts = lines[time_line_idx].split("-->")
        start_sec = parse_srt_timestamp(time_parts[0].strip())
        end_raw = time_parts[1].strip().split()[0]
        end_sec = parse_srt_timestamp(end_raw)
        cue_text = " ".join(lines[time_line_idx + 1 :]).strip()
        if cue_text:
            cues.append(
                SrtCue(
                    index=cue_idx,
                    start_sec=start_sec,
                    end_sec=max(end_sec, start_sec + 0.1),
                    text=cue_text,
                )
            )
            cue_idx += 1
    return cues


def format_cues_to_srt(cues: List[SrtCue]) -> str:
    """Xuat danh sach SrtCue thanh chuoi .srt chuan."""
    return "\n".join(cue.to_srt_block(i + 1) for i, cue in enumerate(cues)).strip() + "\n"


def load_pronunciation_dict(dict_path: Optional[Union[str, Path]] = None) -> Dict[str, str]:
    """Nap tu dien phat am tu file JSON (mac dinh: pronunciation-nova.json)."""
    path = Path(dict_path) if dict_path else DEFAULT_DICT_PATH
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items() if k and v}
    except Exception:
        pass
    return {}


def apply_pronunciation_dict(text: str, pron_dict: Dict[str, str]) -> str:
    """Thay the cac tu viet tat/thuong hieu theo tu dien phat am (uu tien cum tu dai truoc)."""
    if not text or not pron_dict:
        return text
    sorted_keys = sorted(pron_dict.keys(), key=len, reverse=True)
    result = text
    for key in sorted_keys:
        replacement = pron_dict[key]
        pattern = re.compile(rf"(?<!\w){re.escape(key)}(?!\w)")
        result = pattern.sub(replacement, result)
    return result


def clean_subtitle_display_text(text: str) -> str:
    """An the cam xuc va the nghi khi hien thi tren phu de .srt."""
    cleaned = PAUSE_TAG_RE.sub(" ", text)
    cleaned = re.sub(
        r"\[(?:cười|cuoi|thở dài|tho dai|hắng giọng|hang giong|chuckle|sigh|clear throat)\]",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"<(?:laugh|breath|sigh)>", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def split_sentences_quote_aware(text: str, max_chars: int = 240) -> List[Tuple[str, float]]:
    """
    Tach van ban dai thanh cac cau/chunk <= max_chars co nhan biet dau ngoac/trich dan
    va ghi nhan khoang nghi sau moi chunk (0.70s cho doan van, 0.45s cho cau, 0.25s cho menh de).
    Ho tro the nghi [nghi Xs] / [nghi Xms] chinh xac.
    """
    if not text or not text.strip():
        return []

    paragraphs = [p.strip() for p in re.split(r"\n+", text.strip()) if p.strip()]
    results: List[Tuple[str, float]] = []

    for p_idx, para in enumerate(paragraphs):
        pos = 0
        segments: List[Tuple[str, Optional[float]]] = []
        for match in PAUSE_TAG_RE.finditer(para):
            before = para[pos : match.start()].strip()
            val = float(match.group(1))
            unit = match.group(2).lower()
            pause_sec = min(10.0, val / 1000.0 if unit == "ms" else val)
            if before:
                segments.append((before, pause_sec))
            elif results:
                prev_txt, prev_p = results[-1]
                results[-1] = (prev_txt, min(10.0, prev_p + pause_sec))
            pos = match.end()
        tail = para[pos:].strip()
        if tail:
            segments.append((tail, None))

        for s_idx, (seg_text, explicit_pause) in enumerate(segments):
            sentences = _scan_sentences_internal(seg_text, max_chars=max_chars)
            for c_idx, sent in enumerate(sentences):
                is_last_in_seg = c_idx == len(sentences) - 1
                is_last_in_para = s_idx == len(segments) - 1 and is_last_in_seg
                if is_last_in_seg and explicit_pause is not None:
                    gap = explicit_pause
                elif is_last_in_para and p_idx < len(paragraphs) - 1:
                    gap = 0.70
                elif sent.endswith((".", "!", "?", "…")):
                    gap = 0.45
                else:
                    gap = 0.25
                results.append((sent, gap))

    return results


def _scan_sentences_internal(text: str, max_chars: int = 240) -> List[str]:
    """Tach cau nhan biet ngoac don/kep va chia nho neu vuot max_chars."""
    open_to_close = {"(": ")", "[": "]", "{": "}", "“": "”", '"': '"'}
    stack: List[str] = []
    raw_sentences: List[str] = []
    buf: List[str] = []

    for i, ch in enumerate(text):
        buf.append(ch)
        if ch in open_to_close:
            if ch == '"' and stack and stack[-1] == '"':
                stack.pop()
            else:
                stack.append(open_to_close[ch])
        elif stack and ch == stack[-1]:
            stack.pop()

        if not stack and ch in (".", "!", "?", "…", ";"):
            next_ch = text[i + 1] if i + 1 < len(text) else " "
            if next_ch.isspace():
                s = "".join(buf).strip()
                if s:
                    raw_sentences.append(s)
                buf = []

    rem = "".join(buf).strip()
    if rem:
        raw_sentences.append(rem)

    chunks: List[str] = []
    for sent in raw_sentences:
        if len(sent) <= max_chars:
            chunks.append(sent)
            continue
        clauses = [c.strip() for c in re.split(r"(?<=[,:])\s+", sent) if c.strip()]
        current = ""
        for clause in clauses:
            if not current:
                current = clause
            elif len(current) + 1 + len(clause) <= max_chars:
                current = f"{current} {clause}"
            else:
                chunks.append(current)
                current = clause
        if current:
            while len(current) > max_chars:
                split_at = current.rfind(" ", 0, max_chars)
                if split_at <= 0:
                    split_at = max_chars
                chunks.append(current[:split_at].strip())
                current = current[split_at:].strip()
            if current:
                chunks.append(current)

    return chunks


def _to_float_array(samples: Union[Sequence[float], Any]) -> array.array:
    """Chuyen bat ky mang mau nao ve array.array('f') 1D."""
    if isinstance(samples, array.array) and samples.typecode == "f":
        return samples
    if HAS_NUMPY and isinstance(samples, np.ndarray):
        arr = samples
        if arr.ndim > 1:
            arr = np.mean(arr, axis=1)
        return array.array("f", arr.astype(np.float32).tobytes())
    return array.array("f", (float(x) for x in samples))


def read_wav_float32(wav_path: Union[str, Path]) -> Tuple[array.array, int]:
    """Doc file audio thanh array.array('f') 1D (mono) va sample_rate."""
    path = Path(wav_path)
    if HAS_NUMPY:
        try:
            import soundfile as sf  # type: ignore

            samples, sr = sf.read(str(path), dtype="float32", always_2d=False)
            if samples.ndim > 1:
                samples = np.mean(samples, axis=1).astype(np.float32)
            return array.array("f", samples.tobytes()), int(sr)
        except Exception:
            pass

    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth == 2:
        pcm = array.array("h")
        pcm.frombytes(raw)
        if n_channels == 1:
            floats = array.array("f", (x / 32768.0 for x in pcm))
        else:
            floats = array.array(
                "f",
                (
                    sum(pcm[i + c] for c in range(n_channels)) / (n_channels * 32768.0)
                    for i in range(0, len(pcm), n_channels)
                ),
            )
        return floats, int(sr)
    elif sampwidth == 4:
        pcm32 = array.array("i")
        pcm32.frombytes(raw)
        if n_channels == 1:
            floats = array.array("f", (x / 2147483648.0 for x in pcm32))
        else:
            floats = array.array(
                "f",
                (
                    sum(pcm32[i + c] for c in range(n_channels)) / (n_channels * 2147483648.0)
                    for i in range(0, len(pcm32), n_channels)
                ),
            )
        return floats, int(sr)
    else:
        pcm8 = array.array("B")
        pcm8.frombytes(raw)
        floats = array.array("f", ((x - 128.0) / 128.0 for x in pcm8[::n_channels]))
        return floats, int(sr)


def resample_audio_float32(
    samples: Union[array.array, Any], orig_sr: int, target_sr: int = TARGET_SAMPLE_RATE
) -> array.array:
    """Resample mang float32 sang target_sr (uu tien soxr -> scipy -> stdlib linear interp)."""
    buf = _to_float_array(samples)
    if orig_sr == target_sr or len(buf) == 0:
        return buf

    if HAS_NUMPY:
        np_arr = np.frombuffer(buf, dtype=np.float32)
        try:
            import soxr  # type: ignore

            res = soxr.resample(np_arr, orig_sr, target_sr).astype(np.float32)
            return array.array("f", res.tobytes())
        except Exception:
            pass

        try:
            from scipy.signal import resample_poly  # type: ignore

            gcd = math.gcd(orig_sr, target_sr)
            up = target_sr // gcd
            down = orig_sr // gcd
            res = resample_poly(np_arr, up, down).astype(np.float32)
            return array.array("f", res.tobytes())
        except Exception:
            pass

    n_in = len(buf)
    duration = n_in / float(orig_sr)
    n_out = max(1, int(round(duration * target_sr)))
    ratio = (n_in - 1) / float(max(1, n_out - 1)) if n_out > 1 else 0.0
    out = array.array("f", [0.0] * n_out)
    for i in range(n_out):
        pos = i * ratio
        idx = int(pos)
        frac = pos - idx
        if idx + 1 < n_in:
            out[i] = buf[idx] * (1.0 - frac) + buf[idx + 1] * frac
        else:
            out[i] = buf[idx]
    return out


def write_wav_48khz(
    samples: Union[array.array, Sequence[float], Any],
    out_path: Union[str, Path],
    orig_sr: int = TARGET_SAMPLE_RATE,
    peak_limit: float = PEAK_LIMIT,
) -> Tuple[Path, float]:
    """
    Chuan hoa mang am thanh float32 ve WAV 48kHz 16-bit PCM mono, gioi han dinh <= 0.98
    va ghi ra out_path. Tra ve (Path, duration_seconds).
    """
    target = Path(out_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    buf = _to_float_array(samples)
    if orig_sr != TARGET_SAMPLE_RATE:
        buf = resample_audio_float32(buf, orig_sr, TARGET_SAMPLE_RATE)

    if len(buf) > 0:
        max_val = max(abs(x) for x in buf)
        scale = (peak_limit / max_val) if (max_val > peak_limit and max_val > 1e-8) else 1.0
        pcm16 = array.array(
            "h",
            (
                int(max(-32767.0, min(32767.0, round(x * scale * 32767.0))))
                for x in buf
            ),
        )
    else:
        pcm16 = array.array("h")

    with wave.open(str(target), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(TARGET_SAMPLE_RATE)
        wf.writeframes(pcm16.tobytes())

    duration = float(len(pcm16)) / float(TARGET_SAMPLE_RATE)
    return target, duration


def normalize_wav_48khz(
    input_audio_path: Union[str, Path],
    output_wav_path: Optional[Union[str, Path]] = None,
    channels: int = 1,
) -> Dict[str, Any]:
    """
    Chuan hoa bat ky file audio (.wav, .mp3, .m4a, .flac) ve chuan WAV 48000 Hz PCM 16-bit.
    Su dung soundfile/wave hoac FFmpeg neu file dau vao la MP3/M4A.
    """
    in_path = Path(input_audio_path).resolve()
    if not in_path.exists():
        raise FileNotFoundError(f"Khong tim thay file audio dau vao: {in_path}")

    out_path = Path(output_wav_path).resolve() if output_wav_path else in_path.with_suffix(".48k.wav")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if in_path.suffix.lower() == ".wav":
        try:
            samples, sr = read_wav_float32(in_path)
            tmp_out = out_path if out_path != in_path else in_path.with_suffix(".tmp48k.wav")
            final_path, duration = write_wav_48khz(samples, tmp_out, orig_sr=sr)
            if tmp_out != out_path:
                shutil.move(str(final_path), str(out_path))
            return {
                "audio_path": str(out_path),
                "sample_rate": TARGET_SAMPLE_RATE,
                "channels": 1,
                "duration_seconds": round(duration, 3),
            }
        except Exception:
            pass

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("Can cai dat soundfile hoac ffmpeg de chuyen doi dinh dang audio sang WAV 48kHz.")

    tmp_out = out_path if out_path != in_path else in_path.with_suffix(".tmp48k.wav")
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(in_path),
        "-ar",
        str(TARGET_SAMPLE_RATE),
        "-ac",
        str(max(1, min(2, int(channels)))),
        "-c:a",
        "pcm_s16le",
        str(tmp_out),
    ]
    subprocess.run(cmd, check=True)
    if tmp_out != out_path:
        shutil.move(str(tmp_out), str(out_path))

    samples, sr = read_wav_float32(out_path)
    duration = float(len(samples)) / float(sr) if sr else 0.0
    return {
        "audio_path": str(out_path),
        "sample_rate": sr,
        "channels": channels,
        "duration_seconds": round(duration, 3),
    }


def measure_edge_silence_samples(
    samples: Union[array.array, Any], sr: int = TARGET_SAMPLE_RATE, threshold_db: float = -45.0
) -> Tuple[int, int]:
    """Do so mau im lang o dau va cuoi chunk (nguong -45dB, cua so 10ms) de ghep cau muot."""
    buf = _to_float_array(samples)
    n = len(buf)
    if n == 0:
        return 0, 0
    thresh = 10.0 ** (threshold_db / 20.0)
    win = max(1, int(sr * 0.01))

    lead = 0
    for i in range(0, n, win):
        window = buf[i : min(n, i + win)]
        if max(abs(x) for x in window) > thresh:
            lead = i
            break
    else:
        return n, 0

    trail = 0
    for i in range(n, 0, -win):
        start = max(0, i - win)
        window = buf[start:i]
        if max(abs(x) for x in window) > thresh:
            trail = n - i
            break

    return lead, trail


def join_chunks_with_natural_pauses(
    chunks_and_gaps: List[Tuple[Union[array.array, Any], float, str]],
    sr: int = TARGET_SAMPLE_RATE,
) -> Tuple[array.array, List[SrtCue]]:
    """
    Ghep cac chunk am thanh kem khoang nghi tu nhien (bu them 0.0 sau khi tru edge_silence)
    va tinh chinh xac moc thoi gian SrtCue cho tung cau.
    """
    full_audio = array.array("f")
    cues: List[SrtCue] = []
    if not chunks_and_gaps:
        return full_audio, cues

    cursor_samples = 0
    for idx, (chunk, gap_sec, display_text) in enumerate(chunks_and_gaps):
        arr = _to_float_array(chunk)
        if len(arr) == 0:
            continue

        start_sec = cursor_samples / float(sr)
        full_audio.extend(arr)
        cursor_samples += len(arr)
        end_sec = cursor_samples / float(sr)

        clean_txt = clean_subtitle_display_text(display_text)
        if clean_txt:
            cues.append(
                SrtCue(
                    index=len(cues) + 1,
                    start_sec=start_sec,
                    end_sec=end_sec,
                    text=clean_txt,
                )
            )

        if idx < len(chunks_and_gaps) - 1 and gap_sec > 0:
            _, trail_sil = measure_edge_silence_samples(arr, sr=sr)
            next_arr = _to_float_array(chunks_and_gaps[idx + 1][0])
            lead_sil, _ = measure_edge_silence_samples(next_arr, sr=sr)
            target_pad = int(round(gap_sec * sr))
            need_pad = max(0, target_pad - trail_sil - lead_sil)
            if need_pad > 0:
                full_audio.extend(array.array("f", [0.0] * need_pad))
                cursor_samples += need_pad

    return full_audio, cues


def time_stretch_audio(
    samples: Union[array.array, Any], sr: int, speedup: float
) -> array.array:
    """Co gian thoi luong am thanh (1.0 < speedup <= 1.5) giu nguyen cao do (librosa/ffmpeg) hoac noi suy."""
    buf = _to_float_array(samples)
    if abs(speedup - 1.0) < 0.01 or len(buf) == 0:
        return buf

    if HAS_NUMPY:
        try:
            import librosa  # type: ignore

            np_arr = np.frombuffer(buf, dtype=np.float32)
            stretched = librosa.effects.time_stretch(np_arr, rate=float(speedup)).astype(np.float32)
            return array.array("f", stretched.tobytes())
        except Exception:
            pass

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        with tempfile.TemporaryDirectory() as tmpdir:
            in_wav = Path(tmpdir) / "in.wav"
            out_wav = Path(tmpdir) / "out.wav"
            write_wav_48khz(buf, in_wav, orig_sr=sr)
            cmd = [
                ffmpeg_bin,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(in_wav),
                "-filter:a",
                f"atempo={min(2.0, max(0.5, float(speedup))):.4f}",
                "-ar",
                str(sr),
                str(out_wav),
            ]
            res = subprocess.run(cmd)
            if res.returncode == 0 and out_wav.exists():
                stretched, _ = read_wav_float32(out_wav)
                return stretched

    return resample_audio_float32(buf, int(round(sr * speedup)), sr)


def lay_cues_on_timeline(
    synthesized_cues: List[Tuple[SrtCue, Union[array.array, Any]]],
    sr: int = TARGET_SAMPLE_RATE,
    max_speedup: float = MAX_SRT_SPEEDUP,
) -> Tuple[array.array, List[SrtCue]]:
    """
    Dat cac cau da tong hop len truc thoi gian SRT (chuan srt_speech.py cua VieNeu-TTS):
    - Neu cau doc dai hon khung [start_sec, end_sec] cua SRT, tang toc do doc toi da max_speedup (1.5x).
    - Neu van tran, day lui moc bat dau cua cau ke tiep (tuyet doi khong cat cut chu).
    """
    if not synthesized_cues:
        return array.array("f"), []

    placed_chunks: List[Tuple[int, array.array]] = []
    synced_cues: List[SrtCue] = []
    cursor_samples = 0

    for idx, (cue, raw_audio) in enumerate(synthesized_cues):
        arr = _to_float_array(raw_audio)
        lead_sil, trail_sil = measure_edge_silence_samples(arr, sr=sr)
        if lead_sil + trail_sil < len(arr):
            arr = arr[lead_sil : len(arr) - trail_sil]

        slot_start_sec = max(cue.start_sec, cursor_samples / float(sr))
        slot_duration_sec = max(0.15, cue.end_sec - cue.start_sec)
        audio_duration_sec = len(arr) / float(sr)

        if audio_duration_sec > slot_duration_sec and slot_duration_sec > 0:
            required_speedup = audio_duration_sec / slot_duration_sec
            applied_speedup = min(max_speedup, required_speedup)
            if applied_speedup > 1.02:
                arr = time_stretch_audio(arr, sr=sr, speedup=applied_speedup)
                audio_duration_sec = len(arr) / float(sr)

        start_sample = int(round(slot_start_sec * sr))
        end_sample = start_sample + len(arr)
        actual_end_sec = end_sample / float(sr)

        placed_chunks.append((start_sample, arr))
        synced_cues.append(
            SrtCue(
                index=idx + 1,
                start_sec=start_sample / float(sr),
                end_sec=actual_end_sec,
                text=cue.text,
            )
        )
        cursor_samples = end_sample + int(round(0.04 * sr))

    total_samples = max(start_s + len(chunk) for start_s, chunk in placed_chunks)
    timeline = array.array("f", [0.0] * total_samples)
    for start_s, chunk in placed_chunks:
        end_s = start_s + len(chunk)
        timeline[start_s:end_s] = chunk

    return timeline, synced_cues


class CitStudioLocalApiAdapter:
    """
    Adapter 1: Goi REST API noi bo http://127.0.0.1:8001 cua CIT Voice Studio
    kem co che tu dong don thu muc %LOCALAPPDATA%\\CitVoiceStudio\\history\\.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_API_URL,
        api_key: Optional[str] = None,
        auto_cleanup_history: bool = True,
        history_max_age_hours: float = 24.0,
        history_max_mb: float = 2048.0,
        allow_lan_http: bool = False,
    ) -> None:
        parsed = urllib.parse.urlparse(base_url)
        host = (parsed.hostname or "").lower()
        if not allow_lan_http and host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError(
                f"Vi pham quy tac bao mat ADR-0002: Khong duoc goi CIT Voice Studio qua HTTP LAN ({base_url}). "
                "Chi cho phep loopback 127.0.0.1 hoac localhost."
            )
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.environ.get("CIT_VOICE_API_KEY")
        self.auto_cleanup_history = auto_cleanup_history
        self.history_max_age_hours = history_max_age_hours
        self.history_max_mb = history_max_mb

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    def health(self, timeout: float = 1.5) -> Optional[Dict[str, Any]]:
        """Kiem tra trang thai server CIT Voice Studio tai /health."""
        req = urllib.request.Request(
            f"{self.base_url}/health",
            headers=self._headers(),
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None
        return None

    def list_voices(self, timeout: float = 5.0) -> List[Dict[str, Any]]:
        """Lay danh sach giong co san va giong da clone tren CIT Voice Studio (/voices)."""
        req = urllib.request.Request(
            f"{self.base_url}/voices",
            headers=self._headers(),
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and "voices" in data:
                return list(data["voices"])
            return []

    def generate(
        self,
        text: str,
        out_audio_path: Union[str, Path],
        voice_id: str = "Minh Đức",
        speed: float = 1.0,
        temperature: float = 0.7,
        out_srt_path: Optional[Union[str, Path]] = None,
        use_pronunciation_dict: bool = True,
        pron_dict: Optional[Dict[str, str]] = None,
        timeout: float = 180.0,
    ) -> TtsSynthesisResult:
        """
        Goi /api/tts/generate hoac /api/tts/generate-with-subtitles tren 127.0.0.1:8001,
        chuan hoa dau ra ve WAV 48kHz va tu dong don thu muc history.
        """
        effective_text = apply_pronunciation_dict(text, pron_dict) if pron_dict else text
        out_audio = Path(out_audio_path).resolve()
        out_audio.parent.mkdir(parents=True, exist_ok=True)

        if out_srt_path is not None:
            payload = {
                "text": effective_text,
                "voice_id": voice_id,
                "speed": float(speed),
                "temperature": float(temperature),
                "format": "wav",
                "use_pronunciation_dict": bool(use_pronunciation_dict),
            }
            req = urllib.request.Request(
                f"{self.base_url}/api/tts/generate-with-subtitles",
                data=json.dumps(payload).encode("utf-8"),
                headers=self._headers(),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))

            raw_wav_bytes = base64.b64decode(res_data["audio_base64"])
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_f:
                tmp_f.write(raw_wav_bytes)
                tmp_path = Path(tmp_f.name)
            try:
                samples, sr = read_wav_float32(tmp_path)
                _, duration = write_wav_48khz(samples, out_audio, orig_sr=sr)
            finally:
                tmp_path.unlink(missing_ok=True)

            srt_text = res_data.get("srt", "")
            srt_file = Path(out_srt_path).resolve()
            srt_file.parent.mkdir(parents=True, exist_ok=True)
            srt_file.write_text(srt_text, encoding="utf-8")
            cues = res_data.get("cues", [])
        else:
            payload = {
                "text": effective_text,
                "voice_id": voice_id,
                "speed": float(speed),
                "temperature": float(temperature),
                "format": "wav",
                "use_pronunciation_dict": bool(use_pronunciation_dict),
            }
            req = urllib.request.Request(
                f"{self.base_url}/api/tts/generate",
                data=json.dumps(payload).encode("utf-8"),
                headers={**self._headers(), "Accept": "audio/wav, application/octet-stream"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_wav_bytes = resp.read()

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_f:
                tmp_f.write(raw_wav_bytes)
                tmp_path = Path(tmp_f.name)
            try:
                samples, sr = read_wav_float32(tmp_path)
                _, duration = write_wav_48khz(samples, out_audio, orig_sr=sr)
            finally:
                tmp_path.unlink(missing_ok=True)

            srt_file = None
            srt_text = None
            cues = []

        cleanup_info = None
        if self.auto_cleanup_history:
            cleanup_info = cleanup_cit_history(
                max_age_hours=self.history_max_age_hours,
                max_total_mb=self.history_max_mb,
            )

        return TtsSynthesisResult(
            audio_path=str(out_audio),
            sample_rate=TARGET_SAMPLE_RATE,
            duration_seconds=round(duration, 3),
            adapter_used="cit_local_api",
            srt_path=str(srt_file) if srt_file else None,
            srt_content=srt_text,
            cues=cues,
            cleanup_summary=cleanup_info,
        )

    def generate_conversation(
        self,
        turns: List[Dict[str, str]],
        out_audio_path: Union[str, Path],
        silence_duration: float = 0.4,
        speed: float = 1.0,
        pron_dict: Optional[Dict[str, str]] = None,
        timeout: float = 300.0,
    ) -> TtsSynthesisResult:
        """Goi /api/tts/conversation tren 127.0.0.1:8001."""
        norm_turns = []
        for t in turns:
            txt = t.get("text", "")
            if pron_dict:
                txt = apply_pronunciation_dict(txt, pron_dict)
            norm_turns.append(
                {
                    "speaker": t.get("speaker", t.get("voice_id", "Speaker")),
                    "voice_id": t.get("voice_id", "Minh Đức"),
                    "text": txt,
                }
            )
        payload = {
            "turns": norm_turns,
            "silence_duration": float(silence_duration),
            "speed": float(speed),
            "format": "wav",
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/tts/conversation",
            data=json.dumps(payload).encode("utf-8"),
            headers={**self._headers(), "Accept": "audio/wav, application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "")
            raw_body = resp.read()

        if "application/json" in content_type:
            obj = json.loads(raw_body.decode("utf-8"))
            raw_wav_bytes = base64.b64decode(obj["audio_base64"])
        else:
            raw_wav_bytes = raw_body

        out_audio = Path(out_audio_path).resolve()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_f:
            tmp_f.write(raw_wav_bytes)
            tmp_path = Path(tmp_f.name)
        try:
            samples, sr = read_wav_float32(tmp_path)
            _, duration = write_wav_48khz(samples, out_audio, orig_sr=sr)
        finally:
            tmp_path.unlink(missing_ok=True)

        cleanup_info = None
        if self.auto_cleanup_history:
            cleanup_info = cleanup_cit_history(
                max_age_hours=self.history_max_age_hours,
                max_total_mb=self.history_max_mb,
            )

        return TtsSynthesisResult(
            audio_path=str(out_audio),
            sample_rate=TARGET_SAMPLE_RATE,
            duration_seconds=round(duration, 3),
            adapter_used="cit_local_api",
            cleanup_summary=cleanup_info,
        )


class VieNeuHeadlessAdapter:
    """
    Adapter 2: Nhung truc tiep VieNeu-TTS (OnnxV3LiteEngine / VieNeuTTS) chay Headless 100%,
    ho tro kich ban dai, dong bo phu de .srt va Zero-shot Voice Cloning (3-8s) khong bi chan boi UI.
    Tu dong tim thu muc models cua CIT Voice Studio hoac tai model tu HuggingFace.
    """

    def __init__(
        self,
        model_dir: Optional[Union[str, Path]] = None,
        device: str = "auto",
    ) -> None:
        self.model_dir = Path(model_dir) if model_dir else self._discover_local_model_dir()
        self.device = device
        self._engine: Any = None
        self._engine_type: Optional[str] = None

    @staticmethod
    def _discover_local_model_dir() -> Optional[Path]:
        """Tim thu muc models cua CIT Voice Studio hoac cache VieNeu-TTS co san tren may."""
        candidates: List[Path] = []
        env_dir = os.environ.get("VIENEU_MODEL_DIR") or os.environ.get("CIT_VOICE_MODEL_DIR")
        if env_dir:
            candidates.append(Path(env_dir))

        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            candidates.extend(
                [
                    Path(local_app) / "Programs" / "CIT Voice Studio" / "models",
                    Path(local_app) / "CitVoiceStudio" / "models",
                ]
            )
        candidates.extend(
            [
                Path("C:/Program Files/CIT Voice Studio/models"),
                Path.home() / ".cache" / "vieneu" / "models",
            ]
        )
        for cand in candidates:
            if cand.exists() and cand.is_dir():
                return cand
        return None

    def _ensure_engine(self) -> Any:
        """Khoi tao lazy engine VieNeu-TTS (uu tien OnnxV3LiteEngine hoac VieNeuTTS)."""
        if self._engine is not None:
            return self._engine

        try:
            from vieneu import VieNeuTTS  # type: ignore

            kwargs: Dict[str, Any] = {}
            if self.model_dir and self.model_dir.exists():
                kwargs["backbone_repo"] = str(self.model_dir)
            if self.device != "auto":
                kwargs["backbone_device"] = self.device
            self._engine = VieNeuTTS(**kwargs)
            self._engine_type = "vieneu_sdk"
            return self._engine
        except ImportError:
            pass

        try:
            from vieneu.onnx_runtime_lite import OnnxV3LiteEngine  # type: ignore

            if self.model_dir and self.model_dir.exists():
                self._engine = OnnxV3LiteEngine(model_dir=str(self.model_dir))
            else:
                self._engine = OnnxV3LiteEngine()
            self._engine_type = "onnx_v3_lite"
            return self._engine
        except ImportError as exc:
            raise RuntimeError(
                "Chua cai dat goi 'vieneu' (VieNeu-TTS) va CIT Voice Studio API (127.0.0.1:8001) dang tat. "
                "De chay che do Headless doc lap, vui long cai dat: "
                "pip install git+https://github.com/pnnbao97/VieNeu-TTS.git "
                "hoac bat CIT Voice Studio tren cong 127.0.0.1:8001."
            ) from exc

    def _infer_single_chunk(
        self,
        text: str,
        voice_id: str = "Minh Đức",
        speed: float = 1.0,
        temperature: float = 0.7,
        ref_audio: Optional[Union[str, Path]] = None,
        ref_text: Optional[str] = None,
    ) -> Tuple[array.array, int]:
        """Suy luan 1 chunk van ban thanh array.array('f') + sample_rate."""
        engine = self._ensure_engine()

        clean_ref_path: Optional[Path] = None
        if ref_audio is not None:
            ref_p = Path(ref_audio).resolve()
            if not ref_p.exists():
                raise FileNotFoundError(f"Khong tim thay file giong mau ref_audio: {ref_p}")
            samples, sr = read_wav_float32(ref_p)
            lead, trail = measure_edge_silence_samples(samples, sr=sr, threshold_db=-35.0)
            if lead + trail < len(samples):
                samples = samples[lead : len(samples) - trail]
            max_samples = int(8.0 * sr)
            if len(samples) > max_samples:
                samples = samples[:max_samples]
            fd, tmp_ref = tempfile.mkstemp(prefix="temp_clone_optimized_", suffix=".wav")
            os.close(fd)
            clean_ref_path = Path(tmp_ref)
            write_wav_48khz(samples, clean_ref_path, orig_sr=sr)

        try:
            if hasattr(engine, "infer"):
                infer_kwargs: Dict[str, Any] = {"text": text}
                if clean_ref_path is not None:
                    infer_kwargs["ref_audio"] = str(clean_ref_path)
                    if ref_text:
                        infer_kwargs["ref_text"] = ref_text
                else:
                    infer_kwargs["voice"] = voice_id
                try:
                    infer_kwargs["speed"] = float(speed)
                    infer_kwargs["temperature"] = float(temperature)
                    wav = engine.infer(**infer_kwargs)
                except TypeError:
                    infer_kwargs.pop("speed", None)
                    infer_kwargs.pop("temperature", None)
                    wav = engine.infer(**infer_kwargs)
            elif hasattr(engine, "synthesize"):
                wav = engine.synthesize(
                    text=text,
                    voice_id=voice_id,
                    speed=float(speed),
                    temperature=float(temperature),
                    ref_audio=str(clean_ref_path) if clean_ref_path else None,
                    ref_text=ref_text,
                )
            else:
                raise RuntimeError(f"Engine {type(engine).__name__} khong ho tro infer/synthesize.")

            sr = getattr(engine, "sample_rate", TARGET_SAMPLE_RATE)
            arr = _to_float_array(wav)
            if abs(speed - 1.0) >= 0.02 and not hasattr(engine, "synthesize"):
                arr = time_stretch_audio(arr, sr=int(sr), speedup=float(speed))
            return arr, int(sr)
        finally:
            if clean_ref_path is not None:
                clean_ref_path.unlink(missing_ok=True)

    def generate(
        self,
        text: str,
        out_audio_path: Union[str, Path],
        voice_id: str = "Minh Đức",
        speed: float = 1.0,
        temperature: float = 0.7,
        out_srt_path: Optional[Union[str, Path]] = None,
        pron_dict: Optional[Dict[str, str]] = None,
        ref_audio: Optional[Union[str, Path]] = None,
        ref_text: Optional[str] = None,
    ) -> TtsSynthesisResult:
        """
        Tong hop giong doc Headless cho van ban ngan hoac dai (tu dong chia chunk <= 240 ky tu,
        ghep khoang nghi tu nhien -45dB va xuat file .srt khop tung cau).
        """
        sentence_pairs = split_sentences_quote_aware(text, max_chars=240)
        if not sentence_pairs:
            raise ValueError("Van ban dau vao trong, khong the tong hop giong doc.")

        chunks_and_gaps: List[Tuple[array.array, float, str]] = []
        for orig_sent, gap_sec in sentence_pairs:
            spoken_sent = apply_pronunciation_dict(orig_sent, pron_dict) if pron_dict else orig_sent
            raw_chunk, sr = self._infer_single_chunk(
                text=spoken_sent,
                voice_id=voice_id,
                speed=speed,
                temperature=temperature,
                ref_audio=ref_audio,
                ref_text=ref_text,
            )
            if sr != TARGET_SAMPLE_RATE:
                raw_chunk = resample_audio_float32(raw_chunk, sr, TARGET_SAMPLE_RATE)
            chunks_and_gaps.append((raw_chunk, gap_sec, orig_sent))

        full_audio, cues = join_chunks_with_natural_pauses(chunks_and_gaps, sr=TARGET_SAMPLE_RATE)
        out_audio = Path(out_audio_path).resolve()
        _, duration = write_wav_48khz(full_audio, out_audio, orig_sr=TARGET_SAMPLE_RATE)

        srt_file: Optional[Path] = None
        srt_text: Optional[str] = None
        if out_srt_path is not None:
            srt_text = format_cues_to_srt(cues)
            srt_file = Path(out_srt_path).resolve()
            srt_file.parent.mkdir(parents=True, exist_ok=True)
            srt_file.write_text(srt_text, encoding="utf-8")

        return TtsSynthesisResult(
            audio_path=str(out_audio),
            sample_rate=TARGET_SAMPLE_RATE,
            duration_seconds=round(duration, 3),
            adapter_used="vieneu_headless",
            srt_path=str(srt_file) if srt_file else None,
            srt_content=srt_text,
            cues=[
                {
                    "index": c.index,
                    "start": round(c.start_sec, 3),
                    "end": round(c.end_sec, 3),
                    "text": c.text,
                }
                for c in cues
            ],
        )


class CitVoiceDualAdapter:
    """
    Bo dieu phoi Dual-Adapter thong nhat (Chuan ADR-0002):
    - Uu tien Local API 127.0.0.1:8001 khi CIT Voice Studio dang mo (va khong yeu cau clone giong truc tiep tu file).
    - Tu dong fallback sang VieNeuHeadlessAdapter khi cong :8001 tat hoac khi can Zero-shot Voice Cloning 3-8s bang code.
    """

    def __init__(
        self,
        mode: str = "auto",
        api_url: str = DEFAULT_API_URL,
        model_dir: Optional[Union[str, Path]] = None,
        dict_path: Optional[Union[str, Path]] = None,
        use_pronunciation_dict: bool = True,
        auto_cleanup_history: bool = True,
    ) -> None:
        if mode not in ("auto", "api", "headless"):
            raise ValueError("mode phai la 'auto', 'api', hoac 'headless'.")
        self.mode = mode
        self.use_pronunciation_dict = use_pronunciation_dict
        self.pron_dict = load_pronunciation_dict(dict_path) if use_pronunciation_dict else {}
        self.api_adapter = CitStudioLocalApiAdapter(
            base_url=api_url,
            auto_cleanup_history=auto_cleanup_history,
        )
        self.headless_adapter = VieNeuHeadlessAdapter(model_dir=model_dir)

    def select_active_adapter(self, require_cloning: bool = False) -> str:
        """Xac dinh adapter se su dung ('api' hoac 'headless')."""
        if self.mode == "headless" or require_cloning:
            return "headless"
        if self.mode == "api":
            return "api"
        health = self.api_adapter.health(timeout=1.0)
        return "api" if health is not None else "headless"

    def synthesize(
        self,
        text: str,
        out_audio_path: Union[str, Path],
        voice_id: str = "Minh Đức",
        speed: float = 1.0,
        temperature: float = 0.7,
        out_srt_path: Optional[Union[str, Path]] = None,
        ref_audio: Optional[Union[str, Path]] = None,
        ref_text: Optional[str] = None,
    ) -> TtsSynthesisResult:
        """Tong hop giong doc (kem phu de .srt tuy chon) qua Dual-Adapter."""
        chosen = self.select_active_adapter(require_cloning=(ref_audio is not None))
        if chosen == "api":
            try:
                return self.api_adapter.generate(
                    text=text,
                    out_audio_path=out_audio_path,
                    voice_id=voice_id,
                    speed=speed,
                    temperature=temperature,
                    out_srt_path=out_srt_path,
                    use_pronunciation_dict=self.use_pronunciation_dict,
                    pron_dict=self.pron_dict,
                )
            except Exception:
                if self.mode == "api":
                    raise
        return self.headless_adapter.generate(
            text=text,
            out_audio_path=out_audio_path,
            voice_id=voice_id,
            speed=speed,
            temperature=temperature,
            out_srt_path=out_srt_path,
            pron_dict=self.pron_dict,
            ref_audio=ref_audio,
            ref_text=ref_text,
        )

    def dub_from_srt(
        self,
        srt_input_path: Union[str, Path],
        out_audio_path: Union[str, Path],
        out_srt_path: Optional[Union[str, Path]] = None,
        voice_id: str = "Mai Anh",
        speed: float = 1.0,
        temperature: float = 0.7,
        ref_audio: Optional[Union[str, Path]] = None,
        ref_text: Optional[str] = None,
    ) -> TtsSynthesisResult:
        """
        Long tieng bam sat file phu de .srt/.vtt co san (SRT Dubbing):
        - Doc tung cue, neu dai hon khung thoi gian thi tang toc toi da 1.5x hoac day moc cau sau.
        - Xuat file WAV 48kHz va file .srt da dong bo moc thoi gian thuc te.
        """
        srt_in = Path(srt_input_path).resolve()
        if not srt_in.exists():
            raise FileNotFoundError(f"Khong tim thay file phu de dau vao: {srt_in}")
        cues = parse_srt_content(srt_in.read_text(encoding="utf-8"))
        if not cues:
            raise ValueError(f"File phu de khong co cue hop le: {srt_in}")

        chosen = self.select_active_adapter(require_cloning=(ref_audio is not None))
        synthesized_cues: List[Tuple[SrtCue, array.array]] = []

        with tempfile.TemporaryDirectory() as tmpdir:
            for idx, cue in enumerate(cues):
                tmp_wav = Path(tmpdir) / f"cue_{idx:04d}.wav"
                if chosen == "api":
                    res = self.api_adapter.generate(
                        text=cue.text,
                        out_audio_path=tmp_wav,
                        voice_id=voice_id,
                        speed=speed,
                        temperature=temperature,
                        use_pronunciation_dict=self.use_pronunciation_dict,
                        pron_dict=self.pron_dict,
                    )
                else:
                    res = self.headless_adapter.generate(
                        text=cue.text,
                        out_audio_path=tmp_wav,
                        voice_id=voice_id,
                        speed=speed,
                        temperature=temperature,
                        pron_dict=self.pron_dict,
                        ref_audio=ref_audio,
                        ref_text=ref_text,
                    )
                samples, sr = read_wav_float32(res.audio_path)
                if sr != TARGET_SAMPLE_RATE:
                    samples = resample_audio_float32(samples, sr, TARGET_SAMPLE_RATE)
                synthesized_cues.append((cue, samples))

        timeline_audio, synced_cues = lay_cues_on_timeline(
            synthesized_cues, sr=TARGET_SAMPLE_RATE, max_speedup=MAX_SRT_SPEEDUP
        )
        out_audio = Path(out_audio_path).resolve()
        _, duration = write_wav_48khz(timeline_audio, out_audio, orig_sr=TARGET_SAMPLE_RATE)

        srt_text = format_cues_to_srt(synced_cues)
        srt_out: Optional[Path] = None
        if out_srt_path is not None:
            srt_out = Path(out_srt_path).resolve()
            srt_out.parent.mkdir(parents=True, exist_ok=True)
            srt_out.write_text(srt_text, encoding="utf-8")

        cleanup_info = None
        if chosen == "api" and self.api_adapter.auto_cleanup_history:
            cleanup_info = cleanup_cit_history(
                max_age_hours=self.api_adapter.history_max_age_hours,
                max_total_mb=self.api_adapter.history_max_mb,
            )

        return TtsSynthesisResult(
            audio_path=str(out_audio),
            sample_rate=TARGET_SAMPLE_RATE,
            duration_seconds=round(duration, 3),
            adapter_used=f"{chosen}_srt_dubbing",
            srt_path=str(srt_out) if srt_out else None,
            srt_content=srt_text,
            cues=[
                {
                    "index": c.index,
                    "start": round(c.start_sec, 3),
                    "end": round(c.end_sec, 3),
                    "text": c.text,
                }
                for c in synced_cues
            ],
            cleanup_summary=cleanup_info,
        )
