"""
Checks that need more than one raw file: repeated (VM, time) rows and gaps per VM.

The lake is only read, never changed. It is processed one day folder at a time so memory
use depends on one day, not on the whole trace:
  - repeated rows: rows with the same ts always share a day folder, so no pair is split.
  - gaps inside a day: the next reading of the same VM, found with LEAD.
  - gaps over midnight: joined afterwards from each VM's first and last ts per day.

Outputs: data/quarantine/cross_file/day=D.parquet (only if repeated rows exist),
         data/meta/vm_gaps.parquet (one row per VM), data/meta/cross_file_checks.json

Usage: python cross_file_checks.py
"""
import json
import os
import time

import duckdb

from common import LAKE, META, QUARANTINE
from ingest_batch import read_log

STEP = 300  # seconds between two readings


def check_day(con, day: int) -> dict:
    """Find repeated rows and in-day gaps for one day folder."""
    src = f"read_parquet('{LAKE}/readings/day={day}/hour=*/*.parquet', hive_partitioning=false)"
    # One row per (vm_key, ts); n > 1 means the pair is repeated.
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE k AS
        SELECT vm_key, ts, count(*) AS n, count(DISTINCT file_no) > 1 AS crosses_files,
               min(cpu_min) <> max(cpu_min) OR min(cpu_max) <> max(cpu_max)
                 OR min(cpu_avg) <> max(cpu_avg) AS conflict
        FROM {src} GROUP BY vm_key, ts
        """ if con.execute(
            f"SELECT count(*) <> count(DISTINCT (vm_key, ts)) FROM {src}"
        ).fetchone()[0] else
        # Usual case: every pair is unique, so the raw rows already are one per pair.
        f"""
        CREATE OR REPLACE TEMP TABLE k AS
        SELECT vm_key, ts, 1 AS n, false AS crosses_files, false AS conflict FROM {src}
        """
    )
    rows, wrong_day, off_grid, same_pairs, same_extra, conflict_pairs, conflict_rows, crossing = con.execute(
        f"""
        SELECT sum(n), count(*) FILTER (WHERE ts // 86400 <> {day}), count(*) FILTER (WHERE ts % {STEP} <> 0),
               count(*) FILTER (WHERE n > 1 AND NOT conflict),
               coalesce(sum(n - 1) FILTER (WHERE n > 1 AND NOT conflict), 0),
               count(*) FILTER (WHERE conflict),
               coalesce(sum(n) FILTER (WHERE conflict), 0),
               count(*) FILTER (WHERE crosses_files)
        FROM k
        """
    ).fetchone()

    if same_pairs + conflict_pairs > 0:
        out = QUARANTINE / "cross_file"
        out.mkdir(parents=True, exist_ok=True)
        # Every row of a repeated pair is saved. copy_no lets a later query keep copy 1.
        con.execute(
            f"""
            COPY (
              SELECT r.*, CASE WHEN k.conflict THEN 'conflicting_duplicate' ELSE 'duplicate' END AS reason,
                     row_number() OVER (PARTITION BY r.vm_key, r.ts ORDER BY r.file_no) AS copy_no
              FROM {src} r JOIN (SELECT * FROM k WHERE n > 1) k USING (vm_key, ts)
            ) TO '{out / f"day={day}.parquet"}' (FORMAT parquet, COMPRESSION zstd)
            """
        )

    con.execute(
        f"""
        INSERT INTO gaps
        SELECT vm_key, ts, next_ts FROM (
          SELECT vm_key, ts, lead(ts) OVER (PARTITION BY vm_key ORDER BY ts) AS next_ts FROM k
        ) WHERE next_ts - ts > {STEP}
        """
    )
    con.execute(
        f"INSERT INTO vm_days SELECT vm_key, {day}, min(ts), max(ts), count(*) FROM k GROUP BY vm_key"
    )
    return {
        "rows": int(rows), "rows_in_wrong_day_folder": wrong_day, "rows_off_5_minute_grid": off_grid,
        "same_value_pairs": same_pairs, "same_value_extra_rows": int(same_extra),
        "conflicting_pairs": conflict_pairs, "conflicting_rows": int(conflict_rows),
        "pairs_crossing_files": crossing,
    }


def build_vm_gaps(con) -> None:
    """Add the gaps over midnight, then make one row per VM."""
    con.execute(
        f"""
        INSERT INTO gaps
        SELECT vm_key, last_ts, next_first FROM (
          SELECT vm_key, last_ts, lead(first_ts) OVER (PARTITION BY vm_key ORDER BY day) AS next_first
          FROM vm_days
        ) WHERE next_first - last_ts > {STEP}
        """
    )
    # expected counts both ends: readings at 0, 300, 600 are (600 - 0) / 300 + 1 = 3.
    con.execute(
        f"""
        CREATE TEMP TABLE vm_gaps AS
        WITH v AS (
          SELECT vm_key, min(first_ts) AS first_ts, max(last_ts) AS last_ts, sum(n)::BIGINT AS actual
          FROM vm_days GROUP BY vm_key
        ), g AS (
          SELECT vm_key, count(*) AS gap_count, sum((next_ts - ts) // {STEP} - 1)::BIGINT AS missing_in_gaps,
                 max((next_ts - ts) // {STEP} - 1) AS longest_gap_missing,
                 arg_min(ts, (ts - next_ts, ts)) AS longest_gap_last_seen_ts
          FROM gaps GROUP BY vm_key
        )
        SELECT vm_key, first_ts, last_ts, (last_ts - first_ts) // {STEP} + 1 AS expected, actual,
               (last_ts - first_ts) // {STEP} + 1 - actual AS missing,
               coalesce(gap_count, 0) AS gap_count, coalesce(missing_in_gaps, 0) AS missing_in_gaps,
               coalesce(longest_gap_missing, 0) AS longest_gap_missing,
               coalesce(longest_gap_missing, 0) * {STEP // 60} AS longest_gap_minutes,
               longest_gap_last_seen_ts
        FROM v LEFT JOIN g USING (vm_key)
        """
    )
    tmp = META / "vm_gaps.parquet.tmp"
    con.execute(f"COPY (SELECT * FROM vm_gaps ORDER BY vm_key) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    os.replace(tmp, META / "vm_gaps.parquet")


def summarize_gaps(con) -> dict:
    vms, with_gap, expected, actual, missing, from_gaps, gap_count = con.execute(
        """SELECT count(*), count(*) FILTER (WHERE missing > 0), sum(expected), sum(actual), sum(missing),
                  sum(missing_in_gaps), sum(gap_count) FROM vm_gaps"""
    ).fetchone()
    spread = lambda where: dict(zip(("median", "p95", "max"), con.execute(
        f"""SELECT quantile_disc(missing, 0.5), quantile_disc(missing, 0.95), max(missing)
            FROM vm_gaps {where}""").fetchone()))
    cols = ["vm_key", "longest_gap_minutes", "longest_gap_missing", "longest_gap_last_seen_ts",
            "first_ts", "last_ts", "expected", "actual", "missing"]
    top = con.execute(
        f"SELECT {', '.join(cols)} FROM vm_gaps WHERE missing > 0 ORDER BY longest_gap_missing DESC, vm_key LIMIT 10"
    ).fetchall()
    return {
        "vms": vms, "vms_with_missing": with_gap, "expected_readings": int(expected), "actual_readings": int(actual),
        "missing_readings": int(missing), "missing_readings_counted_from_gaps": int(from_gaps),
        "gap_count": int(gap_count),
        "missing_per_vm_with_missing": spread("WHERE missing > 0"), "missing_per_vm_all": spread(""),
        "longest_gap_top10": [dict(zip(cols, r)) for r in top],
    }


def main():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='8GB'")
    con.execute("CREATE TEMP TABLE gaps (vm_key INTEGER, ts INTEGER, next_ts INTEGER)")
    con.execute("CREATE TEMP TABLE vm_days (vm_key INTEGER, day INTEGER, first_ts INTEGER, last_ts INTEGER, n BIGINT)")

    # Results of an earlier run must not mix with this one.
    for old in (QUARANTINE / "cross_file").glob("day=*.parquet"):
        old.unlink()

    total = {}
    for day in sorted(int(p.name.split("=")[1]) for p in (LAKE / "readings").glob("day=*")):
        t = time.time()
        res = check_day(con, day)
        for k, v in res.items():
            total[k] = total.get(k, 0) + v
        print(f"day {day}: {res['rows']:,} rows, {time.time() - t:.1f}s", flush=True)
    days_s = time.time() - t0

    t1 = time.time()
    build_vm_gaps(con)
    gaps = summarize_gaps(con)
    log_rows = sum(int(r["valid_rows"]) for r in read_log().values())
    result = {
        "repeated_rows": total, "gaps": gaps,
        "checks": {
            "rows_scanned_eq_log_valid_rows": total["rows"] == log_rows,
            "every_row_in_its_day_folder": total["rows_in_wrong_day_folder"] == 0,
            "every_ts_on_5_minute_grid": total["rows_off_5_minute_grid"] == 0,
            "missing_eq_missing_counted_from_gaps":
                gaps["missing_readings"] == gaps["missing_readings_counted_from_gaps"],
        },
        "seconds": {"days": round(days_s, 1), "join_and_summarize": round(time.time() - t1, 1),
                    "total": round(time.time() - t0, 1)},
    }
    (META / "cross_file_checks.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
