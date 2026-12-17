# Does pricing split service help on unseen incumbent kernels?

## C0. Scope request, CPU only

**Steering request.** Reserve BF16 only. Keep the B1 `USO1, GSU1` →
`USO1, GSU g, MultipleBuffer` edit, FP32 accumulation, beta zero, no
epilogue. The old small Equality frame appears exhausted for **long-K
underfill** after the new exclusions. I propose to test transfer to
controlled regimes of unexposed *shipped incumbents*, not pretend those
are new Equality picks. Authenticate a solution on its original shipped
key, hold it fixed and form problem shapes from its own tile, CU occupancy
and DepthU. One assigned split per test shape; no ranking, K search or
substitution. Keep eligible original-key tests separate. Include the
plain BF16 NN family as well as TN on MI300X to increase the body count.
Use BF16 TN on gfx1201. I'll publish the census, exact separation and
whole-body reservations before acquisition; no device approval requested
at this checkpoint.

**Verified starting point.** From `d611b122582`, CPU builds via
`tools/graph_origami/build.sh` with `e10dc962140` (stock) and `371a329f7b6`
(B's ext) pass `tools/splitx/replay.py:replay` (16/16, encoded SHA-256
`97042710d2df8ef1d10830b15780898c993872478e7e4885cdd3f1e49b9003f5`).
The model at `371a329f7b6:shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`
already includes `compute_parallel_reduction_latency` from the same
directory's `gemm.cpp`. Adding a second complete conversion cost would
double count. Plan: isolate incremental service with the **real** launch
words, then replace the existing charge or add only the residual. No
constant from evaluation labels. CPU assembly A/B isn't applicable to a
runtime word and extra helper dispatch on the same main text. Check text,
arguments and dispatch path instead. Pattern check skipped: no database.

## C1. Which kernels remain? [CPU, no timing]

**No long-K underfilled source key on MI300X** in this frame, even
before size caps. `graph/splitcost/inventory.json:panels` records the
full unmeasured pool, not a list of selected or exposed kernels. The
counts are for this release and these predicates only.

| device and scoped match | table keys | solution records | static schedule compatible | eligible UIDs / distinct texts | original keys after exclusions | long-K under before caps | under / near / full after caps |
|---|---:|---:|---:|---:|---:|---:|---:|
| gfx942 BF16 Equality NN+TN | 100+230 | 79+175 | 35+105 | 33 / 30 | 56 | 0 | 2 / 1 / 0 |
| gfx1201 BF16 GridBased TN | 9699 | 778 | 743 | 110 / 60 | 1041 | 2 | 0 / 1 / 21 |

`tools/splitcost/inventory.py:compatible,census,shipped` requires
runtime-editable GSU1, GA2, known non-auto WGM, no coalesced or
round-robin split, a single-batch source key and release identity.
T = ceil(M/MT0) ceil(N/MT1); S = (304 CUs or 32 WGPs) × serialized
CUOccupancy. Under = 2T < S, near = S/2 ≤ T < S, full = T ≥ S;
long K ≥ 6144. Count g=4 for under, else g=2. Caps: B1 shape caps
and K ≥ g DU, `4gMN ≤ 128 MiB`, `4gT MT0 MT1 ≤ 256 MiB` (B4). The
two local long keys fail at least one cap. No estimate or performance
measurement enters this inventory.

**R1 #1–2.** `inventory.py:history,guard,historical_text` checks both
tiers of ledger 5, the expanded release audit (`tools/kstart/registry.py:audit`),
the entire K1/K5 and A6 frames and every B20 group. Count unknowns as
exposed, not fresh. Normalize `BBS` macros to `bf16`. Resolve **348**
local historical indices in the release (`tools/codex_review_r2pins.py:metadata`);
for **133** BF16 records block the typed macro, UID, symbol and text,
including CU32 custom ELF functions with explicit sizes. Cross-release
gfx942 indices aren't portable; match numeric UID, symbol, body, macro
and problem, including aliases of each candidate body. Record the two
keys separately for any transfer. Exclusions do not address unpublished
runs or every possible recompilation. No cross-arch pooling.

Reproduction from the repo root. The private build directory initially
also held B1 images; ship only newly built BF16 tables, metadata, helper
and linked libraries named and hashed in `inventory.json:panels`. No
old FP16 table is an input. Use a fresh build directory on replay.

```sh
root=$HOME/pt-data/codex-splitcost
src=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic
mkdir -p "$root/src"
git archive d611b122582 cmake projects/hipblas-common projects/hipblaslt \
  shared/{ctest,mxdatagenerator,origami,stinkytofu} ":!$src" | tar -xf - -C "$root/src"
git archive d611b122582 "$src"/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_{Alik,Ailk}_Bljk_BBS_BH_UserArgs.yaml | tar -xf - -C "$root/src"
cd polymorphic-tensile
HIP_VISIBLE_DEVICES=-1 ROCISA_BACKEND=rocisa OPENBLAS_NUM_THREADS=1 \
  bash bench/remote/fe2_build.sh "$root" gfx942 aquavanjaram/gfx942/Equality 6
PYTHONPATH=tools python3 -B -m splitcost.inventory
```

The last command checks against the registered images, not a promise
of bit-identical rebuilds. The local build is B1's release. The audit
consumes the hash-pinned private `keys.json` from the K1 CPU crosswalk
and needs those library inputs, not any timing data.

## C2. Register the split-service probe and test [before pricing or acquisition]

**Request for steering:** approve the design and untimed gates. Approve
timing *separately* only after the probe forecast and driver are published.
`tools/splitcost/build.sh` and `PYTHONPATH=tools python3 -B -m splitcost.register`
from `polymorphic-tensile/` reproduce the driver and check the registration
on the pinned releases. `graph/splitcost/plan.json` SHA-256
`eaabfc7b3b0391545655e51c6650c40085b0b80efafeebaa72ca4f9b9253e37a`.
No clocks, timing labels or price outputs are sampling inputs.

### Populations and edit

* Confirmatory: **controlled transfer**, gfx942 only, equal weight per
  incumbent UID (one per main text). Authenticate the first match at a
  shipped source key on the scoped library. Carry that same algorithm
  into the registered regime; it need **not** be the library's pick
  there. Query support and recheck UID, index, symbol and words on both
  actual run arms. Use no other kernel. Exact-key companions, individual
  strata, layouts and the entire gfx1201 replica are descriptive only.
* `tools/splitcost/register.py:probe_rows,test_rows,transfer,draft` and
  `graph/edits/codex-splitcost-plan.json`: add `SummationSplit` at g=4
  on **long4** (K ≥ 6144, 2T < S); g=2 on **near2** (K < 6144,
  S/2 ≤ T < S); g=2 on **bridge2** (K ≥ 6144, 2T < S). No g sweep:
  one g per problem. `bridge2` avoids making g synonymous with fill;
  not a factorial experiment. A resolved speedup anywhere is evidence
  in that regime. USO1 on **both** arms; fixed BF16 NN/TN, batch one,
  dense FP32 partials. Not testing USO1 vs OFF, exact equality between
  reduction orders, or deployment. Logical reduction traffic = 4gMN
  write + 4gMN read, **not** double the padded allocation (B4 D2).
* Eligibility and anchors as C1. R2 #3: 56 NN/TN matched keys but only
  55 shape keys. Probe TN 211 excludes NN 54 as well, even though the
  bodies differ. Hash order, exact-eligible first, first representative
  per body. Local track takes one per macro plus exact companions on
  other texts. One eligible exact key per selected body at most. Probes
  share **no** UID, symbol, body, typed macro, source or target problem
  with evaluation. Limit transfer grids by the dense cap. Advance K by
  g DU only on a historical or selected shape collision, never on a
  price or result. `CANDIDATES-*.json` includes distinct source AND run
  keys. Ledger 5 `admit` passes 122 primary and 94 local tuples with
  no hits. Recheck against the FP16 peer before timing.

| separately registered | probe bodies / problems | test bodies | long4 / near2 / bridge2 | exact | lanes, test only |
|---|---:|---:|---:|---:|---|
| MI300X | 2 / 12 | 27 | 27 / 27 / 27 | 3 | 44 bare, 40 scheduled |
| gfx1201 | 2 / 12 | 20 | 20 / 20 / 20 | 7 | 67 local |

### Probe-only fit [hypothesis, fixed before probe]

The incremental PostGSU launch and pass and a K-independent excess
main-store term might explain missing split time. **Do not charge the
same bytes twice.** `371a329f7b6:shared/origami/src/origami/gemm.cpp`
(`compute_tile_epilogue` inside `compute_epilogue_latency`) already
prices FP32 stores. `gemm_extensions.cpp:estimate_with_mechanisms`
includes the parallel reduction price, itself including the extra
launch (`gemm.cpp:compute_parallel_reduction_latency`).

* On each arch independently use two fresh bodies (gfx942: 211 TN and
  35 NN on bare; gfx1201: 4156 and 4115 TN). For each body three full-tile
  grids, 4×5, 10×11 and 17×19, opposite alternating g by body. Hold g and
  MN fixed while doubling K from 512 to 1024. Require integer DU segments.
  No test data or prior panels enter the fit. Use the same matched-buffer
  native analytical model as B5 for the pre-probe predictions.
* `tools/splitcost/probe.patch` against `tools/splitx/probe.cpp`:
  D = unsplit, M = split main only, C = split main plus real PostGSU.
  M suppresses **only** submission of the verified post packet, after
  checking all its words. Count actual and omitted calls separately;
  validate every logical FP32 partial in M and C on exact products
  before timing. Within each of six blocks run one of the six role
  permutations then its mirror. Four warm and 48 hot per slot;
  HIP elapsed time per hot call, same stream. Block arm means, median
  of paired differences over blocks, sample SD and mirror spreads.
* In reference cycles (not measured clocks; `graph/origami/constants.json:profiles`),
  let p = median(C−M); m = median(M−D) − (ext_after − native_post −
  ext_before). For each MN pair compute **u = (p512+p1024)/2** and
  **v = 2m512−m1024**. Fit u to `F + R (4g+2)MN` by nonnegative least
  squares with intercept (incremental launch/fixed service + reduction
  read and final write). Fit v to `W (4g−2)MN` through zero by nonnegative
  least squares (excess main over already priced partial stores, net
  of displaced BF16 output). Equal weight per complete probe pair.
  The extrapolation removes a linear K error, not nonlinear scheduling
  effects. Neither slope is a physical HBM measurement. F also contains
  fixed helper execution; it cannot identify pure host-launch time.
* Require ≥4 complete MN pairs spanning both bodies and g values and
  ≥2 distinct byte levels. Publish all exclusions. Otherwise leave the
  term disabled on that architecture. For a supported edited endpoint
  replace **only** native_post with `F + R (4g+2)MN + W (4g−2)MN`;
  charge nothing new on the direct endpoint. Publish the fitted constants
  and obtain steering approval. No parameter adjustment or arm choice
  after looking at test data.

### Integrity and inference

Untimed gates first. B1/B4 exact product, repeated rows and columns,
poison, UID, bound index, argument, workspace and topology checks on each
actual problem; one extra partial gate on probes. No timing of failures.
Register probe predictions before timing it. Freeze stock, ext (`all`),
ext+cost and zero on the common priced test set after constants, **before**
any test timing. Stock retains the `dp_gsu_unmodeled` diagnostic. Refuse
missing prices, never impute zero. Use explicit dated approvals, detached
remote exchanges, per-attempt UTC brackets on both independent clocks,
locked one-problem batches, idle checks, observed not controlled clocks.
No repeat after launch or replacement. Report attrition and keep all
valid complete pairs including noisy cases. No outlier trimming.

Test: same fixed-buffer event protocol as B1, **eight** alternating
ABBA/BAAB blocks (4 warm, 48 hot). `tools/splitx/score.py:paired` defines
change, SD and mirror floor. Signed change in percent; error = absolute
log ratio of predicted to observed latency ratios. Also report signed
residuals and errors in absolute size separately (R52 #41). Strictly
above one / two floors resolves direction / size; conditional sign
accuracy (ties miss), within one floor of **signed** change and separately
absolute size. Spearman midranks; constant ranks undefined. Medians
within UID then across UIDs, plus problems, including strata and
missingness. Indicator rates average within UID before conditioning.
Paired percentile 95% bootstrap CIs on sorted units (10,000 resamples,
NumPy default RNG seed 6106; cluster by UID, retain whole problem sets).
Confirm only if the upper CI endpoint for the transfer gfx942 UID
**ext+cost minus zero** difference of median absolute log errors is <0.
Report ext+cost minus ext too: beating zero need not mean the term helps.
Secondary contrasts cannot rescue a negative primary result.
