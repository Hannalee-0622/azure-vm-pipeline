"""
Small hourly tables, so dashboards and reports do not read the 1.9B-row lake every time.

  fleet_hourly              hour: readings, running VMs, average cpu_avg, p95 cpu_max
  fleet_hourly_by_category  the same per VM category
  gaps_hourly               hour: breaks that started, readings missing
  gaps_by_deployment        deployment: readings, missing readings and their ratio

"hour" is hours since the start of the trace (0-719); the data has no real dates.
Every table is compared with the lake or with earlier results before the run counts as passed.
Reads the lake, vm_dim and vm_gaps only. Re-running replaces the tables.

Do not add up running_vms or average p95 over hours: a VM is counted in every hour it runs,
and a percentile of percentiles is not a percentile. Go back to the lake for those.

Output: data/agg/*.parquet, data/meta/agg_summary.json
Usage: python build_aggregates.py
"""
import json
import os
import sys
import time

import duckdb

from common import AGG, LAKE, META
from gap_patterns import load_gaps, rows

LAKE_SQL = f"read_parquet('{LAKE}/readings/day={{day}}/hour=*/*.parquet', hive_partitioning=false)"
TOLERANCE = 1e-5  # FLOAT rounding, see rightsizing.py


def days() -> list:
    return sorted(int(p.name.split("=")[1]) for p in (LAKE / "readings").glob("day=*"))


def build_fleet(con, name: str, by_category: bool) -> None:
    """One day at a time: an hour never crosses a day, and exact p95 must hold its values in memory."""
    extra = "category, " if by_category else ""
    join = f"JOIN '{META}/vm_dim.parquet' USING (vm_key)" if by_category else ""
    for n, day in enumerate(days()):
        con.execute(
            f"""{f'INSERT INTO {name}' if n else f'CREATE TEMP TABLE {name} AS'}
                SELECT (ts // 3600)::INTEGER AS hour, {extra}count(*) AS readings,
                       count(DISTINCT vm_key) AS running_vms,
                       avg(cpu_avg::DOUBLE) AS avg_cpu, quantile_disc(cpu_max, 0.95) AS p95_cpu_max
                FROM {LAKE_SQL.format(day=day)} {join} GROUP BY ALL""")


def build_gap_list(con) -> None:
    """Reuse the Step 5 gap list, so a gap has one definition in this project."""
    con.execute(
        f"""CREATE TEMP TABLE vm AS
            SELECT d.vm_key, d.subscription_id, d.deployment_id, d.created_ts, d.deleted_ts,
                   g.actual AS n, g.missing, g.expected, g.first_ts, g.last_ts
            FROM '{META}/vm_dim.parquet' d JOIN '{META}/vm_gaps.parquet' g USING (vm_key)""")
    load_gaps(con)


def build_gaps_hourly(con) -> None:
    """A break starts in the hour of its last reading (as in Step 5). Its missing readings are
    counted in the hours they were due; otherwise a 25-day break would look like one bad hour."""
    con.execute(
        """CREATE TEMP TABLE gaps_hourly AS
           WITH due AS (
             SELECT ts + 300 AS first_due, next_ts - 300 AS last_due,
                    unnest(range((ts + 300) // 3600, (next_ts - 300) // 3600 + 1)) AS hour FROM gap
           ), missing AS (
             SELECT hour, sum((least(last_due, hour * 3600 + 3300) - greatest(first_due, hour * 3600)) // 300 + 1)::BIGINT AS m
             FROM due GROUP BY hour
           ), started AS (
             SELECT ts // 3600 AS hour, count(DISTINCT vm_key) AS vms, count(*) AS gaps, sum(missing)::BIGINT AS m
             FROM gap GROUP BY 1
           )
           SELECT h.hour, coalesce(s.vms, 0) AS vms_gap_started, coalesce(s.gaps, 0) AS gaps_started,
                  coalesce(m.m, 0) AS missing_readings, coalesce(s.m, 0) AS missing_in_gaps_started
           FROM (SELECT hour FROM fleet_hourly) h LEFT JOIN started s USING (hour) LEFT JOIN missing m USING (hour)""")


def build_gaps_by_deployment(con) -> None:
    """missing_per_reading can exceed 1; missing_share_of_expected is always 0-1 (the Step 5 ratio)."""
    con.execute(
        """CREATE TEMP TABLE gaps_by_deployment AS
           SELECT deployment_id, count(*) AS vms, count(*) FILTER (WHERE missing > 0) AS vms_with_missing,
                  sum(n)::BIGINT AS readings, sum(missing)::BIGINT AS missing_readings,
                  sum(missing) / sum(n) AS missing_per_reading,
                  sum(missing) / sum(expected) AS missing_share_of_expected
           FROM vm GROUP BY deployment_id""")


def save_table(con, name: str, order: str) -> dict:
    AGG.mkdir(parents=True, exist_ok=True)
    tmp, final = AGG / f"{name}.parquet.tmp", AGG / f"{name}.parquet"
    con.execute(f"COPY (SELECT * FROM {name} ORDER BY {order}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    os.replace(tmp, final)
    return {"rows": con.execute(f"SELECT count(*) FROM '{final}'").fetchone()[0], "bytes": final.stat().st_size}


def check(con) -> dict:
    """Compare the saved files, not the tables in memory."""
    for name in ("fleet_hourly", "fleet_hourly_by_category", "gaps_hourly", "gaps_by_deployment"):
        con.execute(f"CREATE VIEW f_{name} AS SELECT * FROM '{AGG}/{name}.parquet'")
    one = lambda sql: con.execute(sql).fetchone()
    lake_rows = json.loads((META / "ingest_summary.json").read_text())["from_disk"]["rows"]
    gaps = json.loads((META / "cross_file_checks.json").read_text())["gaps"]
    owners = json.loads((META / "rightsizing.json").read_text())["gaps"]["owners"]["deployment_id"]

    # avg_cpu in vm_dim comes from the publisher, so this does not repeat our own calculation.
    fleet_avg, source_avg = one(
        """SELECT (SELECT sum(avg_cpu * readings) / sum(readings) FROM f_fleet_hourly),
                  (SELECT sum(d.avg_cpu * v.n) / sum(v.n) FROM vm v JOIN '%s/vm_dim.parquet' d USING (vm_key))""" % META)
    category_avg_diff = one(
        f"""SELECT max(abs(a.x - b.x)) FROM
              (SELECT category, sum(avg_cpu * readings) / sum(readings) AS x FROM f_fleet_hourly_by_category GROUP BY 1) a
              JOIN (SELECT category, sum(d.avg_cpu * v.n) / sum(v.n) AS x
                    FROM vm v JOIN '{META}/vm_dim.parquet' d USING (vm_key) GROUP BY 1) b USING (category)""")[0]
    hours_differ = one(
        f"""SELECT count(*) FROM f_fleet_hourly f FULL JOIN (
              SELECT hour, sum(readings) AS r, sum(running_vms) AS v, sum(avg_cpu * readings) / sum(readings) AS a
              FROM f_fleet_hourly_by_category GROUP BY hour) c USING (hour)
            WHERE f.readings IS DISTINCT FROM c.r OR f.running_vms IS DISTINCT FROM c.v OR abs(f.avg_cpu - c.a) > 1e-9""")[0]

    # p95 by its meaning: at least 95% of readings are at or below it, fewer than 95% are below it.
    wrong_p95 = wrong_p95_cat = 0
    for day in days():
        a, b = one(
            f"""WITH r AS (SELECT ts // 3600 AS hour, category, cpu_max FROM {LAKE_SQL.format(day=day)}
                           JOIN '{META}/vm_dim.parquet' USING (vm_key)),
                     j AS (SELECT r.hour, r.category, count(*) AS n,
                                  count(*) FILTER (WHERE cpu_max <= f.p95_cpu_max) AS le, count(*) FILTER (WHERE cpu_max < f.p95_cpu_max) AS lt,
                                  count(*) FILTER (WHERE cpu_max <= c.p95_cpu_max) AS cle, count(*) FILTER (WHERE cpu_max < c.p95_cpu_max) AS clt
                           FROM r JOIN f_fleet_hourly f USING (hour) JOIN f_fleet_hourly_by_category c USING (hour, category)
                           GROUP BY ALL)
                SELECT (SELECT count(*) FROM (SELECT 1 FROM j GROUP BY hour HAVING sum(le) < 0.95 * sum(n) OR sum(lt) >= 0.95 * sum(n))),
                       (SELECT count(*) FROM j WHERE cle < 0.95 * n OR clt >= 0.95 * n)""")
        wrong_p95 += a
        wrong_p95_cat += b

    # Readings due per hour from each VM's first and last reading, minus readings present.
    # This uses no gap list, so it is a second way to get missing_readings for every hour.
    missing_differ = one(
        """WITH t AS (SELECT DISTINCT ts FROM running),
                d AS (SELECT ts, sum(x) AS x FROM (SELECT first_ts AS ts, count(*) AS x FROM vm GROUP BY 1
                      UNION ALL SELECT last_ts + 300, -count(*) FROM vm GROUP BY 1) GROUP BY ts),
                e AS (SELECT t.ts, sum(coalesce(x, 0)) OVER (ORDER BY t.ts) AS due FROM t LEFT JOIN d USING (ts)),
                h AS (SELECT ts // 3600 AS hour, sum(due) AS due FROM e GROUP BY 1)
           SELECT count(*) FROM h FULL JOIN f_fleet_hourly f USING (hour) FULL JOIN f_gaps_hourly g USING (hour)
           WHERE h.due - f.readings IS DISTINCT FROM g.missing_readings""")[0]

    sums = {
        "fleet_hourly_readings": int(one("SELECT sum(readings) FROM f_fleet_hourly")[0]),
        "fleet_hourly_by_category_readings": int(one("SELECT sum(readings) FROM f_fleet_hourly_by_category")[0]),
        "gaps_hourly": dict(zip(("gaps_started", "missing_readings", "missing_in_gaps_started"), map(int, one(
            "SELECT sum(gaps_started), sum(missing_readings), sum(missing_in_gaps_started) FROM f_gaps_hourly")))),
        "gaps_by_deployment": dict(zip(("deployments", "with_missing", "readings", "missing_readings"), map(int, one(
            """SELECT count(*), count(*) FILTER (WHERE missing_readings > 0), sum(readings), sum(missing_readings)
               FROM f_gaps_by_deployment""")))),
        "average_cpu": {"fleet_hourly": fleet_avg, "vm_dim": source_avg, "largest_category_diff": category_avg_diff},
        "expected": {"readings": lake_rows, "gaps": gaps["gap_count"], "missing_readings": gaps["missing_readings"],
                     "deployments": owners["total"], "deployments_with_missing": owners["with_missing"]},
    }
    h, d = sums["gaps_hourly"], sums["gaps_by_deployment"]
    checks = {
        "fleet_hourly_readings_eq_lake": sums["fleet_hourly_readings"] == lake_rows,
        "by_category_readings_eq_lake": sums["fleet_hourly_by_category_readings"] == lake_rows,
        "categories_add_up_to_fleet_in_every_hour": hours_differ == 0,
        "average_cpu_eq_vm_dim": abs(fleet_avg - source_avg) <= TOLERANCE and category_avg_diff <= TOLERANCE,
        "p95_holds_in_every_hour": wrong_p95 == 0,
        "p95_holds_in_every_hour_and_category": wrong_p95_cat == 0,
        "gaps_started_eq_step3": h["gaps_started"] == gaps["gap_count"],
        "missing_eq_step3": h["missing_readings"] == h["missing_in_gaps_started"] == gaps["missing_readings"],
        "missing_eq_due_minus_present_in_every_hour": missing_differ == 0,
        "deployments_eq_step5": (d["deployments"], d["with_missing"]) == (owners["total"], owners["with_missing"]),
        "deployment_readings_eq_lake": d["readings"] == lake_rows,
        "deployment_missing_eq_step3": d["missing_readings"] == gaps["missing_readings"],
    }
    return {"sums": sums, "checks": checks, "all_checks_passed": all(checks.values())}


def compare_grains(con) -> dict:
    """What 5 minutes, 1 hour and 1 day would each show: table length, and how far the worst
    moment for breaks stands out from a normal one."""
    out = {}
    for name, size in [("5_minutes", 300), ("1_hour", 3600), ("1_day", 86400)]:
        out[name] = rows(con, f"""
            WITH g AS (SELECT r.b, coalesce(k, 0) AS k FROM (SELECT DISTINCT ts // {size} AS b FROM running) r
                       LEFT JOIN (SELECT ts // {size} AS b, count(*) AS k FROM gap GROUP BY 1) USING (b))
            SELECT count(*) AS rows, max(k) AS most_gaps_started, quantile_disc(k, 0.5) AS median_gaps_started,
                   max(k) / quantile_disc(k, 0.5) AS peak_over_median, arg_max(b, k) AS peak_at FROM g""")[0]
    return out


def main():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='10GB'")
    tables = {}

    def make(name, order, build, *args):
        t = time.time()
        build(con, *args)
        tables[name] = save_table(con, name, order) | {"seconds": round(time.time() - t, 2)}
        print(name, tables[name], flush=True)

    make("fleet_hourly", "hour", build_fleet, "fleet_hourly", False)
    make("fleet_hourly_by_category", "hour, category", build_fleet, "fleet_hourly_by_category", True)
    t = time.time()
    build_gap_list(con)
    gap_list_s = round(time.time() - t, 2)
    make("gaps_hourly", "hour", build_gaps_hourly)
    make("gaps_by_deployment", "missing_readings DESC, deployment_id", build_gaps_by_deployment)

    t = time.time()
    result = {"tables": tables, "total_bytes": sum(x["bytes"] for x in tables.values())} | check(con)
    result["grain_comparison"] = compare_grains(con)
    result["seconds"] = {"gap_list_used_by_gaps_hourly": gap_list_s, "checks": round(time.time() - t, 2),
                         "total": round(time.time() - t0, 1)}
    (META / "agg_summary.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["all_checks_passed"] else 1)


if __name__ == "__main__":
    main()
