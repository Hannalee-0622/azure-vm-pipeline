# Operations report: day 2

Day 2 had 186,632 missing readings, which is 0.29% of expected readings. Missing readings fell 25.8% from the previous day, and the worst hour was 01:00, with 8,920 missing readings.

No hours had a possible collection failure. The largest share of VMs stopped reporting at 05:00, when 814 VMs, or 0.36% of running VMs, went silent, and all of them came back later. Running VMs ranged from 224,799 to 228,303, and average CPU was 9.1%. Deployment PoB8gEmQ had the most missing readings, 38,507, or 20.6% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
