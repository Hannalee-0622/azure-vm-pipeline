"""
Does the normal level of missing readings rise over the 30 days, and if so, is that a real change?

Compares the first and last 7 days by the median hour, which ignores short bursts such as day 0.

A rise alone proves little. A gap is only known if the VM reported both before and after it, so
long gaps cannot show up near either end of the recording: their number grows from zero at the
start even if nothing changes. Missing readings are therefore split into gaps longer than a day
and the rest. vm_gaps.parquet keeps only each VM's longest gap, so the long part is a lower limit.

Reads data/agg and vm_gaps.parquet, not the lake.
Output: data/meta/baseline_trend.json
Usage: python check_baseline_trend.py
"""
import json

import duckdb

from common import AGG, META
from gap_patterns import rows

DAYS = 7
LONG = 288  # readings in a day


def main():
    con = duckdb.connect()
    con.execute(
        f"""
        CREATE TEMP TABLE h AS
        WITH g AS (
          SELECT longest_gap_last_seen_ts + 300 AS first_due,
                 longest_gap_last_seen_ts + longest_gap_missing * 300 AS last_due
          FROM '{META}/vm_gaps.parquet' WHERE longest_gap_missing > {LONG}
        ), spread AS (
          SELECT *, unnest(range(first_due // 3600, last_due // 3600 + 1)) AS hour FROM g
        ), long AS (
          SELECT hour, sum((least(last_due, hour * 3600 + 3300) - greatest(first_due, hour * 3600)) // 300 + 1) AS n
          FROM spread GROUP BY hour
        )
        SELECT hour, running_vms, missing_readings, gaps_started, coalesce(n, 0)::BIGINT AS long_missing
        FROM '{AGG}/gaps_hourly.parquet' JOIN '{AGG}/fleet_hourly.parquet' USING (hour) LEFT JOIN long USING (hour)
        """
    )
    hours = con.execute("SELECT count(*) FROM h").fetchone()[0]
    period = lambda where: rows(con, f"""
        SELECT median(missing_readings) AS missing_per_hour,
               median(1000 * missing_readings / running_vms) AS missing_per_hour_per_1000_vms,
               median(running_vms) AS running_vms,
               median(long_missing) AS missing_in_gaps_over_1_day,
               median(missing_readings - long_missing) AS missing_in_other_gaps,
               median(gaps_started) AS gaps_started
        FROM h WHERE {where}""")[0]
    first, last = period(f"hour < {DAYS * 24}"), period(f"hour >= {hours - DAYS * 24}")
    result = {
        "days_compared": DAYS, "median_hour_first_days": first, "median_hour_last_days": last,
        "change_pct": {k: round(100 * (last[k] / first[k] - 1), 1) for k in first if first[k]},
    }
    (META / "baseline_trend.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
