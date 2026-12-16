# USO on the fp8/bf8 strata, and whether the per-GEMM policy is safe

Session `uso-fp8` (branch `pt/uso-fp8`), round 2 of the USO work. Closes the gaps left by
[uniform-summation-order.md](uniform-summation-order.md) ("Residual gaps").

**Scope.** Batch-size (across-M) invariance is out of scope ([decisions.md](decisions.md)). The
determinism target is row/column equivalence. origami is a **reference only**, not in the active
path; where it is cited below it is labelled as the implementation of a rule, not as the source
of a prediction.

**Evidence tags.** `[V]` verified from source (file:line). `[M]` measured on hardware.
`[H]` hypothesis.

**Hardware/software for every `[M]` below.** Local gfx1201 workstation (RX 9070 XT, RDNA4),
ROCm 7.2, WSL2 Ubuntu 22.04, read-only baseline build `~/pt-build/gfx1201/release`, shipped
gfx1201 logic, repo commit as of this branch. Every GPU invocation went through
`orchestration/gpu-lock.sh`.

---

## Headline

Three results, in decreasing order of how much they change the round-1 picture.

1. **The fp8 type codes in the logic filenames cannot be parsed, and that is why round 1 stopped.**
   `F8B8SS` is A=fp8 / B=bf8, but `F8B8S` is A=B=fp8 with a **bf8 output**; `B8BH` and `B8BS` have
   byte-identical ProblemType dicts. Reading the `ProblemType` dict out of the YAML instead
   resolves **all 550** benchset rows (round 1: 262), and mixed fp8/bf8 turns out to need nothing
   exotic from `hipblaslt-bench` — plain `--a_type f8_r --b_type bf8_r`.

2. **Measured row/column uniformity for fp8 is a property of the input data, not only of the
   library.** With a benign fill (|v| ≤ 1, linear) fp8 E4M3 looks perfectly uniform on gfx1201 —
   40/40 solutions, identical whole-matrix hash — because the K-long f32 accumulation is *exact*,
   so no summation order is observable. With a realistic wide-dynamic-range fill the same cell
   breaks on 11/20 solutions. Any uniformity claim for fp8 must state its fill.

3. **Which axis breaks is not predictable from the layout on fp8, nor even from the macro-tile.**
   Round 1's "TN ⇒ the token (column) axis is the one at risk" was an empirical regularity of the
   f16 solutions it sampled, not a structural law. On fp8 TN the split is **21 row / 19 column**
   out of 40 — and five solutions sharing the *same* `MT128x128x64` macro-tile split 1 row / 4
   column. A per-GEMM policy therefore cannot discriminate by axis.

4. **USO refuses nothing on the fp8/bf8 strata either**, including both mixed-input pairs, under
   both fills — confirming round 1's P2 on the 288 rows it could not reach. And where there is a
   break, USO repairs it: 0 non-uniform solutions with the mode on, in every cell measured.

Result 3 feeds directly into the per-GEMM policy's safety, which is Task 3 below.

---

## Task 1 — the fp8/bf8 bench and API mapping

### The trap: logic-filename type codes are not a grammar `[V]`

The shipped logic files are named `gfx1201_Cijk_<A-dims>_<B-dims>_<CODE>_...`. `CODE` is built in
`tensilelite/tensilelite/SolutionStructs/Problem.py:1505-1520`: the MAC type char(s), then — only
when the gemm type is in `_HPATypes` — the destination and compute type chars appended to the
*same* token. The type chars themselves come from `TYPE_PROPERTIES` in
`tensilelite/tensilelite/Utilities/DataTypes.py:35-144`, where `Float8BFloat8` is a **single**
type whose char is `F8B8`.

So `F8B8` inside a code is ambiguous: it is either one combined input type, or an `F8` input
followed by a `B8` output. Both occur:

| Code | DataTypeA | DataTypeB | DestDataType | Meaning |
|---|---|---|---|---|
| `F8B8SS` | `Float8BFloat8` (17) | `Float8BFloat8` (17) | `Float` (0) | A fp8, **B bf8**, D f32 — mixed |
| `F8B8S` | `Float8` (15) | `Float8` (15) | `BFloat8` (16) | A fp8, **B fp8**, D **bf8** — *not* mixed |
| `B8F8SS` | `BFloat8Float8` (18) | `BFloat8Float8` (18) | `Float` (0) | A bf8, B fp8, D f32 — mixed |
| `B8F8S` | `BFloat8` (16) | `BFloat8` (16) | `Float8` (15) | A bf8, B bf8, D fp8 — *not* mixed |

Worse, the code is not even a function of the problem type: `gfx1201_Cijk_Alik_Bljk_B8BH_BH_BiasS_HAS_SAV_UserArgs.yaml`
and `gfx1201_Cijk_Alik_Bljk_B8BS_BH_BiasS_HAS_SAV_UserArgs.yaml` (both in `Logic/asm_full/gfx1201/Equality/`)
have **byte-identical** ProblemType dicts — two names for one type. `[V]`

Ordinals are the nanobind declaration order in
`tensilelite/rocisa/rocisa/src/enum.cpp:44-70`: 0 `Float`, 1 `Double`, 4 `Half`, 6 `Int32`,
7 `BFloat16`, 8 `Int8`, **15 `Float8`, 16 `BFloat8`, 17 `Float8BFloat8`, 18 `BFloat8Float8`**.
These are the **OCP** encodings (E4M3 / E5M2), which is what gfx1201 ships; the FNUZ substitution
at `clients/bench/src/client.cpp:112-117` is gfx942-only. `[V]`

**Resolution.** `tools/logic_dtype_map.py` ignores the filename and reads the `ProblemType` dict
out of each logic YAML (handling both shipped file layouts — a top-level sequence, and a top-level
mapping with an explicit `ProblemType:` key), splitting a combined input enum into its halves.
Output: `data/logic_dtype_map_gfx1201.csv`, 158 logic files.

**Coverage.** Joining that against `data/benchset_gfx1201.csv`: **550 / 550 rows resolve, all
bench-expressible** (round 1: 262 / 550). The 288 rows round 1 skipped are 270 with an fp8/bf8
input — 133 of them genuinely mixed A≠B — plus 18 `I8BH`. `[V]`

### How mixed fp8/bf8 is actually driven `[V]` + `[M]`

The combined `Float8BFloat8` type is **derived by the host from the (a_type, b_type) pair**, not
requested by the caller:

- `roc2TensileComputeInputTypeA/B(typeA, typeB, typeCompute)` —
  `library/src/amd_detail/rocblaslt/src/tensile_host.cpp:853-861` — maps
  (`Float8`, `BFloat8`) → computeInputTypeA `Float8`, computeInputTypeB `BFloat8`, and the
  reverse pair symmetrically. Called at `tensile_host.cpp:2292-2295`.
- The solution predicate splits the combined enum back into halves and matches each against the
  problem's computeInputType — `tensilelite/include/Tensile/ContractionProblemPredicates.hpp:1500-1516`
  (`validateComputeType`, with the explicit comment that the concatenated type's first half is A
  and the second is B).

So **`--a_type f8_r --b_type bf8_r --compute_type f32_r` is sufficient**; type spellings are in
`library/src/amd_detail/include/hipblaslt_type_strings.hpp:19-52` (the `--a_type` help text at
`clients/bench/src/client.cpp:359-372` is stale and does not list the fp8 spellings, but the
parser accepts them). **`--compute_input_typeA/B` is NOT needed** here: that pair exists for the
case where the *storage* type differs from the MAC type, and gfx1201 ships no such conversion
kernel (no logic file carries the two-token `<DataTypeA><DataTypeB>_<MacType>` name form).

Confirmed end to end `[M]`: `hipblaslt-bench -m 4096 -n 128 -k 4096 --transA T --transB N
--a_type f8_r --b_type bf8_r --c_type f32_r --d_type f32_r --compute_type f32_r` runs and reports
`a_type,b_type = f8_r,bf8_r` (60.0 TFLOP/s, 71.55 us).

**Scaling.** `--scaleA/--scaleB` (`client.cpp:570-590`) take a *format* enum, defaulting to 0 =
none. Everything below is run unscaled. For the uniformity question that is the right default and
not a limitation: the API makes scale-vector uniformity along the tested axis the **caller's**
obligation (`hipblaslt.h:442`), so a scale that is uniform along the axis cannot create or remove
a violation. A *block* scale could, but gfx1201 ships no MX-scaled logic at all (0 filenames
carrying `MXA`/`MXB`), so there is nothing on this arch to test. `[V]`

---

## Task 1 (cont.) — does USO refuse anything, and does it deliver, on fp8?

### Predictions, stated before the measurements

- **P5 (gate)** — USO refuses nothing for fp8/bf8/mixed on gfx1201. No clause of the 19-clause
  refusal taxonomy (uniform-summation-order.md Q3a) is dtype-dependent except the four `MX*`
  clauses, which live inside `streamKUniformSummationOrderObstacle()` (Stream-K scope) and need MX
  block scaling; gfx1201 ships neither.
- **P6 (numerics)** — the "exactly one axis per solution" partition and the
  `ceil(axis / MT_axis) >= 2` threshold carry over unchanged to fp8/bf8 including mixed, because
  the mechanism (a per-macro-tile K-loop offset selected by `StaggerUMapping`) is dtype-independent.
  The only dtype-sensitive term is `min_bpe -> strideShift -> max_staggerU`
  (`shared/origami/src/origami/origami.cpp:696-709`, cited as the implementation), and
  `max_staggerU` is dominated by `L2Tile = min(|WGM|, numMT_axis)` in this regime.
  `data/benchset_gfx1201.csv` confirms fp8 solutions ship live effective StaggerU (2..32), so the
  stagger is not simply absent on these strata.
- **P7 (output-quantization confound)** — for the same inputs and shape, a **narrow** D (f8/bf8,
  1 byte) will show fewer non-uniform solutions than a wide D (f32), because the output rounding
  grid absorbs the difference rather than because the summation order is uniform.

### The fill matters more than any of them `[M]`

A fourth effect, not predicted, dominated the first run and had to be controlled for before any of
P5–P7 could be read.

With the harness's original fill (deterministic pseudo-random, |v| ≤ 1, linear) **fp8 E4M3 inputs
produced byte-identical output from every one of 40 admissible solutions** — same whole-matrix
hash, both clauses uniform, with USO off. That is not the library being uniform; it is the
accumulation being *exact*. fp8 products span few enough binades that a K=2048 sum in f32 loses
nothing, so no summation order is observable.

Confirmed two ways:

- **CPU** `[M]`: quantize a K=2048 pair to E4M3, form the products, sum them in f32 under 200
  random permutations → **1 distinct result** (exponent spread 16 binades). The same test on E5M2
  → **4 distinct results** (spread 17 binades). This is also why bf8 broke where fp8 did not.
- **GPU** `[M]`: the same cell (M=4096 K=2048 N=4096, f8/f8→f32, TN, column clause, mode off,
  20 algos) gives **0/20 non-uniform with the narrow fill and 11/20 with a wide fill**. The
  refusal count is **741 in both**, so nothing about admissibility changed.

The harness therefore grew `--fill narrow|wide`; `wide` spreads magnitudes log-uniformly over
2^-6..2^+6 (≈12 binades in, ≈24 out, wider than an f32 mantissa), which is the regime a scaled
real fp8 GEMM lands in. **Every fp8 uniformity number below states its fill.**

This also bounds what round 1's f16/bf16 results mean: those were measured with the narrow fill
and *did* show breakage, so they stand — but "no breakage observed" is only ever a statement about
the fill used.

### Gate: USO refuses nothing — P5 confirmed `[M]`

`bench/gfx1201/uso_fp8_rowcol_sweep.sh`, M=4096 K=2048 N=4096, TN, 150-algo cap, narrow fill.
`data/uso_fp8_rowcol_narrow_gfx1201.csv`. The refusal count with the mode **off** and **on** is
identical in **all 20** (input-pair × output-width × clause) cells — 767, or 783 for the one cell
with a larger admissible set. Those are ordinary problem/layout rejections, not USO rejections.

Together with round 1's 120-case `hipblaslt-bench` gate pass over f16/bf16/f32/f64/int8, **the USO
gate is now known to be inert as a filter across every dtype gfx1201 ships**, including both mixed
fp8/bf8 input pairs.

### Numerics, narrow fill `[M]`

Non-uniform solutions out of `ran`, mode off → mode on, same shape as above:

| A / B → D | clause | ran | non-unif, USO off | non-unif, USO on |
|---|---|---|---|---|
| f8/f8 → f32 | col | 40 | 0 | 0 |
| f8/f8 → f32 | row | 40 | 0 | 0 |
| bf8/bf8 → f32 | col | 40 | **19** | 0 |
| bf8/bf8 → f32 | row | 40 | **21** | 0 |
| f8/bf8 → f32 (mixed) | col | 40 | **19** | 0 |
| f8/bf8 → f32 (mixed) | row | 40 | **21** | 0 |
| bf8/f8 → f32 (mixed) | col | 40 | **19** | 0 |
| bf8/f8 → f32 (mixed) | row | 40 | **21** | 0 |
| bf8/bf8 → bf16 | col | 41 | **20** | 0 |
| bf8/bf8 → bf16 | row | 41 | 0 | 0 |
| f8/bf8 → bf16 (mixed) | col/row | 40 | 0 | 0 |
| f8/f8 → bf16 | col/row | 51 | 0 | 0 |
| *any* → f8 (1-byte D) | col/row | 40 | **0** | 0 |

Three things fall out:

1. **USO fixes every break it is given**: 0 non-uniform with the mode on, in all 20 cells. `[M]`
2. **The exactly-one-axis partition survives into fp8** — for every f32-output pair,
   (row non-unif) + (col non-unif) = 19 + 21 = 40 = `ran`. P6 confirmed in form. But the *split*
   differs sharply from f16: round 1's f16 TN was 0 row / 150 col, i.e. the resolved
   `StaggerUMapping` was 1 on every solution; on fp8 at this shape it is roughly half and half.
   The axis that breaks is therefore **not** predictable from the layout alone on these strata.
3. **P7 confirmed, and it is strong**: a 1-byte D gives 0 non-uniform in *every* cell, while the
   same inputs with an f32 D give 19–21. `bf8/bf8 → bf16` keeps the column break (20) but loses the
   row break (21 → 0). Narrow-output "uniformity" is a precision artifact and must not be read as a
   guarantee.


### Numerics, wide fill — the result that matters `[M]`

Same sweep, `--fill wide`, 60-algo cap. `data/uso_fp8_rowcol_wide_gfx1201.csv`.

| A / B → D | clause | ran | non-unif, USO off | non-unif, USO on | refused off → on |
|---|---|---|---|---|---|
| f8/f8 → f32 | col | 40 | **19** | 0 | 767 → 767 |
| f8/f8 → f32 | row | 40 | **21** | 0 | 767 → 767 |
| f8/f8 → bf16 | col | 51 | **30** | 0 | 783 → 783 |
| f8/f8 → bf16 | row | 51 | **21** | 0 | 783 → 783 |

Compare the same two f8/f8 cells under the narrow fill: **0 and 0**. The whole apparent
"fp8 is already uniform" result was the fill.

With a realistic fill:

1. **fp8 breaks exactly as badly as bf8, f16 and bf16 do.** `[M]`
2. **The exactly-one-axis partition holds**: 19 + 21 = 40 = `ran`, and 30 + 21 = 51 = `ran`.
   **P6 confirmed** on the fp8 strata. `[M]`
3. **USO repairs every break**: 0 non-uniform on both clauses in every cell with the mode on. `[M]`
4. **USO still refuses nothing**: refusal counts identical off and on. **P5 confirmed** under the
   wide fill too. `[M]`

**Coverage limit, stated plainly.** The wide-fill sweep was interrupted by the shared GPU (the
`pt-graph-delta` session holds the lock for multi-hour runs) after the four `f8/f8` cells above.
The two mixed pairs and `bf8/bf8` have wide-fill numbers only from the N=4096 spot check
(f8/bf8 → f32, column clause: 11/20 non-uniform off, refusals unchanged) and from the complete
narrow-fill sweep, where all three non-f8-output f32 cells behave identically to f8/f8
(19 col / 21 row). Given that the narrow fill is the *harder* case for fp8 and the mixed pairs
already break there, the wide-fill result for them is expected to be at least as strong — but it
is **not yet measured**, and is listed under remaining gaps.

---

## Task 4 — the 128-token cost divergence, reconciled `[M]` (re-analysis, no new runs)

Round 1 left "+24.06% (uso session) vs +14.18% (su0-retune) at 128 tokens" unreconciled. Both
studies' per-cell data is on disk, so this is settled by re-analysis.

**The two shape sets are not the same.** `uso_perf_ab.sh` uses 8 shapes; `make_fairpair_jobs.py`
uses 7. Only **5 overlap** (llama3-8b-q, llama3-8b-gateup, llama3-8b-down, llama3-70b-q,
llama3-70b-gateup). uso adds llama3-8b-kv and both qwen2.5-7b shapes; su0-retune adds square-4096
and square-8192.

**That matters because the 128-token cost is extremely shape-dependent** (uso session, per shape):

| shape | 128-token geomean | in both studies? |
|---|---|---|
| qwen2.5-7b-down | **+64.12%** | uso only |
| llama3-8b-gateup | +44.45% | both |
| llama3-8b-q | +34.33% | both |
| llama3-8b-down | +31.87% | both |
| qwen2.5-7b-gateup | +18.08% | uso only |
| llama3-70b-q | +7.68% | both |
| llama3-70b-gateup | +0.43% | both |

The single worst shape in the whole study, `qwen2.5-7b-down` at +64%, is one su0-retune never ran.

**Restricting both studies to the 5 shared shapes:**

| | 128-token geomean, all own shapes | 128-token geomean, 5 shared shapes |
|---|---|---|
| uso session (USO flag, `mean_us`, ABBA) | **+24.06%** (n=15) | **+19.06%** (n=10) |
| su0-retune (two-library), replicated here | +18.52% (n=12) | **+20.59%** (n=10) |

**On the same shapes the two studies agree to 1.5 points** (+19.06% vs +20.59%). The divergence
was never physical.

**The remaining gap is aggregation sensitivity, and it is larger than the disagreement.** Re-running
su0-retune's own raw data (`results/fairpair_llm_gfx1201.csv`) through plausible variations of its
own recipe gives 128-token geomeans spanning **+14.70% to +30.05%**, depending only on: the timing
statistic (`mean_us` / `min_us` / `us`), which `--adaptive` convergence statuses are admitted, and
whether repeats are pooled before or after taking the ratio. su0-retune's published **+14.18%** sits
at the bottom of that range (closest to `min_us`, converged-only); this note's replication of the
recipe `su0_analyze.py` actually documents (`mean_us`, all statuses but TIMEOUT/PARSE_FAIL, median
over repeats, grouped by shape × token × dtype, `cv > 20%` dropped) gives **+18.52%**.

**Conclusion.** The 128-token divergence decomposes into a shape-set effect (~5 points: uso's three
extra shapes, led by qwen2.5-7b-down) and an aggregation-method effect (up to ~15 points of spread
from choices neither note foregrounded). It is **not** a disagreement about the hardware. The
actionable lesson is that single-bucket geomeans at 128 tokens on this machine carry an
aggregation uncertainty of several points and should be quoted with the recipe attached.

---

## Which axis breaks is NOT predictable from the layout on fp8 `[M]`

This overturns a convenience the round-1 policy leaned on.

Round 1 found that on f16 TN the **column** clause broke on 150/150 solutions and the row clause
on 0/150, and explained it by the resolved `StaggerUMapping` being 1 (stagger along N) for that
layout — quoting `row_uniformity_gtest.cpp:3835` and `origami.cpp:627`. The practical reading was
"TN ⇒ the token axis is the one at risk".

On fp8 at the same layout and shape, that is false. Per-solution cross-tabulation of the two
wide-fill runs (f8/f8 → f32, M=4096 K=2048 N=4096, TN, mode off, the 40 solutions present in
both):

| | count |
|---|---|
| breaks the **row** clause only | **21** |
| breaks the **column** clause only | **19** |
| breaks **neither** | **0** |
| breaks **both** | **0** |

Two conclusions:

1. **The exactly-one-axis partition is exact at per-solution granularity** — 0 solutions in the
   "neither" or "both" cells, 40/40 accounted for. This is the strongest form of the round-1
   partition result and it holds on fp8. `[M]`
2. **The axis is not a function of the layout, nor even of the macro-tile.** Among the five
   admissible `MT128x128x64` solutions — identical macro-tile, same problem — **one breaks the row
   clause and four break the column clause.** `[M]`

The structural reason is visible in the selection: the mapping is
`L2_mapping = (B_contention > A_contention) ? 0 : 1` with
`A_contention = L2Tile_N² · MT_M · bpe_a`, `B_contention = L2Tile_M · MT_N · bpe_b`
(`shared/origami/src/origami/origami.cpp:752-765`, cited as the implementation). `L2Tile_M` and
`L2Tile_N` are derived from **WGM** and the tile counts (`:725-747`), not from the macro-tile
alone — so two solutions with the same `MT` but different `WGM` land on opposite sides of the
comparison. `[V]` explaining `[M]`

Why f16 looked clean and fp8 does not: in the 60-algo subset round 1 used for its threshold
experiment the f16 solutions carried only `MT_N ∈ {64, 128}`, whereas the fp8 admissible set spans
`MT_N ∈ {16, 32, 64, 80, 96, 128, 192, 256, 512}`. A wider spread of tile aspect ratios straddles
the contention comparison instead of sitting on one side of it. `[M]`

**Consequence for the policy.** A policy that enables USO only when the *token* axis is at risk is
unsound on these strata: at this shape it would leave 21 of 40 admissible solutions free to break
the row clause. Because the library picks the solution, and the axis is a property of the solution
rather than of the call, a per-GEMM policy that must honour **either** clause has to enable USO
whenever a stagger is issued at all — it cannot discriminate by axis.

---

## Task 3 — is the proposed policy threshold safe? (design and prediction)

Round 1 proposed: *enable USO per GEMM when the closed-form rule says equivalence would break,
which for a TN `nn.Linear` reduces to roughly `tokens >= 128`.*

That reduction is the rule `ceil(N / MT_N) >= 2` evaluated at **MT_N = 64**. But the policy does
not get to choose the solution, so it must be conservative over the **admissible** set, using the
*smallest* admissible `MT_N`. Measured here, that is **16**, not 64
(`MT_N ∈ {16, 32, 64, 80, 96, 128, 192, 256, 512}` for fp8 TN at this shape). 64 was only the
smallest `MT_N` among the first 60 algos round 1 happened to sample.

**P8, stated before measurement.** The `tokens >= 128` threshold is **unsafe**. At 64 tokens a
solution with `MT_N = 16` spans `ceil(64/16) = 4` macro-tiles along N, so if origami issues a
stagger with mapping 1 for it, the column clause breaks at **half** the proposed threshold. A
stagger is plausible there: `numMT_N = 4`, so `L2Tile_N = min(|WGM|, 4)` can be 4, giving
`out_staggerU = next_pow2(4) = 4 > 2`, which clears the `out_staggerU <= 2` early exit
(`origami.cpp:827`). The correct conservative threshold from the same rule is
`tokens > MT_N_min`, i.e. **`tokens >= 17`** on this arch — far below 128, and close enough to
"always on" that the policy's claimed saving largely evaporates.

`bench/gfx1201/uso_fp8_threshold_sweep.sh` tests this directly: the column clause over
`N ∈ {16, 32, 64, 128, 256, 512}` with **no algo cap**, so small-tile solutions are actually
included, scored per solution by `tools/uso_predictor.py score` (the number that decides safety is
**misses** — predicted uniform but actually non-uniform).

### Cross-link to `pt/graph-delta` (read-only; not duplicated here)

The `graph-delta` session reached the same mechanism from the other side — "the stagger IS the
mechanism, and its driver indexes only one output axis, so the other axis keeps bitwise
uniformity" — and is pricing a **rewire** of the `StaggerUMapping` node (pin it rather than clamp
`StaggerU` to 0) as a cheaper alternative to USO. Their A/B has `StaggerU=0` at **+16.1%**
(+27.4% at 128 tokens) and a token-axis-aimed stagger (map1) at **+17.5%**, with map0 ≤ base.

This note's per-solution result is the input that work needs from the fp8 side: on these strata
the *resolved* mapping is split **21 / 19** across the admissible set rather than being uniformly
1, so pinning the mapping is not a no-op — it changes the launch for roughly half the admissible
solutions, and that is precisely why it can buy one-axis uniformity at a cost below USO's. The
compensation itself is `pt/graph-delta`'s and `pt/staggeru`'s; it is deliberately not repeated
here.

### What the policy can actually save — projection onto round 1's measured costs `[M]` + projection

Before any new timing run, the policy's value can be bounded from data already on disk. A GEMM
where the policy says OFF runs the shipped path *by construction*, so it contributes a delta of
exactly 0; a GEMM where it says ON contributes that cell's already-measured USO delta. Replaying
round 1's 87 surviving per-cell measurements (`results/uso_perf_cells.csv`) through each candidate
policy:

| policy | n | projected geomean cost | vs always-on | token bands left OFF |
|---|---|---|---|---|
| always on (round 1 baseline) | 87 | **+5.87%** | — | — |
| `tokens >= 128` (round 1's proposal) | 87 | **+4.88%** | **−0.99%** | 1, 16 |
| `tokens >= 17` (the conservative `MT_N_min = 16` rule) | 87 | **+4.88%** | **−0.99%** | 1, 16 |

Two uncomfortable readings, both of which qualify round 1's conclusion:

1. **The per-GEMM policy recovers about one percentage point of the 5.87%, not the bulk of it.**
   Round 1's argument was that "USO is most expensive exactly where it buys nothing". That is true
   of the 16-token band (+9.45% cost, 0/60 solutions broken) — but the band that dominates the
   geomean is 128 tokens at **+24.06%**, and round 1 itself measured 43/60 solutions breaking
   there. USO is expensive *and* needed at 128 tokens, so no correctness-preserving policy can
   switch it off. The expensive band and the necessary band are the same band.
2. **Round 1's token grid cannot distinguish the two thresholds at all.** The sampled counts are
   {1, 16, 128, 512, 2048, 8192}; nothing lies in [17, 127], so `tokens >= 128` and
   `tokens >= 17` make identical decisions on every measured cell. The threshold question P8 raises
   is therefore invisible in the existing data and needs measurement at 32 and 64 tokens — which is
   exactly what `uso_fp8_threshold_sweep.sh` targets for correctness, and what a cost run at those
   two counts would settle for performance.

This is a **projection from measurements, not a measurement**: it assumes the OFF decision costs
the shipped path (true by construction) and that the sampled grid is representative of the
workload mix. It is labelled as such and the end-to-end run (`bench/gfx1201/uso_policy_ab.sh`,
three arms OFF/ON/POL, ABBA-interleaved with a measured noise floor) remains the validating
experiment.

### The conservative rule scored per solution, at N = 4096 `[M]`

`tools/uso_predictor.py score` applied to the wide-fill f8/f8 → f32 column-clause run
(M=4096 K=2048 N=4096 TN, mode off, 40 solutions):

| N | algos | MT_N min | predicted break | actually broke | **misses** | false positives |
|---|---|---|---|---|---|---|
| 4096 | 40 | 16 | 40 | 19 | **0** | 21 |

**Zero misses** — the rule never declares a solution uniform that actually broke. That is the
property a policy needs: a miss is a correctness failure (USO left off on a GEMM whose equivalence
breaks), whereas a false positive is only a cost (USO enabled where it was not needed).

The 21 false positives are exactly the solutions that broke the **row** clause instead, which the
column-clause rule does not model. This quantifies the trade the previous section describes: the
rule is *safe* but over-triggers by precisely the mapping split, so on fp8 it enables USO on about
twice as many GEMMs as the column clause alone would require — and, given that the row clause is
equally part of the contract, that over-triggering is the correct behaviour rather than waste.

What this does **not** yet settle is P8: all of the above is at N = 4096, far above any candidate
threshold. The miss count at N = 32 and N = 64, where the rule starts saying "uniform", is the
measurement that decides whether `tokens >= 128` is safe.
