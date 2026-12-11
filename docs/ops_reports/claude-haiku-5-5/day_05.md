# Operations report: day 5

Day 5 had 223,147 missing readings, which is 0.34% of expected readings. That ranks the day 27 of 30 by volume, and missing readings fell 4.0% from the previous day. The worst hour was 17:00, with 10,151 missing readings. No hours showed a possible collection failure.

The number of running VMs ranged from 227,339 to 232,539. Average CPU use was 9.61%, down 0.15 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 35,242 readings, or 15.8% of the day's total. At 16:00, 906 VMs stopped reporting, 0.4% of running VMs, and all of them came back later.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
