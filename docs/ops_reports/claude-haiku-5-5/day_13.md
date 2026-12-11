# Operations report: day 13

Day 13 recorded 265,227 missing readings, or 0.41% of the expected readings, and the count fell 22.1% from the previous day. The worst hour was 22:00, with 14,286 missing readings, and there were no hours with a possible collection failure.

The number of running VMs stayed between 227,387 and 230,579 across the day. The largest share of VMs stopped reporting at 17:00, when 858 VMs stopped, equal to 0.37% of running VMs, and all of them came back later. Average CPU use of the running VMs was 9.7%, which fell 0.11 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 36,919 readings, or 13.9% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
