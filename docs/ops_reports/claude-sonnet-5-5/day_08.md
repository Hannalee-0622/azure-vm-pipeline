# Operations report: day 8

On Day 8, 278,566 readings were missing, which is 0.43% of expected readings and a rise of 17.1% in missing readings from the previous day. The hour with the most missing readings was 01:00, with 13,006 missing readings. There were no hours with a possible collection failure. In the hour starting 03:00, 975 VMs stopped reporting, and 100.0% of those VMs came back later.

Running VMs ranged from 226,610 at the fewest to 232,153 at the most across the hours of the day. Average CPU was 9.23%, a change of -0.47 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 36,374 missing readings, or 13.1% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
