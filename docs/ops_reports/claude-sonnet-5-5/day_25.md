# Operations report: day 25

Day 25 had 345,432 missing readings, which is 0.53% of expected readings and fell 4.0% from the previous day. The worst hour for missing readings was 20:00, with 16,276 missing readings, and there were 0 hours with a possible collection failure. In the same hour, 20:00, 1,234 VMs stopped reporting, and all of them came back later.

The deployment with the most missing readings was nhMrnCLA, with 43,786 missing readings, or 12.7% of the day's missing readings. Running VMs ranged from 226,379 at the fewest to 230,693 at the most. Average CPU use of running VMs was 10.01%, and CPU fell 0.08 pp from the previous day.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
