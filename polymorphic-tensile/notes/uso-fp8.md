# USO on the fp8/bf8 strata, and whether the per-GEMM policy is safe

> **Errata (2026-12-16, session uso-fp8-r2).** Reviewer corrections from pt/codex-review are applied
> inline below (narrow-fill exactness, 8 not 12 paired cells, the f8-output axis tracks B not A,
> the threshold sweep was column-only, the boundary was not shown tight until N = 17). The Task 2 /
> Task 3-cost timing in this note came from `uso_policy_ab.sh`, which set USO through the HANDLE
> flag for every arm and did not pin the solution: its "POL" arm is a flag replay, not descriptor
> plumbing, and its null magnitudes are median-absolute 1.20% / 1.56% (not the 0.4% signed median
> quoted below). Those numbers are superseded by the pinned, descriptor-level, in-process
> measurement in [uso-fp8-r2.md](uso-fp8-r2.md).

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

Five results, in decreasing order of how much they change the round-1 picture.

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

4. **USO refuses nothing on the fp8/bf8 strata either**, under both fills and all four input pairs
   including both mixed ones — confirming round 1's P2 on the 288 rows it could not reach. And
   where there is a break, USO repairs it: **0 non-uniform solutions with the mode on, in all 24
   wide-fill cells and all 20 narrow-fill cells.**

5. **Round 1's proposed policy threshold is unsafe, and the policy saves far less than it looked.**
   With the full admissible set instead of a 60-algo sample, the column clause already breaks at
   **32 tokens on 127 of 782 f16 solutions** — a quarter of the proposed `tokens >= 128` threshold,
   and on round 1's own dtype. The corrected rule (`tokens > MT_N_min`, i.e. **17** here) scores
   **0 misses over 3 288 solution-verdicts** with an exact boundary. And because the band that
   dominates USO's cost (128 tokens, +24%) is also a band where the defect is real, the policy can
   only switch USO off below 17 tokens — recovering about **1 point** of the 5.87% always-on cost,
   not the bulk of it.

Results 3 and 5 are corrections to round 1; results 1, 2 and 4 close its stated gaps. The first
fp8 cost numbers (Task 2) land alongside: the mixed fp8/bf8 stratum costs about what f16 costs,
and the 64-token band — which round 1's grid skipped entirely — is as expensive as 128
(+25% f16, +32% fp8), so USO's expensive region is a band, not a spike.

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
Output: `data/logic_dtype_map_gfx1201.csv` — 162 rows covering 158 distinct logic files (four ship in two family directories).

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
accumulation being *nearly order-insensitive*: none of the orders the GPU solutions used (and none of
200 random CPU permutations) changed the f32 result. **Correction (uso-fp8-r2, from pt/codex-review):**
it is NOT exact — an ascending-magnitude order of the same seed-1 K=2048 row-0 sum changes the f32
result by one ulp (2^-17; `tools/codex_review_evidence.py:narrow_witness`, reproduced in
notes/uso-fp8-r2.md). "No order observed to differ" is the claim; "order-independent" is not.

Confirmed two ways:

- **CPU** `[M]`: quantize a K=2048 pair to E4M3, form the products, sum them in f32 under 200
  random permutations → **1 distinct result**. The same test on E5M2 → **4 distinct results**.
  So under this fill the E4M3 accumulation was insensitive to every order sampled (not to every
  order — see the correction above) and the E5M2 one is not,
  which is also the direction of the GPU result (narrow fill: bf8/bf8 broke, f8/f8 did not).
  The product exponent spreads are close (16 vs 17 binades), so the spread alone does not account
  for the difference; the likelier cause is that E5M2's wider exponent field keeps small magnitudes
  that E4M3 flushes toward zero, leaving more distinct small addends for the order to act on.
  That mechanism is a `[H]` — the measurement it explains is not, and nothing below depends on it.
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
3. **P7 holds here, and under this fill it looks total**: a 1-byte D gives 0 non-uniform in *every*
   cell, while the same inputs with an f32 D give 19–21. `bf8/bf8 → bf16` keeps the column break
   (20) but loses the row break (21 → 0). Narrow-output "uniformity" is a precision artifact and
   must not be read as a guarantee. (The wide fill below shows the total masking is itself an
   artifact of the narrow fill — a 1-byte D really masks about one axis, not both.)


### Numerics, wide fill — the result that matters `[M]`

Same sweep, `--fill wide`, 60-algo cap, **complete**: 4 input pairs × 3 output widths × both
clauses × mode off/on = 48 cells. `data/uso_fp8_rowcol_wide_gfx1201.csv`. Entries are non-uniform
solutions out of `ran`, with USO **off**; with USO **on** every one of the 24 cells is **0**.

| A / B | → f32 col | → f32 row | → bf16 col | → bf16 row | → f8 col | → f8 row |
|---|---|---|---|---|---|---|
| f8 / f8 | **19**/40 | **21**/40 | **30**/51 | **21**/51 | **19**/40 | 0/40 |
| bf8 / bf8 | **19**/40 | **21**/40 | **20**/41 | **21**/41 | 0/40 | **18**/40 |
| f8 / bf8 (mixed) | **19**/40 | **21**/40 | **19**/40 | **21**/40 | 0/40 | **21**/40 |
| bf8 / f8 (mixed) | **19**/40 | **21**/40 | **20**/41 | **21**/41 | **19**/40 | 0/40 |

Compare the same f8/f8 → f32 cells under the narrow fill: **0 and 0**. The whole apparent
"fp8 is already uniform" result was the fill.

1. **fp8 breaks exactly as badly as bf8, f16 and bf16 do**, and the four input pairs — including
   both mixed ones — are indistinguishable at wide-enough output precision: 19 column / 21 row in
   every f32 cell. `[M]`
2. **The exactly-one-axis partition holds in all 8 paired (row+col) ≥2-byte-output cells**
   (4 input pairs × {f32, bf16}; corrected from "12" in uso-fp8-r2): 19+21 = 40,
   20+21 = 41, 30+21 = 51. **P6 confirmed** across the whole fp8/bf8 stratum. `[M]`
3. **USO repairs every break**: 0 non-uniform on both clauses in all 24 cells with the mode on. `[M]`
4. **USO still refuses nothing**: refusal counts identical off and on in all 24 cells (767, or 783
   for the one larger admissible set). **P5 confirmed** under both fills, all four input pairs. `[M]`

### P7 refined — a narrow output masks one axis, not everything `[M]`

Under the *narrow* fill a 1-byte D gave 0 non-uniform in **every** cell, which made output
quantization look like it hid the defect completely. The wide fill shows that was also a property
of the benign fill. With a realistic fill a 1-byte D removes roughly **one axis's worth** of
observable breakage and leaves the other intact:

| A / B → f8 | column | row |
|---|---|---|
| f8/f8 → f8 | 19/40 (visible) | **0/40 (masked)** |
| bf8/f8 → f8 | 19/40 (visible) | **0/40 (masked)** |
| bf8/bf8 → f8 | **0/40 (masked)** | 18/40 (visible) |
| f8/bf8 → f8 | **0/40 (masked)** | 21/40 (visible) |

Which axis survives tracks the **B operand's** type (B=f8 → the column break stays visible;
B=bf8 → the row break does; corrected in uso-fp8-r2 — round 1 said A, the table above says B), but with one shape and four pairs that is a pattern, not a mechanism;
no explanation is claimed. `[H]`

The directional claim of P7 stands and is the one that matters for practice: **output width changes
what is observable without changing the gate or the underlying summation order.** A uniformity
result measured on a narrow output is weaker evidence than the same result on f32, and the margin
is large — up to a whole axis. It just is not the total masking the narrow fill suggested.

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

## Task 3 — the per-GEMM policy: is it safe, and what does it save?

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

### P8 resolved: the `tokens >= 128` threshold is UNSAFE `[M]`

`bench/gfx1201/uso_fp8_threshold_sweep.sh -f wide`, M=4096 K=4096 TN, column clause, **no algo
cap** so small-tile solutions are actually included. `data/uso_fp8_threshold_wide_gfx1201.csv`.

| dtype | tokens (N) | admissible | non-uniform, USO **off** | non-uniform, USO **on** | refused off → on |
|---|---|---|---|---|---|
| f16 | 16 | 782 | **0** | 0 | 825 → 825 |
| f16 | **32** | 782 | **127** | 0 | 825 → 825 |
| f16 | **64** | 782 | **129** | 0 | 825 → 825 |
| f16 | 128 | 782 | 315 | 0 | 825 → 825 |
| f8/f8 → f32 | 16 | 40 | **0** | 0 | 767 → 767 |
| f8/f8 → f32 | **32** | 40 | **2** | 0 | 767 → 767 |
| f8/f8 → f32 | **64** | 40 | **2** | 0 | 767 → 767 |
| f8/f8 → f32 | 128 | 40 | 9 | 0 | 767 → 767 |

**P8 is confirmed, and it is not an fp8-specific problem — it bites round 1's own dtype.** At
**32 tokens**, a quarter of the proposed threshold, **127 of 782 admissible f16 solutions break the
column clause**. Round 1 reported 0/60 non-uniform at 32 and 64 tokens and concluded the regime was
safe; that conclusion was an artifact of capping the sweep at the first 60 algos, which excluded
every small-`MT_N` solution. With the full admissible set the defect is plainly there.

**A policy using `tokens >= 128` would therefore leave USO off on GEMMs whose equivalence breaks**
— the exact failure mode a determinism policy must not have. It is unsafe and should not be used.

Two supporting results from the same runs:

- **USO repairs all of it, at every token count**: 782/782 and 40/40 uniform with the mode on —
  on the **column clause only**; the threshold sweep tested 8 column-only off/on pairs (correction
  from uso-fp8-r2; both axes are tested in notes/uso-fp8-r2.md). `[M]`
- **USO still refuses nothing**: identical refusal counts off and on in all 12 cells. `[M]`

### The conservative rule scored per solution `[M]`

`tools/uso_predictor.py score` over the same runs, applying
`breaks ⟺ ceil(N / MT_N) >= 2` to each solution individually:

| dtype | tokens | algos | `MT_N` min | predicted break | actually broke | **misses** | false positives |
|---|---|---|---|---|---|---|---|
| f16 | 16 | 782 | 16 | **0** | **0** | **0** | **0** |
| f16 | 32 | 782 | 16 | 168 | 127 | **0** | 41 |
| f16 | 64 | 782 | 16 | 203 | 129 | **0** | 74 |
| f16 | 128 | 782 | 16 | 445 | 315 | **0** | 130 |
| f8/f8 → f32 | 16 | 40 | 16 | **0** | **0** | **0** | **0** |
| f8/f8 → f32 | 32 | 40 | 16 | 3 | 2 | **0** | 1 |
| f8/f8 → f32 | 64 | 40 | 16 | 9 | 2 | **0** | 7 |
| f8/f8 → f32 | 128 | 40 | 16 | 22 | 9 | **0** | 13 |

**Zero misses in all eight cells — 3 288 solution-verdicts in total** (782 + 40 solutions at each
of N ∈ {16, 32, 64, 128}), and zero again on a separate N = 4096 run of the wide-fill f8/f8 → f32
column sweep (40 solutions: 40 predicted to break, 19 did, 0 misses, 21 false positives — the 21
being exactly the row-clause breakers). The rule never declares a solution
uniform that actually broke, so it is sound as the basis for a policy. Its false positives are the
solutions whose resolved mapping is 0 — they break the *row* clause instead, which the
column-clause rule does not model and which the contract requires anyway.

**The boundary is exact.** At N = 16, which is `MT_N_min` itself, the rule predicts 0 breaks and
**0 solutions break** — 0 misses *and* 0 false positives, on 782 f16 and 40 fp8 solutions. The
next token count *tested* was N = 32 (not 17), where the defect is on 127 of 782. **Correction
(uso-fp8-r2, from pt/codex-review):** round 1 therefore had not shown the boundary is tight; that
needed N = 17. It is now measured: at N = 17 the MT_N = 16 solutions break (f16 index 10018 and
f8/f8→f32 index 9483 per the reviewer; 2/40 on every fp8/bf8 pair in notes/uso-fp8-r2.md), so the
boundary is tight on the tested strata. The rule is a one-sided *sufficient* condition for safety
(extent ≤ MT_min ⇒ one macro-tile ⇒ uniform), with false positives above it; it is not an iff.

**The corrected policy.** Use the conservative form, evaluated against the admissible set rather
than a sample:

> enable USO ⟺ `axis_extent > MT_min_along_that_axis`, over the solutions the library may pick.

On gfx1201 `MT_N_min = 16`, so for a TN `nn.Linear` this is **`tokens >= 17`**, not
`tokens >= 128`. What that costs is the next two sections: its OFF decisions are sound, and it
recovers about **one** point of the 5.87% always-on cost rather than the bulk of it.

---

### Task 3, correctness half — validated `[M]`

The policy's correctness obligation is one-sided and precise: **wherever it says OFF, equivalence
must actually hold.** (Wherever it says ON, USO's own contract covers it, and that was measured
too: 782/782 and 40/40 solutions uniform on both clauses with the mode on, at every token count.)

With the corrected threshold `tokens > MT_N_min = 16`, the only token count in the tested set where
the policy says OFF is 16. At N = 16:

| dtype | admissible solutions | non-uniform with USO off |
|---|---|---|
| f16 | 782 | **0** |
| f8/f8 → f32 | 40 | **0** |

**Zero violations, over the complete admissible set rather than a sample.** The policy's OFF
decisions are sound on this arch, and the margin is exactly one token count wide — at N = 32 the
same sweep finds 127 of 782 broken. Had the threshold been left at round 1's `tokens >= 128`, the
same table at N = 32 and N = 64 would have shown **127 and 129 violations**, which is why that
threshold is rejected above.

### What the policy can save — projection onto round 1's measured costs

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
   Round 1's argument was that "USO is most expensive exactly where it buys nothing". That holds
   for the 16-token band — it costs +9.45% and this session measured **0 of 782** admissible f16
   solutions breaking there — but the band that dominates the geomean is 128 tokens at **+24.06%**,
   where **315 of 782** break. USO is expensive *and* necessary at 128 tokens, so no
   correctness-preserving policy can switch it off. The expensive band and the necessary band are
   the same band.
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

---

## Task 2 — the cost of USO on the fp8/bf8 strata `[M]` (partial)

`bench/gfx1201/uso_policy_ab.sh`, 7 LLM projection shapes, 2 repeats, ABBA-interleaved with a
measured noise floor and `--adaptive` convergence filtering; the OFF-vs-ON arms of that run are
exactly the Task 2 question. `data/uso_policy_cells_gfx1201.csv`. Positive = USO is slower.

| A / B → D | tokens | n | geomean | median | worst | best |
|---|---|---|---|---|---|---|
| f16 | 16 | 8 | +10.37% | +10.38% | +27.53% | +1.08% |
| f16 | **64** | 8 | **+25.08%** | +19.12% | +74.38% | +3.12% |
| f8/bf8 → f32 (mixed) | 16 | 7 | +9.14% | +6.47% | +18.58% | +4.45% |
| f8/bf8 → f32 (mixed) | **64** | 6 | **+31.81%** | +29.67% | +84.08% | −0.79% |

Two results:

1. **The mixed fp8/bf8 stratum costs about what f16 costs.** +9.1% vs +10.4% at 16 tokens,
   +31.8% vs +25.1% at 64. The `[H]` stated earlier — that there is no structural reason for the
   fp8 cost curve to differ in kind, because USO's only action is the StaggerU clamp and fp8
   solutions ship the same 2..32 effective StaggerU range — is **supported**, and these are the
   first fp8 cost numbers in the project. `[M]`
2. **The 64-token band is expensive, and round 1 never sampled it.** Round 1's grid was
   {1, 16, 128, 512, 2048, 8192}; the peak it found at 128 tokens (+24.06%) is now known to extend
   down to at least 64 tokens (+25% f16, +32% fp8). The expensive region is a band, not a spike.

**Coverage and attrition, stated plainly.** Only the 16- and 64-token bands were run: the GPU is
shared with the `pt-graph-delta` session's multi-hour locked work, so this script was changed to
take the lock **per cell** rather than for the whole sweep (fairer, and a cell is the unit that
must be measured without interference). 29 of 56 cells survived; 58 individual runs were dropped
for non-convergence, concentrated at 16 tokens. The other dtype pairs (f8/f8, bf8/bf8) and the
512/2048/8192 bands are **not measured**.

---

## Task 3, cost half — what the end-to-end run can and cannot settle `[M]`

The three-arm run also carries a **POL** arm that sets the USO attribute per GEMM from the
predictor. Where the policy says OFF, POL is byte-for-byte the same configuration as OFF; where it
says ON, it is the same as ON. **Those are null comparisons: their true delta is 0, so whatever
they measure is this run's accuracy.**

| null comparison | n | geomean | **median** | range |
|---|---|---|---|---|
| policy-says-OFF cells: POL vs OFF | 15 | +4.92% | **−0.39%** | [−16.70%, +154.47%] |
| policy-says-ON cells: POL vs ON | 14 | −3.27% | **−0.38%** | [−35.80%, +3.39%] |

**The median cell is accurate to 0.4%; the geomean is not, because a handful of cells are off by
tens of percent.** The distribution is heavy-tailed, not merely noisy — the measured noise floor
(1.77% median) does not capture it, because `N1`/`N2` sit adjacent in the interleave while POL and
OFF sit further apart.

The consequence is a limit worth stating rather than working around:

- **The policy's plumbing is verified.** Setting the descriptor attribute per GEMM reproduces the
  corresponding global arm to within 0.4% at the median. The driver does what it claims. `[M]`
- **The policy-vs-always-on *difference* is not resolvable by this run.** The quantity of interest
  is a few points; the outlier-driven error is tens of points. Reporting the raw
  "+18.20% always-on vs +13.61% policy, recovers +4.59 points" from this data would be
  over-reading it, so it is not claimed.

**What can be claimed, and it needs no POL arm at all.** The policy's cost is *by construction*
the OFF cost on its OFF cells and the ON cost on its ON cells. So its saving is exactly the
always-on cost on the cells it switches off — which the OFF-vs-ON arms measure directly:

> At 16 tokens, where the corrected policy says OFF, USO costs **+10.4% (f16)** and **+9.1%
> (mixed fp8/bf8)**. That is what the policy saves there, and it saves nothing anywhere else,
> because `tokens > 16` puts every other band in the ON set.

That is the measured form of the projection: a real but narrow saving, confined to one band, and
about a point once averaged over a realistic band mix — not the bulk of USO's cost.

---

## What this says about the column-only (one-axis) USO variant

The 2026-12-15 ~22:45 clarification in [decisions.md](decisions.md) puts a **column-only USO
variant** in scope: a one-sided mode that clamps only the StaggerU fields breaking the column axis
and keeps the stagger that preserves it, gated on bitwise column equivalence. This session's
per-solution data is a direct input to that design, so it is recorded here rather than left
implicit.

**The one-axis variant cannot be a clamp; it has to be a mapping pin.** Every admissible solution
already breaks exactly one axis and preserves the other (0 break both, 0 break neither, measured
40/40 on fp8 and consistent across every cell in this note). Which axis it breaks is decided at
launch by the resolved `StaggerUMapping`, and — the result that matters here — **it is not a
property of the call or of the macro-tile**: five solutions sharing `MT128x128x64` split 1 row / 4
column. So "clamp the fields that break columns" is only well defined *per launch*, after the
mapping is resolved. The natural form of the edit is therefore: **force `StaggerUMapping = 0`**
(stagger along M, columns uniform) instead of clamping `StaggerU` to 0.

**How much it would change.** On fp8 TN at M=4096 K=2048 N=4096, **19 of 40** admissible solutions
currently resolve to mapping 1. Those are the ones a column-only mode would have to re-aim; the
other 21 already keep columns uniform and would be left exactly as they are. So the edit touches
roughly **half** the admissible set — it is neither a no-op nor a wholesale change, which is
precisely why it can plausibly cost less than two-sided USO. `[M]`

**Why it should be cheaper than USO, structurally.** Two-sided USO removes the stagger entirely,
so it forfeits all of the L2 spread the stagger was buying. A mapping pin keeps a stagger of the
same magnitude and only changes *which* workgroup index drives the K-offset, so the spread is
retained and only its direction changes. The cost is then whatever the contention comparison
(`A_contention` vs `B_contention`, `origami.cpp:752-765`) says is lost by taking the
non-preferred direction — a second-order term, not the whole effect. `[H]`; `pt/graph-delta`
has already measured map0 ≤ base and a token-axis-aimed stagger at +17.5%, which is consistent.

**Two caveats this session can state from its own data.**

1. **It is a different contract, and the fp8 strata make that concrete.** For a TN `nn.Linear` the
   token axis is hipBLASLt's N (columns), so a column-only mode covers the RL "identical token rows
   give identical logits" goal. But 21 of 40 fp8 solutions break the **row** clause, and a
   column-only mode by construction leaves those breaks in place. That is acceptable only if the
   row clause genuinely is not needed — which is a product decision, not a library one, and it
   diverges from upstream's documented two-sided guarantee (`hipblaslt.h:442`).
2. **The threshold result carries over unchanged.** Whatever the mode, *when* it must be engaged is
   still `axis_extent > MT_min_along_that_axis` — `tokens >= 17` here, not 128. The P8 failure was
   in the threshold, not in the clamp, so a one-axis variant inherits it exactly.

---

## Reproducing this

All of it runs against the shared read-only baseline build `~/pt-build/gfx1201/release`; nothing
here rebuilds hipBLASLt. Raw data lands in `~/pt-data/uso-fp8/` (not committed); the committed
summaries are the `data/uso_fp8_*.csv` and `data/logic_dtype_map_gfx1201.csv` files cited above.

```bash
# 1. Decode every shipped logic ProblemType into hipblaslt-bench args (CPU, <1 s).
python3 tools/logic_dtype_map.py --format csv > data/logic_dtype_map_gfx1201.csv
python3 tools/logic_dtype_map.py --unique-codes        # human-readable form

# 2. Build the row/column harness (CPU only, no GPU lock needed).
OUT_BIN=~/pt-data/uso-fp8/rowcol_harness_v2 bench/gfx1201/build_rowcol_harness.sh

# 3. The fill result: same cell, two fills. 0/20 vs 11/20 non-uniform.
for F in narrow wide; do
  orchestration/gpu-lock.sh ~/pt-data/uso-fp8/rowcol_harness_v2 4096 2048 4096 \
    --mode col --a-type f8 --b-type f8 --d-type f32 --layout TN --uso 0 \
    --all --max-solutions 20 --fill $F | grep ^SUMMARY
done

# 4. Gate + numerics over the fp8/bf8 strata (resumable; ~5 s per cell when the GPU is free).
HARNESS=~/pt-data/uso-fp8/rowcol_harness_v2 bench/gfx1201/uso_fp8_rowcol_sweep.sh -f wide -m 60

# 5. P8: the threshold test. No algo cap, so small-MT_N solutions are included.
HARNESS=~/pt-data/uso-fp8/rowcol_harness_v2 bench/gfx1201/uso_fp8_threshold_sweep.sh \
  -f wide -n "16 32 64 128" -t "f16:f16:f16 f8:f8:f32"
python3 tools/uso_predictor.py score --raw-glob "$HOME/pt-data/uso-fp8/raw/thr_*_uso0_*.txt"

# 6. The policy, end to end. Takes the GPU lock PER CELL -- do not wrap it in gpu-lock.sh.
bench/gfx1201/uso_policy_ab.sh --mt-n-min 16 -r 2 -m "16 64" \
  -t "f16_r:f16_r:f16_r f8_r:bf8_r:f32_r"
python3 bench/gfx1201/analyze_uso_fp8_perf.py ~/pt-data/uso-fp8/uso_policy_ab.csv --mode policy

# 7. Task 4's reconciliation is pure re-analysis of committed round-1 data:
#    results/uso_perf_cells.csv and results/fairpair_llm_gfx1201.csv.
```

All paths are relative to `polymorphic-tensile/`. `--mt-n-min` must be *measured* for the problem
type (step 5 prints `MTn_min`), not assumed — assuming it is exactly how round 1's threshold came
out wrong.

---

## Remaining gaps, stated plainly

1. **Task 2 covers two token bands and one fp8 pair.** 16 and 64 tokens, f16 and mixed f8/bf8.
   The f8/f8 and bf8/bf8 pairs and the 128/512/2048/8192 bands are not measured, and 27 of 56
   cells were dropped for non-convergence or in-cell noise.
2. **The policy-vs-always-on *difference* is not measured, only projected.** The end-to-end run
   verified the driver (POL reproduces the corresponding global arm to 0.4% at the median) but is
   too heavy-tailed to resolve a few-point difference. The claim that the policy recovers ~1 point
   rests on the projection plus the directly measured 16-token saving (+10.4% f16, +9.1% fp8), not
   on a three-arm geomean.
3. **Only one shape and one layout.** The wide-fill sweep is complete over all four input pairs
   and three output widths, but at a single shape (M=4096 K=2048 N=4096) and a single layout (TN).
   The threshold sweep adds N ∈ {16, 32, 64, 128} at M=K=4096, also TN only. NN/NT/TT are
   untested for fp8.
4. **One fill, one shape family.** Both fills are synthetic. Real fp8 LLM activations are
   block-scaled and have their own dynamic range; the `wide` fill is an argued stand-in, not a
   trace. The scaling path (`--scaleA/--scaleB`) was deliberately left at `none`, which is sound
   for axis-uniform scales but untested for block scales — and gfx1201 ships no MX logic to test
   against anyway.
5. **The `MO40`/`MO64` observation is not followed up.** Among the five `MT128x128x64` solutions,
   the single row-clause breaker was also the only one carrying `MO64` rather than `MO40`. One
   sample, no mechanism established — recorded only as a lead for anyone chasing the mapping
   predictor further. `[H]`

---

## Coordination

### `pt/graph-delta` (read-only; not duplicated here)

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
