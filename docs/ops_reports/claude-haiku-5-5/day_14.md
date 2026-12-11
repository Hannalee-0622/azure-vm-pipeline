# Operations report: day 14

On day 14, 328,023 readings were missing, 0.5% of the expected readings. That rose 23.7% from the previous day, ranking 14 of 30 by missing readings. The worst hour was 17:00, with 14,889 missing readings.

No hours had a possible collection failure. Still, 880 VMs, 0.39% of running VMs, stopped reporting at 16:00, and 100.0% of them came back later. Running VMs ranged from 226,367 to 230,813, and average CPU was 9.57%, which fell 0.13 pp. Deployment vUY6x4Gw had the most missing readings, with 55,584 readings, or 16.9% of the day's total.

**Limits.** The data shows which readings are missing, not why. Hours and days count from the start of the recording, not clock time. Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones.

*Written by claude-haiku-5-5 from computed facts. Code checked its numbers and quantity words against them, but not every other wording.*
