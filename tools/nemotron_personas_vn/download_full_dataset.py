#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tải toàn bộ 11 phân đoạn Parquet (1.000.000 hồ sơ = 2.25 GB) của bộ dữ liệu
nvidia/Nemotron-Personas-Vietnam về D:\Javis trợ Lý\data\nemotron_personas_vn\
với cơ chế đa luồng (multi-threaded) + hỗ trợ resume nếu đứt mạng.
"""

import concurrent.futures
import json
import os
import pathlib
import time
import urllib.request

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "nemotron_personas_vn"
PARQUET_API_URL = "https://datasets-server.huggingface.co/parquet?dataset=nvidia/Nemotron-Personas-Vietnam"


def fetch_shard_list() -> list[dict]:
    req = urllib.request.Request(PARQUET_API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("parquet_files", [])


def download_shard(shard: dict) -> tuple[str, int, float]:
    fname = shard["filename"]
    url = shard["url"]
    expected_size = int(shard["size"])
    target_path = DATA_DIR / fname
    temp_path = DATA_DIR / f"{fname}.part"

    if target_path.exists() and target_path.stat().st_size == expected_size:
        return fname, expected_size, 0.0

    t0 = time.time()
    existing_size = temp_path.stat().st_size if temp_path.exists() else 0
    headers = {"User-Agent": "Mozilla/5.0"}
    mode = "wb"
    if 0 < existing_size < expected_size:
        headers["Range"] = f"bytes={existing_size}-"
        mode = "ab"
    else:
        existing_size = 0

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp, open(temp_path, mode) as out_f:
        while True:
            chunk = resp.read(1024 * 1024 * 4)  # 4 MB chunk
            if not chunk:
                break
            out_f.write(chunk)

    final_sz = temp_path.stat().st_size
    if final_sz != expected_size:
        raise RuntimeError(f"Shard {fname} size mismatch: got {final_sz}, expected {expected_size}")

    if target_path.exists():
        target_path.unlink()
    temp_path.rename(target_path)
    dt = time.time() - t0
    return fname, final_sz, dt


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    shards = fetch_shard_list()
    print(f"Found {len(shards)} Parquet shards for nvidia/Nemotron-Personas-Vietnam.")
    t_start = time.time()

    total_bytes = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        future_map = {pool.submit(download_shard, s): s["filename"] for s in shards}
        for fut in concurrent.futures.as_completed(future_map):
            fname = future_map[fut]
            fname_done, sz, dt = fut.result()
            total_bytes += sz
            speed = (sz / 1e6 / dt) if dt > 0 else 0.0
            status = "SKIPPED (already downloaded)" if dt == 0.0 else f"DOWNLOADED in {dt:.1f}s ({speed:.1f} MB/s)"
            print(f"  [OK] {fname_done} ({sz/1e6:.1f} MB) -> {status}", flush=True)

    total_dt = time.time() - t_start
    print(f"\nALL {len(shards)} SHARDS READY! Total: {total_bytes/1e9:.2f} GB in {total_dt:.1f}s")
    print(f"Location: {DATA_DIR}")


if __name__ == "__main__":
    main()
