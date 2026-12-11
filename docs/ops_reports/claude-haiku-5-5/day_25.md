# Operations report: day 25

Day 25 had 345,432 missing readings, which is 0.53% of the expected readings. That ranks 10 of 30 days by missing readings, and the count fell 4.0% from the previous day. Missing readings peaked at 20:00, with 16,276 missing in that hour.

The day had no hours with a possible collection failure. At 20:00, 1,234 VMs stopped reporting, equal to 0.54% of running VMs, and 100.0% of those VMs came back later. Running VMs ranged from 226,379 to 230,693. Average CPU use was 10.01%, down 0.08 pp from the previous day. Deployment nhMrnCLA had the most missing readings, with 43,786.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
