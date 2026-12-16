# Independent graph-edit back-test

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
| test | 722 | Model inputs available; includes controls and noisy measurements, not 722 independent samples |
| proxy | 597 | Launch identity or exposure not established, one-shot, or re-analysis; kept for audit |
| history | 27 | Selection baselines only; partial observations of the rejected cross-kernel intervention |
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
