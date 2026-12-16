# STATUS: uso-col-parity

Phase: DONE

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
- Handoff before the reopening: `pt/handoff-uso2-start-count` at `4280dfdf3f8` (five commits on `2ee83fea517`: feat, test, three docs), note `handoff/uso2-start-count.md`; superseded by `423a131c1c6` below.
- Earlier finalization (07:27, superseded by the reopening): merged `2ee83fea517` at `714ce0c02d3`; finalize-history then printed `tip=714ce0c02d3 contains_old_base=no host_hits_in_history=0`.

- ORCHESTRATOR 07:58 (phase reopened) acknowledged, with codex-review-2 07:40 and 07:41. Edit E1g, committed in this order:
  - prediction first (`0742984cbb6`: notes section 8.1-8.3, `graph/edits/uso-col-parity-e1g-grouped-single-problem.json`);
  - then the host change (`3cf4e8a8820`). `calculateAutoStaggerU` gains a defaulted `singleProblem` argument that gates E1, and `calculateGroupedAutoStaggerU` passes false. A grouped uso=2 launch therefore packs mapping 0 with the unlowered StaggerU and shift. That result is the same in any member order and needs no member sizes. Host member sizes are not exact in grouped launches: the fixed-MK client writes the real N on the device (`client_groupedgemm_fixed_mk.cpp:720-746`, `:664-673`).
  - Why the guard and not a max over members: a max still trusts host sizes. The guard is also the smaller change.
- Measured vs predicted (notes section 8.4), all host-checkable predictions exact:
  - reviewer `codex_review_grouped.sh --caps`: exit 1 at `4280dfdf3f8` (SU 2 or 8 by order); exit 0 at `3cf4e8a8820` and at the handoff tip `423a131c1c6`, (0,32,1) in both orders, mixed strict (0,0,0) in both orders; its 3x3 grid is all safe;
  - new gtest `UsoGroupedColumnStaggerIgnoresMemberOrder` (both orders, mixed strict and off controls) passes; each E1 guard is now toggled on its own (07:40);
  - RowUniformityStreamKRejection 26/26 pass; RowUniformity* 112 passed, 45 skipped, 0 failed;
  - single-problem launch words: 40/40 byte-identical to the committed E1 probe (ten cells, under gpu-lock), so Δ = 0 and no re-timing is needed;
  - grouped performance: not measured. On this library hipblaslt-bench finds no grouped solution for f8 or f16 at that geometry, even at uso 0.
  - The E1 host libraries were copied to `~/pt-data/uso-col-parity/e1snap/` before the rebuild.
- 07:40 items: the handoff note lists all eight commits. It states that the host rule applies on every architecture while the evidence is gfx1201 only. The column-only comment above the rule now mentions the cap.
- Graph: `graph/edits/uso-col-parity-e1g-grouped-single-problem.json` (status verified host-only). In `graph/edits/uso-col-parity-e1-keep-start-count.json`, the regime now requires a single problem (annotation added). `graph/patterns/uso2-keep-start-count.json` gains a single-problem guard and a `shared_node_rule`.
- Handoff: `pt/handoff-uso2-start-count` at `423a131c1c6`: 8 commits on `2ee83fea517` (feat, test, 3 docs, fix, test, docs). Its projects/ tree equals `3cf4e8a8820`.

- Finalization (after the reopening): merged origin/polymorphic-tensile `8f4c2e40182` (`cdcf6d647fe`), fast-forward push after an ancestor check. `orchestration/finalize-history.sh uso-col-parity` (report mode, no --fix) at 2026-12-16T08:17:36-08:00 printed: `pt/uso-col-parity tip=cdcf6d647fe contains_old_base=no host_hits_in_history=0`. ORCHESTRATOR.md rechecked: no entries after 07:58. The E1g evidence was produced at `3cf4e8a8820` (before this merge). The merge brings only unrelated base changes (tensilelite GSU/StreamK codegen and characterization tests), none in the changed files.

## Next
- None in this session. Open for the graph and product owners:
  - the 10132 under class needs an add-node edit (notes section 5);
  - grouped column launches are scoped out of E1 and were not timed (no grouped solution on this library);
  - the 10614 E1/COL verdict is order-dependent and unresolved;
  - results are point estimates on this workstation's observed clocks and controls.

## Blockers
- None.

## Last-updated
2026-12-16T08:18:06-08:00

Summary:
Phase DONE (reopened 07:58, closed): grouped counterexample fixed as E1g. Prediction 0742984cbb6 came before fix 3cf4e8a8820; grouped uso=2 launches keep the unlowered StaggerU.
Reviewer grouped probe: exit 1 before, 0 after (also on the handoff tip). Single-problem words 40/40 identical; per-guard tests added. Grouped launches not timed.
E1 for single problems stands: in-process over-class GM vs StaggerU-on +2.72% -> -0.52%; column gates bitwise.
Handoff pt/handoff-uso2-start-count at 423a131c1c6 (8 commits); finalize-history: pt/uso-col-parity tip=cdcf6d647fe contains_old_base=no host_hits_in_history=0.
