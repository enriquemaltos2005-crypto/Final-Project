# FINDINGS — RV32I capstone core (Track A) · (team names)

> The number is the start of the argument, not the end of it. This file is
> where you say what the number means and what it does not cover.

## Score

| Pool | found | total | % |
|------|------:|------:|--:|
| released (practice) | NOT MEASURED | 8 | |
| own pool (`mutants_mine.yaml`) | NOT MEASURED | 16 | |
| hidden (reported at grading) | | | |

**Command run:**

```bash
cd code && export PYTHONPATH="$PWD/lib"
python -m craft_mutate.mutate --tb capstone/riscv --sim icarus \
  --pool capstone/riscv/mutants_released.yaml --dut-dir capstone/riscv
python -m craft_mutate.mutate --tb capstone/riscv --sim icarus \
  --pool capstone/riscv/mutants_mine.yaml --dut-dir capstone/riscv
```

Measured so far on the clean RTL (Icarus 12, cocotb 1.9.2, seed 0xC0FFEE): 13/13 tests pass, 2,184 random instructions checked in lockstep, functional coverage 176/176 bins, 52.8 s.

## Survivors

| Mutant | What it changes | Reachable by my stimulus? | Observable by my checks? | Why it survived |
|--------|-----------------|---------------------------|--------------------------|-----------------|
| (fill from the mutation run) | | | | |

Prediction to check, from reading the RTL (not measured): `jal_x0_link_only` is likely an equivalent mutant (a link written to x0 is discarded), so it may survive for a good reason.

## What I changed, and what it bought

| Change | Score before | Score after | Which survivors it caught |
|--------|-------------:|------------:|---------------------------|
| (fill in after the first mutation run) | | | |

## Residual risk

1. **Words near the table are not no-ops (measured).** `test_near_the_table`: 64 of 69 words that carry a table opcode but no row's funct fields changed core state, against SPEC.md's "everything else decodes to a NOP". This matches the RTL: an R-type with an unlisted funct3/funct7 still writes rd, an I-type with an unlisted funct3 acts as addi, and LOAD/STORE ignore funct3. Whether the ISS shares this is in `near_miss.csv` (column `iss_changed_state`); where it does, the lockstep scoreboard cannot see it. Fault class: decode looser than the spec.
2. **Reset-time and uninitialised state.** Writes executed while `rst_n` is low, and reads of never-written registers, are not verified: the environment loads every register and fills instruction memory with no-ops during reset.
3. **Anything the ISS and the core share.** The scoreboard checks agreement with the ISS, so a spec violation present in both is invisible unless a test or assertion compares against SPEC.md directly.
4. **Misaligned lw/sw.** Only agreement with the ISS is checked; the spec's "aligned" is not enforced.

**If I had another day:** make the near-table sweep a pass/fail check against the spec (state unchanged, pc + 4) instead of a measurement, and run it against a mutant that fixes the decode, because that is the only fault class where the core and the reference can agree and both be wrong.
