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

For a real measurement, use an available GPU matching the logic file and a
`hipblaslt-bench` build with structured output. Start with two edits:

```sh
python3 -m kintsugi run --logic "$logic" --devices 0 --limit 2 --receipts receipts \
  --output measured.json --html measured.html --overlay wins.csv
```

The benchmark probes hipBLASLt for the installed kernel, build stamp and full cache
key. A different solution ID or a rejected override skips that edit. The command
creates `wins.csv` only if an edit wins, even if another edit fails. It never
overwrites an existing overlay.

## Commands

Use `python3 -m kintsugi COMMAND --help` for details. `--output FILE` saves the
stage's document; `--json` prints the same JSON to standard output instead of a summary.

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
in a JSON array. Only the first win per full key in report and queue order is kept;
two individually measured edits are never combined.

| Option | Effect |
| --- | --- |
| `--compute-units N` | Supply the CU count for automatic splits if the file has no `CUCount`. A conflicting scorer profile cannot supply a forecast. |
| `--target NAME=VALUE` | Replace one parameter's default target without filtering out other parameters. Repeat for different names. |
| `--scorer PATH`, `--backend NAME` | Choose the Origami executable and prediction backend (default: all). |
| `--include-additions`, `--limit N` | Queue additions last; measure only the first N eligible edits. |
| `--dry-run`, `--fixture FILE` | Preview bundled or custom timing pairs without invoking a benchmark. |
| `--bench PATH`, `--bench-args STR` | Select the bench executable and append the same extra options to the probe and timed calls. |
| `--repeats N`, `--noise-floor-pct PCT` | Set the number of timing pairs (default: 5) and the minimum median gain (default: 1%). |
| `--max-spread-pct PCT` | Limit the spread of either timing series (default: 5%). |
| `--launch-retries N` | Allow up to N relaunches per benchmark process killed by a signal before writing a result (default: 2). |
| `--retry-errors` | Rerun edits with saved errors in `--receipts DIR`. |

### Scheduling and resuming

By default, one worker per visible GPU takes the next queued edit, skipping GPUs
that appear busy. `--devices 0,2` or `--devices all` explicitly permits busy GPUs.
Use `--max-workers N` to limit parallel work. Results stay in queue order.

Repeat a command with `--receipts DIR` to reuse completed edits. Use
`--retry-interrupted` for unfinished edits or `--retry-errors` for saved errors.
Both restart the edit from its probe without mixing samples across attempts.

### Measuring well

Use a quiet GPU and run only one Kintsugi job per GPU. `hipblaslt-bench` adapts
warm-up and timing to each problem. In the summary, `relaunches` counts processes
restarted after a signal, not timeouts or reported errors. `16 unresolved (12
unstable)` means that 12 of the 16 edits failed the stability checks. Check the
report's `detail` before repeating them on an idle device.

## Decisions and files

The queue takes legal runtime removals first, then changes. Predicted speedups,
slowdowns and missing forecasts never decide eligibility.

Unstable timings stay unresolved and never produce an overlay row. Every timed
launch must report `converged` or `stable`, and neither series may exceed the
spread limit (100 times the sample standard deviation of log times). A win
requires the median latency reduction to exceed the noise floor **and** the log
speedup to exceed the combined variation of the two log timing series. A known
bitwise failure is a loss; `null` means bitwise equality was not checked.

| JSON schema | Contents |
| --- | --- |
| `kintsugi.candidates/1` | Architecture, CU count, problem type, source, edits, unresolved rows and equivalence groups |
| `kintsugi.predictions/1` | Plan digest, scorer provenance and predictions keyed by edit ID and backend |
| `kintsugi.fixture/1` | `cases` keyed by edit ID, optional `default`; each has `pairs_us` of `baseline` and `edited`, optional `bitwise_ok` |
| `kintsugi.measurement/1` | Verifier, decision, detail, timings and spread limit; real runs also record launch statuses, probe, commands, device and relaunch count |
| `kintsugi.report/1` | Candidates with predictions, queue, measurements, environment, exported rows and exit code |

Kintsugi checks the logic and plan digests, the saved report checksum and the
measurement queue. Export replays decisions from the timing pairs. These checks
detect corruption, not forgery; use only trusted files.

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
statistics and a checksum. Only single GEMMs selected by the C++ extension's
`algoGetHeuristic` can apply an edit. Explicit tuning takes priority, so
`hipblaslt-bench` itself never applies an overlay. See the
[runtime guide](../../docs/how-to/how-to-use-hipblaslt-offline-tuning.rst#using-a-kintsugi-overlay)
for workspace requirements and fallback checks.

Run the CPU tests with `python3 -m pytest -q kintsugi/tests`.
