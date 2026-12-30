# Zero-shot runbook for checking and evaluating a frozen job

This page is the second half of the zero-shot procedure. It starts when the server of
[the build](runbook.md) has exited. Steps 6 and 7 check the job's records, its trace and its
freeze on the CPU. Steps 8 to 11 plan a GPU evaluation, record its results and run the acceptance
check. A person or an agent follows the steps in order.

The steps on this page use the command-line form of each check. Each check also exists as an MCP
tool, and [Command line or MCP tool](#command-line-or-mcp-tool) says why the command line is the
form to use once the server has exited.

Run the commands from `projects/hipblaslt/utilities`, as on the first page. `ARCH` is the target
architecture, `TRACE` is the trace file of step 4, and `<out_dir>` is the job's output directory.
A file name without a directory, such as `criteria.json`, is a file of your own in the working
directory.

## Step 6. Check the files

A build leaves four kinds of record, and each holds something different.

| File | Written by | Content |
|---|---|---|
| `<job dir>/job.json` (under `--work-dir`, and also the default `out_dir`) | the server's job manager | job state, error and the driver result |
| `<out_dir>/zero-shot-job.json` | `driver.build_all` | scope, outcome, coverage, per-library rows, audit counts, the support table (`support_matrix`) |
| `<out_dir>/<type>/record_<layout>.json` | each worker | the synthesis record and selection check of one library |
| `build-result.json` | the client | the final `kintsugi_job` answer |

The job record's coverage lists the pairs of type and layout a job must hold (`coverage.required`)
and the ones a library covers (`coverage.covered`). A complex type has nine layouts, so the count
of required libraries is not four per supported type.

First, check coverage again offline. Exit status 1 is incomplete coverage, and 2 is no verdict.

```
python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --job <out_dir>/zero-shot-job.json --variants --output report.json
```

If the coverage check fails, the job is frozen with a verdict of checks failed. Use it as it is, or
build the job again.

Second, review the external trace once the server has exited. The review is the command line of
[`attest.py`](../../advisor/zeroshot/attest.py).

```
python3 -m kintsugi.advisor.zeroshot.attest TRACE --job <out_dir>
```

The review refuses a job whose session was not traced. It also refuses a trace that does not show
this job's server, its job record and every worker, failed ones included. A line it cannot read or
a path it cannot resolve makes the result `inconclusive`. Relative paths are resolved from the
directory the server started in, which the job records as `provenance.cwd`. The review keeps a gzip
copy of the trace in `<out_dir>/evaluation/`, and the acceptance check reviews that copy again.

The file-read audits are checked elsewhere. The build checks the audit of every worker, and a bad
one withdraws every library. The freeze checks them again. The server's audit,
`library-free-audit.json`, closes with the session, and each job records its violation count. That
audit and that count include the processes that discovery probed in.

### The review inside the build's session

In the build's session, `kintsugi_strace_review` makes the same review of the trace as far as it is
written at that moment. The trace file must be under an evaluation root of the server. The review
needs the job's server, its job record and its workers up to their exit. It is refused until the
trace holds them, and a line that is cut off makes it `inconclusive`. A clean review lets the
`external_audit` check of `kintsugi_acceptance_check` pass in that session. The review with
`attest`, after the server has exited, covers the whole trace and replaces that record.

## Step 7. Verify the freeze

The freeze is the build's last step and needs no action. It records the sha256 of each published
logic file and of the list, and the job record with the seed, the limits, the source commit and the
scorer hashes. It writes a `FROZEN` marker and sets read-only modes. [Publishing](publishing.md)
describes it. `kintsugi_freeze_check` recomputes the freeze in the build's session. After the
session, use the command line of [`freeze.py`](../../advisor/zeroshot/freeze.py).

```
python3 -P -m kintsugi.advisor.zeroshot.freeze verify <out_dir>
```

The command exits 0 when every hash matches and prints the verdict the freeze sealed. Nothing may
run on a GPU before this point, and no evaluation step accepts a job whose freeze does not verify.

## Step 8. Write the acceptance criteria before any GPU job

The acceptance criteria are the speedups the evaluation must reach. Write them down before anything
is measured, as a `kintsugi.acceptance-criteria/1` document in a file of its own. The commands
below call that file `criteria.json`. The numbers in this example only show the form.

```json
{"schema": "kintsugi.acceptance-criteria/1",
 "criteria": {"min_speedup": 0.9, "min_geomean_speedup": 1.0, "max_slower_fraction": 0.25},
 "source": "<who set the criteria, and where that is recorded>"}
```

The criteria are over the fresh evaluation sizes. The document holds at least one of the three.

| Criterion | Meaning |
|---|---|
| `min_speedup` | The baseline time over the zero-shot time of the slowest case |
| `min_geomean_speedup` | The geometric mean of that ratio |
| `max_slower_fraction` | The fraction of cases whose ratio is below 1 |

Step 9 attaches the criteria to the plan. They cannot be attached or changed once the plan is
published. The acceptance check evaluates each criterion on the recorded measurements.

Anything else a reviewer asks for is a policy input for the reviewer, and the check does not
evaluate it. Examples are a regression count over matched cases, clean CPU suites and an
independent review.

The output of a kernel is not a criterion. A configuration TensileLite accepts is taken as valid
(step 11).

## Step 9. Draw the evaluation sizes and publish the plan

Run these commands after the server has exited, in the environment of step 4. They are the command
lines of [`evaluation.py`](../../advisor/zeroshot/evaluation.py) and
[`challenge.py`](../../advisor/zeroshot/challenge.py). The last two refuse a job whose freeze does
not verify.

```
python3 -P -m kintsugi.advisor.zeroshot.evaluation methodology
python3 -P -m kintsugi.advisor.zeroshot.challenge <out_dir>
python3 -P -m kintsugi.advisor.zeroshot.evaluation plan <out_dir> \
    --bench-help bench-help.txt --acceptance-criteria criteria.json --dataset <dataset>
```

The plan is published once. `<out_dir>/evaluation/plan.json` is never replaced, and a second `plan`
command is refused. The methodology options, the help capture, the criteria and the dataset
therefore all go into this one command.

### The methodology

`evaluation methodology` prints the methodology a plan will use and where each entry comes from.
Without an option that is the default methodology, which
[evaluation methodology](evaluation-methodology.md) describes. `--overrides` with a file changes
single entries of it, such as `{"settings": {"icache_flush": {"value": true}}}`. `--methodology`
with a file replaces it. Give `evaluation plan` the same option, and the plan records which one it
used.

### The evaluation sizes

`challenge` draws the set of evaluation sizes for this freeze once, writes it to
`<out_dir>/evaluation/challenge/` and prints the set's manifest. The seed is a hash of the
architecture and of the digest of the frozen library list. The fresh draws leave out every size
that a search of the job gave its scorer. The command refuses a library whose synthesis sizes are
not in the freeze. It also refuses caps that would leave a library without a fresh case. Run again,
it checks the stored set and never redraws it.

### The plan

`evaluation plan` derives the timing cases from `coverage.covered`, conjugate layouts included, and
from the frozen kernels, with the commands of the methodology. The methodology maps each problem to
the bench's type and transpose flags, and every template must bind what its step is about.

Library paths in the commands are relative to the job directory. Each side's command names that
side's directory, which is the `library_dirs` setting. Override the two paths before planning if
the defaults do not suit the run.

`bench-help.txt` is the `--help` output of the bench that will run. With it, every flag of the
methodology is checked against that bench. Without it the plan records `flags_validated: false`,
and the acceptance check's `bench_flags` check stays unavailable.

`criteria.json` holds the acceptance criteria of step 8.

`--dataset` registers an external dataset as held out. Leave it out when there is none. The file
must have been under a deny path during synthesis (step 4). Registration records the file's sha256
and whether the read guard of the session and of every worker refused it. None of its cases is
planned or checked. A server cannot register the file, because it never reads a path it is denied.

The command prints `plan_sha256` and its value, the sha256 of the published plan. Save it outside
the job directory. Steps 10 and 11 need it, and it shows later that the plan was not replaced.

### Diagnostic plans

A plan is an acceptance plan or a diagnostic plan, and the first line the command prints says
which. A job evaluated under a diagnostic plan cannot pass the acceptance check. The command prints
a `diagnostic:` line for each reason the plan is only diagnostic.

An incomplete freeze makes the plan diagnostic. Step 7 prints the verdict of the freeze. Such a job
is planned only when `--acknowledge` gives the JSON list of the verdict's reasons, verbatim.

A run-time condition that the libraries admit and the methodology does not state is a reason. The
default methodology states every condition of a stock library. It keeps the host alpha and the
paddings at the product dashboard's values and the workspace at the bench's default. A library's
base cases time those values, so the plan adds no case for them. Without a batched base case
nothing times a strided batch, and the plan's row says so.
[Evaluation methodology](evaluation-methodology.md) lists the values, and
[evaluation settings](../evaluation-settings.md) shows how an override times another one.

A base case that does not issue the library's base request is a reason with a `diagnostic:` line of
its own, and the conditions are then named too.

## Step 10. Run the plan on a GPU, outside Kintsugi

Kintsugi runs no GPU job. The plan lists what to run. `steps.timing` has one entry per case and
side, and `steps.library_load_proof` is the load proof.

1. Run the command of the load proof from the job directory. The default command checks the frozen
   logic files against `libraries.sha256` and needs no built library. Run it before the build, to
   confirm that the logic files are the ones the freeze sealed.
2. Build the two sides from the same source. For the zero-shot side replace only the logic files of
   the frozen libraries, in every CU directory and chip-ID directory of the architecture. Stage each
   side's built library at the directory the plan names for it.
3. Collect what the plan's `library_load_proof.evidence` asks of each side. With the default
   methodology that is one launch of the side's command before its timing, with
   `HIPBLASLT_LOG_LEVEL=4`, and the sha256 of every file in the directory that the log names.
4. Run each timing entry's `options` as the plan gives them, from the job directory. Capture the
   UID of the kernel each case launched, on both sides, as the plan's `uid_capture` says.
5. Write the results as `.json` files in one directory. Each file holds an array of rows.

Kintsugi reads at most 512 files and 64 MiB in total from that directory, so batch the rows. One
file per row exceeds the limit on a full plan.

Every row carries the entry's `id`, the `freeze_digest` and the `plan_sha256`. A timing row adds
the entry's `options` unchanged, `time_us` and `solution_uid`. The load-proof row adds
`loaded_sha256`, the sha256 of every logic file the zero-shot side was built from. `record` checks
that this list holds every digest of `libraries.sha256`. The evidence of the third item is not a
row. Keep it with your own record of the run.

The plan holds no correctness test, and no row carries a pass or fail verdict of a kernel.

## Step 11. Record the results and run the acceptance check

Both commands need the `plan_sha256` of step 9. They run on the CPU, in the environment of step 4,
because the replay of the kernel selection ranks with the scorer of step 2. The second is the
command line of [`acceptance.py`](../../advisor/zeroshot/acceptance.py).

```
python3 -P -m kintsugi.advisor.zeroshot.evaluation record <out_dir> <results dir> --plan-sha256 <plan_sha256>
python3 -P -m kintsugi.advisor.zeroshot.acceptance <out_dir> --plan-sha256 <plan_sha256> \
    --result-set-sha256 <result_set_sha256>
```

### Record

`record` checks the rows against the plan. It needs one result per planned step, the executed
options, the launched UIDs and the library-load proof. It replays the runtime's dispatch for every
timed case and stores the rows as a result set under `<out_dir>/evaluation/result-sets/`. It writes
`evaluation/results.json` and prints `checks_passed`, or `checks_failed` with the reasons. It exits
0 only when every check passed. A later `record` adds a result set, and the latest one is the one
evaluated.

`record` also prints the number of the result set it stored and its `result_set_sha256`. Keep that
digest with the `plan_sha256`. A row with a number out of range or a field of a wrong type is named
as malformed and is not stored. A results file that repeats a JSON field is refused.

`kernel_match` in the results says whether every timed case launched the kernel that the CPU replay
of the runtime's selection picks. Kintsugi has no CPU replay of the baseline library's dispatch, so
`baseline_kernel_match` is unavailable. `record` prints `checks_failed` with that reason, and the
acceptance check lists `baseline_kernel_match` as unavailable, which is not a pass.
[Limitations](limitations.md) has the details.

### Acceptance

`acceptance` is advisory and changes nothing. It derives everything again. That covers the freeze,
the verdict, the problem-type coverage check, the trace review of step 6, the plan, the results,
the kernel match and the acceptance criteria. The two digests hold it to the plan that was
published and the result set that was recorded. It prints each check as pass, fail or unavailable,
and it exits 0 only when every check passes.

Neither command reads a pass or fail verdict of a kernel. A configuration TensileLite accepts is
taken as valid. A kernel that computes a wrong result is a TensileLite codegen or validation bug,
to be fixed there.

## Command line or MCP tool

The MCP tools for the checks of steps 7 to 11 are `kintsugi_freeze_check`,
`kintsugi_evaluation_sizes`, `kintsugi_evaluation_plan`, `kintsugi_record_evaluation` and
`kintsugi_acceptance_check`. A tool and its command call the same functions and write the same
files, but the tools serve only the session that built the job. Three facts make the command line
the form to use after the build.

- The trace is complete only once the server has exited.
- A job cannot be looked up after its server has exited.
- A server never reads a dataset under one of its deny paths.

`kintsugi_strace_review` is the tool form of the trace review of step 6, for the session that built
the job. [MCP tools](mcp-tools.md) describes the tools.

## Related pages

- [Build a library](runbook.md) has steps 0 to 5 and the build on several hosts.
- [Publishing](publishing.md) describes the freeze and what it seals.
- [Read guard](read-guard.md) describes the audits and the trace review.
- [Evaluation](evaluation.md) describes the evaluation sizes, the plan, the record and the
  acceptance check that these commands run.
- [Evaluation methodology](evaluation-methodology.md) describes the default methodology, and
  [evaluation settings](../evaluation-settings.md) lists its settings and shows how to override or
  replace it.
- [Design decisions](design-decisions.md) says which steps the code enforces and which are the
  operator's.
- [MCP tools](mcp-tools.md) describes the tool forms of these checks.
- [Limitations](limitations.md) says what the evaluation tools do not cover.
- [The GPU evaluation of the gfx1201 libraries](case-study-gfx1201-evaluation.md) reports two
  evaluations that ran as scripts, before these commands existed.
