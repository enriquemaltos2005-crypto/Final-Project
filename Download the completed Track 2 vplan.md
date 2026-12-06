# Verification Plan — Interconnect Subsystem (Track 2)

**Author:** Enrique Maltos  
**Spec version:** Track 2, supplied `SPEC.md`  
**Date:** 2026-12-06

## 1. Scope

### In scope

Verification of `axi_subsystem.sv`, including:

- Two-master, round-robin arbitration.
- Single-cycle request, grant, and completion behavior.
- Grant and `rvalid` routing to only the winning master.
- Address decoding by `addr[15:12]` and word selection by `addr[3:2]`.
- Two independent 4 × 32-bit scratch-register regions, REG0 and REG1.
- Integration of the course FWFT FIFO as a bus slave.
- FIFO data push/pop behavior, FWFT ordering, status encoding, and full/empty boundary behavior.
- Active-low synchronous reset behavior.
- Region isolation and unmapped-address behavior as clarified below.
- Mutation detection for the released and hidden pools.

### Out of scope

- Internal re-verification of `fifo.sv` as standalone RTL, because it is copied verbatim and is not mutated in this track. Its externally visible bus behavior remains in scope.
- AXI protocol compliance beyond the simplified interface defined by this project.
- Multiple outstanding requests, bursts, byte enables, response codes, asynchronous crossings, timing closure, synthesis, power, and physical implementation.
- Software, firmware, interrupts, cache coherency, and more than two masters or three mapped slave regions.
- Formal proof of every possible infinite request sequence. Bounded assertions and simulation coverage are used instead.

### Assumptions about the environment

- `DW=32`, `AW=16`, and `FIFO_DEPTH=8`.
- `rst_n` is active-low and synchronous to the rising clock edge.
- A transaction is granted and completes in one cycle. Reads are combinational; writes, pushes, and pops commit on the rising edge.
- A master that loses arbitration retains or retries its request; the subsystem does not queue the losing transaction.
- Inputs are stable for the transaction cycle. The testbench drives on the falling edge, allows combinational settling, samples grant/read response before the next rising edge, and observes state updates after that edge.

## 2. Feature list

| ID | Feature | Req | Priority | How it is verified |
|---|---|---|---|---|
| F1 | After reset, simultaneous requests grant master 1 first | Arbitration; Reset | H | Directed reset/contention test; assertion/cover |
| F2 | After each grant, priority swings to the other master | Arbitration | H | Directed alternating contention; constrained-random contention; fairness assertion |
| F3 | At most one grant is asserted per cycle | Arbitration | H | Immediate assertion every cycle; directed and random traffic |
| F4 | If exactly one master requests, that master is granted | Arbitration | H | Directed tests for M0-only and M1-only; constrained-random traffic |
| F5 | If both request, exactly one wins and the loser must retry | Arbitration | H | Directed contention and randomized retry sequences |
| F6 | Only the granted master sees `gnt` and `rvalid` | Arbitration; Master interface | H | Per-cycle scoreboard and assertion |
| F7 | Granted transaction completes in the same cycle | Master interface | H | Timing-aware driver/monitor and same-cycle assertion |
| F8 | REG0 contains four independently addressed 32-bit registers | Address map, REG0 | H | Directed all-index write/read; random model comparison |
| F9 | REG1 contains four independently addressed 32-bit registers | Address map, REG1 | H | Directed all-index write/read; random model comparison |
| F10 | REG0 and REG1 do not alias | Address map; Region isolation | H | Cross-region data patterns; region-isolation assertion/check |
| F11 | Region decode uses `addr[15:12]`; register index uses `addr[3:2]` | Address map | H | Boundary/index tests and address-class coverage |
| F12 | FIFO data write pushes unless full; full writes are dropped | FIFO sub-ports; FIFO contract | H | Fill-to-full, overflow writes, `FifoModel` scoreboard |
| F13 | FIFO data read returns FWFT head and pops unless empty | FIFO sub-ports; FIFO contract | H | Ordered push/pop, empty reads, `FifoModel` scoreboard |
| F14 | FIFO status encodes `{count[3:0], full, empty}` in bits `[5:0]` and has no side effect | FIFO sub-ports | H | Status reads at counts 0–8 with before/after model comparison |
| F15 | FIFO preserves ordering across accesses from either master | FIFO contract | H | Multi-master randomized push/pop sequence against `FifoModel` |
| F16 | Reset favors M1, zeroes both register banks, and empties FIFO | Reset | H | Directed reset at startup and after nonzero/nonempty state |
| F17 | Under continuous contention, each master is granted at least once every two cycles | Properties worth proving | H | SVA bounded fairness property plus long contention test |
| F18 | A write to one region never changes another region’s state | Properties worth proving | H | SVA where practical; shadow-model comparison after every write |
| F19 | Unmapped regions and undefined FIFO offsets cause no state change | Spec gap: address map defines only regions 0–2 and FIFO offsets 0–1 | M | Conservative no-op test pending clarification; listed as residual ambiguity |

## 3. Coverage model

Coverage is sampled on every request cycle and associated with the winning transaction. Illegal input combinations are tracked separately and do not inflate functional closure.

| ID | Coverpoint | Bins | Why these bins |
|---|---|---|---|
| C1 | Request pattern `{m0_req,m1_req}` | idle, M0 only, M1 only, both | Separates no-request, uncontended, and contended arbitration behavior |
| C2 | Granted master | M0, M1, none | Detects missing or biased arbitration outcomes |
| C3 | Operation | read, write | Decode and side effects depend on operation type |
| C4 | Address region `addr[15:12]` | REG0, REG1, FIFO, unmapped | Detects regional decode and accidental selection bugs |
| C5 | Word index `addr[3:2]` | 0, 1, 2, 3 | Exercises every scratch-register index and undefined FIFO offsets |
| C6 | FIFO occupancy before access | empty (0), one, middle (2–6), almost full (7), full (8) | Boundary faults hide at empty/full transitions |
| C7 | FIFO action/result | push accepted, push dropped, pop accepted, pop ignored, status read | Confirms all externally visible FIFO outcomes |
| C8 | Contention run length | 1, 2, 3–8, >8 cycles | Distinguishes one-off ordering from sustained fairness |
| C9 | Reset context | idle, registers nonzero, FIFO nonempty, contention present | Reset bugs may depend on prior subsystem state |
| C10 | Response routing | winner only, no response | Detects `rvalid` or grant leakage to the losing/idle master |

### Crosses

| ID | Cross | The interaction it is aimed at |
|---|---|---|
| X1 | C1 request pattern × C2 granted master | Wrong initial priority, missing single-request grant, double/missing grant under contention |
| X2 | Granted master × C3 operation × C4 region | Master-dependent decode, response-routing, or write-enable bugs |
| X3 | C4 region × C5 word index × C3 operation | Aliasing, incorrect index bits, and invalid FIFO-offset side effects |
| X4 | C6 FIFO occupancy × C7 FIFO action/result | Off-by-one full/empty logic and failures to drop/ignore boundary accesses |
| X5 | C8 contention length × C2 granted master | Starvation or priority-pointer failure during sustained contention |
| X6 | C9 reset context × first post-reset winner | Reset failure to restore M1-first priority independent of prior state |

### Illegal / ignore bins

- `none` grant while either master requests is illegal, except during asserted reset if outputs are specified inactive.
- Both grants asserted in one cycle is illegal.
- A grant or `rvalid` for an idle master is illegal.
- FIFO offsets 2 and 3 and regions 3–15 are not counted toward required functional closure until their behavior is clarified. They are tested using the conservative no-side-effect assumption and reported separately.
- Write `rdata` is ignored because the specification defines read data as valid only with a read response.

## 4. Test matrix

| Test | Features | Kind | Pass criterion |
|---|---|---|---|
| `test_smoke.test_arbitration` | F1, F2, F3, F5, F6 | Directed | Six continuous-contention cycles grant `[M1,M0,M1,M0,M1,M0]`; exactly one grant and winner-only `rvalid` each cycle |
| `test_smoke.test_registers` | F4, F7–F11 | Directed | Both banks read back all four written values and REG1 activity does not alter REG0 |
| `test_smoke.test_fifo` | F4, F7, F13–F15 | Directed/model-based | Five words pop in order; status matches `FifoModel`; empty is asserted after drain |
| `test_single_request.py` | F4, F6, F7 | Directed | M0-only and M1-only requests each grant and complete in the request cycle |
| `test_random_traffic.py` | F2–F15, F18 | Constrained-random/model-based | Every granted transaction and all visible state match the subsystem shadow model for at least 10,000 request cycles across fixed and reported seeds |
| `test_fifo_boundaries.py` | F12–F15 | Directed/model-based | Occupancy covers 0–8; ninth push is dropped; empty pop is ignored; status and ordering always match `FifoModel` |
| `test_long_contention.py` | F2, F3, F5, F6, F17 | Directed stress | At least 100 continuous-contention cycles alternate grants with no starvation, double grants, or response leakage |
| `test_reset_state.py` | F1, F16 | Directed | After reset, both banks are zero, FIFO status is empty/count 0, and the next contested grant goes to M1 |
| `test_region_isolation.py` | F8–F10, F18 | Directed/random | After each region write, every non-target region retains its prior modeled state |
| `test_unmapped.py` | F19 | Directed | Under the provisional no-op interpretation, unmapped/undefined accesses complete without changing REG0, REG1, or FIFO state |
| `properties.sv` | F3, F4, F6, F7, F17, F18 | Assertions/bounded formal or simulation | Every assertion passes and every property has a reachable cover; no vacuous-only pass is accepted |
| Mutation regression | F1–F19 | Mutation | Clean RTL passes; released pool is 8/8; hidden-pool target below is met within runtime limit |

## 5. Risk and spec ambiguity

| # | Ambiguity or risk | Where in the spec | How I resolved it | Residual |
|---|---|---|---|---|
| 1 | Behavior of unmapped regions 3–15 is not stated | Address map | Assume no state change; test explicitly and request clarification | Response value and whether `rvalid` asserts remain unspecified |
| 2 | FIFO offsets 2 and 3 are undefined | FIFO sub-ports | Treat as no-side-effect accesses pending clarification | Completion/read-data behavior remains unspecified |
| 3 | Address bits `[11:4]`, `[1:0]` are not described | Address map defines only `[15:12]` and `[3:2]` | Assume they are ignored by decode; add alias tests | If alignment or full-address matching was intended, expectation changes |
| 4 | Reset-cycle output values are not explicitly specified | Reset | Check state at rising reset edge and post-reset contract; avoid requiring unspecified combinational outputs during reset | Grant/`rvalid` during asserted reset is not signed off unless clarified |
| 5 | Fairness assumes a denied requester retries continuously | Arbitration | Fairness assertion is conditioned on both requests remaining asserted | No guarantee is claimed for a requester that withdraws its request |
| 6 | Simultaneous FIFO read/write cannot occur because only one master is granted, but both may request opposite FIFO operations | Arbitration; FIFO | Scoreboard applies only the winning operation and verifies the loser has no side effect | A bad design could leak the losing operation; X2/X4 and state comparison target this |
| 7 | `fifo.sv` is trusted but FIFO integration can still be wrong | Track description | Treat FIFO internals as out of scope and all bus-visible FIFO behavior as in scope | Internal FIFO proof is inherited, not reproduced |
| 8 | The supplied smoke suite already detects all eight released mutants | Smoke-test section | Use released 8/8 only as bring-up; judge suite strength with hidden and team-authored mutants | Released score alone is not credible closure evidence |
| 9 | Constrained-random pass count can hide seed sensitivity | Capstone requirements | Fix and report at least one default seed plus a small nightly seed set | Simulation is not exhaustive |

## 6. Closure criteria

Closure thresholds are set before completing the expanded suite:

- **Clean regression:** 100% pass rate with no timeout or unresolved simulator error.
- **Functional coverage:** 100% of legal bins in C1–C10 and X1–X6. Any unreachable bin requires a specification-based exclusion in `closure.md`; generator limitations are not justification.
- **Directed requirements:** every F1–F19 row is mapped to at least one passing test, assertion, or model check.
- **Mutation target:** 8/8 released mutants and at least 16/20 hidden mutants. Any surviving mutant is classified as a reachability or observability gap in `FINDINGS.md`. If the grading packet specifies a stronger threshold, that threshold supersedes this draft target.
- **Assertions:** every property passes and has a paired passing cover demonstrating a non-vacuous antecedent.
- **Fairness:** no master waits more than one completed grant while continuously requesting under continuous two-master contention.
- **FIFO boundaries:** accepted push/pop, dropped-full push, ignored-empty pop, and every occupancy value 0–8 are observed.
- **Reset:** reset is exercised from idle and nonempty/nonzero states; post-reset state and M1-first priority match the specification.
- **Lint:** zero unwaived Verilator `--lint-only -Wall` warnings. Every waiver names the rule, scope, and specification-based reason.
- **Runtime:** the complete clean regression remains within the Track 2 limit stated by the grading packet; actual runtime and simulator are recorded in `README.md` and `closure.md`.

### What will be reported as not verified

- Full AXI compliance or any interface behavior absent from this simplified bus contract.
- Timing, synthesis, power, physical implementation, CDC, and asynchronous reset behavior.
- More than two masters, different parameter values, or slave regions beyond the supplied configuration unless parameter sweeps are added.
- Standalone correctness of the unmodified `fifo.sv` internals.
- Exhaustive proof of all traffic sequences.
- Final unmapped-address, undefined-offset, low-address-bit, and reset-cycle output semantics unless those specification gaps are clarified.
