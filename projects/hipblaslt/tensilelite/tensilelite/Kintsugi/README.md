# Kintsugi candidate planner

Kintsugi proposes small launch-parameter changes to the kernel already chosen for each exact
problem in a tuned hipBLASLt library. The `hipblaslt-kintsugi` utility scores proposals with
Origami, measures them against that same kernel and exports only measured wins to an optional
tuning-cache overlay; the runtime keeps the incumbent on any mismatch.

```text
logic YAML -> LibraryIO + target ISA -> live legality replay -> planner -> candidates JSON
                                             |                    ^
                                       derivation trace     parameter table
                                                            + native split helper
```

## Quick start

Use a TensileLite development checkout with Python, rocisa and `amdclang++` available.
The planner runs on the CPU and probes the architecture **in the file**, not the local GPU.
From `projects/hipblaslt/tensilelite`, try the small example for a 304-CU gfx942 device:

```sh
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml
python -m tensilelite.Kintsugi "$logic" --compute-units 304 --target WorkGroupMapping=4
python -m pytest -q tensilelite/Kintsugi/tests
```

| Argument | Meaning |
| --- | --- |
| `LOGIC.yaml` | Logic file inside this Git checkout. |
| `--compute-units N` | Supply the device CU count when the file has no `CUCount`. A file value wins. |
| `--target NAME=VALUE` | Replace the proposed target for one parameter. Repeat for different names. |
| `-o FILE`, `--output FILE` | Write UTF-8 JSON to a file instead of stdout. |

The native helper ships with rocisa so the TensileLite Python wheel stays platform independent.
With an older rocisa, build just the helper using CMake, a C++17 compiler and nanobind:

```sh
build=$(mktemp -d)
cmake -S tensilelite/Kintsugi/native -B "$build" -DPython_EXECUTABLE="$(command -v python)"
cmake --build "$build"
cmake --install "$build" --prefix "$build/install"
export PYTHONPATH="$build/install${PYTHONPATH:+:$PYTHONPATH}"
```

## Python API

Import these names from `tensilelite.Kintsugi`.

| Name | Result |
| --- | --- |
| `plan_candidates(path, *, compute_units=None, targets=None)` | Candidate document. `targets` maps names to integer overrides. |
| `canonical_json(document)` | Sorted, two-space JSON with a final newline. Non-finite numbers are errors. |
| `load_logic(path)` | Live library and solutions with file defaults applied. |
| `LegalityChecker(solution).evaluate(name, value)` | `LegalityVerdict` with legality, rejection reasons, changed derived values, signature and trace. An unchecked control raises `UnsupportedIncumbent`. |
| `trace_derivation(state)` | Context manager yielding a tracked state and `DerivationTrace`. Normal solution construction is unchanged. |
| `solution_fingerprints(path, *, code_objects=None)` | One `Fingerprint` per solution. Optional code object paths are keyed by file-local slot. |
| `fingerprint_groups(records)` | Groups of solution IDs with matching signatures or code object digests. |

## Candidate document: `kintsugi.candidates/1`

| Field | Meaning |
| --- | --- |
| `arch`, `compute_units`, `problem_type` | File architecture, CU count or null, and serialized problem with TensileLite data type characters. |
| `source` | Repository-relative logic path, SHA-256, Git revision and dirty flag, library type, `generator_only` legality scope and `logic-row-v1` ID scheme. |
| `edits` | Independent changes in exact-row and table order. Each records the problem, incumbent UID and names, parameter, `from`, `to`, direction, runtime support, legality, reasons and derived changes. |
| `unresolved` | Rows with a reason for each proposal that could not be reconstructed. Other parameters remain independent. |
| `equivalence` | Groups for inspection, **not** proof of interchangeable kernels or performance. |

`exact_index` and `solution_index` are zero-based positions in the logic file, not installed
indices. An edit ID is SHA-256 over the canonical UTF-8 object containing `logic_sha256`,
`exact_index`, `solution_index`, `param`, `from` and `to`. It identifies the proposal, not a
measurement.

`tensilelite_dirty` covers tracked and non-ignored untracked changes in the generator and
native sources and their build definitions. Writing reports or receipts under the utility
directory does not change it. The logic file is always hashed separately.

## Adding a tunable parameter

For a launch argument already supported by the generator, bench and runtime, add one entry
to [tunable_parameters.json](tunable_parameters.json). Specify its range, neutral value,
alternative, automatic sentinel (or null), direction policy, support flag, label, bench option,
cache column and runtime field names. List incompatible problem or internal argument flags under
`blocked_by`. Set `automatic_resolver` only if a registered resolver can recover the unedited
launch value. Otherwise automatic incumbents stay unresolved.

The planner targets the neutral value unless the incumbent is already neutral, in which case
it proposes the alternative. Unchanged values are omitted.
Run the planner tests and check that an unsupported incumbent cannot be queued.

## Limits

- Legality means TensileLite re-derived the edited solution without rejecting or normalizing
  the request. It does not establish runtime dispatch, workspace availability or a speedup.
- Automatic `GlobalSplitU` uses the same C++ calculation as `ContractionSolution::calculateAutoGSU`.
  `from` is the effective split and `derived_changes.AutoGSU` is `[-1, from]`. Missing CU counts,
  missing native support and unsupported launch layouts are reported rather than guessed.
- Only exact rows produce candidates. Grid anchors still need a runtime identity check. A trace
  describes observed reads and writes, not every path through the code generator.
