# Phase 13 B: score one incumbent, twice

**Current policy (97627207f3e, supersedes earlier zero scores).** Stock
grid estimation does not read explicit GSU (`shared/origami/src/origami/gemm.cpp:606,681,3573`)
and reads a fixed WGM only with gfx1250 and TensileLite parameters
(`gemm.cpp:358,381,392`). The optional per-backend capability check in
`shared/origami/edit_delta/edit_delta.cpp:analytical_limit` refuses unmodeled
edits. On all three CLI profiles this means **unsupported**, null times
and delta, and `accuracy_ref` **not applicable**. Prior stock zeros below
are historical diagnostics only. A measured tie is not implied, nor does
a model returning the same value twice in itself cause a refusal.

**CPU measurements after B-1.** On the first masked Release run of
`shared/origami/tests/test_edit_delta.cpp:[edit_delta][latency]` after the
change, median per supported pair after warm-up (101 calls): 0.000811 ms
analytical on gfx1250 WGM 4 → 1, 0.012919 ms Formocast on gfx942 GSU 4 → 1.
BF16 2048×512×1024, 128×128×32 tile. 260/260 masked CTests passed. The BBS
fixture now reports four stock refusals and four OK simulation predictions.

**Closure and fallback guard (6cd15ff6f78, B-3/5/6).** Under
`projects/hipblaslt/tensilelite/tensilelite/`, `SolutionStructs/Solution.py:3092,3106,3515`
shows why a null accumulation buffer must not be translated into a guessed
algorithm and how `WorkspaceCheck` carries the split. Formocast only
charges methods 2/3 (`shared/origami/src/simulator/tensilelite/formocast_simulator.cpp:209,220`).
`shared/origami/edit_delta/edit_delta.cpp:simulation` refuses any other
split method above one on either side. `edit_delta/score.py.in:check_derived_changes`
accepts only a pure split multiplier change or empty closure; a changed
`_GlobalAccumulation` needs a different descriptor and is refused. On the
same 72 plans, each of 3,416 GSU edits changed only that multiplier. The
review's 175 affected entries did not reproduce as a count of exact edits:
197 additions refer to 173 distinct source-file/slot pairs across ten files.
No algorithm was imposed. Two PartialsBuffer rows are separately identified.

**CPU replay.** 8,711 stock refusals; 5,735 OK Formocast (326 removals,
2,383 additions, 3,026 WGM changes), 5,053 nonzero; 2,976 Formocast refusals.
All OK simulation rows disclosed the occupancy floor. 261/261 masked
Release CTests passed, including missing clocks and occupancy, duplicate
and empty inputs, nonfinite JSON, path containment, environment overrides,
file output and unmodeled derived paths (`shared/origami/tests/test_edit_delta_cli.py:ScoreContract`).

**Provenance (4440d551631, B-4).** The `optgraph.scores/1` top-level
`provenance` binds all rows to the exact input bytes and checked source
YAML by SHA-256. The supplied TensileLite revision is syntax-checked,
not attested. `shared/origami/edit_delta/score.py.in:scores,main` also
records the requested models, the stock latency source stamp
(`shared/origami/CMakeLists.txt:ORIGAMI_SOURCE_HASH`), and a separate
edit API and adapter stamp (`shared/origami/edit_delta/cli.cmake:_edit_delta_hash`).
`shared/origami/edit_delta/bindings.cpp:hardware_profile` reads back the
offline hardware and the simulator's own constants. They differ: e.g. the
gfx942 reference clock is 2.1 GHz, not the simulator's boost value of 2200.
Neither value is a measured clock. No path or wall-clock stamp is included.

**CPU check.** The BBS plan produced byte-identical outputs between
masked Release shared (261/261 CTests) and Debug static, OLC disabled
(235/235). The input digest matched the file; the stock `sha256:16be37745d7b…`
matched the pre-feature model stamp, distinct from the scorer's
`sha256:e40310944f5a…`. There is no new default-on library feature.

## Verified in source

Paths prefixed `O/` are under `shared/origami/`. The opt-in API is
`O/edit_delta/include/origami/edit_delta.hpp:score,backends`. A local
registry can supply another endpoint evaluator. No edit is a candidate
search. The same problem, device and solution enter both evaluations;
`O/edit_delta/edit_delta.cpp:same_incumbent` rejects substitution or a
second knob. It checks occupancy, index, workspace, grid policy and
non-temporal availability separately because `O/include/origami/types.hpp:config_t::operator==`
does not compare those fields. The CMake switch defaults off and the new
sources are outside the existing OLC source stamp (`O/CMakeLists.txt:ORIGAMI_ENABLE_EDIT_DELTA,_origami_stamp_files`).

The two graph paths are `GlobalSplitU → tensile_params_t::global_split_u →
split grid, K iterations, reduction` and `WorkGroupMapping →
config_t::workgroup_mapping → workgroup order → cache reuse`
(`O/include/origami/types.hpp:tensile_params_t,config_t`). Both feed
`100 × (edit_us − base_us) / base_us`; negative means faster, **not** a
decision to ship. There is no GPU measurement or change to code generation.

- **Stock analytical**: `O/src/origami/gemm.cpp:compute_total_latency`
  uses cycles for `prediction_modes_t::estimation`; divide by
  `1000 × hardware.compute_clock_ghz` (`O/src/origami/origami.cpp:compute_perf_gflops`).
  On gfx942 `compute_launch_parameters` starts a non-Stream-K grid at one
  workgroup per output tile. `predict_workgroup_mapping` derives its own
  mapping. These two edits therefore predict **zero** in stock estimation
  on this path. The detail field flags this projection. Phase 12's P1
  magnitude result is for a graph forecaster, not a measured accuracy
  for this stock call or a sign gate (`polymorphic-tensile/phase13/CONTRACT.md:What phase 12 established`).
- **Formocast**: `O/src/origami/gemm.cpp:3456,3573,3591,3611` dispatches
  simulation, forwards both knobs and returns microseconds directly. No
  separate simulator scorer is needed. `O/include/origami/simulator/tensilelite/formocast_simulator.hpp:SizeMapping,PredictedPerformance`
  defines the fields. `O/src/simulator/tensilelite/formocast_simulator.cpp:predictedPerformance`
  prices rounds and GSU overhead. `O/include/origami/simulator/tensilelite/formocast.hpp:computeL2CacheHitRate`
  and `O/src/simulator/tensilelite/formocast.cpp:511` describe the cache path.
  The pass-through does not forward GRVW or GWVW; the simulator's mapping
  defaults these to one. Accuracy: **unmeasured in phase 12**.
- **Refusals**: check each side before subtraction, including maximum
  double (`O/src/origami/gemm.cpp:compute_total_latency`) and 9999999.9
  (`O/src/simulator/tensilelite/formocast_simulator.cpp:predictedPerformance`).
  Validate XCC divisibility before the assertion at
  `O/src/simulator/tensilelite/formocast.cpp:451`. The evaluator checks the
  instruction table rather than taking the default slow latency in
  `O/src/origami/hardware.cpp:hardware_t::get_mi_latency`.

## CPU observations, December 18, 2026

Started from `bc8f6349532`. Standalone Release, ROCm compiler, GPU visibility
masked. Stock baseline 253/253 CTests passed. No GPU, counters, model fitting
or kernel sweep. `O/tests/test_edit_delta.cpp:incumbent` adapts the gfx942
BF16 example in `O/tests/test_formocast.cpp:140` (2048×512×1024),
GSU 4 → 1 and WGM 4 → 1 on a 128×128×32 tile. Both edits distinguished
Formocast endpoints and projected to zero in stock estimation. Both
matched their native endpoint calls in the units above.

The first Release `[edit_delta][latency]` test (one warm-up, median of
101 `score` calls for that GSU pair, no JSON) measured **0.001193 ms**
for analytical and **0.017728 ms** for simulation. References are frozen
in `O/edit_delta/edit_delta.cpp:backends`, not sampled into hashed output.
They measure CPU evaluation cost on one fixture, not GPU execution or
a guarantee on other shapes.

## Adapter and replay

Use the command in `O/README.md:JSON adapter` with all three device
visibility masks (`HIP_VISIBLE_DEVICES`, `ROCR_VISIBLE_DEVICES`,
`CUDA_VISIBLE_DEVICES`) set to `-1`. The C++ option alone has no Python
dependency. `O/edit_delta/cli.cmake` builds a small nanobind module and a
Python command, beside each other in the build tree. JSON uses the standard
library. The adapter reads the source YAML with a safe PyYAML loader; it
does not run kernel-generation or selection code.

**Verified mapping.** `O/edit_delta/score.py.in:load_logic,incumbent`
checks the file digest before parsing, merges `DefaultSolution` with the
indexed entry and verifies the exact `(M,N,batch,K,index)` binding, names
and starting value. No guessed shapes from kernel name fragments.
`O/edit_delta/bindings.cpp:profile,make_problem,make_config,score_edit`
uses the offline profiles in `polymorphic-tensile/graph/origami/constants.json:profiles`.
The YAML numeric data types are **not** Origami enum ordinals. References
under `projects/hipblaslt/tensilelite/`:

- `rocisa/rocisa/include/enum.hpp:DataType`,
  `include/Tensile/PredictionLibrary.hpp:323` (MI input A, XF32 override),
  `tensilelite/Contractions.py:SizeMapping.FromOriginalState` (GA codes,
  wave count and split metadata), `include/Tensile/UtilsOrigami.hpp:makeOrigamiConfig`
  (MT, MI, vector widths, occupancy floor and mapping).
- Missing loop clocks are not hardware measurements. `tensilelite/SolutionStructs/Solution.py:2618`
  initializes zero; `tensilelite/create_library/run.py:548` assigns
  assembly-pass results. `O/src/simulator/tensilelite/formocast_simulator.cpp:566,702`
  takes zero literally. For that input only, the CLI explicitly supplies
  `O/src/origami/gemm.cpp:compute_mt_compute_latency` for **both** simulation
  endpoints. Native callers' explicit configs are passed through unchanged.

**CPU test.** 259/259 masked Release CTests passed with the CLI (253
unchanged, five native cases, one JSON suite). `O/tests/test_edit_delta_cli.py:ScoreContract`
checks exact bytes across processes, backend filtering, retained edit IDs,
both nonzero simulation deltas, per-edit unsupported status, overflow,
name and source failures. `O/tests/fixtures/edit_delta.yaml` is synthetic.

**Predictions, not timings.** Also replayed a hand-constructed contract
input against `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml:544`.
For solution 0 (4096×1024×16384, batch 1), GSU 2 → 1 and WGM 8 → 1
gave +68.6331% and +9.9830% in Formocast. Solution 1
(6144×1024×24576) GSU 1 → 2 and WGM 8 → 1 gave +26.9448% and
+10.8513%. Stock projected all four to zero. Two separate CLI processes
produced identical bytes. No legality, runtime or measured sign claim:
this checks the B adapter, not A's live oracle or C's verifier.

## Boundary checks

- A negative descriptor test with MIWaveGroup [2147483647, 2] exposed an
  unbounded walk through the epilogue loops (`O/src/origami/gemm.cpp:2577`).
  I stopped that probe. In 03e20fb8396, O/edit_delta/edit_delta.cpp:validate
  rejects nonsensical wave geometry, vectors, and loop fields before calling
  either model. The grid bound also limits the split-by-axis scratch arrays
  (O/src/simulator/tensilelite/formocast.cpp:443). Formocast uses its
  own NumCUs, not a caller's partial budget (formocast_simulator.cpp:623).
  The same bad wave group now returns unsupported; an 18-input malformed
  launch check finished under UBSan without a diagnostic. These checks
  exercise input safety, not optimization effects.
- CPU Release shared 259/259; Debug static (OLC off) 233/233; identical
  adapter JSON on the two-row replay. Staged install included the C++ header.
  Separately, the CLI fixture suite passed with undefined-behavior checks.
- Cross-track CPU plumbing: an archive of C at 3da94347cfc,
  projects/hipblaslt/utilities/optgraph/__main__.py:score_edits and
  ranking.py:rank, accepted B's stdin/stdout using --repo-root and --backend
  all. Two mock dry runs on the hand-constructed four-edit plan were byte
  identical (exit 0, four candidates, three queued). This is not the full
  A → B → C integration run. At that pin C prefers the first OK stock
  prediction. On gfx942 that is a projection to zero. For the actual
  simulated GSU/WGM delta, request --backend formocast explicitly.

## Exact row identity (8608a3ec478)

**Verified.** Track A identified duplicate `SolutionIndex` labels. The
actual lookup is positional (`projects/hipblaslt/tensilelite/tensilelite/SolutionLibrary.py:145`).
`O/edit_delta/score.py.in:load_logic,incumbent` now uses that slot and
checks optional UID and ordinal, not a dictionary keyed by a label.
`O/edit_delta/score.py.in:encode,scores` verifies each ID against Track A's
`tensilelite/OptGraph/oracle.py:digest` at 9bcf85fa511. The WGM override
range follows `tensilelite/OptGraph/enumerate.py:enumerate_edits`; bounds
for existing WGM, GSU, XCC, group and prefetch follow
`tensilelite/Common/ValidParameters.py:319,449,821,826,838`. A fixed negative
incumbent WGM is distinct from runtime-auto zero. Partial CU logic is not
silently evaluated as the full device (`O/edit_delta/bindings.cpp:score_edit`).

**CPU observation.** On two hand-constructed GSU 16 → 1 edits for
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_F8NH_HHS_BH_Bias_HAS_SAB_SAV_UserArgs.yaml:7652,7660`,
both bound to slot 53, not the duplicate label at line 7261. Stock projected
both to zero. Formocast predicted +261.8511% for exact ordinal 59 and
rejected ordinal 63 (unsupported, not a tie). No actual gain or loss is
inferred. Release 259/259 masked CTests passed, including duplicate labels,
stale IDs, conflicting ordinals and UIDs. The earlier four-edit mock report
was byte-identical after the change.

## Review fixes and live-plan rehearsal (cb4209010c7)

**Verified.** R183: `O/edit_delta/bindings.cpp:make_config` rejects partial
waves before division. `O/edit_delta/edit_delta.cpp:validate` rejects wave32
on CDNA and a wave count different from `MIWaveGroup[0] × MIWaveGroup[1] ×
LocalSplitU`. Compare `O/include/origami/hardware.hpp:get_wavefront_size`
and `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:1524,1564,1568`.
WaveSplitK is not represented, so the CLI refuses it. R184:
`O/edit_delta/score.py.in:unique_keys,scores` rejects duplicate JSON keys
at every level and checks the source even with no edits. The malformed
cases are in `O/tests/test_edit_delta_cli.py:ScoreContract`. Release 259/259
masked CTests passed. Pre-commit reported no applicable hooks; C++ and
Python formatting and `git diff --check` passed separately.

**Pre-merge CPU rehearsal, not the integration branch.** Used an existing
CPU rocisa module, archived A `9bcf85fa511` (detached source revision),
B `8608a3ec478`, archived C `8339d7a3cb0`. On the two-row BBS YAML above,
`python3 -B -m optgraph run --logic <file> --scorer <build>/origami-score
--dry-run --json` ran the actual planner, both models and mock verifier.
Exit 0; four candidates, three queued, eight OK scores at the same deltas
as the hand plan. Two runs with `PYTHONHASHSEED=17,82` produced identical
report bytes (SHA-256 `79643f943e03743919b61ea21a4b24f89b23378541a4fdfe8d9b5a001c72826a`).

**Coverage, not accuracy.** A's `tensilelite/OptGraph/enumerate.py:enumerate_edits`
emitted 8,711 edits over the 72 files in the same gfx942 Equality directory.
The CLI emitted all 17,422 rows with no errors. Stock returned 5,255 OK
(231/442 removals), all zero deltas. Formocast returned 5,542 OK (251/442
removals), 4,985 nonzero. The rest were unsupported, not predicted ties.
All 3,929 solution descriptors met the new wave invariant, including 265
with local splits. Replaying all 72 plans after R183/R184 gave the exact
same score bytes. First-pass limitations include runtime-auto split,
unrepresented MI, missing stored kernel names and launch refusals. No
device times, empirical accuracy estimates or activation decisions here.

## Integration and descriptor coverage (0d9379520b3)

**Verified.** Merged `c63dcede76c` after the first integration
announcement. `polymorphic-tensile/phase13/CONTRACT.md:Merge log`
records the review of B through `cb4209010c7` and A through `c0443443c4b`.
The bench-path result is **no verdict** for E1b; E1c replaces it
(`CONTRACT.md:What phase 12 established`). This track uses no bench data.

**Mapping.** In `projects/hipblaslt/tensilelite/tensilelite/`, compare
`LibraryIO.py:normalizeLogicProblemType,getRealDataTypeA,getRealDataTypeB`,
`SolutionStructs/Problem.py:1051` and `Contractions.py:1073` with
`O/edit_delta/bindings.cpp:dtype,make_problem` and `O/edit_delta/score.py.in:ACCUMULATION`.
An FP8/BF8 pair is two operands; MAC input A, not the pair enum, drives
the instruction lookup. PartialsBuffer is code 4; this does not enable
Stream-K. A returns a generated name for a missing `KernelNameMin`
(`OptGraph/enumerate.py:enumerate_edits`). Five files omitted it for 400
edits, including the file with duplicate labels (example lines 238–239).
Without that field the adapter requires a matching **stored** UID and
solution name in addition to a hash-checked source, exact ordinal, shape,
slot and starting value. `detail` explicitly disclaims name verification.
An available kernel name still has to match. This is descriptor scoring,
not authority to apply any override.

**CPU replay.** On the same 72 A plans, no previously OK prediction changed.
The extra 400 stock and 390 simulation scores raise coverage to 5,655 and
5,932 OK respectively (311 and 326 of 442 removals). Nonzero: zero stock,
5,250 simulation. Independent runs with merged A on the BBS and duplicate-
label YAMLs returned 8/8 and 246/252 OK; the other six are explicit
simulator refusals. Masked Release 259/259 passed. Of the remaining
unsupported rows, 861 per model request XF32 16×16×8. The gfx942 table
key is 16×16×32 despite its 16×16×8 comment (`O/include/origami/hardware.hpp:501`).
No table changes, guessed latency or substitute instruction here.

**History and defaults.** The pre-push pull with rebase replayed A and
contract commits from the unpublished merge. The resulting fast-forward
did not replace any published history. Per 11:43 steering, retained the
duplicates, merged `85552ad114e` at `7848f6d366c` and checked that the
contract blob matches integration. The three-dot diff contains only B
and B's notes/status. Use direct fast-forward pushes after every merge.
Fresh standalone Release with both switches at their defaults passed
253/253 masked CTests. Neither the installed header, the CLI nor public
edit-delta symbols were present (`O/CMakeLists.txt:ORIGAMI_ENABLE_EDIT_DELTA`).

## Integrated CPU dry run

**December 18, 2026, 11:49 PST.** R193 accepted `7848f6d366c`;
`c5ebfcae325` integrates A, B and C (see `polymorphic-tensile/phase13/CONTRACT.md:Merge log`).
Merged as `932a2b5b108`. Ran the same `optgraph run --logic` command above
with the exact integration revision as the archived planner's detached
source pin. Both hash seeds (17 and 82) yielded exit 0, four candidates,
eight OK scores, three mock previews, zero verifications, zero emitted rows.
The report SHA-256 `a65ed3fd5a609333e5f724cf14b2e2288eec738c5bea7c5a359a1233a27efda6`
matches independent review R196. Scores SHA-256:
`ae94bad706b63d6ef5d551d140554b59a28c6284ba7f08b402ecf1a61c94d68b`.
This checks the preview path in `projects/hipblaslt/utilities/optgraph/__main__.py:verify`,
not the device verifier or an overlay activation.

Other checks at the same B source: Debug static passed 233/233 CTests and
matched the BBS scores; the installed header compiled and both entry points
were exported in the opt-in shared build. Undefined-behavior instrumentation
passed all ten CLI cases and the 17,422-row replay. All HIP processes were
masked. No hardware counter or timing run.

## Secondary descriptor checks (2e982b6d1e6)

**Verified.** `O/edit_delta/score.py.in:parse_logic` also reads the list
layout in `projects/hipblaslt/tensilelite/tensilelite/LibraryIO.py:1112`.
It uses only stored launch fields and file defaults, not a search or a
fresh derivation. The old adapter also accepted a fused all-to-all case
as dense GEMM despite the extra work and key dimensions. Now
`O/edit_delta/score.py.in:incumbent` refuses it (compare
`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Problem.py:isFusedA2A`).

**CPU only.** With hand-constructed, hash-bound edit inputs, slot zero
of `gfx1201/Equality/gfx1201_Cijk_Alik_Bljk_I8II_HAI_SAV_UserArgs.yaml:292`
and `gfx1201/Equality/gfx1201_Cijk_Ailk_Bljk_HHS_BH_Bias_S_AuxH_HA_S_SAV_UserArgs.yaml:308`
gave finite scores from both models for GSU 1 → 2 and WGM 8 → 1. The
same two backend/parameter pairs now all return unsupported on
`gfx950/gfx950/Equality/gfx950_Cijk_Alik_Bljk_BBS_BH_GemmA2A_UserArgs.yaml:29,529`.
Paths here are under `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/`.
These are input-mapping checks, not a claim of legality, timing or Track A
support outside gfx942. Masked Release CTests passed 259/259.

**Scope decision.** No third backend. The optional pressure clocks need
launch assumptions beyond the score contract, e.g. mapping, resident
workers and reduction (`O/include/origami/gemm_extensions.hpp:mechanisms_t`).
The separate `polymorphic-tensile/handoff/origami-mechanisms.md:Recommendation`
keeps stock defaults; an inferred launch would not establish validation.
