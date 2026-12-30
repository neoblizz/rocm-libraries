# Comparing two frozen jobs

This page describes the tool that says whether two frozen zero-shot jobs are the same build. It
covers the command and its answers, how a job is read, what is compared, and what is normalized
before the comparison. Read it when you rebuild a job on another machine or with another worker
count and need to know whether the result is the same.

The bytes of two builds of one request differ. A Solution UID holds the time and random bits, and
the records hold times, process ids and CPU counts. The comparison therefore works on a view of each
job, which is what must agree between two builds whatever their worker, helper, CPU and host counts
were. [Shape sampling](shape-sampling.md#reproducibility) says under which conditions two builds
agree in that view, including one Origami change that Kintsugi depends on. The tool is implemented
in [`identity.py`](../../advisor/zeroshot/identity.py).

## The command

```
python -m kintsugi.advisor.zeroshot.identity JOB_A JOB_B
```

The command has three outcomes.

| Output | Exit status | Meaning |
|---|---|---|
| `identical: DIGEST` | 0 | The two jobs are the same build |
| `different: ...`, then the libraries and places that differ | 1 | The two jobs differ |
| an error on standard error | 2 | A job cannot be read, or anything else in the command failed |

Python itself exits with status 1 when it cannot import the package. Read the first word of the
output and do not rely on the status alone.

With one job the command prints the digest of that job's view. With `--json` the command prints the
result as JSON. A number that JSON cannot hold is written as `{"<non-finite>": "nan"}`. The
command's `--help` lists its options.

## The guard policy

After the result the command prints one more line. It is `guard policy: equal`, or
`guard policy: differs` followed by both recorded values of every place that differs. A list of
roots is printed whole, in its order and with its repeats. The JSON output has the same content
under `guard_policy`.

The guard policy of a job's session is the roots the session allowed and denied, the path of its
audit file, and the number of denied roots in both copies of the build record. These are not results
of the build. They name the job's own directory and whatever stood next to it. They are therefore
not part of a view or of its digest. They are compared as recorded, with nothing normalized, and two
builds in two directories normally say `differs` because their own paths differ.

The line is information for the operator. `identical` is what states that two jobs are the same
build. Neither the digest nor the exit status depends on the guard policy. Two jobs whose sessions
denied different roots can be `identical`, with exit status 0.

## What the comparison rests on

The tool compares what two verified freezes seal. It attests neither job. A job that someone with
the build's user id edited and sealed again verifies, and the tool then compares the edited job.

Both freezes must verify. The tool has one reader, and that reader performs the freeze's checks
itself, on bytes it reads once each. In the tool's answer, verified means that the rules of the
freeze hold for the bytes it read through its pinned descriptors. The rules cover the mark, the
digest of the freeze record, the list, the sha256 of every sealed file, and the absence of any logic
file or record that is not sealed. The product's own check is `freeze.verify`, which reads by path.
The tool does not call it. [Publishing](publishing.md) describes the freeze.

A job's rows, records, freeze entries, logic files and audits must account for each other one to
one, with the hashes the job states for them. The tool refuses a job in any of these cases.

- An audit that no record lists.
- A helper without a sealed clean audit of its own.
- A manifest that does not list exactly the sealed files.
- A `scope.json` that differs from the sealed scope.

A job with a `shards/` directory needs the freeze of the multi-host build, which leaves that
directory out. [Shares](shares.md) describes such a build.

## How a job is read

The reader opens the job's directory once, by the name it is given, and pins it as a descriptor. It
walks no other path, before or after. It reads how the operating system spells the opened directory
from the descriptor, through `/proc/thread-self/fd`. The tool needs that file system and refuses a
job where it cannot read it.

Every name is looked up, and every byte is read, through descriptors below that root. A directory is
opened from a descriptor above it without following a link. A file is opened the same way and
without waiting for the writer of a pipe. What was opened must be a regular file.

A symbolic link is never followed, not even to see what it leads to. The tool refuses a link in
place of a sealed file, in place of a directory on the way to one, or anywhere at the top of the
job. The transport of a multi-host job is the one exception, and the tool does not look into it. The
tool finds out what a name is through its directory's descriptor, without following a link.

A job is read against the build directory its record states in `out_dir`, wherever it is read from.
A copy of a job, and a job that is reached through a link, therefore have the same view as the job
in its build directory. No path is rewritten because it begins with the directory the job is read
from.

The freeze's check reads by path. It lists every directory by its path and asks about every name
with a logic suffix by its path. A reader that uses descriptors can examine a tree in which such a
path is longer than the file system allows, and the freeze's check cannot. The tool does not accept
more than that check can verify. It refuses a file it reads, a directory, or a name with a logic
suffix whose path below the job's directory is longer than the path limit. It also refuses a name
with a logic suffix that cannot be examined. Any other tree that only a reader by path cannot
examine is outside what the tool decides.

## Name lookups must match the listing

The reader requires case-sensitive lookups. A job must stand on a file system whose name lookups
agree exactly with the names its directories list.

The reason is the freeze's own check. That check finds the two names it writes as a pattern, the
form rows and the `audit` directory, by a lookup under one Python version and among the listed
spellings under another. Where one of those names answers without being listed, the result of the
check can depend on the interpreter. An unsealed `Coverage-forms.json` is one record too many for
one interpreter and of no concern to the other. The result does not always differ. A job whose
`audit` directory is spelled `Audit` and holds no audits misses the same sealed audits under both.

The tool therefore probes the job's directory. It asks for every fixed name that it or the freeze's
check looks up there, as the name is written. Those names are the mark, the freeze record, the list,
the job record, `scope.json`, the form rows and `audit`. It also asks for the mark and the freeze
record in two other spellings each. A directory that ignores case for every name lists at most one
of them. A name that answers without being listed is an alias, and the job is refused with exit
status 2.

The refusal says which name answered and states the requirement. The tool does not know how the
directory comes to answer. Case folding and Unicode compatibility normalization are two ways. The
refusal ends with the case the requirement guards against, given as an example. In that example a
job spells a pattern name another way,
`its directory answers to names it does not list (case-insensitive lookups)`, and the freeze's own
check differs between interpreters. The example is the refused job's own case only where a pattern
name is what answered. The freeze's check looks up the mark, the freeze record, the list and the job
record as the tool does, and it does not read `scope.json`.

The probe has a limit. It asks for these names and no others, so an alias outside the probe can go
undetected. Selective case folding can escape it, and the reader can then return a digest or an
identical comparison on such a file system. In a directory that passes, each fixed name answers only
if it is listed, so a lookup and a match against the listing are one question.

Not every job with an undetected alias passes the remaining checks. Suppose a sealed `b/kernel.yaml`
still answers while the listing spells its directory `wide-b`. The path `wide-b/kernel.yaml` that
the listing yields is not in the frozen list, and the job is refused. The names of sealed files come
from the list and the records. The tool and the freeze's check both look them up, and both match the
patterns against listings, so the two answer alike there. `scope.json` is read by the tool alone.

## What the reader establishes

The reader establishes two things.

- Every byte it compares was read through descriptors below the root it pinned, and those are the
  bytes it verified.
- Each directory is one directory for the whole view. It is opened once, and what is listed in it
  and what is read from it come through that one descriptor.

It establishes no more. The directories are opened one after another. A job that someone changes
while the tool reads it can yield a verified collection of bytes that never stood there together.
The tool compares jobs at rest.

The reader's use of descriptors is bounded by the shape of the job. At its peak it holds these.

- One for the job.
- One for each directory that holds a listed logic file, and one for each directory above it, until
  that directory has been listed.
- One for each top directory that holds a record or an audit, from its listing on.
- One for each directory on the way down in which something is left to examine.
- Two more, for the directory it lists and for the listing or the file it reads.

The reader closes a directory's descriptor once it has opened the last subdirectory that it needs
from it, before it goes down into that subdirectory. A top directory that holds a record or an audit
is the exception, because those files are read later through the same descriptor. A job that needs
more descriptors than the process may hold is refused with exit status 2, like every other job the
tool cannot read. The tool never waits for the writer of a pipe. It does ask the operating system
for every name, so a file system that does not answer makes it wait like any other program.

## What is compared

The view of a job holds these documents.

- The job record, every library record, the scope, the form rows of the coverage check and the
  freeze record. They are compared as parsed JSON.
- Every published logic file. It is compared as text, line by line. TensileLite's loader and PyYAML
  read some scalars differently, so nothing in a logic file is read as a number or a string.

Each Solution UID is first replaced by its order of first appearance in the job's planned library
order. The replacement is made in logic files, records and the freeze record alike, so the
comparison covers which row names which kernel. A UID is taken as TensileLite decodes it, so two
spellings of one UID are one UID. In a logic file each solution must hold its UID once, as one
scalar on one line after its key.

A library whose minimum-cover solve stopped on its time limit is listed separately. What such a
solve reports depends on the load of the machine in any build. It is still compared.
[Selection](selection.md#the-minimum-cover) describes that solve.

## What is normalized

Only what the table `RUN_DEPENDENT` in the module lists is normalized. Each entry of the table
states its reason. The entries fall into these groups.

| What | How it is treated |
|---|---|
| Wall and CPU times, memory, process ids and counts, worker and CPU counts, and what discovery cost the process that produced it | Masked |
| Hashes of files that hold UIDs or times | Masked, after each hash is checked against the sealed bytes |
| The helper rows of a library's audit | Removed, after each listed helper is checked clean |
| The time prefix of log lines | Removed. The time is signed, because the wall clock can be set back between its two readings |
| The last output lines kept of the build check | Only the counts are compared, as described below |
| The hosts of a multi-host build | Dropped |
| The job directory's path, in the fields a build writes the paths of its own files to | Replaced, as described below |
| The job's own summary of its rows' errors | Masked, after it is checked to be the rows' errors, which are compared |
| The session's guard policy | Left out of the view and reported separately |

The build check of a library is TensileLite's logic check of the written file, and the library
record keeps its last six output lines. Of them only the counts `Total`, `Keep` and `Reject` are
compared. For a count that is not among the six kept lines, the comparison uses the count the check
recorded. Progress output in any format, warnings and every other line among the six are left out,
because which lines are among the six depends on the load of the machine. The other fields of the
check are compared one by one. Among them are the lines in which the checker names what it rejects.
The build check records those lines without progress output, with `FILE` in place of the checked
file's path and `UID` in place of a Solution UID, so they are the same in two builds and are
compared as recorded.

The job directory's path is replaced in the fields a build writes the paths of its own files to. The
value must be the directory itself or a path inside it that is spelled without `.`, `..` or an empty
component. In errors and log lines the path is replaced wherever it stands between path boundaries,
if the whole path there is spelled that way. In those lines the random name of the directory a
library was checked in, and the index and process id of a helper, are replaced too. Every other text
stays as recorded, also where it begins with the job's path. A note, the request and the path of an
external executable such as the scorer are examples.

Everything else stays in the view. That includes the derivation and scorer-call counters, the stage
names, the build record, the search settings, the thread policy and the selection check. The
contents of `audit/`, the guard rules of the workers among them, follow the process layout and are
not compared. A path or diagnostic that already holds the tool's placeholder `<job>` is refused.

## From an MCP session

The MCP tool `kintsugi_job_identity` gives the same digest for a job of its session and the same
comparison for two of them. It calls the same functions. Jobs of two sessions are compared by their
digests, or with the command. [Zero-shot MCP tools](mcp-tools.md) describes the server.

## Related pages

- [Shape sampling](shape-sampling.md#reproducibility) says what repeats between two builds and what
  does not.
- [Publishing](publishing.md) describes the freeze that the comparison verifies.
- [Shares](shares.md) describes a job built on several hosts.
- [Selection](selection.md) describes the minimum-cover solve whose time limit is reported
  separately.
- [Zero-shot MCP tools](mcp-tools.md) describes the server and the tool that wraps this comparison.
- The [API reference](../api-reference.md) documents the functions of the module.
