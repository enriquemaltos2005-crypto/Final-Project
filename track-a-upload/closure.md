# Coverage closure — RV32I capstone core (Track A) · (team names)

> Coverage is a measure of what you *looked at*, never of what is *correct*.
> A closed model with a weak checker reports 100% and proves nothing. This file
> is the argument that your number means something — and the honest list of
> what it still cannot mean.

## 1. The number

| | |
|---|---|
| Coverpoints closed | 10 / 10 |
| Crosses closed | 5 / 5 (120 cross bins) |
| Cross `rv.beq_taken_x_dir` closed | 4 / 4 bins |
| Cross `rv.kind_x_imm` closed | 40 / 40 bins |
| Total bins closed | 176 / 176 (56 coverpoint bins + 120 cross bins) |
| Target declared in my vplan | 100% |
| Reached | 100% |
| Vectors to closure | fill from `curve.csv` (one row per random program; directed tests also contribute, so the curve alone does not give the closing point) |
| Vectors soaked past closure | the full run executes 2,184 random instructions in 40 programs; fill in how many came after the last bin first closed |

Per-cross result from the run (Icarus 12, cocotb 1.9.2, seed 0xC0FFEE): `rv.kind_x_dest` 20/20, `rv.beq_taken_x_dir` 4/4, `rv.kind_x_imm` 40/40, `rv.alu_x_operand` 32/32, `rv.hazard` 24/24. Two runs gave identical bin counts, so the seed makes the result repeatable.

**How the report was produced:**

```bash
make -s -C capstone/riscv SIM=icarus
# last test, test_zz_coverage_report: coverage_db.report_coverage(...) and
# coverage_db.export_to_yaml("coverage.yml"); curve.csv is written by test_random_programs
```

## 2. The convergence argument

**Shape of the curve:** fill from `curve.csv`. I did not see it when writing this. Expected from the design: the two crosses that random forward-only stimulus cannot fill, `beq_taken_x_dir` (backward cells) and the `max`/`min` classes of `kind_x_imm`, stall until the corner draws and the directed tests supply them; the others climb together.

**The last bins to close, and what it took:** the least-hit bins in the final report are the best evidence of what was rare.

| Bin | Why it was rare | What I changed to hit it |
|-----|-----------------|--------------------------|
| `('ori', 'sign_only')` = 4, `('andi', 'one')` = 4 | needs rs1 = 0x80000000 (resp. an immediate of exactly 1) on that one row | register values drawn from a corner list (`VALUES`, includes 0x80000000); 35% of immediates drawn from `IMM_CORNERS` |
| `('addi', 'min')` = 5 | immediate of exactly −2048 | corner immediates; directed `test_immediates` |
| `('taken', 'backward')` = 14 | a backward branch whose two registers are equal; forward-only random never produces a backward branch | directed `test_loop_backward`, and the wrap term in `test_jal_branch_offset_bits` and random offsets |

Which of these closed only because of the change (versus random alone) was not measured separately.

**Why I stopped where I stopped:** the model reached 100% and the run fits in about 53 s against a 180 s limit. Soaking further matters here only for bugs whose effect appears late; the scoreboard compares all registers and pc after every instruction and the whole data memory after every store, so a corruption is seen on the instruction it happens, not later. That is the reason I did not soak further; how far the random run went past closure is the figure still to fill in above.

## 3. Bin justification

| Bin | illegal / ignore | The claim | Authority (spec line, or the argument) |
|-----|------------------|-----------|----------------------------------------|
| `rv.kind_x_dest`: (sw, x0), (sw, other), (beq, x0), (beq, other) | ignore | S and B instructions have no destination register | SPEC.md contract table: `sw rs2,imm(rs1)` and `beq rs1,rs2,imm` have no `rd`; the bits that would hold `rd` are immediate bits |
| `rv.hazard`: (lw, rd_is_rs2) | ignore | `lw` has no rs2 | contract table: I-type `lw rd,imm(rs1)`; bits 24:20 are immediate bits |
| `rv.hazard`: (addi, rd_is_rs2), (andi, rd_is_rs2), (ori, rd_is_rs2) | ignore | I-type has no rs2 | contract table: `addi/andi/ori rd,rs1,imm` |
| `rv.hazard`: (jal, rd_is_rs1), (jal, rd_is_rs2) | ignore | `jal` has neither source register | contract table: `jal rd,imm`; bits 19:12 and 24:20 are immediate bits |

No `illegal` bins: words outside the contract are not sampled by the model (`kind_of` returns None); they are covered by `test_outside_the_table` and `test_near_the_table` instead.

**Corner bins that are legal and must be covered, not excluded:** writes to x0 by every writer (`rv.kind_x_dest` with `x0`, which the spec allows and says are ignored), `rd == rs1` and `rd == rs2` for R-type, a taken branch to itself's neighbours in both directions, and immediates at ±2048/2047. None of these was moved to `ignore`.

## 4. What the cross is aimed at

**The bug `rv.beq_taken_x_dir` is aimed at:** a branch target computed wrongly for a negative offset (sign extension of `imm_b`, or the target truncated), which is visible only when a branch is taken backward, and a branch whose outcome is wrong in only one direction.

**A bug it would *not* see, even fully closed:** a wrong value of a *particular* offset bit (for example `imm_b` bit 11 taken from the wrong place). The cross records the sign, not which bits are set, so it can be 100% closed while that bug survives. Offset bits are only reached by the directed offset-bit matrix and are checked by the scoreboard, not by any bin.

## 5. Coverage vs. correctness — the blind spots

My model is closed and my suite is green. That still establishes nothing about:

1. **Words near the table.** The model only samples the 12 contract rows. 64 of 69 words with a table opcode and unlisted funct fields change core state (measured by `test_near_the_table`), against SPEC.md's "everything else is a NOP". No bin counts them; they are only measured by that sweep.
2. **The model is sampled from the ISS, not the DUT.** `sample()` is fed the instruction word and the ISS state before the step. A DUT that decodes a word differently from the ISS still ticks the same bins. Coverage says the stimulus was varied; the lockstep scoreboard says the DUT agreed.
3. **Specific bits of an immediate or offset.** Classes (zero, one, −1, max, min, small, other) do not distinguish which bits are set, so an immediate bit-field bug can survive a closed `kind_x_imm`.
4. **Reset-time behaviour and never-written registers.** The environment loads all 32 registers and fills instruction memory with no-ops during reset, so neither is reached.
5. **Unaligned `lw`/`sw`.** Random immediates produce them, but there are no bins for alignment and the only check is agreement with the ISS.

**Transients in particular:** the scoreboard samples at the falling edge after each retiring clock, and the model samples before each instruction, so a glitch inside a cycle that ends with the correct state would be seen by neither. A one-cycle wrong value that a later instruction overwrites is caught only if the scoreboard looks at the right moment, and it does for registers and pc, because it checks after every instruction. What would see a within-cycle glitch is an assertion on the combinational signals (the `sva/` checker covers x0 reads, pc stepping, jal link, and the store address, not every output).

## 6. Correlation with mutation

Cross-reference `FINDINGS.md`. The interesting case is divergence.

| | found / total |
|---|---|
| Before closing holes | NOT MEASURED (released pool: the smoke test alone finds 8/8 per the guide) |
| After closing holes | NOT MEASURED |

**Did closing holes raise the score?** To fill in after the mutation run. Two candidate divergences from reading the RTL, to check against the survivors:

- A decode bug on an unlisted `funct3`/`funct7` would be a mutant the coverage model cannot see (item 1 above). Class: *reachability* for the model, because no bin ever asks for such a word.
- An immediate bit-field mutant (item 3) is *observability* for the model, because it ticks the same bins as the clean design, but the scoreboard sees it when a directed test drives that bit.

---

- [ ] Every `illegal` and `ignore` bin in section 3 cites an authority.
- [x] Section 5 names blind spots of this design, not of coverage in general.
- [ ] The numbers here agree with `coverage.yml` and `FINDINGS.md`. (Coverage numbers match the run; the vectors-to-closure and mutation fields are still to be filled.)
