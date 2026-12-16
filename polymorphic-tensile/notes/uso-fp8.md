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

3. **USO refuses nothing on the fp8/bf8 strata either**, including both mixed-input pairs —
   confirming round 1's P2 on the 288 rows it could not reach.

Further results on the per-GEMM policy's safety are in Task 3 below.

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

