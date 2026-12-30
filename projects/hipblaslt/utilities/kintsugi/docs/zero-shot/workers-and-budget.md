# Workers and the CPU budget

This page describes the processes of a zero-shot build and the CPU budget they share. It says how
many processes run at once, which limits decide the size of the budget, what happens when a process
dies or leaves something running, and how a build is cancelled. Read it when you size a build for a
machine or an allocation, or when a build holds CPUs longer than you expect. The sections "How the
build confirms that a worker has exited" and "The caller contract of the budget" are for someone who
changes the budget module.

## One process per library

Every library of a job is built by a worker process of its own. The worker is started with the
`spawn` method, so it imports everything fresh. It installs its own read guard and exits when its
library is done.

A worker that dies fails its own library. Each library has a worker and an executor of its own, so
the other libraries run to their end. A library whose synthesis raises an exception fails alone in
the same way. What a job builds is the same for any number of workers, and that includes the partial
record of a library that failed. The section on what the job records says which parts of a record
follow the run.

The death of a worker has one effect on the whole job. The dead worker leaves no file-read audit,
and a missing audit withdraws every library ([Write, validate, publish and freeze](publishing.md)).
The driver moves every logic file of the job to `withdrawn-audit/`, including the file of a worker
that died after it published, and the verdict is `failed`.

## Slots

The budget counts CPU slots. It is implemented in [budget.py](../../advisor/zeroshot/budget.py). A
slot is held by one computing process of a library. That process is the library's worker, a helper
process of a library that was given an exact helper count, or a helper process that was lent to a
library, for as long as that helper has work. There is at most one worker per slot, so live workers
never outnumber the slots.

Helper processes derive and assemble candidates and score beside the worker of one library
([Helper processes](helper-processes.md)). The default depends on the entry point. The driver's
command line and a build through MCP lend helpers. The running libraries are lent helpers once no
library waits for a slot, and a lent helper computes only while it holds a slot that no library
holds itself. A direct call of `build_all` starts no helpers unless the caller asks for them.

With an exact count N, a library is charged N + 1 slots, or every slot of the build if the build has
fewer. A count that is larger than the budget still starts. The library then runs alone, with more
computing processes than the build has slots.

Two kinds of work hold no slot. The tools that a worker starts and waits for, such as the assembler
or a logic check, hold none, because the worker waits meanwhile. The discovery probes hold none
either, unless the caller makes their count a claim on the budget, as the section on the probes
describes.

## What limits the budget

The budget starts from the CPUs the process may use, that is, the affinity mask limited by the
cgroup quota. Four things cap it.

- The Slurm allocation of the task caps it. Kintsugi reads `SLURM_CPUS_PER_TASK` and, without it,
  `SLURM_CPUS_ON_NODE`.
- The operator caps it with `--cpu-budget` on the server, with `--workers` on the driver command
  line, or with `KINTSUGI_CPU_BUDGET`.
- Memory caps it at 512 MB per worker. `KINTSUGI_WORKER_MEMORY_MB` changes that figure. The memory
  that counts is the smallest of the machine's memory, the cgroup limit of a container or a Slurm
  step, and Slurm's `SLURM_MEM_PER_NODE` or `SLURM_MEM_PER_CPU`.
- The open-file limit caps it. The parent process keeps 8 descriptors open per live worker, so a
  limit of 1024 open files allows 112 workers.

An MI (matrix-instruction) library can need more than 512 MB in a build of every type. On an
allocation with little memory per CPU, set `KINTSUGI_WORKER_MEMORY_MB` to 768.

The driver command line raises its soft open-file limit at start to what a library worker on every
CPU needs, up to the hard limit. Another entry point can do the same by calling `raise_file_limit`
of the budget module before the budget is detected.

`--workers` on the command line and `workers` in Python cap the slots that one build holds for its
libraries and their helpers. The value 0 means no cap.

## Start order

Libraries start as slots come free, the ones that are expected to take longest first. The build
expects an MI library to take longer than the others, so the MI libraries start first, and each of
the two groups starts in planned order. The job record lists the libraries in planned order whatever
the start order was.

Builds that run at once in one server share the slots. A free slot goes to the build that holds the
fewest slots. Among builds that hold the same number, it goes to the one that was served least
recently.

## Threads

A server that reads no existing logic and the driver command line set one thread for OpenMP,
OpenBLAS, MKL, BLIS, vecLib and numexpr in their own environment when they start. Every worker and
every tool they start inherits the setting, and a worker sets it again before it imports the
generator. `build_all` itself never changes the environment of its caller.

The minimum-cover solves pass `threads=1` to HiGHS. Without it HiGHS starts one thread for every two
CPUs of the machine.

## Logic checks take turns

TensileLite's logic check starts a thread per supported instruction set, which is 24 threads. The
checks therefore take turns, and one check runs at a time for every 24 CPUs of the budget. A check
waits for its turn as long as that takes, and no check is skipped. The turn of a worker that died is
free at once, because the turn is a byte-range lock that the kernel releases with the process.

## Probes before the libraries

The types, the forms and the MX cases of an architecture are probed before any library starts
([Problem types](problem-types.md)). The probes run outside the slots of the budget, unless the
caller passes their count as a function, which then claims slots from the budget.

A stated count is the largest number of probe processes that run at once.

- `--workers N` on the driver command line sets it for the types, the forms and the MX cases.
- `build_all(workers=N)` sets it for the forms and the MX cases.
- `discovery_workers=N` sets it for the types and, above 1, for the forms. It takes precedence over
  `workers` for them.

Without a count, the types are probed in the calling process. The MX cases use the count that the MX
module chooses, which is `KINTSUGI_MX_WORKERS` or, without it, a third of the machine's CPUs.

The forms depend on who made the budget. A build started from the driver command line or by a direct
call makes its own budget and probes the forms on the CPUs of that budget. It does not take a third
of the machine, because an allocation can be a small part of a machine. A build inside a server runs
on the server's budget and keeps the third of the machine, because the CPUs of that budget belong to
other builds too.

A share and a merge ([A job built as shares](shares.md)) never probe with a count above the CPUs of
their budget, whether a count was stated or not.

## What the job records

The job record holds `workers` and `cpu_budget`. Both follow a count stated with `--workers` or
`workers`. `cpu_budget` gives the slots, each cap, and which cap was the binding one. `workers` is
the number of libraries that run at once when each holds one slot. With an exact helper count fewer
libraries run at once. Four libraries on four slots with one helper each run two at a time, and the
first progress line of the build says so beside its slots.

Neither value changes a library. The same request gives the same libraries, with the same kernels
and the same verdicts, for any number of slots, helpers and probe processes. The parts of a record
that describe the run differ between two builds. They are the solution UIDs, the times, the process
ids and counts, the worker and CPU counts and the helper rows of an audit.
[Comparing two frozen jobs](job-identity.md) describes the comparison that sets those parts aside.

The budget also counts the slots it still holds for libraries that have ended, which the next
section describes. That count is not in the job record.

## Process groups and quarantined slots

A worker leads a process group of its own and reports the group when it starts. A worker that cannot
lead a group fails as it takes its library, before any of the library's work has run. This happens
when the platform has no process groups or does not allow the call.

A helper watches its worker. It ends within half a second of the worker's end, unless it is stopped
or held in native code.

When a worker has exited, its slots are free once its process group is empty. If something is still
in the group after ten seconds, the library's outcome is handed to the build and the slots stay
charged to the budget. Such slots are quarantined. What remains in the group is typically a tool the
worker had started or a helper that could not end itself. The rules for quarantined slots are these.

- No other library or helper is started on them, and the build does not wait for them.
- They are free again when the group is seen empty.
- They are watched from before the outcome is handed over, so nothing that the outcome sets off can
  hold them.
- After 1,000 seconds they count as lost, whether or not what holds them still runs. Lost slots are
  not given out again in this process, and a request that they leave no room for fails without
  waiting.

The build identifies the group by the worker's own process number, which it knows from its handle of
the worker. It sends no signal to the group, because the number may belong to another process by
then. The group counts as empty only when the kernel says that no such group exists. A query that
succeeds or is refused confirms nothing. A process of the group that someone else stopped or hides
keeps the slots charged, and so does a number that has gone to another group.

A cancelled build withdraws the libraries it has not started, so it does not wait for quarantined
slots.

## Cancellation

A caller cancels a build through a flag. A thread of the build reads the flag every half second.
When the flag is set, that thread sets the event that the workers see, and does nothing else.

The build runs its libraries inside the `with` block of a pool. Its own loop over the libraries
waits for the next outcome for at most half a second at a time and then looks at the event. It
leaves the `with` block once the event is set. The build therefore notices a cancellation after
about a second of polling, plus the handling of the outcomes that are already there. The build's
thread then cancels the libraries that are still queued. The block waits for the running libraries,
which see the event. The two half seconds do not bound how long a running worker takes to stop. The
block does not wait for quarantined slots.

A pool whose `with` block ends cancels the libraries that have not started, one after the other, on
the thread that leaves the block. A function that a caller attached to such a library's future with
`add_done_callback` runs on that thread. It must not block on anything that thread holds or on
another library of the pool.

Another caller that uses the pool and waits for its futures in some other way keeps its queued
libraries queued until it leaves the block.

## How the build confirms that a worker has exited

Closing a library's executor confirms that its worker has exited. Two cases need more. The close can
fail, and a worker can be spawned and never given its library because the executor's own thread
could not start. In both cases the build ends the worker through its own handle and waits for it.
The library fails, with its own error if it had one. If ending the worker fails too, the exit is
unconfirmed and the slots are lost at once.

Every library has a thread of its own in the build's process from the moment it is submitted. That
thread closes the library's executor, settles its slots and then hands the outcome to the build. A
library's slots are therefore free or quarantined before its outcome is handed over. Because each
library has its own thread, the end of one library never waits for another library.

## The caller contract of the budget

The budget module states a contract for its callers in its docstring. The callers are Kintsugi's own
modules. They pass module-level functions, picklable arguments, and plain integer and boolean
counts, limits and flags, and they get ordinary exceptions back.

For such callers the budget never runs code of a submitted object while it holds its lock. It does
not release, call, compare, hash or convert such an object there. The thread that starts requests
keeps no reference to a call after it has started the call.

The contract has three limits. The budget opens its files, detects the machine and starts its
threads under its lock, where the audit hook of the session's read guard runs and can refuse a
denied path. An error that is raised while a call is started keeps the call's arguments, through its
traceback, until the call is settled. Nothing is promised about the moment at which an object is
destroyed.

An object outside the contract can stop a build from making progress. The following are outside it.

- An object whose finalizer, conversion method or comparison method calls into the budget, waits for
  another call of the budget or raises.
- An audit, profile or trace hook that does the same.
- An executor factory whose release something waits for.
- An executor whose futures run a blocking callback before the budget's own.

The docstring lists what a caller would have to supply for each case.

## Related pages

- [Write, validate, publish and freeze](publishing.md) describes what each worker does at the end of
  its library and how a missing audit withdraws a job.
- [Helper processes](helper-processes.md) describes the helpers that are lent slots.
- [Stage records](stage-records.md) describes the timing and process counts that a build records.
- [A job built as shares](shares.md) describes how to spread the libraries of one job over several
  hosts.
- [The read guard](read-guard.md) describes the guard every worker installs.
- [Zero-shot MCP tools](mcp-tools.md) describes the server whose builds share one budget.
