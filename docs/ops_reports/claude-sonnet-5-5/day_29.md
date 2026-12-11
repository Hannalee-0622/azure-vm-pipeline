# Operations report: day 29

On Day 29, 157,422 readings were missing, which is 0.24% of expected readings and a change of -56.1% in missing readings from the previous day. The worst hour was 14:00, with 15,626 missing readings. There were 5 hours with a possible collection failure, at 02:00-02:59, 12:00-15:59. In the hour of 14:00, 9,071 VMs stopped reporting, and 100.0% of those VMs came back later.

Running VMs ranged from 225,583 at the fewest to 228,854 at the most in any hour. Average CPU was 9.45%, a change of -0.4 pp from the previous day. Deployment PoB8gEmQ had the most missing readings at 31,899, which is 20.3% of the day's missing readings.

**Limits.** The data shows which readings are missing, not why. This is the last day: gaps that were still open when the recording ended are not counted, so the real number may be larger. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-sonnet-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
