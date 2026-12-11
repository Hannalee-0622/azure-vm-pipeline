"""
Check the finished load: does the data on disk match the load log? Nothing is repaired.

Totals alone could hide a file with too few rows behind one with too many, so rows are
also compared file by file.

Output: data/meta/ingest_summary.json. Exit code 1 if any check fails.
Usage: python summarize_ingest.py
"""
import json
import sys
import time

import duckdb

from common import LAKE, META, N_FILES, QUARANTINE, STAGING
from ingest_batch import read_log

REASONS = ["null_value", "unknown_vm", "out_of_range", "min_gt_max", "avg_outside_min_max",
           "ts_not_aligned", "outside_vm_lifetime", "duplicate", "conflicting_duplicate"]


def from_log(log: list) -> dict:
    """Add up what the loader recorded for each file."""
    total = lambda k: sum(int(r[k]) for r in log)

    def seconds(k):
        v = [float(r[k]) for r in log]
        return {"total_s": round(sum(v), 1), "avg_per_file_s": round(sum(v) / len(v), 2), "min_s": min(v), "max_s": max(v)}

    return {
        "files": len(log), "rows": total("rows"), "valid_rows": total("valid_rows"),
        "quarantined_rows": total("quarantined_rows"),
        "quarantined_by_reason": {k: total(k) for k in REASONS},
        "raw_gz_bytes": total("raw_bytes"),
        # 0 s means the raw file was already on disk, which lowers the average.
        "download": seconds("download_s") | {"files_with_0s": [int(r["file_no"]) for r in log if float(r["download_s"]) == 0]},
        "load": seconds("load_s"), "write": seconds("write_s"),
    }


def from_disk(con) -> tuple[dict, dict]:
    """Count again from the stored files, without using the log."""
    root = LAKE / "readings"
    lake = f"read_parquet('{root}/*/*/*.parquet', hive_partitioning=false)"
    t0 = time.time()
    per_file = dict(con.execute(f"SELECT file_no, count(*) FROM {lake} GROUP BY 1").fetchall())
    # VMs appear in many files, so the per-file VM counts in the log cannot be added up.
    vms, ts_min, ts_max, days = con.execute(
        f"SELECT count(DISTINCT vm_key), min(ts), max(ts), count(DISTINCT ts // 86400) FROM {lake}"
    ).fetchone()
    files = [f for f in root.rglob("*") if f.is_file()]
    size = sum(f.stat().st_size for f in files)
    rejected = [str(f) for f in sorted(QUARANTINE.glob("file_*.parquet"))]
    disk = {
        "rows": sum(per_file.values()), "distinct_vms": vms,
        "vms_in_vm_dim": con.execute(f"SELECT count(*) FROM '{META}/vm_dim.parquet'").fetchone()[0],
        "ts_min": ts_min, "ts_max": ts_max,
        "day_partitions": len(list(root.glob("day=*"))), "distinct_days_in_ts": days,
        "parquet_files": len(files), "bytes": size, "gib": round(size / 2**30, 2),
        "quarantine_files": len(rejected),
        "quarantine_rows": con.execute("SELECT count(*) FROM read_parquet(?)", [rejected]).fetchone()[0] if rejected else 0,
        "staging_files_left": [str(f.relative_to(LAKE)) for f in STAGING.rglob("*") if f.is_file()],
        "scan_seconds": round(time.time() - t0, 1),
    }
    return disk, per_file


def main():
    log = list(read_log().values())
    if not log:
        raise SystemExit("data/meta/file_results.csv is missing or empty; run ingest_batch.py first")
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='8GB'")
    logged, (disk, per_file) = from_log(log), from_disk(con)

    expected = {int(r["file_no"]): int(r["valid_rows"]) for r in log}
    differ = {i: [expected.get(i, 0), per_file.get(i, 0)] for i in sorted(expected.keys() | per_file.keys())
              if expected.get(i, 0) != per_file.get(i, 0)}
    checks = {
        f"all_{N_FILES}_files_logged_once": sorted(expected) == list(range(1, N_FILES + 1)),
        "log_rows_eq_valid_plus_quarantined": logged["rows"] == logged["valid_rows"] + logged["quarantined_rows"],
        "log_reasons_sum_eq_quarantined": sum(logged["quarantined_by_reason"].values()) == logged["quarantined_rows"],
        "lake_rows_eq_log_valid": disk["rows"] == logged["valid_rows"],
        "lake_rows_eq_log_valid_for_every_file": not differ,
        "quarantine_rows_eq_log_quarantined": disk["quarantine_rows"] == logged["quarantined_rows"],
        "ts_range_eq_log": [disk["ts_min"], disk["ts_max"]]
                           == [min(int(r["ts_min"]) for r in log), max(int(r["ts_max"]) for r in log)],
        "day_folders_eq_days_in_ts": disk["day_partitions"] == disk["distinct_days_in_ts"],
        "staging_empty": not disk["staging_files_left"],
    }
    result = {"from_log": logged, "from_disk": disk, "checks": checks, "files_that_differ": differ,
              "all_checks_passed": all(checks.values()),
              "raw_gz_over_lake": round(logged["raw_gz_bytes"] / disk["bytes"], 2)}
    (META / "ingest_summary.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["all_checks_passed"] else 1)


if __name__ == "__main__":
    main()
