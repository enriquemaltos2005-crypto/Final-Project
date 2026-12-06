"""env/stimulus.py -- constrained-random programs for the RV32I core (pyvsc).

legal_c = the contract (SPEC.md).  shape_c = our choices of where to spend time.
Differences from the guide's floor: immediates are drawn from corners as well as
uniformly, branch/jump offsets carry a `wrap` term (the instruction memory ignores
high address bits, so offsets of +-256*k bytes land on the same word but exercise the
upper immediate bits), and register/operand values include walking-bit corners.
"""
import random
import vsc
from models.rv32i_model import ADD, ADDI, AND, ANDI, BEQ, JAL, LW, OR, ORI, SUB, SW, XOR
from env.core_env import HALT

K_LW, K_SW, K_BEQ, K_JAL = 8, 9, 10, 11
LAST = 63
VALUES = [0, 1, 2, 0xFFFFFFFF, 0x80000000, 0x7FFFFFFF, 0x55555555, 0xAAAAAAAA,
          0x100, 0x7FC, 0xFFFFF800, 4, 8, 0xFFFFFFFC]
IMM_CORNERS = [0, 1, -1, 2047, -2048, 0x555 & 0x7FF, -0x556, 0x2AA, -0x2AB, 4, -4, 256, -256]


@vsc.randobj
class Instr:
    def __init__(self):
        self.kind = vsc.rand_uint8_t()
        self.rd = vsc.rand_bit_t(5)
        self.rs1 = vsc.rand_bit_t(5)
        self.rs2 = vsc.rand_bit_t(5)
        self.imm = vsc.rand_int16_t()
        self.hop = vsc.rand_int8_t()
        self.wrap = vsc.rand_int16_t()      # whole 64-word turns added to the offset
        self.pool = vsc.uint8_t(32)
        self.left = vsc.uint8_t(LAST)

    @vsc.constraint
    def legal_c(self):
        self.kind < 12
        self.imm >= -2048
        self.imm <= 2047
        self.wrap >= -4000          # jal: 21-bit offset (+-1 MiB)
        self.wrap <= 4000

    @vsc.constraint
    def shape_c(self):
        self.rd < self.pool
        self.rs1 < self.pool
        self.rs2 < self.pool
        self.hop > 0                # lands forward of pc, before the halt
        self.hop <= self.left
        self.hop <= 4

    def word(self, branch_wrap_ok=True):
        k, rd, rs1, rs2 = int(self.kind), int(self.rd), int(self.rs1), int(self.rs2)
        imm, hop, wrap = int(self.imm), int(self.hop), int(self.wrap)
        if random.random() < 0.35:      # corner immediate
            imm = random.choice(IMM_CORNERS)
        if k < 5:
            return (ADD, SUB, AND, OR, XOR)[k](rd, rs1, rs2)
        if k < 8:
            return (ADDI, ANDI, ORI)[k - 5](rd, rs1, imm)
        if k == K_LW:
            return LW(rd, rs1, imm)
        if k == K_SW:
            return SW(rs2, rs1, imm)
        if k == K_BEQ:
            w = wrap % 32 - 16 if random.random() < 0.5 else 0   # 13-bit offset: +-4 KiB
            return BEQ(rs1, rs2, 4 * (hop + 64 * w))
        w = wrap if random.random() < 0.5 else 0
        return JAL(rd, 4 * (hop + 64 * w))


def random_program(it, pool=32):
    words = []
    it.pool = pool
    for slot in range(LAST):
        it.left = LAST - slot
        it.randomize()
        words.append(it.word())
    return words + [HALT]


def random_state():
    """Starting (data memory, registers): drawn from VALUES so that values meet again."""
    return ([random.choice(VALUES) for _ in range(64)],
            [random.choice(VALUES) for _ in range(32)])
