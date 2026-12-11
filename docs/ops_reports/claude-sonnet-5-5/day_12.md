# Operations report: day 12

Day 12 had 340,601 missing readings, which is 0.53% of expected readings and rose 19.1% from the previous day. The worst hour for missing readings was 01:00, with 16,989 missing readings. There were 0 hours with a possible collection failure, and in the hour 01:00 1,611 VMs stopped reporting, and all of them came back later.

Running VMs ranged from 224,765 at the fewest to 230,632 at the most in any hour. Average CPU was 9.81%, which rose 0.06 pp from the previous day. Deployment vUY6x4Gw had the most missing readings with 45,321, or 13.3% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
