"""
Check that storing CPU values as 4-byte FLOAT instead of 8-byte DOUBLE is safe.

ingest_batch.py casts cpu_min/cpu_max/cpu_avg to FLOAT to save space. This test reads
raw file 1 as DOUBLE, casts DOUBLE -> FLOAT -> DOUBLE, and measures how far each value moved.

Run: pytest tests/test_precision.py -s      or      python tests/test_precision.py
"""
import json
import sys
import time
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from common import META, RAW, READING_COLS, download, readings_name  # noqa: E402

FILE_NO = 1
THRESHOLD = 0.001  # CPU percentage points
CPU_COLS = ["cpu_min", "cpu_max", "cpu_avg"]


def measure() -> dict:
    """Measure the round-trip error per column and save it to data/meta."""
    name = readings_name(FILE_NO)
    src = RAW / name
    if not src.exists():
        download(name, src)

    # One scan of the file computes every column's numbers.
    # count(col) skips NULLs, so it shows how many values were really compared.
    aggs = ", ".join(
        f"count({c}), max(abs({c})), "
        f"max(abs({c} - CAST(CAST({c} AS FLOAT) AS DOUBLE))), "
        f"avg(abs({c} - CAST(CAST({c} AS FLOAT) AS DOUBLE)))"
        for c in CPU_COLS
    )
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    t0 = time.time()
    rows, *vals = con.execute(
        f"SELECT count(*), {aggs} FROM read_csv('{src}', header=false, columns={READING_COLS})"
    ).fetchone()
    seconds = round(time.time() - t0, 1)

    columns = {}
    for i, c in enumerate(CPU_COLS):
        compared, max_abs_value, max_error, mean_error = vals[i * 4 : i * 4 + 4]
        columns[c] = {
            "compared": compared,
            "max_abs_value": max_abs_value,
            "max_error": max_error,
            "mean_error": mean_error,
            # An all-NULL column has no error to measure, so it must not count as a pass.
            "passed": max_error is not None and max_error < THRESHOLD,
        }

    result = {
        "file": name,
        "rows": rows,
        "threshold": THRESHOLD,
        "passed": all(c["passed"] for c in columns.values()),
        "columns": columns,
        "seconds": seconds,
    }
    # Saved before any assert, so a failing run also leaves its numbers behind.
    # Overwritten on each run, so re-running never piles up results.
    META.mkdir(parents=True, exist_ok=True)
    (META / "precision_check.json").write_text(json.dumps(result, indent=2))
    return result


def report(result: dict) -> None:
    print(f"\n{result['file']}: {result['rows']:,} rows, {result['seconds']}s")
    for c, r in result["columns"].items():
        print(f"  {c}: max error {r['max_error']}, mean error {r['mean_error']}")
    print("PASSED" if result["passed"] else "FAILED", f"(limit: max error < {result['threshold']})")


def test_float_precision():
    result = measure()
    report(result)
    for c, r in result["columns"].items():
        assert r["passed"], f"{c}: max error {r['max_error']} is not below {THRESHOLD}"


if __name__ == "__main__":
    res = measure()
    report(res)
    sys.exit(0 if res["passed"] else 1)
