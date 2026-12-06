# probe.py -- measure OUR stimulus on the ISS alone (no simulator).  Run inside the track folder:
#   python probe.py
import random
import sys
from collections import Counter
sys.path.insert(0, "../../lib")
from models.rv32i_model import RV32I
from env.core_env import HALT
from env.coverage import kind_of, imm_of, imm_class, IMM_KINDS
from env.stimulus import Instr, random_program, random_state

random.seed(1)
it, seen = Instr(), Counter()
for _ in range(60):
    words = random_program(it, pool=random.choice([4, 8, 32]))
    iss = RV32I(words)
    iss.dmem, regs = random_state()
    iss.regs = [0] + regs[1:]
    written = set()
    steps = 0
    while words[(iss.pc >> 2) % 64] != HALT and steps < 400:
        steps += 1
        word = words[(iss.pc >> 2) % 64]
        kind = kind_of(word)
        rs1, rs2, rd = (word >> 15) & 31, (word >> 20) & 31, (word >> 7) & 31
        seen["instructions run"] += 1
        seen[kind] += 1
        if kind in IMM_KINDS:
            seen["imm " + imm_class(imm_of(word, kind))] += 1
        if kind in ("lw", "sw"):
            addr = (iss.reg(rs1) + imm_of(word, kind)) & 0xFFFFFFFF
            idx = (addr >> 2) % 64
            seen["unaligned address"] += addr & 3 != 0
            seen["address past word 63"] += addr >= 256
            if kind == "sw":
                written.add(idx)
            elif idx in written:
                seen["lw reads a word sw wrote"] += 1
        if kind == "beq":
            taken = iss.reg(rs1) == iss.reg(rs2)
            seen["beq taken" if taken else "beq not taken"] += 1
            seen["beq taken, two different registers"] += taken and rs1 != rs2
        if kind in ("jal",) and rd == 0:
            seen["jal x0"] += 1
        if rd == 0 and kind not in (None, "sw", "beq"):
            seen["write to x0"] += 1
        iss.step()
for name, n in sorted(seen.items(), key=lambda kv: str(kv[0])):
    print(f"{str(name):36s} {int(n):6d}")
