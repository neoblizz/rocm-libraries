# Write, validate, publish and freeze

This page covers the last steps of a zero-shot build. It says how a selected set of kernels becomes
a logic file, which checks decide whether that file is published, what the verdict of a job means,
what the driver records about the job, and how the freeze seals the result. Read it when you need to
know what a published library or a job verdict means, or why a freeze was refused.

## The steps and what each guarantees

Each library is built by a worker process of its own
([Workers and the CPU budget](workers-and-budget.md)). When the round loop of the selection check
has stopped ([The round loop and the selection check](selection-check.md)), the worker writes,
validates and publishes its library. When every worker has ended, the driver checks the job as a
whole, writes the job record and freezes the job.

| Step | Run by | What it guarantees |
|---|---|---|
| Write | The library's worker | The selected kernels are in one Origami logic file with fresh solution UIDs |
| Validate | The library's worker | TensileLite's logic check has read a staged copy of the file, and so has TensileLite's loader where the generator is installed |
| Publish | The library's worker | A file is in the job directory only if the logic check accepted it and the loader did not reject it |
| Driver checks | The driver | No library stays published unless every worker has a clean file-read audit. The problem-type coverage check and the verdict are recorded |
| Freeze | The driver | When the freeze succeeds, the sealed files are the bytes the workers validated, and a later change to any of them shows when the freeze is verified |

## Write the logic file

The writer emits an Origami logic file. Its header has `LibraryType: Prediction` and
`CUCount: None`, and every solution gets a fresh SolutionUID. Each solution stores only the fields
that differ from `defaultSolution`, as TensileLite's `createLibraryLogic` does.

`DeviceNames` holds the architecture's chip IDs where TensileLite predicates on them. For every
other architecture it holds `["Device 0000"]`, the placeholder that TensileLite's own converter
writes. The list is never empty, because the chip-ID check of a hipBLASLt build refuses an empty
list.

The writer is in [oracle.py](../../advisor/zeroshot/oracle.py), and
[synth.py](../../advisor/zeroshot/synth.py) calls it for one architecture, type and layout.

## Validate the staged copy

The file is first written as a staged copy, in a temporary directory of its own inside the job's
output directory. Libraries of other layouts can be written to the same output directory at the same
time, and the staged copy keeps the checks apart from them. Two checks read that copy.

The first is TensileLite's library loader, called through
[advisor/library.py](../../advisor/library.py). It loads the file without sample sizes and reports
`accepted`, `refused` or, when the generator is not installed, `unchecked`. If the loader
invalidates some of the kernels that TensileLite derived from their parameters, the worker writes
the file again without those kernels and records them as withdrawn by the loader. The selection
check of that library then fails and names them.

The second is TensileLite's logic check, the command that a hipBLASLt build runs on its logic files.
The oracle module runs it as a subprocess.

```
python -m tensilelite logic FILE --architecture ARCH --use-bundled-known-bugs --check-all
```

A file that fails this check is rejected.

## Publish

The worker publishes the file under the job's output directory if the logic check accepts it and the
loader says `accepted` or `unchecked`. A logic file is never published over an existing file. The
table gives the outcome of the library's row in each case.

| Logic check | Loader | Published | Outcome of the row |
|---|---|---|---|
| Accepts the file | `accepted` | Yes | `built` |
| Accepts the file | `unchecked`, because the generator is not installed | Yes | `written_not_loaded` |
| Accepts the file | `refused` | No | `failed` |
| Rejects the file | Any | No | `failed` |

The selection check does not decide publication. It controls when the round loop stops and it
records its reasons, so a library whose selection check did not pass is published like any other.
The job verdict is where the selection checks count. [Overview](overview.md) lists the separate
decisions that the word "built" can stand for.

## Driver checks

When the workers have ended, `build_all` in [driver.py](../../advisor/zeroshot/driver.py) checks
their file-read audits. If the audit of any worker is missing or not clean, the driver moves every
library of the job to `withdrawn-audit/` and marks each one withdrawn. An audit is not clean when it
records a refused read or when the helper processes of its library are not all accounted for
([The read guard](read-guard.md)). A logic file that no worker record names is moved too. Such a
file is left by a worker that died after it published.

The driver then runs the problem-type coverage check
([The problem-type coverage check](coverage-check.md)), computes the verdict and writes the job
record.

## The job verdict

The verdict of a job is `checks_passed`, `checks_failed` or `failed`. The checks that
`checks_passed` requires are called the build checks. They are the following.

- The outcome of the job is `built`. That requires every library row to be `built` and the
  problem-type coverage check to pass.
- Every library is accepted by the loader and has a passing selection check.
- The workers ran with the search settings that the job recorded.
- Every worker has a clean file-read audit.
- The session ran under an active read guard that recorded no violation.
- Every required setting is met.
- The build record holds its values.

`checks_failed` means that the job holds published logic files and a build check did not pass. The
verdict names each such check. `failed` means that the job holds no published logic file, or that
its freeze was refused. A job holds none when no worker published one, or when the driver withdrew
every one.

The driver computes the verdict before the freeze, and the freeze seals it. A job whose freeze is
refused is `failed`. A finished job is published with the final verdict, which also requires that
the freeze verifies under the digest the build issued. In a build through MCP the job runner
computes the final verdict again. The job state that an MCP client sees and the first text line of
the tool result follow the final verdict.

## The job record

The job record is `zero-shot-job.json` in the job directory. It holds the scope of the job, the
outcome of each library, the state of the file-read audits, the result of the coverage check, the
request assumptions, the build record and the verdict. Under `written` it holds the sha256 of each
worker record, each audit and each published logic file, as its worker returned it to the build. The
freeze uses those hashes. The generated reference names the schema of the record and documents the
module that writes it ([API reference](../api-reference.md)).

The build record says what built the job. It identifies the build by the commit and whether the tree
had local changes, by the hashes of the sources, the scorer and the toolchain, and by the limits and
the search settings the workers ran with. It also records the device masks and the device nodes of
the session, and the directory the session started in, which the trace review uses to resolve
relative paths. It is collected by [provenance.py](../../advisor/zeroshot/provenance.py) before the
read guard starts, because it runs git, and its git queries are limited to the relevant paths.

A value of the build record that is unavailable fails the build checks. So does a value that is
recorded as a status without its content.

## The support table

The job record also carries `support_matrix`, a summary of the job that a person can read. It is
built by [support.py](../../advisor/zeroshot/support.py). The table has one row per data type,
written `input->output/compute`, and one cell per transpose. Supported data types that a narrower
request left out have rows too.

| Cell | Meaning |
|---|---|
| `passed` | A library was built, TensileLite's loader accepts it and the library's selection check passed |
| `built` | A library was built and the loader accepts it, and no passed selection check is recorded for it |
| `failed` | The type and transpose were requested and are supported, and the job has no built library for them |
| `not_requested` | The type and transpose are supported on the architecture, and the request left them out |
| `not_supported` | The hipBLASLt API cannot request it, or TensileLite or the architecture has no kernel for it |
| `not_buildable` | A TensileLite kernel assembles, and Kintsugi cannot build a library from it |
| `undetermined` | No kernel assembled and nothing explains why |
| `check_error` | The support check itself failed |

The cell of a built library also gives its kernel count. A data type with MX cases has one more cell
per transpose, which counts the libraries of that transpose's MX cases. The `text` member of the
table holds the same table as lines. The table holds no path and no time, so two builds of one
request have the same table.

The following command prints the table of a job directory.

```
python -m kintsugi.advisor.zeroshot.support JOB
```

For a job record that has no stored table, the command computes one from the record. That table
lacks the supported data types that a narrower request left out, because such a record does not list
them.

## The freeze

The freeze, in [freeze.py](../../advisor/zeroshot/freeze.py), is the last step of the build. The
driver attempts it for every job that still holds a published logic file after the driver checks. A
job whose libraries were all withdrawn is not frozen. The freeze first reconciles what is on disk
with what the workers reported and then seals the job.

### Reconcile

For each published library the freeze reads the worker's record, the worker's audit and the logic
file itself. All of the following must be true.

- The bytes on disk have the sha256 that the worker validated and published.
- The record names that file and that library.
- The record's kernel list is not empty and its solution UIDs are distinct.
- The kernel count of the job's row and the kernel count of the record agree.
- The solutions in the file are exactly the UIDs of the record.
- The file-read audit of that worker is clean.

Every logic file, worker record and audit that is about to be sealed must also have the sha256 that
its worker returned to the build, which the job record keeps under `written`. A file that was
edited, added or removed after its worker finished is therefore not sealed, even if the hash in the
record was edited with it.

The logic file, the worker's record and the worker's audit are each read once, so the bytes that are
parsed are the bytes that are hashed. The job record is sealed with the sha256 of the bytes the
build wrote. The freeze therefore cannot seal bytes that were not validated, or a kernel list that
is not the list of the file.

The audit of a helper process is the exception. In the turn of its library it is judged from one
read, and it is hashed from a second read after the loop. The freeze is refused if the second read
does not have the sha256 that the worker returned. A change that was put back by then is not seen.
An audit that a check process read ahead is sealed as it was judged
([Check processes](check-processes.md)).

The freeze is refused on any mismatch. It is also refused when the job holds a logic file that is
not a published library. The job then fails.

### Seal

The freeze writes three files.

- `libraries.sha256` lists the sha256 of each published logic file.
- `freeze.json` holds the digest of that list and the sha256 of the job record, of each library
  record and of each audit. It also repeats the published libraries with their solution UIDs, the
  verdict, the coverage check and the build record.
- `FROZEN` holds the sha256 of `freeze.json`. This is the digest the build issues for the job.

The form rows of the coverage check (`coverage-forms.json`) are frozen with the records.

The sealed files and the library directories are then made read-only in place. The job root stays
writable, because the evaluation writes into `evaluation/` below it. Read-only modes are not
tamper-proof. The owner can undo them, and the hashes are what a verification relies on.

### Verify

Two entry points recompute every hash of a freeze. One is the MCP tool `kintsugi_freeze_check`,
which serves the jobs of its own session. The other is a command that works on any job directory.

```
python -m kintsugi.advisor.zeroshot.freeze verify DIR
```

The answer is `verified`, `not frozen` or `mismatch` with the first file that differs. Frozen files
that are writable are listed in the answer and are not relied on.

Both entry points check the files against the freeze that the directory holds. Only the tool also
knows the digest that the build issued, because the server remembers it for its session. The tool
therefore reports a freeze that is consistent in itself but is not the one the build issued as a
mismatch. The command has no such digest. It prints the digest of the freeze it verified, and a
caller who kept the digest that the build issued compares the two. Without that comparison, a job
whose owner edited it and sealed it again verifies.

The evaluation tools refuse a job whose freeze does not verify, so no evaluation step can start
before the freeze. They read libraries by their path under the verified directory, so a job that was
moved is evaluated from where it is.

## After the freeze

The steps after the freeze run on the CPU as well. They plan and record a GPU evaluation that runs
outside Kintsugi, and they check Kintsugi's own records. None of them tests a kernel's output.
[Evaluation after the freeze](evaluation.md) describes the plan, the result sets and the acceptance
check, and [Run-time conditions](run-time-conditions.md) describes the requests the plan times
beyond the base request.

## Related pages

- [The round loop and the selection check](selection-check.md) describes what precedes the write.
- [Workers and the CPU budget](workers-and-budget.md) describes the worker processes that run these
  steps.
- [Stage records](stage-records.md) describes the timing each of these steps leaves in the records.
- [Check processes](check-processes.md) describes how the coverage check and the freeze parse logic
  files in parallel.
- [A job built as shares](shares.md) describes a build spread over several hosts, which ends with
  the same driver checks and freeze.
- [The read guard](read-guard.md) describes the file-read audits the driver checks.
- [Evaluation after the freeze](evaluation.md) describes what a verified freeze allows.
