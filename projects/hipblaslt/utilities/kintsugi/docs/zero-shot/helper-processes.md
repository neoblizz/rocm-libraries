# Helper processes

This page describes the helper processes that compute beside the worker of a library, and how a
build is cancelled. It covers how helpers are lent, which CPUs they use, what they compute, which
parts of a library's record do not depend on them, and how their audits count. Read it if you size a
build, read the audits of a job, or change the code that shares work between processes. The pool is
in [helpers.py](../../advisor/zeroshot/helpers.py), the scoring on helpers in
[score_helpers.py](../../advisor/zeroshot/score_helpers.py), and the lending in
[budget.py](../../advisor/zeroshot/budget.py) and [driver.py](../../advisor/zeroshot/driver.py).

## What a helper is

The worker of a library can run helper processes. A helper derives candidates, assembles kernels and
scores beside the library's own process.

The process of a helper holds memory until its library ends. It holds a CPU only while it computes.
Between the batches of a library, during selection, the dispatch replay and writing, its helpers
wait.

The number of helpers is a setting of the build.

- The build function's default is 0. Everything then runs in the library's process.
- The driver's command line and the MCP build default to `--helpers spare`. Helpers are then lent
  from the spare capacity of the CPU budget.
- `--helpers N` gives each library exactly N helpers.

Helpers change when work runs. A library that succeeds chooses the same kernels and records the same
counters with helpers as without, so its logic file holds the same solutions. Two things do differ.
The file-read audit of the library lists its helpers, and a library that fails can leave another
partial record. [What helpers compute](#what-helpers-compute) gives the limits.

## Lending helpers from spare capacity

With `--helpers spare`, a library starts on one slot of the CPU budget, with a pool that has no
helper. A slot is one CPU.

The budget lends helper processes once the whole batch of libraries is submitted and no library
waits for a slot. It lends to the running libraries, and the library that holds the fewest helpers
is served first. Four limits apply.

- A library gets at most 23 helpers, which is `driver.SPARE_MOST`. With the library's own process,
  each of the 24 processes then has two of the 48 candidates of a generation.
- The budget lends at most two helper processes for each spare slot, which is
  `budget.PROCESSES_PER_CPU`.
- No library gets more helpers than there are spare slots.
- All of it holds only as far as memory has room for worker processes. Where no memory limit is
  known, there is room for one process per slot.

The count of lent processes belongs to the budget and is separate from its CPU slots. A lent process
is counted until its library ends, which is when the library's worker has exited.

Memory decides between one and two processes per CPU. An allocation gets two processes per CPU when
it has twice the worker memory for each CPU. That is 1 GB per CPU at the default of 512 MB for a
worker. With less memory it gets what fits, and at least one process per CPU.

A build's own cap, `--workers`, interacts with lending. A cap below the CPUs of the budget bounds
the libraries of the build and their helper processes together. A cap at the CPUs of the budget, or
above, bounds the slots and leaves the helper processes to memory.

## CPU slots for helpers

This section is about the helpers that the budget lends. The helpers of an exact count take no slot
themselves. Their library holds the slots, as
[An exact number of helpers](#an-exact-number-of-helpers) says.

The slots that no library holds itself are spare. The budget publishes their number as one integer
in an unnamed file. It lowers the number before a library that takes a slot starts.

A helper takes a spare slot itself. It locks one byte of the file below the published number,
without waiting, before it does any work. Work here means the set-up of a function or a call. The
helper asks again before each call. It gives the slot back when it has answered and no call waits
for it.

A helper that can take no slot computes nothing. It hands the call back at once, and the library's
own process computes it. That process always has its slot.

Two properties follow. First, the helpers of a library that has a batch ready compute on the CPUs
that the helpers of another library leave idle. Second, the processes that compute do not outnumber
the slots. The second property has exceptions. They are what the next section lists, an exact helper
count that is wider than the budget, and a build check, which
[Workers and the CPU budget](workers-and-budget.md) describes.

The lock belongs to the helper. If the worker of its library dies, the slot stays taken until the
helper has ended.

### What runs without a slot

Two things run without a slot. One is the start of a helper process. That is its interpreter and the
imports of its entry module, once per process. The other is the audit that a helper writes as it
stops.

A library that starts while helpers compute on the spare slots takes a slot from them. The helper on
that slot gives it up after the call it is computing. This happens only when a second build runs on
the same budget. It never happens within one build, because a build submits every library before any
helper is lent.

A request can arrive while helper processes are lent and memory has no room for its worker. That
request waits for a library to end.

### How a pool starts its helpers

The worker reads how many helper processes it may run from an integer that it shares with the
budget.

The pool starts more helpers only when three conditions hold.

- A batch or a request has work that the running helpers do not take.
- Fewer helpers run than may run.
- Each running helper has computed on a slot.

The pool starts one helper at first, and then as many again as are running.

A helper is given calls once it has reported that it is up. No helper stops before its library ends.
A function is installed in a helper with the first call that needs it, and a helper computes a call
only with the installation that the call was made for.

## An exact number of helpers

With `--helpers N`, or `helpers=N` in the build function, each library gets exactly N helpers. They
start when the oracle of the library is settled, which [Derivations](#derivations) describes.

The library asks for N + 1 slots from its start and holds them as far as the budget has them. A
count that the budget cannot hold still starts. Such a library runs alone, on more processes than
slots.

## What helpers cost and save

Helpers trade CPU time for wall time. A library whose helpers get CPUs ends sooner, and its
synthesis stage uses more CPU time in total than it does in one process. Helpers do not shorten the
part of a library that runs in its own process only. That part is its sizes, its writing and its
checks.

## What helpers compute

### Derivations

The pool is handed to the oracle once per library, when the epilogue probe and the mode choice have
settled which oracle the library uses. With an exact count, the helpers start then, when the
derivation function is installed. A pool of lent helpers starts a helper when a shared batch or a
divided request has work for it.

Some work stays in the library's process. The epilogue probe, the mode choice and the attachment of
required epilogue features use oracles of their own. The coverage probes also stay in process,
because they need the derived `Solution` to assemble it. A helper returns no `Solution`, and the
oracle refuses to assemble a legality result without one.

A helper is set up from the toolchain and the ISA data of the library, so it does not probe the
assembler again.

A batch of derivations works as follows. Each parameter set of the batch that is not in the cache is
sent once, to a helper or to the library's own process. Every result is put back at the place of its
request, whatever the order in which the results arrive. A helper returns the verdict, the reasons,
the derived state and the digest, which is all that synthesis reads. The cache, the refusal tallies,
the first parameter set to reach a digest and the count `generator_derivations` stay with the
library's process.

What a helper derives is what the library's own process derives, because a legality result depends
on its parameter set alone. [Legality](legality.md) states that property and the one case in which
it rests on a separate Origami change.

[test_helpers.py](../../tests/test_helpers.py) compares the records and the logic files of a stub
generator, of one MI library and of one MAC library, with and without helpers. The `options` of the
job record hold the search settings only, and not the helper count.

### Assembly

The feature probe of the search space and the step that adds candidates to a synthesis also have the
helpers assemble. [Kernel space](kernel-space.md) describes the feature probe. One rule covers both.

With helpers, the loops of the probe and of the add step run exactly as they do without helpers. The
order, the points, the counters, the caches and the exceptions are the same, and the same code
produces them. The only difference is at a point where a kernel is assembled. Where a helper has a
verdict for that kernel, the loop takes the verdict and does not run the assembler. The verdict says
that the kernel assembles, or that it does not. Where there is no verdict, the loop makes the
library's own attempt, as it does without helpers.

A batch that is sent to the helpers ahead of a loop only fills in those verdicts. It raises nothing
and changes no counter and no cache. A failure of a helper, of any kind, is no verdict. The batch
waits for no helper either. A kernel that a helper hands back for want of a CPU slot has no verdict.

A verdict is taken once, by one request that carries the kernel. A helper assembles with the
function it derives with. It derives the parameter set again to get its `Solution`, and no counter
counts that derivation.

### The feature probe derived ahead

The feature probe has three loops. Before each loop, the requests that the loop is certain to make
are derived as one batch, on the helpers that may run at that time. A pool that is lent no helper
derives the batch in the library's process.

The third loop is derived in rounds. A round derives the next companion of every value that is still
not taken, as long as the requests made for that value so far have their verdicts and none took it.
Nothing is derived that the loop does not ask for. The census, the domains and the counters are
therefore the same as without helpers.

Deriving ahead caches the legality results in another order than one request at a time does. The
oracle then puts them in the order of the requests that the loops made. The order matters because
the floor of the size domain reads the kernels that an oracle derived in the order of its cache.

A probe that is derived ahead and then fails has derived more requests than a probe that asks one
request at a time has derived at the same failure. Such a probe is run again by the library's
process alone, one request at a time, from the oracle and the space as they stood before. At each
assembly point the second run takes the verdict that the point gave the first time, so nothing is
assembled twice. The second run fails with the same error, and after the same derivations, as the
probe of a library without helpers.

Three limits follow.

- The helpers are alive during the probe. Where a process limit leaves no room for the assembler
  beside them, the probe fails. A library without helpers might have had room.
- A tool that fails in the library's own attempt fails the library, with helpers as without.
- A derivation that fails once in the library's own process, and would not fail when derived again,
  fails the library with the same error as without helpers. The partial record of the failed library
  then carries the counters, the cache and the census of a whole probe. A library without helpers
  stops at that request.

The pool's replay of a batch does the same for every other batch of derivations.
[test_probe_batches.py](../../tests/test_probe_batches.py) compares the probe derived ahead with the
probe asked one request at a time. It uses a stub generator that takes the probe through every
outcome and fails it, on pools of a fixed size and on pools that start their helpers for work, with
and without CPU slots for them. It also compares the search space and a library with and without
helpers on TensileLite's generator.

### Scoring

The helpers also score. The scoring step of a synthesis divides a request of at least 4,000 pairs of
a kernel and a size, and at least 32 sizes, into blocks of whole kernels. The helpers and the
library's process score the blocks, and the rows are stacked in the order of the request. A row
holds the latency, whether the kernel admits the size, the utility and the launchable pairs.

The sizes, the derived states of the kernels and the scoring state go to each helper once per
request. A block is then two row numbers. At most two blocks per helper are in flight.

Scoring a block changes nothing in its synthesis. Each block returns its counts of Origami refusals,
of launch outcomes and of scorer calls. The library's process adds them in block order once every
block has answered, and it records the sizes seen itself. As a result `refusals_top`, `host_launch`,
the observed sizes and `origami_calls` do not depend on the number of helpers.

A request that fails is scored again in one piece by the library's process. It then fails with the
error and the scorer calls that it has without helpers. A request that does not fail there failed
only in a helper, and it leaves no count behind.

Smaller requests stay in the library's process. Below 4,000 pairs, sending the request costs more
than the helpers save. Below 32 sizes, sending the derived state of every kernel to every helper can
cost more than the helpers save on the short row of each kernel.

Two checks protect the result. A helper loads the scorer module itself, and a helper that loaded
another module than the library's fails the first block it is given. A block that rebinds an
attribute of its synthesis fails the request. A change inside an attribute is not detected.

### Trial sets of a MAC fallback selection

The fallback selection of a MAC library compares one trial set per open kernel in each greedy step.
When a step has at least 4,000 pairs of a trial and a size, its trial sets are computed side by
side. They are then compared in the order of the kernels, so the kernel that a step picks does not
depend on the number of helpers. [test_score_helpers.py](../../tests/test_score_helpers.py) checks
this and the block scoring, on a stub scorer and on one MI library and one MAC library.

## Records do not say who computed what

The record of a library does not say which process computed what.

A library that started no helper has the record and the audit of a library without helpers. A
library that started helpers lists the helpers it set out to start.

When a candidate, a block or a trial raises, in a helper or in the library's process, the library's
process puts its counters back and computes the whole request again alone, in order. The error, the
derivations and the scorer calls that its stage counts, and the cached legality results, are then
those of a library without helpers. So is the partial record of a library that fails there.

An error names a helper only when the failure is the helper's alone. There are three such failures.

- The helper died. Nothing is computed again for it.
- The helper could not be set up.
- The helper's function raised where the library's own function does not.

An exit of the generator, a `SystemExit`, that escapes a derivation fails its library like any other
error. The synthesis raises a `RuntimeError` that names it, with the partial record.

## Audits of helpers

Each helper runs under the read guard, `LibraryFree`, with the rules of its library. It writes its
own audit file.

```
audit/<type>_<layout>.helper-<n>.json
```

A process under a guard cannot start helpers outside the guard.

The `file_read_audit` of a library lists the number of helpers it expected, as `helpers_expected`,
and the pid, the exit code and the audit of each one, as `helpers`. The build and the freeze read
the audit file of every listed helper again. A helper fails this check when it exited with a code
other than 0, or when its audit is missing, changed, unclean or written by another process. The
build then withdraws the libraries of the job, as it does for an unclean file-read audit of a
worker. The freeze refuses to seal the job. [Publishing](publishing.md) describes both.

Two kinds of helper failure are kept apart.

- A helper whose function raises fails its library, as the same error in the library's own process
  does. The other libraries stand. The error is recorded apart from the evidence of the guard, as
  `helpers_failed`.
- A helper that leaves no clean audit withdraws every library of the job. That is a helper that
  died, or one that was killed because it had not ended 60 seconds after its pool closed on an
  error.

A helper that cannot start fails its library, and the audit of the library says that one is missing.

`attest` binds the helpers to the external trace. Each helper that the record of a published library
lists must be created by the worker of that library, must be seen writing its audit, and must exit
within the trace.

## Cancelling a build

The build function takes a cancellation flag from its caller, as `build_all(cancelled=...)`, and
reads it twice a second. The MCP passes the flag of its job.

Once the flag is set, a library that has not started is skipped. A running library stops at its next
progress message or at its next batch of derivations. It stops its helpers and waits for them. The
build function then raises.

Reading the flag sets an event. The build's own loop over its libraries looks at that event at least
twice a second while it waits for a library. Then it leaves its pool, which cancels the libraries it
has not started and waits for the running ones. So the two polls add about a second after the flag
is set. On top of that come four things.

- The submission of the batch, if it is still going on.
- The handling of the outcomes that are already there.
- The shutdown of the executors of the running libraries, once they have reacted.
- The waits for their process groups.

The command line treats an interrupt, Ctrl-C, in the same way while it builds. The first interrupt
becomes a flag that cancels the build, and it is raised as `KeyboardInterrupt` once the build has
ended. So it cannot land in the middle of a lock or of the clean-up of the build. A second interrupt
puts the usual handling back. A third ends the command at once.

A worker closes its pool however it ends. The helpers of a worker that died end within half a second
of it, unless they are stopped or held in native code. A tool that the dead worker had started ends
when the tool is done. Nothing bounds that tool, because the 900 second limit of a build check
belonged to its worker. The slots of the library stay charged until all of those processes are gone,
as [Workers and the CPU budget](workers-and-budget.md) describes. Cancellation does not end them.

## Related pages

- [Legality](legality.md) describes the oracle that the helpers derive for.
- [Kernel space](kernel-space.md) describes the feature probe of the search space.
- [Scoring](scoring.md) describes what a scoring request computes.
- [Selection](selection.md) describes the fallback selection of a MAC library.
- [Workers and the CPU budget](workers-and-budget.md) describes the CPU budget of a build.
- [Publishing](publishing.md) describes the withdrawal of libraries and the freeze.
- [Read guard](read-guard.md) describes the read guard and the external trace review.
