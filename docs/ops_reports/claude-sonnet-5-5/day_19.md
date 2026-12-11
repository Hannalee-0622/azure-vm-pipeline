# Operations report: day 19

Day 19 had 296,327 missing readings, which is 0.45% of expected readings, and missing readings fell 18.6% from the previous day. The worst hour for missing readings was 16:00, with 14,302 missing readings. There were no hours with a possible collection failure. In the hour at 16:00, 1,127 VMs stopped reporting, and all of them came back later.

Running VMs ranged from 227,307 at the fewest to 235,051 at the most. Average CPU was 9.95%, and CPU rose 0.14 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 34,574 missing readings, or 11.7% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
