# Overview

This page says what Kintsugi is for, names its parts and shows how they fit together. Read it
first if you are new to Kintsugi. The other pages assume the terms it introduces.

## The problem

hipBLASLt picks a GEMM kernel for each problem from TensileLite logic files. A kernel has many
settings, and it is hard to tell whether another value of one setting is legal, faster or
neither. Finding out by hand means editing a logic file, rebuilding the library and timing it,
often to learn that the generator refuses the value.

Kintsugi answers that question for the kernel hipBLASLt already selects, one parameter change at
a time. It keeps the selected kernel and proposes edits to it. For every edit it records the
evidence the answer rests on. The evidence is TensileLite's own verdict, a model's forecast or a
GPU measurement, and the three are never mixed.

## Two kinds of edit

A runtime edit is a launch override of the installed kernel on one exact problem size. Nothing is
recompiled. Kintsugi times the edited launch against the unchanged kernel on a GPU and exports a
measured win as one row of a tuning-cache overlay, which hipBLASLt replays when the application
asks for it. [Runtime edits](runtime-edits.md) describes the procedure.

A structural edit changes kernel state that a logic file stores, so it needs a rebuild. Kintsugi
asks TensileLite's generator whether the edit is legal, writes it as a checked logic patch and
leaves the rebuild and the timing to you. [Structural edits](structural-edits.md) describes the
procedure.

The two kinds are called the runtime tier and the compile-time tier in reports and in the
viewers.

## The parts

Kintsugi has two halves. The planner lives inside TensileLite, in
`projects/hipblaslt/tensilelite/tensilelite/Kintsugi`, because it calls the kernel generator.
The utility, in `projects/hipblaslt/utilities/kintsugi`, holds the command line, the
measurement, the viewers, the advisor and the MCP server. It imports the planner as
`tensilelite.Kintsugi`.

| Part | What it does | Implemented in | Page |
| --- | --- | --- | --- |
| Runtime tier | Plans launch overrides, forecasts them, times them and exports measured wins | [`cli.py`](../cli.py), [`bench_runner.py`](../bench_runner.py), [`cache_export.py`](../cache_export.py) | [Runtime edits](runtime-edits.md) |
| Compile-time tier | Replays structural parameters through the generator and writes a checked logic patch | [`structure.py`](../structure.py), [`logic_patch.py`](../logic_patch.py) | [Structural edits](structural-edits.md) |
| Parameter space | Shows every field TensileLite knows and every stored kernel, answers legality queries and renders an offline viewer | [`space/reader.py`](../space/reader.py), [`space_html.py`](../space_html.py) | [Parameter space](parameter-space.md) |
| Optimization graph | Shows why each edit was proposed, what stopped it, what was forecast and what was measured | [`graph.py`](../graph.py), [`graph_html.py`](../graph_html.py) | [Optimization graph](optimization-graph.md) |
| Advisor | Finds the logic files and kernels for a problem type, ranks them and writes logic YAML, which TensileLite's loader checks where the generator is installed | [`advisor/engine.py`](../advisor/engine.py) | [MCP server](mcp-server.md) |
| MCP server | Serves the advisor as tools for an agent over the Model Context Protocol | [`mcp/server.py`](../mcp/server.py) | [MCP server](mcp-server.md) |
| Zero-shot libraries | Builds an Origami library for an architecture on the CPU, without GPU tuning | [`advisor/zeroshot/driver.py`](../advisor/zeroshot/driver.py) | [Zero-shot overview](zero-shot/overview.md) |
| Planner | Candidate plans, structural replay and the parameter-space contract, on the generator side | [`planner.py`](../../../tensilelite/tensilelite/Kintsugi/planner.py) in the planner package | [Planner overview](planner/overview.md) |

## How the parts fit

What a flow starts from depends on the part. An edit of either kind starts from one TensileLite
logic file. The parameter space starts from a logic file or a tuning config. The optimization
graph starts from saved reports. The advisor starts from a request and reads the logic tree, and
a zero-shot build reads no logic file that already exists.

For a runtime edit, the planner reads the logic file and proposes edits for the kernels its exact
rows select. Origami forecasts each edit through `origami-score`, the command line of its edit
scorer. The scorer is a separate Origami change that Kintsugi depends on, and
[Getting started](getting-started.md#what-each-command-needs) says where to find it. A queue
orders the edits. A GPU run with `hipblaslt-bench` times each queued edit against the unchanged
kernel. The export step replays every decision and writes the wins to an overlay CSV. The
hipBLASLt runtime applies an overlay row only where the row matches the problem, the build and
the kernel, and keeps the original settings everywhere else.

For a structural edit, the planner loads the values next to each stored value with TensileLite's
own library loader, as a rebuild would. The result is a plan with a verdict per value. The patch
step asks the generator about one edit and writes the changed lines of the logic file.

The parameter space needs only the generator's loader. It reads a logic file or a tuning config
into a `kintsugi.space/1` document and draws it as an offline page. Saved reports, plans and
receipts attach to the space as evidence.

The optimization graph reads one or more saved reports. It joins the runtime edits of a report
with the structural plan of its logic file into one typed graph, as JSON or as an offline page.

The advisor uses the planners. It matches a request's problem type against the logic tree, ranks
the candidate kernels with a model or a GPU and chooses kernels. It loads the chosen kernels
with TensileLite's loader and writes the logic file only if the loader accepts it. Where the
generator is not installed, it writes the file unchecked and the result says so. The MCP server
exposes the advisor as tools and runs the long requests as jobs.

## Commands and documents

One command line runs everything. From a checkout it is `python3 -m kintsugi`. The hipBLASLt
benchmarks package and an editable install both install the same command as
`hipblaslt-kintsugi`. [Getting started](getting-started.md) shows both ways.

`hipblaslt-kintsugi --help` lists the commands. `hipblaslt-kintsugi COMMAND --help` lists the
options of one command, and `hipblaslt-kintsugi space COMMAND --help` does the same for a
parameter-space command. The wiki does not repeat those lists. The
[generated reference](api-reference.md) holds them, built from the parsers.

A command prints a short summary of its result. Three commands differ. `visualize` prints
nothing. `patch` prints the diff of a legal edit, with its summary on standard error, when no
option says where to write the patch. `mcp` keeps standard output for the protocol.

Every command except `visualize` and `mcp` takes `--json` to print its JSON document in place
of the summary, and `--output FILE` to save it. For `visualize` and `space export`, `--output`
names the HTML page. For `patch`, it names the patched logic YAML. Repeating `--report` keeps
each report and each graph apart in one JSON array.

A document names its schema in a `schema` field, such as `kintsugi.report/1`. The generated
reference lists the schemas and names the module that defines each document. Kintsugi checks
the logic and plan digests, the report checksum and the queue when it reads a document. These
checks detect corruption, not forgery, so use only files you trust.

Reports, HTML pages, graph JSON, diffs and patched logic replace a file at the same path. An
existing overlay is never replaced. A command refuses an output path that is also one of its
inputs or another of its outputs. `patch --in-place` is the one way to rewrite an input file.

When a command fails, it prints the reason to standard error. With `--json` it prints a
`kintsugi.report/1` document that holds the exit code and the error instead.

## Exit codes

An exit code describes the stage, not the individual edits.

| Code | Meaning |
| --- | --- |
| `0` | Success. A finished benchmark or preview returns `0` even if edits were skipped or failed, so read the report |
| `1` | `space parity` found a disagreement |
| `2` | Invalid input |
| `3` | `export` or a real `run` produced no overlay row, `patch` was refused by the generator, or `space parity` is incomplete |
| `4` | The benchmark is unavailable because there is no executable or no usable device |
| `5` | A schema or consistency check failed |

## Limits

- Planning needs a source checkout and uses only the exact-size rows of a logic file.
- A forecast is a model's estimate. How well it agrees with measurements has not been
  established. For runtime edits a forecast never decides whether an edit is eligible and never
  selects one. The advisor's `analytical` and `library` modes do choose kernels by forecast.
- Legal means that TensileLite derives the kernel. It does not mean that the kernel assembles,
  computes correctly or runs faster.

The pages on [runtime edits](runtime-edits.md#limits) and
[structural edits](structural-edits.md#limits) list the limits of each tier.

## Related pages

- [Getting started](getting-started.md) lists what each command needs and walks through a first
  run.
- The [index](index.md) lists every page of the wiki.
- [Planner overview](planner/overview.md) describes the TensileLite half.
- [API reference](api-reference.md) explains the generated lists of commands, options, tools,
  variables and schemas.
