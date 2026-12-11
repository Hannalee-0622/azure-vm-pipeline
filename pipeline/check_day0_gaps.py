"""
Day 0 has the most breaks of any day. Is that real, or a side effect of where the trace starts and ends?

Two side effects are possible:
  - start: if the first readings were unreliable, the breaks would sit in the first hours.
  - end: a break is only seen once the VM comes back, so late days could look too quiet. Counting
    only breaks that ended within 24 hours, on days 0-28, gives every day the same chance.

This is a close look at one incident, so it reads the lake (through the Step 5 gap list).

Output: data/meta/day0_gap_check.json
Usage: python check_day0_gaps.py
"""
import json
import time

import duckdb

from build_aggregates import build_gap_list
from common import AGG, META
from gap_patterns import rows

WINDOW = (15, 23)  # first and last hour of the busy part of day 0, seen in gaps_hourly


def main():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='10GB'")
    build_gap_list(con)
    lo, hi = WINDOW[0] * 3600, (WINDOW[1] + 1) * 3600 - 1
    result = {
        "top_days_all_gaps": rows(con, "SELECT ts // 86400 AS day, count(*) AS gaps FROM gap GROUP BY 1 ORDER BY 2 DESC LIMIT 5"),
        "top_days_equal_chance": rows(con, """SELECT ts // 86400 AS day, count(*) AS gaps FROM gap
            WHERE missing <= 288 AND ts < 29 * 86400 GROUP BY 1 ORDER BY 2 DESC LIMIT 5"""),
        "gaps_per_hour": rows(con, f"""SELECT
              (SELECT median(gaps_started) FROM '{AGG}/gaps_hourly.parquet') AS median_all_hours,
              (SELECT avg(gaps_started) FROM '{AGG}/gaps_hourly.parquet' WHERE hour < {WINDOW[0]}) AS day0_before_window,
              (SELECT avg(gaps_started) FROM '{AGG}/gaps_hourly.parquet' WHERE hour BETWEEN {WINDOW[0]} AND {WINDOW[1]}) AS day0_window""")[0],
        "window_hours": list(WINDOW),
        "window": rows(con, f"""SELECT count(*) AS gaps, count(DISTINCT vm_key) AS vms, count(DISTINCT subscription_id) AS subscriptions,
              count(DISTINCT deployment_id) AS deployments, avg((missing <= 13)::INT) AS share_back_within_65_minutes,
              (SELECT count(*) FROM vm WHERE created_ts <= {hi} AND deleted_ts >= {lo}) AS vms_seen_in_window
            FROM gap WHERE ts BETWEEN {lo} AND {hi}""")[0],
        "vms_with_one_gap_in_window": con.execute(
            f"SELECT count(*) FROM (SELECT vm_key FROM gap WHERE ts BETWEEN {lo} AND {hi} GROUP BY 1 HAVING count(*) = 1)").fetchone()[0],
    }
    w = result["window"]
    w["share_of_vms_hit"] = w["vms"] / w["vms_seen_in_window"]
    result["seconds"] = round(time.time() - t0, 1)
    (META / "day0_gap_check.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
