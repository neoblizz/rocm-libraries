# Phase 11 independent review — December 17, 2026

Paths relative to polymorphic-tensile unless prefixed by shared/ or projects/.
S1 contract: CPU audit only. Reconstruct registrations and launches, verify
receipt chronology and commitments, then replay scores from released data.
No new prediction, optimization, dispatch choice, timing or label release.
Publication observations are upper bounds, not Git author dates. Pool time
needs the offset in dfcad6a9bee:notes/claude-steer-11.md:S0.

## R1 — FP8 cannot identify the pressure edge under the frozen rule

Verified before registration: tools/busyrate9/reduction.py:pressure returns
None unless cell.dtype is f16 or bf16. See tools/ga3_10/forecast.py:121
and b0309d26486:notes/codex-cover11.md:C1. Under this rule the X1 GA3
Fp − F0 contrast in dfcad6a9bee:notes/claude-steer-11.md:D2 must be a
structural zero. Treat it as a vector equality control, not evidence for
or against transfer. Predeclare the native bill versus zero-change as
the informative accuracy contrast. Do not alias FP8 to half to activate
pressure or choose a new primary after seeing results.

## R2 — reconcile the comparator and empty sampling frame before drawing

c40d280a469:notes/codex-eval11.md:E1 proposes F2+GA3 minus F0 on
GA2c, whereas steering D2 specifies minus Fp. These arms are not in
general interchangeable (notes/codex-review-11.md:R37). Lock one primary,
the restrictions and the other contrasts before timing. E2 reports no
remaining L-eligible GA2 additions. Freeze any broadened frame with a
separate regime name and exclusions; do not relax identity, reuse an
exposed body, or count an empty cell as confirmation. D3 requires A
registered before timing GA2c and all open forecasts published before
reveal, even if a panel's own forecast is already frozen.

**Disposition before timing.** c33e6a87947:notes/claude-steer-11.md:S2
adopted R1 (D7: GA3 Fp versus zero with exact F0 equality) and R2
(D6: GA2c withdrawn; other GA2 strata are secondaries, not confirmation
in the exhausted regime). Do not report GA2c as run.

## R3 — S1 and source ledger reconcile; not launch coverage

Verified `python3 -B tools/review11_census.py` against dfcad6a9bee and
f504201acb3. `tools/review10_census.py:audit` verified 859 source hashes;
`tools/review11_census.py:reconcile,check` re-aggregated the ledger receipt
(`orchestration/ledger/ledger.jsonl:cover11-baseline`, artifact SHA-256
47396e4cc5b985638a27fcc7967d0b9b2807c9c5721bd4f88de9938c31549505),
496 baseline strata and all 33 `graph/steer11-abi-census.json` groups
(262 files, 26,107,516 keys). Counts from ProblemType and solution entries:

| Gate | Files | YAML entries | ExactLogic keys |
|---|---:|---:|---:|
| Baseline | 30 | 21,601 | 6,130,048 |
| Scalar AB without CD | 47 | 50,892 | 13,689,790 |
| Scalar AB with CD | 32 | 34,952 | 9,316,625 |
| Vector AB without CD | 5 | 5,371 | 1,450,691 |

X1 adds at most 79 files, 85,844 entries and 23,006,415 keys. Distinct
screened files, built releases, gated bodies and timed incumbents need
separate denominators. The 180 CU variants are not 304-CU evidence.

## R4 — correct S2 traffic units and distinguish native support

At equal shape and split, FP32 partial bytes do not change with A/B
precision. Their ratio to logical A+B bytes doubles, not quadruples,
from two-byte to one-byte operands (c33e6a87947:notes/claude-steer-11.md:D7).
This is arithmetic, not a prediction of transferred bytes. At
aae621c0749:shared/origami/src/origami/gemm_extensions.cpp:474 the native
pressure API rejects FP8. Frozen Fp = F0 requires a deliberate baseline
path, not native pressure support. A separately measured profile would
be a new secondary. S2 heading postdated my first origin observation
(20:08:57 PST); timestamp corrected in 760cbab1e54.

## R5 — P1 exact, conditional on the serialized GA3 path

Verified with the device hidden: `orchestration/bin/ptq check-frozen`
on the four `graph/eval10/*-release.json` receipts and `python3 -B -m
eval10.report` for E/G/L/L2 reproduced published scores. Extracted only
90d06a53960:tools/{graph_origami/gsu.py,add11} onto PYTHONPATH with the
archived aae621c0749 binding per `notes/codex-add11.md:A2`. All 15 tests
passed. `tools/add11/adopt.py:replay` matched the entire parsed record
1df0c28938f:graph/edits/codex-add11-p1-adopt.json. E/G/L/L2 checked
1,012/1,512/1,886/3,974 GA3 endpoints, preserving 57/13 GA2 rows on L/L2.
G's 256 forced sensitivities are not primary. This is archived parity,
not four new validations; E was exploratory. `tools/graph_origami/gsu.py:
validate,endpoint,predict` binds both packets via `tools/perfwave9/protocol.py:
validate`, prices T minus S once on the same recipe and does not add M.
The default is for the new `tools/origami_eval.py:main` gsu subcommand,
not stock Origami, deployment or selection. 750 W is a caller assertion,
not telemetry. Initial masked `orchestration/bin/ptgate smoke`: 33 suites,
893 tests, zero failures (149 s). R1–R5 sent to steering.

## R6 — through-L2 exclusion set exact; distinguish empty strata

`python3 -B tools/review11_panel.py` independently reconstructs the
published `f3e3214129a:graph/eval11/history.json` identities. The union
of UIDs, symbols, ELF body hashes and problems is 55,092 tokens with
no missing or extra tokens (macro geometry is not identity). The book
includes multiple architectures: 9,584 of 10,922 problems have the gfx942
prefix. `tools/review9_panel.py:prior,inspect_table` uses the phase 5–7
ledgers, waves, calibration, prior panels and six device releases. Separate
`tools/review9_panel.py graph/eval10/l2-plan.json` checked 102 images,
2,000 distinct L2 rows and zero collisions before adding L2. This does
not yet establish disjointness of an undrawn panel. E3 in
`f3e3214129a:notes/codex-eval11.md` proposes a *different* GA2 frame
with at most seven distinct problems. Do not extrapolate that to batch
or large-dimension cells without observations, or to L's empty GA2c.

## R7 — TypeH source keys are neither bodies nor shapes

Verified 1540589fcf9:tools/cover11/inventory.py:index_table's TypeH
counts independently. Decoded four mapping tables with
`tools/codex_review_library.py:read,unbundle`; matched every serialized
index via libraryLogicIndex to its YAML SolutionUID and every ExactLogic
key to a release pick (`projects/hipblaslt/library/src/amd_detail/rocblaslt/
src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased/*_F8NHS_BH_BiasSH_HAS_SAB_SAV_UserArgs.yaml`).
4,369 UIDs, 2,089 distinct ELF texts, 1,164,578 keys but 320,770 distinct
M/N/batch/K tuples. All serialized ProblemTypes agree within table,
FNUZ → half, scalar AB, no CD. Close exposed proof aliases across the
expanded release set before drawing. Not a live gate. R6–R7 sent.

## R8 — exposed P3 census and pilot chronology

First seen on origin 20:17:52 PST: e3ea9f4f04e, `graph/edits/codex-add11-traffic-forecast.json`
SHA-256 640b2bd5a3a9b700507b7312ab551b87254f03a054c254b45b5d8951bcda6649
matches `orchestration/ledger/frozen.json` and binds the jobs. Archived
`traffic-pilot1:result/start.json` records that commit and digest on GPU 0,
04:20:30.016 UTC Dec 18 by the pool clock (about 20:21:22 PST corrected).
Independent join to `graph/perfwave9/e-plan.json`, `graph/eval10/{f,g,l,l2}-plan.json`
and all five packet TSVs: all 2,648 unique exposed 1→2 bodies exactly,
E/F/G/L/L2 128/111/128/707/1,574. Checked every main control split,
packet hash, width, grid, UID/body and predicted write/read/post delta.
With P=4MNB, 2,467 GA3 predict P both ways, 181 GA2 predict 2P written
by main and read by one helper. Hypotheses, not observations. The EA
supplement in d41ffb900e6:notes/codex-add11.md:A5 is **after** the pilot;
exclude its eight cases from the supplemental denominator. Request counts
alone are not HBM bytes. No PA or fresh timing inferred.

## R9 — archived WGM attribution and target boundary

Replayed `9f7ce70e870:tools/cpu11/attribute.py:inputs,record` with its
`graph/cpu11/wgm-work.jsonl` and pinned archive. Both attribution.json
and `graph/edits/codex-cpu11-wgm.json` reproduce byte for byte: 240 multi,
24 secondary, 96 single, 109/29 flat lower-model rows on the primaries.
An issue-only counterfactual on multi is retrospective; residual is not
a causal locality fraction. No new price or GPU timing. Independently
downloaded all six raw files at LLVM 7e97a27c1db257c2e994ca5122b5c7fecd121332;
SHA-256s match `28664e5d8eb:tools/cpu11/gfx1260.py:SOURCES`. Checked
`GCNFeatures.td:2809–2821` against `handoff/origami-gfx1260/0001-target.patch`:
addressable LDS 327680, allocation/encoding units 2048, 64 banks, VMEM
line 128. Do not infer usable LDS capacity, bandwidth or L2 line size.

## R10 — X1 proofs are exposed, not independent problems

`python3 -B tools/review11_packets.py 56148676e8a x1a proof1` and
`... 2aa8f7a9d60 x1b proof2` independently rebuilt every argument word,
including AB/CD pointer tags, grid, helper and job digests. Reparsed raw
transcripts against `graph/cover11/x1{a,b}-gate.json`: 46+56 packets,
6+8 batches, 144+168 checks on GPUs 6–7. 18+21 distinct bodies, **not**
39 distinct shapes: all 21 second-set problems already appeared in the
first set. These are deliberately exposed ABI checks. Exclude both sets.

## R11 — A registered; chronology and disjointness

Observed cd3f096fb2b by 20:23:38 PST, opening A. Registry replay command:

```sh
python3 -B tools/review11_panel.py 759105375c4:graph/cover11/x1a-plan.json \
  56148676e8a:graph/cover11/x1b-plan.json cd3f096fb2b:graph/eval11/a-plan.json
```

Raw A SHA-256 f702986ac7c1205d57e185281543be81524d7882e963f7a2cf0476b982a9d5c3.
Matched all 310 serialized incumbent picks and schedules. No duplicate or
prior UID, symbol, body or problem including both proof pools and R8.
287 GA3 single + 16 GA3 multi + 7 GA2 single. Report **16**, not the
17 in the joint draft: `tools/eval11/additions.py:sequential` fixes single
membership first. No evidence of price selection. The plan's top-level
seed 9421101 is not the inference seed: `primary` specifies 11001,
10,000 draws, PA minus Fp on GA3, PA minus F2+GA3 on GA2. Restrictions
in `secondary` predate timing. No claim on unrepresented GA2 cells.

## R12 — A blind gate matches; not timing authorization

`python3 -B tools/review11_packets.py 5a2de7075d4 A a-blind1` rebuilt
627 packets (620 mains + 7 helpers), SHA-256
940806d81c4b768568eaa6ef139887eb1ae2a33e76e86e3de5fcc25502e4aa8a,
all ST commands and all 33 hash repeats. Compared raw batch and stdout
hashes, PICK/BIND, SPACE, PACK, GATE, calls and end markers against
`graph/eval11/a-gate.json`. 23 batches, 155 cases each on GPUs 4/5,
2,480 checks repeated within arm, zero timing slots. R10/R12 verify
750 W caps, consistent SKU array, clocks present at boundaries and idle
exit receipts. They do not require S and T outputs to match each other.
R8–R12 sent to steering. No open-panel outcomes in this review.

## R13 — publication before the EA supplement; correct idle wording

The remote-tracking reflog for d41ffb900e6 records a fetch by 20:22:49
PST. `traffic-part01-1:result/start.json` carries that revision and
04:22:14.659 UTC Dec 18 pool time. The three brackets in
`b7d030a9b55:graph/add11/pool-clock.tsv` all give a local lead ≥52.205 s.
Using that offset puts start at 20:23:06.864 PST or later, over 17 s
after the fetch. My periodic observer alone (20:23:13) would not prove
it. This is a cross-clock estimate assuming stable skew, supported by
the staged commit, not a new timestamp. S5 in 233a682bd1f:notes/claude-steer-11.md
should say first **sampled** busy, not first work at 20:24: the pilot
started about 20:21:22 (R8). One-minute sampling misses short runs.

## R14 — gfx1260 target is a resource mock, not priced hardware

Verified 28664e5d8eb:handoff/origami-gfx1260/*.patch on a separate
`git archive 268675db651 shared/origami`. Applied all three patches
with whitespace errors fatal. Device hidden throughout. With the CMake
flags from `tools/cpu11/replay.sh:gfx1260` (specifically
ORIGAMI_BUILD_TESTING=ON; my first configuration with BUILD_TESTS
found no tests and does not count), 31 assertions in 2 target tests,
255/255 CTest with `--no-tests=error`. The compiled `tools/cpu11/mock.cpp`
on input `32 128 229376 1020 8 1` returned four waves, 229376 bytes,
55/55 distinct in-range coordinates; fake device pricing refused. LLVM
`AMDGPUBaseInfo.cpp:1240,1417` distinguishes mode-limited allocation and
architectural VGPR addresses. Do not advertise target launchability.
R13–R14 sent. History scan `tools/review9_history.sh` clean at 2aa8f7a9d60,
d41ffb900e6, 5a2de7075d4, 28664e5d8eb, 233a682bd1f and 0331d7d7d5f.

## R15 — CPU11 DONE at 9c3ef857160, scoped to CPU evidence

Verified R9/R14 plus `tools/cpu11/patterns.py:replay,edits` at the final
revision. Supplied that revision's mock and unpriced-target record as
inputs; `graph/cpu11/uso.json` and `graph/edits/codex-cpu11-{uso,uso1260}.json`
match byte for byte. Both enable flags false. The timed archive counts
are 353+192 WGM receipts and 356+264 USO receipts under `graph/gfx1201-10/`.
`notes/codex-cpu11.md:C` correctly distinguishes five full-confirmation
passes from **one** strict two-run diagnostic (r228). Its measured forced
column word 0x02200001 differs from the conditional host 0x02040001;
the latter has no measured recovery. Do not promote this or the packed
two-axis alternatives. No GPU use indicated by the new code or committed
receipts; this does not prove absence of unlogged activity. The portable
series is committed; product tip 1b34d993faa verified locally, not a
claim of remote publication. `sessions/codex-cpu11/STATUS.md` reports
906 masked smoke tests; history rerun at the DONE tip gave zero flags
and the expected base. Communicated to steering at 20:37 PST.

## R16 — harden L4 registration and endpoint consistency before labels

Sent at 20:47 PST. D12/D13 (`d5525ca2f1a:notes/claude-steer-11.md:S7`)
lock L4's primary based on whether a qualifying profile is published
before registration. At d3f1d2ab19f, `tools/eval11/extensions.py:calibration`
checks ancestry and nonempty JSON, not that the argument is a matching
calibration. A nonempty census could satisfy this test, while a bare
ancestor could request fallback despite an existing profile. Require
the specific profile, payload schema, pressure/fill support, hash and
publication witness; lock implementation before the earlier labels.
`tools/eval11/release.py:check_identity,project` check Fp/F0 endpoint
and delta equality but not that the vector equals 100 × (T/S − 1).
Recompute it from the serialized pair's endpoint cycles before dispatch.
These are guard gaps, not evidence of a bad forecast. D11 requires both
L3 forecasts unless a withdrawal is recorded before timing.

`python3 -B tools/review11_packets.py 9fa39b1c1dd x1c proof3b` also
verified 25 exposed cases, 63 packets, 7 batches and 200 untimed gates.
Use proof3b: `notes/codex-cover11.md:C10` records an earlier idle-check
refusal on proof3, not a row-level rejection or a measured trial.

## R17 — R16 guards repaired; X1 proof stage complete

`388d1e084a0:tools/eval11/release.py:check_identity,project` binds launch
digests and requires exact recomputation of transmitted ratios.
`tools/eval11/calibration.py:decision,check_at_issue` adds live origin,
profile and receipt validation. Check the actual witness again at L4.
`tools/review11_packets.py d711bbb93e6 x1d proof4` and `... dcde717abdf
x1e proof5`: 29+23 rows, 75+61 packets, 232+184 checks. Across X1a–e
that is 116 bodies, 301 packets and 928 checks. This establishes proof
coverage only, not 116 distinct problems or the size of L3.

## R18 — P3 accounting and PA arithmetic verified before disclosure

`python3 -B tools/review11_prices.py` verifies ed26ddb0dcc's P3 case
IDs and data digest, A's forecast registry, packet digests, price inputs
and output vectors. 2,626/2,648 valid in `graph/add11/traffic-observed.jsonl`;
20 GA3 and 2 GA2 invalid preserved. Launch = median of 45 control
medians, 3.092875083 µs; rate = 2.25 × 256 MiB / (consecutive − twice
control) from `graph/busyrate9/stream.json:stream_us[-1]`, 3,733,587.211
B/µs. The live traffic diagnostic is not a GEMM-derived rate. It does
not identify overlap or prove all partial bytes traverse HBM.

Observed add11 9130e06b68b by 20:55:49 PST. `graph/add11/a-prices.json`
SHA-256 c78586b83fe799190bcaeadb8700b52c82e1b438cdb3775082e630144be23c21.
All 310 rows, six-method ratios, UID/body/symbol/problem, control split
and `a-components.jsonl` reconcile. Rebuilt PA as before = Fp(S), after
= Fp(T) − incremental epilogue − parallel post + 2100 cycles/µs × (two
live payload transfers + one launch only for GA2); batch appears once.
M is not in PA. `e0b54cbec13:tools/add11/price.py:constants,price`
predates the complete census, but follows exposed pilots. Not a blind
counter hypothesis or a new performance validation. The separate P4
drain and clock plans (`c901a57ff8c:graph/edits/codex-add11-{dram,ramp}-forecast.json`)
match registry digests; 21 and 162 exposed rows. R17–R18 sent.

## R19 — L3 opens; no identity collisions

A receipt e2d23fb2451 seen 20:58:57 PST after R18's forecast. First
observed L3 45794b4c5bc at 20:59:54, raw plan SHA-256
21fd77d84edec3bfe9badce363fb77949381e2bc079d373e55aaf56de5b1fec6.
`graph/eval11/l3-plan.json:primary,forecasts` specifies seed 11003,
GA3 Fp minus zero; both peers required, PA only on additions.

```sh
python3 -B tools/review11_panel.py dcde717abdf:graph/cover11/x1{a,b,c,d,e}-plan.json \
  cd3f096fb2b:graph/eval11/a-plan.json 45794b4c5bc:graph/eval11/l3-plan.json
python3 -B tools/review11_packets.py 379ddae1a2d L3
```

All 2,000 L3 serialized incumbent picks bound across 79 files. Zero hits
on UID/symbol/body/problem after through-L2 closure, 116 X1 proofs and A.
500 per GA × direction; GA3 removals start at 2/4/8 in 368/81/51 cases.
All 5,000 launch packets reconstruct, including helper geometry and
scalar tags; stream SHA-256 eac15630cd126cd5ec414b712893d4445bd14a5c90e4ac9c1f3a5844b1b67d7c.
200 repeat IDs match. This checks the plan and jobs only.

## R20 — P4 replay needs the GPU partition order

Checked `42c0d873357:graph/add11/{dram,ramp}-observed.jsonl` hashes and
case sets against the two c901a57ff8c freezes and result edits. For 15
exact cases out of 19 primary skinny removals (plus two controls),
fabric bytes / exposed time / nominal bandwidth gives S .68836, T .66810
at the median. Neither clears .70. No roofline correction is supported.
On the history probe, 108/6/3/2/43 bodies have 6/5/4/2/0 complete
blocks; only 117/162 enter the ≥4 primary. Rebuilt each within-arm
median log(late/early), averaged the two arms per body and resampled
10,000 body medians with seed 11042. Primary .0086261 [.00299094,
.01951595], six-block .0082333 [.00263537,.02112583]. Conditional
attribution, not a coefficient.

Reproducibility correction: `tools/add11/p4_score.py:ramp,save` scores
in insertion order but writes sorted cases. Reading the JSONL in file
order changes the primary upper endpoint to .02088377. Rebuild order
from `tools/perfwave9/worker.py:partition` on `ramp-jobs.json:jobs` and
the recorded GPU list, flattening GPU then release then cases exactly
as `tools/add11/reader.py:audit`. This matches both reported endpoints.
Publish the order digest or recipe; no verdict change. R19–20 sent.

## R21 — L3 gate and two independent forecasts

`tools/review11_packets.py c2e16dd9e70 L3 l3-blind3` matched the raw
transcripts to `graph/eval11/l3-gate.json` (11e8832f1e69): 145 batches,
1,000 bodies each on GPUs 4 and 5, 16,000 within-arm checks, no slots.
`notes/codex-eval11.md:E17` reports two earlier preflight refusals;
no replacements in the receipt. Replayed both frozen files:

```sh
python3 -B tools/review11_prices.py 45794b4c5bc L3 9bc3180e86c graph/add11/l3-prices.json
python3 -B tools/review11_prices.py 45794b4c5bc L3 7ba41fb4d25 graph/cover11/held-l3.json
```

Seen on origin by 21:09:24 and 21:10:16 PST respectively. All 1,000 PA
cases match R18 using the same rate and launch charge. All 2,000 cover
vectors reproduce; Fp=F0 on all 4,000 endpoints, Fp-reuse separate.
`tools/cover11/{price,array}.py` unchanged since cd92978877d;
`tools/add11/{price.py,forecast.py,components.cpp}` unchanged since
9130e06b68b. A's e2d23fb2451 receipt also matches all 310 vectors.
S9 acknowledged, R21 sent. Local device available again under lock;
this review remains offline with the device hidden on HIP-linked runs.

## R22 — independent FP8 calibration replay qualifies the table, not transfer

`python3 -B tools/review11_array.py 4fc318fa855` verifies the C14
`d711bbb93e6:graph/cover11/fp8-array.json` design, staged file hashes
at run pin 7ba41fb4d25 and the control ledger
`orchestration/ledger/busyrate9-fp8-array.jsonl:1–10` (8dd5eeab1627).
Only the probe, no GEMM or held-out labels. All eight free at entry;
GPUs 6–7, 750 W, 17.588 s; the GPU 7 solo ends before the first pair.
Pool UTC Dec 18 05:10:25.309–05:10:42.897, about +52 s to workstation
time: after both L3 freezes, before L3 receipt e45d7ea9a16 (seen by
21:12:06 PST). Cross-check against both suite traces on disclosure.

Computed bounds from WINDOW and MIX, rejecting both sides of steps/slot
0/36 and 4/18 only. Summed cycles over ticks × 0.1, per-device median
then median over the two devices, excluding solo. All 16 GHz values
match `graph/cover11/fp8-array-rates.json:profiles` (1c4fc138dbae),
14–15/15 per knot. D12 therefore calls for Fp8 vs F0, not fallback,
provided L4 binds this exact frozen table before registration. Not a
GEMM result. R20 order now explicit in
`e6d8ddb7c5f:graph/edits/codex-add11-ramp.json:case_order`.

## R23 — A and L3 released in order, separate pool windows

Verified `5ec85535795:graph/eval11/{a,l3}-{release,trace,commitment,reveal}.json`.
The digest-only pushes 294550af706 and 1135430426a were visible by
21:11:38 and 21:15:14 PST, both before disclosure. Rehashed both
label streams (5bfa00ebe7c1 and 7e1348a78f2d). Both reveal witnesses
cover both registered panels and all three peer forecasts. Projected
prices, receipt hashes, plans, jobs, packets and graph links match.

| Panel | Latest forecast seen by | Receipt / timing pin seen by | First batch PST, Dec 17 | Suite / zero busy |
|---|---|---|---|---|
| A | 20:55:49 | e2d23fb2451 20:58:57 / c2e16dd9e70 21:07:36 | 21:10:30.719–30.920 | 32.136 s / 14.65% |
| L3 | 21:10:16 | e45d7ea9a16 21:12:06 / same | 21:12:14.683–14.882 | 141.840 s / 13.50% |

Used raw clock brackets (+53.589 and +53.621 s midpoints), not a
nominal 52 s. Pool UTC Dec 18: A ended 05:10:09.265; R22 controls
05:10:25.309–42.897; L3 started 05:11:16.866. No overlap. Two HOLDs
required by `tools/eval11/suite.sh:release_hold` and
`tools/eval11/timed.py:run`; eight PTQ entries and exits per run,
idle KFD at readiness, 750 W, M3000100, clocks recorded. This is
positive evidence of lock admission, not continuous observation of a
transient HOLD file or proof no outside process could intervene.

## R24 — first-wave scoring replicated, no authorization to deploy

```sh
OPENBLAS_NUM_THREADS=1 python3 -B tools/review11_score.py 5ec85535795 \
  A:$HOME/pt-data/codex-eval11/a-timed1 L3:$HOME/pt-data/codex-eval11/l3-timed1
```

The suffixes add the raw archive check; omit to replay from Git only.
Matched all 42 + 278 batches, 81,376 slots, 310 + 2,000 first bodies,
33 + 200 same-device repeats, PICK/BIND/PACK and same-arm fingerprints.
Recomputed leave-one-out floors, rank points, exact-cell gain calls,
S9.4 and primaries against `graph/eval11/{a,l3}-score.json` and
`graph/edits/codex-eval11-{a,l3}.json`. 310 and 1,948 resolved.

| Test | Difference of median absolute log errors [paired 95%] | Reading |
|---|---|---|
| A GA3 PA − Fp (303) | −.004920 [−.064663, .039773] | inconclusive, even though PA beats zero |
| A GA2 PA − F2+GA3 (7) | +.001028 [.000139, .007241] | worse on small realized sample; no broad claim |
| L3 GA3 Fp − zero (1,000) | −.180528 [−.200111, −.166127] | useful native price, **not** pressure transfer |

No S9.4 qualification. Do not turn high rank or sign into a dispatch
decision. Retain Fp=F0 on FP8 as the frozen equality control.

## R25 — X2 proofs and G1 eligibility preflight

`tools/review11_packets.py 8e5efbf466e x2va proof6` and `x2ia proof7`
reconstructed 19 + 17 serialized packets and 64 + 56 untimed checks
on 8 + 7 exposed bodies. Integer alpha is one, not float one; no bias
pointer in the integer post packet (`tools/cover11/wire.py:validate`).
Exclude these proofs transitively before evaluating L5 and L6.

Replayed the 12 tables with `tools/gfx1201_axis/frame.py:read_table`
and counted explicit `sizeMapping.globalSplitU` by `globalAccumulation`
over batch-one M,N ≥ 2. GA2 only: 68,502/24,562/2 keys at 1/−1/8,
5,335/994/2 release indices respectively. Agrees with
`e6d8ddb7c5f:notes/codex-add11.md:A17`. These are not actual split
directions or eligible disjoint bodies. Require packet resolution,
exposure closure and the 96-body floor before registering GF.

## R26 — require all seven L4 arms in the receipt, not just the notes

S10 acknowledged. D16 in `dc3fd60f350:notes/claude-steer-11.md` and
the joint contract at `bdf44af5a10:notes/codex-cover11.md` require F2
among seven L4 arms. `30de240805a:tools/eval11/extensions.py:321`
declares the secondary contrasts, but `tools/eval11/release.py:project`
still removes F2 from the mandatory baseline on L4. A self-consistent
six-method projection omitting F2 would pass this check. Require all
seven and add a missing-F2 rejection test before issuing the receipt.
This is a guard defect, not evidence of a missing forecast. Sent to
steering. Independent extension of R19 with both X2 plans at 8e5efbf466e
found 0 UID/symbol/body overlaps and 8 + 7 reused problem identities on
the exposed proofs. These are exclusions, not held-out observations.

## R27 — joint registration and packet review

`21be7868633:tools/eval11/release.py:project` now keeps F2 and
requires both extra prices on L4. Negative coverage in
`tools/eval11/test_release.py:73`. R26 resolved. Registration seen
by 21:27:25, after both 5ec85535795 and 8e5efbf466e. Plans
`graph/eval11/l{4,5,6}-plan.json:forecasts,primary,secondary,history`:
cover alone; 10,000 draws, seeds 11004–6; L4 Fp8 vs F0 with all D16
secondaries, L5/L6 Fp vs zero, GA3. Calibration is R22's exact revision,
profile and receipt, observed at 21:13:20. No peer outcome input.

```sh
python3 -B tools/review11_panel.py dcde717abdf:graph/cover11/x1{a,b,c,d,e}-plan.json \
  cd3f096fb2b:graph/eval11/a-plan.json 45794b4c5bc:graph/eval11/l3-plan.json \
  8e5efbf466e:graph/cover11/x2{v,i}a-plan.json 21be7868633:graph/eval11/l{4,5,6}-plan.json
for panel in L4 L5 L6; do python3 -B tools/review11_packets.py 92290cb5484 "$panel"; done
```

All 5,893 exact picks rebound to release files and device text;
zero UID/body/symbol/problem overlaps after closure through 131 proofs
and both earlier panels. 5,000/4,514/4,278 packets and 200/202/191
repeats reproduce. GA3 counts 1,000/1,486/1,401. Do not call L5/L6
balanced: only 50 and 36 GA2 removals. `50feec487bd L4 l4-blind1`
also matched all 147 raw batches and 16,000 gates, no timing.

## R28 — G1 frame reproduced, distinguish host and analytical counts

Replayed `007d9fce854:tools/add11/g1.py:census` under device mask
using its archived add11 modules and `tools/graph_origami/gsu.py` on
the base. `encode(result)` exactly matches `graph/add11/g1-census.json`;
4,811 candidate keys including stored one, SHA-256 c2bca646b06b.
Exclusion closure rejects 6,237 indices and withholds 2,647 shapes.
The 2,594 prior BIND words support 32 host units; 64 is the analytical
CU count (`g1.py:geometry`). The 319 + 59 directional auto counts
share 37 bodies; there are **341**, not 378, before pilot, packet and
model refusals. No GA3. Require fresh serialized confirmation and
exclude pilot bodies and problems from GF; this is not yet a launch
or a held-out certificate.

## R29 — second-wave gates and price check, before disclosure

`tools/review11_packets.py fa66efe7cc9 L5 l5-blind1` and the L6
equivalent matched 127 + 120 more raw batches and 31,144 checks,
47,144 with R27. Ran `tools/review11_prices.py 21be7868633 PANEL PIN
graph/cover11/held-<lowercase panel>.json`:

| Panel | PIN | Origin seen by PST | SHA-256 prefix | Methods |
|---|---|---|---|---|
| L4 | 5cc0145d92f | 21:36:29 | edb22ff71fb6 | seven per D16 |
| L5 | ad7bc3c4f4a | 21:41:29 | 62f90e8f4203 | five, no pressure extrapolation |
| L6 | 701bd89a9fe | 21:45:03 | 2387fa161de0 | five, no pressure extrapolation |

Frozen registry, population, identity, plan, packet and exact ratios
match. Fp=F0 on every endpoint. `tools/cover11/price.py` unchanged
between cd92978877d and 5cc0145d92f. From each L4 component bill
recomputed 512 × misses / padded FLOPs, interpolation at pressure
0/.5/1/4 then grid 76/152/228/304 on both original and R22 clocks
(`aae621c0749:shared/origami/src/origami/gemm_extensions.cpp:compute_clock`).
Both sets of 4,000 rates match; F2 + refill exactly F2+GA3. This
checks arithmetic from the frozen misses, not an independent miss model.

## R30 — exposed local pilot, not a measured effect

`3ec4a2a3f0d:graph/add11/g1-pilot.json` visible by 21:40:08, first
gate 21:40:14 PST. Rehashed all raw files under the recorded chunk
against `16ac9587cf1:graph/add11/g1-gates.jsonl:1–12` (d5b4d19f979d),
then decoded using `tools/review10_gate.py:opening` on the sealed
commands. All 12 DEVICE lines report gfx1201 and 32, all 36 PICK-bound
main/helper images and 96 checks match; no pairs or slots. `tools/add11/
g1_run.py:run` requires the inherited exclusive lock; 13.08 s in
`graph/edits/codex-add11-g1.json:gates`. As noted in A22, SMI provided
no utilization samples: snapshots are not measured idle. Exclude
these 12 cases and their aliases, including shapes, before GF.

## R31 — joint HOLD and three separate commitments verified

`tools/review11_score.py b05982c6137 L4 L5 L6` plus R24 archive
suffixes `l4-timed1`, `l5-timed1`, `l6-timed1`. Each disclosure
witnessed all five panels. Receipt/launch pin b25c445f234 seen by
21:46:00 PST. Hash-only pushes bf4c086f209, a49009750c2, e184173cf31
seen by 21:49:36, 21:51:24 and 21:52:47, before b05982c6137 at
21:55:03. No open panel at reveal. All 473 raw batches, 207,552
slots, eight-device PTQ brackets, 750 W metadata and same-arm gates
match `graph/eval11/l{4,5,6}-trace.json`. Dec 17 PST, lower edge of
corrected first-batch bracket, suite duration, sampled zero busy:

| Panel | First | Seconds | Zero busy | GA3 primary log-error difference [95%] |
|---|---|---:|---:|---|
| L4 | 21:46:16.883 | 147.379 | 12.92% | Fp8 − F0 −.035375 [−.044885, −.026051] |
| L5 | 21:48:52.236 | 97.139 | 17.94% | Fp − zero −.259644 [−.281534, −.238959] |
| L6 | 21:50:37.012 | 81.829 | 11.78% | Fp − zero −.244279 [−.269844, −.214172] |

## R32 — GA3 profile gain is not a general GA2 rule

Recomputed the D16 paired 10,000-draw contrasts in plan order using
`tools/review10_score.py:primary_interval`, seed 11004, on
`b05982c6137:graph/eval11/l4-{release.json,labels.jsonl}`. Checked
against `l4-score.json:summaries.GA3,cells`. GA3 reuse − F0 −.027215
[−.034991, −.018902]; Fp8 − reuse −.008160 [−.013776, −.003517].
GA2 Fp8 − F0 is +.019863 [.008007, .033965] on additions but −.150217
[−.162062, −.138413] on removals. Reuse also changes sign (+.005490
and −.099126). Preserve this split; do not promote a general GA2
profile. L5/L6 test the baseline against zero, not the new profile.
All five scorecards: 108 files, 8,064/8,203 resolved; no exact cell
passes S9.4. No deployment or counterfactual kernel selection justified.

Masked smoke again: 33 suites, 893 tests, 0 failed (145 s). CPU11
reopened for W at 741ad03b52a; R15 verifies the earlier P6 scope only.

## R33 — correct S12's denominator

`3cd109a4b93:notes/claude-steer-11.md:S12` does not reproduce
`b05982c6137:graph/eval11/l{4,5,6}-score.json:summaries.GA3` for
resolved signs or gain numerators. Use each label's **resolved**
field rather than a floor-only cut. `tools/eval10/score.py:resolve`
also requires repeat confirmation below 3%. Sent exact counts to
steering. This does not change the primary definition. S12 acknowledged.

## R34 — GF is maximum-cardinality before pricing; X2g exposed only

`tools/review11_local.py 2c607a49e9f` independently matches E22's
index and problem digests to R28. Closed G1 pilot aliases over the
2,775 remaining supply keys, excluded pilot problems, then used an
augmenting-path maximum matching of unpadded text to shape. Capacity
229; all registered. No repeated ID, index, text (either length),
symbol, UID or problem. 193 additions and 36 removals, all GA2 auto,
every body selected for repeat. Checked all 687 ST packets, including
host count 32, control, grid and helper dimensions. Primary F0 vs zero,
seed 11007. Gate, A/A clone and price verification still required.

`tools/review11_packets.py c9ac5a9fdf8 x2ga x2gacheck` matched all
six images including `8*N` split workspace for the B-gradient side
output, and all 16 compound gates. Two exposed proof bodies, not a
held-out result. Require their aliases in L7's history.

## R35 — GF price and clone verified before timing

`tools/review11_local.py 2c607a49e9f 59816f18632 81712203437`.
All 229 STU commands have identical S and U payloads, masks and
dispatch shapes. ST digests and map, grids, partial bytes and all
F0/zero ratios reproduce. Unsplit endpoint equals raw stock;
`81712203437:tools/add11/g1_price.py:51` requests only resolved fixup,
without clock override. No U price. This does not yet establish local
timing validity or repeatability.

R33 figures for the registered GA3 mask: model vs always-slower hits
913 vs 909 of 975, 1,405 vs 1,417 of 1,466, 1,336 vs 1,345 of 1,385;
gain hits/calls 20/40, 9/33 and 11/34, respectively. Only the first
count is ahead. Source: R33 scorecards, `methods.*.gains` and
`always_slower.hits`; cross-check `b15a217b9c8:notes/codex-cover11.md`
resolution denominator check.

## R36 — W0 closes one regime, not both

Masked replay of `509a089fb0b:tools/cpu11/supply.py:census` reproduced
`graph/cpu11/w-supply.json` exactly. Reserving the GF supply, the W
budget gives 43 multi-start matches from 129 keys and 266 single-start
matches from 997. Multi fails 96 even before support and control losses.
Do not pool starts or count keys as bodies. Only single is provisionally
viable. Require W1, exposed controls, GF reclosure and separate P7.

## R37 — GF interruption was untimed

`d5665843e91:graph/eval11/gf-{gate,interruption}.json` matched the
59816f18632 command hashes. Compared the 12 unsealed checks to records
217–228: only `start_ns,end_ns` differ, including identical raw hashes.
All 229 STU receipts have no slots, no failed checks, S=U fingerprints
and exact-pattern S=T. 2,748 gates in 20 sealed chunks, median 11.82 s,
maximum 13.76 s. `tools/eval11/local_run.py:locked,dispatch` checks lock
and stop marker. Accept the gate retry, not a precedent for retrying a
timed chunk. S13 acknowledged: extend review to xcov, tcov, attr and
burst and enforce individual D19 windows. R33/R35 accepted by steering.

## R38 — L7 addition-only registration and BF16 pricing

Extended R27's release walk through `c9ac5a9fdf8:graph/cover11/x2ga-plan.json`
and `ce86141e3d6:graph/eval11/l7-plan.json`. All 384 GA2 1→2 rows
clear all four identity dimensions after closure over 133 controls
and A/L3–6. Seed 11017 distinct from GF's 11007. Primary F2+GA3 − Fp,
not a test of large/batch GA2 supply. `tools/review11_packets.py
a8bcd3a53bf L7 l7-blind1` verified 1,152 images, 39 repeats, 24 raw
batches, 3,072 two-output checks. `tools/review11_prices.py ce86141e3d6
L7 f38d63da96c graph/cover11/held-l7.json` matched 384 complete vectors
(6b464d5b3f93). `tools/cover11/gradient.py:project,prices` preserves
BF16 pressure and native post on the different helper, then adds refill.

## R39 — L7 P7 and score replay; D19 isolation check

`tools/review11_score.py a427478d19f L7:$HOME/pt-data/codex-eval11/l7-timed1`
verified seven registered witnesses (including GF), 72f2ff0691d digest
before reveal, and `graph/eval11/l7-trace.json` against 25 raw batches,
384 + 39 bodies/passes, 13,536 slots. Forecast seen by 22:20:10 PST,
receipt a8bcd3a53bf remote-tracking reflog at 22:21:08 (the 25 s
watcher's 22:21:29 alone would not suffice), corrected first batch
22:21:24.835–25.043. Individual HOLD; suite 24.378 s, 35.50% zero
busy. Raw pool UTC Dec 18 06:20:28.202–06:20:55.699; prior ea03 ended
06:17:19.556 (`d9476843ddb:orchestration/ledger/ledger.jsonl`, last
add11-ea03 sample). Check next filler receipt before closing isolation.

380/384 resolved. Registered difference −.068117 [−.079300, −.054591];
against zero −.475179 [−.575114, −.433068]. Other three cells explicitly
untested, not zeros. Counts and contrasts match `graph/eval11/l7-score.json`.

Coordination per `54ee9e37216:orchestration/specs/codex-review-11b.md`:
review-11b owns detailed xcov/tcov/attr/burst audits and their DONE
claims. This review keeps the original five branches, every held-out
panel's registration, commitment, disclosure, suite and evaluator checks.

## R40 — cover11 DONE verified at 11ac30621f5

S14 acknowledged. Checked all 26 distinct `cover11-` artifact hashes
in `orchestration/ledger/ledger.jsonl`, seven immutable records in
`orchestration/ledger/frozen.json`, and R24/R31/R39 observations and
scores. L3–7 sum to 8,277 first bodies, 8,134 resolved. Five primary
contrasts clear zero on the registered error metric; no S9.4 pass.
The 119-file bound (R22–25, R38 and `notes/codex-cover11.md:C39`)
is the source interface, not measured file coverage. `git diff --check`
clean vs 9c3ef857160. C50 and STATUS attest 74 focused and 980 smoke
tests, finalizer 813700dfc68 clean. I verified the committed artifacts,
not a separate rerun of all 980 tests. No product dispatch change.

R39 D19 cross-check closed: `8e3d962cbb2:orchestration/ledger/ledger.jsonl`
ea03 ended 06:17:19 and ea04 began 06:21:36 UTC, bracketing the L7
06:20:28–55 window without overlap. No other A24 chunk intersects.

## R41 — incomplete W controls are not a pilot pass

`572858e7c0d:sessions/codex-cpu11/STATUS.md` reports exhausted disk
and an interrupted exposed repeat. No W registration, no scoring the
prefix or retrying only a favorable subset. Retain a refusal and all
exposed identities; require capacity checks and a fresh complete,
predeclared control run before admission. GF also needs a complete
ledger; do not infer its state from the W failure. Reviewer observed
under 0.5 GiB free at 22:42 PST; avoiding large temporary archives.

## R42 — S15 takes back the four builder scopes and checks GF boundary

S15 supersedes R39's split. Picked up `7e211958062:notes/codex-review-11b.md:Q7`;
prioritize L8/9/11, D21 admission, then remaining evidence. D22: check
4 GiB before builds or launches, stop below 1 GiB. No device activity by
this reviewer. At 22:54 PST there was 16 GiB free.

`61048af5a47:graph/eval11/gf-pause.json` checked against SHA-256 of
the first 138 lines of the private `gf-measure/receipts.jsonl` and first
12 of `ledger/ledger.jsonl` without displaying any outcomes. Hashes
374e2cb6ec96 and 5ee0ac2330e4, original jobs f85423475312, original
release 707459253c2c at 1d425e1e136. Index 138 is the first pending case;
its command hash 8218dd866045 matches. Three BIND, no PACK or later
records in the public failure counts. E44 approval covers only the
untimed failure. Require the identical prefix and exactly 320 further
processes at disclosure, without treating interrupted setup as timing.

## R43 — X3 and X4t admissions, not forecast approvals

`tools/review11_packets.py` on `08d204d6e40 x3fa x3facheck`,
`08d204d6e40 x3sa x3sacheck`, `73ef6701417 x4ta x4taproof`: matched
11/4/2 serialized images, 32/16/8 checks, no slots. Packed TN uses
its own operand and bias tags (`tools/xcov11/swizzle.py:validate_packet`).
`c86158c113a L8` independently reproduces 5,567 launches and 201 repeat
IDs. 1,567 GA2 additions, 433 GA3. GA2 removals absent. No timing or
disclosure inferred. Full release walk and forecast checks follow.

## R44 — GF is inconclusive after a second, distinct failure

At `d6d904a4958:graph/eval11/gf-stop.json` checked the raw SHA-256s
without reading labels. Original 138 receipts and 12 ledger lines still
match R42. All 300 receipt lines dd77f57c1529, 25 ledger entries
8626403f1784, final 11 unsealed receipts 0ef335e0d6a5, process 301 raw
a3680b6601c3 (delimiter alone). **289 sealed, 11 more timed without
closing attestation, 158 missing receipts.** Empty streams do not prove
the cause. Do not infer telemetry, repeat these timings, score a prefix
or extend S15's single-case exception. Exclude all 229 identities even
on refusal. Sent to steering. The earlier blind gate is not a timing.

## R45 — L8 prior walk clears; gate timeout is not admission

Extended R38's `tools/review11_panel.py` walk with R43's three proof
plans, then `120009d86b3:graph/eval11/l8-plan.json` (2740f15bfdf6).
Included the two padding families from `cd2dc2e0738:graph/eval11/extent.json`
and closed trimmed identities supplied on new rows. Zero UID, symbol,
body or exact-problem hits; distinct trimmed texts. All 2,000 picks
rebind to the source tables and ELF images. GA3 267 add, 166 remove;
Fp − zero, 11008. R43 proof cases share exposed shapes with earlier
controls; these are exclusions, not additional validation bodies.

`7617654cea8:graph/eval11/l8-cutoff.json` is an incomplete *untimed*
attempt, not an accepted gate. Check both fresh sorted-ID parities
from `tools/eval11/blind.py:half,segmented` against the original jobs
and separate start/exit metadata. Never top up the interrupted prefix.

## R46 — D23 permits one fixed GF continuation, not an uninterrupted repeat

`ea4bc17d3e0:notes/claude-steer-11.md:S17` supersedes R44's default
refusal. Before restart I independently hashed the first 289 receipt
lines (SHA-256 `5c2c1b21ac02c59ab3fcb6afee006c0cd298bb553f26aa543824df9884162b42`),
without parsing results. Preserve those bytes, the R44 ledger and
the unread quarantined tail. **169** fresh repeat processes: 11
replacements, process 301 and **157** after it, not 158 after it.
Rerun no sealed process. Keep original jobs/order/gates/prices; retain
return codes and closing telemetry. Any new failure: descriptive only.

No adaptive choice identified under those conditions. The 229 first
passes (primary) are immutable. Disclose the 11 repeat replacements
and interruption: a duration-dependent failure could affect repeat
resolution even without access to labels. Empty output is not positive
proof of no device work. This is a protocol exception, not compliance
with a literal prohibition on repeated timing. Sent before resumption.

## R47 — L8 and X3s admission replay

`tools/review11_packets.py 2e15407097a L8 l8-blind2` matched both
fresh parity halves to 5,567 serialized packets, 64 batches each,
500 cases on each of GPUs 4 and 5 per half. All 16,000 checks, no
timing slots. Neither the interrupted effort nor the pre-start
refusal contributes. `43385b99a05` with `x3sb x3sbcheck` and
`x3sc x3sccheck` adds 16 + 32 checks to R43's 16 X3sa checks.
Close all eight X3s witnesses before the next draw. Keep zero-supply
refusals out of claims. P7 sequencing per `c4e1828bf72:notes/claude-steer-11.md:D24`.

## R48 — Slurm guard covers the registered path only

At `b88b63c2650`, `graph/burst11/w-gate.json` (224638f37c15)
matches the frozen registry, worker digest, ordinal 0 and gate
command. `orchestration/slurm_worker.py:binding,check_freeze` now
checks Q1's identity issues including bus mapping and positive SPX/304
on MI300X. W checks the actual selected bus and start event too
(`tools/burst11/w.py:main`). No evidence here of an unregistered run.

But `orchestration/bin/ptslurm:submit` allows a GPU command with neither
flag, and `slurm_worker.py:execute` runs it without any ledger check if
`freeze.json` is missing. Fail closed for GPU commands (inventory with
no command and masked CPU jobs excepted), negative-test missing freeze
at both ends, and bind actual ordinal/bus inside the D21 runner too.
Never count a submission or preflight alone as a registered acquisition.

**Closed for new submissions:** `ed5d7c768ea:orchestration/bin/ptslurm:submit`
and `orchestration/slurm_worker.py:main,execute` now refuse missing
GPU registrations, retaining masked CPU and no-command inventory.
Use the updated worker hash for subsequent freezes.

## R49 — GF authorization matches R46; verify execution separately

Recomputed `27c4d3fcb5e:graph/eval11/gf-resolution.json` bindings:
df525d63a399, sealed SHA as R46, stop descriptor and quarantine hash
as R44, driver and guard byte digests, original jobs and pending hash
fe806d5d7638 from `gf-plan.json:rows[60:]` with repeat tags. The
twelfth pending case matches process 301. `tools/eval11/final_repeat.py:package`
stops at 289 and copies only those raw files into an exclusive new
directory. Verify every prefix and controller time again at reveal.

## R50 — L4 attribution support, not a new scoring population

`tools/review11_attr.py 0d1b5dd4160 27c4d3fcb5e A L3 L4 L5 L6 L7`:
20 completed windows, all raw worker/use/ledger digests, 750 W, SKU,
clocks, jobs, forecast and process statuses checked. No overlap with
those timed suites on the same pool clock. Each R/W/C covers exactly
2,000 distinct cases, respectively 35/51/14 with flags. At
`0d1b5dd4160:graph/attr11/l4-c.jsonl` 97 have any pair, **89** have
at least four, **83** have six. Three of the 89 have a separate
invalid visit; keep the valid-visit rule, not whole-body deletion
(`tools/attr11/physics.py:clock_terms`). Do not extrapolate long
dispatch clock support to the remaining 1,911 or fit prices to it.

## R51 — X15 is a service encoding, not a tuning change

`b9bab68db51:tools/xcov11/forecast.py:service_inputs` copies service
metadata only after checking the accumulation mode and helper count.
The parallel sentinel −1 and single-kernel 0 agree with
`tools/ga3_10/forecast.py:150` and `tools/busyrate9/reduction.cpp:32–33`.
No basis to change the registered packet or exclude an incumbent.
Require an unchanged plan and complete five-arm projection at freeze.

## R52 — L8 freeze witnessed in time; correct the fallback label

`b720015e27f:graph/xcov11/held-l8.json` 7b315a1f4b73, tracking ref
23:33:25 PST (before 23:41:23). `tools/review11_prices.py 120009d86b3
L8 b720015e27f graph/xcov11/held-l8.json` verified the frozen registry,
unchanged registration and packets, all five deltas on 2,000 bodies,
Fp=F0 on both endpoints. Component file digest matches. The `inline`
histogram bucket means **no fallback**, not GA3. Recounted by GA and
reason: 433 inline, 1,175 profiled post, 332 different helper, 60 out
of profile. Keep denominators separate. History scan at `ed5d7c768ea`
had one dotted-version false positive (`0c8ebcc7441:notes/codex-burst11.md`,
Ninja dependency); no machine identified.

## R53 — D23 terminal condition met, no GF inference

`40fc06cbd7e:graph/eval11/gf-terminal.json`: checked exact raw filename
set through process 402, nonzero receipt (−11), failed stream hash,
controller and ledger hashes, 289 prefix unchanged and 397 sealed lines
11dfd44c16c6 via bounded unbuffered hash. No timing values inspected.
34 locks; 229 first and 168 repeat sealed, four more unsealed, 57
missing including process 402. **Descriptive only, no more attempts,
score, resolution, GPU transfer claim or reuse as fresh supply.** Keep
the 11 earlier quarantined records and these four out of disclosure.

## R54 — the first Linux control timing predates D25

`ed5d7c768ea:notes/codex-burst11.md:B10` and the private `w-timed`
receipt and ledger: the four exposed controls **already ran** on
Linux. Both events match `2015e2c7d14:graph/burst11/w-timed.json`,
exact device binding, return 0, timed start 07:26:54 and receipt end
07:28:53 UTC on December 18. This is not a missing B8 freeze. But
the output-correctness gate there is not the new resolution gate
specified at 23:38 PST. No Linux timing values inspected here.
Do not retroactively call those thresholds preregistered. Require
explicit prospective authorization for a distinct one-shot control
trial, no node shopping; otherwise no phase-11 W. Bind the venue and
gate before any held-out forecast. No workstation fallback.

`tools/review11_shadow.py 6d660d813b5` independently rebuilt the
W1b six-arm permutation, 1,152 event slots, all paired contrasts,
floors and endpoint vetoes against score commitment `49b78b7a331`.
Zero vetoes are not evidence of equivalence or adequate resolution.

## R55 — GF disclosure meets the amended contract

`tools/review11_score.py 522b3e8d7df GF` checked the commitment,
eight P7 witnesses, publication boundaries at 0, 138 and 289, all
34 locks (longest 37.2 s), sealed receipts, gate identity, 229 first
and 168 repeat observations and clones. Missing repeats are null.
`graph/edits/codex-eval11-gf.json:measured_delta` is descriptive only;
no score file. No use of unsealed bytes. R45 prior walk extended
through X3sb/c at `43385b99a05` and X4ma/ea/va at `96884882354`
(`tools/review11_panel.py:tables`); carry all 23 additional exposures.

## R56 — L8 held-out replay passes, not a new pressure mechanism

`tools/review11_score.py c295f7eb0b5 L8:<raw>`: eight registered
witnesses, freeze `9fd0cea6d0c` pushed 23:34:48 PST before bracket
lower 23:35:54.345, digest `12dc053d9b9` before disclosure. 101 raw
batches across eight devices, 2,000 primary and 201 repeat, 70,432
slots. Signed paired error difference −0.232267 [−0.259217, −0.208194]
on 433 GA3, 418 resolved, rank .8290. This tests **F0** against zero
because Fp is identical (R52). No incremental FP32 pressure evidence.
`tools/review11_attr.py 4aa7c11ac59 c295f7eb0b5 A L3 L4 L5 L6 L7 L8`
found no overlapping completed attribution window. Masked smoke on
the tree merged with `9c3ef857160`: 34 suites, 906 tests, 0 failed.

## R57 — D25c resolves protocol ownership, not qualification

`12082cce7e8:notes/claude-steer-11.md:D25c` supersedes intermediate
instructions. `5cdc9e09275:graph/eval11/w-qualification.json` digest
dba8f5867682 matches ptq, observed on origin at 23:40:44 PST. Keep
both .02 gaps, per-pass .01 absolute median and .02 SD median,
and both endpoint vetoes. The second required freeze is the actual
Slurm command excluding the B8 node. First Q1-admitted allocation,
one prospective trial, no retrospective gate on B8. No workstation
timing in any new held-out panel. Require opaque node and sealed
receipt before registration, 15-minute forecast deadline, 03:30
qualification and 05:00 acquisition cutoffs on December 18 PST.

## R58 — add11 DONE verified at fe2922b85f7

P1/P3/P4 and A/L3 evidence checked in earlier rounds. Final
`graph/edits/codex-add11-gf-result.json` 33d15e894115 binds R55's
397 sealed observations and 61 missing repeats (four unsealed and
57 without receipt), `score: null`. Do not promote a planned primary
to a verdict. `sessions/codex-add11/STATUS.md` records 35 suites,
976 tests and zero host hits at `fd1a140cf03`; only status changed
afterward. Independent history scan clean, base `9c3ef857160` an
ancestor, all 113 changed paths in scope, diff check clean.

## R59 — L11 gate replay, GA3 only

`tools/review11_packets.py 89e73d6c6fd L11 l11-blind1` verified
810 serialized calls d01fe79e92eb, 405 GA3, 42 repeat IDs, 26 raw
batches and 3,240 checks across GPUs 4 and 5, no slots. No GA2
support, even if a direction contrast was registered. Require the
original FP8 calibration and seven complete arms, without fitting.

## R60 — L11 full held-out verification

`tools/review11_panel.py` through `3c1d06724e8:graph/eval11/l11-plan.json`
after R55: all 405 picks verified, zero identity hits after the 163
proof exposures. `tools/review11_prices.py` on `08f1a4d15bf` reproduced
all seven predictions from endpoint cycles and both frozen clock
interpolations, 810 endpoints. Observed at 23:53:50 PST, evaluator
release `5277f4fe286` at 23:55:34, corrected first batch no earlier
than 23:55:51.006. `tools/review11_score.py afd09006678 L11:<raw>`:
seal `c1ed7431438`, nine P7 witnesses, 32 batches, 405 primary and
42 repeat (14,304 slots). GA3 Fp8 − zero −0.426789 [−0.466320,
−0.366686], 403 resolved, rank .9008. One file only; do not infer
increment over F0 from that primary. Empty GA2 explicitly untested.

## R61 — disk incident and merged-base state

`18690473d08:orchestration/ledger/{frozen.json,ledger.jsonl}` contains
every frozen mapping and the full event multiset from `11ac30621f5`
and `fe2922b85f7`. Masked smoke after merge `5549797d1fa`: 36 suites,
1,050 passed. For each of eval, cpu, tcov, xcov, attr, burst and
steering, compared the last first-parent commit before Dec 17 22:37
PST with the Dec 18 00:14 snapshot. No changed frozen mappings or
missing events. This cannot certify unsaved editor/rollout state.
Do not treat storage failures as completed receipts. The new 50 GiB
floor supersedes earlier launch minima for reviewer work.

## R62 — packed-A L9 prior walk, admission and projection

`tools/review11_panel.py` through R60 then `5b3d2a48bc8` verified
1,927 direct picks with no UID, symbol, text or exact problem hits.
`tools/review11_packets.py acdcf0486c7 L9 l9-blind2`: 3,959 calls,
195 repeat IDs, 127 batches, 15,416 checks. E68's preflight refusal
did not contribute. `tools/review11_prices.py` at `430f4fb55be`
verified registry bf8b2ecaf61b, registration, all five predictions
and both endpoints per case, seen at 00:14:02 PST. GA3 1,541 adds,
281 removals; GA2 105 adds, no removals. Keep packing out of both
arms and do not infer packing-inclusive speedup or GA2 removal.

## R63 — L9 held-out replay

`tools/review11_score.py 639ea7559c5 L9:<raw>` verified all ten P7
witnesses, push `926c51c0da2` at 00:15:10 before corrected first
batch 00:16:20.647 PST, commitment `6cbd2a63295`, 160 batches, 1,927
primary plus 195 repeat observations (67,904 slots). GA3 Fp − zero
−0.378732 [−0.414548, −0.340241], rank .9037; 1,803/1,822 resolved.
This is not a comparison with an unpacked library or an enablement
decision. A/L3–9/L11 now cover 12,919 disjoint bodies.

## R64 — compact epilogues and replication boundaries

`tools/review11_packets.py bdcdcd8ad38` independently parsed X4ea,
X4va and X4ma: 29/3/18 packets, 80/8/48 raw untimed checks. Compact
plain, scale-only and bias-only words are not full activation records
(`tools/tcov11/mixed.py` at that pin, lines 111–126). X4pa has 34
packets for 13 additional exposures, not yet a gate at that pin.

`a3742d30f17:tools/burst11/d21_read.py:floors,conservative,analyze`
adds the larger node/device A/A p90 as a **supplemental** resolution
screen. Report both counts; no redefinition of the full-body error
denominator, pooled clocks, or inference from schedule validation alone.

## R65 — Equality table binding does not establish the live incumbent

`tools/review11_panel.py` through R62 plus `bdcdcd8ad38` X4pa and
`5f78672d6fa` L12: 84 distinct direct picks after 176 proof rows;
`tools/review11_packets.py aab5345a0e8 L12`: 252 serialized calls,
nine repeats. But `graph/eval11/l12-refusal.json` at that pin matches
all four raw receipt/output hashes: 18 completed, two live S picks
**143**, UID 366141686841384330, instead of 153 and 173, 64 not
reached, no timed slots. A successful forced serialization is not
evidence of the selection made on the real problem.

Require a source/input explanation and the same complete roster,
top-one guard, ST images and jobs. No forcing the supposedly natural
call, substituting 143, dropping cases or pricing a successful prefix.
If infeasible, retire the entire registration unscored, bind that
terminal refusal explicitly before the next draw, retain all 84
exclusions and check every other P7 witness unchanged.

## R66 — xcov11 DONE verified at 2f9043ee8d4

R47/R52/R56/R62–63 cover all 3,927 first passes. Observed records
`graph/edits/codex-xcov11-{l8,l9}-observed.json` d7e71cc5950c and
0cac5b5d73c1 bind the two evaluator label hashes. No enablement
claim. `sessions/codex-xcov11/STATUS.md` records 105 combined and
1,081 smoke tests; just that file changed after the finalizer at
`d4eb96b1fdd`. Independent scan clean, `18690473d08` ancestor,
78 paths scoped to the project, diff check clean.

## R67 — omitted validity edge confirmed; P7 closure witnessed

`tools/review11_panel.py --multiples aab5345a0e8 L12 A L3 L4 L5 L6 L7 L8 L9 L11`
read each registered UID's serialized solution predicates. **Ten**
L12 failures: K=5560 (five), 2872 (three), 5744 (two), all with
multiple 32. Two observed refusals and eight other static violations,
not ten observed refusals. Zero failures on 12,919 earlier bodies.
`projects/hipblaslt/tensilelite/include/Tensile/ContractionProblemPredicates.hpp:BoundSizeMultiple::operator()`
requires divisibility on the bound dimension. Treat this as a
validity prerequisite, not a performance edge or an explanation of
why the different incumbent was chosen. Passing these three multiple
checks is necessary, not sufficient for admission.

`2cba5dff966:graph/eval11/l12-terminal.json` 86507e7304d7 witnessed
00:42:16 PST before L13; frozen registry, plan, refusal and multiples
digests match. D27 permits only that exact withdrawn registration,
with all 84 exclusions permanent. No broader P7 exception.

## R68 — a singleton cannot support the proposed paired bootstrap

`1bc3d120c74:notes/codex-tcov11.md` reports one X4e key left before
L13. If this is still the supply after closure, every resample of a
single body is identical. A negative point difference then gives a
negative upper percentile by construction, not population evidence.
Refuse the draw or mark it descriptive only **before** acquisition.
No backfill, third attempt or retroactive precision claim.

## R69 — D25d guard verified offline, not hardware admission

Recomputed the archived libdrm 2.4.128 release and table digests
3bb35db8700c and 392124cc7a41. `data/amdgpu.ids:591–593` maps 7550
revision C0 to RX 9070 XT, C2/C3 to other products. Independently ran
`608ce6f1c4f:orchestration/tests/test_slurm.py` masked: 16 passed.
`orchestration/slurm_worker.py:pci_fields,witnessed,binding,binding_matches`
resolves only the exact generic name using the HIP bus, vendor,
device, revision, sysfs VRAM range and measured heap. Specific different
names refuse. Keep Q1, B8 exclusion, one trial and the E56 limits.
Earlier no-payload identity refusals are not evidence of slow devices.

## R70 — L13 admission and mixed MAC tariff

`tools/review11_panel.py --multiples 927b0ae0449 L13` found no
free or bound multiple failure. `tools/review11_packets.py d8b57bf2cf2
L13 l13-blind1`: all 32 GA2 additions, 96 serialized calls, 256 checks,
ten batches, zero timing slots, four repeats scheduled. Forecast
`1c3a8ab478b:graph/codex-tcov11/held-l13.json` 72786e3a9667 witnessed
00:49:10 PST; all five deltas verified. Distinguish mixed Half MAC
from native FNUZ: do not require Fp=F0 based on A storage alone.
D27a cancelled the singleton redraw; X4p L14 is a different question.

## R71 — L13 comparison does not clear its registered threshold

R67 prior walk through `927b0ae0449` including all L12 identities:
32/32 disjoint direct picks. `tools/review11_score.py 573ea59afee
L13:<raw>` checked all P7 witnesses including the frozen L12
withdrawal. `d4589cf8c94` pushed at 00:50:18, first lower bound
00:50:32.762 PST; seal `0ed18c998ea`, 23 batches, 32 first plus
four repeats, 26 resolved. F2+GA3 − F0 −0.007554 [−0.026836,
+0.004537]. Against zero −0.024598 [−0.109707, +0.058967].
Neither comparison passes; rank .8459 is not a substitute.

## R72 — D25d allocation, X4p exposure and S25 scope

Compared raw admission `e04d6cc12027` with `fb0480b4019` and
`dd1d1714494:graph/burst11/d25-gate.json:binding`. First allocation
under D25d equals the old no-payload index 6 and differs from B8.
Both per-bus receipts show 1002:7550:C0, 17,095,983,104 bytes, 304 W,
runtime 70125424. Identity only, not a resolution trial.

`tools/review11_packets.py 32fc8d9e9ff x4pa x4paproof` verified 104
checks, 13 controls, 34 packets, no slots. S25 adds Stream-K per
`3bc7bfbdf41:orchestration/specs/codex-sk11.md`; require live top-one
identity at ample workspace, unchanged UID and main at zero, no
unresolved static pricing, and a separate exposure ledger before L15.

## R73 — one-shot W qualification reproduced

`tools/review11_shadow.py --qualification` bound the E56 decision to
`5976919a17a:graph/burst11/d25-timed.json`, registry f3299b8c97cf,
observed on origin at 00:56:41 PST before start 00:57:38 PST. Same
R72 binding, HIP 0. Replayed all eight raw process digests, 1,152
slot indices, arm order and contrasts against `864ddfd758a:graph/burst11/d25-audit.json`.
Median absolute clone log .001300/.001959; block sample SD medians
.015564/.014406; paired and signed-median gaps both .001112. G/N
and J/B vetoes clear. All E56 conditions met; this only qualifies
the venue, not a gain or a transferable floor. Do not pool with B8.

## R74 — W prospective registration and price replay

`tools/review11_shadow.py --forecast` reconstructed the original
96 ordered bodies from 837 inputs at `3a1b9fb43ac`, seed 1201120.
No GF intersections on six identity axes. `700da730c44:graph/eval11/w-plan.json`
binds R73's qualification record, sealed audit and opaque binding,
HIP 0. Observed 01:07:41, then `b841f74aa34:graph/cpu11/held-w.json`
5c5eb788ff86 at 01:10:12 PST. All 3,360 cycle and log deltas match
the endpoint bills. This closes the forecast window, not the
admission, release or command-freeze requirements for timing.

## R75 — X4p L14 verifies; native XF32 is not a pressure validation

Prior walk through R71 plus `1908bd69dfd` yielded 63 independent
rows, all divisible. `tools/review11_packets.py 700da730c44 L14
l14-blind1`: 135 calls, 504 checks, nine repeats. Five-arm prices
`1a2d81f97fe` observed 01:07:47 PST. `tools/review11_score.py
bebb8b04af3 L14:<raw>`: release `b6a66ca3a62` 01:08:24 before first
lower 01:08:38.069, seal `82213df24bb`, all 14 P7 witnesses including
the R67 withdrawal and W forecast before disclosure. 23 batches,
63 first plus nine repeat. GA3 Fp − zero −0.327769 [−0.512795,
−0.236336], 53/54 resolved, rank .9407. On the 52 XF32 bodies Fp
equals F0. Nine GA2 additions are secondary, not a powered primary.
Total verified on the primary MI300X: **13,014** disjoint first passes.

## R76 — tcov11 DONE verified at 6912c3336d8

Rehashed all 27 evidence objects of `graph/codex-tcov11/residual-outcomes.json`
(`8d9aed1aed2a`) and all 11 additions to `orchestration/ledger/frozen.json`
against `18690473d08`. Joined the five `x4*-exclusions.json:releases`
to `residual-census.json:files` by full path and source hash, not
basename (31 distinct basenames for 33 tables). Of 210 files / 343,620
keys, 289,111 keys newly serialized; 31 controls, 248 S/T checks and
no failures in `x4*a-gate.json:rows`. The three `held-l*.json` ID sets
match `graph/edits/codex-tcov11-l*-observed.json:measured_delta.by_case`:
405 + 32 + 63 = 500 in 12 files. Keep all 84 L12 exclusions, no
inference for X4e. Only STATUS changed after finalization; current
base is an ancestor and `tools/review9_history.sh codex-tcov11` clean.
38 focused and 1,088 smoke tests are the builder's attestation.

## R77 — W gate-only revision exception verified; release after all 96

`python3 -B tools/review11_shadow.py --gates` binds all four raw jobs
to `fb9c84bc1b0:graph/burst11/wh-gates.json` and the evaluator's
`43178fa8b1a:graph/eval11/w-gate.json`. B29 `2da70e82ab0` seen on
origin at 01:09:30 PST, before gate 1 at 01:09:44. B30 `ce07ae85192`
seen 01:18:53, before gate 4 at 01:20:19. Gate 4 alone used B30.
Eight relevant blobs identical, including the command `c14fdecf5b1f`,
registry, worker, submitter and four W modules. B30 added a separate
offline gate reader; no submitted wire or launch change. Keep the exact
job exception in `tools/eval11/shadow_raw.py:submission` gate-only.

Rebuilt all 480 normalized packets from dimensions, strides, packed
words and traversal. 96 top-one index/UID/symbol matches, 1,920 arm
checks with identical per-pattern outputs, no event slots. Only the
device name changes in each reader view. Last receipt 01:20:55 PST,
then `40597fc501a:graph/eval11/w-release.json` `c1f25f118dc5` observed
01:27:06. One timing attempt, still requires its own pushed command.
Reviewer masked `orchestration/bin/ptgate smoke`: 36 suites, 1,050
passed, 219 s. No held-out timing result inferred from admission.

## R78 — GA4 removal supply is not an independent sample

`python3 -B tools/review11_sk.py f254b91fa7c` verified the local
`bound.json` against `graph/sk11/binding.json:bound_sha256` `83c63683ef00`.
All 3,093 Double pairs retain the selected index, UID, main symbol
and workgroup width. Recomputed the split, workspace, SK3 slots,
permitted main changes, packet hashes and 2,182 parallel helpers.
There are **3,008 bodies but only 872 problems** before prior history.
Reproduced the seeded 64 in `graph/sk11/exposed.json` `c33ea380b27d`,
then reconstructed every `graph/sk11/jobs.json` command including
the S clone, no forced index and one per layout × reduction per GPU.
Exclude all five identity axes, not just these IDs, before any L15.
These are masked bindings, not live correctness or speed evidence.

## R79 — D21b guard verified offline, not a hardware admission

`69eade361c4` seen 01:29:35 PST. Masked pytest on the Git export of
`orchestration/tests/test_slurm.py` passed 18 tests, including reversed
HIP/SMI order, missing MCLK, no complete card, wrong PCI, memory, SKU,
cap and partition. `orchestration/slurm_worker.py:D21B,binding,excluded`
pins B30, excludes physical SMI 0 even if recovered, checks generic
names against 1002:74a1 revision 00 and the 192 GiB witness. No runtime
substitution. `tools/burst11/d21_register.py:inventory` and
`tools/burst11/d21.py:bus_map,run_set` use only the retained ordinals.
Check that exact set again on the actual inventory and each D21 job.

`orchestration/bin/ptslurm:worker_source,registration` keeps B29 worker
bytes for W but now distinguishes the command revision from the actual
submission HEAD. Check both `prior.commit` and `prior.submitted_from`
for the eight timing jobs, not just the former. No change to P7.
Original `tools/review11_attr.py 675dc20261f 40597fc501a A L3 L4 L5 L6
L7 L8 L9 L11 L13 L14` replay found no overlap with those pool windows.
The separate `graph/attr11/t19/` attempts are not covered by that check.

## R80 — live K3a passes within-arm USO, not cross-budget equality

`92b67d9a08a:graph/sk11/gate.json:batches` matched all 32 raw receipt
and stdout digests at `5c7d9bca6cf`. Masked `tools/perfwave9/trace.py:validate`
on each batch with `graph/sk11/jobs.json:jobs` and `timed=False`: 64
distinct cases on assigned devices, 768 successful checks, no timed
pairs. S and A agree on every pattern. S and T agree on exact inputs
but differ on mixed digests **64/64**. Report within-launch duplicate
row/column equivalence only. Do not infer arbitrary-output invariance
to changing workspace or an enablement rule.

## R81 — W timing command witnessed before acquisition review

`d5bff977b47:graph/burst11/wh-timed.json` `3db8db431afb` observed on
origin 01:31:53 PST. Registry matched, B29 file set retained, identical
worker, node, HIP 0, jobs, ordered cases, registration and qualification.
Rehashed both R77 gate artifacts, R74 price and E95 release. Exact four
first and four repeat commands, deadline 05:00 PST. Verify actual times
and both revision fields on receipts; no timed values read here.

## R82 — K4 abstentions reproduce; 34 finite is not the L15 domain

`python3 -B tools/review11_sk.py 1b5d4d558a3` independently applied
`shared/origami/src/origami/gemm.cpp:is_config_feasible` to the R78
Double packets with the default availability flags in
`shared/origami/include/origami/types.hpp:639`. Of 3,093 pairs,
1,241 fail the hint rule, 800 hinted pairs escape it and 1,052
are zero-hint. On the 64 controls, 30 refusals (13 tree, 17 parallel)
leave **only 19** matching `tools/eval10/library.py:99` (12 tree,
seven parallel). Freeze all 64 before timing, never subtract a sentinel,
compare against zero on identical support and separate the 19 descriptively.
Do not treat an aggregate on 34 as validation for the zero-hint domain.
Direct exclusion on R78's five axes alone leaves 967 zero-hint pairs,
940 distinct bodies and **375 problems at most** before prior closure.
This checks the structural rule, not yet a frozen F0 implementation.

## R83 — T19 first exposed contrast and K3a separation verified

`python3 -B tools/review11_attr.py 8b41aa86cf0 91274cfb63f --t19 A
L3 L4 L5 L6 L7 L8 L9 L11 L13 L14` and the same without `--t19`.
`fa274607159` seen on origin 01:08:46 PST before first pool start
09:08:38.884 UTC plus ~53 s offset (`graph/eval11/l14-trace.json:windows`).
`graph/attr11/t19/attempts.jsonl` matches eight failed exits; no case
measurements read from that attempt. Seven accepted R chunks, 1,567
unique receipt hashes checked against the assigned ranges. No overlap
with the eleven pool panels. The last two R chunks ended 09:28:23.762
and began 09:28:52.773 on the pool clock, around the complete K3a window
09:28:29.977–45.119 (`92b67d9a08a:graph/sk11/gate.json:start,end`).

Joined `graph/attr11/t19/l8a-r.jsonl:change` to the frozen prices and
`c295f7eb0b5:graph/eval11/l8-{release.json,labels.jsonl}`. No price drift.
Exclude 57 invalid pairs; 1,510 valid. Recomputed tied ranks in 10,000
paired draws (seed 11114). All five estimates and intervals match
`l8a-ranks.json:primary` within 1e−10, including total minus main-read
ρ +.73295 [.67166,.79220] and F0 minus F2+GA3 ρ +.37147 [.33872,.40469].
This uses the published paired counter changes, not differences of stage
medians. Association only; neither contrast isolates a refill coefficient.

## R84 — S30 census reproduces; do not impose an additions sign law

At `91274cfb63f:graph/eval11/*-labels.jsonl`, union the R83 eleven
panels (13,014 distinct bodies and problems), keep `resolved`, split by
`parts > natural`, count `observed < 0`. Gains: 448/3,279 removals,
24/9,455 additions. Eight of the 24 are in L13 alone. A nonnegative
clip is a hypothesis for a new registration, not a structural constraint
or a result on fresh labels. Do not treat sign accuracy as gain precision.

## R85 — K3b forecast freeze verifies before timing review

`359f4dadf66` observed 01:37:29 PST. `python3 -B tools/review11_sk.py
359f4dadf66 --prices` verified `graph/sk11/freeze.json` `a806dcc13296`,
all staged hashes, gate, jobs and `prices.json:all_sha256`. Replayed
identity, hint support, serialized endpoint references, grid, workspace,
tree and parallel partial traffic, cycle differences and log/percent
arithmetic over all 3,093 bills. 1,852 finite; exact projection onto
the original 64, 30 paired abstentions, 64 zero forecasts. No new
native model evaluation in this check. Keep the Double split-store
caveat (`shared/origami/src/origami/gemm.cpp:2560–2567`) and R82's
support distinction. Check the first actual pool timestamp separately.

## R86 — K3b exposed result verified from 32 raw batches

`88b39b93d53:graph/sk11/timed.json:start,batches` matched the R85
freeze and raw receipts. First batch 09:37:51.247 UTC pool clock,
after the 09:37:29 UTC origin sighting even before adding the positive
pool correction. Replayed each raw stdout with GPU masked and
`tools/perfwave9/trace.py:validate` on the assigned job, timed=True.
64 distinct ST and SA pairs with gates intact. For each four-event
block recomputed half log of inner product over outer product, negate
on odd blocks, then median of eight. All 128 match
`graph/sk11/effects.json:cases` within 1e−12. All 64 slower and above
own GPU maximum absolute SA (.00918–.02725 log across devices).

Recomputed all six same-support contrasts. Median absolute log error
F0 minus zero −.109878 on the 34 finite. On R82's 19 zero-hint cases
the difference is −.050336, 15 individually better, median latency
+40.82% (12 tree +32.96%, seven parallel +258.67%). This clears the
exposed signal rule, not a held-out test or an enablement case.

## R87 — W first wave custody, not a disclosure

`python3 -B tools/review11_shadow.py --custody 4` checked all 96
process receipts in order, four jobs, same binding, worker, command
digest, stdin and deadline. `prior.commit` always R81 B34. Actual
`prior.submitted_from` B34 twice then `60733a4fb12` twice (only notes,
ledger and status changed). Origin observed by 01:31:53 and 01:36:00
PST respectively, before their first job starts 01:32:13.713 and
01:36:36.521. Last first-wave end 01:39:42.464. No stdout, event or
label values opened. Check the repeat barrier and public P7 separately.

## R88 — D21c amendment checked before inventory review

`a106ec7cd10` seen 01:43:05 PST. Git export, GPU masked, pytest on
`orchestration/tests/test_slurm.py`: 21 passed. `orchestration/bin/ptslurm:options`
refuses pinning, exclusions and partition overrides on both inventory
tags. `orchestration/slurm_worker.py:binding,excluded` checks PCI and
VRAM even for a specific MI300X name on D21c, preserves the historical
physical exclusion only on B30 and drops incomplete readings elsewhere.
`tools/burst11/d21_register.py:inventory` and `tools/burst11/d21.py:bus_map`
require the retained set, not a preassigned count of seven. This does
not prove allocation order or success. Verify a second submission only
after a pre-payload hardware refusal. MI325X is not a replication.

`tools/review9_history.sh` on the active branches through R86 and B36:
the broader address-pattern hits were dotted tool/driver versions in
burst11 notes and inherited gfx950 Ninja wheel pins in sk11. No host
pattern hit there; repeat at final pins.

## R89 — E97 file and case counts verified

`f94efca888f:graph/eval11/mi300x-coverage.json` `4795bd6891ef` matches
the R83 panel list. Rebuilt the file-by-panel counts, repeat counts,
direction and GA splits from `*-labels.jsonl`, compared each score hash
and primary to `*-score.json`. 13,014 distinct cases, UIDs, symbols,
bodies and problems, 1,316 repeats. No collision on the latter four
with `l12-plan.json:rows`. **133** files, 79 represented in two panels;
do not sum panel file counts. R84 stands. The telemetry columns are
not a phase-wide utilization measure. Reviewer masked `ptgate smoke`:
36 suites, 1,050 tests passed in 165 s.

## R90 — first W repeat barrier verified, not a score

`python3 -B tools/review11_shadow.py --custody 6`: first two repeat
jobs submitted from `a106ec7cd10` (origin R88), B34 unchanged, 48/48
process receipts. First repeat started 01:43:17.314 PST, after R87's
01:39:42.464 end. No timed values read. The new `--result PUBLIC_W_REV`
path requires the public disclosure before checking raw slots, vetoes
and both first-pass paired intervals. Not run on held-out slots yet.

## R91 — K6 eligible set and prospective draw independently reproduced

`python3 -B tools/review11_sk.py 4281dd15b2b --offer`: matched all 771
IDs, compact row digests and two-arm ST command digests in
`graph/sk11/l15-supply.json` `45e4f9bd2652`. Independently joined
`f94efca888f:graph/eval11/history.json`, all 14 plans including L12,
L14's proof ledgers, the exposed list and the SHA-bound Double directory
(`graph/sk11/binding.json:host_sha256`). This checks the resulting set,
not a second extraction of every historical image.

208/1,052 zero-hint rows hit earlier problems; K5 excludes 71 more by
problem. Twelve of K5's 64 controls reuse prior problems (five through
L2, one L3, three L4, two L5, one L6), not prior bodies. That is fine
for an exposed panel, not fresh evaluation. On the 19 zero-hint controls
`88b39b93d53:graph/sk11/effects.json:cases` gives median ST log minus
F0 −.19981 tree and −.76204 parallel, confirming S32. No correction fit.

K6's 9421115 greedy draw gives 256, 168 parallel and 88 tree. No shared
Double-directory component; SHA-256 of the ordered compact ID list
including newline `63f30de0d664e986ee925502e176ccd12918cd7cff1295827e793bc373aba539`.
Compare against the actual registration and pre-existing R85 bills.
No live gate or timing authorization implied. D24 also applies to W.

## R92 — L8A byte ordering and K3b separation verified

`python3 -B tools/review11_attr.py d5a0aead7e3 f94efca888f --t19 A
L3 L4 L5 L6 L7 L8 L9 L11 L13 L14`. All 3,134 R/W receipt hashes
matched. Recomputed four copy ratios for each of 112 lane calibrations
from `graph/attr11/t19/runs.jsonl:controls`, all within 5%. On the pool
clock W 512–768 ended 09:37:42.702 UTC, K3b ran 09:37:48.372–09:38:08.743
(`88b39b93d53:graph/sk11/timed.json:start,end`), W 768–1024 began
09:38:50.188. No overlap with K3a, K3b or any R83 panel.

`graph/attr11/t19/l8a-{r,w}.jsonl:sizes`: subtract S from T, add the
T post, normalize by padded FLOPs. R valid 1,510, W valid 1,508,
intersection 1,456. Joint byte Spearman ρ against observed minus F0
+.66070; versus F2+GA3 +.28052. F0 by stream on own supports: main
read −.06195, post read +.66658, main write +.67522, post write +.65811.
These are sums and differences of stage medians, not R83's paired
request changes or direct HBM bytes (`tools/attr11/physics.py:fabric,
traffic_terms`). No change to pricing.

## R93 — B38 failure evidence and B39 scope verified

`a73d26ba7aa:notes/codex-burst11.md:B38` matches the saved scheduler
SHA `cdc0a89e40ac` and fetched output set (batch script, ID, worker
only). `e063b2ae781:orchestration/bin/ptslurm:startup_failure` admits
the paired failed records for failure reporting only. No MI325X device
evidence and no D21 replication. `graph/burst11/w-counter-d21c.json`
`a06bfc6a8a03` matches the registry and new worker. Only worker hash
changed vs `w-counter-remaining.json`; no cache retry. B34 timing file
byte-identical. `ptslurm:registration` calls check-frozen before remote
submission. B39's local refusal is runner testimony, not a timed event.

`tools/review9_history.sh` on S32, T22 follow-up, B39, CPU `259b784ba08`,
E97, K6 and reviewer `cd80f56134e`: no old base; same broad version
hits as R88. Repeat on final pins.

## R94 — W acquisition complete; not yet a label check

`python3 -B tools/review11_shadow.py --custody` passed on 192 process
receipts in eight distinct jobs. Third repeat submitted from `a106ec7cd10`;
fourth from `a73d26ba7aa`, observed on origin by 01:51:38 PST before
its start 01:51:51.285. End 01:52:36.376, within D25c. All commands
retain the B34 pin, binding, worker and registered order. Summing
`jobs/wh-{first,repeat}-*/out/receipt.json:start,end` gives 526.131 s
inside a 1,222.663 s span. Inter-job gaps are not GPU idle samples.
No event reads. Verify the transport digest and P7 label seal separately.

## R95 — B40 transport matches, E98 commitment separate

`python3 -B tools/review11_shadow.py --transport` verifies all 192
sets of stdout, stderr and clocks hashes, including the raw device and
gate prefixes against `40597fc501a:graph/eval11/w-gate.json:records`.
Ordered transcript digest `dd4625feca03…` matches `dbdee98bad8:B40`.
No event decoding. Each process falls inside its matching ptq ledger
start/exit pair (`jobs/wh-*/out/orchestration/ledger/ledger.jsonl:time`).
Those eight **command** windows total 461.064370 s in 1,218.109709 s;
R94's longer **job** windows include admission and cleanup. Neither
measures device utilization.

Saw `c77fdd7c51c:graph/eval11/w-commitment.json` on origin by 01:56:06
PST. Only the label digest `ae0e4e353fce…` and authority hashes, not
the labels, trace or score. E98 names K6, not a registration of L15.
Do not conflate the runner's transport hash with the label commitment.

## R96 — E99 passes on magnitude, not on gain precision

`python3 -B tools/review11_shadow.py --result ca1942c3d26` verified
`graph/eval11/w-reveal.json:all_registered` against all 14 plans and
the forecast blobs. L12 has the unchanged terminal witness. The E98
push at 01:55:55 PST preceded the 01:58:44 disclosure commit. No open
forecast; E100 at that commit is a protocol, not the L15 draw.

**Independent replay of measured data.** From `jobs/wh-*/out` on the
single D25d venue, the script matched the receipt hashes, device, pick,
serialized bindings, exact and patterned gates and all 27,648 timing
slots to `graph/eval11/w-trace.json:records`. All 1,344 mirrored log
contrasts and floors match `w-labels.jsonl` (E98 hash). Recomputed
first/repeat medians, leave-one-out resolution and two-pass counts,
errors, calls, wins and resolved sign hits for the five methods in
`w-score.json:contrasts`. No G/N or J/B veto; no drift in prospective
`graph/edits/codex-eval11-w.json` fields from `40597fc501a`.

WGM 8 → 1 B/N, 96 bodies, first pass, paired median absolute log
error differences with 10,000 body resamples at 11020: total − zero
−.01851 [−.02251, −.01383], total − issue −.01286 [−.01800, −.00848].
Both upper bounds negative. Median observed log −.02871 / −.02851;
36 resolved, 31 twice. Total predicts all 96 faster; 33 resolved gains
means 33/96 precision, **not** 33/36. No dispatch change. The endpoint
checks and magnitude result alone cannot establish a physical cause.

Replayed again after merging `df34e2249c6` into `5f67a698d7f`:
unchanged. Masked `orchestration/bin/ptgate smoke` on the pre-merge
tree passed 36 suites / 1,050 tests in 190 s. `tools/review9_history.sh`
on `5f67a698d7f`, E99, B40, `adfd0318f7c`, `3296eced585`, T22 and S32:
no old base. All ten broad matches added to reviewer history by this
merge are in the inherited gfx950 build manifests and `deps.sh` (R88);
those three files are unchanged from `be009d7c270`. The session pull
attempted to replay merged commits; aborted it before push, checked
both parents and fast-forwarded the remote without rewriting history.

## R97 — L15 registration and full alias closure reproduced

Observed E101 `f647b5253a4` on origin by 02:03:47 PST. S35 calls it
E100; E100 is the protocol, E101 the actual registration. Replayed
`python3 -B tools/review11_sk.py 4281dd15b2b --offer f647b5253a4`
against `graph/eval11/l15-{plan,screen,jobs,packets}.json`. This adds
the historical indexes to R91: 158,031 prior + 2,766 legacy + 10,331
Double entries. Joined the cached padded → stripped mapping with the
proof indexes, checked its digest `eeaa91c5d1fe…` and independently
traversed connected UID/symbol/text components. Problems exclude
individual shapes, not every other shape sharing a launch. The sorted
exclusion sets reproduce `screen.evidence.closed_sha256` `878262616628…`.
No component overlap across the draw or with exclusions. All 14 earlier
plans byte-identical, including L12. This is an index replay, not a new
binary extraction.

Reproduced the exact K6 draw (168 parallel, 88 tree) and 26 repeat IDs
from `tools/eval11/registry.py:replicas`. All 256 S/T command digests
and both serialized arms per body match `graph/sk11/binding.json`'s
bound data. K4 `359f4dadf66:graph/sk11/freeze.json` and all-price digest
unchanged. Pooled F0 − zero, 10,000 resamples at 11015; no eligibility
change or tuning. This does not verify live admission, projection or
release. Masked `orchestration/bin/ptgate smoke` on the merged base at
`1e7f5b454f7`: 39 suites, 1,152 passed in 199 s.

## R98 — B41 receipt semantics and counter record binding

`dc715b0aa10:orchestration/bin/ptslurm:status,main` distinguishes a
matching start without a visible exit marker from a failed start.
`NO_RESULT` cannot get past the fetch check. A failed queue query
can also look empty (`squeue ... || :`); this is not proof that the
job left the queue. Poll the original tag. Replayed the archived CLI
and worker under the device mask: `python3 -B -m pytest -q
orchestration/tests/test_slurm.py` 23 passed. This is the CLI file,
not B41's combined test count. No scheduler call.

Independently joined B8's eight `jobs/w-cache/out/counter_*/s*/run_*`
compressed tables: dispatch ID → kernel trace → API correlation,
matching process/thread with the API and kernel/agent/timestamps with
the trace. Odd IDs 5 through 1523 map to `hipExtModuleLaunchKernel`;
serializing the two counters by 1-based ordinal as in
`tools/burst11/w_counters.py:check` reproduces all eight digests in
`graph/burst11/w-cache-audit.json:coverage` (760 launches each). This
checks measurement integrity only, not evidence for a locality edge.

`74c9ca3fe6f:tools/eval11/blind.py:checked,stream_gate` pins the E101
jobs digest and requires all 256 gated pairs and no timed observations.
Still need the actual gate and K9 projection. No L15 labels inspected.

## R99 — E103 admission and K10 projection verified, not timing

`python3 -B tools/review11_sk.py --gate 08307130c5a 64281460328`
(device hidden) replays `graph/eval11/l15-gate.json` and the raw
`l15-blind2/gpu*-*` transcripts. The blind1 log reports unknown KFD
ownership and there is no local blind1 run directory. That is consistent
with E103's pre-dispatch refusal; not proof of remote process absence.
For blind2, `74c9ca3fe6f` snapshot digests match. GPU 4/5: 127/129
bodies, 20 batches, 2,048 pattern/arm checks, no slots or repeats.
Rebuilt PICK/BIND/SPACE/PACK expectations from E101 commands. Eight
helper calls on S parallel only. Exact-pattern checksums agree across
arms; the other three patterns test **within**-arm reproducibility,
not bitwise invariance to a change of reduction order.

E103 observed on origin by 02:10:59 PST; K10 by 02:11:38. All 256
`graph/sk11/held-l15.json:rows` match K4 bill digests, endpoints,
F0 and zero vectors, serialized launch identities and original caveat
(Double payload, model uses 4 B for split stores). `parts` is the
source count here; use `target_parts=1` for the edit. Digest
`e05cc3d7c6a8…` matches ptq and the prediction-only edit. D24 closed;
this is **not** the evaluator release or evidence of a timed launch.

## R100 — S33 arithmetic holds, but the sign advantage varies by panel

`python3 -B tools/review11_score.py ca1942c3d26 --signs` on the
previously disclosed `graph/eval11/*-{labels.jsonl,release.json}`
checks the respective commitments. Exclude A for the common price
comparison. Fp and F0 make identical removal calls. On 3,402 removals,
3,279 resolved: 73 wins, 56 losses, 15 unresolved out of 144 calls,
so precision 73/144, recall 73/448 and +17 resolved sign hits versus
always slower. Addition net hits: GA3 Fp −41, GA2 F0 −354, GA2 F2+GA3
−280. No W, GF, L12 or L15 rows in this comparison.

**Post hoc sensitivity, not a new primary.** Removal net stays positive
when leaving out any one of eight panels (+1 to +26) or any one of 100
files (+14 to +23). But L3 and L4 together contribute +30 (52 wins,
22 losses, 11 unresolved); all others together −13 (21, 34, 4).
Describe the pooled result, not a transferable gain rule. Preserve the
file and panel breakdown for any prospective phase-12 comparison.

## R101 — T23–24 match; the seventh gain does not replicate under profiling

`python3 -B tools/review11_attr.py 98a8256e97e ca1942c3d26 --t19 L13 L14`
under the device mask verified 23 completed ranges and the refused T20
attempt, including ledger and receipt hashes, five-minute limits and
separation from L13, L14 and both K3 runs. This snapshot precedes L15.

From `graph/eval11/l8-labels.jsonl` take **all seven** resolved GA2
gains, before filtering on profile outcomes. `raw_visits,float_wins`
replay `graph/attr11/t19/l8a-{r,c}.jsonl` against 14 raw `pmc.gz` and
stdout digests. Check serialized bindings, gate fingerprints, grids and
wave counts. Use the fifth dispatch group in each of six alternating
visits (`tools/add11/reader.py:visits`). Recompute paired EA request
changes with the T helper; separately decompose the profiled log time
using the measured busy counts and per-lane offsets from `runs.jsonl`.
This accepts the published clock support mask and calibration, not a
new calibration or a conversion of requests to HBM bytes.

Six profiles keep the sign. All six increase EA requests, pay for a
helper and save busy work (median log −.11238); two also save service
cost. On five with clock support, clock cost rises on all five and duty
cost falls on four. The seventh first-pass gain (`pw11-0779ac0f0a3a2b82`)
has profile log +.0040: main −.3541, helper +.3581, busy work +.2433.
Do not describe busy savings as common to every held-out gain.

`graph/attr11/t19/l7a-ranks.json:primary`: 370/384 usable. All five
paired estimates and intervals match at seed 11114. Total requests vs
F0 residual +.577 [.494,.649], vs F2+GA3 +.452 [.358,.536]; difference
+.125 [.079,.171]. Association on already exposed observations only.
`tools/review9_history.sh` at S35, E103, K10, T24, B41, CPU `e94663710ef`
and reviewer `20151fd4e8c`: no old base; broad match counts respectively
10, 0, 7, 10, 13, 10, 10 (see R88/R96). Repeat at final pins.

## R102 — CPU11 DONE verified at 26d8daaa283

R14–15 cover the original CPU scope; R96 and R98 cover E99 and B41.
Compared `graph/cpu11/w-score.json:score` with `ca1942c3d26`'s
`graph/eval11/w-score.json`. Comparison and margins identical; all
574 common scalar fields across seven contrasts agree exactly. This is
a subset, not byte identity: CPU11 omits the per-contrast rank,
comparisons, resolution fraction, median floor and always-slower count.
Both primary intervals pass; 33/96 gain precision still fails S9.4.
No claim about L2 or B8 counter directions follows. See
`notes/codex-cpu11.md:W3i,W2e` and `7692e1ca5c2` for the handoff.

`git archive 26d8daaa283 tools/cpu11 graph/cpu11 graph/edits` overlaid
on the reviewer base via private bind mounts with the device hidden:
`PYTHONPATH=tools python3 -B -m unittest discover -s tools/cpu11` passed
91 tests. All eight CPU11 entries in `orchestration/ledger/frozen.json`
match the committed bytes. Score and result edit hashes `2b9e0ddf066b…`
and `e2ff863cf55e…` match STATUS. Base `df34e2249c6` present; diff check
clean. `tools/review9_history.sh codex-cpu11` same ten broad hits as R101.
The 1,230-test smoke is the owner's report, not this focused replay.

## R103 — L9 does not show clear attenuation

`python3 -B tools/review11_attr.py 3893d2d9226 ca1942c3d26 --t19 L13 L14`
rechecked T25's 30 completed ranges plus T20, including digest checks
on all 6,168 primary job receipts. From `graph/attr11/t19/l9a-r.jsonl`,
102/105 pairs valid. `l9a-ranks.json:primary` reproduced: total EA vs
F0 residual +.313 [.1235,.4917], main reads +.043 [−.154,.240],
total vs F2+GA3 +.351 [.171,.516]. Paired difference −.038
[−.091,+.011]. An ordering with both residuals, not evidence that
the new price consistently attenuates it. Exposed profiles only.

## R104 — L15 release before launch and separate commitment

`tools/review11_score.py:stream_release` checks the E105 chain. The
push witnesses in `2af180a35dc:graph/eval11/l15-release.json` give
K4 01:37:32 → E101 02:03:19 → E103 02:10:49 → K10 02:11:38 PST.
All 24 staged inputs, 256 K10 vectors and the ptq receipt digest
`e563a03c3750…` match. E105 push at 02:17:14; independently fetched by
02:17:28, before the first batch lower bound 02:17:30.143 reconstructed
from `l15-timed1.clock` and `l15-timed1/gpu*-*.json:started`.
`fab5c8a26a0:graph/eval11/l15-commitment.json` witnessed on origin by
02:18:45, label digest `13750eb49018…`, without public labels. L14
replay also still passes at `ca1942c3d26`. No private labels consulted.

## R105 — E107 verified: parallel carries the pooled result

After seeing the separate seal, fetched `e60b0636fd5` at 02:21:09 PST.
Masked `python3 -B tools/review11_score.py e60b0636fd5 L15:$HOME/pt-data/codex-eval11/l15-timed1`
verified `graph/eval11/l15-{reveal.json,trace.json,labels.jsonl,score.json}`
and the evaluator edit against E105 and E106. All 15 P7 witnesses,
including L12's terminal refusal, accounted for. Raw 48 batches, 256
first passes and 26 same-GPU repeats after the barrier, 9,024 slots.
Checked S/T packets, fingerprints and 841 main calls per arm, helpers
only for 185 parallel S visits (168 first, 17 repeat). Eight MI300X,
750 W; suite 40.119 s, 27.90% zero-busy samples within that window.

`2af180a35dc:tools/eval11/suite.sh:8–26` creates the pool-side HOLD;
`tools/eval11/timed.py:run` requires it. I did not observe the remote
file directly. Compared raw pool-clock `start.json:started` to
`end.json:ended` with all 35 available T19 `runs/*/result` ranges at
02:21. None overlaps. `L8G-R-0256-0433-1` ended 6.065 s before the
suite controller started; `L8G-W-0000-0256-1` started 9.692 s after
it ended. Recheck these latest local ranges against the next attr pin.

Rebuilt median absolute log-error gaps with the registered 10,000
paired draws, seed 11015. All 256: **−.50958 [−.59934,−.34837]**;
parallel 168: −.60882 [−.72650,−.55652]; tree 88: +.00865
[−.05494,+.04910]. Median observed minus F0 log residual −.62129;
251/256 overpredicted. All slower, 253 resolved, no gain calls. This
prices removal of a native split, not activation of Stream-K. Retain
K4's Double store-width caveat and abstentions; do not correct the bias
using these labels.

**Post hoc sensitivity.** Removing one layout at a time gives gaps
−.522, −.487, −.439, −.514 (omit NN, NT, TN, TT respectively). F0 is
closer on 207/256 individual rows, including 52/88 tree rows. The latter
majority is not evidence that the registered tree contrast passed:
the statistic compares two medians, not how often one error is smaller.

## R106 — SK11 DONE verified at 4768117a999

Only notes and STATUS changed after K10. R82, R91, R97, R99, R104–105
cover the K4 domain, offer, registered draw, blind gate, projection and
evaluator handoff. Both `graph/sk11/{freeze,held-l15}.json` hashes match
the final ptq registry. `git diff --check df34e2249c6 4768117a999` clean;
base present. The first scratch import lacked fixtures at the expected
root. With `git archive 4768117a999 tools/sk11 graph/sk11 graph/edits
orchestration/ledger` overlaid read-only at the project root, device
masked and `tools/sk11/cpu.sh` Python path, `python3 -B -m unittest
discover -s tools/sk11` passes 28/28. The 1,180-test smoke is owner
reported. `tools/review9_history.sh` broad hits unchanged at SK11 7,
B42 13 and E107 0, no old base.

## R107 — B42 is an idle refusal, not a second measurement

`37d07a85664:graph/burst11/w-ea2.json:idle_refusal` names job 68906044.
The seven named evidence hashes match `jobs/w-ea/out`; both utilization
readings are 1%, `receipt.json` hash `6824d40f7324…` records idle false,
worker digest matches, log is the guard refusal and no command digest,
preflight or dispatch artifacts are present. `orchestration/slurm_worker.py:idle,main`
requires zero and refuses before writing the command digest. Compared
the B39 `a06bfc6a8a03…` freeze with B42: same binding and worker, EA
command and group copied exactly, new tag and evidence. All 20 burst11
ptq entries match. Enforce the one extra admission limit and no repeat
after any dispatch, including partial acquisitions. No EA result here.

## R108 — exact helper counts and ledger unions after the base merge

Masked `tools/review11_score.py dc89bcfcc41` on A, L3–9, L11, L13–15
with the R24 archive suffixes, then GF from Git. In addition to R24,
checked the current jobs and packets against each timing release and
required every arm's helper count to equal **841 × the number of
serialized helpers**, not just 0 or 841. The twelve pool suites total
1,205 batches, 13,270 first passes and 1,342 repeats, 467,584 slots.
1,380 S visits and 4,432 T visits have helpers. No mismatch, changed
seal or decision. GF still incomplete, no score. W separate (R96).

Compared `orchestration/ledger/{ledger.jsonl,frozen.json}` in each
merge to the multiset max of the parent lines and both orders of the
parent key union respectively. Counts (events/freezes) matched E108
`dc89bcfcc41` 1,734/110, attr `a9c21cf1627` 5,498/96, burst
`de09ca45cff` 1,755/112 and steering `2d4438a486b` 1,704/93. No drift
against the pinned bytes of any phase-11 path in those registries.

## R109 — S36 denominator and ratio clarification

`dd8678b838d:notes/claude-steer-11.md:S36` matches R105. From E108
`graph/eval11/*-plan.json:rows` for R108's twelve suites, unique on
each of ID, UID, symbol, body and problem (13,270 each), 137 files.
Union with `graph/eval10/{l,l2}-plan.json:rows` (26 files) gives
143/859, including four new L15 files. Not a fraction of all entries.

**Correction for the verdict.** Using `graph/eval11/l15-release.json:rows`
and `l15-labels.jsonl:observed` by `kind`, the 2.58× parallel and 1.75×
tree figures are ratios of median **percentage increases**, not ratios
of predicted to observed time. Median paired `(100+F0)/(100+observed)`
is 2.069× and 1.294× respectively (pooled 1.861×). Report the quantity
explicitly. A tree interval crossing zero is not equivalence.

## R110 — T26 point reversal does not establish a removal effect

Masked `tools/review11_attr.py 6535b13b043 dc89bcfcc41 --t19 L13 L14 L15`
verified 36 successful ranges (7,467 receipts) plus T20 with no overlap
against those suites or K3a/b. R105's adjacent ranges now committed.
`tools/review11_attr.py:ga3_ranks,raw_visits` reconstructed the median
paired total EA change from six last-of-five dispatches per valid
`graph/attr11/t19/l8g-r.jsonl` record, checked grids, waves, no helper,
receipt and input hashes, and matched the two `l8g-traffic.jsonl`
total EA ranks per direction using the published L8 prices and labels.

**Reviewer sensitivity only.** 10,000 paired body draws per direction,
seed 11114, sorted IDs and average ties; all defined. Additions (256/267)
ρ −.297 [−.425,−.164] against F0 residual but +.633 [.535,.719]
against F2+GA3. Removals (136/166) +.164 [−.033,.356] and −.056
[−.245,.143]. Retain the positive removal **point** sign, not a claim
of positive association across the population. No charge can be inferred
from this comparison of residuals on exposed cases.

`d47164134b0:notes/codex-burst11.md:B43`: both local queue snapshots
hash to `07d9816129ac…`. Pending estimates are not failures or timing.

## R111 — S37: check the unsplit endpoint as well as the conversion

**Post hoc, not a new price.** Masked R105 command at `dc89bcfcc41`
with `tools/review11_score.py:endpoint_errors`. Recovered first-pass
S and T medians separately from the eight alternating blocks, matching
`graph/eval11/l15-labels.jsonl:first.median_us` on every case. Divided
`64281460328:graph/sk11/held-l15.json:rows.*.cycles` by 2,100 cycles/µs
(`tools/sk11/price.py:pair`, checked against `delta_ns_at_model_clock`)
and then by the measured endpoint medians. These are model-clock
levels, **not** actual clocks or the registered within-block ratio.

| Reduction | Median model/measured S | S high | Median model/measured T | T high |
|---|---:|---:|---:|---:|
| parallel | .868 | 37/168 | 1.786 | 168/168 |
| tree | 1.195 | 79/88 | 1.553 | 86/88 |

The smallest parallel T factor is 1.355. A large predicted T/S need
not mean every component costs too much. The parallel conversion is
on **S** only (`graph/eval11/l15-packets.json`, R105). Holding T fixed,
overcharging that conversion would *decrease* the predicted ratio;
an undercharge would increase it. Any S37 diagnostic must count the S
helper, not reuse a GA2-addition T-helper assumption. Inspect unsplit
T separately. No component or hardware cause identified, no refit.

## R112 — E108 masked QA before final pin

At `dc89bcfcc41`, overlaid archived `tools`, `graph/eval11`,
`graph/edits` and `orchestration/ledger` read-only on the reviewer
base in a private mount namespace with the device masked. `PYTHONPATH=tools
python3 -B -m pytest -q -p no:cacheprovider tools/eval11`: 203 passed.
History broad counts at E108/T26/B43/S36 and reviewer `1a880145922`:
10/10/13/10/10, no old base (`tools/review9_history.sh`, R101). E108
now includes the base matches. Not a DONE claim or final history check.

## R113 — T26 refusals and matched request/byte support

Replayed R110 at `6535b13b043` with `tools/review11_attr.py:ga3_traffic`.
For **all** 433 L8G bodies in each traffic pass, verified the raw
dispatches and independently reconstructed wave and size refusals
before computing calibrated stage medians. Exactly 41 R and 48 W
refusals; no counts, sizes or changes used from those rows. Results
match `graph/attr11/t19/l8g-{r,w,traffic}.jsonl` and the calibration
flags in `runs.jsonl:31–34`. Byte estimates are pre-MALL, not HBM.

**Post hoc common support.** Of the 267 additions, 239 have both byte
estimates. Spearman against the F0 residual is −.311 for total EA
request change and −.363 for byte change. Of 166 removals, 118 have
both: +.196 and +.213 respectively. Request vs byte ranks correlate
.964 and .963. The point signs survive restricting to the same bodies;
this is not independent replication and says nothing about the rejected
profiles. The R110 interval on 136 removals is not an interval on 118.

## R114 — T27: native post is a proxy, not the serialized helper

`2e609d2d7c3:notes/codex-attr11.md:T27` is a contract on revealed
L15 cases, not a counter freeze. The proposed log decomposition adds
up and puts the conversion on S. The separate native reduction is
indeed added by `aae621c0749:shared/origami/src/origami/gemm.cpp:3513–3515`;
`gemm_extensions.cpp:517–523,588–592` does not put that charge in
`fixup_cycles`. Two more limits on interpreting the post gap:

* The **read** side also uses four bytes per partial, not just K4's
  split store. See `shared/origami/include/origami/heuristics.hpp:53–54,69`
  and `shared/origami/src/origami/gemm.cpp:3384–3391` at the same pin.
  Compare K4's logical 8-byte Double partials in `359f4dadf66:tools/sk11/price.py:endpoint`.
* F0 models 256 threads and vector width max(1, floor(4 / D bytes))
  = 1 for Double (`gemm.cpp:3364–3374`). The actual helper uses width
  2 for even M above 2,048 output elements, otherwise 1 here
  (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4536–4562,4580–4584`).
  Masked R105 replay at `dc89bcfcc41`, `tools/review11_score.py:stream_rows`:
  all 168 `graph/eval11/l15-packets.json` S helpers match the latter
  group count, shape, split and thread width; **153/168** differ from
  the scalar model grid. Applying the same ceil(groups / 304) rule to
  both grids changes the round count on **82/168**. Not measured rounds.

Keep T27's native price unchanged. Do not call its post term an exact
launch model or its discrepancy a measurement of launch overhead. An
undercharge on S would raise predicted T/S; an overcharge would lower
it. The net effect is not identified by packet inspection. This also
qualifies the last sentence of S38's R111–112 bullet.

## R115 — E109 archived W replay verified

At `47b4ff5edc1` in a scratch shared clone with detached HEAD at that
pin and `git archive` of `tools`, `graph` and `orchestration`, masked
`PYTHONPATH=tools python3 -B -m pytest -q -p no:cacheprovider tools/eval11`
passed 205 tests including the numeric UID and L12 exclusions.
`python3 -B -m eval11.shadow_audit score` reproduced E99 digest
`61b42eea4d9a…` and both R96 intervals. A private bind of an empty
file over `graph/eval11/w-score.json` refused against `ca1942c3d26`
before launching the archived verifier (`tools/eval11/shadow_audit.py:archived_score`).
This is read-only replay, not a new reveal. Reviewer tree masked
`orchestration/bin/ptgate smoke`: 39 suites, 1,152 passed in 168 s.

## R116 — eval11 DONE verified at 4217e6083f9

Only `sessions/codex-eval11/STATUS.md` changed since R115. Verified
all 17 `graph/eval11/` SHA-256s in `orchestration/ledger/frozen.json`:
14 releases, L12 terminal, W qualification and W forecast. Enumerated
`graph/eval11/*-plan.json` (15). For each of the 14 `*-commitment.json`
files, `labels_sha256` matches current label bytes and the first add
(`git log --diff-filter=A`) strictly precedes the label add by ancestry.
Only L12 has no labels. Exactly 13 scorecards: R108's twelve MI300X
panels plus R96's W. GF remains descriptive and L12 retired. History
order alone would not establish push time; the per-panel live receipts
and replay checks above still apply.

`df34e2249c6` is an ancestor, `git diff --check` clean, no old base.
`tools/review9_history.sh` broad matches unchanged (10 each at final
eval and reviewer `3c0181f032b`, R96). The 1,357-test full smoke on
the evaluator branch and zero host hits at `47b4ff5edc1` are owner
attestations; R115 is my separate run.

## R117 — T27 probe and endpoint scale before the counter freeze

`40e3c949bde:tools/attr11/prepare27.sh`: recreated the source with
`bash tools/perfwave9/build.sh prepare NEW_DIR`, then `patch -s --batch
--fuzz=0 -p1` in that directory with `64281460328:tools/sk11/double.patch`
and `068b9378bfc:tools/add11/probe.patch`, in order. `probe.cpp` hashes
`f59d0dc0c742…` → `d2dffd813dc2…` → `d3bf18adc612…`. Second matches
the local original checksum, third matches the local T27 instrumented
source byte for byte. No binary or acquisition verdict yet. The last
patch changes the timed loop to six alternating pairs of five calls,
not the launch binding or gates.

**Scale check on already revealed data, not clock measurements.** For
each arm divide `64281460328:graph/sk11/held-l15.json:rows.*.cycles`
by 1,000 times `4217e6083f9:graph/eval11/l15-labels.jsonl:first.median_us`
(R111). T median cycles/ns 3.751 parallel and 3.261 tree, above 2.31
on 168/168 and 86/88 respectively. T grids span 3–65 and 6–152 groups
respectively (`graph/eval11/l15-packets.json:T.launches[0].groups`).
The T27 factorization in `notes/codex-attr11.md:T27` cancels g and
busy cycles algebraically; its terms are not independent explanations.

At the top accepted rate, the duration needed for 262,144 corrected
cycles is 113.48 µs (`tools/ga3_10/clock_read.py:FLOOR`,
`tools/busyrate9/gemm.py:classify`). Unprofiled medians below that
duration: parallel S 132/168 **including conversion**, T 62/168; tree
S 60/88, T 58/88. This flags potential selection in paired clock
support. It does not classify individual profiler visits. Keep the
original cuts, report T-only and paired support separately.

## R118 — T27 admission reserves time but trusts each elapsed interval

**Synthetic, not evidence of a real overrun.** Masked import of
`8ea83c10cbb:tools/attr11/run27.py:budget` from `git archive` with
`DATA` and `FROZEN` redirected into a temporary directory. Wrote one
`MODE-1/result/{start,end,release}.json` set per prior pass, matching
tag and digest, eight zero codes, two seconds between passes. All six
ordered prefixes (55 s per prior pass) admitted the right next pass.
Wrong order, duplicate C, failed or unfinished release refused. Two
150 s passes admitted W; adding 1 ms to the second refused it. These
paths are relative to the **remote** `DATA`, not the local `runs/`
mirror (`tools/attr11/queue.sh:61–64,135–154`).

But +210 then −1 s, even +301 then −2 s, admitted W: only the sum
is checked. Require positive, nonoverlapping intervals each <300 s
and total ≤600 s including the last chunk, even without a subsequent
admission. Relayed. The freeze landed during this check: do not alter
its bytes. Check actual receipts independently of that guard.

## R119 — T19 clock support from raw visits

Masked `python3 -B tools/review11_attr.py 40e3c949bde 4217e6083f9
--t19 --clocks A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15` verified 39
completed ranges, the one T20 cutoff and no overlaps. For the four
complete C panels, `clock_sample,clock_support` independently checked
the six fifth-call visits, wave and counter validity, offset correction,
262,144-cycle floor, GHz and duty bounds, refusal counts, endpoint and
paired medians, and support for the full bill and its clock split.
Compare `40e3c949bde:tools/attr11/physics.py:clock_sample,clock_terms`.

| C panel | bodies | S ≥4 | T ≥4 | paired ≥4 | valid bill ≥4 | valid split ≥4 |
|---|---:|---:|---:|---:|---:|---:|
| L7A | 384 | 53 | 53 | 52 | 384 | 52 |
| L8A | 1,567 | 613 | 632 | 611 | 1,565 | 611 |
| L9A | 105 | 14 | 20 | 14 | 105 | 14 |
| L8G | 433 | 202 | 244 | 202 | 433 | 202 |

All matched. In particular **42 L8G bodies support T but not paired
clocks**. The number of bodies with a valid work/service bill is not
the denominator for duty or clock. Separately replayed the established
`tools/ga3_10/clock_read.py:calibrate` for every C lane in
`8ea83c10cbb:graph/attr11/t19/runs.jsonl`, including receipt digests:
94/94 matched; maximum of 376 group-level median errors .00573 clock
and .02168 duty. Ten synthetic checks of the reviewer classifier passed,
including the exact cycle floor and one cycle below. No price change.

## R120 — T27 freeze verified before review of receipts

Observed `6f68f2f94d0` via `git ls-remote` at 02:42:27 PST. Registry
time 02:41:32.845477, digest `6b3436531849…`. Masked `python3 -B
tools/review11_attr.py 6f68f2f94d0 4217e6083f9 --t27` checked staged
sources, 14 peer inputs, the recorded T1 stack, R117 source, E107
evidence hashes, both private job manifests and both public vectors.
Exact original commands and gate fingerprints; only the instrumented
probe replaces the timing probe in the build record. Compared all
512 endpoints with `64281460328:graph/sk11/held-l15.json` totals and
`4217e6083f9:graph/eval11/l15-{plan,packets,release}.json`. Checked
grid, waves, padded work, logical partial bytes, 9,900-cycle intercept
plus tile and post, proxy and actual S-only helper, and original deltas.
168 parallel, 88 tree. No new native calculation or remote binary
attestation here. The exposed `CRW` schedule is not a new held-out
test. First actual dispatch, cap and completion still need receipts.

## R121 — B44 private and published dispatches agree

At `1564e816dbf`, recomputed every `graph/burst11/` digest in
`orchestration/ledger/frozen.json` (20). Filter `ledger.jsonl` on
the same prediction prefix, retaining raw lines and LF: 36 entries,
SHA-256 `ffef54613c412f4ad35bf3b9dd955857a5062ced3bac91abc5948b3161888125`.
Zipped alternate starts/exits, matched each pair to its private
`jobs/<tag>/out/orchestration/ledger/ledger.jsonl` and checked for
nonempty private ledgers missing from publication: none. Independently
checked `prior.json`, commit ancestry, command/worker digests, unique
tags and job IDs, cards, binding, ordinals, admission flags, chronology
and successful exits against the raw receipts. No overlaps. Compare
`tools/burst11/receipts.py:checked_job`. Seven gate-kind (including
admission), ten timed, one counter, **not** a W2 EA or D21 payload.
Both inventory and refusal JSONs match one raw receipt each. This does
not predict scheduler capacity.

## R122 — R118 fixed before dispatch; separate replay bug

Observed `e3cd11acb7a` on origin at 02:45:25 PST. Verified
`graph/attr11/t27/budget.json` (`0ebd7993e04f…`, sealed 02:44:22),
original forecast bytes and all effective staged sources. Masked
`pytest -q -p no:cacheprovider tools/attr11/test_budget27.py` on an
archive: six passed. Repeated the R118 temporary-directory harness on
`tools/attr11/run27.py:budget`: all six 55 s prefixes and two 150 s
passes admitted; both negative-duration counterexamples, 0, 300 s
and 300.000001 s cumulative refused. Twelve checks passed. The final
600 s bound still needs actual receipts.

**Correction sent:** `tools/attr11/plan27.py:168` uses
`released.T27_PIN`, absent in `tools/attr11/released.py` at this
revision (`git grep T27_PIN` finds only the use). On reaching that
line offline regeneration would fail. Use `budget27.FORECAST_PIN`
and recheck bytes. This does not affect `run27.py:execute`; preserve
both seals and do not repeat acquisition.

## R123 — T27 parallel C first-pass replay, provisional

Masked `python3 -B tools/review11_attr.py e3cd11acb7a 4217e6083f9
--t27 --runs`, on the local mirror of `L15P-C-0000-0168-1/result`.
Pool start 10:45:27.088 UTC, already after both origin sightings
before the positive correction (R120, R122); elapsed 84.745 s. All
eight lanes, 750 W, ROCm 7.2.0. Verified `start.json`, `release.json`,
`end.json`, lane ledger pairs, command hashes, same-arm gates, S-only
post, call counts, dispatch geometry and fifth-call waves. Replayed
`tools/ga3_10/clock_read.py:calibrate` and the R119 cuts. Of 168 bodies,
10 have a wave flag on at least one visit. S clock support 19, T 103,
paired 18; **85 T without paired support**. Not a panel-wide clock
explanation.

`tools/review11_attr.py:t27_costs,t27_intervals` from raw C visits
and `4217e6083f9:graph/eval11/l15-labels.jsonl`, sorted body IDs,
10,000 paired draws, seed 11114. On 167 bills with ≥4 valid visits:
mean main gap −.55764 [−.58849,−.52626], S post contribution gap
−.17660 [−.19219,−.16146], main minus post −.38104 [−.42349,−.33660],
unprofiled minus profiled +.02607. Work −.53664, service +2.35288.
T endpoint on its own valid counts (167): mean tile/work log gap
+.70159 [.65721,.75138], normalized service −.15631, profile +.02825,
launch +.02875. These are descriptive identities on exposed data,
not a causal attribution. No full-stratum verdict until the other
passes, cap, publication and receipt hashes are checked.

## R124 — R122 corrected; T28 publication matches raw C

`eb3c13afbdf:tools/attr11/plan27.py:168,193` now uses the original
forecast pin and requires byte equality on replay. Both seals and
the prediction vectors remain identical to R120/R122. Owner reports
a masked regeneration; I checked the code and digests, not a separate
native rebuild. Masked R123 command with `eb3c13afbdf` instead of the
runner pin: `tools/review11_attr.py:t27_published` matched all 64
published ledger entries, `graph/attr11/t27/runs.jsonl:1` and all
168 ordered receipts. Recomputed eight calibrations. For every fifth
call compared duration, CU work, total and active sums, corrected
cycles and flags against `graph/attr11/t27/l15p-c.jsonl:visits`:
1,008 each of S, Sp and T matched. All six visits valid for the bill
on 158 bodies and for paired clocks on ten. R123 counts reproduced.

**Mirror only at this pin:** `L15P-R-0000-0168-1` and
`L15P-W-0000-0168-1` started at pool 10:47:41.003 and 10:49:12.942
UTC and took 85.570 and 84.951 s. Checked all 336 launch transcripts;
5 and 12 bodies with wave flags respectively, before size checks.
Parallel C/R/W total 255.266 s. Under `tools/attr11/budget27.py:spent`,
tree C+R must together cost ≤44.734 s for admission of tree W, even
though the final limit is 600 s. No partial tree claim if stopped.

## R125 — L9G R refusal overlap

At `eb3c13afbdf`, replayed `tools/review11_attr.py:widths,ga3_traffic`
on eight L9G R chunks and `graph/attr11/t19/l9g-r.jsonl:1–1822`.
Matched commands, gates, visits, refusal reasons, supported sizes and
median T−S of simultaneous read+write requests. Additions: 1,541,
16 wave flags, one size flag **on an already wave-flagged body**,
1,525 valid. Removals: 281, five wave, one size, 275 valid. Spearman
of total change per million padded FLOPs vs observed minus F0 in log
units −.19080 and −.02835 respectively (released L9 labels and T19
forecast, no conditioning on W). No final traffic verdict. All 48
mirrored T19/T27 intervals through parallel R were nonoverlapping.

## R126 — B45 is a silent instrument, not zero traffic

`50f8d10079f:graph/burst11/w-ea2-audit.json` digest `451164da748f…`.
Matched the `37d07a85664` freeze, idle admission, private and published
counter ledger pair 02:49:03–02:50:16 PST. No counter ledger on the
earlier `w-ea` refusal. Rehashed every process file, joined each
`run_counter_collection.csv.gz` dispatch to `run_kernel_trace.csv.gz`
by ID, correlation, agent, queue, kernel and timestamps, then joined
the API trace by correlation. Each of eight processes has 1,523
dispatches; GEMMs are IDs 5,7,…,1523, two kernel IDs. Each dispatch
has exactly one read and one write event. **Both events read zero on
all 6,080 GEMMs and all 6,104 other dispatches.** Re-encoding GEMM
ordinals as in `tools/burst11/w_counters.py:check` gives `7abb864e9ad3…`
eight times. Refusal and no score are correct. No byte estimate.

Masked reviewer smoke: 39 suites, 1,152 passed in 138 s. Broad
`tools/review9_history.sh` counts at `b647cf666f6`, `eb3c13afbdf`,
`1564e816dbf`, `3aec39d5803`: 10, 10, 13, 10; no old base. This
is not the final exact host scan.

## R127 — T27 exposure and budget closed, no tree attempt

Masked `python3 -B tools/review11_attr.py e9c59145ce0 4217e6083f9
--t27 --runs` verified all 504 parallel jobs, 183 published ledger
events, both seals and three nonoverlapping intervals (255.266 s).
`graph/attr11/t27/accounting.json:omitted` is a decision not to start
tree, **not** a measured limit violation or a failed tree experiment.
No mirrored tree dispatch or published attempt. The 44.734 s in R124
is room before the last reservation, not the remaining 600 s budget.
The R123 main and post gaps, paired contrast and T tile/work interval
reproduced on their separate masks. Both primary contrasts clear zero
on these exposed parallel profiles only. No correction to the held-out
score, no attribution to clocks on unsupported visits.

Checked `5fd703c47f6:graph/edits/codex-attr11-t27-observed.json`:
all 11 artifact hashes, forecast, runner seal, original evaluator labels,
structural fields, parallel statistics and null tree counter branch
match the pinned sources and `graph/attr11/t27/atlas.json:groups`.
The sparse-grid versus helper experiment in `notes/codex-attr11.md:T29`
is a proposal, not a tested replacement. Keep the abstentions.

## R128 — fewer writes, usually more total requests

Same command, `tools/review11_attr.py:t27_controls,t27_traffic,t27_ranks`.
Replayed all 16 traffic control sets via `tools/add11/attribution.py:control`.
From raw fifth calls matched all stages including Sp, every wave/size
refusal and all 336 published rows at `e9c59145ce0:graph/attr11/t27/l15p-{r,w}.jsonl`.
R: five wave flags, 163 accepted. W: twelve wave flags and one separate
size failure, 155 accepted. Joint 151; no replacement.

All 163 R bodies reduce EA writes but 153 increase main reads and 119
increase reads including the disappearing helper. Total requests rise
on 100, median +96.106 per million padded FLOPs. Spearman vs original
minus F0 log residual +.54348 [.40552,.66584]; main reads alone +.58924
[.46438,.69579]. The paired difference spans zero [−.12630,+.02933]
(10,000 draws, seed 11114). Hit fraction falls on 150/155. Joint bytes
increase on 105/151, median +7,091,200 B vs −16,777,216 B logical partials.
Correlation +.031 raw, −.144 normalized. **Do not equate removing the
partial stream with saving total traffic**, or EA with HBM. This is not
an operand identification. Masked `--t19 L14 L15` regression at the
same pins also passed through L9G R; no new T19 verdict.

## R129 — W2 closed: wave geometry alone survives

`python3 -B tools/review11_w2.py d8e51062dae w-cache w-ea2 w-sq w-size`
independently matched the four `graph/burst11/w-*-audit.json` records
and ledger pairs. Matched the process and stream hashes, API calls and
dispatch order, trace and counter IDs, launch geometry and timestamps.
32 processes, 48,736 dispatches including 24,320 GEMMs. All 6,080 SQ
GEMMs match 1,156/1,404/572/704 waves by case, derived from the grids
and thread counts in `3a1b9fb43ac:graph/cpu11/w-pilot.json:cases`.
All eight other metrics are silent throughout their respective GEMMs,
including VALU and each size. Independently matched the four job IDs,
digests, null contrasts and counts in `graph/edits/codex-burst11-w.json:measured_delta.B8_counters`;
the four `run.end − run.start` windows sum to 304.1752 s. B46–47
refusals are correct. No test of the predicted VALU shift, traffic or
miss direction; no change to the separately scored W timing.

## R130 — L15 is missing from the generic steering table reader

Masked `python3 -B tools/steer11/northstar.py L15=4217e6083f9:graph/eval11/l15-score.json`
at `e9441fb8b9f` fails with `KeyError: 'summaries'` at line 32. Use
`population` for GA4 as in `tools/review11_score.py:check_labels`, or
print a separate L15 row. Do not average the parallel and tree cells.
Verified `graph/eval11/l15-score.json:population` at the evaluator pin:
256 bodies, 253 resolved; F0 median absolute log error .62129, rank
.97068 [.95833,.97840], hits 253 versus 253, no gain calls. Table
tool issue only; no change to E107. Sent to steering.

## R131 — file sensitivity of the registered primaries

Masked `python3 -B tools/review11_score.py 4217e6083f9 --files` checks
the 12 `graph/eval11/*-commitment.json` label and release seals, takes
the method pair from each release and matches all 13 MI300X primary
counts and point estimates before deleting one logic file at a time.
**Post hoc descriptive checks only**, not intervals or new decisions.

| Primary | Files with negative within-file gap / represented | Range after omitting one file |
|---|---:|---:|
| A GA2 | 0/3 | +.00058 to +.00724 |
| A GA3 | 9/20 | −.03908 to +.01139 |
| L3 GA3 | 47/47 | −.18310 to −.17818 |
| L4 GA3 | 36/47 | −.03765 to −.03303 |
| L5 GA3 | 5/5 | −.27655 to −.25374 |
| L6 GA3 | 4/4 | −.25465 to −.23067 |
| L9 GA3 | 6/6 | −.39051 to −.36992 |
| L13 GA2 | 1/5 | −.01455 to 0 |
| L14 GA3 | 4/4 | −.45332 to −.29126 |
| L15 GA4 | 4/4 | −.52163 to −.43900 |

All seven **multi-file** passing primaries keep negative point estimates.
This does not mean a pass in every file. L7 GA2 (384), L8 GA3 (433)
and L11 GA3 (405) each come from just **one** file. L8 as a whole
has four. Distinguish kernel holdout from file holdout in the verdict.

## R132 — work, service and matched clock errors verified

R119 masked command at `5fd703c47f6` with the same evaluator. Extended
`tools/review11_attr.py:visit_costs,clock_support,paired_report` to
rebuild all work/service terms from the fifth calls, then average only
over valid visits and separately over the intersection with valid main
clocks. All 2,487 bills and 879 splits match, including the helper
charge. Checked hashes of the paired case lists and median absolute
log errors by method, direction and dtype for ≥4 and six paired visits
in `graph/attr11/t19/{l7a,l8a,l8g,l9a}-clocks.jsonl`.

On 47 L7 all-six pairs, Fp improves pooled endpoint error .25216 to
.18924 versus F0 but worsens change error .03996 to .09168 (unchanged
clock .02143). L8 GA3 all-six shows why direction matters even with no
pressure treatment: F0 versus unchanged change error .02389 vs .01257
on 86 additions, .11718 vs .21464 on 89 removals. These are exposed
clock diagnostics, not extra held-out accuracy tests.

## R133 — S42 closes R130

Replayed R130 with `8c86dbd55ba:tools/steer11/northstar.py`, adding
`L11=4217e6083f9:graph/eval11/l11-score.json` before L15 and appending
`--methods F0,Fp8`. L15 pooled now matches R130; parallel and tree print
separately, 168/168 and 85/88 resolved. L11 omits empty GA2 as intended.
The L11 pooled and GA3 rows both count the same 405 bodies; never sum
across levels. Reviewer `ptgate smoke` in the private device mask passed
39 suites, 1,152 tests in 140 s. Ruff clean on both changed scripts.

## R134 — T30 reversal reproduced on fixed R support

`32965e049e6:graph/attr11/t19/{l8g,l9g}-steps.jsonl` vs the same
prefixes' `-r.jsonl:change[0]`, `-predicted.jsonl:padded,dtype,natural`
and `4217e6083f9:graph/eval11/{l8,l9}-{labels.jsonl,release.json}`.
Recomputed all ten aggregate/dtype support hashes from sorted case IDs
after the R refusals (no W or clock cut). Used SciPy Spearman on
requests per million padded FLOPs vs observed minus each price in log
units and vs each successive log price shift. All ranks, undefined
constant shifts, changed counts, median shifts and errors matched.

On additions Fp→F2 flips the rank −.297→+.683 on L8 (256 pairs) and
−.190→+.678 on L9 (1,525 pairs), **while increasing median absolute
error** .1676→.2393 and .3292→.3487. After refill the errors are .1788
and .2998: opposite net directions versus Fp. R-supported removals have
no refill change. A correlation reversal is not an accuracy improvement
or an independently identified physical cause. Exposed only.

## R135 — reviewer correction: count a helper on either side

R132 added a T19 comparison to a shared reader. Its first T27 regression
failed on `sk11-f526d568326faff7`: my `visit_costs` added Tp to T but
omitted Sp from S. The published first bill correctly has main +2.83485,
post −.53097 and full +2.30388 (`32965e049e6:graph/attr11/t27/l15p-c.jsonl:1`).
Fixed `tools/review11_attr.py:with_helper,visit_costs,traffic_terms` to
include each arm's own helper before taking a time ratio or subtracting
request totals. Main-only quantities still exclude helpers. Synthetic
no-helper, Sp and Tp checks passed, including uncalibrated and refused
traffic. Masked `python3 -B tools/review11_attr.py 32965e049e6 4217e6083f9
--t27 --runs` now matches 167 bills, 18 splits, 336 traffic records
and the R127–128 results. No peer data or verdict correction.

## R136 — main writes also order GA2 addition errors

Masked `python3 -B tools/review11_attr.py 964144259cb 4217e6083f9 --t19
A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15`. `check_traffic,ranks` use
the same valid R bodies for every column. Within each fifth-call visit
take T−S for the indicated main requests, Tp for the helper, and
T+Tp−S for the full change. Median over six visits, per million padded
FLOPs, then Spearman vs observed minus F0 log T/S. Full and main reads
match `graph/attr11/t19/{l7a,l8a,l9a}-ranks.json:primary`, including
the original paired contrasts and intervals. Other columns **post hoc**.

| GA2 | n | Full | Main reads | Main reads+writes | Main writes | Helper reads+writes |
|---|---:|---:|---:|---:|---:|---:|
| L7 | 370 | .577 | −.090 | .543 | .542 | .626 |
| L8 | 1,510 | .677 | −.056 | .668 | .683 | .665 |
| L9 | 102 | .313 | .043 | .302 | .291 | .152 |

The registered comparison drops both the helper **and main writes**.
Keeping main writes but dropping the helper leaves the rank within .034
of full in all three panels. Do not attribute the contrast to a helper
alone, or interpret these correlated terms as independent prices.

## R137 — T31 verified on matched bodies

R136 command: all 52 completed ranges and the T20 cutoff reconciled.
On the 40 traffic ranges `traffic_controls,check_traffic` replayed 320
lane control sets and **8,622** published records (4,311 each R/W),
including rejected visits, calibrated sizes, all eight per-stage counts
and the six R differences. L9G W had 15 wave and one size rejection
on distinct bodies (1,806/1,822 valid). Separately checked all six
`964144259cb:graph/attr11/t19/l9g-traffic.jsonl` direction/dtype rows:
R support digests, request, byte and hit changes against each price's
log residual, pressure ranks and modeled-zero counts. Used the R sizes
×512/padded and `l9g-predicted.jsonl:arms.*.pressure` at S, T and T−S;
alignment of changes −.294 additions vs +.891 removals. Compare T31's
`tools/attr11/traffic.py:pressure,summary`. Not a measured HBM rate.

**Post hoc intersection**, `tools/review11_attr.py:ga3_ranks`: on the
same **238 of 269** L9 GA3 removals with joint sizes (14/17 BF16,
224/252 fp8→BF16), write requests fell, total requests and bytes rose,
and main hit fraction fell. Likewise 82/118 L8 GA3 removals. For the
hit comparison use hits/(hits+misses) from the W pass; requests come
from R. These are matched incumbents across separate passes, not
simultaneous hardware samples. The write reduction is not evidence of
a net traffic saving. No new forecast or model change.

## R138 — paired clock support changes the apparent time ranking

**Post hoc, exposed.** Compare the same two frozen *time* forecasts
on GA3 additions, split by whether at least four of six C visits had
both main clocks accepted. This is not the registered primary or a new
decision rule. Errors are medians of absolute log T/S errors vs the
original eval11 observations, not the profiled durations. S is median
first-pass incumbent time in µs. P = paired; U = remaining bodies.

| Panel | P / U | S µs P / U | P: F0 → F2+GA3 | U: F0 → F2+GA3 |
|---|---:|---:|---:|---:|
| A | 17 / 286 | 269.66 / 62.41 | .16366 → .11464 | .32858 → .35769 |
| L3 | 13 / 487 | 285.43 / 18.04 | .16277 → .02532 | .18186 → .21210 |
| L4 | 18 / 482 | 347.02 / 19.58 | .16387 → .03244 | .17183 → .19310 |
| L5 | 51 / 973 | 267.65 / 20.03 | .16714 → .03091 | .17645 → .20503 |
| L6 | 48 / 988 | 264.58 / 22.31 | .21563 → .03936 | .22292 → .21394 |
| L8 | 90 / 177 | 335.11 / 44.91 | .09257 → .05437 | .22747 → .25531 |

F2+GA3 beats F0 on the paired subset in **six of six** panels but
loses on its complement in **five** (exception L6). Clock-supported
bodies have much longer incumbent times. Do not infer a whole-panel
time ranking from them or use clock validity to filter held-out scores.
This does not identify which price component explains the differences.

Masked `python3 -B tools/review11_attr.py 964144259cb 4217e6083f9
--clocks A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15` for T1; insert
`--t19` before `--clocks` for the follow-up. `paired_report,clock_selection`
check the sealed label and release hashes in the corresponding
`graph/edits/codex-attr11-{,t19-}forecast.json`, directions, case sets,
paired ID digests and published `first_us` and clock errors by dtype
and direction against `graph/attr11/{,t19/}*-{c,clocks,predicted}.jsonl`.
8,203 T1 + 2,489 complete T19 bodies matched. Separately checked
every `delta_pct` field against the original releases for all 12,919
planned bodies, including the two unfinished groups. No price drift.

## R139 — endpoint and calibration replay

Extended the T19 `--clocks` replay to check raw GHz, corrected GHz,
GUI fraction and CU duty medians for every supported stage, including
Tp, and absence of these fields otherwise. `tools/review11_attr.py:clock_controls`
now repeats the R119 calibration check in the same audit. First reviewer
comparison included the unexported `records` array; compare the receipt
digest and exported summary, per `964144259cb:tools/attr11/read.py:controls`.
On R138's T19 snapshot all 94 controls (one six-lane and eleven eight-lane
ranges) and 2,489 C records matched, including invalid visits. Raw fields
from R119's fifth calls: GRBM sum / (8 × ns), GUI sum / GRBM sum,
PT_DUTY / (304 × corrected GHz × ns). No peer correction.

## R140 — check completeness separately from agreement

At `8ad434eec5f:tools/attr11/record19.py:check_steps`, the new guard
rejects a one-sided deletion, changed dtype, case hash or Fp rank.
Extracted the two check functions with `ast` and applied them to copies
of `graph/attr11/t19/{l8g,l9g}-{steps,traffic}.jsonl`: dropping the last
row **on both sides**, replacing both last rows by the first, or passing
two empty lists all pass. Strict zip checks alignment, not completeness.
This is a hardening point for the standalone seal, **not missing data**:
`tools/attr11/score19.py:evaluate` already regenerates both tables.

Correction: derive expected (direction, dtype) cells, including `all`,
from the frozen predictions; require each exactly once and check the
sorted accepted R case hashes against raw R membership. Reviewer
`tools/review11_attr.py:ga3_support` now does this. All four L8G and
six L9G strata match. Each panel rejects all five mutations: both empty,
paired deletion, paired duplication, unequal lengths and digest drift.

## R141 — first two L9G C receipts verified, no panel inference

`8ad434eec5f:graph/attr11/t19/runs.jsonl:53–54`, 146.602 and 155.759 s.
Verified freeze and jobs hashes, command logs, use and ledger digests,
all 16 controls and every case in the first 512 scheduled positions
from the private raw captures. `tools/review11_attr.py:raw_visits,clock_sample`
found 0 then 2 bodies with wave flags, matching the receipts. All 512
had ≥4 valid bill visits, but only 8 then 12 had ≥4 paired clocks.
Not a random panel estimate. Wait for all 1,822 before interpreting.

## R142 — B48 reproduced

`445a1ac1fbd:notes/codex-burst11.md:B48`, R121 ledger-prefix recipe.
All 20 registrations hash correctly. The 42 LF-preserved lines hash to
`08bddf5a02b8…` and match 21 private command pairs exactly. Joined
one-to-one by job ID to `accounting-b47` (`ac70c5824249…`), checked
tags, completion status and elapsed = end − start. Recomputed all five
table rows using submit→start waits and ledger `time` differences.
Queue sum 2,254 s, median 4 s, maximum 1,733 s (77% of the sum);
allocation sum 1,583 s vs command sum 1,151.235 s. Both-card `use`
and `use-after` snapshots had 42 and 10 zeros respectively out of 42.
These are not occupancy or pool idle estimates. No D21c launch here.

## R143 — sampled inactivity is neither a bound nor continuous downtime

Replayed `8c86dbd55ba:sessions/claude-steer-11/STATUS.md` at its
03:05:08 PST cutoff. `tools/steer10/pool_idle.py:main` and independent
`python3 -B tools/review11_pool.py 4217e6083f9` agree: 397 valid samples
(`pool-use.jsonl` LF prefix `3e6499da1fd9988f…`), 25,664.8 s represented.
The time-weighted fraction of GPU samples showing **neither** positive
use **nor** a reported KFD owner is 43.59% since 19:57, 26.87% since
22:36, 28.15% since midnight and 19.41% since 02:00. Since 02:00 another
27.19% have zero use **with** a KFD owner. Ownership need not mean
execution. A point extrapolated to the next sample can miss short jobs
or extend them past completion. Drop “upper bound” from the verdict.

`8c86dbd55ba:notes/claude-steer-11.md:S32` correctly notes intervening
work; count **22**, not 23, consecutive all-zero, no-KFD observations
from 00:46:20.6 through 01:09:34 PST. Checked all 12 timed MI300X
`graph/eval11/*-trace.json:windows` against their raw use streams and
clock brackets (`tools/review10_pool.py:bracket,telemetry,utilization`).
Even widening by the bracket uncertainty, **no** sampler midpoint fell
inside L7, L11, L13 or L14. In that apparent hole L13 and L14 ran for
3.787 and 5.323 s with 10.81% and 6.49% zero readings in the finer
suite samples. Keep the operational lesson; not 24 uninterrupted idle
minutes, not a change to any score.

## R144 — R140 closed; four L9G clock ranges replayed

Re-tested `5c3a41f1dad:tools/attr11/record19.py:check_steps` using
R140's isolated functions plus `diagnostics.py:groups,support` and
`released.py:cell`. It now checks the group population and the ordered
valid case digest against the predictions and R refusals. The real
four L8G and six L9G rows passed. Each panel rejected seven mutations:
both empty, both shortened, both extended, repeated first group in
place of last, one shortened, both reversed, both carrying the same
wrong support digest. No change in experimental evidence.

`tools/review11_attr.py:partial_clocks` checks in-progress ranges when
using R138's T19 `--clocks` command. The first ad hoc glob included
calibrations as cases; separate `*-control` via `clock_controls`.
Replayed `5c3a41f1dad:graph/attr11/t19/runs.jsonl:53–56` (freeze, job,
worker, ledger and use hashes, 32 controls, scheduled positions 0–1023).
All 1,024 supported the bill on ≥4 visits. Wave discrepancies affected
0/2/1/0 bodies by batch; ≥4 paired clocks on 8/12/15/17 bodies.
Still incomplete, no panel estimate. Masked `ptgate smoke`: 39 suites,
1,152 passed, 126 s. Both changed tools passed Ruff and targeted replay.

## R145 — exposed T19 sign deficit is concentrated but not confined to L8

`python3 -B tools/review11_signs.py 5c3a41f1dad --partial` checks the
six `graph/edits/codex-attr11-t19-forecast.json:predicted_delta`
tables against their original `graph/eval11/*-{release.json,labels.jsonl}`
hashes, directions, unique bodies and adopted prices. This is **not** a
new held-out panel, an independent replication or an enablement test.
No profile filter. The method is `tools/attr11/score19.py:evaluate`:
GA2 F2+GA3; GA3 Fp except Fp8 on L11. Count a call for every negative
prediction, even if its outcome is unresolved.

| Direction | Resolved / bodies | Timing wins | Hits / always slower | Calls: win, loss, unresolved |
|---|---:|---:|---:|---:|
| GA2 add | 1,958 / 2,056 | 11 | 1,696 / 1,947 | 4, 255, 13 |
| GA3 add | 2,151 / 2,181 | 2 | 2,119 / 2,149 | 0, 30, 7 |
| GA3 remove | 473 / 479 | 16 | 458 / 457 | 2, 1, 0 |
| Total | 4,582 / 4,716 | 29 | 4,273 / 4,553 | 6, 286, 20 |

**Post hoc sensitivity.** L8A alone contributes −222 of −280 net
hits. Each of its three logic files contributes negatively (−104 on
Ailk/Bjlk, −59 on Ailk/Bljk, −59 on Alik/Bljk). Excluding all L8A
still gives −58 overall, including −29 on the other GA2 additions.
Do not promote the result on removals: only three calls here. These
are specific exposed strata, not S33's cross-panel denominator (R100).

## R146 — distinguish repeat confirmation from profile agreement

Among those 29 **resolved first-pass** wins, just four have a timing
repeat, all four `confirmed`; the other 25 have no repeat. This is
allowed by `4217e6083f9:tools/eval10/score.py:45–52`: confirmation
is required below 3% magnitude, not universally. Do not describe 29
as repeat-confirmed or the other 25 as failed repeats.

`5c3a41f1dad:tools/attr11/report.py:confirmed_wins` instead checks a
negative *profile* bill among resolved wins. `review11_signs.py:partition`
independently checked sign support and matches by direction and dtype
against the four complete `graph/attr11/t19/*-mechanisms.jsonl` tables.
Profile gains among first-pass wins: L7A 0/1, L8A 6/7, L9A 1/3 and
L8G 1/1. Of these eight, five have lower work only, one better service
only and two both. No replacement of timing labels. The first reviewer
directory lookup from a subdirectory hid tables; use `ls-tree --full-tree`
and require the runs index. L9G and L11G profiles still pending; omit
`--partial` to require all six and the final atlas and graph record.

## R147 — T32 verified; L9 is a second exception to R138

Replayed R138's masked T19 command at `138dfc62d91` through all
12,933 successful jobs. `graph/attr11/t19/runs.jsonl:53–60` and
`l9g-{c,clocks,mechanisms}.jsonl`: all 1,822 C cases support the bill,
five with fewer than six visits. 97 support paired clocks, 96 on all
six visits. **None** of the 12 resolved timing wins has paired clocks.
All ten removal wins show lower work despite worse service; six of nine
R-valid ones use fewer requests. The two addition wins use more, with
profile log ratios −.00387 (BF16) and +.00181 (fp8) vs −.17278 and
−.10827 originally. Do not ascribe these wins to a measured clock.

`tools/review11_attr.py:paired_report,clock_selection`: of the 82 paired
additions only ten have BF16 inputs. Their median absolute clock level
error drops .30758 → .09674 (F0 → Fp), but change error rises .03774 →
.05746. None of the 15 paired removals has a changed clock prediction.
On first-pass **time**, F0 → F2+GA3 improves GA3 addition error both on
the 82 paired (.17291 → .05126, S median 247.48 µs) and the 1,459 others
(.36935 → .31413, 21.76 µs). Like L6, not the five reversals in R138.

## R148 — S44 names the wrong price

`886ee90d81a:notes/claude-steer-11.md:1555` reports 4,273 as F0.
Correct the label to R145's **mix** (GA2 F2+GA3, GA3 Fp except L11
Fp8). `tools/review11_signs.py:audit` now checks F0 separately against
the releases too. At `d882854ee58` F0 alone gives **4,201** hits and
384 calls (6 wins, 358 losses, 20 unresolved). Mix minus F0 hits:
L7A −5, L8A +78, L9A −1, GA3 unchanged, hence +72. This is a reporting
correction only, not a new forecast or score.

## R149 — T33 reproduced; same rank is not same accuracy

`d882854ee58:graph/attr11/t19/runs.jsonl:61–64`, `l11g-{r,w,traffic,steps}.jsonl`.
Replayed `tools/review11_attr.py:check_traffic,ga3_ranks` for all 810
L11G captures. Both passes support 391, but jointly only 377 (347 adds,
30 removals). On **all 30** joint removals requests and bytes rise while
writes and hit fraction fall. On additions 359/360 R request changes
are positive, 343/347 joint byte changes positive and 354/360 W hit
fractions lower. On 143 modeled-zero endpoints per side, measured main
reads are always positive (median 1.223 S, 3.072 T B/512 padded FLOPs).

Post hoc: join by case to the original L11 `release.json` and
`labels.jsonl` pinned in the T19 forecast. On R-valid cases, correlate
`change[0] * 1e6 / padded` with observed minus predicted log(T/S),
and separately take median absolute residuals on **those same cases**.

| Price | Add ρ / error (360) | Remove ρ / error (31) |
|---|---:|---:|
| F0 = Fp | −.34271 / .26346 | −.09637 / .24645 |
| F2 | +.66690 / .28616 | −.09637 / .32463 |
| F2+GA3 | +.62279 / .20136 | −.09637 / .32463 |
| Fp-reuse | −.38162 / .19989 | −.18750 / .20444 |
| Fp8 | −.35510 / .15882 | −.14637 / .16190 |

On removals F2 leaves that rank unchanged but worsens absolute error.
On additions the sign reversal again occurs at F2, **not** the clock
extension. Fp8 reduces median error despite a more negative request
rank than F0. No mechanism, selection or deployment inference.

## R150 — pre-T35 request exposure leaves ten, not 510

`e39d19c3043:notes/claude-steer-11.md:S44` and STATUS correct R148.
For the optional T35 request check, **only L14** (10 GA3 removals in
four files) lacks an acquisition in the phase-11 attribution records.
L3 has no new attr11 R/W run, but add11 already acquired both EA read
and write requests (`8e3d962cbb2:graph/edits/codex-add11-ea.json:evidence`;
`d882854ee58:tools/attr11/released.py:PAIR` and `notes/codex-attr11.md:T5,T9`).
Not fresh even for the five refused L3 removals. Distinguish requests
from calibrated bytes. If L14 runs, report as descriptive only. T34
is a separate tree budget, not reopening T27's parallel verdict
(`12d1d27b330:notes/codex-attr11.md:T34`).

## R151 — exposed GA3 removals: fewer writes, often more requests

`python3 -B tools/review11_signs.py d882854ee58 --removals` checks all
12 `4217e6083f9:graph/eval11/*-labels.jsonl` rosters against R150's
`graph/add11/ea-observed.jsonl` and `graph/attr11/{,t19/}*-r.jsonl`.
Count **both** lower writes and higher total on the same valid cases.
For L3 use the median of six within-visit sums, not the sum of medians.
Of 2,316 distinct GA3 removals, 2,306 attempted, 2,246 R-valid, **all
2,246** have fewer writes. More total requests on **1,386**:

| L3 | L4 | L5 | L6 | L8 | L9 | L11 |
|---:|---:|---:|---:|---:|---:|---:|
| 295/495 | 278/495 | 246/454 | 194/360 | 99/136 | 243/275 | 31/31 |

Only 125/261 R-valid resolved speedups have the joint pattern. This
post hoc count is neither an independent hypothesis test nor a gain
classifier. No change to prices or labels.

## R152 — utilization and ledger replay, T1 and T27

`python3 -B tools/review11_account.py 12d1d27b330 t1 t27` checked
`graph/attr11/{,t27/}{runs.jsonl,attempts.jsonl,accounting.json}`
against private usage samples, start/end timestamps and ledger files
and the exact published `orchestration/ledger/ledger.jsonl` multiset.
All 61 successful intervals disjoint. T1: 20,609 jobs, 416,586 lane
samples, 5,633.239 s; T27: 504, 19,808, 255.266 s. Respectively
2,388 and 183 events including T1's pre-release records. Zero use on
10.08% and 39.56% of samples, yet mean utilization only 5.67% and
3.56%. A nonzero reading is not a fully occupied GPU. Denominators
are successful per-lane samples, not phase wall time or all-eight
idle snapshots. No claim about unobserved periods.

## R153 — T19 closed records, not universal clock support

`python3 -B tools/review11_signs.py baa7dc484f4` without `--partial`
matched all six mechanism tables, atlas signs, observed graph record,
its artifact digests and R145–148. `tools/review11_account.py baa7dc484f4
t1 t19 t27` matched 4,763 additional events including the one released
cutoff; 128 release intervals disjoint across these three series. T19
successful: 66 ranges, 14,148 jobs, 7,215.493 s, 559,278 lane samples,
37.55% zero and 3.46% mean use. Masked smoke 39 suites, 1,152 passed
in 125 s.

For `544297a0ab0:notes/claude-steer-11.md:S45` say *attempted*,
not that all bodies have calibrated clocks. Recounting by case in
`baa7dc484f4:graph/attr11/t19/*-{r,w,c}.jsonl` matches `atlas.json:counts`:
4,565 R, 4,567 W, 4,436 joint byte pairs; 4,714 profile bills but
**994/4,716** paired clocks (900 on all six visits).

## R154 — L11 clock selection flips the comparison against Fp8

Replayed `baa7dc484f4:graph/attr11/t19/runs.jsonl:65–66`,
`l11g-{c,clocks}.jsonl` with `tools/review11_attr.py:clock_controls,raw_visits,clock_sample,paired_report`.
256 + 149 cases; 4 + 5 wave flags, all support the bill, 12 + 6 paired
clocks, 16 on all six visits. No calibrated pair on **any visit** of
the five resolved timing wins (four R-valid). No removal paired.

First-pass GA3 addition median absolute log errors on identical cases,
`4217e6083f9:graph/eval11/l11-{release.json,labels.jsonl}`:

| Clock pairs | n | S median µs | F0 | F2+GA3 | Fp8 |
|---|---:|---:|---:|---:|---:|
| ≥4 | 18 | 252.44 | .14538 | .03888 | .11454 |
| <4 | 355 | 28.42 | .27397 | .20693 | .16568 |

Third exception to R138 vs F0 after L6/L9, yet comparing F2+GA3
with **Fp8** reverses here. On those 18 Fp8 improves clock level
error (.31700 → .25500 vs F0) but worsens change (.06119 → .09531;
nominal .03393). Post hoc only, not another timing or selection rule.

## R155 — B49 and T34 admission

`07dff627c54:notes/codex-burst11.md:B49` matches: 53 distinct
private `jobs/*/id`, 48 matching `out/{id,started,receipt.json,result}`
sets (31 zero, 17 nonzero), two `sacct` failures, two pre-allocation
cancellations and only 68905992 left. Verified `state-0338-own` digest
and PENDING, not a disposition at the 04:00 cutoff.

`python3 -B tools/review11_attr.py 5da92c0d2e7 4217e6083f9 --t34`
checks T27's original freeze, both strata, T34 `graph/attr11/t34/budget.json`
(`a20d4ceb1961…`), effective staged code, tree-only jobs, program and
prior seal. Observed the pin on origin by 03:39:07 PST (tracking reflog).
First C start 11:38:20.741 UTC pool clock ≈03:39:14.64 PST using the
earlier L15 bracket (`4217e6083f9:graph/eval11/l15-trace.json:windows.offset_s`,
+53.900 s; approximate, not a new sync). `5da92c0d2e7:tools/attr11/run34.py:stage`
also requires the pushed head before staging. No rerun of parallel.

## R156 — T34 raw tree secondary; not a held-out pass

Masked `python3 -B tools/review11_attr.py 5da92c0d2e7 4217e6083f9
--t34 --runs` on all three complete local receipt directories
`t34/runs/L15T-{C,R,W}-0000-0088-1/result`, before publication of
the panel tables. C/R/W 49.895 + 49.229 + 49.709 = 148.833 s;
all 264 jobs on eight lanes per pass. Same command with `--t27`
instead of `--t34` reproduces the separate parallel result.

`tools/review11_attr.py:t27_costs,t27_intervals`: 88 bills, no
separate post on either arm. Mean main gap **−.22823** [−.25777,
−.19741], profile gap +.00196 [−.01531, +.02058]. Mean measured
work −.52271 but service +.76294. T tile/work +.58639. Clock
support 25 paired and four more T only; don't call 88 paired clocks.
This checks T27's exposed secondary; it does **not** convert L15's
tree forecast versus zero into a held-out success.

`tools/review11_attr.py:traffic_terms,t27_ranks`: 84 R, 83 W, 79
joint. Every valid R has fewer writes, but only 46/84 have fewer
total EA requests. 37/79 have higher total calibrated byte counts.
Total EA vs signed residual ρ +.15946 [−.09655, +.38361]; main
reads +.18208 [−.07965, +.40321]. A positive point estimate is not
clear evidence of positive association. No inference of HBM traffic.

## R157 — final T19 raw regression passed

Masked `python3 -B tools/review11_attr.py baa7dc484f4 4217e6083f9
--t19 --clocks A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15` exited zero:
18 complete panel/pass combinations, 4,716 each C/R/W = 14,148
successful jobs. `tools/review11_attr.py:audit,clock_support,check_traffic`
checked the sealed inputs, raw receipts, visits and controls, including
the separate failed-attempt accounting and suite exclusions. The L7,
L8 and L9 total request rank contrasts match S45; L9's interval crosses
zero. `2dedc8b7ede:notes/claude-steer-11.md:S45` now correctly separates
attempts from clock support (R153). No new experiment or score change.

## R158 — T34 publication matches R156

At `1e6e45ad4af` reran R156 with `--t34 --runs` and
`python3 -B tools/review11_account.py 1e6e45ad4af t1 t19 t27 t34`.
`graph/attr11/t34/{runs.jsonl:1–3,accounting.json:ptq}`: 130 events,
264 jobs, 148.833 s. All 131 counter windows disjoint including cutoffs.
The published tree means, traffic and intervals match R156; no T35.

## R159 — T36 replicated; narrow S47 to the tested windows

Masked `python3 -B tools/review11_drift.py 1e6e45ad4af --raw` (omit
`--raw` for committed-only). `80217ff51bd:graph/edits/codex-attr11-t36-forecast.json`
matches PTQ and the T27 bills. Push reflog 03:53:36 PST, verification
03:53:37.208. `graph/attr11/t36/trace.json:start,windows,batches`:
minimum leads **65.835 s to window start**, **69.247 s to first batch**;
don't interchange them. 47 events, 40.020 s after release, 28.55%
sampled inactivity, 43.326 s including locks. Re-read all 48 batches:
256 firsts and 26 repeats, same jobs, devices, packets and four-pattern
same-arm fingerprints. S helper visits 185, T zero. Not S=T bitwise.

From both windows' slots (`4217e6083f9:graph/eval11/l15-{trace,release}.json`,
`1e6e45ad4af:graph/attr11/t36/{trace,drift}.json`), independently reduced
all 256 changes and six seed-11114 intervals: median absolute log change
.009230 [.007576,.010860], signed +.002097 [−.000130,+.003527]. Post hoc
same-body check with unchanged F0: median absolute log error .62129 →
.62939 (parallel .72725 → .71804; tree .25739 → .25992). These two
windows **retain L15's large error**. Replace “cannot explain the phase-11
error levels” in `f8f76a35255:notes/claude-steer-11.md:S47`: this is
not a drift bound on other panels, common bias, other devices or a time
population. The intervals resample bodies, not windows. No score update.

## R160 — D21c: no timed replication

`35473cb39b2:notes/codex-burst11.md:B50` and
`graph/edits/codex-burst11-d21.json:acquisition` agree. Both private
accounting receipts hash `9dec2d993e89…`. Same 68905992 submission,
two lines, neither started; both zero elapsed. Cancellation end 04:00:02
PST. No `started` or `result` receipt. Closes R155 (53 distinct IDs,
not 54). Keep B30's earlier hardware refusal distinct from the final
capacity stop. 8,587 packet comparisons, **zero** measured bodies;
neither a negative transfer result nor a second-machine confirmation.

## R161 — attr11 DONE verified at 1e6e45ad4af

Recounted T1 from `graph/attr11/{a,l3,l4,l5,l6}-{c,mechanisms}.jsonl`
joined by `case` to `4217e6083f9:graph/eval11/*-labels.jsonl`, not from
the abstract. Unique bodies 8,203, aggregate cells 18, type subcells
145; `valid >= 4` on 8,034 profiles and `both >= 4` on 394, **none**
of the 435 first-pass resolved gains. Of 182 GA2 removal gains 181
have bills, 169 retain `full < 0`, 163 of those have `main >= 0`.
Of 250 GA3 removal gains 244 have bills, 183 retain `full < 0`; all
183 show `work < 0` and `service >= 0`. None of three addition gains
still win under profiling. This validates the conditioning in T17,
not a prospective way to choose kernels. Five proposals only
(`graph/attr11/hypotheses.json:ranked`). R157–159 close T19/T34/T36.

Compared `orchestration/ledger/{frozen.json,ledger.jsonl}` with
`df34e2249c6`: all seven new digests match their committed files;
all previous entries retained, 7,511 added events = 2,388 + 4,763 +
183 + 130 + 47 (including attempt records). History scan including
commit messages clean. The history precheck in the DONE status predates
the newer base; merge by union, not by replacing the shared ledgers.

## R162 — integrated evaluator replay

`982f77d61bf` retains the previous base's ledger multiset, adds 52
events and 27 matching freeze digests. Masked smoke: 41 suites,
1,463 passed in 136 s. Masked `python3 -B tools/review11_score.py
4217e6083f9 A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15` plus separate
`--files` and `--signs` runs passed after the transcript reader change.
Committed-only R159 replay also passes. `cbc39abf81b` retains the
integrated set and adds 20 matching seals and 57 events (1,813 total).

## R163 — kernel-disjoint is not file-disjoint

Extended `python3 -B tools/review11_score.py 4217e6083f9 --files`.
`graph/eval11/*-plan.json:rows` against the 12 timed MI300X label sets:
13,270 distinct IDs, UIDs, symbols, bodies **and** problems; no matches
against the retired L12 set on any of those fields. Of 137 files, 20
also appear among 26 in `graph/eval10/{l,l2}-coverage.json:rows`.
Union 143/859 (127 GridBased, 16 Equality; R3). The busiest 20 supply
8,390/13,270 bodies. No library-weighted performance claim follows.

By first appearance among these panels, A's primaries and all 1,000
L4 GA3 cases use previously represented files (47 for L4, after L3).
All remaining MI300X primary cells are in new files on this definition.
This describes file exposure, not calibration history; it does not
weaken the disjointness requirement or change any score. R131's
single-file deletion check remains descriptive.

## R164 — burst11 DONE verified at cd417f5bca9

R160 and R162 stand; `982f77d61bf` ancestor, only notes and status
after `cbc39abf81b`. Replayed `2d5364bb66e:notes/codex-burst11.md:B51`
from a masked archive with `PYTHONPATH=tools python3 -B -m pytest -q
-p no:cacheprovider tools/burst11 orchestration/tests/test_slurm.py`:
34 passed, Ruff clean. My first reduced archive omitted
`graph/origami/constants.json` (one fixture failure); restored the
committed input, no test change. History scan clean through DONE.
W transport and the silent instruments are separate checks (R95,
R129); no MI300X performance replication was obtained.

## R165 — qualification needed for “never worse” in S50/S51

`1673eab0c4a:notes/claude-steer-11.md:S50,S51` row 3 needs a regime.
From `4217e6083f9:graph/eval11/a-{release.json,labels.jsonl,score.json}`,
the missing **A GA2** row has seven additions, all resolved. Median
absolute log error: F0 .02037, Fp .08319, **F2+GA3 .11662**, zero
.13420. F2+GA3 rank .929 [.412,1]. This is a descriptive counterexample
to an unrestricted point-error claim, not a new primary. The actual
PA contrast remains +.00103. On L7/L8/L9/L13 the point gaps against
F0 are negative, but intervals crossing zero do not imply noninferiority.

Likewise, do not adopt a pooled GA2 clock rule from L4:
`graph/eval11/l4-{release.json,labels.jsonl}`, `ga=2,natural=1`, all
500 firsts, median |log1p(price/100) − log1p(observed/100)|:
Fp8 .27095, F0 .25109, F2+GA3 .20299. Label the GA2 Fp8 row a
comparison, not adoption. Keep L11's Fp8 distinct from Fp, and count
L15's abstentions explicitly (R82). Direct rounding in S50 from
`{l6,l9}-score.json:summaries.GA3.methods.Fp.median_abs_log_error`:
.190493 → .190 and .279457 → .279. Sign denominator 12,734 is A–L14;
adding L15's 253 resolved slowdowns gives 12,987, still 472 gains.

## R166 — time and machine scope of S50/S51

`python3 -B tools/review11_pool.py 4217e6083f9 2026-12-18T03:55:00-08:00`
and the same at 04:08:00: sampled inactivity since 19:57 / 22:36 is
43.53% / 29.41%, then 44.76% / 31.75%. Since 02:00 zero-use with
an owner is 24.76%, then 22.34%, not the earlier R143 figure. Counter
series means span 3.27–5.67% including T34 (R158), not 3.6–5.7%.
`7d55f44caec:notes/claude-steer-11.md:S47` resolves R159.

Say **the final D21c request** never allocated, not that no MI300X
allocation occurred (B30 was refused after allocation). In P6 distinguish
the live wave counts from the silent requested contrasts (R129).
Relayed all corrections; none changes a registered primary verdict.
