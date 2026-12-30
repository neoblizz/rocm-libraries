# Zero-shot MCP tools

An agent builds a zero-shot library through Kintsugi's MCP server. This page says what the server
does in its "no existing logic" mode, how its tools group into the stages of a build and an
evaluation, what the server enforces at each stage, and how to print the current list of tools. Read
it when you write a client for a zero-shot build or check what a client reported.
[MCP server](../mcp-server.md) covers the server in general, with its options and its other modes.

## The server in this mode

A server that reads no existing logic refuses to start unless `HIP_VISIBLE_DEVICES`,
`ROCR_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` are all -1 ([The read guard](read-guard.md)). With
the masks set, the following command starts such a server in the work directory DIR.

```
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
python3 -P -m kintsugi.mcp --work-dir DIR --no-existing-logic
```

A server started this way is not traced. A build whose acceptance check needs the external audit
starts the server under `strace`, as [The read guard](read-guard.md) shows.

The server speaks JSON-RPC over stdin and stdout and identifies itself as `hipblaslt-kintsugi`. It
answers the MCP methods for tools and prompts. The protocol owns file descriptor 1, so the server
points Python's stdout at stderr and a diagnostic printed by the generator cannot corrupt a message.
The code is in [mcp/server.py](../../mcp/server.py) and [mcp/tools.py](../../mcp/tools.py).

A server has two modes. In the normal mode the tools read the shipped logic tree. In the "no
existing logic" mode the whole server runs under the read guard ([The read guard](read-guard.md)),
library builds are zero-shot builds, and the tools that need the logic tree are refused. The mode is
chosen by the server option. A request cannot choose it.

A tool call cannot change any option of the server. `--no-existing-logic` selects the mode of this
page, and [MCP server](../mcp-server.md) explains the other options.

Three environment variables matter to a zero-shot build. `KINTSUGI_SCORER` names the `origami-score`
executable, and Kintsugi loads the native module `_origami_edit_delta` that lies beside that
executable ([Scoring](scoring.md)). Both are built from Origami's `edit_delta` scorer, which is a
separate Origami change that Kintsugi depends on. `KINTSUGI_DENY_PATHS` adds paths that the session
may not read ([The read guard](read-guard.md)). `KINTSUGI_OPERAND_BUDGET_BYTES` sets the operand
memory of the sampled sizes, and it is required while the scorer reports no device memory
([Shape sampling](shape-sampling.md)).

## Stages

The tools follow the order of a build and its evaluation, and the server enforces that order. A tool
is refused when what it depends on is missing.

| Stage | What the server enforces |
|---|---|
| Find out what the server can do | Nothing. The answer reports the mode and, per architecture, whether Origami ranking is available |
| Turn the request into a build | A request that states something the build cannot enforce gets a question, the same one the build would ask |
| Build | The build is zero-shot. It ends with the verdict and the freeze, and the job state follows the verdict |
| Check the build | Each check is computed again from the job on disk |
| Evaluate | No step serves a job whose freeze does not verify. The plan is published once, and results are held to it |

The tools that read the shipped logic tree are refused in this mode.

This page names a tool where it describes what the tool does in this mode. It lists neither all the
tools nor their arguments. The generated reference and the server itself print both
([Listing the tools](#listing-the-tools)).

### Capabilities

`kintsugi_capabilities` reports the modes and backends of the server. In this mode it says that the
server reads no existing logic and that the analytical and GPU modes are unavailable. For the
architecture that was asked for, or for every architecture that Origami names, it says whether
Origami ranking is available, which scorer module answers, and the status of the device profile.
Library mode is available when the generator is installed and Origami ranking is available for at
least one of those architectures. The answer also gives the server's default required settings and
what a request may require ([Required settings](required-settings.md)).

### Parsing a request

`kintsugi_parse_request` returns the structured request, the assumptions, the questions to ask,
whether the request is ready and which tool comes next. It requires a description.

In this mode the parsed request has no target, efficiency reference, budget, cap, backend or CU
count at its top level. Values of that kind that the request stated are reported apart, as stated
and unused. For a library request the answer says which data types the build would serve and why the
others are left out. It also holds the effective request that the build would return. The request is
not ready if a constraint cannot be enforced.

[How a zero-shot build reads a request](requests.md) describes how the fields and the description
select what is built.

### Building

`kintsugi_build_library` starts the build as a job, and `kintsugi_job` returns the job's state, its
last eight progress messages and, once it has finished, its result.

The result carries the verdict, the freeze and the effective request with the rest of the job record
([Write, validate, publish and freeze](publishing.md)). A failed job also carries a detail text.

The first text block of the tool result of a finished job is the verdict line. It is
`CHECKS PASSED`, `CHECKS FAILED: reasons` or `FAILED: reasons`.

An output directory given in the call must be a relative path under the work directory that is new
or empty.

### Checking the build

`kintsugi_problem_type_support` has two uses. With an architecture it returns the probe report of
that architecture. With a job it runs the problem-type coverage check of that finished job, in the
job's scope. It refuses a running job, a job of another architecture and a job without a scope. It
accepts a job whose build checks failed. The forms are included on request
([The problem-type coverage check](coverage-check.md)).

`kintsugi_mx_support` returns what the MX command reports ([MX cases](mx-cases.md)). By default, and
for an empty list of types, it covers every type with an MX case. With a case it returns the full
staged verdict of that case and nothing else. It refuses a type without an MX case, a text that is
not a case identifier, an architecture whose toolchain does not answer, and a server without
TensileLite's generator.

`kintsugi_freeze_check` recomputes every hash of the freeze of a job of this session
([Write, validate, publish and freeze](publishing.md)).

`kintsugi_job_identity` answers what the identity command answers
([Comparing two frozen jobs](job-identity.md)). For one job it gives the digest of the job's
canonical view, and for two jobs it says whether they are the same build and where they differ. It
writes nothing. It refuses, in the command's own words, a job that the command cannot view, and it
refuses a job read under another freeze than the one its build issued. The identity reader opens the
job through its own descriptors, so a pipe or a link in the job is refused at once. The tool serves
the jobs of this session. A build of another session is compared by its digest or with the command.

`kintsugi_strace_review` reviews a trace of the server against a frozen job and writes the external
audit that the acceptance check needs ([The read guard](read-guard.md)).

### Evaluating

The evaluation tools draw the sizes, show the methodology, publish the plan, record the results and
run the acceptance check. [Evaluation after the freeze](evaluation.md) states the rules of each.

## What the server enforces

- The request cannot set the mode, the logic root, the bench or any other server option.
- The caller cannot tune the build. The server returns `needs_input` for a stated target, duration,
  kernel cap, size list, efficiency reference, backend, CU count or hardware override, whether it is
  a field or part of the description. It does the same for a batch count or a problem class that no
  library of the build would hold.
- The server rejects unknown properties of a tool call. Arguments are checked against the schema of
  the tool before anything runs.
- The zero-shot fields of a request are accepted only by `kintsugi_parse_request` and
  `kintsugi_build_library`, and only on a server that reads no existing logic.
- A build is refused for an architecture whose scorer probe fails.
- The job state is `succeeded` only if the verdict is `checks_passed` and the freeze verifies under
  the digest the build issued.
- The server remembers, for its session, the freeze digest of each build, the first plan receipt of
  each job and the result set it last recorded. The evaluation tools serve a job only while its
  directory holds that freeze.

## What the server tells a client

The server has two prompts, `optimize-gemm` and `build-library`. Each takes one required argument,
the request. On a server that reads no existing logic, the text of `build-library` asks for the
verdict line, the selection checks, the coverage check and the freeze. It does not ask for a target
and a budget.

The server sends instructions when a client initializes. They give the order of the stages above,
with the GPU run outside the server between the plan and the recording of its results. They tell the
client to ask the user the questions that the parse returns and never to invent an architecture, a
type, a mode or a bench flag. They tell it to keep the `plan_sha256`, to report the verdict line
verbatim, to report a failed or unavailable check as not passed, and to report forecasts as
forecasts with their backend named. They also describe required settings with an example call.

## What is left to the client

A client should send the exact text of the request with no structured overrides and call the parse
first. It should report the scope, the coverage and the limitations with the verdict line.

The server cannot stop a client from misquoting a record. It can only make the record unambiguous
and keep it on disk.

## Jobs

Jobs are looked up within one session. At most 4 jobs run at once, and the server keeps 64 finished
jobs for polling.

A progress token on the build call enables progress notifications while that call waits. Afterwards
progress reaches the client only through `kintsugi_job`.

After the server has shut down, use the records that were saved and the command-line forms of the
tools ([The evaluation runbook](runbook-evaluation.md)).

On a freshly started server, the first parse of a library request waits for the matrix of problem
types. The server probes the architecture for it, unless a coverage cache that it was started with
holds a valid matrix ([The coverage cache](coverage-cache.md)).

## Listing the tools

The generated reference lists every tool with its description and its arguments, taken from the
server's own tool table ([API reference](../api-reference.md)).

The server prints the same list in answer to `tools/list`. Send these three lines to its stdin.

```
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"client","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

The answer to the last line holds each tool's name, description and input schema.

## Example calls

These are the parameters of `tools/call` requests, abbreviated. [The runbook](runbook.md) has a full
exchange.

The first call starts a zero-shot build of every type on a server started with
`--no-existing-logic`. The second polls its job.

```json
{"name": "kintsugi_build_library",
 "arguments": {"description": "Build an Origami library for gfx1201 for every data type you support, ..."}}
```

```json
{"name": "kintsugi_job", "arguments": {"job_id": "<JOB>", "wait_seconds": 600}}
```

This call runs the problem-type coverage check of the finished job.

```json
{"name": "kintsugi_problem_type_support", "arguments": {"job_id": "<JOB>"}}
```

This call asks which problem types an architecture supports.

```json
{"name": "kintsugi_problem_type_support", "arguments": {"arch": "gfx942"}}
```

This request states a cap of 32 kernels. The server asks about it, and the `needs_input` of the
answer includes the reason for refusing `max_kernels`.

```json
{"name": "kintsugi_build_library", "arguments": {"description": "fp16 on gfx1201", "max_kernels": 32}}
```

This call starts a zero-shot build with required settings, which fix Stream-K and attach the shipped
epilogue patterns.

```json
{"name": "kintsugi_build_library",
 "arguments": {"description": "fp8 on gfx1201",
               "required_settings": {"kernel_parameters": {"StreamK": 3}, "epilogue": "shipped"}}}
```

This call asks a server that reads the shipped logic for analytical tuning.

```json
{"name": "kintsugi_optimize_gemm",
 "arguments": {"description": "bf16 NN on gfx950, 4096x4096x4096, no GPU", "mode": "analytical"}}
```

## Related pages

- [MCP server](../mcp-server.md) describes the server, its options and its other modes.
- [How a zero-shot build reads a request](requests.md) describes how a request selects types, forms
  and MX cases.
- [Evaluation after the freeze](evaluation.md) describes the rules of the evaluation tools.
- [The read guard](read-guard.md) describes the mode's guard and the trace review.
- [The runbook](runbook.md) shows a whole session over stdio.
- [API reference](../api-reference.md) explains how to build the generated tool list.
