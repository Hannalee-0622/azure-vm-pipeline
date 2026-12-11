# Operations report: day 0

Day 0 had 670,951 missing readings, which is 1.03% of expected readings and ranks 1 of 30 by missing readings. The worst hour was 21:00, with 90,758 missing readings. There were 9 hours with a possible collection failure, covering 15:00-23:59.

The largest share of VMs stopped reporting at 16:00, when 14,912 VMs stopped reporting, or 6.48% of running VMs. All of them came back later, at 100.0%. Running VMs ranged from 227,056 to 232,071, and average CPU was 9.71%. Deployment PoB8gEmQ had the most missing readings at 26,153, which is 3.9% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
