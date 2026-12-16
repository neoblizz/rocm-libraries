# Making work stealing observable on the incumbent (gfx942)

## Independent design, frozen before implementation or GPU work

Base `0327e72904d`. [V] = source or input data, [H] = prediction, [M] = measurement.
Paths below: `T` = `projects/hipblaslt/tensilelite`, `C` = `T/src/ContractionSolution.cpp`,
`P` = `T/tensilelite`, `R` = `projects/hipblaslt/library/src/amd_detail/rocblaslt`.
No peer-track design consulted. This is a targeted experiment, not a library-wide switch.

**Decision [H].** Remove the *choice* between static and dynamic from the edited kernel.
Generate `StreamK/DynamicWorkQueue` (SK4) from the original solution, with and without
`WorkQueueStealing`. No host change, force flag, stale solution or selector model. Compare
both to the unchanged incumbent. Only the on/off pair isolates the stealing edge. I predict
no incremental stealing win on an idle MI300X, even where splitting K helps substantially.

### Why Hybrid is not this experiment [V]

1. `P/ExecutionPolicy.py:245–297` translates legacy 3/4/5 to StaticGrid/DynamicWorkQueue/Hybrid
   and normalizes aliases. `T/src/msgpack/SolutionState.cpp:590–641` reads the policy.
   The descriptor defaults to OFF (`R/src/include/handle.h:467`), accepts 0/1/2
   (`R/src/rocblaslt_auxiliary.cpp:2397–2410`) and forwards to the problem
   (`R/src/tensile_host.cpp:2504–2509,2866–2868`).
2. **Only Hybrid** asks `streamK5EffectiveDynamic` (`C:6258–6362,6697–6711,8121–8126`).
   The debug override wins (`T/src/Debug.cpp:324–332`); otherwise ON is dynamic, OFF
   without a positive CU hint is static. AUTO and OFF with a positive hint reach the
   existing host rule, always static off gfx950 (`shared/origami/src/origami/streamk.cpp:573–580`,
   dispatch reference only). Hybrid packs bit 30 of slot 2 (`C:980–986`;
   `P/Components/WorkAssignment.py:122–148`). A compiled steal branch is not proof of use.
3. `T/src/StreamK.cpp:480–484`: `usesQueue = SK4 || (Hybrid && effectiveDynamic)`.
   A false **Hybrid** decision bit for SK4 does **not** mean static. An unsupported chiplet
   count excludes the queue route and forced launch throws (`T/src/StreamK.cpp:208–217`,
   `C:6364–6398,5358–5380`). Require eight queues, 304 compute units (CUs), no partition.
4. `C:7960–8038,7598–7606` and `T/src/StreamK.cpp:304–400,423–429`: without overrides,
   SK4 splits **all** tiles only for an eligible integer multiple of tiles on the reference
   tree grid, with arrival fixup and sufficient flags and workspace. Parallel reduction
   needs Hybrid. Otherwise SK4 queues **whole** tiles. For `Tn` output tiles, `s` parts
   each and `U=Tn*s` items, expect `G=min(U,304*max(1,generated CUOccupancy))` here.
   Grid/flag safeguards: `C:7777–7796,7891–7928`. SK4 packs iters, items, split tiles,
   split, iters per item, grid (`C:965–978`). **Zero split tiles can still mean active
   queues**: `C:8215–8232,8356–8434`. Check the actual launch as well as this summary.

### Graph edit [V, proposed application]

For each file + original index + exact size, keep its problem, macro/thread tiles, matrix
instruction, workgroup, DepthU, reads, layout and schedule. A = incumbent. Q adds persistence
and rewires `assignment → eight atomic queues` (SK4, stealing 0). S adds the directed edge
`empty(q) → pop((q+1) mod 8)` (same SK4, stealing 1). Recompute derived state, invalidate
cached generated names, retain A's identity and give each edit a distinct UID and symbol
(`polymorphic-tensile/tools/feature_enable_p2.py:edited_state`, `P/SolutionStructs/Naming.py:195–205,233–237`).
`P/SolutionStructs/Solution.py:3303–3313,3413–3449,3467–3474` forces GSU=0, user GSU off,
MultipleBuffer, adaptive GSU off and compute-width partials; require scalar atomics, no
debug, no atomic accumulation or spatial cluster. Arrival fixup needs no prefetch across
persistent iterations (`P/ExecutionPolicy.py:115–120`). Recheck resources after assembly.
`C:6723–6729,8186–8190` sizes partials only; counters are separate in the flags prefix
(`P/Components/StreamK.py:730–736`, `T/rocisa/rocisa/include/hardware_caps.hpp:621–624`).

`P/Components/WorkAssignment.py:555–638,683–771,1198–1202` is the mechanism: wave zero
claims an item and broadcasts it. A workgroup latches home empty, then only tries its
successor, until it too misses. For count `x` write `d(x,q)=floor(x/8)+[q<x mod 8]`.
Queue q must serve `d(U,q)` valid items and `d(G,q)` terminal home misses. S adds exactly
`d(G,q−1)` terminal neighbour misses (indices wrap). The increment wraps at that sum minus
one. Across all queues Q costs `U+G` atomics, S `U+2G`, **not** one extra atomic per tile.
An item stolen successfully changes the claimant, not the number of valid tickets.

### Frozen tests and predictions [H]

Cell numbers are physical CSV lines (header = 1) of `data/feature_enable_checks_gfx942.csv`;
use exactly the file and index on the matching line of `data/feature_enable_p2_frozen_gfx942.csv`.
Unfused, packed, batch 1, alpha 1 beta 0, default summation mode. These four have effective
incumbent GSU 1. No determinism claim; this is not a bitwise USO test.

|cell|M × N × K|index|tile / DepthU|regime|Tn|s|G (occupancy 1)|partial bytes|
|---:|---|---:|---|---|---:|---:|---:|---:|
|3|48 × 317440 × 512|5|48 × 256 / 64|shallow, 24 extra tiles above four waves|1240|1|304|0|
|8|6048 × 2048 × 2048|6|160 × 256 / 32|one full wave, drain control|304|1|304|0|
|12|128 × 128 × 640|1|16 × 64 / 16|underfilled; four equal parts, arrival fixup|16|4|64|262144|
|24|2432 × 21504 × 2048|416|128 × 224 / 128|six full waves, repeated claims|1824|1|304|0|

The test of the split on 12 uses the already observed 64-worker static tree launch
(`data/feature_enable_p2_measured_gfx942.csv`, cell 12) as a **host contract**, not a
performance predictor. The other three need no split. Freeze generated occupancy and
the resulting physical grids by CPU before timing. Reject a different decomposition.

**Magnitude model, not a bound.** At equal item duration, all four have
`max_q ceil(d(U,q)/d(G,q)) = ceil(U/G)`: the global lower bound already holds without
stealing. Idle workers cannot help a neighbour already computing its last item. A gain
requires service-time skew while *unclaimed* work remains. Predict the cost without skew
in line-equivalent service units: panel traffic per iteration `P0=DepthU*(MT0*bA+MT1*bB)/128`,
output `D=MT0*MT1*bD/128`, partial `F=MT0*MT1*4/128` (b = bytes). Use full tiles even
on edges. Each serialized counter access costs one line service on the busiest queue.
Charge one concurrent partial store and s reads on the critical split tile
(`P/Components/StreamK.py:2796–2845` for last arrival). This assumes no overlap of ticket
service, no cache reuse, equal service for atomic and panel lines and no launch cost. It
does not model actual bandwidth, register stalls, contention or clock skew.

```
I = ceil(K/DepthU); R = ceil(U/G); GA = min(Tn,304*max(1,occA))
A = ceil(Tn/GA)*(I*P0+D)
body = R*(ceil(I/s)*P0+D+[s>1]*(s+1)*F)
Q = body + max_q(d(U,q)+d(G,q))
S = body + max_q(d(U,q)+d(G,q)+d(G,q-1))
delta(X/Y) = 100*(X/Y-1) in latency percent; negative is faster
```

|cell|A|Q|S|Q/A|S/A|S/Q (stealing only)|
|---:|---:|---:|---:|---:|---:|---:|
|3|6560|6753|6791|+2.942%|+3.521%|+0.563%|
|8|13952|14028|14066|+0.545%|+0.817%|+0.271%|
|12|728|364|372|−50.000%|−48.901%|+2.198%|
|24|36480|36746|36784|+0.729%|+0.833%|+0.103%|

These are the one-resident points. If generated occupancies differ, use the same equations
with generated counts, publish both before GPU, and do not attribute an occupancy change
to queue balance. No search for a positive cell.

### Predeclared evidence gate [H]

- Compare actual emitted assembly on CPU, repeat A for stability, assemble and check identity
  and policy before any GPU work. No harness database configured (pattern check skipped).
- On one idle MI300X verify the exact index, UID, solution, kernel, dimensions, actual grid,
  dynamic arguments, workspace and path. Require strict numerical validation before timing.
  A separate **untimed** device witness will count neighbour misses **and valid claims**
  in unused queue-line padding. Require G terminal misses, counters reset and valid outputs.
  Report measured steals only for the instrumented launch, not inferred from a name or reset.
  If all successes are zero, allow a labelled diagnostic with delayed home workers only to
  test the mechanism, never as evidence for a natural transfer or speedup.
- Six blocks per cell: each permutation of A,Q,S once in lexicographic order, followed
  immediately by its reverse (nested ABBA for every contrast). Same positive iteration count
  for all arms of each cell. Validation off during timing. Record fresh sample SD of slot
  times per arm and of six paired block deltas. For X/Y use the maximum of 1%, largest
  absolute within-block Y/Y deviation, both arms' relative SD and block-delta SD as floor.
  Compare ratios of arithmetic means and of minimum call times. Never discard outliers.
- Missing or conflicting identity, paths, numerical pass, non-finite metrics, malformed,
  extra or incomplete slots invalidate the result. No automatic deployment. A stealing
  recommendation would need a predicted and measured win over **both** A and Q beyond
  noise on mean and minimum, confirmed transfers and review. Otherwise keep the incumbent.

## CPU gate and final points before GPU

[M, CPU] `tools/codex_ws/prepare.py:prepare,emit,compare,predict`, frozen design
`2f0a94c798c`, results `data/codex_ws_plan.json` (paths relative to `polymorphic-tensile/`).
The phase-1 input is the source of the four sizes, not an invitation to search. For each
I verified an exact shipped size/index entry and used `tools/feature_enable_p2.py:cmd_mklogic`
with its existing `sk4` and `sk4_ws` edits. A retains the shipped UID. Q/S receive scoped,
repeatable experimental identifiers, not production-assigned IDs. Logic still maps to A;
the experiment explicitly pins each arm. No default dispatch or library code changed.

The same generator and read-only rocisa binding were used for both sides of this **parameter**
edit, with `ROCISA_BACKEND=rocisa`, `T/tensilelite/Tests/unit/emit_test_helpers.py:emit_asm`
and `amdclang++` targeting gfx942. Each arm has its own output directory. All 16 emitted
bodies assembled; 4/4 A repeats identical and 4/4 A→Q and 4/4 Q→S differed by full content
after normalizing only `label_[A-Za-z0-9_]+` in first-use order. Regenerate the `.diff`
files with `prepare.py`; `instructions` in the plan is a **filtered line count**
(`tools/feature_enable.py:kernel_cost`), not executed instructions. Q→S adds 44 such lines
per file with no reported register or LDS change. `witness.py:packet` checks actual home
and neighbour atomic sites, dimensions and SK4 offsets in the assembly metadata.

|cell|generated occupancy A/Q/S|physical groups A/Q/S|Q/A|S/A|S/Q|
|---:|---|---|---:|---:|---:|
|3|3/3/3|1240/912/912|+10.252%|+14.596%|+3.941%|
|8|1/1/1|304/304/304|+0.545%|+0.817%|+0.271%|
|12|8/8/8|16/64/64|−50.000%|−48.901%|+2.198%|
|24|1/1/1|1824/304/304|+0.729%|+0.833%|+0.103%|

[H] Only cell 3 changes point predictions: two resident rounds, 155 items and 114
workers per queue. The original figures above stand as the one-resident counterfactual.
In a perfectly synchronized schedule there are no valid steals in any cell. The six-round
case 24 has the most opportunity for accumulated skew. A valid claim is not a saved round.

[V] Review clarification: `s=1` means one *logical* part. The SK4 packet for whole
tiles still carries `SKSplit=2`, `SKTiles=0` and `SKItersPerWI=I/2` here (even I;
`T/src/StreamK.cpp:319–349`). The earlier `U+G` and `U+2G` count queue increments
only. Cell 12 also has U arrival atomics (`P/Components/StreamK.py:emitArrival`).
The grid of either kind is linear for these generated kernels (`C:2332–2358,2379–2395`).

[H] The witness counts **both** outcomes of each home and neighbour fetch. In the four
`S/*.s` bodies, the ticket is s17 or s49, address s[14:15], and s13 is the dead predecessor
temporary (`P/Components/WorkAssignment.py:foldHomeBound,stealFromNeighbor,fetchAndBroadcast`).
`tools/codex_ws/witness.py:instrument` inserts an add of 1 (valid) or 65536 (miss) into
padding at +8 (home) or +4 (stolen) **after** the original global ticket calculation, before
the next compare or home-rejoin label. The classification does not replace the ticket.
Read cumulative snapshots after two consecutive launches without a host reset; check
differences per victim q. Home + stolen valid must be `d(U,q)`, misses `d(G,q)` and
`d(G,q−1)` separately, physical queue words zero. At least one queue has zero stolen
items: the first to empty had no empty predecessor before its last valid pop (all eight
nonempty initially). Thus total successful steals ≤ `U−min_q d(U,q)`, not necessarily ≤ G.
This is instrumented evidence only: the extra atomics can change who arrives first.

## Launch proof and measurement contract

[M, CPU] The scoped MI300X build used `bench/remote/fe2_build.sh` and only these four
YAMLs. `tools/codex_ws/pin.py:pin,compare` matched all 12 UID + `.globl` pairs to their
post-build metadata and compared each assembled `.text` byte for byte at its linked
symbol offset in the unbundled code object. `data/codex_ws_pins.json` binds these to
the exact compiled library and probe digests. A/Q/S indices: 3 → 0/1/2; 8 → 3/4/5;
12 → 9/10/11; 24 → 6/7/8. Indices are build-local, **not** the original YAML indices.

[M, GPU, untimed diagnostic] **A neighbour actually supplied work.** On cell 3 the
instrumented S launch obtained one valid item from queue 7 in each of two consecutive
launches (no artificial delay). In both, the eight home-valid counts are
`155,155,155,155,155,155,155,154`, neighbour-valid `0,0,0,0,0,0,0,1`. Each queue
also saw 114 home and 114 neighbour misses. Thus 1,240 successful pops plus 1,824
terminal pops per launch, with all real counters back to zero. A/Q/S and the probe
passed strict reference checks, norm `2.42276e-05` each. This is not a timing or a
claim that the ordinary S launch got the same tickets. Replay first four records with
`tools/codex_ws/evidence.py:Contract.check`, `~/pt-data/codex-ws/validation2/samples.jsonl`,
SHA-256 `7a2f0755014b86455f0470844efbc2315efd7c35f87ebcb15c77c935ad4f1dcd`.
This validation-only run stopped on the idle check before the next cell. A separate
check found all devices idle and no processes. Added a two-second settling gap before
each utilization check, not a retry. No incomplete run contributes timing evidence.

[V] `tools/codex_ws/launch.cpp:hipExtModuleLaunchKernel` interposes on the call at
`T/src/hip/HipSolutionAdapter.cpp:1403–1408,1452–1465`. It checks the loaded HIP symbol,
then the same function, physical dimensions, problem sizes and dynamic argument bytes
on **every** launch. The witness alone loads a distinct instrumented image and reads
device snapshots. The ordinary arms use the original function, without device readback.
`C:1150–1153` packs `inputs.ws` for non-atomic SK4 **even for whole tiles**. On 3
we observed a non-null pointer despite `required=ideal=given=0`. A first attempted
check wrongly equated the pointer to byte demand and stopped. Require the observed
pointer for this bench and separately verify the workspace byte counts and flags.

[H, before timing] Same original and edited generator revision, single freshly built
library. Fixed **512, 384, 2000, 192** hot launches for cells 3, 8, 12, 24 respectively,
ten warm-ups, 512 MiB rotation, HIP event clock, 128 MiB workspace cap. Each timed
point is a process's mean in µs, not the fastest iteration. Strict validation uses the
client's CPU reference, no adaptive timing. `tools/codex_ws/run.py:run,execute` starts
with all 16 validation records (including four witnesses); the 144 timing slots follow
only if every prior record passes. `tools/codex_ws/evidence.py:Contract.check,bench,replay`
uses the ordered protocol rather than inferring counts from logs. Validate identity even
on strict runs, require both launch summaries for Q/S, full physical traces on every arm,
and verify row arity, shape, types, layout, finite metrics and µs against FLOP rate.
Strict status and norm/allclose are both required (`projects/hipblaslt/clients/bench/src/client.cpp:425–433`,
`projects/hipblaslt/clients/common/include/norm.hpp:677–747`).

## MI300X result — 2026-12-16

**[M] Stealing ran, but did not earn an enable on any of the four incumbents.**
Panel `panel1`, runner `16c1399e2f6`, unchanged generator and host sources at
`0327e72904d`. One remote MI300X (gfx942, 304 CUs), ROCm 7.2.0 (HIP runtime
70226015, driver 6.16.13). No clock pinning: nine **idle** observations at
132/900 MHz SCLK/MCLK, reported maxima 2100/1300, no in-flight clock samples.
`tools/codex_ws/run.py:idle,run` checked utilization and KFD before each cell's
validation and timing, KFD processes between calls and idle again at release.
No GPU remains reserved. These are short, single-device results, not fleet estimates.

All 16 strict validations passed, then all 144 timing slots passed with the predicted
physical grids. No discarded repeats. The following values come from `panel1/samples.jsonl`,
fields `trace.launch`, `trace.packet` and `trace.bytes` (`tools/codex_ws/launch.cpp:hipExtModuleLaunchKernel`,
`evidence.py:Contract.check`). Q and S passed the **same** six words to different,
byte-verified bodies. A has no SK4 packet. Global X is in threads, not workgroups;
Y and Z are 1. The last column is **derived**, not a hardware performance counter.

|cell|local X|global X A → Q/S|arg bytes A → Q/S|Q and S: I, U, split tiles, wire split, iters per item, G|queue pops Q → S|
|---:|---:|---:|---:|---|---:|
|3|256|317440 → 233472|204 → 244|8, 1240, 0, 2, 4, 912|2152 → 3064|
|8|256|77824 → 77824|172 → 212|64, 304, 0, 2, 32, 304|608 → 912|
|12|64|1024 → 4096|204 → 244|40, 64, 16, 4, 10, 64|128 → 192|
|24|256|466944 → 77824|208 → 228|16, 1824, 0, 2, 8, 304|2128 → 2432|

**[V]** On this non-PAP path the queue body loops back after each item
(`P/Components/WorkAssignment.py:1209–1213,1251–1256`). A valid home ticket skips
the steal, a home miss cannot exit before the neighbour pop, and an already empty
home supplies a sentinel that also forces the neighbour pop (`:599–600,627–638,736–769`).
Thus a completed S drain requires **attempts**, not successful transfers. Neither
the packet nor a runtime “dynamic” label by itself distinguishes Q from S.

**[M]** In this panel, **not** the earlier diagnostic,
the two observer launches on 3 stole one item each, from q5 then q7: in each victim
154 home + 1 stolen, elsewhere 155 home. The three other cells took the neighbour
path but made no successful transfers. Each row's miss counts below apply separately
to **each queue** and **each launch**; each launch ended with zero real counters.
Norm is the client-reported error for all four validation calls in the row, not a
bitwise equivalence check. `data/codex_ws_slots.csv` includes the two per-victim
vectors separated by `;`, in q0…q7 order, only on the witness records.

|cell|valid/queue|home / neighbour misses|stolen totals|norm|A mean µs|Q mean µs|S mean µs|
|---:|---:|---:|---|---:|---:|---:|---:|
|3|155|114 / 114|1, 1|2.42276e−5|79.9822|81.0743|81.2340|
|8|38|38 / 38|0, 0|3.36863e−5|110.1028|112.7598|114.5073|
|12|8|8 / 8|0, 0|0|20.7158|12.4010|12.8782|
|24|228|38 / 38|0, 0|3.87042e−6|227.1198|242.7143|242.5258|

**[M vs H]** Latency %, negative faster. Contrasts compare 12 call means per arm
in six balanced blocks, not individual kernels. Minimum = ratio of the two minimum
call means. The predeclared control null is `100*abs(last/first−1)` within a block.
Both mean and minimum must clear the floor in the same direction. See
`tools/codex_ws/report.py:summarize` and `data/codex_ws_measured.csv` for SDs,
nulls and unrounded decisions (reported values rounded only on export).

|cell|pair|predicted|mean|min|floor|result|
|---:|---|---:|---:|---:|---:|---|
|3|Q/A|+10.25|+1.37|+1.52|1.00|slower|
|3|S/A|+14.60|+1.57|+1.72|1.00|slower|
|3|S/Q|+3.94|+0.20|+0.20|1.00|unresolved|
|8|Q/A|+0.54|+2.41|+0.67|1.68|unresolved|
|8|S/A|+0.82|+4.00|+2.92|2.76|slower|
|8|S/Q|+0.27|+1.55|+2.23|2.87|unresolved|
|12|Q/A|−50.00|−40.14|−40.75|1.00|faster|
|12|S/A|−48.90|−37.83|−38.51|1.00|faster|
|12|S/Q|+2.20|+3.85|+3.79|1.76|slower|
|24|Q/A|+0.73|+6.87|+6.11|1.00|slower|
|24|S/A|+0.83|+6.78|+6.42|1.00|slower|
|24|S/Q|+0.10|−0.08|+0.29|2.12|unresolved|

**Decision.** Keep A under the stealing gate. Cell 12's improvement over A already
exists with Q (16 tiles → 64 parts); adding stealing **increases** latency vs Q by
3.85%. Q/A does not isolate splitting from persistence or the queue itself. The
other three S/Q contrasts are unresolved, not proofs of equality. Cell 3's observed
transfer is evidence for the mechanism, **not** the rate in uninstrumented S or
evidence of a saved round. No claim about USO or about a skewed, non-idle machine.

**Model limits.** The no-incremental-win prediction survived this test; the unit-cost
model is not quantitatively calibrated. It overpredicts S/A on 3 by 13.03 percentage
points, underpredicts it on 24 by 5.95, and overstates the saving on 12 by 11.07.
The queue counts constrain transactions, not exposed stalls. [H] Overlap of queue
service with body work and locality changes from persistent tile order could separate
these regimes; the present panel does not measure either. No fitted constants,
selection of replacement kernels or follow-up search.

### Evidence and replay

The original files remain under `~/pt-data/codex-ws/panel1/`. SHA-256:

```text
31637c1ffa68c05f7632ceae512a629f7913d10f46a34db30d9e7bf45c935c48  samples.jsonl
fdbdd42e53d4a5fda7465eafa0f5ee795aeca7b8554611eea5fcefad0bea36e9  environment.json
32a630d2d68795ba3a10606f099846b95105ca926a11c4c570ccdfe377bd1ccf  complete.json
```

Run from repo root, CPU only, with a new export directory:

```bash
P=polymorphic-tensile; T=$P/tools/codex_ws; D=$HOME/pt-data/codex-ws
python3 -B "$T/evidence.py" "$P/data" "$D/panel1"
python3 -B "$T/check_guard.py" "$P/data" "$D/panel1"
python3 -B "$T/report.py" "$P/data" "$D/panel1" --export "$D/replay"
cmp "$P/data/codex_ws_measured.csv" "$D/replay/codex_ws_measured.csv"
cmp "$P/data/codex_ws_slots.csv" "$D/replay/codex_ws_slots.csv"
```

[M, CPU] At first publication `tools/codex_ws/check_guard.py:attacks` accepted the
complete positive panel and rejected 113 mutations including rehashed truncated,
extra, duplicate and reordered records, missing pins, bad packet, impossible steals,
bad validation and malformed times. The summary CSVs alone cannot validate raw logs.

### Review corrections and evidence boundary

**[M, CPU]** Reproduced the independent round 7 negative tests on `16c1399e2f6`:
56/67 rejected, **11 malformed records admitted**. Round 8 also found that the old
replay ignored missing or empty environment metadata. None of these defects was
present in the original records. Replayed the fixes on the real panel with
`51756c15576:polymorphic-tensile/tools/codex_review_ws_{guard,panel}.py:exercise,challenge`:
67/67 corruptions and all six frame/environment alterations rejected. The independent
reduction matched all 160 slots and 12 summaries. The local suite now rejects 161
mutations, with valid controls. Both CSVs are byte-identical to `47269a48e33`;
no measurement was repeated. Use the full `panel1/samples.jsonl` with the review
guard: the four-record diagnostic's synthetic timing fixture retains the **validation**
rotation header and is no longer a valid timing positive.

**[V]** `tools/codex_ws/evidence.py:Contract.bench,number` now requires the exact
device header, inactive bias and aux types, canonical six-significant-digit client
numbers, and a possible passing nonempty allclose pair. It recomputes the rotation
from packed A+B+D bytes (beta zero) and the iteration cap. Cell 12's 262,144 bytes
really do print as `0 MiB`; on 3 the field must be `169 MiB`. Both CPU and GPU
GFLOP/s × µs must match `2MNK/1000`; reported GB/s × µs must match
`1e6*(bytes/2^30)` here, all at relative tolerance `2e−5` for printed products.
Sources under `projects/hipblaslt/`:

- `clients/common/include/allclose.hpp:50–61,158–185`, `argument_model.hpp:121–189`;
- `clients/common/src/utility.cpp:239–258`, `hipblaslt_arguments.cpp:355–410`,
  `clients/bench/src/client.cpp:1216–1221`;
- `clients/common/include/testing_matmul.hpp:3277–3295,3512–3523`,
  `library/src/benchmark/hipblaslt_benchmark/benchmark_stats.hpp:131–170,234–243`.

**[V]** `tools/codex_ws/evidence.py:environment,run_id,Contract.replay` requires
the device, driver, idle reads and distinct host, bench and interposer hashes.
The default run ID pins the SHA-256 of the canonical completion manifest followed
by the binary SHA-256 digest of `environment.json` (one SHA-256 over that concatenation).
The manifest in turn pins plan, build and raw samples. Reformatting the manifest is
allowed; editing a slot and simply refreshing its local checksum is not. For a new
run, independently retain the ID printed by `tools/codex_ws/run.py:run` at collection
and supply it with `--expect-run` to `evidence.py` or `report.py`. This is an integrity
check against an independently retained fingerprint, not authentication of a hostile
producer. `check_guard.py` targets the published panel only.

### Recreate the scoped build

**[V/M]** CPU gate from the worktree root, Python 3.10+, ROCm 7.2.0, a built
rocisa binding, PyYAML and msgpack. `prepared` must not exist. The retained first
generation is `$D/cpu1`, the four returned bundle/metadata pairs are in `$D/library`.
The fresh `$D/cpu2` reproduction matched the logic, plan, all 12 linked bodies and
probe pins. Use separate paths for later reproductions.

```bash
P=polymorphic-tensile; T=$P/tools/codex_ws; D=$HOME/pt-data/codex-ws
prepared=$D/rebuild
export PYTHONDONTWRITEBYTECODE=1 ROCISA_BACKEND=rocisa
export PYTHONPATH=$HOME/pt-build/gfx1201/release/tensilelite/rocisa
export PATH=/opt/rocm/llvm/bin:/opt/rocm/bin:$PATH
python3 -B "$T/prepare.py" "$prepared"
cmp "$prepared/plan.json" "$P/data/codex_ws_plan.json"
python3 -B "$T/witness.py" "$prepared"
python3 -B "$T/pin.py" "$prepared" "$D/library" | cmp - "$P/data/codex_ws_pins.json"
```

On an allocated compute node stage an isolated build root. Under `src/` copy
`projects/hipblaslt` **without shipped logic**, `projects/hipblas-common`,
`shared/{origami,stinkytofu,mxdatagenerator}`, `cmake` and
`polymorphic-tensile/bench/remote/fe2_build.sh` from `0327e72904d`. Only the four
`$prepared/logic/*.yaml` go in `src/projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/ws942/`.
In the build root place `tools/codex_ws/{launch.cpp,run.py,evidence.py}` and
`$prepared/witness/*.co`. The OpenBLAS reference was extracted privately, not
installed on the host (Ubuntu package `libopenblas0-pthread`, 0.3.20+ds-1).

```bash
ROCISA_BACKEND=rocisa bash src/polymorphic-tensile/bench/remote/fe2_build.sh "$PWD" gfx942 ws942 16
/opt/rocm/bin/amdclang++ -x hip --offload-arch=gfx942 --hip-link -O2 -std=c++17 \
    -Wall -Wextra -fPIC -shared launch.cpp -o launch.so -ldl
mkdir reference
(cd reference && apt-get download libopenblas0-pthread && dpkg-deb -x ./*.deb .)
```

Return the `build-gfx942/Tensile/library/gfx942/TensileLibrary_*_Contraction_*`
`.co` and `.dat.zlib` files to the CPU gate. Re-run `pin.py` on those files;
stop on differences, do not substitute an index. Place the verified
`data/codex_ws_{plan,pins}.json` in the build root. The panel command there was
`python3 -B run.py . "$idle_gpu" panel1` (one idle device index, new output path).
`tools/codex_ws/run.py:setup,execute` verifies scoped hashes, loads the built host
library and confines the private BLAS to strict runs. `evidence.py:Contract.command`
constructs each exact bench invocation. Replaying the existing data needs none of
this node setup or a GPU allocation.

## Comparison with feature-enable-p3

**[V] Same enablement, different tests.** My edit and forecasts were committed at
`2f0a94c798c` and `75bfec10ad8` before consulting the peer branch. The peer's
`0e181bdc57c:polymorphic-tensile/sessions/feature-enable-p3/STATUS.md:11,15`
independently identifies Hybrid's default OFF decision and chooses the same
`DynamicWorkQueue + WorkQueueStealing=1` edit on the incumbent. No global override
is needed. Its G=14/15/16 fingerprint is **planned** at that revision, not a peer
measurement. Here, the observed packets establish dispatch; the two-launch device
counts distinguish unsuccessful neighbour attempts from valid transfers.

**[V/M] Different decision questions.** The peer reducer at `0e181bdc57c`,
`polymorphic-tensile/tools/feature_enable_p2.py:681–698,726–744,757–784`, checks
dynamic dispatch and compares each predicted candidate with the incumbent using
mean and minimum against an incumbent self-noise floor. This panel also compares
S directly to Q, includes sample deviations in the floor and requires both wins
for a stealing recommendation. Cell 12 illustrates why: S beats A by 37.83%, yet
loses to Q by 3.85%. An incumbent win alone would misattribute the benefit to stealing.
