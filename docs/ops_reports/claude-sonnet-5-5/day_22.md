# Operations report: day 22

Day 22 had 333,573 missing readings, which is 0.51% of expected readings and a fall of 24.4% in missing readings from the previous day. The worst hour for missing readings was 03:00, with 14,655 missing readings. There were no hours with a possible collection failure. In 03:00, 759 VMs stopped reporting, and all of them came back later.

The deployment nhMrnCLA had the most missing readings, at 43,817, or 13.1% of the day's missing readings. Running VMs ranged from 224,921 at the fewest to 229,194 at the most. Average CPU was 9.51%, a change of -0.41 pp from the previous day.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
