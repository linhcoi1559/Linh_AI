import asyncio
import json
import math
import os
import random
import struct
import subprocess
import sys
import wave

sys.path.insert(0, r"D:\Javis trợ Lý\.agents\skills\nova-recruitment-video\scripts")
from vbee_tts import convert_text_to_speech

SCRATCH = r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33\scratch"
AUDIO_DIR = os.path.join(SCRATCH, "conchaser_v3_audio")
os.makedirs(AUDIO_DIR, exist_ok=True)
SFX_SRC = r"D:\Javis trợ Lý\.agents\skills\form-video-tin-tuc-1\assets\audio\sfx"

# 6 Voiceover Segments mapped across our 10 Cinematic Shots:
SEGMENTS = [
    {
        "id": 1,
        "text": "Một sáng thức dậy, tôi bỗng có khả năng nhìn thấy ai đang nói xấu sau lưng mình. Ban đầu, tôi tưởng năng lực này chẳng có tác dụng gì.",
        # Covers Shot 1 (Bedroom Wide Wake-up) & Shot 2 (Bedroom Medium Profile Shrug)
    },
    {
        "id": 2,
        "text": "Cho đến khi tôi bước vào trường. Hàng loạt biểu tượng màu đỏ lơ lửng trên đầu đám bạn học khắp hành lang!",
        # Covers Shot 3 (1-Point Corridor Walk) & Shot 4 (Wide Locker Hallway with 10 Students)
    },
    {
        "id": 3,
        "text": "Người bạn thân vẫy tay chào tôi cũng có. Thậm chí cậu bạn vừa mượn cây bút chì của tôi hôm qua cũng có một cái!",
        # Covers Shot 5 (Whip-Pan Close-up Blue Hoodie Waving) & Shot 6 (Whip-Pan Green Shirt MY PENCIL)
    },
    {
        "id": 4,
        "text": "Và khi tôi bước tới bàn ăn quen thuộc ở căng tin, tất cả những người ngồi đó đều đang phát sáng màu đỏ rực!",
        # Covers Shot 7 (Cafeteria Wide Master Shot) & Shot 8 (Cafeteria Lunch Table 5 Friends Group Shot)
    },
    {
        "id": 5,
        "text": "Ngoại trừ duy nhất một cô gái ngồi góc phòng, người mà cả trường đều xa lánh.",
        # Covers Shot 9 (Camera Pan Right to Outcast Girl with NO SYMBOL)
    },
    {
        "id": 6,
        "text": "Nhưng kỳ lạ nhất là... chỉ ba tuần sau, chính cô gái đó cũng phản bội tôi, và thay đổi mọi thứ mãi mãi!",
        # Covers Shot 10A (Locker Bokeh Close-up Reaction) & Shot 10B (Crimson Rim-Lit Locker Climax THREE WEEKS LATER)
    }
]

VOICE = "n_hanoi_male_nhabaohoangnam_news_vc"

async def gen_tts():
    for s in SEGMENTS:
        mp3_path = os.path.join(AUDIO_DIR, f"vo_{s['id']}.mp3")
        wav_path = os.path.join(AUDIO_DIR, f"vo_{s['id']}.wav")
        res = await convert_text_to_speech(
            s["text"],
            voice_code=VOICE,
            speed_rate=1.08,
            output_path=mp3_path,
            auto_fit=False
        )
        if not res.get("ok"):
            raise RuntimeError(f"Vbee error on seg {s['id']}: {res.get('error')}")
        subprocess.run([
            "ffmpeg", "-y", "-i", mp3_path,
            "-ar", "44100", "-ac", "1", wav_path
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def get_wav_samples(wav_path):
    with wave.open(wav_path, "rb") as wf:
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
        samples = list(struct.unpack(f"<{n_frames}h", raw))
        return [x / 32768.0 for x in samples]

def load_sfx_mono(filename):
    path = os.path.join(SFX_SRC, filename)
    if not os.path.isfile(path):
        return []
    tmp_wav = os.path.join(AUDIO_DIR, f"_tmp_{filename}")
    subprocess.run([
        "ffmpeg", "-y", "-i", path, "-ar", "44100", "-ac", "1", tmp_wav
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return get_wav_samples(tmp_wav)

def overlay_sfx(left, right, sfx_samples, time_sec, vol_l=0.40, vol_r=0.40):
    sr = 44100
    idx0 = int(time_sec * sr)
    for k, v in enumerate(sfx_samples):
        if 0 <= idx0 + k < len(left):
            left[idx0 + k] += v * vol_l
            right[idx0 + k] += v * vol_r

def synth_piano_note(freq, dur, sr=44100):
    n = int(dur * sr)
    out = [0.0] * n
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 7.5) * (1.0 - math.exp(-t * 180.0))
        val = (
            math.sin(2 * math.pi * freq * t) * 0.58 +
            math.sin(2 * math.pi * (freq * 2.0) * t) * 0.26 * math.exp(-t * 10.0) +
            math.sin(2 * math.pi * (freq * 3.0) * t) * 0.12 * math.exp(-t * 14.0) +
            math.sin(2 * math.pi * (freq * 4.0) * t) * 0.04 * math.exp(-t * 20.0)
        )
        out[i] = val * env
    return out

def synth_footstep(sr=44100):
    n = int(0.11 * sr)
    out = [0.0] * n
    rng = random.Random(42)
    for i in range(n):
        t = i / sr
        thump = math.sin(2 * math.pi * (135.0 - t * 650.0) * t) * math.exp(-t * 48.0) * 0.65
        scuff = (rng.random() * 2.0 - 1.0) * math.exp(-t * 65.0) * 0.35
        out[i] = thump + scuff
    return out

def synth_bird_chirp(sr=44100):
    n = int(0.45 * sr)
    out = [0.0] * n
    for i in range(n):
        t = i / sr
        if t < 0.16:
            f = 2400.0 + 900.0 * math.sin(2 * math.pi * 14.0 * t)
            env = math.sin(math.pi * (t / 0.16))
            out[i] = math.sin(2 * math.pi * f * t) * env * 0.25
        elif 0.22 <= t < 0.40:
            t2 = t - 0.22
            f = 2650.0 + 1100.0 * math.sin(2 * math.pi * 12.0 * t2)
            env = math.sin(math.pi * (t2 / 0.18))
            out[i] = math.sin(2 * math.pi * f * t2) * env * 0.28
    return out

def build_master():
    asyncio.run(gen_tts())
    sr = 44100
    cur_t = 0.35
    seg_timings = []
    vo_tracks = []
    full_lip_env = []

    for s in SEGMENTS:
        wav_path = os.path.join(AUDIO_DIR, f"vo_{s['id']}.wav")
        samples = get_wav_samples(wav_path)
        while len(samples) > int(0.12 * sr) and abs(samples[-1]) < 0.004:
            samples.pop()
        dur = len(samples) / sr
        seg_dur = round(dur + 0.42, 3)
        start_t = round(cur_t, 3)
        end_t = round(cur_t + seg_dur, 3)
        seg_timings.append({
            "id": s["id"],
            "text": s["text"],
            "start": start_t,
            "end": end_t,
            "vo_dur": round(dur, 3),
            "duration": seg_dur
        })
        vo_tracks.append((int(start_t * sr), samples))
        cur_t = end_t

    total_dur = round(cur_t + 0.75, 3)
    total_samples = int(total_dur * sr)
    fps = 30
    total_frames = int(total_dur * fps)

    # Build global 30fps lip-sync envelope across the entire timeline
    mono_vo = [0.0] * total_samples
    for start_sample, samples in vo_tracks:
        for k, v in enumerate(samples):
            if start_sample + k < total_samples:
                mono_vo[start_sample + k] = v

    for fi in range(total_frames + 2):
        i0 = int((fi / fps) * sr)
        i1 = min(total_samples, int(((fi + 1) / fps) * sr))
        if i1 > i0:
            rms = math.sqrt(sum(x * x for x in mono_vo[i0:i1]) / (i1 - i0))
            full_lip_env.append(round(min(1.0, rms * 5.2), 3))
        else:
            full_lip_env.append(0.0)

    # Map the 10 Cinematic Shots to exact start/end times based on our 6 voiceover segments:
    # Seg 1 -> Shot 1 (Bedroom Wide 0..52%) & Shot 2 (Bedroom Medium Profile Bokeh 52..100%)
    # Seg 2 -> Shot 3 (1-Point Corridor Walk 0..46%) & Shot 4 (Wide Locker Hallway 46..100%)
    # Seg 3 -> Shot 5 (Whip-Pan 1: Blue Hoodie Waving 0..48%) & Shot 6 (Whip-Pan 2: Green Hoodie MY PENCIL 48..100%)
    # Seg 4 -> Shot 7 (Cafeteria Wide Master Shot 0..45%) & Shot 8 (Cafeteria Lunch Table 5 Friends Group Shot 45..100%)
    # Seg 5 -> Shot 9 (Camera Pan Right to Outcast Girl NO SYMBOL 0..100%)
    # Seg 6 -> Shot 10 (Locker Bokeh Close-up Reaction 0..48%) & Shot 11 (Crimson Rim-Lit Locker Climax THREE WEEKS LATER 48..100%)
    s1, s2, s3, s4, s5, s6 = seg_timings
    shots = [
        {"shot": 1,  "name": "Bedroom Wide Wake-Up",       "start": 0.0,                           "end": round(s1["start"] + s1["duration"] * 0.52, 3)},
        {"shot": 2,  "name": "Bedroom Profile Bokeh",      "start": round(s1["start"] + s1["duration"] * 0.52, 3), "end": s1["end"]},
        {"shot": 3,  "name": "Corridor 1-Point Walk",      "start": s2["start"],                   "end": round(s2["start"] + s2["duration"] * 0.45, 3)},
        {"shot": 4,  "name": "Locker Hallway Wide",        "start": round(s2["start"] + s2["duration"] * 0.45, 3), "end": s2["end"]},
        {"shot": 5,  "name": "Whip-Pan Friend Waving",     "start": s3["start"],                   "end": round(s3["start"] + s3["duration"] * 0.46, 3)},
        {"shot": 6,  "name": "Whip-Pan My Pencil",         "start": round(s3["start"] + s3["duration"] * 0.46, 3), "end": s3["end"]},
        {"shot": 7,  "name": "Cafeteria Master Wide",      "start": s4["start"],                   "end": round(s4["start"] + s4["duration"] * 0.44, 3)},
        {"shot": 8,  "name": "Cafeteria Lunch Table Group","start": round(s4["start"] + s4["duration"] * 0.44, 3), "end": s4["end"]},
        {"shot": 9,  "name": "Pan Right Outcast Girl",     "start": s5["start"],                   "end": s5["end"]},
        {"shot": 10, "name": "Locker Bokeh Reaction",      "start": s6["start"],                   "end": round(s6["start"] + s6["duration"] * 0.48, 3)},
        {"shot": 11, "name": "Crimson Locker Climax",      "start": round(s6["start"] + s6["duration"] * 0.48, 3), "end": total_dur}
    ]

    left = [0.0] * total_samples
    right = [0.0] * total_samples

    # 1. Synthesize ConChaser Sneaky Mystery Piano + Upright Bass + Snare Groove
    beat_sec = 60.0 / 116.0
    eighth_sec = beat_sec / 2.0
    riff_notes = [
        (0, 659.25, 0.22), (1, 622.25, 0.22), (2, 659.25, 0.28), (3, 523.25, 0.22),
        (4, 587.33, 0.25), (5, 523.25, 0.22), (6, 440.00, 0.42),
        (8, 523.25, 0.22), (9, 493.88, 0.22), (10, 523.25, 0.28), (11, 440.00, 0.22),
        (12, 493.88, 0.25), (13, 415.30, 0.25), (14, 440.00, 0.45),
    ]
    bass_notes = [
        (0, 110.00, 0.45), (2, 164.81, 0.45), (4, 146.83, 0.45), (6, 110.00, 0.45),
        (8, 130.81, 0.45), (10, 123.47, 0.45), (12, 164.81, 0.45), (14, 110.00, 0.45),
    ]
    bar2_dur = 16 * eighth_sec
    pause_start = s5["start"] + 0.3
    pause_end = s5["end"] - 0.2

    rng = random.Random(101)
    cur_bar_t = 0.2
    while cur_bar_t < total_dur:
        for step_i, freq, ndur in riff_notes:
            nt = cur_bar_t + step_i * eighth_sec
            if pause_start <= nt <= pause_end:
                continue
            samples_n = synth_piano_note(freq, ndur, sr)
            overlay_sfx(left, right, samples_n, nt, 0.14, 0.11)
            if step_i in (0, 6, 14):
                samples_hi = synth_piano_note(freq * 2.0, ndur * 0.8, sr)
                overlay_sfx(left, right, samples_hi, nt + 0.008, 0.045, 0.065)

        for step_i, freq, ndur in bass_notes:
            nt = cur_bar_t + step_i * eighth_sec
            if pause_start <= nt <= pause_end:
                continue
            samples_b = synth_piano_note(freq, ndur, sr)
            overlay_sfx(left, right, samples_b, nt, 0.19, 0.19)

        for beat_i in range(8):
            bt = cur_bar_t + beat_i * beat_sec
            if pause_start <= bt <= pause_end:
                continue
            idx_b = int(bt * sr)
            if beat_i % 2 == 0:
                for k in range(int(0.12 * sr)):
                    if idx_b + k < total_samples:
                        tk = k / sr
                        kick = math.sin(2 * math.pi * (120.0 - tk * 550.0) * tk) * math.exp(-tk * 32.0) * 0.16
                        left[idx_b + k] += kick
                        right[idx_b + k] += kick
            else:
                for k in range(int(0.09 * sr)):
                    if idx_b + k < total_samples:
                        tk = k / sr
                        body = math.sin(2 * math.pi * 210.0 * tk) * math.exp(-tk * 55.0) * 0.10
                        snap = (rng.random() * 2.0 - 1.0) * math.exp(-tk * 45.0) * 0.09
                        left[idx_b + k] += body + snap
                        right[idx_b + k] += body + snap
        cur_bar_t += bar2_dur

    # 2. Layer Real Extracted Reference Stereo Bed
    ref_bed_wav = os.path.join(SCRATCH, "ref_bed_clean.wav")
    if os.path.isfile(ref_bed_wav):
        ref_bed_samples = get_wav_samples(ref_bed_wav)
        for i in range(min(total_samples, len(ref_bed_samples))):
            left[i] += ref_bed_samples[i] * 0.22
            right[i] += ref_bed_samples[i] * 0.20

    # 3. Studio SFX across all 11 Shots!
    sfx_whoosh_fast = load_sfx_mono("whoosh_fast.wav")
    sfx_whoosh_deep = load_sfx_mono("whoosh_deep.wav")
    sfx_whoosh_long = load_sfx_mono("whoosh_long.wav")
    sfx_pop = load_sfx_mono("pop.wav")
    sfx_notif1 = load_sfx_mono("notif_1.wav")
    sfx_notif2 = load_sfx_mono("notif_2.wav")
    sfx_notif3 = load_sfx_mono("notif_3.wav")
    sfx_confirm1 = load_sfx_mono("confirm_1.wav")
    sfx_confirm2 = load_sfx_mono("confirm_2.wav")
    sfx_ping = load_sfx_mono("glass_ping.wav")
    sfx_slide = load_sfx_mono("card_slide.wav")
    sfx_bong = load_sfx_mono("bong.wav")
    sfx_impact = load_sfx_mono("impact.wav")
    sfx_sparkle = load_sfx_mono("sparkle.wav")
    sfx_rise = load_sfx_mono("rise.wav")
    sfx_chime_grand = load_sfx_mono("chime_grand.wav")
    sfx_step = synth_footstep(sr)
    sfx_birds = synth_bird_chirp(sr)
    notifs = [sfx_notif1, sfx_notif2, sfx_notif3, sfx_confirm1, sfx_confirm2]

    # Shot 1 & 2: Bedroom Morning Birds + Eye Blink Ping + Shrug Cloth Slide
    overlay_sfx(left, right, sfx_birds, 0.15, 0.38, 0.32)
    overlay_sfx(left, right, sfx_ping, 1.45, 0.35, 0.35)
    overlay_sfx(left, right, sfx_slide, shots[1]["start"], 0.38, 0.38)

    # Shot 3: Corridor Walk Footsteps + First Red Bubbles
    overlay_sfx(left, right, sfx_whoosh_deep, shots[2]["start"] - 0.05, 0.45, 0.45)
    for st_i in range(6):
        overlay_sfx(left, right, sfx_step, shots[2]["start"] + 0.15 + st_i * 0.38, 0.36, 0.32)
    overlay_sfx(left, right, sfx_pop, shots[2]["start"] + 0.8, 0.42, 0.42)
    overlay_sfx(left, right, sfx_pop, shots[2]["start"] + 1.2, 0.42, 0.42)

    # Shot 4: Locker Hallway Wide — Cascade of Red Symbols Popping Up!
    overlay_sfx(left, right, sfx_whoosh_fast, shots[3]["start"] - 0.05, 0.42, 0.42)
    for b_i in range(6):
        t_p = shots[3]["start"] + 0.20 + b_i * 0.32
        overlay_sfx(left, right, sfx_pop, t_p, 0.44, 0.44)
        overlay_sfx(left, right, notifs[b_i % len(notifs)], t_p + 0.02, 0.28, 0.28)

    # Shot 5: Whip-Pan to Waving Friend
    overlay_sfx(left, right, sfx_whoosh_fast, shots[4]["start"] - 0.05, 0.48, 0.48)
    overlay_sfx(left, right, sfx_pop, shots[4]["start"] + 0.35, 0.50, 0.50)
    overlay_sfx(left, right, sfx_confirm1, shots[4]["start"] + 0.38, 0.38, 0.38)

    # Shot 6: Whip-Pan to MY PENCIL Guy
    overlay_sfx(left, right, sfx_whoosh_fast, shots[5]["start"] - 0.05, 0.48, 0.48)
    overlay_sfx(left, right, sfx_slide, shots[5]["start"] + 0.25, 0.38, 0.38)
    overlay_sfx(left, right, sfx_pop, shots[5]["start"] + 0.55, 0.50, 0.50)
    overlay_sfx(left, right, sfx_notif2, shots[5]["start"] + 0.58, 0.38, 0.38)

    # Shot 7: Cafeteria Master Wide Shot
    overlay_sfx(left, right, sfx_whoosh_deep, shots[6]["start"] - 0.05, 0.46, 0.46)
    for st_i in range(4):
        overlay_sfx(left, right, sfx_step, shots[6]["start"] + 0.2 + st_i * 0.40, 0.32, 0.32)

    # Shot 8: Cafeteria Lunch Table 5 Friends Group Shot — 5 Red Bubbles Pop & Glow!
    overlay_sfx(left, right, sfx_impact, shots[7]["start"], 0.42, 0.42)
    for b_i in range(5):
        t_p = shots[7]["start"] + 0.22 + b_i * 0.28
        overlay_sfx(left, right, sfx_pop, t_p, 0.46, 0.46)
        overlay_sfx(left, right, notifs[b_i], t_p + 0.02, 0.32, 0.32)
    overlay_sfx(left, right, sfx_rise, shots[7]["end"] - 0.85, 0.40, 0.40)

    # Shot 9: Camera Pan Right to Outcast Girl ("NO SYMBOL") — Music Pause + Bass Drop!
    overlay_sfx(left, right, sfx_whoosh_long, shots[8]["start"] - 0.05, 0.46, 0.46)
    overlay_sfx(left, right, sfx_bong, shots[8]["start"] + 0.45, 0.52, 0.52)
    overlay_sfx(left, right, sfx_ping, shots[8]["start"] + 1.10, 0.42, 0.42)

    # Shot 10 & 11: Locker Bokeh Reaction -> Crimson Rim-Lit Climax ("THREE WEEKS LATER")
    overlay_sfx(left, right, sfx_whoosh_fast, shots[9]["start"] - 0.05, 0.42, 0.42)
    for tk_i in range(6):
        t_tick = shots[9]["start"] + 0.2 + tk_i * 0.45
        idx0 = int(t_tick * sr)
        freq = 1150.0 if tk_i % 2 == 0 else 920.0
        for k in range(int(0.03 * sr)):
            if idx0 + k < total_samples:
                tk = k / sr
                val = math.sin(2 * math.pi * freq * tk) * math.exp(-tk * 130.0) * 0.12
                left[idx0 + k] += val
                right[idx0 + k] += val

    overlay_sfx(left, right, sfx_rise, shots[10]["start"] - 0.5, 0.45, 0.45)
    overlay_sfx(left, right, sfx_impact, shots[10]["start"], 0.55, 0.55)
    overlay_sfx(left, right, sfx_bong, shots[10]["start"] + 0.05, 0.48, 0.48)
    overlay_sfx(left, right, sfx_chime_grand, shots[10]["end"] - 1.4, 0.44, 0.44)

    # 4. Mix Voiceover Upfront
    for start_sample, samples in vo_tracks:
        for k, v in enumerate(samples):
            idx = start_sample + k
            if idx < total_samples:
                duck = 0.52 if abs(v) > 0.02 else 0.82
                left[idx] = left[idx] * duck + v * 0.96
                right[idx] = right[idx] * duck + v * 0.96

    # Fade out last 1.0s
    fade_samples = int(1.0 * sr)
    for i in range(fade_samples):
        idx = total_samples - 1 - i
        if idx >= 0:
            g = i / fade_samples
            left[idx] *= g
            right[idx] *= g

    master_wav = os.path.join(AUDIO_DIR, "conchaser_master_v3.wav")
    with wave.open(master_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        buf = bytearray()
        for l_val, r_val in zip(left, right):
            l_c = max(-0.98, min(0.98, math.tanh(l_val * 1.18)))
            r_c = max(-0.98, min(0.98, math.tanh(r_val * 1.18)))
            buf += struct.pack("<hh", int(l_c * 32767), int(r_c * 32767))
        wf.writeframes(buf)

    meta = {
        "total_duration": total_dur,
        "fps": fps,
        "total_frames": total_frames,
        "shots": shots,
        "lip_env": full_lip_env
    }
    meta_path = os.path.join(AUDIO_DIR, "timeline_v3.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"V3 Audio & 11-Shot Timeline generated: {total_dur}s ({total_frames} frames)")
    for sh in shots:
        print(f"  Shot {sh['shot']:2d} ({sh['name']}): {sh['start']}s -> {sh['end']}s")

if __name__ == "__main__":
    build_master()
