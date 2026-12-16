# Independent graph-edit back-test

## Decision in brief

**Use the graph to propose tests, not to enable kernels.** The independent
model can identify useful same-incumbent edits, but cannot yet price a
repair and its cost reliably. No GPU measurement or retuning in this study.

* **[Final comparison](#final-comparison-at-35924204c7c):** on 58 identical
  menus, 14 active opportunities, the original independent graph gets
  **1** unique winner and both prices within 1 pp, the later interval **2**,
  graph-core **0**, gated core **0**. All four jointly priced ordinary
  core hits outside the active set are controls. No automatic enable.
* **Magnitude update:** the later [signed interval edit](#signed-interval-results-a-narrow-win-not-general-parity)
  (no refit, `8c8bfe94c15`) narrowly beats zero on 720 historical test rows:
  ρ .601, median absolute log .01690 vs .01703, 246 vs 243 within noise.
  This reverses under equal problem weights. It prices **2/39** active
  decisions on both bases, just one if interval dominance is required.
* **Original decision test:** 1 of 39 nontrivial opportunities has the unique best
  action and both prices within 1 pp. That is one binary static Stream-K
  decision. Even perfect calibration of the shared exposure cannot exceed
  **2/39** here. See [the interval proof](#why-recalibrating-exposure-cannot-solve-the-decision-problem)
  and `graph/codex/recovery-bounds.csv:2`.
* **Main mechanism misses:** all three qualified prepacked strip winners
  rank first but none is priced to 1 pp. No live-axis or split recovery
  passes the strict test. Per-call packing can erase the benefit. See
  `graph/codex/recovery-prices.csv:1561` and [the original menu test](#does-a-held-out-menu-point-to-the-fix).
* **Additional acquisition, not blind:** 105 matched primary contrasts,
  ρ .560, median absolute log .0523 ties zero, 41 vs 32 within the recorded
  floors. Two clean priced band-cap wins; no guarded stealing win. See
  `graph/codex/external-scores.csv:2` and [the acquisition audit](#external-score-retrospective-no-calibration).
* **Reproduce:** run `python3 tools/codex_graph_evidence.py --check`,
  `python3 tools/codex_graph_model.py --check`, `python3 tools/codex_graph_checks.py --check`
  and `python3 tools/test_codex_graph_model.py` in `polymorphic-tensile/`.
  The [schema](../graph/codex/schema.md) links problem inputs, mechanism
  paths, actions, prices and recorded evidence. Peer comparisons are pinned
  snapshots, not interchangeable model versions.

## Protocol fixed before the peer comparison

This is a **retrospective** test of an analytical model on evidence already in
`4c9fb1784e3`. I have read the experiments, including their outcomes. Holding out
labels during calibration does not make the choice of mechanisms prospective.
No new GPU runs, no kernel search. All paths below are relative to
`polymorphic-tensile/` unless noted.

* **Unit:** one experiment × reference → edit × regime, not one repeat or
  candidate-library entry. Reconstruct comparisons from retained rows, including
  negative results, controls, rechecks and rejected timings with explicit status.
  `100*(T_edit/T_ref-1)` is **latency percent** (negative is faster). Invert
  opposite comparisons by reciprocating the ratio, not negating the percent.
* **Hypothesis:** an edit changes a finite set of service costs. The ratio of two
  paths is the prediction. On RDNA, estimate address collisions over a CU-sized
  cohort, discounted by reuse on the opposite tile axis. Charge reduction,
  packing and layout costs separately. On CDNA, compare parallel critical paths,
  split work, intermediate stores/reads and ticket traffic. Price stealing
  without an unobserved service skew; a queue win is not a stealing win.
* **Distinguish mechanisms:** one-axis mapping fixes, already-safe flips,
  exact no-ops and both-axis repairs are different tests. Never substitute a
  kernel. Keep historical DepthU/MacroTile0 **selection** results as a separate
  diagnostic, not evidence of an isolated parameter edit. See
  `notes/decisions.md:32`, `notes/su0-retune.md:618` and
  `notes/graph-delta.md:658` for the rejected substitution and false split.
* **No outcome features:** use launch descriptors, shape, geometry, arch and
  edit only. No elapsed time, measured grid surprise, prior estimated delta,
  lookup by solution/shape ID or fitted stratum table. Allow at most one
  training-only spread scale; also report the zero-fit prediction. Only the
  pinned clamp panel can calibrate it. Purge held-out problem geometries across
  all edits, dtypes, pins and repetitions before fitting, not just row IDs.
* **Holdouts:** edit family (including Stream-K and stealing together), and
  separately occupancy, K depth and token band. Score Spearman with midranks
  (undefined for constant vectors), median absolute log time-ratio error,
  fraction within source noise, and a fixed one-percentage-point sensitivity.
  Report sample counts and zero-delta skill. Do not compare the candidate-time
  rank in `notes/graph-edit-procedure.md:164` directly to a pooled delta rank.
* **Decision test:** rank only matched menus with common reference and
  admissible edits; count losses, unresolved cells and failures of the point
  prediction as well as wins. A correct ranking is not a calibrated prediction
  or a license to enable. Report mandatory uniformity separately from optional
  enable/keep. Use no thresholds derived from the held-out arm's timings to
  choose the winner.

## Independent evidence ledger [measured previously]

Run `python3 tools/codex_graph_evidence.py --check` here (omit `--check` to
regenerate). The tables have physical lines including headers, starting at 1.
`source` lists timing rows, including the reference; `geometry` lists joins or
a plan key. Colon separates file and lines, commas separate ranges, semicolon
separates files. `study/cell/edit` is the key. `rows,cols,depth` mean GEMM
M,N,K, **not** the token-first naming used by some drivers. `count` is retained
replicates (smaller arm count for unpaired medians), or 1 for one reported
cell estimate, not raw timed iterations. `scope` is an evaluation role, not a
correctness certification. Timing correlations remain within and across menus.

| Scope | Cells | Interpretation |
|---|---:|---|
| test | 720 | Model inputs available; includes controls and noisy measurements, not independent samples |
| intent | 2 | P2 forecast grid not realized; forecast diagnostic only, no menu or recovery credit |
| proxy | 597 | Launch identity or exposure not established, one-shot, or re-analysis; kept for audit |
| history | 24 | Selection baselines only; partial observations of the rejected cross-kernel intervention |
| repeat | 3 | V2 pick1 has the incumbent pin and name, with stagger disabled, not a selection change |
| filtered | 24 | No CV-qualified contrast or no qualifying clamp in the common selection frame |
| invalid | 8 | Six skipped-size checks and two failed validation pairs on gfx942; never credit as wins |
| control | 16 | Companion clamps and prepacked arms from separate packing-cost windows |

Reduction rules (`tools/codex_graph_evidence.py`, named functions):

* `r2_panel`: preserve all 168 paired USO and 168 policy estimates; the latter
  are repeats of clamp or identity, **not independent interventions**. In the
  different 23-cell column frame, `delta_pol` is the column edit, `delta_on`
  is another full clamp. Use only launch fields of the 168 configuration probes;
  the predicted percentage columns are never training inputs. One planned cell
  failed the source null filter (`data/uso_r2_colmode_summary_gfx1201.txt:1`).
  `earlier_clamps` reduces Q4's 87 retained repeats to 42 cells and keeps the
  29 first-round policy repeats as 19 pairs of contrasts. These do not establish
  the timed pin. E2's 111 rows are **not** 111 saturated launches. The one-shot
  selection check is separate; its 70 LLM groups are already in the fairpair.
* `stagger_trials`: compare arm medians of mean time after CV ≤ 20% (coefficient
  of variation), not minima; keep all labels from the E3 summary and invert
  SU-on/off by division. V1 and V1b have only 4/12 and 4/16 intact 4+4 panels;
  V1b has three mean/min sign conflicts. Both occurrences of K14336/N2048
  stay in one problem group. Task 3 and V2 each have seven qualifying clamp
  cells. Selection rows are the observed arms, not additional synthetic
  minima or guard wins (`bench/gfx1201/graph_edit_v2_report.py:main`).
* `mapping_trials`: geomean ratios per shape over the individual rep-cell
  summaries. Keep the wider SLOT frame consistently for heuristic/pin column
  timing, including noisy exclusions from STRICT; use the predeclared STRICT
  common frame for split comparisons (`notes/uso-column-mode.md:340,494,675`).
  The launch-argument table is a geometry join, not another timing run. The
  older `gsuB` arm is **not** an observed split (`notes/graph-delta.md:658`).
* `remap_trials`: on/off here mean **stagger** on/off, the reverse naming
  of USO. First panel: mean of paired block ratios and separate confirmations.
  Second panel: verify gate digest, take median of seven times per slot, mean
  of mirrored slots, median of paired ratios. Compute `vs_clamp_pct` paired,
  not from the marginal medians. `pack_us` is standalone GPU pack cost (sum
  of medians for AB); the packed-per-call edit is the **measured combined**
  operation, not that sum. Null failures remain visible in `detail`.
* `stream_trials`: P2 mean and floor are fractions, multiplied by 100; WS
  percentages already have the right units. Compare against the **incumbent**
  except SQ, where the denominator is the non-stealing dynamic queue Q.
  All twelve gfx950 hybrid requests executed StaticGrid, not stealing. Two
  gfx942 final grids differ from the frozen proposed grids (21, 27); record
  but do not substitute them (`notes/feature-enable.md:959,1019`). All 59
  timed P2 rows are present, not the 28 non-timings. The reviewer rate logs
  and WS slots are alternate views of measurements, not extra edit cells.

Noise is per cell if supplied. `median_abs_null` is measured A/A variation,
`source_guard` is the source's composite threshold, `duplicate_sd` the original
panel's on-pair scatter, `legacy_null_max` a **proxy** from three historical
null pairs (`bench/gfx1201/results/noise_floor_gfx1201.csv:2`), not fresh
per-cell noise. Blank means unknown and is never counted as a pass. There is
no single common confidence level. See `notes/uso-fp8-r2.md:132` and
`notes/codex-remap-r2.md:555` for why a guard band is not an error bar.

**08:31 validation follow-up.** The importer is a reproduction of one fixed
archive, not a generic reader for new experiments. A self-consistent gate
hash alone does not prove that the archive is unchanged. I reproduced the
19 negative CLI fixtures from `42f9804a338:tools/codex_review_intake_guard.py:faults,check`.
At `99d7b4a2e30` 13 still produced test rows and nine passed `--check`,
including stale panel identity with a recomputed gate and malformed P2
counts. `tools/codex_graph_evidence.py:snapshot_bytes` now hashes the exact
bytes before parsing, against 42 SHA-256 digests from `4c9fb1784e3` and
two later P3 plans from `8f4c2e40182`. Both modes now reject all 19 in an
isolated fixture with the revised importer; intact/restored controls pass.
Unregistered sources also fail. `tools/test_codex_graph_model.py:test_frozen_evidence`
checks all 44; line-ending changes count. No original input, eligibility,
prediction or score changed. A future panel needs its own explicit review.

## Independent delta graph [hypothesis, not a performance guarantee]

**Verdict: ranking is useful in restricted menus, but the graph does not yet
price a new fix reliably.** The strongest examples are the prepacked A strip
and a split queue on very few tiles. A real axis repair is a harder test than
turning on a useful stagger where neither axis was broken. The model misses
all four explicit-split recovery decisions and fails the combined rank and
magnitude test on every live-axis repair opportunity. No enable recommendation.

Reproduce from this directory:

```sh
python3 tools/codex_graph_evidence.py --check
python3 tools/codex_graph_model.py --check
python3 tools/codex_graph_model.py --explain strip-bench/gate128/strip
python3 tools/test_codex_graph_model.py
```

The implementation is `tools/codex_graph_model.py` (symbols below). `Regime`
in `tools/codex_graph_evidence.py` is the feature boundary. `trace` subtracts
two log-service vectors. A prediction in percentage points relative to the
reference is `100*expm1(alpha*Δpressure + Δreuse + Δlocality + Δtraffic +
Δcritical + Δtickets)`. Independent costs add **inside** a service term;
ratios of paths compose multiplicatively. There are no shape-name branches,
absolute-time inputs, lookup deltas or Origami calls. `EDITS`, `SUBSTITUTIONS`
and `propose` expose admissible edges before observing outcomes. The caller
must supply capabilities: measured layout support, a workspace-capable split,
or a generated static or dynamic worker grid. This does not synthesize new
code or predict the host grid. `graph/edits/codex-graph-recovery.json` records
edit paths and the joins for ingestion; `graph/codex/predictions.csv` contains
every priced case-held path vector, not just illustrative wins.

### RDNA path and constants

* `effective`, `span`: halve the stagger until it fits `floor(K/DepthU/GSU)`
  after shift, then cap by driver-axis tile count, minimum one start. Mapping
  0 drives M, 1 drives N. The USO clamp cuts this edge; an axis-only edit
  changes the driver. This models the studied dense TN launches, not the full
  legality predicate. Source: `../projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:declareStaggerParms`,
  `notes/graph-delta.md:92` and `notes/uso-column-mode.md:36`. Floating-point
  **order across tiles**, not randomness across runs, is the issue
  (`notes/su0-retune.md:284`). The separate extent-rule comparator uses the
  conservative 16-token threshold from `notes/uso-fp8-r2.md:62`, not a fit.
* `rdna_service`, `coincidence`: for each operand, take up to one CU's worth
  per CU of distinct free tiles (64 here). Count same-class **pairs**, not
  just distinct offsets. Class is `floor((byte_address mod 4096)/256)`.
  Addresses include the dense tile stride, selected driver's cyclic K start,
  panel gap and split offset. Scale coincidence by that operand's share of
  compulsory A+B+D bytes, `gcd(row_stride,4096)/4096` for row alignment, and
  inverse reuse count on the opposite tile axis. These are exposure proxies,
  **not** a claim about hashing or a measured channel period. The 4096/256
  scenario and CU count come from `notes/codex-remap.md:108`; actual geometry
  is unknown (`notes/graph-delta.md:133`). No WGM trace or synchronization is
  assumed known. Occupancy, below, means tile pressure, not VGPR residency.
* Reuse competes with spread. Charge up to one extra read of the opposite
  operand, scaled by `min(1,(starts-1)*shared_bytes/64MiB)` and divided by
  full or partial waves. This capacity scenario follows `notes/graph-delta.md:274`.
  The strip retains the 256-byte panel gaps but removes one exposed step of
  A service (two prefetch steps × half the peak 512-byte request). Charge one
  4096-byte boundary per shifted panel and padding for B. Derivation and
  limitations: `notes/codex-remap-r2.md:392`. Per-call packs cost one read and
  write of each moved operand. GSU charges `2*g*M*N*workspace_bytes` and adds
  `g` starts, spaced by DepthU if interleaved, by a chunk if coalesced
  (`notes/uso-column-mode.md:168,645`). Bytes are not cycles.

### CDNA path and constants

`stream_service`: `T` tiles, `I=ceil(K/DepthU)` iterations, `C` CUs. For
grid `G`, charge `ceil(G/C)*ceil(T*I/G)` input-panel services (whole-tile
queues instead use `ceil(T/min(C,G))*I`), plus `ceil(T/C)` output services.
Incumbent `G=T*effective_GSU`, **not** `T` for auto-split incumbents. The
target grid is a proposed input to the graph, taken from the frozen table or
queue plan, never the observed timing grid. With `s` parts, add `s+1`
partial-tile transfers for a helper/arrival path or `2*ceil(log2(s))` for
a tree, approximating a fractional boundary by two parts. These are critical
path scenarios, not bounds. They omit overlapped reductions, register changes,
host overhead and memory saturation. Data and prior derivations:
`notes/feature-enable.md:409,714`, `notes/codex-ws.md:76`.

For a dynamic queue only, add one 128-byte service per busiest-queue claim
and terminal probe, plus one terminal neighbour probe per worker for stealing
across eight XCDs (`notes/codex-ws.md:76`, `notes/param-graph.md:930`). No
assumed skew means no predicted benefit from stealing alone. Static hybrid
controls do not execute that path. Queue versus static and stealing versus
queue are different denominators. For **historical controls only**,
`historical_work` uses padded MAC volume on the critical wave after changing
tile or depth. This cannot isolate DepthU and is never a proposal.

## Back-test [derived from prior timings]

`calibrate`, `fit_fold`, `folds`: the only fitted scalar is a log-service
exposure `alpha` in [0,1]. Regress log-ratio minus the other terms on pressure
change through the origin, clipped to that interval. Only the R2 168 pinned
clamps may train it. Remove the held-out family/stratum **and all identical
(arch,M,N,K,batch)** from training, including other dtypes or pins. If nothing
remains, use the explicit zero-fit hypothesis `1/2` (one exposed service per
two prefetch stages, `notes/codex-remap.md:108`; not claimed for all kernels).
The scalar has no CDNA path. No learned shape thresholds. These are conditional
transfer tests, not independent draws. `tools/test_codex_graph_model.py:GraphTest`
perturbs the held-out problem labels and checks the fitted value is unchanged.

`metrics`, `spearman`: midrank correlation of signed deltas, blank for constant
vectors. Error is the median of `abs(log((100+pred)/(100+observed)))`, not
`log(abs(pred/observed))`. Noise fraction tests absolute percentage-point
error against known source floors only; a second column uses ±1 pp for all.
All 41 folds, coefficients, zero-fit and predict-zero controls are in
`graph/codex/folds.csv:1` (both models; 24 joint strata). Marginal strata
hold out `<1`, `[1,4)`, `≥4` tiles/CU, `≤16`, `17–64`, `>64` K iterations,
or N `<256`, `256–1023`, `≥1024` for RDNA; CDNA is not token-stratified.

| Family held | n / shapes | train | ρ | median abs log | in noise | ±1 pp | zero median abs log |
|---|---:|---:|---:|---:|---:|---:|---:|
| Removal | 330 / 57 | 0 | .663 | .0436 | 16.8% of 328 | 19.4% | .0217 |
| Extent policy | 168 / 42 | 0 | .677 | .0179 | 26.8% | 37.5% | .0041 |
| Mapping / column | 115 / 22 | 88 | .425 | .0565 | 29.7% of 111 | 24.3% | .0236 |
| Placement, including packing | 34 / 4 | 152 | .839 | .0162 | 38.5% of 26 | 35.3% | .0138 |
| Explicit split | 12 / 2 | 160 | .782 | .2301 | 16.7% | 8.3% | .3571 |
| Stream-K / WS (including intent) | 63 / 36 | 168 | .489 | .0940 | 27.0% | 14.3% | .0621 |
| Historical controls (including repeats) | 23 / 4 | 152 | −.505 | .1849 | 0% | 0% | .1391 |

Four historical bf16 picks lack complete alternative geometry in the input
tables. Do not invent DepthU or fold them into a same-kernel claim. The
constant-zero predictor **beats the median magnitude error on five of six
main families**. Higher rank correlation does not fix this. The remap fold
includes easy, very expensive packs; it is not a strip-only ranking result.

### Does a held-out menu point to the fix?

`menus`, `decisions`, `graph/codex/decisions.csv:1`: admit only available
arms, choose minimum predicted latency, prefer the earlier graph edge for a
tie (keep or clamp first). Optional activation can keep the incumbent;
mandatory uniformity compares against clamp. These are **closed menus**, not
discovery of an unseen operation. The removal fold replays menus with their
clamp label family withheld; it overlaps the other folds, so do not sum it.
An opportunity is >1 pp of observed headroom over that fallback, excluding
failed remap nulls. This is a scoring convention, not statistical significance.
`near` means ≤1 pp regret to best. `priced` also requires the chosen arm's
point within ±1 pp. `source` replaces the latter test by its recorded noise;
missing noise and synthetic keeps receive no credit. No confidence adjustment
for picking a minimum from noisy arms. Selection has no admissible menu.

| Held family | menus | opportunities | near | priced | source |
|---|---:|---:|---:|---:|---:|
| Removal | 131 | 87 | 72 | 26 | 32 |
| Extent policy | 168 | 27 | 25 | 25 | 25 |
| Mapping / column | 103 | 69 | 57 | 20 | 23 |
| Placement | 24 | 14 | 14 | 6 | 6 |
| Explicit split | 4 | 4 | 0 | 0 | 0 |
| Stream-K / WS | 45 | 11 | 9 | 1 | 1 |

* **Axis:** the mapping headline hides 38 identity opportunities and 21
  previously safe flips. On the ten real axis-risk opportunities, only four
  proposals are near best and **zero** are priced. In R2's five actual column
  repairs the model chooses clamp over column each time, missing the 2048-token
  comparison. None of those five column edits beats the shipped time
  (`data/uso_r2_colmode_cells_gfx1201.csv`, `notes/uso-fp8-r2.md:359`). In the
  extent-rule panel 140/168 actions repeat clamp; the 25 priced bypasses are
  identity launches at 16 tokens, not 25 new kernel optimizations.
* **Physical placement:** `strip-bench/gate128/strip` is first, predicted
  −0.901%, observed **+0.303%**, a sign miss and 1.204 pp error. At down128
  first again, −1.705% versus −10.671%. All three null-qualified strip
  winners rank first, none within ±1 pp of the point prediction. Q128 fails
  the null. For every per-call strip pack, the graph chooses clamp; measured
  combined cost is +60.59% to +185.30% vs stagger-on, not parity
  (`notes/codex-remap-r2.md:555,652`).
* **Split:** the graph prices traffic but underprices camping, so it always
  chooses clamp even though GSU4 recovered time on both problems in both
  runs; even GSU4 is slower than stagger-on (`notes/uso-column-mode.md:523,675`).
* **Work assignment:** queue rather than stealing wins on WS cell 12,
  predicted −50%, observed −40.14% vs DP. Incremental stealing predicted
  +2.20%, observed +3.85%. No resolved stealing win on the four cells
  (`data/codex_ws_measured.csv:2`). Among the static menus the model would
  wrongly activate eight gfx942 edits costing >1 pp, including 14 and 19 at
  +30.05% and +32.46%. Cell 6's effective GSU7 matters: predicted −19.80%,
  observed −6.91% (`graph/codex/predictions.csv`, keys `p2-gfx942/*/sk3`).

### Prior baselines

The +.475 Spearman and .95 log error (~2.6×) reported in
`notes/graph-edit-procedure.md:164` concern **other kernels**, not our
within-incumbent edits, and are not a target beaten by the above numbers.
Replaying `tools/graph_edit.py:load_pool,predict_us` on the SHA-256-checked
7,800 archived times gives **+.759769** (pooled absolute time), **+.510441**
(pooled candidate/first-record ratio), and +.414771 / +.453348 (mean / median
of ten within-entry correlations). I reproduce the median log-ratio error
.945691 (2.5746×), **not** +.475 under these definitions. This agrees with the
independent baseline audit (`123d595d7f3:tools/codex_review_baselines.py:historical`).
No candidate was launched, selected or used in training:

```sh
python3 tools/codex_graph_checks.py --check --legacy-pool ~/pt-data/su0-retune/task3/candidates.csv
```

The 3/5 in `notes/graph-edit-procedure.md:417` is qualitative. Directly from
`graph/codex/measurements.csv` (`graph_edit_v1` rows), the low-occupancy median
is +27.257%, **inside** +15±14 despite the original prose; only three of six
individual means are inside. V1b refutes a blanket long-K win. One cannot
reinterpret that scorecard as five independent held-out estimates.

### Sensitivity to controls and repeated edit arms [post-design audit]

`tools/codex_graph_checks.py:subsets` verifies unchanged case predictions and
rescores 19 overlapping views (`graph/codex/sensitivity.csv:2`; omit the
pool argument for a fully in-tree check). These are diagnostics, not new folds.

* All 33 in-noise mapping predictions are **identities** (33/50). Live
  repairs: 0/36 with known noise, 0/38 within 1 pp; ρ .297, median absolute
  log error .307 versus .063 for zero. There are 38 measured contrasts,
  not 38 distinct opportunities to beat clamp in the decision test.
* Dropping per-call conversions reduces remap ρ from .839 to .437 (22
  cells); the four strip-only points give .400, none priced within noise.
  All 12 per-call edits miss ±1 pp despite ρ .902. The graph distinguishes
  the cost of moving A from B much better than it prices either.
* Counting `b8rt` again weights two expensive split cells twice. Omitting
  that runtime repeat changes median log error from .230 to .057 without
  improving the 0/4 decisions. `b8rt` and `b8` use the same path, not two
  different recoveries (`notes/uso-column-mode.md:638`).
* Restricting P2 `sk3` to the 37 verified grid matches raises ρ only from
  .407 to .437. This retrospective check must not replace the proposed-grid
  evaluation. Four stealing increments give ρ .8 but median log error .0136,
  worse than zero (.0087). A rank from four cells is fragile.

**06:51 review correction.** I verified the matching names, launch pins and
disabled stagger at `graph/codex/measurements.csv:383,387,391,411` against
the raw V2 rows. `tools/codex_graph_evidence.py:stagger_trials` labels all
four repeat clamps (one filtered). The 20 priced genuine changes alone give
ρ **−.712**, log error .199, 0/20 within noise. For P2 21 and 27, keep the
original forecast errors (301→451, 267→400) but exclude both from matching
and all recovery patterns. Across 61 path-matched stream contrasts, ρ .505,
log error .0845, 27.9% within guard (`graph/codex/sensitivity.csv:19,20`).
The frozen 41-fold forecast ledger is unchanged. Of the original 477 menus
475 remain; neither exclusion had an improvement opportunity.

## Recovery graph and independence boundary

Design SHA `1106cdc70c9fc6f8b1489b00b243e019bda6083a` precedes the first
peer fetch, as recorded at `60001bb743a`. `graph/codex/schema.md` documents
the subsequent visualization projection and mapping; no change to the frozen
predictions, folds or decisions. `tools/codex_graph_evidence.py:r2_panel`
now also retains the R2 `pol_vs_match` contrast where `pol=1` (vs clamp).
It is **not** vs clamp when `pol=0` (`tools/uso_r2_analyze.py:cell_stats`).

These are matched fallback effects, not the vs-shipped numbers above. From
`graph/edits/codex-graph-recovery.json:patterns`, medians in percent, including
null failures as diagnostics. Negative means the compensation is faster:

| Edit (pattern `compensation_edit_id`) | Fallback | n | Predicted | Observed normalized | Observed paired |
|---|---|---:|---:|---:|---:|
| `cx.column.axis-repair` | clamp | 11 | +3.64 | +0.50 | +0.65 |
| `cx.column.previously-safe-flip` | clamp | 17 | −20.43 | −31.84 | −31.84 |
| `cx.strip.strip` | clamp | 4 | −14.36 | −32.08 | −31.76 |
| `cx.strip+withA.strip+withA` | clamp | 4 | +141.52 | +88.05 | +88.35 |
| `cx.b4.b4` | clamp | 4 | +6.77 | −24.48 | −24.48 |
| `cx.steal_increment.steal_increment` | queue | 4 | +0.97 | +0.87 | — |

The sign reversal for `b4` is a failure of the mechanism model, not an
argument for a learned exception. Prepacked strip recovers time relative to
clamp; that is not by itself evidence of parity with stagger-on. A measured
queue win cannot validate the neighbour-probe edge.

**07:51 projection correction.** Confirmed the missing display dependencies
and sign counterexample from `ffe2c425bc1:tools/codex_review_dependencies.py:sensitivity,sign`.
In a synthetic TN f16 64×16×1016 case, tile 16×16×8, shift 4, GSU1, SU4,
the A tile stride is −256 mod 4096. The added 256 bytes per panel or live
map0 step cancels that stride: classes 0,15,14,13 collapse to all zero.
`rdna_service` **increases** pressure from zero to .003086; this is a
model counterexample, not a shipped GPU timing. `tools/codex_graph_schema.py:EDGES,links`
now gives conditional signs and exposes grid, volume, width and other
dependencies (definition revision 2). `tools/test_codex_graph_model.py:test_regime_paths_and_conditional_sign`
checks reachability from the problem and tile inputs and the sign witness.
These are metadata repairs; prices, folds, rankings and measurements did not change.

## Transfer to another acquisition: phase 3 [post-design replay]

`tools/codex_graph_p3.py:predict,transfer` applies the frozen CDNA terms to
`772a96a6b38:data/feature_enable_p3_frozen_gfx{942,950}.csv` before joining
the measured results at that same revision. This is a **retrospective** test:
the source timings predate this design. Of 21 problem keys, 20 already appear
in the primary CDNA studies. Keep this distinct from both the main folds and
any later revision of phase 3. `git fetch origin pt/feature-enable-p3` then
`python3 tools/codex_graph_p3.py --check` reproduces the table.

The graph prices each action with **its own planned grid**. 23 menus ×
(static, queue, stealing vs incumbent; stealing vs queue) = 92 contrasts
(`graph/codex/p3-replay.csv:2`, `source` and `geometry` per row). There is
no timing for gfx942:20 at this revision. Gfx942:3 queue/stealing use 912
workers, not 304: three rows are `intent` only. Guard thresholds are the
source `guard_floor` or `ws_vs_q_floor`, not measurement uncertainties
(`772a96a6b38:tools/feature_enable_p2.py:1327,1362`).

| Forecast, including intent | ρ | median abs log | within guard | within 1 pp |
|---|---:|---:|---:|---:|
| Static vs incumbent | .577 | .1026 | 9/23 | 6/23 |
| Queue vs incumbent | .550 | .0736 | 6/23 | 4/23 |
| Stealing vs incumbent | .598 | .0834 | 8/23 | 5/23 |
| Stealing vs queue | .690 | .0092 | 18/23 | 12/23 |

The graph proposes static in 12 menus, keep in 11, and finds all **six**
guarded static wins. Only gfx942:11 of the six is priced inside its guard,
none within 1 pp. The other six proposals fail the enable gate; two are
large losses (gfx942:14 −48.70% predicted, +29.32% measured; gfx942:19
−49.17%, +34.15%). The graph does not predict a stealing increment win;
the source guard shows none. This is evidence for a proposal filter, not
automatic activation or six new independent wins.

## Product handoff cross-check [verified snapshot, 2026-12-16 06:55 PST]

I checked the fork's `refs/heads/pt/handoff-*`, the product diff and the
`polymorphic-tensile/handoff/` trees. A research branch containing a fix is
not by itself a review series. These are inventory findings, not requests to
deploy. The individual feature owners maintain the patches.

| Change | Evidence and missing items at this snapshot |
|---|---|
| Panel/strip | `pt/codex-remap` `76159d3f6b3`, `pt/codex-remap-r2` `56dfaf60901`: scratch tooling (`tools/codex_remap/strips.py`, `notes/codex-remap.md:312`, `notes/codex-remap-r2.md:481,506`). Not a shipping layout tag, packer and guarded dispatcher; no standalone series or handoff note found. |
| Column mode and reset | `pt/uso-column-mode` `6d9973db11a` includes the implementation `2f5fb23f55e` and follow-ups including `6cc68261afc` (`notes/uso-column-mode.md:757,819`). No separate handoff series/note found. Reset restores a descriptor mode; count as correctness/closure, not a new performance sample. |
| Queue and swizzle | `pt/codex-ws` `5b6c9dda049` is an experiment, not default dispatch (`notes/codex-ws.md:145`). `pt/feature-enable-p3` `772a96a6b38` includes `7b38f497b2a` (`Components/GSU.py:GSUOff.graIncrements`, `Components/StreamK.py:StreamK._preShuffleRows` under `../projects/hipblaslt/tensilelite/tensilelite/`). Origin **and** advancement must agree. No separate handoff series/note found. No demonstrated stealing speedup. |
| Global start-count rule | `pt/uso-col-parity` `46c50f5723a:graph/patterns/uso2-keep-start-count.json:trigger,compensation,handoff` is a proposed rule, distinct from the narrow alternative below. Do not mark a planned branch as delivered. |
| Narrow two-tile cap | `pt/handoff-col-band-cap` has implementation `c2208e89851`, tests `63e38335903` and docs `6a55be3ebd7:handoff/col-band-cap.md:1`. Relative to `565a7044fb6` the series changes only `ContractionSolution.cpp`, `ContractionSolutionCoverage_test.cpp` and the handoff note. Requires column mode. It reports +672 host text bytes, no packing, API cost **unmeasured**, and timing by packet replay, not timing via the new host. |

Independent check of the cap: median of seven event times per SLOT, mean
of both mirrors per arm, median of 24 block ratios, physical C = cap **F**.
From `6a55be3ebd7:data/codex_col_square_gfx1201_controls.json:4,316,628,940`
I get biggate512 +0.033754%, bigq512 −1.296563%, gate512 −1.479955%,
q512 −1.091784% vs native A. The last has null SD 1.058341 pp; it is not
one of the three qualified handoff shapes. Compare
`6a55be3ebd7:graph/patterns/col-band-cap.json:measured_recovery`. The
uncapped mode and F were timed in **different panels**; the positive-faster
historical difference in percentage points is neither a paired F/C ratio
nor a second optimization to add to the global start-count rule.

The same cost distinction matters on gate128: prepacked strip is +0.303%
in the primary panel; the separate conversion window gives +0.415% prepacked,
390.67 µs for the device pack, **+185.30%** for packing every call. The
estimated **309** device reuses are to clear **1.01× stagger-on**, not to
beat stagger-on. There is no finite strict break-even in that cost window
(`notes/codex-remap-r2.md:652,669,681`).

**07:17 update.** The broader rule now has its own handoff:
`pt/handoff-uso2-start-count` = `29e8fa4d23b` (host), `f827c2749b4` (test),
`04d290f4e5b:handoff/uso2-start-count.md:16` (dependencies and evidence).
I reproduced all 20 COL/OFF and E1/OFF medians by grouping
`07e43a36c33:data/uso_col_parity_inproc_runs_gfx1201.csv:2` on `(cell,lib)`
and reducing `x_vs_off_pct` over nine processes. Seven launch words change.
On 10555 70B gate/up +11.543% falls to −0.227%, but on 10614 kv512 −2.848%
becomes −1.852%, **giving back** 0.996 pp. On 10132 kv8192 the word is
unchanged and +5.619% remains (`07e43a36c33:data/uso_col_parity_inproc_summary_gfx1201.csv:6,8,11`).
Do not stack these results with the other cap or treat the unchanged controls
as new mechanisms. Both handoffs depend on column-only USO, not both-axis USO.

**07:32 update.** `pt/handoff-cell38-dtv-swizzle` now has the fix
`b8c7d338a7a`, tests `4d058dfd748` and
`387f4c285c2:handoff/feature-enable-p3-cell38-dtv-swizzle.md:1`. The two
component files match the research change at `7b38f497b2a` by `git diff`.
This closes the origin and advance for classic swizzle; it **does not**
deliver a queue/stealing enable. The post-fix static/queue/steal vs incumbent
estimates +1.69/+0.19/+0.39% match `graph/codex/p3-replay.csv:42`. Invalid
pre-fix results are not performance baselines. The handoff reports norm, not
bitwise, validation; I did not rerun its tests. Updated start-count docs
(`4280dfdf3f8:handoff/uso2-start-count.md:88`) now distinguish within
tolerance from equivalence and scope the speedups to individual shapes.
`feaa51fa563:handoff/feature-enable-p3-work-stealing.md:5` is a negative
handoff: the incumbent edit needs a logic change, not a library-code patch;
the absence of an enabling series is intentional. No incremental win.

### Can the independent graph price the later start-count fix?

**Retrospective falsification, no fit.** Given the externally proposed E1
edit, `tools/codex_graph_cap.py:forecast` first rewires the column driver,
then sets StaggerU to the next power of two covering the native start count
if that count is ≥2 and the cap lowers actual column starts. It reuses the
original `rdna_service` unchanged. `replay` binds all ten launch geometries
to prior pin metadata, checks the 30 words and, separately, `ratios`
reconstructs the three contrasts and tolerance from 180 process estimates
at `dd1c03e7ec3:data/uso_col_parity_inproc_runs_gfx1201.csv:2` (rounding
tolerance .002 pp). E1/COL is the median of all 9×9 ratios of X/OFF, **not**
the ratio of marginal medians. Do not treat these as 81 independent runs.

`graph/edits/codex-graph-cap.json:cells` records seven changed words and
three same-word controls. On the seven, the unfitted E1/COL model gets
**3/7 signs, 0/7 prices within tolerance**, ρ −.964, median absolute log
.0363. It proposes the cap on the three fp8 cells and 10614; it misses all
three 10555 wins. This is not a basis for rejecting the measured host fix.

**Why fitting cannot repair it.** The incremental path is affine in α in log
space. Its monotone exponential has extrema at α=0 and α=1; no search is
needed. For **six of seven** changes even this entire range misses ranks
2–8 of nine rep-matched E1/COL ratios (`dd1c03e7ec3:data/uso_col_parity_inproc_intervals_gfx1201.csv:2`).
For 10555 70B gate/up the envelope is [−0.206,+22.584]% vs [−11.214,−8.059]%:
the collision term can only charge the cap, and eliminating all of it saves
almost nothing. For 10614 the predicted range [−20.896,−8.681]% misses
[−0.287,+6.551]%; the latter spans zero, so do not infer a resolved loss.
**Hypothesis:** the missing edge concerns timing and reuse across the two
tile axes, not a larger universal collision coefficient. A corrected path
must at least distinguish the same 10555 launch rule on gate/up and Q.

**07:49 reader correction.** `38420f3d26b:tools/codex_review_cap.py:challenge`
identified five malformed inputs that escaped the earlier `--check`, not
errors in the committed measurements. `tools/codex_graph_cap.py:validate_case,ratios,path_nodes`
now require only gate128 to be heuristic, nine processes and ranks 2–8,
positive finite clocks, and the actual driver and mask definitions. I
repeated the 14 corruptions in a temporary copy: all rejected, intact input
accepted. `tools/test_codex_graph_model.py:test_cap_input_contract` covers
the five escapes. The graph record and interval verdicts are unchanged.

## Adversarial review: first graph-core commit

**Scope.** Snapshot `a5dd3377f7b` (committed branch object, inspected via
`git show` after the remote fetch; not the final model). I appended a dated
“Codex graph review” at 07:06 PST to the peer's steering file, verifying the
old byte prefix was intact. All peer file and measurement IDs here refer to
this snapshot. These observations distinguish reproducible arithmetic from
valid interpretation, not intent or the final disposition of corrections.

**Independent replay.** `python3 tools/codex_graph_audit.py --check` uses Git
objects, not the peer reducer. `graph/codex/core-replay.csv:2` reproduces **857
of 857** latency deltas within 0.00051 pp (three-decimal rounding). This checks
cited rows, not data that were never saved. For R2 and E2 it reads the
committed summaries. For the 30 C/A, R/C and R/A imports it reduces the raw
mirrored slots at `c6ed3a616b3:data/codex_col_ring_gfx1201*.json:cells`,
not the formatted note percentages. Noise comparisons are only on rows
where the source supplies them. Flags overlap; some mark correctly tagged
controls, not errors. E3's 23 add-stagger deltas are valid **in their stated
direction**; invert the ratio for a removal-only comparison. R2 COL uses
`delta_pol` correctly. No arithmetic sign error found in the source replay.

**Corrections sent.**

* **Opposite split starts.** At `tools/graph_core.py:_split_offsets_k,split_phases,mechanism_state`,
  GSUC=0 and 1 are reversed, and the helper passes `1` instead of `bpe`.
  `../projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:436`
  branches to the accumulated offset when GSUC=1. With f16 DU64 g4, K14336
  or 18944, period 4096 and granule 256, the expected class counts are **2,4**
  (interleaved then contiguous); observed peer state **4,2**, helper **4,1**.
  Use one offset helper, including quotient and remainder for uneven splits.
* **A erased by B.** `tools/graph_core.py:apply_edit,mechanism_state` write
  both pitches to `layoutA`. For m0367 gate128, prior predictions are +30.22%
  for clamp, +0.27% for A, **+30.22% for A+B**: the latter overwrites A and
  becomes natural layout. Use distinct fields. `tools/graph_core_ingest.py:src_remap_blocks`
  reads only `bench`, not 12 observed combined conversions; q128 null failures
  affect m0371–373 and m0383–385. `src_remap_r1` pools 96- and 384-launch
  rounds (four affected references); never impute a missing clamp in a
  confirmation. The graph must price the actual layout contract.
* **Coverage.** `src_graph_delta` drops 8/15 heuristic shapes, 24 contrasts
  (`bench/gfx1201/results/graph_delta_ab_summary_gfx1201.csv:2,12,31`).
  The alternative `uso_col_args_heur` base join is a proxy, not proof of the
  original timing packet. Retain coverage or label missing geometry.
  `src_uso_col` uses STRICT when available but reverts to all retained slots
  on ten zero-STRICT rows. Compare fixed frames. `src_graph_edit_v2` calls
  m0800/804/807/826 substitutions although the pin and symbol do not change.
  `src_ws` should validate JSON structures, not evaluate a string as code.
* **Wrong byte regimes.** Comparing both operand widths to the typed frozen
  rows (`tools/codex_graph_evidence.py:stream_regime`) gives 20 P2 and 6 WS
  mismatches. Eleven P2 rows have workspace width other than 4; e.g. m0389/390
  are double-complex, not f32. `tools/graph_core_ingest.py:src_streamk,src_ws`
  infer dtype from names or hard-code fp8. In `src_e2`, 13 I8II and 2 D
  inputs become half. Use typed fields, not a guessed fallback. Keep the
  eight invalid/unvalidated P2 rows out of scoring and the two grid changes
  out of recovery. The initial static model does reproduce all 59 **planned**
  grids, not necessarily the realized ones.
* **Measured anchor vs structure.** With peer priors, construct each base by
  applying `base_edit` to `tools/graph_core_ingest.py:row_cell`, then compare
  `tools/graph_core.py:predict` with and without `base_us`. All 12 option-B
  prices change (m0339 +20.369% → +18.820%). This is a measured covariate,
  not the edit label itself. Exclude it from structure-only evaluation or
  report a separate anchored arm. `Sink.add:cell_key` includes dtype and pin
  but not batch; purging only this key cannot ensure disjoint problems.
* **Proposal semantics.** `tools/graph_core.py:compensate` reports zero
  recovery whenever trigger price is zero even if compensation is nonzero.
  Include keep/clamp, apply requirement and capability gates before ranking,
  and distinguish percentage points from ratios. `streamk_delta,predict`
  return identical queue and stealing prices on all four WS cells at prior
  settings (increment 0). That is not evidence for a priced stealing path.
  A held-out label is not an unseen compensation: candidates are already
  named in `candidate_compensations`. Test lookup and price separately.

The matched phase-3 S/Q subset is 22 rows after grid filtering (ρ .699,
median absolute log .01057, no guarded incremental win). This agrees with
the separate check at `c2de506536f:tools/codex_review_graphp3.py`.

### Closure probes sent at 07:12 PST

On the same initial peer revision I ran these additional CPU counterexamples,
then appended a second dated review without changing the earlier text:

* **Is the supplied graph causal?** Start from
  `tools/graph_core.py:Graph(with_v1=False)` and predict `add_node(USO,mode=1)`
  for gate128 (f16 gfx1201 M14336 N128 K4096 MT64×128 DU64 SU32 shift1 map0).
  Clearing `edges`, `v2['edges']`, `out` and `inn` leaves the entire returned
  prediction unchanged (+30.221%, SU0). `apply_edit` reads the module-level
  list, not the supplied graph. Compiled rules can be useful, but changing
  the exported graph is not then sufficient to edit an optimization. The
  independent JSON is explicitly a projection too.
* **Contradictory states.** `apply_edit` with `TPS=DP,GSU=7` and
  `add_node(WorkQueueStealing)` leaves `TPS=DP,GSU=7,WA=queue,WQS=1` because
  `setdefault` does not replace DP. Force Stream-K and its clamps or refuse.
  With `add_node(StreamK)`, `streamk_delta` loses GSU7 unless `GSU_inc` is
  redundantly supplied. Capture the reference before clamping.
* **Fallback and refusal.** At gate128 with `prepacked=False`, `compensate`
  returned a +66.81% g4 option first even though clamp is +30.22%. With SU0
  the same split is +28.10% but recovery is reported as zero. Unknown
  requirements pass `requirement_ok`. Fail closed and retain the trigger.
  `GATE_STREAMK` is conservative, **not** the actual launch rule: see
  `../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:uniformSummationOrderLaunchObstacle`
  for conditional checks of grid, reduction and resolved accumulation, SK-only
  packed/MX obstacles and the separate handwritten clauses.

### Matched comparison protocol

Before reading the peer's calibration results: compare priced interventions on
common acquisition, reference, geometry and edit. Exclude invalid, intent,
unpriced, selection and failed-null arms from **matched recovery**; retain
their coverage separately. For direct numeric comparisons require matching
reduction and cited sample set to rounding, not just the same pin and M/N/K.
Do not compare pooled ρ from incompatible populations. Separate priors from
fitted forecasts, identity from genuine repairs, and static, queue and stealing
increments. Test whether problem geometry crosses fit boundaries, whether the
held-out result uses measured anchors or post hoc prices, and whether a
nominal winner is actually admissible and competitive with the fallback.

### First matched results: priors only, no anchor

`python3 tools/codex_graph_compare.py --check` loads the three pinned CPU
modules at `a5dd3377f7b` in a temporary directory. `matches` joins by exact
source rows and treatment, checks geometry and reference, excludes failed
remap nulls, and restricts median-vs-geomean comparisons to single repeats.
`compare` drops `base_us`, requests `load_constants(None)` and uses the
independent zero-fit path, not `alpha` fitted on a sibling panel. Of 334
aligned contrasts, 24 differ on input or workspace widths. The remaining
310 are **input-width matched**, not all-byte matched: another 22 differ on
D, including three queue-grid mismatches (see 07:38 correction below).
All panels are recoverable from `graph/codex/paired-priors.csv:2`. Below
are those with ≥10 input-width matched prices.

| Paired panel | n | Independent ρ / median abs log / within 1 pp | Initial core ρ / median abs log / within 1 pp |
|---|---:|---:|---:|
| R2 removal | 168 | .739 / .0418 / 21% | .677 / .0304 / 32% |
| R2 COL clamp | 23 | .549 / .0292 / 43% | .296 / .0316 / 39% |
| R2 COL mapping | 23 | .672 / .0651 / 30% | .844 / .0265 / 30% |
| V1/V1b/V2 incumbent clamp | 35 | .771 / .0256 / 14% | .791 / .0311 / 37% |
| Prepacked, null-qualified | 12 | .640 / .0061 / 58% | −.171 / .0111 / 50% |
| Static SK3 (diagnostic: D widths mixed) | 25 | .206 / .0727 / 24% | .300 / .0645 / 24% |

**Decisions.** Both priors prefer the column mapping in all 11 previously
safe R2 flips. In all five genuine repairs, the core prior prefers column;
the independent prior prefers clamp. Only kv2048 actually favors column
over clamp, +8.272% vs +12.394% relative to native. Core gets the choice
but predicts +0.141%, not parity-quality pricing. On all three qualified
strip menus the initial peer predicts **exact ties** between panel and strip.
That tie is not evidence the graph identified the strip. For down128 both
are priced +0.407%, measured −1.555% and −10.671%. The independent model
separates them but badly underprices the latter gain. These comparisons
do not measure the effect of later calibration or corrections.

**07:21 follow-up.** Rechecked the reviewer's anchor observation using
`tools/codex_graph_audit.py:col_ring`. All ten R/C `base_us` values in the
first snapshot match median **A** slots, not the C denominator. This does
not change the copied R/C sign or value. The imported median absolute N/A
contrast also differs from the source SD qualification. The first audit's
`fixed-floor` flag covers 218 historical 0.7% assignments and 111 E2 4.35%
assignments (`tools/graph_core_ingest.py:src_e2,src_graph_edit_v1,src_graph_edit_v2,src_e3,src_fairpair`).
These are not 329 independent measured A/A floors. The same limitation
applies to our `legacy_null_max` proxy; prefer the common ±1 pp sensitivity
when comparing panels with different noise definitions.

### First published evaluation: `a5287ab0774` [CPU replay, supersedable]

`python3 tools/codex_graph_eval_audit.py --check` reconstructs **all 24**
published model and zero scores and 5 × 857 forecast fields to output
precision, not the optimizer trajectory. `review` uses the frozen fold
constants and three reviewed CPU modules, not the peer evaluator. No new
timings. This is a check of that revision, not a verdict on later changes.

* **What was held out?** `tools/graph_core_eval.py:main,fit,prepare` leave
  out case labels, not acquisitions. In-sample 857 rows → 855 scored →
  813 actually fitted (two FAIL, 20 ring and 22 selection excluded from
  fitting, **six unvalidated retained**). Across nine LOCO folds **257/855**
  test estimates share at least one cited physical line with a retained
  training row, **383** share typed geometry, **453** share problem geometry
  ignoring dtype and pin (`graph/codex/core-fold-audit.csv:3`, `identities`).
  Includes all 20 layout, 12 split and 109 column test problems; source-line
  matches are 20/12/99. A shared line can contain different arms; this is
  dependence, not evidence of direct target copying. Even disjoint lines
  do not suffice: Q/A × S/Q gives S/A as ratios in each WS triad (m0445–456),
  split across Stream-K and stealing. Token and K bands have no problem
  overlap. Two ρ folds share 15 and 9 problems across dtypes; memory balance
  is not grid occupancy. Purge **train**, not difficult test cells.
* **Prices vs anchors.** Removing held-out `base_us` from inputs to
  `tools/graph_core.py:log_cost,streamk_from_structure`, keeping constants
  fixed, changes 49 LOCO prices (12 split, 33 Stream-K, 4 S/A). Stream-K
  ρ/median absolute log shifts .474/.0501 → .391/.0664, vs zero .0621.
  This is an ablation, **not** a clean refit: `PRIOR_CONSTANTS.t_fixed_us`
  uses the same P2 cells m0423–426. A/B anchors can be useful operationally
  but are not a structure-only graph. The B-erases-A bug is corrected in
  `apply_edit` here; the split offsets are still reversed in `mechanism_state`.
* **Guard check.** `graph/codex/core-stream-audit.csv:2` retains all 61
  LOCO contrasts × three variants. Of 53 after excluding the six unchecked
  and two misgrids, the reported guard (`success_streamk`: forecast less
  than −max(1,3×floor) pp) enables 16, including 11 of 12 measured gains
  and **five resolved losses**. These are arm counts, not distinct shapes:
  m0394/396/397 and m0443/444; the latter two are siblings. Without the base
  the same guard finds 2 gains and the same 5 losses. With a fixed −1 pp
  decision threshold both find 11 and harm 5. With both base and fixed
  latency removed the median absolute log error rises to .1031 from .0534
  anchored. Eligibility here is only validation and grid, not byte correctness.
* **Calibration caution.** `graph/eval/folds.json:1` vs
  `tools/graph_core_eval.py:BOUNDS`: within 10⁻⁵ of the bound range, I0 hits
  the upper limit in 18/23 held-out fits, launch cost the lower in 19/19
  active fits. This suggests weak identification, not proof of overfitting
  or zero launch latency. `metrics` calls max(1 pp, 3×floor) “within_noise”:
  layout **70%** there vs **10%** within one recorded floor. Floors can be
  proxies. `legacy_pred` returns early on ring; all 20 legacy prices are
  zero, not the frozen tag forecasts (`graph/eval/predictions.csv:830`).

**Recovery audit sent at 07:28 PST.** In that revision's
`tools/graph_core_eval.py:success_layout` and `graph/eval/success.json:layout_remap`,
all four StripA/PanelPitchA prices tie exactly. The nominal 3/4 top hits
depend on iteration order; `pattern_top` is null in all four. Exclude q128
for null failure. Among the other three, prices pass ±1 pp on gate128/512
but not down128 (+0.767 vs −10.671); none identifies a unique strip winner.
`measured_by_cell` overwrites older acquisitions. `success_optb` combines
m0348/349 with m0340/341 and m0351/352 with m0345/346 (four menus become two,
runtime g8 and g4c omitted). `success_column` overwrites KV m0282/284 with
m0298/300 and pairs m0855 ring with unrelated m0055. Strip is not in the
measured column menu yet wins 45/52 open proposals and gets one hit by the
clamp shortcut. `success_kernel` uses measurement as a tie-breaker (latent:
no tied minima here). Require same run, fallback and cost; distinguish an
unmeasured proposal from an incorrect measured choice.

**Paired calibration protocol, before running it.** Keep the identical-source
intersection defined above. Combine all static/queue/stealing arms in one
family. Hold out the complete family and purge problem siblings before any
fit, with no measured `base_us` on either side. Report the zero baseline,
one-floor and fixed 1 pp sensitivity on the same outcomes. Distinguish a
peer prior derived from the held family from a cold structural variant. This
is a retrospective stress test of a known model, not blind feature discovery.

### Purged head-to-head at `a5287ab0774` [CPU refit]

`python3 tools/codex_graph_purged.py --check` replays
`graph/codex/paired-coefficients.json:1`. To also verify the fits here:
`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 tools/codex_graph_purged.py --refit --check`
(NumPy 1.26.4, SciPy 1.17.1; optimizer last digits may vary elsewhere).
`panels,split,fit_peer` use the same 310 input-matched contrasts as the prior comparison,
now with the peer's revised model. Hash the training table after stripping
`base_us` and replacing outcomes and noise with the common reduction. Call
the pinned peer's `tools/graph_core_eval.py:fit` only on the purged rows;
the independent model still fits only R2 clamps in those rows. The common
pool sizes in table order are 37/178/270/273; one family's training data may
be entirely irrelevant to its mechanisms. For example the removal fold
has **no** RDNA training left. Four active families, no matched split panel.

`graph/codex/paired-folds.csv:2`: ρ / median absolute log / within one
recorded floor. Zero has undefined rank. Counts are contrasts / problems.

| Held family | n | Independent | Core (no base) | Zero log / floor |
|---|---:|---:|---:|---:|
| Removal | 234 / 50 | .736 / .0377 / 16% | .654 / .0238 / 26% | .0155 / 31% |
| Column | 27 / 16 | .575 / .0436 / 22% | .798 / .0269 / 22% | .0225 / 22% |
| Prepacked remap | 12 / 3 | .640 / .0060 / 42% | −.473 / .0079 / 0% | .0080 / 8% |
| Stream + WS (diagnostic: mixed D/grid) | 37 / 24 | .287 / .0621 / 30% | .259 / .0519 / 32% | .0551 / 35% |

Removing the 5.5 μs P2-derived fixed latency as well gives .264 / .0664 /
30% for core Stream + WS; the small median advantage over zero disappears.
Zero beats both on removal and column magnitude. The remap advantage is on
only **three** problems; widths, acquisitions and reduction constraints make
this a subset comparison, not a correction factor for the whole library.

**Held-out proposals.** In `graph/codex/paired-choices.csv:2`, `decisions`
prices all candidates including the fallback with the same fold constants.
A hit requires >1 pp available, a **unique** non-fallback choice within
1 pp of best, and a price within one recorded floor (also ±1 pp separately).
Retain tied minima and alternatives in `top` without granting unique credit.
This checks prices on a closed menu; it does not test catalog discovery.

* Column: both get five floor hits, all identities. Of the seven true axis
  repairs, only f16 kv2048 offers >1 pp. Core chooses column but prices
  +0.047% vs +8.272%; independent sticks with clamp.
* Remap: independent gets two floor hits on the panel/pitch menus, and
  selects strip on all three strip menus but **none** within ±1 pp. Core
  ties panel with pitch or strip on **all six**. No unique strip recovery
  meets both the choice and price test. The removal fold reproduces the
  five identity and two panel hits for independent, five identities for core.
* Stream + WS, input-width frame only: one independent hit out of four >1 pp opportunities in 29
  menus (gfx942 cell 42, auto-GSU2 → SK3, −3.636% vs −4.11%;
  `data/feature_enable_p2_measured_gfx942.csv:42`). This is **not a matched
  cross-model hit** because D widths disagree. Core has none. Both
  propose SK3 with >1 pp expected gain on gfx942 14/16/19 yet see losses
  +30.05/+4.62/+32.46%. Neither model supports automatic enablement.

**07:38 correction, requested in review.** Reproduced
the width/grid finding in `56024f65f39:tools/codex_review_paired.py:regimes`
independently. `tools/codex_graph_purged.py:stream_regimes` checks all 61
path-matched stream rows. At `a5287ab0774:tools/graph_core_ingest.py:row_cell`
and `tools/graph_core.py:regime,streamk_structure`, 22/37 input-and-workspace
matches still use four-byte D instead of two (14) or one (8); correcting D
alone changes `t_est_us` in 16, not necessarily the final price. This includes
cell 42 (two-byte D; estimated clock unchanged). On WS cell 3 the plan
uses 912 workers, not the reconstructed 1,240 (`data/codex_ws_plan.json:2`,
key `3`, arms Q/S; `graph/codex/paired-regimes.csv:2`, m0445–447).
Keep the independent forecast; withdraw its use as a matched comparison.

With **no refitting or price changes**, D, A/B, workspace and grid all
agree for **15 contrasts / 12 problems**; no menu is partially retained.
On these, ρ / median absolute log / recorded-floor fraction are −.298 /
.0621 / 40% independent, −.368 / .0257 / 40% core, −.391 / .0551 / 40%
core-cold; zero .0452 / 47% (`graph/codex/paired-exact.csv:2`). Of 12
complete menus, one offers >1 pp and **none** of the three variants gets
a priced hit. All three cited harmful SK3 recommendations survive. The
intervention and clocks are separate issues: matching byte widths and grid
does not establish correctness of either estimator or generalization to WS.

## Merged-base external forecast protocol [07:53 steering]

**Chronology limitation.** `cd305674fae` merged `8f4c2e40182`. Before
the new instruction I had already reviewed P3, ring and cap evidence, and
steering itself included outcomes. A blind pre-outcome freeze is no longer
possible. The original predictor was committed at `1106cdc70c9`; the P3
replay was already committed at `03ad5ce2697`. I now freeze a **plans-only**
manifest before any new reduction of the merged measurements. None of the
external outcomes enters a fit. This is retrospective transfer, not a
prospective experiment or proof of generalization to new problem shapes.

`tools/codex_graph_external.py:plans` enumerates the two frozen P3 tables,
`tools/col_ring/panel.py:CELLS,PINS` geometry (not `prior`) and the ten E1
plan rows. `graph/codex/external-plan.csv` records the sign, price, reference
and proposal **before scoring**. P3 uses the unchanged CDNA model, including
the zero-overhead weakness on inert launches. Compare S/Q separately from
S/A. The P3 event and device-time views are not independent timings.

**Graph edit hypothesis.** Replace the full-shared-matrix reuse penalty by
the minimum cyclic K span of requests for each resident panel. Enumerate
WGM8 with `b=min(8,Y)` and one issued group per CU per cohort (hypothesis,
not measured residency); the transpose swaps low coordinate bits as in
`tools/col_ring/square.py:check_map`. Charge span × bytes per step over
the sum of distinct panel volumes per cohort plus output. The alias path
now charges only the positive excess over the incumbent, taking the larger
local or launch-wide pair-probability increase, weighted by operand bytes
and the original **unfitted** exposure 0.5. This assumes the native spread
already suffices. Add a four-scalar setup fraction for transpose; for ring
the seven saved scalar operations follow the structural term of
`tools/col_ring/panel.py:Cell.predict`, never its historical C/A prior.
`rdna_prices` chooses the least cost, breaking exact ties in favor of the
simpler action. Capability is restricted to the recorded full-square panel;
all costs omit host time. No changes to the original forecasts or fits.

Score each family/reference and the pooled external prediction ledger with
midrank ρ, median absolute log error, fraction within recorded floor and
within 1 pp, plus zero. Exclude unrealized grids from matched results,
report coverage, keep noisy and negative cells, and separately flag noisy
nulls. Count this as additional held-out evidence, **not** additional LOCO
training or independent trials: do not double-count the earlier P3 transfer,
E1 diagnostic, or dependent S/Q and T/F ratios in a pooled primary score.

### External score [retrospective, no calibration]

**Forecast lock `91115f46382`.** `tools/codex_graph_external_score.py:score_rows`
checks the plan byte-for-byte and scores the commit, not regenerated values.
183 forecasts; four have no timings (gfx942:20), 179 priced comparisons.
All 92 P3 prices, observations and guards match the earlier replay. Three
dynamic contrasts on gfx942:3 have 912 workers vs the predicted 304 and
remain intent-only. `slots` replays the mirror schedule, hashes, packet,
grid and launch counts of both RDNA acquisitions; `contrast` reduces medians
of seven events → means of the two mirrors → median of block ratios. Physical
C/R are F/T on square, C/R on ring. The noise denominators are the source
P3 guard or N/A sample SD in pp, **not** a common significance test.

`graph/codex/external-scores.csv:2` (full paths and physical citations in
`graph/codex/external-results.csv:2`, links in `graph/edits/codex-graph-external.json:paths`):

| held-out contrast | n | ρ | med abs log | within floor | within 1 pp | zero med abs log |
|---|---:|---:|---:|---:|---:|---:|
| primary, counted once | 105 | .560 | .0523 | 41 | 27 | .0523 |
| P3 static / incumbent | 23 | .577 | .1026 | 9 | 6 | .0740 |
| P3 queue / incumbent | 22 | .576 | .0780 | 6 | 4 | .1053 |
| P3 steal / incumbent | 22 | .620 | .0903 | 8 | 5 | .1291 |
| ring panel C/A | 10 | .213 | .0259 | 2 | 1 | .0242 |
| ring panel R/A | 10 | −.031 | .0729 | 1 | 1 | .0179 |
| square F/A | 9 | .902 | .0106 | 7 | 4 | .0131 |
| square T/A | 9 | .630 | .0092 | 8 | 6 | .0113 |
| separate S/Q | 22 | .699 | .0106 | 17 | 11 | .0182 |
| separate R/C | 10 | −.192 | .0567 | 0 | 0 | .0034 |
| separate T/F | 9 | .275 | .0013 | 8 | 7 | .0022 |

The primary 67+38 includes 22 RDNA comparisons with null SD >1 pp. The
zero model ties the median and gets 32/105 within floor. There are 69 strict
sign matches and 16 zero prices. These are not 105 new independent problems:
P3 repeats arms and shapes, and nine RDNA cells occur in both experiments.
The all-grids S/Q sensitivity is .690 / .0092 on 23 (`external-scores.csv:22`);
the recorded outcome is no guarded stealing win (`notes/feature-enable.md:1295`).

**Which actions?** For column-only USO the square model compares full clamp,
ordinary column, cap and transpose. It proposes the band cap exactly on the
four 10555 cells. On gate512 −2.062% vs −1.480% and bigq512 −1.136% vs
−1.297% are within 1 pp and the source null floor. Biggate512 −1.136% vs
+0.034% is a false forecast of a gain; q512 −2.134% vs −1.092% fails the
null gate (1.058 pp). On the four F/A cells with adequate nulls only **2/4**
are priced within the floor, not 7/9. The other five proposals for ordinary
column are **unobserved in this acquisition**. Do not move C/A measurements
across experiments to call them hits. The transpose marginal on kv8192 is
wrong (+0.028% vs −2.895%) despite a good T/A estimate (+3.210% vs +3.453%):
the cap itself was badly underpriced (+3.181% vs +6.592%). Neither recovers
parity there (`graph/codex/external-results.csv:104,110,128,143,149`).
The ring graph proposes R on 10/10, gets 9/10 R/C signs but **0/10** prices.
Counting removed scalar operations as fully exposed time is untenable here.

For an **unseen shape**, `tools/test_codex_graph_model.py:test_unseen_column_plan`
uses no panel lookup. Under the same hypothetical full WGM8 eligibility,
M=24576, N=512, K=8192, f16, 128×256×32, shift 2, native map1 SU32,
the graph independently proposes map0 + cap2 (−1.136% vs native), not
unlimited map0 (+3.734%). This is a falsifiable forecast, **not measured**
and not in the product allowlist. It refuses a both-axis request. This
routing example reproduces the 8192/28672 prices, not a new mechanism.
Changing K to the unobserved 6144 instead gives −1.483% capped vs +4.873%
ordinary, a distinct log-lag projection without any new data. A separate
held-out **acquisition**, not unseen geometry, selects static SK3 rather than queue, stealing or keep
at gfx942:11: −89.355% vs −86.02%, within its 6.96 pp guard, not within 1 pp
(`data/feature_enable_p3_frozen_gfx942.csv:5`, `data/feature_enable_p3_measured_gfx942.csv:11`).
The same problem was measured at `data/feature_enable_p2_measured_gfx942.csv:11`
(join by cell 11, not solution index alone). The 6/12 precision and two
large reversals from the earlier transfer stand.

**S0 falsification.** The 15 gfx950 inert host estimates rank well (.847)
but only 2/15 are within floor (`graph/codex/external-scores.csv:23`).
`tools/codex_graph_external_score.py:device` independently compares the same
prices to the mean of four profiler calls per arm (500 hot dispatches each).
At `graph/codex/external-device.csv:2`, the device increments are +0.161
to +3.611 µs, strictly ordered static < queue < steal on all five cells.
The frozen graph undercharges **all 15**, ρ .811, median abs log .0531,
0/15 within 1 pp. The µs predictions use the observed incumbent only as a
unit conversion after scoring. Static has zero cost in the old graph;
unchanged decomposition does not imply zero persistent-loop cost. This is
device evidence against that missing edge, not a calibrated new constant.

### Did cyclic lag fix the cap model?

**Only partly.** On the seven changed E1 words, cap vs native gets all seven
within 1 pp (5/7 within process tolerance); cap vs column still gets **3/7
strict signs**, now 1/7 within tolerance, ρ .056, median abs log .0111
(`graph/codex/external-scores.csv:19`). The three 10555 recoveries are now
proposed; the three fp8 increments become exact zeros and 10614 is still
wrong (−11.765% vs +1.030%, the matched interval spans zero). E1 is an
already inspected stress test, not a second held-out score.

**Observable structural failure, no refitting.** At 10555 K8192 the 64-worker
cohort contains 32 rows of two tiles. Both 8192 and 28672 output rows give
only complete cohorts. `tools/codex_graph_external.py:cohort,rdna_prices`
gives identical native/column/cap log-lag charges .013072/.049730/.001643;
neither alternative increases the alias term. The graph must predict the
**same** −4.695% cap/column increment for both, independent of the pressure
coefficient. Matched intervals [−6.655,−2.617]% and [−11.214,−8.059]% are
disjoint (`graph/edits/codex-graph-cap.json:cells`, 10555 70B Q and gate/up).
No single prediction can satisfy both. The independent-cohort normalization
discards how long a stream of repeated cohorts lasts. **Hypothesis:** model
panel lifetime across cohorts, wave overlap and drain explicitly; an
aggregate load coefficient or a different kernel cannot resolve this
collision in the present features. No hardware hashing inference follows.

**08:04/08:08 validation follow-up.** `tools/codex_graph_external_score.py:validate_snapshot,validate_arms`
requires byte equality with both committed plans and both result tables at
`8f4c2e40182`, validates Q as well as S, six mirrored blocks, proof flags,
UIDs, finite clocks and matching dynamic grids. The score still reads Git
objects, not mutable timing files. With missing Q, a failed Q validation,
changed Q grid or a one-byte snapshot change the verifier now refuses the
frame (`tools/test_codex_graph_model.py:test_p3_snapshots_and_reference_arm`).
`graph/codex/external-scores.csv:24` adds the matched P3-only total: n=67,
ρ .6095, log .0834, 23 within guard (zero .1087, 19). No prices changed.

## Revised peer ingest [08:05 and 08:09 reviews]

`python3 tools/codex_graph_revised.py --check` reproduces
`33466f469a0:graph/measurements.csv` from raw references and the independently
checked plans, without calling peer code; `--peer 11a5b57e9ee` checks the
preceding snapshot before the 92 P3 rows. At `graph/codex/core-revised.csv:2`,
**1,018/1,018** and previously **926/926** deltas agree within source
rounding (≤.00051 pp, or .00501 pp for four note-derived strip costs).
The content IDs verify; 855 old IDs link back, only pooled m0355/359 were
superseded. `source_control` is the matched control/guard statistic where
available, `reconstructed_noise` the peer's chosen statistic. Preserve blanks.

* **Fixed at this point.** At `11a5b57e9ee:tools/graph_core_ingest.py:src_streamk,src_ws,src_e2,src_graph_edit_v2`,
  all 71 stream observations agree on problem, tile, layout, both input
  widths, D, workspace width and GSU, including the G=912 WS queue; two
  mismatched P2 launches and eight failed/unvalidated runs remain diagnostic.
  Matching widths do not resolve mixed fp8 subtype labels. E2 input widths,
  V2 repeats, missing heuristic contrasts (as proxies), disjoint R1 windows
  and derived R/C anchor labels are repaired. 329 fixed thresholds are now
  labelled as proxies. Ten rows use non-STRICT slots; six have no null.
* **E2 regime error.** `src_e2` discarded `bpe_d` after `dtype_tok`.
  `bench/gfx1201/make_e2_jobs.py:28` gives HSS/BSS D=4, D D=8;
  `33466f469a0:tools/graph_core.py:regime,rho_band` defaults to 2/2/4.
  Correcting 33+31+2 widths moves **seven** of 111 rho bands. Scale rho
  by the ratio of corrected/old A+B+D bytes; no near-boundary ambiguity
  from the four-decimal ledger. Line 649 HSS goes 1.7316→2.920, transition
  to memory (`tools/codex_graph_revised.py:e2_width`). No retiming or fit.
* **Nulls and coverage.** `src_remap_blocks` now tags q128 strip but not
  q128 R2 (lines 402–404, null [−1.37,+.49] at `notes/codex-remap-r2.md:307`).
  `src_remap_costs` adds all four per-call strip costs, not the eight
  +B/+AB pitch paths (`notes/codex-remap-r2.md:360`, no A/A in that window).
  `src_codex_col_parity,src_codex_col_band` correctly transcribe arm SD on
  ten R/A and nine F/A rows, **not** the N/A qualification statistic. Six
  ring cells × three contrasts and five F/A rows have null SD >1 pp.
  At `src_uso_col_parity` the ten ON medians use 18 processes, not nine;
  `dd1c03e7ec3:tools/uso_col_parity.py:934` pools both libraries. The three
  70B Q floors in lines 1011–1013 reproduce the summary 1.239, vs 1.23966
  from rounded process outputs. This is a precision note, not a score error.
* **New holdout.** `33466f469a0:tools/graph_core_ingest.py:src_streamk_p3`
  excludes all 92 P3 comparisons from calibration. However all 23 S/Q
  `base_us` fields store A, not the declared Q time; all cite only S plus
  the plan. For example line 491 uses 78.050 vs Q=78.967 µs. The static
  `planned_grid` is wrong on 12 dynamic contrasts: lines 489–491 report
  1240 vs final 912, but Q/S planned 304. The ledger's `floor_used` and
  enable `guard_floor` differ on 31/69 incumbent contrasts. Keep both.

**Closure probe.** `33466f469a0:tools/graph_core.py:mechanism_state` memoizes
without including `CONCURRENCY`. For gfx1201 f16 M28672 N512 K8192
128×256×32 WGM8 SU32 map0 shift2, the cached window→rectangle switch
returns (64 resident tiles, 3.4444 excess) vs freshly computed (128,
1.8235). In the same probe with SU0 GSU4 and occupancy 1, `_mechanism_state`
chooses 256 resident tiles **and** assigns four split starts to each: 1024
groups for a nominal 64-group cohort. Under its own WG0-fast premise, with
224 M tiles the first 64 all have physical WG1=0 and hence split index zero
under both rules (`../projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:391,396`).
Enumerate issued (tile, split) pairs before remapping. This is not a
measurement of hardware scheduling. Corrections sent append-only to the
peer's steering at 08:05/08:09; same-commit snapshots remain auditable.

### Matched P3 and composition audit [peer freeze 880050e8a71]

`python3 tools/codex_graph_peer_p3.py --check` checks every published P3
metric/decision in `028303af342:graph/eval/p3_heldout.json`; `--refit` also
repeats the two training-only fits using SciPy. `training` reconstructs the
19 training rows from the independent ledger after the 22 planned problem
keys are purged. No problem leakage found. `configuration` builds inputs from
the plans, `rebuild` invokes the **pinned** `59a75479b6f:tools/graph_core.py:streamk_structure`
primitives, and `ratio` independently implements the frozen arithmetic.
All **96** structural and **92** anchored prices match (max .000495 pp from
the replicated fit; .000762 pp with four-decimal constants). The freeze
precedes scoring, but the steering already disclosed aggregate outcomes;
`tools/graph_core_freeze.py:incumbent_times` uses the measured A clock in
the anchored arm. Do not call this a blind prospective test.

**Identification risk.** Only 14 training problems. The only dynamic
observations are Q/A, S/A and S/Q of **one** triad, gfx942:24; remove that
one problem and the training objective is independent of `ws_probe_us`.
At this freeze `t_fixed_us` reaches the upper bound 9 in both fits;
`sk_fixed_us` = −1.196/−1.185, `sk_tile_us` = +1.240/+1.878, `ws_probe_us`
= +1.661/+4.044 µs (structure/anchor). The negative setup nearly cancels
one segment in the structural fit. Do not read these as isolated measured
hardware costs (`880050e8a71:graph/edits/graph-core-p3-frozen.json:fit`,
`data/codex_ws_measured.csv:pair` on cell 24).

**Same grid, source guard, no price changes.** Drop the three intent
contrasts, not the weaker neighboring arms. Use the same observations as
`external-scores.csv`. `graph/codex/core-p3-scores.csv:2`:

| model | incumbent contrasts (n=67): ρ / log / within | predicted <−1 pp: gains / losses / all | S/Q (n=22): ρ / log / within |
|---|---|---|---|
| independent | .609 / .0834 / 23 | 19 / 6 / 29 | .699 / .0106 / 17 |
| core, structure | .266 / .1040 / 14 | 14 / 6 / 22 | .740 / .0868 / 8 |
| core, measured A | .648 / .1014 / 21 | 18 / 5 / 25 | .723 / .1283 / 8 |
| P3 session's own | .424 / .1149 / 19 | 18 / 6 / 24 | no frozen numeric S/Q column |
| zero | undefined / .1087 / 19 | 0 / 0 / 0 | undefined / .0182 / 15 |

Gains/losses here exceed the source guard on **mean** only. None of the
models proposes stealing over Q. For 22 complete matched menus, choose the
lowest forecast below −1 pp or keep, compare to `cell_enable` (stricter
multi-check gate). Independent proposes 11 static: all six guarded wins
and five keeps. Both peer arms propose eight static and one queue; five
static matches, three keeps and the wrong action on gfx942:11. Both models
select the harmful static edits on gfx942:14/19. This uniform sensitivity
is **not** the threshold-free independent menu above or a deployment rule.

**Why disagreement on S/Q is structural.** A coherent edit graph must give
`T_S/T_Q = (T_S/T_A)/(T_Q/T_A)` when Q is identical on both paths. Compare
`graph/codex/core-p3-composition.csv:2` (`gap` = composed minus direct pp).
Observed discrepancies ≤.022 pp from source precision, independent <10⁻⁶.
In `59a75479b6f:tools/graph_core.py:predict,streamk_from_structure` the
increment uses **A** rather than predicted Q. Six structural and 14 anchored
cells differ by >1 pp. Gfx942:11 anchored Q/A −84.810%, S/A −82.163%
imply +17.426%, not +2.647%. Gfx950:28 structural +35.322%, +50.258%
imply +11.037%, not +14.936%. Compose the two **predicted** paths, without
reading a Q clock, to repair the identity. That alone does not repair the
prices: S/Q structural median log .0834, anchored .1645, vs zero .0182
(`core-p3-scores.csv:11`). A correct denominator is necessary, not sufficient.

### Adversarial tests of graph-v2/2 at 33466f469a0 [08:14 and 08:17]

`python3 tools/codex_graph_window.py --check` regenerates the diagnostics
in `graph/edits/codex-graph-window.json:probes,bound,scores`. The loaders
in `tools/codex_graph_compare.py:load_peer` pin the graph and ingest modules
and the `feature_enable`, `streamk_corpus` and `logic_param_stats` dispatch
dependencies to the reviewed commit. Replaying the peer's host-derived
decomposition is for comparison, not a source of independent prices.

* **Algebra.** The earlier USO1→USO2 example now restores SU32. Removing
  the supplied clamps changes gate128 USO1 from +40.024% to 0, but removing
  every `perf` edge leaves +40.024%. `tools/graph_core.py:apply_edit,predict,log_cost`
  reads structural policies but executes compiled pricing; deleting an edge
  in the visual overlay does not generally delete the price. The overlay
  contains 80 entries but only 79 distinct node IDs: `graph/graph-v2.json:557,667`
  defines `SHARED_OPERAND_REUSE` as both priced and unpriced.
* **Unsafe fallback.** `compensate` now includes keep and apples-to-apples
  recovery ratios. But with `handwritten=True`, gate128 USO1, `both`,
  `available=(WORKSPACE,)` the only ranked action is refused keep. It passes
  `requirement_ok` but fails the selection gate; return an empty admissible
  set here. The same flaw affects atomic GSU4. `apply_edit` also accepts
  `mod=2` as mode 1, a negative grid with zero parts, and WQS followed by
  static Stream-K as WQS=1/WA=static. Reject incompatible requests.
* **Trigger selection.** `candidate_compensations` enumerates proposal
  templates without checking which duty the edit changed. On gfx942:11
  `add_node(StreamK)` with no USO requirement ranks StripA, PanelPitchA and
  four clamped splits, all equal to the −71.96% prior trigger. At this point
  there are no matching queue templates. An action tied because the program
  overwrites it is not a recovery. Apply need, eligibility and architecture
  predicates before enumerating. Sent all three corrections to peer steering.

**Matched prices.** The new peer resident-window path with its untrained
reuse prior of zero returns zero for all nine F/A cells: ρ undefined, log
.0131, 5/9 within the **same** N/A SD; independent .902/.0106/7 of 9
(five noisy). For the seven changed E1/COL words, peer −.037/.0111/1 of 7
and independent .056/.0111/1 of 7. Both lose to the specified intervention-
level criterion. This tests the pinned priors, not any later calibration.

**Second coefficient-independent failure.** On all three fp8 cells the first
64 groups see only eight M tiles. `tools/graph_core.py:_mechanism_state`
gives the same A/B diversity 8/8 and reuse excess 3.5 before and after the
cap. E1/COL is stuck at 0 for **every** nonnegative reuse coefficient; the
three matched intervals exclude it. On 10555 K8192, both 70B shapes have
cap/column excess `F=1/9, C=31/9`, but `r=rho/rho0` is .32096 on gate/up
and .33422 on Q. `roof_log,log_cost` multiply the baseline F/C ratio by

```
H(r,k) = ((1 + r^4 (1+kF)^4) / (1 + r^4 (1+kC)^4))^(1/4).
```

For `k ≥ 0`, the derivative of `H^4` with respect to `r^4` has the sign of
`(1+kF)^4 − (1+kC)^4 ≤ 0`. So `H(gate)/H(Q) ≥ 1`. With other terms fixed
at the priors, `(F/C)_gate / (F/C)_Q ≥ 1.00112414/1.00131897 = .999805`.
The two matched process intervals require at most `.919409/.933449 = .984959`
(`dd1c03e7ec3:data/uso_col_parity_inproc_intervals_gfx1201.csv:8,9`). Thus
no single nonnegative reuse coefficient repairs both. This is a deterministic
compatibility test of the two intervals, not a joint-confidence calculation
or a theorem about a different model. No search or fit performed.

## Does the graph also price the recovery? [post-design sensitivity]

The original decision score asks if the **arm vs native** is priced.
It need not price the **same arm vs the mandatory fallback**. In
`tools/codex_graph_checks.py:recovery,recovery_cards` I replay the same
menus with the frozen purged exposure for each case and stratum. The stricter
test keeps the original >1 pp opportunity definition and failed-null veto,
requires the unique predicted minimum to be the unique measured minimum,
and checks **both** prices to ±1 pp. For the second, compose the predicted
ratios, then compare against the recorded paired ratio where available,
otherwise the ratio of estimates from the same menu. For optional features
the two denominators coincide. This is a retrospective sensitivity, not a
new significance test or a change to the forecast. `harms` counts choices
>1 pp worse than fallback, both expressed relative to the original reference.

`graph/codex/recovery-folds.csv:2` scores all 41 folds, even ones without
admissible menus. For each axis pool the 344 menus **once**, excluding
the overlapping removal replay (131 menus), with four failed-null records
ineligible. Active opportunities exclude mapping identities, flips already
safe on the requested axis, and the repeated-clamp or bypass policy.

| Held axis | Offers / harms | Unique best / 125 opportunities | Also arm priced | Both priced | Both on 39 active |
|---|---:|---:|---:|---:|---:|
| Case | 127 / 16 | 100 | 50 | 2 | 1 |
| Occupancy | 119 / 15 | 94 | 49 | 3 | 1 |
| K depth | 128 / 16 | 101 | 50 | 6 | 1 |
| Token | 128 / 16 | 101 | 51 | 4 | 2 |
| Joint | 128 / 16 | 101 | 50 | 5 | 1 |

The lone active case hit is **static SK3**, not stealing: gfx942:42
−3.636% vs −4.11% (`graph/codex/recovery-prices.csv:382`, *one* observation
under five splits). The source P2 guard kept the incumbent because the win
was outside its own forecast candidates (`data/feature_enable_p2_measured_gfx942.csv:42`).
The other case hit is a map identity (`graph/codex/decisions.csv:369`).
Only the token split additionally prices gate128's prepacked panel vs
clamp, −30.400% vs −30.765%, and vs native, +0.600% vs +0.812%
(`graph/codex/recovery-prices.csv:520`). Do not infer conversion-inclusive
parity. By contrast the **strip** in the remap holdout is ranked first
there but its paired increment is −32.320% vs −26.731% predicted
(`graph/codex/recovery-prices.csv:1567`). No active RDNA case passes both.

**08:27 offer check.** Reproduced the independent check at
`94972b166ca:tools/codex_review_recovery.py` from `recovery-prices.csv:2`.
Consider all non-fallback active offers, not just eventual opportunities:
43, only ten with multiple alternatives. Against fallback 27 gain and 12
lose >1%; measured in **percent of fallback**, not the original pp units.
The increment ρ is .4045 but median absolute log .1256 loses to zero .0967;
only 2 vs 4 within 1 pp. The single active hit had just one non-fallback
option, not a choice between two fixes. This is an especially weak basis
for extrapolating correct ranking of competing new features.

### An acquisition limit, not just a model failure

`tools/codex_graph_revised.py:repeat_bound` checks the full **23/23** common
R2 controls. Both are the same ON/OFF clamp, **not** POL vs COL. The third
arm changes between panels (`tools/uso_r2_analyze.py:load_cell,cell_stats`).
The independent inputs and pins agree, as do all `peer_fields` listed in
`graph/edits/codex-graph-repeat.json:pairs` at `33466f469a0`. Different
executions need not have identical device, binary or address state.
For any structure-only deterministic price `p` shared by a pair `a,b`,
`max(|p-a|,|p-b|) ≥ |a-b|/2`. At least one miss is unavoidable if the
two tolerances sum to less than the separation. At the recorded precision:

| Band | Incompatible pairs | Ceiling on these 46 controls | Frozen independent hits |
|---|---:|---:|---:|
| Each recorded floor | 11 | 35 | 18 |
| ±1 pp | 5 | 41 | 21 |
| max(1 pp, 3× own floor) | 4 | 42 | 22 |

Example: fp8/fp8→f32 4096×128×14336 pin 9478, +0.561% and +16.044%
with floors .610 and .538 pp (`data/uso_r2_cells_gfx1201.csv:134`,
`data/uso_r2_colmode_cells_gfx1201.csv:14`, common geometry
`data/uso_r2_predictions_gfx1201.csv:134`). Even an oracle restricted to
that input must miss by at least **7.7415 pp** on one. The frozen price
is +9.292%. Keep both rows together in holdouts. Propagate between-panel
disagreement as a warning on mechanism confidence; do not learn a bonus
for a panel name. The floors are not confidence limits, and this bound
does not explain most of the independent model's errors in the table.

### Why recalibrating exposure cannot solve the decision problem

**Bound, not a fit.** On the 39 active LOCO opportunities, give the
graph the actual best action for free. As in the 08:34 review
(`7d8dc0b5121:tools/codex_review_reach.py`), take its log path
`c + αp`. For the marginal recovery subtract the fallback's log path.
For a measured latency change `m` in percent the feasible set is

```text
0 ≤ α ≤ 1
log(1+(m-1)/100) ≤ c + αp ≤ log(1+(m+1)/100)
```

`tools/codex_graph_checks.py:preimage,reachable` intersects these intervals
analytically, and **also** requires the best action's log price to be no
greater than every other price in its own menu. Allowing ties is generous.
No grid, search, re-estimation, or change in the primary score. The output
is `graph/codex/recovery-bounds.csv:2`, with links to each source and pattern.

* Arm reachable 12/39, increment 20/39, **both 7/39** before ranking:
  zero live-axis repairs, six remaps, zero splits and one static. The
  exposure does not affect the static choice (`stream_service`).
* Requiring rank as well leaves **at most 6/39**, even with a separate
  oracle exposure per menu. At pitch-bench gate512 the winner needs
  [.0832,.1339] for both prices but cannot beat the panel anywhere in
  [0,1] (`recovery-bounds.csv:24`).
* The five surviving RDNA intervals are **pairwise disjoint**:
  [.0640,.1144], [.3936,.4251], [.6035,.6384], [.7703,.8332], [.9603,1]
  (`recovery-bounds.csv:18,20,21,22,23`). All belong to one held family.
  A model with one shared exposure in that fold can therefore succeed on
  **at most 2/39** overall including the static case. The actual count is one.
  Even allowing a regime-specific exposure cannot meet both down128 menus.

This is an upper bound on the original affine exposure graph and the strict
decision score, **not** on the attainable performance of those kernels.
Rewire the service terms rather than adding more exposure calibration data.

## Revised comparison protocol [before publication of the revised peer folds]

For the last comparison, preserve the full **334** original candidate
contrasts at `graph/codex/paired-priors.csv:2`. `tools/codex_graph_compare.py:matches`
at `a5287ab0774` and the `mid_a5dd3377f7b` links at
`33466f469a0:graph/measurements.csv:2` map all 334 without outcome filtering:
234 removal, 27 column, 12 prepacked and 61 P2/queue contrasts. The latter
are 53 Stream-K and eight stealing comparisons in the peer taxonomy.
Include the 24 previously rejected input widths only if corrected, likewise
the D and grid mismatches. Check source, intervention, units, problem, tile,
word widths, queue grid and reference; show exclusions. Keep P3 separate.

Compare published **case-held, structure-only** prices on aligned outcomes
with the independent floor and a zero control. This tests two complete
protocols, **not identical training sets**. Report overlap or unavailable
prices explicitly. Check the peer's full calibration and scoring separately
from this restricted comparison. Earlier common-refit and exposure bounds
remain tests of their named versions, not of the revised model.

## Revised graph-core comparison at 8ac4c8e47ea [graph-v2/3]

`python3 tools/codex_graph_final.py --check` after fetching the pinned
objects. `load` calls `tools/codex_graph_revised.py:audit,validate_ids`:
**1,026/1,026** deltas and keys reconcile, including the eight additional
pitch conversions reconstructed from the raw cost windows. All 23 S/Q
citations now bind both Q and S, A is the tagged anchor, the planned dynamic
grids and Q clocks agree, and E2 output widths are repaired. The guard
tags preserve the 31 different P3 thresholds, q128 is tagged on both remap
panels and ON counts are 18. Treatment SD is distinct from null SD.

**Calibration and leakage.** `Sample,split,replay_folds` execute the pinned
price primitives but **not** the peer evaluator or optimizer. From the
published coefficients I reproduce the two arms of all 28 splits (in-sample,
nine LOCO and 18 LOSO), all printed point forecasts, training 80th-percentile
bands, and full-precision model, prior and zero scores, including the 559
recorded-floor subset (`graph/codex/v3-folds.csv:2`). There are 913 scored
and 875 fitting rows in-sample; the exclusion ledger covers 92 P3, ten P2,
three unchanged E1 words and eight combined conversions. No held-out problem
or raw timing overlap with the reconstructed training sets. P3 is never
fitted. The nine F/A comparisons are **not** a separate external holdout
in the peer's general calibration; they enter in-sample and appropriate
training folds (`8ac4c8e47ea:tools/graph_core_ingest.py:src_codex_col_band`,
`tools/graph_core_eval.py:prepare,fit,band_pp`). Counting `ccp_band_FA` after
`tools/codex_graph_final.py:split` gives nine each for option B, Stream-K/WS
and stride, eight for layout and substitution; none in cap training. This
distinction was sent at 09:11. My separate external score remains unfitted.
Constant replay is not a proof of optimizer convergence.

Two caveats for `8ac4c8e47ea:tools/graph_core_eval.py:CASE_CONSTANTS,BOUNDS`:

* Among the structure-only held-out fits, `sk_tile_us` is within 10⁻⁵ of
  the box width of an endpoint 18/26 times active, `kappa_local` 17/23,
  `launch_us` 16/19 and `I0` 15/26. These are overlapping training sets;
  boundary estimates suggest weak identification, not overfitting by proof.
* The P2 fixed-latency prior is now zero. But the removal holdout has only
  61 training rows, all CDNA. `8ac4c8e47ea:tools/graph_core.py:PRIOR_CONSTANTS`
  still motivates `kappa_camp=1` by historical SU0 decode costs. Setting it
  to zero changes 514/622 prices and collapses this fold to zero (the other
  nontrivial RDNA coefficients are inactive). Call this a retrospective
  physically motivated prior, not independent discovery of the mechanism.

**All 334 locked rows now pass** the aligned input, output and workspace
widths and grid checks. `tools/codex_graph_final.py:common` checks the
original mid links against `11692bb7c61:graph/codex/paired-priors.csv`,
including the former width mismatches. Compare the two published purged
LOCO protocols (not equal training frames), pooled within each matched
family, same independent observation and recorded floor in both columns.
ρ / median absolute log / count within one floor from
`graph/codex/v3-common.csv:2`; line joins in `graph/codex/v3-prices.csv:2`:

| Family | n / problems | Independent | Core, structure only | Zero log / count |
|---|---:|---|---|---|
| Removal | 234 / 50 | .736 / .0377 / 37 | .653 / .0238 / 61 | .0155 / 72 |
| Column | 27 / 16 | .575 / .0451 / 6 | .624 / .0168 / 7 | .0225 / 6 |
| Prepacked | 12 / 3 | .640 / .0060 / 5 | .473 / .0078 / 2 | .0080 / 1 |
| Stream-K + WS | 61 / 34 | .505 / .0845 / 17 | .512 / .1011 / 16 | .0656 / 19 |

The revised core is better on matched column prices. The independent model
is better on just three prepacked problems. Neither beats zero on removal
or Stream-K median magnitude. Do not transfer rank on these subsets to
launch decisions or average the four ranks.

**09:07 sensitivity.** Following `85c77a8e746:tools/codex_review_cross.py:balanced`,
`tools/codex_graph_final.py:profile` weights each `(arch,M,N,K,batch)`
once: rank the within-problem median logs, take the median of within-problem
median absolute log errors. No change to the training data or predictions.
Stream-K rank reverses to .310 independent vs .247 core, error .0938 vs
.1481 vs .0583 zero. Column rank also reverses (.534 vs .515), but core
still has better magnitude (.0083 vs .0273 vs .0151 zero). Dropping just
one of the three remap problems spans both −1 and +1 for both models
(`graph/codex/v3-profiles.csv:2`). Width alignment does **not** imply
subtype equality: joining `v3-prices.csv:key,mid` back to the two ledgers
finds 42 R2 and eight R2-column `f8/bf8->f32` entries with `dtype=fp8`,
`dtypeB` empty in core. Same one-byte inputs, not a typed dispatch proof.

### Does the peer graph propose and price the actual fix? [08:59 review]

Snapshot `8ac4c8e47ea` throughout this section. Reproduce after fetching
the pinned objects with `python3 tools/codex_graph_patterns.py --check`.
`catalogue,audit_group` rebuild all 19 evidence groups, **159** joined
comparisons in ten native patterns, including 20 inadmissible selections.
All trigger IDs, dose and reference ratios, counts and ranges reconcile.
The three other JSONs are catalogue-only, not extra measured recoveries
(`tools/graph_core.py:load_patterns`). No ambiguous trigger survives the
stricter geometry, dtype, pin and source join here. Keep those fields in
future joins; `tools/graph_core_patterns.py:evidence` takes the first
trigger on a coarser key. Ratios of reduced times aren't paired trials.

`menu_prices,lookup,decide` independently reprice all 240 decision records
using the fold coefficients and the peer price primitives. I strip **all**
`measured_recovery` arrays before invoking `tools/graph_core.py:pattern_lookup`.
The two arms reproduce the same open top choices and quoted improvements as
published, without stored measurements. This checks label dependence during
ranking; the human choice of candidate templates still knows the case studies.

Structure-only results in `graph/codex/v3-menus.csv:3`. “Gap” asks if the
**prediction** for the observed best lies within the training band of the
**prediction** for the predicted best (`tools/graph_core_eval.py:score_menu`).
It does not bound error against the observation. “Priced” instead compares
the actual arm estimates to their predictions within that same band. Last
column: top open proposal exists / is observed as the same final action /
is the uniquely resolved measured best on the menu, before null vetoes.

| Family | Menus | Gap in band | Best priced | Pick priced | Closed strict | Open / observed / best |
|---|---:|---:|---:|---:|---:|---:|
| Column | 56 | 56 | 41 | 39 | 23 | 38 / 0 / 0 |
| Prepacked | 12 | 12 | 10 | 11 | 3 | 9 / 9 / 5 |
| Cap | 7 | 4 | 4 | 6 | 1 | 0 / 0 / 0 |
| Split | 4 | 0 | 2 | 0 | 0 | 4 / 0 / 0 |
| Static + queue | 41 | 36 | 32 | 31 | 15 | 10 / 10 / 7 |

* The column study measures no prepacked arms. By default 35 panel and
  three strip offers displace column rewiring. They are **untested** here,
  not 38 measured failures. Remove the `PREPACKED_WEIGHTS` contract and
  column rewiring is proposed 31/56 times; the other 25 abstain. The four
  option-B menus are two shapes in two acquisition files. All four default
  proposals are unmeasured panels; without packing the graph abstains.
* All nine open layout offers are **panel**, none strip. A family match is
  not a strip win. On down128 strip, predicted −.750% vs measured −10.671%
  misses by 9.921 pp even with a 9.216 pp band; rank gap is zero. Two q128
  menus count as near and matching despite failed nulls. Remove those and
  one of the five resolved open layout hits disappears (`v3-menus.csv:7,9,17`;
  `graph/eval/success.json:menus`, `tools/graph_core_ingest.py:src_remap_blocks`).
* Cap lookup starts at COL, unlike the closed ON/COL/E1 comparison. The
  one strict pick is **ordinary COL** on 10614, not a cap. There is no open
  E1 offer (`v3-menus.csv:135`). Do not credit this as a successful cap.
* Of 15 strict Stream decisions eight keep the incumbent. Seven actual
  static wins are proposed; **none** priced within its floor. Three other
  static offers reverse sign: gfx942:14,16,19 predict −48.958, −47.500,
  −49.330%, observe +30.05, +4.62, +32.46% (`v3-menus.csv:181,185,187`).
  The WS pattern compares S and Q via A in four triads, not the 23 distinct
  P3 records (`graph/patterns/graph-core-streamk-ws.json:measured_recovery`).

Of the **61** open offers per arm (38 + 9 + 0 + 4 + 10), 19 have observed
actions; 12 match a resolved winner. After both q128 vetoes the counts
are **59 → 17 → 11**. None of these gets both the base and normalized
trigger increment right to 1 pp (`tools/codex_graph_patterns.py:proposal_counts`,
`v3-menus.csv:3`; 09:11 correction to the offer denominator).
This diagnostic uses the peer's own capability menu and floor rule, not
the same actions, thresholds, or denominator as the independent **1/39**.
There is no valid comparison of those two fractions. Neither licenses an
automatic enable. Report reference, contracts, exact action, null status,
and magnitude error alongside the family-level score.

### Recovery costs, guards and handoff updates [09:05 review]

Also at `8ac4c8e47ea`, `tools/codex_graph_patterns.py:probes` confirms the
four earlier malformed edits now reject, a refused handwritten keep is
infeasible and both cap patches producing the same launch word count once.
The following changes are still needed at that snapshot:

* **Separate dispatch proof from geometry.** `graph/schema-v2.md:214`
  describes `handoff_guard_qualified` as “would fire”. On the 10555
  E1 M8192 cell, `tools/graph_core.py:check_predicates,pattern_lookup`
  returns true for the band patch even with `grouped=True` (the structural
  applicability test correctly says no), or with mapping 0, WGM4, DU64
  and transA=N. `c2208e89851:../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`
  rejects both and checks UID, dense TN, controls and epilogue too. Demand
  every known predicate and report **unknown** on absent launch fields.
  E1 qualifies with mapping 2 and batch 2; injecting `E1_SU=2` shadows the
  failed derivation at mapping 0 (`tools/graph_core.py:_bind,e1_start_count`).
  Derive, don't accept an override of this field.
* **Update the handoff.** At 09:05 the fork has three `pt/handoff-*`
  branches. Band `6a55be3ebd7` and DTV `387f4c285c2` as above; start count
  is now `423a131c1c6:handoff/uso2-start-count.md:1`, including grouped fix
  `125838c1b7b` and test `af099456dec`. The note is on the handoff branch,
  contrary to `graph/patterns/graph-core-uso2-keep-start-count.json:handoff`.
  Single-problem guard, shipped mapping 1 and GSU ≤1; grouped launches retain
  the unlowered re-aim. Host rule across architectures, evidence gfx1201
  only. Include the ABI change and up-to-eight-step clamp cost; no grouped
  GPU timing (`423a131c1c6:../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1734,1801`,
  handoff note, Costs and Limitations). Do not stack the two host patches.
* **Separate storage, traffic and packing.** In `tools/graph_core_patterns.py:PATTERNS`,
  +60.6..185.3% is the combined **strip** conversion and GEMM vs native,
  not a measured PanelPitchA cost (`notes/codex-remap-r2.md:648`,
  `notes/codex-remap.md:314`). The split traffic term **adds** latency
  (`tools/graph_core.py:log_cost`); the pattern text says minus. A partial
  write and read are traffic, not two allocations per split tile. Check
  static tree `partialTileSize(grid)`, dynamic slots, parallel GSU and
  whole-tile paths separately (`../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:6748,6793,7973`).
  Example: one tile, 304 workers, 9,961,472 bytes, not two tile buffers
  (`data/feature_enable_p2_measured_gfx942.csv:45`).
* **Use explicit units and references.** `pattern_lookup` and `compensate`
  return positive-faster gains; stored `recovery_vs_trigger_pct` is negative
  for faster. `e1_vs_col` is the median over **81** cross-library combinations,
  not nine matched repetitions (`dd1c03e7ec3:tools/uso_col_parity.py:932,983`,
  `tools/codex_graph_cap.py:ratios`). Band F/C correctly has zero same-run
  pairs. `pattern_lookup` on literal `remove_node(StaggerU)` has no match:
  the policy trigger is `add_node(USO,mode=1)`. A column rewire is valid
  for identical input columns giving bitwise identical output columns;
  it does **not** promise equality of rows within a column.

## Coverage update and cost-path proof at e6bef3f4fed [09:24 review]

`python3 tools/codex_graph_zeros.py --check` verifies the 42 byte hashes
in `e6bef3f4fed:graph/measurements.sources.json` against Git blobs and
reconstructs all 1,026 estimates. Binding the consumed summaries does not
by itself bind raw logs they summarize. `verify_coverage` confirms 50 B
subtype corrections and 20 new singleton exclusions (one V1, 19 fairpair),
no measurement changes. There are 893 scored rows and 855 fitted in-sample.
The revised `tools/graph_core.py:PRIOR_CONSTANTS` now explicitly labels
`kappa_camp` and `I0` historical; the first-CU cohort is a proxy, not measured
concurrency (`graph/graph-v2.json:CONCURRENCY_WINDOW`).

All 56 fold arms replay with the published constants, as do 159 catalogue
comparisons and 240 closed and open decisions. Just **one** of the 334
locked contrasts leaves the peer's valid set: `graph/measurements.csv:599`
(`m23298ba0c4`, V1 4+1). The 333 remaining rows give the following
structure-only comparison (`graph/codex/coverage-common.csv:2`, same
protocol as [the earlier 334](#revised-graph-core-comparison-at-8ac4c8e47ea-graph-v23)):

| Family | n | Independent ρ / log | Core ρ / log | Zero log |
|---|---:|---|---|---:|
| Removal | 233 | .736 / .0393 | .652 / .0238 | .0154 |
| Column | 27 | .575 / .0451 | .624 / .0168 | .0225 |
| Prepacked | 12 | .640 / .0060 | .473 / .0078 | .0080 |
| Stream-K + WS | 61 | .505 / .0845 | .512 / .1011 | .0656 |

**What is met?** I disagree with interpreting `e6bef3f4fed:notes/graph-core.md:37,417`
as three successful end-to-end recovery families. It is rank proximity.
On the anchored column cards, 56/56 gaps are inside 6.283 pp, but only
39 actual best prices and 35 picked prices. On layout, 12/12 gaps but
10 best and 11 picked prices inside 7.897 pp. Down128 strip −.714% vs
−10.671% still gets a gap of zero. Stream misses are three false enables
plus **two false keeps** (gfx942:42 and gfx950:8), not five skinny gfx942
cells. Check `graph/eval/success.json:menus`, `tools/codex_graph_patterns.py:decide`.
The 61 → 19 → 12 and null-qualified 59 → 17 → 11 counts are unchanged;
**zero** simultaneously priced to 1 pp. Compare ratios on both sides,
not predicted pp saved vs an observed ratio. The independent model's eight
gfx942 harms over 1 pp include cell 36 (+4.21% vs 36.63% floor); seven
exceed both (`graph/codex/decisions.csv`, P2). Neither protocol is a
validated enabler. The raw overall case-win fractions have different
denominators and include unpriced or control cases.

### Which errors cannot be repaired by coefficient fitting?

**Derived, no parameter search.** `e6bef3f4fed:tools/graph_core_zeros.py:main`
identifies zeros at 32 sample points. I instead compare two sufficient
signatures analytically. For either global or local channel diversity, let
`a,b` be the two channel counts clamped to `[1,C]`. Compute the exact rational

```text
R = (M/a + N/b)/(M+N)       H = (C R - 1)/(C - 1).
```

`H` is the weighted camping input (`tools/graph_core.py:h_camp,log_cost` at
the same snapshot). Equality of `R` on **both** paths, channel count,
iteration count, roof ratio and reuse excess makes every corresponding
roof term identical for any admissible constants. Also check the alias
predicate, split factor, partial elements, packing bytes and any necessary
time denominator. These determine all other terms; KRing is unpriced.
If all inputs agree, the log difference is identically zero, even if the
number of logical K starts or the packed word changes. This is a sufficient
test on this graph, not a claim that every future zero must pass it.

`tools/codex_graph_zeros.py:signature,prove` reproduces **exactly** the 134
reported zeros among 832 eligible non-Stream rows: 53 effective identities,
11 KRing-only, 43 active below or at threshold, **27 active above**. The
latter split 13 column, six clamp, five combined column+ring, two cap,
one shift. Follow `graph/edits/codex-graph-zeros.json:cells` for each edit,
regime, peer edge IDs, 0% prediction, observed effect and evidence. Only
18 have recorded floors; seven use treatment SD, one a fixed proxy and
one no recorded noise. In particular do **not** promote the large +44.974%
zero-STRICT pin to a qualified effect (`mfbc40f7a7c`). Stronger witnesses are
10132 at +8.272% and +6.847% versus .388 and .297% floors
(`data/uso_r2_colmode_cells_gfx1201.csv:7,8`). No coefficient calibration
can restore missing information in these signatures. A new, separately
tested dependency on service timing or placement would be needed; the
zero test does not identify which hardware mechanism caused the timings.

### Nonzero prices: when not even the sign is attainable

**09:31 follow-up.** `c62a6b151c4:tools/codex_review_corebounds.py:catalogue`
finds 15 sign conflicts by bounding nonnegative penalties. I confirm all 15
and derive **sharp row-wise extrema** under the finite coefficient bounds
in `e6bef3f4fed:graph/constants-v2.json:constants`. This finds three more
magnitude conflicts, without fitting or sampling coefficients.

`tools/codex_graph_zeros.py:box_inputs,envelope,incompatible` takes the 757
of 832 rows where every input other than the three pressures cancels. Keep
the other 75 out (42 alias toggles, 17 substitutions with changed iteration
count, 12 splits and four conversions). For one pressure changing from `x`
to `y`, with `r = rho/rho0 > 0` and nonnegative effective coefficient `k`,
subtract the two log prices at `e6bef3f4fed:tools/graph_core.py:roof_log,log_cost`:

```text
F(z) = log(1 + [r(1+kz)]^4)/4             Δ = F(y) − F(x)
q(z) = [r(1+kz)]^4 / (1 + [r(1+kz)]^4)
∂F/∂log r = q(z)                         ∂F/∂k = q(z) z/(1+kz)
```

Both derivatives are nondecreasing in `z`, so the magnitude of each term's
change increases with `r` and `k`, and its sign is fixed by `y−x` or it is
zero. For an upper endpoint set the positive terms to their upper bounds and
zero the others; reverse for the lower endpoint. **Both** constructions
use `rho0=.05` and `I0=8192` (maximal global phase multiplier at fixed
iteration count). Thus extrema of contributing terms are simultaneously
attainable, not a loose sum of incompatible extrema. The script checks both
endpoints against both price arms on each eligible row. This enlarges the
graph's freedom by allowing **each row** its own legal constants, not just
the ones informed by the fold. An exclusion still holds with shared weights.

Of 757, 134 have the zero proof above. On the other **623**, 18 intervals
miss by more than `max(1 pp, reported noise)`: 15 wrong-sign and three
magnitude-only. Five have a measured floor, 13 a proxy. See
`graph/edits/codex-graph-zeros.json:pressure_envelope.conflicts` for the
signed edit, base, exact path and thresholds; E3 additions are **not**
removals. Two useful cases:

* R2 18944×16×3584: the graph only permits [−8.451, 0]% for turning off
  StaggerU. Three shipped pins instead cost +2.767, +3.414, +2.512%,
  floors .355, .350, .224% (`data/uso_r2_cells_gfx1201.csv:39,123,165`).
  Three pin/dtype variants, **one shape**. The sign of a pressure path,
  not just the fitted exposure, needs reconsideration in this regime.
* `m9cb0ca698b` re-aims the **axis** to mapping 1. The geometry proxy
  gives [−37.975, +32.171]%, vs +68.155% over four repeats, null .705%
  (`bench/gfx1201/results/graph_delta_ab_summary_gfx1201.csv:31-34`).
  This is not a two-sided USO candidate. Check the assumed geometry before
  attributing the miss to any physical address effect.

**Correction sent at 09:33.** The peer's negative stealing pattern is
conditional, not a structural nonnegativity proof. The Stream-K holdout
and published defaults have nonnegative probe cost, but the allowed range
is −5..20 µs. Four of 54 exposed fits have negative `ws_probe_us` (all
structure-only, minimum −1.949 µs in K>8k; `e6bef3f4fed:graph/eval/folds.json:arms`,
`tools/graph_core_eval.py:BOUNDS`). These fits are not the Stream-K holdout
and do not establish a stealing win.

## Row and launch binding before magnitude work [09:52 steering]

**Verified.** At `0f454eb8040:tools/graph_core_records.py:main`, using the
first member of an edit family to fill the header still mislabels **24 of
893** usable rows. `python3 tools/codex_graph_bindings.py --check` repairs
the audit view by resolving **both** base and edit from the row's own MID.
`graph/edits/codex-graph-bindings.json:repairs` lists eight cap arguments,
nine queue grids (three in the denominator), and seven historical-only
substitutions. The estimates themselves agree. This independently confirms
`b8ed262ce3c:notes/codex-review-2.md:5257`. All 745 independent keys agree
with their templates and scopes. The steering concerns the canonical
writer; I sent the corrections rather than editing the other session's code.

The merged base `0b9ed7ad655` includes the grouped bypass. Use the complete
`423a131c1c6:handoff/uso2-start-count.md:6` series. The E1g host rule
requires a single, nonpersistent launch, no fused A2A, one summation index,
resolved GSU ≤1 and exact K/DU on mapping 1. The band patch has additional
UID, shape, launch word, control, layout and epilogue checks. See
`423a131c1c6:../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1734,1801`
and `6a55be3ebd7:../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`.
`tools/codex_graph_cap.py:handoff_cap` deliberately narrows both to the
studied single-batch TN setting and explicit positive host facts. It rejects
missing or contradictory proof, including `fusedA2A=true`; negative tests
in `tools/test_codex_graph_model.py:test_handoff_requires_positive_host_evidence`.
The original cap and external plans do **not** carry that whole proof. They
remain retrospective geometry/price tests only, no host eligibility credit.

## Magnitude intervention: overlap instead of adding every delay [pre-score]

**Hypothesis, not a refit.** The initial graph adds collision and reuse
delays directly to log time, even where the arithmetic pipeline could hide
the entire delay. The historical test-only LOCO has ρ .651 but median
absolute log .04130 vs .01703 for zero. The repeated-clamp policy is a
particularly revealing control: at 2048 tokens its 28 deltas have median
−.12% vs −1.33% from the unfitted path. Reproduce by grouping
`graph/codex/predictions.csv:no_fit_pct,observed_pct` with
`graph/codex/measurements.csv:cols`. These outcomes informed this revision;
the comparison is **retrospective**, not an independent validation.

**Graph edit.** On single-batch dense TN gfx1201, cut the direct price
edges `pressure,rtime`. Add `PhaseWindow`, `MathIssue`, `MemoryService`
and `CriticalResource` (`graph/edits/codex-graph-overlap.json:ops,paths`,
`tools/codex_graph_model.py:overlap,Overlap.delta`). In time units of
one compulsory pass `V = M K a + N K b + M N d` bytes:

```text
slots  = ceil(tiles/CU) CU
math   = 2 slots MT0 MT1 DU ceil(K/DU) / (V balance)
window = min(K,(starts−1) DU 2^shift) × shared bytes per K / V
read   = 1 + ½ pressure + min(expm1(original log reuse), window)
time   = max(math, read) × exp(locality + traffic)
delta  = 100 (time_after/time_native − 1)
```

`balance = CU × 2 × 512 × 2.97e9 / 640e9` (304.128 operations/byte
for 64 CUs) is the nominal scenario in `tools/graph_edit.py:problem_of`,
**not** a measured hardware peak or that tool's candidate ranker. Same
issue scenario for all studied widths; no precision correction inferred
from outcomes. Padded slots charge the last incomplete math wave. Assume
the most displaced start limits the fraction of the shared panel needing
replay in one K pass. Keep the old half-exposure prior as a service fraction
instead of exponentiating it. Charge packing, locality and reduction as
separate serial ratios. Under this hypothesis arithmetic hides both memory
costs when it dominates **both** sides. A regime crossing exposes only the
excess beyond the floor. This does not derive the device's actual cache
window or pipeline overlap. The CDNA critical path is unchanged.

`python3 tools/codex_graph_overlap.py --check` fixes 720 test prices and
16 menu-only controls without fitting a parameter. Compare to zero on all
720 test rows, on each of the six cases, and without policy repeats; also
check equal-problem weighting and all original non-duplicate decision menus.
Report old purged and old no-fit as controls, all stratum scores, noise hits,
unresolved ties and both-price recovery hits, not just the winning strata.
One set of physics assumptions, **no search** over balance, exposure, lag,
cuts or shapes. A win on median error does not excuse a missed active fix.

### Overlap results: fewer large errors, not a pooled win

**Derived from the frozen `9a1870ef82a` prices.**
`tools/codex_graph_overlap_score.py:read_plan,scores,balanced,menus` checks
the forecast, action keys, controls and evidence against Git. Same six
independent case panels throughout, no selection or unrealized-grid credit.
`graph/codex/overlap-scores.csv:2,146` gives ρ and median absolute log
error. Last columns count rows whose log errors improved, tied or worsened
compared with zero. The 34 stratum scores per method are in the same file.

| Case | n | ρ | Original purged | Overlap | Zero | Better / equal / worse |
|---|---:|---:|---:|---:|---:|---|
| Removal | 330 | .638 | .04361 | .02353 | .02167 | 82 / 199 / 49 |
| Policy | 168 | .548 | .01789 | .00429 | .00406 | 24 / 123 / 21 |
| Column | 115 | .742 | .05649 | .02356 | .02356 | 29 / 80 / 6 |
| Remap | 34 | .865 | .01625 | .01627 | .01382 | 23 / 0 / 11 |
| Split | 12 | .782 | .23013 | .24394 | .35710 | 12 / 0 / 0 |
| Stream-K/WS | 61 | .505 | .08452 | .08452 | .06563 | 22 / 21 / 18 |
| All | 720 | .648 | .04130 | .02009 | .01703 | 192 / 423 / 105 |

Only split beats zero on the case median. The new path is within noise
238/706 vs 243/706 zero. Dropping the eight null-failed rows leaves 712,
ρ .641, .01945 vs .01674. Without policy it narrowly wins on rows
(552, .670, .02740 vs .02860) but ties under equal-problem weighting
(.03249 both). On all 91 problems .02403 vs .01974 still **loses**.
The overlap floor correctly suppresses many exaggerated effects but hides
real differences too: 161 of 162 large-token errors tie zero. This is
not the peer's 893-row frame (887 without its six failed nulls).

**Decisions.** 104 offers and 12 harms in 344 menus; 207 tied minima.
83 unique best among 125 opportunities, 46 also priced on the arm, four
on both, **2/39 active**. Alongside unchanged static gfx942:42, the new
hit is **gate128 prepacked panel**: +.602% vs +.812% native; −30.431%
vs −30.765% clamp (`graph/codex/overlap-decisions.csv:68,94`,
`graph/codex/decisions.csv:118,149`). Those are distinct actions, not a
strip or per-call conversion win. The earlier shared-coefficient limit is
for the original graph only, not this graph.

**Coverage and guard addendum.** In `overlap-plan.csv` (test rows),
compare `compute` with each of `native,edited`: 353 RDNA rows are
memory-dominant twice, 306 arithmetic-dominant twice, **none cross**.
The data cannot establish the transition, even if the medians improve.
`tools/codex_graph_cap.py:handoff_cap` now also rejects booleans and
floats as dimensions or control words and malformed tile triples (09:58
direct-API negatives). This does not change the historical launch data.

### Next structural edit: mandatory pairs across a read footprint [pre-score]

**Reason.** The overlap graph charges some collisions on the basis of one
address per workgroup. For example the three R2 18944×128×3584 one-byte
clamps forecast +4.794%, measured between −1.55% and −1.26%
(`graph/codex/overlap-plan.csv:key`, `data/uso_r2_cells_gfx1201.csv`,
`tools/codex_graph_model.py:rdna_service`). Row stride 3584 ≡ −512 mod
4096, so adjacent rows do **not** all target that origin class. The
former gcd weight assumes a particular dilution without knowing which
vectors issue together. This failure **motivates** the new path; the
same panel is not an independent test of the choice.

**Graph edit.** Add `ReadFootprint` between placement and `Coincidence`;
replace `pairs` and `weight`, preserving **all** other overlap inputs.
For each modeled free-tile origin `z` (including K or split offset),
take the set of address classes of

```text
z + row × local_stride + k_byte
0 ≤ row < MT_axis; 0 ≤ k_byte < DU × word_bytes
```

Use K × word bytes between dense rows, add 256 on pitched B, use DU ×
word bytes inside StripA (`notes/codex-remap-r2.md:392`). Counting a full
tile at a boundary overapproximates the first-step support. Two co-issued
operands are forced to collide for **every choice** of a byte from each
set iff both sets are the same singleton. Thus a lower bound on pair
coincidence in this scenario is `sum_j s_j(s_j−1)/(n(n−1))` for singleton
counts `s_j`, with **all** modeled groups in `n`. The old fractional gcd
penalty disappears; uncertainty is not a guaranteed conflict. The
implementation checks row start and end without materializing every byte
(`tools/codex_graph_model.py:forced_coincidence`). This is neither a bound
on the difference of two services nor a claim about physical channels,
whole-kernel scheduling or cache hits. Even if no individual pair is
forced, some pair can still be forced by capacity.

`python3 tools/codex_graph_overlap.py --footprint --check` reproduces
the second freeze. Same 720 tests, 16 controls, 344 menus, all strata,
null-clean, no-policy and equal-problem sensitivities. Report both models,
including changes to the active decision test. No coefficient, device
constant, regime cutoff, pin, option or comparison frame changed.

### Footprint results: the lower bound is not a point estimator

`python3 tools/codex_graph_overlap_score.py --footprint --check` scores
`a539657d4cf` using the same archived comparison keys. The singleton
lower bound beats zero on three case medians but **still loses overall**.
The rank loss is substantial (`graph/codex/footprint-scores.csv:2,146`).

| Case | ρ | Median absolute log | Zero | Better / equal / worse |
|---|---:|---:|---:|---|
| Removal | .305 | .02013 | .02167 | 67 / 199 / 64 |
| Policy | .269 | .00429 | .00406 | 20 / 123 / 25 |
| Column | .398 | .02261 | .02356 | 23 / 80 / 12 |
| Remap | .854 | .01774 | .01382 | 23 / 0 / 11 |
| Split | .804 | .24622 | .35710 | 12 / 0 / 0 |
| Stream-K/WS | .505 | .08452 | .06563 | 22 / 21 / 18 |
| All | .411 | .01776 | .01703 | 167 / 423 / 130 |

Within noise 239/706 vs 243 zero; equal-problem .02280 vs .01974.
Null-clean .01715 vs .01674. Without policy .02637 vs .02860 and
equal-problem .03077 vs .03249. Again **no resource crossover**. 60 offers,
eight harms, 46 unique best of 125, three priced on both bases, same **two**
active hits (`graph/codex/footprint-decisions.csv:68,94`). Restricting
collision pairs did not add a single priced recovery. In particular,
the 4096×128×14336 one-byte clamps predict −1.595% when both mandatory
pair counts vanish: **only** the cost of reuse remains. Turning a lower
bound on one term and an upper scenario for the other into a point price
is asymmetric. Failure on that shape repeats across three dtype pairs
and the policy arm (`graph/codex/footprint-plan.csv:key`, `r2` study).

### Conditional sign interval [pre-score]

**Final analytical sensitivity to that asymmetry, not a new fit.** Rewire
both terms into a `SignedServiceInterval`. For masks of all possible byte
classes from the preceding footprint, an ordered pair **can** collide iff
its masks intersect. Count via a histogram of masks, subtracting the `n`
self-pairs. This gives an upper bound `P`; the earlier singleton count
gives the lower `F`. Pairwise possibility need not be jointly attainable.
Keep the same weights, prior, issue floor `H` and serial costs `J`. In
each state set:

```text
L = max(H, 1 + ½ weighted(F))
U = max(H, 1 + ½ weighted(P) + bounded_reload)
ratio in [L_edit/U_native, U_edit/L_native] × exp(J_edit−J_native)
```

Reuse might hit or miss; its charge ranges from zero to the same
window-capped value. The interval allows independently adverse schedules
on the two sides except structural identities, which stay [1,1]. For
these **conditional** bounds project unit ratio onto the interval: predict
only the minimum magnitude common to all modeled schedules, else zero.
CDNA unchanged. This is **not a confidence interval**: disagreement outside
it falsifies at least one model assumption or the measurement interpretation,
not a hardware theorem. See `tools/codex_graph_model.py:class_mask,coincidence_bounds,envelope,Envelope.delta`
and `graph/edits/codex-graph-interval.json:paths`.

Pre-score: `python3 tools/codex_graph_overlap.py --interval --check`.
Same complete evaluation and menu cohorts; also count signed offers,
coverage of observations by the RDNA interval, and whether the projected
menu winner is guaranteed under separate option intervals. No new acquisition,
coefficient search or held-out fitting. These are adaptive model diagnostics
on the disclosed failures, not a prospective test or a new release guard.

### Signed interval results: a narrow win, not general parity

**Derived from `8c8bfe94c15`.** Reproduce with
`python3 tools/codex_graph_overlap_score.py --interval --check`. Unfitted
prices are identical across folds. The purged original and controls remain
separate. `graph/codex/interval-scores.csv:2,146` gives the following
case-held results. `better/equal/worse` compares point errors to zero;
the noise column uses each available source floor, not a common cutoff.

| Case | n | ρ | Median absolute log | Zero | Within noise | Better / equal / worse |
|---|---:|---:|---:|---:|---:|---|
| Removal | 330 | .625 | .01944 | .02167 | 96/328 | 58 / 262 / 10 |
| Policy | 168 | .551 | .00406 | .00406 | 81/168 | 16 / 145 / 7 |
| Column | 115 | .665 | .02261 | .02356 | 44/111 | 22 / 92 / 1 |
| Remap | 34 | .862 | .01655 | .01382 | 8/26 | 13 / 11 / 10 |
| Split | 12 | .726 | .25611 | .35710 | 0/12 | 12 / 0 / 0 |
| Stream-K/WS | 61 | .505 | .08452 | .06563 | 17/61 | 22 / 21 / 18 |
| All | 720 | .601 | .016905 | .017027 | 246/706 | 143 / 531 / 46 |

**How fragile?** Zero gets 243/706 floors. Both get 286/720 to 1 pp.
Removing failed nulls gives n712, ρ .599, .016695 vs .016739; without
policy repeats n552, .616, .02637 vs .02860. But weighting the 91 problems
equally reverses the pooled comparison: .02062 vs .01974, ρ .253. Without
policy the balanced result remains .03077 vs .03249. Omitting one whole
problem at a time, retaining row weights on the remaining problems, the
pooled verdict is better/tie/worse 85/5/1, not 91 independent confirmations
(`graph/codex/interval-stability.csv:2`, `tools/codex_graph_overlap_score.py:stability`).
On the 34 non-case held strata the median beats/ties/loses to zero
8/16/10; compare the same fold across model rows, not across axes.

**Sign is more useful than magnitude.** On RDNA the interval excludes
zero for 149/659; 143 signs agree. But only **78/659** observations lie
inside it and **300/645** even with a noise allowance. There are 410
point intervals. The structural bounds do not describe all timing effects
(`graph/codex/interval-coverage.csv:2`). Do not read a predicted tie as
proof of hardware parity. In particular, a median win on split conceals
zero prices within noise and two underlying shapes.

**Does this point to the fix?** 259 tied minima in 344 menus; 63 offers
with nine harms, 45 unique best of 125 opportunities, 19 also priced on
the arm and three on both bases. The active hits are still **2/39**.
53/63 offers beat the other represented options across their modeled
intervals; eight of those still harm performance (all CDNA, whose prices
were left as point estimates). The prepacked gate128 panel point beats
the alternatives but its interval does **not** dominate. Of the active
hits only the prior static gfx942:42 binary offer dominates
(`graph/codex/interval-decisions.csv:68,94`, `tools/codex_graph_overlap_score.py:menus`).
Keep the physical interval as a way to prioritize validation, not a claim
of end-to-end prediction or automatic enablement.

## Peer magnitude scoreboard at ba543d92523 [09:50 and 10:07 reviews]

**Verified by CPU replay.** `python3 tools/codex_graph_scorecard.py --check`
revalidates all 44 Git source digests, 1,026 reductions, 893 eligible actions
and their reference operations, 56 fold arms, 159 catalogue pairs and 240
decisions. No remaining grouped-header error (`tools/codex_graph_bindings.py:bind`);
the earlier 24 repairs are historical. P3 results match `e6bef3f4fed` after
removing the new `trusted_snapshot` metadata. In-sample training now uses
849 rather than 855 rows, excluding the six failed nulls; 893 still score.
`tools/codex_graph_final.py:split,replay_folds` find no held problem or
raw timing overlap, and reproduce point forecasts and training bands from
published constants. No new fit. This does not address prior design leakage.

**Full precision vs displayed prices** (`graph/codex/scorecard-core.csv:2`).
On 893 rows core structure yields ρ .54931, median absolute log .03115,
174/559 within reported floors; anchored .55163 / .03091 / 173; zero
.02566 / 187. Removing failed nulls at scoring too, structure gives
n887, .54199 / .03034 vs .02542. The displayed .551 and .553 ranks use
prices rounded to .001 pp before ranking. `ba543d92523:tools/graph_core_scoreboard.py:main`
uses the better of two errors by family to label the winner. That's a
description, not a model one can pick without labels. Keep both arms.

**Same 333 observations and floors.** Of the locked 334, only `m23298ba0c4`
retired (4+1 after filtering, `ba543d92523:graph/measurements.csv:m23298ba0c4`).
No other change to the intersection rule. Original independent and core
structure prices are purged LOCO under their own protocols. Interval is
the later no-fit, outcome-informed diagnostic, **not** a new blind trial.
Entries are ρ / median absolute log / within one independent floor;
`graph/codex/scorecard-common.csv:2`, `tools/codex_graph_scorecard.py:matched`.

| Family | n | Original | Interval | Core | Zero log / count |
|---|---:|---|---|---|---|
| Removal | 233 | .736 / .03933 / 37 | .628 / .01490 / 73 | .652 / .02383 / 61 | .01541 / 72 |
| Column | 27 | .575 / .04509 / 6 | .514 / .02250 / 6 | .624 / .01678 / 7 | .02250 / 6 |
| Prepacked | 12 | .640 / .00602 / 5 | .764 / .00866 / 3 | .473 / .00777 / 2 | .00798 / 1 |
| Stream-K/WS | 61 | .505 / .08452 / 17 | .505 / .08452 / 17 | .512 / .10111 / 16 | .06563 / 19 |
| All | 333 | .688 / .04324 / 65 | .542 / .01982 / 99 | .587 / .03200 / 86 | .02050 / 98 |

The interval also narrowly wins here under equal problem weighting
(.03566 vs .03649 zero on 84 problems), unlike on all 720. But it ties
zero on 237/333 individual errors, and gets 126 within 1 pp vs zero's 128.
Core wins the column comparison; no arm here beats zero on Stream-K/WS.
Do not select the best family arm in hindsight.

**What survives the decision audit?** After stripping all measured arrays,
the same open and no-prepack top actions reproduce. Per arm the default
offers still go 61 → 19 observed → 12 resolved winners, 59 → 17 → 11 after
null vetoes; zero jointly priced to ±1 pp. In the closed menus, 21 strict
non-keep column actions are 12 identities and nine safe flips. Of picks
with a measured keep, the only two getting both the arm and increment
within one floor are 1514 (safe flip) and 9477 (identity), not active
axis repairs (`data/uso_r2_colmode_cells_gfx1201.csv:6,13`). All 30
within-floor Stream-K/WS picks are synthetic keeps. On the seven E1/COL
increment menus, one strict keep and six misses. This uses the ratio of
the reduced ON-relative prices, not the catalogue's cross-library 9×9
estimate (`tools/codex_graph_patterns.py:audit_group,verify_prices,decide`,
`tools/codex_graph_scorecard.py:decisions`). These are not the independent
39 active opportunities.

**Launch and handoff corrections sent at 10:07.** At this snapshot,
`tools/codex_graph_scorecard.py:guard_witnesses` verifies both cap shape
checks now report unknown on the incomplete M8192 E1 cell, reject explicit
grouped and fused A2A launches and reject mapping overrides. However,
`ba543d92523:tools/graph_core.py:check_predicates,check_guard` still defaults
explicit zero batch and zero summation-index count to one; `persistent=1`
with `TPS=DP` still passes band shape. Reject contradictory inputs; never
use partial shape match as dispatch proof. These are synthetic probes, not
evidence of a bad actual launch. Also `graph/patterns/graph-core-uso2-keep-start-count.json:handoff.gaps`
incorrectly calls the host patch handoff-only: `423a131c1c6` and merged
`0b9ed7ad655` have identical `../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp`
(blob `fbfd355ac9a`) and `../projects/hipblaslt/clients/tests/src/row_uniformity_gtest.cpp`
(`c4c880b1281`). The grouped fix is included.

### Like-for-like recovery decisions at ba543d92523 [10:19 review]

**Can we compare the two models on actual repairs?** Yes, on fewer menus.
`tools/codex_graph_scorecard.py:common_menus` takes all 344 independent
non-repeat menus. On 78 every measured arm is among the 333 aligned rows.
Exactly **58** have a peer menu with identical MIDs, fallback and requirement:
23 column, six prepacked and 29 optional assignment. The other 20 are four
environment overrides, four isolated S/Q decisions, and 12 gfx950 menus
whose additional hybrid arm is not on the peer's binary SK3 menu
(`ba543d92523:tools/graph_core_eval.py:MENU_SPEC,build_menus`). No arm was
dropped to make menus match. This number 58 is unrelated to the peer's
count of resolved opportunities. No failed nulls enter.

**Rule:** compare structure-only rankings, not deployment policies. Even
the fallback is priced with the intervention's held fold (**not** by
looking up its individual removal-fold price). Apply `tools/codex_graph_checks.py:recovery`
to all three price sets: minimum latency, same tie order, exact ties ineligible
for a hit. Use the independent observed prices, >1 pp opportunity over the
fallback, unique measured best, and ±1 pp on the arm and paired or normalized
increment. This deliberately differs from core's 1 pp switch policy and
.05 pp tie tolerance. For optional assignment the two prices coincide.
No catalogue expansion or per-call packs. The 18 identities or already-safe
flips supply 16 opportunities, the 40 active menus **14** (one axis repair,
six layout, seven assignment). `graph/codex/scorecard-menus.csv:2`:

| Model | Active offers / harms >1 pp | Unique active best | Arm priced | Both priced | Both priced on controls |
|---|---:|---:|---:|---:|---:|
| Original independent | 22 / 8 | 10 / 14 | 2 | 1 | 1 / 16 |
| Later interval | 21 / 8 | 9 / 14 | 4 | 2 | 0 / 16 |
| Core structure | 19 / 6 | 5 / 14 | 0 | 0 | 4 / 16 |

All six core prepacked minima are tied. Its one ranked axis win is not
priced; three other axis offers harm. Counting controls would reverse the
joint-price comparison. Both independent arms price static gfx942:42, and
only interval also prices the prepacked gate128 panel (`scorecard-menus.csv:50,51,81`).
This subset makes the two successes comparable, not stronger: it is the
same historical evidence, not independent validation or generalization.

## Edge-gate audit at 92b1072857a [10:25 review]

**Graph edit under review, not my training rule.** In each training fold
and roofline band, cut a time edge unless at least five eligible rows
activate it (`|Δlog| > 10⁻⁶`) and median absolute log error on those rows
is lower with the edge than without it. Test each edge against the full
model, then apply the surviving set together. Stream-K/WS is one composite
output, not seven independent gates. See `92b1072857a:tools/graph_core_eval.py:term_deltas,learn_gates,predict_gated`
and `graph/edits/codex-graph-gates.json:ops`. This is a post-hoc model
choice on historical failures, not a new measurement. A local ablation
does not guarantee that simultaneous cuts reduce error.

**Replay.** `python3 tools/codex_graph_gates.py --check` independently
reconstructs the roofline bands, fold training membership, term differences,
gate decisions and scores from pinned price primitives, not the evaluator.
All 685 recorded decisions, 56 fold arms, 12,312 ordinary and 12,312 gated
prices reconcile. Ordinary constants and fold reports match `ba543d92523`.
No held response or overlapping problem or timing found in gate learning.
But five rows need not be five problems: **95/440** retained gate cells
span fewer than five. Of 128 retained LOCO cells across both arms, 24
traffic/overhead gates have just one or two problems (six or twelve rows;
`graph/codex/gates-training.csv:2`, `tools/codex_graph_gates.py:ablate`).
These are overlapping folds and arms, not 440 independent estimates.

**Magnitude versus zero.** On 893 rows, gated structure and gated anchored
both yield ρ .241, **.025800 vs .025656** (slightly worse), 191/559 vs
187 within one floor. Equal problem weights reverse this to .021940 vs
.022456. After removing six failed nulls it still loses by row (.025533
vs .025424); also removing 18 substitution baselines yields .024634 vs
.024644, a tiny reversal. No gated removal or Stream-K/WS prices differ
from zero (`graph/codex/gates-core.csv:2`, `gates-selection.csv:loco`).
On the locked 333 it narrowly wins (.019631 vs .020502; ρ .253), but
**308** individual errors equal zero's, including every removal and
assignment. All 84 within-problem median predictions are constant, so
that rank is undefined (`graph/codex/gates-common.csv:2`).

**Selective denominator correction sent at 10:25.** `92b1072857a:notes/graph-core.md:782`
describes a retained term. Its counts instead reproduce when requiring
absolute **printed** gated anchored price **above .001 pp**. The distinction
can change the winner (`tools/codex_graph_gates.py:selection`,
`graph/codex/gates-selection.csv:2`; full precision errors):

| Anchored subset | Retained active term | Nonzero printed | Above .001 pp printed |
|---|---:|---:|---:|
| LOCO | 136 | 136 | 136 |
| LOSO token | 579 | 579 | 579 |
| LOSO K | 670 | 668 | 666 |
| LOSO fill | 647 | 519 | 472 |
| LOSO roofline | 0 | 0 | 0 |
| In sample | 757 | 751 | 745 |

On fill the gated/zero medians are .03696/.03644, .05289/.05335 and
.06259/.06235 respectively. Roofline LOSO is identically zero **by
construction**: the key requires the very band held out. LOCO's 136
nonzero prices cover **21 problems**. Of the 757 other rows, 230 had
no nonzero term to start with in the anchored arm. Reproduced the 10:25
reviewer's restriction: remove the 18 historical substitutions from
136 and on 118 rows / 20 problems gated anchored .05364 beats zero
.07746 but loses to ordinary anchored .04522 (ordinary structure .04823).
The selective advantage over the ordinary model depends on inadmissible
substitutions. Gaps in training support explain a prior or a gate closure;
they do **not** establish identification as the sole cause of failed transfer.

**Closed-menu stress test, not a published peer policy.** Applying these
gates on the same 58 menus with the intervention fold throughout gives
**37 ties in 40 active menus**, including all 29 assignment and six
prepacked. Four nonfallback choices (all tied prepacked) and zero >1 pp
harms, but **0/14** uniquely best and priced active recoveries. Four
joint hits remain on controls (`graph/codex/gates-menus.csv:2`,
`tools/codex_graph_scorecard.py:common_menus`). The cheaper error metric
comes with little useful action coverage. Don't turn a cut price into
a performance-parity claim.

### Precision and guard follow-up at 4b7f69db69d [10:35 review]

`python3 tools/codex_graph_gates.py --check --precise` replays all
24,624 quotes at six decimal places in pp, all 893 bindings and 240
decisions. This does not change the gate, fold or common-menu results;
the display-mask sensitivity deliberately preserves the original .001 pp
rounding. Both prior `persistent=1` guard failures, zero batch and GSU,
and the E1 summation-count witnesses now reject. The host-patch gap text
now acknowledges the merged E1g fix. See `tools/codex_graph_scorecard.py:guard_witnesses`,
`4b7f69db69d:graph/patterns/graph-core-uso2-keep-start-count.json:handoff`.

Two **reader-only** issues reported, not bad historical data:

* `4b7f69db69d:tools/graph_core_scoreboard.py:main` rejects an empty
  `loco_structure_pct` for `m8919c08dd6`. In temporary copies, deleting
  the row or changing `usable` to 0 still prints a valid-looking n892,
  duplicating row two over it prints n893, and `nan` gives a non-finite
  rank, all exit 0. Use an independent full-MID and eligibility check,
  require finite prices >−100%, or explicitly require a trusted table.
* On the full M8192 control `n_sum_idx=None` is unknown but a single
  blank passes E1: `tools/graph_core.py:check_guard` checks exact emptiness
  while `_host_int` strips whitespace then defaults. Align missing-value
  handling. A shape match is not launch evidence.

**10:47 update.** At `d1899bc5606`, `tools/codex_graph_gates.py:verify_activity`
matches all 12,312 newly published retained-term flags and 685 support
counts against the earlier independent reconstruction. Removing just these
fields gives the same prediction and fold data as `4b7f69db69d`.
`d1899bc5606:notes/graph-core.md` §7.6 now uses the activity rule, calls out
the problem-weight reversal and no-selection subset, and no longer treats
identification as the only explanation. No change to decisions. Reproduce
with `python3 tools/codex_graph_gates.py --check --precise`.

## Final comparison at 35924204c7c

**Snapshot.** Fetched `pt/graph-core` at
`35924204c7c0bb587803d3c88024240db5c54db8` with `Phase: DONE` on
December 16, 2026. Relative to `d1899bc5606` the only change under
`graph/` is `graph/eval/predictions.csv.sha256`. The digest matches the
Git blob; the last commit changes only peer status. The active-term,
price, fold, catalogue and menu checks here therefore apply to the final
data. Use `python3 tools/codex_graph_scorecard.py --check` and
`python3 tools/codex_graph_gates.py --check --precise` for the pinned
replays. The historical folds hold out families or strata and purge
problems, **not** all other uses of the same tuned kernel, and not unseen
architectures. No claim of prospective transfer to gfx1260.

**Decision.** Retain the graph for narrowing validation, not for predicting
parity. Same observations, independent floors, and the same choice and
price rule for every model (`graph/codex/scorecard-common.csv:2`,
`gates-common.csv:2`, `scorecard-menus.csv:2`, `gates-menus.csv:2`). The
333-row score compares forecasts on individual edits; decision scores use
the 58 *complete* shared menus and reprice the fallback in the appropriate
fold. Fourteen opportunities require a real change, not a control.

| Model | ρ / median absolute log on 333 | Within floor | Unique active best / 14 | Both prices within 1 pp / 14 | Harms >1 pp / 40 active menus |
|---|---|---:|---:|---:|---:|
| Original independent | .688 / .04324 | 65 | 10 | 1 | 8 |
| Later signed interval | .542 / .01982 | 99 | 9 | 2 | 8 |
| Core structure | .587 / .03200 | 86 | 5 | 0 | 6 |
| Core gated structure | .253 / .01963 | 100 | 0 | 0 | 0 |
| Predict zero | undefined / .02050 | 98 | — | — | — |

The strongest rank has the worst median error. The best median error on
the overlap comes from the model with 37 ties on 40 active menus. Neither
is an enable criterion. The two interval hits are static gfx942:42 and
prepacked gate128; neither demonstrates a general USO repair or a
stealing win. The **full** independent and core cohorts (720 and 893)
are not interchangeable: interval beats zero by row but not by problem,
gated core by problem but not by row. This comparison does not train an
ensemble, post-select by family or turn the later diagnostics into blind
evidence.

**Final corrections verified.** `1d3d531a408:tools/graph_core.py:_absent`
now makes blank GSU and E1 summation count unknown. In both normal and
selective modes `tools/graph_core_scoreboard.py:load_validated` rejects
ten temporary alterations to the first row or header: empty price,
deletion, duplicate, eligibility, NaN, −100%, flag outside 0/1, outcome,
family and missing gated column. A valid bit flip could still pass then.
`854725f7d02:tools/graph_core_scoreboard.py:verify_digest,load_validated`
rejects a flipped flag with the original digest, and duplicated headers
and ragged rows even with regenerated digests. Intact and restored files
pass. Trust still starts at the pinned generator and its outputs. The
final §7.6 also corrects the selective fill result: on 647 rows ordinary
.03587 beats zero .03644, gated .03696 does not (`gates-selection.csv`,
`loso_fill_band,anchored,active`).

**Handoff addendum.** Four `pt/handoff-*` branches at final review: band
`6a55be3ebd7`, grouped-safe start count `423a131c1c6`, DTV swizzle
`387f4c285c2`, and `pt/handoff-col-transpose` `d0e4e4e1ab5`. The last is
outside the frozen peer catalogue (`35924204c7c:notes/graph-core.md` §9).
It is a **disabled** pattern, not a new win: in
`5f7fb92f5c8:graph/patterns/col-transpose-issue-lag.json:compensation`,
rewire column K starts, WGM=1 and shift=1 on the same kv8192 incumbent.
`2722efdab34:graph/edits/codex-col-transpose-issue-lag.json` predicted
0% vs on and −5.612% vs E1g. Recorded +0.562% [0.308, 0.786] vs on
and −5.061% vs E1g (`5f7fb92f5c8:data/codex_col_transpose_summary.csv:38,41,43`).
The former interval is not contained in ±0.479 pp; that fails parity,
not proof of a loss greater than the entire tolerance. No row-equivalence
claim. The private T/A control is a different action, not this patch or a
fresh holdout (`d0e4e4e1ab5:handoff/col-transpose.md:14,30,39,47`). No
historical scores were revised. Still no independent product series found
for panel/strip, column mode itself or preference reset. Keep validation
and the negative work-stealing handoff separate from enabling a feature.
