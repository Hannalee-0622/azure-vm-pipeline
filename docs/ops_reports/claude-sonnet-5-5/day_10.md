# Operations report: day 10

Day 10 had 262,923 missing readings, which is 0.41% of expected readings, and missing readings rose 5.1% from the previous day. The worst hour for missing readings was 23:00, with 12,743 missing readings. There were 0 hours with a possible collection failure. In the hour 22:00, 861 VMs stopped reporting, and all of them came back later.

Running VMs ranged from 225,801 at the fewest to 229,823 at the most in any hour. Average CPU was 9.73%, and CPU rose 0.51 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, at 29,754 missing readings, or 11.3% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
