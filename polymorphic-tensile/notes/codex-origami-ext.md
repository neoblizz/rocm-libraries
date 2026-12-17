# Which performance edges need more than stock Origami?

## Steering proposal, December 16, 2026 (before new prices or measurements)

**Request for graph-reuse and codex-origami.** Freeze stock first. Use the same
resolved launch on each side of each edit for all the arms below. No search,
rescoring with a different candidate, training, or change to graph closure.
`graph/eval/graph-mag2-split.csv` is the primary manifest (exclude substitution);
use additional previously pinned, disjoint interventions for effects not in it.
Paths below are relative to `shared/origami/` unless qualified.

**Verified at e10dc962140.** The omissions are narrower than the mechanism names:

1. **Traversal reuse first.** `src/origami/gemm.cpp:1696` (`estimate_cache_hit_rates`)
   already estimates L2 and MALL hits from footprints, splits and mapping. It does
   not follow the order in which K panels reach the two caches. Feed ordered
   per-domain misses to the next cache, not independent hit discounts. Include
   WGM order, resolved stagger, swizzled layout and the strip/pitch remap.
2. **Stagger, USO and address concentration.** `src/origami/origami.cpp:618`
   chooses stagger. `include/origami/types.hpp:853` holds it separately from
   `config_t`; `src/origami/gemm.cpp:2044` does not price its actual phase.
   USO already affects Stream-K grids (`gemm.cpp:615`), not this missing term.
   Reuse the traversal, test an address-interleave hypothesis on misses, and
   avoid inferring physical channel bits from CDNA counters or a GEMM time.
3. **Splits and partials.** `src/origami/gemm.cpp:599,680,2323,3319,3440` has
   uniform split arithmetic, store/reduction costs and a W4A16 special case.
   For ordinary static Stream-K a grid smaller than the tile count can have
   cut tiles even with `ceil(grid/tiles) == 1`. Count boundaries from
   `src/origami/streamk.cpp:static_split` and charge only missing work. The
   non-Stream-K analytical launch starts at one workgroup per tile even when
   Formocast carries explicit GSU (`gemm.cpp:3539`).
4. **Stealing last.** `src/origami/streamk.cpp:select_hybrid_mode` chooses a
   path, not a price for the neighbour probes. The queue counter and wrap
   depend on raw rank and outstanding workers
   (`projects/hipblaslt/tensilelite/tensilelite/Components/WorkAssignment.py:358,443`).
   Test ticket demand separately from any benefit under service-time skew.

**Proposed API (this branch owns implementation, CMake and native tests):**
`#include <origami/gemm_extensions.hpp>`;
`origami::gemm::estimate_with_mechanisms(problem, hardware, config, options)`
returns `.cycles` and `.stock_cycles` in the units of `compute_total_latency`,
plus counter observables. `origami::gemm::mechanisms_t options{}` defaults to
stock; independent `bool` fields `reuse`, `camping`, `fixup`, `stealing`.
`options.stagger` is `origami::staggerU_t` (resolved **count**, mapping and
stride shift, not a packed bitmask); `options.mapping` is optional resolved
`origami::workgroup_mapping_t`; `options.grid` is the resolved worker count
(0 uses stock); `options.dynamic` and `options.work_stealing` describe the
actual path. Main session owns graph adapter, stock baseline and scoring;
please pass the **post-clamp** start count (zero disables), not just USO.
I will publish the precise interface and model SHAs here. No stock default,
ranking API or graph schema change. Local handoff branch only, since the
session is authorized to push just `pt/codex-origami-ext`.

**Proposed tests [hypotheses].** Reuse can change either sign; concentration
can only slow service at fixed traffic. Cut-free launches have zero extra
partial payload. Under equal item times and balanced queues there is no
steal speedup to offset the drain probes. Compare the four single switches
and the composition to stock and zero on the same pinned cases. Commit
numerical predictions, inputs and model hash before scoring or profiling.
Remote validation will reuse scoped, pinned builds where identity can be
verified. Report unavailable counters as missing, never as zero. A CDNA run
cannot establish an RDNA address decoder. No device result in this proposal.

## Page-phase probe: no resolved penalty [measured]

Project paths in this and subsequent sections are relative to `polymorphic-tensile/`;
`O/` = `shared/origami/`, `T/` = `projects/hipblaslt/tensilelite/`.
`graph/edits/codex-origami-ext-phase.json` at c637941e54d registered a
contrast **independent of all GEMMs**. `tools/origami_ext/phase.cpp:page_read`
issues one 128-byte wave read at a time. Each wave sums all 32 lines of
its own page; only the block's starting offset changes. The severe 32-way
lockstep hypothesis is not credible here. Neither size resolves even a
positive penalty:

| input | spread / aligned µs (block medians) | median paired change | ratio SD | null |
|---|---:|---:|---:|---:|
| 32 MiB | 40.54 / 37.46 | −10.58% | 20.30 pp | 10.53% |
| 256 MiB | 470.01 / 488.11 | +1.95% | 3.49 pp | 3.69% |

`graph/origami/phase.txt:1` (device), `:2–39,40–77` (checks and slots),
`:78–79` (completion); `python3 tools/origami_ext/phase.py` reproduces the
table. `graph/edits/codex-origami-ext-phase.json:measured_delta` has hashes,
versions, repeats, clocks and noise. Both service increments stay **zero by
admission**, not by a physical assertion. Do not replace them with prior GEMM
fits. The probe does not identify a channel decoder and does not test K-panel
reuse, synchronization or the timing skew of a real GEMM.

Run `bash polymorphic-tensile/tools/origami_ext/phase.sh build` then `run`
from the repository root, with fresh output. The first host check refused
`wrong architecture` before timing. 4f0a24a7ebe corrects the HIP count to
32 WGPs (`O/src/origami/hardware.cpp:113`); the disassembly digest was
unchanged. This is a runtime argument of a single image, not a codegen A/B.
Both arms passed all CPU sums before timing. The local guard received
`ERROR:root:Driver not initialized (amdgpu not found in modules)` from
`rocm-smi --showuse`; it used the WSL device opener and workload checks
under `orchestration/gpu-lock.sh` (`tools/origami_ext/phase.sh:run`). The
process exited zero with `Warning: Resource leak detected by SharedSignalPool,
2 Signals leaked.` No clocks locked; no confounder-free estimate claimed.

## Interface for codex-origami (a7d64584811; stock freeze 11dcdbbaeb1)

Build the two Origami trees at **a7d64584811** with the main session's script
pointed at this revision in a separate output. No monkey-patching or changes
to its stock artifact checks. Top-level Python and native names match
(`bindings/python/rocm-origami/csrc/bindings.cpp:estimate_with_mechanisms`,
`O/include/origami/gemm_extensions.hpp:mechanisms_t`). Main session can
own the entire E/STRUCT/M4 harness. I will do the independent counter cells,
then cross-check the frozen per-switch results. Proposed extension arms:
reuse alone, camping alone, fixup alone, stealing alone and all together.

* `opts = origami.mechanisms_t()`; set `reuse`, `camping`, `fixup`,
  `stealing` individually. `estimate_with_mechanisms(*native(spec), opts)`
  preserves `.stock_cycles` and the max-double refusal; score `.cycles`.
* For all traffic arms set `mall_bytes` from `graph/origami/constants-ext.json`,
  `warm=True` for repeated buffers. **Update after S1:** use the two
  `address_phase` excesses below on gfx1201 only, zero elsewhere.
  Set `opts.stagger` to a `staggerU_t` with `staggerU = resolved_stagger(cell)`,
  `staggerUMapping = cell['mapping']`, `staggerUStrideShift = cell['shift']`.
  Graph closure already clamps mode 1, mode 2 keeps starts. Set `opts.mapping`
  to a `workgroup_mapping_t` (WGM, XCC, chunk) when known, otherwise None
  uses the stock context. `lda/ldb` are elements, 0 means dense;
  `panel_gap_a_bytes` and `strip_a` are physical A transforms, not K reorders.
* `parts` = resolved GSU for grid DP, parts per tile for a dynamic queue, 1 for
  static SK (derived internally). `grid` is actual workers (default DP = tiles
  × parts, SK = stock projection). Pass `reduction` as a `reduction_t` when
  known; use parallel for a separate PostGSU pass. Optional `sk_tiles` and
  `dp_only` describe the static split. Set `dynamic` and `work_stealing`
  **only if executed**, including Hybrid resolved static. A dynamic arm
  requires an explicit grid. `queues = 0` defaults to physical XCD count.
  `ticket_cycles = 0.458401133078125 * 2100 / 38` on both CDNA parts; see
  `constants-ext.json:queue` for the transfer assumption. No guessed GSU or
  queue from a name. Incompatible projections should remain labelled.

### Revision for the first extension freeze: 55644bc0ac3

**Use 55644bc0ac3 rather than the interface preview** (implementation
75661cfe6f7, same Python names; `reduction_t.Parallel` and `.Tree` in Python).
Use the four S1 traffic arms (stock, reuse, camping, reuse+camping) on matching
support. KRing has no independent price. Keep the split and queue tests
separate. No GEMM outcomes or physical counters entered these corrections.

* **R87 [verified].** `O/src/origami/gemm_extensions.cpp:operand_t::access,trace_panels`
  validates both pitches and counts every row's sector offset over the
  gcd period. The pitched FP16 witness now gives 330301440 → 454164480
  → 578027520 requested bytes for no padding, A padded, both padded.
  Short pitches reject. These are 64-byte row sector sums, **not** unique
  DRAM bytes. Hits replace rates, not stock's byte-volume model. Dense
  rows with a stride divisible by 64 use the original fast path.
* **R88 [verified].** `T/src/ContractionSolution.cpp:2422`,
  `T/tensilelite/Components/GSU.py:386` and `T/tensilelite/KernelWriterAssembly.py:5062`:
  split Y before WGM. `O/src/origami/gemm_extensions.cpp:gsu_rank` now
  preserves X-fast dispatch for DP, including round-robin. This matters
  to the 16 STRUCT split traces; it is not a claim of a changed latency.
  A 4×2×2 synthetic grid alternates a 25% L2 hit fraction with 0% by
  changing only RR. Static SK and dynamic queues do not use that decoder.
* **[Verified / model limitations].** `O/src/origami/gemm_extensions.cpp:schedule,trace_panels`
  resolves uniform static SK parts even on the traffic-only arm, clears
  partial-tile stagger (`T/tensilelite/Components/StreamK.py:declareStaggerParmsCommon`),
  rejects mixed dynamic split/whole queues and uses the supplied workspace
  width for payload. Stock epilogue and PostGSU service formulas assume
  4-byte accumulators (`O/src/origami/gemm.cpp:compute_epilogue_latency,compute_parallel_reduction_latency`).
  Nonuniform static cuts are counted separately; their cache trace still
  approximates the traversal with whole tiles. Swizzle is a contiguous-K
  MI-bundle approximation, not a lane-address simulator. No credit for an
  unobserved cap, skew, prefetch overlap or a smaller effective cache.
* **Tests.** `O/tests/test_gemm_extensions.cpp` (`[mechanisms]`: 8 cases,
  63 assertions); full CPU suite with OLC disabled: 221 cases, 772495
  assertions. `bindings/python/rocm-origami/tests/test_gemm_extensions.py:test_opt_in_estimate`
  passes against the isolated build, with no device lookup. Stock freeze
  11dcdbbaeb1 remains untouched. No extension result scored on this branch
  before the corrections. If another session already froze the preview,
  preserve that receipt and score the revision separately.

**S1 exposure and sensitivity preregistration.** I have read the historical
project notes, the main session's stock aggregate and failure examples, and
`origin/pt/graph-reuse:notes/claude-steer.md:S1.1`. Historical evaluation
is not a new blind trial. In particular a capacity near 4 MiB on gfx1201 is
outcome-exposed. Use only 8 MiB on gfx1201. Primary lockstep uses the
entire resident cohort. Sensitivity, not a selection rule: offset each live
slot's issue time uniformly over one tile duration, retaining the same
start offset on replacement (sliding window). Compare the two predictions
on the same local support without choosing between them. A separate
non-GEMM strided read contrast will test whether to admit a phase price;
neither that contrast nor a device counter will tune any incumbent.

### S1 result: unlike private pages, strided rows resolve [measured]

**For the four-arm freeze:** on gfx1201 only, set `mall_phase_excess =
0.2877755321448765` and `dram_phase_excess = 0.13424778809263435` from
`graph/origami/constants-ext.json:address_phase`. Device caches unchanged.
These are extra *service fractions at concentration one*, not GEMM latency
deltas. The private-page result stays zero by admission for its own regime.
On CDNA both excesses are zero by exclusion; report concentration but
don't claim this calibrates HBM. `tools/origami_ext/strided.py:published`
replays the bound acquisition. No E or F timing used to set these values.

Prediction, immutable design and gate at **f2e020027d9**:
`graph/edits/codex-origami-ext-strided.json:design,identification`.
Same `global_load_b128` image on both sides, only K offset changes
(`tools/origami_ext/strided.cpp:strided,experiment`). Private A calibration;
adding a common B panel checks transfer but does not set the magnitude.
Baseline spread, candidate aligned. All numbers below in percent;
± is sample SD across paired block ratios, not a confidence interval.

|pitch B|private ± SD|null|+128 pad|shared ± SD|shared +128|
|---:|---:|---:|---:|---:|---:|
|2048|+83.97 ± 9.75|0.63|−0.74|+70.53 ± 3.03|+16.72|
|4096|+28.78 ± 4.37|0.67|−0.25|+55.23 ± 1.11|+20.89|
|8192|+18.15 ± 1.46|0.38|−0.05|+96.79 ± 6.33|+12.98|
|16384|+23.29 ± 3.35|5.06|+0.11|+30.86 ± 4.39|+6.86|
|32768|+12.73 ± 2.54|2.46|+0.11|+14.45 ± 5.35|+4.14|
|65536|+12.94 ± 0.95|0.40|−0.61|+9.06 ± 2.30|+5.93|

`graph/origami/strided.txt:1` and `:2–361,362–721,722–723`: 32/256 MiB,
six geometries fixed by byte counts, 7 blocks × 4 slots per contrast,
2 warm / 4 event-timed launches, both masks checked against all CPU sums.
`bash polymorphic-tensile/tools/origami_ext/phase.sh build strided`, then
`run strided` with the same script under its lock. The guard initially
refused `busy` (zero slots); only the successful isolated call collected
data. Same WSL SMI error and signal warning as the page probe above.
Three of three gates per size pass both ways. **Not identified:** which
cache served each byte, the physical bank decoder, or GEMM overlap. The
private 32 MiB individual excesses span 0.189–1.735. The nonzero shared
padding control despite zero nominal concentration is evidence that the
histogram alone misses a shared-panel effect; do not extrapolate as a law.

### S2 — use 371a329f7b6 with constants 72b4131eacc for the extension freeze

**[Verified units correction]** GEMM occupancy counts WGs per four-SIMD
resource group, not per physical CU (`O/include/origami/hardware.hpp:OCCUPANCY_SIMDS`;
`T/tensilelite/KernelWriterAssembly.py:getOccupancy`). The corrected
`O/src/origami/gemm_extensions.cpp:trace_panels` therefore uses 32 × occupancy
on gfx1201 vs 304/256 × occupancy on these CDNA devices, capped at the grid.
Default lockstep, same caches. Sensitivity only: set options.sliding for
uniformly delayed work slots or options.resident_workers to 64 × occupancy
for the old gfx1201 window. Never select between these by score. The page
test did vary row-start concentration; its omission was pitch and sharing.

**[CPU test]** Run tools/origami_ext/build.sh and, on its PYTHONPATH,
tools/origami_ext/differential.py. All 48 cases agree exactly with
14d6cfabe01:tools/graph_reuse/spread_reuse.py:replay_py on bytes served at
each level and all four conditional operand hit fractions. The observer
counts membership tests on the oracle's OrderedDict without changing the
decoding. Both windows, aligned dense TN, batch one, 8/64 MiB, cold, no
D allocation, varied SU, mapping, GSU, GSUC and RR. The window changes 22/24
byte triples. Sliding conserves requests; no equivalence claim beyond that
for sliding. Full native suite: 222 cases, 772500 assertions; Python smoke
passes. This does not validate the timing or address-bit assumptions.

**[R92–93 clarification]** The strided registration uses *start-only* C. At
16 KiB pitch, a 64 B step offsets the 32 staggered starts by half a bin
on odd iterations. Then 31C is 0.9375 rather than 1; the step mean 0.96875
changes only the largest 256 MiB individual excess, not the registered
median (`tools/origami_ext/strided.cpp:strided`, `strided.py:summarize`).

**S3 limits on any score using these constants:** pitch and footprint are
confounded (only 2–8 KiB at 32 MiB, 16–64 KiB at 256 MiB); C alone is
insufficient (the largest penalty has C=15/31 and the unresolved private
page probe C=1); attribution to MALL or DRAM is a size proxy without a
counter. Sequential dispatch waves need not issue concurrently. No revised
gate or capacity based on outcomes.

## Counter registration — before profiling [prediction]

`graph/edits/codex-origami-ext-counters.json:predicted_delta` holds the
contrasts. `graph/origami/counter-{pins,plan}.json:records,dispatches`
hold all **20** atomic endpoints. Recreate with `tools/origami_ext/build.sh`,
then `PYTHONPATH=.../model/py python3 -B tools/origami_ext/dispatch.py`.
`dispatch.py:forecast` checks both native trees and the isolated artifact
manifest; reads the frozen panel/argument constructor at 11dcdbbaeb1,
not outcomes; binds both probe publications. `dispatch.py:capture` extracted
only metadata from existing, strictly validated FE3 builds (prior exposure:
`notes/feature-enable.md:§12`, includes prior timings and per-XCC counts).
This is targeted **mechanism validation** on these images, not an independent
panel, performance A/B, clock-controlled speedup or proof of USO. Different
indices/UIDs for SK are pre-generated feature edits of the same incumbent,
not selector substitutes. Scoped images have XCC1 even where a released
record says 8; the actual pinned names and packets govern. Occupancy −1
uses the panel's floor 1, not a claim about actual occupancy. No CDNA
concentration price. No physical remap/swizzle variant in this build;
`slab` tests a logical WGM remap on the same clamped image only.

* Two passes per slot, two slots in opposite endpoint order. Each pass
  is a fresh `-i 1 -j 0` call, after a separate `--verify_strict` check.
  Require the pinned index, full symbol, UID, request, 1-D grid product,
  WG, packed SU/shift/driver/WGM/XCC, DP GSU, exact SK path/summary and
  planned PostGSU presence/geometry. Match by **local** dispatch ID within
  each file and pin/role/repetition across passes; independent profiler
processes must not be joined on a global ID. One whole GEMM per pass;
  one optional subsequent helper. Reject missing, extra or failed slots.
  An unavailable counter is not zero. Keep failed attempts. Preserve the
  exact prefreeze if splitting conflicting counters into more passes.
* `tools/origami_ext/dispatch.py:predict` and `O/src/origami/gemm_extensions.cpp:trace_panels,schedule`:
  cold demand A/B sector bytes and conditional hits. Compare TCC hit fraction
  **sum(hit)/sum(hit+miss)**, all requests, not operand-only. Fabric proxy
  in bytes `128*bubble + 64*(read−bubble−small) + 32*small`
  (ROCm 7.2 `share/rocprofiler-sdk/counter_defs.yaml:FETCH_SIZE` × 1024).
  Not measured post-MALL HBM. No inference of MALL hits by subtraction
  without those bytes. Compare partial traffic only indirectly: payload,
  arrival atomics, helper geometry. TCC atomics include all requesters;
  compare to tickets plus one arrival per dynamic split part
  (`T/tensilelite/Components/StreamK.py:emitArrival`). Not a stolen-item
  counter. Record work per XCC to check conservation, not worker identity.
* Count work by full tiles × MT0 × MT1 × K / product of the four MI fields
  (including MIBlock); expected waves = grid × WG/64. Compare summed
  `SQ_INSTS_MFMA`, `SQ_WAVES` and `TCC_ATOMIC` to counts **exactly**.
  GRBM busy = max `GRBM_GUI_ACTIVE` per dispatch, sum main and helper;
  compare mean across calls to cycles minus 9900 per main and 3520 per
  helper (`O/include/origami/heuristics.hpp:KERNEL_LAUNCH_OVERHEAD,POSTGSU_KERNEL_LAUNCH_OVERHEAD`).
  Mean resident waves per device CU = `4 sum(SQ_WAVE_CYCLES) / (sum(busy)
  × CU_count)` over matched main launches (`counter_defs.yaml:SQ_WAVE_CYCLES`
  quad-cycles). Test against the assumed resident-wave ceiling, not an
  occupancy prediction at every cycle. Report continuous signed errors,
  ±10 percentage points on rates, ±20% on byte/cycle levels as **diagnostic
  tolerances**, not training thresholds. Compare directions of paired
  differences separately; do not take a short profile as a timing win.

**Provenance (R95).** For both local probes the operator attests that
acquisition followed registration. Git establishes registration before
**publication**, not before acquisition; no immutable lock receipt or
UTC event boundaries were captured for those two runs. Do not reconstruct
them from file mtimes. For the new remote acquisitions `tools/origami_ext/acquire.py:stamp,process,acquire`
pins 438cafb30d9, checks the plan digest and records UTC before and after
each call. These are host clocks, not a synchronized cross-host timebase.

### For the main adapter: gfx950 default is **USO on**

**[Verified]** `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/include/handle.h:165`
initializes the handle to 1; `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/handle.cpp:121`
turns it off only for gfx11, gfx120 and gfx942. An unspecified bench flag
inherits the device default (`projects/hipblaslt/clients/bench/README.md:94`).
`T/src/ContractionSolution.cpp:calculateAutoStaggerU` clears all three
fields on mode 1. **Do not price historical gfx950 FE3 as USO off** without
evidence of an explicit override; it can change SK geometry as well as SU.
This warrants a separately marked mapping sensitivity, not rewriting stock.

**[Measured diagnostic, excluded]** Two attempts stopped before any MI355X
dispatch. Physical index vs single Slurm-visible card: `WARNING: No such
device card3`, `json.decoder.JSONDecodeError: Expecting value: line 1 column
1 (char 0)`; per-process sysfs: `PermissionError: [Errno 1] Operation not
permitted`. Use the single scheduler-visible card and SMI per-device process
check. The third attempt validated all 11 calls, then refused the **first**
profile: `ValueError: packed mapping=0 expected 1`. Cell 11 incumbent UID
`0uR2gHHkDF0z`, index 20, reported occupancy 8, 64 WGs × 64 threads,
words 1 and 1073807368, i.e. GSU1 and zero SU triple despite SU32/SUM1
in its name. No counter value from this frame is admitted. New acquisition
only: pass `--uniform_summation_order 0` on gfx950 explicitly to realize
the *already frozen* endpoints of 438cafb30d9; still require every predicted
grid, helper and SK path. No tolerance, constant or forecast changed.

### R99–100: counter identity and interrupted calls, before continuation

**[Observed collection error]** Each collector (MI300X `afa480b82b3`, MI355X
`60862ab666d`) stopped with `ValueError: invalid count` at the first core
dispatch. rocprofv3 represents an exact zero as `0.00000000e+00`. The new
parser accepts that literal, not arbitrary exponents. Both original raw
prefixes (all strict verifications, one core call per device) replay in
place. No end receipt was produced for either prefix. Do not remeasure those
slots. Complete **only the still absent** 35 and 43 registered calls, in
the original order, under fresh idle/lock checks; on Slurm this may be
another card of the same model. No new experiment, forecast or outcome
selected retry. Score only a complete replay. `tools/origami_ext/acquire.py:trials,acquire`
checks the full old manifest before continuation, writes raw receipts,
then checks every packet and CSV in the offline pass. The two first raw
digests, source digests and input pins are in `graph/origami/counter-identity.json:devices`.
The code object and lazy-library hashes are a **post-prefix** snapshot,
not a retroactive attestation. All were read before continuation. Before
the prefix we had the client and host library hashes and full symbol pins.
The profile CSV establishes which symbol ran, not a device code digest.

**[Verified]** `tools/origami_ext/identity.py:header,archive` checks full
main names in unpacked objects and full helper names in the scoped helper
image. `T/src/ContractionSolution.cpp:1815,2089,2144,2229,2495` gives SK
GSU0, GSUC/RR from the solution, no adaptive NT bits in these pins, and
304/256 as the high XCC group. Require the exact printed fields, offsets,
bytes and decimals, including count, grid and M/N/batch/K. Helper names:
`Cijk_DD_PostGSU4_VW2` for FP64 parallel SK (256 / 64 = 4 parts) and
`Cijk_II_HAI_ScaleAlphaVec_PostGSU2_VW4` for integer GSU2. See
`T/src/ContractionSolution.cpp:634,4488,4830,4961` and existing independent
symbol listings `data/feature_enable_p3_devtime_gfx950.csv:83,146`.
Corresponding full SHA-256s are in `counter-identity.json:devices.gfx950.cases.*.post`.
`tools/origami_ext/test_counters.py:Admission` covers the 11 R99 mutations
and more. To replay the reviewer script at 30deb43e352 use the three frozen
JSONs as well as the scripts, the actual **DD** helper, and the profiler's
`Agent 2` not `2` as positive controls. `acquire.py:process,counters` enforces
positive elapsed UTC, strict unique JSON, integer rc and ASCII numeric IDs.

**[R100 metadata clarification]** Frozen `effective_su` is the resolved
count **before** partial suppression. All SK edits of 942:12, 950:11 and
950:30 use four parts here and no stagger in the trace, not 4/32/4 active
starts (`O/src/origami/gemm_extensions.cpp:193,222`,
`T/tensilelite/Components/StreamK.py:1357`). All four queue pairs have zero
**model** steals. Tickets are not a measured steal count.

### Primary MI300X frame refused: XCC names are not settings

**[Observed, supersedes the XCC1 assumption above]** Both continuations
used e55fea68500. All requested raw calls completed. MI355X passed full
offline replay. MI300X refused at `gfx942:22:clamp` with `ValueError:
internalArgs1: expected [8..11] internalArgs1: 08 00 01 4c (1275133960)`.
Actual bytes `08 00 08 4c` (1275592712). All four passes of 942:22 and
942:3 have XCC8, not the XCC1 assumed in `dispatch.py:predict`. Four
arms of 942:12 match. **Do not report a partial MI300X frame as a pass.**
No new GPU launches to rescue a forecast, no calibration from results.

**[Verified source of error, for the main session]** `tools/origami_ext/layout.py:capture`
matches MessagePack to the entire pre-continuation hash inventory by
scoped object, index, base62 UID and exact kernel symbol. Only a `_K1`
field in the serialized solution name can differ from the client name.
`graph/origami/counter-layout.json:metadata` shows XCC8 in the serialized
`sizeMapping` even though **both** names contain `_WGMXCC1` on those
pins. `T/src/ContractionSolution.cpp:1562,1578,2089` uses that field, not
the name, then runtime overrides. Prefer the actual mapping and packet.
The archived SHA-256s of the two raw continuation manifests (excluding
`end.json` and derived receipts) are `fc544ba7d54ae7595353f9ac53bdd0e68d3b6f10a15a799adb8d52c3bb2225c0`
and `34f95be139b130a3bc4874963e103ef495fc6bea38b0f6c5b506e4007909de82`
respectively. The MI300X host time at continuation start reads 30 s
earlier than Git's e55fea68500 time. Both hosts' calls postdate the
forecast; do not infer collector commit chronology from host clocks.

**[Post-acquisition sensitivity, not a new prospective forecast]**
`tools/origami_ext/layout.py:build` separately recomputes all 20 with
the serialized XCC, group −1 interpreted as CU count, chunk group/8 on
XCC8. Before reducing any comparison, the model's 942:22 incumbent
fabric demand drops by 1,870,528,512 B, clamp by 603,979,776 B; predicted
clamp and slab busy deltas both become ties. The two 942:3 arms drop by
614,400 B each with no cycle change. No other price changed. See
`graph/edits/codex-origami-ext-layout.json:predicted_delta`. Rerun
`dispatch.py` for the unchanged freeze, `layout.py` for this separate
diagnostic. Only the latter may use the five exact XCC8 headers. The
original XCC1 forecast still fails launch validation on those arms.
