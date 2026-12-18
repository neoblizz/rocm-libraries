# Handoff: opt-in, single-launch Origami estimates

**Recommendation: keep stock defaults.** The extensions are useful for
inspecting work and traffic. They improve split predictions in the tested
MI300X regime, not arbitrary edits. The phase-9 fill-only clock did not
replicate consistently. The phase-10 pressure clock **with native
reduction** improves magnitude on fresh GA3 panels, not decisions.
Do not use them to enable a feature, change a kernel, select a substitute,
or rank recovery options for deployment. No retuning or shipped kernel-logic edits.

## Series and contract

**Published on the fork through phase 9 only.** The initial series on
`pt/handoff-origami-mechanisms` starts at `9adc6cf75025dfc31a29d9a20cd549ba87c15ea9`:
`3b8e2abde5a` native API, `5735a7c73d2` Python, `7eb3f5c3459` tests,
`9c3a479c0f0` docs, `d4a29fdb585` parallel-region guard with regression.
The two product subtrees match **8501dd8690b** on `pt/codex-origami-ext`.
The fork continues to `8ab4e9170f8`; the **local** continuation ends at
`aae621c0749`. Use pinned endpoints, not the ambiguous branch name.

```sh
git format-patch -o /tmp/origami-patches 9adc6cf7502..d4a29fdb585
git diff --exit-code 8501dd8690b d4a29fdb585 -- shared/origami bindings/python/rocm-origami
```

`O/` = `shared/origami/`, `B/` = `bindings/python/rocm-origami/`.
`O/include/origami/gemm_extensions.hpp:mechanisms_t` and
`B/csrc/bindings.cpp:estimate_with_mechanisms` expose four switches for
one incumbent (`reuse`, `camping`, `fixup`, `stealing`) and the optional
static compute profile below. With `options{}`
the API returns the stock scalar directly, including maximum-double refusal
(`O/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`). Compare
the two **resolved** launches in cycles. Supply device capacity, mapping,
post-clamp stagger count, actual grid/reduction and queue mode. Never infer
XCC from a name. For parallel Stream-K omit `sk_tiles` or pass all output
tiles, **not** the packed split factor. See `O/README.md:Offline estimates`
and `projects/hipblaslt/tensilelite/src/StreamK.cpp:computeParallelReductionSplit`.

**Costs.** No device-code, tensor packing, workspace allocation or kernel
launch is added. Remap packing cost is **not** priced. This is a host
trace: roughly one visit per tile × K iteration (twice when warm), bounded
row-period loops, LRU entries per live cache panel, resident worker storage,
and queue count × drain rounds (`O/src/origami/gemm_extensions.cpp:trace_panels,operand_t::access,queue_rounds`).
Static cuts and swizzle addresses are approximate; no K-coherent XCC reorder,
mixed partial/whole queues, demand-dependent issue timing or CDNA5 extension.
On x86-64, ROCm 7.2 AMD clang 22, Release shared library with OLC on,
`size -A -d liborigami.so` base → tip: `.text` 547240 → 567304 B,
`.rodata` 19088 → 19664 B. File size +25968 B. `nm -D --defined-only`:
one new strong function, four weak template exports, none removed. No
selection-path runtime speed or ABI compatibility claim.

## Static MI300X compute rate (phase 9)

The published series continues from `d4a29fdb585` with
`f0fdbe34298` (native and Python), `c9c273208cd` (tests), `8ab4e9170f8`
(contract). Portable diffs in `handoff/origami-mechanisms/000{1,2,3}-*.patch`,
without the separate demand experiment. To verify without changing an
existing checkout, point `patches` at this directory and run in the repo:

```sh
(
  scratch=$(mktemp -d) || exit 1
  trap 'rm -f "$scratch/index"; rmdir "$scratch"' EXIT
  export GIT_INDEX_FILE=$scratch/index
  git read-tree d4a29fdb585 && git apply --cached --whitespace=error-all "$patches"/000[1-3]-*.patch &&
    test "$(git write-tree)" = 125b7bb2d941e32637352d4daa41dc691fc4c6b4
)
```

`O/src/origami/gemm_extensions.cpp:compute_clock,estimate_with_mechanisms`
interpolates optional `compute_clocks_ghz` at the resolved main grid for
304-CU, eight-XCD static launches. `O/src/origami/gemm.cpp:tile_latency_impl`
scales arithmetic before overlap, not memory or the helper. Supply four
independent rates in GHz at 76/152/228/304 groups. No built-in constants.
Enable `fixup` for splits and supply resolved, consistent `parts` and
`reduction`. `O/README.md:Offline estimates` describes the interface.

**Evidence.** `notes/codex-busyrate9.md:R2,R6,R7`; frozen `c50bc78913c`
vs `00776d4e9d5:graph/perfwave9/dp-B.json:rows`. On 193 held-out strict
split edits, absolute log error .19452 → .18372, paired difference CI
[−.03262, −.00108]. 191/192 resolved signs either way; just **5/193**
within one mirror floor with rate. All 43 GA2 splits still underpriced
after direction alignment; no reliable stagger or WGM gain. See
`graph/edits/codex-busyrate9-measured.json:metrics,primary_strata`.
No numerical kernel change. Exact products + duplicate row and column
checks passed on all 16 strict calibration bodies in both configurations;
11 off-mode column failures (`graph/edits/codex-busyrate9-dispatch.json:rows`).
The four probe rates at 750 W are not portable to a different power regime
and underestimate the observed split clock drop. The prototype used for B
was `596d61bbfae`; the handoff adds guards for inconsistent Tensile splits
and invalid ratios. No post-label price update.

**Second held-out panel and limits.** `1d39f7aea2a:graph/busyrate9/held-c.json`
vs `747badb1544:graph/perfwave9/c-C.json:rows`, details in
`notes/codex-busyrate9.md:R18–22` and
`graph/edits/codex-busyrate9-c-measured.json:metrics[gsu_strict.edit]`.
Across another 512 distinct MI300X kernels, adding this rate (F0) to the
previous native mechanisms reduced median absolute log error .23573 →
.21988, but the paired interval for this diagnostic difference includes
zero [−.02701, +.00251]. Only 9/512 F0 prices are within one mirror
floor. Keep the profile unset unless independently characterized.

The separate **research-only** reduction-service and mixed-power adapters
are **not** in the series. Their joint test missed its primary threshold
against F0 (−.02665 [−.07078, +.00617]). Separate-helper error improved,
inline-tree error worsened, and all nine predicted strict gains were
measured regressions. No automatic recovery or dispatch policy follows.

**Follow-up, not a change to the patches.** C remains a failed primary.
On 186 different GA2 kernels with existing typed macros, unchanged F2
reduced median absolute log error .29953 → .18011 relative to F0
(paired difference −.11942 [−.19160, −.02926]). **F2 is the validated
magnitude edge for GA2 incumbents within D's limits: GA2 only, represented
geometries only, magnitude only. F1 alone is not confirmed** (−.00616
[−.06972, +.07496]). See `graph/edits/codex-busyrate9-d-decision.json:scope`.
Removing a natural split showed the clearest gain;
the addition-only interval includes zero. Only 5/186 strict prices were
within one mirror floor. Both predicted wins lost, and WGM rescued 0/77
losses. No GA3 transfer or deployment claim. `notes/codex-busyrate9.md:R23–25`,
`graph/edits/codex-busyrate9-d-measured.json:metrics,primary_strata,directions`.

**GA3 calibration is not a replacement price.** In an isolated synthetic
election path, handoff over the partial writers costs a median 5.52,
14.90, 35.02 µs at g=2 (control), 4, 8 vs 1.02 µs for the single-round
proxy. Synthetic full incremental cost exceeds the *entire* split GEMM
in 337/668 exposed matches. The fence and polling pattern matters, but
the scalar synthetic bill does not transfer. No coefficient or kernel
change is shipped from this probe. `notes/codex-busyrate9.md:R26–30a`,
`graph/edits/codex-busyrate9-inline-{measured,context}.json:measured_delta`.
In a **post-hoc** 4→8 comparison on 528 exposed bodies, handoff growth
correlates with F2 residual growth (rho .663), but also with the raw
change (.662). F0 residual growth has the opposite sign at the median.
Do not add this charge to F0. See `notes/codex-busyrate9.md:R30b–30d`
and `graph/edits/codex-busyrate9-inline-p20.json:measured_delta.all.4to8`.

### Phase 10: one research-only refill weight, not an election charge

On the real MI300X kernels, 528 exposed curves, g=8 minus 4: median
main completion +6.225 µs, latest wave entry +11.40 µs, individual
wave main −4.63 µs, sync after the last producer +0.00 µs, read/add
+1.08 µs. A bitwise-checked measurement copy separated wall stages;
stochastic samples on the original are a residency check, not clocks.
At g=8 the median copy/original ratio is 1.041. See
`notes/codex-ga3-10.md:§3–6`, `graph/edits/codex-ga3-10-calibration.json:stages`.

**Offline experiment only.** Let H(g) be the ceiling of the resolved
grid divided by 304 × the incumbent's declared workgroups per CU. Add
`2100 × 3.7157803271771606 × (H(g) − H(1))` reference cycles to **F2**
at each endpoint. The constant is a paired 4/8 stage intercept minus
the already-paid main intercept on 223 single-resident exposed kernels,
not a fit to latency ratios or a portable hardware constant. Host cost:
one scalar, two ceiling divisions and a multiply-add; no GPU code,
packing, launch or workspace from the estimator. The split itself still
needs partial storage and, for GA2, a helper. `tools/ga3_10/frontier.py:price`,
`graph/ga3-10/refill.json`, joint forecast `c7a432d1b9e`.

Automatic splits in these panels fit one cohort by construction. Removing
them does **not** test a refill. Only 103/506 E and 84/132 F edits change
the price, all forced 1→2 (`graph/ga3-10/support.json:panels`). Do not
adjust the native round count, transplant this term onto stock or F0,
or use the model for dispatch. On L, adding M improves F2 by .02709
but **worsens** the better Fp bill by .02128. M is not in the patches.
`graph/edits/codex-ga3-10-l.json:tests.overall.paired`.

**Phase-9 incremental cost and compatibility.** Four host rates and one diagnostic;
constant-time interpolation per estimate. No new device code, launch,
workspace or packing. **Rebuild C++ and binding consumers**: on x86-64,
`sizeof(mechanisms_t)` 200 → 240 and `sizeof(mechanism_estimate_t)`
176 → 184 bytes; public structs changed even though dynamic symbol names
did not. Release shared `liborigami.so` OLC on, NN off, AMD clang 22:
`.text` 567304 → 568552 B, `.rodata` 19664 → 19840 B, file +1528 B
(`size -A -d`, `stat -L`, `nm -D --defined-only`, clean before/after).
Clean tip 251/251 CTest; `[mechanisms]` 12 cases, 107 assertions;
isolated OLC-off Python `B/tests/test_gemm_extensions.py` 1/1. Each
portable patch reproduced its commit tree in a disposable Git index.

## Pressure clock with native post (phase 10)

**Scope.** Local-only continuation of `8ab4e9170f8`: `c4d9ecfd06f`
native and Python, `826d1c26f39` tests, `aae621c0749` contract. Portable
`handoff/origami-mechanisms/000[4-6]-*.patch`, verified in series. No
library selection or shipped logic changes. To reproduce without a
checkout, use the phase-9 scratch index procedure with base `8ab4e9170f8`,
pattern `000[4-6]-*.patch`, expected tree
`b8fe7e64fa0b68fea60aff84bf113d85d0ca96fe`. Alternatively apply all six
to `d4a29fdb585`. From `polymorphic-tensile/`, verify the three-patch
continuation with `tools/model12/cpu.sh handoff --mechanisms-only`.
This uses a disposable index and needs only the published `8ab4e9170f8`
history and the tracked patches and receipt, **not** the local continuation,
native build or launch archive. It checks each tree, not commit metadata.

`O/include/origami/gemm_extensions.hpp:pressure_clocks_t` and
`O/src/origami/gemm_extensions.cpp:estimate_with_pressure_clocks`
expose Fp for **one resolved** warm single-batch static GA3 launch on
304-CU MI300X. Supply the same four grid-fill rates as F0 for each of
four pressure knots (0, .5, 1, 4); measured reference input here is
`graph/busyrate9/array-rates.json:profiles` at 750 W. No built-in rates.
`pressure_rates` interpolates by 512 × estimated warm L2 miss bytes /
padded matrix FLOPs, then `compute_clock` interpolates by grid. Only the
arithmetic term changes before overlap; keep native fixup. Pass resolved
USO, no stagger, mapping, grid, MALL capacity, reuse/warm/fixup, split
1/2/4/8, tree for splits. Half/BFloat16 16×16×16; Float using XFloat32
16×16×8 takes the first row only. Not GA2, Stream-K, batch or RDNA.
`O/README.md:Offline estimates`, `B/csrc/bindings.cpp:estimate_with_pressure_clocks`.

**Evidence, not enablement.** `notes/codex-ga3-10.md:§§11–18` and
`graph/edits/codex-ga3-10-{e,f,g,l}.json:tests,qualified`. E and F
failed their original nested-model primaries. E suggested Fp. G confirmed
Fp minus F0 on 500 E-like GA3 bodies: −.06138 [−.07274, −.04649]. L
confirmed on 1,000 mixed bodies: −.03644 [−.04570, −.02673]; the 650 GA3
adds and 293 removals both improved, 57 GA2 adds tied at the median.
G and L predicted-gain precision **5/14 and 8/37**; no qualifying cell.
All 756 G and 1,000 L incumbents passed four bitwise gates per arm,
including repeats, with no same-arm fingerprint changes. This checks the
protected launches, not bitwise equality **between** split counts.
`27330ac1f6a:graph/eval10/g-trace.json` and
`ed5c4b14b41:graph/eval10/l-trace.json` (`rows,replicates`). The long-G
counter check favored Fp over nominal GHz but predicted −.98% vs +15.80%
median observed change (`graph/edits/codex-ga3-10-clock.json:tests`).
Do not interpret the estimate as a clock reading or a power-control API.

**Independent replication.** With the same nine arms, panel L2 (2,000
new incumbents, including 1,987 GA3) confirmed lower median absolute log
error: Fp .21210 vs F0 .23463, difference −.02252 [−.02726, −.01649].
Both GA3 directions improved. The 13 GA2 additions tied at the median;
no GA2 removals. Adding M to Fp worsened error by .01729. Only **5/28**
predicted Fp gains won; no qualifying cell. All 17,616 same-arm checks
matched, including repeats. No change to the patches or defaults.
`notes/codex-ga3-10.md:§22`, `graph/edits/codex-ga3-10-l2.json:tests,qualified`,
`e34b4db03e0:graph/eval10/l2-trace.json:rows,replicates`.

**Cost and replay.** One new function export; no further public struct
change. The caller supplies 16 doubles (128 bytes here) by reference.
One existing warm trace, constant interpolation work; no new device
operation, tensor packing, workspace or clock change. Independent clean
phase-9 → phase-10 builds (x86-64 Release AMD clang 22, ROCm 7.2, OLC on,
NN off): `.text` 568552 → 571528 B, `.rodata` 19824 → 20080 B, file
853008 → 856904 B, 335 → 336 defined dynamic symbols, none removed.
252/252 CTest, `[mechanisms]` 13 cases/136 assertions, two Python
tests on an isolated OLC-off build. `tools/ga3_10/handoff.py:parity`
verified **exact** native F0 and Fp cycles, clocks and miss bytes on all
3,398 released G/L GA3 endpoints. Post-release equivalence only, not an
independent validation. `graph/edits/codex-ga3-10-handoff.json:equivalence`.

```sh
# From polymorphic-tensile/, using a fresh directory in a CPU-only environment.
tip=$(git rev-parse "${tip:-aae621c0749}^{commit}") || exit 1
test "$(git rev-parse "$tip^{tree}")" = b8fe7e64fa0b68fea60aff84bf113d85d0ca96fe || exit 1
tools/cover11/cpu.sh bash tools/graph_origami/build.sh "$build" "$tip"
bash tools/ga3_10/handoff.sh "$build" "$tip"
```

With a locally reconstructed series, set `tip` to its committed tip first.
`tools/ga3_10/handoff.py:replay` checks the product subtrees. The full
historical parity test also needs the archived G/L material.

## Phase 11: retain the native reduction

**No additional product patch.** On static protected MI300X split
additions, replacing the incremental native epilogue and post with an
absolute FP32 traffic charge and one GA2 launch did **not** pass either
primary. Median absolute log error difference vs Fp on GA3 (303 bodies)
was −.00492 [−.06466, .03977]; vs F2+GA3 on GA2 (seven) +.00103
[.00014, .00724]. On the secondary scalar FNUZ transfer, the same bill
improved GA2 but worsened GA3, with zero confirmed wins from 60 predicted
gains. Do not infer service time from request counts alone. No added API,
workspace, packing, launch, or clock change. Stock defaults stand.

`notes/codex-add11.md:A10,A12–15,A18` includes the counter attribution,
clean six-patch reapplication and 3,398-endpoint parity check. Measured
rows: `5ec85535795:polymorphic-tensile/graph/eval11/a-labels.jsonl:1`
through 310 and `l3-labels.jsonl:1` through 2,000 (additions only).
`graph/edits/codex-add11-pa{,-l3}-result.json:measured_delta` binds the
hashes, comparisons and limits. These are prediction checks, not changes
to a dispatch policy or demonstrations of bitwise equality across splits.

**Separate gfx1201 transfer: inconclusive.** GF priced only automatic
static GA2 incumbents, batch one. F0 supplies the serialized split and
parallel reduction to the native gfx1201 model (`fixup` only), not the
MI300X pressure clock or PA. Keep the 32 host scheduling units distinct
from 64 analytical CUs. No extra device code or packing from the model;
the split itself still needs FP32 partial storage and a post kernel.
`tools/add11/g1_price.py:endpoint`, `notes/codex-add11.md:A19–22,A26`.
The untimed 229-body gate passed 2,748 pattern checks, including the
clone control (`d5665843e91:polymorphic-tensile/graph/eval11/gf-gate.json:records`).
The 229 first passes had a median latency change of +39.203% and median
absolute clone change of 0.802 percentage points. Eleven unsealed
repeats were replaced unread under a one-time exception. A final
interruption left only 168 sealed repeats; missingness may depend on
duration. **Descriptive only:** no score, transfer claim or retry.
`522b3e8d7df:polymorphic-tensile/graph/eval11/gf-labels.jsonl:1–229`,
`notes/codex-add11.md:A29,A32–38`, `graph/edits/codex-add11-gf-result.json:measured_delta`.

## Phase 12: pricing coverage, not a new product switch

**Keep the stock A/B hint guard.** On 3,093 phase-11 gfx942 Double SK3
workspace removals, native F0 declined **1,241 (40.1%)** before pricing
either endpoint. This is an estimator limitation, not a kernel failure:
30 of the 64 exposed pairs passed the live gate but still had no F0 price.
Another 800 have finite estimates **and** nonzero hints. They are excluded
by the zero-hint research contract, not by Origami. Counts precede alias,
problem and exposure exclusions; these are pairs, not unique kernels.

| K4 source reduction | All | Stock refusal | Finite, hinted | Finite, no A/B hint |
|---|---:|---:|---:|---:|
| Tree | 911 | 326 | 242 | 343 |
| Parallel | 2,182 | 915 | 558 | 709 |

At `aae621c0749`, see `O/include/origami/types.hpp:639–640`,
`O/src/origami/gemm.cpp:699–743,3452–3455` and
`O/src/origami/gemm_extensions.cpp:537–550`. Preserve both hint fields
and the serialized launch. Never subtract `DBL_MAX`, replace it with zero,
clear a hint or try a different kernel. A future fixed-incumbent pricing
API distinct from ranking would require separate review, exact stock
parity on supported inputs and prospective validation on the new domain.
No such API is in this series.

**Graph only.** `graph/pricing/mi300x.json` and `tools/model12/pricing.py:default`
route protected static split edits, not product dispatch: Fp (F0 where
identical) or Fp8 for GA3; F2+GA3 only for natural BF16 GradB and native
f32 GA2 additions matching L7/L8, otherwise GA2 F0. The fp8 profile,
refill and GA4 factorial replacements are **not** new product APIs. The
K2 experiment replaces the unsplit T mainloop and/or the S conversion
on zero-hint parallel removals only. It does not fix the native 4-byte
main split-store proxy for Double, price tree by transfer, or demonstrate
work stealing. No added packing, workspace, code object or dispatch from
these host-side checks. No new device bitwise or performance claim.

**Recheck:** `tools/model12/cpu.sh handoff` with the archived K4 inputs,
isolated product binding and local product history. See
`graph/edits/codex-model12-handoff.json:evidence.coverage,routes` and
`notes/codex-model12.md:M14` for coverage, the review and patch tree IDs.
[Serial L2](origami-serial-l2.md), [unpriced gfx1260](origami-gfx1260.md)
and [classic swizzle](feature-enable-p3-cell38-dtv-swizzle.md) are
independent routes with their own bases, not patches 7–9 of this series.

## Original evidence and limits

Paths here are relative to `polymorphic-tensile/`. Forecast model
**371a329f7b6** predates the invalid-input guard; no affected frozen
launch. Prices use `graph/origami/constants-ext.json:devices,address_phase,queue`.
Detailed methods and caveats: `notes/codex-origami-ext.md`.

* **Held-out:** `graph/edits/codex-origami-ext-effects.json:353` (203 paired
  edits): problem median absolute log error stock .03481, combined .02528,
  zero .02260. Combined minus zero 95% CI [−.01161, +.01558]; 48/88 resolved
  signs and 5/70 magnitudes. Same file `:2309`: split gains hold by problem
  but not by kernel (nine-UID difference CI [−.585, +.007]). `:1494`:
  incremental stealing resolves once in three, magnitude missed.
* **Traversal:** `:1657,1983` in that record: F misses both resolved
  magnitudes; M4 gets both resolved signs wrong even with memory exposed
  (`4b14d9fe2a0:polymorphic-tensile/notes/graph-origami.md:§11`). Phase
  excesses come from one strided acquisition and are applied regardless
  of demand. Pitch and size were confounded, the level is a size proxy,
  and start concentration alone is insufficient. Demand dependence remains
  a hypothesis. S4: no baseline signal. Exploratory S6: six private signals
  without math, not coefficient replication; at 256 MiB two gaps **grow**
  with dominant math. No exposure coefficient at either size. See
  `graph/edits/codex-origami-ext-exposure.json:15` and
  `graph/edits/codex-origami-ext-replication.json:16`.
* **Counters:** `graph/edits/codex-origami-ext-counters.json:24,206`:
  MI355X exact work/atomic counts 11/11, L2 within 10 pp 10/11, fabric
  and busy within 20% **0/11** each. MI300X primary refused (5/9 XCC
  mismatches); `graph/edits/codex-origami-ext-layout.json:15` is only a
  post-acquisition diagnostic. No validated post-MALL HBM, LLC hits or true
  occupancy. Exact work does not establish service time or a steal benefit.
* **Correctness:** `O/tests/test_gemm_extensions.cpp` (`[mechanisms]`)
  checks exact stock equality, rejection, bytes, cuts and queues; 10 cases,
  76 assertions. Clean tip, `O/README.md:Build and test`, ROCm 7.2, NN off:
  249/249 CTest with OLC on; OLC off 223 native cases on the matching
  session tree. Installed binding `B/tests/test_gemm_extensions.py:test_opt_in_estimate`
  passed. `tools/origami_ext/differential.py` matches 48/48 cold CPU traces.
  No device numerical change here. The 20 client checks in
  `graph/origami/counter-gfx{942,950}.json:slots` are strict norm/allclose,
  **not** bitwise row/column USO evidence.
