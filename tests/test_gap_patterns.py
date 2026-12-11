"""
Check how missing readings are sorted into patterns, on hand-made tables.

Run: pytest tests/test_gap_patterns.py
"""
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import gap_patterns  # noqa: E402

FAR = 10 * 86400  # a time far from any creation or deletion


@pytest.fixture
def con():
    return duckdb.connect()


def test_only_the_unusual_time_is_flagged(con):
    # 100 times with 1000 running VMs. 1, 2, 3 or 4 VMs break off each time, except 50 at one time.
    stopped = [1 + t % 4 for t in range(100)]
    stopped[3] = 50
    con.execute("CREATE TABLE running AS SELECT range * 300 AS ts, 1000 AS n FROM range(100)")
    con.execute("CREATE TABLE gap (ts INTEGER, missing INTEGER)")
    con.executemany("INSERT INTO gap VALUES (?, 1)", [[t * 300] for t, k in enumerate(stopped) for _ in range(k)])
    out = gap_patterns.by_start_time(con)
    # Q1 = 0.1%, Q3 = 0.3%, so the limit is 0.3 + 3 * 0.2 = 0.9%.
    assert out["limit_share"] == pytest.approx(0.009)
    assert con.execute("SELECT ts FROM flagged").fetchall() == [(900,)]
    assert out["flagged"]["share_of_gaps"] == pytest.approx(50 / sum(stopped))


def test_deployment_stops_together(con):
    con.execute("CREATE TABLE vm (deployment_id VARCHAR, subscription_id VARCHAR, created_ts INTEGER, deleted_ts INTEGER, n INTEGER, missing INTEGER)")
    con.execute("CREATE TABLE gap (deployment_id VARCHAR, ts INTEGER)")
    vms = [("half", 0, 9000)] * 4 + [("half", 6000, 9000)] * 4  # the last 4 start after the break
    vms += [("few", 0, 9000)] * 5 + [("single", 0, 9000)]
    con.executemany("INSERT INTO vm VALUES (?, 's', ?, ?, 10, 1)", vms)
    con.execute("INSERT INTO gap VALUES ('half', 300), ('half', 300), ('few', 300), ('few', 300), ('single', 300)")
    gap_patterns.by_owner(con)
    # half: 2 of 4 running VMs. few: 2 of 5. single: one VM alone is not "together".
    assert con.execute("SELECT * FROM together").fetchall() == [("half", 300, 2, 4)]


def test_each_gap_gets_one_label(con):
    con.execute("CREATE TABLE gap (ts INTEGER, next_ts INTEGER, cpu FLOAT, missing INTEGER, deployment_id VARCHAR, created_ts INTEGER, deleted_ts INTEGER)")
    con.execute("CREATE TABLE flagged (ts INTEGER)")
    con.execute("CREATE TABLE together (deployment_id VARCHAR, ts INTEGER)")
    con.execute(f"INSERT INTO flagged VALUES ({FAR})")
    con.execute(f"INSERT INTO together VALUES ('dep', {FAR + 300})")
    end = gap_patterns.TRACE_END
    con.executemany("INSERT INTO gap VALUES (?, ?, ?, ?, ?, ?, ?)", [  # missing = 1, 2, 4, ... keeps every sum unique
        (FAR, FAR + 600, 0.5, 1, "x", 300, end - 300),              # same time, and low CPU
        (FAR + 300, FAR + 900, 50, 2, "dep", 300, end - 300),       # deployment together
        (FAR + 600, FAR + 1200, 50, 4, "x", FAR, end - 300),        # 10 minutes after creation
        (FAR + 600, FAR + 1200, 0.5, 8, "x", 300, end - 300),       # low CPU
        (FAR + 600, FAR + 1200, 50, 16, "x", 300, end - 300),       # none
        (600, 1200, 50, 32, "x", 0, end),                           # running since the start: creation time unknown
    ])
    out = gap_patterns.split_missing(con)
    assert {r["pattern"]: r["missing"] for r in out["first_match"]} == {
        "same_time": 1, "deployment_together": 2, "near_life_end": 4, "low_cpu": 8, "none": 48}
    assert out["overlapping"]["low_cpu"]["missing"] == 1 + 8
    assert sum(r["share_of_missing"] for r in out["first_match"]) == pytest.approx(1)
