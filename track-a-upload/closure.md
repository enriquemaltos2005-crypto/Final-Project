# Coverage closure: RV32I core

> STATUS: drafted offline. The simulator was not available when this was written, so every
> measured field below says NOT MEASURED. Run `make SIM=icarus`, then fill them from
> `coverage.yml` and `curve.csv` (both written by test_final).

## 1. The number
| Item | Value |
|------|-------|
| Reached (overall, from coverage.yml) | NOT MEASURED |
| rv.kind_x_dest | NOT MEASURED (20 bins after ignores) |
| rv.beq_taken_x_dir | NOT MEASURED (4 bins) |
| rv.kind_x_imm | NOT MEASURED (5 kinds x 8 classes = 40 bins) |
| rv.alu_x_operand | NOT MEASURED (8 x 4 = 32 bins) |
| rv.hazard | NOT MEASURED (10 x 3 minus 6 ignored = 24 bins) |
| Seed | 0xC0FFEE (override with SEED=) |

## 2. Convergence
`curve.csv` has one row per random program. Expected shape (from the guide's floor, not from our run): the
beq cross stalls at 50% under random forward-only stimulus and is closed by test_loop_backward; kind_x_imm
`max`/`min` classes depend on the 35% corner-immediate draw in stimulus.py and on directed test_immediates.
Fill in: where each cross climbed, where it stalled, what changed.

## 3. Ignored bins (each is a claim about the design)
| Cross | Ignored | Authority |
|-------|---------|-----------|
| rv.kind_x_dest | sw, beq x {x0, other} | SPEC.md contract table: S and B types have no rd |
| rv.hazard | (lw, rd_is_rs2), (addi/andi/ori, rd_is_rs2), (jal, rd_is_rs1), (jal, rd_is_rs2) | I-type and J-type have no rs2; jal has no rs1 |

## 4. Illegal bins
None declared. Unsupported words are not sampled (kind_of returns None).

## 5. What 100% does not establish
1. Coverage records what ran, not what was checked: a bin hit while the scoreboard is blind (e.g. an unobserved internal wire) counts as covered.
2. The model has no bins for operand-bit patterns beyond four classes, for specific immediate bit positions (those are only reached by the directed offset-bit test), for unaligned addresses, or for words near the table (near_miss.csv covers those outside the model).
3. It says nothing about reset-time behaviour or never-written registers.
