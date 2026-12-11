# Operations report: day 3

On Day 3, 198,593 readings were missing, which is 0.31% of expected readings, and missing readings rose 6.4% from the previous day. The worst hour was 17:00, with 9,650 missing readings. There were no hours with a possible collection failure. In the hour starting 16:00, 1,057 VMs stopped reporting, and all of those VMs came back later.

Running VMs ranged from 225,294 at the fewest to 231,656 at the most in any hour. Average CPU was 9.7%, and CPU rose 0.6 pp from the previous day. Deployment PoB8gEmQ had the most missing readings with 38,458, which is 19.4% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
