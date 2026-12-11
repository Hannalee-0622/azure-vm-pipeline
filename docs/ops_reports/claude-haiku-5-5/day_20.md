# Operations report: day 20

Day 20 had 368,329 missing readings, 0.56% of expected readings, ranking 4 of 30 by missing readings. The count of missing readings rose 24.3% from the previous day. The worst hour was 23:00, with 23,466 missing readings. There were 21 hours of possible collection failure between 03:00-23:59.

In the 23:00 hour, 4,964 VMs stopped reporting, 2.15% of running VMs, and 100.0% of them came back later. Running VMs ranged from 226,881 to 231,413. Average CPU was 10.04%, having risen 0.09 pp from the previous day. The deployment with the most missing readings, PoB8gEmQ, had 31,444 missing readings, 8.5% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
