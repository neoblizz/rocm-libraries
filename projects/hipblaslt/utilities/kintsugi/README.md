# hipBLASLt Kintsugi

Kintsugi proposes one runtime parameter change at a time on the kernel hipBLASLt
already selects, predicts the effect with Origami and measures it against the
unchanged kernel. It exports only measured wins to an optional tuning-cache
overlay; hipBLASLt keeps the same kernel and uses its original settings on a mismatch.

```text
logic YAML -> candidates -> predictions -> queue -> benchmark -> export
              TensileLite    Origami                  |           |
                                                      v           v
                                                 report JSON   overlay CSV
                                                      |           |
                                                  visualize    hipBLASLt runtime
                                                      |
                                                      v
                                                     HTML
```

## Quick start

With Python 3.10 or later, try the bundled report from the repository root.
This first step needs no GPU, compiler or installed Python packages:

```sh
cd projects/hipblaslt/utilities
export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
```

Open `example.html` to inspect the predictions and fixture previews. The benchmarks
package also installs `hipblaslt-kintsugi` as an alternative to `python3 -m kintsugi`.

To make a fresh report on the CPU, stay in the same directory:

- `candidates` needs the [TensileLite planner](../../tensilelite/tensilelite/Kintsugi/README.md), `rocisa` and the ROCm compiler.
- `predict` needs [origami-score](../../../../shared/origami/README.md#json-adapter) on `PATH` or set via `KINTSUGI_SCORER`. Run it inside the checkout containing the logic YAML.
- `run` includes both steps. The other commands need neither the generator nor the scorer.

```sh
root=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
logic=$root/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml
python3 -m kintsugi run --logic "$logic" --dry-run --output preview.json --html preview.html
```

`preview.html` shows predictions for the planned edits and example timings from
`mock_timings.json`. **A preview cannot produce an overlay.**

For a real measurement, choose an idle GPU matching the logic file. Point `--bench`
at a build of `hipblaslt-bench` with structured output and start with two edits:

```sh
python3 -m kintsugi run --logic "$logic" --bench ../build/release/clients/hipblaslt-bench \
  --devices 0 --limit 2 --receipts receipts --output measured.json \
  --html measured.html --overlay wins.csv
```

Example summary (illustrative):

```text
4 candidates, 2 queued; measured 2: 1 win, 0 losses, 1 unresolved (1 unstable), 0 skipped, 0 errors; 1 overlay row
```

`wins.csv` is created only if an edit wins. An error on another edit does not
discard that win. Kintsugi never replaces an existing overlay.

## How a measurement works

1. **Probe.** hipBLASLt writes the selected kernel's cache row, including the full problem key, build stamp and installed index.
2. **Check.** Skip the edit if the solution UID differs from the plan or hipBLASLt rejects the override.
3. **Time.** Alternate baseline and edited launches of that index using the benchmark's adaptive GPU timing.
4. **Decide.** For stable timings, require a median gain above the noise floor and a log speedup above the combined log spread.
5. **Export.** Replay the decision, copy the key and kernel identity from hipBLASLt's row and add the winning override.

## Commands

Use `python3 -m kintsugi COMMAND --help` for details.

| Command | Input | Output |
| --- | --- | --- |
| `candidates` | `--logic FILE` | Candidate plan, including rejected edits and unresolved rows |
| `predict` | `--candidates FILE` | Predictions for the same incumbent before and after each edit |
| `prioritize` | `--candidates FILE --predictions FILE` | Report with ordered queue |
| `benchmark` | `--report FILE` from `prioritize` | Report with one measurement per queued edit |
| `export` | `--report FILE` from `benchmark` or `run` | Report with exported rows; `--overlay NEW.csv` writes them |
| `visualize` | `--report FILE` | `--output FILE` writes self-contained HTML; optional `--title TEXT` |
| `run` | `--logic FILE` | Report through export, optional `--overlay NEW.csv` and `--html FILE` |

Repeat `--report` for `export` or `visualize`. Multiple runs retain separate reports
in a JSON array. The queue takes legal runtime removals first, then changes.

| Option | Effect |
| --- | --- |
| `--output FILE`, `--json` | Save a stage's document or print JSON instead of a summary. `visualize` writes only HTML. |
| `--compute-units N` | Supply the CU count for automatic splits if the file has no `CUCount`. A conflicting scorer profile cannot supply a forecast. |
| `--target NAME=VALUE` | Replace one parameter's default target without filtering out other parameters. Repeat for different names. |
| `--scorer PATH`, `--backend NAME` | Choose the Origami executable and prediction backend (default: all). |
| `--include-additions`, `--limit N` | Queue additions last; measure only the first N eligible edits. |
| `--dry-run`, `--fixture FILE` | Preview bundled or custom timing pairs without invoking a benchmark. |
| `--bench PATH`, `--bench-args STR` | Select the bench executable and append the same extra options to the probe and timed calls. |
| `--devices LIST`, `--max-workers N` | Choose GPU indices (for example `0,2` or `all`) and cap parallel work. |
| `--workspace BYTES`, `--timeout SECONDS` | Set the workspace budget (default: 256 MiB) and time limit per process (default: 60 seconds). |
| `--repeats N`, `--noise-floor-pct PCT` | Set the number of timing pairs (default: 5) and the minimum median gain (default: 1%). |
| `--max-spread-pct PCT` | Limit the spread of either timing series (default: 5%). |
| `--launch-retries N` | Allow up to N relaunches per benchmark process killed by a signal before writing a result (default: 2). |
| `--receipts DIR` | Save each edit's result and reuse it when repeating the command. |
| `--retry-interrupted`, `--retry-errors` | Restart interrupted edits or edits with saved errors, respectively. |

### Scheduling and resuming

One worker per visible GPU takes the next edit. Busy GPUs are skipped unless
selected explicitly. Results stay in queue order. To resume, repeat the command
with the same receipts directory. Retried edits restart at the probe without
mixing samples across attempts.

### Measuring well

Use a quiet GPU and run only one Kintsugi job per GPU. In the summary, `relaunches`
counts processes restarted after a signal, not timeouts or reported errors.
`unstable` counts the subset of unresolved edits that failed a stability check.

Unstable timings stay unresolved and never produce an overlay row. Every timed
launch must report `converged` or `stable`, and neither series may exceed the
spread limit (100 times the sample standard deviation of log times). A known
bitwise failure prevents export; `null` means bitwise equality was not checked.

## Files and exit codes

| JSON schema | Contents |
| --- | --- |
| `kintsugi.candidates/1` | Architecture, CU count, problem type, source, edits, unresolved rows and equivalence groups |
| `kintsugi.predictions/1` | Plan digest, scorer provenance and predictions keyed by edit ID and backend |
| `kintsugi.fixture/1` | `cases` keyed by edit ID, optional `default`; each has `pairs_us` of `baseline` and `edited`, optional `bitwise_ok` |
| `kintsugi.measurement/1` | Verifier, decision, detail, timings and spread limit; real runs also record launch statuses, probe, commands, device and relaunch count |
| `kintsugi.report/1` | Candidates with predictions, queue, measurements, environment, exported rows and exit code |

Kintsugi checks the logic and plan digests, the report checksum and the queue.
These checks detect corruption, not forgery; use only trusted files.

Exit codes describe the stage, not individual edits. A completed benchmark or
preview returns `0`; check the summary or report for skipped and failed edits.
`export` and a real `run` return `0` with at least one overlay row, otherwise `3`.
Other codes: `2` invalid input, `4` benchmark unavailable (no executable or usable
device), `5` schema or consistency error.

## Enable a measured overlay

Set these variables before starting the application, using the same build and device:

```sh
export HIPBLASLT_TUNING_MODE=cache
export HIPBLASLT_TUNING_CACHE_PATH="$PWD/wins.csv"
export HIPBLASLT_TUNING_OVERLAY=1
```

The overlay is off by default. Each CSV entry carries the original problem key,
installed identity and workspace, one override, the measurement digest, latency
statistics and a checksum. See the
[runtime guide](../../docs/how-to/how-to-use-hipblaslt-offline-tuning.rst#using-a-kintsugi-overlay)
for workspace requirements and fallback checks.

## Limits

- Planning requires a source checkout and uses only exact-size logic rows.
- Predictions are unvalidated estimates. They never determine eligibility or select a kernel.
- Only the first win per full problem key in report and queue order is kept. Overrides are never combined.
- An overlay is bound to the exact hipBLASLt build and device class used for measurement.
- Only the C++ extension's single-GEMM `algoGetHeuristic` path applies edits. Explicit tuning takes priority. The C API, grouped GEMM and `hipblaslt-bench` never apply overlays.

Run the CPU tests with `python3 -m pytest -q kintsugi/tests`.
