# STATUS — staggeru (phase 3: graph-edit-procedure)

## Phase
BENCH

## Orchestrator steering
- ORCHESTRATOR.md: the one-time history rewrite was completed in phase 1 and recorded then
  ("history rewrite: done"). No new steering as of this checkpoint.
- Standing directive acknowledged: every optimization framed as a GRAPH EDIT with a predicted
  delta; NO RETUNING; GPU measurements validate specific predictions only. Both GPU experiments
  run so far are prediction tests with a stated falsification condition, not sweeps.
- Scope: batch-size (across-M) invariance out of scope; target is row/column equivalence via USO.

## Done
### Part (a) — the procedure, formalized
- `notes/graph-edit-procedure.md`: 5-step procedure (structural closure, stratify, generate
  candidates, rank+shortlist, guard) with pseudocode, plus generalization notes for pt-streamk.
- `tools/graph_edit.py`: edit-info / scan / predict / shortlist / decide / backtest.
- Edge semantics, the core claim: constraint+derivation are causal and propagate; codegen is the
  only kind that may nominate a substitute; empirical/NMI may not. **Measured inversion**:
  StaggerU's strongest conditional partner WorkGroupMapping (NMI_cond 0.410) ranked replacements
  at chance (winner rank ~550/780), while DepthU (0.057) and MacroTile0 (0.020), at the graph's
  floor, ranked them at median 24. Pick substitutes by mechanism, never by edge weight.
- Limitation found by running the tool: StaggerU has **zero** codegen edges (below the
  min_codegen=6 threshold), so the graph could not have nominated DepthU — the trait had to be
  supplied by hand. Recorded as a gap for runtime-argument parameters generally.
- Back-test (offline, 7800 recorded timings, no GPU): diversified qe_tw+du_mt0 at budget 3 gets
  median 90.8% / mean 81.7% of achievable gain. Reported honestly: the paired gain over phase 2's
  fitted rule is +23.9pp with 95% CI [-5, +77], and it is **worse on 8 of 10 entries** — its whole
  value is removing one catastrophic pick (-175% -> 0%). Budget 1 is actively harmful (mean -4.1%).
  qe_tw re-derives the incumbent on 4/10 entries, which is why the floor is 0 and not negative.

### Part (b) — applied to uso:mandatory on gfx1201
- Verified USO-mandatory IS clamp:StaggerU=0: ContractionSolution.cpp:1704-1709 clamps rather than
  excludes, selection gate refuses nothing on gfx1201 (cited from pt-uso, read-only).
- `scan`: 250 457 entries over 92 logic files; cross-checks exactly against phase 1 (65 859 inert
  + 184 598 active). 35.5% of entries need compensation; 26.3% are provable no-ops.
- **The correction (new):** crossing origami's Class 1 against occupancy shows 13 406 entries
  (23.8% of Class 1, 7.3% of the active library) that phases 1-2 declared safe-and-a-win are in
  fact the riskiest in the library. Phase 2 had already measured three of them at +22.6/+36.5/+22.9%
  without noticing.
- **V1 (96 runs) confirms it**: with numMT_K pinned at 224 throughout, the delta collapses from
  +52%/+25% at N<=128 to +1% at N=2048 and -1.6% at N=8192. Occupancy, not numMT_K, governs.
- **V1b (128 runs) falsifies my own saturated-longK prediction**: predicted -12.8%, measured flat
  at K=8128/14336/16384; only K=8192 gives a win (-3.2..-8.3%). Model revised to 0% +/- 4; the
  library-wide entry-weighted delta moves +0.78% -> +2.97%.
- `data/graph_edit_uso_gfx1201.csv` (5 POPULATION + 560 ENTRY rows) and
  `data/graph_edit_population_gfx1201.csv`; raw data committed as
  `bench/gfx1201/results/graph_edit_v1{,b}_gfx1201.csv`.
- Scorecard so far: 3 of 5 strata hold, 1 biased low, 1 falsified. The two that failed are the two
  whose recorded evidence was thinnest — writing provenance beside each constant made the failure
  predictable rather than embarrassing.

## Next
- V2 (200 runs, in flight): does the diversified budget-3 shortlist + guard beat phase 2's
  du_mt0-only arm (+16.09%, guarded +6.28%)? Analysis script
  `bench/gfx1201/graph_edit_v2_report.py` written and waiting on the data.
- Fold V2 into notes/graph-edit-procedure.md §6, finalize, run finalize-history.sh, set DONE.

## Blockers
- None.

## Last-updated
2026-12-15T19:25:00-08:00

Summary:
- Phase: BENCH — parts (a) and (b) delivered; V2 (the last experiment) still running
- Procedure + tools/graph_edit.py + back-test done; shortlist diversification removes the
  catastrophic pick rather than raising the typical one (CI spans zero — said plainly)
- NEW: 13 406 gfx1201 entries phases 1-2 called safe are the riskiest; V1 confirms on hardware
- V1b FALSIFIED my own saturated-longK -12.8% prediction; model revised, 3 of 5 strata hold
- Everything committed and pushed to pt/staggeru
