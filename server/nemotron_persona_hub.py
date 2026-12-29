#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nemotron Persona Hub cho hệ thống Nova Server:
Kết nối trực tiếp kho 1.000.000 hồ sơ người Việt Nam (nvidia/Nemotron-Personas-Vietnam)
tại D:\Javis trợ Lý\data\nemotron_personas_vn\*.parquet vào:
1. Hệ thống Auto-Seeding 2 chiều (server/fb_seeding.py)
2. Hệ thống Top Comment Hijacking (server/fb_viral_commenter.py)
3. Bộ giả lập Focus Group / Khảo sát khách hàng & Chống văn mẫu AI.

Cơ chế tối ưu tốc độ:
- Sử dụng DuckDB đọc trực tiếp 11 phân đoạn Parquet (1.000.000 dòng) và nạp sẵn Pool bộ nhớ đệm
  (In-Memory Rolling Pool) theo từng phân khúc (Tech/B2B, Đời sống/Giao thông, Phụ nữ/Gia đình, Chung)
  để mỗi lần gọi từ luồng Seeding chỉ mất < 0.1ms, không bao giờ gây nghẽn I/O.
"""

from __future__ import annotations

import pathlib
import random
import re
import sys
import threading
from typing import Any, Dict, List, Optional

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data" / "nemotron_personas_vn"
PARQUET_GLOB = str(DATA_DIR / "*.parquet").replace("\\", "/")

FEMALE_NAME_HINTS = (
    "khánh linh", "ngọc anh", "thu hoài", "đức hạnh", "kim liên",
    "phương anh", "trang nhung", "trang moon", "trúc linh", "hương",
    "lan", "mai", "thảo", "hà", "vy", "nhung", "linh", "hoài", "hạnh",
)

_POOL_LOCK = threading.Lock()
_PERSONA_POOLS: Dict[str, List[Dict[str, Any]]] = {}


def is_dataset_available() -> bool:
    return DATA_DIR.exists() and any(DATA_DIR.glob("*.parquet"))


def infer_sex_from_seeder_name(name: str) -> Optional[str]:
    nm = (name or "").strip().lower()
    if not nm:
        return None
    if any(k in nm for k in FEMALE_NAME_HINTS):
        return "Nữ"
    return "Nam"


def _load_pool_from_duckdb(segment: str, pool_size: int = 120) -> List[Dict[str, Any]]:
    if not is_dataset_available():
        return []
    try:
        import duckdb

        shards = sorted(DATA_DIR.glob("*.parquet"))
        chosen_shards = random.sample(shards, k=min(2, len(shards)))
        shard_list_sql = "[" + ", ".join(f"'{str(s).replace(chr(92), '/')}'" for s in chosen_shards) + "]"

        con = duckdb.connect(database=":memory:")
        con.execute("SET enable_progress_bar = false;")
        where_sql = "age BETWEEN 20 AND 62"
        if segment == "tech_biz":
            where_sql = (
                "age BETWEEN 22 AND 48 AND zone = 'Đô Thị' AND ("
                "LOWER(occupation) LIKE '%kinh doanh%' OR LOWER(occupation) LIKE '%lập trình%' "
                "OR LOWER(occupation) LIKE '%kỹ sư%' OR LOWER(occupation) LIKE '%marketing%' "
                "OR LOWER(occupation) LIKE '%văn phòng%' OR LOWER(occupation) LIKE '%quản lý%' "
                "OR LOWER(occupation) LIKE '%kế toán%' OR LOWER(occupation) LIKE '%bán hàng%')"
            )
        elif segment == "women_family":
            where_sql = "sex = 'Nữ' AND age BETWEEN 24 AND 50"
        elif segment == "daily_life":
            where_sql = "age BETWEEN 22 AND 58"

        sql = f"""
            SELECT
                uuid, sex, age, marital_status, education_level,
                occupation, zone, region, persona, professional_persona,
                cultural_background, hobbies_and_interests_list
            FROM read_parquet({shard_list_sql})
            WHERE {where_sql}
            ORDER BY RANDOM()
            LIMIT {int(pool_size)}
        """
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        con.close()
        return rows
    except Exception as e:
        print(f"[nemotron_persona_hub] Pool load error ({segment}): {e}", file=sys.stderr)
        return []


def get_personas_for_segment(
    segment: str = "daily_life",
    count: int = 3,
    preferred_sexes: Optional[List[Optional[str]]] = None,
) -> List[Dict[str, Any]]:
    """Lấy danh sách Persona người Việt thật từ kho 1.000.000 hồ sơ theo phân khúc và giới tính tương ứng."""
    with _POOL_LOCK:
        pool = _PERSONA_POOLS.get(segment)
        if not pool or len(pool) < max(15, count * 2):
            pool = _load_pool_from_duckdb(segment, pool_size=150)
            _PERSONA_POOLS[segment] = pool

        if not pool:
            return []

        selected: List[Dict[str, Any]] = []
        used_uuids = set()

        for i in range(count):
            pref_sex = preferred_sexes[i] if (preferred_sexes and i < len(preferred_sexes)) else None
            candidates = [
                p for p in pool
                if p.get("uuid") not in used_uuids and (not pref_sex or p.get("sex") == pref_sex)
            ]
            if not candidates:
                candidates = [p for p in pool if p.get("uuid") not in used_uuids]
            if not candidates:
                candidates = pool
            pick = random.choice(candidates)
            used_uuids.add(pick.get("uuid"))
            selected.append(pick)

        return selected


def summarize_persona_for_prompt(p: Dict[str, Any], index: int = 1) -> str:
    """Rút gọn hồ sơ Nemotron thành 1 dòng mô tả súc tích để tiêm vào Prompt Grok."""
    sex = p.get("sex") or "Nam"
    age = p.get("age") or 30
    occ = p.get("occupation") or "Người đi làm"
    zone = p.get("zone") or "Đô Thị"
    region = p.get("region") or "Việt Nam"
    marital = p.get("marital_status") or ""

    # Trích 1 câu đặc trưng nhất từ persona hoặc professional_persona
    raw_trait = str(p.get("persona") or "").strip()
    sentences = [s.strip() for s in re.split(r"[.!?]+", raw_trait) if len(s.strip()) > 20]
    trait_short = sentences[1] if len(sentences) > 1 else (sentences[0] if sentences else "")
    if len(trait_short) > 140:
        trait_short = trait_short[:137] + "..."

    return (
        f"Người thứ {index} ({sex}, {age} tuổi, {marital}, nghề nghiệp: {occ}, sống tại {zone} - {region}; "
        f"nét tính cách/đời sống: {trait_short})"
    )


def build_seeding_persona_context_block(
    target_page_name: str,
    satellite_pages: List[Dict[str, Any]],
) -> str:
    """Tạo khối ngữ cảnh nhân vật từ 1.000.000 hồ sơ Nemotron-Personas-Vietnam cho dàn Seeder."""
    t_low = (target_page_name or "").lower()
    if "novatv01" in t_low or "công nghệ" in t_low or "kinh doanh" in t_low or "cafebiz" in t_low or "genk" in t_low:
        segment = "tech_biz"
    elif "mị" in t_low or "eva" in t_low or "afamily" in t_low:
        segment = "women_family"
    else:
        segment = "daily_life"

    pref_sexes = [infer_sex_from_seeder_name(str(p.get("name") or "")) for p in satellite_pages]
    personas = get_personas_for_segment(segment=segment, count=len(satellite_pages), preferred_sexes=pref_sexes)
    if not personas:
        return ""

    lines = [
        "HỒ SƠ TÂM LÝ & NHÂN KHẨU HỌC CỦA CÁC ĐỘC GIẢ BÌNH LUẬN (trích từ dữ liệu dân số Nemotron-Personas-Vietnam - hãy nhập vai ngầm vào đúng lứa tuổi, trải nghiệm sống và khẩu khí của từng người, nhưng TUYỆT ĐỐI KHÔNG tự giới thiệu tuổi/nghề nghiệp lộ liễu trong câu bình luận):"
    ]
    for idx, p in enumerate(personas, 1):
        lines.append("  * " + summarize_persona_for_prompt(p, index=idx))
    return "\n".join(lines) + "\n"
