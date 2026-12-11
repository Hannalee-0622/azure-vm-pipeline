# Operations report: day 28

On Day 28, the most notable problem was collection: 11 hours with a possible collection failure, at 08:00-08:59, 11:00-16:59, 19:00-22:59. Missing readings totaled 358,297, which is 0.55% of expected readings and fell 1.1% from the previous day. The worst hour was 21:00, with 23,459 missing readings. In the same hour, 13,846 VMs stopped reporting, which is 6.01% of running VMs, and 100.0% of those VMs came back later.

Running VMs ranged from 226,701 to 231,114 across the hours of the day. Average CPU use of running VMs was 9.85%, a change of -0.1 pp from the previous day. Deployment nhMrnCLA had the most missing readings at 36,053, which is 10.1% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
