"""
Check that the load never repeats or loses rows, using tiny hand-made files.

The real files have had no duplicates so far, so these cases are created on purpose.
Everything runs in pytest's temporary folder; data/ is never touched.

Run: pytest tests/test_load_safety.py
"""
import fcntl
import gzip
import json
import signal
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

PIPELINE = Path(__file__).resolve().parents[1] / "pipeline"
sys.path.insert(0, str(PIPELINE))
import build_vm_dim  # noqa: E402
import common  # noqa: E402
import ingest_batch  # noqa: E402

VMS = ["vm_a", "vm_b", "vm_c"]


def write_gz(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        f.writelines(",".join(map(str, r)) + "\n" for r in rows)


def vm_row(vm_id):
    return [vm_id, "sub", "dep", 0, 86400, 90, 10, 50, "Unknown", "2", "4"]


def count(path):
    return duckdb.execute(f"SELECT count(*) FROM read_parquet('{path}')").fetchone()[0]


@pytest.fixture
def data(tmp_path, monkeypatch):
    """Point both scripts at an empty temporary data folder."""
    paths = {
        "RAW": tmp_path / "raw", "LAKE": tmp_path / "lake", "STAGING": tmp_path / "lake" / "_staging",
        "QUARANTINE": tmp_path / "quarantine", "META": tmp_path / "meta", "LOCK": tmp_path / "ingest.lock",
    }
    for module in (build_vm_dim, ingest_batch):
        for name, path in paths.items():
            if hasattr(module, name):
                monkeypatch.setattr(module, name, path)
    return tmp_path


@pytest.fixture
def with_dim(data):
    write_gz(data / "raw" / build_vm_dim.NAME, [vm_row(v) for v in VMS])
    build_vm_dim.main()
    return data


def load(data, rows, file_no=1):
    write_gz(data / "raw" / common.readings_name(file_no), rows)
    ingest_batch.run(file_no, file_no, keep_raw=True)


def lake(data):
    return duckdb.execute(
        f"SELECT vm_id, r.ts, cpu_avg FROM read_parquet('{data}/lake/readings/*/*/*.parquet') r "
        f"JOIN '{data}/meta/vm_dim.parquet' USING (vm_key) ORDER BY ALL"
    ).fetchall()


def quarantine(data):
    return duckdb.execute(
        f"SELECT vm_id, ts, cpu_avg, reason FROM '{data}/quarantine/*.parquet' ORDER BY ALL"
    ).fetchall()


def test_duplicates_in_one_file(with_dim):
    load(with_dim, [
        [0, "vm_a", 1, 3, 2], [0, "vm_a", 1, 3, 2], [0, "vm_a", 1, 3, 2],  # same values, three times
        [0, "vm_b", 1, 3, 2], [0, "vm_b", 1, 3, 2], [0, "vm_b", 1, 9, 5],  # one row disagrees
        [0, "vm_c", 1, 3, 2], [0, "vm_c", 1, 300, 2],                      # the repeat is out of range
        [300, "vm_a", 1, 3, 2],                                            # same VM, other time
    ])
    assert lake(with_dim) == [("vm_a", 0, 2.0), ("vm_a", 300, 2.0), ("vm_c", 0, 2.0)]
    assert quarantine(with_dim) == [
        ("vm_a", 0, 2.0, "duplicate"), ("vm_a", 0, 2.0, "duplicate"),
        ("vm_b", 0, 2.0, "conflicting_duplicate"), ("vm_b", 0, 2.0, "conflicting_duplicate"),
        ("vm_b", 0, 5.0, "conflicting_duplicate"),
        ("vm_c", 0, 2.0, "out_of_range"),
    ]
    row = ingest_batch.read_log()[1]
    assert (row["duplicate"], row["conflicting_duplicate"], row["valid_rows"]) == ("2", "3", "3")


def test_repeated_vm_id_stops_the_dimension_build(with_dim):
    dim = with_dim / "meta" / "vm_dim.parquet"
    before = dim.read_bytes()
    write_gz(with_dim / "raw" / build_vm_dim.NAME, [vm_row(v) for v in ["vm_a", "vm_a", "vm_b"]])
    with pytest.raises(SystemExit, match="vm_dim not written"):
        build_vm_dim.main()
    assert dim.read_bytes() == before  # the earlier good table is untouched
    assert json.loads((with_dim / "meta" / "vm_dim_checks.json").read_text())["duplicate_vm_id"] == 1


def test_logged_file_missing_from_lake_is_loaded_again(with_dim, capsys):
    rows = [[0, "vm_a", 1, 3, 2], [3600, "vm_b", 1, 3, 2]]
    load(with_dim, rows)
    load(with_dim, rows)
    assert "already ingested" in capsys.readouterr().out
    ingest_batch.lake_files(1)[0].unlink()
    load(with_dim, rows)
    assert "loading again" in capsys.readouterr().out
    assert len(lake(with_dim)) == 2
    assert len(ingest_batch.read_log()) == 1


def test_old_quarantine_is_removed_on_reload(with_dim):
    load(with_dim, [[0, "vm_a", 1, 300, 2], [0, "vm_b", 1, 3, 2]])
    assert len(quarantine(with_dim)) == 1
    (with_dim / "meta" / "file_results.csv").unlink()
    load(with_dim, [[0, "vm_a", 1, 3, 2], [0, "vm_b", 1, 3, 2]])
    assert list((with_dim / "quarantine").iterdir()) == []
    assert len(lake(with_dim)) == 2


def test_second_run_is_refused(data):
    with open(data / "ingest.lock", "w") as other:
        fcntl.flock(other, fcntl.LOCK_EX)
        with pytest.raises(SystemExit, match="already running"):
            with ingest_batch.single_run():
                pass
    with ingest_batch.single_run():  # free again once the other run ends
        pass


def test_sigkill_while_moving_files(with_dim):
    """Kill a real process after it moved 1 of 3 files, then query and re-run."""
    rows = [[h * 3600, "vm_a", 1, 3, 2] for h in range(3)]
    write_gz(with_dim / "raw" / common.readings_name(1), rows)
    script = f"""
import os, signal, sys
from pathlib import Path
sys.path.insert(0, {str(PIPELINE)!r})
import ingest_batch as ib
d = Path({str(with_dim)!r})
ib.RAW, ib.LAKE, ib.STAGING = d / "raw", d / "lake", d / "lake" / "_staging"
ib.QUARANTINE, ib.META, ib.LOCK = d / "quarantine", d / "meta", d / "ingest.lock"
real = os.replace
def replace_then_die(src, dest):
    real(src, dest)
    os.kill(os.getpid(), signal.SIGKILL)
os.replace = replace_then_die
with ib.single_run():
    ib.run(1, 1, True)
"""
    p = subprocess.run([sys.executable, "-c", script], cwd=with_dim)
    assert p.returncode == -signal.SIGKILL
    assert count(f"{with_dim}/lake/readings/*/*/*.parquet") == 1  # readable, not yet complete
    assert (with_dim / "lake" / "_staging" / "file_001").exists()

    with ingest_batch.single_run():  # the killed process left no lock behind
        ingest_batch.run(1, 1, True)
    assert len(lake(with_dim)) == 3
    assert list((with_dim / "lake" / "_staging").rglob("*")) == []  # leftovers are cleaned up


def test_every_rule_quarantines_its_row(with_dim):
    """The real data broke no rule, so each rule is shown to work here."""
    late = 86400 + 300  # the test VMs are deleted at 86400
    load(with_dim, [
        [0, "vm_a", "", 3, 2],      # null_value
        [0, "vm_x", 1, 3, 2],       # unknown_vm: not in vm_dim
        [300, "vm_a", 1, 101, 2],   # out_of_range
        [600, "vm_a", 5, 3, 4],     # min_gt_max
        [900, "vm_a", 1, 3, 4],     # avg_outside_min_max
        [1201, "vm_a", 1, 3, 2],    # ts_not_aligned
        [late, "vm_a", 1, 3, 2],    # outside_vm_lifetime
        [1500, "vm_a", 1, 3, 2],    # valid
    ])
    assert sorted(reason for *_, reason in quarantine(with_dim)) == sorted([
        "null_value", "unknown_vm", "out_of_range", "min_gt_max",
        "avg_outside_min_max", "ts_not_aligned", "outside_vm_lifetime"])
    assert lake(with_dim) == [("vm_a", 1500, 2.0)]
