# Operations report: day 13

On Day 13, 265,227 readings were missing, which is 0.41% of expected readings and a change of -22.1% in missing readings from the previous day. The day ranks 20 of 30 by missing readings. The worst hour was 22:00, with 14,286 missing readings, and there were no hours with a possible collection failure.

The largest share of VMs stopped reporting at 17:00, when 858 VMs stopped reporting, and 100.0% of those VMs came back later. Running VMs ranged from 227,387 to 230,579 across the hours, and average CPU was 9.7%, a change of -0.11 pp. Deployment PoB8gEmQ had the most missing readings, 36,919, which is 13.9% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
