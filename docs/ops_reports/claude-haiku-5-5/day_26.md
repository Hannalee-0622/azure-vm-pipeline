# Operations report: day 26

On Day 26, 420,306 readings were missing, which is 0.64% of the expected readings and ranks 3 of 30 by missing readings. Missing readings rose 21.7% from the previous day. The worst hour was 02:00, with 41,066 missing readings.

There were 2 hours with a possible collection failure, 02:00-03:59, when an unusually large share of VMs stopped reporting. In the peak hour, 02:00, 26,141 VMs stopped reporting, which is 11.35% of running VMs, and 100.0% of them came back later. Running VMs stayed between 226,765 and 232,407, and average CPU use was 9.97%. The deployment with the most missing readings, nhMrnCLA, had 43,859 missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
