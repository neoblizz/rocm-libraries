# Evaluation after the freeze

After a job is frozen, Kintsugi plans a GPU evaluation of it, records the results and checks whether
the job passes its acceptance check. The GPU run itself happens outside Kintsugi. For each step this
page states what the step needs, what it refuses and what it stores. Read it when you plan or record
an evaluation, or when you need to know what a passing acceptance check establishes.
[The evaluation runbook](runbook-evaluation.md) has the commands.

## The sequence

Each step refuses to run when the step before it has not produced what it needs.

| Step | Run by | What it guarantees |
|---|---|---|
| Verify the freeze | `kintsugi_freeze_check` | No evaluation step serves a job whose freeze does not verify |
| Draw the evaluation sizes | `kintsugi_evaluation_sizes` | The sizes follow from the freeze and are fixed once drawn. The fresh cases exclude every size the build scored |
| Publish the plan | `kintsugi_evaluation_plan` | Every command comes from the methodology. The plan is published once, and its sha256 is the receipt |
| GPU build and timing | The operator, from the plan | Nothing. This step is outside Kintsugi |
| Record the results | `kintsugi_record_evaluation` | Every reported row is held to the plan and stored as a result set. The evaluation is derived again from what is stored |
| Acceptance check | `kintsugi_acceptance_check` | Every check is derived again. The check is advisory and changes nothing |

The sizes are drawn by [challenge.py](../../advisor/zeroshot/challenge.py). The plan, the recording
and the derivation of the evaluation from the stored result sets are in
[evaluation.py](../../advisor/zeroshot/evaluation.py), what an evaluation keeps on disk is in
[records.py](../../advisor/zeroshot/records.py), and the acceptance check is in
[acceptance.py](../../advisor/zeroshot/acceptance.py). Each tool has a command-line form with the
same behavior.

None of these steps tests a kernel's output. A configuration that TensileLite accepts is taken as
valid.

## Evaluation sizes

The evaluation sizes are drawn after the freeze is verified. The architecture and the list of frozen
libraries determine the seed, so identical inputs and draw settings reproduce the sizes.

The set is published atomically, once, under `evaluation/challenge/`. A later call computes the set
again and refuses a stored set that differs. It also refuses other draw parameters than the ones the
set was drawn with. A `per_stratum` of 0 is a valid parameter. It is kept as given, and the default
does not replace it.

The draw has two samples, and each size is marked with its sample.

- The fresh cases (`fresh`) are drawn inside the caps of the draw and exclude every size that a
  search of the job gave its scorer. Those sizes are read from the frozen records. They include the
  splits, the probes, the samples of the worst-case search, the sizes fed back into later rounds,
  and the sizes that a failed search had scored.
- The known failing sizes (`known_failing`) are a separate, diagnostic sample. They are the sizes
  that the last round of a library's search still reported above the throughput-loss limit, without
  a kernel or without a model score. A size that the search trained on is left out, and so is a
  size outside the caps. These sizes come from the build, so they are not independent of it.

Only the fresh cases are independent of the build, and only they enter the acceptance criteria.

The draw is refused when the freeze does not verify, when a library has no size history in the
freeze, or when the caps leave a library without a fresh case. A library whose worker died without a
record has no size history.

## The evaluation plan

### What a plan holds

The plan holds a timing entry on both sides for every evaluation size of every covered type and
layout. One side loads the zero-shot library and the other the baseline. The two sides differ only
in the library directory. The plan also holds the capture of the launched solution UID, the
library-load proof, the timing cases under each planned run-time condition
([Run-time conditions](run-time-conditions.md)) and the request assumptions of the size model.

No bench flag is built into the code. Every command comes from the methodology document. That
document is the shipped default, the default with overrides, or a replacement
([The default evaluation methodology](evaluation-methodology.md)). The plan records the effective
document, its source and every overridden value.

No correctness test is planned.

### How a methodology is checked

The plan tool checks a methodology as follows.

- Each command template must contain a placeholder for everything its step depends on. For timing
  that is the case, the library and every setting. A plan therefore cannot claim a measurement that
  its commands do not select.
- Setting values are type-checked.
- An unknown step, setting or field is refused. A registered step that no plan renders is refused
  too.
- Rendered commands must tell the cases apart.
- A command is plain words with plain placeholders. A `hipblaslt-bench` option is filled only from
  the setting it stands for, for example `--iters` from the iteration count, with values and counts
  that the bench accepts.
- Every rendered command is checked before the plan is published.

Flags are validated only against a `--help` capture of the bench that will run. The capture must
list every option that a command emits, and an option may take a value only where the capture says
so. Without a capture the plan records that its flags are not validated, and the acceptance check
cannot pass.

### Diagnostic plans

A plan is labelled `acceptance` or `diagnostic`. A diagnostic plan can be run and recorded, and it
cannot count for acceptance. The plan lists each reason under `diagnostic_reasons`. The situations
that make a plan diagnostic include the following.

- The methodology does not state a planned run-time condition of a library, or a base case is not
  the bench's default request. A condition that the catalog excludes, with its reason and its
  evidence, needs no cases.
- The job's build checks failed. Such a job gets a plan only when the caller acknowledges the exact
  reasons of its verdict.
- A registered dataset has rows for a library whose record states no sampling domain.

[Run-time conditions](run-time-conditions.md) lists every reason that concerns a condition or a base
case.

### Published once

The plan is written to `evaluation/plan.json` by an exclusive create, so it is published once. Its
sha256, `plan_sha256`, is the receipt. Every result row must carry it, so a result is held to the
plan that its receipt names and to no other plan. Kintsugi does not observe when a measurement ran.
The receipt shows that the plan came first only to an operator who kept it before measuring.
Acceptance criteria can be attached only when the plan is published.

The plan tool refuses a methodology or a command that fails the checks above. It also refuses the
following.

- An incomplete methodology.
- An unknown placeholder or a placeholder with a format.
- Acceptance criteria it does not support.
- A job without evaluation sizes.
- A dataset that the session is denied. It is refused without being read.
- A second plan for the same freeze, and any plan once results exist.

## The GPU run

The operator builds the device libraries and runs the plan's commands on a GPU. Kintsugi cannot run
these steps. It plans them from the methodology and checks their results. The result rows are the
runner's report. The checks compare the options and the launched solution UID that each row states
with the plan and the frozen libraries. They cannot observe which command ran, when it ran or which
library the process loaded. The operator keeps the receipt before measuring and collects the load
evidence of both library directories
([The default evaluation methodology](evaluation-methodology.md)).

## Recording results

### What the rows must state

Rows carry the freeze digest and `plan_sha256`. The record step requires all of the following.

- There is one result for every planned step and no unplanned result.
- The executed options equal the plan's options.
- Each zero-shot timing row names a launched UID of that library, and each baseline row names a UID
  that is not a frozen kernel.
- Both sides have a positive time, and their ratio is finite.
- The load proof lists every frozen library.

The record step derives the plan again from its inputs and refuses a stored plan that differs.

The inputs are regular files inside the work directory or an evaluation root of the server
(`--evaluation-root`). Their number and their total size are bounded, and
[The evaluation runbook](runbook-evaluation.md) states the bounds.

### Result sets

Each record call is stored as a result set, `evaluation/result-sets/NNNN.json`, numbered in the
order of the calls. Every result set is kept. The evaluation is always derived again from the plan,
the freeze and the stored result sets. The summary evaluates the latest result set and lists every
result set.

The summary is written to `evaluation/results.json`. It says `checks_passed` or `checks_failed` with
named reasons, lists the result sets, and holds the kernel match, the baseline kernel match and each
acceptance criterion. The summary does not change the job verdict.

### The kernel match

The kernel match replays the runtime's dispatch on the CPU for every planned zero-shot case, in the
order of the runtime's own ranking and under the request that the case's command states. The kernel
a case launched must be the kernel the replay selects.

- A missing UID is not an agreement.
- A replay by another scorer module than the frozen job's is `unavailable`, and so is a replay with
  no scorer.
- A case that the replay cannot decide makes the kernel match `unavailable`.

### The baseline kernel match

The baseline side has its own check. A baseline timing row must carry a UID that is not a frozen
kernel. Deciding whether it is the kernel that the baseline library dispatches needs a replay of
that library's dispatch. Kintsugi has no such replay. The library families of a baseline, which are
Equality, GridBased and Origami, and their precedence are not modelled.

Without a replay supplied to the evaluation module, the baseline kernel match is `unavailable`. The
results are then `checks_failed` for that reason, and no job passes the acceptance check.

## Acceptance criteria

The acceptance criteria are the speedups the evaluation must reach. They are registered with the
plan, before anything is measured. There are three kinds of criterion, all over the paired times of
the fresh cases.

- `min_speedup` is the smallest ratio of the baseline time to the zero-shot time among the cases.
- `min_geomean_speedup` is the geometric mean of that ratio.
- `max_slower_fraction` is the fraction of cases whose ratio is below 1.

A criteria document holds at least one of them. A missing measurement makes a criterion
`unavailable`. The cases under a run-time condition and the known failing sizes are summarized apart
and enter no criterion. Other policy inputs, such as a count of regressions, are not evaluated.

## The acceptance check

The acceptance check trusts no verdict that was recorded before. It derives every check again from
the frozen job and the stored files, and it reads the result rows as the runner reported them. It
reports each check as `pass`, `fail` or `unavailable`, and `unavailable` is not a pass. A job passes
only if every check passes. The check is advisory. It changes nothing and installs nothing.

| Check | What is derived again |
|---|---|
| `freeze` | The freeze verifies, under the digest the build issued when the caller kept it |
| `verdict` | The job verdict, computed again from the frozen record |
| `problem_type_coverage` | The result of the problem-type coverage check |
| `external_audit` | The trace review. The kept trace is reviewed against the frozen job again, and the stored record must be what that review gives |
| `plan` | The stored plan equals the plan derived again from its inputs, it is not diagnostic, it leaves no planned run-time condition of a library without cases, and it has acceptance criteria |
| `bench_flags` | The plan's flags were validated against a `--help` capture. Without one the check is `unavailable` |
| `results` | The stored summary is what the plan and the stored result sets produce, and it says `checks_passed` |
| `kernel_match` | The kernel match of the zero-shot side |
| `baseline_kernel_match` | The kernel match of the baseline side |
| `acceptance_criteria` | Each criterion, evaluated on the measurements |
| `device_profile` | The scorer profile the job recorded. A profile built from recorded device properties passes by itself. Any other profile passes once the kernel match passed |
| `dataset` | Present when a dataset is registered. Every guard rule that the job recorded denied the dataset's path |

A caller that kept what was issued passes it in. That is the freeze digest of the build, the
`plan_sha256` and the `result_set_sha256` that a record call returned. A directory that holds
another freeze, another plan or a changed history of result sets then fails, however consistent it
is in itself.

## Registering a dataset

A dataset can be registered with the plan, after the freeze. It is registered only. No case of it is
planned, and the plan's cases stay the evaluation sizes.

### Withheld from the build

The plan records the sha256 of the dataset and whether the guards of the build denied it. The answer
comes from the read-guard rules that the frozen job recorded for the session and for every worker.
If all of them refused the file, the plan records `withheld_from_build` as `proven`. An allowed root
inside a denied root counts as readable. Kintsugi derives the answer again from the frozen rules
whenever the plan is read.

The answer is a statement about the recorded rules. It says that every guard of the build denied
the path. It does not cover an access that a guard cannot see, such as a read by native code
([The read guard](read-guard.md)).

The server never reads a path that it is denied. A dataset in such a place is registered with the
command-line form, in a separate process.

For a job that was merged from shares the proof is not available, because the guards of the shares'
sessions are not in the job ([Merging shares](merging-shares.md)).

### Disclosure

The dataset is a CSV file, a TSV file or a JSON list of rows. It is read once, for counts. No row is
stored. A dataset that cannot be read is refused. A dataset above 64 MiB is registered without
counts, and the plan says so.

A planned case is any distinct shape of a planned timing entry, which is M, N, K and the batch. The
disclosure counts two groups of rows.

- Rows outside the planned cases.
- Rows outside the sampling domain that the library records state. Each is counted under the reason
  that the shapes module gives for a packed problem, which is an axis interval, the stride limit,
  the memory budget or a cap ([Shape sampling](shape-sampling.md)).

Rows are matched to libraries on the type, the layout, and M, N, K and the batch, as far as the
dataset has them. The type is taken from a label column or from the bench's type columns, compared
with the frozen headers. Rows whose type is not identified are counted. Rows without integer sizes
are counted as `unparsed`.

A row is counted as outside only when every domain that was read for it leaves it out.

A library whose record states no domain is named, its rows are counted as `domain_unknown`, and the
plan is `diagnostic`. A row that some domain admits and that also matches such a library is counted
under `domain_unknown` alone.

Some rows are outside only because of the floor of a library, and that floor may not be verified.
The floor is a short list of floor kernels, and a size is outside the domain when every floor kernel
refuses it. The floor kernels are derived from recorded generator requests. Their predicates bound
the leading sizes from below and the 32-bit buffer offsets from above, so a floor can leave out
large sizes as well as small ones ([The floor of the size domain](size-domain-floor.md)).
[The round loop and the selection check](selection-check.md) describes when a floor is verified. A
row behind a floor that is not verified may have a kernel after all. Three groups of rows therefore
carry the mark `unverified: ` before their reason.

- A row that a library leaves out for lack of a kernel, where the floor of that library is not
  verified. Its reason has the form `no kernel: <predicate>`.
- A row that a library with an unverified floor leaves out only because M or N is below the
  library's least size. Only a floor raises that least size above 1.
- A row that a floor leaves out and that also matches a library whose record states no domain. The
  row carries the mark even where that floor is verified, because the library without a domain may
  have a kernel for it. That row is counted under `domain_unknown` too.

The plan gives the number of such rows under `outside_domain.unverified`. It names each library
with an unverified floor there, with the reasons of its floor verdict, and each library whose domain
is missing. Every other row is disclosed without the mark.

## What is stored and what a rewrite of the files can change

The evaluation tools serve a job only while its directory holds the freeze digest that its build
issued.

- The plan's receipt is kept in `evaluation/receipt.json` and is written before the plan. A plan
  that is missing, or that is not the plan the receipt names, is never replaced and never read.
- Result files and stored records are read strictly. A repeated JSON member or a non-finite number
  is refused. A row with a number out of range is named as malformed and is not stored. Every stored
  row is validated again when it is read.
- Each result set names the sha256 of the result set before it. The summary names the result set it
  evaluates by its sha256, and lists every result set with its status, its count of malformed rows
  and its kernel match.
- Planning, recording and the acceptance check take turns under `evaluation/.lock`. A call therefore
  reports its own result set, and no reader sees a summary that is being replaced.

The files stay rewritable by their owner. The rules above limit what a rewrite can do.

- A plan that was edited in place is refused, because it differs from the plan derived again from
  its inputs or from the plan its receipt names.
- A deleted plan is not issued again while its receipt is there.
- Results recorded under one plan are refused under another.

Deleting the plan, its receipt and every result set and planning again cannot be detected from the
files alone. Only a `plan_sha256` that was kept outside the job directory shows it, and only a
`result_set_sha256` kept there shows a rewritten history of result sets. The server remembers, for
its session, the freeze digest of each build, the first plan receipt of each job and the result set
it last recorded.

## Related pages

- [The evaluation runbook](runbook-evaluation.md) gives the commands of every step in order.
- [The default evaluation methodology](evaluation-methodology.md) describes the document a plan is
  made from.
- [Run-time conditions](run-time-conditions.md) describes the condition cases of a plan.
- [Write, validate, publish and freeze](publishing.md) describes the freeze that every step here
  depends on.
- [The read guard](read-guard.md) describes the trace review behind the `external_audit` check.
- [Zero-shot MCP tools](mcp-tools.md) describes the server that runs these steps as tools.
- [Limitations](limitations.md) lists what an evaluation does not establish.
