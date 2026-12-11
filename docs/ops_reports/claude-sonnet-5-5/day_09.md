# Operations report: day 9

Day 9 had 250,229 missing readings, which is 0.39% of expected readings, and missing readings fell -10.2% from the previous day. The day ranks 23 of 30 by missing readings. There were no hours with a possible collection failure. The worst hour for missing readings was 05:00, with 11,929 missing readings.

Running VMs ranged from 226,282 at the fewest to 228,743 at the most, and average CPU was 9.22%, a change of -0.01 pp. The largest share of VMs that stopped reporting came at 01:00, when 757 VMs stopped, and all of them came back later. Deployment PoB8gEmQ had the most missing readings at 35,967, which is 14.4% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
