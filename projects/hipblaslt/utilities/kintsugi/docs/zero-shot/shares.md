# A job built as shares

A zero-shot job can be built by several hosts that share nothing while they build. Each host builds
one share of the job's libraries, and one merge makes the job from the shares. This page describes
how to run such a build, what a share writes, what must be equal across the hosts, and how a share
that stopped is built again. Read it when one machine is too small or too slow for a job.
[Merging shares](merging-shares.md) describes the checks of the merge.

## Why a job can be split

The libraries of a job do not depend on each other until the late form libraries are planned. Those
are the libraries for forms that no built library covers, and they are planned against the headers
of the built libraries. Everything before that point can be built in any order on any number of
hosts.

There are two commands, and no process waits for another. The first runs on each host, in any order,
for K from 1 to N. The second runs once, anywhere the shares can be read.

```
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out JOB --share K/N
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out JOB --merge-shares N
```

There is no lease, heartbeat, claim or coordinator, and no work moves between hosts while they
build.

## The Python interface

In Python a share is built in four steps with [shares.py](../../advisor/zeroshot/shares.py) and the
driver.

```python
part = shares.Share(JOB, K, N)
part.reserve()
build_all(ARCH, JOB, shares=part)
part.finish()
```

The merge is one call.

```python
build_all(ARCH, JOB, shares=shares.Merge(JOB, N))
```

The generated reference documents both classes and `build_all`
([API reference](../api-reference.md)).

Only the driver command runs the session under a read guard and gives `finish` the session's
file-read audit. A share built in Python without that audit is still merged, and the build checks of
that job never pass. Its verdict says that this share states no file-read audit of the session. If
no logic file is left in the job, the verdict is `failed` and says that none was written, and that
verdict is given before the sessions are looked at.

Run a share or a merge in a process of its own, as the command does.

## What a share builds

A share is an ordinary build on one host. It runs discovery and plans the whole job, as any build
does. Its discovery probes within the CPU budget of the build, and so does the discovery of a merge.
The plan lists every library of the first pass in start order, longest first. The first pass holds
the base types, the forms that are planned before synthesis and the MX cases.

Library i of the start order, counted from 0, goes to share `(i mod N) + 1`. This spreads the long
libraries over the shares. With fewer libraries than shares, some shares hold no library and still
write their outcome.

The share builds its own libraries with the ordinary pool, workers, helpers and guards
([Workers and the CPU budget](workers-and-budget.md)).

## The directory of a share

A share writes its libraries, records, audits and outcome into a directory of its own and nowhere
else. The directory is `JOB.shares/K-of-N/<attempt>/`, where the attempt is a name of 16 hex digits.
It is made by one exclusive `mkdir` below real directories, never through a link. The section on
what the split costs names the few other places that any build writes to.

The libraries are staged under `tree/<the job's own name>/` in that directory. The reason is
TensileLite's logic check, which reads the names of the directories above a logic file. It skips a
file below an `Experimental` directory and takes the nearest architecture or chip-id directory. With
the job's own name in its place, the check reads there what it reads in a plain build.

The records of a share name the job's paths, and so do the audits of the libraries' guards and of
their helpers' guards. A guard that allows the tree of an attempt and denies the job writes the
tree's paths as they are in the job. Records and audits therefore read as they do in a job that was
built on one host. An access to the job itself is refused by such a guard and is a violation in its
audit, under the job's own path.

Every record and every audit of a share is written as a new file. It is never written in place of
another file and never through a link. If a link or a pipe was put where such a file is to be
written, the library ends as a library whose worker died.

## The outcome of a share

When all the work of the share has ended, the process writes the session's file-read audit into the
directory. Last of all it writes `outcome.json`, whole and never in place of another file. The
outcome states the following.

| Part | What it states |
|---|---|
| The plan | The sha256 of the plan in one canonical encoding. The plan covers the architecture, the job's path, N and the scope. It covers the settings every worker gets, the roots the guards deny and the effective request. It also covers every library of the first pass in start order, with everything its worker is given except the helpers, which each host decides |
| The libraries | For each library of the share, its number in the plan, its type and layout, and the name of the file that holds its record as its worker returned it. That record file is a new file of the share, `records/<number>.json` with the library's number in the plan, and it carries the sha256 of every file the library wrote |
| The files | Every file the share's directory holds when the outcome is written, by its path there, with its sha256 and whether it is a library's own file. The session's audit is among them |
| The host | The host's name for itself and the host fingerprint described below |
| The session | What the command says of the file-read audit of its session. A merge reads the audit itself |

The outcome holds no record, so it takes about a kilobyte per library whatever the records hold. An
outcome may be 16 MiB at most, and a file of a share 256 MiB at most. Both limits are constants of
the shares module.

A share writes no outcome, and says why, in four cases.

- A file of a library is not what its worker reported.
- Something in the directory is not a regular file with one name. A link, a pipe, or a file that is
  also a file of something else are examples.
- The directory already holds records. An attempt is finished once, and an attempt whose `finish`
  failed is dead.
- The outcome would be larger than a merge reads. The job then needs more shares.

A share without `outcome.json` is not complete, and nothing of it is ever read.

A library whose worker died is in the outcome as it is in a build on one host. It is a failed row
without an audit, which withdraws the job.

A file that no library reported is listed like any other file and goes into the job with the
libraries. Such a file is left in the tree by a worker that died, or by a worker that failed after
it wrote one. In the job, the build's own rules apply to it as on one host. A missing audit
withdraws the libraries, and the freeze refuses a logic file that is not a published library.

## The host fingerprint

The fingerprint states what a library record depends on besides its task. The merge takes a share
only if the fingerprint of the share's host equals its own. The fingerprint covers the following.

- The toolchain record of the build record.
- The compiler that the architecture is probed with, by the name and sha256 of the file that the
  generator's loader resolves through its links. Two compilers can answer the probes alike, so the
  file itself is hashed.
- The HIP version the generator builds for.
- The digest of the generator, and a digest of what the generator bundles beside its sources, which
  is its list of known bugs.
- The digest of Kintsugi's sources and a digest of every file of the package.
- The scorer module, its executable and what its probe says of the architecture. The module must
  answer for the architecture.
- The versions of Python, NumPy, SciPy and the YAML reader.
- The CPU model.
- The sha256 of every environment variable that Kintsugi and the generator read.
- The sha256 of what the host's guards deny, as the host resolves it.

The environment part covers the `KINTSUGI_*` variables, the `Tensile_*` and `TENSILE_*` variables,
and the names the shares module lists for the generator, such as `ROCM_VERSION`, `ROCM_PATH` and
`HIP_PATH` and the switches of the generator's own tools. The `KINTSUGI_*` variables that only say
what one host may use, such as `KINTSUGI_CPU_BUDGET` and `KINTSUGI_WORKER_MEMORY_MB`, are left out.
The shares module lists them.

A share or a merge on a host that cannot state a part of the fingerprint refuses to build. A host
whose kernel names no CPU model is one example.

`--mixed-cpus` on the merge lets two named CPU models differ, and the job says so. Kintsugi does not
claim identical results across CPU models.

The fingerprint does not cover the shared libraries that the compiler or the scorer loads, and it
does not cover the path at which the scorer module is installed, which a record names. All hosts
must therefore use one checkout and one toolchain installation at one path. Compilers that load
different libraries can accept different kernels, and the search then selects other kernels.

## Coverage caches

A coverage cache that several hosts write is not something a fingerprint can state, so a share and a
merge do not share a writable coverage cache.

For the time its build runs, a share or a merge switches a configured coverage cache
(`KINTSUGI_COVERAGE_CACHE`) off for its process and for the processes it starts. It says so in one
progress line and puts the setting back when the build ends. Making a `Share` or a `Merge` object
changes nothing in the process. A cache that lies inside JOB or `JOB.shares` is refused, and so is a
cache that is switched on while the build runs.

One cache is left on, a prepared cache that the process only reads, given with
`--coverage-cache DIR --read-only-cache`. [The coverage cache](coverage-cache.md) describes the
prepare step. The share or the merge then plans from the rows that one prepare step probed, or it
stops, and it writes no cache. The processes it starts still get no cache. The cache must stay that
one read-only cache from the first step of the build to its last, so a call that would change its
settings is refused where it is made. The command refuses a cache that a share or a merge would
write.

## What is refused before anything is made

A share or a merge refuses the following before it makes any file.

- A compiler launcher, set with `Tensile_ASM_COMPILER_LAUNCHER` or `Tensile_CXX_COMPILER_LAUNCHER`.
  A launcher is a program of the host that runs in front of the compiler, and no fingerprint states
  it.
- The generator's debug output, set with `ENABLE_DEBUG_STINKYTOFU_ASM` or
  `ENABLE_DEBUG_STINKYTOFU_LOGICAL`. It is written into the working directory, which hosts may
  share.
- A JOB inside the installed package, the generator or the rocisa module. Every host hashes those
  directories whole for its fingerprint.
- A share whose tree path is too long. A library needs 1024 bytes of path below the tree. If the
  tree path plus that room is longer than a path may be, the share is refused, because on one host
  the same library has a shorter path and would be built.

Scratch files, which are the probe journals and the scratch of the assembler and of the MX probes,
are in the system's temporary directory and are removed, as in any build.

## Building a share again

A host that dies, an allocation that is cancelled or a share that is killed before its outcome
leaves a directory without an outcome. Build that share again. It gets a new directory, and the old
one is never read. Then merge the job. This is both the retry and the resume of a job built as
shares.

A complete attempt stays the share until its directory is removed. To replace one, for example
because a library in it failed for a reason that is gone, remove its directory and build the share
again.

A share whose command is killed behaves as a build on one host does. The processes it started are
not ended with it. End them before you build the share again. What they still write goes into the
dead attempt, which nothing reads.

## What the split costs and requires

- Each share runs discovery itself, and so does the merge. N shares pay for discovery N times in
  parallel and the merge pays once more.
- Every host must resolve JOB to the same path, because the records name the job by it.
- The late form libraries are built by the merge alone.
- A long-lived Python process that already holds probe rows in memory uses them for a share or a
  merge run in that process, as for any build in it. The rows may have been probed or read from a
  cache before. The command avoids this because it is a process of its own.
- A share and a merge write nothing outside their directories and the system's temporary directory.
  The exceptions are what any build of the checkout may write, namely Python's bytecode caches and
  the index refresh of the `git status` that the build record runs.

## Related pages

- [Merging shares](merging-shares.md) describes what the merge checks, what it records and its
  limits.
- [Workers and the CPU budget](workers-and-budget.md) describes the processes inside each share.
- [Check processes](check-processes.md) describes the parallel digest check of a merge.
- [Write, validate, publish and freeze](publishing.md) describes the driver checks and the freeze
  that end a merged job.
- [The read guard](read-guard.md) describes the guards and audits a share writes.
- [The runbook](runbook.md) gives the commands for a build on several hosts.
