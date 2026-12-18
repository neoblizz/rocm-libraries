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
only legal runtime edits with predictions. Order removals by natural GSU, then
M times N, then edit ID. Other changes follow, then additions only if requested
with `--include-additions`. Within those two classes, break area ties by expected
delta (analytical first when available), then ID. `--limit N` takes a prefix;
never replace a failed case. Neither predicted sign nor a fast prediction is a win.

`--dry-run` uses the mock verifier. `--mock-fixture FILE` replaces `mock.json`;
`cases` maps edit IDs to five `pairs_us` and optional `bitwise_ok`, in the same
format as the bundled `default` case. If neither is present the case fails.
The bundled example deliberately exercises the win path. **Mock rows are report
previews, not evidence.** They cannot be written to a deployable cache. The
`compile-bench` interface reports an error until code-object verification exists.

## Indexed bench verifier

Only an explicit `--verifier bench --bench-input FILE --checkpoint-dir DIR` can launch the bench. Use
an exclusively reserved device and an already validated incumbent. This tool
does not reserve hardware. The manifest (`optgraph.bench/1`) supplies `provenance`
and `cases[edit_id] = {"solution_uid": "0u...", "key": {...}}`. Record the library
`git_sha` (40 hex digits), `gpu_sku`, `pci_device` and `pci_revision` (hex with
`0x`), `power_cap_w`, `vbios` and `rocm_version` only. No host names, bus addresses,
paths or command logs. The key is the full keyed CSV problem, from `transA` to
`CUs` in `TuningCacheStore.cpp:formatTuningRow`, with numeric fields as integers.
Do not infer it from M, N and K. The supported profile is dense, strided,
real-valued, alpha 1, beta 0, C = D, FP32 compute, optional FP32 bias and scalar
scales. Capture the index, kernel name and UID for the installed library, not a
different build. Missing identities and ambiguous results fail closed.

`bench.py:parse_timing` requires a single `[0]:` row, the exact index and
canonical solution UID. It trims outer whitespace and splits the kernel listing
on semicolons, preserving internal spaces. The first symbol must exactly match
the expected kernel. With a frozen launch witness the entire ordered sequence
of symbol digests must match instead. `solution_identity` removes only a terminal
` (Custom tuning: GSU: N)` or ` (Custom tuning: WGM: N)` consistent with the
command. When matching by solution name, the remaining name must match exactly.
See `tensile_host.cpp:getKernelNameFromData,getSolutionNameFromData` and
`clients/common/include/argument_model.hpp:log_solution_identity`. Private bench
output is never copied into a report or checkpoint.

`--lane I/N` partitions the ordered queue by zero-based position modulo N, after
`--limit`. For eight reserved GPUs launch eight workers, `--lane 0/8` through
`--lane 7/8`, each inside its own device lock with a single visible GPU and a
separate report. `--hold-file PATH` pauses before the next invocation while the
file exists (exit 4). Use the same arguments and checkpoint directory to resume.
Each edit has an exclusive file lock and atomically replaced receipt after each
S or T slot. Completed slots and terminal refusals are not rerun. A different
command, device record, noise floor, key or witness invalidates the receipt.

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
policy additionally requires the median latency reduction to exceed
`--noise-floor-pct` (default 1% of S). A known bitwise failure cannot win;
indexed timing alone leaves `bitwise_ok` null, not true. `--overlay NEW.csv` on
`run` or `emit` writes only verified bench wins, one per full key, never combining
edits from different checks. Existing files are not overwritten.

## CPU tests

```sh
python -m pytest -q optgraph/tests
```

The subprocess tests use canned bench output; no GPU, device library or timing
permissions are required. See `polymorphic-tensile/phase13/CONTRACT.md` for the
versioned input and report contracts.
