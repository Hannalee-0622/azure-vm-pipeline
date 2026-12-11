# Operations report: day 11

On Day 11, 285,898 readings were missing, 0.44% of the expected readings. That rose 8.7% from the previous day, ranking 18 of 30 by missing readings. The worst hour was 23:00, with 14,567 missing readings, and no hours had a possible collection failure.

Running VMs ranged from 225,358 to 230,123 per hour, and average CPU of the running VMs was 9.75%. In the hour 22:00, 868 VMs, or 0.38% of running VMs, stopped reporting, and 100.0% of them came back later. Deployment PoB8gEmQ had the most missing readings, with 37,733, or 13.2% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
