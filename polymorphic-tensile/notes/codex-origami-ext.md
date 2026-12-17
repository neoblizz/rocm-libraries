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
  `warm=True` for repeated buffers, both phase excesses **zero** per the probe.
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
