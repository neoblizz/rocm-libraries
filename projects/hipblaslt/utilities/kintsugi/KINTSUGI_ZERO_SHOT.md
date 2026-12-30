# Kintsugi zero-shot Origami libraries: design and reference

This document describes how Kintsugi builds a hipBLASLt Origami (`LibraryType: Prediction`) GEMM library
for an architecture **zero-shot**, that is without GPU tuning: on the CPU only, from TensileLite's
generator and a performance model (Origami latency for MI kernels, the advisor's roofline for MAC
kernels), without reading any existing logic file or built library, from one plain-English MCP request. It covers the process, its mathematics, what is enforced where, and the MCP
tools. Two companion documents hold the rest:

- [KINTSUGI_ZERO_SHOT_RUNBOOK.md](KINTSUGI_ZERO_SHOT_RUNBOOK.md): the commands, in order, to build,
  check and evaluate a library for an architecture.
- [KINTSUGI_ZERO_SHOT_HISTORY.md](KINTSUGI_ZERO_SHOT_HISTORY.md): the original plan, the earlier runs
  and what their evaluations measured, review findings, test results, commits and records.

Conventions:

- **Paths** are relative to `projects/hipblaslt/utilities/kintsugi/` unless they say otherwise.
- **Markers:**
  - **[plan]** is what the original plan intended.
  - **[changed by `<commit>`]** is behaviour that differs from the first implementation;
    [history §6][h-6] lists the commits.
- **Runs.** The process was developed over eight builds of a gfx1201 library. The text calls
  them run 1 to run 8, in order, and [history §2.1][h-2.1] describes each. Where a run is given as the reason
  for a design choice, the history document has its measurements.
- **Owners.** The [README](README.md#serve-an-agent) owns the server's options, the environment
  variables, the list of MCP tools and the schema tables. This document owns how zero-shot synthesis
  works, what each tool takes and does on a server that reads no existing logic, and the required settings.

## Terms

The documents and the tools use these names. Each is defined again where it is first worked out.

| Term | Meaning |
|---|---|
| zero-shot build | A CPU-only library build without GPU tuning. TensileLite generates candidate kernels. Kintsugi uses Origami latency for MI kernels and the advisor's roofline model for MAC kernels. The build runs no GPU kernel and reads no existing logic file or built library |
| file-read audit | A record of the file accesses visible to the Python read guard, including the reads it refused. The server, driver CLI and workers keep these records. Native accesses and some descriptor-relative opens require separate trace review (§6) |
| problem type | A GEMM problem type as TensileLite defines it. A library is built per data types, written input->output/compute as in `f16->f16/f32` (the records' `type`), and per transposes of A and B, written `NN`, `NT`, `TN`, `TT`, with `C` for a conjugate transpose (the records' `layout`) |
| supported | A problem type and layout for which the applicable CPU probes in §3.1 pass. For an MX case, every CPU stage must pass, including scoring, loading and the artifact check. The recorded verdicts, and the words this document uses for them, are `served` (supported), `gap` (not buildable: a kernel assembles, but no library can be built from it), `inconclusive` (undetermined: no kernel assembled and nothing explains why), `excluded` (not supported: TensileLite refuses the problem type, or TensileLite or the target has no instruction for it) and `error` (check error: a tool failed) |
| MI kernel, MAC kernel | An MI kernel uses the architecture's matrix instructions. A MAC kernel uses vector multiply-accumulate instructions |
| searched parameters | The TensileLite solution parameters the search varies (a tuning YAML calls them fork parameters). The values one kernel has for them are its parameter set |
| starting kernels | The kernels the search starts from, enumerated from TensileLite's parameter registry |
| shortlist | The MAP-Elites archive, including focused elites, together with a best kernel for each training size whose maximum utility is positive. The library is selected from this set |
| throughput loss | At a size with positive best utility, 1 − (the predicted throughput of the kernel being evaluated / the highest predicted throughput of a shortlisted kernel at that size), using the same model for both. The verdict uses the dispatched kernel. MI selection uses the best selected member. Section 3.7 defines how missing kernels and scores are handled |
| limits | The throughput-loss limits are 0.05 for the maximum and 0.03 for the 95th percentile. Training and unseen sizes are checked overall and by regime. The final test must meet the same limits. The worst-case search flags servable sizes strictly above 0.05 (§3.10) |
| unseen sizes | A sample of sizes that is never used to select kernels. The limits are checked on it after every round |
| routing sizes | A sample of sizes on which the routing of a vector (MAC) library is chosen: whether it routes sizes to kernels by bands of arithmetic intensity, and by how many. It is never used to select kernels |
| worst-case search | A heuristic search for sizes with high dispatched throughput loss. If another round runs, it receives failing sizes from the search, including sizes above the limit, sizes no shortlisted kernel admits and sizes for which no admitted kernel has a finite model score |
| selection check | A per-library check based on model forecasts. The loop must stop on a passing round, covering training, unseen sizes and the worst-case search, and the final test must pass. Missing coverage or scores, unresolved launches, loader withdrawals and failures of the size-domain floor checks can also cause failure (§§3.3–3.4 and 3.10) |
| required settings | Settings supplied by the server or requested for a build. Required kernel parameters are pinned during synthesis. Required epilogue features are attached after selection (§6.1) |
| problem-type coverage check | Checks that the built libraries cover the required problem types, layouts, forms and MX cases in scope and that their files match the required problem types. A problem type in scope that is not buildable or undetermined, or whose probe ended in an error, also fails the check (§3.1) |
| build checks, verdict | The job record reports whether the build checks passed, a check failed after libraries were written, or the job failed. The checks cover the batch outcome, library loading and selection, search settings, scoped coverage, file-read audits, session read guard, required settings and build record. The final job verdict additionally requires the freeze to verify under the issued digest (§1.4) |
| build record | What built a job: the commit, the source and tool hashes and the settings (`provenance` in the job record) |
| freeze | The final build step records the SHA-256 digests of the build artifacts listed in §3.11, writes the digest of `freeze.json` to `FROZEN` and makes the sealed files and library directories read-only |
| evaluation sizes | The sizes used in GPU evaluation. Fresh cases are drawn after freeze verification and exclude every size scored during the build. Remaining sizes above the limit form a separate diagnostic sample |
| acceptance criteria | The speedups the evaluation must reach, registered with the plan before anything is measured |
| result set | The result rows of one `record` call. Every one is kept, and the latest is the one evaluated |
| kernel match | For every planned zero-shot timing case, the launched kernel's UID matches the UID selected by a CPU replay of the same request. The baseline kernel match is checked separately |
| acceptance check | An advisory check that re-derives the applicable build and evaluation checks listed in §8.2, including the kernel matches and acceptance criteria. Every applicable check must pass. An unavailable check prevents acceptance. Nothing is installed |

---

## 1. Goal, constraints and overview

### 1.1 Goal

One MCP request such as the following should produce a library for every GEMM problem type the
architecture serves. The library must answer **any** (M, N, K), including sizes nobody knew in advance.

> Build an Origami library for gfx1201 for every data type you support, focused on out-of-the-box
> performance for that architecture, built well enough that for any MNK, including an MNK not known in
> advance, it delivers excellent out-of-the-box peak performance as much as possible.

That sentence is the exact run 8 request. Besides wait times, it was the only input the client sent.

### 1.2 Constraints

| Constraint | Meaning | How it is enforced (§6 has the full table) |
|---|---|---|
| CPU only | No GPU before the libraries are frozen | Operator: device masks and the hidden device node (workers default only `HIP_VISIBLE_DEVICES`). The synthesis code never launches a kernel |
| No existing logic | No shipped logic, installed library, earlier run or benchmark data is read | PEP 578 audit hook in the server, the driver CLI and every worker (Python-level, not a sandbox); a job without an active file-read audit of the session fails its build checks. An external `strace` run by the operator is reviewed by `attest`, which accepts only a trace of that job (§6) |
| Origami-scored | MI kernels are ranked with the Origami latency the runtime uses to dispatch; MAC kernels use the advisor roofline | `rank_latency` / `rank_order` bindings on a device profile; a profile exists for every architecture Origami names given a device record, and is the runtime's own construction only where device properties are on record (§3.5) |
| No caller knobs | Kernel count, target, budget and sizes are not taken from the request | MCP returns `needs_input` for every stated target, duration, cap, size, efficiency reference, backend, CU count or hardware override, and for a batch count or problem class that no library of the build holds, as a field or in the prose (§8.2). Runs 6 to 8 predate this: there a percentage or duration in the prose was parsed and ignored |
| GPU evaluation after the build | GPU results never feed back into the run they measure | Automatic freeze, evaluation sizes seeded by the architecture and the digest of the frozen library list, a plan published once with a receipt, and results re-derived from stored result sets (§6). Runs 6 to 8 used a manual freeze; run 8 reused run 7's evaluation sizes ([history §3.1][h-3.1]) |

### 1.3 End-to-end flow

```
MCP request ─► kintsugi_parse_request ─► kintsugi_build_library (server started with --no-existing-logic)
                                               │
      driver.build_all(arch, out_dir, deny=[logic root], types=None for "every type")
        ├─ coverage.matrix(arch): every candidate (type, layout) → served/gap/inconclusive/excluded/error
        ├─ scope.json written before synthesis
        └─ ProcessPoolExecutor (spawn), one task per served (type, layout); each worker under LibraryFree
              synth.synthesize(arch, type, layout):
                Oracle (TensileLite derive + codegen) → epilogue probe → choose_mode (MI or MAC)
                → make_sizes (train / unseen / routing / final test) → seeds (starting kernels) → MAP-Elites → shortlist
                → choose (MI: Saturate → refine;  MAC: fallback greedy → optional AI bands)
                → rounds 0..extra_rounds: dispatched throughput loss (unseen, train) → worst_case_search → verdict
                                           → stop, or feed the failing sizes back → focused MAP-Elites → choose
                → bounds (online bound, MILP minimum cover) → write logic
                → validate staged copy + `tensilelite logic --check-all` → publish
        ├─ worker file-read audits: any missing or unclean one → every library moved to withdrawn-audit/
        ├─ coverage.report (problem-type coverage check) → outcome built | partial | failed
        ├─ provenance + file_read_audit.session → verdict checks_passed | checks_failed | failed
        └─ zero-shot-job.json (schema 4, with the effective request)
             → freeze: each file reconciled with its worker's record, audit and validated bytes,
               then libraries.sha256, freeze.json, FROZEN, read-only
                                               │  job state = verdict, and the freeze verifies
                                               │  under the issued digest (succeeded only if every check passed)
      kintsugi_freeze_check → kintsugi_evaluation_sizes (seeded by the freeze)
        → kintsugi_evaluation_plan (the default methodology, overrides of it or a replacement;
                                    returns plan_sha256, the receipt)
      [outside the MCP] GPU build → timing from the plan (UID capture, load proof); strace review (attest)
        → kintsugi_record_evaluation (rows stored as a result set; kernel match by a CPU replay)
        → kintsugi_acceptance_check (advisory; everything re-derived)
```

### 1.4 What "built" does and does not mean

Seven separate decisions are easy to conflate:

| Decision | What the code does | Where |
|---|---|---|
| Loader and build check | Loads a staged copy with TensileLite's loader (no sample sizes) and runs `tensilelite logic --check-all`. A failed build check rejects the file | `synth.synthesize` (`advisor.library.validate`, `oracle.logic_check`) |
| Publication | Publishes when the loader status is `accepted` **or** `unchecked` (loader unavailable) after the build check. Only `accepted` gives a library row with outcome `built`; `unchecked` gives `written_not_loaded` | `synth.synthesize` (`advisor.library.publish`, the record's `outcome`) |
| Selection check | Controls **stopping** and records reasons. A resource cutoff, no-progress or stalled stop still publishes the library | `select.certificate_verdict`, `select.final_verdict`, `synth.synthesize` (the record's `selection_check`) |
| Worker file-read audit | A missing or unclean file-read audit for any worker withdraws every library. The server audit and the external strace are reviewed separately | `driver.build_all` (`withdrawn-audit/`) |
| Batch outcome | `built` needs every row `built` **and** a passing scoped problem-type coverage check. Otherwise `partial` if any file was written, else `failed` | `driver.build_all` (the result's `outcome`) |
| MCP job state | **Changed since the checks moved into code:** the job runner recomputes `driver.final_verdict` (the verdict, plus a freeze that verifies under the digest the build issued) and sets `succeeded` only for `checks_passed`; otherwise `checks_failed` (libraries were written and a build check did not pass) or `failed`. The tool result's first text block is `CHECKS PASSED`, `CHECKS FAILED: reasons` or `FAILED: reasons` | `advisor/jobs.py`, `driver.verdict`, `driver.final_verdict`, `mcp/server.py` |
| Acceptance check | **Changed since the checks moved into code:** `kintsugi_acceptance_check` re-derives every check and reports each as pass, fail or unavailable; advisory, it changes nothing | `acceptance.py` |

Run 8 (built at `06aed4a`) produced **36 built libraries and 4,532 kernels with zero passing
selection checks**. Checked again at `0600323`, the same job has `architecture_complete=true` but `passes=false`,
with **36 of 138** required (type, layout) pairs covered.
The later coverage check does not change the historical job record.

Before the checks moved into code a client had to read `result.outcome`, `result.scope`,
`result.coverage`, the file-read audits of the workers and each library's `selection_check`, not the job state alone. Now
`result.verdict` combines them. It is `checks_passed` only if the outcome is `built`; every library is
loader-accepted with a passing selection check and ran with the job's recorded search settings; the coverage check
passes; every worker has a clean file-read audit; the session ran under an active read guard that recorded no violation;
every required setting is met; and the build record (provenance) holds its values (commit, hashes, the fixed limits, the
search settings). The job state follows it, and additionally needs the freeze to verify. A
full-architecture claim still needs `scope.all_types=true` and `coverage.scope="architecture"`.

---

## 2. Components

| Module (`advisor/zeroshot/`) | Role |
|---|---|
| `coverage.py` | Enumerates candidate problem types and layouts, gives verdicts, form probes, job loading, the coverage check and a CLI |
| `axes.py` | Classifies every ProblemType key with evidence; value domains, API reach, request forms and their labels; the header check of the coverage check |
| `oracle.py` | TensileLite as the legality oracle: parameter set → derived `Solution` → in-process codegen (and assembly in coverage probes). Also problem types, logic writing, `DeviceNames`, and `logic_check` (the build's own check) |
| `genes.py` | The role of every catalog parameter (searched parameter, pinned, excluded), the search space of a target (domains, moves, starting kernels, probe, record), the blind rule and the pin audit; a CLI |
| `helpers.py` | Optional helper processes of one library (`HelperPool`): they derive and assemble candidates and score beside the library's process, each under the library's guard rules with an audit of its own |
| `score_helpers.py` | Scoring on those helpers: `Synthesis._utility` in blocks of whole kernels for large requests, and the trial sets of a MAC fallback selection step side by side |
| `synth.py` | One (arch, type, layout) synthesis: epilogue probe, mode, search space, sizes, starting kernels, MAP-Elites, shortlist, selection, round loop, write |
| `scoring.py` | Origami latency (`RuntimeScorer`), the selection filter (`admits`), the runtime's pick (`picks`), `loader_record`, `probe_native` |
| `shapes.py` | Log-space Sobol and Halton samples, boundary strata, regime labels, dedupe and exclusion |
| `floor.py` | The floor of a library: the least its kernels assert of a size (narrowest reads, shallowest loop, smallest macro tiles, buffer loads and stores), asked of the generator; the sizes every floor kernel refuses leave the size domain (§3.4) |
| `launch.py` | The host's launch-grid task predicate in the dispatch replay, under the handle's summation-order policy |
| `select.py` | `saturate`, `refine`, `minimum_cover`, `online_bound`/`certificate`, `stats`, `meets`, `certificate_verdict` |
| `mx.py` | MX block scaling and 4-/6-bit inputs: the catalog of cases, one verdict per stage, the kernel rules, the plan a library is built from, the MX artifact check and a CLI (§3.1) |
| `driver.py` | Supported types, the process pool, a read guard per worker, withdrawal on a failed file-read audit, the problem-type coverage check, the job record |
| `budget.py` | The CPU slots builds share: detection, start order, thread limits, build-check turns, the helper processes lent to running libraries and the spare slots they compute on |
| `guard.py` | `LibraryFree` PEP 578 audit hook; `audit_trace` for an external strace log |
| `always_on.py` | Required settings: parsing, required kernel parameters, attachment of required epilogue features after selection, and the survey of shipped epilogue patterns (§6.1) |
| `provenance.py` | What built a job: commit, source, scorer and toolchain hashes, the fixed limits and the search settings |
| `freeze.py` | Reconciles each published file with its worker's record and audit, seals the job (`libraries.sha256`, `freeze.json`, `FROZEN`) and verifies a freeze |
| `attest.py` | The session record of a job, and the review of an external `strace` log bound to the job's freeze |
| `identity.py` | Whether two frozen jobs are the same build: the canonical view of a job (each Solution UID by its order of first appearance, only the listed run-dependent keys normalized), its digest, the comparison, the sessions' guard policies reported apart, and a CLI (§3.4) |
| `challenge.py` | The evaluation sizes drawn from the freeze |
| `evaluation.py` | The evaluation plan from a methodology, the stored result sets, their review and the CPU replay of the dispatch |
| `acceptance.py` | The advisory acceptance check |
| `names.py` | Reads a record that was written with earlier names under today's: one rule per renamed key or value, by kind of document (job record, library record, freeze, audit, evaluation documents) |
| `conditions.py` | The run-time conditions a frozen library is exercised under (beta, bias, activation, strides, batch layout, alpha source, scaling, workspace) and their timing cases in an evaluation plan |
| `stages.py` | The stage records (`kintsugi.stages/1`): per stage of a library and of the job, wall and CPU time, peak memory, processes started and worker count (§3.11) |
| `methodology.py` | The evaluation methodology a plan uses: the shipped default (`default_methodology.json`), the overrides and replacements merged into it, and the checks of its commands against the bench (§7) |
| `records.py` | What an evaluation keeps under `evaluation/`: the plan's receipt, the chained result sets and the lock its calls take turns with |
| `discovery.py` | One enumeration of an architecture's types shared by the callers that ask for it at the same time, with what it cost (§3.1) |
| `shares.py` | A job built as N independent shares, on any hosts, and their merge: the plan and its digest, a share's own directory and outcome, the host fingerprint, the checks of the merge (§3.12) |
| `support.py` | The support table of a job (`support_matrix` in its record): per data type and transpose, whether a library was built and whether its selection check passed, or it failed, was not requested or is not supported, with kernel counts and the MX cases; its text is the end summary of the client and of the driver's command line, and a CLI prints it for a job on disk |

Other components:

- `advisor/models.py`: roofline (`Roofline.latency`, with a `vector_rate=` argument) and the hardware tables.
- `mcp/server.py` and `mcp/tools.py`: the MCP server.
- `shared/origami/edit_delta/bindings.cpp`: the native `_origami_edit_delta` module beside the
  `origami-score` executable. It exports `architectures`, `reference_devices`, `profile`,
  `runtime_profile_source`, `instructions`, `rank_latency` (whose result carries an `mi_known`
  field), `rank_order`, `rank_picks`, `selection_refusals`, `data_types`, `rank_inputs` and
  `RANK_PARITY = 5`; `make_hardware` and `make_runtime_config` are internal
  C++ helpers. `shared/origami/edit_delta/devices.json` holds the reference device records.
- `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py`: the MAC rule that
  rejects a `ThreadTile` that is not a multiple of its `VectorWidth` ([history §2.2][h-2.2], C5).

---

## 3. Synthesis stages, in order

### 3.1 Architecture problem-type enumeration and the problem-type coverage check (`coverage.py`)

**Why it exists.** Run 8 never enumerated problem types:

- It iterated over 13 hand-written input labels (`FIRST_PRINCIPLES_TYPES`), each pinned to one output.
  Floats kept their type, int8 wrote int32, and every 8-bit float wrote bf8.
- It built the 9 that probed legal.
- So f8→bf16 and the other legal gfx1201 types were never built.
- The product-set evaluation then had no zero-shot f8→bf16 library ([history §3.3][h-3.3]).

Two fail-open defects were also found in the old probe:

- **Every exception counted as a refusal.** Any exception counted as "TensileLite refused the type". A
  missing rocisa build or a stale scorer silently made every type "not supported".
- **Legality stopped at codegen.** gfx1201 "accepted" FNUZ fp8 and fp4 WMMA kernels, and gfx942 OCP
  fp8, because fp8 mnemonics are encoding-agnostic.

**Candidates.** `candidates()` takes every `(MacA, MacB, Dest, Compute)` tuple in TensileLite's
`Problem._validGEMMTypes`, plus fp32 with `F32XdlMathOp=x` (TF32 math): 131 + 1 = 132, none listed by
hand.

- `HighPrecisionAccumulate` is set when the tuple is in `_HPATypes` or compute ≠ input.
- Mixed inputs use `DataType=A, DataTypeB=B`.
- Labels look like `A[xB]->D/compute`. For example, `f8`/`b8` are OCP e4m3/e5m2, `f8n`/`b8n` are FNUZ,
  and `f32c` is complex.

**Layouts.** NN, NT, TN and TT. Complex types add NC, CN, TC, CT and CC, where C means transposed plus
`ComplexConjugateA/B`.

**Verdicts per (type, layout).** The checks run in order:

1. **hipBLASLt API rule** (`API_UNREACHABLE_*`). `4xi8` storage has no `hipDataType`, and compute fp16 is
   computed in fp32.
   - The rule mirrors `rocblaslt/src/include/tensile_type_map.hpp`.
   - The rule is hard-coded and a test parses that header to keep it in sync; the run-time code does not
     read it. (The guard has no specific ban on that header.)
2. **fp8 encoding.** The ROCm compiler preprocesses `<hip/hip_fp8.h>` for `--offload-arch`, and the probe
   reads `HIP_FP8_TYPE_OCP/FNUZ`. gfx1201 and gfx950 are OCP; gfx942 is FNUZ.
3. **Instruction family.** fp6, bf6 and fp4 need asmCaps `HasMFMA_f8f6f4` or `HasWMMA_f8f6f4`.
4. **TensileLite `ProblemType` refusal** (`oracle.ProblemRefused`): not supported (`excluded`), with TensileLite's words.
5. **Legal-kernel search.** For each matrix instruction TensileLite lists for the types (`mi_shapes`), the
   search tries a 6-point grid: wave tile 1/2/4 × DepthU `max(32, K)` or twice that, wave group 2×2,
   PGR 2. Legal points are **assembled**. f32, f64 and complex also try up to 96 MAC starting kernels.
6. **If a kernel assembles:**
   - supported (`served`) if `choose_mode` finds an instruction Origami models (Origami-scoreable);
   - supported (`served`) if a MAC kernel assembles (MAC, not Origami-scoreable);
   - otherwise not buildable (`gap`).
7. **If nothing assembles:** each refusal is classed as `tensilelite` (its MI table refuses), `isa` (the
   assembler rejects the instruction) or `inconclusive`.
   - An instruction whose refusal is `inconclusive` is re-tested by assembling TensileLite's **bare mnemonic**. "too few
     operands" means the ISA has it; "invalid instruction" means it does not.
   - The type is not supported (`excluded`) only if **every** refusal is a capability fact. Otherwise it is
     undetermined (`inconclusive`).
8. **Tool failures are never verdicts.**
   - `Oracle.assembles` raises `ToolError` when the assembler fails without a clang diagnostic. The probe
     reports a check error (`error`).
   - `preflight` first derives **and assembles** an fp32 MAC kernel. A broken assembler stops the run with
     `CoverageError` (CLI exit 2). Before this, a `/bin/false` launcher produced "132 excluded … PASS".

**Per-layout cost trade.**

- NN is probed in full.
- A layout-independent exclusion is copied to every layout.
- For a type supported in NN, each other layout re-derives and assembles NN's kind of kernel
  (`_same_kernel`). It falls back to a full probe only if that fails.
- A type's row carries the details of **one layout** (`ranked_by_origami`, `kernel_family`): those of the first
  supported layout Origami scores, else of the first supported layout, else NN's (NN is the first layout), so
  the form probes of every layout start from a matrix instruction whenever a supported layout uses one; the
  expanded grid search of a form still takes that one instruction, whatever the other layouts use. The
  request preview lists a type as `not_ranked_by_origami` when any supported layout of it is not
  Origami-scoreable.
- A full `Synthesis` per layout pushed gfx1201 past 20 minutes. The matrix now takes about 8 min of CPU on
  gfx1201 and about 2.5 min on gfx942. It is kept per process, and on disk with `--coverage-cache`.
- Callers that ask for the same architecture at the same time share one enumeration (`discovery.once`):
  the first computes and the others wait. A `CoverageError` answers every waiting caller; after any
  other failure, such as a cancelled job, a waiting caller enumerates for itself.
- With a worker count (`matrix(arch, progress, workers)`, `--workers N`) the probes run in that many
  spawned processes (`discovery.Probes`), each probe whole in one process. A type's other layouts start
  as soon as its NN verdict is in. Each process gets the preflight's scorer answer and runs under a
  guard with the session's rules; what its guard checked is counted in the session's audit
  (`child_processes`), and a refused read or a dead process fails the enumeration. Rows are placed by
  table and layout position, so the matrix, the variants and their cache records are the same for any
  count. The default of `matrix` is 1: every probe in the calling process; what a build probes with is
  in §3.11 (Probes). The count may be a function that returns a context manager yielding it
  (`discovery.held`), which is how a CPU budget lends its slots: it is called only when probes have to
  run, so a memoized or cached matrix claims nothing.
- Failures leave nothing behind, whatever the count. A probe turns a read the read guard
  refuses into a verdict, so an enumeration during which the guard refused a read ends in
  `CoverageError` and is neither kept nor cached. A probe process journals each refusal as it happens:
  it reaches the session's audit even if the process dies or is stopped, and the audit lists every
  process that started with whether its report is complete. An error or a cancelled job kills each
  probe process with everything it had started (its process group); the wait for a probe reports
  every 30 s, which is where a cancelled job stops. One thing can stay behind: if the pool's own
  close fails while a probe process may still write its journal, the journals are kept in their
  temporary directory instead of being read and removed, every process's report is marked
  incomplete, and the session's audit holds a failure that names the directory.
- **A prepared cache.** The cache directory holds the matrix, the form rows and, per type, the MX cases,
  each under the key of the architecture, the toolchain, the generator, the Kintsugi sources, the scorer
  module and its device profile with the operand memory setting: an entry of another key is a miss. The
  record of a type's MX cases also carries the digest of its rows as they were probed (a tuple is no list
  there): it is written only if it reads back to that digest, and is a miss otherwise. The driver takes
  the directory as `--coverage-cache DIR` (default `KINTSUGI_COVERAGE_CACHE`) for the length of the
  command, and
  `python3 -m kintsugi.advisor.zeroshot.driver --arch A --coverage-cache DIR --prepare [--workers N]`
  fills it and builds nothing (`coverage.prepare`). The step starts from nothing the
  process kept of the architecture (its rows, what the toolchain answered, the digests of the sources)
  and runs once in a process, so that what it publishes is what one process probed under one key. It
  probes what the directory does not hold as a prepare step publishes it, under a guard with the rules of
  a build's session, and no thread of the process writes the cache while it probes: the step holds each
  record in memory, taken at the point where a build would have stored the rows or where they were read.
  The cache settings are held meanwhile: a call that would change them is refused. The step holds one
  record of the matrix, as it probed it or read it: the forms are probed from its own copy of that
  record, and their record names that matrix by its mark. It publishes the records once the probes have
  ended, the cache settings, the key (computed again from the files) and the form owners are those the
  probes started under, the rows the process holds are still the ones of the step's records, and the
  guard has refused no read; it reads nothing between the key's computation and the first write. Each
  entry is written whole, with a mark (`prepared`, the digest of its rows in the order they were probed),
  the form rows only with their matrix. It removes nothing. It then reads each entry back as a reader
  takes it and exits 0 only if every entry is there and equal to what was probed. Rows with a tool
  failure are not published: a matrix with one, the form rows probed from it (they are probed in the
  layouts it serves), form rows whose own probe the toolchain failed or whose probe process died, and a
  type's MX cases with one; they are looked for in the step's own records. An entry that a build stored
  has no mark: the step probes it again and replaces it. A build's store never takes the place of an
  entry that a prepare step published. After a refused read nothing is published and what the process
  holds of the probes is forgotten. The MX cases are probed in no more processes than a build starts for
  them. Run it with the toolchain and the sources of the builds, and without a compiler launcher
  (`Tensile_ASM_COMPILER_LAUNCHER`, `Tensile_CXX_COMPILER_LAUNCHER`): the key does not hold one, and the
  step refuses to run with one set, as a share does. Its limits: another thread of the process that asks
  for rows while a step runs is answered as outside a step, from what the process holds or by probing for
  itself, and writes nothing meanwhile; the step publishes only its own records. A prepare step and a
  build of another process that writes the same directory at the same time are not serialised: prepare
  first, then build.
- **A cache that is only read.** With `--read-only-cache`
  (`coverage.set_cache_dir(path, read_only=True)`) a build plans from a prepared cache or stops. It
  takes an entry only with the prepare
  step's mark and with its rows in the order they were probed, the form rows only beside the matrix their
  record names and only if they hold a verdict for every form the probe asks of that matrix, reads it
  from a regular file without waiting, creates or replaces nothing in the directory, not even the
  directory, and probes nothing in its place. What it holds in memory it holds under the directory,
  resolved when it was set, and the key it read it with, computed once per request: rows the process
  probed itself, or read under other settings, are not used. These checks are made where an entry is
  read. Rows are handed out as the objects the process holds, as everywhere in `coverage`: a caller that
  changes them changes what later callers of that process get. Where the cache has no entry for its
  toolchain and sources, the driver names what is missing (the matrix, the form rows, the MX cases of a
  type) before it makes anything, and an entry that is refused when it is read stops the build there
  (`CoverageError`). So the builds of one job, on any hosts, plan from the same rows, those one prepare
  step probed, or none of them plans: the job is the same as a probing build's
  (`tests/test_prepared_cache.py`). What a build derives beside these three it still derives itself: the
  kernel plan of a base library with a 4- or 6-bit input. The cache and the job must not lie inside one
  another, and the cache must lie apart from the job's parent directory: what stands beside a job is an
  earlier job to the build's guard, so every read of it would be refused. No cache lies inside what its
  key is computed from (the package, the generator, the rocisa module): its entries would change the key.
  No directory that `tempfile` may use (the process's own choice, `TMPDIR`, `TEMP`, `TMP`, `/tmp`,
  `/var/tmp`, `/usr/tmp`, the working directory) may lie inside a cache that is only read, and no command
  writes inside a cache that its process has set to be read only. No cache lies inside the shares of a
  job (`JOB.shares`), whether the job is built as shares or not. The driver refuses each of these before
  it makes anything, and `build_all`, a `Share` and a `Merge` refuse a job that lies inside, or holds, a
  cache the process only reads. A command that names no cache in a process that has set one to be read
  only holds that cache to the rules of `--read-only-cache`. A command that only reads its cache holds
  that setting until it ends. A build that gives none of these options, in a process that has set no such
  cache, uses the environment's cache as before: it probes what the cache lacks and keeps it. A share and
  a merge of a job built as shares (§3.12) are such builds when they are given `--read-only-cache`, and
  use no cache at all otherwise.
- A build probes the forms before it synthesizes any library, so a failure there leaves no library
  without a job record. A type's forms run in probe processes of their own, one per layout (a
  layout of more than 150 probes in several; a type of at most 16 probes, and any type where one
  process runs at a time, in one), each a probe process like the matrix's (the rules of the
  session's read guard, journalled refusals, stopped with what it started). If one of a type's
  processes dies, the type's forms run again in one process, which is still isolated down to the
  form that killed it. A cancelled job stops the forms at the next report.

**Every other ProblemType key** (`axes.py`). The typed-GEMM table fixes only the types. Each of the 68
keys of TensileLite's `Problem._defaultProblemType`, and each of the 5 further config keys `ProblemType`
reads, is classified in one table, `axes.AXES`:

| Kind | Keys | Meaning |
|---|---:|---|
| `enumerated` | 32 | Its values are generated, probed and checked: the types, the layout, and every key behind a request class below |
| `fixed` | 31 | One value, with the reason it cannot vary: TensileLite overwrites it (`IndexAssignmentsA`) or derives it from another key (`BiasDataTypeList`), hipBLASLt always passes that value (`Batched`, `StridedBatched`, unit first-index strides), or the other value serves a subset of the same requests (`UseBeta`, `SupportUserArgs`) |
| `excluded` | 4 | Never requested: `Sparse`, `MetadataLayout`, `UseGateResidual`, `GateResidualDataTypeList` (no hipBLASLt entry point sets them) |
| `delegated` | 6 | The MX block keys, owned by the MX stage report, which registers as their owner (`axes.register_owner("mx", …)`): its cases get staged verdicts and their own libraries (below) instead of generic forms; a label that names one is checked key by key like any other |

- Every reason names its **evidence**: a source file and a text that must, or must not, be in it (a
  predicate in `ContractionProblemPredicates.hpp`, a setter in `tensile_host.cpp`, a line of
  `Problem.py`). A test reads each file and fails on a reason without evidence, on evidence that no
  longer holds, and on an exclusion that does not rest on the absence of a request.
- A key TensileLite adds or drops raises `axes.Unclassified` wherever the table is used: the coverage check then
  fails closed and a test fails.
- **Value domains** come from the generator (`_validGEMMTypes`, `VALID_SCALE_ALPHA_VEC_MODES`,
  `FUSED_A2A_MODES`, `_INT4_ENCODING_CHAR`, the key's own type) and from what the API can request
  (`axes.requests`). The API tables are copies; `tests/test_axes.py` parses `tensile_type_map.hpp`,
  `tensile_host.cpp`, `utility.hpp`, `rocblaslt-types.h` and `rocblaslt_mat_utils.hpp` and compares
  them.
- **Match rule.** Each enumerated key records how the runtime matches a request to a library: `equal`
  (grouped GEMM, swizzled inputs, `OutputAmaxD`, aux, gradient, the types), `superset` (a scaled
  library also admits an unscaled request; bias, activation) or `bitmask` (the alpha vector).

**Forms** (`axes.forms`, `variants`). A form is a set of non-base fields a request carries on top of a
type. Its label names the fields: `f16->f16/f32+OutputAmaxD`, `f8->bf16/f32+DataTypeA=f16+DataTypeB=f16`.
The label grammar accepts any enumerated key, so any combination can be named, probed and checked.

| Class | Forms listed per (type, layout) | Kernel needs | API filter |
|---|---|---|---|
| `scale` | `UseScaleAB` Scalar or Vector, with or without `UseScaleCD`; `UseScaleCD` alone | – | – |
| `epilogue` | `UseBias=1`, `Activation`, `UseScaleAlphaVec=1`, `UseScaleAlphaVec=5` (device-scalar alpha), each alone | – | – |
| `conversion` | Every storage pair the API maps to the type's MAC types: one operand, and both | – | `roc2TensileComputeInputTypeA/B`: the default rule or a fast compute mode (`axes.api_storage`). The TF32 and int8 compute modes take one storage type (`validateMatmulArgs`), so those types have no converted form |
| `int4` | A stored as int4 (W4A16) with every group size, with and without zero points, in both encodings | – | A is dequantized to B's type, which must be fp16 or bf16 (`validateW4A16Args`) |
| `swizzle` | `SwizzleTensorA`, `SwizzleTensorB`, both | `DirectToVgprA/B`, or `TDMInst` where the assembler has WMMA v3 (`axes.pin_sets`) | A only transposed, B only not (`validateMatmulSwizzleArgs`) |
| `amax` | `OutputAmaxD` | `GlobalSplitU=1`, no Stream-K | – |
| `grouped` | `GroupedGemm` | – | – |
| `aux` | `UseE` (with the activation it needs), and each aux output type | – | – |
| `gradient` | `UseE+Gradient` (also in each aux type), `Gradient+BiasSrc=A`, `Gradient+BiasSrc=B`: the classes of hipBLASLt's epilogues | – | `Gradient` alone is listed and unreachable: no epilogue requests a bias gradient of D without E |
| `peer` | `OutputPeerD` | `GlobalSplitU=1`, no Stream-K | – |
| `a2a` | `FusedA2A` GemmA2A, A2AGemm | `GlobalSplitU=1`, no Stream-K | – |
| `mx` | The forms the MX stage report registers. Until it does, each MX type gets one evidence row (`MXBlockA/B = 32` in TN, TensileLite's subtile MX kernel) without a label, so no job can name or build it | – | – |

- The forms are **generated from the classification**: every value a request can carry of every
  enumerated key outside the base type, alone, plus the fields one request sets together (both
  scales, both swizzled operands, an epilogue's fields with each aux type, both operands' storage).
  A key classified later gets its forms without further code. Other combinations are not listed;
  the report says so (`variants.combinations`).
- A form is probed in **every supported layout** of its type, first with the type's own matrix
  instruction, then with the others TensileLite lists. If TensileLite rejects that one kernel per
  instruction for its parameters (a tile size the form needs), the type's own instruction is tried
  with a grid of tiles and depths.
- **Every storage pair has its own verdict**, whatever its halves get. A storage type in an 8-bit
  encoding the target does not compute is `refused` with that reason. The pairs the API's argument
  checks refuse are one `DataTypeA=*+DataTypeB=*` evidence row with the rule and the count.
- Verdict per (type, form, layout), each with **its own reason**: `scoped` (a kernel assembles),
  `refused` (TensileLite refuses the problem type or ends the generation in its own words, or the
  target does not compute a storage encoding), `unreachable` (the API cannot request it there, with
  the rule) or `unresolved` (no kernel assembled in the probe's search and nothing refused the
  form; the first reason is kept). Where one of a form's alternative parameter sets assembled, the
  row records it per layout (`pins`).
- `variants(arch, rows, workers)` lists the forms in the calling process and probes them in
  processes of their own, `workers` at a time, under a read guard, so a registered owner's
  forms are probed in every mode. A type is probed in pieces, one process each: one layout, or an
  even part of a layout of more than 150 probes; a type of at most 16 probes whole, and with one
  worker every type whole. Every type's next piece starts before any type's one after, so the
  enumeration does not wait for the type with the most to probe. If a piece's process dies, the
  type is probed again whole, where a form whose probe kills TensileLite's generator is isolated
  and `unresolved` alone. The rows are those of one process per type for any count. They are
  cached like the matrix, keyed also by the registered owners.

**MX block scaling and 4-/6-bit inputs** (`mx.py`).

*Cases.* A case is one request class: a problem type with an MX matrix class on either input (112 of the
132 labels; `mx.dispositions` gives every label its class or the reason it has none), a layout, a block
scale mode or none on A and on B, and a storage order on A and on B: 178,560 cases per architecture. No
axis is listed by hand:

| Axis | Values | Source |
|---|---|---|
| Operand types | fp8, bf8 (OCP and FNUZ), fp6, bf6, fp4 | `Validators/MXScaleFormat.py` (`_MX_ALL`) × the typed-GEMM table |
| Scale type and block | E8/16, E8/32, E8/128, E4M3/16, E4M3/32, E5M3/16, E5M3/32 | `hipblasLtMatmulMatrixScale_t`, as `rocblaslt_auxiliary.cpp` (the switch of A and the switch of B) and `tensile_host.cpp` map it (9 of its 25 modes attach an MX scale; the other 16 are classified with the reason) |
| What the mode needs of a kernel | packed scales, pre-swizzled 32×8, pre-swizzled 128×4 | `mx_scale_format.hpp` |
| Kernel scale format | `NoSwizzle`, `HostPreSwizzle`, `InMemorySwizzle`, `HostPreSwizzle128x4` | `ValidParameters["MXScaleFormat"]` |
| Storage per operand | column; swizzled; tiled (the 6-bit swizzled order) | `hipblasLtOrder_t`, `isValidOrderForDatatype` |
| Free block | 1 | hipBLASLt never passes one (`mx_scale_setup.hpp`), so a 2D scale tile is no request |
| Layout | NN, NT, TN, TT | |

The generator-side axes are read from TensileLite at run time. The API-side tables (the scale modes of A
and of B, the storage orders, the type map, the backend routing with the architectures it names, and the
bench client's argument checks) are a copy in `mx_api.json` (`mx.API`), because the server may run without
the hipBLASLt sources. `mx.api_tables` re-derives the copy and a test fails when the two differ, so
`mx.py` names no architecture. Tests also fail when a public scale mode, a kernel scale format or a tuple
of the typed-GEMM table is not classified, when an enumerator cannot be read, when A and B map an MX mode
differently, and when a quoted generator line moves. A filter that names no MX label is an error, not an
empty result. A request without a block scale is a case only for a type with a 4- or 6-bit input: for the
other types it is the base type or its swizzled variant.

*Stages.* `mx.verdict` gives every case one verdict per stage, each with its own evidence:

| Stage | Passes when | Evidence |
|---|---|---|
| API and backend routing | hipBLASLt accepts the request and a TensileLite library answers it (`pass`), or answers it only with `HIPBLASLT_USE_ROCROLLER=0` (`conditional`) | The validator that refuses it: `validateMatmulSwizzleArgs`, `validateFp6Tile128x4Args`, or `rocblaslt_epilogue_valid_args` for scales of two different modes |
| Generation | TensileLite derives a kernel whose scale format the scale modes can use | Every kernel tried with the generator's words, and the classified root cause with its source line |
| Assembly | The ROCm assembler accepts the kernel | The assembler's diagnostic |
| Scoring | The scorer build ranks the kernel (`rank_latency`), reports the case's MX block sizes among its inputs (`scoring.capability`), and synthesis starts from the kernel (`Synthesis.choose_mode`) | The probe's answers, the scorer's report, and the latency with and without the blocks |
| Loader | TensileLite's loader accepts a one-kernel library of the case | The loader's report |
| Publication | The artifact check accepts that file as this case | The artifact check's reason |
| Launch | Never run here: a GPU stage | The request (types, operations, scale modes, storage orders), the backend setting, and the `hipblaslt-bench` arguments where the bench can make the request, else the bench argument check that prevents it |

A case is `served` when every CPU stage passes, `gap` when a kernel assembles but scoring, the loader or
the artifact check fails (the reason names each failing stage), `excluded` when the API, a capability rule, the
generator or the assembler rules it out with evidence, `inconclusive` when no kernel was found and
nothing explains it, and `error` when a tool or a stage probe failed. A stage that was not evaluated is
never a pass, and a verdict with an error is neither kept nor cached. `gap`, `inconclusive` and `error`
fail the coverage check, like the base matrix.

*Kernel search.* Generation does not copy a recipe. For every scale format the modes can use, every
matrix instruction of the tables and every kernel writer (`mx.PATHS`: the main writer, the subtile
writer, loads through the TDM), up to seven probe kernels are derived. When the generator or the
assembler states a requirement `mx.RULES` knows, each way to meet it is tried in turn, parameter by
parameter (a requirement on B is not met by A's parameter), up to 24 derivations per probe kernel. Every
attempt is kept. The rules, each quoted from the generator:

| Rule | Sets | Required by |
|---|---|---|
| `subtile` | `UseSubtileImpl` | "MX requires UseSubtileImpl" |
| `no-split` | `GlobalSplitU=1` | "UseSubtileImpl=1 without persistence requires GlobalSplitU=1" |
| `subtile-instruction` | `UseSubtileImpl` | the assembler rejecting the unscaled 4-bit MFMA; the subtile writer selects the scaled one |
| `tdm` | `TDMInst=3` | "MXScaleFormat=InMemorySwizzle requires MXLoadInst=TDM" |
| `swizzle` | `DirectToVgprA/B`, or `UseSubtileImpl`, or `TDMInst=3` | "Tensor A swizzling requires DirectToVgprA"; the subtile writer and the TDM read a swizzled operand themselves |
| `lds-transpose`, `narrow-lds-transpose` | `LDSTrInst` | "TileMajorA with TDM requires LDSTrInst=True", "FP4 requires LDSTrInst == True" |
| `lds-buffer`, `pointer-swap`, `lds-pad` | `1LDSBuffer=1`, `ExpandPointerSwap=False`, `LdsPadA/B=0` | the LDSTrInst and TDM limits that name them |
| `scale-read-width`, `read-width`, `local-read-width`, `transposed-read-width` | `VectorWidthA/B`, `GlobalReadVectorWidthA/B`, `LocalReadVectorWidth` | the width the refusal names |

A writer is closed by a refusal that holds for all its kernels (`mx.REFUSALS`, each pinned to its source
line: a generator rule, a limit of the kernel writer, a format only a handwritten custom kernel
implements, the instruction tables), or by two probe kernels that end the same way: the assembler
rejecting the instruction, or a requirement the generator repeats once every parameter that meets it is
set. A search that ends on anything else, or at the derivation limit, stays open, and the case is
`inconclusive`.

*Root causes of two generator refusals.*

- "MX requires UseSubtileImpl" is a requirement, not a cause: the search meets it. For 6-bit operands
  the subtile writer then fails with "Unsupported data types for MFMA instruction: A = F6, B = F6"
  (`Components/Subtile/Kernel.py`, `_selectF8F6F4InstType` has no 6-bit entry). The only 6-bit MX kernels
  on gfx950 are handwritten ones in the 128×4 format, which the generator refuses to derive
  ("MXScaleFormat=HostPreSwizzle128x4 is only implemented by handwritten custom kernels",
  `Validators/MXScaleFormat.py`).
- "Invalid MFMA configuration" is the instruction table refusing a shape. It is the cause only for the
  input pairs the MFMA tables do not list at all (the mixed 8-bit × 6-bit pairs on gfx950).
- 8-bit MX on gfx950 exists only in TN ("No TLU=1 subtile geometry for dtype F8") and only with
  pre-swizzled scales: a packed-scale mode needs a `NoSwizzle` or `InMemorySwizzle` kernel, and the
  generator refuses both there ("NoSwizzle is not implemented for UseSubtileImpl=1", "This arch does
  not support TDM").

*Plain 4- and 6-bit inputs.* hipBLASLt accepts them: no validator ties a 4- or 6-bit input to a block
scale mode (the type map names the types, the scale-mode switch leaves the MX block 0, and the only use
of the narrow-type predicate checks batch offsets; a test pins this). So these labels are probed like any
other and get a root cause instead of "undetermined". On gfx950 a plain fp8×fp4 kernel assembles; a plain
fp4×fp4 one assembles through the subtile path (the regular path writes `v_mfma_f32_16x16x128_f4`, which
the assembler rejects); a plain 6-bit one has no local read in the kernel writer. `coverage.probe` takes
these verdicts from `mx.base_probe`.

*Scoring evidence.* A latency alone does not show that the scorer scored the MX kernel. An MX case
passes scoring only when the scorer build reports the case's block sizes among the inputs it hands the
model (`scoring.capability(arch, problem_type)["mx"]["ranking_inputs"]`). A build without that report, or
one whose inputs carry other blocks, leaves the case not buildable, and the stage keeps the latency `rank_latency`
returns with and without the blocks. The report's `read_by_the_score` (whether the latency changes with
each block) and `not_modelled` entries are kept in the stage evidence: a block the ranking is given
and the model does not cost is reported there, not hidden. The verdict changes by itself when the
scorer build changes.

*Generation.* A supported case has a plan (`mx.plan`): its problem fields, the pinned parameters (the rules
and the kernel scale format), the instruction and probe kernel that passed, and the size lattice its
kernels assert (`AssertSummationElementMultiple` and the free-dimension multiples: K in steps of 32 for
E8/32). `Synthesis(..., mx=plan)` is the existing path with four hooks: the problem type gains the MX
fields, the pins are set on every candidate, `choose_mode` starts from the plan's kernel, and every
sampled size is moved onto the lattice (a moved size that repeats one is dropped, so the splits stay
disjoint). `build_all` builds one library per supported MX case of the scope that the request does not
exclude (`scope.mx_cases`, §8.2) and lists them as `mx_libraries`, each naming its case; a base library
of a type with a 4- or 6-bit input is built from its plan as well. The build takes that plan from the
staged verdict its own process has of the pair, which probes the pair unless the process holds its
stages already (it does when it probed the types itself). If that verdict is not served (a probe that
failed, say), the build stops before synthesis with a `CoverageError` that names the pair and what
stopped its case: no library is built by other rules than those its pair was found served under.
`mx.plan(arch, case, scored=False)`
gives the plan of any case whose kernel assembled, for building a library the scoring stage has not
accepted.

*Artifact check.* `mx.artifact_problem` names the case as a form label (`mx.form_label`: the type with the
case's `MXBlockA/B`, `DataTypeMXSA/B` and `SwizzleTensorA/B`) and runs the header check of every
library under it: TensileLite must read the header as that problem type in every key. It then checks
that every solution's `MXScaleFormat` (resolved over `DefaultSolution`) is one the case's scale modes
can use: the header cannot tell a packed-scale kernel from a pre-swizzled one, and the runtime drops a
kernel of the wrong format. Required scaling attached to an MX library passes as it does on a base
library (§6.1). A base library carries no MX block and no swizzled operand, by the same check.

*Forms.* `mx` is the registered owner of the delegated MX keys (`axes.register_owner`). It hands the
generic form probe no forms: the MX cases have their staged verdicts and their own libraries, so the
probe neither repeats them nor lists its fixed-kernel MX row. An unscaled swizzled operand of a 4- or
6-bit type is both an MX case here and a `swizzle` form there.

The report has an `mx` section (counts, supported cases, failing cases one by one,
exclusions grouped by reason with examples), `architecture_complete` requires no failing MX case, and a
job must cover every supported MX case of its scope that its request does not exclude; the cases a
scope excludes are listed as `excluded_by_scope`. `report` probes the MX cases itself when the caller
passes none, so the coverage check is the same however the base rows were supplied.

*No existing logic.* The labels are probed in spawned processes. Each runs under the denied and allowed
roots of the guard of the process that asked; its accesses and violations are added to that guard, so
the file-read audit of the session counts them, and a violation stops the matrix.

*CLI.*

```
python3 -m kintsugi.advisor.zeroshot.mx --arch ARCH [--type LABEL]... [--case ID] [--output report.json] [--workers N]
python3 -m kintsugi.advisor.zeroshot.mx --api-tables HIPBLASLT_DIR
```

`--case` prints one case's full verdict, attempts included. `--api-tables` prints the content of
`mx_api.json` from a hipBLASLt source tree. The matrix is cached per label under the coverage cache; more
than two unprobed labels are probed in spawned processes (`KINTSUGI_MX_WORKERS`, else a third of the
CPUs). Exit codes: 0 no failing case, 1 a case that is not buildable, undetermined or a check error, 2 the probe cannot run or an
argument names no type or case.

`kintsugi_mx_support` (§8.2) gives the same report, or the one case's verdict, through the MCP: it
calls the same functions and takes no worker count of its own.

*Results* (CPU; counts are cases). "Before": a scorer build without `scoring.capability`, 4- and
6-bit operand types or a gfx1250 profile. "After": the scorer of this tree.

| Arch | Refused by the API | Not supported, with evidence | Supported before → after | Not buildable before → after | Undetermined | Probe time on 8 processes |
|---|---:|---:|---:|---:|---:|---|
| gfx950 | 158,880 | 19,464 | 0 → 207 | 207 → 0 | 9 | about 1 min |
| gfx1250 | 158,880 | 16,018 | 0 → 2,016 | 3,626 → 1,610 | 36 | about 8 min |
| gfx1201 | 158,880 | 19,680 | 0 → 0 | 0 → 0 | 0 | about 10 s |

- **API.** Of the 158,880 refused requests, 44,800 carry scales of two different modes, 78,120 swizzle
  an operand whose operation does not allow it, and 35,960 break the 6-bit tile and 128×4 coupling.
- **gfx950.** Every case whose kernel assembles is supported: all 207 were not buildable at the scoring stage.
  - 80 are the 20 pure 8-bit types in TN with pre-swizzled E8/32 scales on both operands, in column or
    swizzled storage per operand. The old build ranked them but did not show that it took the blocks;
    the scorer now reports the block sizes among its ranking inputs.
  - 127 are 4-bit cases: 56 with pre-swizzled E8/32 scales (fp4×fp4 in every layout, fp8×fp4 pairs in
    TN) and 71 unscaled, swizzled storage included (through the subtile writer). The old binding
    refused to rank them; the scorer now has the 4-bit operand type.
  - 9 cases are undetermined: unscaled fp8×fp6 and fp8×fp4 with a swizzled A, where the main writer's
    own width requirement leads to "LocalReadVectorWidth results in attempting to read LDS larger than
    b192".
  - The exclusions: 10,816 by a generator rule (packed scale modes, layouts other than TN for 8-bit
    operands, 7,328 requests with a scale on one operand only, block 128), 4,320 FNUZ requests, 4,050
    input pairs the MFMA tables do not list, 238 kernel-writer limits for 6-bit operands and 40 of the
    128×4 format (custom kernels only).
- **gfx1250.** The generator derives packed-scale kernels (`InMemorySwizzle`, loaded with the TDM) for
  every scale type and block the validator allows, a scale on one operand included, and unscaled 4- and
  6-bit kernels. Before, all 3,626 were not buildable because the scorer build had no profile of the
  architecture.
  - 2,016 are supported: 1,200 with a scale on one operand, 664 with scales on both and 152 unscaled, for
    the 8-bit OCP pairs, fp4 with itself and with an 8-bit type, fp6×fp6 and fp6×bf6.
  - 800 are not buildable at the scoring stage: Origami's table of the architecture lists no matrix instruction
    for a bf6 operand A (bf6, bf6×fp6, bf6×fp8, bf6×bf8, bf6×fp4) or for the mixed FNUZ pairs
    (`rank_latency` answers `mi_known: false`).
  - 1,080 are not buildable at the loader stage, 270 of them among the 800 above: for every pair of a 6-bit
    input with a 4- or 8-bit one TensileLite's loader invalidates the kernel its generator derived. A
    defect of TensileLite; Kintsugi reports both verdicts and builds nothing from them.
  - Pre-swizzled modes are not supported ("HostPreSwizzle is only implemented on the gfx950 host
    pipeline"). 36 cases are undetermined: 30 FNUZ fp8 cases with packed scales in TN (the TDM writer
    lacks a component, and the subtile writer ends on "Number of SGPRS ... overflowed max SGPRS") and 6
    unscaled fp4×6-bit cases with a swizzled A ("requires LocalReadVectorWidthA/B to read the same
    bytes").
- **gfx1201 (and gfx942).** No case is supported and none fails: the assembler has no scaled matrix
  instruction (`v_wmma_scale_f32_*_f8f6f4`: "invalid instruction"), and the 4- and 6-bit types have no
  instruction family. Their coverage checks are unchanged.
- **Libraries.** The supported cases use 13 kernel forms (pinned parameters and scale layout): 7 on
  gfx950 and 6 on gfx1250. One library of each was synthesized on the CPU with a reduced search (one
  generation of 8 offspring, no extra rounds): all 13 were accepted by TensileLite's loader, its build
  check and the artifact check, with 27 to 73 kernels each. The unscaled fp8×fp4 NN and NT libraries
  of that run admitted no size with a leading free size below the wide read (M below 16; 258 and 494
  of 1,024 unseen sizes on gfx950), because no narrow-read starting kernel was legal for them: the starting kernels sat
  at depths below the K of the 16×16×128 instruction, asked for one 4-bit element (half a byte), and
  on NT the pinned read width of B replaced the narrow one. All three are fixed (see "MI starting kernels"):
  the same reduced search then left 2 unseen sizes uncovered on each NN library and 56 on NT, and
  0 to 3 on the other ten. None of those sizes had a kernel the search could have found. The 55
  of NT that have N = 1 need a read of one 4-bit element, which is no whole byte and which
  TensileLite refuses ("invalid local write block width"). The others lie past the 32-bit buffer
  offsets of every kernel TensileLite derives for the library, or need a kernel that is both
  narrow and persistent, which no starting kernel asked for. The first two kinds now leave the library's
  size domain by the generator's own answers and are listed as accepted by the API and served
  by no kernel (§3.4); the third has starting kernels (see "MI starting kernels"). The same reduced search now leaves
  no unseen, final-test, train or worst-case size uncovered or unserved on any of the 13
  libraries, nor on the 16 libraries the form test builds (`FORMS` in `tests/test_mx.py`), and
  no kernel of those searches is below the floor of its domain. No MX library has been built at
  the default settings.
- **Routing.** On gfx950, 4,719 accepted cases are `conditional`: by default hipBLASLt answers an E8/32
  request from rocRoller (`useRocRoller`), except fp4×fp4 and fp8×fp8 (E4M3) with pre-swizzled scales on
  both operands. Of the 207 supported cases 84 are conditional, 60 of them among the 80 pure 8-bit ones:
  they need `HIPBLASLT_USE_ROCROLLER=0`. gfx1250 never routes to rocRoller.
- **Launch.** Not run for any case. Each case whose kernel assembled carries its request and backend
  setting. `hipblaslt-bench` can make the request of 94 of the 207 supported gfx950 cases (977 of 2,016
  on gfx1250), for example `hipblaslt-bench -m 1024 -n 1024 -k 1024 --transA T --transB N --a_type
  f8_r --b_type f8_r --c_type bf16_r --d_type bf16_r --compute_type f32_r --scaleA 1001 --scaleB
  1001`. For the others the stage names the bench argument check in the way: a block scale with an
  8-bit output, a block scale on an FNUZ input, a swizzled bf8 operand, and a swizzled OCP fp8
  operand, which the bench accepts and then does not swizzle (`isSwizzleSupported`). Those requests
  need a client that sets the matmul attributes itself. The stage is established when, with the job's
  frozen library of the case in the device library, the request launches a solution whose UID is one
  of that library's; the timing options are those of the job's evaluation plan.

**The coverage check** (`report`, used by `build_all` and by the MCP):

- `build_all` writes `all_types` and `types` to `scope.json` before synthesis and refuses an empty
  scope. For MCP jobs the scope also records `constraints`, and `mx_cases` when the request restricts the
  MX cases (§8.2). The job record includes the scope.
- `required` = the supported (type, layout) pairs in scope.
- A library counts as covered only if `artifact_problem` accepts its logic file. The file must:
  - exist under `out_dir` and not be shared with another library;
  - have a header with `ArchitectureName` = arch;
  - read, to TensileLite, as the problem type of the label and layout **in every key**
    (`axes.header_problem`). The header is normalized as the logic loader normalizes it and built into
    a `ProblemType`; its state must equal the state of the request, or of the request with the default
    epilogue. So `GroupedGemm`, `SwizzleTensorA/B`, `OutputAmaxD`, the MX blocks and every key added
    later are checked without being listed. A label may name a form; a base label admits none.
- An MX library (a row of `mx_libraries`, which names its case) is checked by `mx.artifact_problem`:
  the same header check under the case's label (`mx.form_label`: the type with the case's MX and
  swizzle fields), and every solution's `MXScaleFormat` (see below).
- `passes` is false on any of:
  - a (type, layout) in scope that is not buildable, undetermined or a check error, MX cases included, except the cases `scope.mx_cases`
    excludes;
  - a recorded `scope.mx_cases` that does not fit the matrix it was checked with (`mx.scope_cases`): an id
    that is no MX case of the scope, an id in both lists, or a supported case in neither;
  - a built library of an MX case the scope excludes;
  - an uncovered required pair or required MX case;
  - a requested label that is not supported;
  - an empty `required`.
- **Sizes without a kernel.** Each library row carries `no_kernel`: what its size domain leaves out
  (§3.4), with the rule and TensileLite's words. The result of the coverage check lists them per built library
  under `no_kernel`. It is information and fails nothing. That list holds only the libraries
  whose floor is verified (§3.10). A row whose floor is not (a kernel derived below the floor, a
  library published as another problem type than the floor was asked of, or a record that does
  not prove the floor) also carries `floor_failures`, the `size domain:` reasons of that
  verdict, and the coverage check lists what that domain leaves out under `no_kernel_unverified`, each
  library with those `reasons`: such a size may have a kernel. The coverage check's `passes` does not
  change; in the row a floor that is not verified fails the selection check (`selection_check_passed`
  false), which fails the job's verdict.
  A row whose record holds a floor states that verdict itself as `floor_verified` (true only when
  `driver.floor_failures` finds nothing against the recorded floor). The coverage check lists under
  `no_kernel` only a row in the form a job writes for a verified floor, `floor_verified` true
  and no `floor_failures`; every other row with such sizes, one written before rows stated a
  verdict included, is listed under `no_kernel_unverified`, with its `floor_failures` or, where
  it holds no list of them, with the reason that it states no verdict.
- **In the build.** The batch outcome is **built** (formerly described as `outcome = accepted`) only if every library is built **and** the problem-type coverage check passes.
  Otherwise it is `partial`, or `failed` when no logic file was written. The build computes the coverage check
  itself.
- **Legacy jobs.** Schema 1 jobs (run 8) are translated through the frozen `LEGACY_LABELS` table and checked
  against the whole architecture.

**What the coverage check does not check.** Only `scope.json` is written before synthesis; the job record is
written after the coverage check. The coverage check reads the built rows, their paths and the YAML header (a key the
header omits takes TensileLite's default, as in the loader). With required fields attached the header
must carry exactly those, and each must be a field of a pattern the job requested with the value the
target's shipped evidence has for the library's own types (the storage types of a converted form,
§6.1); any other attached field fails the library. It does **not** re-derive
solutions, check file digests or look at throughput loss.

**Completeness.** `passes` judges the job's own scope. `architecture_complete` is true only if

- no (type, layout) of the whole matrix is not buildable, undetermined or a check error;
- no MX case is not buildable, undetermined or a check error (`mx`);
- the job's scope does not restrict its MX cases (`scope.mx_cases`);
- the forms were probed (without `variants` the report says `forms not probed`);
- the rows hold a verdict, with a reason, for every expected form (`axes.forms` of each supported
  layout): `variants.missing` and `variants.unreasoned` list what they lack;
- no form is `unresolved` (`variants.unresolved`); and
- every `scoped` form has a built library, of its type and layout, that admits it under its keys'
  match rules (`axes.admits`). The default epilogue serves the `UseBias=1`, `Activation` and
  `UseScaleAlphaVec=1` forms; attached scaling serves the scaled ones. A request with a bias is
  admitted only by a library whose `BiasDataTypeList` holds the request's bias types.

The report lists what is missing (`incomplete`, `variants.unserved`) and counts the forms per status and
class (`variants.counts`, `variants.classes`). A job without `variants` builds the base types and their MX
cases only and is not complete: each architecture has forms it supports.

**Building forms** (`build_all(variants=…)`, CLI `--variant`, MCP `kintsugi_build_library {variants}`).
A form's label is a label: `synthesize(arch, "f16->f16/f32+OutputAmaxD", layout, …)` runs the same path
as a base type.

- **Generation.** `oracle.problem_type` adds the form's fields, with what TensileLite and the API imply
  beside them (`axes.complete`: the MAC type and HPA of a converted operand, the activation an aux
  output needs, the bias a bias gradient needs). The default epilogue is added only where it leaves the
  form's equality classes alone (`axes.epilogue`): an activation would turn a bias gradient into an
  activation gradient.
- **Kernel needs.** The keys' pins (`GlobalSplitU=1` and no Stream-K for `OutputAmaxD`, `OutputPeerD`
  and fused A2A; `DirectToVgprA/B` for a swizzled operand) are set on every candidate and probe like
  required kernel parameters, frozen in the search and checked on every selected kernel. A required kernel parameter that
  contradicts them fails that library, and so does a form the API cannot request in that layout.
- **Scoring, loader, freeze.** Unchanged: Origami or the roofline scores the kernels of the form's
  problem type; the loader check and `logic --check-all` read the written file; the freeze hashes it.
- **Selection.** `variants` is `"all"` or a list of class names (`scale`, `conversion`, `swizzle`,
  `amax`, `grouped`, `aux`, `gradient`, …) and form names (`UseScaleAB=Scalar`). An unknown name is
  refused before anything is written. The selection is recorded in `scope.variants`.
- **Plan** (`coverage.plan_forms`). The forms are probed first. Each selected form with a kernel gets
  a library unless the type's own library with the default epilogue, or a form already planned, admits
  it: a library scaled in A/B and C/D also serves each alone. Synthesis can drop the default epilogue,
  so the job plans **again after synthesis**, against the headers of its built libraries, and
  builds what none of them admits. `coverage.forms.served_by` records the forms left to another
  library.
- **Workers.** The job hands each form's worker the fields and the kernel parameters the probe
  assembled with (`coverage.task_form`, `axes.adopt`), so a worker resolves no label and needs no
  registered owner.
- **Coverage check.** Every selected form with a kernel, of a type in scope, needs a built library that
  admits it (`forms.required`, `covered`, `uncovered`); a name no type in scope supports fails the job
  (`requested form not supported …`). A selected form without a probe verdict, or with a verdict
  without a reason, fails it too (`forms.missing`, `forms.unreasoned`); an unresolved one is counted
  (`forms.unresolved`). A form's library passes the header check only under its own label.
- **Timing.** `forms.libraries` lists each library that serves a form with what it serves. These
  libraries join `coverage.covered`, so the evaluation plan times them like the base ones, with the
  form's label as the type.
- **What a request can name.** `coverage.capabilities()` says that forms are built and lists the
  classes with their keys; `coverage.buildable(arch, types)` lists, per class, each form with a kernel
  on the target (the fields its name sets, and per type the layouts it assembles in and the full
  fields there) and the ones without, with the reason. `kintsugi_build_library` refuses `variants`
  on a server that permits reads of existing logic.

**CLI:**

```
python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH [--job FILE] [--output report.json] [--variants] [--workers N] [-v]
                                              [--coverage-cache DIR]
```

Exit codes: 0 complete, 1 incomplete, 2 cannot enumerate or malformed job. The exit code follows `passes`;
`architecture incomplete:` lines say what `architecture_complete` is missing.

**Coverage at `0600323`** (CPU, generator plus assembler). Counts are per **label** (132 labels, 538
(label, layout) pairs). A label's aggregate status is its most severe layout, while `served` means at
least one layout is supported:

| Arch | Supported | Not buildable | Undetermined | Not supported | Check error | Required (type, layout) | Probe |
|---|---:|---:|---:|---:|---:|---:|---|
| gfx1201 | 32 | 0 | 0 | 100 | 0 | 138 = 30 × 4 + 2 complex × 9 | PASS |
| gfx942 | 36 | 1 | 0 | 95 | 0 | 154 | FAIL (not buildable: `f32->f32/xf32`) |
| gfx950 | 37 | 3 | 41 | 51 | 0 | 158 | FAIL (fp4×f8 not buildable; 41 fp6/bf6 mixes undetermined: the MFMA exists but TensileLite `LocalRead` codegen fails). At pair level: 21 pairs not buildable across 6 labels, 155 pairs undetermined |

**Recomputed after the architecture-profile change** (CPU, same probe):

| Arch | Supported | Not buildable | Undetermined | Not supported | Required | Probe | Cause of what still fails |
|---|---:|---:|---:|---:|---:|---|---|
| gfx942 | 37 | 0 | 0 | 95 | 158 | PASS | TF32 was not buildable because of Origami's hardware table: it keyed `v_mfma_f32_16x16x8_xf32` as 16×16×32, a shape no kernel has, so `choose_mode` took a shape that does not assemble. With the key corrected TF32 is supported (16×16×8) |
| gfx950 | 37 | 3 | 41 | 51 | 158 | FAIL | Not a profile or policy cause. The 21 pairs that are not buildable (fp4×f8 and f8×fp4, 6 labels) need 4-bit scorer inputs (the MX scorer change). The 155 undetermined pairs (every label with a 6-bit input, and fp4×f8 in NT) fail in TensileLite itself: `MatrixInstN 16 % GlobalReadVectorWidthB 32 must be 0` (70), `LocalRead` codegen finds no memory instruction for a 6-bit width (82), the assembler rejects `v_perm_b32` (3) |

A type that is not buildable now names its cause: the shape `choose_mode` took, or what Origami's profile answered for each
shape TensileLite derives.

**With the MX scorer inputs and the staged MX verdicts** (gfx950): 47 supported, 0 not buildable, 0 undetermined,
85 not supported, 195 required pairs. The probe still fails, on the 9 undetermined MX cases above. The 72
labels with a 4- or 6-bit input take their verdicts from `mx.base_probe`, so each has a root cause:
10 are supported (fp4×fp4, fp4×fp8 and fp8×fp4: 16×16×128, scored with the 4-bit or 8-bit instruction
type of operand A; plain fp4×fp4 through the subtile writer) and 62 are not supported (38 by a
kernel-writer limit for 6-bit operands, 24 because the MFMA tables list no instruction for the input
pair). hipBLASLt accepts a plain 4- or 6-bit GEMM ("Plain 4- and 6-bit inputs" above). gfx1201 and
gfx942 are unchanged.

**Forms probed** (CPU, generator plus assembler):
`python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --variants --workers N --output probe.json`
writes the counts per status and class (`variants.counts`, `variants.classes`). Findings on gfx1201,
gfx942, gfx950 and, for single forms, gfx1250:

- `OutputAmaxD` and grouped GEMM assemble for every supported (type, layout) on the first three.
- Swizzled inputs assemble on gfx942 and gfx950 for fp32, fp16, bf16 and others in TN and TT; on
  gfx1201 only a swizzled A in TT does, and TN stops in TensileLite's kernel writer. On gfx1250 a
  pair of swizzled fp8 operands assembles in TN with `TDMInst=3`, not with `DirectToVgpr`.
- Fused A2A assembles on gfx942 for bf16 in TN once the grid reaches a macro tile of 128.
- `OutputPeerD` and the device-scalar alpha assemble on gfx1250 only; TensileLite rejects every
  kernel elsewhere in its own words, which leaves them `unresolved` there.
- A converted fp16 input that is not accumulated in a wider type stays `unresolved` on targets with
  ECC half registers: TensileLite wants `AssertFree0ElementMultiple` even, and the probe's kernels
  do not set it.
- Most `unresolved` triples are aux output types the kernel writer stops on (a missing `printExit`,
  a math domain error): generator defects, recorded in its words.

The coverage probe needs a working scorer: with an unavailable scorer, even legal MAC candidates
become not buildable, and the chosen MI probe must assemble.

gfx1201 exclusions:

| Count | Reason |
|---:|---|
| 72 | f8f6f4 types (no caps) |
| 21 | FNUZ fp8 |
| 4 | int8 with f32 compute (the assembler rejects `v_wmma_f32_16x16x16_iu8`) |
| 2 | API rule |
| 1 | xf32 (the assembler rejects `v_wmma_f32_16x16x16_xf32`) |

**Run 8 against the coverage check.** Of the 32 supported gfx1201 types, run 8 built 9, so **23 were never built**:
21 real types (for example f8→bf16, f8→f16, f16→f32 and i8→i8) plus the complex `f32c` and `f64c`.
Checked again, run 8 scores 36 covered and 102 uncovered of 138: **FAIL**.

### 3.2 Legality oracle, epilogue and mode

**Oracle.** `Oracle._derive(genome)` merges the parameter set into the problem type and into the constants that
`BenchmarkProcess` derives for a one-size config. It then calls TensileLite's
`_build_and_validate_solution` with the ISA capabilities probed from the ROCm compiler. A legal derivation
then runs `processKernelSource` with `KernelWriterAssembly` for each kernel, in process.

- The coverage probes also **assemble**. The synthesis oracle generates source without assembling every
  candidate.
- Legality results are cached by the canonical JSON of the parameter set. A refusal keeps TensileLite's reasons, which are
  tallied as `refusals_top`.
- For a fixed architecture, problem type and toolchain, a legality result depends on its parameter set alone: the
  same candidates derived in order, reversed, one generator session each, or one per fresh process give
  identical verdicts, reasons, states and digests, although the kernel writer persists across
  derivations (`tests/test_derivation_independence.py`, real generator; skipped without it).
- `printExit` (`SystemExit`) inside codegen is caught: it once killed an fp64 worker with exit 255.

**Helper processes.** A library's worker can run helper processes (`helpers.HelperPool`) that derive
candidates and score beside it. `build_all`'s default, 0, does everything in the library's process. The
driver CLI and the MCP build default to `helpers="spare"` (`--helpers spare`):

- A library starts on one slot of the CPU budget with a pool that has no helper. A helper is two
  things. Its process holds memory until its library ends. It holds a CPU only while it computes:
  between a library's batches (selection, dispatch replay, writing) its helpers wait.
- Helper processes: once the whole batch is submitted and no library waits for a slot, the budget
  lends the running libraries helper processes, the one that holds the fewest first, 23 each at most
  (`driver.SPARE_MOST`: with the library's own process, two of a generation's 48 candidates each).
  It lends two for each spare slot at most (`budget.PROCESSES_PER_CPU`), no library more than there
  are spare slots, and all only as far as memory has room for worker processes (`budget.processes`;
  one for each slot where no memory limit is known). The count is the budget's, apart from its CPU
  slots; a lent process is counted until its library ends, once the library's worker has exited.
  An allocation gets two processes a CPU when it has twice the worker memory a CPU (1 GB at the
  default 512 MB a worker); with less it gets what fits, one a CPU at least. A build's own cap
  (`--workers`) below its budget's CPUs bounds its libraries and their helper processes together;
  a cap at the budget's CPUs bounds the slots, and leaves the helper processes to memory.
- CPU slots: the slots no library holds itself are spare. The budget publishes their number (one
  integer in its unnamed file, lowered before a library that takes a slot starts), and a helper takes
  a slot below that number itself, by locking its byte without waiting, before any work: a function's
  set-up or a call. It asks again before each call and gives the slot back when it has answered and no
  call waits for it. A helper that can take no slot computes nothing: it hands the call back at once,
  and the library's own process, which always has its slot, computes it. So the helpers of a library
  with a batch ready compute on the CPUs that another library's helpers leave idle, and the processes
  that compute do not outnumber the slots. The lock is the helper's own: if its library's worker dies,
  the slot stays taken until the helper has ended.
- Not under a slot: the start of a helper process (its interpreter and the imports of its entry
  module, once a process) and the audit it writes as it stops. A library that starts while helpers
  compute on the spare slots (a second build on one budget; never within one build, which submits
  every library before any helper is lent) takes a slot from them: the helper on it gives it up after
  the call it is computing. Where memory has no room for the worker of a request that arrives while
  helper processes are lent, the request waits for a library to end.
- The worker reads how many helper processes it may run from an integer it shares with the budget
  (`budget.lent`). The pool starts more when a batch or a request has work that the running helpers do
  not take, fewer run than may, and each running helper has computed on a slot: one at first, then as
  many again as run. A helper is given calls once it has said that it is up, and none stops before its
  library ends. A function is installed in a
  helper with the first call that needs it, and a helper computes a call only with the installation
  the call was made for.
- First measurement (one matrix-instruction type, four libraries on 48 CPUs, eleven helpers each): a
  library took 71 to 95 s instead of 268 to 295 s, and the synthesis stage 70 % more CPU time. About
  25 s of such a library (its sizes, writing and checks) run in its own process only.
- A library that started no helper has the record and the audit of a library without helpers; one that
  did lists the helpers it set out to start. A helper that cannot start fails its library, and its audit
  says that one is missing.
- `build_all(helpers=N)` and the driver's `--helpers N` give each library exactly N instead, started
  when its oracle is settled (below). The library asks for N + 1 slots from its start and holds them as
  far as the budget has them: a count the
  budget cannot hold still starts, and such a library runs alone, on more processes than slots.
- A library's record does not say which process computed what. When a candidate, a block or a trial
  raises, in a helper or in the library's process, the library's process puts its counters back and
  computes the whole request again alone, in order. The error, the derivations and scorer calls its
  stage counts and the cached legality results are then those of a library without helpers, and so is the
  partial record of a library that fails there. Only a failure the helper alone has names the helper:
  it died (nothing is computed again for it), it could not be set up, or its function raised where the
  library's own does not. An exit of the generator (`SystemExit`) that escapes a derivation fails its
  library like any error: `synthesize` raises a `RuntimeError` that names it, with the partial record.

- The pool is handed to the oracle once per library, when the epilogue probe and `choose_mode` have
  settled it (`Oracle.use_helpers`). An exact count starts its helpers then, when the derivation is
  installed; a pool of lent helper processes starts a helper when a batch that is shared or a request
  that is cut has work for it. Those probes and the attachment of required epilogue features (§6.1) use oracles of their own and stay
  in process. So does coverage, which needs the derived `Solution` to assemble it: a helper returns none,
  and `Oracle.assembles` refuses a legality result without one.
- A helper is set up from the library's toolchain and ISA data, so it does not probe the assembler again.
- `derive_many` sends each uncached parameter set of a batch once, to a helper or to its own process, and puts
  every result back by request. A helper returns the verdict, the reasons, the derived state and the
  digest, which is all synthesis reads. The cache, the refusal tallies, the first parameter set to reach a
  digest and `generator_derivations` stay with the library's process. `tests/test_helpers.py` compares
  the records and logic files of a stub generator and of one MI and one MAC library with and without
  helpers; the job record's `options` hold the search settings only, not the helper count.
- The feature probe of the search space (`Space.probe`, §3.3) and `Synthesis.add` have the helpers
  assemble too, under one rule. With helpers, the loops of the probe and of `add` run exactly as
  without helpers: same order, same points, same counters, caches and exceptions, produced by the
  same code. The only difference is at an assembly point: where a helper has a verdict for that
  kernel (it assembles, or it does not), the loop takes it instead of running the assembler; where
  there is none, the loop makes the library's own attempt there, as without helpers. A batch sent to
  helpers ahead of a loop only fills those verdicts (`Oracle.assemble_many`): it raises nothing,
  changes no counter and no cache, and a helper's failure of any kind is no verdict. It waits for no
  helper either: a kernel a helper hands back for want of a CPU slot has no verdict. A verdict is
  taken once, by one request that carries the kernel. A helper assembles with the function it
  derives with: it derives the parameter set again for its `Solution`, which no counter counts.
- The probe is also derived ahead. Before each of its three loops, the requests the loop is certain
  to make are derived as one `derive_many`, on the helpers that may run then (a pool that is lent
  none derives in the library's process). The third loop is derived in rounds, the next companion
  of every value still not taken, while the value's requests so far have their verdicts and none
  took it, so nothing is derived that the loop does not ask for: the census, the domains and the
  counters are the same. Derived ahead, the certificates are cached in another order than one
  request at a time, so `Oracle.in_order` then puts them in the order of the requests the loops
  made: the floor of the size domain reads the kernels an oracle derived in the order of its cache.
  A probe that fails has derived more than a probe asked one request at a time derives before the
  same failure: it is asked again that way by the library's process alone, from the oracle and the
  space as they were, and is given at each assembly point what that point gave before, so it
  assembles nothing a second time and fails with the error, and after the derivations, of a library
  without helpers.
- Three limits follow. The helpers are alive during the probe, so where a process limit leaves no
  room for the assembler beside them the probe fails, where a library without helpers might have
  had room. A tool that fails in the library's own attempt fails the library, with helpers as
  without. And a derivation that fails once in the library's own process and would not fail when
  derived again fails the library with the same error as without helpers; the failed library's
  partial record then carries the counters, cache and census of a whole probe, where a library
  without helpers stops at that request. `HelperPool.map`'s replay of a batch does the same for
  every other batch of derivations. `tests/test_probe_batches.py` compares the probe derived ahead
  with the one-at-a-time probe on a stub generator that takes it through every outcome and fails
  it, on pools of a fixed size and pools that start their helpers for work, with and without CPU
  slots for them, and the search space and a library with and without helpers on TensileLite's.
- The helpers also score (`score_helpers.py`). `Synthesis._utility` cuts a request of at least 4,000
  (kernel, size) pairs and 32 sizes into blocks of whole kernels. The helpers and the library's process
  score the blocks with `Synthesis._score`, and the rows (latency, admitted, utility and the launchable
  pairs) are stacked in the request's order. The sizes, the kernels' derived states and the scoring
  state go to each helper once per request; a block is two row numbers, and at most two blocks per
  helper are in flight. `_score` changes nothing of its synthesis: each block returns its Origami
  refusal counts, launch-outcome counts and scorer calls, and the library's process adds them in block
  order once every block has answered, and records the sizes seen itself. So `refusals_top`,
  `host_launch`, the observed sizes and `origami_calls` do not depend on N. A request that fails is
  scored again in one piece by the library's process, so it fails with the error and the scorer calls
  it has without helpers; one that does not fail there (a helper's own failure) leaves no count
  behind. Smaller requests stay in process: measured on MI and MAC kernels, helpers
  were faster from 3,000 pairs up and slower below 1,000, and one helper was slower for 1,000 kernels
  at 4 sizes, where every helper receives every kernel's state. A helper loads the scorer module itself; one that
  loaded another module than the library's fails the first block it is given. A block that rebinds
  an attribute of its synthesis fails the request (a change inside an attribute is not detected).
- A MAC library's fallback selection (`choose_fallback`) compares one trial set per open kernel in each
  greedy step. The trial sets of a step of at least 4,000 (trial, size) pairs are computed side by side
  and then compared in the kernels' order, so the kernel a step picks does not depend on N.
  `tests/test_score_helpers.py` checks both on a stub scorer and on one MI and one MAC library.
- Each helper runs under `LibraryFree` with the library's rules and writes
  `audit/<type>_<layout>.helper-<n>.json`; a process under a guard cannot start helpers outside it.
  The library's `file_read_audit` lists the number of helpers expected (`helpers_expected`) and each
  one's pid, exit code and audit (`helpers`). `build_all` and the freeze read every listed helper's audit
  file again: a helper that exited with another code than 0, or whose audit is missing, changed, unclean
  or of another process, withdraws the job's libraries like an unclean file-read audit of a worker, or refuses the
  freeze (§3.11).
- A helper whose function raises fails its library, as the same error in the library's own process does,
  and the other libraries stand. The error is recorded apart from the guard's evidence, as
  `helpers_failed`. A helper that leaves no clean audit (it died, or was killed because it had not
  ended 60 s after its pool closed on an error) is another matter: it withdraws every library of the
  job, as above.
- `attest` binds helpers to the external trace: each one a published library's record lists must be
  created by that library's worker, be seen writing its audit and exit within the trace.
- Cancellation: `build_all(cancelled=...)` reads the caller's flag twice a second (the MCP passes its
  job's). Once it is set, a library not yet
  started is skipped, a running one stops at its next progress message or derivation batch, stops its
  helpers and waits for them, and `build_all` raises. Reading the flag sets an event, and the build's
  own loop over its libraries, while it waits for one, looks at that event at least twice a second
  as well; then it leaves its
  pool, which cancels the libraries it has not started and waits for the running ones. So the two
  polls add about a second to the flag; on top come the submission of the batch if it is still
  going on, the handling of the outcomes that are already there, the shutdown of the running
  libraries' executors once they have reacted, and the waits for their process groups. The command
  line takes an interrupt (Ctrl-C) the same way while it builds: as a flag that cancels the build,
  raised as `KeyboardInterrupt` once the build has ended, so that it cannot land in the middle of a
  lock or of the build's clean-up; a second interrupt puts the usual handling back, and a third
  ends the command at once. A worker
  closes its pool however it ends. The
  helpers of a worker that died end within half a second of it unless they are stopped or held in
  native code, and a tool it had started ends when it is done: nothing bounds it any more, since the
  900 s limit of a build check was its worker's. The library's slots stay charged until all of
  them are gone (§3.11). Cancellation does not end them.

**Why codegen is in the oracle.** Run 2 libraries passed `_build_and_validate_solution` but failed the
device build. The causes were VGPRs over 256, bias in a compute type the writer lacks, and MAC
LocalSplitU writer errors. Parameter validation does not check code.

**What the oracle does not prove: numerical correctness.** Run 7 fp32 MAC kernels with ThreadTile 3 or 6
over VectorWidth 2 or 4 passed every CPU check and wrote NaN into the last part of each tile. This was
fixed in TensileLite itself (`06aed4a`, [history §2.2][h-2.2] C5).

**Epilogue.** Libraries carry the default hipBLASLt API epilogue: `oracle.EPILOGUE = UseBias=1,
Activation=True, ActivationType=hipblaslt_all, UseScaleAlphaVec=1`. It is probed in `Synthesis.__init__`,
**before** any search, for each (type, layout), and dropped when either:

- constructing the `ProblemType` with the epilogue raises (any exception is caught and treated as a
  refusal); or
- no probe kernel is legal with it, while some is legal without it.
  - The comparison uses the matrix-instruction probes when any is legal without the epilogue, else every
    probe.
  - The note quotes the refusals of the probes that are legal without it.

On gfx1201 it was dropped for fp64 ("Does not support ComputeDataType == D") and int8 ("Unsupported bias
compute data type I").

The epilogue is a runtime switch of each kernel. Because every candidate is derived with it, it can
change the legal kernel space even though it has no tuning objective of its own. Whether Origami's
latency costs it was **not checked** either way, so treat epilogue-on performance as unmodelled.

**[changed by `8340e7b`]** When `epilogue` specifies required epilogue features (§6.1), this probe is skipped: the
type is synthesized without the epilogue, and the patterns are attached after selection.

**Mode** (`choose_mode`):

- It tries `[16,16,16,1]`, `[16,16,32,1]`, `[32,32,8,1]` and `[16,16,4,1]` first, then every other shape
  in `coverage.mi_shapes` **[changed by `0600323`; originally only the four]**.
- Each shape is derived on a 2×2-wave probe and probed with Origami at 1024³.
- **MI** wins at the first shape that is TensileLite-legal and that Origami scores with `mi_known`, meaning
  the instruction is in Origami's hardware profile for the type. The instruction type is operand A's
  MAC type, as at run time, so a 4- or 6-bit A asks for the 4- or 6-bit instruction. The result
  records the operand, storage and MX block fields the scorer was given (`scorer_inputs`).
- Otherwise the mode is **MAC** (vector FMA).
- `mi_known` exists because TensileLite derives `[16,16,4,1]` for fp32 on gfx1201, while Origami would
  score it with a placeholder latency.

On gfx1201, fp32, fp64 and the complex types are MAC; everything else uses WMMA 16×16×16.

### 3.3 Legal kernel space and the starting kernels (`genes.py`, `synth.py`)

**Every catalog parameter has one role.** `genes.classify(arch)` reads TensileLite's parameter-space
catalog (`tensilelite/Kintsugi/space/catalog.py`): the 206 registered solution parameters and the 17 keys
the matrix instruction converts to. Each gets exactly one role, and a parameter without one raises
`Unclassified`, so a parameter TensileLite adds fails a test until it is classified.

| Role | Count | Meaning |
|---|---:|---|
| searched parameter | 32 | Set by one of the searched parameters below |
| pinned | 174 | One value, with the reason: the registry's automatic value (29), a family kept at the generator's default (loop layout, cache modifiers, store path, dispatch mapping, Stream-K refinements, predicates), features of other request classes (MX, sparse, all-to-all), gfx1250-only features with no Origami profile (tensor data mover, GL2 prefetch), `GlobalSplitU = -1` and `ScheduleIterAlg` |
| excluded | 17 | Not a kernel choice: the target (`ISA`), a hand-written kernel name, debugging switches, the validation bypass, the band predicates the selection writes, and keys the generator writes from `MatrixInstruction` |

`python3 -m kintsugi.advisor.zeroshot.genes [--arch A --type L [--audit]]` prints the roles, the searched parameters a
target takes and the pin audit (below).

**Searched parameters.** `mi` marks matrix-instruction kernels, `mac` vector kernels.

| Searched parameter | Family | Parameter | Domain, from the catalog | Moves |
|---|---|---|---|---|
| `mi` | mi | `MatrixInstruction` shape | The shapes of TensileLite's tables for the type that the generator derives, the assembler accepts and Origami's profile knows | any other |
| `wt0`, `wt1` | mi | wave tile | Positive integers. The catalog lists no registry, so the generator and the kernel writer bound the tile per kernel | catalog `wave_tile`: half, −1, +1, double |
| `wg` | mi | wave group | Wave grids whose thread count the `WorkGroup` registry lists (up to 1,024 threads) | catalog `wave_group` |
| `tt0`, `tt1` | mac | `ThreadTile` | The registry's sides: 1–16, then 20–252 in steps of 4 | catalog `wave_tile` |
| `wg` | mac | `WorkGroup` thread grid | The registry's grids | catalog `wave_group` |
| `lsu` | both | `WorkGroup[2]` (`LocalSplitU`) | 1, 2, 4, 8, 16, 32, 64, 96, 128, 256 | adjacent |
| `du` | both | `DepthU` | 2–1,024 | catalog `scale`: ½, ¾, 1½, 2× |
| `pgr` | both | `PrefetchGlobalRead` | 0–16 | adjacent |
| `lds1` | mi | `1LDSBuffer` | 0, 1 | any other |
| `sk` | both | `StreamK` | 0, 3, 4, 5 | any other |
| `grvw` | both | `GlobalReadVectorWidthA/B` | mi: 0 (generator default, the widest legal) and 1, 2, 3, 4, 6, 8, 16, 32; mac: the explicit widths | adjacent |
| `vw` | mac | `VectorWidthA/B` | 1, 2, 3, 4, 6, 8 | adjacent |
| `gate` | mac | `AssertSizeGreaterThan` | 0, 1, 2, 4 macro tiles per side | adjacent |
| `dtl` | both | `DirectToLds` | 0, 1, 2, 3 | any other |
| `dtva`, `dtvb` | both | `DirectToVgprA`, `DirectToVgprB` | off, on | any other |
| `swap` | both | `SourceSwap` | off, on | any other |
| `subtile` | both | `UseSubtileImpl` | off, on | any other |
| `tlds` | both | `TransposeLDS` | −1 (automatic), 0, 1, 2 | any other |
| `ldstr` | both | `LDSTrInst` | off, on | any other |
| `dual` | both | `UseDualFMAC` | off, on | any other |

- `MatrixInstruction = [shape…, 1, wt0, wt1, wg0, wg1]`. A parameter set without `mi` uses the shape
  `choose_mode` found.
- `sk = 0` sets `GlobalSplitU = -1` (the runtime's automatic split); `sk` 3, 4 and 5 set `StreamK` (static
  grid, dynamic work queue, hybrid) and omit the split. Vector kernels also set `ScheduleIterAlg = 1`: the
  generator refuses its default there.
- `gate > 0` adds `AssertSizeGreaterThan = {0: gate·MT0 − 1, 1: gate·MT1 − 1}`, where MT = TT·WG.
- **`GlobalSplitU` is pinned to −1.** The runtime sizes the split to each request's grid and the
  device's compute units; a stored split is one value for every size a kernel serves. Origami's runtime
  ranking does not read a stored split. The vector roofline does, and prefers a fixed split above 32 at
  some sizes; that preference is not followed (see the pin audit below).

**Legality is TensileLite's call.** A candidate is legal when TensileLite derives it and its kernel
writer generates it. The assembler is asked about each feature value on the target (below). Kintsugi
adds no rule of its own and does not load candidates a second time.

- The written library is loaded by TensileLite's library loader, as before. A selected kernel the
  loader invalidates although TensileLite derived it (seen for some `DirectToVgprA` kernels) is a
  disagreement inside TensileLite: the library is written without it, the record names it
  (`withdrawn_by_loader`) and the selection check fails.

**What a target takes (`Space.probe`).** After `choose_mode`, `Synthesis.open_space`:

- gives every other matrix-instruction shape one verdict, in this order: TensileLite derives it, the
  assembler takes it, Origami's profile can rank it. A legal shape without a latency in Origami's
  profile is recorded as `unranked` and not searched: its kernels would have no score. Ranking such
  shapes is the scorer's decision.
- requests each value of each searched feature parameter (`sk`, `lsu`, `dtl`, `dtva`, `dtvb`, `swap`, `subtile`,
  `tlds`, `ldstr`, `dual`) on eight legal starting kernels spread over the grid of starting kernels. A value is searched
  when a kernel carries it and the assembler accepts such a kernel.
- requests a value no reference takes again on every legal starting kernel of the spread (a feature can need a deep
  loop or a wide tile), then beside the first value each other feature takes, on each other instruction
  shape, and on both together. A value taken that way is kept and given starting kernels with those companions: on
  gfx950 fp16 TN the subtile implementation is taken beside Stream-K on the 16×16×32 instruction.
- records a value as not taken only then, with TensileLite's reason: refused, silently dropped, the
  default's own kernel, or generated but refused by the assembler.
- marks a value `fragile` when the assembler takes some of its kernels and refuses others (TensileLite
  generates the subtile kernel of the 16×16×16 instruction with an operand the assembler refuses). Each
  candidate that carries a fragile value is then assembled, and refused if the assembler refuses it.
- records a pinned searched parameter's domain as the pinned value, without probing it.

| Target (NN) | Searched features | Not taken, in TensileLite's words |
|---|---|---|
| gfx1201 fp16 (mi) | `sk` 3/4/5, `dtva`, `dtvb`, `swap`, `tlds` 0/2, `ldstr`, `lsu` | `dtl`: "DirectToLds not supported on ISA"; `subtile` and `dual`: dropped; one usable shape |
| gfx1201 fp32 (mac) | `sk` 3/4/5, `dual`, `lsu` | `dtl`, `dtva`, `dtvb`: the generator raises `KeyError`; `swap`: the kernel writer raises; `ldstr`: "LDSTrInst + ExpandPointerSwap not supported"; `subtile`, `tlds`: dropped |
| gfx950 fp16 (mi) | four shapes, `sk` 3/4/5, `dtl` 1/2/3, `dtva`, `dtvb`, `swap`, `tlds` 0/2, `ldstr`, `lsu` 2/4 | `subtile`: "TLU=1 is not implemented for dtype H" in NN (taken in TN, see above); `dual`: dropped; three shapes legal but unranked, five refused |

**What a full-budget search selected** (CPU only, default 40 × 48 and four extra rounds, NN; model numbers,
not measurements; counted from each kernel's derived state, before the probe covered other shapes):

| | gfx1201 fp16 | gfx1201 fp32 | gfx950 fp16 |
|---|---:|---:|---:|
| Selected kernels | 133 | 9 | 145 |
| Unseen throughput loss, worst / p95 | 0.103 / 0.031 | 0.500 / 0.177 | 0.205 / 0.026 |
| Instruction shapes | 1 | none (vector) | 4 (49, 38, 42 and 16 kernels) |
| Stream-K 3 / 4 / 5 | 27 / 22 / 36 | 9 / 0 / 0 | 38 / 5 / 50 |
| `LocalSplitU` 2 / 4 | 10 / 1 | 0 | 8 / 0 |
| `DirectToLds` | not taken | not taken | 29 |
| `DirectToVgprA` / `B` | 12 / 1 | not taken | 0 / 0 |
| `SourceSwap` | 69 | not taken | 64 |
| `TransposeLDS` 0 / 2 (requested) | 6 / 32 | not taken | 7 / 8 |
| `LDSTrInst` (requested) | 14 | not taken | 54 |
| Dual-issue | not taken | 8 of 9 (one tile is 2 × 5, where the generator drops it) | not taken |
| Largest wave tile | 10 | none | 11 |
| Classes the model could not rank, by searched parameter | `ldstr` 214, `tlds` 174, `sk` 147, `lds1` 26, `dtva` 14 | `dual` 175, `sk` 125, `grvw` 21, `vw` 7 | `tlds` 144, `dtl` 142, `sk` 125, `ldstr` 82, `lds1` 11 |

For scale, the earlier hand-written searched parameters gave gfx1201 fp16 NN 149 kernels at 0.133 / 0.041 and fp32 NN
7 kernels at 0.783 / 0.573. The throughput loss reference is each run's own shortlist, so the figures show that
the wider space did not cost the search its footing, not that the libraries are faster. The fp32 build
with `UseDualFMAC = 0` holds the same nine kernels (same parameter sets and macro tiles) without the
dual-issue form.

**Pins are audited against the cost model.** `genes.audit_pins` sets the other registry values of each
pinned parameter on two legal kernels, each in a child process, and reports `refused`, `same kernel`,
`blind` (same utility at every size), `never better`, `better somewhere` or `crashed`. Where a registry
lists more than eight other values it tries a spread of eight (8 of the 1,026 `GlobalSplitU` values), so
the audit is sampled evidence about the model, not a sweep of the registry.

| Target (NN) | Pinned parameters, values tried | refused | same kernel | blind | never better | better somewhere |
|---|---|---:|---:|---:|---:|---|
| gfx1201 fp16 | 156, 737 | 202 | 229 | 268 | 38 | none |
| gfx950 fp16 | 157, 739 (before `LDSTrInst` was a searched parameter) | 200 | 230 | 256 | 52 | `LDSTrInst` on (2 %) |
| gfx1201 fp32 (roofline) | 157, 739 | 211 | 225 | 274 | 18 | `GlobalSplitU` above 32, `MaxOccupancy` 1; 3 crashed |

- The audit is why `TransposeLDS` and `LDSTrInst` are searched parameters: Origami ranked `TransposeLDS = 2` up to 8 %
  higher on gfx1201 and `LDSTrInst` 2 % higher on gfx950.
- The two roofline preferences are not followed (`genes.ROOFLINE_ONLY`): the roofline counts a fixed
  split above 32 as that many concurrent workgroups, and charges a compute unit's whole resident set to
  a one-tile launch. No measurement supports either.
- Tests fail if a pinned parameter the model reads gains a value Origami ranks higher on gfx1201 fp16,
  or the roofline prefers a pin outside that table on gfx1201 fp32.

**Cost-model coverage.** A test reads the scorer binding (`shared/origami/edit_delta/bindings.cpp`),
`scoring.runtime_fields` and `ExecutionPolicy.py` for every solution field they read, and requires each
to be a searched parameter, a pin with its own reason (`genes.MODEL_PINNED`), a field derived from such parameters
(`genes.MODEL_DERIVED`) or bookkeeping. A field the binding starts reading fails the test.

**MI starting kernels** (832 on gfx1201, unchanged):

- wt ∈ {1,2,4,8}² × 8 wave groups × du 16–256 × pgr 2: 640 starting kernels.
- 192 narrow-read starting kernels: wt ∈ {1,2}², du ∈ {16,32,64}, grvw ∈ {1,2}. A synthesis places them
  (`Synthesis.placed`) at the smallest depths of the grid that hold a call of its matrix instruction:
  an instruction that sums 128 of K per call derives nothing at 16, 32 or 64 ("LoopIters need to
  greater than 0"), so its narrow-read starting kernels sit at 128 and 256 (128 starting kernels). A narrow read is `grvw`
  elements of each operand, raised to a whole number of bytes (one 4-bit element becomes two),
  and it narrows a read width an MX rule pinned (`Synthesis.narrow_reads`). The floor of the
  size domain (§3.4) does not change what a starting kernel asks: it asks the starting kernels as the search does.
- A spread of at most 8 of the narrowest-read kernels the starting kernels derive is also asked for in every
  Stream-K mode the target takes: the mode set on the kernel as it is, and beside whatever the
  search space's probe, which ran on wide kernels, only took the mode beside
  (`Synthesis.narrow_forms`, `Space.beside`; `narrow_read_starting_kernels` in the record): M or N of 1 on a
  launch grid above the host's work-item limit needs a kernel that is both narrow and
  persistent, and the kernels that read the narrowest serve every such size.

**MAC starting kernels** (1,680, unchanged): tt ∈ {2,4,8,16}², 10 work groups, du ∈ {8,16,32}, grvw ∈ {1,4} with
vw = grvw, pgr 1. Size predicates apply only when min(tt) ≥ 8.

**Feature starting kernels.** Each searched feature value is then set on 32 legal starting kernels, spread evenly over them
(224 parameter sets for gfx1201 fp16, 160 of them legal). A feature with a preferred value (`dual`) is carried
by every starting kernel instead, and its other value gets starting kernels of its own.

**Why a read-width searched parameter exists.** The runtime predicate `LeadingFree0/1SizesGreaterOrEqual(GRVW)`
refuses a leading free size below the global read width, and the generator picks the widest. Without
narrow kernels, no WMMA kernel admitted M=1 (NN, NT) or N=1 (NT, TT). Run 3 had no solution for these
sizes.

**Why narrow kernels carry a predicate.** Origami's WMMA cost does not see GRVW, so a narrow copy of a
large tile **ties** with the wide one, and run 4 dispatched narrow copies at large sizes (fp8
2048×2048×128 at 0.25× of shipped). A narrow kernel now carries
`AssertAnySizeLessThan = {leading idx: 16 // max(bytes_a, bytes_b)}`, which confines it to sizes too
small for 16-byte reads.

**Why size predicates exist.** Origami's feasibility check rejects non-MI configs (apart from possible dot2 scores
at M < 3), and the runtime then launches the admitted kernel of highest tile intensity (§3.5). Run 4's fp32 library therefore ran one 128×64 kernel everywhere. A size predicate
keeps a large tile off sizes it would leave idle, so the runtime falls through to a smaller tile.

**Design rule.** Model blind spots are encoded as **runtime predicates**, not as selection heuristics.
The runtime then enforces the same restriction the selection assumed.

**Mutation** (`Space.mutate`).

- One searched parameter (probability 2/3) or two searched parameters (1/3) move, drawn uniformly from the searched parameters. Two draws
  can pick the same searched parameter, and an offspring can reproduce its parent.
- A searched parameter moves by its catalog policy (table above): `wave_tile`, `wave_group` and `scale` are the probe
  policies of `structural_parameters.json`; `adjacent` is the next lower or higher domain value.
- Every move also offers the next registry value on each side, so every value of a domain can be
  reached from the starting kernels (a test walks the moves over each registry).
- Wave tiles and wave groups have no table to end at. A move past what the target allows is refused by
  the generator or the kernel writer (the gfx1201 fp16 search above selected a 10-wide wave tile, the
  gfx950 one an 11-wide tile).
- Offspring are checked by the oracle; refused offspring are only counted. For scale, run 6 bf16 NN
  counted 1,083 legal and 845 refused parameter sets **including the starting kernels** (429 legal, 403 refused), so the
  initial search added 654 distinct legal kernels and 442 refusals. Its 2,694 generator derivations span
  the whole synthesis, including extra rounds.

**Kernels the cost model cannot tell apart** (`genes.BLIND_RULE`). Kernels whose latency, admission and
utility agree on every training size, with the same macro tile and occupancy, form one class.

- **The search uses the class's first-derived member.** Only that member enters the archive, the
  shortlist and the selection, so the search does not depend on which variants of a kernel exist.
- **The library holds the preferred member:** the one with the fewest searched feature parameters away from their
  preferred value. The swap is made on the training sizes, before the final test sample is evaluated,
  so that sample cannot change the library.
- **The preferred value is the generator's default, except for `dual`.** TensileLite's registry
  documents the dual-issue form as twice the FMA issue rate, so every starting kernel requests it and the generator
  keeps it where it applies (plain fp32 vector kernels with even thread tiles).
- Each record lists the classes whose members differ in a searched parameter (`genes.blind`). This is a prior, not a
  measurement.

**Required kernel parameters.** `StreamK` and `UseDualFMAC` can be pinned (§6.1).

- A `StreamK` pin shapes the search: the searched parameter is set on every candidate and frozen in mutation.
- A `UseDualFMAC` pin is on a searched parameter no cost model reads. It is set on every request and leaves the search
  as it is, so the build with `UseDualFMAC = 0` holds the kernels of the build without the pin, minus
  the dual-issue form (a test compares every selected parameter set).
- A kernel TensileLite derives without a pin is refused at admission.

**What the job records.** `search_space` in each `record_<layout>.json` (schema
`kintsugi.zero-shot-search-space/1`; `genes` and `kintsugi.zero-shot-genes/1` in a record written
before the names changed, which `names.py` reads as today's):
every searched parameter, the TensileLite fields it controls, its domain,
source rule, moves and probe verdicts; the pinned and excluded counts; the catalog and generator
fingerprints; `usage` (per feature value, how many legal and selected kernels requested it and how
many carry it as TensileLite derived them); and `blind`. The job
summary carries the searched parameters and the selected usage per library, and each kernel record its
`features`.

### 3.4 Shape sampling (`shapes.py`, `Synthesis.make_sizes`)

**Domain.** `shapes.domain(arch, label)` returns the limits for one library. The job stores them
in `sizes` and `selection_check.domain` in each frozen library record. The four intervals in `sizes.box`
give the maximum of each axis with the other three at one. To check a complete problem, call
`shapes.outside_reason(problem, sizes)`. It returns `None` for a fit and a reason otherwise.

**Sizes without a kernel** (`floor.py`, `Synthesis.kernel_floor`). The hipBLASLt API accepts
sizes that no kernel TensileLite derives for a library can serve, and such a size is outside
that library's domain. Two predicates of every kernel decide it: a leading free size is at least
the kernel's global read width (`LeadingFree0/1SizesGreaterOrEqual`), and the operands lie within
its 32-bit buffer offsets (`BufferLoadOffsetLimitCheck`, `BufferStoreOffsetLimitCheck`). Both only
grow with the read width, `DepthU` and the macro tile. Once the mode is chosen, the search space is
open and the starting kernels are placed, the synthesis asks the generator through the oracle of the problem
type the library is published with. No rule of the generator is copied and no size is listed by
hand. The floor is the least of the kernels derived in the requests recorded, not of every kernel
TensileLite could derive, and what it may claim is held to a standard:

- **E1.** Every exclusion rests on requests made of the generator. Each answer is kept with what
  was asked, and the record (`sizes.floor.evidence`) is written from them after the last
  request, whatever the order they were made in: the counts, the generator's refusal texts, and
  for a read that leaves sizes out the refusals of the widths below the least derived.
- **E2.** The requests, all of the oracle of the published type:
  - (a) starting kernels: every kernel the search starts from, as `Synthesis.add` asks it
    (`Synthesis.requests`);
  - (b) reads, of each operand, family by family: every registry width below the least the
    family derives, alone and, where no kernel derives it alone, beside every registry width of
    the other operand; on every kernel the family was tried on that derives, on its reference,
    on its smallest tile kernels (the first kernel derived of each of its smallest tile pairs,
    with the reads its request named) and, for an operand whose read bounds a size, on every
    kernel the family's narrow-read starting kernels are placed on;
  - (c) tiles, family by family, on its reference as the generator reads it by default (a
    vector parameter set names its reads: its reference is asked with its own): every pair of tile and
    group products from 1×1 up to the reference's (at least 4 a side) that is not above a pair
    already derived, in every factorization the search space admits; at the reference's depth
    and twice it, then, while none derives, at every depth of the lattice of starting kernels (16 to 256 in
    octaves for matrix-instruction kernels, 8 to 32 for vector ones) and every registry depth
    below it; at each as it is, then, while none derives, with the family's least reads that
    are narrower than its kernels read unasked, each alone and both together;
  - (d) depth, family by family: the powers of two below the least it derives, on the starting-kernel
    lattice of tiles (with the smallest groups the search space admits and the reference's, at
    every prefetch the starting kernels carry and at the reference's), until one derives; then every
    registry depth below the least, on the smallest tile kernels as they were asked, the
    reference and the lattice kernel found, and on the first of them with the reads of (c),
    until one derives;
  - (e) buffers, on the kernels of (b) but the starting kernels': `BufferLoad` off on the kernel at each
    `PrefetchGlobalRead` of 0, 1 and 2; `BufferStore` off on the kernel as it splits, with
    `GlobalSplitU` 1, and as a persistent kernel. Six requests a kernel, all of them made;
  - (f) families: every instruction shape of the generator's tables for the types, ranked by
    the search or not, on its probe kernel, the one an MX plan assembled and the others the
    coverage probe tries (`Synthesis.floor_families`). The assembler is asked of those that
    derive, in that order, until it takes one. A shape is no family only when the first
    refusal is the tables' or, by the assembler, of the instruction itself, or when none of
    its kernels derives and assembles.

  A request contains the parameter values after the library's pins have been applied. What a pass names beyond
  a parameter set is set after them: a read, a buffer off, and the split of 1 beside flat stores. A
  kernel derived so may not carry a pin; it counts all the same, which can only lower the
  floor. The prefetch of a flat-load request and the persistent mode of a flat-store request
  are searched parameters of the parameter set asked, and follow the pins like any searched parameter. (b) to (e) ask by what was
  derived so far: they are run again until a round makes no request that was not made before,
  so each list is whole for the kernels the floor is built from (`evidence.rounds`). Should
  that take more than 8 rounds, nothing is claimed of reads, tiles and depth.
- **E3.** An enumeration that runs out of its request budget claims nothing of its field (a 1×1
  tile, a read of one element). A floor asked before the starting kernels are placed claims nothing of
  reads, tiles and depth (`evidence.unclaimed`); a synthesis places them first. The least read
  of an operand is claimed only where a family that was asked for its reads attains it.
- **E4.** One collection. The kernels these requests derive count with every kernel the
  search's oracle and the floor's had derived before, for whoever asked (the mode probes and
  the probes of the search space, which an oracle keeps): a kernel of the search's type
  is not one of the published type, and counting it can only lower the floor. They join once
  the floor's own requests have settled, each held against the floor of those requests, and
  the passes run again where one joins (`evidence.derived_before`). The floor kernels are
  built once, from all of them, after the last request, and no floor is returned that is above
  one of them. The selection check (§3.10) holds every kernel the two oracles derive afterwards,
  scored or not, and every kernel the library publishes against the floor: one that asserts
  less than every floor kernel fails it, and the job reports what the floor leaves out as
  unverified (§3.1). The domain is not widened: its four samples were drawn before the search
  started, so a domain widened afterwards would hold sizes none of them tried. A derivation is
  judged by itself, at both times: it is no kernel when it is below the floor and the
  assembler refuses it, and the first 300 characters of each such refusal are kept with the
  kernel's fields (`derived_before.left_out`, a note of the record). Only a shape whose
  instruction the assembler does not have is none by its name (`evidence.unbuilt`). What the
  library publishes is a kernel.
- **E5.** A library published as another problem type than the floor was asked of fails the
  same way: nothing was asked of that type. The two types are compared by their resolved
  fields (`evidence.asked_type`), not by their names.

The limit is part of the standard: a kernel TensileLite derives only for a combination of searched parameters
outside E2 (a tile at a depth that is neither on the lattice of starting kernels nor below it, a read on a
kernel no family was tried on and no starting kernel is placed on, a starting kernel that derives only for
reads the search does not ask) is not excluded by evidence, and E4 fails the selection check when
a search derives it. Asking each smaller tile at every registry depth instead would cost 42,000
to 160,000 requests for a library of a 4-bit type, which every synthesis would pay. The search
pays nothing for its starting kernels a second time, because the oracle keeps each answer, except in a
build with required epilogue features (§6.1): its floor is asked of the planned published type,
and its search derives the starting kernels again under its own.

The floor is a short list of floor kernels in `sizes.floor.kernels`: for each kernel family its
shallowest loop with every macro tile derived for it, kept minimal (TensileLite derives a 16×32
and a 32×16 tile and no 16×16 one for some libraries). All carry the buffer flags and, where a
read bounds a size, the least read of all families; each family's own least reads are in
`evidence.families[].reads`. `evidence.<buffer>.without` says whether the published type's own
oracle derived a kernel without the buffer (`Synthesis.derives_without`); the flag of the floor
kernels is also off for such a kernel of the search's type. A kernel family is an instruction
shape. A size only a shape Origami cannot rank serves stays in the domain and shows as
uncovered, and the evidence names the family with what the search made of the shape
(`unsearched`: the verdict of the open search space, else of the mode probe, which
`choose_mode` keeps); the shapes that are no family are in `evidence.discarded` with the
refusals. A vector library has the one family of its starting kernels. Where TensileLite derives a
matrix-instruction shape for its type, the vector kernels do not bound those kernels: no floor
is claimed, and a note of the record says so. A matrix-instruction library whose type also has
vector kernels: those an oracle derived (a synthesis probes 24 of them) are kernels of the type
and count, as a family of their own, so the floor is at or below them; that family is not
enumerated.

A size is outside only when **every** floor kernel refuses it: every kernel derived in the
recorded requests asserts at least as much as one of them, so none of those serves such a
size. The narrowest read of an operand whose
leading size is free raises that axis's lower bound in `sizes.box`, and nothing else of the box
moves: its upper ends stay those of the domain without the floor (`shapes.unfloored`), also
under the caps of the evaluation sizes (`shapes.capped`). Projected through the floor they would cut off
sizes a kernel serves, such as K = 0 beside a raised N. `shapes.outside_reason` then answers
`no kernel: <predicate>` from the recorded JSON alone, for the packed size, with the one
implementation of the predicates (`models.runtime_predicates`). A domain with a floor refuses
what the same domain without it refuses, for the same reason (a size above an upper end of the
box, or past the API's index limits, has the box's reason), and what every floor kernel refuses,
and nothing else. In the prime stratum a floor that raises no least size above 2 changes
nothing: 2 is the least prime, so every side keeps the stratum's common ceiling
(⌊√(8 × budget / (bits_A + bits_B + bits_D))⌋, the side of a cube that fills the memory budget,
at most 16,383) and the draws of the random generator, as in a domain without a floor. Where a
least size is above 2, the primes are drawn one side after another, each from its least size up
to where its side ends beside the primes already drawn and the least primes of the sides still
to come (at most 16,383 for a side whose least size is above 2, the common ceiling for
another), so every triple fits whenever the least one does.
`sizes.floor.no_kernel` lists the sizes left
out in plain words: a leading size below the narrowest read, and the one offset condition the
domain applies (every floor kernel fails a 32-bit buffer offset check, the load of A or B or the
store of D). Each entry has its rule, TensileLite's own words for why no kernel asserts less,
and `api: accepted`. `sizes.floor.evidence` holds what was asked and what was refused.

With required epilogue features the published type is the search's type plus the patterns shipped
logic carries (§6.1): TensileLite refuses a kernel without buffer loads for a bias. A library
without a legal reference kernel has no floor. A floor that asserts nothing leaves the domain as
it was, key for key, and every sample with it. The floor is built before the search and does
not read what the search then finds. The selection check tests the other direction (§3.10): a
kernel no floor kernel bounds field by field is listed in `selection_check.floor_breaches` and
fails the selection check, and so does a library published as another type than the floor was
asked of. The failed selection check says that the
sizes left out may have a kernel.

The log-uniform draws use positive M, N, K and batch. K = 0 is inside the domain as the
`epilogue_only` stratum: the argument checks in `rocblaslt_mat_utils.hpp` state that it is no
quick return, so the runtime still selects a kernel to apply beta, bias and activation. The
record names it in `sizes.epilogue_only`. M = 0 and batch = 0 return before a kernel is selected
and stay outside. The same checks leave N = 0 to grouped GEMM. A plain GEMM with N = 0 has an
empty output and is not sampled. In
[`hipblasLtMatrixLayoutAttribute_t`](../../library/include/hipblaslt/hipblaslt.h), the layout
accepts 64-bit dimensions but kernels receive unsigned 32-bit M, N, K and leading dimensions.
The batch count is a signed 32-bit integer. For batch above one, each packed stride (MK, KN,
MN) must also fit an unsigned 32-bit index. A single matrix never uses those strides.

**Device memory.** For packed A, B and D with C aliasing D, the sum below must fit
`sizes.memory.budget_bytes`. The bit widths come from the problem's storage types. Rounding each
allocation up to a byte keeps packed 4- and 6-bit operands in the calculation.

```
ceil(batch × M × K × bits_A / 8)
+ ceil(batch × K × N × bits_B / 8)
+ ceil(batch × M × N × bits_D / 8)
```

The budget is the device memory the scorer's profile reports (`totalGlobalMem`), or the bytes an
operator sets in `KINTSUGI_OPERAND_BUDGET_BYTES` before synthesis. The setting must be a positive
number and cannot exceed a reported capacity. No budget is assumed: when the profile reports no
device memory and the setting is absent, `shapes.domain` raises an error that names both, and
every library of the job fails with it. The scorer module built from this tree reports no device
memory, so the setting is required ([the runbook][runbook]). The record includes the source, budget, bit
widths and allocation rule. Neither source measures the target's free memory.

**Sampling.** Scrambled, seeded Sobol points propose M, N, K and batch. Each coordinate maps to
`round(exp(log(lo) + u × (log(hi) − log(lo))))`, giving each octave equal weight before rounding.
`lo` and `hi` are the ends of the axis in `sizes.box`, but beside a floor `hi` is where the axis
ends with the other sizes at their least: the box keeps the upper ends of the domain without the
floor, which those least sizes may not reach. A domain with a floor whose least size does not
fit (only its epilogues do) has no such draw.
The sampler rejects proposals outside the joint limits. Acceptance and deduplication change the
marginal distribution of each axis.

The training set adds up to 32 draws per boundary stratum. The Halton sequences are also
scrambled and seeded. The table shows proposal ranges before the joint limits. A stratum whose
lower bounds already exceed a limit appears in `sizes.excluded_strata` with its reason. When
only some tiny values fit, the record names the first excluded value. A stratum whose lower
corner is below the least size a kernel reads is drawn from that size instead (the primes of
`prime` from the first prime at or above it), and a tiny value below it is named (`tiny_n = 1`)
and passed over: the stratum keeps its count on the other values.
If the first value left is itself excluded, the tail is named from it (`tiny_n >= 4`) and not as
the whole stratum, because the values passed over have their own reason. Where the corner a
stratum starts at beside the floor exceeds a limit that the stratum's own corner fits without
the floor, the floor alone keeps the stratum out, and its recorded reason is the floor's
(`no kernel: <predicate>`), not the limit's. Beside a floor the `epilogue_only` stratum is
judged, and its ranges are taken, at K = 0, where its sizes are: A and B are empty there, so it
reaches sizes that the least positive size beside a raised M or N would cut off.

| Strata | Proposed sizes |
|---|---|
| `tiny_m`, `tiny_n` | Fix the named dimension at each of 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33 in turn. Draw the others from 64 to 32,768 and batch up to the compute-unit count |
| `prime`, `unaligned` | Seeded random primes below 16,384 on all three dimensions at batch one, or odd dimensions from 65 to 16,383 with batch up to the compute-unit count |
| `long_k`, `short_k` | M, N up to 1,024 with K from 8,192 to 65,536, or M, N from 1,024 to 32,768 with K up to 128. Batch up to the compute-unit count |
| `skinny_m`, `skinny_n` | One output dimension up to 64, the other from 2,048 to 32,768, K from 256 to 16,384 and batch up to the compute-unit count |
| `large_square` | M = N = s from 2,048 to 16,384 and K between ⌊s/2⌋ and ⌊3s/2⌋ at batch one |
| `large_<axes>` (15) | One stratum for every non-empty set of large axes (M or N above 32,768, K above 65,536, batch above one), from `large_m` to `large_m_n_k_batch`. The named axes range up to their limits. The others stay at most 128, with batch one |
| `batch_saturation` | Batch from `N_CU − 1` to `N_CU + 1` with M, N up to 128 and variable K |
| `epilogue_only` | K = 0 with M, N up to 32,768 and batch up to the compute-unit count |

`shapes.LARGE` derives the 15 mixes from the axis list, and a test enumerates the same sets
independently, so a mix cannot go missing unnoticed. Local refinement of a size above the limit may step K down
to zero.

**Splits.** Sizes are deduplicated by (M, N, K, batch) after rounding. The counts below precede
deduplication and exclusion.

| Split | Proposals and seed | Use |
|---|---|---|
| train | 512 Sobol at `seed` plus boundary strata | Selection; it grows by the failing sizes fed back |
| unseen | 1,024 Sobol at `seed + 7919`, excluding train | The verdict and stopping; never selection |
| routing | 512 Sobol at `seed + 31337`, excluding the preceding splits | MAC route and band count |
| final test | 1,024 Sobol at `seed + 1000003`, excluding the preceding splits | One evaluation after the rounds stop (§3.10) |
| worst-case | 4,096 Sobol at `seed + 104729 + len(train)` plus local refinements on all four axes, excluding unseen, routing and final test | The worst-case search (§3.9) |

The four fixed splits come from one builder, `synth.split_sizes(seed, domain)`. The record stores
their tuples in `sizes.splits` in the order given by `sizes.axes`. Each round stores its dense
and local search points in `worst_case_sizes` and the actual additions to train in
`feedback_sizes`. The search also logs every size it gives the scorer. Sizes scored outside the
splits and rounds, today the 1,024³ mode probe of §3.2, go to `sizes.probes`. A search that stops
on an error leaves the sizes it had scored in `sizes.observed` of its failed record. When
drawing fresh evaluation sizes, Kintsugi excludes these recorded sizes and never rebuilds a split from a seed (§6). The
unseen statistics remain conditional on shortlist serviceability and repeated stopping
decisions. They describe the sampled problems, with no claim about deployment frequencies.

**Regimes.** The MAP-Elites niches, selection groups and per-regime rows of the selection check use four labels.

- Aspect is `tall` when log₂(M/N) > 2, `wide` below −2 and `balanced` otherwise.
- Intensity is 2 × M × N × K × batch divided by operand bytes. It is `memory` below one quarter of
  the device ridge (peak throughput divided by memory bandwidth), `compute` at or above the ridge
  and `mixed` in between.
- The batch class is `single` or `batched`.
- The grid is `saturated` when ⌈M/128⌉ × ⌈N/128⌉ × batch reaches the scorer profile's compute-unit
  count (`N_CU`) and `starved` below it.

**Launch grid.** Batch and large M or N multiply the work groups of a launch. TensileLite
attaches the `LaunchLimits` task predicate to every kernel that is not persistent: threads ×
⌈M/tile₀⌉ × ⌈N/tile₁⌉ × batch may not exceed 2³² − 1, and a cluster launch has at most 65,535
clusters in y and z. The Prediction library evaluates task predicates only under uniform
summation order, the handle's default except on gfx11xx, gfx120x and gfx942. The dispatch replay
(§3.5) follows that selection through `launch.py`:

- With the order on, a kernel over the limit is passed over, as at run time. A size left with
  no kernel counts as uncovered.
- With the order off, the runtime selects the kernel, so the replay does too. The launch guard
  of the solution adapter then refuses a grid it folds into one dimension (every kernel the
  search builds) above the same work-item count, and a cluster grid above the cluster limit.
  The selection gets no credit: the size counts as unserved by the set, or as uncovered when
  no kernel of the shortlist can launch there. For any other grid the outcome is the host's,
  and the pair is only counted.
- With the order on, a cluster kernel with an automatic split needs the host's split to
  decide. Such a pair is not admitted, is counted as `unresolved`, and fails the selection check.

Kintsugi adds no check of its own here. It follows what the host selects and launches, and a
size that only a persistent kernel can launch stays a failing size until the search finds one.
`host_launch` in each record holds the policy, its source and the four counts. Tests pin the
limits, the predicate list, the launch guard and the architecture default to their TensileLite
and hipBLASLt sources.

**Challenge.** After freeze verification, each library draws from its recorded domain inside
the caps: `max_mnk` bounds batch × M × N × K and `max_elements` bounds batch × (MK + KN + MN).
The samplers condition on the caps, so no draw is discarded afterwards. The draw of fresh evaluation sizes excludes
every size any search of the job gave its scorer: the recorded splits, probes, adaptive feedback
and worst-case searches, and the observed sizes of a search that failed. A library with no
record in the freeze, or a record without its sizes, has an unknown history. The draw then
refuses, because no size can be shown independent of that search.

`sizes.json` holds two samples, each case tagged. A `fresh` case is independent: no search of
the job scored it. A `known_failing` case is a diagnostic: a size the library's last round reported
above the throughput-loss limit, without a kernel or without a model score, and that the search did
not train on, listed only when it lies inside the caps. A known failing size is never a
fresh case, and the evaluation summarizes the two samples apart. The
`kintsugi.challenge-manifest/4` manifest counts both samples per pair (`pairs`) and over all pairs
(`samples`), and reports per pair how many known failing sizes were recorded and kept
(`known_failing_sizes`). Its `strata` entry reports, for every
pair and stratum, the fresh draws requested and made, those dropped as duplicates or reserved,
those kept, and the reason for a stratum the domain or a cap makes infeasible. With the default
caps `large_m_n`, `large_m_k` and `large_n_k` are infeasible, because one operand alone has more
than 2³⁰ elements there. Raise `max_elements` to draw them. A pair with no fresh case
prevents the draw.
For a library whose floor is not verified (§3.10), each reason in `strata` that is the floor's
(`no kernel: ...`) starts with `unverified: `, and the manifest names the library with why its
floor is not verified under `unverified_floors`, a key only such a job has: what that floor
leaves out was not drawn and may have a kernel.

The set is published by one directory rename. Every later call recomputes the manifest and the
ordered sizes from the freeze and returns the stored set only if both are identical, so an edited
subset with matching counts and digest is refused, and a concurrent call returns the first set.

**Reproducibility.** The default search seed is `20261225`. With the same profile, memory budget,
TensileLite, Origami build, Python dependencies and worker count, the ordered parameter sets and selections
repeat. Solution UIDs include time and 24 random bits, so file hashes and the seed of the evaluation sizes derived
from them can change between builds.

Whether two frozen jobs are the same build is therefore not a comparison of bytes.
`python -m kintsugi.advisor.zeroshot.identity JOB_A JOB_B` (`identity.py`) answers it. It prints
`identical: DIGEST` and exits 0, or prints `different: ...` with the libraries and places that differ and
exits 1; it exits 2 when a job cannot be read or anything else in it fails. (Python itself exits 1 when it
cannot import the package: read the first word of the output, not the status alone.) Its JSON output is
valid JSON: a number that JSON cannot hold is written as `{"<non-finite>": "nan"}`.

After the result the command prints `guard policy: equal`, or `guard policy: differs` with both recorded
values of every place that differs, a list of roots whole, in its order and with its repeats
(`guard_policy` in the JSON output). The guard policy of a job's session is the roots it
allowed and denied, the path of its audit file and the number of denied roots in both copies of the
provenance. These are not results of the build: they name the job's own directory and whatever stood
beside it. So they are not in a view or its digest; they are compared as recorded, with nothing
normalized, and two builds in two directories normally say `differs` (their own paths). The line is
information for the operator: that two jobs are the same build is what `identical` states, and neither
the digest nor the exit status depends on the guard policy. Two jobs whose sessions denied different roots
can be `identical`, with exit status 0.

It compares what two verified freezes seal and attests neither job: a job that someone with the build's
user id edited and sealed again verifies, and the tool then compares the edited job. Both freezes must
verify. The tool has one reader and makes the checks of the freeze itself, on bytes it reads once each.
It opens the job's directory once, by the name it is given, and pins it as a descriptor; no other path is
walked, before or after, and how the kernel spells the opened directory is read from the descriptor
(`/proc/thread-self/fd`; the tool needs that file system, and refuses a job where it cannot read it). It
looks up every name and reads every byte through descriptors below that root: a directory is opened from
a descriptor above it without following a link, a file likewise and without waiting for the writer of a
pipe, and what was opened must be a regular file.
"Verified", in the tool's answer, means that the freeze's rules hold for the bytes it read through its
pinned descriptors: the mark, the record's digest, the list, the sha256 of every sealed file, and no
logic file or record that is not sealed. The product's own check is `freeze.verify`, which reads by path;
the tool does not call it.
A link is never looked through, not even to see what it leads to: a link in place of a sealed file, of a
directory on the way to one, or anywhere at the top of the job (the transport of a multi-host job apart,
which is not looked into) is a refusal, and what a name stands for is asked of its directory's descriptor
without following.
Case-sensitive lookups are required. The reader refuses detected aliases, including either literal glob
name. Selective case folding can escape the probe, and the reader can return a digest on such a
filesystem. In detail: the freeze's check finds the two names it writes out in a pattern (the form rows,
the `audit` directory) by a lookup under one Python and among the listed spellings under another, so
where one of them answers without being listed the result of that check can depend on the interpreter: an
unsealed `Coverage-forms.json` is a record too many for one and of no concern to the other. It need not:
a job whose `audit` directory is spelled `Audit` and holds no audits misses the same sealed audits for both.
The tool therefore asks the job's directory for every fixed name that it or the freeze's check looks up
there (the mark, the freeze record, the list, the job record, `scope.json`, the form rows and `audit`),
as it is written, and for the mark and the freeze record in two other spellings each (a directory that
ignores case for every name lists one of them at most). A name that answers without being listed is an
alias, and the job is refused (exit status 2): lookups must agree exactly with the listed spellings.
The refusal says which name answered and states that requirement. How the directory comes to answer is
not known to the tool: case folding and Unicode compatibility normalization are two ways. The refusal
ends with the case the requirement guards against, as an example and in its first words: a job spells a
pattern name another way,
`its directory answers to names it does not list (case-insensitive lookups)`, and the freeze's own check
differs between interpreters there. That is said of the example. It is the refused job's own case only
where a pattern name is what answered: the mark, the freeze record, the list and the job record the
freeze's check looks up as the tool does, and `scope.json` it does not read.
In a directory that passes, each of those fixed names answers only if it is listed, so a lookup and a
match against the listing are one question. The probe asks for these names and no others. Aliases
outside the probe can go undetected. A job that passes the remaining checks can yield a digest or an
identical comparison. Not every such job passes them: if a sealed `b/kernel.yaml` still answers but the
listing spells its directory `wide-b`, the path `wide-b/kernel.yaml` that the listing yields is not in
the frozen list, and the job is refused. The names of sealed files come from the list and the records;
the tool and the freeze's check both look them up and both match the patterns against listings, so the
two answer alike there. `scope.json` is read by the tool alone.
A tree that only a reader by path cannot examine is refused where the tool can see the
reason: a file it reads, a directory, or a name with a logic suffix, whose path below the job's directory
would be too long for a path (the freeze's check lists every directory, and asks about every such name,
by its path), and such a name that cannot be examined. Any other such tree is outside what the tool
decides.
What the reader establishes is this: every byte it compares was read through descriptors below the root
it pinned, and those are the bytes it verified; and each directory is one directory for the whole view:
it is opened once, and what is listed in it and what is read from it come through that one descriptor.
It establishes no more. The directories are opened one after another, so a job that someone changes while
the tool reads it can yield a verified collection of bytes that never stood there together: the tool
compares jobs at rest. At its peak the reader holds one descriptor for the job; one for each directory
that holds a listed logic file and for each directory above it, until it has been listed; one for each
top directory that holds a record or an audit, from its listing on; one for each directory on the way
down in which something is left to examine; and two more, for the directory it lists and for the listing
or the file it reads. A directory is released before the last thing in it that needs it is entered.
A job with more of these than the process may hold descriptors is refused (exit status 2), like every
other job the tool cannot read. The tool never waits for the writer of a pipe; it asks the kernel for
every name, so a file system that does not answer makes it wait like any other program.
A job's rows, records, freeze entries, logic files and audits must account for each other one to one,
with the hashes the job states for them: an audit that no record lists, a helper without a sealed clean
audit of its own, a manifest that is not the sealed files, or a `scope.json` that is not the sealed scope
is refused. A job with a `shards/` directory needs the freeze of the multi-host build, which leaves that
directory out.

A job is read against the build directory its record states (`out_dir`), wherever it is read from: a
copied or linked job has the view of the job it is a copy of, and no path is rewritten because it begins
with the directory the job is read from.

The job record, every library record, the scope, the coverage check's form rows and the freeze record are compared
as parsed JSON. Every published logic file is compared as text, line by line: TensileLite's loader and
PyYAML read some scalars differently, so nothing in it is read as a number or a string. Each Solution UID
is first replaced by its order of first appearance in the job's planned library order, in logic files,
records and the freeze record alike, so which row names which kernel is compared. A UID is taken as
TensileLite decodes it, so two spellings of one UID are one UID; in a logic file each solution must hold
its UID once, as one scalar on one line after its key.

Only what the table `identity.RUN_DEPENDENT` lists, each entry with its reason, is normalized:

- wall and CPU times, memory, process ids and counts, worker and CPU counts, what discovery cost the
  process that produced it, and the hashes of files that hold UIDs or times (each hash is checked
  against the sealed bytes first);
- the helper rows of a library's audit and the time prefix of log lines (a signed time: the wall clock
  can be set back between its two readings);
- the last output lines kept of the build check (`tail`): of them only the counts are compared (`Total`,
  `Keep`, `Reject`; a count that the six kept lines no longer hold is the one the check recorded).
  Progress output in any format, warnings and every other line of the tail are left out: which of them
  are among the six kept lines follows the load of the machine, so such a line there alone cannot
  change the result. The check's other fields are compared one by one: exit status, counts, chip-id
  failures, status, command, and the lines in which the checker names what it rejects (`rejections`,
  with the number of lines left out). Those lines are kept so that they do not follow the run: without
  progress output, with `FILE` for the checked file and `UID` for a Solution UID;
- the hosts of a multi-host build;
- the job directory's path in the fields a build writes the paths of its own files to (`out_dir`, a
  library's `logic_file`, the audit directory and a worker's audit file): the directory itself or a path
  inside it that is spelled without `.`, `..` or an empty component. In errors and log lines the path is
  replaced wherever it stands between path boundaries, if the whole path there is spelled that way, and
  in them the random name of the directory a library was checked in and the index and process id of a
  helper. Every other text stays as recorded, also where it begins with the job's path: a note, the
  request, the path of an external executable such as the scorer;
- the job's own summary of its rows' errors (it must be the rows' errors, which are compared);
- the session's guard policy, which is left out and reported apart (above).

Derivation and scorer-call counters, stage names, provenance, search settings, the thread policy and the
selection check stay. The contents of `audit/`, the guard rules of the workers among them, follow the process
layout and are not compared. A path or diagnostic that holds the tool's placeholder `<job>` is refused. A
library whose minimum-cover solve stopped on its time limit (§3.8) is listed apart: what such a solve
reports depends on the load of the machine in any build, and it is still compared. With one job the
command prints the digest of its view.

`kintsugi_job_identity` (§8.2) gives the same digest for a job of its session and the same comparison
for two of them, from the same functions. Jobs of two sessions are compared by their digests, or with
the command.

### 3.5 Scoring: Origami, roofline and runtime dispatch

**Ideal time and utility** (`models.ideal_us`, `Synthesis._utility`):

```
flops(x)    = 2·m·n·k·batch
bytes(x)    = (m·k·|a| + k·n·|b| + m·n·|d|)·batch
ideal_us(x) = max(flops/peak, bytes/HBM)·1e6 + launch_us
u(k, x)     = ideal_us(x) / L(k, x)        (0 if k's predicates refuse x or L is not finite)
```

u is the fraction of the size's own roofline that the model predicts the kernel reaches. Raw u is **not
clamped** and can exceed 1 where the two models disagree; only the shortlist normalization in §3.7 bounds
efficiency by 1.

**Device profiles.** A ranking runs on a *profile*: Origami's hardware table for the architecture,
built by Origami's own factory from a *device record* (`scoring.profile`, the binding's
`make_hardware`). Nothing in the binding or in Python lists architectures; the scorer reports the ones
Origami names (`architectures`, 14 today) and builds any of them from a record:

| Record kind | Fields | Origami factory | Claim |
|---|---|---|---|
| `properties` | What HIP and a hipBLASLt handle report for the device: `multiProcessorCount` (WGPs on RDNA; the physical count where HIP has it), `sharedMemPerBlock`, `regsPerBlock`, `l2CacheSize`, `clockRate`, `memoryClockRate`, `numXccs`, `pciChipId`, `uniformSummationOrder` | `hardware_t::get_hardware_for_properties`, the runtime's path (`HipHardware.cpp`) | The runtime's own profile (`device_profile.status = matches_runtime`) |
| `nominal` | `compute_units`, `lds_capacity`, `rf_capacity`, `l2_capacity`, `compute_clock_khz`, `uniformSummationOrder` | `hardware_t::get_hardware_for_arch` | A model without a device; it does not claim to be the runtime's (`status = nominal`) |

The device's variants are the record's: the CU count, the XCC count, and the PCI chip id that selects
gfx950's memory row; the gfx1250 part follows the WGP count inside Origami. A record that does not give
a usable device is refused, with the field named: a count, capacity or clock that is missing, zero,
negative or out of range; more XCDs than compute units; a `properties` record that leaves out
`numXccs` or `pciChipId` (each is a number, or `null` where HIP reports none); and a `properties`
record without a PCI chip id on an architecture whose runtime hardware is built from it (TensileLite's
`supportsChipIdPredicate`). A job's record comes from `KINTSUGI_DEVICE_PROPERTIES` (a JSON file of
records; exactly one for the architecture) or, without it, from the scorer's reference records
(`shared/origami/edit_delta/devices.json`, embedded in the module). Reference records exist only where
the values are on record: device properties for gfx1201 (64 CUs, 64 KiB LDS, 8 MiB L2, 2.4 GHz core,
1.258 GHz memory), nominal values for gfx942, gfx950, gfx1201, gfx1250, gfx1150, gfx1151 and gfx1170.
The other architectures have no reference record and the probe says so by name; they are scored once a
record is
supplied. The job records the record, its hash, the derived hardware and the launch policy under
`provenance.scorer.probe.device_profile`, and the driver hands that record and policy to every
synthesis worker and to the replay of the kernel selection (`options.profile`), so one job ranks on one profile whatever
the environment of a later process. The coverage cache key includes the profile's hash.

**Constants.** Synthesis takes the roofline's limits (`ideal_us` and the MAC model) from the job's
profile (`models.hardware_from_origami`): each type class's fastest matrix instruction on every CU at
the profile's clock, a memory rate of `mem3_perf_ratio × compute_clock_ghz` GB/s (the rate Origami's
cycle model charges), and the record's LDS. On the gfx1201 reference record that is 64 CUs, 2.4 GHz,
885.2 GB/s and 157.3 TFLOP/s for f16. The advisor's nominal rows (`models.HARDWARE`; gfx1201: 64 CUs,
2.97 GHz, 644.6 GB/s, 4 µs launch) serve `advise` and the roofline backend; a test pins each row's
compute units to the reference record and its peaks to Origami's instruction table, and
`models.hardware` falls back to the profile for an architecture without a row.

fp64 uses an assumed peak of fp32/32. Complex types fall into the f32 peak bucket by element width and
have no explicit native mapping; treat them as exploratory.

**MI latency L.** This is Origami's runtime ranking latency from the `rank_latency` binding: build the
config, check LDS, run `gemm::compute_total_latency`, then convert cycles to µs.

**[changed by `4cf41d5`]** The first binding scored on Origami's *nominal* profile (128 KiB LDS,
2.97 GHz) with the edit scorer's config. The runtime instead ranks the config from `makeOrigamiConfig`
(k-split-aware grid, workspace, per-tile extra-iteration fields) on a `hipDeviceProp_t`-based profile.

On run 6's frozen libraries the CPU-predicted pick differed from the GPU-launched kernel in **66 of 364**
MI cases. The binding now has:

- one `make_hardware(arch, device)` for every entry point, over the two record kinds above;
- an internal `make_runtime_config()` helper that fills `makeOrigamiConfig`'s fields from a *loader
  record*: the kernel's size mapping under the names the host's serialization gives it
  (`Serialization/ContractionSolution.hpp`), plus the solution's library index and the
  `perTileExtraIters` flag the loader adds. `scoring.loader_record` builds it with TensileLite's own
  conversion (`Contractions.SizeMapping.FromOriginalState`), so derived values such as a
  space-filling kernel's work-group mapping are the loader's. A test pins the names and which are
  required to the serialization header and to `makeOrigamiConfig`;
- the launch policy the runtime passes into ranking with the problem (`PredictionLibrary.hpp`), set
  on the profile;
- the Python entry points `profile`, `rank_latency`, `rank_order` (calls `origami::rank_configs`),
  `rank_picks`, `selection_refusals`, `selection_tokens`, `data_types`, `rank_inputs` and
  `RANK_PARITY = 5`.

`scoring.native_module` loads the first sorted `_origami_edit_delta*.so` beside the `KINTSUGI_SCORER`
executable and refuses it unless `RANK_PARITY ≥ 5` and the profile and type-table entry points exist
(finding M7).
`scoring.probe_native` builds the architecture's profile and ranks one kernel of the first matrix
instruction the profile lists, requiring status `ok` and `mi_known`. Its `detail` is the reason for
that architecture: no scorer, an older module, a name Origami does not have, no device record, a
record Origami cannot build, or no instruction. It never compares rankings.

**Launch policy.** The policy is part of the native profile, so the installed package needs no data
file of its own and the binding and Python cannot disagree:

| Field | Default | Source |
|---|---|---|
| `uniform_summation_order` | the record's `uniformSummationOrder`: what a new handle reports on that device (on, except where the architecture name contains `gfx11`, `gfx120` or `gfx942`) | `handle.h`, the `_rocblaslt_handle` constructor in `handle.cpp`; a test holds every reference record to that rule |
| `num_cus` | 0 (every CU) | `handle.h` `sm_count_target` |
| `stream_k_scheduling_mode` | 0 | `ContractionProblem.hpp` |
| `contention_unknown` | derived: scheduling mode 2 with no CU target | `ContractionProblem.hpp` `cuContentionUnknown` |

A caller may state another policy (`scoring.profile(..., policy=...)`); the job records the one used.
The summation-order flag reaches Origami's latency (Stream-K grids) through the binding, and it selects
the runtime's filter.

**Scorer inputs.** The binding joins TensileLite's type table (rocisa's `DataType`, included at build
time) to Origami's by name, so every type id converts to the Origami type of that name: the 4- and
6-bit floats, int4, the complex and integer types, and the mixed 8-bit pairs split into operand A's
and B's type. The two MX scale types (`E8`, `E5M3`) have no Origami type: as an operand type they
are refused by name. Every type field of a problem type (any key that names a data type, a list
field per element) must hold an id of the table, whether or not a ranking reads the field; anything
else is refused with the field's name (`unsupported data type: …`). `data_types()` lists the table.
The problem Origami ranks is built from the same fields as the runtime's (`PredictionLibrary.hpp`):
the tensors' types (`DataTypeA`, `DataTypeB`, `DestDataType`), the MAC type of A as the instruction
type (`XFloat32` for TF32), the layout, the size, the MX block sizes and the launch policy.
`rank_inputs` returns every field of that problem and of the config, and
`tests/test_scorer_inputs.py` compares them with the fields the runtime's sources fill, one by one,
and converts every operand pair of TensileLite's GEMM type catalog in both operand orders.

**MX blocks.** The problem type's `MXBlockA` and `MXBlockB` reach Origami's `a_mx_block_size` and
`b_mx_block_size` as integers along K (`scoring.capability` first applies TensileLite's own
`normalizeMXBlockTile` to the tile form). The Prediction library now forwards the problem's block
sizes into its ranking problem as well (`PredictionLibrary.hpp`; both were literal zeros), so the
replay and the runtime rank the same problem. That host change is not built or run here (§8.2).
Whether a block size changes a score is measured, not assumed: `scoring.capability(arch,
problem_type)` ranks its probe kernel with and without each block at four sizes and reports
`read_by_the_score` per block, and lists a block the latency does not move with under
`not_modelled`. On every reference device today no block size moves the ranking latency: the
ranking carries the sizes, and Origami's latency does not yet cost them. Origami's problem has no
input for the scale type (`DataTypeMXSA/B`), the block's free extent (`MXBlockFreeA/B`) or the scale
layout (`MXScaleFormat`): `capability` lists them as not modelled too. `capability` also answers, by
probing the scorer, whether an operand pair can be scored on an architecture, with the scorer's
reason when it cannot. The edit scorer scores 4- and 6-bit operands with the analytical model;
Formocast sizes operands in whole bytes and refuses them.

**Selection filter** (`RuntimeScorer.admits`). The Prediction library keeps a kernel for a problem when
its problem predicates hold, and under uniform summation order also when its task predicates hold and
`streamKDynamicQueueSupported` and `uniformSummationOrderSupported` agree. The replay does the same:

- **Problem predicates** (`models.not_applicable`): `LeadingFree*SizesGreaterOrEqual`,
  `AssertSizeGreaterThan`, `AssertAnySizeLessThan`, `AssertAI*`, the buffer-offset limits.
- **Task predicates**, only with the order on: the GSU workspace limit (`WorkspaceCheck`). With the
  order off the host selects such a kernel and it then serves nothing; `admits(..., runs=True)`
  returns those pairs apart. The other task predicate, `LaunchLimits`, is `launch.apply`'s, on the
  result: passed over with the order on, selected and refused at launch with it off.
- **`selection_refusals`** (binding), only with the order on:
  - a dynamic-queue kernel needs the XCD count its queue is generated for (the host's
    `StreamK::Dynamic::queueUnsupported`); a hybrid kernel is dynamic when the scheduling mode asks
    for it, or when Origami's `select_hybrid_mode` says so under a CU target;
  - the clauses the kernel and problem type decide: atomic Stream-K, `UseInitialStridesCD`, packed C
    indices, `WaveSplitK`, the MX scale format, block size, instruction depth and scale granule, and
    an atomic `GlobalAccumulation` under a fixed split;
  - the clauses that need the launch: the Stream-K grid, reduction and split come from Origami's own
    launch model (`gemm::compute_context_launch`) and the split primitives the host shares with it
    (`streamk::static_split`, `static_split_row_uniform`, `parallel_reduction_row_uniform`,
    `dynamic_items`).
- A clause that needs a host value the record does not hold is *undecided*: the size stays admitted
  and the job counts it (`selection_undecided`). Today that is an atomic accumulation whose split the
  host chooses per problem (automatic GSU, adaptive accumulation) and a clustered Stream-K schedule.
- `ORDER_REFUSALS_NOT_AT_SELECTION` lists the runtime's refusals that cannot occur here and why
  (launch-only, rocRoller or handwritten kernels, a stagger the order sets to zero). A test fails when
  the runtime names a refusal that is neither replayed nor listed.

The launch is Origami's model of it, not the host library's call: a debug override of the grid or a
per-call workspace limit is not seen. The kernel match on a device (§4) is the check.

**Runtime pick** (`RuntimeScorer.picks`, the binding's `rank_picks`). For each size the pick is the
first admitted kernel of `origami::rank_configs` over exactly the library's members, built as the
loader builds them. Kintsugi keeps no copy of the order: the tie-breaks (buffer use, tile intensity,
the long dimension, the occupancy fit against the profile's CU count) and the non-temporal siblings of
a tile are Origami's. With 128×128 tiles, M = N = 2048 and occupancies 1 and 4, the pick is the
occupancy-4 copy on 64 CUs and the occupancy-1 copy on 256. `tests/test_profiles.py` holds the pick to
the first admitted kernel of `rank_order` on every architecture Origami names, over libraries that vary
occupancy, buffer loads and non-temporal loads.

Kernel match measured against GPU-launched UIDs:

| Run | Matched |
|---|---|
| Run 6 (re-replayed) | 468/468 |
| Run 7 | 1,291/1,302 |
| Run 8 | 1,299/1,302 |

These are measured agreements between the CPU replay and the GPU-launched UID. The 3 run 8 misses are at
TN 128×4096×4096 (fp8, bf8, bf8×fp8). Run 7's diagnostic of the same size found the native
`rank_configs` order put the launched kernel second, 0.44 % behind; that is consistent with a near tie
but does not prove the cause of the run 8 misses.

**MAC scoring.** Every library uses Prediction dispatch, whatever its mode. Origami's
`is_config_feasible` rejects configs without a matrix instruction (except possible dot2 scores at
M < 3), so MAC **utility** comes from the advisor roofline. The native scores, including any dot2 score
at M < 3, still decide the runtime order and are replayed:

```
fma_per_clock     = peak / (2·CUs·clock)
lds_fma_per_clock = LDS_BYTES_PER_CLOCK·TT0·TT1 / ((TT0 + TT1)·|a|)     (LDS_BYTES_PER_CLOCK = 64)
vector_rate       = min(1, lds_fma_per_clock / fma_per_clock)
```

A thread tile reads TT0 + TT1 operands per TT0·TT1 FMAs, so small tiles are LDS-bound. The constant was
128 at first. It was changed to 64 because RDNA serves 128 B/clk per two-CU work-group processor.

`Roofline.latency` computes:

1. tiles = ⌈m/MT0⌉·⌈n/MT1⌉·batch;
2. residency (≤ 4) from LDS and waves, and `busy = min(1, waves·resident/4)`;
3. the per-iteration maximum of compute (`2·MT0·MT1·DU / (peak/CUs·busy·rate)`) and an L2 operand term;
4. an epilogue term plus 600 clocks;
5. the best GSU split s in {1,2,4,8,16,32} with `s ≤ max(1, ⌈K/DU⌉)`; a split s > 1 adds `8·m·n·batch·s`
   bytes of reduction traffic at HBM bandwidth plus one extra launch. At K = 0 (an epilogue-only size)
   the loop count is 0 and only the unsplit launch fits, which is what the host launches for a split
   of 1 and for its automatic split: the compute time is the epilogue rounds alone. A fixed split above
   the loop count has no price, at K = 0 as at any K. Stream-K uses its own work division and a fix-up
   term;
6. with compute time C and HBM time M in seconds, the result is
   `1e6·(max(C, M) + 0.05·min(C, M)) + launch_us`.

**This model has never been validated.** It has **no per-tile latency floor**, so it overrates large
tiles at small sizes. That is the leading **hypothesis** for the measured fp32 losses ([history §3][h-3]); it has not
been isolated experimentally. For fp64 and complex double (f64c, double precision) the synthesis takes
the profile's fp64 peak where Origami lists an fp64 matrix instruction, and otherwise assumes fp32/32.
The library record of a MAC type carries `not_ranked_by_origami` and its job row
`ranked_by_origami: false`; the answer of `kintsugi_parse_request` lists such a type under
`data_types.not_ranked_by_origami`.

**Scale.** About 9–10 M Origami calls per MI library (run 6).

### 3.6 MAP-Elites (`Synthesis.map_elites`)

- **Niches:** the regimes of the training sizes, each a boolean mask over training columns.
- **Fitness of kernel k in niche R:**
  `fit(k, R) = exp(mean_{x∈R} log max(u(k, x), 1e-6))`, the geometric-mean utility.
  - The geometric mean penalizes a kernel that is excellent on half the niche and useless on the rest.
  - The 1e-6 floor keeps a refused size from sending the value to −∞ while still costing about −13.8 in
    log space.
- **Archive:** the top `elites = 6` kernels per niche. Selection needs alternatives within a regime, so this
  replaces the classic single elite. Only one kernel per model class competes (§3.3), so copies the
  model cannot rank do not fill the six slots. Ties go to the earlier-derived kernel, so the elites are
  the best of every kernel seen, whatever else is in the pool.
- **Generation:** parents are drawn uniformly over the flattened archive slots, so a kernel that is an
  elite in several niches has several chances. 48 offspring come from `mutate`; the
  legal ones are scored on all training sizes, and every niche re-ranks archive ∪ new.
- **Budget:** 40 generations × 48 offspring.
- **Shortlist:** archive ∪ {argmax_k u(k, x) for each training x with best u > 0}. The per-size champions
  keep a size's best legal kernel even when it is not a niche elite.
- **Extra rounds** run `max(8, generations // 4)` = 10 focused generations on `failing:<regime>` niches whose
  masks cover only the new failing sizes. **[changed by `cf0ead3`]** The focused elites are now merged into
  the shortlist.

### 3.7 Selection: efficiency, Saturate, facility location (`select.py`, `Synthesis.choose`)

**Efficiency and the three throughput losses.** With shortlist F and `b_x = max_{j∈F} u(j, x)`:

- `E[k, x] = u(k, x) / b_x` for servable x (`b_x > 0`).
- Weights w are uniform over servable training sizes and sum to 1.
- **Best-member throughput loss:** `f_x(S) = max_{k∈S} E[k, x]`, `r_best(x) = 1 − f_x(S)`. MI selection, the online
  bound and the MILP cover use this.
- **Throughput loss of the dispatched kernel:** `r_dispatch(x) = 1 − E[pick(S, x), x]`, with `pick = RuntimeScorer.picks` and E = 0 when
  no kernel of S admits x. The verdict and stopping use this.
- **Dispatch loss** is defined **per size**, `r_dispatch(x) − r_best(x)`. Subtracting two worsts or two
  p95s does not give the worst or p95 of the loss.
- **Unservable sizes** (`b_x = 0`, either a predicate refusal or an Origami rejection of every shortlist
  kernel) get weight 0, are excluded from the train and unseen means and quantiles, and are counted
  separately as `uncovered`. The worst-case search assigns them throughput loss 1. A size the shortlist serves but S does not
  stays inside the statistics at throughput loss 1.
- In the records, the top-level `train_loss` is the final selection's own figure: best-member throughput loss
  for MI, routed throughput loss for MAC (the kernel the runtime picks, or the band's kernel when bands are
  used). `rounds[].train_loss` and the selection check's train fields come from the replay.

**Throughput loss is relative to the best shortlisted kernel under the same model.** It is not relative to hardware
peak, shipped kernels or the true optimum. The model has no absolute calibration, so a ratio within one
model is its most trustworthy use, and "kernel count set by throughput loss" becomes well defined.

**MI, step 1: Saturate** (Krause et al.), with floor `c = 1 − worst` = 0.95.

- It greedily adds the kernel with the largest gain `Σ_x w_x (min(max(E[k,x], f_x), c) − min(f_x, c))`.
- It stops when `Σ w_x min(f_x, c)` is within 1e-12 of `c·Σ w` (every servable size at the floor) or the
  best gain is ≤ 1e-15.
- **Why first:** the 2026-12-25 MCP evaluation built count-minimizing libraries; its four floating 8-bit
  libraries had one kernel each (their source pools already held only one solution each). A floor first
  keeps any regime from being sacrificed to the mean. The 0.95 floor is a heuristic for tail risk, not a
  solved minimax objective.

**MI, step 2: refine** (facility location with DRO weights), starting from the Saturate set. Each
iteration:

1. Reset to the base weights. Compute the throughput loss statistics per regime. A regime **fails** if worst >
   0.05 + 1e-12 or p95 > 0.03 + 1e-12.
2. Multiply the weights of failing regimes' sizes by `1 + boost` (boost = 4, so 5×) and renormalize.
   This is a simple heuristic reweighting toward failing groups, in the spirit of DRO.
3. **Before adding**, stop when either:
   - the best weighted gain is ≤ 1e-12 ("no kernel improves any size"); or
   - no regime fails **and** the unweighted mean gain of the best candidate is < `min_gain` = 1e-3.
4. Otherwise add `argmax_k Σ_x w'_x max(0, E[k,x] − f_x)`, an eager argmax.

For fixed nonnegative weights this marginal is nonnegative and cannot increase as S grows, which gives
monotonicity, submodularity and the top-k upper bound of §3.8 — **for the fixed best-member matrix
only**. The weights change between iterations, so no fixed-objective greedy guarantee carries over, and
the dispatched replay can pick a worse kernel than the best member.

**There is no global kernel cap.** The count follows from these rules: 138–185 per MI library in run 8,
against 1–12 in the 12-25 baseline.

**MAC selection.**

- **`choose_fallback`.** For each candidate, simulate the runtime's pick (`picks`) over training sizes with S ∪ {k}, set
  `f_x = E[pick(x), x]`, and keep the candidate whose mean f beats the best value **so far** by more
  than 1e-4.
  - It costs O(|F|²·|X|) replays, which is slow but exact for the runtime's fallback order.
  - It optimizes the **mean only**; there is no Saturate floor for MAC.
  - Before it existed, the runtime only ever launched the max-TI admitted kernel, giving effectively
    1-kernel libraries.
- **`choose_bands`** routes through `AssertAIGreaterThanEqual` / `AssertAILessThanEqual`.
  - Sort training sizes by problem AI. Candidate cuts are at most 160 sampled positions among the
    distinct AI values.
  - A dynamic program, exact over those cuts, finds for each band count ≤ 24 the partition and the one
    kernel per band that maximize Σ E. A heuristic post-pass then repairs duplicate kernels across bands;
    the logged `train_mean` is the pre-repair optimum.
  - **Eligible** band counts have routing worst ≤ fallback worst + 1e-9. Among them, the fewest bands
    within `min_gain` of the best eligible **routing** mean are chosen.
  - Bands are used only if that mean beats the fallback order's by **strictly** more than `min_gain`. Both
    interval endpoints of a band are inclusive.
  - The 24-band limit is a local cap of this route; there is still no global kernel-count cap.
  - **Outcome:** used in some libraries. Run 6 fp32 TT used **2 bands** (edge AI 15.8749): routing
    efficiency 0.806303 → 0.819870 and routing worst throughput loss 0.767837 → 0.724548. Run 7 fp32 NT used
    15 bands. Run 8 used none.
  - **Caveat:** the runtime's AI includes beta, so with beta ≠ 0 a size near a band edge can route to the
    neighbouring band. The dispatch replays (`dispatched_train` on train; `loss_on` on the unseen,
    worst-case and final test sizes) admit a kernel only inside its band, as the emitted library does.
    The routing sizes go through neither: `choose_bands` routes them by each candidate partition and
    compares that with the unbanded order (`fallback_at_routing_sizes`). The best-member reference ignores the
    bands, so for a banded library the dispatch loss includes what the routing gives up.

### 3.8 Statistics and bounds of the final set

**Statistics** (`select.stats`), overall and per regime, over the throughput loss values r:

| Statistic | Definition |
|---|---|
| `mean` | mean of r |
| `p95` | `np.quantile(r, 0.95)`, linear interpolation |
| `worst` | max r |
| `tail_mean_5pct` | mean of the worst ⌈0.05·n⌉ throughput losses |

**[changed by `cf0ead3`]** `tail_mean_5pct` was originally named `cvar95`. It is a rounded upper-tail
mean, not fractional CVaR. The plan's "minimax/CVaR" became the Saturate floor (minimax) plus DRO
reweighting (tail); **no CVaR objective is optimized directly**.

**Online bound** (`certificate`, Minoux/Krause):

```
F(S)  = Σ_x w_x f_x(S)
UB    = min_i [ F(S_i) + Σ (top-|S| marginal gains over S_i) ]   capped at Σ w = 1
```

The prefixes S_i are about 12 greedy prefixes of the final sequence, and the marginal of k over S_i is
`Σ_x w_x max(0, E[k,x] − f_x(S_i))` on the **fixed final best-member matrix and base weights**. The output
fields are `value`, `upper_bound_same_size`, `certified_ratio = value/UB` and
`certified_gap = max(0, UB − value)`. For positive UB, `certified_ratio` is a lower bound on the achieved
fraction of the best same-size value, and `certified_gap` an upper bound on the additive shortfall —
both for best-member efficiency on training, not for throughput loss of the dispatched kernel.

- **[changed by `cf0ead3`]** The code originally claimed "1 − 1/e for the greedy prefix". That is wrong:
  the DRO weights change between steps, so the greedy objective is not fixed.
- It now reports `greedy_guarantee = "none for the final sequence … the bound above is valid for any set
  of this size on the fixed matrix"`.
- **In practice:** across the 28 run 6 MI records the value was 0.996483–0.998025 (fp16 NT to TN) with
  UB 1. At this scale the ratio only restates mean efficiency, so the bound is not informative.

**MILP minimum cover** (`minimum_cover`, `scipy.optimize.milp` with HiGHS). It is computed **after**
selection, as a bound, over the training columns some shortlisted kernel brings to the floor. It does
not take part in selection. Only the integer solve has the 60 s time limit.

```
A[x, k] = [E[k, x] ≥ c − 1e-12]   over sizes some shortlisted kernel brings to the floor
min Σ y_k   s.t.  A·y ≥ 1,  y ∈ {0,1}
```

It reports:

- `integer_kernels` and `integer_status`. `integer_kernels` is an **incumbent** until the status is
  optimal;
- `integer_bound` and `integer_gap` (incumbent minus dual bound). Without a dual bound, an optimal solve
  uses its proven objective; otherwise both are `None` (unknown) **[changed by `cf0ead3`; the incumbent
  was reported as the bound before]**;
- the LP relaxation `lp_lower_bound` and, when the LP is optimal, the separate count bound
  `lp_lower_bound_kernels = ⌈lp.fun − 1e-9⌉`.

Run 6 MI examples: the optimum was 128 (fp16/bf16 NN), 131 (8-bit NN) and 135 (int8 NN); the final sets
had 140, 143 and 143. For fp16 NN the record shows the split: the greedy Saturate cover already used 138
kernels (10 above the optimum), and refinement added only 2. There, most of the gap came from the
greedy floor cover, not from refinement.

### 3.9 The worst-case search (`Synthesis.worst_case_search`)

1. Draw 4,096 Sobol sizes (seed + 104729 + |train|), excluding unseen and routing sizes.
2. Score the selected set by **dispatched** throughput loss against the shortlist's best kernel.
3. Take the 24 worst servable sizes. Perturb each multiplicatively by e^{±0.5}, e^{±0.2} and e^{±0.05}
   per axis, and additively by ±1 per axis. Score everything.
4. Classify:
   - **sizes above the limit:** servable sizes with throughput loss strictly > `worst` (0.05);
   - **uncovered:** sizes no shortlisted kernel admits, counted as throughput loss 1 **[ba4abc6; before that they
     silently dropped out of every statistic]**;
   - **unscored:** sizes a shortlisted kernel admits but no admitted kernel has a finite model score for
     (`unscored_sizes`); also throughput loss 1, counted as missing scores, apart from the uncovered ones;
   - **unserved by set:** sizes the shortlist admits but no selected kernel does.

The worst-case search is heuristic local search, not a proof over the box.

**Accounting caveat.** `last_unserved` is overwritten on each call, so with local refinement the recorded
`worst_case_unserved_by_set` holds only the local count. The combined list of sizes above the limit still includes dense
selected-set misses at throughput loss 1. In run 8 every worst-case throughput loss was below 1, which independently shows
zero such misses there. Separate dense and local totals would make this explicit.

### 3.10 The round loop and the verdict of the selection check (`synth.synthesize`)

For round r = 0 … `extra_rounds` (default 4, so at most 5 rounds):

1. **Unseen throughput loss** (`loss_on`) uses the kernel the runtime dispatches (`picks`), recorded
   next to the best-member throughput loss (`unseen_loss_best_member`). Their per-size difference is the
   **dispatch loss** (§3.7).
   - **[changed by `cf0ead3`]** the MI selection check originally used best-member throughput loss, which overstated quality wherever
     ties or rejected kernels decided the order. That was the run 4 narrow-read failure.
2. **Train throughput loss** (`dispatched_train`): the same throughput loss of the dispatched kernel on train.
   - **[changed by `57f7586ac69`]** The training replay originally ignored the AI bands of a banded MAC
     library (§3.7): it used the runtime's order without the band mask, so the selection check's training throughput loss
     was not that of the emitted library. It could fail on sizes the bands serve well, or pass on sizes
     the band's kernel does not admit. A per-round train throughput loss recorded for a banded library before
     this change is that unmasked figure. With the mask, the final round's train throughput loss of a banded
     library equals the top-level `train_loss` (the same selection on the same sizes); earlier rounds
     evaluate earlier selections. The verdict decides whether the rounds stop, so the change can also
     move the round at which a banded library's search stops, and with it the kernels it emits.
3. **Worst-case search** (§3.9).
4. **Verdict** (`certificate_verdict`): it fails, listing the reasons it checks, on any of:
   - an empty train or unseen split;
   - train or unseen overall worst > 0.05 + 1e-12 or p95 > 0.03 + 1e-12;
   - any regime above either limit on train or unseen;
   - any nonzero uncovered count (sizes no kernel admits): train, unseen and worst-case against the
     shortlist; unseen and worst-case against the selected set;
   - any size above the limit in the worst-case search;
   - missing model scores: train, unseen and worst-case sizes a shortlisted kernel admits but no
     admitted kernel has a finite score for (`missing_scores` per round, with `missing_scores_by_split`).
     They are reported apart from the uncovered sizes. Worst-case sizes above the limit are counted per sample in
     `sizes_above_limit_by_sample` (`dense`, `local`).

   After the rounds, two checks of the size domain's floor (§3.4) fail the selection check with a
   reason that starts `size domain:`. One is a kernel that no floor kernel bounds, among every
   kernel the search's oracle and the floor's derived, scored or not, and those re-derived and
   written in their place when required epilogue features were attached (`selection_check.floor_breaches`, empty when
   there is none; a derived kernel below the floor that the assembler refuses is no kernel,
   and a note of the record counts those with the refusals). The other is a library published
   as another problem type than the floor was asked of, because TensileLite refused a planned
   required epilogue feature: nothing was asked of that type. `selection_check.floor_published` names
   both types and is `None` when the library is published as the type asked. The job then
   lists what that domain leaves out as unverified (§3.1).
   An object in `selection_check.floor_published` is a failure of the floor whatever it holds:
   nothing is asked of the published type again, so nothing in it establishes what the floor
   leaves out.
   Every reader of a recorded floor takes one verdict, `driver.floor_failures`, and it is a
   proof: the floor is verified only when (1) the selection check is an object that states a verdict
   (`passes`, a boolean); (2) it carries its `reasons`, a list, and none starts `size domain:`;
   (3) `floor_breaches` is a list and empty, and `floor_published` is present and `None`;
   (4) the selection check's domain holds the floor and, where the record has its sampled `sizes`,
   they hold the same floor by canonical JSON; (5) each recorded floor names the problem type
   it was asked of (`evidence.asked_type`, an object that is not empty); anything else, a
   record that cannot be read for these included, is a `size domain:` reason.
5. **Stop labels:**

   | Label | Condition |
   |---|---|
   | `round check passed` | The round's check passes |
   | `round limit reached: failing sizes remain` | Last round reached |
   | `no progress: the worst-case loss did not fall in 2 rounds` | From round 2: over the last three worst-case throughput losses a₀, a₁, a₂, stop if min(a₁, a₂) > a₀ − 1e-3 (fixed constant, not `min_gain`) |
   | `stalled: the search found no new kernel for the failing sizes` | No new kernel and an unchanged shortlist |

6. **Feedback:**
   - Build `dedupe(unservable_sizes[:32] + above_limit)` minus train (unservable: uncovered or unscored),
     truncated to `32 + (64 − min(32, #unservable))`. The sizes fed back are recorded per round as
     `feedback_sizes`.
     - That is at most 64 sizes when at least 32 are unservable, and at most 96 when none are; these are
       upper limits, reached only if deduplication and the training exclusion leave enough sizes.
     - The code comment says "up to half the slots", which is looser than the arithmetic.
   - Append these sizes to train and score them.
   - Run focused MAP-Elites (§3.6), merge the elites into the shortlist, and run `choose` again.

7. **Final test** (after the loop stops): a Sobol sample with its own seed offset
   (`FINAL_TEST_SEED`), disjoint from train, unseen and routing sizes and excluded from worst-case search, is
   evaluated once on the final set (`selection_check.final_test`). The selection check passes only if the loop
   stopped on `round check passed` and the final test meets the same limits with no unserved,
   uncovered or unscored size.

**Limits:** `DEFAULT_LIMITS = {worst_loss: 0.05, p95_loss: 0.03, min_gain: 1e-3, extra_rounds: 4}`. They are not
exposed through the MCP and are recorded in the job as `provenance.limits` with
`overridable: false`; a `limits` argument is rejected by the schema, and `driver.build_all` refuses
one from a Python caller. A Python caller may set the seed, generations and offspring; the job records
the values the workers ran with (`provenance.search`), and a worker whose own record differs makes the
job incomplete.

**Scope: request assumptions.** Every statistic above is computed by the size model for a request that
names only its sizes. `models.REQUEST_ASSUMPTIONS` states, as data, what the model then takes the request
to be, and which runtime predicates read each property:

| Assumption | Assumed | Predicates that read it |
|---|---|---|
| `storage` | packed column-major: each leading dimension is the stored row count, each batch stride the matrix size | buffer load and store extents, the stride assertions |
| `beta` | 0: C is not read | `BetaZero`, the arithmetic-intensity bands, `BufferLoadOffsetLimitCheck_Beta` |
| `c_equals_d` | true when beta is nonzero; with beta 0 C is not read | `CEqualsD` |
| `alpha` | a host scalar | `UseScaleAlphaVec` |
| `workspace_bytes` | the runtime's 128 MiB split-workspace cap; an automatic split is taken as admitted | `WorkspaceCheck` |

- The job record (`request_assumptions`) and the evaluation plan carry the list, so the scope of a selection check
  is explicit. `models.outside_assumptions(request)` names the assumptions a request does not meet; any
  tool can use it to refuse or flag such a request.
- A selection check says nothing about a request outside them. A nonzero beta lowers the runtime's
  arithmetic intensity (beta·C joins the flops, C is read as well as written), so a size near a MAC band
  boundary can go to the neighbouring kernel; a padded leading dimension enters the 32-bit extent
  predicates.
- A problem that carries a request field (`models.REQUEST_FIELDS`: `beta`, `alpha`, `lda`…`ldd`,
  `stride_a`…`stride_d`, `c_equals_d`, `alpha_source`, `workspace_bytes`) is evaluated as stated, which
  is what the dispatch replay of an evaluated case uses (§3.11). Synthesis never passes one.
  - A stated leading dimension or stride is kept as stated, zero included; an absent one is packed.
    Every stride assertion a kernel can carry (`models.STRIDE_ASSERTIONS`, pinned to
    `Contractions.ASSERT_DIM_MAP_PREDICATES`) reads the stated strides.
  - With a stated workspace, the split workspace is counted as the runtime counts it (whole tiles
    times the split, `requiredWorkspaceSizeGsu`), and an automatic split (`GlobalSplitU` −1) is
    resolved with TensileLite's own calculator at the CU count the scorer ranks with. A Stream-K
    kernel never needs more than it is given. Where the model cannot decide (a custom kernel, an
    unresolved split) it gives no verdict (`ReplayUnavailable`) instead of admitting the kernel.

**Rounds are not monotone.** Adding the failing sizes shifts both weights and shortlist. In run 6 bf16 NN, the unseen
worst went 0.148 → 0.260 → 0.184 → 0.148 → 0.112, while p95 crept from 0.030 to 0.040 and the kernel
count went from 119 to 140. The worst-case throughput loss improved (0.277 → 0.192). The extra rounds cost roughly
as much as round 0.

### 3.11 Write, validate, publish, freeze

1. **Write.** The writer emits an Origami logic file (`LibraryType: Prediction`, `CUCount: None`, fresh
   SolutionUIDs).
   - Each solution stores only the fields that differ from `defaultSolution`, as `createLibraryLogic` does.
   - `DeviceNames` holds the architecture's chip IDs where TensileLite predicates on them, else
     `["Device 0000"]`. An empty list failed the device build in run 1, while the CPU loader ignores the
     header.
2. **Validate the staged copy** with `advisor.library.validate` (TensileLite's loader) **and**
   `oracle.logic_check`. The latter runs the build's own command:
   `python -m tensilelite logic FILE --architecture ARCH --use-bundled-known-bugs --check-all`.
3. **Publish** under `out_dir` if the build check accepts the file and the loader says `accepted` or
   `unchecked` (§1.4). The selection check does not decide publication.
4. **Driver checks.** If any worker's file-read audit is missing or unclean, `build_all` moves **every** library to
   `withdrawn-audit/` and marks each one withdrawn; a logic file no worker record names (its worker
   died after publishing it) is moved too. Then it runs the problem-type coverage check (§3.1), computes the
   verdict and writes `zero-shot-job.json`, schema `kintsugi.zero-shot-job/4`. The record holds the
   scope, `out_dir`, per-task outcomes, audit counts, violations, `all_clean`, the session record
   (`file_read_audit.session`), coverage, `provenance` (with `cwd`, the directory the session started
   in), `request_assumptions` (§3.10) and `verdict`, and `written`: the sha256 of each worker record,
   audit and published logic file as its worker returned it to the build. `support_matrix`
   (`support.py`) is the summary of all of it for a person: one row per data type
   (`input->output/compute`), also for the supported ones a narrower request left out, and one
   cell per transpose. A cell says `passed` (a library was built, TensileLite's loader accepts
   it and the library's selection check passed), `built` (the same, and no
   passed check is recorded), `failed`, `not_requested`, `not_supported`, `not_buildable`, `undetermined` or
   `check_error`, with the kernel count of a built library. MX cells count the libraries of a
   transpose's MX cases, and `text` holds the same table as lines. It holds no path and no
   time. `python -m kintsugi.advisor.zeroshot.support JOB` prints it, also for a record written
   before the table existed (then without the data types a narrower request left out).
5. **Freeze — code, the build's last step** (`freeze.py`). Every job that wrote a file is frozen.
   - **Reconcile first.** For each published row the freeze reads the worker's record and audit and the
     file itself: the bytes on disk must have the sha256 the worker validated and published, the
     record must name that file and library, its kernel list must be non-empty with distinct solution
     UIDs, the kernel counts of the row and the record must agree, the file's solutions must be exactly
     those UIDs, and that worker's file-read audit must be clean. Every logic file, worker record and audit about
     to be sealed must also have the sha256 its worker returned (`written`): a file edited, added or
     removed after its worker finished is not sealed, even when the record's hash was edited with it.
     Each file is read once, so what is parsed is what is hashed, and the job record is sealed with
     the sha256 of the bytes the build wrote.
     Any mismatch refuses the freeze, as does a logic file that is not a published library; the job
     then fails.
   - **Then seal:** `libraries.sha256` (each published logic file), `freeze.json` (list digest, sha256
     of the job record, the per-library records and audits, the published libraries with their solution
     UIDs, provenance with commit, scorer hash, limits and seed, verdict, coverage check, UTC time) and `FROZEN`
     (the sha256 of `freeze.json`); the files and library directories are made read-only in place, and
     the job root stays writable for `evaluation/`.
   - `kintsugi_freeze_check` and `python -m kintsugi.advisor.zeroshot.freeze verify DIR` recompute
     every hash; the evaluation tools refuse a job whose freeze does not verify, so no evaluation step
     can start before the freeze. They read libraries by their path under the verified directory, so a
     relocated job is evaluated from where it is.
   - The verdict sealed in `freeze.json` is computed before the freeze. The job is published with
     `final_verdict`, which also needs the freeze to verify under the digest the build issued.

6. **After the freeze: run-time conditions in the plan and the record** (`conditions.py`,
   `evaluation.py`, `acceptance.py`; the plan, record and acceptance check themselves are in §6 and
   §8.2). CPU only. These steps time requests and check Kintsugi's own records; none tests a
   kernel's output.
   - **Run-time conditions** (`conditions.py`). A condition is what a request states beyond its problem
     type and sizes. Per frozen library the catalog is derived, not listed. The values the library
     enables are enumerated first, from its `ProblemType` header: every activation of its whitelist
     (the generator's table), every bias data type it lists, its alpha-vector bits, its scaling and
     its batch layout. They are joined to the runtime and to the client:

     | Source | What is read |
     |---|---|
     | `ContractionProblemPredicates.hpp` | Every predicate, at any nesting, by its matching braces; the request property each reads, by the accessor it calls |
     | `ScaleAlphaVec.hpp` | The modes a problem may request |
     | `Contractions.py` | The stride assertions a kernel can carry |
     | `client.cpp` | Every entry of every option group, with its default and whether it takes a value |
     | `testing_matmul.hpp` | The activations the client's epilogue switch forwards |
     | `hipblaslt_arguments.cpp` | The layout the client raises leading dimensions and strides to |

     Two facts come from the hipBLASLt host (`tensile_host.cpp`): the mode it requests for an alpha
     vector, and the activation it requests for each epilogue. A no-existing-logic session is denied that
     directory, so the catalog carries them as copies, and a test pins the copies to the file.

     Every (library, condition) pair is `planned`, or `excluded` with a reason and its evidence:

     | Condition | Planned when | Excluded, for example |
     |---|---|---|
     | `beta` (nonzero, in place); `c_differs_from_d` (nonzero beta, C apart) | `UseBeta` | a header with `UseBeta` false |
     | `c_equals_d` (same memory, beta zero) | always | |
     | `bias_<type>`, one per listed bias data type | `UseBias` and the client's `--bias_type` can name it | no epilogue (`UseBias 0`); a type the client has no name for |
     | `activation_<value>`, one per whitelist value | a client name is forwarded to it | no epilogue; `sigmoid` (accepted by name, never forwarded); values with no client name |
     | `padded_leading_dimensions` | always | (kernels with stride assertions are counted) |
     | `padded_batch_strides` | a strided-batch library | a header with `StridedBatched` false |
     | `general_batched` | `StridedBatched` is false | the default header (true) |
     | `alpha_host_scalar` | always | |
     | `alpha_vector` | `UseScaleAlphaVec` has vector bit 1 | mode 0 |
     | `alpha_device_scalar` | `UseScaleAlphaVec` has the scalar bit (modes 5–7) | the default epilogue (mode 1) |
     | `alpha_vector_mode_2` | never: the host requests only modes 0, 1 and 4 | every library |
     | `scale_ab_scalar`, `scale_ab_vector`, `scale_cd` | the header enables that scaling | base libraries |
     | `workspace` | a kernel uses a split workspace | a library with none |

     A frozen library outside the problem-type coverage check's covered set is in the catalog too, with every
     condition excluded for that reason. So is, in a plan made from the shipped default for
     `hipblaslt-bench`, a condition whose parameters that default keeps at the client's default
     request (`conditions.client_defaults`): the default of `alpha` and the default of
     `workspace` with the client's tuning mode off, both read from the client's option
     table, and no padding, which is the packed layout the client raises a request to. The
     base cases time that request, and the row holds the parameter as its evidence
     (`conditions.left_to_base`, §7). This turns rows the table calls planned into excluded
     ones. If the table writes one of the two defaults as an expression the reader does not
     take (it takes a plain decimal number; for the size one integer literal, or a product
     of them that stays inside a C++ `int`), a plan that has to make this comparison cannot
     tell: it excludes nothing on that ground, reports the catalog as unavailable and is
     `diagnostic`. Without a batched
     evaluation size no case issues a strided batch, and the row of the batch strides says that
     instead. A replacement methodology or runner gets no such exclusion.

     `conditions.unclassified()` stays empty: every runtime
     predicate reads a catalogued request property or is listed as a size, problem-type or dispatch
     predicate, and every client option states or qualifies a condition or is listed. Tests add a
     predicate at several indentations, an option in a second option group, an activation, a bias
     type and an alpha bit, and each gets a verdict or is reported. The batch count is not a
     condition: it is an axis of the sampled and evaluation sizes (§3.10), so the fresh cases time
     it and the predicates that read it are listed as size predicates.
   - **The request a command states.** No flag is checked by name. `conditions.request_of` reads the
     rendered command with the client's own table: the options it states, the client's defaults for
     the rest, and the layout the client raises it to (a leading dimension to the stored row count;
     a stride to the matrix size unless `--any_stride`). The result is the request the client issues:
     beta, alpha and its source, C and D, bias with type and source, activation, batch count and
     layout, the four leading dimensions and strides, scaling and workspace. The command is read
     as the client's parser reads it (`clients/bench/include/program_options.hpp`, which
     `conditions.client_parser` checks): an option is an exact name and its value the next word; a
     `value<bool>` option is a switch; a scalar option stated again takes the later value and a
     list option (a leading dimension, a stride) holds both. After the `hipblaslt-bench` executable
     every word is read that way: an option by its exact name or one-letter spelling, its value as
     the next word, and nothing else. Every value is read by the type of its option, and a number
     is one the client's `sscanf` reads whole and the option's type holds (`sscanf` reports no
     error for `1e40` read into a `float`). The words of another executable are a replacement
     runner's: only the client options among them are read, and its own options are left to it,
     in the arguments of a condition too.
     - An option is stated once. The one exception is the replacement the parser makes: the
       timing command states a scalar option (alpha 1, beta 0) and the arguments of a condition,
       placed after it, state it again, once. Only an option of that condition may be replaced.
     - The arguments of a condition state options of run-time conditions only. A size, a
       transpose, a type, an iteration count or an initialization is the timing command's, and
       the methodology check refuses arguments that restate one.
     - Alpha and beta are recorded as the client converts them for the library's compute type
       (single, double or half precision, or a 32-bit integer), so a value that becomes 1 or 0
       there is not a condition, and one that is not finite there is a problem. The imaginary
       parts count for a complex problem alone: the client drops them for a real one, so a
       nonzero one stated there is a problem. A complex alpha or beta is recorded with both parts.
     - A bias stride above M is a problem for a bias that follows D: the client refuses it.
     - Scaling is read for each operand: a condition on A and B needs both.
     - A bias that follows A or B is a problem whatever states it: the client then needs its
       gradient mode and a bias stride, which this check does not read.
     - Each side's command is checked. The two must state one request and be one command but
       for the library each loads: for `hipblaslt-bench` they differ only in the value of
       `HIPBLASLT_TENSILE_LIBPATH`, the variable that names its library, for another runner in
       one word. Base cases are held to the same.
     - A base timing case must issue the library's base request: the client's default request (beta
       0, alpha 1, C apart from D, no bias or activation, packed) at the case's batch, with the
       batch layout the header makes mandatory.
     - A condition case must be the condition and nothing else: the fields the condition changes
       must have changed as it requires (`--beta 0` is not `beta`), the batch must be the case's,
       every other field must equal the base request, and the header must admit the request.
     - The dispatch replay reads the same derived request, so the command and the replay cannot
       disagree.
   - **In the plan.** For each planned condition the plan adds timing cases on both sides (sample
     `condition`), on the first `condition_sizes` fresh evaluation sizes of the library that fit, with
     the timing step's UID capture: the record then shows which kernel serves such a request and how
     fast. A condition on a batch (`padded_batch_strides`, `general_batched`) fits the sizes whose
     batch is above 1, so every condition case has a fresh case of the same shape to compare with.
     The timing command itself must state each case's batch (`{batch}`): a command that leaves a
     batched case at the client's batch of 1 makes the plan diagnostic. Every flag comes from the
     methodology:

     | Methodology item | Content |
     |---|---|
     | `conditions.<name>` | `{arguments, parameters?, source, status}`; all activations share `activation`, all bias types `bias` |
     | `{condition}` in the timing command | where the rendered arguments go |
     | Placeholders in `arguments` | `{lda}`…`{ldd}`, `{stride_a}`…`{stride_d}`, `{activation}`, `{bias_type}`, `{bias_source}`, `{workspace_bytes}`, `{alpha}`, computed per case |
     | `parameters` | `padding` (elements), `workspace_bytes`, `alpha`; an override of the shipped default that gives another name is refused. At the value of the client's default request (0, 134217728, 1) the shipped default leaves the condition to the base cases |
     | `settings.condition_sizes` | at most this many sizes per (library, condition); the catalog's `cases` is the count planned |
     | `settings.request_capture` (optional) | how a result reports the request the client issued; then every timing result must carry it |

     A missing entry, a timing command without `{condition}`, no `condition_sizes`, or a rendered
     command that does not state the condition leaves the condition without cases and makes the plan
     `diagnostic`; so does a base case that is not the base request. Each reason is in
     `diagnostic_reasons`. The default methodology states the conditions whose bench arguments are
     documented and leaves the others to an override (§7). Each condition case records what
     its command states beyond the base request and the assumptions it is outside of (§3.10). The
     catalog and the cases are part of what `check_plan` re-derives, so a plan without its condition
     cases is not the plan that was issued.
   - **In the record.** A timing row needs a launched `solution_uid` on both sides: a kernel of the
     entry's own frozen library on the zero-shot side, and no frozen kernel on the baseline side. A
     ratio of two finite times that is not finite is no measurement. A captured request, where
     given, must equal the planned one.
     - **The kernel match** (`kernel_match`) replays each zero-shot case under the request its command
       states. A case the replay cannot decide makes it `unavailable`, never agreed.
     - **The baseline kernel match** (`baseline_kernel_match`) needs a replay of the baseline library's dispatch.
       Kintsugi has none: a baseline's library families (Equality, GridBased, Origami) and their
       precedence are not modelled. Until one is supplied (`evaluation.predict_baseline`) it is
       `unavailable`, the results are `checks_failed` for that reason and no job passes the acceptance check.
     - **The acceptance criteria** stay over the fresh cases. The cases under each condition are summarized apart
       (`bar.conditions`), like the sizes above the limit that remain, and enter no criterion.
   - **Dataset disclosure.** A dataset registered with the plan (CSV, TSV or a JSON list of rows) is
     read once for counts: rows outside the planned cases and rows outside the sampling domain the
     library records state (`sizes`, §3.10), each by the reason `shapes.outside_reason` gives for a
     packed problem: an axis interval, the stride limit, the memory budget or a cap. A planned case
     is any distinct shape (M, N, K and batch) of a planned timing entry.
     Rows are matched on the type (a label column, or the client's type columns against the frozen
     headers), the layout, and M, N, K and batch, as far as the dataset has them; rows whose type is
     not identified are counted. A library whose record states no domain is named, its rows are
     counted as `domain_unknown`, and the plan is `diagnostic`. A row outside for want of a kernel
     (`no kernel: <predicate>`, §3.4), by the floor of a library whose floor is not verified
     (§3.10), is counted under its reason with `unverified: ` before it, and
     `outside_domain.unverified` gives the number of such rows and each such library with the
     `size domain:` reasons of that verdict: the row may have a kernel. Every other reason, and every
     library whose floor is verified, is disclosed without it, but for the two rows named below.
     No row is stored; rows without
     integer sizes are counted as `unparsed`. A dataset that cannot be read is refused; one above 64 MiB is
     registered without counts and the plan says so.
     A row is counted as outside only when every domain read for it leaves it out: one that any
     of them admits is not outside, and beside a library whose record states no domain it is
     counted under `domain_unknown` alone. Among the rows that are outside, two more carry the
     `unverified: ` mark: one that a library whose floor is not verified leaves out only by a
     least size of M or N above 1, which only a floor raises; and one that a floor leaves out
     and that also matches a library whose record states no domain, where
     `outside_domain.unverified` names that library with that for its reason and the row is
     counted under `domain_unknown` too.

**Workers.** One spawn-context process per library, at most one per CPU slot of the budget (`budget.py`).
Each one imports fresh, installs its own guard and exits when its library is done, so live workers never
outnumber the slots and a worker that dies fails its own library (the job then publishes none of
its libraries: the dead worker's audit is missing). A slot is one process of a library that computes: its
worker, a helper of an exact count, or a lent helper process for as long as it has work. Discovery probes run
beside the budget, as before. The tools a worker runs and waits for (the assembler, a build check)
hold no slot of their own: the worker waits meanwhile, and the build checks take turns (below).

A worker leads a process group of its own, which it reports as it starts; one that cannot (not
allowed, no process groups on the platform) fails as it takes its library, before anything of it has
run. A
helper watches its worker: it ends within half a second of it, unless it is stopped or held in
native code. When a worker has exited, its slots are free once that group is empty. If something is
still in it after ten seconds (a tool the worker had started, a helper that could not end itself), the
library's outcome is handed to the build and its slots stay charged to the budget, quarantined: no
other library or helper is started on them, the build does not wait for them, and they are
free when the group is seen empty. They are watched from before the outcome is handed over, so
nothing the outcome sets off can hold them. The group is the worker's own number, which the build
knows from its handle of the worker. Nothing in it is signalled, since the number may be another's
by then. The group is empty when the kernel says that no such group exists. A query that succeeds
or is refused confirms nothing: a process of the group that someone else stopped or hides, and a
number that has gone to another group, keep the slots charged. After 1,000 s quarantined slots count
as lost, whether or not what holds them still runs: they are not given out again in this process,
and a request they leave no room for fails instead of waiting. A cancelled build withdraws the
libraries it has not started, so it does not wait for such slots.

The executor's close confirms that a worker has exited. If the close fails, or a worker was spawned
and never given its library (the executor's own thread could not start), the build ends that worker
through its own handle and waits for it, and the library fails, with its own error if it had one.
Only if that fails too is the exit unconfirmed and are the slots lost at once. Every library has a
thread of its own in the build's process from the moment it is submitted, which closes the
library's executor, settles its slots and then hands its outcome to the build: a library's slots are
free, or quarantined, before its outcome is handed over, and the end of one library waits neither
for a thread nor for another library.

A pool whose block ends cancels the libraries that have not started, one after the other, on the
thread that leaves the block, as it always did: what a caller attached to such a library's future
with `add_done_callback` runs on that thread, and must not block on what it holds or on another
library of the pool. Cancellation is what it was: the thread that watches the caller's flag sets the
workers' event and does nothing else. The build's own loop over its libraries waits for the next one
for at most half a second at a time and leaves the pool's block once the event is set (the flag is
read every half second too: about a second of polling, plus the handling of the outcomes that are
already there); the
libraries still in the line are cancelled then, by the build's thread, and the block waits for the
running libraries, which see the event, not for quarantined slots. Something else that uses the pool
and waits for its futures another way keeps its queued libraries queued until it leaves the block.

The budget has a caller contract, stated in its module. Its callers are Kintsugi's own modules,
which pass module-level functions, picklable arguments and plain integer and boolean counts, limits
and flags, and get ordinary exceptions back. For them the budget's own statements do not let go of,
call, compare, hash or convert what was submitted while the budget's lock is held, and the thread
that starts requests keeps nothing of a call it has started. That is as far as it goes: the budget
opens its files, detects the machine and starts its threads under its lock, where the session's own
audit hook (the read guard's) runs and can refuse a denied named path; an error raised
while a call is started keeps the call's arguments, through its traceback, until the call is
settled; and nothing is promised about the moment an object is destroyed. Outside the contract is
an object whose finalizer, conversion or comparison method, or an audit, profile or trace hook,
that calls into the budget, waits for another call of the budget, or raises; so are an executor
factory whose release something waits for and an executor whose futures run a blocking callback
before the budget's own. A build can stop making progress if such an object is submitted; the
module lists what a caller would have to supply for that.

- **Budget.** The CPUs the process may use (affinity mask, cgroup quota), capped by the Slurm allocation
  of its task (`SLURM_CPUS_PER_TASK`, else `SLURM_CPUS_ON_NODE`), by the operator (`--cpu-budget` on the
  server, `--workers` on the driver CLI, `KINTSUGI_CPU_BUDGET`) and by memory at 512 MB per worker
  (`KINTSUGI_WORKER_MEMORY_MB`; a library's process peaked at 318 to 390 MB in single-library builds
  and at up to 690 MB for a matrix-instruction library in a full build, so set the variable to 768 on an
  allocation with little memory per CPU).
  Memory is the smallest of the machine's, the cgroup's limit (a container, a Slurm step) and Slurm's
  `SLURM_MEM_PER_NODE` / `SLURM_MEM_PER_CPU`. The parent keeps 8 descriptors open per live worker, so
  the open-file limit caps the budget too (112 workers at `ulimit -n 1024`); the driver CLI therefore
  raises its soft limit at start to what a library worker on every CPU needs, the hard limit at most
  (`budget.raise_file_limit`, for an entry point to call before the budget is detected). `--workers`
  and `workers` cap the slots a build holds for its libraries and their helpers; 0 is no cap.
- **Order.** Libraries start longest first as slots come free: matrix-instruction libraries before the
  others (recorded medians: 937 s against 468 s per library), each group in planned order. The job lists
  them in planned order. Builds running at once in one server share the slots: a free slot goes to the
  build that holds the fewest, and among equals to the one served least recently.
- **Threads.** A server that reads no existing logic and the driver CLI set one thread for OpenMP, OpenBLAS, MKL, BLIS,
  vecLib and numexpr in their own environment at start, so every worker and tool they start inherits it;
  a worker sets it again before it imports the generator. `build_all` itself never changes the caller's
  environment. The minimum-cover solves pass `threads=1` to HiGHS, which otherwise starts a thread for
  every other CPU of the machine.
- **Build checks.** `logic_check` starts a thread per supported ISA (24), so the checks take turns: one at
  a time per 24 CPUs of the budget. A check waits for its turn as long as it takes and none is skipped;
  the slot of a worker that died is free at once (a byte-range lock the kernel releases).
- **Probes.** The types, the forms and the MX cases are probed before any library starts, outside
  the budget's slots unless their count is a function that claims them (§3.1). A stated count is the
  most of them at once, as it is: `--workers N` on the driver CLI for all three,
  `build_all(workers=N)` for the forms and the MX cases, `discovery_workers=N` for the types and,
  above 1, the forms, before `workers`. Without a count the types are probed in the calling process
  and the MX cases as `mx.matrix` chooses (`KINTSUGI_MX_WORKERS`, else a third of the machine's
  CPUs). The forms take the CPUs of the budget when the build made that budget itself (the driver
  CLI, a direct call), not a third of the machine's, of which an allocation can be a small part. A
  build on a budget it was given (a server's) keeps the third: the CPUs of that budget are other
  builds' too. A share and a merge (§3.12) probe with no count above the CPUs of their budget,
  stated or not. What a job builds is the same for any count; the `workers` and `cpu_budget` it
  records follow a stated count.
- **Record.** The job holds `workers` and `cpu_budget` (the slots, each cap and which one bound).
  `workers` is the libraries that run at once when each holds one slot; with an exact helper count
  fewer do (four libraries on four slots with one helper each run two at a time), which the build's
  first progress line says beside its slots. Neither changes a library: the same request gives the same
  records for any number of slots, the partial record of a library that fails included. The budget
  counts the slots it holds for libraries that have ended (`Budget.quarantined`); the job does not
  record them.

The runs in the table below used the earlier rule, `min(tasks, cpu_count // 3)`: 8 workers on the build
workstation.

| Run | Libraries | Outer MCP job time | Driver time | Per library |
|---|---:|---:|---:|---|
| Run 6 | 36 | 4,221.50 s | 3,993.14 s | 244.30–1,072.73 s |
| Run 8 | 36 | 3,933.21 s | 3,931.40 s | 242.35–1,172.36 s |

The outer time is from the client's `build-result.json`; the driver time from `zero-shot-job.json`; the
per-library times from the per-layout records.

**Stage records** (`stages.py`, schema `kintsugi.stages/1`). Every per-layout record and the job carry
`timing`: the clock (`monotonic`), `cpus`, the ordered `stages` and a `total`. Two builds of one request
agree in the stages, their order, their facts and their counters, and differ in what was measured:
`identity.py` compares two finished jobs on exactly that (§3.4).

- **Each stage** has `wall_s`, `cpu_s` (the process, all threads), `thread_cpu_s`, `children_cpu_s`
  (descendants that ended and were waited for during the stage), `peak_rss_mb` and
  `children_peak_rss_mb` (largest so far: the kernel keeps no per-stage peak) and `workers` (how many
  library or probe processes the stage may run at once).
  - `processes_started` counts processes started with `subprocess` or `multiprocessing`, pool workers
    included, when the launch returns: a launch that fails is not counted, a worker that dies later is.
    It needs `sys.monitoring` (Python 3.12) and is null before that.
  - `native_processes_started` is always null: what native code starts (rocisa's assembler runs) cannot
    be counted from inside the process. Its CPU is in `children_cpu_s`.
  - Without the `resource` module the children and memory figures are null; the times remain.
- **`cpus`** has `machine`, `affinity` (CPUs the process may run on) and `available` (TensileLite's
  `availableCPUCount`: the affinity limited by the cgroup quota and `KUBE_CPU_REQUEST`). A stage's
  `workers` is the pool size the driver chose, not an allocation.
- **A library's stages** are `setup` (oracle, epilogue probe), `mode`, `sizes`, `seeds`, `search`, one
  `round` per round of the selection check (with its index), `final_test`, `attach` (required epilogue features
  only), `write`, `check` (loader and build check) and `publish`, each with the change in
  `derivations` and `scorer_calls` of the search's oracle and scorer. `attach` adds `trials` and
  `trial_derivations`: its trials derive with oracles of their own. A failed library keeps the stages
  it reached.
- **The job's stages** are `discovery`, `provenance`, `synthesis` (with `libraries`), `gate` (which
  probes the variants if no one has) and, after the sealed record, `record`, `freeze` and `verify`.
  A build through MCP starts with `request` (from the tool call to the job's start: the types are
  enumerated there, before the job is admitted) and ends with `reverify`, the job runner's own check.
  - `gate` and `freeze` spend nearly all their time parsing the libraries' logic files (the whole
    file of each MX library for the coverage check, every published one for the freeze). Each of the two
    loops reads a library's files and then judges it. In a build of the driver's command line the
    reading runs a few libraries ahead of the one being judged (`coverage.window`: at most one
    per check process), and what was read is parsed meanwhile by check processes on the build's
    CPU slots (at most one per slot; each is guarded while it parses and what its guard checked
    is counted in the session's audit; they open no file of the job). Every file is still read
    by the build's own process, in the order it was without them, and every library is judged in
    its turn with the parse of exactly what was read for it. The loop parses in place whatever a
    check process cannot give it as this process would have made it: a parse that raised (so an
    error and its words are the in-process ones), a value pickling could change (a set, a NaN),
    less recursion depth left here than the parse was given, a check process that died, a
    cancelled job. A file the coverage check read ahead is then parsed from the text stream the
    interpreter gives for an open file of those bytes, so it decodes, and fails, as there.
  - What differs from a build without check processes is when a file is read, not what is read.
    On a job the freeze refuses at some library, the libraries read ahead by then (at most one
    per check process) have been read too: their paths are in the session's audit, a read the
    guard refuses among them is recorded, and a file among them whose read never returns holds
    the stage where it would otherwise have ended with the earlier refusal. The coverage check reads an MX
    library's file to its end to hand its bytes out, where the parser alone stops at what it
    refuses. A library built with helpers has their audits read with its own files, right
    after them: that is their place in the order of a freeze without check processes, and
    what they say is taken when the library is judged. A library's files are thus read before
    the libraries ahead of it are judged, with or without helpers. What the freeze seals of a
    file read ahead is the hash of the bytes that were judged: a logic file, a record, a
    worker's audit or a helper's audit that changes after it was read is sealed as it was
    read, and `verify` reports the mismatch; a helper's audit that was another one while it
    was read is not the bytes its worker wrote, and the freeze is refused. (A helper's audit
    read in its library's turn, as without check processes, is judged from that read and
    hashed from a second one after the loop: a change that is still there then refuses the
    freeze, and one that was put back by then is not seen.) A library whose
    helpers are not accounted for ends the reading ahead as an error of a read does: it is
    refused in its turn, and nothing is read after it; its helpers' audits have been read
    even where a freeze without check processes refuses it for something else before it
    reads them. Nothing is read ahead of what could keep a reader waiting. From a library on
    whose file is not a regular file the freeze lets its check processes go and reads and
    judges library by library (the file's kind is asked without waiting for it; the library's
    files are then opened once more, in its turn). A helper's audit that is not a regular
    file, or whose open would wait, ends the reading ahead as well: its library is judged
    when no check process is left, with what was read for it, and that audit and those after
    it are read then, as without check processes, so none of its files is opened twice; the
    audit's kind is asked of its name before it is opened, so a writer waiting on a FIFO is
    not answered by the question. Three things are outside that. The question and the open
    are two calls: an audit whose name is given to such a FIFO between them is opened, which
    answers its writer, and left unread, and the read of its library's turn then waits for
    another writer, where a freeze without check processes reads what the first one wrote
    (a wait: no file is sealed by it that was not judged). A file read ahead is opened
    without waiting, and its open says so (`O_NONBLOCK`): a caller's audit hook that
    refuses such an open refuses a file it lets a freeze without check processes read.
    The interpreter's resource tracker, started with the first process a Python process
    spawns (library workers and check processes are spawned), keeps its pipe open for the
    life of that process: a file that is a link to that descriptor is waited for in its
    library's turn once check processes were started, where a process that has spawned
    none finds a link to nothing and refuses the library. An
    error of a read is raised at its library's turn, and nothing is read after it; an exit
    or an interrupt raised inside a read made ahead (`SystemExit`, `KeyboardInterrupt`) is
    no error of a read and is not held: it ends the stage at once, before the libraries
    read earlier are judged. Leaving the
    stage waits for the parses being made and ends no process; a check process that dies ends
    the use of the others (the interpreter's pool ends them) and the loop goes on in place.
    If a parse that was handed out had not reported by then, what the pool's processes checked
    did not all come back: the session's audit then holds a refusal for each of them and is not
    clean. After a death in the coverage check the job's verdict is failed for it; after one in the
    freeze, which follows the job record, the session's audit file says so. Both
    stages keep `workers` 1, which counts library and probe processes: their check processes
    show in `processes_started` and `children_cpu_s`.
  - The check of a merge of shares (§3.12), in `synthesis`, has the same check processes do one
    thing. A record of a share must serialize to the record file its library wrote; in a build
    of the driver's command line a check process writes the record down again and hashes it,
    a few records ahead of the one being judged (at most one per check process), from the
    bytes of the record as the merge read and hashed them. The bytes are handed out with the
    record's last member, the sha256 of each file its library wrote (`written`), left empty,
    so the digest a check process is asked for is not in what it is handed; a record whose
    bytes end in any other way than a share writes them is not handed out. The merge compares
    the answer itself with the digest the record states for its record file: an equal one
    spares it the writing down; with any other, or none, it writes the record down itself, so
    a record is refused only on the digest the merge makes. A check process is trusted for
    the digest it computes, as it is for a parse of the coverage check or the freeze: it is a
    process of the build that runs the build's code, guarded while it computes. It reads the
    bytes as UTF-8 and nothing else, so no codec is loaded for a record, and it opens no file
    of a share or of the job. The merge still reads, hashes and decodes every file itself,
    judges every record in plan order and copies every file. If the budget gives the check no
    slot it runs without check processes, as on one worker; a job cancelled while the check
    waits for a slot is cancelled. A check process that dies leaves the rest to the merge, and
    after a death with a record handed out and not reported the job's verdict is failed for
    it, as after one in the coverage check.
  - What the check processes rest on. No check process is started before the freeze's loop or
    the check of a merge has read 256 KiB or the coverage check has an MX library to check, on
    a Python older than 3.12, where a
    new pipe holds less than 64 KiB or the interpreter's path and arguments take more than
    half of that (an estimate of what a new process is sent at its start, not a bound on it),
    where the signal a pool ends its processes with is ignored or blocked, in a build with one
    worker, or in a build an MCP server runs (until its
    discovery runs on the same CPU budget): there the loops are the statements they are
    without this, and a caller of `freeze.freeze`, `coverage.report` or `shares.Merge.check`
    gets them too unless it
    states check processes as the command line does (`coverage.beside` and `coverage.checking`).
    There are at most `min(items, the build's workers, 128)` check processes. They run only
    while the build's process parses as a new process does: the first one tells its
    interpreter, text encoding, limit on integer digits and PyYAML's safe loaders, code and
    tables, and a process in which any of that was changed at run time where the comparison
    sees it (a constructor or resolver added, a function or class replaced) has no check
    processes and parses in place. A change it cannot see (another object under a name a
    function of PyYAML uses, code run during a parse that answers differently in another
    process) is outside what this supports, and the coverage check or the freeze of such a build can
    differ from the plain one. `verify` always reads and hashes in its caller's process (2 to
    3 ms a file).
- **`discovery`** (beside the stages) says what producing the matrix and the variants cost, measured
  where they were produced: the same figures as a stage, `computed` (false: read from the disk cache)
  and `in_run` (false: an earlier request of the same server produced them, so this job paid nothing).
- **`to_verdict_s`** is the monotonic time from the start (the request's, through MCP) to the verdict
  that is published, and **`freeze_check`** says what the freeze verification behind that verdict did:
  `verified`, `failed`, or `skipped` (nothing was written, or the freeze was refused). The CLI's last
  line ends with "(N s); freeze verified", "freeze verification failed" or "not frozen" for the
  three. `zero-shot-job.json` holds the stages up to `gate`
  and `discovery`, as the freeze seals it; the result `build_all` returns and MCP's `job.json` hold the
  rest. `elapsed_s` still stops before the freeze.
- Process-wide figures include every thread of the process, so jobs running together in one MCP server
  share them.

### 3.12 A job built as shares (`shares.py`)

The libraries of a job do not depend on each other before the late form libraries are planned, so
a job can be built by any number of hosts that share nothing while they build. There are two
commands, and no process waits for another:

```
driver --arch ARCH --out JOB --share K/N        # on each host, in any order, K = 1 .. N
driver --arch ARCH --out JOB --merge-shares N   # once, anywhere the shares can be read
```

In Python a share is `part = shares.Share(JOB, K, N)`, `part.reserve()`,
`build_all(ARCH, JOB, shares=part)`, `part.finish()`; the merge is
`build_all(ARCH, JOB, shares=shares.Merge(JOB, N))`. Only the command runs the session under a
guard and gives `finish` its audit: a share built without one is merged, and the checks of such a
job never pass: its verdict says that this share states no file-read audit of the session, or,
where no logic file is left in the job, that none was written (a verdict `failed`, given before
the sessions are looked at). A share or a merge is run in a process of its own, as the command is.

**A share** is an ordinary build on one host. It runs discovery and plans the whole job, as any
build does: every library of the first pass (the base types, the forms planned before synthesis,
the MX cases) in start order, longest first. The libraries are dealt like cards, library i of that
order (counted from 0) to share `i mod N + 1`, which spreads the long ones over the shares (with
fewer libraries than shares a share holds none and still writes its outcome), and the share builds
its own with the ordinary pool, workers, helpers and guards. It writes into a directory of its own,
`JOB.shares/K-of-N/<attempt>/` (16 hex digits), made by one exclusive `mkdir` below real
directories (never through a link), and nothing beside it. Its libraries are staged under
`tree/<the job's own name>/`: the generator's logic check reads the names of the directories above
a file (it skips a file below an `Experimental` directory and takes the nearest architecture or
chip-id directory), and with the job's name in its place it reads there what it reads in a plain
build. The records name the job's paths (`driver._worker` with `options["stage"]`), and so do the
audits of the libraries' guards and of their helpers' (`guard.LibraryFree.write`: a guard that
allows the tree of an attempt and denies the job names that tree's paths as they are in the job),
so both read as they do in a job built on one host. An access to the job itself is refused by such a
guard and is a violation in its audit, under the job's own path. In a share every record and every
audit is written as a new file, never in place of anything and never through a link: a link or a
pipe put where one is to be written makes that library end as one whose worker died. When everything
of the share has ended, the process writes the file-read audit of its session there and, last, `outcome.json`, whole
and never in place of another file:

| Part of `outcome.json` | Holds |
|---|---|
| `plan` | The sha256 of the plan in one canonical encoding: the architecture, the job's path, N, the scope, what the build has beside its tasks (the settings every worker gets, the roots its guards deny, the effective request), and every library of the first pass in start order with all its worker is given (search settings, pins and attachments, the scorer profile, its form, its MX plan) except what only a host decides (its helpers) |
| `libraries` | For each library of the share, its number in the plan, its type and layout, and the name of the file that holds its record as its worker returned it, with the sha256 of every file it wrote (`records/<number>.json`, a new file of the share, listed like the others) |
| `files` | Every file the share's directory holds when the outcome is written (the file-read audit of the session, whatever else is there), by its path there, with its sha256 and whether it is a library's own (`published`) |
| `host`, `fingerprint` | The host's name for itself, and what the host is (below) |
| `session` | What the command says of the file-read audit of its session; a merge reads the audit itself |

The outcome holds no record, so it is about a kilobyte for each library, whatever the records hold;
it may hold 16 MiB (`shares.MOST_OUTCOME`) and a file of a share 256 MiB (`shares.MOST`). A share
writes no outcome, and says why, if a library's file is not what its worker reported, if anything in
its directory is no regular file with one name (a link, a pipe, a file that is also a file of
something else), if it holds records already (an attempt is finished once: one whose `finish`
failed is dead), or if the outcome would be larger than a merge reads (then the job needs more
shares). A share without `outcome.json` is not complete, and nothing of it is ever read. A library
whose worker died is in the outcome as it is in a build on one host: a failed row without an audit,
which withdraws the job. A file no library reported (what a worker that died, or failed after it
wrote one, left in the tree) is listed like any other and goes into the job with the libraries,
where the build's own rules meet it as on one host: the withdrawal after a missing audit, the
freeze's refusal of a logic file that is no published library.

**The merge** refuses a JOB that exists before it reads anything: a job is made once, by one
merge. It runs discovery and plans the job itself, and it trusts no summary a share states of
itself. An attempt of a share is a real directory in `K-of-N/` that has the name a share gives one
and holds an outcome. Anything else there is not read and not counted: a directory without an
outcome, and another name, a link or a file, of which the merge says so in its progress output,
whether it then makes the job or is refused. For every share it takes the first attempt, in the
order of their names, that passes all of this, read and hashed before anything is created:

- its directory is reached from the job's parent directory step by step, each step a real
  directory that is the entry of the one before it and the directory it was when the merge first
  entered it, so no link is followed, also not one put there meanwhile; every file is opened by its
  full path and every directory that is listed is told to the guard of the merging process, so
  that guard checks what is read; a pipe in place of a file is refused without waiting;
- its outcome is of this job, plan and share, lists exactly the libraries the merge's plan deals to
  the share, and is of a host whose fingerprint equals the merge's;
- its directory holds exactly the files the outcome lists, each a regular file with one name and
  the sha256 stated there: a file that is not listed, is missing or differs means the attempt is
  not taken (a second name of the outcome itself, which its writer leaves if it is killed between
  writing and renaming, is the outcome);
- every record, read from its file in the share as that file is hashed (no key twice), is of the
  library the merge's own plan has at that number, and is an MX library's exactly when the plan
  says so; it names exactly the files such a library writes (its record, its audit, its helpers'
  audits, its logic file in its own directory, named after the problem type the record states),
  each marked in the outcome as a library's own; it serializes to its record file and states the
  sha256 its logic file and helper audits have;
- a record is of one of three kinds, and nothing else is taken: the row a build writes for a
  library whose worker died (no files), the record a worker returns for a library that raised
  (exactly its keys, no logic file), or the record of a synthesized library, which must state
  every setting the plan gave its worker, equal by type and by value: the architecture, the search
  settings, the pins and attachments, the scorer profile if the plan gives one (the sha256 of the
  profile the scorer builds from the plan's device record and launch policy, as a worker builds
  it), and the form and the MX plan exactly when the plan gives one. A record that leaves a
  setting out is refused;
- every audit, parsed from the bytes that were hashed (no key twice), is the document a guard
  writes, of a guard that allowed the share's tree and denied the job and every root the plan
  denies; and what a record says of its audit and of its helpers' audits is held to those
  documents: the process of each, how many paths it opened and how many reads it was refused, and
  what each helper sent of its own audit. Whether the library read no existing logic, the record
  may deny where every document is clean (its helper pool knows what they do not show: a helper
  that was not given all that was installed); it may not affirm it where a document holds a
  refused read or a helper did not end well;
- what the build reads of a record once the job is made (its rows, the coverage check, the freeze) has the
  kind it is read as, an object or a list of objects, and the job's row of it (`driver._summary`)
  is made here once;
- a file no record names lies where a library of the share leaves one: at the top of the tree, in
  the directory of one of the share's own libraries, or under the name of an audit of one. A name
  the build itself writes in the job (as a file or as a directory), a logic file at the top, and
  a file anywhere else are refused;
- it brings no file into the job under a name that a share taken before it brings, or has as a
  directory: then the later share's next attempt is tried, and that share is named.

What the job says of a share's session is derived from the file-read audit of the session itself (its digest, the
number of reads its guard refused), which must be the audit of a guard that allowed the attempt's
own directory; a share's own word of it must agree. A complete attempt stays the share until its
directory is removed: to replace one (a library of it failed for a reason that is gone), remove it
and build the share again. If a share has no such attempt the merge ends with an error that names
every share to build again, with the reason, and has created nothing. Otherwise it makes JOB by one
exclusive `mkdir`, copies the trees of the shares (the libraries' own files in plan order, then
whatever else a tree holds), hashing the bytes it writes against the outcomes once more (a file
that changed since ends the merge; never in place of a file), and goes on exactly as a build on
one host does after its first pass, with the same code: the late form libraries (planned against
the headers of the built libraries and built by the merge's own pool), the audit rule, the
problem-type coverage check, the job record, the freeze and its verification.

- **The job record** of a merged job has one more section, `shards`, sealed with it: the number of
  shares, the plan's digest, the sha256 of the fingerprint and, per share, the attempt that was
  taken (the name of its directory, the sha256 of its outcome, of its host's name, of its
  fingerprint and of its CPU model, its session as its audit holds it, how many complete attempts
  there were and which were passed over). It holds no host name, no path and no text of a share:
  an attempt's name is 16 hex digits, what the guards deny is in the fingerprint as digests, and
  why an attempt was passed over is told while the job is merged. Nothing of `JOB.shares` is
  inside JOB, so the freeze is unchanged, and the audits in JOB name the job's own paths.
- **The verdict** counts the session of every share beside the merge's own: a share without a
  file-read audit of the session, or one whose audit holds a refused read, is a reason in every
  verdict that reaches the sessions (a job in which no logic file is left is `failed` before them,
  as on one host). That a registered dataset was withheld from the build
  (`attest.denied_to_synthesis`) is not proven for a merged job: the guards of the shares' sessions
  are not in it.
- **The fingerprint** (`shares.fingerprint`) states what a record depends on besides its task: the
  toolchain record of the provenance, the compiler it is probed with (the name and sha256 of the
  file the generator's loader resolves, through its links: two compilers can answer the probes
  alike) and the HIP version the generator builds for; the generator digest and a digest of what
  the generator bundles beside its sources (its known-bugs list); the source digest and a digest of
  every file of the package; the scorer module, which must answer for the architecture, its
  executable and what its probe says of the architecture; the Python, NumPy, SciPy and YAML reader
  versions; the CPU model; the sha256 of every variable Kintsugi and the generator read of the
  environment (`KINTSUGI_*` except those that only say what one host may use, which are
  `KINTSUGI_CPU_BUDGET`, `KINTSUGI_WORKER_MEMORY_MB`, `KINTSUGI_COVERAGE_CACHE`,
  `KINTSUGI_MX_WORKERS` and `KINTSUGI_CACHE_DIR`; `Tensile_*`, `TENSILE_*`; `ROCM_VERSION`,
  `ROCM_PATH`, `HIP_PATH` and the other names of `shares.GENERATOR_ENV`, the switches of the
  generator's own tools among them); and the sha256 of what the host's guards deny as the host
  resolves it. A share or a merge on a host that cannot state a part (a host whose kernel names no
  CPU model, for one) refuses to build. The merge takes a share only if the fingerprints are equal;
  `--mixed-cpus` lets two named CPU models differ and the job says so (identical results across
  CPU models are not claimed).
- **Nothing is shared but a prepared cache, and nothing a fingerprint cannot state is used.**
  For the time its build
  runs, a share or a merge switches a configured coverage cache (`KINTSUGI_COVERAGE_CACHE`) off for
  its process and the ones it starts, says so in one progress line, and puts the setting back when
  the build ends; making a `Share` or a `Merge` changes nothing in the process. A cache that lies
  inside JOB or `JOB.shares` is refused, and so is one that is switched on while the build runs.
  One cache is left on: a prepared one that the process only reads
  (`--coverage-cache DIR --read-only-cache`, §3.1). The share or the merge then plans from the
  rows one prepare step probed, or stops, and writes none; the processes it starts are still
  given no cache, and the cache must be that one, read only, from the first step of the build to
  its last: its settings are held for the build, and a call that would change them is refused
  where it is made. The command refuses a cache that a share or a merge would write.
  Its discovery probes within the CPU budget of the build. Refused before anything is made: a
  compiler launcher (`Tensile_ASM_COMPILER_LAUNCHER`, `Tensile_CXX_COMPILER_LAUNCHER`: a program of
  the host that runs in front of the compiler, which no fingerprint states); the generator's debug
  output (`ENABLE_DEBUG_STINKYTOFU_ASM`, `ENABLE_DEBUG_STINKYTOFU_LOGICAL`: written into the working
  directory, which hosts may share); a JOB inside the installed package, the generator or the
  rocisa module, which every host reads whole to say what it is; and a share whose tree path, with
  the 1024 bytes a library needs below it (`shares.ROOM`), would be longer than a path may be: on
  one host the same library has a shorter path and would be built. Scratch files (probe journals,
  assembler and MX scratch) are in the system's temporary directory and removed, as in any build.
- **A host that dies, an allocation that is cancelled, a share that is killed** before its outcome
  leave a directory without one. That share is built again (a new directory; the old one is never
  read) and the job is merged then: this is the retry and the resume of a job built this way. There
  is no lease, heartbeat, claim or coordinator, and no work moves between hosts while they build.
- **What a build on one host has stands here too.** Each library runs in a process of its own
  under its own guard, whose audit is copied and sealed with it; a missing or failed audit
  withdraws every library of the job; the freeze seals exactly the bytes the workers reported.
  The trace review (`attest`) refuses a job with a `shards` section: one trace of the merging
  process cannot show what the shares read, so the external audit of the acceptance check is not available for such a
  job.

**What it does not do.** Each share, and the merge, runs discovery itself: N shares pay it N times
in parallel and the merge once more. Rows a long-lived Python process already holds in memory
(probed, or read from a cache earlier) are used by a share or a merge run in that process, as by
any build of it: the command is a process of its own. Every host must resolve JOB to the same path:
records name the job by it. The late form libraries are built by the merge alone. A merge
whose command did not end with its verdict line (it failed, or was stopped) may leave JOB behind:
part of a job, or a job that is frozen and verifies but whose command wrote the file-read audit of its session
after that. In either case remove JOB and merge again; the shares are not changed by a merge. A
share whose command is killed does what a build on one host does then: the processes it started
are not ended with it and are to be ended before the share is built again; what they still write
goes into the dead attempt, which nothing reads. A helper of a library that was killed can write
its audit after the outcome: a merge that lists the attempt after that refuses it and names the
file. A file with two names in a share (a library that was killed while it published) is refused,
and that share is built again. A build and a merge do not both write one job: a build (the
command, a Python caller, the MCP call, which leaves a named directory to its build) makes a
directory that is not there by one exclusive step, and is refused where the directory is there and
has shares beside it, which is where a merge has made it; a command's own directory is its own for
that build only. Two plain builds that both find one directory empty are not kept apart, as before
this change. Where a share's tree holds a file at a path a late form library writes later, that
library's record and audit are written over it, and a file at the place of its logic file makes
that library fail (a logic file is never published over a file); a library of a share leaves
files in its own directory and under its own audit names only, so this takes a share that was
altered. A share is trusted as a whole: an attempt replaced entirely
by a consistent forgery is not told from a real one, and the digest each share's command prints,
which the job seals as `outcome_sha256`, is what an operator compares. The fingerprint does not
cover the shared libraries the compiler or the scorer loads, nor the path at which the scorer
module is installed, which a record names: all hosts use one checkout and one toolchain
installation at one path, since compilers that load different libraries can take different
kernels and the search then selects others. A share and a merge write nothing outside their
directories and the system's temporary directory, but for what any build of the checkout may
write: Python's bytecode caches, and the index refresh of the `git status` its provenance runs.

---

## 4. Mathematics and statistics: reading the outputs

### 4.1 What each number means

| Quantity | Definition | Meaning | Not meaning |
|---|---|---|---|
| `u(k,x)` | ideal_us / model latency (unclamped) | Model fraction of the size's roofline | A measured efficiency |
| `E[k,x]` | u / best shortlist u | Within-model ratio to the best synthesized kernel | Ratio to the true optimum or to shipped kernels |
| best-member throughput loss | 1 − max over S of E | What selection, the online bound and the cover optimize | What the runtime launches |
| throughput loss of the dispatched kernel | 1 − E of the runtime's pick | Predicted throughput loss from library choice and dispatch; used by the verdict | GPU slowdown |
| dispatch loss | per-size dispatched − best-member throughput loss | What the runtime's order costs | A difference of two worsts or p95s |
| unseen stats | `stats` on unseen sizes | A model **diagnostic** on unseen *sampled* sizes; adaptively used for stopping (§3.4) | An unbiased estimate, or a bound on unsampled sizes |
| worst-case throughput loss | Max throughput loss found by the worst-case search | Lower bound on the true worst model throughput loss | An upper bound |
| `certified_ratio` | value / online UB | Lower bound on the fraction of the best same-size facility value, on the fixed final matrix | A guarantee on the greedy sequence or on throughput loss of the dispatched kernel |
| MILP `integer_kernels` | Minimum cover at floor c | Fewest kernels any set needs for the floor on train, once proven optimal | A target count |

### 4.2 Why these choices

- **Geometric means** (fitness; GPU aggregates): ratios are multiplicative, so a 2× win and a 0.5× loss
  cancel.
- **Log-space sampling:** equal mass per octave.
- **Worst and p95 limits** (0.05 / 0.03): an out-of-box library must not have a bad corner. The mean is
  near-free once the floor holds. In the final round (`rounds[-1]`), MI training mean throughput loss was
  0.001975–0.003517 in run 6 and 0.001842–0.003090 in run 8; the largest unseen means were 0.006070
  (int8 TN) and 0.006603 (fp8×bf8 NN). The thresholds are policy choices; they were not derived from
  data.
- **Disjoint splits:** unseen and routing sizes never enter the **kernel-choice objective**. That
  does not make them unbiased: the routing sample picks the MAC route and band count, unseen results decide
  when to stop (up to five looks), and train grows with the failing sizes found (finding M3, §3.4).

### 4.3 What holds, and what does not

**Holds, on the model:**

- every training and unseen size is served by a selected kernel or reported uncovered;
- a size that a selected kernel admits without a model score is counted apart (`missing_scores`), never
  as uncovered;
- the verdict lists every failure among the checks it performs: an uncovered size and a served size
  without a score each fail the selection check;
- the MILP gives the true minimum floor cover size when its status is optimal, and the LP count bound
  (when the LP solves) is a valid lower bound;
- the online bound is a valid upper bound for any set of that size on the fixed final best-member matrix
  and base weights.

**Does not hold:**

- No library has passed its selection check in any run.
- No (1 − 1/e) or other approximation guarantee holds for the shipped sequence.
- No bound exists on unsampled sizes. Unseen statistics are not an independent test; the final
  test sample is kept out of selection and scored once (§3.10).
- No bound exists against shipped kernels or hardware.
- The Saturate floor and the DRO reweighting are heuristics; neither minimax nor CVaR throughput loss is solved.
- Correctness of the generated code is not checked on CPU.
- MAC throughput loss is roofline throughput loss, from an unvalidated model.
- Within each group, Origami's gfx1201 profile gives identical costs, so fp16 and bf16 get identical
  libraries, and so do the four 8-bit float types.

---

## 5. Design decisions

1. **Origami (Prediction) libraries only.** There is no size table, so the library answers any MNK by
   ranking at run time.
2. **The generator is the legality oracle.** No hand-written rule set; coverage adds assembly.
3. **Throughput loss is relative to the shortlist's best kernel,** within one model. MI selection uses the best member;
   MAC fallback selection and the verdict use the dispatched kernel.
4. **Saturate before facility location,** and no kernel cap.
5. **Replay the runtime's order** for the verdict, stopping and MAC selection. This was needed for MAC from the start
   and for MI after runs 4 and 6.
6. **Encode model blind spots as runtime predicates** (read width, MAC size predicates).
7. **Unseen and routing sizes never enter the kernel-choice objective.** They still influence the run:
   the routing sample picks the MAC route, and the unseen sizes decide stopping (§3.4).
8. **Capability rule for undetermined searches.** "Exhausted search = not supported" was rejected as a false
   exclusion, and "exhausted = fail" as too strict. Assembling the bare mnemonic separates "instruction
   missing" from "search failed".
9. **MAC fallback after an unusable MFMA.** On gfx942, f64 and complex have a legal MFMA that Origami does
   not model, so they are supported through MAC kernels instead of being reported as not buildable.
10. **A request's MX fields restrict the MX cases and never replace the base libraries.** `mx` means
    “has an MX block”. The restriction is recorded in the scope because the coverage check is replayed from the
    job record. A job that states no MX field keeps every MX case in its coverage check, and a restricted job
    is never architecture-complete (§8.2).

---

## 6. Enforced by code/MCP versus prompt or runbook

Updated by the move of the checks into code after `9ee8eda` ([history §4][h-4] marks each item). "Code" means the step runs or
is checked by the driver or the server, and a failed precondition refuses the next step.

| Step | Where it lives now | Notes |
|---|---|---|
| Type enumeration, all supported types | **Code** (`coverage.matrix`, `build_all(types=None)`) | The MCP passes `types=None` for an unrestricted all-types request and explicit labels for a subset; the agent cannot pass a type list. The matrix can be cached on disk (`--coverage-cache`), keyed by arch, toolchain, generator, sources and scorer; a cached matrix is used only if its digest matches and it holds every label and layout of the table with well-formed verdicts. The driver's `--prepare` fills the cache with the matrix, the forms and the MX cases and checks that each reads back as probed; with `--read-only-cache` a build plans from it or stops, and neither probes nor writes (§3.1) |
| Request constraints | **MCP** (`_zero_shot_plan` in parse and build) | Structured or prose. A field must select a supported build or prompt a question. The MCP records the constraints in `effective_request` and `scope` (§8.2). Parse and build return the same `effective_request` and no best_kernel/80 %/600 s defaults; the build seals it in the frozen job record |
| Scorer check | **MCP** (`capabilities.modes.library.origami_ranking`, per arch) | Every arch Origami names without `arch`, each with its own reason when it has no profile; `device_profile.status` is `matches_runtime` for device properties, `nominal` for a nominal record, else `unknown`. A build refuses an arch whose probe fails |
| Refusal of logic-tree tools | **MCP** (`_refuse_library_free`) | `find_logic`, `rank_kernels`, `optimize_gemm` |
| No read of existing logic | **Code** (read guard (a PEP 578 audit hook) in the server, the driver CLI and the workers; withdrawal if any worker's file-read audit is missing or unclean; `file_read_audit.session` in the job: a missing or inactive session read guard or a session violation causes the job's build checks to fail; the server refuses to start without all three device masks) + **CLI** (`attest`: strace review with per-process cwd, bound to the freeze and to the job) + **operator** (running strace, `KINTSUGI_DENY_PATHS`, device-node hiding, fresh dir) | Python hooks miss some `dir_fd`-relative and all native access; native code is visible only to strace. `attest` refuses a job that was not traced and a trace that does not show the job's server, job record and workers (each a descendant of the server, writing its record and exiting); a line it cannot read or a path it cannot resolve makes the review inconclusive; the descriptor path of an open is checked, so a link into a denied root is a violation, and one that is cut off is inconclusive. The record is not trusted later: the acceptance check reviews the kept trace against the frozen job again. A second `rename` path and hard links are not examined. No sandbox |
| Legality (derive + codegen; assembly in coverage) and `logic --check-all` | **Code** | Enforced |
| **Stream-K** | **Code, in-process**: searched parameter `sk` of MI and MAC kernels (`StreamK` 3, 4 or 5, else `GlobalSplitU=-1`); when specified, `kernel_parameters.StreamK` fixes the value for every kernel | By default searched per kernel: base starting kernels off, each mode started from legal parents. With a pin: set on every candidate, checked on every selected kernel; a type that refuses it fails (§6.1) |
| **Kernel features** | **Code** (`genes.py`): every catalog parameter is a searched parameter, pinned or excluded; each feature value is probed on the target | A value TensileLite refuses or drops is recorded, not searched. The record lists the searched parameters, domains, usage and where the model was blind (§3.3) |
| Search, selection, round loop, selection check | **Code** | Limits fixed in `DEFAULT_LIMITS`, recorded in the job as not overridable and refused as an option. Missing model scores (train, unseen, worst-case) count against the selection check and are reported apart from unadmitted sizes; sizes above the limit are split dense/local; a final test sample is evaluated once after the rounds and must also pass. The dispatch replay ranks with the scorer's own CU count |
| Job verdict | **Code** (`driver.verdict`, sealed by the freeze; `driver.final_verdict`, recomputed by the job runner) | `checks_passed` / `checks_failed` / `failed`. `checks_passed` needs the outcome `built`, a session under an active read guard with no recorded violation and workers that ran the recorded search settings, besides the rows, the coverage check, the audits and the build record. The published verdict also needs the freeze to verify under the digest the build issued. The job state and the first text line of the tool result follow it |
| Provenance | **Code** (`provenance.py`) | Commit and dirty state (pathspec-limited git before the guard), source, scorer and toolchain hashes, limits, the search settings the workers ran with, required settings, masks and device nodes; anything unavailable, or recorded as a status without its values, causes the job's build checks to fail |
| Problem-type coverage check | **Code** + **MCP tool** | Every ProblemType key of the header, read as TensileLite reads it (§3.1); an attached required field passes only if its pattern was requested and the target's evidence carries that value for the library's types (§6.1). A failed problem-type coverage check causes the job's build checks to fail |
| ProblemType key classification | **Code** (`axes.py`) + tests | An unclassified key stops the coverage check; evidence is checked against the sources by tests |
| **Epilogue/prologue fusions** | **Code** probes the default epilogue before search, per (type, layout), all-or-nothing; no costing. When `epilogue` is specified, the build skips this probe and attaches the required epilogue features after selection (§6.1) | Fusions as request fields are refused with a pointer to `required_settings` |
| Forms (scaled, converted, swizzled, AmaxD, grouped, aux, gradient, …) | **Code**: probes, plan, synthesis and check; `build_all(variants=)`, driver `--variant`, `kintsugi_build_library {variants}`, `kintsugi_problem_type_support {variants: true}` | Probed per layout and counted per class; built when the job names them; `architecture_complete` needs a library for each supported form. The job stores the rows in `coverage-forms.json` and their sha256 in its coverage check |
| MX cases and 4-/6-bit types | **Code** (`mx.py`): staged verdicts, one library per supported case, the MX artifact check, part of the problem-type coverage check | The launch stage is never run: each case carries its request, and a bench command where the bench can make it (§3.1) |
| Freeze (hashes, `FROZEN`, read-only) | **Code**, the build's last step; `kintsugi_freeze_check`, `freeze verify` | Each published file is first reconciled with its worker's record, audit and validated sha256 (§3.11), and every file, record and audit with the sha256 its worker returned to the build, so the freeze cannot seal bytes that were not validated or a kernel list that is not the file's. The coverage check's form rows (`coverage-forms.json`) are frozen with the records. Read-only modes are not tamper-proof; the hashes are what verify |
| Evaluation sizes (drawn after the freeze is verified) | **MCP** `kintsugi_evaluation_sizes` | The architecture and the library list determine the seed; identical inputs and draw settings reproduce the sizes. The set of evaluation sizes is published atomically, once. A later call recomputes the set and refuses a stored set that differs. Fresh draws are made inside the caps and exclude every size a search of the job gave its scorer, read from the frozen records (splits, probes, worst-case samples, feedback, and the sizes a failed search had scored); sizes above the limit that remain are a separate diagnostic sample. A library without a size history in the freeze, or caps that leave a library without a fresh case, refuse the draw |
| Evaluation plan (timing cases whose two sides differ only in their library directory, UID capture, library-load proof; timing cases under each planned run-time condition; request assumptions) | **MCP** `kintsugi_evaluation_plan`, from the default methodology (§7), overrides of it or a replacement | Every bench flag comes from the methodology document, none from code, and the plan records the effective document, its source and every overridden value. The request each rendered command states is derived from it; a condition the methodology does not state, or a base case that is not the client's default request, makes the plan diagnostic (§3.11). No correctness test is planned: a configuration TensileLite accepts is taken as valid. Each template must bind what its step is about (for timing the case, the library and every setting), setting values are type-checked, unknown steps, settings and fields are refused, and rendered commands must tell cases apart. Commands are plain words with plain placeholders; a `hipblaslt-bench` option carries only the setting it means, with values and counts the bench accepts; every rendered command is checked before publication. Flags are validated only against a supplied `--help` capture that lists every option a command emits, with a value only where it says so. A registered step that no plan renders is refused. Published once (exclusive create); `plan_sha256` is the receipt |
| GPU build and timing | **Operator**, from the plan | Outside the MCP; no GPU result in this pass |
| Results, UID isolation, replay of the kernel selection | **MCP** `kintsugi_record_evaluation`, with the receipt | Rows carry the freeze digest and `plan_sha256`; each call is stored as a result set and the evaluation is re-derived from the plan, the freeze and the stored result sets (`evaluation.review`): the latest result set is the one evaluated, and earlier ones stay listed. One result per planned step and no unplanned one; the executed options equal the plan's; each zero-shot timing row names a launched UID of that library and each baseline row a UID that is no frozen kernel; a positive time on both sides and a finite ratio; the load proof lists every frozen library. A plan that is not what its inputs produce is refused. The kernel match check covers every planned case with `rank_configs`' own order, under the request its command states; the baseline has its own kernel match check, unavailable until a replay of the baseline's dispatch exists, which keeps the results incomplete; a missing UID is not an agreement; a replay by another scorer module than the frozen job's, or an unavailable scorer, is unavailable. Inputs are regular files inside the work directory or an `--evaluation-root`, bounded in number and size |
| Acceptance criteria and the acceptance check | **MCP** `kintsugi_acceptance_check` (advisory); criteria (`kintsugi.acceptance-criteria/1`) attached to the plan only | Every check is re-derived. Each criterion is evaluated on the paired measurements of the fresh cases; a missing measurement makes it unavailable. The cases under a run-time condition are summarized apart. `baseline_kernel_match` is its own check. Acceptance is blocked by unvalidated flags, an external audit that is malformed, unbound or inconsistent with a fresh review of its retained trace, or a registered dataset whose recorded read-guard rules do not establish that the session and every worker were denied access. Changes nothing; `unavailable` is not a pass |
| External dataset | **MCP/CLI** registration in the plan, after the freeze | Records the sha256 and whether the session's read guard and every worker's, as recorded, refused the file (an allowed root inside a denied one counts as readable). Registered only: no case of it is planned. Its rows are read once to count those outside the planned cases and outside the recorded sampling domain (§3.11). The server never reads a path it is denied; such a file is registered with the CLI in a separate process |
| New-arch scorer profile | **Code**: built from Origami's table and a device record; the probe names what is missing | Recording the device's properties is manual (a GPU-side read of `hipGetDeviceProperties`) |
| Evaluation records (issued freeze, plan receipt, history of result sets, one lock) | **Code** (`records.py`) and the **MCP** session | The evaluation tools serve a job only while its directory holds the freeze digest its build issued. The plan's receipt (`kintsugi.eval-receipt/1`) is retained in `evaluation/receipt.json` before the plan: a plan that is missing or is not the one it names is never replaced or read, and the session keeps the first receipt of a job. Whenever the plan is read, Kintsugi checks the frozen read-guard rules for the session and every worker again to determine whether they denied access to the dataset. Result files and stored records are read strictly (a repeated JSON field or a non-finite number is refused); a row with a number out of range is named as malformed and not stored; every stored row is validated again on read. Each result set (`kintsugi.eval-ingest/2`) names the sha256 of the one before it, and the summary (`kintsugi.eval-results/3`) names the result set it evaluates with its sha256 and lists every result set with its status, malformed count and kernel match. Planning, recording and the acceptance check take turns under `evaluation/.lock`. The files stay rewritable by their owner: a change shows only to a caller that kept the freeze digest, the `plan_sha256` or the `result_set_sha256` |

### 6.1 Required settings

Optional settings that every library of a zero-shot build carries (`advisor/zeroshot/always_on.py`).
Omitted (`None`, `{}`, empty lists), the build is unchanged.

**How they are given.**

- **MCP:** the `required_settings` argument of `kintsugi_build_library`:
  `{"kernel_parameters": {"StreamK": 0|3|4|5}, "epilogue": "shipped" | [pattern, …]}`.
- **Server:** `--required-settings JSON`, the default for every build of the session. It needs `--no-existing-logic`;
  on a server without it, a `required_settings` call argument is rejected as invalid arguments. The call argument
  and the server default are merged: patterns are united, and a parameter pinned to two values is an error.
- **Python/CLI:** `build_all(always_on=…)`, `synthesize(always_on=…)`, and
  `python3 -m kintsugi.advisor.zeroshot.driver --arch A --out DIR [--type L]… [--pin NAME=VALUE]…
  [--attach PATTERN|shipped]…` (it refuses a non-empty `--out`).
- **Validation:** `always_on.parse` raises `AlwaysOnError` (invalid arguments over MCP) for unknown
  keys, pins or patterns, a pin that is not an integer in its allowed set, an `epilogue` that is
  neither `"shipped"` nor a list of names, and `BiasDataTypeList` without `UseBias`.

**Required kernel parameters (fixed before derivation).** `StreamK`, with TensileLite's
`ValidParameters` values {0, 3, 4, 5}, and
`UseDualFMAC` with {0, 1} (`genes.PINNABLE`; a test pins both to the registry). `UseDualFMAC = 0` builds
a library without the dual-issue form: with the same seed it holds the same kernels as the default
build (§3.3), which is the pair to time against each other.

- The pin is set on every MI and MAC candidate **before** TensileLite derives it, so legality,
  MAP-Elites and Origami's ranking see it (§3.3). A `StreamK` pin is also set on the probes of what the
  target takes; a `UseDualFMAC` pin is not, because it must not change the search.
- `check_pins` requires every selected kernel to carry the pin as the runtime and Origami read it
  (`scoring.runtime_fields`), before and after any attachment. A candidate TensileLite derives without
  the pin (dual-issue on an odd thread tile) is refused when it is derived.
- A type with no legal pinned starting kernel **fails**, with the pin named in the reason; the job lists it in
  `required_settings.unmet`. A pin is never dropped.

**Required epilogue features (attached after selection).** The patterns are `Activation` (sets `Activation` and
`ActivationType`), `UseBias`, `BiasDataTypeList` (needs `UseBias`), `UseScaleAlphaVec`, `UseScaleAB`
and `UseScaleCD`; `"shipped"` means all of them.

- With any pattern requested, the type is synthesized **without** the default epilogue, so the patterns
  cannot influence selection. Origami does not model them, and they are not costed.
- **Evidence:** `advisor/zeroshot/shipped_patterns.json`, surveyed **offline** from shipped logic headers
  (`python3 -m kintsugi.advisor.zeroshot.always_on LOGIC_ROOT`), committed as data and installed by CMake.
  It is keyed by each file's `ArchitectureName` and tried in order: the target's Origami libraries, then
  its other logic, then all shipped logic. The record names the source. The worker's read guard allows exactly
  this file, so synthesis still reads no logic tree.
- **Legality:** after selection, `attach` builds the ProblemType with the patterns the evidence turns on
  and re-derives every selected kernel. It tries all of them first, then adds them one at a time, keeping
  each that TensileLite accepts. A pattern is refused if any kernel becomes illegal or any tile field
  moves (`TILE_FIELDS`: tile, DepthU, instruction, wave and work groups, split, Stream-K, vector widths,
  prefetch, LDS buffering).
- **Refusals** are recorded per library (`required_settings.refused`, with reasons) and per job
  (`required_settings.unmet`); nothing is forced. If nothing attaches, the library is written without an
  epilogue.
- The file name and header follow the attached ProblemType. Each kernel record uses the
  re-derived legality result and keeps the digest of the original legality result as
  `search_certificate_sha256`. `epilogue` reflects the attachment.
- **Scaling.** Attaching `UseScaleAB`/`UseScaleCD` adds scaling support to the base type's library.
  The scaled variant itself is a form with a library of its own (§3.1): a `scale_ab` request, or a
  job that names the form in `variants`, requires it to be generated. The problem-type coverage check accepts an
  attached header only if the job requested the pattern and the target's evidence sets exactly that
  value for the library's types.

**Evidence so far (CPU only).** `StreamK=3` is legal for every supported gfx1201 type tried. The gfx1201
Origami evidence turns on activation, bias [S,H] and the alpha vector for HHS; activation, bias [S,B] and
the alpha vector for BBS; every pattern for the 8-bit float types; activation and the alpha vector, but no
bias, for I8. No GPU build or verify has used these settings, and the 50-library fp16 regression was not
re-run (the omitted path is code-identical).

---

## 7. The default evaluation methodology

The method of [history §3.3][h-3.3] is now the default of `kintsugi_evaluation_plan`
(`advisor/zeroshot/default_methodology.json`, schema `kintsugi.eval-methodology/2`). It is one
document for every architecture, and it can be overridden entry by entry or replaced; the README's
"Evaluation methodology" section lists every setting and how to change it.

| Setting | Default | Evidence |
|---|---|---|
| Initialization | `trig_float` | Owner instruction; the perf problem sets (`clients/scripts/performance/problems/`) and geko. Not in the product run records |
| Rotating buffers (data cache) | `--rotating 512` | **Documented:** `TESTING.md`, the perf problem sets, geko, every product row examined |
| Instruction-cache flush | off (no `--flush`) | **Inferred.** No product record states it; off is the bench's default and what the perf problem sets leave, on is the tuning default. [history §3.3][h-3.3] measured both: 0.896 against 0.903 |
| Warm-up | `--cold_iters` = `--iters` | **Documented:** the perf problem sets and the product runs of the architecture the dashboard reports. One newer run on another architecture holds a fifth; [history §3.3][h-3.3] measured both |
| Timed iterations | per case, `⌈100 ms / (max(T_compute, T_memory) + 6 µs)⌉` | Rule documented by the product dashboard; the two constants are **inferred** ([history §3.3][h-3.3]) |
| Timer | host (no `--use_gpu_timer`) | **Inferred:** the bench's default |
| Solution selection, scalars | `--algo_method heuristic --requested_solution 1`, alpha 1, beta 0 | Every product row; the bench's defaults |
| Run-time conditions | one fresh size each; arguments per condition (below) | **Inferred** count; arguments from the bench's option table and in-tree documents, none guessed |
| Aggregation | geomean of baseline time over zero-shot time, fresh cases | The dashboard's relative performance; [history §3.1][h-3.1] item 6 |

What differs from the earlier runs, and why:

- **Fixed counts, not `--adaptive`.** [history §3.1][h-3.1] timed five adaptive repetitions; the product recipe fixes
  the count per problem, and no product lane uses the adaptive mode (`TESTING.md`). The default
  follows the product recipe, as [history §3.3][h-3.3] did. One plan entry is one measurement.
- **Device limits.** [history §3.3][h-3.3] sized the counts with limits measured on its own device (table in §3.5).
  The default takes the nominal limits Kintsugi already holds for the job's architecture
  (`advisor/models.py`) and records them in the plan (`methodology.derived.device`), so the same
  document serves every architecture. Nominal limits can therefore give a case another count than
  [history §3.3][h-3.3]'s: only the compute term of the rule scales with the peak rate, and the memory term, the
  fixed overhead and the rounding can leave a count unchanged. A `device` in the rule, or a fixed
  count, overrides them; an architecture without nominal limits needs one of the two. A `device`
  names its peak rates by the model's type classes (`models.PEAK_CLASSES`); another name is refused.
- **Type flags.** The bench's names of a problem's types come from a table in the document
  (`type_names`), checked against the bench's parser by a test. A type without a name there (a
  half-precision compute type, the 4- and 6-bit types) is refused, not guessed.
- **Library directories.** Each side's command names the library directory of that side
  (`library_dirs`, by default `evaluation/libraries/zero-shot` and `evaluation/libraries/baseline`
  under the job directory). The two sides of a case differ in nothing else, and a result row
  reports the command as planned, so a run cannot time one side with the other's library and
  record it as planned. Stage the built libraries there, or override the paths before planning.
- **Environment.** The default command starts with `env -u` for `HIPBLASLT_TUNING_FILE` and the
  two selector variables [history §3.3][h-3.3] cleared. With the tuning variable set the bench flushes the
  instruction cache without `--flush`, so a recorded "flush off" would not describe the run; a
  `hipblaslt-bench` command that does not clear it is refused.
- **No verification step.** The default holds timing and the library-load proof only (§6).
- **Library-load proof.** Its command, `sha256sum -c libraries.sha256`, checks the frozen logic
  files and passes without a built library. Which library a timing process loaded is shown by
  what `load_evidence` describes, which the plan repeats with each side's directory: one launch
  per side with `HIPBLASLT_LOG_LEVEL=4`, whose log names the directory, and the digests of that
  directory (as [history §3.3][h-3.3] did), besides the launched UID of every zero-shot row.
- **Command checks.** A command is plain words with plain `{name}` placeholders. For
  `hipblaslt-bench` each option carries only the setting it means (`--iters` the iterations,
  `--flush` the instruction-cache flush, and so on), the initialization and the type names are
  ones its parser accepts, and counts fit its signed 32-bit integers. Every rendered command is
  checked again before the plan is published; with a `--help` capture, every option it emits
  must be listed there and take a value only where the capture says so. Another executable is a
  replacement runner: its commands are checked for structure and against its capture.
- **Run-time conditions.** A methodology states them in its `conditions` section, placed at
  `{condition}` of the timing command (§3.11), each on `condition_sizes` fresh sizes (default 1,
  inferred: no document says on how many; a maximum, fewer when fewer fit). The product run
  records examined were read for the alpha, the leading dimensions, the strides and a
  workspace: they hold alpha 1 and the packed layout and name no workspace. The default
  therefore takes each argument from the bench's option table and a value only from a bench
  input for timing or, for a parameter, from those records (the bench's default where they
  hold none). The guides show examples of options, which are no values to time:

  | Condition entry | Default arguments | Source |
  |---|---|---|
  | `beta`, `c_differs_from_d` | beta 1, with and without `c_equal_d` | The option table; the value 1 is the nonzero beta of geko's bench input and of the tuning how-to's bench commands (**inferred**: no product row holds a nonzero beta) |
  | `c_equals_d` | `c_equal_d` | The option table (a switch) |
  | `bias` | `bias_vector`, `bias_type` | The option table; the type comes from the frozen library's header and the bias follows D, the bench's default. A bias that follows A or B is **not stated**: the bench then needs its gradient mode and a bias stride, and no document gives that recipe |
  | `activation` | `activation_type` | The option table; the bench's name of each activation the library admits |
  | `general_batched` | `batch_mode 1` | The option table; the general-batched how-to |
  | `alpha_vector`, `alpha_device_scalar` | `scaleAlpha_vector`; `device_scalar_alpha` | The option table (switches); the changelog |
  | `scale_ab_scalar`, `scale_ab_vector`, `scale_cd` | `scaleA`/`scaleB` 1 or 2; `scaleC`/`scaleD` 1 | The option table (0 = none, 1 = scalar, 2 = vector); a perf problem set times 2 |
  | `padded_leading_dimensions`, `padded_batch_strides` | the four `ld` or `stride_` options, `padding` **0** | The option table. The product dashboard's stored GEMM run records hold every leading dimension at the stored row count and, on batched rows, every stride at the matrix size; the nightly's larger problem set uses the natural minimum stride too (`TESTING.md`) |
  | `workspace` | `workspace`, `workspace_bytes` **134217728** | The option table. The records examined, their metadata and the dashboard's pages name no workspace, so the value is the bench's own default, 128 MiB (**inferred**). The FP emulation guide's bench commands give 32 GiB, above the runtime's cap |
  | `alpha_host_scalar` | `alpha`, `alpha` **1** | The option table. The records hold alpha 1 on every row examined. The general-batched guide gives 1.5 as an example, not as a value to time |

  The command keeps its own alpha 1 and beta 0: the bench gives a scalar option stated again
  its later value, `{condition}` comes last, and a condition may restate an option of its own
  there. The last three rows hold parameters, set at the owner's instruction to the product
  dashboard's value, or to the bench's default where the dashboard has none. Each is the value
  of the client's default request, which a library's base cases time: a plan made from the
  default excludes those conditions with that reason (§3.11) and is no longer `diagnostic`
  for them. Without a batched base case the row of the batch strides says that no case
  issues one; a base case that does not issue the library's base request leaves the
  conditions planned and named.
  An override of `conditions.<name>.parameters` gives a value to time. A replacement
  methodology states its own values. A bias that follows A or B is still named and makes the
  plan `diagnostic`.
- **Not captured.** Run order (both sides back to back on one device, alternating which runs
  first) and unpinned clocks are how [history §3.3][h-3.3] ran, but no setting holds them: the plan cannot
  observe them.

---

## 8. MCP capabilities (`mcp/server.py`, `mcp/tools.py`)

### 8.1 Server

`python3 -P -m kintsugi.mcp --work-dir DIR --no-existing-logic` starts a server that reads no existing logic. The README
owns the list of the server's [options](README.md#options) and of the
[environment variables](README.md#environment) that give their defaults; tool calls cannot change
any of them. The ones a zero-shot build depends on are `--no-existing-logic` (the mode below),
`--required-settings` (§6.1), `--require-masks`, `--cpu-budget` (the CPUs a build may use, §3.11),
`--coverage-cache` (§6), `--evaluation-root`,
`--evaluation-methodology` and `--evaluation-overrides` (the methodology a plan starts from,
§7), with
`KINTSUGI_SCORER`, `KINTSUGI_DENY_PATHS` and `KINTSUGI_OPERAND_BUDGET_BYTES` from the environment. The
last is the operand memory of the sampled sizes (§3.4); it is required while the scorer reports no
device memory.

**Protocol.** JSON-RPC over stdio, as server `hipblaslt-kintsugi` 1.0.0. It handles `initialize`, `ping`,
`tools/list`, `tools/call`, `prompts/list` and `prompts/get`. stdout is redirected to stderr, because the
protocol owns fd 1.

**Modes:**

- **Normal:** tools read the shipped logic tree (analytical or gpu tuning, library builds from shipped
  kernels).
- **No existing logic:** the whole server runs under `LibraryFree`.
  - It denies the logic root, `KINTSUGI_DENY_PATHS` and the work dir's pre-existing children (earlier jobs).
  - It allows the work dir.
  - It logs to `work_dir/library-free-audit.json`.
  - Library builds become zero-shot, and the logic-tree tools are refused.
  - **The mode is chosen by the server flag, not by the request.**

**Guard rules** (`guard.py`):

- **Events:** `open`, `os.listdir`, `os.scandir`, `os.walk`, `glob.glob`, `shutil.copyfile`,
  `shutil.copytree`, `os.rename`.
- **Denied fragments:** `/Tensile/Logic/`, `/hipblaslt/library/`, `/kintsugi-mcp-eval/`.
- **Denied names:** `TensileLibrary*`, `TensileManifest*`, `*.co`, `*.hsaco`, `hipblasltExtOpLibrary*.dat`.
- **Precedence:** a built-library basename is denied everywhere, allowed roots included. Between an
  explicit denied root and an allowed root, the deeper one decides (an allowed root wins a tie), so an
  earlier job inside the work dir stays denied. The fragment checks apply only when no allowed root
  contains the path.
- **Path checks:** both the absolute lexical path and the realpath, with byte paths decoded.
- **Denials** raise `PermissionError` and are recorded.
- **Not covered:** `dir_fd`-relative access is incompletely covered, and native code (C extensions, the
  compiler and assembler subprocesses) is invisible to the hook; only the external trace sees it. Workers
  set only `HIP_VISIBLE_DEVICES` by default. The server audit closes with the session; each job records
  the server's pid, the guard's roots and its violation count at job end (`file_read_audit.session`), and
  only a guard that is checking the process counts as `guarded`. Provenance (git) is collected before
  the guard starts.

**Prompts.** `optimize-gemm` and `build-library`, each with one required `request` argument. On a
server that reads no existing logic the `build-library` text asks for the verdict line, the selection checks, the coverage
check and the freeze instead of a target and a budget.

**Instructions** (sent at `initialize`). The workflow is capabilities, parse_request (asking the questions
it returns, never inventing an arch, type or mode), build and poll `kintsugi_job`. For zero-shot they give
the enforced sequence: build (checked, verdict, auto freeze) → `kintsugi_freeze_check` →
`kintsugi_evaluation_sizes` → `kintsugi_evaluation_plan` (the default methodology or stated changes to
it, never an invented flag; keep its `plan_sha256`) → GPU run outside the
server → `kintsugi_record_evaluation` → `kintsugi_acceptance_check`, and ask for the verdict line verbatim
and for a failed or unavailable check to be reported as not passed. They describe
`required_settings` with an example call and explain how a required scaled variant (`scale_ab`, a form with
a library of its own) differs from attaching `UseScaleAB`/`UseScaleCD` support. Forecasts are
reported as forecasts, with their backend named.
Beside the sequence they name `kintsugi_strace_review` (the external audit that
`kintsugi_acceptance_check` requires), `kintsugi_job_identity` and `kintsugi_mx_support`.

### 8.2 Tools

The README lists the tools ([Serve an agent](README.md#serve-an-agent)); this section gives each
tool's inputs and what it does on a server that reads no existing logic.

`kintsugi_parse_request`, `kintsugi_find_logic`, `kintsugi_rank_kernels`,
`kintsugi_optimize_gemm` and `kintsugi_build_library` take the shared **request properties**
(`kintsugi_capabilities` takes only an optional `arch`). The server rejects unknown properties.
`kintsugi_parse_request` requires `description`. The zero-shot fields below are properties of
`kintsugi_parse_request` and `kintsugi_build_library` only, and a server without
`--no-existing-logic` refuses them.

- `description` (≤ 4000 characters, plain English). Zero-shot requests get a question when fields
  disagree with the description. Other modes prefer structured fields.
- `arch` (`^gfx[0-9]{2,4}[a-z]?(-strict)?$`) and `compute_units`.
- `a_type`, `b_type`, `d_type` and `compute_type`.
- `transpose` or `trans_a`/`trans_b`.
- `bias`, `bias_source` (a/b/d), `gradient`, `activation`, `activation_type`
  (relu/gelu/swish/clamp), `aux`, `scale_ab` and `scale_alpha_vector`.
- `all_types` (explicit or inferred).
- `problems` (≤ 256, as `{m,n,k,batch}` or `"MxNxK[xB]"`).
- Zero-shot only: `grouped_gemm`, `amax_d`, `scale_cd`, `swizzle_a`, `swizzle_b`, `mx`,
  `mx_block_a`, `mx_block_free_a`, `mx_scale_type_a` and the corresponding `_b` fields, `batch`
  (a count without a size list) and `variants`.
- `backend` (auto/roofline/origami-analytical/formocast/gpu).
- `hardware` overrides.

| Tool | Extra inputs | Output and behaviour | No existing logic |
|---|---|---|---|
| `kintsugi_capabilities` | `arch?` only | Modes and backends: logic tree, TensileLite loader, `origami-score`, bench, GPU nodes | Reports `no_existing_logic: true`; analytical and gpu unavailable; `modes.library.origami_ranking` maps each probed arch (`arch`, or every arch Origami names) to `{available, module, detail, device_profile}`; `available` if the generator and any probe are. `modes.library.required_settings` gives the server default, the allowed kernel parameters and the epilogue features with their fields |
| `kintsugi_parse_request` | `mode?` (gpu/analytical/library, can be inferred), `target_efficiency?`, `time_budget_s?`, `max_kernels?`, `efficiency_reference?`, `required_settings?`, `variants?` and the other zero-shot fields | Structured request, assumptions, questions, `ready`, `next_tool`, `stated` | No target, efficiency reference, budget, cap, backend or CU-count field at top level (stated ones are under `stated_but_unused`). In library mode: `source: zero-shot`; `data_types {served, not_ranked_by_origami, not_served[status, reason]}`; a `coverage` probe block; the `effective_request` and assumptions the build returns; `ready=false` if a constraint cannot be enforced, with the same questions the build asks |
| `kintsugi_find_logic` | `limit?` (default 10, 1–100) | Exact count, matching shipped logic files and the candidate logic files (`candidate_logic_files`) | **Refused** |
| `kintsugi_rank_kernels` | `top?` (default 5, 1–50) | Per-size analytical forecasts for generator-checked kernels | **Refused** |
| `kintsugi_optimize_gemm` | `mode` (gpu/analytical), `devices` (one 1–3 digit string), `edits` (0–10, default 3), `workspace_bytes` (gpu mode: the workspace of every bench launch; default the evaluation methodology's), `time_budget_s`, `wait_seconds`, `output_dir` | GPU timing or CPU logic YAML (job) | **Refused** |
| `kintsugi_build_library` | `target_efficiency?` (0, 1], `time_budget_s?` (1–604800), `max_kernels?` (1–10000), `efficiency_reference` (best_kernel/roofline), `required_settings?` (§6.1), `variants?`, `wait_seconds`, `output_dir` | Normal: build from shipped kernels to a target. Backend `gpu` is refused | **Zero-shot**; see the field effects below. The result carries `scope`, `out_dir`, `coverage`, `outcome`, `verdict`, `provenance`, `file_read_audit.session`, `freeze`, `effective_request`, `origami_ranking`, the job's `required_settings` (with `unmet`) and, on failure, `detail` |
| `kintsugi_problem_type_support` | `arch?`, `job_id?` (one at least), `variants?` | `arch`: the probe report. `job_id`: the **coverage check** for a finished zero-shot job (refuses a running job, an arch mismatch, or a missing scope; accepts one whose build checks failed). `passes`, `counts`, `gaps`, `inconclusive`, `errors`, `architecture_complete`, `reasons`; `variants` on request | Available |
| `kintsugi_mx_support` | `arch`, `types?`, `case?` | The report of the MX command (§3.1): the `mx` section for the named types (default, also for an empty list: every type with an MX case) with the catalog's `axes`; with `case`, the full staged verdict of that case and nothing else. Refuses a type without an MX case, a text that is no case id, an architecture whose toolchain does not answer, and a server without TensileLite's generator | Available |
| `kintsugi_freeze_check` | `job_id` | `verified`, `not frozen` or `mismatch` with the first differing file, also for a verified freeze that is not the one the build issued; writable frozen files are listed, not relied on | This session's jobs; earlier ones via `freeze verify DIR` |
| `kintsugi_job_identity` | `job_id`, `other_job_id?`, `limit?` (0–10000, default 50) | What the identity command answers (§3.4): `digest` and `time_limited` of one job, or the comparison of two (`identical`, `digests`, `verdicts`, `differences` up to `limit`, `guard_policy`, `time_limited`). Refuses a job the command cannot view, in the command's words (the job is read by the identity reader alone, through its own descriptors: a pipe or a link in the job is refused at once), and a job that was read under another freeze than the one its build issued (`identity.frozen_view` gives the view and the freeze's digest from one read); writes nothing | This session's jobs; a build of another session is compared by its digest, or with the command |
| `kintsugi_strace_review` | `job_id`, `trace` | What `attest` does (§6): reviews an `strace` log of the server against the job's deny roots and writes `evaluation/external-audit.json` with the kept trace, under the evaluation lock (an acceptance check that starts once the job has its lock file reads both or neither; the lock is not taken through a linked `evaluation` directory, which `attest` refuses); returns the record, whose `status` is `clean`, `violations` or `inconclusive`. Refuses a job whose session was not traced and a trace that does not show the job's server, job record and workers | Available; `trace` is a regular file inside the work dir or an `--evaluation-root`, never a path the session is denied. It is opened once, after the lock is taken, by the path the rule accepted and not by the name, and the path the kernel has for the open file is held to the rule as it is written, without following a link again: the review is of that open file, whatever the name leads to before or afterwards, and a file removed in between is refused; the suffix of the given name says whether it is gzip (`.gz`). In the build's session the trace is the server's own, as far as it is written; the command reviews the whole of it once the server has exited |
| `kintsugi_evaluation_sizes` | `job_id`, `draws?`, `per_stratum?` (0 is kept), `max_mnk?`, `max_elements?` | Draws or returns the job's evaluation sizes, fixed once drawn (`evaluation/challenge/`), with `fresh` and `known_failing` samples; refuses an unverified freeze, a library without recorded synthesis sizes, edited sizes, other parameters, or caps that leave a library without a fresh case | Available |
| `kintsugi_evaluation_methodology` | `methodology?`, `methodology_overrides?`, `bench_help?` | The effective methodology (document, sha256, source, overridden values, known steps and settings) without planning; refuses what the plan would refuse | Available |
| `kintsugi_evaluation_plan` | `job_id`, `methodology?`, `methodology_overrides?`, `bench_help?`, `dataset?`, `acknowledge?`, `acceptance_criteria?` | Publishes `evaluation/plan.json` once and returns `plan_sha256` and the methodology's source and overridden values; refuses an incomplete methodology, an unknown step, setting or field, a template that does not bind its step, invalid setting values, unknown or formatted placeholders, a command the bench would not read as the settings say, flags absent from the capture, unsupported acceptance criteria, missing evaluation sizes, or a job whose build checks failed without its exact reasons (then `diagnostic`) | Available; a `dataset` the session is denied is refused without reading it |
| `kintsugi_record_evaluation` | `job_id`, `results_dir`, `plan_sha256` | Stores the rows as `evaluation/result-sets/NNNN.json` and writes `evaluation/results.json` (`evaluation_only`): `checks_passed` or `checks_failed` with named reasons, the list of result sets, the replay of the kernel selection, the baseline kernel match and each acceptance criterion | Available; `results_dir` inside the work dir or an `--evaluation-root` |
| `kintsugi_acceptance_check` | `job_id`, `plan_sha256?` | `passes`, `not_passed` and `checks`: every check (`freeze`, `verdict`, `problem_type_coverage`, `external_audit`, `plan`, `bench_flags`, `results`, `kernel_match`, `baseline_kernel_match`, `acceptance_criteria`, `device_profile`, and `dataset` if one is registered) as pass/fail/unavailable; advisory | Available |
| `kintsugi_job` | `job_id`, `wait_seconds?` | State, the last 8 progress messages and, when finished, the result | Available |

`output_dir` must be a relative path under the work dir that is new or empty. In normal mode the logic
root defaults to the environment or the checkout, and the bench to the environment or `PATH`.

**How a zero-shot build uses the request**

The parser records stated values before applying defaults, including explicit `false` flags.
A field without a build selector prompts a question before any job starts. A description is
read in two passes:

- **Selectors.** A `name=value` pair, a `--name` flag, a hipblaslt-bench option and a
  `HIPBLASLT_` enumerator are read first and removed from the text. The name is a request
  field or `swizzle`, a `_defaultProblemType` key or one of its spellings, a bench option
  (`problem_words.BENCH_FIELDS`, `BENCH_UNUSED`) or an enumerator (`problem_words.API`). Each
  bench option and enumerator either names request fields or carries the reason a build has
  no use for it, and the question gives that reason. A value that the field cannot take, two
  values for one field, and a `name=value` pair with an unknown name each get a question.
  A pair that names a kernel parameter of `always_on.IN_PROCESS`, such as `StreamK=3`, joins
  the required kernel parameters.
- **English.** The rest is matched against a literal vocabulary: the ProblemType keys, common
  phrases such as “grouped GEMM”, “A/B scaling” and “AmaxD”, and words that name one value of
  a key (`problem_words.VALUES`, for example “GemmA2A” or “pointer array”). A value both
  passes read differently gets a question, and so do two targets or two batch counts. Check
  `stated` and the parsed fields when using prose.

A type is one whole word in both passes and as a field: `f32_c` is the complex type, and
`f8_fnuz_r` and `fp8` differ. An 8-bit float named without an encoding takes the encoding the
target computes (`coverage.fp8_encodings`).

A description may also name a problem type by its label, as a job writes it
(`f8xb8->f16/f32`), with or without blanks around the arrow, which may also be the one
character `→` (U+2192). A label of the typed-GEMM table
states all four types with the 8-bit encodings it names, selects the libraries of that type
and of no other type through a form, and the words it joins are not read as types of their
own. Any other word that touches an arrow gets a question, as do two labels and a type the
rest of the text gives another value; a bare `fp8` beside a label is the label's encoding of
it, and TF32 math restates the label that computes in TF32 but is no output type. An arrow
between blanks that joins no label is left to the sentence. A pair may have blanks around its
`x` (`f8 x b8->f16/f32`); anything else that a sign (`x`, `×`, `*`, `-`, `+`, `&`, `/`) joins
to the input of a label gets a question, never the row of that input alone, and so does a
type that a comma, `and` or `or` lists before it without a role. The words of a
label are accepted as values of the type fields, and `f32c` and `f64c` read as `f32_c` and
`f64_c` do there and in a zero-shot sentence. Beside a label, `b8`, `f8n` and `b8n` are read
as `bf8`, `f8_fnuz` and `bf8_fnuz` are, so one that contradicts the label is asked about; in
a text without a label they are values of a type field only.

| Effect | Fields |
|---|---|
| **Types** | The MCP filters the target's supported labels by input storage, output and compute type. `all_types` leaves inputs open. An explicit input alongside `all_types` gets a question. Omitted output and compute types stay open. |
| **Problem class** | Every stated ProblemType field is compared with the problem type of each library the driver would build: `oracle.problem_type(label, layout)` over TensileLite's defaults, plus the fields of a buildable form. True or false must equal a switch. For a field that is not a switch, true means any value other than the default, false means the default, and a written value must be equal (`UseScaleAlphaVec=5` does not accept 1, “GemmA2A” does not accept `A2AGemm`). A type is selected when all its libraries hold the fields, when one form on it holds all of them in every layout the form is built for, or when a supported MX case of it holds them (**MX cases**, below). A form inherits its type's fields and can change its storage types. A successful probe or optional epilogue cannot guarantee a field, and a refusal quotes what the probes say about the forms that set it. |
| **Variants** | `variants` (`"all"`, class names or form names) adds libraries to the selected types and does not filter them. The driver validates the names, and each named class or form needs a kernel for a selected type. Problem-class fields add the forms that hold them. The driver builds a form beside the base libraries of its type, and the result says so. A driver that builds no forms gets a question. |
| **MX cases** | A request that states a field an MX case sets (`mx`, `swizzle`, `swizzle_a`, `swizzle_b`, `mx_block_*`, `mx_block_free_*`, `mx_scale_type_*`, or a type word such as `mxfp8`) restricts the job's MX cases (§3.1) to those that hold it. Each case is read as its layout's base fields plus `mx.problem(case)`. `mx` and `swizzle` are met by either operand: `mx` means “has an MX block on A or B”. An `mx_*` field states `mx=true`, and beside `mx=false` it gets a question. A scale type or free block of an operand is held only when that operand has a block: on an unscaled operand TensileLite's default is not a scale. `mx=true` builds the supported scaled cases beside the base libraries of their type, as a form is built, and `mx=false` builds no scaled case but keeps the unscaled swizzled cases of a type with a 4- or 6-bit input. A case that holds the stated MX fields but is a gap, inconclusive or an error stays in the coverage check. A type is selected by its base libraries, by a form or by a supported case that holds every stated field; when nothing is selected and a case that would hold them is not supported, the question names that case, its stage and its reason. No base library or MX case of the job contradicts the request, whether or not it states an MX field: a supported case the job would build that does not hold a stated field its type's base libraries all hold (a layout), or a base library of a type selected through an MX case that does not hold the stated fields an MX case does not set, gets the question of **Layouts**, once the batch count has left out the types it leaves out. A named variant is added as named (**Variants**). A request that states no MX field restricts nothing: every supported MX case of the selected types is built and required. |
| **Layouts** | A transpose or conjugation is a field of each library like any other, stated as `transpose`, `trans_a`, `trans_b`, `TransposeA=false` or `transA`. The driver builds every supported layout of a type, so a type is selected only when all its libraries hold the stated value. Otherwise the request gets a question that lists the layouts the job would include. |
| **Batch** | `HIPBLASLT_MATRIX_LAYOUT_BATCH_COUNT` uses `int32_t` and defaults to 1, so the parser accepts counts from 1 through 2,147,483,647. A count selects labels whose sampled batch range includes it. The sampler still chooses individual sizes. A sampler without a batch axis draws single GEMMs, so only the default count is accepted and `batch=32` gets a question. |
| **Other questions** | The build chooses its own sizes, budget policy and scoring configuration. It asks about `problems`, `max_kernels`, `target_efficiency`, `time_budget_s`, `efficiency_reference`, `backend`, `compute_units` and `hardware`. A failed scorer probe also stops a build. |
| **Required settings** | The server merges `required_settings` with `--required-settings` (§6.1). Only a server that reads no existing logic accepts these settings. |
| **Job control** | `wait_seconds` (0–600, default 50 on start and 0 when polling), `output_dir` and a progress token. |

For example, `all_types=true, d_type=bf16, compute_type=fp32` selects every supported label with
BF16 output and an FP32 accumulator. The driver receives those labels explicitly, writes
`scope.all_types=false` and checks the subset. `kintsugi_problem_type_support` uses the same scope when
given the job ID. Only an unrestricted all-types build uses the coverage check of the architecture.

`scope.json` records the selected labels and `constraints` before synthesis. The job record
`zero-shot-job.json` includes that scope and `effective_request` before the freeze. The latter
records the same constraints, normalized type codes, the fixed `limits`, seed and merged
`required_settings`. A request with no matching label returns `needs_input`. When forms are
selected, `effective_request.variants` holds them as the driver normalizes them, which is the
value a driver that builds forms writes to `scope.variants`. `kintsugi_problem_type_support` with the
job ID checks those forms again.

A request that restricts the MX cases records
`scope.mx_cases = {"required": [...], "excluded": [...]}`: ids of the scope's MX cases, never of a
plain case, which is its base library. `required` holds the supported cases the job builds and
`excluded` the cases that do not hold the stated MX fields, supported or not. Every supported case is in
exactly one list. A case that holds the fields and is not supported is in neither and stays in the
check; so is a case the matrix excludes. Selection computes the lists, and
`effective_request.mx_cases` holds the same ones.

`driver.build_all(mx_cases=...)` takes them as an argument of their own (the effective request
alone restricts nothing), checks them against the cases it is about to plan (`mx.scope_cases`)
before it writes `scope.json`, and builds the required cases. The coverage check takes them the same way
(`coverage.report(mx_cases=...)`; a replay reads them with `coverage.job_mx_cases(record)`, as
`coverage.main --job` and `kintsugi_problem_type_support` do) and makes the same check against the
matrix it checks with. It requires the required cases, refuses a library of an excluded case, and
neither requires nor fails on an excluded case; the `mx` section's counts, gap lists and
`complete` stay those of the architecture. A record whose `mx_cases` has another shape (null included), or
whose scope and effective request do not state the same lists (one of them absent included),
is malformed and is not checked. A job with a restriction is never architecture-complete, and its
check's `scope` is `subset` when it excludes a case. `scope.mx_cases` is absent when the request
states no MX field, or when its types have no MX case to build or to leave out.

The request path decides nothing about support itself. It reads what the build describes and
asks a question when a description is missing:

- **Batch.** `shapes.domain(arch, label)["box"]["batch"]` is the sampled interval of a label.
  Without `domain`, `shapes.BOX` is read. A box without `batch` has no batch axis.
- **Forms.** `coverage.FORMS_BUILT` says whether the driver builds forms.
  `coverage.buildable(arch, types=...)` lists each form with its ProblemType fields and the
  layouts it has a kernel for, per type, and the forms without a kernel with the probe's
  reason. `coverage.form_selection` validates and normalizes
  names. `driver.build_all(variants=...)` and `coverage.report(forms=...)` receive the
  selection, and `coverage.job_forms` reads it back from a job.
- **MX cases.** `coverage.mx_matrix` gives each type's cases with their status,
  `mx.problem(case)` the fields a case adds to its type and `mx.PROBLEM_KEYS` the keys a
  request restricts them by. `driver.build_all(mx_cases=...)` and
  `coverage.report(mx_cases=...)` receive the restriction, and `coverage.job_mx_cases` reads
  it back from a job.
- **Labels.** `coverage.matrix` rows give the supported labels and layouts, and
  `oracle.problem_type(label, layout)` the fields of each library. `always_on.PATTERNS` and
  `oracle.EPILOGUE` say which fields an optional epilogue covers, `always_on.IN_PROCESS` the
  kernel parameters a request can pin, and `coverage.fp8_encodings` the 8-bit float encoding.

`driver.build_all` receives the arch, the output dir, the denied roots, a progress callback, the
labels (`None` for an unrestricted all-types request), the merged required settings, the selected
variants, the MX restriction and the effective request, which it records in the job before the
freeze.
`kintsugi_problem_type_support {job_id}` passes the job's `required_settings` to the coverage check. The result has
`effective_request` and no `request`, so no efficiency reference, 80 % or 600 s default appears (N3).

**Client responsibilities.** Send the exact prose with no overrides; call parse first; poll; report the
verdict line verbatim, and the scope, coverage and limitations; follow the post-freeze tools in order.
The MCP cannot stop a client from misquoting a record: it can only make the record unambiguous and
persisted.

**Jobs.** Job lookup is session-local: at most 4 concurrent jobs, 64 finished jobs retained. A progress
token on the build call enables early progress notifications; afterwards progress reaches the client
only through `kintsugi_job`. After shutdown use the saved records and the coverage CLI.

**Cold start.** On a cold server, the first library-mode `parse_request` computes the coverage matrix
synchronously, which takes minutes on gfx1201.

### 8.3 Example requests

```jsonc
// Abbreviated tools/call parameters; step 5 of the runbook has the full stdio exchange.
// 1. Zero-shot, every type (the run 8 request; the server was started with --no-existing-logic)
{"name": "kintsugi_build_library",
 "arguments": {"description": "Build an Origami library for gfx1201 for every data type you support, ..."}}
// → {"job_id": "<JOB>", ...}; poll:
{"name": "kintsugi_job", "arguments": {"job_id": "<JOB>", "wait_seconds": 600}}
// 2. The problem-type coverage check of the finished job
{"name": "kintsugi_problem_type_support", "arguments": {"job_id": "<JOB>"}}
// 3. Which problem types an architecture supports
{"name": "kintsugi_problem_type_support", "arguments": {"arch": "gfx942"}}
// 4. A server that reads no existing logic asks about a cap of 32 kernels
{"name": "kintsugi_build_library", "arguments": {"description": "fp16 on gfx1201", "max_kernels": 32}}
// → needs_input includes the reason for refusing max_kernels
// 5. Zero-shot with required settings: Stream-K fixed, shipped epilogue patterns attached
{"name": "kintsugi_build_library",
 "arguments": {"description": "fp8 on gfx1201",
               "required_settings": {"kernel_parameters": {"StreamK": 3}, "epilogue": "shipped"}}}
// 6. A server that reads the shipped logic: analytical tuning from it
{"name": "kintsugi_optimize_gemm",
 "arguments": {"description": "bf16 NN on gfx950, 4096x4096x4096, no GPU", "mode": "analytical"}}
```

---

## 9. Current limitations

- **No library in any run has passed its selection check,** yet every run 8 library was published and "built". The
  selection check controls stopping and publication is unchanged, but a job is now `checks_passed` (state
  `succeeded`) only if every selection check passes (§1.4).
- **No approximation guarantee.** There is only the online bound and the MILP cover bound, both on the
  fixed best-member matrix.
- **Sampled shape coverage.** The selection check describes the packed GEMMs sampled under the
  recorded index, stride and operand-memory limits, with K = 0 as its own stratum (§3.4). A size
  inside every axis interval can still exceed a joint limit. Workspace, extra buffers and available
  device memory can further restrict a launch. Check the recorded budget source before applying a
  result to a different device.
- **The floor of a size domain is what was asked.** The sizes a domain leaves out as having no
  kernel rest on the generator's answers to the requests of the standard in §3.4 (E2) and on
  the kernels its oracles had derived before. No kernel among those is below the floor. A
  kernel TensileLite would derive only elsewhere (a tile at a depth that is neither on the starting-kernel
  lattice nor below it, a feature, a starting kernel that derives only for reads the search does
  not ask, a vector kernel of a matrix-instruction library beyond the 24 a synthesis probes) is
  not asked for. The selection check fails when a kernel an oracle derived afterwards, or a written
  one, undercuts the floor; it does not look for one. A size only an instruction shape Origami
  cannot rank serves stays in the domain and counts as uncovered, and so does one of a shape
  the search's single probe kernel discards while another kernel of it derives.
- **Launch grids above the work-item limit.** With uniform summation order off (gfx11xx, gfx120x,
  gfx942 by default) the runtime selects a non-persistent kernel over the limit and refuses its
  launch, instead of passing over it as it does under the order. The replay gives such a
  selection no credit and counts the pairs in `host_launch`, so those large batched sizes remain failing sizes
  until a persistent kernel is selected first. No GPU run has confirmed the refusal. Selecting a
  kernel that cannot launch is a TensileLite selection matter to raise there, not one for
  Kintsugi to work around.
- **Independent samples.** Unseen results influence stopping. The final test runs once after
  selection. `kintsugi_evaluation_sizes` draws after freeze verification: the architecture and the library list
  determine the seed, and identical inputs and draw settings reproduce the sizes. Jobs with a library whose
  synthesis sizes are not on record, including older jobs and a worker that died without a record,
  get no evaluation sizes. The sizes above the limit that remain are diagnostic observations and contribute no independent
  cases.
- **MAC types** (fp32, fp64 and complex on gfx1201) are roofline-scored with an unvalidated model that has
  no per-tile latency floor. fp32 is 0.64× shipped and 0.75× develop. Fixing this needs an Origami
  vector-FMA cost or a calibrated roofline.
- **The kernel match is measured only for gfx1201** (agreement 1,299/1,302, not 100 %), the one
  architecture with recorded device properties. Every architecture Origami names has a profile once a
  device record is supplied, and the replay uses its CU count and summation-order default, but a
  nominal record does not claim to be the runtime's and no other architecture has a GPU comparison.
- **Under uniform summation order** (the default on gfx950, gfx1250 and gfx90a) the runtime refuses
  kernels by the Stream-K grid, reduction and split it resolves at launch. The replay computes them
  with Origami's launch model, not the host library's call (§3.5): a host override is not seen, and
  an atomic accumulation with a split the host chooses per problem, or a clustered Stream-K
  schedule, is left admitted and counted as undecided.
  No device run has compared the filter with the runtime's.
- **Run 8 covers 9 of the 32 supported gfx1201 types.** The coverage fix is untested on GPU, and no library
  has been rebuilt under it.
- **Kernel features are ranked by a model that has never timed them.** The search now produces several
  instruction shapes per library, Stream-K 4 and 5, `DirectToLds`, `DirectToVgprA/B`, `SourceSwap`,
  `LocalSplitU` on matrix-instruction kernels, `TransposeLDS`, wave tiles above 8 and dual-issue FP32
  wherever TensileLite takes them (§3.3). None has been timed on a GPU.
  - The model cannot tell some of them apart (Stream-K modes, `DirectToVgprA`, dual-issue). Those are
    chosen by the stated rule of §3.3, a prior.
  - Vector libraries (fp32, fp64, complex on gfx1201) now select Stream-K kernels where the roofline
    prefers them; before, they were data-parallel unless pinned. `--pin StreamK=0` restores that.
  - `UseSubtileImpl` is taken on gfx950 in the TN layout, beside Stream-K on the 16×16×32 instruction;
    gfx1201 drops it and gfx950 refuses it in the NN and TT layouts. The tensor data mover and the GL2
    prefetch stay off: TensileLite refuses them without the capability.
  - Open follow-ups from the review: the searched parameter for execution policy has no persistent data-parallel value;
    the A and B read and vector widths move together; a legal instruction shape Origami cannot rank is
    recorded but not searched.
  - The search shares its mutation budget (40 × 48) between feature parameters and tile parameters.
  - Remaining GPU work is benchmarking only: time FP32 libraries built with the default (dual-issue on)
    and with `--pin UseDualFMAC=0`, same seed, under the documented methodology.
- **TensileLite findings from the wider space** (TensileLite's to fix; Kintsugi adds no rule):
  - a `DirectToVgprA` kernel can derive from parameters and be invalid when its logic file is loaded
    ("totalVectorsCoalesced 64 % numLoadsPara 3 != 0"); such a kernel is withdrawn from the library;
  - on gfx950, an fp16 TN kernel with `UseSubtileImpl` and Stream-K on the 16×16×16 instruction is
    generated with a bf16 instruction the assembler refuses ("invalid operand for instruction:
    v_mfma_f32_16x16x16_bf16"); the 16×16×32 instruction's kernel assembles;
  - `InnerUnroll` 2, 4 or 8 on an fp32 vector kernel kills the generator (SIGSEGV); the search never
    requests it, the pin audit found it;
  - several requests raise instead of rejecting: `DirectToLds` and `DirectToVgprA/B` on a vector kernel
    (`KeyError`), `SourceSwap` on a vector kernel (validated, then `TypeError` in the kernel writer),
    `UseSubtileImpl` on some tiles (`ZeroDivisionError`), `PrefetchGL2` (`TypeError` in the rejection);
  - a 1,024-thread workgroup on a wave32 target got an arbitrary `MathClocksUnrolledLoop` (an empty-queue
    read in Origami's Formocast model, fixed in this change with a unit test; needs a rocisa rebuild).
- **Known TensileLite defects in buffer-load kernels** (TensileLite's to fix, each in its own change;
  Kintsugi adds no rule and no workaround). Each was seen on a GPU, in a kernel that reads its
  operands through buffer offsets (`BufferLoad` on), with `hipblaslt-bench --verify_strict` on exact
  integer inputs, alpha 1 and beta 0:
  - gfx950 (MI350X): a kernel faults within 8 of the offset limit. For fp64 NN with M = N = 16 the
    shipped library's first pick ends in "an illegal memory access was encountered" at each K tried
    from 33,554,424 to 33,554,431, the largest K it admits, and is exact from 33,554,417 down;
  - gfx950 (MI350X): one fp32 TN kernel is wrong whenever it is admitted, which is when M or N is
    below 4: `MatrixInstruction [4, 4, 1, 16]`, macro tile 4×64, `DepthU` 16. TensileLite derives
    it and a zero-shot library holds it. Launched by its solution index with M = N = 2 and
    K = 1000, it returns two of the four results wrong (norm_error 2.5);
  - gfx950 (MI350X) and gfx1201 (R9700): a split the caller sets wraps the 32-bit step of a buffer
    load in some kernels. The step is the leading dimension × the split × `DepthU` × the element
    size, and `BufferLoadOffsetLimitCheck` bounds it without the split, so a request whose step
    reaches 2^32 is admitted and its result is wrong. For fp64 NN with `--splitk 4`: M = 1024,
    N = 32, K = 512 and lda 2,097,152 on gfx950 (the zero-shot library's kernels with `DepthU` 64,
    norm_error 0.78); M = lda = 4,194,304, N = 1 and K = 256 on gfx1201 (its kernel with `DepthU`
    32, norm_error 0.43).
- **Epilogue** is all-or-nothing per type and not costed. Other fusions are not modelled. The
  required epilogue features (§6.1) are attached without costing and only where shipped evidence and
  TensileLite allow them; no GPU run has used them.
- **Forms are built only on request, and none has run on a GPU.** Every form of §3.1 is classified,
  probed per layout, counted, and built when a job names it (`variants`). A job without `variants`
  leaves them. A job of all of them is thousands of libraries. A combination of classes that §3.1
  does not list can be named in a label and synthesized, but a job does not probe or plan it yet:
  naming one in `variants` fails the job's coverage check. The roofline of a converted-input form takes its
  peak from the storage types. What remains on a GPU, per class: build the job's logic files into a
  device library, launch one request of the class through the hipBLASLt API with the product's own
  client and options, and confirm that the runtime picks a solution of that library (its UIDs are
  in `freeze.json`) and that the client's own check passes:
  - `scale`: scalar and vector A/B scales, C/D scales, and both;
  - `conversion`: one operand and both stored in another type (a fast compute mode);
  - `swizzle`, where the probe has a kernel: A in TT on gfx1201; A in TN and TT and B in TN on
    gfx942 and gfx950; both operands in TN, loaded by TDM, on gfx1250;
  - `amax`: an `amaxD` pointer (the runtime then needs a split of one);
  - `grouped`: a grouped GEMM;
  - `aux`: an AUX epilogue, with and without bias;
  - `gradient`: DGELU or DRELU, with a bias gradient, and BGRADA and BGRADB;
  - `a2a` (gfx942, gfx950): a fused A2A request between devices, in both directions;
  - `peer` and the device-scalar alpha: gfx1250 only; `int4`: nothing assembles on the targets
    probed.
- **`unresolved` forms keep an architecture incomplete.** The form search is one kernel per matrix
  instruction, then a grid on the type's own instruction. Where nothing assembles and nothing refuses
  the form, the row keeps TensileLite's first words: a kernel-writer crash (aux types other than the
  output type), a rejection that names another target, or a parameter the probe's kernels do not
  set. None of these proves the form unsupported, so every probed target has unresolved forms and
  `architecture_complete` is false on each.
- **MX block sizes are carried, not costed.** The Prediction library now passes the problem's MX
  block sizes into its ranking problem and the replay passes the same two, but on every reference
  device the ranking latency is the same with and without them (`scoring.capability` measures it).
  The host change is not built here and no device has run it: it needs a hipBLASLt build and a GPU
  comparison of dispatch with and without it. The learned re-rank already leaves MX problems out by
  the problem's own block sizes, so the change does not move which problems it accepts. Scale type,
  free block extent and scale layout have no cost in Origami.
- **MX libraries are generated and checked on the CPU only.** No MX library has been built into a device
  library or launched: every case's launch stage is `not_run` (§3.1).
  - Scoring evidence is that the scorer is given the blocks, not that it costs them: every supported MX
    case carries `read_by_the_score: false` for its blocks (the bullet above).
  - The libraries of §3.1 were synthesized with a reduced search. None has been built at the default
    settings. The reduced search leaves no sampled size uncovered and misses its throughput-loss limits.
  - 84 of the 207 supported gfx950 cases are reached only with `HIPBLASLT_USE_ROCROLLER=0`.
  - `hipblaslt-bench` cannot make the request of 113 of the 207 supported gfx950 cases (its argument
    checks refuse a block scale with an 8-bit output and a swizzled bf8 operand, and it does not
    swizzle an OCP fp8 operand). Those launches need another client.
  - On gfx1250, 800 cases wait for an Origami instruction entry (bf6 as operand A, mixed FNUZ pairs),
    and TensileLite's loader invalidates 1,080 kernels its generator derived (pairs of a 6-bit input
    with an 8- or 4-bit one). Kintsugi reports both verdicts and builds nothing from them.
  - 6-bit MX on gfx950 exists only as handwritten kernels (the 128×4 format): not supported, not generated.
  - The post-freeze tools (evaluation sizes, evaluation plan, acceptance check) index `libraries` by
    (type, layout) and do not cover `mx_libraries` yet; the freeze does seal them.
  - The sampled sizes of an MX library lie on its lattice (K in steps of the MX block), so its
    selection check says nothing about a K the kernels refuse.
  - The kernel search stops at the first kernel that assembles, even when the loader then refuses
    it, and is bounded (seven probe kernels and 24 derivations each, per instruction, scale format
    and kernel writer): 9 gfx950 and 36 gfx1250 cases stay undetermined.
- **No existing logic** is enforced by a Python audit hook. Native code is checked only by an external strace
  (reviewed by `attest`, which the operator must run), and there is no sandbox. `chmod a-w` is not
  tamper-proof: the owner can undo it, and the hashes are what verify.
- **Registering the plan before measurement depends on the receipt.** The plan, its retained receipt, the result sets and the
  results live in the job directory, which its owner can rewrite. A plan edited in place is refused
  because it no longer re-derives or is not the one its retained receipt names, a deleted plan is
  not issued again while that receipt is there, and results recorded under one plan are refused
  under another. Deleting the plan, its receipt and every result set and planning again cannot be
  detected from the files alone: only the `plan_sha256` kept outside the job directory shows it,
  and only a `result_set_sha256` kept there shows a rewritten history. The server remembers the freeze
  digest of each build, the first plan receipt of each job and the result set it last recorded for the
  session.
- **The MCP cannot run the GPU steps.** It plans them from the methodology and checks their
  results; `flags_validated` is false without a `--help` capture of the bench that will run (§6,
  §8.2). The result rows are the runner's report: the checks compare the options each row states
  with the plan's, and cannot observe the bench itself.
- **The default methodology is a reconstruction** (§7). The product launch command is not
  published; the instruction-cache flush, the timer and the two constants of the iteration rule are
  inferred, and the plan labels them so. It was rendered and checked on the CPU only: no GPU run has
  used it yet.
- **Run-time conditions are planned, not yet run.** Every recorded launch so far used alpha 1,
  beta 0, no bias or activation and packed leading dimensions. The plan now carries timing cases under
  each condition a library admits (§3.11), but no GPU run has executed them, and without the
  methodology's `conditions` entries the plan is diagnostic. The default methodology (§7) states
  the conditions whose bench arguments are documented. It keeps the host alpha and the
  paddings at the product dashboard's values and the workspace at the bench's default, which
  are the base request's: a plan made from the default alone times no case under another
  alpha, a padded layout or a small workspace until an override gives such a value.
  - The request of a case is derived from its command and the client's source. What the client then
    issues on a GPU is unverified; a `request_capture` setting makes each result report it.
  - Conditions are exercised one at a time. Combinations are not planned: for example a bias together
    with an alpha vector, which `BiasSrcWhiteList` reads jointly.
  - The stock zero-shot libraries enable neither a device-scalar alpha nor operand scaling, so those
    conditions are excluded for them. Covering those paths needs libraries whose headers enable them.
  - A library whose header requires a general batch needs its own timing command: one methodology
    command cannot serve it and strided libraries, so the plan is diagnostic for it.
  - The dispatch replay models the predicates of §3.10. It does not model `TensorBytesLessThan`,
    `BufferAddressingLimitCheck` or `GL2PrefetchSAddrOffsetLimitCheck`, which also read strides. A
    disagreement shows as a mismatch of that case in the kernel match (`kernel_match.mismatches`).
- **The baseline's dispatch is not replayed.** Baseline timing rows must carry a UID that is no frozen
  kernel, but whether it is the kernel the baseline library dispatches is not checked: there is no CPU
  model of a baseline's library families. `baseline_kernel_match` is `unavailable`, so the results stay `checks_failed`
  and the acceptance check cannot pass yet.
- **Selection checks hold inside the request assumptions only** (§3.10): packed storage, beta 0, C equal to
  D when beta is nonzero, a host-scalar alpha and the default workspace. The MCP does not yet refuse a
  request outside them; `models.outside_assumptions` is the check to call.
- **A registered dataset is disclosed, not evaluated.** The plan's cases are the evaluation sizes; the
  disclosure counts the dataset's rows outside those cases and outside the recorded sampling domain.
- **The acceptance criteria** are three, over paired times of the fresh cases. Other policy inputs,
  such as regression counts, are not evaluated by the check.
- **Kintsugi does not test the correctness of generated code.** A configuration TensileLite accepts is
  taken as valid, and a wrong result is a TensileLite codegen or validation bug, to be fixed there.
  C4 (8-bit output rounding, [history §2.2][h-2.2]) falls under that rule and is not a Kintsugi check. Only 731 of run
  8's 4,532 kernels were ever launched. M8 needs sign-off.
- **Coverage is toolchain-dependent** (asmCaps, fp8 encoding); the optional on-disk cache is keyed by
  toolchain, generator, sources and scorer, the in-process matrix is not. The assembler binary itself
  is not hashed: the probed capabilities stand in for it.
  - The search is bounded (6 points per instruction, 96 MAC starting kernels).
  - gfx950 fails the probe today (narrow-input types, §3.1); gfx942 passes.
- **Baselines.** The full GPU evaluation against shipped hipBLASLt used the old base tree `2ddf46d`. The product-set evaluation compared against
  develop `67fd6617fcc` only for FP32/FP16/BF16, with an inferred method. No evaluation covers all supported
  types against a current baseline.
- **Acceptance check verdict: not yet.** The blockers are:
  - fp32 performance;
  - the contract of the selection check;
  - int8 drift;
  - M8, N3 and M1;
  - full type coverage;
  - a GPU evaluation of all supported types on freshly drawn evaluation sizes against a current baseline.
- **A worker process that dies** (a native crash, an out-of-memory kill) fails its own library: each
  library has a worker and an executor of its own, so the others run to their end and the failed rows
  are the same for any worker count (`tests/test_parallel_results.py`). No library of such a job is
  published: the dead worker's audit is missing, so `build_all` moves every logic file of the job to
  `withdrawn-audit/`, the file of a worker that died after publishing included, and the verdict is
  `failed`. A library whose synthesis raises fails alone, with the same records for any worker count.

---

## 10. Index

**Code:**

- `advisor/zeroshot/`:
  - `coverage.py`: `candidates`, `preflight`, `probe`, `_same_kernel`, `variants`, `matrix`, `prepare`,
    `load_job`, `artifact_problem`, `report`, `main`;
  - `axes.py`: `AXES`, `classification`, `domain`, `requests`, `serves`, `api_mac`, `api_storage`,
    `forms`, `conversions`, `split`, `fields`, `state`, `header_problem`, `admits`, `epilogue`,
    `classes`, `register_owner`; `coverage.py` also has `form_selection`, `plan_forms`, `buildable`,
    `capabilities`;
  - `oracle.py`: `problem_type`, `Oracle`, `assembles`, `assemble_many`, `instruction`, `logic`,
    `logic_check`, `EPILOGUE`;
  - `genes.py`: `classify`, `model_coverage`, `Space` (`probe`, `mutate`, `seeds`, `feature_seeds`,
    `record`), `audit_pins`, `BLIND_RULE`, CLI `main`;
  - `helpers.py`: `HelperPool` (`install`, `grow`, `available`, `map`, `close`), `fold`;
  - `score_helpers.py`: `split`, `blocks`, `Trials`, `SPLIT_PAIRS`;
  - `synth.py`: `DEFAULT_LIMITS`, `choose_mode`, `open_space`, `settle`, `make_sizes`, `map_elites`,
    `choose`, `choose_fallback`, `choose_bands`, `worst_case_search`, `synthesize`;
  - `always_on.py`: `parse`, `merge`, `from_cli`, `pin`, `check_pins`, `evidence`, `plan`, `attach`,
    `survey`; data `shipped_patterns.json`;
  - `driver.py`: `build_all(always_on=)`, CLI `main`;
  - `provenance.py`: `base`, `collect`, `missing`; `freeze.py`: `freeze`, `verify`; `attest.py`:
    `session`, `attest`, `load`; `challenge.py`: `draw`; `evaluation.py`: `plan`, `record`, `review`,
    `kernel_match`; `acceptance.py`: `check`;
  - `floor.py`: `derive`, `least`, `counted`, `no_kernel`, `breaches`; in `synth.py`
    `kernel_floor`, `floor_families`, `known_kernels`, `derived_kernels`, `final_refusal`,
    `mode_shapes`, `alternatives`,
    `floor_least`, `derives_without`, `floor_published`, `floor_breaches`, `starting_seeds`,
    `narrow_forms`; in `shapes.py` `floored`, `least_sizes`, `no_kernel_reason`;
  - `identity.py`: `RUN_DEPENDENT`, `view`, `digest`, `compare`, `guard_policy`, `time_limited`, CLI `main`;
  - `names.py`: `KINDS`, `current`, `translate`;
  - `select.py`, `scoring.py`, `shapes.py`, `guard.py`.
- `advisor/models.py`: `Roofline`, `ideal_us`, the hardware tables.
- `advisor/library.py` (`validate`, `publish`), `advisor/jobs.py` (job states, limits), `advisor/spec.py`
  (request parsing).
- `mcp/server.py` and `mcp/tools.py`: `TOOLS`, `INSTRUCTIONS`, `PROMPTS`, `_zero_shot_build`,
  `_zero_shot_types`, `problem_type_support`, `_required_settings_schema`,
  `_required_settings_capabilities`; `Server(always_on=)` and `--required-settings`.
- `shared/origami/edit_delta/bindings.cpp`: Python entry points `architectures`, `reference_devices`,
  `profile`, `runtime_profile_source`, `instructions`, `data_types`, `rank_latency` (result field
  `mi_known`), `rank_order`, `rank_picks`, `selection_refusals`, `rank_inputs`, `RANK_PARITY`;
  internal helpers `make_hardware`, `make_runtime_config`, `type_table`.
  `edit_delta/devices.json`: the reference device records.
- `advisor/zeroshot/scoring.py`: `profile`, `probe_native`, `probe_all`, `loader_record`,
  `RuntimeScorer.admits`, `RuntimeScorer.picks`, `RuntimeScorer.inputs`, `data_types`,
  `problem_type_of` and `capability`.
- `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py`: the C5 rule (a
  `ThreadTile` must be a multiple of its `VectorWidth`).
- Tests: `tests/test_zeroshot.py`, `tests/test_coverage.py`, `tests/test_always_on.py`,
  `tests/test_mechanized.py`, `tests/test_trace_audit.py`, `tests/test_certificate_stats.py`,
  `tests/test_coverage_cache.py`, `tests/test_prepared_cache.py`, `tests/test_zero_shot_request.py`,
  `tests/test_zero_shot_cli.py` and, for these documents, `tests/test_zero_shot_docs.py`.

[h-2.1]: KINTSUGI_ZERO_SHOT_HISTORY.md#21-runs
[h-2.2]: KINTSUGI_ZERO_SHOT_HISTORY.md#22-independent-review-findings-run-67-and-resolutions
[h-3]: KINTSUGI_ZERO_SHOT_HISTORY.md#3-gpu-evaluation-of-the-earlier-runs
[h-3.1]: KINTSUGI_ZERO_SHOT_HISTORY.md#31-procedure-evaluation-sizes-and-comparison-with-shipped-hipblaslt
[h-3.3]: KINTSUGI_ZERO_SHOT_HISTORY.md#33-second-evaluation-the-product-out-of-box-test-set
[h-4]: KINTSUGI_ZERO_SHOT_HISTORY.md#4-moves-into-the-mcp-or-code-status
[h-6]: KINTSUGI_ZERO_SHOT_HISTORY.md#6-commits
[runbook]: KINTSUGI_ZERO_SHOT_RUNBOOK.md
