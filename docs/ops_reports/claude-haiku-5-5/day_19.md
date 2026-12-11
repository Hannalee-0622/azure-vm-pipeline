# Operations report: day 19

On day 19, 296,327 readings were missing, 0.45% of the expected readings, ranking 17 of 30 by missing readings. Missing readings fell 18.6% from the previous day, and the worst hour was 16:00, with 14,302 missing readings.

There were no hours with a possible collection failure, but 1,127 VMs stopped reporting at 16:00, which is 0.49% of running VMs, and all of them came back later. Running VMs ranged from 227,307 to 235,051, and average CPU use was 9.95%, up 0.14 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, 34,574, or 11.7% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
