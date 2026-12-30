# Planner overview

This page introduces the TensileLite half of Kintsugi, the package `tensilelite.Kintsugi`. It
names the parts of the package, shows a quick start and states what the package's verdicts
mean. Read it before the other planner pages, or when you call the planner from Python.

## What the planner does

Kintsugi proposes edits to the kernels that a tuned hipBLASLt library already selects. The
planner is the generator side of that work. It loads a logic file the way library creation
does, replays each edit through TensileLite's solution generator and writes the result as
JSON. TensileLite itself decides whether an edit is legal.

The planner runs on the CPU. It never builds, launches or times a kernel. The utility in
`projects/hipblaslt/utilities/kintsugi` does the rest. It writes logic patches, times runtime
edits with `hipblaslt-bench` and holds the viewers, the evidence producers, the advisor and the
MCP server. Rebuilding the library after a patch is left to you. [Overview](../overview.md)
describes the utility and how the two halves fit.

## The parts

| Part | Entry point | What it does | Page |
| --- | --- | --- | --- |
| Launch planner | `python3 -m tensilelite.Kintsugi LOGIC`, `plan_candidates` | Proposes one launch override per runtime-tunable parameter for each exact row. For a kernel that stores an automatic `GlobalSplitU` it names the split an edit starts from | [Launch planner](launch-planner.md) |
| Structural planner | `plan_structure`, `evaluate_edit` | Replays edits of stored kernel state that no launch can override. Such an edit means patching the logic file and rebuilding | [Structural planner](structural-planner.md) |
| Parameter space | `python3 -m tensilelite.Kintsugi space`, the `space` package | Describes the generator's whole configuration space, places the kernels of a logic file or a tuning config in it, and answers questions about single kernels. It plans nothing | [Planner parameter space](parameter-space.md) |

The launch planner reads its parameters from
[`tunable_parameters.json`](../../../../tensilelite/tensilelite/Kintsugi/tunable_parameters.json)
and the structural planner from
[`structural_parameters.json`](../../../../tensilelite/tensilelite/Kintsugi/structural_parameters.json).
[Adding a parameter](adding-a-parameter.md) shows how to extend either table.

The two planners start from the loader,
[`logic_loader.py`](../../../../tensilelite/tensilelite/Kintsugi/logic_loader.py), which reads
a logic file as library creation does. They replay edits of the loaded solutions and write a
plan. The parameter space reads a logic file the same way for its witnesses and its oracle.
Its catalog needs only an architecture, and it can place the permutations of a tuning config
without a logic file.

## Quick start

You need Python 3.10 or later, an importable `rocisa` and the ROCm compiler (`amdclang++`). The
loader asks the compiler about the `ArchitectureName` of the logic file, so no matching GPU is
needed. The logic file must be inside this Git checkout. Run these commands from the repository
root.

```sh
cd projects/hipblaslt/tensilelite
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml

python3 -m tensilelite.Kintsugi "$logic" --compute-units 304 --target WorkGroupMapping=4
python3 -m tensilelite.Kintsugi space why --logic "$logic" --slot 0 --set PrefetchGlobalRead=3
```

The first command prints four independent edits for the two exact rows of the file. For row 0
it proposes `GlobalSplitU` 2 to 1, and separately `WorkGroupMapping` 8 to 4. The second command
prints a `why` record. The request is `refused`. The record holds the generator's message,
`Kernel Uses 148992 > 65536 bytes of LDS`, and the `reject()` call in `Solution.py` that
decided it.

Each command takes a second or two. JSON goes to stdout, or to a file with `-o FILE`. The
generator's own output goes to stderr.

## The documents

The planner writes plans and space documents and reads two parameter tables. Each of them is
a JSON document that names its schema.

| Schema | What the document is for |
| --- | --- |
| `kintsugi.candidates/1` | The launch planner's plan of one logic file. It holds the proposed launch overrides with the generator's verdict on each, and the rows it could not plan |
| `kintsugi.structure/1` | The structural planner's plan of one logic file. It holds each selected kernel's structural parameters, the candidate values next to each stored value and the verdict on each candidate |
| `kintsugi.structural-edit/1` | The verdict on one requested structural edit of one stored solution |
| `kintsugi.space/1` | The parameter space. A full document has a catalog, witnesses, query answers and evidence. Each query command prints a single record of the same schema |
| `kintsugi.tunable-parameters/1` | The table of runtime-tunable parameters |
| `kintsugi.structural-parameters/1` | The table of structural parameters |

The page of each part explains what its document records. The
[generated reference](../api-reference.md) lists every schema and the module that defines it.
The planner writes its documents as sorted JSON with two-space indentation and a final newline.
A non-finite number is an error. One result names no schema, which is the report of the `space`
command `parity`.

## Use the planner from Python

Import the public names from `tensilelite.Kintsugi`. A name loads its module on first use, so
the parameter tables import without the kernel generator. The `space` package works the same
way, and its `schema` and `evidence` modules need only the standard library. The utility relies
on this to read documents on a machine that has no `rocisa`.

This example runs from `projects/hipblaslt/tensilelite`, like the quick start.

```python
from tensilelite.Kintsugi import plan_candidates, tunable_parameters

plan = plan_candidates("tensilelite/Kintsugi/tests/fixtures/gfx942.yaml", compute_units=304)
print(sorted(tunable_parameters()))
```

The generator keeps process-wide state, such as its global parameters and its ISA table.
[`generator.py`](../../../../tensilelite/tensilelite/Kintsugi/generator.py) holds what a
derivation needs of that state. A caller holds the module's lock while it derives. Inside the
lock, `generator_state()` resets the generator's globals for the derivation and then puts the
caller's values back. The module imports the generator only when one of its functions runs.

The [generated reference](../api-reference.md) has every function with its signature and
docstring.

## What a verdict means

`legal` and `accepted` mean that TensileLite derived a valid kernel. Nothing in this package
assembles, runs or times that kernel. Measure a launch override against the incumbent with the
utility. Rebuild the library before you measure a structural edit.

- `runtime_expressible` says that the solution advertises support for a launch override. It
  does not prove that the launch succeeds or is faster.
- A derivation trace records the reads and writes it observed. It does not cover every path
  through the generator.
- Structural candidates change one parameter of one kernel to the values next to the stored
  one. They are not a search of the space.
- The oracle of the parameter space loads one solution alone. Its `parity` command measures how
  far those answers hold for whole files.
- The runtime keeps the original settings when an overlay does not match the selected kernel,
  the problem or the device.

## Tests

Run the planner suite from `projects/hipblaslt/tensilelite`.

```sh
python3 -m pytest -q tensilelite/Kintsugi/tests
```

`tox -e kintsugi` runs the same suite in its own environment. That environment does not
install Origami's Python package, so the tests that need the package skip there. The
runner of both Kintsugi suites, `utilities/kintsugi/scripts/run-tests.sh --coverage`, measures
the coverage of this package. TensileLite's own coverage environments leave it out.

Without a built `rocisa` the suite still collects. A test module that imports the generator at
module level is then one skipped test. Name such a module in `GENERATOR` in
[`tests/conftest.py`](../../../../tensilelite/tensilelite/Kintsugi/tests/conftest.py). A test
checks that the table matches the modules that fail to import without `rocisa`.
[Testing](../testing.md) describes the markers, the runner for both suites and the coverage
check.

## Related pages

- [Launch planner](launch-planner.md) describes the proposals and the legality replay.
- [Structural planner](structural-planner.md) describes how a structural edit is replayed.
- [Planner parameter space](parameter-space.md) defines the space document and its queries.
- [Adding a parameter](adding-a-parameter.md) shows how to extend the two tables.
- [Overview](../overview.md) describes the utility that uses this package.
- [API reference](../api-reference.md) explains the generated lists of functions, commands and
  schemas.
