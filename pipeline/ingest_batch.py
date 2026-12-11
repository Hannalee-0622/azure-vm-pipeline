"""
Batch backfill: one raw readings file at a time -> validate -> partitioned Parquet.

Per file:
  1. download the gzipped CSV (skipped if already present)
  2. load it, attach the integer vm_key from vm_dim
  3. split rows into valid and invalid (with the reason), never silently dropped
  4. write both to data/lake/_staging/file_NNN, then move them into
     data/lake/readings (partitioned by day/hour) and data/quarantine
  5. delete the raw file unless --keep-raw (the full raw data set is too big to keep)
  6. record the counts in data/meta/file_results.csv

Query data/lake/readings only. It never holds a half-written file, because files are
written in _staging and arrive by rename, which is atomic within one disk.

Cross-file checks (duplicates across files, gaps per VM) run later on the lake,
because readings for one 5-minute timestamp can be split across two files.

Usage: python ingest_batch.py --start 1 --end 195 [--keep-raw]
"""
import argparse
import csv
import fcntl
import os
import shutil
import time
from contextlib import contextmanager

import duckdb

from common import LAKE, LOCK, META, QUARANTINE, RAW, READING_COLS, STAGING, download, readings_name

RESULT_FIELDS = [
    "file_no", "rows", "distinct_vms", "ts_min", "ts_max",
    "null_value", "out_of_range", "min_gt_max", "avg_outside_min_max",
    "ts_not_aligned", "dup_key_in_file", "unknown_vm", "outside_vm_lifetime",
    "duplicate", "conflicting_duplicate",
    "valid_rows", "quarantined_rows", "raw_bytes",
    "download_s", "load_s", "write_s",
]

# A reading is invalid if any of these hold; the first matching reason is recorded.
INVALID_REASON = """
CASE
  WHEN cpu_min IS NULL OR cpu_max IS NULL OR cpu_avg IS NULL OR ts IS NULL OR vm_id IS NULL THEN 'null_value'
  WHEN vm_key IS NULL                                     THEN 'unknown_vm'
  WHEN cpu_min < 0 OR cpu_max > 100 OR cpu_avg < 0 OR cpu_avg > 100
       OR cpu_max < 0 OR cpu_min > 100                    THEN 'out_of_range'
  WHEN cpu_min > cpu_max                                  THEN 'min_gt_max'
  WHEN cpu_avg < cpu_min - 1e-9 OR cpu_avg > cpu_max + 1e-9 THEN 'avg_outside_min_max'
  WHEN ts % 300 <> 0                                      THEN 'ts_not_aligned'
  WHEN ts < created_ts OR ts > deleted_ts                 THEN 'outside_vm_lifetime'
  ELSE NULL
END
"""


@contextmanager
def single_run():
    """Allow one ingest at a time: two runs could both load the same file.

    The OS drops this lock when the process ends, even on SIGKILL, so unlike a
    "lock file exists" check it can never be left behind and block the next run.
    """
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("another ingest is already running; stopping")
        yield


def read_log() -> dict:
    path = META / "file_results.csv"
    if not path.exists():
        return {}
    with open(path, newline="") as f:
        return {int(r["file_no"]): r for r in csv.DictReader(f)}


def write_log(log: dict) -> None:
    """Rewrite the log and swap it in, so a crash cannot leave a half-written line."""
    tmp = META / "file_results.csv.tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RESULT_FIELDS)
        w.writeheader()
        w.writerows(log[i] for i in sorted(log))
    os.replace(tmp, META / "file_results.csv")


def lake_files(i: int) -> list:
    return sorted((LAKE / "readings").glob(f"day=*/hour=*/f{i:03d}_*.parquet"))


def parquet_rows(con, files: list) -> int:
    """Row count from the Parquet footers (no data is read). -1 if a file is unreadable."""
    if not files:
        return 0
    try:
        return int(con.execute(
            "SELECT sum(num_rows) FROM parquet_file_metadata(?)", [[str(f) for f in files]]
        ).fetchone()[0])
    except duckdb.Error:
        return -1


def is_loaded(con, i: int, log: dict) -> bool:
    """The log alone is not proof: the rows must really be in the lake and quarantine."""
    if i not in log:
        return False
    q = QUARANTINE / f"file_{i:03d}.parquet"
    return (
        parquet_rows(con, lake_files(i)) == int(log[i]["valid_rows"])
        and parquet_rows(con, [q] if q.exists() else []) == int(log[i]["quarantined_rows"])
    )


def mark_duplicates(con) -> None:
    """Set a reason on repeated (vm_id, ts) rows in rr.

    Same values: keep the first row, mark the rest 'duplicate'.
    Different values: we cannot tell which is right, so mark all 'conflicting_duplicate'.
    Only rows that passed every other check are compared; a row already known to be
    bad says nothing about whether the good one is right.
    """
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE dup AS
        SELECT vm_key, ts,
               min(cpu_min) <> max(cpu_min) OR min(cpu_max) <> max(cpu_max)
                 OR min(cpu_avg) <> max(cpu_avg) AS conflict
        FROM rr WHERE reason IS NULL
        GROUP BY vm_key, ts HAVING count(*) > 1
        """
    )
    con.execute(
        """
        UPDATE rr SET reason = m.new_reason
        FROM (
          SELECT rr.rowid AS rid,
                 CASE WHEN conflict THEN 'conflicting_duplicate'
                      WHEN row_number() OVER (PARTITION BY rr.vm_key, rr.ts ORDER BY rr.rowid) > 1
                      THEN 'duplicate' END AS new_reason
          FROM rr JOIN dup USING (vm_key, ts) WHERE rr.reason IS NULL
        ) m
        WHERE rr.rowid = m.rid AND m.new_reason IS NOT NULL
        """
    )


def publish(i: int, stage) -> None:
    """Move finished files from staging to their final place.

    Final names are fixed (f004_0.parquet), so loading a file again replaces the old
    piece in one step. If this stops half way, the file has no valid log entry yet,
    and the next run loads it again over the same names.
    """
    moves = []
    for part in sorted((stage / "readings").glob("day=*/hour=*")):
        dest = LAKE / "readings" / part.parent.name / part.name
        for n, src in enumerate(sorted(part.glob("*.parquet"))):
            moves.append((src, dest / f"f{i:03d}_{n}.parquet"))

    # Pieces of an earlier load that the new one does not overwrite.
    keep = {dest for _, dest in moves}
    for old in lake_files(i):
        if old not in keep:
            old.unlink()
    for src, dest in moves:
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dest)

    # Without the unlink, a file whose rows are all valid now would keep its old quarantine rows.
    staged_q, final_q = stage / "quarantine.parquet", QUARANTINE / f"file_{i:03d}.parquet"
    if staged_q.exists():
        os.replace(staged_q, final_q)
    else:
        final_q.unlink(missing_ok=True)


def ingest_one(con, i: int, keep_raw: bool) -> dict:
    name = readings_name(i)
    src = RAW / name
    dl = 0.0
    if not src.exists():
        dl = download(name, src)
    raw_bytes = src.stat().st_size

    t0 = time.time()
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE r AS
        SELECT r.*, d.vm_key, d.created_ts, d.deleted_ts
        FROM read_csv('{src}', header=false, columns={READING_COLS}) r
        LEFT JOIN dim d USING (vm_id)
        """
    )
    con.execute(f"CREATE OR REPLACE TEMP TABLE rr AS SELECT *, {INVALID_REASON} AS reason FROM r")
    mark_duplicates(con)
    load_s = time.time() - t0

    res = con.execute(
        """
        SELECT count(*), count(DISTINCT vm_id), min(ts), max(ts),
               count(*) FILTER (WHERE reason = 'null_value'),
               count(*) FILTER (WHERE reason = 'out_of_range'),
               count(*) FILTER (WHERE reason = 'min_gt_max'),
               count(*) FILTER (WHERE reason = 'avg_outside_min_max'),
               count(*) FILTER (WHERE reason = 'ts_not_aligned'),
               count(*) - count(DISTINCT (vm_id, ts)),
               count(*) FILTER (WHERE reason = 'unknown_vm'),
               count(*) FILTER (WHERE reason = 'outside_vm_lifetime'),
               count(*) FILTER (WHERE reason = 'duplicate'),
               count(*) FILTER (WHERE reason = 'conflicting_duplicate'),
               count(*) FILTER (WHERE reason IS NULL),
               count(*) FILTER (WHERE reason IS NOT NULL)
        FROM rr
        """
    ).fetchone()
    valid, quarantined = res[-2], res[-1]

    t1 = time.time()
    stage = STAGING / f"file_{i:03d}"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    if valid > 0:
        con.execute(
            f"""
            COPY (
              SELECT vm_key, CAST(ts AS INTEGER) AS ts,
                     CAST(cpu_min AS FLOAT) AS cpu_min, CAST(cpu_max AS FLOAT) AS cpu_max,
                     CAST(cpu_avg AS FLOAT) AS cpu_avg, CAST({i} AS SMALLINT) AS file_no,
                     CAST(ts // 86400 AS SMALLINT) AS day, CAST((ts % 86400) // 3600 AS TINYINT) AS hour
              FROM rr WHERE reason IS NULL
            ) TO '{stage / "readings"}'
            (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (day, hour))
            """
        )
    if quarantined > 0:
        con.execute(
            f"""
            COPY (SELECT ts, vm_id, vm_key, cpu_min, cpu_max, cpu_avg, reason, CAST({i} AS SMALLINT) AS file_no
                  FROM rr WHERE reason IS NOT NULL)
            TO '{stage / "quarantine.parquet"}' (FORMAT parquet, COMPRESSION zstd)
            """
        )
    staged = parquet_rows(con, sorted(stage.rglob("*.parquet")))
    if staged != res[0]:
        raise RuntimeError(f"file {i}: read {res[0]} rows but staged {staged}; nothing was published")
    publish(i, stage)
    shutil.rmtree(stage)
    write_s = time.time() - t1

    if not keep_raw:
        src.unlink()

    return dict(zip(RESULT_FIELDS, [i, *res, raw_bytes, round(dl, 1), round(load_s, 1), round(write_s, 1)]))


def run(start: int, end: int, keep_raw: bool) -> None:
    for d in (LAKE / "readings", QUARANTINE, META):
        d.mkdir(parents=True, exist_ok=True)
    # We hold the lock, so anything in staging was left by a run that was stopped.
    shutil.rmtree(STAGING, ignore_errors=True)

    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='5GB'")
    con.execute(
        f"CREATE TABLE dim AS SELECT vm_key, vm_id, created_ts, deleted_ts FROM '{META / 'vm_dim.parquet'}'"
    )

    log = read_log()
    for i in range(start, end + 1):
        if is_loaded(con, i, log):  # idempotent re-runs: a finished file is never loaded twice
            print(f"file {i}: already ingested, skipping")
            continue
        if i in log:
            print(f"file {i}: logged as done but its rows do not match the lake/quarantine, loading again")
        row = ingest_one(con, i, keep_raw)
        log[i] = row
        write_log(log)
        print(
            f"file {i}: {row['rows']:,} rows, valid {row['valid_rows']:,}, "
            f"quarantined {row['quarantined_rows']:,}, dl {row['download_s']}s "
            f"load {row['load_s']}s write {row['write_s']}s"
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=1)
    p.add_argument("--keep-raw", action="store_true")
    a = p.parse_args()
    with single_run():
        run(a.start, a.end, a.keep_raw)


if __name__ == "__main__":
    main()
