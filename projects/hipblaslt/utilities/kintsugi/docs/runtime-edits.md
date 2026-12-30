# Runtime edits

This page shows how to plan, time and export a runtime edit, how one measurement works and how
hipBLASLt applies the resulting overlay. It is for anyone who wants to improve an installed
kernel on a GPU without rebuilding the library.

A runtime edit is a launch override of the installed kernel on one exact row of a logic file.
The parameters the runtime can override are `GlobalSplitU` and `WorkGroupMapping`, as listed in
[`tunable_parameters.json`](../../../tensilelite/tensilelite/Kintsugi/tunable_parameters.json).
Nothing is recompiled, and hipBLASLt keeps the original kernel and settings wherever an overlay
does not match.

The commands below run from `projects/hipblaslt/utilities` with `$logic` set as in
[Getting started](getting-started.md#plan-a-real-logic-file).

## The stages

A run has five stages. Each stage reads the file the previous stage wrote.

| Stage | Command | Uses | Writes |
| --- | --- | --- | --- |
| Plan | `candidates` | TensileLite | The edits of every exact row, with the generator's verdict on each |
| Forecast | `predict` | Origami | The predicted change in kernel time for each edit |
| Queue | `prioritize` | Nothing else | A report with the ordered queue |
| Measure | `benchmark` | A GPU and `hipblaslt-bench` | The report with one measurement per queued edit |
| Export | `export` | Nothing else | The report with the exported rows, and the overlay CSV |

```sh
python3 -m kintsugi candidates --logic "$logic" --output candidates.json
python3 -m kintsugi predict --candidates candidates.json --output predictions.json
python3 -m kintsugi prioritize --candidates candidates.json --predictions predictions.json --output queue.json
python3 -m kintsugi benchmark --report queue.json --dry-run --output measured.json
python3 -m kintsugi export --report measured.json --overlay wins.csv   # exits with 3, because a preview has no row to export
```

The planner proposes one edit per parameter per exact row. For each parameter it targets the
neutral value, or an alternative value when the kernel already uses the neutral one.
[Launch planner](planner/launch-planner.md) describes the proposals and the legality replay.

A forecast informs the report and the graph. It never decides whether an edit is queued, and the
queue order does not depend on it.

## Kernels with an automatic split

A kernel stored with `GlobalSplitU: -1` leaves the split to the launch. The planner needs a
number to start an edit from. It asks Origami's grid selection which grid it chooses for the
kernel, the exact problem and the device, and it takes the split of that grid.

That number is Origami's choice, and the runtime does not read it. At launch hipBLASLt computes
its own split, and the two can differ.

The timing of an edit does not depend on the difference. The baseline is the runtime's own
launch of the kernel, and the edit is the launch with the override.

What the planner proposes does follow Origami. Unless `--target` names another value, the target
is 1 when the starting value is above 1, and 2 when it is 1. The direction of the edit is derived
from the starting value and the target, and the queue orders the edits by direction. Where the
runtime splits and Origami does not, the planner proposes a split as an addition although the
runtime already makes one, and the default queue leaves that edit out.

The planner needs two things to resolve such a row. The first is the device's CU count, which
is the logic file's `CUCount` or `--compute-units`. It is the count that HIP reports for the
device and that `hipblaslt-bench` prints as `CUs`. The second is Origami's Python package,
`origami`, with the member `hardware_t.get_simds_per_cu`. A separate change to that package
adds the member, and Kintsugi depends on it. Without the count or such a package the row is
listed as unresolved with the reason, and nothing is guessed. A measurement skips such an edit
on a GPU that reports another CU count than the plan used.
[Launch planner](planner/launch-planner.md#automatic-splits) describes what Origami is asked
and how to install the package.

## Run every stage in one command

`run` performs every stage in one command. For a real measurement, pick an idle GPU that matches
the logic file and a `hipblaslt-bench` build.

```sh
python3 -m kintsugi run --logic "$logic" --bench ../build/release/clients/hipblaslt-bench \
  --devices 0 --limit 2 --receipts receipts --output measured.json \
  --html measured.html --overlay wins.csv
```

```text
4 candidates, 2 queued; measured 2: 1 win, 0 losses, 1 unresolved (1 unstable), 0 skipped, 0 errors; 1 overlay row
```

That summary is an illustration. In it, `unstable` counts the unresolved edits that failed the
stability check. A summary also reports `relaunches`, the number of processes restarted after a
signal, when there are any.

`wins.csv` is written only if an edit wins. An error on another edit does not discard the win.
Kintsugi never replaces an existing overlay, so name a new file.

`--dry-run` previews the run with the timings in
[`fixtures/mock_timings.json`](../fixtures/mock_timings.json), and `--fixture FILE` replays
timings you recorded. Both are previews. A preview is never exported.

## Measure one edit

To test one edit, name its exact row and its parameter with `--edit`. `--target` picks the value.

```sh
python3 -m kintsugi run --logic "$logic" --edit 0:GlobalSplitU --target GlobalSplitU=4 \
  --dry-run --output edit.json
```

Drop `--dry-run` and add `--bench` and `--receipts` to measure it.

Without a selection, the queue takes the legal removals first, then the changes. For a
parameter with a direction, such as `GlobalSplitU`, a removal sets the parameter to its neutral
value and an addition moves it away from the neutral value. Every other edit is a change. The
queue leaves additions out unless `--include-additions` asks for them, and then they come last.

A selection replaces the default queue, so it measures an addition without
`--include-additions`. Naming an edit that was not planned is an error. `--limit` takes the first
edits of the queue.

## How a measurement works

Each queued edit goes through these steps on one GPU.

| Step | What happens |
| --- | --- |
| Probe | hipBLASLt writes the cache row of the kernel it selects. The row holds the full problem key, the build stamp and the installed index |
| Check | The edit is skipped if the solution UID differs from the plan or hipBLASLt rejects the override |
| Time | Baseline and edited launches of that index alternate under the benchmark's adaptive GPU timing |
| Decide | The timings are compared, as described below |
| Export | The decision is replayed, the key and the kernel identity are copied from hipBLASLt's row, and the winning override is added |

The timing is a series of pairs, and each pair is one baseline launch and one edited launch.
`--repeats` sets the number of pairs. An edit needs at least two.

An edit wins only if all of these hold.

- Every timed launch reports `converged` or `stable`.
- Neither series has a spread above `--max-spread-pct`. The spread is the sample standard
  deviation of the log times.
- The median gain is above `--noise-floor-pct`.
- The log speedup is above the combined spread of the two series.

An edit that is slower by the same margins is a loss. Anything else is unresolved. A known
bitwise failure prevents export. A launch whose result reports a failed validation of
`hipblaslt-bench` makes the edit an error.

`hipblaslt-kintsugi benchmark --help` prints the defaults of the timing options.

## The request and the workspace

Unless `--bench-args` changes it, every launch states the plain request the runtime replays an
overlay row for. That request has host scalars alpha 1 and beta 0, and C in the memory of D. The
runtime replays a row only where it holds the two scalars as floats.

This timing is a tuning measurement with its own recipe. It is not the
[evaluation methodology](evaluation-settings.md) of a zero-shot library. The two share the
bench's names of the real types and the default workspace.

`--workspace` defaults to 134217728 bytes (128 MiB). That is the `workspace_bytes` parameter of
the evaluation methodology, which is the bench's own default. With that budget the probe can
select another incumbent than under a larger one, or fail to bind one that needs more. An edit
that needs more is recorded as an error or skipped. The workspace is allocated in whole tiles,
so a split whose size fits the runtime's 128 MiB cap can still need more than a 128 MiB budget.
Raise `--workspace` to measure such an edit.

MCP mode `gpu` gives its sweep and its edits the default workspace, or the request's
`workspace_bytes`. Its sweep states the same plain request by choice, with what the problem type
adds, such as an alpha vector. The runtime asks for that request only of an overlay.

## Workers, receipts and resuming

One worker per GPU takes the next edit, and `--max-workers` caps the number of workers. Without
`--devices`, busy GPUs are skipped. An explicit list or `all` uses them anyway. A GPU that
another Kintsugi run holds is always skipped. Results stay in queue order. Run one Kintsugi job
per GPU on a quiet machine.

`--receipts DIR` saves each edit's result as it finishes. To resume, repeat the command with the
same directory. A finished edit is read back, and an interrupted or failed edit restarts at the
probe when `--retry-interrupted` or `--retry-errors` asks for it. A retried edit never mixes
samples across attempts.

A receipt holds a digest of its inputs. The inputs are the plan, the bench executable, the
workspace, the arguments of `--bench-args` and the values of `--repeats`, `--noise-floor-pct`,
`--max-spread-pct` and `--timeout`. A resumed run must have the same inputs. With another input
the edit is recorded as an error that reports a digest mismatch. The digest holds each value,
whether the command line stated it or left it to the default. A receipt that was measured with
268435456 bytes of workspace therefore resumes only with `--workspace 268435456`.

The probe and each timed launch are one bench process each. A process that runs longer than
`--timeout` makes its edit an error. A process that a signal kills before it writes a result is
started again, at most `--launch-retries` times, and then the edit is an error. Such a relaunch
repeats one process. It is not a retry of the edit, which only `--retry-errors` or
`--retry-interrupted` asks for.

## Enable the overlay

Set these before the application starts, with the same build and device class.

```sh
export HIPBLASLT_TUNING_MODE=cache
export HIPBLASLT_TUNING_CACHE_PATH="$PWD/wins.csv"
export HIPBLASLT_TUNING_OVERLAY=1
```

Each row carries the original problem key, the installed identity and the workspace, one
override, the measurement digest, latency statistics and a checksum. The runtime applies a row
only when the problem key, the build and the kernel match the measurement. If a check fails, the
ordinary cache replay continues without the edit.

The hipBLASLt how-to
[Using Kintsugi with hipBLASLt](../../../docs/how-to/how-to-use-kintsugi.rst) covers the
application side. It says which workspace to allocate, which checks make the runtime fall back
and how to confirm that an edit ran.

## Limits

- Only the first win per full problem key is kept, in report and queue order. Overrides are never
  combined.
- An overlay is bound to the exact hipBLASLt build and device class it was measured on.
- `algoGetHeuristic` of the C++ extension approves an edit for one single-GEMM instance, problem
  and kernel. A launch of that kernel on that instance for that problem uses the edit unless the
  caller set explicit tuning, whichever call returned the algorithm. The C API and grouped GEMM
  never apply one.
- `hipblaslt-bench` passes explicit tuning to every GEMM it initializes itself, so it applies no
  overlay. The exception is a run with `--partitions N` and the default `--algo_method heuristic`,
  where the first partition can launch with an edit.
- Forecasts are estimates. They never decide eligibility or select an edit.

## Related pages

- [Launch planner](planner/launch-planner.md) describes how edits are proposed and how automatic
  splits are resolved.
- [Optimization graph](optimization-graph.md) shows how to read a report as a graph of edits,
  guards and outcomes.
- [Structural edits](structural-edits.md) covers the changes that need a rebuild.
- [Evaluation settings](evaluation-settings.md) describes the timing recipe of a zero-shot
  evaluation.
- [Overview](overview.md#exit-codes) lists the exit codes.
