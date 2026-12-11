# Azure VM operations report: missing readings and VM size

This report summarizes CPU use of Azure VMs over 30 days in 2019, in one region, from a data set
published by Microsoft. It covers 2,695,548 VMs and 1,942,780,023 readings, one per VM every 5 minutes.

**Main points**
- Readings went missing most on the evening of day 0. This is real in the data, not a side effect
  of where the recording starts.
- Many VMs have low CPU use, but shrinking them saves little if their highest peaks must still fit:
  1.5% of core-hours instead of 9.5%, when choosing VMs with a p95 CPU below 20%.
- A language model can write the daily reports for 0.1 to 1.1 US cents each. Its numbers are checked by code, its judgments are not.
- The data cannot show why readings are missing, or how much money smaller VMs would save.

**Terms**
- **Day 0, 16:00** means 16 hours after the recording started. Real dates and clock times are not published.
- **Missing reading**: a 5-minute reading that should exist between a VM's first and last reading, but does not.
- **p95 CPU**: 95% of a VM's 5-minute peaks are at or below this value. It shows how busy the VM
  gets, leaving out its rarest spikes.
- **Core-hours**: cores × running time. A 4-core VM running for 10 hours uses 40.

## 1. When did readings go missing?

![Two panels over 30 days. Top: missing readings per hour, highest on day 0 at 21:00 with 90,758. Bottom: share of VMs with a new gap, highest on day 26 at 02:00 with 11.4%, and 66 hours above the 0.74% limit.](figures/missing_by_hour.png)

**The 8 hours with the most missing readings are all on day 0, 16:00-23:59**

- **This figure can show:** readings go missing in bursts, and in 66 hours an unusually large share of VMs stopped reporting (above the line in the lower panel), so a collection failure is possible.
- **It cannot show:** whether these were failures, maintenance or VMs being stopped. All three look the same: no reading.

**Why the worst hours and the worst moment differ.** The largest number of VMs to stop at the same
reading was 6,475, on day 26 at 02:40, but those gaps were short: 1.2 missing readings each on average.
In the evening of day 0, 82,547 gaps began over 8 hours and averaged 7.1 missing readings each, so far
more readings were lost in total.

### Is the normal level rising?

Yes, but this does not show that data collection got worse. The table compares the median hour, so
short bursts such as day 0 have little effect.

| Median hour | First 7 days | Last 7 days | Change |
|---|---|---|---|
| Missing readings | 8,923 | 14,280 | +60% |
| Missing readings per 1,000 running VMs | 39.0 | 62.4 | +60% |
| Running VMs | 228,183 | 228,328 | +0.1% |
| Missing readings in gaps longer than 1 day | 1,332 | 7,673 | +476% |
| Missing readings in all other gaps | 7,230 | 6,806 | -6% |

- **We can say:** the typical hour is missing 60% more readings at the end than at the start. The number of VMs did
  not change, so it is not the cause. The increase comes from a small group
  of VMs that were silent for more than a day: about 640 at a time in the last 7 days (7,673 missing readings per hour ÷ 12 per VM).
- **We cannot say:** that collection became less reliable. A gap is only known if the VM reported both before and after it,
  so no long gap can already be under way when the recording starts. Their number would climb from zero even if
  nothing changed. How much of the rise this explains is not known, nor is why these VMs were silent.

The split uses only each VM's longest gap, so the "longer than 1 day" row is a lower limit.

### Is day 0 really the worst day?

Yes. Two things could have made it look worse than it was, and neither explains it.

| Possible cause | Test | Result |
|---|---|---|
| Recording was unstable at the start | Are the gaps in the first hours? | No. Hours 0-14 average 1,116 new gaps per hour; hours 15-23 average 9,607 |
| Later gaps are undercounted because the recording ends | Compare days 0-28 using only gaps that ended within 24 hours | Day 0 is still first with 103,030 gaps; day 20 is second with 72,135 |

Between 15:00 and 23:59 on day 0, 82,526 VMs stopped reporting, 31% of the VMs seen in that period. They belong to
3,356 subscriptions, so this was not one customer. Most of them (81,105) stopped only once, and 99.5% of the gaps
ended within 65 minutes.

Day 0 is therefore shown as it is, without cutting the axis. **The last day may look better than it was:**
if a VM never came back before the recording ended, its gap cannot be counted.

## 2. Where are the missing readings?

![The ten deployments with the highest missing share, from 47% to 60%.](figures/worst_deployments.png)

**The 10 worst deployments are missing 47-60% of their readings**

- **This figure can show:** which deployments to check first, among those with at least 10 VMs.
- **It cannot show:** what these deployments run, or whether their VMs were stopped on purpose. Their ids are encrypted.

## 3. How busy are the VMs?

![Spread of p95 CPU by VM size. The median is 23% to 31% up to 24 cores, and 89% above.](figures/p95_by_core.png)

**Up to 24 cores, half of the VMs have a p95 CPU below 32%; above 24 cores, half exceed 88%**

- **This figure can show:** low CPU use is common at every size up to 24 cores, and VMs of the same size differ widely.
- **It cannot show:** whether the spare CPU is waste. A VM may be large because it needs memory, and only 438 VMs have more than 24 cores.

## 4. How much would smaller VMs save?

![Core-hours saved at three p95 limits: 4.8%, 9.5% and 12.7% without a condition on peaks, and 1.0%, 1.5% and 1.8% with one.](figures/core_hours_freed.png)

**Core-hour savings drop from 9.5% to 1.5% if peaks must still fit (p95 below 20%)**

- **This figure can show:** whether peaks must fit matters more than which p95 limit is chosen.
- **It cannot show:** money saved or speed after the change. It is an estimate without prices, memory or response times.

## 5. When is CPU use higher?

![Heatmaps of average CPU by day and hour. The range is 3.7 points for Interactive, 1.1 for Delay-insensitive and 14.2 for Unknown VMs.](figures/cpu_heatmap.png)

**Interactive CPU drops for 2 days every 7 days; Unknown is above average 18:00-05:59**

Delay-insensitive CPU is highest at 05:00-05:59 on 24 of 30 days

- **This figure can show:** a weekly rhythm in Interactive VMs and a daily one in Delay-insensitive VMs. The daily one is small: all hours lie between 7.7% and 8.8%, a range of 1.1 percentage points (pp).
- **It cannot show:** what runs at 05:00. Scheduled jobs are one possible reason, but the data does not name them. It also cannot show that the two low days are weekends, which is only a guess without real dates. Unknown VMs have no known purpose, so their rhythm cannot be explained.

## 6. Did the number of VMs change?

![VMs seen per hour, between 224,441 and 235,051 for the whole period.](figures/running_vms.png)

**Between 224,441 and 235,051 VMs run in every hour of the 30 days (a 4.6% range)**

- **This figure can show:** the number of VMs is steady, so it does not explain the bursts of missing readings.
- **It cannot show:** that the same VMs kept running. Most of the 2,695,548 VMs existed only briefly.

## 7. Daily reports written by a language model

A language model (LLM) wrote a short report for each of the 30 days, in [ops_reports](ops_reports). It saw only facts that code
had already calculated, never the data. Code then checked each text against those facts. A rejected text was rewritten once;
if it failed again, a fixed text filled in by code was published instead.

| 30 days, one report each | claude-haiku-5-5 | claude-sonnet-5-5 |
|---|---|---|
| First drafts accepted | 19 | 21 |
| Rewrites | 11 | 9 |
| Replaced by the fixed text | 1 | 1 |
| Numbers rejected in first drafts | 6 | 5 |
| Quantity words rejected in first drafts | 2 | 1 |
| Cost (USD) | 0.0318 | 0.3187 |
| Seconds per report | 6.4 | 4.1 |

**No rejected draft contained a wrong value.** Reading them showed right values in a form the rules do not allow, such as
"nine hours" instead of "9", or a change without saying whether it went up or down. Both replaced texts were true as well.
So this run shows that the checker is strict, not that it stopped errors. That it catches wrong values is shown by tests with
wrong texts written for that purpose.

**Quantity words** are checked against a share in the facts:

| Word | Allowed share | Why |
|---|---|---|
| all, every, each | exactly 100% | one exception makes it false |
| none, no | exactly 0% | one case makes it false |
| almost all | 95% to below 100% | our choice |
| most | above 50%, below 100% | more than half; at 100% the right word is "all" |
| many | 25% to below 100% | our choice: the word has no exact meaning |
| some | above 0%, up to 50% | our choice: above half, "most" says more |
| few | above 0%, up to 10% | our choice |

### What the checker cannot catch

- **Judgments without a number.** Three published reports say more than the facts do, all by claude-sonnet-5-5:
  day 28 ("the most notable problem was collection") states a cause that is only possible, day 7 ("nothing points to a collection
  problem") draws its own conclusion, and day 2 ("was quiet") describes a day with 186,632 missing readings.
- **Words that are not on its lists.** Causes, quantities and directions are found by fixed word lists. "After an update, VMs
  stopped" or "a large share" would pass.
- **A right number described the wrong way.** The sentence must name the right subject, but calling the lowest number of
  running VMs the highest would pass. So would naming the wrong deployment as the one with "the most" missing readings.
- **What is left out.** Seven facts are required. Leaving out any other fact, even an important one, is not noticed.
- **Wrong facts.** The text is compared with the calculated facts, not with the data. A mistake in the facts would appear in every report.
- **Clumsy sentences**, such as "fell -10.2%" on day 9 by claude-sonnet-5-5.

These reports are therefore drafts for a person to read, not messages to send without review.

## Where the numbers come from

`pipeline/make_figures.py` draws the figures from hourly summary tables (`data/agg`) and
`data/meta/rightsizing.json`. It does not read the full data set. The day 0 check does:
`pipeline/check_day0_gaps.py` writes its result to `data/meta/day0_gap_check.json`. The comparison of the first and
last 7 days comes from `pipeline/check_baseline_trend.py` and is saved in `data/meta/baseline_trend.json`.

For section 7, `pipeline/ops_facts.py` calculates the facts, `pipeline/ops_report.py` runs the models and `pipeline/ops_verify.py` checks
the texts. Every run is in `data/meta/llm_runs.jsonl`, the comparison in `data/meta/llm_comparison.json`, and the result of reading
the texts in `data/meta/llm_review.json`. The cost leaves out trial runs and 10 failed runs whose cost is only estimated.

Data: Microsoft, [Azure Public Dataset V2](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md), CC BY 4.0.
