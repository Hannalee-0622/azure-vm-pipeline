# Operations report: day 6

Day 6 had 239,689 missing readings, which is 0.37% of expected readings, and missing readings rose 7.4% from the previous day. The worst hour for missing readings was 16:00, with 11,322 missing readings, and there were 0 hours with a possible collection failure. The day ranks 24 of 30 by missing readings.

The deployment with the most missing readings was PoB8gEmQ, with 34,234 missing readings, or 14.3% of the day's missing readings. In the hour starting 19:00, 999 VMs stopped reporting, and all of them came back later. Running VMs ranged from 227,457 at the fewest to 231,665 at the most, and average CPU was 9.69%, which rose 0.08 pp from the previous day.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
