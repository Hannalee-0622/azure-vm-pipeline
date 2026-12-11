"""
The facts for each day's operations report, computed before any text is written.

The language model sees only this file, never the data. Each fact has a key, so a sentence can
name the fact behind every number and code can check it (see ops_verify.py).

Values are rounded here, once. The model then copies numbers and has nothing to calculate.

Almost everything comes from the summary tables in data/agg. The exception is which deployments
stood out on a day: gaps_by_deployment covers all 30 days together, so that part reads the gap
list from the lake, like check_day0_gaps.py. The result is saved, so reports never read the lake.

Output: data/meta/ops_facts.json
Usage: python ops_facts.py
"""
import json
import time

import duckdb

from build_aggregates import build_gap_list
from common import AGG, META
from make_figures import load_data

TOP_DEPLOYMENTS = 3


def short_id(deployment_id: str) -> str:
    """The last 8 characters before the closing "==". Many deployments share the same beginning,
    so shortening from the front would mix them up."""
    return deployment_id.rstrip("=")[-8:]


def hour_ranges(hours: list) -> str:
    """[15, 16, 17, 20] -> '15:00-17:59, 20:00-20:59'"""
    runs = []
    for h in hours:
        if runs and h == runs[-1][1] + 1:
            runs[-1][1] = h
        else:
            runs.append([h, h])
    return ", ".join(f"{a:02d}:00-{b:02d}:59" for a, b in runs)


def daily_deployments(con):
    """Missing readings per day and deployment. A gap over midnight counts on each day it covers,
    like missing_readings in gaps_hourly, so the two add up to the same daily totals."""
    return con.execute(
        """WITH due AS (
             SELECT vm_key, deployment_id, ts + 300 AS first_due, next_ts - 300 AS last_due,
                    unnest(range((ts + 300) // 86400, (next_ts - 300) // 86400 + 1)) AS day FROM gap
           )
           SELECT day, deployment_id, count(DISTINCT vm_key) AS vms,
                  sum((least(last_due, day * 86400 + 86100) - greatest(first_due, day * 86400)) // 300 + 1)::BIGINT AS missing
           FROM due GROUP BY ALL ORDER BY day, missing DESC, deployment_id""").df()


def day_facts(day: int, hours, deployments, total_by_day) -> dict:
    """hours: one row per hour for all 30 days. Day 0 has no day before, so it gets no change facts."""
    h, before = hours[hours["hour"] // 24 == day], hours[hours["hour"] // 24 == day - 1]
    missing, readings = int(h["missing_readings"].sum()), int(h["readings"].sum())
    cpu = lambda x: float((x["avg_cpu"] * x["readings"]).sum() / x["readings"].sum())
    worst, stopped = h.loc[h["missing_readings"].idxmax()], h.loc[h["share"].idxmax()]
    flagged = (h.loc[h["flagged"], "hour"] % 24).tolist()
    facts = {}

    def add(key, value, unit, meaning):
        facts[key] = {"value": value, "unit": unit, "meaning": meaning}

    add("missing_total", missing, "readings", "missing readings during the day")
    add("missing_share", round(100 * missing / (missing + readings), 2), "%", "missing readings as a share of the expected readings")
    add("missing_rank", f"{int((total_by_day > missing).sum()) + 1} of {len(total_by_day)}", "text", "rank of the day by missing readings; 1 is the day with the most")
    if len(before):
        add("missing_change", round(100 * (missing / int(before["missing_readings"].sum()) - 1), 1), "change %", "change in missing readings from the previous day")
    add("worst_hour", f"{int(worst.hour) % 24:02d}:00", "text", "hour with the most missing readings")
    add("worst_hour_missing", int(worst.missing_readings), "readings", "missing readings in that hour")
    add("failure_hours", len(flagged), "hours", "hours with a possible collection failure: an unusually large share of VMs stopped reporting")
    if flagged:
        add("failure_hours_when", hour_ranges(flagged), "text", "when those hours were")
    add("stopped_hour", f"{int(stopped.hour) % 24:02d}:00", "text", "hour in which the largest share of VMs stopped reporting")
    add("stopped_vms", int(stopped.vms_gap_started), "VMs", "VMs that stopped reporting in that hour")
    add("stopped_share", round(100 * float(stopped.share), 2), "%", "the same as a share of running VMs")
    # True by definition, not measured: a gap is only known once the VM reports again. It is a fact
    # of its own so that "many of them came back" can be checked.
    add("returned_share", 100.0, "%", "share of those stopped VMs that came back later")
    add("running_vms_min", int(h["running_vms"].min()), "VMs", "fewest running VMs in any hour")
    add("running_vms_max", int(h["running_vms"].max()), "VMs", "most running VMs in any hour")
    add("avg_cpu", round(cpu(h), 2), "%", "average CPU use of the running VMs")
    if len(before):
        add("avg_cpu_change", round(round(cpu(h), 2) - round(cpu(before), 2), 2), "change pp", "change in average CPU from the previous day, in percentage points")
    for n, d in enumerate(deployments.itertuples(), 1):
        add(f"deployment_{n}_id", short_id(d.deployment_id), "text", f"deployment with the number {n} most missing readings on this day (shortened id)")
        add(f"deployment_{n}_missing", int(d.missing), "readings", "its missing readings")
        add(f"deployment_{n}_share", round(100 * d.missing / missing, 1), "%", "its share of the day's missing readings")
    return facts


def main():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute("SET memory_limit='10GB'")
    figures = load_data()  # the same rule for unusual hours as the figure, so both name the same hours
    hours = figures["hourly"].merge(con.execute(
        f"""SELECT hour, readings, avg_cpu, vms_gap_started
            FROM '{AGG}/fleet_hourly.parquet' JOIN '{AGG}/gaps_hourly.parquet' USING (hour)""").df(), on="hour")
    totals = hours.groupby(hours["hour"] // 24)["missing_readings"].sum()

    build_gap_list(con)
    per_day = daily_deployments(con)
    if not (per_day.groupby("day")["missing"].sum() == totals).all():
        raise SystemExit("missing readings by deployment do not add up to the daily totals in data/agg")
    top = per_day.groupby("day").head(TOP_DEPLOYMENTS)
    ids = {short_id(i): i for i in sorted(per_day["deployment_id"].unique())}
    if len(ids) != per_day["deployment_id"].nunique():
        raise SystemExit("shortened deployment ids are not unique")

    days = {str(day): day_facts(day, hours, top[top["day"] == day], totals)
            for day in totals.index}
    (META / "ops_facts.json").write_text(json.dumps(
        {"deployment_ids": {k: v for k, v in ids.items() if v in set(top["deployment_id"])}, "days": days}, indent=1))
    print(f"{len(days)} days of facts in {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
