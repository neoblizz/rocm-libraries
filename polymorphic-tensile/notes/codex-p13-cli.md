# Phase 13, Track C: verify the incumbent, not a replacement

## Scope and sources (2026-12-18)

This is CPU-only product work under `phase13/CONTRACT.md` (Ownership, Data contracts,
Default ranking policy). No local measurement, new performance claim or retuning.
The prediction for each GSU or WGM edit belongs to the scorer **before** verification.
The structural queue orders work, not kernels. Mock data tests the machinery and is
never evidence of a GPU win.

**Verified in source.** At `pt/codex-sweep12p` revision `ba0e25cf448`, under
`polymorphic-tensile/`, `graph/codex-sweep12p/e1b-freeze.json` (`flags`, `order`,
`precision`, `noise`, `refusals`, `rows[].flags`) and `tools/sweep12p/e1_stage.py:flags`
use the natural incumbent S (no split-K override), then T at the **same index** with
the changed `--splitk`. Both use the C++ API and indexed selection. The timing suffix
is `-j 4 -i 48 --use_gpu_timer`, not a numeric switch value. `tools/sweep12p/e1_time.py:capture`
runs five ST pairs in ten fresh processes with ten-second timeouts and no retries.
`tools/sweep12p/e1_score.py:measure,timing` use the printed per-call microseconds,
`ln(median(T)/median(S))`, and per-arm sample standard deviations of ln(us).
Those SDs were descriptive for E1b. A delivery noise threshold is a product decision,
not a new claim about E1b. No host identifiers belong in verifier records.

**Dispatch boundary.** Below, `L` means
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/`. `L/TuningCacheStore.cpp:formatTuningRow,loadTuningRows`
write and read pairs of CSV headers and values. Shape alone cannot reconstruct the
full key (`L/include/TuningCacheStore.hpp:ProblemOverride`), and a logic-local index
is not itself evidence of the identity of a loaded kernel. `L/rocblaslt_auxiliary.cpp:tuned_entry_identity_matches,problem_override_from_file`
resolve and check names at heuristic time. `L/tensile_host.cpp:makeArgument` sets
or resets internal arguments and checks support, while `projects/hipblaslt/library/include/hipblaslt/hipblaslt-ext.hpp:GemmTuning`
provides `setSplitK` and `setWgm` (zero means no override). At 11:14 steering extended
Track C's scope to the heuristic override path and, if necessary, `makeArgument`.
`L/rocblaslt_auxiliary.cpp:problem_override_from_file_cpp` passes null tuning into
`isSolutionSupported`, and `projects/hipblaslt/library/src/amd_detail/hipblaslt-ext.cpp:GemmInstance::initialize`
without explicit tuning passes null to argument creation. Heuristic validation alone
cannot override the reset at launch. The library should never mutate a shared
solution or select a different one to apply an edit.

## Bench listing and interruption checks (11:19 steering)

**Relayed evidence, not our measurements.** `pt/codex-sweep12p` revision
`ba0e25cf448`, `polymorphic-tensile/notes/codex-sweep12p.md` section
“E1b terminal D32 stop”: 184 complete pairs, 1,840 zero slot exits, 184 scorer
refusals. A whitespace rule rejected all T solution annotations and many joined
kernel lists. Exit 141 interrupted the run; SIGPIPE is a hypothesis only.
**No sign verdict.** Do not rescore that prefix as a new experiment.

**Implementation and CPU evidence.** `L/tensile_host.cpp:getKernelNameFromData,getSolutionNameFromData`
join launch names with semicolons and append custom tuning annotations. In
`projects/hipblaslt/utilities/optgraph/`, `bench.py:parse_timing,solution_identity`
preserve spaces, check a matching terminal annotation, require one index and UID
and match the main kernel or the full ordered symbol witness. `checkpoint.py:checkpoint`
and `bench.py:BenchVerifier.run_pair` persist each completed slot and terminal
refusal. `__main__.py:verify` partitions a queue deterministically across lanes.
Synthetic full listings, pause after three invocations, restart, changed inputs,
no retry on refusal and eight disjoint lanes are covered by `tests/test_bench.py`
and `tests/test_cli.py:test_eight_lanes_partition_without_substitution` (28 CPU
tests passed, including the M1 suite). No GPU work or access to private logs.

## Cache store checkpoint

**Source.** `L/TuningCacheStore.cpp:TuningModeConfig::fromEnvironment,parseOverlay,formatTuningRow`
and `L/UserDrivenTuningParser.cpp:getContractionProblemsFromFile` make overlay
reading an explicit opt-in in managed cache mode. The verifier digest is a record
identifier, not a signature. `L/TuningCacheStore.cpp:ValidatedOverlay::forLaunch`
requires the same key, index and kernel, support for the one edited argument and
enough workspace. `L/tensile_host.cpp:TensileDataGemm2ProblemOverride` returns a
copy; `L/include/rocblaslt_algo_fields.hpp` reserves the remaining flag bits. A
small, private per-instance handoff would avoid mutable process-wide launch state.

**CPU result.** Targeted CMake build of `hipblaslt-tuning-store` plus the parser
object, no GPU or full library. `projects/hipblaslt/utilities/optgraph/README.md`
section “CPU tests” gives the commands. `tests/test_bench.py:test_cli_bench_and_cache`
first exposed a column-order bug when reloading sorted JSON. `overlay.py:cache_bytes`
now writes named columns in fixed order. All 29 Python cases passed and the
standalone `tests/overlay_test.cpp:testStore,testOptIn,testCliRow` accepted the
synthetic verifier row, rejected unsupported combinations and exercised fallback.

## Review gate R178–181, R185–186

**Changes and source.** Under `projects/hipblaslt/utilities/optgraph/`,
`__main__.py:verify,execute` keeps simulated decisions in `previews` only;
`contracts.py:edit_id,validate_edits` uses the complete pre-ID canonical edit as
in `projects/hipblaslt/tensilelite/tensilelite/OptGraph/oracle.py:digest` on
Track A. `overlay.py:context_digest,proof_digest,checked_win` checks the input,
source, score, receipt and launch binding on replay. This guards against accidental
relabeling, not a party fabricating an entire report. `bench.py:check_case,check_key`
links the loaded names and index by UID, validates the compute inputs, normalized
strides, bias, auxiliary type, scale formats and full architecture. See
`L/tensile_host.cpp:roc2TensileComputeInputTypeA,roc2TensileComputeInputTypeB,defaultBiasType,RocblasltContractionProblem2ProblemOverride,getDeviceIdentity`
and `projects/hipblaslt/clients/common/include/testing_matmul.hpp:extMatrixScale`.
`bench.py:BenchVerifier.run_pair` and `checkpoint.py:checkpoint` persist pending
before launch; an unknown outcome is a refusal, never a new attempt. HOLD can
pause before a slot; resume preserves every completed slot. For any separately
authorized E1c check prefer HOLD at pair boundaries and compare signs of the
log ratios, **not** the product noise gate. No E1c run or freeze yet.

**CPU evidence.** 48 pytest cases passed, including synthetic crashes, binary
and manifest changes, local vs installed identity, key/UID errors, mock replay,
per-field report changes and win-only delivery (`tests/test_bench.py`,
`tests/test_cli.py`). `tests/overlay_test.cpp:testCliRow` loaded the resulting
synthetic CSV using the corrected compute-input, auxiliary and scalar formats.
Reviewer R186 relayed a positive format-only check on all 1,840 archived slots
with the prior parser. That is not an accuracy result or a freeze approval.

## E1c operator handoff (S59, CPU reproduction)

**Scope.** Steering alone freezes, runs and independently scores E1c. This is
an exposed sign-reproduction check, not a holdout, a win claim or approval to
deploy. No GPU work by Track C. Use the *same committed files* for build,
preflight and execution. `sessions/codex-p13-cli/e1c.py` is the thin protocol
CLI around the product `optgraph.bench.BenchVerifier.run_pair`; it does not
implement a second timing parser, statistic or delivery path. It cannot emit a
cache. Its fixed-pair profile of `optgraph.bench/1` uses a frozen launch witness
instead of estimating a full delivery key from a shape.

**Offline (no network).** From the repository root, select the actual frozen
40-digit commit as `VERIFIER` and an empty private directory as `WORK`. The
only inputs from `pt/codex-sweep12p` are at `ba0e25cf448`.

```sh
export PYTHONPATH="$PWD/projects/hipblaslt/utilities"
driver=polymorphic-tensile/sessions/codex-p13-cli/e1c.py
src=ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p
git show "$src/e1b-freeze.json" > "$WORK/e1b-freeze.json"
git show "$src/e1-sample.json" > "$WORK/e1-sample.json"
python3 -B "$driver" build --verifier-sha "$VERIFIER" --freeze "$WORK/e1b-freeze.json" \
  --sample "$WORK/e1-sample.json" --output "$WORK/bench.json"
python3 -B "$driver" verify --dry-run --freeze "$WORK/e1b-freeze.json" \
  --bench-input "$WORK/bench.json" > "$WORK/argv.jsonl"
```

`e1c.py:build,commands,load_roster` pin the freeze, reconstruct both commands
with `optgraph/bench.py:bench_argv`, check exact equality, bind each ordinal to
its lane modulo eight and include all ten argv. The pinned sample supplies only
the case, UID, wire, release and image identities absent from E1b's row. The
label source is recorded by digest only. No labels, strata, PCI addresses or
local paths in `bench.json`. Do **not** stage the sample on the measurement
node. Order is `order[]`, not sorted dictionary order. Each dry-run line is one
JSON argv array. VBIOS and the actual library-manifest digest remain null offline;
execution requires a separate, pinned preflight to supply both.

**Untimed preflight on the reserved installation (steering).** Stage `driver`,
the `optgraph` package, `bench.json` and the pinned E1b freeze. Set `PYTHONPATH`,
`driver` and `WORK` to the staged locations. Run in an empty private output
directory with no preloads. `--data-root` defaults to the established pool data
tree. Keep raw metadata outside git.

```sh
pool="$HOME/pt-pool/ptpool.sh"
"$pool" meta > "$WORK/before.json"
"$pool" nogpu python3 -B "$driver" preflight --freeze "$WORK/e1b-freeze.json" \
  --bench-input "$WORK/bench.json" --meta "$WORK/before.json" --output "$WORK/preflight.json"
```

`e1c.py:preflight,inventory,linked,environment` check the frozen three binaries,
actual loader resolution of both library targets, every E1b witness image and
helper, PCI IDs, ROCm, SKU and cap. The inventory hashes every file-backed
startup mapping reported by the loader (`ldd`, excluding the non-file vDSO) and
all `.co`, `.hsaco`, `.so*`, `.dat` and YAML files in the 22 release directories.
This is an untimed loader and on-disk inventory, **not** observation of later
runtime `dlopen` activity. E1b did not pin unrelated system dependencies;
the first inventory pins them for E1c. Record the printed preflight SHA-256
and bench input digest in the external freeze, along with the verifier commit.
Pool paths and environment match `tools/sweep12p/e1_pool.py:EXPECTED,environment,links`
and `tools/eval12/pool.py:BINARIES` at `ba0e25cf448`. The device checks follow
`tools/sweep12p/e1_time.py:inputs` and `orchestration/ptpool.sh:probe`.

**After authorization and all external pool and publication gates only.** For
each physical `LANE` from 0 to 7, with the same frozen `PREFLIGHT_SHA` and
persistent `CHECKPOINT` directory across invocations:

```sh
"$pool" run "$LANE" python3 -B "$driver" verify --lane "$LANE/8" \
  --freeze "$WORK/e1b-freeze.json" --bench-input "$WORK/bench.json" \
  --meta "$WORK/before.json" --preflight "$WORK/preflight.json" \
  --preflight-sha256 "$PREFLIGHT_SHA" --hold-file "$HOME/pt-locks/pool/HOLD" \
  --checkpoint-dir "$CHECKPOINT"
```

`e1c.py:run_lane,record_row` check the inherited lock and recheck the inventory.
`records/000.json` through `records/271.json` are atomic `optgraph.verify/1`
row journals. A pending row is saved before the first slot. A resumed pending
row is a refusal even if interrupted between slots. Completed and refused rows
are never launched again. Never delete, replace or shard a checkpoint tree on
resume. `slots/` holds each attempted slot count and observed timings. HOLD
stops **between rows** (exit 75); exit 4 means at least one terminal refusal,
2 or 5 means input or consistency failure. Use the saved five `pairs_us` for
each successful row, not the decision. A zero sign or any refusal disagrees.
No retries, replacement, sign gate or runtime edits outside the frozen roster.

**11:53 amendment (R197/R199).** Only the fixed-pair driver requests exact
private stdout capture. `projects/hipblaslt/utilities/optgraph/bench.py:capture_slot`
opens `slots/000/0-S.log`, `slots/000/1-T.log`, …, `slots/271/9-T.log` exclusively,
without text conversion or merging stderr. `records/NNN.json` contains `slots[]`
in order, with `slot`, `arm`, `code` (process exit), `sha256` (those exact
bytes) and `us` (parsed sample). Unknown exits or missing samples are null and
cannot pass. The separate `slots/<edit_id>.json` binds the ten samples and
evidence, and `receipt_sha256` hashes that file. `e1c.py:check_logs,record_row`
check the logs on resume, refusing changed bytes. A successful independent
parse cannot override a pending or refused verifier result. Keep raw outputs
private, outside git. `test_e1c.py:test_outer_journal_no_retry_or_midrow_hold`
checks exact CRLF preservation, a nonzero exit, simulated interruption and a
changed log that must not be overwritten. 55 CPU tests passed with the amendment.

**11:55 amendment (C-S1/S3/S7).** In `L/tensile_host.cpp:getSolutionNameFromData`,
the runtime adds a custom-tuning suffix for each nonzero setting different
from natural. `optgraph/bench.py:solution_identity` now **requires** the exact
suffix for every changed GSU or WGM, even if the symbol is unchanged. The
test is `tests/test_bench.py:test_complete_listing_normalizes_suffix_but_not_a_different_symbol`.
`e1c.py:environment,launch_environment,record_row` set the E1b paths and one
OMP thread, reject preloads and audit interposers, and journal these settings
with portable root placeholders. No HOLD is passed into the row; a test creates
HOLD during S and observes all ten calls before the next boundary. Missing or
changed executables are checked before the pending row. Ordinary product
verification can still pause between slots; this is not the frozen protocol.

**CPU evidence.** `sessions/codex-p13-cli/test_e1c.py` checks exact equality of
all 2,720 argv arrays against `e1b-freeze.json`, eight 34-row lanes, synthetic
startup mappings and file drift, HOLD and interruptions before and during a
pair. `projects/hipblaslt/utilities/optgraph/contracts.py:validate_scores` also
checks endpoint deltas and complete edit coverage per active backend (R192;
formula `shared/origami/edit_delta/edit_delta.cpp:150`). 54 tests passed, including
the product suite. Live preflight and measurement remain steering's work.

## R189: protect the delivered setting

**Verified defect and fix.** Before the checksum, a valid-looking GSU could
replace the verified GSU without changing the proof digest. A verifier digest
alone is not a consistency check on a CSV projection. `L/TuningCacheStore.cpp:overlayChecksum,parseOverlay,formatTuningRow,loadTuningRows`
and `projects/hipblaslt/utilities/optgraph/overlay.py:row_checksum,cache_bytes`
now bind **all** normalized columns via a sorted FNV-1a-64 checksum, including
the key, index, names, one override, workspace, medians, provenance and proof
digest. This is a corruption check in the spirit of `L/local_kernel_store.cpp:lineChecksum`,
not authentication. An absent, malformed or inconsistent checksum drops the
edit. `us` must also equal the edited median. `L/UserDrivenTuningParser.cpp:currentBuildStamp`
uses the git tag from `projects/hipblaslt/CMakeLists.txt:rocm_get_git_commit_tag`.
Require both build stamps to match a prefix of the library SHA of at least
seven digits. Device matching uses the current full architecture and CU count
in `L/include/TuningCacheStore.hpp:ProblemOverride::key_tuple`, not a claim of
checking live VBIOS or package power from the application process.

**CPU evidence.** `projects/hipblaslt/utilities/optgraph/tests/overlay_test.cpp:testStore,testCliRow`
passed the stale-GSU-13 reproduction, independent column changes, different or
absent build stamps, round trips and Python handoff. `tests/test_bench.py:test_cli_bench_and_cache`
also refuses mutated rows before writing. No dispatch enabled in this checkpoint.

## First M1 integration replay and scoring corrections

**Verified on CPU.** The integrated planner and scorer at `c5ebfcae325` gave
four candidates on `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml`.
Stock analytical showed four zeros; Formocast responded. These are model
outputs, **not** timings. Under `projects/hipblaslt/utilities/optgraph/`,
`ranking.py:rank` selects no kernel, does not gate or sort by the score, and
labels expected values by backend and as unvalidated. Analytical zeros are
not expected values. An unsupported backend leaves the structural queue intact.
`__main__.py:plan_edits,verify` maps planner exits and exceptions to input
error 2 and binds an installed manifest to the entire canonical plan including
optional inputs. Equivalence is reported, never used to share work. The new
`tests/real_logic.py` ran the real producers with two hash seeds (13 and 37):
byte-identical JSON, three previews, no delivery. Both bad-input cases also
passed. The test command is in `README.md` under CPU tests.

## Product delivery guards (after the E1c pin)

**Policy, not a measured accuracy claim.** E1c uses the pinned verifier
`a205a691ac77e394029e62d8a9ee1f0b69e5e0e5` and the sign of the raw log ratio.
For deployment `projects/hipblaslt/utilities/optgraph/__main__.py:verify`
requires a strictly positive floor. `verify.py:measure` additionally requires
the absolute log change to clear the root sum of squared sample SDs of log
latency. This rejects a median gain with unstable samples, not a formal
confidence test. `overlay.py:checked_win,overlay_rows` recompute this before
emission and bind the policy to the verification. `L/TuningCacheStore.cpp:TuningOverlay::valid`
checks both margins on load. `tests/test_bench.py:test_only_measured_winners_ship`
rejects S=10 and T=[9.8,30,2,9.8,9.8] on CPU; `tests/overlay_test.cpp:testStore`
rejects zero floors and excessive dispersion. These are synthetic tests.

**Multi-lane delivery.** In `projects/hipblaslt/utilities/optgraph/`,
`__main__.py:execute,verify` do not deploy partial workers. `overlay.py:merge_reports,verified_wins,overlay_rows`
requires every lane once with matching scored context, replays each proof,
and applies one global full-key exclusion in queue order. No combined GSU+WGM
edit is inferred. `overlay.py:write_overlay` uses a flushed sibling temporary
file and an exclusive hard link to publish a complete file without replacing
an existing cache. `tests/test_bench.py:test_complete_lane_delivery_and_replay,test_atomic_cache_failure_leaves_no_destination`
exercise two synthetic winning edits to one key on different lanes, an empty
lane, reversed order and merged replay, missing/repeated lanes, changed inputs
and a failed flush. The structural queue's first win survived, not the faster
of two independently measured edits. No device measurement is implied.

## C++ delivery boundary

**Source facts.** `L/rocblaslt_auxiliary.cpp:rocblaslt_algo_get_heuristic_cpp,problem_override_from_file_cpp`
clear the instance's previous approval and pass only a naturally supported
matched incumbent to `L/tensile_host.cpp:setGemmTuningOverlay`. That setter
checks `getSolutionUidFromAlgoIndex` against the delivered unsigned 64-bit
UID (`projects/hipblaslt/utilities/optgraph/bench.py:uid_number` inverts
`projects/hipblaslt/clients/common/include/argument_model.hpp:format_solution_uid`).
It checks host float alpha=1, beta=0 and C=D directly. In particular
`projects/hipblaslt/tensilelite/include/Tensile/ScalarValueTypes.hpp:ScalarValue`
has no distinct Zero member. `L/tensile_host.cpp:isSolutionSupported` on a
private probe checks requested `RocTuningV2` and workspace; report the larger
of the two requirements. See `projects/hipblaslt/library/src/amd_detail/hipblaslt-ext.cpp:GemmInstance::initialize`
for the null/explicit handoff and `projects/hipblaslt/library/include/hipblaslt/hipblaslt-ext.hpp:GemmTuning`
for the public setters. No public ABI change.

**Binding and costs.** `L/include/rocblaslt_algo_fields.hpp:setUid,uid,setSolution`
carry the genuine resolved UID on the approved result. In contrast,
`L/tensile_host.cpp:getSolutionsFromIndex` alone calls `setSolution` without
a UID. `L/TuningCacheStore.cpp:ValidatedOverlay::set,forLaunch` bind one
immutable record to the instance. `L/tensile_host.cpp:makeArgument` requires
null explicit tuning and rechecks the key, profile, both UIDs, kernel, index,
support and workspace. One extra support probe per accepted heuristic, one
private problem copy for an edited solve, no shared solution changes or new
code object. Using a copy matters: `projects/hipblaslt/tensilelite/include/Tensile/ContractionProblem.hpp:ContractionProblemParameters::resetInternalArgs`
clears GSU, **not** WGM. `L/tensile_host.cpp:getSolutionNameFromData` therefore
does not expose this temporary edit: do not use that string as launch proof.

**CPU evidence only.** The three consumer objects compiled. The standalone
`projects/hipblaslt/utilities/optgraph/tests/overlay_test.cpp:testStore,testCliRow`
passed with a high-bit UID round trip, foreign or absent UID, supported and
unsupported GSU/WGM, unset and reset, short workspace, key, profile and kernel
mismatches and a synthetic CLI row. This is not an execution, numerical or
performance verdict. A later GPU integration test must inspect packed arguments
or launch stages on the heuristic path; E1c tests explicit indexed tuning only.

## Producer binding (R219, R222)

**Verified with synthetic CPU inputs.** The consumer follows
`projects/hipblaslt/tensilelite/tensilelite/OptGraph/enumerate.py:_logical_id`
at `e9f0d7c6602` and `shared/origami/edit_delta/score.py.in:scores` at
`4440d551631` plus the logical marker. In `projects/hipblaslt/utilities/optgraph/`,
`contracts.py:edit_id,validate_score_context` reject unknown schemes and
require complete input binding for logical IDs, including requested backends.
`__main__.py:score_edits,load_report` retain scorer provenance and reconstruct
the full plan on replay. `tests/test_cli.py:test_logical_ids_and_score_binding`
and `tests/test_bench.py:test_logical_id_cannot_reuse_proof_after_evidence_change`
hold the logical ID fixed but invalidate stale scores, manifests, reports and
receipts. `0862701f84d` still uses the legacy scheme; its actual integrated
dry run passed. See the integrated replay below for the opt-in producer pair.

## Echoed layout and epilogue (R225, product only)

**Verified on CPU.** `projects/hipblaslt/utilities/optgraph/bench.py:parse_timing,dense_layout,default_bias`
now check each echoed LD, stride, scale, bias presence and type, aux type,
amax and swizzle against the indexed command. The echo columns are from
`projects/hipblaslt/clients/common/include/testing_matmul.hpp:argument_param`;
the bias and aux defaults follow `projects/hipblaslt/clients/common/src/hipblaslt_arguments.cpp:derive_unset_bias_type`
and `projects/hipblaslt/clients/bench/src/client.cpp:1225`. The echoed
physical strides for batch one are **not** the zero cache-key strides; see
`polymorphic-tensile/tools/fixtures/fe3_cell11_gfx942.log:11` for a dense
example. `tests/test_bench.py:test_wrong_echo_rejected_even_with_correct_identity_and_stages,test_transposed_dense_echo_without_bias`
cover independent corruption in 18 fields on both arms and a positive
transposed case. The real integration with `30d00df08cd` also checked B's
scorer input hash, architecture and planner revision. This did not access
the pool or change the frozen D37 verifier. Its preflight's loader inventory
is newly pinned, not evidence of identity to an entire earlier loader set.

## Integrated scorer and cache regressions

**Verified on CPU after merging `2593c1b45b4`.** The actual planner and
rebuilt scorer now both support the stable IDs. The four cases in
`projects/hipblaslt/utilities/optgraph/tests/real_logic.py` passed: planner
default and explicit `logic-row-v1` on the real gfx942 file, plus two bad
inputs. Each valid case required byte-identical outputs across hash seeds and
`emit --dry-run` replay, four candidates, three previews and zero deliveries.
All 43 existing CPU tests in `projects/hipblaslt/clients/tests/src/tuning_store_test.cpp`
passed against the same targeted tuning-store archive, using a private
`de_DE.UTF-8` locale under the build directory for the comma-decimal test.

**Additional CPU regression.** `projects/hipblaslt/utilities/optgraph/tests/test_bench.py:test_damaged_samples_cannot_turn_a_loss_into_a_win`
initially failed on `b6f7ad3d42e`: changing the five stored T samples from
11 to 9 with S=10 did not invalidate the product checkpoint. The input hash
did not cover those samples. `checkpoint.py:save_checkpoint,checkpoint` now
hash and verify the full saved state before resuming. Missing or mismatched
checksums fail closed without executing any more slots. The synthetic test
then passed. This is consistency checking, not adversarial authentication,
and does not change D37's pinned code or results.

## End-to-end handoff

**CPU evidence, `470af8190b9`, including integration `ed8b45d3883`.** Ran
`projects/hipblaslt/utilities/optgraph/README.md`'s staged plan, score,
rank, verify and emit commands on the real gfx942 BBS file above and compared
the saved dry-run verification, dry-run delivery and direct `run --logic`
reports with `cmp`. All three matched within each mode. SHA-256:

- Planner default (then legacy): `a7d45f256c2881ec585da2801859df549122daa8046291b6047b8303682f4848`.
- Explicit `--edit-id-scheme logic-row-v1`: `3d9d64a64b9e3171f7838c404af8ee2af5f657cf523f60057fdb24d4effb6484`.

These are per-revision hashes, not cross-revision golden files: the planner
records its revision in `projects/hipblaslt/tensilelite/tensilelite/OptGraph/enumerate.py:_source`.
With only `--backend origami-analytical`, the same file still queued the GSU
2→1 removal and two WGM 8→1 changes, despite four unavailable forecasts. The
1→2 addition stayed excluded. Mock previews are not verification or evidence
of benefit. The combined planner, product and fixed-roster CPU suite passed
134 tests; four real-input cases ran separately. Pre-commit passed across
all 25 owned files. Review R232 also replayed both modes at integration
`faac5aef2ff`; R231 and R233 accepted the subsequent parser and receipt fixes.

**Supplemental native CPU checks.** With `-O1 -fsanitize=address,undefined`
and no disabled sanitizer checks, the new standalone overlay test and the
Python CSV handoff passed with both GCC and AMD Clang. All 43 existing
`projects/hipblaslt/clients/tests/src/tuning_store_test.cpp` tests passed
under GCC's sanitizers. The extra AMD Clang ASan build of that existing
suite aborted before tests on an alignment/ODR diagnostic for `.str.3`
at `tuning_store_test.cpp:32`. Rebuilding the unmodified store and test from
`e08c461685e` under the same flags reproduced the same pre-test diagnostic.
Cause not established; no suppressions used. Normal AMD Clang tests and all
three targeted consumer object builds succeeded.

## D37 outcome: indexed bench sign reproduction, not a deployment verdict

**Reported measurement by steering, 2026-12-18.** At `f449f43dc71`, see
`polymorphic-tensile/graph/claude-steer-12/e1c-result.json:6625` (`summary`)
and `polymorphic-tensile/notes/claude-steer-12.md:2025` (S63). The frozen
`a205a691ac77e394029e62d8a9ee1f0b69e5e0e5` verifier passed the preregistered
check: **265/272** signs agreed, threshold 255; 130/136 gain signs and
135/136 loss signs, no refusals. This is reproduction on exposed cases,
not held-out forecast accuracy, a speedup estimate, or validation of the
heuristic overlay. Track C did not run GPUs or access private live data.

**Policy unchanged.** S63 reports bimodal timings for two sign flips. Raw
sign is the D37 statistic, not authorization to ship. The product retains
both the positive floor and the observed-dispersion gate in
`projects/hipblaslt/utilities/optgraph/verify.py:measure`, rechecked by
`projects/hipblaslt/utilities/optgraph/overlay.py:checked_win` and
`L/TuningCacheStore.cpp:TuningOverlay::valid`. No rows were deployed here.

**Independent check and correction.** Review R235–236 at
`0a6a25bdc20:polymorphic-tensile/notes/codex-review-13.md:3469` reproduces
the D37 verdict. Its retrospective product-gate calculation corrects the
suggestion that both bimodal cases would be unresolved. With the 1% floor,
case 25 is a loss and case 70 is unresolved. Of the seven disagreements,
six are unresolved and one is a loss; none would be delivered. No threshold
was changed and this retrospective comparison is not a deployment test.

**Final integration.** After merging `04ea93860a3`, `846e54206e9` has
identical product trees (`projects/hipblaslt` and `shared/origami`) to that
integration commit. The coordinated planner default is now `logic-row-v1`
(`polymorphic-tensile/phase13/CONTRACT.md`, 12:30 merge log). The combined
CPU suite passed 136 tests, four real-input cases passed separately, and
the native CLI row handoff and 43 existing tuning-store tests passed again.

## E2: device application, not prediction accuracy (December 18, 2026)

**CPU evidence, before any device access.** Copied the E1c host source
archive tree to private storage. Under `ptpool.sh nogpu`, compared each
file below to `git show e08c461685e:<path>` by SHA-256, required all six
matches, applied just `git diff --binary e08c461685e 04ea93860a3 --
projects/hipblaslt/library`, then repeated the check against the product.
All paths below are relative to `projects/hipblaslt/library/src/amd_detail/rocblaslt/src`.

| File | E1c source = base | After = product |
|---|---|---|
| `TuningCacheStore.cpp` | `1059c1b494f79eec3b0243de9acfaec924214b59f5ad6daaa453ab6154efd9ed` | `28ab07dd8fe3097f4272f35586ebb1393ffecc0302b8372a7447c403951b8b60` |
| `UserDrivenTuningParser.cpp` | `cbeda2cc62c57d55d7d734e292c1866e910aaf164deaa98ed616609d3420316a` | `c637f259c897d41392f5c7e9eb30951e20ec6edadb5352827461833846ae1b8a` |
| `include/TuningCacheStore.hpp` | `a59d47a5bacdfcc86212d2c277199cba14828d1ac6baf39bdaa9d950eda5805a` | `3738f60af0b09f863078b4f7f77da75029848ad8b218a866035f7f9494f07905` |
| `include/UserDrivenTuningParser.hpp` | `3509840628744cb81728cf80e2fc432e2853420acd6c2d2878ea5ddb45c63050` | `5f5eb5f8c2876fa13bd9d4673e76b4018d9128bd81cfbd6cc772f936d8e90a0c` |
| `rocblaslt_auxiliary.cpp` | `25beb43c369921c883766fb14aef59d31ec76a3e5a9e61144d665f989a83120c` | `de3ac822434d4bb80786d05596d632fbafb254183887403cb0f91a467800801e` |
| `tensile_host.cpp` | `b32ced22cf2bf9b7ce9811e9280ca86b7c8849afb7eaab98864a91c8fda2ea3c` | `5e3d30df42e00439a4e035a8cc8de4e2c5c38f6deae8becd4fa8bea01da20d83` |

Fresh Ninja Release configure with the E1c cache's compilers, gfx942,
client on, generator off, private install prefix and private copy of the
same ROCm CMake source. `cmake --build build --target hipblaslt
hipblaslt-bench --parallel 32` passed. Private `evidence/configure.json`
contains the complete argv, `CMakeCache.txt` SHA-256
`f9a0dca6066ff917e01d482c9c062566fe5d0265343dd050365e19ac26576b78`.
Set `PROJECT_VERSION_TWEAK:STRING=04ea93860a35e57605fb60f92697ee9f7d7e639f`
and checked the generated `hipblaslt-version.h` for that full value.
This is the patch identity, not a claim that the entire archive is a Git
checkout. Both cache fields `git_sha` and `git_version` must carry it
(`projects/hipblaslt/CMakeLists.txt:43`, `UserDrivenTuningParser.cpp:currentBuildStamp`,
`TuningCacheStore.cpp:sameOverlayBuild`, `optgraph/overlay.py:overlay_rows`).
No new assembly: test dispatch against E1c's original code objects, not
assembly A/B. Harness database unset; pattern check skipped.

**Steering amendment A1.** Before any E2 launch, restrict the exposed
E1c winners to keys accepted by unmodified `04ea93860a3`'s
`optgraph/bench.py:check_key`. It does not support FNUZ outputs. Use the
public C++ `GemmInstance::initialize` overload without `GemmTuning`
(`library/src/amd_detail/hipblaslt-ext.cpp:959`); the stock client passes
a tuning object even at defaults (`clients/common/include/testing_matmul.hpp:6744`),
which takes priority at `tensile_host.cpp:7865`. The C `hipblasLtMatmul`
path lacks that approval: `rocblaslt_auxiliary.cpp:problem_override_from_file`
does not call `setGemmTuningOverlay`, unlike `rocblaslt_algo_get_heuristic_cpp`.
The selected cases need real launch geometry in addition to identity:
both arms can have the same single symbol. Evidence anchor:
`ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p/e1b-freeze.json`,
`rows[i].witness[arm].stages[].launch`. No device verdict yet.

### A1 eligibility and auto-split specialization [CPU]

`sessions/codex-p13-cli/e2_prepare.py:select,replay,full_key` rechecked
272 E1c receipts and 2,720 raw listings against the pinned commands,
device manifest, identities, ordinals, ordered symbol digests and sample
values. `optgraph/verify.py:measure` at the positive 1% floor finds 113
wins. Of those, `optgraph/bench.py:check_key` rejects 81 FNUZ outputs.
The eight lanes admit 4, 5, 3, 3, 3, 6, 4, 4 wins. Maximizing
`-ln(T/S) - max(-ln(.99), dispersion_log)` within each lane gives unique
zero-based rows **256, 137, 218, 155, 124, 181, 214, 95**. Selection file
SHA-256: `7bbfbb83d72d5ef9fd12130462701055fb48d899807687e9fbeab5df990b9c22`.

**Limitation.** All eight exact rows use automatic GlobalSplitU (GSU),
the number of independent partitions of the reduction dimension. The
stock planner deliberately does not propose a GSU edit from `-1`
(`tensilelite/OptGraph/enumerate.py:_candidates`). On the first restricted
file the unmodified value yielded only a mapping edit. That is not E2's
request. Do not deliver it or use a different incumbent.

`e2_prepare.py:restrict,specialize` retains the source header, solution
and exact size, rebasing only the exact reference to slot zero and
specializing **one input field**: auto → 2. On these single-GEMM keys,
`tiles = ceil(M/MT0) ceil(N/MT1)` and
`max(1, min(304 // tiles, K // (3 DepthU)))` is 2. Require both frozen
dispatches to confirm no later clamp changed it: S and T have global X
`256 × tiles × {2,1}`, local X 256. See `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`
and the E1b witnesses above. The shipped UID, installed index and both
argv must round-trip. In particular the second lane's original YAML slot
is 99, **not** its installed index 1140. The installed kernels, cache,
product source and product outputs receive no such specialization.

`e2_prepare.py:plan` invokes the actual CLI on each input. All eight
rank a legal, runtime-expressible GSU 2 → 1 first. The planner rederives
`WorkspaceCheck` from `[4,0,2]` to `[4,0,1]`. Stock analytical scoring
abstains; the Origami Formocast adapter provides unvalidated costs.
Never use them to choose or replace a row. Separate logic files and
installed libraries require eight complete single-key plans, one per
physical lane, not a splice of partial reports from different plans.

### Stock coverage of the 113 E1c wins [CPU, not an E2 verdict]

**0/113** can follow the stock plan and verify path for the *measured
GSU edit*. This is a coverage count on exposed wins, not a prediction
score. `e2_prepare.py:select` finds 81 unsupported FNUZ outputs (80
removals, one addition). `sessions/codex-p13-cli/e2_coverage.py:examine`
reran `tensilelite/OptGraph/enumerate.py:enumerate_edits` on the 32
admitted exact rows from 15 GridBased files. Each input retains its
original solution byte for byte (`e2_prepare.py:restrict(stock=True)`);
the only reindexing is the reduced exact table's reference. All 31
admitted removals and the one admitted addition have `GlobalSplitU: -1`.
All 32 plans report `calculateAutoGSU` unresolved, with no GSU edit.
Specifically row 21 is the TypeH UID `0uR2vzoQlxfR`, installed index
1127, targeting 2. Including additions in ranking cannot create this
missing request (`enumerate.py:_candidates`). Private `coverage.json`
SHA-256 `9fdfde8b7c6a5bb75985bab165a5e1120bd08f19d67cea6d71f4dfb0c0ac91cc`.
The eight A1 specialized inputs rechecked byte-identical after adding
the stock branch. No specialized YAML goes into a device library.

### Consumer [CPU link check only]

`sessions/codex-p13-cli/e2_apply.cpp:run` uses the public C++
`Gemm::setProblem`, one heuristic result and the no-tuning overload.
After synchronization it reads the initialized names and UID. The
solution suffix reports the original problem, not the transient edited
copy (`tensile_host.cpp:getSolutionNameFromData,makeArgument`); it is
not evidence of which split ran. The executable forwards the three HIP
entry points unchanged and records successful loads, function lookups
and submitted dimensions (`tensilelite/include/Tensile/hip/HipSolutionAdapter.hpp:ModuleApi`,
`tensilelite/src/hip/HipSolutionAdapter.cpp:1452`). `LD_BIND_NOW=1
LD_DEBUG=bindings` with `--link-only` under `ptpool.sh nogpu` confirmed
all three bindings to this executable in **both** loader configurations.
This proves neither dispatch nor overlay application. The harness database
is unset; no assembly or library code changed in this step.

### E2 preregistration A1 · December 18, 2026 · before any device use

**Claim:** apply path on device; the overlay rows come from a planner
input specialized auto → 2 (pinned by digest), because the stock planner
never infers auto GSU (`tensilelite/OptGraph/enumerate.py:_candidates`).
Not an evaluation of stock planning or fresh accuracy. No performance
acceptance threshold on the consumer. **Pass iff at least 6/8 deliver and
(a), (b), (c) hold for every delivery.** No replacement, retry, tuning
search, kernel substitution, changed threshold or retroactive re-selection.
All original, control and positive paths use **only** the installed E1c
libraries for device code. The specialized YAMLs stay on the workstation.

Everything below is pinned by `sessions/codex-p13-cli/e2-freeze.json`
SHA-256 `a3a22754d1d02d1b20562c466b274798e00e8cf560124e0b7eb912d3340183d8`.
The following filenames are relative to this session. `e2_freeze.py:freeze`
binds the exact source bytes, loader sets, commands, per-key inputs, UID,
index, image, stage symbol and dimensions. `build` includes both CMake
cache hashes and the two identical 165-file ROCm CMake inventories.
`libraries.artifacts` includes the patched bench, both DSOs and the single
consumer linked to either host build. `libraries.e1c_manifest_sha256`
binds all 108 original files in 22 families, 21 mapped ELF hashes and three
original binaries (`e1c.py:inventory`). Each selected family is also
listed explicitly. `git_sha` and `git_version` must both be the full
`04ea93860a3` product SHA. The separate FNUZ admission work is **excluded**.

| Lane | E1c index | Installed index | S global X | T global X | Predicted time Δ % |
|---:|---:|---:|---:|---:|---:|
| 0 | 256 | 1017 | 47104 | 23552 | -3.1475 |
| 1 | 137 | 1140 | 73728 | 36864 | -8.9596 |
| 2 | 218 | 918 | 77824 | 38912 | -14.6145 |
| 3 | 155 | 889 | 73728 | 36864 | -10.9603 |
| 4 | 124 | 151 | 52224 | 26112 | -4.5551 |
| 5 | 181 | 857 | 77824 | 38912 | -11.8836 |
| 6 | 214 | 830 | 59392 | 29696 | -8.8995 |
| 7 | 95 | 830 | 53248 | 26624 | -7.0917 |

Predictions: `e2-freeze.json:graph,rows[].predicted_delta_pct`, unvalidated
Origami Formocast time change, **not** a gate or a choice. The only edit
is GSU 2 → 1 with the same UID. Source of the eight ranked plans:
`1a093848b6d:e2_prepare.py:plan` with `--scorer` on the masked workstation;
the original `04ea93860a3` product tree matches that commit. No specialized
logic reaches either library. A single full ranked plan per installed key
and lane, `--limit 1 --lane 0/1`; eight independent physical workers.

**Protocol.** `e2_protocol.py:schedule` specifies every argument and the
entire environment for every call with a portable home root. Its normalized
bytes are pinned per lane (`calls_sha256`), as are all ten bench argvs,
effective manifests, full keys and exact E1c journal digests. No preload
or audit, one OMP thread, one visible GPU, one library search path per
arm. The E1c incumbent data path is common to both hosts. In a new lane
directory run `e2_capture.py verify --verifier bench` (the unchanged
`optgraph.__main__` via `runpy`; a Python return observer copies completed
subprocess text pipes and argv, not a replacement bench). S,T × 5, fresh
processes, 4 warm/48 hot per call. The product's `verify.py:measure`
requires both >1% gain and log margin beyond the measured dispersion.
Then `python3 -B -m optgraph emit --report verify.json --overlay cache.csv`
with report and JSON flags as scheduled. No hand-edited report or cache
is a delivery. Record every loss, unresolved decision or error and reason;
do not run the consumer on undelivered keys.

**Checks.** `e2_run.py:run_lane,inspect_launch` and
`e2_replay.py:verification,check_consumer,verdict` enforce these rules:

1. (b) One synchronized public C++ run per process: original and patched
   with neither setting must agree, including UID, names, workspace,
   dispatch and validated output. Both must be S. The patched host with
   `HIPBLASLT_TUNING_MODE=cache` and the emitted path, **without**
   `HIPBLASLT_TUNING_OVERLAY`, must also be S.
2. (c) Two new negative-control files with opt-in on the patched host:
   `power_cap_w` spelled `750.00` with the original checksum (only the
   spelling changes), then a foreign full base SHA in both stamp fields
   with the **recomputed valid** checksum (`e2_protocol.py:controls`).
   Both must be S. The original cache is left untouched.
3. (a) With that original cache and `HIPBLASLT_TUNING_OVERLAY=1`, require T.
   All checks include the live PCI bus, 304 CU architecture, actual loaded
   DSOs, UID, installed index, names, image, ordered symbol and **every
   dispatch dimension**, not a suffix or time. S and T both have exactly
   one stage and identical symbols. S is runtime GSU 2, T is GSU 1, local
   X 256; global X as above. Validate every output for a simple constant
   witness (FNUZ ones, scale 1, FP32 bias 32, beta 0, expected 2080).
   This is a smoke check, not a general bitwise equivalence claim.
4. (d) Descriptive only after passing controls: five fresh invocations of
   the same opt-in consumer, each with a checked first call, three more
   warmups and 48 event-timed calls. Check all 52 launches. Retain the
   median and sample SD of five per-call values and ratios to that GPU's
   E1c S and T medians privately. Different processes, observation overhead
   and measurement windows preclude a performance claim.

**Execution guard.** On the primary MI300X pool only, run the masked
`e2_run.py audit <digest>` first. Only **after** a written steering relay
of review-13 GATE OK, `python3 -B evidence/bundle/e2_run.py launch <digest>
--steering-relayed-gate-ok` starts one `ptpool.sh run N` worker per GPU.
Require all idle, per-GPU lock, no HOLD and ≥50 GiB free. Check tracked
`ptpool.sh meta` before and after plus SKU, clocks, 750 W cap, PCI IDs,
revision, VBIOS, ROCm and manifest (`e2_run.py:snapshot`). The device
directory is exclusive and never reused. Incomplete or mismatched evidence
cannot establish a pass. Copy privately, replay on CPU using the frozen
bundle and request independent review. No raw logs published.

**Pre-device checks:** masked `audit` matched. Session pytest: 31 passed
including identical-symbol, wrong-geometry negatives. A separate temporary
CPU fixture supplied the 80 archived listings as text instead of running
HIP; all eight CLI/capture/checkpoint/emit/control-byte replays reproduced
the original samples. Its files were discarded. No GPU result yet.

### E2 observations · December 18, 2026 · one attempt, no retries

**Apply path on device; the overlay rows come from a planner input
specialized auto → 2 (pinned by digest), because the stock planner never
infers auto GSU (`enumerate.py:_candidates`).** The seven delivered rows
all passed (a)–(c); one safety refusal occurred before any bench call on
that lane. This meets the numerical rule, but the frozen aggregate replay
**did not issue a verdict**. Keep these statements separate.

After review-13 R257 and the 13:14:37 PST steering relay, ran the exact
preregistered `d527b172fe9` command above on the primary MI300X pool.
All eight locks were free at both snapshots. Same gfx942 SKU, PCI IDs,
revisions, VBIOS, 750 W caps, ROCm 7.2.0, D37 code objects and loader
inventory before and after; clocks recorded. `sessions/codex-p13-cli/e2-observations.json`
pins the private counts and receipts. The private tree hash is identical
on the pool and the workstation (`e2_replay.py:digest_tree`). No further
device use.

* Lane 1, index 137: `orchestration/ptpool.sh:probe` reported unknown
  KFD ownership during `e2_run.py:run_lane`'s guarded idle check. Exit 1
  **before directory creation**, no slot, verification or cache. This is
  not evidence the GPU was busy, only that idleness could not be proven.
  No reassignment. `e2_run.py:launch` recorded postflight and then failed;
  `e2_replay.py:replay` rejects any nonzero worker exit (`incomplete workers`).
  The check, code and evidence are unchanged. Independent review requested.
* The other seven lanes: `e2_replay.py:replay_lane` against the frozen
  bundle, under masked pinned Python 3.10.12, verified every one of the
  70 slot texts, seven receipts, CLI reports and emitted caches, 14 altered
  controls and all 77 consumer invocations. The 42 control/positive and
  35 descriptive invocations witnessed 1,862 successful dispatches. Every
  opt-in applied GSU 1 on the same installed UID; every negative or bare
  control ran auto at GSU 2, including both original and patched no-cache
  processes. All output witnesses passed. Medians, SDs and E1c comparisons
  are retained privately in `delivered-only.json`; no speedup claim.
* Replay portability finding: on the workstation Python 3.12.3, only
  row 256's T `sd_log` differs by one unit in the last place on recomputing
  the seven records (`optgraph/verify.py:measure`). All seven decisions and
  dispersions match, but `overlay.py:checked_win` rejects any inequality.
  Use the frozen interpreter for exact replay. No tolerance introduced.

**Independent closeout.** R258 reproduced the seven deliveries, every
control and the pre-bench refusal; R259 confirmed `a738b42acd2` including
the private descriptive summaries and the aggregate abort. Steering
acknowledged both findings at 13:19 PST. Written predicate met (7/8,
7/7); no unqualified frozen PASS, no retry and no stock planning claim.

## Product follow-up: FNUZ outputs (R250, R256, separate from E2)

**Source check.** Paths below are relative to `projects/hipblaslt`, with
`L = library/src/amd_detail/rocblaslt/src`. `utilities/optgraph/bench.py:check_key`
now admits equal `f8_fnuz_r` or `bf8_fnuz_r` C/D only on gfx942 with
two FNUZ inputs, under the same dense FP32-compute profile. It does not
enable OCP formats. The relevant cache fields have different encodings:

* `L/UserDrivenTuningParser.cpp:tuningDataTypeToString` supplies the type
  names. `L/TuningCacheStore.cpp:formatTuningRow` writes C/D as strings
  but bias, aux and compute inputs as integers from the problem key.
  `L/tensile_host.cpp:RocblasltContractionProblem2ProblemOverride` takes
  `auxType` directly from HIP, and `roc2TensileComputeInputTypeA/B` supply
  rocisa values. Compiled static assertions against ROCm 7.2
  `hip/library_types.h:hipDataType` and `tensilelite/rocisa/rocisa/include/enum.hpp:DataType`
  checked E4M3/E5M2 FNUZ = **1000/1001** vs **11/12**, respectively.
* `clients/common/src/hipblaslt_arguments.cpp:derive_unset_bias_type`,
  `clients/common/include/testing_matmul.hpp:derive_unset_aux_type,extMatrixScale,5739-5784`
  and `L/tensile_host.cpp:290-296,defaultBiasType` agree: aux defaults to D;
  with neither bias nor E the bias type for FNUZ D is FP16 (2), not D.
  With a bias vector the verifier explicitly requests FP32 (0). For the
  supported scalar profile, either scale pointer makes both A/B formats
  scalar (1); neither makes both zero. C/D presence is independent. See
  `L/../include/rocblaslt-types.h:ScalingFormat` and `L/tensile_host.cpp:4241-4263`.

**CPU evidence.** With `HIP_VISIBLE_DEVICES=-1`, `PYTHONPATH` including
`projects/hipblaslt/utilities`, run `python3 -B $session/fnuz_replay.py
$E1C $evidence/inputs/selection.json`. `fnuz_replay.py:main` checks both
frozen inventories, then `e2_prepare.py:replay` checks the exact case,
receipt, slot digests, live listing echoes, UID, ordered stages and parsed
times. All 93 BF8 and 65 F8 output rows, **1,580/1,580** archived slots,
passed. The new key check and regenerated commands matched all 158 cases,
including exactly the previously rejected 81 rule-wins. Ordered digest of
index, journal, key and command hashes:
`1010bef0097a602b80725d3d8c5cb4adcbd1e58a2f1798b3951ecaf0c718cf80`.
Admission alone does not prove planning, delivery or dispatch. Per R256,
80 removals still need auto-GSU support; addition 87 needs the explicit
addition flag (`tensilelite/OptGraph/enumerate.py:_candidates`,
`utilities/optgraph/ranking.py:rank`).

`tests/test_bench.py:test_fnuz_output_key_and_listing` under `utilities/optgraph`
failed all four positive cases at the old precision check. Both formats now
pass with and without scaled bias; wrong codes, echo fields, flags and
out-of-profile formats fail. `tests/overlay_test.cpp:testFnuzOutput` loads
both native cache keys with the same identity, retaining the edit only with
opt-in. Masked results: 164 session + A/C tests, 4 real CLI integration tests,
native overlay including CLI CSV and all 43 existing tuning-store tests passed.
No library C++ change or new device work. The D37 and E2 bundles stay frozen.

## Product follow-up: portable verification arithmetic (13:19 steering)

**Cause and fix.** On this platform the CPython 3.10.12 and 3.10.20
`Lib/statistics.py` files match (SHA-256 `88678d0406c9b3a1acff23d36eb35db88a2c6ca379c3a665226cea8d56c223ca`).
`_ss:697`, `variance:725`, `stdev:816` compute the variance exactly for
float inputs, then round it to float before `math.sqrt`. CPython 3.12.3
(`b9ef01a757de37e9fbf13d32beeb9530c8271582cabec4998226dcb7e0613cd0`)
instead calls `_float_sqrt_of_frac:425` on the rational variance in
`stdev:959`. `projects/hipblaslt/utilities/optgraph/verify.py:_log_stdev`
now specifies the first algorithm explicitly for five binary64 log samples
per arm. It adds no dependency outside the standard library. No threshold,
`math.log`, `math.hypot`, or equality check in `overlay.py:checked_win`
changed. This addresses interpreter variation, not arbitrary differences
between system math libraries. Old reports with other rounding still fail
closed and should be checked in the original environment.

**Regression.** Before the change, synthetic
`tests/test_cli.py:test_log_sd_rounds_variance_before_sqrt` passed on 3.10
and failed on 3.12. Both sample SDs differed by one ULP; their hypotenuse
by two. On the real seven E2 reports only 3.10 could re-emit all seven
exactly; 3.11 and 3.12 rejected 256. Now the same synthetic fixture agrees
on 3.10.12 (isolated masked CPU check), 3.10.20, 3.11.15 and 3.12.3.
`tests/test_bench.py:test_cli_bench_and_cache` also refuses a one-ULP change
even with the report proof recomputed.

**Read-only replay.** With `HIP_VISIBLE_DEVICES=-1` and the product on
`PYTHONPATH`, run `python -B $session/sd_replay.py $E1C $evidence`.
`sd_replay.py:main,rederive` bind D37 journals and the E2 device tree to
the published hashes. On all three local interpreters (3.10.20, 3.11.15,
3.12.3), all stored verification decisions, medians, ratios, SDs and
dispersions agree exactly. D37 did **not** store `dispersion_log`; the
reference is `hypot` of its recorded SDs. All seven `load_report` →
`overlay_rows` → `cache_bytes` outputs match the original files byte for
byte; no replacement for lane 1. The aggregate E2 guard is unchanged.

| Series | Wins / losses / unresolved | SHA-256 of indexed recomputed fields |
|---|---|---|
| D37 (floor 0, sign only) | 131 / 141 / 0 | `8fa355387f9a53d12e6838ef18861b4da458304ec76c2b161377333288c772f0` |
| D37 retrospective (1% and dispersion) | 113 / 130 / 29 | `8fd5ea8e42bb01a3baa1cae443d3ab71a68acd82ac9813f1bd10541048a09ff8` |
| E2 delivered (1% and dispersion) | 7 / 0 / 0 | `4b9604e13d82fcd618f0fcc8dd7e2a25f407fec21f103652cefc8947a60bcff5` |

**Last-bit accounting.** Versus recomputation with *old 3.11/3.12*
`statistics.stdev`, not versus the original 3.10 journals, the new result
changes by exactly one ULP at the following D37 indices. No decision flips.
`sd_replay.py:report_changes` prints each old and new float in hex to
stderr (3.12 diagnostics digest `e0ad1ae8175250ad28905b9e6726fc20534e400ea4cf945d5a179b592c9ce748`).

| Field | +1 ULP | −1 ULP |
|---|---|---|
| S SD | 11 56 113 125 132 152 158 185 189 219 227 232 254 262 | 6 7 22 29 50 71 126 136 147 153 165 177 181 201 206 225 236 249 270 271 |
| T SD | 2 7 15 22 25 36 44 71 75 83 95 105 107 121 122 136 159 165 172 178 203 209 212 222 224 253 261 | 55 56 96 144 152 180 205 219 231 233 234 264 265 |
| Dispersion | 11 15 25 75 105 107 132 158 178 185 189 203 209 212 222 224 227 232 262 | 6 50 126 136 152 165 177 201 205 206 219 236 249 270 271 |

E2 verification: **256 T +1 ULP** (last hex digit 7 → 8), restoring
the recorded value; no dispersion change. The separate A1 *planning*
sidecars were produced on 3.12. Recomputing their D37 inputs changes
181 S by −1 ULP and 95 T by +1 ULP, with **no** difference to the eight
selected dispersions. Subtraction in the margin calculation also changes
four **unselected** margins: 185 −4, 206 +1, 224 −2, 227 −1 ULPs. The
113 winners and eight A1 maxima are identical. No sidecar rewritten.

After integrating `576edb032b6` (B's AutoGSU reader), the masked 3.12
suite passed 165 session + A/C tests, 4 real CLI paths, native cache
handoff and 43 existing tuning-store cases. Product pytest passed 86/86
on both 3.10 and 3.11; the 1,580 FNUZ listing replay digest is unchanged.

R263, R265 and R266 independently confirmed the FNUZ and rounding fixes,
including the cross-version replay and exact cache bytes. After verifying
all 737 pool evidence files against the workstation copy, removed the
session's pool source and build copies only. Both evidence trees remain.

### Stock addition 87 [CPU check, no device inference]

At `298b1136ed6` (`db4c5c93fbe` product), ran `python3 -B -m optgraph run
--logic FILE --scorer SCORER --dry-run --json --overlay NEW` with and
without `--include-additions`, seed 13. No input reduction or modification:
`L/Tensile/Logic/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bjlk_F8NF8NS_BH_BiasSH_HAS_SAB_SCD_SAV_UserArgs.yaml:3671,32278-32279`.
Logic digest `7bb6546ce66a9323781b6bc4532d779b38083396536f6a9f54d41a4084bea0c2`.
One GSU 1 → 2 edit matches D37 row 87's original UID and exact shape.
`bench.py:check_case,bench_argv` accepted its loaded FNUZ key, with all
ten commands equal to the archive. Of 432 candidates, 216 enter the default
queue, excluding this addition. All 432 enter the opt-in queue. Formocast
reports an unvalidated −0.6841% for the addition; stock analytical abstains.
These are **post hoc** scores on exposed inputs. Both runs produced only
mock previews, no verification or cache. Report digests (default, opt-in):
`bb24dcfcb9dbe511b02f721faff18295acbf3c92fc96aceff367660afda14349`,
`fbdcf8ca571e898f96bdcfcb04ff2cafcc25a23104bd40ac53bbd222572243a0`.

### R264: match automatic GSU to the planning profile [CPU]

Track A `d8f0a96013f:projects/hipblaslt/tensilelite/tensilelite/OptGraph/auto_gsu.py:AutoGSU.bind,resolve`
resolves the natural split from a **gfx942, 304 CU** profile. With 141
workgroups, a CU-limited split of 2 can become 1 on a 228-CU device, so
the supposed 2 → 1 comparison can be a no-op. For `AutoGSU` edits only,
`utilities/optgraph/bench.py:check_key` now requires that profile, preserving
architecture feature suffixes. The same check runs before the queue launches
(`__main__.py:verify`, `BenchVerifier.check`) and on emit (`overlay.py:checked_win`).
This is a manifest check: live device validation is still the operator's
responsibility. No change for explicit splits.

`tests/test_bench.py:test_auto_gsu_requires_the_planner_device_profile`
reproduced both erroneous admissions (gfx942/228, gfx950/304) before the
fix, then passed with a gfx942/304 positive and explicit-split controls.
Masked results on the `576edb032b6` integration base: 167 + 4 real CLI,
native CSV test passed; FNUZ and numerical replay digests unchanged.

**After R268 (MERGE OK at `ad48d216745`).** Masked CPU cross-check using
the `d8f0a96013f` planner from an isolated Git archive and
`sessions/codex-p13-tensile/replay_autogsu.py:fixtures,restrict`. For
every E1c case, retain the original solution bytes and one exact row,
rebasing only its reference. `OptGraph.enumerate_edits` matched all
272 natural and target splits from E1b geometry. For each GSU edit,
`bench.py:check_case` with `e2_prepare.py:full_key,launch_identity`
accepted the full 304-CU key; `bench_argv` with the installed index
recreated all 2,720 commands. Changing **only** the CU count to 228
refused 269/269 auto edits (including 112 rule-wins and all eight A1
keys) and retained 3/3 explicit edits (one win). Ordered SHA-256 over
index, UID, edit ID, key digest, argv digest and split class:
`16647625e0755cf40af797fc02d8ea8580cecafbd7961a7432e2e0583a212531`.

R267 and R268 independently checked plan, score, rank and verifier
admission of all **113/113 exposed rule-wins** with the combined
candidates: 111 removals first by default and two additions (21, 87)
requiring opt-in. This supersedes the *coverage* result for the new
code, not the 0/113 at `04ea93860a3` or the scope of E2. No bench or
overlay launch here, no new accuracy or speedup evidence.

## E3 protocol preparation · December 18, 2026 · CPU only

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Integration.** `32a5273a57d` merged in `d511b79811d`. Identical product
trees, 190 masked session + A/C tests, four real CLI tests, native handoff,
43 store tests and 88 C tests on each older interpreter passed. R268 only
binds the declared profile; a live per-lane check is still necessary.

**E2 incident diagnosis.** The private `device/lane-1.log` (SHA-256
`0dbe2eb864abf49b52b01fcc52b4ea0aab4d2c4b139911c6a97dd955e62b24f0`)
has two low-power warnings, `unknown KFD ownership` on line 5 and a
`CalledProcessError` for `sample`. It does **not** contain a PID or raw
ownership line. The other device evidence and launch log contain no
archived `--showpidgpus` output either. `orchestration/ptpool.sh:probe`
holds that stdout in `pids`, then exits with the same message for no
matched groups, a different number of groups and DRM markers, or `Unable`.
`sessions/codex-p13-cli/e2_run.py:pool,run_lane` used only the returned
idle indices and propagated stderr. The failing PID, parse branch and
cause are **not recoverable**. A concurrent process transition is possible,
not proven. No new live probe can recover the old observation.

**Device witness (not run).** `sessions/codex-p13-cli/e3_device.cpp:main`
requires a lane-shaped mask, checks exactly one visible HIP device and
reports its architecture, CU count and PCI bus from `hipGetDeviceProperties`
and `hipDeviceGetPCIBusId`. Compiled with ROCm 7.2 host C++17, warnings
as errors. `--link-only` exited 0 and a masked invocation refused before
the first HIP call. Neither is evidence of a live GPU profile.

**Interface proposal to steering + B.** Reuse D37's `optgraph.bench/1`
fixed witness case fields, including the installed index in the command,
UID, E1c wire/release + main and helper digests, and *both* ordered stage
digest vectors. Add a full key, installed identity and canonical product
edit/source to regenerate the ten commands on CPU. Bind the sample and
scored plan by digest before timing. `index % 8` assigns lanes. A missing
installed binding is not permission to guess it from a logic slot. Keep
the D37 sign journal and its separate product-rule replay distinct. This
is not a preregistration or an assertion that fresh witnesses exist.

### Masked D37 dry run [CPU]

The new `sessions/codex-p13-cli/e3_run.py:run_rows` calls the unchanged
`e1c.py:record_row` and integrated `utilities/optgraph/bench.py:BenchVerifier.run_pair`.
`e3_fixture.py:rebuild,exercise,compare` used the D37 manifest and verifier
`a205a691ac77e394029e62d8a9ee1f0b69e5e0e5` with the archived stdout streams,
not a device. Both HIP and ROCR masked; subprocess creation blocked. The
empty executable stand-in is never executed. Its hash and each lane's **inert**
environment are supplied to reproduce historical binding bytes. Each call
must match the argv, environment, timeout, lane, ordinal and output path.
Only the scratch tree receives writes. This does not test the actual loader.

Python 3.12.3: 272/272 journals and 2,720/2,720 invocations matched. The
compact JSONL argv SHA-256 is `183ad5600a028240c8e10187829fa14a5752798937305ca1334b554950766fdc`.
For each row `e3_replay.py:audit_row` recalculated the timing from the raw
listing, the UID, loaded index, names and ordered stages, the checkpoint
binding and the decision. The sole added receipt field is
`checkpoint_sha256` (`checkpoint.py:save_checkpoint`); the journal links
that new receipt digest and adds `dispersion_log` (`verify.py:measure`).
After validating those additions, **all other fields**, including both
`sd_log` values, match byte for byte under `contracts.py:encode`. SHA-256
of the index-ordered array of matching journal digests:
`cfb981c55562aacfb05bd8f30588b0ab69eae782b9e75bca4076be29216a8472`.
Real E3 must also use its own verifier, inputs, identities, library manifest
and context pins, not D37's historical values.

Masked reproduction: obtain `e1c-preflight.json` from
`f449f43dc71:polymorphic-tensile/graph/claude-steer-12/e1c-preflight.json`
and run `HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1
PYTHONPATH=projects/hipblaslt/utilities python3 -B
polymorphic-tensile/sessions/codex-p13-cli/e3_fixture.py E1C_ARCHIVE
E1B_FREEZE E1C_PREFLIGHT SCRATCH`. Use the private D37 archive read-only.

`test_e3.py:test_frozen_aggregate_counts_prebench_refusal` exercises the
launcher and replay with intercepted calls and a virtual clock. Seven
workers finish, lane 1 has three unknown-ownership results and no bench
calls. Its exit 4 counts as a pre-bench refusal, not an aggregate abort.
A second variant fails a timed slot: it is terminal at that slot, with no
retry. Tampered logs and missing worker status produce invalid evidence,
not verified rows. The synthetic panel has one row per lane; the separate
`test_fixed_400_row_schedule_uses_installed_index` checks all 8 × 50 positions.

The same fixture also passed under Python 3.10.20 and 3.11.15. All three
stdout streams have SHA-256 `b4faa19424e0c2d00f98b8e762976c48b324023f68ea780ef233ccc2077db963`.

### R270 and amendment F7 [CPU]

`82d6a777a24:polymorphic-tensile/orchestration/specs/e3-prereg-final.md:F7`
requires eight inclusive lane costs, not a sum of row spans. In
`sessions/codex-p13-cli/e3_replay.py:audit_lane,aggregate`, subtract the
first idle attempt's monotonic `start_ns` from the terminal status's
`end_ns`, taken inside the lock before writing the status. Include backoff,
device checks, refused or held time, attempts and postflight; exclude lock
wait, stagger and offline CPU work. Sum all eight intervals as integers,
then divide by 1e9 and the timing-rule win count for seconds per win (no
finite value on zero wins). Missing or corrupt evidence invalidates the
cost; it cannot become a zero-cost refusal.

Before the fix `test_e3.py:test_bad_probe_timestamp_rejected` accepted
boolean, float and reversed timestamps; `test_refusal_clock_and_exclusive_lane_cost`
also reproduced the rehashed failed-probe overrun. `e3_guard.py:timestamp,interval,timeline`
now validate all probe order and containment **before** classifying the
refusal. The synthetic three-second rejected lane is charged, not dropped.
All 29 masked cases passed. No live profile or timing claim.

### Sample and F5/F8 [CPU]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Reconstructed the pre-score sample from Track B `1d48cba7d55` using
`sessions/codex-p13-origami/e3_sample.py:load,materialize`. Ran
`e3_check.py:check` on its 400 restrictions in ignored in-repo scratch
(`tensilelite/OptGraph/enumerate.py:_source` rejects out-of-tree logic).
SHA-256 of full sample `0b84e45eb0f9cec084df0064a5f945e1fcf5566bcfb361854b90dc44127f91e4`,
ordered IDs `3d8e3d0e813377eddba5318bcc15d5e7d77439b489c5a7ab904a7524edee51ab`.
400/400 passed, including 23 keys without bias. Each removal has exactly
`AutoGSU` and `WorkspaceCheck`. None of the sample's 400 YAML symbol hashes
equal the corresponding installed symbol hash. Do not launch a raw name.
`sessions/codex-p13-cli/e3_protocol.py:match_sample` checks both pins,
the restricted logic hash, UID, key, split, lane and compiled symbol.

`e3_guard.py:admission,check_admission` require all eight indices from
the tracked `ptpool.sh:gpus` lock and utilization gate plus explicit empty
KFD evidence. HOLD and free space are checked before and after that gate
and at row boundaries. `e3_run.py:run_rows` compares each new row start
against first idle attempt + 2,700 seconds, never interrupting a started
row for the cutoff. `e3_replay.py:audit_lane` checks these boundaries and
`aggregate` separates unattempted, attempted incomplete, verified and
invalid evidence. `test_e3.py:test_cutoff_never_relabels_or_interrupts_an_attempt`
crossed 45 minutes during slot zero in the simulated workers. Six rows
finished, one failed at slot two, nine were never attempted (including
the pre-bench refusal). All eight lane intervals counted. Masked suite
151 passed. This is the F8 amendment at `b505aa932f0`, not an approval
to measure.

### Gated prediction binding and R276 [CPU]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`sessions/codex-p13-cli/e3_plans.py:frozen,removal,load` takes the nine
forecast files at Track B `e9fafa6d05f` (manifest
`08dd957c02e4c838f0d9d2a73d00ceda284ca606069f89274c7bbb89462684bc`)
and also requires the final F8 text at `b505aa932f0` (SHA-256
`d4d7a37f33480ee9e59dda3cd5680c83acc9a2378fbf421c9837273a152d329a`).
Replayed **plans only** from a clean detached `32a5273a57d` snapshot
with the exact relative logic paths in the forecast, Python seed 37.
All 400 full-plan hashes matched and the full ordered array reproduced
`40695a048c53a5d72dbc344b97ac94ca0f0347fc60cf26eedb0cdee40c44a091`.
`e3_protocol.py:bind` also requires exact equality of each removal edit
and source, not just matching logical IDs. No scoring or reordering by C.

`test_e3.py:test_hold_before_idle_retry_metadata_or_device` reproduced
R276. `e3_guard.py:guard_lane,check_halt` records a terminal, timed HOLD
or low-space check and validates the preceding idle/metadata prefix.
`e3_replay.py:audit_lane` charges the first failed ready check itself
if it precedes all probes, else the full interval from the first probe.
The masked four-stop test retains the refusals, no slots and all five
synthetic seconds including backoff. Six targeted R270/R276 tests passed.

### Installed bindings and F4 witness [masked CPU; live split not observed]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`sessions/codex-p13-cli/e3_bind.py:release_folders,bind,bind_one` uses
the same catalog receipts as `tools/sk11/fresh.py:prior,catalog`, through
`tools/eval12/census.py:tables` and `tools/eval10/library.py:RELEASES`.
The first UID/symbol/body join against the catalog yielded 355 single and
45 double matches. In all 45 pairs the main image was identical. Eight
had different loaded indices, so an index without its release is unsafe.
Use GridBased2 rather than the older GridBF release for the 22 duplicates
and the dedicated x4p releases rather than legacy Equality for the other
23. No score, queue or forecast availability is read to choose a release.

Both local reconstructions agree: SHA-256 `ce0f124ab843c38506d52deb2e1ce5d0d2763dfa5f35b5024152a169f852ef96`
over the full ordered installed bindings and release files. All 400 main
ELF symbols and padded and stripped bodies match the frozen sample
(`tools/codex_review_library.py:unbundle,bodies`). The inverse UID map,
lazy prefix, serialized `solutionUid`, index, `libraryLogicIndex`, user GSU
support, automatic split and emitted solution/kernel names are bound.
284 of the loaded indices differ from the source YAML slot. Breakdown:
184 base, 159 x1, 23 x4p (the bias-off keys), 19 x3f and 15 x4t. The
26 private release copies contain 318 files (including 185 `.dat.zlib`),
478 MiB. SHA-256 over release name → file → hash:
`e533b75fcae7908bea522da74e02eacf706de74521b3cc7328f93001bb3b617b`.
`e3_protocol.py:inventory` adds the compressed lazy tables to the D37
inventory. The ordered array of 400 ten-command arrays from `checked_case`
has SHA-256 `969f15848d2a7541754aaa9fc04210a0561b832e5d146e6c1953a6bcfe4e1f43`.

273 GA3 cases expect one stage on both arms. For the other 127 (GA2),
S additionally requires the conversion helper. `e3_bind.py:conversion`
follows `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:generateOutputConversionCall,outputConversionKernelName`
for these profiles only. Each predicted helper occurs exactly once in its
release's LLVM metadata. These are **expected** ordered hashes, not a
claim that the GPU launched those stages.

`e3_geometry.py:invocation,attempt,resolve,inspect` uses the E1 untimed
interposer (`ba0e25cf448:polymorphic-tensile/tools/sweep12p/e1_trace.cpp`,
source `a9eb0b44eadb98a65a7825c43daa4e4b1c2a3459cd7a7df2cc1cff62890d3e9d`)
on two separate `-i 1 -j 2` processes, never the ten timed slots. It exits
before the second main dispatch. S global X divided by T global X on the
same main and local geometry is the observed split. A different integral
split is a resolver discrepancy, not a verified removal. Missing or bad
evidence refuses timing. GA2 S needs the pinned helper in order. The
masked simulation retained a 1 vs 4 discrepancy with no timed slots and
rejected a changed trace. The 35 masked tests passed. No pool access.

### R279–280, admission and launch clock [masked CPU]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`sessions/codex-p13-cli/e3_run.py:run_rows` preserves the completed
untimed S/T witness when `e1c.py:record_row` sees HOLD before slot zero.
`e3_replay.py:audit_lane,unattempted` accepts this only as the last span
of a stopped worker, with no journal, receipt, lock or slot directory.
`test_e3.py:test_hold_after_geometry_never_starts_a_timed_slot` retains
one synthetic second on the stopped lane (four overall); planting a
journal then fails integrity. A missing or extra witness is still invalid.

R280 reproduced: doubling both main X extents passed a ratio-only test.
`e3_geometry.py:resolve` now checks batch one and the absolute T grid
before the quotient. See `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:2282,2415,2464,2486`
for the nonpersistent flat launch. Cross-check: parse `_MT(\d+)x(\d+)x`
from `e2_prepare.py:launch_identity` on each D37 row, multiply the two
ceil-divided dimensions by T's `--splitk` and local X, compare to the
first `witness.T.stages` launch X from the pinned E1b freeze. Matched
258/258 at T=1 and 14/14 at other T splits. The new panel uses installed
macro tiles and workgroups, not a name parser. No new live observations.

The local `rocm-smi:showGpusByPid,printLogSpacer` source emits a heading
`GPUs Indexed by PID` even when there are no processes. The synthetic
heading failed admission before `e3_guard.py:check_admission` excluded
only that exact banner. A PID, conflicting ownership or query failure
still stops admission. `e3_guard.py:after_freeze` requires a zoned clock
and strictly later time after adding the F5 52 s offset. Epoch 1797631342
is `git show -s --format=%ct e9fafa6d05f`. `e3_protocol.py:bind` pins both.
Masked `pytest` on `test_e*.py` and `utilities/optgraph/tests`: 156 passed.

### Reference protocol [CPU, before pool comparison]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`sessions/codex-p13-cli/E3.md` at `6849bb38c3a` gives the exact candidate
`094ce0ee5a7`, freeze, inputs and commands. `e3_reference.py:check_sources,reference_inventory`
matched all 14 verifier source files, 26 releases and 318 staged inputs.
The reference includes D37's **historical** startup loader pins. Python
3.10.20 and 3.12.3 independently serialized identical bench and protocol
documents. `e3_run.py dry-run` wrote 4,000 JSONL argv (8 × 50 × 10),
SHA-256 `f2dcc5f737371a30a7877582e85cb8c2d04b8a867215a13d4f57c63ad7856e6d`.
Absolute T extents from the full keys and installed tiles range 128–38,912.
`e3_protocol.py:load` rejected each single trailing-byte perturbation in
a disposable copy: `installed.json`, last forecast shard, `plans.json`,
both helpers, final preregistration, `ptpool.sh`, `sample.json`, `inputs.json`,
`bench.json`, `protocol.json`. Clean restoration passed. 37/37 masked
session tests passed on 3.10.20. R282–283 confirmed F4, late HOLD, grid
and reference pins. No device authority from these checks.

### Masked pool preflight, 14:31 PST [CPU only]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Steering 14:27:05 authorized staging and a masked loader check, **not**
device execution. Ran under `orchestration/ptpool.sh:nogpu` with Python
3.10.12, `PYTHONPATH` pointing at a private archive of the 14 runtime
sources from `094ce0ee5a7`. The transfer manifest (`stage.sha256`, SHA-256
`9c05d2107d01fbbce0d185f0c73ef28c584a60365636975323ea1f347977d5e1`)
checked 351/351 files both before and after `e3_run.py prepare` and
`dry-run`. Free space went from 127 to 126 GiB. No GPU/KFD access,
lock, HOLD or HIP-linked program execution. No `run/` directory.

`e3_protocol.py:prepare,inventory` and `e1c.py:inventory,linked` reproduced
the three binary hashes, 21 startup `ldd` mappings and all 318 installed
files twice. The private `preflight.json` is the canonical serialization
of `protocol.json:library_manifest`, SHA-256
`8fc65ed29d5d5a035f0135a249485c322ed956efe3217c42f36a73bef1ed9703`.
The pool protocol is `644ed96d75eb07f491a715938720081aa4ee02fe638501b9580a78876e832022`.
The returned inputs, bench, protocol, all 4,000 dry argv and runtime
files compared byte-identical to the independently gated R283 reference.
Private workstation copy `~/pt-data/codex-p13-cli/e3/pool-preflight`;
the installed files are in the sibling `bundle/installed/inputs`.
Final masked `e3_fixture.py` output also unchanged (`b4faa19424e0c2d00f98b8e762976c48b324023f68ea780ef233ccc2077db963`).

### E3 terminal record, 2026-12-18 14:34 PST [observations only]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Review-13 R284 gated only `094ce0ee5a7`, protocol `644ed96d75eb`,
preflight `8fc65ed29d5d`. Steering relayed the one-shot primary MI300X
assignment at 14:33:38. Launched once at 14:34:03 under the exact
`sessions/codex-p13-cli/E3.md` command, with the private Python 3.10.12
runtime and tracked `ptpool.sh` per GPU. The first and last `run/`
timestamps on the pool clock were 22:33:13.983701Z and 22:33:31.891812Z.
The frozen +52 s correction puts admission after the forecast freeze.
The gate saw eight idle indices before and after. `run/lane-*/guard.json`
shows one successful idle probe per lane, 750 W, SKU M3000100, PCI
1002:74a9 revision 00, VBIOS 113-M3000100-102, ROCm 7.2.0 and clocks.
**No live HIP architecture or CU reading was obtained.**

Each `guard.json:device` has exit 1, empty stdout and a dynamic loader
diagnostic for `GLIBCXX_3.4.32`. `readelf -W --dyn-syms e3-device | c++filt`
on the returned bytes identifies `std::ios_base_library_init()` as the
import. The query failed **before main**, not because a GPU reported the
wrong CU count. `e3_protocol.py:bind` hashes the query and interposer,
but `e1c.py:linked` inventories the bench loader only. The workstation
link-only check did not establish target compatibility. Also, `readelf`
shows `capture.so` needs `__isoc23_strtoul@GLIBC_2.38`; its loadability
on the pool was not tested in the run. For a separately preregistered
protocol, compile both helpers against the target runtime and check
version resolution for both on that target before freezing. **No**
retry, new row, binary change or additional device request here.

All eight terminal codes were 4. The 400 refusals were **all unattempted**,
not 400 attempted failures. `run/records` and `run/slots` are empty and
there is no geometry directory. No resolver observation, timing, bitwise
check or emitted row. Total charged time 12,536,829,566 ns. See
`sessions/codex-p13-cli/e3-observations.json:lanes` for each interval.

Read-only local evidence root `~/pt-data/codex-p13-cli/e3/evidence`.
`sha256sum --check --quiet evidence.sha256` matched all 386 files.
With `PYTHONPATH="$PWD/runtime"` there, run `python3 -B runtime/e3_replay.py
bundle 644ed96d75eb07f491a715938720081aa4ee02fe638501b9580a78876e832022
NEW_PRIVATE_REPORT`. Python 3.10.20 and 3.12.3 returned identical
`509fc9dd8819352feba40e33eec943537c1b9ef47a3a0dbb65520b39643ec263`.
Integrity here means the refusals and their costs can be replayed. It is
not a performance verdict. Independent F3 replay requested at `113e45b5fea`.

### F9: attempt 2 infrastructure only [masked CPU]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Review-13 R285 independently reproduced attempt 1 (386 files, eight costs,
400 refusals and no measurements). **No verdict:** zero pairs, no yield,
no finite cost per win and no capture fractions. Charge 12.536829566 s
separately. The idle readings are samples, not continuous utilization
evidence. R286 identified the same missing symbol. Steering authorized
an infrastructure fix at 14:36:20; F9 at `c06508768e0` and R287 allow
one further launch subject to a new gate and written relay, not a retry
of a measured row. The entire first pool tree was renamed `e3-attempt1`
and its 386 digests verified before and after. A new, separate tree
occupies the required `e3` installation path (`e3_protocol.py:inventory`),
with **no** `bundle/run`. The original workstation evidence is unchanged.

On the masked pool, toolchain amdclang++ 22.0.0git, GCC 11.4.0, glibc 2.35,
recompiled only the two helpers with the `sessions/codex-p13-cli/E3.md`
compiler commands. No helper execution, not even `--link-only`.
The source files are identical. `readelf -W -V` now shows at most
`GLIBC_2.34` on both and `GLIBCXX_3.4` / `GLIBCXX_3.4.21` respectively.
Only two entries differ in `stage.sha256` (351 files) and only two fields
differ from protocol `644ed96d75eb`:

- `query_sha256`: `5ac3f34422d1d26b8601a8f055b6f35b659bfe3bd5a608078cd425dc130e62ff`
- `capture_sha256`: `d93c19e74245b5a16770f4273c0fec6734edf1624e961498ed1f78db54047935`

`e3_f9.py:pins` checks that substituting the old hashes reproduces the
**entire** original protocol. The runner remains `094ce0ee5a7` with the
same 14 runtime files, F8 text, `inputs.json`, `bench.json`, installed
bindings, inventory `8fc65ed29d5d`, forecasts, 4,000 argv and analysis.
F9 is bound separately. The new protocol is
`e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a`.

Under `ptpool.sh nogpu`, `PYTHONPATH="$PWD/runtime" /usr/bin/python3 -B
e3_f9.py .` ran `ldd -r` on the HIP query, six host tools/interpreters
and the client in each of the 26 library contexts. The 26 corresponding
preload checks invoke glibc's loader directly with the `ldd -r` settings
(`LD_TRACE_LOADED_OBJECTS=1`, `LD_WARN=yes`, `LD_BIND_NOW=yes`; see
`/usr/bin/ldd:add_env`) and the exact witness preload, **not** the shell
script with the interposer loaded into the shell. This checks the imported
HIP symbols with the client's dependencies, without entering the client.
`e3_f9.py:mappings,check_maps` require successful exit, empty stderr,
mapping lines only and expected file hashes. The helper maps 13 libraries,
each bench 21, each witness those same 21 plus the pinned interposer.
Seven synthetic checks include a missing version, zero-exit unresolved
symbols and a silently missing preload. All passed.

59 full loader outputs, scripts and F9 SHA-256 are bound by the new
preflight `bf7be1402847a56d874b3f7b95b3f286aae419f193d633840a02463a995a5006`.
In the private workstation `~/pt-data/codex-p13-cli/e3/attempt2/pool-preflight`
copy, `sha256sum --quiet --check stage.sha256` and the same Python command
with `--verify` and that digest reproduced the checks offline. No device
or timing evidence is implied.

### Attempt 2 admission, 14:44 PST [operations, not a verdict]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

R288 gated the original verifier `094ce0ee5a7` with the two F9 replacements
and the `9c936dae366` sidecar. Steering relayed at 14:43:39. At 14:44:02
rechecked the signed-off hashes, all 351 staged files and the F9 proof;
then used `ptpool.sh nogpu` for `runtime/e3_run.py launch bundle
e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a
--steering-relayed-gate-ok`, one detached parent, eight `ptpool.sh run N`
children, no replacement. `run/lane-*/guard.json:attempts,device`:
0, 1, 2 and 5 each passed on the first probe and reported live gfx942/304.
3 and 7 each got three ambiguous KFD responses. Lane 4 got an ambiguous
response then an empty idle list; 6 got an empty idle list immediately.
All four refused lanes stopped before a HIP query. None is a substitute
for another lane's keys. The scheduled unit remains the 400-key sample.

Steering's 14:47:28 read-only update established **no outside process**
in the supporting samples. The minute sampler missed the refusal window.
Later snapshots showed short-lived clients, including processes not
attributable to a DRM device, and low nonzero utilization even on
unassigned GPUs. A race with sibling startup or teardown is a hypothesis,
not a diagnosis of those refusals. No probing changes or reruns. The
200 positions on the four admitted lanes are a subset, not a claim of
200 verified pairs. Keep the F2 eligibility minimum and both queue orders.

**R289, steering correction 14:49:05:** rows were allocated to lanes by
an outcome-blind UID hash; missingness from the four refused lanes is not
proven random. CPU cross-check against the frozen `sample.json:rows`,
`forecasts/lane-*.json:rows[].scores.formocast.status` and
`forecasts/manifest.json:orders` at `e9fafa6d05f`, grouping by lane only:

| Lanes | Numeric | Unsupported | FNUZ output | Distinct source files |
| --- | ---: | ---: | ---: | ---: |
| 0, 1, 2, 5 | 195 | 5 | 48 | 68 |
| 3, 4, 6, 7 | 189 | 11 | 35 | 56 |

Thus Q1 can use **at most** 195 pairs. Counting `index % 8` in the
refused set on each frozen prefix gives at least 16/40 and 34/80 missing
for structural order and 17/40 and 35/80 for Formocast. Do not compress
the queues. These bounds require no timing data.

### E3 attempt 2 · December 18, 2026 · terminal measurements and F3

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Measured.** Four lanes (0, 1, 2, 5) finished all 50 keys each on the
primary MI300X machine. `bundle/run/lane-*/guard.json:device,before` and
`status.json:after` record live gfx942:sramecc+:xnack-, 304 CUs, SKU
M3000100, PCI 1002:74a9 rev 00, VBIOS 113-M3000100-102, ROCm 7.2.0,
750 W and clock snapshots. Pool start/stop 22:43:12–23:00:47 UTC;
with the preregistered 52 s correction, 14:44:04–15:01:39 PST. These
readings do not show continuous idleness or clock stability. On 3, 4,
6 and 7 the earlier guard refusals remained terminal: 200 **unattempted**,
not losses. Rows were allocated to lanes by an outcome-blind UID hash;
missingness from the four refused lanes is not proven random.

For the same loaded incumbent, S used automatic GSU and T overrode 1.
The separate S/T witnesses matched the planned `g` for all 200 timed
rows (64 GA2 with the S helper, 136 GA3; 400 untimed exits 76). These
were not traces of the 2,000 timed processes. All ten slots validated
for every attempted key, including six bias-off and 48 FNUZ outputs.
No discrepancy, incomplete row or invalid worker. Exit 4 reflects the
guard refusals, not a clean eight-lane launch. See `e3_geometry.py:resolve`,
`e3_replay.py:audit_row,audit_lane,aggregate` and the per-lane intervals
and hashes in `sessions/codex-p13-cli/e3-attempt2-observations.json`.
Session scripts here and below are under `polymorphic-tensile/sessions/codex-p13-cli/`.

**Offline reproduction.** From `~/pt-data/codex-p13-cli/e3/attempt2/evidence`
on the workstation, using a new report outside the evidence tree:

```bash
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
export PYTHONPATH="$PWD/runtime"
sha256sum --quiet -c evidence.sha256
python3 -B e3_f9.py . --verify bf7be1402847a56d874b3f7b95b3f286aae419f193d633840a02463a995a5006
python3 -B runtime/e3_replay.py bundle e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a NEW_PATH_OUTSIDE_EVIDENCE
```

Use the archived F9 sidecar (`9c936dae366`), not a later file with a
different source hash. All 4,448 digests matched. Python 3.10.20, 3.11.15
and 3.12.3 produced the same replay `50ed05a17eb9`. Review-13 R290
independently reparsed the raw records and matched all medians, log ratios,
dispersions, 1% decisions, intervals and missing positions. C recomputed
Q1–3 from that frozen roster and C's own replay (`b9f60533199`); R295
matched the resulting `b8a7289b4dc` record, including both array digests.
Track B had closed before the run and did not calculate results. Steering
recorded the result at `8dae1399d78` (S76).

**Sole primary, Q1.** Join by frozen index and edit ID. Of 384 numeric
Formocast forecasts, 195 paired with verified rows; 5 verified and 11
unattempted were unsupported. Stock analytical abstained on all 400.
For the 195 pairs, `f = ln(edit_us/base_us)` from the frozen endpoints
and `y = ln(median(T_us)/median(S_us))` from the five pairs per key.
Median of `abs(y-f) - abs(y)` was **−0.3367290182509406**, bootstrap
95% **[−0.5673108294885565, −0.23400367264743682]**. `Random(130304)`,
ascending frozen index, 20,000 paired resamples, order statistics 500
and 19,500. This passes F2 and the frozen test: on these project-disjoint
paired keys, Formocast's absolute error on the log time ratio is smaller
than the zero predictor's in the paired median. No calibration, accuracy
or generalization claim. The later Spearman calculation on this set is
**post hoc**, not a second primary.

**Descriptive only.** Q2 uses `decision` at 1% plus dispersion, not
`sign_decision` (`projects/hipblaslt/utilities/optgraph/verify.py:measure`).
**3/200** timing-rule wins, 189 losses, 8 unresolved. Wilson 95%
[0.005114237793258312, 0.04316572879269027]. F7 charges 3999.481647435 s
over all eight lanes, including refusals, or 1333.160549145 s/win. The
failed first launch cost 12.536829566 s **separately**. No emitted row,
bitwise check, or application speedup follows. Q3 retains the full 400
positions: in the first 40/80, structural captured 1/3 and 2/3 with
16/34 missing, Formocast 2/3 and 2/3 with 17/35 missing. Three wins do
not establish queue superiority. Reproduction: `e3r_analysis.py:summarize`
on the original replay's rows keyed by index, `e3_plans.py:frozen` for
the forecast array, and `e3r_analysis.py:capture` on the original orders
with prefixes `[40, 80]`. No second draw or reranking by observations.

## E3R · December 18, 2026 · separately gated replication

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Design and disclosure.** Steering proposed this **after** R290 was
known. `9b683f1937a:polymorphic-tensile/orchestration/specs/e3r-prereg.md`
(A1, R292–294) binds exactly the 200 never-attempted positions on 3, 4,
6 and 7, on the same GPUs, in the same order. C matched index, lane,
edit ID and absence of a witness against the earlier pinned replay;
R297 independently matched the UIDs. No new forecasts (189 numeric,
11 unsupported). This cannot change E3's primary or replace its refusals.
There is no 400-row confirmatory claim. Pooled Q1 and Q2 are descriptive
only, charging all eight original and four replication lane intervals.

**Controller.** R297 gated `e738a2ba4b8f18879f68664143a810d137cddc54`.
On the masked pool, copied F9 inputs, not its `run/`, to a separate
`~/pt-data/codex-p13-cli/e3r` tree. `e3r.py:prepare,definition,load`
bind A1, the original `e009a331dc50` protocol, the SHA-256 of the earlier
replay, both controller files, lane assignments and a new F9 proof.
`e3_f9.py:collect` accepts a separate installation for the inventory
check: `e3_protocol.py:inventory` still requires the original literal
installation path. Only that read-only installation supplies timed
libraries; the new tree has its own identical helper and preload. No
change to the 14 original runtime files, the installed bindings, product
`32a5273a57d`, the 4,000 dry argv or timed environment. Checked all 351
staged digests, 59 masked relocation contexts, both original trees intact.
The controller and tests passed 177 masked tests on Python 3.12 and
58 protocol tests on 3.10, including concurrent simulated workers.

`e3r_barrier.py:Barrier.arrive,coordinate,wait,check,audit`: each worker
publishes its terminal guard result, not a progress file. It binds the
campaign start (including a nonce), lane, GPU, ordered index/edit/UID
digest and guard bytes. Launches are staggered 2 s. The parent makes an
atomic release only after all four arrivals; an ordinary refusal counts
as an arrival, **not** permission for that lane to time. A stale or
absent record cannot authorize work. The common deadline is 600 s after
admission. Timeout, HOLD and low disk stop work; the row cutoff remains
45 min from the lane's first probe. The wait is charged. `e3r.py:worker`
uses the unchanged `e3_run.py:run_rows` only after release. Offline
`e3r.py:aggregate` checks the cross-lane order before accepting
`e3_replay.py:audit_lane` results. Unassigned lanes must have no rows.

**Operations.** Under `bundle/ptpool.sh nogpu`, `PYTHONPATH="$PWD/runtime"`,
`/usr/bin/python3 -B e3r.py prepare .` produced protocol
`1dd80e0d16522118dd1c1eaa67624037be648c9ff92cc4bbadff503abc7966b8`
and F9 preflight
`7d27b49410811dad89862792045cbaff029f7f0a04b2aeb396140c91938c6bf2`.
Verified on the workstation copy `~/pt-data/codex-p13-cli/e3r/pool-preflight`
with `python3 -B e3r.py verify . PROTOCOL_SHA`. After the 15:16:56 PST
written relay, verified again, then one detached masked parent ran
`/usr/bin/python3 -B e3r.py launch . PROTOCOL_SHA --steering-relayed-gate-ok`
on the primary MI300X machine, `ptpool.sh run` per assigned GPU. No
relaunch. `bundle/run/start.json:time` 23:16:40.210801 UTC pool clock.

**Guard measurements, not a performance result.** Relative to the shared
monotonic `barrier_start_ns`, the last arrival was at 8,177,957,049 ns,
release at 8,187,913,694 ns, and first witness at 8,349,751,091 ns
(`lane-*/arrival.json:end_ns`, `barrier.json:resolved_ns`,
`geometry/*/witness.json:calls[0].start_ns`). Lanes 3, 4 and 7 passed
live gfx942/304. Lane 6's only idle probe returned an empty list, so
`e3_guard.py:idle_status` refused it before the HIP check, with no retry.
Its sample interval [4,395,061,984, 4,907,044,085] ns enclosed lane 4's
HIP helper interval [4,397,285,661, 4,737,200,709] ns
(`lane-6/guard.json:attempts[0]`, `lane-4/guard.json:device`). No witness
or timed client had started. This establishes overlap, **not** a cause.
No external process can be attributed from an empty list. The refusal
leaves at most 142 numeric pairs. The restricted global orders retain
at least 6/11 structural and 6/14 Formocast omissions at 20/40 (R298).

### Offline checks for E3R-A1 [CPU, no replication result]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`e3r_analysis.py:main,analyze` replays both campaigns from the raw
evidence on masked CPU. The earlier replay must match `50ed05a17eb9`.
It requires the replication's indices to be exactly the set with no
earlier timed attempt **and** no observed split. The two primaries never
mix. `summarize,paired` use ascending eligible indices, rederive `f` and
`y` from endpoints and medians, and draw once per paired row, with the
same draw for the median and rank statistic. `predicate` returns no
verdict below 100 pairs. The descriptive pool has no predicate at all.
`capture` restricts the global orders before taking 20/40 prefixes;
missing attempts consume their positions. `ranks,spearman` use twice
the centered midranks, including repeated rows in each resample. An
exact zero is not a sign agreement. Zero-variance replicates are counted
and excluded; `interval` requires 99% defined and uses one-based
`ceil(N/40)` and `ceil(39N/40)` on the defined count, per R294.

R298 reproduced in the offline reporter only: the proportion formula
gave Wilson lower `1.691407006870627e-18` for synthetic 0/150 and upper
`1.0000000000000002` for 150/150. `653e080b9b2:e3r_analysis.py:yield_cost`
uses the algebraically equal count formula, one division by `n + z²` per
endpoint and clamping. This gives exactly 0 and 1 at those boundaries
and preserves the R290 interval to the last digit. No runtime change.
The original attempt-2 replay reproduced all three recorded summaries,
including eligible and difference array hashes. A synthetic test makes
the separate and pooled medians disagree intentionally, checks that only
the separate one has a predicate, that both costs include all lanes, and
that inserting one earlier attempted key fails closed.

Masked regression from repo root, project environment, devices set to
`-1` as in the earlier replay, `PYTHONDONTWRITEBYTECODE=1`:

```bash
session=polymorphic-tensile/sessions/codex-p13-cli
package=projects/hipblaslt/utilities/optgraph
export PYTHONPATH="$PWD/projects/hipblaslt/utilities:$PWD/projects/hipblaslt/tensilelite:$PWD/polymorphic-tensile/tools:${PYTHONPATH:-}"
python3 -B -m pytest -p no:cacheprovider -q "$session"/test_e*.py "$package"/tests/{test_bench,test_cli}.py
uv run --offline --python 3.10 --no-project --with pytest python -B -m pytest -p no:cacheprovider -q "$session"/test_e3*.py
```

185 passed under 3.12.3, 66 passed under 3.10. The second set is a
subset on a second interpreter, not 66 additional unique tests.

### E3R index 31 · F4 refusal [operations]

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

On lane 7, index 31 had **two exit-zero untimed processes but no trace**.
Both diagnostics in `bundle/run/geometry/031/{S,T}.err` have SHA-256
`1fdff88d46af100c8a7ce6f08c845fa02973422478c344c78803a4c643e5c6c8`.
They identify `testing_matmul.hpp:6280` (no solution). In the frozen
client `f117d96005a:projects/hipblaslt/clients/common/include/`,
`testing_matmul.hpp:6261–6280` puts this check on the explicit-index path
**after** selection was attempted. The `heuristicResult` list was empty.
`hipblaslt_test.hpp:CHECK_SOLUTION_FOUND` prints the diagnostic and returns
when its count is zero. That does not identify which constraint failed.
The frozen `e3_geometry.py:resolve` requires the capture exit and trace,
not exit zero. `e3_run.py:run_rows` recorded the refusal without a timed
slot. Planned `g=3`; device split unobserved, **not** a discrepancy or
a loss. No replacement, altered flags, new timing or hypothesis test.

### E3R terminal evidence and offline reproduction

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Pool stop 23:34:03.448634 UTC, December 18, 2026. Start/stop plus the
preregistered 52 s offset gives 15:17:32–15:34:55 PST. Parent exit 4,
postflight valid. The 8/8 idle readings at admission and after terminal
are snapshots. On 3, 4 and 7 the before/after records again gave PCI
1002:74a9 rev 00, SKU M3000100, VBIOS 113-M3000100-102, 750 W and
ROCm 7.2.0, with 16 clock fields each. See `bundle/run/start.json`,
`stop.json` and `lane-*/{guard,status}.json` in the replication archive.

| GPU | Exit | Verified | Refused, all unattempted | First probe to terminal (ns) |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 0 | 50 | 0 | 1039435417817 |
| 4 | 0 | 50 | 0 | 874636079006 |
| 6 | 4 | 0 | 50 | 514952720 |
| 7 | 4 | 49 | 1 | 839716541721 |

Of 150 untimed S/T attempts, 149 had both capture exits 76, matched
the planned split and completed all 10 timed slots. The remaining two
untimed calls are index 31. The verified rows include 46 GA2 (S helper),
103 GA3, 24 FNUZ outputs and 12 bias-off keys. No resolver discrepancy,
partial timed row or invalid worker. 1,490 timed logs. No inference about
the unobserved splits. F3 request `73364155b05`.

Rechecked the three **separate** manifests on both machines: 386 files
in the failed launch, 4,448 in the original measurement and 3,430 in
the replication. For a private CPU replay from the repo root, choose
a fresh output directory and use the archived controller first:

```bash
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
session="$PWD/polymorphic-tensile/sessions/codex-p13-cli"
data="$HOME/pt-data/codex-p13-cli"
prior="$data/e3/attempt2/evidence"
fresh="$data/e3r/evidence"
scratch=$(mktemp -d "$data/e3r/replay.XXXXXXXX")
pin=1dd80e0d16522118dd1c1eaa67624037be648c9ff92cc4bbadff503abc7966b8
for tree in "$prior" "$fresh"; do (cd "$tree" && sha256sum --quiet -c evidence.sha256) || exit 1; done
export PYTHONPATH="$fresh:$fresh/runtime:$session"
python3 -B "$fresh/e3r.py" replay "$fresh" "$pin" --report "$scratch/replay.json"
python3 -B -m e3r_analysis "$prior" "$fresh" "$pin" "$scratch/analysis.json"
sha256sum "$scratch"/*.json
```

Replay `503982e5289b67d924c4e9125972034cd2d8888ab7ed01224953b02552de3aa6`
and analysis `ddc89ed68bb96b6fef796ceba430552b140003043fbd62f58a332ac4fe18419e`
matched byte for byte across Python 3.10.20, 3.11.15 and 3.12.3.

### E3R result · R300 independent F3, 15:37:17 PST

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**The paired comparison replicated; it did not identify a set of edits
to deploy.** Review-13 independently replayed the raw evidence before
comparing with C's analysis. Every reported figure matched, including
the paired-array digests, all four intervals and the 174,786,191 ns
between the last guard event and first witness. The release-to-witness
gap is shorter because the last worker still had to publish its guard
and the parent had to release the barrier. `sessions/codex-p13-cli/e3r-observations.json`
binds the gate, costs, observations and full aggregate analysis.

- **Q1R, sole primary.** The 149 verified removals yielded 141 numeric
  Formocast pairs and 8 unsupported. Stock analytical abstained on all
  149. Median paired difference in absolute log error was
  **−0.4337999255199514**, 95% [−0.6436966341500806, −0.27609958540781043].
  Both the minimum and the strictly negative interval rule hold. On
  these project-disjoint paired keys, Formocast's absolute error on the
  log time ratio is smaller than the zero predictor's in the paired
  median. No claim of accuracy, calibration or generalization.
- **Q2R.** One timing-rule win (index 292) in 149, 145 losses and 3
  unresolved. Wilson 95% [0.0011857126133513272, 0.03703336005034936].
  2754.302991264 summed lane-seconds, hence the same cost per win.
  No bitwise, emission, apply or application-speed result.
- **Q3R.** Both queues captured the one verified win by 20 and by 40.
  Its one-based ranks were 6 structural and 11 Formocast. Missing:
  6 and 11 structural; 6 and 14 Formocast. The denominators retain lane
  6 and index 31 in their original restricted positions. A single win
  does not demonstrate a ranking advantage.
- **Preregistered descriptives.** Median `y` 0.7378780982584585, median
  `f` 0.8386120039814902. Spearman 0.849417138657292, bootstrap 95%
  [0.7904770372937796, 0.8909541273032233]; 20,000 defined resamples.
  All 141 forecast log ratios were positive; 139 observed were positive,
  two negative, no zeros on either side. Thus 139/141 sign agreement
  equals the constant prediction “removal is slower.” It is not evidence
  that Formocast distinguished the beneficial edit.

**Pooled, descriptive only.** This replication was proposed after R290.
It neither replaces the original refusals nor changes the original
result. Missingness is not proven random. Across both measurements,
336 eligible pairs gave −0.3907568424065562 [−0.5350643126366407,
−0.2899860571031385]. Of 349 verified removals, 4 were timing wins,
334 losses and 11 unresolved, Wilson [0.004465861339761074,
0.029094420550785358]. Cost over 8 + 4 intervals was 6753.784638699 s
or 1688.44615967475 s/win. The failed launch's 12.536829566 s remains
separate. **No pooled verdict.**

## E4-A1 · December 18, 2026 · pre-device checks

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

All four are now **exposed** and were selected on the outcome. E4 is a
stock delivery test, not a new accuracy, efficacy or speedup experiment.
See `468f33e1c78:polymorphic-tensile/orchestration/specs/e4-prereg.md`
and `sessions/codex-p13-cli/E4.md` for the A1 rules, digests, scope,
ordered commands and offline replay. R309 approved the design only.
Candidate `3f4104bd138`, requested at `05d9e5e0ede`.

**Graph operation and pins.** The original automatic split stays `-1` in
the solution. The planner resolves `g` on the declared gfx942/304 profile,
removes excess splits (`g → 1`) and propagates `WorkspaceCheck` on that
same incumbent. This is not E2's specialized input. See
`tensilelite/OptGraph/enumerate.py:_candidates` and
`sessions/codex-p13-cli/e3_protocol.py:checked_case,match_sample`.
The one-exact-key restriction rebases the exact reference only; I used
`sessions/codex-p13-origami/e3_sample.py:restrictions` and checked every
binding against the sample before writing each ignored input. No saved
plan or score is passed to `run`.

**Measured on masked CPU.** All four fresh full plan and full score
hashes, and all four first edit IDs, equal the original `e3_plans.py:frozen`
records, including the unsupported forecast at 21. `proof/INDEX/logs`
contains the actual plan, score and pre-verification rank. Previews with
and without the parent observer matched byte for byte. Columns below
are SHA-256 prefixes, not a new selection rule. The absolute X counts
are **expected**, calculated from `e3_geometry.py:resolve` (256 threads,
one batch, flat dispatch), not observations of new launches.

| Index | ID | Plan | Scores | Expected S/T global X |
|---:|---|---|---|---:|
| 21 | `f54c142694ec` | `38b6d269d688` | `04263692a4d2` | 55296 / 18432 |
| 184 | `977b5082dfd5` | `8f1c68f5c576` | `07df3d1aee11` | 1536 / 768 |
| 234 | `b5a354502fad` | `1685dcd6eb0c` | `fb3a69cb4fbe` | 65536 / 32768 |
| 292 | `fb471a6d5af0` | `668b7a7c9d16` | `5eb8953d2012` | 73728 / 36864 |

**CPU build on the primary MI300X pool.** Used `ptpool.sh nogpu` and
checked free space (125 GiB initially, 124 GiB after builds). Used the
same host source, ROCm CMake source, options and six SHA-256 pre/post
comparisons as E2, in a fresh `e4` directory. The original cache SHA-256
is `64c47933d63b86e079cd49124be9f8b243d1f059e4e44ec2b923c65571a2af5c`.
The library diff against `e08c461685e` is identical for `04ea93860a3`
and `32a5273a57d`. Used the full latter stamp, confirmed in the generated
version header. `cmake --build build --target hipblaslt hipblaslt-bench
--parallel 40` passed. This is a stamped host patch on the E1c archive,
not a new device library. `e4_freeze.py:source_pins,inventory` binds
52 files across three read-only original releases. The assembly A/B
flow does not apply. Cross-checked six patched files against Git and
eight build artifacts against the proof. Private copy under
`~/pt-data/codex-p13-cli/e4/provenance` on the workstation.

For the planner/scorer I used a clean detached sparse snapshot of
`32a5273a57d`. All 1,030 Python and logic file digests match the local
snapshot. With Ninja, Release, ROCm's `amdclang++`, Python 3.10.12,
`-DORIGAMI_ENABLE_NN=OFF -DORIGAMI_BUILD_TESTING=OFF`, configured the
standalone `projects/hipblaslt/tensilelite/rocisa` with the pool's
nanobind CMake path and `-DBUILD_SHARED_LIBS=OFF`. Built `_rocisa` at
`-j 40`. For `shared/origami` used `-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON`.
`edit_delta/cli.cmake` configures `origami-score` as a Python script;
the build target is `_origami_edit_delta`, **not** `origami-score`.
The first shared adapter linked the HIP runtime. It was not executed.
Built the selected adapter at `-j 18` with
`-DORIGAMI_BUILD_SHARED_LIBS=OFF`, function/data sections and linker
`--as-needed,--gc-sections`. Neither selected extension requires a HIP
runtime. `e4_freeze.py:load_checks,masked` checked all 30 loader contexts
and all four previews. No product or previously gated tool was edited.

**Verification.** From the repo root on the workstation with the same
masked environment as E3R, `python3 -B -m pytest -p no:cacheprovider -q
"$session"/test_e*.py "$package"/tests` passed 209 tests under 3.12.3.
`uv run --offline --python 3.10 --no-project --with pytest python -B -m
pytest -p no:cacheprovider -q "$session"/test_e{3*,4}.py` passed 90.
`test_e4.py:stock` exercises the real CLI on a synthetic fixture with
scripted pipes, not a GPU. `test_replay_and_no_retry` exercises ordered
replay, HOLD, foreign ownership, no witness, cutoff and failed opt-in.
No inference from those simulations about delivery on the panel.

### E4-A1 result · December 18, 2026 · R317 exact reconciliation

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**D1 PASS for these four exposed, outcome-selected keys only.** On the
same incumbent, the stock CLI planned, scored, ranked, verified and
emitted the automatic-split removal on all four keys. The public C++
consumer applied GSU 1 on all four opt-ins. All 20 fallback controls kept
the natural split. This is a delivery-path result, **not** new evidence
of predictive accuracy, efficacy, application performance or speedup.

**Correction before launch.** R313 found a hidden CLI-parent environment
change in `3f4104bd138`. The pool's joblib 1.5.2 `__init__.py:163` sets
`KMP_INIT_AT_FORK=FALSE` if absent. Four masked stock `--logic` rehearsals
using `/usr/bin/false` instead of bench reproduced that single extra
variable. The only runtime change in `f55ffe43bb4` pins it explicitly in
`e4_protocol.py:schedule`. Four further masked rehearsals matched all
19 environment fields, returned the expected verifier errors with no
cache, and passed `e4_check.py:verification`. Omitting the key from the
expected environment alone rejected all four. No relaxed comparison,
no product change. The 209 and 90 masked tests passed again. All 30
loader targets and mappings, all four plans, scores and dry previews and
the three installed releases matched the first candidate. **Only the
second candidate ran on the device.**

**One authorized launch.** R315, then the written relay at 16:11:57 PST.
`sessions/codex-p13-cli/E4.md` gives the exact dispatch command and
protocol. `LANE=0` in both places; primary MI300X pool, one lock and one
worker. Start 16:12:12 PST, end 16:13:55 PST; pool clock about 53 s
behind. `run/journal.json` records one all-eight admission, 14 KFD-only
samples (snapshots, not continuous evidence), and before/after metadata:
gfx942, 304 CUs, PCI 1002:74a9 rev 00, SKU M3000100, VBIOS 113-M3000100-102,
750 W, ROCm 7.2.0, 16 clock fields each. F7 from first sample through
terminal: **100,945,314,477 ns**. Exit 0. No refusal, replacement or retry.

**D2 and D3, descriptive.** Each row had ten fresh bench slots and a
single correct record and disk row. The planner's `g` matched both the
prior witness and the new S/T geometry. Each applied grid matched its
fresh T grid, and each of the five controls matched S over every launch
dimension, on the original UID and module. S/T columns are per-call
medians in **microseconds**. The prior medians are from the two separate
sealed F3 replays; no prior witness or timing was used by the live path.

| Index | Prior | Prior S / T (µs) | E4 S / T (µs) | g | Verified / emitted | Opt-in | Natural controls |
|---:|---|---:|---:|---:|---|---|---:|
| 21 | E3 | 5.63035 / 5.0891 | 6.134 / 5.15008 | 3 | win / 1 | T | 5/5 |
| 184 | E3 | 7.89056 / 7.23154 | 7.79869 / 7.42281 | 2 | win / 1 | T | 5/5 |
| 234 | E3 | 8.22127 / 6.00371 | 8.12773 / 6.00288 | 2 | win / 1 | T | 5/5 |
| 292 | E3R | 232.945 / 230.111 | 230.621 / 226.578 | 2 | win / 1 | T | 5/5 |

**R318 · unusually large first-call times, not steady state.** The five
separate opt-in processes per key in (d) had no interposer. The medians
were **92464.6224976 µs** (21), **652315.185547 µs** (184),
**52481.1248779 µs** (234) and **504919.250488 µs** (292). These are
microseconds, not nanoseconds. `e4_apply.cpp:run` records events around
the **first** GEMM, with no warm-up. The verifier instead uses four
warm-ups and 48 iterations (`optgraph/bench.py:TIMING`). These windows
are not comparable. The data do not isolate a cause or overlay overhead.
Checking all elements of a constant-input result is a smoke check, not
a bitwise guarantee.

**Reconciliation.** The read-only workstation archive is
`~/pt-data/codex-p13-cli/e4/evidence`. `evidence.sha256` covers 356 files
and matched both machines. R317 independently replayed the raw evidence.
I matched the exact lane interval, counts, 8 witnesses, 24 control results,
all prior and current S/T medians and all four R318 medians. The journal,
terminal and evidence hashes are in `sessions/codex-p13-cli/e4-observations.json`.
Replaying on Python 3.10.20, 3.11.15 and 3.12.3 produced identical bytes,
SHA-256 `2f7266537323455e93778fade039f271121f77fef35445273735f00b36b8b69f`.
The private `../comparison.json` joins the prior replay rows by edit ID
and index and keeps the three timing windows distinct.

## E5 · separate exposed GA2 / FNUZ delivery check (December 18, 2026)

**Selection bound, R322 / `0b40ad065cd`:** exposed keys. Phase 12's E1c timed all 80, and E2's reclassification of those timings (1% floor plus dispersion) calls each a win. E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.

**Selection.** Here a win is a reclassification of E1c timings at 1% plus
dispersion, **not** its original zero-floor sign. Steering fixed the seed
before computing the order. The R321 wording correction in preregistration
`d2bc92cfd1d:polymorphic-tensile/orchestration/specs/e5-prereg.md` refers
to original E1c indices 0–271, not ordinals among the 113 wins. From the
repo root, under all three GPU masks at `-1`, with the product utilities on
`PYTHONPATH`, `python3 -B $session/e5_inputs.py E1C E2_SELECTION STAGE`
replayed all 2,720 slots and matched the pinned journals. Here and below
`$session` means `polymorphic-tensile/sessions/codex-p13-cli`. R322 and C
agree: 113 wins, 130 losses, 29 unresolved. Of 81 FNUZ wins, 87 alone is
an addition. `e5_protocol.py:draw` hashes ASCII `E5:13005:<decimal index>`
on the 80 removals, selecting 252, 138, 141, 146 in that order. No margin
filter and no substitutions. `e5_inputs.py:restrict` keeps those exact
incumbents' solution blocks intact; the only exact-row pointer is rebound
to local slot zero. No split specialization. `e5_assemble.py:main` checks
all four masked `logic-row-v1` plans; the rank-1 edit on each is the same
incumbent's automatic GSU 2→1 removal. IDs match R324, recorded in `E5.md`.

**Identity finding.** A symbol alone would not identify row 146. Its
TypeBBF installed lazy table has three indices with one main symbol:
3216, 3218 and 3219 (original slots 892, 894, 895). Only 3216 has the
required UID and solution name. R326 and steering retained the pick.
`e5_protocol.py:table_entry,binding` checks each table, the unique
index/UID join, the slot, names and complete alias set. For all four,
`e5_init.cpp:GemmInstance::initialize` forwards the bench's tuned call
and records actual algorithm index, UID and return status in the untimed
witness only. It links with the unchanged E1 capture, separately from
the consumer preload. `e5_protocol.py:witness` additionally checks the
PostGSU helper's symbol, module, order and absolute grid. See `E5.md` for
the eight-component checks, header references, and control and replay
contracts. The unit-scale, one-term FNUZ result is a smoke check, not a
test of non-unit scale math or bitwise correctness in general.

**CPU pins and reproducibility.** Same pool and host procedure as E4,
separate private `e5` root, `ptpool.sh nogpu` and all three masks. Built
`hipblaslt hipblaslt-bench` with `--parallel 40` after six pre/post library
hash checks, explicit `32a5273a57d` stamp. No product change. The private
29-file provenance manifest SHA-256 is
`c7a8b2d1452cecb5f697abe914e5ca7e6fd18b2f3f935e2c0f33ecfc198f44a6`.
The sparse snapshot initially reported an unavailable blob outside the
checkout (`.dvc/.gitignore`). Final `git status --porcelain` stdout and
stderr were empty. Independently compared all 1,026 stock Python files
in the verifier and planner to the Git blobs at `32a5273a57d` and preflight
SHA-256 values; all matched. Compiled `e5_apply.cpp` and the separate
witness with `amdclang++ -O2 -std=c++17 -Wall -Wextra -Werror`. The
header-only CPU `e5_encoding.cpp` (no HIP runtime linkage) round-tripped
1 and 2, raw bytes 40/48 (E4M3 FNUZ) and 40/44 (E5M2 FNUZ), in hex.

`python3 -B runtime/e5_freeze.py prepare` pinned four dry previews and
four full masked handoffs to `/usr/bin/false`, 31 F9 loader contexts,
three 12-file inventories, 32 lane-specific schedules and manifests,
154 files. C rechecked the four stub receipts offline. Under the masks
`python3 -B -m pytest -q -p no:cacheprovider "$session"/test_*.py
"$package/tests"` passed 245 tests (3.12.3), including 36 new E5 tests.
On 3.10.20, the 126 E3/E3R/E4/E5 tests passed with the workstation
`msgpack` pure-Python implementation (no cached 3.10 wheel). R325 at
16:39:44 PST independently checked the pins and tests and cleared timing
for `0a11034375b` only, runtime `892de534147`. Gate digests, dispatch
command and offline replay are in `$session/E5.md`. This is not launch
permission without steering's separate written relay.

### E5 result · R328 and R329, independently reconciled

**D1 PASS for the four exposed GA2 FNUZ removals only.** Steering gave the
written relay at 16:40:15 PST. One launch, primary MI300X pool, physical
lane 0. Start 16:40:35 PST, terminal 16:42:32 PST, exit 0, pool clock about
54 seconds behind. In the clean environment in `$session/E5.md`, the
command was `bash bin/ptpool.sh run 0 /usr/bin/python3 -B runtime/e5_run.py
launch "$PWD" "$pin" 0` from the private E5 root. One lock, one all-eight
sample, then 14 KFD-only checks (snapshots, not continuous evidence), 80
journal events. F7 from first sample to terminal **113,284,679,547 ns**.
F5 before/after: gfx942, 304 CUs, PCI 1002:74a9 rev 00, SKU M3000100,
VBIOS 113-M3000100-102, 750 W, ROCm 7.2.0. No retries or replacements.

All four stock verifier wins had one correct emitted record and one
matching overlay row on disk. Four opt-ins dispatched the same UID at
GSU 1, main only. Each of original bare, patched bare, cache without
opt-in, changed cell and valid-checksum foreign stamp dispatched the
same UID at automatic GSU 2 with PostGSU2: all **20/20** controls. All
eight S/T witnesses recorded one successful initialization with the
expected index and UID. Both 146 witnesses bound **3216**, not either
alias. The 24 instrumented control/opt-in calls and all 20 uninstrumented
calls validated every output byte. Unit-scale smoke check only.

**D2/D3, descriptive.** All 40 slots and receipts checked. Prior medians
are from E1c, re-read through `e2_prepare.py:replay` only for comparison.
For each row, plan, prior geometry and fresh geometry give natural split
2. The applied main equals the T witness; fallback main and helper equal
the S witness in absolute geometry, modules, symbols and order.

| E1c index | E1c S / T (µs) | E5 S / T (µs) | S global X (main, helper) | T global X |
|---:|---|---|---|---:|
| 252 | 8.80515 / 7.06031 | 9.19771 / 7.20983 | 45056, 11264 | 22528 |
| 138 | 8.79598 / 6.94673 | 9.18435 / 6.9484 | 58368, 7424 | 29184 |
| 141 | 12.831 / 11.6366 | 13.4625 / 11.7494 | 59904, 29952 | 29952 |
| 146 | 8.58462 / 7.84715 | 8.90788 / 7.85462 | 61440, 1024 | 30720 |

**(d) separate first calls, R329.** The medians in the same order were
**367573.699951 / 375190.887451 / 374496.704102 / 316106.628418 µs**.
Five fresh processes per key with neither interposer nor warm-up.
`e5_apply.cpp:run` brackets the first GEMM only. These are not steady-state
timings and support no relative timing comparison or cost attribution.

**Evidence.** `~/pt-data/codex-p13-cli/e5/evidence` on the workstation
matched all 430 files on the pool, no extras. R328's independent F3 and
C's raw replays under Python 3.10.20, 3.11.15 and 3.12.3 exactly matched
the terminal, SHA-256 `1e10953dd1621be52ab025461b9a045ee1d20b9f6395f91ed82b5a8230bfcbab`.
`$session/e5-observations.json` contains the manifest, journal and
private `../comparison.json` digests. All reported timing values and
counts match R328/R329. Checked both archives and the 29-file private
build provenance before deleting only our temporary E5 pool build and
snapshot copies; rechecked the sealed 430 files there after cleanup.
