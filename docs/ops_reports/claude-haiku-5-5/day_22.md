# Operations report: day 22

Day 22 had 333,573 missing readings, 0.51% of the expected readings, ranking 13 of 30 by missing readings. Missing readings fell 24.4% from the previous day. The worst hour was 03:00, with 14,655 missing readings, and the same hour, 03:00, had the most VMs stop reporting: 759 VMs, or 0.33% of running VMs.

Of those stopped VMs, 100.0% came back later. There were no hours with a possible collection failure. Running VMs ranged from 224,921 to 229,194. Average CPU use of the running VMs was 9.51%, which fell 0.41 pp. Deployment nhMrnCLA had the most missing readings, 43,817, or 13.1% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
