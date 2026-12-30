# The coverage cache

This page describes the cache that keeps the results of the architecture enumeration on disk. It
covers what the cache holds, how a prepare step fills it, how a build reads a prepared cache without
writing to it, and where a cache may be placed. Read it if you build the same architecture more than
once, or if you build one job on several hosts and need every host to plan from the same rows. The
cache is implemented in [coverage.py](../../advisor/zeroshot/coverage.py) and
[mx.py](../../advisor/zeroshot/mx.py), and the driver's options are in
[driver.py](../../advisor/zeroshot/driver.py).

## What the cache holds

The enumeration of an architecture takes minutes of CPU time, and its result does not depend on the
job. The process keeps the result in memory. With a cache directory it also keeps the result on
disk.

The directory holds three kinds of entry.

- The rows of the problem types, which [Problem types](problem-types.md) describes.
- The rows of the forms, which [Request forms](request-forms.md) describes.
- The MX cases of each type, one entry per type, which [MX cases](mx-cases.md) describes.

Each entry is stored under a key. The key is made of everything the rows are computed from.

- The architecture.
- The toolchain, as the assembler capabilities and the fp8 encodings of the target.
- The generator, which is TensileLite's generator sources, its Kintsugi helpers and the rocisa
  module.
- The Kintsugi sources.
- The scorer module.
- The device profile of the scorer, with the operand memory setting.

An entry under another key is a miss. The key of the form rows also holds the registered owners of
the delegated keys. The key of the MX entries also holds the digest of the API tables in
`mx_api.json`.

The record of the MX cases of a type also carries the digest of its rows as they were probed. In
that digest a tuple is not a list. The record is written only if it reads back to that digest, and
it is a miss otherwise.

Rows that are not facts about the target are never stored. A verdict with an error is neither kept
nor cached, and neither is an enumeration during which the read guard refused a read.

## Naming the cache

The driver takes the directory as `--coverage-cache DIR`, for the length of the command. The default
is the environment variable `KINTSUGI_COVERAGE_CACHE`. The coverage command and the MX command take
the same option. A process can also set the cache itself, with `coverage.set_cache_dir(path)`. A
command that names no cache then uses the cache its process has set.

A build that names a cache and gives no other cache option probes what the cache lacks and keeps it.
A build without the option and without the variable, in a process that has set no cache, keeps the
rows in memory only.

## The prepare step

The prepare step fills the cache and builds nothing.

```
python3 -m kintsugi.advisor.zeroshot.driver --arch A --coverage-cache DIR --prepare [--workers N]
```

The step exists so that several builds can plan from rows that one process probed under one key. The
rules below follow from that aim.

### What the step probes

The step starts from nothing that the process kept of the architecture. That covers the rows, what
the toolchain answered and the digests of the sources. The step runs once in a process. A process
that has prepared an architecture, or has tried to, does not prepare it again.

The step probes every entry that the directory lacks in the form a prepare step publishes. It probes
under a read guard with the rules of a build's session.

No thread of the process writes the cache while the step probes. The step holds each record in
memory. It takes a record at the point where a build would have stored the rows, or at the point
where the rows were read from the cache.

The cache settings are held while the step runs. A call that would change them is refused.

The step holds one record of the type rows, as it probed them or read them. The forms are probed
from the step's own copy of that record, and the record of the forms names the type rows it was
probed from by their mark.

The MX cases are probed in no more processes than a build starts for them.

### When the step publishes

The step publishes its records once the probes have ended, and only if all of these hold.

- The cache settings, the key and the form owners are the ones the probes started under. The key is
  computed again from the files for this comparison.
- The rows the process holds are still the rows of the step's records.
- The read guard has refused no read.

The step reads nothing between the computation of the key and the first write.

Each entry is written whole, with a mark. The mark is named `prepared` and is the digest of the rows
in the order they were probed. The form rows are published only with their type rows. The step
removes nothing from the directory.

After publishing, the step reads each entry back as a reader takes it. It exits with 0 only if every
entry is there and equal to what was probed.

### What the step does not publish

Rows with a tool failure are not published, because a tool failure is not a fact about the target.
The step looks for them in its own records. They are the following.

- Type rows that hold a tool failure.
- The form rows that were probed from such type rows. Forms are probed in the layouts that the type
  rows show as supported.
- Form rows that leave a form unresolved because the assembler could not run or because its probe
  process died.
- The MX cases of a type that hold a tool failure.

After a refused read nothing is published, and the process forgets what it holds of the probes.

### Entries of a build and entries of a prepare step

An entry that a build stored has no mark. The prepare step probes it again and replaces it. A build
never replaces an entry that a prepare step published.

### How to run the step

Run the step with the toolchain and the sources that the builds will use.

Run it without a compiler launcher. The launcher variables are `Tensile_ASM_COMPILER_LAUNCHER` and
`Tensile_CXX_COMPILER_LAUNCHER`. The key has no part for a launcher, so the step refuses to run with
one set, as a share of a job does.

Prepare first, then build. A prepare step and a build in another process that write the same
directory at the same time are not serialized.

One more limit concerns threads. Another thread of the process can ask for rows while a step runs.
It is answered as it would be outside a step, from what the process holds or by probing for itself,
and it writes nothing meanwhile. The step publishes only its own records.

## A cache that is only read

With `--read-only-cache`, a build plans from a prepared cache or stops.

Such a build takes an entry only under these conditions.

- The entry has the mark of a prepare step, and its rows are in the order they were probed.
- Form rows are taken only beside the type rows that their record names, and only if they hold a
  verdict for every form that the probe asks of those type rows.
- The entry is read from a regular file, without waiting.

The build creates or replaces nothing in the directory, and it does not create the directory. It
probes nothing in place of an entry.

What the process holds in memory, it holds under the directory and under the key it read the rows
with. The directory is resolved when it is set, and the key is computed once per request. Rows that
the process probed itself, or read under other settings, are not used. These checks are made where
an entry is read.

Rows are handed out as the objects the process holds, as everywhere in `coverage.py`. A caller that
changes them changes what later callers in that process get.

Where the cache has no entry for the toolchain and the sources of the build, the driver names what
is missing before it makes anything. That is the type rows, the form rows or the MX cases of a type.
An entry that is refused when it is read stops the build there, with a `CoverageError`.

The result is that the builds of one job, on any hosts, plan from the same rows, the ones that one
prepare step probed. Otherwise none of them plans. The job is the same as the job of a build that
probes for itself. [test_prepared_cache.py](../../tests/test_prepared_cache.py) checks this.

A build still derives for itself what is outside these three kinds of entry. That is the kernel plan
of a base library with a 4-bit or 6-bit input.

## Where a cache may lie

The driver refuses each of the placements below before it makes anything.

- The cache and the job must not lie inside one another.
- The cache must lie apart from the parent directory of the job. To the read guard of a build, what
  stands beside a job is another job, so every read of a cache there would be refused.
- No cache lies inside what its key is computed from, which is the Kintsugi package, the generator
  and the rocisa module. Its entries would change the key.
- No cache lies inside the shares of a job, which is the directory `JOB.shares`. This holds whether
  the job is built as shares or not.
- No directory that `tempfile` may use lies inside a cache that is only read. Those directories are
  the choice of the process itself, `TMPDIR`, `TEMP`, `TMP`, `/tmp`, `/var/tmp`, `/usr/tmp` and the
  working directory.
- No command writes inside a cache that its process has set to be read only.

The build function, a share and a merge also refuse a job that lies inside a cache the process only
reads, or that holds such a cache.

## Which rules a command runs under

A process can set a cache to be read only, with `coverage.set_cache_dir(path, read_only=True)`.
Later commands in that process inherit the setting.

- A command that names no cache, in a process that has set one to be read only, holds that cache to
  the rules of `--read-only-cache`.
- A command that only reads its cache holds that setting until the command ends.
- A build that gives none of these options, in a process that has set no such cache, uses the cache
  of the environment. It probes what the cache lacks and keeps it.

A share and a merge of a job built as shares follow the read-only rules when they are given
`--read-only-cache`. Otherwise they use no cache at all. [Shares](shares.md) describes them.

## Related pages

- [Problem types](problem-types.md), [Request forms](request-forms.md) and [MX cases](mx-cases.md)
  describe the rows the cache holds.
- [Coverage check](coverage-check.md) describes the check that reads the rows.
- [Shares](shares.md) describes a job built on several hosts, whose builds plan from a prepared
  cache.
- [Read guard](read-guard.md) describes the read guard and what it refuses.
