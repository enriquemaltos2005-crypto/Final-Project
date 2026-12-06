# Strategies: Track A RV32I core

> STATUS: structure and files are in place; the "What it showed" blocks need log lines from a real run.

## Strategy 1: Reference model checked after every instruction
**What it is, and why here.** The ISS steps once per DUT instruction and the scoreboard compares all 32 registers (including the raw array cell regs[0]), pc, and, after each store, the whole data memory. Plan rows F1-F16: a single-cycle core retires one instruction per clock, so per-step comparison localises a bug to one instruction, and comparing pc catches branch/jump target bugs that the final-state smoke test misses.
**What we did.** `env/core_env.py` (CoreEnv.check, check_mem), used by every test in `test_final.py`.
**What it showed.** NOT MEASURED. Paste: the `checked N instructions against the ISS` line, and the first-failure message for one mutant from `mutants_mine.yaml` (e.g. `pc_wraps_at_256`, which only the pc compare can see).
```text
(paste log lines here)
```
**What it cannot show.** It is only as right as the ISS: if the ISS shares a deviation with the core (see near-table words), the scoreboard stays silent. It also cannot see state the back door does not expose (nothing outside regs, dmem, pc).

## Strategy 2: Bugs we wrote ourselves
**What it is, and why here.** 16 hand-made single-line mutants, one or more per feature in vplan.md, run through the course harness to find holes the 8 released bugs cannot show (the released pool is already found by the smoke test).
**What we did.** `mutants_mine.yaml` (immediates, funct7 decode, x0 read/write, sw/lw paths, beq width, carry, pc target, reset).
**What it showed.** NOT MEASURED. Paste the `found/total` line and the survivor list; each survivor is a row in FINDINGS.md.
```text
(paste log lines here)
```
**What it cannot show.** It measures the suite against the bugs we thought of; some of our bugs may be equivalent (jal_x0_link_only is the likely one), and it says nothing about bug shapes we did not imagine.

## What each one found that the other could not
To fill with numbers: the lockstep scoreboard defines what *can* be seen; the own-bug pool shows which of those states the stimulus ever reached. A survivor that the scoreboard could see but the stimulus never reaches is a reachability gap that only strategy 2 exposes.
