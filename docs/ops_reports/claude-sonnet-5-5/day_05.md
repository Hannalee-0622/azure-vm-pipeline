# Operations report: day 5

Day 5 had 223,147 missing readings, which is 0.34% of expected readings and fell 4.0% from the previous day. The hour with the most missing readings was 17:00, with 10,151 missing readings, and there were 0 hours with a possible collection failure. In the hour starting 16:00, 906 VMs stopped reporting, and 100.0% of those VMs came back later.

Running VMs ranged from 227,339 at the fewest to 232,539 at the most in any hour. Average CPU was 9.61%, a change of -0.15 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, at 35,242 missing readings, or 15.8% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
