"""env/coverage.py -- functional coverage for the RV32I core (cocotb-coverage).

Crosses:
  rv.kind_x_dest      table row x (destination is x0?)            [guide floor]
  rv.beq_taken_x_dir  beq outcome x offset sign                   [guide floor]
  rv.kind_x_imm       I/S-type row x immediate class              [ours: plan F5-F10]
  rv.alu_x_operand    ALU row x operand class (rs1 class)          [ours: plan F1-F8]
  rv.hazard           rd==rs1 / rd==rs2 / neither, for writers     [ours: plan F14]
"""
from cocotb_coverage.coverage import CoverCross, CoverPoint, coverage_db
from env.core_env import HALT

R_TYPE = {(0, 0x00): "add", (0, 0x20): "sub", (7, 0x00): "and", (6, 0x00): "or", (4, 0x00): "xor"}
OTHERS = {(0x13, 0): "addi", (0x13, 7): "andi", (0x13, 6): "ori",
          (0x03, 2): "lw", (0x23, 2): "sw", (0x63, 0): "beq"}
NAMES = list(R_TYPE.values()) + list(OTHERS.values()) + ["jal"]
NO_DEST = ["sw", "beq"]
IMM_KINDS = ["addi", "andi", "ori", "lw", "sw"]
ALU_KINDS = ["add", "sub", "and", "or", "xor", "addi", "andi", "ori"]
IMM_CLASSES = ["zero", "one", "minus1", "max", "min", "small_pos", "small_neg", "other"]
OPND = ["zero", "ones", "sign_only", "other"]
WRITERS = ["add", "sub", "and", "or", "xor", "addi", "andi", "ori", "lw", "jal"]
HAZ = ["rd_is_rs1", "rd_is_rs2", "neither"]


def kind_of(word):
    opcode, funct3, funct7 = word & 0x7F, (word >> 12) & 7, word >> 25
    if opcode == 0x33:
        return R_TYPE.get((funct3, funct7))
    return "jal" if opcode == 0x6F else OTHERS.get((opcode, funct3))


def imm_of(word, kind):
    if kind == "sw":
        v = ((word >> 25) << 5) | ((word >> 7) & 31)
    else:
        v = word >> 20
    return v - 4096 if v & 0x800 else v


def imm_class(v):
    if v == 0: return "zero"
    if v == 1: return "one"
    if v == -1: return "minus1"
    if v == 2047: return "max"
    if v == -2048: return "min"
    return ("small_pos" if v > 0 else "small_neg") if abs(v) <= 64 else "other"


def opnd_class(v):
    v &= 0xFFFFFFFF
    if v == 0: return "zero"
    if v == 0xFFFFFFFF: return "ones"
    if v == 0x80000000: return "sign_only"
    return "other"


@CoverPoint("rv.kind", xf=lambda kind, word: kind, bins=NAMES)
@CoverPoint("rv.dest", xf=lambda kind, word: (word >> 7) & 31 == 0, bins=[True, False],
            bins_labels=["x0", "other"])
@CoverCross("rv.kind_x_dest", items=["rv.kind", "rv.dest"],
            ign_bins=[(k, d) for k in NO_DEST for d in ("x0", "other")])
def sample_instr(kind, word):
    """Every instruction: which row of the table, and is its destination x0?"""


@CoverPoint("rv.beq_taken", xf=lambda taken, back: taken, bins=[True, False],
            bins_labels=["taken", "not taken"])
@CoverPoint("rv.beq_dir", xf=lambda taken, back: back, bins=[True, False],
            bins_labels=["backward", "forward"])
@CoverCross("rv.beq_taken_x_dir", items=["rv.beq_taken", "rv.beq_dir"])
def sample_beq(taken, back):
    """beq only."""


@CoverPoint("rv.imm_kind", xf=lambda k, c: k, bins=IMM_KINDS)
@CoverPoint("rv.imm_cls", xf=lambda k, c: c, bins=IMM_CLASSES)
@CoverCross("rv.kind_x_imm", items=["rv.imm_kind", "rv.imm_cls"])
def sample_imm(k, c):
    """I/S-type immediates: row x class."""


@CoverPoint("rv.alu_kind", xf=lambda k, o: k, bins=ALU_KINDS)
@CoverPoint("rv.alu_opnd", xf=lambda k, o: o, bins=OPND)
@CoverCross("rv.alu_x_operand", items=["rv.alu_kind", "rv.alu_opnd"])
def sample_alu(k, o):
    """ALU rows x class of rs1's value."""


@CoverPoint("rv.haz_kind", xf=lambda k, h: k, bins=WRITERS)
@CoverPoint("rv.haz", xf=lambda k, h: h, bins=HAZ)
@CoverCross("rv.hazard", items=["rv.haz_kind", "rv.haz"],
            ign_bins=[("lw", "rd_is_rs2"), ("jal", "rd_is_rs1"), ("jal", "rd_is_rs2"),
                      ("addi", "rd_is_rs2"), ("andi", "rd_is_rs2"), ("ori", "rd_is_rs2")])
def sample_haz(k, h):
    """Writers: rd aliases a source register (no rs2 on I-type/jal; no rs1 on jal)."""


def sample(word, iss):
    """The env calls this before each instruction: the word, and the state before it."""
    kind = kind_of(word)
    if kind is None or word == HALT:
        return
    sample_instr(kind, word)
    rd, rs1, rs2 = (word >> 7) & 31, (word >> 15) & 31, (word >> 20) & 31
    if kind == "beq":
        sample_beq(iss.reg(rs1) == iss.reg(rs2), bool(word >> 31))
    if kind in IMM_KINDS:
        sample_imm(kind, imm_class(imm_of(word, kind)))
    if kind in ALU_KINDS:
        sample_alu(kind, opnd_class(iss.reg(rs1)))
    if kind in WRITERS and rd != 0:
        if kind == "jal":
            h = "neither"
        elif rd == rs1 and rs1 != 0:
            h = "rd_is_rs1"
        elif rd == rs2 and rs2 != 0 and kind in ("add", "sub", "and", "or", "xor"):
            h = "rd_is_rs2"
        else:
            h = "neither"
        sample_haz(kind, h)


def pct(name):
    return coverage_db[name].cover_percentage
