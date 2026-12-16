# The graph-edit procedure: introducing an optimization into a tuned kernel stack without re-tuning

Session `staggeru` phase 3, branch `pt/staggeru`. Implementation: `tools/graph_edit.py`.
Target arch for the worked example: gfx1201 (RX 9070 XT, RDNA4), local workstation, ROCm 7.2.

**Evidence tags**, as in the other notes: **[V]** verified from source (path:line), **[M]** measured
on hardware, **[H]** hypothesis.

---

## 0. What this is, and the one-paragraph answer

A *graph edit* is a change to the tuning-parameter graph: remove a node, clamp it, add one, or
rewire its edges. The question this procedure answers is the one that makes such a change
affordable: **given a library that was already tuned with the node present, which shipped size
entries does the edit actually change, by how much, and what replaces them — using arithmetic and
a handful of confirmatory measurements instead of a re-tune.**

The procedure works, with a sharply uneven split between its two halves. Its **stratification** —
deciding which entries are affected and which are provably untouched — is reliable, cheap and was
the thing that produced new knowledge here: it found that 13 406 gfx1201 entries (7.3% of the
active library) that phases 1 and 2 had declared safe to convert are in fact the *riskiest* entries
in the library, and a targeted 96-run experiment confirmed it. Its **magnitude prediction** is
much weaker: of the five strata, two carried predicted deltas that this session's own validation
falsified or found badly biased. The honest summary is that a graph edit lets you *find the
entries that need measurement* with high confidence and *predict their delta* with low confidence,
and that is still a very large saving, because the first problem is the one with 10⁵ entries in it.

Where the procedure is used to *choose* rather than to predict, it holds up: on the worst-regressing
LLM shapes, a 4-measurement-per-entry shortlist plus an incumbent guard recovers **85%** of what a
780-measurement-per-entry brute force recovers (§6.4 V2), against roughly half for the ad-hoc rule
it replaces.

---

## 1. The procedure

Five steps. Steps 1-3 are free (no GPU); step 4 is the only one that costs measurements; step 5 is
unconditional.

```
INPUT: arch A, edit E = (kind, parameter p, value v), shipped logic L for A, parameter graph G

1. STRUCTURAL CLOSURE  -- what the edit necessarily drags with it
     forced   <- {q : q reachable from p over constraint|derivation edges of G}
     inert?   <- does p reach code generation, or is it a runtime argument?
     if inert: the CPU assembly A/B is vacuous; it will report "identical" and mean nothing
     assert selection-stability: does the heuristic key on p? (if not, compensation must be
            written into the logic explicitly -- the library will not re-select on its own)

2. STRATIFY           -- which entries change, and by how much if we do nothing
     for each size entry e in L:
         f  <- regime features of e (effective value of p after device-side clamps,
               occupancy along the short free dimension, K depth in tiles, ...)
         s  <- first stratum of the regime model whose predicate matches f
         e.predicted_delta <- s.delta +/- s.band        # stated BEFORE measuring
     entries in a stratum with delta == 0 by construction are DONE -- never measured

3. GENERATE CANDIDATES -- for entries the stratum flags as at risk
     cands(e) <- solutions already shipped and applicable to e's problem shape
                 (a graph edit does not invent solutions; it re-points selection at
                  existing ones, which is why no kernel regeneration is needed)

4. RANK AND SHORTLIST  -- spend the measurement budget
     rank cands(e) by SEVERAL complementary structural scores, not one
     shortlist <- round-robin across the scores up to the budget b
     measure the shortlist and the incumbent, >= 4 repeats, ABBA

5. GUARD              -- unconditional
     keep the incumbent unless a candidate is MEASURED faster on both mean_us and min_us
```

The three claims that make this more than a restatement of "try some alternatives" are in §2, §3
and §4: which edges may be used for what, why the shortlist must be diversified, and why the guard
is not optional.

---

## 2. Which edges mean what — and the measured inversion

`graph/param-graph.json` carries four edge kinds (`notes/param-graph.md` §2.3). They are **not**
interchangeable, and the procedure assigns each a single job. `graph_edit.py edit-info` prints this
table for any edit.

| kind | role | propagates the edit? | may nominate a substitute? |
|---|---|---|---|
| `constraint` | causal / structural | yes | **no** — it is applied, never searched |
| `derivation` | causal / structural | yes | **no** — same |
| `codegen` | trait-coupling | no | **yes** — the only kind that legitimately can |
| `empirical` (NMI) | co-occurrence | no | **no** — see below |

### The inversion [M]

The empirical edges are the tempting ones: they are weighted, they are derived from hundreds of
thousands of real tuning decisions, and a strong one looks exactly like a lead. On this edit the
weight ordering turned out to be **inverted** with respect to usefulness.

| StaggerU's partner | NMI (conditional) | used as a ranking signal |
|---|---:|---|
| `WorkGroupMapping` | **0.410** (gfx1151), 0.264 (gfx942) — its strongest | median winner rank **~550 of 780**, i.e. chance |
| `DepthU` | 0.057 (gfx942), 0.031 (gfx1151) — near the graph's floor | median winner rank **24** |
| `MacroTile0` | 0.020 (gfx1151) — at the floor | (the tie-breaker in the same rule) |

Source for the NMI values: the `empirical` edge evidence blocks in `graph/param-graph.json`; source
for the ranking outcome: `notes/su0-retune.md` Task 3 Finding 2. **[M]**

The reason is not subtle once stated. A strong co-occurrence edge in a *tuned* library means the
two knobs were adjusted together by whoever tuned it. That is a statement about the tuner's search
path, not about whether one knob can do the other's job. `WorkGroupMapping` co-varies with
`StaggerU` because `select_staggerU` *reads* WGM to estimate the L2 tile shape
(`shared/origami/src/origami/origami.cpp:618`) — they are coupled as *inputs to the same decision*,
which is the opposite of being substitutes for each other.

**Rule: pick substitution candidates by mechanism, never by edge weight.** Name the physical trait
the removed node provided, then ask which parameter reproduces *that*. For StaggerU the trait is

> decorrelating the K-loop start offset across concurrently resident workgroups, so that
> workgroups streaming the same A rows do not issue the same global-read addresses at the same time

and the parameters that reproduce it are `DepthU` (a deeper K slab spreads reads over K
structurally) and the macro-tile dimensions (a smaller tile changes which workgroups are
co-resident and how much A they share). Both sit at the *bottom* of the co-occurrence ranking.

### A limitation found by running the tool, not by reasoning about it [V]

For `StaggerU` the graph reports **zero** `codegen` edges — the one kind the table above licenses
for substitution. `StaggerU` is read only inside `KernelWriterAssembly.py`, below the
`min_codegen = 6` shared-function threshold, so no trait-coupling edge survives. **The graph could
not have nominated `DepthU`; the mechanism had to.** This is a real gap in the graph for exactly the
class of parameter this project cares about — runtime arguments with narrow codegen footprints — and
any future edit should expect to supply the trait by hand rather than read it off the edges.

---

## 3. Candidate generation and scoring

### 3.1 The candidate set is the shipped solution pool

A graph edit does **not** generate new kernels. For `clamp:StaggerU=0` this is exact rather than
approximate: the three stagger fields are TensileLite *internal args*
(`SolutionStructs/Naming.py:78-91`), so the edit changes no device code at all — six variants
generated byte-identical `.s`/`.o`/`.hsaco`/`.co` from four distinct generator cache keys, and a
whole-library rebuild left **152 of 152 code objects byte-identical** (`notes/su0-retune.md` Task 0a
and Task 4a). **[M]** The candidate set for an entry is therefore just "the solutions hipBLASLt
already considers applicable to this problem shape", ~780 of them per entry on gfx1201.

Two consequences the procedure encodes:

- **The CPU assembly A/B is vacuous for a codegen-inert edit.** `projects/hipblaslt/harness/ab.md`
  puts it first in the verification order; here it reports "identical" for every kernel, correctly,
  while carrying no information about the risk. `edit-info` says so in its output so a reviewer
  cannot read "asm identical" as "no performance risk".
- **Compensation cannot be left to the library.** The heuristic keys on problem shape, not on the
  stagger: the converted library selected the identical solution index in **all 332** fairpair
  groups (`notes/su0-retune.md` Task 4b). **[M]** A replacement must be written into the logic as an
  explicit per-entry solution change.

### 3.2 Three scores, doing two different jobs

| score | what it is | fitted? | best at |
|---|---|---|---|
| `qe_tw` | tile-quantization efficiency, then tail-wave fill. Needs only the CU count. | **no** | robustness |
| `du_mt0` | DepthU descending, then MacroTile0 ascending — the trait-substitution score | yes, on the 10-shape corpus (`su0-retune` Task 3) | sharpness |
| `occ_roof` | occupancy-limited roofline returning an absolute predicted µs | no | global rank correlation (Spearman +0.475) |

`occ_roof` is a **rank** predictor only, and the gap is large enough to be worth a number: graded
against the 7 800-candidate ground truth, its predicted candidate/incumbent *time ratio* is
typically **2.6× off** (median |log-ratio| error 0.95; p75 3.9×, p90 5.4×), while its rank
correlation with measured time is **Spearman +0.475**. [M] Columns derived from it therefore carry
a `_RANKONLY` suffix in `data/graph_edit_uso_gfx1201.csv`, so nobody reads `+1100%` as a prediction.

**Ordering candidates for a shortlist and predicting a delta are different jobs, and no single
score is best at both.** `occ_roof` has the best global rank correlation and is therefore what the
tool uses for candidate-level predicted deltas; it is simultaneously the *worst* of the three at
picking the extreme tail, which is what a shortlist needs. `du_mt0` is the reverse.

---

## 4. Back-test (offline, no GPU)

Graded against the recorded enumeration from phase 2: **10 shapes × ~780 candidates = 7 800 timed
solutions** (`~/pt-data/su0-retune/task3/candidates.csv`). The metric is the **fraction of the
achievable gain** (incumbent → measured best) that a budget-3 shortlist captures. Reproduce with:

```bash
python3 polymorphic-tensile/tools/graph_edit.py backtest \
    --truth ~/pt-data/su0-retune/task3/candidates.csv --budget 3
```

| shortlist rule | median | mean | mean 95% CI | worst entry |
|---|---:|---:|---:|---:|
| `qe_tw` alone (structural, unfitted) | 84.9% | 81.2% | [67, 91] | **+27%** |
| `du_mt0` alone (phase 2's fitted rule) | **90.2%** | 57.8% | [3, 95] | **−175%** |
| `occ_roof` alone | 72.5% | 66.3% | [48, 78] | −12% |
| **`qe_tw` + `du_mt0` (diversified)** | **90.8%** | **81.7%** | [62, 94] | **0%** |
| all three (diversified) | 85.9% | 80.4% | [61, 93] | 0% |
| random shortlist (control, 200 draws) | 73.6% | 41.1% | — | −110% |

### What this does and does not show [M]

**It is not a clean win for diversification, and the paired comparison says so.** Against
`du_mt0` alone the diversified shortlist is worth **+23.9 pp on the mean, 95% CI [−5, +77]** — a CI
that spans zero — and it is in fact **worse on 8 of the 10 entries**, by 1-13 pp each. Its entire
advantage comes from one entry (`llama3-70b-q_M512_BBS`) where `du_mt0`'s top-3 is *worse than the
incumbent*, scoring −175%, and the diversified shortlist scores 0%.

So the correct claim is narrow: **diversification does not raise the typical outcome, it removes the
catastrophic one**, and it pays a few points of median to do it. That is still the right trade for a
production flow, because the catastrophe is unbounded and the median loss is not.

**Why the floor is exactly 0% and not negative** is worth stating, because it is the mechanism, not
luck: `qe_tw` ranks the *incumbent itself* first on **4 of the 10 entries**. A score that
independently re-derives the human tuner's choice on 40% of entries is doing something real — and
it means the shortlist contains a built-in guard arm, which costs nothing because the incumbent has
to be measured anyway (§5).

**Budget matters more than the rule.** Same diversified shortlist, varying budget:

| budget | measurements | % of brute force | median | mean | worst |
|---:|---:|---:|---:|---:|---:|
| 1 | 10 | 0.1% | 0.0% | **−4.1%** | **−209%** |
| 2 | 20 | 0.3% | 85.9% | 71.8% | 0% |
| **3** | **30** | **0.4%** | **90.8%** | **81.7%** | **0%** |
| 5 | 50 | 0.6% | 93.5% | 85.6% | +27% |
| 8 | 80 | 1.0% | 93.5% | 87.2% | +27% |

**Budget 1 is actively harmful** (mean −4.1%): a single analytic pick, trusted without an
alternative, loses more than it gains. The useful budget starts at 2 and saturates around 5.

### Three caveats that bound all of the above

1. **n = 10 entries.** Read the CIs, not the point estimates. Every number in the table has a CI
   wider than the differences between rows.
2. **The ground truth is one-shot timing** (`su0_compensate.py enumerate --iters 10`). Phase 2 found
   a top-3 pick that looked best at one shot and measured **+107%** against shipped under 4 repeats.
   These fractions grade the *ordering*; they are optimistic as an estimate of delivered time.
3. **Partly in-sample.** `du_mt0` was fitted on this exact corpus by phase 2, and I chose `qe_tw`
   from a family of about six candidate scores by looking at this corpus. `qe_tw` has no fitted
   constants, which limits but does not eliminate the selection effect. The out-of-sample test is
   §6.

---

## 5. The incumbent guard

Unconditional, and it is what makes a weak predictor safe to deploy:

> Keep the incumbent unless a candidate is **measured** faster, on both `mean_us` and `min_us`, at
> ≥ 4 repeats, ABBA-interleaved.

Phase 2 measured the value of exactly this: on its worst-case set, the `SU=0` arm with the
analytical replacement ran **+16.09%** against shipped, and the same arm with the guard applied ran
**+6.28%** — the guard recovered more than half the remaining loss by declining to ship two bad
picks (`notes/su0-retune.md` Task 3 Finding 4). **[M]** The guard costs one extra measurement per
entry, which the shortlist is already making anyway.

**Never ship on a one-shot timing.** Rank on them; confirm with repeats.

---

## 6. Worked example: `uso:mandatory` / StaggerU-off on gfx1201

### 6.1 The edit, and why USO is the same edit

Uniform summation order does **not** exclude staggered solutions from selection. It **clamps** them:
`calculateAutoStaggerU` sets `StaggerUMapping = StaggerU = StaggerUStrideShift = 0` when the mode is
on — `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1704-1709` — placed deliberately
*after* the `TENSILE_FIXED_STAGGERU*` env overrides and *below* the `staggerUParamsCache` write.
Its selection gate refuses nothing on gfx1201. **[V]** (Taxonomy and gate analysis:
`notes/uniform-summation-order.md` on branch `pt/uniform-summation-order`, which owns the USO
correctness question; this note does not duplicate it.)

So **`uso:mandatory` ≡ `clamp:StaggerU=0`**: stagger off, selection unchanged — exactly the world
phase 2 measured with `TENSILE_DISABLE_STAGGERU=1`. The compensation problem is identical, and this
section's results apply to both routes.

### 6.2 Stratification over the whole library

```bash
python3 polymorphic-tensile/tools/graph_edit.py scan --arch gfx1201 --out data/graph_edit_population_gfx1201.csv
```

**250 457 size entries over 92 logic files.** The split cross-checks exactly against phase 1:
65 859 inert + 184 598 active, and phase 1's independently derived active count is 184 598. **[M]**

| stratum | entries | share | predicted delta (as first stated) | **validated?** |
|---|---:|---:|---:|---|
| `inert` — device clamp already zeroes the stagger | 65 859 | 26.3% | 0.0% ± 0.7 | yes (phase 2 null control) |
| `low-occupancy` — short free dim < 256 | 36 148 | 14.4% | +15.0% ± 14.0 | yes, but **under-predicts** (§6.4) |
| `transition` — short free dim < 1024 | 52 838 | 21.1% | +3.4% ± 6.8 | **yes** |
| `saturated-longK` — numMT_K > 64 | 42 818 | 17.1% | −12.8% ± 6.0 | **no — falsified** (§6.4) |
| `saturated` | 52 794 | 21.1% | +0.4% ± 0.8 | yes (phase 2 E2) |

**35.5% of entries fall in a stratum that calls for compensation**; 26.3% are provable no-ops that
are never measured.

### 6.3 The correction: origami's refusal is not an occupancy-independent licence

Phases 1 and 2 excluded **Class 1** — the 56 548 entries (30.6% of active) where
`origami::select_staggerU` refuses to stagger because `numMT_K > 64` — and phase 2 went further:

> "Class 1 is not merely safe to exclude from measurement — converting it to `SU=0` is a
> performance win." (`notes/su0-retune.md` E3a finding 2)

Crossing origami's class against the occupancy strata (`graph_edit.py scan --crosstab`) shows why
that is wrong:

| | low-occupancy | transition | saturated-longK | saturated | total |
|---|---:|---:|---:|---:|---:|
| **Class 1** (origami refuses) | 5 879 | 7 527 | 42 818 | 0 | 56 224 |
| **Class 2/3** (origami staggers) | 30 269 | 45 311 | 0 | 52 794 | 128 374 |

**13 406 entries — 23.8% of Class 1, 7.3% of the active library — are Class 1 *and* in an occupancy
regime where the procedure predicts removal costs time.** [M] And phase 2 had already measured three
of them without noticing: `llama3-8b-down_M128_BBS` (+22.6%), `llama3-8b-down_M128_HHS` (+36.5%) and
`llama3-70b-q_M512_BBS` (+22.9%) all have `numMT_K` of 224, 224 and 256 — deep in origami's refusal
region — and all three regress badly on removal.

The general lesson, which is the reusable part: **a model's refusal is only valid inside the regime
where it was validated.** Origami represents K (via `numMT_K`) and not occupancy, so its verdict
carries no information about the occupancy axis. Excluding entries on the strength of it silently
assumed the unmodelled axis did not matter.

### 6.4 Validating the predictions on hardware

Two experiments, both pinning a solution so there is no selection confound, 4 repeats, ABBA,
`cv > 20%` runs dropped, both `mean_us` and `min_us` required to agree in sign. Generator
`bench/gfx1201/make_graph_edit_jobs.py`; raw data
`bench/gfx1201/results/graph_edit_v1_gfx1201.csv` and `..._v1b_...`.

#### V1 — the occupancy sign flip. **Prediction confirmed.** [M]

`M=4096, K=14336`, solution pinned (`MT64x64x64`, so `numMT_K = 224 > 64` at *every* point — origami
refuses to stagger throughout). Only the batch dimension `N` varies. Positive = removing the stagger
costs time.

| N | 16 | 64 | 128 | 512 | 2048 | 8192 |
|---|---:|---:|---:|---:|---:|---:|
| HHS | **+36.7%** | **+51.9%** | **+29.2%** | +6.6% | +1.1% | −1.6% |
| BBS | **+24.6%** | **+22.6%** | **+25.3%** | +6.3% | +1.0% | +0.7% |

A clean monotone collapse from +52% to ≈ 0 with `numMT_K` held fixed at 224. Both metrics agree in
sign at every point. **Occupancy, not `numMT_K`, governs whether the stagger is worth anything**, and
phase 2's "Class 1 conversion is a win" is false outside saturation.

Against the stated predictions: `transition` (N=512) predicted +3.4 ± 6.8, measured +6.3/+6.6 —
**inside the band**. `low-occupancy` (N ≤ 128) predicted +15 ± 14, measured median **+27.3%** —
**above the band**: the model is right in sign and direction but biased low on this subset. Long K
and low occupancy together appear to be worth more than either alone. Not re-fitted here on n = 6;
recorded as a hypothesis to test. **[H]**

#### V1b — the `saturated-longK` win. **Prediction falsified.** [M]

Same pinned solutions, saturated (`N = 2048, 4096`), sweeping K across the power-of-two boundary.
`numMT_K` is 127-256 throughout, so every cell is in the `saturated-longK` stratum that predicted
**−12.8%**.

| K | 8128 | **8192** | 14336 | **16384** |
|---|---:|---:|---:|---:|
| power of two | no | **yes** | no | **yes** |
| measured delta (4 cells each, median) | −0.5…+0.9% | **−3.2…−8.3%** | +0.9…+1.6% | +0.3…+3.3% |

The −12.8% does not survive. At K = 8128, 14336 and 16384 removal is flat; only K = 8192 reproduces
a win, and at −3 to −8% rather than −13%. Phase 2's original E3 number came from one solution
(`MT96x128x64`) at `M=N=4096`; it is a property of a particular (K, tile) pair colliding with an
address-alignment pathology, **not** of the stratum. The model in `graph_edit.py` has been revised to
predict **0% ± 4** for this stratum, with any win required to be measured rather than assumed.

That revision moves 42 818 entries (17.1% of the library) from "expect a win" to "expect nothing",
and it removes the one negative term that was offsetting everything else: the entry-weighted
predicted delta over gfx1201 goes from **+0.78% to +2.97%**. The library-wide expectation for
`uso:mandatory` is therefore worse than phase 2's framing implied, and the "convert the long-K
entries now, it is a strict improvement" option in `notes/su0-retune.md` §"Proposed changes" should
be read as "convert them, it is free" instead. (This is an entry-count average and says nothing
about how much traffic each entry carries; a throughput-weighted figure would need a workload mix
this project does not have.)

#### V2 — the diversified shortlist and the guard. **Prediction confirmed.** [M]

The back-test (§4) predicted that a budget-3 shortlist split across `qe_tw` and `du_mt0` would beat
phase 2's `du_mt0`-only top-3, chiefly by not shipping the catastrophic pick on
`llama3-70b-q_M512_BBS`. V2 tests that on hardware: 200 runs, 5 arms per shape (shipped / `SU=0`
incumbent / three shortlist picks), 4 repeats, ABBA, all on the shipped library so there is no build
confound.

**The comparison is like-for-like.** Both sessions ran all 10 shapes and the *same 7* survive the
`cv ≤ 20%` filter in each — the 3 dropped are the sub-100 µs shapes where host launch overhead
dominates, the regime phase 2's E2 already measured at 4.35% per-shape sd. The shared
`su0_incumbent` arm is an independent re-measurement of the same quantity across sessions and agrees
to **0.9 pp**, which is what licenses putting the two sessions' numbers in one table.

| arm | geomean vs shipped | median | worst shape |
|---|---:|---:|---:|
| `SU=0`, incumbent kept — the regression | **+32.00%** (phase 2: +32.87%) | +30.79% | +50.46% |
| `SU=0`, phase 2's `du_mt0` top-3 | +16.09% | — | — |
| `SU=0`, phase 2's `du_mt0` top-3 **+ guard** | +6.28% | — | — |
| **`SU=0`, diversified top-3** | **+5.48%** | +3.74% | +14.75% |
| **`SU=0`, diversified top-3 + guard** | **+5.35%** | +3.74% | +13.74% |
| `SU=0`, best available (brute force, 780/entry) | +0.34% | — | — |

Three things worth separating:

1. **The diversified shortlist *unguarded* (+5.48%) beats phase 2's *guarded* arm (+6.28%)**, and is
   roughly 3× better than phase 2's unguarded arm (+16.09%). Against the brute-force ceiling the
   recovered fraction goes from about half — phase 2's own summary — to **(32.87 − 5.35)/(32.87 −
   0.34) = 85%**, at 4 measurements per entry instead of 780.
2. **The guard barely does anything here (+5.48 → +5.35), and that is the predicted mechanism, not a
   disappointment.** `qe_tw` ranks the incumbent itself first on 4 of 10 entries (§4), so the
   shortlist already *contains* the guard arm. On `llama3-70b-q_M512_BBS` — the shape where phase 2's
   pick measured +107% — the diversified shortlist's best pick simply *is* the incumbent (+13.74%).
   The catastrophe is avoided by construction rather than caught afterwards. Keep the guard anyway:
   it is one measurement and it is the only thing standing between a bad pick and production.
3. **This is not parity.** +5.35% is still a real regression on exactly the small-batch traffic the
   deterministic-RL use case cares about, and phase 2's conclusion stands: a blanket `SU=0`
   conversion of gfx1201 should not be presented as performance-neutral.

#### Scorecard

| stratum | predicted | measured | verdict |
|---|---:|---|---|
| `inert` | 0.0 ± 0.7 | +0.60 / −0.39 (phase 2 null control) | **holds** |
| `low-occupancy` | +15.0 ± 14.0 | +27.3 median (V1, Class-1 subset) | sign right, **biased low** |
| `transition` | +3.4 ± 6.8 | +6.3 / +6.6 (V1) | **holds** |
| `saturated-longK` | −12.8 ± 6.0 | ≈ 0 except at K=8192 (V1b) | **falsified** |
| `saturated` | +0.4 ± 0.8 | +0.42 ± 0.41 (phase 2 E2, n=111) | **holds** |

**Three of five hold; one is biased; one is wrong.** The two that failed are precisely the two whose
`evidence` field recorded the thinnest support — `saturated-longK` was flagged in the model as
"ONE solution, one dtype, one layout, two K points — the weakest-supported stratum here" before it
was tested. Writing the provenance of each constant next to the constant is what made the failure
predictable rather than embarrassing.

### 6.5 The decisions table

`data/graph_edit_uso_gfx1201.csv` — 5 `POPULATION` rows (the stratification above, covering all
250 457 entries) plus 560 `ENTRY` rows (550 stratum representatives from the Class 2/3 benchset,
and the 10 LLM shapes that have a measured candidate pool). Per-entry columns: stratum, predicted
delta and band, confidence, action, the budget-3 shortlist, the model's delta for candidate 1, the
guard text, and the measurement budget.

```bash
python3 polymorphic-tensile/tools/graph_edit.py decide --edit uso:mandatory \
    --entries ENTRIES.csv --pool ~/pt-data/su0-retune/task3/candidates.csv \
    --population data/graph_edit_population_gfx1201.csv --budget 3 \
    --out data/graph_edit_uso_gfx1201.csv
```

Budget for the 10 entries that carry a pool: **40 runs against 7 800 for a brute-force enumeration
of the same entries (0.5%)**.

---

## 7. Generalizing to other edits

The procedure is parameterised by four things, all of which are data rather than code:

1. **The edit** — `(kind, parameter, value)`, plus the structural closure, which `edit-info` reads
   straight out of `param-graph.json`.
2. **The trait** the node provided, written in one sentence. This is the only genuinely manual
   input, and §2 explains why it cannot be read off the edges.
3. **The substitution scores** that reproduce that trait.
4. **The regime model** — strata with predicates, predicted deltas, bands, and the provenance of
   each constant.

### For `add:WorkQueueStealing` / Stream-K (case study 2, `pt-streamk`)

Adding a node inverts step 1 but not the rest. Concretely, from `notes/param-graph.md` §6 and
`notes/param-streamk-policy.md`:

- **Structural closure is the expensive direction here.** Unlike StaggerU, Stream-K is **not**
  codegen-inert: `StreamK`, `StreamKAtomic` and the reduction strategy change the emitted kernel, so
  the candidate set is *not* the shipped solution pool and new kernels must be generated. Step 3
  changes meaning; steps 2, 4 and 5 do not. Check this first with `edit-info` — `codegen_inert` is
  the field that decides whether the edit is a data change or a build.
- **The trait** to write down is work-conservation: Stream-K removes the tail-wave quantization loss
  by splitting K across the workgroups that would otherwise idle. That names the regime variable
  immediately — **tail-wave fill**, which is the second component of the `qe_tw` score already
  implemented here. Entries whose tail wave is already full have nothing to gain; `qe_tw` is a
  ready-made stratifier, and its being an unfitted structural quantity is why it transfers.
- **The correctness gate is a hard constraint, not a performance term.** `StreamKAtomic=1`
  accumulates partial tiles in arrival order and is refused outright by the USO gate
  (`ContractionSolution.cpp:6889`, token `StreamKAtomic`). Under USO-mandatory that is a
  `constraint` edge: applied, never searched.
- **Reuse the guard and the budget, not the deltas.** Every delta constant in `REGIME_MODEL` is
  gfx1201- and StaggerU-specific. The transferable findings are structural: diversify the shortlist,
  budget ≥ 2, keep the incumbent unless measured better, and write each constant's provenance beside
  it so that a thin one is visible before it is trusted.

---

## 8. What this procedure does not do

- **It does not predict magnitudes reliably.** Two of five strata failed validation (§6.4). Treat a
  predicted delta as a triage signal for where to spend measurements, not as a performance claim.
- **It does not find the best solution**, and is not trying to. Brute force reaches parity
  (+0.34% vs shipped); the diversified budget-3 shortlist plus guard reaches +5.35%, i.e. 85% of the
  available recovery (§6.4 V2). The remaining 5 pp is a real regression on small-batch traffic, and
  closing it needs a better model of the low-occupancy regime, not a bigger shortlist — the budget
  sweep in §4 saturates by 5.
- **It is single-arch and single-edit so far.** Everything measured here is gfx1201 and
  `clamp:StaggerU=0`. The back-test rests on 10 entries.
- **It cannot explain the mechanisms it exploits.** Why low occupancy makes the stagger valuable, and
  why K = 8192 specifically collides with it, are hypotheses. The counters that would settle them
  need `rocprof`, unavailable on this WSL box (no `/dev/kfd`, no working `rocm-smi`).
- **The `fp8`/`bf8` strata remain unmeasured**, as in phase 2 — 288 of the 550 benchset shapes.

---

## 9. Reproducing

```bash
P=polymorphic-tensile
# 1. the graph half: structural closure and edge roles (free)
python3 $P/tools/graph_edit.py edit-info --edit uso:mandatory
# 2. stratify the whole library, and cross it against origami's class (free, ~3 min)
#    --crosstab reproduces the 13 406-entry correction of section 6.3
python3 $P/tools/graph_edit.py scan --arch gfx1201 --crosstab \
    --out $P/data/graph_edit_population_gfx1201.csv
# 3. back-test the shortlist rules against the recorded enumeration (free)
python3 $P/tools/graph_edit.py backtest --truth ~/pt-data/su0-retune/task3/candidates.csv --budget 3
# 4. the decisions table
python3 $P/tools/graph_edit.py decide --edit uso:mandatory --entries ENTRIES.csv \
    --pool ~/pt-data/su0-retune/task3/candidates.csv \
    --population $P/data/graph_edit_population_gfx1201.csv --out $P/data/graph_edit_uso_gfx1201.csv
# 5. validation on hardware (GPU; each run is resumable and releases the lock between batches)
python3 $P/bench/gfx1201/make_uso_entries.py --out ENTRIES.csv
python3 $P/bench/gfx1201/make_graph_edit_jobs.py v1 > jobs_v1.csv
python3 $P/bench/gfx1201/make_graph_edit_jobs.py v2 --pool ~/pt-data/su0-retune/task3/candidates.csv > jobs_v2.csv
$P/orchestration/gpu-lock.sh python3 $P/bench/gfx1201/su0_sweep.py \
    --jobs jobs_v1.csv --out results_v1.csv --repeats 4
# 6. score V2
python3 $P/bench/gfx1201/graph_edit_v2_report.py results_v2.csv
```

Every table in this note re-derives from the committed CSVs under
`polymorphic-tensile/bench/gfx1201/results/` with the commands above; the V1 table was re-derived
from the committed file as a check before publishing.

Raw data under `~/pt-data/staggeru/v/`; compact summaries committed under
`polymorphic-tensile/bench/gfx1201/results/`.
