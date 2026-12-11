# Operations report: day 2

Day 2 was quiet, with no hours with a possible collection failure. Missing readings totaled 186,632, which is 0.29% of expected readings, and they fell 25.8% from the previous day. The worst hour was 01:00, with 8,920 missing readings. In the hour starting 05:00, 814 VMs stopped reporting, and all of them came back later.

Running VMs ranged from 224,799 at the fewest to 228,303 at the most across the hours. Average CPU was 9.1%, a change of -0.02 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, 38,507, which is 20.6% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
