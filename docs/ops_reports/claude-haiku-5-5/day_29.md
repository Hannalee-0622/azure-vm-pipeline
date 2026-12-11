# Operations report: day 29

Day 29 had 157,422 missing readings, which is 0.24% of the expected readings. Missing readings fell 56.1% from the previous day and ranked 30 of 30 by missing readings, with the most-affected day at the top. The worst hour was 14:00, with 15,626 missing readings, and 5 hours had a possible collection failure, at 02:00-02:59, 12:00-15:59.

In the 14:00 hour, 9,071 VMs stopped reporting, which is 4.01% of running VMs, and 100.0% of them came back later. The number of running VMs stayed between 225,583 and 228,854. Average CPU use was 9.45%, which fell 0.4 pp from the previous day. Deployment PoB8gEmQ had the most missing readings, with 31,899 readings, or 20.3% of the day's total.

**Limits.** The data shows which readings are missing, not why. This is the last day: gaps that were still open when the recording ended are not counted, so the real number may be larger. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
