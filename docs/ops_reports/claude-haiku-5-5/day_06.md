# Operations report: day 6

Day 6 had 239,689 missing readings, which is 0.37% of the expected readings and rose 7.4% from the previous day. The day ranks 24 of 30 by missing readings. The worst hour was 16:00, with 11,322 missing readings.

The number of running VMs stayed between 227,457 and 231,665. At 19:00, 999 VMs stopped reporting, which is 0.43% of running VMs, and 100.0% of them came back later. There were no hours with a possible collection failure. The deployment PoB8gEmQ had the most missing readings, 34,234, or 14.3% of the day's total, and average CPU use was 9.69%, which rose 0.08 pp.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
