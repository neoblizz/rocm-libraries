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
