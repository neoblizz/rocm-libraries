# Kintsugi zero-shot Origami libraries: runbook

The commands to build a zero-shot library for an architecture, review its isolation using the file-read audits and the external trace, and plan,
record and check its GPU evaluation. [KINTSUGI_ZERO_SHOT.md](KINTSUGI_ZERO_SHOT.md) explains what
each step does and why; [KINTSUGI_ZERO_SHOT_HISTORY.md](KINTSUGI_ZERO_SHOT_HISTORY.md) records the
earlier runs.

| Steps | What | Runs on |
|---|---|---|
| 0 to 2 | Prerequisites, per-architecture code, the scorer | CPU |
| 3 | Probe coverage | CPU, command line |
| 4, 5 | Start the server without existing logic under `strace`, build over stdio, stop the server | CPU, MCP |
| 6, 7 | Check the records, review the trace, verify the freeze | CPU, command line |
| 8, 9 | Write the acceptance criteria, draw the evaluation sizes, publish the plan (once) | CPU, command line |
| 10 | Run the plan | GPU, outside Kintsugi |
| 11 | Record the results, run the acceptance check | CPU, command line |

From step 6 on, the runbook uses the command-line form of each check, not the MCP tool of the same
name (`kintsugi_freeze_check`, `kintsugi_evaluation_sizes`, `kintsugi_evaluation_plan`,
`kintsugi_record_evaluation`, `kintsugi_acceptance_check`). Both call the same functions and write
the same files, but the tools serve only the session that built the job: the trace is complete
only once the server has exited, a job cannot be looked up after that, and a server never reads a
dataset under one of its deny paths.
`kintsugi_strace_review` is the tool form of the trace review of step 6, for the session that built
the job.

Paths are relative to `projects/hipblaslt/utilities/kintsugi/` unless they say otherwise.
`<out_dir>` is the job's output directory (step 6).

An earlier, longer runbook that is not in this repository predates
some corrections here: it names a capability key the server never returns (`origami.zero_shot_native`)
and estimates the required libraries as "supported types × 4", which ignores complex layouts. Use the
capability fields and `coverage.covered` below instead.

---

## Step 0. Prerequisites, pinned and recorded

- ROCm compiler and assembler for the target (`--offload-arch` must accept it).
- A rocisa build, a Python 3.11 or later (for `-P`) with NumPy, SciPy 1.9 or later (HiGHS for `milp`)
  and PyYAML (the `zeroshot` extra of `pyproject.toml`), and nanobind for the scorer.
- A Git checkout of the sources: the job records its commit, and without one the verdict is `checks_failed`.
- `PYTHONPATH` covering `projects/hipblaslt/utilities`, `projects/hipblaslt/tensilelite` and the rocisa
  build directory, run from `projects/hipblaslt/utilities` with `python3 -P`.
- Record the compiler version, the Python dependency versions, the source commit, and the sha256 of the
  `origami-score` executable and of its adjacent `_origami_edit_delta*.so`.
- Apply the device isolation of step 4 to every CPU step, including the coverage preflight: HIP-linked
  imports (Origami, rocisa) open the device node even for CPU work.

---

## Step 1. Per-arch code, committed before the run

- Origami's arch constants and matrix-instruction latency table. No architecture is listed in the
  binding or in Python: the profile follows from Origami and a device record.
- A device record of the target, kind `properties`, with the fields HIP reports on it ([design §3.5][d-3.5]). Pass it
  with `KINTSUGI_DEVICE_PROPERTIES`, or add it to `shared/origami/edit_delta/devices.json` and rebuild.
  With a nominal record, or none, the profile **does not claim to be the runtime's**: `device_profile.status` reads
  `nominal` or `unknown`, and the acceptance check's `device_profile` check passes only with a
  passing replay of the kernel selection. A job needs that replay in any case (the `kernel_match` check); a
  `matches_runtime` profile only passes its own check without it.
- If the handle's summation-order default changes for the arch, the record's `uniformSummationOrder`
  (a test holds the reference records to the handle's rule).
- Nothing per arch in the tests: the profile and runtime-pick tests (`tests/test_profiles.py`) walk the architectures the scorer names.
- Arch-specific items to check: wave64; MFMA shapes per type; FNUZ fp8 on gfx942; XCD count and
  `WorkGroupMappingXCC`; LDS rate (`LDS_BYTES_PER_CLOCK`); fp32/fp64 becoming MI and Origami-scoreable;
  chip-ID predicates (gfx950); the logic directory layout.

---

## Step 2. Build the scorer at the same commit

Configure `shared/origami` with CMake and
`-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON`. Point `KINTSUGI_SCORER` at the `origami-score` executable;
`native_module` loads the first sorted `_origami_edit_delta*.so` beside it and refuses one older than
`RANK_PARITY = 5`. The scorer build reads TensileLite's type table from
`projects/hipblaslt/tensilelite/rocisa` (`-DORIGAMI_TENSILELITE_ROCISA_DIR` elsewhere).

---

## Step 3. Probe coverage first

```
python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --variants --output probe.json
```

Exit 0 means complete, 1 incomplete, 2 no verdict (cannot enumerate, broken toolchain). Resolve every
type that is not buildable, undetermined or a check error by fixing the scorer profile, widening the search or fixing TensileLite.
**Never exclude a type by hand.**

---

## Step 4. Start the server without existing logic

The environment is set by the operator. The server checks
only the three device masks (it refuses to start otherwise); the deny paths, the hidden device node
and the trace are the operator's.

```
cd projects/hipblaslt/utilities
export PYTHONPATH=$PWD:$PWD/../tensilelite:<rocisa build dir>
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
export KINTSUGI_SCORER=<path>/origami-score
export KINTSUGI_OPERAND_BUDGET_BYTES=<bytes of device memory the operands may use>
export KINTSUGI_DENY_PATHS=<earlier runs>:<installed libraries>:<evaluation data>
<hide the device node> strace -f -y -e trace=%file,%process,chdir,fchdir -o TRACE \
    python3 -P -m kintsugi.mcp --work-dir FRESH_DIR/work --no-existing-logic --wait 50
```

- Hide the device node with a `/dev/null` bind mount in a user and mount namespace: `/dev/dxg` on WSL,
  `/dev/kfd` and `/dev/dri` elsewhere. Workers set only `HIP_VISIBLE_DEVICES` by default.
- The trace needs the process events (`%process`: clone, fork, exec, exit) and must not be quieted
  (`-qq` drops the exit lines): `attest` uses them to tie each worker to the server. Write it with
  `-o`; `-y` prints descriptor paths, which resolve relative opens and expose links. The filter the
  earlier runs used (`-f -qq -e trace=%file`) cannot be attested.
- Evaluation data must be under a deny path here for the plan to show later that the build was denied it (step 9).
- `kintsugi/scripts/mcp-server.sh --trace TRACE --hide-device NODE --work-dir FRESH_DIR/work` is this
  command, from any directory: it sets the masks and `PYTHONPATH` (the rocisa build from
  `KINTSUGI_ROCISA`), starts the server so that it reads no existing logic, under that `strace`, and covers each NODE that
  exists. `KINTSUGI_SCORER` and `KINTSUGI_DENY_PATHS` stay the operator's.

---

## Step 5. Build over stdio, then stop the server

The exchange is newline-delimited JSON-RPC:

```jsonc
→ {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"client","version":"1"}}}
→ {"jsonrpc":"2.0","method":"notifications/initialized"}
→ {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"kintsugi_capabilities","arguments":{"arch":"ARCH"}}}
   check: no_existing_logic == true, modes.library.available == true,
          modes.library.origami_ranking["ARCH"].available == true (its device_profile.status
          is "matches_runtime", "nominal" or "unknown"; the acceptance check always needs a passing
          kernel match, and only "matches_runtime" passes its device_profile check without one)
→ {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"kintsugi_parse_request","arguments":{"description":"<the request, with ARCH>"}}}
   check: ready == true, source == "zero-shot", data_types, coverage.passes, effective_request
→ {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"kintsugi_build_library","arguments":{"description":"<the same text>","wait_seconds":30},"_meta":{"progressToken":"build"}}}
   → {"job_id":"<JOB>","state":"running",...}
→ {"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"kintsugi_job","arguments":{"job_id":"<JOB>","wait_seconds":600}}}
   repeat while state is running; save the final reply as build-result.json
→ {"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"kintsugi_problem_type_support","arguments":{"job_id":"<JOB>"}}}
→ {"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"kintsugi_freeze_check","arguments":{"job_id":"<JOB>"}}}
   then close stdin: the server stops and closes its audit, which completes TRACE
```

- The request is one plain-English sentence; [design §1.1][d-1.1] has the one the earlier runs sent.
- Stop the server once the freeze is checked. The trace review (step 6) needs the finished trace,
  and the steps after it use the command line: a job can be looked up only in the session that
  built it, and the plan can be published only once (step 9).
- Read each tool's answer from `result.structuredContent`.
- Handle three cases separately: a JSON-RPC `error` (invalid params, for example an unknown property), a
  tool error (`result.isError == true`), and a normal answer containing `needs_input` (a question, not
  an error). Send the exact prose; add no structured overrides.
- The job state follows the verdict ([design §1.4][d-1.4]): `succeeded` only for a complete, frozen job. The first
  text block of the reply is `CHECKS PASSED`, `CHECKS FAILED: reasons` or `FAILED: reasons`; report it verbatim.
  A full-architecture claim still needs `scope.all_types=true` and `coverage.scope="architecture"`.
- `kintsugi/scripts/mcp_client.py` makes these calls (capabilities without `arch`, so for every
  architecture) and keeps the transcript and each answer in DIR, which must hold no earlier session:

  ```
  kintsugi/scripts/mcp_client.py --out DIR --request-file REQUEST.txt \
      --then kintsugi_problem_type_support --then kintsugi_freeze_check \
      -- kintsugi/scripts/mcp-server.sh --trace DIR/trace --hide-device NODE --work-dir DIR/work
  ```

  Before it builds, it checks that the server offers each tool, that each planned call fits the schema
  the tool advertises (argument names, required arguments, number bounds), that
  `modes.library.available` is true, and that the parse is `ready` with mode `library`. The other
  checks above stay manual, on `capabilities.json` and `parsed-request.json`: `no_existing_logic`,
  `origami_ranking` for the architecture and its `device_profile`, `source`, `data_types`,
  `coverage.passes` and `effective_request`. It stops at a question (`needs_input`, or a parse that is
  not `ready`), prints the job's support table (what was built per data type and transpose) and then
  the verdict line, and exits 0 only when the job state is `succeeded` and every
  `--then` tool answered. A `--then` tool gets this session's job ID, which its arguments cannot
  replace, and the JSON object after `=` (`@FILE` reads it from a file); a second call of the same
  tool is saved as `<tool>-2.json`.

---

## Steps 4 and 5 on several hosts

Steps 4 and 5 build on one host. The driver's command line builds the same job on any number of
hosts ([design §3.12][d-3.12]): each host builds one share of the libraries, sharing nothing with
the others while it builds, and one command merges the shares into the job.

Every host needs the same checkout and Python environment at the same path, the same ROCm
installation (compiler, HIP version and the libraries they load), the CPU-only variables of step
4, and the same value of every variable Kintsugi and the generator read: every `KINTSUGI_*`
variable except `KINTSUGI_CPU_BUDGET`, `KINTSUGI_WORKER_MEMORY_MB`, `KINTSUGI_COVERAGE_CACHE`,
`KINTSUGI_MX_WORKERS` and `KINTSUGI_CACHE_DIR`, and the generator's own (`Tensile_*`, `TENSILE_*`,
`ROCM_VERSION`, `ROCM_PATH`, `HIP_PATH` and the others the design lists). Hosts that build one job
share nothing: a share and the merge do not use `KINTSUGI_COVERAGE_CACHE` while they build, say so
in one line, and refuse a cache directory inside `<out_dir>` or `<out_dir>.shares`. The one thing
they can read in common is a prepared cache (the first command below). Unset a
compiler launcher (`Tensile_ASM_COMPILER_LAUNCHER`, `Tensile_CXX_COMPILER_LAUNCHER`) and the
generator's debug switches (`ENABLE_DEBUG_STINKYTOFU_ASM`, `ENABLE_DEBUG_STINKYTOFU_LOGICAL`): a
share and the merge refuse to start with one set.
`<out_dir>` must not exist, must not lie inside the Kintsugi package, the generator or the rocisa
module, and every host must see it under one resolved path (its parent directory at the same path,
with no symbolic link that hosts resolve differently): the records carry that path and the plan's
digest covers it. A share built where it resolves to another path is not merged; the merge says
`build again share K (<its directory>: it was built for the job '<that path>': every host must
resolve the job to one path, and this one resolves it to <path>)`. Keep the path short: a share
stages its libraries below `<out_dir>.shares/K-of-N/<16 hex digits>/tree/<name of out_dir>` and
refuses to start if that path with 1024 more bytes is longer than a path may be on the host.

```sh
# Optional, once, before the shares: probe ARCH into a directory that every host can read.
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --coverage-cache <cache_dir> --prepare
# Every share and the merge then take: --coverage-cache <cache_dir> --read-only-cache

# Share K of N, on any host, in any order. Each writes <out_dir>.shares/K-of-N/<a new directory>.
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --share K/N

# As a Slurm array of N tasks: sbatch -a 1-N share.sh, where share.sh runs
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> \
    --share "$SLURM_ARRAY_TASK_ID/$SLURM_ARRAY_TASK_COUNT"

# Or as a plain loop over machines reached with ssh (set the same environment there):
#   for K in 1 2 3; do ssh "host$K" "cd <checkout> && <the share command with $K/3>" & done; wait

# Then, once, on any host that can read <out_dir>.shares:
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --merge-shares N
```

- Give every share and the merge the same request options (the type, variant, pin and attach
  options): a share built from another plan is not merged. The worker and helper counts are each
  host's own.
- A share is a build of its own and takes the CPUs a build takes. Shares that run at once on one
  host each need their part of it: give each its own worker count (`--workers`), a Slurm allocation
  or `KINTSUGI_CPU_BUDGET`. Each bounds the libraries and the probes of discovery of a share and of
  the merge.
- A share prints `SHARE K/N: ... outcome sha256 ...` and exits with 0 when it is complete, every
  library of it was built and the file-read audit of its session holds no refused read, with 1 when it is
  complete but a library failed or its session refused a read, with 2 when it refused to start or
  to write its outcome (the reason is printed; an attempt whose outcome was refused is dead), and
  leaves no `outcome.json` when it was stopped: then run that share again. Nothing of an attempt
  without an outcome is read, and its directory can be removed. A command that was killed alone
  leaves the processes it started running, as any build does: end them on that host before the
  share is run again there. What they still write goes into the dead attempt.
- A complete share is taken as it is, failed libraries included, as a build on one host keeps
  them. To replace one, remove its directory (the share names it) and run that share again: of
  several complete attempts the merge takes the first by directory name that it can take.
- The merge names the shares that are missing or cannot be taken, with the reason, and creates
  nothing until every share is whole: build those again and merge again. It refuses an `<out_dir>`
  that exists. A merge is finished when its command printed the verdict line (`CHECKS PASSED`,
  `CHECKS FAILED` or `FAILED: N libraries in <out_dir> ...`) and exited. If it failed or was stopped
  before that and left an `<out_dir>`, remove it (make it writable first if it was frozen) and merge
  again, whatever it holds: a frozen job whose command did not end may lack the file-read audit of its session. A
  merge changes nothing in the shares.
- Only a directory `<out_dir>.shares/K-of-N/<16 hex digits>` with an `outcome.json` is an attempt
  of a share. A copy under another name, a link, or a directory without an outcome is not read; the
  merge says so. Do not copy or rename attempts: build the share again.
- The merge checks every file of every share against the share's outcome and against its own
  plan, and reads the file-read audit of each share's session itself. What it cannot know is whether a whole
  attempt was replaced by another consistent one: the `outcome sha256` each share printed is in
  the job's `shards` section (`outcome_sha256`) to compare.
- Each share runs discovery, and so does the merge, without a coverage cache: N shares pay for
  the probes N times, in parallel, and the merge once more. A prepared cache spares them that:
  the prepare command probes once, with the checkout and the toolchain of the hosts, and a share
  or the merge given `--coverage-cache <cache_dir> --read-only-cache` plans from it and probes
  nothing in its place. Where the cache has no entry for a host (another checkout, toolchain,
  scorer or device profile) the command says what is missing and makes nothing: prepare again.
  Keep `<cache_dir>` outside `<out_dir>`, `<out_dir>.shares` and the directory they stand in,
  outside the checkout (the package, the generator), and keep no temporary or working directory
  inside it: the command refuses each of these. Prepare without a compiler launcher, as the shares
  are built, and before any build writes into `<cache_dir>`, not beside one. The job's audits name
  the job's own paths, as those of a job built on one host do.
- `--mixed-cpus` on the merge takes shares built on another CPU model. The job records it; compare
  such a job with one built on a single CPU model before relying on it.
- The job is checked with steps 6 and 7 like any other, except for the trace review: `attest`
  refuses a job made from shares, since one trace cannot cover the processes that built them.
  The external audit, and so an acceptance check that passes with it (step 11), is not available for such a job
  yet, and it is not proven that a registered dataset was withheld from its build. The file-read audit of each share's own session is in its
  directory, and the job's `shards` section holds its sha256.

---

## Step 6. Check the files

Four records exist and are different things:

| File | Written by | Content |
|---|---|---|
| `<job dir>/job.json` (under `--work-dir`; also the default `out_dir`) | the server's job manager | job state, error and the driver result |
| `<out_dir>/zero-shot-job.json` | `driver.build_all` | scope, outcome, coverage, per-library rows, audit counts, the support table (`support_matrix`) |
| `<out_dir>/<type>/record_<layout>.json` | each worker | the synthesis record and selection check of one library |
| `build-result.json` | the client | the final `kintsugi_job` answer |

Then:

- Check coverage again offline: `python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --job <out_dir>/zero-shot-job.json --variants --output report.json`.
  Exit 1 is incomplete coverage, exit 2 no verdict.
- Review the external trace once the server has exited:
  `python3 -m kintsugi.advisor.zeroshot.attest TRACE --job <out_dir>`.
  It refuses a job whose session was not traced and a trace that does not show this job's server,
  job record and every worker, failed ones included; an unreadable line or unresolvable path is
  `inconclusive`. Relative paths are resolved from the directory the server started in, which the
  job records (`provenance.cwd`). It keeps a gzip copy of the trace in `<out_dir>/evaluation/`,
  which the acceptance check reviews again. The file-read audits of the workers
  are checked by the build (a bad one withdraws every library) and again by the freeze; the server
  audit `library-free-audit.json` closes with the session, and each job records its violation count.
  That audit and that count include the processes a discovery probed in.
- In the build's session, `kintsugi_strace_review` makes the same review of the trace as far as it
  is written then (a trace file under an evaluation root of the server). The review needs the
  job's server, its job record and its workers to their exit: it is refused until the trace
  holds them, and a line that is cut off makes it `inconclusive`. A clean review lets the
  `external_audit` check of `kintsugi_acceptance_check` pass in that session. The review above,
  after the server has exited, covers the whole trace and replaces that record.
- If the coverage check fails, the job is frozen with a verdict of checks failed, or the job is rebuilt.

---

## Step 7. Verify the freeze

The freeze ([design §3.11][d-3.11]) is the build's last step and needs no action: the sha256 of each published
logic file and of the list, the job record with the seed, the limits, the source commit and the scorer
hashes, a `FROZEN` marker, and read-only modes in place. `kintsugi_freeze_check` recomputes it in the
build's session; afterwards the command line does:

```
python3 -P -m kintsugi.advisor.zeroshot.freeze verify <out_dir>
```

It exits 0 when every hash matches and prints the verdict the freeze sealed. Nothing may run on a GPU
before this point, and no evaluation step accepts a job whose freeze does not verify.

---

## Step 8. Write the acceptance criteria before any GPU job

The acceptance criteria are the speedups the evaluation must reach, written down before anything
is measured: a `kintsugi.acceptance-criteria/1` document in a file of its own (`criteria.json`
below). The numbers here only show the form:

```json
{"schema": "kintsugi.acceptance-criteria/1",
 "criteria": {"min_speedup": 0.9, "min_geomean_speedup": 1.0, "max_slower_fraction": 0.25},
 "source": "<who set the criteria, and where that is recorded>"}
```

- The criteria are over the fresh evaluation sizes: `min_speedup` is the baseline time over the
  zero-shot time of the slowest case, `min_geomean_speedup` the geometric mean of that ratio, and
  `max_slower_fraction` the fraction of cases whose ratio is below 1. The document holds at least
  one.
- Step 9 attaches the criteria to the plan. They cannot be attached or changed once the plan is
  published, and the acceptance check evaluates each criterion on the recorded measurements.
- Anything else a reviewer asks for (a regression count over matched cases, clean CPU suites, an
  independent review) is a policy input for the reviewer: the check does not evaluate it.
- The output of a kernel is not a criterion: a configuration TensileLite accepts is taken as valid
  (step 11).

---

## Step 9. Draw the evaluation sizes and publish the plan

The commands run after the server has exited, in the environment of step 4. The last two refuse a
job whose freeze does not verify:

```
python3 -P -m kintsugi.advisor.zeroshot.evaluation methodology
python3 -P -m kintsugi.advisor.zeroshot.challenge <out_dir>
python3 -P -m kintsugi.advisor.zeroshot.evaluation plan <out_dir> \
    --bench-help bench-help.txt --acceptance-criteria criteria.json --dataset <dataset>
```

- `evaluation methodology` prints the methodology a plan will use and where each entry comes from.
  Without an option that is the default methodology ([design §7][d-7]). `--overrides` with a file changes
  single entries of it (such as `{"settings": {"icache_flush": {"value": true}}}`) and
  `--methodology` with a file replaces it; give `evaluation plan` the same option, and the plan
  records which one it used.
- `challenge` draws the set of evaluation sizes for this freeze once, writes it to `<out_dir>/evaluation/challenge/`,
  and prints the set's manifest. The seed is a hash of the architecture and of the digest of the frozen
  library list, and the fresh draws leave out every size a search of the job gave its scorer. It
  refuses a library whose synthesis sizes are not in the freeze and caps that would leave a library
  without a fresh case; run again, it checks the stored set and never redraws it.
- `evaluation plan` derives the timing cases from `coverage.covered` (conjugate layouts included)
  and the frozen kernels, with the commands of the methodology. The methodology maps each problem
  to the bench's type and transpose flags, and every template must bind what its step is about.
  Library paths in the commands are relative to the job directory: each side's command names that
  side's directory (the `library_dirs` setting), so override the two paths before planning if the
  defaults do not suit the run.
- `bench-help.txt` is the `--help` output of the bench that will run. With it, every flag of the
  methodology is checked against that bench. Without it the plan records `flags_validated: false`,
  and the acceptance check's `bench_flags` check stays unavailable.
- `criteria.json` holds the acceptance criteria of step 8.
- `--dataset` registers an external dataset as held out; leave it out when there is none. The file
  must have been under a deny path during synthesis (step 4). Registration records its sha256 and
  whether the session's read guard and every worker's refused it; none of its cases is planned or
  checked. A server cannot register it, because it never reads a path it is denied.
- **The plan is published once.** `<out_dir>/evaluation/plan.json` is never replaced and a second
  `plan` command is refused, so the methodology options, the help capture, the criteria and the
  dataset all go into this one command.
- The command prints `plan_sha256` and its value: the sha256 of the published plan. Save it outside
  the job directory: steps 10 and 11 need it, and it shows later that the plan was not replaced.
- The command prints a `diagnostic:` line for each reason the plan is only diagnostic. An
  incomplete freeze (step 7 prints its verdict) is one, and is planned only when `--acknowledge`
  gives the JSON list of the verdict's reasons, verbatim. A run-time condition the libraries
  admit and the methodology does not state is another. The default methodology states every
  condition of a stock library: it keeps the host alpha and the paddings at the product
  dashboard's values and the workspace at the bench's default. A library's base cases time
  those values, so the plan adds no case for them (without a batched base case nothing times
  a strided batch, and the plan's row says so); a base case that does not issue the
  library's base request is a `diagnostic:` line of its own, and the conditions are then
  named too. The README's "Evaluation methodology" section lists the values and how an
  override times another one. A job evaluated under a diagnostic plan cannot pass the acceptance check.

---

## Step 10. Run the plan on a GPU, outside Kintsugi

Kintsugi runs no GPU job. The plan lists what to run: `steps.timing` (one entry per case and side)
and `steps.library_load_proof`.

- Build the two sides from the same source. For the zero-shot side replace only the logic files
  of the frozen libraries, in every CU and chip-ID directory of the arch. Stage each side's built
  library at the directory the plan names for it.
- Run each entry's `options` as the plan gives them, from the job directory. Capture the UID of
  the kernel each case launched, on both sides (the plan's `uid_capture`), and collect what the
  plan's `library_load_proof.evidence` asks of each side to record the sha256 of the libraries
  that were loaded.
- Write the results as `.json` files in one directory, each holding an array of rows: at most 512
  files and 64 MiB in total are read, so batch the rows (one file per row exceeds the limit on a
  full plan). Every row carries the entry's `id`, the `freeze_digest` and the `plan_sha256`. A
  timing row adds the entry's `options` unchanged, `time_us` and `solution_uid`. The load-proof row
  adds `loaded_sha256`, the list of digests.
- The plan holds no correctness test, and no row carries a pass or fail verdict of a kernel.

---

## Step 11. Record the results and run the acceptance check

Both commands need the `plan_sha256` of step 9 and run on the CPU, in the environment of step 4
(the replay of the kernel selection ranks with the scorer of step 2):

```
python3 -P -m kintsugi.advisor.zeroshot.evaluation record <out_dir> <results dir> --plan-sha256 <plan_sha256>
python3 -P -m kintsugi.advisor.zeroshot.acceptance <out_dir> --plan-sha256 <plan_sha256> \
    --result-set-sha256 <result_set_sha256>
```

- `record` checks the rows against the plan (one result per planned step, the executed options,
  the launched UIDs, the library-load proof), replays the runtime's dispatch for every timed case,
  and stores the rows as a result set under `<out_dir>/evaluation/result-sets/`. It writes
  `evaluation/results.json` and prints `checks_passed`, or `checks_failed` with the reasons (exit
  0 only when every check passed). A later `record` adds a result set; the latest one is the one
  evaluated.
- `record` also prints the number of the result set it stored and its `result_set_sha256`: keep
  that digest with the `plan_sha256`. A row with a number out of range or a field of a wrong type
  is named as malformed and is not stored, and a results file that repeats a JSON field is refused.
- `kernel_match` in the results says whether every timed case launched the kernel that the CPU
  replay of the runtime's selection picks. Kintsugi has no CPU replay of the baseline library's
  dispatch yet. Until it has one, `baseline_kernel_match` is unavailable: `record` prints
  `checks_failed` with that reason, and the acceptance check lists `baseline_kernel_match` as
  unavailable, which is not a pass.
- `acceptance` is advisory and re-derives everything: the freeze, the verdict, the problem-type coverage check,
  the trace review of step 6, the plan, the results, the kernel match and the acceptance criteria.
  The two digests hold it to the plan that was published and the result set that was recorded. It
  prints each check as pass, fail or unavailable (exit 0 only when every check passes) and changes
  nothing.
- Neither command reads a pass or fail verdict of a kernel: a configuration TensileLite accepts is
  taken as valid, and a kernel that computes a wrong result is a TensileLite codegen or validation
  bug, to be fixed there.

---

## After editing TensileLite generator sources

Kintsugi's evidence fixtures and goldens are pinned to the generator fingerprint, so a change to a
TensileLite generator source (for example `Solution.py`) invalidates them. Regenerate them in the same change with the
space CLI (`python -m tensilelite.Kintsugi.space …`) and `KINTSUGI_UPDATE_GOLDENS=1`.

[d-1.1]: KINTSUGI_ZERO_SHOT.md#11-goal
[d-1.4]: KINTSUGI_ZERO_SHOT.md#14-what-built-does-and-does-not-mean
[d-3.11]: KINTSUGI_ZERO_SHOT.md#311-write-validate-publish-freeze
[d-3.12]: KINTSUGI_ZERO_SHOT.md#312-a-job-built-as-shares-sharespy
[d-3.5]: KINTSUGI_ZERO_SHOT.md#35-scoring-origami-roofline-and-runtime-dispatch
[d-7]: KINTSUGI_ZERO_SHOT.md#7-the-default-evaluation-methodology
