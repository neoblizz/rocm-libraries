# feature-enable-p2 STATUS

Phase: BENCH

## Done
- Read phase-1 notes/feature-enable.md and codex-review corrections for feature-enable (see "Reviewer corrections" below).
- Model corrections in tools/feature_enable.py predict_entry (split resolved before inert tests -> new S4w; edited partials width = compute bytes; host tree/parallel reduction; no fixup on whole-tile streaming -> new S2w). Re-ran both libraries.
- gfx942: 45 cells, one logic file each (phase-1 'checks' rerun reproduces the 45 rows, now with file). Frozen predictions committed before timing (f7763a6b1e6).
- gfx950: re-frozen BEFORE any gfx950 timing (ORCHESTRATOR 00:19): file resolution now also matches the phase-1 GSU, and identical phase-1 rows take successive matching files. Cell 11 is now the GSU1 S1 incumbent (Alik_Bljk_DB), cell 26 is the Alik_Bjlk_DB variant (no longer a duplicate of 25), cell 31 (gfx950_id75a3 group) is no longer a duplicate of 28. The superseded freeze is in git history (f7763a6b1e6).
- CPU gate now: Solution valid, policy (TPS/WA/WQS) not dropped, non-empty asm, asm ASSEMBLES (new 4th failure mode: dangling s[sgprGSU] after GSU=0), edit not inert on a handwritten kernel (new 3rd failure mode). gfx942: 11/45 cells fail (8 complex rejects, 2 empty asm, 1 asm-error). gfx950: 3 edit-inert handwritten (3, 19 + Range 20-24), 2 empty (4; 2's sk5_ws), 5 asm-error (12,14,15,16,27), 3 fused A2A. No edit-drop.
- Found and fixed a 5th silent failure: same-basename logic files in two groups (Equality/GridBased; gfx950/gfx950_id75a3) were written to one scoped file, so one cell silently benched another's kernel (gfx942 cell 11 -> 26's kernel; gfx950 cell 2 falsely gate-failed). Scoped names now carry the group when needed.
- Exact identity: `feature_enable_p2.py names` computes every built solution's re-derived name; fe2_run.py now requires an exact single match for incumbent and each edit (no token matching), --verify_strict validation, SK launch summary per arm, complete ABBA counts, fresh out dir. Verified post-hoc: the 8 gfx942 cells measured first by the older driver have exactly the expected names.
- analyze rewritten: per-row identity, SK-ran, complete ABBA (>=4 blocks, 2+2 per block, positive finite), validation, one run per cell (no mixing), duplicates not re-counted, guard = predicted candidate AND validated AND faster on mean and min beyond the A/A floor.
- MI300X node: scoped gfx942 and gfx950 libraries built (gfx950 cross-built on the MI300X CPUs).
- gfx942 timing run in progress on one idle MI300X GPU (6 ABBA/BAAB blocks per cell).

## Next
- Finish gfx942 run; rebuild gfx942 with the de-collided files; rerun cells 6, 11, 12, 15, 36 (arg fixes) and 26; --no-time --verify_strict validation pass over all gfx942 cells.
- Rebuild gfx950 with the re-frozen logic; ship to the MI355X cluster; 1-GPU Slurm job.
- analyze both arches -> data/feature_enable_p2_measured_gfx{942,950}.csv; notes section 11; finalize.

## Blockers
None.

## ORCHESTRATOR.md acknowledgement (all entries read 2026-12-16)
- 00:00 / 00:07 phase-1 corrections: model fixes above; each actual variant is gated (gate CSVs), not the phase-1 sample.
- 00:15 PROMPT.md with account identifiers: untracked in 377577fe6a7 (local file kept). FLAG: it is still in history at f7763a6b1e6 and needs an AUTHORIZED history cleanup before integration; not force-pushed by this session.
- 00:18 analyze acceptance: implemented (see Done). Group/profile now in the duplicate key; mklogic no longer overwrites same-named files; freeze uses the incumbent GSU; gate compares WQS intent; benchargs reads the pruned manifest and the built names and refuses missing manifests. Remaining limitation: bench uses packed strides (ExactLogic stride fields are kept in the scoped YAML but not reproduced by hipblaslt-bench args) -- recorded per cell in the notes.
- 00:19 Range rows (gfx950 20-24) are range bounds, not GEMM shapes: excluded from measurement (they are also edit-inert handwritten kernels); will be excluded from the exact-entry census in the notes. Guard 11 substitution fixed by re-freeze. DTYPE_NAME checked against rocisa enum.hpp:36-56: 11/12 fnuz, 13/14 mixed fnuz, 15/16 OCP, 17/18 mixed OCP -- current mapping is correct.
- 00:25 driver identity/validation/completeness: implemented in fe2_run.py and analyze (see Done).
- 00:30 duplicate SolutionUID: edited states drop the stored UID (mklogic edited_state + prune _strip_edit_uids); `names` checks no two built solutions share a name.

## Reviewer corrections (codex-review on feature-enable) and how they are addressed
- Preserve file/shape/problem type in guards: frozen CSVs carry file, resolution method, files_matching, problem-type columns.
- gfx942 checks line 6 not inert: confirmed; now S4 (GSU7 -> SK k-split grid 288 vs 32 tiles).
- Resolve splits before inert tests: done (S4w stratum).
- Main S0 count 28,641,072 not 28,640,192: will be corrected in notes.
- No partial fixup on whole tiles: done (S2w); no screened point-win candidate remains.
- +44 is asm line count, not proved instruction count: will be reworded in notes.

## Last-updated
2026-12-16T00:49:04-08:00

Summary:
Phase BENCH: gfx942 timing running on one MI300X GPU; gfx950 re-frozen before timing.
Gate finds 2 new failure modes (asm-error, edit-inert handwritten); 5th: scoped-file collision, fixed.
Exact-name identity, --verify_strict, complete-ABBA checks now enforced by driver and analyze.
PROMPT.md untracked; needs authorized history cleanup (f7763a6b1e6).
Next: rebuild both, rerun fixed gfx942 cells, gfx950 via Slurm, analyze, notes.
