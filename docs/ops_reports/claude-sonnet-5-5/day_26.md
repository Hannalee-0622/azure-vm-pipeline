# Operations report: day 26

Day 26 had 420,306 missing readings, which was 0.64% of expected readings and rose 21.7% from the previous day. The worst hour for missing readings was 02:00, with 41,066 missing readings. There were 2 hours with a possible collection failure, at 02:00-03:59. In the hour starting 02:00, 26,141 VMs stopped reporting, which is 11.35% of running VMs, and all of them came back later.

Running VMs ranged from 226,765 at the fewest to 232,407 at the most. Average CPU was 9.97%, a change of -0.04 pp from the previous day. Deployment nhMrnCLA had the most missing readings, with 43,859 missing readings, or 10.4% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
