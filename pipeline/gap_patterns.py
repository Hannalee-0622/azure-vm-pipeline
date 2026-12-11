"""
Patterns in missing readings, used by rightsizing.py. They narrow down possible causes; none
of them proves a cause.

A gap is named by its last reading before the break (ts) and the next reading (next_ts).
Every pattern is compared with how often it would be seen anyway, because "40% of gaps follow
low CPU" means nothing if 40% of all readings are low CPU.
"""
import json

from common import LAKE, META

STEP = 300
HOUR = 3600
TRACE_END = 2_591_400  # last ts in the lake
LOW_CPU = 1            # cpu_avg below 1%


def rows(con, sql: str) -> list:
    """Query result as a list of dicts, ready for JSON."""
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def load_gaps(con) -> None:
    """List all gaps with the CPU value just before them, and count readings per time and CPU level."""
    con.execute("CREATE TEMP TABLE gap0 (vm_key INTEGER, ts INTEGER, next_ts INTEGER, cpu FLOAT)")
    con.execute("CREATE TEMP TABLE edge (vm_key INTEGER, day INTEGER, first_ts INTEGER, last_ts INTEGER, last_cpu FLOAT)")
    con.execute("CREATE TEMP TABLE running (ts INTEGER, n BIGINT)")
    con.execute("CREATE TEMP TABLE hist (gap_vm BOOLEAN, bin INTEGER, n BIGINT)")
    days = sorted(int(p.name.split("=")[1]) for p in (LAKE / "readings").glob("day=*"))
    for day in days:
        src = f"read_parquet('{LAKE}/readings/day={day}/hour=*/*.parquet', hive_partitioning=false)"
        con.execute(
            f"""INSERT INTO gap0 SELECT vm_key, ts, nx, cpu_avg FROM (
                  SELECT vm_key, ts, cpu_avg, lead(ts) OVER (PARTITION BY vm_key ORDER BY ts) AS nx FROM {src}
                ) WHERE nx - ts > {STEP}""")
        con.execute(f"INSERT INTO edge SELECT vm_key, {day}, min(ts), max(ts), arg_max(cpu_avg, ts) FROM {src} GROUP BY 1")
        con.execute(f"INSERT INTO running SELECT ts, count(*) FROM {src} GROUP BY 1")
        # 0.1-point bins: 1.9B values become about 1,000 counters.
        con.execute(
            f"""INSERT INTO hist SELECT vm.missing > 0, floor(cpu_avg * 10)::INT, count(*)
                FROM {src} JOIN vm USING (vm_key) GROUP BY 1, 2""")
    con.execute(
        f"""INSERT INTO gap0 SELECT vm_key, last_ts, nf, last_cpu FROM (
              SELECT *, lead(first_ts) OVER (PARTITION BY vm_key ORDER BY day) AS nf FROM edge
            ) WHERE nf - last_ts > {STEP}""")
    con.execute(
        f"""CREATE TEMP TABLE gap AS
            SELECT g.*, (next_ts - ts) // {STEP} - 1 AS missing, subscription_id, deployment_id, created_ts, deleted_ts
            FROM gap0 g JOIN vm USING (vm_key)""")


def by_start_time(con) -> dict:
    """Flag times at which an unusually large share of running VMs broke off.

    Limit = Q3 + 3 * (Q3 - Q1) over all times (Tukey's "far out" rule). It is set by what is
    normal in this data and, unlike mean + 3 sd, the spikes themselves barely move it.
    """
    con.execute(
        """CREATE TEMP TABLE times AS
           SELECT r.ts, r.n AS running_vms, coalesce(g.vms, 0) AS vms, coalesce(g.missing, 0) AS missing,
                  coalesce(g.vms, 0) / r.n AS share
           FROM running r LEFT JOIN (SELECT ts, count(*) AS vms, sum(missing) AS missing FROM gap GROUP BY ts) g USING (ts)""")
    q1, med, q3 = con.execute("SELECT quantile_disc(share, [0.25, 0.5, 0.75]) FROM times").fetchone()[0]
    limit = q3 + 3 * (q3 - q1)
    con.execute(f"CREATE TEMP TABLE flagged AS SELECT * FROM times WHERE share > {limit!r}")
    out = {"share_q1": q1, "share_median": med, "share_q3": q3, "limit_share": limit,
           "median_vms_per_time": con.execute("SELECT quantile_disc(vms, 0.5) FROM times").fetchone()[0],
           "top10": rows(con, f"SELECT ts, ts // 86400 AS day, (ts % 86400) / 3600 AS hour, vms, running_vms, share, missing, share > {limit!r} AS flagged FROM times ORDER BY vms DESC, ts LIMIT 10")}
    for name, cond in [("flagged", f"share > {limit!r}"), ("stricter_1_percent", "share >= 0.01")]:
        out[name] = rows(con, f"""
            SELECT count(*) FILTER (WHERE {cond}) AS times, count(*) AS all_times,
                   sum(vms) FILTER (WHERE {cond}) / sum(vms) AS share_of_gaps,
                   sum(missing) FILTER (WHERE {cond}) / sum(missing) AS share_of_missing,
                   sum(running_vms) FILTER (WHERE {cond}) / sum(running_vms) AS share_of_readings FROM times""")[0]
    return out


def by_owner(con) -> dict:
    """Compare the top owners' share of missing readings with their share of all readings."""
    out = {}
    for key in ("subscription_id", "deployment_id"):
        con.execute(
            f"""CREATE OR REPLACE TEMP TABLE o AS
                SELECT v.*, row_number() OVER (ORDER BY missing DESC, {key}) AS rk FROM (
                  SELECT {key}, count(*) AS vms, count(*) FILTER (WHERE missing > 0) AS gap_vms,
                         sum(n) AS readings, sum(missing) AS missing FROM vm GROUP BY {key}) v""")
        r = rows(con, "SELECT count(*) AS total, count(*) FILTER (WHERE missing > 0) AS with_missing FROM o")[0]
        r["top"] = rows(con, """SELECT t AS top_n, sum(missing) FILTER (WHERE rk <= t) / sum(missing) AS share_of_missing,
                   sum(readings) FILTER (WHERE rk <= t) / sum(readings) AS share_of_readings,
                   sum(gap_vms) FILTER (WHERE rk <= t)::BIGINT AS gap_vms
                   FROM o, (VALUES (1), (10), (100)) x(t) GROUP BY t ORDER BY t""")
        out[key] = r
    # At least 2 VMs and at least half of the deployment's running VMs break off at the same reading.
    con.execute(
        """CREATE TEMP TABLE together AS
           SELECT deployment_id, ts, any_value(k) AS stopped, count(*) AS running FROM (
             SELECT deployment_id, ts, count(*) AS k FROM gap GROUP BY ALL HAVING count(*) >= 2
           ) g JOIN vm USING (deployment_id)
           WHERE vm.created_ts <= g.ts AND vm.deleted_ts > g.ts
           GROUP BY deployment_id, ts HAVING any_value(k) >= 0.5 * count(*)""")
    return out


def by_cpu_before(con) -> dict:
    """CPU just before a gap vs all other readings. The fair comparison is the same VMs."""
    con.execute("CREATE TEMP TABLE before_bins AS SELECT floor(cpu * 10)::INT AS bin, count(*) AS n FROM gap GROUP BY 1")
    groups = {
        "just_before_gap": "SELECT bin, n FROM before_bins",
        "same_vms_other_readings": "SELECT bin, sum(h.n) - coalesce(any_value(b.n), 0) AS n FROM hist h LEFT JOIN before_bins b USING (bin) WHERE gap_vm GROUP BY bin",
        "vms_without_gaps": "SELECT bin, sum(n) AS n FROM hist WHERE NOT gap_vm GROUP BY bin",
        "just_before_gap_longer_than_1_day": "SELECT floor(cpu * 10)::INT AS bin, count(*) AS n FROM gap WHERE missing > 288 GROUP BY 1",
    }
    out = {}
    for name, sql in groups.items():
        out[name] = rows(con, f"""
            WITH c AS (SELECT bin, n, sum(n) OVER (ORDER BY bin) AS cum, sum(n) OVER () AS total FROM ({sql}))
            SELECT max(total)::BIGINT AS readings, min(bin) FILTER (WHERE cum >= 0.25 * total) / 10 AS p25,
                   min(bin) FILTER (WHERE cum >= 0.5 * total) / 10 AS median,
                   min(bin) FILTER (WHERE cum >= 0.75 * total) / 10 AS p75,
                   min(bin) FILTER (WHERE cum >= 0.95 * total) / 10 AS p95,
                   sum(n) FILTER (WHERE bin < {LOW_CPU * 10}) / max(total) AS share_below_1 FROM c""")[0]
    return out


def near_life_ends(con) -> dict:
    """Gaps within an hour of created_ts / deleted_ts. VMs already there at the start of the trace,
    or still there at its end, have no known creation / deletion time and are not counted."""
    r = rows(con, f"""
        SELECT count(*) FILTER (WHERE created_ts > 0 AND ts - created_ts < {HOUR}) / count(*) AS gaps_after_created,
               count(*) FILTER (WHERE deleted_ts < {TRACE_END} AND deleted_ts - next_ts < {HOUR}) / count(*) AS gaps_before_deleted,
               sum(missing) FILTER (WHERE created_ts > 0 AND ts - created_ts < {HOUR}) / sum(missing) AS missing_after_created,
               sum(missing) FILTER (WHERE deleted_ts < {TRACE_END} AND deleted_ts - next_ts < {HOUR}) / sum(missing) AS missing_before_deleted
        FROM gap""")[0]
    r |= rows(con, f"""SELECT sum(least(n, 12)) FILTER (WHERE created_ts > 0) / sum(n) AS readings_after_created,
                             sum(least(n, 12)) FILTER (WHERE deleted_ts < {TRACE_END}) / sum(n) AS readings_before_deleted FROM vm""")[0]
    r |= rows(con, f"""SELECT count(*) FILTER (WHERE created_ts = first_ts) AS vms_created_ts_is_first_reading,
                              count(*) FILTER (WHERE deleted_ts = last_ts) AS vms_deleted_ts_is_last_reading, count(*) AS vms
                       FROM vm JOIN '{META}/vm_gaps.parquet' USING (vm_key)""")[0]
    return r


def split_missing(con) -> dict:
    """Give every gap the patterns it matches, and one first-match label so shares add up to 100%."""
    con.execute(
        f"""CREATE TEMP TABLE lab AS
            SELECT g.missing, f.ts IS NOT NULL AS same_time, t.ts IS NOT NULL AS deployment_together,
                   (created_ts > 0 AND g.ts - created_ts < {HOUR})
                     OR (deleted_ts < {TRACE_END} AND deleted_ts - next_ts < {HOUR}) AS near_life_end,
                   cpu < {LOW_CPU} AS low_cpu
            FROM gap g LEFT JOIN flagged f USING (ts)
            LEFT JOIN together t ON t.deployment_id = g.deployment_id AND t.ts = g.ts""")
    names = ["same_time", "deployment_together", "near_life_end", "low_cpu"]
    share = "count(*) AS gaps, count(*) / (SELECT count(*) FROM lab) AS share_of_gaps, sum(missing)::BIGINT AS missing, sum(missing) / (SELECT sum(missing) FROM lab) AS share_of_missing"
    first = "CASE " + " ".join(f"WHEN {n} THEN '{n}'" for n in names) + " ELSE 'none' END"
    length = "CASE WHEN missing = 1 THEN '1' WHEN missing <= 13 THEN '2-13' WHEN missing <= 288 THEN '14-288' ELSE 'over 288' END"
    return {
        "overlapping": {n: rows(con, f"SELECT {share} FROM lab WHERE {n}")[0] for n in names},
        "first_match": rows(con, f"SELECT {first} AS pattern, {share} FROM lab GROUP BY 1 ORDER BY missing DESC"),
        "first_match_without_low_cpu_none": rows(con, f"SELECT {share} FROM lab WHERE NOT (same_time OR deployment_together OR near_life_end)")[0],
        "by_length": rows(con, f"SELECT {length} AS missing_in_a_row, {share} FROM lab GROUP BY 1 ORDER BY min(missing)"),
        "none_by_length": rows(con, f"SELECT {length} AS missing_in_a_row, {share} FROM lab WHERE {first} = 'none' GROUP BY 1 ORDER BY min(missing)"),
    }


def analyze_gaps(con) -> dict:
    load_gaps(con)
    found = rows(con, "SELECT count(*) AS gaps, sum(missing)::BIGINT AS missing FROM gap")[0]
    step3 = json.loads((META / "cross_file_checks.json").read_text())["gaps"]
    found["matches_step3"] = (found["gaps"], found["missing"]) == (step3["gap_count"], step3["missing_readings"])
    return {"found": found, "start_times": by_start_time(con), "owners": by_owner(con),
            "cpu_before": by_cpu_before(con), "life_ends": near_life_ends(con),
            "split": split_missing(con)}
