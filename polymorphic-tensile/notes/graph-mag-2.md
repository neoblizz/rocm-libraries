# graph-mag-2: graph-core phase 3, kernel-disjoint magnitude and the four named mechanisms

Session pt/graph-mag-2, 2026-12-16. Spec: `orchestration/specs/graph-mag-2.md`. Phase 2 is
`notes/graph-mag.md` (its section 6 lists the four mechanisms this session adds); phase 1 is
`notes/graph-core.md`.

Labels: **[F]** fact (read from code or derived exactly), **[M]** measured (this session unless
cited), **[H]** hypothesis, **[D]** design analysis on identification data only (in sample, used
to choose a form; never a held-out result). Paths are relative to `polymorphic-tensile/`.

## 1. Predeclared protocol (committed before any phase-3 price on the evaluation exists)

Everything in this section is fixed by the commit that adds it. Later changes are amendments,
labelled with their time and reason; analyses not described here are labelled post hoc.

### 1.1 What phase 2 left open

[F] (`notes/graph-mag.md` 2.4, 6.) The held-out win of phase 2 was carried by rows that share a
kernel key with its identification set: on the 409 rows with neither key, the graph scored
0.0258 against zero's 0.0254 (rows) and 0.0241 against 0.0236 (problems), rank 0.400, and on
the su_removal subset its memory-band prices lost to zero where they priced (0.0380 vs 0.0277,
105 rows). The success criterion was not met.

### 1.2 Deliverable 1: the kernel-disjoint split E

`tools/graph_mag2_split.py build` writes `graph/eval/graph-mag2-split.csv` (structure only, no
measured value) and `graph/eval/graph-mag2-split.json`; `check` re-derives both byte for byte.

- **Universe.** The 893 usable MIDs of phase 2's frozen predictions
  (`graph/eval/graph-mag-predictions.csv`, sha256 pinned), joined to `graph/measurements.csv`
  (sha256 pinned).
- **Kernel keys of a row.** Macro key (arch, dtype, MT0, MT1, DU) and solution key (arch, dtype,
  solution index) when the row carries one. A row without MT0, MT1 and DU cannot be shown
  kernel-disjoint and is not in E (fail closed; there is none).
- **Identification kernels (every cell, retained or not).** The graph-mag ID set (108 probed
  gfx1201 cells), the graph-mag split set (7 gfx1201 problems, four pins) and the graph-mag
  Stream-K set (30 gfx942 cells, five incumbents): 34 macro keys and 39 solution keys. Phase 2's
  overlap check used the 92 retained ID cells only and did not cover the split and Stream-K
  sets; E is stricter.
- **Design problems.** Before this split existed I printed the measured rows of two gfx1201
  problems while reading the option_b pins: 4096x128x14336 and 3584x128x18944 (10 rows of the
  candidate E, every family and dtype). They are removed. No other measured value of a candidate
  E row was read by this session before this commit. (The aggregate phase-2 scores of section
  1.1 were read, as published.)
- **Result [F].** E = 305 rows on 145 problems: su_removal 185, column_mode 46, streamk+ws 52
  (gfx942 27, gfx950 25), col_stagger_cap 10, codegen_kring 10, kernel_substitution 2. On
  gfx1201, 140 rows have a working set (A + B + D) that fits the 64 MiB MALL and 113 do not.
  578 rows share a kernel key with an identification set; 10 are design-problem rows.
- **E stays fixed.** Every identification set added by this session (sections 3-6) or by
  pt/codex-mech is checked with `graph_mag2_split.e_kernel`: a new cell whose incumbent has a
  macro or solution key of an E row is dropped before its freeze. If pt/codex-mech's set uses an
  E kernel anyway, the cross-comparison (section 8) is reported on E minus those kernels, and the
  primary result of this session is unaffected (its arms never read codex-mech data).

### 1.3 Arms scored on E

Every arm's E prices are frozen (committed with sha256) before E is scored.

| arm | what | constants |
|---|---|---|
| zero | predicts 0 | none |
| p1_loco (anchored, structure) | phase 1 LOCO (`graph/eval/predictions.csv`, pinned) | fitted on other case families of the corpus (not kernel-disjoint) |
| p2_id, p2_id_gated (anchored, structure) | phase 2 (`graph/eval/graph-mag-predictions.csv`, pinned) | camping triple from the ID set; others refit per LOCO fold on the corpus |
| p2_sk | phase 2 Stream-K held-out prices (`graph/eval/graph-mag-sk-predictions.csv`) where they exist | Stream-K set |
| **p3** (anchored, structure) | this session's graph with the mechanism edits of sections 3-6 | **identification sets only**: no constant is fitted on any corpus row; every constant without ID data stays at its prior |
| **p3_gated** | p3 with predeclared per-band abstention (1.4); abstentions scored as 0 | as p3 |

### 1.4 Abstention gate of p3 (decided from identification data only, before E is scored)

- Camping-type prices on gfx1201 (every edit whose price is the camping, span, reuse or packing
  term): a rho band (graph_core.rho_band of the public-peak rho: memory, transition, compute) is
  PRICED iff the identification rows of this term (phase 2 ID set plus this session's new
  gfx1201 cells, retained) hold at least 6 problems in that band AND the leave-one-problem-out
  median |log| of p3 on those rows is below zero's on the same rows. Elsewhere the term is cut;
  a row whose remaining price is 0 abstains. (Phase 2's rule, `notes/graph-mag.md` 1.7.)
- Stream-K prices (gfx942, gfx950): priced per stratum (whole-tile W, partial-tile P, skinny
  k-split S, controls C, as `graph_core.streamk_structure` assigns it) iff the Stream-K
  identification data of that stratum give a LOPO median |log| below zero's (section 5).
- Unpriced mechanisms (KRing, kernel substitution) always abstain.

### 1.5 Metrics (deliverable 1 and the success criterion)

- Error of a price p against a measurement m (percent): |log((100 + p)/(100 + m))|.
- **Rows**: median over E rows. **Problems**: per problem (arch, M, N, K, batch, as phase 2's
  `problem` column) the median over its rows, then the median over problems.
- Spearman rho of the ungated arm on E rows.
- **Uncertainty**: problem-cluster bootstrap, phase 2's specification (codex-review-3 R19):
  problems in first-seen order of `graph/eval/graph-mag2-split.csv`; 2000 resamples with numpy
  `default_rng(20261216).integers(0, P, P)`; arm and zero paired within a resample; statistic =
  arm minus zero, for rows (median over every row of the drawn problems, with multiplicity) and
  for problems (median over drawn problems of the per-problem median); 95% interval by linear
  percentiles at 2.5 and 97.5.
- Reported for every arm: all of E (abstentions scored 0), and by family, arch, tier, rho band
  and token band. For p3_gated also its priced subset against zero on the same rows and
  problems, with the same bootstrap.
- **Success (spec):** p3 per-problem median |log| below zero's on E with a 95% interval of the
  difference that excludes 0, at least on the priced bands (p3_gated priced subset); Spearman of
  p3 on E >= 0.549; abstention elsewhere. Each arm is reported against it; none is selected
  after the fact. An honest negative is a valid outcome.

### 1.6 Order of work

1. This protocol and E (this commit).
2. Housekeeping (deliverable 0): schema v2 IDs and confidence, P3 schema version, structured
   unpriced flags, viewer rebuild (section 2).
3. Mechanisms (deliverable 2), each a graph edit with a frozen prediction committed before its
   measurement: (1) USO-clamp cost (section 3), (2) split fill gain (section 4), (3) Stream-K S
   and P (section 5, MI300X node), (4) cap pins (section 6).
4. Identification of the new constants on the new identification data only; freeze p3 and
   p3_gated on E; score (section 7); cross-compare with pt/codex-mech after both freezes
   (section 8).

### 1.7 Amendments (each committed before the step it governs; none moves E)

- **A1, disclosure correction (2026-12-16, before any p3 price exists).** Section 1.2 says no
  other measured value of a candidate E row was read before E was committed. That is not right.
  At 16:06 (before `ebf1d9b8718`, 16:12) I read `handoff/col-band-cap.md` lines 1-80. They print
  three cap-versus-shipped medians (F/A) for the cap problems: 14336x512x4096 -1.480%,
  8192x512x8192 -1.297% and 28672x512x8192 +0.034%. I also read
  `graph/patterns/graph-core-col-band-cap.json` without its `measured_recovery` field. All
  three problems are in E on gfx1201: 48 rows, 36 on kernel 10555. By family: su_removal 18,
  column_mode 17, codegen_kring 6, col_stagger_cap 5, kernel_substitution 2. E stays fixed.
  Every arm is also reported on **E minus the three cap problems** (257 rows, 142 problems) as a
  disclosed-contamination sensitivity, next to the other sensitivities below. No constant is fitted
  on these values.
- **A2, M4 is a test only (before any M4 measurement).** The cap pins run kernel 10555, which is
  an E kernel. Their M4 measurements are taken only after the p3 and p3_gated E prices are
  frozen. No constant fitted on M4 data enters any E price. M4 is scored as a frozen-prediction
  test of the cap/reuse edit (section 6) and nothing else.
- **A3, forms after M1 (before M2's freeze).** The M1 test (section 3) falsified part of the tier
  form. Any camping form considered after it is identification on identification rows only
  (phase-2 ID, M1 and M2 cells; all kernel-disjoint from E). Every candidate is listed with its
  leave-one-problem-out score in section 3. p3 takes the candidate with the best LOPO
  per-problem |log| on those rows, chosen before the E freeze. No E value is read.
- **A4, sensitivities (codex-review-4 R1/R5; reported, none replaces E).**
  - E minus the four K12 rows (lines 96, 139-141): the peer-disjoint ceiling of 301 rows and 144
    problems, if pt/codex-mech identifies on K12.
  - E restricted to rows with a numeric solution index.
  - Whole problems: problems with no row excluded by kernel overlap.
  - The legacy arms (p1_loco, p2_*) flagged on the rows where their own fold's fit touched the
    same kernel key.
- **A5, numbering.** M1 is section 3, M2 section 4, M3 section 5 and M4 section 6. Tool
  docstrings that said "section 2" for M1 mean section 3.

## 3. M1: USO-clamp cost on skinny-N pins (MALL_RESIDENCY) and the p3 camping form

### 3.1 Edit, freeze, measurement

- [D] Edit (`tools/graph_core.py`, commit `e5091c57a69`): node MALL_RESIDENCY, edges
  `der:mall_bytes->MALL_RESIDENCY` and `perf:MALL_RESIDENCY->MEMORY_BOUNDNESS`. When the warm
  working set batch x (A + B + D) fits the 64 MiB MALL (gfx1201 only, arch flag
  `mall_tier_camping`), the camping roofline sees r / mall_bw_ratio. Prior 1 leaves every price
  unchanged.
- [F] Set and freeze:
  - 22 cells, `data/graph_mag2_m1_set_gfx1201.csv`, design commit `0977b4d0bea`.
  - Probe 22/22 admitted.
  - Frozen arms `tier` (kappa 0.1988, rho0 2.094, I0 8192, m 6.365) and `flat` (the phase-2
    triple, m 1), both fitted on the phase-2 ID cells only.
  - `graph/edits/graph-mag2-m1-frozen.json`, commit `c7fa8405e8d`, sha256 439a55c2..., before
    any timing.
- [M] Measurement: local gfx1201 workstation, ROCm 7.2.0, phase-2 harness and driver v2, 2
  processes x 15 rounds. 19/22 retained; 3 dropped by the null rule
  (`data/graph_mag2_m1_cells_gfx1201.csv`, commit `43c45396436`).

### 3.2 Result (frozen-prediction test, `graph/eval/graph-mag2-m1-score.json`)

| arm | median abs log | zero | Spearman |
|---|---:|---:|---:|
| tier | 0.0820 | 0.0907 | 0.598 |
| flat | 0.0579 | 0.0907 | 0.270 |

- [M] DRAM-member cost > MALL-member cost in all 4 retained N=128 pairs. Claim true.
- [M] The N=16 MALL member is positive. Claim true.
- [M] "MALL members near 0 at N >= 128": false (9728x128x3072 +8.6%, 6144x224x4096 +9.5%).
- [M] "tier |log| <= flat |log|": false.
- [M] Option-B crossing on pin 10613: K drives the cost (K14336: +39.8/+31.3%; K18944:
  +65.3/+68.1%), the reverse of the modular row-phase model.
- [H] MALL slices are tied to DRAM channels, so low-D camping persists inside the MALL.
- [R, codex-review-4 R15, independently recomputed] Paired tier minus flat +0.0241 [-0.0324,
  +0.0366]. Only 3/5 same-pin pairs clear max(floor). Both arms beat zero on these 19
  problems, tier only barely. Neither shows a tier-specific magnitude gain.
- [R, R12] The K=7680 pair uses two pins (10472 vs 10434). On the same-pin subset the ordering
  claim holds in 3 of 3 pairs.
- [R, R12] The memory-only replay (`805781784a8`, `tools/graph_mag2_camp.py`) is exploratory
  and unfrozen. Spearman 0.48/0.51 on 92 cells, magnitudes off 3-10x. It was not used to fit or
  confirm anything.
- Reader hardening (R13, `2335ee84dbc`):
  - `graph_mag2_id.guard()` pins the freeze and the ledger.
  - `selftest` refuses 16 ledger faults and 5 freeze faults.

### 3.3 The p3 camping form (A3: chosen on identification rows only, before the E freeze)

Rows: every gfx1201 USO=1 clamp cost on a kernel disjoint from E, each set through its own
fail-closed reader (`tools/graph_mag2_p3.py camp_rows`):
- phase-2 ID 92;
- phase-2 split set uso1 arm 5;
- M1 19;
- M2 uso1 arm 8.

Total 124 rows on 99 problems. Primary launch window, as every E row.

The camping candidates are the only two forms considered. Leave-one-problem-out (LOPO), medians
of abs log (`graph/graph-mag2-p3-constants.json`):

| candidate | constants (full fit) | LOPO problems | LOPO rows | LOPO rho |
|---|---|---:|---:|---:|
| flat | kappa 0.1944, rho0 1.840, I0 539, m 1 | 0.0279 | 0.0237 | 0.486 |
| **tier** (chosen) | kappa 0.2309, rho0 1.752, I0 765, m 4.25 | **0.0254** | 0.0221 | 0.626 |
| zero | - | 0.0254 | 0.0234 | - |

- [D] Rule A3 picks the lowest LOPO per-problem value: tier. It ties zero per problem (0.0254
  vs 0.0254) and is below zero on rows (0.0221 vs 0.0234).
- [D] Gate (1.4) for tier:

  | rho band | problems | LOPO rows | zero | decision |
  |---|---:|---:|---:|---|
  | memory | 59 | 0.0301 | 0.0458 | PRICED |
  | transition | 32 | 0.0154 | 0.0136 | cut |
  | compute | 8 | 0.0036 | 0.0035 | cut |

- [D] By source, tier LOPO problems vs zero:
  - p2_id 0.0176 / 0.0182;
  - p2_split 0.0267 / 0.0469;
  - M1 0.0809 / 0.0907;
  - M2 0.0547 / 0.0163. The M2 uso1 rows are mostly near 0, and the model prices +5..+14%.
- [D] GRID_FILL candidates were fitted on the 52 split ID rows (13 problems: phase-2 split + M2,
  every arm), with the tier camping constants:

  | candidate | LOPO problems |
  |---|---:|
  | nofill | 0.1369 |
  | fill_cu | 0.1623 |
  | **fill_wgp** (chosen) | **0.0963** |
  | zero | 0.1580 |

  fill_wgp has reduce_eff at its lower bound 0. On E it moves only the two kernel_substitution
  rows, which always abstain when gated.
- [D] Every other p3 constant stays at its prior.
- [D] Stream-K rows take the M3 primary freeze (section 5).

## 4. M2: split fill gain on under-filled grids (GRID_FILL)

- [D] Edit (`a203ffda77e`, `368b0573440`): node GRID_FILL with edges:
  - `perf:SummationSplit->GRID_FILL` and `perf:GRID_FILL->TIME`;
  - `der:CONCURRENCY_WINDOW->GRID_FILL`, `der:archCaps.CUCount->GRID_FILL`,
    `der:archCaps.FillSlots->GRID_FILL`, `der:WorkGroup->GRID_FILL`.

  Formulas:
  - W = min(tiles x GSU, resident window);
  - f_c = min(1, W/64) (fill_cu) or min(1, W x cover/32) (fill_wgp);
  - f_m = min(1, W x fill_bw_frac/64);
  - dlnT = ln(smax(r/f_m, 1/f_c)/smax(r, 1)).

  The fill_wgp basis rests on [F]: rocisa emits no `.amdhsa_workgroup_processor_mode`
  (`rocisa/include/code.hpp:1424-1468`), so gfx1201 kernels run in the default WGP mode.
- [F] Set:
  - 16 f16 TN problems in two predeclared batches (`a203ffda77e`, `d49194d85d3`).
  - 11 admitted (5 share an E kernel key).
  - Frozen arms nofill, fill_cu and fill_wgp (primary), constants fitted on the phase-2 split
    cells only, flat camping (`graph/graph-mag2-fill-constants.json`).
  - `graph/edits/graph-mag2-m2-frozen.json`, commit `ad8d825786c`, freeze 16:54:39, before any
    timing.
- [M] Timing: local gfx1201, ROCm 7.2.0, `bench/gfx1201/graph_mag_split.sh` unchanged, 4
  repeats x 12 mirrored slots. 8/11 retained (`767e3ab34dc`). The 1536x128x14336,
  1280x128x12288 and 1536x256x8192 problems were dropped by the 3% null rule.

| split arms (24 rows) | median abs log | Spearman |
|---|---:|---:|
| nofill | 0.434 | -0.01 |
| fill_cu | 0.161 | 0.85 |
| fill_wgp (primary) | 0.163 | 0.83 |
| zero | 0.186 | - |

- [M] C1 TRUE: the primary is below nofill and zero.
- [M] C2 TRUE: all three problems at 8 workgroups (W/32 = 0.25) run 55-69% faster with a split.

  | problem | s4 measured | s4 frozen fill_wgp |
  |---|---:|---:|
  | 2048x128x11008 | -68.7% | -69.2% |
  | 2048x128x24576 | -55.6% | -67.1% |
  | 2048x64x16384 | -66.4% | -65.8% |

- [M] C3 FALSE: on 2560x128x10240 (W = 40, the only retained problem that separates the bases),
  fill_cu's 0.154 beats fill_wgp's 0.280.
  - s2/s4 measured: -9.4/-13.1%.
  - fill_cu: -11.0/+1.3.
  - fill_wgp: +1.2/+14.9.
  - The two dropped W=40/48 problems also measured split gains (-6..-12%). They are not scored.
- [H] One 4-wave workgroup per WGP does not saturate it, so occupancy, not WGP count, sets the
  fill on these grids.
- [M] Split cost on full grids is wrong in both directions:
  - overpredicted on 1024x256x12288 and 1024x192x14336 (s8 +4.8/+0.7% measured, about +60%
    predicted);
  - underpredicted on 768x128x16384 s2 (+36.8 vs +9.7).
- [F] Correction: commit `767e3ab34dc` says 7/11 retained. The correct count is 8/11.
