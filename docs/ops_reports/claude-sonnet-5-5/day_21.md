# Operations report: day 21

Day 21 had 441,199 missing readings, which is 0.68% of expected readings and rose 19.8% from the previous day. That ranks the day 2 of 30 by missing readings. There were 11 hours with a possible collection failure, covering 00:00-10:59, and the worst hour was 03:00 with 23,353 missing readings.

In that same hour, 4,880 VMs stopped reporting, which is 2.14% of running VMs, and all of those VMs came back later. Running VMs ranged from 226,068 at the fewest to 230,854 at the most, while average CPU was 9.92%, a change of -0.12 pp. Deployment nhMrnCLA had the most missing readings with 43,904, or 10.0% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
