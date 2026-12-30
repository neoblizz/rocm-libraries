# MCP server

This page shows how to serve Kintsugi's advisor to an agent. It covers registering the server,
the three modes, how kernels are chosen, jobs, the server's options and the two scripts that run
a zero-shot build. It is for anyone who wants an agent or a script to find kernels and write
logic files through Kintsugi.

`mcp` serves the advisor over the [Model Context Protocol](https://modelcontextprotocol.io) on
stdin and stdout, with the standard library alone. A person can ask in their own words, such as
"find the fastest kernel for an fp16 GEMM with M = N = K = 4096 on gfx942" or "build me an
Origami library for bf16 with bias at 80% or more, without any GPU, in twenty minutes".

## Register the server

Add the server to the configuration of the client. `<checkout>` is the path of this repository,
and `<work directory>` is where the server writes its jobs.

```json
{
  "mcpServers": {
    "kintsugi": {
      "command": "python3",
      "args": ["-P", "-m", "kintsugi.mcp", "--work-dir", "<work directory>"],
      "env": {"PYTHONPATH": "<checkout>/projects/hipblaslt/utilities:<checkout>/projects/hipblaslt/tensilelite"}
    }
  }
}
```

`-P` keeps a file in the client's working directory from shadowing a module. It needs Python
3.11 or later, so drop it on 3.10.

In an environment where Kintsugi and TensileLite are
[installed](getting-started.md#install), `"command": "hipblaslt-kintsugi"` with
`"args": ["mcp", "--work-dir", "<work directory>"]` serves the same tools and needs neither `-P`
nor `PYTHONPATH`.

## Modes

| Mode | Needs | What happens | Writes |
| --- | --- | --- | --- |
| `gpu` | A GPU and `hipblaslt-bench` | Ranks the candidate kernels, times the installed kernels per size, then measures the graph's best runtime edits of an exact row with `run` | An Equality logic YAML of the measured winners, and an overlay CSV for a measured edit win |
| `analytical` | The CPU | Ranks the candidate kernels with an analytical backend and takes the fastest kernel per size | An Equality logic YAML |
| `library` | The CPU | Chooses how many and which kernels an Origami library needs, within the time budget | An Origami (`Prediction`) logic YAML |

When a request does not say which mode applies, the agent asks. A request that rules out a GPU
never runs one. A request that both asks for a GPU and rules one out gets a question.

On a server started with `--no-existing-logic`, a library build is a zero-shot build, and the
tools that read the logic tree are refused. [Zero-shot libraries](#zero-shot-libraries) below
says what changes.

## How kernels are chosen

The advisor's entry points are in [`advisor/engine.py`](../advisor/engine.py). This section
describes a server that reads the shipped logic tree.

### Candidate kernels

The request's problem type is matched against the header of every logic file of the
architecture. The problem type covers the data and compute types, the layout, bias, gradient,
activation, auxiliary output and scaling. The kernels of the exact matches in one device
directory are the candidate kernels. Handwritten and unchecked kernels stay out. Without an
exact match, the agent is told the nearest files and what differs.

The advisor keeps an index of the logic files' headers in memory and on disk, so a later scan
does not read every header again. `KINTSUGI_CACHE_DIR` names the directory of that cache.

A kernel that a runtime predicate of its logic would refuse for a size is not a candidate for
that size.

### Backends

A backend gives a kernel's time at a size.

| Backend | What it is |
| --- | --- |
| `roofline` | The advisor's own first-order model. It combines tile and wave quantization, loop iterations against the matrix peak rate and an assumed L2 bandwidth, and the HBM bound. It covers the architectures in the hardware table of [`advisor/models.py`](../advisor/models.py). It ranks kernels. How well it agrees with measurements has not been established |
| `origami-analytical`, `formocast` | Origami's analytical model and its Formocast simulator, run through `origami-score`. The scorer builds a profile for any architecture Origami names from a device record and has reference records for some. `formocast` is offered only where Formocast has constants for the device. The roofline shortlists 16 kernels per size for these backends to score. Neither scores Stream-K kernels |
| `gpu` | A measurement with `hipblaslt-bench`, in mode `gpu` only. Its ranking uses `auto` |
| `auto` | The default. It is `origami-analytical` when `origami-score` is installed and models the device, by architecture and CU count. Otherwise it is `roofline` |

`origami-score` is the command line of Origami's edit scorer. The scorer is a separate Origami
change that Kintsugi depends on, and
[Getting started](getting-started.md#what-each-command-needs) says where to find it. Without
`origami-score`, `auto` is `roofline`.

A named Origami backend that cannot run for the device is an error that says why. It is never
replaced by a fallback. Modes `analytical` and `library` choose kernels by these forecasts.
`origami_hardware` in `advisor/models.py` lists the architectures the scorer has a reference
record for, with their CU counts and whether Formocast has constants for them.

A CU count in a request, a logic file (`CUCount`) or a plan is the count HIP reports for the
device. The scorer states Origami's count, which is two per reported unit on a device in WGP
mode, and `origami_hardware` lists that count. Kintsugi compares the two in the unit HIP reports.
It takes that count from the scorer's device record where the record holds device properties,
and otherwise converts Origami's count with Origami's own ratio. The conversion needs Origami's
Python package, and a forecast whose count cannot be converted is refused with that reason. Where
neither the request nor the logic file states a count, the forecast runs on the nominal device,
whose count is Origami's and is compared with the scorer's as it is.

### How many kernels a library gets

Efficiency compares a kernel with a reference at one size. The default is
`efficiency_reference: best_kernel`. With it, efficiency is the best candidate kernel's time
over the kernel's time, and with an Origami backend the reference is the best kernel of the
shortlist. With `efficiency_reference: roofline`, efficiency is the size's roofline time over
the kernel's time.

A greedy cover adds the kernel that brings the most sizes to the target, which is 0.8 by
default. It aims to bring every size the candidate kernels reach to the target. Refinement then
adds kernels while one raises the mean efficiency by more than 0.2 percentage points.
`max_kernels` or the time budget can stop either step short, and the result reports how many
sizes reached the target.

Without sizes in the request, the coverage set has three parts. The first is a log grid of M, N
and K from 64 to 16384. The second is a grid of small and irregular values of M, N and K, which
are 1, 2, 53, 1013 and 5003. Both grids are smaller for budgets under 120 seconds. The third
part is the sizes the shipped logic of the type was tuned for.

A small or irregular size that no candidate kernel admits by its predicates is left out. The
result lists the first 20 under `small_or_irregular_outside_candidates` and gives the count in
`small_or_irregular_outside_candidates_count`. Another family of the logic tree must serve such
a size.

### Checks before a file is written

A written file holds copies of shipped kernels. The copies get new `SolutionUID` values when
TensileLite's UID helper imports, and no `SolutionUID` otherwise.

Before a file is written, it is loaded with TensileLite's library loader, which must keep every
solution valid with no type mismatch. An Equality file, from mode `gpu` or `analytical`, is also
checked row by row against the size predicates of each row's kernel. An Origami file has no
exact rows. For it, every coverage size is checked against the size predicates of every derived
solution, and a size the selection counted on a kernel whose derived predicates reject it is
chosen again. The sizes no derived solution admits are reported under
`coverage.after_derivation`. A refused kernel is replaced and the file is checked again.

The file is written only if a selection remains and the loader accepts it, or if the generator
is not installed, in which case the result says `unchecked`. An existing file is never
overwritten.

| `outcome` | Meaning |
| --- | --- |
| `built` | The logic file is written and the loader accepts it |
| `partial` | A file is written, and it is short of the target or the build was cut short |
| `written_not_loaded` | The file is written, and no loader could be imported to check it |
| `failed` | No file was written, because no selection remained or the loader refused it |

A built logic file is not a compiled library. Rebuild hipBLASLt with it and time it, as the
result's install hint describes.

### Time budget

A library build models until 60% of `time_budget_s`, chooses until 80% and spends the rest
writing and checking. The default budget is 600 seconds. A build that is cut short still checks
and writes what it selected, if anything, and says what stopped it.

### All data types

A request for "all data types", or `all_types: true` with no input type named, tries the input
types in the architecture's logic. Each input type in `ALL_TYPE_INPUTS` of
[`advisor/spec.py`](../advisor/spec.py) is tried as a one-type request would be.
`kintsugi_parse_request` lists the types it will build and why the others are not supported.
When none is supported, it asks why and does not recommend a build.

Each library goes in its own subdirectory. A stated budget covers the whole job, and each type
gets an even share of what is left when it starts. Without a stated budget, each type gets the
default.

With backend `auto`, Origami can score a type's candidate kernels completely without serving a
size, for example when the kernels have no matrix instruction. Such a type is built with the
roofline in what is left of its share, and its row keeps both attempts. A type the budget cut
short is not retried.

The result has `kind: library-set`, with one row per type and each type's full library result.
Each row names its candidate logic files, its `efficiency_reference` and its `reference`. With
`efficiency_reference: best_kernel`, a row with one candidate kernel is at 100% of the best
kernel at each size it has a score for, so read `mean_roofline_efficiency` too.

Naming a type as well, or another mode, gets a question.

## Tools, jobs and prompts

An agent usually calls the tools in this order. `kintsugi_capabilities` reports the logic tree,
TensileLite's loader, `origami-score`, `hipblaslt-bench`, the GPU device nodes, and the modes
and backends that are available. `kintsugi_parse_request` turns the person's words into a
structured request, with what it assumed and the questions to ask. `kintsugi_find_logic` and
`kintsugi_rank_kernels` look at the candidates without writing a file.
`kintsugi_optimize_gemm` runs mode `gpu` or `analytical`, and `kintsugi_build_library` runs
mode `library`. `kintsugi_job` returns a job's state, progress and result.

The wiki does not list the tools. The server lists them, with a description and an input schema
each, in answer to the protocol's `tools/list` request, and it sends its instructions to the
agent when the session starts. The [generated reference](api-reference.md) holds the same list,
built from the server's tool table in [`mcp/tools.py`](../mcp/tools.py).
[Zero-shot MCP tools](zero-shot/mcp-tools.md) describes the tools that check and evaluate a
zero-shot build.

A job-starting tool and `kintsugi_job` return a job record with the job's ID, state and
progress, and its `result` once the job has finished. A job-starting tool waits up to
`wait_seconds` for that. The default is the server's `--wait`, which is 50 seconds.
`kintsugi_job` waits 0 seconds unless asked. Such a poll is answered even while every call
thread is busy or a batch holds a long call.

Arguments are checked against each tool's schema before anything runs. Files go under the work
directory, one directory per job, unless `output_dir` names a new or empty directory inside it.
A ranking and a completed advisor result are `kintsugi.advisor/1` documents that name their
`backend` and their `evidence`, which is `analytical` or `measured`.

The prompts `optimize-gemm` and `build-library` start the two conversations. When the client
closes stdin, requests in flight get a short grace period, then running jobs are cancelled.

## Server options

`hipblaslt-kintsugi mcp --help` lists the server's options with their defaults. Several
defaults can come from an environment variable, which the help text or the
[generated reference](api-reference.md) names. This section explains the options that change
behavior.

The work directory, the logic tree and the benchmark belong to whoever starts the server.
`--work-dir`, `--logic-root` and `--bench` set them, and a tool call cannot change them. Nor can
a tool call change what `--no-existing-logic`, `--cpu-budget`, `--coverage-cache` and
`--evaluation-root` set.

Three settings are open to a call. A call can state its own `wait_seconds` in place of `--wait`.
A build adds its own required settings to the server's. An evaluation call can override or
replace the server's methodology for its own plan.

`--no-existing-logic` starts a server that never reads a logic tree or a built library that
already exists. Its library builds are zero-shot, under a file-read audit that refuses and
records such reads. [Read guard](zero-shot/read-guard.md) describes the audit. With this option,
`--require-masks` is on by default, and the server refuses to start unless
`HIP_VISIBLE_DEVICES`, `ROCR_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` are all `-1`.
`--no-require-masks` turns that check off.

`--required-settings` takes JSON that says what every library of every zero-shot build of the
session must have, such as `{"kernel_parameters": {"StreamK": 3}, "epilogue": "shipped"}`. It
needs `--no-existing-logic`. One build gives its own with the `required_settings` argument of
`kintsugi_build_library`, and it then carries both sets. A kernel parameter that the two sets
fix to different values is an error. [Required settings](zero-shot/required-settings.md)
describes both.

`--cpu-budget` is the most CPUs the zero-shot builds of the server use together, one per process
that computes. A library that is being synthesized holds one slot, and a helper process lent to
a library holds one while it has work. `KINTSUGI_CPU_BUDGET` states the same limit, and the
smaller of the two applies when both are given. Without either, the budget is every CPU the
process may use. The Slurm allocation, the memory and the limit on open files cap the budget in
every case. [Workers and the CPU budget](zero-shot/workers-and-budget.md) describes the caps and
how the slots are shared.

`--coverage-cache` keeps the zero-shot problem-type matrix on disk. The cache is keyed by
architecture, toolchain, generator, sources and scorer.
[Coverage cache](zero-shot/coverage-cache.md) describes it.

`--evaluation-root` names a directory, besides the work directory, that the evaluation tools
may read results and datasets from. `--evaluation-methodology` and `--evaluation-overrides` give
the server its own evaluation methodology or its changes to the shipped one. A call can override
the result further, or replace it, for its own plan.
[Evaluation settings](evaluation-settings.md#change-the-methodology) describes the layers.

## Scripts for a zero-shot build

Two scripts run a zero-shot build from a source checkout. The benchmarks package does not
install them, and each lists its options with `--help`.

[`scripts/mcp-server.sh`](../scripts/mcp-server.sh) starts
`python3 -m kintsugi.mcp --no-existing-logic` in the environment of
[`scripts/test-env.sh`](../scripts/test-env.sh). That environment puts this checkout on
`PYTHONPATH`, shows no GPU to the runtimes and takes `rocisa` from `KINTSUGI_ROCISA`. The
script hands the server the server options that follow its own, such as `--work-dir`. On
request it runs the server under the `strace` command whose trace `attest` reviews, and it
covers GPU device nodes for the server and its workers. The server reads `KINTSUGI_SCORER` and
`KINTSUGI_DENY_PATHS` as it always does.

[`scripts/mcp_client.py`](../scripts/mcp_client.py) starts a server command and drives one
build.

1. It asks `kintsugi_capabilities` what the server can do.
2. It sends one request to `kintsugi_parse_request` and `kintsugi_build_library`. The request is
   sent without the white space around it and with no structured override.
3. It builds only when library mode is available and the parsed request is ready and is a
   library request. Every other check of the answers is the caller's.
4. It polls `kintsugi_job` until the job ends, then calls the tools it was given for that job,
   such as `kintsugi_freeze_check`.

The client keeps every message of the session and each answer as a file, in a directory that
holds no earlier session. It stops at a question. It exits 0 only when the job succeeded and
every later tool answered.

When the job ends, the client prints the support table of the job record, which is
`result.support_matrix.text`. The table has one row per data type, which it writes as
`input->output/compute`, and one cell per transpose. A cell says whether a library was built,
with how many kernels and whether its selection check passed. Otherwise it says that the library
failed, was not requested or is not supported. The transposes are NN, NT, TN and TT, and NC, CN,
TC, CT and CC for a complex type. Per transpose, the table also says how many of the MX cases
have a library. Then the client says where the server wrote the logic files, and last it prints
the line that says how the job ended.

The [runbook](zero-shot/runbook.md) shows both scripts in a run.

## Zero-shot libraries

A zero-shot build makes a library on the CPU, without GPU tuning. TensileLite generates
candidate kernels and a performance model chooses among them. The model is Origami latency for
matrix-instruction kernels and the advisor's roofline for vector kernels. No kernel runs on a
GPU, and no logic file or built library that already exists is read. A server started with
`--no-existing-logic` builds this way and no other.

The problem types are enumerated, not chosen. Every entry of TensileLite's typed-GEMM table is
probed on the architecture with every transpose of A and B, and a library is built for every
supported pair of data types and layout. The build checks what it built against that table,
gives a verdict and freezes its files. The verdict is `checks_passed`, `checks_failed` or
`failed`, and the job state follows it.

The tools that follow the build verify the freeze, then plan, record and check a GPU evaluation
that runs outside the server. Each tool refuses when its precondition fails. None of them tests
a kernel's output. A configuration TensileLite accepts is taken as valid.

The zero-shot pages hold the method. These are the ones a user of the server reaches first.

| Topic | Page |
| --- | --- |
| The goal, the constraints, the flow of a build and the terms | [Zero-shot overview](zero-shot/overview.md) |
| How the problem types are enumerated and what each status means | [Problem types](zero-shot/problem-types.md) |
| The forms a request adds to the data types, such as scaled or converted inputs, which `variants` asks for | [Request forms](zero-shot/request-forms.md) |
| The MX cases, which `kintsugi_mx_support` reports stage by stage | [MX cases](zero-shot/mx-cases.md) |
| How the server reads a request and when it asks a question | [Requests](zero-shot/requests.md) |
| Settings that every library must carry, on every kernel or as epilogue features | [Required settings](zero-shot/required-settings.md) |
| The build checks, the verdict and the freeze | [Publishing](zero-shot/publishing.md) |
| The CPU budget that the builds of one server share | [Workers and the CPU budget](zero-shot/workers-and-budget.md) |
| The stage timings that every library record and the job carry | [Stage records](zero-shot/stage-records.md) |
| The file-read audit, and the review of an external trace, which `kintsugi_strace_review` runs | [Read guard](zero-shot/read-guard.md) |
| Whether two jobs are the same build, which `kintsugi_job_identity` answers | [Job identity](zero-shot/job-identity.md) |
| The tools of a build and of an evaluation, by stage | [Zero-shot MCP tools](zero-shot/mcp-tools.md) |
| Planning and recording a GPU evaluation, and the acceptance check | [Evaluation](zero-shot/evaluation.md) |
| The commands in order | [Runbook](zero-shot/runbook.md) |
| One application of the method, with its GPU evaluation | [gfx1201 case study](zero-shot/case-study-gfx1201.md) |

The [index](index.md#zero-shot-libraries) lists every zero-shot page.

A record that was written under a former name of a key or a value is still read. A job that
holds its result sets in `evaluation/ingests/`, the former name of `evaluation/result-sets/`,
keeps that directory. The rules are in
[`advisor/zeroshot/names.py`](../advisor/zeroshot/names.py).

## Evaluation methodology

A zero-shot evaluation times the frozen libraries with a methodology that Kintsugi ships. The
plan needs no methodology from the caller. [Evaluation settings](evaluation-settings.md) lists
the settings and shows how to print, override or replace them.
[Evaluation methodology](zero-shot/evaluation-methodology.md) gives the evidence behind each
default.

## Related pages

- [Getting started](getting-started.md) covers the install and what each mode needs.
- [Runtime edits](runtime-edits.md) describes the measurement that mode `gpu` runs for an edit.
- [Zero-shot overview](zero-shot/overview.md) describes the method behind zero-shot libraries.
- [Evaluation settings](evaluation-settings.md) lists the settings of a zero-shot evaluation.
- [API reference](api-reference.md) explains the generated lists of tools, options, variables
  and schemas.
