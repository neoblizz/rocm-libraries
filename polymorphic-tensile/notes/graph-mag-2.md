# graph-mag-2: graph-core phase 3, kernel-disjoint magnitude and the four named mechanisms

Session pt/graph-mag-2, 2026-12-16. Spec: `orchestration/specs/graph-mag-2.md`. Phase 2 is
`notes/graph-mag.md` (its section 6 lists the four mechanisms this session adds); phase 1 is
`notes/graph-core.md`.

Labels: **[F]** fact (read from code or derived exactly), **[M]** measured (this session unless
cited), **[H]** hypothesis, **[D]** design analysis on identification data only (in sample, used
to choose a form; never a held-out result), **[R]** reviewer figure (computed by a cited
codex-review-4 tool at a cited commit and quoted, not recomputed by this session). Paths are
relative to `polymorphic-tensile/`.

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

## 2. Deliverable 0: housekeeping

- [F] `ba8faffef01`: `tools/graph_mag_design.py` repinned to `d41ad64c59a`. The 185 csv files
  give the same manifest digest, and `--check` and `--selftest` pass.
- [F] `ed23745b09a`: `tools/graph_core.py:predict` returns a structured block
  (schema `polymorphic-tensile/graph-core-predict/1`): priced terms with their edge ids,
  unpriced nodes, closure and mechanism edge ids, and explicit `partial` and `unpriced` flags.
- [F] `3a01f1bedde` and `3bf087d08f2` (D0 worker):
  - `graph/param-graph.json` schema 2: a stable id and an explicit confidence on each of the
    4023 edges. The rule is in `graph/schema-v2.md`. `tools/param_graph_migrate.py --check`
    proves that only those fields and the schema bump changed.
  - A schema key on `graph/edits/graph-core-p3-frozen.json`, with one verifier
    (`tools/graph_viz/p3_record.py`). The record equals the frozen bytes plus the key line.
  - The viewer reads both, plus predict's structured flags.
  - One rebuild command: `tools/graph_viz/rebuild.sh`.
  - codex-review-4 R31 reconstructs the param-graph bytes independently and finds the P3
    record byte-equivalent.
- [F] Rebuild with GRID_FILL (codex-review-4 R30/R32): see 2.1.

### 2.1 Overlay rebuild, additions ledger and structured flags (`5318d6bf017`, D0 worker)

- [F] `graph/graph-v2.json` is rebuilt from today's `tools/graph_core.py`: 83 nodes (28
  mechanism, 14 external) and 216 edges, now with GRID_FILL, `archCaps.FillSlots` and the fill
  edges.
  - The committed overlay had 81 nodes and 210 edges and lacked `perf:GRID_FILL->TIME` (R30).
  - A viewer test now requires the committed overlay to equal what graph_core builds.
- [F] Additions ledger, `graph/graph-additions.json` (R30). The retrodiction records are
  evidence-pinned and never re-minted. Each one stores what `touched()` returned against the
  overlay of its day.
  - The ledger names that historical overlay: `graph/graph-v2.json` at `4b7f69db69d`, 80 nodes
    and 208 edges, sha256 `fe082c97...`.
  - It lists what each later commit added:
    - `e5091c57a69`: MALL_RESIDENCY and 2 edges;
    - `a203ffda77e`: GRID_FILL and 4 edges, including `perf:SummationSplit->GRID_FILL`;
    - `368b0573440`: `archCaps.FillSlots` and 2 edges.
  - The viewer checks each record against today's overlay minus the additions. It refuses:
    - a malformed ledger;
    - a duplicate commit or id;
    - an id the overlay lacks;
    - a ledger id that a record stores;
    - an addition missing from the ledger.
  - `tools/graph_viz/additions.py --check` (rebuild step 2) checks this against git:
    - the historical blob;
    - that the overlay minus the additions is exactly the historical topology;
    - that each entry is exactly what its commit added, by building graph_core at the commit
      and at its parent.
  - Its `--self-test` refuses six damaged ledgers that the offline check accepts. Live what-if
    cuts still render offline.
- [F] `tools/graph_core.py` changes only the structured output and the path text:
  - R32/R44: every priced stealing toggle carries a zero-dlog QUEUE term with its edge ids. The
    STREAMK total is unchanged.
  - R32: KRing is unpriced in both directions, alone or inside a combined edit. An unknown
    (`unpriced` true) is now distinguishable from a numerical zero.
  - R45: `mechanism_edge_ids` lists only edges present in the supplied graph. Cut ones move to
    the new fields `cut_terms` and `cut_edge_ids`. The fields are additive, so the predict
    schema stays `/1`.
- [F] R42: `tools/graph_viz/generate.py` refuses a malformed `evidence.sha256` line, and a second
  line for the same file even with the same digest.
- [M] No price moved (checked again by me at `34a55cd11db`):
  - graph_core, M1, M4, split and sets checks pass;
  - the p3 E predictions, the M2 score and the E score regenerate byte for byte (the p3 freeze
    JSON differs only in the graph_core digest it records);
  - the worker found all 1,026 ledger results identical outside `structured`.
- [M] Viewer and reviewer checks, all without `--diagnose`:
  - `test_graph_viz.py`: 21 tests pass.
  - `rebuild.sh` with the browser check: no tracked drift.
  - `codex_review_d0build4.py --browser`: the overlay matches the rebuilt bytes, and the HTML
    matches the direct build.
  - `codex_review_d0build4.py --guards`: 0 of 7 damaged inputs render.
  - `codex_review_structure4.py --cycles --cut`:
    - 1,026 ledger rows match;
    - none of the 54 toggles lacks queue edges;
    - 27 queue cycles, maximum residual 7e-18;
    - 27 cuts with 0 pp incremental and no cut id still named.
- [F] The D0 "+4.421 vs -47.789%" structure discrepancy (R32) came from the stale overlay. The
  witness is the M2 cell 2048x128x11008, `USO=1; g=2`, at the p3 constants:
  - -47.789% through the overlay and the compiled graph alike;
  - +4.421% only when `perf:GRID_FILL->TIME` is cut, which is what the stale overlay priced.
- [D] This witness checks structure, not magnitude.
  - Its -47.79% against the measured s2 of -46.68% is in sample: the p3 fill constants were
    fitted on the 13 split ID problems, this one included.
  - The magnitude open question on this pin is the K dependence (section 8).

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
  every arm), with the tier camping constants. The LOPO below is **conditional**: only the fill
  and split constants are refitted per fold. The camping constants are the full-set tier fit,
  which includes the uso1 rows of all 13 held split problems (codex-review-4 R27). It is not a
  whole-pipeline LOPO.

  | candidate | conditional LOPO problems |
  |---|---:|
  | nofill | 0.1369 |
  | fill_cu | 0.1623 |
  | **fill_wgp** (chosen) | **0.0963** |
  | zero | 0.1580 |

  fill_wgp has reduce_eff at its lower bound 0.
- [M] Correction (codex-review-4 R27): GRID_FILL and the split constants move **no** E price.
  With fill_bw_frac set to 0, all 253 graph_core-priced E rows keep their prices. The only
  term above 1e-6 on those rows is CHANNEL_CAMPING (166 rows, both arms). An earlier draft of
  this line said GRID_FILL moved the two kernel_substitution rows; that was wrong. So p3 on E
  is the tier camping term, the band gate and the M3 Stream-K freeze, nothing else.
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
- [M] Per problem (codex-review-4 R25): the reviewer's recomputation of C1 gives .18347 (primary)
  vs .18631 (zero), with a paired gap CI of [-.952, +.140] that includes 0. C1 holds on rows,
  as frozen, but it is not a general per-problem win.
- [F] R25 fix (`b2da5746e1c`): `score` now reads the ledger through `m2_cells()` (pinned,
  committed, regenerated from the raw manifest). The committed score reproduces byte for byte.
  The reviewer's damaged-ledger check (`codex_review_fill_guard4.py b2da5746e1c`) now scores
  0 of 16 damaged ledgers; it scored 15 of 16 before the fix.

## 5. M3: Stream-K per-split cost (S) and partial-tile path ratio (P), MI300X node

Full record: `notes/graph-mag2-sk.md` (worker). Edit records:
`graph/edits/graph-mag2-sk-frozen.json` and `graph/edits/graph-mag2-sk-split-chain-saturation.json`.

- [D] Two edits of `add_node(StreamK)` were frozen before timing (`3ad736bf4c1`), with
  constants from the phase-2 cells only:
  - **A**: a per-split chain cost, split_us x ceil(log2 f) on a proxy depth, plus a fixup
    multiplier.
  - **B**: no fixed latency and a DRAM first-touch efficiency.
- [M] The frozen test on the nine admissible new cells fails for both:

  | | median abs log |
  |---|---:|
  | A | 0.374 |
  | B | 0.357 |
  | zero | 0.289 |
  | unchanged phase-2 model | 0.147 |

  A prices the small k-splits as slowdowns, but they run 21-77% faster
  (`notes/graph-mag2-sk.md` 2.1).
- [F] Identification on the 30 pass/pass Stream-K ID rows (R14, `048df86e664`):

  | variant | LOPO |
  |---|---:|
  | A (selected) | 0.0392 |
  | B | 0.0622 |
  | zero | 0.0650 |

  - The gate prices P (0.019 vs 0.046), C (0.020 vs 0.041) and S (0.200 vs 0.430).
  - W abstains (0.026 vs 0.013). G abstains: no ID data.
- [M] Mechanism: per-wave device saturation dominates (sat_rho 0.291). The partial-tile fixup
  costs about 15% (fix_gamma 0.145). The per-split cost per proxy level is small (0.28 us).
  The geometry is a proxy, not a launch capture (R14).
- [M] Fragile: dropping the two rows with a two-arm floor above 5% selects B, and then P
  abstains.
- [M] On E (section 7), the M3 primary freeze prices 17 rows and abstains on 35. Those 17 rows
  carry p3_gated's priced-subset gain: rows 0.0237 vs zero 0.1011, problems 0.0222 vs 0.0859.

## 6. M4: the cap pins, a test only (A2)

### 6.1 Edit, freeze, measurement

- [D] The edit under test is the case-study recovery pattern on kernel 10555 (MT128x256x32, f16
  TN, N = 512):
  - **C** = `add_node(USO,mode=2)`: column-only mode. The host re-aims the stagger on M tiles,
    and two K starts become 32 (word 0x02200001, pre-cap host).
  - **F** = `add_node(USO,mode=2);set(StaggerU=2)`: the cap of pt/handoff-col-band-cap
    (`c2208e89851`), two starts inside the WGM band (word 0x02020001, capped host).
  - **A** = the shipped launch with StaggerU on (0x22200001, capped host).
  - **N** = A on the pre-cap host, an A/A null across the two host libraries.
- [D] Frozen predictions. These are the p3 prices already frozen on E (`8bf40fa2e9a`), copied
  with their mechanism paths into `graph/edits/graph-mag2-m4-frozen.json`. The record was
  frozen at 17:22:52 and committed in `c74d64f235c`, before any timing. The tool is
  `tools/graph_mag2_cap.py`.

  | cell | C/A | F/A | F/C (derived) |
  |---|---:|---:|---:|
  | 14336x512x4096 | -0.247 | 0 | +0.247 |
  | 8192x512x8192 | -0.188 | 0 | +0.188 |
  | 28672x512x8192 | -0.160 | 0 | +0.161 |

  - C moves the mechanism state from S = 2, D_g = 2 to S = 32, D_g = 16. Only
    CHANNEL_CAMPING moves (16 edges, `perf:StaggerU->K_START_SPREAD` through TIME).
  - F keeps S = 2 and D_g = 2. Its only mechanism edge is `clamp:USO2->StaggerUMapping`, and no
    term is priced. That is the model's state; it does not show that F has no reuse cost
    (codex-review-4 R33).
  - Every frozen prediction (at most 0.25 pp) lies inside the 0.5 pp minimum floor (R33).
  - p3_gated abstains on every contrast (transition band).
- [M] Measurement setup:
  - Local gfx1201 workstation, ROCm 7.2.0, 17:23-17:26 (2026-12-16), under the GPU lock.
  - `bench/gfx1201/uso_col_parity_ab.sh ab`, unchanged: 4 repeats x 8 slots
    (OFF COL E1 E1 COL OFF nA nB), one process per slot.
  - One hipblaslt-bench binary, one libhipblaslt and one set of code objects for every arm. Only
    libtensilelite-host differs: capped `6f2eb805...` (.text 4,747,288 bytes) vs pre-cap
    `5dbd7832...` (.text 4,746,616).
  - The args probe (`data/graph_mag2_m4_args_gfx1201.csv`) shows the three words and one
    kernel per cell. Every slot ran on one solution UID.
  - All 12 rep-cells are complete.
  - Files: `data/graph_mag2_m4_ab_gfx1201.csv` (timing), `data/graph_mag2_m4_cells_gfx1201.csv`
    (reduction), `data/graph_mag2_m4_gate_gfx1201.csv` (bitwise gate),
    `data/graph_mag2_m4_raw_manifest.txt`.
  - The reduction tool needed one fix after the timing. It required a numeric UID, but the bench
    prints an encoded one, so the reduction refused before writing anything. Only the format
    check changed; the frozen rule ("one UID per cell") did not.
  - Reader hardening after codex-review-4 R33/R34. The reduction is unchanged byte for byte.
    - Gate files: exact grammar (header, three ordered NONFINITE/ALGO pairs on 10555, 512
      columns, geometry, dtype, layout, fill, alpha, ran = 1, the timed kernel). The committed gate
      table is regenerated from the committed raw gate files (`data/graph_mag2_m4_gate/`,
      digests in the manifest).
    - Timing rows: canonical slot positions, min <= mean, finite CV and a known adaptive status.
    - UID: every slot must carry the pin's UID 366143595390346780 (handoff/col-band-cap.md:13).
      The bench prints it in base62 as `0uR2wNK3i2jU`.
    - `graph_mag2_cap.py selftest` refuses all 38 damaged timing, kernel and gate copies.

### 6.2 Result (`graph/eval/graph-mag2-m4-score.json`, frozen reduction on mean_us)

| cell | C/A | F/A | F/C | floor |
|---|---:|---:|---:|---:|
| 14336x512x4096 | -1.55 | +1.64 | +1.97 | 6.76 |
| 8192x512x8192 | **+6.47** | **-4.94** | **-8.68** | 3.80 |
| 28672x512x8192 | **+11.43** | +0.20 | **-11.31** | 9.67 |

Bold values are beyond the floor. Positive means slower.

- [M] The floors are large:
  - The A/A null (nB/nA, identical launches) moves -8..+23% on single repeats.
  - The OFF drift within a block (slot 5 vs slot 0) reaches 8.5%.
  - At 4 repeats, process-to-process variation on this card dominates.
- [M] **C1 (cap direction): FALSE.**
  - p3 says F/C > 0, by at most 0.25 pp. That is inside every floor, so "right" would have
    needed a larger response than predicted (R33).
  - Measured F/C is -8.7% and -11.3%, beyond the floor, on 8192x512x8192 and 28672x512x8192:
    wrong on both.
  - Unresolved on 14336x512x4096.
- [M] **C2 (magnitude): FALSE.**
  - p3 ties zero (median abs log 0.0335 for both, over the six direct contrasts).
  - F/A ties by construction.
  - p3's C/A sign is wrong wherever C/A is resolved.
- [M] **C3 (the real host reproduces the forced packet): TRUE, but weak.** Each API F/A lies
  inside the forced-packet interval of `handoff/col-band-cap.md` once that interval is widened
  by the floor. The widened intervals are 9-20 pp wide.
- [M] **C4 (parity with StaggerU on, within noise): TRUE.**
  - F/A <= +floor on all three cells. This is a one-sided no-slowdown check, not an equivalence
    interval (R33).
  - On 8192x512x8192, F is faster than A beyond the floor (-4.9%).
- [M] **C5 (bitwise column clause): TRUE.**
  - COL and E1 pass on every cell: one distinct column, first_diff -1, one output hash over 3
    repeats, on the timed kernel.
  - The clause compares hashes: all 512 per-column FNV-1a 64-bit hashes are equal, and so is
    one whole-output hash over the repeats. It is not a collision-free byte comparison
    (`bench/gfx1201/uso_r2_gate_harness.cpp:600-660`).
  - OFF fails the clause on every cell, as expected with StaggerU on: 2 distinct columns, first
    difference at column 256 (the N-tile boundary).
  - The capped and uncapped column outputs have different hashes. Only equal columns are
    promised, not equal summation order.
- [M] Post hoc sensitivity: min_us, chosen after the frozen result was seen; it is in the score
  file under its own key. The picture is the same:
  - C/A +5.9 / +9.4 and F/C -10.2 / -10.4 are resolved on the two larger cells.
  - F/A is unresolved on all three cells: -1.49, -2.75, +0.01. The forced-packet medians are
    -1.48, -1.30, +0.03.

- [R] codex-review-4 R36-R38 checks (`tools/codex_review_cap_score4.py`, `..._cap_guard4.py`,
  `..._cap_trials4.py`):
  - They reproduce all 24 raw digests, the 96 slots, the reduction, the score and the edit
    record.
  - The reviewer's additions:
    - 85 slots converged, 2 stable and 9 noisy (max CV 1.89). Repeats without a noisy slot:
      2, 2 and 1 of 4.
    - C2 per problem: 0.0559 vs zero 0.0551, paired gap [-0.0012, +0.0009].
    - On the two larger cells all four F/C repeats are negative. Under iid fair signs, four
      paired repeats give at best a two-sided probability of 2/16. Mirrored slots need not give
      iid signs.
    - The gate supports within-launch column uniformity only: replicated columns, alpha 2^-10,
      while the timings ran at alpha 1. It binds the index and kernel symbol, not a printed UID
      or packet word, and makes no claim across arms.
  - R38 fix: the raw manifest is pinned to its first publication (`78550a77c99`), with each
    file listed once. Every cell must hold all four complete repeats before a score is written.
    The data meet both conditions, so nothing changed.

### 6.3 Reading

- [M] The cap/reuse blind spot is confirmed on fresh, paired, real-API data. Spreading two K
  starts to 32 inside a WGM band costs +6% to +11% on the two larger cap problems, and the cap
  removes that cost. The graph prices the same spread as a 0.2% camping gain.
- [H] Workgroups that share an A or B panel no longer read the same K chunk at the same time, so
  reuse of the panel in L2/MALL falls. No graph term carries panel reuse across concurrently
  resident workgroups as a function of K-start spread. SHARED_OPERAND_REUSE exists, but its
  kappa is 0 in p3 (graph-core 8.1: no common nonnegative kappa fits the 10555 pins).
- [D] Data for a structural reuse term now exist:
  - C/A and F/C resolved on 8192x512x8192 and 28672x512x8192;
  - unresolved on 14336x512x4096 (K = 4096, the smallest working set of the three).
  - A2 still applies: these are E kernels, so a term fitted on them may not price E.
- [D] Recovery pattern (`graph/edits/graph-mag2-m4-cap.json`):
  - Remove the N-tile stagger driver for column-only determinism (`add_node(USO,mode=2)`), then
    modify StaggerU (`set(StaggerU=2)`).
  - What the data show (narrow wording, codex-review-4 R40):
    - no slowdown against StaggerU on beyond the floor on all three cap pins (one-sided);
    - within one launch, all 512 column hashes equal at the gate's alpha 2^-10 with replicated
      columns.
  - This is not equivalence at every alpha, across launches, or between the capped and
    uncapped arms.
  - The patch series is pt/handoff-col-band-cap (`handoff/col-band-cap.md`).
  - Remaining caveat: these are stress pins on one kernel. The handoff's scope limits still
    apply (no q512, FP8 or 10132 extrapolation).
- [F] For the handoff's upkeep: its note warns not to infer a paired F/C comparison from
  separate panels. M4 measures F/C paired, in the same mirrored blocks as A and C (6.2;
  `data/graph_mag2_m4_ab_gfx1201.csv`, `data/graph_mag2_m4_cells_gfx1201.csv`).
  - The note and its series are on another session's branch, so this session does not edit
    them. The M4 rows are available for the curator to add.
  - M4 times every arm through the library's own host path. The capped host computes F's word
    and the pre-cap host computes C's (6.1; `bench/gfx1201/uso_col_parity_ab.sh` changes only
    the host library and the USO request). The note's timed packet went through a fixed-arg
    hook instead.

## 7. E score (`graph/eval/graph-mag2-e-score.json`, `5fa30ac79d8`)

[F] Inputs:
- The frozen p3 and p3_gated prices (`8bf40fa2e9a`, sha256 `4b03aabe...`). A3 chose the camping
  form tier, which prices only the memory band. GRID_FILL is fill_wgp. Stream-K comes from the
  M3 primary freeze.
- The legacy arms, pinned.
- E: 305 rows, 145 problems.
- Bootstrap as in 1.5 (2000 resamples, seed 20261216, paired with zero). Intervals are on arm
  minus zero.

[M] Main table. Medians of abs log; zero is 0.0247 (rows) and 0.0223 (problems) on all of E.
"Problems CI" is the 95% interval of arm minus zero on problems.

| arm | rows | problems | Spearman | problems CI |
|---|---:|---:|---:|---|
| p1_loco anchored | 0.0293 | 0.0269 | 0.362 | [+0.0007, +0.0141] (worse than zero) |
| p1_loco structure | 0.0294 | 0.0282 | 0.362 | [+0.0009, +0.0152] (worse than zero) |
| p2_id anchored | 0.0247 | 0.0230 | 0.354 | [-0.0023, +0.0036] |
| p2_id_gated anchored | 0.0255 | 0.0228 | 0.397 | [-0.0023, +0.0040] |
| p3 anchored | 0.0242 | 0.0223 | 0.387 | [-0.0040, +0.0028] |
| p3 structure | 0.0246 | 0.0226 | 0.274 | [-0.0039, +0.0032] |
| **p3_gated anchored** | **0.0230** | **0.0214** | 0.416 | [-0.0045, +0.0011] |
| p3_gated structure | 0.0231 | 0.0216 | 0.256 | [-0.0040, +0.0014] |
| p3_gated priced subset, anchored (102 rows / 68 problems; zero 0.0549 / 0.0428) | 0.0427 | **0.0304** | 0.687 | [-0.0206, +0.0084] |
| p2_sk anchored (52 / 28; zero 0.0690 / 0.0552) | 0.0608 | 0.0541 | 0.764 | [-0.0410, +0.0580] |

- [M] **Success criterion: NOT MET.** Both parts fail.
  - The p3_gated priced subset beats zero at the point (0.0304 vs 0.0428 per problem), but its
    interval includes 0.
  - The Spearman of p3 on E is 0.387 (anchored) and 0.274 (structure). Both are below 0.549.
    The priced subset's 0.687 is not the overall rank (codex-review-4 R28).
- [M] Abstention: 203 of 305 rows abstain under p3_gated:
  - camping-type terms in the transition and compute bands;
  - KRing and substitution, always;
  - the Stream-K W and G strata.
- [M] Where the priced-subset gain comes from (p3_gated priced, per family; per problem, rows
  in brackets):

  | family | rows / problems | p3_gated | zero |
  |---|---|---:|---:|
  | Stream-K | 17 / 10 | 0.0222 (0.0237) | 0.0859 (0.1011) |
  | column_mode | 11 / 6 | 0.1025 (0.1038) | 0.1100 (0.1164) |
  | su_removal | 74 / 58 | 0.0360 (0.0433) | 0.0285 (0.0428) |

  - The camping term ties zero on rows and loses per problem on its own family.
  - 44 of the 102 priced rows carry a frozen price of exactly 0: 37 su_removal, 4 column_mode
    and 3 Stream-K.
  - On the 58 nonzero priced rows (39 problems), p3 is worse than zero at the point: .0693 vs
    .0656, interval [-.048, +.040] (codex-review-4 R28).
- [M] By rho band (p3_gated anchored, problems):
  - memory 0.0379 vs 0.0433 (115 rows);
  - transition and compute equal zero (cut).
- [M] Sensitivities (A1, A4, R10; p3_gated anchored, problems, interval vs zero). None
  replaces E.

  | sensitivity | rows / problems | p3_gated vs zero | interval | priced subset | interval |
  |---|---|---|---|---|---|
  | E minus the cap problems (A1) | 257 / 142 | 0.0214 vs 0.0219 | [-0.0040, +0.0010] | unchanged (102 / 68) | |
  | E minus K12 (A4) | 301 / 144 | 0.0214 vs 0.0219 | [-0.0040, +0.0009] | 0.0293 vs 0.0426 | [-0.0207, +0.0127] |
  | numeric solution index (A4) | 209 / 66 | 0.0158 vs 0.0180 | [-0.0210, 0.0000] | 0.0222 vs 0.0688 | [-0.1645, -0.0004] |
  | whole problems (A4) | 137 / 112 | 0.0243 vs 0.0255 | [-0.0074, +0.0015] | 0.0261 vs 0.0360 | [-0.0219, +0.0073] |
  | indexed, non-custom, measured floor (R10) | 146 / 58 | 0.0143 vs 0.0180 | [-0.0253, 0.0000] | 0.0439 vs 0.1613 | [-0.2493, -0.0068] |

  - Two secondary priced slices exclude 0: numeric index and R10. codex-review-4 R29 checks the
    R10 slice:
    - It survives removing K12.
    - No architecture alone resolves, and the structure arm does not beat zero.
    - It is one of several secondary cuts, not the registered 102/68 test.
  - It is conditional evidence for prioritizing checks, not a success.
- [F] codex-review-4 R28 independently verifies all 396 panels and 180 intervals of the score
  file.
- [R] Family decomposition of the 102 priced rows (codex-review-4 R40,
  `tools/codex_review_escore4.py 8895e395e70 --families`; R0 draws, same support for both
  medians; secondary contrasts only).
  - 62 of the 68 priced problems belong to one family and 6 to two, so the family problem counts
    overlap.

  | priced panel | rows / problems | rank | p3_gated | zero | 95% gap |
  |---|---|---:|---:|---:|---|
  | Stream-K anchored | 17 / 10 | 0.856 | 0.0222 | 0.0859 | [-0.2710, -0.0252] |
  | Stream-K structure | 17 / 10 | -0.538 | 0.0247 | 0.0859 | [-0.0675, +0.0823] |
  | column_mode only | 11 / 6 | 0.942 | 0.1025 | 0.1100 | [-0.0337, -0.0024] |
  | su_removal only | 74 / 58 | 0.555 | 0.0360 | 0.0285 | [-0.0030, +0.0203] |
  | all but Stream-K | 85 / 58 | 0.595 | 0.0371 | 0.0293 | [-0.0028, +0.0195] |
  | Stream-K forecasts set to zero | 102 / 68 | 0.536 | 0.0433 | 0.0428 | [-0.0016, +0.0192] |

  - Architecture and family are confounded. The 17 priced Stream-K rows are on gfx942 (8) and
    gfx950 (9), including three zero forecasts; all 85 others are on gfx1201.
- [R] The anchor (codex-review-4 R43). All 17 priced Stream-K forecasts use the measured
  incumbent time as their reference.
  - Anchored to structural, with the gates fixed, moves 14 prices, all in this family.
  - Structure minus anchored on E: 0.02157 vs 0.02143, interval [-0.00102, +0.00188].
  - On the 17 rows: 0.02473 vs 0.02218, interval [-0.01434, +0.34853].
  - So the rank reversal without the anchor is real, but the anchor is not a resolved
    magnitude gain. The incumbent and the edit were measured in the same historical trial,
    so this is prediction conditional on that reference, not a forecast before acquisition.
- [H] Reading:
  - The tier camping term was identified on stagger-removal ID rows.
  - On kernel-disjoint E its priced rows give no magnitude gain.
  - The 0.687 rank of the priced subset is a **mixed** figure (R40). Without Stream-K it is
    0.595, and su_removal alone gives 0.555.
  - The priced-subset point gain decomposes numerically to the Stream-K rows (M3). With the
    Stream-K forecasts set to zero, p3_gated loses to zero at the point. This is a numerical
    decomposition, not a causal claim: the Stream-K rank reverses without the incumbent
    anchor, and family and architecture are confounded. The positive 10-problem slice is not
    an architecture-wide rule.
  - The missing physics that this session measured but did not price:
    - the reuse cost of K-start spread (M4);
    - the split background on full grids (M2, and pt/codex-mech's ordering witness in 8).

## 8. Cross-comparison with pt/codex-mech (read after every freeze of this session)

Sources: `origin/pt/codex-mech` `ac875819498` (Phase DONE), `notes/codex-mech.md`. The
codex-review-4 checks are R23, R25 and R26.

- [F] Timing:
  - codex-mech froze its mechanisms and identification at `76fd1895a6e`, before fetching this
    branch, and its forecasts at `a1f964b879e` (16:28:09).
  - Its M2 projection `5e8aad9d9e8` (16:56:09) came after the M2 freeze here (16:54:39,
    committed 16:54:52) and after the first M2 timing header (16:55:03). It is a prior-rule
    replay, not a pre-acquisition forecast (R23).
  - Nothing in this session read codex-mech before the p3 E freeze.
- [M] **M3, the six admitted new contrasts** (this session's MI300X timing, `cadbe20211f`;
  their `tools/codex_mech_cross_score.py`). Per problem against zero:

  | panel | codex-mech | A | B | zero |
  |---|---:|---:|---:|---:|
  | S (3) | **0.169** | 0.912 | 0.514 | 1.092 |
  | P (3) | 0.089 | 0.102 | 0.125 | **0.026** |

  - On S, codex-mech's frozen exposed-span model beats A and B (intervals exclude 0) and zero.
  - On P, zero wins.
  - These are two kernels already in both trainings, not a kernel-disjoint test.
  - On the 12 historical S+P cells the order flips: codex-mech 0.329 vs A 0.043 and B 0.036.
    But that is in-sample for A and B, so it is diagnostic only.
- [F] **M3 geometry disagreements** (their `graph/codex-mech/peer-sk-design.json`; R14 agrees).
  The M3 worker's geometry is a labeled proxy. Its fixup counts for 201, 202 and 206 (35, 160
  and 213 cuts) differ from both decodings codex-mech considers. The partial transfers on 204
  and 205 count 192 and 104 with the owners. Peak segment depth on 207-209 is two, not three.
  The structural forecasts disagree even in sign on 203, 204 and 207.
- [F] There is no mutual E test: none of codex-mech's P3 MIDs is in E.
- [M] **M2**. 33 matched actions, six sign conflicts.
  - Example: 10638 g8, codex-mech -19.1% vs fill_wgp +30.2%; measured +5.9%.
  - Per problem against the clamp (codex-mech's endpoint), 8 problems on 6 pins:

    | grids | codex-mech | fill_wgp | fill_cu | nofill | zero |
    |---|---:|---:|---:|---:|---:|
    | all | 0.185 | 0.201 | 0.170 | 0.302 | 0.193 |
    | under-filled (4) | 0.147 | 0.123 | 0.080 | 1.154 | 0.941 |
    | full (4) | 0.225 | 0.212 | 0.215 | 0.209 | 0.130 |

  - No difference between the two models is resolved.
  - Both fill terms beat their own cut on under-filled grids. Neither helps on full grids.
  - Three of the four under-filled problems are on one pin (10591), so this does not generalize.
  - Equal kernel weighting reverses codex-mech's point against zero (R26).
- [M] **Ordering witness** (codex-mech, R26). Both problems are on pin 10591 at g2 with eight
  workgroups: 2048x128x11008 and 2048x128x24576. In codex-mech's model, shorter K minus longer
  K (vs clamp) must be positive, +0.98 to +3.94 pp. Observed: -18.41 pp.
  - fill_wgp here predicts +0.5 pp vs clamp. Its uso1 cost on 24576 is +9.25% (measured +3.40%)
    and its s2 is -41.4% (measured -26.5%).
  - Against base it predicts -4.1 pp. The sign is right but the size is a fifth of the measured
    -20.2 pp.
  - [H] Neither model has the K dependence of the split's background on this kernel.
- [D] What the two sessions agree on:
  - the fill credit on deeply under-filled grids is real (C2 here; their under panel);
  - a single fill coefficient does not carry full grids;
  - Stream-K saturation and exposure dominate the per-split chain cost;
  - the M3 proxy geometry needs a launch capture before counts are trusted.
