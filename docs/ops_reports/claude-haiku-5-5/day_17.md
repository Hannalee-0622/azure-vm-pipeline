# Operations report: day 17

Day 17 had 336,546 missing readings, 0.51% of the expected readings. That ranks 12 of 30 by missing readings, and the count rose 10.7% from the previous day. The worst hour was 07:00, with 15,318 missing readings in that hour.

The running VMs ranged from 227,073 to 233,619 across the day. In the hour 07:00, 924 VMs stopped reporting, which is 0.41% of running VMs, and 100.0% of them came back later. There were no hours with a possible collection failure. Average CPU use was 9.65%, a rise of 0.53 pp from the previous day. Deployment vUY6x4Gw had the most missing readings, with 55,584 readings, or 16.5% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
