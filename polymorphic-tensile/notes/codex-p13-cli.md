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
