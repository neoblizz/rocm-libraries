# The read guard

A zero-shot build must read no existing logic file and no built library. The read guard refuses such
reads where Python makes them, inside every Python process of a build, and records what it saw
opened and what it refused. This page describes what the guard denies, where it runs, how its audits
decide a job, and what it cannot see. Read it when a job fails for an audit reason, or when you need
to know how far the "no existing logic" constraint is enforced.

## What the guard is

The guard is a Python audit hook (PEP 578), implemented as `LibraryFree` in
[guard.py](../../advisor/zeroshot/guard.py). The hook runs inside the process. It checks file opens,
directory listings, file copies and renames.

A denied access raises `PermissionError` and is recorded as a violation. Every path that the hook
sees is recorded in an access log. Together they form the file-read audit of that process. The audit
covers the accesses that Python makes through those calls and nothing else.

The guard is not a sandbox. The section on what the guard does not see states its limits.

## Where a guard runs

A server started with `--no-existing-logic` runs as a whole under the guard. The mode is chosen by
the server flag and never by a request. In this mode library builds are zero-shot builds, and the
tools that need the logic tree are refused ([Zero-shot MCP tools](mcp-tools.md)). The driver's
command line runs under a guard in the same way.

The session guard of a server has these rules.

- It denies the logic root, the paths in `KINTSUGI_DENY_PATHS` and every entry that existed in the
  work directory when the server started. Such an entry can be the job of another session.
- It allows the work directory.
- It writes its audit to `library-free-audit.json` in the work directory.

Every library worker installs a guard of its own, and so does every helper process. Check processes
are guarded while they parse ([Check processes](check-processes.md)).

The build record is collected before the guard starts, because it runs git.

## What the guard denies

Three kinds of rule decide whether a path is denied.

- Denied roots are directories given to the guard, such as the logic root.
- Denied path fragments identify an existing kernel library wherever it is, for example
  `/Tensile/Logic/`.
- Denied file names are the names of installed or built kernel libraries, for example
  `TensileLibrary*` and `*.hsaco`.

The guard module holds the full lists of fragments and names.

The rules are applied in this order of precedence.

- A file name of a built library is denied everywhere, including inside an allowed root.
- Between an explicitly denied root and an allowed root, the deeper one decides, and an allowed root
  wins a tie. An entry that was in the work directory at startup therefore stays denied, because its
  root is deeper than the work directory.
- The fragment rules apply only when no allowed root contains the path.

Each path is checked twice, as the absolute lexical path and as its real path after links are
resolved. Byte paths are decoded first.

A worker's guard allows exactly one data file that derives from shipped logic, the evidence file of
the required epilogue features ([Required settings](required-settings.md)). Synthesis still reads no
logic tree.

## How the audits decide a job

The audits are inputs of the build checks of a job, which are the checks behind its verdict
([Write, validate, publish and freeze](publishing.md)).

- If the audit of any worker is missing or not clean, the driver withdraws every library of the
  job. An audit is not clean when it records a violation or when the helper processes of its library
  are not all accounted for. A helper is accounted for when it is listed once, exited with code 0
  and left an audit of its own process that holds no violation
  ([Helper processes](helper-processes.md)).
- The job record holds the session's part under `file_read_audit.session`. It states the server's
  process, the roots of the guard and the number of violations at the end of the job. A session
  counts as guarded only if the guard was checking the process.
- A job whose session had no guard, an inactive guard or a recorded violation fails its build
  checks.
- In a job built as shares, the session of every share counts beside the session of the merge
  ([Merging shares](merging-shares.md)).

The server's own audit file is closed with the session. That is why each job records the session's
state at its own end.

## What the guard does not see

The hook sees what Python opens.

- Access relative to a directory descriptor (`dir_fd`) is covered incompletely.
- Native code is invisible to the hook. That includes C extensions and the compiler and assembler
  subprocesses.

Native access is visible only to a trace of the whole process from outside. Kintsugi reviews such a
trace, and the operator has to make it.

The GPU is kept out by other means. A server that reads no existing logic refuses to start unless
`HIP_VISIBLE_DEVICES`, `ROCR_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` are all -1, which
`--require-masks` controls. Workers set only `HIP_VISIBLE_DEVICES` by default. Hiding the device
node is left to the operator.

## The trace review

The operator starts the server under `strace` with file and process tracing. The three device masks
are set first, because the server refuses to start without them.

```
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
strace -f -y -e trace=%file,%process,chdir,fchdir -o TRACE \
    python3 -P -m kintsugi.mcp --work-dir DIR --no-existing-logic
```

TRACE is the file that `strace` writes, and DIR is a fresh work directory. A server that was started
without `strace` leaves no trace to review. [The runbook](runbook.md) gives the rest of the
environment and a wrapper script that runs the same command.

The review of that trace is implemented in [attest.py](../../advisor/zeroshot/attest.py). It is
available as a command and as the MCP tool `kintsugi_strace_review`. Run the command when the server
has exited, with JOB as the directory of the frozen job.

```
python3 -m kintsugi.advisor.zeroshot.attest TRACE --job JOB
```

The review reads the calls of the trace that name a path. An open or an execution of a denied path
is a violation. A call that only asks about a denied path, such as a stat, is listed apart, because
it shows that the path exists and not what it holds. The paths are checked against the guard's fixed
rules and the deny roots that the job recorded, and a relative path is resolved with the working
directory of its process. The result is `clean`, `violations` or `inconclusive`. The following rules
apply.

- The review is bound to the job and to its freeze. Everything it uses besides the trace comes from
  the frozen job.
- It refuses a job whose session was not traced.
- It refuses a trace that does not belong to this job. The trace must show the job's server process
  and a process that writes the job record. It must also show every worker as a descendant of the
  server, and each worker must write its record and exit.
- A line that cannot be read or a path that cannot be resolved makes the review inconclusive. It
  never counts as clean.
- The descriptor path of an open is checked, so a link into a denied root is a violation. A
  descriptor path that is cut off in the trace is inconclusive.
- The review refuses a job with a `shards` section, because one trace of the merging process cannot
  show what the shares read.
- The second path of a `rename` and hard links are not examined.

The review writes `evaluation/external-audit.json` and keeps a compressed copy of the trace beside
it. Both are outside the frozen set. It writes them under the evaluation lock, so an acceptance
check that starts once the job has its lock file reads both files or neither. The lock is not taken
through a linked `evaluation` directory, which the review refuses.

The stored record is not trusted afterwards. The acceptance check reviews the kept trace against the
frozen job again and accepts the record only if the new review gives the same record
([Evaluation after the freeze](evaluation.md)).

The tool form has rules for the trace file it is given.

- The trace must be a regular file inside the work directory or an evaluation root of the server. It
  is never a path the session is denied.
- The file is opened once, after the lock is taken, by the path the rule accepted. The name that was
  given is not used for the open. After the open, the path that the kernel reports for the
  descriptor is checked against the same rule, literally and without resolving links again. The
  review therefore reads that open file, wherever the given name points before or after. A file that
  was removed in between is refused.
- The suffix of the given name says whether the trace is gzip (`.gz`).
- In the session that built the job, the trace is the server's own trace as far as it has been
  written. The command reviews the whole trace once the server has exited.

## What is left to the operator

The operator runs `strace`, sets `KINTSUGI_DENY_PATHS` for anything else the build must not read,
hides the device node and starts the server in a fresh work directory. [The runbook](runbook.md)
gives the commands for the traced build, and [The evaluation runbook](runbook-evaluation.md) gives
the command of the trace review.

## Related pages

- [Design decisions and enforcement](design-decisions.md) lists every rule of a zero-shot build and
  where it is enforced.
- [Write, validate, publish and freeze](publishing.md) describes the withdrawal after a missing or
  unclean audit.
- [Evaluation after the freeze](evaluation.md) describes how the acceptance check uses the external
  audit.
- [Zero-shot MCP tools](mcp-tools.md) describes the server mode that runs under the guard.
- [Limitations](limitations.md) restates the limits of the guard beside the other limits.
