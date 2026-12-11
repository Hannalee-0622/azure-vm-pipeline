# Operations report: day 24

On Day 24, the main concern is the 3 hours with a possible collection failure, which were 00:00-00:59, 21:00-22:59. The worst hour was 22:00, with 28,199 missing readings. In the hour starting 00:00, 12,204 VMs stopped reporting, and all of them came back later.

For the whole day there were 360,004 missing readings, which rose 2.6% from the previous day. Running VMs ranged from 225,048 to 231,743, and average CPU was 10.09%, which rose +0.54 pp from the previous day. The deployment with the most missing readings was nhMrnCLA, with 43,838 missing readings.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
