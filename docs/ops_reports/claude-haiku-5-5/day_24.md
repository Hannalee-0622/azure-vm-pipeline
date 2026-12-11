# Operations report: day 24

Day 24 had 360,004 missing readings, or 0.55% of the expected readings, ranking 7 of 30 by missing readings. Missing readings rose 2.6% from the previous day. The worst hour was 22:00, with 28,199 missing readings, and 3 hours, 00:00-00:59 and 21:00-22:59, had a possible collection failure.

In the hour 00:00, 12,204 running VMs, or 5.39% of the running VMs, stopped reporting, and all of them came back later. The number of running VMs stayed between 225,048 and 231,743. Average CPU use of the running VMs was 10.09%, which rose 0.54 pp from the previous day. Deployment nhMrnCLA had the most missing readings, 43,838 readings, or 12.2% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
