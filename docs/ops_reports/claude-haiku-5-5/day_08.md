# Operations report: day 8

Day 8 had 278,566 missing readings, 0.43% of expected readings, which rose 17.1% from the previous day and ranks 19 of 30 by missing readings. The worst hour was 01:00, with 13,006 missing readings, and there were no hours with a possible collection failure.

The largest share of stopped VMs was at 03:00, when 975 VMs stopped reporting, which is 0.42% of running VMs, and all of them came back later. Running VMs ranged from 226,610 to 232,153. Average CPU use was 9.23%, which fell 0.47 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 36,374, or 13.1% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
