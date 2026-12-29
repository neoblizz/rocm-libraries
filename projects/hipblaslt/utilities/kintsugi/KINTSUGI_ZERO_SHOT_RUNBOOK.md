# Kintsugi zero-shot Origami libraries: runbook

The commands to build a zero-shot library for an architecture, review its isolation, and plan,
record and check its GPU evaluation. [KINTSUGI_ZERO_SHOT.md](KINTSUGI_ZERO_SHOT.md) explains what
each step does and why; [KINTSUGI_ZERO_SHOT_HISTORY.md](KINTSUGI_ZERO_SHOT_HISTORY.md) records the
earlier runs.

| Steps | What | Runs on |
|---|---|---|
| 0 to 2 | Prerequisites, per-architecture code, the scorer | CPU |
| 3 | Probe coverage | CPU, command line |
| 4, 5 | Start the server library-free under `strace`, build over stdio, stop the server | CPU, MCP |
| 6, 7 | Check the records, review the trace, verify the freeze | CPU, command line |
| 8, 9 | Write the promotion bar, draw the challenge set, publish the plan (once) | CPU, command line |
| 10 | Run the plan | GPU, outside Kintsugi |
| 11 | Record the results, check promotion | CPU, command line |

From step 6 on, the runbook uses the command-line form of each check, not the MCP tool of the same
name (`kintsugi_freeze_check`, `kintsugi_challenge_sizes`, `kintsugi_evaluation_plan`,
`kintsugi_record_evaluation`, `kintsugi_promotion_check`). Both call the same functions and write
the same files, but the tools serve only the session that built the job: the trace is complete
only once the server has exited, a job cannot be looked up after that, and a server never reads a
dataset under one of its deny paths.

Paths are relative to `projects/hipblaslt/utilities/kintsugi/` unless they say otherwise.
`<out_dir>` is the job's output directory (step 6).

An earlier, longer runbook that is not in this repository predates
some corrections here: it names a capability key the server never returns (`origami.zero_shot_native`)
and estimates the required libraries as "served types × 4", which ignores complex layouts. Use the
capability fields and `coverage.covered` below instead.

---

## Step 0. Prerequisites, pinned and recorded

- ROCm compiler and assembler for the target (`--offload-arch` must accept it).
- A rocisa build, a Python 3.11 or later (for `-P`) with NumPy, SciPy 1.9 or later (HiGHS for `milp`)
  and PyYAML (the `zeroshot` extra of `pyproject.toml`), and nanobind for the scorer.
- A Git checkout of the sources: the job records its commit, and without one the verdict is `incomplete`.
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
  With a nominal record, or none, there is **no runtime parity**: `runtime_profile.status` reads
  `nominal` or `unknown`, and the promotion check's `runtime_profile` gate passes only with a
  passing parity replay. Promotion needs that replay in any case (the `parity` gate); a `reported`
  profile only passes its own gate without it.
- If the handle's summation-order default changes for the arch, the record's `uniformSummationOrder`
  (a test holds the reference records to the handle's rule).
- Nothing per arch in the tests: the parity and profile tests walk the architectures the scorer names.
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
gap, inconclusive and error by fixing the scorer profile, widening the search or fixing TensileLite.
**Never exclude a type by hand.**

---

## Step 4. Start the server library-free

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
    python3 -P -m kintsugi.mcp --work-dir FRESH_DIR/work --library-free --wait 50
```

- Hide the device node with a `/dev/null` bind mount in a user and mount namespace: `/dev/dxg` on WSL,
  `/dev/kfd` and `/dev/dri` elsewhere. Workers set only `HIP_VISIBLE_DEVICES` by default.
- The trace needs the process events (`%process`: clone, fork, exec, exit) and must not be quieted
  (`-qq` drops the exit lines): `attest` uses them to tie each worker to the server. Write it with
  `-o`; `-y` prints descriptor paths, which resolve relative opens and expose links. The filter the
  earlier runs used (`-f -qq -e trace=%file`) cannot be attested.
- Evaluation data must be under a deny path here for its isolation to be provable later (step 9).
- `kintsugi/scripts/mcp-server.sh --trace TRACE --hide-device NODE --work-dir FRESH_DIR/work` is this
  command, from any directory: it sets the masks and `PYTHONPATH` (the rocisa build from
  `KINTSUGI_ROCISA`), starts the server library-free under that `strace`, and covers each NODE that
  exists. `KINTSUGI_SCORER` and `KINTSUGI_DENY_PATHS` stay the operator's.

---

## Step 5. Build over stdio, then stop the server

The exchange is newline-delimited JSON-RPC:

```jsonc
→ {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"client","version":"1"}}}
→ {"jsonrpc":"2.0","method":"notifications/initialized"}
→ {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"kintsugi_capabilities","arguments":{"arch":"ARCH"}}}
   check: library_free == true, modes.library.available == true,
          modes.library.zero_shot_native["ARCH"].available == true (its runtime_profile.status
          is "reported", "nominal" or "unknown"; promotion always needs a passing parity replay,
          and only "reported" passes the runtime-profile gate without one)
→ {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"kintsugi_parse_request","arguments":{"description":"<the request, with ARCH>"}}}
   check: ready == true, source == "zero-shot", data_types, coverage.passes, effective_request
→ {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"kintsugi_build_library","arguments":{"description":"<the same text>","wait_seconds":30},"_meta":{"progressToken":"build"}}}
   → {"job_id":"<JOB>","state":"running",...}
→ {"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"kintsugi_job","arguments":{"job_id":"<JOB>","wait_seconds":600}}}
   repeat while state is running; save the final reply as build-result.json
→ {"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"kintsugi_type_coverage","arguments":{"job_id":"<JOB>"}}}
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
  text block of the reply is `COMPLETE`, `INCOMPLETE: reasons` or `FAILED: reasons`; report it verbatim.
  A full-architecture claim still needs `scope.all_types=true` and `coverage.scope="architecture"`.
- `kintsugi/scripts/mcp_client.py` makes these calls (capabilities without `arch`, so for every
  architecture) and keeps the transcript and each answer in DIR, which must hold no earlier session:

  ```
  kintsugi/scripts/mcp_client.py --out DIR --request-file REQUEST.txt \
      --then kintsugi_type_coverage --then kintsugi_freeze_check \
      -- kintsugi/scripts/mcp-server.sh --trace DIR/trace --hide-device NODE --work-dir DIR/work
  ```

  Before it builds, it checks that the server offers each tool, that each planned call fits the schema
  the tool advertises (argument names, required arguments, number bounds), that
  `modes.library.available` is true, and that the parse is `ready` with mode `library`. The other
  checks above stay manual, on `capabilities.json` and `parsed-request.json`: `library_free`,
  `zero_shot_native` for the architecture and its `runtime_profile`, `source`, `data_types`,
  `coverage.passes` and `effective_request`. It stops at a question (`needs_input`, or a parse that is
  not `ready`), prints the verdict line and exits 0 only when the job state is `succeeded` and every
  `--then` tool answered. A `--then` tool gets this session's job ID, which its arguments cannot
  replace, and the JSON object after `=` (`@FILE` reads it from a file); a second call of the same
  tool is saved as `<tool>-2.json`.

---

## Steps 4 and 5 on several hosts

Steps 4 and 5 build on one host. The driver's command line builds the same libraries on any number of
hosts (Slurm allocations, machines reached with ssh) that mount `<out_dir>` at the same path
([design §3.12][d-3.12]). One process coordinates and builds; each further host runs a worker.

Every host needs the same checkout and Python environment, the CPU-only variables of step 4, and the
same value of every `KINTSUGI_*` variable except `KINTSUGI_CPU_BUDGET`, `KINTSUGI_WORKER_MEMORY_MB`,
`KINTSUGI_COVERAGE_CACHE`, `KINTSUGI_MX_WORKERS` and `KINTSUGI_CACHE_DIR`. A host that differs refuses to
work and prints what differs.

```sh
# The coordinator. Start it where <out_dir> is not reached through a symbolic link.
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --shards

# A worker per further host, started before or after the coordinator: with srun,
srun -N1 -n1 -c <cpus> python3 -m kintsugi.advisor.zeroshot.shards work --job <out_dir>
# in a batch script submitted with sbatch, or over ssh after setting the same environment there.
python3 -m kintsugi.advisor.zeroshot.shards work --job <out_dir>

# Or let the coordinator start and stop its workers: one per prefix.
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --shards \
    --shard-launch 'srun -N1 -n1 -c <cpus>' --shard-launch 'srun -N1 -n1 -c <cpus>'

# What runs where, from any host.
python3 -m kintsugi.advisor.zeroshot.shards status --job <out_dir>

# A coordinator that stopped before it wrote zero-shot-job.json: the same command and options again.
python3 -m kintsugi.advisor.zeroshot.driver --arch ARCH --out <out_dir> --shards --resume
```

- A worker uses the CPUs of its own allocation (`--cpus N` or `KINTSUGI_CPU_BUDGET` for fewer). It
  exits with 0 when the job closes, 2 when no plan appears (within an hour, or the job closes without
  one), 3 when it refuses to work, 4 when it lost its lease, was stopped or its own guard recorded a
  violation, and 5 when the coordinator's heartbeat went quiet: it then finished what it ran.
- A host that dies costs only the libraries it was building: they are offered to the other hosts after
  the lease (`--shard-lease SECONDS`, default 60), twice in all (`--shard-attempts N`; 1 gives the
  rule of one host: a dead worker fails the job).
- Each host takes its share of the libraries, by its slots among the slots of the hosts that are
  there, and lends its other slots to the libraries it runs. Start the workers before the coordinator
  publishes its plan: a worker that waits says so with its slots, and is counted from the first
  claim; one that comes later takes what is open. A library no host claimed for the grace (a quarter
  of the lease, 15 s at most) is taken by any host with a free slot, so the share of a host that
  died is built by the others. `--shard-first-come` on the coordinator switches the shares off:
  every host then takes as many libraries as it has slots for, and the first hosts hold them all.
- `--mixed-cpus` on the coordinator accepts workers of another CPU model. The job records it; compare
  such a job with one built on a single CPU model before relying on it.
- Resume a coordinator only after its process is gone (a resume is refused while its heartbeat still
  changes, which it does until the job record is written), and start its workers again once it runs:
  the workers of the stopped build left when its heartbeat went quiet or it closed the job.
- Stop a worker with SIGTERM (what `scancel` sends first): it takes nothing more, reports a library
  that had just finished, publishes the running ones dead at once, ends them and exits with 4, and
  the others take them. A worker that is killed outright is noticed
  after the lease, and `status` then shows it as lost.
- The layer handles faults (dead processes and hosts, stale views of the directory, interrupted
  writes), not an adversary running with the build's own uid, exactly as a build on one host.
- One coordinator at a time rests on time as well as on files: a resume takes a job only after the
  coordinator's heartbeat stood still for half the lease. A coordinator process that is stopped at
  one instruction for tens of seconds while an operator resumes the job can still take its pending
  step when it wakes; the freeze of that job then fails, and nothing two coordinators wrote is
  sealed. Resume a job only when its coordinator's process is gone.
- Over a slow link to the job directory the transport sets the pace: a host takes a library every few
  seconds, since every claim is a file written whole and flushed, and the coordinator reads each file
  of a library again for its sha256 before it enters the job. Keep the job directory on a filesystem
  close to the hosts.
- The job is checked with steps 6 and 7 like any other, except for the trace review: `attest` refuses a
  job built by several hosts, since one trace cannot cover them. External attestation, and so
  promotion through it (step 11), is not available for such a job yet. Each worker's own audit is in
  `<out_dir>/shards/hosts/`, and the job's `shards` section holds its sha256.

---

## Step 6. Check the files

Four records exist and are different things:

| File | Written by | Content |
|---|---|---|
| `<job dir>/job.json` (under `--work-dir`; also the default `out_dir`) | the server's job manager | job state, error and the driver result |
| `<out_dir>/zero-shot-job.json` | `driver.build_all` | scope, outcome, coverage, per-library rows, audit counts |
| `<out_dir>/<type>/record_<layout>.json` | each worker | the synthesis record and certificate of one library |
| `build-result.json` | the client | the final `kintsugi_job` answer |

Then:

- Re-gate offline: `python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --job <out_dir>/zero-shot-job.json --variants --output report.json`.
  Exit 1 is incomplete coverage, exit 2 no verdict.
- Review the external trace once the server has exited:
  `python3 -m kintsugi.advisor.zeroshot.attest TRACE --job <out_dir>`.
  It refuses a job whose session was not traced and a trace that does not show this job's server,
  job record and every worker, failed ones included; an unreadable line or unresolvable path is
  `inconclusive`. Relative paths are resolved from the directory the server started in, which the
  job records (`provenance.cwd`). It keeps a gzip copy of the trace in `<out_dir>/evaluation/`,
  which the promotion check reviews again. The worker audits
  are checked by the build (a bad one withdraws every library) and again by the freeze; the server
  audit `library-free-audit.json` closes with the session, and each job records its violation count.
  That audit and that count include the processes a discovery probed in.
- A failed gate is frozen with its incomplete verdict, or the job is rebuilt.

---

## Step 7. Verify the freeze

The freeze ([design §3.11][d-3.11]) is the build's last step and needs no action: the sha256 of each published
logic file and of the list, the job record with the seed, the targets, the source commit and the scorer
hashes, a `FROZEN` marker, and read-only modes in place. `kintsugi_freeze_check` recomputes it in the
build's session; afterwards the command line does:

```
python3 -P -m kintsugi.advisor.zeroshot.freeze verify <out_dir>
```

It exits 0 when every hash matches and prints the verdict the freeze sealed. Nothing may run on a GPU
before this point, and no evaluation step accepts a job whose freeze does not verify.

---

## Step 8. Write the promotion bar before any GPU job

The bar is a `kintsugi.promotion-bar/1` document in a file of its own (`bar.json` below). The numbers
here only show the form:

```json
{"schema": "kintsugi.promotion-bar/1",
 "criteria": {"min_speedup": 0.9, "min_geomean_speedup": 1.0, "max_slower_fraction": 0.25},
 "source": "<who set the bar, and where that is recorded>"}
```

- The criteria are over the fresh challenge cases: `min_speedup` is the baseline time over the
  zero-shot time of the slowest case, `min_geomean_speedup` the geometric mean of that ratio, and
  `max_slower_fraction` the fraction of cases whose ratio is below 1. A bar holds at least one.
- Step 9 attaches the bar to the plan. It cannot be attached or changed once the plan is published,
  and the promotion check evaluates each criterion on the recorded measurements.
- Anything else a reviewer asks for (a regression count over matched cases, clean CPU suites, an
  independent review) is a policy input for the reviewer: the check does not evaluate it.
- The output of a kernel is not a criterion: a configuration TensileLite accepts is taken as valid
  (step 11).

---

## Step 9. Draw the challenge set and publish the plan

The commands run after the server has exited, in the environment of step 4. The last two refuse a
job whose freeze does not verify:

```
python3 -P -m kintsugi.advisor.zeroshot.evaluation methodology
python3 -P -m kintsugi.advisor.zeroshot.challenge <out_dir>
python3 -P -m kintsugi.advisor.zeroshot.evaluation plan <out_dir> \
    --bench-help bench-help.txt --gates bar.json --dataset <dataset>
```

- `evaluation methodology` prints the methodology a plan will use and where each entry comes from.
  Without an option that is the default methodology ([design §7][d-7]). `--overrides` with a file changes
  single entries of it (such as `{"settings": {"icache_flush": {"value": true}}}`) and
  `--methodology` with a file replaces it; give `evaluation plan` the same option, and the plan
  records which one it used.
- `challenge` draws the challenge set of this freeze, once, into `<out_dir>/evaluation/challenge/`,
  and prints its manifest. The seed is a hash of the architecture and of the digest of the frozen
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
  and the promotion check's `flags` gate stays unavailable.
- `bar.json` is the promotion bar of step 8.
- `--dataset` registers an external dataset as held out; leave it out when there is none. The file
  must have been under a deny path during synthesis (step 4). Registration records its sha256 and
  whether the session guard and every worker guard refused it; none of its cases is planned or
  checked. A server cannot register it, because it never reads a path it is denied.
- **The plan is published once.** `<out_dir>/evaluation/plan.json` is never replaced and a second
  `plan` command is refused, so the methodology options, the help capture, the bar and the dataset
  all go into this one command.
- The command prints `plan_sha256` and its value. Save it outside the job directory: it is the
  receipt of what was pre-registered, and steps 10 and 11 need it.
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
  override times another one. Nothing in a diagnostic plan is promotable.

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

## Step 11. Record the results and check promotion

Both commands need the receipt of step 9 and run on the CPU, in the environment of step 4 (the parity
replay ranks with the scorer of step 2):

```
python3 -P -m kintsugi.advisor.zeroshot.evaluation record <out_dir> <results dir> --plan-sha256 <plan_sha256>
python3 -P -m kintsugi.advisor.zeroshot.promotion <out_dir> --plan-sha256 <plan_sha256> \
    --ingest-sha256 <ingest_sha256>
```

- `record` checks the rows against the plan (one result per planned step, the executed options,
  the launched UIDs, the library-load proof), replays the runtime's dispatch for every timed case,
  and stores the rows as an ingest under `<out_dir>/evaluation/ingests/`. It writes
  `evaluation/results.json` and prints `complete`, or `incomplete` with its reasons (exit 0 only
  when complete). A later `record` adds an ingest; the latest ingest is the one evaluated.
- `record` also prints the ingest it stored and its `ingest_sha256`: keep that digest with the
  plan's receipt. A row with a number out of range or a field of a wrong type is named as malformed
  and is not stored, and a results file that repeats a JSON field is refused.
- Kintsugi has no CPU replay of the baseline library's dispatch yet. Until it has one, the
  `baseline_parity` check is unavailable: `record` prints `incomplete` with that reason, and the
  promotion check lists the gate as unavailable, which is not a pass.
- `promotion` is advisory and re-derives everything: the freeze, the verdict, the coverage gate,
  the trace review of step 6, the plan, the results, the parity replay and the bar. The two digests
  hold it to the plan that was published and the ingest that was recorded. It prints each gate as
  pass, fail or unavailable (exit 0 only when eligible) and changes nothing.
- Neither command reads a pass or fail verdict of a kernel: a configuration TensileLite accepts is
  taken as valid, and a kernel that computes a wrong result is a TensileLite codegen or validation
  bug, to be fixed there.

---

## After editing TensileLite generator sources

Kintsugi's evidence fixtures and goldens are pinned to the generator fingerprint, so a change to a
TensileLite generator source (for example `Solution.py`) invalidates them. Regenerate them in the same change with the
space CLI (`python -m tensilelite.Kintsugi.space …`) and `KINTSUGI_UPDATE_GOLDENS=1`.

[d-1.1]: KINTSUGI_ZERO_SHOT.md#11-goal
[d-1.4]: KINTSUGI_ZERO_SHOT.md#14-what-accepted-does-and-does-not-mean
[d-3.11]: KINTSUGI_ZERO_SHOT.md#311-write-validate-publish-freeze
[d-3.12]: KINTSUGI_ZERO_SHOT.md#312-a-build-on-several-hosts-shardspy
[d-3.5]: KINTSUGI_ZERO_SHOT.md#35-scoring-origami-roofline-and-runtime-dispatch
[d-7]: KINTSUGI_ZERO_SHOT.md#7-the-default-evaluation-methodology
