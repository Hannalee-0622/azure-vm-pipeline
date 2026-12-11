"""
How much space does FLOAT save over DOUBLE for the CPU columns? Measured on raw file 1.

File 1 is written twice to a temporary folder in the same way as ingest_batch.py, once with
each type. The lake is only read. Comparing the FLOAT copy with the lake's own file 1 shows
that the temporary copies are a fair stand-in: sizes differ slightly between runs because
DuckDB's threads do not always write rows in the same order.

Output: data/meta/storage_compare.json
Usage: python compare_storage.py   (downloads raw file 1 if it is not in data/raw)
"""
import json
import tempfile
from pathlib import Path

import duckdb

from common import LAKE, META, RAW, READING_COLS, ROOT, download, readings_name
from ingest_batch import INVALID_REASON

FILE_NO = 1


def write_copy(con, cpu_type: str, out: Path) -> None:
    con.execute(
        f"""
        COPY (
          SELECT vm_key, CAST(ts AS INTEGER) AS ts, CAST(cpu_min AS {cpu_type}) AS cpu_min,
                 CAST(cpu_max AS {cpu_type}) AS cpu_max, CAST(cpu_avg AS {cpu_type}) AS cpu_avg,
                 CAST({FILE_NO} AS SMALLINT) AS file_no,
                 CAST(ts // 86400 AS SMALLINT) AS day, CAST((ts % 86400) // 3600 AS TINYINT) AS hour
          FROM rr WHERE reason IS NULL
        ) TO '{out}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (day, hour))
        """
    )


def measure(con, files: list) -> dict:
    names = [str(f) for f in files]
    return {
        "rows": con.execute("SELECT count(*) FROM read_parquet(?)", [names]).fetchone()[0],
        "files": len(files), "bytes": sum(f.stat().st_size for f in files),
        "bytes_per_column": dict(con.execute(
            "SELECT path_in_schema, sum(total_compressed_size)::BIGINT FROM parquet_metadata(?) GROUP BY 1 ORDER BY 1",
            [names]).fetchall()),
        "cpu_types": con.execute("SELECT DISTINCT type FROM parquet_schema(?) WHERE name LIKE 'cpu%'", [names]).fetchall(),
    }


def main():
    in_lake = sorted((LAKE / "readings").glob(f"day=*/hour=*/f{FILE_NO:03d}_*.parquet"))
    if not in_lake:
        raise SystemExit(f"file {FILE_NO} is not in the lake; run ingest_batch.py first")
    src = RAW / readings_name(FILE_NO)
    if not src.exists():
        download(src.name, src)

    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='5GB'")
    con.execute(
        f"""
        CREATE TEMP TABLE rr AS
        SELECT *, {INVALID_REASON} AS reason
        FROM read_csv('{src}', header=false, columns={READING_COLS})
        LEFT JOIN (SELECT vm_key, vm_id, created_ts, deleted_ts FROM '{META}/vm_dim.parquet') USING (vm_id)
        """
    )
    result = {"raw_file_no": FILE_NO, "float_lake": measure(con, in_lake)}
    with tempfile.TemporaryDirectory(dir=ROOT / "data") as tmp:  # removed even if a step fails
        for key, cpu_type in [("float_rewritten_control", "FLOAT"), ("double_temp", "DOUBLE")]:
            out = Path(tmp) / cpu_type
            write_copy(con, cpu_type, out)
            result[key] = measure(con, sorted(out.rglob("*.parquet")))

    small, big = result["float_lake"]["bytes"], result["double_temp"]["bytes"]
    result["double_over_float"] = round(big / small, 3)
    result["float_saves_pct"] = round(100 * (1 - small / big), 1)
    (META / "storage_compare.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
