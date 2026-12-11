# Operations report: day 23

Day 23 had 350,904 missing readings, 0.54% of the expected readings, ranking 9 of 30 by missing readings. The missing readings rose 5.2% from the previous day. The worst hour was 19:00, with 37,562 missing readings, and in that hour 22,024 VMs stopped reporting, 9.74% of running VMs. That hour was the only one of 1 hour with a possible collection failure, 19:00-19:59.

All of those stopped VMs came back later. Running VMs stayed between 224,441 and 226,550 in any hour, and average CPU use of the running VMs was 9.55%, which rose 0.04 pp. Deployment nhMrnCLA had the most missing readings, 43,819, or 12.5% of the day's total, followed by PoB8gEmQ and k+kQMvWQ.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
