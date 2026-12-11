# Operations report: day 18

Day 18 had 364,023 missing readings, which is 0.55% of the expected readings. That rose 8.2% from the previous day and ranks 5 of 30 by missing readings. The worst hour was 20:00, with 38,813 missing readings, and there was 1 hour with a possible collection failure, 20:00-20:59. In that hour, 19,800 VMs stopped reporting, 8.45% of running VMs, and 100.0% of them came back later.

The number of running VMs stayed between 229,110 and 234,512 through the day. Average CPU use of running VMs was 9.81%, which rose 0.16 pp from the previous day. Deployment vUY6x4Gw had 49,760 missing readings, 13.7% of the day's total, and PoB8gEmQ followed with 34,624.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
