# Operations report: day 15

On Day 15, 308,572 readings were missing, which is 0.48% of expected readings, and missing readings fell 5.9% from the previous day. The worst hour for missing readings was 23:00, with 13,709 missing readings. There were no hours with a possible collection failure. In that same hour, 608 VMs stopped reporting, and all of them came back later.

Running VMs ranged from 225,129 at the fewest to 229,648 at the most. Average CPU was 9.29%, and it fell 0.28 pp from the previous day. Deployment vUY6x4Gw had the most missing readings, with 55,584 missing readings, or 18.0% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
