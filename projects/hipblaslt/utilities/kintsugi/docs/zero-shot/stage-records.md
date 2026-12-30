# Stage records

This page describes the timing that a zero-shot build keeps for each stage of each library and of
the job. It says which stages exist, what is measured for each, and which measurements a platform
cannot give. Read it when you want to know where a build spent its time or memory, or when you
compare two builds of one request.

## What a stage record is

Every library record and the job record carry a `timing` section. It names its clock, the monotonic
clock, and holds the CPUs the build saw, the stages in order and a total. The recorder is
[stages.py](../../advisor/zeroshot/stages.py). The generated reference names the schema of the
section and documents the recorder ([API reference](../api-reference.md)).

Two builds of one request have the same stages in the same order, with the same counters. Only the
measurements differ. The identity check of two finished jobs compares everything but the
measurements ([Comparing two frozen jobs](job-identity.md)).

## What each stage measures

A stage holds the following measurements.

- Its wall time.
- Three CPU times. The first is of the process with all its threads, the second of the thread that
  recorded the stage, and the third of the descendant processes that ended and were waited for
  during the stage.
- The peak resident memory of the process and of its waited-for descendants. Both values are
  cumulative peaks of the run, because the operating system reports no separate peak for a stage.
- `workers`, the number of library or probe processes the stage may run at once. It is the pool size
  the driver chose and does not reserve CPUs.
- `processes_started`, the number of processes the process started with `subprocess` or
  `multiprocessing`, pool workers included. A process is counted when its launch returns. A launch
  that fails is not counted, and a worker that dies later is.

Some measurements can be missing, and a missing measurement is null.

- `processes_started` needs `sys.monitoring`, which exists from Python 3.12 on. It is null on an
  older Python.
- `native_processes_started` is always null. Processes that native code starts, such as the
  assembler runs of rocisa, cannot be counted from inside the process. Their CPU time is in the
  children's CPU time.
- Without the `resource` module the children's figures and the memory figures are null. The times
  remain.

Figures of the whole process include every thread of the process. Jobs that run together in one MCP
server therefore share them.

The `cpus` part of the section gives three counts. `machine` is the CPUs of the machine. `affinity`
is the CPUs the process may run on. `available` is TensileLite's `availableCPUCount`, which is the
affinity limited by the cgroup quota and by `KUBE_CPU_REQUEST`.

## Stages of a library

| Stage | What it covers |
|---|---|
| `setup` | The oracle and the epilogue probe |
| `mode` | The choice between MI (matrix-instruction) and MAC (vector) kernels |
| `sizes` | Shape sampling |
| `seeds` | The starting kernels |
| `search` | The MAP-Elites search |
| `round` | One stage per round of the selection check, with the index of the round |
| `final_test` | The final test sample |
| `attach` | The attachment of required epilogue features. Present only when such features are required |
| `write` | Writing the logic file |
| `check` | The loader and the logic check |
| `publish` | Publication |

Each stage also records the change in two counters of the search, the derivations of its oracle and
the calls of its scorer. The `attach` stage adds the number of its trials and of their derivations,
because its trials derive with oracles of their own.

A library that fails keeps the stages it reached.

## Stages of the job

| Stage | What it covers |
|---|---|
| `request` | Only in a build through MCP. The time from the tool call to the start of the job. The types are enumerated here, before the job is admitted |
| `discovery` | Enumerating the problem types of the architecture |
| `provenance` | Collecting the build record |
| `synthesis` | Building the libraries. It records how many |
| `gate` | The problem-type coverage check. It probes the forms if nothing has probed them before |
| `record` | Assembling and writing the job record |
| `freeze` | The freeze |
| `verify` | The verification of the freeze |
| `reverify` | Only in a build through MCP. The job runner's own check of the freeze |

`zero-shot-job.json` holds the stages up to `gate` and the `discovery` entry described below. The
record is written with what had ended by then, and the freeze seals those bytes. The result that
`build_all` returns and the `job.json` of an MCP job hold the later stages too. The `elapsed_s` of
the job stops before the freeze.

The `gate` and `freeze` stages spend nearly all their time parsing logic files. The coverage check
parses the whole file of each MX library, and the freeze parses every published file. Both stages
keep `workers` at 1, because `workers` counts library and probe processes. The processes that parse
beside them show in `processes_started` and in the children's CPU time.
[Check processes](check-processes.md) describes them.

## Discovery, time to verdict and the freeze check

Three more entries stand beside the stages of the job.

`discovery` says what it cost to produce the matrix of problem types and the forms, measured where
they were produced. It has the same figures as a stage and two flags. `computed` is false when the
result was read from the disk cache. `in_run` is false when the server reuses a result that it
produced for another request, so that this job paid nothing for it.

`to_verdict_s` is the monotonic time from the start to the verdict that is published. In a build
through MCP the start is the start of the request.

`freeze_check` says what the freeze verification behind that verdict did. It is `verified`, `failed`
or `skipped`. It is skipped when nothing was written or when the freeze was refused. The last line
that the driver's command line prints ends with "(N s); freeze verified", "freeze verification
failed" or "not frozen" for the three cases.

## Related pages

- [Write, validate, publish and freeze](publishing.md) describes the steps that the last stages of a
  library and of the job time.
- [Check processes](check-processes.md) describes the parallel parsing inside the `gate` and
  `freeze` stages.
- [Workers and the CPU budget](workers-and-budget.md) describes the processes whose counts the
  stages record.
- [The round loop and the selection check](selection-check.md) describes the rounds that the `round`
  stages time.
