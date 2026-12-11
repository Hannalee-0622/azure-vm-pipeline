# Operations report: day 7

On day 7, 237,984 readings were missing, 0.36% of the expected readings, and the count fell 0.7% from the previous day, ranking 25 of 30 by missing readings. The worst hour was 22:00, with 11,504 missing readings, and there were 0 hours with a possible collection failure.

Running VMs stayed between 228,345 and 233,180. The largest share of VMs that stopped reporting was at 16:00, when 901 VMs stopped reporting, which is 0.39% of running VMs, and 100.0% of them came back later. Average CPU use was 9.7%, up 0.01 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 35,245 readings, or 14.8% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
