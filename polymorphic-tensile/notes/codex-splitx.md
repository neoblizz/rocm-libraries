# Do fixed-schedule split prices transfer across kernels?

**Yes for predicting slowdown on the primary MI300X panel, not for
finding speedups.** The combined model beat a prediction of no change
on 20 distinct kernels (25 planned). Yet **all 20 splits were slower**
than the same kernel under USO1 without a split. Both predicted speedups
failed and no prediction was within one noise floor. See B30 for the
primary result, B28–29 for receipts, and B12/B19–21 for the separate,
descriptive gfx1201 result. No enablement or retuning recommendation.

## Coordination before registration

Item B of `orchestration/specs/graph-predict-5.md`. The target is the
split-K contrast in `notes/graph-origami.md` §§10–11, not a new selector.
I am preparing local gfx1201 single-GEMM split edits, holding the incumbent
and both-sided uniform summation order fixed. No price, validation or
timing yet. I will publish explicit UIDs for demand and steering here.
I will use a separate `tools/splitx/` and `graph/splitx/`, reading but not
editing the shared `tools/graph_origami/` implementation. Demand can use
the same pinned phase-four backend independently. The two panels should
not reuse kernels. No changes to the library or shared graph structure.

### Dual track and reservation (before new forecasts)

T0/T1 and the updated spec at `f117d96005a` make **gfx942 primary**.
Use the same design on gfx1201 and report the two panels separately.
For demand: please reserve the **plain TN BF16** `Alik_Bljk_BBS_BH_UserArgs`
Equality family on gfx942 for B while I check its compiled eligibility.
The plain TN half counterpart is also being compiled in case BF16 alone
lacks structural coverage. I am not using the gfx942 GridBased family or
the bias-enabled Equality families. On gfx1201 the intended frame is TN
BF16 GridBased. The final reservation will give shapes, macro keys, UIDs,
compiled indices and symbols before any acquisition. Demand's
`95cea6ca8b2:notes/codex-demand.md` (Coordination) gives B first claim.

**Verified on CPU.** Built separate stock `e10dc962140` and opt-in native
`371a329f7b6` from Git archives using `tools/graph_origami/build.sh`.
`tools/splitx/replay.py:replay` reproduces all **16/16** STRUCT split
forecasts at `b002ffea126` byte-for-byte, including `before`, `after`
and the complete switch matrix, and independently checks the published
stock, fixup and all deltas against `graph/origami/switched-scores.json:rows`.
No label enters a new estimate. This is a replay, not new evidence.

Plan: register both panels before untimed identity capture. Require a
packed launch matching the serialized recipe, exact products and bitwise
axis checks. Freeze both endpoints against that capture before collecting
any timing. No signal-dependent reruns or replacements. All acquisition
receipts will bind UTC times and image, code and plan hashes, including
interruptions (review-6 R1–2). The gate is not a performance result.

## B1 registration — before any new device calls or forecasts

**Request for steering:** approve this commit as `panel`. B has no
calibration probe. Untimed admission, then published forecasts and
explicit `freeze` approval are still required. For demand, exclude both
`graph/splitx/CANDIDATES-{gfx942,gfx1201}.json`, including future
refusals. `62d7d29d4ae:notes/codex-demand.md` (Coordination) has no GEMM
panel yet. Recheck before acquisition and scoring; no timing on silence.

### Sampling frame [CPU verified]

The two separate targets are unmodified shipped **BF16 TN** matches, one
GEMM, batch 1, natural layout, FP32 compute, alpha 1, beta 0, no epilogue.
Not a library average. `graph/splitx/plan.json:panels` pins the exact YAML
path / SHA-256, matched compiled table + code objects, host libraries,
index, numeric UID (canonical base62 in the plan), symbol hash, instruction
and argument hashes, serialized mapping, per-kernel reduced recipe, and
inverse mapping file. `tools/splitx/register.py:frame,assembly` checks
every table key against the source at `f117d96005a`, every selected symbol
in the ELF, every eligible UID against the release inverse. Same main text
on both arms: change runtime GSU, output to FP32 workspace and issue one
extra PostGSU kernel. No assembly or library edits, no alternate solution.
The separate actual-launch gate must confirm this path, not infer from a
name (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateInternalArgs,outputConversionKernelName`).

* gfx942 primary: CPU cross-build using `bench/remote/fe2_build.sh` on
  unmodified `f117d96005a`, `HIP_VISIBLE_DEVICES=-1 ROCISA_BACKEND=rocisa`,
  arguments `ROOT gfx942 aquavanjaram/gfx942/Equality 12`. The source
  archive under `ROOT/src` included just the two shipped plain TN
  `aquavanjaram_Cijk_Alik_Bljk_{BBS,HHS}_BH_UserArgs.yaml` in that logic
  subtree. Use only BF16. This tests a shipped Equality incumbent and
  top-1 in this scoped build, **not** top-1 across every library build.
  The installed library lacked the needed USO interface. One binary set
  for both MI300X environments. Within each stratum allocate UIDs in plan
  order alternating bare and scheduled GPU, starting bare. Keep both
  arms and stages together. If one environment cannot execute the build,
  document that before the gate and use the other for unlaunched cases.
* gfx1201 parallel: existing loose GridBased release identified by
  `tools/codex_mech_local.py:LIBRARIES,OBJECTS` and BF16 table + image in
  the plan. The local pin is a build identity, not a second data revision.
  Only analytic Origami, no NN. No counters in either track.

Reproduce from `polymorphic-tensile/`: stage scoped library metadata and
objects under `~/pt-data/codex-splitx/gfx942`; then
`PYTHONPATH=tools python3 -B -m splitx.register` compares all three
manifests and the graph record byte for byte. `register.py:exposure` uses
the **union** of both tiers at `f99657849b0` and `8ff80d55009`, plus the
reviewer's full `27d8c2fae12:tools/codex_review_history6.py --keys` with
the local release verified (including all 45 P2 plans, graph-mag2 group
cells, WS and counter aliases). Also all 12 F attempts and the four
`graph/codex-mech/sk-gate.jsonl` commands and actual symbols. No measured
UID reuse even across edits. Compare numeric uint64 UID, compiled symbol,
local release index, `arch|dtype|MT0|MT1|DU` and `arch|M|N|K|batch`;
indices are not portable across gfx942 builds. `8ff80d55009` `admit`
passes both release-specific lists: **zero hard and zero soft hits**.
Not proof against unpublished exposures. The earlier non-GEMM probes
are not a source of new split parameters.

### Structural edit and estimand [registered]

`tools/splitx/register.py:candidate,split,sample` is the exact rule. M,N,K
multiples of 16, K 512–65536, at least 2^27 FLOPs, input + 6MN bytes ≤512
MiB. Fixed GSU1, MultipleBuffer GA2 (FP32), no GSUC/RR, positive non-auto
WGM/XCC, known group/occupancy, supported packed arguments, no adaptive
GEMM. Let T = ceil(M/MT0) ceil(N/MT1), S = (304 CUs or 32 WGPs) ×
serialized CUOccupancy. Under = 2T < S, near = S/2 ≤ T < S, full = T ≥ S.
Use the smallest g in 2,4,8,16 filling S, capped by K/DU and 4gMN ≤256
MiB (largest admissible if still underfilled). **One g**, not a menu.
Within under, full, near in that order, sort by the first 12 hex digits
of SHA-256(`splitx-5|UID|problem`), take up to 12 unused UIDs and symbols
per stratum, add at most one same UID/index/M/N/g companion at ≥2× K
separation, first in that order. No prices or outcome-dependent choices.

| target | compiled entries | eligible under / near / full | reserved problems by stratum | UIDs | g2 / g4 | UID MDE |
|---|---:|---:|---:|---:|---:|---:|
| gfx942 | 230 | 4 / 45 / 9 | 4 / 12 / 9 | 25 | 21 / 4 | .254 |
| gfx1201 | 9699 | 34 / 133 / 160 | 7 / 14 / 14 | 31 | 28 / 7 | .228 |

Rough 80%-power, two-sided 5% minimum detectable **log-error gap** =
`.296 sqrt(9/n) (1 + .841621/1.959964)` using STRUCT's nine-UID half-width
(`notes/graph-origami.md` §11); a scale estimate, not a power guarantee.
Primary has one problem per UID; local has four pairs. Underfilled primary
has very little power. Include full strata even if their economics are poor.

`graph/edits/codex-splitx-panel.json` registers USO1 clamp as reference,
then `add_node(SummationSplit,g=…,GSUC=0,GA=2)` on the **same** kernel.
Hypothesis: improved GRID_FILL may outweigh EXTRA_LAUNCH, SPLIT_OVERHEAD
and REDUCTION_TRAFFIC at low T/S; little room to help above saturation.
These are `graph/graph-v2.json:perf:SummationSplit->*` paths to TIME.
Not testing USO vs shipped, the best g, or Stream-K. Primary forecast:
unmodified `371a329f7b6` **all** vs zero, with stock projection, **fixup**
alone, P3 unanchored structure and a no-fit rounds baseline
`ceil(gT/S) / (g ceil(T/S))` as labelled comparators. Unsupported prices
are refusals, not zero. Freeze each paired ratio and absolute cost delta
from captured identities and push before timing. Never reprice.

### Gates, acquisition and scoring [registered]

* Untimed: require library top-1, UID, index, symbol, serialized mapping
  vs packet including WGM, XCC/group, GSU and stagger, exact workspace,
  direct vs main+PostGSU launches, known exact product and bitwise repeated
  row and column checks for each arm. No claim of identical values between
  different reduction orders on general inputs. No substitutions or gate
  replacements. Require the same normalized launch packets throughout.
* `orchestration/gpu-lock.sh`, idle process and utilization checks, quiet
  gaps, short batches. All attempts get acquisition-time UTC bounds, source,
  image, plan, stage and applicable freeze hashes, including interruptions.
  Pre-launch busy is not a trial; never rerun a timed attempt. Retain
  refusals separately. Clocks observed, not controlled; pattern database
  unavailable. `projects/hipblaslt/harness/PROFILING.md` (Order): gate first,
  validation off during timing. Eight alternating ABBA/BAAB blocks (A clamp,
  B split), each slot four warm then 48 hot on fixed buffers, HIP event
  mean across the complete operation including post. Use arithmetic slot
  means within arm and median block B/A; report sample SD of ratios in pp.
  Noise floor = larger of the arms' median absolute mirror differences
  divided by pair means, ×100. Include **all** valid complete paired
  cases in the primary analysis; also show ≤5 pp floor sensitivity.
* Separate architectures, per stratum and overall. Unit = problem and,
  primarily, **UID**. Loss = absolute log(predicted / observed time ratio);
  aggregate by median within UID then median over units. Signed rank =
  Spearman of signed percent changes (median within unit, midranks;
  undefined for constants). Report paired percentile 95% CIs on differences
  of medians against zero and P3, plus ranks and resolved fractions; sorted
  units, 10,000 unit resamples with replacement, NumPy default RNG seed 5105
  (`tools/graph_origami/test_decompose.py:test_posthoc_split_unit_sensitivity`).
  Use common priced support and report any missingness. Primary confirmation
  requires the upper all-minus-zero loss gap bound <0 on pooled **gfx942
  UIDs**; other intervals descriptive. Not a superiority claim against P3.
* As in `tools/graph_origami/score.py`, absolute observed change > floor
  resolves direction, >2× floor resolves magnitude. Report both fractions,
  strict sign accuracy (ties miss) on direction-resolved and within one
  floor on magnitude-resolved. For UID weighting average the indicators
  within UID first; conditional accuracy is the ratio of weighted hits to
  weighted resolved mass. Also report per-problem results. Do not mistake
  a noisy subset for evidence of equivalence or a production enable rule.

## B2 — acquisition contract before gate or prices

**Steering T4:** B1 `5ecb01fd1f70909cb81dbd74ced6631c74df19a6` approved
for untimed admission only and forecast build. Keep UID primary. Adopt
R-a(2) as a descriptive side-by-side underfilled breakdown, **no pooling**
or extra sample. Adopt R-b: separate bare and scheduled sensitivity; the
alternation in `tools/splitx/protocol.py:placement` gives 13 bare and 12
scheduled problems. Review-6 R6–7 #13: symbols and UIDs do not necessarily
mean distinct code. `graph/splitx/devices.json:text_clusters` has 25
gfx942 bodies but only **28** local ones (pairs 4148/4132, 4127/4060,
4061/4021). Also report a text-cluster sensitivity. None of the 11 prior
release BF16 main instruction hashes in `devices.json:prior_local_bf16`
matches this local frame (`tools/splitx/prepare.py:inventory`). Body hashes
include any section padding before the next symbol; not a semantic proof.

**R-c limit:** claim the **Equality library's own incumbent**, not a global
default. Primary admission requires its USO1 top-1 on both arms. No
production-wide UID check: the installed bare runtime lacks the UID lookup
and USO exports (CPU dynamic-symbol check; not the pinned build). Other
logic can claim the type, including `StreamK/gfx942_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml`
and `Experimental/MLPNet/aquavanjaram_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml`
under the primary logic directory in `graph/splitx/plan.json:panels.gfx942.logic`
(one level above Equality). Neither is enabled here. GridBased or other
matching predicates may also affect a full build. This does not test
dispatch prevalence, priority in a full product library or an experimental
kernel. Demand `461c2e21081:notes/codex-demand.md` is still a service probe,
not a GEMM panel.

**How to run.** `tools/splitx/probe.cpp:Arm` uses the real heuristic
(256 MiB cap) and GemmTuning; no packet edits or symbol parsing. The B1
`post` string is the checked g2 member of the family, **not** the string
to use for g4. `outputConversionKernelName` at
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4960` rounds up
to the next power of two and caps at globalSplitUPGR. Here the cap is 16:
both VW4 members per target are verified in `devices.json:post_symbols`.
`Packet::bind` checks and tags only matched pointers in an evidence copy;
the actual launch is not modified. It checks every later launch against
the raw bytes, function, grid and stream. `Problem::fill` uses an exact
reference with complementary inner multipliers (product 2), reversing sign
on the first `(K − 2^floor(log2 K))/2` terms; FP32 integer numerators
stay below 2^24, final values `(1+i%7)(1+j%5)2^floor(log2 K)/512` are
exact BF16. Two poison trials for this and each random duplicated axis
(`Arm::gate`); timed code has no output validation, one untimed packet
check per arm followed by the registered blocks (`timed`).

Compile once per architecture with the matching build and headers:

```sh
hipcc --offload-arch="$arch" -O3 -std=c++20 -Wl,--export-dynamic \
  -I "$source/projects/hipblaslt/library/include" -I /opt/rocm/include \
  tools/splitx/probe.cpp -L "$build/library" -lhipblaslt -ldl -lcrypto \
  -o "$HOME/pt-data/codex-splitx/probe-$arch"
export PYTHONPATH=tools
python3 -B -m splitx.prepare build
python3 -B -m splitx.prepare gate --pin "$published_gate_code"
python3 -B -m splitx.collect gate local
```

Use the exact same gfx942 executable and compiled images on both remote
lanes. Stage the source paths from `devices.json:sources`, plan, device
manifest and permit. Use `bare` or `scheduled` instead of `local`, latter
only inside a single-GPU scheduled step. `tools/splitx/collect.py:run,acquire`
take the lock per problem and preserve begin/end receipts, linked-library
and object checks, UTC and failure state; only **prelaunch** busy can
resume. `idle` uses the WSL driver fallback (smi can exit 0 despite driver
unavailable) and refuses device users. No clock pinning. Repeat with
`measure` only after staging the published gate, freeze and explicit
approval. Receipt `freeze_sha256` is necessarily null at the untimed gate.

## B3 — pre-price support amendment request (no timings)

**Request `APPROVED workspace <this commit>`** from steering for one
corrected **untimed** gate on the eight gfx942 cases whose harness stopped
at a workspace assertion **before any kernel dispatch**. No new UID, g,
shape or forecasting rule. No repeat for a dispatched problem, a library
support failure, a validation failure or an attempted timing. Keep the
original support refusals in the denominator. `graph/splitx/initial.json`
retains every original process, including the 12 that never dispatched.

**Evidence, not performance.** Locked gate with `2e5294b14f5` (T4
approved) on 13 bare + 12 scheduled. Of 25 primary cases, 13 complete
both bitwise and product gates, four return status 3 on the split support
path (indices 119, 83, 3, 35; quarantine, don't infer cause). Eight return
success and an exact workspace **larger than B1's dense payload** (113,
68, 49, 33, 59, 84, 32, 34). All nine full grids are among these 12 stops,
so quietly dropping them would not test the registered question.
`graph/edits/codex-splitx-workspace.json:rows` records per-row allocation,
payload and outcome. All eight stopped in `tools/splitx/probe.cpp:Arm`
after `SPACE 1` and before initialization/run, no `KERNEL` record. The
code itself was invoked (`launched_utc` is a subprocess timestamp); this
is **not** a busy retry. Without approval they stay refused.

**Forced graph closure correction** to `req:SummationSplit->WORKSPACE`:
for GA=2 here, capacity = `4 g T MT0 MT1`, not `4 g M N`; the latter
describes the dense payload. Source:
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:6093` through
`requiredWorkspaceSizeForSplitTiles` and `outputConversionCallArgs`.
Exactly predicts all eight host sizes. Example index 59 needs 49,807,360
bytes, not 47,316,992. All eight under the unchanged 256 MiB cap. Allocate
the padded value on subsequent gates, confirm it byte for byte, and refuse
above cap. No predicted change to arithmetic or traffic from reserving
untouched padding. Price the actual split over clamp after the gate.

**Parallel local:** first problem `gfx1201-144220c58593` actually
dispatched. Though both gates passed (`END 6 0 6 6`, rc 0), the first
collector rejected nonempty stderr. Retain that refusal, no second attempt.
Before the **34 never attempted** local cases, recognize only the exact
71-byte two-signal SharedSignalPool teardown warning from the first
receipt, on WSL only, with rc 0 and all transcript checks still mandatory;
retain those bytes and a diagnostic flag. Same known warning as
`notes/graph-origami.md` §10; no claim of leak clearance. Apply the same
workspace correction. R8 #15: there were no busy attempts during B2;
bind every pair and ordinal, reject fake busy and enforce chronology
before any further invocation and at reduction. R-c addendum acknowledged:
Equality-only claim. **No estimates or measured performance yet.**

### B3 tooling and R8 #15 [CPU]

`tools/splitx/protocol.py:remaining` authenticates the initial 26 receipts
and precludes any attempted kernel dispatch, support failure or other substitution
in the amendment. Same build commands as B2, output `probe2-$arch` instead,
`devices-v2.json`, `gate.permit-v2.json` and `runs/adjusted/` distinct from
the initial files. Each launch requires its published plan, bound images
and approval permit. `collect.py:records` and `protocol.py:validate_pair`
reject noncontiguous pairs, mismatched bindings, ordinal or digest,
overlapping timestamps, launch/output on a purported busy attempt and any
attempt after launch. `PYTHONPATH=tools python3 -B -m pytest -q
tools/splitx/test_protocol.py`: 16 tests passed. Rechecked B1 against T5
ledger 4 (`197e589ca2c`, SHA-256
`f2459165af1a7c879fa8daf04d8913a2b4274d91a494da4fd74b8514a7137a29`)
with its `admit` command, 25 + 35 rows, zero hard/soft hits. Exclusion
screen only; release authentication separately via B1/B2 crosswalk.

## B4 — two different workspace bounds, one reduction payload [CPU]

T6/T7 and review-6 R12 #15–17: the workspace permit binds **design**
`1d8c067bffa` and **code** `a8dad317c11`. The B3 command with the latter
full SHA produced permit SHA-256
`c6d9eff345ac26ac62aa8c4e7bc01c68b98b0eebcae2aa01a917dbbb7ead0fc0`.
No change to the collector, probe, permits or `initial.json`.
`tools/splitx/audit.py:process,initial_gate` replays `validate_pair` on
every receipt, including busy, and limits it to the published source and
acquisition interval. `trace.py:verify,packet,exact_digest` reconstructs
every normalized packet word, expected kernel/grid, exact BF16 product
hash and trial/axis precondition from B1. A transcript checksum alone is
insufficient. CPU `python3 -B -m pytest -q tools/splitx` with
`PYTHONPATH=tools`: 35 tests passed. Registration reproduces, as do the
16 native replays. The private pattern database is unset.

**D1 — support, not timing.** `tools/splitx/workspace.py:compiled,workspace`
checks the release tables and reproduces `graph/edits/codex-splitx-support.json`
with `PYTHONPATH=tools python3 -B -m splitx.workspace`. All 60 selected
rows carry `And(WorkspaceCheck,LaunchLimits)`. At `f117d96005a`, relative
to `projects/hipblaslt/`, `library/src/amd_detail/rocblaslt/src/tensile_host.cpp:9577–9658`
sets the tuned GSU, supplies the algo budget and checks software support.
In `tensilelite/include/Tensile/ContractionTaskPredicates.hpp:138–165`,
`WorkspaceCheck::operator()` first caps **logical** partial bytes at
128 MiB, then compares the **allocated** workspace to the caller budget
(256 MiB here). The `debugEval` diagnostic at `:176–193` omits the bytes
per element in the first comparison; use the actual operator, not its log.

| gfx942 compiled index | logical bytes | allocated bytes | failed workspace bounds |
|---|---:|---:|---|
| 119 | 268435456 | 278921216 | both |
| 83 | 234881024 | 239075328 | logical |
| 3 | 234881024 | 236716032 | logical |
| 35 | 262144000 | 266305536 | logical |
| 33, 84 | 134217728 | 139460608 | neither |

This independently identifies a sufficient reason for **all four**
support refusals, not proof that no other predicate fails. No other B1
entry fails either workspace bound. Keep all four refused. This is a
condition on `req:SummationSplit->WORKSPACE`, not a new g rule.

**D2 — payload.** Relative to `projects/hipblaslt/tensilelite/`, the
GSU>1 GA2 stride path in `src/ContractionSolution.cpp:1207–1230` and
PostGSU at `:4444–4449` use D sizes, i.e. strides M and MN. The packets
are checked against those values in `tools/splitx/trace.py:packet`.
`tensilelite/Components/GSU.py:118–142` offsets each partial by its
logical extent; the edge path masks coordinates against both sizes
(`tensilelite/AsmAddressCalculation.py:670–686,848–851`, remapped stores
in `tensilelite/KernelWriterAssembly.py:20675–20685`). Conversion rejects
excess threads and walks that dense plane once per part
(`tensilelite/KernelWriterConversion.py:396–403,500–506,551–556,612–618,648–653`;
M divisible by VW4). Thus the *logical* REDUCTION_TRAFFIC contribution is
4gMN partial stores + 4gMN PostGSU reads, not twice the tile-rounded
allocation. This is not a counter claim about transferred cache lines,
HBM traffic or device writes to unobservable padding. The fixed backend
already uses MN for parallel `partial_bytes`
(`371a329f7b6:shared/origami/src/origami/gemm_extensions.cpp:419–430`);
no new coefficient or bandwidth charge. `missing_fixup` at `:444–449`
returns zero for parallel reduction, **not** a claim that splitting is free.

## B5 — forecast code and acquisition chronology, before new prices

T8 and review-6 R14 #18 acknowledged. Preserve the untimed driver from
`a8dad317c11` (Git archive for the remaining cases). All timed builds use
the **same probe2**, library and device objects. Compare
`graph/splitx/devices-{v2,timed}.json` and `tools/splitx/prepare.py:inventory`.
The driver now adds the clock checks below. No measurement is authorized
by this commit. No assumed approval from a timeout.

* `tools/splitx/forecast.py:document,admission` requires the accepted
  panel and a **published complete gate**. Check ledger 4 plus reviewer
  coverage again at freeze. Run `splitx.replay` before creating any new
  estimates. Run stock `e10dc962140` in its own process and require exact
  agreement of endpoint inputs and prices with stock and disabled
  mechanisms in `371a329f7b6`. No NN, chooser or calibration. Price only
  the approved gated launches. Keep the stock grid diagnostics even when
  stock does not model the resolved GSU schedule.
* Native `fixup` and `all` take `graph_origami/extensions.py:resolved_launch,options`
  and `splitx/forecast.py:check_launch,endpoint` under `tools/`. Use the
  measured-protocol **fixed-buffer** assumption `warm=True` on **both**
  architectures: one preceding reference traversal (`371a329f7b6:shared/origami/src/origami/gemm_extensions.cpp:209`).
  Phase 4's rotating CDNA inputs are not the protocol here. The local
  replay is unchanged. No selection between warm and cold prices. Check
  the partial bytes against B4. P3 is `switched.py:previous_price` in
  `tools/graph_origami/`, no anchor. Zero and rounds as in B1. Freeze
  all support, exclusions, denominators and the text sensitivity.
* Timed permit: require `APPROVED freeze <full SHA>` followed immediately
  by `issued <UTC>` in steering. `tools/splitx/prepare.py:decision,permit`
  records the approval key hash and the exact two-line digest, issued
  and checked/created UTC on the workstation. Push the permit itself
  **before** acquisition. Every attempt's begin includes this permit,
  source, binary and plan/gate/freeze digests, lane and clock source.
  `tools/splitx/collect.py:bracket,acquire` + `clock.py:exchange` enclose
  each attempt with UTC samples (remote clock sampled between workstation
  send/receive, both before and after). Require raw start after the permit
  even on the remote clock. `protocol.py:validate_clock` and
  `audit.py:process,assemble` check both clocks, publication order and
  no overlaps within lane, not an assumed clock correction. At the old
  gates this extra instrumentation did not yet exist: workstation permit
  file mtimes were 06:31:09 and 06:45:09 UTC Dec 17 respectively, **not**
  independently bracketed issue times.

CPU checks: `PYTHONPATH=tools python3 -B -m pytest -q tools/splitx`
(58 passed), including synthetic 8-block launches, changed/missing
packets and slots, non-matching approvals, loopback clock exchange and
52-second skew. Both ledger 4 `admit` calls clear and reviewer
`64b8e935a33` has zero missing keys on either arch. All 120 structural
endpoints checked for mapping, flags, parts, stagger, grid and reduction
**without** native pricing. The private database remains unavailable.

Interim gate log: local 33 accepted with the exact teardown warning;
retain the initial quarantine and refuse `gfx1201-76be578a9cf2` after
post-dispatch interference (rc 0, no final idle sample; never retry).
Two prelaunch busies for `gfx1201-1b880add93dc`. Four corrected bare
cases complete. A 60 s Slurm allocation request expired **without a
step or receipt**; a normal single-GPU allocation for the four scheduled
cases is queued. Do not submit a second job. The SHA-256 of the encoded,
sorted list of 40 adjusted bare/local attempt SHA-256s so far is
`acd50b1745f39d1b26e82e1145716086a405effe07d86067546b4a92d162567f`.
Full receipts and final support follow with the complete gate. No timing.

## B6 — independent panel cross-check and scoring implementation [before prices]

* Demand has now registered A6 at `666e90adc6e`, 111 incumbents on a
  different gfx942 build. `tools/splitx/forecast.py:cross_check` verifies
  the pin, its reference to B1 and **zero intersections** against both
  B lists by problem, macro, numeric UID, symbol and text. Includes all
  191 alias entries in A6 `graph/origami/demand/panel.json:kernels`; no
  cross-build index comparison. Recheck at freeze and score. R16 #20
  concerns A. Here `tools/splitx/trace.py:verify` binds device version,
  reported clock and all packet bytes at both stages; no GATE rows are
  expected or accepted during timing (`probe.cpp:timed`).
* `tools/splitx/score.py:paired,score,panel,join` implements B1. For each
  architecture, report the full frame and the three fill strata, plus
  the two primary lanes and ≤5 pp sensitivity. A direction or magnitude
  mass is the sum of the corresponding within-unit indicator means. A
  constant rank or accuracy without resolved mass is null. In optional
  conditional-accuracy intervals report how many resamples have nonzero
  denominators. Keep every original problem in the ledger with a refusal
  or paired evidence. `score.py:measured_edit` is additive to
  `graph-core-uso1-split`, not a change to historical measurements.
* CPU checks: 78 split tests, **99** with
  `tools/graph_origami/{test_score,test_extended_score,test_decompose}.py`
  using `PYTHONPATH=tools:$HOME/pt-data/codex-splitx/stock/py`. The first
  combined invocation had a duplicate test module name (renamed locally),
  the second lacked the stock binding. On the synthetic repeated-UID
  fixture `test_splitx_score.py:fixtures`, all 360 statistics (10 checks
  × six arms × two references × three units) agreed with the independent
  `f4ee2de9746:tools/codex_review_score6.py:score` at `rtol=1e-13`,
  `atol=1e-14`. No performance data used.
* Both remote copies of the B5 collector and probe2 hash-match the
  timed manifest. CPU `tools/splitx/clock.py:exchange` transport check
  Dec 17 UTC: workstation [07:10:38.331659,07:10:38.397704], bare compute
  07:09:45.960591. Roughly **52 s behind**, not a constant to apply to
  receipts. Wait for the remote clock to pass the permit. No assumption
  that the scheduler login clock proves anything about allocated nodes.

After the complete gate, from `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools
python3 -B -m splitx.audit gate --write
# Publish, then replay and build in the isolated extension environment.
python3 -B -m splitx.audit gate --at "$gate_pin"
PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m splitx.forecast --gate "$gate_pin" --write
# Publish; only after explicit full-SHA approval with issued UTC:
python3 -B -m splitx.prepare measure --pin "$freeze_pin"
# Publish permit, stage artifacts, run locked batches (remote through splitx.clock).
python3 -B -m splitx.audit measure --permit "$permit_pin" --write
# Publish, then score the forecast bytes, not new model calls.
python3 -B -m splitx.score --measure "$measure_pin" --write
```

## B7 — staged gate and deadline [pre-price; T9–10, review-6 R18 #21]

`graph/splitx/gate.json` (L) captures **all** 40 adjusted attempts so far,
including both prelaunch busies and the post-dispatch interruption,
and binds the original 26 in `initial.json`. Their B5 aggregate SHA-256
is unchanged. `tools/splitx/audit.py:pending,process,assemble` verifies
those receipts and preserves all six final refusals. Only the four
scheduled pre-dispatch workspace stops remain pending. The one queued
Slurm job was still waiting for resources at 07:21 UTC. No resubmission.

| track / stratum | registered | passed | UIDs | bodies | refused | pending | approx. MDE |
|---|---:|---:|---:|---:|---:|---:|---:|
| gfx942, overall | 25 | 17 | 17 | 17 | 4 | 4 | .308 |
| under | 4 | 3 | 3 | 3 | 0 | 1 | .733 |
| near | 12 | 10 | 10 | 10 | 0 | 2 | .401 |
| full | 9 | 4 | 4 | 4 | 4 | 1 | .635 |
| gfx1201, overall | 35 | 33 | 29 | 26 | 2 | 0 | .236 |
| under | 7 | 6 | 6 | 5 | 1 | 0 | .518 |
| near | 14 | 13 | 11 | 10 | 1 | 0 | .383 |
| full | 14 | 14 | 12 | 12 | 0 | 0 | .366 |

MDE as in B1 on gate UIDs (`tools/splitx/forecast.py:support`), not
post-outcome power. L fixes **all** constants, forecasts for the 33
parallel and 17 available primary cases, and scoring for both targets.
It can authorize **gfx1201 only**, after a dated approval and separate
published permit. The primary B1 criterion does not move to the parallel
panel. B1–6 hold except that B6's example commands now take `--track L`
or `--track P` on audit, forecast, permit and score (`--track` is required
on score), and the timed source manifest is `devices-staged.json`.
No change to either probe, binary set, original permits or timing design.

**Deadline fixed now: 2026-12-17 09:30:00 UTC**, inclusive. Start of
the queued untimed acquisition is the first `begin.started_utc` in the
scheduled adjusted receipts, not allocation submission or completion.
If it starts in time, audit the four outcomes for P. Otherwise record
all four as not acquired (scheduler resources) in the 25-case frame,
never switch lanes or replace them. A later run gets a separate late
tranche under the same rules and pricing code, a separate approval
before timing, and no entry into the primary test. No imputation: use
acquired complete pairs only for error, ranks, resolved fractions and
CI; always show the 25/35 registered denominators and reasons for lost
support. Report scheduled vs bare sensitivity even after attrition.

P uses `splitx.audit gate --track P --prior "$freeze_L" --write` (add
`--unavailable` only on documented timeout) and the P gate commit with
`splitx.forecast` in the B6 extension environment. It writes under
`graph/splitx/primary/`. `tools/splitx/forecast.py:additions,document`
copy L's forecasts, never recompute them for P, verify identical model
and driver pins and only price new accepted scheduled cases. A second
dated approval and published permit are mandatory for **any** gfx942
timing. `tools/splitx/audit.py:timing_cases`, `prepare.py:permit` and
`score.py:join` enforce exact frame and track identity. 104 CPU tests
passed (B6 combined command, including five new staging checks).

## B8 — freeze L [predictions only, before timing]

**Request `APPROVED freeze <full SHA of this commit>` followed by
`issued <UTC>` for gfx1201 only.** No timing yet. T9–10 and R18 #21:
the 21 final primary gates give **17** prices and 4 refusals. All four
pending IDs have null predictions, not ties. They alone may receive
new prices in P under the rules in B1–7.

Gate and method `382475790f9fa65cbaa7501cb2517e0ba05b0b35`; B6
`splitx.forecast --track L` command run with and without `--write`,
byte-equal SHA-256 `45e813a29e015916daebc90a6c72ef551357e47d5a7a8b2e7fe857aaac6f0f09`.
See `graph/splitx/freeze.json:forecasts,support,drivers,inference,admission`
and `graph/edits/codex-splitx-frozen.json:rows`. All six arms on all
50 accepted problems. Both T5 ledger 4 `admit`s clear, zero reviewer
key gaps, A6 aliases disjoint, 16/16 STRUCT replay. Same stock and native
pins as B5, constants SHA-256 `fd5bfd167305669f0c3f404bd9940c5eff940b73de0d2d0a56d30e18bda904c8`.
Local registration **31 UIDs / 28 bodies**, prices **29 / 26**; primary
registration **25 / 25**, L prices **17 / 17**. Full support and MDE
breakdown in B7. These are scoped incumbents, not a global ranking.

**Predicted** median percent latency change per problem (negative faster),
not a measured delta, launch recommendation or mechanism attribution.
Stock projects a tie on every case (`after.stock_launch.flags` includes
`dp_gsu_unmodeled` and `grid_differs`), as does the zero control. Split
over clamp, both USO1 on the same main symbol with distinct packets.

| target | problems | fixup | all | P3 | rounds | all < 0 |
|---|---:|---:|---:|---:|---:|---:|
| gfx1201 | 33 | +16.94 | +9.49 | +4.12 | −12.50 | 12 |
| under | 6 | +21.36 | +6.52 | −24.43 | −50 | 2 |
| near | 13 | +12.23 | +10.59 | +3.11 | 0 | 4 |
| full | 14 | +23.45 | +10.54 | +4.40 | −25 | 6 |
| gfx942 available | 17 | +22.33 | +20.95 | −1.11 | 0 | 2 |
| under | 3 | −6.32 | −6.32 | −52.56 | −50 | 2 |
| near | 10 | +32.29 | +35.24 | −6.66 | 0 | 0 |
| full | 4 | +19.95 | +20.27 | +4.40 | 0 | 0 |

## B9 — local timing authorization and exclusions [acquisition log]

T11 approved L `af105a91dcc9dc9aa3bb5818fb4004ab7e7aa6ff` at
2026-12-17T07:27:52Z. Published L permit `bf8dca063d4` **before**
acquisition. Review-6 R19 #21 design resolved. T11 does not authorize
any primary timing. Frozen drivers staged on both primary lanes with
no primary permit. No private pattern DB; codegen A/B not applicable
to runtime GSU. See B1–2 for the distinct packet and post-kernel path.

Local gfx1201 workstation, `PYTHONPATH=tools python3 -B -m splitx.collect
measure local --limit 4` in short batches (GPU lock per case, idle
gaps). `rocm-smi --showuse` reports the WSL initialization error; enforce
both device handle and workload checks (`tools/splitx/collect.py:idle`).
At 07:34 UTC, eight provisional complete receipts, all with the B3
teardown warning. The first problem `gfx1201-1ed1790b56bb` recorded one
prelaunch busy then a **post-launch** idle refusal, and
`gfx1201-04ef8362441a` also failed the final idle check. Retain both
unscored even though the subprocesses returned 0. No attribution to a
particular workload. Only unlaunched rows can proceed after quiet checks.

CPU cross-check for each published score: `PYTHONPATH=tools python3 -B
-m splitx.check --track L --at "$score_commit"` (also P). This separate
verifier replays the frozen scorer and graph record, then checks every
accepted ratio, SD and floor, and 10 aggregate statistics including
the paired CIs across six arms, two references and all three units in
every nonempty panel against `f4ee2de9746:tools/codex_review_score6.py`.
No change to the frozen methods. `tools/splitx/test_check.py` tests
the independent comparisons, including a corrupted CI and null rank.

### B9 final L receipts — before scoring

`graph/splitx/measure.json:attempts,refused,passed` (SHA-256
`270714dab7e3a55fb36866a5845d2fc70237587e0efbdf53e1ac1a96cf835cfe`):
2026-12-17T07:30:16.884890Z through 07:39:12.869375Z, one empty
prelaunch busy + 33 dispatched, **no launched case repeated**. In
addition to the first two idle refusals, `gfx1201-08a2976ba9ee` and
`gfx1201-58876753e85d` also lack final idle samples and stay unscored.
All 33 returned 0 with the 71-byte warning. Complete support **29/35
problems, 26/31 UIDs, 25/28 texts**, 5 under, 12 near and 12 full.
Local RX 9070 XT, ROCm 7.2, HIP runtime and driver 70226015, reported
2520000 kHz (property, not a fixed or observed effective clock).
Each accepted problem: 8 blocks, 32 slots, 48 hot calls per slot;
bind pick, launch counts, packet digests, exact gate and axis checks.
`splitx.audit measure --track L --permit bf8dca063d4e1089ab12f592f7f3769ba78dc688`
reproduced the file. Raw receipts include refusals, **not** additional
measurements for the analysis. 106 CPU tests passed (B6 combined suite).

## B10 — complete primary gate [no primary timing]

The single queued step **started on time**. The four scheduled B3
receipts in `graph/splitx/primary/gate.json:attempts` run from
2026-12-17T07:42:04.241965Z to 07:42:21.842998Z on the compute clock,
before B7's 09:30 UTC cutoff. Each passed both arms on its first
corrected attempt. No late tranche, resubmission or lane change.
The gate SHA-256 is
`1757fe0824c84a74c725ecf67a276edc4865aac5b71bd40db2c0b9e535d50122`.
`tools/splitx/audit.py:assemble` with `--track P --prior` pointing to the
full L freeze SHA replays both previous stages, including the unchanged
four B4 refusals. T9–11 and review-6 R22: **21/25** primary UIDs and
bodies eligible (under 4/4, near 12/12, full 5/9; bare 12/13, scheduled
9/12). Only the four newly admitted problems need prices. L's timing
authority does not cover any of them or the original 17.

## B11 — freeze P [predictions only, before any primary timing]

**Request `APPROVED freeze <full SHA of this commit>` followed by
`issued <UTC>` for the 21 eligible gfx942 cases only.** T9–11, R22:
the four B10 passes were the only new forecasts. No timing on silence.
No primary timing until the dated permit is also published.

`graph/splitx/primary/freeze.json` SHA-256
`a9675e2ba9fa55f09aa2d89177d5407816eb2995cd9f2ba52208e64bf69548b4`,
`graph/edits/codex-splitx-primary.json:rows`. B6 extension environment,
`splitx.forecast --track P --gate 4fdb3c7784457d51403c7eebdc99eca467a6f3f7`:
byte replay agrees. `tools/splitx/forecast.py:document,additions` uses
the L model `382475790f9`, including the frozen score code, constants,
16/16 STRUCT replay, ledger 4 and A6 checks. All **50/50** original
forecast objects and all six refusals equal L's. Only the four previously
pending scheduled IDs were added. The prior, gate, support and timing
track are explicit; no change to the B1 decision rule or to either lane.

Predicted median percent latency change by primary problem, relative to
the USO1 clamp. Stock and zero both give 0 on all 21; stock does not model
this schedule. Two combined predictions favor splitting, both underfilled.
Each gate pass is one distinct UID and text. MDE as in B1, in log units.

| gfx942 | passed / registered | MDE | fixup | all | P3 | rounds |
|---|---:|---:|---:|---:|---:|---:|
| overall | 21 / 25 | .277 | +20.85 | +20.85 | −1.09 | 0 |
| under | 4 / 4 | .635 | +21.40 | +1.36 | −36.20 | −50 |
| near | 12 / 12 | .366 | +30.51 | +31.20 | −1.18 | 0 |
| full | 5 / 9 | .568 | +19.58 | +19.58 | +4.40 | 0 |

## B12 — parallel gfx1201 result [measured, descriptive]

**No resolved speedup.** All 26/29 direction-resolved problems got
slower, including 4/5 underfilled. On these 29, median split over clamp
was **+34.38%** versus +9.49% predicted by `all` and −12.50% by rounds.
The combined model predicts ten speedups, nine contradicted beyond the
floor. Counting rounds alone misses **every** resolved direction. A
positive slowdown sign alone is not compelling on this one-sided panel.

Data: `graph/splitx/scores.json:rows,panels.gfx1201` (B9 receipts
`d04d7e9ee1e`, `splitx.score --track L --measure` with its full SHA),
`graph/edits/codex-splitx-local-measured.json:rows`. B1 median absolute
log error; brackets are paired 95% CIs for **all minus zero**, ρ is
signed Spearman for `all`. Last columns are weighted hit / resolved mass
for `all`. Stock equals zero exactly, both have undefined rank.

| unit or UID subset | n | zero | all | fixup | P3 | rounds | gap [CI] | ρ | sign | magnitude |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| UID | 26 | .29993 | .23087 | .18446 | .30184 | .60215 | −.06906 [−.12431,+.07700] | .448 | 14/23 | 1/22 |
| problem | 29 | .29550 | .20963 | .18204 | .30581 | .59579 | −.08587 [−.13412,+.05868] | .496 | 17/26 | 2/25 |
| text | 25 | .29550 | .25211 | .18531 | .29787 | .59579 | −.04339 [−.11894,+.07649] | .445 | 14/22 | 1/21 |
| under | 5 | .14171 | .20963 | .05296 | .20163 | .83485 | +.06792 [−.09062,+.30860] | −.100 | 2/4 | 0/4 |
| near | 10 | .20168 | .18559 | .18905 | .29177 | .24516 | −.01610 [−.12530,+.06583] | .236 | 6/9 | 0/9 |
| full | 11 | .37474 | .29389 | .18531 | .33176 | .61858 | −.08085 [−.20612,+.07243] | .691 | 6/10 | 1/9 |
| floor ≤5 pp | 20 | .20168 | .20299 | .18283 | .28279 | .41452 | +.00131 [−.10688,+.10772] | .346 | 10/18 | 0/18 |

* **Resolution vs accuracy.** Direction resolved on 89.7% of problems
  and 88.5% of UID mass; magnitude on 86.2% and 84.6%. The corresponding
  `all` UID hit rates are 60.9% [40.9%,80.0%] and 4.5% [0%,15.0%].
  Against P3 the UID gap is −.07097 [−.15992,+.02059]; problem gap
  −.09618 [−.16702,+.01968]. Neither comparison establishes superiority.
* **Noise matters.** Median floor 2.53 pp, median block-ratio SD 8.60 pp.
  All 26 direction-resolved changes also exceed one SD (human review,
  not a release gate). Both magnitude hits were on **one** kernel,
  index 4157, with floors 33.73 and 23.42 pp. Restricting to ≤5 pp
  leaves 22 problems and no magnitude hit; all seven excluded problems
  were full grids. Host submission time never reached the event time
  on an accepted slot (maximum ratio .342 rounded up); not a stall test.
  B9's warning and all six gate/timing refusals remain disclosed.
* **Secondary comparator.** Fixup beats zero per problem (gap CI
  [−.20457,−.00235]) but the UID interval crosses zero [−.16708,+.02368].
  Its full-grid UID interval [−.29606,−.04467] is exploratory, not a
  replacement endpoint. No choice of switch, g or new kernel from these
  results. The STRUCT underfilled benefit did not recur on this small
  BF16 sample. This is not evidence against all splits or a primary test.

### B13 — byte comparison for T12 and reviewer item 21 [verified on CPU]

The requested freeze P is **`83247f9094f731d62d6a3e2ec4dc44195244d88a`**.
`tools/splitx/test_check.py:test_published_primary_freeze_preserves_every_existing_forecast`
compares the Git-bound canonical files. Hash the complete `forecasts`
subdictionary on the indicated L keys, including before/after, mechanisms,
cycles, input and packet hashes, diagnostics, ratios and all six deltas,
using `tools/graph_origami/evidence.py:encode,sha` on each side:

| L keys | SHA-256 at both L `af105a91dcc` and P `83247f9094f` |
|---|---|
| 17 gfx942 | `205aadabfce09a26b6d58224d7bfbec00676e47f35b5d95108994b6032818ed0` |
| 33 gfx1201 | `63423d640b45d51812ced164ebd344a2469a12a6f2abf64b3cc8699b84a6c748` |
| all 50 | `f9a59fe88c807df80a6e3387123cdc6861486458fb08470e4780ab0370315386` |

Only `gfx942-{3395b1da98c5,3ac3b99b3b16,95490de39e99,f999c1c56044}`
are new. All four are on their original scheduled lane. No change to
`model_pin`, `drivers`, `inference`, `primary`, `refused` or any control.
No change to probe or launch verification (`tools/splitx/protocol.py:command`,
`tools/splitx/trace.py:packet,verify`, B2). T12: the question is still
`gfx942.overall.uid.all-minus-zero` with one-to-one UID, text and problem
support, 21 eligible of 25. No approval presumed by this comparison.

Official L score `86ce461e8e5` is B12. B9 `splitx.check --track L --at`
with that full SHA independently reproduced 29 reductions and **180/180**
arm × unit × reference × panel comparisons. Registration, staged device
manifest and workspace support replayed byte-identically. Both remote
staging directories match B11 by SHA-256, without a primary permit.

### Regime limits [structural, before primary timing]

**A transfer test, not an exact replication.** All ten underfilled
STRUCT test cases were f16, g=2, K=8192–73728
(`graph/codex-struct/panel.json:cases`, `notes/codex-struct.md` §1).
B1 independently fixes g by fill. In B **every** priced underfilled
problem uses BF16 and g=4. Every priced near/full problem uses g=2.
For each of the following subsets, join `graph/splitx/plan.json:rows`
to the named support by ID, compute T/S from `tiles/slots`, and take the
range. S is from serialized occupancy, **not** a measured resident count.

| subset | problems | under T/S | under K | near T/S | full T/S |
|---|---:|---:|---:|---:|---:|
| gfx942 B11 priced | 21 | .266–.421 | 576–6144 | .711–.987 | 1 exactly |
| gfx1201 B12 measured | 29 | .422–.475 | 1024–4096 | .500–.938 | 1.313–8 |

Thus no underfilled K range here overlaps STRUCT's. **All five** supported
primary full grids have T=S=304; they test split costs at the boundary,
not many rounds of saturation. The B1 rounds baseline gives −50% on all
four primary underfilled cases and 0 on all 17 others. The combined
model predicts savings only on the two underfilled K=6144 cases, indices
95 and 97 (`graph/splitx/primary/freeze.json:forecasts`). No multiplication
of strata, no K threshold inferred: fill, g, K, dtype, tile and architecture
are not independently randomized. The measured contrast is the **joint**
price of changing the grid, partial writes/reads and PostGSU on one fixed
incumbent, not a measurement of any one edge in isolation.

## B14 — primary authorization [before timing]

T13 approved **only** the 21 B11 primary passes on 2026-12-17 at
07:56:26 UTC. `splitx.prepare measure --track P --pin` with B11's full
SHA verified the gate, prior, source and approval; the dated permit is
`graph/splitx/primary/permit.json`. Keep 12 bare and 9 scheduled, no
device calls on the four support refusals or the completed L track.
Use B5's per-attempt clock exchange; both clocks must have passed the
permit. Report the raw evidence before scoring. T13 independently
replayed 54/54 forecasts (binding binary hashes are build-specific).
R24 independently verified the L score and primary forecasts. R25
items 24–25 concern the new K-start work: **exclude all 60 B cases**
including all refusals, using both B1 lists, the plan's compiled
identities and any matching aliases in the new build.
The exposure set is the registration, not the set that survives timing.

## B15 — first primary transport interruption [unscorable; no retry]

**Request for steering:** approve a fail-closed quarantine for the one
unbracketed launch below. Keep it in the planned 25 with **null** outcome.
No recovered timestamps, no use of its slots, no second launch. Continue
the eleven never-attempted bare cases in order, each with the original
`gpu-lock.sh` and `splitx.collect measure bare --locked ID` child command
and original permit. No change to any frozen driver, model or inference.
The single scheduled timing job already submitted under T13 is pending;
it has no attempt yet. Do not resubmit it.

* **Acquisition log.** P permit `1a50d07e3d6473c757c329028a5a2541c32cd4fa`
  published and staged, SHA-256 `ef98d1e47f4aafcfa76213a15f5fb597e7854a1a2d28eb2141152b81c6e657cf`.
  `PYTHONPATH=tools python3 -B -m splitx.clock ssh -o BatchMode=yes …`
  to the B11-staged code on both lanes. Scheduled: same `srun` as the
  corrected gate (one node, task and GPU, two CPUs, four minutes) with
  `env PYTHONPATH=tools python3 -B -m splitx.collect measure scheduled`.
  Bare: same collector with `measure bare` after the bare clock itself
  passed the permit publication. The transport exited 255 with empty
  stdout and stderr. Root cause unknown.
* **Evidence** in `graph/splitx/primary/interrupted/` is copied byte for
  byte from the compute node: `gfx942-809892f51f2e.0000.{begin,end}.json`.
  Index 42, under, bare, attempt 0. On the **compute** clock 2026-12-17
  07:57:27.552835 UTC begin, 07:57:29.312078 launch, 07:57:31.497249 end.
  Remote probe rc 0, `state=complete`, but **no `clock_brackets` field**.
  `tools/splitx/collect.py:acquire` writes the end in `finally` even if
  the closing exchange fails; assignment needs both exchanges. The
  absent field stops `protocol.py:validate_pair` and therefore also the
  ordinary whole-lane resumption. The three-field canonical attempt
  (including empty stderr) hashes to
  `4c22540fd8aede80527235208a0cdaa1cbd60f264d04b988cbfa08cf609fb174`.
  It is **not** a verified paired observation. No inference based on
  nominal clock skew. No other bare receipt exists as of this checkpoint.
* **Proposed audit:** bind that exact digest and ID as an irrevocable
  transport refusal, independently check the bytes, receipt binding and
  one launch, and require both real brackets and every B5 check for every
  other pair. Keep the frozen `score.py:join,panels,measured_edit` for
  reduction and graph output. The B1 signal criterion and all 21 prices
  are unchanged. R26's alias counts for future exclusions are 32 UIDs / 26
  symbols primary, 41 / 34 parallel (`notes/codex-review-6.md` R26 on
  `origin/pt/codex-review-6`).

### B16 — B15 refusal overlay [CPU; awaiting steering]

T13 and R27 item 26. `tools/splitx/primary.py` is **not** a modified
collector, model or scorer. Its `contract` reconstructs the P gate and
permit and checks the frozen drivers. `quarantine` requires the exact B15
digest **and** the bytes at `6fe2a9973a1`, on the bound lane and command,
exactly once; its only possible disposition is
`transport-missing-clock-brackets`. No slot enters a statistic. All 20
other IDs must go through `protocol.py:validate_pair,validate_clock` and
the original idle/packet/launch gates before admission. No other missing
bracket can even be quarantined by this code. `primary.py:measurement`
binds the published overlay commit and source digest; `document` calls
**unchanged** `score.py:join,panels` on the original full frame. No
replacement estimate. It checks index 42 retains its prices with a null
observation and floor. Use frozen `score.py:measured_edit` and then
`splitx.check --track P` as for L. The only change to the independent
check is which receipt reader to replay for P. Upper bound on support:
20/25 overall, 3/4 under, 11/13 bare. No other evidence reclassified.

`PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/{test_primary,test_check,test_timing}.py`:
29 passed. Synthetic preflight refusals exercise the complete denominator,
changing bytes, adding brackets or duplicating the first attempt, missing
IDs, and dropping either lane's required clocks on each other ID.
Separate CPU-only `splitx.clock` transport check with a non-multiplexed
connection at 08:00:37–49 UTC completed two pairs of clock exchanges.
Those times are not a substitute for any acquisition clock. No new bare
device call while waiting. T13's one scheduled step pending for resources.

After approval and the actual acquisitions, run from `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools
python3 -B -m splitx.primary measure --write
# Publish all raw attempts, then replay the ledger and only then score.
python3 -B -m splitx.primary measure --at "$measure_pin"
python3 -B -m splitx.primary score --measure "$measure_pin" --write
# Publish score, then independently check every table.
python3 -B -m splitx.check --track P --at "$score_pin"
```

## B17 — transport record for T14 [before bare resumption]

T14 `APPROVED quarantine 00b833e26a79c720229b160390c54b5837e46769`,
issued 2026-12-17T08:07:07Z. R27–28 #26: immutable refusal only.
`graph/splitx/primary/transport.json` is a separate receipt keyed by the
eleven never-attempted IDs in B11 order. The failed connection used
default SSH connection sharing settings. Use a dedicated connection
(`ControlMaster=no`, `ControlPath=none`) for the rest of the bare lane.
This is a transport precaution, **not** a verified diagnosis. Each ID
uses the same locked child command as `tools/splitx/collect.py:run`,
under the same `splitx.clock` exchange. The permit and both endpoint
checks are unchanged. Neither the interrupted receipt nor the original
collector gets edited. Scheduled step untouched. The 110 combined CPU
tests and both forecast replays pass; L independent check still agrees.

## B18 — bare acquisition closed, scheduled job pending [before scoring]

T14 and R28 #26. Of the eleven B17 IDs, the first eight already had
complete file pairs at handoff. Only the last three lacked any attempt.
Ran those three, in order, using `fa491d85d1d:graph/splitx/primary/transport.json`
(`transport`, `collector`, `bare_resume_order`), not a second whole-lane
run. No repeats. All eleven passed `tools/splitx/primary.py:validate`,
`audit.py:idle` and `trace.py:verify` against B11. MI300X, reported HIP
runtime/driver 70226015, 2100000 kHz property; idle samples 132 / 900 MHz
(sclk / mclk), **not** effective clocks during the calls. First opening
to last closing exchange: 2026-12-17 08:08:21.559652–08:11:07.606532 UTC
on the workstation, compute begin/end 08:07:29.538929–08:10:15.424965.
The original B15 quarantine is unchanged. For the twelve bare attempts
including B15, `sha(encode(sorted(sha(encode(a)) for a in attempts)))`
is `088696d706101812325deba8e5259982b30cf2ff6ce8020a123f7083ef9e1a4f`
(`tools/graph_origami/evidence.py:sha,encode`). Support so far: **11/13**
bare including one gate refusal and the one transport loss. No score yet.

**Steering request (conditional, no resubmission now).** At 08:12:11 UTC
the one scheduled request from 07:57:44 remained pending for resources,
no scheduled receipts. At this handoff there is no matching local
`splitx.clock` client visible. The job may therefore fail on its opening
exchange. That would stop **before** creation of the begin file, let alone
a launch (`tools/splitx/collect.py:129–168`, `clock.py:exchange`). Do not
assume failure or disturb the job. **Only if** the scheduler shows it
terminal and the scheduled acquisition directory still has **zero**
files, please authorize one new allocation for the nine never-attempted
cases with the same P permit, `srun` resources, collector, lock and
clock exchanges, dedicated transport as in B17. Otherwise audit the
actual attempts. No lane changes, bracket repair, or redispatch. No
allocation while the job is pending, and no new allocation on silence.

## B19 — correction: a prior local timing behind an alias [CPU]

**Alert to steering and review-6.** The B1/B8 zero-hit result is true of
the submitted keys, **not every alias**. A release index in the soft
tier leads to an actual older outcome. Under T5 do **not** call the full
B12 panel kernel-disjoint from all earlier measurements. Keep the frozen
scores and all 35 rows visible. I will add a separate, explicitly post-hoc
local sensitivity excluding the entire affected macro, not a replacement
test. No new forecast, acquisition or choice based on a split timing.
No such collision in the primary object. The primary test stays fixed.

* `f117d96005a:graph/codex/measurements.csv:1004` (not the canonical
  `graph/measurements.csv`) records selection-check s0148. Source:
  `bench/gfx1201/results/fairpair_benchset_selection_gfx1201.csv:86`,
  BF16 TN 16×1216×512, index **4034** twice, 9.86051 and 10.8913 µs.
  One observation per arm, **different edit** (stagger conversion),
  not split evidence. `tools/codex_graph_evidence.py:321` records it as
  a proxy. Ledger 4 `197e589ca2c:tools/steer5/exposure_ledger.py:scan_csv`
  records the `pin` from the derived CSV as a soft local index; that row
  has no UID, symbol or tile. The previous B2 comparison covered 11 prior
  BF16 bodies from the narrower evaluation history, not this proxy.
* **Verified in B1's compiled release** (`graph/splitx/plan.json:panels.gfx1201.images`,
  `tools/splitx/register.py:frame,assembly`): this exact shape maps to
  4034 (`0uR2wMstU3Gl`). 4034 and **4119** (`0uR2wMsoWYjg`) have identical
  serialized records except `index`, `solutionUid`, `libraryLogicIndex`.
  Same symbol SHA-256 `9ef2bfbd4cf5…` and text `39987a643044…`.
  The historical CSV alone does not authenticate the old binary. Treat
  the exact shape/index match conservatively as exposure, not proof of
  identity across builds. The same body occurs on two measured near cases
  (`gfx1201-18fdb440ba76`, `gfx1201-2f7b4ca30721`). The wider macro
  `gfx1201|bf16|64|16|128` also covers 4116 and 4027: **four** measured
  cases on three UIDs. None of those four is a new confirmatory case.
* R26–28: expanding B1 to all same-object text aliases finds 41 local
  and 32 primary UIDs including the selected ones. Direct matches against
  the B1 history union, both ledger 4 tiers and demand A6 aliases yield
  only that one soft index. An index-only ledger needs a release join
  **before** exclusion by symbol, body and macro. The follow-up will
  publish the alias crosswalk and evidence rather than changing B1.

**T15 acknowledged.** `APPROVED reallocation d9b517295fbc6533ca48d8c51c3341aeb45a6b24`,
issued 2026-12-17T08:15:44Z. At 08:17:31 UTC the original allocation was
still pending. Only one follow-up, only if terminal and zero scheduled
files. Publish the scheduler record before scoring. Both forecast replays
and all 110 combined CPU tests still pass. No B12 data or model code has changed.

**Correction, T16 and reviewer R29.** The 09:30:00 UTC deadline is
only for the **untimed** B7 start, met at 07:42:04 UTC (B10). There is
no deadline on the nine timed starts. The terminal accounting record
and zero-file check are still required before any reallocation under T15.

## B20 — alias crosswalk for all registered cases [CPU, R30 #28]

`graph/splitx/aliases.json:panels,proxy` is an **additive exposure
correction**, not a new registration. Use the full `groups` for future
exclusions, not the surviving UIDs. From `polymorphic-tensile/` with the
B1 images, `PYTHONPATH=tools python3 -B -m splitx.aliases` reproduces
SHA-256 `d457b8dd6104e81c72abe55458256deff2bb8a3816955c18d8e27bab6dc32d77`.
`tools/splitx/aliases.py:prior,resolve,clusters,collision` check the
release inverse, every table symbol against its ELF text, exact shape
bindings, and the union of B1, both historical ledger 4 tiers and A6's
aliases. None of the 175 primary solution records matches a prior identity
key. Of 778 local records, 32 match an index, UID or symbol; only 4034
shares a registered body or macro. This reproduces reviewer R30.

| B1 main object | problems | selected UIDs | text groups | alias-inclusive UIDs | symbols |
|---|---:|---:|---:|---:|---:|
| gfx942 | 25 | 25 | 25 | 32 | 26 |
| gfx1201 | 35 | 31 | 28 | 41 | 34 |

`aliases.py:proxy` also resolves **all 308** distinct local indices in
ledger 4 via `tools/codex_review_r2pins.py:metadata`, including 93 with
two BF16 inputs across tables. Only 4034 has a B1 BF16 macro. This
uses the observed release mapping, not a claim that an old solution
index authenticates a historical binary. For example, s0142 at
`bench/gfx1201/results/fairpair_benchset_selection_gfx1201.csv:80`
reports 4314, not the scoped table's 4025 for 896×1×4096. The current
inverse places 4314 in a separate CU32 object with a 32×16×8 macro.
Do not silently substitute a scoped pick for a recorded one. The alias
lists are complete **within the B1 main objects**; they do not prove
absence of aliases across all products, other builds or unseen logs.

CPU `tools/splitx/test_aliases.py`: both tests pass, including an
index-only overlap despite a different UID and symbol. No change to
registration, original scores, model, acquisition or B16 overlay.

## B21 — local exposure sensitivity [post hoc, no new measurements]

**The full gfx1201 result is descriptive, not a demonstrated independent
replication.** B12 stands as scored, including the four flagged cases.
Dropping the two cases on 4119, or all four in the broader macro, still
leaves zero inside every interval for the combined model's advantage
over zero. Neither omission restores prospectivity. Do not substitute
these subsets for B12, apply them to gfx942 or count them as new edits.

Source: `graph/edits/codex-splitx-local-history.json:exclusions` links
the unmodified B12 score at `86ce461e8e5` and the B20 alias map at
`4f6e204f510`. Each subset retains the six original refusals, with
27/33 or 25/31 complete of those remaining; the original denominator
is still 35. B1 median absolute log errors, paired `all − zero` 95% CI,
signed rank of `all` and its weighted hits / resolved mass:

| omitted | unit | n | zero | all | gap [CI] | ρ | sign | magnitude |
|---|---|---:|---:|---:|---|---:|---:|---:|
| body | problem | 27 | .29550 | .20963 | −.08587 [−.13412,+.07414] | .487 | 15/24 | 2/23 |
| body | UID | 25 | .29550 | .25211 | −.04339 [−.12107,+.09430] | .444 | 13/22 | 1/21 |
| body | text | 24 | .27691 | .25611 | −.02079 [−.10799,+.09133] | .437 | 13/21 | 1/20 |
| macro | problem | 25 | .30435 | .20963 | −.09472 [−.14418,+.03180] | .524 | 15/23 | 2/22 |
| macro | UID | 23 | .30435 | .25211 | −.05224 [−.12979,+.06614] | .484 | 13/21 | 1/20 |
| macro | text | 22 | .29993 | .25611 | −.04381 [−.11861,+.05086] | .468 | 13/20 | 1/19 |

`PYTHONPATH=tools python3 -B -m splitx.sensitivity` replays B12 and the
two subsets using `tools/splitx/score.py:panel`, unchanged seed and draws,
then `check.py:table` against the independent reviewer (180 original +
72 subset comparisons). Gaps and ranks match review-6 R30 #28. B6 combined
suite: 113 CPU tests passed. T15–16: scheduled request still pending for
resources at 08:27:50 UTC, no new allocation and no primary scoring.

## B22 — distinguish an allocation from an attempt [T15–16, R33]

The first scheduled timing request was **pending**, one active request,
no timing directory, at 2026-12-17 08:35:57 UTC. No resubmission. This is
not a timing refusal. The B7 deadline applied to the untimed gate only.
The bare receipts remain bound by B18; R33 accepted B21, not a change
to either registered test. Keep R27 #26's exact index-42 refusal.

From `polymorphic-tensile/`, with the **original** job number from the
private `measure-P-scheduled.err` on the workstation:

```sh
ssh -o BatchMode=yes "$scheduled_login" "python3 -B - $job" < tools/splitx/scheduler.py
```

`tools/splitx/scheduler.py:accounting,inventory,snapshot` check the permit,
stage, exact request, submission time and same-name history, then count
all directory entries (including hidden and partial files). UTC here is
Slurm accounting and the login clock, **not** an attempt clock bracket.
Adding `--vacant` to the remote command requires exactly one terminated
request, no active request and zero entries. Run it afresh before acting;
neither an earlier absence of files nor an estimated start is authority.
The tool is read-only. If T15 applies, retain that snapshot and the
subsequent accounting with the receipts before any scoring. A second
pre-begin stop needs new steering. No change to the B11 drivers or B16
reader. `tools/splitx/test_scheduler.py`: eight CPU tests, 121 passing in
the B6 combined suite.

## B23 — interruption boundary and independent replay [CPU only]

T15–16 and review-6 R35 #26,28. `tools/splitx/test_scheduler.py:test_disconnect_either_side_of_dispatch`
feeds zero through three replies into the **frozen** `collect.py:bracket,acquire`
with a stub device. Losing either opening reply gives zero launches and
no files. Losing either closing reply leaves both files after one stub
launch, with no stored clock brackets. In the latter two cases B22
rejects reallocation even with a synthetic terminal job. This verifies
the file boundary, **not** which exchange failed in B15 or the condition
of a queued connection. The original scheduled job remained pending at
08:47:21 UTC with no entries. No new GPU calls.

Both forecast archives reproduced byte-for-byte (B8, B11); B18's twelve
bare attempt digests still give `088696d70610…`, with all eleven B17 IDs
in order. `8b085210226:tools/codex_review_split6.py --measure d04d7e9ee1e
--aliases GFX1201_DIR GFX942_DIR` independently replayed the primary
permit and interruption, 29 local pairs and both B21 masks. The review
script takes `--measure-primary` once the **complete** P archive is
published. No P score computed. B6 suite: 125 passing; Ruff clean on
`tools/splitx/{scheduler,test_scheduler}.py`.

## B24 — one reallocation, no repeated attempt [T15–16, R36]

`graph/splitx/primary/reallocation.json:vacant,submitted` records both
checks on December 17, 2026. The original 07:57:44 UTC request started
at 08:59:27 and failed at 08:59:28 (Slurm exit `1:0`). At 09:04:26 the
scheduled timing directory existed but had **zero entries**. No active
request. This is a failed allocation, not a failed GEMM. The cause is
unknown. The read-only `57dd2df965e:tools/splitx/scheduler.py --vacant`
check passed on the original request immediately before submission.

Slurm recorded the **one** authorized follow-up at 09:04:28, pending
at 09:04:59. These are scheduler times, not attempt clocks. Kept the
P permit, original `srun` arguments, staged B11 collector, GPU lock and
nine scheduled IDs in plan order. B17 dedicated SSH transport, with
`tools/splitx/clock.py:exchange` kept alive in this session while queued.
All twelve staged files (including probe, freeze and gate) checked by
SHA-256; `tools/splitx/primary.py:contract` also replayed the permit and
published drivers. 38 CPU tests passed (`test_scheduler`, `test_primary`,
`test_timing`). No scoring or change to the B15 refusal.

**Do not submit again.** Read B22's two-request history using the
original job number. Check the private `scheduled-B24-T15/` log and
exit status. Retain the final accounting with the receipts. A second
pre-begin failure requires steering. T16 and R36 #32: no cutoff on P
timing. The other study's untimed cutoff is unrelated.

## B25 — archive attempts before the refusal overlay [CPU]

T17/17a accepted B24. The transport check was at 09:10:07 UTC, not
09:10:23 (review-6 R37 #33). That check is not an acquisition timestamp.
The clock client stays in the session's own dedicated window; the second
request was pending at 09:12:57 scheduler UTC with zero files.

`tools/splitx/raw.py:history,receipts,archive` adds a separate publication
step for normal completion. It checks final accounting against both B24
requests, the B18 digest over all twelve bare attempts, the complete
ordered nine scheduled identities and both clock exchanges. It neither
applies the refusal nor reduces timings. A different history, diagnostic,
partial collection or additional unbracketed attempt stops this path:
preserve the actual files for review, never rerun. No changes to the B16
reader, B11 drivers or experiment. The B6 suite passed 127 tests including
`test_raw.py`'s synthetic mutations. Both forecast archives replayed exactly.

On completion, record B22's final snapshot, fetch the full scheduled
directory into `~/pt-data/codex-splitx/runs/measure/`, then from
`polymorphic-tensile/`:

```sh
export PYTHONPATH=tools
python3 -B -m splitx.raw --write "$final_snapshot"
# Commit and push graph/splitx/primary/raw.json before making decisions.
python3 -B -m splitx.raw --at "$raw_pin"
python3 -B -m splitx.primary measure --write
# Commit and push measure.json; check the raw list byte for byte.
python3 -B -m splitx.raw --at "$raw_pin" --measure "$measure_pin"
# Continue B16 from splitx.primary measure --at. No prices recomputed.
```

## B26 — elapsed-time check before raw publication [T18, R39 #34]

Reproduced the reviewer's synthetic failure at `019d5406e64`. Two
independent checks passed even though a **193 s** workstation span
could not fit inside a **60 s** job. No real acquisition used. The
second request was pending at 09:22:13 UTC, zero scheduled files.

`tools/splitx/raw.py:receipts` now calls `history` and requires
`0 < lower ≤ job duration + 2.000001 s`. The lower bound is the last
closing **left** workstation timestamp minus the first opening **right**
workstation timestamp. This already removes both endpoint exchange
widths. The `<15 s` exchange limit (`tools/splitx/protocol.py:validate_clock`)
is not extra slack. The job duration is end minus start on the scheduler
clock. All comparisons use integer microsecond precision.

**Tolerance fixed before acquisition, not estimated from the panel.**
Assume a common rounding or truncation convention within each clock.
Subtracting two timestamps can then lose one tick per clock: one second
for `tools/splitx/scheduler.py:stamp`, one microsecond for
`tools/splitx/protocol.py:utc`. Allow one more tick of the coarser clock
for relative drift over the entire four-minute allocation. This last
second is an audit allowance, not a measured clock bound. No absolute
offset is assumed or recovered. Passing is necessary, not proof that
two clocks agree or that timestamps alone identify the allocation.

`tools/splitx/test_raw.py:test_r39_elapsed_lower_bound` rejects 193 in
60, accepts 193.000001 in 191 with 14 s outer widths, and rejects one
microsecond more. The raw record will expose both durations and the
tolerance in `elapsed_us`. B6 suite: **128 passed**. No change to device
code, attempts, B16 overlay or scoring. Use B25 commands as written.

## B27 — what the gates and switches distinguish [CPU replay]

Review-6 R46 #36–39. The untimed checks **do** cover USO1 at g>1,
but not OFF versus ON at a fixed g>1. Both handles and descriptors set
mode 1 (`tools/splitx/probe.cpp:Arm::Arm`). Each accepted problem passed
the exact product and bitwise row and column checks on both the clamp and
split arms, twice with different poison fills (`Arm::gate`,
`tools/splitx/trace.py:verify`). No claim of equal arbitrary outputs
between reduction orders. Gate coverage is not timing support.

Join `graph/splitx/plan.json:rows` by ID to `primary/gate.json:passed` and
`primary/freeze.json:forecasts` in the same directory. Last two columns
count problems whose frozen `all` and `fixup` percent changes are exactly
equal or opposite in sign, respectively. Neither arm has a zero price.

| arch | g | passes | UIDs | text bodies | equal | opposite |
|---|---:|---:|---:|---:|---:|---:|
| gfx942 | 2 | 17 | 17 | 17 | 13 | 0 |
| gfx942 | 4 | 4 | 4 | 4 | 1 | 0 |
| gfx1201 | 2 | 27 | 23 | 21 | 15 | 5 |
| gfx1201 | 4 | 6 | 6 | 5 | 0 | 1 |

Thus **no primary sign statistic can distinguish the two switches**;
their magnitudes can differ. All six local disagreements predict a
speedup under `all` and slowdown under `fixup`. These are facts about
the frozen prices, not a new test or a choice of switch. Only the pooled
gfx942 UID `all` minus zero gap is confirmatory. R43's independent
`0ac440909a5:tools/codex_review_split_tables6.py L 86ce461e8e5` reproduced
the descriptive local result, including the five populations and 29/35
complete cases. R40 closed #34 on B26. No primary score yet.

**Limit on attribution, before P scoring.** Review-6 R47
(`f0ec6c8cd84:notes/codex-review-6.md`) points out that the two switches
can be indistinguishable even in error. Recomputed from the same B27
join, excluding only B15 among priced P cases. For each case let `a`
and `f` be `log1p(delta_pct/100)` for `all` and `fixup`. For any observed
log ratio `y`, the absolute difference between their losses is at most
`|a−f|` by the reverse triangle inequality. The maximum bound holds for
the two medians too: changing every element by at most that amount cannot
move either middle order statistic farther. This applies to any nonempty
matched subset, including a paired resample.

| gfx942 | remaining prices | max absolute price gap (pp) | upper bound on absolute median loss gap |
|---|---:|---:|---:|
| under | 3 | .00143 | .00001867 |
| near | 12 | 29.23139 | .190035 |
| full | 5 | .63306 | .005248 |

Bounds rounded up. In particular the underfilled cases cannot identify
a meaningful incremental effect of the extra switches over `fixup` on
this metric. This does **not** constrain `all` versus zero. No timing
value or revised threshold enters the calculation.

## B28 — scheduled acquisition and raw publication [T17–18, R48]

**Both requests are terminal.** `graph/splitx/primary/raw.json` SHA-256
`0a1219eecc3c91ebb41b2f6fe07edd9ef527f06f8f1c2547017667e5eef5e398`
contains all 21 attempts, no decisions or scores. The B24 proof at
`45eb9e4e1f3` gives the first failure and zero-file check. The second
request ran **10:58:29–10:59:07 UTC** on December 17, 2026, completed
`0:0`. At 10:59:13 the scheduler reported no active request and the
directory had exactly 18 files (`raw.json:accounting`). No third job,
substitution or retry. T16: the 09:30 cutoff was for B10 only.

* B24's exact `submitted.command`, B17 transport, T13 permit, locked
  B11 collector. All nine in `reallocation.json:scheduled_order` have
  attempt 0 and two exchanges. Workstation outer bounds 10:58:31.087066
  to 10:59:06.874178 UTC; compute begin through end 10:58:31.338854 to
  10:59:07.037587 UTC. B26's lower bound is **35.667229 s** in a 38 s
  allocation, inside even without the 2.000001 s allowance. See
  `raw.json:elapsed_us,attempts` and `tools/splitx/raw.py:receipts`.
* Scheduled MI300X, HIP runtime/driver 70253211, 2100000 kHz property,
  all 18 idle samples 132/900 MHz (sclk/mclk). Not pinned or evidence of
  effective clocks in the kernel. Runtime differs from bare (B18).
* The twelve bare attempts match B18's digest, including B15. Across the
  twenty bracketed attempts the earliest opening is 08:08:21.559652 on
  the workstation and 08:07:29.468380 on the compute clock, both after
  the T13 approval and P permit. No brackets inferred for B15. Run B25's
published replay before the B16 refusal overlay. No P score yet.

## B29 — primary decisions and clock limitation [T19, R49 #26,34,40]

Both `tools/splitx/raw.py --at` and the independent
`0ac440909a5:tools/codex_review_split6.py --raw-primary` verified B28
`85675565a4c`, including both durations. T19 confirmed the archive.
`PYTHONPATH=tools python3 -B -m splitx.primary measure --write` applied
only the approved `00b833e26a7` reader. `graph/splitx/primary/measure.json`
SHA-256 `79a6f97e992a70a1ab57a29ae464c9298eab9c5075f721229f6cf05412218f12`.
The canonical attempts list hashes to `d675c4173792…` in **both** files.
No reconstructed exchanges or additional exclusions. Index 42's exact
digest remains the sole transport refusal. B4's four status-3 cases had
no timing. Twenty paired receipts (640 slots) pass the launch, packet,
workspace and idle checks in `tools/splitx/primary.py:decisions` and
`tools/splitx/trace.py:verify`. Bare 11/13, scheduled 9/12, total **20/25**
distinct UIDs. Under 3/4, near 12/12, full 5/9. No P score yet.

**The clocks are not synchronized.** Recomputed R49 #40 from B28
`attempts[].end.clock_brackets`. For each exchange subtract `device_node`
from `[workstation_start, workstation_end]`. Opening and closing offset
intervals are disjoint on **9/9 scheduled and 4/11 bracketed bare**.
Scheduled index 34: [−1.666035, −1.590641] s to [−.065059, −.005312] s,
a 1.525582 s gap. No constant offset explains those observations. Cause
unknown. B26 checks allocation plausibility, not synchronization. The
ordered exchanges and same-clock bounds (`tools/splitx/protocol.py:validate_clock`)
stand. The paired durations come from HIP events, **not UTC subtraction**
(`tools/splitx/probe.cpp:371–401`). No correction, exclusion or rerun.

## B30 — MI300X result: cross-kernel loss gap confirmed, no speedup [measured]

**The registered test passes.** On 20 distinct incumbent UIDs, median
absolute log error was **.23201** for combined Origami (`all`) versus
**.38376** for zero. The paired gap was **−.15175 [−.40385, −.07681]**.
The upper 95% bound is below zero, B1's only confirmation criterion.
This is evidence for a better prediction of the **cost** of splitting
in this sample. It does not reproduce the underfilled speedups in STRUCT.

**All 20 observed changes were slowdowns**, +6.14% to +234.83%.
Median change +46.81%, versus +20.90% predicted on these 20 (B11's
+20.85% includes index 42). Every `all` prediction **understated** the
observed latency change by more than that case's floor. The model ranked
the costs well but did not predict their sizes to measurement precision.
On this one-sided support even a constant positive sign would hit 20/20.

Source: `graph/splitx/primary/scores.json:rows,panels.gfx942,primary` and
`graph/edits/codex-splitx-measured.json:rows`. B28 `85675565a4c` and B29
`9064da5d79b` passed `splitx.raw --at RAW --measure MEASURE` and the
published B16 replay. All 21 attempts identical. Independent
`0ac440909a5:tools/codex_review_split6.py --raw-primary RAW --measure-primary MEASURE`
also passed. `PYTHONPATH=tools python3 -B -m splitx.primary score --measure
9064da5d79bb6ac1ff6780d3a58bbf34a868db8b --write` uses the unchanged
B11 scorer. No repricing. Four gate refusals and one **priced** transport
refusal (index 42, `all` +9.05%, null observation) stay in the planned 25.

### Paired results

Median absolute log errors. Gap = `all` minus zero with paired percentile
95% CI. Signed Spearman rank and direction hits for `all`. Other than the
first row, these are descriptive. The units coincide one-to-one; sorting
the three key sets differently changes finite bootstrap draws, not the
point estimates (B1: 10,000 draws, seed 5105).

| unit or UID subset | n | zero | all | fixup | P3 | rounds | gap [CI] | ρ | sign |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| UID | 20 | .38376 | .23201 | .24534 | .45063 | .56919 | −.15175 [−.40385,−.07681] | .932 | 18/20 |
| problem | 20 | .38376 | .23201 | .24534 | .45063 | .56919 | −.15175 [−.40729,−.07681] | .932 | 18/20 |
| text body | 20 | .38376 | .23201 | .24534 | .45063 | .56919 | −.15175 [−.40801,−.07681] | .932 | 18/20 |
| under | 3 | .06167 | .32752 | .32750 | .87640 | .75481 | +.26585 [−.49199,+.26792] | 1.000 | 1/3 |
| near | 12 | .68833 | .30130 | .39178 | .71808 | .68833 | −.38703 [−.43020,−.17102] | .825 | 12/12 |
| full | 5 | .32570 | .17523 | .17523 | .28261 | .32570 | −.15046 [−.20155,−.07943] | .900 | 5/5 |
| bare | 11 | .40433 | .24442 | .27108 | .42954 | .47262 | −.15990 [−.42134,−.03567] | .909 | 10/11 |
| scheduled | 9 | .35738 | .18361 | .18705 | .84009 | .71090 | −.17376 [−.45739,−.05538] | .967 | 8/9 |

* **Resolution is not accuracy.** All 20/20 pairs exceeded twice their
  mirror floor: 100% resolved for both direction and magnitude (20/25
  documented among planned, no inference on missing cases). Direction
  accuracy 90% [75%,100%]; within one floor **0/20** for `all` and each
  other arm. A bootstrap of all misses is degenerate, not a population
  upper bound. Floors .47–4.48 pp, median 1.68 pp; ≤5 pp leaves all 20.
  Median sample SD of block ratios 3.61 pp. Every change also exceeds
  one SD (human review, not a release gate). Maximum host/event ratio
  .8532 bare, .5984 scheduled; no slot ≥1. Not a stall or clock test.
* **Switches.** Stock projects zero everywhere (`dp_gsu_unmodeled`),
  so its gap is [0,0] and rank undefined. `fixup` alone also beats zero
  descriptively: −.13842 [−.33027,−.05335], ρ .937, 18/20 signs. As B27
  shows, sign does not identify the additional switches. P3 signs 8/20,
  ρ −.400; rounds 0/20, ρ .206. `all` minus P3: −.21862, UID interval
  [−.55412,−.10907], problem [−.55412,−.11090]. Secondary comparisons
  do not promote a new arm or establish a general superiority claim.
* **Where the gap comes from.** Near and full grids (all g=2) had
  median slowdowns of +99.09% and +38.50%, predicted +31.20% and
  +19.58%. Rounds gives zero on both groups. All five full cases sit at
  T=S; these data say little about strongly oversubscribed grids. The
  two lanes differ in runtime and cases; within-lane results agree in
  direction, not a randomized environment comparison (B18, B28–29).

### Underfill and the graph

Underfill is **underpowered**: three of four planned UIDs; B1 approximate
minimum detectable log gap .733, versus .284 on the pooled 20. Its two
K=6144, g=4 predictions of a speedup were both wrong. Index 95 forecast
−6.32%, measured +6.36% (floor 1.70 pp); 97 forecast −23.50%, measured
+6.14% (.69 pp). Index 113, K=576, forecast +63.56%, measured +234.83%
(1.08 pp). The perfect three-case rank is not evidence of sign accuracy.
Likewise B12's five measured local underfilled cases gave no resolved
speedup, four resolved slowdowns. Do not pool them or extrapolate to the
longer-K, g=2, FP16 STRUCT cases (B13).

`graph/edits/codex-splitx-measured.json` adds evidence to
`graph-core-uso1-split`, not a new scheduling policy. Adding
`SummationSplit` on the same USO1 kernel changes `GRID_FILL`,
`REDUCTION_TRAFFIC`, `EXTRA_LAUNCH` and `SPLIT_OVERHEAD` together;
`WORKSPACE` remains a prerequisite (B4). The **joint** cost often has
useful predictive structure even though counting rounds alone misses it.
The experiment does not isolate a physical bottleneck, validate the
size of any one edge, or license replacing the unsplit incumbent. These
are scoped BF16 TN Equality picks, not the full library's global ranking
(B2). No product fix, alternative kernel, re-fit or follow-up sweep.

## B31 — final replay [CPU only]

From `polymorphic-tensile/` with the published commits available:

```sh
export PYTHONPATH=tools
python3 -B -m splitx.raw --at "$(git rev-parse 85675565a4c)" --measure "$(git rev-parse 9064da5d79b)"
python3 -B -m splitx.check --track P --at "$(git rev-parse ce9c0a57054)"
python3 -B -m splitx.check --track L --at "$(git rev-parse 86ce461e8e5)"
python3 -B -m splitx.sensitivity
```

`tools/splitx/check.py:check,table` matched the paired reductions and
252 primary and 180 parallel method × unit × reference comparisons.
These are checks on **20 and 29 pairs**, not additional observations.
B30 score SHA-256 `e3fe988afcdbe56b431501d5347f717ce3d0e5831e45511890c0e2aed6f114f9`;
measured graph `c2ff3a8f80b3449e2c98a356dcf0ac1a4a9bfb641734eb4164e6146f397bd52b`.
`0ac440909a5:tools/codex_review_split_tables6.py P ce9c0a57054`
independently reconciled the graph and all seven populations. B6 suite:
128 passed. Review-6 R51 (`e43b9e82c86:notes/codex-review-6.md`) closed
the B15 disposition and clock questions. Approval ordering uses the
workstation timestamps only, not conversions of compute times. Steering
T20 verified B29 and T21 accepted B30. No new device runs.
