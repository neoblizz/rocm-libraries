# Adversarial review, second session

All checks use the named snapshots. Paths are relative to `polymorphic-tensile/`, except
`H` = repo-root `projects/hipblaslt`, `T` = `H/tensilelite`, `P` = `T/tensilelite` and
`L` = `H/library/src/amd_detail/rocblaslt/src`. Positive latency deltas mean **slower**.
`[V]` code or committed data, `[R]` CPU replay of saved evidence, `[M]` new measurements,
`[D]` deduction under stated assumptions, `[H]` hypothesis. A failure on synthetic input
does not mean a corresponding failure occurred in the reported trials.

## Round 1 — merged tip `0327e72904d`, December 16, 2026

Predeclared at `0b0012bc8c8` and `316ad2a1bab`. No new GPU use. The previous review
at `f6144a89807` is retained, including its tools. Neither a PR review of the upstream
retune nor a search for better solutions is part of this audit.

### [feature-enable-p2] Uniform order does not mean no split

**[V/R] Contrary to `notes/feature-enable.md:1067–1072`, the split itself does not
exclude any of the seven static winners.** `T/include/Tensile/StreamK.hpp:147–152`
requires `0 < grid < tiles` for the uniform-order data-parallel fallback. Every winning
grid was **greater** than the tile count, by an integral factor F. Five used parallel
reduction. There, the field called `skTiles` holds **F**, not a tile count. For tree
it holds the number of stream tiles. See `T/src/StreamK.cpp:27–43,85–114,470–478`,
`T/src/ContractionSolution.cpp:6234–6251,7222–7306,7696–7770` and
`P/Components/StreamK.py:3738–3764` for the parallel remainder calculation.

From the repo root, `polymorphic-tensile/tools/codex_review_static.sh` builds a CPU
probe against the existing release host library. The inputs are exactly the seven
`guard=enable` rows in `data/feature_enable_p2_measured_gfx{942,950}.csv`. It checks
the observed grid and slot against host packing, both uniformity predicates on their
respective paths and every part's reference range against a separate quotient/remainder
calculation. It also rejects a ragged or atomic parallel split. No performance model or
selection routine is used.

| GPU:cell | tiles × F | iterations per tile | reduction | ordered part lengths per tile |
|---|---:|---:|---|---|
| 942:6 | 32 × 9 | 1,024 | parallel | 7 × 114, 2 × 113 |
| 942:11 | 8 × 12 | 100 | parallel | 4 × 9, 8 × 8 |
| 942:12 | 16 × 4 | 40 | tree | 4 × 10 |
| 942:15 | 2 × 2 | 20 | tree | 2 × 10 |
| 950:11,25,26 | 64 × 4 each | 64 | parallel | 4 × 16 |

**Limit.** This is a conditional test of the **partition**, with the observed grid,
non-atomic reduction, unit iteration granularity and the per-tile bit enabled. The tree
cases also pass without that capability. A real USO request can change launch parameters
or be refused for other reasons (`T/src/ContractionSolution.cpp:6880–7004,7122–7189`).
No claim that a device ran these seven with USO on or that D was bitwise uniform.
Replace the exclusion with: *the seven runs did not test USO. Their partitions are
compatible with uniform order; check the full launch and both replicated fills separately.*

### [feature-enable-p2] Static wins, not steals or library-wide guarantees

**[R]** Replayed 816 MI300X and 456 MI355X timing positions, including cell 7's
replacement. Same mean and minimum-of-call conclusions as `notes/codex-review.md`
rounds 24, 31 and 33. The seven mean changes are −6.91/−85.90/−42.45/−26.33% and
−63.15/−37.82/−38.65%. Seven static wins, **six** negative midpoints. These are
unfused comparisons using call averages in microseconds. Launch identity is supported
by separate probes, not a preserved UID and argument dump on every timed call.

**[R]** `notes/feature-enable.md:45–54,972–991,1027–1033`: only **3/7** gfx950
static S0 controls slowed by 5–8% outside their floors; a fourth was faster. The six
validated auto-S4 rows excluding 44 have median measured/best/midpoint
**+1.427/+3.345/+12.500%**. The +2.52/+8.33 predictions cover all nine. Strict
same-sign noncomplex nonzero predictions: **13/19**, median absolute error **24.617 pp**.
The published 13/20 and 22.698 pp include complex cell 6. The phase-1 claim of exact
zero time at `:30–39,95–100` is contradicted by phase 2; label it explicitly obsolete.

**[R]** The merged guard still falsely enables eight of 26 synthetic scenarios: wrong
timed UID, zero grid, wrong tiles, absent DP status, contradictory second result, zero
iterations, extra negative block and conflicting completion counts. See
`bench/remote/fe2_run.py:294–306`, `tools/feature_enable_p2.py:585–605,638–642` and
`tools/codex_review_guard.py:exact_cases`. Check success on the positive control too.

### [polymorphic-tensile] Fix the index, not only the detailed notes

**[R]** `notes/README.md:9–11,16` and `notes/graph-delta.md:33,555,731` still present
overstated conclusions even though previous reviews qualified them:

- `tools/codex_review_evidence.py:graph,replay`: 22/23 retained **repeats** agree in
  mean/min direction; 5/23 exceed +2.04% on mean time. At most **18/23** clear that
  ceiling. On pin 10555, 28672×512×8192, the prior paired recheck gave **+12.64/+13.02%**
  mean/min over two clean blocks. Mapping 0 retains staggering; it is not a two-axis
  recovery. Equal counts of starts do not imply equal latency.
- `tools/codex_review_policy.py:off_gates,row_gates,column_panel,projections`: 168 OFF
  pins on two respective fills give 147 row-only breaks, 5 column-only, **16 neither**.
  All 168 ON row checks pass. There is no matching 168-pin ON column set. The boundary
  test has **320** policy-OFF opportunities among 1,280 f32 observations, not 1,280
  opportunities to falsify a safe OFF decision (`tools/codex_review_fp8.py:boundaries`).
- The −1.54% column-only result is a **projection over 167** (16 measured flips and
  151 zeros assumed). The selected 23 retained timings give −10.687%; the five actual
  column repairs all slow down, geometric mean **+3.761%** vs OFF and **+0.658%** vs
  two-axis ON. `notes/uso-fp8-r2.md:350–405` already makes that distinction. The merged
  tip does not yet contain the column-mode API; distinguish that branch's experiment.
- `notes/graph-edit-procedure.md:29–33,60–72` and `notes/su0-retune.md:554–642` describe
  choosing other kernels. These are historical baselines only, not the accepted graph edit
  (`notes/decisions.md:32–63`). `README.md` still says setup only and implies a blanket
  deterministic result; restrict that to the requested row or column and the tested cases.

### Reproduction

From repo root; paths under `pt-data` refer to the retained local logs, not fresh device
launches. `codex_review_guard.py` and the old `--check` preference replay **should exit 1**
on these revisions. The older tools use pinned revisions internally; their measured CSVs
are unchanged in `0327e72904d`. The preference case is on the **unmerged** `b12a66e7470`:
the saved run again yields 384 row-fill mismatches after either override, not fresh data.

```bash
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
tools=polymorphic-tensile/tools
raw=$HOME/pt-data/codex-review/r20
fp=$HOME/pt-data/uso-fp8-r2
base=0327e72904d
"$tools/codex_review_static.sh"
"$tools/codex_review_mi300.py" --repaired --runs "$raw"
"$tools/codex_review_remote.py" --v4 --run "$raw/run950v4"
"$tools/codex_review_evidence.py" --logic --raw-root "$HOME/pt-data"
"$tools/codex_review_fp8.py" --raw "$fp/raw" --probes "$fp/timing"
"$tools/codex_review_policy.py" "$fp/timing" --colmode "$fp/colmode" --gatepins "$fp/gatepins" \
  --row-mode 0 --row-mode 1 --reported-rows "$base" --reported "$base:data/uso_r2_cells_gfx1201.csv" \
  --reported-colmode "$base:data/uso_r2_colmode_cells_gfx1201.csv"
"$tools/codex_review_guard.py" "$base" --logs "$raw"/{run942v4,run942c7,run950v4}
"$tools/codex_review_preference.py" "$HOME/pt-data/codex-review/r28/reset" --check
```

## Round 2 — [codex-ws] independent design `2f0a94c798c`

Predeclared at `088c5bc53c5`. **[V/R]** `tools/codex_review_queue.py` checks the
original line numbers and recomputes the proposed mechanism in `notes/codex-ws.md:57–114`
from the phase-2 frozen shapes, type widths, tiles and unrolls. On the one-resident
assumption, all 12 estimates match, in **line-service units**, not cycles. Q adds
eight persistent queues without stealing; S adds next-neighbor stealing to Q.

| cell | incumbent / Q / S | S/Q predicted latency | U items / G workers | valid steals in two logical schedules |
|---|---|---:|---|---|
| 3 | 6560 / 6753 / 6791 | +0.563% | 1240 / 304 | 0 or 1085 |
| 8 | 13952 / 14028 / 14066 | +0.271% | 304 / 304 | 0 or 266 |
| 12 | 728 / 364 / 372 | +2.198% | 64 / 64 | 0 or 56 |
| 24 | 36480 / 36746 / 36784 | +0.103% | 1824 / 304 | 0 or 1596 |

**[D] Dead counters do not establish who claimed the work.** In the single-hop,
sticky-empty graph (`P/Components/WorkAssignment.py:555–638,696–769`), queue q's
first exhausted pop can only occur after all its valid tickets are taken. Stealing
from q requires the predecessor to have exhausted its own queue already. The first
queue to exhaust therefore has **zero valid steals from it**. With eight nonempty
queues and workers on each, let d(n,q) count integers below n congruent to q mod 8.
Per launch the valid stolen count by victim satisfies `0 ≤ stolen[q] ≤ d(U,q)` and
`min(stolen)=0`. The total cannot exceed `U−min_q d(U,q)`. Neither `G` nor `U−G`
is a general upper bound. Per-queue successes **summed over launches** need not
have a common zero. For a counter vector indexed by thief, rotate the victim indices.

**[R]** Round-robin workers versus serialized home queues 0 through 7 reach both
ends on all four inputs (`codex_review_queue.py:simulate`). The latter is a logical
interleaving, not a scheduler prediction. In both, the ticket stream covers `[0,U)`
exactly once, **all counters wrap to zero**, and there are exactly G neighbor misses,
`d(G,q−1)` at victim q. Neither fixed miss counts nor resets alone imply transfers.
The script rejects seven malformed or impossible success vectors, notably one steal
from each queue on a single launch. Sent this check before the device study.

**[V] Scope corrections.** U+G versus U+2G counts **queue** atomics. With arrival
fixup the parts also increment the tile counter (`P/Components/StreamK.py:emitArrival`).
Cell 12 adds 64 such atomics to both variants, not 64 extra queue pops. If the four
arrivals of the critical tile each cost one additional serialized service, Q/S become
368/376 instead of 364/372; no change to the prediction of no incremental win. This is
a sensitivity, not a fitted correction. On whole tiles the logical factor 1 is **not**
the SK4 argument: `T/src/StreamK.cpp:304–348,391–400` packs zero split tiles, split 2
and half the even iteration count. Instrumenting a different symbol can verify only
the instrumented launch. Require the unmodified Q/S packet and actual identity too.

## Round 3 — [uso-column-mode] `b12a66e7470` and `e11426ea53a`

Predeclared at `65f99f8110d`. The latter commit changes the plan, not either scorer.

**[R] The reported format problem is already fixed on this branch.** The original
N=32 wide TN f16 log still gives 782 algorithms, minimum MTn 16, 168 predicted
breaks, 127 actual, 0 misses and 41 false positives. Old, new (`col0=`) and mixed
records parse. Changing only the last repeat of the second test solution from one
to two distinct columns produces one miss even though the summary still says zero.
The summary legitimately counts only first repeats
(`bench/gfx1201/rowcol_equivalence_harness.cpp:612–651`). Distinct values here are
hash counts, not a direct byte comparison (`:570–611`).

**[V/R] Counting parsed lines does not establish a complete experiment.**
`tools/uso_predictor.py:48–76,87–101` rejects `ALGO noise` but accepts 12 other
corruptions. Six expected observations can become five, three or seven. Changing
the last repeat's index, kernel, extent, first differing column or hash also
passes. A mismatched K or first-repeat count, missing summary or extra summary does
not affect the score. Require an external expected repeat count, one consistent
kernel per index, valid result fields and exactly one matching summary. Test
completeness separately from policy misses; a reporting tool can print a miss.

**[R] `bench/gfx1201/uso_col_report.py:169–184,219–264`** still prints a warning but
returns success and marks 10/10 groups complete after loss of all Qwen rows. The
original has all 20 triples, 60 records. Reject an unexpected frame before emitting
an apparently complete subset, even when each surviving triple is internally valid.

```bash
git show e11426ea53a:polymorphic-tensile/tools/uso_predictor.py | python3 -B - score \
  --raw-glob "$HOME/pt-data/uso-fp8/raw/thr_f16_f16_f16_wide_N32_uso0_TN_4096x4096.txt"
polymorphic-tensile/tools/codex_review_repeats.py e11426ea53a \
  --gate "$HOME/pt-data/uso-column-mode/uso_col_optb_gate.csv"
```

Expected at these snapshots: exit 1, 13 failed checks including the missing cell.
The four scorer positive controls and original gate must pass. The test uses
synthetic syntax fixtures except for the optional gate. No new GPU calls.

## Round 4 — [codex-ws] CPU closure at `75bfec10ad8`

Predeclared at `65f99f8110d`. Use `tools/codex_ws/{prepare,witness}.py` from the
reviewed branch to recreate a prepared directory, or use the original retained one:

```bash
cd polymorphic-tensile
python3 -B tools/codex_review_sk4.py "$HOME/pt-data/codex-ws/cpu1"
tools/codex_review_queue.py --occupancy 3:3:3:3 --occupancy 8:1:1:1 \
  --occupancy 12:8:8:8 --occupancy 24:1:1:1
```

**[V/R] Same incumbent plus the declared edit.** `tools/codex_review_sk4.py:verify_logic`
compares the full solution dictionaries with the four original `ExactLogic` and
`Solutions` entries under `L/Tensile/Logic/asm_full/aquavanjaram/` (files in
`data/feature_enable_p2_frozen_gfx942.csv`, key `cell`). It checks **all** size
fields, including the extra four 128s on cell 12. No change to `ProblemType` or
undeclared tuned keys. Source indices 5/6/1/416 are **not** run indices. The
per-file remap is 0/1/2; the final library needs a separate index binding. The
12 IDs and kernel symbols are distinct. Cell 3 Q = 14060811603100493099 and cell
24 S = 15631177194688464077 exceed signed 64-bit range. Never cast these to
floating point or compare truncated integers (`P/SolutionIdGen.py:29–94`,
`tools/codex_ws/prepare.py:65–76`).

**[R] CPU assembly and predicted service.** All four regenerated As match the
prepared repeat after label normalization. All A/Q/S bodies differ. Relinked the
12 bodies and four instrumented copies locally as gfx942 code objects. Every
dynamic symbol table exports the intended function and descriptor. All four
relinked witness hashes match the saved objects. The static disassembly line
increments Q→S were 43/47/43/43, not literal counts of executed instructions;
the plan's +44 filtered source lines are a different quantity. The probe adds
eight instructions at the two pop sites combined in all four cases. The linked
ticket is shifted by three, queue added, compared **unsigned** to `TotalItems`,
then adds either 1 or 65536 using s13 at `AddressFlags + 128*q + {8,4}` for
home/neighbor respectively (`tools/codex_review_sk4.py:inspect`,
`tools/codex_ws/witness.py:32–46`). Both words are in padding, ending before
byte 1024 where the arrival flags start (`P/Components/StreamK.py:725–734,emitArrival`,
`T/src/StreamK.cpp:184`). Neither is mutated by the uninstrumented pop sites.

**[D] Generated, not observed, residency.** For these ≤256-thread wave64 bodies
the recipe takes the minimum of 8, 512 divided by the eight-aligned combined
VGPR allocation, 800 divided by SGPR count and 65536 divided by 256-aligned
LDS bytes (integer floors). See `P/KernelWriterAssembly.py:356–411,434–449` and
`T/rocisa/rocisa/include/hardware_caps.hpp:518–537,640–648`. Occupancy 3/1/8/1
respectively in each arm. Q and S predict 912/304/64/304 groups. All 12 points
agree with `data/codex_ws_plan.json` to its five decimals. Cell 3 becomes
2624/2893/3007 units A/Q/S, S/Q **+3.941%**. The three other points stand.

This does **not** establish the runtime-loaded symbol, packet, reset/reuse,
numerical validity, physical residency, a single successful transfer or any time.
The four observer objects must remain separate from timed runs.

## Round 5 — [feature-enable-p3] two independent address defects on gfx942 cell 38

Predeclared at `603099aaab6`, merged code `0327e72904d`. Sent the diagnosis in
steering. **This is not a work-stealing failure.** No performance claim or new GPU run.

**[R]** Re-emitted and assembled the pinned pair. Both kernel symbols match the
original log (`tools/codex_review_cell38.py:generate,verify_old_log`). The source is
`L/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased/` plus
`aquavanjaram_Cijk_Alik_Bljk_BBS_STA_BH_Bias_HAS_SAV_UserArgs.yaml`, `Solutions`
index 603. Discovery reports built index 19 / `0uR2w7Fosk8y`; validation of the
incumbent returned 0. The failure names index 20 and **the edited symbol**, not
an edited UID. The summary is StaticGrid, tree, 232 groups for 116 stream tiles,
partial flag set, no DP-only fallback, 950272 bytes required and given. The log's
`skSplit=1` is not the number of workgroups on each tile. With 256 iterations per
tile there are two equal 128-iteration ranges (`T/src/StreamK.cpp:27–43,85–114`).
The failing validation returned 2, norm 1.00372; 117079/118784 elements outside
tolerance. The old log cannot independently attest UID and packet at every stage.

**[V/D]** M=16, TN, K=65536. This BF16 client lays out **16 rows** before the next
K block. A DepthU=256 step in swizzled A spans `16 × 256 × 2 = 8192` bytes;
normal B needs `256 × 2 = 512`. Both client packing paths have the same permutation
(`H/clients/common/include/testing_matmul.hpp:440–468,573–593`). The auto-GSU
incumbent has both A factors (`P/Components/GSU.py:416–421,514–524,542–557`).
The static edit has **neither**:

1. `P/Components/StreamK.py:641–662,1190–1205` returns factor 1 for classic DTV,
   via `P/Common/Utilities.py:isSubtileSwizzledTensor`. In this emission, A's
   local-start term is `start × 256 × constStrideAL(1)` elements. Part 1 therefore
   starts at 65536 bytes, not 1048576. The comment about DTV stepping one row is
   not a property of this host layout. The other code path at `:1322` was not
   the one observed here.
2. The new GSU-off branch scales TDM but not classic DTV
   (`P/Components/GSU.py:GSUOff.graIncrements`). The emitted ordinary A advance
   is **512** bytes; normal B is correctly 512. Even the first part reads the
   wrong A window on its second iteration, before any reduction. StaggerU is 0.

**[D]** For part `p` and local iteration `j`, compare the origin
`128*p*start_scale + j*step` with `8192*(128*p+j)` in bytes. Wrong windows out
of 256: **255** as generated; **254** correcting only start; **128** correcting
only step; **0** correcting both. A distinguishing input is a single matched
nonzero A/B pair at K coordinate 256 (tests advance) or 32768 (tests second
start), with all other entries zero. These are logical counterexamples, not
device results. Repair both dependencies on the **same** incumbent. Require the
original pinned numerical check to pass before claiming the full failure fixed.
Do not extrapolate to TDM, subtile, MX or a different block size.

```bash
export PATH=/opt/rocm/llvm/bin:$PATH ROCISA_BACKEND=rocisa
export PYTHONPATH="$HOME/pt-build/gfx1201/release/tensilelite/rocisa"
python3 -B polymorphic-tensile/tools/codex_review_cell38.py --expect-defect \
  --log "$HOME/pt-data/codex-review/r20/run942v4/logs/cell38.log"
```

`--expect-defect` requires the exact archived error. Without it the checker rejects
bad origins. `--assembly DIR` reads `inc.s` and `edit.s` instead of regenerating.

## Round 6 — [feature-enable-p3] auditing the gfx950 “inert” explanation

Frame committed at `603099aaab6` and `37d53ec0afa`. Merged `0327e72904d`, all seven
timed sk3 S0 controls, no exclusions. Replay with the same environment as round 5:

```bash
python3 -B polymorphic-tensile/tools/codex_review_s0.py \
  "$HOME/pt-data/codex-review/r20/run950v4" "$HOME/pt-data/feature-enable-p2"
```

**[V/R]** Re-emitted all 20 arms (seven incumbents, seven static edits, six
auxiliary hybrid edits). Discovery matches source UID and incumbent symbol; each
summary matches the regenerated edit symbol. Historical per-slot identity is not
recoverable. `tools/codex_review_s0.py:emit_panel,main` checks the complete blocks
and the same geometry, thread count, WGM, WGMXCC, SU, LDS bytes and **generated**
occupancy for each incumbent/sk3 pair. All seven go from GSU 1 to 0. The hybrid
summaries also say StaticGrid. All 13 have grid = tiles, zero required workspace,
`dpOnly=no`, `partials=yes`. The last flag is **not** proof of a physical split:
it tests only `skTiles()>0` (`T/src/ContractionSolution.cpp:8221–8256,8396–8399`).
Tree partitioning gives one full tile per group in these cases.

|cell|occupancy, rounds|ΔSGPR / VGPR|mean Δ, µs|six paired block Δ range, µs|mean / min-call / floor, %|
|---|---|---|---:|---|---|
|2|1, 6|+14 / 0|+0.584|+0.138 to +1.454|+0.348 / +0.495 / 1.000|
|5|1, 1|+16 / 0|+0.757|+0.740 to +0.772|+5.659 / +5.654 / 1.000|
|6|8, 1|+14 / +3|+0.310|−0.123 to +0.769|+5.635 / +12.855 / 12.414|
|7|8, 1|+14 / +3|+0.495|−0.014 to +0.797|+8.820 / +8.622 / 11.071|
|8|6, 1|+16 / −5|−0.107|−0.129 to −0.091|−1.297 / −0.972 / 1.000|
|9|2, 1|+14 / 0|+0.898|+0.858 to +0.928|+5.140 / +5.355 / 1.000|
|10|1, 1|+14 / 0|+0.863|+0.839 to +0.881|+7.538 / +7.657 / 1.000|

**[D]** Rounds = ceil(tiles / (CU count × generated occupancy)); these are not
hardware samples. Each range is descriptive: difference of the two slot averages
per arm in each block, not a confidence interval. Floor = max(1%, worst absolute
within-block incumbent self-delta). Only 5/9/10 slow beyond it on **both** metrics.
Cell 6 crosses it on minimum only. No occupancy cliff in any pair. Filtered source
line differences for 5/9/10 are +147/−1023/+261, not even a common sign. 5 and 8
both add 16 SGPRs yet have opposite signs in every block. Neither resource count
nor an identical added time for every kernel is an adequate explanation.

**[V/H]** The path still computes iteration bounds and tests partial-tile state
(`P/Components/StreamK.py:852–858,1341–1359,1386`; local-start instruction in all
edits). That is a real edge even for whole tiles. The driver passes fixed hot
counts (`bench/remote/fe2_run.py:156–157,283–296`); the default is a synchronized
host clock (`H/clients/bench/src/client.cpp:712`, `H/clients/common/include/testing_matmul.hpp:8017–8021`,
`H/library/src/benchmark/hipblaslt_benchmark/benchmark_timing.hpp:151–184,320–330`).
The summary and validation records report `use_gpu_timer=0`. These latencies do
not attribute time to instructions or isolate host submission. Dispatch overhead,
the persistent prologue and stalls remain candidate costs, not identified fractions.
The generalization to “most gfx950 S0 entries” in `notes/feature-enable.md:982`
does not follow from this panel.

## Round 7 — [codex-ws] first valid transfer witness `16c1399e2f6`

Predeclared at `2873992b4a1`. Paths within the target tool directory below use
`W` = `tools/codex_ws/`. No replay on a device by this reviewer.

**[R] Verified for the two diagnostic launches, not any timed launch.** Rebound all
12 entries, including unsigned UIDs, built indices, solution hashes and individual
assembled `.text` in each scoped bundle. `W/pin.py:38–96` reproduced the exact
committed pins. `validation2/samples.jsonl` has the declared SHA-256 and exactly
four accepted cell 3 records, not a completed run. For each snapshot difference,
eight victims × 155 useful pops, 114 home misses and 114 neighbor misses per
victim. Victim 7 alone has 154 home plus **one neighbor success** in each launch.
Padding and queue words agree. `W/launch.cpp:97–160` checks the same original
function, dimensions, shape, packet and queue pointer across calls. The probe
loads a separate symbol-matched image, compares the next pre-state with the first
post-state, and synchronizes for copies. Combined with round 4 this distinguishes
actual valid tickets from failed attempts. It does not time those instrumented
calls or infer the same schedule on the uninstrumented S arm. A non-null workspace
pointer and zero bytes required are compatible (`T/src/ContractionSolution.cpp:1150–1153`).

**[R] Challenge result: 56/67 rejections.** Real A/Q/S and witness positives; a
synthetic timing record exercises timing syntax only. Both phases reject wrong or
missing UID/index, symbol, rate, µs, shape, command-result count, calls, physical
launch, grid, flags, workspace, exit status and probe leakage. All eight damaged
counter cases fail, including shifting a valid home pop between victims with total
unchanged. Missing, duplicate and contradictory summaries, explicit `failed` rtol,
nonfinite norm and the norm limit itself fail. Good.

**[V/R] The 11 accepts are malformed evidence, not observed device faults.**
`W/evidence.py:135–179` accepts `atol=0.5` and `rtol=0.055` (it requires only <1).
Neither is a possible passing value for a nonempty matrix: the client tests
`1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1` (`H/clients/common/include/allclose.hpp:50–61,170–192`).
The norm limits **do** match the max of input and output tolerances
(`H/clients/common/include/norm.hpp:677–747`). CPU-us=1 with the unchanged CPU
rate is accepted. Both phases accept `..` GB memory, a zero-sized rotating problem
on this large cell, `bias_type=?` or `aux_type=failed`. These are separate from
the claim of a valid transfer. Check the allowed tolerance set, reject malformed
fields and reconcile `CPU-us × CPU-Gflops` to `2MNK/1000` with printing tolerance.

```bash
art="$HOME/pt-data/codex-ws"
git show 16c1399e2f6:polymorphic-tensile/tools/codex_ws/pin.py | \
  python3 -B - "$art/cpu1" "$art/library" | \
  cmp - <(git show 16c1399e2f6:polymorphic-tensile/data/codex_ws_pins.json)
python3 -B polymorphic-tensile/tools/codex_review_ws_guard.py 16c1399e2f6 \
  "$art/validation2/samples.jsonl"
```

The second command exits 1 on this snapshot. No partial run contributes a timing.

## Round 8 — [codex-ws] full MI300X panel `47269a48e33`

Checks predeclared at `44912886802`. **[R] All 160 slots and 12 exported summaries
agree** with an independent reduction (`tools/codex_review_ws_panel.py:check_item,
reduce_cell,compare`). Checked the original digest, environment digest, binding,
exact per-call order, CLI, solution, symbol, UID, index, physical grid, dynamic
packet, workspace pointer presence, shape, timing/validation counts, output norm,
allclose set and both GPU and reference rates × µs. The two extra tolerance tests
and malformed cases from round 7 still reproduce on this revision but none occurs
in the real panel. Reported units are mean µs per hot launch within a process,
not total batch time or the best individual kernel duration. Sample deviations
use denominator n−1; the minimum statistic uses the fastest of 12 call averages.

|cell|predicted S/Q %|mean / minimum %|floor %|S faster blocks|S before / after Q, mean of paired %|observed valid steals|
|---|---:|---|---:|---:|---|---|
|3|+3.941|+0.197 / +0.195|1.000|2/6|+0.317 / +0.081|1 from q5, 1 from q7|
|8|+0.271|+1.550 / +2.232|2.865|1/6|+1.148 / +1.949|0, 0|
|12|+2.198|+3.847 / +3.789|1.762|0/6|+3.658 / +4.042|0, 0|
|24|+0.103|−0.078 / +0.292|2.121|3/6|+0.238 / −0.391|0, 0|

**[D]** “Before” means S occurs earlier in the **first half** of the palindromic
block, three blocks per direction. The sign on 24 is sensitive to this partition
and to the minimum statistic. Only the **loss** on 12 exceeds the S/Q gate on
both metrics. Q/A −40.137% mean and S/A −37.834% there support a useful change
of work assignment, not a gain from stealing. The observed transfers are from
two separate **instrumented** launches per cell, 2 of 6864 total useful tickets
across the panel, not a sample of the hot launches. Round 7's q7/q7 observation
was a different validation prefix. The model gets the absence of an incremental
win right, not the latency magnitudes.

**[R] Replay limitation.** `W/evidence.py:Contract.replay` rejects rehashed
drops, extra records, duplicates and swaps. It accepts both a missing and an
empty `environment.json`. The document's independent digest *does* match the
file present (`notes/codex-ws.md`, “Evidence and replay”). Check that digest too
when relying on the host or observer fingerprints; the manifest does not do it.

```bash
run="$HOME/pt-data/codex-ws/panel1"
python3 -B polymorphic-tensile/tools/codex_review_ws_panel.py "$run" --published 47269a48e33
python3 -B polymorphic-tensile/tools/codex_review_ws_panel.py "$run" --challenge 47269a48e33
python3 -B polymorphic-tensile/tools/codex_review_ws_guard.py 47269a48e33 "$run/samples.jsonl"
```

Exits 0, 1, 1 respectively on this snapshot. The first command pins the original
environment as well as the raw sample digest; the other two intentionally attack
the reviewed checker, not the original measurements.

## Round 9 — [uso-column-mode] two same-object archives, not a fresh-object proxy

Predeclared at `51756c15576`. At review time the new source had **not** yet been
published (plan `e11426ea53a`). This finding binds the archived run to its saved
library fingerprint, not that plan commit. No new GPU execution.

**[R] The second archive fixes both failing resets.** Host SHA prefixes before /
after `dc66922a1950` / `6c8c27f4daf9`. Prior `tools/codex_review_preference.py:prepare`
creates one Gemm for each of four schedules, changes preference on that instance,
gets a heuristic, checks the pin, initializes and launches with three distinct D
prefills. `--check` on the second archive returns 0. The new independent
`tools/codex_review_reset.py:verify,arguments` checked all **96** launch frames
(four schedules × 12 × two hosts), exact inputs, index 10613, UID
366143595342083825, workgroups, ordered 208-byte argument fields and dimensions,
stable pointers within an instance, every `ALGO` including first-difference and
both hashes, and the first-repeat-only summary. For this harness **four**
`Running kernel:` messages per file describe initialization; the 12 `Kernel`
frames are launches.

|replicated axis|fresh and explicit 1 D hash|explicit 0 or 2 D hash|unequal FP16 elements on reset before → after|
|---|---|---|---|
|row|`1fa8b23e042da383`|`16248c5df5b1cf83`|384 → 0|
|column|`f197040162575383`|`f4d9c061b0a90d83`|0 → 0|

**[R]** The verdict uses nonzero, finite, **raw FP16 bytes**, not hash equality.
The two control matrices are distinct on *both* axes. For each 0/2 override the
old third stage repeats the override exactly. Now it repeats the fresh result
exactly with packed word 1. The old column reset is therefore wrong even though
columns remain equivalent. First differing row on the override was 1344. No
other stage changed between archives. The first-repeat summary alone would have
passed before and after. This does not test other shapes or grouped GPU dispatch.

```bash
before="$HOME/pt-data/codex-review/r28/reset"
after="$HOME/pt-data/uso-column-mode/fix2/review_reset"
python3 -B polymorphic-tensile/tools/codex_review_preference.py "$after" --check
python3 -B polymorphic-tensile/tools/codex_review_reset.py "$before" "$after"
```

One positive `0_row` followed by 11 separate CPU faults in temporary copies all
discriminated: lookup UID, final hash, grid, offset, ALGO index, summary N,
stride C, preference, truncated bytes, infinity, or the override substituted at
reset. The predecessor tools are unchanged.

**[V] Documentation mismatch at `e11426ea53a`**: `H/library/include/hipblaslt/hipblaslt-ext.hpp:125–137`
describes −1 as inheriting the handle. This misses a descriptor override. The
intended baseline is per problem as set, not a fresh handle read
(`L/rocblaslt_auxiliary.cpp:3924–3928`; `notes/uso-column-mode.md`, P7b).

## Round 10 — [codex-ws] `2a5a04a440e` closes the replay holes

**[R] Closed.** Reran the round 7 and 8 commands on the full `panel1` with this
revision. `tools/codex_review_ws_guard.py` now rejects **67/67** after the original
positives. `tools/codex_review_ws_panel.py --challenge 2a5a04a440e` rejects all
six altered frames, including missing/empty environment. `W/evidence.py:run_id,
environment,Contract.replay` now binds a canonical completion manifest and the
environment digest to an independently supplied ID. The 12 re-derived pins still
match. `W/check_guard.py` passes its positive and 161 negatives. `W/report.py`
reproduces both CSVs byte-for-byte. The 160 slots and 12 independently recomputed
summaries also pass with `--published 2a5a04a440e`. These checks apply to the
published panel, not a subsequently collected run with a different trusted ID.

**[R] Column controls remain green at the plan tip `e11426ea53a`.** Run
`tools/codex_review_cache.sh e11426ea53a` and `tools/codex_review_grouped.sh e11426ea53a`
with `OUT` set to an empty scratch directory. Both exit 0. Mode-keyed entries
100/101/102 remain distinct; legacy 900 shared. Descriptor and handle cache probes
each accept 3/3 equal-mode reuses, 0/6 changed modes, 0/9 changed indices. These
CPU tests cover cache keys and grouped support/packing, **not** restoring each
baseline in the C++ extension or mixed-mode device launches.

## Round 11 — [feature-enable-p3] broader baseline rejection checks

Predeclared at `d24a91b9c41`. **[R] Merged `0327e72904d`, not a phase 3 result.**
Used one archived, already-designated S1 key (gfx942 cell 11) as a format template
for the real driver and reducer, with no calls to a bench. The synthetic positive
binds stable identities and 100/80 µs mock slot times. The edit UID is synthetic,
not recovered from the old run. No sweep, ordering change or gain inferred.
Driver and analysis preserve the positive. Of 32 single faults **23 still enable**:

|fault site|unsafe enables|examples|
|---|---:|---|
|launch|5/8|duplicate summary, selected 77 but final 96 with no change, split 7 not 12, zero given vs 393216 required, contradictory fallback|
|validation|7/8|wrong index or UID, `atol=failed`, norm 0.5 or −1, wrong K, explicit norm failure on stderr|
|timing|10/10|missing UID, wrong kernel, M, transpose, batch, beta or datatype, negative or 1000× inconsistent rate, contradictory second identity|
|saved|1/6|edit index in metadata changed to 9|

`bench/remote/fe2_run.py:parse_sk_summary,main` checks a subset of the fields.
The timed path takes the first listed name/index and first positive time; the
validation verdict trusts status. `tools/feature_enable_p2.py:_launched_ok,cmd_analyze`
uses the first launch match and checks finite norm, not the type-specific limit.
These counts are **not additive** with the predecessor's 8/26 because the cases
and controls differ. They do not show that those corruptions occurred. Confirm
an end-to-end positive first when adapting to a new protocol: refusing all old
fixtures is not a working guard.

```bash
python3 -B polymorphic-tensile/tools/codex_review_fe2.py 0327e72904d \
  "$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log"
```

Expected exit 1 on this snapshot. `tools/codex_review_fe2.py:scenario` checks that
each fault actually fired and that the positive's timing columns are the mock
100/80 µs, not a probe, unit substitution or validation time.

## Round 12 — [uso-column-mode] repair `6cc68261afc`, reviewed tip `6d9973db11a`

Predeclared at `0b0012bc8c8`, `51756c15576` and `e347337b152`. The final tip only
changes status from the tested merge `fb387ceb802`.

**[M] Independent stored-preference replay passed.** Local gfx1201 workstation,
RX 9070 XT, WSL ROCm 7.2, December 16, 2026, 04:32:39–43 PST. No timing.
`rocm-smi --showuse` reported uninitialized driver on WSL (`/dev/dxg`, no KFD);
the workload check and open-device check both indicated idle. The predecessor
tool holds the GPU lock and repeats the preflight before the 48 calls. Used its
unchanged `b12a66e7470` harness/headers against the corrected host library; the
before/after binary digest matches the post-fix artifact documented at
`0daf7c900f3`, `6c8c27f4daf964f2b488408f6a0d700c69752180886bff20421fc23fe95cda71`.
This is a binary-fingerprint match, not a claim of a reproducible local build.

All four same-instance schedules had words `[1,0x01200001,1,1]`. The row checks
gave `[0,384,0,0]` unequal elements on **both** override schedules; columns zero
throughout. Every output buffer matches the peer's stored fixed run byte-for-byte.
All fresh and override controls still match the old run, and both reset outputs
now match fresh. `tools/codex_review_reset.py` checks all bytes and load frames
as in round 9. The `ALGO` line is not the only evidence.

```bash
tools=polymorphic-tensile/tools
out="$HOME/pt-data/codex-review-2/r12/independent"
python3 -B "$tools/codex_review_preference.py" "$out" --check
python3 -B "$tools/codex_review_reset.py" "$HOME/pt-data/codex-review/r28/reset" "$out"
for capture in "$out"/*.bin; do
  cmp "$capture" "$HOME/pt-data/uso-column-mode/fix2/review_reset/${capture##*/}"
done
```

The actual locked run was the first command without `--check` and with a new
output directory. Use the offline commands for subsequent evidence audits.

**[V] Scope and regression coverage.** `L/tensile_host.cpp:3950–4019,4418–4450`
stores separate problem and key values and one value per grouped member. Successful
initialization, create and update paths all record them (`:4483,4511,7563,7577,7643,7671`).
Restore happens at heuristic lookup (`L/rocblaslt_auxiliary.cpp:3927`, before
the active tuning check at `:3941`) and both support overloads
(`H/library/src/amd_detail/hipblaslt-ext.cpp:903,929`). The public preference
documentation at `H/library/include/hipblaslt/hipblaslt-ext.hpp:125–137` is corrected.
The mode recorded on the key need not equal the problem when no tuning file was
active at set time. `H/clients/tests/src/grouped_matmul_gtest.cpp:2708–2877,2884–2962`
exercises one instance and checks grouped member state. Stored `fix2/prefix_gtest.log`
fails both new tests; `postfix_gtest.log` passes both with 12/12 discriminating
regular cases. The separate grouped launch-cache test **skipped**. This is not
a mixed-group GPU proof. CPU cache and grouped probes from round 10 pass here too.

**[R] Scorer, frame and launch-count corrections closed.** At `fb387ceb802`:

```bash
raw="$HOME/pt-data/uso-column-mode"
python3 -B "$tools/codex_review_repeats.py" fb387ceb802 --repeat-flag=--reps \
  --gate "$raw/uso_col_optb_gate.csv"
python3 -B "$tools/codex_review_b8.py" "$raw/optb_bytes" --check --reported fb387ceb802
```

Zero failed scorer checks. Dropping all Qwen records returns 2 and produces no
apparently successful table. N=32 legacy f16 still scores 782 records with 0
misses and 41 false positives. All 12 regenerated/runtime pairs are byte-equal
within each pair; the corrected 24 records now sum to **144** launches. Evidence
and code at `1127052eb8c:tools/uso_predictor.py:read_log,cmd_score`,
`d9ad0ab3d21:bench/gfx1201/uso_col_report.py:gate` and
`2cf0c830ec8:bench/gfx1201/uso_col_optb_bytes.py`.

## Round 13 — [feature-enable-p3] `0e181bdc57c` first implementation

**[R] Cell 38 CPU fix confirmed at `7b38f497b2a`.** Recompiled both states with
the archived generator. The independently emitted assemblies agree with the two
`asm942fix` artifacts after only local-label normalization. The incumbent is
unchanged. Exactly two instructions in the static edit changed: the local K-start
multiplier (256 to 4096 elements) and A's SRD increment (512 to 8192 bytes).
Both B terms remain 512 bytes. The second A origin is now 1048576; **0/256**
wrong origins. `P/Components/GSU.py:GSUOff.graIncrements` and
`P/Components/StreamK.py:_preShuffleRows,computeLoadSrdCommon` now agree for
this case. Re-ran the two changed CPU codegen test files under
`P/Tests/unit/characterization/_codegen/` (`test_r7_gsu_reduce_char.py`,
`test_r9_preshuffled_char.py`): 53 passed, three pytest warnings. No numerical
repair claim until the corrected device validation.

```bash
scratch=$(mktemp -d)
src=projects/hipblaslt/tensilelite
git archive 0e181bdc57c "$src/tensilelite" | tar -xf - -C "$scratch"
export PATH=/opt/rocm/llvm/bin:$PATH ROCISA_BACKEND=rocisa
export PYTHONPATH="$HOME/pt-build/gfx1201/release/tensilelite/rocisa"
log="$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log"
python3 -B polymorphic-tensile/tools/codex_review_cell38.py \
  --generator "$scratch/$src" --against "$HOME/pt-data/codex-review-2/r5" \
  --log "${log%/*}/cell38.log"
python3 -B polymorphic-tensile/tools/codex_review_guard.py 0e181bdc57c
python3 -B polymorphic-tensile/tools/codex_review_fe2.py 0e181bdc57c "$log"
```

**[R] Guard only partially closed at `69eefa1b458`.** Four peer test functions
in `tools/test_fe_guard.py` and predecessor 26/26 pass. The richer mock positive
also passes. **17/32** faults still enable. Of round 11's cases: 4/8 summary
(selected, split, given, fallback), 5/8 validation (failed allclose, excessive and
negative norm, wrong K, explicit failure on stderr), 8/10 timed (wrong kernel,
M, transpose, rate sign or scale, batch, beta, datatype), 0/6 saved. The driver
parses but does not check the kernel in `bench/remote/fe2_run.py:65–125`; one
positive finite `us` and a matching listing are insufficient. The status/finite
norm test does not interpret an impossible norm or failed allclose
(`:397–413`, `tools/feature_enable_p2.py:673–715`). Cell 11's parallel field is
12, not 8: with 8 tiles and grid 96, `skTiles=skSplit=12`, workspace 393216
bytes. Do not apply the tree interpretation. Steering sent. No real timing was
used as an optimization result by these negative tests.

**[V]** `5b6c9dda049` (codex-ws DONE) adds only comparison text and status versus
`2a5a04a440e`. Its comparison to the *planned* peer fingerprint is correctly
qualified (`notes/codex-ws.md:433–449`).

## Round 14 — [feature-enable-p3] path and framing at `0e181bdc57c`

Predeclared at `d89d07bc7ef`. **[V] Host routing confirmed, with qualifications.**
The descriptor initializes the scheduling extension to 0
(`H/library/src/amd_detail/rocblaslt/include/rocblaslt-types.h:697`);
`L/tensile_host.cpp:2509,2868` copies it to the problem. In
`T/src/ContractionSolution.cpp:6258–6344` Hybrid defaults to static when OFF **and
no positive SM target**, absent a debug force. ON is dynamic. OFF with a positive
target, or AUTO, asks a heuristic which returns static on gfx942; on gfx950 it
also tests work, contention and occupancy (`shared/origami/src/origami/streamk.cpp:573–608`,
implementation trace only, not a predictor). The DynamicWorkQueue edit bypasses
that choice, **not** admission: `T/src/ContractionSolution.cpp:6364–6398` and
`T/src/StreamK.cpp:208–216` reject unknown, non-power-of-two or mismatched XCD
counts. Neither assignment alone establishes `WorkQueueStealing=1`.

**[V] Dynamic can still change decomposition.** For a supported unclustered
generated SK4, `T/src/ContractionSolution.cpp:6695–6730,7979–8009` uses queue
packing and permits arrival fixup subject to the kernel and problem; parallel
stores are Hybrid-only. A missed split or insufficient room can keep all tiles
whole (`T/src/StreamK.cpp:348–400`), *without* changing the dynamic assignment.
`T/src/ContractionSolution.cpp:7598–7610,7777–7799` selects the grid separately
and raises an undersized grid to cover nonempty queues. Verify actual grid,
`totalItems`, split and partials independently. Host summary prints
`numQueues(NUM_XCD)` and `dynamicPartialsSlots`, **not** `numQueues` or a steal
count (`:8413–8436`); `bench/remote/fe2_run.py:191–206`'s `numQueues` pattern
misses that exact key. A summary is not a ticket witness.

**[D] Pre-measurement fingerprint bound.** For the three planned grids, the
mandatory home + next-queue **misses** by victim, in q0…7 order, are:

| G | home misses | neighbor misses | sum by victim |
|---|---|---|---|
| 14 | 22222211 | 12222221 | 34444432 |
| 15 | 22222221 | 12222222 | 34444443 |
| 16 | 22222222 | 22222222 | 44444444 |

Each digit is one count. Use `tools/codex_review_queue.py:dist` on G and rotate
right once (round 2; `P/Components/WorkAssignment.py:555–638,731–763`). Add
`d(U,q)` to the last column and subtract 1 to get the atomic wrap limit. A total
of G neighbor attempts means **zero** valid transfers; a verified count greater
than G gives successes by subtraction, subject to the victim, launch and coverage
bounds in round 2. The asymmetry of the first two grids alone does not force a
success: let every home drain its valid items before scheduling any empty pop.
Conversely, if a **measured, per-launch** worker-load contrast cannot occur under
home-only service, that is a different test from observing resets. No device
claim from this table.

**[R] 13 more malformed records enabled** on a separate test frame. Single
listing with appended conflicting UID/name/kernel or index `38.5` (both validation
and timing), truncated second row, dangling header, duplicate `us` column with a
negative first value, conflicting final grid and effective path. Positive passes
first; result is 2/2 summary, 4/4 validation and 7/7 time unsafe enables, exit 1.
`bench/remote/fe2_run.py:65–125,155–170,191–206` takes first matches, drops
partial rows and admits duplicate header keys. Require unique complete records,
strict numeric fields and no conflicting extras. This is separate from 17/32.

```bash
python3 -B polymorphic-tensile/tools/codex_review_fe2.py 0e181bdc57c \
  "$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log" --framing
```

## Round 15 — [uso-column-mode] boundary checks on `6d9973db11a`

**[R] Actual gates reconcile.** Replayed `tools/codex_review_column.py:gates,option_b`
against the archived CSVs, raw logs and four published summaries. Counts are
576/288/60/36 repeats (pinned/heuristic/option B/option B4c), or 192/96/20/12
summaries. Do **not** call those 960 distinct launches: the two option B captures
share eight log names (both shapes × b4 and uso1 × both axes). There are 312
distinct stdout files and 312 stderr files containing only the pool cleanup
warning. Tags omit the campaign name (`bench/gfx1201/uso_col_optb_gate.sh:26–46`).
The shared 24 records agree with the surviving files, not two independent sets
of logs. The 24 pinned and 16 heuristic `col` cells all pass the **column**
clause; only one in each set passes the row clause. This is consistent with the
axis promised. These are harness hash comparisons (`bench/gfx1201/rowcol_equivalence_harness.cpp:564–630`),
not full buffer captures. Round 12 separately verified bytes on the reset pin.

**[R] CSV-only pass is weaker than the raw check.** The original 19 tests still
pass. A full-cell 729→730 replacement passes under a count of two and is rejected
under the exact named declaration, as documented in `notes/uso-column-mode.md:844–856`.
However, even with exact names, seven further damaged Qwen b16 row frames all
report `complete/uniform_all_reps/run_to_run_identical=1/1/1`, exit 0. In turn:
wrong K within cell, wrong axis length, `distinct=1` with first difference 1,
three `hash=failed`, empty `col0`, `kernel=stale`, or a simultaneous no-run row.
`bench/gfx1201/uso_col_report.py:188–252` checks modes, repeat IDs and index,
not these fields. Reject contradictory no-run/success records, require consistent
shape, mode, observed kernel, hex digests and per-clause extent before deriving
the verdicts. This is a separate robustness issue from the fixed missing cell.

**[V/R] Scoring.** `tools/uso_predictor.py:126–163` returns a table for each
of three impossible synthetic logs: four distinct columns with first difference
31 of 32 (at most two), full three-repeat block plus `launch_status=6` refusal
for the same index, or `ALGO_REFUSED ... status=0`. For first difference j>0
enforce `distinct ≤ 1+N−j`. In the harness a refused launch breaks the loop;
both forms of refusal require non-success (`bench/gfx1201/rowcol_equivalence_harness.cpp:516–523,554–560`).
These are not observed archival errors and do not reopen the C++ fix.

```bash
tools=polymorphic-tensile/tools
art="$HOME/pt-data/uso-column-mode"
python3 -B "$tools/codex_review_column.py" "$art" --reported 6d9973db11a \
  --build "$HOME/pt-build/uso-column-mode"
PYTHONPATH="$tools" python3 -B - "$art" <<'PY'
from codex_review_column import option_b, verify_build, Path
import sys
kernel = verify_build(Path.home() / 'pt-build/uso-column-mode', coalesced=True)
option_b(Path(sys.argv[1]), '6d9973db11a', kernel, coalesced=True)
PY
python3 -B "$tools/codex_review_repeats.py" 6d9973db11a --repeat-flag=--reps \
  --gate "$art/uso_col_optb_gate.csv" --boundaries
```

The last command exits 1 with ten failed checks; omit `--boundaries` to replay
the original positive and negative controls. No GPU work.

## Round 16 — [uso-column-mode] repeated set vs changed handle, `6d9973db11a`

Predeclared at `262e35f2605`. **[M]** December 16, 2026, 04:45:46–47 PST, local
gfx1201 workstation, RX 9070 XT, ROCm 7.2. `rocm-smi --showuse` uninitialized on
WSL; dxg and workload checks idle under gpu-lock. Same reviewed library digest
as round 12. Two processes, TN f16 512×512×4096, with and without the absent
test override path used by `H/clients/tests/src/grouped_matmul_gtest.cpp:2751–2766`.
Read the test hook, not heuristic choices. All 40 query statuses zero; no GEMM
launch, no timing or grouped numerical claim. Both stderr files contained only
the pool cleanup warning. The saved-status check was also made mandatory for
grouped queries in the tool.

| regular state, pref −1 except explicit overrides | problem (both) | key with file named | key with no file |
|---|---:|---:|---:|
| inherit handle 1 | 1 | 1 | 0 |
| override 2 | 2 | 2 | 2 |
| handle → 0, no new set | 1 | 1 | 0 |
| override 2 | 2 | 2 | 2 |
| re-set, inherit handle 0 | 0 | 0 | 2 |
| re-set, descriptor 1 | 1 | 1 | 2 |
| override 0 | 0 | 0 | 0 |
| restore | 1 | 1 | 2 |

**[V/M]** Grouped member baselines `[1,2]`, reordered `[2,1]`, then expanded
`[0,2,1]` all restored exactly after an override, including when a new set followed
an override on the old group. `L/tensile_host.cpp:7613–7643` clears and rebuilds
the vector. On a regular re-set the **inactive** key can retain the old explicit
mode: `:7549–7563` rebuilds the key only if active, then `:4008–4012` records its
current value. Default restores that value (`:4431–4436`). This does not imply
an incorrect lookup: the file path is consulted only when active
(`L/rocblaslt_auxiliary.cpp:3931–3947`, `L/UserDrivenTuningParser.cpp:72–92`).
The **active** key always matched. Do not claim even unused state is canonical
after a new set. No change to the reset verdict.

```bash
polymorphic-tensile/tools/codex_review_set_state.sh "$HOME/pt-data/codex-review-2/new-state"
```

## Round 17 — [uso-column-mode] a strict slot is not a complete block

Predeclared at `84f297c4dd5`. **[R]** At `6d9973db11a` the original raw schedules
and published reductions still reconcile. `tools/codex_review_blocks.py:validate_block,load,check_retest,check_gsuc`
checks ordered slots and timing data against the raw problems. Counts below are
**slots** before filtering and **rep-blocks** after, not GEMM counts. The main
bench records do not pin a UID per timed slot; do not infer same-kernel timing
from the other argument probes. The KV recheck has a separate identity sidecar.

| source | slots | strict blocks | median absolute same-arm null (%) |
|---|---:|---:|---:|
| heuristic | 512 | 39 | 0.967 |
| pin | 480 | 18 | 2.333 |
| KV recheck (128 / 512) | 128 combined | 5 / 4 | 20.155 / 0.715 |
| option B | 112 | 4 | 2.415 |
| option B4c | 80 | 4 | 2.04 |

**[R/V] Isolated reducer, not actual data:** `bench/gfx1201/uso_col_report.py:51–85`
groups by slot and tests the number of accepted rows against the number *present*.
It does not enforce the schedule in `bench/gfx1201/uso_col_bench.sh:119–123,180–185`
or `bench/gfx1201/uso_col_optb_ab.sh:66–72`. The CPU mock preserves the −5%
positive, correctly excludes noisy and CV 0.21 controls, but marks eight bad
frames strict: one or three col slots, swapped slots, negative CV, negative
minimum, minimum above mean, wrong arm, or wrong K in a single slot. Validate the
ordered tuple before applying strict vs sensitivity retention. The historical
panels passed that separate structural check.

```bash
art="$HOME/pt-data/uso-column-mode"
for check in --retest --gsuc; do
  python3 -B polymorphic-tensile/tools/codex_review_blocks.py "$art" \
    --reported 6d9973db11a "$check" "$HOME/pt-build/uso-column-mode"
done
python3 -B polymorphic-tensile/tools/codex_review_slots.py 6d9973db11a
```

Only the final, synthetic test exits 1.

## Round 18 — [feature-enable-p3] K coverage before device proof

**[D/R]** Fixed design, not a sweep. On cell 38 the BF16 permutation is
`[K/32,4,16,8]` within one 16-row block (`H/clients/common/include/testing_matmul.hpp:191–195,221,437–467`).
Every consecutive group of eight K values per row takes 256 bytes across rows.
An old 512-byte advance moves only 16 K positions. For an otherwise correct
256-wide local read the covered prefix is `256+16*(K/256−1)`. The old offset
does not scramble rows: it repeatedly addresses the beginning of K. Inverting
the permutation at every source position gives the following predictions:

| K | old distinct positions / row | fixed | expected pre → post validation |
|---|---:|---:|---|
| 256 | 256 | 256 | pass → pass (negative control) |
| 512 | 272 | 512 | fail → pass |
| 65536 | 4336 | 65536 | fail → pass |

`tools/codex_review_cell38.py:check_k_coverage` uses **emitted** immediate values
from rounds 5 and 13. Repeat each round's command, or replay its assemblies via
`--assembly DIR --expect-defect` and `--assembly FIXED --against DIR`. One
part and two equal parts where possible give identical coverage because the
start and increment agree, wrongly before and correctly after. The last column
assumes varying data, admitted shapes and no independent defects. It is not a
measurement or an assertion that two parts launch on the smaller problems.

**[V] Scope at `7b38f497b2a`.** `P/KernelWriter.py:12103–12104,12154–12164`
distinguishes classic A/B from TDM and other tensors. `P/Components/GSU.py:235–265,523–533`
keeps TDM at 16 and excludes subtile and the same operand's MX block from the
new multiplier; the VGPR increment path does **not** consume this immediate,
but the standard classic DTV operand requires BufferLoad
(`P/SolutionStructs/Solution.py:3876–3881,6555–6560,6599–6604`,
`P/KernelWriter.py:9048`). `P/Components/StreamK.py:614–675,1212–1216,1330–1337`
handles element and byte starts separately. The existing subtile-swizzled gate
precedes the MX exclusion and retains its own factor. The frozen gfx942 file has
only this one explicit swizzle among 37 rows with both flags populated; gfx950
has none among 20 (`data/feature_enable_p2_frozen_gfx{942,950}.csv`, columns
`pt_SwizzleTensorA/B`; blank flags are not negatives). A unit-test factor of
32 for a synthetic MI dimension (`P/Tests/unit/characterization/_codegen/test_r9_preshuffled_char.py:489–494`)
does not establish client layout compatibility there. No B-swizzled, TDM, MX,
subtile or 32-row device proof follows from this case.

## Round 19 — [feature-enable-p3] SK4 on the seven static wins, conditional

Predeclared at `e2526169e74`. **[D/R]** Run `tools/codex_review_static.sh`.
These are **packet checks**, not kernel selections or a forecast from Origami.
Assume the generated incumbent edit is admitted with arrival fixup, uneven
parts, unit K granularity, eight XCDs, full device, no debug overrides, default
K-split-aware host routing, non-atomic strided GEMM and sufficient workspace.
For a supported SK4 launch the host requests the **tree** grid, even when the
former SK3 control used parallel reduction (`T/src/ContractionSolution.cpp:7986–8038`,
`P/SolutionStructs/Solution.py:607–636`). For these underfilled grids the shipped
host's discrete tree factors and minimum eight K iterations give the F below
(`shared/origami/src/origami/streamk.cpp:498–525`,
`shared/origami/include/origami/streamk.hpp:MIN_ITERS_PER_CU`, dispatch trace only).
The CPU probe passes those factors to the linked `T/src/StreamK.cpp:Dynamic::computeSplit,partIterRange`
and verifies exact iteration coverage and the one-byte-short branch. It does not
execute the policy, the admission checks or a GPU kernel.

| gfx:cell | former SK3 grid/F | SK4 G=U / F | iterations per part | partial bytes | G if short |
|---|---|---|---|---:|---:|
| 942:6 | 288/9 | 256/8 | 128 | 25165824 | 32 |
| 942:11 | 96/12 | 96/12 | 4×9 + 8×8 | 393216 | 8 |
| 942:12 | 64/4 | 64/4 | 10 | 262144 | 16 |
| 942:15 | 4/2 | 4/2 | 10 | 16384 | 2 |
| 950:11,25,26 | 256/4 | 256/4 | 16 | 524288 | 64 |

**[D]** For every row, the default edit has one item per worker on average.
Lockstep home claims leave **zero** valid steals. Any useful transfer requires
some worker exhausting home before all of the next queue's initial useful
claims; dynamic assignment or many misses alone prove neither a transfer nor a
benefit. In particular 942:15 has only four items: homes 0–3, neighbor attempts
at victims 1–4, no thief for victim 0. Zero to three valid transfers are possible
in the abstract schedule. Do not require a worker on each **empty** queue
(`T/src/ContractionSolution.cpp:7777–7797`). A shortfall retains dynamic assignment
but packs zero split tiles, wire split 2. The arrival flag budget here is 1792
words, separate from partial bytes (`T/include/Tensile/ContractionSolution.hpp:123`,
`T/src/ContractionSolution.cpp:8004–8009`).

## Round 20 — [polymorphic-tensile] the merged channel argument at `0327e72904d`

Predeclared at `e2526169e74`. **[R]** Run
`python3 -B polymorphic-tensile/tools/codex_review_spread.py "$HOME/pt-data/graph-delta"`.
All 640 original heuristic AB slots have the stated f16 TN layout, lda=ldb=K,
and host timing. All 36 retained ten-slot blocks and their mean/min percentage
contrasts reconcile to `bench/gfx1201/results/graph_delta_ab_summary_gfx1201.csv`.
There are no per-slot UID/index listings. The separate argument snapshot covers
eight shape/token pairs, not all sixteen (`graph_delta_args_gfx1201.csv` in
that directory). Do not upgrade this to per-iteration same-solution evidence.

**[V/R] Incorrect premise.** `notes/graph-delta.md:74–83,128–139` and
`tools/graph_delta.py:96–106,126–133` say the pitches are powers of two ≥8192 B
and divisible by every candidate period. The benchmark declares its eight shapes
at `bench/gfx1201/graph_delta_ab.sh:71–78`. Three have non-power-of-two pitches
(12/36 retained blocks); two fail the stated condition even at the *specified*
4096-byte endpoint (7/36). No assumptions about actual channel hashing are needed.

| f16 projection | pitch (bytes) | pitch mod 4096 | row-start classes mod 4096 | blocks |
|---|---:|---:|---:|---:|
| llama3-8b-down | 28672 | 0 | 1 | 5 |
| qwen2.5-7b-down | 37888 | 1024 | 4 | 5 |
| qwen2.5-7b-gateup | 7168 | 3072 | 4 | 2 |

**[D] Correct the graph node, not the measured result.** Row addresses cycle
through `P/gcd(P,pitch)` classes mod P; *tile* bases use MT×pitch instead.
Thus a failed row predicate does not prove tile bases differ or predict the
opposite performance sign. `tools/graph_delta.py:404–425` computes a count of
**logical offsets over the whole driver domain**, not the concurrent physical
channels in `notes/graph-delta.md:70–72`. E.g. llama3-8b-q, 128, recorded word
`0x01200001`, MT64×64×64: 32 offsets spaced by 256 B. Even with the same aligned
base and no hash, hypothetical 256-byte stripes with periods 2048 and 4096 give
eight and sixteen classes respectively, not 32. Concurrent subsets and lane
offsets are another input. `P/Common/ValidParameters.py:752–770` describes older
architectures, not a gfx1201 measurement. A logical count is useful as an upper
bound for the stagger component at a fixed base, not an identity for all traffic.

**[R/D]** Direct paired map1/su0 geomeans are +1.199% on slot means and +1.114%
on minima; block ranges −7.694…+8.863% and −7.116…+9.219%. Similar aggregate
loss is compatible with loss of spread; it does **not** establish the exclusive
mechanism or exact equality suggested by `notes/graph-delta.md:475–480`. Likewise
an order difference removes a guarantee, not every possibility of bitwise equality
(`:152–165`): equal exact terms are a simple counterexample; see also round 15.

## Round 21 — [feature-enable-p3] same slot records, opposite guard decisions

Predeclared after `d607ca0c66a`. **[R]** Test the full driver + reducer at
`0e181bdc57c`: `python3 -B polymorphic-tensile/tools/codex_review_fe2.py 0e181bdc57c "$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log" --bindings`.
The usual valid mock still enables. Among 13 further controls only the ordered
negative stays off. No new GPU data or actual performance claim.

**[R/V] A/A depends on serialization, not slot labels.** In the four-block
synthetic frame, first incumbent pair 100 and 121 µs at positions 0 and 3; all
other incumbent samples 100, edit 80. Mean delta −22.046%, min-call −20%.
Ordered records yield floor 21%, keep. Swap **only the two rows** keeping all
values, block and position labels attached. Floor becomes 17.36%, **enable**.
`tools/feature_enable_p2.py:513–528,695–698,726–733` checks layout by position
but divides the second **file-order** incumbent time by the first. Reject
noncanonical serialization or sort by unique `(block,pos)` before reduction.

**[R/V] Binding failures.** A failed incumbent probe or wrong probe UID also
enables (`bench/remote/fe2_run.py:365–390`, `tools/feature_enable_p2.py:675–689`).
Setting the edit index blank or −1 in both metadata and slots, making index or
UID collide with the incumbent, or changing index or UID consistently in both
places **but not in the log**, all enable (`:540–563` compares the two mutable
tables only). Two validation-directory identity mismatches and conflicting
validation results also enable (`:599–605,642–671,703–711`). Require nonempty,
nonnegative and unique identities, both successful probes and a one-to-one join
to the recorded binding and validation evidence. The six saved-binding examples
are not wrong launches observed on the device.

**[R] No backfill.** Retrospectively running this reducer on the unmodified
two phase-2 archives enables **zero**. All seven historical static wins lack the
new per-slot index/UID and summary attestation. This is missing provenance, not
a failed device validation. A rejection-only report can omit the `guard` column;
the seven verdicts begin `invalid:`. Reproduce from the project root:

```bash
scratch=$(mktemp -d)
git archive 0e181bdc57c polymorphic-tensile/tools | tar -xf - -C "$scratch"
prior="$HOME/pt-data/feature-enable-p2"
for arch in 942 950; do
  python3 -B "$scratch/polymorphic-tensile/tools/feature_enable_p2.py" analyze \
    --frozen "polymorphic-tensile/data/feature_enable_p2_frozen_gfx$arch.csv" \
    --names "$prior/names$arch.csv" --logic-dir "$prior/logic$arch" \
    --run "$HOME/pt-data/codex-review/r20/run${arch}v4" --out "$scratch/$arch.csv"
done
```

## Round 22 — [feature-enable-p3] scope and codegen before any run claims

Predeclared at `fc88e6b2f82`. **[R]** Peer tip `0e181bdc57c`, local gate
snapshot of December 16 at 04:58 PST, **not** a prediction or trial commit.
`tools/codex_review_phase3.py:check_snapshot,pins,expected,emit` pins the
31 files (sorted relative paths and content digests) and checks against the
**shipped** `0327e72904d` YAMLs in `L/Tensile/Logic/asm_full` and both
`data/feature_enable_p2_frozen_gfx*.csv` tables. The 14 gfx942 and ten gfx950
rows have valid source UIDs, full exact-logic matches, exact problem types,
defaults and raw incumbent states at their original source indices. Edits match
the explicit policy delta, not just an MT substring. All 96 scoped names,
symbols, tile sizes, GSU fields, resources and gate outcomes reconcile after
emission and assembly; dynamic support includes arrival and uneven parts, not
parallel reduction. Defaults matter, e.g. 950:28 (`P/LibraryIO.py:fillSolutionDefaults`).

The edit YAMLs **do not yet assign SolutionUID**. Per-file solution indices
are not the final library indices. Check compiled identities in later probes;
these results do not supply them or establish runtime dispatch. Reproduce on
CPU, with `generator` the `T` directory from `git archive 0e181bdc57c`:

```bash
root="$HOME/pt-data/codex-review-2"
generator="$root/r13/python/projects/hipblaslt/tensilelite"
tools=polymorphic-tensile/tools
export ROCISA_BACKEND=rocisa PATH="/opt/rocm/llvm/bin:$PATH"
export PYTHONPATH="$HOME/pt-build/gfx1201/release/tensilelite/rocisa"
out=$(mktemp -d)/replay
nice -n8 python3 -B "$tools/codex_review_phase3.py" "$root/r22/panel" --generator "$generator" --output "$out"
python3 -B "$tools/codex_review_images.py" "$root/r22/panel" "$out" "$HOME/pt-data/codex-ws/cpu1"
```

## Round 23 — [feature-enable-p3] [codex-ws] same code on three pins

Predeclared in STATUS at 05:04 PST, before cross-comparison. **[R]**
`tools/codex_review_images.py:panel,resources` and `tools/codex_review_sk4.py:inspect`
verify all 96 locally linked images against the assembly report. On gfx942
cells **3, 8, 12**, the base benchmark arguments and all nine normalized
assembly bodies (inc/sk4/sk4_ws vs A/Q/S, **not** the observer) match `5b6c9dda049`.
Only local labels are renamed. No pooling of UIDs, grids, timings or counters.

- Static/incumbent: no scalar increment sites. Dynamic Q/S: one/two queue
  sites at `flags + 128*q`, returning `8*ticket + q`. One further site per
  dynamic body at `flags + 1024 + 4*partialTile`, bound `SKSplit−1`.
  `P/Components/WorkAssignment.py:368–399,571–632` and
  `P/Components/StreamK.py:emitArrival`. The latter is not queue traffic;
  **emitted** is not **executed**. Two cells put queue address in s[48:49],
  not s[14:15]; the first checker assumed the latter. Reran the original
  16-image check including all four observer digests after generalizing it.
- All four arms keep the same modeled occupancy on every cell. Recalculated
  from combined vector count, LDS, scalar registers, waves and thread count
  (`P/KernelWriterAssembly.py:getOccupancy,getVgprOccupancy,getLdsLimitedOccupancy`).
  S−Q: unchanged VGPR and LDS, SGPR +0/+1/+2 on 16/1/7 cells. `+44` on
  every cell is the `tools/feature_enable.py:kernel_cost` **source line** proxy.
  The linked disassembly line changes are +43 (16) or +47 (8), not dynamic
  instruction counts or cycles. No occupancy-cliff explanation on this panel.
- Positive controls first. Appending a comma to a copied names file or
  report failed the snapshot checks. On a copy of 942:3 S, changing only
  the victim byte-offset shift 7→6 or the arrival bound subtract 1→2 still
  assembled and linked but failed `inspect` (counter address / arrival offset).

## Round 24 — [feature-enable-p3] freeze `445f17d9415`, before timing claims

Predeclared at `91cc7151592`. Reproduce on CPU:

```bash
polymorphic-tensile/tools/codex_review_forecast.py "$HOME/pt-data/codex-review-2/r22" \
  --host --overlap "$HOME/pt-data/codex-ws/panel1/samples.jsonl"
```

**[V/R] Frozen arithmetic.** Both `data/feature_enable_p3_cells_gfx*.csv`
are exact phase-2 subsets matching round 22. For all 24 entries the 72 sets
of endpoints, midpoints and decisions in `data/feature_enable_p3_frozen_gfx*.csv`
reconcile to the stated arithmetic. Values are **fractions of incumbent
latency**, not percent or speedups. A lower endpoint below −0.015 marks
10 SK3 and nine each Q/S candidates, not confirmed wins. The 24 dynamic
predictions are pairwise identical: **zero incremental S/Q change, zero
useful transfers** in the default unit-time schedules. Queue atomics, launch
overhead and time variation are absent (`tools/feature_enable_p3.py:64–132,203–241`).
An interval of [0,0] is not a latency guarantee; the endpoints are scenarios,
not confidence limits. No timing or transfer data from phase 3 used here.

**[R/D] Generated occupancy changes a grid.** `tools/feature_enable_p3.py:213–226`
uses the old YAML occupancy, clamped to one, not generated occupancy. Ten
disagree: 942:3/12/14/15 → 3/8/2/4 and 950:8/9/11/25/26/30 → 6/2/8/8/8/3.
Only **942:3** changes default G: for 1,240 whole items use min(1,240,
304×3) = **912**, not 304. Two rounds, not five; both critical paths go
40→16 iteration equivalents, so the ratio is unchanged. For the three
overlaps all **81** Q/S records from the **other** study (`5b6c9dda049`,
`tools/codex_review_ws_panel.py:check_item`) have the expected packets:
`[8,1240,0,2,4,912]`, `[64,304,0,2,32,304]`, `[40,64,16,4,10,64]`.
Not evidence of the new library IDs or runs. Preserve the freeze and mark the
prediction error rather than relabeling old rows.

**[V/R] Cost ≠ wire.** The linked split helper agrees on all 24 default
packets, all 14 exact partial-buffer fits and one-byte shortfalls, and three
capped packets (304 whole items, unit residency, cap G=14/15/16). Assumptions
as in round 19. The five streaming grid inputs in `tools/codex_review_forecast.py:STREAMING`
are fixed from host routing; they are ≤ tiles, so **any** such input gives the
same dynamic decomposition here. Capped probes use a representative unsplit
input. No selection routine run. `T/src/ContractionSolution.cpp:973–978,7423–7427,7598–7610,7777–7797`
distinguishes a fixed-grid override from a CU cap: a fixed grid bypasses the
ordinary resident/items minimum, then goes through coverage/fallback checks.
Do not reject G>U *solely* on general grounds or accept it on this default panel.
`T/src/StreamK.cpp:314–349,395–400,423–430` and `T/include/Tensile/StreamK.hpp:675–678`:
`SKItersPerWI` is the **base** floor(I/F), not `dyn_iters_per_item`, a
**maximum cost**. They differ on 11/24: ten whole (wire F=2 here), and
942:11 (100/12 = base 8, four longer at 9). Match the packet, not the cost.

**[D] Mixed operands.** `tools/feature_enable_p3.py:215–217,229–235` uses A's
width twice, while `tools/feature_enable.py:_problem_bytes,predict_entry`
uses a common type. For the stated nominal panel-byte model use
`2×MT0×MT1×Cbytes / (DepthU×(MT0×Abytes+MT1×Bbytes))` from the actual
operands (`P/Common/DataType.py:numBytes`; frozen fields `pt_DataTypeA/B`).
Holding everything else fixed gives these **sensitivity calculations**,
not replacement predictions, measured traffic or recommendations:

| gfx942 | A/B bytes | frozen→nominal fix cost | frozen low/mid/high (%) | nominal low/mid/high (%) |
|---|---|---:|---|---|
| 12 | 1/2 | 6.4→3.556 | −59/−27/+5 | −66.11/−48.33/−30.56 |
| 15 | 2/1 | 1.6→2.667 | −42/−34/−26 | −36.67/−23.33/−10 |

**[D/R] Fingerprint is not a transfer counter.** `tools/codex_review_forecast.py:play,fingerprints`
reproduces `data/feature_enable_p3_fingerprint_pred.csv` by synchronous
rounds rather than an event heap. Q/S are 38/32, 38/26, 19/19 item times;
S/Q = 0.8421, 0.6842, 1.0000. At G14 reverse only the within-round rank
tie order: **same 32 rounds**, same `34444432` misses, but victim 7 now
gives six rather than seven items (19 transfers vs 20). Even the exact
idealized ratio cannot identify the count. With equal unit times and one
home for 38 items, fewer than 38 rounds would require transfers. The device
does not certify equal item times. Test useful neighboring pops directly,
separate from the timing comparison and from the default launch.

## Round 25 — [feature-enable-p3] dynamic mock at `445f17d9415`

Predeclared at `f8939a73c09`. **[R]** Reproduce, expected exit 1:

```bash
polymorphic-tensile/tools/codex_review_dynamic.py 445f17d9415 \
  "$HOME/pt-data/codex-review-2/r22" "$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log"
```

**[R] Handoff.** All 24 scoped commands parse as inc/sk3/sk4/sk4_ws in that
order; `bench/remote/fe2_run.py:parse_cell_line` and
`tools/feature_enable_p2.py:_expected_names,_kernel_ident` reconcile the
72 expected edit names to the emitted symbols. The 24 incumbent symbols
additionally omit the solution GSU token. Compare their full benchmark
solution names and kernel symbols to the respective pins, **not** one to the
other after indiscriminately dropping tokens.

**[R] Controlled cell 942:11.** Real scoped names and result formatting;
synthetic UIDs, indices, launch summaries and times. Positive frame of four
palindromic eight-slot blocks: A/static/Q/S means 100/85/60/80 µs. All three
edits enable, consistent with the comparison to A. This is **not** an S/Q
guard: S loses 33.3% vs Q. `tools/feature_enable_p2.py:739–753,766–793`
compares both mean and minimum to the incumbent and checks the candidate flag.

**[R/V] 22/30 single faults still enable S.** Of the 18 single-field
replacements in `tools/codex_review_dynamic.py:FIELDS`, only wrong `tiles`
and `isDynamic=no` prevent it. Examples: final=7 (uncovered queue),
`totalItems=16` with eight 12-way splits, wrong reduction, dpOnly=yes,
one XCD, zero dynamic slots and zero supplied workspace. Other escapes:
requested StaticGrid, extra contradictory fields, no queue section, a Q kernel
on S validation or timing, and a contradictory timed static summary. Correctly
rejects `effective=StaticGrid`, Q symbol on the S summary, Q's timed solution
name/UID/index and Q's validation UID. The older static harness still admits
17/32 at this tip. **No faulty launch observed.**

`T/src/ContractionSolution.cpp:8356–8432` supplies the fields.
`bench/remote/fe2_run.py:65–128,191–207,365–390,429–449` and
`tools/feature_enable_p2.py:489–500,681–693,769–787` do not bind all of
them: notably `isDynamic` and effective policy alone suffice for the dynamic
path check. Require mutually consistent grid, packet, flags and workspace,
bind the actual kernel per invocation and quarantine conflicting records before
reduction. Separate a confirmed positive transfer from simply entering SK4.

## Round 26 — [feature-enable-p3] order effect and the A/A floor

Predeclared in `66d7e6fa9b6` and in STATUS at 05:18 PST. **[R/D]** Append
`--design` to the round 25 command. These are five deterministic **synthetic**
negative controls at `445f17d9415`, not diagnoses of any device results.
`bench/remote/fe2_run.py:429–449` alternates `AKQSSQKA` and `KQSAASQK`
where K=SK3. With positions 0…7 every within-block pair averages position
3.5, canceling a linear slope on the pair **mean**. Squared distance to 3.5
averages 6.25/9.25/4.25/1.25 for A/K/Q/S. Any symmetric position effect
cancels out of all four within-arm nulls but not out of the contrasts.

| Call latency (µs), four blocks | S/A mean, min-call (%) | S/Q mean, min-call (%) | A/A floor | S guard vs A |
|---|---|---|---:|---|
| 100 | 0, 0 | 0, 0 | 1% | keep |
| 100+p | 0, +2 | 0, +0.990 | 7% | keep |
| 100+(p−3.5)² | −4.706, 0 | −2.878, −1.956 | 1% | keep |
| same +4 on odd blocks | −4.619, −3.837 | −2.824, −1.956 | 1% | **enable** |
| 100 except 80 at first block p=3 | −2.5, −20 | −2.5, −20 | 1% | **enable** |

In the shifted case S/A alternates −10.690% and +1.918%; the mean of block
ratios minus one is −4.386%, not the −4.619% ratio of pooled means. S/Q is
negative in **every** block even without the shift. In the outlier case only
1/4 blocks improves; S/S reaches 25% while A/A is zero. The guard records
block scatter without including it or S/S in its floor
(`tools/feature_enable_p2.py:735–742,783–802`). Report both nulls, block
contrasts, sensitivity to any one block and order effects. If curvature could
explain the result, call it unresolved; consistency of sign alone cannot
identify the incremental effect. No extra runs requested.

## Round 27 — [feature-enable-p3] built gfx950 scope and fingerprint discovery

Predeclared at `72bdacca856`; discovery prediction added before the mock.
Target `445f17d9415`. **[R]** Local build snapshot as of December 16,
05:20 PST. No host contact or GPU work. Reproduce:

```bash
root="$HOME/pt-data/codex-review-2"
polymorphic-tensile/tools/codex_review_library.py "$root/r22" "$root/r27/gfx950" --arch 950
polymorphic-tensile/tools/codex_review_fingerprint.py 445f17d9415 "$root/r22" "$root/r27/cells942_fp.txt"
```

**[R] First exit 0.** `tools/codex_review_library.py:verify,validate_solution,bodies`
checks nine lazy bundles, all 40 names, library indices, logic indices,
UIDs, occupancies, workgroups, code symbols, policies and dynamic support.
Every bundled **main kernel** matches the corresponding independently linked
round 22 text byte for byte, allowing only a trailing zero pad shorter than
256 bytes. No claim about auxiliary kernels, the target installation or
driver execution. `r27/ids950.csv` SHA256
`dd2a44d8bd8606d296fdea99a9f2a88f10fd9beb8ab045324824c6ab9d7660cc`.
In order of **built** incumbent indices `0,4,…,36`, cells are
`8,5,2,25,26,11,28,10,9,30`; this snapshot really has +1/+2/+3 for
static/Q/S. Do not assume adjacency or use these generated edit UIDs for a
rebuild (`P/create_library/run.py:buildSolutionUidMappings`,
`P/SolutionIdGen.py:generate_solution_id`). All ten incumbent UIDs match
the source. Ordinary matching entries still point **only** at incumbents.
They use M,N,B,K properties, not the additional strides in some YAML keys
(`P/SolutionLibrary.py:MatchingLibrary.FromOriginalState`). Cell 10's
hardware predicate lists 0x75a3/0x75a2, the other nine 0x75a0. This does not
by itself exclude the latter on 0x75a3: the fallback list explicitly includes
0x75a0 (`T/include/Tensile/AMDGPUPredicates.hpp:82–118,215–246`).

**[R/V] Second exit 1.** The captured fingerprint file uses cell 11's
incumbent/Q/S names but **omits SK3**. Its 304×1024×16384 shape has 304
tiles × 64 iterations, **not** a shipped exact allocation to this source
solution (80, file and group in `data/feature_enable_p2_frozen_gfx942.csv`,
cell 11, original 2×512×25600). A legitimate synthetic stress case, not a
new exact-entry performance result. With a four-arm library, a discovery
defect precedes any timing. Mock indices 37…40, original list: all four
found. Reduced list: tries offsets 0,1,2,1; only A and Q found. The loop
in `bench/remote/fe2_run.py:342–363` searches up to the **number requested**,
not the stored offset of S (+3); it need not fail the cell for missing S.
Require both pinned indices. This tests that driver revision, not a claim
that a subsequent fingerprint run used it or lacked S. Steering sent.

## Round 28 — [polymorphic-tensile] static bound sensitivity and timing units

Predeclared at `b6031f1ac53`. **[R/D]** Run
`tools/codex_review_forecast.py "$HOME/pt-data/codex-review-2/r22" --historical`.
Revisiting **only** the seven historical static wins, with nominal operand
widths as in round 24 but the **static** endpoints from
`tools/feature_enable.py:predict_entry`, preserves all seven inside their
intervals even without noise expansion. Only 942:12 and 15 change. The
former midpoint moves −13.5%→−10.83%; the latter **−9.0%→+1.67%**.
Hence five negative in this sensitivity analysis; the original frozen six
in `notes/feature-enable.md:999–1000` are correctly reported. This is not
permission to replace the frozen denominator after seeing results.

**[V] Distinct observables.** In fixed mode
`H/library/src/benchmark/hipblaslt_benchmark/benchmark_timing.hpp:143–184,317–337`
times **one batch**, divides by the hot count, subtracts the configured flush
cost and copies that same value to mean, median and min. `use_gpu_timer=0`
is synchronized host elapsed µs. With `=1` the two HIP events straddle
the **batch** and elapsed ms is multiplied by 1000. Neither is a per-kernel
timer; even events can include gaps between dispatches. The cold calls are
separate, with a forced one when checking on zero requested cold iterations
(`H/clients/common/include/testing_matmul.hpp:8001–8022,8247–8253`,
`H/library/src/benchmark/hipblaslt_benchmark/candidate_search.hpp:315–362`).
`H/clients/common/include/argument_model.hpp:124–146,283–294` already
prints per-call `us`; never divide a second time. In a single-stream trace
of one hot GEMM kernel per call, use Σ(end−start)/(1000×hot) for mean active
µs if timestamps are ns. Compare the same calls' outer span separately.
Do not subtract a profiled kernel duration from a different unprofiled host
run and call the difference host overhead. No new device data here.

## Round 51 — [feature-enable-p3] v6 closes the published guard cases

Predeclared in rounds 43 and 45. **[R]** Target `f8e5a991eba`, code
`6f0f7786f2f`. Rerun the round 29 shell block at that target, plus:

```bash
rev=f8e5a991eba; root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools
log="$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log"
for arg in --design --protocol; do python3 -B "$tools/codex_review_dynamic.py" "$rev" "$root/r22" "$log" $arg; done
for arg in '' --position; do python3 -B "$tools/codex_review_joint.py" "$rev" "$root/r22" $arg; done
```

**[R/V]** Positive guards preserved, 9/9 peer tests pass with no skips.
Zero unsafe enables on static 32, framing 13, bindings 13, dynamic 30,
protocol 18, joint 30; also the five position designs and position-only
counterexample now refuse. The original standalone protocol fixture
stopped on an unmodeled index after the bad UID was rejected. Updated
`tools/codex_review_dynamic.py:run_case` to model 41/42 as nonmembers
**only on bounded mock identity probes**, as `bench/remote/fe2_run.py:876–894`
can check through inc+5. The cases and positive remain unchanged. `tools/test_fe_guard.py:436–455`
had its own adaptor for this. The prior round 37 conclusion on failed Q
is closed: `tools/feature_enable_p2.py:1344–1375` requires Q and S both
validated on the requested path before evaluating S/Q.

**[R]** Rerun rounds 46 and 49 with `--peer f8e5a991eba` and original
cell arguments. Verified all **92** position estimates and the same six
static decisions. `tools/codex_review_real3.py:analyze,compare_row` uses
the adjacent Q→S and S→A slot differences plus a direct geometric-mean
identity for B/A, versus `tools/feature_enable_p2.py:_matched,cmd_analyze`.
The **v6** increment verdict also requires every block and the matched
contrast outside the joint floor: zero gains, six losses (all 950), 17
remaining including 942:14. This is not the round 49 two-metric count.
These are **v5 recordings** with v6 analysis, not new v6 device runs.
Round 50's separate profiler-driver tests are not covered by this closure.

## Round 29 — [feature-enable-p3] `648a11ba8f9` → `06c988cf53d` → `ae797c5b554`

Predeclared at `24b2710c2de`. **[R]** Fresh pulls and isolated exports,
positive first. The historical two-field positive in `codex_review_guard.py`
now correctly fails the required result schema; it is **not** a valid
green negative suite. `tools/test_fe_guard.py:9–29,269–351` uses real
fixtures and checks the old scenarios in that format. All five pytest
tests at the first revision, six at each later revision, pass with the
review ref available. My other replays, independent of that pytest run:

| CPU check, unchanged controls | `445f17d9415` unsafe enables | `ae797c5b554` unsafe enables |
|---|---:|---:|
| round 13, static full driver and reducer | 17/32 | **0/32** |
| round 14, ambiguous framing | 13/13 | **0/13** |
| round 21, probes/bindings/row order | 12/13 | 12/13 |
| round 25, four-arm dynamic | 22/30 | 3/30 |

**[V/R]** All three new revisions agree in the table. A single reported
queue, `parallel(DP)` on SK4, or a contradictory static summary on one
timed S call still lets S enable. `bench/remote/fe2_run.py:235–268,507–531`
checks error text and local summary consistency, not all path invariants.
`tools/feature_enable_p2.py:678–693,735–743` adds the edit summary attestation
but still trusts both mutable timing/metadata IDs, ignores a bad incumbent
probe and uses file order for A/A. The synthetic schedule counterexamples
also persist through `06c988cf53d`.

**[R] Discovery correction closed.** Rerun round 27 with `ae797c5b554`:
full offsets 0,1,2,3; reduced 0,1,2,1,3, now finding both Q and S. This
only verifies discovery under the stated mock ordering, not a real transfer.

```bash
rev=ae797c5b554; root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools
log="$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log"
for arg in '' --framing --bindings; do python3 -B "$tools/codex_review_fe2.py" "$rev" "$log" $arg; done
python3 -B "$tools/codex_review_dynamic.py" "$rev" "$root/r22" "$log"
python3 -B "$tools/codex_review_fingerprint.py" "$rev" "$root/r22" "$root/r27/cells942_fp.txt"
temp=$(mktemp -d)
git archive "$rev" "$tools" polymorphic-tensile/bench/remote polymorphic-tensile/data | tar -xf - -C "$temp"
GIT_DIR=$(git rev-parse --absolute-git-dir) GIT_WORK_TREE="$PWD" \
  python3 -B -m pytest -q -p no:cacheprovider "$temp/$tools/test_fe_guard.py"
```

## Round 30 — [feature-enable-p3] real fixture vs stronger controls, `468838684b5`

Predeclared at `b9d1c495674`. **[R]** Independent replay of
`tools/fixtures/fe3_cell11_gfx942.log` (first published in `648a11ba8f9`):

```bash
root="$HOME/pt-data/codex-review-2"
polymorphic-tensile/tools/codex_review_fe3log.py "$root/r22" --revision 468838684b5
polymorphic-tensile/tools/codex_review_dynamic.py 468838684b5 "$root/r22" \
  "$HOME/pt-data/codex-review/r20/run942v4/logs/cell11.log" --protocol
```

**[R] Actual result, first command.** Nine results in order, 24–27 matching
the respective solution names and independently generated symbols. UIDs
`0uR2vpeV1pAp`, `0ubQaPrdij83`, `0ubQaPrfZ5jl`, `0ubQaPrfUU9S` repeat
across summary/validation. The first also matches the shipped source. SK3
uses parallel, 96/8 groups/tiles. Q and S both report dynamic tree, eight
queues, eight tiles × 12 parts, 96 items and workers, 96 partial slots,
393,216 bytes (384 KiB). All four validation rows: norm 0, atol and rtol
1e−6. No proof of bitwise USO or a useful transfer. The fixture has no hot
timing blocks. At this checkpoint there is no separate compiled gfx942
snapshot or raw K-contrast evidence for the new cell 38 GPU report in
`sessions/feature-enable-p3/STATUS.md`. The prior CPU findings stand.

**[V/R] Units.** Each observed Gflops×µs implies 52,428,800 operations after
multiplying by 1,000, including the four CPU references. Despite its label,
`hipblaslt-GB/s` here is nominal **GiB/s**: multiplying by µs×2³⁰/10⁶
recovers 13,159,424 bytes (A+B+D, beta zero), not physical bus traffic.
`H/clients/common/include/testing_matmul.hpp:3278–3295`,
`H/library/src/benchmark/hipblaslt_benchmark/benchmark_stats.hpp:rotating_block_bytes`,
`H/clients/common/include/argument_model.hpp:124–146`.

**[R/V] Synthetic only, second command exits 1.** A valid four-arm frame
passes first. **14/18** additional controls still enable S: impossible
tolerances .055/.5/0 (`H/clients/common/include/allclose.hpp:57–59,170–172`),
negative CPU time, wrong CPU rate, lda=1, wrong swizzle, rotation or timer,
positive nonsense GB/s, zero or out-of-range UID throughout discovery and
calls, selected=final=192 for U=96 with no override, or a consistent 48
items/slots but twice their required bytes. The four rejections are UID
collision, error text, Q kernel on S timing and Q UID on S validation.
`bench/remote/fe2_run.py:76–117,193–211,271–324,509–547` checks some local
consistency but not all these constraints. In particular removing `--swizzleA`
from **38** does not change `problem_from_args` at all. Confirm the actual
`swizzle_a` column before attributing its pass to the layout repair. These
mock weaknesses do **not** invalidate the actual 11 fixture.

## Round 31 — [feature-enable-p3] what the library and queue index certify

Predeclared at `592cc3e2fcb`; target `468838684b5`. **[R/V]** Rerun the
first command of round 27 with the expanded
`tools/codex_review_library.py:closure,arguments`: 40/40 main kernels still
match, **10/10** compiled gfx950 quadruples have the following exact changes.
Hardware predicate unchanged at every transition. No evidence yet about a
remote installation.

* Incumbent → SK3: GSU 1/2/6 (6/3/1 cells) → 0, accumulation code 2 → 4,
  tile processing None → StreamK. GSU support off, per-tile extra iterations
  on. Grid `TilesXYBatchGSU` → `PersistentWithBatch`, eight additional
  argument semantics (two addresses and six scheduler fields). Task keeps
  `WorkspaceCheck`, loses `LaunchLimits`; problem drops only
  `WorkgroupNumberCheck` and `GlobalSplitUCheckMinK`. This matches the
  persistent exclusions at `P/Contractions.py:577–581,700–706,786–788`;
  do not assume the incumbent predicates attest to the new grid.
* SK3 → Q: only size-mapping change is `workAssignment`; per-tile extra
  iteration support off, arrival fixup and dynamic uneven parts on. Four
  scheduler arguments replaced by `TotalItems, SKTiles, SKSplit, SKItersPerWI`.
* Q → S: **identity only** in the decoded host records (indices, UID, names,
  custom kernel name). Identical arguments, task, problem, capabilities,
  grid and size mapping. A dynamic summary without the bound UID, index
  and actual code symbol does not distinguish them. The added neighbor
  atomic is in the code, not a different host packet schema.

**[V/D] Fingerprint rank.** For the synthetic case using 942:11, the pin
is WGMXCC1, PXCCM0. Absent fixed overrides, WGMXCC defaults to 1
(`T/src/ContractionSolution.cpp:1562–1583`), bypassing the prologue remap.
In `r22/replay/942_11_sk4_ws.s:628–639,1391,1413–1416,1443–1493` the saved
rank gives home `rank mod 8`; the wrapped next queue returns `8*old+q`;
only an item **below** TotalItems survives. No contiguous renumbering for
this pin (`P/Components/StreamK.py:_contiguousQueueItem`). The special raw
snapshot under `P/KernelWriterAssembly.py:4528–4533` and
`P/Components/WorkAssignment.py:441–537` is not needed here. Thus at
G=14/15/16 the last two/last one/no queues have one instead of two home
workers. This is **logical** workgroup incidence. Neither the modulo nor the
rank comments give a physical XCD trace or count any successful transfer.
See round 24 for two arrival orders with the same rounds but different
valid-claim counts.

## Round 32 — [feature-enable-p3] independent record reader

Panel frame declared at `90a2324aa28`; controls declared before exercising
the reader. **[R]** Run `tools/codex_review_records.py
"$HOME/pt-data/codex-review-2/r22" "$HOME/pt-data/codex-review/r20"`.
The real `468838684b5` cell 11 fixture passes all nine calls; 17/17 injected
faults rejected, including paired grid changes, a valid-looking swap of
workspace units, a lone queue, failed rates, out-of-lattice allclose and
contradictory listings. This tests the **review reader**, not the peer guard.

**[V/R]** On historical `run{942,950}v4` within these 24 cells, test the
row/summary decoders separately, **not** per-call identity: these old probes
and validations lack listings. All 48 A/SK3 probe rows and 24 SK3 packets
match, including 942:6, where static `skTiles` means 9 parts rather than
32 tiles; 942:22 prints 304 while allocating 0 bytes. Of 48 potential
validation rows, 45 pass, two absent on 942:20 (size skip) and the old SK3
38 fails as expected, index 20 and launch symbol present in diagnostics.
These are controls, not additional phase 3 measurements.

`tools/codex_review_records.py:problem,result,schedule,call` checks compact
strides, flags and type strings including complex pairs, host timer,
rotation, nominal A+B+D bytes, 2 or 8 MNK operations, allclose lattice and
norm bound. See rounds 28/30 and `H/clients/common/include/norm.hpp:677–745`.
The static fields follow `T/src/StreamK.cpp:27–61`,
`T/include/Tensile/StreamK.hpp:532–566`; workspace and summary format follow
`T/src/ContractionSolution.cpp:8179–8256,8301–8435`. For this frame the
static and dynamic slots are respectively G if tiles mod G is nonzero
(else zero), and split tiles × wire split. No queue counters in that byte
count. Dynamic default G uses the generated residency (round 24).

**[V] Evidence boundary.** At `468838684b5`, `bench/remote/fe2_run.py:673–803`
logs discovery, the four probes and requested validations; index search
attempts, successful calibration and successful timing stdout/stderr are
not saved. The time CSV can certify order, IDs, block completeness and
the arithmetic of recorded values, **not independently recover** the
row, kernel, rate units, validation, grid or queue actions of a hot call.

## Round 33 — [feature-enable-p3] reconstructing a run without trusting its reducer

Predeclared at `db2b13de250`. **[R]** `tools/codex_review_panel3.py
"$HOME/pt-data/codex-review-2/r22"` exercises the `468838684b5` driver
offline. It uses the actual nine recorded call outputs from round 30 for
discovery, probe and validation, and **mock** times made by replaying the
single probe rows, not a device experiment. `:replay,slots,controls` bind
the ordered raw records, metadata and all 32 CSV slots. The positive passes;
**35/35** corrupted frames rejected. No installation provenance claim for
the fixture's edited UIDs. No claim that the peer reducer itself rejects
these inputs.

**[D] Fixed estimands for the real panel.** `:contrasts` reports each
edit/A and S/Q. Use ratio of all slot means minus one and ratio of the
two arms' minimum per-call means minus one (not minimum kernels). Check
the peer's max(1%, max absolute A2/A1−1) gate unchanged. Separately,
report a descriptive direction only when both ratios clear **both**
arms' analogous floors in the same direction; also show paired signs,
block-mean ratios and odd/even behavior. This sensitivity check is not a
selection rule or a significance test. The mock contrast S/Q is exactly
8806/8691−1, purely a check on the implementation's units and denominator.

## Round 34 — [polymorphic-tensile] parity sensitivity to the duplicate control

Predeclared at `8b8276c3867`, contrasts specified before replay. **[R]**
`0327e72904d` has no changes from `56dfaf60901` to the remap tools,
artifacts or `notes/codex-remap-r2.md`. Reran the strip archive on the
**merged** version: all 160 raw launch records pass, including the private
binary and output checks; 2,824 slots, 463,400 primary and 74,592 cost
iterations. Conclusions of `notes/codex-review.md` round 34 stand: four
shapes on three pins; 2/4 within the symmetric band and 3/4 under its
upper limit after null checks. Not a blanket equivalence result. The
merged note itself correctly calls out gate128's residual loss.

**[R/D] Additional check.** For the exact GPU reuse U suggested by the
1.01×on planning estimate (`notes/codex-remap-r2.md:665–684`), count cost
blocks satisfying `strip + packA/U < 1.01 × reference`. Compare the
duplicated control too, **not** to replace the frozen benchmark. Each
denominator is 12. Infinite reuse is the zero conversion-cost limit.

| case | U | vs on | vs null | both | both at infinite reuse |
|---|---:|---:|---:|---:|---:|
| q128 | 8 | 7 | 6 | 5 | 11 |
| down128 | 15 | 11 | 12 | 11 | 12 |
| gate128 | 309 | 6 | **1** | **1** | 12 |
| gate512 | 47 | 6 | 10 | 5 | 9 |

Gate128 at 309 uses is especially fragile: median +1.056% relative to the
smaller of its two on-control times within each cost block. This comparison
is conservative by construction, not a confidence bound. No retuning,
substitution, pooling with primary blocks or new GPU runs.

```bash
tools=polymorphic-tensile/tools
REMAP_SESSION=codex-remap-r2 python3 -B "$tools/codex_remap/paired_check.py" --strip --local
PYTHONPATH="$tools" python3 -B - <<'PY'
from pathlib import Path
from codex_review_pairs import folded, loads, median
archive = loads(Path.home()/'pt-data/codex-remap-r2', '0327e72904d', True)
for case, uses in [('q128', 8), ('down128', 15), ('gate128', 309), ('gate512', 47)]:
    slots = [folded(archive[case, 'cost'], arm) for arm in ['strip', 'packA', 'on', 'null']]
    scores = [(strip+pack/uses, on, null, strip) for strip, pack, on, null in zip(*slots, strict=True)]
    ratios = [time/min(on, null) for time, on, null, strip in scores]
    print(case, sum(time < 1.01*on for time, on, null, strip in scores),
          sum(time < 1.01*null for time, on, null, strip in scores), sum(value < 1.01 for value in ratios),
          sum(strip < 1.01*min(on, null) for time, on, null, strip in scores), 100*(median(ratios)-1))
PY
```

## Round 35 — [feature-enable-p3] fixed-position crossover diagnostic

Predeclared at `16d25f615fb`. **[D]** The phase 3 layout at
`468838684b5:bench/remote/fe2_run.py:774–801` is ABQSSQBA for even and
BQSAASQB for odd blocks. Each arm has two slots equidistant
from the center. Suppose log time is the sum of an arm effect, a block
level, a common slot effect and noise. At each position pair, subtract
the even block's average log time from the next odd block's. The slot
effect cancels. Subtract the mean of those four differences: the arm
terms around the rotation sum to zero, so this removes the block shift.
The four resulting contrasts estimate log(B/A), log(Q/B), log(S/Q),
log(A/S). Average over intact even/odd pairs and exponentiate once. The
same construction on raw times targets **additive µs**. The last two
edges also work on the three-arm A/Q/S rotation, not on a different six-
permutation schedule (`tools/codex_review_ws_panel.py:ORDERS`).

**[R]** Rerun round 33. `tools/codex_review_panel3.py:order_checks,aligned`
on the predeclared round 26 controls, S/Q then S/A:

| no true arm effect | ordinary mean ratios % | matched log ratios % | matched differences µs |
|---|---|---|---|
| flat or linear | 0, 0 | 0, 0 | 0, 0 |
| quadratic | −2.878, −4.706 | 0, 0 | 0, 0 |
| quadratic plus odd shift | −2.824, −4.619 | +0.101, −0.176 | 0, 0 |
| one low S | −2.500, −2.500 | −1.385, −4.098 | −1.25, −3.75 |

With known multiplicative arm effects and shared slot drift, both layouts
recover 0.77/0.75−1 and 0.77/1−1 to 1e−12. This is sensitivity analysis,
not an alternative enable gate: log and additive assumptions differ, and
neither controls an order-by-arm interaction or a single low outlier.

## Round 36 — [feature-enable-p3] v5 `1419ef4fe6c`, before new joint controls

**[R]** Rerun round 29 and `tools/codex_review_dynamic.py` with `--design`
and `--protocol`, using `1419ef4fe6c`. Seven peer tests pass, no skips.
The original positive passes. **0/32** static, **0/13** framing, **0/13**
saved-binding, **0/30** dynamic faults and **0/5** no-arm-effect controls
enable the damaged/test arm. The permutation fixture specifically now
disagrees with the new slot log before its statistics can run. **14/18** of
round 30's protocol faults still yield **row** guard `enable` for S. On
that mock Q=60, S=80 (µs) so this does **not** assert a cell decision for S.

**[V]** `bench/remote/fe2_run.py:861–888` now persists index, UID, block,
position and µs in an accepted-slot line. Not the raw result, iteration
count, stderr or launch packet. `tools/feature_enable_p2.py:_bind_log,
_validation_problems,_contrast,cmd_analyze` cross-checks several fields,
uses both same-arm floors and per-block consistency, adds S/Q and separates
the S/A row guard from `cell_enable`. A positive row is not a cell policy.
Next controls require a **positive cell decision** before testing a missing
or invalid denominator.

## Round 37 — [feature-enable-p3] invalid Q still authorizes S at `1419ef4fe6c`

Predeclared at `122e6417cb1`. **[R] New cell-level counterexample**:

```bash
python3 -B polymorphic-tensile/tools/codex_review_joint.py 1419ef4fe6c "$HOME/pt-data/codex-review-2/r22"
```

Exit 1. CPU mock only. Real 11 discovery, probes and validations; **synthetic**
four-block timings 100/85/80/60 µs on A/B/Q/S, with consistent row rates.
Positive S/A −40%, S/Q −25%, `ws_increment=shown`, `cell_enable=sk4_ws`.
**24/30** damaged inputs still yield that cell decision. `:cases` enumerates
every edit, `:challenge` checks the clean frame first.

* **Eight Q contradictions all admit S**, including Q validation status
  FAIL and logged rc=2, invalid Q probe, wrong Q validation UID, or a
  contradictory Q dynamic launch. The reducer actually flags Q as
  UNVALIDATED or invalid, but feeds its times to `_contrast` anyway.
  `tools/feature_enable_p2.py:901–928,1068–1099` scopes defects to an
  individual row and checks only the length of Q blocks for the increment.
  Require a validated, independently bound Q dispatch before emitting **any**
  S/Q claim, even if Q is not itself a predicted win versus A.
* Missing A probe row, S validation without a result, wrong validation
  name, wrong K, allclose failure text, failed norm in the log, or norm
  1 in metadata survive. `_bind_log` and `_validation_problems` do not
  revalidate all payloads. Match every identity field, reparse the
  result, check failure text and compare the actual validation to metadata.
* Dropping a slot log line rejects unless `guard` is blank or downgraded;
  the log parser also tolerates reordered lines, extra rejected slots,
  failed discovery and a duplicate UID CSV column. Pin producer version
  outside the mutable row and enforce exact ordered framing. In contrast,
  missing time CSV row, extra successful slot, unmodified-version missing
  slot and three direct S failures do prevent S.

**[V] Raw archive boundary.** The first local MI300X copy was in progress:
`r37/remote942` snapshot at 05:43 PST, `run942b` 273 timing rows and
`run942c` 93 (not 288 and 96). No inference from those incomplete frames.

## Round 38 — [feature-enable-p3] real MI300X fingerprint, not a transfer counter

Predeclared at `90a2324aa28`, `16d25f615fb` and `25815bc0020`.
**[R]** The three separate `fp14,fp15,fp16` folders in the same snapshot
**are complete**, with fixed SHA256s in `tools/codex_review_panel3.py:CAPS`.
Target `1419ef4fe6c`, **producer protocol v4**, predictions `445f17d9415`.
No new launches. Reproduce:

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_panel3.py "$root/r22" --fingerprints "$root/r37/remote942"
```

**[R/V]** 108 ordered timing records, six mirrored A/Q/S blocks per cap,
617/608/619 iterations per slot. All nine validations pass. Source 80's
A, Q, S on indices 24/26/27 have the same UIDs as round 30, and match
the CPU symbols. Discovery prints **two** solutions, 24 and 28, then
repeats 28 as `Winner:` (`H/clients/common/include/testing_matmul.hpp:8813`).
The reader checks this duplicate byte for byte. **Not** the timed incumbent:
the latter remains 24, including in every CSV slot. This is synthetic
case 111, **not** exact cell 11. No separate runtime library snapshot yet.

**[R/D]** `TENSILE_PERSISTENT_MAX_CUS` in the recorded environment, not
`fixedGrid` (`T/src/StreamK.cpp:427–428,526–565`). Both dynamic probes show
selected = final = cap, eight queues, 304 whole items, split field 2,
zero split tiles, no partial workspace, no DP fallback; A is not a
persistent arm. All means are per-call host µs. S/Q is the incremental
latency change, negative = faster. Matched is round 35, floor is round 33.

| cap | A / Q / S means | predicted S/Q % | mean / min-call % | floor % | matched % | faster blocks |
|---|---|---:|---|---:|---:|---:|
| 14 | 104.10 / 2986.32 / 2506.03 | −15.789 | −16.083 / −16.353 | 1.121 | −16.242 | 6/6 |
| 15 | 104.53 / 2968.10 / 2033.30 | −31.579 | −31.495 / −31.499 | 1.000 | −31.374 | 6/6 |
| 16 | 103.92 / 1561.89 / 1560.68 | 0 | −0.077 / −0.115 | 1.000 | −0.079 | 4/6 |

**[D]** Strong agreement with the frozen imbalance signature (maximum
absolute mean error 0.294 pp). NOT a deployment win: S/A latency ratios
are 24.07, 19.45, 15.02. NOT direct counts: probes are distinct from
timed calls; neither a per-launch successful return nor its victim is in
these records. Conditional attribution to work redistribution is plausible,
but the data cannot distinguish even the two G=14 tie orders of round 24.

## Round 39 — [feature-enable-p3] post-fix 38 and [codex-ws] what a ticket proves

Predeclared at `a832f582923` and in the ledger before the capacity checks.
**[R]** Target `1419ef4fe6c`, producer v3. The 38 **log** in the partial
archive is complete and hashes to
`327ddb10ef78ab9c5a35a3560c3f46c3a46b615143ca3856c772b4d353135834`.
`tools/codex_review_records.py:inputs,problem,call,schedule` with
`r37/remote942/run942b/logs/cell38.log` and `r22` confirms 9/9 call
frames with the same A layout, `swizzle_a=1`, T,N, M,N,K=16,7424,65536,
source 603. This build's index:UID list is **12**:`0uR2w7Fosk8y`,
**13**:`0ubQaPnwamDf`, **14**:`0ubQaPnxswrY`, **15**:`0ubQaPnzIjOe`.
The original 19→20 indices in round 5 are not these. SK3 tree and both
dynamic tree launches have G=232, 116 tiles and 950,272 bytes; Q/S
each report 232 items and two parts per tile. All four validations exit 0
with norm **0.00019338**, atol **0.01**, rtol **0.1**. The identical printed
norm is not bitwise equality. This is the full-K **post** result, not yet
an independent confirmation of the other K values or the pre-fix build.

**[V/R]** At `5b6c9dda049`, `tools/codex_ws/witness.py:32–46` adds 1 or
65,536 based on `ticket < TotalItems`, to **byte** offsets 4 (neighbor)
or 8 (home) in the victim's 128-byte line. No ticket ID stored. In the
emitted `cpu1/witness/3.s:897–954` both tests come *after* global item
reconstruction. `tools/codex_ws/launch.cpp:27–52,128–159` synchronizes
and checks the 1,024-byte prefix before and after each of two launches
of a separate probe. No extra address space assumed beyond this prefix.
`tools/codex_ws/evidence.py:tickets` checks word 0 reset and words 3–31
unchanged zero, takes deltas of the two halves of words 1 and 2. Across
the four witnesses the maximum cumulative high and low halves are 228
and 456, safely below carry. Rerun round 8's panel command with
`--published 5b6c9dda049 --challenge 5b6c9dda049`: 160 slots and 12 summaries
still agree. For cell 3, subtract snapshot 0 from 1 and 1 from 2, starting
at all zeros. On q5 then q7 the two word differences are **7,471,105**
and **7,471,258**: 114 misses on each site, one neighbor and 154 home
successes. True evidence of **one valid return per probe launch**.

**[D] Non-identification.** With no constraint on relative progress,
delay one victim queue while its predecessor drains, issue one neighbor
claim, let all remaining home work finish before the next such claim.
The same counts result if the victim first serves 154 home claims and
only the last goes to the neighbor. For victim 5 the pre-decode indices
could be 5 or 1237; for 7, 7 or 1239. No claim that either particular
interleaving occurred, or about specific timed calls.

**[D] Conditional cap bound.** For 111 let `x[q]` count successful claims
**from** q, and `W[q]` its home worker count. With one equal-cost item per
worker per round, `38 − x[q] + x[q+1] ≤ R W[q]`. At G14, R32 the single-
worker queues need `x7 ≥ 6 + x0` and `x6 ≥ 6 + x7`: at least 18 transfers.
At G15, R26, `x7 ≥ 12 + x0`. At G16, R19 all x must be equal and at least
one zero (round 2), so none. `tools/codex_review_forecast.py:play` gives
20/19, 13/13, 0/0 across the two predeclared tie orders, consistent.
These are **not** bounds derived from timing alone; they require exact
integer horizons and equal service. No such assumption in the count proof.

## Round 40 — [feature-enable-p3] a positional Q win without any arm effect

Predeclared at `cdfc0b0daad`. **[R]**
`tools/codex_review_joint.py 1419ef4fe6c "$HOME/pt-data/codex-review-2/r22" --position`
exits 1. Same real 11 fixture and v5 mocked driver as round 37, timing
depends **only** on slot: `(104,100,100,104,104,100,100,104)` µs in every
block. Every recorded row is consistent. In both block orders Q sees 100
and A sees 104. Hence all four Q/A deltas −3.846%, both nulls zero, floor
1%, leave-one-out −3.846%, `guard=enable`, `cell_enable=sk4`. Matched
position effects (round 35) are all zero, as are the true arm effects.
Not evidence that real timings follow this pattern.

**[D/V]** `tools/feature_enable_p2.py:_contrast` calls the block, both
order and leave-one-out checks. For positive denominator times, every
pooled ratio is a weighted average of block ratios with the corresponding
reference sums as weights. Passing **every block** already implies every
nonempty subset clears the same floor. These checks are not independent
safeguards. The min-call test is a distinct statistic. Conversely, a
*stationary* slot effect alone cannot make S beat **both** A and Q in
every block: S beats Q on even blocks only if pair 3 is faster than
pair 2, but S beats A on odd blocks only if pair 2 is faster than pair 3.
This protection needs a valid Q comparison. Neither result rules out
interactions, time trends or changing clocks.

**[R] First gfx950 snapshot:** all 40 reported index/UID pairs equal the
round 27 compiled map. The first one-listing replay correctly stops at
discovery for 5/8 and 10/28: those logs list 0,4 or 24,28 respectively,
then repeat the second as `Winner:`. Recheck the exact two-name frames
before using any aggregate.

## Round 41 — [feature-enable-p3] all 480 real gfx950 timing slots

Predeclared at `16d5c5a3f50`. **[R]** Producer v4, archive SHA256 and ID
map SHA256 pinned in `tools/codex_review_real3.py:RUN950,BUILD`. No new
GPU work. Validate the original map as in round 31, then:

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_real3.py "$root/r22" \
  "$root/r40/run950" "$root/r27/ids950.csv" --peer 1419ef4fe6c
```

**[R]** Every ID and name on all 40 pins reconciles to the compiled map,
including in two-entry discoveries: e.g. 8 times index 0, not the repeated
winner 4. All 40 probes and 40 norm/allclose validations pass, all 30
edited packets match, all 480 host timing slots in order. Six blocks per
cell, two per-arm calls per block. Recomputed all 30 peer rows' mean,
min-call, counts, floors, dispersion, every block and both order ratios,
worst leave-one-block-out, prediction endpoints and row guards, plus ten
S/Q contrasts and increment labels. They agree. As in round 32, these
logs do not provide raw successful hot rows or a timed queue witness.

Latency changes in %, positive slower. B=SK3, Q=queue, S=queue+stealing.
Both-floor rule and matched diagnostic fixed in rounds 33 and 35.

| cell | B/A | Q/A | S/A | S/Q mean / min-call | S/Q floor | matched S/Q | S faster blocks |
|---:|---:|---:|---:|---:|---:|---:|---:|
|2|+0.797|+1.613|+1.864|+0.248 / +0.057|1.739|+0.459|2|
|5|+5.686|+11.447|+13.832|+2.140 / +1.928|1.000|+2.138|0|
|8|−0.869|+8.934|+17.605|+7.960 / +7.910|1.000|+7.931|0|
|9|+5.319|+8.044|+11.118|+2.845 / +2.885|1.000|+2.870|0|
|10|+7.672|+10.598|+13.516|+2.638 / +2.572|1.000|+2.673|0|
|11|−63.245|−62.227|−61.436|+2.093 / +2.150|4.212|+2.488|0|
|25|−38.152|−37.072|−35.422|+2.622 / +2.913|6.287|+1.869|1|
|26|−38.773|−37.263|−35.223|+3.251 / +2.818|4.781|+3.260|0|
|28|+45.753|+45.996|+50.096|+2.808 / +2.746|1.000|+2.860|0|
|30|+10.333|+9.958|+12.000|+1.857 / +1.207|1.211|+1.797|0|

**[D]** Nine positive row decisions, only **three cells** (11/25/26),
all three variants beat A. **Zero** incremental stealing wins. S/Q is
positive on all ten means and all ten matched contrasts, five losses
(5/8/9/10/28) clear both floors on both metrics, five unresolved. Cell 30
has a mean outside the floor but its minimum misses by ~0.004 pp. Do not
count it as a two-metric loss. The three A-relative wins do not support
a transfer benefit. Of just the **five** overlapping static S0 controls
here (not the seven of round 6), 5/9/10 again lose over 5%. This does not
isolate device time versus launch overhead.

## Round 42 — [polymorphic-tensile] integrated `b8d9dffca67`

Predeclared at `81046d2745a`. **[V/R]** No tree delta from `6d9973db11a`
for `H`, `bench/`, `tools/uso*`, `notes/graph-delta.md`; none from
`5b6c9dda049` for `tools/codex_ws/`, `data/codex_ws*`, `notes/codex-ws.md`.
Rerun the round 12 and 17 archive commands with `--reported b8d9dffca67`:
96 saved launch frames match, both explicit modes restore the default,
144 corrected byte-check launches, scorer and retained block checks still
agree. Replaying the WS guard and panel against this revision still rejects
67/67 damaged records and reconciles all 160 calls / 12 contrasts. Not a new
build or a claim the old objects were built from the merged revision.

**[V]** At the merged tip, an empty bench mode remains −1
(`H/clients/bench/src/client.cpp:995–1000,1025–1038`), so the local handle
is not explicitly overridden (`H/clients/common/src/utility.cpp:285–298`).
Handle default starts at 1, descriptor at −1; the constructor switches
gfx942 (also gfx11 and gfx120) to 0, **not gfx950**
(`L/include/handle.h:165,471,620–630`, `L/handle.cpp:120–128`). The new
column-only changes to `T/src/ContractionSolution.cpp:1703–1721,1735–1750,7357–7365`
do not turn these unrequested modes into 2. Defaults alone are not an
argument-word or bitwise observation. Round 1's uniform split caveat still
applies. The merged `notes/graph-delta.md:6–12,40,562,738` now correctly
says 18/23 retained repeats. `notes/README.md:9,11,16` still overgeneralizes
the OFF failures, projects a measured saving and claims parity. See rounds
1 and 20 for the counterevidence.

**[V] Scope update, December 16, 05:53 PST.** Also review the two new
column parity sessions against `orchestration/specs/{uso-col-parity,codex-col-parity}.md`.
Keep designs independent until each forecast is frozen. No new GPU use by
the reviewer. Original evidence-tool hardening items (rounds 15 and 17)
now belong to the first track.

## Round 43 — [feature-enable-p3] complete gfx942 production frame

Predeclared at `dc6f0f15354`. **[R]** Local snapshots of `run942a/b/c`
(only the cell logs, metadata and host times), digest `RUN942` in
`tools/codex_review_real3.py`. Same fixed contrasts and definitions as
round 41. No additional device accesses.

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_real3.py "$root/r22" \
  "$root/r42/remote942" --arch 942 --peer 1419ef4fe6c
```

**[R]** Ordered totals **288 + 288 + 96 = 672**, 14 × 48, no double
count. v3 rejected the `f64_c` request / `f64_r` print on 6 and 20
before taking any timing slots. v4 retried just these cells with the
same bindings. `tools/codex_review_real3.py:check942,check_complex,observed`
requires all 56 logged IDs and symbols, indices 0–55 exactly once,
generated names modulo the temporary `_K1_` segment, the original A
UIDs, and the exact retry/refusal sequence. The 942 compiled library
was not available at review: **not** an independent binding of the edit
UIDs to compiled bytes. A successful v3/v4 hot row is not in the probe
log either. 52/52 checks on **13** cells passed norm/allclose, not a
bitwise claim. Four `skipped(size)` on 20: its ratios are diagnostics
only (S/Q −2.1812%); exclude it even though its means look favorable.

| cell | B/A | Q/A | S/A | S/Q mean / min-call | S/Q floor | matched S/Q | S faster blocks |
|---:|---:|---:|---:|---:|---:|---:|---:|
|3|+0.243|+1.101|+1.611|+0.504 / +0.430|2.487|+0.264|1|
|6|−6.746|+1.094|+0.034|−1.049 / +0.273|4.411|−0.723|3|
|8|−0.098|+2.242|+1.717|−0.514 / +0.396|6.918|−0.332|4|
|11|−85.893|−83.444|−83.134|+1.872 / +2.182|5.435|+2.762|0|
|12|−42.954|−40.438|−38.159|+3.825 / +3.731|1.666|+3.249|0|
|14|+31.705|+33.165|+35.689|+1.895 / +2.090|4.770|+2.365|0|
|15|−25.908|−23.242|−21.938|+1.700 / +2.044|8.136|+1.713|1|
|19|+33.816|+33.134|+34.682|+1.163 / +0.664|5.081|+0.803|2|
|22|−0.265|+12.595|+12.556|−0.034 / −0.104|1.125|+0.183|3|
|26|+4.518|−0.342|+0.297|+0.642 / +0.851|1.282|+0.295|0|
|38|+1.835|+0.065|+0.097|+0.032 / +0.121|1.000|+0.015|3|
|41|+2.524|+5.321|+8.161|+2.697 / +2.680|2.308|+2.499|0|
|42|−3.582|+1.764|+4.024|+2.220 / +0.779|3.400|+2.623|0|

**[R/D]** Against A, B has 5 wins / 4 losses / 4 unresolved, Q and S
each 3 / 4 / 6. Recomputed all 42 peer rows, including 14 S/Q contrasts
and the row guards (`tools/codex_review_real3.py:compare_row,compare` vs
`1419ef4fe6c:tools/feature_enable_p2.py:cmd_analyze,_contrast`). B only
qualifies on 6/11/12/15, since 42 was `keep` at `445f17d9415` in
`data/feature_enable_p3_frozen_gfx942.csv:decision_sk3`; Q and S qualify
on 11/12/15. These are not incremental wins. Both-floor S/Q is **0 / 2 /
11**, losses 12 and 41. Across the two production frames (not pooling
times), **0 / 7 / 16** on 23 validated cell-architecture pairs. No inference
of a particular transfer count from latency or of a universal slowdown.

## Round 44 — [feature-enable-p3] [codex-ws] intersect without pooling

Predeclared at `34abfb17fd0`. **[R]** Add
`--overlap "$HOME/pt-data/codex-ws/panel1"` to round 43. This reruns
`tools/codex_review_ws_panel.py:panel` against `5b6c9dda049` and checks
the exact intersection in `tools/codex_review_real3.py:overlap`. Three
identical base commands, nine identical symbols, same three A UIDs;
all six Q/S UIDs **differ** between builds. Indices in A,Q,S order are
0,2,3 vs 0,1,2 on 3; 8,10,11 vs 3,4,5 on 8; 32,34,35 vs 9,10,11 on 12.
For Q/S the host summaries match the other panel's traced G=912/304/64,
and 0/0/262144 required partial bytes. See rounds 23–24 for the normalized
ASM and wire check. This does not transfer tracing to the untraced panel.

**[V/R]** First column below: synchronized host clock, two rotating orders,
both arms' self-pair floors. Second: HIP event clock, six balanced orders,
reference self-pair, both relative SDs and block delta SD. Each also has a
1% lower bound. The samples are averages of **different batches**: requested
hot/cold counts 827/82 vs 512/10, 557/55 vs 384/10 and 2000/200 vs 2000/10
respectively (`69eefa1b458:bench/remote/fe2_run.py:428–440` for these v3
cells; `tools/codex_review_ws_panel.py:check_item,reduce_cell`; round 28
for units). A negative mean at 8 flips sign even at the host min-call.

|cell|S/Q host mean, min, floor %|S/Q event mean, min, floor %|both verdicts|
|---:|---:|---:|---|
|3|+0.504, +0.430, 2.487|+0.197, +0.195, 1.000|unresolved|
|8|−0.514, +0.396, 6.918|+1.550, +2.232, 2.865|unresolved|
|12|+3.825, +3.731, 1.666|+3.847, +3.789, 1.762|slower|

**[D]** Just 12 is a replicated incremental penalty on these pins. S/A
there is −38.159% vs −37.834%, Q/A −40.438% vs −40.137%: A-relative gains
would tell the wrong story about stealing. On 3 both A-relative contrasts
and on 8 S/A clear the event rule but not the host rule. Different orders,
warmups, clocks and executions preclude subtracting the two panels to
estimate launch overhead, or declaring either device or host the sole cause.

## Round 45 — [feature-enable-p3] frozen coverage is not a guard win

Predeclared at `bbb4feda095`. **[R]** Rerun rounds 41 and 43, see
`tools/codex_review_real3.py:calibration,compare`. Score all 23 validated
cells, including predicted `keep`, excluding 942:20, against **unchanged**
`445f17d9415` midpoints and endpoints from round 24. `Raw` counts means in
the closed scenario bracket; `+floor` first dilates the bracket on each side
by max(1%, incumbent self-pair), or for S/Q by max(1%, Q/Q, S/S) about
zero. MedAE is the median absolute difference from the midpoint in latency
percentage points. Not statistical coverage or a fleet estimate.

|arch|contrast|n|raw|+floor|MedAE pp|
|---|---|---:|---:|---:|---:|
|942|B/A|13|5|8|16.908|
|942|Q/A|13|3|6|4.756|
|942|S/A|13|3|5|5.066|
|942|S/Q|13|0|11|1.163|
|950|B/A|10|3|5|15.102|
|950|Q/A|10|2|2|8.509|
|950|S/A|10|2|2|12.317|
|950|S/Q|10|0|4|2.630|

**[D]** For the three incumbent-relative contrasts this is **18/69** raw,
**28/69** noise-expanded. In particular, `inert confirmed` does not mean
zero cost. At `1419ef4fe6c:tools/feature_enable_p2.py:1009–1017,1074–1098`
the S/Q prediction label uses mean only. Thus **eight** above the floor,
**seven** with mean **and** min-call above it (950:30 misses), **six** if
also requiring every block above it (942:41 has two at +2.063 and +2.191%
vs 2.308%). No S/Q gains by any rule. No order sensitivity flags under
`:779–782`; see round 40 for the limit of that diagnostic. Zero transfers
does not imply equal latency: S still has G extra misses in the model
(round 2), absent from the latency equation (round 24). Conversely a
nonzero timing residual need not imply a successful transfer.

**[R]** Checked the peer's per-cell decisions without changing any kernel:
all non-incumbent decisions in these two snapshots are B, exactly 942:
6/11/12/15 and 950:11/25/26. That is seven of 23 validated cells; these
are **not** deployable WS results. `cmd_analyze`'s printed aggregate at
`:1105–1126` groups every numeric row including unvalidated timings. Do
not copy it as validated coverage or count three correlated arms as
independent trials.

## Round 46 — [feature-enable-p3] separate gfx950 v5 recording

Predeclared at `0d27149df8d`. **[R]** Completed local snapshot dated
December 16, 05:57 PST, digest `RUN950V5`. Independent replay:

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_real3.py "$root/r22" \
  "$root/r46/run950v5" "$root/r27/ids950.csv" --peer 1419ef4fe6c
```

All **480** ordered receipts agree with all CSV slots and their 40
compiled ID pairs. Revalidated all summaries, discovery and validation
rows. `tools/codex_review_real3.py:receipts` on cell 2 accepts the real
tail; removing, rotating or duplicating a row, or changing each of
UID/index/arm/us/block/pos on the first, fails (nine controls). v5 adds
a marker, **not** successful hot stdout, clock or argument tracing
(`1419ef4fe6c:bench/remote/fe2_run.py:861–893`). Host batch microseconds
per call, 297 hot for 2, 1799 for 11, 2000 for all others. Do not merge
this with v4 or choose the run with the preferred outcome.

**[R/D]** All 30 peer rows agree. Same three B decisions, zero S/Q
gains; all ten S/Q means positive, **six** losses on both metrics and
every block (5/8/9/10/28/**30**), four unresolved. Cell 30 now has
+1.759 / +1.588% against 1.000%, distinct from the v4 +1.857 / +1.207%
against 1.211% (round 41). Both 2 Q/A and S/A now clear their loss
thresholds; Q/A does not clear on all six blocks. Same frozen A-relative
coverage counts as round 45, not the same point errors. These are separate
replicates, not twenty distinct incumbent tests.

## Round 47 — [polymorphic-tensile] bind prior column controls at `b8d9dffca67`

Predeclared at `28bb91cfefa`. **[R]** Saved probes only, no heuristic
request or new launch. `tools/codex_review_colpins.py:identities,packets`
joins shipped source UID/index, both lazy maps, per-type records and the
full emitted symbol in the launch and column-gate logs. The table abbreviates
the symbol SHA256. Source paths are under `L/Tensile/Logic/asm_full/gfx1201`,
`gfx1201_Cijk_Alik_Bljk_<kind>_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml`.

```bash
python3 -B polymorphic-tensile/tools/codex_review_colpins.py \
  "$HOME/pt-build/uso-column-mode/release/Tensile/library/gfx1201" \
  "$HOME/pt-data/uso-fp8-r2" "$HOME/pt-data/uso-column-mode"
```

|built|source (folder / kind : UID line)|source index|UID|symbol digest prefix|
|---:|---|---:|---|---|
|1514|Origami / B8SS:3965|13|0uakN7Q9zbWR|bb5c56f54b50e0f5|
|7886|Origami / F8B8SS:3965|13|0uakN06SgrtX|07c7bdc7cc8549fe|
|9468|Origami / F8SS:3965|13|0uakN1xR9Que|9da55dc095a93497|
|10132|GridBased / HHS:72460|248|0uR2wNKS4ZAd|f54a9d29e400c286|
|10475|GridBased / HHS:173101|591|0uR2wNK8IT1a|c5473801e0016719|
|10555|GridBased / HHS:198666|671|0uR2wNK3i2jU|ab463087cc2ddf1e|

**[V/R]** First three are file locations, **not** use of a model. They
omit explicit SU and WGM (defaults 32,8; `P/Common/GlobalParameters.py:644,657,782–785`,
`P/SolutionStructs/Solution.py:1236–1238`); stored GSU is −1. **Effective**
split was one on every checked packet. Do not trust old `KernelNameMin`
instead of the observed symbol (e.g. B8SS:3966 contains `I8II`). Dense TN,
`[M,N,1,K]`, A/B pitch K, C/D pitch M, local × groups = global, 30 repair
and 36 heuristic/stress launch frames. On 1514 the checker rejects all seven
damaged controls (missing/duplicate word, grid, symbol, split byte, value,
partial frame). This is not a complete parse of every possible packet field.

**[R]** `:repair,stress` + `tools/codex_review_policy.py:parse,reduce_cell`.
The three 1024×512×4096 FP8 repairs use G=128 and `21200001→01200001`
hex; 10132 at N=2048/8192 uses G=128/512 and `22200001→02200001`.
Recomputed median % / median absolute null % for the five: 1514
1.134/0.265, 7886 1.089/0.181, 9468 1.692/0.134, 10132 8.272/0.388 and
6.847/0.297. Gate128 is **10475** (not 10555), 224 groups and `01200001`
both ways. N=512 on the five historical 10555 stress pins: all five start
at two distinct output column hashes, first break 256, then one. Do not
extrapolate that pin to other heuristic calls.

**[D/V]** Repeated input columns require equality of **M output elements**
at every j, not just equal starts. Even in the aligned TN case, 10132 at
N=8192 gives **31** distinct OFF signatures, not the 32 K phases; a phase
count is not a numeric witness. The old `bench/gfx1201/uso_r2_gate_harness.cpp:601–646`
and `bench/gfx1201/rowcol_equivalence_harness.cpp:593–618` compare FNV
signatures, not every byte directly. Their agreement is evidence, not
collision-free proof. New claims should check actual output bytes, finite
nontrivial output and complete repeats on the *timed* implementation.

## Round 48 — [feature-enable-p3] useful transfers without assuming XCC numbering

**[R]** Synthetic 111, **separate profiler dispatches**, not the timed
calls of round 38. First test predeclared in `35f75f997d2`, post-data
refinement declared at `a400d135cc0`. Target `0c0eda414f1`, profiler
driver `aaf18473f49:bench/remote/fe3_xcc.py:25–35,58–89`. No new GPU use.

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_xcc.py "$root/r22" "$root/r48/xcc1"
```

**[R/V]** All 36 launch logs: same synthetic shape, A/Q/S indices
24/26/27, logged UIDs and exact symbols as round 38. One GEMM after seven
fill dispatches per invocation. Full `Kernel_Name`, `Grid_Size` in threads
= 256 × G, 16 unique counters on each dispatch, ten damaged controls
rejected (`tools/codex_review_xcc.py:schema,profile,challenge`). The actual
counter YAML selects `SQ_INSTS_MFMA` and `SQ_WAVES` per physical XCC, not
the driver's default. A/Q each show 38 tiles on every XCC at every cap.
Every GEMM totals 622592 MFMA counts, i.e. 2048 per 16×64×16384 whole tile,
as expected for 16×16×32 instructions (CPU replay assemblies
`r22/replay/942_11_{inc,sk4,sk4_ws}.s:2659,2472,2520`). Four waves per WG.
Assume complete equal-cost-in-**counts** tiles, correct per-XCC counters,
one physical XCC per WG, no lost or duplicated work. No equal **time** or
logical-to-physical numbering assumption for the lower bound.

|G|S physical tile equivalents, in XCC order, by repeat|placement-free lower bound|if home q runs on XCC q|
|---:|---|---|---|
|14|38×5,52,31,31 / 38×5,51,31,32 / same as first|**7,6,7**|21,19,21|
|15|38×6,51,25 / 38×4,40,38,50,24 / same as first|0,0,0|13,18,13|
|16|38×4,40,36,38,38 / 38×8 / 38×8|0,0,0|2,0,0|
|304|38×8 each|0,0,0|0,0,0|

**[D] First test inconclusive:** the maximum XCC total H is always ≥38.
One cannot use the smaller *singleton-XCC* totals as bounds on the work
of singleton **home queues** unless their placement is known.

**[D] Post-data graph proof.** At 14, put physical XCCs on the left,
logical home queues on the right; each WG joins its two labels. Allow
parallel edges. On each side the degrees are six twos and two ones:
physical from waves, logical from launch rank modulo eight
(`P/Components/WorkAssignment.py:479–509,653–719`, emitted S assembly
`:1413–1415`). Every component is a path or cycle. A component with k
logical nodes owns 38k tasks. Its measured physical work minus 38k is its
net import: only **successful neighbor work** can cross components.

* If both physical endpoints lie on one path, it has k+1 physical nodes.
  The k−1 interiors each do at least 38, the endpoints sum to 62 or 63:
  net import ≥24 or 25 tasks.
* Otherwise each ends a different path to a logical singleton, with equal
  numbers of physical and logical nodes. At most one path can contain the
  sole physical surplus node. The other exports at least the smaller
  singleton deficit, **7, 6, 7** by repeat.

`tools/codex_review_xcc.py:witness` gives count assignments attaining
the latter bounds. Example first repeat: XCC5 holds a worker from q5
doing 7 jobs and one from q6 doing 45 (7 from q7); XCC6 holds the other
q5 worker doing 31; XCC7's q7 worker does 31. Others split 19+19.
At G15 a **zero-transfer** count assignment is possible: first repeat,
XCC6 runs 38 from q7 and 13 from q6; XCC7 runs q6's remaining 25.
These are feasibility certificates at the count level, not schedules.

**[D] Conditional counts** in the last column additionally require the
logical/physical identification. Then work[q] = 38 − x[q] + x[q+1]
with x counting stolen jobs by victim, so integrate work−38 around the
cycle and set the minimum to zero (round 2). Matching wave totals do not
establish this identification. Even without it, G14's profiler calls
provide positive evidence of useful redistribution. No such proof here
for an unprofiled launch, for shipped exact cell 11, or for G15/G16.

## Round 49 — [feature-enable-p3] MI300X v5 repeat and cap replicates

Predeclared at `35f75f997d2` and `a400d135cc0`. **[R]** Separate v5
recordings (`tools/codex_review_real3.py:check942v5,compare` and
`tools/codex_review_panel3.py:fingerprints,receipts`). Same logged
IDs, symbols, emitted names and actual v5 probe records checked; same
942 compiled-library limitation as round 43. The first frame anchors
identity **only**, not any of the times.

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_real3.py "$root/r22" \
  "$root/r48/remote942" --arch 942 --previous "$root/r42/remote942" --peer 0c0eda414f1
python3 -B polymorphic-tensile/tools/codex_review_panel3.py "$root/r22" --fingerprints "$root/r48/caps"
```

**[R/D]** Shards a/b/c/d: 192/192/192/48 ordered slots and receipts,
52 validations on 13 cells. 20 **absent**, peer says `not measured`, no
decision. All 39 edit rows reconcile. Only 11/12/15 still have a B decision:
6 is faster on both metrics (−7.497/−7.188%) but its fifth block −4.9663%
does not clear 5.0395%. Raw A-relative coverage 13/39, expanded 23/39.
Together with round 46, v5 alone: **six static** decisions, **zero**
dynamic or stealing decisions, 20/69 raw and 32/69 expanded coverage.

* S/Q two-metric **0/1/12** here, **0/7/16** for both architectures v5.
  Same aggregate as rounds 41/43 but **different cells**. Only 14 at 942
  is a v5 loss (+2.076/+2.031% vs 1.734%, fifth block +1.390%); 12 and
  41 no longer clear the floors. At 12 all six blocks are slower, ratio
  +3.143/+3.812%, but the floor grew to 6.256%. This limits what can be
  inferred even with the agreement of round 44. Five 950 losses are common
  to both frames, none on 942. No mixing the most favorable cells.
* Independently checked the 108 v5 fingerprint slots and nine validations.
  G14/15/16, 621/613/617 hot: S/Q mean −15.940/−31.583/−0.106%, matched
  −16.000/−31.377/−0.236%, vs −15.789/−31.579/0 predicted. S/A still
  **24.40/19.61/15.19 times**. Timing order and dispatch tradeoffs remain
  distinct from the profiler counts in round 48.

## Round 50 — [feature-enable-p3] profiling drivers do not certify full frames

Predeclared at `a870191730d`. **[R]** Target `0c0eda414f1`, drivers added
at `aaf18473f49`. Real 111 listing and counters, mock profiler subprocess
only. Synthetic devtime trace: one 7 µs cold then three 1/2/3 µs hot
dispatches; clocks are fabricated and not a device result. Positive
controls return the full A,S counter frame and A,S,S,A trace frame with
correct mean/median/min (2/2/1 µs). Repro (expected review exit 1):

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_prof3.py 0c0eda414f1 "$root/r22" "$root/r48"
```

**[V/R]** Both drivers exit 0 on **all 23** negative controls. Split the
cases that retain corrupted rows from those dropping required observations:

* `bench/remote/fe3_xcc.py:69–90` retains **7/11**: wrong grid, wrong
  but mutually matching listing/trace symbol, failed-validation text,
  wrong shape, duplicate counter (last value wins), NaN counter, two
  GEMMs. Drops S but still returns success for missing pin, wrong UID,
  nonzero return or missing counter. The first 40 symbol characters alone
  in the output cannot distinguish these edited symbols.
* `bench/remote/fe3_devtime.py:46–62,70–108` retains **9/12**: the same
  first four plus missing or extra hot dispatch, negative duration, repeated
  dispatch, NaN host time. Drops S with exit 0 on the first three omission
  controls. `len(gemm)>cold` is insufficient. Check the complete ordered
  output against the requested cells/arms/rounds/positions; require exactly
  cold+hot distinct dispatches, positive intervals and the bound physical
  grid. Treat setup and other kernels separately.

The appropriate fix can be a strict offline verifier over saved logs and
raw profiler CSV, not another profiling run. These are failure modes of the
**tools**, not failures of the real 36 profiles independently checked in
round 48. Reconcile units per round 28; do not interpret the profiled bench
minus active time as the unprofiled host contribution.

## Rounds 53–54 — [feature-enable-p3] compiled MI300X pins and cell 38 device proof

Predeclared at `64027538ea9` and in rounds 18, 39 and 46. **[R]** CPU
replay of existing device logs only. New snapshots below the review data
root: `r53/cell38` and `r54/{lib942,lib942_prefix}` copy the corresponding
directories of the peer's `remote942v5`. Digests enforced by the readers.
The `ids942.csv` output must be a new file; for repeat checks use a fresh
directory containing both build snapshots or compare a fresh output with
the existing binding file. No timing of incorrect kernels.

```bash
root="$HOME/pt-data/codex-review-2"
tools=polymorphic-tensile/tools
python3 -B "$tools/codex_review_library.py" "$root/r22" "$root/r54/lib942" --arch 942 --output "$root/r54/ids942.csv"
python3 -B "$tools/codex_review_k38.py" "$root/r22" "$root/r53/cell38" "$root/r54"
python3 -B "$tools/codex_review_real3.py" "$root/r22" "$root/r48/remote942" "$root/r54/ids942.csv" \
  --arch 942 --previous "$root/r42/remote942" --peer f8e5a991eba
python3 -B "$tools/codex_review_fe3log.py" "$root/r22" --revision f8e5a991eba --library "$root/r54/ids942.csv"
```

**[R] Compiled binding limitation in rounds 43/49 closed for these archives.**
`tools/codex_review_library.py:verify,validate_solution,closure` matches
13 bundles, all 56 UID/index pairs, emitted names and every kernel's
relinked machine code (allowing trailing zero padding below 256 bytes).
Only A entries appear in the exact tables. The recorded A/B/Q/S listings
in both frames agree with this build, including the previously log-only
edited UIDs. v5's 624 timing receipts still agree; 20 is **not** part
of that recording. No cryptographic attestation of the image loaded at
device run time or reclassification of earlier unvalidated timing. Rebuilt
the 40-entry gfx950 binding table too; byte-identical to round 27.

**[V/R] Graph closure.** The B→Q ABI and Q→S metadata checks from round
27 apply to all 14 gfx942 cells. A→B on 38/41/42 changes global accumulation
3→4 (otherwise 2→4), drops `AddressTD`, `Synchronizer`, `GSUSync` and the
`DeterministicMode=false` predicate. In 22 and those three, the last field
of `SynchronizerSizeCheck` changes −1→0; the check **remains**. All drop
`WorkgroupNumberCheck`, `GlobalSplitUCheckMinK` and task `LaunchLimits`.
These are differences in the compiled predicate and argument graph, **not**
proof of order equivalence or dispatch for every shape.

**[R] Specific validation** (`tools/codex_review_k38.py:libraries,frame`,
`tools/codex_review_records.py:call,check_summary,result`). Cell 38 has
source 603, A `0uR2w7Fosk8y`, pre indices 0–3, post 12–15. The three edited
UIDs change across builds. The **same full symbols** cover the broken and
fixed code; reverting only the two A immediate operands in each post B/Q/S
assembly exactly reproduces its pre machine code. A unchanged. This is why
symbol-only evidence would not suffice. The eight logs contain 72 calls,
32 strict validations and **zero** timing slots. Checked the typed TN
problem including `swizzle_a=1`, all leading dimensions and strides, rate
units, return codes, identities, names and summary fields at every K.

| K | B/Q/S grid | workspace bytes | old distinct K/row [D] | pre norm, each SK | outside allclose of 118784, each failure | post norm, also A |
|---:|---:|---:|---:|---:|---:|---:|
|256|116|0|256|6.20859e−7|pass|6.20859e−7|
|512|116|0|272|0.71339|108200|1.55083e−6|
|1024|116|0|304|0.918258|111788|8.42918e−7|
|65536|232|950272|4336|1.00372|117079|0.00019338|

**[D/R]** The explicit round 18 forecasts at `e2526169e74` hold at all
three named depths; 1024 checks the same formula retrospectively. All
nine rejected SK calls return 2 and report both strict failures. All
16 post validations pass. At 512 and 1024 Q/S show `skSplit=2` but
`skTiles=0`, 116 items for 116 tiles, zero dynamic partial slots. B shows
`partials=yes` but no allocation and one group per tile. The erroneous
advance therefore matters even without splitting or stealing. See
`graph/edits/codex-review-2-swizzled-a.json`: mandatory graph closure on
**both** K start and advance. Distinct K is derived, not a GPU counter;
displayed norm equality is not bitwise USO. Invalid→valid has no meaningful
speedup denominator.

## Round 55 — [polymorphic-tensile] [graph-core] [codex-graph] 2026-12-16 06:33 PST: the calibration targets

Predeclared at `64027538ea9` and `b2b063f1122`. Sent both graph owners
the historical checks independently. **[R]** To reproduce with the original
private one-shot archive (or omit `--pool` for the committed-only part):

```bash
python3 -B polymorphic-tensile/tools/codex_review_baselines.py --pool "$HOME/pt-data/su0-retune/task3/candidates.csv"
```

**[R] Historical rank versus accuracy.** At `4c9fb1784e3`, reran
`tools/graph_edit.py:load_pool,problem_of,predict_us` for every archived
row, independently reconstructed the LDS/waves/roof calculation and verified
all predicted times within 1e−14 relative. No candidate search or selection.
The first row in each group matches `data/graph_edit_uso_gfx1201.csv`'s
`incumbent_solution`. Five groups of 778 and five of 782, 7,800 **records**,
not 7,800 independent pins: 10 excess within-group index rows and 520
excess within-group displayed-name rows. Just 81 distinct predicted times.
Use exact original arithmetic to define ties. Ranking globally with average
ranks, checked against a separate `scipy.stats.spearmanr` calculation:

| Quantity | Replayed |
|---|---:|
| pooled Spearman, predicted vs observed absolute µs | +0.759769 |
| pooled Spearman, both normalized to recorded incumbent | +0.510441 |
| mean / median of ten within-problem Spearmans | +0.414771 / +0.453348 |
| median absolute natural log error of candidate/incumbent ratios | 0.945691 |
| multiplicative p50 / p75 / p90 | 2.5746 / 3.8944 / 5.4121 |

The **magnitude** in `notes/graph-edit-procedure.md:166` reproduces. I cannot
reproduce **+0.475** as stated there or in `notes/decisions.md:72`; no
specific rank tie/aggregation recipe is given. Report it as legacy, not a
held-out edit target. Neither raw µs across sizes nor relative times across
different kernels are interchangeable with **same-kernel edit** performance.

**[V/R] The 3/5 scorecard in `notes/graph-edit-procedure.md:417` is not
held-out accuracy.** Original `REGIME_MODEL` at `8ff90a3ea20` predates the
V1/V1b results commit `dbc3820bb9d`. The later long-K forecast revision at
`adae80e961b` is *post* V1b. `tools/codex_review_baselines.py:calibration,contrast`
uses `bench/gfx1201/results/` at `4c9fb1784e3`, numerators in removal order:

- `e3_raw_gfx1201.csv`, `null_K64`, 10421, 7+7: −0.5975 / +0.3905%
  mean/min. The scorecard quotes the **reverse** direction from
  `notes/su0-retune.md:253`. Both are inside the quoted ±0.7 pp band.
- `e2_shapes_gfx1201.csv:2` onward, 111 records give +0.4207% geometric
  mean. Applying the **model's own** first-match predicates splits them
  into 46 low (+0.6971%), 36 transition (+0.5184%) and only 29 saturated
  (−0.1367%), not 111 saturated. These E2/E3 controls informed the model;
  reproducing them is not a new test. ±0.41% is uncertainty of a group
  geomean (`notes/su0-retune.md:401`), not an individual-cell A/A floor.
- `graph_edit_v1_gfx1201.csv`, 10613/4192, K14336, N16/64/128:
  **+27.2574% lies inside [1,29]**, not above +15±14 as written at
  `notes/graph-edit-procedure.md:347` and `tools/graph_edit.py:REGIME_MODEL`.
  Three of six individual means lie inside. Biased low is still descriptive.
  V1 N512 is +6.553/+6.278%, both inside. **All** 12 cells have four ordered
  pairs in the archive, but the historical per-row cv filter removes 14/96
  rows leaving just **4/12** full 4+4. Don't silently treat historical
  medians as complete-block evidence.
- `graph_edit_v1b_gfx1201.csv`, same pins at N2048/4096: 17/128 exclusions,
  **4/16** intact; three mean/min sign disagreements (8128/2048 BBS,
  8128/4096 HHS and 14336/2048 HHS). All four K8192 cells do agree on
  gains; no blanket −12.8% result. K14336 N2048 repeats both V1 problems.
  Keep those replicates together when withholding problem identities.

`graph/edits/codex-review-2-baselines.json` is a provenance annotation,
not another observation. `tools/codex_review_baselines.py:historical` is
the only check here that requires the unpublished candidate data.

## Round 56 — [feature-enable-p3] 2026-12-16 06:36 PST: what v6 actually binds

Predeclared at `62d45924fe3`. **[R]** `f8e5a991eba`, using the compiled
MI300X identities from round 54 and the same mocked producer as round 37.
See `tools/codex_review_anchor.py:challenge,trials`. Positive one-cell
control: 32 ordered slots with synthetic A/B/Q/S times 100/85/80/60 µs,
real discovery/probe/validation text and bindings. S/Q −25%, S enabled.
Modified memory copies and temporary files only. Expected exit 1:

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_anchor.py f8e5a991eba "$root/r22" "$root/r54/ids942.csv"
```

**[V/R]** 19/25 variants retain the S recommendation. Split them by
the evidence needed, not 19 claims of production corruption. Paths below
are in `tools/feature_enable_p2.py` at the reviewed commit:

* **Seven direct record contradictions.** `_log_sections:587` ignores
  failure text before the first section. `_bind_log:780` replays the
  discovery *listing*, not its problem row: deleting the row or changing
  only its K passes. An extra failure line under the last accepted timing
  header passes. `_SUMMARY_META:684` omits `ideal`, `forceDPOnly` and
  `source`: each contradictory copy passes despite raw summary checks.
* **Nine external/protocol cases.** `_cell_problem:648` explicitly prefers
  embedded args even when the supplied `--cells` disagrees on K, transpose,
  input type or swizzle. A coordinated change to all A-type rows and the
  embedded args also passes with unchanged external arguments.
  `cmd_analyze:1068` accepts an extra conflicting frozen row preceding the
  correct row (last key wins) and a wrong frozen architecture.
  `_guard_version:614` accepts v999 and v0006 by numeric lower bound. This
  last pair is a protocol-version policy gap, not a reproduced bad timing.
* **Three coordinated bindings.** Replace A UID or S UID throughout the
  transcript, meta and slots with a different valid UID from the same
  build, or rebind S's index throughout to 13. The log remains internally
  consistent and still enables S. These need a separate compiled map or
  pinned evidence digest; more comparisons *within* the log won't suffice.
* No S selection on the other six (including missing all validations,
  universal size skip, validation order, wrong embedded K). The new
  negatives do **not** reverse round 51's fixes or round 54's successful
  checks of the archived real records.

Graph interpretation: the eligibility edge to `cell_enable` must be a
conjunction of the independent edit identity, complete declared problem,
validated observed path and frame, **before** applying performance edges.
On contradiction the predicted action is refusal, not a zero-latency gain.
Sent the reproducer and boundary distinctions to the owner.

## Rounds 52 and 57 — [codex-col-parity] 2026-12-16 06:39 PST: same pins, distinct effects

Predeclared before rounds 43, 51 and 55. Kept the first review private
until the second track froze at `908e3dc289a`. Reviewed `dd2e39bda05`;
all tests below are CPU replays, **not another timing session**.

```bash
root="$HOME/pt-data/codex-review-2"
build="$HOME/pt-build/codex-col-parity"
tools=polymorphic-tensile/tools
exported="$root/r57/dd2e39bda05/$tools/col_ring"
python3 -B "$tools/codex_review_ring_images.py" "$root/r51" "$build" \
  "$HOME/pt-build/gfx1201/release/Tensile/library/gfx1201" --square "$root/r57/square"
python3 -B "$tools/codex_review_colgraph.py" "$root/r51" "$root/r57/square"
for role in ring square; do
  COL_PANEL=$role python3 -B "$exported/test_evidence.py" --local
  COL_PANEL=$role python3 -B "$exported/report.py" --detail > "$root/r57/$role.txt"
  COL_PANEL=$role python3 -B "$exported/edits.py"
done
python3 -B "$tools/codex_review_ring.py" "$root/r51" --report "$root/r57/ring.txt"
python3 -B "$tools/codex_review_ring.py" "$root/r57/square" --square --report "$root/r57/square.txt"
COL_PANEL=ring python3 -B "$tools/codex_review_colreader.py" "$exported" "$root/r51/raw"
COL_PANEL=square python3 -B "$tools/codex_review_colreader.py" "$exported" "$root/r57/square/raw"
```

The export is `git archive dd2e39bda05` of `tools/col_ring`, both pairs
of `data/codex_col_{ring,square}_gfx1201*.json`, `graph/edits` and
`notes/codex-col-parity.md` under the project. `r51` separates saved
`raw` gates from `timed` chunks; `r57/square` has both in `raw`. Both
contain the original `manifest.json`; hashes in `codex_review_ring*.py`.

**[V/R] Chronology and identity.** December 16 PST: predictions
`7bbfe913e27` 06:00, implementation `6a62488a359` 06:06, gate logs
06:13–14, timings 06:14–17, result `86d25580d3a` 06:18. Follow-up
prediction `69643e459ce` 06:24, implementation `bbcaa6b1502` 06:26,
gates then timing, result `01bbefa9c74` 06:34. File times corroborate
commit order but don't attest locking. `tools/col_ring/run.py:main`
uses `tools/codex_remap/locked.sh`; this review did not repeat GPU calls.
There is no evidence of a solution change. Independent `codex_review_ring_images.py:verify,linked`
matches the shipped kernel bytes of all 820 exports and both regenerated
control paths. Exactly six ring and five square bodies changed. Ring:
−30 instructions per two-step body; the memory/LDS/WMMA interleaving
changes on all but 10555. A −28 address-operation forecast alone cannot
explain timing. 7,104 aligned step/limit checks; this is **not** a generic
unaligned or tail path. Square: branch-target-to-restart hot loops
byte-identical to A. `codex_review_colgraph.py:square_map` independently
inverts all 1,888 tiles; phases depend only on destination M, equal the
original local sequence up to a translation, not necessarily the same
absolute addresses or reuse order.

**[R] Observations.** `codex_review_ring.py:probe,validations,replay`:
57/57 pinned library calls through loaded bundle and packet, nonoverlapping
aligned allocations, exact independent D and first-column SHA from the
integer fill, 684 repeated validation records plus 236 pre-chunk general
checks. All C/R pass column equality and compare full-D identical on each
panel. A/N fail the repeated-column control on nine mapping-1 cases in
each panel, not gate128. `tools/col_ring/client.cpp:Inputs::validate,Dispatch,replay`
compares actual bytes after poisoning and finite checks; timings are
**module replay**, not library wall time. No raw D buffers in the archive:
replicated/general digests and counters are observed, not an independent
recomputation of every noninteger element. No inference about other shapes.

**[R/D] Statistics.** `codex_review_ring.py:contrast,ranks,reconcile`:
256+216 complete mirrored blocks, 3,776 slots and 26,432 sub-batches;
all slot orders, launch counts and event strings consistent with
`1000 * float_ms / launches`. Can reproduce the full reported contrasts,
sample SD, positional and lock splits, sign ranks 7/18 and 14/27. Peer
CPU suites 7/7 each. Confidence limits assume independent blocks; only
three or five nominal lock clusters. Signs below are latency (positive
means worse), never estimated public-API speedups.

* Ring **fails** the predicted exposure model. R/A on gate128 −0.137%
  [−0.164,−0.080] vs SD 0.152 pp, predicted −5.216%; the unchanged C/A
  control +0.037% is a tie. Two well-resolved FP8 losses +1.770/+1.822%,
  one noisy +1.785%. The apparent kv2048 gain is noisy, not parity.
* In the second panel C means capped F, R means exchange T. kv8192 T/F
  −2.895% but **T/A +3.453%**; local order isn't enough. gate512 and
  bigq512 T/A gains −1.449/−1.471% survive using N instead of A
  (−1.680/−1.581%). At biggate512 T/A +0.549% [0.180,1.065] but T/N
  +0.713% [−0.052,0.904]: the sign interval now crosses zero. All three
  FP8 and kv2048 have null SD above 1 pp. No pooled enable.
* `codex_review_colgraph.py:check,estimates` reconciles all **28** edit
  rows to the exact raw lines, pin, regime, model, intervals and gates.
  They are **19** acquired cells. F/A and T/F share the same nine
  acquisitions, and T/A is not an independent third measurement. F/A's
  prior uses measured C/A from the ring panel. Holding out an entire
  problem means withholding that input too, or declaring an explicitly
  conditional prediction.

**[R] Reader corrections, sent to owner.** Last two commands above
deliberately exit 1 at `dd2e39bda05`. Both reject 26 of 32 negatives,
including all simple identity, slot, grid and failure mutations. Six
accepted each: `evidence.py:Trace.probe` accepts an aligned B 8 KiB into
A. `Trace.replay` accepts a shared whole-matrix hash with different column
zero digests and different counts on A versus C, all four incorrect
integer-reference D digests, and a per-launch time `34.123456789` not
representable by this client's event formatting. `report.py:validate`
accepts an unrelated build digest and identical bogus resource triples.
The last two need external provenance; local `run.py:fingerprint,read_gate`
and the raw archive comparisons are stronger. **No such contradiction
found in these acquisitions.**

## Rounds 59–60 — [uso-col-parity] 2026-12-16 06:42 PST: counts are not histograms

Predeclared at `445b8cb6017`. **[V/R]** `908e3dc289a` contains the E1
forecast and graph records, before `d8dfa72072e`'s host/test change in git
ancestry (same timestamp). No new kernels in that patch. The host uses
the resolved GSU and excludes nonintegral K/DU, persistent launches, fused
A2A and multiple sums (`T/src/ContractionSolution.cpp:1714–1756`). The static
`tools/uso_col_parity.py:population,classify` models auto-GSU as 1. Replay
on the copied population from the owner with:

```bash
tools=polymorphic-tensile/tools
root="$HOME/pt-data/codex-review-2"
python3 -B "$tools/codex_review_e1.py" "$root/r59/population_gfx1201.csv"
```

**[D/R]** All 250,104 classified records agree with the mask model, 2,723
caps, 1,245 exact **counts**, 1,478 rounded. Of the 2,723 all K depths
are integral, 2,683 have GSU1 names, 40 auto. All 40 proxy grids exceed
32, hence at most one GSU by the CU/grid limit with at most 64 CUs and
the same grids (`T/src/ContractionSolution.cpp:calculateAutoGSU`). This
removes that particular concern for the static population, not a device
or eligibility census. An earlier note to the owner flagged this caveat.

**[D] Correction sent.** `notes/uso-col-parity.md:99` at `d8dfa72072e`
goes further, asserting the same number of groups per offset. For X row
and Y column tiles, one batch, the frequency of offset index j is
`X floor((Y+U−1−j)/U)` before and `Y floor((X+P−1−j)/P)` after, where
U is the effective shipped count limit and P the cap. For exact active
caps Y=P<U, so equal frequencies require **P divides X**. In 632/1245
cases it does not. `L/Tensile/Logic/asm_full/gfx1201/Equality/gfx1201_Cijk_Ailk_Bljk_HHS_BH_HAS_UserArgs.yaml:6323`,
position 23, 16384×512×4608, MT96×128×32: X=171, Y=4, U=32.
`(171,171,171,171)` becomes `(172,172,172,168)` at the same four starts.
The graph needs separate **distinct** and **frequency** quantities; no
timing or column failure follows. In the prospective scorecard, if E1/OFF
is 1 and COL/OFF is `1+d`, E1/COL is `1/(1+d)`, not `1−d` (11.8% loss
implies 10.55% reciprocal gain). Preserve the premeasurement forecasts.

**[R] Reader follow-up.** At `989bc3fea55` reran rounds 15 and 17:

```bash
gate="$HOME/pt-data/uso-column-mode/uso_col_optb_gate.csv"
python3 -B "$tools/codex_review_repeats.py" 989bc3fea55 --repeat-flag=--reps --gate "$gate" --boundaries
python3 -B "$tools/codex_review_slots.py" 989bc3fea55
python3 -B "$root/r60/989bc3fea55/$tools/uso_col_tools_mutation_test.py" --gate-csv "$gate"
```

No failures (including the 86-case peer suite in an isolated `git archive`
of the scorer, report and test). These close prior reader issues; they
do not by themselves validate the new E1 timing pipeline.

**[codex-col-parity] [R]** Same day, 06:44 PST. At `565a7044fb6`, reran
round 57's `codex_review_colreader.py` with the new export and both
snapshots: **0/32 adverse accepts on each**, both positives still pass,
peer suites now 8/8 each. `codex_review_colgraph.py --rev 565a7044fb6`
reconciles the same 28 rows. Round 57 reader issues closed.

## Round 61 — [codex-graph] 2026-12-16 06:51 PST: evidence identity

Predeclared at `e390151a453`. Peer `7cb184c5f42`. No model imports or GPU calls.

```bash
python3 -B polymorphic-tensile/tools/codex_review_graphrows.py 7cb184c5f42
```

**[R]** All **1,394** `graph/codex/measurements.csv` rows across 31 studies
resolve and reproduce their reported time change, unit, count, floor, paired
clamp comparison and pack cost where applicable (within the last published
decimal). `tools/codex_review_graphrows.py:Snapshot.lines,reduce_row` dereference
physical CSV lines including ranges and JSON plan keys; `cv_pair` checks entire
retained frames, not just cited winners; `remap,check_gate` check mirror slots,
incumbent/full-to-scoped indices (`notes/codex-remap.md:132`), UID and saved
off-equivalence. These are **summary** replays where only summary rows were
cited, not proof of all underlying binaries, independent samples or of USO.
Role counts: 722 test, 597 proxy, 27 history, 24 filtered, 8 invalid, 16 control.

**[V/R] Two corrections sent.** The command intentionally exits nonzero on
semantic mismatches; `--allow-diagnostics` prints them without stopping a
historical re-analysis. No invalid input is used to recommend a kernel.

1. `graph/codex/measurements.csv:383,387,391,411`: four historical pick1 arms
   have their original incumbent indices **and names**. The environment changes
   to disable SU, just as for the separately timed incumbent clamp. See
   `bench/gfx1201/results/graph_edit_v2_raw_gfx1201.csv:2,4,7,9,12,14,37,39`.
   `tools/codex_graph_evidence.py:stagger_trials` classified by arm spelling;
   4237→4237, 4192→4192 and 10613→10613 enter historical scoring as “other
   solution”. The fourth (also 10613→10613) was filtered. Thus only 20/23
   priced selections are **changes of index**. Retain the repeats as such;
   no selection is a deliverable or a prospective graph edit here.
2. `graph/codex/measurements.csv:436,442`, `data/feature_enable_p2_measured_gfx942.csv:21,27`:
   two proposed StaticGrid paths (301 and 267) actually used 451 and 400.
   The peer records both and provides a matched subset (`graph/codex/sensitivity.csv:15`),
   but includes the mismatches as test decisions (`graph/codex/decisions.csv:108,113`).
   Keep these as attempted-path errors; they cannot corroborate a realized
   cost for the proposed grid. Neither is credited as a resolved win.

## Round 62 — [codex-graph] 2026-12-16 06:53 PST: holdouts and path projections

Predeclared at `dfc523fd0ea`. Run
`python3 -B polymorphic-tensile/tools/codex_review_folds.py 7cb184c5f42`.

**[R]** `tools/codex_review_folds.py:rdna,cdna,contrast` independently reprice
the existing contrasts from geometry (including unordered same-class pairs,
critical bytes and conversion terms), not from the rounded path CSV. `folds`
rebuilds the training and held sets; only the 168 R2 clamp labels can train.
All **41 × 2** purged and no-fit rows, 745 case predictions, 477 closed-menu
scores, 17 sensitivity frames and 26 linked pattern aggregates reproduce
(`graph/codex/{folds,predictions,decisions,sensitivity}.csv:1`,
`graph/edits/codex-graph-recovery.json:581`). Checked 30 node IDs, 37 edge
IDs, 36 edit memberships and all pattern links, regimes and fallback ratios;
no orphan keys. No shared training problem `(arch,M,N,K,batch)` or timing
source row crosses its held boundary. Removal and policy both train on
**zero**, hence both use the fixed 0.5 prior. Stream trains on 168 but has
no pressure term. Neither observation establishes the physical model.

**[D]** Fixing all prices and restricting the original held labels per round
61, selection `n=20` has tied-rank ρ **−0.712473**, median absolute log
time-ratio error **0.199315**; stream `n=61` has **+0.504871 / 0.084525**.
These sensitivities are **not** refits. `tools/codex_graph_model.py:menus,decisions`
operate on available actions within each frame. The 20/69 priced mapping
opportunities reproduce, but zero live-axis repairs are priced; do not count
already-safe cases as repairs (`notes/codex-graph.md:260`). There is no
prospective holdout at the design level: `notes/codex-graph.md:5` explicitly
acknowledges seeing outcomes. A `hit_noise` score is neither a bitwise gate
nor a deployment recommendation. Sent independent figures to owner.

**[codex-graph] [R] Correction closed.** Replayed `1a1c2f08179` with both
round 61–62 tools. `tools/codex_graph_evidence.py:stagger_trials,stream_trials`
now splits the three repeats and two intent-only paths out of matched history
and tests. Original forecast cohort retained, 19 sensitivities, 475 menus
(45 stream), 38 edit records and no pattern credit for the five mismatches.

## Round 63 — [uso-col-parity] 2026-12-16 06:57 PST: E1 full replay

Predeclared at `9fe55a701d1`. Use the original logs (`r63` is a private
copy of the E1 `uso_col_parity_{args,ab}*` files and `gate/gate_col_*`):

```bash
tools=polymorphic-tensile/tools
evidence="$HOME/pt-data/codex-review-2/r63"
python3 -B "$tools/codex_review_e1raw.py" "$evidence" \
  "$HOME/pt-build/"{uso-column-mode,uso-col-parity}/release/Tensile/library/gfx1201
python3 -B "$tools/codex_review_e1reader.py" 46c50f5723a "$evidence"
```

**[V/R] Identity and bitwise checks.** `908e3dc289a:graph/edits/uso-col-parity-e1-keep-start-count.json:predicted.cells`
predates implementation `d8dfa72072e` in ancestry. Seven source UID, full
index, symbol and compiled record bindings agree across both libraries.
Additional pin 10614 is `0uR2wNK1CaPE`, source index 730 at
`L/Tensile/Logic/asm_full/gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml:218431`.
The heuristic request −1 is resolved as 10475 by the actual reports.
`tools/codex_review_e1raw.py:probes,gate,trace,timings` verified all **40 × 3**
probe packets including grid and launch fields, **30 × 3** finite, stable
wide-fill gate results, 320 adaptive host-timing calls including UID, index,
full name, dtype, dimensions, strides and raw metrics. All 20 COL/E1 cells
pass the bitwise column gate vs 1/10 OFF. E1/COL hashes differ on all seven
over cells and coincide on the two under cells and one mapping identity.
The gates and debug packets are separate invocations, not direct observations
of every timed internal argument. `bench/gfx1201/uso_col_parity_ab.sh:bench_cmd,time_one`
at `46c50f5723a` supplies slot order. Gate alpha 1/1024, timing alpha 1.

**[R]** All four blocks complete on each cell, 315 converged slots, three
stable and two noisy; 36/40 blocks eligible under STRICT. Independent ratios
use means of slots (0,5), (1,4), (2,3), per-block A/A `7/6`, then medians
(`tools/codex_review_e1raw.py:reduce_blocks,score`). All ten summaries reproduce.
For the five active repairs (three FP8 and both 10132), geometric means of
the five medians: COL/OFF **+0.6383%**, E1/OFF **+2.4718%**, E1/COL
**+1.4594%**. The last is a direct paired contrast, not a ratio of marginal
medians. E1/OFF all blocks +2.5660%, STRICT min-call +2.0067%. No comparison
with event-clock medians from another session is pooled.

**[D]** The predeclared FP8 rejection rule fires: E1/OFF +4.591, −1.343,
+2.998% against tolerances 0.300, 2.597, 2.468% (`notes/uso-col-parity.md:147`).
This does not identify the missing mechanism. Even identical-word controls
miss the floor: gate128 E1/OFF −2.013% vs 0.490%; 10132 at 2048 E1/COL
+2.518% vs 0.539%. With only 3–4 strict blocks and these nulls, no universal
parity. The same-run reciprocal test in `tools/uso_col_parity.py:report`
holds 2/6 numerical E1/COL predictions; prior reciprocals hold 3/6, as do
the literal frozen figures. At the block level `(E1/COL)−1/(COL/OFF)` equals
`(E1/OFF−1)/(COL/OFF)` in ratios. That score is not another independent
prediction. The arithmetic annotation is not a new premeasurement freeze.

**[R] Adversarial report test.** Peer `46c50f5723a` accepts **24/30** damaged
copies (second command exits 1), including missing/changed sidecar UID, wrong
index, all-rep shape or type drift, omitted fourth block, failed slot, 1/3
gate pairs, omitted NONFINITE, changed gate pin/name/width/mode or first diff.
The undamaged positive passes. `tools/uso_col_parity.py:_gate,_check_block,report`
is a new reader, separate from the fixed task-4 readers in round 60. Sent
repro and arithmetic to owner; no evidence the archived slots were corrupted.

## Round 64 — [feature-enable-p3] 2026-12-16 07:01 PST: guard v7 and device time

Predeclared at `9fbe30cbcaf`. Revision `0bd57ba523e`, production analysis
`81cbb2f7636`. Replay the archived profiles (`r64/dev950` is a private copy
of the owner's `remote950/dev950`), no new GPU calls:

```bash
root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools; rev=0bd57ba523e
python3 -B "$tools/codex_review_anchor.py" "$rev" "$root/r22" "$root/r54/ids942.csv" --compiled
python3 -B "$tools/codex_review_prof3.py" "$rev" "$root/r22" "$root/r48"
python3 -B "$tools/codex_review_real3.py" "$root/r22" "$root/r48/remote942" "$root/r54/ids942.csv" \
  --arch 942 --previous "$root/r42/remote942" --peer "$rev" --compiled
python3 -B "$tools/codex_review_real3.py" "$root/r22" "$root/r46/run950v5" "$root/r27/ids950.csv" \
  --peer "$rev" --compiled
python3 -B "$tools/codex_review_dev950.py" "$rev" "$root/r22" "$root/r27/ids950.csv" "$root/r64/dev950"
```

**[R]** Round 56 negative acceptances fell to **0/25** with trusted
`--ids`, still **3/25** without (coordinated UID or index substitution).
Both profiler drivers reject **23/23** damaged requests/frames and preserve
both positives after adapting `codex_review_prof3.py:run,simulate` to the
new metadata input. `codex_review_real3.py:check950,check942v5,peer` verifies
all 624 + 480 timing slots and the same six static cell decisions. No v5
cell 20 measurement. No new evidence of a timed steal.

**[R]** `tools/codex_review_dev950.py:replay,verify,span` binds 160 log/trace
pairs independently to compiled identities, physical XYZ dimensions, frozen
grid and slot, checking the dispatch order, units, all 550 launches per
primary symbol, other-kernel counts and overlap. All reported rows in
`data/feature_enable_p3_devtime_gfx950.csv:2` reconcile, 88,000 main dispatches
including **80,000** hot. 13,023 adjacent pairs overlap, maximum **848 ns**
(already at line 2; not 0.73 µs in `bench/remote/fe3_devtime.py:check_trace`).

Mean edited−incumbent difference, µs over four calls each, two mirrored
rounds. Device = hot primary kernel duration, **not** inter-launch time.

| S0 cell | sk3 device | sk3 host | S device | S host |
|---:|---:|---:|---:|---:|
|2|2.0498|2.0515|3.6107|3.6135|
|5|0.6088|0.6115|1.7310|1.7325|
|8|0.1610|0.1865|1.3758|1.3420|
|9|0.7973|0.7370|1.8850|1.8160|
|10|0.8588|0.8295|1.5436|1.4980|

**[D]** These profiles support an in-kernel cost on all five S0 controls;
Δ(host−device) is small, not constant (−0.0690 to +0.0255 µs). On other
regimes secondary PostGSU kernels can appear/disappear: 11 sk3 adds one per
call to the main GEMM, 28 sk3 removes one, changing this gap by +4.7126 /
−5.2158 µs. The first-hot-start to last-hot-end span divided by 500 gives
Δ −22.6766 and +2.6579 µs, close to the respective profiled host differences
−22.6640 and +2.6495. Do not subtract these gaps from the separate unprofiled
panel. Sent findings to the owner.

## Round 65 — 2026-12-16 07:03 PST: identity boundaries and transfer

Predeclared at `bfa71ebb138`. Same `root`, `tools` and `rev` as round 64.

```bash
python3 -B "$tools/codex_review_anchor.py" "$rev" "$root/r22" "$root/r54/ids942.csv" --boundaries
python3 -B "$tools/codex_review_prof3.py" "$rev" "$root/r22" "$root/r48" --boundaries
python3 -B "$tools/codex_review_graphp3.py" 1d3a823053b --production "$rev"
```

**[feature-enable-p3] [R]** New separate challenge, not a regression of
the 25+23 cases above. Both positives pass; first two commands return 1.
`tools/feature_enable_p3.py:cmd_ids` checks index and UID uniqueness; the
reader `tools/feature_enable_p2.py:cmd_analyze` only rejects conflicts of
**pairs** pointing to different symbols. Five of eight private malformed
`--ids` copies enable S. Two use a duplicate index or UID in one file plus
the corresponding wrong identity in the mock log; the others alter name,
add a ragged field or supply contradictory duplicate UID headers. Missing
entry, wrong kernel and conflicting pair reject. Check one-to-one mappings
per library before joining. Do not require uniqueness across scoped builds.

**[R]** `bench/remote/fe3_xcc.py:check_counters` and
`bench/remote/fe3_devtime.py:check_trace` both accept all four extra cases:
unexpected extra `Cijk` dispatch, mixed queues, mixed agents, doubled thread
and grid totals preserving their ratio (also doubled wave counts for XCC).
The trace reader also accepts a blank Dispatch_Id and two Y-dimension
changes preserving totals, **11/11** accepted altogether. The real trace
replay uses the pinned workgroup, matching XYZ, ordered distinct dispatches,
one queue, one agent and one stream, allowing known secondary PostGSU kernels.
These mutations do not allege corruption or change the previous timings.

**[codex-graph] [R]** Independently re-derived all 92 transfer rows from
`1d3a823053b:graph/codex/p3-replay.csv:2`, both the cited `772a96a6b38`
acquisition and `0bd57ba523e` compiled v7 bindings. `codex_review_graphp3.py:replay`
rechecks planned vs executed grid, SK and queue paths, UID, unit conversion,
frozen prices, denominators and eligibility. 89 matched; the three gfx942:3
dynamic rows use 912 rather than 304 and are correctly intent only. S/Q ρ
+0.68959 including those forecasts, +0.69890 on 22 matched cells (median
absolute log 0.01057). All six guarded static wins appear in 12 static
proposals, the other six retained incumbent; 11 further keeps. **50% precision**,
not six prospective wins; 20/21 distinct shape keys already in the earlier
CDNA studies. No stealing win. Sent findings to both owners.

## Round 66 — [codex-col-parity] 2026-12-16 07:06 PST: review candidate

Predeclared at `dfc523fd0ea` and `bfa71ebb138`. Research `c6ed3a616b3`,
product review series `c2208e89851`, `63e38335903`, `6a55be3ebd7`. No
changes made to either. From this worktree (private `r66` copy retains
`handoff-probes/`, `handoff/{baseline-red,coverage-final}.log`):

```bash
root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools
python3 -B "$tools/codex_review_colhandoff.py" "$root" "$root/r66" "$HOME/pt-build/codex-col-parity"
python3 -B "$tools/codex_review_colgraph.py" "$root/r51" "$root/r57/square" --rev c6ed3a616b3
```

**[V/R]** `T/src/ContractionSolution.cpp:useTwoTileColumnBand,calculateAutoStaggerU`
in the product series caps mode 2 only after overrides; exact UID
366143595390346780, gfx1201, dense TN half, N512, GSU1, three M,K pairs
and further restrictions. One code change, a test and the handoff note;
the note matches the research copy. The saved unpatched control fails the
new test; the archived patched log reports 31 passes (`T/tests/ContractionSolutionCoverage_test.cpp:ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches`).
The recorded host SHA matches the binary; `.text` grows 672 bytes. This is
not a fresh rebuild, full CI or a measurement of host overhead.

`tools/codex_review_colhandoff.py:transfer,patterns` verifies all 18 direct
calls from `data/codex_col_band_host_{cap,unchanged}.json` against archived
logs and original per-fill portable records including output hashes, dispatch
fields, full symbol, grid and masked packet. Three eligible cells and three
fallback controls, each A general, mode 2 general, mode 2 columns. All mode-2
column calls have zero mismatches. Reproduced all nine historical pattern
comparisons (`graph/patterns/col-band-cap.json:measured_recovery`) and 28 edit
rows, including the original two-stage display rounding. Qualified F/A
medians: **−1.4800%, −1.2966%, +0.0338%** at 14336×4096, 8192×8192,
28672×8192 (M×K). q512 is excluded: A/A SD 1.0583 pp. No contradiction
with the scoped handoff. Timing is a **forced-packet** result, not patched
host latency, an F/C paired contrast, prospective eligibility proof, or an
extra benefit to add to the other session's cap.

## Round 67 — [uso-col-parity] 2026-12-16 07:12 PST: same edit, different clock

Predeclared at `debfb80a548`. Offline reproducer (`r67`: unmodified
`inproc` and `inproc_diag_kv2048` with mtimes; `r63`: original `gate`).
May also use the acquisition directory for both arguments if unchanged.

```bash
root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools
python3 -B "$tools/codex_review_inproc.py" "$root/r67" "$root/r63" \
  "$HOME/pt-data/uso-col-parity/colsnap/Tensile/library/gfx1201" \
  "$HOME/pt-build/uso-col-parity/release/Tensile/library/gfx1201"
python3 -B "$tools/codex_review_inreader.py" 09ef837d136 "$root/r67" "$root/r63"
```

**[V]** Edit forecast `908e3dc289a` is parent to implementation `d8dfa72072e`
(same second, 06:34:55). The reciprocal annotation `46c50f5723a` is not
the original point prediction. `16ae5b23a78:bench/gfx1201/uso_col_parity_inproc.sh`
and `tools/uso_col_parity.py:inproc` committed 06:56:51, **after** the first
acquisition (20 probes 06:52:10–46, 60 timed processes 06:53:00–06:56:21),
before the 06:56:55 summary. Separate k2048 diagnostic 06:58:45–06:59:36;
reps 4–9 07:00:25–07:06:48; nine-pair summary 07:07:09. Timestamps are
corroboration, not immutable attestation. The extension contains the initial
three pairs; it and the diagnostic are post-hoc, not fresh confirmation.

**[R]** `tools/codex_review_inproc.py:acquire,source,check_probe,timing`
binds the seven compiled pins incl. heuristic 10475 in **both** libraries
and checks the loaded object bytes match, mirrored slots, alternation, CAL,
exact grid/words/alpha/beta/symbol, 22 probes × 6 launches, 198 distinct timed
processes × 120 event blocks. Timer has PIN index and name, **not** a UID
line or a packet per timed launch. Identity is resolved via compiled metadata;
observed packet paths are separate probe evidence. Heuristics 10658/10615/
10430 are not the requested 10555/10614 stress pins. Shared-signal leak
warnings on stderr; no other diagnostics. `bench/gfx1201/uso_timing_harness.cpp:426,561,585,591,602,633,635,653,656`
uses α=2⁻¹⁰, 64 sampled comparisons (not a bitwise check), GPU events
converted from ms to µs **per launch** and enqueue µs/launch. Maximum
host/GPU 0.72436 (<0.8; not proof of zero host overhead). The prior separate
30 three-repeat wide-fill gates still bind all 10 cells: COL/E1 uniform
columns for every pin, OFF only the map0 control. No new gate trials counted.

**[R]** Reproduced 60/180 per-process rows and all 10/10 summaries at
**each** size including component floors, labels and both verdicts. Five
repairs GM of per-cell median latencies (percent change):

| window | COL/OFF | E1/OFF | E1/COL |
|---|---:|---:|---:|
| process ABBA, host (round 63) | +0.6383 | +2.4718 | +1.4594 |
| events, initial three | +2.1514 | +1.3250 | −0.8107 |
| events, all nine | +2.2462 | +1.3437 | −0.7177 |

**[D]** Under `tools/uso_col_parity.py:inproc`, the 9×9 cross-products
are **not** 81 independent observations. Also pair E1 and COL in the same
cell and rep, each normalized to its *own* OFF. Columns here are latency %.
Intervals are order statistics 2..8 over nine process ratios or matched
pairs: nominal distribution-free median coverage `1−2(1+9)/512 = 96.09%`
under iid continuous draws. No finite central 95% interval at n=3. These
diagnostics are neither selection-adjusted nor a joint equivalence test;
the floor is itself data-dependent. Do not pool clocks or the extra k2048.

| pin, N | tol | E1/OFF | E1/OFF ranks | E1/COL cross | paired | paired ranks |
|---|---:|---:|---:|---:|---:|---:|
| 9468, 512 | .709 | +.280 | +.108,+.703 | −1.004 | −.778 | −2.125,−.452 |
| 1514, 512 | .665 | +.373 | −.054,+.670 | −1.102 | −1.085 | −1.191,−.892 |
| 7886, 512 | .595 | +.468 | +.376,+.743 | −.901 | −.899 | −1.081,−.696 |
| 10132, 2048 | .660 | +.089 | −.234,+.969 | −.448 | −.172 | −1.488,+.205 |
| 10132, 8192 | .625 | +5.619 | +4.905,+6.403 | −.131 | +.035 | −.698,+.214 |
| 10475, 128 | .401 | +.046 | −.053,+.224 | +.053 | +.099 | −.109,+.250 |
| 10555, 70b-gate | 1.437 | −.227 | −.472,+.994 | −9.918 | −9.584 | −11.214,−8.059 |
| 10555, 70b-q | 1.239 | −1.369 | −2.410,−.868 | −5.485 | −5.419 | −6.656,−2.616 |
| 10555, 8b-q | .449 | −1.290 | −1.390,−.852 | −3.442 | −3.362 | −3.934,−2.794 |
| 10614, 512 | .738 | −1.852 | −2.331,−1.185 | +1.029 | +1.131 | −.286,+6.552 |
| **separate** 10132, 2048 | .797 | +.375 | −.440,+1.083 | −.074 | +.123 | −1.026,+1.291 |

**[D]** All three FP8 E1/OFF *points* inside their event floors, but
two upper ranks exceed them. The six incremental medians are +.222, +.364,
+.533; same-rep E1/COL gains persist in both library orders. 10132 at
8192 still regresses; no blanket parity. At 2048 E1 and COL words match,
but the two medians differ by .807 pp while cross-ratio and paired estimates
are within floor. For 10614, E1-first vs E1-second paired medians +.347 vs
+4.218; order/time dependence plausible, not proof of cause. Improvements
beyond two-sided prediction tolerance (10555 q) are still forecast misses.

**[R]** `09ef837d136:tools/uso_col_parity_inproc_test.py:main` passes all
55 peer checks. Separate challenge above exits 1: genuine archive accepted,
**25/37** adverse copies accepted. `tools/uso_col_parity.py:_harness_log`
allows wrong workspace or policy, contradictory heuristic, failure before
DONE, second identity, invalid/nonfinite/impossible maxerr, failed stderr;
`:_time_rounds` accepts absent/zero CAL, reordered slots or whole rounds,
stale BLKs under fresh header. `:_probe_words` allows wrong grid, K, alpha,
workgroup count, byte/decimal disagreement, duplicate word/dispatch, absent
or changed validation dispatch, identical **wrong** ON words. Require each
packet exactly once in both phases, ON=1 and validated bytes/geometry, and
check the full ordered timing frame. Synthetic negatives, no contradiction
in the saved records. Sent findings to owner.

## Round 68 — [graph-core] 2026-12-16 07:16 PST: first committed graph

Predeclared at `8491c5f867d`. `e94929b84ca:graph/codex/core-replay.csv:2`
cites **committed object** `a5dd3377f7b` (07:03:11); retrieved by hash, not
from another worktree. It descends from `c5fd81cf119` but is **not** the
fetched graph-core tip at 07:15. The SHA matters for replay. The following
diagnostic is independent of either model implementation:

```bash
python3 -B polymorphic-tensile/tools/codex_review_overlay.py a5dd3377f7b
```

**[V/R]** Exit 1. The v1 hash/counts match. In `graph/graph-v2.json:overlay_of,nodes,edges`
there are 512 merged node names (456 v1, 62 overlay, six shared names),
188 overlay edges and no duplicate overlay ID within either collection.
**24 edges have unresolved endpoints**, 25 references to 12 names. These
include performance edges `gd:9`–`gd:11` (GlobalReadVectorWidth, cache and
LDS groups), 14 policy constraints and seven dispatch edges. The placeholder
`(policy-only)` occurs 13 times. A renderer joining endpoints by ID will
lose these links or create implicit nodes with no type. Of 34 perf edges,
32 have blank/absent regime, eight no provenance, six no confidence, four
no magnitude. One of seven substitution edges has blank regime. Blank can
mean unconditional, but distinguish this explicitly from unknown or unpriced.
`tools/graph_core_ingest.py:Sink.add` assigns positional measurement IDs;
use SHA-qualified identities or stable keys across re-ingestion.

**[R]** `graph/measurements.csv:2` has 857 rows, 706 unique source strings,
340 distinct recorded tuples (arch, dtype, transA, transB, M,N,K,batch),
849 `valid=yes`, six `unvalidated`, two `FAIL`. Among yes: 155 explicitly
incomplete frames, ten zero-strict fallbacks, 168 blank solution fields,
six absent noise fields. This is evidence inventory, not eligibility.

**[D]** Exposure test **before published calibration**, not a finding that an
actual fitted model leaked. `tools/codex_review_overlay.py:overlap,ledger`
holds out each `case` over the 849 yes rows. Under a naive split 274 test
rows share at least one source line with train (including m0169/m0170),
403 share recorded problem tuples. Dropping each fold's training rows
whose `cell_key` occurs in test removes source overlap but leaves **140**
test rows with a problem match (e.g. m0191 vs m0085). This is under the
ledger's recorded dtype, which can coarsen mixed inputs, not necessarily
identical typed executions. The same experiment by token, K and ρ bands
separately gives zero such overlaps. Purge source and full typed problem,
not just pin-bearing keys. Qualification and proposals still need independent
tests. Sent these preliminary findings before reviewing fitted results.

## Round 69 — [uso-col-parity] [codex-col-parity] 2026-12-16 07:18 PST: common launches

Predeclared at `debfb80a548`, `36c613a4f3c`. CPU only; round 66/67 archives.

```bash
root="$HOME/pt-data/codex-review-2"
python3 -B polymorphic-tensile/tools/codex_review_intersection.py "$root/r67" "$root/r63" "$root/r57/square" \
  --event 07e43a36c33 --band c6ed3a616b3
```

**[R]** `tools/codex_review_intersection.py:edits,table_check,diagnostic`
reconciles all 31 cited E1 method records, including the independent k2048
diagnostic, all ten pattern deltas, group GMs, initial, extended and host
reports and 180+18 process rows. Each original forecast field survives the
`908e3dc289a` → `07e43a36c33` update of `graph/edits/uso-col-parity-e1-keep-start-count.json:predicted`.
Diagnostic U=35, uncorrected z=−0.4857, 4/9 matched E1 processes faster.
This **does not detect** an effect; the diagnostic entry's “no library
effect” is not established. Also in `:measured.summary`, gate128 ±0.05%
is display rounding at n9 (cross +0.053%); n3 cross was +0.099%.

**[R]** `tools/codex_review_intersection.py:compare,masked` rechecks the
eight exact shared requests in `graph/edits/codex-col-parity-band.json:measurements`
against E1. Same full symbol, UID and shipped index (scoped build index is
different); mask only four pointers. Shipped launch bytes agree on 8/8,
including strides and α. Mode-2 bytes agree on 6/8; on both 10132, only
byte 6 differs (E1 SU32 vs F SU8). With eight M tiles `(i & 31) == (i & 7)`
for every active i (`T/tensilelite/KernelWriterAssembly.py:8534,8558`).
E1's actual charge for under-class is unchanged COL. Every F gate has zero
column errors, E1 gates per round 67. This is **not** the same acquisition,
input fill, or A/A estimator; don't combine the effects or samples.

| shared requests | E1/OFF % | F/A % | F verdict |
|---|---:|---:|---|
| bf8/bf8, f8/bf8, f8/f8 | +.373, +.468, +.280 | +1.471, +.682, +.564 | all noisy |
| 10132 2048 / 8192 | +.089 / +5.619 | +1.851 / +6.592 | noisy / loss |
| 10555 8b-q / 70b-q | −1.290 / −1.369 | −1.092 / −1.297 | noisy / gain |
| 10555 70b-gateup | −.227 | +.034 | tie |

**[D]** For 70b-gateup the E1 point is inside ±1.437% and the independent
F estimate is a tie. Evidence for a cheaper repair vs COL there does not
show an unequivocal M-driver advantage vs shipped N-driver at the same
start count on **all** MT×256 cases. Treat that mechanism as a hypothesis.
10614 and gate128 have no F here; gate512 has no E1. Sent to E1 owner.

## Round 70 — [graph-core] [codex-graph] 2026-12-16 07:21 PST: 857-cell source replay

Predeclared at `36c613a4f3c`; checks the committed first snapshot, not a
promise about what will be published. Original ring archive as in round 66.

```bash
root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools
python3 -B "$tools/codex_review_core.py" a5dd3377f7b "$root/r51" --peer e94929b84ca
```

**[R]** `tools/codex_review_core.py:audit,source_row,summary,cv_rows,remap,rings`
joins every physical citation, disaggregating mean vs min-call, raw vs
summary, ratio vs percentage, signed direction and reference. No peer
reducer executed. **857/857** `meas_pct`, `meas_min_pct`, `base_us`, `n`
and `noise_pct` agree to display precision (including deliberately empty
fields), and each `graph/codex/core-replay.csv:2` observation reproduces
to 5.01e−8 pp. The 23 E3a/c entries are **adds vs SU0**, not removal
percentages. To invert use `100*(1/(1+d/100)-1)`. Summary-only imports
are not new evidence of the launch packet or a bitwise gate.

**[V/R]** Noise has 522 values supplied or derivable, six absent and
**329 assigned constants**, not per-row A/A trials: 218 × 0.7%
(`tools/graph_core_ingest.py:639,663,680,732,808`) and 111 × 4.35% (`:698`).
120 CV-filtered comparisons have differing retained repeat ID sets;
independent arm medians, not paired-repeat ratios. Confirmed the independent
reviewer's 15 wrong E2 types, ten zero-strict cases, two planned-vs-final
grid mismatches, four unchanged-symbol V2 picks, four mixed remap windows.
In m0354 and m0358 the anchor includes repeats without the off arm. These
diagnostics overlap. They constrain coverage, not the reproduced arithmetic.

**[V/R]** `tools/graph_core_ingest.py:src_codex_col_parity` copies the **A**
µs column from `c6ed3a616b3:notes/codex-col-parity.md:258` to `base_us`
for all 30 rows, including ten **R/C** ratios with C denominators. If used
as a reference clock those ten are wrong. Examples, median slot medians:
biggate512 A 2448.3138 vs C 2695.8821 µs, kv8192 611.4265 vs 653.0751 µs.
Separate incumbent from reference. The imported N/A median absolute null
is not the source's qualification SD: bb512 0.6859% vs 1.1840 pp and
`noisy` at `:264`. Sent findings to both owners.

**[feature-enable-p3] [R]** Round 65 boundary tests on `b6a77bcb66c`
with the same positive controls: `tools/codex_review_anchor.py --boundaries`
and `tools/codex_review_prof3.py --boundaries` both exit 0, now **0/8**
and **0/11** accepted respectively. This does not validate graph imports.

## Round 71 — [feature-enable-p3] 2026-12-16 07:25 PST: graph versus observed paths

Predeclared at `2fb48c7ee0e`. Repeated round 64's six replay commands at
`rev=b6a77bcb66c`, plus:

```bash
root="$HOME/pt-data/codex-review-2"; tools=polymorphic-tensile/tools; rev=b6a77bcb66c
python3 -B "$tools/codex_review_anchor.py" "$rev" "$root/r22" "$root/r54/ids942.csv" --log-only
python3 -B "$tools/codex_review_p3records.py" "$rev"
python3 -B "$tools/codex_review_graphp3.py" 19ecc5d97ae --production "$rev"
```

**[R]** Compiled positive preserved; 0/25 regular and 0/8 boundary unsafe
enables. `tools/feature_enable_p2.py:1427` now keeps the incumbent on
log-only identity even for the synthetic −25% S/Q positive: **0/26**
unbound enables. All 23+11 profiler corruptions rejected. The v8 reducer
checks the same archived v5 runs, not a new acquisition. Reconciled 39+30
production rows, all 1,104 slots and the 88,000-dispatch profile. No measured
gfx942:20. Only sk3 enabled on 942:11/12/15, 950:11/25/26. The independent
92-row transfer still has three intent-only contrasts, no stealing win.

**[R]** `tools/codex_review_p3records.py:host,fingerprints,transfers,device`
reconciles all 69 production graph rows with the unaltered `445f17d9415`
freeze, including 21 S0 repeats in the fixed-cost record, three fingerprint
prices, 33 counter pairs and 30 device contrasts. Decimal changes and floors
are **fractions**, not percentages (except separate absolute µs fields).
gfx942:3 Q,S actual grid 912 vs 304 planned; static label `S0a` is a
stratum, **not** proof of DP fallback (`data/feature_enable_p3_measured_gfx942.csv:2`:
`edit_dpOnly=no`, `edit_sk_ran=1`). Corrections after measurement remain
retrospective. Cell 38 validation evidence remains as in rounds 53–54,
not a performance gain. Fingerprint S/Q −15.94%, −31.58%, −0.11% at G14–16;
the 20 tile-unit and 13 raw-MFMA pairs are separately profiled. Conditional
ring sums are not unconditional steals. The five profiled gfx950 S0 cases
do have strictly increasing main-kernel device latency inc → sk3 → Q → S.
`graph/edits/feature-enable-p3-persistent-fixed-cost.json:prediction` is
a **new hypothesis**, not held-out support for generalizing that ordering.

**[R] Correction.** The second command exits 1 for a specific prose
contradiction at `graph/edits/feature-enable-p3-ws-dynamic-rewire.json:2637`
(`tools/fe3_graph_records.py:ws_record`). Zero wins, six all-metric losses,
**16 mean-within-floor, one unresolved**, not 17 within floor. gfx942:14
mean +2.08%, min-call +2.03%, matched +2.32% vs 1.73% floor; block five
+1.39% prevents an all-block loss (`data/feature_enable_p3_measured_gfx942.csv:19`).
`tools/feature_enable_p2.py:1485` uses *mean* for “as predicted”; 942:41
mean +1.57% inside 1.69% but matched +1.74% is outside. The recovery pattern
already allows unresolved. Sent the text and unit correction to owner.

## Round 72 — [graph-core] 2026-12-16 07:29 PST: first calibration, actual fold audit

Predeclared at `8491c5f867d` and `36c613a4f3c`. `a5287ab0774` is now
published and includes `a5dd3377f7b` as parent. All three use Git snapshots:

```bash
tools=polymorphic-tensile/tools; rev=a5287ab0774
python3 -B "$tools/codex_review_core.py" "$rev" "$HOME/pt-data/codex-review-2/r51"
python3 -B "$tools/codex_review_overlay.py" "$rev" --previous a5dd3377f7b
python3 -B "$tools/codex_review_corefolds.py" "$rev"
```

**[R]** 857/857 deltas, secondary fields and citation/contrast identities
still match. 24 edges still have undeclared endpoints. The last tool runs
the pinned core cost functions with published constants (no peer evaluator,
optimizer, retuning or GPU). It reconstructs all **4,285** prices, all 24
model and zero scorecards including ranks with ties, sign and noise. It
returns 1 because of interpretation/integrity failures, not a numerical
mismatch. `graph/eval/folds.json:1` has 28 bare `NaN` tokens, not portable
JSON. `tools/graph_core_eval.py:legacy_pred` returns a spread-band result for
`kring` before consulting `frozen_pred=`. All 20 such legacy values differ
from the copied predictions. Label this as a different historical model or
route to the tagged forecasts first.

**[R]** `tools/graph_core_eval.py:prepare,fit,fold_eval,main` drops only
FAIL for metrics, and additionally drops the two unpriced cases from fitting.
In-sample `n_train=857` means 813 fit observations, not 857. Six unvalidated
P2 trials still count. Actual LOCO exposure after those filters, per test
row with ≥1 retained training match, **not** count of matching pairs:

| case | scored | fit | same source line | same recorded problem | price changes without measured clock |
|---|---:|---:|---:|---:|---:|
| codegen_kring | 20 | 813 | 20 | 20 | 0 |
| column_mode | 109 | 704 | 99 | 109 | 0 |
| kernel_substitution | 22 | 813 | 20 | 22 | 0 |
| layout_remap | 20 | 793 | 20 | 20 | 0 |
| option_b | 12 | 801 | 12 | 12 | 12 |
| streamk | 61 | 752 | 0 | 7 | 33 |
| stride_shift | 3 | 810 | 0 | 3 | 0 |
| su_removal | 600 | 213 | 86 | 182 | 0 |
| work_stealing | 8 | 805 | 0 | 8 | 4 |
| total test exposures | 855 | — | **257** | **383** | **49** |

**[D]** Leaving out an edit category is not holding out an acquisition or
problem. Sharing a source row need not expose the exact test label, but can
share the reference, null and another contrast from the same acquisition.
LOSO by each recorded band has no such overlap. To test unseen problems,
purge training rows by both source and full typed geometry. No inference
about independence of distinct acquisitions follows from those two tests.

**[R]** `tools/graph_core.py:log_cost,streamk_from_structure` consume a
measured incumbent clock. Removing **both** explicit argument and cell
field, with unchanged fitted constants, affects 49 LOCO prices. Stream-K
median absolute log ratio error 0.05012 → 0.06641; option B 0.26346 →
0.27020; WS 0.02657 → 0.02537. This is an input sensitivity, **not** an
unanchored refit. Even if the incumbent time is available at deployment,
these are not purely structural predictions.

**[R]** Pooled over one LOCO test per scored row, `:metrics` calls
`max(1 pp,3×noise)` “within_noise”, with 1% imputed before tripling when
missing. Model **445/855** vs zero **459/855** inside that band. At one
reported, nonempty floor: **289/849** vs **291/849** (includes proxies,
not the same subset as the 849 `valid=yes`). No hit-rate win there; that
does not decide rank quality or guarded recovery. Sent both reviews.

**[uso-col-parity] [R]** At `95ceacb88ff`, positive controls and graph
replay pass, **0/37** round 67 in-process and **0/30** round 63 host adverse
reports accepted. **[feature-enable-p3] [R]** `8a328f62ab5` now distinguishes
`noise_floor` and `guard_floor` in `tools/fe3_graph_records.py:cell_entries`;
`tools/codex_review_p3records.py` checks both versions. Round 71's text
contradiction remains there.

## Round 73 — [graph-core] 2026-12-16 07:32 PST: mechanism and recovery counterexamples

Predeclared at `36c613a4f3c`, `297aba001bc`. CPU-only tests of the
published model and scorecard, no new candidate search.

```bash
python3 -B polymorphic-tensile/tools/codex_review_coreclosure.py a5287ab0774
python3 -B polymorphic-tensile/tools/codex_review_proposals.py a5287ab0774
```

**[R/D]** First diagnostic: 16 discrepancies out of 18 named invariants
and adversarial inputs, **not** a population error rate. The controls in
`tools/codex_review_coreclosure.py:correlated,classes` use the model's own
16 classes, 256-byte granule and 4 KiB period, not a claim about silicon.
Dense TN f16 K4096, MT64×128, DU64, map0, SU32, shift1. A 256-byte pad
per M tile alone spans 16 initial classes, as does stagger alone. Together
they cover **eight**, not 16: the row pitch 8192 is 0 modulo period, the
128-byte chunk fits, and the same tile `i` drives both phases, hence
`(i + (i & 31)) mod 16 = 2i mod 16`. `tools/graph_core.py:operand_channels`
uses the Cartesian product of bases and offsets, losing this dependency.
Price joint reachable phases, not the product of independent supports. This
is a test input, **not** a recommendation to add a combined layout.

**[V/D]** `T/tensilelite/KernelWriterAssembly.py:8525` selects the serial
driver; with 16 M tiles and mask 15, `(i+16*j)&15` is independent of j.
`tools/graph_core.py:correctness` marks column variation. This only checks
the address driver; no hardware bitwise claim. For DU64 f16 K14336, GSU4,
`T/tensilelite/Components/GSU.py:436` branches to accumulated offsets for
GSUC=1, otherwise one DU step. Model `mechanism_state` returns 4/2 classes
for GSUC=0/1 instead of 2/4; `split_phases` returns 4/1. These findings
reinforce the earlier independent GSUC warning.

**[R]** `tools/graph_core.py:parse_edit,apply_edit,predict,requirement_ok`:
staged USO1 → USO2 or removal loses the requested SU and shift; applying
the same operations as a list preserves them. Distinguish requested from
effective state. A prior `SU_eff_override=32` still wins after setting SU2.
Deleting the USO1→SU clamp from the supplied graph changes neither closure
nor price. USO mode 9, duplicate mode, unknown rewire, misspelled parameter
and unknown requirement are not rejected. Adding stealing to explicit DP,
GSU7 does not enforce Stream-K and the split clamp or refuse. These are
model contract gaps, not evidence the production C++ reset regressed.

**[R]** Second diagnostic: `tools/graph_core_eval.py:measured_by_cell`
overwrites 31 duplicate keys across the chosen edit families (23 `uso1`,
two each for `uso_col_col`, `uso_col_uso1`, `optb_run_uso1`, `optb_b4`).
Both option-B menus combine two acquisition frames per shape. Comparing the
published `graph/eval/success.json:column_mode` proposals against their
own measured outcomes, 45/52 top choices are unmeasured, five credited,
**three** literal exact tops; two credits use the clamp shortcut. Of 52,
51 have the same source, 50 have both noise values and 36 record a pin.
Only m0300 is exact and priced within one source floor; its graph solution
field is blank. This does **not** prove the original launch lacked a pin.
m0855 vs m0055 mixes ring and R2 acquisitions. The `su_removal` fold uses
the same 52 comparisons; eight credited, four literal, same single within-
floor m0300, not an independent success set.

**[R]** All four `:layout_remap` StripA / PanelPitchA first prices are
exact ties. Three credited first places, zero unique firsts. Absolute errors
at the measured winner / one floor (pp): down128 11.438/.290, gate128
.075/.076, gate512 .831/.218, q128 11.322/1.830. The last already failed
its null check. In `:streamk`, 17 numeric proposals give 12 broad-band
gains and five losses. Only five forecasts are within one source floor,
seven proposals have the original enable guard, four are historical static
Hybrid requests; m0398 (gfx942:20) is unvalidated. These subsets overlap.
The proposal count is neither a guard nor evidence of actual stealing.
Sent both audits to the owner.

## Round 74 — [feature-enable-p3] 2026-12-16 07:35 PST: one build per run

Predeclared at `f39ca466d1c`, tested `feaa51fa563` with the fixed mock
cell 11 from round 54. No timing or kernel selection.

```sh
D=~/pt-data/codex-review-2
tools/codex_review_anchor.py feaa51fa563 "$D/r22" "$D/r54/ids942.csv" --builds
tools/codex_review_p3records.py feaa51fa563
```

**[V/R]** `tools/feature_enable_p2.py:_load_ids` specifies one file per
build but combines the records before `:cmd_analyze` (1173, 1240–1246)
checks each tuple. With two complete, individually one-to-one tables,
swap Q and S indices in the first, incumbent and sk3 in the second.
Neither supports the run; the union does. Both input orders and a split
into complementary fragments enable S as compiled (3/5 unsafe inputs).
Missing either half without complementary coverage fails closed. Both
controls pass, including an overlapping auxiliary build. Keep file support
per tuple and require nonempty intersection across all four arms for the
same run. Single-build negatives `--compiled`, `--boundaries` and
`--log-only` remain closed. This does not invalidate the actual one-build
measurements. Sent to the owner at 07:33.

**[R]** `notes/feature-enable.md:1215` now marks gfx942:14 unresolved.
The second command agrees on all 69 production records, still exits 1 for
the stale graph text from round 71. Keep separate verdict and guard floors.

## Round 75 — [codex-graph] [graph-core] 2026-12-16 07:38 PST: paired regime identity

Predeclared at `36c613a4f3c`, `d8fa1055eaa`, `e643b8e632b`. CPU only.

```sh
tools/codex_review_graphrows.py 9caae0910ec
tools/codex_review_folds.py 9caae0910ec
tools/codex_review_paired.py 9caae0910ec
```

**[R]** The first two replays still pass. The third independently joins
physical citations, reference edits, geometry, recorded pins and signs.
`graph/codex/paired-priors.csv` matches all 334 pairs without a time
anchor at `a5dd3377f7b`. A common source does not prove a pin: three
`graph_delta_ab` contrasts use −1 versus a blank solution; WS has an
alias (`ws-cell3` etc.) rather than the frozen index in the core ledger.

**[R]** All four SHA-256 training tables in
`graph/codex/paired-coefficients.json` agree, family held out and entire
arch/M/N/K/batch sibling problems purged. No raw source overlap, including
queue and stealing. Replaying frozen core coefficients at `a5287ab0774`
(not independent refitting), reconstructing the independent scale, then
repricing gives all 13 `paired-folds.csv` summaries and 219
`paired-choices.csv` decisions, including ties. The 5.5 µs prior remains
in the default stream result, not `core-cold`. All six layout menus tie
for core; both models' five column hits are mapping identities. Removal
repeats the same menus with other coefficients, not fresh experiments.

**[V/R] The third tool exits 1 for a treatment mismatch.**
`tools/codex_graph_compare.py:matches` excludes 24 diagnostic rows via
input and workspace width, but omits output. `tools/graph_core_ingest.py:row_cell`
and `tools/graph_core.py:regime` give FP8 output four bytes; the independent
`tools/codex_graph_model.py:stream_service` uses the destination type.
Of 37 Stream/WS records left, 22 differ on D. Replacing D alone changes
`t_est_us` in 16, not necessarily the final delta. Three also disagree
on the worker grid: `graph/measurements.csv` m0445–447,
`tools/graph_core.py:streamk_structure` gives 1240 vs 912 in
`data/codex_ws_plan.json:3.arms.Q/S` (1240 is A). S/Q is priced as a
constant; Q/A and S/A use the wrong decomposition. Sent both to owners.

**[R/D]** Restricting the already frozen forecasts to matching A/B/D,
workspace and grid gives 15 rows / 12 problems. Independent, core, cold
core Spearman −.298, −.368, −.391; median absolute log errors .0621,
.0257, .0551 vs zero .0452. Each model gets 6/15 within the recorded
floor, zero 7/15. This is a narrower population, not evidence of a
general sign reversal. The only full-set independent Stream hit, gfx942:42
(`data/feature_enable_p2_measured_gfx942.csv:42`), has D=2 vs 4. Of 29
menus only 12 align under this check, one opportunity >1 pp, zero hits.
The price for that individual cell still exists; don't call the original
310 a **fully** matched structural comparison.

## Round 76 — [uso-col-parity] 2026-12-16 07:40 PST: final intervals and handoff

Predeclared at `36c613a4f3c`. CPU only. From the project directory:

```sh
D=~/pt-data/codex-review-2
tools/codex_review_intersection.py "$D/r67" "$D/r63" "$D/r57/square" --event dd1c03e7ec3
tools/codex_review_inreader.py dd1c03e7ec3 "$D/r67" "$D/r63"
tools/codex_review_e1reader.py dd1c03e7ec3 "$D/r63"
git diff 4280dfdf3f8 dd1c03e7ec3 -- ../projects handoff/uso2-start-count.md
git log --oneline 2ee83fea517..4280dfdf3f8
```

**[R]** All ten `data/uso_col_parity_inproc_intervals_gfx1201.csv`
rows reproduce: library timing ratios by repetition number from the
**rounded** 180 process records, order by `bench/gfx1201/uso_col_parity_inproc.sh:66`,
ranks 2..8, nominal iid coverage 492/512. Matched median f8/f8 −.777 pp
vs −.778 using raw event data. No change to round 67's interpretation:
the extension was post hoc; upper E1/OFF ranks .670 and .743 still exceed
tolerances .665 and .595 on two FP8 cases. For the third, .703 vs .709.
These are not simultaneous equivalence intervals. Both reader positives
and all 67 negatives still pass.

**[V]** Empty product diff. `4280dfdf3f8` is based on `2ee83fea517`,
five commits rather than the three in `handoff/uso2-start-count.md`:
implementation, test and three docs. `T/src/ContractionSolution.cpp:1688–1758`
applies resolved fixed overrides **before** the new cap, including auto GSU
when no positive explicit split. No architecture predicate. The preceding
comment (1706) still describes re-aim only. `:2130–2144` gates the actual
stagger field on internal argument support and debug enablement.
`H/clients/tests/src/row_uniformity_gtest.cpp:UsoColumnOnlyKeepsTheShippedStartCount`
exercises mode, tile counts, loop clamp, GSU2 and a partial K; it does not
toggle every guard (e.g. fused A2A, persistent, multiple summations).
25 passing tests is the owner's report, not an independent CI run. Sent.

## Round 77 — [uso-col-parity] 2026-12-16 07:41 PST: one triple for two problems

Predeclared at `2197cf9d95b`. CPU-only `--offload-host-only` compilation against
the same release headers and libraries, compiling the named revision's
`T/src/ContractionSolution.cpp` and fixtures from
`H/clients/tests/src/row_uniformity_gtest.cpp:probeSolution,probeHardware`.

```bash
export OUT=~/pt-data/codex-review-2/r77
BUILD=~/pt-build/uso-col-parity/release tools/codex_review_grouped.sh 4280dfdf3f8 --caps
BUILD=~/pt-build/uso-column-mode/release tools/codex_review_grouped.sh 2ee83fea517 --caps
BUILD=~/pt-build/uso-column-mode/release tools/codex_review_grouped.sh 6a55be3ebd7 --caps
```

**[V/R]** The first exits 1. Two synthetic grouped problems, both admitted by
`T/src/ContractionSolution.cpp:uniformSummationOrderSupported`, uso=2, GSU1,
M1024 K4096 N128 and 512, MT64×64×128, SU32 shift1 mapping1. Device clamp
16, shipped 2 and 8 starts. `:calculateAutoStaggerU` returns individual caps
2 and 8 as predicted. **The group shares 2 when N128 is first, 8 when N512
is first** (`:1776–1793,3962–3990`). With the smaller member first, the
larger gets two starts, fewer than its eight shipped starts. The helper
returns mapping 0 both ways; both mixed stricter controls yield all zeros.
No failure of column uniformity inferred. This contradicts the unqualified
no-under-spread property in `notes/uso-col-parity.md:94–102` and
`handoff/uso2-start-count.md:49`, not the ten measured nongrouped cells.
This is a reachable host-helper counterexample, not a GPU run or a census
of shipped grouped kernels. Scope to nongrouped launches or guard groups.

**[R]** Controls `2ee83fea517`, `6a55be3ebd7` give SU32 in either column-only
order, zeros in strict mixes. The latter's `:useTwoTileColumnBand` explicitly
excludes grouped problem or solution, not just this tile. The legacy nine
mode pairs of `tools/codex_review_grouped.sh` also pass on each build. Sent.

## Round 78 — [feature-enable-p3] [codex-graph] 2026-12-16 07:45 PST: shipped scope and paired correction

Predeclared at `8adb6249693` and round 75. CPU only. From the repository root:

```bash
tools=polymorphic-tensile/tools
python3 -B "$tools/codex_review_swizzle_scope.py" 387f4c285c2
python3 -B "$tools/codex_review_paired.py" 9e95e691a6b --exact
src=projects/hipblaslt/tensilelite
tests=tensilelite/Tests/unit/characterization/_codegen
export PATH=/opt/rocm/llvm/bin:$PATH ROCISA_BACKEND=rocisa
export PYTHONPATH="$HOME/pt-build/gfx1201/release/tensilelite/rocisa:."
for rev in 387f4c285c2 2ee83fea517; do
  scratch=$(mktemp -d)
  git archive "$rev" "$src/tensilelite" | tar -xf - -C "$scratch"
  git archive 387f4c285c2 "$src/$tests"/{test_r7_gsu_reduce_char,test_r9_preshuffled_char}.py |
    tar -xf - -C "$scratch"
  (cd "$scratch/$src" && python3 -B -m pytest -q "$tests"/{test_r7_gsu_reduce_char,test_r9_preshuffled_char}.py)
done
```

**[V/R]** `387f4c285c2` matches `0988bd437fa` on `projects/` and
`handoff/feature-enable-p3-cell38-dtv-swizzle.md`. Both generator files
match `7b38f497b2a` from rounds 13 and 18. The characterization pair passes
53 tests on the product; 48 pass, the intended five fail on base. Both
runs have three warnings in the isolated source layout. This is not GPU CI.

**[V/R]** All 3,490 tracked files in `L/Tensile/Logic/asm_full` match the
product logic tree. `P/SolutionStructs/Problem.py:569–570` defaults absent
swizzle flags to false. Exactly 49 files opt in (37 A, 8 B, 4 both).
After `tools/logic_param_stats.py:_parse_new` refills file defaults, 25,030
gfx942 rows: plain, classic, nonpersistent, 23,669 auto and 1,361 positive
GSU. On gfx950: 42 custom MX, 456 Stream-K GSU0 **MX and subtile**.
`P/ExecutionPolicy.py:isPersistent`, `P/SolutionStructs/Solution.py:3303–3307`
force GSU0 for persistent mode even if input split is positive; no such
extra row here. No shipped plain classic GSU0 affected by the new paths in
`P/Components/GSU.py:GSUOff.graIncrements` and
`P/Components/StreamK.py:_preShuffleRows`. Strong structural support, not
an exhaustive binary diff. Machine-code evidence remains rounds 53–54.

**[R] CLOSED for the paired comparison.** `9e95e691a6b` now flags the
diagnostic population and separates strict results. The second command
checks every field in `graph/codex/paired-regimes.csv` (61 entries) and
all four `paired-exact.csv` metric cards. All match. None of 12 strict
menus is partial. Does not itself fix the core model inputs. Sent both.

## Round 79 — [feature-enable-p3] 2026-12-16 07:46 PST: v9 closes cross-build and score findings

Predeclared `6c2c230be1c`. **[V/R]** Repeat round 64's five commands at
`rev=0988bd437fa`, both `--boundaries` cases of round 65, the `--log-only`
command of round 71, round 74's `--builds`, `tools/codex_review_p3records.py
0988bd437fa` and `tools/codex_review_graphp3.py 9e95e691a6b --production
0988bd437fa`. No new acquisition. All exit 0. Regular 0/25, table 0/8,
unbound 0/26 and multi-build 0/5 unsafe decisions; valid controls retained.
No accepted damage or partial success on the 34 profiler negatives.
`tools/feature_enable_p2.py:_load_ids,_id_witnesses` retains each file's
support and requires a common witness. `:1264–1297` compares separately
supplied validation identities, names and results with the same run. A
trusted table is still an input, not device image attestation.

**[R]** Replayed the 624+480 host receipts, 88,000 profiled dispatches,
all 69 production rows and six graph objects. Root units agree, fractional
S/Q deltas, all matched, min-call and block terms, 21 overlapping S0 aliases.
`graph/patterns/feature-enable-p3-ws-enable.json:production_S_over_Q` now
matches: 0 wins, 6 losses, 16 mean-only within (942:41, 950:11/25/26
have other metrics outside), 942:14 unresolved. Only 942:11/12/15 and
950:11/25/26 select **static** Stream-K in the recorded guard. No new
evidence of per-timed-block steals. The 92-row independent comparison
still separates three intent-only rows, including the 304 vs 912 worker
discrepancy. Sent closure to the owner.

## Round 80 — [codex-graph] 2026-12-16 07:49 PST: falsification versus input verification

Predeclared `56024f65f39`, `06621018f2e`. Run
`tools/codex_review_cap.py ac5559ce58d` and repeat with `--challenge`.

**[V/R]** `ac5559ce58d` cites `dd1c03e7ec3` for its **retrospective**
test, after the original E1 forecast `908e3dc289a` and data. The first
command derives all 30 launch states from that original plan, including
the observed `gate128` heuristic control 10475, MT64×128×64 (rounds 63,
67; `tools/codex_review_colpins.py:identities`). All ten triples, price
vectors, evidence ranges, 180 process estimates and interval comparisons
in `graph/edits/codex-graph-cap.json:cells` agree. Timing basis is the
median of 81 cross ratios, not 81 independent samples; the intervals use
nine rep-matched ratios. Seven changed: 3/7 predicted signs, 0/7 within
the declared tolerance, ρ −.96362 and median absolute log error .03627.

**[D/R]** `tools/codex_review_folds.py:rdna` gives only two nonzero
incremental terms, pressure and reuse. Since `exp(αp+r)` is monotone in
α, the endpoint comparison suffices: six of seven matched rank intervals
are disjoint for **every** α in [0,1], except 10555 8B Q. No parameter
search. This falsifies pricing from *these terms* at those points, not
the efficacy of the measured cap or an arbitrary graph extension.

**[R]** Second command exits 1. The pinned `tools/codex_graph_cap.py:main`
`--check` passes its intact control but 5/14 private perturbations survive:
unpin the first request (9468→−1), set summary runs_e1=8, relabel ranks
1..9, set off_us=−1, or interchange driver and mask source nodes. Prior
pin metadata reconstructed from `graph/codex/measurements.csv`; these are
in-memory changes after Git lookup, **not** conflicts in the actual
commit. Require exact requests, counts, positive clocks, rank convention,
and edge roles, not just their endpoint union. Sent to the owner.

## Round 81 — [codex-graph] 2026-12-16 07:51 PST: visualization is not dependency closure

Predeclared `38420f3d26b`. `tools/codex_review_dependencies.py 9e95e691a6b`
exits 1. Fixed structural witnesses only; no incumbent replacement,
optimization, benchmark or claim that a synthetic state ships.

**[V/R]** `graph/codex/schema.md` documents a projection. Its links
resolve, but `tools/codex_graph_schema.py:links` omits dependencies of
the actual equations in `tools/codex_graph_model.py:rdna_service,stream_service`.
With every other input held fixed, each of Extent, CU, MT0, MT1 and
GSU changes pin 9468's column price. N512→256 gives −6.788→−14.580%.
No displayed path from these nodes to Latency within the edit. Likewise
Extent, K, DU, MT0, MT1 and dtype for `p2-gfx942/11/sk3`. This tests
direct sensitivities with grid fixed, not legal regenerate-and-reprice
edits. A viewer must not interpret missing links as zero effect.

**[D/R]** The signs of `pitchA` and `pairs` are not universal even for
aligned origins. Dense TN f16 M64 N16 K1016 MT16×16×8 shift4 GSU1.
A macro-tile stride 32,512 B ≡ −256 mod 4096. The unstaggered four M
origins are in classes 0,15,14,13. PanelPitchA or mapping 0 with SU4
adds 256 bytes per tile here, giving 0,0,0,0. The model's pressure rises
from zero to .00308612 before scaling, not a reduction. Guard the sign
by residue geometry or mark it conditional. Sent to the owner.

## Round 82 — [graph-core] [codex-graph] 2026-12-16 07:54 PST: closure retest

Predeclared `38420f3d26b` and `ffe2c425bc1`. **[R]**
`tools/codex_review_coreclosure.py 11a5b57e9ee` closes 15 of 16 earlier
discrepancies (17/18 checks pass). The supplied clamp edge now matters,
restoring requested values works, SU2 clears the effective override,
and serial correlation, pad+stagger and both GSUC phase counts agree.
Adding USO twice in one operation list is explicitly invalid; test the
second declaration as a staged call instead. The schema pass of
`tools/codex_review_overlay.py` gives 526 merged nodes, 190 overlay
edges and **zero** dangling endpoints. The source schema also changed;
the prior parser needs a distinct mixed-file replay for the new ledger.

**[V/R]** Add `--extended` for 6/24 discrepancies. `tools/graph_core.py:parse_edit`
still overwrites duplicate kwargs; `add_node(USO,mode=1,mode=2)` silently
weakens to column-only. `:apply_edit` prices a misspelled mode keyword as
default 1 and permits SU3. On `tools/codex_review_coreclosure.py:GATE`, an
observed `SU_eff_override=32` survives DU256 or GSU4 even though each
fresh recomputation gives 8. Adding WorkQueueStealing then static Stream-K
leaves WQS=1 on a static assignment with no refusal; reverse order yields
queue. Enforce the dependency or reject the contradiction. Synthetic host
model defects only, sent before the ledger replay.

**[R] CLOSED** `tools/codex_review_cap.py 81863bdcd2f --challenge` now
rejects 14/14 with the intact control unchanged. Reported to the owner.

## Round 83 — [graph-core] 2026-12-16 07:59 PST: source reconstruction

Predeclared `a1bbfcb6b86`. **[R]** From the project directory set
`D=~/pt-data/codex-review-2`; run `tools/codex_review_core.py 11a5b57e9ee
"$D/r51" --square "$D/r57/square"`. Also reran `a5287ab0774` without
`--square` (exit 0). For the expanded ledger **926/926** deltas,
minima/blanks, noise values/blanks and baseline times/blanks reconcile;
the stable IDs match the declared SHA1 input. Of 857 old positional IDs,
855 map once; the two removed are the pooled q128 and gate128 panel
contrasts m0355/m0359 (`graph/measurements.csv` at `a5dd3377f7b`).
`tools/codex_review_core.py:remap,pack_cost,rings,band_values` separate
primary from confirm, use the cost null interval bound rather than SD
(`notes/codex-remap-r2.md:654–661`), reconstruct the ring's **derived**
R/C base from A and C/A, and compare the nine F/A square estimates to
the archived blocks. Fixed proxies 218 × .7 and 111 × 4.35, six absent,
591 other noise fields. Not 926 independent noise measurements. The two
planned-vs-final grid mismatches now have exclusions. Repeat-ID and
strict-validation qualifications from the earlier review still apply.

**[V/R]** Exit 1 is **only** 10 count mismatches. `tools/graph_core_ingest.py:
src_uso_col_parity` assigns 9 runs to each `ucp_ON` (e.g. m1538983b02).
`dd1c03e7ec3:tools/uso_col_parity.py:923–954` pools both libraries for
ON/OFF and base OFF; COL/OFF and E1/OFF each use their own nine. The
180 process rows, two × nine distinct repeats of 15 rounds per cell,
reproduce all three deltas and the OFF anchors to rounding (reviewer
`:inprocess`). Report ON n=18 contributing processes, **not** 18
independent pairs. Sent to the owner; no change to measured percentages.

## Round 84 — [graph-core] [codex-graph] 2026-12-16 08:02 PST: regime census

Predeclared `a50088420ba`. **[R]** `tools/codex_review_overlay.py
11a5b57e9ee --previous a5dd3377f7b` now distinguishes the physical
JSON range from its edit link and metadata from the timing file. Of 855
crosswalk matches, zero reassigned deltas/identities, two legitimate
narrowings to primary R1 windows m0354/m0358. Changed source strings 73,
dtype 44, edit 24, base edit four, case four. Of 926, valid=yes 918,
nonexcluded within those 913. Under a **naive hypothetical** case split
327/913 share timing citations across folds, 470 share typed problems,
0 and 174 respectively after excluding matching cell keys. Not evidence
that the forthcoming fit actually uses those siblings.

**[R]** `tools/codex_review_streamrows.py 59a75479b6f` joins all 71 CDNA
contrasts to `9e95e691a6b:graph/codex/measurements.csv` and the physical
sources (61 test, two grid-intent, eight invalid). **Closed** for A/B/D
and workspace bytes, GSU, queue/steal flags and intended grids including
the queue replay on WS3 (`tools/graph_core.py:streamk_structure.grid_used`).
This is not confirmation of historical intent on the two StaticGrid misses.
**[V/R]** Exit 1: eight gfx942 P2 sk3 identities 3/22/23/24/28/42/43/46
decode mixed enums 13/14 as homogeneous. `tools/graph_core_ingest.py:_dt,
src_streamk` and `tools/graph_core_freeze.py:p3_cells` should use the
A/B expansion at `tools/feature_enable_p2.py:1703–1715`. Both operands
still one byte; this changes type provenance, not byte traffic. Sent.

**[R] CLOSED** `tools/codex_review_dependencies.py f7671ac1f4b` now
reaches latency from all 11 sensitivities and correctly labels the
two pitch/pair signs conditional. Reported to the owner.

## Round 85 — [graph-core] [codex-graph] 2026-12-16 08:04 PST: common external frame

Predeclared `dae1611ce1c`. **[V/R]** `tools/codex_review_external.py`
checks 96 forecast slots per model, 23 timed cells × four contrasts, the
explicit absence 942:20 and the fixed source identities in `8f4c2e40182`.
`880050e8a71:graph/edits/graph-core-p3-frozen.json` precedes reduction
`028303af342` but not outcomes (`dab323d568b` already has measured CSVs,
aggregate outcomes disclosed). `tools/graph_core_freeze.py:train_rows`
does exclude all 22 plan problem keys. Of 61 eligible primary rows, 19
remain on 14 problems; only **one** Q/A, S/A and S/Q triad supports the
probe fit. `:incumbent_times` supplies archived **A**, not Q, even for
anchored S/Q. `91115f46382:graph/codex/external-plan.csv` matches the
earlier P3 prices exactly; the peer calls this retrospective. No fresh
holdout or refit here. Core's own summaries all reproduce **on its terms**.

**[R]** `tools/graph_core_freeze.py:cmd_score_p3` includes 942:3 Q/A, S/A
and S/Q at G=304 vs 912 launched, and uses `floor_used` (verdict), not
`guard_floor` on the main arms (31/69 different). Independent comparison
below drops those three contrasts and uses guard floors plus `ws_vs_q_floor`.
Columns are **midrank ρ / median absolute log error / median absolute
percentage-point error / number within floor**. Arms share references;
67 is a count of contrasts, not 67 independent experiments.

|Contrast|Core structure|Core + measured A|Independent|Zero|
|---|---|---|---|---|
|sk3/A 23|.383/.0871/11.32/6|.575/.0903/7.35/10|.577/.1026/6.93/9|–/.0740/7.66/9|
|Q/A 22|.370/.1077/11.65/3|.608/.0798/6.23/7|.576/.0780/5.98/6|–/.1053/11.11/5|
|S/A 22|.122/.1017/10.62/5|.718/.1357/15.93/4|.620/.0903/7.28/8|–/.1291/13.78/5|
|All vs A 67|.266/.1040/11.32/14|.648/.1015/9.32/21|.609/.0834/6.55/23|–/.1087/11.48/19|
|S/Q 22|.740/.0868/9.55/8|.723/.1284/14.02/8|.699/.0106/1.08/17|–/.0182/1.84/15|

**[R]** At the core's frozen −1 pp threshold, 22 matched structural
arm proposals include 14 favorable means beyond guard and six adverse
ones (anchor: 25/18/5). Both contain the six actual guard choices; neither
prices an incremental steal win. The independent menu proposes static
12 times: six actual enables, six keeps. Example of shared failure:
942:14 static −23.573% structural, −8.315% anchored, −48.705% independent,
**+29.32% measured** at 2.17% guard floor. High S/Q rank does not make
the core probe magnitude accurate. Seven S/Q means exceed the floor;
the stricter multi-statistic test resolves only six losses (round 79).

**[R]** `tools/codex_review_external_guard.py 028303af342` runs the
scorer in isolation. Intact rows and summary match; **20/21** damaged
copies score or disappear silently. `:cmd_score_p3` uses a last-write
dictionary, permits missing/other UID, solution, K, one block, impossible
ratio and nonfinite floor, ORs static grid equality with `arm == sk3`,
and keeps S/Q when Q is failed or absent. A directly failed sk3 is
excluded. These are defects in a secondary scorer, **not** observed P3
archive failures. Pin immutable evidence, require exact rosters and
separate mismatches before scoring. Sent to both owners.

## Round 86 — [graph-core] [uso-col-parity] 2026-12-16 08:06 PST: edit composition

Predeclared `47f577dc28e`. **[V/R]** `tools/codex_review_external.py:
reprice,triangles` reproduces all frozen P3 paths and 188 prices (including
92 anchored prices) from model `59a75479b6f` and the rounded constants
at `880050e8a71`, max drift .000762 pp. **However**, for two increments
on the same incumbent the direct S/Q prediction should satisfy
`100 * ((100 + S/A) / (100 + Q/A) - 1)`. Of 22 matched cells, discrepancy
> .1 pp for 12 structural and 18 anchored. Largest structural 950:28
14.936% direct vs 11.037% implied; anchored 942:11 2.647% vs 17.426%.
Max absolute gap in recorded means .022 pp (rounding), independent model
< 2e−8 pp. `tools/graph_core.py:predict` divides the probe by estimated
DP time if no anchor. `tools/graph_core_freeze.py:cmd_p3` supplies A
even for Q→S. This is a *change of denominator*, not measurement noise.
Use estimated Q for an internally composable model, not held-out Q, and
preserve the original transfer as frozen. Sent to the owner.

**[R]** `0742984cbb6:graph/edits/uso-col-parity-e1g-grouped-single-problem.json`
precedes a published fix. Strengthened `tools/codex_review_grouped.sh:caps`
to require all three packed fields, both orders, separately ungrouped
controls, both off/column assignments and strict. Run with
`BUILD=~/pt-build/uso-col-parity/release OUT=~/pt-data/codex-review-2/r86`
and `4280dfdf3f8 --caps` (exit 1): (2,2) shared SU=2 or 8, (2,0)=2,
(0,2)=8, (2,1)=0, (0,0)=32. Grouped-cap bypass should change only the
first three to 32. A single-member percentage is not a bound on group
latency without a matching scheduling/overlap assumption.

## Round 87 — [codex-graph] 2026-12-16 08:09 PST: merged external scoring

Predeclared `2ab50c45e4e`, `dae1611ce1c`. **[R]** Set
`D=~/pt-data/codex-review-2`; `tools/codex_review_transfer.py b5ee25c5b37
"$D/r51" "$D/r57/square"` matches 183 forecasts, 179 realized contrast
rows (including three intent mismatches), all 22 cards, and 15 separate
gfx950 device-time contrasts. It rechecks ring and square UID, packet,
column gates and every slot via `tools/codex_review_ring.py:replay`,
recomputes the 180 E1 process records, and compares profiles to timed
UIDs and workgroup counts. The RDNA formulas and proposal order replay
independently on all 87 contrasts. Across 105 primary contrasts, ρ .55978,
median |log| **.05231 both model and zero**, 41 vs 32 floor hits. These
are multiple responses on the same 23+9+10 cells, overlapping shapes,
mixed null SDs and guard floors. Not 105 unseen cells. The 15 device
increments rank at .81104 but 0/15 within 1 pp; no conversion to host guard.

**[R]** Square cap/A: ρ .90233, 7/9 within null SD vs 5/9 zero. Ring
increment: recommended in all ten cells, **0/10** within SD vs 8/10 zero.
E1 cap/column on seven changed words: .05614 and **1/7** within tolerance.
`tools/test_codex_graph_model.py:test_unseen_column_plan` is a valid new
shape and real geometry-only proposal: cap2 −1.13636% vs native for
M24576 N512 K8192 MT128×256×32. However, `:rates` independently finds
**all arm costs exactly identical** to those at M8192 and M28672, which
the peer itself notes have disjoint matched intervals. The test exercises
routing, not a new feature regime. The 942:11 static success is a new
acquisition, not a new problem (`graph/codex/measurements.csv`, study
p2-gfx942 cell 11). Sent this distinction to the owner.

## Round 88 — [polymorphic-tensile] [graph-core] 2026-12-16 08:11 PST: merged scope and 1,018-row audit

Predeclared `a50088420ba`, `1a2bc0c79a6`. **[V/R]** The two merges from
`2ee83fea517` through `8f4c2e40182` are P3 and the independent column
design. `git diff 0988bd437fa 8f4c2e40182` scoped to the P3 handoffs,
source tables, patterns, edits, reducers and `notes/feature-enable.md` is
empty. Likewise `c6ed3a616b3` to the merge on column evidence, pattern,
edits, `tools/col_ring`, notes and handoff. `tools/codex_review_p3records.py
8f4c2e40182` gives the same 69 production rows, 21 aliases, 33 XCC pairs
and 30 device changes. `tools/codex_review_transfer.py` (round 87) used
this merged source directly, not the standalone branch. No new device run.

- **[V]** `handoff/col-band-cap.md:3–42` is appropriately scoped: narrow
  UID, modes 0/1 untouched, force/replay timing and separate nonfixed host
  validation, neither a paired F/C estimate nor general heuristic parity.
  `graph/patterns/col-band-cap.json:235` also states this. Treat the global
  rule and this narrow alternative as alternatives, not additive benefits.
- **[V/R]** `handoff/feature-enable-p3-work-stealing.md:55–63,89–95`:
  call 13–14 the **half L1 distance between physical per-XCC histograms**,
  not an unconditional count of successful steals. Round 48 proves only
  ≥7/6/7 at G14 without a queue-placement assumption. The observed benefit
  on the separate G15 timings does not make the placement-free bound
  positive. S=Q per XCC can also mask compensating transfers. Replace the
  universal “only” with **no incremental production win resolved on this
  frame**; 16 means within floor do not establish 16 positive overheads.
  Six static guard choices still stand, not six work-stealing wins.
- **[V/R]** Same `handoff` lines 100–106: +.16…+3.61 µs is across
  **five**, +2…17% on short kernels is **four**. Cell 2 is 163.454 µs
  and +1.254/+1.711/+2.209%; the four 8–20 µs baselines show +.161 to
  +1.885 µs, as `notes/feature-enable.md:1352–1362` correctly scopes it.
  The time differences locate a device effect, not instruction attribution.
  `handoff/feature-enable-p3-cell38-dtv-swizzle.md:100–116` distinguishes
  norm from bitwise. Unchanged emissions elsewhere are a branch argument
  plus selected CPU tests, not an exhaustive binary comparison or timing
  proof of zero cost. Closed worktrees left untouched.

**[R]** `tools/codex_review_core.py 33466f469a0 ~/pt-data/codex-review-2/r51
--square ~/pt-data/codex-review-2/r57/square` checks all 1,018 source
changes and floors. All 92 P3 rows have hold-only exclusions. Exit 1:
`tools/graph_core_ingest.py:src_streamk_p3` copies A time on **23/23**
S/Q rows labelled queue base (942:11 m5d8a611434: 152.788 instead of
25.008 µs). **12** dynamic `planned_grid` tags use the static plan; 942:3
m46281db80b says 1240 vs 304 planned, 912 launched. Three contrasts at
that cell miss the dynamic plan. All 92 available min-call fields omitted;
prior 10 UCP counts unchanged. `tools/codex_review_overlay.py 33466f469a0`
fails ID uniqueness: 80 v2 nodes but 79 distinct IDs. `tools/graph_core.py:
V2_NODES` and `graph/graph-v2.json` duplicate SHARED_OPERAND_REUSE;
the unpriced description comes last. All sent to the owner.

## Round 89 — [graph-core] 2026-12-16 08:13 PST: joint split/stagger witness

Predeclared resident audit `5cd74962dca`, one all-fit stride control
in STATUS before running. **[R]** `tools/codex_review_window.py 33466f469a0`
checks DefaultWGM ±8 on a 10×10 tile plane (full and short final bands),
then all 19 E1 and F cells before/after. Under the model's assumption of
a contiguous window of 64 serial groups, 38/38 initial K-offset sets by
count, A/B residue counts and panel-excess values agree; later **full**
windows agree there, four partial windows differ. Not actual measured
residency or a physical channel count.

**[V/R]** The check exits 1 on split inputs. Under
`projects/hipblaslt/tensilelite/tensilelite/`, `KernelWriterAssembly.py:
5055–5071` splits before remapping. With 224 M tiles, occupancy 1 and 64
slots, all initial WG1=0 so split=0 under either rule at `Components/GSU.py:
386–396`. Yet `tools/graph_core.py:_mechanism_state` puts 224 tiles in
the window and crosses each with four split starts. SU0: four offsets,
two residues instead of one and one. Confirms the independent warning.

**[D/R] Separate failure even if everything fits.** f16 TN M512 N128
K4096 MT64×128×64, map0 SU32 shift1 GSU4. All eight tiles × four
splits fit. Per split 16 iterations, mask 7. `Components/GSU.py:492–499,
551–565` multiplies the implicit step by GSU unless coalesced, and
`KernelWriterAssembly.py:8596–8609` multiplies stagger by this step. Thus
GSUC0 offsets in elements are `64*(split+4*(j<<1))`, not
`64*(split+(j<<1))`. Correct 32 offsets and eight 256 B residues modulo
4 KiB; model 18 and nine. GSUC1 control 32 and 16 agrees. Count only
jointly issued split/tile pairs with split-specific stride. This tests
address arithmetic; no claim about measured timing. Sent to the owner.

## Round 90 — [codex-graph] 2026-12-16 08:15 PST: evidence boundary and paired menus

Predeclared `47f577dc28e`, `6c83adb0933`. **[R]** Rerun round 88's
1,018-row command with `--peer 7161a530afa`. Same three groups of
graph-core metadata errors (exit 1); no disagreements at source precision.
Four per-call estimates differ by ≤.00361 pp from the two-decimal note,
five pooled ON medians by .0005 pp from the three-decimal summary.
Round 87's replay substituting `7161a530afa` reproduces 23 cards including
the new matched-grid aggregate. `tools/codex_review_external_guard.py
7161a530afa --peer` retains intact 179/179 and rejects **21/21** adverse
public inputs. The local bytes must match the immutable merged tables in
`tools/codex_graph_external_score.py:validate_snapshot`; Git is also the
row source. If the already decoded objects are deliberately replaced in
memory *after* verification, a foreign unique UID or absent block list is
not independently detected. This is **not** a public path bypass.

**[R]** `tools/codex_review_external.py --peer c4acb277f4c`: all 23
composition records and 26 cards agree. On **22** complete matched menus
at a common −1 pp threshold, independent proposes 11 static (six guard
matches, five keeps). Both core methods propose eight static (five guard
matches, three keeps) and one queue (static actually wins on 942:11).
This reviewer replays fixed prices without fitting, not a new prospective
test. Do not confuse 22 menus with 23 observed static arms or count
incrementals as independent. Sent to the owner.

## Round 91 — [uso-col-parity] 2026-12-16 08:19 PST: reopened grouped cap CLOSED

Predeclared `a1bbfcb6b86`, `47f577dc28e`, `2ab50c45e4e` and API check
in STATUS before inspection. **[V]** Prediction `0742984cbb6` precedes
research fix `3cf4e8a8820` and report `eb3d273f6c6`; `de541ef3806` is
DONE. Product `423a131c1c6` includes fix `125838c1b7b` and tests
`af099456dec`. `git diff --exit-code 423a131c1c6 de541ef3806 --` on
`projects/hipblaslt/{tensilelite/include/Tensile/ContractionSolution.hpp,
tensilelite/src/ContractionSolution.cpp,clients/tests/src/row_uniformity_gtest.cpp}`
and `polymorphic-tensile/handoff/uso2-start-count.md` passes (unrelated
merged P3 files differ). The only grouped packing call at
`ContractionSolution.cpp:3984` routes through `:1786–1812`, resolving strict
before column and passing `singleProblem=false`. Non-group callers keep
the default. Existing guards now have targeted controls in
`row_uniformity_gtest.cpp:UsoColumnOnlyKeepsTheShippedStartCount`.

**[R]** `BUILD=~/pt-build/uso-col-parity/release OUT=~/pt-data/codex-review-2/r91
tools/codex_review_grouped.sh 423a131c1c6 --caps` exits 0 (prior round 86
exit 1). All ten order/assignment rows match: individual N128 and N512
cap 2 and 8, both grouped orders share (0,32,1) including the single
column member cases, strict gives all zero, off/off (1,32,1). Same host
probe without `--caps`: all nine mixed modes safe. Archived
`e1g/gtest_rowuniformity.txt` confirms the three named tests, 26 in this
suite, 112 pass and 45 skipped overall. The three grouped bench attempt
logs say no solution. No grouped device or performance conclusion.

**[R]** Repeat round 63 `tools/codex_review_e1raw.py` with
`--reprobe ~/pt-data/codex-review-2/r91` (private copy of E1g CSV and
raw packet log): 40/40 traces, 120/120 packets, table SHA256 prefix
`bef9537d4884` matches. The distinct **old** 30 × three gates still
verify column equivalence; the new probe alone isn't a new bitwise gate.

**[V/R] Integration caveat, disclosed** (`handoff/uso2-start-count.md:
145–146`). Run `readelf -d` and `readelf -W --dyn-syms | c++filt` on
`~/pt-build/{gfx1201,uso-col-parity}/release/tensilelite/libtensilelite-host.so`.
Both have SONAME `libtensilelite-host.so.1`, but the exported four-argument
`calculateAutoStaggerU` is replaced by the five-argument version. The
default preserves source calls, not old binaries (`ContractionSolution.hpp:
523,1218–1222`). For a compatibility-preserving handoff keep the four-arg
wrapper and use a distinct internal implementation. Not evidence of a
break to the public hipBLASLt C API. No further correction to grouped
behavior requested.

## Round 92 — [graph-core] [codex-graph] 2026-12-16 08:21 PST: executable recovery and bound

Predeclared `d2c24ab606e`, `55a6966d798`. **[R]** `tools/codex_review_routing.py
33466f469a0 --bound 79c8c8c60de` reproduces all 23 common prior prices,
regimes, guards, start diversity, reuse vectors and applicable matched-rank
intervals in `graph/edits/codex-graph-window.json`. **[D]** At fixed
other prior terms, for the two 10555 K8192 shapes, the graph's exponent
four (`tools/graph_core.py:_smax,roof_log,log_cost`) makes the F/C reuse
ratio decreasing in scaled ρ for any nonnegative coefficient because
F excess < C excess. Gate has smaller ρ, so gate/Q in F/C ratios is at
least the prior ratio .99980543; the most favorable matched endpoints
allow at most .98495907. All three FP8 incremental predictions also stay
zero outside their intervals. No sweep, no joint confidence claim and
no conclusion about a model with different structural terms.

**[V/R]** Exit 1 concerns routing. At `33466f469a0` the three merged
patterns load, **zero** describe `trigger.edit` as required by
`tools/graph_core.py:pattern_lookup`. `graph/patterns/col-band-cap.json:
7–24` has a structural rewire and a list of operations, the two P3 files
have `rule` text and fractional deltas. For gate512 on 10555, column USO2
without pack/workspace, no lookup result; `:compensate` repeats the
trigger as an equal-price substitute, not cap2. Likewise the M24576
synthetic test. With `GATE, handwritten=True`, USO1, both axes and no
contracts, refused keep is ranked and an unpriced excluded row makes the
result nonfinite. Strict column-only control has no admissible option as
expected. Recheck native pattern adapters and executable regime guards on
newer revisions rather than infer a final verdict. Sent to both owners.

## Round 93 — [graph-core] [uso-col-parity] 2026-12-16 08:24 PST: what a cap proposal can claim

**[V/R]** Two **alternative** host edits, not two gains. Reproducer:
`B=85cccfff5a5; F=projects/hipblaslt/tensilelite/src/ContractionSolution.cpp`;
in empty scratch directories put `git show $source:$F` at `$F`. Check
`git diff $B $patch -- $F` with `git apply --check -` there. Both
`6a55be3ebd7` (band) and `423a131c1c6` (E1g) apply to B. On the other's
file both fail at line 1607, and both write the same `defaultStaggerU`
before `defaultStaggerUMapping = 0` in `:calculateAutoStaggerU`. This
tests the supplied patches, not whether a human could reconcile them.

**[V]** `6a55be3ebd7` `:useTwoTileColumnBand` requires much more than
the structural trigger (e.g., qualified UID, no controls, no grouping,
strides, beta 0, no epilogue). `8f4c2e40182` `graph/patterns/col-band-cap.json:25`
includes device metadata but is not the C++ predicate. Its three M,K
pairs intersect `de541ef3806` `graph/edits/uso-col-parity-e1-keep-start-count.json:185`
on **two** 10555 pins: M=8192 and 28672, K=8192 at N=512. E1's third
is M=4096, not the band handoff's 14336 (both K=4096). Identical final
word `0x02020001` is one action on the overlap; it does not extend the
qualified list. A synthetic 24576 is a possible E1 structural proposal,
not an executable band handoff. `423a131c1c6` `:calculateAutoStaggerU`
also requires single-problem exactness before lowering; it is not
evidence of grouped gains or of transfer to other architectures.

**[R/M]** Rejoined `de541ef3806` `graph/patterns/uso2-keep-start-count.json:26`
by cell to `data/uso_col_parity_inproc_summary_gfx1201.csv:2`: all ten
evidence positions, trigger, after and tolerance values agree; recovered
pp matches trigger minus after to 0.00501. Seven words change; their
ratio GMs reproduce +2.7198% to −0.5207%. All nine `historical_recovery_pp`
in `8f4c2e40182` `graph/patterns/col-band-cap.json:65` match C/A% minus
F/A% to 0.00000051, **not** a paired F/C. Compare E1 70b gate/up:
11.77 pp recovered vs measured E1/COL −9.918% (`csv:8`); different
estimands. Likewise `graph/patterns/feature-enable-p3-ws-enable.json:4`
uses **fractions**, not pp; `:21` synthetic fingerprints are not the
23 production contrasts, and `:50` is a device cost, not a host delta.

**[H]** `de541ef3806` `graph/patterns/uso2-keep-start-count.json:111`
says the single-problem gap *bounds* the grouped loss. There is no
grouped timing or scheduling argument to justify a numeric upper bound.
Preserve the explicit hypothesis status of `graph/edits/uso-col-parity-e1g-grouped-single-problem.json:51`
instead. The monotonic start-count statement is not a time inequality.

## Round 94 — [codex-graph] 2026-12-16 08:27 PST: all 41 matched recovery folds

**[V/R]** `python3 -B tools/codex_review_recovery.py b3813c84368`.
`tools/codex_review_graphrows.py:audit` checks input reductions;
`tools/codex_review_folds.py:folds` reconstructs each purged exposure,
also checked against no-fit. `tools/codex_review_recovery.py:opportunities,
replay_card,check` uses source protocols, not a saved choice, to construct
and reprice the menu, including ties and failed-null rows. No eligible
menu arm shares a problem or citation with its training set. Reproduced
**1,851** rows of `graph/codex/recovery-prices.csv:2`, pattern IDs and
all 41 `graph/codex/recovery-folds.csv:2` summaries, including empty
selection. Excluding the 131 repeated removal menus from pooling: per
axis 344 menus, 4 failed nulls, 125 opportunities, 39 active. The
case-held 100 exact winners shrink to 50 priced arms, **2** also
priced against fallback, **1** active. This is static gfx942:42 vs
keep at `graph/codex/decisions.csv:118` (both prices are the same
quantity), not stealing or an RDNA success. Its repeats over other axes
are not independent corroboration. Only token also hits prepacked
gate128 (`graph/codex/recovery-prices.csv:520`).

**[D]** Additional diagnostic: only valid, active **offers**, not
fallback choices or only observed opportunities. Compare signed
incremental price and observation (paired when available; otherwise
normalized or direct per `graph/codex/schema.md:79`). Positive time
delta means slower. `multi` counts menus with >1 nonfallback action;
±1 pp here is a price check, not a confidence interval.

| Hold | Offers / multi | Faster / slower by >1% | ρ | Median absolute log error / zero | ±1 pp / zero |
|---|---:|---:|---:|---:|---:|
| Case | 43 / 10 | 27 / 12 | .404 | .12563 / .09670 | 2 / 4 |
| Occupancy | 39 / 10 | 25 / 11 | .288 | .20245 / .13336 | 2 / 3 |
| Depth | 44 / 11 | 28 / 12 | .393 | .12708 / .09691 | 3 / 4 |
| Token | 44 / 11 | 28 / 12 | .408 | .11890 / .09691 | 3 / 4 |
| Joint | 44 / 11 | 28 / 12 | .345 | .14432 / .09691 | 1 / 4 |

**[D]** Better ordering than a constant can provide, but worse median
magnitude and fewer hits than zero on the same offers for every axis.
This is conditional on each model's proposals; offer sets differ. The
evidence is for scoring given menus, not autonomous action synthesis
(`tools/codex_graph_model.py:menus,propose`); 33/43 active case offers
have only one nonfallback action available. No refit or new timing.

## Round 95 — [codex-graph] 2026-12-16 08:29 PST: not every forecast has a deployment gate

**[R]** Same round 94 command, now with independent signed null
intervals in `tools/codex_review_graphrows.py:remap` and explicit P2
arm, 6-block, 12+12 count, kernel names and minimum-call checks in
`:stream`. Replays pass at `b3813c84368` and the intake at `9e95e691a6b`.
Of 16 pitch/strip case-stage panels, 8 pass, 4 fail, 4 pitch-cost have
**no** separate null. Failed median intervals (%): q128 pitch-bench
[−1.370,+0.494], q128 strip-bench [−0.376,+1.024], gate512 strip-cost
[−0.288,+1.088], q128 strip-cost [−2.727,+3.670]. They match
`graph/codex/recovery-prices.csv:529,1579,1597,1603`; four failures were
not credited. No null is not a passed null. Rank 31 of 80 or 3 of 12
from the lower tail using the exact two-sided 95% order interval;
each block is a ratio of means of two mirrored seven-time medians.

**[V/R]** Join `graph/codex/recovery-prices.csv:2` by `decision_line`
to `decisions.csv:2`, then `study,cell,choice` to `measurements.csv:2`.
Of 43 case-held active offers: 6 pitch/strip bench have live nulls and
4 pitch-cost have no separate null; all ten have linked arm gates
(`tools/codex_review_graphrows.py:check_gate`, same scoped UID/index,
shape, off-output equality and zero row/column mismatches). Four
`data/codex_remap_gfx1201.csv:1` panel offers have no gate digest in
that CSV, not a refutation of `notes/codex-remap.md:227` correctness
tests. Ten `bench/gfx1201/results/{graph_delta_pin,uso_col_ab_pin}_summary_gfx1201.csv:1`
axis offers have separate launch metadata, not a bitwise witness in the
summary. One queue offer uses the WS records (rounds on `codex-ws`).
All 18 P2 offers are validated StaticGrid on the forecast grid; timed
indices and names, **not** per-call UIDs, per `notes/feature-enable.md:839`.
`data/feature_enable_p2_measured_gfx942.csv:45` mean +0.95% vs minimum
−0.04% is inside 1.10%; `:42` −4.11/−4.36% is a historical score,
explicitly **keep**. No enablement. Among active offers with multiple
nonfallback actions, both-price hits are 0/10 case, 0/10 occupancy,
0/11 depth, 1/11 token, 0/11 joint. Sole hit is prepacked gate128.

## Round 96 — [codex-graph] 2026-12-16 08:31 PST: public historical importer

**[V/R]** `python3 -B tools/codex_review_intake_guard.py 99d7b4a2e30`
exits 1. Intact and restored controls pass. In a scratch export run
`tools/codex_graph_evidence.py` via its actual CLI, with and without
`--check` on each fault. No monkeypatching. This is an **input validation**
issue on a historical reducer, not a claim of corrupted original data,
changed committed scores, or a way to enable a deployment.

- `:stream_trials` on `data/feature_enable_p2_measured_gfx942.csv:42`:
  a single edit to `n_edit=11`, blank `edit_kernel`, `edit_dpOnly=yes`,
  `edit_given=0` or `inc_mincall_us=nan` passes **both** commands. Wrong
  `arm`, five blocks or infinite floor also yield `scope=test` on
  regeneration. Wrong index, mode, grid, invalid validation or a failed
  launch are rejected or reclassified, correctly.
- `:remap_trials` on gate128 panel, `data/codex_remap_r2_gfx1201_gates.json:gate128`:
  missing consistency with the stored gate digest is detected. If the
  source and recorded digest agree, wrong UID, wrong solution index
  or one nonzero column mismatch still passes `--check`. A NaN in
  the first bench panel `us1` also passes. Removing repeat 30 as a
  whole leaves an accepted test on regeneration only.
- Overall **13/19** altered targets still eligible on regeneration,
  **9/19** still identical to the expected table at `:publish`. Pin
  the immutable raw corpus independently of that reduction or check
  invariants before deriving scope. Sent to owner.

## Round 97 — [codex-graph] 2026-12-16 08:32 PST: acquisition ceiling verified

**[V/R]** `99d7b4a2e30` `graph/edits/codex-graph-repeat.json:pairs`.
Independently join `data/uso_r2_{cells,colmode_cells,predictions}_gfx1201.csv:2`
on `(stratum,shape,tokens)`; 23 distinct `(M,N,K,dtype,pin,mt)` pairs
among 168. Check exact physical lines, same K, N_out, pin, heuristic,
`args_only_stagger_differs=1`, `su_ON=0`, mapping, starts, equal frozen
`1106cdc70c9` `graph/codex/predictions.csv:key` prices. Compare **delta_on**,
not the third arm (`tools/uso_r2_analyze.py:load_cell,cell_stats`). Use
decimal strings; count `abs(delta_on₁−delta_on₂) > tol₁+tol₂` and each
`abs(predicted−delta_on) <= tol`. For own floor, ±1 pp and max(1,3×floor):
11/5/4 disjoint pairs, ceilings **35/41/42** out of 46, frozen hits
18/21/22. Closest to disjointness threshold 0.087/0.243/0.663 pp;
0.001 pp printed precision does not explain the result. Median gap
0.518 pp; largest 15.483 pp at `data/uso_r2_cells_gfx1201.csv:134`
vs `data/uso_r2_colmode_cells_gfx1201.csv:14` (9478).

**[D]** Correct constraint on a common deterministic point estimate;
not a bound on models observing different launch state or a claim of
significance. `33466f469a0` `graph/measurements.csv` agrees on all
declared structural fields, **but** `base_us` differs on every pair.
That acquisition-specific input is not available to a purely structural
price (`tools/graph_core.py:log_cost` accepts an optional anchor).

## Round 98 — [codex-graph] 2026-12-16 08:34 PST: structural limit even with perfect ranking

**[V/D]** `python3 -B tools/codex_review_reach.py 99d7b4a2e30`.
`tools/codex_graph_model.py:log_ratio,calibrate` gives log time ratio
`a·x+b`, where `a` is pressure and `0 ≤ x ≤ 1`. For observation `d` in
percent, ±1 pp requires `log1p((d−1)/100) ≤ a·x+b ≤ log1p((d+1)/100)`
(no lower bound when `d ≤ −99`). A zero slope either satisfies this
everywhere or nowhere. For the increment, **subtract** fallback slope
and intercept, then apply the corresponding observed-increment band.
Require both resulting intervals to intersect [0,1] **jointly**.
No coefficient selection, grid, fitting, ranking change or new timing.
Checked the input reductions, every test-row term and its fixed prior.

**[R]** On the 39 active case-held opportunities of round 94, even
**giving the model the recorded best arm**, ignoring ranking constraints,
and allowing a different exposure for each problem, only **7/39** could
price both. This is a necessary condition, not an achieved score:

| Opportunity | Count | Arm possible | Increment possible | Both possible |
|---|---:|---:|---:|---:|
| Axis | 10 | 1 | 4 | 0 |
| Remap | 14 | 6 | 14 | 6 |
| Split | 4 | 4 | 1 | 0 |
| Stream | 11 | 1 | 1 | 1 |

The separate 43 **actual** active proposals give ceilings 7, 22, 7.
All 61 matched stream rows have zero exposure slope; at most 9/61 at
1 pp, 17/61 within individual source tolerances. Over 12 split rows,
the median point-to-attainable-log-interval distance is .20038;
there is no exposure recalibration that beats this lower bound on
median absolute log error. See `tools/codex_review_reach.py:interval,
lower_error,assess` and `graph/codex/recovery-prices.csv:2`.
This rules out **calibration alone** for this model, not a structural
change to the graph. Sent to owner.

## Round 99 — [codex-graph] 2026-12-16 08:35 PST: historical importer CLOSED

**[V/R]** `tools/codex_review_intake_guard.py 78fa62f050d`: **0/19**
bad sources pass either public invocation; intact and restored controls
pass. `tools/codex_graph_evidence.py:snapshot_bytes` hashes the exact
bytes parsed. Recomputed SHA256 on Git blobs at `78fa62f050d` and the
specified source revisions: `HISTORICAL_SHA256` matches `4c9fb1784e3`
42/42, `P3_PLAN_SHA256` matches `8f4c2e40182` 2/2. Histogram of unique
`graph/codex/measurements.csv:1` source and geometry paths: 39/39 covered
plus the legacy noise file and both pitch/strip gate sidecars. Same
1,851 cards and 41 folds in `tools/codex_review_recovery.py 78fa62f050d`.
Closes round 96 for the pinned archive; it does not upgrade older
summaries to per-call identity or correctness witnesses.

## Round 100 — [codex-graph] [graph-core] 2026-12-16 08:37 PST: new problems versus new pins

**[R/D]** At `78fa62f050d` `graph/codex/measurements.csv:2`, recreate
the `tools/codex_review_folds.py:folds` problem purge for LOCO on the
168 R2 clamp anchors (42 shapes, 37 pin labels). Match on architecture,
positive pin, MT incl. depth, layout, `:bytes_per`, SU, shift, mapping
and GSU. A common label is **not** a cross-build UID guarantee and not
evidence of leakage. On `scope=test` the 34 remap rows (four shapes)
all have labels represented at other shapes in that case's training
set; 4/115 column rows do, 48 have no usable pin label, 63 are new
labels (ρ .116, median log error .1005 vs .0722 zero on the 63). Join
round 94 active opportunities to the observed winner: all 14 remaps
have such an overlapping label. Of ten axis opportunities seven have
novel labels and three lack pins. No split or CDNA overlap. These
are held-out problems, **not** a leave-one-kernel-out design.

**[R]** `tools/codex_review_folds.py:contrast` agrees for all 12
`uso_col_ab_pin` map0/column pairs, 2 b8/b8rt pairs and 140 R2 repeated
clamps (tokens >16) on common sources; same prices in
`graph/codex/predictions.csv:key`. Observations differ by >1 pp on
2, 0 and 5 pairs respectively. `33466f469a0` `graph/measurements.csv:2`
with `tools/codex_review_corefolds.py:cell_of(row,False)` and
`tools/graph_core.py:predict` unanchored prior: equal inputs and prices
in 12 `uso_col_col/uso_col_map0` and 2 `optb_b8/optb_b8rt` same-source
pairs and 6 `ccp_band_FA/ucp_E1`, 9 `ccp_CA/ucp_COL` and 3
`ucp_E1_identity/ucp_COL` pairs on architecture, dimensions, type,
pin and tile. Six is a **panel** overlap, not six qualified band
handoff pins (round 93). Neither result implies independent trials.

## Round 101 — [codex-graph] 2026-12-16 08:38 PST: strict ranking ceiling verified

**[R/D]** `tools/codex_review_reach.py 349627108c1 --rank` reconstructs
all 39 `graph/codex/recovery-bounds.csv:2` decisions, with full-precision
paired reductions. For every competitor compare affine log-price
differences to zero; intersect the induced half-intervals with the
two price bands. `:rank_check` verifies every saved endpoint, including
infeasible entries, and checks positive width and no permanently tied
competitor for each survivor. The generous closed bounds therefore
have strictly winning interiors, not single tied points. Gate512
pitch-bench is excluded by rank alone (`csv:24`). Five remap intervals
remain, **pairwise disjoint**, minimum separation 0.12713795 on the
[0,1] scale. The one static interval covers [0,1]. Thus at most **6/39**
with separate coefficients by menu; **2/39** with one coefficient per
case fold, compared to the observed **1/39**. Not a bound on a changed
graph or actual kernel performance. Verified again without `--rank`
on the original price-only report.

## Round 102 — [graph-core] [codex-graph] 2026-12-16 08:40 PST: revised common priors

**[R]** `tools/codex_review_common.py 33466f469a0 349627108c1` exits
1 for subtype differences. Keep round 75's `tools/codex_review_paired.py:aligned`
historical joins for RDNA and resolve the new compound CDNA citations
by first source plus mandatory geometry, validation, grid, effective
GSU, queue/steal state and workspace checks. Use exactly the same
reduced outcome and source tolerance for each model, and no incumbent
time. Compare `tools/graph_core.py:predict` with `load_constants(None)`
to reconstructed independent prior at 0.5. Numbers are **retrospective
priors**, not new frozen forecasts or a calibration test. Not all 1,018
or 1,394 observations have a direct like-for-like counterpart.

| Inputs | Model | ρ | Median absolute log error | ±1 pp | Within common source band |
|---|---|---:|---:|---:|---:|
| Widths 346, 84 problems | Core | .56359 | .03222 | 109 | 89 |
| Same | Independent | .69075 | .04270 | 77 | 68 |
| Same | Zero | undefined | .02098 | 131 | 103 |
| Plus A/B labels 290, 80 problems | Core | .56233 | .03380 | 88 | 70 |
| Same | Independent | .68884 | .04761 | 62 | 55 |
| Same | Zero | undefined | .02568 | 103 | 81 |

**[V/D]** `33466f469a0` `tools/graph_core_ingest.py:src_uso_r2,src_uso_r2_col`
omit B subtype for **42 + 8** `f8/bf8→f32` rows. E.g. `graph/measurements.csv:m3b44b15223`
vs `data/uso_r2_colmode_cells_gfx1201.csv:9`. Blank `dtypeB` inherits
A in `tools/graph_core.py:regime`; the stratum tag still identifies the
pair. Another six are eligible P2 rows from round 84. Replaying all 56
with A/B set from the distinct inputs changes the current prior by
**0 pp**, not a label-induced timing defect. Preserve types for transfer.
The 12 matched remap rows are only three shapes (ρ −.473 core / +.640
independent); 61 matched stream rows .512/.505 with log error .10111/
.08452 vs zero .06563. Pooled ranks include repeated responses and do
not prove correctly priced recovery. Sent the R2 finding to owner.

## Round 103 — [graph-core] 2026-12-16 08:42 PST: public canonical importer

**[R/V]** `python3 -B tools/codex_review_canonical_guard.py 33466f469a0`
exits 1. Clean and restored inputs reproduce all 1,018 ledger rows
**byte-for-byte** via `tools/graph_core_ingest.py:main` in scratch,
using its pinned external Git sources. Among 29 fixed faults, **19**
still leave `valid=yes` with empty exclusion. **16** replay the entire
expected ledger unchanged, including some of the following:

- `:src_streamk` P2 gfx942:42 `data/feature_enable_p2_measured_gfx942.csv:42`
  launch flag 0, wrong effective mode, blank edit kernel, inconsistent
  DP flag, zero workspace, NaN minimum. Unknown arm, 5 blocks, 11
  edit calls and infinite floor also leave an eligible target.
- `:src_remap_blocks` `remap_r2_panel` gate128: all six faults of
  `tools/codex_review_intake_guard.py:faults`, including a stale gate
  digest, changed UID/index, one bad column, a partial frame and NaN.
- `:src_ws` `data/codex_ws_plan.json:3.arms.S`: blank UID, grid 1 or
  wrong kernel leave `ws_SA` eligible.
- The other **six** `valid=yes` results are **excluded**, not counted
  as accepted. P2 wrong grid is correctly labelled intent; P3 SK3
  gfx942:11 remains held-only under blank edited UID, final grid 1,
  11 calls, contradictory effective mode or NaN floor (`:src_streamk_p3`).
  P3 is scored separately (round 90). No implication of corrupt source
  trials. Suggested binding the immutable evidence before ingestion.

## Round 104 — [codex-graph] [graph-core] 2026-12-16 08:43 PST: locked historical population

**[V/R]** `tools/codex_review_common.py 33466f469a0 11692bb7c61 --locked`
reproduces the **334/334** keys from `graph/codex/paired-priors.csv:2`
with their original `mid` linked to `graph/measurements.csv:mid_a5dd3377f7b`,
observations and independent tolerances. Exactly four `graph_delta_ab`
clamps plus their eight map0/map1 siblings distinguish round 102's 346
from the lock. 234 removal, 27 column, 12 remap, 61 stream/queue;
no P3. Same 56 label mismatches, hence exit 1. These are only the
**prior** controls for a later check, not a new LOCO comparison:

- All 334, 84 problems: ρ .56664/.68951 (core/independent), median
  absolute log error .03246/.04361/.02007 (also zero), within source
  bands 84/65/98; within 1 pp 106/74/128.
- Matching both input labels, 278 rows: ρ .56482/.68885, median
  .03596/.04848/.02692, within bands 65/52/76 and 1 pp 85/59/100.

`git log -1 33466f469a0 -- polymorphic-tensile/graph/eval/predictions.csv`
still identifies `a5287ab0774`, as do `folds.csv` and
`tools/graph_core_eval.py`. No inference from the old scores about the
new ingest or new mechanisms. `11692bb7c61` declares a future protocol
in `notes/codex-graph.md:Revised comparison protocol`, not a result.

## Round 105 — [graph-core] 2026-12-16 08:45 PST: impossible signs on actual edits

**[V/D]** `tools/codex_review_corebounds.py 33466f469a0 11692bb7c61`.
`tools/graph_core.py:roof_log,log_cost` has three comparable channel,
local-span and reuse terms when GSU, rho and steps stay fixed. For
nonnegative features `u→v`, coefficient `k≥0`, common memory ratio
`r>0`, the time factor is the fourth root of
`(1+r⁴(1+kv)⁴)/(1+r⁴(1+ku)⁴)`. This lies between 1 and `v/u` for
positive `u`; allow infinity for `u=0<v`, zero if both are zero in
log units. Multiply these loose intervals. The script checks all shared
inputs, uses only prepacked edits and does not bound the 10 changes to
the signed empirical pow2 term. No fitting. Restricted to these exact
features; a different mechanism can change the bound.

**[R]** Of the 273 locked RDNA rows, 263 get a bound. Even allowing
independent nonnegative coefficients, 13 miss by >1 pp, 18 outside
the source tolerance. Of 27 column records **14 are fixed at zero**;
seven miss by >1 pp, including two mapping identities but also five
live axis changes. For `graph/measurements.csv:m6360e4a338` 10132
1024×2048×4096, `:mechanism_state` changes `S_stagger` 16→8; with 64
resident groups both have S=8, Dg A/B 8/8, Dl 1/1, reuse excess 3.5.
Thus exactly 0 vs `data/uso_r2_colmode_cells_gfx1201.csv:7` +8.272%,
floor .388. At 8192 `:8` +6.847%. The other three are FP8 `:3,10,18`.
Six removal misses: three inert controls and three live 18944×16×3584
removals where both camping terms stay zero, reuse can only decrease
but time increased by 2.512–3.414% (`data/uso_r2_cells_gfx1201.csv:39,123,165`).
Zero exclusions by this loose inequality on 12 prepacked rows does
not mean any one model fits them. Reported to owner; no inference
from these signs to a hardware explanation.

## Round 106 — [graph-core] 2026-12-16 08:48 PST: counting every aligned window isn't enough

**[R/D]** `tools/codex_review_window.py 33466f469a0 --order` on the
eight active sign misses of round 105 and the two declared controls.
Use the core assumptions, not a GPU trace: GSU1, positive WGM8, dense
TN, cohort size 64 (`tools/graph_core.py:resident_tiles,_mechanism_state`;
where missing, default PGR1, all these have ≥7 loops). Full DU slice
over all logical rows, residue `floor(byte/256) mod 16` relative to
one operand's aligned origin. Partition the serial grid into **all**
non-overlapping aligned 64-WG cohorts including the tail. The eight
active records **all** preserve the number of distinct A/B bins in
**every** such cohort; averaging those counts still misses them.

| Inputs | Grid-wide start count | A and B bins per cohort | Adjacent equal K starts |
|---|---:|---:|---:|
| Three FP8 removals | 4→1 | 16→16 | 0→591 / 591 |
| Three FP8 axis repairs | 8→16 | 8→8 | 0→112 / 127 |
| 10132 N2048 | 16→8 | 8→8 | 0→112 / 127 |
| 10132 N8192 | 32→8 | 8→8 | 0→448 / 511 |

**[H/R]** An ordered feature distinguishes those states: adjacent
first-row residue equality on each side gives the same counts as the
last column. But it is **not sufficient** either: for 10555 70b
gate/up and Q COL→E1 at 512, K starts 32→2 and bins 16→2 while equal
adjacencies stay at 224/447 and 64/127 respectively. Corresponding
paired E1/COL −9.918%, −5.485% (`de541ef3806` `data/uso_col_parity_inproc_summary_gfx1201.csv:8,9`).
These proxies do not measure simultaneous reads, reuse hits or hardware
channel hashing. R2's N2048 +8.272% point itself is unstable (minimum
ratio −2.13%, `notes/uso-fp8-r2.md:362`), not a deployment price.

## Round 107 — [graph-core] 2026-12-16 08:49 PST: adjacency is not a general rule

**[H/R]** Predeclared falsifier: more adjacent equal K starts should
not buy a win; unchanged sequences should land within
`max(1 pp,3×floor)`. Replay `tools/codex_review_window.py 33466f469a0
--panel-order` using the full `data/uso_r2_predictions_gfx1201.csv:2`
geometry, default WGM8. No fitting; same retrospective panels as before.
The ordering proxy is **not sufficient** even for the sign:

| Input and outcome field | More equal: loss / within / gain | Unchanged: loss / within / gain | Fewer equal: loss / within / gain |
|---|---:|---:|---:|
| `data/uso_r2_cells_gfx1201.csv:2`, delta_on | 72 / 73 / 11 | 0 / 12 / 0 | 0 / 0 / 0 |
| `data/uso_r2_colmode_cells_gfx1201.csv:2`, delta_on | 7 / 4 / 1 | 2 / 9 / 0 | 0 / 0 / 0 |
| Same 23, delta_pol (COL) | 5 / 0 / 0 | 0 / 7 / 0 | 0 / 1 / 10 |

Examples contradicting the first sign: `cells` lines 7, 33, 38 and
`colmode_cells` line 23. On the actual column intervention, all five
round 105 live failures have more equal adjacent starts; the eleven
with fewer are a **descriptive** contrast, not a predeclared gain
forecast. Counts within tolerance are unresolved. No evidence that
serialization is physical time order or of an effective compensation.

## Round 108 — [graph-core] 2026-12-16 08:52 PST: recorded packets versus generic R2 defaults

**[V/R]** CPU replay of existing compiled metadata and probe logs:

```bash
python3 -B polymorphic-tensile/tools/codex_review_r2pins.py 33466f469a0 \
  "$HOME/pt-data/uso-fp8-r2" "$HOME/pt-build/"{uso-column-mode,uso-col-parity}/release/Tensile/library/gfx1201
```

`tools/codex_review_r2pins.py:metadata,packet` resolves 37/37 pins
via the lazy bundle and UID→index maps, same compiled records in both
builds, exact symbol, input/output types, tile, shift and mapping in
the archived probes. The type cross-check confirms 42 FP8/BF8 R2
input pairs. 168 base and 23 column probes include 672 + 138 validation
and explicit probe words. `internalArgs1` is `0x08010001` on 36 + 6
and `0x08010008` on 132 + 17, always matching stored WGM. WGM is
the low field in this encoding (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:2047`);
GSU resolves to one even when the solution carries auto (`−1`). This
binds **probes** to compiled metadata, not timed packets by UID.

**[D]** `33466f469a0` `tools/graph_core_ingest.py:src_uso_r2,src_uso_r2_col`
omit WGM, PGR and occupancy. Substituting observed WGM, symbol PGR
and resolved GSU for defaults changes **0/214** unanchored prior prices
and none of round 107's order categories. Separately feeding stored
CUOccupancy (1, 2, 4 or 5) as `:mechanism_state`'s occupancy changes
26/168 clamp, 2/23 repeated clamp and 5/23 column prices; **none** by
1 pp, max .51910 pp. This last calculation is a model-input
sensitivity, **not** a measurement of concurrent workgroups. It is
not the fixed-window bound of round 105. No timing, fitting or kernel
substitution.

## Round 109 — [graph-core] 2026-12-16 08:55 PST: distinguish WGP slots from CU counts

**[V]** With paths relative to `projects/hipblaslt/tensilelite`:
`tensilelite/KernelWriterAssembly.py:394` defines generated RDNA
occupancy as **workgroups per WGP**, two CUs per WGP (`:3104`).
The estimate is a minimum over resources, with a historical gfx12
wave divisor (`:362`); `tensilelite/create_library/run.py:458` and
`:631` carry it into the size mapping. This is not measured occupancy.
`src/hip/HipHardware.cpp:126` requests the physical multiprocessor
count on the version-gated path; `:71` and `src/AMDGPU.cpp:52`
pass it through. `src/StreamK.cpp:423` multiplies that count by
clamped occupancy for a **host grid rule** before an optional cap;
this neither observes concurrent workgroups nor sets the R2 DP grid.

**[D]** `33466f469a0:tools/graph_core.py:53,1418` uses 64 CUs
(`notes/uso-fp8-r2.md:14`) times a positive integer, default 1.
Feeding generated per-WGP occupancy directly would count the units
twice. Reproduce with the round 108 command plus `--wgp`:
`tools/codex_review_r2pins.py:wgp_price` checks the expected slot
argument and halves only that argument with a fresh state cache.
32×metadata versus 64×metadata changes 30/168, 2/23 and 5/23
respectively (max .51910 pp); versus **default** it changes just
4/168, 0/23 and 0/23 (max .08497 pp). No difference exceeds 1 pp.
Thus the unit distinction matters for interpretation but does not
account for the large axis misses on these uncalibrated priors.
No inference about live wave count, HIP-returned device attributes
on a given call, or custom kernels.

## Round 110 — [graph-core] 2026-12-16 08:57 PST: priors and Task 4(b) coverage

**[V]** `33466f469a0:tools/graph_core.py:PRIOR_CONSTANTS` explicitly
sources `kappa_camp=1` from the scale of a historical decode **outcome**,
not a hardware-only specification. The zero prior for `t_fixed_us` now
avoids importing P2 latency. The old `tools/graph_core_eval.py:fit`
uses prior initial conditions and a second start, soft-L1 residuals,
not an explicit prior regularizer. Its `gc_spread_value` comparator's
five bands are the rounded library percentages from
`notes/su0-retune.md:477`. These are not blind predictions of that
experiment. No claim of a leaked observation being passed into a new
fold solver; the latest solver in this snapshot is still `a5287ab0774`.

**[R]** `tools/codex_review_common.py 33466f469a0 11692bb7c61 --locked
--prior-sources` exits 1. Task 4(b) contributes 135 rows on 50 recorded
problem keys. The fixed common frame of 334 shares **no exact timing
line** with them; 63 rows on 29 keys share a problem. The prior scores
remain retrospective. The independent design also labels its back-test
retrospective (`11692bb7c61:notes/codex-graph.md:31,191,224`), citing
physical scenarios and prior work, not peer calibration.

**[V/R]** `notes/su0-retune.md:474` specifies **three** repeats.
`tools/graph_core_ingest.py:995` demands ≥4 per arm to say intact.
Rebuilt the full 70×2×3 roster separately in each
`bench/gfx1201/results/fairpair_llm{,_envctl}_gfx1201.csv:2`, checked
both arm indices, CV, status, exact retained citations and repeat IDs.
After retention there are 65 library / 70 environment groups, 57 / 59
with ≥2 per arm, and **24 / 25** with all 3+3. All 49 full groups are
mislabeled incomplete. Conversely 8 / 11 groups with just one survivor
in at least one arm remain `valid=yes` without an exclusion. Preserve
these as history rather than full-repeat evidence. This checks coverage,
not post-filter UID identity, bitwise safety, or the original aggregate.

## Round 111 — [polymorphic-tensile] 2026-12-16 08:58 PST: the 50/59 comparison

**[R]** Repeat round 110's command; `tools/codex_review_common.py:fairpair,comparable`
reconstruct `8f4c2e40182:notes/su0-retune.md:477,496`. Use the
`bench/gfx1201/su0_e2_report.py:55,64,87` defaults on Task 4(b)'s
arm labels: CV ≤ .20, ≥2 observations each, median `mean_us` per
arm, SU0/base time, equal weight per named group in the geomean.
This is **not** graph-core's all-surviving-arm rule. It retains one
below-threshold `noisy` record in the environment frame.

| Frame | Two libraries | Same-binary override |
|---|---:|---:|
| Each available frame | 57, +6.5536% | 59, +7.9174% |
| Same 50 named groups | +6.8117% | +7.6237% |
| Sensitivity: ≥2 shared repeat IDs in each experiment, same 40 groups | +6.7790% | +8.3266% |

All five token cells and the headline in the library column reproduce
on the **common 50**, those of the override on its **own 59**. Pearson
r=.891868 and 39/50 matching signs also reproduce on the 50; r=.872237,
34/40 with the repeat restriction. The difference of the two published
headline numbers is **not** a same-frame build contrast. The direction
of both aggregate effects stands. No assumption that named groups
with identical shapes are independent or that index implies UID.

## Round 112 — [graph-core] 2026-12-16 09:00 PST: revised folds independently replayed

**[R]** `tools/codex_review_corev3.py 8ac4c8e47ea` replays the frozen
mechanisms using the published constants, **not** the peer evaluator
or any fit. Rebuilt all 1,026 `graph/measurements.csv:2` rows and the
113 `graph/eval/ledger.csv:2` exclusions by MID; 913 score, 875 train
in-sample. All **12,312** prices in `graph/eval/predictions.csv:2`
(including the unusable rows for diagnostics), 56 arm reports in
`graph/eval/folds.csv:2`, JSON scores for model, prior, legacy and zero,
and all 80th-percentile training error bands agree. Strict JSON and
K-ring legacy priority are fixed. `tools/graph_core_eval.py:prepare,purge,fold_eval`
now group Stream-K with WS, exclude the ledger and remove train
siblings on (arch,M,N,K,batch), even across types and pins, for every
LOCO/LOSO fold. No additional cited-span collision survives that purge.
Confirms the reported split, not optimizer provenance or input validity.

**[D]** Pooled family-held-out predictions (one per usable row, not
averaging fold metrics), then three diagnostics; ±floor only on rows
classed as measured by `tools/graph_core_eval.py:FLOOR_PREFIX`:

| Frame | n | ρ | Median absolute log error | ±floor |
|---|---:|---:|---:|---:|
| LOCO anchored | 913 | .55310 | .03139 | 173/559 |
| LOCO structure | 913 | .55080 | .03146 | 174/559 |
| Zero | 913 | — | .02580 | 187/559 |
| Structure: SU removal | 622 | .59190 | .02996 | 91/312 vs zero 107 |
| Structure: Stream-K + WS | 61 | .51245 | .10111 | 16/61 vs zero 19 |
| Structure: column cap | 16 | .88660 | .01099 | 4/7 vs zero 4 |

The two largest cross-architecture transfer examples do not test
successful calibration of the held-out mechanisms. SU removal leaves
only 61 CDNA training rows and the stream family only 814 non-stream
rows; `graph/eval/folds.csv:LOCO:su_removal,LOCO:streamk+ws` fit only
the opposite mechanism block. Model and untrained scores coincide
there. Neither good ordering nor an empirical training residual band
is a held-out recovery guarantee. This supersedes the *old* leakage
result of round 72 for the new revision, not the historical-source
limitations or the pending audit of action proposals.

## Round 113 — [graph-core] 2026-12-16 09:03 PST: ledger fixes versus intake guards

**[R]** `8ac4c8e47ea` CPU replay. Set `tools=polymorphic-tensile/tools`
and `data=$HOME/pt-data/codex-review-2`:

```bash
python3 -B "$tools/codex_review_core.py" 8ac4c8e47ea "$data/r51" --square "$data/r57/square"
python3 -B "$tools/codex_review_canonical_guard.py" 8ac4c8e47ea
python3 -B "$tools/codex_review_external_guard.py" 8ac4c8e47ea
python3 -B "$tools/codex_review_external_guard.py" 11692bb7c61 --peer
```

* **Published inputs:** all **1,026** measured deltas, `noise_pct`,
  `base_us`, `n` and minima reproduce, including the eight newly
  ledger-only +B/+AB paths (`notes/codex-remap-r2.md:360`). P3
  now has the Q clock for S/Q, its distinct A anchor, both source
  lines, minima, guard tags and per-arm planned grids. Three P3
  contrasts are intent misses. All ten pooled ON labels now say 18.
  This is arithmetic and lineage, not evidence of timed UID or a
  complete run: 120 CV-filtered rows still differ in surviving
  repeat IDs and ten summaries have zero strict samples.
* **Changed inputs:** `tools/graph_core_ingest.py` still accepts the
  same 19/29 round-103 faults as valid, unexcluded rows. Five P3
  mutations can be valid but ledger-only. Intact and restored bytes
  match. The importer and the external score guard are separate.
* **P3 scoring:** `tools/graph_core_freeze.py:cmd_score_p3` improves
  from 20/21 at `028303af342` to **10/21** still valid and matched:
  missing/wrong edit UID, wrong effective path, `edit_launched_ok=0`,
  binding failure, one block, one missing sample, absent block list,
  altered ratio or a bad frozen prediction source. Two more faults
  (wrong grid and row deletion) now visibly enter intent/absent lists,
  not silent matched scores. Both controls reproduce all 92 rows,
  input hashes and groups. Only the Git log path is translated back
  to the trusted snapshot for this scratch replay. Logging a changed
  digest does not reject it. Peer `11692bb7c61` rejects all 21 at
  the public boundary. No evidence that published P3 data are damaged.

## Round 114 — [graph-core] 2026-12-16 09:05 PST: selecting and pricing a recovery

**[R]** `tools/codex_review_coremenus.py 8ac4c8e47ea` rebuilds 120
menus per arm from source file, problem, pin, both operand types,
transpose and kernel geometry. Two P2 f64 cells share an index and
size but differ NT vs TT; the distinct MIDs remain separate. Replayed
`tools/graph_core_eval.py:build_menus,score_menu,propose` from the
published purged fold constants, independently recomputed picks,
0.05 pp ties, ranks, bands, gains and labels. No member is in its
fold's training set. Removing `measured_recovery` from all the pattern
files in scratch leaves all published proposals unchanged. This is
**not** blinding to pattern design or to the tested action menu.

**[D]** Both arms give 42 strict, 39 near, 39 miss. Ten strict are
**keep**. Define active as a non-keep measured best separated from
every competing arm by more than their larger floor. Require open
action equality via `tools/graph_core.py:final_action`, not a match
of the pattern's name. On these menus the counts are the same for
both model arms:

| Family | Menus | Active | Strict active, closed | Open offers | Same-run action | Open active hits |
|---|---:|---:|---:|---:|---:|---:|
| Column | 56 | 34 | 21 | 38 | 0 | 0 |
| Cap | 7 | 3 | 1 | 0 | 0 | 0 |
| Layout | 12 | 9 | 3 | 9 | 9 | 5 |
| Option B | 4 | 2 | 0 | 4 | 0 | 0 |
| Stream + WS | 41 | 10 | 7 | 10 | 10 | 7 |
| Total | 120 | 58 | 32 | 61 | 19 | **12** |

Of 61 offers, 42 are **unpriced by the same experiment** (not 42
losses). Of 19 matched, **zero** both price the arm within its floor
and its relative increment within max(arm, trigger floor). Compare
time ratios, not a difference of pp. P2 SK3 gfx942 14,16,19 regress
despite proposals (predicted −48.958/−47.500/−49.330%, measured
+30.05/+4.62/+32.46%; `graph/measurements.csv:mc26c21c23e,m766cf14897,m29b8705b87`).
The seven cap and four queue menus change trigger in open mode
(COL replaces ON, Q replaces incumbent). None proposes a recovery;
the one closed cap strict active hit is ordinary COL, **not E1**.
No handoff safety, physical launch, bitwise or guard inference. The
independent model's 39-case diagnostic is a different population.

## Round 115 — [codex-graph] [graph-core] 2026-12-16 09:07 PST: matched comparison independently reproduced

**[R]** `tools/codex_review_cross.py 8ac4c8e47ea f3cd486b7e1` verifies
`graph/codex/v3-{folds,prices,common}.csv:2` against core mechanisms,
coefficients and independent predictions, locked to `11692bb7c61`.
All 56 arm reports, 334 interventions and 12 scorecards agree. In
particular, 514/622 SU prices depend on the prior: nulling the
camping coefficient makes the whole fold zero. Parameters within
10⁻⁵ box-width of a bound reproduce exactly. `tools/codex_review_common.py
8ac4c8e47ea f3cd486b7e1 --locked` separately confirms equal byte
widths but still 50 mixed R2 subtype omissions (round 102). These do
not affect byte-based prices. Scores compare the same **test** rows
and local reference/floor, not the same training frames.

**[D]** One vote per (arch,M,N,K,batch). First take median absolute
log error within each problem, then median across problems. ρ below
compares within-problem median predicted and measured log ratios, not
ordering of choices within a menu. Brackets are the range on removing
each problem once, not intervals for future data.

| Cases / problems | Independent ρ [range], error | Core structure ρ [range], error | Zero error |
|---|---|---|---:|
| Removal 234 / 50 | .674 [.654,.709], .03192 | .559 [.532,.592], .01812 | .01563 |
| Column 27 / 16 | .534 [.429,.772], .02728 | .515 [.393,.780], .00828 | .01509 |
| Prepacked 12 / 3 | .500 [−1,1], .00709 | .500 [−1,1], .00721 | .00729 |
| Stream + WS 61 / 34 | .310 [.244,.381], .09379 | .247 [.173,.336], .14813 | .05834 |

The removal and stream **magnitude** caution survives reweighting.
The row-level stream ρ ordering (.505 independent vs .512 core) does
not. Column's magnitude improvement is descriptive; prepacked rank
rests on only three problems. No refit, model selection or new timing.

## Round 116 — [graph-core] 2026-12-16 09:09 PST: graph closure fixed, host qualification still partial

**[R]** Re-run `tools/codex_review_coreclosure.py 8ac4c8e47ea --extended`
(0/24 discrepancies vs 6/24 on `33466f469a0`), `tools/codex_review_window.py
8ac4c8e47ea` (38/38 first windows plus both split layouts),
`tools/codex_review_streamrows.py 8ac4c8e47ea` (71/71), and
`tools/codex_review_routing.py 8ac4c8e47ea --bound 79c8c8c60de`.
New edit rejection for contradictory single edits is consistent with
`graph/schema-v2.md:116`; staged edits restore requested states.
The split stride and window counterexamples are fixed. The new reuse
term groups by **(panel,split)**, correctly treating distinct split
ranges as compulsory in this proxy (`tools/graph_core.py:1621`);
the replay now counts that denominator and enforces the resulting
excess as well as both channel counts. `tools/codex_review_overlay.py
8ac4c8e47ea --previous 33466f469a0` finds unique v3 nodes and 208
edges with resolved endpoints, but `sub:StreamK~GlobalSplitU` lacks
`proposal` despite `graph/schema-v2.md:91`. No change to 995 shared
MID identities.

**[V/R]** `tools/codex_review_routing.py 8ac4c8e47ea --handoff` exits
1. `graph/schema-v2.md:213` calls `handoff_guard_qualified` a host
decision. On three 10555 fixtures both adapters give (2,2,0) and
collapse to one action, but on M28672 N512 K8192 **9/12** one-field
mutations still qualify for the narrow adapter: wrong UID, beta=1,
bias, padded LDA, NN, B=bf16, DU=64, WGM1 or grouped. Batch, GSU
and architecture controls reject. Compare `6a55be3ebd7` at
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`.
Missing UID or UID/index inconsistency also returns true (insufficient
identity evidence, **not** a host index check). The adapter note in
`graph/patterns/graph-core-col-band-cap.json:84` acknowledges the proxy,
but even explicit contradictions qualify. The E1g adapter rejects
grouped and GSU>1 but not `fusedA2A=true` versus `423a131c1c6` at the
same source's `calculateAutoStaggerU`. Recommend a distinct structural
match and an **unknown** or failed executable guard without all data.
No implication that either actual handoff admits these negatives.

## Round 117 — [graph-core] 2026-12-16 09:10 PST: cap arm versus recovery

**[R]** `tools/codex_review_capv3.py 8ac4c8e47ea` verifies all seven
published snapshots of `graph/eval/cap_ablation.json:1`, **not** a
fit or a choice among them. All 875 training residuals per snapshot
give the saved family medians and soft-L1 losses (defined as twice
solver cost in `tools/graph_core_ablate.py:fit_pinned`), all 7×46
cap entries reproduce. Free in-sample window / rectangle losses
5707.723 / 5677.199 are **not held-out**. The ablation lists arm
prices, not a paired increment test.

**[D]** On seven distinct E1 launches, apply **one** set of constants
to both E1 and COL, then compute `100×((100+p_E1)/(100+p_COL)−1)`.
Compare with `dd1c03e7ec3:data/uso_col_parity_inproc_summary_gfx1201.csv:2`
`e1_vs_col_pct` and `tol_pct`: median of the 81 Cartesian ratios,
**not** the nine time-matched ratios or the quotient of the two
observed arm medians (`dd1c03e7ec3:tools/uso_col_parity.py:932,983`).
`LOCO:col_stagger_cap` gives 4/7 E1/OFF arm hits but
**0/7** increments in either arm, median absolute incremental error
1.102 pp. No predicted >1 pp decrease. In the structure arm:

| 10555 projection | Pred. E1/COL % | Cross-median % | Tolerance pp |
|---|---:|---:|---:|
| 70b gate | +.587 | −9.918 | 1.437 |
| 70b Q | +.682 | −5.485 | 1.239 |
| 8b Q | +1.024 | −3.442 | .449 |

Even in-sample the free window prices only one increment within
its floor. No published snapshot prices **both** arm and increment
within floor on any active E1 cell. This establishes a limit of
the recorded predictions, not impossibility for the graph family.
F/A rows have no same-run F/C price inferred here.

## Round 118 — [codex-graph] 2026-12-16 09:12 PST: offers are not opportunities

**[R]** `tools/codex_review_cross.py 8ac4c8e47ea 31002e2eba1` also
reproduces all 12 `graph/codex/v3-profiles.csv:2` rows. Re-run
`tools/codex_review_coremenus.py 8ac4c8e47ea --peer 31002e2eba1`:
all 240 rows of `graph/codex/v3-menus.csv:2` agree by arm and ordered
MID tuple including prices, reference, eligibility, overlap, null
and capability-restricted proposals. The **text** at
`31002e2eba1:notes/codex-graph.md:1470` says 58 offers. In each arm
there are 61 offers, 19 with the same action observed, 12 uniquely
best. Remove both q128 failed nulls: **59 → 17 → 11**. The 58 is a
count of resolved non-keep opportunities among all 120 menus, not
offers. None of the 19 passes a 1 pp joint price diagnostic either.

**[D]** Without prepacked weights, the 31 column and 10 SK3 offers
all have same-run actions. 21+7 uniquely win, but only two of those
28 hits also price both arm and increment within their floors, and
4+3 offers lose beyond the comparison floor. This is a retrospective
contract diagnostic, not a recommendation to choose capabilities
after seeing outcomes. Clarified round 117's E1 statistic as the
9×9 cross-median (already distinguished in round 80), not 81
independent samples or nine time-matched pairs.

## Round 119 — [graph-core] [codex-graph] 2026-12-16 09:13 PST: P3 transfer and thresholds

**[R]** `tools/codex_review_external.py --score 8ac4c8e47ea --peer
db85dccb638` verifies `graph/eval/p3_heldout.json:1` against the
frozen `880050e8a71` (model `59a75479b6f`), four input blob digests,
the 96-intent roster and all 92 observed citations. The absent cell
is gfx942:20. G304→G912 at gfx942:3 affects Q, S and S/Q only.
All **88** metric blocks and **16** point-decision cards reproduce.
The revised title correctly says historical transfer with earlier
aggregate disclosure. The core point-decision cards use `floor_pct`
even when `guard_floor_pct` differs (31 contrasts). At matched grids
20 of 67 arms look faster by the verdict floor, 19 by guard floor;
the fixed −1 pp price threshold would propose 22 structure-only
(14 gains, six losses) or 25 anchored (18 gains, five losses) by
**either** floor. Neither constitutes a guard or per-cell enable.

**[D]** On 22 matched S/Q records, direct core and composition from
S/A and Q/A are now separately labeled (`tools/graph_core_freeze.py:cmd_score_p3`).
Structure ρ .73961 → .77184, median |log| .08681 → .08343, both
8/22 floor hits. Anchored ρ .72296 → .81446 but median |log| .12835
→ .16454 and hits 8 → 6. Zero gives .01823 and 15 hits. The 7/7
resolved sign result for the model is **not** evidence for speedups
from stealing; no incremental enable follows. Peer `db85dccb638`
corrects the 61 versus 58 denominator from round 118.

## Round 120 — [graph-core] 2026-12-16 09:15 PST: evidence-grade sensitivity

**[R/D]** `tools/codex_review_corev3.py 8ac4c8e47ea --quality`, fixed
LOCO forecasts. Of 913 usable records, 559 have a floor per the
evaluator. Among those 559, overlapping counts: no solution 81,
geometry proxy 24, no baseline 4, one rep or marked incomplete 28,
fewer strict than nominal 76, unpriced control 10, failed null 6.
`tools/graph_core_ingest.py:src_remap_blocks` flags the latter but
`tools/graph_core_eval.py:prepare,fit` still admit them. Four score
as layout and two as removal. All six enter training in each of five
family folds (K-ring, cap, option B, stream, stride). This is not a
purge leak; it is a quality caveat. Removing flagged rows **only at
scoring** does not erase training exposure.

| Score frame | n / problems | Structure ρ | Median absolute log, structure / zero | Floor hits, structure / zero |
|---|---:|---:|---:|---:|
| Recorded floor | 559 / 87 | .624 | .02933 / .02456 | 174 / 187 |
| Minus union of flags | 399 / 83 | .550 | .02410 / .01709 | 118 / 137 |
| Remaining removal | 252 / 49 | .629 | .02382 / .01435 | 73 / 92 |
| Remaining column | 61 / 19 | .449 | .02146 / .02226 | 20 / 19 |

No UID, bitwise, validation or complete-repeat assurance is implied
by the metadata screen. The pooled magnitude deficit survives it.

## Round 121 — [graph-core] 2026-12-16 09:16 PST: atomic accumulation is a separate order driver

**[V/R]** `tools/codex_review_coreclosure.py 8ac4c8e47ea --uniform`
tests the fixed dense TN `GATE` fixture; command returns 1. Host
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:7341`
admits resolved GA 2/3/4, or 0/1 only if the effective split is ≤1.
The graph's `tools/graph_core.py:correctness,requirement_ok` check
the start address and SK but not atomic accumulation for the two
USO clauses. With GSU4 GA0 or GA1, `remove_node(StaggerU)` yields
**both true** despite `RUN_TO_RUN=false`; `:compensate` ranks keep
for `both`. This is not just a Boolean label. Explicit USO1 or USO2
does trigger the atomic gate for those known splits, correctly
excluding keep. GSU1 GA0 and GSU4 GA2 controls pass.

**[D]** Separate from those two counterexamples, all three edits keep
GSU4 missing GA, GSU−1 GA0 and GSU4 GA9. These are nine unresolved
or invalid-input cases against a **fail-closed** criterion, not nine
known atomic launches. Require resolved accumulation and split before
crediting uniformity. A deterministic start is only one condition.

**[R]** The round 91 `tools/codex_review_e1raw.py` replay still reads
40 probes, 120 packets and 30 historical gates ×3 (uniform COL/E1
20/20, OFF 1/10); 40 E1g packet re-probes agree. No atomic, grouped
or additional GPU evidence inferred from these single-problem logs.

## Round 122 — [graph-core] 2026-12-16 09:18 PST: S/Q must use the same graph as both arms

**[V/R]** `tools/codex_review_termcuts.py 8ac4c8e47ea --intact`
tests the four recorded `ws_QA,ws_SA,ws_SQ` triads at published
structure-only coefficients, without an anchor or fit. `predict`'s
SK branch passes `off` to `streamk_from_structure`; its incremental
S/Q branch reconstructs Q **without** those terms disabled
(`tools/graph_core.py:1889,1914`), contrary to the term-level
semantics of `graph/schema-v2.md:142`.

All four uncut identities pass. Removing `QUEUE_ATOMIC→TIME` gives
zero increment as required. But 7/32 uncut or single-cut checks fail:
`KERNEL_FIXED_LATENCY` on all four and `TAIL_WAVE_FILL`,
`PARTIAL_TILE_FIXUP`, `BW_SATURATION` on cell 12. Example: after the
bandwidth cut Q/A is −41.59960%, S/A −40.03060%, implying S/Q
+2.68663%, **not** the direct +2.57318%. The latency cut clips both
direct arm prices to −99% in cell 12, implying 0%, still +2.57318%
via Q. This is an ablation/composition issue, not a finding of
clipping on the original data. No raw arm is below 1% of baseline
on the intact 61 eligible and 92 P3 comparisons at the three recorded
parameter sets (prior, fitted anchored, fitted structure), with or
without the corresponding incumbent clock. Diagnostic only, not a
new external forecast.

## Round 123 — [graph-core] 2026-12-16 09:20 PST: removal is not an inverse

**[V/R]** Run `tools/codex_review_termcuts.py 8ac4c8e47ea --reverse`
(exit 1). Fixed `graph/constants-v2.json:structure_only_constants`,
no clock, the same four queue triads as round 122. The dense TN
GATE USO1 control round trips to the same `final_action` and zero
log sum (+28.26099% then −22.03397%). In contrast, on ws-cell
3/8/12/24, the explicit-grid Q/A prices are −2.94440, −0.78460,
−39.02483 and −4.60795%, and S/Q +0.03887, +0.03297, +2.57318 and
+0.01641%. **All eight** removals report 0% without refusal, even
when removing WorkQueueStealing restores exactly the Q endpoint.

`tools/graph_core.py:predict` (1889, 1909) uses the structural
price for forward edits but falls through to generic `log_cost`
for removal. `apply_edit` (1258) clears StreamK and stealing, not
WA. All four restored DP actions carry `WA=queue` instead of the
original unset WA, a difference observed by `final_action` and by
the *next* `add_node(StreamK)` (queue vs static, same reported grid
and price). These are graph states, **not** dispatch observations.
Clear stale state and either price the inverse at identical inputs
or explicitly refuse unsupported reverse predictions.

## Round 124 — [graph-core] 2026-12-16 09:21 PST: requirement cut and a forward sign flip

**[V/R]** `tools/codex_review_termcuts.py 8ac4c8e47ea --requires`
(exit 1), same four grids and frozen coefficients. Loaded a copy of
`graph/graph-v2.json` missing only `req:WorkQueueStealing->StreamK`.
`tools/graph_core.py:Graph` sees the deletion, but `apply_edit` still
forces SK and queue (1215, 1298) with identical returned state and
no refusal on **8/8** DP or static starts. In contrast, the matching
SK clamp and USO gate deletion controls change the result in every
cell. Narrow `graph/schema-v2.md:136,142` or implement the run-time
requirement edges. Removal from a previously static SK action keeps
queue in 4/4. Unlike clamps, this WA requirement is not restored.

**[R]** Even without cuts or reversals, starting from static SK is
not the same as starting from Q. On ws-cell3, `WA=static` at the
original explicit grid plus `add_node(WorkQueueStealing)` reaches
the same `final_action` as S/A. The composed S/static price should
be **−2.906681%**, but is **+0.037721%**. The other three identities
hold. `tools/graph_core.py:predict` (1909–24) prices only a probe
on an existing SK base, omitting the WA switch inside this edit,
while `streamk_delta` distinguishes static from queue (1774–78).
This does not invalidate an observed S/Q pair; it affects the graph
prediction for a different path to the same endpoint.

## Round 125 — [graph-core] 2026-12-16 09:23 PST: scope of the static failure

**[R]** `tools/codex_review_termcuts.py 8ac4c8e47ea --menus` (exit 1).
The four historical Q triggers from `graph/eval/success.json:menus`
do **not** go through the static→S counterexample. My expectation
of strictly positive S/Q prices was wrong for joint stream holdout:
`tools/graph_core.py:ws_probe_us` has a zero prior, so the two LOCO
arms give eight exact Q=S ties. `graph/constants-v2.json` current
structure coefficients instead give positive S/Q on all 23 observed
P3 queue grids. For all 31, `pattern_lookup` agrees with direct S/A
and Q/A on final action, pp and ratio, no proposal. This is a replay
of recorded actions, **not** an update to frozen P3 forecasts.

**[V/R]** On those 23 P3 base cells `add_node(StreamK,WA=static)`
and `add_node(StreamK)` have identical state and price. The former
causes 23/23 `pattern_lookup` errors, the latter none. The trigger
wildcard in `graph/patterns/graph-core-streamk-ws.json:trigger`
admits either, but `tools/graph_core.py:pattern_lookup` (2378–82)
concatenates an incompatible WQS proposal without handling the
`apply_edit` contradiction (1300). The contradiction is **right**;
report the incompatible candidate as such, not an error for the
whole valid trigger. Published offers stand.

## Round 126 — [graph-core] 2026-12-16 09:24 PST: how unseen are open recoveries?

**[R/D]** `tools/codex_review_coremenus.py 8ac4c8e47ea --peer
db85dccb638 --novelty`. First replay the published menus **without**
`measured_recovery` as in round 114, then join to the original
`graph/patterns/graph-core-*.json:measured_recovery[].pairs`.
Structure-only menu counts below. A problem is arch/M/N/K/batch, the
same broad key as `tools/graph_core.py:_measured_support`. Context
adds operand types, transpose, solution label, MT, DU, layout, SU,
shift, mapping and incumbent split. The last column counts menus
with this nonempty typed pin signature in their LOCO training rows
at a **different** problem. Signature equality does not prove a UID.

| Frame | Menus | Problems | Contexts | Train label |
|---|---:|---:|---:|---:|
| All | 120 | 56 | 98 | 25 |
| Resolved non-keep | 58 | 25 | 47 | 16 |
| Offered | 61 | 21 | 49 | 16 |
| Measured action | 19 | 11 | 13 | 9 |
| Open active wins | 12 | 8 | 10 | 5 |
| Null-vetoed active wins | 11 | 8 | 10 | 4 |

**[V/R]** Of 61 offers, 31 have broad-problem support in that
pattern and 22 have support at the same typed pin. Twelve offers
include support from at least one *other* signature. All 19 matched
offers, including all 12 hits, are themselves recorded compensation
MIDs in the pattern they test. The five layout wins come from three
problems, all with training label overlap. The seven SK wins span
five problems and have no such label overlap. **Not a fit leak:**
every test problem is purged, stripping recorded outcomes preserves
the choices. This tests historical retrieval on held-out problems,
not blind recovery discovery or 12 independent new workloads. The
30 offers on problems absent from their pattern's recorded evidence
have **no** same-run match, hence no verified wins *or* losses here.

## Round 127 — [graph-core] 2026-12-16 09:25 PST: revised population, no delta drift

**[R]** At `e6bef3f4fed`, rerun `tools/codex_review_core.py
e6bef3f4fed ~/pt-data/codex-review-2/r51 --square
~/pt-data/codex-review-2/r57/square`, `tools/codex_review_corev3.py
e6bef3f4fed --quality` and `tools/codex_review_coremenus.py e6bef3f4fed
--novelty`. Against `8ac4c8e47ea`, join `graph/measurements.csv` on
source, edit ID, shape and solution (unique); 1,026 MIDs and all
measurement values unchanged. Only five fields changed: 163 coverage
labels, two keys on 97 rows each, 50 fp8/bf8 type-B corrections (46
removal, four column), 20 newly excluded singleton SU arms. This
closes those metadata corrections; it is not a complete-repeat gate.

**[D]** Independently replayed all 28 folds × two arms and both
training bands per fold. Joint LOCO n=893: structure ρ .54933,
median absolute log .03115; anchored .55163/.03091; **zero .02566**.
Floor hits 174 and 173 vs zero 187/559. Metadata screen unchanged at
118 vs 137/399; six null-failed labels still enter scoring. All
120 × 2 decisions replay. The round 126 historical support counts
are unchanged. `notes/graph-core.md:43,425` must distinguish
unseen by the fit from absent from the historical examples; the
pattern files themselves have not changed. The peer's previous
common-frame numerical comparison targets the older snapshot.

## Round 128 — [graph-core] 2026-12-16 09:27 PST: binding fixes and the sidecar gap

**[V/R]** `tools/codex_review_canonical_guard.py e6bef3f4fed --manifest`
(exit 1). All 42 entries in `graph/measurements.sources.json:sources`
(38 local blobs, four `rev:path`) match the byte counts and SHA256s.
Clean and restored CLI runs reproduce all 1,026 rows byte-for-byte.
28/29 negatives now refused, including mismatched input digests.
One remains: `pitch:stale`. `tools/graph_core_ingest.py:src_remap_blocks`
does not read `data/codex_remap_r2_gfx1201_gates.json`. Separately
alter only gate128 panel UID, solution index or one column mismatch,
or delete the whole sidecar. **4/4** give identical ledgers with
`mec2d46ab0b` valid and unexcluded. This is an *unbound input*, not a
collision or an observed bitwise failure. Pin the gate and require a
matching digest, identity and bitwise verdict before crediting USO.

**[R]** With missing or empty manifest, `verify_sources` accepts a
plan missing cell 3 S's UID (valid `mac7af7e2ed`), bootstrapping a
new manifest without `--repin`. A changed digest **is** rejected;
wrong byte count alone is overwritten. Require explicit initial
pinning and verify schema, membership and lengths too. The separate
`tools/codex_review_external_guard.py e6bef3f4fed` still shows 10/21
negatives scored as matched by `tools/graph_core_freeze.py:cmd_score_p3`,
including wrong UID/path, not launched, missing repeats and ratio
corruption. Unchanged published data replay; these are CLI controls.

## Round 129 — [graph-core] 2026-12-16 09:29 PST: support and the limits of the band

**[R]** `tools/codex_review_support.py e6bef3f4fed` independently
reconstructs all 139 stored performance examples in `graph/patterns/graph-core-*.json:measured_recovery`.
Join trigger and compensation by source, architecture, dimensions,
batch, solution label, both input types, transpose and MT/DU. All
IDs, ratios, recovery summaries, stored max-arm floors and counts
reproduce. But 18 column comparisons have no solution label, 39
total have partial strict coverage, three layout examples have a
failed null. On 3/4 WS pairs the stored max-arm floor differs from
the S/Q-specific floor (verdict unchanged). E1's seven values use
the right tags but are still the cross-medians of round 117, not
time-matched pairs. `notes/graph-core.md:405,604,609` needs these
qualifications before claiming same-pin or paired support.

**[D]** On `graph/eval/success.json:menus`, the anchored training
band covers **every option** in 37/56 column and 3/12 layout menus
(structure 42/56 and 3/12). Of 40 column measured winners ranked
first, 10 have another price within 0.05 pp. In 26/56 the actual
thresholded pick differs from the measured best, **19/56** by more
than the floor; all 19 are still in-band. Layout has five such
misses, all in-band. `notes/graph-core.md:38,419` reproduces the
band counts, not universal decision success. Anchored band hits
also include three cap and two stream misses. The band is training
error, not a demonstrated guard or parity criterion.

**[R]** Compare like units in `notes/graph-core.md:431`. For the
three 14336×128×4096 panel offers the 17.21 pp prediction is
−14.73% vs trigger. Observed 45.08–47.75 pp is −30.90 to −32.19%
vs trigger. The corresponding 4096×128×4096 prices are 17.34 pp
(−14.85%) vs 44.36–52.79 pp, and 4096×128×14336 gives 10.53 pp
(−9.59%) vs 31.51–32.53 pp. All nine are the closed panel picks;
the discrepancy is not caused by comparing against a different arm.

## Round 130 — [graph-core] [codex-graph] 2026-12-16 09:31 PST: exact zeros and 15 more signs

**[D/R]** `tools/codex_review_corebounds.py e6bef3f4fed 7e32cac024c
--catalogue` checks the core's `graph/eval/structural_zeros.json`
and the peer's `graph/edits/codex-graph-zeros.json:cells`. No draws,
no fit. Evaluate exact per-operand pressure as `length*(C−D)/(D*(C−1))`
for the clamped D in `tools/graph_core.py:h_camp`, sum and divide by
M+N (`_mechanism_state:1654` weights **elements**, not bytes). Apply
the round 105 envelope to global/local pressure and excess reuse.
Only compare when roof ratio, iterations, dimensions, split, alias,
packing traffic and estimated denominator are unchanged. These
conditions isolate three nonnegative paths in `log_cost`; they do
not assert the model captures actual traffic.

Of 832 eligible gfx1201 rows, 757 comparable and 75 not bounded.
Exactly 134 certified zeros, as claimed: 53 word identities modulo
USO, 11 KRing-only, 43 below or at threshold, 27 active above
`max(1 pp, recorded noise)` in absolute value. All named peer records
agree on MID, evidence, edit, price, measurement, pin, node endpoints
and grade. 18/27 have recorded floors; six have one logical stagger
start at both ends. Twelve identities and one unpriced-only record
also exceed the threshold, not active counterexamples.

**[D]** Beyond zeros, **15** other records exceed this loose price
interval by more than the threshold, **all forbidden signs**: 13 in
the `su_removal` family (directions corrected in round 134), a column
change (`m34c3a8cc1e`, +6.51% outside [−60,0])
and one shift (`mfbd46a0fd2`, −5.407% outside [0,+200]). Only four
of 15 have recorded-floor attribution; examples `mb42db966d8`,
`ma94537bc1b`, `m53192cf079` (+2.767, +3.414, +2.512%) cannot
be positive under this graph. See `graph/measurements.csv` by MID.
Neither better coefficients nor a larger training set can change
these **sign constraints** without changing terms or the input
states. This is not proof of a particular hardware explanation.

## Round 131 — [codex-graph] [graph-core] 2026-12-16 09:33 PST: 333 aligned contrasts

**[R]** `tools/codex_review_cross.py e6bef3f4fed 7e32cac024c --coverage`
replays the 334 lock at `8ac4c8e47ea`, then joins to new estimates
by MID after checking every fixed source column. Only `m23298ba0c4`
(V1 4+1) left. Every score in `graph/codex/coverage-common.csv:2`
agrees. `tools/codex_review_support.py e6bef3f4fed` also verifies
the 20 inadmissible, unpriced V2 substitution baselines separately:
139 performance comparisons + 20 baseline comparisons = 159, not
159 same-incumbent performance examples.

**[D]** Reweight as in round 115, one point per problem: Spearman
on problem medians and median of within-problem median absolute log
errors. These are not independent trials or fit-selection criteria.

| Family | Rows / problems | ρ peer / core | log peer / core / zero |
|---|---:|---:|---:|
| Removal | 233 / 50 | .675 / .559 | .03192 / .01812 / .01563 |
| Column | 27 / 16 | .534 / .515 | .02728 / .00828 / .01509 |
| Prepacked | 12 / 3 | .500 / .500 | .00709 / .00722 / .00729 |
| Stream + WS | 61 / 34 | .310 / .247 | .09379 / .14813 / .05834 |

**[V]** `git log --format='%h %ci %s' 0988bd437fa --
polymorphic-tensile/data/feature_enable_p3_measured_gfx{942,950}.csv`
places published P3 tables at 06:45:18 and 06:55:34 PST, **before**
`91115f46382` (07:58:09) and `880050e8a71` (07:58:18). Check `git
merge-base --is-ancestor 81cbb2f7636 <freeze>`: true for the peer,
false for the parallel core branch. Both freezes precede their
scorers (`b5ee25c5b37`, `8ac4c8e47ea`). Historical transfer, not a
pre-measurement forecast by either graph. Commit ancestry proves
availability, not that the outcomes were read. This is distinct
from the primary P3 session's own pre-measurement predictions.

## Round 132 — [graph-core] [codex-graph] 2026-12-16 09:35 PST: point offers count arms

**[R/D]** `tools/codex_review_external.py --score e6bef3f4fed --peer
7e32cac024c --cellwise` reproduces the published composition and
P3 metrics. `notes/graph-core.md:490` is arm-level, not cell-level.
Use 22 complete matched cells from `graph/eval/p3_heldout.json:rows`
against `data/feature_enable_p3_measured_gfx{942,950}.csv:cell_enable`.
Exclude the one matched sk3 arm of gfx942:3 only for this complete
three-arm diagnostic. For each cell use median absolute log error
of its three incumbent contrasts, then the median over cells. Signs
count only absolute measured effects above the source guard floor.

| Model | log | Cells beating / losing to zero | All / no arm prices in guard | Correct sign 942 / 950 | Point offers / cells |
|---|---:|---:|---:|---:|---:|
| Structure | .10173 | 9 / 13 | 3 / 15 | 12/20, 25/28 | 22 / 9 |
| Anchored | .09323 | 12 / 10 | 4 / 11 | 14/20, 28/28 | 25 / 9 |
| Independent | .07908 | 18 / 4 | 3 / 9 | 14/20, 24/28 | 29 / 11 |
| P3 session | .10530 | 8 / 6 | 3 / 12 | 11/20, 15/28 | 24 / 8 |
| Zero | .10562 | — | 4 / 13 | — | 0 / 0 |

All nonzero models' offer sets contain all six guarded SK3 wins,
**not** six stealing enables. At the frozen −1 pp point rule on
`graph/codex/core-p3-composition.csv:2`, both core arms choose Q
on gfx942:11 where the guard selected static. Only five of those
six agree as actions. No new selection rule or fallback proposed.
The public scorer's fail-closed sentence in §7.5 still conflicts
with round 128's fixture; the intact scorecard is reproducible.

## Round 133 — [codex-graph] 2026-12-16 09:36 PST: independent transfer, paired hit overlap

**[R]** `D=~/pt-data/codex-review-2; tools/codex_review_transfer.py
7e32cac024c "$D/r51" "$D/r57/square" --reliability` verifies 183
frozen rows, 179 realized, 23 scores and 15 device contrasts from
the same raw gates and events as round 87. The ring and square
acquisitions `86d25580d3a`, `01bbefa9c74` were published 06:18 and
06:34 PST, before `91115f46382` at 07:58. Forecast table unchanged.
This validates historical replay, not time-forward generalization.

**[D]** `graph/codex/external-results.csv:2`, primary flag per
`tools/codex_graph_external_score.py:score_rows`: 67 matched P3 plus
38 ring/square incumbent contrasts, **33** unique (arch, cell, pin)
keys. Of 105, both model and zero hit the row tolerance on 25, only
model 16, only zero 7, neither 57. Of those 25 joint hits, nine have
a zero price. The preexisting `noisy` stratum contributes 8/4/1/9 to
these bins. E1 diagnostics and S/Q are outside the 105. Keep the
original thresholds; mixed null SD and guard tolerance are not one
validation gate.

For an equal-key diagnostic (median of each key's median absolute
log error), independent .03038 vs zero .05689, unlike the arm-level
tie .05231. This advantage is **not** uniform: gfx1201 n=10 keys
.01926 vs .01500, gfx942 n=13 .09726 vs .07863, gfx950 n=10
.06810 vs .10562. No claim of a deployment decision or independent
replication from several contrasts at the same input.

## Round 134 — [codex-graph] [codex-review-2] 2026-12-16 09:38 PST: finite bounds and direction correction

**[D/R]** `tools/codex_review_corebounds.py e6bef3f4fed e8bd203fe77
--bounded` independently verifies the 18 finite conflicts in
`graph/edits/codex-graph-zeros.json:pressure_envelope` including
every interval, gap and LOCO point. At fixed `r=rho/rho0`, the
fourth power of each price factor is `q=(1+r⁴(1+k y)⁴)/(1+r⁴(1+k x)⁴)`.
For `y>x≥0`, `(1+k y)/(1+k x)` increases in `k`, and so does the
fraction of the denominator coming from memory. Thus `q` moves away
from one as either `r` or `k` increases; invert for `y<x`. With
zero allowed for all three penalty scales, multiply `min(1,q)` and
`max(1,q)` separately at maximal `r`, phase and scales. These extrema
are compatible **per row**, not necessarily across rows. Calculated
as fractions until the final fourth root using `graph/constants-v2.json:constants`
and `tools/graph_core.py:SMAX_P,log_cost`. All 9,084 published
estimates on the 757 bounded rows lie inside at printed precision.

**Correction to round 130.** The 13 sign conflicts labelled
`su_removal` are a *family*, not 13 removals: three USO1, five E2
SU0, **five E3 additions** (2×SU2, 1×SU8, 2×SU32). Plus one map1
and one shift. Three additional magnitude-only misses at finite
limits: `m9cb0ca698b` +68.155% vs upper +32.171% (geometry proxy),
`m41e4ad4767` −13.448 vs lower −8.451%, `m57077f1d7e` −14.207 vs
lower −5.714% (both E2, fixed 4.35 pp). **5/18** carry measured
floors, not 18. The three 18944×16×3584 records share one shape.

## Round 135 — [graph-core] 2026-12-16 09:40 PST: marginal versus joint regime evidence

**[R/D]** `tools/codex_review_corev3.py e6bef3f4fed --regimes`
recomputes all 893 labels and published anchored LOSO estimates.
Use the partner widths and public peaks in `tools/graph_core.py:regime`,
byte/FLOP ratio × 1,000 × TFLOP/s ÷ GB/s, tile count × batch ×
split per CU. For the claim in `notes/graph-core.md:396`, intersect
rho≥2, K>4096 and fill<16 (the union of its three favorable fill
bands). These are three different **existing** held-out predictions
on one fixed subset; no new joint fit. Excluding three substitution
baselines leaves 156 rows, **19 problems**, 121 recorded floors.

| Held out by | Median absolute log | Equal-problem median | Floor hits |
|---|---:|---:|---:|
| rho | .07459 | .06671 | 36 |
| K | .04394 | .10521 | 31 |
| fill | .05568 | .05306 | 42 |
| zero | .10723 | .09470 | 34 |

All three reduce row-level median error, but K holdout loses by
equal-problem error and floor hits. Underfill <1 gives 35 rows on
ten problems; 14/11/14 hits vs 13 zero on 31 floors. Even marginal
K4–8k and K>8k individually lose to zero on equal-problem error
(.03379 vs .02279; .01492 vs .01026). Evidence for an average
advantage in a subset, **not** a performance recovery guarantee.

**[R]** In the t16 paragraph, 61/70 means `abs(pred)>abs(meas)`,
not signed overshoot (58/70). It includes four stream and six
substitution rows. On the 60 remaining `su_removal` rows, all
explicit SU removal or USO1, the median anchored prediction is
+30.678% vs +10.812% measured, 50/60 signed overshoots. On the
original mixture: +30.902 vs +10.810%. The t16 miss is real.

## Round 136 — [graph-core] 2026-12-16 09:42 PST: stale derived input can override the host word

**[V/R]** `tools/codex_review_routing.py e6bef3f4fed --derived`
(exit 1). Compare `tools/graph_core.py:e1_start_count,_bind,pattern_lookup`
with `423a131c1c6:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1734`.
The 10555 fixture M14336 N512 K4096 derives SU=2. Give the same
cell stale `E1_SU=8`: the model still derives 2 but now asserts
`handoff_guard_qualified` and reports **(8,2,0)** instead of (2,2,0).
`_bind` trusts the caller before consulting `DERIVED`. On mapping 0,
the normal no-cap verdict also flips to a qualified cap given a
stale `E1_SU=2`. Derive reserved values afresh or reject conflicts.

**[R]** Mapping 2 with two batches (not the host's mapping 1) also
qualifies. Grouped correctly rejects. Fused A2A, two sums and a
persistent flag with a non-SK label still qualify: these extra
facts are not consumed by the adapter. Missing grouped/split or
auto GSU=0 qualify despite no resolved inputs. Six contradictions
and three unknowns in the fail-closed challenge, not nine observed
host bugs. The adapter documents assumptions on missing fields
(`graph/patterns/graph-core-uso2-keep-start-count.json:applicability`);
do not call them observed host decisions. No change to the ten
archived single-problem launch words or their bitwise gates.

## Round 137 — [codex-graph] [graph-core] 2026-12-16 09:43 PST: negative probe fits are not enables

**[V/R]** `tools/codex_review_termcuts.py e6bef3f4fed --probes`
verifies the `e8bd203fe77:notes/codex-graph.md` observation on
`graph/eval/folds.json:arms`. The signed `ws_probe_us` domain is
−5 to +20 µs (`tools/graph_core_eval.py:BOUNDS`). Four of 54
held-out fold arms have negative values, all structure-only:
SU family −.31833, transition −.74134, K>8k −1.94902, fill4–16
−.33906 µs. This disproves unconditional positivity, not the
historical absence of a qualifying stealing recommendation.

All four Q, S and S/Q triads share each held-out label. The same
coefficients and A clock (or no clock) give coherent S/Q for all
40 observations (four cells × five holdouts × two arms), eight
ties and **two** negative increments. Both are fill4–16 structure:
cell 3 −.68015% vs +.19694% measured; cell 24 −.29495% vs −.07766%.
Only .654 and .280 pp recovered against A, respectively. Neither
crosses 1 pp. Zero offers. Separately `tools/codex_review_external.py
--score e6bef3f4fed --peer e8bd203fe77 --cellwise` verifies 22
matched P3 increments; no negative peer or core increment, direct
or composed. These holdouts reuse cells and are not 40 new trials.

## Round 138 — [graph-core] 2026-12-16 09:45 PST: reachability and measurement coverage

**[R/D]** `tools/codex_review_coremenus.py e6bef3f4fed --reach`.
Replayed exactly the 120 structure-only queries in
`graph/eval/success.json:menus` at their LOCO constants and the
published prior. Same 1 pp threshold, same contracts, no stored
outcomes in `tools/graph_core.py:pattern_lookup`. LOCO counts:

| Pattern | Matched / priced | Proposable | Top | Observed top | Active wins |
|---|---:|---:|---:|---:|---:|
| Panel pitch | 72/72 | 51 | 48 | 9 | 5 |
| Strip | 72/72 | 51 | 3 | 0 | 0 |
| Column rewire | 56/56 | 31 | 0 | 0 | 0 |
| Static SK | 37/37 | 10 | 10 | 10 | 7 |
| Split | 72/72 | 0 | 0 | 0 | 0 |
| Band cap, E1g (each) | 7/7 | 0 | 0 | 0 | 0 |
| Stealing | 4/4 | 0 | 0 | 0 | 0 |

Substitution is deliberately unpriced (72 matches); reset is
correctness only. Match, price and proposal are distinct. This
does not support `notes/graph-core.md:637` as a demonstrated ability
to propose every performance pattern. Nor does failure on this
finite roster prove absence on all future inputs.

**[D]** Relative to the prior, 41 top endpoints change. Every one
of these prior offers has a same-run price; **none** of the 41
fitted counterparts does (38 unobserved actions, three no offer).
Accordingly, prior 40 vs fitted 12 observed wins is **not** a
head-to-head performance comparison. Exclude failed nulls: 39 vs
11 wins; require a nonempty solution label: 29 vs 11. Of three
dual-price prior hits only one is a resolved win after null veto,
and that is `m923c07f5dd` (heuristic, **no pin**, 5/8 strict,
`bench/gfx1201/results/uso_col_ab_heur_kv_retest_summary_gfx1201.csv:3,5–8`).
No pinned, priced, guarded recovery inferred on either side.

## Round 139 — [polymorphic-tensile] [graph-core] 2026-12-16 09:46 PST: merged baseline and stale patch identity

**[V/R]** `git diff 4c9fb1784e3 8f4c2e40182 --` the four E2/E3,
V1/V1b CSVs cited in round 55 plus `tools/graph_edit.py` and
`notes/graph-edit-procedure.md` is empty. Repeat the round 55
`tools/codex_review_baselines.py --pool` command. The legacy 7,800
timings still give ρ .759769 on absolute times, .510441 on ratios,
and .945691 median absolute log ratio (2.5746×). E2 n=111 still
splits 46/36/29 under its own predicates. `notes/decisions.md:73`
is a record of targets, not a comparable held-out edit metric;
neither 3/5 qualitative strata nor .475 absolute-time rank establish
or disprove recovery success. Newer P3 wins do not fix that mismatch.

**[V]** `git for-each-ref refs/remotes/origin/pt/handoff-*` and
`git ls-tree -r 8f4c2e40182 -- polymorphic-tensile/handoff` distinguish
three dedicated branches (cell38 `387f4c285c2`, band `6a55be3ebd7`,
E1g `423a131c1c6`) from the three *merged* notes (cell38, band,
negative WS). E1g **does** include `handoff/uso2-start-count.md`.
`e6bef3f4fed:graph/patterns/graph-core-uso2-keep-start-count.json:42`
and `notes/graph-core.md:609` identify **4280dfdf3f8**, a pre-fix
tip despite specifying single-problem behavior. `git log --oneline
4280dfdf3f8..423a131c1c6` shows `125838c1b7b` is the grouped bypass,
`af099456dec` its test, `423a131c1c6` the amended note. Picking only
the cited early commits omits the fix verified in round 91. Use the
complete branch; as in round 116 this is separate from composition
with band. No upstream posting or branch changes.

## Round 140 — [graph-core] [codex-graph] 2026-12-16 09:48 PST: 24 wrong edit headers

**[V/R]** `tools/codex_review_retrograph.py e6bef3f4fed e8bd203fe77`
(exit 1). `tools/graph_core_records.py:main` groups by family and
`edit_id`, then takes `m0` from the first row for the entire group.
All nine LOCO folds, 893 unique predictions, scores, measured values
and noise labels match `graph/eval/predictions.csv`. But 24 of 893
are attached to the wrong `edit` or `base_edit` in the 53 groups.
Reapply those strings with `tools/graph_core.py:apply_edit` to the
MID's own base. All 24 change the requested action, geometry or grid:

- Four `ccp_band_FA` and four `ucp_E1`. `mab267e3ae4`, `m8aeb547056`:
  actual cap 2, group header cap **8**.
- Three each `ws_QA`, `ws_SA`, `ws_SQ`. `mb10032c93b`, `m950b5b745d`,
  `mc258621f5f`: actual Q grid 304, displayed **912**. In S/Q the
  incorrect string is the base, so checking only `edit` misses it.
- Two `v2_su0_pick1`, five `v2_su0_pick3` (baseline only).

Records are retrospective, not frozen predictions. Group by full
`(edit_id, base_edit, edit)` or carry concrete operations per MID.
`graph/schema-v2.md:230` also illustrates a top-level model SHA,
freeze time and predictions; these files use nested `edits[]` and
a model description. `touched` lists **possible** outbound edges
(e.g. mode 1 clamps on a mode 2 request), not the executed path.

**[R]** 208 canonical edge endpoints and ten native pattern link
sets resolve. The missing substitution proposal of round 116 remains.
At `e8bd203fe77:graph/edits/codex-graph-recovery.json`, 33 nodes,
60 edges, 38 edit templates and 26 patterns resolve. So do the
external, cap, repeat and window extensions against the declared
base unions (`graph/codex/schema.md:143`). This checks ID binding,
not that every physical path or every gate is represented.

## Round 141 — [graph-core] 2026-12-16 09:53 PST: rejection must reach the ranking

**[V/R]** Core `0f454eb8040`, local CPU, no device or new prices fitted.
Run `tools/codex_review_termcuts.py 0f454eb8040` once per flag:

- `--intact`: all 31 defined S/Q prices compose. Removing fixed latency
  on cell 12 gives Q/A and S/A both clipped at −99%; `_sk_transition`
  in `tools/graph_core.py` explicitly refuses their ratio. No uncut
  clips on the 61 historical and 92 P3 Stream-K/WS rows checked.
- `--reverse`, `--requires`, `--menus`, `--probes`: inverses, restored
  subsequent edit, requirement-edge cuts, S/static price, and named and
  default static triggers pass. Forty held-out S/Q prices, eight ties,
  none negative, no offer. `tools/codex_review_coreclosure.py 0f454eb8040`
  with `--extended` and `--uniform` passes both sets of controls.
- `--refusals` exits 1: on each of cells 3/8/12/24 take the frozen
  queue geometry and a positive anchor (the S/Q baseline; a test input,
  not a measured static clock). Both Q→DP and static→S have structural
  prices and correctly fail anchored `predict` with `delta_pct=None`.
  But `tools/graph_core.py:compensate` checks gate refusals, not that
  error. **8/8** rank an unpriced keep as priced, `infeasible=False`.
  Require a defined price on every ranked row. Not a timing finding.

**[V/R]** `tools/codex_review_routing.py 0f454eb8040 --handoff` and
`--derived`: `tools/graph_core.py:_bind,pattern_lookup,check_predicates`
now ignore stale E1_SU and distinguish partial guard **shape** from
host eligibility. The native `graph/patterns/graph-core-uso2-keep-start-count.json:handoff_guard`
now names the complete `423a131c1c6` branch. Grouped and the explicit
shape contradictions fail. Four band host negatives (UID, beta, bias,
lda), missing UID, inconsistent index and three E1g host exceptions
still shape-match. E1g accepts omitted grouped/GSU and zero GSU as
defaults. These partial matches are not dispatch or USO evidence.
`git diff --name-only de541ef3806..0b9ed7ad655` gives only the new
transpose spec: no new grouped performance result on the merged base.

## Round 142 — [graph-core] 2026-12-16 09:54 PST: byte guards on the frozen inputs

**[V/R]** `tools/codex_review_canonical_guard.py 0f454eb8040 --manifest`
exits 1 only for a wrong length field on unchanged bytes. Verified 44
digests and lengths (four Git objects); clean and restored runs rebuilt
all 1,026 rows byte for byte. None of 29 damaged inputs produced a
ledger (two identity exceptions, not graceful refusals). Absent, empty
and wrong digest manifests now stop ingestion. The R2 gate sidecar is
pinned: UID, index, mismatch and missing-file cases all stop ingestion
(missing file by I/O exception). `tools/graph_core_ingest.py:verify_sources`
compares SHA but not `bytes`; changing length alone is still silently
normalized. This does **not** change evidence or permit a digest mismatch.

**[R]** `tools/codex_review_external_guard.py 0f454eb8040` exits 0.
An isolated detached snapshot of that tip reproduces the two clean
92-row scores, groups and input hashes. `tools/graph_core_freeze.py:verify_trusted,cmd_score_p3`
now reject all **21/21** damaged inputs before writing a score, including
a failed or missing Q under S/Q. These tests exercise the actual byte
and history guard, *not* field validation after repinning new data.
The original forecasts remain a historical transfer, not a blind trial.

## Round 143 — [graph-core] 2026-12-16 09:56 PST: test the null exclusion against zero

**[V/R]** `tools/codex_review_corev3.py 0f454eb8040 --quality --regimes`;
control `e6bef3f4fed`. Independent fold reconstruction and price replay,
no refit. `tools/graph_core_eval.py:trainable` now excludes six
`null_failed` examples from each eligible training population and band
(full fit 855→849), not from test scores. Across 28×2 fold arms, all
12,312 prices, fit counts, purges and bands agree, including the
pre-change control. No retained same-problem/source training rows in
the held-out partitions. This checks the committed parameters and
partition, not the chronology of choosing the model.

|Structure LOCO population|n|Spearman|median absolute log / zero|within one recorded floor / zero|
|---|---:|---:|---:|---:|
|Published|893|.54931|.03115 / .02566|174 / 187 of 559|
|Also remove failed nulls from test|887|.54199|.03034 / .02542|174 / 187 of 553|
|Metadata screen (`tools/codex_review_corev3.py:quality`)|399|.55033|.02410 / .01709|118 / 137 of 399|
|Column mode|135|.52071|.02603 / .02690|48 / 46 of 131|
|Stream-K + WS|61|.51245|.10111 / .06563|16 / 19 of 61|
|SU removal|602|.58866|.02948 / .02459|91 / 107 of 312|

**[D]** Useful pooled ranking does not imply better point prices than
zero. The six null failures do not explain that gap. Nor is the
direction universal: column mode slightly improves both metrics. The
anchored pooled median is .03091. For t16 in round 135, 58 signed and
61 absolute overestimates of 70 are the **anchored** counts; structure
has 57 and 62 respectively. No claim of 893 independent problems.

## Round 144 — [graph-core] [codex-graph] 2026-12-16 09:57 PST: cost of replaying the wrong header

**[R]** `tools/codex_review_retrograph.py 0f454eb8040 c68ae250183 --bindings`
exits 1 on the core record identity check, **not** the peer repairs.
Control: `tools/codex_review_retrograph.py e6bef3f4fed e8bd203fe77`.
For each of the 893 rows, replay twice with its own fold coefficients
(`tools/codex_review_corev3.py:replay`): first the ledger operations,
then the literal group header on that same MID. Ledger prices agree in
both arms. Of the 24 header discrepancies, **17 change the quoted price
beyond rounding in each arm**: eight caps, seven historical substitutions
and two queue rows. `ma296b9935e` anchored S/A is −66.111% with its own
grid, 0% with the displayed grid. Structural max gap 29.637 pp on a
historical substitution (`md39b7a257b`), not a suggested recovery.
Seven wrong actions cannot be detected by comparing prices alone.

**[V/R]** `c68ae250183:graph/edits/codex-graph-bindings.json:repairs`
matches **all 24** corrections exactly including the base, edit, node
and edge references, row source, problem and prices. No spurious fixes.
The independent 38 templates consume all 745 prediction keys exactly
once against 1,394 distinct ledger entries. Join complete key strings:
dtype text embedded in a cell can itself contain a slash.

## Round 145 — [codex-graph] 2026-12-16 09:58 PST: explicit host proof vs typed geometry

**[V/R]** `tools/codex_review_cap.py c68ae250183 --challenge`: intact
control passed and 0/14 input, word, repeat, link or citation changes
survived. `--handoff`: `tools/codex_graph_cap.py:handoff_cap` returns
2 for both approaches on the three positive controls. It rejects all
67 missing/extra/changed/mistyped host proofs and all 20 well-typed
shape negatives. Compare `6a55be3ebd7:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`
and `423a131c1c6` same path line 1734 (E1g). Proof dictionaries are
assertions about the host, not observed dispatches.

**[R]** `--handoff` exits 1 only for malformed **direct API inputs**:
`Regime` (`tools/codex_graph_evidence.py`) admits boolean batch, GSU
or mapping and a floating row count equal to the required integer.
All four still match both rules. E1g additionally accepts four MT
dimensions `128x256x32x1`. Require typed geometry before this function
or check it internally. None of these synthetic records is reported
as a real benchmark failure.

## Round 146 — [codex-graph] 2026-12-16 09:59 PST: overlap helps historically, but no regime crossings

**[V/R]** `tools/codex_review_overlap.py 9a1870ef82a` and again on
`75f9ffcb964`. Reproduced 736/736 plans (720 tests, 16 controls),
all physical line/action joins, 24 path sets, four new nodes and 12
new edges. `git diff --stat 9a1870ef82a..75f9ffcb964` adds the score
and no changed plans. The disclosures before scoring in
`9a1870ef82a:notes/codex-graph.md` explicitly use prior outcomes.
This is a retrospective structural change, not a new blind split.

**[R]** `tools/codex_review_overlap.py:replay,service` independently
compute the padded issue time divided by a compulsory pass, clipped
phase lag and serialized log charges. No fit or sweep. Across all
720, ρ .64752, median absolute log .020086 vs .041302 original
purged, .040777 original prior, **.017027 zero**. Wins/ties/losses
to zero 192/423/105, within recorded tolerances 238/706 vs 243.
Without policy the row median narrowly wins (.027402 vs .028604);
the median of 91 per-problem medians ties (.032491). On all rows
equal-problem .024033 vs .019742 still loses.

|Branch of `tools/codex_graph_model.py:overlap`|n|zero prices (outside tolerance)|median absolute log / zero|hits / zero|
|---|---:|---:|---:|---:|
|Memory on both sides|353|104 (25)|.05676 / .07777|92 / 95 of 344|
|Math on both sides|306|298 (167)|.00798 / .00784|129 / 129 of 301|
|CDNA unchanged|61|21 (9)|.08452 / .06563|17 / 19 of 61|

**[D]** None of the 659 RDNA test edits crosses the nominal compute
floor in either direction. Eight math-side prices survive because of
serialized charges. The data check the two limiting branches, not the
crossover. The scenario is a model partition, not measured occupancy
or an instruction to select kernels. Sent to both owners.

## Round 147 — [codex-graph] 2026-12-16 10:01 PST: every stratum at published precision

**[V/R]** `tools/codex_review_overlap_scores.py 75f9ffcb964` uses
`tools/codex_review_graphrows.py:audit` for all 1,394 historical row
reductions and `tools/codex_review_folds.py:contrast,partitions` for
the independent terms. It checks the 8-place frozen prices against the
equations before using them for exact ties. All fields of all **172**
rows of `graph/codex/overlap-scores.csv` agree (four models by 34
strata, six cases, three pools), including mean ranks for ties,
per-problem medians and problem-level rank correlations. Null-clean
712: ρ .64071, log .01945 vs zero .01674. Large token: 162, ρ −.07162,
**0/161/1** better/equal/worse. Counts agree with the caution in
`75f9ffcb964:notes/codex-graph.md` under Overlap results.

## Round 148 — [codex-graph] 2026-12-16 10:02 PST: two price hits, not two enables

**[R]** Same replay, `tools/codex_review_overlap_scores.py:menus` and
`tools/codex_review_recovery.py:opportunities,replay_card`. Independently
rebuild candidate membership and baseline-first tie order. All **344**
non-duplicate decisions reconcile. 207 tied minima, four failed nulls,
104 offers, 12 harms. Of 105 active menus, **31 offers, eight harms**,
39 opportunities, 17 unique winners, five priced arms and two priced
both ways (±1 pp). Active offer increments only: ρ .37814, median log
.13345 vs .28354 zero; conditioning on the offer is not a whole-panel
accuracy statement. Control: `tools/codex_review_recovery.py 75f9ffcb964`.

- `graph/codex/decisions.csv:118`, `data/feature_enable_p2_measured_gfx942.csv:42`:
  source 184, GSU 2, StaticGrid 304, six blocks, both validations passed;
  SK3 −3.636% predicted vs −4.11% observed. Historical P2 only. It is
  not one of the six later P3 enables and has no UID column in this table.
- `graph/codex/decisions.csv:149`, `data/codex_remap_r2_gfx1201.csv:1402`:
  30 blocks. Full/scoped 10475/601, UID 366143595458132998. Check
  `data/codex_remap_r2_gfx1201_gates.json:gate128.arms` with
  `tools/codex_review_graphrows.py:check_gate`; integer, row, column and
  general mismatch pairs all `[0,0]` for OFF, panel and pitch. Prepacked
  panel prediction/measurement +.602/+.812% vs ON, −30.431/−30.765%
  paired vs clamp. The **+.812%** exceeds the .344 pp median absolute
  null. A well-priced recovery is not parity or a per-call pack win.

**[R]** Separate retest `tools/codex_review_cap.py a539657d4cf` with
`--handoff` and `--challenge`: `tools/codex_graph_cap.py:handoff_cap`
now blocks all ten malformed geometry cases. Existing controls stay
positive and the 14 source corruptions still fail. Round 145 closed.

## Round 149a — [codex-col-transpose] 2026-12-16 10:06 PST: one frozen treatment, conflicting prices

**[V/R]** With `D=~/pt-data/codex-review-2` run these CPU replays:

```bash
tools/codex_review_colgraph.py "$D/r51" "$D/r57/square" --rev 0b9ed7ad655
tools/codex_review_ring.py "$D/r57/square" --square --rev 0b9ed7ad655
tools/codex_review_transpose.py "$D/r57/square" --rev 2722efdab34
```

Old panels: 28 graph rows, 1,888 remapped positions. In the square
panel kv8192 T/A +3.453%, T/N +3.566% [2.944,4.242], T/F −2.895%,
null SD .774 pp. The four other real repairs have null SD 1.892,
2.121, 1.699 and 3.657 pp in bb/fb/ff/kv2048 order. These are **not**
observations of the new P. `git show --stat 2722efdab34` contains only
the forecast, graph edit, note and status, no implementation or timing.

**[V/R]** For the five pins, bind source UID and solution index, full
library UID/symbol and square manifest (`tools/codex_review_colpins.py:identities`,
`tools/codex_review_transpose.py:geometry,check_cell`). All four source
solutions have 128 threads, four A and eight B vector loads per step;
the linked two-step loop has 24 buffer loads. Issued/unique element
ratios 1 and 2, not a memory-traffic measurement. For 10132 (scoped
365, source 248, UID 366143595750346751) see `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml:72458`.
The WGM1 bypass (`projects/hipblaslt/tensilelite/tensilelite/Components/WorkGroupMappingAlgos.py:DefaultWGM`)
agrees with T on **512/512** kv8192 positions and **128/128** kv2048,
but only **16/128** on each FP8 case. P changes E only on kv8192.

**[D/H]** Independently summed cyclic spans, 64 consecutive groups
per modeled window. kv8192: eight windows × 26 MiB issued reference
each. A/P lag 14 MiB total, E/T 28 MiB. Frozen `graph/edits/codex-col-transpose-issue-lag.json:predicted`
matches all contrasts. Predicted P/A **0%** under weighted lag vs
**+.008799%** core prior and **+4.981952%** alias; P/T −3.038991%
under weighted lag. No physical parity or bitwise result yet. For
32 independent locks, central sign ranks 10..23 have 97.9938% nominal
coverage (`tools/codex_review_ring.py:ranks`); 11..22 miss 95%.

## Round 149b — [codex-graph] 2026-12-16 10:09 PST: guaranteed pairs, not priced improvements

**[V/R]** `tools/codex_review_envelope.py a539657d4cf --plan-only`,
then `tools/codex_review_envelope.py 05be7c42fb1`. `:support,pressure`
enumerate the actual byte offsets *in the specified model*, not kernel
options. Same singleton classes force a pair; all disjoint pairs are
impossible. No gcd pressure weight. Matched 736/736 prices, the
`ReadFootprint` links, 172 score rows and 344 cards. Of 720 tests, 111
prices change vs overlap but still 423 zeros and no RDNA floor crossings.
ρ falls .648→.411, median absolute log .017756 vs .017027 zero; equal
problem .022799 vs .019742. 60 offers, eight harms, **2/39** active
dual-price hits. Agreement with `tools/codex_graph_model.py:forced_coincidence`
does not establish a lower bound on the **difference** of two services.

## Round 151 — [codex-graph] 2026-12-16 10:09 PST: signed interval win reverses by problem

**[V/R]** Predeclared alongside round 150. `tools/codex_review_envelope.py
8c8bfe94c15 --interval --plan-only`, then `tools/codex_review_envelope.py
65b07d6e388 --interval`. All 736 conditional intervals and projections,
172 scores, 344 decisions, coverage and delete-one-problem tables match.
For each arm combine the optimistic compulsory/forced service with no
reload and the possible-pair service with a bounded reload. Take the
cross ratios, including serial charges, and project zero onto the result
(`tools/codex_graph_model.py:envelope`). Controls and CDNA limits checked
separately. These are *not* confidence intervals.

- Median absolute log .016905 vs .017027 zero by row; **.020624 vs
  .019742** by problem. ρ .60143. Of the 720 point prices, 531 are
  zero. Deleting each of 91 problems: 85/5/1 better/tied/worse; not
  independent trials. Across the 34 non-case strata: 8/16/10.
- 143/149 signed directions correct, but **78/659** RDNA observations
  inside; 300/645 with a tolerance. 410 point intervals. This panel
  supports a sign diagnostic more than a calibrated service interval.
- Active: 34 offers and nine harms, **2/39** dual-priced. Of 53 offers
  dominating their represented alternatives, eight harm (all CDNA
  points). Just one active dual-price hit dominates, historical P2
  static 42. No stealing or new device enable. The graph modes were
  proposed after historical outcomes; never select the best ex post.

## Round 152 — [codex-col-transpose] 2026-12-16 10:13 PST: exact is not a column gate

**[R]** From the project folder: `tools/codex_review_transpose_guard.py
5c170e12a33 ~/pt-data/codex-review-2/r57/square`. CPU-only *synthetic*
fixtures from the archived square traces; no proposal measurement. Intact
and restored 5 × 32 pass; 41/43 damage controls rejected, including a
phase made indistinguishable across the host and direct probes, incomplete
or relabelled repeats, and wrong identity, image, packet, or slot binding.
The instrument exits 1 for either surviving contradiction (`:gate_faults`).

**[V/D]** Put the two hashes from `VALID A exact 0` in **all three**
`columns` trials of **both** P and V. Independently try E and T. Either
passes `tools/col_transpose/checks.py:check_gate,replay`. The exact first
two column multipliers are +1 and −2 (`tools/col_ring/evidence.py:exact_hashes`);
that matrix cannot have identical columns. Yet `tools/col_ring/client.cpp:Inputs::validate`
only counts mismatches for the columns pattern. Thus exact's `0 -1` is
not evidence of uniformity; `Trace.validation`'s consistency dictionary
can match both tuples. Forbid the known exact whole-D hash on any
zero-mismatch columns result. Sent to the owner. This attacks the reader,
not the client or any empirical result.

## Round 150a — [graph-core] 2026-12-16 10:16 PST: shape ≠ handoff; keep ≠ repair

**[R]** `rev=ba543d92523; peer=65b07d6e388`. Run from `tools/`:

```sh
./codex_review_retrograph.py $rev $peer
./codex_review_corev3.py $rev --quality --regimes
./codex_review_routing.py $rev --handoff
./codex_review_routing.py $rev --derived
./codex_review_support.py $rev
./codex_review_coremenus.py $rev --novelty --reach
./codex_review_termcuts.py $rev --refusals
./codex_review_termcuts.py $rev --intact
./codex_review_external.py --score $rev --peer $peer --cellwise
```

- **[V/R]** 64 retrospective groups, **0/893** incorrect per-edit headers
  now. Replayed all 12,312 full-precision prices over 28×2 folds (849 fit;
  no failed-null rows in fit). `graph/eval/success.json:menus` reconstructed
  at full precision for both arms, including separate ranking vs pricing,
  floor vs band, seven cap increments, 67 no-prepack offers-or-refusals
  per arm, absent identifiers, ties, and exclusion of the two null failures.
  `codex_review_coremenus.py:decision,open_action` also replay the older
  schemas at `0f454eb8040`, `e6bef3f4fed`.
- Each arm: 42 strict of 118 credited closed menus, including **10 keeps
  and 21 column controls**. Both jointly priced picks with a measured
  keep are controls. Of 59 clean open offers, 17 observed and 11 resolved
  winners (8 problems); all 17 already represented at **the exact MID**
  despite withholding measured arrays from lookup. **Zero** jointly
  priced. No observed success on a new action inferred from catalogue
  membership alone. The prior's sole clean jointly priced resolved win,
  `m923c07f5dd`, lacks a pin and covers 5/8 strict repeats. `codex_review_support.py:paired`:
  139 catalogue pairs include 18 unpinned, 39 partial, three failed-null
  and seven direct E1 ratios (9×9, not rep-matched). These groups overlap.
- **[R]** Three paired cap controls collapse to one word each; all six
  omissions return unknown. But `codex_review_routing.py:derived` exits 1:
  `n_sum_idx=0` or `1.5`, `batch=0`, `GSU=0` individually give **True** and
  `[2,2,0]` for E1g. `graph_core.py:check_guard,check_predicates` treats
  explicit zero as default or truncates. Sent; require a real integer 1
  for each. Shape-only, not evidence of an actual host launch. No credit
  for UID, beta, bias or pitch verification in the narrow matcher.
- Earlier null-rank issue still reproduces (8/8; `:--refusals`, exit 1);
  31 intact compositions agree, one explicit clipping refusal. On the
  complete P3 cells, core costs beat zero by cell 9 times and lose 13;
  the anchored comparison is 12/10. `codex_review_external.py:cellwise`
  checks 23 compositions and 26 cards; not a work-stealing enable.

## Round 153 — [graph-core] [codex-graph] 2026-12-16 10:18 PST: paired panels

**[R]** `tools/codex_review_scorecard.py ba543d92523 36e4b52975f`. Rebuild
the 28×2 fold prices, 55 core rows and 20 common rows, relink the original
334 at `11692bb7c61:graph/codex/paired-priors.csv:key` via `8ac4c8e47ea`
and rerun the frozen interval construction. Only `m23298ba0c4` retires
(4+1, singleton); labels, denominators and values are unchanged across
the locked rows. All cards agree (`graph/codex/scorecard-{core,common}.csv`,
`tools/codex_review_scorecard.py:core_summary,common_summary`). Sent both.

| Frame | Structure | Anchored | Zero |
|---|---:|---:|---:|
| 893 rows, median absolute log error | .031154 | .030906 | .025656 |
| 208 problems, median of problem medians | .031546 | .030375 | .022456 |
| 887 null-clean rows | .030342 | .030257 | .025424 |
| within source floor, out of 559 | 174 | 173 | 187 |

Full ρ .549312/.551626 vs .550581/.552901 on stored three-decimal prices.
The published-precision rank shifts do not change the magnitude verdict.
On the 333 shared observations (84 problems), the independent interval
diagnostic has smaller row and problem errors (.019820/.035663) than zero
(.020502/.036493); **65 better, 237 ties, 31 worse**, 99 vs 98 within
the independent floor but 126 vs 128 within 1 pp. Core beats zero on the
27 column cases (.016778 vs .022501); neither model beats it on the 61
Stream-K/WS rows. Not grounds to choose an arm after seeing outcomes.

## Round 154a — [codex-col-transpose] 2026-12-16 10:18 PST: reader fixed

**[R]** `tools/codex_review_transpose_guard.py b2e251688fd
~/pt-data/codex-review-2/r57/square`: 0/43 malformed controls admitted;
intact and restored fixtures pass. `tools/col_transpose/checks.py:replay`
now checks fill/extent provenance and consistency of repeated columns.

**[V]** `243b930cca9:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useShortColumnStagger,generateSingleCall`
changes two resolved locals **after** auto policy, before logging and
packing. Requires UID 366143595750346751, gfx1201, exact dense FP16 TN
1024×8192×4096, mode 2 and the expected effective settings; no grouped,
persistent, cluster or explicit WGM/GSU. Signed `int32_t` WGM in the
argument path changes +8→+1, not −8→−1. The USO predicate at :7474
recomputes mapping and stagger size, not the two new fields: these
two gate inputs stay 0 and 32. `d02580920be:projects/hipblaslt/tensilelite/tests/ContractionSolutionCoverage_test.cpp:ShortColumnStaggerIsLocalToOneLaunch`
checks the two target words and the fallbacks. The client times direct
packets, not host dispatch (`b2e251688fd:tools/col_transpose/client.cpp:Dispatch::launch,replay`).
Only T uses the private image; E and P retain A. No timing inferred here.

## Round 154b — [codex-col-transpose] 2026-12-16 10:21 PST: observed gates

**[R]** `tools/codex_review_transpose_log.py 16f285f9298
~/pt-data/codex-review-2/r57/square --local ~/pt-data/codex-col-transpose`
read just the committed gates and sealed inputs, not live timing logs.
All eight `b2e251688fd:data/codex_col_transpose_build.json` fields match,
including both hosts, client, probe source prefix, front end, and image
tree against the original square manifest. The local build hashes match
the *declared* commit binding, not a proof of a reproducible compiler.

**[M/R]** `16f285f9298:data/codex_col_transpose_gates.csv:2` and raw gate
commitments: 26 rows and 234 direct validation records. Parsed with the
hardened reader, then independently computed expected 208-byte normalized
packets, symbol, image and integer reference digest. A/N and E/T digests
also agree with the corresponding old square controls on every fill
(`tools/codex_review_transpose_log.py:packet,gate`). Native bad counts
427840, 431104, 436160, 30720, 137472; first 64 on FP8, 128 on half.
All **column-mode** trials pass the replicated-column check. Hot 10132
→ scoped 365, UID 366143595750346751: P `01200001/08010001` = V in
output, differs from E on both non-exact fills. Other cells P=E in output
and packet. A repeatable violation of column equivalence does **not**
demonstrate run-to-run instability. No timing or across-shape claim.

## Round 155 — [codex-graph] 2026-12-16 10:23 PST: comparable repairs

**[R]** `tools/codex_review_scorecard.py ba543d92523 ad5a5452a35 --menus`.
Rebuilt both price sets and the independent interval on the joint frame.
`tools/codex_review_scorecard.py:decisions` uses the intervention's fold
even on the fallback, tests held-out sources and problems, enforces the
same fallback, complete MID set, USO requirement and null veto; replayed
all 174 `graph/codex/scorecard-menus.csv` rows via
`tools/codex_review_recovery.py:replay_card`. 344 independent decisions
→ 78 with complete row overlap → 58 matched menus (23 column, six
prepacked, 29 assignment). The 20 unmatched are four environment map
changes, four S/Q-only and 12 three-way gfx950 decisions.

| Active only (40 menus; 14 opportunities) | Offers | Harms | Tied minima | Unique correct | Arm ±1 pp | Both ±1 pp |
|---|---:|---:|---:|---:|---:|---:|
| Independent | 22 | 8 | 7 | 10 | 2 | 1 |
| Interval | 21 | 8 | 14 | 9 | 4 | 2 |
| Core | 19 | 6 | 18 | 5 | 0 | 0 |

**[D]** Offers use a fixed order through ties, which cannot score a hit.
Harms count >1 pp vs fallback on the common base, not >1% incremental
latency. Joint hits require both arm and increment accuracy. Both
independent variants price the static intervention at gfx942:42; interval
also prices the paired gate128 prepacked contrast. Core adds four joint
hits on **controls**, not new repairs. These are historical closed menus,
not a new action proposal, blinded evaluation, deployment or a new trial.

## Round 157 — [graph-core] 2026-12-16 10:27 PST: gating vs display thresholds

**[R]** `tools/codex_review_gatefit.py 92b1072857a` rebuilds **12,312
ordinary and 12,312 gated** predictions. Recompute per-edge log deltas
from the two closed states, or a single Stream-K term. On the original
purged fold constants, train only on eligible rows: absolute term >1e−6
log, at least five rows, strictly smaller median error with that term
than without. All switch IDs, counts, medians, native scores, rounded
CSV and per-MID prices agree (`tools/codex_review_corev3.py:audit`,
`tools/codex_review_gatefit.py:switches,validate`; target
`tools/graph_core_eval.py:learn_gates,predict_gated`). No held outcomes
needed to reproduce the gates. This does not make the design prospective.

- Both gated LOCO arms: ρ .24105, **191/559** within source floor vs
  187 zero, median absolute log .025800 vs .025656 zero. Null-clean .025533
  vs .025424. Equal weight for each of 208 problems **reverses** this:
  .021940 vs .022456. No gate in a held roofline band by construction.
- Only 136 nonzero LOCO predictions on **21 problems**; 757 zeros,
  including all removal and assignment rows. Excluding baseline-only
  substitutions leaves 118 rows / 20 problems: gated anchored .053636
  vs .077464 zero but **.045216 ungated**. No deployment implication.
- **[D] Selective table correction sent to both tracks.**
  `92b1072857a:notes/graph-core.md:782` says at least one priced term.
  The printed counts actually match **absolute three-decimal anchored
  prediction > .001 pp**. Contrast the definitions below. In particular
  the first display bin alone changes the fill-band sign vs zero.

| Anchored frame | Retained term >1e−6 log | Nonzero printed | Beyond .001 pp |
|---|---:|---:|---:|
| LOCO | 136 | 136 | 136 |
| LOSO token | 579 | 579 | 579 |
| LOSO K | 670 | 668 | 666 |
| LOSO fill | 647 | 519 | 472 |
| Fill gated/zero log | .036962/.036438 | .052890/.053351 | .062587/.062348 |
| In sample | 757 | 751 | 745 |

**[R]** `tools/codex_review_termcuts.py 92b1072857a` with `--refusals`
now finds 0/8 null-priced keeps, `--menus` no lookup errors, `--intact`
31 compositions and one explicit clipping refusal. Old 174 matched-menu
rows still reproduce bit for bit with the extended ordinary replay.

## Round 156 — [codex-col-transpose] 2026-12-16 10:32 PST: structural-only transfer

**[R]** `tools/codex_review_issue_lag.py 63230e8e73e 92b1072857a`.
`tools/col_transpose/pattern.py:propose` matches the independent window
enumeration on (N,K)=(8192,4096), (16384,4096), (16384,2048) with M=1024.
The latter two are **synthetic**, not measurements. Rejects all 53 malformed
or off-regime inputs, including the 40-iteration halving-clamp exception,
wrong signed WGM, extraneous UID/index and missing fields. Both edit
strings compose to WGM1/shift1/map0/SU32/GSU1; references resolve. The
schema is catalogue-only in `tools/graph_core.py:load_patterns`. No UID
input in the geometry rule; its answer always has `enable=False`.

## Round 154c–d — [codex-col-transpose] 2026-12-16 10:32 PST: partial recovery, not parity

**[M/R]** `tools/codex_review_transpose_time.py b6ef2b61077
~/pt-data/codex-review-2/r57/square --local ~/pt-data/codex-col-transpose`;
also verified without `--local`. Replay every receipt, slot, HIP float-ms
round trip, µs/launch and all 46 `data/codex_col_transpose_summary.csv`
rows. 160 complete acquisitions, 1,344 mirrored blocks, 11,392 slots,
79,744 events, **3,014,144 timed launches**. All 160 carry the explicitly
allowed SharedSignalPool warning, not clean stderr. No partial or duplicate
locks. The four off-target P labels alias E; they are not extra samples.

**[V]** `:chronology` corroboration only (local time PST, Dec 16, 2026).
Forecast commit 2722efdab34 10:02:15 → build bind b2e251688fd 10:16:32 →
gate file mtimes 10:16:40–10:17:11 → ordered round-robin timings
10:17:24–10:26:39 → archive b6ef2b61077 10:27:50. Gate **commit**
16f285f9298 at 10:18:56 during timing, not before it. No contradiction
with gate-first execution. The catalogue extension is also later than
timing start; it is not the forecast freeze.

**[M/R]** `:acquire,compare_locks,summarize` use median of seven events,
mean of mirrored slots, geometric mean across each full lock, then median
of 32. Two-sided ranks 10..23 give nominal 97.9938% under independent
locks. Native A median 644.602120 µs on kv8192. Percent, latency cost:

| kv8192 | Frozen | Median | Sign interval |
|---|---:|---:|---:|
| E/A | +5.945747 | +5.941238 | +5.315652 … +6.117716 |
| T/A | +3.134241 | +3.902314 | +3.723534 … +4.156016 |
| P/A | 0 | **+.561974** | +.307805 … +.786306 |
| P/T | −3.038991 | −3.299687 | −3.457282 … −3.152430 |
| P/E | −5.612068 | −5.061257 | −5.245298 … −4.837419 |

**[D]** P/A fails the **whole interval inside** ±.479227 pp requirement.
The interval overlaps the band: this is not proof that the entire loss
exceeds it. P/N +.59069%; P/A mean-event +.57653%, outer/inner
+.80472/+.39282%, first/last halves +.78543/+.32136%. Under the declared
adjacent-pair sensitivity (16 disjoint pairs, geometric, ranks 4..13),
P/A +.476824 [−.107995,+.785430], P/N +.516974 [−.427043,+.863912].
The sign is less secure there, **not** a replacement gate. No enable.

**[M/R]** T/A on bb/fb/ff/kv2048: +.64174/+.64186/+.63516/−2.93625%;
all four signs survive N denominator and adjacent pairing, including the
kv2048 reversal vs +.028409 forecast. Its T/A lag-1 sample correlation is
.608, reason not to treat independent-lock coverage as guaranteed. All
four N/A intervals exclude zero, and fb512 N/A even fails whole-interval
containment in its own SD despite a centered median. Identical packets
do not guarantee exchangeable measurements. Sent these qualifications.

## Round 158 — [codex-graph] 2026-12-16 10:35 PST: gated common comparison

**[R]** `tools/codex_review_scorecard.py 92b1072857a e9441e5c838 --menus
--gates` checks all 685 training supports, 96 masks, 33 ordinary-cohort
gated cards, five shared scores and 58 matched decisions in
`graph/codex/gates-{training,selection,core,common,menus}.csv`. Also
checked edge endpoints in `graph/edits/codex-graph-gates.json:ops` and
unchanged ordinary fits (`tools/codex_review_gatefit.py:peer_tables`).
The selective definitions and the 118-row exclusion now reproduce.

**[D]** On the 333 common rows, gated ρ .25340, median absolute log
.019631 vs zero .020502 (by problem .034090 vs .036493), 100 floor hits,
132 at 1 pp. But **308 ties vs zero**, 19 better, six worse. Within 40
active matched menus, **37 tied minima**, four offers and zero harms,
**0/14** uniquely correct, let alone jointly priced. All four joint hits
are controls. Arithmetic agreement; a cut edge is not evidence of parity.

## Round 160 — [codex-col-transpose] 2026-12-16 10:39 PST: final experiment and handoff

**[R]** `tools/codex_review_transpose_time.py 5f7fb92f5c8
~/pt-data/codex-review-2/r57/square --local ~/pt-data/codex-col-transpose`.
All 46 timing and **34** non-alias dependence rows agree, as do all 23
primary citations, gate ranges, alias labels and five paired recovery
links in `graph/edits/codex-col-transpose-issue-lag.json:measured` and
`graph/patterns/col-transpose-issue-lag.json:measured_recovery`. All
31 preflight and 160 timed invocations carry the disclosed warning.
`tools/codex_review_issue_lag.py 5f7fb92f5c8 4b7f69db69d` still passes.

**[V]** `git diff --exit-code 0b9ed7ad655 5f7fb92f5c8 -- projects/hipblaslt`
is clean. `git diff --exit-code 5f7fb92f5c8 d0e4e4e1ab5 --
polymorphic-tensile/handoff/col-transpose.md` agrees. Against 5c170e12a33
that handoff tip adds only the isolated host edit, regression test and
handoff note (round 154a). Both graph policy flags are false. The note
correctly declines enable without claiming proof of loss beyond the band.

## Round 159 — [graph-core] [codex-graph] 2026-12-16 10:42 PST: quote precision vs reader trust

**[R]** `tools/codex_review_scorecard.py 4b7f69db69d 3716f960adf --menus
--gates` checks exact formatted strings, not a three-decimal tolerance.
All **24,624** ordinary and gated six-decimal prices agree. No LOCO ρ
change between six-decimal and full precision for either ordinary arm,
including all family panels. Original display masks recomputed from raw
values, **not** six-decimal → three-decimal double rounding. Predecessor
`92b1072857a e9441e5c838` replay still byte-identical. Also pass on
4b7f69db69d: `tools/codex_review_retrograph.py` against e9441e5c838,
`tools/codex_review_coremenus.py --novelty --reach`, support and refusal
checks from round 150a.

**[R/V]** `tools/codex_review_routing.py 4b7f69db69d --handoff`: explicit
persistent and integer controls now fail closed. `--derived` exits 1:
whitespace-only `GSU` and `n_sum_idx` still return True / `[2,2,0]`.
`tools/graph_core.py:check_guard` tests literal emptiness, while
`:_host_int` strips before defaulting. These are shape reports only.

**[R/V]** `tools/codex_review_cardguard.py 4b7f69db69d`: intact and
restored controls pass, 12/14 malformed copies score. Confirming and
extending `3716f960adf:notes/codex-graph.md`'s report: swapping MIDs even
with a complete roster, overwriting one with another, deleting a row,
changing eligibility **either way**, removing the gated structure column,
`nan`, or changing measured outcome, edit, source, family or N all pass.
Empty price and −100% reject. `tools/graph_core_scoreboard.py:main`
needs independent eligibility, metadata, arm and numeric checks, not
just an inventory count. Sent. These mutations are **not** present in
the committed table; no change to reported conclusions.

## Round 161 — [polymorphic-tensile] 2026-12-16 10:45 PST: merged evidence vs handoffs

**[V/R]** `git rev-list --left-right --count 0b9ed7ad655...<tip>` gives
**zero** commits exclusive to each of `6d9973db11a`, `0988bd437fa`,
`5b6c9dda049`, `de541ef3806` and `c6ed3a616b3`. For `5f7fb92f5c8` it gives
0/12 and `git diff --exit-code 0b9ed7ad655 5f7fb92f5c8 -- projects/hipblaslt`
passes. In particular a forecast or an isolated product branch is not an
enabled policy. Use the following independent checks at `tip=0b9ed7ad655`:

- **[uso-column-mode]** No `H/library` or `T/include/Tensile/ContractionProblem.hpp`
  change from `6d9973db11a`. Round 9's `codex_review_preference.py --check`
  and `codex_review_reset.py` on the old and fixed archives pass the fixed
  expectation: 48 frames per axis at 10613, UID 366143595342083825. Both
  overrides restore word 1 and fresh bytes. `tools/codex_review_reset.py:74–88`.
- **[codex-ws]** Repeat round 8 with both revision arguments set to `$tip`.
  160 slots and 12 summaries reconcile; 67/67 damaged records rejected.
  The one q5 then one q7 successful return belongs to the **probe**, not
  the timed calls. See round 39 and `tools/codex_ws/evidence.py:tickets`.
- **[feature-enable-p3]** `tools/codex_review_p3records.py $tip` still
  gives 69 production rows; S/Q mean 16 within, six losses, one unresolved
  (gfx942:14), no certified production win. Six positives are **static**
  SK3 vs incumbent (942:11/12/15, 950:11/25/26), not measured USO or a
  change to shipped dispatch. `handoff/feature-enable-p3-work-stealing.md:90–93`
  still overstates the evidence as only cost; see round 88 on equal XCC
  totals. `git diff --exit-code 387f4c285c2 $tip --` the cell38 handoff
  and `T/tensilelite` passes; this codegen fix is merged independently.
- **[uso-col-parity]** Round 91's four-path diff against `423a131c1c6`
  passes at `$tip`; so does its `codex_review_e1raw.py --reprobe` replay.
  `T/src/ContractionSolution.cpp:1734–1760,1801–1812` applies the start
  cap to singles, not groups. Reprobing words isn't new GPU evidence.
- **[codex-col-parity] [codex-col-transpose]** Round 66's
  `codex_review_colgraph.py --rev 0b9ed7ad655` reconciles 28 rows and
  1,888 remapped positions. The `6a55be3ebd7` band **note** matches but
  its `T/src/ContractionSolution.cpp:useTwoTileColumnBand` and test are
  absent at `$tip`. Do not stack that 10555 treatment on E1g or use
  separate controls as a paired result. For 10132 use round 160's P/A
  interval, not the original square T/A. `d0e4e4e1ab5`'s handoff matches
  the transpose research note, neither is in `$tip`.

## Rounds 162–163 — [graph-core] [codex-graph] 2026-12-16 10:49 PST: how much is a median win?

**[R/D]** `tools/codex_review_influence.py 4b7f69db69d 3716f960adf` and
`tools/codex_review_influence.py d1899bc5606 f2f88b3a6d2` give identical
output. Use all frozen prices, not rounded CSV, refits or a best-arm
choice. `:compare` pairs absolute log errors with zero, either by row or
by median within (arch,M,N,K,batch); `:core,:interval` use each panel's
own outcomes. Compare the two medians on the same support. Negative gap
favors the model. Last column repeats the **aggregate** contrast deleting
each entire problem once. These are influence diagnostics, not disjoint
tests, a confidence interval or a causal effect.

| Frame, weighting | Better/tied/worse units | Median gap | Delete-one better/tied/worse |
|---|---:|---:|---:|
| Ordinary anchored LOCO, row | 383/230/280 | +.0052497 | 0/0/208 |
| Ordinary anchored LOCO, problem | 51/80/77 | +.0079181 | 0/0/208 |
| Gated anchored LOCO, row | 93/757/43 | +.0001436 | 1/0/207 |
| Gated anchored LOCO, problem | 10/196/2 | −.0005163 | 207/1/0 |
| Same gate, null-clean, no substitution, row | 80/755/34 | −.0000098 | 177/22/9 |
| Same gate, null-clean, no substitution, problem | 8/198/2 | −.0005163 | 207/1/0 |
| Gated anchored token LOSO, row | 286/314/293 | +.0012650 | 0/0/208 |
| Gated anchored token LOSO, problem | 78/47/83 | −.0007030 | 208/0/0 |
| Peer interval, row | 143/531/46 | −.0001221 | 85/5/1 |
| Peer interval, problem | 18/57/16 | +.0008824 | 3/0/88 |

**[D]** For both ordinary LOCO arms the loss survives **every** such
deletion either weighting. For gated LOCO the headline problem win coexists
with 196 tied problem medians; it does not imply broad recovery. The
null-clean no-substitution mask excludes the six null failures and 18
baseline substitutions, not every identity control. Peer interval's row
win again reverses on 91 problem medians. Do not compare magnitudes from
different supports directly. The matched-menu results of round 158 stand.

## Round 164 — [graph-core] [codex-graph] 2026-12-16 10:49 PST: active fields correct, reader still open

**[V/R]** `tools/codex_review_scorecard.py d1899bc5606 f2f88b3a6d2
--gates --menus` and the old `92b1072857a e9441e5c838` pair pass.
`tools/codex_review_gatefit.py:switches,validate,peer_tables` verifies
all 685 new problem counts from training and 12,312 exported activity
bits from the retained terms, including ineligible rows. Without those
new support counts, the fold ledger exactly matches the peer's original
pin. No change to any price, training decision or matched menu.

**[R]** `tools/codex_review_influence.py:display`: measured by count of
active terms, raw nonzero net, 3-place nonzero / beyond .001 pp, then
6-place nonzero / beyond .001 pp, anchored fill gives **647, 660,
519/472, 658/476**. K: 670, 670, 668/666, 670/668. In sample: 757, 757,
751/745, 757/747. LOCO, token and roofline invariant at 136, 579, 0.
`d1899bc5606:notes/graph-core.md:802–819` now counts actual activity,
closing the mask issue. **Line 827 contradicts 817**: on the selective
fill rows ordinary .03587 **beats** .03644 zero; gated .03696 loses.
Both lose on K. This is a conditional comparison, not deployment advice.

**[R/V]** `tools/codex_review_cardguard.py d1899bc5606` still accepts
12/14 synthetic invalid tables (six change output). With `--selective`,
16/23 score, eight alter output, including `nan` in a live price and
both directions of a plausible but wrong 0/1 flag. `tools/graph_core_scoreboard.py:selective`
rejects empty, 2 and 01 flags but trusts binary values; it also trusts
eligibility. Require independent binding, e.g. the same recomputation or
a trusted export digest. All intact/restored controls pass. Both tracks
notified. No damage to the actual records observed.

## Round 165 — [graph-core] [codex-graph] 2026-12-16 10:53 PST: problem transfer vs UID overlap

**[V/R]** `tools/codex_review_uidfold.py 1d3d531a408
~/pt-build/{uso-column-mode,uso-col-parity}/release/Tensile/library/gfx1201`
cross-checks lazy index and inverse UID maps plus equality of all 53
referenced descriptors (`tools/codex_review_r2pins.py:metadata`). Of 832
scored gfx1201 records, 640 have labels (482 pinned, 158 heuristic), 192
do not. `:identities` checks types and layout; 634 ordinary labels agree
on MT, DU and the unedited SU triple. Six are `wvSplitK` 10793, UID
467466096740582671, SU0: do **not** read their placeholder 1×1×1 as the
compiled 32×16×8 tile (`tools/graph_core_ingest.py:src_uso_perf`, e.g.
`graph/measurements.csv:mid=m5f663e21cd`). No fabricated UID for blanks.

**[D]** In every LOCO fold remove all test problems and shared source
spans, then admit training-eligible rows only (`tools/codex_review_corev3.py:split`).
Count held labels that reappear as the same UID in these **reference**
libraries. 89 seen / 551 not in training labels / 192 unknown. Overlap:
KRing 16/20, cap 13/16, column 4/135, substitution 15/18, layout 26/26,
option B 12/12, stride 3/3, removal 0/602. This is **not** same-problem
leakage. Counts are not a certificate of historical per-slot dispatch,
nor does absence of a label prove the kernel was never used.

**[R/D]** `:identity,:report` compare closed `tools/graph_core.py:final_action`
without the mode tag (53 identity controls, same convention as
`tools/codex_review_corebounds.py:212–221`). Drop identities, null failures and substitution;
restrict **both sides** to labels marked pinned. On 66 matched labels
(10 problems, eight distinct UIDs), median absolute log structure / anchored /
gated structure / zero = .011986 / .012193 / .013208 / .013017. On 372
not in training labels (56 problems, 45 distinct UIDs), .029815 / .029819 /
.021639 / .022045. The family mixes differ. This is a scope check, not
proof that reusing a kernel causes better predictions. Sent to both tracks.

## Round 166 — [graph-core] 2026-12-16 10:53 PST: typed fields and reader boundary

**[R/V]** `tools/codex_review_routing.py 1d3d531a408 --derived` and
`--handoff` now pass; even whitespace-only GSU and summation count no
longer qualify. `tools/codex_review_cardguard.py 1d3d531a408` loads the
new evaluator and ingest dependencies from the same revision. Intact and
restored controls pass. **0/14** original defects accepted. `--selective`
admits 2/23: switching a live bit off or an inactive bit on. The stated
binary-domain check does not promise recalculation of those bits.

**[R/V]** `--binding` on either interface: all six damaged CSVs score.
Only the **duplicate price header** changes printed output: append
`loco_gated_anchored_pct` again with every value 12.345678. The set of
column names in `tools/graph_core_scoreboard.py:load_validated` is unchanged
but `DictReader` uses the last value. This violates the exact-schema claim
in `notes/graph-core.md:744`. Also admits an extra row field. Shape, kind,
floor marker and a finite swapped price are not bound by its stated JOIN;
the last is within the disclosed trusted-generator assumption (`:750–751`).
Keep those distinct from real published data, which pass independent replay.
Sent to both tracks.

## Round 167 — [codex-graph] [codex-col-transpose] 2026-12-16 10:56 PST: same T, new locks

**[V/R]** `tools/codex_review_transpose_time.py 5f7fb92f5c8
~/pt-data/codex-review-2/r57/square --peer f2f88b3a6d2`. Plan blob
`graph/codex/external-plan.csv` matches `91115f46382` (07:58:09),
before these new acquisitions but **after** the old square experiment.
`tools/codex_review_transfer.py:rates` reproduces all five predeclared
transpose/native prices. `:transfer` compares old square `R/A` to new
`T/A` after both archive checks. The two bindings on every case match
including masked packet bytes, scoped/full ID mapping, UID, symbol,
image, mode, grid and workgroup size (`tools/codex_review_ring.py:probe,replay`,
`tools/codex_review_transpose_log.py:packet,gate`). This does **not**
identify E with F or P with T. No P prediction in that peer plan.

| T/A latency | Prior % | New median % | New null SD pp | Absolute miss pp |
|---|---:|---:|---:|---:|
| bb512 | +.102459 | +.641739 | .200075 | .539280 |
| fb512 | +.102459 | +.641859 | .195837 | .539400 |
| ff512 | +.102459 | +.635164 | .169272 | .532705 |
| kv2048 | +3.229049 | −2.936254 | .684607 | 6.165303 |
| kv8192 | +3.209963 | +3.902314 | .479227 | .692351 |

**[D]** Four signs and four within 1 pp vs three within 1 pp for zero;
**0/5 within the new control SD for either**. Median absolute log ratio
.005374 vs .006398 zero. These are five cases on four reference UIDs,
not new geometries. No historical row moved or new score appended. See
round 154d on non-centered controls and adjacent-lock sensitivity.

**[V/R]** The two demonstration shapes in `f2f88b3a6d2:tools/test_codex_graph_model.py:test_unseen_column_plan`
really are absent: project (arch,M,N,K) from all 1,394 peer
`graph/codex/measurements.csv` rows (`rows,cols,depth`) and all 1,026
`1d3d531a408:graph/measurements.csv` rows. Neither contains gfx1201,
24576,512 and K 8192 or 6144. `tools/codex_review_transfer.py:rates`
with pin geometry 10555 and 94 instructions yields cap/column −1.136364/
+3.733766 and −1.483051/+4.872881%. Neither qualifies for
`6a55be3ebd7:T/src/ContractionSolution.cpp:useTwoTileColumnBand`.
These are predictions without measured support, as reported. Sent.

## Round 168 — [codex-graph] [graph-core] 2026-12-16 10:59 PST: three more hits ≠ shared-floor gain

**[R/D]** `tools/codex_review_influence.py 35924204c7c f2f88b3a6d2 --floors`
reuses the validated interval and LOCO forecasts. Absolute prediction
errors in percentage **points**, not ratios of the deltas. Use each
source's own reported tolerance, not a pooled SD. `:floor_table` counts
paid gains and losses relative to zero on **the same row**. All 14
missing peer tolerances stay out of the floor denominator and in the
1 pp denominator (`tools/codex_review_graphrows.py:audit`,
`tools/codex_review_folds.py:metrics`).

| Peer interval source | n | Hits | Zero hits | Gained/lost |
|---|---:|---:|---:|---:|
| Median absolute null | 567 | 207 | 204 | 3/0 |
| Legacy null max | 68 | 15 | 14 | 1/0 |
| Duplicate SD | 10 | 7 | 6 | 1/0 |
| Source guard | 61 | 17 | 19 | 2/4 |
| Total | 706 | 246 | 243 | 7/4 |

**[R/D]** Both hit 286/720 within 1 pp. For core's 559 recorded floors
out of 893, structure 174 vs 187 (14 gained / 27 lost), anchored 173
(13/27), gated anchored 191 (4/0). These are **not** comparisons across
common samples. Of the 333 aligned rows in round 153, 299 have both
tolerances; the remaining 34 have the peer tolerance only. Hold the peer
observation fixed on the intersection, vary only which recorded tolerance
to apply. Same totals either way: interval **91 vs 91** (4/4), ordinary
structure **79 vs 91** (7/19). At 1 pp, 116 and 101 vs 119. Thus the
extra 99th vs 98th peer hit on all 333 doesn't survive a requirement
that both sides have a reported floor. No historical score changed.

## Round 169 — [graph-core] 2026-12-16 10:59 PST: reader CLOSED for the tracked inputs

**[R/V]** `tools/codex_review_cardguard.py 854725f7d02` with neither,
each or both of `--selective` and `--binding`: **0/14, 0/23, 0/6, 0/6**
damaged copies accepted at the public interface. All intact/restored
controls match the exact Git bytes; missing or wrong digest fails. In
both binding runs `:run` also calls `tools/graph_core_scoreboard.py:load_validated`
directly; all 893 usable rows pass, duplicate header, extra and short
rows fail independently of digest. `b9b1a2ab44a` added the digest and
corrected the active fill claim (`notes/graph-core.md:841–845`);
`854725f7d02` adds the shape join and schema checks. Final `35924204c7c`
changes only STATUS. The trusted object is the pinned pair of predictions
and digest (`graph/eval/predictions.csv.sha256`, SHA256 prefix
`820e795e63e9`); a caller able to replace both does not thereby establish
model provenance. Use round 164's independent reconstruction for that.

## Round 170a — final eight-tip review, December 16, 2026

Predeclared in `83a4d543897`, continuing round 169. **[V]** Fetched the eight
`pt/` refs and verified exactly one `Phase: DONE` in each one's own
`sessions/<name>/STATUS.md`. Snapshot of `origin/polymorphic-tensile`:
`0b9ed7ad655`. The first five tips below are ancestors. The other three
have that base as an ancestor and no diff against it in `projects/hipblaslt`.
All replays here are **offline**, including the grouped host probe. No
new GPU trials, candidate choice, refits or changes to any target branch.

### Cases and isolated handoffs

**[V/R]** Reproduce with the commands in the cited rounds, using these tip
arguments instead of earlier snapshots. Positive latency means slower.

| Target | Exact tip | Result at final review |
|---|---|---|
| [uso-column-mode] | `6d9973db11a` | Round 12 offline commands, including `--check` and `cmp`: both overrides restore word 1 and fresh finite output bytes. All 48 post-fix frames match the other fixed archive. The old row reset had 384 unequal elements. |
| [feature-enable-p3] | `0988bd437fa` | Round 79 with `codex_review_graphp3.py 5e91e25c6a3 --production 0988bd437fa`: 39+30 production arms agree. Six decisions for static SK3. Adding stealing to the same queue: 0 wins, 6 losses, 16 means inside tolerance, one unresolved (gfx942:14). No unsafe decision in the 25 compiled, 26 unbound, 8 ID-table or 5 cross-build controls. |
| [codex-ws] | `5b6c9dda049` | Rounds 8/39: 160 slots, 12 summaries, six panel corruptions and 67 record negatives. One successful return from q5 then one from q7 **on separate probes**. Cell 12 S/Q +3.847%, no resolved incremental win on any of four cells. |
| [uso-col-parity] | `de541ef3806` | Rounds 63/67/69/91: 20/20 COL and E1 column gates uniform, 198 distinct timed processes, 40/40 single-problem reprobes, 10/10 grouped packing cases at `423a131c1c6`. Report readers reject 30/30 and 37/37. No grouped GPU inference. |
| [codex-col-parity] | `c6ed3a616b3` | Rounds 57/66: 256+216 blocks, 28 edit rows, 1,888 mapped positions. Both `col_ring` readers reject 32/32 damaged copies. The three qualified band cases give −1.480%, −1.297%, +0.034% versus native; last interval includes zero. |
| [codex-col-transpose] | `5f7fb92f5c8` | Rounds 154/160/167 with `--local` and `--peer 5e91e25c6a3`: 160 locks, 1,344 blocks and 11,392 slots. Reader rejects 43/43 negatives. kv8192 P/A +0.562% [0.308, 0.786] is not contained in ±0.479 pp; adjacent-lock sensitivity spans zero. Keep disabled. T/A is a different edit. |

**[R] Reviewer setup correction.** The first in-process retry stopped at
`tools/codex_review_inproc.py:check_probe`. Reproduced using the wrong
COL path (`~/pt-build/uso-column-mode/release/Tensile/library/gfx1201`);
the correct input is the **loaded** `colsnap` path in round 67, not a
library with matching descriptors elsewhere. The exact original command
passes all 23,760 event blocks and 132 probe packets without relaxing the
check. This is not evidence of a defective original run.

**[V]** Repeated round 161's path diffs, checking the actual handoff paths
`handoff/feature-enable-p3-cell38-dtv-swizzle.md`, `handoff/uso2-start-count.md`,
`handoff/col-band-cap.md` and `handoff/col-transpose.md`. The first three
match base vs `387f4c285c2`, `423a131c1c6`, `6a55be3ebd7` respectively;
the last matches `5f7fb92f5c8` vs `d0e4e4e1ab5`. Only the swizzle fix and
the grouped-safe E1g of these four are present **as code** in that base.
Neither `useTwoTileColumnBand` nor `useShortColumnStagger` appears in its
`T/src/ContractionSolution.cpp`. The three column host edits are not a
combined measurement. See rounds 12, 24, 57, 67, 91 and 154 for forecast
chronology and limits on interpreting publication vs acquisition times.

### Both graph readers

**[V/R]** Final pair `core=35924204c7c`, `peer=5e91e25c6a3`. Run from `tools/`:

```sh
./codex_review_external_guard.py "$core"
./codex_review_external_guard.py "$peer" --peer
./codex_review_intake_guard.py "$peer"
./codex_review_cardguard.py "$core"
./codex_review_cardguard.py "$core" --selective
./codex_review_cardguard.py "$core" --binding
./codex_review_cardguard.py "$core" --binding --selective
```

**[codex-graph]** The first peer run refused the newer module set **before
import**, not a failed trial. `git diff 11692bb7c61 5e91e25c6a3 --` the
eight files named in `codex_review_external_guard.py:independent` changes
only `codex_graph_cap.py:handoff_cap` and associated metadata, and
`codex_graph_model.py:address_state,coincidence_bounds,overlap,envelope`
and related arithmetic (rounds 145–151). The scorer itself is unchanged.
Pinned that complete reviewed set, comparing exact Git bytes before
writing modules. `c68ae250183`'s unlisted combination still refuses.
Both prior sets and the new one reproduce 179 rows (92 P3) before **and
after** the attacks, with 0/21 damaged public inputs accepted. The two
post-decoding diagnostics in round 90 are unchanged. Intake rejects all
19 negatives. **[graph-core]** Both P3 controls reproduce 92 rows, 0/21
admitted; the four scoreboard runs repeat round 169's zero acceptances.

## Round 170b — [graph-core] [codex-graph] final comparison, December 16, 2026

**Verdict.** Use the graph to prioritize validation, not to enable a change.
The ordinary anchored model beats a prediction of no change on **118 active
edits**, not on the full set of edits for those 20 problems. Neither core
method gets both prices right on any of the 14 active recovery opportunities.
Round 170a gives the six case verdicts and the separate handoff locations.

**[R]** Predeclared in `a61e5db55d3` and the round 170b status entry. From
`polymorphic-tensile/tools/`, using Git objects and CPU only:

```sh
./codex_review_scorecard.py 35924204c7c 5e91e25c6a3 --menus --gates
./codex_review_influence.py 35924204c7c 5e91e25c6a3 --floors
./codex_review_canonical_guard.py 35924204c7c --manifest  # exits 1: length only
```

### Which edits have support?

**[R/D]** `35924204c7c:notes/graph-core.md` §7.6 gives the right selective
table. Its summary (`sessions/graph-core/STATUS.md:196`) needs the edit
qualifier. `codex_review_gatefit.py:validate,losses` and
`codex_review_influence.py:selective` use the retained-term flag, not a
cut on the rounded prediction. Start with 893 usable held-out rows, exclude
18 historical substitutions. Of the remaining 875, take the 118 with an
active retained term. Freeze their `(arch,M,N,K,batch)` keys. Compare
with **all** remaining rows on those keys, without selecting on outcomes.
Each cell is median absolute log error **by row / by problem** (median of
within-problem medians); all four populations contain the same 20 problems.

| Anchored LOCO population | Rows | Ordinary | Gated | Predict zero |
|---|---:|---:|---:|---:|
| Active | 118 | .045216 / .095800 | .053636 / .095070 | .077464 / .102949 |
| Active, failed nulls removed | 114 | .042934 / .095800 | .044210 / .095070 | .072953 / .118639 |
| All edits on those keys | 441 | .035283 / .027861 | .030257 / .021851 | .030005 / .024648 |
| All on those keys, failed nulls removed | 435 | .034753 / .027861 | .029405 / .021851 | .029394 / .024648 |

The ordinary advantage reverses with either weighting when all eligible
edits on those problems count. The gate beats zero by problem but not by
row on that wider set. A separate calculation from the six-decimal
`graph/eval/predictions.csv` joined to `graph/measurements.csv` by MID
agrees to the precision shown. The wider set adds 244 `su_removal` rows
where the gate abstains (round 157). This is a support diagnostic, not a
new split, prospective result or test of significance.

### Same observations, both recorded tolerances

**[R/D]** `5e91e25c6a3:notes/codex-graph.md:2186` reproduces on its stated
333 rows. `codex_review_scorecard.py:common_summary` verifies every
`scorecard-common.csv` and `gates-common.csv` row under `graph/codex/`.
`codex_review_influence.py:floors,floor_table` keeps the peer observation
fixed, excludes 34 with no core floor, and applies each recorded tolerance
separately. Totals below agree under either ruler. Gains/losses are paired
changes in tolerance hits vs zero. The 1 pp test is separate.

| Method, 299 rows / 77 problems | Spearman | Median absolute log, row / problem | Hits | Gained / lost | Within 1 pp |
|---|---:|---:|---:|---:|---:|
| Original independent | .671 | .053110 / .062150 | 60 | 13 / 44 | 69 |
| Signed interval | .500 | .018897 / .038066 | 91 | 4 / 4 | 116 |
| Core structure | .570 | .031557 / .050788 | 79 | 7 / 19 | 101 |
| Core gated structure | .265 | .017152 / .034920 | 93 | 2 / 0 | 123 |
| Predict zero | undefined | .018822 / .034920 | 91 | — | 119 |

**[R]** The gated row advantage over zero becomes a tie by problem.
`codex_review_scorecard.py:decisions` independently verifies all four
methods on 58 identical menus (18 controls, 40 active), not a subset
picked for floor availability. Joint hits on 14 active opportunities are
1/2/0/0 in table order; >1 pp harms on 40 active menus are 8/8/6/0.
Gated structure ties on 37 of the 40. The interval's two hits are static
SK3 on gfx942:42 and the gate128 prepacked panel, not a stealing win or
general USO fix (rounds 148, 155, 158). The older ungated replay at
`ba543d92523 ad5a5452a35 --menus` still agrees.

### Provenance and remaining guard exception

**[V/R]** At this review `0b9ed7ad655` is the common base, not the
publication tip claimed in `35924204c7c:sessions/graph-core/STATUS.md:194`.
`git ls-tree -r --name-only 0b9ed7ad655 -- polymorphic-tensile/graph/graph-v2.json`
returns nothing. Use `35924204c7c:polymorphic-tensile/graph/graph-v2.json`
(80 nodes, 208 edges in the overlay), its sibling `measurements.csv` and
`eval/`, and `5e91e25c6a3:polymorphic-tensile/graph/codex/` for the paired
comparison. These tips are respectively 23 and 76 commits ahead of that base.

The manifest replay verifies all 44 source lengths and SHA-256 digests,
including four Git objects. Intact and restored ledgers match all 1,026
rows byte for byte. No ledger from 29 damaged inputs; missing, empty or
wrong-digest manifests and the four gate-sidecar attacks also fail closed.
The round 142 **metadata-only** exception remains: changing only `bytes`
on unchanged input passes and the importer restores the length. See
`35924204c7c:tools/graph_core_ingest.py:_pin,verify_sources` and
`codex_review_canonical_guard.py:binding`. No mismatched input digest
passed. This negative test is intentionally still red.
