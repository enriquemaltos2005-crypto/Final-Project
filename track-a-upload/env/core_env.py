"""env/core_env.py -- driver, monitor, and scoreboard for the RV32I core, in step with the ISS.

Scoreboard (checked after EVERY instruction): 31 registers, pc, and -- after a store --
the data word that was written. A full data-memory compare runs at the end of a program
(check_mem) and whenever a test calls it.
"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge
from models.rv32i_model import BEQ, RV32I

WORDS = 64                  # words in each memory (SPEC.md, Memory map)
HALT = BEQ(0, 0, 0)         # a branch to itself: the program stops here
M32 = 0xFFFFFFFF


class CoreEnv:
    def __init__(self, dut):
        self.dut = dut
        self.iss = None
        self.watch = None       # coverage hook: watch(word, iss)
        self.clocked = False
        self.checked = 0

    async def load(self, program, data=None, regs=None):
        """Driver: load program/data/registers by the back door, then release reset."""
        d = self.dut
        if not self.clocked:
            cocotb.start_soon(Clock(d.clk, 10, units="ns").start())
            self.clocked = True
        d.dbg_sel.value = 0
        d.dbg_dmem_idx.value = 0
        d.rst_n.value = 0
        for i in range(WORDS):          # no-ops while in reset (the core still runs pc's word)
            d.u_imem.mem[i].value = 0
        await RisingEdge(d.clk)
        await RisingEdge(d.clk)
        await FallingEdge(d.clk)
        words = (list(program) + [0] * WORDS)[:WORDS]
        data = (list(data or []) + [0] * WORDS)[:WORDS]
        regs = [0] + (list(regs or []) + [0] * 32)[1:32]
        for i in range(WORDS):
            d.u_imem.mem[i].value = words[i]
            d.u_dmem.mem[i].value = data[i]
        for i in range(32):             # the register file has no reset: write all of them
            d.u_core.regs[i].value = regs[i]
        d.rst_n.value = 1
        self.iss = RV32I(words)
        self.iss.dmem, self.iss.regs = list(data), list(regs)

    async def run(self, n, name="run"):
        """Run n instructions; after each one compare the core with the ISS."""
        for k in range(n):
            pc = self.iss.pc
            word = self.iss.imem[(pc >> 2) % WORDS]
            if self.watch:
                self.watch(word, self.iss)
            self.iss.step()
            await RisingEdge(self.dut.clk)
            await FallingEdge(self.dut.clk)
            self.check(f"{name}: instruction {k} at pc {pc:#x} (word {word:#010x})",
                       store=(word & 0x7F) == 0x23)
            self.checked += 1

    async def run_to_halt(self, name="run", limit=400):
        """Run until the next instruction is the halt (or fail after `limit`)."""
        for k in range(limit):
            if self.halted:
                return k
            await self.run(1, name)
        raise AssertionError(f"{name}: no halt after {limit} instructions")

    def check(self, where, store=False):
        """Scoreboard: registers, pc and (after a store) the written data word."""
        d = self.dut
        for i in range(0, 32):          # regs[0] too: a write to x0 must not land in the array
            got = int(d.u_core.regs[i].value)
            want = (self.iss.reg(i) if i else 0) & M32
            assert got == want, f"{where}: x{i} = {got:#010x}, the ISS says {want:#010x}"
        got_pc = int(d.u_core.pc.value)
        assert got_pc == self.iss.pc & M32, \
            f"{where}: pc = {got_pc:#x}, the ISS says {self.iss.pc & M32:#x}"
        if store:
            self.check_mem(where, full=True)

    def check_mem(self, where="mem", full=True):
        d = self.dut
        for i in range(WORDS):
            got = int(d.u_dmem.mem[i].value)
            want = self.iss.load_word(4 * i) & M32
            assert got == want, f"{where}: dmem[{i}] = {got:#010x}, the ISS says {want:#010x}"

    def state(self):
        """All architectural state by the back door: (registers, data memory, pc)."""
        d = self.dut
        return ([int(d.u_core.regs[i].value) for i in range(1, 32)],
                [int(d.u_dmem.mem[i].value) for i in range(WORDS)],
                int(d.u_core.pc.value))

    @property
    def halted(self):
        return self.iss.imem[(self.iss.pc >> 2) % WORDS] == HALT
