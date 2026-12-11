# Operations report: day 15

Day 15 had 308,572 missing readings, or 0.48% of the expected readings. The missing count fell 5.9% from the previous day. The worst hour was 23:00, with 13,709 missing readings. Hours with a possible collection failure: no.

The number of running VMs ranged from 225,129 to 229,648. At 23:00, 608 VMs stopped reporting, which is 0.27% of running VMs, and 100.0% of them came back later. Average CPU use of the running VMs was 9.29%, a fall of 0.28 pp. Deployment vUY6x4Gw had the most missing readings, 55,584, or 18.0% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
