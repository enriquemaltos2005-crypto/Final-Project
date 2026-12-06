# Verification plan — RV32I capstone core (Track A, `rv32i_core.sv`)

**Author:** Enrique Maltos, Thomas F **Spec version:** `SPEC.md` (Track 1 / Track A) **Date:** 2026-12-06

> A vplan is an argument that "done" is definable before you write tests. Every
> row here should be something you could defend in a signoff meeting. Rows you
> cannot defend are the honest content of the Risk section, not omissions.

## 1. Scope

**In scope:** the 12-instruction contract in SPEC.md (add sub and or xor addi andi ori lw sw beq jal), the register model (x0), the memory map (index = (addr>>2) mod 64), reset of `pc`, and the security question: can any encoding outside the contract change architectural state (31 registers, 64 data words, pc)?
**Out of scope:** the rest of RV32I, byte/halfword accesses, CSRs and interrupts, timing, synthesis, and the sim harness memories (`rv32i_top/imem/dmem.sv`), which are trusted.
**Assumptions about the environment:** one 10 ns clock; programs and registers are loaded through the back door while `rst_n` is low, then reset is released; instruction memory holds a halt (`beq x0,x0,0`) as the last word; the reference is `models.rv32i_model.RV32I`, assumed correct for the 12 rows.

## 2. Feature list

| ID | Feature | Req | Priority | How it is verified |
|----|---------|-----|----------|--------------------|
| F1 | add: rd = rs1 + rs2 | SPEC contract table | H | CRV + directed (alu corners), lockstep vs ISS |
| F2 | sub: rd = rs1 - rs2 (funct7[5]) | contract table | H | CRV + directed, operand-order swap |
| F3 | and | contract table | H | CRV + directed |
| F4 | or | contract table | H | CRV + directed |
| F5 | xor | contract table | H | CRV + directed |
| F6 | addi, sign-extended imm | contract table; "sign-extended" | H | CRV with corner imms + directed immediates |
| F7 | andi | contract table | H | directed immediates + CRV |
| F8 | ori | contract table | H | directed immediates + CRV |
| F9 | lw rd = DMEM[rs1+imm] | contract table | H | CRV + directed; address compared via data |
| F10 | sw DMEM[rs1+imm] = rs2 | contract table | H | lockstep, written word and full dmem compared after each store |
| F11 | beq: taken pc+=imm, else +4; both directions | contract table | H | directed (backward loop, offset-bit matrix) + CRV; coverage cross X2 |
| F12 | jal: rd = pc+4, pc += imm | contract table; security properties | H | directed (backward, offset bits) + CRV; assertion `a_jal_link` |
| F13 | any other word is a no-op (pc+4 only) | "Everything else decodes to a NOP" | H | directed sweeps: non-table opcodes (assert) and table opcodes with unlisted funct (measured) |
| F14 | x0 reads 0 and ignores writes | Register model | H | directed `test_x0` incl. raw `regs[0]`; assertions `a_x0_rs1/rs2` |
| F15 | memory index = (addr>>2) mod 64, high bits ignored | Memory map | M | CRV addresses (corner bases/imms) + full dmem compare; wrapped offsets for imem |
| F16 | reset returns pc to 0 | Reset | M | directed `test_reset` |

## 3. Coverage model

| ID | Coverpoint | Bins | Why these bins |
|----|-----------|------|----------------|
| C1 | `rv.kind` | the 12 table rows | every contract row executed |
| C2 | `rv.dest` | x0, other | writes to x0 are a defined corner (F14) |
| C3 | `rv.beq_taken`, `rv.beq_dir` | taken/not taken; backward/forward | the guide floor never reaches backward branches |
| C4 | `rv.imm_kind`, `rv.imm_cls` | addi/andi/ori/lw/sw; zero, one, minus1, max(2047), min(-2048), small_pos, small_neg, other | extension and bit-field bugs hide at the ends of the range |
| C5 | `rv.alu_kind`, `rv.alu_opnd` | 8 ALU rows; rs1 = zero, all-ones, sign-only, other | wrong-op and carry bugs need operands that make ops differ |
| C6 | `rv.haz_kind`, `rv.haz` | writers; rd==rs1, rd==rs2, neither | a wrong register index or read-after-write alias |

**Crosses**

| ID | Cross | The interaction it is aimed at |
|----|-------|-------------------------------|
| X1 | `rv.kind_x_dest` | every writer aimed at x0 (x0-write-allowed bug) |
| X2 | `rv.beq_taken_x_dir` | backward taken/not-taken branch (target-sign bugs) |
| X3 | `rv.kind_x_imm` | each I/S row with each immediate class (sign-extension, imm_s bit-field bugs) |
| X4 | `rv.alu_x_operand` | each ALU row with operands that separate it from its neighbours (and/or/xor mix-ups) |
| X5 | `rv.hazard` | rd aliasing a source for each writer |

**Illegal / ignore bins:** X1 ignores sw and beq (no rd: S and B types in the contract table). X5 ignores (lw, addi, andi, ori) with rd_is_rs2 and (jal) with rd_is_rs1/rd_is_rs2 (those formats have no rs2, jal has no rs1). No illegal bins: unsupported words are not sampled. See closure.md section 3.

## 4. Test matrix

| Test | Features | Kind | Pass criterion |
|------|----------|------|----------------|
| test_smoke | F1-F12 | directed | final regs and dmem match ISS |
| test_first_program | F1, F6, F9, F10 | directed | lockstep (regs, pc, stored word) |
| test_random_programs | F1-F12, F15 | random (40 programs, seed 0xC0FFEE) | lockstep; dmem equal at each program end |
| test_loop_backward | F11 | directed | lockstep; loop ends at halt |
| test_backward_jal | F12 | directed | lockstep |
| test_jal_branch_offset_bits | F11, F12 | directed matrix | lockstep for every imm_b/imm_j bit (via memory wrap) |
| test_immediates | F6-F10, F15 | directed matrix | lockstep + dmem |
| test_alu_corners | F1-F5 | directed matrix | lockstep |
| test_x0 | F14 | directed | lockstep; `regs[0] == 0` |
| test_reset | F16 | directed | pc == 0 after reset edge |
| test_outside_the_table | F13 | directed sweep | registers, memory unchanged; pc + 4 |
| test_near_the_table | F13 | measurement | writes `near_miss.csv`; reports count, not a gate |
| SVA checker (`sva/`) | F11, F12, F14 | assertion | no assertion fires; every cover non-zero |

## 5. Risk and spec ambiguity

| # | Ambiguity or risk | Where in the spec | How I resolved it | Residual |
|---|-------------------|-------------------|-------------------|----------|
| 1 | Register file has no reset; Icarus reads X, Verilator 0 | Reset | tested both: `load()` writes all 32 registers | reads of never-written registers not verified (observability) |
| 2 | Core executes the word at pc while `rst_n` is low | Reset | assumed: imem filled with no-ops during reset | reset-time side effects not verified (reachability) |
| 3 | imem wraps at 64 words | Memory map | used on purpose: offsets of ±256k bytes | none for wrap; bits above the memory are only reached this way |
| 4 | Unaligned lw/sw: "aligned" in prose, but core and ISS drop low bits | Supported subset | assumed legal-but-unspecified; random imms produce them | only agreement with the ISS is checked (observability) |
| 5 | RTL reading: unlisted funct3/funct7 under a table opcode appears NOT to be a no-op (R-type falls to `ALU_ADD` and writes rd; LOAD/STORE/BRANCH ignore funct3) | "Everything else decodes to a NOP" | tested: `test_near_the_table` measures against the spec, not only the ISS. **Not yet measured on a simulator** | reachability + observability; ISS may share it |
| 6 | Run time vs 180 s limit | packet | 40 programs; aim < 90 s | confirm on machine |

## 6. Closure criteria

- Functional coverage target: **100%** of the model in section 3 after ignores in closure.md section 3
- Mutation target: **≥ 18/20** (90%) on the hidden pool; released pool 8/8; our own pool (`mutants_mine.yaml`, 16 bugs) every survivor explained
- Assertions: every property paired with a passing `cover` (no vacuous passes)
- What I will report as **not verified**: see paragraph below.

This plan does not verify: reset-time side effects (writes or stores executed while `rst_n` is low); the value read from a never-written register; misaligned accesses beyond agreement with the ISS; timing, power, or any synthesis property; behaviour with X on the instruction bus; the rest of RV32I, CSRs and interrupts (out of scope per SPEC.md); and any behaviour that the ISS and the core share but SPEC.md forbids, unless `test_near_the_table` or an assertion compares against the spec directly.
