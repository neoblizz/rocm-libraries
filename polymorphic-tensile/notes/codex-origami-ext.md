# Which performance edges need more than stock Origami?

**Final verdict, December 16, 2026: keep stock.** The analytical extensions
count work better than they price service. Combined held-out absolute log
error .02528 does not beat zero .02260 on paired E. A split signal by
problem does not survive kernel clustering. MI355X matches all 11 work
counts but none of the fabric or busy levels within 20%; the MI300X
primary frame is refused. S4 and the exploratory S6.3 check identify no
exposure coefficient. No kernel change, selection, or tuning. See the
[five-patch handoff and evidence index](../handoff/origami-mechanisms.md)
and the held-out, counter, S6.3 and R120 sections below. The initial
proposal and superseded assumptions remain for chronology.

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
earlier than Git's e55fea68500 time. The MI300X prefix likewise reads
21:07:08 vs 21:07:34 PST at afa480b82b3 (December 16, 2026). Both
hosts' calls postdate the forecast by recorded UTC. The clocks prove
**neither** collector-commit ordering; source digests bind the bytes.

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

### Counter agreement [measured unless marked as prediction]

**No general validation.** Work and aggregate atomic counts match;
neither identifies service time. MI355X level estimates fail the busy
and fabric-byte gates. On the separate MI300X diagnostic, a very large
change in L2 misses is reproduced without explaining busy cycles. The
failure is in pricing as well as launch reconstruction. Do not use these
checks to enable any feature or replace a kernel.

`graph/edits/codex-origami-ext-counters.json:measured_delta.gfx950` is the
only full **primary** result. MI300X has a **refusal** there; all MI300X
observations below are from `graph/edits/codex-origami-ext-layout.json:measured_delta`,
the **post-acquisition diagnostic** at `f99265e0f24`. Its four original
packet matches and five XCC corrections are flagged separately. No merging
of partial frames. Per endpoint `rows` gives counts, rates, byte/cycle SD,
errors (observed minus model, relative to model), exact and tolerance checks.
`contrasts` gives signed paired changes. Results are conditional on cold
**model** state, not a claim that a fresh process flushes either cache.

| architecture, admissibility | waves + grid | MFMA | atomics | L2 ±10 pp | fabric ±20% | busy ±20% | wave proxy ≤ ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|
| MI355X primary |11/11|11/11|11/11|10/11|0/11|0/11|11/11|
| MI300X diagnostic only |9/9|9/9|9/9|3/9|8/9|3/9|7/9|

Each entry below is **prediction / observed**. Busy is the sum of
per-dispatch maxima for the main and any PostGSU, not time or a
frequency-normalized speedup. SD in pp is across the four within-pass
after/before ratios (two counter sets × two orders, not four independent
repetitions). L2 = TCC hits in pp, fabric = the registered read proxy.

|device:case, edit vs source|busy %|SD|L2 pp|fabric %|
|---|---:|---:|---:|---:|
|950:9 remove SU|0 / −2.53|4.50|0 / ≈0|0 / ≈0|
|950:9 WGM 1→8 after clamp|0 / −1.34|1.78|0 / ≈0|0 / ≈0|
|950:9 queue vs DP|+3.92 / +8.54|6.48|0 / +.11|0 / +.18|
|950:9 steal vs queue|+1.89 / +.12|4.14|0 / −.03|0 / −.04|
|950:11 parallel SK vs DP|−74.37 / −25.03|2.09|+37.50 / +35.87|−66.67 / −65.63|
|950:11 split queue vs DP|−52.06 / −44.95|2.46|+37.50 / +30.61|−66.67 / −60.61|
|950:11 steal vs split queue|+2.55 / +2.90|8.00|0 / −.02|0 / −.60|
|950:30 static SK vs GSU2|+161.52 / −17.93|3.14|+25 / −25.07|−60 / +65.31|
|942:12 static SK vs DP¹|−47.51 / −20.27|3.54|+25 / +23.62|−37.50 / −54.23|
|942:12 split queue vs DP¹|−46.64 / −18.29|4.65|+25 / +20.51|−37.50 / −52.67|
|942:12 steal vs split queue¹|+.74 / +2.10|6.72|0 / +.38|0 / +1.05|
|942:22 remove SU²|0 / −.60|2.18|+.19 / +.19|−1.09 / −1.10|
|942:22 WGM 8→1 after clamp²|0 / +3.47|8.12|−13.53 / −13.60|+78.26 / +79.83|
|942:3 steal vs queue²|+2.41 / −10.11|15.04|0 / −.13|0 / −.01|

¹ Diagnostic, packet matched. ² Diagnostic, only serialized XCC8 matches.
The preregistered XCC1 clamp and slab predicted −16.04% and +.88% busy;
**not measured at that setting**. These clamps used the disable-SU debug
override, not the USO API. No physical pitch, strip, swizzle or RDNA
channel test is inferred from a CDNA slab-order observation.

* **Fixup and stealing.** The two PostGSU roles match symbols, waves,
  grids and zero MFMA. Separate helper fetch proxies are preserved. They
  are not isolated partial bytes. On the four pairs, main TCC atomics
  (predicted = observed in both core repeats): 950:9 **512→768**,
  950:11 **768→1024**, 942:12 **192→256**, 942:3 **2152→3064**.
  The busy change is smaller than its sample SD on all four. No claim of
  steal benefit, actual steal count, arrival order or queue stall time.
  950:30 reverses **all three** predicted signs despite exact work counts.
* **Busy and occupancy.** All 11 MI355X busy observations exceed model
  levels by 53–387%. `mean_waves_per_cu` is only the registered SQ
  **proxy**. `busy_cu_fraction` is its analogous busy-CU diagnostic ratio,
  **not** a physical fraction (e.g. 3.64 on 942:22). Do not divide it
  retrospectively to make it fit. The SDK describes both counters in
  quad-cycles but defines `MeanOccupancyPerCU` for these targets using
  high-resolution `SQ_LEVEL_WAVES`, **not collected**; true occupancy is
  not validated. 942:3 used occupancy floor one in the projection though
  its scoped kernel has three (`counter-layout.json:metadata`), so the
  apparent ceiling violation is not a hardware limit test.
* **Bytes, last-level and HBM.** In all main fabric samples the
  MC-destined request count equals total EA reads. It does not split MALL
  hits from misses. Neither inventory lists an explicit MALL/LLC/HBM/UMC/L3
  event under the scan in `acquire.py:check_start` (`names: []`), not proof
  they are impossible via other interfaces. MALL and post-MALL HBM remain
  **null**, never zero. For 950:9, BUBBLE = 0 in the first incumbent
  pass and FETCH_SIZE is about half the prediction. ROCm 7.2's definition
  uses `TCC_BUBBLE` (gfx950 event 62) although a distinct
  `TCC_EA0_RDREQ_128B` (45) is also described as 128-byte reads. The latter
  was **not collected**. A request-size or event-definition mismatch is
  a hypothesis, not grounds to double observed bytes. Counts include all
  requesters; predictions model A/B only. Definitions: installed ROCm 7.2
  `share/rocprofiler-sdk/counter_defs.yaml:573,1342,1635,3315,3647,5373,6504,6677,6715,7577,7628,8105,8264`,
  SHA-256 `a4f129653c1f1ea35458a09c81eb8f6e2be3be62661ec5bbd4b5aadceb11a2e5`
  on the local and MI300X installations, not separately attested inside
  the MI355X allocation. Only ROCm version equality and visible counters
  were captured on MI355X.

**Reproduction.** Both remote runs used ROCm 7.2.0, driver 6.16.13, no
clock locks. `graph/origami/counter-gfx{942,950}.json:prefix,equipment,slots`
gives UTC, idle clock snapshots, hashes, IDs, full main headers, summary,
counts and verification norms. The first segment has no post-idle check;
the continuation has both. `bash gpu-lock.sh -w 5 bash collect.sh ARCH
BUILD OUT FIRST` at e55fea68500, with the original prefix at the revision
above. Code objects, stdout, stderr, process IDs, agent inventories and
raw profiler CSVs stay private. `tools/origami_ext/counter_score.py:capture`
matched every raw hash, checked the exact failed default replay on 942,
and checked processor, queue, dispatch order and strictly positive
durations. `python3 -B tools/origami_ext/counter_score.py` independently
rechecks the **published** receipts and reproduces both summaries, not
the unpublished bytes or physical machine identity. `--capture DIRECTORY`
also repeats the raw checks. `test_counters.py` covers packet, CSV, JSON,
receipt mutation and request-size arithmetic. No USO or bitwise correctness
conclusion from `--verify_strict` norm and allclose checks alone.

**[R112 replay correction]** `tools/origami_ext/counter_score.py:registered,publish`
now reconstructs both entire graph records from the canonical pre-result
objects at 438cafb30d9 and f99265e0f24, not a mutable comparison list.
Exactly 14 comparisons including 950:30 and all three XCC diagnostics,
byte-exact typed output. `test_counters.py:test_bound_documents` rejects
changing predictions, initial evidence, hashes, boolean types or dropping
a contrast with its result in either document. Seven CPU tests pass.
No altered counter observations, new profiling or scoring rule changes.

## S4: does phase service survive independent arithmetic? [registered]

**Before new data.** Do not amplify or rescore F or E. Steering at
73828408b6a and 2e501ee63ea: **3/7** active F problems are L2-resident in
the warm model (4/9 total). A changed service term can be masked in
`O/src/origami/gemm.cpp:memory_latency_impl,tile_latency_impl`; whether
that is the physical source of a magnitude miss remains a hypothesis.
No revised composition will be evaluated on these exposed GEMMs.

`graph/edits/codex-origami-ext-exposure.json:predicted_delta` tests that
cutting the stagger-to-spread edge has **zero exposed cost** when
independent arithmetic exceeds the isolated unaligned and aligned times.
Service-only priors retain S3's limits: calibration pitch and footprint
confounded, C alone insufficient, levels inferred by size not counters.
`tools/origami_ext/exposure.cpp:exposure,experiment` crosses pitch and
size this time: 4, 32, 256 MiB × 4, 8 KiB; 128 B chunks; 0, 16, 128
additional FP32 FLOP/B. Single compiled ISA, 32 workgroups × 128 lanes,
private panels, two warm launches and 7 rotated mirrored blocks. Each
lane reads one 16 B vector per step and performs four independent FMA
chains, or evaluates the same arithmetic without loading. CPU disassembly
before registration: one `global_load_b128`, four `v_fmac_f32_e32` in the
inner loop and one `s_wait_loadcnt` before consuming the result. Both
address orders process identical data. The third arm estimates the math
floor, not a different GEMM. Padded +128 B rows spread even without the
start shift: the 16 rows occupy successive bins; successive groups rotate
the first bin by 16 without stagger or 17 with it, filling the 32 bins.

The primary quantity is **absolute time gap with math / gap without math**,
not the ratio of slowdowns diluted by the longer math loop. Eligibility,
positive controls and the all-pitches gate are in `graph/origami/exposure-plan.json`;
`tools/origami_ext/exposure.py:level,contrast` fixes the reducer. No
selection by measured effect. A null rules out admission **on this proxy's
support only**, not every concentration effect. A resolved partial
exposure can motivate a new switch only with distinct constants and a new
prospective test; not a retroactive correction to 371a329f7b6.

### S4 result [measured]: no exposure coefficient identified

**None of the six no-math controls resolved.** Do not interpret this
as complete hiding by compute: the putative penalty is not established
even before adding math in this one-vector-per-step regime. All 12
nonzero-intensity cells had the arithmetic control above both no-math
readers in every block, but none passed the signal gate. In particular
there is no evidence here to add an L2 concentration price. Report
`exposure: null` at all three sizes, **not** zero measured exposure.
No new composition switch, constants, panel, selection or re-fit. The
registered proxy does not explain the stagger magnitude on this support;
this does not rule out other patterns of memory concentration.

`graph/origami/exposure.txt:1–2,3–542,543–1082,1083–1622,1623–1624`
binds registration 440bb777964, UTC start and end (05:32:35–05:32:45 UTC
December 17, 2026), device, 108 full CPU checks, 1,512 event slots and
idle completion. Local gfx1201, ROCm 7.2, no clock locks. One acquisition,
`bash polymorphic-tensile/tools/origami_ext/exposure.sh run`; same WSL
SMI error and signal warning as the private-page probe. Reproduce the
table with `python3 -B tools/origami_ext/exposure.py`. Entries are
aligned vs spread median percent ± sample SD in pp over seven blocks.

| useful MiB / pitch KiB | no math | +16 FLOP/B | +128 FLOP/B |
|---|---:|---:|---:|
|4 / 4|+1.31 ± 3.52|+.55 ± 4.65|+.21 ± 1.90|
|4 / 8|+3.91 ± 13.53|+1.67 ± 3.86|−.31 ± .61|
|32 / 4|−.07 ± 5.46|+.18 ± 3.77|+.41 ± .31|
|32 / 8|−.06 ± 3.84|−.03 ± .26|+.12 ± .77|
|256 / 4|+.11 ± 2.44|+.29 ± .61|−.33 ± .45|
|256 / 8|+.52 ± 3.02|+.23 ± 1.64|+.02 ± .48|

Even the +.41% point has a larger padded control (+.54%). See
`graph/edits/codex-origami-ext-exposure.json:measured_delta.levels` for
all pad controls and absolute gaps. **[Hypothesis]** Outstanding load
count, not just row-start C, matters: S1's 32 MiB, 4 KiB, 128 B case
uses 64 groups of 256 threads and four vector loads per lane per step;
S4 uses 32 × 128 with one load. Other loop and allocation changes prevent
isolating this factor (`tools/origami_ext/strided.cpp:experiment,strided`,
`tools/origami_ext/exposure.cpp:experiment,exposure`). No choosing the
reader with the favorable result or copying the earlier +28.78% to S4.

## Held-out effects of each extension [cross-check, not a new fit]

**Verdict: no general improvement over predicting zero.** Keep stock as
the default. A split-schedule signal on a small intervention panel is
worth retaining, not a general enablement rule. Do not promote any change
from these results. All comparisons are same-incumbent; no recovery by
selecting another solution. An extension arm may be a **projection** of
the launch, not proof the production path executed that schedule.

**Provenance.** `python3 -B tools/origami_ext/heldout.py` reads Git objects
on the main session's branch without checking it out. It verifies the
chronology stock 11dcdbbaeb1 → switched 009712c7438 → F gate 5f7f80c5e92 →
F measurement 3dc76ff81ff → scores b002ffea126. The two frozen row maps
are `009712c7438:polymorphic-tensile/graph/origami/{switched,fresh-predictions}.json:rows`;
model 371a329f7b6, adapter dcc13e3a69b. No new measurement or forecast
here. The cross-check takes the joined outcomes and noise classes from
`b002ffea126:polymorphic-tensile/graph/origami/switched-scores.json:rows`,
not an independent extraction of every historical timer. It checks all
339 identities and every priced percentage against the frozen endpoint
costs. It recomputes tied ranks, two clustering units, errors, resolved
hits and bootstrap differences for 15 panels, including an extra direct
stealing subset. Primary problem bootstrap seed 20261216, post-hoc sorted
UID bootstrap seed 5105; 10,000 common draws, percentile 95% intervals.
`graph/edits/codex-origami-ext-effects.json:measured_delta.panels` gives all
arm-level estimates, with native inputs and data digests by reference.

**Scope.** Historical E is the original held-out split, not blind to
mechanism design. 203/305 rows have all projections, covering 55 problems,
42 UIDs. Only 126 rows survive the combined arm's support filter and 58
of those move (`b002ffea126:.../switched-scores.json:panels.E.proxy.all,E.moving.all`);
neither subset is substituted for the paired primary. The 20 gfx950
historical projections assume off-mode, unverified as noted above. STRUCT
split is separate. M4 overlaps E. F is the new prospective **diagnostic**,
not powered for magnitude. Scores using S1 have three limitations:
calibration pitch was confounded with size, C alone is insufficient, and
MALL vs DRAM is a size proxy, not counter attribution. The later null
exposure probe changes none of the frozen scores.

Median |log prediction ratio − log observation ratio| per problem then
across problems, **same rows in each line**. P3 is unanchored structure.
Traffic = reuse + camping; single switches are not additive. LOCO uses
the same outcome-free mapping on each held-out case study. No pooling.

|panel|n|zero|P3|stock|reuse|camping|traffic|fixup|stealing|all|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|E|203|.02260|.02260|.03481|.03481|.04317|.03481|.03109|.03156|.02528|
|E excluding gfx950|183|.01799|.01813|.02194|.02194|.03133|.02685|.01959|.02360|.02082|
|LOCO local USO|158|.01145|.01172|.01145|.01145|.01523|.01355|.01145|.01145|.01355|
|LOCO Stream-K|45|.07506|.05754|.14291|.14291|.14291|.14291|.07439|.14291|.07439|
|Steal vs queue alone|3|.00197|.00197|.00197|.00197|.00197|.00197|.00197|.02508|.02123|
|STRUCT split|16|.39709|.10041|.39709|.39709|.38382|.39709|.19508|.39709|.11974|
|M4 overlap|3|.09076|.09264|.09076|.10423|.11795|.12353|.09076|.09076|.12353|
|F|9|.01315|.01411|.01315|.01315|.01315|.01315|.01315|.01315|.01315|

**Noise and direction.** E has repeat or repeat-composite floors on
138/203 rows. Sign resolved above one floor: 88/203 (63.8% of known);
magnitude above two: 70/203 (50.7% of known). A tie on a resolved sign
does not win; magnitude hit requires error within one floor. In the order
P3, stock, reuse, camping, traffic, fixup, stealing, all:

* E signed Spearman ρ: .277, .202, .153, .315, .343, .319, .202, **.421**;
  zero undefined. Correct signs /88: 50, 14, 19, 40, 39, 20, 19, **48**;
  within floor /70: 4, 1, 1, 3, 3, 3, 1, **5**. Combined sign interval
  [.376, .707] includes chance. Combined error gap vs zero +.00268,
  CI [−.01161, +.01558]; per UID .07266 vs .0770, gap CI [−.0966, +.0232].
* **Stagger and reuse:** local traffic 25/56 signs and 2/42 magnitudes.
  The M4 cap gets 0/2 signs. On F, traffic gets 2/2 signs, 0/2 magnitudes,
  seven ties; the two resolved observations share one UID. Excluding the
  guard-interrupted case leaves only one resolved result. These are not
  independent kernel wins. See main `4b14d9fe2a0:polymorphic-tensile/notes/graph-origami.md:§11`
  for the distinction: F's mainloop masks the change; on M4 the model
  exposes a change in the wrong direction. No basis to switch windows.
* **Split and fixup:** on STRUCT split, fixup alone has ρ .777, 10/15
  signs, 1/15 magnitudes and CI [−.553, +.248] vs zero. All has ρ .897,
  12/15 signs and 2/15 magnitudes. The problem-weighted difference
  [−.559, −.033] excludes zero but the **nine-UID** difference does not:
  .20200 vs .27742, CI [−.585, +.007]. This is not evidence of superiority
  to P3. LOCO Stream-K all has 23/32 signs, 3/28 magnitudes, difference
  CI [−.051, +.040]. Pressure, work and workspace are not service time.
* **Stealing:** `ws_SQ` is the actual incremental contrast. Only one
  resolved of three (all gfx942); matched sign but not magnitude.
  `mbc1f81d0d0`, `mcf75b74273`, `m01683b15b5` in the pinned score rows:
  standalone stealing predicts +2.742%, +.547%, +.239%; observed +.197%,
  +3.847%, −.078% at 1.00, 1.762, 2.121 pp floors. Queue vs DP or
  stealing vs DP does not isolate the stealing edge.

## S6.3: private high-demand check [exploratory registration]

**Outcome-informed after S4, one acquisition at most.** R118 and steering
1a04eec77ca. Retain the S4 null: **no resolved baseline gap**, not proof
of complete overlap. The two admitted excesses rest on **one** acquisition
of S3's six strided geometries. `O/src/origami/gemm_extensions.cpp:trace_panels`
prices them regardless of in-flight demand when enabled. Demand dependence
is a hypothesis, not isolated by contrasting two different readers.

`graph/edits/codex-origami-ext-replication.json:predicted_delta` cuts
StaggerU → start spread. At 2/4/8/16/32/64 KiB pitch the prior predicts
**+13.92, +28.78, +27.59, +12.94, +13.42, +12.94%** isolated service,
respectively, from `(1 + excess × C_aligned)/(1 + excess × C_spread)`.
Still pitch/size confounded, start concentration alone insufficient,
service level inferred by size. Padded control and compute-dominant gap
both predict zero. No prediction for a GEMM or new fit to any panel.

* `tools/origami_ext/replication.cpp:private_reader,experiment,main`
  retains `strided.cpp:strided`'s **private traversal**: all six geometries,
  both pads, masks 31/0, 32–64 groups of 256 threads. Per lane per K step:
  4, 4, 8, 4, 8, 4 vectors respectively, **not** simultaneously outstanding
  loads. Four FP32 FMAs × 0/32/256 rounds per 16 B = 0/16/128 FLOP/B.
  One image for all arms including no-load arithmetic. CPU disassembly:
  `global_load_b128` at 0x19e0, optional FMAs at 0x1a24–30, then branch
  to the load wait at 0x191c before summing. The new image, register use,
  extra branches and S4 mirror order need not reproduce S3 timing.
* `graph/origami/replication-plan.json:cases,eligibility,signal,admission`:
  seven rotated mirrored blocks, two warm and four timed launches per slot.
  `tools/origami_ext/replication.py:level` runs the **unchanged** S4
  `exposure.py:level,contrast` with each size's three pitches. Require the
  fresh zero-math control for every pitch; both positive intensities enter
  if eligible across all three. No ignoring a failed pitch or intensity.
  All six zero-math signals would replicate only the **qualitative private
  gap**, not the coefficient: S3 used another gate and required ≥2/3
  matching shared checks per size. No shared check in this experiment.
* A failed control or null is **not identified**. At most a prospective
  candidate on passing support, never a revision to 371a329f7b6. Stop
  after this acquisition. No rerun for a null, no refit, no extrapolation
  or rescoring E, F, M4 or STRUCT. Source and image pins, the lock and
  slot guard: `tools/origami_ext/replication.sh:build,run`, `replication.py:design,check_registration`.
  `tools/origami_ext/test_replication.py:Admission` passes three CPU tests
  covering all-pitch eligibility, the positive case and control failures.

### S6.3 result [measured]: qualitative private gap, no exposure coefficient

**Six of six fresh no-math controls resolved; neither size identifies a
partial-exposure fraction.** The gap does not simply go away with math.
At 256 MiB and 128 FLOP/B the zero-gap prediction fails on all three
pitches. Two absolute gaps **grow** instead of shrinking. Do not fit a
fraction to the remaining pitch. This exploratory check after the S4 null
does not replicate the original coefficient or justify a GEMM correction.

One acquisition, `bash polymorphic-tensile/tools/origami_ext/replication.sh run`
on the local gfx1201 under the lock, same image at **9a39eb47abd** both
ways. ROCm 7.2; nominal clocks only, same WSL SMI error and exit warning
as the other readers. `graph/origami/replication.txt:1–2,3–812,813–1622,1623–1624`
binds UTC (05:46:05–19 December 17, 2026), image plan, header, 108 CPU
comparisons, 1,512 slots and idle completion. No tuning database. Reproduce
with `python3 -B tools/origami_ext/replication.py`. Median aligned vs spread
% ± sample SD in pp across seven paired blocks. Last three columns are
median **absolute time differences** (signed aligned minus spread, µs).

|pitch KiB|0 FLOP/B|16 FLOP/B|128 FLOP/B|gap 0|gap 16|gap 128|
|---:|---:|---:|---:|---:|---:|---:|
|2|+117.70 ± 16.39|+17.88 ± 8.26|−.17 ± .10|31.716|9.324|−.515|
|4|+44.50 ± 5.23|+11.62 ± 5.93|−.43 ± 1.05|12.279|6.359|−1.285|
|8|+22.65 ± 6.69|+6.28 ± 6.09|+.03 ± .94|12.989|5.889|.150|
|16|+24.94 ± 3.41|+21.49 ± 4.17|+12.94 ± .50|203.008|188.689|308.676|
|32|+14.35 ± 3.66|+38.22 ± 5.65|+5.77 ± .73|107.900|270.792|262.394|
|64|+12.12 ± 2.14|+13.94 ± 2.22|+2.55 ± .48|61.501|70.466|58.806|

`graph/edits/codex-origami-ext-replication.json:measured_delta.levels`:

* 32 MiB: arithmetic exceeds both no-math times in all seven blocks at
  both intensities for each pitch. At 16 FLOP/B two of three gaps resolve;
  8 KiB fails (only 4/7 positive, pad-adjusted gap 5.24 ± 6.85 µs).
  At 128 FLOP/B none resolves. A null is not an equivalence test.
* 256 MiB: 16 FLOP/B fails dominance at every pitch, 0/7 in each.
  At 128 FLOP/B all three pass dominance and signal. Ratios of median
  gaps to no-math gaps are 1.52, 2.43, .96. Ratios above one violate the
  registered partial-exposure condition. **Both estimates stay null.**
* An arithmetic-only time is not a physical lower bound: at 32 MiB, 2 KiB
  pitch and 16 FLOP/B, for instance, the arithmetic-only median is 69.60 µs
  vs 53.09 µs with spread loads. Scheduling, instruction mix or clock
  response could matter [hypotheses]. The strict maximum misses on this
  proxy; its role in GEMM timing is not isolated. S4, the prior constants
  and every held-out score stand unchanged. No more acquisitions.

## R120: reject an impossible static parallel launch [product-only guard]

**Reproduced on CPU at 79465d72e37.** A gfx942 FP16 TN 128×128×256
problem, MT64×64 DU32 MI16³ occupancy 1, static Stream-K 3, grid 8 and
parallel reduction, has four output tiles × two parts. With `fixup` on,
absent `sk_tiles` and explicit 4 each give eight partial writes, eight
reads and 262144 B. Explicit zero, `dp_only=true` or both incorrectly
gave zero traffic. `T/src/ContractionSolution.cpp:8322` and
`T/src/StreamK.cpp:computeParallelReductionSplit` pack **2** in the
`skTiles` argument: it means the **factor**, not the semantic region.
`O/src/origami/streamk.cpp:launch_partials` handles this case first.

**Graph edit** `graph/edits/codex-origami-ext-parallel-region.json`:
`O/src/origami/gemm_extensions.cpp:schedule` now requires parallel
coverage of all tiles. Leave `options.sk_tiles` unset or pass **4** in
this example. No change to any coherent price; invalid combinations are
unpriced, not cheap DP. `O/tests/test_gemm_extensions.cpp` (static parallel
reduction test) passes all eight assertions. OLC-off suite: 223 cases,
772508 assertions. No GPU work or new estimate on an evaluation panel.
The 371a329f7b6 forecast artifact is unchanged: `tools/origami_ext/dispatch.py:predict`
already uses all tiles for parallel SK; `009712c7438:polymorphic-tensile/tools/graph_origami/extensions.py:resolved_launch`
omits both overrides. No inference from a solution name or raw word alone.
