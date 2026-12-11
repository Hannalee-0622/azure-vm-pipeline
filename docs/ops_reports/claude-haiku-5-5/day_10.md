# Operations report: day 10

Day 10 had 262,923 missing readings, which is 0.41% of the expected readings. The missing count rose 5.1% from the previous day, and the worst hour was 23:00 with 12,743 missing readings. There were no hours with a possible collection failure.

The number of running VMs stayed between 225,801 and 229,823. The most VMs stopped reporting in 22:00, with 861 VMs, or 0.38% of running VMs, and 100.0% of them came back later. Average CPU use was 9.73%, up 0.51 pp from the previous day. The deployment with the most missing readings, PoB8gEmQ, had 29,754 missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
