# Verify a runtime edit to a tuned hipBLASLt kernel

`optgraph` compares two configurations of **one** solution. It does not search for
a replacement kernel. Run from `projects/hipblaslt/utilities` or put that directory
on `PYTHONPATH`. Python 3.10+ suffices for a saved plan and scores.

```sh
python -m optgraph plan --logic "$LOGIC" --output edits.json
python -m optgraph score --edits edits.json --scorer "$SCORER" --output scores.json
python -m optgraph rank --edits edits.json --scores scores.json --explain
python -m optgraph verify --edits edits.json --scores scores.json --dry-run --output checked.json
python -m optgraph emit --report checked.json --dry-run --json
python -m optgraph run --edits edits.json --scores scores.json --dry-run --json
```

`--logic` uses `tensilelite.OptGraph.enumerate_edits`; it needs the TensileLite
Python environment. Without `--scores`, the `origami-score` executable reads the
plan on stdin. Use `--scorer PATH` for a local build and `--backend` to request
`origami-analytical`, `formocast` or `all`. The two producers can also be used
together with `run --logic "$LOGIC" --scorer "$SCORER" --dry-run`.

`--json` prints a deterministic `optgraph.report/1`. `--output` writes the native
document for `plan` and `score`, otherwise the report. Data is UTF-8 with sorted
keys, two-space indentation and one final LF. `inputs` contains SHA-256 digests,
not local paths. `--explain` shows the policy and each exclusion or decision in
text mode. Exit codes: 0 success, 2 input or adapter error, 3 no verified win,
4 verifier error, 5 schema or consistency error. A failed call prevents delivery.

## Decisions

Report every edit and every backend score, including unsupported cases. Queue
legal runtime edits even when a backend abstains. Order removals by natural GSU, then
M times N, then edit ID. Other changes follow, then additions only if requested
with `--include-additions`. Within those two classes, break area ties by ID.
Keep `expected_backend` and `expected_validation` with the expected delta:
prefer Formocast when responsive, never treat a stock analytical zero as a
forecast, and call every current estimate unvalidated. Unsupported-only cases
have no expected value. Neither sign nor missing predictions affect this queue.
Equivalence groups are for reporting only and never share results.
`--limit N` takes a prefix;
never replace a failed case. Neither predicted sign nor a fast prediction is a win.

`--dry-run` uses the mock verifier. `--mock-fixture FILE` replaces `mock.json`;
`cases` maps edit IDs to five `pairs_us` and optional `bitwise_ok`, in the same
format as the bundled `default` case. If neither is present the case fails.
The bundled example deliberately exercises the win path. **Mock rows appear only
in `previews`, never in `verification`, `emitted` or a cache.** A successful
nonempty simulation with `--dry-run` returns 0 regardless of simulated sign.
`--verifier mock` without `--dry-run` and `emit` on previews return 3 (nothing
verified); an empty queue returns 3. A missing fixture case returns 4. The
`compile-bench` interface reports an error until code-object verification exists.

## Indexed bench verifier

Only an explicit `--verifier bench --bench-input FILE --checkpoint-dir DIR` can launch the bench. Use
an exclusively reserved device and an already validated incumbent. This tool
does not reserve hardware. The manifest (`optgraph.bench/1`) supplies `provenance`,
`plan_sha256` (`inputs.plan` from `plan --json`, covering all optional inputs),
`library_manifest_sha256` (digest of the trusted installed library inventory)
and `cases` keyed by the canonical edit ID. Each case needs the full `key` and
the installed `solution_index`, `solution_name`, `kernel_name` and `solution_uid`.
Never launch a logic-local index as though it were the installed one. If the
planner supplies a `solution_id`, it must be the same canonical `0u...` UID;
otherwise both installed names must match the plan. Record the library
`git_sha` (40 hex digits), `gpu_sku`, `pci_device` and `pci_revision` (hex with
`0x`), `power_cap_w`, `vbios` and `rocm_version` only. No host names, bus addresses,
paths or command logs. The key is the full keyed CSV problem, from `transA` to
`CUs` in `TuningCacheStore.cpp:formatTuningRow`, with numeric fields as integers.
Do not infer it from M, N and K. The supported profile is dense, strided,
real-valued, alpha 1, beta 0, C = D, FP32 compute, optional FP32 bias and scalar
scales. `bench.py:check_key` validates the corresponding layout, epilogue,
compute inputs, scale formats and bias/aux defaults. Preserve the full device
architecture (including feature suffixes) and CU count. See
`tensile_host.cpp:RocblasltContractionProblem2ProblemOverride,defaultBiasType`,
`clients/common/include/testing_matmul.hpp:extMatrixScale`, `rocisa/include/enum.hpp:DataType`
and `hip/library_types.h:hipDataType`. Missing identities and ambiguous results
fail closed.

An edit with `derived_changes.AutoGSU` is valid only for the planner's
`gfx942` profile with 304 CUs (`tensilelite/OptGraph/auto_gsu.py:AutoGSU.bind`).
The natural split depends on CU count. The verifier and saved-report replay
reject mismatched keys. The caller must check the actual device against the
manifest before running; the key is not a hardware probe.

For `gfx942` with two FNUZ inputs, C and D may also be `f8_fnuz_r` or
`bf8_fnuz_r`. These are not the OCP formats. `TuningCacheStore.cpp:formatTuningRow`
writes the HIP `aux_type` of D (E4M3 FNUZ = 1000, E5M2 FNUZ = 1001), not
the rocisa compute-input codes (11 and 12). The explicit bias vector is
FP32 (`bias_type=0`); without a bias vector the keyed default for either
FNUZ output is FP16 (`bias_type=2`). Scalar A/B formats are both 1 when
either scale is present, otherwise both 0. C/D scale flags are independent.
See `clients/common/src/hipblaslt_arguments.cpp:derive_unset_bias_type`,
`clients/common/include/testing_matmul.hpp:derive_unset_aux_type,extMatrixScale`
and `UserDrivenTuningParser.cpp:tuningDataTypeToString`.

`bench.py:parse_timing` requires a single `[0]:` row, the exact index and
canonical solution UID. It trims outer whitespace and splits the kernel listing
on semicolons, preserving internal spaces. The first symbol must exactly match
the expected kernel. With a frozen launch witness the entire ordered sequence
of symbol digests must match instead. `solution_identity` removes only a terminal
` (Custom tuning: GSU: N)` or ` (Custom tuning: WGM: N)` consistent with the
command. This annotation is required for the edited arm and forbidden on the
natural arm; echoed request fields alone do not prove application. All supplied
identities must match, including the remaining solution name.
The echoed leading dimensions, physical strides, bias and aux types, bias
presence, four scale settings, activation, amax and swizzles must match the
dense command. For `batch_count=1` the cache key has zero batch strides but
the bench prints dense physical strides. See `clients/common/include/testing_matmul.hpp:argument_param`
and `clients/common/src/hipblaslt_arguments.cpp:derive_unset_bias_type`.
See `tensile_host.cpp:getKernelNameFromData,getSolutionNameFromData` and
`clients/common/include/argument_model.hpp:log_solution_identity`. Private bench
output is never copied into a report or checkpoint.

`--lane I/N` partitions the ordered queue by zero-based position modulo N, after
`--limit`. For eight reserved GPUs launch eight workers, `--lane 0/8` through
`--lane 7/8`, each inside its own device lock with a single visible GPU and a
separate report. `--hold-file PATH` pauses before the next invocation while the
file exists (exit 4). Use the same arguments and checkpoint directory to resume.
Each edit has an exclusive file lock. Persist the slot number **before** launch,
then atomically replace the receipt with the result. A missing or invalid
`checkpoint_sha256` over the state, including attempted slots and samples,
refuses resume rather than trusting or repeating a measurement. An interrupted slot with
unknown outcome is a terminal refusal, not permission to repeat it. Completed
slots and refusals are not rerun. A changed executable digest, manifest, scored
plan, lane, command, device record, noise floor, key or witness invalidates the
receipt. Keep the executable and loaded library immutable throughout a run.
`emit` checks canonical edit IDs, the report proof over input hashes, source,
candidates and verification, then reconstructs the commands and decisions.
These are consistency checks on trusted inputs, not digital signatures.

Multi-lane workers write reports only. Supply **all** lane reports, including
empty lanes, with repeated `--report` arguments to emit one deployment:

```sh
python -m optgraph emit --report lane0.json --report lane1.json --output checked.json --overlay new.csv
```

Lane order does not matter. The plan, ranking, scores, benchmark manifest,
device provenance, binaries, and noise policy must agree; original lane proofs
survive merged-report replay. A missing, repeated, failed or invalid lane blocks
delivery. The first verified win in global queue order is the only edit for
that full key, even when another lane has a larger win. The CLI writes and
flushes a private temporary file beside the destination and publishes it by
atomic hard link. An existing destination is never replaced.

The timing reference is revision `ba0e25cf448` of `pt/codex-sweep12p`, under
`polymorphic-tensile/`: `graph/codex-sweep12p/e1b-freeze.json` (`pilot`, `order`,
`flags`, `precision`), `tools/sweep12p/e1_stage.py:flags`, `e1_time.py:capture`
and `e1_score.py:measure,timing`. The comparison uses the C++ API with indexed
selection and `--print_kernel_info`. S is natural, T overrides `--splitk G` or
uses `--splitk 0 --wgm W`. The WGM arm is an extension, not a claim about E1b.
Each of five S,T pairs uses fresh processes with `-j 4 -i 48 --use_gpu_timer`
and a ten-second timeout per call. Do not give the timer switch a value.

Report the medians of the five printed per-call microsecond values per arm,
`ln(median(T)/median(S))`, and descriptive sample SDs of ln(us). The delivery
policy requires the median latency reduction to exceed `--noise-floor-pct`
(default 1% of S, strictly positive) **and** `-ln(T/S)` to exceed
`dispersion_log = hypot(sd_log[S], sd_log[T])`. This is a conservative
sample-dependent guard, not a confidence interval. The raw log ratio remains
available even when the gain is unresolved. A known bitwise failure cannot win;
indexed timing alone leaves `bitwise_ok` null, not true. `--overlay NEW.csv` on
`run` or `emit` writes only verified bench wins, one per full key, never combining
edits from different checks. Existing files are not overwritten.

Replay checks `sd_log` exactly. `verify.py:_log_stdev` treats each of the five
`math.log` results as an exact rational, computes the sample variance (divisor
four), rounds that variance to a float and then calls `math.sqrt`. This pins
the rounding order of CPython 3.10 (`Lib/statistics.py:variance,stdev`).
CPython 3.12 `stdev` takes the square root of the fraction directly, which can
change the last bit. Use the original environment to replay older reports
with different rounding; do not edit them to pass the check.

## Cache format and opt-in

`TuningCacheStore` reads the existing full problem key and solution identity.
`overlay_schema=1` adds the installed decimal `solution_uid`, one positive GSU
or WGM override (1–255), the SHA-256 of the canonical `optgraph.verify/1`
record, verifier, both medians, noise floor, observed log dispersion,
bitwise result (`1` or `null`) and all seven provenance fields. `schema_version=1`
describes the full cache key without inventing a tuning search. The two schema
numbers are independent. `overlay_checksum` binds every other trimmed CSV
column, including the full key, settings and `verify_sha256`. Iterate in column
name order over the UTF-8 bytes `name NUL value NUL`, including empty values.
The checksum is FNV-1a-64, 16 lowercase hex digits. The reader also requires
`us == t_median_us`, and both the row and running build stamps must match the
library git SHA (at least seven hex digits). A failed check drops only the edit.
Keep the report with the cache: these are corruption checks, not authentication.
Load only trusted, device-matched files. The lookup key checks architecture,
features and CU count; the operator is responsible for checking the other device
metadata against the deployment target.

The edit reader is off unless `HIPBLASLT_TUNING_MODE=cache`,
`HIPBLASLT_TUNING_CACHE_PATH` names a file and `HIPBLASLT_TUNING_OVERLAY=1`.
Set these before first use. Privileged execution, legacy rows, an unknown
overlay schema, absent or malformed provenance, a non-win or a known bitwise
failure cannot enable an edit. The normal cache identity and applicability
checks still run. A stale kernel name cannot redirect a call to a new kernel.

### Application point

Only the **single-GEMM C++ heuristic** applies an overlay. In the internal
`rocblaslt/src/rocblaslt_auxiliary.cpp`, `rocblaslt_algo_get_heuristic_cpp`
clears the previous approval. `problem_override_from_file_cpp` first checks
the named incumbent and its ordinary support. After a successful lookup,
`tensile_host.cpp:setGemmTuningOverlay` tests that same solution with an
internal `RocTuningV2` on a copy (the fields backing `GemmTuning::setSplitK`
and `setWgm` in `hipblaslt-ext.hpp`). It requires the installed UID, host
FP32 alpha=1 and beta=0, C=D, and workspace for **both** paths. Only then
does the selected algo carry its real UID and the instance retain approval.

`tensile_host.cpp:makeArgument` rechecks the full key, scalars, index, kernel,
algo and loaded UIDs, support flags and workspace. It sets both fields on a
private problem for `solve` (zero for the unedited one). No solution or
caller tuning object is mutated. Explicit `GemmTuning` takes priority. An
algo from `getSolutionsFromIndex` alone has no UID and stays unedited, even
on the same instance. C and grouped calls do not apply edits. Initialization
with insufficient edited workspace can still use the natural solution if
there is room for it. The private copy prevents WGM leaking into later calls;
`getSolutionNameFromData` reads the instance, so its suffix is **not** a
receipt for the heuristic overlay. The bench verifier uses explicit tuning.

### Plan and score provenance

An unmarked edit ID is the SHA-256 of the complete canonical edit without
`id`. With `source.edit_id_scheme=logic-row-v1` it covers `logic_sha256`,
`exact_index`, `solution_index`, `param`, `from`, and `to` instead. Other
markers are rejected. With compatible planner and scorer versions, use
`--edit-id-scheme logic-row-v1` with `--logic`; `--edits` reads the marker
from its source. An ID alone is **never** a verification or cache key.

Reports retain `score_provenance` when the scorer supplies it. Logical IDs
require it. The CLI checks the scorer input digest against the original
file or canonical planner bytes, compares the planner revision, logic hash,
ID scheme, architecture and backend coverage, and checks both source stamp
formats. These are consistency checks, not an attestation of the scorer
binary. The bench manifest and replayed report each require the complete
canonical plan hash even if IDs stay unchanged. Legacy fixture scores without
provenance work only with full-edit IDs.

## CPU tests

```sh
python -m pytest -q optgraph/tests
```

The subprocess tests use canned bench output; no GPU, device library or timing
permissions are required. See `polymorphic-tensile/phase13/CONTRACT.md` for the
versioned input and report contracts.

The separate integration target requires the in-tree TensileLite environment
(including rocisa), `amdclang++` and the CPU `origami-score` adapter built as
in `shared/origami/README.md`. With those on the import and executable paths:

```sh
OPTGRAPH_SCORER="$SCORER" python -m pytest -q optgraph/tests/real_logic.py
```

For both the planner default and explicit `logic-row-v1`, the test replays a
saved report and runs fresh CLI processes with different hash seeds over a shipped gfx942
logic file, compares report bytes and checks the error reports for invalid YAML.

For the C++ store tests, use a fresh build directory (`$BUILD`) and the ROCm
host toolchain. From `projects/hipblaslt`, build only the existing tuning store:

```sh
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1
cmake -S . -B "$BUILD" -G Ninja -DCMAKE_PREFIX_PATH=/opt/rocm -DGPU_TARGETS=gfx942 \
  -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang \
  -DHIPBLASLT_ENABLE_DEVICE=OFF -DHIPBLASLT_ENABLE_CLIENT=OFF -DHIPBLASLT_BUILD_TESTING=OFF \
  -DHIPBLASLT_ENABLE_ROCROLLER=OFF -DTENSILELITE_ENABLE_CLIENT=OFF -DTENSILELITE_BUILD_TESTING=OFF
cmake --build "$BUILD" --target hipblaslt-tuning-store -j2
store=library/src/amd_detail/rocblaslt/src
/opt/rocm/bin/amdclang++ -std=c++17 -I"$store/include" -Iclients/common/include \
  -Itensilelite/include -Itensilelite/rocisa -I"$BUILD/tensilelite/include" \
  utilities/optgraph/tests/overlay_test.cpp "$BUILD/$store/libhipblaslt-tuning-store.a" \
  -pthread -o "$BUILD/optgraph-overlay-test"
python -m pytest -q utilities/optgraph/tests --basetemp "$BUILD/pytest-optgraph"
"$BUILD/optgraph-overlay-test" "$BUILD/pytest-optgraph/test_cli_bench_and_cache0/synthetic.csv"
```

The last command also checks the synthetic Python-to-C++ handoff. Run the
executable without the CSV argument for the standalone round-trip and guard tests.
To compile-check the consumers without building the full library:

```sh
target=CMakeFiles/hipblaslt.dir/$store
cmake --build "$BUILD" --target "$target/UserDrivenTuningParser.cpp.o" \
  "$target/rocblaslt_auxiliary.cpp.o" "$target/tensile_host.cpp.o" -j2
```
