# Zero-shot library builds

This page introduces zero-shot library builds. It states the goal and the constraints, follows one
build from the request to the acceptance check, and defines the terms the other zero-shot pages use.
Read it first if you build, check or evaluate a zero-shot library, or if you change the code that
does. The [Terms](#terms) table at the end defines the names this page uses.

## What a zero-shot build is

A zero-shot build produces a hipBLASLt Origami GEMM library (`LibraryType: Prediction`) for an
architecture without GPU tuning. The build runs on the CPU only. TensileLite's generator supplies
the candidate kernels, and a performance model ranks them. The model is Origami latency for MI
kernels and the advisor's roofline for MAC kernels. The build reads no existing logic file and no
built library. It starts from one plain-English MCP request.

The Origami latency comes from Origami's `edit_delta` scorer. The scorer is a separate Origami
change that Kintsugi depends on, and [Components](components.md) says where a build finds it.

The zero-shot pages describe the process, its mathematics, what is enforced where and what the MCP
tools do on a server that reads no existing logic. The [runbook](runbook.md) gives the commands, in
order, to build, check and evaluate a library for an architecture. The
[gfx1201 case study](case-study-gfx1201.md) reports one application of the method. The server's
options, the environment variables, the MCP tools and the schemas are listed by the generated
reference, which [API reference](../api-reference.md) explains how to build.

## Goal

The goal is that one MCP request, such as the one below, produces a library for every GEMM problem
type the architecture supports. The library must answer any (M, N, K), including sizes nobody knew
in advance.

> Build an Origami library for gfx1201 for every data type you support, focused on out-of-the-box
> performance for that architecture, built well enough that for any MNK, including an MNK not known
> in advance, it delivers excellent out-of-the-box peak performance as much as possible.

The request states no kernel count, target, budget or size. Besides wait times, it is the only input
the client sends.

## Constraints

| Constraint | Meaning | How it is enforced |
|---|---|---|
| CPU only | No GPU is used before the libraries are frozen. | The operator sets the device masks and hides the GPU device node. A worker sets `HIP_VISIBLE_DEVICES` to `-1` only where it is unset, and sets no other mask. The synthesis code never launches a kernel. |
| No existing logic | The build reads no shipped logic, installed library, other job or benchmark data. | A PEP 578 audit hook runs in the server, in the driver command and in every worker. It works at the Python level and is not a sandbox. A job without an active file-read audit of the session fails its build checks. The operator can also run the server under `strace`. `attest` reviews that log and accepts only a trace of that job. [Read guard](read-guard.md) has the details. |
| Origami-scored | MI kernels are ranked with the Origami latency the runtime uses to dispatch. MAC kernels are ranked with the advisor's roofline. | The scorer's `rank_latency` and `rank_order` bindings rank kernels on a device profile. A profile exists for every architecture Origami names, given a device record. It is the runtime's own construction only where device properties are on record. [Scoring](scoring.md) has the details. |
| No caller knobs | The kernel count, the target, the budget and the sizes are not taken from the request. | The MCP returns `needs_input` for every stated target, duration, cap, size, efficiency reference, backend, CU count or hardware override. It does the same for a batch count or a problem class that no library of the build holds. The rule covers the fields of the request and its prose. [Requests](requests.md) and [MCP tools](mcp-tools.md) have the details. |
| GPU evaluation after the build | GPU results never feed back into the build they measure. | The freeze is automatic. The evaluation sizes are seeded by the architecture and by the digest of the frozen library list. A plan is published once, with a receipt. Results are re-derived from stored result sets. [Evaluation](evaluation.md) has the details. |

[Design decisions](design-decisions.md) has the full table of what the code or the MCP enforces and
what is left to the prompt or the runbook.

## End-to-end flow

A build goes through the steps below. The server is started with `--no-existing-logic`.

1. The client sends the request to `kintsugi_parse_request` and starts the build with
   `kintsugi_build_library`. The tool calls the driver's build function, `build_all`. It passes the
   logic root in `deny`, which lists the directories that every read guard of the build refuses. It
   passes `types=None` when the request asks for every type.
2. The driver enumerates the architecture. Every candidate problem type and layout gets one verdict,
   which is `served`, `gap`, `inconclusive`, `excluded` or `error`.
   [Problem types](problem-types.md) describes the enumeration.
3. The driver writes `scope.json` before any synthesis starts.
4. The driver starts a pool of spawned processes. The pool has one task for each supported problem
   type and layout in the scope. It has one more for each supported MX case of the scope that the
   request does not exclude, and one for each form library that the job plans.
   [MX cases](mx-cases.md) and [Request forms](request-forms.md) describe those libraries. Each
   worker runs under the read guard and synthesizes one library. The stages of a synthesis are
   listed after these steps.
5. The driver reads the file-read audit of every worker. If one is missing or unclean, every library
   of the job is moved to `withdrawn-audit/`.
6. The problem-type coverage check runs, and the batch outcome is `built`, `partial` or `failed`.
   [Coverage check](coverage-check.md) describes the check.
7. The build record and the session's file-read audit are added, and the verdict is `checks_passed`,
   `checks_failed` or `failed`.
8. The driver writes the job record, `zero-shot-job.json`, which holds the effective request.
9. The job is frozen. Each file is reconciled with its worker's record, with its audit and with the
   bytes that were validated. Then `libraries.sha256`, `freeze.json` and `FROZEN` are written and
   the sealed files are made read-only. [Publishing](publishing.md) describes the freeze.
10. The job state follows the verdict and also needs the freeze to verify under the issued digest.
    The state is `succeeded` only if every check passed.
11. The client calls `kintsugi_freeze_check`, then `kintsugi_evaluation_sizes`, which is seeded by
    the freeze, then `kintsugi_evaluation_plan`. The plan uses the default methodology, overrides of
    it or a replacement. The call returns `plan_sha256`, which is the receipt of the plan.
    [Evaluation](evaluation.md) describes this step and the three after it.
12. Outside the MCP, the operator builds the library for the GPU and runs the timing commands of the
    plan, with UID capture and load proof. `attest` reviews the `strace` log of the session.
13. `kintsugi_record_evaluation` stores the result rows as a result set and checks the kernel match
    by a CPU replay.
14. `kintsugi_acceptance_check` re-derives every check and reports. It is advisory.

Inside a worker, the synthesis of one architecture, problem type and layout runs these stages in
order.

1. The oracle is set up. It derives kernels with TensileLite and generates their code. The epilogue
   is probed, and the mode is chosen. The mode is MI or MAC. [Legality](legality.md) describes this
   stage.
2. The sizes are sampled into four sets. They are the training sizes, the unseen sizes, the routing
   sizes and the final test. [Shape sampling](shape-sampling.md) describes them.
3. The starting kernels seed MAP-Elites, which produces the shortlist.
   [Kernel space](kernel-space.md), [Starting kernels](starting-kernels.md) and
   [Selection](selection.md) describe this stage and the next one.
4. A library is chosen from the shortlist. An MI library is chosen with Saturate and then refined. A
   MAC library is chosen with a greedy fallback selection and then, optionally, routed by bands of
   arithmetic intensity.
5. The round loop runs round 0 and at most `extra_rounds` more. A round measures the dispatched
   throughput loss on the unseen sizes and on the training sizes, runs the worst-case search and
   computes the verdict of the selection check. Then the loop stops, or it feeds the failing sizes
   back into a focused MAP-Elites and chooses again. [Selection check](selection-check.md) describes
   the loop.
6. The online bound and the MILP minimum cover are computed, and the logic file is written.
7. A staged copy of the file is validated with TensileLite's loader and with
   `tensilelite logic --check-all`. Then the file is published.

## What built means

A build makes seven separate decisions, and they are easy to confuse. The table lists each one with
what the code does.

| Decision | What the code does | Module |
|---|---|---|
| Loader and build check | A staged copy of the logic file is loaded with TensileLite's loader, without sample sizes, and `tensilelite logic --check-all` runs on it. A failed build check rejects the file. | [synth.py](../../advisor/zeroshot/synth.py) |
| Publication | After the build check, the file is published when the loader status is `accepted` or `unchecked`. `unchecked` means that the loader is unavailable. Only `accepted` gives a library row with the outcome `built`. `unchecked` gives `written_not_loaded`. | `synth.py` |
| Selection check | The check controls when the round loop stops and records the reasons in the record's `selection_check`. A library whose loop stops on a resource cutoff, on no progress or on a stall is still published. | [select.py](../../advisor/zeroshot/select.py), `synth.py` |
| Worker file-read audit | A missing or unclean file-read audit of any worker withdraws every library of the job. The server's audit and the external `strace` log are reviewed separately. | [driver.py](../../advisor/zeroshot/driver.py) |
| Batch outcome | The result's `outcome` is `built` when every library row is `built` and the scoped problem-type coverage check passes. Otherwise it is `partial` if any file was written, and `failed` if none was. | `driver.py` |
| MCP job state | The job runner recomputes the final verdict, which is the verdict together with a freeze that verifies under the digest the build issued. The state is `succeeded` only for `checks_passed`. Otherwise it is `checks_failed`, which means that libraries were written and a build check did not pass, or `failed`. The first text block of the tool result is `CHECKS PASSED`, `CHECKS FAILED: reasons` or `FAILED: reasons`. | [jobs.py](../../advisor/jobs.py), `driver.py`, [server.py](../../mcp/server.py) |
| Acceptance check | `kintsugi_acceptance_check` re-derives every check and reports each one as pass, fail or unavailable. It is advisory and changes nothing. | [acceptance.py](../../advisor/zeroshot/acceptance.py) |

A client reads `result.verdict`. The verdict combines the build checks, which are the first five
decisions of the table together with the session's read guard, the required settings and the build
record. The parts are in the result as well, as `result.outcome`, `result.scope`, `result.coverage`,
the file-read audits of the workers and each library's `selection_check`. The verdict is
`checks_passed` only if all of the following are true.

- The outcome is `built`.
- Every library is accepted by the loader, has a passing selection check and ran with the search
  settings the job records.
- The problem-type coverage check passes.
- Every worker has a clean file-read audit.
- The session ran under an active read guard that recorded no violation.
- Every required setting is met.
- The build record holds its values. They are the commit, the hashes, the fixed limits and the
  search settings.

The verdict that a finished build returns also needs the freeze to verify under the digest the build
issued. The job record on disk holds the verdict of the build checks alone, because the freeze seals
that record. The job state follows the returned verdict. The acceptance check is no part of either.
It runs later, on the frozen job and the GPU results, and changes nothing.

A claim about the whole architecture needs two more things, `scope.all_types=true` and
`coverage.scope="architecture"`.

## Terms

The pages and the tools use these names. Each term is defined again on the page that works it out.

| Term | Meaning |
|---|---|
| zero-shot build | A CPU-only library build without GPU tuning. TensileLite generates candidate kernels. Kintsugi uses Origami latency for MI kernels and the advisor's roofline model for MAC kernels. The build runs no GPU kernel and reads no existing logic file or built library. |
| file-read audit | A record of the file accesses visible to the Python read guard, including the reads it refused. The server, the driver command and the workers keep these records. Native accesses and some descriptor-relative opens need a separate trace review, which [Read guard](read-guard.md) describes. |
| problem type | A GEMM problem type as TensileLite defines it. A library is built per data types and per transposes of A and B. The data types are the `type` of a record. They are written as the input type, the output type and the compute type, as in `f16->f16/f32`. The transposes are the `layout` of a record. They are written `NN`, `NT`, `TN` or `TT`, with `C` for a conjugate transpose. |
| supported | A problem type and layout for which the applicable CPU probes pass. [Problem types](problem-types.md) describes the probes. For an MX case, every CPU stage must pass, including scoring, loading and the artifact check. The records hold one of five verdicts for a problem type and layout and for an MX case. The table after this one gives the word the pages use for each. |
| form | A set of fields that a request carries on top of a problem type, such as a scale or a swizzled operand. The commands and the tools call the forms variants. [Request forms](request-forms.md) defines them. |
| MX case | One request class with MX block scaling or a 4-bit or 6-bit input. A case is a problem type, a layout, a block scale mode or none on each operand and a storage order on each operand. [MX cases](mx-cases.md) defines them. |
| MI kernel, MAC kernel | An MI kernel uses the architecture's matrix instructions. A MAC kernel uses vector multiply-accumulate instructions. |
| searched parameters | The TensileLite solution parameters the search varies. A tuning YAML calls them fork parameters. The values one kernel has for them are its parameter set. |
| starting kernels | The kernels the search starts from, enumerated from TensileLite's parameter registry. |
| shortlist | The MAP-Elites archive, including focused elites, together with a best kernel for each training size whose maximum utility is positive. The library is selected from this set. |
| throughput loss | At a size with positive best utility, 1 - (the predicted throughput of the kernel being evaluated / the highest predicted throughput of a shortlisted kernel at that size), using the same model for both. The verdict uses the dispatched kernel. MI selection uses the best selected member. [Selection](selection.md) defines how missing kernels and scores are handled. |
| limits | The throughput-loss limits are 0.05 for the maximum and 0.03 for the 95th percentile. Training and unseen sizes are checked as a whole and by regime. The final test must meet the same limits. The worst-case search flags servable sizes strictly above 0.05. [Selection check](selection-check.md) describes the checks. |
| unseen sizes | A sample of sizes that is never used to select kernels. The limits are checked on it after every round. |
| routing sizes | A sample of sizes on which the routing of a vector (MAC) library is chosen. The routing says whether the library routes sizes to kernels by bands of arithmetic intensity, and by how many bands. The sample is never used to select kernels. |
| worst-case search | A heuristic search for sizes with high dispatched throughput loss. If another round runs, it receives failing sizes from the search, including sizes above the limit, sizes no shortlisted kernel admits and sizes for which no admitted kernel has a finite model score. |
| selection check | A per-library check based on model forecasts. The loop must stop on a passing round, covering training, unseen sizes and the worst-case search, and the final test must pass. Missing coverage or scores, unresolved launches, loader withdrawals and failures of the size-domain floor checks can also cause failure. [Kernel space](kernel-space.md), [Shape sampling](shape-sampling.md) and [Selection check](selection-check.md) describe these causes. |
| required settings | Settings supplied by the server or requested for a build. Required kernel parameters are pinned during synthesis. Required epilogue features are attached after selection. [Required settings](required-settings.md) describes them. |
| problem-type coverage check | Checks that the built libraries cover the required problem types, layouts, forms and MX cases in scope and that their files match the required problem types. A problem type in scope that is not buildable or undetermined, or whose probe ended in an error, also fails the check. [Coverage check](coverage-check.md) describes it. |
| build checks, verdict | The job record reports whether the build checks passed, a check failed after libraries were written, or the job failed. The checks cover the batch outcome, library loading and selection, search settings, scoped coverage, file-read audits, session read guard, required settings and build record. The final job verdict also requires the freeze to verify under the issued digest. [What built means](#what-built-means) lists the conditions. |
| build record | The record of what built a job. It holds the commit, the source and tool hashes and the settings, and it is the `provenance` of the job record. |
| freeze | The final build step records the SHA-256 digests of the build artifacts, writes the digest of `freeze.json` to `FROZEN` and makes the sealed files and library directories read-only. [Publishing](publishing.md) lists the artifacts. |
| evaluation sizes | The sizes used in GPU evaluation. Fresh cases are drawn after freeze verification and exclude every size scored during the build. The known failing sizes of the last search round, which are above the limit, without a kernel or without a model score, form a separate diagnostic sample. |
| acceptance criteria | The speedups the evaluation must reach, registered with the plan before anything is measured. |
| result set | The result rows of one `record` call. Every one is kept, and the latest is the one evaluated. |
| kernel match | For every planned zero-shot timing case, the launched kernel's UID matches the UID selected by a CPU replay of the same request. The baseline kernel match is checked separately. |
| acceptance check | An advisory check that re-derives the applicable build and evaluation checks, including the kernel matches and acceptance criteria. Every applicable check must pass. An unavailable check prevents acceptance. Nothing is installed. [MCP tools](mcp-tools.md) describes the check. |

The verdict of a problem type and layout, and of an MX case, is one of five values. The pages use a
plain word for each. A form and a job have verdicts of their own, which
[Request forms](request-forms.md) and [What built means](#what-built-means) give.

| Recorded verdict | Word in these pages | Meaning |
|---|---|---|
| `served` | supported | The applicable CPU probes pass. |
| `gap` | not buildable | A kernel assembles, but a build makes no library from it. [Problem types](problem-types.md) and [MX cases](mx-cases.md) give the causes. |
| `inconclusive` | undetermined | No kernel assembled and nothing explains why. |
| `excluded` | not supported | A capability fact rules it out. The hipBLASLt API cannot request it, the target computes the other fp8 encoding, TensileLite refuses the problem type or writes its kernels for another target only, or TensileLite or the target has no instruction for it. |
| `error` | check error | A tool or a probe failed. |

## Related pages

The zero-shot pages follow the order of a build. [The index](../index.md) lists every page.

- [Components](components.md) lists the modules and what each is responsible for.
- [Requests](requests.md) describes how a build reads a request.
- [Problem types](problem-types.md) describes how the problem types of an architecture are
  enumerated.
- [Request forms](request-forms.md) describes the forms a request adds to a problem type and how a
  job builds them.
- [MX cases](mx-cases.md) describes MX block scaling and 4-bit and 6-bit inputs.
- [Coverage check](coverage-check.md) describes the problem-type coverage check.
- [Coverage cache](coverage-cache.md) describes the cache of the enumeration, the prepare step and
  the read-only mode.
- [Legality](legality.md) describes the legality oracle, the epilogue and the mode.
- [Helper processes](helper-processes.md) describes the helper processes of a library and how a
  build is cancelled.
- [Kernel space](kernel-space.md), [Shape sampling](shape-sampling.md), [Scoring](scoring.md),
  [Selection](selection.md) and [Selection check](selection-check.md) describe the synthesis of one
  library.
- [Publishing](publishing.md), [Workers and the CPU budget](workers-and-budget.md) and
  [Shares](shares.md) describe how a job is written, frozen, run and built on several hosts.
- [Read guard](read-guard.md) describes the guard that every build runs under, and
  [Required settings](required-settings.md) describes what a server or a request can require of
  every library.
- [Statistics](statistics.md) explains how to read the numbers a build reports.
- [Design decisions](design-decisions.md) records the decisions and what is enforced where.
- [Evaluation](evaluation.md) and [Evaluation methodology](evaluation-methodology.md) describe the
  GPU evaluation of a frozen job and its default methodology.
- [MCP tools](mcp-tools.md) describes the tools of the server.
- [Limitations](limitations.md) lists what a zero-shot build does not do.
- [Runbook](runbook.md) and [Evaluation runbook](runbook-evaluation.md) give the commands of a build
  and of its evaluation, in order.
- [gfx1201 case study](case-study-gfx1201.md) reports one application of the method.
