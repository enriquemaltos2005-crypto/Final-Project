# Sign-off report: RV32I capstone core (Track A)

**Team:** (names) · **Design:** `rv32i_core.sv`, spec `SPEC.md` · **Date:** 2026-12-06

## Verdict: NO-GO against SPEC.md as written

The core does what the 12-row contract says for every instruction we drove, and it matches the reference model on every checked instruction. It does **not** meet the spec's rule that everything outside the contract is a no-op: 64 of the 69 words we sampled that carry a table opcode with an unlisted function field changed architectural state. A sign-off is a claim about the whole spec, so this blocks a GO. If the course treats the looser decode as acceptable, the verdict becomes GO with one waiver: *words with a table opcode and unlisted funct3/funct7 are decoded as the nearest row*, signed by the design owner.

## Dashboard

| Item | Result | Source |
|------|--------|--------|
| Clean run | 13 / 13 tests pass, 52.8 s (limit 180 s) | `make SIM=icarus`, Icarus 12, cocotb 1.9.2, seed 0xC0FFEE |
| Lint | TO FILL: run `verilator --lint-only -Wall --top-module rv32i_top` on all `.sv`; paste warning count and waivers | `lint.log` |
| Functional coverage | 100%: 176 / 176 bins (10 coverpoints, 5 crosses) | `coverage.yml`, `closure.md` |
| Released pool | TO FILL / 8 | `FINDINGS.md` |
| Hidden pool | TO FILL / 20 (Gradescope) | Gradescope |
| Strategy 1: reference model checked after every instruction | 2,184 random instructions plus directed tests checked in lockstep; TO FILL: first-failure lines on mutants | `strategies.md` |
| Strategy 2: bugs we wrote ourselves | TO FILL / 16 | `mutants_mine.yaml`, `strategies.md` |
| Assertions (`SVA=1`) | TO FILL: assertions pass, every cover non-zero | `nonvacuity.md` |
| Security verdict | **Fails**: see below | `near_miss.csv` |

## Security verdict

*Question: can any encoding outside the 12-instruction contract change architectural state?*

- **Opcodes no row uses: no.** 0 of 244 sampled words (122 opcodes, two random words each) changed registers, data memory or pc beyond `pc + 4`.
- **Table opcodes with unlisted function fields: yes.** 64 of 69 sampled words changed state. Reading the RTL, this is the decode: an R-type word with an unlisted `funct3` falls to `ALU_ADD` with `reg_write` set and writes `rd`; an I-type word with an unlisted `funct3` acts as `addi`; every `funct3` under LOAD, STORE and BRANCH acts as `lw`, `sw`, `beq`; `funct7` bits other than bit 5 are ignored. The 5 words that did not change are most likely branch words that were not taken; that split is from the RTL reading, not measured.
- **Why this matters.** Any code or data that contains such a word, for example an instruction from an extension this core does not implement, will silently execute as a base instruction instead of doing nothing.
- **Does our checker see it?** `near_miss.csv` records, for each word, whether the core and the ISS changed state. TO FILL: count the rows by (core, ISS). If the ISS leaves state unchanged, the lockstep scoreboard would flag the core. If the ISS changes state too, the scoreboard cannot see it, and only the direct spec comparison in `test_near_the_table` finds it.

## What was verified, and how

The plan (`vplan.md`) traces 16 features to tests, coverage and assertions. The environment loads each program and register file by the back door and steps the ISS once per DUT instruction. After every instruction it compares all 32 register cells (including the raw `regs[0]` array cell), `pc`, and, after each store, the whole data memory. Stimulus is constrained-random (pyvsc) with corner immediates and register values, and branch and jump offsets that include whole memory turns so the high bits of `imm_b` and `imm_j` are driven. Directed tests cover backward loops, every offset bit, immediates, ALU corners, `x0`, reset, and the two sweeps above. Coverage reached 100% of a model with three crosses of our own (immediate class, ALU operand class, `rd` aliasing). Every ignored bin cites the spec's contract table (`closure.md`). A checker attached with `bind` asserts the `x0` read rule, the pc step and jump target, the `jal` link, and the store address, each paired with a cover.

## Residual risk

1. **Decode looser than the spec.** The finding above is open until the design owner decides it is a bug or a waiver. Until then, any claim that "unsupported words are no-ops" is false for this core.
2. **Agreement with the reference is not agreement with the spec.** A behaviour the ISS and the core share and SPEC.md forbids is invisible to the scoreboard unless a test compares against the spec directly. Only the near-table sweep does.
3. **Reset and uninitialised state.** The register file has no reset; we load every register and fill instruction memory with no-ops during reset. Writes made while `rst_n` is low and reads of never-written registers are not verified.
4. **Unaligned `lw`/`sw`.** The spec says aligned; core and ISS both drop the low two address bits. Only agreement between them is checked.
5. **What coverage says.** The model is sampled from the ISS, not the DUT, and its immediate classes do not say which bits are set. A closed model with a weak check proves nothing; here the per-instruction scoreboard is the check (`closure.md`, section 5).
6. **Mutation pool.** The released pool is 8 bugs and the hidden pool is 20, a sample, not the population. Fault classes we did not probe: multi-instruction interactions beyond 64-word programs, and behaviour with X on the instruction bus.
7. **Not verified:** timing, power, synthesis, the rest of RV32I, CSRs, interrupts.
