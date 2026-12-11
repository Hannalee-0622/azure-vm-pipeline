# Operations report: day 23

On Day 23, the main event was 1 hour with a possible collection failure, between 19:00-19:59. In that hour, 22,024 VMs stopped reporting, which is 9.74% of running VMs, and 100.0% of those stopped VMs came back later. The worst hour for missing readings was 19:00, with 37,562 missing readings.

Missing readings for the day totaled 350,904, or 0.54% of expected readings, and they rose 5.2% from the previous day. The deployment nhMrnCLA had the most missing readings at 43,819, which is 12.5% of the day's missing readings. Running VMs ranged from 224,441 to 226,550 across the hours, and average CPU was 9.55%.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
