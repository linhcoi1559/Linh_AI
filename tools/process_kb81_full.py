import os
import sys
import glob
import subprocess
import json
from pathlib import Path

# Add tools and server to sys.path
sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\tools")
from drive_uploader import upload_file_to_drive

def get_clip_list():
    # 1. Check C:/Users/Admin/Desktop/Nova\data\kb81_clips
    clip_dir = Path(r"C:/Users/Admin/Desktop/Nova\data\kb81_clips")
    clips = sorted(list(clip_dir.glob("*.mp4")))
    if len(clips) == 8:
        print(f"Found 8 clips in {clip_dir}")
        return clips
        
    # 2. Check Downloads folder for recent mp4 files
    dl_dir = Path(r"C:\Users\AZURE\Downloads")
    dl_clips = sorted(list(dl_dir.glob("*.mp4")), key=os.path.getmtime, reverse=True)
    # Check if there are 8 recent clips from today
    # Filter files created today
    today_clips = [c for c in dl_clips if "nologo" not in c.name.lower()]
    print(f"Found {len(clips)} in kb81_clips, {len(today_clips)} non-nologo clips in Downloads.")
    return clips if len(clips) > 0 else today_clips[:8]

def run_concat(clips, output_path, bgm_path=r"D:\mẹ chồng nàng dâu\\Nhạc nền dâu.mp4"):
    print(f"\n--- CONCATENATING {len(clips)} CLIPS ---")
    for idx, c in enumerate(clips):
        print(f"Clip {idx+1}: {c}")

    temp_dir = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\scratch")
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    # Write concat list
    concat_list_file = temp_dir / "kb81_concat_list.txt"
    with open(concat_list_file, "w", encoding="utf-8") as f:
        for c in clips:
            f.write(f"file '{str(c).replace('\\', '/')}'\n")

    # Step 1: Concat video + original audio with normalization to 1080x1920
    temp_concat_video = temp_dir / "kb81_temp_concat.mp4"
    
    # We use filter_complex to scale/pad all clips to 1080x1920 30fps and concat
    filter_inputs = ""
    filter_concat = ""
    for i in range(len(clips)):
        filter_inputs += f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v{i}];"
        filter_concat += f"[v{i}][{i}:a]"
    filter_concat += f"concat=n={len(clips)}:v=1:a=1[vcat][acat]"
    full_filter = filter_inputs + filter_concat
    
    input_args = []
    for c in clips:
        input_args.extend(["-i", str(c)])
        
    cmd_concat = [
        "ffmpeg", "-y",
        *input_args,
        "-filter_complex", full_filter,
        "-map", "[vcat]",
        "-map", "[acat]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(temp_concat_video)
    ]
    
    print("\nRunning FFmpeg concat & scale to 1080x1920...")
    res = subprocess.run(cmd_concat, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print("FFmpeg error:", res.stderr)
        raise RuntimeError("Concat failed")
        
    print(f"Concat video created at: {temp_concat_video}")
    
    # Get total duration
    probe_cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(temp_concat_video)
    ]
    dur_str = subprocess.check_output(probe_cmd, text=True).strip()
    duration = float(dur_str)
    print(f"Total video duration: {duration:.2f} seconds")

    # Step 2: Mix BGM if exists
    final_output = Path(output_path)
    final_output.parent.mkdir(parents=True, exist_ok=True)
    
    if Path(bgm_path).exists():
        print(f"Mixing BGM: {bgm_path} (volume 0.15, fadeout at {duration-2.5:.2f}s)")
        # BGM audio filter: loop, lower volume, fade in and fade out
        bgm_filter = (
            f"[1:a]aloop=loop=-1:size=2e+09,volume=0.15,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={max(0, duration-2.5):.2f}:d=2.5[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )
        cmd_mix = [
            "ffmpeg", "-y",
            "-i", str(temp_concat_video),
            "-i", bgm_path,
            "-filter_complex", bgm_filter,
            "-map", "0:v",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            str(final_output)
        ]
        res_mix = subprocess.run(cmd_mix, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res_mix.returncode != 0:
            print("Mixing error, fallback to direct copy:", res_mix.stderr)
            import shutil
            shutil.copy2(temp_concat_video, final_output)
    else:
        import shutil
        shutil.copy2(temp_concat_video, final_output)
        
    print(f"\n Master output generated: {final_output}")
    print(f"Size: {final_output.stat().st_size / (1024*1024):.2f} MB")
    return str(final_output)

if __name__ == "__main__":
    clips = get_clip_list()
    if len(clips) < 8:
        print(f"Chưa đủ 8 clip (hiện có {len(clips)} clip).")
        print("Vui lòng tải 8 clip về Downloads hoặc thả vào: C:/Users/Admin/Desktop/Nova\\data\\kb81_clips")
        sys.exit(1)
        
    out = r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\exports\Dau_Moi_Vao_Nghe_KB81_STT199_Full_Flow.mp4"
    final_file = run_concat(clips[:8], out)
    
    # Upload to Google Drive STT 199
    drive_folder = "1lUMB4RphZ2ruFb9U0mTLrXviPAJH4kcZ"
    print(f"\nUploading to Google Drive folder: {drive_folder}...")
    upload_res = upload_file_to_drive(final_file, drive_folder)
    print("\nHoàn tất! Link Drive:", upload_res.get("webViewLink"))
