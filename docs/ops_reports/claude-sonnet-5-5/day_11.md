# Operations report: day 11

On Day 11, 285,898 readings were missing, which is 0.44% of expected readings and rose 8.7% in missing readings from the previous day. The worst hour for missing readings was 23:00, with 14,567 missing readings. There were 0 hours with a possible collection failure. In the hour at 22:00, 868 VMs stopped reporting, and 100.0% of those VMs came back later.

Deployment PoB8gEmQ had the most missing readings, with 37,733 missing readings, or 13.2% of the day's missing readings. Running VMs ranged from 225,358 at the fewest to 230,123 at the most, and average CPU was 9.75%.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
