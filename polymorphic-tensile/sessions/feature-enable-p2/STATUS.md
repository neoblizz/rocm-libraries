# feature-enable-p2 STATUS

Phase: BUILD

## Done
- Read phase-1 notes/feature-enable.md and codex-review corrections for feature-enable (see "Reviewer corrections" below).
- Model corrections in tools/feature_enable.py predict_entry (split resolved before inert tests -> new S4w; edited partials width = compute bytes; host tree/parallel reduction; no fixup on whole-tile streaming -> new S2w). Re-ran both libraries.
- Disambiguated the 45 gfx942 cells to one logic file each (re-running phase-1 'checks' reproduces the 45 rows exactly, now with the file); gfx950 30 cells resolved by scanning logic (ambiguity recorded per cell).
- Frozen per-cell predictions committed BEFORE timing: data/feature_enable_p2_frozen_gfx{942,950}.csv (commit f7763a6b1e6).
- Scoped logic (incumbent + its sk3 edit; gfx950 also sk5_ws) emitted; CPU gate: gfx942 10/44 edits fail (8 complex rejects, 2 empty-asm SGPR overflow), gfx950 8/52 (6 fused-A2A rejects, 2 empty-asm). No silent edit-drop in this set. Failures pruned before the build.
- MI300X node: host lib + hipblaslt-bench built (scoped build, nice, 48 jobs).

## Next
- Build scoped gfx942 device library; discover indices, verify SK launch summaries, validate, ABBA timing.
- gfx950 on the MI355X Slurm cluster (sbatch build, 1-GPU run job).

## Blockers
None.

## Reviewer corrections (codex-review on feature-enable) and how they are addressed
- Preserve file/shape/problem type in guards: frozen CSVs carry file, resolution method, files_matching, problem-type columns; duplicates (gfx950 25/26, 28/31) marked duplicate_of.
- gfx942 checks line 6 not inert: confirmed; now S4 (GSU7 -> SK k-split grid 288 vs 32 tiles).
- Resolve splits before inert tests: done (S4w stratum).
- Main S0 count 28,641,072 not 28,640,192: arithmetic slip in notes section 6; will be corrected in notes.
- No partial fixup on whole tiles: done (S2w); no screened point-win candidate remains -- verified in frozen tables.
- +44 is asm line count, not proved instruction count: will be reworded in notes.

## Last-updated
2026-12-16T00:23:18-08:00

Summary:
Phase BUILD: predictions frozen+pushed before timing (f7763a6b1e6).
Review fixes in model: S4w (split removed), S2w (no fixup), compute-width partials.
CPU gate removes 10/44 gfx942 and 8/52 gfx950 edits (complex/A2A rejects, 4 empty-asm).
MI300X scoped build in progress; MI355X via Slurm next.
