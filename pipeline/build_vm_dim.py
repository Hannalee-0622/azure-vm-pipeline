"""
Build the VM dimension table from vmtable.

Why: readings identify VMs by a 64-character encrypted string. Storing that string
on ~1.9B rows wastes space and slows joins, so each VM gets a 4-byte integer key here.
The same pass checks the vmtable itself, since later analysis relies on it.
A repeated vm_id stops the build: the ingest joins on vm_id, so one repeated id
would multiply every reading of that VM.
"""
import json
import time

import duckdb

from common import META, RAW, VMTABLE_COLS, download

NAME = "trace_data_vmtable_vmtable.csv.gz"


def save_checks(checks: dict, t0: float) -> None:
    checks["seconds"] = round(time.time() - t0, 1)
    checks = {k: (int(v) if hasattr(v, "item") else v) for k, v in checks.items()}
    (META / "vm_dim_checks.json").write_text(json.dumps(checks, indent=2))
    print(json.dumps(checks, indent=2))


def main():
    src = RAW / NAME
    if not src.exists():
        download(NAME, src)
    META.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    t0 = time.time()
    con.execute(
        f"CREATE TABLE vt AS SELECT * FROM read_csv('{src}', header=false, columns={VMTABLE_COLS})"
    )
    checks = con.execute(
        """
        SELECT
          count(*)                                                    AS rows,
          count(*) - count(DISTINCT vm_id)                            AS duplicate_vm_id,
          count(*) FILTER (WHERE created_ts > deleted_ts)             AS created_after_deleted,
          count(*) FILTER (WHERE max_cpu < 0 OR max_cpu > 100
                             OR avg_cpu < 0 OR avg_cpu > 100)        AS cpu_out_of_range,
          count(*) FILTER (WHERE avg_cpu > max_cpu + 1e-9)            AS avg_gt_max,
          count(*) FILTER (WHERE p95_max_cpu > max_cpu + 1e-9)        AS p95_gt_max,
          count(*) FILTER (WHERE vm_id IS NULL OR created_ts IS NULL
                             OR deleted_ts IS NULL)                   AS null_key_fields
        FROM vt
        """
    ).fetchdf().iloc[0].to_dict()
    checks["categories"] = dict(con.execute("SELECT category, count(*) FROM vt GROUP BY 1").fetchall())
    checks["core_buckets"] = dict(con.execute("SELECT core_bucket, count(*) FROM vt GROUP BY 1 ORDER BY 1").fetchall())
    checks["memory_buckets"] = dict(con.execute("SELECT memory_bucket, count(*) FROM vt GROUP BY 1 ORDER BY 1").fetchall())

    if checks["duplicate_vm_id"] > 0:
        # Save the numbers but not the table; an earlier good vm_dim.parquet stays in place.
        save_checks(checks, t0)
        raise SystemExit(
            f"vm_dim not written: {int(checks['duplicate_vm_id'])} rows have a repeated or NULL vm_id"
        )

    con.execute(
        f"""
        COPY (
          SELECT CAST(row_number() OVER (ORDER BY vm_id) AS INTEGER) AS vm_key, *
          FROM vt
        ) TO '{META / "vm_dim.parquet"}' (FORMAT parquet, COMPRESSION zstd)
        """
    )
    save_checks(checks, t0)


if __name__ == "__main__":
    main()
