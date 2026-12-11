# Azure VM Telemetry Pipeline

A batch pipeline that loads 1.94 billion CPU readings from 2.7 million Azure VMs on one laptop,
checks every row, and asks two questions of the result: which VMs look larger than they need to
be, and what can be learned from the readings that are missing.

**Results in short**
- 195 raw files, 1,942,780,023 rows loaded. The stored row count matches the load log for every file.
- 166.6 GB of compressed CSV became 27.5 GB of Parquet (6.06x smaller).
- No row broke a validation rule and no reading is repeated. But 9,359,561 readings are missing
  inside VM lifetimes, spread over 237,623 VMs.
- Of the 349,825 VMs with enough data to judge, 45.0% have a p95 CPU below 20%. Moving them one
  size down would free an estimated 9.5% of core-hours, or only 1.5% if each VM's highest peak
  must still fit.

## Why this project

The work is mostly about trust: loading a data set that does not fit in memory, in a way that can
be stopped and restarted, without losing or repeating rows, and being able to prove it. The
analysis then shows what the checked data can and cannot support.

It uses Python, DuckDB and Parquet only. One laptop is enough for this size, so a cluster would
add work without adding anything to the result.

## Data source

[Azure Public Dataset V2](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md)
(Microsoft, 2019): 30 days of VM CPU use from one Azure region, with encrypted ids.

| Table | Content |
|---|---|
| readings, 195 files | time, VM id, and the min / max / average CPU % of each 5-minute interval |
| `vmtable`, 1 file | per VM: subscription, deployment, created and deleted time, CPU summary, category, core and memory size |

Times are seconds from the start of the trace, not real dates. A *reading* below is one row: one
VM in one 5-minute interval. *p95 CPU* is the 95th percentile of a VM's 5-minute maximum values,
so the VM was at or below it 95% of the time.

## How it works

```mermaid
flowchart LR
  V[vmtable] --> B[build_vm_dim.py] --> D[(vm_dim.parquet)]
  R[195 raw files] --> I[ingest_batch.py]
  D --> I
  I -->|valid rows| L[(lake: Parquet by day / hour)]
  I -->|invalid rows + reason| Q[(quarantine)]
  I --> F[file_results.csv]
  L --> C[cross_file_checks.py] --> G[(vm_gaps.parquet)]
  L --> A[rightsizing.py + gap_patterns.py]
  D --> A
  G --> A
  A --> J[rightsizing.json]
```

Each raw file is downloaded, checked, written to a staging folder, moved into the lake, logged,
and deleted before the next one starts.

```
pipeline/
  common.py             paths, column types, download helper
  build_vm_dim.py       vmtable -> vm_dim.parquet, with a short integer key per VM
  ingest_batch.py       raw files -> lake and quarantine
  summarize_ingest.py   compares the lake and quarantine with the load log
  cross_file_checks.py  repeated rows and missing readings across the whole lake
  rightsizing.py        CPU use per VM and the effect of smaller sizes
  gap_patterns.py       patterns in missing readings (called by rightsizing.py)
  compare_storage.py    Parquet size of raw file 1 with FLOAT and with DOUBLE
tests/                  small hand-made data with known answers
data/
  lake/readings/        day=D/hour=H/f<file_no>_<n>.parquet   (not in git)
  quarantine/           rejected rows with the reason          (not in git)
  meta/                 results; only the small .json and .csv files are in git
```

## Checks and results

**Each row, while loading.** The first rule a row breaks is stored with it in quarantine.

| Rule | A row is rejected if | Rejected |
|---|---|---|
| `null_value` | a field is empty | 0 |
| `unknown_vm` | the VM is not in `vmtable` | 0 |
| `out_of_range` | a CPU value is outside 0-100 | 0 |
| `min_gt_max` | min is above max | 0 |
| `avg_outside_min_max` | average is not between min and max | 0 |
| `ts_not_aligned` | time is not a multiple of 5 minutes | 0 |
| `outside_vm_lifetime` | time is before the VM's creation or after its deletion (see [Limits](#limits)) | 0 |
| `duplicate` | same VM, time and values as another row in the file; one copy is kept | 0 |
| `conflicting_duplicate` | same VM and time but different values; all copies are rejected | 0 |

Because the real data broke no rule, the tests feed in rows that break each one.

**The whole lake, after loading**

| Check | Result |
|---|---|
| Rows in the lake vs the load log, per file | equal for all 195 files |
| VMs in the lake vs `vmtable` | 2,695,548 in both |
| Repeated (VM, time) across files | 0 |
| Average, max and p95 CPU recomputed from the lake vs the values in `vmtable` | equal for every VM, within 0.00001 points |
| Missing readings between each VM's first and last reading | 9,359,561 of 1,952,139,584 expected (0.48%) |
| VMs with at least one missing reading | 237,623 (8.8%); median 4 missing, p95 42, max 7,514 |

The comparison with `vmtable` is the strongest check: those values were computed by the
publisher, so losing or changing readings on the way would show up there. It also means the
missing readings were already missing in the published data.

**Stopping a load half way.** This was a one-time experiment on the real data, with files 1-5:

1. Loaded the five files: 50,000,000 rows.
2. Removed file 4 from the lake but kept its log entry, so the loader had to notice and reload it.
3. Started the loader again and killed it with `SIGKILL` as soon as it began writing file 4.
   Three unfinished files were left, all in the staging folder. The lake could still be queried
   and returned the 40,000,000 rows of the other four files.
4. Ran the same command again. The lake was back to 50,000,000 rows, none repeated, and staging
   was empty. No query failed while it ran.

The result is in `resume_check.json`. Its script is not included, because it deletes loaded data.
An automated test does cover a kill at the other risky moment, while files are being moved into
the lake (`tests/test_load_safety.py`).

**Time.** Downloading took 18,571 s (about 5 hours), loading and checking 777 s, and writing about
30 s. The checks across files took 49 s and the analysis 147 s.

## Analysis results

### Which VMs look too large?

A VM is judged only if it has at least one day of readings (288) and fewer than 5% missing. That
keeps **349,825 VMs: 13% of all VMs, but 96.4% of all readings**. Most VMs are very short-lived;
the median VM has 7 readings, or 35 minutes.

There is no single right p95 limit, so three are shown. "One size down" means 4 to 2, 8 to 4 and
24 to 8 cores.

| p95 CPU below | VMs | Share | Can go one size down | Core-hours freed | Freed if the highest peak must fit |
|---|---|---|---|---|---|
| 10% | 84,137 | 24.1% | 27,607 | 4.8% | 1.0% |
| 20% | 157,503 | 45.0% | 47,842 | 9.5% | 1.5% |
| 30% | 187,291 | 53.5% | 60,572 | 12.7% | 1.8% |

- Most low-use VMs cannot shrink: they already have the smallest size, 2 cores.
- The choice that matters most is not the p95 limit but whether short peaks may be slowed down.
- The estimate assumes the size label is the core count, use stays the same, cores are equally
  fast, and memory, disk and network are not a constraint. VMs above 24 cores are left out
  because their exact size is not published.

### What do the missing readings look like?

| Pattern | Share of missing readings |
|---|---|
| Began at one of 428 times when unusually many VMs broke off together | 23.7% |
| At least half of a deployment's running VMs broke off together | 18.9% |
| CPU below 1% just before | 4.8% |
| Within an hour of the VM's first or last reading | 0.9% |
| None of these | 51.8% |

Each break is counted once, under the first pattern it matches, checked in the order: many VMs,
deployment, first or last hour, low CPU.

- Ten of 6,687 subscriptions hold 47.1% of the missing readings but 1.6% of all readings.
- Breaks longer than a day are 0.4% of all breaks but 45.9% of the missing readings.
- VMs were not quieter than usual before a break: median CPU was 6.8%, against 5.3% at other
  times on the same VMs.

These are patterns, not causes.

## Design decisions

| Decision | Why | Alternative |
|---|---|---|
| One file at a time; raw file deleted after loading | Disk use stays at the lake plus one raw file | Keep all raw files: no repeat downloads, but 166.6 GB more disk |
| Integer key instead of the long VM id | The id would be repeated on every reading | Keep the id: no join needed, but larger and slower |
| CPU stored as `FLOAT`, not `DOUBLE` | File 1 is 45.8% smaller. The largest error is 0.0000038 points, the rounding limit of `FLOAT` up to 100 | `DOUBLE`: exact, 1.845x the size |
| Reject rows into quarantine with a reason | A wrong rule can be found and its rows recovered | Delete them: simpler, but the loss is invisible |
| Copies with different values are all rejected | Nothing shows which one is right | Keep the first: hides the conflict |
| Write to staging, then rename into the lake | A rename is all or nothing, so a query never meets a half-written file. 2,005 queries ran during one load and none failed | Delta Lake or Iceberg: would also hide a file that is only partly moved, but adds a tool |
| Skip a file only if its stored rows match the log | An old log once made the loader skip files whose data was gone | Trust the log: faster, but wrong in that case |
| A lock held by the operating system | It is released even if the process is killed | A marker file: would stay behind and block the next run |
| Check repeated rows one day at a time | Less memory, and equal times always fall on the same day | One query over all rows: simpler, more memory |
| Exact p95 that picks a real reading | It matches the published values for every VM | Approximate or interpolated p95: would not match |
| Leave out VMs with 5% or more missing | p95 ignores the top 5%, so if that much is missing it could hide any value | Fill the holes with guesses |

## Limits

**What this data cannot answer**
- *Whether a VM can really be made smaller.* There is no memory, disk, network or response-time
  data, and no prices, so no cost saving is claimed.
- *Why readings are missing.* A stopped VM and a failed collector look the same: no row. Telling
  them apart needs VM start/stop events, collector logs and host maintenance records.
- *Whether this is true today, or elsewhere.* It is 30 days of 2019 from one region.

**What the checks do not prove**
- **`outside_vm_lifetime` cannot catch anything in this data.** For all 2,695,548 VMs, the created
  and deleted times are exactly the first and last reading. Its 0 is therefore not evidence of
  quality. For the same reason, a reading missing before a VM's first or after its last one
  cannot be seen.
- The other zeros mean that values are possible and consistent, not that they are correct.
- While a file is being moved into the lake, a query can briefly see only some of its rows.
- The pattern shares depend on the order in which patterns are checked. `rightsizing.json` also
  has the shares without an order.
- The stopped-load experiment was run once on five files, and its script is not included. Every other result file except
  `test_results.json` (a record of one test run) can be rebuilt with the scripts here.
- Rebuilt sizes in `storage_compare.json` differ slightly each time, because several threads write
  rows in a varying order. The stored values are the same, and so is the 45.8% when re-measured.

## How to run

Last run with Python 3.11.7, DuckDB 2.0.1, pandas 2.0.3 and pytest 7.4.0.

```
pip install duckdb==2.0.1 pandas pytest
```

**Tests only (a few seconds, no download):**
```
pytest tests --ignore tests/test_precision.py
```

**Everything.** This downloads 166.6 GB and keeps a 27.5 GB lake. Start with `--end 1` to try one file.
```
cd pipeline
python build_vm_dim.py
python ingest_batch.py --start 1 --end 195   # can be stopped and started again
python summarize_ingest.py
python cross_file_checks.py
python rightsizing.py
python compare_storage.py                    # optional; needs raw file 1 and downloads it again
```
The scripts must run in this order, and they replace the result files in `data/meta`.
`tests/test_precision.py` checks the `FLOAT` error on raw file 1 and downloads that file if needed.

All 19 tests pass. Every figure above comes from the `.json` files in [data/meta](data/meta);
percentages and rounded values are calculated from them.

## Credit

Data: Microsoft, Azure Public Dataset V2, licensed under
[CC BY 4.0](https://github.com/Azure/AzurePublicDataset/blob/master/LICENSE). The files in
`data/meta` are derived from it. The publisher asks users of the VM traces to cite: E. Cortez et al.,
[Resource Central: Understanding and Predicting Workloads for Improved Resource Management in
Large Cloud Platforms](https://www.microsoft.com/en-us/research/wp-content/uploads/2017/10/Resource-Central-SOSP17.pdf), SOSP 2017.
