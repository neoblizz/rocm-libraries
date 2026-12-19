# Kintsugi candidate planner

The planner proposes one launch-parameter change at a time for the kernel a tuned hipBLASLt
library already selects. The [hipBLASLt Kintsugi utility](../../../utilities/kintsugi/README.md)
scores each change with Origami, measures it against the unchanged kernel and exports only
measured wins to an optional tuning-cache overlay.

```text
logic YAML -> loader -> TensileLite legality checks -> planner -> candidates JSON
                             |                          ^
                       derivation trace           parameter table
                                                  native split helper
```

## Quick start

Use a TensileLite development environment with Python 3.10 or later, rocisa and `amdclang++`.
The planner runs on the CPU. It asks the compiler about the logic file's `ArchitectureName`,
so you don't need a matching GPU. From the repository root, try the small gfx942 example:

```sh
cd projects/hipblaslt/tensilelite
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml
python3 -m tensilelite.Kintsugi "$logic" --compute-units 304 --target WorkGroupMapping=4
```

The JSON contains four independent edits for two problem sizes. For the first size, the
planner proposes changing `GlobalSplitU` from 2 to 1 **or** `WorkGroupMapping` from 8 to 4.
`--target` replaces one default proposal without filtering out the other parameters.

| Argument | Meaning |
| --- | --- |
| `LOGIC.yaml` | Logic file inside this Git checkout. |
| `--compute-units N` | Supply the device CU count when the file has no `CUCount`. A file value wins. |
| `--target NAME=VALUE` | Replace the proposed target for one parameter. Repeat for different names. |
| `-o FILE`, `--output FILE` | Write UTF-8 JSON to a file instead of stdout. |

### Automatic splits

For `GlobalSplitU: -1`, the planner calls the same C++ calculation as
`ContractionSolution::calculateAutoGSU`. It records the effective split in `from` and
`[-1, from]` in `derived_changes.AutoGSU`. Without a CU count or the native helper, the
planner reports the split in `unresolved` rather than guessing.

The helper ships with rocisa. With an older rocisa, build just the helper from the same
directory using CMake 3.25 or later, a C++17 compiler, Python development headers and nanobind:

```sh
build=$(mktemp -d)
cmake -S tensilelite/Kintsugi/native -B "$build" -DPython_EXECUTABLE="$(command -v python3)"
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
| `LegalityChecker(solution).evaluate(name, value)` | `LegalityVerdict` with reasons, derived changes, signature and trace. Construction raises `UnsupportedIncumbent` if the original solution cannot be checked. |
| `trace_derivation(state)` | Context manager yielding a tracked state and `DerivationTrace`. Kintsugi wraps the state only during replay, without hooks in the generator. |
| `solution_fingerprints(path, *, code_objects=None)` | One `Fingerprint` per solution. Optional code object paths are keyed by file-local slot. |
| `fingerprint_groups(records)` | Groups of solution IDs with matching signatures or code object digests. |
| `tunable_parameters()`, `tunable_parameter(name)` | The parameter table or a single `TunableParameter`, without loading the generator. |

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
Run `python3 -m pytest -q tensilelite/Kintsugi/tests` and check that an unsupported
incumbent cannot be queued.

## Limits

- `legal` means TensileLite accepted the requested value without changing it.
  `runtime_expressible` means the solution advertises support for the override.
  Neither proves that the launch will succeed or run faster.
- Only `ExactLogic` rows produce candidates. A trace records the reads and writes observed
  during derivation, not every possible path through the generator.
- The runtime keeps the original settings if the overlay does not match the selected kernel,
  problem or device.
