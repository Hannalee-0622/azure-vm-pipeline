# Operations report: day 1

On Day 1, 2 hours showed a possible collection failure, at 02:00-02:59, 09:00-09:59. In the 09:00 hour, 4,863 VMs stopped reporting, and all of them came back later. Missing readings totaled 251,422, which fell 62.5% from the previous day. The worst hour was 10:00, with 26,112 missing readings.

Running VMs ranged from 225,617 at the fewest to 231,707 at the most in any hour. Average CPU was 9.12%, a change of -0.59 pp from the previous day. Deployment PoB8gEmQ had the most missing readings at 33,314, which is 13.3% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
