#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bộ máy truy vấn & trích xuất trực tiếp trên 1.000.000 hồ sơ người Việt
từ bộ dữ liệu nvidia/Nemotron-Personas-Vietnam (lưu tại D:\Javis trợ Lý\data\nemotron_personas_vn\*.parquet).

Hỗ trợ:
1. Thống kê tổng quan (theo vùng miền, tỉnh/thành phố, nhóm tuổi, giới tính, nghề nghiệp, trình độ học vấn).
2. Lọc & lấy mẫu ngẫu nhiên hồ sơ theo bất kỳ tiêu chí nào (tuổi, giới tính, tỉnh/thành, nghề nghiệp, từ khóa).
3. Xuất danh sách Persona phục vụ Seeding 2 chiều, Focus Group test quảng cáo hoặc Humanizer.
"""

import argparse
import json
import pathlib
import sys
from typing import Any

import duckdb

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "nemotron_personas_vn"
PARQUET_GLOB = str(DATA_DIR / "*.parquet").replace("\\", "/")


def get_connection() -> duckdb.DuckDBPyConnection:
    shards = list(DATA_DIR.glob("*.parquet"))
    if not shards:
        raise FileNotFoundError(
            f"Chưa tìm thấy file Parquet nào trong {DATA_DIR}. Hãy chạy download_full_dataset.py trước."
        )
    return duckdb.connect(database=":memory:")


def get_dataset_summary() -> dict[str, Any]:
    con = get_connection()
    total_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{PARQUET_GLOB}')").fetchone()[0]
    by_region = con.execute(
        f"SELECT region, COUNT(*) AS cnt FROM read_parquet('{PARQUET_GLOB}') GROUP BY region ORDER BY cnt DESC"
    ).fetchall()
    by_sex = con.execute(
        f"SELECT sex, COUNT(*) AS cnt FROM read_parquet('{PARQUET_GLOB}') GROUP BY sex ORDER BY cnt DESC"
    ).fetchall()
    top_zones = con.execute(
        f"SELECT zone, COUNT(*) AS cnt FROM read_parquet('{PARQUET_GLOB}') GROUP BY zone ORDER BY cnt DESC LIMIT 15"
    ).fetchall()
    top_occupations = con.execute(
        f"SELECT occupation, COUNT(*) AS cnt FROM read_parquet('{PARQUET_GLOB}') GROUP BY occupation ORDER BY cnt DESC LIMIT 15"
    ).fetchall()
    age_stats = con.execute(
        f"SELECT MIN(age), CAST(AVG(age) AS INT), MAX(age) FROM read_parquet('{PARQUET_GLOB}')"
    ).fetchone()

    return {
        "total_personas": total_rows,
        "num_parquet_shards": len(list(DATA_DIR.glob("*.parquet"))),
        "age_range": {"min": age_stats[0], "avg": age_stats[1], "max": age_stats[2]},
        "by_sex": [{"sex": r[0], "count": r[1]} for r in by_sex],
        "by_region": [{"region": r[0], "count": r[1]} for r in by_region],
        "top_15_provinces": [{"zone": r[0], "count": r[1]} for r in top_zones],
        "top_15_occupations": [{"occupation": r[0], "count": r[1]} for r in top_occupations],
    }


def query_personas(
    zone: str | None = None,
    region: str | None = None,
    location: str | None = None,
    sex: str | None = None,
    min_age: int | None = None,
    max_age: int | None = None,
    occupation_kw: str | None = None,
    keyword: str | None = None,
    limit: int = 10,
    random_sample: bool = True,
) -> list[dict[str, Any]]:
    con = get_connection()
    where_clauses = ["1=1"]
    params: list[Any] = []

    if zone:
        where_clauses.append("LOWER(zone) LIKE LOWER(?)")
        params.append(f"%{zone}%")
    if region:
        where_clauses.append("LOWER(region) LIKE LOWER(?)")
        params.append(f"%{region}%")
    if location:
        where_clauses.append(
            "(LOWER(region) LIKE LOWER(?) OR LOWER(zone) LIKE LOWER(?) "
            "OR LOWER(cultural_background) LIKE LOWER(?) OR LOWER(persona) LIKE LOWER(?))"
        )
        params.extend([f"%{location}%"] * 4)
    if sex:
        where_clauses.append("LOWER(sex) = LOWER(?)")
        params.append(sex)
    if min_age is not None:
        where_clauses.append("age >= ?")
        params.append(int(min_age))
    if max_age is not None:
        where_clauses.append("age <= ?")
        params.append(int(max_age))
    if occupation_kw:
        where_clauses.append("(LOWER(occupation) LIKE LOWER(?) OR LOWER(professional_persona) LIKE LOWER(?))")
        params.extend([f"%{occupation_kw}%", f"%{occupation_kw}%"])
    if keyword:
        where_clauses.append(
            "(LOWER(persona) LIKE LOWER(?) OR LOWER(professional_persona) LIKE LOWER(?) "
            "OR LOWER(cultural_background) LIKE LOWER(?) OR LOWER(hobbies_and_interests) LIKE LOWER(?))"
        )
        params.extend([f"%{keyword}%"] * 4)

    where_sql = " AND ".join(where_clauses)
    order_sql = "ORDER BY RANDOM()" if random_sample else ""
    sql = f"""
        SELECT
            uuid, sex, age, marital_status, education_level, occupation, zone, region,
            persona, professional_persona, cultural_background,
            skills_and_expertise_list, hobbies_and_interests_list,
            sports_persona, arts_persona, travel_persona, culinary_persona,
            career_goals_and_ambitions
        FROM read_parquet('{PARQUET_GLOB}')
        WHERE {where_sql}
        {order_sql}
        LIMIT {int(limit)}
    """
    cur = con.execute(sql, params)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    return [dict(zip(cols, r)) for r in rows]


def main():
    parser = argparse.ArgumentParser(description="Truy vấn trực tiếp 1.000.000 hồ sơ Nemotron-Personas-Vietnam")
    parser.add_argument("--summary", action="store_true", help="Hiển thị thống kê toàn bộ 1.000.000 hồ sơ")
    parser.add_argument("--zone", type=str, help="Lọc theo khu vực ('Đô Thị' hoặc 'Nông Thôn')")
    parser.add_argument("--region", type=str, help="Lọc theo vùng miền (ví dụ: 'Đồng bằng sông Hồng', 'Đông Nam Bộ')")
    parser.add_argument("--location", type=str, help="Lọc theo địa phương/tỉnh thành (ví dụ: 'Hà Nội', 'Hồ Chí Minh', 'Đà Nẵng')")
    parser.add_argument("--sex", type=str, help="Lọc theo giới tính ('Nam' hoặc 'Nữ')")
    parser.add_argument("--min-age", type=int, help="Tuổi tối thiểu")
    parser.add_argument("--max-age", type=int, help="Tuổi tối đa")
    parser.add_argument("--occupation", type=str, help="Từ khóa nghề nghiệp (ví dụ: 'kỹ sư', 'kinh doanh', 'giáo viên')")
    parser.add_argument("--keyword", type=str, help="Từ khóa bất kỳ trong hồ sơ tính cách/sở thích")
    parser.add_argument("--limit", type=int, default=5, help="Số lượng hồ sơ trả về (mặc định: 5)")
    parser.add_argument("--out", type=str, help="Đường dẫn file JSON xuất kết quả (tùy chọn)")
    args = parser.parse_args()

    if args.summary:
        res = get_dataset_summary()
        text = json.dumps(res, indent=2, ensure_ascii=False)
        print(text)
        if args.out:
            pathlib.Path(args.out).write_text(text, encoding="utf-8")
        return

    results = query_personas(
        zone=args.zone,
        region=args.region,
        location=args.location,
        sex=args.sex,
        min_age=args.min_age,
        max_age=args.max_age,
        occupation_kw=args.occupation,
        keyword=args.keyword,
        limit=args.limit,
    )
    text = json.dumps(results, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
