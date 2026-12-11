# Operations report: day 1

Day 1 had 251,422 missing readings, which is 0.39% of the expected readings. That was a fall of 62.5% from the previous day, and the day ranks 22 of 30 by missing readings. The worst hour was 10:00, with 26,112 missing readings in that hour.

There were 2 hours with a possible collection failure, 02:00-02:59, 09:00-09:59. In the 09:00 hour, 4,863 VMs stopped reporting, which is 2.15% of running VMs, and 100.0% of those VMs came back later. The number of running VMs ranged from 225,617 to 231,707. Average CPU use was 9.12%, a fall of 0.59 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 33,314 missing readings, or 13.3% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
