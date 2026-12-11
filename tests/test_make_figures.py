"""
Check that the figures are drawn from the saved summary tables, that nothing is recomputed,
and that their titles say what the data says.

Run: pytest tests/test_make_figures.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import build_aggregates  # noqa: E402
import check_baseline_trend  # noqa: E402
import common  # noqa: E402
import make_figures  # noqa: E402


@pytest.fixture
def made_up(tmp_path, monkeypatch):
    """30 days of made-up tables that no calculation on the real data could give."""
    agg, meta = tmp_path / "agg", tmp_path / "meta"
    agg.mkdir()
    meta.mkdir()
    shutil.copy(ROOT / "data" / "meta" / "rightsizing.json", meta)
    hours = "FROM (SELECT range::INTEGER AS hour FROM range(720))"
    # Most missing readings: day 3, hours 10-17. Unusual hour: 30.
    duckdb.execute(f"COPY (SELECT hour, 1000 + hour AS running_vms {hours}) TO '{agg}/fleet_hourly.parquet'")
    duckdb.execute(f"""COPY (SELECT hour, 1 + hour % 4 + (hour = 30)::INT * 500 AS vms_gap_started,
        hour % 50 + (hour BETWEEN 82 AND 89)::INT * 900 AS missing_readings {hours}) TO '{agg}/gaps_hourly.parquet'""")
    # Interactive: low on 3 of every 10 days. Unknown: busy at hours 22-3.
    # Delay-insensitive: highest at hour 9 on the first 25 days, then at hour 14.
    duckdb.execute(f"""COPY (SELECT hour, category, CASE category
            WHEN 'Interactive' THEN 20 - ((hour // 24) % 10 IN (4, 5, 6))::INT * 5
            WHEN 'Unknown' THEN 10 + (hour % 24 >= 22 OR hour % 24 <= 3)::INT * 5 
            ELSE 8 + (hour % 24 = if(hour < 600, 9, 14))::INT * 2.5 END::DOUBLE AS avg_cpu
        {hours}, (VALUES ('Interactive'), ('Delay-insensitive'), ('Unknown')) c(category)) TO '{agg}/fleet_hourly_by_category.parquet'""")
    duckdb.execute(f"""COPY (SELECT 'deployment' || range AS deployment_id, range + 5 AS vms, range / 100 AS missing_share_of_expected
        FROM range(30)) TO '{agg}/gaps_by_deployment.parquet'""")
    monkeypatch.setattr(make_figures, "AGG", agg)
    monkeypatch.setattr(make_figures, "META", meta)
    return agg, meta


def test_figures_only_read_the_saved_tables(made_up, tmp_path, monkeypatch):
    agg, meta = made_up
    figures = tmp_path / "figures"
    # There is no lake to fall back on, and every step that builds a table fails if it is called.
    monkeypatch.setattr(make_figures, "FIGURES", figures)
    monkeypatch.setattr(common, "LAKE", tmp_path / "no_lake")

    def forbidden(*args, **kwargs):
        raise AssertionError("a summary table was rebuilt")

    for name in ("build_fleet", "build_gap_list", "build_gaps_hourly", "build_gaps_by_deployment", "save_table"):
        monkeypatch.setattr(build_aggregates, name, forbidden)
    queries, real_connect = [], duckdb.connect

    class Recorder:
        def __init__(self):
            self.con = real_connect()

        def execute(self, sql):
            queries.append(sql)
            return self.con.execute(sql)

    monkeypatch.setattr(make_figures.duckdb, "connect", Recorder)

    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in [*agg.iterdir(), *meta.iterdir()]}
    make_figures.main()
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in [*agg.iterdir(), *meta.iterdir()]} == before
    assert queries and all(str(agg) in q and "lake" not in q and "GROUP BY" not in q.upper() for q in queries)
    assert len(list(figures.glob("*.png"))) == 6

    d = make_figures.load_data()
    assert d["hourly"]["missing_readings"].tolist() == [h % 50 + 900 * (82 <= h <= 89) for h in range(720)]
    assert d["hourly"].loc[d["hourly"]["flagged"], "hour"].tolist() == [30]
    assert d["deployments"]["vms"].tolist() == list(range(34, 24, -1))


def test_titles_follow_the_data(made_up):
    d = make_figures.load_data()
    assert make_figures.title_missing_by_hour(d) == "The 8 hours with the most missing readings are all on day 3, 10:00-17:59"
    assert make_figures.title_worst_deployments(d) == "The 10 worst deployments are missing 20-29% of their readings"
    assert make_figures.title_cpu_heatmap(d) == "Interactive CPU drops for 3 days every 10 days; Unknown is above average 22:00-03:59"
    assert make_figures.subtitle_cpu_heatmap(d) == "Delay-insensitive CPU is highest at 09:00-09:59 on 25 of 30 days"
    assert make_figures.title_running_vms(d).startswith("Between 1,000 and 1,719 VMs run in every hour of the 30 days")

    d["oversized"]["by_core"] = [{"core_bucket": "2", "median": 40.2}, {"core_bucket": "4", "median": 11}, {"core_bucket": ">24", "median": 70.9}]
    assert "below 41%; above 24 cores, half exceed 70%" in make_figures.title_p95_by_core(d)
    d["oversized"]["downsizing"]["by_threshold"]["20"] = {"core_hours_freed_share": 0.3, "core_hours_freed_if_peak_must_fit_share": 0.04}
    assert "from 30.0% to 4.0% if peaks must still fit (p95 below 20%)" in make_figures.title_core_hours_freed(d)


def test_a_title_that_is_no_longer_true_stops_the_script(made_up):
    d = make_figures.load_data()
    d["hourly"].loc[500, "missing_readings"] = 5000       # one of the worst hours is now on another day
    cat = d["category"]
    cat.loc[(cat["category"] == "Interactive") & (cat["hour"] // 24 == 9), "avg_cpu"] = 15  # breaks the rhythm
    cat.loc[(cat["category"] == "Delay-insensitive") & (cat["hour"] % 24 == 20) & (cat["hour"] < 360), "avg_cpu"] = 50  # no hour leads on most days
    d["oversized"]["by_core"] = [{"core_bucket": "2", "median": 80}, {"core_bucket": ">24", "median": 30}]
    d["oversized"]["downsizing"]["by_threshold"]["20"] = {"core_hours_freed_share": 0.1, "core_hours_freed_if_peak_must_fit_share": 0.1}
    for title in (make_figures.title_missing_by_hour, make_figures.title_cpu_heatmap, make_figures.subtitle_cpu_heatmap,
                  make_figures.title_p95_by_core, make_figures.title_core_hours_freed):
        with pytest.raises(ValueError, match="no longer supports"):
            title(d)


def test_panels_show_the_right_marks_and_ranges(made_up, monkeypatch):
    figures = {}
    monkeypatch.setattr(make_figures, "finish", lambda fig, name, *text: figures.update({name: (fig, text)}))
    d = make_figures.load_data()
    make_figures.missing_by_hour(d)
    make_figures.cpu_heatmap(d)

    top, bottom = figures["missing_by_hour"][0].axes
    assert len(top.lines) == 1 and not top.collections                      # only the missing readings
    assert bottom.collections[0].get_offsets()[:, 0].tolist() == [30]       # the unusual hour
    shares = d["hourly"]["share"]
    q1, q3 = (shares.quantile(q, interpolation="lower") for q in (0.25, 0.75))
    assert bottom.lines[1].get_ydata()[0] == pytest.approx(100 * (q3 + 3 * (q3 - q1)))

    fig, text = figures["cpu_heatmap"]
    assert text[-1] == make_figures.subtitle_cpu_heatmap(d)
    assert [ax.get_title() for ax in fig.axes if ax.get_title()] == [
        "Interactive\nrange 5.0 pp", "Delay-insensitive\nrange 2.5 pp", "Unknown\nrange 5.0 pp"]


def test_baseline_trend_separates_long_gaps(tmp_path, monkeypatch):
    # 20 readings missing in every hour, plus one gap that covers exactly the last 7 days (12 per hour).
    hours = "FROM (SELECT range::INTEGER AS hour FROM range(720))"
    duckdb.execute(f"COPY (SELECT hour, 1000 AS running_vms {hours}) TO '{tmp_path}/fleet_hourly.parquet'")
    duckdb.execute(f"""COPY (SELECT hour, 20 + (hour >= 552)::INT * 12 AS missing_readings, 1 AS gaps_started {hours})
        TO '{tmp_path}/gaps_hourly.parquet'""")
    duckdb.execute(f"""COPY (SELECT * FROM (VALUES (552 * 3600 - 300, 168 * 12), (0, 288))
        t(longest_gap_last_seen_ts, longest_gap_missing)) TO '{tmp_path}/vm_gaps.parquet'""")
    monkeypatch.setattr(check_baseline_trend, "AGG", tmp_path)
    monkeypatch.setattr(check_baseline_trend, "META", tmp_path)
    check_baseline_trend.main()
    r = json.loads((tmp_path / "baseline_trend.json").read_text())
    first, last = r["median_hour_first_days"], r["median_hour_last_days"]
    assert (first["missing_per_hour"], first["missing_in_gaps_over_1_day"], first["missing_in_other_gaps"]) == (20, 0, 20)
    assert (last["missing_per_hour"], last["missing_in_gaps_over_1_day"], last["missing_in_other_gaps"]) == (32, 12, 20)
    assert r["change_pct"]["missing_per_hour_per_1000_vms"] == 60


def test_report_trend_table_matches_the_saved_result():
    r = json.loads((ROOT / "data" / "meta" / "baseline_trend.json").read_text())
    report = (ROOT / "docs" / "report.md").read_text()
    for label, key, digits in [("Missing readings", "missing_per_hour", 0),
                               ("Missing readings per 1,000 running VMs", "missing_per_hour_per_1000_vms", 1),
                               ("Running VMs", "running_vms", 0),
                               ("Missing readings in gaps longer than 1 day", "missing_in_gaps_over_1_day", 0),
                               ("Missing readings in all other gaps", "missing_in_other_gaps", 0)]:
        row = re.search(rf"^\| {re.escape(label)} \| ([\d,.]+) \| ([\d,.]+) \| ([+-][\d.]+)% \|$", report, re.M)
        first, last, change = (float(x.replace(",", "")) for x in row.groups())
        assert abs(first - r["median_hour_first_days"][key]) <= 0.5 / 10**digits, label
        assert abs(last - r["median_hour_last_days"][key]) <= 0.5 / 10**digits, label
        assert abs(change - r["change_pct"][key]) <= 0.5, label


@pytest.mark.skipif(not (ROOT / "data" / "agg" / "fleet_hourly.parquet").exists(), reason="data/agg has not been built")
def test_report_uses_the_figure_titles():
    d = make_figures.load_data()
    report = (ROOT / "docs" / "report.md").read_text()
    for draw, title in make_figures.DRAW.items():
        assert f"(figures/{draw.__name__}.png)\n\n**{title(d)}**" in report
    assert f"\n{make_figures.subtitle_cpu_heatmap(d)}\n" in report


def test_figures_and_report_are_in_english():
    for path in (ROOT / "pipeline" / "make_figures.py", ROOT / "docs" / "report.md"):
        assert not re.search("[\u3131-\u318e\uac00-\ud7a3]", path.read_text()), path
