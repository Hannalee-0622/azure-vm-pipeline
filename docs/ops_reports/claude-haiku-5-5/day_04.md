# Operations report: day 4

On Day 4, 232,456 readings were missing, which is 0.36% of the expected readings and rose 17.1% from the previous day. The worst hour was 01:00, with 14,119 missing readings, and the day ranks 26 of 30 by missing readings. There were no hours with a possible collection failure.

Running VMs stayed between 225,882 and 232,113 VMs throughout the day. The largest share of VMs stopped reporting at 00:00, when 1,366 VMs, or 0.59% of running VMs, went quiet, and all of them came back later. Average CPU use was 9.76%, and rose 0.06 pp from the previous day. The deployment with the most missing readings, PoB8gEmQ, had 37,472 missing readings, which is 16.1% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
