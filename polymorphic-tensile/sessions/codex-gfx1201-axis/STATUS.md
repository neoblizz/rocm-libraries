Phase: DONE

Done:
- Committed 1,300 distinct gfx1201 incumbent predictions in 6c9f4bd0b13 before any GPU work. Covered both input types, all four layouts, 80 tile/depth triples and 823 joint strata. Only GSU=LSU=1, static grid, mappings 0/1, nonvacuous axes. No retuning or substitution.
- Acknowledged 10:12 review steering: typed GridBased top-1 index, UID, symbol and launch-packet checks; distinct runtime counts and direct tests. All attempts under gpu-lock. First valid results at 10:23:55 PST on 2026-12-17; last probe exited at 10:49:11.
- g0000, g0001 and g0002 remain invalid for original stderr refusal. Registered exact two-signal warning exception at 6e719b8d326 for untouched suffix only. No reruns. WSL SMI unavailable; no counters or kernel timings.
- Acknowledged S1 (10:17) and S2 (corrected 10:38:36). Steering's 392 active f32 cases differ from local S1's 391 only by g0001, exposed and refused. Both scopes 391/391 driver breaks. 294/294 unstarted at steering freeze and 286/286 at its commit. All 85 early exact misses (60 bf16, 25 f16) and all 163 final misses were at-risk axis ties.
- Kept g0592–g0599 with busy postflight per S2. Excluding them: 1,822/1,822 protected axes, 1,127/1,289 exact, 1,289/1,289 USO1 both, 390/390 active f32 driver breaks.
- Published receipts, strata, summary and ptq ledger in 16ab2d79d9c; report notes/codex-gfx1201-axis.md and graph/edits/codex-gfx1201-axis-uso1.json at ca3193ecdf3. Verified source regeneration, local and offline receipt replays, 2,594 exact reference hashes, 11 cumulative ledger prefixes, graph references and totals, 24 tests, graph-core checks and git diff --check. pre-commit was unavailable.
- Current origin/polymorphic-tensile cc9208a86bb is an ancestor. orchestration/finalize-history.sh codex-gfx1201-axis output:
  pt/codex-gfx1201-axis tip=ca3193ecdf3 contains_old_base=no host_hits_in_history=0

Next:
- None. The protected-set prediction held on this panel; do not infer an exact set for every input or a performance benefit.

Blockers:
- None.

Last-updated: 2026-12-17T10:54:21-08:00

Summary:
1,297 valid incumbent UIDs out of 1,300 attempts; 823 strata, 2,168.7 valid/hour gross.
1,833/1,833 protected OFF axes and 1,297/1,297 USO1 both passed.
1,134/1,297 exact sets. All 163 extra matches were 16-bit: 119 bf16, 44 f16.
Active f32 driver breaks 391/391. Evidence, note and graph pushed. History clean.
