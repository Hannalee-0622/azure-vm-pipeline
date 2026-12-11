"""
Draw the figures for docs/report.md from results that already exist. Nothing is recomputed:
this script reads the four small tables in data/agg and rightsizing.json,
never the lake.

Each title states the figure's main finding. Its numbers and times are worked out from the data,
and the script stops if the data no longer supports the sentence.

Output: docs/figures/*.png
Usage: python make_figures.py
"""
import json
import math

import duckdb
import matplotlib
matplotlib.use("Agg")  # draw to files; no window needed
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from common import AGG, META, ROOT

FIGURES = ROOT / "docs" / "figures"
BLUE, ORANGE, LIGHT_BLUE, DARK_BLUE = "#257de0", "#f47230", "#9dc8f7", "#0f4a96"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUES = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
MIN_VMS = 10             # smaller deployments reach extreme ratios through one broken VM
TOP_HOURS = 8            # how many of the worst hours the first title talks about
HEADLINE_P95 = "20"      # the p95 limit used in README and in the title; the others are for comparison


def set_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",  # comes with matplotlib, so figures look the same everywhere
        "font.size": 10.5, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
        "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False,
    })


def load_data() -> dict:
    """Read the saved results. Only filtering, sorting and joining by hour happen here."""
    con = duckdb.connect()
    read = lambda sql: con.execute(sql).df()
    hourly = read(
        f"""SELECT hour, running_vms, missing_readings, vms_gap_started / running_vms AS share
            FROM '{AGG}/fleet_hourly.parquet' JOIN '{AGG}/gaps_hourly.parquet' USING (hour) ORDER BY hour""")
    # The Step 5 rule for an unusual time, applied to hours: Q3 + 3 * (Q3 - Q1).
    q1, q3 = hourly["share"].quantile([0.25, 0.75], interpolation="lower")
    limit = q3 + 3 * (q3 - q1)
    hourly["flagged"] = hourly["share"] > limit
    return {
        "hourly": hourly, "share_limit": limit,
        "category": read(f"SELECT hour, category, avg_cpu FROM '{AGG}/fleet_hourly_by_category.parquet' ORDER BY hour"),
        "deployments": read(
            f"""SELECT deployment_id, vms, missing_share_of_expected AS share FROM '{AGG}/gaps_by_deployment.parquet'
                WHERE vms >= {MIN_VMS} ORDER BY share DESC, deployment_id LIMIT 10"""),
        "oversized": json.loads((META / "rightsizing.json").read_text())["oversized"],
    }


# --- titles: worked out from the data -------------------------------------------------------

def require(holds: bool, sentence: str) -> None:
    if not holds:
        raise ValueError(f"the data no longer supports this title: {sentence}")


def hour_range(first: int, last: int) -> str:
    """Both ends included: hours 16 to 23 are 16:00-23:59."""
    return f"{first:02d}:00-{last:02d}:59"


def title_missing_by_hour(d) -> str:
    top = sorted(d["hourly"].nlargest(TOP_HOURS, "missing_readings")["hour"])
    require(top[-1] - top[0] == TOP_HOURS - 1 and top[0] // 24 == top[-1] // 24, "the worst hours are one block on one day")
    return (f"The {TOP_HOURS} hours with the most missing readings are all on day {top[0] // 24}, "
            f"{hour_range(top[0] % 24, top[-1] % 24)}")


def title_worst_deployments(d) -> str:
    s = d["deployments"]["share"] * 100
    return f"The {len(s)} worst deployments are missing {s.min():.0f}-{s.max():.0f}% of their readings"


def title_p95_by_core(d) -> str:
    median = {r["core_bucket"]: r["median"] for r in d["oversized"]["by_core"]}
    above = median.pop(">24")
    low, high = math.ceil(max(median.values())), math.floor(above)
    require(low < high, "VMs above 24 cores are busier")
    return f"Up to 24 cores, half of the VMs have a p95 CPU below {low}%; above 24 cores, half exceed {high}%"


def title_core_hours_freed(d) -> str:
    r = d["oversized"]["downsizing"]["by_threshold"][HEADLINE_P95]
    free, fits = r["core_hours_freed_share"] * 100, r["core_hours_freed_if_peak_must_fit_share"] * 100
    require(fits < free, "savings drop if peaks must fit")
    return f"Core-hour savings drop from {free:.1f}% to {fits:.1f}% if peaks must still fit (p95 below {HEADLINE_P95}%)"


def low_day_runs(d) -> list:
    """Runs of low-CPU days for Interactive VMs. Days are split into low and high at the widest
    step between their sorted averages, so no limit has to be chosen by hand."""
    c = d["category"][d["category"]["category"] == "Interactive"]
    daily = c.groupby(c["hour"] // 24)["avg_cpu"].mean()
    values = sorted(daily)
    cut = max(range(1, len(values)), key=lambda i: values[i] - values[i - 1])
    runs = []
    for day in sorted(daily[daily < values[cut]].index):
        if runs and day == runs[-1][-1] + 1:
            runs[-1].append(day)
        else:
            runs.append([day])
    return runs


def busy_hours_unknown(d) -> tuple:
    """Hours of the day in which Unknown VMs are above their own average, as one block."""
    c = d["category"][d["category"]["category"] == "Unknown"]
    by_hour = c.groupby(c["hour"] % 24)["avg_cpu"].mean()
    busy = set(by_hour[by_hour > by_hour.mean()].index)
    starts = [h for h in busy if (h - 1) % 24 not in busy]
    require(len(starts) == 1, "Unknown VMs are busy in one block of hours")
    return starts[0], (starts[0] + len(busy) - 1) % 24


def title_cpu_heatmap(d) -> str:
    runs, last_day = low_day_runs(d), d["category"]["hour"].max() // 24
    steps = {b[0] - a[0] for a, b in zip(runs, runs[1:])}
    # The last run may be cut short by the end of the trace.
    lengths = {len(r) for r in runs if r[-1] != last_day}
    require(len(runs) >= 3 and len(steps) == 1 and len(lengths) == 1, "Interactive CPU drops at a fixed interval")
    return (f"Interactive CPU drops for {lengths.pop()} days every {steps.pop()} days; "
            f"Unknown is above average {hour_range(*busy_hours_unknown(d))}")


def subtitle_cpu_heatmap(d) -> str:
    """How often the same hour of the day is the busiest one for Delay-insensitive VMs."""
    c = d["category"][d["category"]["category"] == "Delay-insensitive"]
    busiest = c.loc[c.groupby(c["hour"] // 24)["avg_cpu"].idxmax(), "hour"] % 24
    hour, days = busiest.mode()[0], busiest.value_counts().max()
    require(days > len(busiest) / 2, "Delay-insensitive CPU is highest at the same hour on most days")
    return f"Delay-insensitive CPU is highest at {hour_range(hour, hour)} on {days} of {len(busiest)} days"


def title_running_vms(d) -> str:
    v = d["hourly"]["running_vms"]
    return (f"Between {v.min():,} and {v.max():,} VMs run in every hour of the {len(v) // 24} days "
            f"(a {100 * (v.max() - v.min()) / v.mean():.1f}% range)")


# --- drawing --------------------------------------------------------------------------------

def finish(fig, name: str, title: str, note: str, subtitle: str = "") -> None:
    fig.suptitle(title, x=0.015, y=0.985, ha="left", va="top", fontsize=12, color=INK)
    if subtitle:
        fig.text(0.015, 0.94, subtitle, ha="left", va="top", fontsize=10.5, color=MUTED)
    fig.text(0.015, 0.015, note, ha="left", va="bottom", fontsize=8.5, color=MUTED)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.png", dpi=180, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def day_axis(ax, hours: int) -> None:
    ax.set_xlim(0, hours)
    ax.set_xticks(range(0, hours + 1, 24 * 5), [str(d) for d in range(0, hours // 24 + 1, 5)])
    ax.set_xlabel("Days since the start of the trace")


def legend_above(ax) -> None:
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2, handletextpad=0.5)


def missing_by_hour(d) -> None:
    """Two panels: how many readings are missing, and how many VMs broke off. They are different
    measures, so the marks for unusual hours stay in the panel they are based on."""
    h = d["hourly"]
    f = h[h["flagged"]]
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6.6), sharex=True)
    top.plot(h["hour"], h["missing_readings"] / 1000, color=BLUE, lw=1.3)
    top.set_ylabel("Missing readings\n(thousands per hour)")

    bottom.plot(h["hour"], h["share"] * 100, color=BLUE, lw=1.3, label="VMs with a new gap")
    bottom.axhline(d["share_limit"] * 100, color=MUTED, lw=1, label=f"Limit for unusual hours: {d['share_limit'] * 100:.2f}%")
    bottom.scatter(f["hour"], f["share"] * 100, s=30, color=ORANGE, edgecolor="white", lw=0.8, zorder=3,
                   label=f"Possible collection failure ({len(f)} hours)")
    bottom.set_ylabel("VMs with a new gap\n(% of running VMs)")
    bottom.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, borderaxespad=0.2, handletextpad=0.5, columnspacing=1.4)

    for ax, column, scale, text in [(top, "missing_readings", 1 / 1000, "{:,.0f}"), (bottom, "share", 100, "{:.1%}")]:
        row = h.loc[h[column].idxmax()]
        late = row.hour > len(h) / 2  # write to the left of a late peak, so the label is not cut off
        ax.annotate(f"Day {int(row.hour) // 24}, {int(row.hour) % 24:02d}:00: {text.format(row[column])}",
                    (row.hour, row[column] * scale), xytext=(-10 if late else 10, -3),
                    textcoords="offset points", ha="right" if late else "left", fontsize=10)
        ax.set_ylim(0, h[column].max() * scale * 1.1)
        ax.grid(axis="y")
    day_axis(bottom, len(h))
    fig.subplots_adjust(left=0.1, right=0.98, top=0.92, bottom=0.14, hspace=0.26)
    finish(fig, "missing_by_hour", title_missing_by_hour(d),
           "Limit: Q3 + 3 × IQR of the hourly shares. Hours above it are unusual, not confirmed failures.")


def worst_deployments(d) -> None:
    t = d["deployments"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    bars = ax.barh([f"{i[:8]}…  ({v} VMs)" for i, v in zip(t["deployment_id"], t["vms"])], t["share"] * 100, color=BLUE, height=0.62)
    ax.bar_label(bars, fmt="%.0f%%", padding=5, color=INK, fontsize=10)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Missing share of expected readings (%)")
    ax.set_ylabel("Deployment (start of encrypted id)")
    ax.grid(axis="x")
    fig.subplots_adjust(left=0.25, right=0.97, top=0.9, bottom=0.2)
    finish(fig, "worst_deployments", title_worst_deployments(d),
           f"Only deployments with at least {MIN_VMS} VMs. In smaller ones, a single broken VM gives an extreme share.")


def p95_by_core(d) -> None:
    t = d["oversized"]["by_core"]
    y = range(len(t))[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.barh(y, [r["p75"] - r["p25"] for r in t], left=[r["p25"] for r in t], height=0.42, color=LIGHT_BLUE, label="Middle half of VMs (25th-75th percentile)")
    ax.scatter([r["median"] for r in t], y, s=95, color=DARK_BLUE, edgecolor="white", lw=1.5, zorder=3, label="Median VM")
    for r, pos in zip(t, y):
        ax.annotate(f"{r['median']:.0f}%", (r["median"], pos), xytext=(0, 14), textcoords="offset points", ha="center", fontsize=10)
    name = lambda b: "Over 24 cores" if b == ">24" else f"{b} cores"
    ax.set_yticks(y, [f"{name(r['core_bucket'])}\n({r['vms']:,} VMs)" for r in t])
    ax.set_ylim(-0.6, len(t) - 0.25)
    ax.set_xlim(0, 100)
    ax.set_xlabel("p95 CPU of each VM (%)")
    ax.set_ylabel("VM size")
    ax.grid(axis="x")
    legend_above(ax)
    fig.subplots_adjust(left=0.17, right=0.97, top=0.82, bottom=0.2)
    finish(fig, "p95_by_core", title_p95_by_core(d),
           "p95 CPU: 95% of a VM's 5-minute peaks are at or below it. VMs with at least 1 day of readings and under 5% missing.")


def core_hours_freed(d) -> None:
    t = d["oversized"]["downsizing"]["by_threshold"]
    free = [r["core_hours_freed_share"] * 100 for r in t.values()]
    fits = [r["core_hours_freed_if_peak_must_fit_share"] * 100 for r in t.values()]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for offset, values, color, label in [(-0.17, free, BLUE, "No condition on peaks"), (0.17, fits, ORANGE, "Highest peak must fit the smaller size")]:
        bars = ax.bar([i + offset for i in range(len(t))], values, width=0.31, color=color, label=label)
        ax.bar_label(bars, fmt="%.1f%%", padding=3, color=INK, fontsize=10)
    ax.set_xticks(range(len(t)), [f"Below {k}%" for k in t])
    ax.set_ylim(0, max(free) * 1.2)
    ax.set_xlabel("p95 CPU limit for choosing VMs to shrink (%)")
    ax.set_ylabel("Core-hours saved (% of all core-hours)")
    ax.grid(axis="y")
    legend_above(ax)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.82, bottom=0.2)
    finish(fig, "core_hours_freed", title_core_hours_freed(d),
           "Estimate for moving one size down (4→2, 8→4, 24→8 cores). VMs with 2 cores or more than 24 cores are not changed.")


def cpu_heatmap(d) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(10, 6.7), sharey=True)
    for ax, name in zip(axes, ["Interactive", "Delay-insensitive", "Unknown"]):
        c = d["category"][d["category"]["category"] == name]
        grid = c.assign(day=c["hour"] // 24, h=c["hour"] % 24).pivot(index="day", columns="h", values="avg_cpu")
        im = ax.imshow(grid, aspect="auto", cmap=BLUES, interpolation="nearest")
        ax.set_title(f"{name}\nrange {c['avg_cpu'].max() - c['avg_cpu'].min():.1f} pp", fontsize=10.5, color=INK, pad=6)
        ax.set_xticks(range(0, 24, 6))
        ax.set_xlabel("Hour of the trace day (h)")
        for s in ax.spines.values():
            s.set_visible(False)
        bar = fig.colorbar(im, ax=ax, orientation="horizontal", pad=0.13, fraction=0.04)
        bar.set_label("Average CPU (%)", color=MUTED)
        bar.outline.set_visible(False)
    axes[0].set_yticks(range(0, len(grid), 5))
    axes[0].set_ylabel("Days since the start of the trace")
    fig.subplots_adjust(left=0.065, right=0.985, top=0.83, bottom=0.11, wspace=0.08)
    finish(fig, "cpu_heatmap", title_cpu_heatmap(d),
           "Range: highest minus lowest hourly average, in percentage points (pp). Each panel has its own color scale. Hours are not clock time.",
           subtitle_cpu_heatmap(d))


def running_vms(d) -> None:
    h = d["hourly"]
    low, high = h.loc[h["running_vms"].idxmin()], h.loc[h["running_vms"].idxmax()]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(h["hour"], h["running_vms"] / 1000, color=BLUE, lw=1.6)
    for row, word, dy in [(low, "Lowest", -22), (high, "Highest", 10)]:
        ax.scatter(row.hour, row.running_vms / 1000, s=50, color=BLUE, edgecolor="white", lw=1.5, zorder=3)
        ax.annotate(f"{word}: {int(row.running_vms):,}", (row.hour, row.running_vms / 1000), xytext=(0, dy),
                    textcoords="offset points", ha="center", fontsize=10,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    ax.set_ylim(0, h["running_vms"].max() / 1000 * 1.2)
    ax.set_ylabel("VMs seen per hour (thousands)")
    ax.grid(axis="y")
    day_axis(ax, len(h))
    fig.subplots_adjust(left=0.08, right=0.98, top=0.88, bottom=0.21)
    finish(fig, "running_vms", title_running_vms(d),
           "VMs with at least one reading in that hour. Slightly more than the number running at any one moment.")


DRAW = {missing_by_hour: title_missing_by_hour, worst_deployments: title_worst_deployments, p95_by_core: title_p95_by_core,
        core_hours_freed: title_core_hours_freed, cpu_heatmap: title_cpu_heatmap, running_vms: title_running_vms}


def main():
    set_style()
    data = load_data()
    for draw, title in DRAW.items():
        draw(data)
        print(f"{draw.__name__}.png: {title(data)}")


if __name__ == "__main__":
    main()
