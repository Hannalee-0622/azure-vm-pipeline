# Operations report: day 21

Day 21 had 441,199 missing readings, which is 0.68% of expected readings. The missing readings rank 2 of 30 across the days, and the missing count rose 19.8% from the previous day. The worst hour was 03:00, with 23,353 missing readings, and 11 hours between 00:00-10:59 showed a possible collection failure.

In 03:00, 4,880 VMs stopped reporting, which is 2.14% of running VMs, and 100.0% of those VMs came back later. Running VMs ranged from 226,068 to 230,854, and average CPU was 9.92%, which fell 0.12 pp from the previous day. The deployment with the most missing readings, nhMrnCLA, had 43,904 missing readings, or 10.0% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
