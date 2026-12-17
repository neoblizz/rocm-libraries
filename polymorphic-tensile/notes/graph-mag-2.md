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
