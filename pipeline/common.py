"""Shared paths and helpers for the Azure VM telemetry pipeline."""
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LAKE = ROOT / "data" / "lake"          # validated readings, partitioned by day/hour
STAGING = LAKE / "_staging"            # files still being written; never query this
QUARANTINE = ROOT / "data" / "quarantine"  # rows that failed validation, kept for inspection
META = ROOT / "data" / "meta"          # dimension tables and run results

AGG = ROOT / "data" / "agg"            # small summary tables for dashboards
LOCK = ROOT / "data" / "ingest.lock"   # held while an ingest is running

BASE_URL = "https://github.com/Azure/AzurePublicDataset/releases/download/dataset-v2"
N_FILES = 195

READING_COLS = {"ts": "BIGINT", "vm_id": "VARCHAR", "cpu_min": "DOUBLE", "cpu_max": "DOUBLE", "cpu_avg": "DOUBLE"}
VMTABLE_COLS = {
    "vm_id": "VARCHAR", "subscription_id": "VARCHAR", "deployment_id": "VARCHAR",
    "created_ts": "BIGINT", "deleted_ts": "BIGINT",
    "max_cpu": "DOUBLE", "avg_cpu": "DOUBLE", "p95_max_cpu": "DOUBLE",
    "category": "VARCHAR", "core_bucket": "VARCHAR", "memory_bucket": "VARCHAR",
}


def readings_name(i: int) -> str:
    return f"trace_data_vm_cpu_readings_vm_cpu_readings-file-{i}-of-{N_FILES}.csv.gz"


def download(name: str, dest: Path, retries: int = 3) -> float:
    """Download one release asset with curl; returns seconds taken."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Download to a .part file and rename only on success, so an interrupted
    # download never leaves a truncated file that a later run would mistake for complete.
    part = dest.with_name(dest.name + ".part")
    t0 = time.time()
    for attempt in range(1, retries + 1):
        r = subprocess.run(
            ["curl", "-sSL", "--fail", "-o", str(part), f"{BASE_URL}/{name}"],
            capture_output=True, text=True,
        )
        if r.returncode == 0:
            part.rename(dest)
            return time.time() - t0
        time.sleep(5 * attempt)
    raise RuntimeError(f"download failed for {name}: {r.stderr.strip()}")
