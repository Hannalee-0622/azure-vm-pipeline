# Operations report: day 20

On Day 20, 368,329 readings were missing, which is 0.56% of expected readings and rose 24.3% in missing readings from the previous day. There were 21 hours with a possible collection failure, covering 03:00-23:59. The worst hour was 23:00, with 23,466 missing readings, and in 23:00 a total of 4,964 VMs stopped reporting, with all of them coming back later.

Running VMs ranged from 226,881 at the fewest to 231,413 at the most. Average CPU was 10.04%, which rose 0.09 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 31,444 missing, or 8.5% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
