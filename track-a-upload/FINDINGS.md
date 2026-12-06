# FINDINGS: mutation study and survivors

> STATUS: NOT MEASURED. No simulator was available when these files were written. The
> command below must be run and its output pasted here before submission.

## Command
```
cd code && export PYTHONPATH="$PWD/lib"
python -m craft_mutate.mutate --tb capstone/riscv --sim icarus \
  --pool capstone/riscv/mutants_released.yaml --dut-dir capstone/riscv
python -m craft_mutate.mutate --tb capstone/riscv --sim icarus \
  --pool capstone/riscv/mutants_mine.yaml --dut-dir capstone/riscv
```

## Result
| Pool | found/total |
|------|-------------|
| released | NOT MEASURED (smoke test alone: 8/8 per the guide) |
| mutants_mine (16 bugs) | NOT MEASURED |

## Survivors
One row per survivor, class = reachability (stimulus never creates the state) or observability (state reached, no check compares it).

| Mutant | Reachable? | Observable? | Class | Action |
|--------|-----------|-------------|-------|--------|
| (fill from the run) | | | | |

## Predictions, to be checked against the run (from reading the RTL, not measured)
| Mutant | Expected to be found by | Why |
|--------|------------------------|-----|
| x0_write_allowed | regs[0] back-door check | reads of x0 are masked, so only the array shows it |
| pc_wraps_at_256 | pc comparison; offset-bit tests | pc is compared in full every step |
| lw_we_asserted | full-dmem compare after stores / program end | lw does not touch registers wrongly |
| jal_x0_link_only | would survive: link to x0 is discarded | equivalent behaviour at the architectural level unless rd==x0 is observed; likely an equivalent mutant |
| reset_pc_not_zero | test_reset | pc==0 after reset |

## Spec deviation candidate (from reading rv32i_core.sv; measure with test_near_the_table)
SPEC.md says every word outside the 12-row table is a no-op. In the RTL, an R-type word (opcode 0x33) with an unlisted funct3 reaches `default: alu_ctrl = ALU_ADD` with `reg_write = 1`, so it appears to behave as ADD; an I-type (0x13) with an unlisted funct3 appears to behave as ADDI; LOAD/STORE/BRANCH ignore funct3 and behave as lw/sw/beq. If confirmed, these are tag **reachability** (the course smoke/random stimulus never emits such words) and **observability** (the ISS may or may not share the behaviour; check `iss_changed_state` in near_miss.csv).
