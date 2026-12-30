# Merging shares

The merge makes one job from the shares that several hosts built. It takes no summary that a share
states of itself on trust and checks every file before it creates anything. This page lists what the
merge checks, what the merged job records, how its verdict counts the shares, and what the merge
does not protect against. Read it when a merge refuses a share, or when you need to know what a
merged job proves. [A job built as shares](shares.md) describes how the shares are built.

## What the merge does first

The merge refuses a JOB that exists, before it reads anything. A job is made once, by one merge.

The merge runs discovery and plans the job itself. It compares every share against its own plan and
uses no summary that a share states of itself.

An attempt of a share is a real directory in `K-of-N/` whose name has the form a share gives an
attempt and that holds an outcome. Anything else in `K-of-N/` is neither read nor counted. That
includes a directory without an outcome, a directory with another name, a link and a file. The merge
reports such entries in its progress output, whether it then makes the job or is refused.

## The checks of an attempt

For every share the merge takes the first attempt, in the order of the attempt names, that passes
all of the checks below. Everything is read and hashed before anything is created.

### Reaching the directory

The merge reaches the directory of an attempt without following a link.

- The merge reaches the directory from the job's parent directory step by step. Each step is a real
  directory that is the entry of the directory before it, and it is still the directory it was when
  the merge first entered it. No link is followed, not even one that was put there in the meantime.
- Every file is opened by its full path, and every directory that is listed is reported to the read
  guard of the merging process, so that guard checks what is read.
- A pipe in place of a file is refused without waiting.

### The outcome

The outcome must belong to this job.

- The outcome names this job, this plan and this share.
- It lists exactly the libraries that the merge's plan deals to the share.
- It comes from a host whose fingerprint equals the merge's. With `--mixed-cpus` on the merge, the
  CPU models of two hosts may differ where each host names its own, and the job says so
  ([A job built as shares](shares.md)).

### The files

The directory must hold exactly what the outcome lists.

- Each listed file is a regular file with one name and has the sha256 stated in the outcome.
- A file that is not listed, is missing or differs means the attempt is not taken.
- One exception is a second name of the outcome itself. A writer that is killed between writing and
  renaming leaves one, and it counts as the outcome.

### The records

Every record must be the record the plan expects.

- A record is read from the same bytes of its file that are hashed. A record with a repeated member
  is refused.
- The record is of the library that the merge's own plan has at that number, and it is an MX
  library's record if and only if the plan says so.
- The record names exactly the files such a library writes. They are its record, its audit, its
  helpers' audits, and its logic file in its own directory, named after the problem type the record
  states. Each is marked in the outcome as a library's own file.
- The record serializes to its record file, and it states the sha256 that its logic file and its
  helper audits have.

A record is one of three kinds, and nothing else is taken.

| Kind of record | What it must be |
|---|---|
| A library whose worker died | The row a build writes for such a library, with no files |
| A library that raised an error | The record a worker returns for it, with exactly its members and no logic file |
| A synthesized library | A record that states every setting the plan gave its worker, equal by type and by value |

The settings of a synthesized library are the architecture, the search settings, the pins and
attachments, and the scorer profile if the plan gives one. The profile is compared by the sha256 of
the profile that the scorer builds from the plan's device record and launch policy, as a worker
builds it. The form and the MX plan must be stated if and only if the plan gives one. A record that
leaves a setting out is refused.

### The audits

Every audit must be the document a guard writes.

- An audit is parsed from the bytes that were hashed, and one with a repeated member is refused.
- It must be the audit of a guard that allowed the share's tree and denied the job and every root
  the plan denies.
- What a record says of its audit and of its helpers' audits is held to those documents. That covers
  the process of each, how many paths it opened, how many reads it was refused, and what each helper
  sent of its own audit.
- A record may say that the audit of its library is not clean even where every audit file is clean.
  Its helper pool knows things that the audit files do not show, such as a helper that did not
  receive every function the pool installed.
- A record may not say that the audit of its library is clean where an audit file holds a refused
  read or a helper did not end well.

### What goes into the job

The remaining checks concern what the attempt brings into the job.

- Every part of a record that the build reads once the job is made has the JSON type the build
  expects, an object or a list of objects. The job's rows, the coverage check and the freeze read
  those parts. The merge makes the job's row for the record at this point, once.
- A file that no record names must lie where a library of the share can leave one. That is the top
  of the tree, the directory of one of the share's own libraries, or the name of an audit of one. A
  name that the build itself writes in the job, as a file or a directory, is refused. A logic file
  at the top of the tree is refused, and so is a file anywhere else.
- An attempt must bring no file into the job under a name that a share taken before it brings or has
  as a directory. If it does, the next attempt of the later share is tried, and the merge names that
  share.

## The session of a share

What the job says of a share's session is derived from the session's file-read audit itself, by its
digest and the number of reads its guard refused. The audit must be the audit of a guard that
allowed the attempt's own directory. What the share says of its session must agree with it.

## Making the job

If some share has no attempt that passes, the merge ends with an error that names every share to
build again, with the reason. It has created nothing by then.

Otherwise the merge makes JOB by one exclusive `mkdir` and copies the trees of the shares. It copies
the libraries' own files in plan order and then whatever else a tree holds. It hashes the bytes it
writes against the outcomes once more. A file that changed since the check ends the merge, and no
file is written in place of another file.

From there the merge goes on exactly as a build on one host does after its first pass, with the same
code. It plans the late form libraries against the headers of the built libraries and builds them
with its own pool. It applies the audit rule, runs the problem-type coverage check, writes the job
record, freezes the job and verifies the freeze
([Write, validate, publish and freeze](publishing.md)).

## What the merged job records

The job record of a merged job has one more section, `shards`, which is the record's name for the
shares and is sealed with the record. It holds the number of shares, the digest of the plan and the
sha256 of the fingerprint. For each share it holds the attempt that was taken, with the following.

- The name of the attempt's directory.
- The sha256 of its outcome, of its host's name, of its fingerprint and of its CPU model.
- Its session, as the session's audit holds it.
- How many complete attempts there were and which were passed over.

The generated reference documents the shares module, which writes the section
([API reference](../api-reference.md)).

The section holds no host name, no path and no text of a share. The name of an attempt is 16 hex
digits, what the guards deny is in the fingerprint as digests, and the reason an attempt was passed
over is reported while the job is merged.

Nothing of `JOB.shares` is inside JOB. The freeze is therefore the same as for any job, and the
audits in JOB name the job's own paths.

## The verdict of a merged job

The verdict counts the session of every share beside the merge's own session. A share without a
file-read audit of its session is a reason in the verdict, and so is a share whose audit holds a
refused read. This applies to every verdict that takes the sessions into account. A job in which no
logic file is left is `failed` before the sessions are looked at, as on one host.

Two checks after the build are not available for a merged job.

- A dataset registered with the evaluation plan is not proven to have been withheld from the build.
  The guards of the shares' sessions are not in the merged job.
- The trace review refuses a job with a `shards` section. One trace of the merging process cannot
  show what the shares read. The external audit of the acceptance check is therefore not available
  for such a job ([Evaluation after the freeze](evaluation.md)).

What a build on one host guarantees stands for a merged job too. Each library runs in a process of
its own under its own guard, and its audit is copied and sealed with it. A missing or failed audit
withdraws every library of the job. The freeze seals exactly the bytes the workers reported.

## Limits of the merge

A merge whose command did not end with its verdict line may leave JOB behind. The command may have
failed or been stopped. What is left is either part of a job, or a job that is frozen and verifies
but whose command wrote the session's file-read audit after the freeze. In either case remove JOB
and merge again. Before you remove it, make sure that this merge made the directory and that none
of its processes still runs. A JOB that existed before the merge started was refused by the merge
and is not its output. A merge does not change the shares.

A helper of a library that was killed can write its audit after the outcome was written. A merge
that lists the attempt after that refuses it and names the file. A file with two names in a share,
which a library leaves when it is killed while it publishes, is refused as well. Build that share
again in both cases.

A build and a merge never write the same job. A build creates a missing output directory in one
exclusive step, whether the command, a Python caller or an MCP call starts it. A build is refused
where the directory exists and has a shares directory beside it, because a merge made that
directory. A directory that the command created counts as its own for that one build only. Two plain
builds that both find the same empty directory are not kept apart.

A file in a share's tree can lie at a path that a late form library writes later. That library's
record and audit are then written over it. A file at the place of its logic file makes that library
fail, because a logic file is never published over a file. A library of a share leaves files only in
its own directory and under its own audit names, so this situation requires a share that was
altered.

The merge cannot tell a consistent forgery of a whole attempt from a real one. Each share's command
prints the digest of its outcome, and the job seals the same digest as `outcome_sha256`. An operator
compares the two.

## Related pages

- [A job built as shares](shares.md) describes how a share is built, the outcome it writes and the
  host fingerprint.
- [Check processes](check-processes.md) describes how the digest check of the records runs in
  parallel.
- [Write, validate, publish and freeze](publishing.md) describes the steps a merge runs after it has
  copied the shares.
- [The read guard](read-guard.md) describes the audits the merge reads.
- [Evaluation after the freeze](evaluation.md) describes the checks that are not available for a
  merged job.
