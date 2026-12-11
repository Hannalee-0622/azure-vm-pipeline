# Operations report: day 9

On Day 9, 250,229 readings were missing, which is 0.39% of the expected readings, and missing readings fell 10.2% from the previous day. The worst hour was 05:00, with 11,929 missing readings. No hours showed a possible collection failure.

The largest share of VMs stopped reporting at 01:00, when 757 VMs stopped, and all of them came back later. Running VMs stayed between 226,282 and 228,743, and average CPU use was 9.22%. The deployment with the most missing readings, PoB8gEmQ, had 35,967 missing readings, which is 14.4% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
