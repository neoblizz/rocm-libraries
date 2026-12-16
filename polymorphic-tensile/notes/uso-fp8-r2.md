# USO on fp8/bf8, round 2: the unmeasured strata, the policy cost, and the rule on both axes

Session `uso-fp8-r2` (branch `pt/uso-fp8-r2`). Follows [uso-fp8.md](uso-fp8.md) (round 1, merged)
and applies the adversarial reviewer's corrections (pt/codex-review, STATUS "Corrections", and
the orchestrator steering of 2026-12-16 00:01 PST).

**Scope.** Batch-size invariance is out of scope ([decisions.md](decisions.md)). Determinism target:
row-wise OR column-wise equivalence via USO. origami is a reference only: it is cited below only
as the *implementation* that resolves the launch's stagger triple, never as a source of a prediction.

**Evidence tags.** `[V]` verified from source (path:line or path + symbol). `[M]` measured on
hardware. `[P]` prediction, written and committed before the measurement it predicts. `[H]` hypothesis.

**Hardware/software for every `[M]`.** The local gfx1201 workstation (RX 9070 XT, RDNA4, 64 CUs),
ROCm 7.2, WSL2. Shared read-only baseline build `~/pt-build/gfx1201/release` with the shipped
gfx1201 logic; this branch's commit. Every GPU invocation ran through `orchestration/gpu-lock.sh`,
one acquisition per harness process (no held lock, no direct `flock`).

---

## 0. What changed in the method, and why (reviewer corrections)

Round 1 timed USO with `bench/gfx1201/uso_policy_ab.sh`: one `hipblaslt-bench` process per arm,
USO set through the **handle** flag (`--uniform_summation_order`, which reaches
`hipblasLtSetUniformSummationOrder`, `clients/common/src/utility.cpp:290-296`), the heuristic re-run
in every process, nothing pinned. The reviewer showed that this makes the "policy" arm a flag replay
rather than per-GEMM plumbing, that the solution was never recorded, and that the null comparisons
had median absolute error 1.20% / 1.56% with a heavy tail (`uso_policy_ab.sh:82-88`). A few-point
policy difference cannot be resolved under that error.

Round 2 replaces it with `bench/gfx1201/uso_timing_harness.cpp`:

| property | round 1 (`uso_policy_ab.sh`) | round 2 (`uso_timing_harness.cpp`) |
|---|---|---|
| where USO is set | handle flag, per process | **matmul descriptor** attribute `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT` (`library/include/hipblaslt/hipblaslt.h:442`), one descriptor per arm; desc 0/1 overrides the handle (`rocblaslt/src/include/handle.h:620-630`; setter `rocblaslt_auxiliary.cpp:2437-2449`) |
| solution | heuristic per process, not recorded | heuristic top-1 under the OFF descriptor, **pinned** for all arms; ON-descriptor top-1 also queried and printed |
| arms | separate processes | one process, one handle, ABBA per round: `OFF ON POL NUL NUL POL ON OFF` |
| noise floor | two extra OFF processes | `NUL` = a second OFF descriptor at the round midpoint (same midpoint as every other pair) |
| policy arm | flag replay | `POL` = the policy decision delivered through **its own descriptor** |
| validation | none before timing | `matmulIsAlgoSupported` under all four descriptors + 64 sampled outputs vs a CPU double reference, both USO values; any failure aborts the cell |
| launch config | inferred | `TENSILE_DB=0x40` probe of the pinned launch, OFF and ON: full kernel-argument dump diffed |

The fill is the wide fill of the round-1 harness (log-uniform 2^-6..2^6), scaled by `alpha = 2^-10`
so a 16-bit D cannot overflow (the first probe run failed validation on f16 exactly that way:
`maxerr_rel=inf`). alpha is applied to the f32 accumulator, so it changes neither the summation order
nor the launch. Timing does not flush caches between launches, like `hipblaslt-bench` defaults and
round 1, so numbers are comparable to round 1's.

**What USO actually changes, verified per launch `[V]`+`[M]`.** The clamp is the
`uniformSummationOrder() != 0` block at the end of `getStaggerUParams` in
`tensilelite/src/ContractionSolution.cpp` (right after the `TENSILE_FIXED_STAGGERU*` overrides): it
forces (StaggerUMapping, StaggerU, StaggerUStrideShift) to 0. The probe diffs the entire kernel
argument dump of the pinned launch OFF vs ON (pointers masked): the only differing lines are the
stagger print and the `internalArgs` word that packs it (bits [23:16] StaggerU, [28:24] shift,
[31:29] mapping, `ContractionSolution.cpp` `calculateInternalArgs`). Grid, WGM, every size, stride
and flag are identical. So on every cell timed below, **USO is exactly the graph edit "cut
StaggerU → K_START_SPREAD" on the same kernel and nothing else** (column `args_only_stagger_differs`
in `data/uso_r2_predictions_gfx1201.csv`).

---

## 1. Task 3 — the rule `axis_extent > MT_min_along_axis`, both axes, fp8/bf8 `[M]`

**What the rule claims, stated precisely (reviewer: "distinguish an observed safe sample from an iff
theorem").** It is a one-sided *sufficient* condition for safety: if the tested axis has extent ≤ the
smallest macro-tile along that axis over the **admissible** set, every admissible solution places the
whole axis in one macro-tile, every workgroup covering it shares one K-start offset, and the clause
holds with USO off. Structurally this follows from the stagger being a per-macro-tile K offset driven
by one tile index (`graph_delta.tiles_along`, KernelWriterAssembly.py:8525-8555 as cited in
notes/graph-delta.md). Above the threshold the rule says "possible", not "will break" — false
positives are expected (solutions whose resolved mapping drives the other axis, or whose stagger is
clamped inert).

**Design.** `bench/gfx1201/uso_r2_rule_sweep.sh`, scored by `tools/uso_r2_rule_check.py`
(`data/uso_r2_rule_gfx1201.csv`). TN, K=4096, wide fill, **no algo cap** (every admissible solution
runs). Column clause: M=4096, N=extent. Row clause: N=4096, M=extent. Extents {16, 17, 32, 33}
bracket the two smallest tile boundaries. All four input pairs (f8/f8, bf8/bf8, f8/bf8, bf8/f8), D=f32
(unmasked), USO descriptor off and on. D=bf16 (USO off) run separately at 17 and 33 to count masking.

**MT_min measured from the admitted set at each problem:** `MT_M_min = MT_N_min = 16` for all four
pairs (the admitted set is the same 40 macro-tile shapes per pair; refusals 767 per pair are ordinary
problem-type rejections).

| A/B → f32 | axis | E=16 (policy OFF) | E=17 | E=32 | E=33 | misses | USO on |
|---|---|---|---|---|---|---|---|
| f8/f8 | col | **0**/40 | 2/40 (9483, 9485) | 2/40 | 2/40 | 0 | 0 non-uniform, all cells |
| f8/f8 | row | **0**/40 | 1/40 (9487) | 1/40 | 6/40 | 0 | 0 |
| bf8/bf8 | col | **0**/40 | 2/40 | 2/40 | 2/40 | 0 | 0 |
| bf8/bf8 | row | **0**/40 | 1/40 | 1/40 | 6/40 | 0 | 0 |
| f8/bf8 | col | **0**/40 | 2/40 | 2/40 | 2/40 | 0 | 0 |
| f8/bf8 | row | **0**/40 | 1/40 | 1/40 | 6/40 | 0 | 0 |
| bf8/f8 | col | **0**/40 | 2/40 | 2/40 | 2/40 | 0 | 0 |
| bf8/f8 | row | **0**/40 | 1/40 | 1/40 | 6/40 | 0 | 0 |

Entries: solutions non-uniform with USO **off** / admitted.

1. **Sound on both axes on every new dtype pair: 0 misses over 1 280 per-solution verdicts** (32 f32
   cells × 40), and **0 policy violations**: at E = 16, where the policy says OFF, 0/40 break on
   every pair and both axes. `[M]`
2. **Tight on both axes.** One element past the threshold (E = 17) the defect appears on every pair
   and both axes. The column witnesses at 17 are the two `MT_N = 16` solutions (`MT16x16x32`,
   `MT16x16x64`; f8/f8 indices 9483 and 9485 — 9483 is the reviewer's pin, reproduced); the row
   witness is the `MT_M = 16` solution `MT16x32x512` (f8/f8 9487). Each witness breaks exactly at its
   own tile boundary, `first_diff = 16`. `[M]`
3. **USO repairs every break and refuses nothing**: 0 non-uniform with the descriptor on in all 32
   cells, and the admitted and refused **algo-ID sets** are identical off vs on in 32/32 cells (sets
   compared, not just counts — reviewer correction). `[M]`
4. **Masked outputs are counted apart.** D=bf16 is a different problem type with a different
   admitted set (40, 41 or 51 solutions depending on the pair), so per-solution pairing with the f32 rows is not
   possible and the bf16 rows are reported separately in the CSV. The masking is visible: at E=17,
   bf8/f8→bf16 shows 0 column and 0 row breaks where →f32 shows 2 and 1; f8/bf8→bf16 shows 0 column
   breaks at 17 where →f32 shows 2. A bf16-output "uniform" result is weaker evidence than an f32
   one. The rule still has 0 misses on the bf16 rows (16 cells). `[M]`

Corrected statement of the rule, as validated: *with USO off, the clause along an axis holds on every
admissible solution whenever extent ≤ MT_min along that axis* (observed on 4 fp8/bf8 pairs + f16 from
round 1, TN, K=4096, both axes, at the two smallest tile boundaries); *above it, breakage is possible
and occurs one element past the boundary.* It is observed, sound in every tested cell, and argued
structurally; it is not proved for all shapes/layouts (NN/NT/TT untested for fp8).

