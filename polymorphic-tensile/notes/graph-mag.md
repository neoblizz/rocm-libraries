# graph-mag: graph-core phase 2, magnitude identification and held-out pricing

Session pt/graph-mag, 2026-12-16. Spec: `orchestration/specs/graph-mag.md` (deliverables 1-5).
Phase 1 is `notes/graph-core.md`; its section 11, step 5 is the experiment this session runs.

Labels follow the repo convention: **[F]** fact (read from code or derived exactly), **[M]**
measured (by this session unless another is cited), **[H]** hypothesis. Paths are relative to
`polymorphic-tensile/`.

## 1. Predeclared protocol (committed before any measurement of this session)

Everything in this section is fixed in the commit that adds it. The probe phase (1.3) reads
launch configuration only; the timing phase (1.4) starts only after the frozen predictions of
1.5 are committed. Nothing below is changed after the timing data exist; any later analysis is
labelled post hoc.

### 1.1 Why

[F] In phase 1 the su_removal LOCO fold priced channel camping with its priors, because purging
same-problem rows removed every non-Stream-K training row (`notes/graph-core.md` 7.6). Held out,
the graph lost to zero on magnitude (pooled median |log| 0.0312 structure / 0.0309 anchored
against 0.0257; su_removal 0.0295 against 0.0246), while in sample it won (su_removal 0.0217
against 0.0246). Whether camping magnitude transfers can only be decided with the camping
constants identified on problems disjoint from every evaluated one.

### 1.2 The identification set

- `data/graph_mag_idset_gfx1201.csv`, written by `tools/graph_mag_design.py` (`--check`
  re-derives it byte for byte). 108 cells on 76 problems (M, N, K), TN, batch 1, gfx1201.
- **Disjoint, fail-closed:** no ID problem (M, N, K) and no ID weight shape (M, K) occurs in any
  of the 61 csv files under `data/`, `bench/` and `graph/` that carry M/N/K-like columns
  (1029 problems, 398 weight shapes; `graph/measurements.csv`, i.e. every evaluation menu,
  included). An ID cell never shares its streamed weight panel with an evaluated cell.
- 16 public weight shapes not used elsewhere in the project (Qwen2.5 1.5B/14B/32B, Phi-2,
  Llama-3.2 3B, Gemma-2 9B, Llama-2 7B, Mistral-Nemo, StarCoder2 15B, Yi 34B, one synthetic
  square), K from 1536 to 27648, so K x bpe mod the 4096 B channel period takes 1, 2, 4 and 8
  row phases.
- Bands from `graph_core.regime` (public-peak roofline; nothing measured):

| rho band x token band | cells |
|---|---:|
| memory, t16 | 29 |
| memory, t64 | 4 |
| memory, t128 | 29 |
| transition, t128 (N 224) | 16 |
| transition, t512 (N 448) | 22 |
| compute, t2048 | 8 |

  K bands: K<2k 8, K2-4k 26, K4-8k 45, K>8k 29. Dtypes: f16 76, fp8 (f8/f8 -> f32) 18,
  bf16 8, bf8 (bf8/bf8 -> f32) 6.
- **Incumbent kernels only.** Each cell runs the heuristic top-1 under the OFF descriptor, i.e.
  the shipped gfx1201 library's pick on the baseline build (`~/pt-build/gfx1201/release`,
  `notes/baseline-gfx1201.md`), pinned for every arm. No other solution is ever launched.

### 1.3 Measurement

- Harness: `bench/gfx1201/uso_timing_harness.cpp` (session uso-fp8-r2), unchanged, compiled by
  `bench/gfx1201/build_uso_timing_harness.sh` into `~/pt-data/graph-mag/` (sha256 9c81300f3fbd...
  of the binary, e943c8b64402... of the source). Driver: `bench/gfx1201/graph_mag_id.sh`.
  Every process is one `orchestration/gpu-lock.sh` acquisition.
- The edit is USO = 1 on the matmul descriptor: the host clamp sets (StaggerU, stride shift,
  mapping) to 0 and nothing else (verified per cell from the probe, below). In graph terms it is
  `add_node(USO,mode=1)`, whose closure is SU 0, shift 0, mapping 0
  (`tools/graph_core.py` clamp:USO1->*), the su_removal family's edit.
- **Probe phase** (`--phase probe`, `TENSILE_DB=0x40`): one validated OFF and one ON launch per
  cell. Recorded: pinned index (must equal the OFF heuristic pick), kernel name, the resolved
  stagger triple OFF and ON, WGM, OCCUPANCY, GSU (low byte of internalArgs), grid. The full
  argument dump must differ only in the stagger (`args_only_stagger_differs`, the uso-fp8-r2
  check, including the GSU/flag bits). This is configuration, not performance.
- **Timing phase** (`--phase time`): two independent processes per cell (rep 0 walks the set in
  file order, rep 1 in reverse order, at a different time). Each: 15 rounds of
  OFF ON POL NUL NUL POL ON OFF, 10 ms blocks, 2 warm launches per block; `--mt-n-min 2^30`
  makes POL = OFF, so NUL and POL are both null arms.
- **Per-cell statistics.** Per round, an arm's time is the mean of its two blocks;
  on_r = ON/OFF - 1, nul_r = NUL/OFF - 1, pol_r = POL/OFF - 1. Per process, d_p = median_r on_r.
  The cell's delta is mean(d_0, d_1) in percent.
- **Noise floor, measured:** floor = max(median of |nul_r| over the 30 rounds of both
  processes, |d_0 - d_1| / sqrt(2)), in percent. It is a measured null/A-A floor in the sense of
  phase 1 (it enters within-one-floor counts).
- **Retention, fail-closed** (a dropped cell is listed with its reason and never fitted):
  both processes end in DONE with 15 rounds x 8 blocks; VALID pass for uso 0 and 1 in the probe
  and in both processes; SUPPORTED all 0; the pinned index equals the OFF heuristic pick and is
  the same in the probe and both processes, with the same kernel name; the probe has
  `args_only_stagger_differs` = 1 and the resolved OFF triple equals in both processes'
  validation dumps when present; per process |median nul_r| <= 1.0 % and |median pol_r| <= 1.0 %;
  the median block is not host-bound (host us per launch < 0.9 x GPU us per launch).

### 1.4 Graph inputs of an ID cell

- From the probe only: MT0, MT1, DepthU from the kernel name (`_MT<a>x<b>x<DU>_`), PGR from
  `_PGR<n>_`, SU / shift / mapping from the OFF triple; dtype, dtypeB and bpe_d from the stratum
  (fp8/bf8 output f32: bpe_d 4, as `graph_core_ingest.row_cell`).
- **Primary convention = the phase-1 ingest convention.** WGM, occupancy and GSU are NOT set,
  so the graph uses WGM 8, occupancy 1 and GSU 1, exactly as all 602 usable su_removal
  evaluation rows were priced (none of them carries occupancy or GSU; WGM is 8 or absent).
  Fitting and predicting with the same input convention is what makes the transfer test fair.
- **Secondary ("probe window") = deliverable 4, blind spot "window proxy vs real residency".**
  The same cells with WGM, occupancy (OCCUPANCY) and GSU set from the probe. Frozen and reported
  separately; it never replaces the primary.

### 1.5 Frozen before timing: the phase-1 model on new problems

After the probe and BEFORE the timing phase, `tools/graph_mag_id.py freeze` writes
`graph/edits/graph-mag-id-frozen.json` (committed, sha256 recorded): the predicted delta of
`add_node(USO,mode=1)` on every probed cell under

- (a) the phase-1 calibration, `graph/constants-v2.json` (fitted on all 849 trainable rows),
- (b) the priors, `graph_core.PRIOR_CONSTANTS` (what the phase-1 su_removal fold used),

each with the primary and the probe-window inputs. For camping edits the anchored and
structure arms coincide (the camping term never reads a base time), so one price per cell.
Scored after timing against zero: median |log((100+p)/(100+m))|, Spearman, within one floor,
sign accuracy on resolved rows (|m| > max(1, 3 x floor)), per rho band and token band. This is
a blind test of the phase-1 model on problems it has never seen.

### 1.6 The identification fit

- `tools/graph_mag_id.py fit`: **only kappa_camp, rho0 and I0**, on the retained ID cells,
  primary convention. Every other constant stays at the phase-1 su_removal LOCO fold's value,
  which is its prior (kappa_reuse 0, kappa_local 0, pow2_alias 0, ...), so an ID price is the
  CHANNEL_CAMPING term alone and no constant fitted on an evaluated row enters it.
- Objective, bounds and starts are phase 1's (`tools/graph_core_eval.py`): soft-L1 (f_scale 1)
  on (pred - y) / sqrt(noise^2 + 0.01^2) with y = log(1 + delta/100) and noise = floor/100;
  kappa_camp in [0, 5], rho0 in [0.05, 50] and I0 in [1, 8192] (rho0 and I0 in log space);
  two starts (the priors, and ALT_START), the lower cost wins.
- Reported: the three values, at-bound flags, identification (rows and problems whose prediction
  moves under a 1e-3 step), and leave-one-problem-out (LOPO) predictions, holding out every
  dtype of one (M, N, K) at a time.
- A secondary fit with the probe-window inputs is reported as the blind-spot arm.

### 1.7 Held-out scoring on the existing evaluation (deliverable 2)

- Frame = phase 1's LOCO over case families on the 893 usable rows of `graph/measurements.csv`,
  with phase 1's purge (`graph_core_eval.prepare`, `purge`, `predict_row`, `metrics`).
- **Arm `id`** (anchored and structure, as phase 1): in every LOCO fold, kappa_camp, rho0 and
  I0 are PINNED to the ID fit and removed from the fitted list; every other constant is refit
  on the fold's purged training rows exactly as phase 1 does. For su_removal this is the camping
  term alone with the ID triple (its fold trains on Stream-K rows only, so kappa_reuse and
  pow2_alias stay at their priors 0).
- **Arm `id_gated`**: as `id`, but in a rho band that the ID set does not identify the
  CHANNEL_CAMPING term is cut (its dlog set to 0), and a row whose remaining price is 0
  (|dlog| <= 1e-6) is ABSTAINED: no price, scored as 0 in the pooled figures and excluded from
  the priced-subset figures. A rho band b is identified iff the ID set holds >= 6 problems in b
  AND the LOPO median |log error| of the graph on the ID rows of b is below the zero
  predictor's median |log| on the same rows. Decided from ID data only, before the evaluation is
  scored. Ranks are always reported from the ungated `id` prices.
- The evaluation predictions are written to `graph/eval/graph-mag-predictions.csv` with its
  sha256 and committed before they are scored (the `graph_core_freeze.py` pattern).
- Reported per family and pooled (rows, and problems weighted once): Spearman from `id`, median
  |log| of `id`, of `id_gated` (pooled, and on its priced subset against zero on the same rows),
  of zero, and phase 1's LOCO arms for reference; su_removal per rho band and token band.
- **Success criterion (spec):** pooled held-out median |log| below zero's, or honest per-band
  abstention that beats zero where it prices; pooled rho not below phase 1's (0.549 structure,
  0.552 anchored). Each arm is reported against it; none is selected after the fact.

### 1.8 What would count against the graph

- [H] If kappa_camp, rho0 and I0 identified on disjoint problems still lose to zero on
  su_removal, the camping magnitude is regime-local (or the form is wrong), and the graph
  reports rank only outside the identified bands. That is the honest outcome the spec allows.
- [H] If the ID fit lands near the phase-1 in-sample values (0.321, 1.414, 8192), the phase-1
  in-sample win (0.0217 against 0.0246 on su_removal) is close to what held-out identification
  can give; a much different triple means the in-sample fit absorbed problem-specific effects.

### 1.9 Amendments made before any timing file was parsed

Both follow codex-review-3 R4 (`origin/pt/codex-review-3:polymorphic-tensile/sessions/codex-review-3/STATUS.md`).
Neither depends on a timing result: the only timing numbers seen before them were the bring-up
smoke test of one cell (`id-f16-5120x16x5120`, rep 0), which is re-measured like every other cell.

- **A0, measurement driver v2** (`bench/gfx1201/graph_mag_id.sh`, tag `graph_mag_id.sh/2`). The v1
  driver resumed on any file whose last line began with DONE, waited once (20 s) on a busy GPU and
  ignored the harness exit status. v2: the busy check runs inside the gpu-lock hold and refuses
  the cell after `--busy-wait-s`; each process is bound by a `PROV` line (sha256 of the harness,
  libhipblaslt, libtensilelite-host and the device-library tree it resolves); a configuration
  probe (TENSILE_DB=0x40) runs in the same lock hold just before each timing process and must
  reproduce the frozen probe row on every priced field (pin index, kernel name, MT, DU, PGR,
  stagger triples OFF/ON, WGM, occupancy, GSU, internal-args low 16 bits, grid,
  args-only-stagger-differs); every harness exit status is recorded and must be 0; a cell is
  resumed only from a terminal file. `tools/graph_mag_id.py cells` parses the exact frame
  (header = predeclared cell and arguments; BUSY none; PROV; HEUR; POLICY; SUPPORTED all 0;
  PIN; VALID uso=0 then uso=1 pass; CAL; 15 x 8 BLK in ABBA order; DONE; EXIT 0; stderr only
  the HIP signal-pool leak warning) and requires one PROV across all cells; `graph_mag_id.py
  selftest` checks that 26 single corruptions are refused. The v1 timing files (83 cells of
  process 0) were set aside unparsed (`~/pt-data/graph-mag/raw-v1-timing-unparsed/`); all timing
  comes from v2 (`~/pt-data/graph-mag/raw2/`).
- **Claim scope.** The harness validation compares 64 sampled outputs per arm with a CPU
  reference (`bench/gfx1201/uso_timing_harness.cpp:553-596`); it is a correctness guard, not a
  bitwise check. Nothing in this session's ID data supports a determinism claim; it is timing
  only.
- **A1, pinned fail-closed disjointness** (`tools/graph_mag_design.py`). v1 read the working
  tree and silently skipped unreadable rows and unknown column conventions (rows/cols/depth).
  v2 reads every csv under `polymorphic-tensile/` at the session base commit with git (file list
  and blobs pinned by `MANIFEST_SHA`), classifies each file (TRIPLE, PROBLEM, DERIVED, SHAPE,
  NO-IDENTITY), refuses any row it cannot resolve except two listed aggregate-row forms
  (`graph_edit_uso` POPULATION rows, `su0_decisions` rule rows), and checks problems in both
  axis orders and weights against both the (M, K) and (N, K) of every recorded problem;
  `--selftest` checks the refusals. Result: 1029 recorded problems (913 as unordered axis
  pairs), 490 weight pairs, 241 shape names in 185 files (63 TRIPLE, 1 PROBLEM, 8 DERIVED,
  25 SHAPE, 88 NO-IDENTITY). Every ID problem stays disjoint, in both axis orders. One ID
  weight does not: (3072, 8192) is the (N, K) of the gfx950 feature-enable cell
  1024 x 3072 x 8192 (`data/feature_enable_*_gfx950.csv`; not an evaluation row). Its four f16
  cells (`id-f16-3072x{16,128,224,448}x8192`) are removed from every ID statistic
  (`data/graph_mag_idset_amendments.csv`); they are still timed, and their files are not parsed.
  The ID set used below is 104 cells on 72 problems.

### 1.10 Declared secondary analyses (added after 1.1-1.8, before any timing file was parsed)

- **Kernel overlap (codex-review-3 R2).** Problem-disjoint is not kernel-disjoint: an ID cell can
  run the same incumbent kernel as evaluated cells. Report, for the retained ID cells, which
  incumbents (solution index; macro key = dtype, MT0, MT1, DU) also serve gfx1201 evaluation
  rows, and score the held-out arms additionally on the evaluation rows whose macro key matches
  NO retained ID incumbent (kernel-disjoint subset), against zero on the same rows. The primary
  scores of 1.7 stay primary; this subset is a transfer check, not a selection.
- **Identical support (codex-review-3 R4, scoring).** Every comparison with zero uses the same
  rows (and, problem-weighted, the same problems) for both; the abstaining arm is reported on
  all rows (abstentions scored 0) and on its priced subset against zero on that subset.
