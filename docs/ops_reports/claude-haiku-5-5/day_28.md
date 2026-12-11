# Operations report: day 28

On Day 28, 358,297 readings were missing, 0.55% of the expected readings, ranking 8 of 30 by missing readings. Missing readings fell 1.1% from the previous day. The worst hour was 21:00, with 23,459 missing readings. There were 11 hours with a possible collection failure, at 08:00-08:59, 11:00-16:59, and 19:00-22:59.

In 21:00, 13,846 VMs stopped reporting, 6.01% of running VMs, and all of them came back later. Running VMs ranged from 226,701 to 231,114. Average CPU use of running VMs was 9.85%, down 0.1 pp. Deployment nhMrnCLA had the most missing readings, 36,053, or 10.1% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
