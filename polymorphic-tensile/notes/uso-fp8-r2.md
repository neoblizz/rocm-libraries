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
`uniformSummationOrder() != 0` block at the end of `ContractionSolution::calculateAutoStaggerU` in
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
   and both axes. The 40 admitted indices carry only 26 distinct MT triples. Of the **three**
   `MT_N = 16` solutions (`MT16x16x32`, `MT16x16x64`, `MT64x16x32`) **two** break the column clause
   at 17 (f8/f8 indices 9483 and 9485 — 9483 is the reviewer's pin, reproduced); of the **six**
   `MT_M = 16` solutions **one** breaks the row clause at 17 (`MT16x32x512`, f8/f8 9487). These are
   witnesses, not the only eligible tiles: the others are spared by their resolved mapping or by an
   inert stagger. Every break begins exactly at a tile boundary of its own solution
   (`breaks_not_at_tile_boundary = 0` in every cell; `first_diff = 16` at E = 17). `[M]`
3. **USO repairs every break and refuses nothing**: 0 non-uniform with the descriptor on in all 32
   cells, and the admitted and refused **algo-ID sets** are identical off vs on in 32/32 cells (sets
   compared, not just counts — reviewer correction). `[M]`
4. **Narrow-output cells are reported apart, and masking is NOT measured.** D=bf16 is a different
   problem type with a different admitted set (40, 41 or 51 solutions depending on the pair), never
   tested with USO on and never in a policy-OFF cell, so it cannot be paired solution-by-solution
   with the f32 rows. Fewer bf16 breaks than f32 breaks (e.g. bf8/f8 at E=17: 0 column / 0 row vs
   2 / 1) is *consistent with* output quantization masking a summation-order difference, but
   subtracting totals across two populations does not measure masking; it is a `[H]`. The rule
   has 0 misses on the bf16 rows too (16 cells, USO off). `[M]` for the counts only.

Corrected statement of the rule, as validated: *with USO off, the clause along an axis holds on every
admissible solution whenever extent ≤ MT_min along that axis* (observed on 4 fp8/bf8 pairs + f16 from
round 1, TN, K=4096, both axes, at the two smallest tile boundaries); *above it, breakage is possible
and occurs one element past the boundary.* Scope of the evidence: 4 fp8/bf8 pairs × both axes here;
f16 only on the column axis (round 1). The 1 280 verdicts are 160 distinct f32 indices; only the
**320** verdicts at E = 16 are policy-OFF cells, and above the threshold 100 of 156 "possible"
verdicts did not break (false positives, by design). It is observed, sound in every tested cell,
and argued structurally; it is not proved for all shapes/layouts (NN/NT/TT untested for fp8).
Gates are within-run per-axis 64-bit FNV hashes of each row/column (one run per configuration),
not byte-by-byte comparison and not run-to-run determinism.

---

## 2. Pre-declared analysis for the timing run (Tasks 1-2)

Fixed before any timing data existed (this section's commit precedes the timing run); implemented
in `tools/uso_r2_analyze.py`.

**Grid.** The seven LLM projection shapes of round 1 (`uso_policy_ab.sh`: llama3-8b q/kv/gateup/down,
llama3-70b q, qwen2.5-7b gateup/down; TN, M = out_features, N = tokens, K = in_features) × tokens
{16, 64, 128, 512, 2048, 8192} × strata {f16/f16→f16 (reference), **f8/f8→f32**, **bf8/bf8→f32**,
f8/bf8→f32 (round-1 continuity)} = 168 cells, 15 ABBA rounds each, ~10 ms blocks.

**Per round:** each arm's time is the mean of its two symmetric blocks; `on_r = ON/OFF − 1`,
`pol_r = POL/OFF − 1`, `nul_r = NUL/OFF − 1`. **Per cell:** median over rounds (robust to the heavy
tail by construction: a single bad block moves one round, and the median ignores it). Noise floor =
median |nul_r|.

**Retention:** all 15 rounds present, both validations pass, all four descriptors supported, and
|median nul| ≤ 1.0%. Dropped cells are listed, not averaged.

**Aggregates:** geomean of (1 + delta) over retained cells; 95% CI by a two-stage bootstrap
(resample cells, then rounds within each cell; 2 000 reps, seed 20261216).

**Policy cost difference (Task 2):** `D = geomean(1+delta_on) − geomean(1+delta_pol)` in points,
paired over the same cells, same bootstrap. **Resolved iff the 95% CI of D excludes 0**; the policy
geomean is reported as a result only then. The policy is round 1's column rule with the measured
`MT_N_min = 16` (POL on ⟺ tokens > 16), delivered per GEMM through its own descriptor.

**Null checks (all expected 0):** NUL vs OFF; POL vs its matched arm (ON where POL=1, OFF where POL=0).

---

## 3. Predictions, written before the timing run `[P]`

Inputs: the launch-configuration probe of all 168 cells (`--phase probe`: pinned solution, kernel
name → macro-tile and DepthU, resolved stagger triple and GSU from the `TENSILE_DB=0x40` dump),
`data/uso_r2_predictions_gfx1201.csv`, computed by `tools/uso_r2_predict.py` with the frozen
`tools/graph_delta.py` model (no refit).

**Probe facts (configuration, not performance) `[M]`:**
- 168/168 cells: the ON-descriptor heuristic picks the **same** solution as OFF, so the pinned-solution
  delta is exactly the cost a caller sees when enabling USO through the descriptor.
- 168/168 cells: OFF vs ON kernel-argument dumps differ **only** in the stagger triple (low 16 bits of
  `internalArgs` — GSU and flags — equal; GSU = 1 everywhere).
- Resolved mapping: 151 cells mapping 0 (stagger along M: the **row** clause is the one at risk),
  17 mapping 1. Of the 17, **12 are inert**: all at 64 tokens on fp8/bf8 (llama3-8b q/down,
  qwen2.5-7b gateup/down × 3 fp8 strata), where mapping 1 indexes an N axis that is a single
  macro-tile, so every workgroup gets K-offset 0 (S = 1) and *no* clause is at risk even with USO off.
- The three fp8/bf8 strata pin macro-tiles of the same shape at every (shape, tokens), so the model
  gives them identical predictions; f16 pins differ.

**The edit and the prediction rule.** USO = cut StaggerU → K_START_SPREAD on the same kernel
(verified above to be the *only* change). Predicted delta per cell = 0 if the resolved spread
S_now < 2 (the edit removes nothing), else the band's spread value V(tokens).

**Provenance of the magnitude (reviewer round 4).** V(tokens) is *not* graph-derived: it is the
f16 StaggerU-off penalty measured by su0-retune and imported as a constant
(`tools/graph_delta.py` `SPREAD_VALUE_PCT`: 14.8 / 14.2 / 8.5 / 0.0 / 0.6% for token bands
<64 / <256 / <1024 / <4096 / ≥4096). The graph supplies the *structure* — which cells are inert,
which axis is at risk, how dtype enters, where the policy differs — and V is a transfer baseline.
So P2, P3, P5 and P6 are the structural predictions under test; P4's absolute numbers test the
transfer of an f16 baseline to new cells.

| # | prediction | what would falsify it |
|---|---|---|
| **P1** | USO's cost on these cells is entirely the stagger: same kernel, same grid, same GSU; heuristic unchanged. | (already confirmed by the probe, 168/168) |
| **P2** | The **12 inert fp8 cells** (64 tokens) cost **0** within their noise floor. | any of the 12 with |delta_on| > max(1%, 3 × floor) |
| **P3** | **Dtype neutrality.** The only dtype edge in the graph is bpe → stride shift → device clamp, already resolved per launch. So at matched (shape, tokens) with S_now ≥ 2 in both, fp8/bf8 cost = f16 cost: matched-ratio geomean ≈ 0. f8/f8, bf8/bf8 and f8/bf8 equal to each other. | matched-ratio geomean CI excluding 0 by more than a few points; strata differing from each other |
| **P4** | Magnitudes (transfer baseline): per band 16: +14.8, 64: +14.2 (fp8 strata +5.86 because of the inert cells), 128: +14.2, 512: +8.5, 2048: 0.0, 8192: +0.6. Stratum geomeans: f16 **+8.53%**, each fp8/bf8 stratum **+7.17%**; all 168 cells **+7.51%**. | — (a baseline to compare against, not a structural claim) |
| **P5** | **Policy.** POL = ON on every cell with tokens > 16 and = OFF at 16, so D = geomean(ON) − geomean(POL) comes only from the 16-token band: **D ≈ +2.44 pt** over all 168 cells (f16 +2.47, each fp8 stratum +2.44). Resolvable: with per-cell floors ≲ 1% the CI half-width should be well under 1 pt. Null arms: POL vs matched arm ≈ 0 (descriptor set per launch costs nothing measurable at these kernel durations). | D's CI containing 0; POL-vs-match nulls outside the floor |
| **P6** | **Column-only mode** (pt/uso-column-mode `uso=2`: keep the stagger, pin mapping 0). On the 151 mapping-0 cells the launch is *identical* to USO off → **0 exactly**. On the 12 inert mapping-1 cells pinning mapping 0 *adds* spread (1 → 8..32): graph_delta prices it 0 (no loss); a gain is possible and the reuse term can flip its sign. Remaining 5 mapping-1 cells: 0 except f16 llama3-8b-kv 8192 (+0.46%). Column-mode geomean ≈ **+0.0%** on every stratum, vs +7-8.5% for two-sided USO. | (not timed here unless the uso=2 build is available; see §6) |

Consequence of P6 worth stating before any number: on these strata the shipped launches stagger
along **M** in 151/168 cells, so the **column (token) clause already holds with USO off** on those
cells, and the two-sided USO cost there is paid entirely for the **row** clause.

---

## 4. Task 1 — USO cost on every stratum and token band `[M]`

`bench/gfx1201/uso_r2_timing.sh --phase time`, analysed with the pre-declared recipe (§2):
`data/uso_r2_cells_gfx1201.csv` (per cell), `data/uso_r2_summary_gfx1201.txt` (full output).
**168/168 cells retained** (all complete, validated, supported, |null| ≤ 1%). Positive = USO slower.
Each entry: geomean over the 7 shapes [95% two-stage bootstrap CI] · median per-cell noise floor.

| tokens | f16→f16 (ref) | **f8/f8→f32** | **bf8/bf8→f32** | f8/bf8→f32 |
|---|---|---|---|---|
| 16 | +26.66% [+10.4, +51.1] · 0.04% | +10.55% [+3.6, +22.3] · 0.31% | +8.39% [+3.3, +13.7] · 0.28% | +9.39% [+3.7, +16.2] · 0.55% |
| 64 | +32.39% [+12.1, +62.9] · 0.11% | +19.94% [+3.0, +43.3] · 0.37% | +18.70% [+2.6, +41.7] · 0.44% | +21.78% [+3.7, +46.9] · 0.47% |
| **128** | +34.67% [+21.6, +51.8] · 0.16% | **+8.13%** [+1.5, +15.9] · 0.37% | **+3.45%** [+0.6, +7.0] · 0.45% | +8.71% [+1.9, +19.7] · 0.36% |
| **512** | +12.68% [+1.3, +34.7] · 0.38% | **+2.09%** [−0.4, +4.9] · 0.31% | **+1.95%** [−0.4, +4.7] · 0.36% | +1.96% [−0.7, +5.1] · 0.31% |
| **2048** | +1.83% [−0.5, +5.9] · 0.45% | **−0.43%** [−1.0, +0.0] · 0.53% | **−0.24%** [−0.6, +0.1] · 0.30% | −0.19% [−0.6, +0.1] · 0.36% |
| **8192** | +1.29% [+0.1, +3.3] · 0.37% | **−0.16%** [−0.7, +0.3] · 0.31% | **−0.35%** [−0.9, +0.1] · 0.35% | −0.32% [−0.9, +0.2] · 0.24% |
| **all 42 cells** | **+17.45%** [+10.9, +26.0] | **+6.45%** [+2.7, +10.7] | **+5.11%** [+1.9, +9.1] | **+6.62%** [+2.7, +11.6] |

All 168 cells: **+8.80% [+6.2, +11.4]** (two-stage); resampling the **seven shapes** as clusters
(all strata share them, so cells are not independent): **[+4.5, +13.6]**. Per stratum, shape-cluster
95% intervals: f16 [+9.1, +29.3], f8/f8 [+2.1, +11.0], bf8/bf8 [+1.2, +9.7], f8/bf8 [+2.1, +11.3].

**Measurement quality (the reviewer's heavy tail is gone).** NUL vs OFF: median |null| **0.10%**, max
0.87% over 168 cells (round 1: median absolute 1.20/1.56%, tails of tens of percent). POL vs its
matched arm: median |.| 0.07% (POL=OFF cells, n=28) and 0.11% (POL=ON cells, n=140), max 0.82%.
Host enqueue time per launch ≤ 0.45 × GPU time on all 126 fp8/bf8 cells. **The 42 f16 cells have
no host measurement**: the host column was added to the harness after they ran (timing logic
unchanged), so "not host-bound" is shown for fp8 only. HIP events bracket GPU execution; CPU-side
work that does not delay the GPU queue is invisible to them, so this is GPU-time cost, not
end-to-end API latency. Heuristic pick identical OFF vs ON 168/168; pinned solution
identical between probe and timing 168/168. One machine event worth recording: in one f16 cell the
whole GPU slowed ~2.2× half-way through (all four arms together; ON/OFF ratio unchanged at 1.42 vs
1.43) — the ABBA ratio design absorbed it, an absolute-time design would not have.

**Round 1 understated the cost at small token counts.** Round 1 reported f16 +10.4% at 16 tokens
and +25.1% at 64. Measured here with a pinned solution and in-process ABBA: +26.7% and +32.4%.
Cross-check with the stock client on one cell (llama3-8b-q, 16 tokens, f16; 5 OFF/ON
`hipblaslt-bench` process pairs, 3000 iterations each): OFF 25.9–31.5 µs, ON 45.75–45.79 µs, i.e.
+45% to +77% — the same direction and order as this harness's +43.0% on that cell, and far from
round 1's band geomean. Round 1's short adaptive windows and `noisy`-status runs were the cause; its
16-token figure should not be reused.

Findings:

1. **fp8/bf8 strata cost markedly less than f16, not the same.** +5.1% to +6.6% vs +17.5% overall;
   at 128 tokens +3.5–8.7% vs +34.7%; at 512 tokens +2% vs +12.7%. The three fp8 strata agree with
   each other (overlapping CIs everywhere; they pin the same macro-tiles). `[M]`
2. **USO is free from 2048 tokens up on fp8** (every CI includes 0, point estimates −0.2 to −0.4%),
   and costs ≤ 1.8% on f16. The cost lives at ≤ 512 tokens and peaks at **64 tokens** on fp8. `[M]`
3. **The 64-token peak on fp8 is driven by 3 of 7 shapes** (llama3-8b gateup +64–90%, llama3-70b q
   +63–69%, llama3-8b kv +25–27%), while the other 4 cost **0** — exactly the four inert cells of
   P2 on each fp8 stratum. `[M]`

## 5. Task 2 — the per-GEMM policy, resolved `[M]`

Three arms in one process, the policy decided and set per launch on its own descriptor inside the
timed region (reviewer: "the timed region excludes deciding and setting the descriptor" — fixed).

| scope | USO always on | policy (col rule, tokens > 16) | **D = saving** [two-stage 95% CI] · shape-cluster [95% CI] | resolved? |
|---|---|---|---|---|
| all 168 cells | +8.80% | +6.56% | **+2.24 pt** [+1.24, +3.80] · cluster **[+0.97, +4.05]** | **yes** (both) |
| f16→f16 | +17.45% | +13.00% | +4.45 pt [+0.92, +9.81] · cluster [+1.72, +8.35] | yes |
| f8/f8→f32 | +6.45% | +4.72% | +1.73 pt [+0.35, +4.03] · cluster [+0.63, +3.19] | yes |
| bf8/bf8→f32 | +5.11% | +3.73% | +1.39 pt [+0.23, +2.76] · cluster [+0.54, +2.35] | yes |
| f8/bf8→f32 | +6.62% | +5.03% | +1.59 pt [+0.35, +3.40] · cluster [+0.61, +2.77] | yes |

(First interval: two-stage cell+round bootstrap, pre-declared. Second: shape-cluster resampling,
added after the reviewer's round-4 note that the 7 shapes are shared. The table above was re-run
by the stricter analyzer; the first version printed [+1.21, +3.72].) Leave-one-shape-out D ranges
1.51–2.64 pt (reviewer's computation).

Per band, D is +8.5 to +26.7 pt at 16 tokens (where the policy is OFF) and within ±0.6 pt of 0 at
every other band (CIs include 0): the policy reproduces USO wherever it says ON. **Predicted
D = +2.44 pt (P5); measured +2.24 pt — the point prediction is confirmed and D is resolved under
both resampling schemes.** Two parts of P5 did *not* hold as written: (a) "CI half-width well under
1 pt" — measured half-width ≈ 1.3 pt (two-stage) and ≈ 1.5 pt (shape-cluster); the reviewer shows
even a zero-noise version of the prediction has a cell-resampled interval of [1.65, 3.24], so the
claim never followed from the model; (b) literal per-cell null falsifier: **0/168** POL-vs-matched-arm
cells exceed max(1%, 3 × floor), but **17/168** exceed their own median-absolute floor — the
aggregate null is clean, individual cells are not all inside their floor.

"A few points" was not pre-defined; the resolution claim rests on the CI excluding 0, which was.
The weighting (6 token bands equally, 7 shapes equally) was fixed by the grid, not by a workload
model, and D scales with the share of ≤ 16-token GEMMs in a real mix.

What this does and does not buy, stated plainly:

- The saving is real but confined to the 16-token band, and its size depends entirely on the
  workload mix (this grid weights each of 6 bands equally). On a decode-heavy mix (mostly ≤ 16
  tokens) it is large; on a prefill-heavy mix it vanishes.
- **This policy is a column-clause policy.** At 16 tokens the shipped launches stagger along M
  (mapping 0 in 151/168 cells), so with the policy OFF the **row** clause is broken and only the
  column (token) clause is guaranteed. That is exactly the RL target (identical token rows of the
  activations → identical logits), but it is not upstream's two-sided contract. The row-clause
  analogue (`M > MT_M_min = 16`) is ON for every shape here (M ≥ 1024), so a two-sided policy
  saves nothing on these GEMMs.
- The policy's host cost (decide + `hipblasLtMatmulDescSetAttribute` per launch) is not measurable
  at these kernel durations: POL-vs-matched-arm median |.| 0.07–0.11%.

## 6. Task 4 — the column-only mode (pt/uso-column-mode, `uso = 2`) on the fp8 strata `[M]`

The mode's build was available (that branch's `libhipblaslt`, host-only change, same device code
objects), so P6 was measured rather than left a prediction. `bench/gfx1201/uso_r2_colmode.sh`,
arms OFF/ON/**COL**/NUL in one process on the same pinned solution; `data/uso_r2_colmode_cells_gfx1201.csv`.
Cells: all 17 mapping-1 cells (where the mode changes the launch) + the 7 f8/f8 128-token cells as
mapping-0 controls. 23/24 retained (one dropped: null −1.25%).

**Selection and launch identity for mode 2 `[M]`.** The heuristic under the `uso = 2` descriptor
picks the same solution as OFF in 24/24 cells (`HEUR2 ... same_as_off=1`). Probe (`TENSILE_DB=0x40`)
OFF vs COL: on the 7 mapping-0 controls the full argument dump is **identical**; on the 17 mapping-1
cells only the mapping bits differ (StaggerU 32 and the stride shift kept, low 16 bits equal).

**Bitwise gate on every timed solution** — `bench/gfx1201/uso_r2_gate_harness.cpp` (a copy of the
round-1 row/column harness with `--alpha` and a NONFINITE count; reviewer round 4 showed the
original's alpha = 1 can overflow f16 D on pin 10132), `--solution <pin> --uso 2`, wide fill,
alpha = 2^-10 as timed, **3 repeats**: column clause **uniform 72/72 runs**, whole-matrix hash
identical across the 3 repeats in 24/24; row clause **non-uniform 72/72** — column-only, as
designed; **0 non-finite outputs** in 144 launch checks. The gated index equals the timed pin 24/24.
(A first gate pass with the alpha = 1 harness gave the same 24/24 / 24/24 verdicts; superseded.)

| class | cells | P6 prediction | measured COL vs shipped OFF |
|---|---|---|---|
| mapping 0 (controls) | 7 | 0 exactly (identical launch) | −0.53 … +0.45%, all within 3× floor — **confirmed** |
| mapping 1, inert (S = 1), fp8 64 tokens | 11 | 0, "gain possible" | **−1.3% to −45.4%** (median −14%): a large **gain** |
| mapping 1, live, adds spread 8→16 (fp8 kv, 512) | 3 | 0 | +1.1, +1.1, +1.7% — small loss (reuse term) |
| mapping 1, live, loses spread (f16 kv 2048/8192) | 2 | 0.0 / +0.46% | **+8.27% / +6.85%** — miss |

Projected over all 168 cells (mapping-0 cells contribute 0 by construction, confirmed on the 7
controls; mapping-1 cells their measured value): **column-only mode −1.54% vs shipped** (f8/f8
−2.85%, bf8/bf8 −2.73%, f8/bf8 −0.89%, f16 +0.35%), against **+8.80%** for two-sided USO and
+6.56% for the column policy.

Two consequences:

1. **On the fp8 strata a column-only guarantee is free — in fact faster than shipped.** The
   shipped launch at 64 tokens aims its stagger at the single-tile N axis on 4 of 7 shapes, wasting
   it (S = 1). The mode pins the driver to M, restoring a spread of 8–32 and recovering up to 45%.
   That is a defect in the *shipped* mapping choice (the resolution in
   `ContractionSolution.cpp` `ContractionSolution::calculateAutoStaggerU`, origami `select_staggerU` as the implementation),
   found by the graph's inert-spread class: a graph edit "rewire the K_START_SPREAD driver to the
   axis with ≥ 2 tiles" is a pure win there independent of determinism. `[M]`
2. **Where the mode loses spread it is not free**: the two f16 kv cells (S 16→8 and 32→8) cost
   +7–8%. The graph predicted 0 because its imported band value V is 0 at ≥ 2048 tokens — the
   transfer constant, not the structure, failed there.

### 6b. Column clause on all 168 shipped launches, USO off `[M]`

`bench/gfx1201/uso_r2_gate_pins.sh`: the gate harness on **exactly the 168 timed pins**, shipped
library, descriptor USO = 0, wide fill, alpha 2^-10, 2 repeats, non-finite counted. Prediction (the
committed per-pin `axis_at_risk` column, written before any gate): the column clause can break only
where the resolved mapping is 1 **and** the spread S ≥ 2.

| | observed break | observed uniform |
|---|---|---|
| predicted column break (mapping 1, S ≥ 2) | **5** | 0 |
| predicted column-uniform | 0 | **163** |

**168/168 agree**, 0 non-finite outputs, gated index = timed pin in 168/168. The five breaks are
llama3-8b-kv at 512 tokens (three fp8 strata) and at 2048/8192 tokens (f16). So on these strata
**the shipped launch already keeps the token (column) clause on 163 of 168 GEMMs with USO off**;
two-sided USO's cost there buys only the row clause. This upgrades the "151 already-uniform" claim
of §3 from a stagger-only prediction to a gated result (163 includes the 12 inert mapping-1 cells).

### 6c. Row clause on all 168 timed pins (correction round) — prediction `[P]`, written before the run

Reviewer round 16: §6b tests only columns. Predicted from the committed `axis_at_risk` column of
`data/uso_r2_predictions_gfx1201.csv` (unchanged since d8c269810d7), same harness and settings as
§6b (shipped library, wide fill, alpha 2^-10, 2 repeats, `uso_r2_gate_pins.sh --mode row`), scored
fail-closed by `tools/uso_r2_gate_score.py`:

- **USO off (`--uso 0`):** the row clause breaks on exactly the **151** pins with mapping 0 and
  S ≥ 2 (`axis_at_risk = row`) and holds on the other **17** (12 inert mapping-1 + 5 live mapping-1,
  whose stagger drives N, not M). A break additionally needs a rounding difference to occur on this
  fill, so "predicted break, observed uniform" would be a soundness-irrelevant false positive, while
  "predicted uniform, observed break" would falsify the structure.
- **USO on (`--uso 1`):** the row clause holds on **168/168** (stagger clamped).

## 7. Prediction scorecard

| # | result |
|---|---|
| P1 (USO = stagger only; same pick) | **confirmed** for launch *configuration* 168/168 (probe), pins and macro-tile equal in timing 168/168. Identical configuration is not identical end-to-end API time (host work not on the GPU queue is unobserved). |
| P2 (12 inert cells cost 0) | **confirmed**: median 0.00%, all 12 within max(1%, 3×floor) (largest +1.78% at floor 0.62%) |
| P3 (dtype neutrality) | **not supported as a transfer, not refuted as a mechanism**: on the 38 matched active-active (shape, tokens) pairs per stratum the fp8/f16 ratio geomean is −8.6% to −10.0%, but the shape-cluster 95% CI upper ends are −0.1% / −0.9% / **+0.1%** (f8/bf8, bf8/bf8, f8/f8) — at the edge of 0, not "excluding it by several points". None of the 38 pairs match MT triples, only 9 match S and mapping, and the output widths differ (f16 vs f32), so this is not a dtype-only comparison. The three fp8 strata do equal each other. f16 and fp8 pin different macro-tiles, so this is not an isolated dtype edge; the graph's only dtype edge (bpe → stride shift → clamp) is already resolved per launch and cannot produce it. The graph lacks the node that sets how much a spread is *worth* per launch. `[H]` candidates: the K-loop bytes per workgroup per iteration (MT × DepthU × bpe) that a channel collision delays, and the MALL hit rate in this warm-cache regime (achieved 300–1100 GB/s vs 640 GB/s GDDR6 peak shows MALL-served traffic). Not tested here. |
| P4 (transfer magnitudes) | **poor**, as labelled: per-band MAE 0.3–30 pt; f16 measured 1.5–2.4× the transferred constants at ≤ 512 tokens, fp8 below them at 128/512 and above at 64. |
| P5 (policy D ≈ +2.44 pt, resolvable) | **confirmed**: +2.24 pt [+1.21, +3.72] |
| P6 (column mode ≈ 0) | **confirmed** on the 7 measured mapping-0 cells (identical launch and selection, cost within 3×floor); **direction confirmed, magnitude unpriced** on inert cells (gain up to −45%); **missed** on two f16 cells (+7–8%) |

Origami was not used for any prediction; it is cited only as the implementation that resolves
the launch's stagger triple.

## 8. Remaining limits

1. **One machine, warm caches, TN only, K = in_features of seven LLM shapes.** The cost is
   regime-dependent (MALL-resident traffic); a cold-cache or larger-K regime may differ.
2. **P3's failure is explained only by hypothesis.** A spread-value node keyed on per-iteration
   bytes and MALL residency is the next graph edit; it was not built or tested here.
3. **Column mode was measured on the 24 cells where it matters**, not on all 168; the projection
   uses 0 for the 144 unmeasured mapping-0 cells. That rests on a *prediction* (mode 2 leaves a
   mapping-0 launch unchanged), verified on 7 controls for selection, arguments and time, not on
   all 144. (The column clause itself on all 168 shipped launches *is* gated, §6b.)
5. **Means vs medians.** Per-round mean-block ratios and min-block ratios disagree in sign on 44/168
   cells (7 beyond max(1%, 3×floor) on both, reviewer); every number here is the pre-declared
   median of per-round ratios, and no isolated mean is used.
4. **Bitwise gates are within-run, per-axis 64-bit hashes over the row/column vectors**
   (`rowcol_equivalence_harness.cpp`), on one input fill — evidence of within-run uniformity for
   these inputs, not a proof for all inputs, and not run-to-run determinism (reviewer round 4).

## Reproduce

```bash
# from polymorphic-tensile/
bench/gfx1201/build_uso_timing_harness.sh                                   # CPU only
OUT_BIN=~/pt-data/uso-fp8/rowcol_harness_v2 bench/gfx1201/build_rowcol_harness.sh
bench/gfx1201/uso_r2_rule_sweep.sh && python3 tools/uso_r2_rule_check.py --csv data/uso_r2_rule_gfx1201.csv
bench/gfx1201/uso_r2_timing.sh --phase probe
python3 tools/uso_r2_predict.py --out data/uso_r2_predictions_gfx1201.csv --summary
bench/gfx1201/uso_r2_timing.sh --phase time
python3 tools/uso_r2_analyze.py --pred data/uso_r2_predictions_gfx1201.csv --cells-out data/uso_r2_cells_gfx1201.csv
# column-only mode (needs the pt/uso-column-mode build of libhipblaslt)
OUT_BIN=~/pt-data/uso-fp8-r2/uso_timing_harness_col bench/gfx1201/build_uso_timing_harness.sh
bench/gfx1201/uso_r2_colmode.sh
python3 tools/uso_r2_analyze.py --timing-dir ~/pt-data/uso-fp8-r2/colmode --pred data/uso_r2_predictions_gfx1201.csv \
  --cells-out data/uso_r2_colmode_cells_gfx1201.csv
```
Every script takes `orchestration/gpu-lock.sh` per harness invocation; raw logs stay under
`~/pt-data/uso-fp8-r2/` (not committed).
