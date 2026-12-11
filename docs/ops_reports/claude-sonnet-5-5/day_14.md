# Operations report: day 14

On Day 14, 328,023 readings were missing, which is 0.5% of expected readings and rose 23.7% in missing readings from the previous day. The hour with the most missing readings was 17:00, with 14,889 missing readings. There were 0 hours with a possible collection failure. In the hour starting 16:00, 880 VMs stopped reporting, and 100.0% of those VMs came back later.

Running VMs ranged from 226,367 at the fewest to 230,813 at the most. Average CPU was 9.57%, a change of -0.13 pp from the previous day. The deployment with the most missing readings was vUY6x4Gw, with 55,584 missing readings, or 16.9% of the day's missing readings. Next came PoB8gEmQ with 36,309 missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
