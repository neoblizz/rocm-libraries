# Zero-shot runbook for building a library

This page is the procedure for building a zero-shot library for an architecture on the CPU and for
keeping the evidence that the build read no existing logic. A person or an agent follows the steps
in order. The second page, [check and evaluate a frozen job](runbook-evaluation.md), continues with
steps 6 to 11. The [overview](overview.md) explains the method, and the other zero-shot pages
explain what each step does and why.

## The steps

| Steps | What | Runs on | Page |
|---|---|---|---|
| 0 to 2 | Prerequisites, per-architecture code, the scorer | CPU | this page |
| 3 | Probe coverage | CPU, command line | this page |
| 4, 5 | Start the server without existing logic under `strace`, build over stdio, stop the server | CPU, MCP | this page |
| 6, 7 | Check the records, review the trace, verify the freeze | CPU, command line | [runbook-evaluation.md](runbook-evaluation.md) |
| 8, 9 | Write the acceptance criteria, draw the evaluation sizes, publish the plan (once) | CPU, command line | [runbook-evaluation.md](runbook-evaluation.md) |
| 10 | Run the plan | GPU, outside Kintsugi | [runbook-evaluation.md](runbook-evaluation.md) |
| 11 | Record the results, run the acceptance check | CPU, command line | [runbook-evaluation.md](runbook-evaluation.md) |

A file name in the text that starts with `projects/` or `shared/` starts at the repository root.
The other file names of this package are relative to `projects/hipblaslt/utilities/kintsugi/`.
`ARCH` is the target architecture. `<out_dir>` is the job's output directory, which step 6
describes.

## Step 0. Prerequisites, pinned and recorded

Have these in place before anything else.

- The ROCm compiler and assembler for the target. `--offload-arch` must accept the architecture.
- A rocisa build.
- Python 3.11 or later with NumPy, SciPy 1.9 or later and PyYAML. The `zeroshot` extra of
  `pyproject.toml` names the Python packages. SciPy supplies the HiGHS solver behind `milp`.
- The scorer, which is Origami's `edit_delta` component with its `origami-score` executable. The
  component is a separate Origami change that Kintsugi depends on, and Kintsugi does not contain
  it. Step 2 builds it, and the build needs nanobind.
- A Git checkout of the sources. The job records its commit, and without a checkout the verdict is
  `checks_failed`.
- `PYTHONPATH` set to cover `projects/hipblaslt/utilities`, `projects/hipblaslt/tensilelite` and
  the rocisa build directory.

Run the commands from `projects/hipblaslt/utilities`. The script paths in them start with
`kintsugi/` for that reason, and the `cd` line of step 4 starts at the repository root. Use the
Python options each command is written with. `-P` needs Python 3.11. It keeps Python from putting
the directory a command is started in at the front of its module search path. `PYTHONPATH` names
`projects/hipblaslt/utilities` itself, so a Python file of your own in that directory can still
shadow a module.

Record the compiler version, the versions of the Python dependencies, the source commit, and the
sha256 of the `origami-score` executable and of the `_origami_edit_delta*.so` beside it.

Apply the device isolation of step 4 to every CPU step, the coverage preflight included. Imports
that link HIP (Origami, rocisa) open the device node even for CPU work.

## Step 1. Per-arch code, committed before the run

A new architecture needs the following in the source tree. Commit it before the build, so that the
commit the job records covers it.

1. Origami's constants for the architecture and its matrix-instruction latency table. No
   architecture is listed in the scorer binding or in Python. The profile follows from Origami and
   a device record.
2. A device record of the target, of kind `properties`, with the fields HIP reports on that device.
   [Scoring](scoring.md) describes the record. Pass it with `KINTSUGI_DEVICE_PROPERTIES`, or add it
   to the scorer's `devices.json` and rebuild the scorer. In a tree that has the scorer, that file
   is `shared/origami/edit_delta/devices.json`.
3. The record's `uniformSummationOrder`, if the handle's summation-order default changes for the
   architecture. A test holds the reference records to the handle's rule.

With a nominal record, or with none, the profile does not claim to be the runtime's.
`device_profile.status` then reads `nominal` or `unknown`, and the acceptance check's
`device_profile` check passes only with a passing replay of the kernel selection. A job needs that
replay in any case, for the `kernel_match` check. A `matches_runtime` profile passes its own check
without the replay, and that is all it changes.

The tests need nothing per architecture. The profile tests and the runtime-pick tests in
`tests/test_profiles.py` walk the architectures the scorer names.

Check these architecture-specific items while you write the code.

- wave64
- the MFMA shapes per type
- FNUZ fp8 on gfx942
- the XCD count and `WorkGroupMappingXCC`
- the LDS rate, `LDS_BYTES_PER_CLOCK`
- fp32 and fp64 becoming matrix-instruction types that Origami scores
- chip-ID predicates on gfx950
- the layout of the logic directory

## Step 2. Build the scorer at the same commit

The scorer is not part of Kintsugi, as step 0 says. The options below are those of a tree that has
Origami's `edit_delta` component.

1. Configure `shared/origami` with CMake and `-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON`, then build it.
2. Point `KINTSUGI_SCORER` at the `origami-score` executable.

Kintsugi loads the first `_origami_edit_delta*.so`, in sorted order, beside that executable. It
refuses a module whose `RANK_PARITY` is below the one
[`scoring.py`](../../advisor/zeroshot/scoring.py) requires, and the message gives both numbers. It
also refuses a module that lacks an entry point it calls, and the message names the entry point.
Build the scorer again at the commit of the sources in either case. The scorer build reads
TensileLite's type table from `projects/hipblaslt/tensilelite/rocisa`. Set
`-DORIGAMI_TENSILELITE_ROCISA_DIR` when the table is somewhere else.

## Step 3. Probe coverage first

Run the coverage probe before any build. It is the command line of
[`coverage.py`](../../advisor/zeroshot/coverage.py), and [problem types](problem-types.md) explains
its verdicts.

```
python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --variants --output probe.json
```

The exit status is 0 when coverage is complete and 1 when it is incomplete. It is 2 when there is
no verdict, for example because the types cannot be enumerated or the toolchain is broken.

Resolve every type that is not buildable, undetermined or a check error. Fix the scorer profile,
widen the search or fix TensileLite. Never exclude a type by hand.

## Step 4. Start the server without existing logic

The operator sets the environment. The server checks only the three device masks and refuses to
start without them. The deny paths, the hidden device node and the trace are the operator's to
provide.

```
cd projects/hipblaslt/utilities
export PYTHONPATH=$PWD:$PWD/../tensilelite:<rocisa build dir>
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
export KINTSUGI_SCORER=<path>/origami-score
export KINTSUGI_OPERAND_BUDGET_BYTES=<bytes of device memory the operands may use>
export KINTSUGI_DENY_PATHS=<earlier runs>:<installed libraries>:<evaluation data>
<hide the device node> strace -f -y -e trace=%file,%process,chdir,fchdir -o TRACE \
    python3 -P -m kintsugi.mcp --work-dir FRESH_DIR/work --no-existing-logic --wait 50
```

Hide the device node with a `/dev/null` bind mount in a user and mount namespace. The node is
`/dev/dxg` on WSL, and `/dev/kfd` and `/dev/dri` elsewhere. Workers set only `HIP_VISIBLE_DEVICES`
by default.

The trace must hold the process events that `%process` selects (clone, fork, exec and exit), and
it must not be quieted, because `-qq` drops the exit lines. `attest` uses those events to tie each
worker to the server. Write the trace with `-o`. With `-y` the trace prints descriptor paths, which
resolve relative opens and expose links. A trace taken with `-f -qq -e trace=%file` cannot be
attested.

Put the evaluation data under a deny path here. The plan can then show later that the build was
denied the data (step 9).

The wrapper script [mcp-server.sh](../../scripts/mcp-server.sh) runs the same command from any
directory.

```
kintsugi/scripts/mcp-server.sh --trace TRACE --hide-device NODE --work-dir FRESH_DIR/work
```

The wrapper sets the masks and `PYTHONPATH`, with the rocisa build taken from `KINTSUGI_ROCISA`. It
starts the server so that it reads no existing logic, runs it under that `strace` and covers each
NODE that exists. `KINTSUGI_SCORER` and `KINTSUGI_DENY_PATHS` stay the operator's to set.

## Step 5. Build over stdio, then stop the server

The client and the server exchange newline-delimited JSON-RPC messages. The lines below are the
messages the client sends, in order. Each comment says what to check in the reply or what to do
next.

```jsonc
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"client","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"kintsugi_capabilities","arguments":{"arch":"ARCH"}}}
// Check no_existing_logic == true, modes.library.available == true and
// modes.library.origami_ranking["ARCH"].available == true. Its device_profile.status is
// "matches_runtime", "nominal" or "unknown". The acceptance check always needs a passing
// kernel match, and only "matches_runtime" passes its device_profile check without one.
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"kintsugi_parse_request","arguments":{"description":"<the request, with ARCH>"}}}
// Check ready == true and source == "zero-shot". Read data_types, coverage.passes and
// effective_request.
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"kintsugi_build_library","arguments":{"description":"<the same text>","wait_seconds":30},"_meta":{"progressToken":"build"}}}
// The reply is {"job_id":"<JOB>","state":"running",...}.
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"kintsugi_job","arguments":{"job_id":"<JOB>","wait_seconds":600}}}
// Repeat while state is running. Save the final reply as build-result.json.
{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"kintsugi_problem_type_support","arguments":{"job_id":"<JOB>"}}}
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"kintsugi_freeze_check","arguments":{"job_id":"<JOB>"}}}
// Then close stdin. The server stops and closes its audit, which completes TRACE.
```

### Rules for the session

The request is one plain-English sentence. The
[gfx1201 case study](case-study-gfx1201.md#the-request) quotes one, and [requests](requests.md)
describes how the server reads it. Send the exact prose and add no structured overrides.

Read each tool's answer from `result.structuredContent`. Handle three cases separately.

1. A JSON-RPC `error`. It reports invalid parameters, for example an unknown property.
2. A tool error, where `result.isError == true`.
3. A normal answer that contains `needs_input`. The server is asking a question.

The job state follows the verdict, which the [overview](overview.md#what-built-means) defines. The
state is `succeeded` only for a complete, frozen job. The first text block of the reply is
`CHECKS PASSED`, `CHECKS FAILED: reasons` or `FAILED: reasons`. Report it verbatim. A claim that
covers the whole architecture still needs `scope.all_types=true` and
`coverage.scope="architecture"`.

Stop the server once the freeze is checked. The trace review of step 6 needs the finished trace,
and the steps after it use the command line. A job can be looked up only in the session that built
it, and the plan can be published only once (step 9).

### With the client script

The client script [mcp_client.py](../../scripts/mcp_client.py) makes these calls. It asks for the
capabilities without `arch`, so for every architecture. It keeps the transcript and each answer in
DIR, which must hold no earlier session.

```
kintsugi/scripts/mcp_client.py --out DIR --request-file REQUEST.txt \
    --then kintsugi_problem_type_support --then kintsugi_freeze_check \
    -- kintsugi/scripts/mcp-server.sh --trace DIR/trace --hide-device NODE --work-dir DIR/work
```

Before it builds, the client checks four things. The server lists each tool the client will call.
Each planned call fits the schema the tool advertises, in its argument names, its required
arguments and its number bounds. `modes.library.available` is true. The parse is `ready` with mode
`library`.

The other checks of the exchange stay manual. Make them on `capabilities.json` and
`parsed-request.json`. They are `no_existing_logic`, `origami_ranking` for the architecture with
its `device_profile`, `source`, `data_types`, `coverage.passes` and `effective_request`.

The client stops at a question, which is a `needs_input` answer or a parse that is not `ready`.
When the job ends it prints the job's support table, which says what was built per data type and
transpose, and then the verdict line. It exits 0 only when the job state is `succeeded` and every
`--then` tool answered.

A `--then` tool gets this session's job ID, which its arguments cannot replace, and the JSON object
written after `=`. `@FILE` in that place reads the object from a file. A second call of the same
tool is saved as `<tool>-2.json`.

## Steps 4 and 5 on several hosts

Steps 4 and 5 build on one host. The command line of
[`driver.py`](../../advisor/zeroshot/driver.py) builds the same job on any number of hosts. Each
host builds one share of the libraries and shares nothing with the others while it builds, and one
command merges the shares into the job. [Shares](shares.md) describes the design.

### What every host needs

Every host needs the same checkout and Python environment at the same path, the same ROCm
installation (the compiler, the HIP version and the libraries they load) and the CPU-only variables
of step 4.

Every variable Kintsugi and the generator read must have the same value on every host. For
Kintsugi that is every `KINTSUGI_*` variable except `KINTSUGI_CPU_BUDGET`,
`KINTSUGI_WORKER_MEMORY_MB`, `KINTSUGI_COVERAGE_CACHE`, `KINTSUGI_MX_WORKERS` and
`KINTSUGI_CACHE_DIR`. For the generator it is `Tensile_*`, `TENSILE_*`, `ROCM_VERSION`, `ROCM_PATH`,
`HIP_PATH` and the others that [shares.md](shares.md) lists.

Hosts that build one job share nothing. A share and the merge do not use `KINTSUGI_COVERAGE_CACHE`
while they build, and each says so in one line. They refuse a cache directory inside `<out_dir>` or
`<out_dir>.shares`. The one thing they can read in common is a prepared cache, which the first
command below makes.

Unset the compiler launchers (`Tensile_ASM_COMPILER_LAUNCHER`, `Tensile_CXX_COMPILER_LAUNCHER`) and
the generator's debug switches (`ENABLE_DEBUG_STINKYTOFU_ASM`, `ENABLE_DEBUG_STINKYTOFU_LOGICAL`).
A share and the merge refuse to start when one of them is set.

`<out_dir>` must not exist, and it must not lie inside the Kintsugi package, the generator or the
rocisa module. Every host must see it under one resolved path. Its parent directory is at the same
path on each host, with no symbolic link that hosts resolve differently. The records carry that
path and the plan's digest covers it. A share built where the job resolves to another path is not
merged, and the merge says so.

```
build again share K (<its directory>: it was built for the job '<that path>': every host must resolve the job to one path, and this one resolves it to <path>)
```

Keep the path short. A share stages its libraries below
`<out_dir>.shares/K-of-N/<16 hex digits>/tree/<name of out_dir>`. It refuses to start if that path
with 1024 more bytes is longer than a path may be on the host.

### Commands

Optionally, once, before the shares, probe ARCH into a directory that every host can read.

```sh
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --coverage-cache <cache_dir> --prepare
```

Every share and the merge then take `--coverage-cache <cache_dir> --read-only-cache`.

Build share K of N on any host, in any order. Each share writes
`<out_dir>.shares/K-of-N/<a new directory>`.

```sh
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --share K/N
```

As a Slurm array of N tasks, submit `sbatch -a 1-N share.sh`, where `share.sh` runs this command.

```sh
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> \
    --share "$SLURM_ARRAY_TASK_ID/$SLURM_ARRAY_TASK_COUNT"
```

A plain loop over machines reached with ssh also works. Set the same environment on each machine.

```sh
for K in 1 2 3; do ssh "host$K" "cd <checkout> && <the share command with $K/3>" & done; wait
```

Then merge, once, on any host that can read `<out_dir>.shares`.

```sh
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --merge-shares N
```

### Rules for a share

Give every share and the merge the same request options, which are the type, variant, pin and
attach options. A share built from another plan is not merged. The worker count and the helper
count are each host's own.

A share is a build of its own and takes the CPUs a build takes. Shares that run at the same time on
one host must divide its CPUs among them. Give each share its own worker count with `--workers`, a
Slurm allocation or `KINTSUGI_CPU_BUDGET`. Each of the three bounds the libraries and the discovery
probes of a share and of the merge.

A share prints `SHARE K/N: ... outcome sha256 ...` and exits with one of these statuses.

| Exit status | Meaning |
|---|---|
| 0 | The share is complete, every library of it was built, and the file-read audit of its session holds no refused read |
| 1 | The share is complete, but a library failed or its session refused a read |
| 2 | The share refused to start or to write its outcome. The reason is printed. An attempt whose outcome was refused is dead |

A share that was stopped leaves no `outcome.json`. Run that share again. Nothing of an attempt
without an outcome is read, and its directory can be removed. A command that was killed alone
leaves the processes it started running, as any build does. End them on that host before you run
the share there again. What they still write goes into the dead attempt.

A complete share is taken as it is, failed libraries included, as a build on one host keeps them.
To replace a share, remove its directory, which the share names, and run that share again. Of
several complete attempts the merge takes the first, by directory name, that it can take.

Only a directory `<out_dir>.shares/K-of-N/<16 hex digits>` with an `outcome.json` is an attempt of
a share. A copy under another name, a link, or a directory without an outcome is not read, and the
merge says so. Do not copy or rename attempts. Build the share again.

### Rules for the merge

The merge names the shares that are missing or cannot be taken, with the reason, and creates
nothing until every share is whole. Build those shares again and merge again. The merge refuses an
`<out_dir>` that exists.

A merge is finished when its command has printed the verdict line and exited. The verdict line is
`CHECKS PASSED`, `CHECKS FAILED` or `FAILED: N libraries in <out_dir> ...`. If the merge failed or
was stopped before that and left an `<out_dir>`, remove the directory and merge again, whatever it
holds. Make it writable first if it was frozen. A frozen job whose command did not end may lack the
file-read audit of its session. A merge changes nothing in the shares.

The merge checks every file of every share against the share's outcome and against its own plan,
and it reads the file-read audit of each share's session itself. It cannot know whether a whole
attempt was replaced by another consistent one. To compare, the `outcome sha256` each share printed
is in the job's `shards` section as `outcome_sha256`.

`--mixed-cpus` on the merge takes shares built on another CPU model. The job records the option.
Compare such a job with one built on a single CPU model before you rely on it.

### A prepared cache

Each share runs discovery without a coverage cache, and so does the merge. N shares pay for the
probes N times, in parallel, and the merge pays once more. A prepared cache spares them that. The
prepare command probes once, with the checkout and the toolchain of the hosts. A share or the merge
that is given `--coverage-cache <cache_dir> --read-only-cache` plans from the cache and probes
nothing in its place.

Where the cache has no entry for a host, the command says what is missing and makes nothing.
Another checkout, toolchain, scorer or device profile has no entry. Prepare again.

Keep `<cache_dir>` outside `<out_dir>`, `<out_dir>.shares` and the directory they stand in, and
outside the checkout, which holds the package and the generator. Keep no temporary or working
directory inside it. The command refuses each of these. Prepare without a compiler launcher, as the
shares are built. Prepare before any build writes into `<cache_dir>`, and never while one does.
The job's audits name the job's own paths, as those of a job built on one host do.

### Checking the job

The job is checked with steps 6 and 7 like any other, except for the trace review. `attest` refuses
a job made from shares, because one trace cannot cover the processes that built them. The external
audit is therefore not available for such a job, and neither is an acceptance check that passes
with it (step 11). It is also not proven that a registered dataset was withheld from the build. The
file-read audit of each share's own session is in its directory, and the job's `shards` section
holds its sha256.

## After editing TensileLite generator sources

A context names a fingerprint of the generator's Python sources, so query records saved before a
change to a TensileLite generator source, for example `Solution.py`, join no document activated
after it. Ask the saved queries again with the space command line,
`python -m tensilelite.Kintsugi.space <command> <arguments>`. The planner's goldens hold results
only, so they fail only if the change alters a recorded result. If the results are meant to change,
run the golden tests with `KINTSUGI_UPDATE_GOLDENS=1`, review the difference and commit the goldens
they write in the same change.
[Planner parameter space](../planner/parameter-space.md) describes the commands and the goldens.

## Related pages

- [Check and evaluate a frozen job](runbook-evaluation.md) has steps 6 to 11.
- [Overview](overview.md) has the goal, the constraints, the terms and what the verdict means.
- [Problem types](problem-types.md) explains the coverage probe and its verdicts.
- [Scoring](scoring.md) describes the scorer, the device record and the device profile.
- [Shares](shares.md) and [merging shares](merging-shares.md) describe how a job is built as shares
  and merged.
- [Read guard](read-guard.md) describes the read guard, its audits and the trace review.
- [Design decisions](design-decisions.md) says which steps the code enforces and which are the
  operator's.
- [The gfx1201 case study](case-study-gfx1201.md) reports the experiment that led to this
  procedure. The experiment did not follow these steps.
- [The MCP server](../mcp-server.md) describes the server and the two scripts.
