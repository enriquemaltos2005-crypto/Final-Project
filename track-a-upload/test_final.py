"""test_final.py -- Track A final-project suite (plan: vplan.md section 4).

Every test except the two sweeps scoreboards the core against the ISS after every
instruction (registers, pc, written data word).  Set SEED=<n> to change the random seed.
"""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge
from cocotb_coverage.coverage import coverage_db
from models.rv32i_model import (ADD, ADDI, AND, ANDI, BEQ, JAL, LW, OR, ORI, SUB, SW, XOR,
                                RV32I)

from env.core_env import HALT, WORDS, CoreEnv
from env.coverage import kind_of, pct, sample
from env.stimulus import IMM_CORNERS, VALUES, Instr, random_program, random_state

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = int(os.environ.get("SEED", "0xC0FFEE"), 0)
PROGRAMS = 40
M32 = 0xFFFFFFFF


def _rv(n=32):
    return [random.choice(VALUES) for _ in range(n)]


@cocotb.test()
async def test_first_program(dut):
    """F1, F6, F9, F10: add, addi, lw, sw through the environment."""
    env = CoreEnv(dut)
    await env.load([ADDI(1, 0, 7), ADD(2, 1, 1), SW(2, 0, 16), LW(3, 0, 16), HALT])
    await env.run(8, "first")
    dut._log.info(f"checked {env.checked} instructions against the ISS")


@cocotb.test()
async def test_random_programs(dut):
    """F1-F12: constrained-random programs, every instruction checked against the ISS."""
    random.seed(SEED)
    env, it, curve = CoreEnv(dut), Instr(), []
    env.watch = sample
    for p in range(PROGRAMS):
        words = random_program(it, pool=random.choice([4, 8, 32]))
        data, regs = random_state()
        await env.load(words, data=data, regs=regs)
        await env.run_to_halt(f"seed {SEED:#x} program {p}")
        env.check_mem(f"seed {SEED:#x} program {p} final memory")
        curve.append(f"{p + 1},{env.checked},{pct('rv.kind_x_dest'):.1f},"
                     f"{pct('rv.beq_taken_x_dir'):.1f},{pct('rv.kind_x_imm'):.1f},"
                     f"{pct('rv.alu_x_operand'):.1f},{pct('rv.hazard'):.1f}")
    dut._log.info(f"checked {env.checked} instructions against the ISS")
    with open(os.path.join(HERE, "curve.csv"), "w") as fh:
        fh.write("programs,instructions,kind_x_dest,beq_taken_x_dir,kind_x_imm,"
                 "alu_x_operand,hazard\n" + "\n".join(curve) + "\n")


@cocotb.test()
async def test_loop_backward(dut):
    """F11: beq backward, taken then not taken (the cells random forward-only cannot reach)."""
    env = CoreEnv(dut)
    env.watch = sample
    await env.load([ADDI(1, 0, 1), ADD(2, 2, 1), BEQ(2, 1, -4), HALT])
    await env.run(6, "loop")
    assert env.halted, "the loop did not end at the halt"


@cocotb.test()
async def test_backward_jal(dut):
    """F12: jal with a negative offset, link = pc+4, lands on an earlier word."""
    env = CoreEnv(dut)
    env.watch = sample
    # 0: jal x1,+12 -> 3 ; 1: halt-ish target after return ; 2: jal x0 -> ... see below
    prog = [JAL(1, 12),            # 0x00 -> 0x0C, x1 = 4
            ADDI(5, 0, 11),        # 0x04 reached by the backward jump
            BEQ(0, 0, 12),         # 0x08 -> 0x14 (halt)
            JAL(2, -8),            # 0x0C x2 = 0x10, back to 0x04
            ADDI(6, 0, 66),        # 0x10 skipped
            HALT]                  # 0x14
    await env.load(prog)
    await env.run_to_halt("backward jal")
    for neg in (-4, -8, -12, -16):  # more negative offsets with the link register varied
        await env.load([ADDI(3, 0, 1), ADDI(4, 0, 2), ADDI(5, 0, 3), JAL(7 + (-neg), neg), HALT])
        await env.run(4, f"jal {neg}")  # lands back inside the program; compared each step
        await env.run(2, f"jal {neg} again")


@cocotb.test()
async def test_jal_branch_offset_bits(dut):
    """F11, F12: every offset bit of imm_j / imm_b, using memory wrap (+-256*k bytes)."""
    env = CoreEnv(dut)
    env.watch = sample
    tail = [ADDI(2, 0, 99), ADDI(2, 0, 98), ADDI(3, 0, 5), HALT]   # target = word 3
    for i in range(0, 13):                       # jal offsets 12 + 256 * 2^i  (i<=11 positive)
        for sign in (1, -1):
            k = sign * (1 << i)
            off = 12 + 256 * k
            if not (-(1 << 20) <= off < (1 << 20)):
                continue
            await env.load([JAL(1, off)] + tail)
            await env.run_to_halt(f"jal offset {off}")
    for i in range(0, 5):                        # beq offsets, 13-bit signed
        for sign in (1, -1):
            off = 12 + 256 * sign * (1 << i)
            if not (-4096 <= off < 4096):
                continue
            await env.load([BEQ(0, 0, off)] + tail)
            await env.run_to_halt(f"beq offset {off}")
    for h in (1, 2, 3, 4, 5, 8, 16, 31, 32, 61):  # in-range hops: low offset bits 2..7
        await env.load([BEQ(0, 0, 4 * h)] + [ADDI(2, 0, 7)] * (h - 1) + [ADDI(3, 0, 5), HALT])
        await env.run_to_halt(f"beq hop {h}")
        await env.load([JAL(9, 4 * h)] + [ADDI(2, 0, 7)] * (h - 1) + [ADDI(3, 0, 5), HALT])
        await env.run_to_halt(f"jal hop {h}")


@cocotb.test()
async def test_immediates(dut):
    """F5-F10: immediate corners for addi/andi/ori/lw/sw, each against several operands."""
    random.seed(SEED + 1)
    env = CoreEnv(dut)
    env.watch = sample
    for imm in IMM_CORNERS + [0x7FF, -0x7FF, 0x400, -0x400, 0x20, -0x21]:
        for _ in range(3):
            regs = _rv()
            regs[5] = random.choice([0, 0x100, 0x200, 0x7FC, 0xFFFFFF00, 0x800])
            await env.load([ADDI(2, 1, imm), ANDI(3, 1, imm), ORI(4, 1, imm),
                            SW(1, 5, imm), LW(6, 5, imm), SW(2, 5, imm), LW(7, 5, imm), HALT],
                           data=_rv(64), regs=regs)
            await env.run_to_halt(f"imm {imm}")
            env.check_mem(f"imm {imm} memory")


@cocotb.test()
async def test_alu_corners(dut):
    """F1-F5: all five R-type ops over corner operand pairs, both operand orders."""
    random.seed(SEED + 2)
    env = CoreEnv(dut)
    env.watch = sample
    pairs = [(a, b) for a in VALUES for b in VALUES]
    random.shuffle(pairs)
    for a, b in pairs[:70] + [(v, v) for v in VALUES]:
        regs = _rv()
        regs[1], regs[2] = a, b
        await env.load([ADD(3, 1, 2), SUB(4, 1, 2), AND(5, 1, 2), OR(6, 1, 2), XOR(7, 1, 2),
                        SUB(8, 2, 1), ADD(1, 1, 2), SUB(2, 1, 2), HALT], regs=regs)
        await env.run_to_halt(f"alu {a:#x},{b:#x}")


@cocotb.test()
async def test_x0(dut):
    """F14: writes to x0 vanish (every writer kind) and x0 reads 0 as rs1 and rs2."""
    random.seed(SEED + 3)
    env = CoreEnv(dut)
    env.watch = sample
    regs = _rv()
    await env.load([ADDI(0, 0, 5), ADD(0, 1, 2), SUB(0, 1, 2), AND(0, 1, 2), OR(0, 1, 2),
                    XOR(0, 1, 2), ANDI(0, 1, -1), ORI(0, 1, -1), LW(0, 5, 0), JAL(0, 4),
                    ADD(10, 0, 0), ADDI(11, 0, 0), SUB(12, 0, 1), ADD(13, 1, 0), SW(0, 6, 0),
                    SW(1, 0, 8), LW(14, 0, 8), BEQ(0, 0, 4), BEQ(0, 1, 8), HALT],
                   data=_rv(64), regs=regs)
    await env.run_to_halt("x0")
    assert int(dut.u_core.regs[0].value) == 0, "regs[0] was written"


@cocotb.test()
async def test_reset(dut):
    """F16: reset returns pc to 0 from the middle of a program."""
    env = CoreEnv(dut)
    await env.load([ADDI(1, 0, 1), ADDI(2, 0, 2), ADDI(3, 0, 3), ADDI(4, 0, 4), HALT])
    await env.run(3, "pre-reset")
    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert int(dut.u_core.pc.value) == 0, "pc did not return to 0 in reset"
    dut.rst_n.value = 1


@cocotb.test()
async def test_outside_the_table(dut):
    """F13: an opcode no row uses is a no-op (regs, memory unchanged, pc + 4). Measured."""
    random.seed(SEED)
    env, changed = CoreEnv(dut), []
    table_opcodes = {0x33, 0x13, 0x03, 0x23, 0x63, 0x6F}
    for opcode in sorted(set(range(128)) - table_opcodes):
        for _ in range(2):
            word = (random.getrandbits(25) << 7) | opcode
            await env.load([ADDI(1, 0, 7), word, HALT],
                           data=[random.getrandbits(32) for _ in range(64)],
                           regs=[random.getrandbits(32) for _ in range(32)])
            await env.run(1, "setup")
            regs, mem, pc = env.state()
            await env.run(1, f"word {word:#010x}")
            if env.state() != (regs, mem, pc + 4):
                changed.append(f"{word:#010x}")
    dut._log.info(f"{len(changed)} of {122 * 2} words outside the table changed state: {changed}")
    assert not changed, f"not a no-op: {changed}"


@cocotb.test()
async def test_near_the_table(dut):
    """F13 (security question): words that carry a table opcode but no row's funct fields.

    SPEC.md says they are no-ops.  This test MEASURES; it does not fail the clean RTL,
    because the core is allowed to disagree with SPEC.md only if the team reports it.
    Result lines go to near_miss.csv: word, core_changed_state, iss_changed_state.
    """
    random.seed(SEED + 4)
    env, rows = CoreEnv(dut), []
    words = []
    for f3 in range(8):
        for f7 in (0x00, 0x20, 0x01, 0x40, 0x7F, 0x10):
            words.append((0x33, f3, f7))
    for f3 in range(8):
        words.append((0x13, f3, 0))
        words.append((0x03, f3, 0))
        words.append((0x23, f3, 0))
        words.append((0x63, f3, 0))
    for op, f3, f7 in words:
        word = (f7 << 25) | (2 << 20) | (1 << 15) | (f3 << 12) | (3 << 7) | op
        if kind_of(word) is not None:
            continue
        if op in (0x13, 0x03, 0x23, 0x63):      # fill immediate bits with something odd
            word = (word & 0x000FFFFF) | (random.getrandbits(12) << 20)
            if kind_of(word) is not None:
                continue
        regs = [random.getrandbits(32) for _ in range(32)]
        data = [random.getrandbits(32) for _ in range(64)]
        await env.load([word, HALT], data=data, regs=regs)
        r0, m0, p0 = env.state()
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        core_changed = env.state() != (r0, m0, p0 + 4)
        iss_changed = "n/a"
        try:
            iss = RV32I([word, HALT] + [0] * 62)
            iss.dmem, iss.regs = list(data), list(regs)
            before = (list(iss.regs), list(iss.dmem), iss.pc)
            iss.step()
            iss_changed = (list(iss.regs), list(iss.dmem), iss.pc) != (before[0], before[1], before[2] + 4)
        except Exception as e:                   # the ISS may reject the word
            iss_changed = f"error:{type(e).__name__}"
        rows.append(f"{word:#010x},{core_changed},{iss_changed}")
    n = sum(1 for r in rows if r.split(",")[1] == "True")
    dut._log.info(f"{n} of {len(rows)} near-table words changed core state (see near_miss.csv)")
    with open(os.path.join(HERE, "near_miss.csv"), "w") as fh:
        fh.write("word,core_changed_state,iss_changed_state\n" + "\n".join(rows) + "\n")


@cocotb.test()
async def test_zz_coverage_report(dut):
    """Last test: dump coverage so closure.md can quote it."""
    coverage_db.report_coverage(dut._log.info, bins=True)
    coverage_db.export_to_yaml(filename=os.path.join(HERE, "coverage.yml"))
