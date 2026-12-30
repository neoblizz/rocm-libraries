# Kintsugi planner

Kintsugi proposes edits to the kernels a tuned hipBLASLt library already selects, and asks
TensileLite itself whether each edit is legal. This package is the generator side: it loads a
logic file as library creation does, replays edits through the live solution generator and
writes JSON. It runs on the CPU and never builds, launches or times a kernel. The
[hipBLASLt Kintsugi utility](../../../utilities/kintsugi/README.md) writes logic patches and
times runtime edits with `hipblaslt-bench`; rebuilding the library after a patch is left to the
user. The utility also holds the viewers, the evidence producers, the advisor and the MCP server.

## Parts

| Part | Entry point | What it does |
| --- | --- | --- |
| Launch planner | `python3 -m tensilelite.Kintsugi LOGIC`, `plan_candidates` | One launch override per parameter per exact row, from [tunable_parameters.json](tunable_parameters.json). |
| Structural planner | `plan_structure`, `evaluate_edit` | Stored kernel state a launch cannot override, from [structural_parameters.json](structural_parameters.json). An edit means patching the logic file and rebuilding. |
| Parameter space | `python3 -m tensilelite.Kintsugi space ...`, package `space/` | The generator's whole configuration space, the kernels of a file or tuning config inside it, and the oracle's answers about them. Plans nothing. |
| Native helper | `native/`, module `_tensilelite_gsu` | The runtime's automatic `GlobalSplitU` calculation, for incumbents that store `GlobalSplitU: -1`. |

```text
logic YAML -> loader -> legality replay -> launch planner ------> kintsugi.candidates/1
                 |                    \--> structural planner --> kintsugi.structure/1
                 |
                 +-----> space: catalog, witnesses, oracle ----> kintsugi.space/1
```

## Quick start

You need Python 3.10 or later, an importable `rocisa` and the ROCm compiler (`amdclang++`).
The loader asks the compiler about the file's `ArchitectureName`, so no matching GPU is needed.
The logic file must sit inside this Git checkout. From the repository root:

```sh
cd projects/hipblaslt/tensilelite
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml

python3 -m tensilelite.Kintsugi "$logic" --compute-units 304 --target WorkGroupMapping=4
python3 -m tensilelite.Kintsugi space why --logic "$logic" --slot 0 --set PrefetchGlobalRead=3
```

The first command prints four independent edits for the file's two exact rows. For row 0 it
proposes `GlobalSplitU` 2 to 1 **or** `WorkGroupMapping` 8 to 4. The second prints a `why`
record: the request is `refused`, with the generator's message
(`Kernel Uses 148992 > 65536 bytes of LDS`) and the `reject()` site in `Solution.py` that
decided it. Each takes a second or two. JSON goes to stdout or `-o FILE`; generator chatter goes
to stderr.

## Launch planner

The planner targets each tunable parameter's `neutral` value, or its `alternative` when the
incumbent is already neutral, and omits unchanged values. `--target` replaces that proposal for
one parameter; it does not filter out the others.

| Argument | Meaning |
| --- | --- |
| `LOGIC` | Logic file inside this Git checkout. |
| `--compute-units N` | Device CU count, used only when the file has no `CUCount`. |
| `--target NAME=VALUE` | Integer target for one parameter. Repeat for different names. |
| `-o FILE`, `--output FILE` | Write UTF-8 JSON to a file instead of stdout. |

`legal` means TensileLite derived a valid kernel with the value unchanged.
`runtime_expressible` means the solution advertises support for the override. Only
`ExactLogic` rows produce candidates.

### Automatic splits and the native helper

For `GlobalSplitU: -1`, the planner calls the C++ calculation behind
`ContractionSolution::calculateAutoGSU`. It records the effective split as `from` and
`[-1, from]` in `derived_changes.AutoGSU`. Without a CU count or the helper, the row is listed
in `unresolved` instead of guessed.

The helper builds with rocisa. With an older rocisa, build it alone (CMake 3.25 or later, a
C++17 compiler, Python development headers, nanobind):

```sh
build=$(mktemp -d)
cmake -S tensilelite/Kintsugi/native -B "$build" -DPython_EXECUTABLE="$(command -v python3)"
cmake --build "$build"
cmake --install "$build" --prefix "$build/install"
export PYTHONPATH="$build/install${PYTHONPATH:+:$PYTHONPATH}"
```

## Structural planner

```python
from tensilelite.Kintsugi import evaluate_edit, plan_structure

logic = "tensilelite/Kintsugi/tests/fixtures/gfx942.yaml"
plan = plan_structure(logic)                                  # kintsugi.structure/1
verdict = evaluate_edit(logic, 0, {"PrefetchGlobalRead": 1})  # kintsugi.structural-edit/1
```

**The oracle is library creation.** A logic file stores each solution's derived state, and
library creation derives it again from the stored fields. For each candidate the planner sets
the new value in the stored entry and loads that entry alone, in a copy of its file, through
`LibraryIO.parseLibraryLogicData`. A field the file does not store is derived afresh, as a
rebuild would. A candidate is

- **refused** when the load fails or invalidates the solution. `reject_reasons` holds the
  generator's messages, recovered by tracing the same derivation, for example
  `Kernel Uses 74240 > 65536 bytes of LDS`.
- **left out** when the generator replaces the value or derives the stored kernel again.
- **legal** otherwise, after one more load from exactly the fields a patch would store: if
  that derives a different kernel, the file cannot hold the edit and it is refused. A legal
  candidate lists the stored fields to rewrite (`changes`), fields the kernel no longer has
  (`removed`), the derived `quantities` that changed (`MacroTile0`, `MacroTile1`, `DepthU`,
  `NumThreads`, `LdsNumBytes`, `LoopIters`) and whether the binary changes
  (`kernel_changed`).

`lds` holds the LDS bytes used against the device limit, also for a candidate refused for
outgrowing it. A solution that cannot be replayed alone (it fails to load on its own, has a
type library creation refuses, or loads differently alone than in its file) gets a `reason`
and no candidates.

**Companions.** Some stored values, such as vector widths, are choices the generator makes
itself when given its automatic value. When an edit is refused with them held, the planner
releases them; if the generator then accepts, the candidate is legal with a `closure` naming
each companion's old and new value, and `pinned_reject_reasons` says why the edit failed
alone. Matrix-instruction fields (`MIWaveTile`, `MIWaveGroup`, the instruction and the keys
its conversion writes) are never released. `DepthU` can be. `MIWaveTile` and `MIWaveGroup` are
edited through `matrixInstructionToMIParameters`, so the stored `WorkGroup` always follows.

Candidate values follow each parameter's `neighbors` policy:

| Policy | Candidates |
| --- | --- |
| `registry` | Every other value TensileLite registers for the architecture |
| `adjacent` | The nearest registered value on each side of the stored one |
| `scale` | Half, three quarters, one and a half and twice the stored value, where registered |
| `wave_tile`, `wave_group` | One step along M or N: halved, minus one, plus one, doubled; the group also swapped and reshaped at the same thread count |
| `none` | None proposed; still editable through `evaluate_edit` |

## Parameter space

`space/` describes the generator's configuration space and places the kernels of a logic file,
or the permutations of a tuning config, inside it. A **witness** is one complete assignment
that a named generator entry point accepted; it is the only object that asserts legality.

| Module | Holds |
| --- | --- |
| `schema.py` | The `kintsugi.space/1` contract: typed values, identities, request states, `support`, `light`, `region` and `validate`. Standard library only. |
| `catalog.py` | Every field, generated from the generator: registered parameters, matrix-instruction keys, problem type and internal support defaults, keys the derivation assigns, capability keys it reads, launch quantities. |
| `rules.py` | The refusal sites, read from the generator's syntax tree: `reject()` calls, `Valid = False` writes and raises. |
| `activate.py` | The witnesses of a logic file (`logic-load` profile). |
| `config.py` | The region and witnesses of a tuning config (`benchmark-config` profile). |
| `probe.py` | The default probe set of one kernel. |
| `query.py` | The oracle of one accepted witness and its three queries: `moves`, `slice`, `why`. |
| `parity.py` | Checks isolated answers against whole-file reloads. |
| `copies.py` | Reads per state copy during one derivation, for `reads` evidence. |
| `evidence.py` | The evidence section: record kinds, attachment and validation. Standard library only. |
| `gates.py` | The measurements behind two design defaults (per-copy reads, rule mapping). |

### Commands

Every command prints JSON to stdout, or writes it atomically with `-o FILE`.

| Command | Input | Prints |
| --- | --- | --- |
| `catalog --arch A` | an architecture | The catalog: fields, domains, lanes and rules |
| `witnesses` | `--logic F`, or `--config F --arch A [--problem N] [--group N] [--permutation N ...]` | A document with the catalog and every witness. `--reads` and `--evidence FILE` attach evidence (logic files only). |
| `light` | `--logic F --slot N [--row R]`, or a config with exactly one `--permutation` | Every value one kernel binds; a row adds the launch sizes |
| `region` | `--config F --arch A [--problem N] [--group N]` | Per field, the values an unexpanded config requests and how many permutations request each |
| `moves` | `--logic F --slot N [--field P] [--complete]` | The star: one request per probe, its state, and the moves |
| `slice` | `--logic F --slot N --fields P[,Q[,R]] [--values P=V1,V2] [--set P=V]` | Every combination of one to three axes, at most 4096 cells |
| `why` | `--logic F --slot N --set P=V ...` | One request: state, messages, rules, released answer, support |
| `parity` | `--logic F ...` (repeatable) | A parity report, without a `schema` field (the utility's `space parity` tags it `kintsugi.space-parity/1`) |

`--problem` and `--group` default to 0. `--values` and `--set` take JSON values, so `true` and
`1` differ. `moves`, `slice` and `why` accept `--parity-report REPORT` to hide answers in every
stratum that report found a disagreement in. `parity` takes `--per-stratum N` (default 200),
`--per-type N` (2000), `--kernels N`, `--budget SECONDS` and `--seed` (0). It exits 0 when the
measurement is complete and agrees, 1 on a disagreement, 3 when incomplete; every command exits
2 on an invalid invocation.

```sh
python3 -m tensilelite.Kintsugi space witnesses --logic "$logic" -o space.json
python3 -m tensilelite.Kintsugi space slice --logic "$logic" --slot 0 \
    --fields DepthU,1LDSBuffer --values DepthU=32,64
python3 -m tensilelite.Kintsugi space region \
    --config tensilelite/Kintsugi/tests/fixtures/config_gfx942.yaml --arch gfx942
```

The utility renders these documents in its viewers; their visual language is in
[DESIGN.md](../../../utilities/kintsugi/DESIGN.md).

### Document

A `kintsugi.space/1` document has exactly four sections:

- `catalog`: the fields of one architecture. A field id is `namespace/name`, for example
  `solution/DepthU`. A key a file stores that the generator's sources never name is a
  `carried/*` field of that file; a key nothing explains is `unclassified/*`.
  `structural_parameters.json` adds labels and probe policies but never decides which fields
  exist.
- `witnesses`: one section per source. A section names its `profile` (`logic-load` or
  `benchmark-config`) and `scope` (`full` when each slot was derived inside its whole file). A
  logic-load section holds every slot, selected by a row or not, as columns: requested and
  effective values, where each request came from, type mismatches, and a row index that keeps
  every component of every row key.
- `queries`: `moves`, `slice` and `why` records, answered in `isolated` scope.
- `evidence`: properties of witnesses, never new witnesses (see below).

`moves`, `slice` and `why` print a single query record and `light` and `region` a record of
their own kind; each names the schema.

Values are typed: `True` is not `1`, floats and versions are tagged, an integer beyond
2**53 - 1 is written as text, and absence is recorded by the column, never as a value.

### Request states

Every request asked of the oracle ends in exactly one state:

| State | Meaning |
| --- | --- |
| `accepted` | The generator derived a valid kernel. The answer is a move. |
| `refused` | The generator invalidated it, or library creation would refuse a value's type. Reasons name the inventoried rules; a type refusal names the expected type and no rule. |
| `normalized` | The generator replaced the value with another. Never a move. |
| `indeterminate` | Nothing certified it: the request sets or carries `NoReject` or names a handwritten kernel (decided before anything else is asked), the derivation raised an exception no inventoried rule raises, a registered value written with another type was accepted or normalized, or its stratum is quarantined. |
| `unprobed` | Not asked: a value outside the field's registered domain for the architecture. |

### Queries

A query starts from one accepted witness and pins some stored values to others. The **fixed**
answer holds every other stored input. When it refuses, the oracle asks once more with the
companions the generator derives from the request released (never a matrix-instruction field)
and keeps that **released** answer beside the refusal with its `closure`. Only an accepted
answer is a move. A move names its base and result witnesses, request, `mode`, closure, stored
changes and removals, the launch quantities it changes, a patch of `set` and `remove`
operations, and the other slots of the file that already store its result. Answers are cached
per context, stored inputs and typed request.

- `moves` asks the default probes of every field: every other value of a small domain; for a
  large one, the values in use, the neighbours of the kernel's value and the extremes. Default
  probes never set a bypass flag and set a diagnostic field only back to its neutral value.
  `--complete` asks every other registered value of the enumerated fields; without `--field`
  it skips bypass fields and the non-neutral values of diagnostic fields. Per field, coverage
  counts the kernel's own value as accepted, so the five states add up to the domain.
- `slice` pins every axis in every cell, the kernel's own values included, and reports the
  fixed answer as each cell's `state`, with the released answer beside it. An axis without
  `--values` takes its whole registered domain. A slice is `closed` only when every axis covers
  its whole domain and no cell is indeterminate or unprobed; only then is a refused cell refuted.
- `why` asks one request and adds the generator's message, the rule behind each refusal, any
  type mismatch, the released answer, and the stored witnesses that bind the requested values.

### Evidence

An evidence record is `{id, subject, scope, kind, payload, producer, source_digest}` about a
witness, a request, a move, an invocation (a witness launched on one row and device), an
ordered comparison of two invocations, the catalog, or nothing (`unbound`). The kinds are
`alias`, `forecast`, `measurement`, `model-reads`, `move`, `reads`, `refusal`, `runtime` and
`unbound`. Here, `witnesses --reads` attaches `reads` records (what each kernel's returned state
copy read) and `--evidence FILE` attaches saved records; the utility produces forecasts and
measurements. Attaching evidence never changes a byte of the other sections.

### Parity

The oracle loads one solution alone; library creation loads the whole file. `parity` samples
answers, stratified by library type, layout and move class and balanced over accepted, refused
and normalized, and replays each inside its whole file. An accepted move's patch must derive
the same witness, a normalized answer the witness it named, and a refusal must fail there too.
A reload that fails for a reason no rule decided is indeterminate, never an agreement. One
disagreement quarantines its stratum, and every shortfall is reported.

### Guarantees enforced by tests

- `validate` checks that each witness is complete (every slot requests, and every accepted
  slot binds, each defaulted field), that identifiers match their content, that slot states
  agree with the attestation, that row keys decode to slots of the section, and that each
  query's moves are exactly its accepted answers.
- The catalog fails its tests when it drifts from the generator: a registered or
  matrix-instruction key or default without a field, a registered list that does not round-trip
  type for type, a field without a lane, a capability key read without a field, a module that
  refuses a solution outside the rule inventory, or a `reject()` call missing from it. The
  fixtures may hold no `unclassified/*` field.
- The default star of each fixture and one slice are goldens under `tests/goldens/`, keyed by
  a fingerprint of the generator's sources. Any change to those sources fails them until the
  tests are rerun with `KINTSUGI_UPDATE_GOLDENS=1` and the new golden is reviewed and
  committed.

## Python API

Import from `tensilelite.Kintsugi`. Names load their modules on first use, so
`tunable_parameters` works without the generator.

| Name | Result |
| --- | --- |
| `plan_candidates(path, *, compute_units=None, targets=None)` | `kintsugi.candidates/1`. `targets` maps names to integers. |
| `plan_structure(path)` | `kintsugi.structure/1`. |
| `evaluate_edit(path, solution_index, edits)` | `kintsugi.structural-edit/1` for one edit of one stored solution; `edits` is replayed as a whole. |
| `check_patched(data, solution_index, expected)` | Loads patched logic bytes as library creation does; raises `ValueError` unless the solution stays valid and derives every expected value. |
| `load_logic(path)` | The live library and solutions, file defaults applied. |
| `LegalityChecker(solution).evaluate(name, value)` | A `LegalityVerdict`. Construction raises `UnsupportedIncumbent` if the solution cannot be checked. |
| `trace_derivation(state, *, enabled=True, reads=True)` | Context manager yielding a tracked state and its `DerivationTrace`; installs no process-wide hook. |
| `solution_fingerprints(path, *, code_objects=None)` | One `Fingerprint` per solution; code object paths are keyed by slot. |
| `fingerprint_groups(fingerprints, dominance=None)` | Groups of solution IDs sharing a code object, active signature or dominance key. |
| `tunable_parameters()`, `tunable_parameter(name)` | The launch table, or one `TunableParameter`. |
| `structural_parameters()`, `structural_parameter(name)` | The structural table, or one `StructuralParameter`. |
| `canonical_json(document)` | Sorted, two-space JSON with a final newline; non-finite numbers are errors. |

`tensilelite.Kintsugi.space` exports `activate`, `activate_config`, `build_catalog`, `light`,
`region`, `support`, `strokes`, `classify`, `rule_inventory`, `consumed_records`, `attach`,
`strip_evidence`, `validate_evidence`, `forecast_text` and `SCHEMA`, the document's schema
name. `schema` and `evidence` import without the generator.

`tensilelite.Kintsugi.generator` holds what a derivation needs of the generator's process
state: `LOCK`, which a caller holds while it derives; `generator_state()`, which resets
TensileLite's global parameters, ISA list and ISA data and puts the caller's back;
`rejections()`, which collects the generator's own reasons for a refusal; and
`build_solution(request, assembler, debug, capabilities, outcome)`, which derives one solution
as a benchmark step does. The last two belong inside a session. `logic_loader.toolchain(arch)`
probes an architecture. The module imports the generator only when one of these runs.

## Documents

| Schema | Written by |
| --- | --- |
| `kintsugi.candidates/1` | Launch planner |
| `kintsugi.structure/1` | `plan_structure` |
| `kintsugi.structural-edit/1` | `evaluate_edit` |
| `kintsugi.space/1` | `space` commands but `parity`: documents, query records, `light` and `region` records |
| `kintsugi.tunable-parameters/1` | [tunable_parameters.json](tunable_parameters.json) |
| `kintsugi.structural-parameters/1` | [structural_parameters.json](structural_parameters.json) |

### `kintsugi.candidates/1`

| Field | Meaning |
| --- | --- |
| `arch`, `compute_units`, `problem_type` | File architecture, CU count or null, serialized problem type. |
| `source` | Repository-relative logic path and SHA-256, Git revision, `tensilelite_dirty`, library type, `legality_scope: generator_only`, `edit_id_scheme: logic-row-v1`. |
| `edits` | Independent edits in exact-row and table order: problem, incumbent ID and names, parameter, `from`, `to`, `direction`, `runtime_expressible`, `legal`, `reject_reasons`, `derived_changes`, active signature and code object digest. |
| `unresolved` | Rows whose proposal could not be reconstructed, with a reason. |
| `equivalence` | Groups for inspection, **not** proof that kernels are interchangeable. |

`exact_index` and `solution_index` are zero-based positions in the file, not installed indices.
An edit `id` is the SHA-256 of the canonical object of `logic_sha256`, `exact_index`,
`solution_index`, `param`, `from` and `to`: it names the proposal, not a measurement.
`tensilelite_dirty` covers tracked and untracked, non-ignored changes to TensileLite's sources
and build definitions; the logic file is hashed separately.

### `kintsugi.structure/1`

| Field | Meaning |
| --- | --- |
| `arch`, `compute_units`, `problem_type`, `source` | As above; `source` adds `logic_format` (`dict` or `list`) and `structure_id_scheme: logic-solution-v1`. |
| `rows` | Every exact row with its problem and selected solution. |
| `groups`, `quantities`, `parameters` | The structural table: group labels, derived quantities, and each parameter's label, description, policy and registered values. |
| `solutions` | One entry per selected solution: its rows, `quantities`, `lds`, `companions`, and per parameter the `stored` value and its `candidates`. A `reason` says why a solution, or a parameter, was not replayed. |

A candidate `id` is the SHA-256 of `logic_sha256`, `solution_index`, `param`, `from` and `to`.
`kintsugi.structural-edit/1` holds the same candidate fields for one requested edit, with its
`source`.

## Adding a parameter

**Launch parameter.** For a launch argument the generator, bench and runtime already support,
add one entry to [tunable_parameters.json](tunable_parameters.json): name, label, description,
`support_flag`, `range`, `neutral`, `alternative`, `automatic` (or null), `directional`,
`cache_column`, `bench_option` and the `runtime` field names. List incompatible problem-type or
internal-support flags under `blocked_by`. Set `automatic_resolver` only if a registered
resolver recovers the unedited launch value; otherwise automatic incumbents stay unresolved.
The table is read by the planner, the utility and the C++ runtime build.

**Structural parameter.** Add one entry to
[structural_parameters.json](structural_parameters.json): TensileLite name, unique short
label, group (`geometry`, `memory`, `scheduling`, `dispatch`), one-sentence description and
`neighbors` policy. The name must be stored solution state with values registered in
`validParameters`, and must not be runtime-tunable; loading the table fails otherwise. Check on
a shipped logic file that the plan refuses and accepts what you expect.

## Tests

Run the planner suite from `projects/hipblaslt/tensilelite`.

```sh
python3 -m pytest -q tensilelite/Kintsugi/tests
```

`tox -e kintsugi` runs the same suite in its own environment, and `tox -e coverage-unit` counts
it toward TensileLite's coverage floors.

Without a built `rocisa` the suite still collects. A test module that imports the generator is
then one skipped test, and `-m "not generator"` selects the tests that run without it. The
tests that read a shipped logic file carry `shipped_logic`. The
[utility's guide](../../../utilities/kintsugi/README.md#tests) describes the markers. Name a
new test module that imports generator code at module level in `GENERATOR` in
`tests/conftest.py`; a test checks that the table matches what imports without `rocisa`.

### CPU workloads and coverage

From `projects/hipblaslt`, use the [CPU runner](../../../utilities/kintsugi/scripts/run-tests.sh)
to run both suites. Pass `tensilelite` or `utility` for one suite. For example, the following
commands run the fast tests, a focused planner selection and the complete coverage check.

```sh
utilities/kintsugi/scripts/run-tests.sh --fast
utilities/kintsugi/scripts/run-tests.sh tensilelite -- -k parity
utilities/kintsugi/scripts/run-tests.sh --coverage
```

Without options the runner executes each test once. It runs `timing` and `resource` tests
first, serially and without tracing. Use `slow` for cases taking at least 30 seconds on
the reference CPU. A parametrized test such as the MX library build can carry the mark
for its whole family. The remaining tests form the fast group. Select one
group with `--timing`, `--slow` or `--fast`. A plain pytest selection after `--` runs once.
With a group flag, the runner intersects a pytest `-m` expression with that group.

Install the utility's `test` extra for pytest-cov and parallel workers. With pytest-xdist
the runner uses up to eight workers within the CPU allocation. It distributes slow
utility tests individually, with or without coverage, so library builds can run in
parallel. It also distributes fast utility tests individually unless you use
`--coverage`. Under coverage, each fast utility file runs on one worker to reuse
expensive module fixtures. TensileLite tests always run by file.
Set `KINTSUGI_TEST_WORKERS` to override the count or to `1` for serial runs.
`KINTSUGI_TEST_TIMEOUT` sets a time limit in seconds per suite, shared across its groups.
Focused pytest invocations and `--timing` default to 1,800 seconds. Allowing for real
library builds, the other runs default to 7,200 seconds, or 21,600 under coverage.

For full coverage provide built rocisa, the shipped logic tree, origami-score and Chromium
as described in the [utility test setup](../../../utilities/kintsugi/README.md#tests).
Each run starts with an empty coverage database. It measures Python in both trees, including
subprocesses and the launcher, and omits the tests themselves. The full check requires
**more than 95%** of executable lines and **more than 95%** of branch exits, before rounding.
Request one suite, `--fast --coverage` or `--slow --coverage` for a partial report. Set
`KINTSUGI_COVERAGE_JSON` to save the report to a file. Each requested group must select
at least one test, including when you pass an additional pytest filter.

`KINTSUGI_TEST_NO_SKIP=1` fails a selected test that skips for a known prerequisite.
Coverage enables this by default. Use `KINTSUGI_TEST_NO_SKIP=all` to fail on every skip
when the host provides all prerequisites, including user and mount namespaces.
`KINTSUGI_TEST_REQUIRE=generator,shipped_logic` requires at least one selected test for
each named marker.

## Limits

- `legal` and `accepted` mean TensileLite derived a valid kernel. Nothing here assembles, runs
  or times it, and `runtime_expressible` does not prove the launch succeeds or is faster:
  rebuild the library and measure.
- A derivation trace records the reads and writes it observed, not every path through the
  generator.
- Structural candidates change one parameter of one kernel, to the values next to the stored
  one. They are not a search of the space.
- Oracle answers are isolated: one solution loaded alone. `parity` measures how far that holds
  for whole files.
- A slice asks at most 4096 cells. A config region counts at most 65536 combinations of group
  entries; a larger config is refused.
- The runtime keeps the original settings if an overlay does not match the selected kernel,
  problem or device.
