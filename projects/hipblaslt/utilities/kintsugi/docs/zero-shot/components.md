# Zero-shot components

This page lists the parts of the zero-shot code and what each one is responsible for. Use it to find
the module behind a behavior that another page describes. It does not list functions, classes or
options. The generated reference lists those, and [API reference](../api-reference.md) explains how
to build it.

The zero-shot modules are in `advisor/zeroshot/` of the Kintsugi package, which is
`projects/hipblaslt/utilities/kintsugi/` in the repository. The sections below group them by the
part of a build they belong to. [Zero-shot library builds](overview.md) shows where each part runs
in a build.

## Enumeration and coverage

These modules decide which problem types, forms and MX cases an architecture supports, and check
that a job built a library for each one in its scope.

| Module | Responsibility |
|---|---|
| [coverage.py](../../advisor/zeroshot/coverage.py) | Enumerates the candidate problem types and layouts and gives each a verdict. It also probes the forms, loads a job for checking, runs the problem-type coverage check and has a command line. |
| [axes.py](../../advisor/zeroshot/axes.py) | Classifies every key of TensileLite's `ProblemType`, each with its evidence. It holds the value domains, what the API can request, the request forms and their labels, and the header check that the coverage check uses. |
| [mx.py](../../advisor/zeroshot/mx.py) | Covers MX block scaling and 4-bit and 6-bit inputs. It holds the catalog of cases, gives one verdict per stage, holds the kernel rules, makes the plan a library is built from, runs the MX artifact check and has a command line. Its copy of the hipBLASLt API tables is `mx_api.json`. |
| [discovery.py](../../advisor/zeroshot/discovery.py) | Shares one enumeration of an architecture between the callers that ask for it at the same time, runs the probes in worker processes and records what the enumeration cost. |
| [support.py](../../advisor/zeroshot/support.py) | Builds the support table of a job, which is `support_matrix` in the job record. For each data type and transpose the table says whether a library was built and whether its selection check passed, or that it failed, was not requested or is not supported. It gives kernel counts and the MX cases. The text of the table is the end summary that the client and the driver's command line print, and a command line prints it for a job on disk. |

[Problem types](problem-types.md), [Request forms](request-forms.md), [MX cases](mx-cases.md),
[Coverage check](coverage-check.md) and [Coverage cache](coverage-cache.md) describe this part.

## Legality and the search space

These modules decide which kernels exist for a problem type and which parameters the search varies.

| Module | Responsibility |
|---|---|
| [oracle.py](../../advisor/zeroshot/oracle.py) | Uses TensileLite as the legality oracle. It turns a parameter set into a derived `Solution` and generates the kernel's code in process. The coverage probes also assemble the code. The module also builds problem types, writes logic files with the `DeviceNames` of the architecture and runs the build's own check of a logic file. |
| [genes.py](../../advisor/zeroshot/genes.py) | Gives every parameter of TensileLite's catalog one role. A parameter is searched, pinned or excluded. It builds the search space of a target, with its domains, moves, starting kernels, feature probe and record. It holds the blind rule and the pin audit, and has a command line. |
| [floor.py](../../advisor/zeroshot/floor.py) | Computes the floor of a library, which is the least its kernels assert of a size. The floor covers the narrowest reads, the shallowest loop, the smallest macro tiles and the buffer loads and stores, and the generator answers each question. The sizes that every floor kernel refuses leave the size domain. |
| [always_on.py](../../advisor/zeroshot/always_on.py) | Handles the required settings. It parses them, pins the required kernel parameters, attaches the required epilogue features after selection and surveys the epilogue patterns of shipped libraries. |

[Legality](legality.md), [Kernel space](kernel-space.md), [Size domain floor](size-domain-floor.md)
and [Required settings](required-settings.md) describe this part.

## Synthesis of one library

These modules build one library for one architecture, problem type and layout.

| Module | Responsibility |
|---|---|
| [synth.py](../../advisor/zeroshot/synth.py) | Runs one synthesis from the epilogue probe to the written file. The stages are the mode, the search space, the sizes, the starting kernels, MAP-Elites, the shortlist, the selection, the round loop and the write. |
| [shapes.py](../../advisor/zeroshot/shapes.py) | Samples the sizes. It draws log-space Sobol and Halton samples, adds boundary strata, labels the regimes, and removes duplicates and excluded sizes. |
| [scoring.py](../../advisor/zeroshot/scoring.py) | Computes Origami's ranking of a library's kernels at a size as the hipBLASLt runtime computes it. It holds the selection filter, the runtime's pick, the record the loader check reads and the probe of the native scorer module. |
| [launch.py](../../advisor/zeroshot/launch.py) | Applies the host's launch-grid task predicate in the dispatch replay, under the handle's summation-order policy. |
| [select.py](../../advisor/zeroshot/select.py) | Chooses a library by throughput loss. It holds Saturate, the refinement, the minimum cover, the online bound, the statistics of the final set and the verdict of the selection check. |

[Shape sampling](shape-sampling.md), [Scoring](scoring.md), [Dispatch replay](dispatch-replay.md),
[Selection](selection.md), [Selection check](selection-check.md) and [Statistics](statistics.md)
describe this part.

## The build and its processes

These modules run a job, which is a batch of libraries, and share the CPUs between the libraries.

| Module | Responsibility |
|---|---|
| [driver.py](../../advisor/zeroshot/driver.py) | Runs a job. It finds the supported types, runs the process pool, gives each worker a read guard, withdraws the libraries when a file-read audit fails, runs the problem-type coverage check and writes the job record. It is also the build's command line. |
| [budget.py](../../advisor/zeroshot/budget.py) | Holds the CPU slots that builds share. It detects the CPUs, orders the starts, limits the threads, gives the build checks their turns, lends helper processes to running libraries and publishes the spare slots the helpers compute on. |
| [helpers.py](../../advisor/zeroshot/helpers.py) | Runs the optional helper processes of one library. The helpers derive and assemble candidates and score beside the library's process. Each one runs under the library's guard rules and writes an audit of its own. |
| [score_helpers.py](../../advisor/zeroshot/score_helpers.py) | Scores on the helper processes. It cuts a large scoring request into blocks of whole kernels, and it computes the trial sets of one step of a MAC fallback selection side by side. |
| [shares.py](../../advisor/zeroshot/shares.py) | Builds one job as N independent shares, on any hosts, and merges them. It holds the plan and its digest, a share's own directory and outcome, the host fingerprint and the checks of the merge. |
| [stages.py](../../advisor/zeroshot/stages.py) | Writes the stage records. For each stage of a library and of the job they hold the wall time, the CPU time, the peak memory, the processes started and the worker count. |
| [stop.py](../../advisor/zeroshot/stop.py) | Holds the stop request of an open-ended search. It names the two settings, a stop file and a stop time, and reads them. It imports nothing of the search, so a command names and checks them before it loads the search. |

[Workers and the CPU budget](workers-and-budget.md), [Helper processes](helper-processes.md),
[Publishing](publishing.md), [Shares](shares.md) and [Stage records](stage-records.md) describe this
part.

## Guard, audits and the freeze

These modules keep a build away from existing libraries and record what built a job.

| Module | Responsibility |
|---|---|
| [guard.py](../../advisor/zeroshot/guard.py) | Holds the read guard, a PEP 578 audit hook named `LibraryFree`, and the audit of an external `strace` log. |
| [provenance.py](../../advisor/zeroshot/provenance.py) | Writes the build record. It holds the commit, the hashes of the source, the scorer and the toolchain, the fixed limits and the search settings. |
| [freeze.py](../../advisor/zeroshot/freeze.py) | Reconciles each published file with its worker's record and audit, seals the job by writing `libraries.sha256`, `freeze.json` and `FROZEN`, and verifies a freeze. |
| [attest.py](../../advisor/zeroshot/attest.py) | Writes the session record of a job and reviews an external `strace` log that is bound to the job's freeze. |
| [identity.py](../../advisor/zeroshot/identity.py) | Decides whether two frozen jobs are the same build. It makes a canonical view of a job, in which each Solution UID is replaced by its order of first appearance and only the listed keys that depend on the run are normalized. It computes the digest of that view, compares two jobs, reports the guard policies of the two sessions apart and has a command line. |
| [names.py](../../advisor/zeroshot/names.py) | Reads a record whose keys or values were renamed after it was written. A frozen job is never rewritten, so such names stay on disk. The module has one rule for each renamed key or value, by kind of document. The kinds are the job record, the library record, the freeze, the audit and the evaluation documents. |

[Read guard](read-guard.md), [Publishing](publishing.md) and [Job identity](job-identity.md)
describe this part.

## Evaluation

These modules plan and check the GPU evaluation of a frozen job. None of them runs a GPU.

| Module | Responsibility |
|---|---|
| [challenge.py](../../advisor/zeroshot/challenge.py) | Draws the evaluation sizes from the freeze. |
| [methodology.py](../../advisor/zeroshot/methodology.py) | Holds the evaluation methodology a plan uses. That is the shipped default in `default_methodology.json`, the overrides and replacements merged into it, and the checks of its commands against the bench. |
| [conditions.py](../../advisor/zeroshot/conditions.py) | Holds the run-time conditions a frozen library is exercised under, and their timing cases in an evaluation plan. The conditions are beta, bias, activation, strides, batch layout, alpha source, scaling and workspace. |
| [evaluation.py](../../advisor/zeroshot/evaluation.py) | Makes the evaluation plan from a methodology, stores the result sets, reviews them and replays the dispatch on the CPU. |
| [records.py](../../advisor/zeroshot/records.py) | Keeps what an evaluation writes under `evaluation/`. That is the receipt of the plan, the chained result sets and the lock that the calls take turns with. |
| [acceptance.py](../../advisor/zeroshot/acceptance.py) | Runs the advisory acceptance check. |

[Evaluation](evaluation.md), [Evaluation methodology](evaluation-methodology.md) and
[Run-time conditions](run-time-conditions.md) describe this part.

## Code outside the zero-shot package

A zero-shot build also uses the following code.

- [models.py](../../advisor/models.py) holds the roofline model, which takes the vector rate as an
  argument, and the hardware tables.
- [server.py](../../mcp/server.py) and [tools.py](../../mcp/tools.py) are the MCP server and its
  tools.
- The native scorer module is `_origami_edit_delta`. It belongs to Origami's `edit_delta` component,
  which builds it beside the `origami-score` executable. The component is a separate Origami change
  that Kintsugi depends on, and Kintsugi does not contain it. In a tree that has the component, the
  bindings are `shared/origami/edit_delta/bindings.cpp` at the top of the repository, and
  `devices.json` in the same directory holds the reference device records. The module gives the
  Python code Origami's architectures, reference devices and device profiles, the instructions a
  profile knows and the ranking calls. [native.py](../../native.py) finds the module beside the
  executable, and `scoring.py` checks that it has the interface version and the calls the build
  needs. Without such a module the enumeration finds no supported problem type, as
  [Problem types](problem-types.md) explains.
- TensileLite's solution validation refuses the parameter sets that give no valid kernel. It is in
  `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py`. Zero-shot synthesis
  needs one rule there that is a separate TensileLite change, which Kintsugi depends on. The rule
  refuses a MAC kernel whose `ThreadTile` is not a multiple of its `VectorWidth`.
  [Legality](legality.md) explains why the oracle depends on that rule.

## Related pages

- [Zero-shot library builds](overview.md) gives the flow of a build and the terms.
- [API reference](../api-reference.md) explains how to build the generated reference of these
  modules.
- [MCP tools](mcp-tools.md) describes the tools that call these modules.
