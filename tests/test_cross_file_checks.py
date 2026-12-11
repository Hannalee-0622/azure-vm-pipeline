"""
Check the cross-file checks on tiny files with known repeats and gaps.

Run: pytest tests/test_cross_file_checks.py
"""
import json

import duckdb
import pytest

from test_load_safety import data, load, with_dim  # noqa: F401  (shared fixtures)
import cross_file_checks

DAY = 86400


@pytest.fixture
def checked(with_dim, monkeypatch):  # noqa: F811
    for name, folder in {"LAKE": "lake", "QUARANTINE": "quarantine", "META": "meta"}.items():
        monkeypatch.setattr(cross_file_checks, name, with_dim / folder)

    def run(*files):
        for n, rows in enumerate(files, start=1):
            load(with_dim, rows, file_no=n)
        cross_file_checks.main()
        return with_dim, json.loads((with_dim / "meta" / "cross_file_checks.json").read_text())

    return run


def test_repeats_across_files(checked):
    folder, out = checked(
        [[0, "vm_a", 1, 3, 2], [0, "vm_b", 1, 3, 2], [0, "vm_c", 1, 3, 2]],
        [[0, "vm_a", 1, 3, 2], [0, "vm_b", 1, 9, 5], [300, "vm_c", 1, 3, 2]],
    )
    r = out["repeated_rows"]
    assert (r["same_value_pairs"], r["same_value_extra_rows"]) == (1, 1)
    assert (r["conflicting_pairs"], r["conflicting_rows"], r["pairs_crossing_files"]) == (1, 2, 2)
    assert r["rows"] == 6  # the lake still holds every row
    saved = duckdb.execute(
        f"SELECT reason, file_no, copy_no FROM '{folder}/quarantine/cross_file/*.parquet' ORDER BY ALL"
    ).fetchall()
    assert saved == [("conflicting_duplicate", 1, 1), ("conflicting_duplicate", 2, 2),
                     ("duplicate", 1, 1), ("duplicate", 2, 2)]
    assert out["gaps"]["missing_readings"] == 0  # a repeated reading must not hide or create a gap


def test_gaps_inside_a_day_and_over_midnight(checked):
    folder, out = checked([
        [0, "vm_a", 1, 3, 2], [300, "vm_a", 1, 3, 2], [1200, "vm_a", 1, 3, 2],  # 600 and 900 missing
        [DAY - 600, "vm_b", 1, 3, 2], [DAY, "vm_b", 1, 3, 2],                   # DAY - 300 missing
        [DAY - 300, "vm_c", 1, 3, 2], [DAY, "vm_c", 1, 3, 2],                   # no gap over midnight
    ])
    g = out["gaps"]
    assert (g["vms"], g["vms_with_missing"], g["missing_readings"], g["gap_count"]) == (3, 2, 3, 2)
    assert [(t["longest_gap_minutes"], t["longest_gap_last_seen_ts"]) for t in g["longest_gap_top10"]] == [
        (10, 300), (5, DAY - 600)]
    assert all(out["checks"].values())


def test_longest_gap_is_one_break_not_the_sum(checked):
    folder, _ = checked([
        # vm_a: 300 missing, then 900-1500 missing, then 2100-2700 missing (a tie)
        [0, "vm_a", 1, 3, 2], [600, "vm_a", 1, 3, 2], [1800, "vm_a", 1, 3, 2], [3000, "vm_a", 1, 3, 2],
        [0, "vm_b", 1, 3, 2],  # a single reading has no gap
    ])
    got = duckdb.execute(
        f"""SELECT expected, actual, missing, gap_count, longest_gap_missing, longest_gap_minutes,
                   longest_gap_last_seen_ts FROM '{folder}/meta/vm_gaps.parquet' ORDER BY vm_key""").fetchall()
    # 0..3000 in steps of 300 is 11 readings; 1 + 3 + 3 = 7 are missing; the first of the two longest is named.
    assert got == [(11, 4, 7, 3, 3, 15, 600), (1, 1, 0, 0, 0, 0, None)]
