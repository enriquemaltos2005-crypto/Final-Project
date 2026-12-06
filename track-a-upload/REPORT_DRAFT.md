# Sign-off report DRAFT (convert to REPORT.pdf, max 4 pages)

**Verdict:** NOT YET DECIDED. Nothing has been run. Choose GO / GO with waivers / NO-GO after measuring.

| Row | Value |
|-----|-------|
| Lint | NOT MEASURED (expect 2 UNUSEDSIGNAL left in rv32i_core.sv: funct7, mem_read) |
| Coverage | NOT MEASURED (closure.md) |
| Released pool | NOT MEASURED (guide: smoke alone 8/8) |
| Hidden pool | from Gradescope |
| Strategy 1 (lockstep reference) | NOT MEASURED |
| Strategy 2 (own bugs) | NOT MEASURED |
| Security verdict | OPEN: RTL reading suggests unlisted funct3/funct7 words under table opcodes are NOT no-ops; confirm with near_miss.csv |

## Residual risk
Reset-time side effects, never-written register reads, misaligned accesses, agreement with an ISS that may share the core's deviations, and everything in vplan.md section 6.
