# hipBLASLt Kintsugi

hipBLASLt picks a GEMM kernel for each problem from TensileLite logic files. A kernel has many
settings, and it is hard to tell whether another value of one setting is legal, faster or
neither without a rebuild and a GPU run.

Kintsugi answers that for the kernel hipBLASLt already selects, one parameter change at a time.
For each change it records the evidence the answer rests on. The evidence is TensileLite's own
verdict, a model's forecast or a GPU measurement.

- A change the runtime can apply at launch is timed against the unchanged kernel. A win becomes
  one row of an optional tuning-cache overlay.
- A change to the kernel itself is checked by the generator and written as a logic patch for you
  to rebuild and time.
- An advisor ranks the kernels for a problem type and writes logic files, which TensileLite's
  loader checks where the generator is installed. It can build a whole Origami library on the
  CPU, without GPU tuning. An agent reaches it over the Model Context Protocol.

Every result can be read as JSON or explored in an offline page.

## The parts

| Part | What it does | Page |
| --- | --- | --- |
| Runtime edits | Plans launch overrides, times them on a GPU and exports measured wins as an overlay | [Runtime edits](docs/runtime-edits.md) |
| Structural edits | Asks the generator whether a change to stored kernel state is legal and writes a checked logic patch | [Structural edits](docs/structural-edits.md) |
| Parameter space | Shows every field TensileLite knows and every stored kernel, and answers legality queries in an offline viewer | [Parameter space](docs/parameter-space.md) |
| Optimization graph | Shows why each edit was proposed, what stopped it, what was forecast and what was measured | [Optimization graph](docs/optimization-graph.md) |
| Advisor and MCP server | Finds, ranks and selects kernels for a problem type, as tools for an agent | [MCP server](docs/mcp-server.md) |
| Zero-shot libraries | Builds an Origami library for an architecture on the CPU, without GPU tuning | [Zero-shot overview](docs/zero-shot/overview.md) |
| TensileLite planner | The generator side, with candidate plans, structural replay and the parameter-space contract | [Planner overview](docs/planner/overview.md) |

## Quick start

From the repository root, with Python 3.10 or later, render the bundled example report. This
needs no GPU, compiler or installed Python package.

```sh
cd projects/hipblaslt/utilities
export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
python3 -m kintsugi graph --report kintsugi/tests/fixtures/viz/example.json --output example.json
```

Open `example.html` in a browser, or read the same graph from `example.json`. The hipBLASLt
benchmarks package installs the same command as `hipblaslt-kintsugi`.

`python3 -m kintsugi --help` lists the commands, and each command lists its options with
`--help`. [Getting started](docs/getting-started.md) covers the install, what each command needs
and how to plan a real logic file.

## Documentation

The documentation is a wiki under [`docs/`](docs/index.md). Start at the
[index](docs/index.md), which lists every page with a one-line summary.

| If you want to | Read |
| --- | --- |
| Understand the parts and how they fit | [Overview](docs/overview.md) |
| Install Kintsugi and run it for the first time | [Getting started](docs/getting-started.md) |
| Measure an edit on a GPU and export an overlay | [Runtime edits](docs/runtime-edits.md) |
| Try a change that needs a rebuild | [Structural edits](docs/structural-edits.md) |
| Let an agent find kernels or build a library | [MCP server](docs/mcp-server.md) |
| Build a library without GPU tuning | [Zero-shot overview](docs/zero-shot/overview.md) |
| Look up a command, an option, a tool or a schema | [API reference](docs/api-reference.md) |
| Use an overlay from a hipBLASLt application | [Using Kintsugi with hipBLASLt](../../docs/how-to/how-to-use-kintsugi.rst) |

The pages explain behavior and procedures. Lists of commands, options, tools, environment
variables and schemas are generated from the code. [`AGENTS.md`](AGENTS.md) says how the wiki is
kept current.

## Talks and presentations

[Talks and presentations](docs/talks.md) links two recorded videos and the slides of the
Kintsugi talk.

## Tests

From the repository root, the first line runs the utility suite and the second the planner
suite.

```sh
(cd projects/hipblaslt/utilities && PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}" python3 -m pytest -q kintsugi/tests)
(cd projects/hipblaslt/tensilelite && python3 -m pytest -q tensilelite/Kintsugi/tests)
```

[Testing](docs/testing.md) describes the markers, the runner for both suites and the coverage
check.
