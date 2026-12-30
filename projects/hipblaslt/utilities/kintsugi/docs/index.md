# Kintsugi wiki

This page is the catalog of the Kintsugi documentation. It lists every page with a one-line
summary, grouped by category. Read it first, whether you are a person or an agent.

## How to use the wiki

- Find the page for your question in the tables below and follow the links from there. Each page
  covers one topic and ends with the pages next to it.
- The pages explain behavior, reasons and procedures. They do not list commands, options, tools,
  environment variables or schemas. The [generated reference](api-reference.md) holds those
  lists, built from the code, and `hipblaslt-kintsugi --help` prints the commands.
- The code, its tests and its data files are the source of truth. When a page and the code
  disagree, the code is right and the page needs a fix.
- [`AGENTS.md`](../AGENTS.md) says how the wiki is organized and how to keep it current.
  `git log -- docs/` is the record of changes.

## Start here

| Page | Summary |
| --- | --- |
| [Overview](overview.md) | What Kintsugi is for, its parts and how they fit, the command conventions and the exit codes |
| [Getting started](getting-started.md) | What each command needs, running from a checkout, the install and a first run |

## Using Kintsugi

| Page | Summary |
| --- | --- |
| [Runtime edits](runtime-edits.md) | Plan, time and export a launch override, how a measurement works and how hipBLASLt applies the overlay |
| [Structural edits](structural-edits.md) | Ask the generator about a change to stored kernel state and write it as a checked logic patch |
| [Parameter space](parameter-space.md) | Explore the configuration space of a logic file or a tuning config with the viewer, the oracle's queries and evidence |
| [Optimization graph](optimization-graph.md) | The graph of edits, guards, forecasts and measurements, its viewer and its JSON form |
| [MCP server](mcp-server.md) | Serve the advisor to an agent, with the modes, the kernel selection, jobs, server options and the build scripts |

## The planner

| Page | Summary |
| --- | --- |
| [Planner overview](planner/overview.md) | The TensileLite half of Kintsugi, with its parts, a quick start and what its verdicts mean |
| [Launch planner](planner/launch-planner.md) | How launch overrides are proposed and checked, what the plan records and when an automatic split is resolved |
| [Structural planner](planner/structural-planner.md) | How a structural edit is replayed through library creation, with companions and neighbor policies |
| [Planner parameter space](planner/parameter-space.md) | The space document, request states, queries, evidence and parity |
| [Adding a parameter](planner/adding-a-parameter.md) | How to add a runtime or a structural parameter to the tables |

## Zero-shot libraries

A zero-shot build makes an Origami library for an architecture on the CPU, without GPU tuning.
Read the overview first. The other pages follow the order of a build.

### Method and scope

| Page | Summary |
| --- | --- |
| [Zero-shot overview](zero-shot/overview.md) | The goal, the constraints, one build from the request to the acceptance check, and the terms every page uses |
| [Components](zero-shot/components.md) | The parts of the zero-shot code and what each one is responsible for |
| [Design decisions](zero-shot/design-decisions.md) | The decisions that shape a build, and which rules the code enforces and which are left to the operator |
| [Limitations](zero-shot/limitations.md) | What a zero-shot build does and does not do |
| [Problem types](zero-shot/problem-types.md) | How the GEMM problem types of an architecture are enumerated and given a verdict |
| [Request forms](zero-shot/request-forms.md) | The forms a request can add to a problem type, such as scaled or converted inputs, and how libraries are built for them |
| [MX cases](zero-shot/mx-cases.md) | Requests with MX block scaling or a 4-bit or 6-bit input, from the verdict of a case to its library |
| [Coverage check](zero-shot/coverage-check.md) | The check that a job built a library for everything its scope requires |
| [Coverage cache](zero-shot/coverage-cache.md) | The on-disk cache of the architecture enumeration and how a build reads a prepared one |
| [Requests](zero-shot/requests.md) | How the server reads a request, what each statement selects and when it asks a question |
| [Required settings](zero-shot/required-settings.md) | Kernel parameters and epilogue features that every library of a build must carry |

### Synthesis of one library

| Page | Summary |
| --- | --- |
| [Legality](zero-shot/legality.md) | How Kintsugi decides that a kernel exists, which epilogue a library carries and which kernel family it is built from |
| [Helper processes](zero-shot/helper-processes.md) | The processes that compute beside the worker of a library, and how a build is cancelled |
| [Kernel space](zero-shot/kernel-space.md) | The kernels a search can reach, with the parameters it varies and the ones it holds |
| [Starting kernels](zero-shot/starting-kernels.md) | Where a search starts in the kernel space and how mutation moves it |
| [Shape sampling](zero-shot/shape-sampling.md) | The problem sizes a library is chosen and checked on, and the evaluation sizes drawn after the freeze |
| [Size-domain floor](zero-shot/size-domain-floor.md) | How the sizes that no kernel of a library can serve are found and leave its size domain |
| [Scoring](zero-shot/scoring.md) | How a kernel is scored at a size with Origami's latency or the roofline, and which device the score assumes |
| [Dispatch replay](zero-shot/dispatch-replay.md) | The CPU prediction of which kernel the runtime launches from a library at a size |
| [Selection](zero-shot/selection.md) | The search that makes a shortlist, throughput loss, the selection of the final set and its bounds |
| [Selection check](zero-shot/selection-check.md) | The worst-case search, the rounds and the check that decides whether a selected library is good enough |
| [Statistics](zero-shot/statistics.md) | What each number in a library record means and why it was chosen |

### Building, publishing and comparing jobs

| Page | Summary |
| --- | --- |
| [Publishing](zero-shot/publishing.md) | How a selected set becomes a logic file, which checks publish it, what the job records and how the freeze seals it |
| [Workers and the CPU budget](zero-shot/workers-and-budget.md) | The processes of a build, the CPU budget they share and how a build is cancelled |
| [Check processes](zero-shot/check-processes.md) | The extra processes that parse logic files for the coverage check, the freeze and a merge |
| [Stage records](zero-shot/stage-records.md) | The time and memory a build records for each stage of each library and of the job |
| [Read guard](zero-shot/read-guard.md) | The guard that refuses reads of existing logic and built libraries, the file-read audit it keeps and the review of an external trace |
| [Shares](zero-shot/shares.md) | Building one job as shares on hosts that share nothing |
| [Merging shares](zero-shot/merging-shares.md) | What the merge of shares checks, what the merged job records and what it does not protect against |
| [Job identity](zero-shot/job-identity.md) | The tool that says whether two frozen jobs are the same build |

### Evaluation on a GPU

| Page | Summary |
| --- | --- |
| [Evaluation](zero-shot/evaluation.md) | The rules of planning an evaluation, recording its results and the acceptance check |
| [Evaluation methodology](zero-shot/evaluation-methodology.md) | What the default methodology sets and the evidence behind each setting |
| [Evaluation settings](evaluation-settings.md) | The settings of the methodology and how to print, override or replace them |
| [Run-time conditions](zero-shot/run-time-conditions.md) | How the conditions of a request, such as beta, bias or padding, are derived for a library and timed |

### Server, procedure and case study

| Page | Summary |
| --- | --- |
| [Zero-shot MCP tools](zero-shot/mcp-tools.md) | What the server does when it reads no existing logic, how its tools group into stages and what it enforces |
| [Build runbook](zero-shot/runbook.md) | Procedure, steps 0 to 5. Prerequisites, the scorer, the coverage probe, the traced build over the MCP and the build on several hosts |
| [Evaluation runbook](zero-shot/runbook-evaluation.md) | Procedure, steps 6 to 11. Check the records and the trace, verify the freeze, plan the GPU evaluation, record the results and run the acceptance check |
| [gfx1201 case study](zero-shot/case-study-gfx1201.md) | The gfx1201 experiment, with what was built, what the builds showed and what changed in Kintsugi |
| [gfx1201 case study, the build](zero-shot/case-study-gfx1201-build.md) | The gfx1201 build in numbers, with the libraries, their coverage, the selection-check statistics, the build cost and the audit counts |
| [gfx1201 case study, the evaluation](zero-shot/case-study-gfx1201-evaluation.md) | The two GPU evaluations of the gfx1201 libraries and their measurements |

## Reference

| Page | Summary |
| --- | --- |
| [API reference](api-reference.md) | What the generated reference covers, the command that builds it from the code and how it stays complete |
| [Testing](testing.md) | How to run the two suites, what the markers mean and how coverage is checked |
| [Design language](design-language.md) | The palette, marks and rules of the parameter-space viewer |

## Talks

| Page | Summary |
| --- | --- |
| [Talks and presentations](talks.md) | Two recorded videos and the slides of the Kintsugi talk |

## Outside the wiki

| File | Summary |
| --- | --- |
| [`README.md`](../README.md) | The entry page of the utility, with a quick start |
| [`AGENTS.md`](../AGENTS.md) | The rules for agents, and how to maintain this wiki |
| [Planner README](../../../tensilelite/tensilelite/Kintsugi/README.md) | The entry page of the planner package |
| [Using Kintsugi with hipBLASLt](../../../docs/how-to/how-to-use-kintsugi.rst) | The hipBLASLt how-to for a library user |

## Related pages

- [Overview](overview.md) is the place to start if you have not used Kintsugi.
- [API reference](api-reference.md) explains the generated lists.
