# Operations report: day 18

On Day 18, the hour 20:00 stood out, with 38,813 missing readings, and it was the only hour with a possible collection failure, which totaled 1 hours with a possible collection failure, covering 20:00-20:59. In that hour 19,800 VMs stopped reporting, which is 8.45% of running VMs, and 100.0% of those VMs came back later.

The day had 364,023 missing readings, which is 0.55% of expected readings, and missing readings rose 8.2% from the previous day. The day ranks 5 of 30 by missing readings. Deployment vUY6x4Gw had 49,760 missing readings, or 13.7% of the day's missing readings. Running VMs ranged from 229,110 to 234,512, and average CPU was 9.81%, which rose 0.16 pp from the previous day.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
