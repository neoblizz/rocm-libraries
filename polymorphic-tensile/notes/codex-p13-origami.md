# Phase 13 B: score one incumbent, twice

**Handoff, December 18, 2026.** Use `-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON`
and `<build>/origami-score --repo-root . < edits.json > scores.json`.
For C++ alone use `-DORIGAMI_ENABLE_EDIT_DELTA=ON`. Both switches default
off. See `shared/origami/README.md:Optional incumbent edit scores` for the
build, JSON and API examples. The scorer does not select a kernel, apply an
override, or establish a verified win.

Paths below use `O/` for `shared/origami/`, `T/` for
`projects/hipblaslt/tensilelite/`, `C/` for
`projects/hipblaslt/utilities/optgraph/`, and `L/` for
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/`.

## Model contract and limits (verified in source)

`O/edit_delta/include/origami/edit_delta.hpp:score,backends` exposes a
read-only registry. Copy it to add a pair capability check and a local
endpoint evaluator. `O/edit_delta/edit_delta.cpp:same_incumbent,score`
keeps problem, device and solution fixed. It checks index, occupancy,
workspace, grid policy and non-temporal availability separately because
`O/include/origami/types.hpp:config_t::operator==` omits them. The graph
paths (`O/include/origami/types.hpp:tensile_params_t,config_t`) are:

- `GlobalSplitU → tensile().global_split_u → split grid → K iterations + reduction`.
- `WorkGroupMapping → workgroup_mapping → workgroup order → cache reuse`.

The edge weight is `100 × (edit_us − base_us) / base_us`, negative for
faster. A refused endpoint yields `unsupported` with a reason and null JSON
numbers, not a tie. Backend exceptions other than invalid arguments yield
`error`. Neither code generation nor kernel selection is part of scoring.

**Stock estimation.** Convert cycles to microseconds by dividing by
`1000 × hardware.compute_clock_ghz` (`O/src/origami/gemm.cpp:compute_total_latency`,
`O/src/origami/origami.cpp:compute_perf_gflops`). But the grid path does
not read explicit GSU (`gemm.cpp:606,681,3573`); only gfx1250 with explicit
TensileLite parameters honors fixed WGM (`gemm.cpp:358,381,392`). B-1
(`97627207f3e`, R207) added `O/edit_delta/edit_delta.cpp:analytical_limit`:
**all three CLI profiles abstain for these edits**. This supersedes the
early zero scores. The refusal is about the missing dependency, not the
value of a computed delta. Accuracy: **not applicable**. Phase 12's P1
magnitude result over 42,889 MI300X incumbents is for a different graph
forecaster, not this estimator or a sign gate
(`polymorphic-tensile/phase13/CONTRACT.md:What phase 12 established`).

**Formocast simulation.** `O/src/origami/gemm.cpp:3456,3573,3591,3611`
dispatches `prediction_modes_t::simulation`, forwards both knobs and
returns microseconds directly. No second simulator bridge is needed.
`O/include/origami/simulator/tensilelite/formocast_simulator.hpp:SizeMapping,PredictedPerformance`
defines the pass-through fields. GRVW and GWVW stay at simulator defaults
of one. See `O/include/origami/simulator/tensilelite/formocast.hpp:computeL2CacheHitRate`,
`O/src/simulator/tensilelite/formocast.cpp:511` for remapping, and
`O/src/simulator/tensilelite/formocast_simulator.cpp:predictedPerformance`
for rounds, K loops and overhead. Accuracy: **unmeasured in phase 12**.

**Conservative closure.** Only accumulation methods 2 and 3 are priced for
GSU > 1 (`formocast_simulator.cpp:209,220`). B-3 (`6cd15ff6f78`, R216)
refuses any other split method on either side. A null `_GlobalAccumulation`
does not license guessing a reduction (`T/tensilelite/SolutionStructs/Solution.py:3092,3106,3515`).
For explicit splits `O/edit_delta/score.py.in:check_derived_changes` accepts
no derived change or just a `WorkspaceCheck` split multiplier change. An accumulation
transition or other derived field requires a different descriptor.

**Safety.** `O/edit_delta/edit_delta.cpp:validate,simulation` checks the
instruction table rather than relying on `O/src/origami/hardware.cpp:hardware_t::get_mi_latency`'s
slow fallback. It bounds grid scratch and XCC divisibility before
`O/src/simulator/tensilelite/formocast.cpp:443,451`, rejects partial
devices for simulation (`formocast_simulator.cpp:623`), and filters both
finite refusal sentinels (maximum double and 9999999.9). A malformed
`MIWaveGroup` probe originally stalled in `O/src/origami/gemm.cpp:2577`.
`03e20fb8396` and `cb4209010c7` guard vector and wave bounds, whole waves,
architecture and `wave_num == MIWaveGroup[0] × MIWaveGroup[1] × LocalSplitU`
before model evaluation. Compare `T/tensilelite/SolutionStructs/Solution.py:1524,1564,1568`.

## Descriptor and provenance (verified in source)

- `O/edit_delta/score.py.in:load_logic,incumbent,scores` checks containment,
  YAML digest, architecture, canonical edit ID, legal status, exact shape,
  positional slot and original parameter. See `T/tensilelite/OptGraph/oracle.py:digest`
  and `T/tensilelite/SolutionLibrary.py:145`. Label `SolutionIndex` can be
  duplicated: exact rows at `L/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_F8NH_HHS_BH_Bias_HAS_SAB_SAV_UserArgs.yaml:7652,7660`
  refer to slot 53, not the duplicate label at line 7261. Where a stored
  kernel name is absent, require a stored solution UID, name and exact
  ordinal match, and disclose the limitation. This is not loaded identity.
- `O/edit_delta/score.py.in:parse_logic` accepts dictionary or legacy list
  layouts (`T/tensilelite/LibraryIO.py:1112`). Reject sparse, grouped,
  fused all-to-all and WaveSplitK inputs rather than silently scoring
  dense GEMM. See `T/tensilelite/SolutionStructs/Problem.py:isFusedA2A`.
- `O/edit_delta/bindings.cpp:profile,make_problem,make_config` uses the
  offline profiles in `polymorphic-tensile/graph/origami/constants.json:profiles`.
  Split mixed FP8/BF8 into ordered operands; MI uses MAC input A or XF32.
  See `T/rocisa/rocisa/include/enum.hpp:DataType`, `T/tensilelite/SolutionStructs/Problem.py:419`,
  `T/include/Tensile/PredictionLibrary.hpp:323`, `T/tensilelite/Contractions.py:SizeMapping.FromOriginalState`
  and `T/include/Tensile/UtilsOrigami.hpp:makeOrigamiConfig`.
- `O/edit_delta/bindings.cpp:score_edit` discloses the occupancy floor of
  one and, if loop clocks are zero or missing, uses the same
  `O/src/origami/gemm.cpp:compute_mt_compute_latency` estimate for both
  simulation endpoints. The simulator takes zero literally
  (`formocast_simulator.cpp:566,702`); assembly normally supplies the field
  later (`T/tensilelite/SolutionStructs/Solution.py:2618`,
  `T/tensilelite/create_library/run.py:548`). These are approximations.
- B-4 (`4440d551631`, R219) binds `optgraph.scores/1` to exact input
  bytes and checked YAML by SHA-256. The supplied planner revision is
  syntax-checked, not attested. `O/edit_delta/score.py.in:scores,main`
  also records requested models and separate latency and scorer source
  stamps (`O/CMakeLists.txt:ORIGAMI_SOURCE_HASH`, `O/edit_delta/cli.cmake:_edit_delta_hash`).
  `O/edit_delta/bindings.cpp:hardware_profile` reports the offline device
  and simulator constants separately (e.g. gfx942 reference 2.1 GHz vs
  simulator boost 2200). No measured clocks, paths or wall-clock stamps.

## CPU evidence, December 18, 2026

All tests were CPU-only with `HIP_VISIBLE_DEVICES`, `ROCR_VISIBLE_DEVICES`
and `CUDA_VISIBLE_DEVICES` set to `-1`. Only Origami was built. No GPU
timings, counters, kernel sweep, fitted constants or verification here.

**Fixture medians.** `O/tests/test_edit_delta.cpp:[edit_delta][latency]`
uses BF16 2048×512×1024, 128×128×32 tile, adapted from
`O/tests/test_formocast.cpp:140`. One warm-up, 101 supported pair calls in
Release, excluding JSON and startup. First post-B-1 medians frozen in
`O/edit_delta/edit_delta.cpp:backends`: 0.000811 ms analytical (gfx1250
WGM 4 → 1), 0.012919 ms Formocast (gfx942 GSU 4 → 1). These are CPU costs,
not GPU predictions. Do not compare accuracy from two different fixtures.

**Build checks.** Release shared with CLI 261/261 CTests; Debug static
with CLI and OLC off 235/235. At B-4 all 72 plans below gave byte-identical
outputs across these builds and two hash seeds, with
`sha256:16be37745d7b…` stock stamp and `sha256:e40310944f5a…` edit stamp.
Default-off Release passed 253/253 both before and after, with no new
installed header, command or exported scorer. C++ only (Release, OLC and
Python discovery off) passed 234/234; a standalone consumer linked the
installed API and called both registry and scorer. UBSan passed all 16 B-4 cases in
`O/tests/test_edit_delta_cli.py:ScoreContract` and the full replay below.

**Coverage, not accuracy.** Replayed the 72 `L/aquavanjaram/gfx942/Equality/`
plans emitted by `T/tensilelite/OptGraph/enumerate.py:enumerate_edits` at
`9bcf85fa511`. 8,711 edits, 17,422 score rows, no errors. All stock rows
unsupported. Formocast: 5,735 OK (326 removals, 2,383 additions, 3,026 WGM),
5,053 nonzero, 2,976 unsupported. All OK simulation rows disclosed the
occupancy floor. One limitation: XF32 16×16×8 is absent from the gfx942
table despite its comment (`O/include/origami/hardware.hpp:501`). No
instruction or kernel was substituted.

**B-3 census.** All 3,416 GSU edits changed only the workspace multiplier.
The review's 175 null-accumulation slots across ten files are confirmed.
173 slots contributed 197 exact-row additions. Two had no exact rows:
slots 39 and 43 of `L/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_HF8N_HHS_BH_UserArgs.yaml:5106,5662,8414`.
The 197 additions are now refused, independently of the two PartialsBuffer
rows. The distinction is solution slots versus edits, not a disagreement
about accumulation semantics.

**End-to-end predictions, not timings.** The M1 integration at
`c5ebfcae325` matched independent review R196. After merging `0862701f84d`
at `b243a33cbce` with B-4 on this branch, 81 A/C pytest cases passed,
including `C/tests/real_logic.py`. Two `PYTHONHASHSEED` values (17 and 82)
gave the same report SHA-256 `6e45acf36bde0da855fe823c0d3db1efebe31d009e454e00993612fb78ae146c`
for `python3 -B -m optgraph run --logic <file> --scorer <build>/origami-score --dry-run --json`.
Input: `L/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml:544`, batch 1.

| M × N × K | GSU edit | Formocast | WGM edit | Formocast |
|---|---|---:|---|---:|
| 4096 × 1024 × 16384 | 2 → 1 | +68.6331% | 8 → 1 | +9.9830% |
| 6144 × 1024 × 24576 | 1 → 2 | +26.9448% | 8 → 1 | +10.8513% |

Exit 0; four unsupported stock scores, four unvalidated simulation
predictions, three previews, no verifications or emitted rows
(`C/ranking.py:rank`, `C/__main__.py:verify`). E1b gave no verdict;
E1c replaces it (`polymorphic-tensile/phase13/CONTRACT.md:What phase 12 established`).

## Stable edit IDs (21701486f69, R222)

**Verified.** With `source.edit_id_scheme=logic-row-v1`,
`O/edit_delta/score.py.in:edit_digest,scores` hashes the same six fields as
`T/tensilelite/OptGraph/enumerate.py:_logical_id` at `e9f0d7c6602`: source
logic digest, exact ordinal, solution slot, parameter, old value, new value.
Absent marker means the entire legacy edit except `id`; unknown markers
are errors even on empty plans. A logical ID is not proof. The adapter
still checks the exact incumbent and hashes the **complete input bytes**
into `provenance.input_sha256`. No cache or score reuse by logical ID.

**CPU check.** Ran the BBS planner at `e9f0d7c6602` with and without
synthetic file bindings under each scheme. First stable removal ID
`27a7ad49a04bc99de5d7344765eb90de58cb028b4159a2b702af264386a41e5a`
matches `polymorphic-tensile/notes/codex-p13-tensile.md:A-2` at `9f5a0c346e7`.
The binding changed all four legacy IDs and no stable IDs; both complete
input hashes changed. Four plans, 32 scores, identical model results.
Release 261/261 and static 235/235, byte-identical on all four inputs;
18 CLI tests passed under UBSan. Independent review R227 accepted the
reader. This tests A → B, not C's proof validation. No GPU or claim
about actual code objects.

**Full stable-ID replay.** Regenerated all 72 plans from a clean
`aa287fee75c` checkout with `edit_id_scheme="logic-row-v1"`. All 8,711 IDs
were distinct, each joined to the expected two scores. The input digest
matched every complete request. The status and direction counts above
were unchanged. SHA-256 of the concatenated score documents in sorted
filename order: `a742cb4741a691e96bdb7ead34f1a021124af8f45df0af0ae2492d6dadea797c`.

## Integrated CPU dry run (M3)

`30d00df08cd` on `pt/phase13-product` includes B-4 (`polymorphic-tensile/phase13/CONTRACT.md:Merge log`).
A fresh Release build of that exact Origami tree passed 261/261 masked
CTests. Two real BBS CLI processes in the clean source archive (same
command and seeds above, planner revision `30d00df08cd`) returned identical
report bytes, SHA-256 `53faa06c747ee390fd908bcdbe5d5d7a208ca1a037558576499d7e534162d754`.
Both exited 0 with four unvalidated simulation estimates, four analytical
refusals, three previews and zero verified or emitted rows.

Merged that integration at `aa287fee75c` on the B branch with the dual
reader. All 105 masked A/C tests passed. The two legacy-mode dry runs
matched per revision (`9465b303da2e2f949ab7a40a05ede14b029035169ae01157b9e1c1119fc19707`),
with identical candidate contents and queue order to `30d00df08cd`.
These are preview checks only, independent of the E1c device experiment.

**Integrated dual reader.** At `2593c1b45b4` the product includes the
reviewed B source (`21701486f69`, R227/R230). 261/261 masked CTests and
105 A/C pytest cases passed. The two runs on this clean product revision
produced SHA-256 `b74c81a871e6ba7b92cf3e9d33883b359d1c025efb728f3a5f61af7be52fbc1b`.
All candidates and the queue matched the B-4 run at `30d00df08cd`.

**Cross-track check, not a merge claim.** With `C/__main__.py:score_edits`
and `C/contracts.py:validate_score_context` at `1bd15bf702e`, all four BBS
plans in the ID check above gave byte-identical live and supplied-score
reports, preserving B's provenance. Supplying scores from the other
binding variant in either direction, with identical logical IDs, returned
exit 5 (`scores belong to another plan`). The verifier in steering's
separate E1c experiment is frozen at `a205a691ac7` (D37, S62 in
`polymorphic-tensile/notes/claude-steer-12.md` at `56fa9f74a38`).

**Both readers integrated.** Repeated the two-seed dry run with the
clean product archive at `ed8b45d3883`, both without a marker and with
`--edit-id-scheme logic-row-v1` (`C/__main__.py:plan_edits,score_edits`).
Each pair matched byte for byte. For both schemes the scorer input hash
equaled the complete plan and edit hashes in the report. Each run had four
unvalidated Formocast predictions and three previews, no verification or
emission. The legacy report SHA-256 was
`2e838a6db1d275a16ad43692e3f9a22bafac9688973b7c1e279ac99b2e1461a2`;
the logical-ID report was
`c35122f0420ae55ad4f5fac29c2751f2bae03a05145d5492f58daf2241912455`.
The merged B branch at `aa264bae0a8` passed all 107 A/C tests including
the real-logic handoff. The Origami tree was unchanged from `21701486f69`.

**Scope.** No optional third model. The mechanisms require launch assumptions
beyond the contract, including resident workers and reduction
(`O/include/origami/gemm_extensions.hpp:mechanisms_t`). The recommendation
in `polymorphic-tensile/handoff/origami-mechanisms.md:Recommendation` is
to keep stock defaults.

## Automatic split reader (4539530d2a8, R260)

**Verified in source.** For a `GlobalSplitU` edit on a raw `-1` incumbent,
`O/edit_delta/score.py.in:check_derived_changes,incumbent` requires exactly
`AutoGSU: [-1, from]` and `WorkspaceCheck: [[a,b,from],[a,b,to]]` with
integer evidence and positive, distinct endpoints. The planner owns
`T/src/ContractionSolution.cpp:calculateAutoGSU`; the reader does not
recompute it. It writes `from` into a private solution copy, never into
the shared logic table. `O/edit_delta/bindings.cpp:make_config,score_edit`
then follows the existing `GlobalSplitU → split grid → K loops + reduction`
graph path. No other solution, workspace coefficients or reduction method
change. Stock estimation still abstains. `C/ranking.py:rank` labels the
Formocast time delta **unvalidated**.

**Masked CPU regression.** The new `O/tests/test_edit_delta_cli.py:ScoreContract`
removal and addition cases failed as `unsupported` on the original reader
at `04ea93860a3`. With `4539530d2a8` both matched the equivalent explicit
scores, except for IDs. Inconsistent closures returned two unsupported
rows with null numbers per request. Release 261/261 CTests, 129 A/C pytest
cases and four `C/tests/real_logic.py` cases passed. No assembly or device
changes. Replaying 72 saved Equality plans produced 17,422 byte-identical
score rows, including all prior refusals.

**Explicit M3 comparison.** Repeated the BBS command above at clean
`4539530d2a8`, seeds 13 and 37. Full reports matched within each build.
The new report SHA-256 was
`cbc21e7b03b4f6959daa15ec94a46935c8c03b15b2176b12fb9df9a4fb577bdc`.
The canonical `candidates` array had identical SHA-256
`67192784be37c1876fe08b7c20fe7d12ff2b129b708828985e4e2e49859e3adb`
with either reader. **Cross-build** reports differed only in the required
`scorer_source_hash` and its dependent `inputs.scores` and `proof_sha256`
(`O/edit_delta/cli.cmake:_edit_delta_hash`, `C/__main__.py:score_edits,verify`).
Both reports passed `C/__main__.py:load_report`. No provenance was frozen
to make different source trees appear identical.

**R260 follow-up, masked CPU.** From `d527b172fe9:polymorphic-tensile/sessions/codex-p13-cli/e2-freeze.json:rows`
and `e2_prepare.py:restrict(stock=True)` reconstructed the eight one-key
inputs. Checked the original file, slot, exact row and solution hashes.
Only the exact reference was rebased to slot zero. Each retained its
original `GlobalSplitU: -1`. The old planner at `6e120910c26` reported
eight unresolved splits. On a clean detached snapshot of `d8f0a96013f`
(`T/tensilelite/OptGraph/enumerate.py:_plan,enumerate_edits`), the live
CLI and a separate plan → score → saved-input replay agreed byte for
byte on each key, including seeds 13/37. All eight led with a legal GSU
2 → 1 removal, `AutoGSU: [-1,2]`, `WorkspaceCheck: [[4,0,2],[4,0,1]]`.
The original reader priced none of those requests. The new reader priced
all eight. Each Formocast delta equaled its frozen E2 control exactly;
in lane order, rounded percentages were −3.1475, −8.9596, −14.6145,
−10.9603, −4.5551, −11.8836, −8.8995, −7.0917. All stock estimates
abstained. Concatenated report SHA-256 in lane order:
`85d60598bdf1531e6328579e1accc52d91e1ca9633f84a54de42b1e5c1032d75`.
These are exposed fixture predictions, not timings or held-out evidence.
No verification or delivery occurred.
