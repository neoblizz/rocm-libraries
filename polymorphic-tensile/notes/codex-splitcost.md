# Does pricing split service help on unseen incumbent kernels?

**Result (C17–18): not established on MI300X.** The new cost reduced
the median error, but its paired interval against zero crosses zero.
It still systematically predicts too much benefit. Do not use this
edge weight to turn on a split. The gfx1201 result is descriptive.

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

## C3. Acquisition driver and host-only amendment [CPU, before gates]

**Request:** approve `gate` on this driver commit for both untimed
`probe-gate` and `test-gate` (or approve the two names separately).
No timing authorization implied. `tools/splitcost/prepare.py:permit`
reads the exact approval and following `issued <UTC>` line, verifies the
published code, and binds the files to a per-stage permit. Push that
permit before using `splitcost.collect`. Require separate approvals on
the frozen `probe` and `test` (`freeze`) inputs, with constants approved
before the latter. Check both the workstation and compute clock orders
independently (`tools/splitcost/protocol.py:clocks`); in particular an
offset of nearly a minute is not a reason to backdate a remote permit.

**Build check.** C2's cross-built gfx942 host needs GLIBC 2.38; the
bare MI300X runtime has 2.35. Rebuilt *host only* there from the same
source using C1's `bench/remote/fe2_build.sh` with 4 jobs,
`-DHIPBLASLT_ENABLE_DEVICE=OFF`, target `hipblaslt`, and the gfx942
compile line of `tools/splitcost/build.sh`. No library code, GPU images,
probe source, eligibility or choices changed. `graph/splitcost/runtime.json`
pins the replacement libraries, executable, original local build and
generated C++ digest. `tools/splitcost/prepare.py:runtime` checks the
candidate export changed only in its build hash. Ledger 5 still clean;
also re-ran `d9871fcac46:tools/steer6/exposure_ledger.py:admit` on
`CANDIDATES-runtime-gfx942.json` and `CANDIDATES-gfx1201.json` with
its pinned ledger hash `918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc`:
122 and 94, no violations, warnings or undeclared soft keys.

**Evidence rules.** `tools/splitcost/collect.py:acquire,run` uses
`orchestration/gpu-lock.sh` per case plus B's idle and device checks,
and saves exclusive paired receipts. Use `tools/splitx/clock.py:exchange`
over detached batch transport and one GPU per scheduled job. Busy
before launch can resume; completed or interfered dispatches cannot
repeat. `tools/splitcost/audit.py:replay` and `trace.py:verify,timed`
require a complete ordered run, rebuilding both arms including NN lda,
partial references and end counts. A failed support check or detected
interference is a refusal, not a label. Unexpected failures stop for
review; don't silently drop records. `PYTHONPATH=tools python3 -B -m
pytest -q tools/splitcost` passes 18 CPU tests (including malformed,
truncated and missing evidence). No device observations yet.

**R3 #6.** Publish both planned and admitted byte support and leverage
after fit. Do not trim any case or change the primary endpoint based on
extrapolation. R3 #1–3 verified the registered separation; #7 concerns
the other study, not the parser here.

## C4. T0 addendum [no launches yet]

**Approval and separation.** T0 grants `probe` and `panel` on C2 at
2026-12-17 12:16:03 UTC, **untimed only**, both arches. This supersedes
the proposed step names in C3. `tools/splitcost/protocol.py:validate_permit`
binds each gate to the approved design and independently to the published
driver. Timed permits require the `acquisition` or `freeze` approval on
the actual forecast pin, separately from these design approvals. Keep
permits per architecture, local first, driver inputs hashed. Before each
permit `tools/splitcost/screen.py:screen` reproduces `graph/splitcost/screen.json`:
ledger 6 clean; U2 peer crosswalk includes aliases on both sides, index
only on the same release; 0 hits (8 + 32 + 6 FP16 rows). The host-only
build manifest and C2 design hash remain separate.

**Inference locked before probes.** T0 H1 as C2; H2 (ext+cost minus
ext, same estimand and paired draws) confirmatory only after H1. Publish
signed log bias and the requested descriptive cuts. `extrapolated` means
outside the admitted pair min–max on **any** of dense, post, or excess
main bytes on that arch. This flag never selects or excludes a row.
Give F/R/W percentile intervals conditional on the two fixed bodies and
grids: 10,000 draws resampling the six complete mirrored blocks per
probe independently with replacement, preserving roles within block,
seed 6106 per arch. Show leave-one-body-out predictions, not a population
CI from two bodies. Add T0's optional **descriptive only** comparator:
same F/R, replace W's term by a nonnegative through-zero slope fitted
to v using `ceil(gT/S) - ceil(T/S)` as the regressor, zero contribution
if no round change (null comparator if all probe differences zero).
No change in g, data collection, test cases, four registered arms,
primary or licensing of the graph weight. No tests priced before the
constants approval, no enabled term on the exposed P/L controls before
freeze. R3 #6: also give unconstrained design leverage.

## C5. C2 probe gates and T1 supplement S1 [no timing]

**Steering request:** `APPROVED supplement <this full commit>` and
`issued <UTC>` for the 12 new **untimed** gates. Keep the original
24; no timing or fit on any case yet. S1 is additive, not a replacement
or a second look at outcomes. Freeze the union before acquisition,
request gfx1201 first. Reproduce with `PYTHONPATH=tools python3 -B -m
splitcost.supplement` (`tools/splitcost/supplement.py:supplement,amendment`).
SHA-256 `0e1343c5e7be3e61fd487e9f4416cb24752939a2f3c12a6ed3cdc367b774aff8`
for `graph/splitcost/supplement.json`; `graph/edits/codex-splitcost-s1.json`.
Same full-tile and K-pair rules. Small = prepend to C2's alternating g
sequence. Large = integer cap in tiles, factor to minimize |M−N|.

| probe | small grid, g | large grid, g | large MN dimensions | large 4gMN bytes |
|---|---|---|---|---:|
| gfx942 211 | 2×2, 4 | 39×21, 2 | 4992×3360 | 134184960 |
| gfx942 35 | 2×2, 2 | 16×64, 2 | 4096×4096 | 134217728 |
| gfx1201 4156 | 2×2, 4 | — | — | — |
| gfx1201 4115 | **3×2**, 2 | — | — | — |

4115's 2×2 K512 shape `gfx1201|64|256|512|1` is a ledger 6 hit;
2×3 also collides. Use the smallest admissible full grid, not those
keys. Ledger 6 and U2 alias check clean on 130 + 98 distinct union
tuples. Apply C2/C4 including the null rule and all sensitivity checks
to the **complete** C2+S1 probe pairs. Record every refusal.

**Measured correctness only.** Gate permits `16df4231cf0`, driver
`ca23f0d1bdb`. `graph/splitcost/probe-gate-raw.json` and
`probe-gate.json:passed` (`tools/splitcost/audit.py:audit`) show 12/12
bare and 12/12 local passes, both axes, exact products, poison, both
partial images and identity. HIP runtime/driver 70226015 on both, device
reports 2100000 and 2520000 kHz respectively (not assumed effective
clocks). Each local receipt has B's exact two-signal warning. Remote
pre/post clocks all positive, model stable. C2 test gates in progress.
R4 #8: exposed P units are ps not ns; neither enters the fit. R4 #9:
require the stricter approval and clock checks on replay and future
ingress. Preserve the already-issued C2 driver and all its receipts.

## C6. T2 and R4 #9 [before S1 or timing]

T1's corrected issue time is 04:20:30 PST. T2 granted **untimed**
`supplement` on `f15c794dc0a`, issued 12:23:27 UTC. Eight additional
MI300X and four gfx1201 gates. `tools/splitcost/protocol.py:stage_frame,gates`
combines C2 with S1 only for probe timing, checking disjoint complete
admissions. The existing test population is unchanged. Re-run S1's
full exclusion check on permit creation. For each timed arch bind a
pre-approval request manifest naming the exact forecast SHA-256; after
approval issue a separate dated permit and push before launching.

`tools/splitcost/protocol.py:approval,validate_permit,validate_pair`
now requires exact T0 lines, rederives both digests, positive sampled
clocks and model continuity. `audit.py:authorization` checks publication
order; replay old gate launches against their original pinned source
blobs with the stricter reader. C2's 24/24 probe receipts replay
unchanged, SHA-256 `14b726a92c49cd657a6a9716f6ef4125cb2446fb3538eac5609264b85bc9e74b`.
`tools/splitcost/test_splitcost_protocol.py` passes 23 checks including the
R4 #9 attempts. No clock locks implied. Busy preflight attempts carry no
launch and are separately archived; never repeat a launch.

## C7. All probes admitted and native backend ready [untimed]

**Measured correctness.** T2 supplement gates (`graph/splitcost/s1-gate-raw.json`,
`s1-gate.json:passed`) add 4/4 local with the same warning and 8/8 bare,
including both large levels. Same C5 checks. Replay `PYTHONPATH=tools
python3 -B -m splitcost.audit s1-gate fc46ed19498239adbd8ac2b0403be4c1d5fb9019
--at <C7 commit>`. No partial-pair fitting. R5 confirmed #9 fixed; gate
replay does not require a local installation or private release files.

**Price implementation.** `tools/splitcost/service.hpp:estimate_with_split_cost`
wraps the pinned `estimate_with_mechanisms`. Absent rates return its
result untouched. When enabled, require the arch, USO1, types, warm
grid and GA2 split contract. Direct returns unmodified. On GSU2/4,
`native_post_cycles` calls the backend's own parallel reduction
function with the resolved strategy and parts. These are the only
schedule-mutated inputs it reads (`371a329f7b6:shared/origami/src/origami/`
`gemm_extensions.cpp:schedule`, `gemm.cpp:compute_parallel_reduction_latency`;
the other context inputs are `d_bytes` and `n_cu`). Replace that charge
once, not the main stores. Invalid service prices fail closed.
`tools/splitcost/model.py:endpoint,price` checks isolated stock, disabled
and ext, graph closure, packet hashes, cache convention and D2 bytes.
Probe prior: **D** = ext before, **C** = ext after, **M** = C minus
native_post. No fitted rates. Fixed model clocks 2100 and 2970 cycles/µs
for gfx942 and gfx1201 (`graph/origami/constants.json:profiles`).

**Transport log.** The first 20 bare C2 test-gate cases returned
complete paired receipts. A private, detached shell wrapper exited 2
after them (its file was updated during use); retrieved and revalidated
all 20 with `tools/splitcost/collect.py:receipts` and `trace.py:verify`
before continuing only unseen cases. No wrapper exit is accepted as a
substitute for full raw records. Original C2 gates use an isolated
archive at `16df4231cf0`. The scheduled test batch remains separate.

## C8. Pre-probe freeze [predictions only]

**Steering request: `APPROVED acquisition <C8 full SHA>` then
`issued <UTC>` for gfx1201 only** (16 C2+S1 cases). `graph/splitcost/`
`probe-gfx1201-request.json` is the pre-approval scope; the dated
permit will include the issuing decision and be published separately.
MI300X's 20 cases are also frozen; request them separately after this
decision. No time or fit yet. Replay with the stock and native builds
from C0, from `polymorphic-tensile/`:

```sh
root=$HOME/pt-data/codex-splitcost
export PYTHONPATH=tools:$root/ext/py
python3 -B -m splitcost.forecast probe 23f456c7f13971ff2dc128baed3154ea8cd5b211 --request gfx1201
```

`tools/splitcost/forecast.py:document,projection` reproduces the 36
predictions (0 refusals), `graph/splitcost/probe-freeze.json` SHA-256
`3339f3a78c8388534c67345d47d36e81cfbeeea1d49359394e04c44ff4b68929`
and `graph/edits/codex-splitcost-probe-freeze.json`. D/M/C in forecast
µs (`forecasts.*.predicted_us`, reference clocks, not device readings):

| arch | D | M | C |
|---|---:|---:|---:|
| gfx1201 | 8.307–74.313 | 6.138–80.722 | 7.410–93.447 |
| gfx942 | 16.542–84.366 | 8.707–87.279 | 10.903–112.354 |

After explicit approval and permit publication only: stage the permit
and its exact sources and inputs from Git; `PYTHONPATH=tools python3 -B
-m splitcost.collect probe LANE --permit-sha DIGEST --limit N` with
`local` or `bare`. Short batches with lock and idle guards per problem.
Remote via detached `nohup setsid` transport, separate private stdout,
stderr and exit file, `splitx.clock` wrapping batch SSH, one process per
case and per-attempt paired brackets. No counters. No probe re-use in
test; no fit until all 36 probes accounted for. Scheduled gates queued
independently for the test.

## C9. Disabled controls and remote scope [no timing]

**Steering request:** after local C8 (`0da9213644b1d0dc4ad06d936e0edbddf0c687e2`),
approve `acquisition` on C9 for **MI300X only**, 20 already frozen
cases. Same D/M/C bytes, separate `probe-gfx942-request.json` scope.
`tools/splitcost/controls.py:controls` interposes the native wrapper
with its rate argument **absent** on the actual `tools/splitx/replay.py:replay`
and `tools/splitx/forecast.py:price` paths. It compares the recorded
forecast objects including diagnostics byte for byte with the archived
version (not the wrapper alone). `graph/splitcost/disabled.json`:
STRUCT 16/16 (256 calls), B8 50/50 (300), B11 54/54 (324; includes
the original 50). Same STRUCT SHA-256 as C0. Reproduce with C8's paths
and `python3 -B -m splitcost.controls`. Neither new price nor outcome
on B. The comparator is also off. This is a regression check, not
validation of an enabled service weight.

**Gate progress.** Bare C2 test attempts all returned; scheduled batch
queued, one outstanding allocation at a time, not a reason to duplicate,
retune or discard those cases. Two local test gates detected post-launch
interference as of this checkpoint; retain refusals and never retime
or replace. Additional multi-sample quiet check before local batches.

## C10. Probe receipt archive [before fit]

**Measured.** `graph/splitcost/probe-raw.json` and `probe.json:passed`
include every C8 forecast: 16/16 gfx1201 (the same permitted warning),
20/20 bare MI300X. Six complete mirrored D/M/C blocks each, no refusal,
busy preflight or repeated dispatch. No test time label. C8 command and
detached transport, local 4/6/6 cases, bare 10/10, one lock per problem.
Device, driver and clock context as C5. Workstation UTC on 2026-12-17:

| scope | decision | permit committed at | paired bracket range |
|---|---|---|---|
| local T3 C8 | 12:29:11 | `cc190899476` | 12:30:12.083577–12:32:22.852648 |
| bare T4 C9 | 12:30:48 | `9bde59ab650` | 12:31:57.127141–12:33:14.266472 |

**T5, R6–7 #12.** `tools/splitcost/validate.py:forecast_set,check` now
checks partition, components, prices, identity, packets and path in
`protocol.py:validate_permit,selection`; validate T3/T4 retrospectively
using the original source pins and also at the next permit. The C8/C9
acquisitions did **not** run a repinned driver. The independent semantic
pass at the workstation came after the first local batches and before
the remote launch. All checks passed before fit. `audit.py:audit` replay:

```sh
permits=cc190899476d3998bf18e0274e5296c36940ab07,9bde59ab6509e29bc3fb4e5facabdd97ab30f867
PYTHONPATH=tools python3 -B -m splitcost.audit probe "$permits" --at <C10>
```

**T3 #4 and R6 #13.** After the 36 cases were accounted for, ran
`tools/splitcost/identity.py:identity` (C8 paths) on every registered
endpoint. The term-off cycle and diagnostic objects match ext byte for
byte on **374/374**, including 14 identical `DBL_MAX` refusals. Seven
gfx942 tests (all strata on indices 75 and 177, plus 75 exact) have no
price; do not turn those into ties. `graph/splitcost/identity.json`
publishes only the digests and refusal IDs. This extends C4's embargo
exception only for T3's term-off check, not active test forecasts.
Independent R6 replay (`notes/codex-review-7.md:R6 #13` on the reviewer
branch) reproduced 36/36 **forecast records**, not native build artifact
hashes. Historical hashes remain unchanged. No numerical tolerance or
claim of byte-identical toolchains.

**Steering alert.** Scheduled job **started** at 12:32:43 UTC (scheduler
clock), failed before any gate `begin` at 12:32:45. The unchanged
`tools/splitx/collect.py:device` would not attest a single assigned GPU.
`graph/splitcost/scheduled-stop.json` contains the sanitized accounting
and error digests; zero attempt files, zero device calls. The T4 pending
job rule doesn't directly cover a failed allocation. Request a single
fresh scheduled allocation with the identical device guard and 04:55
PST cutoff, then bare for any still unseen gates on failure or timeout.
No bypass. Local postflight interference was **unknown**: the combined
guard fired while the driver held the lock (4105 bridge2, 4072 long4),
not evidence identifying any particular process or lock violation.

## C11. Price the split service [calibration only]

**Request `APPROVED constants <this full SHA>` with `issued <UTC>`.**
`graph/splitcost/constants.json` SHA-256
`820e374f7307418b2faf398c4ec3ef4c2ee22b25e90acf4fa4df98ecd1b5612f`;
`graph/edits/codex-splitcost-probe.json` records the measured and
predicted edit per probe problem. C10 timing archive only. Reproduce
with `PYTHONPATH=tools python3 -B -m splitcost.fit 5386f4c5dcadb2666bfdf70ff81ad36bcdd03a67`.
The C2 code path is `tools/splitcost/fit.py:summarize,targets,line,through_zero,fit`.
No timing refusals or incomplete pairs: 10/10 MI300X, 8/8 local, two
different main texts and both g values in each fit. No label from any
other panel. All numbers below are descriptive, **not** H1/H2 evidence.

### Where did the prior miss? [measurements vs frozen predictions]

Each entry is median signed error / median absolute error. First five
columns in µs. D, M, C use the median of six block means; post uses the
median paired C−M. Last two use 100 × (median paired C/D − 1), in pp.
Stock lacks the separate main-only split experiment; no imputed M.
See `constants.json:arches.*.prior_prediction_minus_observed,probe_cases`.

| arch | D stock=ext | M ext | C stock | C ext | post ext | Δ stock | Δ ext |
|---|---:|---:|---:|---:|---:|---:|---:|
| gfx942 | +6.20 / 7.15 | +0.30 / 3.90 | −7.91 / 16.45 | −7.74 / 7.74 | −7.58 / 7.58 | −60.16 / 60.16 | −47.75 / 47.75 |
| gfx1201 | −0.87 / 2.97 | +0.24 / 1.56 | −5.76 / 5.76 | −3.75 / 3.88 | −5.50 / 5.50 | −30.38 / 30.72 | −19.66 / 19.66 |

The model is also wrong on **D**. A replacement of the split charge
alone cannot fix that. Median D/M/C mirror spreads were 1.64/1.58/1.07
pp and 0.80/1.24/1.34 pp respectively. Host submission was not longer
than its device window in any slot, but reached 0.999× on MI300X;
host pacing is not ruled out. No trimming or clock normalization.

### Probe estimate and sensitivity

F in reference cycles, R and W in cycles per byte; brackets are C4's
conditional 95% percentiles (draws in C2 then S1 registration order,
independent by K, jointly within mirrored block). Per-pair inputs,
predictions, residuals and both leverages in `constants.json:arches.*.pairs`.

| target | F | R × 10⁶ | W × 10⁶ | descriptive cycles/extra round |
|---|---:|---:|---:|---:|
| gfx942 | 8212 [7822,8767] | 534.91 [521.17,550.77] | 197.12 [158.63,273.35] | 8732 [7003,11140] |
| gfx1201 | 13167 [12153,15935] | 2071.74 [1960.10,2124.84] | 0 [0,0] | 0 [0,0] |

The zero W and rounds estimates are constrained boundary solutions,
not evidence the operations are free. Peak post/main leverage .412/.356
(MI300X, large sizes), .550/.395 (local, 4156 level 2). Per-fold
median absolute error in reference cycles (`fit.py:held_body`, predict
u and v on the *other* body using the training body's rates only):

| held index | native post → F+R | zero excess → W |
|---|---:|---:|
| 35 | 10402 → 2860 | 6350 → 2424 |
| 211 | 18186 → 500 | 3530 → 2209 |
| 4156 | 25611 → 7859 | 16928 → 16928 |
| 4115 | 12865 → 2985 | 8944 → 8944 |

**Layout scope (T3).** MI300X includes both TN (211) and NN (35).
Only these two A layouts, B normal, BF16, the registered GA2/USO1
path. Share a rate across the two because identical g, M and N imply
the same dense output layout and helper payload regardless of A;
the backend still prices input traversal separately. That is a transfer
hypothesis for W (main-store timing can couple to A), not a claim
that input layout is irrelevant. The leave-body test also changes
layout, so it cannot isolate layout from kernel. Local TN only. No
cross-device rate, epilogue, cache-state or architecture extrapolation.

### Byte support before panel attrition [not a selector]

`constants.json:arches.*.coverage` via `fit.py:coverage`. C2 alone
missed 30/81 and 44/60 on post. C2 + S1, **transfer**, logical bytes:

| arch | predictor | admitted min–max | test min–max | below / above |
|---|---|---:|---:|---:|
| gfx942 | 4gMN | 524288–134217728 | 245760–132644864 | 4 / 0 |
| gfx942 | (4g+2)MN | 655360–167772160 | 307200–165806080 | 4 / 0 |
| gfx942 | (4g−2)MN | 393216–100663296 | 184320–105512960 | 3 / 3 |
| gfx1201 | 4gMN | 196608–26460160 | 57344–9437184 | 9 / 0 |
| gfx1201 | (4g+2)MN | 245760–33075200 | 71680–11796480 | 9 / 0 |
| gfx1201 | (4g−2)MN | 147456–19845120 | 43008–7077888 | 9 / 0 |

Union flag: 7/81 and 9/60 including three primary long4 above the
main ceiling. No exact companion outside (0/3, 0/7). Keep flagged
cases in the primary score and report the subset. R8 #14: H1 is vs
zero, only sequential H2 can support added value vs ext. Neither is
a deployment or parity claim. T5: deliver a scoped opt-in implementation
if H1 holds; no patch claim on failure.

## C12. T6 lane amendment [before the remainder or any test timing]

T6 approved C11's **unchanged** constants at 12:38:31 UTC and directed
**no scheduler retry**. `graph/splitcost/scheduled-stop.json` records
the pre-begin guard stop, not a gate refusal or GPU observation. C2
`test-gate-raw.json` and `test-gate.json` in that directory account for
the 111 previously started cases: 44/44 bare and 65/67 local passed;
two local post-dispatch interferences refused (C10), four busy
preflights deferred. No attempt on any scheduled case. None of the 111
will be gated again. `tools/splitcost/placement.py:amend` checks the
empty scheduled directory and exact started IDs at registration.
`graph/splitcost/placement.json` SHA-256
`1a8212192b897698ec058ce5e506e5bd913462095ae4d7282c3edf8abdd2fb4e`
lists the 40 unseen IDs and checksums before/after changing **only**
the lane. This is C2's remaining 13 of each stratum and one exact
companion. `protocol.py:stage_frame` reconstructs the two disjoint gate
sets and the full test. Use T0's panel approval and the T6 placement,
a new `moved-gate` permit, same device checks, lock per case, short
detached bare batches. Timing will be local gfx1201 and bare MI300X
only, same runtime and lane as the respective probe, **not** a Slurm
replication. Await separate freeze approval. T6 host-pacing sensitivity
will be reported independently of C11, not used to forecast tests.

**Publication check.** `placement.json:workstation_receipts` via
`placement.py:publication`: local remote-tracking reflog `update by push`
for T4 permit `9bde59ab650` at **12:31:55 UTC**, after the 12:31:52
commit and before first opening exchange at **12:31:57.127141**.
This is a workstation-side acknowledgment of a successful push (one
second resolution), not a server timestamp. T3 similarly 12:30:02
vs 12:30:12.083577. `tools/splitcost/replay.py:numerical` reproduces
`probe-numerical.json` for C8: 36/36 objects, graph projection and
refusals exactly; toolchain artifact equality is a separate diagnostic.

## C13. Before test forecasts

**T7 supersedes C12's sensitivity plan.** No second fit or pruning.
Review-7 R9 independently verified C10 → C11 (1,296 slots, rates,
conditional CIs and both held-body folds). Matching host submission to
its own event slot (`tools/splitcost/fit.py:summarize`, `trace.py:ORDER`,
`graph/splitcost/probe.json:passed`) gives these ratios:

| arch | slots | median | p99 | maximum | ≥0.9 |
|---|---:|---:|---:|---:|---:|
| gfx942 | 720 | .17214 | .80367 | .99853 | 2 |
| gfx1201 | 576 | .06297 | .19861 | .29138 | 0 |

F is **fixed cost per split, including submission-path effects**.
Local W=0 is a boundary solution, not free stores. Keep the exact
graph input hash; R9 #17 requires replay at the registration archive
if graph provenance changes later.

**CPU, no outcomes.** `tools/splitcost/statistics.py:score,contrasts`
implements the C2/C4 estimands before test pricing: same sorted UID
draws in both units, repeat every member of the cluster, aggregate
per-row error before the UID median. Conditional accuracy is the ratio
of the mean joint and eligibility indicators, not the mean of selected
UID accuracies. Give the number of defined draws for rank and
conditional metrics; no numeric rank on a constant series. Tests compare
weighted medians and midranks to literal cluster replication and check
both floor boundaries and sequential inference (`test_splitcost_statistics.py`).
`tools/splitcost/validate.py:forecast_set,test_support` now rederives
test support, features, lane, price replacement, comparator and primary
scope at both permit and ingress.

**Measured correctness, no test timing.** Four detached batches of ten
after permit `9c6717b57ec`: 40/40 bare passes, no retry. Replay
`PYTHONPATH=tools python3 -B -m splitcost.audit moved-gate
9c6717b57eccdd408f89264a260a73e3bb3093a1 --at <C13>`.
`graph/splitcost/moved-gate-raw.json`, `moved-gate.json:passed` and
`test-gate.json:passed,refused` together cover all 151 C2 cases once:
84/84 MI300X plus 65/67 local passes. Same device reports and HIP
versions as C5. Two C12 refusals final. 41/41 CPU checks pass.

## C14. Test freeze [no test label]

**Request `APPROVED freeze <C14 full SHA>` then `issued <UTC>` for
both manifests**, local gfx1201 (65) first and bare MI300X (77) in
parallel. Each `graph/splitcost/test-<arch>-request.json` binds
`test-freeze.json` SHA-256
`46235eeeb8f917a582b78918ec0b6572104c0cc25e252bb0cf2130dcb9c95248`.
Separate permits after approval, re-admit and publish both before any
launch. Same lane and runtime as probes (C5/C10). C8 detached and
locked protocol, `splitcost.collect test`, short batches, one process
and two clock brackets per case, no counters or scheduler retry. No
timing outside the common priced set; no rerun after launch.

**Predictions.** Reproduced twice via `tools/splitcost/forecast.py:document`
and `model.py:price` using C11 exactly. From `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools:$HOME/pt-data/codex-splitcost/ext/py
python3 -B -m splitcost.forecast test a9e111b0129bdfe3e5bc3f5d50e3c4a1796031da \
  --constants b04e7717bee83b9e641a08ae41ea64ae15e22614 --request gfx1201 --request gfx942
```

`graph/edits/codex-splitcost-test-freeze.json:rows` has all 151
assigned edits, including C13 interference refusals and **7 stock
refusals** (C10, not ties). Stock reports `dp_gsu_unmodeled` and has
the same median as zero on the priced strata. Δ = latency %, negative
faster. Medians among priced problems, not observed effects:

| arch | stratum | priced | extrapolated | stock / zero | ext | ext+cost | cost predicts faster | ext+round |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| gfx942 | long4 | 25 | 4 | 0 | −44.29 | −39.87 | 25 | −40.41 |
| gfx942 | near2 | 25 | 0 | 0 | +24.43 | +42.45 | 1 | +42.57 |
| gfx942 | bridge2 | 25 | 3 | 0 | −45.10 | −41.59 | 25 | −42.49 |
| gfx942 | exact | 2 | 0 | 0 | +69.70 | +120.19 | 0 | +145.10 |
| gfx1201 | long4 | 19 | 2 | 0 | −62.18 | −51.42 | 19 | −51.42 |
| gfx1201 | near2 | 20 | 1 | 0 | −5.19 | +6.98 | 7 | +6.98 |
| gfx1201 | bridge2 | 19 | 6 | 0 | −44.69 | −39.20 | 17 | −39.20 |
| gfx1201 | exact | 7 | 0 | 0 | +6.04 | +9.13 | 1 | +9.13 |

The split service reduces the forecast underfill win, but **every**
primary long4 prediction still says faster. Test as registered, even
if the sign is wrong. C2/C4: H1 = cost−zero on gfx942 transfer UIDs,
H2 = cost−ext only if H1 passes. Use the paired difference of median
absolute log errors, 95% upper endpoint strictly negative. No other
contrast can rescue either claim. `ext+round` descriptive only. R9/T7
conditions and the untrimmed host/event distribution are in C13.

## C15. Timing authorizations and scorer [acquisition in progress]

**T8 and R10.** `APPROVED freeze` on
`b34ec47cc06df57bcfaf2dd76e9a6d07fd76a592` issued 12:46:03 UTC.
Both `graph/splitcost/test-<arch>-permit.json` files at `8134bd85bca`
bind this scope (65 local and 77 bare GPU 0) to the driver and both
design decisions. Committed 12:46:54, workstation push acknowledgment
12:46:57 UTC (same reflog check as C12). `splitcost.prepare test`
reran ledger 6, S1, the peer screen and C13 joins for each manifest.
`tools/splitcost/replay.py:numerical` reproduced 142/142 forecasts, 9
refusals and the complete graph projection (`test-numerical.json`).
Review-7 R10 independently reproduced them with different build metadata.
Stock Δ is exactly zero on all 142; H1 thus also compares against stock
on these cases. No time for any of the nine.

**Protocol.** C14 acquisition commands, local batches ≤6 with additional
quiet preflight and bare batches ≤10. `tools/splitcost/score.py:document`
requires a published archive after the permits and reconstructs all
timed transcripts via `audit.py:audit` before the C13 paired estimator.
`score.py:join,architecture,measured_edit` keeps all assignments, binds
the model and archive, reports both support subsets and separates exact
from transfer. Lanes are nested within arch (one lane each); not an
independent lane effect. `test_splitcost_score.py` exercises synthetic records only
for the timing join, checks partial blocks and duplicate/reassigned
decisions, and verifies the C13 probe diagnostic. 47 CPU tests pass.
No test panel scoring until both lanes finish and raw data are pushed.

**Pre-outcome review.** Review-7 R11 confirmed T8 permits and chronology;
R12 checked C13 independently on 22 fixture populations and a 71-row
cluster stress test. R11–12 #20–21 concern the separate USO study;
no channel multiplier enters this service price. `tools/splitcost/report.py:report`
will render the published tables, checking the score digest against the
graph edit. Default joint pytest collection initially collided on the
module name `test_protocol` with splitx. Prefixed that and two other
nonunique test basenames with `splitcost` (no test removals). From
`polymorphic-tensile/`, `PYTHONPATH=tools python3 -B -m pytest -q
tools/splitcost tools/splitx` now passes 155/155 with default imports.

## C16. Held-out receipt archive [before scoring]

**Measured.** `graph/splitcost/test-raw.json` SHA-256
`10a662215f2044d9091816aca154173d1cc18e445552a9615e2e8c6081fcb0e9`;
`test.json:passed,refused` via `tools/splitcost/audit.py:audit,replay`.
143 attempts, one local preflight busy (no launch, later admitted),
**142 launches** in the sense of timed case processes, 141 valid
observations. The local 4134 near2 case (`gfx1201-e94cc3af9ceef4f5`)
failed postflight for interference of unknown class. Keep as a refusal,
never score its output and do not repeat it. No other timing attrition.
64 local passes with the C5 warning; all 77 bare cases passed. Both
arms matched the C13 gates including device, runtime, packets, source
and index. Eight complete alternating mirrored blocks per scored case.
No trimming. No time for any pre-freeze refusal. No further GPU work.

2026-12-17 UTC outer brackets (separate clocks, never rebase a grant
on device time; `test-raw.json:*.end.clock_brackets`):

| Lane | First workstation start | Last workstation end | First / last device sample |
|---|---|---|---|
| local | 12:47:04.890351 | 12:53:50.740667 | same |
| bare | 12:47:06.162372 | 12:53:26.825321 | 12:46:14.436156 / 12:52:34.793584 |

Both start after the 12:46:57 permit push acknowledgment. Bare preflight
samples all read SCLK 132 MHz, MCLK 900 MHz; idle readings, **not**
in-kernel clocks. Reference clocks are C7's. Replay before scoring:

```sh
PYTHONPATH=tools python3 -B -m splitcost.audit test 8134bd85bca2a63136179d46ccb8aa09be794ede --at <C16>
```

## C17. Held-out verdict: insufficient evidence against zero

**Do not enable the split price.** On MI300X the new term reduced the
point estimate of error, but did **not** establish a gain over zero.
`graph/splitcost/scores.json:hypotheses,arches.gfx942.groups.transfer.uid`
reports the registered median absolute log errors over 25 incumbent
UIDs: stock = zero .308, ext .322, ext+cost .263. H1 cost minus zero
**−.04523 [−.13872, +.08204]**. The upper endpoint is positive. H2 cost
minus ext **−.05915 [−.10450, −.04229]** is therefore **descriptive
only**, not a confirmatory win. The price is still too optimistic. Sign
and rank are not magnitude: 66/73 resolved directions correct, Spearman
.948 per problem, but **1/73** within the measured floor on signed
change and **1/73** on absolute size. 71 of 75 forecasts are below the
observed change by more than a floor (`scores.json:rows`, gfx942 transfer,
`prices.ext+cost < observed - floor`).

**No, not every MI300X long4 speedup prediction came true.** Of 25
forecast faster, 22 had lower measured latency: 20 beyond the floor
and two unresolved. Three were **slower beyond the floor**. Median
prediction −39.87%, observed −19.31%. Even the correct sign is not enough:
the long4 median log loss .323 exceeded zero's .215. `bridge2` also
overpredicted the underfill benefit (−41.59% vs −22.30%); `near2`
underpredicted the cost (+42.45% vs +60.98%). These are different
problems, **not** a same-shape g=4 vs g=2 comparison. The 19 measured
local long4 cases were all faster beyond the floor. No cross-arch pooling
or promotion by the descriptive local result.

**Graph action.** `graph/edits/codex-splitcost-test.json:recovery,rows`
binds every assigned edit, predicted and measured latency change,
refusal where applicable, workspace, helper, receipt digests, support,
strata and hypotheses. Leave `candidate_price` null. The negative result
is about the **combined** graph weight on this transfer panel. It does
not disprove the additional launch, dense traffic or observed wins, and
does not establish a separate price for a component. T5: no product patch,
no library or selection change. T9 later requested an evidence-only
qualification of the existing pattern, not a new rule for selection.
The disabled-by-default research implementation remains replayable.

**Replay requested (T8/R12)** from the published raw archive. This
command reproduced the score and measured graph bytes twice:

```sh
PYTHONPATH=tools python3 -B -m splitcost.score b4ea5453b86f4b03cc5839043786142e71a8e685
```

### Post hoc diagnostic: relative endpoint error (T9, corrected by T10)

**Descriptive only, after the C17 verdict.** Median across the completed
transfers of `predicted µs / measured µs` for each arm. Divide that
endpoint's frozen cycles by C7's reference cycles/µs, then by the median
of its eight observed block means. Ratios above one mean estimated
latency is too high. `tools/splitcost/endpoints.py:document,summarize`
replays `graph/splitcost/endpoints.json:arches.*.transfer` from the
SHA-bound C11 constants, C14 forecast, C16 arm timings and C17 score.
No new predictions, rates, exclusions or evaluation endpoint. This is
**not** the median of paired within-block changes used to score C17.

| Arch | Stratum | n | Before: ext GSU1 | After: ext+cost |
|---|---|---:|---:|---:|
| gfx942 | long4 | 25 | 1.447 | 1.033 |
| gfx942 | bridge2 | 25 | 1.398 | 1.039 |
| gfx942 | near2 | 25 | 1.058 | 0.979 |
| gfx1201 | long4 | 19 | 1.433 | 1.230 |
| gfx1201 | bridge2 | 19 | 1.206 | 1.257 |
| gfx1201 | near2 | 19 | 1.219 | 1.181 |

**T10 interpretation:** relative to the split endpoint, the unsplit
underfilled base is overpriced by about 30-40%; which arm carries the
absolute error is not identified; the per-CU bandwidth idea is a hypothesis.
The common clock factor cancels in the per-case quotient
`(predicted D / measured D) / (predicted C / measured C)`. Its median
on MI300X is **1.380 long4, 1.308 bridge2 and 1.103 near2**. This is
not the quotient of the table's two marginal medians or a decomposition
of the paired loss. Source: `graph/splitcost/test-freeze.json:forecasts`
and `scores.json:rows.*.median_us`, checked by
`tools/splitcost/test_endpoints.py:test_clock_invariant_quotient`.
The same asymmetry is not consistent across local strata. T9 also
confirmed H1/H2 from the **paired summary** and accepted C17.

**R16 #27: median bias is not typical absolute accuracy.** Computing
`100 × median(|ratio − 1|)` on those same MI300X pairs gives:

| Cut | Direct abs. error | Split abs. error | Split within 4% | Split ratio p10–p90 |
|---|---:|---:|---:|---:|
| long4 | 44.68% | 9.98% | 6/25 | .887–1.385 |
| bridge2 | 39.75% | 9.12% | 6/25 | .915–1.425 |
| near2 | 9.85% | 6.85% | 8/25 | .814–1.299 |

Source: `graph/splitcost/test-freeze.json:forecasts.*.{before,after}.cycles`
and `scores.json:rows.*.median_us`, with linear percentiles and an
inclusive 4% threshold. A common clock factor cancels in a paired ratio,
not in these absolute errors. R16 #26 concerns an external summary
replay, not the raw checks here. The C17 scorer and review-7 R13–14
reconstructed `test.json` from `test-raw.json`; the diagnostic also
requires the exact raw digest and original C17 summary digests.

**Hypothesis, not a result:** Origami's per-CU bandwidth share may
underestimate the bandwidth available to a lightly populated grid.
Test that `GRID_FILL → TIME` mechanism prospectively on new data;
do not infer a new split charge from the relative baseline bias.

## C18. What the split edge does and does not predict

**Measured and derived, no refit.** C17 score SHA-256
`e1b4bf351f6554e001d0cb3345dae70843d12ae95319fbf52feba4a373ae1433`.
Review-7 R13 #22 (`bf2e2c3a198:polymorphic-tensile/notes/codex-review-7.md`)
independently computed the verdict from C16 before seeing C17. 4,512
accepted slots. R14 #22 (`e2464256dc9:polymorphic-tensile/notes/codex-review-7.md`)
verified both hypotheses, all groups, intervals and 151 edit rows
against that independent calculation at 1e−11 tolerance. The separate
archive replay reproduced both output files byte for byte. R13 #23
is a caveat on interpreting modeled rank
permutations as physical placement in the separate USO study; no rank
remap, channel-model inference or forecast change here.

Reproduce the next three tables with `PYTHONPATH=tools python3 -B -m
splitcost.report 2fd12d31f983ea421453aad768e7916ecc25f0d2`. Source:
`graph/splitcost/scores.json:arches.<arch>.groups.<cut>.<unit>`.
All intervals are C2/C4 paired 95% percentiles. Resample UIDs in
**both** views. UID gives each incumbent equal weight after within-UID
aggregation. Problem gives each observation equal weight. The primary
has three observations per complete UID. Three local UIDs have two,
the rest three. The two arms always refer to the same incumbent.

### Transfer contrasts: ext+cost minus comparator

Negative favors cost. Loss is median `|log(predicted latency ratio) −
log(observed latency ratio)|`. Subtract **after** taking the two medians.
In pp the two errors are median `|predicted Δ − observed Δ|` and median
`||predicted Δ| − |observed Δ||`, not interchangeable. The first row's
log loss vs zero is the sole H1. No second chance from any other cell.

| Arch | Unit | Log loss vs zero | Log loss vs ext | Signed-change error vs zero (pp) | Absolute-size error vs zero (pp) |
| --- | --- | --- | --- | --- | --- |
| gfx942 | uid (25) | -0.0452 [-0.1387, 0.0820] | -0.0591 [-0.1045, -0.0423] | -7.04 [-15.25, 1.91] | -9.26 [-17.42, 1.61] |
| gfx942 | problem (75) | -0.0773 [-0.1573, 0.0266] | -0.0845 [-0.1235, -0.0499] | -7.62 [-15.05, 0.32] | -9.87 [-16.56, -0.94] |
| gfx1201 | uid (20) | -0.1102 [-0.2279, -0.0440] | -0.0769 [-0.1200, -0.0469] | -13.34 [-22.81, -3.77] | -15.04 [-22.92, -5.39] |
| gfx1201 | problem (57) | -0.1052 [-0.2308, -0.0756] | -0.0768 [-0.1220, -0.0513] | -17.65 [-23.55, -8.60] | -18.01 [-24.11, -9.41] |

The MI300X problem-level absolute-size contrast excludes zero; its
signed-change counterpart does not. Neither changes H1. On the **UID**
view cost's signed pp bias is −20.67 [−22.45, −15.47], whereas its bias
in size alone is **+13.91** [+11.41, +21.14]. It is possible to forecast
too little latency *and* too large an effect: two of the three regimes
mostly get faster. Local UID log loss improves descriptively against both
comparators. This was not a second confirmatory population.

### Transfer by price

Stock equals zero on every priced case; its rank is undefined. Bias is
signed log error, prediction minus observation. Change / size are the two
pp errors above. Sign hit is conditional on `|Δ| > floor`, ties miss.
Within-floor rates are conditional on `|Δ| > 2 × floor`. C13's conditional
UID rates average joint and eligibility indicators before division.
Full intervals for the compact columns are under `models.<price>`.
`ext+round` remains descriptive; local W and the round slope are both
zero at the constraint, so the two local predictions coincide.

| Arch | Unit | Price | Log loss | Log bias | Spearman | Change / size error (pp) | Sign hit | Within floor: change / size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gfx942 | uid (25) | zero | 0.308 [0.222, 0.367] | 0.169 [0.053, 0.252] | — | 27.71 / 27.71 | 0.000 | 0.000 / 0.000 |
| gfx942 | uid (25) | ext | 0.322 [0.291, 0.374] | -0.322 [-0.374, -0.291] | 0.831 [0.573, 0.963] | 26.49 / 25.18 | 0.890 | 0.000 / 0.000 |
| gfx942 | uid (25) | ext+cost | 0.263 [0.197, 0.315] | -0.263 [-0.315, -0.197] | 0.835 [0.580, 0.964] | 20.67 / 18.45 | 0.904 | 0.014 / 0.014 |
| gfx942 | uid (25) | ext+round | 0.275 [0.207, 0.333] | -0.275 [-0.333, -0.207] | 0.828 [0.573, 0.957] | 19.60 / 19.07 | 0.945 | 0.014 / 0.014 |
| gfx942 | problem (75) | zero | 0.306 [0.234, 0.360] | 0.111 [0.000, 0.215] | — | 28.05 / 28.05 | 0.000 | 0.000 / 0.000 |
| gfx942 | problem (75) | ext | 0.313 [0.291, 0.355] | -0.313 [-0.355, -0.291] | 0.953 [0.923, 0.972] | 26.21 / 25.01 | 0.890 | 0.000 / 0.000 |
| gfx942 | problem (75) | ext+cost | 0.228 [0.179, 0.280] | -0.228 [-0.280, -0.179] | 0.948 [0.903, 0.973] | 20.43 / 18.18 | 0.904 | 0.014 / 0.014 |
| gfx942 | problem (75) | ext+round | 0.224 [0.180, 0.313] | -0.224 [-0.313, -0.180] | 0.947 [0.904, 0.973] | 19.07 / 17.72 | 0.945 | 0.014 / 0.014 |
| gfx1201 | uid (20) | zero | 0.278 [0.221, 0.366] | 0.276 [0.208, 0.366] | — | 26.43 / 26.43 | 0.000 | 0.000 / 0.000 |
| gfx1201 | uid (20) | ext | 0.244 [0.217, 0.258] | -0.227 [-0.250, -0.177] | 0.505 [0.087, 0.800] | 21.87 / 13.76 | 0.800 | 0.020 / 0.020 |
| gfx1201 | uid (20) | ext+cost | 0.168 [0.123, 0.198] | -0.064 [-0.132, -0.014] | 0.465 [0.025, 0.790] | 13.09 / 11.39 | 0.873 | 0.020 / 0.020 |
| gfx1201 | uid (20) | ext+round | 0.168 [0.123, 0.198] | -0.064 [-0.132, -0.014] | 0.465 [0.025, 0.790] | 13.09 / 11.39 | 0.873 | 0.020 / 0.020 |
| gfx1201 | problem (57) | zero | 0.271 [0.255, 0.383] | 0.266 [0.184, 0.383] | — | 28.05 / 28.05 | 0.000 | 0.000 / 0.000 |
| gfx1201 | problem (57) | ext | 0.242 [0.211, 0.273] | -0.222 [-0.254, -0.167] | 0.802 [0.663, 0.894] | 15.71 / 12.96 | 0.811 | 0.020 / 0.020 |
| gfx1201 | problem (57) | ext+cost | 0.165 [0.116, 0.192] | -0.087 [-0.131, -0.034] | 0.826 [0.713, 0.909] | 10.40 / 10.04 | 0.887 | 0.020 / 0.020 |
| gfx1201 | problem (57) | ext+round | 0.165 [0.116, 0.192] | -0.087 [-0.131, -0.034] | 0.826 [0.713, 0.909] | 10.40 / 10.04 | 0.887 | 0.020 / 0.020 |

On MI300X, 73/75 transfer cases resolved for both direction and size
(97.3%, CI 93.3–100 in both views). Local rates: 53/57 and 49/57
(93.0% [85.7–98.3], 86.0% [77.4–93.2]); UID-weighted 91.7% [83.3–98.3]
and 84.2% [75.0–92.5]. Of the resolved local cases, 47 signs were right
but only 1/49 changes and 1/49 sizes within floor. Median paired SD
and floor (`scores.json:rows`, transfer only): 0.84 / 1.08 pp on MI300X,
4.16 / 1.05 on gfx1201. Host/event peaks were .99992 and .38330. No
case cut based on these diagnostics. C13 gives probe host pacing.

### Transfer cuts and exact-key companions, ext+cost per problem

Each arch corresponds to exactly one timing lane: gfx942 bare, gfx1201
local. Cuts overlap; only `exact` is outside transfer. Counts beyond
one / two floors use absolute observed Δ. Faster counts are **forecast
negative / measured negative / measured negative beyond the floor**,
not all necessarily on the same rows. Predicted and measured columns
are separate medians on the **same completed rows**. This explains why
local near2 differs from C14: one timing interference, no repricing.

| Arch | Cut | Complete / assigned | Beyond 1 / 2 floors | Faster: price / raw / resolved | Predicted % | Observed % | Sign hit | Log loss vs zero |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gfx942 | transfer | 75 / 81 | 73 / 73 | 51 / 44 / 42 | -33.44 [-39.87, -20.52] | -10.47 [-19.31, -0.03] | 0.904 [0.814, 0.973] | -0.077 [-0.157, 0.027] |
| gfx942 | long4 | 25 / 27 | 23 / 23 | 25 / 22 / 20 | -39.87 [-53.53, -34.46] | -19.31 [-30.72, -6.53] | 0.870 [0.714, 1.000] | 0.108 [-0.002, 0.227] |
| gfx942 | near2 | 25 / 27 | 25 / 25 | 1 / 0 / 0 | 42.45 [36.03, 52.86] | 60.98 [45.63, 72.16] | 0.960 [0.880, 1.000] | -0.371 [-0.439, -0.301] |
| gfx942 | bridge2 | 25 / 27 | 25 / 25 | 25 / 22 / 22 | -41.59 [-43.18, -38.87] | -22.30 [-27.71, -19.09] | 0.880 [0.760, 1.000] | 0.016 [-0.080, 0.095] |
| gfx942 | inside | 68 / 74 | 66 / 66 | 44 / 37 / 35 | -35.50 [-40.70, -17.50] | -8.50 [-19.88, 4.49] | 0.894 [0.794, 0.971] | -0.099 [-0.174, -0.001] |
| gfx942 | extrapolated | 7 / 7 | 7 / 7 | 7 / 7 / 7 | -33.44 [-38.40, -26.98] | -13.07 [-24.63, -4.45] | 1.000 [1.000, 1.000] | 0.147 [-0.165, 0.318] |
| gfx942 | NN | 51 / 54 | 50 / 50 | 34 / 31 / 30 | -38.72 [-41.15, -28.13] | -11.75 [-19.31, -3.67] | 0.940 [0.843, 1.000] | 0.010 [-0.107, 0.083] |
| gfx942 | TN | 24 / 27 | 23 / 23 | 17 / 13 / 12 | -19.95 [-38.85, -13.08] | -2.21 [-26.54, 6.58] | 0.826 [0.619, 0.958] | -0.150 [-0.219, 0.006] |
| gfx942 | exact | 2 / 3 | 2 / 2 | 0 / 0 / 0 | 120.19 [69.03, 171.34] | 216.89 [116.91, 316.87] | 1.000 [1.000, 1.000] | -0.762 [-0.998, -0.525] |
| gfx1201 | transfer | 57 / 60 | 53 / 49 | 43 / 42 / 40 | -30.93 [-40.19, -13.69] | -23.37 [-31.83, -16.82] | 0.887 [0.800, 0.962] | -0.105 [-0.231, -0.076] |
| gfx1201 | long4 | 19 / 20 | 19 / 18 | 19 / 19 / 19 | -51.42 [-63.55, -40.43] | -42.28 [-51.58, -34.52] | 1.000 [1.000, 1.000] | -0.383 [-0.558, -0.243] |
| gfx1201 | near2 | 19 / 20 | 16 / 13 | 7 / 5 / 3 | 3.73 [-3.22, 27.92] | 7.59 [0.95, 20.43] | 0.750 [0.529, 0.941] | 0.057 [-0.073, 0.169] |
| gfx1201 | bridge2 | 19 / 20 | 18 / 18 | 17 / 18 / 18 | -39.20 [-43.10, -30.32] | -29.41 [-34.45, -20.23] | 0.889 [0.722, 1.000] | -0.217 [-0.343, 0.003] |
| gfx1201 | inside | 48 / 51 | 44 / 40 | 37 / 34 / 32 | -33.01 [-42.44, -10.77] | -24.08 [-32.24, -9.34] | 0.909 [0.826, 0.978] | -0.112 [-0.257, -0.031] |
| gfx1201 | extrapolated | 9 / 9 | 9 / 9 | 6 / 8 / 8 | -30.93 [-39.20, 1.52] | -23.34 [-34.45, -15.10] | 0.778 [0.500, 1.000] | -0.153 [-0.271, 0.036] |
| gfx1201 | TN | 57 / 60 | 53 / 49 | 43 / 42 / 40 | -30.93 [-40.19, -13.69] | -23.37 [-31.83, -16.82] | 0.887 [0.800, 0.962] | -0.105 [-0.231, -0.076] |
| gfx1201 | exact | 7 / 7 | 7 / 7 | 1 / 1 / 1 | 9.13 [3.95, 38.55] | 8.80 [2.52, 39.78] | 1.000 [1.000, 1.000] | -0.022 [-0.319, 0.038] |

The extrapolated cut retains all flagged transfers. On gfx942 every
one of those signs was right but the estimated contrast **favored zero**.
Conversely the inside-range problem interval narrowly excludes zero.
Neither subset was a filter. There were only two scored MI300X exact
keys, both much slower with the split, so this study cannot establish
what would happen across the full library of original-key picks.

### Long4 failures are not all noise

All five MI300X exceptions to a resolved win, from
`scores.json:rows` where `arch=gfx942`, `stratum=long4`,
`observed >= -floor`. The index is release-local, **not** a portable
kernel ID; use the UID, source and run keys in the graph for joins.

| Index | Layout | M × N × K | Cost % | Observed % | Floor pp | SD pp | Result |
|---|---|---|---:|---:|---:|---:|---|
| 74 | NN | 1152 × 1152 × 6144 | −24.26 | −3.67 | 4.07 | 1.64 | unresolved |
| 102 | TN | 256 × 224 × 6144 | −8.88 | +8.23 | 0.28 | 0.22 | slower |
| 242 | TN | 1440 × 1440 × 8192 | −17.28 | −0.03 | 0.81 | 0.43 | unresolved |
| 61 | NN | 2048 × 1920 × 8192 | −13.23 | +16.23 | 0.42 | 1.10 | slower |
| 95 | TN | 192 × 208 × 6144 | −8.89 | +6.58 | 0.06 | 0.42 | slower |

**Interpretation.** Underfill gives the graph a reason to add parallel
work. It does not guarantee a speedup. `near2` improved markedly in
log loss (.476 zero → .251 ext → .105 cost); neither `long4` (.215 →
.408 → .323) nor `bridge2` (.252 → .313 → .269) beat zero by point
estimate. The positive service correction usually moves an overly fast
forecast in the right direction, but not far enough. The transfer
measurement observes D and C, not M, so it cannot identify residual
main vs post error. **Hypothesis only:** productive work per added grid
slot may be overstated, or the launch/pass residual may couple to K or
layout. Any such new mechanism needs fresh calibration and a new unseen
test. Do not tune it to C16 or promote this graph weight on C18 cuts.

## C19. Endpoint evidence for the pattern

T9 accepted the verdict (`3e0b3731fbd:polymorphic-tensile/notes/claude-steer-6.md:T12`)
and requested the C17 post hoc diagnostic and a **qualification only**
update. As R15 #22 emphasizes, H1 is not an equivalence test. From
`polymorphic-tensile/`, `PYTHONPATH=tools python3 -B -m splitcost.endpoints`
reproduces `graph/splitcost/endpoints.json` SHA-256
`1771b9473fac67966f26b42357638f805400242b6662651c80393ec6fc26c7c0`.
Per-stratum min to max are observed across complete cases, **not CIs**;
`sign_hits` counts correct predictions among `sign_resolved`. C17's
score, measured graph and pre-timing predictions stay byte-identical.

## C20. Qualify the graph pattern, not the magnitude

**T9, item 3.** `tools/graph_core_patterns.py:split_transfer,PATTERNS`
binds the C19 evidence digest and updates `graph/patterns/graph-core-uso1-split.json`
only in `qualification`, `expected_recovery.sign` and `limits`. The
qualification source commit `933285fba1d` contains both the previous
unchanged STRUCT evidence and C17–19. This adds observed BF16 USO1
transfer signs, signed medians, ranges and denominators. The trigger,
compensation, structural edges, schema, price form, native ledger pairs
and cost fields did not change. No fabricated measurement IDs; no
selection or lookup price from the panel (`graph/schema-v2.md:385–392`).
`handoff/two-axis-recoveries.md:Remove K rotation → split K with a fixed reduction`
now makes the same distinction. R16 #26–27: the diagnostic checks the
raw digest as well as the pinned summaries. C17 reports the **spread**
as well as the bias. No product patch or model promotion.

**Checks.** Regenerated all graph-core patterns; only this pattern
changed. Updated its sole `tools/graph_viz/evidence.sha256` entry to
`7fc3a3428486588c0ebdde6536f61e0fcd1c078bbf6dbf21207a9f2216743c92`.
All 33 pins verify. Rebuild left `graph/graph-v2.json` identical,
`additions.py --check` passed, 21 viewer tests and the offline
browser checks passed. 158 joint splitcost/splitx tests passed. C14
numerical replay, C17 scores and measured edit replay unchanged.

```sh
python3 -B tools/graph_core_patterns.py
sha256sum -c tools/graph_viz/evidence.sha256
tools/graph_viz/rebuild.sh -o "$HOME/pt-data/codex-splitcost/graph.html"
PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost tools/splitx
PYTHONPATH=tools python3 -B -m splitcost.endpoints
```

## C21. Relative, not absolute, attribution

T10 and R16 #27 supersede the earlier absolute attribution. C17 now
gives the **median of within-case quotients** and the absolute-error
distributions separately. `tools/splitcost/test_endpoints.py:test_clock_invariant_quotient`
derives the quotients from C14 and C17 for all 75 accepted MI300X
transfers. The qualification, limits and `handoff/two-axis-recoveries.md`
use that same relative interpretation. The per-CU bandwidth explanation
is a hypothesis only. The C20 pin is historical; the final pattern
SHA-256 is `9bd940816bacb3264d2c9485c0eb9c16caad723f5b633c6806bd22b74649abf4`.
The joint suite now passes 159 tests. No addition to the topology,
selection path or measurement ledger. No further probe or repricing.
