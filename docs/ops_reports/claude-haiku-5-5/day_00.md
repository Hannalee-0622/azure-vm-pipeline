# Operations report: day 0

The day had 670,951 missing readings, 1.03% of the expected readings, ranking 1 of 30 days by missing readings. The worst hour was 21:00, with 90,758 missing readings. 9 hours, between 15:00-23:59, showed a possible collection failure.

In the hour 16:00, 14,912 VMs stopped reporting, which is 6.48% of running VMs, and 100.0% of them came back later. The number of running VMs stayed between 227,056 and 232,071. Average CPU use of running VMs was 9.71%. The deployment PoB8gEmQ had the most missing readings, 26,153 readings, or 3.9% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
