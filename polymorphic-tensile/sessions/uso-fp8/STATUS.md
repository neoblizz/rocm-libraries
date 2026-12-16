# uso-fp8 session status

Phase: SETUP

## Done
- Read repo + project AGENTS.md/CLAUDE.md, notes/decisions.md, notes/uniform-summation-order.md.
- Inventoried existing harnesses in polymorphic-tensile/bench/gfx1201/ (rowcol_equivalence_harness.cpp,
  uso_gate_coverage.py, uso_perf_ab.sh, uso_mechanism.sh) — extend rather than rewrite.
- No ORCHESTRATOR.md present at session start.

## Next
- Task 1: locate the fp8/bf8 (F8/B8) dtype mapping in hipblaslt-bench + the ext API, cite file:line.
- Extend rowcol harness to fp8/bf8 incl. mixed combinations; check USO gate refusals on gfx1201.

## Blockers
- None.

## Last-updated
2026-12-15T22:30:00-08:00

Summary:
- Phase SETUP: oriented, prior USO round-1 note read, harness inventory done.
- Round-1 gap being closed: 288/550 benchset rows are mixed fp8/bf8 and were never measured.
- Plan: source-first dtype mapping, extend rowcol harness, gate check, ABBA cost, policy driver.
- GPU shared with pt-graph-delta; all GPU work via gpu-lock.sh after gpu_busy_check.sh.
- No blockers.
