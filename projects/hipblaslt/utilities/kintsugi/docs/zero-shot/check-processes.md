# Check processes

The problem-type coverage check and the freeze parse the logic files of a job, and a merge of shares
serializes every library record again to compare digests. In a build started from the driver's
command line these three loops hand that work to extra processes of the build, called check
processes. This page says when a build has check processes, what a check process does, what stays in
the build's own process, and where a build with check processes differs from one without. Read it
when you debug a freeze or a coverage check of a large job, or when you read the session's file-read
audit of such a job.

## When check processes are used

The driver's command line turns check processes on for its build, where the platform and the budget
allow them. A Python caller of the freeze, the coverage report or the merge check gets the plain
loops, unless it asks for check processes the way the command line does, through the `beside` and
`checking` context managers of [coverage.py](../../advisor/zeroshot/coverage.py). A build that an
MCP server runs has none.

Even on the command line, no check process is started in the following cases.

- The freeze's loop or the merge's check has read less than 256 KiB, or the coverage check has no MX
  library to check.
- Python is older than 3.12.
- A new pipe holds less than 64 KiB, or the interpreter's path and arguments take more than half of
  that. This is an estimate of what a new process is sent at its start, not a bound on it.
- The signal that a pool ends its processes with is ignored or blocked.
- The build has one worker.
- An MCP server runs the build. The server's discovery does not run on the same CPU budget.

In each of these cases the loops run exactly as they do without check processes.

Check processes also run only while the build's process parses as a new process does. The first
check process reports its interpreter, its text encoding, its limit on integer digits, and the safe
loaders, code and tables of PyYAML. If any of that was changed at run time in the build's process in
a way the comparison sees, the build has no check processes and parses in its own process. Adding a
constructor or a resolver is such a change, and so is replacing a function or a class.

A change that the comparison cannot see is outside what check processes support. Examples are
another object under a name that a function of PyYAML uses, and code run during a parse that answers
differently in another process. The coverage check or the freeze of such a build can differ from the
plain one.

## What a check process does

The coverage check and the freeze each run a loop over the libraries of the job. For one library the
loop reads its files and then judges the library. Nearly all the time goes into parsing the logic
files. The coverage check parses the whole file of each MX library, and the freeze parses every
published file.

With check processes the reading runs a few libraries ahead of the library that is being judged. The
bytes that were read are parsed meanwhile by check processes on the CPU slots of the build. The
following limits apply.

- The reading is at most one library ahead per check process.
- There is at most one check process per CPU slot.
- There are at most `min(items, the build's workers, 128)` check processes, where the items are the
  libraries to parse.
- A check process is guarded while it parses. What its guard checked is counted in the session's
  file-read audit.
- A check process opens no file of the job. It is handed bytes.

A check process is trusted for the result it computes. It is a process of the build that runs the
build's code under a guard.

## What stays in the build's own process

Every file is still read by the build's own process, in the same order as in a build without check
processes. Every library is judged in its turn, with the parse of exactly the bytes that were read
for it.

The loop parses a file in its own process whenever a check process cannot give it the result that
this process would have produced. The cases are these.

- The parse raised an error. The loop parses again, so the error and its words are the ones of the
  build's own process.
- The result holds a value that pickling could change, such as a set or a NaN.
- The build's process has less recursion depth left than the check process was given for the parse.
- The check process died.
- The job was cancelled.

When the coverage check parses in its own process a file that it had read ahead, it parses from the
text stream that the interpreter gives for those bytes. The file therefore decodes, or fails to
decode, exactly as in a build without check processes.

The verification of a freeze never uses check processes. It reads and hashes each file in the
process of its caller.

## When a file is read

A build with check processes judges the libraries in the same order as a build without them, and it
reads their files in the same order. It reads some files sooner. After a refusal it has also read
files that a build without check processes never opens.

When the freeze refuses a job at some library, it has already read the files of the libraries after
it, at most one per check process. Their paths are in the session's audit. If the guard refuses a
read among them, the refusal is recorded. If the read of a file among them never returns, the stage
hangs where it would otherwise have ended with the refusal.

The coverage check reads the file of an MX library to its end, because it hands the bytes out.
Without check processes, the parser stops at the first thing it refuses.

The audits of a library's helpers are read right after the library's own files. That is their place
in the order of a freeze without check processes. What the audits say is taken into account when the
library is judged. With or without helpers, the files of a library are read before the libraries
that precede it are judged.

The freeze seals, for a file that was read ahead, the hash of the bytes that were judged. A logic
file, a record, a worker's audit or a helper's audit that changes after it was read is sealed as it
was read, and the verification then reports the mismatch. If a helper's audit was swapped for
another file while it was read, the bytes read are not the bytes its worker wrote, and the freeze is
refused.

A helper's audit that is read in the turn of its library, as in a build without check processes, is
handled differently. It is judged from that read and hashed from a second read after the loop. The
freeze is refused if a change is still there at the second read. A change that was put back by then
is not seen.

A library whose helpers are not all accounted for ends the reading ahead in the same way as a read
error does. The library is refused in its turn and nothing is read after it. Its helpers' audits
have been read by then, even where a freeze without check processes would have refused the library
for another reason before reading them.

## Errors, exits and a check process that dies

A read error is raised in the turn of its library, and nothing is read after it.

An exit or an interrupt that is raised inside a read made ahead is not treated as a read error and
is not held back. This applies to `SystemExit` and `KeyboardInterrupt`. It ends the stage at once,
before the libraries that were read before it are judged.

Leaving the stage waits for the parses that are being made and ends no process.

A check process that dies ends the use of the others, because the interpreter's pool ends them. The
loop then goes on in its own process. If a parse that was handed out has not reported by then, the
guard counts of the pool's processes are incomplete. The session's audit then holds a refusal for
each such process and is not clean.

After such a death in the coverage check, the session's audit is not clean, and the job fails its
build checks for that reason. The freeze runs after the job record is written, so a death in the
freeze shows only in the session's audit file.

## Check processes in a merge of shares

A merge uses check processes for one task ([Merging shares](merging-shares.md)). A record of a share
must serialize to the record file that its library wrote. A check process serializes the record
again and hashes it, a few records ahead of the record that is being judged, with at most one record
ahead per check process. It works from the bytes of the record as the merge read and hashed them.

The bytes are handed out with the last member of the record left empty. That member holds the sha256
of each file the library wrote, so the digest that the check process is asked for is not in what it
is handed. A record whose bytes end in any other way than a share writes them is not handed out.

The merge itself compares the answer with the digest that the record states for its record file. If
they are equal, the merge does not have to serialize the record. With any other answer, or none, the
merge serializes the record itself. A record is therefore refused only on a digest that the merge
computed.

The check process reads the bytes as UTF-8 and nothing else, so no codec is loaded for a record. It
opens no file of a share or of the job. The merge still reads, hashes and decodes every file itself,
judges every record in plan order and copies every file.

If the budget gives the check no slot, it runs without check processes, as it does on one worker. A
cancellation that arrives while the check waits for a slot takes effect. A check process that dies
leaves the rest of the work to the merge. If a record was handed out and not reported when it died,
the job fails its build checks for that reason, as after a death in the coverage check.

## Files that could keep a reader waiting

Reading ahead stops at a file that could keep a reader waiting. Such a file is one that is not a
regular file, or one whose open would block.

If the logic file, the record or the worker's audit of a library is not a regular file, the freeze
releases its check processes from that library on and reads and judges library by library. It asks
for the type of the file without waiting for it. The files of that library are then opened once
more, in the library's turn.

A helper's audit that is not a regular file, or whose open would block, ends the reading ahead as
well. Its library is judged when no check process is left, with what was read for it. That audit and
the audits after it are read at that point, as in a build without check processes, so no file of the
library is opened twice. The freeze checks the file type by the audit's name before it opens the
file, so the check does not unblock a writer that waits on a FIFO.

Three cases are outside these rules.

- The check of the type and the open are two calls. If the name of an audit is given to a FIFO
  between the two, the audit is opened, which unblocks its writer, and it is left unread. The read
  in the library's turn then waits for another writer. A freeze without check processes would read
  what the first writer wrote. The effect is a wait. No file is sealed that was not judged.
- A file that is read ahead is opened without waiting, and its open carries `O_NONBLOCK`. An audit
  hook of the caller that refuses such an open refuses a file that it would let a freeze without
  check processes read.
- The interpreter's resource tracker keeps its pipe open for the life of the process. The tracker
  starts with the first process that a Python process spawns, and library workers and check
  processes are spawned. Once check processes were started, a file that is a link to that descriptor
  is waited for in its library's turn. A process that has spawned nothing finds a link to nothing
  and refuses the library.

## Related pages

- [Write, validate, publish and freeze](publishing.md) describes the freeze whose loop the check
  processes serve.
- [Stage records](stage-records.md) describes the `gate` and `freeze` stages and how check processes
  show in them.
- [Merging shares](merging-shares.md) describes the merge check.
- [Workers and the CPU budget](workers-and-budget.md) describes the CPU slots the check processes
  run on.
- [The read guard](read-guard.md) describes the guard and the session's file-read audit.
