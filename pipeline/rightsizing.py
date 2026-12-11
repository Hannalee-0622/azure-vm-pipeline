"""
VM right-sizing: which VMs look larger than their CPU use needs? Reads the lake and vm_dim only.

  0. Recompute avg, max and p95 CPU per VM and compare with vm_dim. Stop if they disagree.
  1. Choose the VMs with enough readings to judge.
  2. Count low-p95 VMs at three thresholds and estimate the cores one size down would free.
  3. Look for patterns in missing readings (gap_patterns.py). Evidence only, not causes.

Output: data/meta/rightsizing.json
Usage: python rightsizing.py
"""
import json
import time

import duckdb

from common import LAKE, META
from gap_patterns import analyze_gaps, rows

BUCKETS = 16            # VMs are processed in 16 groups so exact p95 fits in memory
TOLERANCE = 1e-5        # CPU percentage points; see compare_with_source
MIN_READINGS = 288      # one day of 5-minute readings
MAX_MISSING = 0.05      # see choose_vms
THRESHOLDS = [10, 20, 30]
SMALLER = {"4": 2, "8": 4, "24": 8}  # "2" has no smaller size; ">24" has no known core count


def build_vm_stats(con) -> None:
    lake = f"read_parquet('{LAKE}/readings/*/*/*.parquet', hive_partitioning=false)"
    con.execute("CREATE TEMP TABLE s (vm_key INTEGER, n BIGINT, avg_c DOUBLE, max_c DOUBLE, p95_c DOUBLE)")
    for b in range(BUCKETS):
        # quantile_disc returns a value that really occurred; quantile_cont would interpolate.
        con.execute(
            f"""
            INSERT INTO s
            SELECT vm_key, count(*), avg(cpu_avg::DOUBLE), max(cpu_max), quantile_disc(cpu_max, 0.95)
            FROM {lake} WHERE vm_key % {BUCKETS} = {b} GROUP BY vm_key
            """
        )
    con.execute(
        f"""
        CREATE TEMP TABLE vm AS
        SELECT d.vm_key, d.subscription_id, d.deployment_id, d.created_ts, d.deleted_ts,
               d.category, d.core_bucket, d.avg_cpu, d.max_cpu, d.p95_max_cpu,
               s.n, s.avg_c, s.max_c, s.p95_c, g.missing, g.expected, g.missing / g.expected AS missing_ratio
        FROM '{META}/vm_dim.parquet' d LEFT JOIN s USING (vm_key)
        LEFT JOIN '{META}/vm_gaps.parquet' g USING (vm_key)
        """
    )


def compare_with_source(con) -> dict:
    """The lake stores FLOAT, so each value may be off by up to 2^-18 = 3.8147e-06 (precision test).
    An average, maximum or percentile of such values is off by no more than that. 1e-5 allows this
    and nothing that could come from a lost or repeated reading of any real size."""
    out = {"tolerance": TOLERANCE, "vms": con.execute("SELECT count(*) FROM vm").fetchone()[0]}
    for name, ours, theirs in [("avg_cpu", "avg_c", "avg_cpu"), ("max_cpu", "max_c", "max_cpu"),
                               ("p95_max_cpu", "p95_c", "p95_max_cpu")]:
        diff = f"abs({ours} - {theirs})"
        r = rows(con, f"""
            SELECT count(*) FILTER (WHERE {diff} <= {TOLERANCE}) AS within_tolerance,
                   count(*) FILTER (WHERE {diff} > {TOLERANCE} OR {diff} IS NULL) AS outside_tolerance,
                   max({diff}) AS max_diff FROM vm""")[0]
        r["within_share"] = r["within_tolerance"] / out["vms"]
        r["largest_diff_examples"] = rows(con, f"""
            SELECT vm_key, n AS readings, {ours} AS from_lake, {theirs} AS from_vm_dim, {diff} AS diff
            FROM vm ORDER BY diff DESC NULLS FIRST, vm_key LIMIT 3""")
        out[name] = r
    out["passed"] = all(out[k]["outside_tolerance"] == 0 for k in ("avg_cpu", "max_cpu", "p95_max_cpu"))
    return out


def choose_vms(con) -> dict:
    """Keep VMs with at least one day of readings and under 5% missing.

    5% is where p95 stops being safe: p95 ignores the top 5% of readings, so if 5% or more are
    missing and all were high, the true p95 could be any value up to 100.
    """
    con.execute(
        f"CREATE TEMP TABLE e AS SELECT *, p95_c AS p95 FROM vm "
        f"WHERE n >= {MIN_READINGS} AND missing_ratio < {MAX_MISSING}"
    )
    out = rows(con, f"""
        SELECT count(*) AS all_vms,
               count(*) FILTER (WHERE n < {MIN_READINGS}) AS excluded_too_few_readings,
               count(*) FILTER (WHERE n >= {MIN_READINGS} AND missing_ratio >= {MAX_MISSING}) AS excluded_missing_ratio,
               count(*) FILTER (WHERE n >= {MIN_READINGS} AND missing_ratio < {MAX_MISSING}) AS kept_vms,
               count(*) FILTER (WHERE n >= {MIN_READINGS} AND missing > 0 AND missing_ratio < {MAX_MISSING}) AS kept_vms_with_some_missing,
               sum(n) FILTER (WHERE n >= {MIN_READINGS} AND missing_ratio < {MAX_MISSING}) / sum(n) AS kept_share_of_readings,
               median(n) AS median_readings_per_vm
        FROM vm""")[0]
    share = lambda where: rows(con, "SELECT count(*) AS vms, " + ", ".join(
        f"avg((p95_c < {t})::INT) AS p95_below_{t}" for t in THRESHOLDS) + f" FROM vm WHERE {where}")[0]
    out |= {"min_readings": MIN_READINGS, "max_missing_ratio": MAX_MISSING, "sensitivity": {
        "chosen_rule": share(f"n >= {MIN_READINGS} AND missing_ratio < {MAX_MISSING}"),
        "without_missing_rule": share(f"n >= {MIN_READINGS}"),
        "min_7_days": share(f"n >= {MIN_READINGS * 7} AND missing_ratio < {MAX_MISSING}"),
        "no_rule_at_all": share("true")}}
    return out


def find_oversized(con) -> dict:
    below = ", ".join(f"avg((p95 < {t})::INT) AS p95_below_{t}" for t in THRESHOLDS)
    order = "min(CASE core_bucket WHEN '>24' THEN 30 ELSE core_bucket::INT END)"
    spread = """count(*) AS vms, quantile_disc(p95, 0.25) AS p25, quantile_disc(p95, 0.5) AS median,
                quantile_disc(p95, 0.75) AS p75, quantile_disc(p95, 0.95) AS p95_of_vms"""
    out = {
        "by_category_and_core": rows(con, f"SELECT category, core_bucket, {spread}, {below} FROM e GROUP BY ALL ORDER BY category, {order}"),
        "by_category": rows(con, f"SELECT category, {spread}, {below} FROM e GROUP BY ALL ORDER BY 1"),
        "by_core": rows(con, f"SELECT core_bucket, {spread}, {below} FROM e GROUP BY ALL ORDER BY {order}"),
        "all": rows(con, f"SELECT {spread}, {below} FROM e")[0],
    }
    # Core-hours weight a VM by how long it was seen: VMs that never ran together must not be
    # added up as if they did. One reading = 5 minutes.
    cases = " ".join(f"WHEN '{k}' THEN {v}" for k, v in SMALLER.items())
    con.execute(
        f"""
        CREATE TEMP TABLE z AS
        SELECT *, CASE core_bucket {cases} END AS new_cores,
               CASE WHEN core_bucket <> '>24' THEN core_bucket::INT END AS cores, n / 12.0 AS hours FROM e
        """
    )
    per_core = lambda t: rows(con, f"""
        SELECT core_bucket, any_value(new_cores) AS new_cores, count(*) AS vms,
               sum(cores - new_cores) AS cores_freed, sum((cores - new_cores) * hours) AS core_hours_freed,
               avg((p95 * cores / new_cores > 80)::INT) AS share_p95_above_80_after,
               avg((max_c * cores / new_cores > 100)::INT) AS share_peak_above_100_after
        FROM z WHERE p95 < {t} GROUP BY core_bucket ORDER BY {order}""")
    total = rows(con, """SELECT sum(cores) AS cores, sum(cores * hours) AS core_hours,
                                count(*) FILTER (WHERE core_bucket = '>24') AS vms_above_24_left_out FROM z""")[0]
    out["downsizing"] = {"total_without_above_24": total, "by_threshold": {}}
    for t in THRESHOLDS:
        r = rows(con, f"""
            SELECT count(*) AS candidates, count(new_cores) AS can_shrink,
                   count(*) FILTER (WHERE core_bucket = '2') AS already_smallest,
                   count(*) FILTER (WHERE core_bucket = '>24') AS size_unknown,
                   sum(cores - new_cores) AS cores_freed, sum((cores - new_cores) * hours) AS core_hours_freed,
                   count(*) FILTER (WHERE max_c * cores / new_cores > 100) AS peak_above_100_after,
                   count(*) FILTER (WHERE p95 * cores / new_cores > 80) AS p95_above_80_after,
                   sum((cores - new_cores) * hours) FILTER (WHERE max_c * cores / new_cores <= 100)
                     AS core_hours_freed_if_peak_must_fit
            FROM z WHERE p95 < {t}""")[0]
        for k in ("cores_freed", "core_hours_freed", "core_hours_freed_if_peak_must_fit"):
            r[k] = r[k] or 0  # SUM over no rows is NULL: nothing can shrink, so 0 is freed
        r["core_hours_freed_share"] = r["core_hours_freed"] / total["core_hours"]
        r["core_hours_freed_if_peak_must_fit_share"] = r["core_hours_freed_if_peak_must_fit"] / total["core_hours"]
        r["average_cores_freed_at_any_time"] = r["core_hours_freed"] / (30 * 24)
        r["by_core"] = per_core(t)
        out["downsizing"]["by_threshold"][str(t)] = r
    return out


def main():
    t0 = time.time()
    seconds = {}

    def timed(name, fn, *args):
        t = time.time()
        res = fn(*args)
        seconds[name] = round(time.time() - t, 1)
        print(f"{name}: {seconds[name]}s", flush=True)
        return res

    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='10GB'")
    result = {}

    def save():
        seconds["total"] = round(time.time() - t0, 1)
        result["seconds"] = seconds
        (META / "rightsizing.json").write_text(json.dumps(result, indent=2, default=float))

    timed("vm_stats", build_vm_stats, con)
    result["compare_with_source"] = timed("compare", compare_with_source, con)
    if not result["compare_with_source"]["passed"]:
        save()
        raise SystemExit("our CPU numbers do not match vm_dim; analysis stopped (see rightsizing.json)")
    result["vms"] = timed("choose_vms", choose_vms, con)
    if result["vms"]["kept_vms"] == 0:
        save()
        raise SystemExit("no VM has enough readings to judge; analysis stopped")
    result["oversized"] = timed("oversized", find_oversized, con)
    result["gaps"] = timed("gaps", analyze_gaps, con)
    save()
    print(f"total: {seconds['total']}s")


if __name__ == "__main__":
    main()
