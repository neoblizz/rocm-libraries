# STATUS: uso-col-parity

Phase: BUILD

## Done
- Read spec, project notes (uso-column-mode, uso-fp8-r2 §6, graph-delta, codex-remap-r2), reviewer `pt/codex-review-2` rounds 15 and 17.
- ORCHESTRATOR.md acknowledged: 06:20 (graph is the deliverable: graph-edit records under `graph/edits/`, graph-derived prediction before measuring) and 06:29 (every fix in two forms: patch series on `pt/handoff-<fix>` + handoff note, and a recovery pattern under `graph/patterns/`).
- Attribution (notes/uso-col-parity.md §1-2): of the five active column repairs, three fp8 kv-512 cells are class *over* (S 8 -> 16, +1.1..+1.7%). Two f16 10132 cells are class *under* (S 16/32 -> 8, +6.9/+8.3%), a structural wall, since S <= tiles0 for any column-safe order.
- Edit E1 (node StaggerU := ceil_pow2(S_ship) under uso=2 when that is below S_col): `tools/uso_col_parity.py` (selfcheck 0 failed; population: fires on 2,723 / 250,104 gfx1201 entries, all inside class over). Host rule in `ContractionSolution.cpp:1712-1758`, gtest `UsoColumnOnlyKeepsTheShippedStartCount` passes on the E1 library and fails on the merged one.
- Predictions committed before timing: notes/uso-col-parity.md §4, `graph/edits/uso-col-parity-e1-keep-start-count.json`, `graph/patterns/uso2-keep-start-count.json`.
- Merged uso=2 host libraries snapshotted (COL arm) before the E1 rebuild.
- Launch words: 40/40 (10 cells x OFF/COL/E1/OFFc) equal the committed predictions; one kernel per cell across arms. Column gates: COL and E1 uniform on all 10 timed solutions; D digests gate128 OFF=COL=E1, 10132 COL=E1, no non-finite outputs.
- Task 4 done (`989bc3fea55`): reviewer `codex_review_repeats --boundaries` 0 failed (10 at base), `codex_review_slots` 0 malformed strict (8 at base); mutation test 86/86, predictor 35/35, gate mutations 20/20; published summaries byte-identical.
- ORCHESTRATOR 06:42 (codex-review-2: S counts vs multiplicities, static population, E1/COL arithmetic) acknowledged and applied as annotations before scoring (note §3-§4, record `annotations`).
- Process-per-slot ABBA (hipblaslt-bench, 4 reps) scored: identical-launch controls miss their floor (gate128 E1/OFF -2.01%, 10132 kv2048 E1/COL +2.52%), so this method cannot resolve 1-2% effects; the predeclared fp8 rejection rule fires on it (recorded, not discarded).
- In-process method (uso-fp8-r2 harness; OFF ON X NUL palindromes inside one process, e1 and col libraries, alternating order): runner + fail-closed reducer committed before scoring (`16ae5b23a78`, after the first acquisition, before reading it); probes: all 20 (cell, library) launch words equal the predictions. A 9+9-run diagnostic on 10132 kv2048 showed 3 reps underestimate process-to-process spread; it detected no library effect (U = 35 of 81, z = -0.49: a failure to detect, not evidence of absence). All cells were then extended to 9 reps, decided after the 3-rep scoring; both are reported.
- Reviewer round 63 (`[uso-col-parity] 46c50f5723a`: report accepted 24/30 damaged archives) fixed at `c74c061e9c1`: reviewer `codex_review_e1reader.py` now 0/30 accepted, positive passes; summary byte-identical.
- ORCHESTRATOR 06:57 acknowledged: the process-per-slot identical-launch controls miss their floors, so no equivalence or unique-mechanism inference is drawn from that method; both E1/COL forecast scorings (prior reciprocal, same-run transform) are preserved; report reader fixed (round 63 above).
- ORCHESTRATOR 07:12 acknowledged: in-process reader hardened at `baa3bb8e873` (reviewer `codex_review_inreader.py` 0/37 adverse copies accepted, was 25/37; `codex_review_e1reader.py` still 0/30; `tools/uso_col_parity_inproc_test.py` 87/87); real summaries byte-identical. Claim bounded with per-process rank intervals (`data/uso_col_parity_inproc_intervals_gfx1201.csv`); the post-hoc extension, the initial 3 reps and the process-per-slot ABBA are preserved; the timer prints no UID (binding is by compiled index + symbol).
- ORCHESTRATOR 07:18 acknowledged (`1ba4d1e110b`): diagnostic stated as a failure to detect; MT x 256 gain scoped to 70b-q, 8b-q and 10614 (70b-gateup, same kernel, ties); gate128 given as point estimates; results scoped to this workstation's observed clocks and controls; reviewer cross-study corroboration kept separate from generalization.
- Measured (notes §6, `data/uso_col_parity_inproc_summary_gfx1201.csv` rows 2-11, 9 processes per library): over-class GM vs StaggerU-on +2.72% (merged uso=2) -> -0.52% (E1). fp8 point estimates +0.28/+0.37/+0.47% inside tolerances 0.709/0.665/0.595% (parity within the declared tolerance, not equivalence). 70b-q, 8b-q and 10614 run faster than StaggerU-on (rank intervals below 0); 70b-gateup ties. 10132 under class unchanged by design (S <= tiles0 wall). gate128 point estimates +0.02/+0.05%. Five-repair GM +2.25% -> +1.34% (predicted +2.96% from the prior 10132 magnitudes). Column gates bitwise on all 10 timed solutions.
- Graph records: `graph/edits/uso-col-parity-e1-keep-start-count.json` (status measured; a stray 07:23 stamp on the 06:55 annotation removed, superseded wording flagged) and `graph/patterns/uso2-keep-start-count.json`.
- Handoff: `pt/handoff-uso2-start-count` at `4280dfdf3f8` on origin (feat + test + 3 docs commits on `2ee83fea517`), note `handoff/uso2-start-count.md`; its projects/ tree is identical to this branch.
- Finalization: merged origin/polymorphic-tensile `2ee83fea517` (`714ce0c02d3`, fast-forward push after an ancestor check). `orchestration/finalize-history.sh uso-col-parity` (read-only, no --fix) at 2026-12-16T07:27:58-08:00 printed: `pt/uso-col-parity tip=714ce0c02d3 contains_old_base=no host_hits_in_history=0`. ORCHESTRATOR.md rechecked at finalization: no entries after 07:18.

## Next
- ORCHESTRATOR 07:58 (DONE not accepted; phase reopened) acknowledged, with codex-review-2 07:40 (handoff commit count, per-guard test coverage, host rule not gfx1201-only, stale column-only comment above calculateAutoStaggerU) and 07:41 (grouped start-count counterexample: the shared cap follows the first column member, so M1024 K4096 N128/512 MT64x64x128 SU32 gives SU 2 in one order and 8 reversed).
- Commit the graph-derived prediction for the grouped fix first, then the host fix, the host-only test (both orders, mixed strict controls) and the handoff/graph updates; rerun finalize-history.

## Blockers
- None.

## Last-updated
2026-12-16T07:53:06-08:00

Summary:
Phase BUILD (reopened by ORCHESTRATOR 07:58): grouped uso=2 start-count counterexample (codex-review-2 07:41) is being fixed on pt/handoff-uso2-start-count.
Prior result stands: E1 keeps the shipped StaggerU start count under uso=2 for single problems; in-process over-class GM vs StaggerU-on +2.72% -> -0.52%; column gates bitwise.
Next: commit the graph-derived prediction (single problems unchanged; grouped members never below their single-problem start count, order-independent), then fix + host-only test.
Records: graph/edits/uso-col-parity-e1-keep-start-count.json, graph/patterns/uso2-keep-start-count.json; handoff note handoff/uso2-start-count.md.
