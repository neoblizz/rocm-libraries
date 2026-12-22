# Kintsugi candidate planner

The planner proposes one parameter change at a time for the kernel a tuned hipBLASLt
library already selects, in two tiers:

- **Launch parameters** that the runtime can override on the installed kernel. The
  [hipBLASLt Kintsugi utility](../../../utilities/kintsugi/README.md) scores each change
  with Origami, measures it against the unchanged kernel and exports only measured wins
  to an optional tuning-cache overlay.
- **Structural parameters**: stored kernel state such as the tile geometry or the prefetch
  depth. Changing one means patching the logic file and rebuilding the library. The
  [structural planner](#structural-parameters) loads each candidate as library creation
  would, to say whether TensileLite accepts it and what it derives.

```text
logic YAML -> loader -> TensileLite legality checks -> planner -----------> candidates JSON
                             |          |                ^
                       derivation trace |          parameter table
                                        |          native split helper
                                        +-> structural planner -----------> structure JSON
                                                         ^
                                             structural parameter table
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
| `plan_structure(path)` | Structure document: every structural parameter of each kernel an exact row selects, with its replayed candidate values. |
| `evaluate_edit(path, solution_index, edits)` | Verdict for one edit of one stored solution. `edits` maps structural parameter names to values and is replayed as a whole. |
| `check_patched(data, solution_index, expected)` | Load patched logic bytes as library creation does. Raises `ValueError` unless the solution stays valid and derives every expected value. |
| `structural_parameters()`, `structural_parameter(name)` | The structural table or a single `StructuralParameter`. |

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

## Structural parameters

[structural_parameters.json](structural_parameters.json) lists the stored parameters whose
neighbouring values the planner replays, in four groups: tile and workgroup geometry
(`MIWaveTile`, `MIWaveGroup`, `DepthU`), memory path (prefetch, direct-to-LDS and
direct-to-register loads, LDS buffers and padding, read vector widths, `SourceSwap`),
scheduling (`ScheduleIterAlg`, `StaggerU` and its stride and mapping) and launch arguments
that the logic stores but no launch can override (`WorkGroupMappingXCC` and its group, and
the two split orderings). No structural parameter is also runtime-tunable; loading the
table fails if one is.

```python
from tensilelite.Kintsugi import evaluate_edit, plan_structure

logic = "tensilelite/Kintsugi/tests/fixtures/gfx942.yaml"
plan = plan_structure(logic)  # every kernel, every structural parameter
verdict = evaluate_edit(logic, 0, {"PrefetchGlobalRead": 1})  # one edit of solution 0
```

**The oracle is library creation itself.** A logic file stores the state a solution had
after derivation, and library creation derives every stored solution again from those
stored fields. The planner does the same for each candidate: it sets the new value in the
solution's stored entry and loads that entry through `LibraryIO.parseLibraryLogicData`,
alone in a copy of its logic file. A field the file does not store is derived afresh, as a
rebuild would derive it. A candidate is

- **refused** when the load invalidates the solution or fails. `reject_reasons` holds the
  generator's own messages, for example `Kernel Uses 81920 > 65536 bytes of LDS`. The
  loader does not say why it refuses, so the planner derives the same input once more under
  a trace, and reports those reasons only if that derivation refuses in the same way.
- **replaced**, and left out of the plan, when the generator normalizes the value to another
  one, or derives the stored kernel again.
- **legal** otherwise. The candidate then records the stored fields a patch must rewrite in
  `changes`, fields the kernel no longer has in `removed`, the changed `quantities`
  (`MacroTile0`, `MacroTile1`, `DepthU`, `NumThreads`, `LdsNumBytes`, `LoopIters`) and
  whether the kernel compiles to another binary in `kernel_changed`. Before it counts as
  legal, the solution is loaded once more with every field the patch stores: if TensileLite
  derives another kernel from them, the logic file cannot hold the edit and it is refused.

A solution that loads differently on its own than in its file is not analysed; its
`reason` says so.

`lds` holds the LDS bytes the derivation reached against `MaxLDS`, also for a candidate
refused because it outgrows the device.

**Companions.** Some stored values are choices the generator makes itself when it is given
its automatic value, such as a vector width. If an edit is refused with those stored, the
planner releases them, and, if the generator then accepts the edit, stores what it chose
and loads once more. Such a candidate is legal with a `closure` that names each companion's
old and new value, and `pinned_reject_reasons` says why the edit fails alone. Geometry
parameters are never released: they are decisions, not consequences.

**Wave geometry.** `MIWaveTile` and `MIWaveGroup` are edited through
`matrixInstructionToMIParameters`, so the `WorkGroup` stored beside them always matches.

Candidate values follow the `neighbors` policy of each parameter:

| Policy | Candidates |
| --- | --- |
| `registry` | Every other value TensileLite registers for the parameter |
| `adjacent` | The nearest registered value on each side of the stored one |
| `scale` | Half, three quarters, one and a half times and twice the stored value, where registered |
| `wave_tile`, `wave_group` | One step along M or N: halved, minus one, plus one, doubled; for the group also swapped and reshaped at the same thread count |
| `none` | None proposed; the parameter stays editable through `evaluate_edit` |

### Structure document: `kintsugi.structure/1`

| Field | Meaning |
| --- | --- |
| `arch`, `compute_units`, `problem_type`, `source` | As in the candidate document. `source` adds the file layout in `logic_format` (`dict` or `list`) and the `logic-solution-v1` ID scheme. |
| `rows` | Every exact row with its problem and the solution it selects. |
| `groups`, `quantities`, `parameters` | The structural table: group labels, derived quantities, and each parameter with its label, description, policy and registered values. |
| `solutions` | One entry per selected solution: its rows, derived `quantities`, `lds`, `companions`, and per parameter the `stored` value and its `candidates`. `reason` says why a solution could not be replayed, and a parameter's `reason` why none of its values were tried. |

A candidate ID is SHA-256 over the canonical object containing `logic_sha256`,
`solution_index`, `param`, `from` and `to`. `evaluate_edit` returns the same candidate fields
for one requested edit as `kintsugi.structural-edit/1`, with the source it was checked against.

### Adding a structural parameter

Add one entry to [structural_parameters.json](structural_parameters.json) with its
TensileLite name, a unique short label, group, one-sentence description and `neighbors`
policy. The name must be stored solution state with values registered in
`validParameters`, and must not be runtime-tunable. Then check on a shipped logic file that
the plan refuses and accepts what you expect, and run the tests below.

## Parameter space: `kintsugi.space/1`

`tensilelite.Kintsugi.space` describes the generator's configuration space and the kernels of a
logic file inside it. It plans nothing.

```sh
python3 -m tensilelite.Kintsugi space catalog --arch gfx942
python3 -m tensilelite.Kintsugi space witnesses --logic logic.yaml -o space.json
python3 -m tensilelite.Kintsugi space light --logic logic.yaml --slot 0 --row 0
python3 -m tensilelite.Kintsugi space moves --logic logic.yaml --slot 0
python3 -m tensilelite.Kintsugi space slice --logic logic.yaml --slot 0 --fields DepthU,1LDSBuffer --values DepthU=32,64
python3 -m tensilelite.Kintsugi space why --logic logic.yaml --slot 0 --set PrefetchGlobalRead=3
python3 -m tensilelite.Kintsugi space parity --logic logic.yaml --per-stratum 20 -o parity.json
```

| Module | What it holds |
| --- | --- |
| `space/schema.py` | The contract, with no generator import: typed values, identities, `support`, `strokes`, the request-state classifier and the document invariants |
| `space/catalog.py` | Every field, generated: `validParametersForArch`, `newMIValidParameters`, the problem type and internal support defaults, a survey of the keys the derivation assigns, the probed capability map plus every capability key the generator reads (by subscript or `.get()`), and the launch quantities: sizes, overrides, tile grid, occupancy and workspace. Lanes and positions are presentation |
| `space/rules.py` | The refusal sites of the generator, read from its syntax tree: `reject()` calls, direct `Valid = False` writes and raises, in `Solution.py`, the validators and `ExecutionPolicy.py` |
| `space/activate.py` | The witnesses of a logic file: every slot, with or without rows; requested and effective values; origins; type mismatches; the row index with every component of every raw key; the source with its companion files |
| `space/probe.py` | The default probe set of one kernel in the registry of its architecture, the state each probe ends in, and exact slices with every axis pinned |
| `space/query.py` | The oracle of one accepted base witness and the three queries it answers: `moves` (the star), `slice` (one to three axes) and `why` (one request, with its rules and support) |
| `space/parity.py` | The check of isolated answers against whole-file reloads, sampled by library type, layout and move class |

- A document has four sections: `catalog`, `witnesses`, `queries` and `evidence`. `queries`
  holds `moves`, `slice` and `why` records; `evidence` is empty today.
- A witness section names its `profile` (`logic-load`) and `scope` (`full`: the slot was derived
  inside its whole file). A verdict of `_Incumbent.evaluate` names `scope: isolated`.
- Values are typed: `True` is not `1`, a float is tagged, a version is tagged, and absence is
  recorded by the column, not by a value.
- A request ends in one of `accepted`, `refused`, `normalized`, `indeterminate` or `unprobed`. A
  candidate that sets or carries `NoReject`, or names a handwritten kernel, is `indeterminate`:
  the generator's checks did not run, so they certify nothing. That is decided before anything
  else is asked of the request, and before a stored slot's `Valid` flag is read.
- A value of the wrong type is never certified. Library creation is fatal on a type mismatch,
  so a stored slot with one is `refused` and listed under `mismatched`, and the oracle refuses
  a request with one. A pin is kept only with typed equality, all the way down.
- A verdict names its `mode`: `fixed` when every other stored input was held, `released` when
  the request was refused that way and accepted with companion values re-derived. A slice pins
  every axis, values equal to the kernel's own included, and reports the fixed answer;
  `slice_answers` keeps the released answer and its closure beside it.
- The oracle answers each request twice when it has to. The `fixed` answer holds every other
  stored input; when it refuses, the `released` answer re-derives the companion fields the
  generator derives from the request (such as `DepthU` and the vector widths, never a
  matrix-instruction field) and is stored beside it with its closure. Only an accepted answer is a move: a refusal is a record with its reasons,
  never an edge. Companions are searched only for a request that needs them.
- A candidate must pass the checks the incumbent passed: a derived candidate that carries
  `NoReject` or names a handwritten kernel is `indeterminate`, as is a request whose derivation
  raises an exception no inventoried rule raises. A raise that the rule inventory lists, such as
  an unsupported execution policy, is a refusal attributed to that rule.
- A move names its base and result witnesses, the request, its `mode`, its closure, the stored
  changes and removals, the launch quantities it changes, a patch of `set` and `remove`
  operations, and the other slots of the file that already store its result. A stored value is
  compared with typed equality, so `True` replacing `1` is a change the patch writes.
- Answers are cached in the process, keyed by the context, the kernel's stored inputs and the
  full typed request. The slots of the file that store a result are joined after the cache.
- `moves` asks the default probes of every field (or every registered value of one field with
  `--complete`), and its coverage partitions each enumerated domain: accepted, refused,
  normalized, indeterminate and unprobed values add up to the domain. Diagnostic and bypass
  probes are labelled.
- `slice` asks at most 4096 cells over one to three axes; an axis without values takes its
  field's whole registered domain, which must be enumerated. A slice is `closed` only when every
  axis covers its domain: otherwise a refused cell is not refuted elsewhere.
- `why` reports the state of one request, the generator's message, the inventoried rule of each
  refusal, any type mismatch, the released answer, and the stored witnesses that bind the
  requested values. A value outside its field's registered domain is `unprobed` and not asked;
  a registered value written with another type is asked, and refused for its type.
- `parity` reloads sampled answers inside their whole logic file: an accepted answer's patch
  must derive the same witness, a refusal must fail there too, and an answer refused because a
  patch would not load as derived is checked by reloading both the request and the patch.
- A witness is a complete assignment, and `validate` enforces it: every slot requests, and
  every accepted slot binds, each field that has a default; the witness identifiers are
  recomputed from the columns; the attestation agrees with the slot states; and the row index
  decodes to rows that select slots of the section.
- A row key keeps every component the file stores. Rows of one file may differ in width, and
  a size beyond 2**53 - 1 is refused instead of rounded.
- `structural_parameters.json` annotates fields with labels, descriptions and probe policies.
  It does not decide which fields exist.
- A state key the file stores and the generator's sources never name is a `carried/*` field of
  that file. A key nothing explains is `unclassified/*`, and the tests fail on it.

Tests fail when the catalog and the generator drift apart: a registered key, a
matrix-instruction key or a default without a field, a list that does not round-trip type for
type, a field without a lane, a capability key read without a field, a module that refuses a
solution outside the rule inventory, or a `reject()` call missing from it. The default star of
each fixture and one slice are goldens under `tests/goldens/`, keyed by the fingerprint of the
generator's sources: any change to those sources fails them until the tests are rerun with
`KINTSUGI_UPDATE_GOLDENS=1` and the result is reviewed and committed.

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
- A legal structural candidate is one that TensileLite's library loader accepts and derives
  as planned. Nothing here assembles the kernel, runs it or times it: rebuild the library
  and test it.
- Structural candidates change one parameter of one kernel. They are the values next to the
  stored one, not a search of the parameter space.
- The runtime keeps the original settings if the overlay does not match the selected kernel,
  problem or device.
