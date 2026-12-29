import asyncio
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
sys.path.insert(0, str(SERVER_DIR))

import van_dam_drive_video_producer as prod
import van_dam_trung_hoa_curator as vd_curator

async def main():
    print("[1] Loading history...", flush=True)
    hist = vd_curator.load_history()
    print(f"[2] Loaded history with {len(hist.get('published_posts', []))} posts.", flush=True)

    print("[3] Producing auto narrated drive reel...", flush=True)
    res = await prod.produce_auto_narrated_drive_reel(hist=hist)
    print(f"[4] Production status: {res.get('ok')}", flush=True)
    if not res.get("ok"):
        print("Error:", res.get("error"), flush=True)
        return

    spec = res.get("spec", {})
    curated = spec.get("curated_assets", [])
    print(f"[5] Curated assets count: {len(curated)}", flush=True)
    for i, a in enumerate(curated):
        print(f"  Shot {i+1}: ID={a.get('id')}, name={a.get('name')}, role={a.get('shot_role')}, score={a.get('scenic_score')}", flush=True)
        print(f"    Visual: {a.get('visual_summary')}", flush=True)

    print("\nTitle:", spec.get("title"), flush=True)
    print("Caption lead:", spec.get("caption")[:150], "...", flush=True)
    segments = spec.get("segments", [])
    for idx, seg in enumerate(segments):
        print(f"\nSegment {idx+1}:", flush=True)
        print(f"  Voice: {seg.get('voice')}", flush=True)
        for s in seg.get("shots", []):
            print(f"    asset_idx: {s.get('asset_idx')}, frac: {s.get('frac')}, title: {s.get('title_lines')}", flush=True)

    folder_name = spec.get("folder_path") or "vandam_reel"
    import re
    slug = re.sub(r"[^a-zA-Z0-9_]+", "_", folder_name.lower()).strip("_")
    out_mp4 = Path(f"C:/Users/Admin/Desktop/Nova/brains/Brain Default/attachments/vandam_reel_{slug}.mp4")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    print(f"\n[6] Rendering video to {out_mp4}...", flush=True)
    render_res = await prod.render_itinerary_reel(spec=spec, out_mp4=out_mp4)
    print(f"[7] Render result: {render_res.get('ok')}", flush=True)
    if render_res.get("ok"):
        print(f"Rendered file size: {out_mp4.stat().st_size / 1024 / 1024:.2f} MB", flush=True)
        dur = prod.vbee_tts.get_audio_duration(out_mp4)
        print(f"Video duration: {dur:.1f}s", flush=True)
        spec_path = Path("C:/Users/Admin/Desktop/Nova/data/clients/van_dam_trung_hoa/media/test_spec.json")
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        print("[8] All done successfully!", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
