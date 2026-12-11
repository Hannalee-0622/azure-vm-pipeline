# Operations report: day 16

On Day 16, 304,000 readings were missing, which is 0.47% of expected readings, and missing readings fell 1.5% from the previous day. The worst hour for missing readings was 13:00, with 13,920 missing readings, and there were 0 hours with a possible collection failure. In 13:00, 687 VMs stopped reporting, and all of them came back later.

The number of running VMs ranged from 225,716 at the fewest to 228,091 at the most. Average CPU was 9.12%, a change of -0.17 pp from the previous day. Deployment vUY6x4Gw had the most missing readings with 55,584, which is 18.3% of the day's missing readings. Deployment bOHLFSjA followed with 28,224 missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
