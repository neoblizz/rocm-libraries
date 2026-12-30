# The problem-type coverage check

This page describes the problem-type coverage check. The check decides whether a job built a library
for every problem type, layout, form and MX case that its scope requires, and whether each logic
file is the problem type it claims to be. Read it if a job reports a coverage reason, or if you need
to know what a passing check does and does not prove. The check is the report function of
[coverage.py](../../advisor/zeroshot/coverage.py). The build runs it, and so do the MCP tools and
the coverage command.

## Scope of a job

The build writes the scope of a job to `scope.json` before synthesis starts. The scope holds
`all_types` and `types`. The build refuses an empty scope.

For a job that the MCP starts, the scope also records `constraints`. It records `mx_cases` when the
request restricts the MX cases. [Requests](requests.md) describes both. The job record includes the
scope.

Only `scope.json` is written before synthesis. The job record is written after the coverage check.

## What the check requires

The required set is every supported problem type and layout in the scope.
[Problem types](problem-types.md) describes how a type and layout becomes supported.

A library counts as covering a required pair only if the artifact check accepts its logic file. The
file must meet three conditions.

- It exists under the job's directory and is not shared with another library.
- Its header has the `ArchitectureName` of the job's architecture.
- TensileLite reads its header as the problem type of the label and layout, in every key.

The third condition is the header check, which is in [axes.py](../../advisor/zeroshot/axes.py). The
header is normalized as the logic loader normalizes it and built into a `ProblemType`. A key that
the header omits takes TensileLite's default, as in the loader. The state of that problem type must
equal the state of the request, or the state of the request with the default epilogue. Because every
key is compared, `GroupedGemm`, `SwizzleTensorA`, `SwizzleTensorB`, `OutputAmaxD`, the MX blocks and
every key that is added later are checked without being listed. A label may name a form. A base
label admits no form.

An MX library is a row of `mx_libraries`, and the row names its case. It is checked by the artifact
check of [mx.py](../../advisor/zeroshot/mx.py). That is the same header check under the label of the
case, which is the type with the MX and swizzle fields of the case, and a check of the
`MXScaleFormat` of every solution. [MX cases](mx-cases.md) describes both parts.

### Attached required fields

A library can carry fields that the required epilogue features attached after selection. The header
must then carry exactly those fields. Each one must be a field of a feature the job requested, with
the value that the shipped evidence of the target has for the library's own types. For a converted
form those are the storage types. Any other attached field fails the library.
[Required settings](required-settings.md) describes the attachment.

## When the check fails

The result has a flag, `passes`. It is false in each of these cases.

- A problem type and layout in scope is not buildable, undetermined or a check error. This includes
  the MX cases, except the cases that `scope.mx_cases` excludes.
- The recorded `scope.mx_cases` does not fit the MX cases it is checked against. That happens when
  an id is no MX case of the scope, when an id is in both lists, or when a supported case is in
  neither list.
- A library was built for an MX case that the scope excludes.
- A required pair or a required MX case has no covering library.
- A requested label is not supported.
- The required set is empty.

A job that selects forms has further conditions, which [Request forms](request-forms.md) lists.

## What the check does not prove

The check reads the built rows, their paths and the YAML header of each file. It does not derive the
solutions again, it does not check file digests, and it does not look at throughput loss. The loader
check, the freeze and the selection check cover those. [Zero-shot library builds](overview.md) lists
all the decisions of a build.

## The check in a build

The build computes the coverage check itself. The batch outcome is `built` only if every library is
built and the problem-type coverage check passes. Otherwise the outcome is `partial`, or `failed`
when no logic file was written.

## Sizes without a kernel

Some sizes that the API accepts have no kernel in a library. Each library row carries them as
`no_kernel`. That is what the size domain of the library leaves out, with the rule and TensileLite's
words. [Size domain floor](size-domain-floor.md) describes the size domain and its floor.

The result of the coverage check lists these sizes for each built library under `no_kernel`. The
list is information and fails nothing.

The list holds only the libraries whose floor is verified. [Selection check](selection-check.md)
describes that verdict. A row states the verdict itself as `floor_verified`, which is true only when
nothing contradicts the floor the record holds. The floor of a row is not verified in three cases.

- A kernel was derived below the floor.
- The library was published as another problem type than the one the floor was asked of.
- The record does not prove the floor.

Such a row also carries `floor_failures`, which are the `size domain:` reasons of the verdict. The
coverage check lists what that domain leaves out under `no_kernel_unverified`, each library with
those `reasons`. A size on that list may have a kernel.

The check is strict about the form of a row. It lists a row under `no_kernel` only in the form that
a job writes for a verified floor, which is `floor_verified` true and no `floor_failures`. Every
other row with such sizes goes under `no_kernel_unverified`. That includes a row that states no
verdict at all, such as a row of a job record that was written before rows carried one. Such a row
is listed with its `floor_failures` or, where it holds no list of them, with the reason that it
states no verdict.

None of this changes `passes`. A floor that is not verified fails the selection check of its row,
where `selection_check_passed` is false, and that fails the verdict of the job.

## Completeness of an architecture

`passes` judges the job's own scope. A second flag, `architecture_complete`, judges the whole
architecture. It is true only if all of the following hold.

- Every problem type and layout of the whole enumeration has the verdict `served` or `excluded`.
- Every MX case has the verdict `served` or `excluded`.
- The job's scope does not restrict its MX cases with `scope.mx_cases`.
- The forms were probed. Without the form rows the report says `forms not probed`.
- The form rows hold a verdict, with a reason, for every form that is expected in each supported
  layout. `variants.missing` and `variants.unreasoned` list what the rows lack.
- No form is `unresolved`. `variants.unresolved` lists the ones that are.
- Every `scoped` form has a built library, of its type and layout, that admits it under the match
  rules of its keys.

The last condition follows the runtime's rules. The default epilogue serves the `UseBias=1`,
`Activation` and `UseScaleAlphaVec=1` forms. Attached scaling serves the scaled forms. A request
with a bias is admitted only by a library whose `BiasDataTypeList` holds the bias types of the
request.

The report lists what is missing under `incomplete` and `variants.unserved`. It counts the forms per
status and per class under `variants.counts` and `variants.classes`. A job that builds no forms
builds the base types and their MX cases only. It is not complete, because each architecture has
forms it supports.

A claim about the whole architecture also needs a job whose scope is the whole architecture. The
result says `scope` is `architecture` only when the job names no subset of types and excludes no MX
case.

## Job records of the first schema version

A job record of the first schema version names its types with a fixed set of short labels and
records no scope. The check translates those labels through a table in `coverage.py`,
`LEGACY_LABELS`, and checks such a job against the whole architecture.

## Command line

The coverage command lists the problem types of an architecture with their verdicts. With `--job` it
also checks that job.

```
python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH [--job FILE] [--output report.json] [--variants] [--workers N] [-v]
                                              [--coverage-cache DIR]
```

`--job` takes the job record of the job to check. `--variants` also probes the forms. `-v` prints
the status of every problem type and layout. Without `--job` the `kind` of the report is `probe`,
and with it the `kind` is `gate`.

| Exit code | Meaning |
|---|---|
| 0 | The check passes. |
| 1 | The check fails. |
| 2 | The enumeration cannot run, or the job is malformed. |

The exit code follows `passes`. Lines that start with `architecture incomplete:` say what
`architecture_complete` is missing.

## Related pages

- [Problem types](problem-types.md) describes the verdicts the check reads.
- [Request forms](request-forms.md) describes the forms and how a job builds them.
- [MX cases](mx-cases.md) describes the MX cases and the MX artifact check.
- [Coverage cache](coverage-cache.md) describes the cache that `--coverage-cache` names.
- [Publishing](publishing.md) describes the job record and the freeze.
- [Runbook](runbook.md) and [Evaluation runbook](runbook-evaluation.md) show the coverage command in
  the procedure, before a build and after it.
