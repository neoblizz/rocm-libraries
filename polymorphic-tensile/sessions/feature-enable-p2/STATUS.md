# feature-enable-p2 STATUS

Phase: DONE

## Done
- Phase-1 model corrections (codex review of pt/feature-enable) in tools/feature_enable.py predict_entry: split resolved before inert tests (S4w), partials width = compute bytes, host tree/parallel reduction, no fixup on whole-tile streaming (S2w). Both libraries re-stratified (data/feature_enable_p2_streamk_gfx{942,950}.csv).
- Predictions frozen per cell before any timing: data/feature_enable_p2_frozen_gfx{942,950}.csv (gfx950 re-frozen before its first timing; superseded freeze in history).
- CPU gate per cell, on the actual edited state (data/feature_enable_p2_gate_gfx{942,950}.csv): policy not dropped, non-empty asm, asm assembles, edit not inert on a handwritten kernel. gfx942 34/45 cells runnable, gfx950 13/30 (+31 = 28).
- Scoped hipBLASLt libraries (incumbent + edited Stream-K variants) built for gfx942 and gfx950; gfx942 run on one idle MI300X GPU, gfx950 as a one-GPU Slurm job on an MI355X node.
- Driver bench/remote/fe2_run.py: exact built-name identity, SK launch summary + launched kernel name per arm, --verify_strict, 6 interleaved ABBA/BAAB blocks, paren-aware result parsing; every timed call re-checks index and name.
- analyze (tools/feature_enable_p2.py): enable only if predicted candidate, validated (rc 0 + finite norms), faster than the A/A floor on mean and min, requested path ran (not whole tiles incl. exact divisor, skTiles>0, effective WA as requested), launched kernel == expected, complete blocks (== declared repeats, one iters value).
- Measured-vs-predicted committed: data/feature_enable_p2_measured_gfx{942,950}.csv. Enables (sk3 only): gfx942 cells 6 (-6.9%), 11 (-86%), 12 (-42%), 15 (-26%); gfx950 11 (-63%), 25 (-38%), 26 (-39%). All inside frozen bounds.
- Failure modes verified not to reach the measured set: edit dropped (none), empty asm (gfx942 9, 29; gfx950 4, 2's sk5_ws) pruned before build; asm-error, edit-inert, scoped name collision, kernel symbol collision (cell 7: fixed via edited_state dropping a generated CustomKernel, rebuilt, re-run, now a validated inert control), wrong results (cell 38), host ignoring WorkQueueStealing (all gfx950 sk5_ws -> StaticGrid) all excluded or flagged.
- Phase-1 claims tested: S4 auto-GSU loss confirmed in direction for most cells, smaller than predicted (validated low-noise median +1.4% vs predicted best case +2.5%; cell 42 a validated -4.1% exception); inert = same decomposition (host grid = tiles on all 12 S0 controls) but not same time on gfx950 (4/7 outside floor, +5..+8%).
- Prediction error recorded (notes §11.5 item 7): gfx942 29 non-inert rows 18 inside / 9 better / 2 worse, median |err| 12.0 pp, strict sign 15/29; validated non-complex nonzero-midpoint 13/20, 22.7 pp; gfx950 6 rows, 51 pp, signs 6/6. Not one-sided.
- notes/feature-enable.md: §0 phase-2 summary, phase-1 corrections, §11 (corrections, six CPU-detectable failure modes, protocol, tables, findings, procedure update incl. symbol-uniqueness and generated-occupancy gate items, unfused-frame scope, reproducing).
- Remote cleanup: build/src/stage trees removed on both remote hosts (only small run outputs remain, < 3 MB); no jobs or processes left. Local raw runs under ~/pt-data/feature-enable-p2/.
- Branch merged with current origin/polymorphic-tensile (no force push).

## Next
- None for this session. Follow-ups (not done here): add generated CUOccupancy and symbol-uniqueness checks to the gate code; record solution UID per timed call; investigate cell 38 wrong results; a determinism (USO) check of the enables.

## Blockers
None.

## ORCHESTRATOR.md acknowledgement (all entries read, through 02:24)
- 00:00 / 00:07 phase-1 corrections: model fixes above; each actual variant gated.
- 00:15 PROMPT.md: untracked in 377577fe6a7. FLAG: still present in history at f7763a6b1e6 and needs an AUTHORIZED history cleanup before integration; not force-pushed by this session.
- 00:18 / 00:25 / 00:30 analyze and driver identity, validation, completeness, duplicate UIDs: implemented. Bench uses packed strides (limitation in notes).
- 00:19 Range rows gfx950 20-24 excluded from measurement and exact-entry census.
- 00:45-01:46 launch check compared kernel name with solution name: fixed (dispatch tokens stripped; recomputed from logs). Negative controls: missing launch name, rc=0 empty validation, declared vs complete blocks, per-arm iters, whole-tile exact divisor now rejected. Timed UID per call is NOT recorded (stated as a limitation in §11.3).
- 01:47 / 01:50 cell 7 symbol collision: fixed in edited_state (generated CustomKernel only; handwritten metadata kept), rebuilt, re-run (run942c7): launches TPSSK, validated, inert control.
- 01:48 grid mismatch 21/27: generated occupancy explanation adopted; 256-CU speculation removed; gate item added to the procedure.
- 01:58 / 01:59 / 02:24 counts and stats: S0 validated gfx942 now 3 (3, 7, 8) after the cell-7 rerun; gfx950 sk3 S0 3/7 inside floor; auto-S4 valid set median +1.4% (6 cells), 42 as exception to r<=1; cell 15 split 2; 7/7 faster than midpoint, 6/7 negative midpoint; strict sign 15/29; 13/20, 22.7 pp, 12/6/2; "one-sided" removed; unfused packed frame stated; sk5_ws static only (-0.13..+5.23 pp); cell 38 and 37 causes not attributed.

## finalize-history.sh output
```
pt/feature-enable-p2 tip=30f4f301c09 contains_old_base=no host_hits_in_history=0
```
(before this STATUS commit; branch contains current origin/polymorphic-tensile)

## Last-updated
2026-12-16T02:29:12-08:00

Summary:
Phase DONE: guarded checks measured on an MI300X (34 cells) and an MI355X (13 cells), committed.
Seven sk3 enables (7-86%), all inside frozen bounds; no work stealing ran (host -> StaticGrid).
Auto-GSU loss mostly real but smaller than predicted; gfx950 inert controls +5-8% (not free).
Eight failure modes caught; cell 7 symbol collision fixed and re-run; cell 38 wrong results open.
PROMPT.md still in history at f7763a6b1e6: needs authorized cleanup; no force push done.
