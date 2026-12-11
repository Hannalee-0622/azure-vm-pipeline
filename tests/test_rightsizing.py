"""
Check the right-sizing numbers on tiny data. Expected values are worked out by hand.

Run: pytest tests/test_rightsizing.py
"""
import json

import duckdb
import pytest

from test_load_safety import data, load, vm_row, write_gz  # noqa: F401  (shared fixture)
import build_vm_dim
import cross_file_checks
import gap_patterns
import rightsizing

DAY = 288  # readings


@pytest.fixture
def analyse(data, monkeypatch):  # noqa: F811
    for module in (cross_file_checks, rightsizing, gap_patterns):
        for name, folder in {"LAKE": "lake", "QUARANTINE": "quarantine", "META": "meta"}.items():
            if hasattr(module, name):
                monkeypatch.setattr(module, name, data / folder)

    def run(vms, wrong_p95=0):
        """vms: {name: (core bucket, [cpu_max per reading, None = missing], true p95)}"""
        readings, table = [], []
        for name, (cores, values, p95) in vms.items():
            readings += [[i * 300, name, 0, v, v] for i, v in enumerate(values) if v is not None]
            row = vm_row(name)
            row[4] = (len(values) - 1) * 300  # deleted_ts
            seen = [v for v in values if v is not None]
            row[5:8] = [max(seen), sum(seen) / len(seen), p95 + wrong_p95]
            row[9] = cores
            table.append(row)
        write_gz(data / "raw" / build_vm_dim.NAME, table)
        build_vm_dim.main()
        load(data, readings)
        cross_file_checks.main()
        rightsizing.main()

    run.result = lambda: json.loads((data / "meta" / "rightsizing.json").read_text())
    return run


def test_p95_is_a_real_reading_not_an_average_of_two(analyse):
    # 1..100, three times each. The 285th of 300 sorted values is 95; interpolation would give 95.05.
    analyse({"vm_a": ("4", [v for v in range(1, 101) for _ in range(3)], 95)})
    out = analyse.result()["compare_with_source"]
    assert out["passed"]
    assert out["p95_max_cpu"]["largest_diff_examples"][0]["from_lake"] == 95


def test_analysis_stops_if_vm_dim_disagrees(analyse):
    with pytest.raises(SystemExit, match="do not match vm_dim"):
        analyse({"vm_a": ("4", [5] * DAY, 5)}, wrong_p95=0.01)
    out = analyse.result()
    assert out["compare_with_source"]["p95_max_cpu"]["outside_tolerance"] == 1
    assert "oversized" not in out


def test_which_vms_are_kept(analyse):
    gap = lambda present, missing: [5] * (present - 1) + [None] * missing + [5]
    analyse({
        "one_day": ("2", [5] * DAY, 5),
        "too_short": ("2", [5] * (DAY - 1), 5),
        "under_5_percent": ("2", gap(DAY, 15), 5),  # 15 / 303 = 4.95%
        "over_5_percent": ("2", gap(DAY, 16), 5),   # 16 / 304 = 5.26%
    })
    v = analyse.result()["vms"]
    assert (v["kept_vms"], v["excluded_too_few_readings"], v["excluded_missing_ratio"]) == (2, 1, 1)


def test_core_hours_freed(analyse):
    analyse({  # every VM runs for 288 readings = 24 hours
        "a": ("4", [5] * DAY, 5),              # -> 2 cores: frees 2 * 24 = 48
        "b": ("8", [15] * (DAY - 1) + [60], 15),  # -> 4 cores: frees 96, but the peak becomes 120%
        "c": ("24", [28] * DAY, 28),           # -> 8 cores: frees 384, p95 becomes 84%
        "d": ("2", [5] * DAY, 5),              # already the smallest
        "e": (">24", [5] * DAY, 5),            # core count unknown
        "f": ("4", [90] * DAY, 90),            # busy
    })
    d = analyse.result()["oversized"]["downsizing"]
    assert d["total_without_above_24"]["core_hours"] == (4 + 8 + 24 + 2 + 4) * 24
    got = {t: (r["candidates"], r["can_shrink"], r["already_smallest"], r["size_unknown"], r["cores_freed"],
               r["core_hours_freed"], r["core_hours_freed_if_peak_must_fit"], r["p95_above_80_after"])
           for t, r in d["by_threshold"].items()}
    assert got == {
        "10": (3, 1, 1, 1, 2, 48, 48, 0),
        "20": (4, 2, 1, 1, 6, 144, 48, 0),
        "30": (5, 3, 1, 1, 22, 528, 432, 1),
    }
    assert d["by_threshold"]["30"]["core_hours_freed_share"] == pytest.approx(528 / 1008)


def test_gaps_carry_the_cpu_value_before_the_break(analyse):
    """One break inside a day and one over midnight."""
    values = [1] * 300
    values[10], values[11:13] = 7, [None, None]
    values[287], values[288] = 9, None  # reading 287 is the last of day 0
    analyse({"vm_a": ("2", values, 1)})
    g = analyse.result()["gaps"]
    assert g["found"] == {"gaps": 2, "missing": 3, "matches_step3": True}
    before, other = g["cpu_before"]["just_before_gap"], g["cpu_before"]["same_vms_other_readings"]
    assert (before["readings"], before["median"], before["p75"]) == (2, 7, 9)
    assert (other["readings"], other["p95"]) == (295, 1)  # 297 readings minus those two
