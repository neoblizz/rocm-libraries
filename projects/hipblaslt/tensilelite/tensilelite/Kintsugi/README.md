# Kintsugi planner

Kintsugi proposes edits to the kernels that a tuned hipBLASLt library already selects, and
asks TensileLite itself whether each edit is legal. This package, `tensilelite.Kintsugi`, is
the generator side. It loads a logic file as library creation does, replays edits through the
solution generator and writes JSON. It runs on the CPU and never builds, launches or times a
kernel.

The [hipBLASLt Kintsugi utility](../../../utilities/kintsugi/README.md) holds the rest. It has
the command line, the measurements with `hipblaslt-bench`, the viewers, the advisor and the MCP
server.

## Quick start

You need Python 3.10 or later, an importable `rocisa` and the ROCm compiler (`amdclang++`). The
logic file must be inside this Git checkout. Run these commands from the repository root.

```sh
cd projects/hipblaslt/tensilelite
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml

python3 -m tensilelite.Kintsugi "$logic" --compute-units 304 --target WorkGroupMapping=4
python3 -m tensilelite.Kintsugi space why --logic "$logic" --slot 0 --set PrefetchGlobalRead=3
```

The first command plans launch overrides for the exact rows of the file and prints a
`kintsugi.candidates/1` document. The second asks the generator about one stored kernel and
prints why it refuses the value. JSON goes to stdout, or to a file with `-o FILE`.

From Python, import the public names from the package.

```python
from tensilelite.Kintsugi import evaluate_edit, plan_candidates, plan_structure
```

## Documentation

The documentation of both halves of Kintsugi is one set of pages under
[`utilities/kintsugi/docs`](../../../utilities/kintsugi/docs/index.md). These pages cover this
package.

| Page | What it covers |
| --- | --- |
| [Planner overview](../../../utilities/kintsugi/docs/planner/overview.md) | The parts of the package, its documents and what a verdict means |
| [Launch planner](../../../utilities/kintsugi/docs/planner/launch-planner.md) | How launch overrides are proposed and checked, and which split an edit of an automatic `GlobalSplitU` starts from |
| [Structural planner](../../../utilities/kintsugi/docs/planner/structural-planner.md) | How an edit of stored kernel state is replayed through library creation |
| [Planner parameter space](../../../utilities/kintsugi/docs/planner/parameter-space.md) | The space document, the request states, the queries, evidence and parity |
| [Adding a parameter](../../../utilities/kintsugi/docs/planner/adding-a-parameter.md) | How to add a runtime-tunable or a structural parameter |
| [API reference](../../../utilities/kintsugi/docs/api-reference.md) | The generated reference of functions, commands and schemas, and how to build it |

## Tests

Run the planner suite from `projects/hipblaslt/tensilelite`.

```sh
python3 -m pytest -q tensilelite/Kintsugi/tests
```

[Testing](../../../utilities/kintsugi/docs/testing.md) describes what the tests need and how to
run both Kintsugi suites together.
