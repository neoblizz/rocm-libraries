# STATUS — staggeru (phase 3: graph-edit-procedure)

## Phase
DONE

## Orchestrator steering
- ORCHESTRATOR.md: the one-time history rewrite was completed in phase 1 and recorded then.
  **History rewrite: done** — re-verified this checkpoint:
  `finalize-history.sh staggeru` → `tip=1f6de84c0be contains_old_base=no host_hits_in_history=0`,
  and `git merge-base --is-ancestor origin/polymorphic-tensile HEAD` succeeds.
- Standing directive honoured: every result is framed as a graph edit with a delta predicted
  *before* measuring. NO RETUNING — the three GPU experiments are prediction tests with stated
  falsification conditions (424 runs total), not sweeps. Two of them falsified predictions I had
  written down, and that is reported as the result rather than smoothed over.
- Scope respected: batch-size invariance untouched; target is row/column equivalence via USO.
- pt-uso's branch read read-only and cited; its correctness work was not duplicated.

## Done — Part (a): the procedure, formalized
- `notes/graph-edit-procedure.md` (530 lines, 0 placeholders, 18 tagged claims): the 5-step
  procedure with pseudocode — structural closure, stratify, generate candidates, rank+shortlist,
  guard — plus §7 on generalizing to `add:WorkQueueStealing` for pt-streamk.
- `tools/graph_edit.py`: `edit-info / scan [--crosstab] / predict / shortlist / decide / backtest`.
- **Edge semantics (the core claim).** constraint+derivation are causal and propagate the edit;
  codegen is the only kind that may nominate a substitute; empirical/NMI may not. The measured
  inversion: StaggerU's strongest conditional partner `WorkGroupMapping` (NMI_cond 0.410) ranked
  replacements at chance (~550/780), while `DepthU` (0.057) and `MacroTile0` (0.020) — at the
  graph's floor — ranked them at median 24. **Pick substitutes by mechanism, never by edge weight.**
- **A limitation found by running the tool:** StaggerU has *zero* codegen edges, so the graph could
  not have nominated DepthU; the trait had to be supplied by hand. Recorded as a gap for
  runtime-argument parameters generally.
- **Back-test** (offline, 7800 recorded timings, no GPU): diversified `qe_tw+du_mt0` at budget 3
  reaches median 90.8% / mean 81.7% of achievable gain. Reported with its CIs: the paired gain over
  phase 2's fitted rule is +23.9pp, 95% CI [-5, +77], and it is **worse on 8 of 10 entries** — its
  entire value is removing one catastrophic pick (-175% → 0%). Budget 1 is actively harmful
  (mean -4.1%). `qe_tw` re-derives the incumbent on 4/10 entries, which is why the floor is 0.
- `occ_roof` graded honestly: Spearman +0.475 as a rank, but typically **2.6x off** as a magnitude,
  so its columns carry a `_RANKONLY` suffix.

## Done — Part (b): applied to uso:mandatory on gfx1201
- Verified USO-mandatory **is** `clamp:StaggerU=0`: `ContractionSolution.cpp:1704-1709` clamps
  rather than excludes, and the gate refuses nothing on gfx1201.
- `scan`: 250 457 entries / 92 logic files, cross-checking exactly against phase 1 (65 859 inert +
  184 598 active). 35.5% need compensation; 26.3% are provable no-ops never measured.
- **The correction (new knowledge).** 13 406 entries — 23.8% of origami's Class 1, 7.3% of the
  active library — that phases 1-2 declared safe-and-a-win are the riskiest in the library.
  Phase 2 had already measured three of them at +22.6/+36.5/+22.9% without noticing.
  Reproducible with `scan --crosstab`.
- **V1 (96 runs) confirms it on hardware:** numMT_K pinned at 224 throughout, the delta collapses
  from +52%/+25% at N≤128 to +1% at N=2048 and −1.6% at N=8192. Occupancy, not numMT_K, governs.
- **V1b (128 runs) falsified my own `saturated-longK` prediction** (−12.8%): flat at K=8128/14336/
  16384; only K=8192 wins (−3.2..−8.3%). Model revised to 0%±4; the library-wide entry-weighted
  delta moves +0.78% → +2.97%.
- **V2 (200 runs) confirms the shortlist prediction**, like-for-like with phase 2 (same 7 shapes
  survive the cv filter in both; the shared reference arm agrees to 0.9pp):
  incumbent kept +32.00% → diversified top-3 **+5.48%** → +guard **+5.35%**, against phase 2's
  +16.09% / +6.28% and a brute-force ceiling of +0.34%. That is **85% of the achievable recovery at
  4 measurements per entry instead of 780**. The guard barely moves it (+5.48→+5.35) because the
  shortlist already contains the incumbent — the predicted mechanism.
- Deliverables: `data/graph_edit_uso_gfx1201.csv` (5 POPULATION + 560 ENTRY rows),
  `data/graph_edit_population_gfx1201.csv`, `bench/gfx1201/{make_graph_edit_jobs,make_uso_entries,
  graph_edit_v2_report}.py`, raw+summary CSVs under `bench/gfx1201/results/graph_edit_*`.

## Prediction scorecard (the honest bottom line)
3 of 5 strata held (`inert`, `transition`, `saturated`); `low-occupancy` was right in sign but
biased low (+15±14 predicted, +27.3 measured on the Class-1 subset); `saturated-longK` was
falsified. The two that failed are exactly the two whose recorded `evidence` field was thinnest —
writing each constant's provenance beside it made the failure predictable rather than embarrassing.
**Stratification is the reliable half of this procedure; magnitude prediction is not.**

## Final verification
- all 6 `graph_edit.py` subcommands and all 3 bench scripts run and `--help` cleanly
- every note table re-derived from the committed CSVs (V1 checked line by line; back-test re-run)
- the entries generator reproduces the committed entry set byte for byte
- 10/10 named deliverables tracked; no untracked leftovers; no host names and no absolute home
  paths in any tracked file (results CSVs scrubbed to `~/`, matching phase 2's hygiene commit)

## Next (for whoever picks this up)
- pt-streamk: reuse §7. Check `codegen_inert` FIRST — Stream-K is *not* inert, so the candidate set
  is not the shipped pool and kernels must be generated; steps 2/4/5 transfer unchanged, and
  `qe_tw`'s tail-wave term is already the right stratifier for work-stealing.
- Refine `low-occupancy`: long K and low occupancy together look worth more than either alone [H].
- `notes/su0-retune.md`'s "convert the long-K entries now, it is a strict improvement" should be
  read as "convert them, it is free" — V1b removed the −12.8% that claim rested on.
- fp8/bf8 strata remain unmeasured (288 of 550 benchset shapes), as in phase 2.

## Blockers
- None.

## Last-updated
2026-12-15T20:05:00-08:00

Summary:
- Phase: DONE — parts (a) and (b) delivered, committed and pushed to pt/staggeru
- NEW: 13 406 gfx1201 entries phases 1-2 called safe are the riskiest; V1 confirms the sign flip
- V1b FALSIFIED my own saturated-longK -12.8%; 3 of 5 strata hold, 1 biased, 1 wrong — all stated
- V2: diversified shortlist + guard = +5.35% vs phase 2's +6.28%, i.e. 85% of brute force at 4 runs
- finalize-history.sh: contains_old_base=no host_hits_in_history=0; based on current base
