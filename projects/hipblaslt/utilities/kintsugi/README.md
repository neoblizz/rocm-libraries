# hipBLASLt Kintsugi

Kintsugi proposes small runtime edits to the kernel a tuned hipBLASLt library already selects, predicts their effect with Origami, and measures each edit against the unchanged kernel.
It exports only measured wins to an optional tuning-cache overlay; hipBLASLt keeps the incumbent kernel and falls back to its original settings on a mismatch.

```text
logic YAML -> candidates -> predictions -> queue -> benchmark -> export -> overlay CSV
             TensileLite     Origami               hipblaslt-bench        |
                                            |                             v
                                            +-> report -> visualize   hipBLASLt runtime
```

## Quick start

Use Python 3.10 or later. The benchmarks package installs `hipblaslt-kintsugi` as
an alternative to `python3 -m kintsugi`. Only `candidates` (including that step of
`run`) needs the full TensileLite Python package, `rocisa` and the ROCm compiler.
For `predict` or `run`, put `origami-score` on `PATH` or set `KINTSUGI_SCORER` to
the executable built with `ORIGAMI_BUILD_EDIT_DELTA_CLI=ON` in `shared/origami`.
Run `predict` inside the checkout containing the original logic YAML.

From the repository root, preview a shipped logic file on the CPU:

```sh
cd projects/hipblaslt/utilities
export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"
root=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
logic=$root/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml
python3 -m kintsugi run --logic "$logic" --dry-run --output preview.json --html preview.html
```

Open `preview.html`. The predictions are for the planned edits, but the timings are
examples from the bundled `mock_timings.json`. **A preview cannot produce an overlay.**

For a real measurement, use an available GPU matching the logic file and a
`hipblaslt-bench` build with structured output. Start with two edits:

```sh
python3 -m kintsugi run --logic "$logic" --devices 0 --limit 2 --receipts receipts \
  --output measured.json --html measured.html --overlay wins.csv
```

The benchmark probes hipBLASLt for the installed kernel, build stamp and full cache
key. A different solution ID or a rejected override skips that edit. `wins.csv`
contains measured wins even if another edit fails. Existing overlays are never replaced.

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
| `--compute-units N` | Resolve automatic splits for this device size. A conflicting scorer profile cannot supply a forecast. |
| `--target NAME=VALUE` | Request one override per named tunable parameter. Repeat for different parameters. |
| `--scorer PATH`, `--backend NAME` | Choose the Origami executable and prediction backend (default: all). |
| `--include-additions`, `--limit N` | Queue additions last; measure only the first N eligible edits. |
| `--dry-run`, `--fixture FILE` | Preview bundled or custom timing pairs without invoking a benchmark. |
| `--bench PATH`, `--bench-args STR` | Select the bench executable and append the same extra options to the probe and timed calls. |
| `--repeats N`, `--noise-floor-pct PCT` | Set the number of paired samples and the minimum median gain. |

### Scheduling and resuming

Use `--devices 0,2` to select devices and `--max-workers N` to bound parallel work.
Each worker uses one GPU. Repeat a command with `--receipts DIR` to reuse completed
edits. Use `--retry-interrupted` for unfinished edits or `--retry-errors` for saved
errors. Both restart the edit from its probe without mixing samples across attempts.

If a signal kills a benchmark process before it writes a result, `--launch-retries N`
allows up to N relaunches per invocation (default: 2). Timeouts and reported errors
are not relaunched. The summary shows the total number of relaunches when nonzero.

## Decisions and files

The queue takes legal runtime removals first, then changes. Predicted speedups,
slowdowns and missing forecasts never decide eligibility. A win requires the
median latency reduction to exceed the noise floor **and** the log speedup to
exceed the combined variation of the two log timing series. A known bitwise
failure is a loss; `null` means bitwise equality was not checked.

| JSON schema | Contents |
| --- | --- |
| `kintsugi.candidates/1` | Architecture, CU count, problem type, source, edits, unresolved rows and equivalence groups |
| `kintsugi.predictions/1` | Plan digest, scorer provenance and predictions keyed by edit ID and backend |
| `kintsugi.fixture/1` | `cases` keyed by edit ID, optional `default`; each has `pairs_us` of `baseline` and `edited`, optional `bitwise_ok` |
| `kintsugi.measurement/1` | Verifier, decision, detail and timing statistics; real runs also record the probe, commands, device and relaunch count |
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
statistics and a checksum. Only supported single-GEMM C++ heuristic launches can
apply it. Explicit tuning takes priority. A different build, key, solution, or
insufficient workspace cannot activate an edit.

Run the CPU tests with `python3 -m pytest -q kintsugi/tests`.
